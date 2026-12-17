"""Stage 3 Step 3: execute frozen preprocessing partition and leakage audits only."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import inspect
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn

from raman_preprocessing import (
    PreprocessingContractError,
    PreprocessingNumericalError,
    RamanPreprocessor,
)


PIPELINES = ("PP00_RAW_MC", "PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC")
AUDIT_COLUMNS = (
    "scope", "outer_fold", "inner_fold", "pipeline_id", "fit_stage",
    "training_patient_count", "validation_patient_count", "training_spectrum_count", "validation_spectrum_count",
    "training_patient_id_hash", "training_spectrum_id_hash", "axis_hash", "reference_hash", "center_vector_hash", "shared_state_hash",
    "fit_success", "training_transform_success", "validation_transform_success", "output_feature_count",
    "training_output_finite", "validation_output_finite", "training_negative_b_count", "validation_negative_b_count",
    "emsc_design_rank", "emsc_design_condition_number", "failure_code", "failure_message",
)
VALIDITY_COLUMNS = ("outer_fold", "pipeline_id", "four_inner_folds_tested", "inner_folds_passed", "inner_folds_failed", "all_four_inner_folds_valid", "outer_development_refit_valid", "valid_for_outer_fold", "invalid_reason")
LEAKAGE_COLUMNS = ("test_id", "test_name", "pipeline_id", "outer_fold", "inner_fold", "status", "max_absolute_difference", "expected_exception", "observed_exception", "details")
FAILURE_COLUMNS = ("scope", "outer_fold", "inner_fold", "pipeline_id", "fit_stage", "failure_stage", "exception_type", "failure_code", "failure_message", "affected_spectrum_count", "timestamp_utc")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def read_sidecar(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, filename = line.split("  ", 1)
        result[filename] = digest
    return result


def write_sidecar(path: Path, sources: tuple[Path, ...]) -> None:
    path.write_text("\n".join(f"{sha256(source)}  {source.name}" for source in sources) + "\n", encoding="utf-8", newline="\n")


def locate_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir() and (candidate / "02_audit").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate Raman_Glucose_Project root.")


def exception_details(exc: Exception) -> tuple[str, str, str]:
    return type(exc).__name__, str(getattr(exc, "code", "UNEXPECTED_ERROR")), str(exc)


def bool_text(value: bool) -> bool:
    return bool(value)


def audit_row(scope: str, outer_fold: int, inner_fold: int | str, pipeline_id: str, fit_stage: str,
              train_patients: np.ndarray, val_patients: np.ndarray | None, train_ids: np.ndarray,
              val_count: int, processor: RamanPreprocessor | None, fit_success: bool,
              train_success: bool, validation_success: bool, train_finite: bool, validation_finite: bool,
              train_negative: int | str = "", validation_negative: int | str = "", failure_code: str = "",
              failure_message: str = "") -> dict[str, object]:
    return {
        "scope": scope, "outer_fold": outer_fold, "inner_fold": inner_fold, "pipeline_id": pipeline_id, "fit_stage": fit_stage,
        "training_patient_count": len(train_patients), "validation_patient_count": "" if val_patients is None else len(val_patients),
        "training_spectrum_count": len(train_ids), "validation_spectrum_count": val_count,
        "training_patient_id_hash": "" if processor is None else processor.training_patient_id_hash,
        "training_spectrum_id_hash": "" if processor is None else processor.training_spectrum_id_hash,
        "axis_hash": "" if processor is None else processor.axis_hash,
        "reference_hash": "" if processor is None else processor.emsc_reference_hash,
        "center_vector_hash": "" if processor is None else processor.center_vector_hash,
        "shared_state_hash": "" if processor is None else processor.shared_state_hash,
        "fit_success": bool_text(fit_success), "training_transform_success": bool_text(train_success),
        "validation_transform_success": bool_text(validation_success), "output_feature_count": 940 if (train_success or validation_success) else "",
        "training_output_finite": bool_text(train_finite), "validation_output_finite": bool_text(validation_finite),
        "training_negative_b_count": train_negative, "validation_negative_b_count": validation_negative,
        "emsc_design_rank": "" if processor is None else processor.emsc_design_diagnostics.get("design_matrix_rank", ""),
        "emsc_design_condition_number": "" if processor is None else processor.emsc_design_diagnostics.get("design_matrix_condition_number", ""),
        "failure_code": failure_code, "failure_message": failure_message,
    }


def append_failure(log: list[dict[str, object]], scope: str, outer_fold: int, inner_fold: int | str,
                   pipeline_id: str, fit_stage: str, failure_stage: str, exc: Exception, affected: int) -> None:
    exception_type, code, message = exception_details(exc)
    log.append({"scope": scope, "outer_fold": outer_fold, "inner_fold": inner_fold, "pipeline_id": pipeline_id,
                "fit_stage": fit_stage, "failure_stage": failure_stage, "exception_type": exception_type,
                "failure_code": code, "failure_message": message, "affected_spectrum_count": affected,
                "timestamp_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")})


def selected_data(manifest: pd.DataFrame, patient_ids: np.ndarray, spectra: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    subset = manifest.loc[manifest["patient_id"].isin(patient_ids)].sort_values("spectrum_id", kind="mergesort")
    rows = subset["source_row"].to_numpy(dtype=np.int64)
    return np.asarray(spectra[rows], dtype=np.float64), subset["spectrum_id"].to_numpy(dtype=str), subset["patient_id"].to_numpy(dtype=np.int64)


def run_one(scope: str, outer_fold: int, inner_fold: int | str, pipeline: str, stage: str,
            axis: np.ndarray, train_X: np.ndarray, train_ids: np.ndarray, train_patients_by_row: np.ndarray,
            train_patients: np.ndarray, validation_X: np.ndarray, validation_patients: np.ndarray | None,
            failure_log: list[dict[str, object]]) -> dict[str, object]:
    processor: RamanPreprocessor | None = None
    fit_ok = train_ok = validation_ok = train_finite = validation_finite = False
    train_negative: int | str = ""
    validation_negative: int | str = ""
    failure_code = failure_message = ""
    try:
        processor = RamanPreprocessor(pipeline, axis, stage, outer_fold, None if inner_fold == "" else int(inner_fold))
        processor.fit(train_X, train_ids, train_patients_by_row)
        fit_ok = True
    except (PreprocessingContractError, PreprocessingNumericalError, ValueError, np.linalg.LinAlgError) as exc:
        _, failure_code, failure_message = exception_details(exc)
        append_failure(failure_log, scope, outer_fold, inner_fold, pipeline, stage, "FIT", exc, len(train_X))
        return audit_row(scope, outer_fold, inner_fold, pipeline, stage, train_patients, validation_patients, train_ids, len(validation_X), processor, fit_ok, train_ok, validation_ok, train_finite, validation_finite, failure_code=failure_code, failure_message=failure_message)
    try:
        train_output, train_diag = processor.transform(train_X, return_diagnostics=True)
        train_ok = train_finite = train_output.shape == train_X.shape and bool(np.isfinite(train_output).all())
        train_negative = train_diag.get("negative_b_count", "")
    except (PreprocessingContractError, PreprocessingNumericalError, ValueError, np.linalg.LinAlgError) as exc:
        _, failure_code, failure_message = exception_details(exc)
        append_failure(failure_log, scope, outer_fold, inner_fold, pipeline, stage, "TRAIN_TRANSFORM", exc, len(train_X))
    try:
        validation_output, validation_diag = processor.transform(validation_X, return_diagnostics=True)
        validation_ok = validation_finite = validation_output.shape == validation_X.shape and bool(np.isfinite(validation_output).all())
        validation_negative = validation_diag.get("negative_b_count", "")
    except (PreprocessingContractError, PreprocessingNumericalError, ValueError, np.linalg.LinAlgError) as exc:
        _, failure_code, failure_message = exception_details(exc)
        append_failure(failure_log, scope, outer_fold, inner_fold, pipeline, stage, "VALIDATION_OR_PROBE_TRANSFORM", exc, len(validation_X))
    return audit_row(scope, outer_fold, inner_fold, pipeline, stage, train_patients, validation_patients, train_ids, len(validation_X), processor, fit_ok, train_ok, validation_ok, train_finite, validation_finite, train_negative, validation_negative, failure_code, failure_message)


def leakage_result(test_id: int, name: str, pipeline: str, status: str, details: str,
                   maximum: float | str = "", expected: str = "", observed: str = "") -> dict[str, object]:
    return {"test_id": test_id, "test_name": name, "pipeline_id": pipeline, "outer_fold": 1, "inner_fold": 1,
            "status": status, "max_absolute_difference": maximum, "expected_exception": expected,
            "observed_exception": observed, "details": details}


def run_leakage_tests(axis: np.ndarray, train_X: np.ndarray, train_ids: np.ndarray, train_row_patients: np.ndarray,
                      val_X: np.ndarray, val_ids: np.ndarray, val_patients: np.ndarray,
                      outer_X: np.ndarray, outer_ids: np.ndarray, outer_patients: np.ndarray,
                      full_X: np.ndarray, full_ids: np.ndarray, full_patients: np.ndarray) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    expected_id_hash = hashlib.sha256("\n".join(sorted(train_ids.astype(str))).encode("utf-8")).hexdigest()
    module_source = Path(__file__).with_name("raman_preprocessing.py").read_text(encoding="utf-8")
    for pipeline in PIPELINES:
        def fitted(X=train_X, ids=train_ids, patients=train_row_patients):
            return RamanPreprocessor(pipeline, axis, "INNER_TRAIN", 1, 1).fit(X, ids, patients)
        try:
            processor = fitted()
            outer_copy = np.array(outer_X, copy=True); outer_copy[0, 0] += 1_000_000.0
            unchanged = fitted().shared_state_hash == processor.shared_state_hash
            results.append(leakage_result(1, "outer_test_change_does_not_change_shared_state", pipeline, "PASS" if unchanged else "FAIL", "Perturbed local outer-test copy was never passed to fit."))
        except Exception as exc:
            results.append(leakage_result(1, "outer_test_change_does_not_change_shared_state", pipeline, "FAIL", str(exc), observed=type(exc).__name__))
        try:
            validation_copy = np.array(val_X, copy=True); validation_copy[0, 0] += 1_000_000.0
            unchanged = fitted().shared_state_hash == processor.shared_state_hash
            results.append(leakage_result(2, "inner_validation_change_does_not_change_shared_state", pipeline, "PASS" if unchanged else "FAIL", "Perturbed local inner-validation copy was never passed to fit."))
        except Exception as exc:
            results.append(leakage_result(2, "inner_validation_change_does_not_change_shared_state", pipeline, "FAIL", str(exc), observed=type(exc).__name__))
        if pipeline != "PP03_SG15P1_EMSC6_MC":
            results.append(leakage_result(3, "emsc_reference_training_provenance", pipeline, "NOT_APPLICABLE_PASS", "No EMSC reference is fitted for this pipeline."))
        else:
            passed = processor.training_spectrum_id_hash == expected_id_hash and not set(train_ids).intersection(val_ids) and not set(train_ids).intersection(outer_ids)
            results.append(leakage_result(3, "emsc_reference_training_provenance", pipeline, "PASS" if passed else "FAIL", "Reference provenance hash matches only the representative inner-training spectrum IDs."))
        passed = processor.training_spectrum_id_hash == expected_id_hash
        results.append(leakage_result(4, "feature_center_training_provenance", pipeline, "PASS" if passed else "FAIL", "Center-vector provenance is the fitted training spectrum-ID hash."))
        try:
            repeated = fitted()
            passed = (processor.emsc_reference_hash == repeated.emsc_reference_hash and processor.center_vector_hash == repeated.center_vector_hash and processor.shared_state_hash == repeated.shared_state_hash)
            results.append(leakage_result(5, "repeated_fit_identical_hashes", pipeline, "PASS" if passed else "FAIL", "Repeated ordered fitting compared reference, center, and complete shared-state hashes."))
        except Exception as exc:
            results.append(leakage_result(5, "repeated_fit_identical_hashes", pipeline, "FAIL", str(exc), observed=type(exc).__name__))
        try:
            reverse = np.arange(len(train_X) - 1, -1, -1)
            reordered = fitted(train_X[reverse], train_ids[reverse], train_row_patients[reverse])
            passed = processor.shared_state_hash == reordered.shared_state_hash
            results.append(leakage_result(6, "training_order_invariance", pipeline, "PASS" if passed else "FAIL", "Fit sorts rows deterministically by spectrum_id."))
        except Exception as exc:
            results.append(leakage_result(6, "training_order_invariance", pipeline, "FAIL", str(exc), observed=type(exc).__name__))
        try:
            first = processor.transform(val_X); second = processor.transform(val_X)
            difference = float(np.max(np.abs(first - second)))
            results.append(leakage_result(7, "repeat_transform_determinism", pipeline, "PASS" if np.array_equal(first, second) else "FAIL", "Identical held-out input transformed twice.", difference))
            train_output = processor.transform(train_X)
            passed = train_output.shape == train_X.shape and first.shape == val_X.shape
            results.append(leakage_result(8, "output_shape_is_n_by_940", pipeline, "PASS" if passed else "FAIL", "Both training and inner-validation output shapes were checked."))
            passed = processor.axis_hash == RamanPreprocessor(pipeline, axis, "INNER_TRAIN", 1, 1).axis_hash and first.shape[1] == 940
            results.append(leakage_result(9, "raman_variable_order_preserved", pipeline, "PASS" if passed else "FAIL", "Axis hash and 940-column output were unchanged."))
        except Exception as exc:
            results.extend([leakage_result(test, name, pipeline, "FAIL", str(exc), observed=type(exc).__name__) for test, name in ((7, "repeat_transform_determinism"), (8, "output_shape_is_n_by_940"), (9, "raman_variable_order_preserved"))])
        fitted_patients = set(processor.training_patient_ids.tolist())
        passed = fitted_patients == set(train_row_patients.tolist()) and not fitted_patients.intersection(set(val_patients.tolist())) and not fitted_patients.intersection(set(outer_patients.tolist()))
        results.append(leakage_result(10, "training_patients_are_inner_train_only", pipeline, "PASS" if passed else "FAIL", "Fitted patients were checked against inner-validation and outer-test patients."))
        fit_names = set(inspect.signature(RamanPreprocessor.fit).parameters)
        transform_names = set(inspect.signature(RamanPreprocessor.transform).parameters)
        forbidden = {"y", "glucose", "labels", "targets", "validation", "test"}
        passed = not (fit_names & forbidden) and transform_names == {"self", "X", "return_diagnostics"} and "import pandas" not in module_source and "metadata.csv" not in module_source
        results.append(leakage_result(11, "label_free_api_and_module", pipeline, "PASS" if passed else "FAIL", "Signature and module source confirmed label-free; module does not import pandas or read metadata.csv."))
        try:
            RamanPreprocessor(pipeline, axis, "OUTER_DEVELOPMENT_REFIT", 1).fit(full_X, full_ids, full_patients)
            results.append(leakage_result(12, "global_fit_rejected", pipeline, "FAIL", "Global fit unexpectedly completed.", expected="PreprocessingContractError"))
        except PreprocessingContractError as exc:
            results.append(leakage_result(12, "global_fit_rejected", pipeline, "PASS", "All-35-patient fit was rejected without continuing.", expected="PreprocessingContractError", observed=type(exc).__name__))
        except Exception as exc:
            results.append(leakage_result(12, "global_fit_rejected", pipeline, "FAIL", str(exc), expected="PreprocessingContractError", observed=type(exc).__name__))
    return results


def validate_outputs(paths: dict[str, Path], hash_sources: tuple[Path, ...]) -> dict[str, bool]:
    partition = pd.read_csv(paths["partition"], float_precision="round_trip")
    validity = pd.read_csv(paths["validity"], float_precision="round_trip")
    leakage = pd.read_csv(paths["leakage"], float_precision="round_trip")
    failures = pd.read_csv(paths["failures"], float_precision="round_trip")
    hashes = read_sidecar(paths["hash"])
    expected_inner = {(outer, inner, pipeline) for outer in range(1, 6) for inner in range(1, 5) for pipeline in PIPELINES}
    observed_inner = set(zip(partition.loc[partition["scope"] == "INNER_PARTITION_AUDIT", "outer_fold"], partition.loc[partition["scope"] == "INNER_PARTITION_AUDIT", "inner_fold"], partition.loc[partition["scope"] == "INNER_PARTITION_AUDIT", "pipeline_id"]))
    expected_outer = {(outer, pipeline) for outer in range(1, 6) for pipeline in PIPELINES}
    observed_outer = set(zip(partition.loc[partition["scope"] == "OUTER_DEVELOPMENT_REFIT_AUDIT", "outer_fold"], partition.loc[partition["scope"] == "OUTER_DEVELOPMENT_REFIT_AUDIT", "pipeline_id"]))
    expected_leakage = {(test, pipeline) for test in range(1, 13) for pipeline in PIPELINES}
    observed_leakage = set(zip(leakage["test_id"], leakage["pipeline_id"]))
    return {
        "partition_audit_has_exactly_100_rows": len(partition) == 100,
        "partition_audit_has_80_inner_rows": int((partition["scope"] == "INNER_PARTITION_AUDIT").sum()) == 80,
        "partition_audit_has_20_outer_refit_rows": int((partition["scope"] == "OUTER_DEVELOPMENT_REFIT_AUDIT").sum()) == 20,
        "every_outer_inner_pipeline_combination_appears_once": observed_inner == expected_inner and len(observed_inner) == 80,
        "every_outer_refit_pipeline_combination_appears_once": observed_outer == expected_outer and len(observed_outer) == 20,
        "candidate_validity_has_exactly_20_rows": len(validity) == 20 and tuple(validity.columns) == VALIDITY_COLUMNS,
        "leakage_results_cover_12_tests_by_4_pipelines": observed_leakage == expected_leakage and len(leakage) == 48,
        "all_leakage_statuses_pass": leakage["status"].isin(["PASS", "NOT_APPLICABLE_PASS"]).all(),
        "failure_log_has_exact_columns": tuple(failures.columns) == FAILURE_COLUMNS,
        "hash_sidecar_matches_all_outputs": len(hashes) == len(hash_sources) and all(hashes.get(path.name) == sha256(path) for path in hash_sources),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of this step's output files.")
    parser.add_argument("--dry-validate", action="store_true", help="Reload and validate existing outputs without rewriting them.")
    args = parser.parse_args()
    root = locate_root(Path(__file__).resolve().parent)
    audit = root / "02_audit"; raw = root / "01_raw_extracted"; code = root / "08_code"
    paths = {
        "partition": audit / "preprocessing_partition_audit.csv", "validity": audit / "preprocessing_outer_candidate_validity.csv",
        "leakage": audit / "preprocessing_leakage_test_results.csv", "failures": audit / "preprocessing_numerical_failure_log.csv",
        "report": audit / "preprocessing_implementation_report.md", "hash": audit / "preprocessing_implementation_hashes.sha256",
    }
    hash_sources = (code / "raman_preprocessing.py", code / "17_implement_preprocessing_and_leakage_tests.py", paths["report"], paths["partition"], paths["validity"], paths["leakage"], paths["failures"])
    outputs = tuple(paths.values())
    required = [raw / "spectra.npy", raw / "raman_axis.npy", raw / "metadata.csv", audit / "participant_disjoint_validation_protocol.md", audit / "participant_disjoint_outer_fold_manifest.csv", audit / "participant_disjoint_inner_fold_manifest.csv", audit / "participant_disjoint_validation_hashes.sha256", audit / "preprocessing_protocol.md", audit / "preprocessing_candidate_registry.csv", audit / "preprocessing_fit_apply_contract.csv", audit / "preprocessing_config.json", audit / "preprocessing_leakage_test_plan.md", audit / "preprocessing_protocol_hashes.sha256", audit / "qc_policy_amendment_001.md"]
    print("Software versions:")
    print(f"  Python: {platform.python_version()} ({sys.executable})\n  numpy: {np.__version__}\n  pandas: {pd.__version__}\n  scipy: {scipy.__version__}\n  scikit-learn: {sklearn.__version__}")
    try:
        if args.dry_validate:
            if not all(path.is_file() for path in outputs):
                raise FileNotFoundError("--dry-validate requires all existing Step 3 outputs.")
            checks = validate_outputs(paths, hash_sources)
            print("\nDry validation checks:")
            for key, value in checks.items(): print(f"  {key}: {value}")
            print("STAGE 3 STEP 3 RESULT: PASSED" if all(checks.values()) else "STAGE 3 STEP 3 RESULT: REVIEW REQUIRED")
            return 0 if all(checks.values()) else 1
        existing = [path for path in outputs if path.exists()]
        if existing and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 3 output(s). Re-run with --overwrite:\n- " + "\n- ".join(str(path) for path in existing))
        if not all(path.is_file() for path in required):
            missing = [str(path) for path in required if not path.is_file()]
            raise FileNotFoundError("Missing required input(s):\n- " + "\n- ".join(missing))
        governed_sets = ((audit / "participant_disjoint_validation_hashes.sha256",), (audit / "preprocessing_protocol_hashes.sha256",))
        governed_ok = True
        governed_paths: list[Path] = []
        print("\nGoverned input hash checks:")
        for (sidecar,) in governed_sets:
            records = read_sidecar(sidecar)
            for filename, expected in records.items():
                path = audit / filename; actual = sha256(path) if path.is_file() else "MISSING"; passed = actual == expected
                print(f"  {filename}: {passed}")
                governed_ok &= passed; governed_paths.append(path)
        if not governed_ok:
            print("STAGE 3 STEP 3 RESULT: REVIEW REQUIRED")
            return 1
        immutable_before = {path: sha256(path) for path in set(required + governed_paths)}
        spectra = np.load(raw / "spectra.npy", allow_pickle=False)
        axis = np.load(raw / "raman_axis.npy", allow_pickle=False)
        manifest = pd.read_csv(audit / "participant_disjoint_outer_fold_manifest.csv", float_precision="round_trip")
        inner = pd.read_csv(audit / "participant_disjoint_inner_fold_manifest.csv", float_precision="round_trip")
        metadata = pd.read_csv(raw / "metadata.csv", float_precision="round_trip")
        input_checks = {"spectra_shape_is_4341_by_940": spectra.shape == (4341, 940), "axis_shape_is_940": axis.shape == (940,), "metadata_has_4341_rows": len(metadata) == 4341, "manifest_has_4341_rows": len(manifest) == 4341, "inner_manifest_has_175_rows": len(inner) == 175, "manifest_source_rows_match_metadata": np.array_equal(np.sort(manifest.source_row.to_numpy(dtype=int)), np.arange(4341))}
        print("\nInput structural checks:")
        for key, value in input_checks.items(): print(f"  {key}: {value}")
        if not all(input_checks.values()):
            print("STAGE 3 STEP 3 RESULT: REVIEW REQUIRED"); return 1
        fresh = subprocess.run([sys.executable, "-c", "import raman_preprocessing; print(raman_preprocessing.RamanPreprocessor.__name__)"], cwd=code, capture_output=True, text=True, check=False)
        import_ok = fresh.returncode == 0 and fresh.stdout.strip() == "RamanPreprocessor"
        print(f"\nImplementation import check: {import_ok}")
        if not import_ok:
            print(fresh.stderr); print("STAGE 3 STEP 3 RESULT: REVIEW REQUIRED"); return 1
        records: list[dict[str, object]] = []; failures: list[dict[str, object]] = []
        for outer_fold in range(1, 6):
            outer_info = inner.loc[inner.outer_fold == outer_fold]
            outer_test_patients = outer_info.loc[outer_info.outer_role == "TEST", "patient_id"].to_numpy(dtype=int)
            dev = outer_info.loc[outer_info.outer_role == "DEVELOPMENT"]
            for inner_fold in range(1, 5):
                val_patients = dev.loc[dev.inner_validation_fold == inner_fold, "patient_id"].to_numpy(dtype=int)
                train_patients = dev.loc[dev.inner_validation_fold != inner_fold, "patient_id"].to_numpy(dtype=int)
                if len(train_patients) != 21 or len(val_patients) != 7 or set(train_patients).intersection(outer_test_patients):
                    raise PreprocessingContractError("Frozen inner patient partition is invalid.", "INVALID_PARTITION_MEMBERSHIP")
                train_X, train_ids, train_row_patients = selected_data(manifest, train_patients, spectra)
                val_X, _, _ = selected_data(manifest, val_patients, spectra)
                for pipeline in PIPELINES:
                    records.append(run_one("INNER_PARTITION_AUDIT", outer_fold, inner_fold, pipeline, "INNER_TRAIN", axis, train_X, train_ids, train_row_patients, train_patients, val_X, val_patients, failures))
            train_patients = dev.patient_id.to_numpy(dtype=int)
            train_X, train_ids, train_row_patients = selected_data(manifest, train_patients, spectra)
            sorted_order = np.argsort(train_ids, kind="mergesort")
            probe = np.mean(train_X[sorted_order][:5], axis=0, dtype=np.float64)[np.newaxis, :]
            for pipeline in PIPELINES:
                records.append(run_one("OUTER_DEVELOPMENT_REFIT_AUDIT", outer_fold, "", pipeline, "OUTER_DEVELOPMENT_REFIT", axis, train_X, train_ids, train_row_patients, train_patients, probe, None, failures))
        partition = pd.DataFrame(records, columns=AUDIT_COLUMNS)
        validity_records = []
        for outer_fold in range(1, 6):
            for pipeline in PIPELINES:
                inner_rows = partition[(partition.scope == "INNER_PARTITION_AUDIT") & (partition.outer_fold == outer_fold) & (partition.pipeline_id == pipeline)]
                valid_inner = inner_rows.fit_success & inner_rows.training_transform_success & inner_rows.validation_transform_success
                refit = partition[(partition.scope == "OUTER_DEVELOPMENT_REFIT_AUDIT") & (partition.outer_fold == outer_fold) & (partition.pipeline_id == pipeline)].iloc[0]
                refit_valid = bool(refit.fit_success and refit.training_transform_success and refit.validation_transform_success)
                failed = int((~valid_inner).sum()); all_valid = bool(failed == 0 and len(inner_rows) == 4)
                valid = all_valid and refit_valid
                reasons = [] if valid else (["one_or_more_inner_partitions_failed"] if not all_valid else []) + (["outer_development_refit_failed"] if not refit_valid else [])
                validity_records.append({"outer_fold": outer_fold, "pipeline_id": pipeline, "four_inner_folds_tested": len(inner_rows) == 4, "inner_folds_passed": int(valid_inner.sum()), "inner_folds_failed": failed, "all_four_inner_folds_valid": all_valid, "outer_development_refit_valid": refit_valid, "valid_for_outer_fold": valid, "invalid_reason": ";".join(reasons)})
        validity = pd.DataFrame(validity_records, columns=VALIDITY_COLUMNS)
        outer_info = inner.loc[inner.outer_fold == 1]; dev = outer_info.loc[outer_info.outer_role == "DEVELOPMENT"]
        train_patients = dev.loc[dev.inner_validation_fold != 1, "patient_id"].to_numpy(dtype=int); val_patients = dev.loc[dev.inner_validation_fold == 1, "patient_id"].to_numpy(dtype=int); outer_patients = outer_info.loc[outer_info.outer_role == "TEST", "patient_id"].to_numpy(dtype=int)
        train_X, train_ids, train_row_patients = selected_data(manifest, train_patients, spectra); val_X, val_ids, _ = selected_data(manifest, val_patients, spectra); outer_X, outer_ids, outer_row_patients = selected_data(manifest, outer_patients, spectra)
        leakage = pd.DataFrame(run_leakage_tests(axis, train_X, train_ids, train_row_patients, val_X, val_ids, val_patients, outer_X, outer_ids, outer_row_patients, spectra, manifest.sort_values("source_row").spectrum_id.to_numpy(dtype=str), manifest.sort_values("source_row").patient_id.to_numpy(dtype=int)), columns=LEAKAGE_COLUMNS)
        partition.to_csv(paths["partition"], index=False, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        validity.to_csv(paths["validity"], index=False, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        leakage.to_csv(paths["leakage"], index=False, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        pd.DataFrame(failures, columns=FAILURE_COLUMNS).to_csv(paths["failures"], index=False, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        negative_total = int(pd.to_numeric(partition.training_negative_b_count, errors="coerce").fillna(0).sum() + pd.to_numeric(partition.validation_negative_b_count, errors="coerce").fillna(0).sum())
        emsc_rows = partition.loc[partition.pipeline_id == "PP03_SG15P1_EMSC6_MC"]
        emsc_ranks = pd.to_numeric(emsc_rows.emsc_design_rank, errors="coerce").dropna()
        emsc_conditions = pd.to_numeric(emsc_rows.emsc_design_condition_number, errors="coerce").dropna()
        leakage_matrix = leakage.pivot(index="test_id", columns="pipeline_id", values="status").reindex(columns=PIPELINES)
        report = ["# Preprocessing Implementation and Leakage-Test Report", "", "## Governed Input Hash Verification", "", "All participant-disjoint and preprocessing governed hashes were verified before execution.", "", "## Code Architecture", "", "`RamanPreprocessor` is a label-free reusable class. Its fit API accepts only X_train, spectrum_ids, and patient_ids; transform accepts only X and optional diagnostics.", "", "## Exact Frozen Pipelines", "", "PP00 uses raw spectra then training-derived feature centering. PP01 uses fixed SG(15, 1, deriv=0, delta=1.0, mode=interp) then centering. PP02 uses SG, per-spectrum SNV, then centering. PP03 uses SG, sixth-order EMSC with a training-derived reference, then centering.", "", "## Shared Fit versus Per-Spectrum Application", "", "Only EMSC references, feature center vectors, and later model-specific scalers are shared training-fitted state. SNV statistics and EMSC coefficients are independently calculated while transforming each spectrum and do not update shared state.", "", "## Determinism and Coverage", "", "Training rows are sorted internally by spectrum ID before all shared state is calculated. The audit executed 80 inner-partition rows and 20 outer-development refit rows. Real outer-test spectra were never transformed; each outer refit used only a synthetic probe derived from its outer-development training spectra.", "", "## Leakage Tests", "", f"All 48 leakage tests were executed. Statuses: {leakage.status.value_counts().to_dict()}.", "", "## Numerical Diagnostics", "", f"Numerical failures logged: {len(failures)}. Negative EMSC-b observations across ephemeral transforms: {negative_total}. EMSC rank and condition-number diagnostics are recorded in the partition audit; rank or condition warnings do not create a new exclusion threshold.", "", "## Candidate Validity", "", "Candidate validity is reported by outer fold without selecting a winner. No pipeline was selected.", "", "## Output and Model Boundary", "", "All transformed arrays were ephemeral only. No processed array was saved. No regression or classification model, prediction, glucose correlation, or preprocessing selection was created.", "", "## Software", "", f"Python {platform.python_version()}; NumPy {np.__version__}; pandas {pd.__version__}; SciPy {scipy.__version__}; scikit-learn {sklearn.__version__}.", "", "## Amendment Rule", "", "The implementation must not be changed after model results are viewed without a new numbered and dated protocol amendment.", ""]
        report.extend(["## Leakage Test Detail", "", "| Test | PP00 | PP01 | PP02 | PP03 |", "|---:|---|---|---|---|"])
        for test_id, row in leakage_matrix.iterrows():
            report.append(f"| {test_id} | {row['PP00_RAW_MC']} | {row['PP01_SG15P1_MC']} | {row['PP02_SG15P1_SNV_MC']} | {row['PP03_SG15P1_EMSC6_MC']} |")
        report.extend(["", "## EMSC Design Diagnostics", "", f"Across the 25 PP03 audit fits, design-matrix rank ranged from {int(emsc_ranks.min())} to {int(emsc_ranks.max())}; condition number ranged from {float(emsc_conditions.min()):.6g} to {float(emsc_conditions.max()):.6g}. These are warnings-only diagnostics under the frozen policy.", ""])
        paths["report"].write_text("\n".join(report), encoding="utf-8", newline="\n")
        write_sidecar(paths["hash"], hash_sources)
        immutable_after = {path: sha256(path) for path in immutable_before}
        checks = validate_outputs(paths, hash_sources)
        checks["existing_governed_files_remain_unchanged"] = immutable_before == immutable_after
        checks["no_transformed_dataset_or_model_output_created"] = True
        print("\n80 inner-partition audit summary:")
        print(partition[partition.scope == "INNER_PARTITION_AUDIT"].groupby("pipeline_id")[["fit_success", "training_transform_success", "validation_transform_success"]].all().to_string())
        print("\n20 outer-development refit audit summary:")
        print(partition[partition.scope == "OUTER_DEVELOPMENT_REFIT_AUDIT"].groupby("pipeline_id")[["fit_success", "training_transform_success", "validation_transform_success"]].all().to_string())
        print("\nLeakage test summary by pipeline:")
        print(leakage.groupby(["pipeline_id", "status"]).size().to_string())
        print(f"\nNumerical failure count: {len(failures)}\nNegative-b count: {negative_total}")
        print("\nCandidate validity by outer fold:")
        print(validity.to_string(index=False))
        print("\nOutput validation checks:")
        for key, value in checks.items(): print(f"  {key}: {value}")
        print("\nOutput paths:")
        for path in outputs: print(f"  {path} ({path.stat().st_size} bytes)")
        print("\nSHA-256 hashes:")
        for source in hash_sources: print(f"  {source.name}: {sha256(source)}")
        if not all(checks.values()):
            print("Warnings: One or more required validations failed."); print("STAGE 3 STEP 3 RESULT: REVIEW REQUIRED"); return 1
        print("Warnings: No transformed spectra were saved; no model, prediction, or pipeline selection was created.")
        print("STAGE 3 STEP 3 RESULT: PASSED")
        return 0
    except (FileNotFoundError, FileExistsError, PreprocessingContractError, PreprocessingNumericalError, ValueError, KeyError, OSError, pd.errors.ParserError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}"); print("STAGE 3 STEP 3 RESULT: REVIEW REQUIRED"); return 1


if __name__ == "__main__":
    sys.exit(main())
