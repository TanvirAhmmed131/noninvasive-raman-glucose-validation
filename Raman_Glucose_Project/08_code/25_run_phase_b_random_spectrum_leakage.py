"""Run the governed Phase B random-spectrum leakage stress test.

Only ``--preflight`` is authorized in the step that creates this engine. Future
execution is explicit and fold-specific through ``--outer-fold``; ``--resume``
may continue only a hash-identical, structurally valid fold checkpoint.

Intentional random spectrum-level subject-leakage stress test. Not a valid
estimate of unseen-patient generalization.
"""

from __future__ import annotations

import os


THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)
for _thread_variable in THREAD_VARIABLES:
    os.environ[_thread_variable] = "1"

import argparse
import ast
import csv
import hashlib
import importlib
import importlib.util
import inspect
import json
import platform
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import numpy as np
import pandas as pd
import scipy
import sklearn
from threadpoolctl import threadpool_info, threadpool_limits


sys.dont_write_bytecode = True


REQUIRED_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. "
    "Not a valid estimate of unseen-patient generalization."
)
ENGINE_VERSION = "1.0"
PREFLIGHT_VERSION = "2.0"
EXPECTED_SPECTRA = 4341
EXPECTED_PATIENTS = 35
EXPECTED_VARIABLES = 940
OUTER_FOLDS = 5
INNER_FOLDS = 4
TIE_TOLERANCE = 1e-12

PHASE_B_RELATIVE = Path("05_modeling") / "phase_b_random_spectrum_leakage"
RUNTIME_RELATIVE = PHASE_B_RELATIVE / "runtime"
PREFLIGHT_RELATIVE = PHASE_B_RELATIVE / "phase_b_execution_preflight_v2.json"

EXPECTED_HASHES = {
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md": "10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8",
    "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv": "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0",
    "05_modeling/phase_b_random_spectrum_leakage/inner_spectrum_fold_manifest.csv": "a7b7ee17d530c01f3910ab6a32008013cb2e2f4c6c802ab2256a37c120a063e4",
    "05_modeling/phase_b_random_spectrum_leakage/split_balance_report.md": "94868578917ecd949e904fcd6be585cc7c23f48d95cd73adc0e84fac129e356e",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_audit.json": "33143279ee8e8fcb01c10a924c55752ce3aeb9810bcb3992e97da45e7961d407",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256": "7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4",
    "02_audit/preprocessing_candidate_registry.csv": "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba",
    "02_audit/model_candidate_registry.csv": "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15",
    "02_audit/joint_preprocessing_model_registry.csv": "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd",
    "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
    "01_raw_extracted/spectra.npy": "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d",
    "01_raw_extracted/raman_axis.npy": "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c",
    "08_code/raman_preprocessing.py": "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0",
    "08_code/raman_models.py": "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb",
    "08_code/23_run_phase_b_random_spectrum_leakage.py": "f1eea62af9d8db6dbe2cd02a66e86ff43019ce3ce62dbb8368c12fecb677ce9e",
    "02_audit/phase_b_implementation_contract_amendment_01.md": "954c3b584303e98c02f75d44b7a1fdbdf0e8266026d4125f81ec8609c6d7be0d",
    "08_code/phase_b_preprocessing_adapter.py": "b28a1c4f99f4dd531239e63db83d590321c2661f4a5dc8c4330f6b39fbcfcbe7",
    "08_code/phase_b_model_adapter.py": "ee71d9bea148c60a555428789356cbe87bc571c88cb06121fdc67b6519fafc29",
    "08_code/24_validate_phase_b_compatibility.py": "b736ec0f6f409edecefc2e106dadcfe8e70dd41ed1e685b00a9acff01427ded3",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_implementation_compatibility_audit.json": "91f4a41674d474f3dcc9a5a0e1de242988240e219dbdb47c3603b9956a1513ad",
    "02_audit/phase_b_implementation_compatibility_hashes.sha256": "e2b526d7ecca13b6ec17987237d214dd50a42efc0de91c7aea127c84aa73dbc9",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_execution_preflight.json": "b994f426b8567963f8fe1adb1009d1c24247eb0554b18b9a1fcf35796fe0db96",
}

SPLIT_SIDECAR_MEMBERS = {
    "phase_b_random_spectrum_validation_protocol.md": EXPECTED_HASHES[
        "05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md"
    ],
    "outer_spectrum_fold_manifest.csv": EXPECTED_HASHES[
        "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv"
    ],
    "inner_spectrum_fold_manifest.csv": EXPECTED_HASHES[
        "05_modeling/phase_b_random_spectrum_leakage/inner_spectrum_fold_manifest.csv"
    ],
}
COMPATIBILITY_SIDECAR_MEMBERS = {
    "02_audit/phase_b_implementation_contract_amendment_01.md": EXPECTED_HASHES[
        "02_audit/phase_b_implementation_contract_amendment_01.md"
    ],
    "08_code/phase_b_preprocessing_adapter.py": EXPECTED_HASHES[
        "08_code/phase_b_preprocessing_adapter.py"
    ],
    "08_code/phase_b_model_adapter.py": EXPECTED_HASHES[
        "08_code/phase_b_model_adapter.py"
    ],
    "08_code/24_validate_phase_b_compatibility.py": EXPECTED_HASHES[
        "08_code/24_validate_phase_b_compatibility.py"
    ],
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_implementation_compatibility_audit.json": EXPECTED_HASHES[
        "05_modeling/phase_b_random_spectrum_leakage/phase_b_implementation_compatibility_audit.json"
    ],
}

METADATA_HEADER = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "glucose_mmol_L",
    "collection_depth_um",
    "skin_thickness_um",
)
OUTER_HEADER = METADATA_HEADER + (
    "outer_test_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
INNER_HEADER = METADATA_HEADER + (
    "outer_fold",
    "inner_validation_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
OUTER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_test_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
INNER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_fold",
    "inner_validation_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
METADATA_SAFE_COLUMNS = ("spectrum_id", "source_row", "patient_id")

OUTER_COUNTS = {
    1: {"development": 3472, "test": 869},
    2: {"development": 3473, "test": 868},
    3: {"development": 3473, "test": 868},
    4: {"development": 3473, "test": 868},
    5: {"development": 3473, "test": 868},
}
INNER_COUNTS = {
    (outer_fold, inner_fold): {
        "training": (
            2604
            if outer_fold == 1 or inner_fold == 1
            else 2605
        ),
        "validation": (
            868
            if outer_fold == 1 or inner_fold != 1
            else 869
        ),
    }
    for outer_fold in range(1, 6)
    for inner_fold in range(1, 5)
}

EXPECTED_PIPELINES = (
    "PP00_RAW_MC",
    "PP01_SG15P1_MC",
    "PP02_SG15P1_SNV_MC",
    "PP03_SG15P1_EMSC6_MC",
)
EXPECTED_FAMILY_COUNTS = {
    "MEAN_ONLY": 1,
    "PLSR": 8,
    "RIDGE": 6,
    "ELASTIC_NET": 12,
    "RBF_SVR": 6,
}
SELECTION_ORDER_TEXT = (
    "patient_balanced_MAE; patient_balanced_RMSE; "
    "preprocessing_complexity_rank; model_family_complexity_rank; "
    "within_family_rank; joint_candidate_id"
)

CHECKPOINT_KEY = ("outer_fold", "inner_fold", "joint_candidate_id")
INNER_FIT_LEDGER_COLUMNS = (
    "outer_fold",
    "inner_fold",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "model_family",
    "training_patient_count",
    "validation_patient_count",
    "training_spectrum_count",
    "validation_spectrum_count",
    "training_identity_hash",
    "validation_identity_hash",
    "preprocessing_state_hash",
    "model_state_hash",
    "fit_success",
    "predict_success",
    "prediction_count",
    "prediction_hash",
    "warning_count",
    "convergence_warning_count",
    "zero_variance_feature_count",
    "svr_fit_status",
    "failure_code",
    "failure_message",
    "started_at_utc",
    "completed_at_utc",
    "elapsed_seconds",
)
INNER_PATIENT_METRIC_COLUMNS = (
    "outer_fold",
    "inner_fold",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "model_family",
    "patient_id",
    "spectrum_count",
    "absolute_error_sum",
    "squared_error_sum",
    "signed_error_sum",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "bias_mmol_L",
    "prediction_hash",
    "reference_hash",
)
CANDIDATE_SUMMARY_COLUMNS = (
    "outer_fold",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "model_family",
    "four_inner_folds_completed",
    "successful_inner_folds",
    "failed_inner_folds",
    "development_patients_with_metrics",
    "development_spectra_predicted",
    "candidate_valid",
    "patient_balanced_mae_mmol_L",
    "patient_balanced_rmse_mmol_L",
    "mean_patient_bias_mmol_L",
    "preprocessing_complexity_rank",
    "model_family_complexity_rank",
    "within_family_rank",
    "combined_prediction_hash",
    "invalid_reason",
)
FAILURE_LOG_COLUMNS = (
    "outer_fold",
    "inner_fold",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "failure_scope",
    "failure_stage",
    "exception_type",
    "failure_code",
    "failure_message",
    "warning_category",
    "warning_message",
    "affected_spectrum_count",
    "timestamp_utc",
)
OUTER_PREDICTION_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_fold",
    "selected_joint_candidate_id",
    "selected_pipeline_id",
    "selected_model_config_id",
    "prediction_glucose_mmol_L",
    "prediction_order",
    "preprocessing_state_hash",
    "model_state_hash",
)

PREPROCESSING_FIT_COUNT = 0
PREPROCESSING_TRANSFORM_COUNT = 0
MODEL_FIT_COUNT = 0
PREDICTION_COUNT = 0
PERFORMANCE_VALUE_COUNT = 0
OUTER_TEST_GLUCOSE_LOAD_COUNT = 0
PHASE_A_RESULT_READ_COUNT = 0
VALIDATION_OPTIMISM_GAP_COUNT = 0


class PhaseBExecutionError(RuntimeError):
    def __init__(self, message: str, code: str = "PHASE_B_EXECUTION_ERROR") -> None:
        super().__init__(message)
        self.code = code


class Recorder:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    @property
    def passed(self) -> bool:
        return all(row["status"] == "PASS" for row in self.checks)

    def add(
        self,
        category: str,
        name: str,
        expected: Any,
        observed: Any,
        passed: bool,
        details: str = "",
    ) -> None:
        self.checks.append(
            {
                "category": category,
                "check": name,
                "expected": json_safe(expected),
                "observed": json_safe(observed),
                "status": "PASS" if bool(passed) else "FAIL",
                "details": details,
            }
        )


def locate_root() -> Path:
    root = Path(__file__).resolve().parents[1]
    if not (root / "08_code").is_dir():
        raise FileNotFoundError(f"Project root could not be resolved from {__file__}.")
    return root


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hash_array(value: np.ndarray) -> str:
    array = np.ascontiguousarray(value)
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode("utf-8"))
    digest.update(str(tuple(array.shape)).encode("utf-8"))
    digest.update(array.tobytes())
    return digest.hexdigest()


def hash_strings(values: Iterable[Any]) -> str:
    payload = "\n".join(str(value) for value in values)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def canonical_identity_hash(keys: Iterable[tuple[str, int, int]]) -> str:
    records = sorted(
        f"{str(spectrum_id)}|{int(source_row)}|{int(patient_id)}"
        for spectrum_id, source_row, patient_id in keys
    )
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_safe(item) for item in value]
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        raise ValueError("Non-finite value cannot be serialized.")
    return value


def as_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    normalized = str(value).strip().lower()
    if normalized in {"true", "1"}:
        return True
    if normalized in {"false", "0"}:
        return False
    raise PhaseBExecutionError(
        f"Value is not a strict boolean: {value!r}", "INVALID_BOOLEAN"
    )


def _atomic_text(path: Path, text: str, *, create_only: bool = False) -> None:
    if create_only and path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    staging_directory = path.parent
    for ancestor in path.parents:
        if re.fullmatch(r"outer_fold_\d{2}", ancestor.name):
            staging_directory = ancestor / ".staging"
            staging_directory.mkdir(parents=True, exist_ok=True)
            break
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=staging_directory
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if temporary.read_text(encoding="utf-8") != text:
            raise PhaseBExecutionError(
                "Atomic text staging validation failed.", "ATOMIC_WRITE_FAILURE"
            )
        if create_only:
            if os.name == "nt":
                # Windows rename is atomic on the same volume and refuses an
                # existing destination, closing the exists-check/replace race.
                os.rename(temporary, path)
            else:
                # A hard-link publication is no-replace on POSIX. The staged
                # name is then removed, leaving the linked inode committed.
                os.link(temporary, path)
                temporary.unlink()
        else:
            os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def recover_runtime_staging(fold_runtime: Path) -> int:
    """Discard only uncommitted atomic-write debris after an interrupted run."""

    staging = fold_runtime / ".staging"
    if not staging.exists():
        staging.mkdir(parents=False, exist_ok=False)
        return 0
    if not staging.is_dir():
        raise PhaseBExecutionError(
            "Runtime staging path is not a directory.", "INVALID_STAGING_AREA"
        )
    entries = list(staging.iterdir())
    unsafe = [
        entry.name
        for entry in entries
        if not entry.is_file()
        or not re.fullmatch(r".+\.[A-Za-z0-9_-]{8}\.tmp", entry.name)
    ]
    if unsafe:
        raise PhaseBExecutionError(
            f"Unexpected runtime staging entries: {unsafe}",
            "INVALID_STAGING_AREA",
        )
    for entry in entries:
        entry.unlink()
    return len(entries)


def atomic_json(path: Path, document: dict[str, Any], *, create_only: bool = False) -> None:
    text = json.dumps(json_safe(document), indent=2, sort_keys=True, allow_nan=False) + "\n"
    _atomic_text(path, text, create_only=create_only)


def atomic_csv(path: Path, frame: pd.DataFrame, *, create_only: bool = False) -> None:
    text = frame.to_csv(index=False, lineterminator="\n")
    _atomic_text(path, text, create_only=create_only)


def read_header(path: Path) -> tuple[str, ...]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return tuple(next(csv.reader(handle)))


def read_sidecar_strict(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    pattern = re.compile(r"^([0-9a-f]{64})  ([^\\]+)$")
    for line in path.read_text(encoding="utf-8").splitlines():
        match = pattern.fullmatch(line)
        if match is None:
            raise PhaseBExecutionError(
                f"Invalid sidecar line in {path}: {line!r}", "INVALID_SIDECAR"
            )
        digest, member = match.groups()
        member_path = Path(member)
        if member_path.is_absolute() or ".." in member_path.parts or member in entries:
            raise PhaseBExecutionError(
                f"Unsafe or duplicate sidecar member: {member}", "INVALID_SIDECAR"
            )
        entries[member] = digest
    if not entries:
        raise PhaseBExecutionError("Sidecar is empty.", "INVALID_SIDECAR")
    return entries


def frame_integral(frame: pd.DataFrame, columns: Sequence[str]) -> None:
    for column in columns:
        numeric = pd.to_numeric(frame[column], errors="raise").to_numpy(
            dtype=np.float64
        )
        if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
            raise PhaseBExecutionError(
                f"Column {column} is not finite and integral.",
                "INVALID_IDENTIFIER_COLUMN",
            )
        frame[column] = numeric.astype(np.int64)


def composite_keys(frame: pd.DataFrame) -> set[tuple[str, int, int]]:
    return {
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id))
        for row in frame.itertuples(index=False)
    }


def source_snapshot(root: Path) -> dict[str, str]:
    return {relative: sha256(root / relative) for relative in EXPECTED_HASHES}


def safe_source_snapshot(root: Path) -> dict[str, str]:
    return {
        relative: sha256(root / relative)
        if (root / relative).is_file()
        else "MISSING"
        for relative in EXPECTED_HASHES
    }


def verify_governance(root: Path, recorder: Recorder) -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_HASHES.items():
        path = root / relative
        actual = sha256(path) if path.is_file() else "MISSING"
        observed[relative] = actual
        recorder.add(
            "governance hashes",
            f"SHA-256 {relative}",
            expected,
            actual,
            actual == expected,
        )

    split_sidecar = read_sidecar_strict(
        root / PHASE_B_RELATIVE / "phase_b_split_hashes.sha256"
    )
    split_members_exact = split_sidecar == SPLIT_SIDECAR_MEMBERS
    split_member_hashes_match = all(
        sha256(root / PHASE_B_RELATIVE / member) == digest
        for member, digest in split_sidecar.items()
    )
    recorder.add(
        "split governance",
        "Phase B split sidecar exact members and hashes",
        SPLIT_SIDECAR_MEMBERS,
        split_sidecar,
        split_members_exact and split_member_hashes_match,
    )

    compatibility_sidecar = read_sidecar_strict(
        root / "02_audit" / "phase_b_implementation_compatibility_hashes.sha256"
    )
    compatibility_members_exact = (
        compatibility_sidecar == COMPATIBILITY_SIDECAR_MEMBERS
    )
    compatibility_hashes_match = all(
        sha256(root / member) == digest
        for member, digest in compatibility_sidecar.items()
    )
    recorder.add(
        "compatibility governance",
        "compatibility sidecar exact five members and hashes",
        COMPATIBILITY_SIDECAR_MEMBERS,
        compatibility_sidecar,
        compatibility_members_exact and compatibility_hashes_match,
    )

    compatibility_audit = json.loads(
        (
            root
            / PHASE_B_RELATIVE
            / "phase_b_implementation_compatibility_audit.json"
        ).read_text(encoding="utf-8")
    )
    compatibility_status = {
        "status": compatibility_audit.get("status"),
        "checks_total": compatibility_audit.get("check_summary", {}).get("total"),
        "checks_passed": compatibility_audit.get("check_summary", {}).get("passed"),
        "checks_failed": compatibility_audit.get("check_summary", {}).get("failed"),
        "numerical_operations_changed": compatibility_audit.get(
            "compatibility_problem", {}
        ).get("numerical_operations_changed"),
        "phase_a_preprocessing_modified": compatibility_audit.get(
            "frozen_provenance", {}
        )
        .get("phase_a_module_modified", {})
        .get("preprocessing"),
        "phase_a_model_modified": compatibility_audit.get(
            "frozen_provenance", {}
        )
        .get("phase_a_module_modified", {})
        .get("model"),
        "frozen_provenance_unchanged": compatibility_audit.get(
            "frozen_provenance", {}
        ).get("unchanged"),
        "outer_contracts_checked": compatibility_audit.get(
            "membership_contract", {}
        ).get("outer_development_contracts_checked"),
        "inner_contracts_checked": compatibility_audit.get(
            "membership_contract", {}
        ).get("inner_training_contracts_checked"),
        "unauthorized_rejection": compatibility_audit.get(
            "membership_contract", {}
        ).get("unauthorized_spectrum_rejection_passed"),
        "pipelines_checked": compatibility_audit.get(
            "numerical_equivalence", {}
        ).get("preprocessing_pipelines_checked"),
        "models_checked": compatibility_audit.get(
            "numerical_equivalence", {}
        ).get("model_configurations_checked"),
        "known_failures_preserved": compatibility_audit.get(
            "numerical_equivalence", {}
        ).get("known_model_failures_preserved"),
        "binding_tests": compatibility_audit.get(
            "fit_provenance_binding_tests", {}
        ).get("status"),
        "sealed_target_binding": compatibility_audit.get(
            "target_provenance_tests", {}
        ).get("sealed_target_binding_enforced"),
        "real_outer_test_glucose_loaded": compatibility_audit.get(
            "target_provenance_tests", {}
        ).get("real_outer_test_glucose_loaded"),
        "real_metadata_glucose_materialized": compatibility_audit.get(
            "target_provenance_tests", {}
        ).get("real_metadata_glucose_materialized"),
    }
    compatibility_ok = compatibility_status == {
        "status": "PASS",
        "checks_total": 36,
        "checks_passed": 36,
        "checks_failed": 0,
        "numerical_operations_changed": False,
        "phase_a_preprocessing_modified": False,
        "phase_a_model_modified": False,
        "frozen_provenance_unchanged": True,
        "outer_contracts_checked": 5,
        "inner_contracts_checked": 20,
        "unauthorized_rejection": True,
        "pipelines_checked": 4,
        "models_checked": 33,
        "known_failures_preserved": True,
        "binding_tests": "PASS",
        "sealed_target_binding": True,
        "real_outer_test_glucose_loaded": False,
        "real_metadata_glucose_materialized": False,
    }
    recorder.add(
        "compatibility governance",
        "compatibility audit passed exact frozen contract",
        {
            "status": "PASS",
            "checks_total": 36,
            "checks_passed": 36,
            "checks_failed": 0,
            "numerical_operations_changed": False,
            "phase_a_preprocessing_modified": False,
            "phase_a_model_modified": False,
            "frozen_provenance_unchanged": True,
            "outer_contracts_checked": 5,
            "inner_contracts_checked": 20,
            "unauthorized_rejection": True,
            "pipelines_checked": 4,
            "models_checked": 33,
            "known_failures_preserved": True,
            "binding_tests": "PASS",
            "sealed_target_binding": True,
            "real_outer_test_glucose_loaded": False,
            "real_metadata_glucose_materialized": False,
        },
        compatibility_status,
        compatibility_ok,
    )

    split_audit = json.loads(
        (root / PHASE_B_RELATIVE / "phase_b_split_audit.json").read_text(
            encoding="utf-8"
        )
    )
    split_checks = split_audit.get("checks", [])
    prohibited_split_operations = split_audit.get(
        "prohibited_operations_executed", {}
    )
    split_audit_ok = bool(
        split_audit.get("result") == "PASSED"
        and len(split_checks) == 39
        and all(row.get("status") == "PASS" for row in split_checks)
        and prohibited_split_operations
        == {
            "preprocessing_fit": False,
            "model_fit": False,
            "prediction": False,
            "phase_a_outer_test_metric_calculation": False,
        }
    )
    recorder.add(
        "split governance",
        "frozen Phase B split audit remains PASSED",
        {"result": "PASSED", "checks": 39},
        {"result": split_audit.get("result"), "checks": len(split_checks)},
        split_audit_ok,
    )
    return observed


def load_structural_inputs(
    root: Path,
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    np.ndarray,
    np.ndarray,
]:
    outer_path = root / PHASE_B_RELATIVE / "outer_spectrum_fold_manifest.csv"
    inner_path = root / PHASE_B_RELATIVE / "inner_spectrum_fold_manifest.csv"
    if (
        read_header(root / "01_raw_extracted" / "metadata.csv") != METADATA_HEADER
        or read_header(outer_path) != OUTER_HEADER
        or read_header(inner_path) != INNER_HEADER
    ):
        raise PhaseBExecutionError(
            "Frozen Phase B manifest header mismatch.", "MANIFEST_HEADER_MISMATCH"
        )
    outer = pd.read_csv(
        outer_path,
        usecols=list(OUTER_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(OUTER_SAFE_COLUMNS)]
    inner = pd.read_csv(
        inner_path,
        usecols=list(INNER_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(INNER_SAFE_COLUMNS)]
    metadata = pd.read_csv(
        root / "01_raw_extracted" / "metadata.csv",
        usecols=list(METADATA_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(METADATA_SAFE_COLUMNS)]
    frame_integral(outer, ("source_row", "patient_id", "outer_test_fold", "random_seed"))
    frame_integral(
        inner,
        ("source_row", "patient_id", "outer_fold", "inner_validation_fold", "random_seed"),
    )
    frame_integral(metadata, ("source_row", "patient_id"))
    preprocessing = pd.read_csv(
        root / "02_audit" / "preprocessing_candidate_registry.csv",
        float_precision="round_trip",
    )
    models = pd.read_csv(
        root / "02_audit" / "model_candidate_registry.csv",
        float_precision="round_trip",
    )
    joint = pd.read_csv(
        root / "02_audit" / "joint_preprocessing_model_registry.csv",
        float_precision="round_trip",
    )
    spectra = np.load(
        root / "01_raw_extracted" / "spectra.npy",
        mmap_mode="r",
        allow_pickle=False,
    )
    axis = np.load(
        root / "01_raw_extracted" / "raman_axis.npy", allow_pickle=False
    )
    return outer, inner, metadata, preprocessing, models, joint, spectra, axis


def validate_structural_inputs(
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    metadata: pd.DataFrame,
    preprocessing: pd.DataFrame,
    models: pd.DataFrame,
    joint: pd.DataFrame,
    spectra: np.ndarray,
    axis: np.ndarray,
    recorder: Recorder,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    outer_keys = composite_keys(outer)
    metadata_keys = composite_keys(metadata)
    dataset_ok = bool(
        len(outer) == EXPECTED_SPECTRA
        and len(outer_keys) == EXPECTED_SPECTRA
        and outer["spectrum_id"].is_unique
        and set(outer["spectrum_id"].astype(str))
        == {f"S{index:06d}" for index in range(1, EXPECTED_SPECTRA + 1)}
        and outer["source_row"].is_unique
        and set(outer["source_row"].tolist()) == set(range(EXPECTED_SPECTRA))
        and outer["patient_id"].nunique() == EXPECTED_PATIENTS
        and metadata_keys == outer_keys
        and len(metadata) == EXPECTED_SPECTRA
        and spectra.shape == (EXPECTED_SPECTRA, EXPECTED_VARIABLES)
        and axis.shape == (EXPECTED_VARIABLES,)
        and np.isfinite(spectra).all()
        and np.isfinite(axis).all()
        and np.all(np.diff(np.asarray(axis, dtype=np.float64)) > 0)
    )
    recorder.add(
        "dataset",
        "4,341 spectra, 35 patients, and 940-variable raw arrays",
        {"spectra": 4341, "patients": 35, "variables": 940},
        {
            "spectra": len(outer),
            "patients": int(outer["patient_id"].nunique()),
            "variables": int(spectra.shape[1]) if spectra.ndim == 2 else None,
        },
        dataset_ok,
    )
    split_labels_ok = bool(
        set(outer["split_unit"].astype(str)) == {"SPECTRUM"}
        and set(inner["split_unit"].astype(str)) == {"SPECTRUM"}
        and set(outer["stratification_label"].astype(str)) == {"patient_id"}
        and set(inner["stratification_label"].astype(str)) == {"patient_id"}
        and set(outer["random_seed"].astype(int)) == {20260804}
        and all(
            set(
                inner.loc[inner["outer_fold"].eq(fold), "random_seed"].astype(int)
            )
            == {20260804 + fold}
            for fold in range(1, 6)
        )
    )
    recorder.add(
        "split design",
        "spectrum-level stratification labels and seeds remain frozen",
        True,
        split_labels_ok,
        split_labels_ok,
    )

    outer_results: list[dict[str, Any]] = []
    outer_ok = True
    for outer_fold in range(1, 6):
        test = outer.loc[outer["outer_test_fold"].eq(outer_fold)]
        development = outer.loc[~outer["outer_test_fold"].eq(outer_fold)]
        test_keys = composite_keys(test)
        development_keys = composite_keys(development)
        test_patients = set(test["patient_id"].astype(int))
        development_patients = set(development["patient_id"].astype(int))
        expected = OUTER_COUNTS[outer_fold]
        passed = bool(
            len(test) == expected["test"]
            and len(development) == expected["development"]
            and not test_keys & development_keys
            and test_keys | development_keys == outer_keys
            and len(test_patients) == len(development_patients) == EXPECTED_PATIENTS
            and len(test_patients & development_patients) == EXPECTED_PATIENTS
        )
        outer_ok &= passed
        outer_results.append(
            {
                "outer_fold": outer_fold,
                "development_spectra": len(development),
                "test_spectra": len(test),
                "development_patients": len(development_patients),
                "test_patients": len(test_patients),
                "patient_overlap": len(test_patients & development_patients),
                "spectrum_overlap": len(test_keys & development_keys),
                "status": "PASS" if passed else "FAIL",
            }
        )
    recorder.add(
        "outer splits",
        "five exact outer folds with intentional patient overlap and zero spectrum overlap",
        True,
        outer_results,
        outer_ok,
    )

    inner_results: list[dict[str, Any]] = []
    inner_ok = True
    for outer_fold in range(1, 6):
        development = outer.loc[~outer["outer_test_fold"].eq(outer_fold)]
        development_keys = composite_keys(development)
        block = inner.loc[inner["outer_fold"].eq(outer_fold)]
        block_keys = composite_keys(block)
        block_exact = bool(len(block) == len(development) and block_keys == development_keys)
        for inner_fold in range(1, 5):
            validation = block.loc[block["inner_validation_fold"].eq(inner_fold)]
            training = block.loc[~block["inner_validation_fold"].eq(inner_fold)]
            validation_keys = composite_keys(validation)
            training_keys = composite_keys(training)
            expected = INNER_COUNTS[(outer_fold, inner_fold)]
            validation_patients = set(validation["patient_id"].astype(int))
            training_patients = set(training["patient_id"].astype(int))
            passed = bool(
                block_exact
                and len(training) == expected["training"]
                and len(validation) == expected["validation"]
                and not training_keys & validation_keys
                and training_keys | validation_keys == development_keys
                and len(training_patients) == len(validation_patients) == EXPECTED_PATIENTS
                and len(training_patients & validation_patients) == EXPECTED_PATIENTS
            )
            inner_ok &= passed
            inner_results.append(
                {
                    "outer_fold": outer_fold,
                    "inner_fold": inner_fold,
                    "training_spectra": len(training),
                    "validation_spectra": len(validation),
                    "training_patients": len(training_patients),
                    "validation_patients": len(validation_patients),
                    "patient_overlap": len(training_patients & validation_patients),
                    "spectrum_overlap": len(training_keys & validation_keys),
                    "status": "PASS" if passed else "FAIL",
                }
            )
    coverage = (
        inner.groupby(["outer_fold", "spectrum_id"], sort=False)
        .size()
        .eq(1)
        .all()
    )
    recorder.add(
        "inner splits",
        "four exact inner folds per outer fold with one validation assignment per development spectrum",
        True,
        {
            "partitions": len(inner_results),
            "rows": len(inner),
            "coverage_exact": bool(coverage),
        },
        inner_ok and len(inner) == EXPECTED_SPECTRA * 4 and bool(coverage),
    )

    pipeline_ids = preprocessing["pipeline_id"].astype(str).tolist()
    model_ids = models["model_config_id"].astype(str).tolist()
    joint_ids = joint["joint_candidate_id"].astype(str).tolist()
    family_counts = models.groupby("model_family").size().to_dict()
    expected_pairs = {
        (pipeline, model_id)
        for pipeline in EXPECTED_PIPELINES
        for model_id in model_ids
        if model_id != "DUMMY_MEAN"
    } | {("PP00_RAW_MC", "DUMMY_MEAN")}
    actual_pairs = set(
        zip(
            joint["pipeline_id"].astype(str),
            joint["model_config_id"].astype(str),
            strict=True,
        )
    )
    row_ids_exact = joint["joint_candidate_id"].astype(str).eq(
        joint["pipeline_id"].astype(str)
        + "__"
        + joint["model_config_id"].astype(str)
    ).all()
    preprocessing_lookup = preprocessing.set_index("pipeline_id")
    model_lookup = models.set_index("model_config_id")
    registry_fields_reconcile = all(
        int(row.preprocessing_complexity_rank)
        == int(preprocessing_lookup.loc[str(row.pipeline_id), "complexity_rank"])
        and str(row.model_family)
        == str(model_lookup.loc[str(row.model_config_id), "model_family"])
        and int(row.model_family_complexity_rank)
        == int(
            model_lookup.loc[
                str(row.model_config_id), "family_complexity_rank"
            ]
        )
        and int(row.within_family_rank)
        == int(model_lookup.loc[str(row.model_config_id), "within_family_rank"])
        and as_bool(row.uses_model_specific_scaler)
        == as_bool(
            model_lookup.loc[
                str(row.model_config_id), "uses_model_specific_scaler"
            ]
        )
        and as_bool(row.selectable)
        == as_bool(model_lookup.loc[str(row.model_config_id), "selectable"])
        for row in joint.itertuples(index=False)
    )
    dummy_pairs = actual_pairs & {
        (pipeline, "DUMMY_MEAN") for pipeline in EXPECTED_PIPELINES
    }
    registry_ok = bool(
        pipeline_ids == list(EXPECTED_PIPELINES)
        and len(set(pipeline_ids)) == 4
        and len(models) == 33
        and len(set(model_ids)) == 33
        and family_counts == EXPECTED_FAMILY_COUNTS
        and len(joint) == 129
        and len(set(joint_ids)) == 129
        and actual_pairs == expected_pairs
        and row_ids_exact
        and registry_fields_reconcile
        and dummy_pairs == {("PP00_RAW_MC", "DUMMY_MEAN")}
        and joint["selection_order"].astype(str).eq(SELECTION_ORDER_TEXT).all()
        and joint["selectable"].map(as_bool).all()
    )
    recorder.add(
        "candidate registries",
        "four pipelines, 33 models, and 129 exact joint candidates",
        {"pipelines": 4, "models": 33, "joint": 129},
        {
            "pipelines": len(preprocessing),
            "models": len(models),
            "joint": len(joint),
            "family_counts": family_counts,
        },
        registry_ok,
    )
    return outer_results, inner_results


def load_compatibility_adapters(root: Path) -> tuple[type[Any], type[Any]]:
    code_root = root / "08_code"
    if str(code_root) not in sys.path:
        sys.path.insert(0, str(code_root))
    preprocessing_module = importlib.import_module("phase_b_preprocessing_adapter")
    model_module = importlib.import_module("phase_b_model_adapter")
    if (
        Path(preprocessing_module.__file__).resolve()
        != (code_root / "phase_b_preprocessing_adapter.py").resolve()
        or Path(model_module.__file__).resolve()
        != (code_root / "phase_b_model_adapter.py").resolve()
        or sha256(Path(preprocessing_module.__file__))
        != EXPECTED_HASHES["08_code/phase_b_preprocessing_adapter.py"]
        or sha256(Path(model_module.__file__))
        != EXPECTED_HASHES["08_code/phase_b_model_adapter.py"]
    ):
        raise PhaseBExecutionError(
            "Compatibility adapter import provenance mismatch.",
            "ADAPTER_IMPORT_MISMATCH",
        )
    from phase_b_model_adapter import PhaseBCompatibleRamanRegressor
    from phase_b_preprocessing_adapter import PhaseBCompatibleRamanPreprocessor

    return PhaseBCompatibleRamanPreprocessor, PhaseBCompatibleRamanRegressor


def load_script23_module(root: Path) -> Any:
    path = root / "08_code" / "23_run_phase_b_random_spectrum_leakage.py"
    before = sha256(path)
    if before != EXPECTED_HASHES["08_code/23_run_phase_b_random_spectrum_leakage.py"]:
        raise PhaseBExecutionError(
            "Frozen script 23 hash mismatch.", "SCRIPT_23_HASH_MISMATCH"
        )
    specification = importlib.util.spec_from_file_location(
        "_phase_b_frozen_target_loader", path
    )
    if specification is None or specification.loader is None:
        raise PhaseBExecutionError(
            "Frozen script 23 could not be loaded.", "SCRIPT_23_IMPORT_FAILURE"
        )
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    if sha256(path) != before:
        raise PhaseBExecutionError(
            "Frozen script 23 changed during import.", "SCRIPT_23_CHANGED"
        )
    return module


def load_outer_test_features_only(
    outer: pd.DataFrame,
    spectra: np.ndarray,
    outer_fold: int,
) -> tuple[pd.DataFrame, np.ndarray]:
    identifiers = outer.loc[
        outer["outer_test_fold"].eq(int(outer_fold)),
        ["spectrum_id", "source_row", "patient_id", "outer_test_fold"],
    ].copy()
    identifiers = identifiers.sort_values("source_row", kind="mergesort").reset_index(
        drop=True
    )
    rows = identifiers["source_row"].to_numpy(dtype=np.int64)
    X = np.asarray(spectra[rows], dtype=np.float64)
    if (
        len(identifiers) != OUTER_COUNTS[int(outer_fold)]["test"]
        or X.shape != (len(identifiers), EXPECTED_VARIABLES)
        or not np.isfinite(X).all()
        or any("glucose" in column.lower() for column in identifiers.columns)
    ):
        raise PhaseBExecutionError(
            "Outer-test feature-only load failed.", "OUTER_FEATURE_LOAD_FAILURE"
        )
    return identifiers, X


def select_ranked_candidates(summary: pd.DataFrame) -> pd.DataFrame:
    valid = summary.loc[summary["candidate_valid"].map(as_bool)].copy()
    if valid.empty:
        return valid
    remaining = valid.to_dict("records")
    ranked: list[dict[str, Any]] = []
    while remaining:
        best = remaining[0]
        for row in remaining[1:]:
            for metric in (
                "patient_balanced_mae_mmol_L",
                "patient_balanced_rmse_mmol_L",
            ):
                difference = float(row[metric]) - float(best[metric])
                if abs(difference) < TIE_TOLERANCE:
                    continue
                if difference < 0:
                    best = row
                break
            else:
                left = (
                    int(row["preprocessing_complexity_rank"]),
                    int(row["model_family_complexity_rank"]),
                    int(row["within_family_rank"]),
                    str(row["joint_candidate_id"]),
                )
                right = (
                    int(best["preprocessing_complexity_rank"]),
                    int(best["model_family_complexity_rank"]),
                    int(best["within_family_rank"]),
                    str(best["joint_candidate_id"]),
                )
                if left < right:
                    best = row
        ranked.append(best)
        remaining.remove(best)
    result = pd.DataFrame(ranked)
    result.insert(0, "selection_rank", range(1, len(result) + 1))
    return result


def candidate_record_digest(
    ledger_row: dict[str, Any], metric_rows: Sequence[dict[str, Any]]
) -> str:
    ordered_metrics = sorted(
        (json_safe(row) for row in metric_rows), key=lambda row: int(row["patient_id"])
    )
    payload = {"ledger": json_safe(ledger_row), "metrics": ordered_metrics}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
            "utf-8"
        )
    ).hexdigest()


def checkpoint_architecture_canary() -> dict[str, Any]:
    ledger = {column: "" for column in INNER_FIT_LEDGER_COLUMNS}
    ledger.update(
        {
            "outer_fold": 1,
            "inner_fold": 1,
            "joint_candidate_id": "CANARY",
            "fit_success": True,
            "predict_success": True,
        }
    )
    metrics = [
        {
            **{column: "" for column in INNER_PATIENT_METRIC_COLUMNS},
            "outer_fold": 1,
            "inner_fold": 1,
            "joint_candidate_id": "CANARY",
            "patient_id": patient,
        }
        for patient in (1, 2)
    ]
    digest = candidate_record_digest(ledger, metrics)
    reversed_digest = candidate_record_digest(ledger, list(reversed(metrics)))
    changed = dict(ledger)
    changed["failure_code"] = "MUTATED"
    changed_digest = candidate_record_digest(changed, metrics)
    atomic_round_trip = False
    with tempfile.TemporaryDirectory() as temporary_directory:
        path = Path(temporary_directory) / "canary.json"
        document = {"entries": {"CANARY": digest}}
        atomic_json(path, document, create_only=True)
        atomic_round_trip = json.loads(path.read_text(encoding="utf-8")) == document
    return {
        "candidate_digest_deterministic_under_metric_order": digest == reversed_digest,
        "candidate_digest_rejects_mutation": digest != changed_digest,
        "atomic_write_round_trip": atomic_round_trip,
        "checkpoint_key": list(CHECKPOINT_KEY),
    }


def validate_engine_architecture(
    root: Path,
    preprocessor_class: type[Any],
    model_class: type[Any],
    recorder: Recorder,
) -> dict[str, Any]:
    script_path = Path(__file__).resolve()
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(script_path))
    imports = [
        (node.module, tuple(alias.name for alias in node.names))
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    ]
    required_adapter_imports = bool(
        (
            "phase_b_preprocessing_adapter",
            ("PhaseBCompatibleRamanPreprocessor",),
        )
        in imports
        and (
            "phase_b_model_adapter",
            ("PhaseBCompatibleRamanRegressor",),
        )
        in imports
    )
    prohibited_phase_a_fit_imports = [
        item
        for item in imports
        if item[0] in {"raman_preprocessing", "raman_models"}
    ]
    recorder.add(
        "engine imports",
        "production engine imports both compatibility adapters and no Phase A fit class",
        {"adapter_imports": True, "phase_a_fit_imports": []},
        {
            "adapter_imports": required_adapter_imports,
            "phase_a_fit_imports": prohibited_phase_a_fit_imports,
        },
        required_adapter_imports and not prohibited_phase_a_fit_imports,
    )

    preprocessor_fit_parameters = list(inspect.signature(preprocessor_class.fit).parameters)
    preprocessor_binding_parameters = list(
        inspect.signature(preprocessor_class.transform_training_and_bind).parameters
    )
    model_fit_parameters = list(inspect.signature(model_class.fit).parameters)
    target_binding_callable = callable(
        getattr(model_class, "load_development_target_binding", None)
    )
    adapter_contract = {
        "preprocessor_fit_parameters": preprocessor_fit_parameters,
        "preprocessor_binding_parameters": preprocessor_binding_parameters,
        "model_fit_parameters": model_fit_parameters,
        "target_binding_loader_callable": target_binding_callable,
        "model_fit_has_free_standing_y": "y_train" in model_fit_parameters,
    }
    adapter_contract_ok = bool(
        preprocessor_fit_parameters
        == ["self", "X_train", "spectrum_ids", "source_rows", "patient_ids"]
        and preprocessor_binding_parameters
        == ["self", "X_raw", "spectrum_ids", "source_rows", "patient_ids"]
        and model_fit_parameters
        == [
            "self",
            "X_train",
            "spectrum_ids",
            "source_rows",
            "patient_ids",
            "feature_binding",
            "target_binding",
        ]
        and target_binding_callable
    )
    recorder.add(
        "adapter contract",
        "exact membership, feature binding, and development-target binding APIs operational",
        True,
        adapter_contract,
        adapter_contract_ok,
    )

    prediction_columns_lower = [column.lower() for column in OUTER_PREDICTION_COLUMNS]
    prohibited_tokens = ("reference", "residual", "absolute_error", "squared_error")
    prediction_schema_safe = bool(
        len(OUTER_PREDICTION_COLUMNS) == len(set(OUTER_PREDICTION_COLUMNS))
        and not any(
            token in column
            for column in prediction_columns_lower
            for token in prohibited_tokens
        )
        and OUTER_PREDICTION_COLUMNS
        == (
            "spectrum_id",
            "source_row",
            "patient_id",
            "outer_fold",
            "selected_joint_candidate_id",
            "selected_pipeline_id",
            "selected_model_config_id",
            "prediction_glucose_mmol_L",
            "prediction_order",
            "preprocessing_state_hash",
            "model_state_hash",
        )
    )
    recorder.add(
        "prediction lock",
        "future outer prediction schema contains no reference or error field",
        list(OUTER_PREDICTION_COLUMNS),
        list(OUTER_PREDICTION_COLUMNS),
        prediction_schema_safe,
    )

    required_functions = {
        "execute_outer_fold": callable(globals().get("execute_outer_fold")),
        "initialize_fold_runtime": callable(globals().get("initialize_fold_runtime")),
        "verify_fold_runtime": callable(globals().get("verify_fold_runtime")),
        "commit_completed_candidate": callable(
            globals().get("commit_completed_candidate")
        ),
        "validate_locked_fold": callable(globals().get("validate_locked_fold")),
        "load_validation_targets_after_prediction": callable(
            globals().get("load_validation_targets_after_prediction")
        ),
    }
    commands_present = bool(
        '"--preflight"' in source
        and '"--outer-fold"' in source
        and '"--resume"' in source
        and "choices=range(1, 6)" in source
        and "for outer_fold in range(1, 6)" not in inspect.getsource(main)
    )
    checkpoint_canary = checkpoint_architecture_canary()
    checkpoint_ok = all(
        value is True
        for key, value in checkpoint_canary.items()
        if key != "checkpoint_key"
    ) and checkpoint_canary["checkpoint_key"] == list(CHECKPOINT_KEY)
    architecture = {
        "required_functions": required_functions,
        "fold_specific_commands_present": commands_present,
        "resume_enabled": '"--resume"' in source,
        "checkpoint_canary": checkpoint_canary,
        "prediction_schema_safe": prediction_schema_safe,
    }
    recorder.add(
        "runtime architecture",
        "fold-specific execution, immutable resume journal, and prediction locking prepared",
        True,
        architecture,
        all(required_functions.values()) and commands_present and checkpoint_ok,
    )

    prohibited_phase_a_paths = (
        "final_" + "evaluation",
        "phase_a_" + "patient_metrics.csv",
        "phase_a_" + "headline_metrics.json",
        "outer_test_" + "predictions_locked.csv",
    )
    source_path_access_safe = not any(
        token in source for token in prohibited_phase_a_paths
    )
    recorder.add(
        "scope isolation",
        "no Phase A result path or Validation Optimism Gap calculation path",
        True,
        {
            "phase_a_result_path_absent": source_path_access_safe,
            "vog_counter": VALIDATION_OPTIMISM_GAP_COUNT,
        },
        source_path_access_safe and VALIDATION_OPTIMISM_GAP_COUNT == 0,
    )
    return {
        "adapter_contract": adapter_contract,
        "commands": {
            "preflight": f"{sys.executable} {script_path} --preflight",
            "new_outer_fold": f"{sys.executable} {script_path} --outer-fold <1..5>",
            "resume_outer_fold": f"{sys.executable} {script_path} --outer-fold <1..5> --resume",
            "all_folds_command_available": False,
        },
        "checkpoint": checkpoint_canary,
        "prediction_columns": list(OUTER_PREDICTION_COLUMNS),
    }


def selection_canary(recorder: Recorder) -> list[str]:
    synthetic = pd.DataFrame(
        [
            {
                "candidate_valid": True,
                "patient_balanced_mae_mmol_L": 1.0,
                "patient_balanced_rmse_mmol_L": 2.0,
                "preprocessing_complexity_rank": 0,
                "model_family_complexity_rank": 0,
                "within_family_rank": 1,
                "joint_candidate_id": "A",
            },
            {
                "candidate_valid": True,
                "patient_balanced_mae_mmol_L": 1.0 + 5e-13,
                "patient_balanced_rmse_mmol_L": 1.0,
                "preprocessing_complexity_rank": 9,
                "model_family_complexity_rank": 9,
                "within_family_rank": 9,
                "joint_candidate_id": "B",
            },
            {
                "candidate_valid": True,
                "patient_balanced_mae_mmol_L": 1.0 - 2e-12,
                "patient_balanced_rmse_mmol_L": 99.0,
                "preprocessing_complexity_rank": 9,
                "model_family_complexity_rank": 9,
                "within_family_rank": 9,
                "joint_candidate_id": "C",
            },
            {
                "candidate_valid": True,
                "patient_balanced_mae_mmol_L": 2.0,
                "patient_balanced_rmse_mmol_L": 2.0,
                "preprocessing_complexity_rank": 1,
                "model_family_complexity_rank": 0,
                "within_family_rank": 1,
                "joint_candidate_id": "D",
            },
            {
                "candidate_valid": True,
                "patient_balanced_mae_mmol_L": 2.0,
                "patient_balanced_rmse_mmol_L": 2.0,
                "preprocessing_complexity_rank": 0,
                "model_family_complexity_rank": 9,
                "within_family_rank": 9,
                "joint_candidate_id": "E",
            },
        ]
    )
    observed = select_ranked_candidates(synthetic)["joint_candidate_id"].tolist()
    expected = ["C", "B", "A", "E", "D"]
    recorder.add(
        "selection",
        "frozen sequential tolerance-aware ranking",
        expected,
        observed,
        observed == expected,
    )
    return observed


def build_preflight(root: Path) -> dict[str, Any]:
    recorder = Recorder()
    protected_before = source_snapshot(root)
    runtime_before = (root / RUNTIME_RELATIVE).exists()
    governed_hashes = verify_governance(root, recorder)
    if not recorder.passed:
        raise PhaseBExecutionError(
            "Governance gate failed before adapter import.", "GOVERNANCE_FAILURE"
        )

    (
        outer,
        inner,
        metadata,
        preprocessing,
        models,
        joint,
        spectra,
        axis,
    ) = load_structural_inputs(root)
    outer_balance, inner_balance = validate_structural_inputs(
        outer,
        inner,
        metadata,
        preprocessing,
        models,
        joint,
        spectra,
        axis,
        recorder,
    )

    feature_load_results: list[dict[str, Any]] = []
    feature_loading_ok = True
    for outer_fold in range(1, 6):
        identifiers, X_test = load_outer_test_features_only(
            outer, spectra, outer_fold
        )
        result = {
            "outer_fold": outer_fold,
            "rows": len(identifiers),
            "variables": int(X_test.shape[1]),
            "columns": identifiers.columns.tolist(),
            "glucose_column_present": any(
                "glucose" in column.lower() for column in identifiers.columns
            ),
        }
        passed = bool(
            result["rows"] == OUTER_COUNTS[outer_fold]["test"]
            and result["variables"] == EXPECTED_VARIABLES
            and result["glucose_column_present"] is False
        )
        feature_loading_ok &= passed
        result["status"] = "PASS" if passed else "FAIL"
        feature_load_results.append(result)
        del X_test
    recorder.add(
        "outer-test isolation",
        "outer-test feature loading uses identifiers and X only",
        True,
        feature_load_results,
        feature_loading_ok,
    )

    preprocessor_class, model_class = load_compatibility_adapters(root)
    architecture = validate_engine_architecture(
        root, preprocessor_class, model_class, recorder
    )
    frozen_selection_module = load_script23_module(root)
    frozen_selection_source = inspect.getsource(
        frozen_selection_module.select_ranked_candidates
    )
    selection_source_hash = hashlib.sha256(
        frozen_selection_source.encode("utf-8")
    ).hexdigest()
    selection_contract_ok = bool(
        frozen_selection_module.TIE_TOLERANCE == TIE_TOLERANCE
        and callable(frozen_selection_module.select_ranked_candidates)
        and "abs(difference) < TIE_TOLERANCE" in frozen_selection_source
        and '"patient_balanced_mae_mmol_L"' in frozen_selection_source
        and '"patient_balanced_rmse_mmol_L"' in frozen_selection_source
        and "preprocessing_complexity_rank" in frozen_selection_source
        and "model_family_complexity_rank" in frozen_selection_source
        and "within_family_rank" in frozen_selection_source
        and "joint_candidate_id" in frozen_selection_source
    )
    recorder.add(
        "selection",
        "hash-gated frozen Script 23 selection implementation prepared without execution",
        True,
        {
            "callable": callable(frozen_selection_module.select_ranked_candidates),
            "tie_tolerance": frozen_selection_module.TIE_TOLERANCE,
            "source_sha256": selection_source_hash,
            "executed": False,
        },
        selection_contract_ok,
    )

    thread_environment = {name: os.environ.get(name) for name in THREAD_VARIABLES}
    pools = threadpool_info()
    thread_ok = all(value == "1" for value in thread_environment.values()) and all(
        int(pool.get("num_threads", 1)) == 1 for pool in pools
    )
    recorder.add(
        "thread policy",
        "all thread variables and effective numerical pools limited to one",
        True,
        {"environment": thread_environment, "threadpools": pools},
        thread_ok,
    )

    counters = {
        "preprocessing_fits_executed": PREPROCESSING_FIT_COUNT,
        "preprocessing_transforms_executed": PREPROCESSING_TRANSFORM_COUNT,
        "model_fits_executed": MODEL_FIT_COUNT,
        "predictions_generated": PREDICTION_COUNT,
        "performance_values_calculated": PERFORMANCE_VALUE_COUNT,
        "outer_test_glucose_loaded": OUTER_TEST_GLUCOSE_LOAD_COUNT > 0,
        "phase_a_results_read": PHASE_A_RESULT_READ_COUNT > 0,
        "validation_optimism_gap_calculated": VALIDATION_OPTIMISM_GAP_COUNT > 0,
    }
    counters_ok = counters == {
        "preprocessing_fits_executed": 0,
        "preprocessing_transforms_executed": 0,
        "model_fits_executed": 0,
        "predictions_generated": 0,
        "performance_values_calculated": 0,
        "outer_test_glucose_loaded": False,
        "phase_a_results_read": False,
        "validation_optimism_gap_calculated": False,
    }
    recorder.add(
        "preflight execution",
        "zero fitting, prediction, performance, Phase A result, and VOG activity",
        {
            "preprocessing_fits_executed": 0,
            "model_fits_executed": 0,
            "predictions_generated": 0,
            "performance_values_calculated": 0,
            "outer_test_glucose_loaded": False,
            "phase_a_results_read": False,
            "validation_optimism_gap_calculated": False,
        },
        counters,
        counters_ok,
    )

    protected_after = source_snapshot(root)
    runtime_after = (root / RUNTIME_RELATIVE).exists()
    immutable = protected_before == protected_after == governed_hashes
    recorder.add(
        "immutability",
        "all frozen inputs unchanged during preflight",
        True,
        immutable,
        immutable,
    )
    recorder.add(
        "runtime isolation",
        "preflight does not create or alter the runtime directory",
        {"before": runtime_before, "after": runtime_before},
        {"before": runtime_before, "after": runtime_after},
        runtime_before == runtime_after,
    )

    status = "PASS" if recorder.passed else "FAIL"
    compatibility_check = next(
        row
        for row in recorder.checks
        if row["check"] == "compatibility audit passed exact frozen contract"
    )
    return json_safe(
        {
            "preflight_version": PREFLIGHT_VERSION,
            "engine_version": ENGINE_VERSION,
            "created_at_utc": utc_now(),
            "status": status,
            "required_label": REQUIRED_LABEL,
            "script_25_sha256": sha256(Path(__file__).resolve()),
            "python": {
                "executable": sys.executable,
                "version": platform.python_version(),
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scipy": scipy.__version__,
                "scikit_learn": sklearn.__version__,
            },
            "governance": {
                "frozen_hashes": governed_hashes,
                "compatibility_audit_status": compatibility_check["status"],
                "compatibility_sidecar_exact": next(
                    row["status"]
                    for row in recorder.checks
                    if row["check"]
                    == "compatibility sidecar exact five members and hashes"
                )
                == "PASS",
                "phase_a_modules_unchanged": bool(
                    governed_hashes["08_code/raman_preprocessing.py"]
                    == EXPECTED_HASHES["08_code/raman_preprocessing.py"]
                    and governed_hashes["08_code/raman_models.py"]
                    == EXPECTED_HASHES["08_code/raman_models.py"]
                ),
                "script_23_unchanged": bool(
                    governed_hashes[
                        "08_code/23_run_phase_b_random_spectrum_leakage.py"
                    ]
                    == EXPECTED_HASHES[
                        "08_code/23_run_phase_b_random_spectrum_leakage.py"
                    ]
                ),
            },
            "dataset": {
                "spectra": len(outer),
                "patients": int(outer["patient_id"].nunique()),
                "raman_variables": int(spectra.shape[1]),
            },
            "split_design": {
                "outer_folds": len(outer_balance),
                "inner_folds_per_outer": INNER_FOLDS,
                "outer_balance": outer_balance,
                "inner_balance": inner_balance,
                "intentional_patient_overlap_confirmed": all(
                    row["patient_overlap"] == EXPECTED_PATIENTS
                    for row in outer_balance + inner_balance
                ),
                "prohibited_spectrum_overlap_zero": all(
                    row["spectrum_overlap"] == 0
                    for row in outer_balance + inner_balance
                ),
            },
            "candidates": {
                "preprocessing_pipelines": len(preprocessing),
                "model_configurations": len(models),
                "joint_candidates": len(joint),
                "inner_fits_per_outer_fold": len(joint) * INNER_FOLDS,
                "selected_development_refits_per_outer_fold": 1,
                "total_model_fitting_attempts_per_completed_outer_fold": len(joint)
                * INNER_FOLDS
                + 1,
                "selection_tolerance": TIE_TOLERANCE,
                "selection_function_source_sha256": selection_source_hash,
                "selection_function_executed_in_preflight": False,
            },
            "outer_test_feature_loading": feature_load_results,
            "architecture": architecture,
            "counters": counters,
            "thread_policy": {
                "environment": thread_environment,
                "threadpools": pools,
                "threadpool_limit": 1,
            },
            "checks": recorder.checks,
            "check_summary": {
                "total": len(recorder.checks),
                "passed": sum(row["status"] == "PASS" for row in recorder.checks),
                "failed": sum(row["status"] == "FAIL" for row in recorder.checks),
            },
        }
    )


CANDIDATE_FAILURE_CODES = frozenset(
    {
        "INVALID_SNV_STANDARD_DEVIATION",
        "INVALID_EMSC_B",
        "NONFINITE_EMSC_OUTPUT",
        "INVALID_TRANSFORM_OUTPUT",
        "NUMERICAL_ERROR",
        "MODEL_CONVERGENCE_WARNING",
        "FIT_NUMERICAL_WARNING",
        "NONFINITE_SCALER_STATE",
        "NONFINITE_ESTIMATOR_STATE",
        "INVALID_SVR_FIT_STATUS",
        "INVALID_PREDICTION",
        "MODEL_NUMERICAL_ERROR",
    }
)


def exception_code(exc: Exception) -> str:
    return str(getattr(exc, "code", type(exc).__name__))


def require_candidate_failure(exc: Exception) -> str:
    code = exception_code(exc)
    if code not in CANDIDATE_FAILURE_CODES:
        raise PhaseBExecutionError(
            f"Fatal membership, provenance, contract, or infrastructure failure: "
            f"{type(exc).__name__}: {exc}",
            "FATAL_EXECUTION_FAILURE",
        ) from exc
    return code


def normalize_candidate_numerical_failure(
    exc: Exception, scope: str
) -> Exception:
    """Wrap only unclassified numerical/estimator failures as candidate failures."""

    code = exception_code(exc)
    if code in CANDIDATE_FAILURE_CODES or hasattr(exc, "code"):
        return exc
    numerical_types = (
        ArithmeticError,
        FloatingPointError,
        np.linalg.LinAlgError,
        ValueError,
    )
    if isinstance(exc, numerical_types) or (
        scope == "MODEL" and isinstance(exc, RuntimeError)
    ):
        wrapped_code = "MODEL_NUMERICAL_ERROR" if scope == "MODEL" else "NUMERICAL_ERROR"
        return RecordedCandidateFailure(
            f"{type(exc).__name__}: {exc}", wrapped_code
        )
    return exc


def fold_runtime_path(root: Path, outer_fold: int) -> Path:
    return root / RUNTIME_RELATIVE / f"outer_fold_{int(outer_fold):02d}"


def inner_runtime_path(fold_runtime: Path, inner_fold: int) -> Path:
    return fold_runtime / f"inner_fold_{int(inner_fold):02d}"


class FoldProcessLock:
    """Non-blocking Windows byte-range lock released automatically on process exit."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.handle: Any = None

    def __enter__(self) -> "FoldProcessLock":
        import msvcrt

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+b")
        self.handle.seek(0, os.SEEK_END)
        if self.handle.tell() == 0:
            self.handle.write(b"0")
            self.handle.flush()
        self.handle.seek(0)
        try:
            msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            self.handle.close()
            self.handle = None
            raise PhaseBExecutionError(
                f"Outer-fold runtime is already locked: {self.path}",
                "RUNTIME_ALREADY_LOCKED",
            ) from exc
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        import msvcrt

        if self.handle is not None:
            self.handle.seek(0)
            msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            self.handle.close()
            self.handle = None


def verify_preflight_v2_for_execution(root: Path) -> tuple[dict[str, Any], str]:
    path = root / PREFLIGHT_RELATIVE
    if not path.is_file():
        raise PhaseBExecutionError(
            "Phase B execution preflight V2 is missing.", "MISSING_PREFLIGHT_V2"
        )
    document = json.loads(path.read_text(encoding="utf-8"))
    counters = document.get("counters", {})
    expected_zero = {
        "preprocessing_fits_executed": 0,
        "preprocessing_transforms_executed": 0,
        "model_fits_executed": 0,
        "predictions_generated": 0,
        "performance_values_calculated": 0,
        "outer_test_glucose_loaded": False,
        "phase_a_results_read": False,
        "validation_optimism_gap_calculated": False,
    }
    checks = document.get("checks", [])
    if (
        document.get("status") != "PASS"
        or document.get("preflight_version") != PREFLIGHT_VERSION
        or document.get("script_25_sha256") != sha256(Path(__file__).resolve())
        or counters != expected_zero
        or not checks
        or not all(row.get("status") == "PASS" for row in checks)
        or document.get("governance", {}).get("compatibility_audit_status") != "PASS"
    ):
        raise PhaseBExecutionError(
            "Phase B execution preflight V2 is not valid for this engine.",
            "INVALID_PREFLIGHT_V2",
        )
    return document, sha256(path)


def current_execution_identity(root: Path) -> dict[str, Any]:
    recorder = Recorder()
    hashes = verify_governance(root, recorder)
    if not recorder.passed:
        raise PhaseBExecutionError(
            "Governed hash or compatibility audit failure.", "GOVERNANCE_FAILURE"
        )
    _, preflight_hash = verify_preflight_v2_for_execution(root)
    return {
        "source_hashes": hashes,
        "script_25_sha256": sha256(Path(__file__).resolve()),
        "preflight_v2_sha256": preflight_hash,
        "checkpoint_key": list(CHECKPOINT_KEY),
        "engine_version": ENGINE_VERSION,
    }


def initialize_fold_runtime(
    root: Path, outer_fold: int, identity: dict[str, Any]
) -> Path:
    fold_runtime = fold_runtime_path(root, outer_fold)
    if fold_runtime.exists():
        raise PhaseBExecutionError(
            f"Outer-fold runtime already exists: {fold_runtime}",
            "RUNTIME_ALREADY_EXISTS",
        )
    fold_runtime.mkdir(parents=True, exist_ok=False)
    (fold_runtime / ".staging").mkdir(parents=False, exist_ok=False)
    for inner_fold in range(1, 5):
        (inner_runtime_path(fold_runtime, inner_fold) / "candidates").mkdir(
            parents=True, exist_ok=False
        )
    manifest = {
        **identity,
        "outer_fold": int(outer_fold),
        "created_at_utc": utc_now(),
        "required_label": REQUIRED_LABEL,
        "candidate_bundle_key": list(CHECKPOINT_KEY),
        "candidate_bundle_schema": {
            "ledger": list(INNER_FIT_LEDGER_COLUMNS),
            "patient_metrics": list(INNER_PATIENT_METRIC_COLUMNS),
        },
        "prediction_schema": list(OUTER_PREDICTION_COLUMNS),
    }
    atomic_json(fold_runtime / "run_manifest.json", manifest, create_only=True)
    environment = {
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
        "thread_environment": {name: os.environ[name] for name in THREAD_VARIABLES},
        "threadpool_limit": 1,
        "run_manifest_sha256": sha256(fold_runtime / "run_manifest.json"),
    }
    atomic_json(fold_runtime / "environment.json", environment, create_only=True)
    atomic_json(
        fold_runtime / "checkpoint_state.json",
        {
            "outer_fold": int(outer_fold),
            "status": "INNER_SELECTION_IN_PROGRESS",
            "completed_candidate_partitions": 0,
            "expected_candidate_partitions": 129 * 4,
            "updated_at_utc": utc_now(),
        },
        create_only=True,
    )
    return fold_runtime


def verify_fold_runtime(
    root: Path, outer_fold: int, identity: dict[str, Any]
) -> tuple[Path, dict[str, Any]]:
    fold_runtime = fold_runtime_path(root, outer_fold)
    manifest_path = fold_runtime / "run_manifest.json"
    environment_path = fold_runtime / "environment.json"
    if not manifest_path.is_file() or not environment_path.is_file():
        raise PhaseBExecutionError(
            "Outer-fold run identity is incomplete.", "MISSING_RUN_IDENTITY"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    environment = json.loads(environment_path.read_text(encoding="utf-8"))
    expected_identity = {
        key: identity[key]
        for key in (
            "source_hashes",
            "script_25_sha256",
            "preflight_v2_sha256",
            "checkpoint_key",
            "engine_version",
        )
    }
    observed_identity = {key: manifest.get(key) for key in expected_identity}
    environment_expected = {
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
        "thread_environment": {name: os.environ[name] for name in THREAD_VARIABLES},
        "threadpool_limit": 1,
        "run_manifest_sha256": sha256(manifest_path),
    }
    if (
        int(manifest.get("outer_fold", -1)) != int(outer_fold)
        or observed_identity != expected_identity
        or environment != environment_expected
    ):
        raise PhaseBExecutionError(
            "Outer-fold runtime identity or environment mismatch.",
            "RESUME_IDENTITY_MISMATCH",
        )
    return fold_runtime, manifest


def bundle_path(inner_runtime: Path, candidate_id: str) -> Path:
    if not re.fullmatch(r"[A-Z0-9_]+__[A-Z0-9_]+", candidate_id):
        raise PhaseBExecutionError(
            f"Unsafe candidate identifier: {candidate_id}", "INVALID_CANDIDATE_ID"
        )
    return inner_runtime / "candidates" / f"{candidate_id}.json"


def validate_candidate_bundle(
    bundle: dict[str, Any],
    candidate: dict[str, Any],
    outer_fold: int,
    inner_fold: int,
    training_keys: set[tuple[str, int, int]],
    validation_keys: set[tuple[str, int, int]],
) -> None:
    ledger = bundle.get("ledger")
    metrics = bundle.get("patient_metrics")
    if not isinstance(ledger, dict) or not isinstance(metrics, list):
        raise PhaseBExecutionError(
            "Candidate bundle structure is invalid.", "CHECKPOINT_SCHEMA_MISMATCH"
        )
    if set(ledger) != set(INNER_FIT_LEDGER_COLUMNS):
        raise PhaseBExecutionError(
            "Candidate ledger schema mismatch.", "CHECKPOINT_SCHEMA_MISMATCH"
        )
    for row in metrics:
        if set(row) != set(INNER_PATIENT_METRIC_COLUMNS):
            raise PhaseBExecutionError(
                "Candidate patient-metric schema mismatch.",
                "CHECKPOINT_SCHEMA_MISMATCH",
            )
    candidate_id = str(candidate["joint_candidate_id"])
    identity_ok = bool(
        int(ledger["outer_fold"]) == int(outer_fold)
        and int(ledger["inner_fold"]) == int(inner_fold)
        and str(ledger["joint_candidate_id"]) == candidate_id
        and str(ledger["pipeline_id"]) == str(candidate["pipeline_id"])
        and str(ledger["model_config_id"]) == str(candidate["model_config_id"])
        and str(ledger["model_family"]) == str(candidate["model_family"])
        and int(ledger["training_spectrum_count"]) == len(training_keys)
        and int(ledger["validation_spectrum_count"]) == len(validation_keys)
        and int(ledger["training_patient_count"]) == EXPECTED_PATIENTS
        and int(ledger["validation_patient_count"]) == EXPECTED_PATIENTS
        and str(ledger["training_identity_hash"])
        == canonical_identity_hash(training_keys)
        and str(ledger["validation_identity_hash"])
        == canonical_identity_hash(validation_keys)
    )
    fit_success = as_bool(ledger["fit_success"])
    predict_success = as_bool(ledger["predict_success"])
    if fit_success != predict_success:
        raise PhaseBExecutionError(
            "Candidate fit/predict success fields are inconsistent.",
            "CHECKPOINT_CONSISTENCY_FAILURE",
        )
    if fit_success:
        patients = {int(row["patient_id"]) for row in metrics}
        expected_patient_counts: dict[int, int] = {}
        for _, _, patient_id in validation_keys:
            expected_patient_counts[int(patient_id)] = (
                expected_patient_counts.get(int(patient_id), 0) + 1
            )
        numeric_columns = (
            "spectrum_count",
            "absolute_error_sum",
            "squared_error_sum",
            "signed_error_sum",
            "mae_mmol_L",
            "mse_mmol2_L2",
            "bias_mmol_L",
        )
        numeric = np.asarray(
            [[float(row[column]) for column in numeric_columns] for row in metrics],
            dtype=np.float64,
        )
        row_identity_and_formula_ok = all(
            int(row["outer_fold"]) == int(outer_fold)
            and int(row["inner_fold"]) == int(inner_fold)
            and str(row["joint_candidate_id"]) == candidate_id
            and str(row["pipeline_id"]) == str(candidate["pipeline_id"])
            and str(row["model_config_id"])
            == str(candidate["model_config_id"])
            and str(row["model_family"]) == str(candidate["model_family"])
            and float(row["spectrum_count"]).is_integer()
            and int(row["spectrum_count"]) > 0
            and int(row["spectrum_count"])
            == expected_patient_counts.get(int(row["patient_id"]), -1)
            and float(row["mae_mmol_L"])
            == float(row["absolute_error_sum"]) / int(row["spectrum_count"])
            and float(row["mse_mmol2_L2"])
            == float(row["squared_error_sum"]) / int(row["spectrum_count"])
            and float(row["bias_mmol_L"])
            == float(row["signed_error_sum"]) / int(row["spectrum_count"])
            and re.fullmatch(r"[0-9a-f]{64}", str(row["prediction_hash"]))
            is not None
            and re.fullmatch(r"[0-9a-f]{64}", str(row["reference_hash"]))
            is not None
            for row in metrics
        )
        metrics_ok = bool(
            len(metrics) == EXPECTED_PATIENTS
            and len(patients) == EXPECTED_PATIENTS
            and patients == set(expected_patient_counts)
            and np.isfinite(numeric).all()
            and row_identity_and_formula_ok
            and int(sum(int(row["spectrum_count"]) for row in metrics))
            == len(validation_keys)
            and int(ledger["prediction_count"]) == len(validation_keys)
            and re.fullmatch(
                r"[0-9a-f]{64}", str(ledger["preprocessing_state_hash"])
            )
            is not None
            and re.fullmatch(r"[0-9a-f]{64}", str(ledger["model_state_hash"]))
            is not None
            and re.fullmatch(r"[0-9a-f]{64}", str(ledger["prediction_hash"]))
            is not None
            and not str(ledger["failure_code"])
            and int(ledger["convergence_warning_count"]) == 0
        )
    else:
        metrics_ok = bool(
            not metrics
            and int(ledger["prediction_count"]) == 0
            and str(ledger["failure_code"]) in CANDIDATE_FAILURE_CODES
            and not str(ledger["model_state_hash"])
            and not str(ledger["prediction_hash"])
            and int(ledger["convergence_warning_count"])
            == int(
                str(ledger["failure_code"]) == "MODEL_CONVERGENCE_WARNING"
            )
        )
    digest = candidate_record_digest(ledger, metrics)
    if (
        not identity_ok
        or not metrics_ok
        or bundle.get("record_sha256") != digest
        or bundle.get("checkpoint_key")
        != [int(outer_fold), int(inner_fold), candidate_id]
    ):
        raise PhaseBExecutionError(
            "Candidate bundle failed identity, metrics, or digest validation.",
            "CHECKPOINT_CONSISTENCY_FAILURE",
        )


def commit_completed_candidate(
    path: Path,
    ledger_row: dict[str, Any],
    metric_rows: list[dict[str, Any]],
) -> None:
    if path.exists():
        raise PhaseBExecutionError(
            f"Completed candidate checkpoint already exists: {path}",
            "COMPLETED_CANDIDATE_IMMUTABLE",
        )
    bundle = {
        "checkpoint_key": [
            int(ledger_row["outer_fold"]),
            int(ledger_row["inner_fold"]),
            str(ledger_row["joint_candidate_id"]),
        ],
        "ledger": json_safe(ledger_row),
        "patient_metrics": json_safe(metric_rows),
        "record_sha256": candidate_record_digest(ledger_row, metric_rows),
    }
    atomic_json(path, bundle, create_only=True)
    if json.loads(path.read_text(encoding="utf-8")) != json_safe(bundle):
        raise PhaseBExecutionError(
            "Published candidate checkpoint failed reload validation.",
            "CHECKPOINT_WRITE_FAILURE",
        )


def load_partition_bundles(
    inner_runtime: Path,
    joint: pd.DataFrame,
    outer_fold: int,
    inner_fold: int,
    training_keys: set[tuple[str, int, int]],
    validation_keys: set[tuple[str, int, int]],
) -> dict[str, dict[str, Any]]:
    candidate_map = {
        str(row["joint_candidate_id"]): row for row in joint.to_dict("records")
    }
    candidate_directory = inner_runtime / "candidates"
    if not candidate_directory.is_dir():
        raise PhaseBExecutionError(
            "Candidate checkpoint directory is missing.", "MISSING_CHECKPOINT_DIRECTORY"
        )
    unexpected = [
        path.name
        for path in candidate_directory.iterdir()
        if not path.is_file() or path.suffix.lower() != ".json"
    ]
    if unexpected:
        raise PhaseBExecutionError(
            f"Unexpected candidate checkpoint entries: {unexpected}",
            "UNEXPECTED_CHECKPOINT_FILE",
        )
    bundles: dict[str, dict[str, Any]] = {}
    for path in sorted(candidate_directory.glob("*.json")):
        candidate_id = path.stem
        if candidate_id not in candidate_map or candidate_id in bundles:
            raise PhaseBExecutionError(
                f"Unknown or duplicate candidate checkpoint: {path}",
                "UNEXPECTED_CHECKPOINT_FILE",
            )
        bundle = json.loads(path.read_text(encoding="utf-8"))
        validate_candidate_bundle(
            bundle,
            candidate_map[candidate_id],
            outer_fold,
            inner_fold,
            training_keys,
            validation_keys,
        )
        bundles[candidate_id] = bundle
    return bundles


def base_ledger_row(
    candidate: dict[str, Any],
    outer_fold: int,
    inner_fold: int,
    training_keys: set[tuple[str, int, int]],
    validation_keys: set[tuple[str, int, int]],
    started_at_utc: str,
) -> dict[str, Any]:
    return {
        "outer_fold": int(outer_fold),
        "inner_fold": int(inner_fold),
        "joint_candidate_id": str(candidate["joint_candidate_id"]),
        "pipeline_id": str(candidate["pipeline_id"]),
        "model_config_id": str(candidate["model_config_id"]),
        "model_family": str(candidate["model_family"]),
        "training_patient_count": EXPECTED_PATIENTS,
        "validation_patient_count": EXPECTED_PATIENTS,
        "training_spectrum_count": len(training_keys),
        "validation_spectrum_count": len(validation_keys),
        "training_identity_hash": canonical_identity_hash(training_keys),
        "validation_identity_hash": canonical_identity_hash(validation_keys),
        "preprocessing_state_hash": "",
        "model_state_hash": "",
        "fit_success": False,
        "predict_success": False,
        "prediction_count": 0,
        "prediction_hash": "",
        "warning_count": 0,
        "convergence_warning_count": 0,
        "zero_variance_feature_count": 0,
        "svr_fit_status": "",
        "failure_code": "",
        "failure_message": "",
        "started_at_utc": started_at_utc,
        "completed_at_utc": "",
        "elapsed_seconds": 0.0,
    }


def commit_failure_bundle(
    inner_runtime: Path,
    candidate: dict[str, Any],
    outer_fold: int,
    inner_fold: int,
    training_keys: set[tuple[str, int, int]],
    validation_keys: set[tuple[str, int, int]],
    exc: Exception,
    started: float,
    started_at_utc: str,
    *,
    preprocessing_state_hash: str = "",
) -> None:
    code = require_candidate_failure(exc)
    ledger = base_ledger_row(
        candidate,
        outer_fold,
        inner_fold,
        training_keys,
        validation_keys,
        started_at_utc,
    )
    ledger.update(
        {
            "preprocessing_state_hash": preprocessing_state_hash,
            "failure_code": code,
            "failure_message": str(exc),
            "convergence_warning_count": int(code == "MODEL_CONVERGENCE_WARNING"),
            "completed_at_utc": utc_now(),
            "elapsed_seconds": round(time.perf_counter() - started, 9),
        }
    )
    commit_completed_candidate(
        bundle_path(inner_runtime, str(candidate["joint_candidate_id"])),
        ledger,
        [],
    )


def write_or_validate_csv(
    path: Path, frame: pd.DataFrame, *, require_existing: bool = False
) -> None:
    expected_text = frame.to_csv(index=False, lineterminator="\n")
    if path.exists():
        if path.read_text(encoding="utf-8") != expected_text:
            raise PhaseBExecutionError(
                f"Existing derived checkpoint differs from immutable bundles: {path}",
                "DERIVED_CHECKPOINT_MISMATCH",
            )
        return
    if require_existing:
        raise PhaseBExecutionError(
            f"Required derived checkpoint is missing: {path}",
            "MISSING_DERIVED_CHECKPOINT",
        )
    _atomic_text(path, expected_text, create_only=True)


def derive_partition_tables(
    inner_runtime: Path,
    bundles: dict[str, dict[str, Any]],
    joint: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    expected_ids = joint["joint_candidate_id"].astype(str).tolist()
    if set(bundles) != set(expected_ids) or len(bundles) != 129:
        raise PhaseBExecutionError(
            "All 129 immutable candidate bundles are required.",
            "INCOMPLETE_INNER_PARTITION",
        )
    ledgers: list[dict[str, Any]] = []
    metrics: list[dict[str, Any]] = []
    for candidate_id in expected_ids:
        bundle = bundles[candidate_id]
        ledgers.append(bundle["ledger"])
        metrics.extend(bundle["patient_metrics"])
    ledger_frame = pd.DataFrame(ledgers).loc[:, list(INNER_FIT_LEDGER_COLUMNS)]
    metric_frame = pd.DataFrame(metrics, columns=list(INNER_PATIENT_METRIC_COLUMNS))
    write_or_validate_csv(inner_runtime / "fit_ledger.csv", ledger_frame)
    write_or_validate_csv(inner_runtime / "patient_metrics.csv", metric_frame)
    return ledger_frame, metric_frame


def load_validation_targets_after_prediction(
    loader_module: Any,
    root: Path,
    outer_fold: int,
    validation_meta: pd.DataFrame,
    predictions: np.ndarray,
) -> tuple[np.ndarray, dict[str, Any]]:
    global OUTER_TEST_GLUCOSE_LOAD_COUNT
    prediction_array = np.asarray(predictions, dtype=np.float64)
    if (
        prediction_array.ndim != 1
        or len(prediction_array) != len(validation_meta)
        or not np.isfinite(prediction_array).all()
    ):
        raise PhaseBExecutionError(
            "Predictions must be frozen before validation targets are loaded.",
            "PREDICTION_NOT_FROZEN",
        )
    outer_path = root / PHASE_B_RELATIVE / "outer_spectrum_fold_manifest.csv"
    metadata_path = root / "01_raw_extracted" / "metadata.csv"
    target_map, provenance = loader_module.load_frozen_development_targets(
        metadata_path, outer_path, int(outer_fold)
    )
    reported_outer_count = int(
        provenance.get("outer_test_target_count_loaded", -1)
    )
    if reported_outer_count > 0:
        OUTER_TEST_GLUCOSE_LOAD_COUNT += reported_outer_count
    outer_safe = pd.read_csv(
        outer_path,
        usecols=["spectrum_id", "source_row", "patient_id", "outer_test_fold"],
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    )
    frame_integral(outer_safe, ("source_row", "patient_id", "outer_test_fold"))
    development_keys = composite_keys(
        outer_safe.loc[~outer_safe["outer_test_fold"].eq(int(outer_fold))]
    )
    outer_test_keys = composite_keys(
        outer_safe.loc[outer_safe["outer_test_fold"].eq(int(outer_fold))]
    )
    validation_keys = [
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id))
        for row in validation_meta.itertuples(index=False)
    ]
    if (
        set(target_map) != development_keys
        or set(target_map) & outer_test_keys
        or not set(validation_keys).issubset(development_keys)
        or reported_outer_count != 0
    ):
        raise PhaseBExecutionError(
            "Post-prediction validation target authorization failed.",
            "TARGET_PROVENANCE_FAILURE",
        )
    y_validation = np.asarray(
        [target_map[key] for key in validation_keys], dtype=np.float64
    )
    del target_map
    if len(y_validation) != len(validation_meta) or not np.isfinite(y_validation).all():
        raise PhaseBExecutionError(
            "Validation targets are incomplete or non-finite.",
            "TARGET_PROVENANCE_FAILURE",
        )
    return y_validation, {
        "outer_fold": int(outer_fold),
        "authorization": "exact development composite identities",
        "validation_target_count": len(y_validation),
        "outer_test_target_count_loaded": 0,
        "parser_level_disallowed_row_skip": bool(
            provenance.get("parser_level_disallowed_row_skip")
        ),
        "patient_only_authorization": bool(
            provenance.get("patient_only_authorization")
        ),
    }


def patient_metric_rows(
    validation_meta: pd.DataFrame,
    predictions: np.ndarray,
    references: np.ndarray,
    candidate: dict[str, Any],
    outer_fold: int,
    inner_fold: int,
) -> list[dict[str, Any]]:
    global PERFORMANCE_VALUE_COUNT
    residuals = np.asarray(predictions, dtype=np.float64) - np.asarray(
        references, dtype=np.float64
    )
    if len(residuals) != len(validation_meta) or not np.isfinite(residuals).all():
        raise PhaseBExecutionError(
            "Inner residual vector is invalid.", "INNER_SCORING_FAILURE"
        )
    rows: list[dict[str, Any]] = []
    patients = validation_meta["patient_id"].to_numpy(dtype=np.int64)
    for patient_id in sorted(set(patients.tolist())):
        mask = patients == patient_id
        patient_residuals = residuals[mask]
        patient_predictions = np.asarray(predictions, dtype=np.float64)[mask]
        patient_references = np.asarray(references, dtype=np.float64)[mask]
        count = int(mask.sum())
        absolute_sum = float(np.sum(np.abs(patient_residuals), dtype=np.float64))
        squared_sum = float(np.sum(patient_residuals**2, dtype=np.float64))
        signed_sum = float(np.sum(patient_residuals, dtype=np.float64))
        rows.append(
            {
                "outer_fold": int(outer_fold),
                "inner_fold": int(inner_fold),
                "joint_candidate_id": str(candidate["joint_candidate_id"]),
                "pipeline_id": str(candidate["pipeline_id"]),
                "model_config_id": str(candidate["model_config_id"]),
                "model_family": str(candidate["model_family"]),
                "patient_id": int(patient_id),
                "spectrum_count": count,
                "absolute_error_sum": absolute_sum,
                "squared_error_sum": squared_sum,
                "signed_error_sum": signed_sum,
                "mae_mmol_L": absolute_sum / count,
                "mse_mmol2_L2": squared_sum / count,
                "bias_mmol_L": signed_sum / count,
                "prediction_hash": hash_array(patient_predictions),
                "reference_hash": hash_array(patient_references),
            }
        )
    PERFORMANCE_VALUE_COUNT += len(rows) * 3
    if len(rows) != EXPECTED_PATIENTS:
        raise PhaseBExecutionError(
            "Every inner validation partition must represent all 35 patients.",
            "INNER_PATIENT_COVERAGE_FAILURE",
        )
    return rows


class RecordedCandidateFailure(Exception):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.code = code


def update_fold_progress(fold_runtime: Path, outer_fold: int) -> None:
    completed = sum(
        1
        for inner_fold in range(1, 5)
        for _ in (inner_runtime_path(fold_runtime, inner_fold) / "candidates").glob(
            "*.json"
        )
    )
    atomic_json(
        fold_runtime / "checkpoint_state.json",
        {
            "outer_fold": int(outer_fold),
            "status": "INNER_SELECTION_IN_PROGRESS",
            "completed_candidate_partitions": completed,
            "expected_candidate_partitions": 129 * 4,
            "updated_at_utc": utc_now(),
        },
    )


def execute_inner_partition(
    root: Path,
    fold_runtime: Path,
    outer_fold: int,
    inner_fold: int,
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    models: pd.DataFrame,
    joint: pd.DataFrame,
    spectra: np.ndarray,
    axis: np.ndarray,
    preprocessor_class: type[Any],
    model_class: type[Any],
    target_loader_module: Any,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    global PREPROCESSING_FIT_COUNT, PREPROCESSING_TRANSFORM_COUNT
    global MODEL_FIT_COUNT, PREDICTION_COUNT

    inner_runtime = inner_runtime_path(fold_runtime, inner_fold)
    block = inner.loc[inner["outer_fold"].eq(int(outer_fold))].copy()
    validation_meta = block.loc[
        block["inner_validation_fold"].eq(int(inner_fold)),
        ["spectrum_id", "source_row", "patient_id"],
    ].sort_values("spectrum_id", kind="mergesort")
    training_meta = block.loc[
        ~block["inner_validation_fold"].eq(int(inner_fold)),
        ["spectrum_id", "source_row", "patient_id"],
    ].sort_values("spectrum_id", kind="mergesort")
    training_keys = composite_keys(training_meta)
    validation_keys = composite_keys(validation_meta)
    expected = INNER_COUNTS[(outer_fold, inner_fold)]
    outer_test_keys = composite_keys(
        outer.loc[
            outer["outer_test_fold"].eq(int(outer_fold)),
            ["spectrum_id", "source_row", "patient_id"],
        ]
    )
    if (
        len(training_meta) != expected["training"]
        or len(validation_meta) != expected["validation"]
        or training_keys & validation_keys
        or training_keys & outer_test_keys
        or validation_keys & outer_test_keys
    ):
        raise PhaseBExecutionError(
            "Inner partition membership is not exact.", "INNER_MEMBERSHIP_FAILURE"
        )

    bundles = load_partition_bundles(
        inner_runtime,
        joint,
        outer_fold,
        inner_fold,
        training_keys,
        validation_keys,
    )
    if len(bundles) == 129:
        return derive_partition_tables(inner_runtime, bundles, joint)

    X_train_raw = np.asarray(
        spectra[training_meta["source_row"].to_numpy(dtype=np.int64)],
        dtype=np.float64,
    )
    X_validation_raw = np.asarray(
        spectra[validation_meta["source_row"].to_numpy(dtype=np.int64)],
        dtype=np.float64,
    )
    training_ids = training_meta["spectrum_id"].to_numpy(dtype=str)
    training_rows = training_meta["source_row"].to_numpy(dtype=np.int64)
    training_patients = training_meta["patient_id"].to_numpy(dtype=np.int64)
    validation_ids = validation_meta["spectrum_id"].to_numpy(dtype=str)
    config_by_id = {
        str(row["model_config_id"]): row for row in models.to_dict("records")
    }

    for pipeline_id in EXPECTED_PIPELINES:
        pipeline_candidates = [
            row
            for row in joint.to_dict("records")
            if str(row["pipeline_id"]) == pipeline_id
        ]
        pending = [
            row
            for row in pipeline_candidates
            if str(row["joint_candidate_id"]) not in bundles
        ]
        if not pending:
            continue
        prior_pipeline_state_hashes = {
            str(bundle["ledger"]["preprocessing_state_hash"])
            for bundle in bundles.values()
            if str(bundle["ledger"]["pipeline_id"]) == pipeline_id
            and str(bundle["ledger"]["preprocessing_state_hash"])
        }
        if prior_pipeline_state_hashes and not all(
            re.fullmatch(r"[0-9a-f]{64}", digest)
            for digest in prior_pipeline_state_hashes
        ):
            raise PhaseBExecutionError(
                "A prior preprocessing state hash is malformed.",
                "RESUME_STATE_MISMATCH",
            )
        failure_marker = inner_runtime / f"pipeline_{pipeline_id}_failure.json"
        if failure_marker.exists():
            if prior_pipeline_state_hashes:
                raise PhaseBExecutionError(
                    "A pipeline failure marker conflicts with prior successful "
                    "candidate checkpoints.",
                    "RESUME_STATE_MISMATCH",
                )
            failure = json.loads(failure_marker.read_text(encoding="utf-8"))
            if (
                set(failure)
                != {
                    "outer_fold",
                    "inner_fold",
                    "pipeline_id",
                    "failure_code",
                    "failure_message",
                    "created_at_utc",
                }
                or int(failure.get("outer_fold", -1)) != int(outer_fold)
                or int(failure.get("inner_fold", -1)) != int(inner_fold)
                or failure.get("pipeline_id") != pipeline_id
                or failure.get("failure_code") not in CANDIDATE_FAILURE_CODES
                or not str(failure.get("failure_message", "")).strip()
                or not str(failure.get("created_at_utc", "")).strip()
            ):
                raise PhaseBExecutionError(
                    "Pipeline failure marker is invalid.",
                    "CHECKPOINT_CONSISTENCY_FAILURE",
                )
            for candidate in pending:
                started = time.perf_counter()
                started_at = utc_now()
                commit_failure_bundle(
                    inner_runtime,
                    candidate,
                    outer_fold,
                    inner_fold,
                    training_keys,
                    validation_keys,
                    RecordedCandidateFailure(
                        str(failure["failure_message"]), str(failure["failure_code"])
                    ),
                    started,
                    started_at,
                )
                bundles[str(candidate["joint_candidate_id"])] = json.loads(
                    bundle_path(
                        inner_runtime, str(candidate["joint_candidate_id"])
                    ).read_text(encoding="utf-8")
                )
                update_fold_progress(fold_runtime, outer_fold)
            continue

        preprocessor = None
        transformed_train = None
        transformed_validation = None
        feature_binding = None
        pipeline_started = time.perf_counter()
        pipeline_started_at = utc_now()
        pipeline_stage = "PREPROCESSOR_CONSTRUCTION"
        try:
            preprocessor = preprocessor_class(
                pipeline_id,
                axis,
                "INNER_TRAIN",
                outer_fold,
                inner_fold,
                root,
            )
            pipeline_stage = "PREPROCESSOR_FIT"
            PREPROCESSING_FIT_COUNT += 1
            with threadpool_limits(limits=1):
                preprocessor.fit(
                    X_train_raw,
                    training_ids,
                    training_rows,
                    training_patients,
                )
            pipeline_stage = "TRAINING_TRANSFORM_AND_BIND"
            PREPROCESSING_TRANSFORM_COUNT += 1
            transformed_train, feature_binding = (
                preprocessor.transform_training_and_bind(
                    X_train_raw,
                    training_ids,
                    training_rows,
                    training_patients,
                )
            )
            state_before_validation = preprocessor.phase_b_bound_shared_state_hash
            pipeline_stage = "VALIDATION_TRANSFORM"
            PREPROCESSING_TRANSFORM_COUNT += 1
            transformed_validation = preprocessor.transform(X_validation_raw)
            if (
                preprocessor.phase_b_bound_shared_state_hash
                != state_before_validation
            ):
                raise PhaseBExecutionError(
                    "Validation transformation changed preprocessing state.",
                    "PREPROCESSING_STATE_MUTATED",
                )
            prior_hashes = {
                str(bundle["ledger"]["preprocessing_state_hash"])
                for bundle in bundles.values()
                if str(bundle["ledger"]["pipeline_id"]) == pipeline_id
                and str(bundle["ledger"]["preprocessing_state_hash"])
            }
            if prior_hashes and prior_hashes != {
                preprocessor.phase_b_bound_shared_state_hash
            }:
                raise PhaseBExecutionError(
                    "Resumed preprocessing state differs from completed candidates.",
                    "RESUME_STATE_MISMATCH",
                )
        except Exception as exc:
            if prior_pipeline_state_hashes:
                raise PhaseBExecutionError(
                    "A resumed preprocessing fit failed after prior candidates "
                    "succeeded; candidate outcomes cannot depend on resume path.",
                    "RESUME_STATE_MISMATCH",
                ) from exc
            if pipeline_stage in {
                "PREPROCESSOR_FIT",
                "TRAINING_TRANSFORM_AND_BIND",
                "VALIDATION_TRANSFORM",
            }:
                exc = normalize_candidate_numerical_failure(
                    exc, "PREPROCESSING"
                )
            code = require_candidate_failure(exc)
            marker = {
                "outer_fold": outer_fold,
                "inner_fold": inner_fold,
                "pipeline_id": pipeline_id,
                "failure_code": code,
                "failure_message": str(exc),
                "created_at_utc": utc_now(),
            }
            atomic_json(failure_marker, marker, create_only=True)
            for candidate in pending:
                commit_failure_bundle(
                    inner_runtime,
                    candidate,
                    outer_fold,
                    inner_fold,
                    training_keys,
                    validation_keys,
                    exc,
                    pipeline_started,
                    pipeline_started_at,
                )
                bundles[str(candidate["joint_candidate_id"])] = json.loads(
                    bundle_path(
                        inner_runtime, str(candidate["joint_candidate_id"])
                    ).read_text(encoding="utf-8")
                )
                update_fold_progress(fold_runtime, outer_fold)
            continue

        if (
            preprocessor is None
            or transformed_train is None
            or transformed_validation is None
            or feature_binding is None
        ):
            raise PhaseBExecutionError(
                "Preprocessing did not produce complete bound features.",
                "PREPROCESSING_EXECUTION_FAILURE",
            )

        binding_candidate = pending[0]
        binding_model = model_class(
            config_by_id[str(binding_candidate["model_config_id"])],
            "INNER_TRAIN",
            outer_fold,
            inner_fold,
            root,
        )
        target_binding = binding_model.load_development_target_binding()
        del binding_model

        for candidate in pending:
            candidate_id = str(candidate["joint_candidate_id"])
            started = time.perf_counter()
            started_at = utc_now()
            ledger = base_ledger_row(
                candidate,
                outer_fold,
                inner_fold,
                training_keys,
                validation_keys,
                started_at,
            )
            ledger["preprocessing_state_hash"] = (
                preprocessor.phase_b_bound_shared_state_hash
            )
            candidate_stage = "MODEL_CONSTRUCTION"
            try:
                model = model_class(
                    config_by_id[str(candidate["model_config_id"])],
                    "INNER_TRAIN",
                    outer_fold,
                    inner_fold,
                    root,
                )
                candidate_stage = "MODEL_FIT"
                MODEL_FIT_COUNT += 1
                with threadpool_limits(limits=1):
                    model.fit(
                        transformed_train,
                        training_ids,
                        training_rows,
                        training_patients,
                        feature_binding,
                        target_binding,
                    )
                model_state_before_prediction = model.phase_b_bound_model_state_hash
                candidate_stage = "MODEL_PREDICT"
                PREDICTION_COUNT += 1
                with threadpool_limits(limits=1):
                    predictions = model.predict(transformed_validation)
                if model.phase_b_bound_model_state_hash != model_state_before_prediction:
                    raise PhaseBExecutionError(
                        "Validation prediction changed fitted model state.",
                        "MODEL_STATE_MUTATED",
                    )
                predictions = np.asarray(predictions, dtype=np.float64)
                candidate_stage = "VALIDATION_TARGET_LOAD"
                y_validation, target_provenance = (
                    load_validation_targets_after_prediction(
                        target_loader_module,
                        root,
                        outer_fold,
                        validation_meta,
                        predictions,
                    )
                )
                if target_provenance["outer_test_target_count_loaded"] != 0:
                    raise PhaseBExecutionError(
                        "Outer-test target entered inner scoring.",
                        "OUTER_TARGET_ACCESSED",
                    )
                candidate_stage = "INNER_SCORING"
                metrics = patient_metric_rows(
                    validation_meta,
                    predictions,
                    y_validation,
                    candidate,
                    outer_fold,
                    inner_fold,
                )
                ledger.update(
                    {
                        "model_state_hash": model.phase_b_bound_model_state_hash,
                        "fit_success": True,
                        "predict_success": True,
                        "prediction_count": len(predictions),
                        "prediction_hash": hash_array(predictions),
                        "warning_count": len(model.warning_messages),
                        "convergence_warning_count": 0,
                        "zero_variance_feature_count": int(
                            model.zero_variance_feature_count
                        ),
                        "svr_fit_status": model.svr_fit_status,
                        "completed_at_utc": utc_now(),
                        "elapsed_seconds": round(time.perf_counter() - started, 9),
                    }
                )
                commit_completed_candidate(
                    bundle_path(inner_runtime, candidate_id), ledger, metrics
                )
                del model, predictions, y_validation, metrics
            except Exception as exc:
                if candidate_stage in {"MODEL_FIT", "MODEL_PREDICT"}:
                    exc = normalize_candidate_numerical_failure(exc, "MODEL")
                commit_failure_bundle(
                    inner_runtime,
                    candidate,
                    outer_fold,
                    inner_fold,
                    training_keys,
                    validation_keys,
                    exc,
                    started,
                    started_at,
                    preprocessing_state_hash=preprocessor.phase_b_bound_shared_state_hash,
                )
            bundles[candidate_id] = json.loads(
                bundle_path(inner_runtime, candidate_id).read_text(encoding="utf-8")
            )
            validate_candidate_bundle(
                bundles[candidate_id],
                candidate,
                outer_fold,
                inner_fold,
                training_keys,
                validation_keys,
            )
            update_fold_progress(fold_runtime, outer_fold)

        del target_binding, feature_binding
        del transformed_train, transformed_validation, preprocessor

    bundles = load_partition_bundles(
        inner_runtime,
        joint,
        outer_fold,
        inner_fold,
        training_keys,
        validation_keys,
    )
    return derive_partition_tables(inner_runtime, bundles, joint)


def aggregate_outer_candidates(
    fold_runtime: Path,
    outer_fold: int,
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    joint: pd.DataFrame,
    *,
    require_existing: bool = False,
) -> pd.DataFrame:
    ledgers: list[pd.DataFrame] = []
    metrics: list[pd.DataFrame] = []
    for inner_fold in range(1, 5):
        inner_runtime = inner_runtime_path(fold_runtime, inner_fold)
        ledger = pd.read_csv(
            inner_runtime / "fit_ledger.csv", float_precision="round_trip"
        )
        metric = pd.read_csv(
            inner_runtime / "patient_metrics.csv", float_precision="round_trip"
        )
        if tuple(ledger.columns) != INNER_FIT_LEDGER_COLUMNS or tuple(
            metric.columns
        ) != INNER_PATIENT_METRIC_COLUMNS:
            raise PhaseBExecutionError(
                "Derived inner checkpoint schema mismatch.",
                "CHECKPOINT_SCHEMA_MISMATCH",
            )
        if len(ledger) != 129 or not ledger["joint_candidate_id"].is_unique:
            raise PhaseBExecutionError(
                "Derived inner ledger is incomplete.", "INCOMPLETE_INNER_PARTITION"
            )
        ledgers.append(ledger)
        metrics.append(metric)
    all_ledger = pd.concat(ledgers, ignore_index=True)
    all_metrics = pd.concat(metrics, ignore_index=True)
    development = outer.loc[~outer["outer_test_fold"].eq(int(outer_fold))]
    development_keys = composite_keys(development)
    expected_patient_counts = (
        development.groupby("patient_id").size().astype(int).to_dict()
    )
    summary_rows: list[dict[str, Any]] = []
    failure_rows: list[dict[str, Any]] = []

    for candidate in joint.to_dict("records"):
        candidate_id = str(candidate["joint_candidate_id"])
        fit_rows = all_ledger.loc[
            all_ledger["joint_candidate_id"].astype(str).eq(candidate_id)
        ].sort_values("inner_fold", kind="mergesort")
        patient_fragments = all_metrics.loc[
            all_metrics["joint_candidate_id"].astype(str).eq(candidate_id)
        ].copy()
        successes = int(
            sum(
                as_bool(row.fit_success) and as_bool(row.predict_success)
                for row in fit_rows.itertuples(index=False)
            )
        )
        combined: pd.DataFrame
        if not patient_fragments.empty:
            combined = (
                patient_fragments.groupby("patient_id", as_index=False, sort=True)[
                    [
                        "spectrum_count",
                        "absolute_error_sum",
                        "squared_error_sum",
                        "signed_error_sum",
                    ]
                ]
                .sum()
                .sort_values("patient_id", kind="mergesort")
            )
            combined["mae_mmol_L"] = (
                combined["absolute_error_sum"] / combined["spectrum_count"]
            )
            combined["mse_mmol2_L2"] = (
                combined["squared_error_sum"] / combined["spectrum_count"]
            )
            combined["bias_mmol_L"] = (
                combined["signed_error_sum"] / combined["spectrum_count"]
            )
        else:
            combined = pd.DataFrame()
        observed_patient_counts = (
            {
                int(row.patient_id): int(row.spectrum_count)
                for row in combined.itertuples(index=False)
            }
            if not combined.empty
            else {}
        )
        finite = bool(
            not patient_fragments.empty
            and np.isfinite(
                patient_fragments[
                    ["mae_mmol_L", "mse_mmol2_L2", "bias_mmol_L"]
                ].to_numpy(dtype=np.float64)
            ).all()
        )
        patient_fold_coverage_exact = bool(
            len(patient_fragments) == 4 * EXPECTED_PATIENTS
            and patient_fragments.groupby("patient_id").size().eq(4).all()
            and set(patient_fragments["inner_fold"].astype(int)) == {1, 2, 3, 4}
        )
        four_complete = bool(
            len(fit_rows) == 4
            and set(fit_rows["inner_fold"].astype(int)) == {1, 2, 3, 4}
        )
        spectra_predicted = int(
            pd.to_numeric(fit_rows["prediction_count"], errors="coerce")
            .fillna(0)
            .sum()
        )
        no_failures = bool(
            len(fit_rows) == 4
            and fit_rows["failure_code"].fillna("").astype(str).eq("").all()
            and pd.to_numeric(
                fit_rows["convergence_warning_count"], errors="coerce"
            )
            .fillna(0)
            .eq(0)
            .all()
        )
        valid = bool(
            four_complete
            and successes == 4
            and patient_fold_coverage_exact
            and observed_patient_counts == expected_patient_counts
            and spectra_predicted == len(development_keys)
            and finite
            and no_failures
        )
        invalid_reasons: list[str] = []
        if not four_complete:
            invalid_reasons.append("FOUR_INNER_FOLDS_NOT_COMPLETE")
        if successes != 4:
            invalid_reasons.append("INNER_FIT_OR_PREDICTION_FAILURE")
        if not patient_fold_coverage_exact:
            invalid_reasons.append("PATIENT_FOLD_METRIC_COVERAGE_FAILURE")
        if observed_patient_counts != expected_patient_counts:
            invalid_reasons.append("DEVELOPMENT_PATIENT_OOF_COVERAGE_FAILURE")
        if spectra_predicted != len(development_keys):
            invalid_reasons.append("DEVELOPMENT_SPECTRUM_OOF_COVERAGE_FAILURE")
        if not finite:
            invalid_reasons.append("NONFINITE_OR_MISSING_METRICS")
        if not no_failures:
            invalid_reasons.append("FROZEN_FAILURE_POLICY")
        summary_rows.append(
            {
                "outer_fold": outer_fold,
                "joint_candidate_id": candidate_id,
                "pipeline_id": str(candidate["pipeline_id"]),
                "model_config_id": str(candidate["model_config_id"]),
                "model_family": str(candidate["model_family"]),
                "four_inner_folds_completed": four_complete,
                "successful_inner_folds": successes,
                "failed_inner_folds": 4 - successes,
                "development_patients_with_metrics": int(
                    patient_fragments["patient_id"].nunique()
                )
                if not patient_fragments.empty
                else 0,
                "development_spectra_predicted": spectra_predicted,
                "candidate_valid": valid,
                # Frozen Phase A aggregation directly averages the patient rows
                # produced by all four inner partitions. Phase B therefore uses
                # the 4 x 35 patient-fold rows (each partition has all patients),
                # without rounding or an added spectrum-count weighting rule.
                "patient_balanced_mae_mmol_L": float(
                    patient_fragments["mae_mmol_L"].mean()
                )
                if valid
                else "",
                "patient_balanced_rmse_mmol_L": float(
                    np.sqrt(patient_fragments["mse_mmol2_L2"].mean())
                )
                if valid
                else "",
                "mean_patient_bias_mmol_L": float(
                    patient_fragments["bias_mmol_L"].mean()
                )
                if valid
                else "",
                "preprocessing_complexity_rank": int(
                    candidate["preprocessing_complexity_rank"]
                ),
                "model_family_complexity_rank": int(
                    candidate["model_family_complexity_rank"]
                ),
                "within_family_rank": int(candidate["within_family_rank"]),
                "combined_prediction_hash": hash_strings(
                    fit_rows["prediction_hash"].astype(str).tolist()
                )
                if valid
                else "",
                "invalid_reason": ";".join(invalid_reasons),
            }
        )
        for row in fit_rows.itertuples(index=False):
            failure_code = (
                ""
                if pd.isna(row.failure_code)
                else str(row.failure_code).strip()
            )
            if failure_code:
                failure_rows.append(
                    {
                        "outer_fold": int(row.outer_fold),
                        "inner_fold": int(row.inner_fold),
                        "joint_candidate_id": str(row.joint_candidate_id),
                        "pipeline_id": str(row.pipeline_id),
                        "model_config_id": str(row.model_config_id),
                        "failure_scope": "INNER_CANDIDATE",
                        "failure_stage": "PREPROCESS_FIT_TRANSFORM_OR_MODEL_FIT_PREDICT",
                        "exception_type": "RECORDED_CANDIDATE_FAILURE",
                        "failure_code": failure_code,
                        "failure_message": str(row.failure_message),
                        "warning_category": "ConvergenceWarning"
                        if failure_code == "MODEL_CONVERGENCE_WARNING"
                        else "",
                        "warning_message": str(row.failure_message)
                        if failure_code == "MODEL_CONVERGENCE_WARNING"
                        else "",
                        "affected_spectrum_count": int(
                            row.validation_spectrum_count
                        ),
                        "timestamp_utc": str(row.completed_at_utc),
                    }
                )

    summary = pd.DataFrame(summary_rows, columns=list(CANDIDATE_SUMMARY_COLUMNS))
    if (
        len(summary) != 129
        or summary["joint_candidate_id"].astype(str).tolist()
        != joint["joint_candidate_id"].astype(str).tolist()
    ):
        raise PhaseBExecutionError(
            "Candidate summary must preserve all 129 registry rows in order.",
            "CANDIDATE_SUMMARY_FAILURE",
        )
    write_or_validate_csv(
        fold_runtime / "inner_candidate_summary.csv",
        summary,
        require_existing=require_existing,
    )
    failure_frame = pd.DataFrame(failure_rows, columns=list(FAILURE_LOG_COLUMNS))
    write_or_validate_csv(
        fold_runtime / "inner_failure_log.csv",
        failure_frame,
        require_existing=require_existing,
    )
    return summary


def validate_all_inner_evidence(
    fold_runtime: Path,
    outer_fold: int,
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    joint: pd.DataFrame,
) -> pd.DataFrame:
    """Revalidate all 516 immutable bundles and every derived inner table."""

    outer_test_keys = composite_keys(
        outer.loc[outer["outer_test_fold"].eq(int(outer_fold))]
    )
    for inner_fold in range(1, 5):
        block = inner.loc[inner["outer_fold"].eq(int(outer_fold))]
        validation = block.loc[
            block["inner_validation_fold"].eq(int(inner_fold))
        ]
        training = block.loc[
            ~block["inner_validation_fold"].eq(int(inner_fold))
        ]
        training_keys = composite_keys(training)
        validation_keys = composite_keys(validation)
        if (
            training_keys & validation_keys
            or training_keys & outer_test_keys
            or validation_keys & outer_test_keys
        ):
            raise PhaseBExecutionError(
                "Checkpoint evidence membership overlaps a prohibited partition.",
                "CHECKPOINT_MEMBERSHIP_FAILURE",
            )
        inner_runtime = inner_runtime_path(fold_runtime, inner_fold)
        bundles = load_partition_bundles(
            inner_runtime,
            joint,
            int(outer_fold),
            inner_fold,
            training_keys,
            validation_keys,
        )
        if len(bundles) != 129:
            raise PhaseBExecutionError(
                "All 129 candidate bundles are required in every inner fold.",
                "INCOMPLETE_INNER_PARTITION",
            )
        ordered_ids = joint["joint_candidate_id"].astype(str).tolist()
        ledgers = [bundles[candidate_id]["ledger"] for candidate_id in ordered_ids]
        metrics = [
            row
            for candidate_id in ordered_ids
            for row in bundles[candidate_id]["patient_metrics"]
        ]
        ledger_frame = pd.DataFrame(ledgers).loc[
            :, list(INNER_FIT_LEDGER_COLUMNS)
        ]
        metric_frame = pd.DataFrame(
            metrics, columns=list(INNER_PATIENT_METRIC_COLUMNS)
        )
        write_or_validate_csv(
            inner_runtime / "fit_ledger.csv",
            ledger_frame,
            require_existing=True,
        )
        write_or_validate_csv(
            inner_runtime / "patient_metrics.csv",
            metric_frame,
            require_existing=True,
        )
    return aggregate_outer_candidates(
        fold_runtime,
        int(outer_fold),
        outer,
        inner,
        joint,
        require_existing=True,
    )


def select_and_freeze_rank_one(
    fold_runtime: Path,
    outer_fold: int,
    summary: pd.DataFrame,
    selector_module: Any,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Rank all valid candidates with the hash-gated frozen implementation."""

    if len(summary) != 129 or summary["joint_candidate_id"].duplicated().any():
        raise PhaseBExecutionError(
            "Selection requires the complete 129-candidate summary.",
            "INCOMPLETE_CANDIDATE_SUMMARY",
        )
    ranked = selector_module.select_ranked_candidates(summary)
    if ranked.empty:
        raise PhaseBExecutionError(
            "No valid candidate is available for outer refit.",
            "NO_VALID_CANDIDATE",
        )
    ranked = ranked.reset_index(drop=True)
    expected_ranks = list(range(1, len(ranked) + 1))
    valid_ids = set(
        summary.loc[
            summary["candidate_valid"].map(as_bool), "joint_candidate_id"
        ].astype(str)
    )
    if (
        ranked["selection_rank"].astype(int).tolist() != expected_ranks
        or ranked["joint_candidate_id"].duplicated().any()
        or set(ranked["joint_candidate_id"].astype(str)) != valid_ids
        or not np.isfinite(
            ranked[
                [
                    "patient_balanced_mae_mmol_L",
                    "patient_balanced_rmse_mmol_L",
                    "mean_patient_bias_mmol_L",
                ]
            ].to_numpy(dtype=np.float64)
        ).all()
    ):
        raise PhaseBExecutionError(
            "Frozen candidate ranking is structurally invalid.",
            "CANDIDATE_RANKING_FAILURE",
        )
    write_or_validate_csv(fold_runtime / "candidate_ranking.csv", ranked)
    winner = ranked.iloc[0].to_dict()
    selection = json_safe(
        {
            "outer_fold": int(outer_fold),
            "selected_rank": 1,
            "selected_joint_candidate_id": str(winner["joint_candidate_id"]),
            "selected_pipeline_id": str(winner["pipeline_id"]),
            "selected_model_config_id": str(winner["model_config_id"]),
            "patient_balanced_mae_mmol_L": float(
                winner["patient_balanced_mae_mmol_L"]
            ),
            "patient_balanced_rmse_mmol_L": float(
                winner["patient_balanced_rmse_mmol_L"]
            ),
            "mean_patient_bias_mmol_L": float(winner["mean_patient_bias_mmol_L"]),
            "tie_tolerance": TIE_TOLERANCE,
            "selection_hierarchy": SELECTION_ORDER_TEXT,
            "valid_candidates": int(len(ranked)),
            "candidate_summary_sha256": sha256(
                fold_runtime / "inner_candidate_summary.csv"
            ),
            "candidate_ranking_sha256": sha256(
                fold_runtime / "candidate_ranking.csv"
            ),
            "selection_uses_outer_test_reference": False,
            "fallback_candidate_authorized": False,
            "selected_at_utc": utc_now(),
        }
    )
    selection_path = fold_runtime / "outer_selection.json"
    if selection_path.exists():
        existing = json.loads(selection_path.read_text(encoding="utf-8"))
        comparable = dict(existing)
        comparable.pop("selected_at_utc", None)
        expected = dict(selection)
        expected.pop("selected_at_utc", None)
        if comparable != expected:
            raise PhaseBExecutionError(
                "Existing outer selection differs from recomputed rank 1.",
                "SELECTION_CHECKPOINT_MISMATCH",
            )
        return ranked, existing
    atomic_json(selection_path, selection, create_only=True)
    if json.loads(selection_path.read_text(encoding="utf-8")) != selection:
        raise PhaseBExecutionError(
            "Outer selection failed JSON round-trip validation.",
            "SELECTION_CHECKPOINT_MISMATCH",
        )
    return ranked, selection


def postselection_artifacts(fold_runtime: Path) -> list[Path]:
    names = (
        "refit_intent.json",
        "outer_refit_audit.json",
        "outer_refit_failure.json",
        "outer_predictions_unreferenced.csv",
        "outer_prediction_lock.sha256",
    )
    return [fold_runtime / name for name in names if (fold_runtime / name).exists()]


def validate_prediction_frame(
    frame: pd.DataFrame,
    test_meta: pd.DataFrame,
    outer_fold: int,
    selection: dict[str, Any],
    preprocessing_state_hash: str,
    model_state_hash: str,
) -> None:
    expected_rows = OUTER_COUNTS[int(outer_fold)]["test"]
    integer_order = pd.to_numeric(
        frame["prediction_order"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    integer_sources = pd.to_numeric(
        frame["source_row"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    integer_patients = pd.to_numeric(
        frame["patient_id"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    integer_folds = pd.to_numeric(
        frame["outer_fold"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    identifier_columns = ["spectrum_id", "source_row", "patient_id"]
    expected_identifiers = test_meta.loc[:, identifier_columns].reset_index(drop=True)
    observed_identifiers = frame.loc[:, identifier_columns].copy()
    observed_identifiers["source_row"] = integer_sources.astype(np.int64)
    observed_identifiers["patient_id"] = integer_patients.astype(np.int64)
    predictions = pd.to_numeric(
        frame["prediction_glucose_mmol_L"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    passed = bool(
        tuple(frame.columns) == OUTER_PREDICTION_COLUMNS
        and len(frame) == expected_rows
        and frame["spectrum_id"].is_unique
        and frame["source_row"].is_unique
        and np.isfinite(integer_order).all()
        and np.all(integer_order == np.floor(integer_order))
        and integer_order.astype(np.int64).tolist()
        == list(range(1, expected_rows + 1))
        and np.isfinite(integer_sources).all()
        and np.all(integer_sources == np.floor(integer_sources))
        and np.isfinite(integer_patients).all()
        and np.all(integer_patients == np.floor(integer_patients))
        and np.isfinite(integer_folds).all()
        and np.all(integer_folds == np.floor(integer_folds))
        and set(integer_folds.astype(np.int64)) == {int(outer_fold)}
        and observed_identifiers.equals(expected_identifiers)
        and np.isfinite(predictions).all()
        and set(frame["selected_joint_candidate_id"].astype(str))
        == {str(selection["selected_joint_candidate_id"])}
        and set(frame["selected_pipeline_id"].astype(str))
        == {str(selection["selected_pipeline_id"])}
        and set(frame["selected_model_config_id"].astype(str))
        == {str(selection["selected_model_config_id"])}
        and set(frame["preprocessing_state_hash"].astype(str))
        == {str(preprocessing_state_hash)}
        and set(frame["model_state_hash"].astype(str)) == {str(model_state_hash)}
    )
    prohibited = (
        "reference",
        "residual",
        "absolute_error",
        "squared_error",
        "performance",
    )
    if not passed or any(
        token in column.lower() for column in frame.columns for token in prohibited
    ):
        raise PhaseBExecutionError(
            "Reference-free outer prediction artifact validation failed.",
            "OUTER_PREDICTION_VALIDATION_FAILURE",
        )


def execute_selected_outer_refit(
    root: Path,
    fold_runtime: Path,
    outer_fold: int,
    outer: pd.DataFrame,
    models: pd.DataFrame,
    spectra: np.ndarray,
    axis: np.ndarray,
    preprocessor_class: type[Any],
    model_class: type[Any],
    selection: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Perform exactly one selected development refit and reference-free prediction."""

    global PREPROCESSING_FIT_COUNT, PREPROCESSING_TRANSFORM_COUNT
    global MODEL_FIT_COUNT, PREDICTION_COUNT

    if postselection_artifacts(fold_runtime):
        raise PhaseBExecutionError(
            "A prior refit/prediction intent exists without a completed lock; "
            "manual review is required and automatic retry is prohibited.",
            "AMBIGUOUS_POSTSELECTION_STATE",
        )
    intent = {
        "outer_fold": int(outer_fold),
        "selected_rank": 1,
        "selected_joint_candidate_id": selection["selected_joint_candidate_id"],
        "selected_pipeline_id": selection["selected_pipeline_id"],
        "selected_model_config_id": selection["selected_model_config_id"],
        "selection_sha256": sha256(fold_runtime / "outer_selection.json"),
        "refit_attempts_authorized": 1,
        "fallback_authorized": False,
        "status": "IRREVERSIBLE_REFIT_INTENT",
        "created_at_utc": utc_now(),
    }
    atomic_json(fold_runtime / "refit_intent.json", intent, create_only=True)
    atomic_json(
        fold_runtime / "checkpoint_state.json",
        {
            "outer_fold": int(outer_fold),
            "status": "OUTER_REFIT_INTENT_COMMITTED",
            "completed_candidate_partitions": 129 * 4,
            "expected_candidate_partitions": 129 * 4,
            "selected_joint_candidate_id": selection[
                "selected_joint_candidate_id"
            ],
            "updated_at_utc": utc_now(),
        },
    )

    development_meta = (
        outer.loc[
            ~outer["outer_test_fold"].eq(int(outer_fold)),
            ["spectrum_id", "source_row", "patient_id"],
        ]
        .sort_values("spectrum_id", kind="mergesort")
        .reset_index(drop=True)
    )
    if (
        len(development_meta) != OUTER_COUNTS[int(outer_fold)]["development"]
        or len(composite_keys(development_meta)) != len(development_meta)
    ):
        raise PhaseBExecutionError(
            "Outer-development membership is invalid.",
            "OUTER_DEVELOPMENT_MEMBERSHIP_FAILURE",
        )
    X_development_raw = np.asarray(
        spectra[development_meta["source_row"].to_numpy(dtype=np.int64)],
        dtype=np.float64,
    )
    development_ids = development_meta["spectrum_id"].to_numpy(dtype=str)
    development_rows = development_meta["source_row"].to_numpy(dtype=np.int64)
    development_patients = development_meta["patient_id"].to_numpy(dtype=np.int64)
    configuration_rows = models.loc[
        models["model_config_id"]
        .astype(str)
        .eq(str(selection["selected_model_config_id"]))
    ]
    if len(configuration_rows) != 1:
        raise PhaseBExecutionError(
            "Selected model configuration is not unique.",
            "SELECTED_CONFIGURATION_FAILURE",
        )
    configuration = configuration_rows.iloc[0].to_dict()
    started_at = utc_now()
    started = time.perf_counter()
    try:
        preprocessor = preprocessor_class(
            str(selection["selected_pipeline_id"]),
            axis,
            "OUTER_DEVELOPMENT_REFIT",
            int(outer_fold),
            None,
            root,
        )
        PREPROCESSING_FIT_COUNT += 1
        with threadpool_limits(limits=1):
            preprocessor.fit(
                X_development_raw,
                development_ids,
                development_rows,
                development_patients,
            )
        PREPROCESSING_TRANSFORM_COUNT += 1
        transformed_development, feature_binding = (
            preprocessor.transform_training_and_bind(
                X_development_raw,
                development_ids,
                development_rows,
                development_patients,
            )
        )
        model = model_class(
            configuration,
            "OUTER_DEVELOPMENT_REFIT",
            int(outer_fold),
            None,
            root,
        )
        target_binding = model.load_development_target_binding()
        MODEL_FIT_COUNT += 1
        with threadpool_limits(limits=1):
            model.fit(
                transformed_development,
                development_ids,
                development_rows,
                development_patients,
                feature_binding,
                target_binding,
            )
        preprocessing_state_hash = str(
            preprocessor.phase_b_bound_shared_state_hash
        )
        model_state_hash = str(model.phase_b_bound_model_state_hash)
        del target_binding, feature_binding, transformed_development
        del X_development_raw, configuration

        test_meta, X_test_raw = load_outer_test_features_only(
            outer, spectra, int(outer_fold)
        )
        preprocessing_state_before = str(
            preprocessor.phase_b_bound_shared_state_hash
        )
        PREPROCESSING_TRANSFORM_COUNT += 1
        with threadpool_limits(limits=1):
            transformed_test = preprocessor.transform(X_test_raw)
        if (
            str(preprocessor.phase_b_bound_shared_state_hash)
            != preprocessing_state_before
        ):
            raise PhaseBExecutionError(
                "Outer-test transformation changed preprocessing state.",
                "PREPROCESSING_STATE_MUTATED",
            )
        model_state_before = str(model.phase_b_bound_model_state_hash)
        PREDICTION_COUNT += 1
        with threadpool_limits(limits=1):
            predictions = np.asarray(
                model.predict(transformed_test), dtype=np.float64
            ).reshape(-1)
        if str(model.phase_b_bound_model_state_hash) != model_state_before:
            raise PhaseBExecutionError(
                "Outer-test prediction changed model state.",
                "MODEL_STATE_MUTATED",
            )
        prediction_frame = test_meta.copy()
        prediction_frame["outer_fold"] = int(outer_fold)
        prediction_frame["selected_joint_candidate_id"] = selection[
            "selected_joint_candidate_id"
        ]
        prediction_frame["selected_pipeline_id"] = selection[
            "selected_pipeline_id"
        ]
        prediction_frame["selected_model_config_id"] = selection[
            "selected_model_config_id"
        ]
        prediction_frame["prediction_glucose_mmol_L"] = predictions
        prediction_frame["prediction_order"] = np.arange(
            1, len(prediction_frame) + 1, dtype=np.int64
        )
        prediction_frame["preprocessing_state_hash"] = preprocessing_state_hash
        prediction_frame["model_state_hash"] = model_state_hash
        prediction_frame = prediction_frame.loc[:, list(OUTER_PREDICTION_COLUMNS)]
        validate_prediction_frame(
            prediction_frame,
            test_meta,
            int(outer_fold),
            selection,
            preprocessing_state_hash,
            model_state_hash,
        )
        refit_audit = json_safe(
            {
                "outer_fold": int(outer_fold),
                "status": "PASS",
                "selected_rank": 1,
                "selected_joint_candidate_id": selection[
                    "selected_joint_candidate_id"
                ],
                "selected_pipeline_id": selection["selected_pipeline_id"],
                "selected_model_config_id": selection[
                    "selected_model_config_id"
                ],
                "development_spectra": len(development_meta),
                "development_patients": int(
                    development_meta["patient_id"].nunique()
                ),
                "development_identity_hash": canonical_identity_hash(
                    composite_keys(development_meta)
                ),
                "outer_test_spectra": len(test_meta),
                "outer_test_patients": int(test_meta["patient_id"].nunique()),
                "outer_test_identity_hash": canonical_identity_hash(
                    composite_keys(test_meta)
                ),
                "spectrum_overlap": len(
                    composite_keys(development_meta) & composite_keys(test_meta)
                ),
                "preprocessing_state_hash": preprocessing_state_hash,
                "model_state_hash": model_state_hash,
                "prediction_hash": hash_array(predictions),
                "outer_test_reference_loaded": False,
                "outer_test_performance_calculated": False,
                "refit_attempt_count": 1,
                "fallback_used": False,
                "started_at_utc": started_at,
                "completed_at_utc": utc_now(),
                "elapsed_seconds": round(time.perf_counter() - started, 9),
            }
        )
        if refit_audit["spectrum_overlap"] != 0:
            raise PhaseBExecutionError(
                "Outer development/test spectrum overlap is prohibited.",
                "OUTER_SPECTRUM_OVERLAP",
            )
        del transformed_test, X_test_raw, predictions, model, preprocessor
        return prediction_frame, refit_audit
    except Exception as exc:
        failure = {
            "outer_fold": int(outer_fold),
            "status": "REVIEW_REQUIRED",
            "failure_code": exception_code(exc),
            "failure_type": type(exc).__name__,
            "failure_message": str(exc),
            "selected_joint_candidate_id": selection[
                "selected_joint_candidate_id"
            ],
            "fallback_used": False,
            "automatic_retry_permitted": False,
            "started_at_utc": started_at,
            "failed_at_utc": utc_now(),
        }
        atomic_json(fold_runtime / "outer_refit_failure.json", failure, create_only=True)
        atomic_json(
            fold_runtime / "checkpoint_state.json",
            {
                "outer_fold": int(outer_fold),
                "status": "REVIEW_REQUIRED_AFTER_REFIT_INTENT",
                "selected_joint_candidate_id": selection[
                    "selected_joint_candidate_id"
                ],
                "failure_code": exception_code(exc),
                "updated_at_utc": utc_now(),
            },
        )
        raise PhaseBExecutionError(
            "Selected rank-1 refit/prediction failed after immutable intent; "
            "automatic retry and fallback are prohibited.",
            "OUTER_REFIT_REVIEW_REQUIRED",
        ) from exc


def project_relative_posix(root: Path, path: Path) -> str:
    resolved_root = root.resolve()
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(resolved_root).as_posix()
    except ValueError as exc:
        raise PhaseBExecutionError(
            f"Lock member is outside the project root: {path}",
            "UNSAFE_LOCK_MEMBER",
        ) from exc
    if not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise PhaseBExecutionError(
            f"Unsafe lock member: {relative}", "UNSAFE_LOCK_MEMBER"
        )
    return relative


def expected_fold_runtime_files(root: Path, fold_runtime: Path) -> set[Path]:
    joint = pd.read_csv(
        root / "02_audit" / "joint_preprocessing_model_registry.csv",
        usecols=["joint_candidate_id"],
        dtype={"joint_candidate_id": str},
    )
    candidate_ids = joint["joint_candidate_id"].astype(str).tolist()
    if len(candidate_ids) != 129 or len(set(candidate_ids)) != 129:
        raise PhaseBExecutionError(
            "Frozen joint registry cannot define the lock inventory.",
            "LOCK_INVENTORY_FAILURE",
        )
    expected = {
        fold_runtime / "run_manifest.json",
        fold_runtime / "environment.json",
        fold_runtime / "checkpoint_state.json",
        fold_runtime / "inner_candidate_summary.csv",
        fold_runtime / "inner_failure_log.csv",
        fold_runtime / "candidate_ranking.csv",
        fold_runtime / "outer_selection.json",
        fold_runtime / "refit_intent.json",
        fold_runtime / "outer_refit_audit.json",
        fold_runtime / "outer_predictions_unreferenced.csv",
    }
    for inner_fold in range(1, 5):
        inner_runtime = inner_runtime_path(fold_runtime, inner_fold)
        expected.update(
            {
                inner_runtime / "fit_ledger.csv",
                inner_runtime / "patient_metrics.csv",
            }
        )
        expected.update(
            bundle_path(inner_runtime, candidate_id) for candidate_id in candidate_ids
        )
        for marker in inner_runtime.glob("pipeline_*_failure.json"):
            match = re.fullmatch(r"pipeline_(.+)_failure\.json", marker.name)
            if match is None or match.group(1) not in EXPECTED_PIPELINES:
                raise PhaseBExecutionError(
                    f"Unexpected pipeline failure marker: {marker}",
                    "LOCK_INVENTORY_FAILURE",
                )
            document = json.loads(marker.read_text(encoding="utf-8"))
            ledger = pd.read_csv(
                inner_runtime / "fit_ledger.csv", float_precision="round_trip"
            )
            pipeline_rows = ledger.loc[
                ledger["pipeline_id"].astype(str).eq(match.group(1))
            ]
            marker_code = str(document.get("failure_code", ""))
            marker_valid = bool(
                int(document.get("outer_fold", -1))
                == int(fold_runtime.name.rsplit("_", 1)[-1])
                and int(document.get("inner_fold", -1)) == inner_fold
                and document.get("pipeline_id") == match.group(1)
                and marker_code in CANDIDATE_FAILURE_CODES
                and len(pipeline_rows) > 0
                and pipeline_rows["failure_code"]
                .fillna("")
                .astype(str)
                .eq(marker_code)
                .all()
                and not pipeline_rows["fit_success"].map(as_bool).any()
            )
            if not marker_valid:
                raise PhaseBExecutionError(
                    f"Pipeline failure marker is not reconciled: {marker}",
                    "LOCK_INVENTORY_FAILURE",
                )
            expected.add(marker)
    return {path.resolve() for path in expected}


def validate_fold_runtime_inventory(root: Path, fold_runtime: Path) -> set[Path]:
    expected_files = expected_fold_runtime_files(root, fold_runtime)
    lock_path = (fold_runtime / "outer_prediction_lock.sha256").resolve()
    actual_files = {
        path.resolve()
        for path in fold_runtime.rglob("*")
        if path.is_file() and path.resolve() != lock_path
    }
    expected_directories = {
        fold_runtime.resolve(),
        (fold_runtime / ".staging").resolve(),
        *{
            inner_runtime_path(fold_runtime, inner_fold).resolve()
            for inner_fold in range(1, 5)
        },
        *{
            (inner_runtime_path(fold_runtime, inner_fold) / "candidates").resolve()
            for inner_fold in range(1, 5)
        },
    }
    actual_directories = {
        path.resolve() for path in fold_runtime.rglob("*") if path.is_dir()
    } | {fold_runtime.resolve()}
    staging_entries = list((fold_runtime / ".staging").iterdir())
    if (
        actual_files != expected_files
        or actual_directories != expected_directories
        or staging_entries
    ):
        missing = sorted(str(path) for path in expected_files - actual_files)
        extra = sorted(str(path) for path in actual_files - expected_files)
        unexpected_directories = sorted(
            str(path) for path in actual_directories - expected_directories
        )
        raise PhaseBExecutionError(
            "Fold runtime inventory is not exact before locking: "
            f"missing={missing}, extra={extra}, "
            f"unexpected_directories={unexpected_directories}, "
            f"staging_entries={[entry.name for entry in staging_entries]}",
            "LOCK_INVENTORY_FAILURE",
        )
    return expected_files


def fold_lock_member_paths(root: Path, fold_runtime: Path) -> list[Path]:
    lock_path = fold_runtime / "outer_prediction_lock.sha256"
    runtime_members = sorted(
        validate_fold_runtime_inventory(root, fold_runtime),
        key=lambda value: value.as_posix(),
    )
    governed_members = [root / relative for relative in EXPECTED_HASHES]
    additional = [Path(__file__).resolve(), root / PREFLIGHT_RELATIVE]
    unique = {path.resolve(): path.resolve() for path in runtime_members + governed_members + additional}
    return sorted(unique.values(), key=lambda value: project_relative_posix(root, value))


def verify_lock_roots(root: Path, fold_runtime: Path) -> None:
    manifest = json.loads(
        (fold_runtime / "run_manifest.json").read_text(encoding="utf-8")
    )
    if (
        safe_source_snapshot(root) != EXPECTED_HASHES
        or sha256(Path(__file__).resolve())
        != manifest.get("script_25_sha256")
        or sha256(root / PREFLIGHT_RELATIVE)
        != manifest.get("preflight_v2_sha256")
    ):
        raise PhaseBExecutionError(
            "A governed lock root differs from the immutable run identity.",
            "LOCK_ROOT_MISMATCH",
        )


def build_fold_lock_entries(root: Path, fold_runtime: Path) -> dict[str, str]:
    verify_lock_roots(root, fold_runtime)
    entries: dict[str, str] = {}
    for path in fold_lock_member_paths(root, fold_runtime):
        if not path.is_file():
            raise PhaseBExecutionError(
                f"Required lock member is missing: {path}", "MISSING_LOCK_MEMBER"
            )
        member = project_relative_posix(root, path)
        if member in entries:
            raise PhaseBExecutionError(
                f"Duplicate lock member: {member}", "DUPLICATE_LOCK_MEMBER"
            )
        entries[member] = sha256(path)
    if not entries:
        raise PhaseBExecutionError("Outer lock would be empty.", "EMPTY_LOCK")
    verify_lock_roots(root, fold_runtime)
    return entries


def serialize_lock(entries: dict[str, str]) -> str:
    return "".join(f"{digest}  {member}\n" for member, digest in sorted(entries.items()))


def read_project_lock(root: Path, path: Path) -> dict[str, str]:
    if not path.is_file():
        raise PhaseBExecutionError(f"Missing lock sidecar: {path}", "MISSING_LOCK")
    entries: dict[str, str] = {}
    for line_number, raw in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        match = re.fullmatch(r"([0-9a-f]{64})  ([^\\]+)", raw)
        if match is None:
            raise PhaseBExecutionError(
                f"Malformed lock line {line_number}: {raw!r}", "INVALID_LOCK"
            )
        digest, member = match.groups()
        member_path = Path(member)
        if (
            member in entries
            or member_path.is_absolute()
            or ".." in member_path.parts
            or member_path.as_posix() != member
        ):
            raise PhaseBExecutionError(
                f"Unsafe or duplicate lock member: {member}", "INVALID_LOCK"
            )
        resolved = (root / member_path).resolve()
        try:
            resolved.relative_to(root.resolve())
        except ValueError as exc:
            raise PhaseBExecutionError(
                f"Lock member escapes project root: {member}", "INVALID_LOCK"
            ) from exc
        entries[member] = digest
    if not entries:
        raise PhaseBExecutionError("Outer prediction lock is empty.", "INVALID_LOCK")
    return entries


def validate_lock_entries(
    root: Path, fold_runtime: Path, entries: dict[str, str]
) -> None:
    verify_lock_roots(root, fold_runtime)
    expected_members = {
        project_relative_posix(root, path)
        for path in fold_lock_member_paths(root, fold_runtime)
    }
    if set(entries) != expected_members:
        raise PhaseBExecutionError(
            "Outer prediction lock member set is not exact.",
            "LOCK_MEMBER_SET_MISMATCH",
        )
    mismatches: dict[str, dict[str, str]] = {}
    for member, digest in entries.items():
        path = root / member
        observed = sha256(path) if path.is_file() else "MISSING"
        if observed != digest:
            mismatches[member] = {"expected": digest, "observed": observed}
    if mismatches:
        raise PhaseBExecutionError(
            f"Outer prediction lock hash mismatch: {mismatches}",
            "LOCK_HASH_MISMATCH",
        )
    verify_lock_roots(root, fold_runtime)


def publish_outer_prediction_lock(
    root: Path,
    fold_runtime: Path,
    outer_fold: int,
    prediction_frame: pd.DataFrame,
    refit_audit: dict[str, Any],
    test_meta: pd.DataFrame,
    selection: dict[str, Any],
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    joint: pd.DataFrame,
    expected_summary: pd.DataFrame,
) -> dict[str, str]:
    """Publish all fold evidence, then publish the lock as the final commit marker."""

    prediction_path = fold_runtime / "outer_predictions_unreferenced.csv"
    refit_path = fold_runtime / "outer_refit_audit.json"
    lock_path = fold_runtime / "outer_prediction_lock.sha256"
    if prediction_path.exists() or refit_path.exists() or lock_path.exists():
        raise PhaseBExecutionError(
            "Outer prediction publication target already exists.",
            "OUTER_PUBLICATION_ALREADY_EXISTS",
        )
    validate_prediction_frame(
        prediction_frame,
        test_meta,
        int(outer_fold),
        selection,
        str(refit_audit["preprocessing_state_hash"]),
        str(refit_audit["model_state_hash"]),
    )
    atomic_csv(prediction_path, prediction_frame, create_only=True)
    reloaded_predictions = pd.read_csv(
        prediction_path,
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    )
    validate_prediction_frame(
        reloaded_predictions,
        test_meta,
        int(outer_fold),
        selection,
        str(refit_audit["preprocessing_state_hash"]),
        str(refit_audit["model_state_hash"]),
    )
    if hash_array(
        pd.to_numeric(
            reloaded_predictions["prediction_glucose_mmol_L"], errors="raise"
        ).to_numpy(dtype=np.float64)
    ) != str(refit_audit["prediction_hash"]):
        raise PhaseBExecutionError(
            "Reloaded prediction values differ from the in-memory frozen vector.",
            "OUTER_PREDICTION_ROUND_TRIP_FAILURE",
        )
    atomic_json(refit_path, refit_audit, create_only=True)
    if json.loads(refit_path.read_text(encoding="utf-8")) != refit_audit:
        raise PhaseBExecutionError(
            "Outer refit audit failed round-trip validation.",
            "OUTER_REFIT_AUDIT_FAILURE",
        )
    revalidated_summary = validate_all_inner_evidence(
        fold_runtime, int(outer_fold), outer, inner, joint
    )
    if revalidated_summary.to_csv(
        index=False, lineterminator="\n"
    ) != expected_summary.to_csv(index=False, lineterminator="\n"):
        raise PhaseBExecutionError(
            "Candidate evidence changed before prediction locking.",
            "CANDIDATE_EVIDENCE_CHANGED",
        )
    validated_runtime_hashes = {
        project_relative_posix(root, path): sha256(path)
        for path in fold_runtime.rglob("*")
        if path.is_file()
        and path.name not in {
            "checkpoint_state.json",
            "outer_prediction_lock.sha256",
        }
    }
    run_manifest = json.loads(
        (fold_runtime / "run_manifest.json").read_text(encoding="utf-8")
    )
    if (
        source_snapshot(root) != EXPECTED_HASHES
        or sha256(Path(__file__).resolve())
        != run_manifest.get("script_25_sha256")
        or sha256(root / PREFLIGHT_RELATIVE)
        != run_manifest.get("preflight_v2_sha256")
    ):
        raise PhaseBExecutionError(
            "A governed source, Script 25, or Preflight V2 changed before "
            "prediction locking.",
            "GOVERNANCE_CHANGED_BEFORE_LOCK",
        )
    checkpoint = {
        "outer_fold": int(outer_fold),
        "status": "COMPLETE_AND_LOCKED",
        "completed_candidate_partitions": 129 * 4,
        "expected_candidate_partitions": 129 * 4,
        "selected_joint_candidate_id": selection["selected_joint_candidate_id"],
        "outer_prediction_rows": len(prediction_frame),
        "outer_prediction_sha256": sha256(prediction_path),
        "outer_refit_audit_sha256": sha256(refit_path),
        "lock_commit_marker": "outer_prediction_lock.sha256",
        "lock_written_last": True,
        "outer_test_reference_loaded": False,
        "outer_test_performance_calculated": False,
        "completed_at_utc": utc_now(),
    }
    atomic_json(fold_runtime / "checkpoint_state.json", checkpoint)
    entries = build_fold_lock_entries(root, fold_runtime)
    if any(entries.get(member) != digest for member, digest in validated_runtime_hashes.items()):
        raise PhaseBExecutionError(
            "Validated runtime evidence changed before lock construction.",
            "CANDIDATE_EVIDENCE_CHANGED",
        )
    lock_text = serialize_lock(entries)
    _atomic_text(lock_path, lock_text, create_only=True)
    try:
        reloaded_entries = read_project_lock(root, lock_path)
        if reloaded_entries != entries:
            raise PhaseBExecutionError(
                "Outer prediction lock failed round-trip validation.",
                "LOCK_ROUND_TRIP_FAILURE",
            )
        validate_lock_entries(root, fold_runtime, reloaded_entries)
    except Exception:
        # The lock is the sole commit marker. Removing only a newly created,
        # invalid marker leaves all prior evidence for explicit manual review.
        lock_path.unlink(missing_ok=True)
        raise
    return entries


def validate_locked_fold(
    root: Path,
    fold_runtime: Path,
    outer_fold: int,
    outer: pd.DataFrame,
    summary: pd.DataFrame,
    selector_module: Any,
) -> dict[str, Any]:
    lock_path = fold_runtime / "outer_prediction_lock.sha256"
    entries = read_project_lock(root, lock_path)
    validate_lock_entries(root, fold_runtime, entries)
    checkpoint = json.loads(
        (fold_runtime / "checkpoint_state.json").read_text(encoding="utf-8")
    )
    refit = json.loads(
        (fold_runtime / "outer_refit_audit.json").read_text(encoding="utf-8")
    )
    selection = json.loads(
        (fold_runtime / "outer_selection.json").read_text(encoding="utf-8")
    )
    intent = json.loads(
        (fold_runtime / "refit_intent.json").read_text(encoding="utf-8")
    )
    ranked_saved = pd.read_csv(
        fold_runtime / "candidate_ranking.csv", float_precision="round_trip"
    )
    ranked_recomputed = selector_module.select_ranked_candidates(summary).reset_index(
        drop=True
    )
    if ranked_saved.to_csv(index=False, lineterminator="\n") != ranked_recomputed.to_csv(
        index=False, lineterminator="\n"
    ):
        raise PhaseBExecutionError(
            "Locked candidate ranking does not recompute exactly.",
            "LOCKED_RANKING_MISMATCH",
        )
    test_meta = (
        outer.loc[
            outer["outer_test_fold"].eq(int(outer_fold)),
            ["spectrum_id", "source_row", "patient_id"],
        ]
        .sort_values("source_row", kind="mergesort")
        .reset_index(drop=True)
    )
    predictions = pd.read_csv(
        fold_runtime / "outer_predictions_unreferenced.csv",
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    )
    validate_prediction_frame(
        predictions,
        test_meta,
        int(outer_fold),
        selection,
        str(refit.get("preprocessing_state_hash")),
        str(refit.get("model_state_hash")),
    )
    reloaded_prediction_hash = hash_array(
        pd.to_numeric(
            predictions["prediction_glucose_mmol_L"], errors="raise"
        ).to_numpy(dtype=np.float64)
    )
    selected_id = str(selection.get("selected_joint_candidate_id"))
    if (
        checkpoint.get("status") != "COMPLETE_AND_LOCKED"
        or int(checkpoint.get("outer_fold", -1)) != int(outer_fold)
        or int(checkpoint.get("outer_prediction_rows", -1)) != len(predictions)
        or checkpoint.get("outer_prediction_sha256")
        != sha256(fold_runtime / "outer_predictions_unreferenced.csv")
        or checkpoint.get("outer_refit_audit_sha256")
        != sha256(fold_runtime / "outer_refit_audit.json")
        or refit.get("status") != "PASS"
        or reloaded_prediction_hash != str(refit.get("prediction_hash"))
        or refit.get("outer_test_reference_loaded") is not False
        or refit.get("outer_test_performance_calculated") is not False
        or selected_id != str(ranked_recomputed.iloc[0]["joint_candidate_id"])
        or checkpoint.get("selected_joint_candidate_id") != selected_id
        or refit.get("selected_joint_candidate_id") != selected_id
        or intent.get("selected_joint_candidate_id") != selected_id
        or intent.get("status") != "IRREVERSIBLE_REFIT_INTENT"
        or int(intent.get("refit_attempts_authorized", -1)) != 1
        or intent.get("fallback_authorized") is not False
    ):
        raise PhaseBExecutionError(
            "Locked outer-fold state is inconsistent.",
            "LOCKED_STATE_MISMATCH",
        )
    return {
        "outer_fold": int(outer_fold),
        "status": "COMPLETE_AND_LOCKED",
        "selected_joint_candidate_id": selection["selected_joint_candidate_id"],
        "prediction_rows": len(predictions),
        "lock_members": len(entries),
        "outer_test_reference_loaded": False,
        "outer_test_performance_calculated": False,
    }


def execute_outer_fold(root: Path, outer_fold: int, resume: bool) -> dict[str, Any]:
    """Execute or resume exactly one explicitly selected Phase B outer fold."""

    if int(outer_fold) not in range(1, 6):
        raise PhaseBExecutionError("outer_fold must be 1..5.", "INVALID_OUTER_FOLD")
    identity = current_execution_identity(root)
    process_lock_path = (
        root / RUNTIME_RELATIVE / f".outer_fold_{int(outer_fold):02d}.process.lock"
    )
    with FoldProcessLock(process_lock_path):
        if resume:
            fold_runtime, _ = verify_fold_runtime(root, outer_fold, identity)
            recover_runtime_staging(fold_runtime)
        else:
            fold_runtime = initialize_fold_runtime(root, outer_fold, identity)

        recorder = Recorder()
        governance = verify_governance(root, recorder)
        if not recorder.passed or governance != EXPECTED_HASHES:
            raise PhaseBExecutionError(
                "Governance gate failed before fold execution.",
                "GOVERNANCE_FAILURE",
            )
        (
            outer,
            inner,
            metadata,
            preprocessing,
            models,
            joint,
            spectra,
            axis,
        ) = load_structural_inputs(root)
        validate_structural_inputs(
            outer,
            inner,
            metadata,
            preprocessing,
            models,
            joint,
            spectra,
            axis,
            recorder,
        )
        if not recorder.passed:
            raise PhaseBExecutionError(
                "Structural validation failed before fold execution.",
                "STRUCTURAL_PREFLIGHT_FAILURE",
            )
        selector_module = load_script23_module(root)
        lock_path = fold_runtime / "outer_prediction_lock.sha256"
        if lock_path.exists():
            if not resume:
                raise PhaseBExecutionError(
                    "A locked outer fold cannot be started again.",
                    "OUTER_FOLD_ALREADY_LOCKED",
                )
            saved_summary = validate_all_inner_evidence(
                fold_runtime,
                int(outer_fold),
                outer,
                inner,
                joint,
            )
            return validate_locked_fold(
                root,
                fold_runtime,
                int(outer_fold),
                outer,
                saved_summary,
                selector_module,
            )

        ambiguous_names = (
            "refit_intent.json",
            "outer_refit_audit.json",
            "outer_refit_failure.json",
            "outer_predictions_unreferenced.csv",
        )
        ambiguous = [
            name for name in ambiguous_names if (fold_runtime / name).exists()
        ]
        checkpoint = json.loads(
            (fold_runtime / "checkpoint_state.json").read_text(encoding="utf-8")
        )
        if ambiguous or checkpoint.get("status") not in {
            "INNER_SELECTION_IN_PROGRESS",
            "INNER_SELECTION_COMPLETE",
        }:
            raise PhaseBExecutionError(
                "An unlocked post-selection state exists; manual review is required "
                f"and automatic refit/prediction is prohibited: {ambiguous}",
                "AMBIGUOUS_POSTSELECTION_STATE",
            )

        preprocessor_class, model_class = load_compatibility_adapters(root)
        for inner_fold in range(1, 5):
            execute_inner_partition(
                root,
                fold_runtime,
                int(outer_fold),
                inner_fold,
                outer,
                inner,
                models,
                joint,
                spectra,
                axis,
                preprocessor_class,
                model_class,
                selector_module,
            )
        summary = aggregate_outer_candidates(
            fold_runtime, int(outer_fold), outer, inner, joint
        )
        completed_bundle_count = sum(
            len(list((inner_runtime_path(fold_runtime, inner_fold) / "candidates").glob("*.json")))
            for inner_fold in range(1, 5)
        )
        if completed_bundle_count != 129 * 4:
            raise PhaseBExecutionError(
                "All 516 immutable inner candidate outcomes are required.",
                "INCOMPLETE_OUTER_SELECTION",
            )
        atomic_json(
            fold_runtime / "checkpoint_state.json",
            {
                "outer_fold": int(outer_fold),
                "status": "INNER_SELECTION_COMPLETE",
                "completed_candidate_partitions": completed_bundle_count,
                "expected_candidate_partitions": 129 * 4,
                "updated_at_utc": utc_now(),
            },
        )
        _, selection = select_and_freeze_rank_one(
            fold_runtime,
            int(outer_fold),
            summary,
            selector_module,
        )
        prediction_frame, refit_audit = execute_selected_outer_refit(
            root,
            fold_runtime,
            int(outer_fold),
            outer,
            models,
            spectra,
            axis,
            preprocessor_class,
            model_class,
            selection,
        )
        test_meta = (
            outer.loc[
                outer["outer_test_fold"].eq(int(outer_fold)),
                ["spectrum_id", "source_row", "patient_id"],
            ]
            .sort_values("source_row", kind="mergesort")
            .reset_index(drop=True)
        )
        entries = publish_outer_prediction_lock(
            root,
            fold_runtime,
            int(outer_fold),
            prediction_frame,
            refit_audit,
            test_meta,
            selection,
            outer,
            inner,
            joint,
            summary,
        )
        # The lock was the final filesystem mutation inside this fold. From
        # here onward the function performs no writes.
        validated = validate_locked_fold(
            root,
            fold_runtime,
            int(outer_fold),
            outer,
            summary,
            selector_module,
        )
        if validated["lock_members"] != len(entries):
            raise PhaseBExecutionError(
                "Post-publication lock-member count mismatch.",
                "LOCK_VALIDATION_FAILURE",
            )
        return validated


def build_failure_preflight(root: Path, exc: Exception) -> dict[str, Any]:
    """Create a JSON-native, zero-execution FAIL report for preflight errors."""

    existing_hashes = {
        relative: sha256(root / relative) if (root / relative).is_file() else "MISSING"
        for relative in EXPECTED_HASHES
    }
    return json_safe(
        {
            "preflight_version": PREFLIGHT_VERSION,
            "engine_version": ENGINE_VERSION,
            "created_at_utc": utc_now(),
            "status": "FAIL",
            "required_label": REQUIRED_LABEL,
            "script_25_sha256": sha256(Path(__file__).resolve()),
            "error": {
                "type": type(exc).__name__,
                "code": exception_code(exc),
                "message": str(exc),
            },
            "governance": {
                "frozen_hashes": existing_hashes,
                "compatibility_audit_status": "FAIL",
                "phase_a_modules_unchanged": bool(
                    existing_hashes.get("08_code/raman_preprocessing.py")
                    == EXPECTED_HASHES["08_code/raman_preprocessing.py"]
                    and existing_hashes.get("08_code/raman_models.py")
                    == EXPECTED_HASHES["08_code/raman_models.py"]
                ),
                "script_23_unchanged": bool(
                    existing_hashes.get(
                        "08_code/23_run_phase_b_random_spectrum_leakage.py"
                    )
                    == EXPECTED_HASHES[
                        "08_code/23_run_phase_b_random_spectrum_leakage.py"
                    ]
                ),
            },
            "dataset": {"spectra": 0, "patients": 0, "raman_variables": 0},
            "split_design": {
                "outer_folds": 0,
                "inner_folds_per_outer": 0,
                "intentional_patient_overlap_confirmed": False,
                "prohibited_spectrum_overlap_zero": False,
            },
            "candidates": {"joint_candidates": 0},
            "architecture": {
                "commands": {
                    "all_folds_command_available": False,
                }
            },
            "counters": {
                "preprocessing_fits_executed": PREPROCESSING_FIT_COUNT,
                "preprocessing_transforms_executed": PREPROCESSING_TRANSFORM_COUNT,
                "model_fits_executed": MODEL_FIT_COUNT,
                "predictions_generated": PREDICTION_COUNT,
                "performance_values_calculated": PERFORMANCE_VALUE_COUNT,
                "outer_test_glucose_loaded": OUTER_TEST_GLUCOSE_LOAD_COUNT > 0,
                "phase_a_results_read": PHASE_A_RESULT_READ_COUNT > 0,
                "validation_optimism_gap_calculated": VALIDATION_OPTIMISM_GAP_COUNT
                > 0,
            },
            "checks": [],
            "check_summary": {"total": 0, "passed": 0, "failed": 1},
        }
    )


def publish_preflight_v2(root: Path) -> tuple[dict[str, Any], str]:
    output = root / PREFLIGHT_RELATIVE
    if output.exists():
        raise PhaseBExecutionError(
            f"Refusing to overwrite existing Preflight V2: {output}",
            "PREFLIGHT_V2_ALREADY_EXISTS",
        )
    protected_before = safe_source_snapshot(root)
    runtime_path = root / RUNTIME_RELATIVE
    runtime_before = (
        sorted(
            project_relative_posix(root, path)
            for path in runtime_path.rglob("*")
            if path.is_file()
        )
        if runtime_path.exists()
        else []
    )
    try:
        document = build_preflight(root)
    except Exception as exc:
        document = build_failure_preflight(root, exc)
    if any(
        int(document.get("counters", {}).get(name, -1)) != 0
        for name in (
            "preprocessing_fits_executed",
            "preprocessing_transforms_executed",
            "model_fits_executed",
            "predictions_generated",
            "performance_values_calculated",
        )
    ):
        raise PhaseBExecutionError(
            "Preflight attempted a prohibited numerical operation.",
            "PREFLIGHT_EXECUTION_OCCURRED",
        )
    protected_after = safe_source_snapshot(root)
    runtime_after = (
        sorted(
            project_relative_posix(root, path)
            for path in runtime_path.rglob("*")
            if path.is_file()
        )
        if runtime_path.exists()
        else []
    )
    if (
        protected_before != protected_after
        or runtime_before != runtime_after
        or (
            document.get("status") == "PASS"
            and protected_after != EXPECTED_HASHES
        )
    ):
        raise PhaseBExecutionError(
            "Frozen inputs or runtime contents changed during preflight.",
            "PREFLIGHT_IMMUTABILITY_FAILURE",
        )
    atomic_json(output, document, create_only=True)
    reloaded = json.loads(output.read_text(encoding="utf-8"))
    if reloaded != document:
        output.unlink(missing_ok=True)
        raise PhaseBExecutionError(
            "Preflight V2 failed JSON round-trip validation.",
            "PREFLIGHT_ROUND_TRIP_FAILURE",
        )
    if (
        safe_source_snapshot(root) != protected_after
        or runtime_before != runtime_after
    ):
        output.unlink(missing_ok=True)
        raise PhaseBExecutionError(
            "Frozen evidence changed during Preflight V2 publication.",
            "PREFLIGHT_PUBLICATION_IMMUTABILITY_FAILURE",
        )
    return reloaded, sha256(output)


def print_preflight_summary(document: dict[str, Any], preflight_hash: str) -> None:
    governance = document.get("governance", {})
    dataset = document.get("dataset", {})
    split = document.get("split_design", {})
    candidates = document.get("candidates", {})
    counters = document.get("counters", {})
    commands = document.get("architecture", {}).get("commands", {})
    print("PHASE B PRODUCTION EXECUTION PREFLIGHT V2")
    print()
    print(f"Status: {document.get('status', 'FAIL')}")
    print()
    print("Compatibility audit:")
    print(governance.get("compatibility_audit_status", "FAIL"))
    print()
    print("Phase A modules unchanged:")
    print(governance.get("phase_a_modules_unchanged", False))
    print()
    print("Frozen script 23 unchanged:")
    print(governance.get("script_23_unchanged", False))
    print()
    print("Spectra:")
    print(dataset.get("spectra", 0))
    print()
    print("Patients:")
    print(dataset.get("patients", 0))
    print()
    print("Outer folds:")
    print(split.get("outer_folds", 0))
    print()
    print("Inner folds per outer:")
    print(split.get("inner_folds_per_outer", 0))
    print()
    print("Joint candidates:")
    print(candidates.get("joint_candidates", 0))
    print()
    print("Intentional patient overlap:")
    print(
        "CONFIRMED"
        if split.get("intentional_patient_overlap_confirmed") is True
        else "REVIEW REQUIRED"
    )
    print()
    print("Prohibited spectrum overlap:")
    print(
        "ZERO"
        if split.get("prohibited_spectrum_overlap_zero") is True
        else "REVIEW REQUIRED"
    )
    print()
    print("Outer-test glucose loaded:")
    print(counters.get("outer_test_glucose_loaded", False))
    print()
    print("Preprocessing fits executed:")
    print(counters.get("preprocessing_fits_executed", 0))
    print()
    print("Model fits executed:")
    print(counters.get("model_fits_executed", 0))
    print()
    print("Predictions generated:")
    print(counters.get("predictions_generated", 0))
    print()
    print("Phase A results read:")
    print(counters.get("phase_a_results_read", False))
    print()
    print("Validation Optimism Gap calculated:")
    print(counters.get("validation_optimism_gap_calculated", False))
    print()
    print("Fold-specific execution enabled:")
    print(bool(commands.get("new_outer_fold")))
    print()
    print("Resume enabled:")
    print(bool(commands.get("resume_outer_fold")))
    print()
    print("Script 25 SHA-256:")
    print(document.get("script_25_sha256", sha256(Path(__file__).resolve())))
    print()
    print("Preflight V2 SHA-256:")
    print(preflight_hash)
    print()
    print("STOP.")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Governed fold-specific Phase B execution engine."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--preflight",
        action="store_true",
        help="Run structural execution preflight only; perform no fits or predictions.",
    )
    mode.add_argument(
        "--outer-fold",
        type=int,
        choices=range(1, 6),
        help="Execute exactly one explicitly selected outer fold.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume the selected outer fold after checkpoint validation.",
    )
    args = parser.parse_args(argv)
    if args.resume and args.outer_fold is None:
        parser.error("--resume requires --outer-fold {1,2,3,4,5}.")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    root = locate_root()
    try:
        with threadpool_limits(limits=1):
            if args.preflight:
                document, preflight_hash = publish_preflight_v2(root)
                print_preflight_summary(document, preflight_hash)
                return 0 if document.get("status") == "PASS" else 1
            result = execute_outer_fold(root, int(args.outer_fold), bool(args.resume))
        print(f"PHASE B OUTER FOLD {int(args.outer_fold)}")
        print(f"Status: {result['status']}")
        print(f"Selected candidate: {result['selected_joint_candidate_id']}")
        print(f"Prediction rows: {result['prediction_rows']}")
        print("Outer-test reference loaded: False")
        print("Outer-test performance calculated: False")
        return 0
    except Exception as exc:
        print(f"ERROR [{exception_code(exc)}]: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
