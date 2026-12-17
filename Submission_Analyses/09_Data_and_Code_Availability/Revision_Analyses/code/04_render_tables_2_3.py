"""Render the updated Tables 2 and 3 of the short manuscript as a standalone LaTeX file.

The current Table 2 and Table 3 blocks are taken from the short manuscript. Only the Phase C row, the three
procedure-minus-comparator rows of Table 2, the two EXT-PD-minus-comparator rows of Table 3 and the two table notes
change; every printed point estimate is first checked against comparator_difference_intervals.json.

Usage:  python -I -B 04_render_tables_2_3.py SHORT_MANUSCRIPT_TEX INTERVALS_JSON OUT_TEX
"""
import json
import re
import sys
from pathlib import Path

src = Path(sys.argv[1]).read_text(encoding="utf-8")
res = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
out = Path(sys.argv[3])


def num(x, d=2, plus=False):
    s = f"{x:.{d}f}"
    if s.startswith("-"):
        return "$-$" + s[1:]
    return ("+" if plus else "") + s


def ivl(lo_hi, d=2):
    return f"({num(lo_hi[0], d)} to {num(lo_hi[1], d)})"


def block(label):
    m = re.search(r"\\begin\{table\}\[H\](?:(?!\\begin\{table\}).)*?\\label\{" + label + r"\}\s*\\end\{table\}", src, re.S)
    if not m:
        raise SystemExit(f"{label} not found")
    return m.group(0)


def check(cond, msg):
    if not cond:
        raise SystemExit("CHECK FAILED: " + msg)


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"expected exactly one occurrence of: {old}")
    return text.replace(old, new)


t2, t3 = block("table2"), block("table3")

# ---- Table 2 ----
c9 = res["Phase_C_intervals_item9"]
old_c = "Phase C (33 patients, 666 spectra) & 2.51 & 3.43 & 0.02 & 2.53 & 3.43 \\\\ \\hline"
check((num(c9["PB_MAE"][0]), num(c9["PB_RMSE"][0]), num(c9["mean_patient_bias"][0])) == ("2.51", "3.43", "0.02"),
      "Phase C point estimates differ from the printed table")
new_c = (f"Phase C (33 patients, 666 spectra) & {num(c9['PB_MAE'][0])} {ivl(c9['PB_MAE'][1])} & "
         f"{num(c9['PB_RMSE'][0])} {ivl(c9['PB_RMSE'][1])} & {num(c9['mean_patient_bias'][0])} "
         f"{ivl(c9['mean_patient_bias'][1])} & 2.53 & 3.43 \\\\ \\hline")
t2 = swap(t2, old_c, new_c)
for p, old_mae, old_rmse in [("A", "+0.11", "+0.23"), ("B", "$-$0.59", "$-$0.72"), ("C", "$-$0.47", "$-$0.43")]:
    r = res[f"Phase_{p}_minus_comparator"]
    mae, rmse = r["PB_MAE"], r["PB_RMSE"]
    check(num(mae["difference"], plus=True) == old_mae and num(rmse["difference"], plus=True) == old_rmse, p)
    old = f"Phase {p} $-$ comparator & {old_mae} & {old_rmse} & -- & -- & -- \\\\ \\hline"
    new = (f"Phase {p} $-$ comparator & {old_mae} {ivl(mae['ci95'])} & {old_rmse} {ivl(rmse['ci95'])} "
           f"& -- & -- & -- \\\\ \\hline")
    t2 = swap(t2, old, new)
# Wider PB-MAE and PB-RMSE columns so that each difference and its interval stay on one line; the total width equals
# the 6.5 in text width of the table pages (within 0.1 pt).
t2 = swap(t2, "\\setlength{\\tabcolsep}{3pt}", "\\setlength{\\tabcolsep}{2pt}")
t2 = swap(t2, "p{1.25in}|>{\\raggedleft\\arraybackslash}p{1.2in}|>{\\raggedleft\\arraybackslash}p{1.2in}|"
              ">{\\raggedleft\\arraybackslash}p{1.25in}|>{\\raggedleft\\arraybackslash}p{0.5in}|"
              ">{\\raggedleft\\arraybackslash}p{0.55in}|",
          "p{1.30in}|>{\\raggedleft\\arraybackslash}p{1.35in}|>{\\raggedleft\\arraybackslash}p{1.35in}|"
          ">{\\raggedleft\\arraybackslash}p{1.23in}|>{\\raggedleft\\arraybackslash}p{0.45in}|"
          ">{\\raggedleft\\arraybackslash}p{0.45in}|")
t2 = swap(t2, "95\\% patient-bootstrap intervals are given in parentheses. A positive",
          "95\\% patient-bootstrap intervals are given in parentheses. Intervals for Phases A and B resample seven "
          "patients within each Phase A outer fold, and those for Phase C resample the 33 Phase C patients; each "
          "procedure and its comparator share the same draws. A positive")

# ---- Table 3 (mg/dL, mmol/L in brackets, intervals in mg/dL) ----
for rule, old_mae, old_rmse in [("primary_spectrum_weighted", ("$-$3.9", "$-$0.22"), ("$-$2.1", "$-$0.11")),
                                ("sensitivity_participant_weighted", ("$-$4.1", "$-$0.23"), ("$-$2.0", "$-$0.11"))]:
    r = res[f"EXT_PD_minus_comparator_{rule}"]
    mae, rmse = r["PB_MAE"], r["PB_RMSE"]
    check((num(mae["difference"], 1), num(mae["difference_mmol_L"])) == old_mae, rule)
    check((num(rmse["difference"], 1), num(rmse["difference_mmol_L"])) == old_rmse, rule)
    old = f"EXT-PD $-$ comparator & {old_mae[0]} [{old_mae[1]}] / {old_rmse[0]} [{old_rmse[1]}] & -- & -- \\\\ \\hline"
    new = (f"EXT-PD $-$ comparator, PB-MAE & {old_mae[0]} [{old_mae[1]}] {ivl(mae['ci95'], 1)} & -- & -- \\\\ \\hline\n"
           f"EXT-PD $-$ comparator, PB-RMSE & {old_rmse[0]} [{old_rmse[1]}] {ivl(rmse['ci95'], 1)} & -- & -- \\\\ \\hline")
    t3 = swap(t3, old, new)
t3 = swap(t3, "are given for the primary analysis. $\\Delta$",
          "are given for the primary analysis, and the comparator differences use the same participant draws. $\\Delta$")

preamble = r"""\documentclass[10pt,letterpaper]{article}
\usepackage[top=0.85in,left=1in,right=1in,footskip=0.75in]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{float}
\usepackage[table]{xcolor}
\usepackage{array}
\newlength\savedwidth
\newcommand\thickhline{\noalign{\global\savedwidth\arrayrulewidth\global\arrayrulewidth 2pt}%
\hline
\noalign{\global\arrayrulewidth\savedwidth}}
\usepackage[aboveskip=1pt,labelfont=bf,labelsep=period,justification=raggedright,singlelinecheck=off]{caption}
\setcounter{table}{1}
\raggedright
\pagestyle{empty}
\begin{document}
"""
out.write_text(preamble + t2 + "\n\n\\vspace{1.5em}\n\n" + t3 + "\n\\end{document}\n", encoding="utf-8")
print("written", out)
