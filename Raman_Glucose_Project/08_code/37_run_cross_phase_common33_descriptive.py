#!/usr/bin/env python3
"""Run the governed common-33 descriptive sensitivity analysis.

The program is inert unless ``--evaluate`` is supplied. Before any metric
artifact is parsed it verifies the frozen protocol chain, every governed raw
byte hash, the exact common cohort, its own static safety boundary, output
absence, and a complete project snapshot. It never opens original predictions,
metadata, or a glucose-reference source and never performs model operations,
resampling, inference, pooled common-cohort calculations, or cross-phase
differences.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
import re
import shutil
import stat
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd


EXPECTED_PROJECT_ROOT = Path(
    r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project"
)
EXPECTED_PYTHON = Path(
    r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
)
SCRIPT_REL = "08_code/37_run_cross_phase_common33_descriptive.py"
PROTOCOL_REL = "02_audit/cross_phase_comparison_protocol.md"
PROTOCOL_SIDECAR_REL = "02_audit/cross_phase_comparison_protocol_hashes.sha256"
SCRIPT_36_REL = "08_code/36_freeze_cross_phase_comparison_protocol.py"

PHASE_A_PATIENT_REL = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
    "phase_a_patient_metrics.csv"
)
PHASE_A_HEADLINE_REL = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
    "phase_a_headline_metrics.json"
)
PHASE_B_PATIENT_REL = (
    "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
    "phase_b_patient_metrics.csv"
)
PHASE_B_FINAL_REL = (
    "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
    "phase_b_final_metrics_and_validation_optimism_gap.json"
)
PHASE_C_PATIENT_REL = (
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
    "phase_c_patient_metrics.csv"
)
PHASE_C_FINAL_REL = (
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
    "phase_c_final_metrics.json"
)
PHASE_C_LOCK_REL = (
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
    "phase_c_final_evaluation_lock.sha256"
)
SCRIPT_35_REL = "08_code/35_run_phase_c_final_evaluation.py"

OUTPUT_PARENT_REL = "05_modeling/cross_phase_synthesis"
OUTPUT_REL = f"{OUTPUT_PARENT_REL}/common33_descriptive"
METRICS_OUTPUT_REL = f"{OUTPUT_REL}/common33_descriptive_metrics.json"
REPORT_OUTPUT_REL = f"{OUTPUT_REL}/common33_descriptive_report.md"
LOCK_OUTPUT_REL = f"{OUTPUT_REL}/common33_descriptive_lock.sha256"
OUTPUT_NAMES = (
    "common33_descriptive_metrics.json",
    "common33_descriptive_report.md",
    "common33_descriptive_lock.sha256",
)

SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
OUTPUT_PARENT = PROJECT_ROOT / Path(*PurePosixPath(OUTPUT_PARENT_REL).parts)
OUTPUT_DIR = PROJECT_ROOT / Path(*PurePosixPath(OUTPUT_REL).parts)

EXPECTED_PROTOCOL_SHA256 = (
    "124b8cd8f06b11686073e5f67bce5ee3466863ee3fa6c187fa3a4c9730b737bf"
)
EXPECTED_PROTOCOL_SIDECAR_SHA256 = (
    "5e4818d0762c10f504221dd0d1dd852d45286a254c0f79497837984d8433b310"
)
EXPECTED_SCRIPT_36_SHA256 = (
    "98784455707ccc545d6aed278807ed4bd854753eada5bf1cc6f9a524bc451ef2"
)

EXPECTED_GOVERNED_INPUT_HASHES = {
    PHASE_A_PATIENT_REL: (
        "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48"
    ),
    PHASE_A_HEADLINE_REL: (
        "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227"
    ),
    PHASE_B_PATIENT_REL: (
        "e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc"
    ),
    PHASE_B_FINAL_REL: (
        "22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8"
    ),
    PHASE_C_PATIENT_REL: (
        "e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617"
    ),
    PHASE_C_FINAL_REL: (
        "7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c"
    ),
    PHASE_C_LOCK_REL: (
        "acfb84fdedda92263f20ede095348687d5322b2a0435a3984dc79b034bae1476"
    ),
    SCRIPT_35_REL: (
        "4bc5f6a5290d1d4b6101c2956683de3be4cdf286b13ce761cffc2df4ed4cceab"
    ),
}

PHASE_B_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. Not a valid "
    "estimate of unseen-patient generalization."
)
PHASE_C_LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)
ANALYSIS_LABEL = "DESCRIPTIVE SENSITIVITY ANALYSIS ONLY"
NO_INFERENCE_STATEMENT = (
    "No inferential A-C or B-C comparison is authorized or calculated."
)
SCIENTIFIC_PURPOSE = (
    "Describe Phase A and Phase B on the exact Phase C-eligible 33-patient cohort "
    "while preserving Phase C as a frozen patient-specific temporal result; the "
    "three validation regimes are not treated as identical prediction tasks."
)

ALL_PATIENT_IDS = tuple(range(1, 36))
COMMON_PATIENT_IDS = tuple(
    patient_id for patient_id in ALL_PATIENT_IDS if patient_id not in (18, 29)
)
EXCLUDED_PATIENT_IDS = (18, 29)
EXPECTED_FULL_PATIENTS = 35
EXPECTED_COMMON_PATIENTS = 33
RMSE_MSE_RTOL = 1e-12
RMSE_MSE_ATOL = 1e-12
REDERIVATION_RTOL = 1e-14
REDERIVATION_ATOL = 1e-14

PHASE_A_SCHEMA = (
    "patient_id",
    "outer_fold",
    "n_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
PHASE_B_SCHEMA = (
    "patient_id",
    "n_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
AUTHORIZED_VALUE_KEYS = (
    "patient_balanced_mae_mmol_L",
    "patient_balanced_rmse_mmol_L",
    "mean_patient_bias_mmol_L",
)

OUTPUT_TOP_LEVEL_KEYS = {
    "schema_version",
    "artifact_type",
    "status",
    "created_at_utc",
    "scientific_purpose",
    "analysis_label",
    "scientific_scope",
    "common_cohort",
    "phase_a_common33",
    "phase_b_common33",
    "phase_c_common33",
    "governance",
    "operation_counters",
    "safety_markers",
    "output_package",
}
COMMON_COHORT_KEYS = {
    "patient_ids",
    "patient_count",
    "excluded_patients",
    "phase_a_full_cohort_count",
    "phase_b_full_cohort_count",
    "phase_c_frozen_cohort_count",
}
PHASE_RESULT_KEYS = {
    "source",
    "value_origin",
    "patient_count",
    *AUTHORIZED_VALUE_KEYS,
}
PHASE_B_RESULT_KEYS = PHASE_RESULT_KEYS | {"scientific_label"}
PHASE_C_RESULT_KEYS = PHASE_RESULT_KEYS | {"scientific_label"}
SAFETY_MARKER_KEYS = {
    "inferential_statistics_calculated",
    "confidence_intervals_calculated",
    "new_a_c_or_b_c_differences_calculated",
    "existing_a_b_optimism_gap_recomputed",
    "original_predictions_accessed",
    "glucose_references_accessed",
    "pooled_common33_metrics_calculated",
    "unauthorized_metrics_calculated",
    "models_or_preprocessing_executed",
}
GOVERNANCE_KEYS = {
    "protocol_sha256",
    "protocol_sidecar_sha256",
    "script_36_sha256",
    "script_37_sha256",
    "input_sha256",
    "precontent_project_snapshot_sha256",
}
OPERATION_COUNTER_KEYS = {
    "metric_artifacts_parsed",
    "metric_rows_materialized",
    "authorized_ab_common33_values_calculated",
    "independent_ab_values_rederived",
    "unauthorized_metrics_calculated",
}
OUTPUT_PACKAGE_KEYS = {"directory", "files", "lock_written_last"}
EXPECTED_INPUT_HASH_KEYS = {
    PROTOCOL_REL,
    PROTOCOL_SIDECAR_REL,
    SCRIPT_36_REL,
    *EXPECTED_GOVERNED_INPUT_HASHES,
}

MACHINE_START = "<!-- CROSS_PHASE_MACHINE_CONTRACT_START -->"
MACHINE_END = "<!-- CROSS_PHASE_MACHINE_CONTRACT_END -->"
MACHINE_LINES = (
    "PHASE_A_PRIMARY_COHORT=35_PATIENTS",
    "PHASE_B_PRIMARY_COHORT=35_PATIENTS",
    "PHASE_C_COHORT=33_PATIENTS",
    "COMMON_33_EXCLUDED_PATIENTS=18,29",
    (
        "COMMON_33_PATIENT_IDS=1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,"
        "19,20,21,22,23,24,25,26,27,28,30,31,32,33,34,35"
    ),
    "COMMON_33_PB_MAE=mean(MAE_p)",
    "COMMON_33_PB_RMSE=sqrt(mean(MSE_p))",
    "COMMON_33_MEAN_PATIENT_BIAS=mean(Bias_p)",
    "COMMON_33_ANALYSIS=DESCRIPTIVE_SENSITIVITY_ANALYSIS_ONLY",
    "COMMON_33_NEW_CI_OR_P_VALUE_AUTHORIZED=False",
    "NEW_A_C_OR_B_C_INFERENTIAL_TEST_AUTHORIZED=False",
    (
        "EXISTING_A_MINUS_B_OPTIMISM_GAP_INFERENCE="
        "PRESERVED_NOT_REDEFINED_NOT_RECOMPUTED"
    ),
    (
        "PHASE_B_MANDATORY_LABEL=Intentional random spectrum-level subject-leakage "
        "stress test. Not a valid estimate of unseen-patient generalization."
    ),
    (
        "PHASE_C_MANDATORY_LABEL=Approximate original-style patient-specific "
        "temporal benchmark; not an exact reproduction and not an unseen-patient "
        "evaluation."
    ),
    "ORIGINAL_PREDICTION_ACCESS_AUTHORIZED=False",
    "GLUCOSE_REFERENCE_ACCESS_AUTHORIZED=False",
    (
        "COMMON_33_PROHIBITED=PVALUE|HYPOTHESIS_TEST|BOOTSTRAP_CI|PERMUTATION_TEST|"
        "CORRELATION|R2|MARD|BLAND_ALTMAN|ERROR_GRID|GLUCOSE_RANGE|"
        "POOLED_MEAN_BIAS|ANY_NEW_METRIC"
    ),
    "A_C_OR_B_C_DIFFERENCE_NAME_OPTIMISM_GAP_AUTHORIZED=False",
    "NEW_CROSS_PHASE_METRICS_CALCULATED_DURING_FREEZE=0",
)
EXPECTED_MACHINE_BLOCK = (
    MACHINE_START + "\n" + "\n".join(MACHINE_LINES) + "\n" + MACHINE_END
)
REQUIRED_PROTOCOL_LITERALS = (
    "Phase A primary cohort: exactly 35 patients.",
    "Phase B primary cohort: exactly 35 patients.",
    "Phase C cohort: exactly 33 patients.",
    "The Phase C and common-33 cohort excludes Patients 18 and 29.",
    "PB-MAE = mean(MAE_p)",
    "PB-RMSE = sqrt(mean(MSE_p))",
    "mean patient bias = mean(Bias_p)",
    "The common-33 analysis is DESCRIPTIVE SENSITIVITY ANALYSIS ONLY.",
    "No new common-33 confidence interval or p-value is authorized.",
    "No new A-C or B-C inferential test is authorized.",
    (
        "The existing frozen Phase A-minus-Phase B Validation Optimism Gap "
        "inference, including its published point estimates and paired 95% "
        "confidence intervals, is preserved and must not be redefined or recomputed."
    ),
    PHASE_B_LABEL,
    PHASE_C_LABEL,
)

METRIC_ARTIFACTS_PARSED = 0
METRIC_ROWS_MATERIALIZED = 0
AUTHORIZED_AB_COMMON33_VALUES_CALCULATED = 0
INDEPENDENT_AB_VALUES_REDERIVED = 0
UNAUTHORIZED_METRICS_CALCULATED = 0
INFERENTIAL_STATISTICS_CALCULATED = 0
CONFIDENCE_INTERVALS_CALCULATED = 0
CROSS_PHASE_DIFFERENCES_CALCULATED = 0
BOOTSTRAP_OR_RESAMPLING_OPERATIONS = 0
ORIGINAL_PREDICTION_FILES_ACCESSED = 0
GLUCOSE_REFERENCE_FILES_ACCESSED = 0
MODEL_OR_PREPROCESSING_OPERATIONS = 0
EXISTING_PROJECT_FILES_WRITTEN = 0


class Common33Error(RuntimeError):
    """A fail-closed common-33 descriptive-analysis error."""


@dataclass(frozen=True)
class TreeSnapshot:
    directories: tuple[str, ...]
    files: tuple[tuple[str, int, int, int, int, int, int], ...]
    canonical_sha256: str


@dataclass(frozen=True)
class PrecontentContext:
    script_sha256: str
    protocol_sha256: str
    protocol_sidecar_sha256: str
    script_36_sha256: str
    authority_hashes: dict[str, str]
    frozen_snapshot: TreeSnapshot
    governance_digest: str


_CAPABILITY_TOKEN = object()


class _MetricContentCapability:
    __slots__ = ("_token", "governance_digest")

    def __init__(self, token: object, governance_digest: str):
        if token is not _CAPABILITY_TOKEN:
            raise Common33Error("Metric-content capability construction denied.")
        self._token = token
        self.governance_digest = governance_digest


def require_capability(
    capability: _MetricContentCapability, context: PrecontentContext
) -> None:
    if (
        not isinstance(capability, _MetricContentCapability)
        or capability._token is not _CAPABILITY_TOKEN
        or capability.governance_digest != context.governance_digest
    ):
        raise Common33Error("A valid frozen metric-content capability is required.")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def is_link_or_reparse(path: Path) -> bool:
    try:
        details = path.lstat()
    except OSError as exc:
        raise Common33Error(f"Cannot stat governed path: {path}") from exc
    try:
        attributes = int(details.st_file_attributes)
    except AttributeError:
        attributes = 0
    try:
        reparse_flag = int(stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except AttributeError:
        reparse_flag = 0x400
    return stat.S_ISLNK(details.st_mode) or bool(attributes & reparse_flag)


def path_lexists(path: Path) -> bool:
    return os.path.lexists(str(path))


def validate_relative_path(relative: str) -> PurePosixPath:
    if "\\" in relative:
        raise Common33Error(f"Backslash is forbidden in governed path: {relative}")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or "." in pure.parts or ".." in pure.parts:
        raise Common33Error(f"Unsafe governed project-relative path: {relative}")
    return pure


def project_path(relative: str) -> Path:
    pure = validate_relative_path(relative)
    return PROJECT_ROOT / Path(*pure.parts)


def require_safe_directory(path: Path, name: str) -> Path:
    if not path_lexists(path) or is_link_or_reparse(path) or not path.is_dir():
        raise Common33Error(f"Missing or unsafe governed directory: {name}")
    return path


def require_regular_file(relative: str) -> Path:
    pure = validate_relative_path(relative)
    current = PROJECT_ROOT
    for part in pure.parts:
        current = current / part
        if not path_lexists(current) or is_link_or_reparse(current):
            raise Common33Error(f"Missing or unsafe governed file: {relative}")
    if not current.is_file():
        raise Common33Error(f"Governed path is not a regular file: {relative}")
    try:
        current.resolve().relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise Common33Error(f"Governed file escapes project root: {relative}") from exc
    return current


def require_output_absent() -> None:
    if path_lexists(OUTPUT_DIR):
        raise Common33Error(
            "Common-33 descriptive output directory already exists; overwrite refused."
        )
    if path_lexists(OUTPUT_PARENT):
        require_safe_directory(OUTPUT_PARENT, OUTPUT_PARENT_REL)


def json_numbers_are_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(json_numbers_are_finite(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return all(json_numbers_are_finite(item) for item in value)
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    return True


def native_finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Common33Error(f"{name} must be a native finite JSON number.")
    number = float(value)
    if not math.isfinite(number):
        raise Common33Error(f"{name} is non-finite.")
    return number


def integral_series(series: pd.Series, name: str) -> pd.Series:
    numeric = pd.to_numeric(series, errors="raise").to_numpy(dtype=np.float64)
    if not np.isfinite(numeric).all() or not np.equal(numeric, np.floor(numeric)).all():
        raise Common33Error(f"{name} must contain finite integers.")
    return pd.Series(numeric.astype(np.int64), index=series.index, name=series.name)


def strict_sha256_sidecar(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise Common33Error(f"SHA-256 sidecar is not ASCII: {path}") from exc
    if not text or not text.endswith("\n") or "\r" in text:
        raise Common33Error(f"SHA-256 sidecar line endings are invalid: {path}")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise Common33Error(f"Malformed SHA-256 sidecar line: {line!r}")
        digest, relative = match.groups()
        validate_relative_path(relative)
        if relative in entries or previous is not None and relative <= previous:
            raise Common33Error("SHA-256 sidecar is duplicate or unsorted.")
        entries[relative] = digest
        previous = relative
    return entries


def snapshot_project(
    excluded_directory_relatives: frozenset[str] = frozenset(),
) -> TreeSnapshot:
    directories: list[str] = []
    files: list[tuple[str, int, int, int, int, int, int]] = []
    for current_text, directory_names, file_names in os.walk(
        PROJECT_ROOT, topdown=True, followlinks=False
    ):
        current = Path(current_text)
        if is_link_or_reparse(current):
            raise Common33Error(f"Project snapshot contains unsafe directory: {current}")
        directory_names.sort()
        file_names.sort()
        kept: list[str] = []
        for name in directory_names:
            child = current / name
            relative = child.relative_to(PROJECT_ROOT).as_posix()
            if name == ".git" and current == PROJECT_ROOT:
                continue
            if relative in excluded_directory_relatives:
                continue
            if is_link_or_reparse(child) or not child.is_dir():
                raise Common33Error(f"Project snapshot contains unsafe directory: {child}")
            kept.append(name)
            directories.append(relative)
        directory_names[:] = kept
        for name in file_names:
            child = current / name
            if is_link_or_reparse(child) or not child.is_file():
                raise Common33Error(f"Project snapshot contains unsafe file: {child}")
            details = child.lstat()
            files.append(
                (
                    child.relative_to(PROJECT_ROOT).as_posix(),
                    int(details.st_size),
                    int(details.st_mtime_ns),
                    int(details.st_ctime_ns),
                    int(details.st_dev),
                    int(details.st_ino),
                    int(details.st_mode),
                )
            )
    directories_tuple = tuple(sorted(directories))
    files_tuple = tuple(sorted(files))
    digest = hashlib.sha256()
    for relative in directories_tuple:
        digest.update(f"D\0{relative}\n".encode("utf-8"))
    for relative, size, mtime_ns, ctime_ns, device, inode, mode in files_tuple:
        digest.update(
            (
                f"F\0{relative}\0{size}\0{mtime_ns}\0{ctime_ns}\0{device}\0"
                f"{inode}\0{mode}\n"
            ).encode("utf-8")
        )
    return TreeSnapshot(
        directories=directories_tuple,
        files=files_tuple,
        canonical_sha256=digest.hexdigest(),
    )


def verify_environment() -> None:
    invoked = Path(os.path.abspath(__file__))
    if path_lexists(invoked) and is_link_or_reparse(invoked):
        raise Common33Error("Script 37 may not be invoked through a link/reparse point.")
    if os.path.normcase(str(PROJECT_ROOT)) != os.path.normcase(
        str(EXPECTED_PROJECT_ROOT)
    ):
        raise Common33Error("Script 37 is outside the exact governed project root.")
    if os.path.normcase(str(invoked)) != os.path.normcase(str(project_path(SCRIPT_REL))):
        raise Common33Error("Script 37 is not at its exact governed path.")
    if os.path.normcase(str(Path(sys.executable).resolve())) != os.path.normcase(
        str(EXPECTED_PYTHON.resolve())
    ):
        raise Common33Error("Script 37 is running under the wrong Python interpreter.")
    if sys.version_info[:2] != (3, 10):
        raise Common33Error("Script 37 requires Python 3.10.")
    require_safe_directory(PROJECT_ROOT, "project root")
    require_regular_file(SCRIPT_REL)


def validate_protocol_chain() -> tuple[str, str, str]:
    protocol_path = require_regular_file(PROTOCOL_REL)
    sidecar_path = require_regular_file(PROTOCOL_SIDECAR_REL)
    script_36_path = require_regular_file(SCRIPT_36_REL)
    protocol_hash = sha256_file(protocol_path)
    sidecar_hash = sha256_file(sidecar_path)
    script_36_hash = sha256_file(script_36_path)
    if protocol_hash != EXPECTED_PROTOCOL_SHA256:
        raise Common33Error("Frozen cross-phase protocol hash mismatch.")
    if sidecar_hash != EXPECTED_PROTOCOL_SIDECAR_SHA256:
        raise Common33Error("Frozen cross-phase protocol-sidecar hash mismatch.")
    if script_36_hash != EXPECTED_SCRIPT_36_SHA256:
        raise Common33Error("Frozen Script 36 hash mismatch.")
    entries = strict_sha256_sidecar(sidecar_path)
    expected_entries = {
        PROTOCOL_REL: EXPECTED_PROTOCOL_SHA256,
        SCRIPT_36_REL: EXPECTED_SCRIPT_36_SHA256,
    }
    if entries != expected_entries:
        raise Common33Error("Frozen cross-phase sidecar membership/hash is invalid.")
    for relative, expected in expected_entries.items():
        if sha256_file(require_regular_file(relative)) != expected:
            raise Common33Error(f"Frozen protocol member changed: {relative}")
    raw = protocol_path.read_bytes()
    if not raw.endswith(b"\n") or b"\r" in raw or raw.startswith(b"\xef\xbb\xbf"):
        raise Common33Error("Frozen protocol encoding/line endings are invalid.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Common33Error("Frozen protocol is not UTF-8.") from exc
    missing = [literal for literal in REQUIRED_PROTOCOL_LITERALS if literal not in text]
    if missing:
        raise Common33Error(f"Frozen protocol is missing required clauses: {missing}")
    if text.count(MACHINE_START) != 1 or text.count(MACHINE_END) != 1:
        raise Common33Error("Frozen protocol machine delimiters are not unique.")
    start = text.index(MACHINE_START)
    end = text.index(MACHINE_END, start) + len(MACHINE_END)
    if text[start:end] != EXPECTED_MACHINE_BLOCK:
        raise Common33Error("Frozen protocol machine contract is not exact.")
    return protocol_hash, sidecar_hash, script_36_hash


def verify_governed_input_hashes() -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_GOVERNED_INPUT_HASHES.items():
        actual = sha256_file(require_regular_file(relative))
        if actual != expected:
            raise Common33Error(f"Frozen governed input hash mismatch: {relative}")
        observed[relative] = actual
    return observed


def nearest_function_name(node: ast.AST, parents: Mapping[ast.AST, ast.AST]) -> str:
    current = parents.get(node)
    while current is not None:
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return current.name
        current = parents.get(current)
    return "<module>"


def validate_script_safety() -> str:
    source = require_regular_file(SCRIPT_REL).read_bytes()
    script_hash = hashlib.sha256(source).hexdigest()
    try:
        tree = ast.parse(source, filename=str(SCRIPT_PATH))
    except SyntaxError as exc:
        raise Common33Error("Script 37 source does not parse.") from exc
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    forbidden_import_roots = {
        "scipy",
        "sklearn",
        "statistics",
        "subprocess",
        "importlib",
        "pickle",
        "joblib",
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
        "choice",
        "quantile",
        "median",
        "corr",
        "corrcoef",
        "r2_score",
        "pearsonr",
        "spearmanr",
        "ttest_ind",
        "ttest_rel",
        "permutation_test",
        "bootstrap",
        "polyfit",
    }
    forbidden_dynamic_calls = {"eval", "exec", "compile", "getattr", "__import__"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] in forbidden_import_roots:
                    raise Common33Error(f"Forbidden Script 37 import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".", 1)[0] in forbidden_import_roots:
                raise Common33Error(f"Forbidden Script 37 import: {node.module}")
        elif isinstance(node, ast.Call):
            owner = nearest_function_name(node, parents)
            if isinstance(node.func, ast.Attribute):
                call_name = node.func.attr
            elif isinstance(node.func, ast.Name):
                call_name = node.func.id
            else:
                call_name = ""
            if call_name in forbidden_call_names or call_name in forbidden_dynamic_calls:
                raise Common33Error(f"Forbidden Script 37 operation call: {call_name}")
            authorized_call_owners = {
                "open": {"sha256_file", "write_exclusive"},
                "read_bytes": {
                    "strict_sha256_sidecar",
                    "validate_protocol_chain",
                    "validate_script_safety",
                },
                "read_text": {
                    "load_phase_c_frozen_metrics",
                    "validate_staged_outputs",
                },
                "read_csv": {"load_patient_metrics"},
                "loads": {
                    "load_phase_c_frozen_metrics",
                    "validate_staged_outputs",
                },
                "write": {"write_exclusive"},
                "unlink": {"write_exclusive"},
                "rmtree": {"remove_owned_flat_directory"},
                "mkdir": {"publish_outputs"},
                "rename": {"publish_outputs"},
                "rmdir": {"publish_outputs"},
            }
            if (
                call_name in authorized_call_owners
                and owner not in authorized_call_owners[call_name]
            ):
                raise Common33Error(
                    f"Script 37 {call_name} call exists outside its authorized owner."
                )
            if call_name == "walk":
                qualifier = (
                    node.func.value.id
                    if isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    else ""
                )
                if (qualifier, owner) not in {
                    ("os", "snapshot_project"),
                    ("ast", "validate_script_safety"),
                }:
                    raise Common33Error("Script 37 contains an unauthorized walk call.")
            if call_name == "read_csv" and owner != "load_patient_metrics":
                raise Common33Error("Metric CSV parsing exists outside its guarded loader.")
            if call_name == "loads" and owner not in {
                "load_phase_c_frozen_metrics",
                "validate_staged_outputs",
            }:
                raise Common33Error("JSON parsing exists outside an authorized function.")
    source_text = source.decode("utf-8")
    forbidden_path_tokens = (
        "final_" + "predictions_unreferenced.csv",
        "outer_" + "predictions.csv",
        "metadata" + ".csv",
        "glucose_" + "mmol_L",
    )
    found = [token for token in forbidden_path_tokens if token in source_text]
    if found:
        raise Common33Error(f"Script 37 contains a forbidden source path/token: {found}")
    return script_hash


def counters_are_zero_before_content() -> bool:
    return all(
        value == 0
        for value in (
            METRIC_ARTIFACTS_PARSED,
            METRIC_ROWS_MATERIALIZED,
            AUTHORIZED_AB_COMMON33_VALUES_CALCULATED,
            INDEPENDENT_AB_VALUES_REDERIVED,
            UNAUTHORIZED_METRICS_CALCULATED,
            INFERENTIAL_STATISTICS_CALCULATED,
            CONFIDENCE_INTERVALS_CALCULATED,
            CROSS_PHASE_DIFFERENCES_CALCULATED,
            BOOTSTRAP_OR_RESAMPLING_OPERATIONS,
            ORIGINAL_PREDICTION_FILES_ACCESSED,
            GLUCOSE_REFERENCE_FILES_ACCESSED,
            MODEL_OR_PREPROCESSING_OPERATIONS,
            EXISTING_PROJECT_FILES_WRITTEN,
        )
    )


def build_precontent_context() -> PrecontentContext:
    verify_environment()
    require_output_absent()
    script_hash = validate_script_safety()
    protocol_hash, sidecar_hash, script_36_hash = validate_protocol_chain()
    authority_hashes = verify_governed_input_hashes()
    if not counters_are_zero_before_content():
        raise Common33Error("Pre-content activity counters are not zero.")
    frozen_snapshot = snapshot_project()
    require_output_absent()
    if validate_script_safety() != script_hash:
        raise Common33Error("Script 37 changed during the pre-content gate.")
    if validate_protocol_chain() != (protocol_hash, sidecar_hash, script_36_hash):
        raise Common33Error("Protocol chain changed during the pre-content gate.")
    if verify_governed_input_hashes() != authority_hashes:
        raise Common33Error("Governed inputs changed during the pre-content gate.")
    if snapshot_project() != frozen_snapshot:
        raise Common33Error("An existing project artifact changed pre-content.")
    digest = hashlib.sha256()
    for value in (
        script_hash,
        protocol_hash,
        sidecar_hash,
        script_36_hash,
        frozen_snapshot.canonical_sha256,
        *(authority_hashes[relative] for relative in sorted(authority_hashes)),
    ):
        digest.update(value.encode("ascii"))
        digest.update(b"\0")
    return PrecontentContext(
        script_sha256=script_hash,
        protocol_sha256=protocol_hash,
        protocol_sidecar_sha256=sidecar_hash,
        script_36_sha256=script_36_hash,
        authority_hashes=authority_hashes,
        frozen_snapshot=frozen_snapshot,
        governance_digest=digest.hexdigest(),
    )


def reverify_frozen_context(context: PrecontentContext) -> None:
    if sha256_file(require_regular_file(SCRIPT_REL)) != context.script_sha256:
        raise Common33Error("Script 37 changed during execution.")
    if validate_protocol_chain() != (
        context.protocol_sha256,
        context.protocol_sidecar_sha256,
        context.script_36_sha256,
    ):
        raise Common33Error("Frozen protocol chain changed during execution.")
    if verify_governed_input_hashes() != context.authority_hashes:
        raise Common33Error("A governed input changed during execution.")
    if snapshot_project() != context.frozen_snapshot:
        raise Common33Error("An existing project artifact changed during execution.")


def mint_content_capability(context: PrecontentContext) -> _MetricContentCapability:
    reverify_frozen_context(context)
    if not counters_are_zero_before_content():
        raise Common33Error("Metric-content capability boundary is contaminated.")
    require_output_absent()
    return _MetricContentCapability(_CAPABILITY_TOKEN, context.governance_digest)


def load_patient_metrics(
    capability: _MetricContentCapability,
    context: PrecontentContext,
    phase: str,
) -> pd.DataFrame:
    global METRIC_ARTIFACTS_PARSED, METRIC_ROWS_MATERIALIZED
    require_capability(capability, context)
    if phase == "A":
        relative = PHASE_A_PATIENT_REL
        schema = PHASE_A_SCHEMA
    elif phase == "B":
        relative = PHASE_B_PATIENT_REL
        schema = PHASE_B_SCHEMA
    else:
        raise Common33Error(f"Unauthorized patient-metric phase: {phase}")
    path = require_regular_file(relative)
    before = sha256_file(path)
    if before != context.authority_hashes[relative]:
        raise Common33Error(f"Phase {phase} patient-metric hash mismatch.")
    frame = pd.read_csv(path, float_precision="round_trip")
    METRIC_ARTIFACTS_PARSED += 1
    METRIC_ROWS_MATERIALIZED += int(len(frame))
    if sha256_file(path) != before:
        raise Common33Error(f"Phase {phase} patient metrics changed while parsed.")
    if tuple(frame.columns) != schema:
        raise Common33Error(f"Phase {phase} patient-metric schema is not exact.")
    integer_columns = ["patient_id", "n_spectra"]
    if phase == "A":
        integer_columns.append("outer_fold")
    for column in integer_columns:
        frame[column] = integral_series(frame[column], f"phase_{phase}.{column}")
    metric_columns = ["mae_mmol_L", "mse_mmol2_L2", "rmse_mmol_L", "bias_mmol_L"]
    for column in metric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="raise").astype(np.float64)
    values = frame[metric_columns].to_numpy(dtype=np.float64)
    if (
        len(frame) != EXPECTED_FULL_PATIENTS
        or not frame["patient_id"].is_unique
        or set(frame["patient_id"].tolist()) != set(ALL_PATIENT_IDS)
        or not np.isfinite(values).all()
        or not frame["n_spectra"].gt(0).all()
        or not frame[["mae_mmol_L", "mse_mmol2_L2", "rmse_mmol_L"]]
        .ge(0.0)
        .all()
        .all()
        or not np.isclose(
            np.square(frame["rmse_mmol_L"].to_numpy(dtype=np.float64)),
            frame["mse_mmol2_L2"].to_numpy(dtype=np.float64),
            rtol=RMSE_MSE_RTOL,
            atol=RMSE_MSE_ATOL,
        ).all()
    ):
        raise Common33Error(f"Phase {phase} patient metrics are structurally invalid.")
    if phase == "A":
        fold_counts = frame["outer_fold"].value_counts().sort_index().to_dict()
        if fold_counts != {1: 7, 2: 7, 3: 7, 4: 7, 5: 7}:
            raise Common33Error("Phase A outer-fold membership is invalid.")
    ordered = frame.sort_values("patient_id", kind="mergesort").reset_index(drop=True)
    common = ordered.loc[ordered["patient_id"].isin(COMMON_PATIENT_IDS)].copy()
    if (
        len(common) != EXPECTED_COMMON_PATIENTS
        or tuple(common["patient_id"].tolist()) != COMMON_PATIENT_IDS
        or set(ordered.loc[~ordered["patient_id"].isin(COMMON_PATIENT_IDS), "patient_id"])
        != set(EXCLUDED_PATIENT_IDS)
    ):
        raise Common33Error(f"Phase {phase} common-33 filtering is invalid.")
    return common.reset_index(drop=True)


def load_phase_c_frozen_metrics(
    capability: _MetricContentCapability, context: PrecontentContext
) -> dict[str, float]:
    global METRIC_ARTIFACTS_PARSED
    require_capability(capability, context)
    path = require_regular_file(PHASE_C_FINAL_REL)
    before = sha256_file(path)
    if before != context.authority_hashes[PHASE_C_FINAL_REL]:
        raise Common33Error("Phase C final-metrics hash mismatch.")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Common33Error("Phase C final-metrics JSON is invalid.") from exc
    METRIC_ARTIFACTS_PARSED += 1
    if sha256_file(path) != before:
        raise Common33Error("Phase C final metrics changed while parsed.")
    if not isinstance(document, dict):
        raise Common33Error("Phase C final-metrics root is not an object.")
    if (
        document.get("schema_version") != "1.0"
        or document.get("artifact_type") != "PHASE_C_FINAL_EVALUATION_METRICS"
        or document.get("status") != "PASS"
        or document.get("scientific_label") != PHASE_C_LABEL
    ):
        raise Common33Error("Phase C final-metrics identity/label is invalid.")
    cohort = document.get("cohort")
    if (
        not isinstance(cohort, dict)
        or cohort.get("patient_count") != EXPECTED_COMMON_PATIENTS
        or cohort.get("eligible_patient_ids") != list(COMMON_PATIENT_IDS)
        or cohort.get("ineligible_patient_ids") != list(EXCLUDED_PATIENT_IDS)
        or cohort.get("identity_coverage") != "666/666"
    ):
        raise Common33Error("Phase C frozen cohort contract is invalid.")
    primary = document.get("primary_metrics")
    if not isinstance(primary, dict) or set(primary) != {
        "patient_balanced_mae",
        "patient_balanced_rmse",
        "mean_patient_bias",
    }:
        raise Common33Error("Phase C primary-metric schema is invalid.")
    mae = primary["patient_balanced_mae"]
    rmse = primary["patient_balanced_rmse"]
    bias = primary["mean_patient_bias"]
    if not all(isinstance(item, dict) for item in (mae, rmse, bias)):
        raise Common33Error("Phase C primary-metric records are invalid.")
    if (
        mae.get("definition") != "mean(MAE_p)"
        or rmse.get("definition") != "sqrt(mean(MSE_p)); not mean(RMSE_p)"
        or rmse.get("definition_code") != "SQRT_MEAN_PATIENT_MSE"
        or bias.get("definition")
        != "mean(Bias_p), where Bias_p=mean(prediction-reference)"
    ):
        raise Common33Error("Phase C frozen metric definitions are invalid.")
    return {
        "patient_balanced_mae_mmol_L": native_finite_number(
            mae.get("point_estimate_mmol_L"), "phase_c.pb_mae"
        ),
        "patient_balanced_rmse_mmol_L": native_finite_number(
            rmse.get("point_estimate_mmol_L"), "phase_c.pb_rmse"
        ),
        "mean_patient_bias_mmol_L": native_finite_number(
            bias.get("point_estimate_mmol_L"), "phase_c.mean_patient_bias"
        ),
    }


def calculate_common33_metrics(
    capability: _MetricContentCapability,
    context: PrecontentContext,
    frame: pd.DataFrame,
    phase: str,
) -> dict[str, float]:
    global AUTHORIZED_AB_COMMON33_VALUES_CALCULATED
    require_capability(capability, context)
    if phase not in {"A", "B"} or tuple(frame["patient_id"].tolist()) != COMMON_PATIENT_IDS:
        raise Common33Error("Unauthorized common-33 metric input.")
    result = {
        "patient_balanced_mae_mmol_L": float(frame["mae_mmol_L"].mean()),
        "patient_balanced_rmse_mmol_L": float(
            np.sqrt(frame["mse_mmol2_L2"].mean())
        ),
        "mean_patient_bias_mmol_L": float(frame["bias_mmol_L"].mean()),
    }
    if not np.isfinite(np.asarray(list(result.values()), dtype=np.float64)).all():
        raise Common33Error(f"Phase {phase} authorized common-33 value is non-finite.")
    AUTHORIZED_AB_COMMON33_VALUES_CALCULATED += 3
    return result


def independently_rederive_common33(
    capability: _MetricContentCapability,
    context: PrecontentContext,
    frame: pd.DataFrame,
    phase: str,
) -> dict[str, float]:
    global INDEPENDENT_AB_VALUES_REDERIVED
    require_capability(capability, context)
    if phase not in {"A", "B"} or tuple(frame["patient_id"].tolist()) != COMMON_PATIENT_IDS:
        raise Common33Error("Unauthorized common-33 rederivation input.")
    count = len(frame)
    mae = math.fsum(float(value) for value in frame["mae_mmol_L"]) / count
    mse = math.fsum(float(value) for value in frame["mse_mmol2_L2"]) / count
    bias = math.fsum(float(value) for value in frame["bias_mmol_L"]) / count
    result = {
        "patient_balanced_mae_mmol_L": float(mae),
        "patient_balanced_rmse_mmol_L": float(math.sqrt(mse)),
        "mean_patient_bias_mmol_L": float(bias),
    }
    if not all(math.isfinite(value) for value in result.values()):
        raise Common33Error(f"Phase {phase} independent rederivation is non-finite.")
    INDEPENDENT_AB_VALUES_REDERIVED += 3
    return result


def verify_independent_rederivation(
    primary: Mapping[str, float], independent: Mapping[str, float], phase: str
) -> None:
    if tuple(primary) != AUTHORIZED_VALUE_KEYS or tuple(independent) != AUTHORIZED_VALUE_KEYS:
        raise Common33Error(f"Phase {phase} authorized value schema is invalid.")
    for name in AUTHORIZED_VALUE_KEYS:
        if not np.isclose(
            primary[name],
            independent[name],
            rtol=REDERIVATION_RTOL,
            atol=REDERIVATION_ATOL,
        ):
            raise Common33Error(f"Phase {phase} independent rederivation mismatch: {name}")


def validate_operation_boundary_after_calculation() -> None:
    if (
        METRIC_ARTIFACTS_PARSED != 3
        or METRIC_ROWS_MATERIALIZED != 70
        or AUTHORIZED_AB_COMMON33_VALUES_CALCULATED != 6
        or INDEPENDENT_AB_VALUES_REDERIVED != 6
        or UNAUTHORIZED_METRICS_CALCULATED != 0
        or INFERENTIAL_STATISTICS_CALCULATED != 0
        or CONFIDENCE_INTERVALS_CALCULATED != 0
        or CROSS_PHASE_DIFFERENCES_CALCULATED != 0
        or BOOTSTRAP_OR_RESAMPLING_OPERATIONS != 0
        or ORIGINAL_PREDICTION_FILES_ACCESSED != 0
        or GLUCOSE_REFERENCE_FILES_ACCESSED != 0
        or MODEL_OR_PREPROCESSING_OPERATIONS != 0
        or EXISTING_PROJECT_FILES_WRITTEN != 0
    ):
        raise Common33Error("Common-33 operation counters are invalid.")


def build_output_document(
    context: PrecontentContext,
    phase_a: Mapping[str, float],
    phase_b: Mapping[str, float],
    phase_c: Mapping[str, float],
) -> dict[str, Any]:
    input_hashes = {
        PROTOCOL_REL: context.protocol_sha256,
        PROTOCOL_SIDECAR_REL: context.protocol_sidecar_sha256,
        SCRIPT_36_REL: context.script_36_sha256,
        **context.authority_hashes,
    }
    document: dict[str, Any] = {
        "schema_version": "1.0",
        "artifact_type": "CROSS_PHASE_COMMON33_DESCRIPTIVE_SENSITIVITY",
        "status": "PASS",
        "created_at_utc": utc_now(),
        "scientific_purpose": SCIENTIFIC_PURPOSE,
        "analysis_label": ANALYSIS_LABEL,
        "scientific_scope": (
            "Side-by-side descriptive validation-regime sensitivity; not a direct "
            "paired three-way statistical comparison."
        ),
        "common_cohort": {
            "patient_ids": list(COMMON_PATIENT_IDS),
            "patient_count": EXPECTED_COMMON_PATIENTS,
            "excluded_patients": list(EXCLUDED_PATIENT_IDS),
            "phase_a_full_cohort_count": EXPECTED_FULL_PATIENTS,
            "phase_b_full_cohort_count": EXPECTED_FULL_PATIENTS,
            "phase_c_frozen_cohort_count": EXPECTED_COMMON_PATIENTS,
        },
        "phase_a_common33": {
            "source": PHASE_A_PATIENT_REL,
            "value_origin": "COMMON_33_REAGGREGATION_FROM_FROZEN_PATIENT_METRICS",
            "patient_count": EXPECTED_COMMON_PATIENTS,
            **dict(phase_a),
        },
        "phase_b_common33": {
            "source": PHASE_B_PATIENT_REL,
            "value_origin": "COMMON_33_REAGGREGATION_FROM_FROZEN_PATIENT_METRICS",
            "patient_count": EXPECTED_COMMON_PATIENTS,
            "scientific_label": PHASE_B_LABEL,
            **dict(phase_b),
        },
        "phase_c_common33": {
            "source": PHASE_C_FINAL_REL,
            "value_origin": "FROZEN_PHASE_C_POINT_ESTIMATES_NOT_RECALCULATED",
            "patient_count": EXPECTED_COMMON_PATIENTS,
            "scientific_label": PHASE_C_LABEL,
            **dict(phase_c),
        },
        "governance": {
            "protocol_sha256": context.protocol_sha256,
            "protocol_sidecar_sha256": context.protocol_sidecar_sha256,
            "script_36_sha256": context.script_36_sha256,
            "script_37_sha256": context.script_sha256,
            "input_sha256": dict(sorted(input_hashes.items())),
            "precontent_project_snapshot_sha256": (
                context.frozen_snapshot.canonical_sha256
            ),
        },
        "operation_counters": {
            "metric_artifacts_parsed": METRIC_ARTIFACTS_PARSED,
            "metric_rows_materialized": METRIC_ROWS_MATERIALIZED,
            "authorized_ab_common33_values_calculated": (
                AUTHORIZED_AB_COMMON33_VALUES_CALCULATED
            ),
            "independent_ab_values_rederived": INDEPENDENT_AB_VALUES_REDERIVED,
            "unauthorized_metrics_calculated": UNAUTHORIZED_METRICS_CALCULATED,
        },
        "safety_markers": {
            "inferential_statistics_calculated": False,
            "confidence_intervals_calculated": False,
            "new_a_c_or_b_c_differences_calculated": False,
            "existing_a_b_optimism_gap_recomputed": False,
            "original_predictions_accessed": False,
            "glucose_references_accessed": False,
            "pooled_common33_metrics_calculated": False,
            "unauthorized_metrics_calculated": False,
            "models_or_preprocessing_executed": False,
        },
        "output_package": {
            "directory": OUTPUT_REL,
            "files": list(OUTPUT_NAMES),
            "lock_written_last": True,
        },
    }
    validate_output_document(document)
    return document


def validate_output_document(document: Mapping[str, Any]) -> None:
    if set(document) != OUTPUT_TOP_LEVEL_KEYS:
        raise Common33Error("Common-33 output top-level schema is not exact.")
    if set(document["common_cohort"]) != COMMON_COHORT_KEYS:
        raise Common33Error("Common-33 cohort output schema is not exact.")
    if set(document["phase_a_common33"]) != PHASE_RESULT_KEYS:
        raise Common33Error("Phase A output schema is not exact.")
    if set(document["phase_b_common33"]) != PHASE_B_RESULT_KEYS:
        raise Common33Error("Phase B output schema is not exact.")
    if set(document["phase_c_common33"]) != PHASE_C_RESULT_KEYS:
        raise Common33Error("Phase C output schema is not exact.")
    if set(document["safety_markers"]) != SAFETY_MARKER_KEYS:
        raise Common33Error("Common-33 safety-marker schema is not exact.")
    if set(document["governance"]) != GOVERNANCE_KEYS:
        raise Common33Error("Common-33 governance schema is not exact.")
    if set(document["operation_counters"]) != OPERATION_COUNTER_KEYS:
        raise Common33Error("Common-33 operation-counter schema is not exact.")
    if set(document["output_package"]) != OUTPUT_PACKAGE_KEYS:
        raise Common33Error("Common-33 output-package schema is not exact.")
    if set(document["governance"]["input_sha256"]) != EXPECTED_INPUT_HASH_KEYS:
        raise Common33Error("Common-33 governed-input hash schema is not exact.")
    if any(document["safety_markers"].values()):
        raise Common33Error("A prohibited common-33 safety marker is true.")
    if (
        document["schema_version"] != "1.0"
        or document["artifact_type"]
        != "CROSS_PHASE_COMMON33_DESCRIPTIVE_SENSITIVITY"
        or document["status"] != "PASS"
        or document["scientific_purpose"] != SCIENTIFIC_PURPOSE
        or document["analysis_label"] != ANALYSIS_LABEL
        or document["scientific_scope"]
        != (
            "Side-by-side descriptive validation-regime sensitivity; not a direct "
            "paired three-way statistical comparison."
        )
        or document["phase_b_common33"]["scientific_label"] != PHASE_B_LABEL
        or document["phase_c_common33"]["scientific_label"] != PHASE_C_LABEL
        or document["common_cohort"]["patient_ids"] != list(COMMON_PATIENT_IDS)
        or document["common_cohort"]["excluded_patients"]
        != list(EXCLUDED_PATIENT_IDS)
        or document["common_cohort"]["patient_count"] != EXPECTED_COMMON_PATIENTS
        or document["common_cohort"]["phase_a_full_cohort_count"]
        != EXPECTED_FULL_PATIENTS
        or document["common_cohort"]["phase_b_full_cohort_count"]
        != EXPECTED_FULL_PATIENTS
        or document["common_cohort"]["phase_c_frozen_cohort_count"]
        != EXPECTED_COMMON_PATIENTS
    ):
        raise Common33Error("Common-33 output scientific/cohort contract is invalid.")
    if (
        document["phase_a_common33"]["source"] != PHASE_A_PATIENT_REL
        or document["phase_a_common33"]["value_origin"]
        != "COMMON_33_REAGGREGATION_FROM_FROZEN_PATIENT_METRICS"
        or document["phase_a_common33"]["patient_count"]
        != EXPECTED_COMMON_PATIENTS
        or document["phase_b_common33"]["source"] != PHASE_B_PATIENT_REL
        or document["phase_b_common33"]["value_origin"]
        != "COMMON_33_REAGGREGATION_FROM_FROZEN_PATIENT_METRICS"
        or document["phase_b_common33"]["patient_count"]
        != EXPECTED_COMMON_PATIENTS
        or document["phase_c_common33"]["source"] != PHASE_C_FINAL_REL
        or document["phase_c_common33"]["value_origin"]
        != "FROZEN_PHASE_C_POINT_ESTIMATES_NOT_RECALCULATED"
        or document["phase_c_common33"]["patient_count"]
        != EXPECTED_COMMON_PATIENTS
    ):
        raise Common33Error("Common-33 phase-result provenance is invalid.")
    expected_input_hashes = {
        PROTOCOL_REL: EXPECTED_PROTOCOL_SHA256,
        PROTOCOL_SIDECAR_REL: EXPECTED_PROTOCOL_SIDECAR_SHA256,
        SCRIPT_36_REL: EXPECTED_SCRIPT_36_SHA256,
        **EXPECTED_GOVERNED_INPUT_HASHES,
    }
    if (
        document["governance"]["protocol_sha256"] != EXPECTED_PROTOCOL_SHA256
        or document["governance"]["protocol_sidecar_sha256"]
        != EXPECTED_PROTOCOL_SIDECAR_SHA256
        or document["governance"]["script_36_sha256"]
        != EXPECTED_SCRIPT_36_SHA256
        or document["governance"]["input_sha256"]
        != dict(sorted(expected_input_hashes.items()))
        or document["governance"]["script_37_sha256"]
        != sha256_file(require_regular_file(SCRIPT_REL))
    ):
        raise Common33Error("Common-33 output governance hashes are invalid.")
    if document["operation_counters"] != {
        "metric_artifacts_parsed": 3,
        "metric_rows_materialized": 70,
        "authorized_ab_common33_values_calculated": 6,
        "independent_ab_values_rederived": 6,
        "unauthorized_metrics_calculated": 0,
    }:
        raise Common33Error("Common-33 output operation counters are invalid.")
    if document["output_package"] != {
        "directory": OUTPUT_REL,
        "files": list(OUTPUT_NAMES),
        "lock_written_last": True,
    }:
        raise Common33Error("Common-33 output-package contract is invalid.")
    for phase_key in ("phase_a_common33", "phase_b_common33", "phase_c_common33"):
        for name in AUTHORIZED_VALUE_KEYS:
            native_finite_number(document[phase_key][name], f"{phase_key}.{name}")
    if not json_numbers_are_finite(document):
        raise Common33Error("Common-33 output contains a non-finite number.")


def build_report(document: Mapping[str, Any]) -> str:
    a = document["phase_a_common33"]
    b = document["phase_b_common33"]
    c = document["phase_c_common33"]
    lines = [
        "# Cross-Phase Common-33 Descriptive Sensitivity Analysis",
        "",
        ANALYSIS_LABEL,
        "",
        NO_INFERENCE_STATEMENT,
        "",
        f"**Phase B scientific label:** {PHASE_B_LABEL}",
        "",
        f"**Phase C scientific label:** {PHASE_C_LABEL}",
        "",
        "The validation regimes are not identical prediction tasks. Phase A is "
        "unseen-patient validation, Phase B is a same-patient spectrum-leakage "
        "stress test, and Phase C is patient-specific temporal calibration.",
        "",
        "## Common cohort",
        "",
        f"- Patients: {','.join(str(value) for value in COMMON_PATIENT_IDS)}",
        "- Excluded from Phase C/common cohort: 18,29",
        "",
        "## Authorized descriptive values",
        "",
        "Phase A and Phase B values below are common-33 reaggregations from frozen "
        "per-patient metrics. Phase C values are frozen point estimates copied from "
        "its governed final output and were not recalculated.",
        "",
        "| Regime | PB-MAE | PB-RMSE | Mean patient bias | Origin |",
        "|---|---:|---:|---:|---|",
        (
            f"| Phase A | {a['patient_balanced_mae_mmol_L']:.17g} | "
            f"{a['patient_balanced_rmse_mmol_L']:.17g} | "
            f"{a['mean_patient_bias_mmol_L']:.17g} | Common-33 reaggregation |"
        ),
        (
            f"| Phase B | {b['patient_balanced_mae_mmol_L']:.17g} | "
            f"{b['patient_balanced_rmse_mmol_L']:.17g} | "
            f"{b['mean_patient_bias_mmol_L']:.17g} | Common-33 reaggregation |"
        ),
        (
            f"| Phase C | {c['patient_balanced_mae_mmol_L']:.17g} | "
            f"{c['patient_balanced_rmse_mmol_L']:.17g} | "
            f"{c['mean_patient_bias_mmol_L']:.17g} | Frozen point estimates; not recalculated |"
        ),
        "",
        "No confidence interval, bootstrap, p-value, hypothesis test, permutation, "
        "correlation, R2, MARD, Bland-Altman quantity, error-grid metric, "
        "glucose-range analysis, pooled common-33 metric, pooled mean bias, "
        "cross-phase difference, or new optimism gap was calculated.",
        "",
        "Lower Phase C error must not be interpreted as unseen-patient superiority; "
        "Phase C is patient-specific and calibration-dependent.",
        "",
    ]
    report = "\n".join(lines)
    if (
        ANALYSIS_LABEL not in report
        or NO_INFERENCE_STATEMENT not in report
        or PHASE_B_LABEL not in report
        or PHASE_C_LABEL not in report
    ):
        raise Common33Error("Common-33 report required statements are missing.")
    return report


def write_exclusive(path: Path, payload: bytes) -> str:
    expected_hash = hashlib.sha256(payload).hexdigest()
    created_identity: tuple[int, int] | None = None
    try:
        with path.open("xb") as handle:
            details = os.fstat(handle.fileno())
            created_identity = (int(details.st_dev), int(details.st_ino))
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if sha256_file(path) != expected_hash:
            raise Common33Error(f"Exclusive output write did not round trip: {path}")
        return expected_hash
    except BaseException as exc:
        if created_identity is not None and path_lexists(path):
            try:
                if (
                    is_link_or_reparse(path)
                    or not path.is_file()
                    or directory_identity(path) != created_identity
                ):
                    raise Common33Error(
                        f"Refused to remove an unproven partial output: {path}"
                    )
                path.unlink()
            except BaseException as cleanup_exc:
                raise Common33Error(
                    f"Could not safely remove a partial exclusive output: {path}"
                ) from cleanup_exc
        raise


def canonical_lock(entries: Mapping[str, str]) -> bytes:
    lines = [f"{entries[relative]}  {relative}" for relative in sorted(entries)]
    return ("\n".join(lines) + "\n").encode("ascii")


def directory_identity(path: Path) -> tuple[int, int]:
    details = path.stat()
    return int(details.st_dev), int(details.st_ino)


def owned_flat_directory_matches(
    path: Path,
    identity: tuple[int, int],
    expected_hashes: Mapping[str, str],
    exact_names: bool,
) -> bool:
    try:
        if not path_lexists(path) or is_link_or_reparse(path) or not path.is_dir():
            return False
        if directory_identity(path) != identity:
            return False
        members = list(path.iterdir())
        if any(is_link_or_reparse(member) or not member.is_file() for member in members):
            return False
        actual_names = {member.name for member in members}
        if exact_names and actual_names != set(expected_hashes):
            return False
        if not exact_names and not actual_names.issubset(set(expected_hashes)):
            return False
        return all(sha256_file(path / name) == expected_hashes[name] for name in actual_names)
    except (OSError, Common33Error):
        return False


def remove_owned_flat_directory(
    path: Path,
    identity: tuple[int, int],
    expected_hashes: Mapping[str, str],
    exact_names: bool,
) -> None:
    if not path_lexists(path):
        return
    if not owned_flat_directory_matches(path, identity, expected_hashes, exact_names):
        raise Common33Error(f"Refused to remove an unproven output directory: {path}")
    shutil.rmtree(path)


def validate_lock_members(
    entries: Mapping[str, str], staging: Path | None = None
) -> None:
    staged_members = {
        METRICS_OUTPUT_REL: "common33_descriptive_metrics.json",
        REPORT_OUTPUT_REL: "common33_descriptive_report.md",
    }
    for relative, expected in entries.items():
        if staging is not None and relative in staged_members:
            path = staging / staged_members[relative]
            if is_link_or_reparse(path) or not path.is_file():
                raise Common33Error(f"Missing staged lock member: {relative}")
        else:
            path = require_regular_file(relative)
        if sha256_file(path) != expected:
            raise Common33Error(f"Lock member hash mismatch: {relative}")


def validate_staged_outputs(
    staging: Path,
    expected_document: Mapping[str, Any],
    expected_report: str,
    expected_lock_entries: Mapping[str, str],
) -> None:
    if {member.name for member in staging.iterdir()} != set(OUTPUT_NAMES):
        raise Common33Error("Staged common-33 output member set is not exact.")
    metrics_path = staging / "common33_descriptive_metrics.json"
    report_path = staging / "common33_descriptive_report.md"
    lock_path = staging / "common33_descriptive_lock.sha256"
    try:
        reloaded = json.loads(metrics_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Common33Error("Staged common-33 JSON is invalid.") from exc
    if reloaded != expected_document:
        raise Common33Error("Staged common-33 JSON round trip changed values.")
    validate_output_document(reloaded)
    if report_path.read_text(encoding="utf-8") != expected_report:
        raise Common33Error("Staged common-33 report round trip failed.")
    if strict_sha256_sidecar(lock_path) != dict(expected_lock_entries):
        raise Common33Error("Staged common-33 lock is invalid.")
    validate_lock_members(expected_lock_entries, staging=staging)
    lock_mtime = lock_path.stat().st_mtime_ns
    if any(
        (staging / name).stat().st_mtime_ns > lock_mtime for name in OUTPUT_NAMES[:-1]
    ):
        raise Common33Error("Common-33 lock was not written last.")


def parent_is_owned_and_empty(path: Path, identity: tuple[int, int]) -> bool:
    try:
        return (
            path_lexists(path)
            and not is_link_or_reparse(path)
            and path.is_dir()
            and directory_identity(path) == identity
            and not any(path.iterdir())
        )
    except (OSError, Common33Error):
        return False


def publish_outputs(
    capability: _MetricContentCapability,
    context: PrecontentContext,
    document: Mapping[str, Any],
    report: str,
) -> dict[str, str]:
    require_capability(capability, context)
    require_output_absent()
    reverify_frozen_context(context)
    modeling_root = project_path("05_modeling")
    require_safe_directory(modeling_root, "05_modeling")
    parent_created = False
    parent_identity: tuple[int, int] | None = None
    staging: Path | None = None
    staging_identity: tuple[int, int] | None = None
    owned_hashes: dict[str, str] = {}
    published = False
    try:
        if not path_lexists(OUTPUT_PARENT):
            OUTPUT_PARENT.mkdir()
            parent_identity = directory_identity(OUTPUT_PARENT)
            parent_created = True
        else:
            require_safe_directory(OUTPUT_PARENT, OUTPUT_PARENT_REL)
        if path_lexists(OUTPUT_DIR):
            raise Common33Error("Common-33 output appeared before staging.")
        staging = OUTPUT_PARENT / f".common33_descriptive.{uuid.uuid4().hex}.tmp"
        staging.mkdir()
        staging_identity = directory_identity(staging)
        metrics_bytes = (
            json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode("utf-8")
        report_bytes = report.encode("utf-8")
        owned_hashes["common33_descriptive_metrics.json"] = write_exclusive(
            staging / "common33_descriptive_metrics.json", metrics_bytes
        )
        owned_hashes["common33_descriptive_report.md"] = write_exclusive(
            staging / "common33_descriptive_report.md", report_bytes
        )
        lock_entries = {
            METRICS_OUTPUT_REL: owned_hashes["common33_descriptive_metrics.json"],
            REPORT_OUTPUT_REL: owned_hashes["common33_descriptive_report.md"],
            SCRIPT_REL: context.script_sha256,
            PROTOCOL_REL: context.protocol_sha256,
            PROTOCOL_SIDECAR_REL: context.protocol_sidecar_sha256,
            SCRIPT_36_REL: context.script_36_sha256,
            **context.authority_hashes,
        }
        lock_bytes = canonical_lock(lock_entries)
        owned_hashes["common33_descriptive_lock.sha256"] = write_exclusive(
            staging / "common33_descriptive_lock.sha256", lock_bytes
        )
        validate_staged_outputs(staging, document, report, lock_entries)
        reverify_frozen_context_without_project_snapshot(context)
        excluded_precommit = (
            frozenset({OUTPUT_PARENT_REL})
            if parent_created
            else frozenset({staging.relative_to(PROJECT_ROOT).as_posix()})
        )
        if snapshot_project(excluded_precommit) != context.frozen_snapshot:
            raise Common33Error("An existing artifact changed before output commit.")
        if path_lexists(OUTPUT_DIR):
            raise Common33Error("Common-33 output appeared before atomic commit.")
        os.rename(staging, OUTPUT_DIR)
        published = True
        if not owned_flat_directory_matches(
            OUTPUT_DIR, staging_identity, owned_hashes, exact_names=True
        ):
            raise Common33Error("Published common-33 output ownership check failed.")
        published_lock = strict_sha256_sidecar(
            OUTPUT_DIR / "common33_descriptive_lock.sha256"
        )
        if published_lock != lock_entries:
            raise Common33Error("Published common-33 lock changed.")
        validate_lock_members(published_lock)
        reverify_frozen_context_without_project_snapshot(context)
        excluded_postcommit = (
            frozenset({OUTPUT_PARENT_REL})
            if parent_created
            else frozenset({OUTPUT_REL})
        )
        if snapshot_project(excluded_postcommit) != context.frozen_snapshot:
            raise Common33Error("An existing artifact changed after output commit.")
        if parent_created:
            if (
                parent_identity is None
                or directory_identity(OUTPUT_PARENT) != parent_identity
                or {member.name for member in OUTPUT_PARENT.iterdir()}
                != {"common33_descriptive"}
            ):
                raise Common33Error("Created output parent ownership is invalid.")
        return {
            f"{OUTPUT_REL}/{name}": sha256_file(OUTPUT_DIR / name)
            for name in OUTPUT_NAMES
        }
    except BaseException:
        cleanup_target = OUTPUT_DIR if published else staging
        if (
            cleanup_target is not None
            and staging_identity is not None
            and path_lexists(cleanup_target)
        ):
            remove_owned_flat_directory(
                cleanup_target,
                staging_identity,
                owned_hashes,
                exact_names=published,
            )
        if parent_created and parent_identity is not None and path_lexists(OUTPUT_PARENT):
            if parent_is_owned_and_empty(OUTPUT_PARENT, parent_identity):
                OUTPUT_PARENT.rmdir()
            else:
                raise Common33Error("Refused to remove an unproven created output parent.")
        raise


def reverify_frozen_context_without_project_snapshot(context: PrecontentContext) -> None:
    if sha256_file(require_regular_file(SCRIPT_REL)) != context.script_sha256:
        raise Common33Error("Script 37 changed during publication.")
    if validate_protocol_chain() != (
        context.protocol_sha256,
        context.protocol_sidecar_sha256,
        context.script_36_sha256,
    ):
        raise Common33Error("Protocol chain changed during publication.")
    if verify_governed_input_hashes() != context.authority_hashes:
        raise Common33Error("Governed inputs changed during publication.")


def run_evaluation() -> None:
    context = build_precontent_context()
    capability = mint_content_capability(context)
    phase_a_table = load_patient_metrics(capability, context, "A")
    phase_b_table = load_patient_metrics(capability, context, "B")
    if tuple(phase_a_table["patient_id"].tolist()) != tuple(
        phase_b_table["patient_id"].tolist()
    ):
        raise Common33Error("Phase A/B common-33 identities do not agree one-to-one.")
    phase_c_values = load_phase_c_frozen_metrics(capability, context)
    phase_a_values = calculate_common33_metrics(
        capability, context, phase_a_table, "A"
    )
    phase_b_values = calculate_common33_metrics(
        capability, context, phase_b_table, "B"
    )
    phase_a_independent = independently_rederive_common33(
        capability, context, phase_a_table, "A"
    )
    phase_b_independent = independently_rederive_common33(
        capability, context, phase_b_table, "B"
    )
    verify_independent_rederivation(phase_a_values, phase_a_independent, "A")
    verify_independent_rederivation(phase_b_values, phase_b_independent, "B")
    validate_operation_boundary_after_calculation()
    reverify_frozen_context(context)
    document = build_output_document(
        context, phase_a_values, phase_b_values, phase_c_values
    )
    report = build_report(document)
    output_hashes = publish_outputs(capability, context, document, report)
    print("CROSS-PHASE COMMON-33 DESCRIPTIVE SENSITIVITY")
    print("Status: PASS")
    print(f"Common patients: {EXPECTED_COMMON_PATIENTS}")
    print("Inferential statistics calculated: False")
    print("Confidence intervals calculated: False")
    print("Cross-phase differences calculated: False")
    print("Original predictions accessed: False")
    print("Glucose references accessed: False")
    print(f"Script 37 SHA-256: {context.script_sha256}")
    for relative, digest in output_hashes.items():
        print(f"{relative} SHA-256: {digest}")
    print("STOP")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Governed common-33 descriptive sensitivity analysis."
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Run the authorized common-33 descriptive analysis.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.evaluate:
        print("No action selected; metric contents were not parsed and no output was created.")
        return 0
    try:
        run_evaluation()
    except Exception as exc:
        print("CROSS-PHASE COMMON-33 DESCRIPTIVE SENSITIVITY")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print(f"Metric artifacts parsed before failure: {METRIC_ARTIFACTS_PARSED}")
        print(
            "Authorized A/B common-33 values calculated before failure: "
            f"{AUTHORIZED_AB_COMMON33_VALUES_CALCULATED}"
        )
        print(f"Unauthorized metrics calculated: {UNAUTHORIZED_METRICS_CALCULATED}")
        print(f"Original predictions accessed: {ORIGINAL_PREDICTION_FILES_ACCESSED > 0}")
        print(f"Glucose references accessed: {GLUCOSE_REFERENCE_FILES_ACCESSED > 0}")
        print("STOP")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
