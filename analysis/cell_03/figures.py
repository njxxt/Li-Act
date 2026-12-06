"""Plots for the 7,000-point discharge segment."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


def plot_discharge(rows, live, charge, energy, path):
    with plt.rc_context({"font.size": 11, "font.family": "DejaVu Sans"}):
        blue, orange, gray = "#185c7c", "#ad5125", "#617078"
        fig = plt.figure(figsize=(9.25, 5.2))
        grid = fig.add_gridspec(2, 2, left=.10, right=.985, bottom=.105, top=.92,
                               wspace=.34, hspace=.82, height_ratios=(1.03, 1))
        active_u = fig.add_subplot(grid[0, 0])
        zoom = grid[0, 1].subgridspec(2, 2, hspace=.18, wspace=.23)
        switches = []
        for column in range(2):
            top = fig.add_subplot(zoom[0, column])
            bottom = fig.add_subplot(zoom[1, column], sharex=top)
            switches.append((top, bottom))
        total_q = fig.add_subplot(grid[1, 0])
        total_e = fig.add_subplot(grid[1, 1])
        fmt = FuncFormatter(lambda x, _: f"{x:g}".replace(".", ",").replace("-", "−"))
        for ax in fig.axes:
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["bottom", "left"]].set_color("#a1afb4")
            ax.tick_params(length=3, colors="#46565b")
            ax.yaxis.set_major_formatter(fmt)
            ax.grid(axis="y", alpha=.2, linewidth=.7)
            ax.set_axisbelow(True)

        active_u.plot(live.t_s/60, live.U_V, color=blue, linewidth=1.8)
        active_u.scatter(live.t_s.iloc[[0, -1]]/60, live.U_V.iloc[[0, -1]], s=17,
                         color=blue, zorder=3)
        active_u.set(ylabel="Напряжение, В", xlabel="Время участка, мин", ylim=(3.848, 3.967))
        active_u.set_yticks([3.86, 3.89, 3.92, 3.95])
        active_u.set_title("Напряжение под нагрузкой", loc="left", fontsize=12, weight="bold")

        insertion = int(live.t_s.iloc[0])
        event = int(live.t_s.iloc[-1]) + 1
        for (u_ax, i_ax), time, title in zip(switches, (insertion, event), ("Установка", "Обрыв")):
            window = rows.loc[rows.t_s.between(time-4, time+4)]
            for ax, values, color in [(u_ax, window.U_V, blue), (i_ax, window.I_A, orange)]:
                ax.axvline(time, color=gray, linestyle="--", linewidth=1)
                ax.step(window.t_s, values, where="post", color=color, linewidth=1.6)
                ax.set_xlim(time-4, time+4)
            u_ax.set(ylim=(-.55, 4.5), yticks=[0, 4])
            i_ax.set(ylim=(-.195, .027), yticks=[-.17, 0], xlabel="Время, с")
            i_ax.set_xticks([time-4, time, time+4])
            u_ax.tick_params(axis="x", labelbottom=False, length=0)
            u_ax.set_title(title, fontsize=11, weight="bold")
        switches[0][0].set_ylabel("U, В")
        switches[0][1].set_ylabel("I, А")
        for ax in switches[1]:
            ax.tick_params(axis="y", labelleft=False)
        for ax, curve, label, color in [(total_q, 1000*charge, "Заряд, мА·ч", blue),
                                        (total_e, energy, "Энергия, Вт·ч", orange)]:
            ax.plot(rows.t_s/60, curve, color=color, linewidth=1.8)
            ax.axvline(event/60, color=gray, linestyle="--", linewidth=1)
            ax.set(ylabel=label, xlabel="Время участка, мин")
            ax.set_ylim(bottom=0)
        total_q.set_title("Отданный заряд", loc="left", fontsize=12, weight="bold")
        total_e.set_title("Отданная энергия", loc="left", fontsize=12, weight="bold")
        for ax in (active_u, total_q, total_e):
            ax.set_xlim(-1, rows.t_s.iloc[-1]/60+1)
            ax.set_xticks([0, 30, 60, 90, 115])
        fig.savefig(path, dpi=185, bbox_inches="tight", pad_inches=.085,
                    facecolor="white", metadata={"Software": "Li-Act"})
        plt.close(fig)
