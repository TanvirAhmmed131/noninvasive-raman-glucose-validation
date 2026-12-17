"""Stage 3 Step 6 Phase-A nested-CV engine; Step 6A runs --plan-only only."""
from __future__ import annotations

import os
for _thread_variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_thread_variable] = "1"

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn
from threadpoolctl import threadpool_info, threadpool_limits


PROTOCOL_VERSION = "1.0"
PROTOCOL_DATE = "2026-08-05"
PIPELINES = ("PP00_RAW_MC", "PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC")
THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")
RUNTIME_RELATIVE = Path("05_modeling") / "participant_disjoint_nested_cv_phase_a"
CHECKPOINT_KEY = ("outer_fold", "inner_fold", "joint_candidate_id")
PREPROCESSING_FIT_CALL_COUNT = 0
ESTIMATOR_FIT_CALL_COUNT = 0
PREDICT_CALL_COUNT = 0

INNER_FIT_LEDGER_COLUMNS = ("outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","training_patient_count","validation_patient_count","training_spectrum_count","validation_spectrum_count","training_spectrum_id_hash","validation_spectrum_id_hash","preprocessing_state_hash","model_state_hash","fit_success","predict_success","prediction_count","prediction_hash","warning_count","convergence_warning_count","zero_variance_feature_count","svr_fit_status","failure_code","failure_message","started_at_utc","completed_at_utc","elapsed_seconds")
INNER_PATIENT_METRIC_COLUMNS = ("outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","patient_id","spectrum_count","mae_mmol_L","mse_mmol2_L2","bias_mmol_L","prediction_hash","reference_hash")
CANDIDATE_SUMMARY_COLUMNS = ("outer_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","four_inner_folds_completed","successful_inner_folds","failed_inner_folds","development_patients_with_metrics","development_spectra_predicted","candidate_valid","patient_balanced_mae_mmol_L","patient_balanced_rmse_mmol_L","mean_patient_bias_mmol_L","preprocessing_complexity_rank","model_family_complexity_rank","within_family_rank","combined_prediction_hash","invalid_reason")
FAILURE_LOG_COLUMNS = ("outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","failure_scope","failure_stage","exception_type","failure_code","failure_message","warning_category","warning_message","affected_spectrum_count","timestamp_utc")
OUTER_PREDICTION_COLUMNS = ("spectrum_id","source_row","patient_id","outer_fold","selected_joint_candidate_id","selected_pipeline_id","selected_model_config_id","prediction_glucose_mmol_L","prediction_order","preprocessing_state_hash","model_state_hash")
OUTER_SELECTED_COLUMNS = ("outer_fold","selection_rank","joint_candidate_id","pipeline_id","model_config_id","model_family","selected_after_development_refit","fallback_reason")
OUTER_REFIT_COLUMNS = ("outer_fold","attempt_rank","joint_candidate_id","pipeline_id","model_config_id","development_refit_success","outer_prediction_success","preprocessing_state_hash","model_state_hash","failure_code","failure_message")
PREFLIGHT_COLUMNS = ("check_category","check_name","expected_value","observed_value","status","details")

RUNTIME_TOP_FILES = ("run_manifest.json","environment.json","inner_fit_ledger.csv","inner_patient_metrics.csv","inner_candidate_summary.csv","inner_failure_log.csv","outer_selected_configurations.csv","outer_refit_audit.csv","outer_test_predictions_locked.csv","outer_prediction_lock_manifest.json","phase_a_execution_report.md","phase_a_hashes.sha256")
CHECKPOINT_FILES = tuple(f"inner_fold_{fold:02d}_{suffix}.csv" for fold in range(1,5) for suffix in ("fit_ledger","patient_metrics")) + ("outer_candidate_summary.csv","outer_selection.json","outer_refit_audit.json","outer_predictions_unreferenced.csv","outer_prediction_lock.sha256","checkpoint_state.json")
GOVERNED_SIDECARS = ("participant_disjoint_validation_hashes.sha256","preprocessing_protocol_hashes.sha256","preprocessing_implementation_hashes.sha256","model_protocol_hashes.sha256","model_implementation_hashes.sha256")


class PhaseAContractError(RuntimeError):
    def __init__(self, message: str, code: str = "PHASE_A_CONTRACT_ERROR"):
        super().__init__(message); self.code = code


def locate_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir() and (candidate / "02_audit").is_dir(): return candidate
    raise FileNotFoundError("Could not locate project root.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024): digest.update(block)
    return digest.hexdigest()


def hash_array(value: np.ndarray) -> str:
    value = np.ascontiguousarray(np.asarray(value)); digest = hashlib.sha256(); digest.update(value.dtype.str.encode()); digest.update(json.dumps(list(value.shape)).encode()); digest.update(value.tobytes(order="C")); return digest.hexdigest()


def hash_strings(values: Any) -> str:
    return hashlib.sha256("\n".join(map(str, values)).encode()).hexdigest()


def read_sidecar(path: Path) -> dict[str, str]:
    return {name: digest for digest, name in (line.split("  ", 1) for line in path.read_text(encoding="utf-8").splitlines())}


def write_sidecar(path: Path, sources: tuple[Path, ...]) -> None:
    path.write_text("\n".join(f"{sha256(source)}  {source.name}" for source in sources) + "\n", encoding="utf-8", newline="\n")


def write_relative_sidecar(path: Path, sources: tuple[Path, ...], root: Path) -> None:
    content = "\n".join(
        f"{sha256(source)}  {source.relative_to(root).as_posix()}" for source in sources
    ) + "\n"
    atomic_text(path, content)


def verify_relative_sidecar(path: Path, root: Path) -> bool:
    for line in path.read_text(encoding="utf-8").splitlines():
        expected, relative = line.split("  ", 1)
        source = root / Path(relative)
        if not source.is_file() or sha256(source) != expected:
            return False
    return True


def atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name): os.unlink(temporary_name)


def atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    atomic_text(path, frame.to_csv(index=False, lineterminator="\n"))


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def governed_hashes(root: Path) -> tuple[bool, dict[str, str], list[tuple[str, bool]]]:
    audit, code = root / "02_audit", root / "08_code"; source_hashes = {}; checks = []
    code_names = {"raman_preprocessing.py","17_implement_preprocessing_and_leakage_tests.py","raman_models.py","19_implement_models_and_leakage_tests.py"}
    for sidecar_name in GOVERNED_SIDECARS:
        sidecar = audit / sidecar_name
        for name, expected in read_sidecar(sidecar).items():
            path = (code / name) if name in code_names else (audit / name); actual = sha256(path) if path.is_file() else "MISSING"; passed = actual == expected
            source_hashes[str(path.relative_to(root).as_posix())] = actual; checks.append((f"{sidecar_name}:{name}", passed))
        source_hashes[str(sidecar.relative_to(root).as_posix())] = sha256(sidecar)
    for relative in (
        "01_raw_extracted/spectra.npy",
        "01_raw_extracted/raman_axis.npy",
        "01_raw_extracted/metadata.csv",
    ):
        path = root / relative
        source_hashes[relative] = sha256(path) if path.is_file() else "MISSING"
        checks.append((f"required_input:{relative}", path.is_file()))
    return all(passed for _, passed in checks), source_hashes, checks


def manifest_inputs(root: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    audit = root / "02_audit"
    outer = pd.read_csv(audit / "participant_disjoint_outer_fold_manifest.csv", usecols=["spectrum_id","source_row","patient_id","analysis_day","timestamp_raw","outer_test_fold"], float_precision="round_trip")
    inner = pd.read_csv(audit / "participant_disjoint_inner_fold_manifest.csv", float_precision="round_trip")
    models = pd.read_csv(audit / "model_candidate_registry.csv", float_precision="round_trip")
    joint = pd.read_csv(audit / "joint_preprocessing_model_registry.csv", float_precision="round_trip")
    return outer, inner, models, joint


def load_allowed_targets(metadata_path: Path, allowed_patient_ids: set[int]) -> tuple[dict[str, float], dict[str, Any]]:
    targets: dict[str, float] = {}; loaded_patients: set[int] = set()
    with metadata_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            patient_id = int(float(row["patient_id"]))
            if patient_id not in allowed_patient_ids: continue
            targets[row["spectrum_id"]] = float(row["glucose_mmol_L"]); loaded_patients.add(patient_id)
    provenance = {"allowed_target_patient_ids": sorted(allowed_patient_ids), "loaded_target_patient_ids": sorted(loaded_patients), "loaded_target_spectrum_count": len(targets)}
    if loaded_patients != allowed_patient_ids: raise PhaseAContractError("Target loader patient provenance mismatch.", "TARGET_PROVENANCE_MISMATCH")
    return targets, provenance


def fold_plan(inner: pd.DataFrame) -> list[dict[str, Any]]:
    plans = []
    for outer_fold in range(1, 6):
        block = inner[inner.outer_fold == outer_fold]; development = block[block.outer_role == "DEVELOPMENT"]
        outer_test = sorted(block.loc[block.outer_role == "TEST", "patient_id"].astype(int).tolist())
        inner_plans = []
        for inner_fold in range(1, 5):
            validation = sorted(development.loc[development.inner_validation_fold == inner_fold, "patient_id"].astype(int).tolist())
            training = sorted(development.loc[development.inner_validation_fold != inner_fold, "patient_id"].astype(int).tolist())
            inner_plans.append({"inner_fold":inner_fold,"training_patient_ids":training,"validation_patient_ids":validation})
        plans.append({"outer_fold":outer_fold,"development_patient_ids":sorted(development.patient_id.astype(int).tolist()),"outer_test_patient_ids":outer_test,"inner_folds":inner_plans})
    return plans


def runtime_structure() -> dict[str, Any]:
    return {"root":RUNTIME_RELATIVE.as_posix(),"top_level_files":list(RUNTIME_TOP_FILES),"checkpoint_directories":{f"outer_fold_{fold:02d}":list(CHECKPOINT_FILES) for fold in range(1,6)}}


def output_schemas() -> dict[str, list[str]]:
    return {"inner_fit_ledger":list(INNER_FIT_LEDGER_COLUMNS),"inner_patient_metrics":list(INNER_PATIENT_METRIC_COLUMNS),"inner_candidate_summary":list(CANDIDATE_SUMMARY_COLUMNS),"inner_failure_log":list(FAILURE_LOG_COLUMNS),"outer_test_predictions":list(OUTER_PREDICTION_COLUMNS),"outer_selected_configurations":list(OUTER_SELECTED_COLUMNS),"outer_refit_audit":list(OUTER_REFIT_COLUMNS)}


def add_check(rows: list[dict[str,str]], category: str, name: str, expected: Any, observed: Any, passed: bool, details: str="") -> None:
    rows.append({"check_category":category,"check_name":name,"expected_value":json.dumps(expected, sort_keys=True) if not isinstance(expected,str) else expected,"observed_value":json.dumps(observed, sort_keys=True) if not isinstance(observed,str) else observed,"status":"PASS" if passed else "FAIL","details":details})


def check_initialize_refusal(path: Path) -> bool:
    if path.exists() and any(path.iterdir()): raise PhaseAContractError("Initialization refused because result directory is non-empty.", "INITIALIZE_NONEMPTY")
    return True


def validate_resume_identity(expected: dict[str,str], observed: dict[str,str]) -> bool:
    if expected != observed: raise PhaseAContractError("Resume identity hash mismatch.", "RESUME_HASH_MISMATCH")
    return True


def as_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)) and value in {0, 1}:
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1"}:
        return True
    if text in {"false", "0"}:
        return False
    raise PhaseAContractError(f"Invalid Boolean checkpoint value: {value!r}", "MALFORMED_CHECKPOINT")


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, float) and np.isnan(value)) or str(value).strip() == ""


def registry_identity(joint_registry: Any) -> tuple[set[str], dict[str, dict[str, str]]]:
    if isinstance(joint_registry, pd.DataFrame):
        required = {"joint_candidate_id", "pipeline_id", "model_config_id", "model_family"}
        if not required.issubset(joint_registry.columns) or not joint_registry.joint_candidate_id.is_unique:
            raise PhaseAContractError("Joint registry identity is malformed.", "CHECKPOINT_REGISTRY_MISMATCH")
        mapping = {
            str(row["joint_candidate_id"]): {
                "pipeline_id": str(row["pipeline_id"]),
                "model_config_id": str(row["model_config_id"]),
                "model_family": str(row["model_family"]),
            }
            for row in joint_registry.to_dict("records")
        }
        return set(mapping), mapping
    return set(map(str, joint_registry)), {}


def validate_ledger(frame: pd.DataFrame, joint_registry: Any) -> None:
    joint_ids, registry = registry_identity(joint_registry)
    if tuple(frame.columns) != INNER_FIT_LEDGER_COLUMNS: raise PhaseAContractError("Checkpoint ledger schema mismatch.", "CHECKPOINT_SCHEMA_MISMATCH")
    if frame[list(CHECKPOINT_KEY)].duplicated().any(): raise PhaseAContractError("Duplicate completed checkpoint key.", "DUPLICATE_CHECKPOINT_KEY")
    if not set(frame.joint_candidate_id).issubset(joint_ids): raise PhaseAContractError("Checkpoint registry mismatch.", "CHECKPOINT_REGISTRY_MISMATCH")
    required = (
        "outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","model_family",
        "training_patient_count","validation_patient_count","training_spectrum_count","validation_spectrum_count",
        "training_spectrum_id_hash","validation_spectrum_id_hash","fit_success","predict_success",
        "prediction_count","warning_count","convergence_warning_count","started_at_utc","completed_at_utc","elapsed_seconds",
    )
    if len(frame) and frame[list(required)].isna().any(axis=None): raise PhaseAContractError("Incomplete checkpoint row.", "INCOMPLETE_CHECKPOINT_ROW")
    for row in frame.to_dict("records"):
        candidate_id = str(row["joint_candidate_id"])
        if registry and any(str(row[field]) != registry[candidate_id][field] for field in ("pipeline_id","model_config_id","model_family")):
            raise PhaseAContractError("Checkpoint row does not match its frozen joint-registry identity.", "CHECKPOINT_REGISTRY_MISMATCH")
        if any(is_blank(row[field]) for field in required):
            raise PhaseAContractError("Incomplete checkpoint row.", "INCOMPLETE_CHECKPOINT_ROW")
        if int(row["training_patient_count"]) != 21 or int(row["validation_patient_count"]) != 7:
            raise PhaseAContractError("Checkpoint patient counts violate the inner-fold contract.", "MALFORMED_CHECKPOINT")
        if int(row["training_spectrum_count"]) <= 0 or int(row["validation_spectrum_count"]) <= 0:
            raise PhaseAContractError("Checkpoint spectrum counts are invalid.", "MALFORMED_CHECKPOINT")
        if is_blank(row["training_spectrum_id_hash"]) or is_blank(row["validation_spectrum_id_hash"]):
            raise PhaseAContractError("Checkpoint spectrum hashes are missing.", "INCOMPLETE_CHECKPOINT_ROW")
        fit_success, predict_success = as_bool(row["fit_success"]), as_bool(row["predict_success"])
        if predict_success and not fit_success:
            raise PhaseAContractError("Prediction success without fit success.", "MALFORMED_CHECKPOINT")
        if fit_success and (is_blank(row["preprocessing_state_hash"]) or is_blank(row["model_state_hash"])):
            raise PhaseAContractError("Successful row lacks fitted-state hashes.", "INCOMPLETE_CHECKPOINT_ROW")
        if predict_success and (int(row["prediction_count"]) <= 0 or is_blank(row["prediction_hash"])):
            raise PhaseAContractError("Successful row lacks prediction provenance.", "INCOMPLETE_CHECKPOINT_ROW")
        if not predict_success and int(row["prediction_count"]) != 0:
            raise PhaseAContractError("Failed prediction row has a nonzero prediction count.", "MALFORMED_CHECKPOINT")
        if (not fit_success or not predict_success) and (is_blank(row["failure_code"]) or is_blank(row["failure_message"])):
            raise PhaseAContractError("Failed checkpoint row lacks failure details.", "INCOMPLETE_CHECKPOINT_ROW")
        if fit_success and predict_success and (not is_blank(row["failure_code"]) or not is_blank(row["failure_message"])):
            raise PhaseAContractError("Successful checkpoint row contains failure details.", "MALFORMED_CHECKPOINT")


def validate_partition_checkpoint(
    ledger: pd.DataFrame,
    metrics: pd.DataFrame,
    joint_registry: Any,
    expected_outer_fold: int,
    expected_inner_fold: int,
) -> None:
    joint_ids, registry = registry_identity(joint_registry)
    validate_ledger(ledger, joint_registry)
    if tuple(metrics.columns) != INNER_PATIENT_METRIC_COLUMNS:
        raise PhaseAContractError("Checkpoint patient-metric schema mismatch.", "CHECKPOINT_SCHEMA_MISMATCH")
    if len(ledger):
        if set(ledger.outer_fold.astype(int)) != {expected_outer_fold} or set(ledger.inner_fold.astype(int)) != {expected_inner_fold}:
            raise PhaseAContractError("Checkpoint fold identity mismatch.", "CHECKPOINT_FOLD_MISMATCH")
    if len(metrics):
        if set(metrics.outer_fold.astype(int)) != {expected_outer_fold} or set(metrics.inner_fold.astype(int)) != {expected_inner_fold}:
            raise PhaseAContractError("Patient-metric fold identity mismatch.", "CHECKPOINT_FOLD_MISMATCH")
        duplicate_key = ["outer_fold","inner_fold","joint_candidate_id","patient_id"]
        if metrics[duplicate_key].duplicated().any():
            raise PhaseAContractError("Duplicate patient-metric record.", "DUPLICATE_PATIENT_METRIC")
        if not set(metrics.joint_candidate_id.astype(str)).issubset(joint_ids):
            raise PhaseAContractError("Patient metrics contain an unknown joint candidate.", "CHECKPOINT_REGISTRY_MISMATCH")
        for row in metrics.to_dict("records"):
            candidate_id = str(row["joint_candidate_id"])
            if registry and any(str(row[field]) != registry[candidate_id][field] for field in ("pipeline_id","model_config_id","model_family")):
                raise PhaseAContractError("Patient metric does not match its frozen joint-registry identity.", "CHECKPOINT_REGISTRY_MISMATCH")
            if int(row["spectrum_count"]) <= 0 or any(not np.isfinite(float(row[field])) for field in ("mae_mmol_L","mse_mmol2_L2","bias_mmol_L")):
                raise PhaseAContractError("Patient metric contains invalid counts or values.", "MALFORMED_CHECKPOINT")
            if is_blank(row["prediction_hash"]) or is_blank(row["reference_hash"]):
                raise PhaseAContractError("Patient metric lacks prediction/reference provenance.", "INCOMPLETE_CHECKPOINT_ROW")
    ledger_ids = set(ledger.joint_candidate_id.astype(str))
    metric_ids = set(metrics.joint_candidate_id.astype(str))
    if not metric_ids.issubset(ledger_ids):
        raise PhaseAContractError("Orphan patient metrics indicate a partial checkpoint.", "PARTIAL_CHECKPOINT")
    for row in ledger.to_dict("records"):
        count = int((metrics.joint_candidate_id.astype(str) == str(row["joint_candidate_id"])).sum())
        expected = 7 if as_bool(row["predict_success"]) else 0
        if count != expected:
            raise PhaseAContractError("Ledger/metric checkpoint is incomplete.", "PARTIAL_CHECKPOINT")


def select_ranked_candidates(summary: pd.DataFrame) -> pd.DataFrame:
    valid_mask = summary.candidate_valid.map(as_bool)
    valid = summary[valid_mask].copy()
    if valid.empty: return valid
    # Stable sequential tolerance-aware ranking; metrics are never rounded.
    remaining = valid.to_dict("records"); ranked = []
    while remaining:
        best = remaining[0]
        for row in remaining[1:]:
            for metric in ("patient_balanced_mae_mmol_L","patient_balanced_rmse_mmol_L"):
                difference = float(row[metric]) - float(best[metric])
                if abs(difference) < 1e-12: continue
                if difference < 0: best = row
                break
            else:
                left=(row["preprocessing_complexity_rank"],row["model_family_complexity_rank"],row["within_family_rank"],row["joint_candidate_id"])
                right=(best["preprocessing_complexity_rank"],best["model_family_complexity_rank"],best["within_family_rank"],best["joint_candidate_id"])
                if left < right: best = row
        ranked.append(best); remaining.remove(best)
    result = pd.DataFrame(ranked); result.insert(0,"selection_rank",range(1,len(result)+1)); return result


def build_preflight(root: Path) -> tuple[dict[str,Any], pd.DataFrame, str, tuple[Path,...]]:
    global PREPROCESSING_FIT_CALL_COUNT, ESTIMATOR_FIT_CALL_COUNT, PREDICT_CALL_COUNT
    audit, runtime = root / "02_audit", root / RUNTIME_RELATIVE
    hashes_ok, source_hashes, hash_checks = governed_hashes(root)
    if not hashes_ok:
        failures = ", ".join(name for name, passed in hash_checks if not passed)
        raise PhaseAContractError(f"Governed or required-input hash validation failed: {failures}", "GOVERNED_HASH_FAILURE")
    source_hashes["08_code/20_run_nested_cv_phase_a.py"] = sha256(Path(__file__))
    outer, inner, models, joint = manifest_inputs(root)
    preprocessing = pd.read_csv(audit / "preprocessing_candidate_registry.csv", float_precision="round_trip")
    metadata = pd.read_csv(
        root / "01_raw_extracted" / "metadata.csv",
        usecols=["spectrum_id","source_row","patient_id","analysis_day","timestamp_raw"],
        float_precision="round_trip",
    )
    spectra = np.load(root / "01_raw_extracted" / "spectra.npy", allow_pickle=False, mmap_mode="r")
    axis = np.load(root / "01_raw_extracted" / "raman_axis.npy", allow_pickle=False, mmap_mode="r")
    folds = fold_plan(inner)
    rows: list[dict[str, str]] = []
    for name, passed in hash_checks:
        add_check(rows, "governed_hash", name, True, passed, passed)

    add_check(rows, "raw_alignment", "spectra_shape", [4341,940], list(spectra.shape), spectra.shape == (4341,940))
    add_check(rows, "raw_alignment", "raman_axis_shape", [940], list(axis.shape), axis.shape == (940,))
    add_check(rows, "raw_alignment", "metadata_row_count", 4341, len(metadata), len(metadata) == 4341)
    metadata_by_row = metadata.sort_values("source_row", kind="mergesort").reset_index(drop=True)
    outer_by_row = outer.sort_values("source_row", kind="mergesort").reset_index(drop=True)
    metadata_alignment = (
        metadata.spectrum_id.is_unique and outer.spectrum_id.is_unique
        and metadata_by_row.spectrum_id.astype(str).tolist() == outer_by_row.spectrum_id.astype(str).tolist()
        and metadata_by_row.source_row.astype(int).tolist() == outer_by_row.source_row.astype(int).tolist()
        and metadata_by_row.patient_id.astype(int).tolist() == outer_by_row.patient_id.astype(int).tolist()
        and metadata_by_row.source_row.astype(int).tolist() == list(range(4341))
    )
    add_check(rows, "raw_alignment", "metadata_outer_manifest_alignment", True, metadata_alignment, metadata_alignment)

    add_check(rows, "folds", "outer_fold_count", 5, len(folds), len(folds) == 5)
    add_check(rows, "folds", "inner_folds_per_outer", [4]*5, [len(item["inner_folds"]) for item in folds], all(len(item["inner_folds"]) == 4 for item in folds))
    add_check(rows, "folds", "test_patients_per_outer", [7]*5, [len(item["outer_test_patient_ids"]) for item in folds], all(len(item["outer_test_patient_ids"]) == 7 for item in folds))
    add_check(rows, "folds", "development_patients_per_outer", [28]*5, [len(item["development_patient_ids"]) for item in folds], all(len(item["development_patient_ids"]) == 28 for item in folds))
    inner_counts = [(len(item["training_patient_ids"]), len(item["validation_patient_ids"])) for outer_item in folds for item in outer_item["inner_folds"]]
    add_check(rows, "folds", "inner_train_validation_patient_counts", "21/7", inner_counts, all(value == (21,7) for value in inner_counts))
    membership_ok = True
    for item in folds:
        fold_number = item["outer_fold"]
        expected_test = set(outer.loc[outer.outer_test_fold.astype(int) == fold_number, "patient_id"].astype(int))
        inner_test = set(item["outer_test_patient_ids"]); development = set(item["development_patient_ids"])
        membership_ok &= expected_test == inner_test and not inner_test.intersection(development) and len(inner_test | development) == 35
        validation_union: set[int] = set()
        for inner_item in item["inner_folds"]:
            training, validation = set(inner_item["training_patient_ids"]), set(inner_item["validation_patient_ids"])
            membership_ok &= not training.intersection(validation) and training | validation == development
            membership_ok &= not validation_union.intersection(validation)
            validation_union |= validation
        membership_ok &= validation_union == development
    add_check(rows, "folds", "participant_disjoint_membership_exact", True, bool(membership_ok), bool(membership_ok))
    test_spectrum_counts = [int((outer.outer_test_fold.astype(int) == fold).sum()) for fold in range(1,6)]
    add_check(rows, "folds", "outer_test_spectrum_counts", [718,900,936,843,944], test_spectrum_counts, test_spectrum_counts == [718,900,936,843,944])

    add_check(rows, "candidates", "preprocessing_candidate_count", 4, len(preprocessing), len(preprocessing) == 4)
    add_check(rows, "candidates", "preprocessing_pipeline_ids", list(PIPELINES), preprocessing.pipeline_id.astype(str).tolist(), tuple(preprocessing.pipeline_id.astype(str)) == PIPELINES)
    add_check(rows, "candidates", "model_configuration_count", 33, len(models), len(models) == 33 and models.model_config_id.is_unique)
    add_check(rows, "candidates", "joint_candidate_count", 129, len(joint), len(joint) == 129 and joint.joint_candidate_id.is_unique)
    expected_pairs = {
        (pipeline, config)
        for pipeline in PIPELINES for config in models.model_config_id.astype(str)
        if config != "DUMMY_MEAN" or pipeline == "PP00_RAW_MC"
    }
    actual_pairs = set(zip(joint.pipeline_id.astype(str), joint.model_config_id.astype(str)))
    joined = joint.merge(preprocessing[["pipeline_id","complexity_rank"]], on="pipeline_id", validate="many_to_one").merge(
        models[["model_config_id","model_family","family_complexity_rank","within_family_rank","selectable"]],
        on="model_config_id", suffixes=("_joint","_model"), validate="many_to_one",
    )
    rank_match = (
        (joined.preprocessing_complexity_rank.astype(int) == joined.complexity_rank.astype(int)).all()
        and (joined.model_family_complexity_rank.astype(int) == joined.family_complexity_rank.astype(int)).all()
        and (joined.within_family_rank_joint.astype(int) == joined.within_family_rank_model.astype(int)).all()
        and (joined.model_family_joint.astype(str) == joined.model_family_model.astype(str)).all()
        and joined.selectable_joint.map(as_bool).all() and joined.selectable_model.map(as_bool).all()
    )
    compatibility = actual_pairs == expected_pairs and len(actual_pairs) == 129 and bool(rank_match)
    add_check(rows, "candidates", "exact_registry_compatibility", True, compatibility, compatibility)
    family_counts = models.model_family.value_counts().to_dict()
    add_check(rows, "candidates", "model_family_counts", {"MEAN_ONLY":1,"PLSR":8,"RIDGE":6,"ELASTIC_NET":12,"RBF_SVR":6}, family_counts, family_counts == {"MEAN_ONLY":1,"PLSR":8,"RIDGE":6,"ELASTIC_NET":12,"RBF_SVR":6})

    workload = {
        "fits_per_inner_fold": 129,
        "fits_per_outer_fold": 516,
        "total_inner_fits": 2580,
        "final_refits": 5,
        "total_estimator_fits": 2585,
        "candidate_summary_rows": 645,
        "final_outer_prediction_rows": 4341,
        "maximum_inner_patient_metric_rows": 18060,
    }
    observed_workload = {
        "fits_per_inner_fold": len(joint), "fits_per_outer_fold": 4*len(joint),
        "total_inner_fits": 5*4*len(joint), "final_refits": 5,
        "total_estimator_fits": 5*4*len(joint)+5, "candidate_summary_rows": 5*len(joint),
        "final_outer_prediction_rows": len(outer), "maximum_inner_patient_metric_rows": 5*len(joint)*28,
    }
    for name, expected in workload.items():
        add_check(rows, "workload", name, expected, observed_workload[name], expected == observed_workload[name])

    schemas = output_schemas()
    exact_schemas = {
        "inner_fit_ledger": ["outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","training_patient_count","validation_patient_count","training_spectrum_count","validation_spectrum_count","training_spectrum_id_hash","validation_spectrum_id_hash","preprocessing_state_hash","model_state_hash","fit_success","predict_success","prediction_count","prediction_hash","warning_count","convergence_warning_count","zero_variance_feature_count","svr_fit_status","failure_code","failure_message","started_at_utc","completed_at_utc","elapsed_seconds"],
        "inner_patient_metrics": ["outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","patient_id","spectrum_count","mae_mmol_L","mse_mmol2_L2","bias_mmol_L","prediction_hash","reference_hash"],
        "inner_candidate_summary": ["outer_fold","joint_candidate_id","pipeline_id","model_config_id","model_family","four_inner_folds_completed","successful_inner_folds","failed_inner_folds","development_patients_with_metrics","development_spectra_predicted","candidate_valid","patient_balanced_mae_mmol_L","patient_balanced_rmse_mmol_L","mean_patient_bias_mmol_L","preprocessing_complexity_rank","model_family_complexity_rank","within_family_rank","combined_prediction_hash","invalid_reason"],
        "inner_failure_log": ["outer_fold","inner_fold","joint_candidate_id","pipeline_id","model_config_id","failure_scope","failure_stage","exception_type","failure_code","failure_message","warning_category","warning_message","affected_spectrum_count","timestamp_utc"],
        "outer_test_predictions": ["spectrum_id","source_row","patient_id","outer_fold","selected_joint_candidate_id","selected_pipeline_id","selected_model_config_id","prediction_glucose_mmol_L","prediction_order","preprocessing_state_hash","model_state_hash"],
        "outer_selected_configurations": ["outer_fold","selection_rank","joint_candidate_id","pipeline_id","model_config_id","model_family","selected_after_development_refit","fallback_reason"],
        "outer_refit_audit": ["outer_fold","attempt_rank","joint_candidate_id","pipeline_id","model_config_id","development_refit_success","outer_prediction_success","preprocessing_state_hash","model_state_hash","failure_code","failure_message"],
    }
    for name, expected in exact_schemas.items():
        add_check(rows, "schema", f"{name}_schema_exact", expected, schemas.get(name), schemas.get(name) == expected)
    add_check(rows, "checkpoint", "checkpoint_key", ["outer_fold","inner_fold","joint_candidate_id"], list(CHECKPOINT_KEY), CHECKPOINT_KEY == ("outer_fold","inner_fold","joint_candidate_id"))
    expected_checkpoint_files = tuple(f"inner_fold_{fold:02d}_{suffix}.csv" for fold in range(1,5) for suffix in ("fit_ledger","patient_metrics")) + ("outer_candidate_summary.csv","outer_selection.json","outer_refit_audit.json","outer_predictions_unreferenced.csv","outer_prediction_lock.sha256","checkpoint_state.json")
    add_check(rows, "checkpoint", "per_fold_checkpoint_files_exact", list(expected_checkpoint_files), list(CHECKPOINT_FILES), CHECKPOINT_FILES == expected_checkpoint_files)
    try:
        validate_resume_identity({"registry":"A","code":"B"}, {"registry":"X","code":"B"}); registry_refusal = False
    except PhaseAContractError as exc:
        registry_refusal = exc.code == "RESUME_HASH_MISMATCH"
    try:
        validate_resume_identity({"registry":"A","code":"B"}, {"registry":"A","code":"X"}); code_refusal = False
    except PhaseAContractError as exc:
        code_refusal = exc.code == "RESUME_HASH_MISMATCH"
    add_check(rows, "checkpoint", "resume_refuses_registry_hash_mismatch", True, registry_refusal, registry_refusal)
    add_check(rows, "checkpoint", "resume_refuses_code_hash_mismatch", True, code_refusal, code_refusal)
    try:
        check_initialize_refusal(root); initialize_refuses = False
    except PhaseAContractError as exc:
        initialize_refuses = exc.code == "INITIALIZE_NONEMPTY"
    add_check(rows, "checkpoint", "initialize_refuses_nonempty_directory", True, initialize_refuses, initialize_refuses)
    synthetic = {column: "x" for column in INNER_FIT_LEDGER_COLUMNS}
    synthetic.update({"outer_fold":1,"inner_fold":1,"joint_candidate_id":joint.joint_candidate_id.iloc[0],"fit_success":False,"predict_success":False,"elapsed_seconds":0.0})
    duplicate = pd.DataFrame([synthetic, synthetic], columns=INNER_FIT_LEDGER_COLUMNS)
    try:
        validate_ledger(duplicate, set(joint.joint_candidate_id.astype(str))); duplicate_refusal = False
    except PhaseAContractError as exc:
        duplicate_refusal = exc.code == "DUPLICATE_CHECKPOINT_KEY"
    add_check(rows, "checkpoint", "resume_refuses_duplicate_completed_key", True, duplicate_refusal, duplicate_refusal)
    first_joint = joint.iloc[0]
    failure_record = {column: "" for column in INNER_FIT_LEDGER_COLUMNS}
    failure_record.update({
        "outer_fold":1,"inner_fold":1,"joint_candidate_id":first_joint.joint_candidate_id,
        "pipeline_id":first_joint.pipeline_id,"model_config_id":first_joint.model_config_id,"model_family":first_joint.model_family,
        "training_patient_count":21,"validation_patient_count":7,"training_spectrum_count":100,"validation_spectrum_count":30,
        "training_spectrum_id_hash":"a"*64,"validation_spectrum_id_hash":"b"*64,
        "fit_success":False,"predict_success":False,"prediction_count":0,
        "warning_count":0,"convergence_warning_count":0,"failure_code":"SYNTHETIC_FAILURE","failure_message":"synthetic",
        "started_at_utc":"2026-08-05T00:00:00Z","completed_at_utc":"2026-08-05T00:00:01Z","elapsed_seconds":1.0,
    })
    wrong_identity = dict(failure_record); wrong_identity["pipeline_id"] = "WRONG_PIPELINE"
    try:
        validate_ledger(pd.DataFrame([wrong_identity], columns=INNER_FIT_LEDGER_COLUMNS), joint); registry_row_refusal = False
    except PhaseAContractError as exc:
        registry_row_refusal = exc.code == "CHECKPOINT_REGISTRY_MISMATCH"
    add_check(rows, "checkpoint", "resume_refuses_row_registry_identity_mismatch", True, registry_row_refusal, registry_row_refusal)
    incomplete_record = dict(failure_record); incomplete_record["failure_message"] = ""
    try:
        validate_ledger(pd.DataFrame([incomplete_record], columns=INNER_FIT_LEDGER_COLUMNS), joint); incomplete_refusal = False
    except PhaseAContractError as exc:
        incomplete_refusal = exc.code == "INCOMPLETE_CHECKPOINT_ROW"
    add_check(rows, "checkpoint", "resume_refuses_incomplete_failure_row", True, incomplete_refusal, incomplete_refusal)
    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_runtime = Path(temporary_directory)
        orphan = {column:"" for column in FAILURE_LOG_COLUMNS}
        orphan.update({"outer_fold":1,"inner_fold":1,"joint_candidate_id":first_joint.joint_candidate_id,"pipeline_id":first_joint.pipeline_id,"model_config_id":first_joint.model_config_id,"failure_scope":"INNER_CANDIDATE","failure_stage":"ESTIMATOR_FIT","exception_type":"RuntimeError","failure_code":"X","failure_message":"x","affected_spectrum_count":1,"timestamp_utc":"2026-08-05T00:00:00Z"})
        pd.DataFrame([orphan], columns=FAILURE_LOG_COLUMNS).to_csv(temporary_runtime / "inner_failure_log.csv", index=False)
        try:
            validate_inner_failure_consistency(temporary_runtime, pd.DataFrame(columns=INNER_FIT_LEDGER_COLUMNS), 1, 1); orphan_refusal = False
        except PhaseAContractError as exc:
            orphan_refusal = exc.code == "PARTIAL_CHECKPOINT"
    add_check(rows, "checkpoint", "resume_refuses_orphan_failure_record", True, orphan_refusal, orphan_refusal)

    allowed_development = set(folds[0]["development_patient_ids"])
    _, provenance = load_allowed_targets(root / "01_raw_extracted" / "metadata.csv", allowed_development)
    isolation_ok = set(provenance["loaded_target_patient_ids"]) == allowed_development and not set(folds[0]["outer_test_patient_ids"]).intersection(provenance["loaded_target_patient_ids"])
    add_check(rows, "target_isolation", "development_only_target_loader", True, isolation_ok, isolation_ok, json.dumps(provenance, sort_keys=True))
    with tempfile.TemporaryDirectory() as temporary_directory:
        sentinel = Path(temporary_directory) / "sentinel.csv"
        sentinel.write_text("spectrum_id,patient_id,glucose_mmol_L\nA,1,5.5\nB,2,PROHIBITED_VALUE\n", encoding="utf-8")
        sentinel_targets, sentinel_provenance = load_allowed_targets(sentinel, {1})
        sentinel_ok = sentinel_targets == {"A":5.5} and sentinel_provenance["loaded_target_patient_ids"] == [1]
    add_check(rows, "target_isolation", "disallowed_target_value_never_parsed", True, sentinel_ok, sentinel_ok)
    script_text = Path(__file__).read_text(encoding="utf-8")
    forbidden_names = ("all"+"_"+"y", "outer"+"_"+"y", "outer"+"_"+"test"+"_"+"y")
    no_unrestricted_target_path = all(name not in script_text for name in forbidden_names) and "csv.DictReader" in script_text
    add_check(rows, "target_isolation", "no_unrestricted_target_loading_code_path", True, no_unrestricted_target_path, no_unrestricted_target_path)

    forbidden_exact = {"glucose_mmol_L","reference","target","residual","error","MAE","RMSE","MARD","R-squared","correlation","slope","clinical_grid_category"}
    forbidden_tokens = ("reference", "target", "residual", "error", "mae", "rmse", "mard", "r-squared", "correlation", "slope", "clinical")
    prediction_schema_safe = (
        "prediction_glucose_mmol_L" in OUTER_PREDICTION_COLUMNS
        and not forbidden_exact.intersection(OUTER_PREDICTION_COLUMNS)
        and all(not any(token in column.lower() for token in forbidden_tokens) for column in OUTER_PREDICTION_COLUMNS)
    )
    add_check(rows, "prediction_lock", "outer_prediction_schema_has_no_target_reference_or_error", True, prediction_schema_safe, prediction_schema_safe)
    lock_code_present = all(token in script_text for token in ("per_fold_lock_sources", "outer_prediction_lock.sha256", "outer_prediction_lock_manifest.json", "verify_relative_sidecar"))
    add_check(rows, "prediction_lock", "prediction_lock_code_paths_present", True, lock_code_present, lock_code_present)
    locked_resume_validation = (
        "if lock_path.is_file():\n        validate_locked_outer_checkpoint" in script_text
        and "validate_inner_failure_consistency(runtime, ledger" in script_text
        and "outer_refit_audit.json\", \"outer_predictions_unreferenced.csv" in script_text
    )
    add_check(rows, "checkpoint", "locked_resume_and_partial_refit_validation_paths", True, locked_resume_validation, locked_resume_validation)
    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_root = Path(temporary_directory)
        source = temporary_root / "source.txt"; sidecar = temporary_root / "lock.sha256"
        source.write_text("locked", encoding="utf-8")
        write_relative_sidecar(sidecar, (source,), temporary_root)
        lock_accepts = verify_relative_sidecar(sidecar, temporary_root)
        source.write_text("changed", encoding="utf-8")
        lock_rejects_change = not verify_relative_sidecar(sidecar, temporary_root)
    add_check(rows, "prediction_lock", "hash_lock_accepts_match_and_rejects_change", True, lock_accepts and lock_rejects_change, lock_accepts and lock_rejects_change)
    selection_fields = ["patient_balanced_mae_mmol_L","patient_balanced_rmse_mmol_L","preprocessing_complexity_rank","model_family_complexity_rank","within_family_rank","joint_candidate_id"]
    selection_source_order = [
        "patient_balanced_mae_mmol_L","patient_balanced_rmse_mmol_L",
        "preprocessing_complexity_rank","model_family_complexity_rank","within_family_rank","joint_candidate_id",
    ]
    add_check(rows, "selection", "selection_fields_exact", selection_fields, selection_source_order, selection_fields == selection_source_order)
    synthetic_selection = pd.DataFrame([
        {"candidate_valid":True,"patient_balanced_mae_mmol_L":1.0,"patient_balanced_rmse_mmol_L":2.0,"preprocessing_complexity_rank":0,"model_family_complexity_rank":0,"within_family_rank":1,"joint_candidate_id":"A"},
        {"candidate_valid":True,"patient_balanced_mae_mmol_L":1.0+5e-13,"patient_balanced_rmse_mmol_L":1.0,"preprocessing_complexity_rank":9,"model_family_complexity_rank":9,"within_family_rank":9,"joint_candidate_id":"B"},
        {"candidate_valid":True,"patient_balanced_mae_mmol_L":1.0-2e-12,"patient_balanced_rmse_mmol_L":99.0,"preprocessing_complexity_rank":9,"model_family_complexity_rank":9,"within_family_rank":9,"joint_candidate_id":"C"},
        {"candidate_valid":True,"patient_balanced_mae_mmol_L":2.0,"patient_balanced_rmse_mmol_L":2.0,"preprocessing_complexity_rank":1,"model_family_complexity_rank":0,"within_family_rank":1,"joint_candidate_id":"D"},
        {"candidate_valid":True,"patient_balanced_mae_mmol_L":2.0,"patient_balanced_rmse_mmol_L":2.0,"preprocessing_complexity_rank":0,"model_family_complexity_rank":9,"within_family_rank":9,"joint_candidate_id":"E"},
    ])
    observed_ranking = select_ranked_candidates(synthetic_selection).joint_candidate_id.tolist()
    expected_ranking = ["C","B","A","E","D"]
    add_check(rows, "selection", "selection_order_and_tolerance_behavior", expected_ranking, observed_ranking, observed_ranking == expected_ranking)

    import_code = (
        "import importlib.util; "
        f"p={str(Path(__file__).resolve())!r}; "
        "s=importlib.util.spec_from_file_location('phase_a_fresh_import',p); "
        "m=importlib.util.module_from_spec(s); s.loader.exec_module(m)"
    )
    imported = subprocess.run([sys.executable, "-B", "-c", import_code], capture_output=True, text=True, check=False)
    fresh_import_ok = imported.returncode == 0
    add_check(rows, "execution", "execution_script_imports_fresh", True, fresh_import_ok, fresh_import_ok, imported.stderr.strip())
    add_check(rows, "runtime_safety", "runtime_output_root_absent", False, runtime.exists(), not runtime.exists())
    add_check(rows, "runtime_safety", "preprocessing_fit_calls", 0, PREPROCESSING_FIT_CALL_COUNT, PREPROCESSING_FIT_CALL_COUNT == 0)
    add_check(rows, "runtime_safety", "estimator_fit_calls", 0, ESTIMATOR_FIT_CALL_COUNT, ESTIMATOR_FIT_CALL_COUNT == 0)
    add_check(rows, "runtime_safety", "prediction_calls", 0, PREDICT_CALL_COUNT, PREDICT_CALL_COUNT == 0)
    thread_policy = {name: os.environ.get(name) for name in THREAD_VARIABLES}
    add_check(rows, "threads", "thread_environment_all_one", {name:"1" for name in THREAD_VARIABLES}, thread_policy, all(value == "1" for value in thread_policy.values()))
    effective_pools = threadpool_info()
    pool_limit_ok = all(int(pool.get("num_threads", 1)) == 1 for pool in effective_pools)
    add_check(rows, "threads", "effective_threadpools_single_threaded", True, pool_limit_ok, pool_limit_ok, json.dumps(effective_pools, sort_keys=True, default=str))
    checks = pd.DataFrame(rows, columns=PREFLIGHT_COLUMNS)

    plan = {
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "scientific_purpose": "Prediction-first participant-disjoint nested-CV Phase A for completely unseen participants.",
        "source_hashes": source_hashes,
        "software_versions": {"python":platform.python_version(),"numpy":np.__version__,"pandas":pd.__version__,"scipy":scipy.__version__,"scikit_learn":sklearn.__version__},
        "thread_policy": {"environment":thread_policy,"threadpool_limit":1,"effective_threadpools":effective_pools,"multiprocessing":False,"joblib_parallel":False,"candidate_concurrency":False},
        "execution_modes": {"plan_only":"structural preflight only; no fit or predict","outer_fold":"exactly one fold; requires initialize or resume","resume":"validate run-manifest, registry, code, schemas, uniqueness, and partial records","initialize":"new empty Phase-A run only","finalize":"only after five valid locked folds","dry_validate":"reload without rewriting"},
        "fold_membership": folds,
        "candidate_counts": {"model_configurations":33,"joint_candidates":129,"preprocessing_candidates":4},
        "workload": workload,
        "checkpoint_design": {"unique_key":list(CHECKPOINT_KEY),"atomic_write":["temporary file","flush","fsync","atomic replace"],"completed_rows_immutable":True,"partial_records_rejected":True,"structure":runtime_structure(),"checkpoint_state_fields":["outer_fold","status","target_provenance","selected_joint_candidate_id","outer_prediction_count","outer_prediction_lock_sha256"]},
        "output_schemas": schemas,
        "selection_procedure": {"ordered_fields":selection_fields,"tie_tolerance":1e-12,"tie_definition":"strictly smaller than 1e-12","mean_only_selectable":True,"round_before_selection":False,"candidate_validity":"all four fits and predictions; exact 28-patient and development-spectrum coverage; finite predictions; no convergence or contract failure"},
        "fallback_procedure": "Try valid candidates in frozen inner rank using development-refit success only; materialize outer-test X only after development refit succeeds; never use outer-test X for fallback.",
        "outer_prediction_failure_policy": "After successful development refit, transform outer-test X and predict once; failure makes the fold incomplete and prohibits fallback.",
        "target_isolation_procedure": {"loader":"sequential csv.DictReader","parse_patient_id_first":True,"parse_glucose_only_for_allowed_development_patients":True,"provenance_fields":["allowed_target_patient_ids","loaded_target_patient_ids","loaded_target_spectrum_count"],"pandas_full_target_load":False},
        "prediction_lock_procedure": {"per_fold_prediction_schema":list(OUTER_PREDICTION_COLUMNS),"sort_fields":["patient_id","analysis_day","timestamp_raw","source_row"],"prediction_order":"one-based within sorted outer fold","per_fold_lock_inputs":["prediction file","selected configuration","outer-refit audit","run manifest","execution script","preprocessing implementation","model implementation","all governed sidecars"],"immutable_after_lock":True},
        "finalization_requirements": {"five_folds_locked":True,"prediction_rows":4341,"each_spectrum_exactly_once":True,"reference_columns_prohibited":True,"outer_metrics_prohibited":True,"lock_manifest_inputs":["predictions","selections","refit audit","candidate summary","fit ledger","patient metrics","failure log","execution script","preprocessing module","model module","all governed sidecars"]},
        "prohibited_operations": ["plan-only fitting","plan-only prediction","multiprocessing","joblib parallelism","saved transformed spectra","saved fitted objects","outer-test target access","outer performance metrics","silent overwrite","post hoc candidate modification"],
        "runtime_output_root": RUNTIME_RELATIVE.as_posix(),
    }
    report = f"""# Nested-CV Phase-A Execution Preflight Report

## 1. Scientific purpose

The future engine performs frozen participant-disjoint nested selection for prediction in completely unseen participants.

## 2. Why prediction-first locking is required

Selected configurations and reference-free predictions are sealed before outer references can be loaded or merged. This prevents outer outcomes from influencing selection, fallback, refitting, or prediction generation.

## 3. Why Step 6A does not run models

Step 6A is structural preflight only. Instrumentation confirmed zero preprocessing fits, zero estimator fits, and zero prediction calls; the modelling runtime directory remains absent.

## 4. Exact workload

There are 4 preprocessing pipelines, 33 model configurations, and 129 compatible joint candidates. The plan contains 129 estimator fits per inner fold, 516 per outer fold, 2,580 inner fits, 5 expected final refits, and 2,585 expected estimator fits. It expects 645 candidate summaries, at most 18,060 patient-metric rows, and 4,341 final prediction rows.

## 5. Thread control

`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, and `BLIS_NUM_THREADS` are set to 1 before numerical imports. Estimator execution is additionally enclosed by `threadpool_limits(limits=1)`. Multiprocessing, joblib parallelism, and concurrent candidates are prohibited.

## 6. Checkpoint and resume design

Each completed candidate-partition row is atomically committed under `(outer_fold, inner_fold, joint_candidate_id)` using temporary write, flush, fsync, and atomic replacement. Resume verifies the sealed run-manifest hash, governed/source and code hashes, exact schemas, registry identity, unique completed keys, and ledger-to-patient-metric completeness. Completed rows are immutable.

## 7. Candidate validity and selection

A candidate is valid only with four successful fit/prediction records, exact prediction coverage, one patient-metric row for each of 28 development patients, finite predictions, and no convergence, preprocessing, model, or contract failure. Valid candidates rank by unrounded patient-balanced MAE, patient-balanced RMSE, preprocessing complexity, model-family complexity, within-family rank, and lexical joint ID. Differences strictly below `1e-12` are ties; the mean-only candidate remains eligible.

## 8. Development-refit-only fallback

Ranked candidates are refitted on all 28 development patients. A failure before outer-test transformation advances to the next frozen inner-ranked valid candidate, using only development-refit success.

## 9. Outer-test prediction failure policy

Outer-test spectra are materialized only after a development refit succeeds, then transformed and predicted once. A transformation or prediction failure makes the fold incomplete; no candidate fallback is permitted after that point.

## 10. Outer-target isolation

The target helper reads metadata sequentially with `csv.DictReader`, parses patient ID first, and parses glucose only for an allowed development patient. Outer-test glucose is never parsed, converted, retained, hashed, summarized, or inspected. Provenance records allowed patients, loaded patients, and loaded spectrum count.

## 11. Per-fold prediction locking

Each sorted prediction-only CSV is immediately locked with its full selection record, refit audit, run manifest, execution/preprocessing/model code, and all five governed sidecars. A valid existing lock makes that fold immutable.

## 12. Final 4,341-row prediction-only file

Finalization is permitted only after five valid fold locks. It consolidates exactly one row per spectrum into `outer_test_predictions_locked.csv` and creates a lock manifest covering all prediction, selection, refit, inner-audit, failure, code, and governed-sidecar files.

## 13. No outer metrics in Step 6

The outer prediction schema contains no reference, target, residual, error, MAE, RMSE, MARD, R-squared, correlation, slope, or clinical-grid field. Step 6 calculates no outer-test performance.

## 14. Expected runtime risks

Risks include the fixed 2,585-fit workload, deterministic single-thread runtime, convergence or numerical failures, interrupted two-file checkpoint commits, storage integrity, and one-shot outer transformation/prediction failures. Such events are logged and invalid or partial states require review; parameters are never modified or retried opportunistically.

## 15. Amendment rule

The execution engine and frozen model search must not be changed after any inner-CV result, selected candidate, or outer-test prediction is viewed without a numbered and dated protocol amendment.
"""
    return plan,checks,report,(Path(__file__),audit/"nested_cv_execution_preflight_report.md",audit/"nested_cv_execution_plan.json",audit/"nested_cv_execution_preflight_checks.csv")


def initialize_run(root: Path, source_hashes: dict[str,str]) -> None:
    runtime = root / RUNTIME_RELATIVE
    check_initialize_refusal(runtime)
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / "checkpoints").mkdir(exist_ok=False)
    for fold in range(1, 6):
        (runtime / "checkpoints" / f"outer_fold_{fold:02d}").mkdir()
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "created_at_utc": utc_now(),
        "source_hashes": source_hashes,
        "execution_script_hash": sha256(Path(__file__)),
        "checkpoint_key": list(CHECKPOINT_KEY),
    }
    manifest_path = runtime / "run_manifest.json"
    atomic_text(manifest_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    environment = {
        "python": platform.python_version(),
        "executable": sys.executable,
        "software_versions": {
            "numpy": np.__version__, "pandas": pd.__version__,
            "scipy": scipy.__version__, "scikit_learn": sklearn.__version__,
        },
        "thread_environment": {name: os.environ[name] for name in THREAD_VARIABLES},
        "threadpool_limit": 1,
        "threadpool_info": threadpool_info(),
        "run_manifest_sha256": sha256(manifest_path),
    }
    atomic_text(runtime / "environment.json", json.dumps(environment, indent=2, sort_keys=True, default=str) + "\n")
    for name, columns in (
        ("inner_fit_ledger.csv", INNER_FIT_LEDGER_COLUMNS),
        ("inner_patient_metrics.csv", INNER_PATIENT_METRIC_COLUMNS),
        ("inner_candidate_summary.csv", CANDIDATE_SUMMARY_COLUMNS),
        ("inner_failure_log.csv", FAILURE_LOG_COLUMNS),
        ("outer_selected_configurations.csv", OUTER_SELECTED_COLUMNS),
        ("outer_refit_audit.csv", OUTER_REFIT_COLUMNS),
    ):
        atomic_csv(runtime / name, pd.DataFrame(columns=columns))


def verify_run_identity(root: Path, source_hashes: dict[str,str]) -> dict[str,Any]:
    runtime = root / RUNTIME_RELATIVE
    manifest_path, environment_path = runtime / "run_manifest.json", runtime / "environment.json"
    if not manifest_path.is_file() or not environment_path.is_file():
        raise PhaseAContractError("Missing run identity file.", "MISSING_RUN_MANIFEST")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    environment = json.loads(environment_path.read_text(encoding="utf-8"))
    if environment.get("run_manifest_sha256") != sha256(manifest_path):
        raise PhaseAContractError("Run-manifest hash mismatch.", "RUN_MANIFEST_HASH_MISMATCH")
    expected = {"source_hashes": source_hashes, "execution_script_hash": sha256(Path(__file__))}
    observed = {"source_hashes": manifest.get("source_hashes"), "execution_script_hash": manifest.get("execution_script_hash")}
    validate_resume_identity(expected, observed)
    if manifest.get("checkpoint_key") != list(CHECKPOINT_KEY):
        raise PhaseAContractError("Run-manifest checkpoint key mismatch.", "RESUME_HASH_MISMATCH")
    return manifest


def json_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    return json.loads(frame.to_json(orient="records", double_precision=15))


def append_failure(runtime: Path, values: dict[str, Any]) -> None:
    path = runtime / "inner_failure_log.csv"
    frame = pd.read_csv(path, float_precision="round_trip") if path.is_file() else pd.DataFrame(columns=FAILURE_LOG_COLUMNS)
    row = {column: "" for column in FAILURE_LOG_COLUMNS}
    row.update(values)
    frame = pd.concat([frame, pd.DataFrame([row])], ignore_index=True)
    atomic_csv(path, frame.loc[:, FAILURE_LOG_COLUMNS])


def validate_inner_failure_consistency(runtime: Path, ledger: pd.DataFrame, outer_fold: int, inner_fold: int) -> None:
    path = runtime / "inner_failure_log.csv"
    if not path.is_file():
        raise PhaseAContractError("Failure log is missing.", "CHECKPOINT_SCHEMA_MISMATCH")
    failures = pd.read_csv(path, float_precision="round_trip")
    if tuple(failures.columns) != FAILURE_LOG_COLUMNS:
        raise PhaseAContractError("Failure-log schema mismatch.", "CHECKPOINT_SCHEMA_MISMATCH")
    numeric_outer = pd.to_numeric(failures.outer_fold, errors="coerce")
    numeric_inner = pd.to_numeric(failures.inner_fold, errors="coerce")
    block = failures[(numeric_outer == outer_fold) & (numeric_inner == inner_fold)]
    logged_ids = set(block.joint_candidate_id.dropna().astype(str))
    ledger_ids = set(ledger.joint_candidate_id.astype(str))
    if not logged_ids.issubset(ledger_ids):
        raise PhaseAContractError("Orphan failure/warning record indicates a partial candidate checkpoint.", "PARTIAL_CHECKPOINT")
    failed_ids = {
        str(row["joint_candidate_id"])
        for row in ledger.to_dict("records")
        if not (as_bool(row["fit_success"]) and as_bool(row["predict_success"]))
    }
    if not failed_ids.issubset(logged_ids):
        raise PhaseAContractError("Failed ledger row lacks a failure-log record.", "PARTIAL_CHECKPOINT")


def exception_failure(
    runtime: Path,
    *,
    outer_fold: int,
    inner_fold: int | str,
    candidate: dict[str, Any],
    scope: str,
    stage: str,
    exc: Exception,
    affected: int,
) -> tuple[str, str, int]:
    code = str(getattr(exc, "code", type(exc).__name__))
    convergence = int(code == "MODEL_CONVERGENCE_WARNING" or type(exc).__name__ == "ModelConvergenceError")
    append_failure(runtime, {
        "outer_fold": outer_fold,
        "inner_fold": inner_fold,
        "joint_candidate_id": candidate.get("joint_candidate_id", ""),
        "pipeline_id": candidate.get("pipeline_id", ""),
        "model_config_id": candidate.get("model_config_id", ""),
        "failure_scope": scope,
        "failure_stage": stage,
        "exception_type": type(exc).__name__,
        "failure_code": code,
        "failure_message": str(exc),
        "warning_category": "ConvergenceWarning" if convergence else "",
        "warning_message": str(exc) if convergence else "",
        "affected_spectrum_count": affected,
        "timestamp_utc": utc_now(),
    })
    return code, str(exc), convergence


def write_completed_candidate(
    ledger_path: Path,
    metric_path: Path,
    ledger: pd.DataFrame,
    metrics: pd.DataFrame,
    ledger_row: dict[str, Any],
    metric_rows: list[dict[str, Any]],
    joint_registry: pd.DataFrame,
    outer_fold: int,
    inner_fold: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    new_metrics = pd.concat([metrics, pd.DataFrame(metric_rows, columns=INNER_PATIENT_METRIC_COLUMNS)], ignore_index=True)
    new_ledger = pd.concat([ledger, pd.DataFrame([ledger_row], columns=INNER_FIT_LEDGER_COLUMNS)], ignore_index=True)
    validate_partition_checkpoint(new_ledger, new_metrics, joint_registry, outer_fold, inner_fold)
    # Metrics are committed first. An interruption before the ledger commit leaves
    # an explicit orphan that resume rejects instead of silently repeating a fit.
    atomic_csv(metric_path, new_metrics.loc[:, INNER_PATIENT_METRIC_COLUMNS])
    atomic_csv(ledger_path, new_ledger.loc[:, INNER_FIT_LEDGER_COLUMNS])
    return new_ledger, new_metrics


def aggregate_outer_candidates(
    checkpoint: Path,
    outer_fold: int,
    joint: pd.DataFrame,
    development_patients: set[int],
    expected_development_spectra: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ledgers, metrics = [], []
    for inner_fold in range(1, 5):
        ledger = pd.read_csv(checkpoint / f"inner_fold_{inner_fold:02d}_fit_ledger.csv", float_precision="round_trip")
        metric = pd.read_csv(checkpoint / f"inner_fold_{inner_fold:02d}_patient_metrics.csv", float_precision="round_trip")
        validate_partition_checkpoint(ledger, metric, joint, outer_fold, inner_fold)
        validate_inner_failure_consistency(checkpoint.parents[1], ledger, outer_fold, inner_fold)
        ledgers.append(ledger); metrics.append(metric)
    all_ledger = pd.concat(ledgers, ignore_index=True)
    all_metrics = pd.concat(metrics, ignore_index=True)
    rows = []
    for candidate in joint.to_dict("records"):
        candidate_id = str(candidate["joint_candidate_id"])
        fit_rows = all_ledger[all_ledger.joint_candidate_id.astype(str) == candidate_id].sort_values("inner_fold", kind="mergesort")
        patient_rows = all_metrics[all_metrics.joint_candidate_id.astype(str) == candidate_id]
        successes = int(sum(as_bool(value) and as_bool(predict) for value, predict in zip(fit_rows.fit_success, fit_rows.predict_success))) if len(fit_rows) else 0
        expected_patients = set(patient_rows.patient_id.astype(int)) == development_patients
        unique_patients = not patient_rows.patient_id.duplicated().any()
        finite_metrics = (not patient_rows.empty and np.isfinite(patient_rows[["mae_mmol_L","mse_mmol2_L2","bias_mmol_L"]].to_numpy(float)).all())
        spectra_predicted = int(pd.to_numeric(fit_rows.prediction_count, errors="coerce").fillna(0).sum())
        no_convergence = int(pd.to_numeric(fit_rows.convergence_warning_count, errors="coerce").fillna(0).sum()) == 0
        no_contract_failure = fit_rows.failure_code.fillna("").astype(str).eq("").all() if len(fit_rows) else False
        valid = bool(len(fit_rows) == 4 and set(fit_rows.inner_fold.astype(int)) == {1,2,3,4} and successes == 4 and len(patient_rows) == 28 and expected_patients and unique_patients and finite_metrics and spectra_predicted == expected_development_spectra and no_convergence and no_contract_failure)
        invalid_reasons = []
        if len(fit_rows) != 4: invalid_reasons.append("FOUR_INNER_FOLDS_NOT_COMPLETE")
        if successes != 4: invalid_reasons.append("INNER_FIT_OR_PREDICTION_FAILURE")
        if len(patient_rows) != 28 or not expected_patients or not unique_patients: invalid_reasons.append("DEVELOPMENT_PATIENT_COVERAGE_FAILURE")
        if spectra_predicted != expected_development_spectra: invalid_reasons.append("DEVELOPMENT_SPECTRUM_COVERAGE_FAILURE")
        if not finite_metrics: invalid_reasons.append("NONFINITE_OR_MISSING_METRICS")
        if not no_convergence: invalid_reasons.append("CONVERGENCE_WARNING")
        if not no_contract_failure: invalid_reasons.append("CONTRACT_OR_RUNTIME_FAILURE")
        row = {
            "outer_fold": outer_fold,
            "joint_candidate_id": candidate_id,
            "pipeline_id": candidate["pipeline_id"],
            "model_config_id": candidate["model_config_id"],
            "model_family": candidate["model_family"],
            "four_inner_folds_completed": len(fit_rows) == 4,
            "successful_inner_folds": successes,
            "failed_inner_folds": 4 - successes,
            "development_patients_with_metrics": int(patient_rows.patient_id.nunique()),
            "development_spectra_predicted": spectra_predicted,
            "candidate_valid": valid,
            "patient_balanced_mae_mmol_L": float(patient_rows.mae_mmol_L.mean()) if valid else "",
            "patient_balanced_rmse_mmol_L": float(np.sqrt(patient_rows.mse_mmol2_L2.mean())) if valid else "",
            "mean_patient_bias_mmol_L": float(patient_rows.bias_mmol_L.mean()) if valid else "",
            "preprocessing_complexity_rank": int(candidate["preprocessing_complexity_rank"]),
            "model_family_complexity_rank": int(candidate["model_family_complexity_rank"]),
            "within_family_rank": int(candidate["within_family_rank"]),
            "combined_prediction_hash": hash_strings(fit_rows.prediction_hash.astype(str).tolist()) if valid else "",
            "invalid_reason": ";".join(invalid_reasons),
        }
        rows.append(row)
    summary = pd.DataFrame(rows, columns=CANDIDATE_SUMMARY_COLUMNS)
    if len(summary) != 129 or not summary.joint_candidate_id.is_unique:
        raise PhaseAContractError("Outer candidate summary is incomplete.", "CANDIDATE_SUMMARY_FAILURE")
    atomic_csv(checkpoint / "outer_candidate_summary.csv", summary)
    return summary, all_ledger, all_metrics


def per_fold_lock_sources(root: Path, checkpoint: Path) -> tuple[Path, ...]:
    audit = root / "02_audit"
    return (
        checkpoint / "outer_predictions_unreferenced.csv",
        checkpoint / "outer_selection.json",
        checkpoint / "outer_refit_audit.json",
        root / RUNTIME_RELATIVE / "run_manifest.json",
        Path(__file__),
        root / "08_code" / "raman_preprocessing.py",
        root / "08_code" / "raman_models.py",
        *(audit / name for name in GOVERNED_SIDECARS),
    )


def validate_locked_outer_checkpoint(
    root: Path,
    outer_fold: int,
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    joint: pd.DataFrame,
) -> None:
    runtime = root / RUNTIME_RELATIVE
    checkpoint = runtime / "checkpoints" / f"outer_fold_{outer_fold:02d}"
    lock = checkpoint / "outer_prediction_lock.sha256"
    if not lock.is_file() or not verify_relative_sidecar(lock, root):
        raise PhaseAContractError("Existing outer prediction lock does not validate.", "OUTER_LOCK_MISMATCH")
    for inner_fold in range(1, 5):
        ledger_path = checkpoint / f"inner_fold_{inner_fold:02d}_fit_ledger.csv"
        metric_path = checkpoint / f"inner_fold_{inner_fold:02d}_patient_metrics.csv"
        if not ledger_path.is_file() or not metric_path.is_file():
            raise PhaseAContractError("Locked fold is missing an inner checkpoint.", "CHECKPOINT_SCHEMA_MISMATCH")
        ledger = pd.read_csv(ledger_path, float_precision="round_trip")
        metrics = pd.read_csv(metric_path, float_precision="round_trip")
        validate_partition_checkpoint(ledger, metrics, joint, outer_fold, inner_fold)
        validate_inner_failure_consistency(runtime, ledger, outer_fold, inner_fold)
    summary = pd.read_csv(checkpoint / "outer_candidate_summary.csv", float_precision="round_trip")
    if tuple(summary.columns) != CANDIDATE_SUMMARY_COLUMNS or len(summary) != 129 or not summary.joint_candidate_id.is_unique:
        raise PhaseAContractError("Locked candidate summary is malformed.", "CANDIDATE_SUMMARY_FAILURE")
    expected_identity = joint.set_index("joint_candidate_id")[["pipeline_id","model_config_id","model_family"]].astype(str)
    observed_identity = summary.set_index("joint_candidate_id")[["pipeline_id","model_config_id","model_family"]].astype(str)
    if set(observed_identity.index.astype(str)) != set(expected_identity.index.astype(str)) or not observed_identity.sort_index().equals(expected_identity.sort_index()):
        raise PhaseAContractError("Locked candidate summary does not match the frozen registry.", "CHECKPOINT_REGISTRY_MISMATCH")
    selection = json.loads((checkpoint / "outer_selection.json").read_text(encoding="utf-8"))
    ranking = selection.get("ranking", [])
    ranking_ids = [str(row.get("joint_candidate_id", "")) for row in ranking]
    if not ranking_ids or len(ranking_ids) != len(set(ranking_ids)) or not set(ranking_ids).issubset(set(joint.joint_candidate_id.astype(str))):
        raise PhaseAContractError("Locked deterministic ranking is malformed.", "SELECTION_CHECKPOINT_FAILURE")
    selected_id = str(selection.get("selected_joint_candidate_id", ""))
    selected_rank = int(selection.get("selected_rank", 0))
    if selected_rank < 1 or selected_rank > len(ranking_ids) or ranking_ids[selected_rank - 1] != selected_id:
        raise PhaseAContractError("Locked selected candidate and ranking disagree.", "SELECTION_CHECKPOINT_FAILURE")
    refit = json.loads((checkpoint / "outer_refit_audit.json").read_text(encoding="utf-8"))
    attempts = refit.get("attempts", [])
    if not attempts or str(attempts[-1].get("joint_candidate_id", "")) != selected_id or not as_bool(attempts[-1].get("development_refit_success", False)) or not as_bool(attempts[-1].get("outer_prediction_success", False)):
        raise PhaseAContractError("Locked outer-refit audit is incomplete.", "OUTER_REFIT_AUDIT_FAILURE")
    predictions = pd.read_csv(checkpoint / "outer_predictions_unreferenced.csv", float_precision="round_trip")
    fold = fold_plan(inner)[outer_fold - 1]
    expected_test = outer[outer.patient_id.isin(set(fold["outer_test_patient_ids"]))]
    if tuple(predictions.columns) != OUTER_PREDICTION_COLUMNS or len(predictions) != len(expected_test):
        raise PhaseAContractError("Locked outer prediction schema/count mismatch.", "OUTER_PREDICTION_SCHEMA_FAILURE")
    if set(predictions.spectrum_id.astype(str)) != set(expected_test.spectrum_id.astype(str)) or not predictions.spectrum_id.is_unique or not predictions.source_row.is_unique:
        raise PhaseAContractError("Locked outer prediction coverage mismatch.", "OUTER_PREDICTION_SCHEMA_FAILURE")
    if set(predictions.outer_fold.astype(int)) != {outer_fold} or set(predictions.selected_joint_candidate_id.astype(str)) != {selected_id} or not np.isfinite(predictions.prediction_glucose_mmol_L.to_numpy(float)).all():
        raise PhaseAContractError("Locked outer prediction identity/value mismatch.", "OUTER_PREDICTION_SCHEMA_FAILURE")
    state = json.loads((checkpoint / "checkpoint_state.json").read_text(encoding="utf-8"))
    if state.get("status") != "COMPLETE_AND_LOCKED" or int(state.get("outer_fold", -1)) != outer_fold or str(state.get("selected_joint_candidate_id", "")) != selected_id:
        raise PhaseAContractError("Locked checkpoint state is malformed.", "CHECKPOINT_STATE_MISMATCH")


def execute_outer_fold(root: Path, outer_fold: int, initialize: bool, resume: bool) -> None:
    """Future Step 6B execution entrypoint; never called by --plan-only."""
    global PREPROCESSING_FIT_CALL_COUNT, ESTIMATOR_FIT_CALL_COUNT, PREDICT_CALL_COUNT
    if outer_fold not in {1, 2, 3, 4, 5}:
        raise PhaseAContractError("outer_fold must be in 1..5.", "INVALID_OUTER_FOLD")
    hashes_ok, source_hashes, _ = governed_hashes(root)
    if not hashes_ok:
        raise PhaseAContractError("Governed hash failure.", "GOVERNED_HASH_FAILURE")
    if initialize:
        initialize_run(root, source_hashes)
    verify_run_identity(root, source_hashes)
    runtime = root / RUNTIME_RELATIVE
    checkpoint = runtime / "checkpoints" / f"outer_fold_{outer_fold:02d}"
    outer, inner, models, joint = manifest_inputs(root)
    lock_path = checkpoint / "outer_prediction_lock.sha256"
    if lock_path.is_file():
        validate_locked_outer_checkpoint(root, outer_fold, outer, inner, joint)
        return
    if any((checkpoint / name).exists() for name in ("outer_selection.json", "outer_refit_audit.json", "outer_predictions_unreferenced.csv")):
        raise PhaseAContractError("Partial post-selection checkpoint requires review; fallback or prediction may not be repeated.", "PARTIAL_OUTER_CHECKPOINT")
    state_path = checkpoint / "checkpoint_state.json"
    if state_path.is_file():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state.get("status") != "COMPLETE_AND_LOCKED":
            raise PhaseAContractError("Review-required checkpoint state prohibits repeated refit or prediction.", "PARTIAL_OUTER_CHECKPOINT")

    # These imports and every fit/predict path are unreachable from --plan-only.
    from raman_preprocessing import RamanPreprocessor
    from raman_models import FrozenRamanRegressor

    spectra = np.load(root / "01_raw_extracted" / "spectra.npy", allow_pickle=False, mmap_mode="r")
    axis = np.load(root / "01_raw_extracted" / "raman_axis.npy", allow_pickle=False)
    if spectra.shape != (4341, 940) or axis.shape != (940,):
        raise PhaseAContractError("Raw array dimensions differ from the frozen execution contract.", "RAW_DIMENSION_MISMATCH")
    fold = fold_plan(inner)[outer_fold - 1]
    development = set(fold["development_patient_ids"])
    test = set(fold["outer_test_patient_ids"])
    targets, provenance = load_allowed_targets(root / "01_raw_extracted" / "metadata.csv", development)
    if test.intersection(provenance["loaded_target_patient_ids"]):
        raise PhaseAContractError("Outer target isolation failure.", "OUTER_TARGET_ACCESSED")
    config_by_id = {row["model_config_id"]: row for row in models.to_dict("records")}

    for inner_item in fold["inner_folds"]:
        inner_fold = int(inner_item["inner_fold"])
        ledger_path = checkpoint / f"inner_fold_{inner_fold:02d}_fit_ledger.csv"
        metric_path = checkpoint / f"inner_fold_{inner_fold:02d}_patient_metrics.csv"
        ledger = pd.read_csv(ledger_path, float_precision="round_trip") if ledger_path.is_file() else pd.DataFrame(columns=INNER_FIT_LEDGER_COLUMNS)
        metrics = pd.read_csv(metric_path, float_precision="round_trip") if metric_path.is_file() else pd.DataFrame(columns=INNER_PATIENT_METRIC_COLUMNS)
        validate_partition_checkpoint(ledger, metrics, joint, outer_fold, inner_fold)
        validate_inner_failure_consistency(runtime, ledger, outer_fold, inner_fold)
        train_patients = set(inner_item["training_patient_ids"])
        validation_patients = set(inner_item["validation_patient_ids"])
        train_meta = outer[outer.patient_id.isin(train_patients)].sort_values("spectrum_id", kind="mergesort")
        validation_meta = outer[outer.patient_id.isin(validation_patients)].sort_values("spectrum_id", kind="mergesort")
        train_rows = train_meta.source_row.to_numpy(int)
        validation_rows = validation_meta.source_row.to_numpy(int)
        X_train = np.asarray(spectra[train_rows], dtype=np.float64)
        X_validation = np.asarray(spectra[validation_rows], dtype=np.float64)
        train_ids = train_meta.spectrum_id.to_numpy(str)
        validation_ids = validation_meta.spectrum_id.to_numpy(str)
        train_patient_rows = train_meta.patient_id.to_numpy(int)
        y_train = np.array([targets[sid] for sid in train_ids], dtype=np.float64)
        y_validation = np.array([targets[sid] for sid in validation_ids], dtype=np.float64)
        completed = set(ledger.joint_candidate_id.astype(str))

        for pipeline in PIPELINES:
            pending = joint[(joint.pipeline_id == pipeline) & (~joint.joint_candidate_id.isin(completed))]
            if pending.empty:
                continue
            preprocessing_stage = "PREPROCESSING_FIT"
            try:
                pre = RamanPreprocessor(pipeline, axis, "INNER_TRAIN", outer_fold, inner_fold)
                PREPROCESSING_FIT_CALL_COUNT += 1
                pre.fit(X_train, train_ids, train_patient_rows)
                preprocessing_stage = "PREPROCESSING_TRANSFORM"
                transformed_train = pre.transform(X_train)
                transformed_validation = pre.transform(X_validation)
            except Exception as exc:
                for candidate in pending.to_dict("records"):
                    started_utc = completed_utc = utc_now()
                    code, message, convergence = exception_failure(
                        runtime, outer_fold=outer_fold, inner_fold=inner_fold,
                        candidate=candidate, scope="INNER_CANDIDATE", stage=preprocessing_stage,
                        exc=exc, affected=len(validation_ids),
                    )
                    ledger_row = {column: "" for column in INNER_FIT_LEDGER_COLUMNS}
                    ledger_row.update({
                        "outer_fold": outer_fold, "inner_fold": inner_fold,
                        "joint_candidate_id": candidate["joint_candidate_id"], "pipeline_id": pipeline,
                        "model_config_id": candidate["model_config_id"], "model_family": candidate["model_family"],
                        "training_patient_count": 21, "validation_patient_count": 7,
                        "training_spectrum_count": len(train_ids), "validation_spectrum_count": len(validation_ids),
                        "training_spectrum_id_hash": hash_strings(train_ids), "validation_spectrum_id_hash": hash_strings(validation_ids),
                        "preprocessing_state_hash": "", "model_state_hash": "", "fit_success": False,
                        "predict_success": False, "prediction_count": 0, "prediction_hash": "",
                        "warning_count": convergence, "convergence_warning_count": convergence,
                        "zero_variance_feature_count": "", "svr_fit_status": "",
                        "failure_code": code, "failure_message": message,
                        "started_at_utc": started_utc, "completed_at_utc": completed_utc, "elapsed_seconds": 0.0,
                    })
                    ledger, metrics = write_completed_candidate(
                        ledger_path, metric_path, ledger, metrics, ledger_row, [], joint, outer_fold, inner_fold
                    )
                continue

            for candidate in pending.to_dict("records"):
                started = time.perf_counter(); started_utc = utc_now()
                failure_code = failure_message = ""
                fit_success = predict_success = False
                prediction = np.array([], dtype=np.float64)
                model_state = ""; warnings_count = convergence_count = zero_count = 0; svr_status = ""
                try:
                    model = FrozenRamanRegressor(config_by_id[candidate["model_config_id"]], "INNER_TRAIN", outer_fold, inner_fold)
                    ESTIMATOR_FIT_CALL_COUNT += 1
                    with threadpool_limits(limits=1):
                        model.fit(transformed_train, y_train, train_ids, train_patient_rows)
                    fit_success = True
                    model_state = model.complete_model_state_hash
                    warnings_count = len(model.warning_messages)
                    zero_count = model.zero_variance_feature_count
                    svr_status = model.svr_fit_status
                    for warning in model.warning_messages:
                        append_failure(runtime, {
                            "outer_fold": outer_fold, "inner_fold": inner_fold,
                            "joint_candidate_id": candidate["joint_candidate_id"], "pipeline_id": pipeline,
                            "model_config_id": candidate["model_config_id"], "failure_scope": "INNER_CANDIDATE",
                            "failure_stage": "ESTIMATOR_WARNING", "exception_type": "",
                            "failure_code": "", "failure_message": "",
                            "warning_category": warning.category.__name__, "warning_message": str(warning.message),
                            "affected_spectrum_count": len(train_ids), "timestamp_utc": utc_now(),
                        })
                    PREDICT_CALL_COUNT += 1
                    with threadpool_limits(limits=1):
                        prediction = model.predict(transformed_validation)
                    predict_success = True
                except Exception as exc:
                    stage = "ESTIMATOR_PREDICT" if fit_success else "ESTIMATOR_FIT"
                    failure_code, failure_message, convergence_count = exception_failure(
                        runtime, outer_fold=outer_fold, inner_fold=inner_fold,
                        candidate=candidate, scope="INNER_CANDIDATE", stage=stage,
                        exc=exc, affected=len(validation_ids) if fit_success else len(train_ids),
                    )
                    warnings_count += convergence_count
                prediction_hash = hash_array(prediction) if predict_success else ""
                completed_utc = utc_now(); elapsed = time.perf_counter() - started
                metric_rows = []
                if predict_success:
                    for patient in sorted(validation_patients):
                        mask = validation_meta.patient_id.to_numpy(int) == patient
                        pred = prediction[mask]; ref = y_validation[mask]
                        metric_rows.append({"outer_fold":outer_fold,"inner_fold":inner_fold,"joint_candidate_id":candidate["joint_candidate_id"],"pipeline_id":pipeline,"model_config_id":candidate["model_config_id"],"model_family":candidate["model_family"],"patient_id":patient,"spectrum_count":int(mask.sum()),"mae_mmol_L":float(np.mean(np.abs(pred-ref))),"mse_mmol2_L2":float(np.mean((pred-ref)**2)),"bias_mmol_L":float(np.mean(pred-ref)),"prediction_hash":hash_array(pred),"reference_hash":hash_array(ref)})
                ledger_row = {column: "" for column in INNER_FIT_LEDGER_COLUMNS}
                ledger_row.update({
                    "outer_fold": outer_fold, "inner_fold": inner_fold,
                    "joint_candidate_id": candidate["joint_candidate_id"], "pipeline_id": pipeline,
                    "model_config_id": candidate["model_config_id"], "model_family": candidate["model_family"],
                    "training_patient_count": 21, "validation_patient_count": 7,
                    "training_spectrum_count": len(train_ids), "validation_spectrum_count": len(validation_ids),
                    "training_spectrum_id_hash": hash_strings(train_ids), "validation_spectrum_id_hash": hash_strings(validation_ids),
                    "preprocessing_state_hash": pre.shared_state_hash, "model_state_hash": model_state,
                    "fit_success": fit_success, "predict_success": predict_success,
                    "prediction_count": len(prediction) if predict_success else 0,
                    "prediction_hash": prediction_hash, "warning_count": warnings_count,
                    "convergence_warning_count": convergence_count,
                    "zero_variance_feature_count": zero_count if fit_success else "", "svr_fit_status": svr_status,
                    "failure_code": failure_code, "failure_message": failure_message,
                    "started_at_utc": started_utc, "completed_at_utc": completed_utc, "elapsed_seconds": elapsed,
                })
                ledger, metrics = write_completed_candidate(
                    ledger_path, metric_path, ledger, metrics, ledger_row, metric_rows,
                    joint, outer_fold, inner_fold,
                )
            del transformed_train, transformed_validation, pre
        del X_train, X_validation, y_train, y_validation

    development_meta = outer[outer.patient_id.isin(development)]
    summary, _, _ = aggregate_outer_candidates(
        checkpoint, outer_fold, joint, development, len(development_meta)
    )
    ranking = select_ranked_candidates(summary)
    if ranking.empty:
        atomic_text(checkpoint / "checkpoint_state.json", json.dumps({
            "outer_fold": outer_fold, "status": "REVIEW_REQUIRED",
            "reason": "NO_VALID_INNER_CANDIDATE", "target_provenance": provenance,
            "updated_at_utc": utc_now(),
        }, indent=2, sort_keys=True) + "\n")
        raise PhaseAContractError("No valid candidate is available for outer refit.", "NO_VALID_CANDIDATE")

    development_meta = development_meta.sort_values("spectrum_id", kind="mergesort")
    development_rows = development_meta.source_row.to_numpy(int)
    X_development = np.asarray(spectra[development_rows], dtype=np.float64)
    development_ids = development_meta.spectrum_id.to_numpy(str)
    development_patient_rows = development_meta.patient_id.to_numpy(int)
    y_development = np.array([targets[sid] for sid in development_ids], dtype=np.float64)
    attempts: list[dict[str, Any]] = []
    selected: dict[str, Any] | None = None
    selected_pre = selected_model = None
    for ranked in ranking.to_dict("records"):
        attempt_rank = int(ranked["selection_rank"])
        attempt = {
            "outer_fold": outer_fold, "attempt_rank": attempt_rank,
            "joint_candidate_id": ranked["joint_candidate_id"], "pipeline_id": ranked["pipeline_id"],
            "model_config_id": ranked["model_config_id"], "development_refit_success": False,
            "outer_prediction_success": False, "preprocessing_state_hash": "", "model_state_hash": "",
            "failure_code": "", "failure_message": "",
        }
        try:
            pre = RamanPreprocessor(ranked["pipeline_id"], axis, "OUTER_DEVELOPMENT_REFIT", outer_fold, None)
            PREPROCESSING_FIT_CALL_COUNT += 1
            pre.fit(X_development, development_ids, development_patient_rows)
            transformed_development = pre.transform(X_development)
            model = FrozenRamanRegressor(config_by_id[ranked["model_config_id"]], "OUTER_DEVELOPMENT_REFIT", outer_fold, None)
            ESTIMATOR_FIT_CALL_COUNT += 1
            with threadpool_limits(limits=1):
                model.fit(transformed_development, y_development, development_ids, development_patient_rows)
            attempt.update({
                "development_refit_success": True,
                "preprocessing_state_hash": pre.shared_state_hash,
                "model_state_hash": model.complete_model_state_hash,
            })
            attempts.append(attempt)
            atomic_text(checkpoint / "outer_refit_audit.json", json.dumps({
                "outer_fold": outer_fold, "target_provenance": provenance,
                "status": "DEVELOPMENT_REFIT_COMPLETE", "attempts": attempts,
            }, indent=2, sort_keys=True) + "\n")
            selected = ranked; selected_pre = pre; selected_model = model
            del transformed_development
            break
        except Exception as exc:
            code, message, _ = exception_failure(
                runtime, outer_fold=outer_fold, inner_fold="",
                candidate=ranked, scope="OUTER_DEVELOPMENT_REFIT", stage="DEVELOPMENT_ONLY_REFIT",
                exc=exc, affected=len(development_ids),
            )
            attempt.update({"failure_code": code, "failure_message": message})
            attempts.append(attempt)
            atomic_text(checkpoint / "outer_refit_audit.json", json.dumps({
                "outer_fold": outer_fold, "target_provenance": provenance,
                "status": "DEVELOPMENT_REFIT_FALLBACK_PENDING", "attempts": attempts,
            }, indent=2, sort_keys=True) + "\n")
    del X_development, y_development
    if selected is None or selected_pre is None or selected_model is None:
        atomic_text(checkpoint / "outer_refit_audit.json", json.dumps({"outer_fold": outer_fold, "target_provenance": provenance, "attempts": attempts}, indent=2, sort_keys=True) + "\n")
        atomic_text(checkpoint / "checkpoint_state.json", json.dumps({"outer_fold": outer_fold, "status": "REVIEW_REQUIRED", "reason": "ALL_DEVELOPMENT_REFITS_FAILED", "updated_at_utc": utc_now()}, indent=2, sort_keys=True) + "\n")
        raise PhaseAContractError("All valid candidates failed development-only refitting.", "OUTER_REFIT_FAILURE")

    selection_document = {
        "outer_fold": outer_fold,
        "selection_tolerance": 1e-12,
        "ranking": json_records(ranking),
        "selected_rank": int(selected["selection_rank"]),
        "selected_joint_candidate_id": selected["joint_candidate_id"],
        "selected_pipeline_id": selected["pipeline_id"],
        "selected_model_config_id": selected["model_config_id"],
        "fallback_attempt_count": len(attempts),
    }
    audit_document = {"outer_fold": outer_fold, "target_provenance": provenance, "attempts": attempts}
    atomic_text(checkpoint / "outer_selection.json", json.dumps(selection_document, indent=2, sort_keys=True) + "\n")
    atomic_text(checkpoint / "outer_refit_audit.json", json.dumps(audit_document, indent=2, sort_keys=True) + "\n")

    test_meta = outer[outer.patient_id.isin(test)].sort_values(
        ["patient_id", "analysis_day", "timestamp_raw", "source_row"], kind="mergesort"
    )
    try:
        # Outer-test spectra are materialized only after a development-only refit succeeds.
        X_test = np.asarray(spectra[test_meta.source_row.to_numpy(int)], dtype=np.float64)
        transformed_test = selected_pre.transform(X_test)
        PREDICT_CALL_COUNT += 1
        with threadpool_limits(limits=1):
            predictions = selected_model.predict(transformed_test)
    except Exception as exc:
        code, message, _ = exception_failure(
            runtime, outer_fold=outer_fold, inner_fold="", candidate=selected,
            scope="OUTER_PREDICTION", stage="OUTER_TRANSFORM_OR_PREDICT",
            exc=exc, affected=len(test_meta),
        )
        attempts[-1].update({"failure_code": code, "failure_message": message, "outer_prediction_success": False})
        atomic_text(checkpoint / "outer_refit_audit.json", json.dumps({"outer_fold": outer_fold, "target_provenance": provenance, "attempts": attempts}, indent=2, sort_keys=True) + "\n")
        atomic_text(checkpoint / "checkpoint_state.json", json.dumps({"outer_fold": outer_fold, "status": "REVIEW_REQUIRED", "reason": "OUTER_PREDICTION_FAILURE_NO_FALLBACK", "updated_at_utc": utc_now()}, indent=2, sort_keys=True) + "\n")
        raise PhaseAContractError("Outer transformation or prediction failed; fallback is prohibited.", "OUTER_PREDICTION_FAILURE")

    attempts[-1]["outer_prediction_success"] = True
    atomic_text(checkpoint / "outer_refit_audit.json", json.dumps({"outer_fold": outer_fold, "target_provenance": provenance, "attempts": attempts}, indent=2, sort_keys=True) + "\n")
    prediction_frame = pd.DataFrame({
        "spectrum_id": test_meta.spectrum_id.astype(str).to_numpy(),
        "source_row": test_meta.source_row.astype(int).to_numpy(),
        "patient_id": test_meta.patient_id.astype(int).to_numpy(),
        "outer_fold": outer_fold,
        "selected_joint_candidate_id": selected["joint_candidate_id"],
        "selected_pipeline_id": selected["pipeline_id"],
        "selected_model_config_id": selected["model_config_id"],
        "prediction_glucose_mmol_L": predictions,
        "prediction_order": np.arange(1, len(predictions) + 1, dtype=int),
        "preprocessing_state_hash": selected_pre.shared_state_hash,
        "model_state_hash": selected_model.complete_model_state_hash,
    }, columns=OUTER_PREDICTION_COLUMNS)
    if len(prediction_frame) != len(test_meta) or not prediction_frame.spectrum_id.is_unique or not np.isfinite(predictions).all():
        raise PhaseAContractError("Outer prediction output failed structural validation.", "OUTER_PREDICTION_SCHEMA_FAILURE")
    prediction_path = checkpoint / "outer_predictions_unreferenced.csv"
    atomic_csv(prediction_path, prediction_frame)
    write_relative_sidecar(lock_path, per_fold_lock_sources(root, checkpoint), root)
    atomic_text(checkpoint / "checkpoint_state.json", json.dumps({
        "outer_fold": outer_fold, "status": "COMPLETE_AND_LOCKED",
        "inner_folds_completed": 4, "target_provenance": provenance,
        "selected_joint_candidate_id": selected["joint_candidate_id"],
        "outer_prediction_count": len(prediction_frame),
        "outer_prediction_lock_sha256": sha256(lock_path), "completed_at_utc": utc_now(),
    }, indent=2, sort_keys=True) + "\n")


def finalize_phase_a(root: Path) -> None:
    hashes_ok, source_hashes, _ = governed_hashes(root)
    if not hashes_ok:
        raise PhaseAContractError("Governed hash failure.", "GOVERNED_HASH_FAILURE")
    verify_run_identity(root, source_hashes)
    runtime = root / RUNTIME_RELATIVE
    final_lock_manifest = runtime / "outer_prediction_lock_manifest.json"
    if final_lock_manifest.exists():
        raise PhaseAContractError("Final Phase-A outputs are already locked and may not be overwritten.", "FINAL_OUTPUT_ALREADY_LOCKED")

    all_ledgers, all_metrics, all_summaries, all_predictions = [], [], [], []
    selected_rows, refit_rows = [], []
    outer_manifest, inner_manifest, _, joint_registry = manifest_inputs(root)
    for outer_fold in range(1, 6):
        checkpoint = runtime / "checkpoints" / f"outer_fold_{outer_fold:02d}"
        validate_locked_outer_checkpoint(root, outer_fold, outer_manifest, inner_manifest, joint_registry)
        lock = checkpoint / "outer_prediction_lock.sha256"
        if not lock.is_file() or not verify_relative_sidecar(lock, root):
            raise PhaseAContractError("Finalize requires five valid locked outer folds.", "INCOMPLETE_PHASE_A")
        state = json.loads((checkpoint / "checkpoint_state.json").read_text(encoding="utf-8"))
        if state.get("status") != "COMPLETE_AND_LOCKED" or int(state.get("outer_fold", -1)) != outer_fold:
            raise PhaseAContractError("Checkpoint state does not confirm a locked fold.", "CHECKPOINT_STATE_MISMATCH")
        fold_ledgers, fold_metrics = [], []
        for inner_fold in range(1, 5):
            ledger = pd.read_csv(checkpoint / f"inner_fold_{inner_fold:02d}_fit_ledger.csv", float_precision="round_trip")
            metrics = pd.read_csv(checkpoint / f"inner_fold_{inner_fold:02d}_patient_metrics.csv", float_precision="round_trip")
            validate_partition_checkpoint(ledger, metrics, joint_registry, outer_fold, inner_fold)
            validate_inner_failure_consistency(runtime, ledger, outer_fold, inner_fold)
            fold_ledgers.append(ledger); fold_metrics.append(metrics)
        all_ledgers.extend(fold_ledgers); all_metrics.extend(fold_metrics)
        summary = pd.read_csv(checkpoint / "outer_candidate_summary.csv", float_precision="round_trip")
        if tuple(summary.columns) != CANDIDATE_SUMMARY_COLUMNS or len(summary) != 129:
            raise PhaseAContractError("Candidate summary schema or count mismatch.", "CANDIDATE_SUMMARY_FAILURE")
        all_summaries.append(summary)
        selection = json.loads((checkpoint / "outer_selection.json").read_text(encoding="utf-8"))
        selected_rows.append({
            "outer_fold": outer_fold,
            "selection_rank": selection["selected_rank"],
            "joint_candidate_id": selection["selected_joint_candidate_id"],
            "pipeline_id": selection["selected_pipeline_id"],
            "model_config_id": selection["selected_model_config_id"],
            "model_family": summary.loc[summary.joint_candidate_id == selection["selected_joint_candidate_id"], "model_family"].iloc[0],
            "selected_after_development_refit": True,
            "fallback_reason": "" if int(selection["selected_rank"]) == 1 else "EARLIER_INNER_RANKED_DEVELOPMENT_REFIT_FAILURE",
        })
        refit = json.loads((checkpoint / "outer_refit_audit.json").read_text(encoding="utf-8"))
        for attempt in refit["attempts"]:
            refit_rows.append({column: attempt.get(column, "") for column in OUTER_REFIT_COLUMNS})
        predictions = pd.read_csv(checkpoint / "outer_predictions_unreferenced.csv", float_precision="round_trip")
        if tuple(predictions.columns) != OUTER_PREDICTION_COLUMNS or set(predictions.outer_fold.astype(int)) != {outer_fold}:
            raise PhaseAContractError("Per-fold prediction schema or identity mismatch.", "OUTER_PREDICTION_SCHEMA_FAILURE")
        all_predictions.append(predictions)

    fit_ledger = pd.concat(all_ledgers, ignore_index=True).sort_values(list(CHECKPOINT_KEY), kind="mergesort")
    patient_metrics = pd.concat(all_metrics, ignore_index=True).sort_values(["outer_fold","inner_fold","joint_candidate_id","patient_id"], kind="mergesort")
    candidate_summary = pd.concat(all_summaries, ignore_index=True).sort_values(["outer_fold","joint_candidate_id"], kind="mergesort")
    selected_frame = pd.DataFrame(selected_rows, columns=OUTER_SELECTED_COLUMNS).sort_values("outer_fold", kind="mergesort")
    refit_frame = pd.DataFrame(refit_rows, columns=OUTER_REFIT_COLUMNS).sort_values(["outer_fold","attempt_rank"], kind="mergesort")
    predictions = pd.concat(all_predictions, ignore_index=True).sort_values("source_row", kind="mergesort")
    if len(fit_ledger) != 2580 or fit_ledger[list(CHECKPOINT_KEY)].duplicated().any():
        raise PhaseAContractError("Final inner ledger does not contain 2580 unique completed fits.", "FINAL_LEDGER_FAILURE")
    if len(candidate_summary) != 645 or candidate_summary[["outer_fold","joint_candidate_id"]].duplicated().any():
        raise PhaseAContractError("Final candidate summary does not contain 645 unique rows.", "FINAL_SUMMARY_FAILURE")
    if len(predictions) != 4341 or not predictions.spectrum_id.is_unique or not predictions.source_row.is_unique:
        raise PhaseAContractError("Final prediction coverage is not exactly 4341 unique spectra.", "FINAL_PREDICTION_COVERAGE_FAILURE")
    if tuple(predictions.columns) != OUTER_PREDICTION_COLUMNS or not np.isfinite(predictions.prediction_glucose_mmol_L.to_numpy(float)).all():
        raise PhaseAContractError("Final prediction-only output is malformed.", "FINAL_PREDICTION_SCHEMA_FAILURE")

    atomic_csv(runtime / "inner_fit_ledger.csv", fit_ledger.loc[:, INNER_FIT_LEDGER_COLUMNS])
    atomic_csv(runtime / "inner_patient_metrics.csv", patient_metrics.loc[:, INNER_PATIENT_METRIC_COLUMNS])
    atomic_csv(runtime / "inner_candidate_summary.csv", candidate_summary.loc[:, CANDIDATE_SUMMARY_COLUMNS])
    atomic_csv(runtime / "outer_selected_configurations.csv", selected_frame)
    atomic_csv(runtime / "outer_refit_audit.csv", refit_frame)
    atomic_csv(runtime / "outer_test_predictions_locked.csv", predictions.loc[:, OUTER_PREDICTION_COLUMNS])

    audit = root / "02_audit"
    lock_sources = (
        runtime / "outer_test_predictions_locked.csv",
        runtime / "outer_selected_configurations.csv",
        runtime / "outer_refit_audit.csv",
        runtime / "inner_candidate_summary.csv",
        runtime / "inner_fit_ledger.csv",
        runtime / "inner_patient_metrics.csv",
        runtime / "inner_failure_log.csv",
        Path(__file__),
        root / "08_code" / "raman_preprocessing.py",
        root / "08_code" / "raman_models.py",
        *(audit / name for name in GOVERNED_SIDECARS),
    )
    lock_document = {
        "protocol_version": PROTOCOL_VERSION,
        "created_at_utc": utc_now(),
        "outer_fold_locks": {
            str(fold): sha256(runtime / "checkpoints" / f"outer_fold_{fold:02d}" / "outer_prediction_lock.sha256")
            for fold in range(1, 6)
        },
        "hashes": {source.relative_to(root).as_posix(): sha256(source) for source in lock_sources},
        "reference_glucose_included": False,
        "outer_metrics_calculated": False,
    }
    atomic_text(final_lock_manifest, json.dumps(lock_document, indent=2, sort_keys=True) + "\n")
    report = """# Phase-A Nested-CV Execution Report

Five participant-disjoint outer folds completed and were locked independently before consolidation. The final output contains one prediction-only row for each of 4,341 spectra. No outer-test reference glucose was loaded, merged, summarized, or used to calculate performance in Phase A.

Candidate selection used only inner validation results from each outer-development set. Any fallback was based only on the frozen inner ranking and development-only refit success. The consolidated prediction file and all selection, refit, inner-ledger, patient-metric, failure-log, implementation, and governed-sidecar inputs are sealed in `outer_prediction_lock_manifest.json`.
"""
    atomic_text(runtime / "phase_a_execution_report.md", report)
    phase_sources = tuple(
        runtime / name for name in RUNTIME_TOP_FILES
        if name != "phase_a_hashes.sha256" and (runtime / name).is_file()
    )
    write_relative_sidecar(runtime / "phase_a_hashes.sha256", phase_sources, root)


def dry_validate_runtime(root: Path) -> None:
    runtime = root / RUNTIME_RELATIVE
    if not runtime.is_dir():
        raise PhaseAContractError("No Phase-A runtime outputs exist for dry validation.", "MISSING_RUNTIME_OUTPUT")
    hashes_ok, source_hashes, _ = governed_hashes(root)
    if not hashes_ok:
        raise PhaseAContractError("Governed hash failure.", "GOVERNED_HASH_FAILURE")
    verify_run_identity(root, source_hashes)
    outer_manifest, inner_manifest, _, joint_registry = manifest_inputs(root)
    for fold in range(1, 6):
        checkpoint = runtime / "checkpoints" / f"outer_fold_{fold:02d}"
        lock = checkpoint / "outer_prediction_lock.sha256"
        if not lock.is_file() or not verify_relative_sidecar(lock, root):
            raise PhaseAContractError(f"Outer fold {fold} lock is absent or invalid.", "OUTER_LOCK_MISMATCH")
        validate_locked_outer_checkpoint(root, fold, outer_manifest, inner_manifest, joint_registry)
    phase_hashes = runtime / "phase_a_hashes.sha256"
    if not phase_hashes.is_file() or not verify_relative_sidecar(phase_hashes, root):
        raise PhaseAContractError("Final Phase-A hash sidecar is absent or invalid.", "FINAL_HASH_MISMATCH")
    predictions = pd.read_csv(runtime / "outer_test_predictions_locked.csv", float_precision="round_trip")
    if tuple(predictions.columns) != OUTER_PREDICTION_COLUMNS or len(predictions) != 4341 or not predictions.spectrum_id.is_unique:
        raise PhaseAContractError("Final prediction output failed dry validation.", "FINAL_PREDICTION_COVERAGE_FAILURE")
    lock_document = json.loads((runtime / "outer_prediction_lock_manifest.json").read_text(encoding="utf-8"))
    for relative, expected in lock_document.get("hashes", {}).items():
        path = root / Path(relative)
        if not path.is_file() or sha256(path) != expected:
            raise PhaseAContractError(f"Final lock mismatch: {relative}", "FINAL_LOCK_MISMATCH")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--plan-only", action="store_true")
    modes.add_argument("--outer-fold", type=int, choices=range(1, 6))
    modes.add_argument("--finalize", action="store_true")
    modes.add_argument("--dry-validate", action="store_true")
    start = parser.add_mutually_exclusive_group()
    start.add_argument("--resume", action="store_true")
    start.add_argument("--initialize", action="store_true")
    args = parser.parse_args()
    root = locate_root(Path(__file__).resolve().parent)
    audit = root / "02_audit"
    output_paths = (
        audit / "nested_cv_execution_preflight_report.md",
        audit / "nested_cv_execution_plan.json",
        audit / "nested_cv_execution_preflight_checks.csv",
        audit / "nested_cv_execution_preflight_hashes.sha256",
    )
    print("Software versions:")
    print(f"  Python: {platform.python_version()} ({sys.executable})")
    print(f"  numpy: {np.__version__}")
    print(f"  pandas: {pd.__version__}")
    print(f"  scipy: {scipy.__version__}")
    print(f"  scikit-learn: {sklearn.__version__}")
    print("Effective thread policy:")
    for name in THREAD_VARIABLES:
        print(f"  {name}={os.environ[name]}")
    print("  threadpool_limits=1")
    print(f"  effective_threadpools={json.dumps(threadpool_info(), default=str, sort_keys=True)}")
    try:
        if args.plan_only:
            if args.resume or args.initialize:
                raise PhaseAContractError("--plan-only cannot use --resume or --initialize.", "INVALID_MODE_COMBINATION")
            existing = [path for path in output_paths if path.exists()]
            if existing:
                raise FileExistsError("Refusing to overwrite existing Step 6A preflight output(s).")
            immutable_paths = (
                [path for path in (root / "00_source").rglob("*") if path.is_file()]
                + [path for path in (root / "01_raw_extracted").rglob("*") if path.is_file()]
                + [path for path in audit.rglob("*") if path.is_file() and path not in output_paths]
                + [path for path in (root / "08_code").rglob("*") if path.is_file() and path != Path(__file__) and "__pycache__" not in path.parts]
            )
            immutable_before = {str(path): sha256(path) for path in immutable_paths}
            plan, checks, report, hash_sources = build_preflight(root)
            if not checks.status.eq("PASS").all():
                raise PhaseAContractError("One or more preflight checks failed.", "PREFLIGHT_FAILURE")
            atomic_text(output_paths[0], report)
            atomic_text(output_paths[1], json.dumps(plan, indent=2, sort_keys=True, default=str) + "\n")
            atomic_csv(output_paths[2], checks)
            write_sidecar(output_paths[3], hash_sources)
            reloaded_checks = pd.read_csv(output_paths[2], float_precision="round_trip")
            reloaded_plan = json.loads(output_paths[1].read_text(encoding="utf-8"))
            saved_hashes = read_sidecar(output_paths[3])
            immutable_after = {str(path): sha256(path) for path in immutable_paths}
            expected_workload = {
                "candidate_summary_rows":645,"final_outer_prediction_rows":4341,"final_refits":5,
                "fits_per_inner_fold":129,"fits_per_outer_fold":516,
                "maximum_inner_patient_metric_rows":18060,"total_estimator_fits":2585,"total_inner_fits":2580,
            }
            status_by_name = dict(zip(reloaded_checks.check_name, reloaded_checks.status))
            validation = {
                "all_governed_hashes_match": all(passed for _, passed in governed_hashes(root)[2]),
                "execution_script_imports_fresh": status_by_name.get("execution_script_imports_fresh") == "PASS",
                "plan_only_completed": True,
                "all_preflight_checks_pass": reloaded_checks.status.eq("PASS").all(),
                "plan_json_valid": all(key in reloaded_plan for key in ("protocol_version","source_hashes","fold_membership","checkpoint_design","output_schemas","runtime_output_root")),
                "expected_counts_exact": reloaded_plan.get("workload") == expected_workload,
                "target_isolation_helper_has_no_unrestricted_path": status_by_name.get("no_unrestricted_target_loading_code_path") == "PASS" and status_by_name.get("disallowed_target_value_never_parsed") == "PASS",
                "outer_prediction_schema_is_reference_free": status_by_name.get("outer_prediction_schema_has_no_target_reference_or_error") == "PASS",
                "checkpoint_key_exact_and_unique": status_by_name.get("checkpoint_key") == "PASS" and status_by_name.get("resume_refuses_duplicate_completed_key") == "PASS",
                "resume_refuses_registry_or_code_hash_mismatch": status_by_name.get("resume_refuses_registry_hash_mismatch") == "PASS" and status_by_name.get("resume_refuses_code_hash_mismatch") == "PASS",
                "initialize_refuses_nonempty_result_directory": status_by_name.get("initialize_refuses_nonempty_directory") == "PASS",
                "runtime_root_not_created": not (root / RUNTIME_RELATIVE).exists(),
                "no_preprocessing_fit": PREPROCESSING_FIT_CALL_COUNT == 0,
                "no_estimator_fit": ESTIMATOR_FIT_CALL_COUNT == 0,
                "no_prediction": PREDICT_CALL_COUNT == 0,
                "existing_governed_files_unchanged": immutable_before == immutable_after,
                "all_four_preflight_hashes_match": len(saved_hashes) == 4 and all(saved_hashes.get(path.name) == sha256(path) for path in hash_sources),
            }
            print("\nGoverned hash checks:")
            for name, passed in governed_hashes(root)[2]:
                print(f"  {name}: {passed}")
            print("\nFold structure: 5 outer folds; 4 inner folds each; 7 test/28 development patients; 21 training/7 validation patients per inner fold.")
            print("Candidate counts: 33 model configurations; 129 joint candidates; 4 preprocessing candidates.")
            print("Expected workload: 129 fits/inner fold; 516/outer fold; 2580 inner fits; 5 final refits; 2585 total estimator fits.")
            print("Checkpoint design: atomic immutable rows keyed by outer_fold, inner_fold, joint_candidate_id; registry/code/protocol identity required for resume.")
            print(f"Target-isolation validation: {status_by_name.get('development_only_target_loader') == 'PASS' and status_by_name.get('disallowed_target_value_never_parsed') == 'PASS'}")
            print(f"Prediction-lock schema validation: {status_by_name.get('outer_test_predictions_schema_exact') == 'PASS' and status_by_name.get('prediction_lock_code_paths_present') == 'PASS'}")
            print("\nAll preflight checks:")
            print(reloaded_checks.to_string(index=False))
            print("\nOutput validation:")
            for name, passed in validation.items():
                print(f"  {name}: {passed}")
            print("\nOutput paths:")
            for path in output_paths:
                print(f"  {path} ({path.stat().st_size} bytes)")
            print("\nSHA-256 hashes:")
            for path in hash_sources:
                print(f"  {path.relative_to(root).as_posix()}: {sha256(path)}")
            if not all(validation.values()):
                print("STAGE 3 STEP 6A RESULT: REVIEW REQUIRED")
                return 1
            print("Warnings or unexpected findings: None. Plan-only structural validation completed; no preprocessing fit, estimator fit, prediction, selection, outer metric, or runtime modelling directory was created.")
            print("STAGE 3 STEP 6A RESULT: PASSED")
            return 0
        if args.outer_fold:
            if not (args.resume or args.initialize):
                raise PhaseAContractError("--outer-fold requires --resume or --initialize.", "MISSING_START_MODE")
            execute_outer_fold(root, args.outer_fold, args.initialize, args.resume)
            return 0
        if args.finalize:
            if args.resume or args.initialize:
                raise PhaseAContractError("--finalize cannot use --resume or --initialize.", "INVALID_MODE_COMBINATION")
            finalize_phase_a(root)
            return 0
        if args.dry_validate:
            if args.resume or args.initialize:
                raise PhaseAContractError("--dry-validate cannot use --resume or --initialize.", "INVALID_MODE_COMBINATION")
            dry_validate_runtime(root)
            return 0
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print("STAGE 3 STEP 6A RESULT: REVIEW REQUIRED")
        return 1
    return 1


if __name__ == "__main__": sys.exit(main())
