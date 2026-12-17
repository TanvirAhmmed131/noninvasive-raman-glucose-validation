"""Training-mean baseline for the controlled-overlap analysis (Fig 5).

The 400 target-free fit designs (10 repetitions x 5 outer folds x k = 0..7) are regenerated and checked against the
stored fit designs with the functions of script 06 (which imports the original script 45 unmodified). For every design,
each probe spectrum is predicted with the mean reference glucose of that design's training spectra (a constant; no
model is fitted), and errors are summarized exactly as in the original analysis: patient metrics per repetition, level
and patient; PB-MAE and PB-RMSE per repetition and level; mean, SD, min and max over the 10 repetitions.
The horizontal line for Fig 5 is the k = 0 value (training set = all development spectra of the outer fold, no overlap).
Values at k > 0 are reported as well, because their training sets include the reserve days of the overlapping patients.
The script then reads the stored Ridge results and checks whether the k = 0 PB-MAE (4.45) lies above the baseline.

Usage:  python -I -B 12_overlap_training_mean_baseline.py PROJECT_ROOT OUT_DIR
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("overlap06", here / "06_overlap_extra_configs.py")
O6 = importlib.util.module_from_spec(spec)
sys.modules["overlap06"] = O6
spec.loader.exec_module(O6)  # defines functions only (its run code is under __main__)

if __name__ == "__main__":
    project, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    D = O6.designs(project)  # regenerated and checked against the stored fit designs
    meta = pd.read_csv(project / "01_raw_extracted/metadata.csv", float_precision="round_trip")
    pid, y = meta["patient_id"].to_numpy(int), meta["glucose_mmol_L"].to_numpy(float)
    rows = []
    for seed, fold, k, tr, te in D:
        mu = float(y[tr].mean())
        rows.append(pd.DataFrame({"repeat_seed": seed, "outer_fold": fold, "severity_k": k, "source_row": te,
                                  "patient_id": pid[te], "prediction": mu, "reference": y[te]}))
    pred = pd.concat(rows, ignore_index=True)
    pm, rs, ar = O6.summarize(pred)
    pm.to_csv(out / "training_mean_patient_metrics.csv", index=False)
    rs.to_csv(out / "training_mean_repeat_summary.csv", index=False)
    ar.to_csv(out / "training_mean_across_repeat_summary.csv", index=False)

    st = pd.read_csv(project / "06_diagnostics/leakage_severity_analysis/leakage_severity_across_repeat_summary.csv")
    st_rs = pd.read_csv(project / "06_diagnostics/leakage_severity_analysis/leakage_severity_repeat_summary.csv")
    # the probe spectra and patients are the same as in the stored analysis
    st_pm = pd.read_csv(project / "06_diagnostics/leakage_severity_analysis/leakage_severity_patient_metrics.csv")
    keys = ["repeat_seed", "severity_k", "patient_id"]
    same_cells = pm[keys].sort_values(keys).reset_index(drop=True).equals(
        st_pm[keys].sort_values(keys).reset_index(drop=True))
    n_same = bool((pm.sort_values(keys)["n_test_spectra"].to_numpy() ==
                   st_pm.sort_values(keys)["n_test_spectra"].to_numpy()).all())
    k0 = ar[ar["severity_k"] == 0].iloc[0]
    ridge_k0 = float(st.loc[st["severity_k"] == 0, "mean_pb_mae_mmol_L"].iloc[0])
    per_rep = rs[rs["severity_k"] == 0].merge(st_rs[st_rs["severity_k"] == 0][["repeat_seed", "pb_mae_mmol_L"]],
                                              on="repeat_seed", suffixes=("_mean", "_ridge"))
    report = {"designs": len(D), "same_probe_cells_as_stored": bool(same_cells and n_same),
              "baseline_k0_mean_pb_mae": float(k0["mean_pb_mae_mmol_L"]),
              "baseline_k0_sd_pb_mae": float(k0["sd_pb_mae_mmol_L"]),
              "baseline_k0_min_max_pb_mae": [float(k0["min_pb_mae_mmol_L"]), float(k0["max_pb_mae_mmol_L"])],
              "baseline_k0_mean_pb_rmse": float(k0["mean_pb_rmse_mmol_L"]),
              "ridge_k0_mean_pb_mae_stored": ridge_k0,
              "ridge_k0_above_baseline": bool(ridge_k0 > k0["mean_pb_mae_mmol_L"]),
              "ridge_k0_minus_baseline": ridge_k0 - float(k0["mean_pb_mae_mmol_L"]),
              "repetitions_ridge_k0_above_baseline": int((per_rep["pb_mae_mmol_L_ridge"] > per_rep["pb_mae_mmol_L_mean"]).sum()),
              "baseline_by_k_mean_pb_mae": dict(zip(ar["severity_k"].astype(int).tolist(),
                                                    ar["mean_pb_mae_mmol_L"].astype(float).tolist())),
              "ridge_by_k_mean_pb_mae_stored": dict(zip(st["severity_k"].astype(int).tolist(),
                                                        st["mean_pb_mae_mmol_L"].astype(float).tolist()))}
    (out / "overlap_training_mean_baseline.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
