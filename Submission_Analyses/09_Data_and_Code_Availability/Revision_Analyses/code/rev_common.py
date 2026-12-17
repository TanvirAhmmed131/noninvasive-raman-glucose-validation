"""Shared loader for the revision analyses that use the locked original-cohort predictions (items 10-14).

load_predictions(study) returns one frame per procedure with columns spectrum_id, patient_id, analysis_day, pred, ref
(mmol/L). Before returning, every patient MAE and MSE is recomputed and checked against the stored patient metrics, and
the Phase C patient-01 predictions are checked against the item-6 rerun (as in script 03). Nothing is written.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ATOL = 1e-9


def check(cond, msg):
    if not cond:
        raise SystemExit("CHECK FAILED: " + msg)


def patient_metrics(df, pred="pred", ref="ref"):
    r = df[pred] - df[ref]
    g = pd.DataFrame({"p": df["patient_id"], "ae": r.abs(), "se": r ** 2, "e": r}).groupby("p")
    return pd.DataFrame({"n": g.size(), "mae": g["ae"].mean(), "mse": g["se"].mean(), "bias": g["e"].mean()})


def pb_mae(df, pred="pred", ref="ref"):
    return float(patient_metrics(df, pred, ref)["mae"].mean())


def load_meta(study: Path):
    meta = pd.read_csv(study / "Raman_Glucose_Project/01_raw_extracted/metadata.csv", float_precision="round_trip")
    check(len(meta) == 4341 and meta["spectrum_id"].is_unique, "metadata identity")
    return meta


def load_predictions(study: Path):
    proj = study / "Raman_Glucose_Project"
    meta = load_meta(study)
    info = meta.set_index("spectrum_id")[["patient_id", "analysis_day", "glucose_mmol_L"]]

    def frame(df, pred_col):
        check(df["spectrum_id"].is_unique, "duplicate spectrum")
        out = pd.DataFrame({"spectrum_id": df["spectrum_id"].to_numpy(), "pred": df[pred_col].to_numpy(float)})
        x = info.reindex(out["spectrum_id"])
        check(x["glucose_mmol_L"].notna().all(), "prediction without reference")
        check((x["patient_id"].to_numpy() == df["patient_id"].to_numpy()).all(), "patient mismatch")
        out["patient_id"] = x["patient_id"].to_numpy()
        out["analysis_day"] = x["analysis_day"].to_numpy()
        out["ref"] = x["glucose_mmol_L"].to_numpy()
        return out

    A = frame(pd.read_csv(proj / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv"),
              "prediction_glucose_mmol_L")
    B = frame(pd.concat([pd.read_csv(proj / f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/"
                                            "outer_predictions_unreferenced.csv") for k in range(1, 6)],
                        ignore_index=True), "prediction_glucose_mmol_L")
    pc = pd.read_csv(proj / "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
                            "phase_c_final_predictions_with_reference.csv")
    C = frame(pc, "prediction_mmol_L")
    check(np.allclose(C["ref"], pc["glucose_mmol_L"], rtol=0, atol=1e-12), "Phase C reference differs from metadata")
    check(len(A) == 4341 and len(B) == 4341 and len(C) == 666, "prediction counts")

    r01 = pd.read_csv(study / "Submission_Analyses/09_Data_and_Code_Availability/Revision_Analyses/outputs/"
                              "item06_patient01_rerun_v2/final_predictions_unreferenced.csv")
    x = C[C["patient_id"] == 1].merge(r01, on="spectrum_id", how="outer", indicator=True)
    check(len(x) == 20 and (x["_merge"] == "both").all(), "patient 01 rerun rows")
    check(np.allclose(x["pred"], x["prediction_mmol_L"], rtol=0, atol=1e-12), "patient 01 differs from the rerun")

    stored = {"A": proj / "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv",
              "B": proj / "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv",
              "C": proj / "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv"}
    for name, df in (("A", A), ("B", B), ("C", C)):
        m = patient_metrics(df)
        s = pd.read_csv(stored[name]).set_index("patient_id").reindex(m.index)
        check(np.allclose(m["mae"], s["mae_mmol_L"], rtol=0, atol=ATOL), f"Phase {name} patient MAE differs from stored")
        check(np.allclose(m["mse"], s["mse_mmol2_L2"], rtol=0, atol=ATOL), f"Phase {name} patient MSE differs from stored")
    return {"A": A, "B": B, "C": C}
