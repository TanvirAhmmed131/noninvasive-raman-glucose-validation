"""Round 6 redraw (read-only inputs): Figure 8, Phase C design, per-patient errors and three example patients.

Inputs: Figure_Library_NewPalette_v2/plot_data/F09/*.csv. Per-patient model and baseline MAEs are recomputed
from the 666 stored validation rows and asserted equal to the stored pairs; PB-MAE/PB-RMSE asserted equal to
Draft 08 (2.506 / 3.429; baseline 2.981). Example selection (ranks 9, 17, 25) re-derived and asserted.
Palette: calibration navy, validation green, unused grey, Phase C green triangles, baseline yellow.
"""
import sys, csv, math, statistics as st
from collections import defaultdict
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

SRC = Path(sys.argv[1]) / "F09"; OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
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
NAVY, GREEN, YELLOW, GREY, LGREY, GRID = "#16115E", "#396000", "#FFD444", "#8c8f99", "#d4d5db", "#e6e6ea"

rd = lambda f: list(csv.DictReader(open(SRC / f, encoding="utf-8")))
S = {int(r["patient_id"]): r for r in rd("stored_temporal_patient_summary.csv")}
elig = sorted(p for p in S if S[p]["benchmark_patient_eligible"] == "True")
assert len(elig) == 33 and sorted(set(S) - set(elig)) == [18, 29]
assert all(S[p]["calibration_day_count"] == "25" and S[p]["validation_day_count"] == "5" for p in elig)
M = {int(r["patient_id"]): r for r in rd("all_patient_mae_pairs.csv")}
assert sorted(M) == elig
seq = defaultdict(list)
for r in rd("all_patient_sequences.csv"):
    seq[int(r["patient_id"])].append(r)
assert sum(len(v) for v in seq.values()) == 666 and sorted(seq) == elig
for p in elig:
    rs = seq[p]
    mae = st.mean(abs(float(r["prediction_mmol_L"]) - float(r["glucose_mmol_L"])) for r in rs)
    bae = st.mean(abs(float(r["calibration_mean_mmol_L"]) - float(r["glucose_mmol_L"])) for r in rs)
    assert abs(mae - float(M[p]["model_mae_mmol_L"])) < 1e-9 and abs(bae - float(M[p]["baseline_mae_mmol_L"])) < 1e-9
pbmae = st.mean(float(M[p]["model_mae_mmol_L"]) for p in elig)
pbrmse = math.sqrt(st.mean(st.mean((float(r["prediction_mmol_L"]) - float(r["glucose_mmol_L"])) ** 2 for r in seq[p]) for p in elig))
base = st.mean(float(M[p]["baseline_mae_mmol_L"]) for p in elig)
assert (round(pbmae, 3), round(pbrmse, 3), round(base, 3)) == (2.506, 3.429, 2.981)
ranked = sorted(elig, key=lambda p: (float(M[p]["model_mae_mmol_L"]), p))
EX = [(9, ranked[8]), (17, ranked[16]), (25, ranked[24])]
assert [p for _, p in EX] == [27, 26, 6]
assert [(r["rank"], r["patient_id"]) for r in rd("mae_display_selection.csv") if r["selected"] == "True"] == [("9", "27"), ("17", "26"), ("25", "6")]

fig = plt.figure(figsize=(180 / 25.4, 205 / 25.4))
gs = fig.add_gridspec(5, 1, height_ratios=[0.30, 1.05, 0.78, 0.78, 0.78], hspace=0.55)

# ---------------------------------------------------------------- A: timeline
ax = fig.add_subplot(gs[0]); ax.set_xlim(0, 36.5); ax.set_ylim(0, 1); ax.axis("off")
cw, gap = 1.0, 0.18
for d in range(25):
    ax.add_patch(Rectangle((d * cw, 0.12), cw - gap, 0.42, fc=NAVY, ec="none"))
ax.text(28.1, 0.33, "···", ha="center", va="center", fontsize=14, color=GREY)
for d in range(5):
    ax.add_patch(Rectangle((31.3 + d * cw, 0.12), cw - gap, 0.42, fc=GREEN, ec="none"))
ax.text(12.4, 0.72, "Calibration: first 25 observed days", ha="center", va="bottom", fontsize=8.5, color=NAVY)
ax.text(28.1, 0.72, "Unused (if any)", ha="center", va="bottom", fontsize=8.5, color=GREY)
ax.text(33.7, 0.72, "Validation: last 5", ha="center", va="bottom", fontsize=8.5, color=GREEN)
ax.set_title("$\\bf{A}$  Phase C design (each eligible patient; one cell = one observed day)", loc="left", pad=6)

# ---------------------------------------------------------------- B: per-patient MAE vs calibration mean
bx = fig.add_subplot(gs[1])
for p in elig:
    m, b = float(M[p]["model_mae_mmol_L"]), float(M[p]["baseline_mae_mmol_L"])
    bx.plot([p, p], [m, b], color=LGREY, lw=1.0, zorder=1)
    bx.plot([p], [b], "D", ms=5.2, mfc=YELLOW, mec=NAVY, mew=0.7, zorder=3)
    bx.plot([p], [m], "^", ms=6.0, color=GREEN, zorder=4)
for p in (18, 29):
    bx.plot([p], [0.55], "x", ms=5, color=GREY, mew=1.0)
bx.set_xlim(0.3, 35.7); bx.set_xticks(range(1, 36, 2)); bx.set_ylim(0.3, 6.3)
bx.set_xlabel("Patient ID"); bx.set_ylabel("MAE (mmol/L)")
bx.grid(axis="y", color=GRID, lw=0.6); bx.set_axisbelow(True)
bx.legend([Line2D([], [], marker="^", ms=6, color=GREEN, ls="none"),
           Line2D([], [], marker="D", ms=5.2, mfc=YELLOW, mec=NAVY, mew=0.7, ls="none")],
          ["Phase C model", "Calibration-mean baseline"], loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, frameon=False)
bx.set_title("$\\bf{B}$  Validation MAE per patient", loc="left", pad=4)

# ---------------------------------------------------------------- C-E: example patients, shared y
allv = [float(r[k]) for _, p in EX for r in seq[p] for k in ("glucose_mmol_L", "prediction_mmol_L", "calibration_mean_mmol_L")]
ylo, yhi = math.floor(min(allv)) - 1, math.ceil(max(allv)) + 1
axes = []
for i, (rank, p) in enumerate(EX):
    cx = fig.add_subplot(gs[2 + i], sharex=axes[0] if axes else None); axes.append(cx)
    rs = sorted(seq[p], key=lambda r: int(r["observation_index"]))
    idx = np.array([int(r["observation_index"]) for r in rs]); assert list(idx) == list(range(1, len(rs) + 1))
    days = [int(r["analysis_day"]) for r in rs]
    for j in range(1, len(days)):
        if days[j] != days[j - 1]:
            cx.axvline(j + 0.5, color=GREY, lw=0.7, ls=(0, (1.5, 2)))
    cm = float(rs[0]["calibration_mean_mmol_L"]); assert all(float(r["calibration_mean_mmol_L"]) == cm for r in rs)
    cx.axhline(cm, color=NAVY, lw=2.6, zorder=1); cx.axhline(cm, color=YELLOW, lw=1.6, zorder=2)
    cx.plot(idx, [float(r["glucose_mmol_L"]) for r in rs], "o", ms=4.2, color=NAVY, zorder=3)
    cx.plot(idx, [float(r["prediction_mmol_L"]) for r in rs], "^", ms=5.0, mfc="white", mec=GREEN, mew=1.0, zorder=4)
    cx.set_ylim(ylo, yhi); cx.set_xlim(0.3, len(rs) + 0.7); cx.set_xticks([1, 5, 10, 15, 20])
    cx.set_ylabel("Glucose (mmol/L)"); cx.grid(axis="y", color=GRID, lw=0.6); cx.set_axisbelow(True)
    cx.set_title(f"$\\bf{{{'CDE'[i]}}}$  Patient {p} (MAE rank {rank} of 33)", loc="left", pad=4)
    if i < 2:
        plt.setp(cx.get_xticklabels(), visible=False)
axes[-1].set_xlabel("Validation spectrum (in time order; dotted lines separate observed days)")
axes[-1].legend([Line2D([], [], marker="o", ms=4.2, color=NAVY, ls="none"),
                Line2D([], [], marker="^", ms=5, mfc="white", mec=GREEN, mew=1.0, ls="none"),
                (Line2D([], [], color=NAVY, lw=2.6), Line2D([], [], color=YELLOW, lw=1.6))],
               ["Reference glucose", "Prediction", "Calibration mean"],
               handler_map={tuple: mpl.legend_handler.HandlerTuple(ndivide=1)},
               loc="upper center", bbox_to_anchor=(0.5, -0.38), ncol=3, frameon=False)
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"Figure8_PhaseC_v1.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
print("saved; y range", ylo, yhi)
