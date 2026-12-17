"""Round 4 redraw (read-only inputs): Figure 6, controlled patient-overlap leakage-severity analysis.

Inputs: Figure_Library_NewPalette_v2/plot_data/F06/{all_stored_repeats,stored_across_repeat_summary}.csv.
Mean and SD are taken from the stored summary and asserted equal to a recomputation from the 10 repeats
and to Draft 08 Table 3. Neutral navy/grey (not Phase A/B colours: k=0 is not Phase A, k=7 is not Phase B).
"""
import sys, csv, statistics as st
from collections import defaultdict
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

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
NAVY, GREY, GRID = "#16115E", "#a9abb3", "#e6e6ea"

S = {int(r["severity_k"]): r for r in csv.DictReader(open(SRC / "F06/stored_across_repeat_summary.csv", encoding="utf-8"))}
A = list(csv.DictReader(open(SRC / "F06/all_stored_repeats.csv", encoding="utf-8")))
assert len(A) == 80 and sorted(S) == list(range(8))
T3 = {0: (4.454, .323, 5.924, .752), 1: (4.012, .422, 5.248, .836), 2: (3.814, .448, 5.029, .884), 3: (3.440, .248, 4.484, .401),
      4: (3.199, .278, 4.204, .438), 5: (2.928, .225, 3.901, .404), 6: (2.691, .136, 3.584, .333), 7: (2.387, .041, 3.110, .046)}
reps = defaultdict(dict)
for r in A:
    reps[r["repeat_seed"]][int(r["severity_k"])] = (float(r["pb_mae_mmol_L"]), float(r["pb_rmse_mmol_L"]))
assert len(reps) == 10 and all(sorted(d) == list(range(8)) for d in reps.values())
for k in range(8):
    m = [d[k][0] for d in reps.values()]; q = [d[k][1] for d in reps.values()]
    calc = (round(st.mean(m), 3), round(st.stdev(m), 3), round(st.mean(q), 3), round(st.stdev(q), 3))
    stored = tuple(round(float(S[k][c]), 3) for c in ("mean_pb_mae_mmol_L", "sd_pb_mae_mmol_L", "mean_pb_rmse_mmol_L", "sd_pb_rmse_mmol_L"))
    assert calc == stored == T3[k], (k, calc, stored)

ks = np.arange(8)
fig, axs = plt.subplots(1, 2, figsize=(180 / 25.4, 78 / 25.4), gridspec_kw={"wspace": 0.28})
for ax, (idx, mcol, scol, lab, letter) in zip(axs, ((0, "mean_pb_mae_mmol_L", "sd_pb_mae_mmol_L", "PB-MAE", "A"),
                                                     (1, "mean_pb_rmse_mmol_L", "sd_pb_rmse_mmol_L", "PB-RMSE", "B"))):
    for d in reps.values():
        ax.plot(ks, [d[k][idx] for k in ks], color=GREY, lw=0.6, zorder=1)
    mu = np.array([float(S[k][mcol]) for k in ks]); sd = np.array([float(S[k][scol]) for k in ks])
    ax.fill_between(ks, mu - sd, mu + sd, color=NAVY, alpha=0.15, lw=0, zorder=2)
    ax.plot(ks, mu, color=NAVY, lw=1.6, marker="o", ms=4.0, zorder=3)
    ax.text(-0.22, mu[0], f"{mu[0]:.3f}", ha="right", va="center", fontsize=8.5, color=NAVY)
    ax.text(7.22, mu[7], f"{mu[7]:.3f}", ha="left", va="center", fontsize=8.5, color=NAVY)
    ax.set_xlim(-1.75, 8.05); ax.set_xticks(ks)
    ax.set_xlabel("Test patients represented in training, $k$ (of 7)"); ax.set_ylabel(f"{lab} (mmol/L)")
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_title(f"$\\bf{{{letter}}}$  {lab}", loc="left", pad=4)
handles = [Line2D([], [], color=GREY, lw=0.8), Line2D([], [], color=NAVY, lw=1.6, marker="o", ms=4.0),
           Patch(facecolor=NAVY, alpha=0.15, lw=0)]
fig.legend(handles, ["Individual repeat (n = 10)", "Mean across repeats", "±1 repeat SD"], loc="lower center", ncol=3,
           frameon=False, bbox_to_anchor=(0.5, -0.12))
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"Figure6_Controlled_overlap_v1.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
print("saved")
