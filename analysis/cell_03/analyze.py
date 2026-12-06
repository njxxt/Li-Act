"""Reproduce the Li-Act analysis for CUBE cell 03 from the complete point logs."""

import argparse
import hashlib
import json
import lzma
from pathlib import Path

import numpy as np
import pandas as pd

from figures import plot_cycle, plot_delivery, plot_pulses, plot_window

ROOT = Path(__file__).resolve().parent
SERIES = ("S25", "S30", "S35")
REFERENCE = "S25"
NOMINAL_AH = 3.5
WINDOW_HIGH, WINDOW_LOW = 3.90, 3.70
CUTOFFS = (4.00, WINDOW_HIGH, WINDOW_LOW, 3.50, 3.20, 3.00, 2.60)
PULSE_STEPS = range(5, 58, 2)
EXAMPLE_STEP = 35
COLUMNS = {"Step": "step", "Step Type": "kind", "t,s": "t_s",
           "I,A": "I_A", "U,V": "U_V"}


def read_series(folder, info):
    path = folder / info["filename"]
    with lzma.open(path, "rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != info["sha256_csv"]:
            raise ValueError(f"{path.name}: checksum of the uncompressed CSV differs")
    rows = pd.read_csv(path, dtype={"Step Type": "category"}).rename(columns=COLUMNS)
    if list(rows.columns) != list(COLUMNS.values()) or len(rows) != info["rows"]:
        raise ValueError(f"{path.name}: unexpected header or number of samples")
    if not np.isfinite(rows[["t_s", "I_A", "U_V"]]).all().all():
        raise ValueError(f"{path.name}: invalid measurement")
    if not (np.diff(rows.t_s) > 0).all() or (np.diff(rows.step) < 0).any():
        raise ValueError(f"{path.name}: timestamps or steps out of order")
    if rows.kind.isna().any() or rows.step.isna().any():
        raise ValueError(f"{path.name}: step information missing")
    return rows


def cumulative(t, y):
    """Trapezoid rule in hours for data measured at t in seconds."""
    y = np.asarray(y)
    increments = 0.5 * (y[:-1] + y[1:]) * np.diff(t) / 3600.0
    return np.r_[0.0, np.cumsum(increments)]


def phase_curve(rows, phase):
    wanted = {"discharge": "CC DChg", "charge": "CC Chg"}[phase]
    if not rows.kind.eq(wanted).all():
        raise ValueError(f"{phase}: unexpected step type")
    curve = rows[["t_s", "I_A", "U_V"]].copy().reset_index(drop=True)
    curve["elapsed_s"] = curve.t_s - curve.t_s.iloc[0]
    magnitude = -curve.I_A if phase == "discharge" else curve.I_A
    if (magnitude < 0).any():
        raise ValueError(f"{phase}: unexpected current direction")
    curve["Q_Ah"] = cumulative(curve.t_s, magnitude)
    curve["E_Wh"] = cumulative(curve.t_s, magnitude * curve.U_V)
    return curve


def first_crossing(curve, limit):
    """First downward crossing, with a trapezoid for the partial last interval."""
    v = curve.U_V.to_numpy()
    idx = np.flatnonzero(v <= limit)
    if not idx.size or v[0] < limit:
        raise ValueError(f"Discharge did not cross {limit} V")
    k = int(idx[0])
    if k == 0:
        return 0.0, 0.0, 0.0
    a, b = curve.iloc[k - 1], curve.iloc[k]
    fraction = (limit - a.U_V) / (b.U_V - a.U_V)
    dt_s = fraction * (b.elapsed_s - a.elapsed_s)
    i_at = a.I_A + fraction * (b.I_A - a.I_A)
    q = a.Q_Ah - (a.I_A + i_at) * 0.5 * dt_s / 3600
    e = a.E_Wh - (a.I_A * a.U_V + i_at * limit) * 0.5 * dt_s / 3600
    return a.elapsed_s + dt_s, q, e


def pulse_response(before, load, after):
    if (not before.kind.eq("Rest").all() or not after.kind.eq("Rest").all()
            or not load.kind.eq("CC DChg").all()):
        raise ValueError("Unexpected pulse/rest sequence")
    pre, last, post = before.iloc[-1], load.iloc[-1], after.iloc[0]
    elapsed = load.t_s.to_numpy() - load.t_s.iloc[0]
    if elapsed[-1] < 10 or (load.I_A >= 0).any():
        raise ValueError("A discharge pulse covering 10 s is required")
    u10 = np.interp(10, elapsed, load.U_V)
    i10 = np.interp(10, elapsed, load.I_A)
    drop = pre.U_V - u10
    return dict(pre_U_V=pre.U_V, pre_I_A=pre.I_A, U10_V=u10, I10_A=i10,
                drop10_mV=1000 * drop, R10_mOhm=1000 * drop / abs(i10 - pre.I_A),
                loaded_span_s=elapsed[-1], last_loaded_U_V=last.U_V,
                first_rest_U_V=post.U_V, off_gap_s=post.t_s - last.t_s,
                Roff_mOhm=1000 * (post.U_V - last.U_V) / abs(post.I_A - last.I_A))


def study_series(rows, name, results):
    steps = dict(tuple(rows.groupby("step", sort=False, observed=True)))
    if list(steps) != list(range(1, 93)):
        raise ValueError(f"{name}: expected the CUBE 92-step protocol")
    for step, group in steps.items():
        results["steps"].append(dict(series=name, step=step, kind=str(group.kind.iloc[0]),
            samples=len(group), start_s=group.t_s.iloc[0], end_s=group.t_s.iloc[-1],
            Q_signed_Ah=cumulative(group.t_s, group.I_A)[-1],
            E_signed_Wh=cumulative(group.t_s, group.I_A * group.U_V)[-1]))

    curves = {}
    for step, phase in ((61, "discharge"), (63, "charge")):
        curve = phase_curve(steps[step], phase)
        curves[phase] = curve
        end = curve.iloc[-1]
        duration = end.elapsed_s / 3600
        results["phases"].append(dict(series=name, phase=phase, step=step,
            samples=len(curve), duration_h=duration,
            start_V=curve.U_V.iloc[0], end_V=end.U_V, mean_abs_I_A=end.Q_Ah / duration,
            Q_Ah=end.Q_Ah, E_Wh=end.E_Wh, energy_per_Ah_V=end.E_Wh / end.Q_Ah,
            capacity_pct_nominal=100 * end.Q_Ah / NOMINAL_AH if phase == "discharge" else np.nan))
    discharge = curves["discharge"]
    full = discharge.Q_Ah.iloc[-1]
    for limit in CUTOFFS:
        seconds, q, e = first_crossing(discharge, limit)
        results["cutoffs"].append(dict(series=name, cutoff_V=limit, elapsed_h=seconds/3600,
            Q_delivered_Ah=q, E_delivered_Wh=e, Q_remaining_Ah=full - q,
            remaining_pct=100 * (1 - q/full)))
    for ordinal, step in enumerate(PULSE_STEPS, 1):
        values = pulse_response(steps[step-1], steps[step], steps[step+1])
        results["pulses"].append(dict(series=name, pulse=ordinal, step=step, **values))
    if name == REFERENCE:
        # Keep the transition gaps blank in the plots; do not integrate across them.
        curves["rest"] = steps[62][["t_s", "I_A", "U_V"]].copy()
        pulse = pd.concat([steps[EXAMPLE_STEP-1], steps[EXAMPLE_STEP], steps[EXAMPLE_STEP+1]])
        start = steps[EXAMPLE_STEP].t_s.iloc[0]
        pulse = pulse.loc[pulse.t_s.between(start-25, start+150), ["step", "t_s", "I_A", "U_V"]].copy()
        pulse["elapsed_s"] = pulse.t_s - start
        curves["pulse"] = pulse
    return curves


def estimate_from_pulse(phases, pulses):
    """Fit Q = a + b*R10 on two other records of this same cell."""
    discharge = phases.loc[phases.phase.eq("discharge")].set_index("series")
    matching = pulses.loc[pulses.step.eq(EXAMPLE_STEP)].set_index("series")
    pairs = matching[["pre_U_V", "I10_A", "R10_mOhm"]].join(discharge[["Q_Ah"]])
    evaluations = []
    for name in SERIES:
        # Exactly one comparable pulse and one capacity label per complete recording.
        first, second = [other for other in SERIES if other != name]
        x1, x2 = pairs.loc[first, "R10_mOhm"], pairs.loc[second, "R10_mOhm"]
        q1, q2 = pairs.loc[first, "Q_Ah"], pairs.loc[second, "Q_Ah"]
        if np.isclose(x1, x2):
            raise ValueError(f"{name}: the reference resistances coincide")
        slope = (q2 - q1) / (x2 - x1)
        intercept = q1 - slope * x1
        ref = pairs.loc[name]
        prediction = intercept + slope * ref.R10_mOhm
        baseline = (q1 + q2) / 2
        evaluations.append(dict(series=name, training_first=first, training_second=second,
            step=EXAMPLE_STEP, pre_U_V=ref.pre_U_V, I10_A=ref.I10_A, R10_mOhm=ref.R10_mOhm,
            fit_min_R_mOhm=min(x1, x2), fit_max_R_mOhm=max(x1, x2),
            intercept_Ah=intercept, slope_Ah_per_mOhm=slope, Q_est_Ah=prediction,
            Q_full_Ah=ref.Q_Ah, error_mAh=1000 * (prediction - ref.Q_Ah),
            baseline_Ah=baseline, baseline_error_mAh=1000 * (baseline - ref.Q_Ah)))
    return pd.DataFrame(evaluations)


def estimate_from_window(phases, cutoffs):
    """One reference trace sets the fraction; full test capacities are used only for scoring."""
    full = phases.loc[phases.phase.eq("discharge")].set_index("series").Q_Ah
    limits = cutoffs.set_index(["series", "cutoff_V"])
    fragments = {}
    for name in SERIES:
        hi, lo = limits.loc[(name, WINDOW_HIGH)], limits.loc[(name, WINDOW_LOW)]
        fragments[name] = (lo.Q_delivered_Ah - hi.Q_delivered_Ah, lo.elapsed_h - hi.elapsed_h)
    fraction = fragments[REFERENCE][0] / full[REFERENCE]
    evaluations = []
    for name in SERIES:
        q_window, duration = fragments[name]
        prediction = q_window / fraction
        evaluations.append(dict(series=name, role="reference" if name == REFERENCE else "check",
            window_high_V=WINDOW_HIGH, window_low_V=WINDOW_LOW, window_h=duration,
            Q_window_Ah=q_window, reference_fraction=fraction, Q_est_Ah=prediction,
            Q_full_Ah=full[name], error_mAh=1000 * (prediction - full[name]),
            error_pct=100 * (prediction / full[name] - 1),
            baseline_Ah=full[REFERENCE], baseline_error_mAh=1000 * (full[REFERENCE] - full[name])))
    return pd.DataFrame(evaluations)


def indicators(tables):
    discharges = tables["phases"].query("phase == 'discharge'").set_index("series")
    reference = discharges.loc[REFERENCE]
    checks = tables["window_estimates"].query("role == 'check'")
    at_cutoff = tables["cutoffs"].set_index(["series", "cutoff_V"]).loc[(REFERENCE, 3.20)]
    pulses = tables["pulses"]
    pulse_tests = tables["pulse_estimates"]
    return {
        "cell": 3,
        "reference_series": REFERENCE,
        "nominal_Ah": NOMINAL_AH,
        "total_samples": int(tables["steps"].samples.sum()),
        "pulse_count": len(pulses),
        "discharge_mean_Ah": float(discharges.Q_Ah.mean()),
        "discharge_range_mAh": float(1000 * (discharges.Q_Ah.max() - discharges.Q_Ah.min())),
        "nominal_minus_reference_mAh": float(1000 * (NOMINAL_AH - reference.Q_Ah)),
        "reference_Q_after_3p20_mAh": float(1000 * at_cutoff.Q_remaining_Ah),
        "reference_percent_delivered_at_3p20": float(100 - at_cutoff.remaining_pct),
        "reference_E_after_3p20_Wh": float(reference.E_Wh - at_cutoff.E_delivered_Wh),
        "reference_window_start_h": float(tables["cutoffs"].set_index(
            ["series", "cutoff_V"]).loc[(REFERENCE, WINDOW_HIGH), "elapsed_h"]),
        "reference_window_end_h": float(tables["cutoffs"].set_index(
            ["series", "cutoff_V"]).loc[(REFERENCE, WINDOW_LOW), "elapsed_h"]),
        "pulse_record_MAE_mAh": float(pulse_tests.error_mAh.abs().mean()),
        "pulse_record_baseline_MAE_mAh": float(pulse_tests.baseline_error_mAh.abs().mean()),
        "window_check_MAE_mAh": float(checks.error_mAh.abs().mean()),
        "baseline_check_MAE_mAh": float(checks.baseline_error_mAh.abs().mean()),
        "pulse_R10_mOhm_by_series": {
            name: dict(group.R10_mOhm.agg(["min", "median", "max"]))
            for name, group in pulses.groupby("series")
        },
    }


def run(data_dir, output):
    output.mkdir(parents=True, exist_ok=True)
    records = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    if tuple(item["series"] for item in records) != SERIES:
        raise ValueError("Expected the three cell 03 logs in the manifest")
    results = {name: [] for name in ("steps", "phases", "cutoffs", "pulses")}
    curves = {}
    for item in records:
        name = item["series"]
        rows = read_series(data_dir, item)
        curves[name] = study_series(rows, name, results)
    tables = {name: pd.DataFrame(values) for name, values in results.items()}
    tables["pulse_estimates"] = estimate_from_pulse(tables["phases"], tables["pulses"])
    tables["window_estimates"] = estimate_from_window(tables["phases"], tables["cutoffs"])
    for name, data in tables.items():
        data.to_csv(output / f"{name}.csv", index=False, float_format="%.8f")
    summary = indicators(tables)
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    plot_cycle(curves[REFERENCE], output / "01-cycle.png")
    plot_delivery(curves[REFERENCE]["discharge"], tables["cutoffs"], output / "02-delivery.png")
    plot_pulses(curves[REFERENCE]["pulse"], tables["pulses"], EXAMPLE_STEP, output / "03-pulses.png")
    plot_window(curves[REFERENCE]["discharge"], tables["window_estimates"], output / "04-window.png")
    print(tables["phases"].loc[tables["phases"].phase.eq("discharge"),
          ["series", "duration_h", "Q_Ah", "E_Wh", "capacity_pct_nominal"]].to_string(index=False))
    print(tables["window_estimates"].loc[lambda t: t.role.eq("check"),
          ["series", "Q_est_Ah", "Q_full_Ah", "error_mAh", "baseline_error_mAh"]].to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    arguments = parser.parse_args()
    run(arguments.data, arguments.out)
