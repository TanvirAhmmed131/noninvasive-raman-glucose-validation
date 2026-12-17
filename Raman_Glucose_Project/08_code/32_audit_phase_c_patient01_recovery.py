from __future__ import annotations

import ast
import copy
import csv
import hashlib
import json
import math
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Sequence


sys.dont_write_bytecode = True
for _thread_variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
):
    os.environ[_thread_variable] = "1"

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = Path(__file__).resolve()
HISTORICAL_SCRIPT_RELATIVE = "08_code/31_run_phase_c_patient_specific_temporal.py"
HISTORICAL_PREFLIGHT_RELATIVE = (
    "05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json"
)
RUNTIME_RELATIVE = (
    "05_modeling/phase_c_patient_specific_temporal/runtime/patient_01"
)
AMENDMENT_RELATIVE = "02_audit/phase_c_execution_contract_amendment_02.md"
AUDIT_RELATIVE = "06_diagnostics/phase_c_patient_01_recovery_audit.json"
SIDECAR_RELATIVE = "02_audit/phase_c_patient01_recovery_hashes.sha256"
INNER_MANIFEST_RELATIVE = "02_audit/phase_c_inner_day_block_manifest.csv"

HISTORICAL_SCRIPT_SHA256 = (
    "0245eb21d1a73adc87b491bc83eccebb98fd1148310acc5ec619b585bad4be5c"
)
HISTORICAL_PREFLIGHT_SHA256 = (
    "b3684a9f9dd2add2cb7aaffab9b22792bb280a73a5f53c305746de09849e4dbb"
)
AMENDMENT_SHA256 = (
    "2d682ff290b1182a513147a65c2293e2c799b0151af4ed1f34cf4094d7b1e003"
)
EXPECTED_SELECTION_LOCK_SHA256 = (
    "cea63bb17c6fb2771cc66d6166c470e5c5d68cc08e5a1f97854b6659da0f6477"
)
EXPECTED_PREDICTION_FILE_SHA256 = (
    "0d82cfcf73a9a091502b97d5f2984d9aa8499e60bcf94486e603f27019a92ef7"
)
EXPECTED_REFIT_AUDIT_SHA256 = (
    "974f33383629b02124b0f742391dcce51472773bd41a0f0dfcaaf21a8788e3d9"
)
EXPECTED_PREDICTION_VECTOR_SHA256 = (
    "595d198a6564719f168edfb75cc845dd474095f2f1259fb014d49bf9d4a20524"
)
EXPECTED_FINAL_IDENTITY_SHA256 = (
    "8272412a598078fb96460fd1a8f0d1443094d8a184dc914af087c999e583ebae"
)
EXPECTED_CALIBRATION_IDENTITY_SHA256 = (
    "fbfafe2190238610ef730802356a5efbb1c44bdc069d7caf155913b625637eba"
)
EXPECTED_CANDIDATE_SUMMARY_SHA256 = (
    "586af718e9ec60500f8e579037f484787e093fe2b895d05a3c0c2c07ff78ea01"
)

LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)
ACCEPTANCE_STATEMENT = (
    "Patient 1 existing runtime is accepted as an immutable completed Phase C "
    "reference-free prediction commit under Amendment 02."
)

CONFIG_COMPONENTS = (
    ("PLS_N02", 2),
    ("PLS_N04", 4),
    ("PLS_N06", 6),
    ("PLS_N08", 8),
    ("PLS_N10", 10),
    ("PLS_N12", 12),
    ("PLS_N15", 15),
    ("PLS_N20", 20),
)
CONFIG_IDS = tuple(config_id for config_id, _ in CONFIG_COMPONENTS)
COMPONENTS_BY_CONFIG = dict(CONFIG_COMPONENTS)
BLOCKS = tuple(range(1, 11))
SELECTION_TOLERANCE = 1e-12
ARCHIVAL_ABSOLUTE_TOLERANCE = 1e-12

INNER_SCHEMA = (
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "phase_c_role",
    "inner_block",
)
PREDICTION_SCHEMA = (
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
BUNDLE_FIELDS = frozenset(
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
BUNDLE_PREDICTION_FIELDS = frozenset(
    {
        "spectrum_id",
        "source_row",
        "patient_id",
        "analysis_day",
        "prediction_mmol_L",
    }
)
SUMMARY_ITEM_FIELDS = frozenset(
    {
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
)
RANK_ITEM_FIELDS = SUMMARY_ITEM_FIELDS | {"rank"}
SUMMARY_FIELDS = frozenset(
    {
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
)
SELECTION_LOCK_FIELDS = frozenset(
    {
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
)
FINAL_REFIT_FIELDS = frozenset(
    {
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
)
CHECKPOINT_FIELDS = frozenset(
    {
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
)

HEX64 = re.compile(r"[0-9a-f]{64}")
LOCK_LINE = re.compile(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)")
PROHIBITED_FINAL_COLUMN_TOKENS = (
    "reference",
    "glucose",
    "residual",
    "error",
    "mae",
    "rmse",
    "bias",
    "performance",
)

ZERO_ACTIVITY = {
    "model_fits": 0,
    "preprocessing_fits": 0,
    "new_predictions": 0,
    "final_validation_glucose_loaded": False,
    "final_validation_performance_calculated": False,
    "runtime_files_modified": 0,
}


class RecoveryAuditError(RuntimeError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RecoveryAuditError(message)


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


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def project_path(relative: str) -> Path:
    require("\\" not in relative, f"Non-POSIX governed path: {relative}")
    parts = PurePosixPath(relative).parts
    require(
        bool(parts)
        and not PurePosixPath(relative).is_absolute()
        and ".." not in parts
        and "." not in parts,
        f"Unsafe governed path: {relative}",
    )
    candidate = PROJECT_ROOT.joinpath(*parts)
    try:
        candidate.resolve().relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise RecoveryAuditError(f"Governed path escapes project root: {relative}") from exc
    return candidate


def require_regular_file(relative: str) -> Path:
    path = project_path(relative)
    require(not path.is_symlink() and path.is_file(), f"Missing or unsafe file: {relative}")
    return path


def read_json(relative: str) -> dict[str, Any]:
    path = require_regular_file(relative)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecoveryAuditError(f"Invalid governed JSON: {relative}") from exc
    require(isinstance(document, dict), f"Governed JSON is not an object: {relative}")
    return document


def is_exact_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def parse_csv_int(value: str, field: str) -> int:
    require(re.fullmatch(r"-?(0|[1-9][0-9]*)", value) is not None, f"Invalid integer {field}")
    return int(value)


def finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def json_native(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_native(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_native(item) for item in value]
    if isinstance(value, np.ndarray):
        return json_native(value.tolist())
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        value = float(value)
    if isinstance(value, float):
        require(math.isfinite(value), "Non-finite value cannot enter recovery JSON")
        return value
    require(
        isinstance(value, (str, int, bool)) or value is None,
        f"Unsupported recovery JSON type: {type(value).__name__}",
    )
    return value


def canonical_json(document: dict[str, Any]) -> bytes:
    return (
        json.dumps(json_native(document), indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def historical_canonical_json(document: dict[str, Any]) -> bytes:
    return (
        json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")


def hash_array(values: Iterable[float]) -> str:
    array = np.ascontiguousarray(np.asarray(list(values), dtype=np.float64))
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode("utf-8"))
    digest.update(str(tuple(array.shape)).encode("utf-8"))
    digest.update(array.tobytes(order="C"))
    return digest.hexdigest()


IdentityKey = tuple[str, int, int, int]


def canonical_identity_hash(keys: Iterable[IdentityKey]) -> str:
    records = sorted(
        f"{spectrum_id}|{source_row}|{patient_id}|{analysis_day}"
        for spectrum_id, source_row, patient_id, analysis_day in keys
    )
    return sha256_bytes("\n".join(records).encode("utf-8"))


def combined_snapshot_hash(snapshot: dict[str, str]) -> str:
    raw = "".join(f"{digest}  {path}\n" for path, digest in sorted(snapshot.items()))
    return sha256_bytes(raw.encode("ascii"))


def expected_runtime_files() -> set[str]:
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
        for config_id in CONFIG_IDS
        for block in BLOCKS
    )
    return files


def expected_runtime_directories() -> set[str]:
    return {"inner", *(f"inner/{config_id}" for config_id in CONFIG_IDS)}


def snapshot_runtime() -> tuple[dict[str, str], set[str]]:
    runtime = project_path(RUNTIME_RELATIVE)
    require(not runtime.is_symlink() and runtime.is_dir(), "Patient 1 runtime is missing or unsafe")
    files: dict[str, str] = {}
    directories: set[str] = set()
    for path in sorted(runtime.rglob("*")):
        require(not path.is_symlink(), f"Runtime contains a symlink: {path}")
        relative = path.relative_to(runtime).as_posix()
        if path.is_file():
            files[relative] = sha256(path)
        elif path.is_dir():
            directories.add(relative)
        else:
            raise RecoveryAuditError(f"Unsupported runtime entry: {path}")
    require(set(files) == expected_runtime_files(), "Patient 1 runtime file inventory is not exact")
    require(directories == expected_runtime_directories(), "Patient 1 runtime directory inventory is not exact")
    require(len(files) == 88 and len(directories) == 9, "Patient 1 runtime count is not 88 files / 9 directories")
    return files, directories


def extract_historical_constants(source: str) -> tuple[dict[str, str], tuple[str, ...]]:
    tree = ast.parse(source, filename=HISTORICAL_SCRIPT_RELATIVE)
    expected_hashes: dict[str, str] | None = None
    prediction_schema: tuple[str, ...] | None = None
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if target.id == "EXPECTED_HASHES":
            value = ast.literal_eval(node.value)
            require(isinstance(value, dict), "Historical EXPECTED_HASHES is not a dict")
            expected_hashes = {str(key): str(item) for key, item in value.items()}
        elif target.id == "FINAL_PREDICTION_SCHEMA":
            value = ast.literal_eval(node.value)
            prediction_schema = tuple(str(item) for item in value)
    require(expected_hashes is not None, "Historical EXPECTED_HASHES was not found")
    require(prediction_schema is not None, "Historical prediction schema was not found")
    require(
        len(expected_hashes) == 25
        and all(HEX64.fullmatch(digest) for digest in expected_hashes.values()),
        "Historical governed hash map is malformed",
    )
    return expected_hashes, prediction_schema


def verify_historical_authorities() -> dict[str, Any]:
    script = require_regular_file(HISTORICAL_SCRIPT_RELATIVE)
    preflight = require_regular_file(HISTORICAL_PREFLIGHT_RELATIVE)
    amendment = require_regular_file(AMENDMENT_RELATIVE)
    require(sha256(script) == HISTORICAL_SCRIPT_SHA256, "Historical Script 31 hash mismatch")
    require(sha256(preflight) == HISTORICAL_PREFLIGHT_SHA256, "Historical preflight hash mismatch")
    require(sha256(amendment) == AMENDMENT_SHA256, "Amendment 02 hash mismatch")
    source = script.read_text(encoding="utf-8")
    expected_hashes, historical_prediction_schema = extract_historical_constants(source)
    require(historical_prediction_schema == PREDICTION_SCHEMA, "Historical prediction schema changed")
    external_before: dict[str, str] = {}
    for relative, expected in sorted(expected_hashes.items()):
        current = sha256(require_regular_file(relative))
        require(current == expected, f"Pinned governed artifact hash mismatch: {relative}")
        external_before[relative] = current
    preflight_document = read_json(HISTORICAL_PREFLIGHT_RELATIVE)
    zero_preflight = {
        "calibration_targets_loaded": 0,
        "final_validation_glucose_loaded": False,
        "phase_c_final_refits": 0,
        "phase_c_inner_fits": 0,
        "phase_c_lv_selections": 0,
        "phase_c_oof_predictions": 0,
        "phase_c_performance_calculations": 0,
        "phase_c_validation_predictions": 0,
    }
    require(preflight_document.get("status") == "PASS", "Historical preflight is not PASS")
    require(
        preflight_document.get("script_31_sha256") == HISTORICAL_SCRIPT_SHA256,
        "Historical preflight does not bind Script 31",
    )
    require(
        preflight_document.get("governed_hashes") == expected_hashes,
        "Historical preflight governed hashes differ",
    )
    require(
        preflight_document.get("activity_counters") == zero_preflight,
        "Historical preflight activity was not zero",
    )
    require(
        preflight_document.get("check_summary") == {"total": 18, "passed": 18, "failed": 0},
        "Historical preflight check summary is not 18/18",
    )
    return {
        "source": source,
        "expected_hashes": expected_hashes,
        "external_before": external_before,
        "historical_prediction_schema": list(historical_prediction_schema),
        "preflight_status": "PASS",
        "preflight_zero_activity": True,
    }


def verify_run_manifest(expected_hashes: dict[str, str]) -> dict[str, Any]:
    relative = f"{RUNTIME_RELATIVE}/patient_run_manifest.json"
    document = read_json(relative)
    require(document.get("schema_version") == "1.0", "Run manifest schema mismatch")
    require(document.get("artifact_type") == "PHASE_C_PATIENT_RUN_MANIFEST", "Run manifest type mismatch")
    require(document.get("required_label") == LABEL, "Run manifest label mismatch")
    require(document.get("patient_id") == 1, "Run manifest patient mismatch")
    require(document.get("engine_sha256") == HISTORICAL_SCRIPT_SHA256, "Run manifest engine mismatch")
    require(document.get("preflight_sha256") == HISTORICAL_PREFLIGHT_SHA256, "Run manifest preflight mismatch")
    require(document.get("governed_hashes") == expected_hashes, "Run manifest governed hashes mismatch")
    require(document.get("pipeline_id") == "PP03_SG15P1_EMSC6_MC", "Run manifest pipeline mismatch")
    require(document.get("model_config_ids") == list(CONFIG_IDS), "Run manifest configurations mismatch")
    require(document.get("inner_blocks") == list(BLOCKS), "Run manifest blocks mismatch")
    require(document.get("expected_inner_model_fits") == 80, "Run manifest inner fit count mismatch")
    require(document.get("expected_selected_final_refits") == 1, "Run manifest final refit count mismatch")
    require(document.get("final_validation_reference_access_authorized") is False, "Run manifest authorizes final references")
    require(document.get("final_performance_calculation_authorized") is False, "Run manifest authorizes final performance")
    return document


def load_patient1_inner_manifest() -> tuple[frozenset[IdentityKey], dict[int, frozenset[IdentityKey]], dict[str, Any]]:
    path = require_regular_file(INNER_MANIFEST_RELATIVE)
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        require(tuple(reader.fieldnames or ()) == INNER_SCHEMA, "Inner manifest schema mismatch")
        all_keys: set[IdentityKey] = set()
        source_rows: set[int] = set()
        patient1_by_block: dict[int, set[IdentityKey]] = {block: set() for block in BLOCKS}
        patient_ids: set[int] = set()
        total_rows = 0
        for row in reader:
            total_rows += 1
            patient_id = parse_csv_int(row["patient_id"], "patient_id")
            source_row = parse_csv_int(row["source_row"], "source_row")
            analysis_day = parse_csv_int(row["analysis_day"], "analysis_day")
            inner_block = parse_csv_int(row["inner_block"], "inner_block")
            spectrum_id = row["spectrum_id"]
            require(row["phase_c_role"] == "calibration", "Inner manifest contains a non-calibration row")
            require(inner_block in BLOCKS, "Inner manifest block out of range")
            require(re.fullmatch(r"S[0-9]{6}", spectrum_id) is not None, "Invalid spectrum ID")
            require(spectrum_id == f"S{source_row + 1:06d}", "Spectrum/source identity mismatch")
            key = (spectrum_id, source_row, patient_id, analysis_day)
            require(key not in all_keys and source_row not in source_rows, "Duplicate inner-manifest identity")
            all_keys.add(key)
            source_rows.add(source_row)
            patient_ids.add(patient_id)
            if patient_id == 1:
                patient1_by_block[inner_block].add(key)
    require(total_rows == 3279 and len(all_keys) == 3279, "Inner manifest row count mismatch")
    require(len(patient_ids) == 33 and 18 not in patient_ids and 29 not in patient_ids, "Inner manifest patient set mismatch")
    calibration = frozenset().union(*(patient1_by_block[block] for block in BLOCKS))
    require(len(calibration) == 97, "Patient 1 calibration membership is not 97")
    require(canonical_identity_hash(calibration) == EXPECTED_CALIBRATION_IDENTITY_SHA256, "Calibration identity hash mismatch")
    require(
        [len(patient1_by_block[block]) for block in BLOCKS]
        == [12, 12, 12, 9, 12, 7, 8, 8, 9, 8],
        "Patient 1 block spectrum counts mismatch",
    )
    frozen_blocks = {block: frozenset(keys) for block, keys in patient1_by_block.items()}
    return calibration, frozen_blocks, {
        "schema": list(INNER_SCHEMA),
        "total_rows": total_rows,
        "eligible_patients": len(patient_ids),
        "patient_01_calibration_rows": len(calibration),
        "patient_01_block_counts": [len(frozen_blocks[block]) for block in BLOCKS],
        "calibration_identity_hash": canonical_identity_hash(calibration),
        "target_columns_loaded": [],
    }


def bundle_digest(document: dict[str, Any]) -> str:
    payload = dict(document)
    payload.pop("record_sha256", None)
    return sha256_bytes(historical_canonical_json(payload))


def bundle_relative(config_id: str, block: int) -> str:
    return f"{RUNTIME_RELATIVE}/inner/{config_id}/block_{block:02d}.json"


def validate_bundle(
    document: dict[str, Any],
    config_id: str,
    n_components: int,
    block: int,
    calibration: frozenset[IdentityKey],
    heldout: frozenset[IdentityKey],
) -> dict[str, Any]:
    training = calibration - heldout
    require(set(document) == BUNDLE_FIELDS, f"Bundle schema mismatch: {config_id}/{block}")
    require(document.get("record_sha256") == bundle_digest(document), f"Bundle self digest mismatch: {config_id}/{block}")
    require(document.get("schema_version") == "1.0", "Bundle schema version mismatch")
    require(document.get("patient_id") == 1, "Bundle patient mismatch")
    require(document.get("model_config_id") == config_id, "Bundle configuration mismatch")
    require(document.get("n_components") == n_components, "Bundle component count mismatch")
    require(document.get("held_out_block") == block, "Bundle held-out block mismatch")
    require(document.get("status") == "SUCCESS", f"Bundle is not SUCCESS: {config_id}/{block}")
    require(document.get("training_spectrum_count") == len(training), "Bundle training count mismatch")
    require(document.get("held_out_spectrum_count") == len(heldout), "Bundle held-out count mismatch")
    require(document.get("training_identity_hash") == canonical_identity_hash(training), "Bundle training identity hash mismatch")
    require(document.get("held_out_identity_hash") == canonical_identity_hash(heldout), "Bundle held-out identity hash mismatch")
    for field in (
        "preprocessing_bound_state_hash",
        "model_bound_state_hash",
        "prediction_hash",
        "reference_hash",
        "record_sha256",
    ):
        require(HEX64.fullmatch(str(document.get(field, ""))) is not None, f"Bundle {field} malformed")
    rows = document.get("prediction_rows")
    require(isinstance(rows, list) and len(rows) == len(heldout), "Bundle prediction row count mismatch")
    keys: list[IdentityKey] = []
    values: list[float] = []
    for row in rows:
        require(isinstance(row, dict) and set(row) == BUNDLE_PREDICTION_FIELDS, "Bundle prediction schema mismatch")
        require(isinstance(row.get("spectrum_id"), str), "Bundle spectrum ID type mismatch")
        require(all(is_exact_int(row.get(field)) for field in ("source_row", "patient_id", "analysis_day")), "Bundle prediction identity type mismatch")
        require(finite_number(row.get("prediction_mmol_L")), "Bundle prediction is non-finite")
        keys.append(
            (
                str(row["spectrum_id"]),
                int(row["source_row"]),
                int(row["patient_id"]),
                int(row["analysis_day"]),
            )
        )
        values.append(float(row["prediction_mmol_L"]))
    require(len(keys) == len(set(keys)), "Bundle contains duplicate held-out identities")
    require(frozenset(keys) == heldout, "Bundle held-out membership mismatch")
    require(document.get("prediction_hash") == hash_array(values), "Bundle prediction-vector hash mismatch")
    require(finite_number(document.get("sum_squared_error")) and float(document["sum_squared_error"]) >= 0.0, "Bundle SSE invalid")
    require(finite_number(document.get("sum_absolute_error")) and float(document["sum_absolute_error"]) >= 0.0, "Bundle SAE invalid")
    require(document.get("failure_code") == "" and document.get("failure_message") == "", "Successful bundle carries failure evidence")
    return {
        "config_id": config_id,
        "n_components": n_components,
        "block": block,
        "keys": keys,
        "sse": float(document["sum_squared_error"]),
        "sae": float(document["sum_absolute_error"]),
        "record_sha256": str(document["record_sha256"]),
        "prediction_hash": str(document["prediction_hash"]),
        "preprocessing_bound_state_hash": str(document["preprocessing_bound_state_hash"]),
        "model_bound_state_hash": str(document["model_bound_state_hash"]),
    }


def load_and_validate_bundles(
    calibration: frozenset[IdentityKey],
    heldout_by_block: dict[int, frozenset[IdentityKey]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    preprocessing_state_by_block: dict[int, set[str]] = {block: set() for block in BLOCKS}
    for config_id, n_components in CONFIG_COMPONENTS:
        for block in BLOCKS:
            document = read_json(bundle_relative(config_id, block))
            item = validate_bundle(
                document,
                config_id,
                n_components,
                block,
                calibration,
                heldout_by_block[block],
            )
            evidence.append(item)
            preprocessing_state_by_block[block].add(item["preprocessing_bound_state_hash"])
    require(len(evidence) == 80, "Inner bundle count is not 80")
    require(all(len(values) == 1 for values in preprocessing_state_by_block.values()), "Shared fold preprocessing states differ by model")
    return evidence, {
        "inner_bundles": len(evidence),
        "successful_inner_bundles": len(evidence),
        "configurations": len(CONFIG_IDS),
        "held_out_blocks_per_candidate": len(BLOCKS),
        "bundle_self_digests_valid": True,
        "bundle_prediction_hashes_valid": True,
        "bundle_memberships_valid": True,
        "preprocessing_state_constant_within_block": True,
    }


FLOAT_EVIDENCE_FIELDS = {
    "sum_squared_error",
    "sum_absolute_error",
    "pooled_oof_rmse",
    "pooled_oof_mae",
}


def normalize_valid_field(row: dict[str, Any]) -> dict[str, Any]:
    normalized = copy.deepcopy(row)
    value = normalized.get("valid")
    require(value in ("True", "False", True, False), "Candidate valid field is not Boolean-like")
    if value == "True":
        normalized["valid"] = True
    elif value == "False":
        normalized["valid"] = False
    return normalized


def compare_candidate_row(observed: dict[str, Any], expected: dict[str, Any], ranked: bool) -> bool:
    if set(observed) != (RANK_ITEM_FIELDS if ranked else SUMMARY_ITEM_FIELDS):
        return False
    observed = normalize_valid_field(observed)
    for field in expected:
        if field in FLOAT_EVIDENCE_FIELDS:
            if expected[field] is None or observed.get(field) is None:
                if observed.get(field) is not expected[field]:
                    return False
            elif not (
                finite_number(observed.get(field))
                and math.isclose(
                    float(observed[field]),
                    float(expected[field]),
                    rel_tol=0.0,
                    abs_tol=ARCHIVAL_ABSOLUTE_TOLERANCE,
                )
            ):
                return False
        elif observed.get(field) != expected[field]:
            return False
    return True


def string_boolean_paths(value: Any, prefix: str = "") -> list[str]:
    paths: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{prefix}.{key}" if prefix else str(key)
            paths.extend(string_boolean_paths(item, child))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            paths.extend(string_boolean_paths(item, f"{prefix}[{index}]"))
    elif value in ("True", "False"):
        paths.append(prefix)
    return paths


def recompute_candidates(
    calibration: frozenset[IdentityKey],
    evidence: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, float]]]:
    summaries: list[dict[str, Any]] = []
    independent: dict[str, dict[str, float]] = {}
    for config_id, n_components in CONFIG_COMPONENTS:
        candidate = sorted(
            (item for item in evidence if item["config_id"] == config_id),
            key=lambda item: int(item["block"]),
        )
        require(len(candidate) == 10, f"Candidate {config_id} does not have 10 bundles")
        keys = [key for item in candidate for key in item["keys"]]
        require(len(keys) == len(set(keys)) == len(calibration), f"Candidate {config_id} OOF identities are not unique")
        require(frozenset(keys) == calibration, f"Candidate {config_id} calibration coverage mismatch")
        historical_sse = float(sum(float(item["sse"]) for item in candidate))
        historical_sae = float(sum(float(item["sae"]) for item in candidate))
        independent_sse = float(math.fsum(float(item["sse"]) for item in candidate))
        independent_sae = float(math.fsum(float(item["sae"]) for item in candidate))
        historical_rmse = math.sqrt(historical_sse / len(calibration))
        historical_mae = historical_sae / len(calibration)
        independent_rmse = math.sqrt(independent_sse / len(calibration))
        independent_mae = independent_sae / len(calibration)
        require(all(math.isfinite(value) for value in (historical_rmse, historical_mae, independent_rmse, independent_mae)), "Non-finite candidate aggregate")
        summaries.append(
            {
                "model_config_id": config_id,
                "n_components": n_components,
                "valid": True,
                "completed_folds": 10,
                "successful_folds": 10,
                "oof_spectrum_count": len(calibration),
                "sum_squared_error": historical_sse,
                "sum_absolute_error": historical_sae,
                "pooled_oof_rmse": historical_rmse,
                "pooled_oof_mae": historical_mae,
                "failure_codes": [],
            }
        )
        independent[config_id] = {
            "sum_squared_error": independent_sse,
            "sum_absolute_error": independent_sae,
            "pooled_oof_rmse": independent_rmse,
            "pooled_oof_mae": independent_mae,
            "historical_order_sse_delta": abs(independent_sse - historical_sse),
            "historical_order_sae_delta": abs(independent_sae - historical_sae),
            "historical_order_rmse_delta": abs(independent_rmse - historical_rmse),
            "historical_order_mae_delta": abs(independent_mae - historical_mae),
        }
    ranking: list[dict[str, Any]] = []
    remaining = list(summaries)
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
    require([row["model_config_id"] for row in ranking] == ["PLS_N15", "PLS_N12", "PLS_N10", "PLS_N20", "PLS_N08", "PLS_N06", "PLS_N02", "PLS_N04"], "Frozen ranking was not reproduced")
    return summaries, ranking, independent


def verify_summary_and_serialization(
    summaries: list[dict[str, Any]],
    ranking: list[dict[str, Any]],
    independent: dict[str, dict[str, float]],
    expected_hashes: dict[str, str],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    summary_relative = f"{RUNTIME_RELATIVE}/candidate_summary.json"
    selection_relative = f"{RUNTIME_RELATIVE}/patient_selection_lock.json"
    summary = read_json(summary_relative)
    selection_lock = read_json(selection_relative)
    require(set(summary) == SUMMARY_FIELDS, "Candidate summary schema mismatch")
    require(set(selection_lock) == SELECTION_LOCK_FIELDS, "Selection lock schema mismatch")
    require(sha256(require_regular_file(summary_relative)) == EXPECTED_CANDIDATE_SUMMARY_SHA256, "Candidate summary hash mismatch")
    require(sha256(require_regular_file(selection_relative)) == EXPECTED_SELECTION_LOCK_SHA256, "Selection lock hash mismatch")
    observed_summaries = summary.get("candidate_summaries")
    observed_ranking = summary.get("valid_candidate_ranking")
    require(isinstance(observed_summaries, list) and len(observed_summaries) == 8, "Stored candidate summaries count mismatch")
    require(isinstance(observed_ranking, list) and len(observed_ranking) == 8, "Stored candidate ranking count mismatch")
    require(all(compare_candidate_row(observed, expected, False) for observed, expected in zip(observed_summaries, summaries, strict=True)), "Stored candidate summaries differ beyond the archival allowance")
    require(all(compare_candidate_row(observed, expected, True) for observed, expected in zip(observed_ranking, ranking, strict=True)), "Stored candidate ranking differs beyond the archival allowance")
    for observed in observed_summaries:
        config_id = str(observed.get("model_config_id"))
        require(config_id in independent, "Stored candidate is not in independent reconstruction")
        for field in FLOAT_EVIDENCE_FIELDS:
            require(
                finite_number(observed.get(field))
                and math.isclose(
                    float(observed[field]),
                    float(independent[config_id][field]),
                    rel_tol=0.0,
                    abs_tol=ARCHIVAL_ABSOLUTE_TOLERANCE,
                ),
                f"Stored {config_id} {field} differs from independent reconstruction",
            )
    require(summary.get("schema_version") == "1.0" and summary.get("patient_id") == 1, "Candidate summary identity mismatch")
    require(summary.get("calibration_spectrum_count") == 97, "Candidate summary calibration count mismatch")
    require(summary.get("calibration_identity_hash") == EXPECTED_CALIBRATION_IDENTITY_SHA256, "Candidate summary calibration hash mismatch")
    require(summary.get("selection_tolerance") == SELECTION_TOLERANCE, "Stored selection tolerance mismatch")
    require(summary.get("selected_model_config_id") == "PLS_N15", "Stored selected model mismatch")
    require(summary.get("selected_n_components") == 15, "Stored selected component count mismatch")
    require(math.isclose(float(summary.get("selected_oof_rmse")), float(ranking[0]["pooled_oof_rmse"]), rel_tol=0.0, abs_tol=ARCHIVAL_ABSOLUTE_TOLERANCE), "Stored selected RMSE differs")
    require(math.isclose(float(summary.get("selected_oof_mae")), float(ranking[0]["pooled_oof_mae"]), rel_tol=0.0, abs_tol=ARCHIVAL_ABSOLUTE_TOLERANCE), "Stored selected MAE differs")

    historical_ranking_payload = {
        "candidate_summaries": observed_summaries,
        "valid_candidate_ranking": observed_ranking,
        "primary_metric": "pooled_oof_rmse",
        "tie_rule": "abs(r_i-r_min) < 1e-12",
        "tie_break": "smallest_n_components",
    }
    historical_ranking_hash = sha256_bytes(historical_canonical_json(historical_ranking_payload))
    require(summary.get("selection_ranking_hash") == historical_ranking_hash, "Historical string-valued selection-ranking hash mismatch")

    summary_string_paths = string_boolean_paths(summary)
    lock_string_paths = string_boolean_paths(selection_lock)
    expected_summary_paths = {
        *(f"candidate_summaries[{index}].valid" for index in range(8)),
        *(f"valid_candidate_ranking[{index}].valid" for index in range(8)),
    }
    expected_lock_paths = {
        *(f"candidate_validity_summary[{index}].valid" for index in range(8))
    }
    require(set(summary_string_paths) == expected_summary_paths, "Candidate summary string-Booleans are not confined to valid fields")
    require(set(lock_string_paths) == expected_lock_paths, "Selection-lock string-Booleans are not confined to valid fields")
    require(all(path.endswith(".valid") for path in summary_string_paths + lock_string_paths), "String Boolean found outside candidate valid field")

    normalized_summary_rows = [normalize_valid_field(row) for row in observed_summaries]
    normalized_ranking_rows = [normalize_valid_field(row) for row in observed_ranking]
    normalized_lock_rows = [normalize_valid_field(row) for row in selection_lock.get("candidate_validity_summary", [])]
    require(observed_summaries != summaries, "Raw stored summaries unexpectedly equal corrected Boolean evidence")
    require(observed_ranking != ranking, "Raw stored ranking unexpectedly equals corrected Boolean evidence")
    require(selection_lock.get("candidate_validity_summary") != summaries, "Raw selection-lock evidence unexpectedly equals corrected Boolean evidence")
    require(all(compare_candidate_row(row, expected, False) for row, expected in zip(normalized_summary_rows, summaries, strict=True)), "Narrow summary Boolean normalization does not restore semantic equality")
    require(all(compare_candidate_row(row, expected, True) for row, expected in zip(normalized_ranking_rows, ranking, strict=True)), "Narrow ranking Boolean normalization does not restore semantic equality")
    require(all(compare_candidate_row(row, expected, False) for row, expected in zip(normalized_lock_rows, summaries, strict=True)), "Narrow selection-lock Boolean normalization does not restore semantic equality")

    numpy_boolean = np.isfinite(np.asarray([0.0], dtype=np.float64)).all()
    require(isinstance(numpy_boolean, np.bool_), "NumPy all() did not produce np.bool_ in this runtime")
    require(not isinstance(numpy_boolean, np.integer) and not isinstance(numpy_boolean, np.floating), "np.bool_ unexpectedly passes historical numeric serializer branches")
    require(str(numpy_boolean) == "True", "np.bool_ string representation is not historical True")

    require(selection_lock.get("candidate_summary_sha256") == EXPECTED_CANDIDATE_SUMMARY_SHA256, "Selection lock does not bind candidate summary")
    require(selection_lock.get("schema_version") == "1.0", "Selection lock schema version mismatch")
    require(selection_lock.get("artifact_type") == "PHASE_C_PATIENT_SELECTION_LOCK", "Selection lock artifact type mismatch")
    require(selection_lock.get("required_label") == LABEL and selection_lock.get("patient_id") == 1, "Selection lock label/patient mismatch")
    require(selection_lock.get("candidate_validity_summary") == observed_summaries, "Selection lock candidate evidence differs from stored summary bytes")
    require(selection_lock.get("selection_ranking_hash") == historical_ranking_hash, "Selection lock ranking hash mismatch")
    require(selection_lock.get("selected_model_config_id") == "PLS_N15", "Selection lock model mismatch")
    require(selection_lock.get("selected_n_components") == 15, "Selection lock component mismatch")
    require(selection_lock.get("calibration_spectrum_count") == 97, "Selection lock calibration count mismatch")
    require(selection_lock.get("calibration_identity_hash") == EXPECTED_CALIBRATION_IDENTITY_SHA256, "Selection lock calibration hash mismatch")
    require(math.isclose(float(selection_lock.get("selected_oof_rmse")), float(ranking[0]["pooled_oof_rmse"]), rel_tol=0.0, abs_tol=ARCHIVAL_ABSOLUTE_TOLERANCE), "Selection lock RMSE mismatch")
    require(math.isclose(float(selection_lock.get("selected_oof_mae")), float(ranking[0]["pooled_oof_mae"]), rel_tol=0.0, abs_tol=ARCHIVAL_ABSOLUTE_TOLERANCE), "Selection lock MAE mismatch")
    require(
        selection_lock.get("protocol_sha256")
        == expected_hashes["02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"],
        "Selection lock protocol provenance mismatch",
    )
    require(
        selection_lock.get("preprocessing_adapter_sha256")
        == expected_hashes["08_code/phase_c_preprocessing_adapter.py"],
        "Selection lock preprocessing-adapter provenance mismatch",
    )
    require(
        selection_lock.get("model_adapter_sha256")
        == expected_hashes["08_code/phase_c_model_adapter.py"],
        "Selection lock model-adapter provenance mismatch",
    )
    require(selection_lock.get("engine_sha256") == HISTORICAL_SCRIPT_SHA256, "Selection lock engine provenance mismatch")
    require(selection_lock.get("final_validation_reference_loaded") is False, "Selection lock reports final reference access")
    require(selection_lock.get("final_validation_metric_calculated") is False, "Selection lock reports final metric activity")

    margin = float(ranking[1]["pooled_oof_rmse"]) - float(ranking[0]["pooled_oof_rmse"])
    require(margin > SELECTION_TOLERANCE, "Winner/runner-up margin is not decisive")
    max_deltas = {
        field: max(values[field] for values in independent.values())
        for field in (
            "historical_order_sse_delta",
            "historical_order_sae_delta",
            "historical_order_rmse_delta",
            "historical_order_mae_delta",
        )
    }
    require(all(value <= ARCHIVAL_ABSOLUTE_TOLERANCE for value in max_deltas.values()), "Independent aggregate difference exceeds Amendment 02 tolerance")
    return summary, selection_lock, {
        "serialization_defect_confirmed": True,
        "candidate_summary_string_true_count": len(summary_string_paths),
        "selection_lock_string_true_count": len(lock_string_paths),
        "string_boolean_paths_confined_to_valid_fields": True,
        "normalization_applied_in_memory_only": True,
        "normalization_rule": {"True": True, "False": False},
        "numpy_all_returns_numpy_bool": True,
        "numpy_bool_bypasses_historical_numeric_branches": True,
        "historical_string_ranking_hash_valid": True,
        "historical_selection_ranking_hash": historical_ranking_hash,
        "archive_comparison_absolute_tolerance": ARCHIVAL_ABSOLUTE_TOLERANCE,
        "archive_comparison_relative_tolerance": 0.0,
        "archive_tolerance_used_for_ranking": False,
        "max_independent_aggregation_deltas": max_deltas,
        "winner": ranking[0]["model_config_id"],
        "winner_n_components": ranking[0]["n_components"],
        "winner_pooled_oof_rmse": ranking[0]["pooled_oof_rmse"],
        "winner_pooled_oof_mae": ranking[0]["pooled_oof_mae"],
        "runner_up": ranking[1]["model_config_id"],
        "runner_up_pooled_oof_rmse": ranking[1]["pooled_oof_rmse"],
        "selection_margin": margin,
    }


def verify_final_predictions(selection_lock: dict[str, Any]) -> dict[str, Any]:
    relative = f"{RUNTIME_RELATIVE}/final_predictions_unreferenced.csv"
    path = require_regular_file(relative)
    require(sha256(path) == EXPECTED_PREDICTION_FILE_SHA256, "Final prediction file hash mismatch")
    prohibited = any(
        token in column.lower()
        for column in PREDICTION_SCHEMA
        for token in PROHIBITED_FINAL_COLUMN_TOKENS
    )
    require(not prohibited, "Final prediction schema contains a prohibited field")
    identities: list[IdentityKey] = []
    values: list[float] = []
    spectrum_ids: set[str] = set()
    source_rows: list[int] = []
    preprocessing_hashes: set[str] = set()
    model_hashes: set[str] = set()
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        require(tuple(reader.fieldnames or ()) == PREDICTION_SCHEMA, "Final prediction schema mismatch")
        for row in reader:
            patient_id = parse_csv_int(row["patient_id"], "patient_id")
            source_row = parse_csv_int(row["source_row"], "source_row")
            analysis_day = parse_csv_int(row["analysis_day"], "analysis_day")
            n_components = parse_csv_int(row["selected_n_components"], "selected_n_components")
            prediction = float(row["prediction_mmol_L"])
            require(math.isfinite(prediction), "Final prediction is non-finite")
            require(patient_id == 1, "Final prediction patient mismatch")
            require(row["selected_model_config_id"] == "PLS_N15", "Final prediction model mismatch")
            require(n_components == 15, "Final prediction component count mismatch")
            require(row["selection_lock_sha256"] == EXPECTED_SELECTION_LOCK_SHA256, "Final prediction selection-lock hash mismatch")
            require(HEX64.fullmatch(row["preprocessing_bound_state_hash"]) is not None, "Final preprocessing state hash malformed")
            require(HEX64.fullmatch(row["model_bound_state_hash"]) is not None, "Final model state hash malformed")
            spectrum_id = row["spectrum_id"]
            require(re.fullmatch(r"S[0-9]{6}", spectrum_id) is not None, "Final spectrum ID malformed")
            require(spectrum_id not in spectrum_ids, "Duplicate final spectrum ID")
            spectrum_ids.add(spectrum_id)
            source_rows.append(source_row)
            identities.append((spectrum_id, source_row, patient_id, analysis_day))
            values.append(prediction)
            preprocessing_hashes.add(row["preprocessing_bound_state_hash"])
            model_hashes.add(row["model_bound_state_hash"])
    require(len(values) == 20, "Final reference-free prediction count is not 20")
    require(len(spectrum_ids) == 20 and len(set(source_rows)) == 20, "Final prediction identities are not unique")
    require(source_rows == sorted(source_rows), "Final prediction source-row order is not deterministic")
    require(len(set(identities)) == 20, "Final composite identities are not unique")
    require(len(preprocessing_hashes) == 1 and len(model_hashes) == 1, "Final fitted-state hashes are not constant")
    vector_hash = hash_array(values)
    identity_hash = canonical_identity_hash(identities)
    require(vector_hash == EXPECTED_PREDICTION_VECTOR_SHA256, "Final prediction-vector hash mismatch")
    require(identity_hash == EXPECTED_FINAL_IDENTITY_SHA256, "Final-validation identity hash mismatch")
    require(selection_lock.get("selected_model_config_id") == "PLS_N15" and selection_lock.get("selected_n_components") == 15, "Selection/final prediction model mismatch")
    return {
        "schema": list(PREDICTION_SCHEMA),
        "schema_exact": True,
        "reference_free": True,
        "prohibited_columns_present": False,
        "prediction_rows": len(values),
        "unique_spectrum_ids": len(spectrum_ids),
        "unique_source_rows": len(set(source_rows)),
        "unique_composite_identities": len(set(identities)),
        "predictions_all_finite": True,
        "selected_model_config_id": "PLS_N15",
        "selected_n_components": 15,
        "selection_lock_sha256": EXPECTED_SELECTION_LOCK_SHA256,
        "preprocessing_bound_state_hash": next(iter(preprocessing_hashes)),
        "model_bound_state_hash": next(iter(model_hashes)),
        "prediction_file_sha256": EXPECTED_PREDICTION_FILE_SHA256,
        "prediction_vector_sha256": vector_hash,
        "prediction_vector_hash_valid": True,
        "final_validation_identity_sha256": identity_hash,
        "final_validation_identity_hash_valid": True,
        "reference_values_loaded": 0,
        "prediction_values_serialized_in_recovery_audit": False,
    }


def verify_chain_and_checkpoint(
    summary: dict[str, Any],
    selection_lock: dict[str, Any],
    prediction: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    intent_relative = f"{RUNTIME_RELATIVE}/final_refit_intent.json"
    refit_relative = f"{RUNTIME_RELATIVE}/final_refit_audit.json"
    checkpoint_relative = f"{RUNTIME_RELATIVE}/checkpoint_state.json"
    intent = read_json(intent_relative)
    refit = read_json(refit_relative)
    checkpoint = read_json(checkpoint_relative)
    require(sha256(require_regular_file(refit_relative)) == EXPECTED_REFIT_AUDIT_SHA256, "Final refit audit hash mismatch")
    require(set(refit) == FINAL_REFIT_FIELDS, "Final refit audit schema mismatch")
    require(set(checkpoint) == CHECKPOINT_FIELDS, "Checkpoint schema mismatch")
    require(
        intent
        == {
            "schema_version": "1.0",
            "artifact_type": "PHASE_C_FINAL_REFIT_INTENT",
            "patient_id": 1,
            "selected_model_config_id": "PLS_N15",
            "selected_n_components": 15,
            "selection_lock_sha256": EXPECTED_SELECTION_LOCK_SHA256,
            "intent_boundary": "NO_AUTOMATIC_RETRY_AFTER_THIS_COMMIT",
        },
        "Final-refit intent content mismatch",
    )
    require(refit.get("schema_version") == "1.0" and refit.get("artifact_type") == "PHASE_C_FINAL_REFIT_AUDIT", "Final refit audit identity mismatch")
    require(refit.get("required_label") == LABEL and refit.get("patient_id") == 1, "Final refit audit label/patient mismatch")
    require(refit.get("status") == "PASS", "Final refit audit is not PASS")
    require(refit.get("selected_model_config_id") == "PLS_N15" and refit.get("selected_n_components") == 15, "Final refit selected model mismatch")
    require(refit.get("selection_lock_sha256") == EXPECTED_SELECTION_LOCK_SHA256, "Final refit selection-lock hash mismatch")
    require(refit.get("calibration_spectrum_count") == 97 and refit.get("validation_spectrum_count") == 20, "Final refit membership counts mismatch")
    require(refit.get("validation_identity_hash") == EXPECTED_FINAL_IDENTITY_SHA256, "Final refit validation identity mismatch")
    require(refit.get("prediction_vector_hash") == EXPECTED_PREDICTION_VECTOR_SHA256, "Final refit prediction-vector hash mismatch")
    require(refit.get("prediction_file_sha256") == EXPECTED_PREDICTION_FILE_SHA256, "Final refit prediction-file hash mismatch")
    require(refit.get("preprocessing_bound_state_hash") == prediction["preprocessing_bound_state_hash"], "Final refit preprocessing state mismatch")
    require(refit.get("model_bound_state_hash") == prediction["model_bound_state_hash"], "Final refit model state mismatch")
    require(refit.get("final_validation_reference_loaded") is False, "Final refit reports final reference access")
    require(refit.get("final_validation_performance_calculated") is False, "Final refit reports final performance")
    require(refit.get("fallback_used") is False and refit.get("refit_attempt_count") == 1, "Final refit retry/fallback invariant mismatch")
    require(checkpoint.get("schema_version") == "1.0" and checkpoint.get("patient_id") == 1, "Checkpoint identity mismatch")
    require(checkpoint.get("status") == "COMPLETE_AND_LOCKED", "Checkpoint is not COMPLETE_AND_LOCKED")
    require(checkpoint.get("selected_model_config_id") == "PLS_N15" and checkpoint.get("selected_n_components") == 15, "Checkpoint selected model mismatch")
    require(checkpoint.get("selection_lock_sha256") == EXPECTED_SELECTION_LOCK_SHA256, "Checkpoint selection-lock mismatch")
    require(checkpoint.get("prediction_file_sha256") == EXPECTED_PREDICTION_FILE_SHA256, "Checkpoint prediction-file mismatch")
    require(checkpoint.get("refit_audit_sha256") == EXPECTED_REFIT_AUDIT_SHA256, "Checkpoint refit-audit mismatch")
    require(checkpoint.get("prediction_count") == 20, "Checkpoint prediction count mismatch")
    require(checkpoint.get("lock_commit_marker") == "patient_prediction_lock.sha256" and checkpoint.get("lock_written_last") is True, "Checkpoint lock-last invariant mismatch")
    require(checkpoint.get("final_validation_reference_loaded") is False, "Checkpoint reports final reference access")
    require(checkpoint.get("final_validation_performance_calculated") is False, "Checkpoint reports final performance")
    for document in (summary, selection_lock, intent, refit, checkpoint):
        if "selected_model_config_id" in document:
            require(document["selected_model_config_id"] == "PLS_N15", "Selection chain model incoherence")
        if "selected_n_components" in document:
            require(document["selected_n_components"] == 15, "Selection chain component incoherence")
    return intent, refit, checkpoint


def read_strict_patient_lock(
    expected_hashes: dict[str, str],
    runtime_snapshot: dict[str, str],
) -> dict[str, Any]:
    lock_relative = f"{RUNTIME_RELATIVE}/patient_prediction_lock.sha256"
    lock_path = require_regular_file(lock_relative)
    raw = lock_path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise RecoveryAuditError("Patient prediction lock is not ASCII") from exc
    require(text.endswith("\n") and "\r" not in text, "Patient prediction lock line endings invalid")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = LOCK_LINE.fullmatch(line)
        require(match is not None, "Malformed patient prediction lock line")
        digest, relative = match.groups()
        require(relative not in entries, "Duplicate patient prediction lock member")
        require(previous is None or relative > previous, "Patient prediction lock is not strictly sorted")
        require("\\" not in relative and ".." not in PurePosixPath(relative).parts, "Unsafe patient prediction lock path")
        entries[relative] = digest
        previous = relative
    runtime_members = {
        f"{RUNTIME_RELATIVE}/{relative}"
        for relative in runtime_snapshot
        if relative != "patient_prediction_lock.sha256"
    }
    expected_members = runtime_members | set(expected_hashes) | {
        HISTORICAL_SCRIPT_RELATIVE,
        HISTORICAL_PREFLIGHT_RELATIVE,
    }
    require(set(entries) == expected_members, "Patient prediction lock member set is not exact")
    require(len(entries) == 114, "Patient prediction lock does not have 114 members")
    for relative, expected in entries.items():
        current = sha256(require_regular_file(relative))
        require(current == expected, f"Patient prediction lock member hash mismatch: {relative}")
    require(entries[HISTORICAL_SCRIPT_RELATIVE] == HISTORICAL_SCRIPT_SHA256, "Patient lock historical Script31 entry mismatch")
    require(entries[HISTORICAL_PREFLIGHT_RELATIVE] == HISTORICAL_PREFLIGHT_SHA256, "Patient lock historical preflight entry mismatch")
    require(all(entries[path] == digest for path, digest in expected_hashes.items()), "Patient lock governed external entries mismatch")
    return {
        "lock_sha256": sha256(lock_path),
        "strict_ascii_lf": True,
        "strictly_sorted": True,
        "duplicate_members": 0,
        "unsafe_members": 0,
        "member_count": len(entries),
        "runtime_members_excluding_lock": len(runtime_members),
        "external_members": len(entries) - len(runtime_members),
        "member_set_exact": True,
        "all_member_hashes_valid": True,
        "historical_script_entry_valid": True,
        "historical_preflight_entry_valid": True,
        "pinned_external_governance_valid": True,
        "metadata_access_mode": "SHA256_BYTES_ONLY",
        "metadata_values_parsed": False,
    }


def function_nodes(tree: ast.Module) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def call_name(call: ast.Call) -> str | None:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def calls_in_source_order(node: ast.AST) -> list[tuple[int, int, str]]:
    calls: list[tuple[int, int, str]] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            name = call_name(child)
            if name is not None:
                calls.append((child.lineno, child.col_offset, name))
    return sorted(calls)


def static_historical_engine_audit(source: str) -> dict[str, Any]:
    tree = ast.parse(source, filename=HISTORICAL_SCRIPT_RELATIVE)
    functions = function_nodes(tree)
    required_functions = {
        "json_safe",
        "aggregate_and_select_candidate",
        "execute_inner_fold",
        "predict_heldout_and_issue_scoring_receipt",
        "load_heldout_calibration_references_after_prediction",
        "execute_final_refit_and_prediction",
        "publish_reference_free_prediction_lock",
        "validate_locked_patient",
        "load_structural_inputs",
    }
    require(required_functions.issubset(functions), "Historical Script31 functions missing")
    inner_calls = calls_in_source_order(functions["execute_inner_fold"])
    prediction_lines = [line for line, _, name in inner_calls if name == "predict_heldout_and_issue_scoring_receipt"]
    reference_lines = [line for line, _, name in inner_calls if name == "load_heldout_calibration_references_after_prediction"]
    require(len(prediction_lines) == 1 and len(reference_lines) == 1 and prediction_lines[0] < reference_lines[0], "Held-out calibration prediction/reference order is invalid")
    wrapper_calls = {name for _, _, name in calls_in_source_order(functions["predict_heldout_and_issue_scoring_receipt"])}
    require("predict_held_out" in wrapper_calls, "Governed held-out prediction call missing")

    final_calls = calls_in_source_order(functions["execute_final_refit_and_prediction"])
    final_names = [name for _, _, name in final_calls]
    require("predict_final_validation" in final_names, "Final-validation prediction call missing")
    require("publish_reference_free_prediction_lock" in final_names, "Reference-free final publisher missing")
    require(final_names.index("predict_final_validation") < final_names.index("publish_reference_free_prediction_lock"), "Final prediction/publication order invalid")
    final_target_loader_names = [
        name
        for name in functions
        if "final" in name.lower()
        and "validation" in name.lower()
        and ("target" in name.lower() or "reference" in name.lower())
        and name not in {"publish_reference_free_prediction_lock"}
    ]
    require(not final_target_loader_names, "Historical engine contains a final-validation target/reference loader")

    final_source = (
        ast.get_source_segment(source, functions["execute_final_refit_and_prediction"])
        or ""
    )
    publisher_node = functions["publish_reference_free_prediction_lock"]
    publisher_source = ast.get_source_segment(source, publisher_node) or ""
    require(
        "glucose_mmol_L" not in final_source
        and "glucose_mmol_L" not in publisher_source
        and "load_heldout_calibration_references_after_prediction" not in final_source
        and "load_heldout_calibration_references_after_prediction" not in publisher_source,
        "Final-validation execution/publisher contains a target or reference route",
    )
    publisher_dict_key_sets: list[set[str]] = []
    for node in ast.walk(publisher_node):
        if not isinstance(node, ast.Dict):
            continue
        keys: set[str] = set()
        all_literal = True
        for key in node.keys:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                keys.add(key.value)
            else:
                all_literal = False
                break
        if all_literal:
            publisher_dict_key_sets.append(keys)
    require(
        set(PREDICTION_SCHEMA) in publisher_dict_key_sets,
        "Historical final publisher does not build the exact reference-free schema",
    )
    require(
        "pd.DataFrame(rows, columns=list(FINAL_PREDICTION_SCHEMA))" in publisher_source,
        "Historical final publisher does not bind rows to FINAL_PREDICTION_SCHEMA",
    )
    require(
        all(
            token not in PREDICTION_SCHEMA
            for token in ("reference", "glucose_mmol_L", "residual", "error", "performance")
        ),
        "Historical final prediction schema is not reference-free",
    )
    structural_source = ast.get_source_segment(source, functions["load_structural_inputs"]) or ""
    require(
        "usecols=list(TEMPORAL_SAFE_COLUMNS)" in structural_source
        and ".loc[:, list(TEMPORAL_SAFE_COLUMNS)]" in structural_source
        and "glucose_mmol_L" not in structural_source
        and "metadata.csv" not in structural_source,
        "Historical structural loader is not confined to target-free temporal columns",
    )
    prohibited_metric_calls = {
        "mean",
        "nanmean",
        "average",
        "sum",
        "nansum",
        "sqrt",
        "score",
        "mean_absolute_error",
        "mean_squared_error",
        "root_mean_squared_error",
        "r2_score",
    }
    final_and_publisher_calls = {
        name
        for _, _, name in (
            calls_in_source_order(functions["execute_final_refit_and_prediction"])
            + calls_in_source_order(publisher_node)
        )
    }
    require(
        not (final_and_publisher_calls & prohibited_metric_calls),
        "Historical final route contains a metric reduction call",
    )
    prohibited_stored_names = {
        node.id
        for function_node in (
            functions["execute_final_refit_and_prediction"],
            publisher_node,
        )
        for node in ast.walk(function_node)
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Store)
        and any(
            token in node.id.lower()
            for token in ("reference", "residual", "absolute_error", "squared_error", "performance")
        )
    }
    require(
        not prohibited_stored_names,
        "Historical final route materializes reference/error/performance state",
    )

    direct_graph: dict[str, set[str]] = {}
    for name, node in functions.items():
        direct_graph[name] = {
            called
            for _, _, called in calls_in_source_order(node)
            if called in functions
        }
    reachable: set[str] = set()
    pending = ["execute_final_refit_and_prediction"]
    while pending:
        name = pending.pop()
        if name in reachable:
            continue
        reachable.add(name)
        pending.extend(sorted(direct_graph.get(name, set()) - reachable))
    require("load_heldout_calibration_references_after_prediction" not in reachable, "Final-validation route reaches held-out reference loading")
    require(all("performance" not in name.lower() for name in reachable), "Final-validation route reaches a performance function")
    performance_counter_writes = 0
    for node in ast.walk(tree):
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets.extend(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets.append(node.target)
        elif isinstance(node, ast.AugAssign):
            targets.append(node.target)
        for target in targets:
            if not isinstance(target, ast.Subscript):
                continue
            if not isinstance(target.value, ast.Name) or target.value.id != "ACTIVITY_COUNTERS":
                continue
            slice_value = target.slice
            if (
                isinstance(slice_value, ast.Constant)
                and slice_value.value == "phase_c_performance_calculations"
            ):
                performance_counter_writes += 1
    require(
        performance_counter_writes == 0,
        "Historical engine writes the Phase C performance counter",
    )

    json_safe_source = ast.get_source_segment(source, functions["json_safe"]) or ""
    aggregate_source = ast.get_source_segment(source, functions["aggregate_and_select_candidate"]) or ""
    validator_source = ast.get_source_segment(source, functions["validate_locked_patient"]) or ""
    require("np.integer" in json_safe_source and "np.floating" in json_safe_source, "Historical serializer numeric branches missing")
    require("np.bool_" not in json_safe_source, "Historical serializer unexpectedly handles np.bool_")
    require("np.isfinite" in aggregate_source and ".all()" in aggregate_source, "Historical np.bool_ source expression missing")
    require("observed_summary != expected_summary" in validator_source, "Historical exact summary comparison missing")
    require("Locked candidate summary differs from recomputation." in validator_source, "Historical false-failure message missing")
    return {
        "historical_script_imported": False,
        "historical_patient_route_executed": False,
        "serialization_defect_source_confirmed": True,
        "heldout_prediction_before_calibration_reference_load": True,
        "heldout_prediction_line": prediction_lines[0],
        "heldout_calibration_reference_load_line": reference_lines[0],
        "final_validation_prediction_present": True,
        "final_validation_target_or_reference_loader_present": False,
        "final_validation_route_reaches_reference_loader": False,
        "temporal_structure_loaded_with_safe_columns_only": True,
        "final_prediction_lock_reference_free": True,
        "final_publisher_exact_reference_free_schema_confirmed": True,
        "final_route_metric_reduction_calls": [],
        "phase_c_performance_counter_writes": performance_counter_writes,
        "final_validation_performance_calculation_present": False,
    }


def verify_external_unchanged(expected_hashes: dict[str, str], before: dict[str, str]) -> dict[str, str]:
    after = {relative: sha256(require_regular_file(relative)) for relative in sorted(expected_hashes)}
    require(after == expected_hashes and after == before, "Pinned external governance changed during recovery")
    require(sha256(require_regular_file(HISTORICAL_SCRIPT_RELATIVE)) == HISTORICAL_SCRIPT_SHA256, "Historical Script31 changed during recovery")
    require(sha256(require_regular_file(HISTORICAL_PREFLIGHT_RELATIVE)) == HISTORICAL_PREFLIGHT_SHA256, "Historical preflight changed during recovery")
    require(sha256(require_regular_file(AMENDMENT_RELATIVE)) == AMENDMENT_SHA256, "Amendment02 changed during recovery")
    return after


def build_recovery_audit() -> tuple[dict[str, Any], dict[str, str]]:
    require(PROJECT_ROOT.name == "Raman_Glucose_Project", "Unexpected project root")
    require(not SCRIPT_PATH.is_symlink() and SCRIPT_PATH.is_file(), "Script32 is missing or unsafe")
    script_hash_before = sha256(SCRIPT_PATH)
    runtime_before, runtime_directories = snapshot_runtime()
    authorities = verify_historical_authorities()
    expected_hashes = authorities["expected_hashes"]
    run_manifest = verify_run_manifest(expected_hashes)
    calibration, heldout_by_block, inner_manifest = load_patient1_inner_manifest()
    evidence, bundle_audit = load_and_validate_bundles(calibration, heldout_by_block)
    summaries, ranking, independent = recompute_candidates(calibration, evidence)
    summary, selection_lock, serialization = verify_summary_and_serialization(
        summaries, ranking, independent, expected_hashes
    )
    prediction = verify_final_predictions(selection_lock)
    intent, refit, checkpoint = verify_chain_and_checkpoint(
        summary, selection_lock, prediction
    )
    patient_lock = read_strict_patient_lock(expected_hashes, runtime_before)
    static_engine = static_historical_engine_audit(authorities["source"])

    require(
        summary["selection_ranking_hash"]
        == selection_lock["selection_ranking_hash"],
        "Selection ranking hash chain mismatch",
    )
    require(
        selection_lock["candidate_summary_sha256"]
        == EXPECTED_CANDIDATE_SUMMARY_SHA256,
        "Summary-to-selection chain mismatch",
    )
    require(
        intent["selection_lock_sha256"]
        == refit["selection_lock_sha256"]
        == checkpoint["selection_lock_sha256"]
        == EXPECTED_SELECTION_LOCK_SHA256,
        "Selection-lock downstream chain mismatch",
    )

    runtime_after_checks, after_directories = snapshot_runtime()
    require(runtime_after_checks == runtime_before, "Patient 1 runtime bytes changed during forensic checks")
    require(after_directories == runtime_directories, "Patient 1 runtime directories changed during forensic checks")
    external_after = verify_external_unchanged(
        expected_hashes, authorities["external_before"]
    )
    require(sha256(SCRIPT_PATH) == script_hash_before, "Script32 changed while it was auditing")

    candidate_rows = [
        {
            "model_config_id": row["model_config_id"],
            "n_components": row["n_components"],
            "successful_blocks": row["successful_folds"],
            "oof_identity_count": row["oof_spectrum_count"],
            "sum_squared_error": independent[row["model_config_id"]]["sum_squared_error"],
            "sum_absolute_error": independent[row["model_config_id"]]["sum_absolute_error"],
            "pooled_oof_rmse": independent[row["model_config_id"]]["pooled_oof_rmse"],
            "pooled_oof_mae": independent[row["model_config_id"]]["pooled_oof_mae"],
            "stored_aggregate_comparison_within_absolute_1e_12": True,
        }
        for row in summaries
    ]
    ranking_ids = [row["model_config_id"] for row in ranking]
    selection_evidence_coherent = (
        ranking_ids[0] == "PLS_N15"
        and ranking[0]["n_components"] == 15
        and summary["selected_model_config_id"] == "PLS_N15"
        and selection_lock["selected_model_config_id"] == "PLS_N15"
    )
    require(selection_evidence_coherent, "Selection evidence is not coherent")

    checks = [
        {"id": "historical_authorities_hash_valid", "status": "PASS"},
        {"id": "runtime_inventory_exact_88", "status": "PASS"},
        {"id": "inner_manifest_patient01_exact", "status": "PASS"},
        {"id": "all_80_bundles_success_and_self_valid", "status": "PASS"},
        {"id": "all_candidates_exact_97_oof_identities", "status": "PASS"},
        {"id": "original_selection_rule_recomputed", "status": "PASS"},
        {"id": "pls_n15_remains_unique_winner", "status": "PASS"},
        {"id": "serialization_defect_confirmed", "status": "PASS"},
        {"id": "narrow_in_memory_normalization_restores_semantics", "status": "PASS"},
        {"id": "selection_lock_chain_valid", "status": "PASS"},
        {"id": "final_prediction_reference_free_and_exact", "status": "PASS"},
        {"id": "prediction_vector_hash_valid", "status": "PASS"},
        {"id": "final_validation_identity_hash_valid", "status": "PASS"},
        {"id": "final_refit_and_checkpoint_valid", "status": "PASS"},
        {"id": "patient_prediction_lock_exact_and_valid", "status": "PASS"},
        {"id": "historical_engine_order_and_target_isolation_valid", "status": "PASS"},
        {"id": "runtime_unchanged_during_checks", "status": "PASS"},
        {"id": "zero_prohibited_activity", "status": "PASS"},
    ]
    audit = {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_PATIENT_01_FORENSIC_RECOVERY_AUDIT",
        "status": "PASS",
        "created_at_utc": utc_now(),
        "required_label": LABEL,
        "scope": "FORENSIC_RECOVERY_VALIDATION_ONLY",
        "evaluation_authorized_by_this_audit": False,
        "rerun_authorized": False,
        "resume_authorized": False,
        "corrected_v2_engine_created": False,
        "historical_script_31_retired_for_new_patients_pending_separate_v2_preflight": True,
        "acceptance_statement": ACCEPTANCE_STATEMENT,
        "no_rerun_authorized_or_required": True,
        "final_performance_evaluation_authorized": False,
        "authorities": {
            "amendment_02_sha256": AMENDMENT_SHA256,
            "historical_script_31_sha256": HISTORICAL_SCRIPT_SHA256,
            "historical_preflight_sha256": HISTORICAL_PREFLIGHT_SHA256,
            "script_32_sha256": script_hash_before,
            "historical_preflight_status": authorities["preflight_status"],
            "historical_preflight_zero_activity": authorities["preflight_zero_activity"],
            "all_25_historical_governed_hashes_valid": True,
        },
        "data_access_boundary": {
            "metadata_access_mode": "SHA256_BYTES_ONLY",
            "metadata_parsed": False,
            "metadata_glucose_loaded": False,
            "final_validation_reference_loaded": False,
            "final_validation_prediction_reference_join_executed": False,
            "final_validation_performance_calculated": False,
            "inner_recomputation_source": "COMMITTED_BUNDLE_SSE_AND_SAE_ONLY",
        },
        "runtime_inventory": {
            "runtime_files": len(runtime_before),
            "runtime_directories": len(runtime_directories),
            "inner_json_bundles": 80,
            "top_level_governed_files": 8,
            "missing_files": 0,
            "extra_files": 0,
            "symlinks": 0,
            "runtime_snapshot_sha256": combined_snapshot_hash(runtime_before),
            "runtime_member_sha256": runtime_before,
        },
        "run_manifest": {
            "valid": True,
            "patient_id": run_manifest["patient_id"],
            "engine_sha256": run_manifest["engine_sha256"],
            "preflight_sha256": run_manifest["preflight_sha256"],
            "final_validation_reference_access_authorized": False,
            "final_performance_calculation_authorized": False,
        },
        "inner_manifest": inner_manifest,
        "inner_bundle_audit": bundle_audit,
        "candidate_reconstruction": {
            "source": "80_COMMITTED_GOVERNED_BUNDLE_SUFFICIENT_STATISTICS",
            "metadata_glucose_loaded": False,
            "candidate_count": 8,
            "blocks_per_candidate": 10,
            "oof_identities_per_candidate": 97,
            "candidate_aggregates": candidate_rows,
            "ranking_rule": [
                "lowest_unrounded_pooled_oof_rmse",
                "tie_only_if_abs_r_i_minus_r_min_strictly_less_than_1e-12",
                "smallest_n_components_among_tied_candidates",
            ],
            "ranking": ranking_ids,
            "recomputed_selected_model_config_id": "PLS_N15",
            "recomputed_selected_n_components": 15,
            "recomputed_selected_oof_rmse": ranking[0]["pooled_oof_rmse"],
            "recomputed_selected_oof_mae": ranking[0]["pooled_oof_mae"],
            "runner_up_model_config_id": ranking[1]["model_config_id"],
            "runner_up_oof_rmse": ranking[1]["pooled_oof_rmse"],
            "selection_margin": serialization["selection_margin"],
            "archive_comparison_tolerance_used_for_ranking": False,
        },
        "serialization_defect": serialization,
        "selection_chain": {
            "selection_evidence_coherent": selection_evidence_coherent,
            "candidate_summary_sha256": EXPECTED_CANDIDATE_SUMMARY_SHA256,
            "candidate_summary_hash_matches_selection_lock": True,
            "patient_selection_lock_sha256": EXPECTED_SELECTION_LOCK_SHA256,
            "selection_lock_matches_final_refit_intent": True,
            "selection_lock_matches_final_refit_audit": True,
            "selection_lock_matches_checkpoint": True,
            "selected_model_config_id": "PLS_N15",
            "selected_n_components": 15,
            "calibration_identity_sha256": EXPECTED_CALIBRATION_IDENTITY_SHA256,
        },
        "final_prediction_audit": prediction,
        "final_refit_and_checkpoint": {
            "final_refit_audit_sha256": EXPECTED_REFIT_AUDIT_SHA256,
            "final_refit_status": refit["status"],
            "fallback_used": refit["fallback_used"],
            "refit_attempt_count": refit["refit_attempt_count"],
            "checkpoint_status": checkpoint["status"],
            "checkpoint_prediction_count": checkpoint["prediction_count"],
            "lock_written_last": checkpoint["lock_written_last"],
            "referenced_file_hashes_valid": True,
            "final_validation_reference_loaded": False,
            "final_validation_performance_calculated": False,
        },
        "patient_prediction_lock": patient_lock,
        "static_historical_engine_audit": static_engine,
        "immutability": {
            "runtime_snapshot_before_sha256": combined_snapshot_hash(runtime_before),
            "runtime_snapshot_after_checks_sha256": combined_snapshot_hash(runtime_after_checks),
            "runtime_bytes_unchanged": True,
            "runtime_directories_unchanged": True,
            "pinned_external_hashes_unchanged": external_after == authorities["external_before"],
            "runtime_modified": False,
        },
        "activity": {
            **ZERO_ACTIVITY,
            "reference_rows_loaded": 0,
            "raw_glucose_values_loaded": 0,
            "oof_archival_candidate_aggregates_recomputed_from_committed_sums": 8,
        },
        "checks": checks,
        "check_summary": {
            "total": len(checks),
            "passed": len(checks),
            "failed": 0,
        },
        "decision": {
            "patient_01_accepted_without_rerun": True,
            "only_blocker_was_serialization_validator_defect": True,
            "acceptance_statement": ACCEPTANCE_STATEMENT,
            "no_rerun_authorized_or_required": True,
            "historical_script_31_must_not_be_used_for_new_patients": True,
            "corrected_v2_requires_separate_preflight": True,
            "phase_c_final_performance_evaluation_authorized": False,
        },
    }
    return audit, runtime_before


def recovery_sidecar_members(audit_path: Path) -> set[Path]:
    return {
        require_regular_file(AMENDMENT_RELATIVE),
        SCRIPT_PATH,
        audit_path,
        require_regular_file(HISTORICAL_SCRIPT_RELATIVE),
        require_regular_file(HISTORICAL_PREFLIGHT_RELATIVE),
        require_regular_file(f"{RUNTIME_RELATIVE}/patient_prediction_lock.sha256"),
    }


def project_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError as exc:
        raise RecoveryAuditError(f"Output member escapes project root: {path}") from exc


def serialize_sidecar(paths: Iterable[Path]) -> bytes:
    entries = sorted((project_relative(path), sha256(path)) for path in set(paths))
    return "".join(f"{digest}  {relative}\n" for relative, digest in entries).encode("ascii")


def stage_bytes(target: Path, raw: bytes) -> Path:
    require(target.parent.is_dir() and not target.parent.is_symlink(), f"Output parent is unsafe: {target.parent}")
    staging = target.parent / f".{target.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(str(staging), flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    except BaseException:
        try:
            staging.unlink()
        except OSError:
            pass
        raise
    require(staging.read_bytes() == raw, f"Staged output round trip failed: {target.name}")
    return staging


def publish_link(staging: Path, target: Path) -> None:
    require(not target.exists() and not target.is_symlink(), f"Refusing to overwrite: {target}")
    linked = False
    try:
        os.link(staging, target)
        linked = True
        require(target.read_bytes() == staging.read_bytes(), f"Published output mismatch: {target.name}")
        staging.unlink()
    except BaseException:
        if linked:
            try:
                target.unlink()
            except OSError:
                pass
        try:
            if staging.exists() or staging.is_symlink():
                staging.unlink()
        except OSError:
            pass
        raise


def read_and_verify_recovery_sidecar(path: Path, expected_members: set[Path]) -> dict[str, str]:
    raw = path.read_bytes()
    text = raw.decode("ascii")
    require(text.endswith("\n") and "\r" not in text, "Recovery sidecar line endings invalid")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = LOCK_LINE.fullmatch(line)
        require(match is not None, "Malformed recovery sidecar line")
        digest, relative = match.groups()
        require(relative not in entries and (previous is None or relative > previous), "Recovery sidecar is duplicate or unsorted")
        entries[relative] = digest
        previous = relative
    expected_relatives = {project_relative(member) for member in expected_members}
    require(set(entries) == expected_relatives and len(entries) == 6, "Recovery sidecar member set is not exact")
    for relative, digest in entries.items():
        require(sha256(require_regular_file(relative)) == digest, f"Recovery sidecar hash mismatch: {relative}")
    return entries


def publish_recovery_artifacts(audit: dict[str, Any], runtime_before: dict[str, str]) -> tuple[str, str]:
    audit_path = project_path(AUDIT_RELATIVE)
    sidecar_path = project_path(SIDECAR_RELATIVE)
    require(not audit_path.exists() and not audit_path.is_symlink(), "Recovery audit already exists")
    require(not sidecar_path.exists() and not sidecar_path.is_symlink(), "Recovery sidecar already exists")
    audit_raw = canonical_json(audit)
    parsed = json.loads(audit_raw.decode("utf-8"))
    require(parsed == json_native(audit), "Recovery audit JSON round trip mismatch")
    audit_staging = stage_bytes(audit_path, audit_raw)
    sidecar_staging: Path | None = None
    audit_published = False
    sidecar_published = False
    try:
        publish_link(audit_staging, audit_path)
        audit_published = True
        members = recovery_sidecar_members(audit_path)
        sidecar_raw = serialize_sidecar(members)
        sidecar_staging = stage_bytes(sidecar_path, sidecar_raw)
        publish_link(sidecar_staging, sidecar_path)
        sidecar_published = True
        require(audit_path.read_bytes() == audit_raw, "Published recovery audit changed")
        require(json.loads(audit_path.read_text(encoding="utf-8")) == parsed, "Published audit semantic mismatch")
        read_and_verify_recovery_sidecar(sidecar_path, members)
        runtime_after, _ = snapshot_runtime()
        require(runtime_after == runtime_before, "Patient 1 runtime changed during recovery publication")
        require(sha256(SCRIPT_PATH) == audit["authorities"]["script_32_sha256"], "Script32 changed during publication")
        require(sha256(require_regular_file(AMENDMENT_RELATIVE)) == AMENDMENT_SHA256, "Amendment changed during publication")
        audit_hash = sha256(audit_path)
        sidecar_hash = sha256(sidecar_path)
        return audit_hash, sidecar_hash
    except BaseException:
        if sidecar_published:
            try:
                sidecar_path.unlink()
            except OSError:
                pass
        if audit_published:
            try:
                audit_path.unlink()
            except OSError:
                pass
        if sidecar_staging is not None:
            try:
                if sidecar_staging.exists() or sidecar_staging.is_symlink():
                    sidecar_staging.unlink()
            except OSError:
                pass
        try:
            if audit_staging.exists() or audit_staging.is_symlink():
                audit_staging.unlink()
        except OSError:
            pass
        raise


def print_summary(status: str, audit_hash: str, accepted: bool) -> None:
    print("PHASE C PATIENT 1 FORENSIC RECOVERY AUDIT")
    print()
    print(f"Status: {status}")
    passed = status == "PASS"
    print(f"Runtime files: {88 if passed else 'UNAVAILABLE'}")
    print(f"Inner bundles: {80 if passed else 'UNAVAILABLE'}")
    print(f"Successful inner bundles: {80 if passed else 'UNAVAILABLE'}")
    print(f"OOF identities per candidate: {97 if passed else 'UNAVAILABLE'}")
    print(f"Recomputed selected model: {'PLS_N15' if passed else 'UNAVAILABLE'}")
    print(f"Recomputed selected n_components: {15 if passed else 'UNAVAILABLE'}")
    print(f"Serialization defect confirmed: {status == 'PASS'}")
    print(f"Selection evidence coherent: {status == 'PASS'}")
    print(f"Selection lock chain valid: {status == 'PASS'}")
    print(f"Reference-free final predictions: {20 if passed else 'UNAVAILABLE'}")
    print(f"Prediction vector hash valid: {status == 'PASS'}")
    print(f"Final-validation identity hash valid: {status == 'PASS'}")
    print(f"Patient prediction lock valid: {status == 'PASS'}")
    print("Final-validation reference loaded: False")
    print("Final-validation performance calculated: False")
    print(f"Runtime modified: {'False' if passed else 'UNKNOWN'}")
    print(f"Patient 1 accepted without rerun: {accepted}")
    print(f"Recovery audit SHA-256: {audit_hash}")
    print("STOP.")


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args:
        print(f"ERROR: Script32 accepts no arguments; received {args!r}")
        print_summary("FAIL", "UNAVAILABLE", False)
        return 2
    try:
        audit_path = project_path(AUDIT_RELATIVE)
        sidecar_path = project_path(SIDECAR_RELATIVE)
        require(not audit_path.exists() and not audit_path.is_symlink(), "Recovery audit target already exists")
        require(not sidecar_path.exists() and not sidecar_path.is_symlink(), "Recovery sidecar target already exists")
        audit, runtime_before = build_recovery_audit()
        require(all(value == expected for value, expected in zip(ZERO_ACTIVITY.values(), (0, 0, 0, False, False, 0), strict=True)), "Prohibited recovery activity counter changed")
        audit_hash, _ = publish_recovery_artifacts(audit, runtime_before)
    except BaseException as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print_summary("FAIL", "UNAVAILABLE", False)
        return 1
    print_summary("PASS", audit_hash, True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
