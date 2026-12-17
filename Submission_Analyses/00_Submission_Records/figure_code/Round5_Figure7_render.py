"""Round 5 redraw (read-only inputs): Figure 7, subject-fingerprint analysis (side-by-side layout).

Inputs: Figure_Library_NewPalette_v2/plot_data/F07/{stored_patient_summary,identification_counts,
identification_row_percent,stored_headline}.csv and authoritative_accuracy.json. Accuracies and similarity
summaries are recomputed from the stored per-patient rows / counts and asserted equal to the stored headline.
"""
import sys, csv, json, statistics as st
from collections import defaultdict
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

SRC = Path(sys.argv[1]) / "F07"; OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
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
NAVY, GREY, GRID, DARK = "#16115E", "#7a7d87", "#e6e6ea", "#3a3c44"

rd = lambda f: list(csv.DictReader(open(SRC / f, encoding="utf-8")))
P = {int(r["patient_id"]): r for r in rd("stored_patient_summary.csv")}
H = rd("stored_headline.csv")[0]
AUTH = json.load(open(SRC / "authoritative_accuracy.json", encoding="utf-8"))
assert sorted(P) == list(range(1, 36)) and H["number_of_patient_days"] == "1065"
cnt = np.zeros((35, 35), int)
for r in rd("identification_counts.csv"):
    cnt[int(r["true_patient_id"]) - 1, int(r["predicted_patient_id"]) - 1] = int(r["count"])
pct = np.zeros((35, 35))
for r in rd("identification_row_percent.csv"):
    pct[int(r["true_patient_id"]) - 1, int(r["predicted_patient_id"]) - 1] = float(r["row_percent"])
rows = cnt.sum(1)
assert cnt.sum() == 1065 and all(rows[p - 1] == int(P[p]["n_observed_days"]) for p in P)
assert np.allclose(pct, 100 * cnt / rows[:, None])
macro = float(np.mean(np.diag(cnt) / rows)); pooled = float(np.trace(cnt) / cnt.sum())
assert abs(macro - AUTH["patient_macro_top1_identification_accuracy"]) < 1e-12 and abs(pooled - AUTH["pooled_patient_day_top1_accuracy"]) < 1e-12
assert (round(macro, 3), round(pooled, 3)) == (0.837, 0.840)
win = np.array([float(P[p]["mean_within_patient_similarity"]) for p in range(1, 36)])
btw = np.array([float(P[p]["mean_between_patient_similarity"]) for p in range(1, 36)])
assert abs(win.mean() - float(H["patient_macro_mean_within_patient_similarity"])) < 1e-9
assert abs(btw.mean() - float(H["patient_macro_mean_between_patient_similarity"])) < 1e-9
assert (win > btw).all()
chance = float(H["random_chance_top1_accuracy"]); assert abs(chance - 1 / 35) < 1e-12

fig = plt.figure(figsize=(170 / 25.4, 178 / 25.4))
gs = fig.add_gridspec(2, 1, height_ratios=[0.52, 1.0], hspace=0.30)
ax = fig.add_subplot(gs[0, 0])
gsb = gs[1, 0].subgridspec(1, 3, width_ratios=[0.20, 1.0, 0.20])
pid = np.arange(1, 36)
ax.plot(pid, win, "o", ms=4.2, color=NAVY, label="Own patient (other days)", zorder=3)
ax.plot(pid, btw, "s", ms=3.8, color=GREY, label="Other patients (mean of 34)", zorder=3)
ax.set_xlim(0, 36); ax.set_xticks([1, 5, 10, 15, 20, 25, 30, 35]); ax.set_ylim(0.83, 1.006)
ax.set_xlabel("Patient ID"); ax.set_ylabel("Mean Pearson similarity")
ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
ax.legend(loc="lower center", bbox_to_anchor=(0.43, 0.0), ncol=1, frameon=False, handletextpad=0.3, columnspacing=1.6)
ax.set_title("$\\bf{A}$  Spectral similarity of held-out days", loc="left", pad=4)

bx = fig.add_subplot(gsb[0, 1])
cmap = LinearSegmentedColormap.from_list("w2navy", ["#ffffff", NAVY])
im = bx.imshow(pct, cmap=cmap, vmin=0, vmax=100, extent=(0.5, 35.5, 35.5, 0.5), interpolation="nearest", aspect="equal")
ticks = [1, 5, 10, 15, 20, 25, 30, 35]
bx.set_xticks(ticks); bx.set_yticks(ticks)
bx.set_xlabel("Assigned patient ID"); bx.set_ylabel("True patient ID")
for s in ("top", "right"):
    bx.spines[s].set_visible(True)
bx.set_title("$\\bf{B}$  Patient identification", loc="left", pad=15)
bx.text(0.0, 1.02, f"Top-1 accuracy {macro:.3f} (patient-macro), {pooled:.3f} (pooled); chance {chance:.3f}",
        transform=bx.transAxes, ha="left", va="bottom", fontsize=8.0, color=DARK)
cb = fig.colorbar(im, ax=bx, fraction=0.046, pad=0.04); cb.set_label("Held-out days assigned (%)"); cb.outline.set_linewidth(0.6)
cb.set_ticks([0, 25, 50, 75, 100])
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"Figure7_Subject_fingerprint_v1.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
print("saved", round(macro, 6), round(pooled, 6))
