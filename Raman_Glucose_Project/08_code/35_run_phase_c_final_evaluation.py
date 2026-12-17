from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import os
import re
import shutil
import stat
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Mapping, Sequence

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd


EXPECTED_PROJECT_ROOT = Path(
    r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project"
)
EXPECTED_PYTHON = Path(
    r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
)
SCRIPT_REL = "08_code/35_run_phase_c_final_evaluation.py"
SCRIPT_34_REL = "08_code/34_phase_c_final_evaluation_preflight.py"
PHASE_REL = "05_modeling/phase_c_patient_specific_temporal"
RUNTIME_REL = f"{PHASE_REL}/runtime"
PREFLIGHT_REL = f"{PHASE_REL}/final_evaluation_preflight"
PREFLIGHT_JSON_REL = f"{PREFLIGHT_REL}/phase_c_final_evaluation_preflight.json"
PREFLIGHT_MD_REL = f"{PREFLIGHT_REL}/phase_c_final_evaluation_preflight.md"
PATIENT_MANIFEST_REL = f"{PREFLIGHT_REL}/phase_c_patient_commit_manifest.csv"
FINAL_REL = f"{PHASE_REL}/final_evaluation"
FINAL_METRICS_REL = f"{FINAL_REL}/phase_c_final_metrics.json"
PATIENT_METRICS_REL = f"{FINAL_REL}/phase_c_patient_metrics.csv"
JOINED_PREDICTIONS_REL = (
    f"{FINAL_REL}/phase_c_final_predictions_with_reference.csv"
)
REPORT_REL = f"{FINAL_REL}/phase_c_final_evaluation_report.md"
FINAL_LOCK_REL = f"{FINAL_REL}/phase_c_final_evaluation_lock.sha256"
TEMPORAL_REL = "02_audit/original_style_candidate_split_manifest.csv"
PROTOCOL_REL = "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"
TARGET_SOURCE_REL = "01_raw_extracted/metadata.csv"

SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
PHASE_ROOT = PROJECT_ROOT / Path(*PurePosixPath(PHASE_REL).parts)
RUNTIME_ROOT = PROJECT_ROOT / Path(*PurePosixPath(RUNTIME_REL).parts)
FINAL_OUTPUT_DIR = PROJECT_ROOT / Path(*PurePosixPath(FINAL_REL).parts)

EXPECTED_SCRIPT_34_SHA256 = (
    "c8b1f5acc568f92a01abe7888adacf60ef73b7a6f8a26274c9d8b69693b28a94"
)
EXPECTED_PREFLIGHT_JSON_SHA256 = (
    "16571198f79e7497376b172217d11148f121a275fa00ff9967655914e88067d3"
)
EXPECTED_PREFLIGHT_MD_SHA256 = (
    "25ca09e297b0041bc6f6511e8722c2d9b0d281318898958377831b9565b8b2f4"
)
EXPECTED_PATIENT_MANIFEST_SHA256 = (
    "c3005d0a6f44000f4d3b07c66cd1da33239feb60204fb10f67ab7a51cae845ad"
)
EXPECTED_PROTOCOL_SHA256 = (
    "fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43"
)
EXPECTED_TEMPORAL_SHA256 = (
    "b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080"
)
EXPECTED_TARGET_SOURCE_SHA256 = (
    "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
)

LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)
ELIGIBLE_PATIENT_IDS = tuple(
    patient_id for patient_id in range(1, 36) if patient_id not in (18, 29)
)
INELIGIBLE_PATIENT_IDS = (18, 29)
EXPECTED_PATIENTS = 33
EXPECTED_PREDICTIONS = 666
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20260804
PB_RMSE_DEFINITION = "SQRT_MEAN_PATIENT_MSE"
QUANTILE_METHOD = "linear"

PLS_COMPONENTS = (2, 4, 6, 8, 10, 12, 15, 20)
PLS_CONFIG_IDS = tuple(f"PLS_N{value:02d}" for value in PLS_COMPONENTS)
CONFIG_TO_COMPONENTS = dict(zip(PLS_CONFIG_IDS, PLS_COMPONENTS, strict=True))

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
TARGET_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "glucose_mmol_L",
)
IDENTITY_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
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
PATIENT_MANIFEST_SCHEMA = (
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
PATIENT_METRIC_SCHEMA = (
    "patient_id",
    "n_validation_spectra",
    "selected_model_config_id",
    "selected_n_components",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "mean_bias_mmol_L",
)
JOINED_OUTPUT_SCHEMA = (
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "glucose_mmol_L",
    "prediction_mmol_L",
    "selected_model_config_id",
    "selected_n_components",
    "selection_lock_sha256",
    "preprocessing_bound_state_hash",
    "model_bound_state_hash",
)
FINAL_OUTPUT_NAMES = (
    "phase_c_final_metrics.json",
    "phase_c_patient_metrics.csv",
    "phase_c_final_predictions_with_reference.csv",
    "phase_c_final_evaluation_report.md",
    "phase_c_final_evaluation_lock.sha256",
)

EXPECTED_CHECK_IDS = (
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

PATIENT_01_EXCLUDED_EXTERNAL_AUTHORITIES = frozenset(
    {
        "02_audit/phase_c_execution_contract_amendment_02.md",
        "08_code/32_audit_phase_c_patient01_recovery.py",
        "06_diagnostics/phase_c_patient_01_recovery_audit.json",
        "02_audit/phase_c_patient01_recovery_hashes.sha256",
        "05_modeling/phase_c_patient_specific_temporal/runtime/patient_01/patient_prediction_lock.sha256",
        "08_code/33_run_phase_c_patient_specific_temporal_v2.py",
        "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight_v2.json",
    }
)

TARGET_ROWS_ACCESSED = 0
TARGET_SOURCE_OPENED = False
PATIENT_METRIC_RECORDS_CALCULATED = 0
HEADLINE_METRICS_CALCULATED = 0
POOLED_METRICS_CALCULATED = 0
BOOTSTRAP_REPLICATES_EXECUTED = 0
UNAUTHORIZED_METRICS_CALCULATED = 0
MODEL_FIT_TRANSFORM_SELECT_OPERATIONS = 0
PATIENT_RUNTIME_FILES_WRITTEN = 0


class PhaseCFinalEvaluationError(RuntimeError):
    pass


@dataclass(frozen=True)
class TreeSnapshot:
    directories: tuple[str, ...]
    files: tuple[tuple[str, int, str], ...]
    canonical_sha256: str


@dataclass(frozen=True)
class StructuralContext:
    preflight: dict[str, Any]
    manifest_rows: tuple[dict[str, Any], ...]
    authority_hashes: dict[str, str]
    predictions: pd.DataFrame
    validation_identities: frozenset[tuple[str, int, int, int]]
    validation_source_rows: frozenset[int]
    prediction_file_hashes: dict[str, str]
    prediction_lock_hashes: dict[str, str]
    script_sha256: str
    phase_snapshot: TreeSnapshot
    runtime_snapshot: TreeSnapshot


_CAPABILITY_TOKEN = object()


class _EvaluationCapability:
    __slots__ = ("_token", "context_digest")

    def __init__(self, token: object, context_digest: str):
        if token is not _CAPABILITY_TOKEN:
            raise PhaseCFinalEvaluationError("Evaluation capability construction denied.")
        self._token = token
        self.context_digest = context_digest


def _require_capability(capability: _EvaluationCapability) -> None:
    if (
        not isinstance(capability, _EvaluationCapability)
        or capability._token is not _CAPABILITY_TOKEN
    ):
        raise PhaseCFinalEvaluationError("A valid evaluation capability is required.")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def is_link_or_reparse(path: Path) -> bool:
    try:
        details = path.lstat()
    except OSError as exc:
        raise PhaseCFinalEvaluationError(f"Cannot stat governed path: {path}") from exc
    attributes = int(getattr(details, "st_file_attributes", 0))
    reparse_flag = int(getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
    return stat.S_ISLNK(details.st_mode) or bool(attributes & reparse_flag)


def project_path(relative: str) -> Path:
    if "\\" in relative:
        raise PhaseCFinalEvaluationError(f"Backslash is forbidden in governed relative path: {relative}")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or ".." in pure.parts or "." in pure.parts:
        raise PhaseCFinalEvaluationError(f"Unsafe governed relative path: {relative}")
    return PROJECT_ROOT / Path(*pure.parts)


def require_regular_file(relative: str) -> Path:
    path = project_path(relative)
    current = PROJECT_ROOT
    for part in PurePosixPath(relative).parts:
        current = current / part
        if not current.exists() or is_link_or_reparse(current):
            raise PhaseCFinalEvaluationError(f"Missing or unsafe governed path: {relative}")
    if not path.is_file():
        raise PhaseCFinalEvaluationError(f"Governed file is not regular: {relative}")
    return path


def require_directory(path: Path, name: str) -> Path:
    if not path.exists() or is_link_or_reparse(path) or not path.is_dir():
        raise PhaseCFinalEvaluationError(f"Missing or unsafe directory: {name}")
    return path


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PhaseCFinalEvaluationError(f"Invalid JSON: {path}") from exc
    if not isinstance(value, dict):
        raise PhaseCFinalEvaluationError(f"JSON root must be an object: {path}")
    return value


def read_csv_header(path: Path) -> tuple[str, ...]:
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            row = next(csv.reader(handle))
    except (OSError, UnicodeError, csv.Error, StopIteration) as exc:
        raise PhaseCFinalEvaluationError(f"Cannot read CSV header: {path}") from exc
    return tuple(row)


def require_native_bool(value: Any, name: str) -> bool:
    if type(value) is not bool:
        raise PhaseCFinalEvaluationError(f"{name} must be a native JSON Boolean.")
    return value


def require_native_int(value: Any, name: str) -> int:
    if type(value) is not int:
        raise PhaseCFinalEvaluationError(f"{name} must be a native JSON integer.")
    return value


def require_sha256(value: Any, name: str) -> str:
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise PhaseCFinalEvaluationError(f"{name} is not a lowercase SHA-256 digest.")
    return value


def parse_csv_int(value: str, name: str) -> int:
    if re.fullmatch(r"0|[1-9][0-9]*", value) is None:
        raise PhaseCFinalEvaluationError(f"{name} is not a canonical nonnegative integer.")
    return int(value)


def parse_csv_bool(value: str, name: str) -> bool:
    if value == "True":
        return True
    if value == "False":
        return False
    raise PhaseCFinalEvaluationError(f"{name} is not a canonical Boolean.")


def integral_series(series: pd.Series, name: str) -> pd.Series:
    numeric = pd.to_numeric(series, errors="raise")
    values = numeric.to_numpy(dtype=np.float64)
    if not np.isfinite(values).all() or not np.equal(values, np.floor(values)).all():
        raise PhaseCFinalEvaluationError(f"{name} must contain finite integers.")
    return pd.Series(values.astype(np.int64), index=series.index, name=series.name)


def identity_keys(frame: pd.DataFrame) -> frozenset[tuple[str, int, int, int]]:
    return frozenset(
        (
            str(row.spectrum_id),
            int(row.source_row),
            int(row.patient_id),
            int(row.analysis_day),
        )
        for row in frame.loc[:, list(IDENTITY_COLUMNS)].itertuples(index=False)
    )


def canonical_identity_hash(
    identities: Iterable[tuple[str, int, int, int]],
) -> str:
    lines = sorted(
        f"{spectrum_id}|{source_row}|{patient_id}|{analysis_day}"
        for spectrum_id, source_row, patient_id, analysis_day in identities
    )
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def json_numbers_are_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(json_numbers_are_finite(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(json_numbers_are_finite(item) for item in value)
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


def snapshot_tree(
    root: Path, excluded_top_level_names: frozenset[str] = frozenset()
) -> TreeSnapshot:
    require_directory(root, str(root))
    directories: list[str] = []
    files: list[tuple[str, int, str]] = []
    for current_text, directory_names, file_names in os.walk(
        root, topdown=True, followlinks=False
    ):
        current = Path(current_text)
        if is_link_or_reparse(current):
            raise PhaseCFinalEvaluationError(f"Tree contains unsafe directory: {current}")
        directory_names.sort()
        file_names.sort()
        if current == root:
            directory_names[:] = [
                name for name in directory_names if name not in excluded_top_level_names
            ]
        for name in directory_names:
            path = current / name
            if is_link_or_reparse(path) or not path.is_dir():
                raise PhaseCFinalEvaluationError(f"Tree contains unsafe directory: {path}")
            directories.append(path.relative_to(root).as_posix())
        for name in file_names:
            path = current / name
            if is_link_or_reparse(path) or not path.is_file():
                raise PhaseCFinalEvaluationError(f"Tree contains unsafe file: {path}")
            details = path.stat()
            files.append(
                (path.relative_to(root).as_posix(), int(details.st_size), sha256(path))
            )
    directories_tuple = tuple(sorted(directories))
    files_tuple = tuple(sorted(files))
    payload = json.dumps(
        {"directories": directories_tuple, "files": files_tuple},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return TreeSnapshot(
        directories=directories_tuple,
        files=files_tuple,
        canonical_sha256=hashlib.sha256(payload).hexdigest(),
    )


def expected_runtime_files() -> frozenset[str]:
    members = {
        "patient_run_manifest.json",
        "candidate_summary.json",
        "patient_selection_lock.json",
        "final_refit_intent.json",
        "final_predictions_unreferenced.csv",
        "final_refit_audit.json",
        "checkpoint_state.json",
        "patient_prediction_lock.sha256",
    }
    members.update(
        f"inner/{config_id}/block_{block:02d}.json"
        for config_id in PLS_CONFIG_IDS
        for block in range(1, 11)
    )
    return frozenset(members)


def expected_runtime_directories() -> frozenset[str]:
    return frozenset({"inner", *(f"inner/{config_id}" for config_id in PLS_CONFIG_IDS)})


def strict_sha256_sidecar(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PhaseCFinalEvaluationError(f"SHA sidecar is not ASCII: {path}") from exc
    if not text or not text.endswith("\n") or "\r" in text:
        raise PhaseCFinalEvaluationError(f"SHA sidecar line endings are invalid: {path}")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise PhaseCFinalEvaluationError(f"Malformed SHA sidecar line: {path}")
        digest, relative = match.groups()
        pure = PurePosixPath(relative)
        if (
            pure.is_absolute()
            or ".." in pure.parts
            or "." in pure.parts
            or "\\" in relative
            or previous is not None
            and relative <= previous
            or relative in entries
        ):
            raise PhaseCFinalEvaluationError(f"Unsafe or unsorted SHA member: {relative}")
        entries[relative] = digest
        previous = relative
    return entries


def verify_sidecar_members(entries: Mapping[str, str]) -> None:
    for relative, expected in entries.items():
        require_sha256(expected, f"sidecar[{relative}]")
        path = require_regular_file(relative)
        if sha256(path) != expected:
            raise PhaseCFinalEvaluationError(f"Locked member hash mismatch: {relative}")


def verify_execution_environment() -> None:
    if os.path.normcase(str(PROJECT_ROOT)) != os.path.normcase(
        str(EXPECTED_PROJECT_ROOT)
    ):
        raise PhaseCFinalEvaluationError("Script 35 is outside its governed project root.")
    expected_script = project_path(SCRIPT_REL)
    if os.path.normcase(str(SCRIPT_PATH)) != os.path.normcase(str(expected_script)):
        raise PhaseCFinalEvaluationError("Script 35 path is not the governed path.")
    if os.path.normcase(str(Path(sys.executable).resolve())) != os.path.normcase(
        str(EXPECTED_PYTHON.resolve())
    ):
        raise PhaseCFinalEvaluationError("Wrong Python interpreter for Phase C evaluation.")
    require_directory(PHASE_ROOT, PHASE_REL)
    require_directory(RUNTIME_ROOT, RUNTIME_REL)
    if FINAL_OUTPUT_DIR.exists() or FINAL_OUTPUT_DIR.is_symlink():
        raise PhaseCFinalEvaluationError(
            "Phase C final-evaluation directory already exists; overwrite refused."
        )


def verify_static_source_boundary() -> str:
    source = SCRIPT_PATH.read_bytes()
    script_sha = hashlib.sha256(source).hexdigest()
    try:
        tree = ast.parse(source, filename=str(SCRIPT_PATH))
    except SyntaxError as exc:
        raise PhaseCFinalEvaluationError("Script 35 source does not parse.") from exc
    forbidden_import_roots = {
        "sklearn",
        "scipy",
        "joblib",
        "pickle",
        "subprocess",
        "importlib",
        "raman_models",
        "raman_preprocessing",
        "phase_c_model_adapter",
        "phase_c_preprocessing_adapter",
    }
    forbidden_call_names = {
        "fit",
        "fit_transform",
        "partial_fit",
        "predict",
        "transform",
        "set_params",
        "corr",
        "corrcoef",
        "r2_score",
        "pearsonr",
        "spearmanr",
        "linregress",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] in forbidden_import_roots:
                    raise PhaseCFinalEvaluationError(
                        f"Forbidden evaluation import: {alias.name}"
                    )
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".", 1)[0] in forbidden_import_roots:
                raise PhaseCFinalEvaluationError(
                    f"Forbidden evaluation import: {node.module}"
                )
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in forbidden_call_names:
                raise PhaseCFinalEvaluationError(
                    f"Forbidden model/additional-metric call: {node.func.attr}"
                )
    return script_sha


def validate_preflight_package() -> tuple[
    dict[str, Any], tuple[dict[str, Any], ...], dict[str, str]
]:
    preflight_path = require_regular_file(PREFLIGHT_JSON_REL)
    manifest_path = require_regular_file(PATIENT_MANIFEST_REL)
    markdown_path = require_regular_file(PREFLIGHT_MD_REL)
    script_34_path = require_regular_file(SCRIPT_34_REL)
    protocol_path = require_regular_file(PROTOCOL_REL)
    if sha256(preflight_path) != EXPECTED_PREFLIGHT_JSON_SHA256:
        raise PhaseCFinalEvaluationError("Script 34 preflight JSON hash mismatch.")
    if sha256(manifest_path) != EXPECTED_PATIENT_MANIFEST_SHA256:
        raise PhaseCFinalEvaluationError("Patient commit manifest hash mismatch.")
    if sha256(markdown_path) != EXPECTED_PREFLIGHT_MD_SHA256:
        raise PhaseCFinalEvaluationError("Script 34 preflight Markdown hash mismatch.")
    if sha256(script_34_path) != EXPECTED_SCRIPT_34_SHA256:
        raise PhaseCFinalEvaluationError("Script 34 source hash mismatch.")
    if sha256(protocol_path) != EXPECTED_PROTOCOL_SHA256:
        raise PhaseCFinalEvaluationError("Frozen Phase C protocol hash mismatch.")

    expected_preflight_names = {
        PurePosixPath(PREFLIGHT_JSON_REL).name,
        PurePosixPath(PREFLIGHT_MD_REL).name,
        PurePosixPath(PATIENT_MANIFEST_REL).name,
    }
    preflight_dir = preflight_path.parent
    actual_names = set()
    for member in preflight_dir.iterdir():
        if is_link_or_reparse(member) or not member.is_file():
            raise PhaseCFinalEvaluationError("Unsafe preflight-package member.")
        actual_names.add(member.name)
    if actual_names != expected_preflight_names:
        raise PhaseCFinalEvaluationError("Preflight-package members are not exact.")

    report = read_json(preflight_path)
    if (
        report.get("schema_version") != "1.0"
        or report.get("artifact_type") != "PHASE_C_FINAL_EVALUATION_PREFLIGHT"
        or report.get("mode") != "READ_ONLY_PREFLIGHT"
        or report.get("status") != "PASS"
        or report.get("required_label") != LABEL
    ):
        raise PhaseCFinalEvaluationError("Preflight identity/status is invalid.")
    summary = report.get("check_summary")
    checks = report.get("checks")
    if (
        not isinstance(summary, dict)
        or summary != {"total": 29, "passed": 29, "failed": 0}
        or not isinstance(checks, list)
        or tuple(item.get("id") for item in checks if isinstance(item, dict))
        != EXPECTED_CHECK_IDS
        or any(item.get("status") != "PASS" for item in checks)
    ):
        raise PhaseCFinalEvaluationError("Preflight checks are not exact PASS evidence.")
    cohort = report.get("cohort")
    if (
        not isinstance(cohort, dict)
        or cohort.get("eligible_patient_ids") != list(ELIGIBLE_PATIENT_IDS)
        or cohort.get("ineligible_patient_ids") != list(INELIGIBLE_PATIENT_IDS)
        or cohort.get("eligible_patient_count") != EXPECTED_PATIENTS
        or cohort.get("completed_and_locked_count") != EXPECTED_PATIENTS
        or cohort.get("total_prediction_count") != EXPECTED_PREDICTIONS
        or cohort.get("unique_prediction_spectrum_ids") != EXPECTED_PREDICTIONS
        or cohort.get("unique_prediction_source_rows") != EXPECTED_PREDICTIONS
        or cohort.get("missing_patients") != []
        or cohort.get("unexpected_patients") != []
    ):
        raise PhaseCFinalEvaluationError("Preflight cohort contract is invalid.")
    access = report.get("data_access_boundary")
    activity = report.get("activity_counters")
    if (
        not isinstance(access, dict)
        or access.get("final_validation_reference_accessed") is not False
        or access.get("reference_rows_loaded") != 0
        or access.get("target_column_materialized") is not False
        or access.get("performance_metric_calculated") is not False
        or not isinstance(activity, dict)
        or activity.get("final_validation_reference_rows_loaded") != 0
        or activity.get("phase_c_performance_calculations") != 0
        or activity.get("patient_runtime_files_written") != 0
    ):
        raise PhaseCFinalEvaluationError("Preflight data-access boundary is invalid.")
    immutability = report.get("immutability")
    if (
        not isinstance(immutability, dict)
        or immutability.get("existing_phase_c_state_unchanged_during_validation")
        is not True
        or immutability.get("existing_phase_c_state_unchanged_after_publication")
        is not True
        or immutability.get("patient_runtime_files_modified") != 0
    ):
        raise PhaseCFinalEvaluationError("Preflight immutability evidence is invalid.")
    output_package = report.get("output_package")
    if (
        not isinstance(output_package, dict)
        or output_package.get("patient_manifest_sha256")
        != EXPECTED_PATIENT_MANIFEST_SHA256
        or output_package.get("markdown_sha256") != EXPECTED_PREFLIGHT_MD_SHA256
    ):
        raise PhaseCFinalEvaluationError("Preflight output-package hashes are invalid.")
    governance = report.get("governance")
    if (
        not isinstance(governance, dict)
        or governance.get("script_34_sha256") != EXPECTED_SCRIPT_34_SHA256
    ):
        raise PhaseCFinalEvaluationError("Preflight governance binding is invalid.")
    authority_hashes = governance.get("authority_hashes")
    if not isinstance(authority_hashes, dict) or len(authority_hashes) != 34:
        raise PhaseCFinalEvaluationError("Preflight authority closure is invalid.")
    normalized_authorities: dict[str, str] = {}
    for relative, digest in authority_hashes.items():
        if type(relative) is not str:
            raise PhaseCFinalEvaluationError("Authority path is not a string.")
        normalized_authorities[relative] = require_sha256(
            digest, f"authority_hashes[{relative}]"
        )
    if (
        normalized_authorities.get(PROTOCOL_REL) != EXPECTED_PROTOCOL_SHA256
        or normalized_authorities.get(TEMPORAL_REL) != EXPECTED_TEMPORAL_SHA256
        or normalized_authorities.get(TARGET_SOURCE_REL)
        != EXPECTED_TARGET_SOURCE_SHA256
    ):
        raise PhaseCFinalEvaluationError("Core Phase C authority hashes are invalid.")

    raw_manifest = manifest_path.read_bytes()
    try:
        manifest_text = raw_manifest.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PhaseCFinalEvaluationError("Patient manifest is not UTF-8.") from exc
    if not manifest_text.endswith("\n") or "\r" in manifest_text:
        raise PhaseCFinalEvaluationError("Patient manifest line endings are invalid.")
    reader = csv.DictReader(io.StringIO(manifest_text, newline=""))
    if tuple(reader.fieldnames or ()) != PATIENT_MANIFEST_SCHEMA:
        raise PhaseCFinalEvaluationError("Patient manifest schema is invalid.")
    manifest_rows: list[dict[str, Any]] = []
    for source in reader:
        patient_id = parse_csv_int(source["patient_id"], "manifest.patient_id")
        row: dict[str, Any] = {
            "patient_id": patient_id,
            "status": source["status"],
            "prediction_count": parse_csv_int(
                source["prediction_count"], "manifest.prediction_count"
            ),
            "selected_model_config_id": source["selected_model_config_id"],
            "selected_n_components": parse_csv_int(
                source["selected_n_components"], "manifest.selected_n_components"
            ),
            "calibration_spectrum_count": parse_csv_int(
                source["calibration_spectrum_count"],
                "manifest.calibration_spectrum_count",
            ),
            "calibration_day_count": parse_csv_int(
                source["calibration_day_count"], "manifest.calibration_day_count"
            ),
            "validation_day_count": parse_csv_int(
                source["validation_day_count"], "manifest.validation_day_count"
            ),
            "calibration_validation_days_disjoint": parse_csv_bool(
                source["calibration_validation_days_disjoint"],
                "manifest.calibration_validation_days_disjoint",
            ),
            "prediction_lock_member_count": parse_csv_int(
                source["prediction_lock_member_count"],
                "manifest.prediction_lock_member_count",
            ),
            "prediction_lock_sha256": require_sha256(
                source["prediction_lock_sha256"], "manifest.prediction_lock_sha256"
            ),
            "selection_lock_sha256": require_sha256(
                source["selection_lock_sha256"], "manifest.selection_lock_sha256"
            ),
            "prediction_file_sha256": require_sha256(
                source["prediction_file_sha256"], "manifest.prediction_file_sha256"
            ),
            "final_refit_audit_sha256": require_sha256(
                source["final_refit_audit_sha256"],
                "manifest.final_refit_audit_sha256",
            ),
            "preprocessing_bound_state_hash": require_sha256(
                source["preprocessing_bound_state_hash"],
                "manifest.preprocessing_bound_state_hash",
            ),
            "model_bound_state_hash": require_sha256(
                source["model_bound_state_hash"], "manifest.model_bound_state_hash"
            ),
            "final_validation_reference_loaded": parse_csv_bool(
                source["final_validation_reference_loaded"],
                "manifest.final_validation_reference_loaded",
            ),
            "final_validation_performance_calculated": parse_csv_bool(
                source["final_validation_performance_calculated"],
                "manifest.final_validation_performance_calculated",
            ),
            "fallback_used": parse_csv_bool(
                source["fallback_used"], "manifest.fallback_used"
            ),
            "refit_attempt_count": parse_csv_int(
                source["refit_attempt_count"], "manifest.refit_attempt_count"
            ),
            "lock_written_last": parse_csv_bool(
                source["lock_written_last"], "manifest.lock_written_last"
            ),
        }
        manifest_rows.append(row)
    if (
        tuple(row["patient_id"] for row in manifest_rows) != ELIGIBLE_PATIENT_IDS
        or len(manifest_rows) != EXPECTED_PATIENTS
        or sum(row["prediction_count"] for row in manifest_rows)
        != EXPECTED_PREDICTIONS
    ):
        raise PhaseCFinalEvaluationError("Patient manifest cohort is invalid.")
    for row in manifest_rows:
        patient_id = row["patient_id"]
        config_id = row["selected_model_config_id"]
        if (
            row["status"] != "COMPLETE_AND_LOCKED"
            or config_id not in CONFIG_TO_COMPONENTS
            or row["selected_n_components"] != CONFIG_TO_COMPONENTS[config_id]
            or row["calibration_day_count"] != 25
            or row["validation_day_count"] != 5
            or row["calibration_validation_days_disjoint"] is not True
            or row["prediction_lock_member_count"] != (114 if patient_id == 1 else 121)
            or row["final_validation_reference_loaded"] is not False
            or row["final_validation_performance_calculated"] is not False
            or row["fallback_used"] is not False
            or row["refit_attempt_count"] != 1
            or row["lock_written_last"] is not True
        ):
            raise PhaseCFinalEvaluationError(
                f"Patient manifest governance is invalid for patient {patient_id}."
            )
    preflight_patients = report.get("patients")
    if not isinstance(preflight_patients, list) or len(preflight_patients) != 33:
        raise PhaseCFinalEvaluationError("Preflight patient records are invalid.")
    comparison_fields = tuple(PATIENT_MANIFEST_SCHEMA)
    for row, preflight_row in zip(manifest_rows, preflight_patients, strict=True):
        if not isinstance(preflight_row, dict):
            raise PhaseCFinalEvaluationError("Preflight patient record is invalid.")
        for field in comparison_fields:
            if preflight_row.get(field) != row[field]:
                raise PhaseCFinalEvaluationError(
                    f"Preflight/manifest cross-link mismatch: patient {row['patient_id']} {field}"
                )
    return report, tuple(manifest_rows), normalized_authorities


def verify_authority_closure(authority_hashes: Mapping[str, str]) -> None:
    for relative, expected in sorted(authority_hashes.items()):
        path = require_regular_file(relative)
        if sha256(path) != expected:
            raise PhaseCFinalEvaluationError(f"Phase C authority hash mismatch: {relative}")


def load_validation_identity_authority(
    authority_hashes: Mapping[str, str],
) -> tuple[frozenset[tuple[str, int, int, int]], frozenset[int], dict[int, int]]:
    temporal_path = require_regular_file(TEMPORAL_REL)
    before = sha256(temporal_path)
    if before != authority_hashes[TEMPORAL_REL] or before != EXPECTED_TEMPORAL_SHA256:
        raise PhaseCFinalEvaluationError("Temporal identity authority hash mismatch.")
    if read_csv_header(temporal_path) != TEMPORAL_HEADER:
        raise PhaseCFinalEvaluationError("Temporal identity authority schema mismatch.")
    temporal = pd.read_csv(
        temporal_path,
        usecols=list(TEMPORAL_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(TEMPORAL_SAFE_COLUMNS)]
    if sha256(temporal_path) != before:
        raise PhaseCFinalEvaluationError("Temporal identity authority changed while read.")
    for column in ("source_row", "patient_id", "analysis_day"):
        temporal[column] = integral_series(temporal[column], f"temporal.{column}")
    if (
        len(temporal) != 4341
        or not temporal["spectrum_id"].is_unique
        or not temporal["source_row"].is_unique
        or set(temporal["source_row"].tolist()) != set(range(4341))
        or any(
            str(spectrum_id) != f"S{int(source_row) + 1:06d}"
            for spectrum_id, source_row in zip(
                temporal["spectrum_id"], temporal["source_row"], strict=True
            )
        )
        or temporal["benchmark_role"].value_counts().to_dict()
        != {
            "calibration": 3279,
            "validation": 666,
            "ineligible_insufficient_days": 231,
            "unassigned_middle": 165,
        }
    ):
        raise PhaseCFinalEvaluationError("Temporal identity authority is invalid.")
    validation = temporal.loc[temporal["benchmark_role"].eq("validation")].copy()
    eligible_text = validation["benchmark_patient_eligible"].astype(str).str.lower()
    if (
        len(validation) != EXPECTED_PREDICTIONS
        or not eligible_text.isin({"true", "1"}).all()
        or set(validation["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or validation["patient_id"].isin(INELIGIBLE_PATIENT_IDS).any()
    ):
        raise PhaseCFinalEvaluationError("Frozen validation identity cohort is invalid.")
    identities = identity_keys(validation)
    source_rows = frozenset(int(value) for value in validation["source_row"])
    counts = {
        int(patient_id): int(count)
        for patient_id, count in validation["patient_id"].value_counts().items()
    }
    if len(identities) != 666 or len(source_rows) != 666 or len(counts) != 33:
        raise PhaseCFinalEvaluationError("Frozen validation identities are not unique.")
    return identities, source_rows, counts


def validate_runtime_and_predictions(
    manifest_rows: Sequence[dict[str, Any]],
    authority_hashes: Mapping[str, str],
    validation_identities: frozenset[tuple[str, int, int, int]],
    validation_counts: Mapping[int, int],
) -> tuple[pd.DataFrame, dict[str, str], dict[str, str]]:
    expected_runtime_names = {f"patient_{patient_id:02d}" for patient_id in ELIGIBLE_PATIENT_IDS}
    actual_runtime_names: set[str] = set()
    for member in RUNTIME_ROOT.iterdir():
        if is_link_or_reparse(member) or not member.is_dir():
            raise PhaseCFinalEvaluationError(f"Unsafe runtime-root member: {member}")
        actual_runtime_names.add(member.name)
    if actual_runtime_names != expected_runtime_names:
        raise PhaseCFinalEvaluationError("Runtime patient directory inventory is not exact.")

    expected_files = expected_runtime_files()
    expected_directories = expected_runtime_directories()
    all_predictions: list[pd.DataFrame] = []
    prediction_hashes: dict[str, str] = {}
    lock_hashes: dict[str, str] = {}
    for row in manifest_rows:
        patient_id = int(row["patient_id"])
        runtime_relative = f"{RUNTIME_REL}/patient_{patient_id:02d}"
        runtime = project_path(runtime_relative)
        require_directory(runtime, runtime_relative)
        runtime_files: set[str] = set()
        runtime_directories: set[str] = set()
        for member in sorted(runtime.rglob("*")):
            if is_link_or_reparse(member):
                raise PhaseCFinalEvaluationError(f"Unsafe patient runtime member: {member}")
            relative = member.relative_to(runtime).as_posix()
            if member.is_file():
                runtime_files.add(relative)
            elif member.is_dir():
                runtime_directories.add(relative)
            else:
                raise PhaseCFinalEvaluationError(f"Unsupported runtime member: {member}")
        if runtime_files != expected_files or runtime_directories != expected_directories:
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} runtime inventory is not exact."
            )

        lock_relative = f"{runtime_relative}/patient_prediction_lock.sha256"
        lock_path = require_regular_file(lock_relative)
        lock_sha = sha256(lock_path)
        if lock_sha != row["prediction_lock_sha256"]:
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} prediction-lock hash mismatch."
            )
        lock_entries = strict_sha256_sidecar(lock_path)
        internal_members = {
            f"{runtime_relative}/{relative}"
            for relative in expected_files
            if relative != "patient_prediction_lock.sha256"
        }
        external_hashes = dict(authority_hashes)
        if patient_id == 1:
            external_hashes = {
                relative: digest
                for relative, digest in authority_hashes.items()
                if relative not in PATIENT_01_EXCLUDED_EXTERNAL_AUTHORITIES
            }
        if (
            len(internal_members) != 87
            or len(external_hashes) != (27 if patient_id == 1 else 34)
            or len(lock_entries) != (114 if patient_id == 1 else 121)
            or set(lock_entries) != internal_members | set(external_hashes)
        ):
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} prediction-lock member set is invalid."
            )
        for relative, digest in external_hashes.items():
            if lock_entries.get(relative) != digest:
                raise PhaseCFinalEvaluationError(
                    f"Patient {patient_id} external authority lock mismatch: {relative}"
                )
        verify_sidecar_members(lock_entries)

        checkpoint = read_json(require_regular_file(f"{runtime_relative}/checkpoint_state.json"))
        if (
            checkpoint.get("patient_id") != patient_id
            or checkpoint.get("status") != "COMPLETE_AND_LOCKED"
            or checkpoint.get("prediction_count") != row["prediction_count"]
            or checkpoint.get("selected_model_config_id")
            != row["selected_model_config_id"]
            or checkpoint.get("selected_n_components") != row["selected_n_components"]
            or checkpoint.get("selection_lock_sha256") != row["selection_lock_sha256"]
            or checkpoint.get("prediction_file_sha256") != row["prediction_file_sha256"]
            or checkpoint.get("refit_audit_sha256") != row["final_refit_audit_sha256"]
            or checkpoint.get("lock_commit_marker") != "patient_prediction_lock.sha256"
            or checkpoint.get("lock_written_last") is not True
            or checkpoint.get("final_validation_reference_loaded") is not False
            or checkpoint.get("final_validation_performance_calculated") is not False
        ):
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} checkpoint governance is invalid."
            )
        lock_mtime = lock_path.stat().st_mtime_ns
        newest_other = max(
            (runtime / Path(*PurePosixPath(relative).parts)).stat().st_mtime_ns
            for relative in expected_files
            if relative != "patient_prediction_lock.sha256"
        )
        if lock_mtime < newest_other:
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} prediction lock was not written last."
            )

        prediction_relative = f"{runtime_relative}/final_predictions_unreferenced.csv"
        prediction_path = require_regular_file(prediction_relative)
        prediction_sha = sha256(prediction_path)
        if (
            prediction_sha != row["prediction_file_sha256"]
            or lock_entries.get(prediction_relative) != prediction_sha
        ):
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} frozen prediction hash mismatch."
            )
        frame = pd.read_csv(
            prediction_path,
            dtype={"spectrum_id": str},
            float_precision="round_trip",
        )
        if tuple(frame.columns) != FINAL_PREDICTION_SCHEMA:
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} prediction schema mismatch."
            )
        for column in ("patient_id", "source_row", "analysis_day", "selected_n_components"):
            frame[column] = integral_series(frame[column], f"prediction.{column}")
        numeric_predictions = pd.to_numeric(
            frame["prediction_mmol_L"], errors="raise"
        ).to_numpy(dtype=np.float64)
        if (
            len(frame) != row["prediction_count"]
            or len(frame) != validation_counts[patient_id]
            or not frame["patient_id"].eq(patient_id).all()
            or not frame["spectrum_id"].is_unique
            or not frame["source_row"].is_unique
            or len(identity_keys(frame)) != len(frame)
            or not np.isfinite(numeric_predictions).all()
            or not frame["selected_model_config_id"].eq(
                row["selected_model_config_id"]
            ).all()
            or not frame["selected_n_components"].eq(
                row["selected_n_components"]
            ).all()
            or not frame["selection_lock_sha256"].eq(
                row["selection_lock_sha256"]
            ).all()
            or not frame["preprocessing_bound_state_hash"].eq(
                row["preprocessing_bound_state_hash"]
            ).all()
            or not frame["model_bound_state_hash"].eq(
                row["model_bound_state_hash"]
            ).all()
        ):
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} frozen predictions are invalid."
            )
        all_predictions.append(frame.loc[:, list(FINAL_PREDICTION_SCHEMA)].copy())
        prediction_hashes[prediction_relative] = prediction_sha
        lock_hashes[lock_relative] = lock_sha

    predictions = pd.concat(all_predictions, ignore_index=True).sort_values(
        "source_row", kind="mergesort"
    ).reset_index(drop=True)
    if (
        len(predictions) != EXPECTED_PREDICTIONS
        or predictions["spectrum_id"].nunique(dropna=False) != EXPECTED_PREDICTIONS
        or predictions["source_row"].nunique(dropna=False) != EXPECTED_PREDICTIONS
        or set(predictions["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
        or identity_keys(predictions) != validation_identities
    ):
        raise PhaseCFinalEvaluationError("Global frozen prediction coverage is invalid.")
    return predictions, prediction_hashes, lock_hashes


def build_structural_context() -> StructuralContext:
    verify_execution_environment()
    script_sha = verify_static_source_boundary()
    report, manifest_rows, authority_hashes = validate_preflight_package()
    if (
        TARGET_ROWS_ACCESSED != 0
        or TARGET_SOURCE_OPENED
        or PATIENT_METRIC_RECORDS_CALCULATED != 0
        or HEADLINE_METRICS_CALCULATED != 0
        or POOLED_METRICS_CALCULATED != 0
        or BOOTSTRAP_REPLICATES_EXECUTED != 0
        or UNAUTHORIZED_METRICS_CALCULATED != 0
        or MODEL_FIT_TRANSFORM_SELECT_OPERATIONS != 0
        or PATIENT_RUNTIME_FILES_WRITTEN != 0
    ):
        raise PhaseCFinalEvaluationError("Pre-target operation counters are not zero.")

    phase_snapshot = snapshot_tree(PHASE_ROOT)
    runtime_snapshot = snapshot_tree(RUNTIME_ROOT)
    verify_authority_closure(authority_hashes)
    validation_identities, validation_source_rows, validation_counts = (
        load_validation_identity_authority(authority_hashes)
    )
    for row in manifest_rows:
        if validation_counts.get(row["patient_id"]) != row["prediction_count"]:
            raise PhaseCFinalEvaluationError(
                f"Patient {row['patient_id']} temporal/manifest count mismatch."
            )
    predictions, prediction_hashes, lock_hashes = validate_runtime_and_predictions(
        manifest_rows, authority_hashes, validation_identities, validation_counts
    )
    if snapshot_tree(PHASE_ROOT) != phase_snapshot:
        raise PhaseCFinalEvaluationError("Phase C state changed during the pre-target gate.")
    if snapshot_tree(RUNTIME_ROOT) != runtime_snapshot:
        raise PhaseCFinalEvaluationError("Patient runtime changed during the pre-target gate.")
    return StructuralContext(
        preflight=report,
        manifest_rows=manifest_rows,
        authority_hashes=dict(authority_hashes),
        predictions=predictions,
        validation_identities=validation_identities,
        validation_source_rows=validation_source_rows,
        prediction_file_hashes=prediction_hashes,
        prediction_lock_hashes=lock_hashes,
        script_sha256=script_sha,
        phase_snapshot=phase_snapshot,
        runtime_snapshot=runtime_snapshot,
    )


def reverify_frozen_context(context: StructuralContext) -> None:
    if sha256(require_regular_file(SCRIPT_REL)) != context.script_sha256:
        raise PhaseCFinalEvaluationError("Script 35 changed during evaluation.")
    if sha256(require_regular_file(PREFLIGHT_JSON_REL)) != EXPECTED_PREFLIGHT_JSON_SHA256:
        raise PhaseCFinalEvaluationError("Preflight JSON changed during evaluation.")
    if sha256(require_regular_file(PATIENT_MANIFEST_REL)) != EXPECTED_PATIENT_MANIFEST_SHA256:
        raise PhaseCFinalEvaluationError("Patient manifest changed during evaluation.")
    if sha256(require_regular_file(SCRIPT_34_REL)) != EXPECTED_SCRIPT_34_SHA256:
        raise PhaseCFinalEvaluationError("Script 34 changed during evaluation.")
    verify_authority_closure(context.authority_hashes)
    for relative, expected in sorted(context.prediction_file_hashes.items()):
        if sha256(require_regular_file(relative)) != expected:
            raise PhaseCFinalEvaluationError(f"Prediction changed during evaluation: {relative}")
    for relative, expected in sorted(context.prediction_lock_hashes.items()):
        lock_path = require_regular_file(relative)
        if sha256(lock_path) != expected:
            raise PhaseCFinalEvaluationError(f"Prediction lock changed: {relative}")
        verify_sidecar_members(strict_sha256_sidecar(lock_path))
    if snapshot_tree(RUNTIME_ROOT) != context.runtime_snapshot:
        raise PhaseCFinalEvaluationError("Patient runtime is not byte-identical.")


def mint_evaluation_capability(context: StructuralContext) -> _EvaluationCapability:
    reverify_frozen_context(context)
    if snapshot_tree(PHASE_ROOT) != context.phase_snapshot:
        raise PhaseCFinalEvaluationError("Phase C state changed before target access.")
    if (
        TARGET_ROWS_ACCESSED != 0
        or TARGET_SOURCE_OPENED
        or PATIENT_METRIC_RECORDS_CALCULATED != 0
        or HEADLINE_METRICS_CALCULATED != 0
        or POOLED_METRICS_CALCULATED != 0
        or BOOTSTRAP_REPLICATES_EXECUTED != 0
        or UNAUTHORIZED_METRICS_CALCULATED != 0
        or MODEL_FIT_TRANSFORM_SELECT_OPERATIONS != 0
        or PATIENT_RUNTIME_FILES_WRITTEN != 0
    ):
        raise PhaseCFinalEvaluationError("Target capability boundary is contaminated.")
    payload = "|".join(
        (
            context.script_sha256,
            context.phase_snapshot.canonical_sha256,
            context.runtime_snapshot.canonical_sha256,
            canonical_identity_hash(context.validation_identities),
        )
    )
    return _EvaluationCapability(
        _CAPABILITY_TOKEN, hashlib.sha256(payload.encode("ascii")).hexdigest()
    )


def load_final_validation_references(
    capability: _EvaluationCapability, context: StructuralContext
) -> pd.DataFrame:
    global TARGET_ROWS_ACCESSED, TARGET_SOURCE_OPENED
    _require_capability(capability)
    if TARGET_ROWS_ACCESSED != 0 or TARGET_SOURCE_OPENED:
        raise PhaseCFinalEvaluationError("Target source may be opened exactly once.")
    metadata_path = require_regular_file(TARGET_SOURCE_REL)
    before = sha256(metadata_path)
    if (
        before != EXPECTED_TARGET_SOURCE_SHA256
        or before != context.authority_hashes[TARGET_SOURCE_REL]
    ):
        raise PhaseCFinalEvaluationError("Final-validation target authority hash mismatch.")
    if read_csv_header(metadata_path) != METADATA_HEADER:
        raise PhaseCFinalEvaluationError("Final-validation target authority schema mismatch.")
    authorized_rows = context.validation_source_rows
    TARGET_SOURCE_OPENED = True
    references = pd.read_csv(
        metadata_path,
        usecols=list(TARGET_COLUMNS),
        skiprows=lambda physical_row: (
            physical_row != 0 and physical_row - 1 not in authorized_rows
        ),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(TARGET_COLUMNS)]
    TARGET_ROWS_ACCESSED = int(len(references))
    if sha256(metadata_path) != before:
        raise PhaseCFinalEvaluationError("Target authority changed while being read.")
    if TARGET_ROWS_ACCESSED != EXPECTED_PREDICTIONS:
        raise PhaseCFinalEvaluationError("Exactly 666 target rows were not materialized.")
    for column in ("source_row", "patient_id", "analysis_day"):
        references[column] = integral_series(references[column], f"reference.{column}")
    if (
        not references["spectrum_id"].is_unique
        or not references["source_row"].is_unique
        or identity_keys(references) != context.validation_identities
        or set(references["source_row"].tolist()) != set(authorized_rows)
        or set(references["patient_id"].tolist()) != set(ELIGIBLE_PATIENT_IDS)
    ):
        raise PhaseCFinalEvaluationError("Reference identity coverage is not exact.")
    glucose = pd.to_numeric(references["glucose_mmol_L"], errors="raise").to_numpy(
        dtype=np.float64
    )
    if not np.isfinite(glucose).all():
        raise PhaseCFinalEvaluationError("A final-validation reference is non-finite.")
    references["glucose_mmol_L"] = glucose
    return references


def join_predictions_and_references(
    capability: _EvaluationCapability,
    context: StructuralContext,
    references: pd.DataFrame,
) -> pd.DataFrame:
    _require_capability(capability)
    joined = context.predictions.merge(
        references,
        how="outer",
        on=list(IDENTITY_COLUMNS),
        validate="one_to_one",
        indicator=True,
        sort=False,
    )
    if (
        len(joined) != EXPECTED_PREDICTIONS
        or not joined["_merge"].eq("both").all()
        or identity_keys(joined) != context.validation_identities
    ):
        raise PhaseCFinalEvaluationError(
            "Prediction/reference one-to-one identity join is incomplete."
        )
    joined = joined.drop(columns=["_merge"]).sort_values(
        "source_row", kind="mergesort"
    ).reset_index(drop=True)
    if tuple(joined.loc[:, list(JOINED_OUTPUT_SCHEMA)].columns) != JOINED_OUTPUT_SCHEMA:
        raise PhaseCFinalEvaluationError("Joined evaluation schema is invalid.")
    values = joined[["prediction_mmol_L", "glucose_mmol_L"]].to_numpy(
        dtype=np.float64
    )
    if not np.isfinite(values).all():
        raise PhaseCFinalEvaluationError("Joined prediction/reference values are non-finite.")
    return joined.loc[:, list(JOINED_OUTPUT_SCHEMA)].copy()


def calculate_frozen_metrics(
    capability: _EvaluationCapability, joined: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, float]]:
    global PATIENT_METRIC_RECORDS_CALCULATED, HEADLINE_METRICS_CALCULATED
    global POOLED_METRICS_CALCULATED
    _require_capability(capability)
    if PB_RMSE_DEFINITION != "SQRT_MEAN_PATIENT_MSE":
        raise PhaseCFinalEvaluationError("PB-RMSE definition is not frozen.")
    residual = (
        joined["prediction_mmol_L"].to_numpy(dtype=np.float64)
        - joined["glucose_mmol_L"].to_numpy(dtype=np.float64)
    )
    if not np.isfinite(residual).all():
        raise PhaseCFinalEvaluationError("A Phase C residual is non-finite.")
    working = joined.loc[
        :,
        ["patient_id", "selected_model_config_id", "selected_n_components"],
    ].copy()
    working["residual"] = residual
    rows: list[dict[str, Any]] = []
    for patient_id, group in working.groupby("patient_id", sort=True):
        configs = group["selected_model_config_id"].unique()
        components = group["selected_n_components"].unique()
        if len(configs) != 1 or len(components) != 1:
            raise PhaseCFinalEvaluationError(
                f"Patient {patient_id} selected-model evidence is not constant."
            )
        patient_residual = group["residual"].to_numpy(dtype=np.float64)
        patient_mse = float(np.mean(np.square(patient_residual)))
        rows.append(
            {
                "patient_id": int(patient_id),
                "n_validation_spectra": int(len(patient_residual)),
                "selected_model_config_id": str(configs[0]),
                "selected_n_components": int(components[0]),
                "mae_mmol_L": float(np.mean(np.abs(patient_residual))),
                "mse_mmol2_L2": patient_mse,
                "rmse_mmol_L": float(np.sqrt(patient_mse)),
                "mean_bias_mmol_L": float(np.mean(patient_residual)),
            }
        )
    patient_metrics = pd.DataFrame(rows, columns=PATIENT_METRIC_SCHEMA).sort_values(
        "patient_id", kind="mergesort"
    ).reset_index(drop=True)
    PATIENT_METRIC_RECORDS_CALCULATED = int(len(patient_metrics))
    if (
        tuple(patient_metrics["patient_id"].tolist()) != ELIGIBLE_PATIENT_IDS
        or PATIENT_METRIC_RECORDS_CALCULATED != EXPECTED_PATIENTS
        or int(patient_metrics["n_validation_spectra"].sum()) != EXPECTED_PREDICTIONS
        or not np.isfinite(
            patient_metrics[
                ["mae_mmol_L", "mse_mmol2_L2", "rmse_mmol_L", "mean_bias_mmol_L"]
            ].to_numpy(dtype=np.float64)
        ).all()
    ):
        raise PhaseCFinalEvaluationError("Per-patient metric table is invalid.")
    metrics = {
        "patient_balanced_mae_mmol_L": float(patient_metrics["mae_mmol_L"].mean()),
        "patient_balanced_rmse_mmol_L": float(
            np.sqrt(patient_metrics["mse_mmol2_L2"].mean())
        ),
        "mean_patient_bias_mmol_L": float(
            patient_metrics["mean_bias_mmol_L"].mean()
        ),
        "pooled_mae_mmol_L": float(np.mean(np.abs(residual))),
        "pooled_rmse_mmol_L": float(np.sqrt(np.mean(np.square(residual)))),
    }
    HEADLINE_METRICS_CALCULATED = 3
    POOLED_METRICS_CALCULATED = 2
    if not np.isfinite(np.asarray(list(metrics.values()), dtype=np.float64)).all():
        raise PhaseCFinalEvaluationError("An authorized Phase C metric is non-finite.")
    return patient_metrics, metrics


def run_frozen_patient_bootstrap(
    capability: _EvaluationCapability, patient_metrics: pd.DataFrame
) -> dict[str, tuple[float, float]]:
    global BOOTSTRAP_REPLICATES_EXECUTED
    _require_capability(capability)
    indexed = patient_metrics.set_index("patient_id", verify_integrity=True)
    sorted_patient_ids = np.asarray(ELIGIBLE_PATIENT_IDS, dtype=np.int64)
    if tuple(indexed.index.tolist()) != ELIGIBLE_PATIENT_IDS:
        raise PhaseCFinalEvaluationError("Bootstrap patient order is invalid.")
    values = np.empty((BOOTSTRAP_REPLICATES, 3), dtype=np.float64)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    for replicate_index in range(BOOTSTRAP_REPLICATES):
        sampled_patient_ids = rng.choice(
            sorted_patient_ids, size=EXPECTED_PATIENTS, replace=True
        )
        if len(sampled_patient_ids) != EXPECTED_PATIENTS:
            raise PhaseCFinalEvaluationError("Bootstrap draw size is invalid.")
        sampled = indexed.loc[sampled_patient_ids]
        row = np.asarray(
            [
                float(sampled["mae_mmol_L"].mean()),
                float(np.sqrt(sampled["mse_mmol2_L2"].mean())),
                float(sampled["mean_bias_mmol_L"].mean()),
            ],
            dtype=np.float64,
        )
        if not np.isfinite(row).all():
            raise PhaseCFinalEvaluationError(
                "Invalid bootstrap replicate; evaluation stopped without redraw."
            )
        values[replicate_index] = row
    BOOTSTRAP_REPLICATES_EXECUTED = BOOTSTRAP_REPLICATES
    intervals: dict[str, tuple[float, float]] = {}
    names = (
        "patient_balanced_mae_mmol_L",
        "patient_balanced_rmse_mmol_L",
        "mean_patient_bias_mmol_L",
    )
    for index, name in enumerate(names):
        limits = np.quantile(values[:, index], [0.025, 0.975], method=QUANTILE_METHOD)
        if not np.isfinite(limits).all():
            raise PhaseCFinalEvaluationError(f"Bootstrap interval is non-finite: {name}")
        intervals[name] = (float(limits[0]), float(limits[1]))
    return intervals


def metrics_document(
    capability: _EvaluationCapability,
    context: StructuralContext,
    metrics: Mapping[str, float],
    intervals: Mapping[str, tuple[float, float]],
) -> dict[str, Any]:
    _require_capability(capability)
    document: dict[str, Any] = {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_FINAL_EVALUATION_METRICS",
        "status": "PASS",
        "created_at_utc": utc_now(),
        "scientific_label": LABEL,
        "cohort": {
            "eligible_patient_ids": list(ELIGIBLE_PATIENT_IDS),
            "ineligible_patient_ids": list(INELIGIBLE_PATIENT_IDS),
            "patient_count": EXPECTED_PATIENTS,
            "final_validation_spectrum_count": EXPECTED_PREDICTIONS,
            "identity_contract": list(IDENTITY_COLUMNS),
            "identity_coverage": "666/666",
        },
        "primary_metrics": {
            "patient_balanced_mae": {
                "point_estimate_mmol_L": metrics["patient_balanced_mae_mmol_L"],
                "definition": "mean(MAE_p)",
                "ci_95_percentile_mmol_L": {
                    "lower": intervals["patient_balanced_mae_mmol_L"][0],
                    "upper": intervals["patient_balanced_mae_mmol_L"][1],
                },
            },
            "patient_balanced_rmse": {
                "point_estimate_mmol_L": metrics["patient_balanced_rmse_mmol_L"],
                "definition": "sqrt(mean(MSE_p)); not mean(RMSE_p)",
                "definition_code": PB_RMSE_DEFINITION,
                "ci_95_percentile_mmol_L": {
                    "lower": intervals["patient_balanced_rmse_mmol_L"][0],
                    "upper": intervals["patient_balanced_rmse_mmol_L"][1],
                },
            },
            "mean_patient_bias": {
                "point_estimate_mmol_L": metrics["mean_patient_bias_mmol_L"],
                "definition": "mean(Bias_p), where Bias_p=mean(prediction-reference)",
                "ci_95_percentile_mmol_L": {
                    "lower": intervals["mean_patient_bias_mmol_L"][0],
                    "upper": intervals["mean_patient_bias_mmol_L"][1],
                },
            },
        },
        "descriptive_pooled_metrics": {
            "pooled_mae_mmol_L": metrics["pooled_mae_mmol_L"],
            "pooled_rmse_mmol_L": metrics["pooled_rmse_mmol_L"],
            "confidence_intervals_authorized": False,
        },
        "bootstrap": {
            "unit": "PATIENT",
            "replicates": BOOTSTRAP_REPLICATES,
            "seed": BOOTSTRAP_SEED,
            "rng": "numpy.random.default_rng",
            "sorted_patient_ids": list(ELIGIBLE_PATIENT_IDS),
            "draws_per_replicate": EXPECTED_PATIENTS,
            "replacement": True,
            "choice_calls_per_replicate": 1,
            "one_continuing_rng_stream": True,
            "shared_patient_draws_across_metrics": True,
            "quantile_probabilities": [0.025, 0.975],
            "quantile_method": QUANTILE_METHOD,
            "invalid_replicates_discarded_or_redrawn": False,
        },
        "data_access": {
            "target_source": TARGET_SOURCE_REL,
            "target_column": "glucose_mmol_L",
            "target_source_sha256": EXPECTED_TARGET_SOURCE_SHA256,
            "target_rows_materialized": TARGET_ROWS_ACCESSED,
            "calibration_target_rows_materialized": 0,
            "join_type": "outer one-to-one on frozen composite identity",
            "duplicate_identities": 0,
            "missing_reference_identities": 0,
            "extra_reference_identities": 0,
            "reference_values_finite": True,
        },
        "governance": {
            "script_35_sha256": context.script_sha256,
            "script_34_sha256": EXPECTED_SCRIPT_34_SHA256,
            "script_34_preflight_json_sha256": EXPECTED_PREFLIGHT_JSON_SHA256,
            "script_34_preflight_markdown_sha256": EXPECTED_PREFLIGHT_MD_SHA256,
            "patient_commit_manifest_sha256": EXPECTED_PATIENT_MANIFEST_SHA256,
            "phase_c_protocol_sha256": EXPECTED_PROTOCOL_SHA256,
            "target_source_sha256": EXPECTED_TARGET_SOURCE_SHA256,
            "pre_target_phase_c_snapshot_sha256": context.phase_snapshot.canonical_sha256,
            "pre_target_runtime_snapshot_sha256": context.runtime_snapshot.canonical_sha256,
            "predictions_immutable": True,
            "patient_runtime_byte_identical": True,
            "model_refit_retrain_preprocess_tune_select_operations": 0,
            "patient_runtime_files_written": 0,
            "final_evaluation_lock_written_last": True,
        },
        "operation_counters": {
            "target_rows_accessed": TARGET_ROWS_ACCESSED,
            "patient_metric_records_calculated": PATIENT_METRIC_RECORDS_CALCULATED,
            "headline_metrics_calculated": HEADLINE_METRICS_CALCULATED,
            "pooled_metrics_calculated": POOLED_METRICS_CALCULATED,
            "bootstrap_replicates_executed": BOOTSTRAP_REPLICATES_EXECUTED,
            "unauthorized_metrics_calculated": UNAUTHORIZED_METRICS_CALCULATED,
            "model_fit_transform_select_operations": MODEL_FIT_TRANSFORM_SELECT_OPERATIONS,
            "patient_runtime_files_written": PATIENT_RUNTIME_FILES_WRITTEN,
        },
        "scope_exclusions": {
            "pooled_mean_bias_calculated": False,
            "phase_a_comparison_calculated": False,
            "phase_b_comparison_calculated": False,
            "phase_c_optimism_gap_calculated": False,
            "publication_figures_created": False,
            "additional_metrics_calculated": False,
        },
        "output_package": {
            "directory": FINAL_REL,
            "files": list(FINAL_OUTPUT_NAMES),
            "all_nonlock_output_hashes_recorded_in_lock": True,
        },
    }
    if not json_numbers_are_finite(document):
        raise PhaseCFinalEvaluationError("Metrics document contains a non-finite number.")
    return document


def markdown_report(document: Mapping[str, Any]) -> str:
    primary = document["primary_metrics"]
    pooled = document["descriptive_pooled_metrics"]
    lines = [
        "# Phase C Final Evaluation",
        "",
        f"**Status:** {document['status']}",
        "",
        f"**Scientific label:** {LABEL}",
        "",
        "## Cohort",
        "",
        f"- Eligible patients: {EXPECTED_PATIENTS}",
        f"- Final-validation spectra: {EXPECTED_PREDICTIONS}",
        "- Identity coverage: 666/666",
        "",
        "## Frozen primary metrics",
        "",
    ]
    for title, key in (
        ("Patient-balanced MAE", "patient_balanced_mae"),
        ("Patient-balanced RMSE", "patient_balanced_rmse"),
        ("Mean patient bias", "mean_patient_bias"),
    ):
        metric = primary[key]
        interval = metric["ci_95_percentile_mmol_L"]
        lines.append(
            f"- {title}: {metric['point_estimate_mmol_L']:.17g} mmol/L "
            f"(95% bootstrap CI {interval['lower']:.17g} to {interval['upper']:.17g})"
        )
    lines.extend(
        [
            "",
            "PB-RMSE is `sqrt(mean(MSE_p))`; it is not mean patient RMSE.",
            "",
            "## Descriptive pooled metrics",
            "",
            f"- Pooled MAE: {pooled['pooled_mae_mmol_L']:.17g} mmol/L",
            f"- Pooled RMSE: {pooled['pooled_rmse_mmol_L']:.17g} mmol/L",
            "",
            "No pooled mean bias, Phase A/B comparison, optimism gap, additional metric, or publication figure was calculated.",
            "",
            "## Governance",
            "",
            f"- Target source: `{TARGET_SOURCE_REL}`",
            f"- Target source SHA-256: `{EXPECTED_TARGET_SOURCE_SHA256}`",
            f"- Script 35 SHA-256: `{document['governance']['script_35_sha256']}`",
            f"- Preflight JSON SHA-256: `{EXPECTED_PREFLIGHT_JSON_SHA256}`",
            f"- Patient manifest SHA-256: `{EXPECTED_PATIENT_MANIFEST_SHA256}`",
            "- Patient runtime remained byte-identical.",
            "- The final-evaluation lock was written last.",
            "",
        ]
    )
    return "\n".join(lines)


def write_exclusive_bytes(path: Path, payload: bytes) -> str:
    with path.open("xb") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    return hashlib.sha256(payload).hexdigest()


def sidecar_bytes(entries: Mapping[str, str]) -> bytes:
    lines = [f"{entries[relative]}  {relative}" for relative in sorted(entries)]
    return ("\n".join(lines) + "\n").encode("ascii")


def directory_identity(path: Path) -> tuple[int, int]:
    details = path.stat()
    return int(details.st_dev), int(details.st_ino)


def owned_directory_matches(
    path: Path,
    expected_identity: tuple[int, int],
    expected_hashes: Mapping[str, str],
    require_exact_names: bool,
) -> bool:
    try:
        if is_link_or_reparse(path) or not path.is_dir():
            return False
        if directory_identity(path) != expected_identity:
            return False
        members = list(path.iterdir())
        if any(is_link_or_reparse(member) or not member.is_file() for member in members):
            return False
        actual_names = {member.name for member in members}
        expected_names = set(expected_hashes)
        if require_exact_names and actual_names != expected_names:
            return False
        if not require_exact_names and not actual_names.issubset(expected_names):
            return False
        return all(sha256(path / name) == expected_hashes[name] for name in actual_names)
    except (OSError, PhaseCFinalEvaluationError):
        return False


def remove_owned_directory(
    path: Path,
    expected_identity: tuple[int, int],
    expected_hashes: Mapping[str, str],
    require_exact_names: bool,
) -> None:
    if not path.exists():
        return
    if not owned_directory_matches(
        path, expected_identity, expected_hashes, require_exact_names
    ):
        raise PhaseCFinalEvaluationError(
            f"Refused to clean an unproven evaluation directory: {path}"
        )
    shutil.rmtree(path)


def validate_staged_outputs(
    staging: Path,
    patient_metrics: pd.DataFrame,
    joined: pd.DataFrame,
    document: dict[str, Any],
    lock_entries: Mapping[str, str],
) -> None:
    if set(member.name for member in staging.iterdir()) != set(FINAL_OUTPUT_NAMES):
        raise PhaseCFinalEvaluationError("Staged output member set is not exact.")
    patient_reload = pd.read_csv(
        staging / "phase_c_patient_metrics.csv", float_precision="round_trip"
    )
    joined_reload = pd.read_csv(
        staging / "phase_c_final_predictions_with_reference.csv",
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    )
    if (
        tuple(patient_reload.columns) != PATIENT_METRIC_SCHEMA
        or tuple(joined_reload.columns) != JOINED_OUTPUT_SCHEMA
        or len(patient_reload) != len(patient_metrics)
        or len(joined_reload) != len(joined)
        or read_json(staging / "phase_c_final_metrics.json") != document
        or strict_sha256_sidecar(staging / "phase_c_final_evaluation_lock.sha256")
        != dict(lock_entries)
    ):
        raise PhaseCFinalEvaluationError("Staged outputs failed semantic round trip.")
    patient_numeric = patient_reload[
        [
            "patient_id",
            "n_validation_spectra",
            "selected_n_components",
            "mae_mmol_L",
            "mse_mmol2_L2",
            "rmse_mmol_L",
            "mean_bias_mmol_L",
        ]
    ].to_numpy(dtype=np.float64)
    joined_numeric = joined_reload[
        [
            "patient_id",
            "source_row",
            "analysis_day",
            "glucose_mmol_L",
            "prediction_mmol_L",
            "selected_n_components",
        ]
    ].to_numpy(dtype=np.float64)
    if not np.isfinite(patient_numeric).all() or not np.isfinite(joined_numeric).all():
        raise PhaseCFinalEvaluationError("Staged outputs contain non-finite numbers.")
    staged_output_relatives = {
        FINAL_METRICS_REL: "phase_c_final_metrics.json",
        PATIENT_METRICS_REL: "phase_c_patient_metrics.csv",
        JOINED_PREDICTIONS_REL: "phase_c_final_predictions_with_reference.csv",
        REPORT_REL: "phase_c_final_evaluation_report.md",
    }
    for relative, expected in lock_entries.items():
        if relative in staged_output_relatives:
            member = staging / staged_output_relatives[relative]
            if is_link_or_reparse(member) or not member.is_file():
                raise PhaseCFinalEvaluationError(
                    f"Missing or unsafe staged lock member: {relative}"
                )
        else:
            member = require_regular_file(relative)
        if sha256(member) != expected:
            raise PhaseCFinalEvaluationError(
                f"Staged final-evaluation lock hash mismatch: {relative}"
            )


def publish_outputs(
    capability: _EvaluationCapability,
    context: StructuralContext,
    patient_metrics: pd.DataFrame,
    joined: pd.DataFrame,
    document: dict[str, Any],
    report_text: str,
) -> dict[str, str]:
    _require_capability(capability)
    if FINAL_OUTPUT_DIR.exists() or FINAL_OUTPUT_DIR.is_symlink():
        raise PhaseCFinalEvaluationError("Final-evaluation output overwrite refused.")
    staging = PHASE_ROOT / f".phase_c_final_evaluation.{uuid.uuid4().hex}.tmp"
    if staging.exists() or staging.is_symlink():
        raise PhaseCFinalEvaluationError("Evaluation staging collision.")
    staging.mkdir()
    staging_identity = directory_identity(staging)
    owned_hashes: dict[str, str] = {}
    published = False
    try:
        payloads = {
            "phase_c_final_metrics.json": (
                json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n"
            ).encode("utf-8"),
            "phase_c_patient_metrics.csv": patient_metrics.to_csv(
                index=False, lineterminator="\n"
            ).encode("utf-8"),
            "phase_c_final_predictions_with_reference.csv": joined.to_csv(
                index=False, lineterminator="\n"
            ).encode("utf-8"),
            "phase_c_final_evaluation_report.md": report_text.encode("utf-8"),
        }
        for name in FINAL_OUTPUT_NAMES[:-1]:
            owned_hashes[name] = write_exclusive_bytes(staging / name, payloads[name])

        lock_entries: dict[str, str] = {
            FINAL_METRICS_REL: owned_hashes["phase_c_final_metrics.json"],
            PATIENT_METRICS_REL: owned_hashes["phase_c_patient_metrics.csv"],
            JOINED_PREDICTIONS_REL: owned_hashes[
                "phase_c_final_predictions_with_reference.csv"
            ],
            REPORT_REL: owned_hashes["phase_c_final_evaluation_report.md"],
            SCRIPT_REL: context.script_sha256,
            SCRIPT_34_REL: EXPECTED_SCRIPT_34_SHA256,
            PREFLIGHT_JSON_REL: EXPECTED_PREFLIGHT_JSON_SHA256,
            PREFLIGHT_MD_REL: EXPECTED_PREFLIGHT_MD_SHA256,
            PATIENT_MANIFEST_REL: EXPECTED_PATIENT_MANIFEST_SHA256,
            PROTOCOL_REL: EXPECTED_PROTOCOL_SHA256,
            TARGET_SOURCE_REL: EXPECTED_TARGET_SOURCE_SHA256,
            **context.prediction_file_hashes,
            **context.prediction_lock_hashes,
        }
        lock_payload = sidecar_bytes(lock_entries)
        owned_hashes["phase_c_final_evaluation_lock.sha256"] = write_exclusive_bytes(
            staging / "phase_c_final_evaluation_lock.sha256", lock_payload
        )
        lock_mtime = (staging / "phase_c_final_evaluation_lock.sha256").stat().st_mtime_ns
        if any(
            (staging / name).stat().st_mtime_ns > lock_mtime
            for name in FINAL_OUTPUT_NAMES[:-1]
        ):
            raise PhaseCFinalEvaluationError("Final-evaluation lock was not written last.")
        validate_staged_outputs(staging, patient_metrics, joined, document, lock_entries)
        reverify_frozen_context(context)
        if snapshot_tree(
            PHASE_ROOT, frozenset({staging.name})
        ) != context.phase_snapshot:
            raise PhaseCFinalEvaluationError("Existing Phase C state changed pre-publication.")
        if FINAL_OUTPUT_DIR.exists() or FINAL_OUTPUT_DIR.is_symlink():
            raise PhaseCFinalEvaluationError("Final-evaluation output appeared before commit.")
        os.rename(staging, FINAL_OUTPUT_DIR)
        published = True
        if not owned_directory_matches(
            FINAL_OUTPUT_DIR, staging_identity, owned_hashes, require_exact_names=True
        ):
            raise PhaseCFinalEvaluationError("Published evaluation ownership check failed.")
        final_lock_entries = strict_sha256_sidecar(
            FINAL_OUTPUT_DIR / "phase_c_final_evaluation_lock.sha256"
        )
        if final_lock_entries != lock_entries:
            raise PhaseCFinalEvaluationError("Published final-evaluation lock changed.")
        verify_sidecar_members(final_lock_entries)
        reverify_frozen_context(context)
        if snapshot_tree(
            PHASE_ROOT, frozenset({FINAL_OUTPUT_DIR.name})
        ) != context.phase_snapshot:
            raise PhaseCFinalEvaluationError("Existing Phase C state changed post-publication.")
        if snapshot_tree(RUNTIME_ROOT) != context.runtime_snapshot:
            raise PhaseCFinalEvaluationError("Patient runtime changed after evaluation.")
        return {
            f"{FINAL_REL}/{name}": sha256(FINAL_OUTPUT_DIR / name)
            for name in FINAL_OUTPUT_NAMES
        }
    except Exception:
        cleanup_target = FINAL_OUTPUT_DIR if published else staging
        if cleanup_target.exists():
            remove_owned_directory(
                cleanup_target,
                staging_identity,
                owned_hashes,
                require_exact_names=published,
            )
        raise


def run_evaluation() -> None:
    context = build_structural_context()
    capability = mint_evaluation_capability(context)
    references = load_final_validation_references(capability, context)
    joined = join_predictions_and_references(capability, context, references)
    patient_metrics, metrics = calculate_frozen_metrics(capability, joined)
    intervals = run_frozen_patient_bootstrap(capability, patient_metrics)
    if (
        TARGET_ROWS_ACCESSED != EXPECTED_PREDICTIONS
        or not TARGET_SOURCE_OPENED
        or PATIENT_METRIC_RECORDS_CALCULATED != EXPECTED_PATIENTS
        or HEADLINE_METRICS_CALCULATED != 3
        or POOLED_METRICS_CALCULATED != 2
        or BOOTSTRAP_REPLICATES_EXECUTED != BOOTSTRAP_REPLICATES
        or UNAUTHORIZED_METRICS_CALCULATED != 0
        or MODEL_FIT_TRANSFORM_SELECT_OPERATIONS != 0
        or PATIENT_RUNTIME_FILES_WRITTEN != 0
    ):
        raise PhaseCFinalEvaluationError("Evaluation operation counters are invalid.")
    reverify_frozen_context(context)
    if snapshot_tree(PHASE_ROOT) != context.phase_snapshot:
        raise PhaseCFinalEvaluationError("Phase C state changed during evaluation.")
    document = metrics_document(capability, context, metrics, intervals)
    report = markdown_report(document)
    output_hashes = publish_outputs(
        capability, context, patient_metrics, joined, document, report
    )
    print("PHASE C FINAL EVALUATION")
    print()
    print("Status: PASS")
    print(f"Eligible patients: {EXPECTED_PATIENTS}")
    print(f"Final-validation predictions: {EXPECTED_PREDICTIONS}")
    print(f"Target rows accessed: {TARGET_ROWS_ACCESSED}")
    print(f"Patient runtime files modified: {PATIENT_RUNTIME_FILES_WRITTEN}")
    print(f"Script 35 SHA-256: {context.script_sha256}")
    for relative, digest in output_hashes.items():
        print(f"{relative} SHA-256: {digest}")
    print("STOP")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Governed Phase C final evaluation (target access occurs only with --evaluate)."
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Run the governed Phase C final evaluation.",
    )
    args = parser.parse_args(argv)
    if not args.evaluate:
        parser.error("No action selected. Use --evaluate only when separately authorized.")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    parse_args(argv)
    try:
        run_evaluation()
    except Exception as exc:
        print("PHASE C FINAL EVALUATION")
        print()
        print("Status: FAIL")
        print(f"Reason: {exc}")
        print(f"Target rows accessed before failure: {TARGET_ROWS_ACCESSED}")
        print(
            "Authorized performance calculations before failure: "
            f"{HEADLINE_METRICS_CALCULATED + POOLED_METRICS_CALCULATED}"
        )
        print("STOP")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
