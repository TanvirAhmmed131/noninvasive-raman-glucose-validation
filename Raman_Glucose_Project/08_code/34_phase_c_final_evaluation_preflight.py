from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Sequence

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
SCRIPT_REL = "08_code/34_phase_c_final_evaluation_preflight.py"
PHASE_REL = "05_modeling/phase_c_patient_specific_temporal"
RUNTIME_REL = f"{PHASE_REL}/runtime"
OUTPUT_REL = f"{PHASE_REL}/final_evaluation_preflight"
OUTPUT_JSON_REL = f"{OUTPUT_REL}/phase_c_final_evaluation_preflight.json"
OUTPUT_MD_REL = f"{OUTPUT_REL}/phase_c_final_evaluation_preflight.md"
OUTPUT_CSV_REL = f"{OUTPUT_REL}/phase_c_patient_commit_manifest.csv"

PHASE_ROOT = PROJECT_ROOT / PHASE_REL
RUNTIME_ROOT = PROJECT_ROOT / RUNTIME_REL
OUTPUT_DIR = PROJECT_ROOT / OUTPUT_REL

LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)
ELIGIBLE_PATIENT_IDS = tuple(
    patient_id for patient_id in range(1, 36) if patient_id not in (18, 29)
)
INELIGIBLE_PATIENT_IDS = (18, 29)
PLS_COMPONENTS = (2, 4, 6, 8, 10, 12, 15, 20)
PLS_CONFIG_IDS = tuple(f"PLS_N{value:02d}" for value in PLS_COMPONENTS)
CONFIG_TO_COMPONENTS = dict(zip(PLS_CONFIG_IDS, PLS_COMPONENTS, strict=True))
PIPELINE_ID = "PP03_SG15P1_EMSC6_MC"
PATIENT_01_RUNTIME_SNAPSHOT_SHA256 = (
    "3e595111407c15931edc2f31d812b126e0652caab24b715a265a6d7168583bfd"
)

INNER_SCHEMA = (
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "phase_c_role",
    "inner_block",
)
TEMPORAL_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "benchmark_patient_eligible",
    "benchmark_role",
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
MANIFEST_SCHEMA = (
    "patient_id",
    "status",
    "prediction_count",
    "selected_model_config_id",
    "selected_n_components",
    "calibration_spectrum_count",
    "calibration_day_count",
    "validation_day_count",
    "calibration_validation_days_disjoint",
    "prediction_lock_member_count",
    "prediction_lock_sha256",
    "selection_lock_sha256",
    "prediction_file_sha256",
    "final_refit_audit_sha256",
    "preprocessing_bound_state_hash",
    "model_bound_state_hash",
    "final_validation_reference_loaded",
    "final_validation_performance_calculated",
    "fallback_used",
    "refit_attempt_count",
    "lock_written_last",
)

CHECKPOINT_FIELDS = {
    "schema_version",
    "patient_id",
    "status",
    "selected_model_config_id",
    "selected_n_components",
    "selection_lock_sha256",
    "prediction_file_sha256",
    "refit_audit_sha256",
    "prediction_count",
    "lock_commit_marker",
    "lock_written_last",
    "final_validation_reference_loaded",
    "final_validation_performance_calculated",
}
SELECTION_LOCK_FIELDS = {
    "schema_version",
    "artifact_type",
    "required_label",
    "patient_id",
    "selected_model_config_id",
    "selected_n_components",
    "selected_oof_rmse",
    "selected_oof_mae",
    "candidate_validity_summary",
    "calibration_spectrum_count",
    "calibration_identity_hash",
    "selection_ranking_hash",
    "candidate_summary_sha256",
    "protocol_sha256",
    "preprocessing_adapter_sha256",
    "model_adapter_sha256",
    "engine_sha256",
    "final_validation_reference_loaded",
    "final_validation_metric_calculated",
}
CANDIDATE_SUMMARY_FIELDS = {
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
REFIT_INTENT_FIELDS = {
    "schema_version",
    "artifact_type",
    "patient_id",
    "selected_model_config_id",
    "selected_n_components",
    "selection_lock_sha256",
    "intent_boundary",
}
REFIT_AUDIT_FIELDS = {
    "schema_version",
    "artifact_type",
    "required_label",
    "patient_id",
    "status",
    "selected_model_config_id",
    "selected_n_components",
    "selection_lock_sha256",
    "calibration_spectrum_count",
    "validation_spectrum_count",
    "validation_identity_hash",
    "prediction_vector_hash",
    "prediction_file_sha256",
    "preprocessing_bound_state_hash",
    "model_bound_state_hash",
    "final_validation_reference_loaded",
    "final_validation_performance_calculated",
    "fallback_used",
    "refit_attempt_count",
}
RUN_MANIFEST_V1_FIELDS = {
    "schema_version",
    "artifact_type",
    "required_label",
    "patient_id",
    "engine_sha256",
    "preflight_sha256",
    "governed_hashes",
    "pipeline_id",
    "model_config_ids",
    "inner_blocks",
    "expected_inner_model_fits",
    "expected_selected_final_refits",
    "final_validation_reference_access_authorized",
    "final_performance_calculation_authorized",
}
RUN_MANIFEST_V2_FIELDS = RUN_MANIFEST_V1_FIELDS | {
    "recovery_authority_hashes",
    "recovered_patient_01_runtime_snapshot_sha256",
}

ORIGINAL_AUTHORITIES = {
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
V2_AUTHORITIES = {
    "08_code/33_run_phase_c_patient_specific_temporal_v2.py": "868e85848897dba1b18887fa34c73dabe4eac58290989b9a61ac859543f5dad8",
    "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight_v2.json": "bbd4762d4d4257dd55236a89dfd8a83ac1a477f6c640d06ca721c217358e1f0f",
}

CANDIDATE_EVIDENCE_FIELDS = {
    "model_config_id",
    "n_components",
    "valid",
    "completed_folds",
    "successful_folds",
    "oof_spectrum_count",
    "sum_squared_error",
    "sum_absolute_error",
    "pooled_oof_rmse",
    "pooled_oof_mae",
    "failure_codes",
}

CHECK_NAMES = (
    "eligible_runtime_inventory_exact",
    "ineligible_patients_absent",
    "all_checkpoints_complete_and_locked",
    "all_prediction_locks_present",
    "all_prediction_lock_member_sets_exact",
    "all_prediction_lock_member_hashes_valid",
    "all_external_authority_sets_exact",
    "all_final_prediction_files_present",
    "all_prediction_schemas_exact",
    "all_prediction_counts_exact",
    "all_prediction_patient_assignments_exact",
    "all_prediction_identities_unique",
    "all_predictions_finite",
    "all_prediction_manifest_memberships_exact",
    "all_selected_models_crosslinked",
    "all_selection_lock_hashes_crosslinked",
    "all_fitted_state_hashes_crosslinked",
    "all_refit_audits_pass",
    "all_refits_without_fallback",
    "all_refit_attempt_counts_one",
    "all_final_references_not_loaded",
    "all_final_performance_not_calculated",
    "all_calibration_validation_days_disjoint",
    "all_prediction_locks_governed_as_last_commit",
    "global_33_complete_and_locked",
    "global_exact_666_prediction_coverage",
    "global_no_missing_or_unexpected_patients",
    "script_static_target_and_metric_isolation",
    "existing_phase_c_state_unchanged",
)

ACTIVITY = {
    "final_validation_reference_rows_loaded": 0,
    "phase_c_performance_calculations": 0,
    "patient_runtime_files_written": 0,
}


class PreflightError(RuntimeError):
    def __init__(self, message: str, code: str = "PHASE_C_FINAL_PREFLIGHT_ERROR"):
        super().__init__(message)
        self.code = code


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_regular_file(root: Path, relative: str) -> Path:
    path = root / PurePosixPath(relative)
    if path.is_symlink() or not path.is_file():
        raise PreflightError(f"Required regular file is missing or unsafe: {relative}")
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise PreflightError(f"Path escapes project root: {relative}") from exc
    return path


def project_relative(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise PreflightError(f"Path escapes project root: {path}") from exc


def json_load(path: Path) -> dict[str, Any]:
    def reject_constant(value: str) -> None:
        raise PreflightError(f"Non-finite JSON token is prohibited in {path}: {value}")

    try:
        document = json.loads(
            path.read_text(encoding="utf-8"), parse_constant=reject_constant
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PreflightError(f"Invalid governed JSON: {path}") from exc
    if not isinstance(document, dict):
        raise PreflightError(f"Governed JSON must be an object: {path}")
    return document


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        if any(type(key) is not str for key in value):
            raise PreflightError("Output JSON requires native string keys.")
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        value = float(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PreflightError("Non-finite output JSON value is prohibited.")
        return value
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    raise PreflightError(f"Unsupported output JSON type: {type(value).__name__}")


def canonical_json(document: dict[str, Any]) -> bytes:
    return (
        json.dumps(json_safe(document), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def hash_array(value: np.ndarray) -> str:
    array = np.ascontiguousarray(np.asarray(value))
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode("utf-8"))
    digest.update(str(tuple(array.shape)).encode("utf-8"))
    digest.update(array.tobytes(order="C"))
    return digest.hexdigest()


def canonical_identity_hash(keys: Iterable[tuple[str, int, int, int]]) -> str:
    records = sorted(
        f"{spectrum_id}|{source_row}|{patient_id}|{analysis_day}"
        for spectrum_id, source_row, patient_id, analysis_day in keys
    )
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def selection_ranking_hash_from_stored_evidence(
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


def native_int(value: Any, name: str) -> int:
    if type(value) is not int:
        raise PreflightError(f"{name} must be a native JSON integer.")
    return value


def native_bool(value: Any, name: str) -> bool:
    if type(value) is not bool:
        raise PreflightError(f"{name} must be a native JSON Boolean.")
    return value


def require_sha256(value: Any, name: str) -> str:
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise PreflightError(f"{name} is not a lowercase SHA-256 digest.")
    return value


def integral_series(series: pd.Series, name: str) -> pd.Series:
    numeric = pd.to_numeric(series, errors="raise")
    values = numeric.to_numpy(dtype=np.float64)
    if not np.isfinite(values).all() or not np.equal(values, np.floor(values)).all():
        raise PreflightError(f"{name} must contain finite integers.")
    return numeric.astype(np.int64)


def identity_keys(frame: pd.DataFrame) -> frozenset[tuple[str, int, int, int]]:
    return frozenset(
        (
            str(row.spectrum_id),
            int(row.source_row),
            int(row.patient_id),
            int(row.analysis_day),
        )
        for row in frame.itertuples(index=False)
    )


def snapshot_authorities() -> dict[str, str]:
    expected = {**ORIGINAL_AUTHORITIES, **RECOVERY_AUTHORITIES, **V2_AUTHORITIES}
    observed: dict[str, str] = {}
    for relative, digest in expected.items():
        path = require_regular_file(PROJECT_ROOT, relative)
        actual = sha256(path)
        if actual != digest:
            raise PreflightError(
                f"Governed authority hash mismatch for {relative}: {actual}",
                "AUTHORITY_HASH_MISMATCH",
            )
        observed[relative] = actual
    return observed


def combined_snapshot_hash(snapshot: dict[str, str]) -> str:
    raw = "".join(
        f"{digest}  {relative}\n" for relative, digest in sorted(snapshot.items())
    ).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


def snapshot_phase_state(excluded_top_names: set[str] | None = None) -> tuple[dict[str, str], set[str]]:
    excluded = excluded_top_names or set()
    if PHASE_ROOT.is_symlink() or not PHASE_ROOT.is_dir():
        raise PreflightError("Phase C root is missing or unsafe.")
    files: dict[str, str] = {}
    directories: set[str] = set()
    for path in sorted(PHASE_ROOT.rglob("*")):
        relative_path = path.relative_to(PHASE_ROOT)
        if relative_path.parts and relative_path.parts[0] in excluded:
            continue
        if path.is_symlink():
            raise PreflightError(f"Phase C state contains a symlink: {path}")
        relative = relative_path.as_posix()
        if path.is_file():
            files[relative] = sha256(path)
        elif path.is_dir():
            directories.add(relative)
        else:
            raise PreflightError(f"Unsupported Phase C filesystem entry: {path}")
    return files, directories


def expected_runtime_files() -> set[str]:
    files = {
        "patient_run_manifest.json",
        "candidate_summary.json",
        "patient_selection_lock.json",
        "final_refit_intent.json",
        "final_predictions_unreferenced.csv",
        "final_refit_audit.json",
        "checkpoint_state.json",
        "patient_prediction_lock.sha256",
    }
    files.update(
        f"inner/{config_id}/block_{block:02d}.json"
        for config_id in PLS_CONFIG_IDS
        for block in range(1, 11)
    )
    return files


def expected_runtime_directories() -> set[str]:
    return {"inner", *(f"inner/{config_id}" for config_id in PLS_CONFIG_IDS)}


def runtime_inventory(patient_runtime: Path) -> tuple[set[str], set[str]]:
    if patient_runtime.is_symlink() or not patient_runtime.is_dir():
        raise PreflightError(f"Patient runtime is missing or unsafe: {patient_runtime}")
    files: set[str] = set()
    directories: set[str] = set()
    for path in sorted(patient_runtime.rglob("*")):
        if path.is_symlink():
            raise PreflightError(f"Patient runtime contains a symlink: {path}")
        relative = path.relative_to(patient_runtime).as_posix()
        if path.is_file():
            files.add(relative)
        elif path.is_dir():
            directories.add(relative)
        else:
            raise PreflightError(f"Unsupported patient runtime entry: {path}")
    if files != expected_runtime_files() or directories != expected_runtime_directories():
        raise PreflightError(
            f"Patient runtime inventory is not exact: {patient_runtime.name}"
        )
    return files, directories


def expected_internal_lock_members(patient_runtime: Path) -> set[str]:
    return {
        project_relative(PROJECT_ROOT, patient_runtime / relative)
        for relative in expected_runtime_files()
        if relative != "patient_prediction_lock.sha256"
    }


def expected_external_lock_members(patient_id: int) -> dict[str, str]:
    if patient_id == 1:
        return {
            **ORIGINAL_AUTHORITIES,
            "08_code/31_run_phase_c_patient_specific_temporal.py": RECOVERY_AUTHORITIES[
                "08_code/31_run_phase_c_patient_specific_temporal.py"
            ],
            "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json": RECOVERY_AUTHORITIES[
                "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json"
            ],
        }
    return {**ORIGINAL_AUTHORITIES, **RECOVERY_AUTHORITIES, **V2_AUTHORITIES}


def read_prediction_lock(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PreflightError(f"Prediction lock is not ASCII: {path}") from exc
    if not text.endswith("\n") or "\r" in text or not text:
        raise PreflightError(f"Prediction lock line endings are invalid: {path}")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise PreflightError(f"Malformed prediction lock entry: {path}")
        digest, relative = match.groups()
        pure = PurePosixPath(relative)
        if (
            pure.is_absolute()
            or ".." in pure.parts
            or relative != pure.as_posix()
            or relative in entries
            or (previous is not None and relative <= previous)
        ):
            raise PreflightError(f"Unsafe or unordered prediction lock: {path}")
        member = require_regular_file(PROJECT_ROOT, relative)
        if sha256(member) != digest:
            raise PreflightError(f"Prediction lock member hash mismatch: {relative}")
        entries[relative] = digest
        previous = relative
    return entries


def validate_patient_01_recovery_authority() -> dict[str, Any]:
    sidecar_path = require_regular_file(
        PROJECT_ROOT, "02_audit/phase_c_patient01_recovery_hashes.sha256"
    )
    sidecar = read_prediction_lock(sidecar_path)
    if sidecar != dict(sorted(RECOVERY_SIDECAR_MEMBERS.items())):
        raise PreflightError("Patient 1 recovery sidecar is not the exact six-member authority.")
    audit_path = require_regular_file(
        PROJECT_ROOT, "06_diagnostics/phase_c_patient_01_recovery_audit.json"
    )
    audit = json_load(audit_path)
    summary = audit.get("check_summary")
    checks = audit.get("checks")
    runtime = audit.get("runtime_inventory")
    immutability = audit.get("immutability")
    activity = audit.get("activity")
    if (
        audit.get("status") != "PASS"
        or audit.get("acceptance_statement")
        != "Patient 1 existing runtime is accepted as an immutable completed Phase C reference-free prediction commit under Amendment 02."
        or not isinstance(summary, dict)
        or summary.get("total") != 18
        or summary.get("passed") != 18
        or summary.get("failed") != 0
        or not isinstance(checks, list)
        or len(checks) != 18
        or any(not isinstance(row, dict) or row.get("status") != "PASS" for row in checks)
        or audit.get("no_rerun_authorized_or_required") is not True
        or audit.get("rerun_authorized") is not False
        or audit.get("resume_authorized") is not False
        or audit.get(
            "historical_script_31_retired_for_new_patients_pending_separate_v2_preflight"
        )
        is not True
        or not isinstance(runtime, dict)
        or runtime.get("runtime_files") != 88
        or runtime.get("runtime_directories") != 9
        or runtime.get("inner_json_bundles") != 80
        or runtime.get("missing_files") != 0
        or runtime.get("extra_files") != 0
        or runtime.get("symlinks") != 0
        or runtime.get("runtime_snapshot_sha256")
        != PATIENT_01_RUNTIME_SNAPSHOT_SHA256
        or not isinstance(immutability, dict)
        or immutability.get("runtime_snapshot_before_sha256")
        != PATIENT_01_RUNTIME_SNAPSHOT_SHA256
        or immutability.get("runtime_snapshot_after_checks_sha256")
        != PATIENT_01_RUNTIME_SNAPSHOT_SHA256
        or immutability.get("runtime_modified") is not False
        or not isinstance(activity, dict)
        or activity.get("reference_rows_loaded") != 0
        or activity.get("raw_glucose_values_loaded") != 0
        or activity.get("final_validation_glucose_loaded") is not False
        or activity.get("final_validation_performance_calculated") is not False
        or activity.get("runtime_files_modified") != 0
    ):
        raise PreflightError("Patient 1 recovery audit semantics are invalid.")
    return {
        "status": "PASS",
        "checks_passed": 18,
        "checks_total": 18,
        "accepted_without_rerun": True,
        "historical_script_31_retired": True,
        "runtime_files": 88,
        "runtime_directories": 9,
        "runtime_snapshot_sha256": PATIENT_01_RUNTIME_SNAPSHOT_SHA256,
    }


def load_structural_manifests() -> tuple[pd.DataFrame, pd.DataFrame]:
    inner_path = require_regular_file(
        PROJECT_ROOT, "02_audit/phase_c_inner_day_block_manifest.csv"
    )
    temporal_path = require_regular_file(
        PROJECT_ROOT, "02_audit/original_style_candidate_split_manifest.csv"
    )
    before_inner = sha256(inner_path)
    before_temporal = sha256(temporal_path)
    if (
        before_inner
        != ORIGINAL_AUTHORITIES["02_audit/phase_c_inner_day_block_manifest.csv"]
        or before_temporal
        != ORIGINAL_AUTHORITIES[
            "02_audit/original_style_candidate_split_manifest.csv"
        ]
    ):
        raise PreflightError("Structural authority hash mismatch before safe parsing.")
    inner = pd.read_csv(
        inner_path,
        usecols=list(INNER_SCHEMA),
        dtype={"spectrum_id": str},
    ).loc[:, list(INNER_SCHEMA)]
    temporal = pd.read_csv(
        temporal_path,
        usecols=list(TEMPORAL_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
    ).loc[:, list(TEMPORAL_SAFE_COLUMNS)]
    for frame, columns in (
        (inner, ("patient_id", "source_row", "analysis_day", "inner_block")),
        (temporal, ("patient_id", "source_row", "analysis_day")),
    ):
        for column in columns:
            frame[column] = integral_series(frame[column], column)
    if sha256(inner_path) != before_inner or sha256(temporal_path) != before_temporal:
        raise PreflightError("Structural authority changed during safe parsing.")
    if (
        len(inner) != 3279
        or not inner["spectrum_id"].is_unique
        or not inner["source_row"].is_unique
        or set(inner["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or not inner["phase_c_role"].eq("calibration").all()
        or set(inner["inner_block"].tolist()) != set(range(1, 11))
    ):
        raise PreflightError("Phase C inner manifest is structurally invalid.")
    role_counts = temporal["benchmark_role"].value_counts().to_dict()
    if (
        len(temporal) != 4341
        or not temporal["spectrum_id"].is_unique
        or not temporal["source_row"].is_unique
        or role_counts
        != {
            "calibration": 3279,
            "validation": 666,
            "ineligible_insufficient_days": 231,
            "unassigned_middle": 165,
        }
    ):
        raise PreflightError("Temporal split is structurally invalid.")
    validation = temporal.loc[temporal["benchmark_role"].eq("validation")]
    temporal_calibration = temporal.loc[temporal["benchmark_role"].eq("calibration")]
    if (
        len(validation) != 666
        or set(validation["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or validation["patient_id"].isin(INELIGIBLE_PATIENT_IDS).any()
        or identity_keys(temporal_calibration) != identity_keys(inner)
    ):
        raise PreflightError("Frozen validation cohort is structurally invalid.")
    return inner, temporal


def expected_patient_sets(
    inner: pd.DataFrame, temporal: pd.DataFrame, patient_id: int
) -> tuple[frozenset[tuple[str, int, int, int]], frozenset[tuple[str, int, int, int]], set[int], set[int]]:
    calibration = inner.loc[inner["patient_id"].eq(patient_id)]
    validation = temporal.loc[
        temporal["patient_id"].eq(patient_id)
        & temporal["benchmark_role"].eq("validation")
    ]
    calibration_keys = identity_keys(calibration)
    validation_keys = identity_keys(validation)
    calibration_days = set(calibration["analysis_day"].astype(int).tolist())
    validation_days = set(validation["analysis_day"].astype(int).tolist())
    if (
        not calibration_keys
        or not validation_keys
        or len(calibration_days) != 25
        or len(validation_days) != 5
        or not calibration_days.isdisjoint(validation_days)
        or max(calibration_days) >= min(validation_days)
        or calibration_keys & validation_keys
    ):
        raise PreflightError(f"Patient {patient_id} temporal day boundary is invalid.")
    block_day_counts = (
        calibration.groupby("inner_block")["analysis_day"]
        .nunique()
        .reindex(range(1, 11))
        .astype(int)
        .tolist()
    )
    day_block_counts = calibration.groupby("analysis_day")["inner_block"].nunique()
    observed_day_to_block = {
        int(day): int(block)
        for day, block in calibration[["analysis_day", "inner_block"]]
        .drop_duplicates()
        .itertuples(index=False, name=None)
    }
    expected_day_to_block: dict[int, int] = {}
    for block, days in enumerate(
        np.array_split(np.asarray(sorted(calibration_days), dtype=np.int64), 10),
        start=1,
    ):
        expected_day_to_block.update({int(day): block for day in days.tolist()})
    if (
        block_day_counts != [3, 3, 3, 3, 3, 2, 2, 2, 2, 2]
        or not day_block_counts.eq(1).all()
        or observed_day_to_block != expected_day_to_block
    ):
        raise PreflightError(f"Patient {patient_id} calibration block structure is invalid.")
    return calibration_keys, validation_keys, calibration_days, validation_days


def validate_run_manifest(
    document: dict[str, Any], patient_id: int
) -> None:
    expected_fields = RUN_MANIFEST_V1_FIELDS if patient_id == 1 else RUN_MANIFEST_V2_FIELDS
    if set(document) != expected_fields:
        raise PreflightError(f"Patient {patient_id} run-manifest schema is invalid.")
    expected_engine = (
        RECOVERY_AUTHORITIES["08_code/31_run_phase_c_patient_specific_temporal.py"]
        if patient_id == 1
        else V2_AUTHORITIES["08_code/33_run_phase_c_patient_specific_temporal_v2.py"]
    )
    expected_preflight = (
        RECOVERY_AUTHORITIES[
            "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json"
        ]
        if patient_id == 1
        else V2_AUTHORITIES[
            "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight_v2.json"
        ]
    )
    if (
        document.get("schema_version") != "1.0"
        or document.get("artifact_type") != "PHASE_C_PATIENT_RUN_MANIFEST"
        or document.get("required_label") != LABEL
        or native_int(document.get("patient_id"), "run_manifest.patient_id")
        != patient_id
        or document.get("engine_sha256") != expected_engine
        or document.get("preflight_sha256") != expected_preflight
        or document.get("governed_hashes") != ORIGINAL_AUTHORITIES
        or document.get("pipeline_id") != PIPELINE_ID
        or document.get("model_config_ids") != list(PLS_CONFIG_IDS)
        or document.get("inner_blocks") != list(range(1, 11))
        or native_int(
            document.get("expected_inner_model_fits"),
            "run_manifest.expected_inner_model_fits",
        )
        != 80
        or native_int(
            document.get("expected_selected_final_refits"),
            "run_manifest.expected_selected_final_refits",
        )
        != 1
        or native_bool(
            document.get("final_validation_reference_access_authorized"),
            "run_manifest.final_validation_reference_access_authorized",
        )
        is not False
        or native_bool(
            document.get("final_performance_calculation_authorized"),
            "run_manifest.final_performance_calculation_authorized",
        )
        is not False
    ):
        raise PreflightError(f"Patient {patient_id} run-manifest content is invalid.")
    if patient_id != 1 and (
        document.get("recovery_authority_hashes") != RECOVERY_AUTHORITIES
        or document.get("recovered_patient_01_runtime_snapshot_sha256")
        != PATIENT_01_RUNTIME_SNAPSHOT_SHA256
    ):
        raise PreflightError(f"Patient {patient_id} recovery authority is invalid.")


def validate_prediction_frame(
    path: Path,
    patient_id: int,
    expected_keys: frozenset[tuple[str, int, int, int]],
    selection_hash: str,
    selected_config: str,
    selected_components: int,
    preprocessing_state_hash: str,
    model_state_hash: str,
) -> tuple[pd.DataFrame, np.ndarray]:
    frame = pd.read_csv(path, float_precision="round_trip")
    if tuple(frame.columns) != FINAL_PREDICTION_SCHEMA:
        raise PreflightError(f"Patient {patient_id} prediction schema is invalid.")
    for column in ("patient_id", "source_row", "analysis_day", "selected_n_components"):
        frame[column] = integral_series(frame[column], column)
    predictions = pd.to_numeric(frame["prediction_mmol_L"], errors="raise").to_numpy(
        dtype=np.float64
    )
    observed_keys = identity_keys(frame)
    if (
        len(frame) != len(expected_keys)
        or observed_keys != expected_keys
        or not frame["spectrum_id"].is_unique
        or not frame["source_row"].is_unique
        or set(frame["patient_id"].tolist()) != {patient_id}
        or frame["source_row"].tolist() != sorted(frame["source_row"].tolist())
        or not np.isfinite(predictions).all()
        or frame["selected_model_config_id"].nunique() != 1
        or str(frame["selected_model_config_id"].iloc[0]) != selected_config
        or frame["selected_n_components"].nunique() != 1
        or int(frame["selected_n_components"].iloc[0]) != selected_components
        or frame["selection_lock_sha256"].nunique() != 1
        or str(frame["selection_lock_sha256"].iloc[0]) != selection_hash
        or frame["preprocessing_bound_state_hash"].nunique() != 1
        or str(frame["preprocessing_bound_state_hash"].iloc[0])
        != preprocessing_state_hash
        or frame["model_bound_state_hash"].nunique() != 1
        or str(frame["model_bound_state_hash"].iloc[0]) != model_state_hash
    ):
        raise PreflightError(f"Patient {patient_id} prediction content is invalid.")
    return frame, predictions


def stored_candidate_valid(value: Any, patient_id: int) -> bool:
    if patient_id == 1:
        if value not in ("True", "False"):
            raise PreflightError("Recovered Patient 1 candidate-valid encoding is invalid.")
        return value == "True"
    if type(value) is not bool:
        raise PreflightError("V2 candidate-valid field is not a native JSON Boolean.")
    return value


def validate_stored_selection_evidence(
    patient_id: int,
    candidate_summary: dict[str, Any],
    selection: dict[str, Any],
    calibration_keys: frozenset[tuple[str, int, int, int]],
) -> tuple[str, int]:
    if (
        candidate_summary.get("schema_version") != "1.0"
        or native_int(
            candidate_summary.get("patient_id"), "candidate_summary.patient_id"
        )
        != patient_id
        or native_int(
            candidate_summary.get("calibration_spectrum_count"),
            "candidate_summary.calibration_spectrum_count",
        )
        != len(calibration_keys)
        or candidate_summary.get("calibration_identity_hash")
        != canonical_identity_hash(calibration_keys)
        or type(candidate_summary.get("selection_tolerance")) is not float
        or candidate_summary.get("selection_tolerance") != 1e-12
    ):
        raise PreflightError(f"Patient {patient_id} candidate-summary identity is invalid.")
    summaries = candidate_summary.get("candidate_summaries")
    ranking = candidate_summary.get("valid_candidate_ranking")
    ranking_hash = candidate_summary.get("selection_ranking_hash")
    if (
        not isinstance(summaries, list)
        or len(summaries) != 8
        or not isinstance(ranking, list)
        or not ranking
        or len(ranking) > 8
        or require_sha256(ranking_hash, "candidate_summary.selection_ranking_hash")
        != selection_ranking_hash_from_stored_evidence(summaries, ranking)
    ):
        raise PreflightError(f"Patient {patient_id} stored ranking evidence is invalid.")
    summary_by_config: dict[str, dict[str, Any]] = {}
    for expected_config, row in zip(PLS_CONFIG_IDS, summaries, strict=True):
        if not isinstance(row, dict) or set(row) != CANDIDATE_EVIDENCE_FIELDS:
            raise PreflightError(f"Patient {patient_id} candidate evidence schema is invalid.")
        config_id = str(row.get("model_config_id"))
        components = native_int(row.get("n_components"), "candidate.n_components")
        valid = stored_candidate_valid(row.get("valid"), patient_id)
        completed = native_int(row.get("completed_folds"), "candidate.completed_folds")
        successful = native_int(row.get("successful_folds"), "candidate.successful_folds")
        oof_count = native_int(row.get("oof_spectrum_count"), "candidate.oof_spectrum_count")
        failure_codes = row.get("failure_codes")
        if (
            config_id != expected_config
            or components != CONFIG_TO_COMPONENTS[config_id]
            or completed != 10
            or successful < 0
            or successful > 10
            or not isinstance(failure_codes, list)
            or any(type(code) is not str for code in failure_codes)
        ):
            raise PreflightError(f"Patient {patient_id} candidate evidence is inconsistent.")
        metric_fields = (
            "sum_squared_error",
            "sum_absolute_error",
            "pooled_oof_rmse",
            "pooled_oof_mae",
        )
        if valid:
            if successful != 10 or oof_count != len(calibration_keys) or failure_codes:
                raise PreflightError(f"Patient {patient_id} valid-candidate status is invalid.")
            for field in metric_fields:
                value = row.get(field)
                if type(value) is not float or not math.isfinite(value):
                    raise PreflightError(
                        f"Patient {patient_id} stored candidate field is invalid: {field}."
                    )
        else:
            if successful == 10 or oof_count != 0 or not failure_codes:
                raise PreflightError(f"Patient {patient_id} failed-candidate status is invalid.")
            if any(row.get(field) is not None for field in metric_fields):
                raise PreflightError(f"Patient {patient_id} failed candidate stores metrics.")
        summary_by_config[config_id] = row
    ranked_ids: list[str] = []
    for expected_rank, row in enumerate(ranking, start=1):
        if not isinstance(row, dict) or set(row) != CANDIDATE_EVIDENCE_FIELDS | {"rank"}:
            raise PreflightError(f"Patient {patient_id} ranking-row schema is invalid.")
        if native_int(row.get("rank"), "ranking.rank") != expected_rank:
            raise PreflightError(f"Patient {patient_id} ranking order is invalid.")
        config_id = str(row.get("model_config_id"))
        if (
            config_id in ranked_ids
            or config_id not in summary_by_config
            or not stored_candidate_valid(row.get("valid"), patient_id)
            or {key: value for key, value in row.items() if key != "rank"}
            != summary_by_config[config_id]
        ):
            raise PreflightError(f"Patient {patient_id} ranking payload is inconsistent.")
        ranked_ids.append(config_id)
    expected_ranked = [
        str(row["model_config_id"])
        for row in summaries
        if stored_candidate_valid(row["valid"], patient_id)
    ]
    if set(ranked_ids) != set(expected_ranked):
        raise PreflightError(f"Patient {patient_id} valid-candidate coverage is invalid.")
    remaining = [
        row.copy()
        for row in summaries
        if stored_candidate_valid(row["valid"], patient_id)
    ]
    expected_ranking_order: list[str] = []
    while remaining:
        minimum = min(float(row["pooled_oof_rmse"]) for row in remaining)
        tied = [
            row
            for row in remaining
            if abs(float(row["pooled_oof_rmse"]) - minimum) < 1e-12
        ]
        winner_row = min(tied, key=lambda row: int(row["n_components"]))
        expected_ranking_order.append(str(winner_row["model_config_id"]))
        remaining.remove(winner_row)
    if ranked_ids != expected_ranking_order:
        raise PreflightError(
            f"Patient {patient_id} stored ranking differs from the frozen strict rule."
        )
    winner = ranking[0]
    selected_config = str(winner["model_config_id"])
    selected_components = native_int(
        winner["n_components"], "ranking.selected_n_components"
    )
    if (
        selection.get("candidate_validity_summary") != summaries
        or selection.get("selection_ranking_hash") != ranking_hash
        or selection.get("selected_model_config_id") != selected_config
        or selection.get("selected_n_components") != selected_components
        or candidate_summary.get("selected_model_config_id") != selected_config
        or candidate_summary.get("selected_n_components") != selected_components
        or selection.get("selected_oof_rmse") != winner.get("pooled_oof_rmse")
        or selection.get("selected_oof_mae") != winner.get("pooled_oof_mae")
        or candidate_summary.get("selected_oof_rmse")
        != winner.get("pooled_oof_rmse")
        or candidate_summary.get("selected_oof_mae") != winner.get("pooled_oof_mae")
    ):
        raise PreflightError(f"Patient {patient_id} selected winner cross-links are invalid.")
    return selected_config, selected_components


def validate_patient(
    patient_id: int, inner: pd.DataFrame, temporal: pd.DataFrame
) -> tuple[dict[str, Any], dict[str, Any], frozenset[tuple[str, int, int, int]]]:
    patient_runtime = RUNTIME_ROOT / f"patient_{patient_id:02d}"
    runtime_inventory(patient_runtime)
    lock_path = patient_runtime / "patient_prediction_lock.sha256"
    if lock_path.is_symlink() or not lock_path.is_file():
        raise PreflightError(f"Patient {patient_id} prediction lock is missing.")
    lock_sha = sha256(lock_path)
    if patient_id == 1 and lock_sha != RECOVERY_AUTHORITIES[
        "05_modeling/phase_c_patient_specific_temporal/runtime/patient_01/patient_prediction_lock.sha256"
    ]:
        raise PreflightError("Recovered Patient 1 prediction-lock hash is invalid.")
    entries = read_prediction_lock(lock_path)
    internal_members = expected_internal_lock_members(patient_runtime)
    external_members = expected_external_lock_members(patient_id)
    if set(entries) != internal_members | set(external_members):
        raise PreflightError(f"Patient {patient_id} prediction-lock member set is invalid.")
    for relative, digest in external_members.items():
        if entries.get(relative) != digest:
            raise PreflightError(
                f"Patient {patient_id} external authority differs in prediction lock: {relative}"
            )
    expected_member_count = 114 if patient_id == 1 else 121
    if len(entries) != expected_member_count or len(internal_members) != 87:
        raise PreflightError(f"Patient {patient_id} prediction-lock count is invalid.")

    calibration_keys, validation_keys, calibration_days, validation_days = (
        expected_patient_sets(inner, temporal, patient_id)
    )
    run_manifest = json_load(patient_runtime / "patient_run_manifest.json")
    candidate_summary_path = patient_runtime / "candidate_summary.json"
    candidate_summary = json_load(candidate_summary_path)
    selection_path = patient_runtime / "patient_selection_lock.json"
    selection = json_load(selection_path)
    intent = json_load(patient_runtime / "final_refit_intent.json")
    refit_path = patient_runtime / "final_refit_audit.json"
    refit = json_load(refit_path)
    checkpoint = json_load(patient_runtime / "checkpoint_state.json")
    prediction_path = patient_runtime / "final_predictions_unreferenced.csv"
    validate_run_manifest(run_manifest, patient_id)

    if set(candidate_summary) != CANDIDATE_SUMMARY_FIELDS:
        raise PreflightError(f"Patient {patient_id} candidate-summary schema is invalid.")
    if set(selection) != SELECTION_LOCK_FIELDS:
        raise PreflightError(f"Patient {patient_id} selection-lock schema is invalid.")
    if set(intent) != REFIT_INTENT_FIELDS:
        raise PreflightError(f"Patient {patient_id} refit-intent schema is invalid.")
    if set(refit) != REFIT_AUDIT_FIELDS:
        raise PreflightError(f"Patient {patient_id} final-refit schema is invalid.")
    if set(checkpoint) != CHECKPOINT_FIELDS:
        raise PreflightError(f"Patient {patient_id} checkpoint schema is invalid.")

    selected_config, selected_components = validate_stored_selection_evidence(
        patient_id, candidate_summary, selection, calibration_keys
    )
    expected_engine = (
        RECOVERY_AUTHORITIES["08_code/31_run_phase_c_patient_specific_temporal.py"]
        if patient_id == 1
        else V2_AUTHORITIES["08_code/33_run_phase_c_patient_specific_temporal_v2.py"]
    )
    if (
        selection.get("schema_version") != "1.0"
        or selection.get("artifact_type") != "PHASE_C_PATIENT_SELECTION_LOCK"
        or selection.get("required_label") != LABEL
        or native_int(selection.get("patient_id"), "selection.patient_id")
        != patient_id
        or selected_config not in CONFIG_TO_COMPONENTS
        or CONFIG_TO_COMPONENTS[selected_config] != selected_components
        or selection.get("candidate_summary_sha256") != sha256(candidate_summary_path)
        or native_int(
            selection.get("calibration_spectrum_count"),
            "selection.calibration_spectrum_count",
        )
        != len(calibration_keys)
        or selection.get("calibration_identity_hash")
        != canonical_identity_hash(calibration_keys)
        or selection.get("protocol_sha256")
        != ORIGINAL_AUTHORITIES[
            "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"
        ]
        or selection.get("preprocessing_adapter_sha256")
        != ORIGINAL_AUTHORITIES["08_code/phase_c_preprocessing_adapter.py"]
        or selection.get("model_adapter_sha256")
        != ORIGINAL_AUTHORITIES["08_code/phase_c_model_adapter.py"]
        or selection.get("engine_sha256") != expected_engine
        or native_bool(
            selection.get("final_validation_reference_loaded"),
            "selection.final_validation_reference_loaded",
        )
        is not False
        or native_bool(
            selection.get("final_validation_metric_calculated"),
            "selection.final_validation_metric_calculated",
        )
        is not False
    ):
        raise PreflightError(f"Patient {patient_id} selection lock is inconsistent.")
    selection_sha = sha256(selection_path)

    if (
        intent.get("schema_version") != "1.0"
        or intent.get("artifact_type") != "PHASE_C_FINAL_REFIT_INTENT"
        or native_int(intent.get("patient_id"), "intent.patient_id") != patient_id
        or intent.get("selected_model_config_id") != selected_config
        or intent.get("selected_n_components") != selected_components
        or intent.get("selection_lock_sha256") != selection_sha
        or intent.get("intent_boundary") != "NO_AUTOMATIC_RETRY_AFTER_THIS_COMMIT"
    ):
        raise PreflightError(f"Patient {patient_id} final-refit intent is inconsistent.")

    preprocessing_state = require_sha256(
        refit.get("preprocessing_bound_state_hash"),
        "refit.preprocessing_bound_state_hash",
    )
    model_state = require_sha256(
        refit.get("model_bound_state_hash"), "refit.model_bound_state_hash"
    )
    prediction_sha = sha256(prediction_path)
    refit_sha = sha256(refit_path)
    if (
        refit.get("schema_version") != "1.0"
        or refit.get("artifact_type") != "PHASE_C_FINAL_REFIT_AUDIT"
        or refit.get("required_label") != LABEL
        or refit.get("status") != "PASS"
        or native_int(refit.get("patient_id"), "refit.patient_id") != patient_id
        or refit.get("selected_model_config_id") != selected_config
        or refit.get("selected_n_components") != selected_components
        or refit.get("selection_lock_sha256") != selection_sha
        or native_int(
            refit.get("calibration_spectrum_count"),
            "refit.calibration_spectrum_count",
        )
        != len(calibration_keys)
        or native_int(
            refit.get("validation_spectrum_count"),
            "refit.validation_spectrum_count",
        )
        != len(validation_keys)
        or refit.get("validation_identity_hash")
        != canonical_identity_hash(validation_keys)
        or refit.get("prediction_file_sha256") != prediction_sha
        or native_bool(
            refit.get("final_validation_reference_loaded"),
            "refit.final_validation_reference_loaded",
        )
        is not False
        or native_bool(
            refit.get("final_validation_performance_calculated"),
            "refit.final_validation_performance_calculated",
        )
        is not False
        or native_bool(refit.get("fallback_used"), "refit.fallback_used") is not False
        or native_int(refit.get("refit_attempt_count"), "refit.refit_attempt_count")
        != 1
    ):
        raise PreflightError(f"Patient {patient_id} final-refit audit is invalid.")

    if (
        checkpoint.get("schema_version") != "1.0"
        or checkpoint.get("status") != "COMPLETE_AND_LOCKED"
        or native_int(checkpoint.get("patient_id"), "checkpoint.patient_id")
        != patient_id
        or checkpoint.get("selected_model_config_id") != selected_config
        or checkpoint.get("selected_n_components") != selected_components
        or checkpoint.get("selection_lock_sha256") != selection_sha
        or checkpoint.get("prediction_file_sha256") != prediction_sha
        or checkpoint.get("refit_audit_sha256") != refit_sha
        or native_int(checkpoint.get("prediction_count"), "checkpoint.prediction_count")
        != len(validation_keys)
        or checkpoint.get("lock_commit_marker") != "patient_prediction_lock.sha256"
        or native_bool(checkpoint.get("lock_written_last"), "checkpoint.lock_written_last")
        is not True
        or native_bool(
            checkpoint.get("final_validation_reference_loaded"),
            "checkpoint.final_validation_reference_loaded",
        )
        is not False
        or native_bool(
            checkpoint.get("final_validation_performance_calculated"),
            "checkpoint.final_validation_performance_calculated",
        )
        is not False
    ):
        raise PreflightError(f"Patient {patient_id} checkpoint is invalid.")

    latest_runtime_member_mtime = max(
        path.stat().st_mtime_ns
        for path in patient_runtime.rglob("*")
        if path.is_file() and path != lock_path
    )
    if lock_path.stat().st_mtime_ns < latest_runtime_member_mtime:
        raise PreflightError(
            f"Patient {patient_id} prediction lock is not the last runtime mutation."
        )

    frame, prediction_values = validate_prediction_frame(
        prediction_path,
        patient_id,
        validation_keys,
        selection_sha,
        selected_config,
        selected_components,
        preprocessing_state,
        model_state,
    )
    if (
        len(frame) != checkpoint["prediction_count"]
        or hash_array(prediction_values) != refit.get("prediction_vector_hash")
    ):
        raise PreflightError(f"Patient {patient_id} prediction hash/count is invalid.")
    if read_prediction_lock(lock_path) != entries:
        raise PreflightError(f"Patient {patient_id} prediction lock changed during audit.")

    manifest_row = {
        "patient_id": patient_id,
        "status": "COMPLETE_AND_LOCKED",
        "prediction_count": len(frame),
        "selected_model_config_id": selected_config,
        "selected_n_components": selected_components,
        "calibration_spectrum_count": len(calibration_keys),
        "calibration_day_count": len(calibration_days),
        "validation_day_count": len(validation_days),
        "calibration_validation_days_disjoint": True,
        "prediction_lock_member_count": len(entries),
        "prediction_lock_sha256": lock_sha,
        "selection_lock_sha256": selection_sha,
        "prediction_file_sha256": prediction_sha,
        "final_refit_audit_sha256": refit_sha,
        "preprocessing_bound_state_hash": preprocessing_state,
        "model_bound_state_hash": model_state,
        "final_validation_reference_loaded": False,
        "final_validation_performance_calculated": False,
        "fallback_used": False,
        "refit_attempt_count": 1,
        "lock_written_last": True,
    }
    detail = {
        "patient_id": patient_id,
        "runtime_directory": project_relative(PROJECT_ROOT, patient_runtime),
        "runtime_files": 88,
        "runtime_directories": 9,
        "inner_bundles": 80,
        "checkpoint_complete_and_locked": True,
        "prediction_lock_integrity_valid": True,
        "prediction_lock_member_count": len(entries),
        "runtime_members_covered_by_lock": 87,
        "external_authority_members": len(external_members),
        "external_authority_hashes_valid": True,
        "prediction_schema_exact": True,
        "prediction_count": len(frame),
        "prediction_identity_membership_exact": True,
        "prediction_identities_unique": True,
        "predictions_finite": True,
        "selected_model_and_components_crosslinked": True,
        "selection_lock_hash_crosslinked": True,
        "fitted_state_hashes_crosslinked": True,
        "final_refit_status": "PASS",
        "fallback_used": False,
        "refit_attempt_count": 1,
        "final_validation_reference_loaded": False,
        "final_validation_performance_calculated": False,
        "calibration_validation_days_disjoint": True,
        "lock_written_last_according_to_checkpoint": True,
    }
    return manifest_row, detail, validation_keys


def verify_script_safety() -> tuple[dict[str, Any], str]:
    raw = SCRIPT_PATH.read_bytes()
    script_hash = hashlib.sha256(raw).hexdigest()
    try:
        source = raw.decode("utf-8")
        tree = ast.parse(source, filename=str(SCRIPT_PATH))
    except (UnicodeDecodeError, SyntaxError) as exc:
        raise PreflightError("Script 34 source cannot be audited.") from exc
    forbidden_import_roots = {
        "sklearn",
        "scipy",
        "raman_preprocessing",
        "raman_models",
        "phase_c_preprocessing_adapter",
        "phase_c_model_adapter",
        "importlib",
        "subprocess",
    }
    forbidden_call_names = {
        "fit",
        "transform",
        "predict",
        "load_calibration_target_binding",
        "load_heldout_calibration_references_after_prediction",
        "mean",
        "sqrt",
        "corrcoef",
        "polyfit",
        "spearmanr",
        "pearsonr",
        "r2_score",
        "mean_absolute_error",
        "mean_squared_error",
        "eval",
        "exec",
        "getattr",
        "setattr",
        "__import__",
    }
    imports: set[str] = set()
    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    if "main" not in functions or "run_preflight" not in functions:
        raise PreflightError("Script 34 preflight entry points are missing.")
    graph: dict[str, set[str]] = {name: set() for name in functions}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module.split(".")[0])
    for name, function in functions.items():
        for node in ast.walk(function):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in functions
            ):
                graph[name].add(node.func.id)
    reachable: set[str] = set()
    pending = ["main"]
    while pending:
        name = pending.pop()
        if name in reachable:
            continue
        reachable.add(name)
        pending.extend(sorted(graph[name] - reachable))
    if imports & forbidden_import_roots:
        raise PreflightError("Script 34 imports a prohibited execution/statistics module.")
    reachable_calls: set[str] = set()
    read_csv_sites: list[tuple[str, ast.Call]] = []
    for name in reachable:
        for node in ast.walk(functions[name]):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                reachable_calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                reachable_calls.add(node.func.attr)
                if node.func.attr == "read_csv":
                    read_csv_sites.append((name, node))
    if reachable_calls & forbidden_call_names:
        raise PreflightError(
            "Script 34 preflight reaches a prohibited execution/statistics call: "
            f"{sorted(reachable_calls & forbidden_call_names)}"
        )
    if len(read_csv_sites) != 3 or {
        name for name, _ in read_csv_sites
    } != {"load_structural_manifests", "validate_prediction_frame"}:
        raise PreflightError("Script 34 has an ungoverned CSV read site.")
    for name, call in read_csv_sites:
        keyword_names = {keyword.arg for keyword in call.keywords}
        if name == "load_structural_manifests" and "usecols" not in keyword_names:
            raise PreflightError("Structural manifest parsing lacks parser-level usecols.")
        if name == "validate_prediction_frame" and "usecols" in keyword_names:
            raise PreflightError("Reference-free prediction parser unexpectedly subsets schema.")
    structural_source = ast.get_source_segment(
        source, functions["load_structural_manifests"]
    ) or ""
    if (
        "usecols=list(INNER_SCHEMA)" not in structural_source
        or "usecols=list(TEMPORAL_SAFE_COLUMNS)" not in structural_source
    ):
        raise PreflightError("Structural manifest safe-column contract is absent.")
    if "glucose" + "_mmol_L" in source:
        raise PreflightError("Script 34 source names a target-value column.")
    if "01_raw_extracted/metadata" + ".csv" not in source:
        raise PreflightError("Script 34 does not pin metadata as an opaque authority.")
    prohibited_source_tokens = (
        "np." + "mean(",
        "np." + "sqrt(",
        "math." + "sqrt(",
        "np." + "corrcoef(",
        "residual" + " =",
        "reference" + "_values",
        "y_" + "true",
        "y" + "ref",
    )
    if any(token in source for token in prohibited_source_tokens):
        raise PreflightError("Script 34 source contains a prohibited metric/target operation.")
    return {
        "project_modules_imported": False,
        "fit_transform_predict_calls_present": False,
        "target_column_named": False,
        "performance_reduction_calls_present": False,
        "reachable_function_count": len(reachable),
        "reachable_read_csv_calls": len(read_csv_sites),
        "reachable_read_csv_functions": sorted({name for name, _ in read_csv_sites}),
        "dynamic_dispatch_calls_present": False,
        "metadata_access_mode": "SHA256_BYTES_ONLY",
        "structural_manifest_access_mode": "PARSER_LEVEL_SAFE_USECOLS",
    }, script_hash


def validate_runtime_root() -> tuple[list[int], list[str], list[str]]:
    if RUNTIME_ROOT.is_symlink() or not RUNTIME_ROOT.is_dir():
        raise PreflightError("Phase C runtime root is missing or unsafe.")
    actual_names: set[str] = set()
    unexpected_entries: list[str] = []
    for path in sorted(RUNTIME_ROOT.iterdir()):
        if path.is_symlink() or not path.is_dir():
            unexpected_entries.append(path.name)
        else:
            actual_names.add(path.name)
    expected_names = {f"patient_{patient_id:02d}" for patient_id in ELIGIBLE_PATIENT_IDS}
    missing = sorted(expected_names - actual_names)
    unexpected = sorted((actual_names - expected_names) | set(unexpected_entries))
    if missing or unexpected:
        raise PreflightError(
            f"Runtime cohort is not exact; missing={missing}, unexpected={unexpected}."
        )
    if any(f"patient_{patient_id:02d}" in actual_names for patient_id in INELIGIBLE_PATIENT_IDS):
        raise PreflightError("Ineligible patient runtime is present.")
    return list(ELIGIBLE_PATIENT_IDS), missing, unexpected


def check_rows() -> list[dict[str, Any]]:
    return [
        {"id": name, "status": "PASS"}
        for name in CHECK_NAMES
    ]


def render_manifest(rows: list[dict[str, Any]]) -> bytes:
    import io

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(MANIFEST_SCHEMA), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row[key] for key in MANIFEST_SCHEMA})
    return buffer.getvalue().encode("utf-8")


def render_markdown(report: dict[str, Any]) -> bytes:
    lines = [
        "# Phase C Final Evaluation Preflight",
        "",
        f"**Status:** {report['status']}",
        "",
        LABEL,
        "",
        "## Cohort",
        "",
        f"- Eligible patients: {report['cohort']['eligible_patient_count']}",
        f"- Complete and locked: {report['cohort']['completed_and_locked_count']}",
        f"- Total reference-free predictions: {report['cohort']['total_prediction_count']}",
        f"- Missing patients: {report['cohort']['missing_patients'] or 'None'}",
        f"- Unexpected patients: {report['cohort']['unexpected_patients'] or 'None'}",
        "",
        "## Safety boundary",
        "",
        "- Final-validation reference accessed: False",
        "- Phase C performance calculated: False",
        "- Patient runtime files modified: False",
        "- Prediction files were inspected only for schema, identity, count, and finiteness.",
        "- Target-bearing data values were not parsed or loaded.",
        "",
        "## Patient commits",
        "",
        "| Patient | Status | Predictions | Selected model | Components | Lock members |",
        "|---:|---|---:|---|---:|---:|",
    ]
    for row in report["patients"]:
        lines.append(
            f"| {row['patient_id']} | {row['status']} | {row['prediction_count']} | "
            f"{row['selected_model_config_id']} | {row['selected_n_components']} | "
            f"{row['prediction_lock_member_count']} |"
        )
    lines.extend(
        [
            "",
            f"Script 34 SHA-256: `{report['governance']['script_34_sha256']}`",
            f"Existing Phase C state snapshot SHA-256: `{report['immutability']['existing_phase_c_state_snapshot_sha256']}`",
            "",
        ]
    )
    return "\n".join(lines).encode("utf-8")


def write_fsynced(path: Path, raw: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def validate_manifest_bytes(raw: bytes, expected_rows: list[dict[str, Any]]) -> None:
    text = raw.decode("utf-8")
    if "\r" in text or not text.endswith("\n"):
        raise PreflightError("Manifest CSV line endings are invalid.")
    reader = csv.DictReader(text.splitlines())
    if tuple(reader.fieldnames or ()) != MANIFEST_SCHEMA:
        raise PreflightError("Manifest CSV schema is invalid.")
    rows = list(reader)
    if len(rows) != 33:
        raise PreflightError("Manifest CSV patient count is invalid.")
    expected_serialized = [
        {
            key: "" if expected[key] is None else str(expected[key])
            for key in MANIFEST_SCHEMA
        }
        for expected in expected_rows
    ]
    if rows != expected_serialized:
        raise PreflightError("Manifest CSV does not exactly round-trip patient evidence.")


def directory_identity(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return int(stat.st_dev), int(stat.st_ino)


def owned_directory_matches(
    path: Path, identity: tuple[int, int], intended: dict[str, bytes]
) -> bool:
    if path.is_symlink() or not path.is_dir():
        return False
    try:
        if directory_identity(path) != identity:
            return False
        children = list(path.iterdir())
        if {child.name for child in children} != set(intended):
            return False
        return all(
            not child.is_symlink()
            and child.is_file()
            and child.read_bytes() == intended[child.name]
            for child in children
        )
    except OSError:
        return False


def owned_staging_is_safe_to_remove(
    path: Path, identity: tuple[int, int], intended: dict[str, bytes]
) -> bool:
    if path.is_symlink() or not path.is_dir():
        return False
    try:
        if directory_identity(path) != identity:
            return False
        for child in path.iterdir():
            if (
                child.name not in intended
                or child.is_symlink()
                or not child.is_file()
                or child.read_bytes() != intended[child.name]
            ):
                return False
        return True
    except OSError:
        return False


def publish_outputs(
    report: dict[str, Any], base_files: dict[str, str], base_directories: set[str]
) -> dict[str, str]:
    if OUTPUT_DIR.exists() or OUTPUT_DIR.is_symlink():
        raise PreflightError("Refusing to overwrite final-evaluation preflight output.")
    stale = sorted(PHASE_ROOT.glob(".final_evaluation_preflight.*.tmp"))
    if stale:
        raise PreflightError(f"Stale final-evaluation preflight staging exists: {stale}")
    staging = PHASE_ROOT / f".final_evaluation_preflight.{os.getpid()}.tmp"
    staging.mkdir()
    staging_identity = directory_identity(staging)
    published = False
    expected_names = {
        "phase_c_final_evaluation_preflight.json",
        "phase_c_final_evaluation_preflight.md",
        "phase_c_patient_commit_manifest.csv",
    }
    intended: dict[str, bytes] = {}
    try:
        csv_raw = render_manifest(report["patients"])
        validate_manifest_bytes(csv_raw, report["patients"])
        report["output_package"] = {
            "directory": OUTPUT_REL,
            "files": sorted(expected_names),
            "patient_manifest_sha256": hashlib.sha256(csv_raw).hexdigest(),
        }
        md_raw = render_markdown(report)
        report["output_package"]["markdown_sha256"] = hashlib.sha256(md_raw).hexdigest()
        json_raw = canonical_json(report)
        intended = {
            "phase_c_patient_commit_manifest.csv": csv_raw,
            "phase_c_final_evaluation_preflight.md": md_raw,
            "phase_c_final_evaluation_preflight.json": json_raw,
        }
        write_fsynced(staging / "phase_c_patient_commit_manifest.csv", csv_raw)
        write_fsynced(staging / "phase_c_final_evaluation_preflight.md", md_raw)
        write_fsynced(staging / "phase_c_final_evaluation_preflight.json", json_raw)
        if not owned_directory_matches(staging, staging_identity, intended):
            raise PreflightError("Staged output identity/inventory/bytes are invalid.")
        if (staging / "phase_c_patient_commit_manifest.csv").read_bytes() != csv_raw:
            raise PreflightError("Staged manifest bytes changed.")
        if (staging / "phase_c_final_evaluation_preflight.md").read_bytes() != md_raw:
            raise PreflightError("Staged Markdown bytes changed.")
        staged_json = (staging / "phase_c_final_evaluation_preflight.json").read_bytes()
        if staged_json != json_raw or canonical_json(json.loads(staged_json)) != json_raw:
            raise PreflightError("Staged JSON failed canonical round trip.")
        phase_files, phase_directories = snapshot_phase_state({staging.name})
        if phase_files != base_files or phase_directories != base_directories:
            raise PreflightError("Existing Phase C state changed before output publication.")
        if sha256(SCRIPT_PATH) != report["governance"]["script_34_sha256"]:
            raise PreflightError("Script 34 changed before output publication.")
        snapshot_authorities()
        os.rename(staging, OUTPUT_DIR)
        published = True
        if not owned_directory_matches(OUTPUT_DIR, staging_identity, intended):
            raise PreflightError("Published output identity/inventory/bytes are invalid.")
        output_hashes = {
            OUTPUT_JSON_REL: sha256(OUTPUT_DIR / "phase_c_final_evaluation_preflight.json"),
            OUTPUT_MD_REL: sha256(OUTPUT_DIR / "phase_c_final_evaluation_preflight.md"),
            OUTPUT_CSV_REL: sha256(OUTPUT_DIR / "phase_c_patient_commit_manifest.csv"),
        }
        if (
            output_hashes[OUTPUT_CSV_REL]
            != report["output_package"]["patient_manifest_sha256"]
            or output_hashes[OUTPUT_MD_REL]
            != report["output_package"]["markdown_sha256"]
            or (OUTPUT_DIR / "phase_c_final_evaluation_preflight.json").read_bytes()
            != json_raw
        ):
            raise PreflightError("Published output hashes/bytes are invalid.")
        phase_files_after, phase_directories_after = snapshot_phase_state({OUTPUT_DIR.name})
        if (
            phase_files_after != base_files
            or phase_directories_after != base_directories
            or sha256(SCRIPT_PATH) != report["governance"]["script_34_sha256"]
        ):
            raise PreflightError("Existing Phase C state changed after output publication.")
        snapshot_authorities()
        return output_hashes
    except BaseException:
        if published and owned_directory_matches(
            OUTPUT_DIR, staging_identity, intended
        ):
            try:
                shutil.rmtree(OUTPUT_DIR)
            except OSError:
                pass
        raise
    finally:
        if owned_staging_is_safe_to_remove(staging, staging_identity, intended):
            try:
                shutil.rmtree(staging)
            except OSError:
                pass


def build_report() -> tuple[dict[str, Any], dict[str, str], set[str]]:
    if OUTPUT_DIR.exists() or OUTPUT_DIR.is_symlink():
        raise PreflightError("Final-evaluation preflight output already exists.")
    if list(PHASE_ROOT.glob(".final_evaluation_preflight.*.tmp")):
        raise PreflightError("Stale final-evaluation preflight staging exists.")
    script_safety, script_hash = verify_script_safety()
    authority_hashes = snapshot_authorities()
    patient_01_recovery = validate_patient_01_recovery_authority()
    base_files, base_directories = snapshot_phase_state()
    patient_ids, missing, unexpected = validate_runtime_root()
    inner, temporal = load_structural_manifests()
    rows: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    global_validation_keys: set[tuple[str, int, int, int]] = set()
    for patient_id in patient_ids:
        row, detail, validation_keys = validate_patient(patient_id, inner, temporal)
        rows.append(row)
        details.append(detail)
        if global_validation_keys & set(validation_keys):
            raise PreflightError("Final prediction identities overlap across patients.")
        global_validation_keys.update(validation_keys)
    expected_global_validation = identity_keys(
        temporal.loc[temporal["benchmark_role"].eq("validation")]
    )
    total_predictions = sum(int(row["prediction_count"]) for row in rows)
    if (
        len(rows) != 33
        or total_predictions != 666
        or global_validation_keys != set(expected_global_validation)
        or len({key[0] for key in global_validation_keys}) != 666
        or len({key[1] for key in global_validation_keys}) != 666
    ):
        raise PreflightError("Global reference-free prediction coverage is invalid.")
    phase_files_after, phase_directories_after = snapshot_phase_state()
    if phase_files_after != base_files or phase_directories_after != base_directories:
        raise PreflightError("Existing Phase C state changed during validation.")
    if snapshot_authorities() != authority_hashes or sha256(SCRIPT_PATH) != script_hash:
        raise PreflightError("Governed authority changed during validation.")
    checks = check_rows()
    report = json_safe(
        {
            "schema_version": "1.0",
            "artifact_type": "PHASE_C_FINAL_EVALUATION_PREFLIGHT",
            "mode": "READ_ONLY_PREFLIGHT",
            "status": "PASS",
            "created_at_utc": utc_now(),
            "required_label": LABEL,
            "cohort": {
                "eligible_patient_ids": list(ELIGIBLE_PATIENT_IDS),
                "ineligible_patient_ids": list(INELIGIBLE_PATIENT_IDS),
                "eligible_patient_count": 33,
                "completed_and_locked_count": 33,
                "missing_patients": missing,
                "unexpected_patients": unexpected,
                "total_prediction_count": total_predictions,
                "unique_prediction_spectrum_ids": len(
                    {key[0] for key in global_validation_keys}
                ),
                "unique_prediction_source_rows": len(
                    {key[1] for key in global_validation_keys}
                ),
            },
            "governance": {
                "script_34_sha256": script_hash,
                "authority_hashes": authority_hashes,
                "script_safety": script_safety,
                "patient_01_recovery_authority": patient_01_recovery,
            },
            "data_access_boundary": {
                "final_validation_reference_accessed": False,
                "reference_rows_loaded": 0,
                "target_column_materialized": False,
                "prediction_values_accessed_for_finiteness_and_hash_only": True,
                "performance_metric_calculated": False,
            },
            "activity_counters": dict(ACTIVITY),
            "patients": rows,
            "patient_checks": details,
            "check_summary": {
                "total": len(checks),
                "passed": len(checks),
                "failed": 0,
            },
            "checks": checks,
            "immutability": {
                "existing_phase_c_files": len(base_files),
                "existing_phase_c_directories": len(base_directories),
                "existing_phase_c_state_snapshot_sha256": combined_snapshot_hash(
                    base_files
                ),
                "existing_phase_c_state_unchanged_during_validation": True,
                "existing_phase_c_state_unchanged_after_publication": True,
                "patient_runtime_files_modified": 0,
            },
        }
    )
    return report, base_files, base_directories


def print_summary(
    status: str,
    report: dict[str, Any] | None,
    output_hashes: dict[str, str] | None,
    error: str | None = None,
) -> None:
    cohort = report.get("cohort", {}) if report else {}
    script_hash = sha256(SCRIPT_PATH) if SCRIPT_PATH.is_file() else "UNAVAILABLE"
    print("PHASE C FINAL EVALUATION PREFLIGHT")
    print()
    print(f"Status: {status}")
    print(f"Eligible patient count: {cohort.get('eligible_patient_count', 33)}")
    print(f"Completed and locked count: {cohort.get('completed_and_locked_count', 'UNAVAILABLE')}")
    print(f"Total reference-free prediction count: {cohort.get('total_prediction_count', 'UNAVAILABLE')}")
    missing = cohort.get("missing_patients", "UNAVAILABLE")
    unexpected = cohort.get("unexpected_patients", "UNAVAILABLE")
    print(f"Patients missing: {missing if missing else 'NONE'}")
    print(f"Unexpected patients: {unexpected if unexpected else 'NONE'}")
    print("Final-validation reference accessed: False")
    print("Phase C performance calculated: False")
    print(f"Script 34 SHA-256: {script_hash}")
    if output_hashes:
        for relative in (OUTPUT_JSON_REL, OUTPUT_MD_REL, OUTPUT_CSV_REL):
            print(f"{Path(relative).name} SHA-256: {output_hashes[relative]}")
        print("Files created:")
        for relative in (OUTPUT_JSON_REL, OUTPUT_MD_REL, OUTPUT_CSV_REL):
            print(f"- {PROJECT_ROOT / PurePosixPath(relative)}")
        print("Existing governed runtime modified: False")
    else:
        print("Output SHA-256 values: UNAVAILABLE")
        print("Files created: NONE")
        print("Existing governed runtime modified: UNKNOWN")
    if error:
        print(f"ERROR: {error}")
    print("STOP")


def run_preflight() -> int:
    report: dict[str, Any] | None = None
    try:
        report, base_files, base_directories = build_report()
        output_hashes = publish_outputs(report, base_files, base_directories)
    except Exception as exc:
        code = exc.code if isinstance(exc, PreflightError) else "ERROR"
        print_summary("FAIL", report, None, f"{code}: {exc}")
        return 1
    print_summary("PASS", report, output_hashes)
    return 0


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Phase C final-evaluation readiness preflight."
    )
    parser.add_argument("--preflight", action="store_true", required=True)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    parse_args(argv)
    return run_preflight()


if __name__ == "__main__":
    raise SystemExit(main())
