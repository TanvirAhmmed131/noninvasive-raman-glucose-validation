"""Clipping sensitivity for Phases A, B and C.

No reliable source for a physiological glucose range was found (20-600 mg/dL is a meter reporting range, which the
plan excludes), so on 2026-12-07 the author chose to clip each held-out prediction to the reference-glucose range of
the training data that produced it. The bounds use training references only, never the test spectra:
- Phase A, outer fold k: all spectra of the 28 development patients of fold k;
- Phase B, outer fold k: all spectra outside outer test fold k (stored Phase B outer fold manifest);
- Phase C, patient p: the patient's calibration spectra (02_audit/phase_c_inner_day_block_manifest.csv, which lists only the
  3,279 calibration spectra), the data of the final personal refit.
Clipping is applied after prediction only; selection and fitting are unchanged. Reported: PB-MAE and PB-RMSE before
and after clipping, the change, and the number of clipped predictions below and above the bounds.

Usage:  python -I -B 13_clipping_sensitivity.py STUDY_ROOT OUT_DIR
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
    proj = study / "Raman_Glucose_Project"
    meta = load_meta(study)
    g = meta.set_index("spectrum_id")["glucose_mmol_L"]
    P = load_predictions(study)

    pa = pd.read_csv(proj / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv")
    fold_a = pa.set_index("spectrum_id")["outer_fold"]
    pat_fold = pa.groupby("patient_id")["outer_fold"].agg(lambda s: s.unique().tolist())
    check(pat_fold.map(len).eq(1).all(), "Phase A patient in more than one fold")
    bman = pd.read_csv(proj / "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv")
    fold_b = bman.set_index("spectrum_id")["outer_test_fold"]
    check(len(fold_b) == 4341 and fold_b.index.is_unique, "Phase B manifest")
    pb_files = pd.concat([pd.read_csv(proj / f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/"
                                             "outer_predictions_unreferenced.csv") for k in range(1, 6)])
    check((pb_files.set_index("spectrum_id")["outer_fold"].reindex(fold_b.index) == fold_b).all(),
          "Phase B prediction folds differ from the manifest")
    cman = pd.read_csv(proj / "02_audit/phase_c_inner_day_block_manifest.csv")
    calib = cman[cman["phase_c_role"] == "calibration"]
    check(len(calib) == 3279, "Phase C calibration count")
    # The manifest lists only the calibration spectra (inner day blocks); the 666 validation spectra are the predicted
    # ones. Check: disjoint sets, same 33 patients, and every calibration day precedes every validation day.
    val = P["C"]
    check(set(calib["spectrum_id"]).isdisjoint(val["spectrum_id"]), "Phase C calibration and validation overlap")
    check(set(calib["patient_id"]) == set(val["patient_id"]) and val["patient_id"].nunique() == 33, "Phase C patients")
    last_cal = calib.groupby("patient_id")["analysis_day"].max()
    first_val = val.groupby("patient_id")["analysis_day"].min()
    check((last_cal.reindex(first_val.index) < first_val).all(), "Phase C calibration days do not precede validation")

    bounds = {}
    A = P["A"].copy()
    A["fold"] = fold_a.reindex(A["spectrum_id"]).to_numpy()
    lo, hi = {}, {}
    for k in range(1, 6):
        tr = g[fold_a.index[fold_a != k]]
        lo[k], hi[k] = float(tr.min()), float(tr.max())
    A["lo"], A["hi"] = A["fold"].map(lo), A["fold"].map(hi)
    bounds["A"] = {int(k): [lo[k], hi[k]] for k in lo}
    B = P["B"].copy()
    B["fold"] = fold_b.reindex(B["spectrum_id"]).to_numpy()
    lo, hi = {}, {}
    for k in range(1, 6):
        tr = g[fold_b.index[fold_b != k]]
        lo[k], hi[k] = float(tr.min()), float(tr.max())
    B["lo"], B["hi"] = B["fold"].map(lo), B["fold"].map(hi)
    bounds["B"] = {int(k): [lo[k], hi[k]] for k in lo}
    C = P["C"].copy()
    cb = g.reindex(calib["spectrum_id"]).groupby(calib["patient_id"].to_numpy()).agg(["min", "max"])
    C["lo"], C["hi"] = C["patient_id"].map(cb["min"]), C["patient_id"].map(cb["max"])
    bounds["C"] = {int(p): [float(r["min"]), float(r["max"])] for p, r in cb.iterrows()}

    report = {"rule": "clip each prediction to [min, max] of the reference glucose in its own training data",
              "bounds_mmol_L": bounds, "phases": {}}
    for ph, df in (("A", A), ("B", B), ("C", C)):
        check(df[["lo", "hi"]].notna().all().all(), f"Phase {ph}: missing bound")
        df["pred_clipped"] = df["pred"].clip(df["lo"], df["hi"])
        m0, m1 = patient_metrics(df, "pred"), patient_metrics(df, "pred_clipped")
        r = {"n": int(len(df)), "n_clipped_low": int((df["pred"] < df["lo"]).sum()),
             "n_clipped_high": int((df["pred"] > df["hi"]).sum()),
             "patients_affected": sorted(df.loc[df["pred"] != df["pred_clipped"], "patient_id"].unique().tolist()),
             "pb_mae_unclipped": float(m0["mae"].mean()), "pb_mae_clipped": float(m1["mae"].mean()),
             "pb_rmse_unclipped": float(np.sqrt(m0["mse"].mean())), "pb_rmse_clipped": float(np.sqrt(m1["mse"].mean()))}
        r["pb_mae_change"] = r["pb_mae_clipped"] - r["pb_mae_unclipped"]
        r["pb_rmse_change"] = r["pb_rmse_clipped"] - r["pb_rmse_unclipped"]
        report["phases"][ph] = r
        df.to_csv(out / f"phase_{ph}_clipped_predictions.csv", index=False)
    report["gap_A_minus_B_pb_mae_unclipped"] = report["phases"]["A"]["pb_mae_unclipped"] - report["phases"]["B"]["pb_mae_unclipped"]
    report["gap_A_minus_B_pb_mae_clipped"] = report["phases"]["A"]["pb_mae_clipped"] - report["phases"]["B"]["pb_mae_clipped"]
    (out / "clipping_sensitivity_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "bounds_mmol_L"}, indent=2))
