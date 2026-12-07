"""Figures for the constant-current discharge interval of cell 3."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

BLUE = "#126067"
ORANGE = "#a44821"

def panel(ax, x, y, title, xlabel, ylabel, color):
    ax.plot(x, y, color=color, lw=2)
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel, xlim=(0, max(x)))
    ax.title.set_ha("left")
    ax.title.set_position((0, 1))
    ax.yaxis.set_major_locator(MaxNLocator(5))
    ax.grid(axis="y", alpha=.22)
    ax.spines[["top", "right"]].set_visible(False)

def plot_discharge(rows, charge, energy, folder):
    hours = rows.t_s / 3600
    current = rows.I_A.abs()
    time_label = "Время от начала участка, ч"
    fig, axes = plt.subplots(2, 1, figsize=(8.0, 5.0), sharex=True, layout="constrained")
    panel(axes[0], hours, rows.U_V, "Напряжение ячейки под нагрузкой", "", "U, В", BLUE)
    panel(axes[1], hours, current, "Ток разряда по модулю", time_label, "|I|, А", ORANGE)
    axes[1].set_ylim(0, .22)
    axes[1].set_yticks([0, .05, .10, .15, .20])
    axes[1].annotate("0,170 А", (hours.iloc[-1]*.6, current.iloc[-1]), xytext=(0, 6),
                     textcoords="offset points", color=ORANGE)
    fig.savefig(folder / "channels.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(9.2, 5.9), layout="constrained")
    panel(axes[0, 0], hours, current * rows.U_V, "Мощность разряда", time_label, "P, Вт", ORANGE)
    panel(axes[0, 1], charge, rows.U_V, "Разрядная кривая", "Отданный заряд, А·ч", "U, В", BLUE)
    panel(axes[1, 0], hours, charge, "Накопленный заряд", time_label, "Q, А·ч", BLUE)
    panel(axes[1, 1], hours, energy, "Накопленная энергия", time_label, "E, Вт·ч", ORANGE)
    for ax in axes[1]:
        ax.set_ylim(bottom=0)
    fig.savefig(folder / "discharge.png", dpi=160)
    plt.close(fig)
