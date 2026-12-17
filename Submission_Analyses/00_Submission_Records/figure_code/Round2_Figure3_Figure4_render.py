"""Round 2 redraws (read-only inputs): Figure 3 (A-B gap bootstrap) and Figure 4 (A/B parity).

Inputs: Figure_Library_NewPalette_v2/plot_data/F14 and /F04 (stored values; nothing recomputed except
PB-MAE/PB-RMSE for the panel annotations, which are asserted against Draft 08 values).
Palette: navy #16115E, red #E00000, yellow #FFD444 (+ black/greys). Font: Times New Roman.
"""
import sys, csv, math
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
NAVY, RED, YELLOW, GRID = "#16115E", "#E00000", "#FFD444", "#e6e6ea"


def rows(p):
    return list(csv.DictReader(open(p, encoding="utf-8")))


def title(ax, letter, text):
    ax.set_title(f"$\\bf{{{letter}}}$  {text}", loc="left", pad=4)


def save(fig, stem):
    for ext in ("pdf", "svg", "png"):
        fig.savefig(OUT / f"{stem}.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ------------------------------------------------------------------ Figure 3: bootstrap distributions of the A-B gap
pc = {r["metric"]: r for r in rows(SRC / "F14/stored_point_and_ci.csv")}
hist = defaultdict(list)
for r in rows(SRC / "F14/bootstrap_histogram_counts.csv"):
    hist[r["metric"]].append(r)
EXPECT = {"mae": (1.129, 0.851, 1.434), "rmse": (1.389, 1.032, 1.764)}
fig, axs = plt.subplots(1, 2, figsize=(180 / 25.4, 72 / 25.4), gridspec_kw={"wspace": 0.28})
for ax, (metric, lab, letter) in zip(axs, (("mae", "PB-MAE gap", "A"), ("rmse", "PB-RMSE gap", "B"))):
    h = sorted(hist[metric], key=lambda r: int(r["bin_index"]))
    assert len(h) == 40 and sum(int(r["count"]) for r in h) == 10000 and h[-1]["upper_inclusive"] == "True"
    lo = np.array([float(r["lower_edge"]) for r in h]); hi = np.array([float(r["upper_edge"]) for r in h])
    cnt = np.array([int(r["count"]) for r in h])
    ax.bar(lo, cnt, width=hi - lo, align="edge", color=NAVY, alpha=0.28, lw=0)
    pe, cl, cu = (float(pc[metric][k]) for k in ("point_estimate_mmol_L", "ci_lower_mmol_L", "ci_upper_mmol_L"))
    assert tuple(round(v, 3) for v in (pe, cl, cu)) == EXPECT[metric], (metric, pe, cl, cu)
    for v in (cl, cu):
        ax.axvline(v, color=NAVY, lw=1.0, ls=(0, (4, 2.5)))
    ax.axvline(pe, color=NAVY, lw=3.2, solid_capstyle="butt")
    ax.axvline(pe, color=YELLOW, lw=1.8, solid_capstyle="butt")
    ax.set_xlim(lo[0] - 0.02, hi[-1] + 0.02)
    ax.xaxis.set_major_locator(mpl.ticker.MultipleLocator(0.2))
    ax.xaxis.set_major_formatter(mpl.ticker.FormatStrFormatter("%.1f"))
    ax.set_xlabel("Gap, Phase A $-$ Phase B (mmol/L)"); ax.set_ylabel("Bootstrap replicates")
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
    title(ax, letter, lab)
handles = [Line2D([], [], color=YELLOW, lw=1.8, path_effects=None),
           Line2D([], [], color=NAVY, lw=1.0, ls=(0, (4, 2.5))),
           Patch(facecolor=NAVY, alpha=0.28, lw=0)]
# outlined legend swatch for the point estimate
pe_handle = (Line2D([], [], color=NAVY, lw=3.2), Line2D([], [], color=YELLOW, lw=1.8))
from matplotlib.legend_handler import HandlerTuple
fig.legend([pe_handle, handles[1], handles[2]], ["Point estimate", "95% percentile CI", "Bootstrap replicates (n = 10,000)"],
           handler_map={tuple: HandlerTuple(ndivide=1)}, loc="lower center", ncol=3, frameon=False,
           bbox_to_anchor=(0.5, -0.13))
save(fig, "Figure3_Gap_bootstrap_v1")

# ------------------------------------------------------------------ Figure 4: predicted vs reference, Phase A and B
EXP_ERR = {"a": (3.452, 4.431), "b": (2.323, 3.041)}
fig, axs = plt.subplots(1, 2, figsize=(180 / 25.4, 92 / 25.4), gridspec_kw={"wspace": 0.30})
for ax, ph, letter, ttl, col, mk in ((axs[0], "a", "A", "Phase A: unseen patients", NAVY, "o"),
                                     (axs[1], "b", "B", "Phase B: leakage stress test", RED, "s")):
    p = rows(SRC / f"F04/phase_{ph}_pairs.csv")
    assert len(p) == 4341 and len({r["patient_id"] for r in p}) == 35 and len({r["spectrum_id"] for r in p}) == 4341
    ref = np.array([float(r["reference_glucose_mmol_L"]) for r in p]); pred = np.array([float(r["prediction_glucose_mmol_L"]) for r in p])
    err = defaultdict(list)
    for r, e in zip(p, pred - ref):
        err[r["patient_id"]].append(e)
    mae = sum(np.mean(np.abs(v)) for v in err.values()) / len(err)
    rmse = math.sqrt(sum(np.mean(np.square(v)) for v in err.values()) / len(err))
    assert (round(mae, 3), round(rmse, 3)) == EXP_ERR[ph], (ph, mae, rmse)
    assert ref.min() > -10 and pred.min() > -10 and ref.max() < 35 and pred.max() < 35
    ax.plot([-11, 35], [-11, 35], color="black", lw=0.8, zorder=1)
    ax.scatter(ref, pred, s=3.5 if mk == "o" else 3.0, marker=mk, color=col, alpha=0.32, lw=0, zorder=2, rasterized=True)
    ax.set_xlim(-11, 35); ax.set_ylim(-11, 35); ax.set_aspect("equal")
    ax.set_xticks(range(-10, 36, 5)); ax.set_yticks(range(-10, 36, 5))
    ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_xlabel("Reference glucose (mmol/L)"); ax.set_ylabel("Predicted glucose (mmol/L)")
    ax.text(-8.6, 33.2, f"PB-MAE {mae:.3f} mmol/L\nPB-RMSE {rmse:.3f} mmol/L", ha="left", va="top", fontsize=8.5, linespacing=1.35)
    title(ax, letter, ttl)
save(fig, "Figure4_Parity_PhaseA_PhaseB_v1")
print("saved")
