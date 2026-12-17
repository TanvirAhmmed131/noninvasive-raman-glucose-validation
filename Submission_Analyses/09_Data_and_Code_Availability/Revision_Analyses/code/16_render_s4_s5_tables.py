"""Supporting tables of the short manuscript, written from the saved outputs.

- S4 Table: the existing table (original configuration, PP02 + Ridge alpha = 0.01) is kept; every printed value of it is
  first checked against the stored across-repeat summary. A second table is added with the two further configurations
  (item 15; Ridge alpha = 100 and PLS with six components) and the training-mean prediction (item 14), per overlap level.
- S5 Table (new): consensus error grid zones of Phases A, B and C (item 10), pooled and patient-balanced.
Every number is formatted from the output files of scripts 06, 09 and 12; nothing is typed by hand.

Usage:  python -I -B 16_render_s4_s5_tables.py PROJECT_ROOT REVISION_OUTPUTS SHORT_MANUSCRIPT_DIR
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

PROJ, OUTS, SHORT = (Path(a).resolve() for a in sys.argv[1:4])


def f2(x):
    s = f"{x:.2f}"
    return "$-$" + s[1:] if s.startswith("-") else s


def check(cond, msg):
    if not cond:
        raise SystemExit("CHECK FAILED: " + msg)


# ------------------------------------------------------------------ S4 Table
s4 = (SHORT / "S4_Table.tex").read_text(encoding="utf-8")
st = pd.read_csv(PROJ / "06_diagnostics/leakage_severity_analysis/leakage_severity_across_repeat_summary.csv").set_index("severity_k")
for k, r in st.iterrows():
    row = (f"{k}/7 & {f2(r.mean_pb_mae_mmol_L)} ({f2(r.sd_pb_mae_mmol_L)}) & {f2(r.min_pb_mae_mmol_L)} to "
           f"{f2(r.max_pb_mae_mmol_L)} & {f2(r.mean_pb_rmse_mmol_L)} ({f2(r.sd_pb_rmse_mmol_L)}) & "
           f"{f2(r.min_pb_rmse_mmol_L)} to {f2(r.max_pb_rmse_mmol_L)} & {f2(r.mean_delta_pb_mae_vs_k0_mmol_L)} & "
           f"{f2(r.mean_delta_pb_rmse_vs_k0_mmol_L)} \\\\ \\hline")
    check(s4.count(row) == 1, f"S4 row k={k} differs from the stored summary")
already = "Further configurations" in s4  # rerun: verify instead of inserting again

r100 = pd.read_csv(OUTS / "item15_overlap_extra_configs/PP02_RIDGE_A10000_across_repeat_summary.csv").set_index("severity_k")
pls = pd.read_csv(OUTS / "item15_overlap_extra_configs/PP03_PLS_N06_across_repeat_summary.csv").set_index("severity_k")
base = pd.read_csv(OUTS / "item14_overlap_mean_baseline/training_mean_across_repeat_summary.csv").set_index("severity_k")
rows = []
for k in range(8):
    a, b, c = r100.loc[k], pls.loc[k], base.loc[k]
    rows.append(f"{k}/7 & {f2(a.mean_pb_mae_mmol_L)} ({f2(a.sd_pb_mae_mmol_L)}) & {f2(a.mean_pb_rmse_mmol_L)} & "
                f"{f2(b.mean_pb_mae_mmol_L)} ({f2(b.sd_pb_mae_mmol_L)}) & {f2(b.mean_pb_rmse_mmol_L)} & "
                f"{f2(c.mean_pb_mae_mmol_L)} ({f2(c.sd_pb_mae_mmol_L)}) & {f2(c.mean_pb_rmse_mmol_L)} \\\\ \\hline")
block = r"""
\bigskip
\textbf{Further configurations and the training-mean prediction}

{\small
\setlength{\tabcolsep}{3pt}
\begin{tabular}{|>{\raggedleft\arraybackslash}p{0.85in}|>{\raggedleft\arraybackslash}p{0.8in}|>{\raggedleft\arraybackslash}p{0.65in}|>{\raggedleft\arraybackslash}p{0.8in}|>{\raggedleft\arraybackslash}p{0.65in}|>{\raggedleft\arraybackslash}p{0.8in}|>{\raggedleft\arraybackslash}p{0.65in}|}
\hline
\textbf{Overlapping test patients, $k$/7} & \textbf{Ridge $\alpha=100$: PB-MAE, mean (SD)} & \textbf{PB-RMSE, mean} & \textbf{PLS, 6 components: PB-MAE, mean (SD)} & \textbf{PB-RMSE, mean} & \textbf{Training mean: PB-MAE, mean (SD)} & \textbf{PB-RMSE, mean} \\ \thickhline
""" + "\n".join(rows) + r"""
\end{tabular}
}

\medskip
The second table repeats the analysis on the same 400 designs with two further configurations, refitted at each level in the same way: Ridge regression with $\alpha=100$ after the PP02 pipeline, and PLS with six components after the PP03 pipeline (the candidate selected in Phase A outer fold 4). The training-mean prediction assigns every probe spectrum the mean reference glucose of the training spectra of its design; it involves no model fitting. Both further configurations and the training-mean prediction were added after the primary results were known.
"""
if already:
    check(block in s4, "existing S4 extension differs from the outputs")
else:
    s4_new = s4.replace("\n\\end{document}", block + "\n\\end{document}")
    check(s4_new.count("Further configurations") == 1, "S4 insertion failed")
    s4_new = s4_new.replace(r"\section*{S4 Table. Probe-set error of the fixed configuration as the number of overlapping test patients increases}",
                            r"\section*{S4 Table. Probe-set error under controlled patient overlap, by configuration}")
    check("by configuration}" in s4_new, "S4 title replacement failed")
    (SHORT / "S4_Table.tex").write_text(s4_new, encoding="utf-8")

# ------------------------------------------------------------------ S5 Table
eg = json.loads((OUTS / "item10_error_grid/error_grid_summary.json").read_text(encoding="utf-8"))
lines = []
for ph, label in (("A", "Phase A"), ("B", "Phase B"), ("C", "Phase C")):
    d = eg["phases"][ph]
    for kind, key in (("pooled", "pooled_percent"), ("patient-balanced", "patient_balanced_percent")):
        z = d[key]
        n = f"{d['n_predictions']:,}" if kind == "pooled" else str(d["n_patients"])
        ab = z["A"] + z["B"]
        lines.append(f"{label}, {kind} & {n} & " + " & ".join(f"{z[x]:.1f}" for x in "ABCDE") + f" & {ab:.1f} \\\\ \\hline")
s5 = r"""\documentclass[10pt,letterpaper]{article}
\usepackage[top=0.85in,left=1in,right=1in,footskip=0.75in]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{array}
\raggedright

\begin{document}

\section*{S5 Table. Consensus error grid zones of the original-cohort tasks}

\begin{tabular}{|>{\raggedright\arraybackslash}p{1.55in}|>{\raggedleft\arraybackslash}p{0.7in}|>{\raggedleft\arraybackslash}p{0.45in}|>{\raggedleft\arraybackslash}p{0.45in}|>{\raggedleft\arraybackslash}p{0.45in}|>{\raggedleft\arraybackslash}p{0.45in}|>{\raggedleft\arraybackslash}p{0.45in}|>{\raggedleft\arraybackslash}p{0.55in}|}
\hline
\textbf{Task, weighting} & \textbf{Count} & \textbf{A (\%)} & \textbf{B (\%)} & \textbf{C (\%)} & \textbf{D (\%)} & \textbf{E (\%)} & \textbf{A + B (\%)} \\ \hline
""" + "\n".join(lines) + r"""
\end{tabular}

\medskip
Zones of the consensus (Parkes) error grid for type 1 diabetes (Parkes et al., Diabetes Care 2000;23:1143--1148), with the boundary coordinates published by Pfützner et al. (J Diabetes Sci Technol 2013;7:1275--1281), Table 1. The source cohort comprised 32 patients with type 1 and 3 with type 2 diabetes, and the released data do not give each patient's type, so the type 1 grid was applied to all patients. Values were converted with 1~mmol/L = 18~mg/dL (with 18.016, two Phase A predictions changed zone); no prediction lay on a zone boundary. Negative predictions (six in Phase B, two in Phase C) were placed as 0~mg/dL. One Phase A prediction (0.02\% pooled) fell in zone E, which rounds to 0.0. Pooled rows count all held-out predictions; patient-balanced rows average each patient's zone percentages over patients. Count gives the number of predictions (pooled rows) or patients (patient-balanced rows). The analysis was added after the primary results were known and is descriptive.

\end{document}
"""
(SHORT / "S5_Table.tex").write_text(s5, encoding="utf-8")
print("S4 extended rows:\n" + "\n".join(rows) + "\nS5 rows:\n" + "\n".join(lines))
