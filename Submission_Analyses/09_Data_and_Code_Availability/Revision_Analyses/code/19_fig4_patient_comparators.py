"""Short manuscript, Fig 4: patient-level errors of each procedure against its own
mean-value comparator, replacing the former Fig 4, whose values duplicated Table 2.

For Phase A, Phase B and Phase C, each point is one patient: x = MAE of the comparator, y = MAE of the procedure,
both over that patient's held-out spectra. Points below the identity line are patients for whom the procedure had the
lower error. Phase A patients of outer fold 1, where the mean-only candidate was selected and the procedure and its
comparator gave identical predictions, are drawn as open markers.

Inputs (read only): the locked predictions (via rev_common.load_predictions, which checks every patient MAE and MSE
against the stored patient metrics and patient 01 of Phase C against the item-6 rerun) and the stored post hoc
comparator predictions in Publication_Audits. Checks before plotting:
  - every comparator patient MAE and MSE equals the stored comparator patient metrics;
  - the means of the plotted patient MAEs reproduce the Table 2 PB-MAE values (3.45, 3.34; 2.32, 2.92; 2.51, 2.98);
  - in Phase A outer fold 1 (7 patients, 718 spectra) procedure and comparator predictions are identical.
Writes patient_level_values.csv and fig4_summary.json to OUT_DIR and Fig4_Patient_comparators.{pdf,svg,png,tif}
to FIG_DIR (600 dpi, LZW RGB TIFF).

Usage:  python -I -B 19_fig4_patient_comparators.py STUDY_ROOT OUT_DIR FIG_DIR
"""
import json
import sys
from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd

mpl.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.legend_handler import HandlerTuple  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rev_common import ATOL, check, load_predictions, patient_metrics  # noqa: E402

STUDY, OUT, FIG = (Path(a).resolve() for a in sys.argv[1:4])
OUT.mkdir(parents=True, exist_ok=True)
AUD = STUDY / "Raman_Glucose_Publication_Workspace" / "Publication_Audits"
PROJ = STUDY / "Raman_Glucose_Project"

P = load_predictions(STUDY)
COMP = {"A": "Phase_A_Training_Mean_Baseline_PostHoc_v1", "B": "Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1",
        "C": "Phase_C_Calibration_Mean_Baseline_PostHoc_v1"}
TABLE2 = {"A": ("3.45", "3.34"), "B": ("2.32", "2.92"), "C": ("2.51", "2.98")}
N = {"A": 35, "B": 35, "C": 33}

rows, summary = [], {}
for ph in "ABC":
    d = P[ph]
    c = pd.read_csv(AUD / COMP[ph] / "baseline_predictions_reference_free.csv")
    check(c["spectrum_id"].is_unique and set(c["spectrum_id"]) == set(d["spectrum_id"]), f"Phase {ph}: comparator spectra")
    d = d.merge(c[["spectrum_id", "patient_id", "prediction_glucose_mmol_L"]].rename(
        columns={"patient_id": "pid_c", "prediction_glucose_mmol_L": "comp"}), on="spectrum_id", validate="one_to_one")
    check((d["pid_c"] == d["patient_id"]).all(), f"Phase {ph}: comparator patient IDs")
    mp, mc = patient_metrics(d, "pred"), patient_metrics(d, "comp")
    s = pd.read_csv(AUD / COMP[ph] / "baseline_patient_metrics.csv").set_index("patient_id").reindex(mc.index)
    check(np.allclose(mc["mae"], s["mae_mmol_L"], rtol=0, atol=ATOL), f"Phase {ph}: comparator patient MAE differs from stored")
    check(np.allclose(mc["mse"], s["mse_mmol2_L2"], rtol=0, atol=ATOL), f"Phase {ph}: comparator patient MSE differs from stored")
    check(len(mp) == N[ph], f"Phase {ph}: patient count")
    check((f"{mp['mae'].mean():.2f}", f"{mc['mae'].mean():.2f}") == TABLE2[ph], f"Phase {ph}: PB-MAE differs from Table 2")

    fold1 = set()
    if ph == "A":
        lock = pd.read_csv(PROJ / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv")
        f1 = lock.loc[lock["outer_fold"] == 1, "spectrum_id"]
        check(len(f1) == 718, "Phase A fold 1 spectra")
        x = d[d["spectrum_id"].isin(f1)]
        check(np.array_equal(x["pred"].to_numpy(), x["comp"].to_numpy()), "Phase A fold 1: predictions not identical")
        fold1 = set(x["patient_id"])
        check(len(fold1) == 7, "Phase A fold 1 patients")

    diff = mp["mae"] - mc["mae"]
    for pid in mp.index:
        rows.append({"phase": ph, "patient_id": int(pid), "n_spectra": int(mp.loc[pid, "n"]),
                     "procedure_mae": float(mp.loc[pid, "mae"]), "comparator_mae": float(mc.loc[pid, "mae"]),
                     "difference": float(diff.loc[pid]), "phase_a_fold1": pid in fold1})
    summary[ph] = {"patients": int(len(mp)), "procedure_lower": int((diff < -1e-12).sum()),
                   "comparator_lower": int((diff > 1e-12).sum()), "equal": int((diff.abs() <= 1e-12).sum()),
                   "median_difference": float(diff.median()), "min_difference": float(diff.min()),
                   "max_difference": float(diff.max()), "pb_mae_procedure": float(mp["mae"].mean()),
                   "pb_mae_comparator": float(mc["mae"].mean())}
    if ph == "A":
        nf = diff[[p not in fold1 for p in diff.index]]
        summary[ph]["outside_fold1"] = {"patients": int(len(nf)), "procedure_lower": int((nf < -1e-12).sum()),
                                        "comparator_lower": int((nf > 1e-12).sum())}

tab = pd.DataFrame(rows)
tab.to_csv(OUT / "patient_level_values.csv", index=False)
(OUT / "fig4_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

# ------------------------------------------------------------------ figure (style of the original figures)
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
NAVY, RED, GREEN, GRID = "#16115E", "#E00000", "#396000", "#e6e6ea"
PANELS = [("A", "Phase A: unseen patients", "vs training mean of each outer fold", NAVY, "o"),
          ("B", "Phase B: same-patient stress test", "vs patient's own development mean", RED, "s"),
          ("C", "Phase C: later days, per patient", "vs patient's own calibration mean", GREEN, "^")]
LIM = 7.0
check(tab[["procedure_mae", "comparator_mae"]].to_numpy().max() < LIM - 0.2, "axis limit too small")
fig, axs = plt.subplots(1, 3, figsize=(185 / 25.4, 72 / 25.4), gridspec_kw={"wspace": 0.32})
for ax, (ph, ttl, sub, col, mk) in zip(axs, PANELS):
    t = tab[tab["phase"] == ph]
    ax.plot([0, LIM], [0, LIM], color="#9a9ca3", lw=0.9, ls="--", zorder=1)
    filled, open_ = t[~t["phase_a_fold1"]], t[t["phase_a_fold1"]]
    ax.scatter(filled["comparator_mae"], filled["procedure_mae"], s=22, marker=mk, color=col, alpha=0.85,
               linewidths=0, zorder=4)
    if len(open_):
        ax.scatter(open_["comparator_mae"], open_["procedure_mae"], s=24, marker=mk, facecolors="white",
                   edgecolors=col, linewidths=0.9, zorder=3)
    s = summary[ph]
    label = f"Procedure lower: {s['procedure_lower']} of {s['patients']}"
    if s["equal"]:
        label += f"\nIdentical: {s['equal']}"
    ax.text(0.04, 0.96, label, transform=ax.transAxes, ha="left", va="top", fontsize=8.5, linespacing=1.3)
    ax.set_xlim(0, LIM); ax.set_ylim(0, LIM); ax.set_aspect("equal")
    ax.set_xticks(range(0, 8)); ax.set_yticks(range(0, 8))
    ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_xlabel("Comparator MAE (mmol/L)")
    ax.set_title(f"$\\bf{{{ph}}}$  {ttl}", loc="left", pad=15)
    ax.text(0.0, 1.025, sub, transform=ax.transAxes, ha="left", va="bottom", fontsize=8.5, color="#3a3c44")
axs[0].set_ylabel("Procedure MAE (mmol/L)")
one = tuple(Line2D([], [], marker=m, ms=5.5, color=c, ls="none") for c, m in ((NAVY, "o"), (RED, "s"), (GREEN, "^")))
handles = [one, Line2D([], [], marker="o", ms=5.5, mfc="white", mec=NAVY, mew=0.9, ls="none"),
           Line2D([], [], color="#9a9ca3", lw=0.9, ls="--")]
fig.legend(handles, ["One patient", "Phase A outer fold 1 (mean-only model selected)", "Identity line"],
           handler_map={tuple: HandlerTuple(ndivide=None, pad=0.4)}, loc="lower center", ncol=3, frameon=False,
           bbox_to_anchor=(0.5, -0.03), handlelength=2.8, handletextpad=0.5, columnspacing=1.6)
FIG.mkdir(parents=True, exist_ok=True)
for ext in ("pdf", "svg", "png"):
    fig.savefig(FIG / f"Fig4_Patient_comparators.{ext}", dpi=600, bbox_inches="tight", pad_inches=0.03)
im = Image.open(FIG / "Fig4_Patient_comparators.png").convert("RGB")
im.save(FIG / "Fig4_Patient_comparators.tif", compression="tiff_lzw", dpi=(600, 600))
w, h = im.size
size_mm = [round(w / 600 * 25.4, 1), round(h / 600 * 25.4, 1)]
check(size_mm[0] <= 190.5 and size_mm[1] <= 222.25, f"figure too large for the journal page: {size_mm} mm")
print(json.dumps(summary, indent=2))
print("size_mm", size_mm)
