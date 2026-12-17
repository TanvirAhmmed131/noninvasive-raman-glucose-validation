"""Round 7 redraws (read-only inputs): Figure 9 (external replication) and S2 Fig (PLS coefficient concordance).

Inputs: Figure_Library_NewPalette_v2/plot_data/F08/external_stored_harmonization.csv and F10/*.csv.
Fig 9 values asserted equal to Draft 08 Table 4. S2 statistics recomputed from the stored fold-4/fold-5
coefficients and asserted equal to Draft 08 (Pearson 0.634, Spearman 0.298, sign 72.2%, top-k 20/22/36%);
consensus asserted equal to the mean of the two max-normalized absolute coefficient curves.
"""
import sys, csv
from pathlib import Path
import numpy as np
from scipy.stats import pearsonr, spearmanr
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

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
NAVY, RED, GREEN, GREY, LGREY, GRID = "#16115E", "#E00000", "#396000", "#8c8f99", "#b9bbc2", "#e6e6ea"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))

# ------------------------------------------------------------------ Figure 9
H = rd(SRC / "F08/external_stored_harmonization.csv")
val = {(r["analysis"], r["regime"], r["metric"]): float(r["mmol_L"]) for r in H if r["regime"] in ("0", "1", "contrast")}
ROWS = [("Primary", "Primary full-training\n(45 participants, 353 spectra)"),
        ("Matched training count", "Matched training count\n(45, 353)"),
        ("Provenance exclusion", "Provenance exclusion\n(37, 290)")]
EXPECT = {"Primary": (3.004, 3.934, 2.080, 2.832, 0.924, 1.101),
          "Matched training count": (3.065, 4.000, 2.107, 2.867, 0.958, 1.132),
          "Provenance exclusion": (3.201, 4.223, 1.922, 2.567, 1.279, 1.655)}
for a, _ in ROWS:
    got = tuple(round(val[(a, g, m)], 3) for g, m in (("0", "PB_MAE"), ("0", "PB_RMSE"), ("1", "PB_MAE"), ("1", "PB_RMSE"),
                                                      ("contrast", "D_MAE"), ("contrast", "D_RMSE")))
    assert got == EXPECT[a], (a, got)
    assert abs((val[(a, "0", "PB_MAE")] - val[(a, "1", "PB_MAE")]) - val[(a, "contrast", "D_MAE")]) < 1e-9
    assert abs((val[(a, "0", "PB_RMSE")] - val[(a, "1", "PB_RMSE")]) - val[(a, "contrast", "D_RMSE")]) < 1e-9
assert [(r["participants"], r["spectra"]) for r in H if r["analysis"] == "Provenance exclusion" and r["regime"] == "0"][0] == ("37", "290")

fig, axs = plt.subplots(1, 2, figsize=(180 / 25.4, 62 / 25.4), sharey=True, gridspec_kw={"wspace": 0.10})
ys = [2.0, 1.0, 0.0]
for ax, (m, lab, letter, sub) in zip(axs, (("PB_MAE", "PB-MAE (mmol/L)", "A", "MAE"), ("PB_RMSE", "PB-RMSE (mmol/L)", "B", "RMSE"))):
    for y, (a, _) in zip(ys, ROWS):
        pd, sl = val[(a, "0", m)], val[(a, "1", m)]
        ax.plot([sl, pd], [y, y], color=LGREY, lw=1.6, zorder=1, solid_capstyle="butt")
        ax.plot([pd], [y], "o", ms=7, color=NAVY, zorder=3)
        ax.plot([sl], [y], "s", ms=6.5, color=RED, zorder=3)
        d = val[(a, "contrast", "D_" + m.split("_")[1])]
        ax.text((pd + sl) / 2, y + 0.24, f"$D_{{\\mathrm{{{sub}}}}}$ = {d:.3f}", ha="center", va="bottom", fontsize=8.5)
    ax.set_xlim(0, 5); ax.set_ylim(-0.5, 2.75); ax.set_xlabel(lab)
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_title(f"$\\bf{{{letter}}}$  {lab.split(' ')[0]}", loc="left", pad=4)
axs[0].set_yticks(ys); axs[0].set_yticklabels([t for _, t in ROWS])
axs[1].tick_params(axis="y", length=0)
fig.legend([Line2D([], [], marker="o", ms=6.5, color=NAVY, ls="none"), Line2D([], [], marker="s", ms=6, color=RED, ls="none")],
           ["EXT-PD (unseen participants)", "EXT-SL (leakage stress test)"], loc="lower center", ncol=2, frameon=False,
           bbox_to_anchor=(0.55, -0.16))
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"Figure9_External_replication_v1.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
plt.close(fig)

# ------------------------------------------------------------------ S2 Fig
F4 = sorted(rd(SRC / "F10/fold04_stored_importance.csv"), key=lambda r: int(r["axis_index"]))
F5 = sorted(rd(SRC / "F10/fold05_stored_importance.csv"), key=lambda r: int(r["axis_index"]))
C = sorted(rd(SRC / "F10/stored_consensus.csv"), key=lambda r: int(r["axis_index"]))
assert len(F4) == len(F5) == len(C) == 940
x = np.array([float(r["raman_shift_cm_1"]) for r in C])
c4 = np.array([float(r["coefficient"]) for r in F4]); c5 = np.array([float(r["coefficient"]) for r in F5])
n4, n5 = np.abs(c4) / np.abs(c4).max(), np.abs(c5) / np.abs(c5).max()
cons = np.array([float(r["consensus_importance"]) for r in C])
assert np.allclose(cons, (n4 + n5) / 2)
assert np.allclose(n4, [float(r["normalized_absolute_coefficient"]) for r in F4]) and np.allclose(n5, [float(r["normalized_absolute_coefficient"]) for r in F5])
stats = (round(pearsonr(c4, c5)[0], 3), round(spearmanr(np.abs(c4), np.abs(c5))[0], 3), round(float(np.mean(np.sign(c4) == np.sign(c5))), 3),
         tuple(len(set(np.argsort(-np.abs(c4))[:k]) & set(np.argsort(-np.abs(c5))[:k])) / k for k in (20, 50, 100)))
assert stats == (0.634, 0.298, 0.722, (0.2, 0.22, 0.36)), stats
S = rd(SRC / "F10/stored_concordance.csv")[0]
assert round(float(S["pearson_signed_coefficients"]), 3) == 0.634 and round(float(S["spearman_absolute_coefficients"]), 3) == 0.298

fig, ax = plt.subplots(figsize=(180 / 25.4, 70 / 25.4))
ax.plot(x, n4, color=GREEN, lw=0.6, alpha=0.85, zorder=2)
ax.plot(x, n5, color=GREY, lw=0.6, alpha=0.95, zorder=2)
ax.plot(x, cons, color=NAVY, lw=1.3, zorder=3)
ax.set_xlim(x.min(), x.max()); ax.set_ylim(0, 1.04)
ax.set_xlabel("Raman shift (cm$^{-1}$)"); ax.set_ylabel("Normalized |coefficient|")
ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
ax.legend([Line2D([], [], color=GREEN, lw=0.9), Line2D([], [], color=GREY, lw=0.9), Line2D([], [], color=NAVY, lw=1.3)],
          ["Fold 4", "Fold 5", "Consensus (mean of folds 4 and 5)"], loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=3, frameon=False)
for ext in ("pdf", "svg", "png"):
    fig.savefig(OUT / f"S2_Fig_PLS_coefficient_concordance_v1.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
print("saved", stats)
