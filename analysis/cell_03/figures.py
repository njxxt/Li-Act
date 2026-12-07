"""Electrical measurements, integrated quantities and modeled NTC readings."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_discharge(rows, charge, energy, folder):
    hours = rows.t_s / 3600
    power = -rows.U_V * rows.I_A
    panels = [
        ("discharge.png", [(hours, rows.U_V, "Время, ч", "Напряжение, В"),
                           (hours, charge, "Время, ч", "Отданный заряд, А·ч"),
                           (hours, energy, "Время, ч", "Отданная энергия, Вт·ч"),
                           (charge, rows.U_V, "Отданный заряд, А·ч", "Напряжение, В")]),
        ("channels.png", [(hours, rows.I_A, "Время, ч", "Ток, А"),
                          (hours, power, "Время, ч", "Мощность, Вт"),
                          (hours, rows.T_NTC_model_C, "Время, ч", "Модель NTC, °C")])]
    for name, plots in panels:
        shape = (2, 2) if len(plots) == 4 else (3, 1)
        fig, axes = plt.subplots(*shape, figsize=(9, 6), layout="constrained")
        for ax, (x, y, xlabel, ylabel) in zip(axes.flat, plots):
            ax.plot(x, y, color="#1e607c", linewidth=.7 if "NTC" in ylabel else 1.7)
            ax.set(xlabel=xlabel, ylabel=ylabel, xlim=(x.iloc[0] if hasattr(x, "iloc") else x[0], x.max()))
            if ylabel == "Ток, А":
                ax.set_ylim(y.min()-.01, y.max()+.01)
            ax.grid(alpha=.22)
            ax.spines[["right","top"]].set_visible(False)
        fig.savefig(folder / name, dpi=145)
        plt.close(fig)
