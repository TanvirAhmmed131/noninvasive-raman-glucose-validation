"""Round 3 redraw (read-only input): Figure 5, headline errors vs each phase's own mean comparator.

Input: Figure_Library_NewPalette_v2/plot_data/F03/headline_and_own_baseline.csv (stored values only).
Differences are the stored full-precision procedure-minus-comparator values, rounded to 3 decimals and
asserted equal to Draft 08 Table 2 Panel B. Phase colours: A navy, B red, C green; comparators yellow.
"""
import sys, csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.legend_handler import HandlerTuple

SRC = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
FONT = "Times New Roman"
mpl.rcParams.update({
    "font.family": FONT, "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "mathtext.fontset": "custom", "mathtext.rm": FONT, "mathtext.it": f"{FONT}:italic", "mathtext.bf": f"{FONT}:bold",
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "axes.unicode_minus": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.7,
    "xtick.major.width": 0.7, "ytick.major.width": 0.7, "xtick.major.size": 3, "ytick.major.size": 3,
    "savefig.facecolor": "white",
})
NAVY, RED, GREEN, YELLOW, GREY, GRID = "#16115E", "#E00000", "#396000", "#FFD444", "#9a9ca3", "#e6e6ea"

rows = list(csv.DictReader(open(SRC / "F03/headline_and_own_baseline.csv", encoding="utf-8")))
assert len(rows) == 6
data = {(r["phase"], r["metric"]): r for r in rows}
EXPECT = {  # Draft 08 Table 2 Panel B: procedure, comparator, stored difference
    ("A", "pb_mae_mmol_L"): ("3.452", "3.340", "+0.111"), ("A", "pb_rmse_mmol_L"): ("4.431", "4.205", "+0.225"),
    ("B", "pb_mae_mmol_L"): ("2.323", "2.915", "-0.593"), ("B", "pb_rmse_mmol_L"): ("3.041", "3.757", "-0.716"),
    ("C", "pb_mae_mmol_L"): ("2.506", "2.981", "-0.475"), ("C", "pb_rmse_mmol_L"): ("3.429", "3.859", "-0.430"),
}


def r3(x, sign=False):
    q = Decimal(x).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return (f"{q:+.3f}" if sign else f"{q:.3f}")


for k, (p, c, d) in EXPECT.items():
    r = data[k]
    assert (r3(r["procedure"]), r3(r["baseline"]), r3(r["stored_procedure_minus_baseline"], True)) == (p, c, d), (k, r)

PANELS = [("A", "Phase A: unseen patients", "vs training mean of each outer fold", NAVY, "o"),
          ("B", "Phase B: leakage stress test", "vs patient's own development mean", RED, "s"),
          ("C", "Phase C: later days, per patient", "vs patient's own calibration mean", GREEN, "^")]
fig, axs = plt.subplots(1, 3, figsize=(180 / 25.4, 74 / 25.4), sharey=True, gridspec_kw={"wspace": 0.12})
for ax, (ph, ttl, sub, col, mk) in zip(axs, PANELS):
    for i, metric in enumerate(("pb_mae_mmol_L", "pb_rmse_mmol_L")):
        r = data[(ph, metric)]
        yp, yc = float(r["procedure"]), float(r["baseline"])
        xp, xc = i + 1 - 0.13, i + 1 + 0.13
        ax.plot([xp, xc], [yp, yc], color=GREY, lw=1.0, zorder=2)
        ax.plot([xp], [yp], marker=mk, ms=7.5 if mk != "^" else 8.5, color=col, mec=col, ls="none", zorder=3)
        ax.plot([xc], [yc], marker="D", ms=6.8, mfc=YELLOW, mec=NAVY, mew=0.8, ls="none", zorder=3)
        ax.text((xp + xc) / 2, max(yp, yc) + 0.32, r3(r["stored_procedure_minus_baseline"], True).replace("-", "−"),
                ha="center", va="bottom", fontsize=8.5)
    ax.set_xlim(0.45, 2.55); ax.set_xticks([1, 2]); ax.set_xticklabels(["PB-MAE", "PB-RMSE"])
    ax.set_ylim(0, 5.3); ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_title(f"$\\bf{{{ph}}}$  {ttl}", loc="left", pad=15)
    ax.text(0.0, 1.025, sub, transform=ax.transAxes, ha="left", va="bottom", fontsize=8.5, color="#3a3c44")
axs[0].set_ylabel("Error (mmol/L)")
proc = tuple(Line2D([], [], marker=m, ms=6.5, color=c, ls="none") for c, m in ((NAVY, "o"), (RED, "s"), (GREEN, "^")))
comp = Line2D([], [], marker="D", ms=6, mfc=YELLOW, mec=NAVY, mew=0.8, ls="none")
blank = Line2D([], [], ls="none")
fig.legend([proc, comp, blank], ["Selected procedure", "Own mean comparator", "Values: procedure − comparator (mmol/L)"], handler_map={tuple: HandlerTuple(ndivide=None, pad=0.6)},
           loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.11), handlelength=3.6, columnspacing=1.4, handletextpad=0.5)
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"Figure5_Mean_baselines_v1.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
print("saved")
