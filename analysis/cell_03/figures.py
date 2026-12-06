"""Figures used in the editable Li-Act report."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter, MaxNLocator

BLUE, ORANGE, GRAY = "#155e82", "#ad5125", "#586773"
SERIES_COLORS = {"S25": BLUE, "S30": ORANGE, "S35": "#267863"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11.5,
    "axes.labelcolor": "#22353b", "text.color": "#22353b", "axes.edgecolor": "#9eacb0",
    "xtick.color": "#46565b", "ytick.color": "#46565b", "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False})


def format_axis(ax):
    number = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ",").replace("-", "−"))
    ax.xaxis.set_major_formatter(number)
    ax.yaxis.set_major_formatter(number)
    ax.grid(axis="y", alpha=.2, linewidth=.7)
    ax.set_axisbelow(True)
    ax.tick_params(length=3)


def save(fig, path):
    fig.savefig(path, dpi=185, facecolor="white", metadata={"Software": "Li-Act"})
    plt.close(fig)


def plot_cycle(curves, path):
    fig, axes = plt.subplots(2, 1, figsize=(9.0, 4.65), sharex=True,
                             gridspec_kw={"height_ratios": [1.65, 1]}, layout="constrained")
    start = curves["discharge"].t_s.iloc[0]
    for phase, label, color in [("discharge", "Разряд", BLUE), ("rest", "Пауза", GRAY),
                                ("charge", "Заряд", ORANGE)]:
        phase_data = curves[phase]
        hour = (phase_data.t_s - start) / 3600
        axes[0].plot(hour, phase_data.U_V, color=color, linewidth=1.9, label=label)
        axes[1].plot(hour, phase_data.I_A, color=color, linewidth=1.9)
    for ax in axes:
        format_axis(ax)
        ax.margins(x=.012)
    axes[0].set_ylabel("Напряжение, В")
    axes[0].legend(ncol=3, loc="upper center", bbox_to_anchor=(.5, 1.24))
    axes[1].set_yticks([-.17, 0, .17])
    axes[1].set_ylim(-.215, .215)
    axes[1].set(xlabel="Время от начала разряда, ч", ylabel="Ток, А")
    save(fig, path)


def plot_delivery(discharge, cutoffs, path):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.55), layout="constrained")
    hour = discharge.elapsed_s / 3600
    cuts = cutoffs.loc[cutoffs.series.eq("S25")].set_index("cutoff_V")
    x = cuts.loc[3.20, "elapsed_h"]
    specs = [("Q_Ah", "Q_delivered_Ah", "Отданный заряд, А·ч", BLUE),
             ("E_Wh", "E_delivered_Wh", "Отданная энергия, Вт·ч", ORANGE)]
    for ax, (field, cut_field, label, color) in zip(axes, specs):
        format_axis(ax)
        ax.plot(hour, discharge[field], color=color, linewidth=2)
        ax.axvline(x, color=GRAY, linestyle="--", linewidth=1)
        ax.scatter([x, hour.iloc[-1]], [cuts.loc[3.20, cut_field], discharge[field].iloc[-1]],
                   color=color, s=22, zorder=4)
        ax.text(x-.45, .11 * discharge[field].iloc[-1], "3,20 В", ha="right", color=GRAY)
        ax.set(xlabel="Время разряда, ч", ylabel=label)
        ax.set_xlim(0, 19.2)
        ax.set_ylim(bottom=0)
        ax.xaxis.set_major_locator(MaxNLocator(5, integer=True))
    save(fig, path)


def plot_pulses(trace, pulses, step, path):
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.0, 3.85), layout="constrained")
    for ax in (a, b):
        format_axis(ax)
    sample = pulses.loc[(pulses.series == "S25") & (pulses.step == step)].iloc[0]
    a.axvspan(0, sample.loaded_span_s, color=BLUE, alpha=.10, label="Нагрузка")
    a.plot(trace.elapsed_s, trace.U_V, color=BLUE, linewidth=1.8)
    a.scatter([10], [sample.U10_V], color=ORANGE, s=35, zorder=4)
    a.annotate("10 с", (10, sample.U10_V), xytext=(12, 12), textcoords="offset points", color=ORANGE)
    a.set(xlabel="Время от включения, с", ylabel="Напряжение, В")
    a.legend(loc="lower right")
    a.set_title("Импульс № 16, S25", loc="left", fontsize=12, fontweight="bold")
    for name, marker in zip(SERIES_COLORS, ("o", "s", "^")):
        data = pulses.loc[pulses.series.eq(name)].sort_values("pre_U_V")
        b.plot(data.pre_U_V, data.R10_mOhm, label=name, color=SERIES_COLORS[name],
               marker=marker, markersize=3.0, linewidth=1.15)
    b.set(xlabel="Напряжение до импульса, В", ylabel="Сопротивление за 10 с, мОм")
    b.set_title("27 импульсов в каждой серии", loc="left", fontsize=12, fontweight="bold")
    b.legend(loc="upper left", handlelength=1.4)
    save(fig, path)


def plot_window(curve, estimates, path):
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.0, 3.65), layout="constrained")
    for ax in (a, b):
        format_axis(ax)
    ref = estimates.loc[estimates.role.eq("reference")].iloc[0]
    high, low = ref.window_high_V, ref.window_low_V
    a.plot(curve.elapsed_s / 3600, curve.U_V, color="#89969c", linewidth=1.6)
    within = curve.U_V.between(low, high)
    a.axhspan(low, high, color=BLUE, alpha=.09)
    a.plot(curve.elapsed_s[within] / 3600, curve.U_V[within], color=BLUE, linewidth=3)
    a.set(xlabel="Время разряда, ч", ylabel="Напряжение, В")
    a.text(.04, .065, "3,90–3,70 В", transform=a.transAxes, color=BLUE, fontweight="bold")
    a.set_title("Участок на кривой S25", loc="left", fontsize=12, fontweight="bold")
    checks = estimates.loc[estimates.role.eq("check")]
    x = np.arange(len(checks))
    b.bar(x-.17, checks.error_mAh, .32, color=BLUE, label="По участку")
    b.bar(x+.17, checks.baseline_error_mAh, .32, color="#9ba9ae", label="Ёмкость S25")
    b.axhline(0, color=GRAY, linewidth=.7)
    b.set_xticks(x, checks.series.tolist())
    b.set(xlabel="Проверочная серия", ylabel="Оценка минус полный разряд, мА·ч")
    b.margins(x=.29, y=.28)
    b.set_title("Ошибка оценки", loc="left", fontsize=12, fontweight="bold")
    b.legend(loc="best", fontsize=10)
    save(fig, path)
