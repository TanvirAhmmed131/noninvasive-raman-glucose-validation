"""S6 Table of the short manuscript, the Phase A - Phase B gap and the comparator differences for the
original partition and each of the ten further random partitions.

Every number is formatted from multiseed_comparators.csv (script 17); nothing is typed by hand. Before writing, the
script checks the values against multiseed_comparators.json and the ranges quoted in the manuscript.

Usage:  python -I -B 18_render_s6_table.py ITEM16_OUTPUT_DIR SHORT_MANUSCRIPT_DIR
"""
import json
import sys
from pathlib import Path

import pandas as pd

OUT, SHORT = (Path(a).resolve() for a in sys.argv[1:3])
ORIGINAL_SEED = 20260804


def check(cond, msg):
    if not cond:
        raise SystemExit("CHECK FAILED: " + msg)


def f2(x):
    s = f"{x:.2f}"
    if s == "-0.00":
        s = "0.00"
    return "$-$" + s[1:] if s.startswith("-") else s


df = pd.read_csv(OUT / "multiseed_comparators.csv", float_precision="round_trip")
doc = json.loads((OUT / "multiseed_comparators.json").read_text(encoding="utf-8"))
check(len(df) == 11 and df["seed"].is_unique and ORIGINAL_SEED in df["seed"].values, "expected 11 distinct seeds")
new = df[df["seed"] != ORIGINAL_SEED].sort_values("seed")
check(new["seed"].tolist() == doc["new_seeds"]["seeds"] == [101 * i for i in range(1, 11)], "seed list")
for c in ("gap_mae", "gap_rmse", "A_minus_comp_mae", "B_minus_comp_mae"):
    check(abs(new[c].min() - doc["new_seeds"][c]["min"]) < 1e-12 and abs(new[c].max() - doc["new_seeds"][c]["max"]) < 1e-12,
          f"{c}: csv and json disagree")

# ranges and counts quoted in the manuscript (Abstract, Results, Discussion, Limitations, Conclusion)
quoted = {("gap_mae", "min"): "1.00", ("gap_mae", "max"): "1.45", ("gap_rmse", "min"): "1.22", ("gap_rmse", "max"): "1.84",
          ("A_minus_comp_mae", "min"): "-0.02", ("A_minus_comp_mae", "max"): "0.43",
          ("B_minus_comp_mae", "min"): "-0.61", ("B_minus_comp_mae", "max"): "-0.59",
          ("A_pb_mae", "min"): "3.32", ("A_pb_mae", "max"): "3.77", ("B_pb_mae", "min"): "2.32", ("B_pb_mae", "max"): "2.33"}
for (c, fn), v in quoted.items():
    check(f"{getattr(new[c], fn)():.2f}" == v, f"{c} {fn} differs from the manuscript value {v}")
check(f"{new['gap_mae'].median():.2f}" == "1.08", "median gap")
check((new["gap_mae"] > 0).all() and (new["gap_rmse"] > 0).all(), "gaps all positive")
check((new["A_minus_comp_mae"] > 0).sum() == 9 and (new["B_minus_comp_mae"] < 0).all(), "comparator counts")
o = df[df["seed"] == ORIGINAL_SEED].iloc[0]
for c, v in (("A_pb_mae", "3.45"), ("B_pb_mae", "2.32"), ("gap_mae", "1.13"), ("gap_rmse", "1.39"),
             ("A_minus_comp_mae", "0.11"), ("A_minus_comp_rmse", "0.23"), ("B_minus_comp_mae", "-0.59"),
             ("B_minus_comp_rmse", "-0.72")):
    check(f"{o[c]:.2f}" == v, f"original {c} differs from the manuscript value {v}")

COLS = ("A_pb_mae", "B_pb_mae", "gap_mae", "gap_rmse", "A_minus_comp_mae", "A_minus_comp_rmse", "B_minus_comp_mae",
        "B_minus_comp_rmse")


def row(label, r):
    return label + " & " + " & ".join(f2(r[c]) for c in COLS) + r" \\ \hline"


body = [row(f"{ORIGINAL_SEED} (original)", o).replace(r"\\ \hline", r"\\ \thickhline")]
body += [row(str(int(r.seed)), r) for _, r in new.iterrows()]
rng = "Range, seeds 101--1010 & " + " & ".join(f"{f2(new[c].min())} to {f2(new[c].max())}" for c in COLS) + r" \\ \hline"
body.append(rng)

col = r">{\raggedleft\arraybackslash}p{0.60in}"
tex = r"""\documentclass[10pt,letterpaper]{article}
\usepackage[top=0.85in,left=1in,right=1in,footskip=0.75in]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{array}
\raggedright
\newlength\savedwidth
\newcommand\thickhline{\noalign{\global\savedwidth\arrayrulewidth\global\arrayrulewidth 2pt}\hline\noalign{\global\arrayrulewidth\savedwidth}}

\begin{document}

\section*{S6 Table. Validation gap and comparator differences across random partitions}

{\small
\setlength{\tabcolsep}{3pt}
\begin{tabular}{|>{\raggedright\arraybackslash}p{0.88in}|""" + "|".join([col] * 8) + r"""|}
\hline
\textbf{Seed} & \textbf{Phase A PB-MAE} & \textbf{Phase B PB-MAE} & \textbf{Gap, PB-MAE} & \textbf{Gap, PB-RMSE} & \textbf{Phase A $-$ comparator, PB-MAE} & \textbf{Phase A $-$ comparator, PB-RMSE} & \textbf{Phase B $-$ comparator, PB-MAE} & \textbf{Phase B $-$ comparator, PB-RMSE} \\ \thickhline
""" + "\n".join(body) + r"""
\end{tabular}
}

\medskip
All values are in mmol/L. Each seed $s$ fixed the assignment of the outer folds and, through seeds $s+1$ to $s+5$ for outer folds 1 to 5, of the inner folds; Phase A and Phase B were then rerun in full, with inner selection and refitting, on the same 35 patients and 4,341 spectra. Seed 20260804 is the original partition; its rerun reproduced the stored predictions of the primary analysis. The gap is Phase A minus Phase B. Comparator differences are each procedure minus its mean-value comparator, rebuilt from the folds of the same partition: for Phase A, the mean reference glucose of all development spectra outside the outer fold; for Phase B, the mean reference glucose of the same patient's spectra outside the outer fold. Positive differences mean that the procedure had the higher error. All differences were computed from unrounded values. The ten further partitions were added after the primary results were known; no intervals were computed for them.

\end{document}
"""
check(tex.count(r"\\ \hline") + tex.count(r"\\ \thickhline") == 13, "row count")
(SHORT / "S6_Table.tex").write_text(tex, encoding="utf-8")
print("\n".join(body))
