"""Portable check of the headline results of the manuscript.

Recomputes, from the locked prediction files and coded reference values included in this repository, the values
reported in Table 2, Table 3 and S3 Table (MARD) and the cohort counts, and compares each with the value printed in
the manuscript. It uses relative paths, retrains no model, needs no raw dataset and contains no environment checks.

Usage (from the repository root or from this folder):
    python verification/verify_results.py

Requires Python 3.10 with numpy and pandas (see requirements.txt). Exit code 0 means every check passed.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RGP = ROOT / "Raman_Glucose_Project"
PW = ROOT / "Raman_Glucose_Publication_Workspace" / "Publication_Audits"
EXT = RGP / "08_external_replication" / "OSF_V32D4_wrist_replication_v1"

rows = []


def check(item, recomputed, reported, decimals):
    """Pass if the recomputed value rounds (half away from zero) to the value printed in the manuscript."""
    scale = 10 ** decimals
    rounded = np.sign(recomputed) * np.floor(abs(recomputed) * scale + 0.5) / scale
    ok = abs(rounded - reported) < 0.5 / scale
    rows.append((item, recomputed, reported, "PASS" if ok else "FAIL"))


def person_metrics(pred, ref, person):
    """Patient- or participant-balanced metrics (manuscript Eq for PB-MAE and PB-RMSE) and pooled MARD."""
    d = pd.DataFrame({"e": np.asarray(pred, float) - np.asarray(ref, float), "ref": np.asarray(ref, float),
                      "p": np.asarray(person)})
    g = d.groupby("p")
    a = g["e"].apply(lambda e: np.mean(np.abs(e)))
    v = g["e"].apply(lambda e: np.mean(e ** 2))
    b = g["e"].mean()
    mard = 100.0 * np.mean(np.abs(d["e"]) / d["ref"])
    return {"pb_mae": a.mean(), "pb_rmse": np.sqrt(v.mean()), "bias": b.mean(), "mard": mard, "n_persons": len(a)}


# ---------------------------------------------------------------- cohort counts
meta = pd.read_csv(RGP / "01_raw_extracted" / "metadata.csv")
check("Original cohort: spectra", len(meta), 4341, 0)
check("Original cohort: patients", meta["patient_id"].nunique(), 35, 0)
ret = pd.read_csv(EXT / "retained_spectra_manifest.csv")
main = ret[ret["main"].astype(str).str.lower() == "true"]
check("External cohort: retained wrist spectra", len(main), 353, 0)
check("External cohort: participants", main["participant_id"].nunique(), 45, 0)
ref = meta.set_index("spectrum_id")["glucose_mmol_L"]

# ---------------------------------------------------------------- Table 2: Phases A, B and C
pa = pd.read_csv(RGP / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv")
pb = pd.concat([pd.read_csv(RGP / f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/"
                                  "outer_predictions_unreferenced.csv") for k in range(1, 6)])
pc = pd.concat([pd.read_csv(f) for f in sorted((RGP / "05_modeling/phase_c_patient_specific_temporal/runtime")
                                               .glob("patient_*/final_predictions_unreferenced.csv"))])
A = person_metrics(pa["prediction_glucose_mmol_L"], ref.loc[pa["spectrum_id"]], pa["patient_id"])
B = person_metrics(pb["prediction_glucose_mmol_L"], ref.loc[pb["spectrum_id"]], pb["patient_id"])
C = person_metrics(pc["prediction_mmol_L"], ref.loc[pc["spectrum_id"]], pc["patient_id"])
check("Phase A predictions (all spectra)", len(pa), 4341, 0)
check("Phase B predictions (all spectra)", len(pb), 4341, 0)
check("Phase C evaluated patients", C["n_persons"], 33, 0)
for name, m, exp in [("Phase A", A, (3.45, 4.43, -0.48)), ("Phase B", B, (2.32, 3.04, -0.01)),
                     ("Phase C", C, (2.51, 3.43, 0.02))]:
    check(f"{name} PB-MAE (mmol/L)", m["pb_mae"], exp[0], 2)
    check(f"{name} PB-RMSE (mmol/L)", m["pb_rmse"], exp[1], 2)
    check(f"{name} mean patient bias (mmol/L)", m["bias"], exp[2], 2)
check("Gap A - B, PB-MAE (mmol/L)", A["pb_mae"] - B["pb_mae"], 1.13, 2)
check("Gap A - B, PB-RMSE (mmol/L)", A["pb_rmse"] - B["pb_rmse"], 1.39, 2)

# 95% CI of the gap: percentile limits of the stored paired patient-bootstrap replicates (numpy linear quantiles)
rep = pd.read_csv(RGP / "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
                        "phase_b_paired_bootstrap_replicates.csv")
check("Stored bootstrap replicates", len(rep), 10000, 0)
for col, lo, hi in [("gap_mae_mmol_L", 0.85, 1.43), ("gap_rmse_mmol_L", 1.03, 1.76)]:
    q = np.quantile(rep[col].to_numpy(), [0.025, 0.975], method="linear")
    check(f"Gap CI lower, {col}", q[0], lo, 2)
    check(f"Gap CI upper, {col}", q[1], hi, 2)

# Mean-value comparators (Table 2)
for name, folder, m, exp in [
        ("Phase A", "Phase_A_Training_Mean_Baseline_PostHoc_v1", A, (3.34, 4.21, 0.11)),
        ("Phase B", "Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1", B, (2.92, 3.76, -0.59)),
        ("Phase C", "Phase_C_Calibration_Mean_Baseline_PostHoc_v1", C, (2.98, 3.86, -0.47))]:
    cp = pd.read_csv(PW / folder / "baseline_predictions_reference_free.csv")
    cm = person_metrics(cp["prediction_glucose_mmol_L"], ref.loc[cp["spectrum_id"]], cp["patient_id"])
    check(f"{name} comparator PB-MAE (mmol/L)", cm["pb_mae"], exp[0], 2)
    check(f"{name} comparator PB-RMSE (mmol/L)", cm["pb_rmse"], exp[1], 2)
    check(f"{name} minus comparator, PB-MAE (mmol/L)", m["pb_mae"] - cm["pb_mae"], exp[2], 2)

# MARD (S3 Table, pooled over prediction events)
check("Phase A MARD (%)", A["mard"], 41.3, 1)
check("Phase B MARD (%)", B["mard"], 28.5, 1)
check("Phase C MARD (%)", C["mard"], 30.9, 1)

# ---------------------------------------------------------------- Table 3: external cohort
# Participant-level MAE and MSE are stored per design; the external glucose references themselves are part of the
# OSF archive (not redistributed), so these checks aggregate the stored participant metrics with the manuscript rule.
pm = pd.read_csv(EXT / "patient_metrics.csv")
ext = {}
for regime, label, exp in [(0, "EXT-PD", (54.1, 70.8)), (1, "EXT-SL", (37.4, 51.0))]:
    s = pm[(pm["cohort"] == 0) & (pm["budget"] == 0) & (pm["regime"] == regime)]
    ext[label] = (s["MAE_p_mg_dL"].mean(), np.sqrt(s["MSE_p_mg_dL_squared"].mean()))
    check(f"{label} participants", len(s), 45, 0)
    check(f"{label} PB-MAE (mg/dL)", ext[label][0], exp[0], 1)
    check(f"{label} PB-RMSE (mg/dL)", ext[label][1], exp[1], 1)
check("EXT-PD - EXT-SL, PB-MAE (mg/dL)", ext["EXT-PD"][0] - ext["EXT-SL"][0], 16.6, 1)
check("EXT-PD - EXT-SL, PB-RMSE (mg/dL)", ext["EXT-PD"][1] - ext["EXT-SL"][1], 19.8, 1)
check("EXT-PD - EXT-SL, PB-MAE (mmol/L, /18)", (ext["EXT-PD"][0] - ext["EXT-SL"][0]) / 18, 0.92, 2)
ec = pd.read_csv(PW / "EXT_PD_Training_Mean_Baseline_PostHoc_v1" / "participant_metrics.csv")
ec = ec[ec["rule"] == "primary_spectrum_weighted"]
check("EXT-PD comparator PB-MAE (mg/dL)", ec["MAE_mg_dL"].mean(), 58.0, 1)
check("EXT-PD comparator PB-RMSE (mg/dL)", np.sqrt(ec["MSE_mg_dL_squared"].mean()), 72.9, 1)
check("EXT-PD minus comparator, PB-MAE (mg/dL)", ext["EXT-PD"][0] - ec["MAE_mg_dL"].mean(), -3.9, 1)

# ---------------------------------------------------------------- report
width = max(len(r[0]) for r in rows)
print(f"{'Check':<{width}}  {'Recomputed':>14}  {'Manuscript':>10}  Result")
for item, rec, rep_, res in rows:
    print(f"{item:<{width}}  {rec:>14.6f}  {rep_:>10}  {res}")
n_fail = sum(r[3] == "FAIL" for r in rows)
print(f"\n{len(rows)} checks, {len(rows) - n_fail} passed, {n_fail} failed")
sys.exit(1 if n_fail else 0)
