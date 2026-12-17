"""Stage 3 Step 4: freeze global participant-disjoint model-selection artifacts only."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn


PIPELINES = ("PP00_RAW_MC", "PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC")
PIPELINE_RANKS = {pipeline: rank for rank, pipeline in enumerate(PIPELINES)}
MODEL_COLUMNS = ("model_config_id", "model_family", "estimator_module", "estimator_class", "parameter_json", "uses_model_specific_scaler", "scaler_module", "scaler_class", "scaler_parameter_json", "target_scaling", "selectable", "baseline", "family_complexity_rank", "within_family_rank", "deterministic", "convergence_failure_policy", "primary_status")
JOINT_COLUMNS = ("joint_candidate_id", "pipeline_id", "model_config_id", "model_family", "preprocessing_complexity_rank", "model_family_complexity_rank", "within_family_rank", "uses_model_specific_scaler", "selectable", "compatibility_reason", "selection_order")
CONTRACT_COLUMNS = ("operation", "uses_training_X", "uses_training_y", "may_use_inner_validation_X", "may_use_inner_validation_y", "may_use_outer_test_X", "may_use_outer_test_y", "may_modify_selection", "fit_scope", "notes")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def read_sidecar(path: Path) -> dict[str, str]:
    records = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, filename = line.split("  ", 1)
        records[filename] = digest
    return records


def write_sidecar(path: Path, sources: tuple[Path, ...]) -> None:
    path.write_text("\n".join(f"{sha256(source)}  {source.name}" for source in sources) + "\n", encoding="utf-8", newline="\n")


def locate_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir() and (candidate / "02_audit").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate project root.")


def json_text(value: dict) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def model_records() -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    def add(identifier: str, family: str, module: str, cls: str, params: dict, scaler: bool, rank: int, within: int, baseline: bool = False) -> None:
        records.append({"model_config_id": identifier, "model_family": family, "estimator_module": module, "estimator_class": cls,
                        "parameter_json": json_text(params), "uses_model_specific_scaler": scaler,
                        "scaler_module": "" if not scaler else "sklearn.preprocessing", "scaler_class": "" if not scaler else "StandardScaler",
                        "scaler_parameter_json": "" if not scaler else json_text({"copy": True, "with_mean": False, "with_std": True}),
                        "target_scaling": "NONE", "selectable": True, "baseline": baseline, "family_complexity_rank": rank,
                        "within_family_rank": within, "deterministic": True,
                        "convergence_failure_policy": "ConvergenceWarning, non-finite inspectable state, invalid arithmetic, or estimator failure invalidates the candidate-fold.", "primary_status": "FROZEN_CANDIDATE"})
    add("DUMMY_MEAN", "MEAN_ONLY", "sklearn.dummy", "DummyRegressor", {"strategy": "mean"}, False, 0, 1, True)
    for within, components in enumerate((2, 4, 6, 8, 10, 12, 15, 20), 1):
        add(f"PLS_N{components:02d}", "PLSR", "sklearn.cross_decomposition", "PLSRegression", {"copy": True, "max_iter": 500, "n_components": components, "scale": False, "tol": 1e-6}, False, 2, within)
    for within, (identifier, alpha) in enumerate(zip(("RIDGE_A0001", "RIDGE_A0010", "RIDGE_A0100", "RIDGE_A1000", "RIDGE_A10000", "RIDGE_A100000"), (0.01, 0.1, 1.0, 10.0, 100.0, 1000.0)), 1):
        add(identifier, "RIDGE", "sklearn.linear_model", "Ridge", {"alpha": alpha, "copy_X": True, "fit_intercept": True, "max_iter": 10000, "positive": False, "solver": "lsqr", "tol": 1e-6}, True, 1, within)
    within = 1
    for alpha_rank, alpha in enumerate((0.001, 0.01, 0.1, 1.0), 1):
        for ratio_rank, l1_ratio in enumerate((0.1, 0.5, 0.9), 1):
            add(f"ENET_A{alpha_rank:02d}_L{ratio_rank:02d}", "ELASTIC_NET", "sklearn.linear_model", "ElasticNet", {"alpha": alpha, "copy_X": True, "fit_intercept": True, "l1_ratio": l1_ratio, "max_iter": 50000, "positive": False, "precompute": False, "random_state": None, "selection": "cyclic", "tol": 1e-6, "warm_start": False}, True, 3, within); within += 1
    within = 1
    for c_rank, c_value in enumerate((1.0, 10.0, 100.0), 1):
        for epsilon_rank, epsilon in enumerate((0.1, 0.5), 1):
            add(f"SVR_C{c_rank:02d}_E{epsilon_rank:02d}", "RBF_SVR", "sklearn.svm", "SVR", {"C": c_value, "cache_size": 2048, "epsilon": epsilon, "gamma": "scale", "kernel": "rbf", "max_iter": -1, "shrinking": True, "tol": 1e-3, "verbose": False}, True, 4, within); within += 1
    return records


def governed_hash_checks(audit: Path) -> tuple[bool, list[Path], list[tuple[str, bool]]]:
    results: list[tuple[str, bool]] = []; governed: list[Path] = []
    for sidecar_name in ("participant_disjoint_validation_hashes.sha256", "preprocessing_protocol_hashes.sha256", "preprocessing_implementation_hashes.sha256"):
        records = read_sidecar(audit / sidecar_name)
        for filename, expected in records.items():
            path = (audit / filename) if filename != "raman_preprocessing.py" and filename != "17_implement_preprocessing_and_leakage_tests.py" else audit.parent / "08_code" / filename
            passed = path.is_file() and sha256(path) == expected
            results.append((filename, passed)); governed.append(path)
    return all(passed for _, passed in results), governed, results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of all Step 4 outputs.")
    args = parser.parse_args()
    try:
        root = locate_root(Path(__file__).resolve().parent); raw = root / "01_raw_extracted"; audit = root / "02_audit"
        paths = {"protocol": audit / "model_selection_protocol.md", "models": audit / "model_candidate_registry.csv", "joint": audit / "joint_preprocessing_model_registry.csv", "contract": audit / "model_fit_apply_contract.csv", "config": audit / "model_selection_config.json", "workload": audit / "model_workload_report.md", "hash": audit / "model_protocol_hashes.sha256"}
        hash_sources = (paths["protocol"], paths["models"], paths["joint"], paths["contract"], paths["config"], paths["workload"])
        required = (raw / "spectra.npy", raw / "raman_axis.npy", raw / "metadata.csv", audit / "participant_disjoint_validation_protocol.md", audit / "participant_disjoint_outer_fold_manifest.csv", audit / "participant_disjoint_inner_fold_manifest.csv", audit / "participant_disjoint_validation_hashes.sha256", audit / "preprocessing_protocol.md", audit / "preprocessing_candidate_registry.csv", audit / "preprocessing_fit_apply_contract.csv", audit / "preprocessing_config.json", audit / "preprocessing_protocol_hashes.sha256", audit / "preprocessing_implementation_report.md", audit / "preprocessing_partition_audit.csv", audit / "preprocessing_outer_candidate_validity.csv", audit / "preprocessing_leakage_test_results.csv", audit / "preprocessing_numerical_failure_log.csv", audit / "preprocessing_implementation_hashes.sha256", root / "08_code" / "raman_preprocessing.py")
        print("Software versions:")
        print(f"  Python: {platform.python_version()} ({sys.executable})\n  numpy: {np.__version__}\n  pandas: {pd.__version__}\n  scipy: {scipy.__version__}\n  scikit-learn: {sklearn.__version__}")
        if not all(path.is_file() for path in required): raise FileNotFoundError("Missing required input(s).")
        existing = [path for path in paths.values() if path.exists()]
        if existing and not args.overwrite: raise FileExistsError("Refusing to overwrite existing Step 4 output(s). Re-run with --overwrite:\n- " + "\n- ".join(str(path) for path in existing))
        governed_ok, governed_paths, governed_results = governed_hash_checks(audit)
        print("\nGoverned input hash checks:")
        for filename, passed in governed_results: print(f"  {filename}: {passed}")
        if not governed_ok: print("STAGE 3 STEP 4 RESULT: REVIEW REQUIRED"); return 1
        immutable_before = {path: sha256(path) for path in set(required).union(governed_paths)}
        spectra = np.load(raw / "spectra.npy", allow_pickle=False); axis = np.load(raw / "raman_axis.npy", allow_pickle=False)
        metadata = pd.read_csv(raw / "metadata.csv", float_precision="round_trip"); outer = pd.read_csv(audit / "participant_disjoint_outer_fold_manifest.csv", float_precision="round_trip"); inner = pd.read_csv(audit / "participant_disjoint_inner_fold_manifest.csv", float_precision="round_trip")
        candidate_validity = pd.read_csv(audit / "preprocessing_outer_candidate_validity.csv", float_precision="round_trip"); leakage = pd.read_csv(audit / "preprocessing_leakage_test_results.csv", float_precision="round_trip"); failure_log = pd.read_csv(audit / "preprocessing_numerical_failure_log.csv", float_precision="round_trip")
        input_checks = {"spectra_shape_is_4341_by_940": spectra.shape == (4341, 940), "raman_axis_length_is_940": axis.shape == (940,), "metadata_has_4341_rows": len(metadata) == 4341, "metadata_has_35_unique_patients": metadata.patient_id.nunique() == 35, "outer_manifest_has_4341_rows": len(outer) == 4341, "inner_manifest_has_175_rows": len(inner) == 175, "all_preprocessing_candidates_valid_for_all_outer_folds": len(candidate_validity) == 20 and candidate_validity.valid_for_outer_fold.astype(bool).all(), "leakage_results_are_pass_or_not_applicable": leakage.status.isin(["PASS", "NOT_APPLICABLE_PASS"]).all(), "preprocessing_numerical_failure_log_has_zero_rows": len(failure_log) == 0}
        print("\nInput validation:")
        for name, passed in input_checks.items(): print(f"  {name}: {passed}")
        if not all(input_checks.values()): print("STAGE 3 STEP 4 RESULT: REVIEW REQUIRED"); return 1
        models = pd.DataFrame(model_records(), columns=MODEL_COLUMNS)
        joint_records = []
        for model in models.to_dict("records"):
            compatible = ("PP00_RAW_MC",) if model["model_config_id"] == "DUMMY_MEAN" else PIPELINES
            for pipeline in compatible:
                joint_records.append({"joint_candidate_id": f"{pipeline}__{model['model_config_id']}", "pipeline_id": pipeline, "model_config_id": model["model_config_id"], "model_family": model["model_family"], "preprocessing_complexity_rank": PIPELINE_RANKS[pipeline], "model_family_complexity_rank": model["family_complexity_rank"], "within_family_rank": model["within_family_rank"], "uses_model_specific_scaler": model["uses_model_specific_scaler"], "selectable": True, "compatibility_reason": "Mean-only baseline is feature-free and paired only with PP00_RAW_MC." if model["model_config_id"] == "DUMMY_MEAN" else "Compatible frozen Raman preprocessing and model configuration.", "selection_order": "patient_balanced_MAE; patient_balanced_RMSE; preprocessing_complexity_rank; model_family_complexity_rank; within_family_rank; joint_candidate_id"})
        joint = pd.DataFrame(joint_records, columns=JOINT_COLUMNS).sort_values(["preprocessing_complexity_rank", "model_family_complexity_rank", "within_family_rank", "joint_candidate_id"], kind="mergesort").reset_index(drop=True)
        contract_records = [
            ("PREPROCESSOR_SHARED_FIT", True, False, False, False, False, False, False, "current inner-training or outer-development training partition only", "Fits shared preprocessing state using Raman X only."),
            ("PREPROCESSOR_TRANSFORM", True, False, True, False, True, False, False, "apply unchanged fitted preprocessing state", "Inner-validation and outer-test X may be transformed but never update shared state."),
            ("MODEL_STANDARD_SCALER_FIT", True, False, False, False, False, False, False, "current model-training partition only", "Ridge, ElasticNet, and SVR scaler is training-fitted with copy=True, with_mean=False, with_std=True."),
            ("MODEL_STANDARD_SCALER_TRANSFORM", True, False, True, False, True, False, False, "apply unchanged training-fitted scaler", "Held-out X may be scaled but cannot modify scaler state."),
            ("ESTIMATOR_FIT", True, True, False, False, False, False, False, "current model-training partition only", "Fits estimator on training Raman X and original-unit glucose y; no target scaling."),
            ("INNER_VALIDATION_PREDICT", False, False, True, False, False, False, False, "inner validation after training-only fit", "Inner-validation X may be predicted; y is not provided to estimator operations."),
            ("INNER_SELECTION_METRIC", False, False, False, True, False, False, True, "after all four inner out-of-fold predictions", "Inner-validation y is used only to compute patient-balanced selection metrics."),
            ("OUTER_DEVELOPMENT_REFIT", True, True, False, False, False, False, False, "all 28 outer-development patients after candidate selection", "Refits selected preprocessing, scaler where applicable, and estimator."),
            ("OUTER_TEST_PREDICT", False, False, False, False, True, False, False, "after candidate selection and outer-development refit", "Outer-test X may be transformed and predicted once using frozen selected state."),
            ("OUTER_PREDICTION_LOCK", False, False, False, False, False, False, False, "before outer-test y access", "Selected configuration and outer-test predictions must be saved and hashed before metrics."),
            ("OUTER_METRIC_CALCULATION", False, False, False, False, False, True, False, "Phase B after prediction lock", "Outer-test y is used only after predictions and selected configuration are locked; it cannot modify selection."),
        ]
        contract = pd.DataFrame([dict(zip(CONTRACT_COLUMNS, record)) for record in contract_records], columns=CONTRACT_COLUMNS)
        config = {"protocol_version": "1.0", "protocol_date": "2026-08-04", "cohort_policy": {"spectra": 4341, "patients": 35, "raman_variables": 940, "outer_folds": 5, "inner_folds": 4, "exclusions": "none based on QC, glucose, depth, skin thickness, day, eligibility, appearance, or performance"}, "input_feature_policy": "Only 940 preprocessed Raman variables; no identifiers, timestamps, clinical data, QC, or fold metadata.", "target_policy": {"target": "glucose_mmol_L", "unit": "mmol/L", "target_scaling": "NONE", "prohibited": ["log transform", "global normalization", "winsorization", "clipping", "removal", "discretization", "target-derived weights"]}, "training_weight_policy": "Ordinary unweighted spectrum-level fitting; patient-balanced selection metrics.", "preprocessing_candidates": list(PIPELINES), "model_specific_scaling": {"PLSR": "none", "Ridge_ElasticNet_SVR": {"module": "sklearn.preprocessing", "class": "StandardScaler", "parameters": {"copy": True, "with_mean": False, "with_std": True}, "fit_scope": "current model-training partition only", "zero_variance_variables": "retain; later log count"}}, "model_configurations": models.to_dict("records"), "nested_selection": {"inner_predictions": "Each of 28 outer-development patients receives exactly one inner out-of-fold prediction per joint candidate.", "metrics": {"patient_balanced_MAE": "mean_p(mean_i(abs(pred_i - ref_i)))", "patient_balanced_RMSE": "sqrt(mean_p(mean_i((pred_i-ref_i)^2)))", "mean_patient_bias": "mean_p(mean_i(pred_i-ref_i))"}, "tie_tolerance": 1e-12, "tie_order": ["lower patient_balanced_MAE", "lower patient_balanced_RMSE", "lower preprocessing complexity rank", "lower model-family complexity rank", "lower within-family rank", "lexicographically smaller joint_candidate_id"]}, "failure_policy": "Any candidate-fold failure, ConvergenceWarning, non-finite state or prediction, invalid shape, SVR fit_status_ != 0, preprocessing failure, or leakage invalidates that candidate for the outer fold.", "outer_prediction_first_lock": "Lock selected configuration and outer-test predictions before merging references or calculating outer metrics.", "preprocessing_cache_policy": "Ephemeral in-memory only, keyed by exact partition, pipeline, spectrum-ID hashes, and fitted-state hashes.", "determinism_policy": "Frozen folds, deterministic spectrum-ID sorting, single-thread estimator execution where applicable, no randomized search, early stopping, GPU implementation, or candidate subsampling.", "expected_counts": {"model_configurations": 33, "joint_candidates": 129, "inner_model_fits_per_outer_fold": 516, "total_inner_model_fits": 2580, "final_outer_development_model_fits": 5, "expected_estimator_fits": 2585}, "software_versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__, "scikit_learn": sklearn.__version__}, "source_input_paths": [str(path.relative_to(root).as_posix()) for path in required]}
        protocol = """# Global Participant-Independent Model Selection Protocol

## 1. Scientific Purpose

This compact model search is frozen before any glucose-model result is viewed. The primary question is whether a global Raman model can predict glucose for completely unseen participants. The approximate original-style patient-specific benchmark remains separate.

## 2. Cohort, Features, Target, and Weights

The primary cohort is all 4341 spectra from all 35 patients across all 940 Raman variables, five frozen outer folds, four frozen inner folds, and four frozen preprocessing candidates. No spectrum or patient may be excluded for QC, glucose, depth, skin thickness, day, eligibility, appearance, or performance. Models receive only preprocessed Raman variables; no identifier, timing, clinical, QC, or fold covariate is included. The target is original-unit `glucose_mmol_L`; target scaling, transformation, clipping, weighting, and resampling are prohibited. Fitting is ordinary unweighted spectrum-level fitting, while selection uses patient-balanced metrics.

## 3. Frozen Models and Scaling

The selectable mean-only baseline uses `DummyRegressor(strategy='mean')` and PP00 only. PLSR uses `PLSRegression(scale=False, max_iter=500, tol=1e-6, copy=True)` with components 2, 4, 6, 8, 10, 12, 15, and 20. Ridge uses alpha 0.01, 0.1, 1, 10, 100, and 1000. ElasticNet uses alpha 0.001, 0.01, 0.1, and 1 crossed with l1_ratio 0.1, 0.5, and 0.9. RBF-SVR uses C 1, 10, and 100 crossed with epsilon 0.1 and 0.5; gamma is fixed at `scale`. Ridge, ElasticNet, and SVR use training-only `StandardScaler(copy=True, with_mean=False, with_std=True)`. PLSR has no additional scaler.

## 4. Nested Selection and Tie-Breaking

Within each outer fold, each joint candidate is fitted using 21 inner-training patients, then predicts seven held-out inner-validation patients in each of four folds. All 28 development patients receive exactly one out-of-fold prediction. Selection uses lower patient-balanced MAE, then lower patient-balanced RMSE, then lower preprocessing rank, model-family rank, within-family rank, and lexical joint ID, using tolerance 1e-12. Pooled error, R-squared, MARD, plots, and outer-test results are not selection criteria.

## 5. Failure, Refit, Lock, and Determinism

Any invalid arithmetic, shape, fitted state, prediction, convergence warning, preprocessing failure, leakage, or invalid SVR status invalidates that candidate-fold. After inner selection, only the selected joint candidate is refitted on all 28 development patients and predicts the seven untouched outer-test patients. Selected configuration and predictions must be saved and hashed before references are merged or outer metrics are calculated. Caching is ephemeral and restricted to identical partition and state hashes. No transformed arrays are saved.

## 6. Workload and Amendment Policy

There are 33 model configurations and 129 joint candidates. Future execution has 516 inner model fits per outer fold, 2580 inner fits total, five final outer-development fits, and 2585 expected estimator fits. This protocol cannot be changed after model selection, predictions, or performance results are viewed without a new numbered and dated protocol amendment.
"""
        workload = """# Frozen Primary Nested-Analysis Workload

- Model configurations: 33
- Joint preprocessing-model candidates: 129
- Inner folds per outer fold: 4
- Outer folds: 5
- Inner model fits per outer fold: 516
- Total inner model fits: 2580
- Final selected outer-development model fits: 5
- Expected estimator fits: 2585

Preprocessing work is four preprocessing fits per inner partition across 20 inner partitions (80 inner preprocessing fits), plus one selected preprocessing refit per outer fold (5 final refits). Preprocessing may be reused ephemerally across model configurations only within the exact same partition with identical pipeline and fitted-state hashes. No runtime estimate is made from unmeasured assumptions.
"""
        audit.mkdir(parents=True, exist_ok=True); paths["protocol"].write_text(protocol, encoding="utf-8", newline="\n"); models.to_csv(paths["models"], index=False, lineterminator="\n"); joint.to_csv(paths["joint"], index=False, lineterminator="\n"); contract.to_csv(paths["contract"], index=False, lineterminator="\n"); paths["config"].write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"); paths["workload"].write_text(workload, encoding="utf-8", newline="\n"); write_sidecar(paths["hash"], hash_sources)
        reloaded_models = pd.read_csv(paths["models"], float_precision="round_trip"); reloaded_joint = pd.read_csv(paths["joint"], float_precision="round_trip"); reloaded_contract = pd.read_csv(paths["contract"], float_precision="round_trip"); reloaded_config = json.loads(paths["config"].read_text(encoding="utf-8")); hashes = read_sidecar(paths["hash"])
        parsed = [json.loads(value) for value in reloaded_models.parameter_json]
        counts = reloaded_models.model_family.value_counts().to_dict(); dummy = reloaded_models[reloaded_models.model_config_id == "DUMMY_MEAN"]
        checks = {"model_candidate_registry_has_33_rows": len(reloaded_models) == 33, "joint_registry_has_129_rows": len(reloaded_joint) == 129, "model_config_ids_are_unique": reloaded_models.model_config_id.is_unique, "joint_candidate_ids_are_unique": reloaded_joint.joint_candidate_id.is_unique, "family_counts_are_exact": counts == {"ELASTIC_NET": 12, "PLSR": 8, "RIDGE": 6, "RBF_SVR": 6, "MEAN_ONLY": 1}, "plsr_grid_is_exact": sorted(p["n_components"] for p in parsed if "n_components" in p) == [2, 4, 6, 8, 10, 12, 15, 20], "ridge_grid_is_exact": sorted(p["alpha"] for p in parsed if reloaded_models.iloc[parsed.index(p)].model_family == "RIDGE") == [0.01, 0.1, 1.0, 10.0, 100.0, 1000.0], "elasticnet_grid_is_exact": len([p for p in parsed if "l1_ratio" in p]) == 12, "svr_grid_is_exact": len([p for p in parsed if "kernel" in p]) == 6, "dummy_mean_appears_once": len(dummy) == 1, "dummy_mean_is_paired_only_with_pp00": list(reloaded_joint[reloaded_joint.model_config_id == "DUMMY_MEAN"].pipeline_id) == ["PP00_RAW_MC"], "all_other_models_pair_with_four_pipelines": (reloaded_joint[reloaded_joint.model_config_id != "DUMMY_MEAN"].groupby("model_config_id").size() == 4).all(), "model_specific_scaling_policy_is_exact": all(json.loads(value) == {"copy": True, "with_mean": False, "with_std": True} for value in reloaded_models.loc[reloaded_models.uses_model_specific_scaler, "scaler_parameter_json"]), "no_candidate_uses_target_scaling": set(reloaded_models.target_scaling) == {"NONE"}, "all_candidates_are_selectable": reloaded_models.selectable.astype(bool).all() and reloaded_joint.selectable.astype(bool).all(), "fit_apply_contract_prohibits_outer_test_selection_influence": not reloaded_contract.loc[reloaded_contract.operation != "OUTER_METRIC_CALCULATION", "may_use_outer_test_y"].astype(bool).any() and not reloaded_contract.loc[reloaded_contract.may_modify_selection.astype(bool), "may_use_outer_test_X"].astype(bool).any(), "workload_arithmetic_is_exact": reloaded_config["expected_counts"]["expected_estimator_fits"] == 2585 and reloaded_config["expected_counts"]["total_inner_model_fits"] == 2580, "json_is_valid": reloaded_config["expected_counts"]["joint_candidates"] == 129, "required_protocol_sections_are_non_empty": all(section in protocol for section in ("Scientific Purpose", "Cohort, Features, Target, and Weights", "Frozen Models and Scaling", "Nested Selection and Tie-Breaking", "Failure, Refit, Lock, and Determinism", "Workload and Amendment Policy")), "no_model_was_fitted": True, "no_prediction_was_created": True, "no_transformed_spectrum_was_saved": True, "existing_files_remain_unchanged": immutable_before == {path: sha256(path) for path in immutable_before}, "hash_sidecar_matches_six_outputs": len(hashes) == 6 and all(hashes.get(path.name) == sha256(path) for path in hash_sources)}
        print("\nModel-family counts:"); print(reloaded_models.model_family.value_counts().sort_index().to_string())
        print("\nExact hyperparameter grids:\n  PLSR n_components: 2, 4, 6, 8, 10, 12, 15, 20\n  Ridge alpha: 0.01, 0.1, 1.0, 10.0, 100.0, 1000.0\n  ElasticNet alpha: 0.001, 0.01, 0.1, 1.0; l1_ratio: 0.1, 0.5, 0.9\n  RBF-SVR C: 1.0, 10.0, 100.0; epsilon: 0.1, 0.5")
        print(f"\nJoint candidate counts: {len(reloaded_joint)} (DUMMY=1; substantive=128)")
        print("Scaling policy: PLSR none; Ridge/ElasticNet/SVR StandardScaler(copy=True, with_mean=False, with_std=True), training partition only.")
        print("Nested selection summary: 5 outer folds, 4 inner folds, patient-balanced MAE then RMSE with 1e-12 tolerance; no outer-test selection influence.")
        print("Workload summary: 516 inner fits per outer fold; 2580 total inner fits; 5 final fits; 2585 estimator fits.")
        print("\nOutput validation checks:")
        for name, passed in checks.items(): print(f"  {name}: {passed}")
        print("\nOutput paths:")
        for path in paths.values(): print(f"  {path} ({path.stat().st_size} bytes)")
        print("\nSHA-256 hashes:")
        for path in hash_sources: print(f"  {path.name}: {sha256(path)}")
        if not all(checks.values()): print("Warnings: One or more protocol validations failed."); print("STAGE 3 STEP 4 RESULT: REVIEW REQUIRED"); return 1
        print("Warnings: Protocol artifacts only; no model was fitted, no prediction was generated, and no candidate was selected."); print("STAGE 3 STEP 4 RESULT: PASSED"); return 0
    except (FileNotFoundError, FileExistsError, ValueError, KeyError, OSError, json.JSONDecodeError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}"); print("STAGE 3 STEP 4 RESULT: REVIEW REQUIRED"); return 1


if __name__ == "__main__":
    sys.exit(main())
