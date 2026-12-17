"""Round 1 redraws (read-only inputs): S1 Fig (dataset structure and QC) and S2 Fig (representative raw spectra).

Inputs are the stored plot-data CSVs of Figure_Library_NewPalette_v2 (F02, F11); nothing is recomputed except
plotting. Palette: #16115E navy, #FFD444 yellow (+ neutral greys). Font: Times New Roman, 8-10 pt.
"""
import sys, csv
from pathlib import Path
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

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
NAVY, YELLOW, GREY, GRID = "#16115E", "#FFD444", "#9a9ca3", "#e6e6ea"


def rows(p):
    return list(csv.DictReader(open(p, encoding="utf-8")))


def title(ax, letter, text):
    ax.set_title(f"$\\bf{{{letter}}}$  {text}", loc="left", pad=4)


def grid(ax):
    ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)


def save(fig, stem):
    for ext in ("pdf", "svg", "png"):
        fig.savefig(OUT / f"{stem}.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ------------------------------------------------------------------ S1 Fig: dataset structure and QC
m = rows(SRC / "F02/raw_mean_sd.csv")
x = np.array([float(r["raman_shift_cm_1"]) for r in m]); mu = np.array([float(r["raw_mean"]) for r in m])
sd = np.array([float(r["raw_sample_sd"]) for r in m])
assert len(m) == 940 and all(r["ddof"] == "1" and r["n_spectra"] == "4341" for r in m)
pc = sorted(rows(SRC / "F02/patient_counts.csv"), key=lambda r: int(r["patient_id"]))
pid = np.array([int(r["patient_id"]) for r in pc]); nspec = np.array([int(r["spectra_count"]) for r in pc])
ndays = np.array([int(r["unique_analysis_days"]) for r in pc])
assert len(pc) == 35 and nspec.sum() == 4341 and ndays.sum() == 1065
gs = {int(r["patient_id"]): r for r in rows(SRC / "F02/stored_glucose_summary.csv")}
assert sorted(gs) == list(range(1, 36))

fig, axs = plt.subplots(4, 1, figsize=(180 / 25.4, 200 / 25.4), gridspec_kw={"height_ratios": [1.25, 1, 1, 1.15], "hspace": 0.62})
ax = axs[0]
ax.fill_between(x, mu - sd, mu + sd, color=NAVY, alpha=0.16, lw=0, label="±1 sample SD")
ax.plot(x, mu, color=NAVY, lw=1.0, label="Mean")
ax.set_xlim(x.min(), x.max()); ax.set_xlabel("Raman shift (cm$^{-1}$)"); ax.set_ylabel("Raw intensity")
ax.legend(loc="upper right", ncol=2, frameon=False, bbox_to_anchor=(1.0, 1.20)); grid(ax)
title(ax, "A", "Raw spectra (all 4,341)")
for ax, vals, t, yl in ((axs[1], nspec, "Spectra per patient", "Number of spectra"),
                        (axs[2], ndays, "Observed days per patient", "Number of days")):
    ax.bar(pid, vals, width=0.72, color=NAVY)
    ax.set_ylabel(yl); grid(ax); title(ax, "B" if vals is nspec else "C", t)
ax = axs[3]
for p in pid:
    r = gs[p]
    lo, hi = float(r["glucose_min_mmol_L"]), float(r["glucose_max_mmol_L"])
    q1, q3, md = float(r["glucose_q25_mmol_L"]), float(r["glucose_q75_mmol_L"]), float(r["glucose_median_mmol_L"])
    ax.plot([p, p], [lo, hi], color=GREY, lw=1.0, solid_capstyle="butt", zorder=2)
    ax.plot([p, p], [q1, q3], color=NAVY, lw=3.6, solid_capstyle="butt", zorder=3)
    ax.plot([p], [md], "o", ms=4.2, mfc=YELLOW, mec=NAVY, mew=0.7, zorder=4)
ax.plot([], [], color=GREY, lw=1.0, label="Min–max"); ax.plot([], [], color=NAVY, lw=3.6, label="IQR")
ax.plot([], [], "o", ms=4.2, mfc=YELLOW, mec=NAVY, mew=0.7, ls="none", label="Median")
ax.legend(loc="upper right", ncol=3, frameon=False, bbox_to_anchor=(1.0, 1.22))
ax.set_ylabel("Glucose (mmol/L)"); grid(ax); title(ax, "D", "Glucose per patient")
for ax in axs[1:]:
    ax.set_xlim(0.3, 35.7); ax.set_xticks(range(1, 36, 2)); ax.set_xlabel("Patient ID")
    ax.yaxis.set_major_locator(MaxNLocator(5, integer=True))
save(fig, "S1_Fig_Dataset_structure_QC_v1")

# ------------------------------------------------------------------ S2 Fig: representative raw spectra, shared y-axis
f = rows(SRC / "F11/frozen_representative_raw_spectra.csv")
order = []
for r in f:
    if r["spectrum_id"] not in order:
        order.append(r["spectrum_id"])
assert len(order) == 10 and len(f) == 9400
spec = {s: [r for r in f if r["spectrum_id"] == s] for s in order}
EXPECT = ["S000400", "S001580", "S003022", "S003380", "S000111", "S001700", "S002906", "S002538", "S003687", "S004049"]
assert order == EXPECT, order
lo = min(float(r["raw_intensity"]) for r in f); hi = max(float(r["raw_intensity"]) for r in f)
fig, axs = plt.subplots(5, 2, figsize=(180 / 25.4, 205 / 25.4), sharex=True, sharey=True,
                        gridspec_kw={"hspace": 0.42, "wspace": 0.10})
for k, (s, ax) in enumerate(zip(order, axs.ravel())):
    rr = sorted(spec[s], key=lambda r: int(r["axis_index"]))
    assert len(rr) == 940
    xs = np.array([float(r["raman_shift_cm_1"]) for r in rr]); ys = np.array([float(r["raw_intensity"]) for r in rr])
    ax.plot(xs, ys, color=NAVY, lw=0.8)
    grid(ax); ax.set_xlim(xs.min(), xs.max())
    title(ax, "ABCDEFGHIJ"[k], f"Patient {rr[0]['patient_id']} · {s}")
pad = 0.04 * (hi - lo)
axs[0, 0].set_ylim(lo - pad, hi + pad)
for ax in axs[:, 0]:
    ax.set_ylabel("Raw intensity")
for ax in axs[-1, :]:
    ax.set_xlabel("Raman shift (cm$^{-1}$)")
save(fig, "S2_Fig_Representative_raw_spectra_v1")
print("intensity range S2:", round(lo), round(hi))
print("saved")
