"""Consensus (Parkes) error grid zones for Phases A, B and C.

Grid: the consensus error grid of Parkes et al. (Diabetes Care 2000;23:1143-1148, doi:10.2337/diacare.23.8.1143), with
the boundary coordinates published by Pfutzner et al. (J Diabetes Sci Technol 2013;7:1275-1281,
doi:10.1177/193229681300700517), Table 1, copied cell by cell from the PMC article page (PMC3876371) on 2026-12-07.
The source study's cohort had 32 patients with type 1 and 3 with type 2 diabetes (Lundsgaard-Nielsen et al. 2018), and
the released data do not give each patient's type, so the type 1 grid is used for every patient.

Coordinates are (reference, measured) in mg/dL; reference on the x axis. Zone assignment:
- "upper" lines are functions y = f(x) (no vertical segments); a point is above a line if y > f(x). Beyond the last
  vertex (where the line reaches y = 550) the line is taken as +infinity, so no point is above it there;
- "lower" lines are functions x = g(y) (vertical segments allowed); a point is beyond a line if x > g(y). Below the
  first vertex (y < 0) the line continues vertically, and beyond its last vertex it is +infinity;
- a point exactly on a line is assigned to the less severe zone (strict inequalities); the number of such points is
  reported.
Units: mg/dL = mmol/L x 18, the factor used throughout the manuscript; zone counts are also recomputed with 18.016 and
the number of points whose zone changes is reported. Negative predictions are kept; with the rules above a negative
measured value is treated like 0 mg/dL (the lower lines start with vertical segments at y = 0).
Percentages are given pooled over all predictions (the usual form) and patient-balanced (zone shares averaged within
each patient, then over patients).

Usage:  python -I -B 09_consensus_error_grid.py STUDY_ROOT OUT_DIR
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rev_common import check, load_predictions  # noqa: E402

T1 = {  # Pfutzner et al. 2013, Table 1, type 1 diabetes columns
    "AB_upper": [(0, 50), (30, 50), (140, 170), (280, 380), (430, 550)],
    "AB_lower": [(50, 0), (50, 30), (170, 145), (385, 300), (550, 450)],
    "BC_upper": [(0, 60), (30, 60), (50, 80), (70, 110), (260, 550)],
    "BC_lower": [(120, 0), (120, 30), (260, 130), (550, 250)],
    "CD_upper": [(0, 100), (25, 100), (50, 125), (80, 215), (125, 550)],
    "CD_lower": [(250, 0), (250, 40), (550, 150)],
    "DE_upper": [(0, 150), (35, 155), (50, 550)],
}


def upper_f(line, x):
    xs, ys = np.array([p[0] for p in line], float), np.array([p[1] for p in line], float)
    check(np.all(np.diff(xs) > 0), "upper line must be a function of x")
    f = np.interp(x, xs, ys)
    return np.where(x > xs[-1], np.inf, f)


def lower_g(line, y):
    xs, ys = np.array([p[0] for p in line], float), np.array([p[1] for p in line], float)
    check(np.all(np.diff(ys) > 0), "lower line must be a function of y")
    g = np.interp(np.maximum(y, ys[0]), ys, xs)
    return np.where(y > ys[-1], np.inf, g)


def zones(ref_mgdl, pred_mgdl):
    x, y = np.asarray(ref_mgdl, float), np.asarray(pred_mgdl, float)
    up = {k: y > upper_f(T1[k], x) for k in ("AB_upper", "BC_upper", "CD_upper", "DE_upper")}
    lo = {k: x > lower_g(T1[k], y) for k in ("AB_lower", "BC_lower", "CD_lower")}
    on = np.zeros(len(x), bool)
    for k in up:
        on |= np.isclose(y, upper_f(T1[k], x), rtol=0, atol=1e-9)
    for k in lo:
        on |= np.isclose(x, lower_g(T1[k], y), rtol=0, atol=1e-9)
    check(not np.any(up["AB_upper"] & lo["AB_lower"]), "point on both sides of zone A")
    z = np.full(len(x), "A", dtype=object)
    z[up["AB_upper"]] = "B"
    z[up["BC_upper"]] = "C"
    z[up["CD_upper"]] = "D"
    z[up["DE_upper"]] = "E"
    z[lo["AB_lower"]] = "B"
    z[lo["BC_lower"]] = "C"
    z[lo["CD_lower"]] = "D"
    return z, on


def self_test():
    # Points well inside each zone of the type 1 grid (checked against the vertex table by hand).
    pts = [((100, 100), "A"), ((100, 140), "B"), ((100, 60), "B"), ((40, 90), "C"), ((200, 50), "C"),
           ((20, 120), "D"), ((300, 20), "D"), ((20, 300), "E"), ((10, -50), "A"), ((60, -5), "B")]
    z, _ = zones([p[0][0] for p in pts], [p[0][1] for p in pts])
    check(list(z) == [p[1] for p in pts], f"self test failed: {list(z)}")


if __name__ == "__main__":
    study, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    self_test()
    P = load_predictions(study)
    rows, report = [], {"grid": "consensus (Parkes) error grid, type 1, Pfutzner et al. 2013 Table 1",
                        "conversion": "mg/dL = mmol/L x 18", "phases": {}}
    for ph, df in P.items():
        z, on = zones(df["ref"] * 18, df["pred"] * 18)
        z2, _ = zones(df["ref"] * 18.016, df["pred"] * 18.016)
        d = df.assign(zone=z)
        pooled = d["zone"].value_counts(normalize=True).reindex(list("ABCDE"), fill_value=0) * 100
        counts = d["zone"].value_counts().reindex(list("ABCDE"), fill_value=0)
        per_pat = (pd.crosstab(d["patient_id"], d["zone"], normalize="index").reindex(columns=list("ABCDE"),
                                                                                      fill_value=0) * 100)
        balanced = per_pat.mean()
        report["phases"][ph] = {"n_predictions": int(len(d)), "n_patients": int(d["patient_id"].nunique()),
                                "counts": counts.astype(int).to_dict(),
                                "pooled_percent": pooled.round(6).to_dict(),
                                "patient_balanced_percent": balanced.round(6).to_dict(),
                                "pooled_percent_A_plus_B": float(pooled["A"] + pooled["B"]),
                                "patient_balanced_percent_A_plus_B": float(balanced["A"] + balanced["B"]),
                                "negative_predictions": int((d["pred"] < 0).sum()),
                                "points_on_a_boundary": int(on.sum()),
                                "zone_changes_with_18.016": int((z != z2).sum())}
        d[["spectrum_id", "patient_id", "pred", "ref", "zone"]].to_csv(out / f"phase_{ph}_zones.csv", index=False)
        per_pat.to_csv(out / f"phase_{ph}_patient_zone_percent.csv")
        for zn in "ABCDE":
            rows.append({"phase": ph, "zone": zn, "n": int(counts[zn]), "pooled_percent": float(pooled[zn]),
                         "patient_balanced_percent": float(balanced[zn])})
    pd.DataFrame(rows).to_csv(out / "error_grid_zone_table.csv", index=False)
    (out / "error_grid_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
