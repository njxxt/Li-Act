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
    path = folder / "discharge_7000.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != meta["csv_sha256"]:
        raise ValueError("Unexpected CSV checksum")
    rows = pd.read_csv(path)
    if len(rows) != meta["rows"] or not np.array_equal(rows.t_s, np.arange(meta["rows"])):
        raise ValueError("Expected one sample per second from t=0")
    before = rows.iloc[:meta["first_discharge_s"]]
    live = rows.iloc[meta["first_discharge_s"]:meta["first_open_s"]]
    after = rows.iloc[meta["first_open_s"]:]
    for block, count, state in ((before, meta["empty_rows"], "empty_model"),
                                (after, meta["open_rows"], "open_model")):
        if len(block) != count or not block.state.eq(state).all() or not block[["U_V", "I_A"]].eq(0).all().all():
            raise ValueError(f"Unexpected readings in {state}")
    if (not live.state.eq("discharge").all() or not (live.I_A < 0).all()
            or not np.isfinite(live[["I_A", "U_V"]]).all().all()
            or not live.U_V.iloc[:-1].gt(meta["threshold_V"]).all()
            or live.U_V.iloc[-1] > meta["threshold_V"]):
        raise ValueError("Unexpected discharge or voltage crossing")
    return rows, live


def cumulative(t_s, signal):
    """Trapezoid rule with time in seconds, returning ampere-hours or watt-hours."""
    values = np.asarray(signal)
    return np.r_[0, np.cumsum((values[1:] + values[:-1]) * 0.5 * np.diff(t_s) / 3600)]


def run(folder, out):
    rows, live = read_log(folder)
    magnitude = -live.I_A
    charge = cumulative(live.t_s, magnitude)
    energy = cumulative(live.t_s, magnitude * live.U_V)
    duration = int(live.t_s.iloc[-1] - live.t_s.iloc[0])
    summary = {
        "rows": len(rows), "discharge_rows": len(live), "modeled_zero_rows": len(rows)-len(live),
        "empty_rows": int(live.t_s.iloc[0]), "open_rows": int(rows.t_s.iloc[-1] - live.t_s.iloc[-1]),
        "sample_period_s": 1, "active_span_s": duration,
        "first_discharge_s": int(live.t_s.iloc[0]), "first_open_s": int(live.t_s.iloc[-1]) + 1,
        "start_V": float(live.U_V.iloc[0]), "last_live_V": float(live.U_V.iloc[-1]),
        "mean_abs_I_A": float(charge[-1] / (duration/3600)),
        "segment_Q_Ah": float(charge[-1]), "segment_E_Wh": float(energy[-1]),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    # Keep the integrals fixed from the last active point through the zero tail.
    full_q = np.interp(rows.t_s, live.t_s, charge)
    full_e = np.interp(rows.t_s, live.t_s, energy)
    plot_discharge(rows, live, full_q, full_e, out / "discharge.png")
    print(f"{len(rows)} rows; Q = {charge[-1]:.6f} Ah, E = {energy[-1]:.6f} Wh")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    run(args.data, args.out)
