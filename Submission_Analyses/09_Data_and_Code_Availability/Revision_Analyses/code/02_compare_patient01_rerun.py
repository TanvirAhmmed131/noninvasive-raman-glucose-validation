"""Compare the rerun of Phase C patient 01 (corrected v2 engine) with the stored predictions.

Compares the selected configuration, the inner-CV selection errors and every reference-free prediction, then writes
a JSON report. No reference glucose is read here.
Usage: python -I -B 02_compare_patient01_rerun.py STORED_PATIENT01_DIR RERUN_DIR OUT_JSON
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

stored, rerun, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
a = pd.read_csv(stored / "final_predictions_unreferenced.csv")
b = pd.read_csv(rerun / "final_predictions_unreferenced.csv")
sa = json.loads((stored / "patient_selection_lock.json").read_text(encoding="utf-8"))
sb = json.loads((rerun / "patient_selection_lock.json").read_text(encoding="utf-8"))

keys = ["patient_id", "spectrum_id", "source_row", "analysis_day"]
m = a.merge(b, on=keys, suffixes=("_stored", "_rerun"), how="outer", indicator=True)
diff = (m["prediction_mmol_L_rerun"] - m["prediction_mmol_L_stored"]).abs()
fields = ["selected_model_config_id", "selected_n_components", "selected_oof_mae", "selected_oof_rmse"]
report = {
    "stored_rows": len(a), "rerun_rows": len(b),
    "rows_matched_on_identity": int((m["_merge"] == "both").sum()),
    "selection_stored": {k: sa.get(k) for k in fields},
    "selection_rerun": {k: sb.get(k) for k in fields},
    "same_selected_configuration": sa.get("selected_model_config_id") == sb.get("selected_model_config_id"),
    "max_abs_prediction_difference_mmol_L": float(diff.max()),
    "mean_abs_prediction_difference_mmol_L": float(diff.mean()),
    "predictions_identical_within_1e-12": bool((diff <= 1e-12).all()),
    "engine_sha256_stored": sa.get("engine_sha256"), "engine_sha256_rerun": sb.get("engine_sha256"),
}
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
