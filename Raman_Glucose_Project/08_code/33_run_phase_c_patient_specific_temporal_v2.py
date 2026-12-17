#!/usr/bin/env python3
"""Corrected governed Phase C v2 patient-specific temporal production engine.

Only ``--preflight`` is authorized in the engine-creation step.  The dormant
``--patient`` route implements the frozen patient-local execution contract and
stops after publishing reference-free final-validation predictions.
"""

from __future__ import annotations

import os

for _thread_variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
):
    os.environ[_thread_variable] = "1"

import argparse
import ast
import csv
import hashlib
import importlib
import json
import math
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
SCRIPT_REL = "08_code/33_run_phase_c_patient_specific_temporal_v2.py"
BASE_REL = "05_modeling/phase_c_patient_specific_temporal"
PREFLIGHT_REL = f"{BASE_REL}/phase_c_execution_preflight_v2.json"
HISTORICAL_PREFLIGHT_REL = f"{BASE_REL}/phase_c_execution_preflight.json"
PATIENT_01_RUNTIME_REL = f"{BASE_REL}/runtime/patient_01"
PATIENT_01_LOCK_REL = f"{PATIENT_01_RUNTIME_REL}/patient_prediction_lock.sha256"
PATIENT_01_PROCESS_LOCK_REL = f"{BASE_REL}/.patient_01.process.lock"
PATIENT_01_ARCHIVE_REL = f"{BASE_REL}/patient_01_runtime_audit.zip"
PATIENT_01_ARCHIVE_SHA256 = (
    "7688c58bf980bca0224b0017021c3cc6ae421c53533d32972fe19ffa4b2697c2"
)
BASE_PATH = PROJECT_ROOT / BASE_REL
PREFLIGHT_PATH = PROJECT_ROOT / PREFLIGHT_REL
RUNTIME_PATH = BASE_PATH / "runtime"

LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)
ELIGIBLE_PATIENT_IDS = tuple(
    patient_id for patient_id in range(1, 36) if patient_id not in (18, 29)
)
REMAINING_ELIGIBLE_PATIENT_IDS = tuple(
    patient_id for patient_id in ELIGIBLE_PATIENT_IDS if patient_id != 1
)
PLS_COMPONENTS = (2, 4, 6, 8, 10, 12, 15, 20)
PLS_CONFIG_IDS = tuple(f"PLS_N{value:02d}" for value in PLS_COMPONENTS)
PIPELINE_ID = "PP03_SG15P1_EMSC6_MC"
SELECTION_TOLERANCE = 1e-12
EXPECTED_INNER_FITS = 32 * 8 * 10
EXPECTED_FINAL_REFITS = 32
GLOBAL_VALIDATION_PREDICTIONS = 666
RECOVERED_PATIENT_01_PREDICTIONS = 20
EXPECTED_VALIDATION_PREDICTIONS = (
    GLOBAL_VALIDATION_PREDICTIONS - RECOVERED_PATIENT_01_PREDICTIONS
)
ARCHIVAL_FLOAT_ABSOLUTE_TOLERANCE = 1e-12
ARCHIVAL_FLOAT_RELATIVE_TOLERANCE = 0.0

INNER_SCHEMA = (
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "phase_c_role",
    "inner_block",
)
TEMPORAL_HEADER = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "calendar_date",
    "glucose_mmol_L",
    "collection_depth_um",
    "unique_analysis_day_count",
    "benchmark_patient_eligible",
    "benchmark_role",
    "assignment_reason",
    "primary_chronology",
    "patient16_calendar_sensitivity_flag",
    "patient21_mapping_note",
)
TEMPORAL_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "benchmark_patient_eligible",
    "benchmark_role",
)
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
CALIBRATION_TARGET_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "glucose_mmol_L",
)
MODEL_COLUMNS = (
    "model_config_id",
    "model_family",
    "estimator_module",
    "estimator_class",
    "parameter_json",
    "uses_model_specific_scaler",
    "scaler_parameter_json",
)
FINAL_PREDICTION_SCHEMA = (
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "prediction_mmol_L",
    "selected_model_config_id",
    "selected_n_components",
    "selection_lock_sha256",
    "preprocessing_bound_state_hash",
    "model_bound_state_hash",
)
INNER_BUNDLE_FIELDS = frozenset(
    {
        "schema_version",
        "patient_id",
        "model_config_id",
        "n_components",
        "held_out_block",
        "status",
        "training_spectrum_count",
        "held_out_spectrum_count",
        "training_identity_hash",
        "held_out_identity_hash",
        "preprocessing_bound_state_hash",
        "model_bound_state_hash",
        "prediction_hash",
        "prediction_rows",
        "sum_squared_error",
        "sum_absolute_error",
        "reference_hash",
        "failure_code",
        "failure_message",
        "record_sha256",
    }
)

EXPECTED_HASHES = {
    "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md": "fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43",
    "02_audit/phase_c_inner_day_block_manifest.csv": "72bf2182f957d1bd4eb57ada9b45c869b7835d276058e35c820188a5f4733e9a",
    "02_audit/phase_c_temporal_protocol_hashes.sha256": "b23082453e546f14be2b88c4b14d54ccbb9e9322dc319e7688a57df0a666365e",
    "02_audit/phase_c_implementation_contract_amendment_01.md": "1c46a6a57738feb7e39b44dd4ecd457fecb4074938410a95d386b31706fe62a6",
    "08_code/phase_c_preprocessing_adapter.py": "191952e8ac24d7a2818863491b7bafed9e3dab8751b82c158d17efe79331df9f",
    "08_code/phase_c_model_adapter.py": "10739d4e7564987c51ffc3116c35b2d4977dc92dd7b45d6995f5b43cb970c78b",
    "08_code/30_validate_phase_c_compatibility.py": "9725bc3f36731d622b50f0199f17eba659197473d2265f8a454965ebd20c122d",
    "06_diagnostics/phase_c_implementation_compatibility_audit.json": "753c1e6df2d25c2580432f9b305d08ce730c5943512c44b9fee6bc5a5b3890e8",
    "02_audit/phase_c_implementation_compatibility_hashes.sha256": "922d3679e7d43f62567479898bf2a74741df9780efefafd7c3aaa2852e5530e2",
    "08_code/raman_preprocessing.py": "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0",
    "08_code/raman_models.py": "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb",
    "02_audit/original_style_reconstruction_protocol.md": "a7c883e305c0e6d18a5b52a2d5a66d9413383d484587e0e10113b3b6bac15279",
    "02_audit/original_style_candidate_split_manifest.csv": "b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080",
    "02_audit/original_style_candidate_patient_summary.csv": "851426111da3df9290adea144a109927427bd3c9246ac1aec138b6c6030d2a71",
    "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py": "597fbfc6ce2a07dcd2caf0a948be1bad89fce4b7b378784021ad9fec18110fff",
    "02_audit/preprocessing_candidate_registry.csv": "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba",
    "02_audit/preprocessing_config.json": "51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422",
    "02_audit/preprocessing_protocol_hashes.sha256": "00e87fcafdcf22b8d88bb0c812e2469b17eb62c1dd981e2aab0bf7e3ea9558d4",
    "02_audit/preprocessing_implementation_hashes.sha256": "7dcace053ffecd21582b7b3680de812dc8a1767728f4ae4a39cc3d7938eb5bd3",
    "02_audit/model_candidate_registry.csv": "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15",
    "02_audit/model_protocol_hashes.sha256": "1223798a3d44de45827bd1d73909e8ba61c60450bc131bfd16bea7f4f74c8fdd",
    "02_audit/model_implementation_hashes.sha256": "777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7",
    "01_raw_extracted/spectra.npy": "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d",
    "01_raw_extracted/raman_axis.npy": "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c",
    "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
}

RECOVERY_AUTHORITIES = {
    "02_audit/phase_c_execution_contract_amendment_02.md": "2d682ff290b1182a513147a65c2293e2c799b0151af4ed1f34cf4094d7b1e003",
    "08_code/32_audit_phase_c_patient01_recovery.py": "76e97b236da8f89c945fae3723bee6f17c6fa02989c8004ad0f5fccf6745459e",
    "06_diagnostics/phase_c_patient_01_recovery_audit.json": "91cc6d662536b62544367a5428341cc925ecbe94763ca188a3d36b3857f0f40d",
    "02_audit/phase_c_patient01_recovery_hashes.sha256": "d55e63747290f56a982c0bf8748c45614a96112416a5be1596aa4acb2d013ada",
    "08_code/31_run_phase_c_patient_specific_temporal.py": "0245eb21d1a73adc87b491bc83eccebb98fd1148310acc5ec619b585bad4be5c",
    "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json": "b3684a9f9dd2add2cb7aaffab9b22792bb280a73a5f53c305746de09849e4dbb",
    "05_modeling/phase_c_patient_specific_temporal/runtime/patient_01/patient_prediction_lock.sha256": "1f578ad79eff20c00cb09b01df6f931a052207545a517183838a6a5bed31ce67",
}
RECOVERY_SIDECAR_MEMBERS = {
    relative: RECOVERY_AUTHORITIES[relative]
    for relative in (
        "02_audit/phase_c_execution_contract_amendment_02.md",
        "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json",
        "05_modeling/phase_c_patient_specific_temporal/runtime/patient_01/patient_prediction_lock.sha256",
        "06_diagnostics/phase_c_patient_01_recovery_audit.json",
        "08_code/31_run_phase_c_patient_specific_temporal.py",
        "08_code/32_audit_phase_c_patient01_recovery.py",
    )
}
RECOVERY_CHECK_IDS = (
    "historical_authorities_hash_valid",
    "runtime_inventory_exact_88",
    "inner_manifest_patient01_exact",
    "all_80_bundles_success_and_self_valid",
    "all_candidates_exact_97_oof_identities",
    "original_selection_rule_recomputed",
    "pls_n15_remains_unique_winner",
    "serialization_defect_confirmed",
    "narrow_in_memory_normalization_restores_semantics",
    "selection_lock_chain_valid",
    "final_prediction_reference_free_and_exact",
    "prediction_vector_hash_valid",
    "final_validation_identity_hash_valid",
    "final_refit_and_checkpoint_valid",
    "patient_prediction_lock_exact_and_valid",
    "historical_engine_order_and_target_isolation_valid",
    "runtime_unchanged_during_checks",
    "zero_prohibited_activity",
)

TEMPORAL_SIDECAR_MEMBERS = {
    path: digest
    for path, digest in EXPECTED_HASHES.items()
    if path
    in {
        "02_audit/model_candidate_registry.csv",
        "02_audit/model_implementation_hashes.sha256",
        "02_audit/model_protocol_hashes.sha256",
        "02_audit/original_style_candidate_patient_summary.csv",
        "02_audit/original_style_candidate_split_manifest.csv",
        "02_audit/original_style_reconstruction_protocol.md",
        "02_audit/phase_c_inner_day_block_manifest.csv",
        "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md",
        "02_audit/preprocessing_candidate_registry.csv",
        "02_audit/preprocessing_config.json",
        "02_audit/preprocessing_implementation_hashes.sha256",
        "02_audit/preprocessing_protocol_hashes.sha256",
        "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py",
        "08_code/raman_models.py",
        "08_code/raman_preprocessing.py",
    }
}
COMPATIBILITY_SIDECAR_MEMBERS = {
    path: EXPECTED_HASHES[path]
    for path in (
        "02_audit/phase_c_implementation_contract_amendment_01.md",
        "06_diagnostics/phase_c_implementation_compatibility_audit.json",
        "08_code/30_validate_phase_c_compatibility.py",
        "08_code/phase_c_model_adapter.py",
        "08_code/phase_c_preprocessing_adapter.py",
    )
}

ACTIVITY_COUNTERS: dict[str, int | bool] = {
    "phase_c_inner_fits": 0,
    "phase_c_oof_predictions": 0,
    "phase_c_lv_selections": 0,
    "phase_c_final_refits": 0,
    "phase_c_validation_predictions": 0,
    "phase_c_performance_calculations": 0,
    "calibration_targets_loaded": 0,
    "final_validation_glucose_loaded": False,
}

IdentityKey = tuple[str, int, int, int]
_HELDOUT_PREDICTION_RECEIPT_TOKEN = object()
_ISSUED_HELDOUT_PREDICTION_RECEIPTS: dict[int, "_HeldoutPredictionReceipt"] = {}


@dataclass(frozen=True)
class _HeldoutPredictionReceipt:
    construction_token: object
    patient_id: int
    held_out_block: int
    ordered_keys: tuple[IdentityKey, ...]
    identity_hash: str
    prediction_hash: str
    preprocessing_bound_state_hash: str
    model_bound_state_hash: str


class PhaseCExecutionError(RuntimeError):
    def __init__(self, message: str, code: str = "PHASE_C_EXECUTION_ERROR") -> None:
        super().__init__(message)
        self.code = code


@dataclass
class Recorder:
    checks: list[dict[str, Any]]

    def __init__(self) -> None:
        self.checks = []

    def add(
        self,
        category: str,
        name: str,
        expected: Any,
        observed: Any,
        passed: bool,
    ) -> None:
        self.checks.append(
            {
                "category": category,
                "name": name,
                "expected": json_safe(expected),
                "observed": json_safe(observed),
                "status": "PASS" if passed else "FAIL",
            }
        )

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(row["status"] == "PASS" for row in self.checks)


@dataclass
class StructuralContext:
    inner: pd.DataFrame
    temporal: pd.DataFrame
    configurations: pd.DataFrame
    hashes: dict[str, str]
    recovery_hashes: dict[str, str]
    recovered_patient_01: dict[str, Any]
    historical_base_snapshot: dict[str, str]
    script_sha256: str
    architecture: dict[str, Any]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hash_array(value: np.ndarray) -> str:
    array = np.ascontiguousarray(np.asarray(value))
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode("utf-8"))
    digest.update(str(tuple(array.shape)).encode("utf-8"))
    digest.update(array.tobytes(order="C"))
    return digest.hexdigest()


def canonical_identity_hash(keys: Iterable[IdentityKey]) -> str:
    records = sorted(
        f"{spectrum_id}|{source_row}|{patient_id}|{analysis_day}"
        for spectrum_id, source_row, patient_id, analysis_day in keys
    )
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        if any(type(key) is not str for key in value):
            raise PhaseCExecutionError(
                "Governed JSON mappings require native string keys.",
                "UNSUPPORTED_JSON_TYPE",
            )
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, np.generic):
        raise PhaseCExecutionError(
            f"Unsupported NumPy scalar type for governed JSON: {type(value).__name__}",
            "UNSUPPORTED_JSON_TYPE",
        )
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PhaseCExecutionError("Non-finite value cannot enter governed JSON.")
        return value
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    raise PhaseCExecutionError(
        f"Unsupported object type for governed JSON: {type(value).__name__}",
        "UNSUPPORTED_JSON_TYPE",
    )


def canonical_json(document: dict[str, Any]) -> bytes:
    return (
        json.dumps(json_safe(document), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def require_regular_file(root: Path, relative: str | Path) -> Path:
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise PhaseCExecutionError(f"Required regular file is missing or unsafe: {relative}")
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise PhaseCExecutionError(f"Required path escapes project root: {relative}") from exc
    return path


def snapshot_expected(root: Path) -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_HASHES.items():
        path = require_regular_file(root, relative)
        actual = sha256(path)
        if actual != expected:
            raise PhaseCExecutionError(
                f"Governed hash mismatch for {relative}: expected {expected}, observed {actual}",
                "GOVERNED_HASH_MISMATCH",
            )
        observed[relative] = actual
    return observed


def snapshot_recovery_authorities(root: Path) -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in RECOVERY_AUTHORITIES.items():
        path = require_regular_file(root, relative)
        actual = sha256(path)
        if actual != expected:
            raise PhaseCExecutionError(
                f"Recovery authority hash mismatch for {relative}: "
                f"expected {expected}, observed {actual}",
                "RECOVERY_AUTHORITY_HASH_MISMATCH",
            )
        observed[relative] = actual
    return observed


def combined_snapshot_hash(snapshot: dict[str, str]) -> str:
    raw = "".join(
        f"{digest}  {relative}\n" for relative, digest in sorted(snapshot.items())
    ).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def expected_patient_01_runtime_files() -> set[str]:
    files = {
        "candidate_summary.json",
        "patient_selection_lock.json",
        "final_refit_intent.json",
        "final_predictions_unreferenced.csv",
        "final_refit_audit.json",
        "checkpoint_state.json",
        "patient_run_manifest.json",
        "patient_prediction_lock.sha256",
    }
    files.update(
        f"inner/{config_id}/block_{block:02d}.json"
        for config_id in PLS_CONFIG_IDS
        for block in range(1, 11)
    )
    return files


def expected_patient_01_runtime_directories() -> set[str]:
    return {"inner", *(f"inner/{config_id}" for config_id in PLS_CONFIG_IDS)}


def snapshot_patient_01_runtime(root: Path) -> tuple[dict[str, str], set[str]]:
    runtime = root / PATIENT_01_RUNTIME_REL
    if runtime.is_symlink() or not runtime.is_dir():
        raise PhaseCExecutionError(
            "Recovered Patient 1 runtime is missing or unsafe.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )
    files: dict[str, str] = {}
    directories: set[str] = set()
    for path in sorted(runtime.rglob("*")):
        if path.is_symlink():
            raise PhaseCExecutionError(
                f"Recovered Patient 1 runtime contains a symlink: {path}",
                "PATIENT_01_RECOVERY_COMMIT_INVALID",
            )
        relative = path.relative_to(runtime).as_posix()
        if path.is_file():
            files[relative] = sha256(path)
        elif path.is_dir():
            directories.add(relative)
        else:
            raise PhaseCExecutionError(
                f"Unsupported recovered Patient 1 runtime entry: {path}",
                "PATIENT_01_RECOVERY_COMMIT_INVALID",
            )
    if (
        set(files) != expected_patient_01_runtime_files()
        or directories != expected_patient_01_runtime_directories()
        or len(files) != 88
        or len(directories) != 9
    ):
        raise PhaseCExecutionError(
            "Recovered Patient 1 runtime inventory is not exactly 88 files / 9 directories.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )
    return files, directories


def read_header(path: Path) -> tuple[str, ...]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        try:
            return tuple(next(csv.reader(handle)))
        except StopIteration as exc:
            raise PhaseCExecutionError(f"CSV is empty: {path}") from exc


def integral_series(series: pd.Series, name: str) -> np.ndarray:
    numeric = pd.to_numeric(series, errors="raise").to_numpy(dtype=np.float64)
    if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
        raise PhaseCExecutionError(f"{name} is not finite and integral.")
    return numeric.astype(np.int64)


def identity_keys(frame: pd.DataFrame) -> frozenset[IdentityKey]:
    return frozenset(
        (
            str(row.spectrum_id),
            int(row.source_row),
            int(row.patient_id),
            int(row.analysis_day),
        )
        for row in frame.itertuples(index=False)
    )


def read_sidecar_strict(root: Path, relative: str) -> dict[str, str]:
    path = require_regular_file(root, relative)
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PhaseCExecutionError(f"Sidecar is not ASCII: {relative}") from exc
    if not text or not text.endswith("\n") or "\r" in text:
        raise PhaseCExecutionError(f"Sidecar line endings are invalid: {relative}")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise PhaseCExecutionError(f"Malformed sidecar line in {relative}: {line!r}")
        digest, member = match.groups()
        if (
            member in entries
            or member.startswith("/")
            or "\\" in member
            or ".." in Path(member).parts
            or (previous is not None and member <= previous)
        ):
            raise PhaseCExecutionError(f"Unsafe, duplicate, or unordered sidecar: {relative}")
        require_regular_file(root, member)
        entries[member] = digest
        previous = member
    return entries


def verify_sidecar(
    root: Path, relative: str, expected_members: dict[str, str]
) -> dict[str, str]:
    entries = read_sidecar_strict(root, relative)
    if entries != dict(sorted(expected_members.items())):
        raise PhaseCExecutionError(f"Sidecar member set/hash contract mismatch: {relative}")
    for member, digest in entries.items():
        if sha256(require_regular_file(root, member)) != digest:
            raise PhaseCExecutionError(f"Sidecar member hash mismatch: {member}")
    return entries


def load_compatibility_audit(root: Path) -> dict[str, Any]:
    path = require_regular_file(
        root, "06_diagnostics/phase_c_implementation_compatibility_audit.json"
    )
    audit = json.loads(path.read_text(encoding="utf-8"))
    expected_counters = {
        "final_validation_glucose_loaded": False,
        "phase_c_final_refits": 0,
        "phase_c_lv_selections": 0,
        "phase_c_oof_predictions": 0,
        "phase_c_performance_calculations": 0,
        "phase_c_validation_predictions": 0,
    }
    checks = audit.get("checks")
    if (
        audit.get("status") != "PASS"
        or audit.get("check_summary") != {"failed": 0, "passed": 15, "total": 15}
        or not isinstance(checks, list)
        or len(checks) != 15
        or any(not isinstance(row, dict) or row.get("status") != "PASS" for row in checks)
        or audit.get("activity_counters") != expected_counters
        or audit.get("required_label") != LABEL
    ):
        raise PhaseCExecutionError(
            "Phase C compatibility audit is not the required 15/15 zero-activity PASS.",
            "COMPATIBILITY_AUDIT_INVALID",
        )
    return audit


def load_recovered_patient_01_authority(
    root: Path,
) -> tuple[dict[str, Any], dict[str, str]]:
    recovery_hashes = snapshot_recovery_authorities(root)
    recovery_sidecar = verify_sidecar(
        root,
        "02_audit/phase_c_patient01_recovery_hashes.sha256",
        RECOVERY_SIDECAR_MEMBERS,
    )
    audit_path = require_regular_file(
        root, "06_diagnostics/phase_c_patient_01_recovery_audit.json"
    )
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    checks = audit.get("checks")
    decision = audit.get("decision")
    activity = audit.get("activity")
    immutability = audit.get("immutability")
    runtime_inventory = audit.get("runtime_inventory")
    prediction_lock = audit.get("patient_prediction_lock")
    if (
        audit.get("status") != "PASS"
        or audit.get("check_summary") != {"failed": 0, "passed": 18, "total": 18}
        or not isinstance(checks, list)
        or [row.get("id") for row in checks] != list(RECOVERY_CHECK_IDS)
        or any(not isinstance(row, dict) or row.get("status") != "PASS" for row in checks)
        or not isinstance(decision, dict)
        or decision.get("patient_01_accepted_without_rerun") is not True
        or decision.get("historical_script_31_must_not_be_used_for_new_patients")
        is not True
        or decision.get("no_rerun_authorized_or_required") is not True
        or audit.get(
            "historical_script_31_retired_for_new_patients_pending_separate_v2_preflight"
        )
        is not True
        or audit.get("no_rerun_authorized_or_required") is not True
        or audit.get("rerun_authorized") is not False
        or audit.get("resume_authorized") is not False
        or audit.get("evaluation_authorized_by_this_audit") is not False
        or audit.get("final_performance_evaluation_authorized") is not False
        or not isinstance(activity, dict)
        or activity.get("preprocessing_fits") != 0
        or activity.get("model_fits") != 0
        or activity.get("new_predictions") != 0
        or activity.get("raw_glucose_values_loaded") != 0
        or activity.get("reference_rows_loaded") != 0
        or activity.get("final_validation_glucose_loaded") is not False
        or activity.get("final_validation_performance_calculated") is not False
        or activity.get("runtime_files_modified") != 0
        or not isinstance(immutability, dict)
        or immutability.get("runtime_bytes_unchanged") is not True
        or immutability.get("runtime_directories_unchanged") is not True
        or immutability.get("runtime_modified") is not False
        or immutability.get("pinned_external_hashes_unchanged") is not True
        or not isinstance(runtime_inventory, dict)
        or runtime_inventory.get("runtime_files") != 88
        or runtime_inventory.get("runtime_directories") != 9
        or runtime_inventory.get("inner_json_bundles") != 80
        or runtime_inventory.get("missing_files") != 0
        or runtime_inventory.get("extra_files") != 0
        or runtime_inventory.get("symlinks") != 0
        or not isinstance(prediction_lock, dict)
        or prediction_lock.get("lock_sha256") != RECOVERY_AUTHORITIES[PATIENT_01_LOCK_REL]
        or prediction_lock.get("member_count") != 114
        or prediction_lock.get("all_member_hashes_valid") is not True
        or prediction_lock.get("member_set_exact") is not True
        or prediction_lock.get("strict_ascii_lf") is not True
        or prediction_lock.get("strictly_sorted") is not True
    ):
        raise PhaseCExecutionError(
            "Patient 1 recovery audit is not the exact governed 18/18 PASS authority.",
            "PATIENT_01_RECOVERY_AUDIT_INVALID",
        )

    runtime_files, runtime_directories = snapshot_patient_01_runtime(root)
    expected_runtime_hashes = runtime_inventory.get("runtime_member_sha256")
    expected_snapshot_hash = runtime_inventory.get("runtime_snapshot_sha256")
    if (
        not isinstance(expected_runtime_hashes, dict)
        or runtime_files != expected_runtime_hashes
        or combined_snapshot_hash(runtime_files) != expected_snapshot_hash
        or expected_snapshot_hash
        != immutability.get("runtime_snapshot_before_sha256")
        or expected_snapshot_hash
        != immutability.get("runtime_snapshot_after_checks_sha256")
        or runtime_directories != expected_patient_01_runtime_directories()
    ):
        raise PhaseCExecutionError(
            "Patient 1 runtime differs from the immutable recovery commit.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )

    lock_path = require_regular_file(root, PATIENT_01_LOCK_REL)
    if sha256(lock_path) != RECOVERY_AUTHORITIES[PATIENT_01_LOCK_REL]:
        raise PhaseCExecutionError(
            "Patient 1 prediction-lock hash differs from the recovery authority.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )
    expected_lock_entries = {
        f"{PATIENT_01_RUNTIME_REL}/{relative}": digest
        for relative, digest in runtime_files.items()
        if relative != "patient_prediction_lock.sha256"
    }
    expected_lock_entries.update(EXPECTED_HASHES)
    expected_lock_entries[
        "08_code/31_run_phase_c_patient_specific_temporal.py"
    ] = RECOVERY_AUTHORITIES["08_code/31_run_phase_c_patient_specific_temporal.py"]
    expected_lock_entries[HISTORICAL_PREFLIGHT_REL] = RECOVERY_AUTHORITIES[
        HISTORICAL_PREFLIGHT_REL
    ]
    observed_lock_entries = read_project_sidecar(root, lock_path)
    if observed_lock_entries != dict(sorted(expected_lock_entries.items())):
        raise PhaseCExecutionError(
            "Patient 1 prediction-lock members are not the exact recovered 114-member set.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )
    if recovery_sidecar != dict(sorted(RECOVERY_SIDECAR_MEMBERS.items())):
        raise PhaseCExecutionError("Recovery sidecar changed during validation.")
    if snapshot_recovery_authorities(root) != recovery_hashes:
        raise PhaseCExecutionError("Recovery authorities changed during validation.")

    summary = {
        "status": "PASS",
        "checks_passed": 18,
        "checks_total": 18,
        "patient_01_accepted_without_rerun": True,
        "historical_script_31_retired_for_new_patients": True,
        "runtime_files": 88,
        "runtime_directories": 9,
        "inner_bundles": 80,
        "runtime_snapshot_sha256": expected_snapshot_hash,
        "prediction_lock_sha256": sha256(lock_path),
        "prediction_lock_members": len(observed_lock_entries),
        "reference_free_prediction_rows": int(
            audit.get("final_prediction_audit", {}).get("prediction_rows", -1)
        ),
        "runtime_immutable": True,
        "rerun_authorized": False,
        "resume_authorized": False,
    }
    if summary["reference_free_prediction_rows"] != RECOVERED_PATIENT_01_PREDICTIONS:
        raise PhaseCExecutionError(
            "Recovered Patient 1 prediction count is not exactly 20.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )
    return summary, recovery_hashes


def snapshot_historical_patient_01_base(root: Path) -> dict[str, str]:
    for relative in (
        HISTORICAL_PREFLIGHT_REL,
        PATIENT_01_PROCESS_LOCK_REL,
        PATIENT_01_ARCHIVE_REL,
    ):
        require_regular_file(root, relative)
    archive = require_regular_file(root, PATIENT_01_ARCHIVE_REL)
    if sha256(archive) != PATIENT_01_ARCHIVE_SHA256:
        raise PhaseCExecutionError(
            "Historical Patient 1 runtime archive hash mismatch.",
            "PATIENT_01_RECOVERY_COMMIT_INVALID",
        )
    runtime_files, _ = snapshot_patient_01_runtime(root)
    return {
        HISTORICAL_PREFLIGHT_REL: sha256(
            require_regular_file(root, HISTORICAL_PREFLIGHT_REL)
        ),
        PATIENT_01_PROCESS_LOCK_REL: sha256(
            require_regular_file(root, PATIENT_01_PROCESS_LOCK_REL)
        ),
        PATIENT_01_ARCHIVE_REL: sha256(archive),
        "patient_01_runtime_snapshot_sha256": combined_snapshot_hash(runtime_files),
    }


def validate_v2_preflight_base_boundary(
    root: Path, allow_published_v2: bool
) -> dict[str, str]:
    base = root / BASE_REL
    modeling = root / "05_modeling"
    external_staging = sorted(
        {
            *modeling.glob(".phase_c_preflight_*"),
            *modeling.glob(".phase_c_v2_preflight_*"),
        }
    )
    if external_staging:
        raise PhaseCExecutionError(
            f"Unauthorized Phase C preflight staging evidence exists: {external_staging}",
            "UNAUTHORIZED_PHASE_C_RUNTIME_EVIDENCE",
        )
    if base.is_symlink() or not base.is_dir():
        raise PhaseCExecutionError("Existing Phase C base directory is missing or unsafe.")
    expected_names = {
        Path(HISTORICAL_PREFLIGHT_REL).name,
        "runtime",
        Path(PATIENT_01_PROCESS_LOCK_REL).name,
        Path(PATIENT_01_ARCHIVE_REL).name,
    }
    if allow_published_v2:
        expected_names.add(PREFLIGHT_PATH.name)
    actual_names = {path.name for path in base.iterdir()}
    if actual_names != expected_names:
        raise PhaseCExecutionError(
            "Phase C base contains unauthorized Patient 2+ or unknown evidence.",
            "UNAUTHORIZED_PHASE_C_RUNTIME_EVIDENCE",
        )
    runtime = base / "runtime"
    if runtime.is_symlink() or not runtime.is_dir():
        raise PhaseCExecutionError("Phase C runtime root is missing or unsafe.")
    if {path.name for path in runtime.iterdir()} != {"patient_01"}:
        raise PhaseCExecutionError(
            "Unauthorized Patient 2+ runtime evidence already exists.",
            "UNAUTHORIZED_PHASE_C_RUNTIME_EVIDENCE",
        )
    if allow_published_v2:
        require_regular_file(root, PREFLIGHT_REL)
    elif PREFLIGHT_PATH.exists() or PREFLIGHT_PATH.is_symlink():
        raise PhaseCExecutionError(
            "Refusing to overwrite an existing Phase C v2 preflight.",
            "PREFLIGHT_V2_ALREADY_EXISTS",
        )
    stale = sorted(base.glob(f".{PREFLIGHT_PATH.name}.*.tmp"))
    if stale:
        raise PhaseCExecutionError(
            f"Uncommitted v2 preflight staging evidence exists: {stale}",
            "UNAUTHORIZED_PHASE_C_RUNTIME_EVIDENCE",
        )
    return snapshot_historical_patient_01_base(root)


def load_structural_inputs(root: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    inner_path = require_regular_file(
        root, "02_audit/phase_c_inner_day_block_manifest.csv"
    )
    temporal_path = require_regular_file(
        root, "02_audit/original_style_candidate_split_manifest.csv"
    )
    registry_path = require_regular_file(root, "02_audit/model_candidate_registry.csv")
    if read_header(inner_path) != INNER_SCHEMA:
        raise PhaseCExecutionError("Phase C inner-manifest schema mismatch.")
    if read_header(temporal_path) != TEMPORAL_HEADER:
        raise PhaseCExecutionError("Temporal split schema mismatch.")

    inner = pd.read_csv(
        inner_path, usecols=list(INNER_SCHEMA), dtype={"spectrum_id": str}
    ).loc[:, list(INNER_SCHEMA)]
    temporal = pd.read_csv(
        temporal_path,
        usecols=list(TEMPORAL_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(TEMPORAL_SAFE_COLUMNS)]
    registry = pd.read_csv(registry_path, usecols=list(MODEL_COLUMNS)).loc[
        :, list(MODEL_COLUMNS)
    ]
    for frame, columns in (
        (inner, ("patient_id", "source_row", "analysis_day", "inner_block")),
        (temporal, ("patient_id", "source_row", "analysis_day")),
    ):
        for column in columns:
            frame[column] = integral_series(frame[column], column)

    if (
        len(inner) != 3279
        or not inner["spectrum_id"].is_unique
        or not inner["source_row"].is_unique
        or set(inner["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or not inner["phase_c_role"].eq("calibration").all()
        or set(inner["inner_block"].tolist()) != set(range(1, 11))
    ):
        raise PhaseCExecutionError("Phase C inner-manifest structure is invalid.")
    if (
        len(temporal) != 4341
        or not temporal["spectrum_id"].is_unique
        or not temporal["source_row"].is_unique
        or temporal["patient_id"].nunique() != 35
        or set(temporal["source_row"].tolist()) != set(range(4341))
        or any(
            str(spectrum_id) != f"S{int(source_row) + 1:06d}"
            for spectrum_id, source_row in zip(
                temporal["spectrum_id"], temporal["source_row"], strict=True
            )
        )
    ):
        raise PhaseCExecutionError("Temporal split structure is invalid.")
    role_counts = {
        str(key): int(value)
        for key, value in temporal["benchmark_role"].value_counts().to_dict().items()
    }
    if role_counts != {
        "calibration": 3279,
        "validation": 666,
        "unassigned_middle": 165,
        "ineligible_insufficient_days": 231,
    }:
        raise PhaseCExecutionError("Temporal role counts are invalid.")
    eligibility = temporal["benchmark_patient_eligible"]
    if (
        not temporal.loc[temporal["patient_id"].isin(ELIGIBLE_PATIENT_IDS), "benchmark_patient_eligible"].eq(True).all()
        or not temporal.loc[temporal["patient_id"].isin((18, 29)), "benchmark_patient_eligible"].eq(False).all()
        or set(eligibility.dropna().unique().tolist()) != {False, True}
    ):
        raise PhaseCExecutionError("Temporal eligibility flags are invalid.")
    calibration = temporal.loc[temporal["benchmark_role"].eq("calibration")]
    if identity_keys(calibration) != identity_keys(inner):
        raise PhaseCExecutionError("Inner manifest is not the exact calibration identity set.")
    if temporal.groupby(["patient_id", "analysis_day"])["benchmark_role"].nunique().ne(1).any():
        raise PhaseCExecutionError("A temporal patient/day has multiple benchmark roles.")
    for patient_id in ELIGIBLE_PATIENT_IDS:
        patient_rows = temporal.loc[temporal["patient_id"].eq(patient_id)]
        days = sorted(int(value) for value in patient_rows["analysis_day"].unique())
        if len(days) < 30:
            raise PhaseCExecutionError(
                f"Eligible patient {patient_id} has fewer than 30 observed days."
            )
        expected_roles: dict[int, str] = {}
        expected_roles.update({day: "calibration" for day in days[:25]})
        expected_roles.update({day: "validation" for day in days[-5:]})
        expected_roles.update(
            {day: "unassigned_middle" for day in days[25:-5]}
        )
        observed_roles = {
            int(row.analysis_day): str(row.benchmark_role)
            for row in patient_rows[["analysis_day", "benchmark_role"]]
            .drop_duplicates()
            .itertuples(index=False)
        }
        if observed_roles != expected_roles:
            raise PhaseCExecutionError(
                f"Eligible patient {patient_id} temporal roles do not follow Rule A."
            )
    if inner.groupby("patient_id")["analysis_day"].nunique().ne(25).any():
        raise PhaseCExecutionError("An eligible patient does not have 25 calibration days.")
    if inner.groupby(["patient_id", "analysis_day"])["inner_block"].nunique().ne(1).any():
        raise PhaseCExecutionError("A patient/day is assigned to multiple inner blocks.")
    observed_day_counts = (
        inner.drop_duplicates(["patient_id", "analysis_day", "inner_block"])
        .groupby(["patient_id", "inner_block"])
        .size()
        .unstack("inner_block")
    )
    expected_day_counts = [3, 3, 3, 3, 3, 2, 2, 2, 2, 2]
    if observed_day_counts.shape != (33, 10) or not np.array_equal(
        observed_day_counts.to_numpy(dtype=np.int64),
        np.tile(np.asarray(expected_day_counts, dtype=np.int64), (33, 1)),
    ):
        raise PhaseCExecutionError("Phase C inner-block day counts are invalid.")
    for patient_id in ELIGIBLE_PATIENT_IDS:
        patient_inner = inner.loc[inner["patient_id"].eq(patient_id)]
        sorted_days = np.asarray(
            sorted(int(value) for value in patient_inner["analysis_day"].unique()),
            dtype=np.int64,
        )
        expected_day_to_block = {
            int(day): block
            for block, block_days in enumerate(
                np.array_split(sorted_days, 10), start=1
            )
            for day in block_days
        }
        observed_day_to_block = {
            int(row.analysis_day): int(row.inner_block)
            for row in patient_inner[["analysis_day", "inner_block"]]
            .drop_duplicates()
            .itertuples(index=False)
        }
        if observed_day_to_block != expected_day_to_block:
            raise PhaseCExecutionError(
                f"Patient {patient_id} inner blocks do not match numeric np.array_split."
            )
    ineligible_patients = set(
        temporal.loc[
            temporal["benchmark_role"].eq("ineligible_insufficient_days"),
            "patient_id",
        ].tolist()
    )
    if ineligible_patients != {18, 29}:
        raise PhaseCExecutionError("Patients 18 and 29 are not the exact ineligible set.")

    pls = registry.loc[registry["model_family"].eq("PLSR")].copy()
    if pls["model_config_id"].astype(str).tolist() != list(PLS_CONFIG_IDS):
        raise PhaseCExecutionError("Frozen PLSR candidate IDs/order are invalid.")
    for row, component in zip(pls.to_dict("records"), PLS_COMPONENTS, strict=True):
        parameters = json.loads(str(row["parameter_json"]))
        if parameters != {
            "copy": True,
            "max_iter": 500,
            "n_components": component,
            "scale": False,
            "tol": 1e-6,
        } or bool(row["uses_model_specific_scaler"]) or (
            str(row["estimator_module"]) != "sklearn.cross_decomposition"
            or str(row["estimator_class"]) != "PLSRegression"
            or not pd.isna(row["scaler_parameter_json"])
        ):
            raise PhaseCExecutionError(
                f"Frozen PLSR configuration is invalid: {row['model_config_id']}"
            )
    return inner, temporal, pls.reset_index(drop=True)


def function_nodes(tree: ast.AST) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    return {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return "<dynamic>"


def ordered_calls(node: ast.AST) -> list[tuple[int, int, str]]:
    return sorted(
        (
            (call.lineno, call.col_offset, call_name(call))
            for call in ast.walk(node)
            if isinstance(call, ast.Call)
        ),
        key=lambda item: (item[0], item[1]),
    )


def contains_call_sequence(node: ast.AST, sequence: Sequence[str]) -> bool:
    names = [name for _, _, name in ordered_calls(node)]
    position = 0
    for expected in sequence:
        try:
            position = names.index(expected, position) + 1
        except ValueError:
            return False
    return True


def reachable_functions(
    functions: dict[str, ast.FunctionDef | ast.AsyncFunctionDef], start: str
) -> set[str]:
    reached: set[str] = set()
    pending = [start]
    while pending:
        current = pending.pop()
        if current in reached or current not in functions:
            continue
        reached.add(current)
        for _, _, name in ordered_calls(functions[current]):
            if name in functions and name not in reached:
                pending.append(name)
    return reached


def adapter_methods(source_path: Path, class_name: str) -> set[str]:
    tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return {
                item.name
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
    raise PhaseCExecutionError(f"Adapter class not found: {class_name}")


def verify_engine_architecture(root: Path) -> tuple[dict[str, Any], str]:
    source_bytes = SCRIPT_PATH.read_bytes()
    script_hash = hashlib.sha256(source_bytes).hexdigest()
    source = source_bytes.decode("utf-8")
    tree = ast.parse(source, filename=str(SCRIPT_PATH))
    functions = function_nodes(tree)
    required_functions = {
        "json_safe",
        "execute_inner_fold",
        "execute_patient_inner_cv",
        "predict_heldout_and_issue_scoring_receipt",
        "load_heldout_calibration_references_after_prediction",
        "aggregate_and_select_candidate",
        "validate_candidate_summary_fieldwise",
        "validate_selection_lock_fieldwise",
        "validate_stored_selection_ranking_hash",
        "publish_patient_selection_lock",
        "execute_final_refit_and_prediction",
        "publish_reference_free_prediction_lock",
        "validate_locked_patient",
        "reject_preintent_temp_debris",
        "execute_patient",
        "run_preflight_mode",
        "run_patient_mode",
    }
    functions_present = required_functions.issubset(functions)

    pre_methods = adapter_methods(
        require_regular_file(root, "08_code/phase_c_preprocessing_adapter.py"),
        "PhaseCCompatibleRamanPreprocessor",
    )
    model_methods = adapter_methods(
        require_regular_file(root, "08_code/phase_c_model_adapter.py"),
        "PhaseCCompatibleRamanRegressor",
    )
    required_pre_methods = {
        "fit",
        "transform_training_and_bind",
        "transform_held_out_and_bind",
        "transform_final_validation_and_bind",
    }
    required_model_methods = {
        "fit",
        "load_calibration_target_binding",
        "predict_held_out",
        "predict_final_validation",
    }
    adapters_complete = required_pre_methods.issubset(
        pre_methods
    ) and required_model_methods.issubset(model_methods)

    sensitive = {
        "exclusive_bytes",
        "atomic_json_create",
        "atomic_csv_create",
        "load_phase_c_adapters",
        "load_raw_features",
        "load_axis",
        "prediction_rows",
        "predict_heldout_and_issue_scoring_receipt",
        "exact_heldout_calibration_keys",
        "execute_inner_fold",
        "execute_patient_inner_cv",
        "load_heldout_calibration_references_after_prediction",
        "load_all_inner_bundles",
        "aggregate_and_select_candidate",
        "publish_patient_selection_lock",
        "publish_final_refit_intent",
        "execute_final_refit_and_prediction",
        "publish_reference_free_prediction_lock",
        "initialize_patient_runtime",
        "execute_patient",
        "run_patient_mode",
    }
    preflight_reachable = reachable_functions(functions, "run_preflight_mode")
    preflight_isolated = not bool(preflight_reachable & sensitive)

    inner_sequence = contains_call_sequence(
        functions.get("execute_inner_fold", ast.Pass()),
        (
            "PhaseCCompatibleRamanPreprocessor",
            "fit",
            "transform_training_and_bind",
            "PhaseCCompatibleRamanRegressor",
            "load_calibration_target_binding",
            "fit",
            "transform_held_out_and_bind",
            "predict_heldout_and_issue_scoring_receipt",
            "load_heldout_calibration_references_after_prediction",
        ),
    )
    final_sequence = contains_call_sequence(
        functions.get("execute_final_refit_and_prediction", ast.Pass()),
        (
            "publish_final_refit_intent",
            "PhaseCCompatibleRamanPreprocessor",
            "fit",
            "transform_training_and_bind",
            "PhaseCCompatibleRamanRegressor",
            "load_calibration_target_binding",
            "fit",
            "transform_final_validation_and_bind",
            "predict_final_validation",
            "publish_reference_free_prediction_lock",
        ),
    )
    selection_before_final = contains_call_sequence(
        functions.get("execute_patient", ast.Pass()),
        (
            "execute_patient_inner_cv",
            "aggregate_and_select_candidate",
            "publish_patient_selection_lock",
            "execute_final_refit_and_prediction",
        ),
    )
    inner_source = ast.get_source_segment(
        source, functions.get("execute_patient_inner_cv", ast.Pass())
    ) or ""
    selection_source = ast.get_source_segment(
        source, functions.get("aggregate_and_select_candidate", ast.Pass())
    ) or ""
    serializer_source = ast.get_source_segment(
        source, functions.get("json_safe", ast.Pass())
    ) or ""
    summary_validator_source = ast.get_source_segment(
        source, functions.get("validate_candidate_summary_fieldwise", ast.Pass())
    ) or ""
    candidate_validator_source = ast.get_source_segment(
        source, functions.get("validate_candidate_evidence_row", ast.Pass())
    ) or ""
    selection_validator_source = ast.get_source_segment(
        source, functions.get("validate_selection_lock_fieldwise", ast.Pass())
    ) or ""
    stored_hash_source = ast.get_source_segment(
        source, functions.get("validate_stored_selection_ranking_hash", ast.Pass())
    ) or ""
    locked_validator_source = ast.get_source_segment(
        source, functions.get("validate_locked_patient", ast.Pass())
    ) or ""
    patient_source = ast.get_source_segment(
        source, functions.get("execute_patient", ast.Pass())
    ) or ""
    preintent_source = ast.get_source_segment(
        source, functions.get("validate_preintent_patient_inventory", ast.Pass())
    ) or ""
    debris_source = ast.get_source_segment(
        source, functions.get("reject_preintent_temp_debris", ast.Pass())
    ) or ""
    final_source = ast.get_source_segment(
        source, functions.get("execute_final_refit_and_prediction", ast.Pass())
    ) or ""
    prediction_lock_source = ast.get_source_segment(
        source, functions.get("publish_reference_free_prediction_lock", ast.Pass())
    ) or ""
    heldout_loader_source = ast.get_source_segment(
        source,
        functions.get(
            "load_heldout_calibration_references_after_prediction", ast.Pass()
        ),
    ) or ""
    heldout_loader_source += ast.get_source_segment(
        source, functions.get("exact_heldout_calibration_keys", ast.Pass())
    ) or ""
    heldout_loader_source += ast.get_source_segment(
        source,
        functions.get("predict_heldout_and_issue_scoring_receipt", ast.Pass()),
    ) or ""
    exact_loop = (
        "for configuration in configurations.to_dict(\"records\")" in inner_source
        and "for held_out_block in range(1, 11)" in inner_source
    )
    selection_rule = all(
        token in selection_source
        for token in (
            "sum_squared_error",
            "sum_absolute_error",
            "math.sqrt",
            "SELECTION_TOLERANCE",
            "< SELECTION_TOLERANCE",
            "min(tied",
            "n_components",
            "expected_calibration",
        )
    )
    archival_tolerance_isolated_from_ranking = all(
        token not in selection_source
        for token in (
            "ARCHIVAL_FLOAT_ABSOLUTE_TOLERANCE",
            "ARCHIVAL_FLOAT_RELATIVE_TOLERANCE",
            "archival_float_matches",
            "math.isclose",
            "np.isclose",
            "np.allclose",
        )
    )
    serializer_bool_position = serializer_source.find("isinstance(value, np.bool_)")
    serializer_integer_position = serializer_source.find("isinstance(value, (np.integer,))")
    serialization_corrected = (
        serializer_bool_position >= 0
        and serializer_integer_position > serializer_bool_position
        and "return bool(value)" in serializer_source
        and "return int(value)" in serializer_source
        and "value = float(value)" in serializer_source
        and "isinstance(value, np.generic)" in serializer_source
        and "UNSUPPORTED_JSON_TYPE" in serializer_source
        and "return str(value)" not in serializer_source
        and "str(key)" not in serializer_source
        and "type(key) is not str" in serializer_source
    )
    native_json_boolean_validation = (
        '"valid": bool(successful)' in selection_source
        and 'type(observed.get("valid")) is not bool' in candidate_validator_source
        and serialization_corrected
    )
    fieldwise_locked_validation = all(
        token in summary_validator_source + selection_validator_source
        for token in (
            "validate_candidate_evidence_row",
            "exact_discrete_matches",
            "selected_oof_rmse",
            "selected_oof_mae",
            "archival_float_matches",
            "selected_model_config_id",
            "selected_n_components",
        )
    ) and all(
        token in locked_validator_source
        for token in (
            "validate_candidate_summary_fieldwise",
            "validate_selection_lock_fieldwise",
        )
    ) and CANDIDATE_FLOAT_FIELDS == (
        "sum_squared_error",
        "sum_absolute_error",
        "pooled_oof_rmse",
        "pooled_oof_mae",
    )
    stored_ranking_hash_bound = all(
        token in stored_hash_source
        for token in (
            "selection_ranking_hash_from_evidence",
            "candidate_summaries",
            "valid_candidate_ranking",
        )
    )
    reference_free_lock = (
        "FINAL_PREDICTION_SCHEMA" in prediction_lock_source
        and "patient_prediction_lock.sha256" in prediction_lock_source
        and all(
            token not in "|".join(FINAL_PREDICTION_SCHEMA).lower()
            for token in (
                "reference",
                "residual",
                "squared_error",
                "absolute_error",
                "rmse",
                "mae",
                "bias",
                "performance",
            )
        )
    )
    final_target_isolated = (
        "glucose_mmol_L" not in final_source
        and "load_heldout_calibration_references_after_prediction" not in final_source
        and "predict_final_validation" in final_source
        and "publish_reference_free_prediction_lock" in final_source
        and not any(
            name.startswith("load_")
            and "final" in name
            and ("reference" in name or "glucose" in name or "target" in name)
            for name in functions
        )
    )
    heldout_loader_sealed = all(
        token in heldout_loader_source
        for token in (
            "_HeldoutPredictionReceipt",
            "_HELDOUT_PREDICTION_RECEIPT_TOKEN",
            "_ISSUED_HELDOUT_PREDICTION_RECEIPTS",
            "predict_held_out",
            "phase_c_inner_day_block_manifest.csv",
            "receipt.held_out_block",
            "receipt.patient_id",
            "skiprows",
        )
    )
    exact_membership = all(
        token in (ast.get_source_segment(source, functions.get("execute_inner_fold", ast.Pass())) or "")
        for token in (
            "inner_block",
            "training_keys",
            "heldout_keys",
            "patient_id",
        )
    )
    exact_final_refit = all(
        token in final_source
        for token in (
            "PHASE_C_FINAL_CALIBRATION_REFIT",
            "patient_keys",
            "validation_keys",
            "selected_model_config_id",
        )
    )
    generic_routes_absent = all(
        token not in inner_source + final_source
        for token in (".transform(", ".predict(", "raman_preprocessing.RamanPreprocessor", "raman_models.FrozenRamanRegressor")
    )
    unrelated_results_absent = all(
        token not in source.lower()
        for token in (
            "phase" + "_b_random_spectrum",
            "participant" + "_disjoint_nested_cv_phase_a/final_evaluation",
        )
    )
    no_final_performance = (
        "phase_c_performance_calculations" in source
        and "ACTIVITY_COUNTERS[\"phase_c_performance_calculations\"] +=" not in source
    )
    patient_function = functions.get("execute_patient")
    first_patient_statement = (
        patient_function.body[0]
        if isinstance(patient_function, (ast.FunctionDef, ast.AsyncFunctionDef))
        and patient_function.body
        else None
    )
    first_patient_source = (
        ast.get_source_segment(source, first_patient_statement)
        if first_patient_statement is not None
        else ""
    ) or ""
    patient_01_rejected_first = (
        isinstance(first_patient_statement, ast.If)
        and "patient_id == 1" in first_patient_source
        and "PATIENT_01_IMMUTABLE_RECOVERY_COMMIT" in first_patient_source
    )
    postselection_fail_closed = all(
        token in patient_source
        for token in (
            '"candidate_summary.json"',
            '"patient_selection_lock.json"',
            '"final_refit_intent.json"',
            '"AMBIGUOUS_POSTSELECTION_STATE"',
        )
    ) and all(
        token not in preintent_source
        for token in ('"candidate_summary.json"', '"patient_selection_lock.json"')
    )
    no_automatic_evidence_deletion = (
        "reject_preintent_temp_debris" in patient_source
        and ".unlink(" not in debris_source
        and "recover_preintent_temp_debris" not in patient_source
    )
    implemented = all(
        (
            functions_present,
            adapters_complete,
            preflight_isolated,
            inner_sequence,
            final_sequence,
            selection_before_final,
            exact_loop,
            exact_membership,
            selection_rule,
            archival_tolerance_isolated_from_ranking,
            serialization_corrected,
            native_json_boolean_validation,
            fieldwise_locked_validation,
            stored_ranking_hash_bound,
            reference_free_lock,
            final_target_isolated,
            heldout_loader_sealed,
            exact_final_refit,
            generic_routes_absent,
            unrelated_results_absent,
            no_final_performance,
            patient_01_rejected_first,
            postselection_fail_closed,
            no_automatic_evidence_deletion,
        )
    )
    return (
        {
            "implemented": implemented,
            "required_functions_present": functions_present,
            "required_adapter_methods_present": adapters_complete,
            "preflight_call_graph_isolated": preflight_isolated,
            "patient_local_8_by_10_loop_implemented": exact_loop,
            "exact_patient_local_membership_implemented": exact_membership,
            "prediction_first_inner_scoring_implemented": inner_sequence,
            "heldout_reference_loader_membership_sealed": heldout_loader_sealed,
            "pooled_oof_rmse_and_tie_rule_implemented": selection_rule,
            "serialization_defect_corrected": serialization_corrected,
            "native_json_boolean_validation": native_json_boolean_validation,
            "fieldwise_locked_runtime_validation": fieldwise_locked_validation,
            "stored_ranking_hash_bound_to_stored_payload": stored_ranking_hash_bound,
            "archival_float_absolute_tolerance": ARCHIVAL_FLOAT_ABSOLUTE_TOLERANCE,
            "archival_float_relative_tolerance": ARCHIVAL_FLOAT_RELATIVE_TOLERANCE,
            "archival_float_tolerance_affects_ranking": not archival_tolerance_isolated_from_ranking,
            "selection_lock_before_validation_implemented": selection_before_final,
            "exact_final_refit_sequence_implemented": final_sequence,
            "exact_final_calibration_membership_implemented": exact_final_refit,
            "reference_free_prediction_lock_implemented": reference_free_lock,
            "final_validation_target_isolation_implemented": final_target_isolated,
            "generic_blocked_routes_absent": generic_routes_absent,
            "phase_a_phase_b_results_absent": unrelated_results_absent,
            "final_performance_calculation_absent": no_final_performance,
            "patient_01_immutable_execution_rejection": patient_01_rejected_first,
            "postselection_resume_fail_closed": postselection_fail_closed,
            "automatic_evidence_deletion_absent": no_automatic_evidence_deletion,
        },
        script_hash,
    )


def verify_serializer_runtime_contract() -> dict[str, Any]:
    converted = json_safe(np.bool_(True))
    native_document = json.loads(canonical_json({"valid": np.bool_(True)}))
    unsupported_numpy_rejected = False
    unsupported_key_rejected = False
    try:
        json_safe(np.datetime64("2026-08-24"))
    except PhaseCExecutionError as exc:
        unsupported_numpy_rejected = exc.code == "UNSUPPORTED_JSON_TYPE"
    try:
        json_safe({np.int64(1): "unsupported"})
    except PhaseCExecutionError as exc:
        unsupported_key_rejected = exc.code == "UNSUPPORTED_JSON_TYPE"
    result = {
        "np_bool_converts_to_native_bool": type(converted) is bool and converted is True,
        "valid_round_trips_as_native_json_boolean": type(native_document.get("valid"))
        is bool
        and native_document.get("valid") is True,
        "unsupported_numpy_scalar_rejected": unsupported_numpy_rejected,
        "unsupported_mapping_key_rejected": unsupported_key_rejected,
    }
    if not all(result.values()):
        raise PhaseCExecutionError(
            "The corrected v2 governed JSON serializer contract is not fail-closed.",
            "V2_SERIALIZER_CONTRACT_INVALID",
        )
    return result


def derive_remaining_population(
    inner: pd.DataFrame,
    temporal: pd.DataFrame,
    configurations: pd.DataFrame,
    recovered_patient_01: dict[str, Any],
) -> dict[str, Any]:
    eligible = tuple(sorted(int(value) for value in inner["patient_id"].unique()))
    remaining = tuple(patient_id for patient_id in eligible if patient_id != 1)
    validation = temporal.loc[temporal["benchmark_role"].eq("validation")]
    patient_01_validation = validation.loc[validation["patient_id"].eq(1)]
    remaining_validation = validation.loc[
        validation["patient_id"].isin(REMAINING_ELIGIBLE_PATIENT_IDS)
    ]
    remaining_blocks = inner.loc[
        inner["patient_id"].isin(REMAINING_ELIGIBLE_PATIENT_IDS)
    ].groupby("patient_id")["inner_block"].nunique()
    observed = {
        "all_eligible_patient_ids": list(eligible),
        "remaining_eligible_patient_ids": list(remaining),
        "remaining_eligible_patients": len(remaining),
        "remaining_expected_inner_fits": len(remaining)
        * len(configurations)
        * int(remaining_blocks.min()),
        "remaining_expected_final_refits": len(remaining),
        "global_reserved_validation_spectra": len(validation),
        "recovered_patient_01_predictions": len(patient_01_validation),
        "remaining_expected_validation_predictions": len(remaining_validation),
    }
    if (
        eligible != ELIGIBLE_PATIENT_IDS
        or remaining != REMAINING_ELIGIBLE_PATIENT_IDS
        or len(remaining_blocks) != 32
        or not remaining_blocks.eq(10).all()
        or len(configurations) != 8
        or set(validation["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or observed["remaining_eligible_patients"] != 32
        or observed["remaining_expected_inner_fits"] != EXPECTED_INNER_FITS
        or observed["remaining_expected_final_refits"] != EXPECTED_FINAL_REFITS
        or observed["global_reserved_validation_spectra"]
        != GLOBAL_VALIDATION_PREDICTIONS
        or observed["recovered_patient_01_predictions"]
        != RECOVERED_PATIENT_01_PREDICTIONS
        or observed["recovered_patient_01_predictions"]
        != recovered_patient_01["reference_free_prediction_rows"]
        or observed["remaining_expected_validation_predictions"]
        != EXPECTED_VALIDATION_PREDICTIONS
        or len(validation)
        != len(patient_01_validation) + len(remaining_validation)
    ):
        raise PhaseCExecutionError(
            "Remaining Phase C population/workload does not match frozen target-free manifests.",
            "REMAINING_PHASE_C_POPULATION_INVALID",
        )
    return observed


def run_structural_gate(root: Path, recorder: Recorder) -> StructuralContext:
    hashes_before = snapshot_expected(root)
    recovery_hashes_before = snapshot_recovery_authorities(root)
    recovered_patient_01, verified_recovery_hashes = (
        load_recovered_patient_01_authority(root)
    )
    base_snapshot_before = validate_v2_preflight_base_boundary(
        root, allow_published_v2=False
    )
    temporal_sidecar = verify_sidecar(
        root,
        "02_audit/phase_c_temporal_protocol_hashes.sha256",
        TEMPORAL_SIDECAR_MEMBERS,
    )
    compatibility_sidecar = verify_sidecar(
        root,
        "02_audit/phase_c_implementation_compatibility_hashes.sha256",
        COMPATIBILITY_SIDECAR_MEMBERS,
    )
    compatibility_audit = load_compatibility_audit(root)
    inner, temporal, configurations = load_structural_inputs(root)
    architecture, script_hash = verify_engine_architecture(root)
    serializer_contract = verify_serializer_runtime_contract()
    population = derive_remaining_population(
        inner, temporal, configurations, recovered_patient_01
    )

    role_counts = {
        str(key): int(value)
        for key, value in temporal["benchmark_role"].value_counts().to_dict().items()
    }
    recorder.add(
        "governance",
        "all original pinned Phase C and frozen Phase A hashes",
        EXPECTED_HASHES,
        hashes_before,
        hashes_before == EXPECTED_HASHES,
    )
    recorder.add(
        "recovery governance",
        "all seven recovery authority hashes",
        RECOVERY_AUTHORITIES,
        recovery_hashes_before,
        recovery_hashes_before == RECOVERY_AUTHORITIES,
    )
    recorder.add(
        "recovery governance",
        "recovery sidecar exact six-member authority",
        RECOVERY_SIDECAR_MEMBERS,
        verify_sidecar(
            root,
            "02_audit/phase_c_patient01_recovery_hashes.sha256",
            RECOVERY_SIDECAR_MEMBERS,
        ),
        True,
    )
    recorder.add(
        "governance",
        "temporal protocol sidecar exact",
        TEMPORAL_SIDECAR_MEMBERS,
        temporal_sidecar,
        temporal_sidecar == dict(sorted(TEMPORAL_SIDECAR_MEMBERS.items())),
    )
    recorder.add(
        "governance",
        "compatibility sidecar exact",
        COMPATIBILITY_SIDECAR_MEMBERS,
        compatibility_sidecar,
        compatibility_sidecar == dict(sorted(COMPATIBILITY_SIDECAR_MEMBERS.items())),
    )
    recorder.add(
        "compatibility",
        "compatibility audit 15 of 15 zero-activity PASS",
        True,
        {
            "status": compatibility_audit["status"],
            "check_summary": compatibility_audit["check_summary"],
            "activity_counters": compatibility_audit["activity_counters"],
        },
        True,
    )
    recorder.add(
        "recovery governance",
        "Patient 1 immutable recovery audit 18 of 18 PASS",
        {
            "status": "PASS",
            "checks_passed": 18,
            "accepted_without_rerun": True,
            "script_31_retired": True,
            "runtime_immutable": True,
        },
        {
            "status": recovered_patient_01["status"],
            "checks_passed": recovered_patient_01["checks_passed"],
            "accepted_without_rerun": recovered_patient_01[
                "patient_01_accepted_without_rerun"
            ],
            "script_31_retired": recovered_patient_01[
                "historical_script_31_retired_for_new_patients"
            ],
            "runtime_immutable": recovered_patient_01["runtime_immutable"],
        },
        True,
    )
    recorder.add(
        "recovery governance",
        "Patient 1 prediction lock exact",
        RECOVERY_AUTHORITIES[PATIENT_01_LOCK_REL],
        recovered_patient_01["prediction_lock_sha256"],
        recovered_patient_01["prediction_lock_sha256"]
        == RECOVERY_AUTHORITIES[PATIENT_01_LOCK_REL],
    )
    recorder.add(
        "recovery governance",
        "historical Script 31 and preflight unchanged",
        {
            "script_31": RECOVERY_AUTHORITIES[
                "08_code/31_run_phase_c_patient_specific_temporal.py"
            ],
            "historical_preflight": RECOVERY_AUTHORITIES[HISTORICAL_PREFLIGHT_REL],
        },
        {
            "script_31": recovery_hashes_before[
                "08_code/31_run_phase_c_patient_specific_temporal.py"
            ],
            "historical_preflight": recovery_hashes_before[HISTORICAL_PREFLIGHT_REL],
        },
        True,
    )
    recorder.add("structure", "eligible patients", 33, inner["patient_id"].nunique(), inner["patient_id"].nunique() == 33)
    recorder.add("structure", "calibration spectra", 3279, len(inner), len(inner) == 3279)
    recorder.add("structure", "temporal role counts", {"calibration": 3279, "validation": 666, "unassigned_middle": 165, "ineligible_insufficient_days": 231}, role_counts, role_counts == {"calibration": 3279, "validation": 666, "unassigned_middle": 165, "ineligible_insufficient_days": 231})
    recorder.add("structure", "25 calibration days per patient", True, bool(inner.groupby("patient_id")["analysis_day"].nunique().eq(25).all()), bool(inner.groupby("patient_id")["analysis_day"].nunique().eq(25).all()))
    recorder.add("structure", "10 inner blocks per patient", True, bool(inner.groupby("patient_id")["inner_block"].nunique().eq(10).all()), bool(inner.groupby("patient_id")["inner_block"].nunique().eq(10).all()))
    recorder.add("structure", "eight PLSR candidates", list(PLS_CONFIG_IDS), configurations["model_config_id"].astype(str).tolist(), configurations["model_config_id"].astype(str).tolist() == list(PLS_CONFIG_IDS))
    recorder.add("workload", "remaining eligible patients", 32, population["remaining_eligible_patients"], population["remaining_eligible_patients"] == 32)
    recorder.add("workload", "remaining expected inner model fits", EXPECTED_INNER_FITS, population["remaining_expected_inner_fits"], population["remaining_expected_inner_fits"] == EXPECTED_INNER_FITS)
    recorder.add("workload", "remaining expected selected final refits", EXPECTED_FINAL_REFITS, population["remaining_expected_final_refits"], population["remaining_expected_final_refits"] == EXPECTED_FINAL_REFITS)
    recorder.add("workload", "global reserved validation spectra", GLOBAL_VALIDATION_PREDICTIONS, population["global_reserved_validation_spectra"], population["global_reserved_validation_spectra"] == GLOBAL_VALIDATION_PREDICTIONS)
    recorder.add("workload", "recovered Patient 1 predictions", RECOVERED_PATIENT_01_PREDICTIONS, population["recovered_patient_01_predictions"], population["recovered_patient_01_predictions"] == RECOVERED_PATIENT_01_PREDICTIONS)
    recorder.add("workload", "remaining expected validation predictions", EXPECTED_VALIDATION_PREDICTIONS, population["remaining_expected_validation_predictions"], population["remaining_expected_validation_predictions"] == EXPECTED_VALIDATION_PREDICTIONS)
    recorder.add("serializer", "np.bool_ and native JSON Boolean correction", True, serializer_contract, all(serializer_contract.values()))
    recorder.add("locked validation", "explicit fieldwise discrete/archival-float validator", True, architecture["fieldwise_locked_runtime_validation"], architecture["fieldwise_locked_runtime_validation"])
    recorder.add("locked validation", "archival float tolerance", {"absolute": 1e-12, "relative": 0.0}, {"absolute": architecture["archival_float_absolute_tolerance"], "relative": architecture["archival_float_relative_tolerance"]}, architecture["archival_float_absolute_tolerance"] == 1e-12 and architecture["archival_float_relative_tolerance"] == 0.0)
    recorder.add("selection", "archival validation tolerance does not affect ranking", False, architecture["archival_float_tolerance_affects_ranking"], architecture["archival_float_tolerance_affects_ranking"] is False)
    recorder.add("execution boundary", "Patient 1 immutable execution rejection", True, architecture["patient_01_immutable_execution_rejection"], architecture["patient_01_immutable_execution_rejection"])
    recorder.add("architecture", "future patient execution path", True, architecture, architecture["implemented"])
    zero_activity = ACTIVITY_COUNTERS == {
        "phase_c_inner_fits": 0,
        "phase_c_oof_predictions": 0,
        "phase_c_lv_selections": 0,
        "phase_c_final_refits": 0,
        "phase_c_validation_predictions": 0,
        "phase_c_performance_calculations": 0,
        "calibration_targets_loaded": 0,
        "final_validation_glucose_loaded": False,
    }
    recorder.add("scope", "preflight zero-activity counters", True, ACTIVITY_COUNTERS, zero_activity)
    recorder.add(
        "output boundary",
        "existing base contains only recovered Patient 1 evidence and no Patient 2+ evidence",
        True,
        True,
        True,
    )

    hashes_after = snapshot_expected(root)
    recovery_hashes_after = snapshot_recovery_authorities(root)
    recovered_after, _ = load_recovered_patient_01_authority(root)
    base_snapshot_after = validate_v2_preflight_base_boundary(
        root, allow_published_v2=False
    )
    recorder.add("immutability", "governed inputs unchanged during structural gate", hashes_before, hashes_after, hashes_after == hashes_before)
    recorder.add("immutability", "recovery authorities unchanged during structural gate", recovery_hashes_before, recovery_hashes_after, recovery_hashes_after == recovery_hashes_before == verified_recovery_hashes)
    recorder.add("immutability", "Patient 1 recovery commit unchanged during structural gate", recovered_patient_01["runtime_snapshot_sha256"], recovered_after["runtime_snapshot_sha256"], recovered_after == recovered_patient_01)
    recorder.add("immutability", "historical Phase C base unchanged during structural gate", base_snapshot_before, base_snapshot_after, base_snapshot_after == base_snapshot_before)
    if sha256(SCRIPT_PATH) != script_hash:
        recorder.add("immutability", "Script 33 unchanged during AST audit", script_hash, sha256(SCRIPT_PATH), False)
    else:
        recorder.add("immutability", "Script 33 unchanged during AST audit", script_hash, script_hash, True)
    return StructuralContext(
        inner=inner,
        temporal=temporal,
        configurations=configurations,
        hashes=hashes_after,
        recovery_hashes=recovery_hashes_after,
        recovered_patient_01=recovered_after,
        historical_base_snapshot=base_snapshot_after,
        script_sha256=script_hash,
        architecture=architecture,
    )


def build_preflight_report(root: Path) -> dict[str, Any]:
    recorder = Recorder()
    context = run_structural_gate(root, recorder)
    if not recorder.passed:
        failed = [row["name"] for row in recorder.checks if row["status"] != "PASS"]
        raise PhaseCExecutionError(f"Preflight checks failed: {failed}")
    role_counts = {
        str(key): int(value)
        for key, value in context.temporal["benchmark_role"].value_counts().to_dict().items()
    }
    return json_safe(
        {
            "schema_version": "1.0",
            "artifact_type": "PHASE_C_V2_PRODUCTION_EXECUTION_PREFLIGHT",
            "mode": "PREFLIGHT_ONLY",
            "status": "PASS",
            "created_at_utc": utc_now(),
            "required_label": LABEL,
            "evaluation_authorized_by_this_run": False,
            "original_governed_hashes": context.hashes,
            "recovery_authority_hashes": context.recovery_hashes,
            "script_33_sha256": context.script_sha256,
            "historical_script_31_sha256": context.recovery_hashes[
                "08_code/31_run_phase_c_patient_specific_temporal.py"
            ],
            "historical_preflight_sha256": context.recovery_hashes[
                HISTORICAL_PREFLIGHT_REL
            ],
            "recovered_patient_01": context.recovered_patient_01,
            "historical_base_snapshot": context.historical_base_snapshot,
            "structural_summary": {
                "all_eligible_patients": 33,
                "remaining_eligible_patients": 32,
                "remaining_eligible_patient_ids": list(REMAINING_ELIGIBLE_PATIENT_IDS),
                "calibration_spectra": 3279,
                "global_reserved_validation_spectra": GLOBAL_VALIDATION_PREDICTIONS,
                "recovered_patient_01_predictions": RECOVERED_PATIENT_01_PREDICTIONS,
                "remaining_expected_validation_predictions": EXPECTED_VALIDATION_PREDICTIONS,
                "unassigned_middle_spectra": 165,
                "ineligible_spectra": 231,
                "calibration_days_per_patient": 25,
                "inner_blocks_per_patient": 10,
                "inner_block_day_counts": [3, 3, 3, 3, 3, 2, 2, 2, 2, 2],
                "pls_candidates": 8,
                "remaining_expected_inner_fits": EXPECTED_INNER_FITS,
                "remaining_expected_final_selected_refits": EXPECTED_FINAL_REFITS,
            },
            "architecture": context.architecture,
            "data_access_boundary": {
                "metadata_access_mode": "SHA256_BYTES_ONLY",
                "metadata_glucose_parsed": False,
                "calibration_targets_loaded": 0,
                "final_validation_glucose_loaded": False,
                "phase_a_performance_loaded": False,
                "phase_b_result_loaded": False,
            },
            "activity_counters": dict(ACTIVITY_COUNTERS),
            "check_summary": {
                "total": len(recorder.checks),
                "passed": sum(row["status"] == "PASS" for row in recorder.checks),
                "failed": sum(row["status"] != "PASS" for row in recorder.checks),
            },
            "checks": recorder.checks,
            "outputs": {"preflight_json": PREFLIGHT_REL},
        }
    )


def write_fsynced(path: Path, raw: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def publish_preflight(root: Path, report: dict[str, Any]) -> str:
    base_snapshot = validate_v2_preflight_base_boundary(
        root, allow_published_v2=False
    )
    staging = BASE_PATH / f".{PREFLIGHT_PATH.name}.{os.getpid()}.tmp"
    if staging.exists() or staging.is_symlink():
        raise PhaseCExecutionError(f"V2 preflight staging path already exists: {staging}")
    linked = False
    try:
        raw = canonical_json(report)
        write_fsynced(staging, raw)
        reloaded = json.loads(staging.read_text(encoding="utf-8"))
        if reloaded != report or canonical_json(reloaded) != raw:
            raise PhaseCExecutionError("Staged preflight failed exact JSON round trip.")
        if snapshot_expected(root) != report["original_governed_hashes"]:
            raise PhaseCExecutionError("Governed input changed before preflight commit.")
        if snapshot_recovery_authorities(root) != report["recovery_authority_hashes"]:
            raise PhaseCExecutionError("Recovery authority changed before preflight commit.")
        recovered_before, _ = load_recovered_patient_01_authority(root)
        if recovered_before != report["recovered_patient_01"]:
            raise PhaseCExecutionError("Patient 1 recovery commit changed before publication.")
        expected_staging_names = {
            Path(HISTORICAL_PREFLIGHT_REL).name,
            "runtime",
            Path(PATIENT_01_PROCESS_LOCK_REL).name,
            Path(PATIENT_01_ARCHIVE_REL).name,
            staging.name,
        }
        if (
            snapshot_historical_patient_01_base(root) != base_snapshot
            or {path.name for path in BASE_PATH.iterdir()} != expected_staging_names
            or PREFLIGHT_PATH.exists()
            or PREFLIGHT_PATH.is_symlink()
        ):
            raise PhaseCExecutionError("Historical Phase C base changed before publication.")
        if sha256(SCRIPT_PATH) != report["script_33_sha256"]:
            raise PhaseCExecutionError("Script 33 changed before preflight commit.")
        os.link(staging, PREFLIGHT_PATH)
        linked = True
        staging.unlink()
        if PREFLIGHT_PATH.read_bytes() != raw:
            raise PhaseCExecutionError("Published preflight bytes differ from staging.")
        if json.loads(PREFLIGHT_PATH.read_text(encoding="utf-8")) != report:
            raise PhaseCExecutionError("Published preflight JSON differs from governed report.")
        if snapshot_expected(root) != report["original_governed_hashes"]:
            raise PhaseCExecutionError("Governed input changed after preflight commit.")
        if snapshot_recovery_authorities(root) != report["recovery_authority_hashes"]:
            raise PhaseCExecutionError("Recovery authority changed after preflight commit.")
        recovered_after, _ = load_recovered_patient_01_authority(root)
        if recovered_after != report["recovered_patient_01"]:
            raise PhaseCExecutionError("Patient 1 recovery commit changed after publication.")
        if validate_v2_preflight_base_boundary(root, True) != base_snapshot:
            raise PhaseCExecutionError("Historical Phase C base changed after publication.")
        if sha256(SCRIPT_PATH) != report["script_33_sha256"]:
            raise PhaseCExecutionError("Script 33 changed after preflight commit.")
        final_raw = PREFLIGHT_PATH.read_bytes()
        if final_raw != raw or canonical_json(
            json.loads(final_raw.decode("utf-8"))
        ) != raw:
            raise PhaseCExecutionError(
                "Published v2 preflight changed during final authority validation."
            )
        return hashlib.sha256(final_raw).hexdigest()
    except BaseException:
        if linked:
            try:
                PREFLIGHT_PATH.unlink()
            except OSError:
                pass
        raise
    finally:
        if staging.exists() and not staging.is_symlink():
            try:
                staging.unlink()
            except OSError:
                pass


def preflight_summary_values(report: dict[str, Any] | None) -> dict[str, Any]:
    if report is None:
        return {
            "recovered_patient_01": False,
            "patient_01_rejection": False,
            "historical_script_unchanged": False,
            "historical_script_retired": False,
            "serialization_corrected": False,
            "native_boolean": False,
            "fieldwise_validation": False,
            "tolerance_affects_ranking": False,
            "prediction_first": False,
            "selection_lock": False,
            "prediction_lock": False,
            "target_isolation": False,
        }
    architecture = report["architecture"]
    return {
        "recovered_patient_01": report["recovered_patient_01"][
            "patient_01_accepted_without_rerun"
        ],
        "patient_01_rejection": architecture[
            "patient_01_immutable_execution_rejection"
        ],
        "historical_script_unchanged": report["historical_script_31_sha256"]
        == RECOVERY_AUTHORITIES[
            "08_code/31_run_phase_c_patient_specific_temporal.py"
        ],
        "historical_script_retired": report["recovered_patient_01"][
            "historical_script_31_retired_for_new_patients"
        ],
        "serialization_corrected": architecture["serialization_defect_corrected"],
        "native_boolean": architecture["native_json_boolean_validation"],
        "fieldwise_validation": architecture["fieldwise_locked_runtime_validation"],
        "tolerance_affects_ranking": architecture[
            "archival_float_tolerance_affects_ranking"
        ],
        "prediction_first": architecture["prediction_first_inner_scoring_implemented"],
        "selection_lock": architecture["selection_lock_before_validation_implemented"],
        "prediction_lock": architecture["reference_free_prediction_lock_implemented"],
        "target_isolation": architecture["final_validation_target_isolation_implemented"],
    }


def print_preflight_summary(
    status: str,
    report: dict[str, Any] | None,
    preflight_hash: str | None,
    error: str | None = None,
) -> None:
    values = preflight_summary_values(report)
    script_hash = sha256(SCRIPT_PATH) if SCRIPT_PATH.is_file() else "UNAVAILABLE"
    print("PHASE C V2 PRODUCTION EXECUTION PREFLIGHT")
    print()
    print(f"Status: {status}")
    print(f"Recovered Patient 1 accepted: {values['recovered_patient_01']}")
    print(f"Patient 1 immutable execution rejection: {'PASS' if values['patient_01_rejection'] else 'FAIL'}")
    print(f"Historical Script31 unchanged: {values['historical_script_unchanged']}")
    print(f"Historical Script31 retired for new patients: {values['historical_script_retired']}")
    print(f"Serialization defect corrected: {values['serialization_corrected']}")
    print(f"Native JSON Boolean validation: {'PASS' if values['native_boolean'] else 'FAIL'}")
    print(f"Fieldwise locked-runtime validation: {'PASS' if values['fieldwise_validation'] else 'FAIL'}")
    print(f"Archival float tolerance affects ranking: {values['tolerance_affects_ranking']}")
    print("Remaining eligible patients: 32")
    print("Remaining expected inner fits: 2560")
    print("Remaining expected final refits: 32")
    print("Global reserved validation spectra: 666")
    print("Recovered Patient 1 predictions: 20")
    print("Remaining expected validation predictions: 646")
    print(f"Prediction-first inner scoring implemented: {values['prediction_first']}")
    print(f"Selection-lock-before-validation implemented: {values['selection_lock']}")
    print(f"Reference-free final prediction lock implemented: {values['prediction_lock']}")
    print(f"Final-validation target isolation: {values['target_isolation']}")
    print(f"Phase C inner fits: {ACTIVITY_COUNTERS['phase_c_inner_fits']}")
    print(f"Phase C OOF predictions: {ACTIVITY_COUNTERS['phase_c_oof_predictions']}")
    print(f"Phase C LV selections: {ACTIVITY_COUNTERS['phase_c_lv_selections']}")
    print(f"Phase C final refits: {ACTIVITY_COUNTERS['phase_c_final_refits']}")
    print(f"Phase C validation predictions: {ACTIVITY_COUNTERS['phase_c_validation_predictions']}")
    print(f"Phase C performance calculated: {ACTIVITY_COUNTERS['phase_c_performance_calculations'] != 0}")
    print(f"Calibration targets loaded: {ACTIVITY_COUNTERS['calibration_targets_loaded']}")
    print(f"Final-validation glucose loaded: {ACTIVITY_COUNTERS['final_validation_glucose_loaded']}")
    print(f"Script 33 SHA-256: {script_hash}")
    print(f"V2 preflight SHA-256: {preflight_hash or 'UNAVAILABLE'}")
    if error:
        print(f"ERROR: {error}")
    print("STOP.")


def run_preflight_mode() -> int:
    report: dict[str, Any] | None = None
    try:
        report = build_preflight_report(PROJECT_ROOT)
        preflight_hash = publish_preflight(PROJECT_ROOT, report)
    except Exception as exc:
        print_preflight_summary("FAIL", report, None, str(exc))
        return 1
    print_preflight_summary("PASS", report, preflight_hash)
    return 0


# ---------------------------------------------------------------------------
# Dormant future --patient execution path.  It is never reached by --preflight.
# ---------------------------------------------------------------------------


def project_relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise PhaseCExecutionError(f"Path escapes project root: {path}") from exc


def exclusive_bytes(path: Path, raw: bytes) -> None:
    if path.exists() or path.is_symlink():
        raise PhaseCExecutionError(f"Refusing to overwrite existing artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.parent / f".{path.name}.{os.getpid()}.tmp"
    if staging.exists() or staging.is_symlink():
        raise PhaseCExecutionError(f"Staging path already exists: {staging}")
    linked = False
    try:
        write_fsynced(staging, raw)
        if os.name == "nt":
            os.rename(staging, path)
            linked = True
        else:
            os.link(staging, path)
            linked = True
            staging.unlink()
        if path.read_bytes() != raw:
            raise PhaseCExecutionError(f"Published artifact differs from staging: {path}")
    except BaseException:
        if linked:
            try:
                path.unlink()
            except OSError:
                pass
        raise
    finally:
        if staging.exists():
            try:
                staging.unlink()
            except OSError:
                pass


def atomic_json_create(path: Path, document: dict[str, Any]) -> None:
    raw = canonical_json(document)
    exclusive_bytes(path, raw)
    if json.loads(path.read_text(encoding="utf-8")) != json_safe(document):
        raise PhaseCExecutionError(f"Published JSON failed round trip: {path}")


def atomic_csv_create(path: Path, frame: pd.DataFrame) -> None:
    text = frame.to_csv(index=False, lineterminator="\n", float_format="%.17g")
    exclusive_bytes(path, text.encode("utf-8"))


class PatientProcessLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.handle: Any | None = None

    def __enter__(self) -> "PatientProcessLock":
        import msvcrt

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+b")
        if self.path.stat().st_size == 0:
            self.handle.write(b"0")
            self.handle.flush()
        self.handle.seek(0)
        try:
            msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            self.handle.close()
            self.handle = None
            raise PhaseCExecutionError(
                f"Patient execution is already locked: {self.path}",
                "PATIENT_PROCESS_LOCKED",
            ) from exc
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        import msvcrt

        if self.handle is not None:
            self.handle.seek(0)
            try:
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            finally:
                self.handle.close()
                self.handle = None


def load_phase_c_adapters(root: Path) -> tuple[Any, Any]:
    before = snapshot_expected(root)
    code_dir = str(root / "08_code")
    if code_dir not in sys.path:
        sys.path.insert(0, code_dir)
    preprocessing = importlib.import_module("phase_c_preprocessing_adapter")
    model = importlib.import_module("phase_c_model_adapter")
    if Path(preprocessing.__file__).resolve() != (root / "08_code/phase_c_preprocessing_adapter.py").resolve():
        raise PhaseCExecutionError("Phase C preprocessing adapter import origin mismatch.")
    if Path(model.__file__).resolve() != (root / "08_code/phase_c_model_adapter.py").resolve():
        raise PhaseCExecutionError("Phase C model adapter import origin mismatch.")
    if snapshot_expected(root) != before:
        raise PhaseCExecutionError("Governed source changed during adapter import.")
    return preprocessing, model


def verify_published_preflight(root: Path) -> dict[str, Any]:
    path = require_regular_file(root, PREFLIGHT_REL)
    report = json.loads(path.read_text(encoding="utf-8"))
    if canonical_json(report) != path.read_bytes():
        raise PhaseCExecutionError("Published Phase C v2 preflight is not canonical JSON.")
    architecture, audited_script_hash = verify_engine_architecture(root)
    recovered_patient_01, recovery_hashes = load_recovered_patient_01_authority(root)
    checks = report.get("checks")
    if (
        report.get("schema_version") != "1.0"
        or report.get("artifact_type") != "PHASE_C_V2_PRODUCTION_EXECUTION_PREFLIGHT"
        or report.get("status") != "PASS"
        or report.get("mode") != "PREFLIGHT_ONLY"
        or report.get("required_label") != LABEL
        or report.get("evaluation_authorized_by_this_run") is not False
        or report.get("script_33_sha256") != sha256(SCRIPT_PATH)
        or report.get("script_33_sha256") != audited_script_hash
        or report.get("historical_script_31_sha256")
        != RECOVERY_AUTHORITIES[
            "08_code/31_run_phase_c_patient_specific_temporal.py"
        ]
        or report.get("historical_preflight_sha256")
        != RECOVERY_AUTHORITIES[HISTORICAL_PREFLIGHT_REL]
        or report.get("original_governed_hashes") != snapshot_expected(root)
        or report.get("recovery_authority_hashes") != recovery_hashes
        or report.get("recovered_patient_01") != recovered_patient_01
        or report.get("historical_base_snapshot")
        != snapshot_historical_patient_01_base(root)
        or report.get("architecture") != architecture
        or report.get("structural_summary")
        != {
            "all_eligible_patients": 33,
            "remaining_eligible_patients": 32,
            "remaining_eligible_patient_ids": list(REMAINING_ELIGIBLE_PATIENT_IDS),
            "calibration_spectra": 3279,
            "global_reserved_validation_spectra": GLOBAL_VALIDATION_PREDICTIONS,
            "recovered_patient_01_predictions": RECOVERED_PATIENT_01_PREDICTIONS,
            "remaining_expected_validation_predictions": EXPECTED_VALIDATION_PREDICTIONS,
            "unassigned_middle_spectra": 165,
            "ineligible_spectra": 231,
            "calibration_days_per_patient": 25,
            "inner_blocks_per_patient": 10,
            "inner_block_day_counts": [3, 3, 3, 3, 3, 2, 2, 2, 2, 2],
            "pls_candidates": 8,
            "remaining_expected_inner_fits": EXPECTED_INNER_FITS,
            "remaining_expected_final_selected_refits": EXPECTED_FINAL_REFITS,
        }
        or report.get("data_access_boundary")
        != {
            "metadata_access_mode": "SHA256_BYTES_ONLY",
            "metadata_glucose_parsed": False,
            "calibration_targets_loaded": 0,
            "final_validation_glucose_loaded": False,
            "phase_a_performance_loaded": False,
            "phase_b_result_loaded": False,
        }
        or report.get("activity_counters")
        != {
            "calibration_targets_loaded": 0,
            "final_validation_glucose_loaded": False,
            "phase_c_final_refits": 0,
            "phase_c_inner_fits": 0,
            "phase_c_lv_selections": 0,
            "phase_c_oof_predictions": 0,
            "phase_c_performance_calculations": 0,
            "phase_c_validation_predictions": 0,
        }
        or not isinstance(checks, list)
        or not checks
        or any(not isinstance(row, dict) or row.get("status") != "PASS" for row in checks)
        or report.get("check_summary")
        != {"total": len(checks), "passed": len(checks), "failed": 0}
        or report.get("outputs") != {"preflight_json": PREFLIGHT_REL}
        or not architecture.get("implemented")
    ):
        raise PhaseCExecutionError("Published Phase C preflight is not authoritative.")
    return report


def assert_patient_execution_authority(root: Path, script_hash: str) -> None:
    recovered_patient_01, recovery_hashes = load_recovered_patient_01_authority(root)
    if (
        snapshot_expected(root) != EXPECTED_HASHES
        or recovery_hashes != RECOVERY_AUTHORITIES
        or sha256(SCRIPT_PATH) != script_hash
    ):
        raise PhaseCExecutionError("Patient execution authority changed.")
    report = verify_published_preflight(root)
    if (
        report.get("script_33_sha256") != script_hash
        or report.get("recovered_patient_01") != recovered_patient_01
    ):
        raise PhaseCExecutionError("Published preflight is bound to another engine.")


def patient_runtime_path(patient_id: int) -> Path:
    return RUNTIME_PATH / f"patient_{patient_id:02d}"


def patient_keys(inner: pd.DataFrame, patient_id: int) -> frozenset[IdentityKey]:
    return identity_keys(inner.loc[inner["patient_id"].eq(patient_id)])


def validation_keys(temporal: pd.DataFrame, patient_id: int) -> frozenset[IdentityKey]:
    return identity_keys(
        temporal.loc[
            temporal["patient_id"].eq(patient_id)
            & temporal["benchmark_role"].eq("validation")
        ]
    )


def sorted_key_arrays(
    keys: Iterable[IdentityKey],
) -> tuple[list[IdentityKey], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    ordered = sorted(keys, key=lambda key: (key[0], key[1], key[2], key[3]))
    return (
        ordered,
        np.asarray([key[0] for key in ordered], dtype=str),
        np.asarray([key[1] for key in ordered], dtype=np.int64),
        np.asarray([key[2] for key in ordered], dtype=np.int64),
        np.asarray([key[3] for key in ordered], dtype=np.int64),
    )


def load_raw_features(
    root: Path, keys: frozenset[IdentityKey]
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    ordered, ids, sources, patients, days = sorted_key_arrays(keys)
    if len(ordered) != len(keys) or not ordered:
        raise PhaseCExecutionError("Feature membership is empty or duplicated.")
    spectra_path = require_regular_file(root, "01_raw_extracted/spectra.npy")
    hash_before = sha256(spectra_path)
    if hash_before != EXPECTED_HASHES["01_raw_extracted/spectra.npy"]:
        raise PhaseCExecutionError("Frozen spectra hash mismatch.")
    spectra = np.load(spectra_path, mmap_mode="r", allow_pickle=False)
    if spectra.shape != (4341, 940):
        raise PhaseCExecutionError("Frozen spectra shape mismatch.")
    X = np.ascontiguousarray(spectra[sources], dtype=np.float64)
    if not np.isfinite(X).all() or sha256(spectra_path) != hash_before:
        raise PhaseCExecutionError("Frozen spectra are invalid or changed during load.")
    return X, ids, sources, patients, days


def load_axis(root: Path) -> np.ndarray:
    path = require_regular_file(root, "01_raw_extracted/raman_axis.npy")
    before = sha256(path)
    axis = np.asarray(np.load(path, allow_pickle=False), dtype=np.float64)
    if (
        before != EXPECTED_HASHES["01_raw_extracted/raman_axis.npy"]
        or axis.shape != (940,)
        or not np.isfinite(axis).all()
        or not np.all(np.diff(axis) > 0)
        or sha256(path) != before
    ):
        raise PhaseCExecutionError("Frozen Raman axis is invalid or changed.")
    return axis


def prediction_rows(
    ordered_keys: Sequence[IdentityKey], predictions: np.ndarray
) -> list[dict[str, Any]]:
    values = np.asarray(predictions, dtype=np.float64).reshape(-1)
    if len(values) != len(ordered_keys) or not np.isfinite(values).all():
        raise PhaseCExecutionError("Prediction vector is invalid.")
    return [
        {
            "spectrum_id": key[0],
            "source_row": key[1],
            "patient_id": key[2],
            "analysis_day": key[3],
            "prediction_mmol_L": float(value),
        }
        for key, value in zip(ordered_keys, values, strict=True)
    ]


def predict_heldout_and_issue_scoring_receipt(
    root: Path,
    regressor: Any,
    expected_regressor_class: type,
    X_heldout_transformed: np.ndarray,
    patient_id: int,
    held_out_block: int,
    ordered_keys: Sequence[IdentityKey],
    held_ids: np.ndarray,
    held_sources: np.ndarray,
    held_patients: np.ndarray,
    held_days: np.ndarray,
    heldout_feature_binding: Any,
    preprocessing_bound_state_hash: str,
) -> tuple[np.ndarray, _HeldoutPredictionReceipt]:
    regressor_module = sys.modules.get(expected_regressor_class.__module__)
    if (
        type(regressor) is not expected_regressor_class
        or expected_regressor_class.__name__ != "PhaseCCompatibleRamanRegressor"
        or expected_regressor_class.__module__ != "phase_c_model_adapter"
        or regressor_module is None
        or Path(str(getattr(regressor_module, "__file__", ""))).resolve()
        != (root / "08_code/phase_c_model_adapter.py").resolve()
        or sha256(require_regular_file(root, "08_code/phase_c_model_adapter.py"))
        != EXPECTED_HASHES["08_code/phase_c_model_adapter.py"]
    ):
        raise PhaseCExecutionError(
            "Held-out prediction requires the hash-gated production regressor class."
        )
    predictions = regressor.predict_held_out(
        X_heldout_transformed,
        held_ids,
        held_sources,
        held_patients,
        held_days,
        heldout_feature_binding,
    )
    values = np.asarray(predictions, dtype=np.float64).reshape(-1)
    keys = tuple(ordered_keys)
    model_bound_state_hash = str(regressor.phase_c_bound_model_state_hash)
    if (
        patient_id not in ELIGIBLE_PATIENT_IDS
        or held_out_block not in range(1, 11)
        or not keys
        or len(keys) != len(set(keys))
        or len(values) != len(keys)
        or not np.isfinite(values).all()
        or {key[2] for key in keys} != {patient_id}
        or not re.fullmatch(r"[0-9a-f]{64}", str(preprocessing_bound_state_hash))
        or not re.fullmatch(r"[0-9a-f]{64}", str(model_bound_state_hash))
    ):
        raise PhaseCExecutionError(
            "Cannot mint an exact finite held-out prediction receipt.",
            "PREDICTION_FIRST_BOUNDARY_VIOLATION",
        )
    receipt = _HeldoutPredictionReceipt(
        construction_token=_HELDOUT_PREDICTION_RECEIPT_TOKEN,
        patient_id=patient_id,
        held_out_block=held_out_block,
        ordered_keys=keys,
        identity_hash=canonical_identity_hash(keys),
        prediction_hash=hash_array(values),
        preprocessing_bound_state_hash=str(preprocessing_bound_state_hash),
        model_bound_state_hash=str(model_bound_state_hash),
    )
    _ISSUED_HELDOUT_PREDICTION_RECEIPTS[id(receipt)] = receipt
    return np.asarray(predictions, dtype=np.float64).reshape(-1), receipt


def exact_heldout_calibration_keys(
    root: Path, patient_id: int, held_out_block: int
) -> frozenset[IdentityKey]:
    path = require_regular_file(root, "02_audit/phase_c_inner_day_block_manifest.csv")
    before = sha256(path)
    if before != EXPECTED_HASHES["02_audit/phase_c_inner_day_block_manifest.csv"]:
        raise PhaseCExecutionError("Frozen Phase C inner-manifest hash mismatch.")
    if read_header(path) != INNER_SCHEMA:
        raise PhaseCExecutionError("Frozen Phase C inner-manifest schema mismatch.")
    frame = pd.read_csv(
        path,
        usecols=list(INNER_SCHEMA),
        dtype={"spectrum_id": str},
    ).loc[:, list(INNER_SCHEMA)]
    for column in ("patient_id", "source_row", "analysis_day", "inner_block"):
        frame[column] = integral_series(frame[column], column)
    heldout = frame.loc[
        frame["patient_id"].eq(patient_id)
        & frame["inner_block"].eq(held_out_block)
    ]
    keys = identity_keys(heldout)
    if (
        not keys
        or not heldout["phase_c_role"].eq("calibration").all()
        or len(keys) != len(heldout)
        or sha256(path) != before
    ):
        raise PhaseCExecutionError("Governed held-out calibration membership is invalid.")
    return keys


def load_heldout_calibration_references_after_prediction(
    root: Path,
    receipt: _HeldoutPredictionReceipt,
    predictions: np.ndarray,
) -> dict[str, Any]:
    values = np.asarray(predictions, dtype=np.float64).reshape(-1)
    if (
        not isinstance(receipt, _HeldoutPredictionReceipt)
        or receipt.construction_token is not _HELDOUT_PREDICTION_RECEIPT_TOKEN
        or _ISSUED_HELDOUT_PREDICTION_RECEIPTS.pop(id(receipt), None) is not receipt
    ):
        raise PhaseCExecutionError(
            "Held-out reference access requires an issued prediction receipt.",
            "PREDICTION_FIRST_BOUNDARY_VIOLATION",
        )
    heldout_keys = exact_heldout_calibration_keys(
        root, receipt.patient_id, receipt.held_out_block
    )
    ordered_keys = receipt.ordered_keys
    if (
        len(values) != len(ordered_keys)
        or not np.isfinite(values).all()
        or frozenset(ordered_keys) != heldout_keys
        or len(ordered_keys) != len(heldout_keys)
        or receipt.identity_hash != canonical_identity_hash(heldout_keys)
        or receipt.prediction_hash != hash_array(values)
    ):
        raise PhaseCExecutionError(
            "Held-out references cannot be loaded before an exact finite prediction exists.",
            "PREDICTION_FIRST_BOUNDARY_VIOLATION",
        )
    metadata_path = require_regular_file(root, "01_raw_extracted/metadata.csv")
    before = sha256(metadata_path)
    if before != EXPECTED_HASHES["01_raw_extracted/metadata.csv"]:
        raise PhaseCExecutionError("Frozen metadata hash mismatch before calibration scoring.")
    if read_header(metadata_path) != METADATA_HEADER:
        raise PhaseCExecutionError("Metadata schema mismatch.")
    sources = {key[1] for key in heldout_keys}
    frame = pd.read_csv(
        metadata_path,
        usecols=list(CALIBRATION_TARGET_COLUMNS),
        dtype={"spectrum_id": str},
        skiprows=lambda physical_row: physical_row != 0 and physical_row - 1 not in sources,
        float_precision="round_trip",
    ).loc[:, list(CALIBRATION_TARGET_COLUMNS)]
    for column in ("source_row", "patient_id", "analysis_day"):
        frame[column] = integral_series(frame[column], column)
    reference = pd.to_numeric(frame["glucose_mmol_L"], errors="raise").to_numpy(
        dtype=np.float64
    )
    frame_keys = [
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id), int(row.analysis_day))
        for row in frame.itertuples(index=False)
    ]
    if (
        not np.isfinite(reference).all()
        or len(frame_keys) != len(set(frame_keys))
        or frozenset(frame_keys) != heldout_keys
        or sha256(metadata_path) != before
    ):
        raise PhaseCExecutionError("Held-out calibration reference membership is invalid.")
    reference_map = {
        key: float(value) for key, value in zip(frame_keys, reference, strict=True)
    }
    ordered_reference = np.asarray(
        [reference_map[key] for key in ordered_keys], dtype=np.float64
    )
    residual = values - ordered_reference
    ACTIVITY_COUNTERS["calibration_targets_loaded"] = int(
        ACTIVITY_COUNTERS["calibration_targets_loaded"]
    ) + len(ordered_reference)
    result = {
        "spectrum_count": len(values),
        "sum_squared_error": float(np.sum(residual * residual, dtype=np.float64)),
        "sum_absolute_error": float(np.sum(np.abs(residual), dtype=np.float64)),
        "reference_hash": hash_array(ordered_reference),
    }
    del ordered_reference, reference, reference_map, residual
    return result


def bundle_digest(document: dict[str, Any]) -> str:
    payload = dict(document)
    payload.pop("record_sha256", None)
    return hashlib.sha256(canonical_json(payload)).hexdigest()


def bundle_path(patient_runtime: Path, config_id: str, block: int) -> Path:
    return patient_runtime / "inner" / config_id / f"block_{block:02d}.json"


def governed_candidate_failure(exc: Exception, preprocessing: Any, model: Any) -> tuple[str, str] | None:
    allowed_types = (
        preprocessing.frozen_preprocessing.PreprocessingNumericalError,
        model.frozen_models.ModelNumericalError,
        model.frozen_models.ModelConvergenceError,
    )
    if isinstance(exc, allowed_types):
        return getattr(exc, "code", type(exc).__name__), str(exc)
    return None


def execute_inner_fold(
    root: Path,
    patient_runtime: Path,
    patient_id: int,
    held_out_block: int,
    configuration: dict[str, Any],
    inner: pd.DataFrame,
    axis: np.ndarray,
    preprocessing: Any,
    model: Any,
) -> dict[str, Any]:
    config_id = str(configuration["model_config_id"])
    destination = bundle_path(patient_runtime, config_id, held_out_block)
    if destination.exists() or destination.is_symlink():
        existing = json.loads(destination.read_text(encoding="utf-8"))
        if existing.get("record_sha256") != bundle_digest(existing):
            raise PhaseCExecutionError(f"Existing inner bundle digest is invalid: {destination}")
        return existing
    patient_frame = inner.loc[inner["patient_id"].eq(patient_id)]
    training_keys = identity_keys(
        patient_frame.loc[~patient_frame["inner_block"].eq(held_out_block)]
    )
    heldout_keys = identity_keys(
        patient_frame.loc[patient_frame["inner_block"].eq(held_out_block)]
    )
    X_train, train_ids, train_sources, train_patients, train_days = load_raw_features(
        root, training_keys
    )
    X_heldout, held_ids, held_sources, held_patients, held_days = load_raw_features(
        root, heldout_keys
    )
    ordered_heldout = sorted(heldout_keys, key=lambda key: (key[0], key[1], key[2], key[3]))
    try:
        preprocessor = preprocessing.PhaseCCompatibleRamanPreprocessor(
            PIPELINE_ID,
            axis,
            preprocessing.PHASE_C_INNER_TRAIN,
            patient_id,
            held_out_block,
            root,
        )
        preprocessor.fit(
            X_train, train_ids, train_sources, train_patients, train_days
        )
        X_train_transformed, training_feature_binding = (
            preprocessor.transform_training_and_bind(
                X_train, train_ids, train_sources, train_patients, train_days
            )
        )
        regressor = model.PhaseCCompatibleRamanRegressor(
            configuration,
            preprocessing.PHASE_C_INNER_TRAIN,
            patient_id,
            held_out_block,
            root,
        )
        target_binding = regressor.load_calibration_target_binding()
        ACTIVITY_COUNTERS["calibration_targets_loaded"] = int(
            ACTIVITY_COUNTERS["calibration_targets_loaded"]
        ) + len(training_keys)
        ACTIVITY_COUNTERS["phase_c_inner_fits"] = int(
            ACTIVITY_COUNTERS["phase_c_inner_fits"]
        ) + 1
        regressor.fit(
            X_train_transformed,
            train_ids,
            train_sources,
            train_patients,
            train_days,
            training_feature_binding,
            target_binding,
        )
        X_heldout_transformed, heldout_feature_binding = (
            preprocessor.transform_held_out_and_bind(
                X_heldout,
                held_ids,
                held_sources,
                held_patients,
                held_days,
            )
        )
        predictions, prediction_receipt = predict_heldout_and_issue_scoring_receipt(
            root,
            regressor,
            model.PhaseCCompatibleRamanRegressor,
            X_heldout_transformed,
            patient_id,
            held_out_block,
            ordered_heldout,
            held_ids,
            held_sources,
            held_patients,
            held_days,
            heldout_feature_binding,
            preprocessor.phase_c_bound_shared_state_hash,
        )
        ACTIVITY_COUNTERS["phase_c_oof_predictions"] = int(
            ACTIVITY_COUNTERS["phase_c_oof_predictions"]
        ) + len(predictions)
        scoring = load_heldout_calibration_references_after_prediction(
            root, prediction_receipt, predictions
        )
        document: dict[str, Any] = {
            "schema_version": "1.0",
            "patient_id": patient_id,
            "model_config_id": config_id,
            "n_components": int(json.loads(str(configuration["parameter_json"]))["n_components"]),
            "held_out_block": held_out_block,
            "status": "SUCCESS",
            "training_spectrum_count": len(training_keys),
            "held_out_spectrum_count": len(heldout_keys),
            "training_identity_hash": canonical_identity_hash(training_keys),
            "held_out_identity_hash": canonical_identity_hash(heldout_keys),
            "preprocessing_bound_state_hash": preprocessor.phase_c_bound_shared_state_hash,
            "model_bound_state_hash": regressor.phase_c_bound_model_state_hash,
            "prediction_hash": hash_array(np.asarray(predictions, dtype=np.float64)),
            "prediction_rows": prediction_rows(ordered_heldout, predictions),
            "sum_squared_error": scoring["sum_squared_error"],
            "sum_absolute_error": scoring["sum_absolute_error"],
            "reference_hash": scoring["reference_hash"],
            "failure_code": "",
            "failure_message": "",
        }
    except Exception as exc:
        failure = governed_candidate_failure(exc, preprocessing, model)
        if failure is None:
            raise
        code, message = failure
        document = {
            "schema_version": "1.0",
            "patient_id": patient_id,
            "model_config_id": config_id,
            "n_components": int(json.loads(str(configuration["parameter_json"]))["n_components"]),
            "held_out_block": held_out_block,
            "status": "FAILED_GOVERNED_NUMERICAL",
            "training_spectrum_count": len(training_keys),
            "held_out_spectrum_count": len(heldout_keys),
            "training_identity_hash": canonical_identity_hash(training_keys),
            "held_out_identity_hash": canonical_identity_hash(heldout_keys),
            "preprocessing_bound_state_hash": "",
            "model_bound_state_hash": "",
            "prediction_hash": "",
            "prediction_rows": [],
            "sum_squared_error": None,
            "sum_absolute_error": None,
            "reference_hash": "",
            "failure_code": code,
            "failure_message": message,
        }
    document["record_sha256"] = bundle_digest(document)
    atomic_json_create(destination, document)
    return document


def execute_patient_inner_cv(
    root: Path,
    patient_runtime: Path,
    patient_id: int,
    inner: pd.DataFrame,
    configurations: pd.DataFrame,
    axis: np.ndarray,
    preprocessing: Any,
    model: Any,
) -> list[dict[str, Any]]:
    outcomes: list[dict[str, Any]] = []
    for configuration in configurations.to_dict("records"):
        config_id = str(configuration["model_config_id"])
        for held_out_block in range(1, 11):
            existing_path = bundle_path(
                patient_runtime, config_id, held_out_block
            )
            if existing_path.exists() or existing_path.is_symlink():
                if existing_path.is_symlink() or not existing_path.is_file():
                    raise PhaseCExecutionError(
                        f"Existing inner bundle is unsafe: {existing_path}"
                    )
                validate_bundle(
                    json.loads(existing_path.read_text(encoding="utf-8")),
                    patient_id,
                    config_id,
                    held_out_block,
                    inner,
                    configurations,
                )
    for configuration in configurations.to_dict("records"):
        for held_out_block in range(1, 11):
            outcomes.append(
                execute_inner_fold(
                    root,
                    patient_runtime,
                    patient_id,
                    held_out_block,
                    configuration,
                    inner,
                    axis,
                    preprocessing,
                    model,
                )
            )
    if len(outcomes) != 80:
        raise PhaseCExecutionError("Patient inner execution did not produce 80 outcomes.")
    return outcomes


def validate_bundle(
    document: dict[str, Any],
    patient_id: int,
    config_id: str,
    block: int,
    inner: pd.DataFrame,
    configurations: pd.DataFrame,
) -> None:
    configuration_rows = configurations.loc[
        configurations["model_config_id"].astype(str).eq(config_id)
    ]
    if len(configuration_rows) != 1:
        raise PhaseCExecutionError("Inner bundle configuration is not uniquely frozen.")
    expected_components = int(
        json.loads(str(configuration_rows.iloc[0]["parameter_json"]))["n_components"]
    )
    patient_frame = inner.loc[inner["patient_id"].eq(patient_id)]
    expected_training = identity_keys(
        patient_frame.loc[~patient_frame["inner_block"].eq(block)]
    )
    expected_heldout = identity_keys(
        patient_frame.loc[patient_frame["inner_block"].eq(block)]
    )
    if (
        set(document) != INNER_BUNDLE_FIELDS
        or document.get("record_sha256") != bundle_digest(document)
        or document.get("schema_version") != "1.0"
        or document.get("patient_id") != patient_id
        or document.get("model_config_id") != config_id
        or document.get("n_components") != expected_components
        or document.get("held_out_block") != block
        or document.get("status") not in {"SUCCESS", "FAILED_GOVERNED_NUMERICAL"}
        or document.get("training_spectrum_count") != len(expected_training)
        or document.get("held_out_spectrum_count") != len(expected_heldout)
        or document.get("training_identity_hash")
        != canonical_identity_hash(expected_training)
        or document.get("held_out_identity_hash")
        != canonical_identity_hash(expected_heldout)
    ):
        raise PhaseCExecutionError("Inner bundle identity/digest is invalid.")
    if document["status"] == "SUCCESS":
        rows = document.get("prediction_rows", [])
        if not isinstance(rows, list) or any(
            not isinstance(row, dict)
            or set(row)
            != {
                "spectrum_id",
                "source_row",
                "patient_id",
                "analysis_day",
                "prediction_mmol_L",
            }
            or not isinstance(row.get("spectrum_id"), str)
            or any(
                isinstance(row.get(column), bool)
                or not isinstance(row.get(column), int)
                for column in ("source_row", "patient_id", "analysis_day")
            )
            for row in rows
        ):
            raise PhaseCExecutionError("Successful inner bundle prediction schema is invalid.")
        row_keys = [
            (
                str(row["spectrum_id"]),
                int(row["source_row"]),
                int(row["patient_id"]),
                int(row["analysis_day"]),
            )
            for row in rows
        ]
        values = np.asarray(
            [row["prediction_mmol_L"] for row in rows], dtype=np.float64
        )
        if (
            len(rows) != document.get("held_out_spectrum_count")
            or len(row_keys) != len(set(row_keys))
            or frozenset(row_keys) != expected_heldout
            or not np.isfinite(values).all()
            or document.get("prediction_hash") != hash_array(values)
            or not re.fullmatch(
                r"[0-9a-f]{64}", str(document.get("preprocessing_bound_state_hash", ""))
            )
            or not re.fullmatch(
                r"[0-9a-f]{64}", str(document.get("model_bound_state_hash", ""))
            )
            or not re.fullmatch(
                r"[0-9a-f]{64}", str(document.get("reference_hash", ""))
            )
            or document.get("sum_squared_error") is None
            or document.get("sum_absolute_error") is None
            or not math.isfinite(float(document["sum_squared_error"]))
            or not math.isfinite(float(document["sum_absolute_error"]))
            or float(document["sum_squared_error"]) < 0.0
            or float(document["sum_absolute_error"]) < 0.0
            or document.get("failure_code") != ""
            or document.get("failure_message") != ""
        ):
            raise PhaseCExecutionError("Successful inner bundle is incomplete or non-finite.")
    elif (
        document.get("prediction_rows") != []
        or document.get("sum_squared_error") is not None
        or document.get("sum_absolute_error") is not None
        or document.get("prediction_hash") != ""
        or document.get("reference_hash") != ""
        or document.get("preprocessing_bound_state_hash") != ""
        or document.get("model_bound_state_hash") != ""
        or not str(document.get("failure_code", "")).strip()
        or not isinstance(document.get("failure_message"), str)
    ):
        raise PhaseCExecutionError("Failed inner bundle violates failure invariants.")


def load_all_inner_bundles(
    patient_runtime: Path,
    patient_id: int,
    inner: pd.DataFrame,
    configurations: pd.DataFrame,
) -> list[dict[str, Any]]:
    bundles: list[dict[str, Any]] = []
    for config_id in PLS_CONFIG_IDS:
        for block in range(1, 11):
            path = bundle_path(patient_runtime, config_id, block)
            if path.is_symlink() or not path.is_file():
                raise PhaseCExecutionError(f"Missing required inner bundle: {path}")
            document = json.loads(path.read_text(encoding="utf-8"))
            validate_bundle(
                document, patient_id, config_id, block, inner, configurations
            )
            bundles.append(document)
    return bundles


def selection_ranking_hash_from_evidence(
    candidate_summaries: list[dict[str, Any]],
    valid_candidate_ranking: list[dict[str, Any]],
) -> str:
    return hashlib.sha256(
        canonical_json(
            {
                "candidate_summaries": candidate_summaries,
                "valid_candidate_ranking": valid_candidate_ranking,
                "primary_metric": "pooled_oof_rmse",
                "tie_rule": "abs(r_i-r_min) < 1e-12",
                "tie_break": "smallest_n_components",
            }
        )
    ).hexdigest()


def aggregate_and_select_candidate(
    patient_id: int,
    inner: pd.DataFrame,
    configurations: pd.DataFrame,
    bundles: list[dict[str, Any]],
    record_activity: bool = True,
) -> dict[str, Any]:
    expected_calibration = patient_keys(inner, patient_id)
    summaries: list[dict[str, Any]] = []
    for configuration in configurations.to_dict("records"):
        config_id = str(configuration["model_config_id"])
        n_components = int(json.loads(str(configuration["parameter_json"]))["n_components"])
        candidate = [row for row in bundles if row["model_config_id"] == config_id]
        successful = len(candidate) == 10 and all(row["status"] == "SUCCESS" for row in candidate)
        prediction_keys: list[IdentityKey] = []
        prediction_values: list[float] = []
        if successful:
            for outcome in candidate:
                for row in outcome["prediction_rows"]:
                    prediction_keys.append(
                        (
                            str(row["spectrum_id"]),
                            int(row["source_row"]),
                            int(row["patient_id"]),
                            int(row["analysis_day"]),
                        )
                    )
                    prediction_values.append(float(row["prediction_mmol_L"]))
            successful = (
                len(prediction_keys) == len(set(prediction_keys))
                and frozenset(prediction_keys) == expected_calibration
                and len(prediction_values) == len(expected_calibration)
                and np.isfinite(np.asarray(prediction_values, dtype=np.float64)).all()
            )
            successful = bool(successful)
        if successful:
            sum_squared_error = float(
                sum(float(row["sum_squared_error"]) for row in candidate)
            )
            sum_absolute_error = float(
                sum(float(row["sum_absolute_error"]) for row in candidate)
            )
            spectrum_count = len(expected_calibration)
            pooled_oof_rmse = math.sqrt(sum_squared_error / spectrum_count)
            pooled_oof_mae = sum_absolute_error / spectrum_count
            if not math.isfinite(pooled_oof_rmse) or not math.isfinite(pooled_oof_mae):
                successful = False
        else:
            sum_squared_error = None
            sum_absolute_error = None
            pooled_oof_rmse = None
            pooled_oof_mae = None
        summaries.append(
            {
                "model_config_id": config_id,
                "n_components": n_components,
                "valid": bool(successful),
                "completed_folds": len(candidate),
                "successful_folds": sum(row["status"] == "SUCCESS" for row in candidate),
                "oof_spectrum_count": len(prediction_keys),
                "sum_squared_error": sum_squared_error,
                "sum_absolute_error": sum_absolute_error,
                "pooled_oof_rmse": pooled_oof_rmse,
                "pooled_oof_mae": pooled_oof_mae,
                "failure_codes": sorted(
                    {
                        str(row["failure_code"])
                        for row in candidate
                        if row["status"] != "SUCCESS"
                    }
                ),
            }
        )
    valid = [row for row in summaries if row["valid"]]
    if not valid:
        raise PhaseCExecutionError(
            f"No valid LV candidate exists for patient {patient_id}.",
            "NO_VALID_PHASE_C_CANDIDATE",
        )
    ranking: list[dict[str, Any]] = []
    remaining = list(valid)
    rank = 1
    while remaining:
        r_min = min(float(row["pooled_oof_rmse"]) for row in remaining)
        tied = [
            row
            for row in remaining
            if abs(float(row["pooled_oof_rmse"]) - r_min) < SELECTION_TOLERANCE
        ]
        winner = min(tied, key=lambda row: int(row["n_components"]))
        ranking.append({"rank": rank, **winner})
        remaining.remove(winner)
        rank += 1
    selected = ranking[0]
    if record_activity:
        ACTIVITY_COUNTERS["phase_c_lv_selections"] = int(
            ACTIVITY_COUNTERS["phase_c_lv_selections"]
        ) + 1
    return {
        "patient_id": patient_id,
        "calibration_spectrum_count": len(expected_calibration),
        "calibration_identity_hash": canonical_identity_hash(expected_calibration),
        "selection_tolerance": SELECTION_TOLERANCE,
        "candidate_summaries": summaries,
        "valid_candidate_ranking": ranking,
        "selection_ranking_hash": selection_ranking_hash_from_evidence(
            summaries, ranking
        ),
        "selected_model_config_id": selected["model_config_id"],
        "selected_n_components": selected["n_components"],
        "selected_oof_rmse": selected["pooled_oof_rmse"],
        "selected_oof_mae": selected["pooled_oof_mae"],
    }


CANDIDATE_DISCRETE_FIELDS = (
    "model_config_id",
    "n_components",
    "valid",
    "completed_folds",
    "successful_folds",
    "oof_spectrum_count",
    "failure_codes",
)
CANDIDATE_FLOAT_FIELDS = (
    "sum_squared_error",
    "sum_absolute_error",
    "pooled_oof_rmse",
    "pooled_oof_mae",
)


def archival_float_matches(observed: Any, expected: Any) -> bool:
    if observed is None or expected is None:
        return observed is expected
    if type(observed) is not float or type(expected) is not float:
        return False
    observed_float = observed
    expected_float = expected
    return (
        math.isfinite(observed_float)
        and math.isfinite(expected_float)
        and math.isclose(
            observed_float,
            expected_float,
            rel_tol=ARCHIVAL_FLOAT_RELATIVE_TOLERANCE,
            abs_tol=ARCHIVAL_FLOAT_ABSOLUTE_TOLERANCE,
        )
    )


def exact_discrete_matches(observed: Any, expected: Any) -> bool:
    if type(observed) is not type(expected):
        return False
    if isinstance(expected, list):
        return len(observed) == len(expected) and all(
            exact_discrete_matches(observed_item, expected_item)
            for observed_item, expected_item in zip(observed, expected, strict=True)
        )
    if isinstance(expected, dict):
        return set(observed) == set(expected) and all(
            exact_discrete_matches(observed[key], expected[key]) for key in expected
        )
    return observed == expected


def validate_candidate_evidence_row(
    observed: dict[str, Any], expected: dict[str, Any], ranked: bool
) -> None:
    expected_fields = set(CANDIDATE_DISCRETE_FIELDS) | set(CANDIDATE_FLOAT_FIELDS)
    if ranked:
        expected_fields.add("rank")
    if not isinstance(observed, dict) or set(observed) != expected_fields:
        raise PhaseCExecutionError("Locked candidate evidence schema is invalid.")
    if type(observed.get("valid")) is not bool:
        raise PhaseCExecutionError("Locked candidate valid field is not a native JSON Boolean.")
    for field in CANDIDATE_DISCRETE_FIELDS:
        if not exact_discrete_matches(observed.get(field), expected.get(field)):
            raise PhaseCExecutionError(
                f"Locked candidate discrete field differs: {field}."
            )
    if ranked and not exact_discrete_matches(
        observed.get("rank"), expected.get("rank")
    ):
        raise PhaseCExecutionError("Locked candidate ranking order differs.")
    for field in CANDIDATE_FLOAT_FIELDS:
        if not archival_float_matches(observed.get(field), expected.get(field)):
            raise PhaseCExecutionError(
                f"Locked candidate archival float differs: {field}."
            )


def validate_stored_selection_ranking_hash(document: dict[str, Any]) -> None:
    candidate_summaries = document.get("candidate_summaries")
    valid_candidate_ranking = document.get("valid_candidate_ranking")
    observed_hash = document.get("selection_ranking_hash")
    if (
        not isinstance(candidate_summaries, list)
        or not isinstance(valid_candidate_ranking, list)
        or not isinstance(observed_hash, str)
        or re.fullmatch(r"[0-9a-f]{64}", observed_hash) is None
        or observed_hash
        != selection_ranking_hash_from_evidence(
            candidate_summaries, valid_candidate_ranking
        )
    ):
        raise PhaseCExecutionError(
            "Stored selection-ranking hash is not bound to its stored evidence payload."
        )


def validate_candidate_summary_fieldwise(
    observed: dict[str, Any], expected: dict[str, Any]
) -> None:
    expected_fields = {
        "schema_version",
        "patient_id",
        "calibration_spectrum_count",
        "calibration_identity_hash",
        "selection_tolerance",
        "candidate_summaries",
        "valid_candidate_ranking",
        "selection_ranking_hash",
        "selected_model_config_id",
        "selected_n_components",
        "selected_oof_rmse",
        "selected_oof_mae",
    }
    if not isinstance(observed, dict) or set(observed) != expected_fields:
        raise PhaseCExecutionError("Locked candidate summary schema is invalid.")
    for field in (
        "schema_version",
        "patient_id",
        "calibration_spectrum_count",
        "calibration_identity_hash",
        "selection_tolerance",
        "selected_model_config_id",
        "selected_n_components",
    ):
        if not exact_discrete_matches(observed.get(field), expected.get(field)):
            raise PhaseCExecutionError(
                f"Locked candidate summary discrete field differs: {field}."
            )
    validate_stored_selection_ranking_hash(observed)
    validate_stored_selection_ranking_hash(expected)
    for field in ("selected_oof_rmse", "selected_oof_mae"):
        if not archival_float_matches(observed.get(field), expected.get(field)):
            raise PhaseCExecutionError(
                f"Locked selected archival float differs: {field}."
            )
    observed_summaries = observed.get("candidate_summaries")
    expected_summaries = expected.get("candidate_summaries")
    observed_ranking = observed.get("valid_candidate_ranking")
    expected_ranking = expected.get("valid_candidate_ranking")
    if (
        not isinstance(observed_summaries, list)
        or not isinstance(expected_summaries, list)
        or len(observed_summaries) != len(expected_summaries)
        or not isinstance(observed_ranking, list)
        or not isinstance(expected_ranking, list)
        or len(observed_ranking) != len(expected_ranking)
    ):
        raise PhaseCExecutionError("Locked candidate evidence counts differ.")
    for observed_row, expected_row in zip(
        observed_summaries, expected_summaries, strict=True
    ):
        validate_candidate_evidence_row(observed_row, expected_row, ranked=False)
    for observed_row, expected_row in zip(
        observed_ranking, expected_ranking, strict=True
    ):
        validate_candidate_evidence_row(observed_row, expected_row, ranked=True)
    if [row["model_config_id"] for row in observed_ranking] != [
        row["model_config_id"] for row in expected_ranking
    ]:
        raise PhaseCExecutionError("Locked candidate ranking differs from recomputation.")
    if (
        observed["selected_model_config_id"]
        != expected_ranking[0]["model_config_id"]
        or observed["selected_n_components"]
        != expected_ranking[0]["n_components"]
    ):
        raise PhaseCExecutionError("Locked selected candidate differs from rank one.")
    if (
        not archival_float_matches(
            observed["selected_oof_rmse"], observed_ranking[0]["pooled_oof_rmse"]
        )
        or not archival_float_matches(
            observed["selected_oof_mae"], observed_ranking[0]["pooled_oof_mae"]
        )
    ):
        raise PhaseCExecutionError(
            "Locked selected archival metrics differ from the stored rank-one evidence."
        )


def validate_selection_lock_fieldwise(
    observed: dict[str, Any], expected: dict[str, Any]
) -> None:
    if not isinstance(observed, dict) or set(observed) != set(expected):
        raise PhaseCExecutionError("Locked selection-lock schema is invalid.")
    float_fields = {"selected_oof_rmse", "selected_oof_mae"}
    candidate_field = "candidate_validity_summary"
    for field, expected_value in expected.items():
        if field in float_fields or field == candidate_field:
            continue
        if not exact_discrete_matches(observed.get(field), expected_value):
            raise PhaseCExecutionError(
                f"Locked selection discrete field differs: {field}."
            )
    for field in float_fields:
        if not archival_float_matches(observed.get(field), expected.get(field)):
            raise PhaseCExecutionError(
                f"Locked selection archival float differs: {field}."
            )
    observed_candidates = observed.get(candidate_field)
    expected_candidates = expected.get(candidate_field)
    if (
        not isinstance(observed_candidates, list)
        or not isinstance(expected_candidates, list)
        or len(observed_candidates) != len(expected_candidates)
    ):
        raise PhaseCExecutionError("Locked selection candidate evidence count differs.")
    for observed_row, expected_row in zip(
        observed_candidates, expected_candidates, strict=True
    ):
        validate_candidate_evidence_row(observed_row, expected_row, ranked=False)


def build_patient_selection_lock(
    patient_runtime: Path,
    selection: dict[str, Any],
    script_hash: str,
) -> dict[str, Any]:
    summary_path = patient_runtime / "candidate_summary.json"
    return {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_PATIENT_SELECTION_LOCK",
        "required_label": LABEL,
        "patient_id": selection["patient_id"],
        "selected_model_config_id": selection["selected_model_config_id"],
        "selected_n_components": selection["selected_n_components"],
        "selected_oof_rmse": selection["selected_oof_rmse"],
        "selected_oof_mae": selection["selected_oof_mae"],
        "candidate_validity_summary": selection["candidate_summaries"],
        "calibration_spectrum_count": selection["calibration_spectrum_count"],
        "calibration_identity_hash": selection["calibration_identity_hash"],
        "selection_ranking_hash": selection["selection_ranking_hash"],
        "candidate_summary_sha256": sha256(summary_path),
        "protocol_sha256": EXPECTED_HASHES["02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"],
        "preprocessing_adapter_sha256": EXPECTED_HASHES["08_code/phase_c_preprocessing_adapter.py"],
        "model_adapter_sha256": EXPECTED_HASHES["08_code/phase_c_model_adapter.py"],
        "engine_sha256": script_hash,
        "final_validation_reference_loaded": False,
        "final_validation_metric_calculated": False,
    }


def publish_patient_selection_lock(
    patient_runtime: Path,
    selection: dict[str, Any],
    script_hash: str,
) -> dict[str, Any]:
    summary_path = patient_runtime / "candidate_summary.json"
    lock_path = patient_runtime / "patient_selection_lock.json"
    summary = {"schema_version": "1.0", **selection}
    if any(path.exists() or path.is_symlink() for path in (summary_path, lock_path)):
        raise PhaseCExecutionError(
            "Postselection evidence already exists without a completed prediction lock.",
            "AMBIGUOUS_POSTSELECTION_STATE",
        )
    atomic_json_create(summary_path, summary)
    lock = build_patient_selection_lock(patient_runtime, selection, script_hash)
    atomic_json_create(lock_path, lock)
    return lock


def publish_final_refit_intent(
    patient_runtime: Path, patient_id: int, selection_lock: dict[str, Any]
) -> dict[str, Any]:
    path = patient_runtime / "final_refit_intent.json"
    intent = {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_FINAL_REFIT_INTENT",
        "patient_id": patient_id,
        "selected_model_config_id": selection_lock["selected_model_config_id"],
        "selected_n_components": selection_lock["selected_n_components"],
        "selection_lock_sha256": sha256(patient_runtime / "patient_selection_lock.json"),
        "intent_boundary": "NO_AUTOMATIC_RETRY_AFTER_THIS_COMMIT",
    }
    if path.exists() or path.is_symlink():
        raise PhaseCExecutionError(
            "A final-refit intent already exists without a completed prediction lock.",
            "AMBIGUOUS_POSTSELECTION_STATE",
        )
    atomic_json_create(path, intent)
    return intent


def patient_run_manifest(
    patient_id: int, context: StructuralContext, preflight_hash: str
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_PATIENT_RUN_MANIFEST",
        "required_label": LABEL,
        "patient_id": patient_id,
        "engine_sha256": context.script_sha256,
        "preflight_sha256": preflight_hash,
        "governed_hashes": context.hashes,
        "recovery_authority_hashes": context.recovery_hashes,
        "recovered_patient_01_runtime_snapshot_sha256": context.recovered_patient_01[
            "runtime_snapshot_sha256"
        ],
        "pipeline_id": PIPELINE_ID,
        "model_config_ids": list(PLS_CONFIG_IDS),
        "inner_blocks": list(range(1, 11)),
        "expected_inner_model_fits": 80,
        "expected_selected_final_refits": 1,
        "final_validation_reference_access_authorized": False,
        "final_performance_calculation_authorized": False,
    }


def initialize_patient_runtime(
    patient_runtime: Path,
    patient_id: int,
    context: StructuralContext,
    preflight_hash: str,
) -> None:
    if patient_runtime.exists() or patient_runtime.is_symlink():
        raise PhaseCExecutionError(f"Patient runtime already exists: {patient_runtime}")
    patient_runtime.mkdir(parents=True)
    for config_id in PLS_CONFIG_IDS:
        (patient_runtime / "inner" / config_id).mkdir(parents=True)
    atomic_json_create(
        patient_runtime / "patient_run_manifest.json",
        patient_run_manifest(patient_id, context, preflight_hash),
    )


def verify_patient_manifest(
    patient_runtime: Path,
    patient_id: int,
    context: StructuralContext,
    preflight_hash: str,
) -> None:
    path = patient_runtime / "patient_run_manifest.json"
    if path.is_symlink() or not path.is_file():
        raise PhaseCExecutionError("Patient run manifest is missing on resume.")
    observed = json.loads(path.read_text(encoding="utf-8"))
    expected = patient_run_manifest(patient_id, context, preflight_hash)
    if observed != expected:
        raise PhaseCExecutionError("Patient run manifest differs from current governance.")


def validate_preintent_patient_inventory(patient_runtime: Path) -> None:
    allowed_files = {
        "patient_run_manifest.json",
    }
    allowed_files.update(
        f"inner/{config_id}/block_{block:02d}.json"
        for config_id in PLS_CONFIG_IDS
        for block in range(1, 11)
    )
    allowed_directories = {"inner"}
    allowed_directories.update(f"inner/{config_id}" for config_id in PLS_CONFIG_IDS)
    actual_files: set[str] = set()
    actual_directories: set[str] = set()
    for path in patient_runtime.rglob("*"):
        if path.is_symlink():
            raise PhaseCExecutionError(f"Pre-intent patient runtime contains symlink: {path}")
        relative = path.relative_to(patient_runtime).as_posix()
        if path.is_file():
            actual_files.add(relative)
        elif path.is_dir():
            actual_directories.add(relative)
        else:
            raise PhaseCExecutionError(f"Unsupported pre-intent patient entry: {path}")
    if (
        "patient_run_manifest.json" not in actual_files
        or not actual_files.issubset(allowed_files)
        or not actual_directories.issubset(allowed_directories)
    ):
        raise PhaseCExecutionError(
            "Pre-intent patient runtime has missing, extra, or unsafe artifacts."
        )


def reject_preintent_temp_debris(patient_runtime: Path) -> None:
    debris = sorted(
        path.relative_to(patient_runtime).as_posix()
        for path in patient_runtime.rglob("*.tmp")
    )
    if debris:
        raise PhaseCExecutionError(
            f"Uncommitted pre-intent evidence requires manual review and is never deleted: {debris}",
            "PREINTENT_EVIDENCE_REQUIRES_REVIEW",
        )


def prediction_lock_members(
    root: Path, patient_runtime: Path, include_runtime_lock: bool = False
) -> set[Path]:
    members: set[Path] = {
        patient_runtime / "patient_run_manifest.json",
        patient_runtime / "candidate_summary.json",
        patient_runtime / "patient_selection_lock.json",
        patient_runtime / "final_refit_intent.json",
        patient_runtime / "final_predictions_unreferenced.csv",
        patient_runtime / "final_refit_audit.json",
        patient_runtime / "checkpoint_state.json",
        SCRIPT_PATH,
        PREFLIGHT_PATH,
    }
    for config_id in PLS_CONFIG_IDS:
        for block in range(1, 11):
            members.add(bundle_path(patient_runtime, config_id, block))
    members.update(root / relative for relative in EXPECTED_HASHES)
    members.update(root / relative for relative in RECOVERY_AUTHORITIES)
    if include_runtime_lock:
        members.add(patient_runtime / "patient_prediction_lock.sha256")
    return members


def validate_complete_patient_inventory(patient_runtime: Path) -> None:
    expected_files = {
        "patient_run_manifest.json",
        "candidate_summary.json",
        "patient_selection_lock.json",
        "final_refit_intent.json",
        "final_predictions_unreferenced.csv",
        "final_refit_audit.json",
        "checkpoint_state.json",
        "patient_prediction_lock.sha256",
    }
    expected_files.update(
        f"inner/{config_id}/block_{block:02d}.json"
        for config_id in PLS_CONFIG_IDS
        for block in range(1, 11)
    )
    expected_directories = {"inner"}
    expected_directories.update(f"inner/{config_id}" for config_id in PLS_CONFIG_IDS)
    actual_files: set[str] = set()
    actual_directories: set[str] = set()
    if patient_runtime.is_symlink() or not patient_runtime.is_dir():
        raise PhaseCExecutionError("Completed patient runtime is missing or unsafe.")
    for path in patient_runtime.rglob("*"):
        if path.is_symlink():
            raise PhaseCExecutionError(f"Completed patient runtime contains symlink: {path}")
        relative = path.relative_to(patient_runtime).as_posix()
        if path.is_file():
            actual_files.add(relative)
        elif path.is_dir():
            actual_directories.add(relative)
        else:
            raise PhaseCExecutionError(f"Unsupported patient runtime entry: {path}")
    if actual_files != expected_files or actual_directories != expected_directories:
        raise PhaseCExecutionError(
            "Completed patient runtime inventory has missing or extra artifacts."
        )


def serialize_project_sidecar(root: Path, paths: Iterable[Path]) -> bytes:
    entries = sorted(
        (project_relative(root, path), sha256(path)) for path in set(paths)
    )
    return "".join(f"{digest}  {relative}\n" for relative, digest in entries).encode(
        "ascii"
    )


def read_project_sidecar(root: Path, path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PhaseCExecutionError("Patient prediction lock is not ASCII.") from exc
    if not text.endswith("\n") or "\r" in text:
        raise PhaseCExecutionError("Patient prediction lock line endings are invalid.")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise PhaseCExecutionError("Patient prediction lock contains malformed entry.")
        digest, relative = match.groups()
        if relative in entries or ".." in Path(relative).parts or (previous is not None and relative <= previous):
            raise PhaseCExecutionError("Patient prediction lock is unsafe or unordered.")
        member = require_regular_file(root, relative)
        if sha256(member) != digest:
            raise PhaseCExecutionError(f"Patient prediction lock member mismatch: {relative}")
        entries[relative] = digest
        previous = relative
    return entries


def validate_final_prediction_frame(
    frame: pd.DataFrame,
    patient_id: int,
    expected_keys: frozenset[IdentityKey],
    selection_lock_sha256: str,
    selected_model_config_id: str,
    selected_n_components: int,
    preprocessing_bound_state_hash: str,
    model_bound_state_hash: str,
) -> None:
    if tuple(frame.columns) != FINAL_PREDICTION_SCHEMA:
        raise PhaseCExecutionError("Reference-free final prediction schema mismatch.")
    for column in ("patient_id", "source_row", "analysis_day", "selected_n_components"):
        frame[column] = integral_series(frame[column], column)
    predictions = pd.to_numeric(frame["prediction_mmol_L"], errors="raise").to_numpy(
        dtype=np.float64
    )
    keys = identity_keys(frame)
    prohibited = any(
        token in column.lower()
        for column in frame.columns
        for token in ("reference", "residual", "error", "mae", "rmse", "bias", "performance")
    )
    if (
        len(frame) != len(expected_keys)
        or not frame["spectrum_id"].is_unique
        or not frame["source_row"].is_unique
        or keys != expected_keys
        or set(frame["patient_id"].tolist()) != {patient_id}
        or frame["source_row"].tolist() != sorted(frame["source_row"].tolist())
        or not np.isfinite(predictions).all()
        or frame["selected_model_config_id"].nunique() != 1
        or str(frame["selected_model_config_id"].iloc[0])
        != selected_model_config_id
        or frame["selected_n_components"].nunique() != 1
        or int(frame["selected_n_components"].iloc[0]) != selected_n_components
        or frame["selection_lock_sha256"].nunique() != 1
        or str(frame["selection_lock_sha256"].iloc[0]) != selection_lock_sha256
        or frame["preprocessing_bound_state_hash"].nunique() != 1
        or str(frame["preprocessing_bound_state_hash"].iloc[0])
        != preprocessing_bound_state_hash
        or frame["model_bound_state_hash"].nunique() != 1
        or str(frame["model_bound_state_hash"].iloc[0]) != model_bound_state_hash
        or not re.fullmatch(r"[0-9a-f]{64}", preprocessing_bound_state_hash)
        or not re.fullmatch(r"[0-9a-f]{64}", model_bound_state_hash)
        or prohibited
    ):
        raise PhaseCExecutionError("Reference-free final prediction content is invalid.")


def publish_reference_free_prediction_lock(
    root: Path,
    patient_runtime: Path,
    patient_id: int,
    selection_lock: dict[str, Any],
    inner: pd.DataFrame,
    configurations: pd.DataFrame,
    predictions: np.ndarray,
    ordered_validation_keys: Sequence[IdentityKey],
    preprocessor: Any,
    regressor: Any,
) -> None:
    assert_patient_execution_authority(root, str(selection_lock["engine_sha256"]))
    selection_lock_path = patient_runtime / "patient_selection_lock.json"
    selection_lock_hash = sha256(selection_lock_path)
    prediction_path = patient_runtime / "final_predictions_unreferenced.csv"
    refit_audit_path = patient_runtime / "final_refit_audit.json"
    checkpoint_path = patient_runtime / "checkpoint_state.json"
    lock_path = patient_runtime / "patient_prediction_lock.sha256"
    if any(path.exists() or path.is_symlink() for path in (prediction_path, refit_audit_path, checkpoint_path, lock_path)):
        raise PhaseCExecutionError("A postselection output already exists; refusing overwrite.")
    values = np.asarray(predictions, dtype=np.float64).reshape(-1)
    rows = []
    for key, value in zip(ordered_validation_keys, values, strict=True):
        rows.append(
            {
                "patient_id": patient_id,
                "spectrum_id": key[0],
                "source_row": key[1],
                "analysis_day": key[3],
                "prediction_mmol_L": float(value),
                "selected_model_config_id": selection_lock["selected_model_config_id"],
                "selected_n_components": selection_lock["selected_n_components"],
                "selection_lock_sha256": selection_lock_hash,
                "preprocessing_bound_state_hash": preprocessor.phase_c_bound_shared_state_hash,
                "model_bound_state_hash": regressor.phase_c_bound_model_state_hash,
            }
        )
    frame = pd.DataFrame(rows, columns=list(FINAL_PREDICTION_SCHEMA))
    expected_keys = frozenset(ordered_validation_keys)
    validate_final_prediction_frame(
        frame.copy(),
        patient_id,
        expected_keys,
        selection_lock_hash,
        str(selection_lock["selected_model_config_id"]),
        int(selection_lock["selected_n_components"]),
        str(preprocessor.phase_c_bound_shared_state_hash),
        str(regressor.phase_c_bound_model_state_hash),
    )
    atomic_csv_create(prediction_path, frame)
    reloaded = pd.read_csv(prediction_path, float_precision="round_trip")
    validate_final_prediction_frame(
        reloaded,
        patient_id,
        expected_keys,
        selection_lock_hash,
        str(selection_lock["selected_model_config_id"]),
        int(selection_lock["selected_n_components"]),
        str(preprocessor.phase_c_bound_shared_state_hash),
        str(regressor.phase_c_bound_model_state_hash),
    )
    if hash_array(reloaded["prediction_mmol_L"].to_numpy(dtype=np.float64)) != hash_array(values):
        raise PhaseCExecutionError("Prediction values changed during CSV publication.")
    refit_audit = {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_FINAL_REFIT_AUDIT",
        "required_label": LABEL,
        "patient_id": patient_id,
        "status": "PASS",
        "selected_model_config_id": selection_lock["selected_model_config_id"],
        "selected_n_components": selection_lock["selected_n_components"],
        "selection_lock_sha256": selection_lock_hash,
        "calibration_spectrum_count": selection_lock["calibration_spectrum_count"],
        "validation_spectrum_count": len(frame),
        "validation_identity_hash": canonical_identity_hash(expected_keys),
        "prediction_vector_hash": hash_array(values),
        "prediction_file_sha256": sha256(prediction_path),
        "preprocessing_bound_state_hash": preprocessor.phase_c_bound_shared_state_hash,
        "model_bound_state_hash": regressor.phase_c_bound_model_state_hash,
        "final_validation_reference_loaded": False,
        "final_validation_performance_calculated": False,
        "fallback_used": False,
        "refit_attempt_count": 1,
    }
    atomic_json_create(refit_audit_path, refit_audit)
    checkpoint = {
        "schema_version": "1.0",
        "patient_id": patient_id,
        "status": "COMPLETE_AND_LOCKED",
        "selected_model_config_id": selection_lock["selected_model_config_id"],
        "selected_n_components": selection_lock["selected_n_components"],
        "selection_lock_sha256": selection_lock_hash,
        "prediction_file_sha256": sha256(prediction_path),
        "refit_audit_sha256": sha256(refit_audit_path),
        "prediction_count": len(frame),
        "lock_commit_marker": "patient_prediction_lock.sha256",
        "lock_written_last": True,
        "final_validation_reference_loaded": False,
        "final_validation_performance_calculated": False,
    }
    atomic_json_create(checkpoint_path, checkpoint)
    assert_patient_execution_authority(root, str(selection_lock["engine_sha256"]))
    members = prediction_lock_members(root, patient_runtime)
    for member in members:
        if member.is_symlink() or not member.is_file():
            raise PhaseCExecutionError(f"Required lock member missing: {member}")
    raw_lock = serialize_project_sidecar(root, members)
    exclusive_bytes(lock_path, raw_lock)
    validate_locked_patient(
        root,
        patient_runtime,
        patient_id,
        inner,
        configurations,
        expected_keys,
    )


def execute_final_refit_and_prediction(
    root: Path,
    patient_runtime: Path,
    patient_id: int,
    selection_lock: dict[str, Any],
    inner: pd.DataFrame,
    temporal: pd.DataFrame,
    configurations: pd.DataFrame,
    axis: np.ndarray,
    preprocessing: Any,
    model: Any,
) -> None:
    assert_patient_execution_authority(root, str(selection_lock["engine_sha256"]))
    publish_final_refit_intent(patient_runtime, patient_id, selection_lock)
    calibration_keys = patient_keys(inner, patient_id)
    final_keys = validation_keys(temporal, patient_id)
    configuration_rows = configurations.loc[
        configurations["model_config_id"].eq(selection_lock["selected_model_config_id"])
    ]
    if len(configuration_rows) != 1:
        raise PhaseCExecutionError("Selected configuration is not uniquely frozen.")
    configuration = configuration_rows.iloc[0].to_dict()
    X_train, train_ids, train_sources, train_patients, train_days = load_raw_features(root, calibration_keys)
    preprocessor = preprocessing.PhaseCCompatibleRamanPreprocessor(
        PIPELINE_ID,
        axis,
        preprocessing.PHASE_C_FINAL_CALIBRATION_REFIT,
        patient_id,
        None,
        root,
    )
    preprocessor.fit(X_train, train_ids, train_sources, train_patients, train_days)
    X_train_transformed, training_feature_binding = preprocessor.transform_training_and_bind(
        X_train, train_ids, train_sources, train_patients, train_days
    )
    regressor = model.PhaseCCompatibleRamanRegressor(
        configuration,
        preprocessing.PHASE_C_FINAL_CALIBRATION_REFIT,
        patient_id,
        None,
        root,
    )
    target_binding = regressor.load_calibration_target_binding()
    ACTIVITY_COUNTERS["calibration_targets_loaded"] = int(ACTIVITY_COUNTERS["calibration_targets_loaded"]) + len(calibration_keys)
    ACTIVITY_COUNTERS["phase_c_final_refits"] = int(ACTIVITY_COUNTERS["phase_c_final_refits"]) + 1
    regressor.fit(
        X_train_transformed,
        train_ids,
        train_sources,
        train_patients,
        train_days,
        training_feature_binding,
        target_binding,
    )
    X_validation, validation_ids, validation_sources, validation_patients, validation_days = load_raw_features(root, final_keys)
    ordered_validation = sorted(
        final_keys, key=lambda key: (key[0], key[1], key[2], key[3])
    )
    X_validation_transformed, validation_feature_binding = preprocessor.transform_final_validation_and_bind(
        X_validation,
        validation_ids,
        validation_sources,
        validation_patients,
        validation_days,
    )
    predictions = regressor.predict_final_validation(
        X_validation_transformed,
        validation_ids,
        validation_sources,
        validation_patients,
        validation_days,
        validation_feature_binding,
    )
    ACTIVITY_COUNTERS["phase_c_validation_predictions"] = int(ACTIVITY_COUNTERS["phase_c_validation_predictions"]) + len(predictions)
    publish_reference_free_prediction_lock(
        root,
        patient_runtime,
        patient_id,
        selection_lock,
        inner,
        configurations,
        predictions,
        ordered_validation,
        preprocessor,
        regressor,
    )


def validate_locked_patient(
    root: Path,
    patient_runtime: Path,
    patient_id: int,
    inner: pd.DataFrame,
    configurations: pd.DataFrame,
    expected_validation_keys: frozenset[IdentityKey],
) -> dict[str, Any]:
    lock_path = patient_runtime / "patient_prediction_lock.sha256"
    if lock_path.is_symlink() or not lock_path.is_file():
        raise PhaseCExecutionError("Patient prediction lock is missing.")
    validate_complete_patient_inventory(patient_runtime)
    entries = read_project_sidecar(root, lock_path)
    expected_members = {
        project_relative(root, path) for path in prediction_lock_members(root, patient_runtime)
    }
    if set(entries) != expected_members:
        raise PhaseCExecutionError("Patient prediction lock member set is not exact.")
    run_manifest = json.loads(
        (patient_runtime / "patient_run_manifest.json").read_text(encoding="utf-8")
    )
    if (
        run_manifest.get("patient_id") != patient_id
        or run_manifest.get("engine_sha256") != sha256(SCRIPT_PATH)
        or run_manifest.get("preflight_sha256") != sha256(PREFLIGHT_PATH)
        or run_manifest.get("governed_hashes") != snapshot_expected(root)
        or run_manifest.get("recovery_authority_hashes")
        != snapshot_recovery_authorities(root)
        or run_manifest.get("recovered_patient_01_runtime_snapshot_sha256")
        != load_recovered_patient_01_authority(root)[0]["runtime_snapshot_sha256"]
        or run_manifest.get("model_config_ids") != list(PLS_CONFIG_IDS)
        or run_manifest.get("inner_blocks") != list(range(1, 11))
        or run_manifest.get("final_validation_reference_access_authorized") is not False
        or run_manifest.get("final_performance_calculation_authorized") is not False
    ):
        raise PhaseCExecutionError("Locked patient run manifest is invalid.")
    bundles = load_all_inner_bundles(
        patient_runtime, patient_id, inner, configurations
    )
    if len(bundles) != 80:
        raise PhaseCExecutionError("Locked patient does not contain exactly 80 inner bundles.")
    selection = aggregate_and_select_candidate(
        patient_id,
        inner,
        configurations,
        bundles,
        record_activity=False,
    )
    expected_summary = {"schema_version": "1.0", **selection}
    observed_summary = json.loads(
        (patient_runtime / "candidate_summary.json").read_text(encoding="utf-8")
    )
    validate_candidate_summary_fieldwise(observed_summary, expected_summary)
    observed_selection_lock = json.loads(
        (patient_runtime / "patient_selection_lock.json").read_text(encoding="utf-8")
    )
    expected_selection_lock = build_patient_selection_lock(
        patient_runtime, selection, sha256(SCRIPT_PATH)
    )
    expected_selection_lock["selection_ranking_hash"] = observed_summary[
        "selection_ranking_hash"
    ]
    validate_selection_lock_fieldwise(
        observed_selection_lock, expected_selection_lock
    )
    selection_lock_hash = sha256(patient_runtime / "patient_selection_lock.json")
    final_intent = json.loads(
        (patient_runtime / "final_refit_intent.json").read_text(encoding="utf-8")
    )
    if (
        final_intent.get("patient_id") != patient_id
        or final_intent.get("selected_model_config_id")
        != observed_selection_lock["selected_model_config_id"]
        or final_intent.get("selected_n_components")
        != observed_selection_lock["selected_n_components"]
        or final_intent.get("selection_lock_sha256") != selection_lock_hash
        or final_intent.get("intent_boundary")
        != "NO_AUTOMATIC_RETRY_AFTER_THIS_COMMIT"
    ):
        raise PhaseCExecutionError("Locked final-refit intent is invalid.")
    refit_audit_path = patient_runtime / "final_refit_audit.json"
    prediction_path = patient_runtime / "final_predictions_unreferenced.csv"
    refit_audit = json.loads(refit_audit_path.read_text(encoding="utf-8"))
    checkpoint = json.loads(
        (patient_runtime / "checkpoint_state.json").read_text(encoding="utf-8")
    )
    if (
        checkpoint.get("status") != "COMPLETE_AND_LOCKED"
        or checkpoint.get("patient_id") != patient_id
        or checkpoint.get("selected_model_config_id")
        != observed_selection_lock["selected_model_config_id"]
        or checkpoint.get("selected_n_components")
        != observed_selection_lock["selected_n_components"]
        or checkpoint.get("selection_lock_sha256") != selection_lock_hash
        or checkpoint.get("prediction_file_sha256") != sha256(prediction_path)
        or checkpoint.get("refit_audit_sha256") != sha256(refit_audit_path)
        or checkpoint.get("prediction_count") != len(expected_validation_keys)
        or checkpoint.get("lock_commit_marker") != "patient_prediction_lock.sha256"
        or checkpoint.get("lock_written_last") is not True
        or checkpoint.get("final_validation_reference_loaded") is not False
        or checkpoint.get("final_validation_performance_calculated") is not False
    ):
        raise PhaseCExecutionError("Locked patient checkpoint is invalid.")
    if (
        refit_audit.get("status") != "PASS"
        or refit_audit.get("patient_id") != patient_id
        or refit_audit.get("selected_model_config_id")
        != observed_selection_lock["selected_model_config_id"]
        or refit_audit.get("selected_n_components")
        != observed_selection_lock["selected_n_components"]
        or refit_audit.get("selection_lock_sha256") != selection_lock_hash
        or refit_audit.get("calibration_spectrum_count")
        != selection["calibration_spectrum_count"]
        or refit_audit.get("validation_spectrum_count") != len(expected_validation_keys)
        or refit_audit.get("validation_identity_hash")
        != canonical_identity_hash(expected_validation_keys)
        or refit_audit.get("prediction_file_sha256") != sha256(prediction_path)
        or refit_audit.get("final_validation_reference_loaded") is not False
        or refit_audit.get("final_validation_performance_calculated") is not False
        or refit_audit.get("fallback_used") is not False
        or refit_audit.get("refit_attempt_count") != 1
        or not re.fullmatch(
            r"[0-9a-f]{64}", str(refit_audit.get("preprocessing_bound_state_hash", ""))
        )
        or not re.fullmatch(
            r"[0-9a-f]{64}", str(refit_audit.get("model_bound_state_hash", ""))
        )
    ):
        raise PhaseCExecutionError("Locked final-refit audit is invalid.")
    frame = pd.read_csv(
        prediction_path,
        float_precision="round_trip",
    )
    validate_final_prediction_frame(
        frame,
        patient_id,
        expected_validation_keys,
        selection_lock_hash,
        str(observed_selection_lock["selected_model_config_id"]),
        int(observed_selection_lock["selected_n_components"]),
        str(refit_audit["preprocessing_bound_state_hash"]),
        str(refit_audit["model_bound_state_hash"]),
    )
    prediction_values = frame["prediction_mmol_L"].to_numpy(dtype=np.float64)
    if hash_array(prediction_values) != refit_audit.get("prediction_vector_hash"):
        raise PhaseCExecutionError("Locked final prediction vector hash is invalid.")
    if read_project_sidecar(root, lock_path) != entries:
        raise PhaseCExecutionError("Patient prediction lock changed during validation.")
    return checkpoint


def load_execution_context(root: Path) -> StructuralContext:
    recorder = Recorder()
    hashes = snapshot_expected(root)
    recovered_patient_01, recovery_hashes = load_recovered_patient_01_authority(root)
    historical_base_snapshot = snapshot_historical_patient_01_base(root)
    verify_sidecar(
        root,
        "02_audit/phase_c_temporal_protocol_hashes.sha256",
        TEMPORAL_SIDECAR_MEMBERS,
    )
    verify_sidecar(
        root,
        "02_audit/phase_c_implementation_compatibility_hashes.sha256",
        COMPATIBILITY_SIDECAR_MEMBERS,
    )
    load_compatibility_audit(root)
    inner, temporal, configurations = load_structural_inputs(root)
    architecture, script_hash = verify_engine_architecture(root)
    if not architecture["implemented"] or sha256(SCRIPT_PATH) != script_hash:
        raise PhaseCExecutionError("Current patient execution architecture is not governed.")
    return StructuralContext(
        inner,
        temporal,
        configurations,
        hashes,
        recovery_hashes,
        recovered_patient_01,
        historical_base_snapshot,
        script_hash,
        architecture,
    )


def execute_patient(root: Path, patient_id: int, resume: bool) -> dict[str, Any]:
    if patient_id == 1:
        raise PhaseCExecutionError(
            "Patient 1 is an immutable accepted recovery commit and cannot be rerun or resumed.",
            "PATIENT_01_IMMUTABLE_RECOVERY_COMMIT",
        )
    if patient_id not in REMAINING_ELIGIBLE_PATIENT_IDS:
        raise PhaseCExecutionError(
            f"Patient {patient_id} is not authorized for Phase C v2 execution.",
            "INELIGIBLE_PATIENT",
        )
    preflight = verify_published_preflight(root)
    preflight_hash = sha256(PREFLIGHT_PATH)
    context = load_execution_context(root)
    patient_runtime = patient_runtime_path(patient_id)
    lock_path = patient_runtime / "patient_prediction_lock.sha256"
    process_lock_path = BASE_PATH / f".patient_{patient_id:02d}.process.lock"
    with PatientProcessLock(process_lock_path):
        if lock_path.is_file() and not lock_path.is_symlink():
            try:
                return validate_locked_patient(
                    root,
                    patient_runtime,
                    patient_id,
                    context.inner,
                    context.configurations,
                    validation_keys(context.temporal, patient_id),
                )
            except Exception as exc:
                raise PhaseCExecutionError(
                    "A patient prediction lock exists but is not a valid completed commit.",
                    "AMBIGUOUS_POSTSELECTION_STATE",
                ) from exc
        postselection_paths = (
            patient_runtime / "candidate_summary.json",
            patient_runtime / "patient_selection_lock.json",
            patient_runtime / "final_refit_intent.json",
            patient_runtime / "final_predictions_unreferenced.csv",
            patient_runtime / "final_refit_audit.json",
            patient_runtime / "checkpoint_state.json",
            lock_path,
        )
        if any(path.exists() or path.is_symlink() for path in postselection_paths):
            raise PhaseCExecutionError(
                "Postselection evidence exists without a valid completed prediction lock.",
                "AMBIGUOUS_POSTSELECTION_STATE",
            )
        if resume:
            if patient_runtime.is_symlink() or not patient_runtime.is_dir():
                raise PhaseCExecutionError("--resume requires an existing patient runtime.")
            verify_patient_manifest(
                patient_runtime, patient_id, context, preflight_hash
            )
            reject_preintent_temp_debris(patient_runtime)
            validate_preintent_patient_inventory(patient_runtime)
        else:
            initialize_patient_runtime(
                patient_runtime, patient_id, context, preflight_hash
            )
        preprocessing, model = load_phase_c_adapters(root)
        axis = load_axis(root)
        with threadpool_limits(limits=1):
            outcomes = execute_patient_inner_cv(
                root,
                patient_runtime,
                patient_id,
                context.inner,
                context.configurations,
                axis,
                preprocessing,
                model,
            )
            bundles = load_all_inner_bundles(
                patient_runtime,
                patient_id,
                context.inner,
                context.configurations,
            )
            if len(outcomes) != 80 or len(bundles) != 80:
                raise PhaseCExecutionError("Patient inner evidence is incomplete.")
            selection = aggregate_and_select_candidate(
                patient_id, context.inner, context.configurations, bundles
            )
            assert_patient_execution_authority(root, context.script_sha256)
            selection_lock = publish_patient_selection_lock(
                patient_runtime, selection, context.script_sha256
            )
            execute_final_refit_and_prediction(
                root,
                patient_runtime,
                patient_id,
                selection_lock,
                context.inner,
                context.temporal,
                context.configurations,
                axis,
                preprocessing,
                model,
            )
        recovered_after, recovery_hashes_after = load_recovered_patient_01_authority(
            root
        )
        if (
            snapshot_expected(root) != context.hashes
            or recovery_hashes_after != context.recovery_hashes
            or recovered_after != context.recovered_patient_01
            or snapshot_historical_patient_01_base(root)
            != context.historical_base_snapshot
            or sha256(SCRIPT_PATH) != context.script_sha256
        ):
            raise PhaseCExecutionError("Governed input changed during patient execution.")
        return validate_locked_patient(
            root,
            patient_runtime,
            patient_id,
            context.inner,
            context.configurations,
            validation_keys(context.temporal, patient_id),
        )


def run_patient_mode(patient_id: int, resume: bool) -> int:
    try:
        checkpoint = execute_patient(PROJECT_ROOT, patient_id, resume)
    except Exception as exc:
        code = getattr(exc, "code", "PHASE_C_EXECUTION_ERROR")
        print(f"PHASE C PATIENT EXECUTION FAILED: {code}: {exc}")
        print("STOP.")
        return 1
    print(f"PHASE C PATIENT {patient_id} COMPLETE_AND_LOCKED")
    print(f"Reference-free predictions: {checkpoint['prediction_count']}")
    print("Final-validation glucose loaded: False")
    print("Phase C performance calculated: False")
    print("STOP.")
    return 0


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Governed Phase C patient-specific temporal execution engine."
    )
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--preflight", action="store_true", help="Run structural preflight only.")
    modes.add_argument("--patient", type=int, help="Execute one eligible Phase C patient.")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume a preselection patient runtime; invalid with --preflight.",
    )
    args = parser.parse_args(argv)
    if args.preflight and args.resume:
        parser.error("--resume is valid only with --patient")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.preflight:
        return run_preflight_mode()
    return run_patient_mode(int(args.patient), bool(args.resume))


if __name__ == "__main__":
    raise SystemExit(main())
