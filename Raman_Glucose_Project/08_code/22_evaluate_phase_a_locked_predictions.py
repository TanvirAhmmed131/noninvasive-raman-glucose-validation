#!/usr/bin/env python3
"""Preflight or explicitly evaluate the locked Phase A prediction package.

``--preflight`` remains reference-isolated and calculates no performance.
``--evaluate`` first reruns the complete preflight and verifies both governing
document hashes. Only a fully passing evaluation gate may load reference
glucose and execute the frozen Phase A metrics and bootstrap.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PHASE_A_RELATIVE = Path("05_modeling/participant_disjoint_nested_cv_phase_a")
PHASE_A_ROOT = PROJECT_ROOT / PHASE_A_RELATIVE
PROTOCOL_RELATIVE = Path("02_audit/phase_a_final_evaluation_protocol.md")
PROTOCOL_PATH = PROJECT_ROOT / PROTOCOL_RELATIVE
CI_AMENDMENT_RELATIVE = Path("02_audit/phase_a_final_evaluation_ci_amendment_01.md")
CI_AMENDMENT_PATH = PROJECT_ROOT / CI_AMENDMENT_RELATIVE
SCRIPT_RELATIVE = Path("08_code/22_evaluate_phase_a_locked_predictions.py")
SCRIPT_PATH = PROJECT_ROOT / SCRIPT_RELATIVE
PREFLIGHT_RELATIVE = PHASE_A_RELATIVE / "phase_a_final_evaluation_preflight.json"
PREFLIGHT_PATH = PROJECT_ROOT / PREFLIGHT_RELATIVE
OUTER_MANIFEST_RELATIVE = Path("02_audit/participant_disjoint_outer_fold_manifest.csv")
OUTER_MANIFEST_PATH = PROJECT_ROOT / OUTER_MANIFEST_RELATIVE
METADATA_RELATIVE = Path("01_raw_extracted/metadata.csv")
METADATA_PATH = PROJECT_ROOT / METADATA_RELATIVE
FINAL_EVALUATION_RELATIVE = PHASE_A_RELATIVE / "final_evaluation"
FINAL_EVALUATION_PATH = PROJECT_ROOT / FINAL_EVALUATION_RELATIVE

EXPECTED_PROTOCOL_SHA256 = "5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18"
EXPECTED_CI_AMENDMENT_SHA256 = "bd8a50e89730482f2ac380410317f534b8040a5b2d1972eca3d5dfba6c250fa2"
PRE_EXTENSION_SCRIPT_SHA256 = "85fe6597f9e910545d403953a7ddcfacc02ab8667df50687dd63f2239aa06efa"

EXPECTED_FOLD_COUNTS = {1: 718, 2: 900, 3: 936, 4: 843, 5: 944}
EXPECTED_TOTAL = 4341
EXPECTED_PATIENTS = 35
EXPECTED_PATIENTS_PER_FOLD = 7
EXPECTED_FOLD_LOCK_HASHES = {
    1: "25968ee9cf083c31759fbe0d672abdea35a7a6e0e755b4bd2f8544a63c525470",
    2: "8e30364c34ffeb5ebaf5300ca040a7869dcbc9bbb6f3fc4e131e10a7888e6588",
    3: "7efab09eb8e4fd91d2378d55a231fb072658def0d5c187cbd82416b447aed558",
    4: "e3593b4cef3170c0fa346dd6629298492523da7a97acb81e23c194cf60d11edf",
    5: "92d2bdf2893b9026dd9b98c2db3235bebb4ea8430e9e9683717bf1811033458b",
}
EXPECTED_SELECTIONS = {
    1: ("PP00_RAW_MC__DUMMY_MEAN", "PP00_RAW_MC", "DUMMY_MEAN"),
    2: ("PP01_SG15P1_MC__RIDGE_A0100", "PP01_SG15P1_MC", "RIDGE_A0100"),
    3: ("PP01_SG15P1_MC__SVR_C01_E02", "PP01_SG15P1_MC", "SVR_C01_E02"),
    4: ("PP03_SG15P1_EMSC6_MC__PLS_N06", "PP03_SG15P1_EMSC6_MC", "PLS_N06"),
    5: ("PP03_SG15P1_EMSC6_MC__PLS_N02", "PP03_SG15P1_EMSC6_MC", "PLS_N02"),
}
EXPECTED_FINAL_LOCK_PATHS = {
    "02_audit/model_implementation_hashes.sha256",
    "02_audit/model_protocol_hashes.sha256",
    "02_audit/participant_disjoint_validation_hashes.sha256",
    "02_audit/preprocessing_implementation_hashes.sha256",
    "02_audit/preprocessing_protocol_hashes.sha256",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_candidate_summary.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_failure_log.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_fit_ledger.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_patient_metrics.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv",
    "08_code/20_run_nested_cv_phase_a.py",
    "08_code/raman_models.py",
    "08_code/raman_preprocessing.py",
}
EXPECTED_PHASE_HASH_PATHS = {
    "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json",
    "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_fit_ledger.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_patient_metrics.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_candidate_summary.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/inner_failure_log.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json",
    "05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_execution_report.md",
}
EXPECTED_RUN_SOURCE_HASH_COUNT = 38
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20260804
CONSISTENCY_RTOL = 1e-12
CONSISTENCY_ATOL = 1e-12

PREDICTION_COLUMNS = (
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
SELECTION_COLUMNS = (
    "outer_fold",
    "selection_rank",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "model_family",
    "selected_after_development_refit",
    "fallback_reason",
)
REFIT_COLUMNS = (
    "outer_fold",
    "attempt_rank",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "development_refit_success",
    "outer_prediction_success",
    "preprocessing_state_hash",
    "model_state_hash",
    "failure_code",
    "failure_message",
)
ALIGNMENT_COLUMNS = ("spectrum_id", "source_row", "patient_id", "outer_fold")
METADATA_IDENTIFIER_COLUMNS = ("spectrum_id", "source_row", "patient_id")
PATIENT_METRIC_COLUMNS = (
    "patient_id",
    "outer_fold",
    "n_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
FOLD_METRIC_COLUMNS = (
    "outer_fold",
    "n_patients",
    "n_spectra",
    "pb_mae_mmol_L",
    "pb_rmse_mmol_L",
    "mean_patient_bias_mmol_L",
)
BOOTSTRAP_COLUMNS = (
    "bootstrap_replicate",
    "pb_mae_mmol_L",
    "pb_rmse_mmol_L",
    "mean_patient_bias_mmol_L",
)
FINAL_OUTPUT_NAMES = (
    "phase_a_patient_metrics.csv",
    "phase_a_fold_metrics.csv",
    "phase_a_headline_metrics.json",
    "phase_a_bootstrap_headline_metrics.csv",
    "phase_a_final_evaluation_audit.json",
)
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class PreflightError(RuntimeError):
    """A structural preflight operation could not be completed safely."""


class AuditRecorder:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def add(
        self,
        category: str,
        name: str,
        expected: Any,
        observed: Any,
        passed: bool,
        details: str = "",
    ) -> bool:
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
        return bool(passed)

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(row["status"] == "PASS" for row in self.checks)


def json_safe(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    return value


def json_numbers_are_finite(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return True
    if isinstance(value, (int, float, np.number)):
        return bool(np.isfinite(value))
    if isinstance(value, dict):
        return all(json_numbers_are_finite(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(json_numbers_are_finite(item) for item in value)
    return True


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    if not isinstance(document, dict):
        raise PreflightError(f"Expected a JSON object: {path}")
    return document


def as_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return str(value).strip().lower() in {"true", "1", "yes"}


def relative_string(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def read_hash_sidecar(path: Path) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            raise PreflightError(f"Malformed SHA-256 sidecar line {line_number}: {path}")
        expected_hash, relative = parts
        if not SHA256_PATTERN.fullmatch(expected_hash) or not relative:
            raise PreflightError(f"Malformed SHA-256 sidecar entry at line {line_number}: {path}")
        entries.append((expected_hash, relative))
    if not entries:
        raise PreflightError(f"Empty SHA-256 sidecar: {path}")
    return entries


def verify_hash_entries(entries: list[tuple[str, str]]) -> tuple[bool, list[str]]:
    failures: list[str] = []
    if not entries:
        return False, ["hash entry collection is empty"]
    seen: set[str] = set()
    project_resolved = PROJECT_ROOT.resolve()
    for expected_hash, relative in entries:
        if relative in seen:
            failures.append(f"duplicate sidecar path: {relative}")
            continue
        seen.add(relative)
        source = (PROJECT_ROOT / Path(relative)).resolve()
        try:
            source.relative_to(project_resolved)
        except ValueError:
            failures.append(f"path escapes project root: {relative}")
            continue
        if not source.is_file():
            failures.append(f"missing: {relative}")
        elif sha256(source) != expected_hash:
            failures.append(f"hash mismatch: {relative}")
    return not failures, failures


def require_exact_columns(path: Path, expected: tuple[str, ...]) -> pd.DataFrame:
    frame = pd.read_csv(path, float_precision="round_trip")
    if tuple(frame.columns) != expected:
        raise PreflightError(
            f"Schema mismatch for {relative_string(path)}: expected {list(expected)}, "
            f"observed {list(frame.columns)}"
        )
    return frame


def blank_or_missing(frame: pd.DataFrame, columns: tuple[str, ...]) -> bool:
    if frame.loc[:, columns].isna().any().any():
        return True
    text_columns = [column for column in columns if frame[column].dtype == object]
    return any(frame[column].astype(str).str.strip().eq("").any() for column in text_columns)


def require_integral_values(
    audit: AuditRecorder,
    category: str,
    check_name: str,
    values: pd.Series,
) -> np.ndarray:
    numeric = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    valid = bool(
        np.isfinite(numeric).all()
        and np.equal(numeric, np.trunc(numeric)).all()
    )
    audit.add(category, check_name, True, valid, valid)
    if not valid:
        raise PreflightError(f"Non-finite or non-integral identifier values: {check_name}")
    return numeric.astype(np.int64)


def atomic_write_json(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(
                document,
                handle,
                indent=2,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            )
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_csv(path: Path, frame: pd.DataFrame, columns: tuple[str, ...]) -> None:
    if tuple(frame.columns) != columns:
        raise PreflightError(
            f"Refusing to write unexpected CSV schema for {path.name}: "
            f"{list(frame.columns)}"
        )
    with path.open("w", encoding="utf-8", newline="") as handle:
        frame.to_csv(
            handle,
            index=False,
            columns=list(columns),
            lineterminator="\n",
            float_format="%.17g",
        )


def validate_protocol(audit: AuditRecorder) -> dict[str, str]:
    if not PROTOCOL_PATH.is_file():
        raise PreflightError(f"Missing protocol: {PROTOCOL_RELATIVE.as_posix()}")
    if not CI_AMENDMENT_PATH.is_file():
        raise PreflightError(f"Missing CI amendment: {CI_AMENDMENT_RELATIVE.as_posix()}")
    protocol_hash = sha256(PROTOCOL_PATH)
    amendment_hash = sha256(CI_AMENDMENT_PATH)
    audit.add(
        "governing protocol",
        "Phase A final-evaluation protocol SHA-256",
        EXPECTED_PROTOCOL_SHA256,
        protocol_hash,
        protocol_hash == EXPECTED_PROTOCOL_SHA256,
    )
    audit.add(
        "governing protocol",
        "Phase A CI Amendment 01 SHA-256",
        EXPECTED_CI_AMENDMENT_SHA256,
        amendment_hash,
        amendment_hash == EXPECTED_CI_AMENDMENT_SHA256,
    )
    protocol_text = PROTOCOL_PATH.read_text(encoding="utf-8")
    protocol_markers = {
        "PB-MAE exact formula": "PB-MAE = (1/P) * sum_p MAE_p",
        "PB-RMSE exact formula": "PB-RMSE = sqrt((1/P) * sum_p MSE_p)",
        "mean patient bias exact formula": "mean patient bias = (1/P) * sum_p BIAS_p",
        "MARD deferred": "MARD: not authorized",
        "range analysis deferred": "Glucose-range performance: not authorized",
        "error grid deferred": "Consensus Error Grid: not authorized",
        "CI blocker": "NOT FROZEN - BLOCKING FULL EVALUATION",
        "patient resampling unit": "patients, not spectra, are the resampling unit",
    }
    for name, marker in protocol_markers.items():
        audit.add("protocol", name, True, marker in protocol_text, marker in protocol_text)
    amendment_text = CI_AMENDMENT_PATH.read_text(encoding="utf-8")
    amendment_markers = {
        "amendment frozen pre-analysis": "FROZEN PRE-ANALYSIS",
        "amendment governing hash": EXPECTED_PROTOCOL_SHA256,
        "amendment replicate count": "Exactly 10,000 bootstrap replicates are required",
        "amendment RNG": "numpy.random.default_rng(20260804)",
        "amendment sorted fold draw": "rng.choice(fold_patient_ids, size=7, replace=True)",
        "amendment quantile rule": 'numpy.quantile(values, [0.025, 0.975], method="linear")',
        "amendment invalid-replicate stop": "do not redraw a replacement replicate",
        "amendment interpretation boundary": "not be described as full pipeline-retraining uncertainty",
    }
    for name, marker in amendment_markers.items():
        audit.add("CI amendment", name, True, marker in amendment_text, marker in amendment_text)
    return {
        "core_patient_balanced_metrics": "EXACT_FROZEN_DEFINITIONS_PRESENT",
        "pooled_mae_rmse": "SECONDARY_DEFINITIONS_FROZEN_PRE_EVALUATION",
        "mard": "DEFERRED_EXACT_DENOMINATOR_AND_ZERO_RULE_NOT_FROZEN",
        "glucose_range_performance": "DEFERRED_BOUNDARIES_NOT_FROZEN",
        "consensus_error_grid": "DEFERRED_IMPLEMENTATION_NOT_FROZEN",
        "confidence_intervals": "FROZEN_BY_CI_AMENDMENT_01",
    }


def validate_lock_hierarchy(audit: AuditRecorder) -> tuple[dict[str, Any], dict[str, Any]]:
    final_lock_path = PHASE_A_ROOT / "outer_prediction_lock_manifest.json"
    phase_hashes_path = PHASE_A_ROOT / "phase_a_hashes.sha256"
    run_manifest_path = PHASE_A_ROOT / "run_manifest.json"
    for path in (final_lock_path, phase_hashes_path, run_manifest_path):
        if not path.is_file():
            raise PreflightError(f"Missing required lock artifact: {relative_string(path)}")

    final_lock = read_json(final_lock_path)
    run_manifest = read_json(run_manifest_path)

    observed_locks = {int(key): str(value) for key, value in final_lock.get("outer_fold_locks", {}).items()}
    audit.add(
        "lock hierarchy",
        "final manifest contains exact five expected fold-lock hashes",
        EXPECTED_FOLD_LOCK_HASHES,
        observed_locks,
        observed_locks == EXPECTED_FOLD_LOCK_HASHES,
    )
    audit.add(
        "lock hierarchy",
        "final lock states that reference glucose is absent",
        False,
        final_lock.get("reference_glucose_included"),
        final_lock.get("reference_glucose_included") is False,
    )
    audit.add(
        "lock hierarchy",
        "final lock states that outer metrics were not calculated",
        False,
        final_lock.get("outer_metrics_calculated"),
        final_lock.get("outer_metrics_calculated") is False,
    )

    governed_entries = [
        (str(expected_hash), str(relative))
        for relative, expected_hash in final_lock.get("hashes", {}).items()
    ]
    governed_paths = {relative for _expected_hash, relative in governed_entries}
    audit.add(
        "lock hierarchy",
        "final lock manifest contains the exact governed path set",
        sorted(EXPECTED_FINAL_LOCK_PATHS),
        sorted(governed_paths),
        governed_paths == EXPECTED_FINAL_LOCK_PATHS,
    )
    governed_ok, governed_failures = verify_hash_entries(governed_entries)
    audit.add(
        "lock hierarchy",
        "all final lock-manifest governed hashes match",
        True,
        governed_ok,
        governed_ok,
        "; ".join(governed_failures),
    )

    phase_entries = read_hash_sidecar(phase_hashes_path)
    phase_paths = {relative for _expected_hash, relative in phase_entries}
    audit.add(
        "lock hierarchy",
        "final Phase A hash sidecar contains the exact governed path set",
        sorted(EXPECTED_PHASE_HASH_PATHS),
        sorted(phase_paths),
        phase_paths == EXPECTED_PHASE_HASH_PATHS,
    )
    phase_ok, phase_failures = verify_hash_entries(phase_entries)
    audit.add(
        "lock hierarchy",
        "all final Phase A hash-sidecar entries match",
        True,
        phase_ok,
        phase_ok,
        "; ".join(phase_failures),
    )

    source_entries = [
        (str(expected_hash), str(relative))
        for relative, expected_hash in run_manifest.get("source_hashes", {}).items()
    ]
    audit.add(
        "lock hierarchy",
        "run manifest contains the frozen number of source hashes",
        EXPECTED_RUN_SOURCE_HASH_COUNT,
        len(source_entries),
        len(source_entries) == EXPECTED_RUN_SOURCE_HASH_COUNT,
    )
    source_ok, source_failures = verify_hash_entries(source_entries)
    audit.add(
        "lock hierarchy",
        "all run-manifest frozen source hashes match",
        True,
        source_ok,
        source_ok,
        "; ".join(source_failures),
    )
    return final_lock, run_manifest


def validate_top_level_selection_records(
    audit: AuditRecorder,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    selected_path = PHASE_A_ROOT / "outer_selected_configurations.csv"
    refit_path = PHASE_A_ROOT / "outer_refit_audit.csv"
    selected = require_exact_columns(selected_path, SELECTION_COLUMNS)
    refit = require_exact_columns(refit_path, REFIT_COLUMNS)

    selected_fold_values = require_integral_values(audit, "selection", "top-level selection fold identifiers are integral", selected["outer_fold"])
    selected_folds = sorted(selected_fold_values.tolist())
    audit.add("selection", "one final selected-configuration row per fold", [1, 2, 3, 4, 5], selected_folds, selected_folds == [1, 2, 3, 4, 5])
    selection_flags = selected["selected_after_development_refit"].map(as_bool)
    audit.add("selection", "all final selections succeeded after development refit", True, bool(selection_flags.all()), bool(selection_flags.all()))
    audit.add("selection", "all final selection ranks are one", True, bool(pd.to_numeric(selected["selection_rank"], errors="coerce").eq(1).all()), bool(pd.to_numeric(selected["selection_rank"], errors="coerce").eq(1).all()))

    success_mask = refit["development_refit_success"].map(as_bool) & refit["outer_prediction_success"].map(as_bool)
    successful = refit.loc[success_mask].copy()
    successful_fold_values = require_integral_values(audit, "refit", "successful top-level refit fold identifiers are integral", successful["outer_fold"])
    success_counts = pd.Series(successful_fold_values).value_counts().sort_index().to_dict()
    expected_success_counts = {fold: 1 for fold in range(1, 6)}
    audit.add("refit", "exactly one successful final refit/prediction row per fold", expected_success_counts, success_counts, success_counts == expected_success_counts)
    return selected, successful


def validate_fold(
    audit: AuditRecorder,
    fold: int,
    final_lock: dict[str, Any],
    selected_top: pd.DataFrame,
    successful_refit_top: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    checkpoint = PHASE_A_ROOT / "checkpoints" / f"outer_fold_{fold:02d}"
    prediction_path = checkpoint / "outer_predictions_unreferenced.csv"
    lock_path = checkpoint / "outer_prediction_lock.sha256"
    state_path = checkpoint / "checkpoint_state.json"
    selection_path = checkpoint / "outer_selection.json"
    refit_path = checkpoint / "outer_refit_audit.json"
    for path in (prediction_path, lock_path, state_path, selection_path, refit_path):
        if not path.is_file():
            raise PreflightError(f"Missing fold {fold} artifact: {relative_string(path)}")

    actual_lock_hash = sha256(lock_path)
    expected_lock_hash = EXPECTED_FOLD_LOCK_HASHES[fold]
    audit.add("fold lock", f"fold {fold} lock-sidecar SHA-256", expected_lock_hash, actual_lock_hash, actual_lock_hash == expected_lock_hash)
    audit.add(
        "fold lock",
        f"fold {fold} lock matches final lock manifest",
        expected_lock_hash,
        str(final_lock.get("outer_fold_locks", {}).get(str(fold), "")),
        str(final_lock.get("outer_fold_locks", {}).get(str(fold), "")) == expected_lock_hash,
    )
    lock_entries = read_hash_sidecar(lock_path)
    lock_ok, lock_failures = verify_hash_entries(lock_entries)
    audit.add("fold lock", f"fold {fold} sidecar entries all match", True, lock_ok, lock_ok, "; ".join(lock_failures))

    state = read_json(state_path)
    selection = read_json(selection_path)
    refit = read_json(refit_path)
    expected_candidate, expected_pipeline, expected_model = EXPECTED_SELECTIONS[fold]

    audit.add("checkpoint", f"fold {fold} checkpoint status", "COMPLETE_AND_LOCKED", state.get("status"), state.get("status") == "COMPLETE_AND_LOCKED")
    audit.add("checkpoint", f"fold {fold} checkpoint identity", fold, state.get("outer_fold"), int(state.get("outer_fold", -1)) == fold)
    audit.add("checkpoint", f"fold {fold} completed inner-fold count", 4, state.get("inner_folds_completed"), int(state.get("inner_folds_completed", -1)) == 4)
    audit.add("checkpoint", f"fold {fold} checkpoint prediction count", EXPECTED_FOLD_COUNTS[fold], state.get("outer_prediction_count"), int(state.get("outer_prediction_count", -1)) == EXPECTED_FOLD_COUNTS[fold])
    audit.add("checkpoint", f"fold {fold} checkpoint lock hash", expected_lock_hash, state.get("outer_prediction_lock_sha256"), state.get("outer_prediction_lock_sha256") == expected_lock_hash)

    selected_identity = (
        str(selection.get("selected_joint_candidate_id", "")),
        str(selection.get("selected_pipeline_id", "")),
        str(selection.get("selected_model_config_id", "")),
    )
    audit.add("selection", f"fold {fold} frozen selected identity", list(EXPECTED_SELECTIONS[fold]), list(selected_identity), selected_identity == EXPECTED_SELECTIONS[fold])
    audit.add("selection", f"fold {fold} selected rank", 1, selection.get("selected_rank"), int(selection.get("selected_rank", -1)) == 1)
    ranking = selection.get("ranking", [])
    rank_index = int(selection.get("selected_rank", 0)) - 1
    ranked_identity = str(ranking[rank_index].get("joint_candidate_id", "")) if 0 <= rank_index < len(ranking) and isinstance(ranking[rank_index], dict) else ""
    audit.add("selection", f"fold {fold} selected ID agrees with frozen ranking", expected_candidate, ranked_identity, ranked_identity == expected_candidate)
    audit.add("selection", f"fold {fold} checkpoint and selection selected ID agree", expected_candidate, state.get("selected_joint_candidate_id"), state.get("selected_joint_candidate_id") == expected_candidate)

    attempts = refit.get("attempts", [])
    successful_attempts = [
        row for row in attempts
        if isinstance(row, dict)
        and as_bool(row.get("development_refit_success"))
        and as_bool(row.get("outer_prediction_success"))
    ]
    audit.add("refit", f"fold {fold} has exactly one successful refit/prediction attempt", 1, len(successful_attempts), len(successful_attempts) == 1)
    if len(successful_attempts) != 1:
        raise PreflightError(f"Fold {fold} does not have exactly one successful refit attempt.")
    successful_attempt = successful_attempts[0]
    attempt_identity = (
        str(successful_attempt.get("joint_candidate_id", "")),
        str(successful_attempt.get("pipeline_id", "")),
        str(successful_attempt.get("model_config_id", "")),
    )
    audit.add("refit", f"fold {fold} successful refit identity", list(EXPECTED_SELECTIONS[fold]), list(attempt_identity), attempt_identity == EXPECTED_SELECTIONS[fold])

    top_selected_rows = selected_top.loc[pd.to_numeric(selected_top["outer_fold"], errors="coerce").eq(fold)]
    top_refit_rows = successful_refit_top.loc[pd.to_numeric(successful_refit_top["outer_fold"], errors="coerce").eq(fold)]
    top_selected_identity = (
        str(top_selected_rows.iloc[0]["joint_candidate_id"]),
        str(top_selected_rows.iloc[0]["pipeline_id"]),
        str(top_selected_rows.iloc[0]["model_config_id"]),
    ) if len(top_selected_rows) == 1 else ("", "", "")
    top_refit_identity = (
        str(top_refit_rows.iloc[0]["joint_candidate_id"]),
        str(top_refit_rows.iloc[0]["pipeline_id"]),
        str(top_refit_rows.iloc[0]["model_config_id"]),
    ) if len(top_refit_rows) == 1 else ("", "", "")
    audit.add("selection", f"fold {fold} top-level selection agrees", list(EXPECTED_SELECTIONS[fold]), list(top_selected_identity), top_selected_identity == EXPECTED_SELECTIONS[fold])
    audit.add("refit", f"fold {fold} top-level successful refit agrees", list(EXPECTED_SELECTIONS[fold]), list(top_refit_identity), top_refit_identity == EXPECTED_SELECTIONS[fold])

    predictions = require_exact_columns(prediction_path, PREDICTION_COLUMNS)
    row_count = len(predictions)
    audit.add("predictions", f"fold {fold} prediction row count", EXPECTED_FOLD_COUNTS[fold], row_count, row_count == EXPECTED_FOLD_COUNTS[fold])
    observed_fold_values = require_integral_values(audit, "predictions", f"fold {fold} outer_fold identifiers are integral", predictions["outer_fold"])
    require_integral_values(audit, "predictions", f"fold {fold} source_row identifiers are integral", predictions["source_row"])
    require_integral_values(audit, "predictions", f"fold {fold} patient_id identifiers are integral", predictions["patient_id"])
    observed_folds = sorted(np.unique(observed_fold_values).tolist())
    audit.add("predictions", f"fold {fold} prediction fold identity", [fold], observed_folds, observed_folds == [fold])
    audit.add("predictions", f"fold {fold} spectrum IDs unique", True, bool(predictions["spectrum_id"].is_unique), bool(predictions["spectrum_id"].is_unique))
    audit.add("predictions", f"fold {fold} source rows unique", True, bool(predictions["source_row"].is_unique), bool(predictions["source_row"].is_unique))
    no_duplicate_rows = not predictions.duplicated().any()
    audit.add("predictions", f"fold {fold} has no duplicate rows", True, bool(no_duplicate_rows), bool(no_duplicate_rows))
    no_missing = not blank_or_missing(predictions, PREDICTION_COLUMNS)
    audit.add("predictions", f"fold {fold} has no missing required prediction fields", True, bool(no_missing), bool(no_missing))
    numeric_predictions = pd.to_numeric(predictions["prediction_glucose_mmol_L"], errors="coerce").to_numpy(dtype=float)
    finite_predictions = bool(np.isfinite(numeric_predictions).all())
    audit.add("predictions", f"fold {fold} prediction values are numeric and finite", True, finite_predictions, finite_predictions)
    expected_order = np.arange(1, row_count + 1, dtype=np.int64)
    observed_order = require_integral_values(audit, "predictions", f"fold {fold} prediction_order values are integral", predictions["prediction_order"])
    sequential_order = bool(np.array_equal(observed_order, expected_order))
    audit.add("predictions", f"fold {fold} prediction order is one-based sequential", True, sequential_order, sequential_order)

    identity_columns = {
        "selected_joint_candidate_id": expected_candidate,
        "selected_pipeline_id": expected_pipeline,
        "selected_model_config_id": expected_model,
        "preprocessing_state_hash": str(successful_attempt.get("preprocessing_state_hash", "")),
        "model_state_hash": str(successful_attempt.get("model_state_hash", "")),
    }
    for column, expected_value in identity_columns.items():
        observed_values = sorted(predictions[column].astype(str).unique().tolist())
        passed = observed_values == [expected_value]
        audit.add("prediction identity", f"fold {fold} {column} agrees with selection/refit", [expected_value], observed_values, passed)

    if len(top_refit_rows) == 1:
        for column in ("preprocessing_state_hash", "model_state_hash"):
            top_hash = str(top_refit_rows.iloc[0][column])
            expected_hash = str(successful_attempt.get(column, ""))
            audit.add("refit", f"fold {fold} top-level {column} agrees with checkpoint refit", expected_hash, top_hash, top_hash == expected_hash)

    fold_summary = {
        "outer_fold": fold,
        "checkpoint_status": str(state.get("status", "")),
        "prediction_file": relative_string(prediction_path),
        "prediction_file_sha256": sha256(prediction_path),
        "prediction_rows": row_count,
        "unique_spectra": int(predictions["spectrum_id"].nunique()),
        "unique_patients": int(predictions["patient_id"].nunique()),
        "selected_joint_candidate_id": expected_candidate,
        "preprocessing_state_hash": str(successful_attempt.get("preprocessing_state_hash", "")),
        "model_state_hash": str(successful_attempt.get("model_state_hash", "")),
        "lock_sidecar_sha256": actual_lock_hash,
        "lock_sidecar_sha256_matches_expected": actual_lock_hash == expected_lock_hash,
        "lock_entries_verified": lock_ok,
    }
    return predictions, fold_summary


def validate_global_predictions_and_manifests(
    audit: AuditRecorder,
    per_fold_predictions: list[pd.DataFrame],
) -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    consolidated_path = PHASE_A_ROOT / "outer_test_predictions_locked.csv"
    consolidated = require_exact_columns(consolidated_path, PREDICTION_COLUMNS)
    concatenated = pd.concat(per_fold_predictions, ignore_index=True)
    consolidated_sorted = consolidated.sort_values("source_row", kind="mergesort").reset_index(drop=True)
    concatenated_sorted = concatenated.sort_values("source_row", kind="mergesort").reset_index(drop=True)
    exact_union = consolidated_sorted.equals(concatenated_sorted)
    audit.add("global predictions", "consolidated predictions equal exact union of five fold files", True, exact_union, exact_union)

    total = len(consolidated)
    unique_spectra = int(consolidated["spectrum_id"].nunique())
    unique_source_rows = int(consolidated["source_row"].nunique())
    unique_patients = int(consolidated["patient_id"].nunique())
    audit.add("global predictions", "total prediction rows", EXPECTED_TOTAL, total, total == EXPECTED_TOTAL)
    audit.add("global predictions", "globally unique spectrum IDs", EXPECTED_TOTAL, unique_spectra, unique_spectra == EXPECTED_TOTAL)
    audit.add("global predictions", "globally unique source rows", EXPECTED_TOTAL, unique_source_rows, unique_source_rows == EXPECTED_TOTAL)
    audit.add("global predictions", "unique patients", EXPECTED_PATIENTS, unique_patients, unique_patients == EXPECTED_PATIENTS)
    no_duplicate_rows = not consolidated.duplicated().any()
    audit.add("global predictions", "no duplicate consolidated prediction rows", True, bool(no_duplicate_rows), bool(no_duplicate_rows))
    no_missing = not blank_or_missing(consolidated, PREDICTION_COLUMNS)
    audit.add("global predictions", "no missing consolidated prediction fields", True, bool(no_missing), bool(no_missing))
    numeric_predictions = pd.to_numeric(consolidated["prediction_glucose_mmol_L"], errors="coerce").to_numpy(dtype=float)
    finite_predictions = bool(np.isfinite(numeric_predictions).all())
    audit.add("global predictions", "all consolidated prediction values are numeric and finite", True, finite_predictions, finite_predictions)

    consolidated_fold_values = require_integral_values(audit, "global predictions", "consolidated outer_fold identifiers are integral", consolidated["outer_fold"])
    consolidated_patient_values = require_integral_values(audit, "global predictions", "consolidated patient_id identifiers are integral", consolidated["patient_id"])
    consolidated_source_values = require_integral_values(audit, "global predictions", "consolidated source_row identifiers are integral", consolidated["source_row"])
    observed_counts = {int(fold): int(count) for fold, count in pd.Series(consolidated_fold_values).value_counts().sort_index().to_dict().items()}
    audit.add("global predictions", "fold prediction counts", EXPECTED_FOLD_COUNTS, observed_counts, observed_counts == EXPECTED_FOLD_COUNTS)
    patient_fold_counts = pd.DataFrame(
        {"patient_numeric": consolidated_patient_values, "outer_fold_numeric": consolidated_fold_values}
    ).groupby("patient_numeric")["outer_fold_numeric"].nunique()
    patients_one_fold = bool(len(patient_fold_counts) == EXPECTED_PATIENTS and patient_fold_counts.eq(1).all())
    audit.add("global predictions", "each patient belongs to exactly one outer-test fold", True, patients_one_fold, patients_one_fold)
    complete_source_rows = sorted(consolidated_source_values.tolist()) == list(range(EXPECTED_TOTAL))
    audit.add("global predictions", "source rows are complete zero-based sequence 0 to 4340", True, complete_source_rows, complete_source_rows)

    outer_header = tuple(pd.read_csv(OUTER_MANIFEST_PATH, nrows=0).columns)
    required_manifest_columns = (
        "spectrum_id",
        "source_row",
        "patient_id",
        "outer_test_fold",
        "primary_cohort_included",
        "split_unit",
        "assignment_seed",
    )
    manifest_columns_present = all(column in outer_header for column in required_manifest_columns)
    audit.add("outer manifest", "required frozen manifest columns present", True, manifest_columns_present, manifest_columns_present)
    if not manifest_columns_present:
        raise PreflightError("Frozen outer manifest lacks required structural columns.")
    outer = pd.read_csv(OUTER_MANIFEST_PATH, usecols=list(required_manifest_columns))
    outer = outer.rename(columns={"outer_test_fold": "outer_fold"})
    audit.add("outer manifest", "manifest row count", EXPECTED_TOTAL, len(outer), len(outer) == EXPECTED_TOTAL)
    audit.add("outer manifest", "manifest spectrum IDs unique", True, bool(outer["spectrum_id"].is_unique), bool(outer["spectrum_id"].is_unique))
    audit.add("outer manifest", "manifest source rows unique", True, bool(outer["source_row"].is_unique), bool(outer["source_row"].is_unique))
    primary_included = bool(outer["primary_cohort_included"].map(as_bool).all())
    audit.add("outer manifest", "all manifest spectra are in primary cohort", True, primary_included, primary_included)
    split_unit_ok = sorted(outer["split_unit"].astype(str).unique().tolist()) == ["patient_id"]
    audit.add("outer manifest", "split unit is patient_id", ["patient_id"], sorted(outer["split_unit"].astype(str).unique().tolist()), split_unit_ok)
    seeds = sorted(pd.to_numeric(outer["assignment_seed"], errors="coerce").dropna().astype(int).unique().tolist())
    audit.add("outer manifest", "outer assignment seed", [20260804], seeds, seeds == [20260804])

    prediction_keys = consolidated.loc[:, ALIGNMENT_COLUMNS].copy()
    manifest_keys = outer.loc[:, ALIGNMENT_COLUMNS].copy()
    for label, frame in (("prediction", prediction_keys), ("manifest", manifest_keys)):
        frame["spectrum_id"] = frame["spectrum_id"].astype(str)
        for column in ("source_row", "patient_id", "outer_fold"):
            frame[column] = require_integral_values(
                audit,
                "outer manifest",
                f"{label} {column} values are integral for alignment",
                frame[column],
            )
    aligned = prediction_keys.merge(manifest_keys, on=list(ALIGNMENT_COLUMNS), how="outer", indicator=True, validate="one_to_one")
    manifest_alignment = bool(len(aligned) == EXPECTED_TOTAL and aligned["_merge"].eq("both").all())
    audit.add("outer manifest", "prediction identifiers and fold membership exactly match manifest", True, manifest_alignment, manifest_alignment)
    manifest_patient_fold_counts = manifest_keys.groupby("patient_id")["outer_fold"].nunique()
    manifest_patient_disjoint = bool(len(manifest_patient_fold_counts) == EXPECTED_PATIENTS and manifest_patient_fold_counts.eq(1).all())
    audit.add("outer manifest", "manifest assigns every patient to exactly one outer-test fold", True, manifest_patient_disjoint, manifest_patient_disjoint)
    patients_per_fold = {int(key): int(value) for key, value in manifest_keys.groupby("outer_fold")["patient_id"].nunique().to_dict().items()}
    expected_patients_per_fold = {fold: EXPECTED_PATIENTS_PER_FOLD for fold in range(1, 6)}
    audit.add("outer manifest", "each outer fold has seven unique test patients", expected_patients_per_fold, patients_per_fold, patients_per_fold == expected_patients_per_fold)

    with METADATA_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        metadata_header = next(csv.reader(handle))
    reference_column_present_once = metadata_header.count("glucose_mmol_L") == 1
    audit.add("reference mapping", "metadata declares exactly one glucose reference column", True, reference_column_present_once, reference_column_present_once)
    metadata_identifiers = pd.read_csv(METADATA_PATH, usecols=list(METADATA_IDENTIFIER_COLUMNS))
    audit.add("reference mapping", "metadata identifier row count", EXPECTED_TOTAL, len(metadata_identifiers), len(metadata_identifiers) == EXPECTED_TOTAL)
    metadata_unique = not metadata_identifiers.duplicated(list(METADATA_IDENTIFIER_COLUMNS)).any()
    audit.add("reference mapping", "metadata identifier mapping is one-to-one", True, bool(metadata_unique), bool(metadata_unique))

    metadata_keys = metadata_identifiers.copy()
    metadata_keys["spectrum_id"] = metadata_keys["spectrum_id"].astype(str)
    for column in ("source_row", "patient_id"):
        metadata_keys[column] = require_integral_values(
            audit,
            "reference mapping",
            f"metadata {column} values are integral for alignment",
            metadata_keys[column],
        )
    manifest_join_columns = ["spectrum_id", "source_row", "patient_id", "outer_fold"]
    future_reference_map = metadata_keys.merge(
        manifest_keys.loc[:, manifest_join_columns],
        on=["spectrum_id", "source_row", "patient_id"],
        how="outer",
        indicator=True,
        validate="one_to_one",
    )
    metadata_manifest_match = bool(len(future_reference_map) == EXPECTED_TOTAL and future_reference_map["_merge"].eq("both").all())
    audit.add("reference mapping", "metadata identifiers match the frozen fold manifest one-to-one", True, metadata_manifest_match, metadata_manifest_match)
    future_reference_map = future_reference_map.drop(columns="_merge")
    reference_alignment = prediction_keys.merge(
        future_reference_map,
        on=list(ALIGNMENT_COLUMNS),
        how="outer",
        indicator=True,
        validate="one_to_one",
    )
    reference_mapping_integrity = bool(len(reference_alignment) == EXPECTED_TOTAL and reference_alignment["_merge"].eq("both").all())
    audit.add("reference mapping", "every prediction has exactly one future reference mapping by all four identifiers", True, reference_mapping_integrity, reference_mapping_integrity)
    audit.add("reference isolation", "reference glucose values loaded during preflight", False, False, True)
    audit.add("reference isolation", "prediction-reference relationship inspected", False, False, True)

    summary = {
        "fold_prediction_counts": observed_counts,
        "total_prediction_count": total,
        "unique_spectrum_count": unique_spectra,
        "unique_source_row_count": unique_source_rows,
        "unique_patient_count": unique_patients,
        "reference_mapping_integrity": reference_mapping_integrity,
        "reference_column_present": reference_column_present_once,
        "reference_values_loaded": False,
        "outer_manifest_alignment": manifest_alignment,
    }
    return consolidated, summary, future_reference_map


def build_report() -> tuple[dict[str, Any], AuditRecorder, dict[str, pd.DataFrame]]:
    audit = AuditRecorder()
    context: dict[str, pd.DataFrame] = {}
    metric_status: dict[str, str] = {}
    fold_summaries: list[dict[str, Any]] = []
    summary: dict[str, Any] = {
        "fold_prediction_counts": {},
        "total_prediction_count": 0,
        "unique_spectrum_count": 0,
        "unique_source_row_count": 0,
        "unique_patient_count": 0,
        "reference_mapping_integrity": False,
        "reference_column_present": False,
        "reference_values_loaded": False,
        "outer_manifest_alignment": False,
    }

    required_paths = [
        PHASE_A_ROOT,
        OUTER_MANIFEST_PATH,
        METADATA_PATH,
        PROTOCOL_PATH,
        CI_AMENDMENT_PATH,
        SCRIPT_PATH,
    ]
    for path in required_paths:
        audit.add("filesystem", f"required path exists: {relative_string(path)}", True, path.exists(), path.exists())

    try:
        metric_status = validate_protocol(audit)
        final_lock, _run_manifest = validate_lock_hierarchy(audit)
        selected_top, successful_refit_top = validate_top_level_selection_records(audit)
        per_fold_predictions: list[pd.DataFrame] = []
        for fold in range(1, 6):
            predictions, fold_summary = validate_fold(
                audit,
                fold,
                final_lock,
                selected_top,
                successful_refit_top,
            )
            per_fold_predictions.append(predictions)
            fold_summaries.append(fold_summary)
        observed_checkpoint_folds = sorted(int(row["outer_fold"]) for row in fold_summaries)
        audit.add(
            "checkpoint",
            "five checkpoint fold identities are present and unique",
            [1, 2, 3, 4, 5],
            observed_checkpoint_folds,
            observed_checkpoint_folds == [1, 2, 3, 4, 5],
        )
        consolidated, summary, future_reference_map = validate_global_predictions_and_manifests(
            audit, per_fold_predictions
        )
        context = {
            "locked_predictions": consolidated,
            "future_reference_map": future_reference_map,
        }
    except Exception as exc:  # Report structural failures without entering an evaluation path.
        audit.add("preflight", "preflight completed without structural exception", True, False, False, f"{type(exc).__name__}: {exc}")
    else:
        audit.add("preflight", "preflight completed without structural exception", True, True, True)

    audit.add("safety", "performance metrics calculated", False, False, True)
    audit.add("safety", "patient errors written", False, False, True)
    audit.add("safety", "residuals written", False, False, True)
    audit.add("safety", "confidence intervals calculated", False, False, True)
    audit.add("safety", "Phase B comparison calculated", False, False, True)
    audit.add("safety", "Phase D association calculated", False, False, True)
    audit.add("safety", "CI Amendment 01 is frozen for later explicit evaluation", True, True, True)

    report = {
        "protocol_version": "1.1",
        "created_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "mode": "PREFLIGHT_ONLY",
        "status": "PASS" if audit.passed else "FAIL",
        "evaluation_readiness": "READY_UNDER_CI_AMENDMENT_01",
        "phase_a_ci_definition_status": "FROZEN_BY_AMENDMENT_01",
        "full_evaluation_authorized": False,
        "performance_metrics_calculated": False,
        "patient_errors_written": False,
        "residuals_written": False,
        "phase_b_comparisons_calculated": False,
        "phase_d_associations_calculated": False,
        "reference_values_loaded": False,
        "paths": {
            "phase_a_package": PHASE_A_RELATIVE.as_posix(),
            "frozen_outer_manifest": OUTER_MANIFEST_RELATIVE.as_posix(),
            "frozen_metadata": METADATA_RELATIVE.as_posix(),
            "evaluation_protocol": PROTOCOL_RELATIVE.as_posix(),
            "ci_amendment": CI_AMENDMENT_RELATIVE.as_posix(),
            "preflight_script": SCRIPT_RELATIVE.as_posix(),
            "preflight_report": PREFLIGHT_RELATIVE.as_posix(),
        },
        "hashes": {
            "evaluation_protocol_sha256": sha256(PROTOCOL_PATH) if PROTOCOL_PATH.is_file() else None,
            "ci_amendment_sha256": sha256(CI_AMENDMENT_PATH) if CI_AMENDMENT_PATH.is_file() else None,
            "preflight_script_sha256": sha256(SCRIPT_PATH) if SCRIPT_PATH.is_file() else None,
        },
        "metric_definition_status": metric_status,
        "expected": {
            "outer_folds": 5,
            "fold_prediction_counts": EXPECTED_FOLD_COUNTS,
            "total_predictions": EXPECTED_TOTAL,
            "unique_patients": EXPECTED_PATIENTS,
            "fold_lock_sidecar_sha256": EXPECTED_FOLD_LOCK_HASHES,
        },
        "summary": summary,
        "folds": fold_summaries,
        "checks": audit.checks,
    }
    return report, audit, context


def require_passing_evaluation_gate(
    report: dict[str, Any],
    audit: AuditRecorder,
    context: dict[str, pd.DataFrame],
) -> None:
    if not audit.passed or report.get("status") != "PASS":
        raise PreflightError(
            "Evaluation gate failed. Reference glucose was not loaded and performance was not calculated."
        )
    if report.get("hashes", {}).get("evaluation_protocol_sha256") != EXPECTED_PROTOCOL_SHA256:
        raise PreflightError("Governing evaluation-protocol hash failed before reference loading.")
    if report.get("hashes", {}).get("ci_amendment_sha256") != EXPECTED_CI_AMENDMENT_SHA256:
        raise PreflightError("Governing CI-amendment hash failed before reference loading.")
    if set(context) != {"locked_predictions", "future_reference_map"}:
        raise PreflightError("Passing preflight did not return the complete reference-isolated context.")
    if FINAL_EVALUATION_PATH.exists():
        raise PreflightError(
            f"Refusing to overwrite existing evaluation directory: "
            f"{FINAL_EVALUATION_RELATIVE.as_posix()}"
        )


def load_reference_join(
    context: dict[str, pd.DataFrame],
    audit: AuditRecorder,
) -> pd.DataFrame:
    reference_columns = (
        "spectrum_id",
        "source_row",
        "patient_id",
        "glucose_mmol_L",
    )
    references = pd.read_csv(
        METADATA_PATH,
        usecols=list(reference_columns),
        float_precision="round_trip",
    )
    audit.add(
        "reference join",
        "loaded reference schema is exact",
        list(reference_columns),
        list(references.columns),
        tuple(references.columns) == reference_columns,
    )
    audit.add(
        "reference join",
        "loaded reference row count",
        EXPECTED_TOTAL,
        len(references),
        len(references) == EXPECTED_TOTAL,
    )
    references["spectrum_id"] = references["spectrum_id"].astype(str)
    references["source_row"] = require_integral_values(
        audit,
        "reference join",
        "reference source_row values are integral",
        references["source_row"],
    )
    references["patient_id"] = require_integral_values(
        audit,
        "reference join",
        "reference patient_id values are integral",
        references["patient_id"],
    )
    reference_unique = not references.duplicated(
        ["spectrum_id", "source_row", "patient_id"]
    ).any()
    audit.add(
        "reference join",
        "reference identifiers are one-to-one",
        True,
        bool(reference_unique),
        bool(reference_unique),
    )
    reference_values = pd.to_numeric(
        references["glucose_mmol_L"], errors="coerce"
    ).to_numpy(dtype=float)
    finite_references = bool(np.isfinite(reference_values).all())
    audit.add(
        "reference join",
        "all reference glucose values are numeric and finite",
        True,
        finite_references,
        finite_references,
    )
    references["glucose_mmol_L"] = reference_values

    future_reference_map = context["future_reference_map"].loc[
        :, ALIGNMENT_COLUMNS
    ].copy()
    reference_with_fold = references.merge(
        future_reference_map,
        on=["spectrum_id", "source_row", "patient_id"],
        how="outer",
        indicator=True,
        validate="one_to_one",
    )
    metadata_fold_integrity = bool(
        len(reference_with_fold) == EXPECTED_TOTAL
        and reference_with_fold["_merge"].eq("both").all()
    )
    audit.add(
        "reference join",
        "reference rows receive exactly one frozen outer fold",
        True,
        metadata_fold_integrity,
        metadata_fold_integrity,
    )
    reference_with_fold = reference_with_fold.drop(columns="_merge")

    locked_predictions = context["locked_predictions"].copy()
    joined = locked_predictions.merge(
        reference_with_fold,
        on=list(ALIGNMENT_COLUMNS),
        how="outer",
        indicator=True,
        validate="one_to_one",
    )
    exact_match = bool(
        len(joined) == EXPECTED_TOTAL and joined["_merge"].eq("both").all()
    )
    audit.add(
        "reference join",
        "locked predictions and references match one-to-one on all four identifiers",
        True,
        exact_match,
        exact_match,
    )
    joined = joined.drop(columns="_merge")
    joined = joined.sort_values("source_row", kind="mergesort").reset_index(drop=True)

    audit.add(
        "reference join",
        "matched evaluation row count",
        EXPECTED_TOTAL,
        len(joined),
        len(joined) == EXPECTED_TOTAL,
    )
    audit.add(
        "reference join",
        "joined spectrum_id values are unique",
        True,
        bool(joined["spectrum_id"].is_unique),
        bool(joined["spectrum_id"].is_unique),
    )
    audit.add(
        "reference join",
        "joined source_row values are unique",
        True,
        bool(joined["source_row"].is_unique),
        bool(joined["source_row"].is_unique),
    )
    predictions = pd.to_numeric(
        joined["prediction_glucose_mmol_L"], errors="coerce"
    ).to_numpy(dtype=float)
    references_joined = pd.to_numeric(
        joined["glucose_mmol_L"], errors="coerce"
    ).to_numpy(dtype=float)
    predictions_finite = bool(np.isfinite(predictions).all())
    references_finite = bool(np.isfinite(references_joined).all())
    audit.add(
        "reference join",
        "joined locked predictions are finite",
        True,
        predictions_finite,
        predictions_finite,
    )
    audit.add(
        "reference join",
        "joined references are finite",
        True,
        references_finite,
        references_finite,
    )
    joined["prediction_glucose_mmol_L"] = predictions
    joined["glucose_mmol_L"] = references_joined
    joined_patients = int(joined["patient_id"].nunique())
    audit.add(
        "reference join",
        "all patients are represented",
        EXPECTED_PATIENTS,
        joined_patients,
        joined_patients == EXPECTED_PATIENTS,
    )
    patient_fold_counts = joined.groupby("patient_id")["outer_fold"].nunique()
    one_fold_each = bool(
        len(patient_fold_counts) == EXPECTED_PATIENTS
        and patient_fold_counts.eq(1).all()
    )
    audit.add(
        "reference join",
        "each patient remains in exactly one frozen outer-test fold",
        True,
        one_fold_each,
        one_fold_each,
    )
    fold_counts = {
        int(fold): int(count)
        for fold, count in joined.groupby("outer_fold").size().to_dict().items()
    }
    audit.add(
        "reference join",
        "joined fold spectrum counts match frozen counts",
        EXPECTED_FOLD_COUNTS,
        fold_counts,
        fold_counts == EXPECTED_FOLD_COUNTS,
    )
    if not audit.passed:
        raise PreflightError(
            "Reference-join integrity failed. No performance was calculated and no output was written."
        )
    return joined


def calculate_authorized_metrics(
    joined: pd.DataFrame,
    audit: AuditRecorder,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    prediction = joined["prediction_glucose_mmol_L"].to_numpy(dtype=float)
    reference = joined["glucose_mmol_L"].to_numpy(dtype=float)
    residual = prediction - reference
    residual_finite = bool(np.isfinite(residual).all())
    audit.add(
        "authorized metrics",
        "all authorized residuals are finite",
        True,
        residual_finite,
        residual_finite,
    )
    if not residual_finite:
        raise PreflightError("Non-finite residual encountered; evaluation stopped.")

    working = joined.loc[:, ["patient_id", "outer_fold"]].copy()
    working["residual"] = residual
    patient_rows: list[dict[str, Any]] = []
    for (patient_id, outer_fold), group in working.groupby(
        ["patient_id", "outer_fold"], sort=True
    ):
        patient_residual = group["residual"].to_numpy(dtype=float)
        patient_mse = float(np.mean(np.square(patient_residual)))
        patient_rows.append(
            {
                "patient_id": int(patient_id),
                "outer_fold": int(outer_fold),
                "n_spectra": int(len(patient_residual)),
                "mae_mmol_L": float(np.mean(np.abs(patient_residual))),
                "mse_mmol2_L2": patient_mse,
                "rmse_mmol_L": float(np.sqrt(patient_mse)),
                "bias_mmol_L": float(np.mean(patient_residual)),
            }
        )
    patient_metrics = pd.DataFrame(patient_rows, columns=PATIENT_METRIC_COLUMNS)
    patient_metrics = patient_metrics.sort_values(
        "patient_id", kind="mergesort"
    ).reset_index(drop=True)
    patient_values_finite = bool(
        np.isfinite(
            patient_metrics[
                [
                    "mae_mmol_L",
                    "mse_mmol2_L2",
                    "rmse_mmol_L",
                    "bias_mmol_L",
                ]
            ].to_numpy(dtype=float)
        ).all()
    )
    audit.add(
        "authorized metrics",
        "patient metric row count",
        EXPECTED_PATIENTS,
        len(patient_metrics),
        len(patient_metrics) == EXPECTED_PATIENTS,
    )
    audit.add(
        "authorized metrics",
        "all patient metrics are finite",
        True,
        patient_values_finite,
        patient_values_finite,
    )
    audit.add(
        "authorized metrics",
        "patient metrics are sorted by patient_id",
        True,
        patient_metrics["patient_id"].tolist()
        == sorted(patient_metrics["patient_id"].tolist()),
        patient_metrics["patient_id"].tolist()
        == sorted(patient_metrics["patient_id"].tolist()),
    )

    pb_mae = float(patient_metrics["mae_mmol_L"].mean())
    pb_rmse = float(np.sqrt(patient_metrics["mse_mmol2_L2"].mean()))
    mean_patient_bias = float(patient_metrics["bias_mmol_L"].mean())
    pooled_mae = float(np.mean(np.abs(residual)))
    pooled_rmse = float(np.sqrt(np.mean(np.square(residual))))
    headline_values = np.asarray(
        [pb_mae, pb_rmse, mean_patient_bias, pooled_mae, pooled_rmse], dtype=float
    )
    headline_finite = bool(np.isfinite(headline_values).all())
    audit.add(
        "authorized metrics",
        "all authorized headline and pooled metrics are finite",
        True,
        headline_finite,
        headline_finite,
    )

    fold_rows: list[dict[str, Any]] = []
    for outer_fold, fold_patients in patient_metrics.groupby("outer_fold", sort=True):
        fold_rows.append(
            {
                "outer_fold": int(outer_fold),
                "n_patients": int(len(fold_patients)),
                "n_spectra": int(fold_patients["n_spectra"].sum()),
                "pb_mae_mmol_L": float(fold_patients["mae_mmol_L"].mean()),
                "pb_rmse_mmol_L": float(
                    np.sqrt(fold_patients["mse_mmol2_L2"].mean())
                ),
                "mean_patient_bias_mmol_L": float(
                    fold_patients["bias_mmol_L"].mean()
                ),
            }
        )
    fold_metrics = pd.DataFrame(fold_rows, columns=FOLD_METRIC_COLUMNS)
    fold_metrics = fold_metrics.sort_values(
        "outer_fold", kind="mergesort"
    ).reset_index(drop=True)
    fold_values_finite = bool(
        np.isfinite(
            fold_metrics[
                [
                    "pb_mae_mmol_L",
                    "pb_rmse_mmol_L",
                    "mean_patient_bias_mmol_L",
                ]
            ].to_numpy(dtype=float)
        ).all()
    )
    audit.add(
        "authorized metrics",
        "fold metric row count",
        5,
        len(fold_metrics),
        len(fold_metrics) == 5,
    )
    audit.add(
        "authorized metrics",
        "all fold metrics are finite",
        True,
        fold_values_finite,
        fold_values_finite,
    )

    direct_pb_mae = float(np.mean(patient_metrics["mae_mmol_L"].to_numpy(float)))
    direct_pb_rmse = float(
        np.sqrt(np.mean(patient_metrics["mse_mmol2_L2"].to_numpy(float)))
    )
    direct_mean_bias = float(
        np.mean(patient_metrics["bias_mmol_L"].to_numpy(float))
    )
    consistency_checks = (
        (
            "mean of 35 patient MAEs equals PB-MAE",
            pb_mae,
            direct_pb_mae,
        ),
        (
            "sqrt mean of 35 patient MSEs equals PB-RMSE",
            pb_rmse,
            direct_pb_rmse,
        ),
        (
            "mean of 35 patient biases equals mean patient bias",
            mean_patient_bias,
            direct_mean_bias,
        ),
    )
    for name, expected, observed in consistency_checks:
        passed = bool(
            np.isclose(
                observed,
                expected,
                rtol=CONSISTENCY_RTOL,
                atol=CONSISTENCY_ATOL,
            )
        )
        audit.add(
            "internal consistency",
            name,
            expected,
            observed,
            passed,
            f"rtol={CONSISTENCY_RTOL}; atol={CONSISTENCY_ATOL}",
        )
    patient_spectrum_sum = int(patient_metrics["n_spectra"].sum())
    fold_spectrum_sum = int(fold_metrics["n_spectra"].sum())
    audit.add(
        "internal consistency",
        "sum of patient spectrum counts",
        EXPECTED_TOTAL,
        patient_spectrum_sum,
        patient_spectrum_sum == EXPECTED_TOTAL,
    )
    audit.add(
        "internal consistency",
        "sum of fold spectrum counts",
        EXPECTED_TOTAL,
        fold_spectrum_sum,
        fold_spectrum_sum == EXPECTED_TOTAL,
    )
    seven_patients_each = bool(fold_metrics["n_patients"].eq(7).all())
    audit.add(
        "internal consistency",
        "each fold has exactly seven patients",
        True,
        seven_patients_each,
        seven_patients_each,
    )
    audit.add(
        "authorization boundary",
        "unauthorized or deferred metrics calculated",
        False,
        False,
        True,
        "MARD, R-squared, slope/intercept, Bland-Altman, glucose-range metrics, and Consensus Error Grid were not calculated.",
    )
    if not audit.passed:
        raise PreflightError("Authorized metric or consistency validation failed.")
    return patient_metrics, fold_metrics, {
        "pb_mae_mmol_L": pb_mae,
        "pb_rmse_mmol_L": pb_rmse,
        "mean_patient_bias_mmol_L": mean_patient_bias,
        "pooled_mae_mmol_L": pooled_mae,
        "pooled_rmse_mmol_L": pooled_rmse,
    }


def bootstrap_headline_metrics(
    patient_metrics: pd.DataFrame,
    audit: AuditRecorder,
) -> tuple[pd.DataFrame, dict[str, tuple[float, float]]]:
    required_patient_values = patient_metrics[
        ["mae_mmol_L", "mse_mmol2_L2", "bias_mmol_L"]
    ].to_numpy(dtype=float)
    patient_inputs_finite = bool(np.isfinite(required_patient_values).all())
    audit.add(
        "bootstrap",
        "all patient-level bootstrap inputs are finite",
        True,
        patient_inputs_finite,
        patient_inputs_finite,
    )
    if not patient_inputs_finite:
        raise PreflightError("Bootstrap inputs are not finite; evaluation stopped.")

    patient_lookup = patient_metrics.set_index("patient_id", verify_integrity=True)
    fold_patient_ids: dict[int, np.ndarray] = {}
    for fold in range(1, 6):
        identifiers = np.sort(
            patient_metrics.loc[
                patient_metrics["outer_fold"].eq(fold), "patient_id"
            ].to_numpy(dtype=np.int64)
        )
        audit.add(
            "bootstrap",
            f"fold {fold} has seven sorted bootstrap patient IDs",
            7,
            len(identifiers),
            len(identifiers) == 7,
        )
        if len(identifiers) != 7:
            raise PreflightError(f"Fold {fold} does not have seven bootstrap patients.")
        fold_patient_ids[fold] = identifiers

    rng = np.random.default_rng(BOOTSTRAP_SEED)
    bootstrap_values = np.empty((BOOTSTRAP_REPLICATES, 3), dtype=np.float64)
    metric_by_patient = {
        int(patient_id): np.asarray(
            [
                float(row["mae_mmol_L"]),
                float(row["mse_mmol2_L2"]),
                float(row["bias_mmol_L"]),
            ],
            dtype=float,
        )
        for patient_id, row in patient_lookup.iterrows()
    }
    for replicate_index in range(BOOTSTRAP_REPLICATES):
        sampled_ids: list[int] = []
        for fold in range(1, 6):
            sampled_ids.extend(
                int(patient_id)
                for patient_id in rng.choice(
                    fold_patient_ids[fold], size=7, replace=True
                )
            )
        if len(sampled_ids) != EXPECTED_PATIENTS:
            raise PreflightError(
                f"Bootstrap replicate {replicate_index + 1} did not contain 35 patient occurrences."
            )
        sampled_quantities = np.vstack(
            [metric_by_patient[patient_id] for patient_id in sampled_ids]
        )
        replicate_metrics = np.asarray(
            [
                np.mean(sampled_quantities[:, 0]),
                np.sqrt(np.mean(sampled_quantities[:, 1])),
                np.mean(sampled_quantities[:, 2]),
            ],
            dtype=float,
        )
        if not np.isfinite(replicate_metrics).all():
            raise PreflightError(
                f"Bootstrap replicate {replicate_index + 1} was invalid; "
                "evaluation stopped without discard or redraw."
            )
        bootstrap_values[replicate_index] = replicate_metrics

    bootstrap_metrics = pd.DataFrame(
        {
            "bootstrap_replicate": np.arange(
                1, BOOTSTRAP_REPLICATES + 1, dtype=np.int64
            ),
            "pb_mae_mmol_L": bootstrap_values[:, 0],
            "pb_rmse_mmol_L": bootstrap_values[:, 1],
            "mean_patient_bias_mmol_L": bootstrap_values[:, 2],
        },
        columns=BOOTSTRAP_COLUMNS,
    )
    bootstrap_finite = bool(
        np.isfinite(
            bootstrap_metrics[
                [
                    "pb_mae_mmol_L",
                    "pb_rmse_mmol_L",
                    "mean_patient_bias_mmol_L",
                ]
            ].to_numpy(dtype=float)
        ).all()
    )
    exact_replicates = bootstrap_metrics["bootstrap_replicate"].tolist() == list(
        range(1, BOOTSTRAP_REPLICATES + 1)
    )
    audit.add(
        "bootstrap",
        "completed bootstrap replicate count",
        BOOTSTRAP_REPLICATES,
        len(bootstrap_metrics),
        len(bootstrap_metrics) == BOOTSTRAP_REPLICATES,
    )
    audit.add(
        "bootstrap",
        "all bootstrap metric rows are finite",
        True,
        bootstrap_finite,
        bootstrap_finite,
    )
    audit.add(
        "bootstrap",
        "bootstrap replicate numbers are exactly 1 through 10000",
        True,
        exact_replicates,
        exact_replicates,
    )
    audit.add(
        "bootstrap",
        "same sampled patient occurrences used for all three metrics",
        True,
        True,
        True,
    )
    audit.add(
        "bootstrap",
        "invalid replicates discarded or redrawn",
        False,
        False,
        True,
    )
    if not audit.passed:
        raise PreflightError("Bootstrap validity checks failed.")

    confidence_intervals: dict[str, tuple[float, float]] = {}
    for column in (
        "pb_mae_mmol_L",
        "pb_rmse_mmol_L",
        "mean_patient_bias_mmol_L",
    ):
        limits = np.quantile(
            bootstrap_metrics[column].to_numpy(dtype=float),
            [0.025, 0.975],
            method="linear",
        )
        if not np.isfinite(limits).all():
            raise PreflightError(f"Non-finite confidence interval for {column}.")
        confidence_intervals[column] = (float(limits[0]), float(limits[1]))
    return bootstrap_metrics, confidence_intervals


def build_headline_document(
    headline: dict[str, float],
    confidence_intervals: dict[str, tuple[float, float]],
) -> dict[str, Any]:
    return {
        "n_patients": EXPECTED_PATIENTS,
        "n_spectra": EXPECTED_TOTAL,
        "pb_mae": {
            "point_estimate_mmol_L": headline["pb_mae_mmol_L"],
            "ci_95_percentile_mmol_L": {
                "lower": confidence_intervals["pb_mae_mmol_L"][0],
                "upper": confidence_intervals["pb_mae_mmol_L"][1],
            },
        },
        "pb_rmse": {
            "point_estimate_mmol_L": headline["pb_rmse_mmol_L"],
            "ci_95_percentile_mmol_L": {
                "lower": confidence_intervals["pb_rmse_mmol_L"][0],
                "upper": confidence_intervals["pb_rmse_mmol_L"][1],
            },
            "definition": "sqrt(mean of patient MSE values); not mean patient RMSE",
        },
        "mean_patient_bias": {
            "point_estimate_mmol_L": headline["mean_patient_bias_mmol_L"],
            "ci_95_percentile_mmol_L": {
                "lower": confidence_intervals["mean_patient_bias_mmol_L"][0],
                "upper": confidence_intervals["mean_patient_bias_mmol_L"][1],
            },
        },
        "pooled_mae_mmol_L": headline["pooled_mae_mmol_L"],
        "pooled_rmse_mmol_L": headline["pooled_rmse_mmol_L"],
        "residual_convention": "prediction_glucose_mmol_L - glucose_mmol_L",
        "bootstrap_design": {
            "resampling_unit": "patient",
            "stratification": "within each frozen outer fold",
            "fold_processing_order": [1, 2, 3, 4, 5],
            "within_fold_patient_order": "ascending numeric patient_id",
            "patients_sampled_per_fold_with_replacement": 7,
            "total_patient_occurrences_per_replicate": 35,
            "shared_patient_draws_for_all_three_metrics": True,
            "uncertainty_interpretation": "patient-sampling uncertainty conditional on frozen folds, selected outer-fold models, and locked predictions; not full pipeline-retraining uncertainty",
            "interval_method": "95% nonparametric percentile bootstrap",
            "quantile_rule": "numpy.quantile(values, [0.025, 0.975], method='linear')",
            "invalid_replicate_rule": "STOP without discard or redraw",
        },
        "bootstrap_replicate_count": BOOTSTRAP_REPLICATES,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "numpy_version": np.__version__,
        "python_version": platform.python_version(),
    }


def validate_staged_outputs(
    staging_path: Path,
    patient_metrics: pd.DataFrame,
    fold_metrics: pd.DataFrame,
    headline_document: dict[str, Any],
    bootstrap_metrics: pd.DataFrame,
    audit: AuditRecorder,
) -> None:
    patient_reloaded = require_exact_columns(
        staging_path / "phase_a_patient_metrics.csv", PATIENT_METRIC_COLUMNS
    )
    fold_reloaded = require_exact_columns(
        staging_path / "phase_a_fold_metrics.csv", FOLD_METRIC_COLUMNS
    )
    bootstrap_reloaded = require_exact_columns(
        staging_path / "phase_a_bootstrap_headline_metrics.csv", BOOTSTRAP_COLUMNS
    )
    headline_reloaded = read_json(staging_path / "phase_a_headline_metrics.json")

    patient_match = bool(
        len(patient_reloaded) == EXPECTED_PATIENTS
        and patient_reloaded["patient_id"].tolist()
        == patient_metrics["patient_id"].tolist()
        and np.array_equal(
            patient_reloaded[
                [
                    "outer_fold",
                    "n_spectra",
                    "mae_mmol_L",
                    "mse_mmol2_L2",
                    "rmse_mmol_L",
                    "bias_mmol_L",
                ]
            ].to_numpy(dtype=float),
            patient_metrics[
                [
                    "outer_fold",
                    "n_spectra",
                    "mae_mmol_L",
                    "mse_mmol2_L2",
                    "rmse_mmol_L",
                    "bias_mmol_L",
                ]
            ].to_numpy(dtype=float),
        )
    )
    fold_match = bool(
        len(fold_reloaded) == 5
        and np.array_equal(
            fold_reloaded.to_numpy(dtype=float),
            fold_metrics.to_numpy(dtype=float),
        )
    )
    bootstrap_match = bool(
        len(bootstrap_reloaded) == BOOTSTRAP_REPLICATES
        and np.array_equal(
            bootstrap_reloaded.to_numpy(dtype=float),
            bootstrap_metrics.to_numpy(dtype=float),
        )
    )
    headline_keys = {
        "n_patients",
        "n_spectra",
        "pb_mae",
        "pb_rmse",
        "mean_patient_bias",
        "pooled_mae_mmol_L",
        "pooled_rmse_mmol_L",
        "residual_convention",
        "bootstrap_design",
        "bootstrap_replicate_count",
        "bootstrap_seed",
        "numpy_version",
        "python_version",
    }
    headline_valid = bool(
        set(headline_reloaded) == headline_keys
        and int(headline_reloaded.get("n_patients", -1)) == EXPECTED_PATIENTS
        and int(headline_reloaded.get("n_spectra", -1)) == EXPECTED_TOTAL
        and int(headline_reloaded.get("bootstrap_replicate_count", -1))
        == BOOTSTRAP_REPLICATES
        and int(headline_reloaded.get("bootstrap_seed", -1)) == BOOTSTRAP_SEED
        and headline_reloaded == headline_document
        and json_numbers_are_finite(headline_reloaded)
    )
    audit.add("output validation", "reloaded patient CSV exactly matches memory", True, patient_match, patient_match)
    audit.add("output validation", "reloaded fold CSV exactly matches memory", True, fold_match, fold_match)
    audit.add("output validation", "reloaded bootstrap CSV exactly matches memory", True, bootstrap_match, bootstrap_match)
    audit.add("output validation", "reloaded headline JSON has exact required structure", True, headline_valid, headline_valid)
    for name in FINAL_OUTPUT_NAMES[:-1]:
        path = staging_path / name
        nonempty = path.is_file() and path.stat().st_size > 0
        audit.add("output validation", f"staged output is non-empty: {name}", True, nonempty, nonempty)
    if not audit.passed:
        raise PreflightError("Staged output validation failed.")


def publish_evaluation_outputs(
    preflight_report: dict[str, Any],
    preflight_audit: AuditRecorder,
    evaluation_audit: AuditRecorder,
    patient_metrics: pd.DataFrame,
    fold_metrics: pd.DataFrame,
    headline_document: dict[str, Any],
    bootstrap_metrics: pd.DataFrame,
) -> dict[str, str]:
    staging_path = Path(
        tempfile.mkdtemp(prefix=".phase_a_final_evaluation_", dir=PHASE_A_ROOT)
    )
    published = False
    try:
        write_csv(
            staging_path / "phase_a_patient_metrics.csv",
            patient_metrics,
            PATIENT_METRIC_COLUMNS,
        )
        write_csv(
            staging_path / "phase_a_fold_metrics.csv",
            fold_metrics,
            FOLD_METRIC_COLUMNS,
        )
        atomic_write_json(
            staging_path / "phase_a_headline_metrics.json", headline_document
        )
        write_csv(
            staging_path / "phase_a_bootstrap_headline_metrics.csv",
            bootstrap_metrics,
            BOOTSTRAP_COLUMNS,
        )
        validate_staged_outputs(
            staging_path,
            patient_metrics,
            fold_metrics,
            headline_document,
            bootstrap_metrics,
            evaluation_audit,
        )

        hashed_output_names = FINAL_OUTPUT_NAMES[:-1]
        output_hashes = {
            name: sha256(staging_path / name) for name in hashed_output_names
        }
        audit_document = {
            "protocol_version": "1.0",
            "created_at_utc": datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
            "mode": "PHASE_A_FINAL_EVALUATION",
            "overall_status": "PASS"
            if preflight_audit.passed and evaluation_audit.passed
            else "FAIL",
            "governing_protocol_hashes": {
                PROTOCOL_RELATIVE.as_posix(): {
                    "expected": EXPECTED_PROTOCOL_SHA256,
                    "observed": preflight_report["hashes"][
                        "evaluation_protocol_sha256"
                    ],
                    "match": preflight_report["hashes"][
                        "evaluation_protocol_sha256"
                    ]
                    == EXPECTED_PROTOCOL_SHA256,
                },
                CI_AMENDMENT_RELATIVE.as_posix(): {
                    "expected": EXPECTED_CI_AMENDMENT_SHA256,
                    "observed": preflight_report["hashes"][
                        "ci_amendment_sha256"
                    ],
                    "match": preflight_report["hashes"]["ci_amendment_sha256"]
                    == EXPECTED_CI_AMENDMENT_SHA256,
                },
            },
            "evaluation_script": {
                "pre_extension_sha256": PRE_EXTENSION_SCRIPT_SHA256,
                "current_sha256": sha256(SCRIPT_PATH),
            },
            "pre_evaluation_structural_status": preflight_report["status"],
            "pre_evaluation_structural_checks": preflight_report["checks"],
            "reference_join_integrity": {
                "matched_rows": int(patient_metrics["n_spectra"].sum()),
                "unique_patients": int(len(patient_metrics)),
                "unique_spectrum_ids": int(patient_metrics["n_spectra"].sum()),
                "unique_source_rows": int(patient_metrics["n_spectra"].sum()),
                "fold_spectrum_counts": {
                    str(int(row.outer_fold)): int(row.n_spectra)
                    for row in fold_metrics.itertuples(index=False)
                },
                "fold_patient_counts": {
                    str(int(row.outer_fold)): int(row.n_patients)
                    for row in fold_metrics.itertuples(index=False)
                },
                "one_to_one": True,
                "predictions_finite": True,
                "references_finite": True,
            },
            "bootstrap_validity": {
                "completed_replicates": int(len(bootstrap_metrics)),
                "all_rows_finite": True,
                "replicate_numbers_exact": True,
                "invalid_replicates_discarded_or_redrawn": False,
                "seed": BOOTSTRAP_SEED,
                "rng": f"numpy.random.default_rng({BOOTSTRAP_SEED})",
            },
            "deferred_metrics_calculated": False,
            "deferred_metrics": {
                "mard": False,
                "r_squared": False,
                "regression_slope_intercept": False,
                "bland_altman": False,
                "glucose_range_metrics": False,
                "consensus_error_grid": False,
                "other_deferred_metrics": False,
            },
            "internal_consistency_tolerance": {
                "rtol": CONSISTENCY_RTOL,
                "atol": CONSISTENCY_ATOL,
            },
            "evaluation_checks": evaluation_audit.checks,
            "output_file_sha256": output_hashes,
            "audit_self_sha256": {
                "embedded": False,
                "reason": "A file cannot embed its own final SHA-256 without self-reference; the final audit hash is computed after write and printed in the terminal.",
            },
            "spectrum_level_residual_or_reference_file_created": False,
        }
        if audit_document["overall_status"] != "PASS":
            raise PreflightError("Refusing to publish a failed evaluation audit.")
        atomic_write_json(
            staging_path / "phase_a_final_evaluation_audit.json", audit_document
        )
        reloaded_audit = read_json(
            staging_path / "phase_a_final_evaluation_audit.json"
        )
        if reloaded_audit != audit_document or not json_numbers_are_finite(
            reloaded_audit
        ):
            raise PreflightError("Reloaded final evaluation audit failed validation.")
        staged_names = sorted(path.name for path in staging_path.iterdir())
        if staged_names != sorted(FINAL_OUTPUT_NAMES):
            raise PreflightError(
                f"Staging directory does not contain exactly five authorized files: {staged_names}"
            )
        if FINAL_EVALUATION_PATH.exists():
            raise PreflightError("Final evaluation directory appeared during staging; refusing overwrite.")
        staging_path.rename(FINAL_EVALUATION_PATH)
        published = True
    finally:
        if not published and staging_path.exists():
            shutil.rmtree(staging_path)

    final_names = sorted(path.name for path in FINAL_EVALUATION_PATH.iterdir())
    if final_names != sorted(FINAL_OUTPUT_NAMES):
        raise PreflightError("Published evaluation directory does not contain exactly five files.")
    return {
        name: sha256(FINAL_EVALUATION_PATH / name) for name in FINAL_OUTPUT_NAMES
    }


def print_evaluation_summary(
    headline: dict[str, float],
    confidence_intervals: dict[str, tuple[float, float]],
    output_hashes: dict[str, str],
) -> None:
    print("PHASE A FINAL EVALUATION")
    print()
    print("Status: PASS")
    print()
    print(f"Patients: {EXPECTED_PATIENTS}")
    print(f"Spectra: {EXPECTED_TOTAL}")
    print()
    print("PB-MAE:")
    print(f"{headline['pb_mae_mmol_L']:.6f} mmol/L")
    print("95% CI:")
    pb_mae_ci = confidence_intervals["pb_mae_mmol_L"]
    print(f"[{pb_mae_ci[0]:.6f}, {pb_mae_ci[1]:.6f}]")
    print()
    print("PB-RMSE:")
    print(f"{headline['pb_rmse_mmol_L']:.6f} mmol/L")
    print("95% CI:")
    pb_rmse_ci = confidence_intervals["pb_rmse_mmol_L"]
    print(f"[{pb_rmse_ci[0]:.6f}, {pb_rmse_ci[1]:.6f}]")
    print()
    print("Mean patient bias:")
    print(f"{headline['mean_patient_bias_mmol_L']:.6f} mmol/L")
    print("95% CI:")
    bias_ci = confidence_intervals["mean_patient_bias_mmol_L"]
    print(f"[{bias_ci[0]:.6f}, {bias_ci[1]:.6f}]")
    print()
    print("Pooled MAE:")
    print(f"{headline['pooled_mae_mmol_L']:.6f} mmol/L")
    print()
    print("Pooled RMSE:")
    print(f"{headline['pooled_rmse_mmol_L']:.6f} mmol/L")
    print()
    print("Bootstrap replicates:")
    print(BOOTSTRAP_REPLICATES)
    print()
    print("Bootstrap seed:")
    print(BOOTSTRAP_SEED)
    print()
    print("Deferred metrics calculated:")
    print("False")
    print()
    print("SHA-256:")
    for name in FINAL_OUTPUT_NAMES:
        print(f"{name}: {output_hashes[name]}")
    print(f"{SCRIPT_RELATIVE.as_posix()}: {sha256(SCRIPT_PATH)}")


def run_evaluation(
    preflight_report: dict[str, Any],
    preflight_audit: AuditRecorder,
    context: dict[str, pd.DataFrame],
) -> int:
    require_passing_evaluation_gate(preflight_report, preflight_audit, context)
    evaluation_audit = AuditRecorder()
    evaluation_audit.add(
        "evaluation gate",
        "final evaluation output directory absent before reference loading",
        False,
        FINAL_EVALUATION_PATH.exists(),
        not FINAL_EVALUATION_PATH.exists(),
    )
    evaluation_audit.add(
        "evaluation gate",
        "governing protocol hashes passed before reference loading",
        True,
        True,
        True,
    )
    if not evaluation_audit.passed:
        raise PreflightError(
            "Pre-reference evaluation gate failed; reference glucose was not loaded."
        )
    joined = load_reference_join(context, evaluation_audit)
    patient_metrics, fold_metrics, headline = calculate_authorized_metrics(
        joined, evaluation_audit
    )
    bootstrap_metrics, confidence_intervals = bootstrap_headline_metrics(
        patient_metrics, evaluation_audit
    )
    headline_document = build_headline_document(headline, confidence_intervals)
    output_hashes = publish_evaluation_outputs(
        preflight_report,
        preflight_audit,
        evaluation_audit,
        patient_metrics,
        fold_metrics,
        headline_document,
        bootstrap_metrics,
    )
    print_evaluation_summary(headline, confidence_intervals, output_hashes)
    return 0


def print_summary(report: dict[str, Any]) -> None:
    summary = report["summary"]
    folds = report["folds"]
    lock_and_checkpoint_checks = [
        row for row in report.get("checks", [])
        if row.get("category") in {"fold lock", "checkpoint"}
    ]
    all_locks_verified = len(folds) == 5 and bool(lock_and_checkpoint_checks) and all(
        row.get("status") == "PASS" for row in lock_and_checkpoint_checks
    ) and all(
        bool(row.get("lock_entries_verified"))
        and bool(row.get("lock_sidecar_sha256_matches_expected"))
        for row in folds
    )
    print("PHASE A FINAL EVALUATION PREFLIGHT")
    print("Mode: --preflight (structural/provenance checks only)")
    print(f"Phase A fold lock verification: {'PASS' if all_locks_verified else 'FAIL'}")
    for fold in range(1, 6):
        count = summary.get("fold_prediction_counts", {}).get(fold)
        if count is None:
            count = summary.get("fold_prediction_counts", {}).get(str(fold), "UNAVAILABLE")
        print(f"Fold {fold} prediction count: {count}")
    print(f"Total prediction count: {summary.get('total_prediction_count', 'UNAVAILABLE')}")
    print(f"Unique spectrum count: {summary.get('unique_spectrum_count', 'UNAVAILABLE')}")
    print(f"Unique patient count: {summary.get('unique_patient_count', 'UNAVAILABLE')}")
    print(f"Reference mapping integrity: {'PASS' if summary.get('reference_mapping_integrity') else 'FAIL'}")
    print("Frozen metric-definition status: CORE PATIENT-BALANCED DEFINITIONS FROZEN; CONDITIONAL METRICS DEFERRED")
    print("CI-definition status: FROZEN BY AMENDMENT 01")
    print(f"Preflight: {report['status']}")
    print(f"Protocol SHA-256: {report['hashes']['evaluation_protocol_sha256']}")
    print(f"Script SHA-256: {report['hashes']['preflight_script_sha256']}")
    print(f"Preflight report: {PREFLIGHT_RELATIVE.as_posix()}")
    print("Phase A performance calculated: False")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preflight or explicitly evaluate the locked Phase A predictions."
    )
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--preflight",
        action="store_true",
        help="Run structural, provenance, hash, schema, and protocol checks only.",
    )
    modes.add_argument(
        "--evaluate",
        action="store_true",
        help="Run the authorized locked-prediction evaluation after a complete passing gate.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report, audit, context = build_report()
    if args.preflight:
        atomic_write_json(PREFLIGHT_PATH, report)
        print_summary(report)
        return 0 if audit.passed else 1
    if args.evaluate:
        return run_evaluation(report, audit, context)
    raise PreflightError("Exactly one execution mode is required.")


if __name__ == "__main__":
    sys.exit(main())
