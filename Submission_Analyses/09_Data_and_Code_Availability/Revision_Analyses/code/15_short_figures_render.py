"""Figures of the short manuscript.

The original renderers in 00_Submission_Records/figure_code/ (read, never modified) are loaded as text, patched with
exact replacements (each must occur exactly once), and run on the same stored plot data. Their outputs go to a scratch
folder; the changed figures are then copied to 02_Figures/Short_8k/ under the short-version figure numbers, with a
600-dpi LZW RGB TIFF made from the PNG (as for the original figures). The full-version files in 02_Figures/ are not
touched.

Changes:
- item 5: "leakage stress test" -> "same-patient stress test" (Phase B, Fig 3) and "same-patient / same-participant stress test" (B / EXT-SL card, Fig 1); in Fig 1, labels that
  cover both cohorts also name both ("patient- / participant-disjoint", "persons weighted equally", "paired
  person-level bootstrap");
- item 14: Fig 5 (controlled overlap) gets a horizontal line at the probe-set PB-MAE (panel A) and PB-RMSE (panel B) of
  the training-mean prediction at k = 0, read from outputs/item14_overlap_mean_baseline/ (script 12);
- Fig 1 preprocessing box simplified: the small before/after spectrum drawing (with its highlighted window and arrow)
  and the label "SG, where used" are removed; "fit" and "apply (frozen)" are kept; phi_psi(X) is centred vertically
  in the box, with "fit" moved above the X_tr arrow and "apply (frozen)" below the X_te arrow so that no text overlaps.

Short-version numbering (checked against the captions in 01_Manuscript_Short_8k/manuscript.tex): Fig 1 framework,
Fig 3 Phase A/B parity (full-version Figure 4), Fig 5 controlled overlap (Figure 6).
Removed: the jobs for the former Fig 4 (mean baselines, full-version Figure 5; its values
duplicated Table 2, and it was replaced by the patient-level figure of script 19) and the former Fig 8 (external
cohort, full-version Figure 9; its values duplicated Table 3, and it was removed from the short manuscript).

Usage:  python -I -B 15_short_figures_render.py SUBMISSION_ROOT PLOT_DATA_DIR SCRATCH_DIR
"""
import json
import runpy
import shutil
import sys
from pathlib import Path

from PIL import Image

SUB, PLOT, SCR = (Path(a).resolve() for a in sys.argv[1:4])
CODE = SUB / "00_Submission_Records" / "figure_code"
DEST = SUB / "02_Figures" / "Short_8k"
BASE = SUB / "09_Data_and_Code_Availability" / "Revision_Analyses" / "outputs" / "item14_overlap_mean_baseline"

FIG5_BASELINE = '''
import json as _json, csv as _csv
from matplotlib import patheffects as _pe
YELLOW = "#FFD444"
_B = {int(r["severity_k"]): r for r in _csv.DictReader(open(BASE_CSV, encoding="utf-8"))}
_J = _json.load(open(BASE_JSON, encoding="utf-8"))
assert abs(float(_B[0]["mean_pb_mae_mmol_L"]) - _J["baseline_k0_mean_pb_mae"]) < 1e-12
assert abs(float(_B[0]["mean_pb_rmse_mmol_L"]) - _J["baseline_k0_mean_pb_rmse"]) < 1e-12
assert float(S[0]["mean_pb_mae_mmol_L"]) > float(_B[0]["mean_pb_mae_mmol_L"])
_STROKE = [_pe.withStroke(linewidth=2.8, foreground=NAVY)]
for ax, col in zip(axs, ("mean_pb_mae_mmol_L", "mean_pb_rmse_mmol_L")):
    b = float(_B[0][col])
    ax.hlines(b, -0.3, 7.0, color=YELLOW, lw=1.6, zorder=2.5, path_effects=_STROKE)
    ax.text(7.22, b, f"{b:.3f}", ha="left", va="center", fontsize=8.5, color=NAVY)
handles = ['''

JOBS = [
    {"script": "Figure1_Architecture_Framework_v1_render.py",
     "argv": lambda out: [str(out), "Figure1_Architecture_Framework_v1"],
     "patches": [('"leakage stress test"', '"same-patient / same-participant stress test"'),
                 ('"A / EXT-PD: participant-disjoint"', '"A / EXT-PD: patient- / participant-disjoint"'),
                 ('"patients weighted equally"', '"persons weighted equally"'),
                 ('"95% CI: paired patient bootstrap"', '"95% CI: paired person-level bootstrap"'),
                 ('spectrum(PX0 + 1.6, 58.4, 8.6, 3.2, lw=0.45, noise=0.04, seed=3)', ''),
                 ('ax.add_patch(Rectangle((PX0 + 4.6, 58.0), 1.9, 4.2, fc="#aeb3c2", ec="none", alpha=0.55, '
                  'zorder=5.5))', ''),
                 ('arrow([(PX0 + 10.9, 60.0), (PX0 + 13.5, 60.0)], lw=0.6)', ''),
                 ('spectrum(PX0 + 14.0, 58.4, 8.4, 3.2, lw=0.5)', ''),
                 ('T(PX0 + PW / 2, PY0 + 2.3, "SG, where used", size=8)', ''),
                 ('T(PX0 + PW / 2, PY0 + 19.0, r"$\\phi_{\\psi}(\\mathbf{X})$", size=MATH)',
                  'T(PX0 + PW / 2, PY0 + PH / 2, r"$\\phi_{\\psi}(\\mathbf{X})$", size=MATH)'),
                 ('T(PX0 + 1.2, 56.2, "apply (frozen)", size=8, ha="left")',
                  'T(PX0 + 1.2, 53.4, "apply (frozen)", size=8, ha="left")'),
                 ('T(PX0 + 1.2, 63.8, "fit", size=8, ha="left")',
                  'T(PX0 + 1.2, 66.4, "fit", size=8, ha="left")')],
     "outputs": {"Figure1_Architecture_Framework_v1": "Fig1_Architecture_Framework"}},
    {"script": "Round2_Figure3_Figure4_render.py",
     "argv": lambda out: [str(PLOT), str(out)],
     "patches": [('"Phase B: leakage stress test"', '"Phase B: same-patient stress test"')],
     "outputs": {"Figure4_Parity_PhaseA_PhaseB_v1": "Fig3_Parity_PhaseA_PhaseB"}},
    {"script": "Round4_Figure6_render.py",
     "argv": lambda out: [str(PLOT), str(out)],
     "patches": [("handles = [", FIG5_BASELINE),
                 ('Patch(facecolor=NAVY, alpha=0.15, lw=0)]',
                  'Patch(facecolor=NAVY, alpha=0.15, lw=0), '
                  'Line2D([], [], color=YELLOW, lw=1.6, path_effects=_STROKE)]'),
                 ('"±1 repeat SD"], loc="lower center", ncol=3',
                  '"±1 repeat SD", "Training-mean prediction ($k$ = 0)"], loc="lower center", ncol=4')],
     "outputs": {"Figure6_Controlled_overlap_v1": "Fig5_Controlled_overlap"}},
]

if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    record = {}
    for job in JOBS:
        src = (CODE / job["script"]).read_text(encoding="utf-8")
        for old, new in job["patches"]:
            n = src.count(old)
            if n != 1:
                raise SystemExit(f"{job['script']}: expected one occurrence of {old!r}, found {n}")
            src = src.replace(old, new)
        if "leakage stress test" in src:
            raise SystemExit(f"{job['script']}: 'leakage stress test' still present")
        out = SCR / Path(job["script"]).stem
        out.mkdir(parents=True, exist_ok=True)
        patched = out / ("patched_" + job["script"])
        header = f"BASE_CSV = {str(BASE / 'training_mean_across_repeat_summary.csv')!r}\n" \
                 f"BASE_JSON = {str(BASE / 'overlap_training_mean_baseline.json')!r}\n"
        patched.write_text(header + src, encoding="utf-8")
        sys.argv = [str(patched)] + job["argv"](out)
        runpy.run_path(str(patched), run_name="__main__")
        for stem, new_stem in job["outputs"].items():
            for ext in ("pdf", "svg", "png"):
                shutil.copyfile(out / f"{stem}.{ext}", DEST / f"{new_stem}.{ext}")
            im = Image.open(DEST / f"{new_stem}.png").convert("RGB")
            im.save(DEST / f"{new_stem}.tif", compression="tiff_lzw", dpi=(600, 600))
            w, h = im.size
            record[new_stem] = {"from": f"{job['script']} ({stem})", "patches": len(job["patches"]),
                                "size_mm": [round(w / 600 * 25.4, 1), round(h / 600 * 25.4, 1)]}
    (DEST / "render_record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
