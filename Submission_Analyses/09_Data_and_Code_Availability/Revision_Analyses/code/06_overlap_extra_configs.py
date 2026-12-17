"""Controlled patient overlap with two more model configurations.

The 400 target-free fit designs (10 repetitions x 5 outer folds x overlap levels k = 0..7) are regenerated with the
original function `generate_target_free_designs` of 08_code/45_run_leakage_severity_analysis.py (imported, unmodified;
its manifest parser checks the manifest hash) and checked against the stored fit-design counts. Each configuration is
then fitted on every design with the frozen numerical code (08_code/raman_preprocessing.py, raman_models.py). Training
sets at k > 0 contain up to 35 patients, which the frozen classes refuse, so their patient-count guards are skipped and
the frozen numerical fit is executed unchanged (as in the Phase B adapters).

Configurations:
- PP02 + RIDGE_A0001 (the original configuration): must reproduce the stored patient metrics (validation);
- PP02 + RIDGE_A10000 (Ridge alpha = 100, same pipeline as the original configuration);
- PP03 + PLS_N06 (PLS with 6 components, the pipeline and model selected in Phase A outer fold 4).
Summaries follow the original analysis: patient metrics per repetition, overlap level and patient (each test patient is
probed once per repetition); PB-MAE and PB-RMSE per repetition and level; mean, SD, min and max over the 10 repetitions.

Threading: the original analysis ran with the default (multi-threaded) BLAS of this machine. For Ridge alpha = 0.01
the lsqr solution is sensitive to the summation order: a 1-thread BLAS limit changes the iteration count (674 vs 700 in
repetition 20260804, fold 1, k = 0) and predictions by up to 0.31 mmol/L. This script therefore uses the default
threading and must be run with WORKERS = 1, so that each fit sees the same thread configuration as the original run.

Usage:  python -I -B 06_overlap_extra_configs.py PROJECT_ROOT OUT_DIR 1
"""
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

CONFIGS = [("validation_PP02_RIDGE_A0001", "PP02_SG15P1_SNV_MC", "RIDGE_A0001"),
           ("PP02_RIDGE_A10000", "PP02_SG15P1_SNV_MC", "RIDGE_A10000"),
           ("PP03_PLS_N06", "PP03_SG15P1_EMSC6_MC", "PLS_N06")]


def load_module(project: Path):
    spec = importlib.util.spec_from_file_location("overlap45", project / "08_code/45_run_leakage_severity_analysis.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["overlap45"] = mod  # needed by the module's dataclasses
    spec.loader.exec_module(mod)
    return mod


def designs(project: Path):
    import sklearn.model_selection as ms
    mod = load_module(project)
    records = mod.parse_manifest_identity_day_prefix(project)
    out = mod.generate_target_free_designs(records, ms)
    stored = pd.read_csv(project / "06_diagnostics/leakage_severity_analysis/leakage_severity_fit_design.csv")
    if len(out) != len(stored):
        raise SystemExit("design count differs")
    for d, (_, s) in zip(out, stored.iterrows()):
        ok = (d.repeat_seed == s.repeat_seed and d.outer_fold == s.outer_fold and d.severity_k == s.severity_k
              and len(d.training_rows) == s.n_training_spectra and len(d.test_rows) == s.n_test_spectra
              and len(d.leakage_training_rows) == s.n_leakage_training_spectra
              and "|".join(map(str, d.overlapped_patient_ids)) == ("" if pd.isna(s.overlapped_patient_ids)
                                                                   else str(s.overlapped_patient_ids)))
        if not ok:
            raise SystemExit(f"design differs from stored fit design: {d.repeat_seed} {d.outer_fold} {d.severity_k}")
    return [(d.repeat_seed, d.outer_fold, d.severity_k, np.array(d.training_rows), np.array(d.test_rows)) for d in out]


def fit_one(args):
    project, pipeline, model_id, items = args
    sys.path.insert(0, str(project / "08_code"))
    import raman_preprocessing as RP
    import raman_models as RM

    class Pre(RP.RamanPreprocessor):
        def fit(self, X_train, spectrum_ids, patient_ids):
            X = self._validate_matrix(X_train)
            ids = self._validate_spectrum_ids(spectrum_ids, X.shape[0])
            self._validate_patient_ids(patient_ids, X.shape[0])
            X = X[np.argsort(ids, kind="mergesort")]
            self.emsc_reference = None
            if self.pipeline_id == "PP03_SG15P1_EMSC6_MC":
                self.emsc_reference = np.mean(self._savgol(X), axis=0, dtype=np.float64)
            prior, _ = self._prior_operations(X)
            self.center_vector = np.mean(prior, axis=0, dtype=np.float64)
            self.shared_state_hash = "overlap_revision"
            self.is_fitted = True
            return self

    class Mod(RM.FrozenRamanRegressor):
        def fit(self, X_train, y_train, spectrum_ids, patient_ids):
            X = self._X(X_train)
            y = np.asarray(y_train, dtype=np.float64)
            ids = self._spectrum_ids(spectrum_ids, len(X))
            order = np.argsort(ids, kind="mergesort")
            X, y = X[order], y[order]
            self.scaler = RM.StandardScaler(**RM.SCALER_PARAMETERS) if self.uses_scaler else None
            X_fit = self.scaler.fit_transform(X) if self.scaler is not None else X
            self.estimator = self._estimator()
            self.warning_messages = self._fit_with_warning_capture(self.estimator, X_fit, y)
            self._validate_estimator_state()
            self.complete_model_state_hash = "overlap_revision"
            self.is_fitted = True
            return self

    meta = pd.read_csv(project / "01_raw_extracted/metadata.csv", float_precision="round_trip")
    spectra = np.load(project / "01_raw_extracted/spectra.npy", mmap_mode="r")
    axis = np.load(project / "01_raw_extracted/raman_axis.npy")
    models = pd.read_csv(project / "02_audit/model_candidate_registry.csv", float_precision="round_trip")
    cfg = models.set_index("model_config_id", drop=False).loc[model_id].to_dict()
    sid, pid, y = meta["spectrum_id"].to_numpy(str), meta["patient_id"].to_numpy(int), meta["glucose_mmol_L"].to_numpy()
    rows = []
    for seed, fold, k, tr, te in items:
        Xtr = np.asarray(spectra[tr], dtype=np.float64)
        if True:  # default BLAS threading, as in the original analysis (see docstring)
            pre = Pre(pipeline, axis, "OUTER_DEVELOPMENT_REFIT", fold, None).fit(Xtr, sid[tr], pid[tr])
            m = Mod(cfg, "OUTER_DEVELOPMENT_REFIT", fold, None)
            m.fit(pre.transform(Xtr), y[tr], sid[tr], pid[tr])
            pred = m.predict(pre.transform(np.asarray(spectra[te], dtype=np.float64)))
        rows.append(pd.DataFrame({"repeat_seed": seed, "outer_fold": fold, "severity_k": k, "source_row": te,
                                  "patient_id": pid[te], "prediction": pred, "reference": y[te]}))
    return pd.concat(rows, ignore_index=True)


def summarize(pred: pd.DataFrame):
    r = pred["prediction"] - pred["reference"]
    d = pred.assign(ae=r.abs(), se=r ** 2, e=r)
    pm = d.groupby(["repeat_seed", "severity_k", "patient_id"]).agg(
        n_test_spectra=("ae", "size"), mae_mmol_L=("ae", "mean"), mse_mmol2_L2=("se", "mean"), bias_mmol_L=("e", "mean")
    ).reset_index()
    rs = pm.groupby(["repeat_seed", "severity_k"]).agg(pb_mae_mmol_L=("mae_mmol_L", "mean"),
                                                      mean_mse=("mse_mmol2_L2", "mean")).reset_index()
    rs["pb_rmse_mmol_L"] = np.sqrt(rs.pop("mean_mse"))
    k0 = rs[rs["severity_k"] == 0].set_index("repeat_seed")
    rs["delta_pb_mae_vs_k0_mmol_L"] = rs["repeat_seed"].map(k0["pb_mae_mmol_L"]) - rs["pb_mae_mmol_L"]
    ar = rs.groupby("severity_k").agg(n_repeats=("pb_mae_mmol_L", "size"), mean_pb_mae_mmol_L=("pb_mae_mmol_L", "mean"),
                                      sd_pb_mae_mmol_L=("pb_mae_mmol_L", "std"), min_pb_mae_mmol_L=("pb_mae_mmol_L", "min"),
                                      max_pb_mae_mmol_L=("pb_mae_mmol_L", "max"),
                                      mean_pb_rmse_mmol_L=("pb_rmse_mmol_L", "mean"),
                                      mean_delta_pb_mae_vs_k0_mmol_L=("delta_pb_mae_vs_k0_mmol_L", "mean")).reset_index()
    return pm, rs, ar


if __name__ == "__main__":
    project, out, workers = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3])
    if workers != 1:
        raise SystemExit("run with WORKERS = 1 (see docstring)")
    out.mkdir(parents=True, exist_ok=True)
    D = designs(project)
    report = {"designs_regenerated_and_match_stored_counts": len(D)}
    chunks = [D[i::workers] for i in range(workers)]
    for name, pipeline, model_id in CONFIGS:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            pred = pd.concat(ex.map(fit_one, [(project, pipeline, model_id, c) for c in chunks]), ignore_index=True)
        if len(pred) != sum(len(d[4]) for d in D):
            raise SystemExit(f"{name}: prediction count differs")
        pm, rs, ar = summarize(pred)
        if name.startswith("validation"):
            st = pd.read_csv(project / "06_diagnostics/leakage_severity_analysis/leakage_severity_patient_metrics.csv")
            m = pm.merge(st, on=["repeat_seed", "severity_k", "patient_id"], how="outer", indicator=True,
                         suffixes=("", "_stored"))
            diff = {"rows_only_one_side": int((m["_merge"] != "both").sum()),
                    "max_abs_mae_diff": float((m["mae_mmol_L"] - m["mae_mmol_L_stored"]).abs().max()),
                    "max_abs_mse_diff": float((m["mse_mmol2_L2"] - m["mse_mmol2_L2_stored"]).abs().max())}
            report["validation_vs_stored_patient_metrics"] = diff
            if diff["rows_only_one_side"] or diff["max_abs_mae_diff"] > 1e-9 or diff["max_abs_mse_diff"] > 1e-8:
                (out / "overlap_extra_configs.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                raise SystemExit(f"validation failed: {diff}")
            continue
        pm.to_csv(out / f"{name}_patient_metrics.csv", index=False)
        rs.to_csv(out / f"{name}_repeat_summary.csv", index=False)
        ar.to_csv(out / f"{name}_across_repeat_summary.csv", index=False)
        report[name] = ar.to_dict("records")
    (out / "overlap_extra_configs.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
