"""The Phase A - Phase B gap and the mean-value comparators across
random outer partitions.

For every seed folder written by 05_multiseed_nested_cv.py (original seed 20260804 replicated, plus ten new seeds),
this script recomputes from the outer prediction files:
  - Phase A and Phase B PB-MAE and PB-RMSE, and the gap (Phase A minus Phase B);
  - the mean-value comparators of the manuscript (Eq for the comparator), built from that seed's own outer folds:
      Phase A: every held-out spectrum predicted by the mean reference glucose of all spectra outside its outer fold
               (the 28 development patients);
      Phase B: every held-out spectrum predicted by the mean reference glucose of the same patient's spectra outside
               its outer fold;
    and each procedure minus its comparator.
The comparators use reference values of training spectra only; no model is fitted.

Checks before anything is written:
  - each seed and phase covers the 4,341 spectra exactly once, with the patient IDs of the metadata;
  - Phase A is patient-disjoint (7 patients per outer fold) and every patient appears in every Phase B outer fold;
  - the procedure metrics equal multiseed_summary.csv (from script 05);
  - for seed 20260804, the comparator predictions equal the stored post hoc comparator predictions of the original
    analysis, and the procedure predictions equal the stored locked predictions.

Usage:  python -I -B 17_multiseed_comparators.py STUDY_ROOT OUT_DIR
STUDY_ROOT contains Raman_Glucose_Project and Raman_Glucose_Publication_Workspace (read only).
OUT_DIR is outputs/item16_multiseed; this script adds multiseed_comparators.csv and multiseed_comparators.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

STUDY = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
PROJ = STUDY / "Raman_Glucose_Project"
AUD = STUDY / "Raman_Glucose_Publication_Workspace" / "Publication_Audits"
ORIGINAL_SEED = 20260804
ATOL = 1e-9


def check(cond, msg):
    if not cond:
        raise SystemExit("CHECK FAILED: " + msg)


def pb(df, pred):
    r = df[pred] - df["ref"]
    g = pd.DataFrame({"p": df["patient_id"], "ae": r.abs(), "se": r ** 2}).groupby("p")
    mae, mse = g["ae"].mean(), g["se"].mean()
    check(len(mae) == 35 and np.isfinite(mae).all() and np.isfinite(mse).all(), "patient metrics")
    return float(mae.mean()), float(np.sqrt(mse.mean()))


meta = pd.read_csv(PROJ / "01_raw_extracted/metadata.csv", float_precision="round_trip")
check(len(meta) == 4341 and meta["spectrum_id"].is_unique, "metadata identity")
info = meta.set_index("spectrum_id")[["patient_id", "glucose_mmol_L"]]


def load(seed_dir, phase):
    files = [seed_dir / f"phase_{phase}/outer_{k}/outer_predictions.csv" for k in range(1, 6)]
    check(all(f.exists() for f in files), f"{seed_dir.name} phase {phase}: missing outer predictions")
    d = pd.concat([pd.read_csv(f, float_precision="round_trip") for f in files], ignore_index=True)
    check(len(d) == 4341 and d["spectrum_id"].is_unique and set(d["spectrum_id"]) == set(info.index),
          f"{seed_dir.name} phase {phase}: not all 4,341 spectra exactly once")
    x = info.reindex(d["spectrum_id"])
    check((x["patient_id"].to_numpy() == d["patient_id"].to_numpy()).all(), f"{seed_dir.name} {phase}: patient IDs")
    d["ref"] = x["glucose_mmol_L"].to_numpy()
    check(np.isfinite(d["prediction_mmol_L"]).all(), f"{seed_dir.name} {phase}: non-finite prediction")
    return d


def comparator_a(d):
    out = np.empty(len(d))
    for k in range(1, 6):
        test = (d["outer_fold"] == k).to_numpy()
        out[test] = d.loc[~test, "ref"].mean()
    return out


def comparator_b(d):
    out = np.empty(len(d))
    for k in range(1, 6):
        test = (d["outer_fold"] == k).to_numpy()
        means = d.loc[~test].groupby("patient_id")["ref"].mean()
        out[test] = means.reindex(d.loc[test, "patient_id"]).to_numpy()
    check(np.isfinite(out).all(), "Phase B comparator: a patient without training spectra")
    return out


summary05 = pd.read_csv(OUT / "multiseed_summary.csv").set_index("seed")
rows = []
for sd in sorted(OUT.glob("seed_*"), key=lambda p: int(p.name.split("_")[1])):
    seed = int(sd.name.split("_")[1])
    A, B = load(sd, "A"), load(sd, "B")
    fa = A.groupby("patient_id")["outer_fold"].nunique()
    check((fa == 1).all() and (A.groupby("outer_fold")["patient_id"].nunique() == 7).all(),
          f"seed {seed}: Phase A not patient-disjoint with 7 patients per fold")
    check((B.groupby("patient_id")["outer_fold"].nunique() == 5).all(), f"seed {seed}: Phase B patient missing a fold")
    A["comp"], B["comp"] = comparator_a(A), comparator_b(B)

    r = {"seed": seed}
    r["A_pb_mae"], r["A_pb_rmse"] = pb(A, "prediction_mmol_L")
    r["B_pb_mae"], r["B_pb_rmse"] = pb(B, "prediction_mmol_L")
    r["A_comp_pb_mae"], r["A_comp_pb_rmse"] = pb(A, "comp")
    r["B_comp_pb_mae"], r["B_comp_pb_rmse"] = pb(B, "comp")
    r["gap_mae"], r["gap_rmse"] = r["A_pb_mae"] - r["B_pb_mae"], r["A_pb_rmse"] - r["B_pb_rmse"]
    for p in "AB":
        r[f"{p}_minus_comp_mae"] = r[f"{p}_pb_mae"] - r[f"{p}_comp_pb_mae"]
        r[f"{p}_minus_comp_rmse"] = r[f"{p}_pb_rmse"] - r[f"{p}_comp_pb_rmse"]
    s = summary05.loc[seed]
    for c in ("A_pb_mae", "A_pb_rmse", "B_pb_mae", "B_pb_rmse", "gap_mae", "gap_rmse"):
        check(abs(r[c] - s[c]) < ATOL, f"seed {seed}: {c} differs from multiseed_summary.csv")

    if seed == ORIGINAL_SEED:  # the replicate must reproduce the stored original predictions and comparators
        stored = {
            "A": pd.read_csv(PROJ / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv"),
            "B": pd.concat([pd.read_csv(PROJ / f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/"
                                               "outer_predictions_unreferenced.csv") for k in range(1, 6)]),
            "Ac": pd.read_csv(AUD / "Phase_A_Training_Mean_Baseline_PostHoc_v1/baseline_predictions_reference_free.csv"),
            "Bc": pd.read_csv(AUD / "Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1/baseline_predictions_reference_free.csv"),
        }
        for key, d, col in (("A", A, "prediction_mmol_L"), ("B", B, "prediction_mmol_L"), ("Ac", A, "comp"), ("Bc", B, "comp")):
            st = stored[key].set_index("spectrum_id")["prediction_glucose_mmol_L"].reindex(d["spectrum_id"])
            check(st.notna().all(), f"original {key}: spectra missing")
            check(np.allclose(st.to_numpy(), d[col].to_numpy(), rtol=0, atol=ATOL),
                  f"original {key}: replicate differs from the stored predictions")
    rows.append(r)

df = pd.DataFrame(rows)
check(len(df) == 11 and ORIGINAL_SEED in df["seed"].values, "expected the original seed and ten new seeds")
new = df[df["seed"] != ORIGINAL_SEED]
check(len(new) == 10, "expected ten new seeds")


def stats(c):
    v = new[c]
    return {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "median": float(v.median()),
            "sd": float(v.std(ddof=1)), "n_positive": int((v > 0).sum())}


doc = {
    "definition": "gap = Phase A minus Phase B; X_minus_comp = procedure minus its mean-value comparator (mmol/L); "
                  "positive = procedure error higher",
    "original_seed": {k: float(v) for k, v in df[df["seed"] == ORIGINAL_SEED].iloc[0].items() if k != "seed"},
    "new_seeds": {"seeds": new["seed"].tolist(),
                  **{c: stats(c) for c in ("A_pb_mae", "A_pb_rmse", "B_pb_mae", "B_pb_rmse", "gap_mae", "gap_rmse",
                                           "A_comp_pb_mae", "A_minus_comp_mae", "A_minus_comp_rmse",
                                           "B_comp_pb_mae", "B_minus_comp_mae", "B_minus_comp_rmse")}},
    "checks": "coverage, fold design, agreement with multiseed_summary.csv, and seed-20260804 agreement with the "
              "stored original predictions and comparators: all passed",
}
df.to_csv(OUT / "multiseed_comparators.csv", index=False)
(OUT / "multiseed_comparators.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
pd.set_option("display.width", 250)
print(df.round(4).to_string(index=False))
print(json.dumps(doc["new_seeds"], indent=2))
