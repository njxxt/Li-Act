"""Calculate the charge and energy released in this discharge segment and draw its figure."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from figures import plot_discharge

ROOT = Path(__file__).resolve().parent


def read_log(folder):
    meta = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    path = folder / "discharge.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["csv_sha256"]:
        raise ValueError("Unexpected CSV checksum")
    rows = pd.read_csv(path)
    if len(rows) != meta["rows"] or not np.array_equal(rows.t_s, np.arange(meta["rows"])):
        raise ValueError("Expected one sample per second from t=0")
    if not rows.state.eq("discharge").all() or not rows.I_A.lt(0).all():
        raise ValueError("Expected uninterrupted discharge")
    if not np.isfinite(rows[["U_V", "I_A", "T_NTC_model_C"]]).all().all():
        raise ValueError("Incomplete readings")
    return rows, meta


def cumulative(t_s, signal):
    """Trapezoid rule with time in seconds, returning ampere-hours or watt-hours."""
    values = np.asarray(signal)
    return np.r_[0, np.cumsum((values[1:] + values[:-1]) * 0.5 * np.diff(t_s) / 3600)]


def run(folder, out):
    rows, meta = read_log(folder)
    magnitude = -rows.I_A
    charge = cumulative(rows.t_s, magnitude)
    energy = cumulative(rows.t_s, magnitude * rows.U_V)
    duration = int(rows.t_s.iloc[-1] - rows.t_s.iloc[0])
    summary = {
        "rows": len(rows), "sample_period_s": 1,
        "start_V": float(rows.U_V.iloc[0]), "last_live_V": float(rows.U_V.iloc[-1]),
        "mean_abs_I_A": float(charge[-1] / (duration/3600)),
        "duration_s": int(rows.t_s.iloc[-1]), "drop_V": float(rows.U_V.iloc[0] - rows.U_V.iloc[-1]),
        "mean_power_W": float(energy[-1] * 3600 / duration),
        "weighted_voltage_V": float(energy[-1] / charge[-1]),
        "full_discharge_Ah": meta["full_discharge_Ah"], "nominal_Ah": meta["nominal_Ah"],
        "full_capacity_pct_nominal": 100 * meta["full_discharge_Ah"] / meta["nominal_Ah"],
        "segment_pct_full_discharge": 100 * charge[-1] / meta["full_discharge_Ah"],
        "model_T_min_C": float(rows.T_NTC_model_C.min()), "model_T_max_C": float(rows.T_NTC_model_C.max()),
        "segment_Q_Ah": float(charge[-1]), "segment_E_Wh": float(energy[-1]),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    plot_discharge(rows, charge, energy, out)
    print(f"{len(rows)} rows; Q = {charge[-1]:.6f} Ah, E = {energy[-1]:.6f} Wh")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    run(args.data, args.out)
