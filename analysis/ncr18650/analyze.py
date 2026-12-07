"""Reproduce the analysis of the 7 December Li-Act recording."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
out = root / "results"
out.mkdir(exist_ok=True)
log = pd.read_csv(root / "data/run.csv")
active = log[log.current_A > 0].copy()
if not np.all(np.diff(active.board_ms) == 500):
    raise ValueError("Expected one continuous discharge interval")
t = (active.board_ms.to_numpy() - active.board_ms.iloc[0]) / 1000
u = active.bus_voltage_V.to_numpy()
i = active.current_A.to_numpy()
temp = active.temp_est_C.to_numpy()
est = active.current_source.eq("estimated_load").to_numpy()
assert np.allclose(i[est], u[est]/active.load_ohm[est])
assert np.allclose(i[~est], active.current_measured_A[~est])
def integrate(y):
    return np.r_[0, np.cumsum((y[:-1]+y[1:]) / 2 * np.diff(t) / 3600)]
power = u*i
q, e = integrate(i), integrate(power)
q_model, e_model = integrate(i*est)[-1], integrate(power*est)[-1]
stats = dict(rows=len(log), active_rows=len(active), duration_s=t[-1], model_rows=int(est.sum()),
             shunt_rows=int((~est).sum()), Q_Ah=q[-1], E_Wh=e[-1], model_Q_Ah=q_model,
             model_E_Wh=e_model, shunt_Q_Ah=q[-1]-q_model, shunt_E_Wh=e[-1]-e_model,
             mean_I_A=q[-1]*3600/t[-1], mean_P_W=e[-1]*3600/t[-1], peak_P_W=power.max(),
             peak_T_C=temp.max(), first_peak_T_s=t[temp.argmax()], start_T_C=temp[0], end_T_C=temp[-1])
(out/"summary.json").write_text(json.dumps(stats, indent=2)+"\n")
print(stats)
for name, series in [
    ("channels", [(u,"Напряжение шины, В"),(i,"Ток, А"),(temp,"Температура NTC, °C")]),
    ("integrals", [(power,"Мощность UI, Вт"),(q,"Отданный заряд, А·ч"),(e,"Энергия, Вт·ч")])]:
    fig, axes = plt.subplots(3, 1, figsize=(8,5.6),sharex=True,layout="constrained")
    for ax,(y,label) in zip(axes,series):
        if label == "Ток, А":
            for mask, color, title in [(est,"#a34c20","Расчёт U/R"),(~est,"#126067","Шунт")]:
                ax.plot(t[mask]/60,y[mask],color=color,label=title)
            ax.legend(frameon=False)
        else:
            ax.plot(t/60,y,color="#126067")
        ax.axvline(t[~est][0]/60,color="0.5",lw=1,ls="--")
        ax.set_ylabel(label)
        ax.grid(axis="y",alpha=.22)
    axes[-1].set_xlabel("Время от начала активного участка, мин")
    fig.savefig(out/(name+".png"),dpi=155)
    plt.close(fig)
