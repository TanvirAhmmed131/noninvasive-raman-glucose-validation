"""Identity-only baseline.

Each held-out patient-day of the fingerprinting analysis (1,065 days) is predicted with the training-mean glucose of the
patient that the fingerprint assigned it to; every spectrum of the day receives that value. "Training" follows the
fingerprint templates exactly, so the held-out day never contributes:
- assigned to the true patient p: mean reference glucose of p's spectra on all other days (the data of p's template);
- assigned to another patient q: mean reference glucose of all of q's spectra (the data of q's template).
Means are taken over spectra, as in the mean-value comparators. Assignments are the stored ones
(06_diagnostics/subject_fingerprint_analysis/subject_fingerprint_patient_day_results.csv); their patient-macro accuracy
is first recomputed and checked against the stored summary (0.8371).
For context, the same prediction with the true patient (no fingerprint step; "oracle identity") is also computed.
Scoring: patient-balanced MAE and RMSE over all 4,341 spectra (Eq 2 of the manuscript), in mmol/L. No model is fitted.

Usage:  python -I -B 11_identity_only_baseline.py STUDY_ROOT OUT_DIR
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rev_common import check, load_meta, load_predictions, patient_metrics  # noqa: E402

if __name__ == "__main__":
    study, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fp_dir = study / "Raman_Glucose_Project/06_diagnostics/subject_fingerprint_analysis"
    days = pd.read_csv(fp_dir / "subject_fingerprint_patient_day_results.csv")
    summ = json.loads((fp_dir / "subject_fingerprint_summary.json").read_text(encoding="utf-8"))
    meta = load_meta(study)
    check(len(days) == 1065 and not days.duplicated(["patient_id", "analysis_day"]).any(), "patient-day table")
    md = meta.groupby(["patient_id", "analysis_day"]).size().rename("n").reset_index()
    j = days.merge(md, on=["patient_id", "analysis_day"], how="outer", indicator=True)
    check((j["_merge"] == "both").all() and (j["n"] == j["n_spectra"]).all(), "patient-days differ from metadata")
    correct = days["predicted_patient_id"] == days["patient_id"]
    check((correct == days["identification_correct"].astype(str).eq("True")).all(), "correct flag")
    macro = float(correct.groupby(days["patient_id"]).mean().mean())
    check(abs(macro - summ["patient_macro_top1_identification_accuracy"]) < 1e-12, "macro accuracy differs from stored")

    g = meta["glucose_mmol_L"].to_numpy()
    pid, day = meta["patient_id"].to_numpy(), meta["analysis_day"].to_numpy()
    all_mean = pd.Series(g).groupby(pid).mean()
    day_pred = []
    for r in days.itertuples(index=False):
        own_other = g[(pid == r.patient_id) & (day != r.analysis_day)].mean()
        assigned = own_other if r.predicted_patient_id == r.patient_id else all_mean[r.predicted_patient_id]
        day_pred.append({"patient_id": r.patient_id, "analysis_day": r.analysis_day,
                         "predicted_patient_id": r.predicted_patient_id, "identity_only_pred": assigned,
                         "oracle_identity_pred": own_other})
    dp = pd.DataFrame(day_pred)
    check(np.isfinite(dp[["identity_only_pred", "oracle_identity_pred"]].to_numpy()).all(), "non-finite prediction")
    s = meta[["spectrum_id", "patient_id", "analysis_day", "glucose_mmol_L"]].merge(dp, on=["patient_id", "analysis_day"])
    check(len(s) == 4341, "spectrum count")
    s = s.rename(columns={"glucose_mmol_L": "ref"})
    res = {"fingerprint_patient_macro_accuracy": macro}
    for name in ("identity_only_pred", "oracle_identity_pred"):
        m = patient_metrics(s, pred=name)
        res[name] = {"pb_mae": float(m["mae"].mean()), "pb_rmse": float(np.sqrt(m["mse"].mean())),
                     "mean_patient_bias": float(m["bias"].mean())}
        m.to_csv(out / f"{name}_patient_metrics.csv")
    P = load_predictions(study)
    mB = patient_metrics(P["B"])
    res["phase_B_pb_mae_for_reference"] = float(mB["mae"].mean())
    res["phase_B_pb_rmse_for_reference"] = float(np.sqrt(mB["mse"].mean()))
    mA = patient_metrics(P["A"])
    res["phase_A_pb_mae_for_reference"] = float(mA["mae"].mean())
    s.to_csv(out / "identity_only_predictions.csv", index=False)
    (out / "identity_only_baseline_summary.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
