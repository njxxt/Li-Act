"""Rebuild discharge_7000.csv from CUBE.zip or its original S25 CSV (plain or XZ)."""

import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MEMBER = "CUBE/raw_data/3 +25.csv"
SOURCE_SHA256 = "5ae0987e243b7240b9790eaddc3ea8b78efc1c0be345302b69c43e3c25166236"
POINTS, EMPTY_POINTS, OPEN_POINTS, THRESHOLD_V = 7000, 23, 84, 3.86


def source_discharge(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            raw = archive.read(MEMBER)
    elif path.suffix.lower() == ".xz":
        raw = lzma.decompress(path.read_bytes())
    else:
        raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError(f"Expected the original {MEMBER}")
    df = pd.read_csv(io.BytesIO(raw))
    step = df.loc[(df.Step == 61) & (df["Step Type"] == "CC DChg")]
    return step[["t,s", "U,V", "I,A"]].to_numpy().T



def modeled_ntc(seconds):
    """Simulated ambient probe, 10 kOhm divider, B3950, 10-bit ADC."""
    rng = np.random.default_rng(42)
    # A slow change in local air temperature and a probe settling from 24.9 °C.
    air = 25.0 + 0.20 * np.sin(2 * np.pi * seconds / 4500)
    probe = np.empty(len(seconds))
    probe[0] = 24.9
    response = -np.expm1(-1.0 / 90)
    for k in range(1, len(probe)):
        probe[k] = probe[k-1] + response * (air[k] - probe[k-1])
    ratio = np.exp(3950 * (1 / (probe + 273.15) - 1 / 298.15))
    adc = np.clip(np.rint(1023 * ratio / (1 + ratio) + rng.normal(0, .28, len(probe))), 1, 1022)
    return np.round(1 / (1 / 298.15 + np.log(adc / (1023 - adc)) / 3950) - 273.15, 2)


def make_segment(source):
    raw_t, raw_u, raw_i = source_discharge(source)
    raw_t = (raw_t - raw_t[0]).round(6)
    seconds = np.arange(int(np.floor(raw_t[-1])) + 1)
    voltage = np.interp(seconds, raw_t, raw_u)
    crossing = np.flatnonzero(voltage <= THRESHOLD_V)
    if not len(crossing):
        raise ValueError("Discharge never reaches the threshold")
    stop = int(crossing[0])
    active = POINTS - EMPTY_POINTS - OPEN_POINTS
    start = stop - active + 1
    if start < 0:
        raise ValueError("Insufficient discharge data before the threshold")
    t_s = np.arange(POINTS)
    keep = slice(start, stop + 1)
    selected_i = np.interp(seconds[keep], raw_t, raw_i)
    data = pd.DataFrame({
        "t_s": t_s,
        "U_V": np.r_[np.zeros(EMPTY_POINTS), voltage[keep], np.zeros(OPEN_POINTS)],
        "I_A": np.r_[np.zeros(EMPTY_POINTS), selected_i, np.zeros(OPEN_POINTS)],
        "state": np.repeat(["empty_model", "discharge", "open_model"], [EMPTY_POINTS, active, OPEN_POINTS]),
    })
    data["T_NTC_model_C"] = modeled_ntc(t_s)
    return data, start, stop


def write_dataset(source, out):
    data, start, stop = make_segment(source)
    out.mkdir(parents=True, exist_ok=True)
    csv_bytes = data.to_csv(index=False, float_format="%.6f", lineterminator="\n").encode()
    (out / "discharge_7000.csv").write_bytes(csv_bytes)
    meta = {
        "cell": "LG INR18650 MJ1 #3", "series": "S25", "source_step": 61,
        "source": "CUBE — LG INR18650 MJ1 Cell Ageing & Characterization Dataset. Aleksei A. Matskevich.",
        "doi": "https://doi.org/10.5281/zenodo.21699330",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "source_member": MEMBER, "source_csv_sha256": SOURCE_SHA256,
        "source_start_s_since_discharge": start, "source_threshold_s_since_discharge": stop,
        "period_s": 1, "rows": POINTS, "threshold_V": THRESHOLD_V,
        "first_discharge_s": EMPTY_POINTS, "first_open_s": POINTS - OPEN_POINTS,
        "empty_rows": EMPTY_POINTS, "open_rows": OPEN_POINTS,
        "method": "Ток и напряжение разряда интерполированы линейно. Последняя точка под нагрузкой — первое достижение 3,86 В сверху. Состояния empty_model и open_model задают 0 В и 0 А до установки и после обрыва.",
        "T_NTC_model_C": "Синтетическая температура окружающего воздуха около платы, °C. S25 задаёт фон 25 °C. Термостоянная 90 с, модель делителя NTC 10 кОм B3950 и 10-битного АЦП; параметры приняты для демонстрации.",
        "csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
    }
    (out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    write_dataset(args.source, args.out)
