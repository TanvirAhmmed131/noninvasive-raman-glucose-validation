"""Within-patient tracking for Phases A, B and C.

For each patient, from the locked held-out predictions (mmol/L, no refitting):
- Pearson correlation between prediction and reference over the patient's held-out spectra. It is undefined when the
  patient's predictions (or references) are constant, e.g. for the mean-only candidate selected in Phase A fold 1;
  such patients are counted and left out of the correlation summaries;
- centered MAE: the mean absolute difference after subtracting the patient's own mean from the predictions and from the
  references, i.e. mean |(yhat - mean yhat_p) - (y - mean y_p)|. It removes each patient's level and bias and keeps
  only the tracking of changes within the patient;
- for scale, the centered MAE of a constant prediction, mean |y - mean y_p| (no tracking at all).
Summaries: median, quartiles and mean of the patient correlations; number of patients with r > 0; patient-balanced
centered MAE (mean over patients) beside the constant-prediction value.

Usage:  python -I -B 10_within_patient_tracking.py STUDY_ROOT OUT_DIR
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rev_common import load_predictions  # noqa: E402


def per_patient(df):
    rows = []
    for p, g in df.groupby("patient_id"):
        yh, y = g["pred"].to_numpy(float), g["ref"].to_numpy(float)
        sd_ok = np.std(yh) > 1e-12 and np.std(y) > 1e-12
        r = float(np.corrcoef(yh, y)[0, 1]) if sd_ok else np.nan
        rows.append({"patient_id": int(p), "n": len(g), "pearson_r": r,
                     "centered_mae": float(np.mean(np.abs((yh - yh.mean()) - (y - y.mean())))),
                     "constant_centered_mae": float(np.mean(np.abs(y - y.mean()))),
                     "sd_pred": float(np.std(yh, ddof=1)) if len(g) > 1 else np.nan,
                     "sd_ref": float(np.std(y, ddof=1)) if len(g) > 1 else np.nan})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    study, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    for ph, df in load_predictions(study).items():
        t = per_patient(df)
        t.to_csv(out / f"phase_{ph}_patient_tracking.csv", index=False)
        r = t["pearson_r"].dropna()
        report[ph] = {"n_patients": int(len(t)), "n_patients_r_undefined": int(t["pearson_r"].isna().sum()),
                      "undefined_r_patients": t.loc[t["pearson_r"].isna(), "patient_id"].tolist(),
                      "r_median": float(r.median()), "r_q1": float(r.quantile(0.25)), "r_q3": float(r.quantile(0.75)),
                      "r_mean": float(r.mean()), "r_min": float(r.min()), "r_max": float(r.max()),
                      "n_r_positive": int((r > 0).sum()), "n_r_defined": int(len(r)),
                      "pb_centered_mae": float(t["centered_mae"].mean()),
                      "pb_constant_centered_mae": float(t["constant_centered_mae"].mean()),
                      "n_patients_centered_mae_below_constant": int((t["centered_mae"] < t["constant_centered_mae"]).sum())}
    (out / "within_patient_tracking_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
