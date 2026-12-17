"""End-to-end check of the seed-20260804 replicate (outer refits) against the stored original runs (read-only).

Compares, for Phase A and Phase B:
  - selected candidate per outer fold (selection.json and outer_predictions.csv) vs the stored outer predictions;
  - refit attempts (Phase A fallback must not have been used where the original did not use it);
  - every held-out prediction (4,341 per phase) vs the stored predictions;
  - PB-MAE and PB-RMSE computed with the script-05 summary function from the replicate and from the stored predictions.
Writes only REPORT_JSON.
Usage: python -I -B 08_multiseed_replicate_final_check.py CODE_05 PROJECT_ROOT RUN_OUT REPORT_JSON
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

code, project, run_out, report = (Path(a).resolve() for a in sys.argv[1:5])
spec = importlib.util.spec_from_file_location("ms05", code)
M = importlib.util.module_from_spec(spec)
sys.modules["ms05"] = M
spec.loader.exec_module(M)  # defines functions only

meta = pd.read_csv(project / "01_raw_extracted/metadata.csv", float_precision="round_trip")
cb = project / "05_modeling/phase_b_random_spectrum_leakage/runtime"
stored = {"A": pd.read_csv(project / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv"),
          "B": pd.concat([pd.read_csv(cb / f"outer_fold_{k:02d}/outer_predictions_unreferenced.csv") for k in range(1, 6)],
                         ignore_index=True)}
base = run_out / f"seed_{M.ORIGINAL_SEED}"
out, all_ok = {}, True
for ph in ("A", "B"):
    rep = pd.concat([pd.read_csv(base / f"phase_{ph}/outer_{k}/outer_predictions.csv") for k in range(1, 6)],
                    ignore_index=True)
    sels = {k: json.loads((base / f"phase_{ph}/outer_{k}/selection.json").read_text(encoding="utf-8")) for k in range(1, 6)}
    st = stored[ph]
    st_sel = st.groupby("outer_fold")["selected_joint_candidate_id"].first().to_dict()
    rep_sel = rep.groupby("outer_fold")["selected_joint_candidate_id"].first().to_dict()
    json_sel = {k: s["selected"] for k, s in sels.items()}
    first_try_ok = {k: s["refit_attempts"][0]["refit"] == "ok" and len(s["refit_attempts"]) == 1 for k, s in sels.items()}
    m = rep.merge(st[["spectrum_id", "outer_fold", "prediction_glucose_mmol_L"]], on="spectrum_id", how="outer",
                  indicator=True, suffixes=("", "_stored"))
    same_rows = bool((m["_merge"] == "both").all() and len(rep) == 4341 and rep["spectrum_id"].is_unique)
    same_fold = bool((m["outer_fold"] == m["outer_fold_stored"]).all())
    max_pred_diff = float((m["prediction_mmol_L"] - m["prediction_glucose_mmol_L"]).abs().max())
    pm_rep = M.patient_metrics(rep, meta)
    pm_st = M.patient_metrics(st.rename(columns={"prediction_glucose_mmol_L": "prediction_mmol_L"}), meta)
    res = {"selected_replicate": rep_sel, "selected_stored": st_sel, "selection_json": json_sel,
           "selection_matches": rep_sel == st_sel == json_sel, "first_refit_succeeded_each_fold": first_try_ok,
           "same_spectra_and_folds": same_rows and same_fold, "max_abs_prediction_diff": max_pred_diff,
           "pb_mae_replicate": float(pm_rep["mae"].mean()), "pb_mae_stored": float(pm_st["mae"].mean()),
           "pb_rmse_replicate": float(np.sqrt(pm_rep["mse"].mean())),
           "pb_rmse_stored": float(np.sqrt(pm_st["mse"].mean()))}
    ok = (res["selection_matches"] and res["same_spectra_and_folds"] and max_pred_diff <= 1e-9
          and abs(res["pb_mae_replicate"] - res["pb_mae_stored"]) <= 1e-9
          and abs(res["pb_rmse_replicate"] - res["pb_rmse_stored"]) <= 1e-9)
    res["phase_pass"] = bool(ok)
    all_ok &= ok
    out[f"phase_{ph}"] = res
out["gap_pb_mae_replicate"] = out["phase_A"]["pb_mae_replicate"] - out["phase_B"]["pb_mae_replicate"]
out["gap_pb_mae_stored"] = out["phase_A"]["pb_mae_stored"] - out["phase_B"]["pb_mae_stored"]
out["ALL_PASS"] = bool(all_ok)
report.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
print(json.dumps(out, indent=2, default=str))
