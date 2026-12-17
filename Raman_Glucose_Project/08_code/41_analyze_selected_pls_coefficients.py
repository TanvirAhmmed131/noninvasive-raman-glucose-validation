"""Governed descriptive analysis of two frozen Phase A PLS coefficient vectors.

This source is inert unless --analyze is explicitly supplied. The authorized
path authenticates every frozen authority before parsing coefficient values,
calculates only the prospectively frozen descriptive quantities, and publishes
only the five authorized artifacts through a fail-closed transaction.

No model, preprocessing object, prediction, performance result, cross-phase
artifact, latent-component object, inferential quantity, band, peak, or
biochemical label is accessed or calculated.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib
import io
import json
import os
import platform
import stat
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


PROJECT_ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
EXPECTED_INTERPRETER = Path(
    r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
)
EXPECTED_PYTHON = "3.10.11"
EXPECTED_NUMPY = "2.2.6"

SCRIPT_RELATIVE = "08_code/41_analyze_selected_pls_coefficients.py"
PROTOCOL_RELATIVE = "02_audit/selected_pls_interpretation_protocol.md"
PROTOCOL_SIDECAR_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol_hashes.sha256"
)
SCRIPT_39_RELATIVE = "08_code/39_freeze_selected_pls_interpretation_protocol.py"
AMENDMENT_01_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol_amendment_01.md"
)
AMENDMENT_01_SIDECAR_RELATIVE = (
    "02_audit/selected_pls_interpretation_protocol_amendment_01_hashes.sha256"
)
SCRIPT_39A_RELATIVE = (
    "08_code/39a_freeze_selected_pls_interpretation_amendment_01.py"
)
SCRIPT_40_RELATIVE = "08_code/40_reconstruct_selected_pls_coefficients.py"

RECONSTRUCTION_DIRECTORY_RELATIVE = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/"
    "selected_pls_interpretation/reconstruction"
)
RECONSTRUCTION_AUDIT_RELATIVE = (
    f"{RECONSTRUCTION_DIRECTORY_RELATIVE}/"
    "selected_pls_reconstruction_audit.json"
)
RECONSTRUCTION_SIDECAR_RELATIVE = (
    f"{RECONSTRUCTION_DIRECTORY_RELATIVE}/"
    "selected_pls_reconstruction_hashes.sha256"
)
INPUT_COEFFICIENT_RELATIVES = {
    4: f"{RECONSTRUCTION_DIRECTORY_RELATIVE}/fold_04_coefficients.csv",
    5: f"{RECONSTRUCTION_DIRECTORY_RELATIVE}/fold_05_coefficients.csv",
}

OUTPUT_PARENT_RELATIVE = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/"
    "selected_pls_interpretation"
)
OUTPUT_DIRECTORY_RELATIVE = (
    f"{OUTPUT_PARENT_RELATIVE}/descriptive_analysis"
)
FOLD_OUTPUT_FILES = {
    4: "fold_04_coefficient_importance.csv",
    5: "fold_05_coefficient_importance.csv",
}
SUMMARY_FILENAME = "selected_pls_cross_fold_descriptive_summary.json"
CONSENSUS_FILENAME = "selected_pls_consensus_importance.csv"
SIDECAR_FILENAME = "selected_pls_descriptive_analysis_hashes.sha256"
AUTHORIZED_OUTPUT_FILENAMES = (
    FOLD_OUTPUT_FILES[4],
    FOLD_OUTPUT_FILES[5],
    SUMMARY_FILENAME,
    CONSENSUS_FILENAME,
    SIDECAR_FILENAME,
)

RAMAN_VARIABLE_COUNT = 940
OUTER_FOLDS = (4, 5)
TOP_K_VALUES = (20, 50, 100)
INPUT_HEADER = ("axis_index", "raman_shift_cm_1", "coefficient")
FOLD_OUTPUT_HEADER = (
    "axis_index",
    "raman_shift_cm_1",
    "coefficient",
    "absolute_coefficient",
    "normalized_absolute_coefficient",
)
CONSENSUS_HEADER = (
    "axis_index",
    "raman_shift_cm_1",
    "fold_04_normalized_absolute_coefficient",
    "fold_05_normalized_absolute_coefficient",
    "consensus_importance",
)

EXPECTED_PROTOCOL_HASH = (
    "34f89d706adbe76ae0cab563d6a63b1ba85ea5883b70fa30df4a8084176b2e64"
)
EXPECTED_PROTOCOL_SIDECAR_HASH = (
    "5865b7977afe8d65ea4d92e4192c034bb9019240f3507a9deb53ce3d3245a66d"
)
EXPECTED_SCRIPT_39_HASH = (
    "7c731167dffc9ced65899881cf1f23d12c9ab898fdd39f8c9684c3cd1765faad"
)
EXPECTED_AMENDMENT_01_HASH = (
    "a38b5ede98e2fd2417d5c5bc6de048c75f45c739dc7dbf88fd1ce81aa1b936b2"
)
EXPECTED_AMENDMENT_01_SIDECAR_HASH = (
    "3a37fdcf2728a6a0f3ca1607c503393f1b47d88e9064e635d466e113f57bfc98"
)
EXPECTED_SCRIPT_39A_HASH = (
    "a2c745013d2ce8105d9d290b2c97f95ab417cd87e68dcc8b84f3bfda6935f8c0"
)
EXPECTED_SCRIPT_40_HASH = (
    "eb42b96a8b5aaee0ac47a67ff77590cbfb47b7c179d9da9dd9d93e128f0fb8c2"
)
EXPECTED_RECONSTRUCTION_AUDIT_HASH = (
    "733a01c665084e42c3c5a5106f4c475657efc6e6983eddbc4e8b69a068d7a4db"
)
EXPECTED_RECONSTRUCTION_SIDECAR_HASH = (
    "4e44391240c108a165e7d844277feab6786048950e1a93b2304a643059b2dbc5"
)
EXPECTED_FOLD_COEFFICIENT_HASHES = {
    4: "4440199405b8f948b65e61f1e53b4e8002a17cb780f45148c5e59c8f3616fa68",
    5: "332ee167159858d2c4abf4debc7775b36b05ef5f8ed176c8306fa5f0402a6671",
}

EXPECTED_AUTHORITY_HASHES = {
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    PROTOCOL_SIDECAR_RELATIVE: EXPECTED_PROTOCOL_SIDECAR_HASH,
    SCRIPT_39_RELATIVE: EXPECTED_SCRIPT_39_HASH,
    AMENDMENT_01_RELATIVE: EXPECTED_AMENDMENT_01_HASH,
    AMENDMENT_01_SIDECAR_RELATIVE: EXPECTED_AMENDMENT_01_SIDECAR_HASH,
    SCRIPT_39A_RELATIVE: EXPECTED_SCRIPT_39A_HASH,
    SCRIPT_40_RELATIVE: EXPECTED_SCRIPT_40_HASH,
    RECONSTRUCTION_AUDIT_RELATIVE: EXPECTED_RECONSTRUCTION_AUDIT_HASH,
    RECONSTRUCTION_SIDECAR_RELATIVE: EXPECTED_RECONSTRUCTION_SIDECAR_HASH,
    INPUT_COEFFICIENT_RELATIVES[4]: EXPECTED_FOLD_COEFFICIENT_HASHES[4],
    INPUT_COEFFICIENT_RELATIVES[5]: EXPECTED_FOLD_COEFFICIENT_HASHES[5],
}

EXPECTED_PROTOCOL_SIDECAR_BYTES = (
    f"{EXPECTED_PROTOCOL_HASH}  {PROTOCOL_RELATIVE}\n"
    f"{EXPECTED_SCRIPT_39_HASH}  {SCRIPT_39_RELATIVE}\n"
).encode("ascii")

EXPECTED_AMENDMENT_01_SIDECAR_BYTES = (
    f"{EXPECTED_AMENDMENT_01_HASH}  {AMENDMENT_01_RELATIVE}\n"
    f"{EXPECTED_SCRIPT_39A_HASH}  {SCRIPT_39A_RELATIVE}\n"
).encode("ascii")

EXPECTED_RECONSTRUCTION_SIDECAR_BYTES = (
    f"{EXPECTED_PROTOCOL_HASH}  {PROTOCOL_RELATIVE}\n"
    f"{EXPECTED_AMENDMENT_01_HASH}  {AMENDMENT_01_RELATIVE}\n"
    f"{EXPECTED_FOLD_COEFFICIENT_HASHES[4]}  "
    f"{INPUT_COEFFICIENT_RELATIVES[4]}\n"
    f"{EXPECTED_FOLD_COEFFICIENT_HASHES[5]}  "
    f"{INPUT_COEFFICIENT_RELATIVES[5]}\n"
    f"{EXPECTED_RECONSTRUCTION_AUDIT_HASH}  "
    f"{RECONSTRUCTION_AUDIT_RELATIVE}\n"
    f"{EXPECTED_SCRIPT_40_HASH}  {SCRIPT_40_RELATIVE}\n"
).encode("ascii")

PROTOCOL_AUTHORITY_CHAIN = {
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    PROTOCOL_SIDECAR_RELATIVE: EXPECTED_PROTOCOL_SIDECAR_HASH,
    SCRIPT_39_RELATIVE: EXPECTED_SCRIPT_39_HASH,
    AMENDMENT_01_RELATIVE: EXPECTED_AMENDMENT_01_HASH,
    AMENDMENT_01_SIDECAR_RELATIVE: EXPECTED_AMENDMENT_01_SIDECAR_HASH,
    SCRIPT_39A_RELATIVE: EXPECTED_SCRIPT_39A_HASH,
}

EXPECTED_RECONSTRUCTION_AUDIT_KEYS = {
    "environment",
    "folds",
    "governed_source_hashes",
    "latent_component_access",
    "operation_counters",
    "performance_calculations",
    "phase_b_c_d_access",
    "prediction_calls",
    "protocol_authority_chain",
    "protocol_sha256",
    "script_40_sha256",
    "status",
}
EXPECTED_RECONSTRUCTION_OPERATION_COUNTERS = {
    "coefficient_extractions": 2,
    "latent_component_access": 0,
    "model_fit_calls": 2,
    "performance_calculations": 0,
    "phase_b_c_d_access": 0,
    "prediction_calls": 0,
    "preprocessing_fit_calls": 2,
    "preprocessing_transform_calls": 2,
    "statistical_calculations": 0,
}

INTERPRETATION_LABELS = {
    "descriptive_only": True,
    "inferential": False,
    "five_fold_stability": False,
    "phase_a_wide_importance": False,
    "biochemical_assignment": False,
    "consensus_exploratory_only": True,
}

SUMMARY_KEYS = {
    "status",
    "authority_hashes",
    "outer_folds",
    "raman_variable_count",
    "pearson_signed_coefficients",
    "spearman_absolute_coefficients",
    "sign_agreement_fraction",
    "top_k_overlap",
    "descriptive_only",
    "inferential",
    "five_fold_stability",
    "phase_a_wide_importance",
    "biochemical_assignment",
    "consensus_exploratory_only",
    "operation_counters",
}

THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)

OPERATION_COUNTERS = {
    "coefficient_files_parsed": 0,
    "within_fold_normalizations": 0,
    "pearson_signed_calculations": 0,
    "spearman_absolute_calculations": 0,
    "sign_agreement_calculations": 0,
    "top_k_overlap_calculations": 0,
    "consensus_importance_calculations": 0,
    "inferential_calculations": 0,
    "performance_calculations": 0,
    "phase_b_c_d_access": 0,
    "latent_component_access": 0,
}

FORBIDDEN_LATENT_ATTRIBUTES = frozenset(
    {
        "x_" + "weights_",
        "x_" + "loadings_",
        "x_" + "scores_",
        "x_" + "rotations_",
        "y_" + "weights_",
        "y_" + "loadings_",
        "y_" + "scores_",
        "y_" + "rotations_",
    }
)


class AnalysisError(RuntimeError):
    """A fail-closed selected-PLS descriptive-analysis error."""


@dataclass(frozen=True)
class CoefficientTable:
    axis: Any
    coefficient: Any


@dataclass(frozen=True)
class FoldImportance:
    coefficient: Any
    absolute: Any
    normalized: Any


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze only the two frozen selected Phase A PLS coefficient "
            "vectors under the governed descriptive protocol."
        )
    )
    parser.add_argument(
        "--analyze",
        action="store_true",
        help="Explicitly authorize the governed descriptive-analysis path.",
    )
    return parser.parse_args()


def same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(
        os.path.abspath(right)
    )


def path_lexists(path: Path) -> bool:
    return os.path.lexists(os.fspath(path))


def is_link_or_reparse(path: Path) -> bool:
    details = os.lstat(path)
    attributes = getattr(details, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISLNK(details.st_mode) or bool(attributes & reparse_flag)


def validate_relative_path(relative: str) -> PurePosixPath:
    if "\\" in relative:
        raise AnalysisError(f"Non-canonical governed path: {relative}")
    candidate = PurePosixPath(relative)
    if (
        candidate.is_absolute()
        or not candidate.parts
        or any(part in {"", ".", ".."} for part in candidate.parts)
    ):
        raise AnalysisError(f"Unsafe governed path: {relative}")
    return candidate


def require_safe_directory(path: Path, expected_parent: Path | None = None) -> None:
    if not path.is_dir() or is_link_or_reparse(path):
        raise AnalysisError(f"Unsafe or missing directory: {path}")
    if expected_parent is not None and path.parent != expected_parent:
        raise AnalysisError(f"Unexpected directory parent: {path}")


def require_regular_file(root: Path, relative: str) -> Path:
    normalized = validate_relative_path(relative)
    path = root.joinpath(*normalized.parts)
    cursor = root
    for part in normalized.parts[:-1]:
        cursor = cursor / part
        if not cursor.is_dir() or is_link_or_reparse(cursor):
            raise AnalysisError(f"Unsafe governed parent: {cursor}")
    if not path.is_file() or is_link_or_reparse(path):
        raise AnalysisError(f"Missing or unsafe governed file: {relative}")
    details = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise AnalysisError(f"Governed file is not singly linked: {relative}")
    if not same_path(path.resolve(strict=True), path):
        raise AnalysisError(f"Governed file resolved unexpectedly: {relative}")
    return path


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def forbidden_phase_path_fragments() -> tuple[str, str, str]:
    return (
        "05_modeling/" + "phase_" + "b",
        "05_modeling/" + "phase_" + "c",
        "06_diagnostics/" + "phase_" + "d",
    )


def verify_authority_hashes(root: Path) -> dict[str, str]:
    if len(EXPECTED_AUTHORITY_HASHES) != 11:
        raise AnalysisError("Authenticated authority membership changed.")
    if any(
        fragment in relative.lower()
        for relative in EXPECTED_AUTHORITY_HASHES
        for fragment in forbidden_phase_path_fragments()
    ):
        raise AnalysisError("Cross-phase authority access is prohibited.")

    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_AUTHORITY_HASHES.items():
        path = require_regular_file(root, relative)
        actual = sha256_file(path)
        observed[relative] = actual
        if actual != expected:
            raise AnalysisError(f"Governed raw-byte hash mismatch: {relative}")

    exact_sidecars = {
        PROTOCOL_SIDECAR_RELATIVE: EXPECTED_PROTOCOL_SIDECAR_BYTES,
        AMENDMENT_01_SIDECAR_RELATIVE: EXPECTED_AMENDMENT_01_SIDECAR_BYTES,
        RECONSTRUCTION_SIDECAR_RELATIVE: (
            EXPECTED_RECONSTRUCTION_SIDECAR_BYTES
        ),
    }
    for relative, expected_bytes in exact_sidecars.items():
        actual_bytes = require_regular_file(root, relative).read_bytes()
        if actual_bytes != expected_bytes:
            raise AnalysisError(f"Governed sidecar bytes changed: {relative}")
    return observed


def reject_duplicate_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise AnalysisError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_nonfinite_constant(token: str) -> None:
    raise AnalysisError(f"Non-finite JSON constant is prohibited: {token}")


def load_reconstruction_audit(root: Path) -> dict[str, Any]:
    path = require_regular_file(root, RECONSTRUCTION_AUDIT_RELATIVE)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_RECONSTRUCTION_AUDIT_HASH:
        raise AnalysisError("Reconstruction audit changed before parsing.")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_object,
            parse_constant=reject_nonfinite_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AnalysisError("Reconstruction audit JSON is invalid.") from exc
    if not isinstance(value, dict):
        raise AnalysisError("Reconstruction audit root must be an object.")
    return value


def validate_reconstruction_audit(root: Path) -> None:
    audit = load_reconstruction_audit(root)
    if set(audit) != EXPECTED_RECONSTRUCTION_AUDIT_KEYS:
        raise AnalysisError("Reconstruction audit schema changed.")
    if (
        audit.get("status") != "PASS"
        or audit.get("protocol_sha256") != EXPECTED_PROTOCOL_HASH
        or audit.get("script_40_sha256") != EXPECTED_SCRIPT_40_HASH
        or audit.get("protocol_authority_chain") != PROTOCOL_AUTHORITY_CHAIN
        or audit.get("operation_counters")
        != EXPECTED_RECONSTRUCTION_OPERATION_COUNTERS
        or audit.get("prediction_calls") != 0
        or audit.get("performance_calculations") != 0
        or audit.get("phase_b_c_d_access") != 0
        or audit.get("latent_component_access") != 0
    ):
        raise AnalysisError("Reconstruction audit governance checks failed.")

    governed_hashes = audit.get("governed_source_hashes")
    if not isinstance(governed_hashes, dict) or any(
        governed_hashes.get(relative) != expected
        for relative, expected in PROTOCOL_AUTHORITY_CHAIN.items()
    ):
        raise AnalysisError("Reconstruction protocol authority record changed.")

    folds = audit.get("folds")
    if not isinstance(folds, list) or len(folds) != 2:
        raise AnalysisError("Reconstruction fold audit coverage changed.")
    by_fold: dict[int, dict[str, Any]] = {}
    for record in folds:
        if not isinstance(record, dict):
            raise AnalysisError("Reconstruction fold audit is invalid.")
        fold = record.get("outer_fold")
        if isinstance(fold, bool) or not isinstance(fold, int) or fold in by_fold:
            raise AnalysisError("Reconstruction fold identity is invalid.")
        by_fold[fold] = record
    if set(by_fold) != set(OUTER_FOLDS):
        raise AnalysisError("Reconstruction fold coverage changed.")

    for fold in OUTER_FOLDS:
        record = by_fold[fold]
        if (
            record.get("preprocessing_hash_match") is not True
            or record.get("model_hash_match") is not True
            or record.get("accepted_coef_original_shape")
            != [1, RAMAN_VARIABLE_COUNT]
            or record.get("accepted_coefficient_count")
            != RAMAN_VARIABLE_COUNT
            or record.get("accepted_coefficient_dtype") != "float64"
            or record.get("coefficient_file")
            != PurePosixPath(INPUT_COEFFICIENT_RELATIVES[fold]).name
            or record.get("coefficient_file_sha256")
            != EXPECTED_FOLD_COEFFICIENT_HASHES[fold]
        ):
            raise AnalysisError(
                f"Reconstruction coefficient gate failed for fold {fold}."
            )


def require_outputs_absent(root: Path) -> None:
    output_parent = root.joinpath(*PurePosixPath(OUTPUT_PARENT_RELATIVE).parts)
    output_directory = root.joinpath(
        *PurePosixPath(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    if path_lexists(output_directory):
        raise AnalysisError(
            "Descriptive-analysis output directory already exists."
        )
    for filename in AUTHORIZED_OUTPUT_FILENAMES:
        if path_lexists(output_directory / filename):
            raise AnalysisError(f"Authorized output already exists: {filename}")
    if path_lexists(output_parent) and (
        not output_parent.is_dir() or is_link_or_reparse(output_parent)
    ):
        raise AnalysisError("Descriptive-analysis output parent is unsafe.")


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise AnalysisError("Script 41 source is not valid Python.") from exc

    forbidden_direct_imports = {"numpy", "pandas", "scipy", "sklearn"}
    forbidden_function_calls = {
        "pearson" + "r",
        "spearman" + "r",
        "corrcoef",
        "boot" + "strap",
        "permutation" + "_test",
        "mean_" + "absolute_error",
        "mean_" + "squared_error",
        "r2_" + "score",
    }
    forbidden_method_calls = {
        "fit",
        "predict",
        "transform",
        "corr",
        "quantile",
        "percentile",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name.split(".")[0] in forbidden_direct_imports
                for alias in node.names
            ):
                raise AnalysisError("Direct scientific import is prohibited.")
        if isinstance(node, ast.ImportFrom):
            module = (node.module or "").split(".")[0]
            if module in forbidden_direct_imports:
                raise AnalysisError("Direct scientific import is prohibited.")
        if isinstance(node, ast.Attribute) and (
            node.attr in FORBIDDEN_LATENT_ATTRIBUTES
        ):
            raise AnalysisError(
                f"Latent-component access is prohibited: {node.attr}"
            )
        if isinstance(node, ast.Call):
            if (
                isinstance(node.func, ast.Name)
                and node.func.id in forbidden_function_calls
            ):
                raise AnalysisError(
                    f"Unauthorized calculation call: {node.func.id}"
                )
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr
                in forbidden_function_calls.union(forbidden_method_calls)
            ):
                raise AnalysisError(
                    f"Unauthorized calculation method: {node.func.attr}"
                )

    source_text = raw.decode("utf-8")
    if "--analyze" not in source_text or "if not arguments.analyze:" not in (
        source_text
    ):
        raise AnalysisError("Explicit analysis execution gate is missing.")
    if any(
        fragment in source_text.lower()
        for fragment in forbidden_phase_path_fragments()
    ):
        raise AnalysisError("A prohibited cross-phase path exists in source.")
    return sha256_bytes(raw)


def configure_and_import_numpy() -> Any:
    if platform.python_version() != EXPECTED_PYTHON:
        raise AnalysisError("Python version differs from the frozen environment.")
    if not EXPECTED_INTERPRETER.is_file() or not same_path(
        Path(sys.executable), EXPECTED_INTERPRETER
    ):
        raise AnalysisError("Interpreter differs from the frozen environment.")
    for name in THREAD_VARIABLES:
        os.environ[name] = "1"
    if any(os.environ.get(name) != "1" for name in THREAD_VARIABLES):
        raise AnalysisError("One-thread environment could not be established.")
    if "numpy" in sys.modules:
        raise AnalysisError("NumPy was imported before authority authentication.")
    np = importlib.import_module("numpy")
    if np.__version__ != EXPECTED_NUMPY:
        raise AnalysisError("NumPy version differs from the frozen environment.")
    return np


def parse_float64(token: str, label: str, np: Any) -> Any:
    if not isinstance(token, str) or not token or token != token.strip():
        raise AnalysisError(f"Invalid float64 token: {label}")
    try:
        value = np.float64(token)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AnalysisError(f"Invalid float64 token: {label}") from exc
    if not np.isfinite(value):
        raise AnalysisError(f"Non-finite float64 value: {label}")
    return value


def load_coefficient_table(root: Path, fold: int, np: Any) -> CoefficientTable:
    relative = INPUT_COEFFICIENT_RELATIVES[fold]
    path = require_regular_file(root, relative)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_FOLD_COEFFICIENT_HASHES[fold]:
        raise AnalysisError(f"Fold {fold} coefficient source changed.")
    if (
        b"\r" in raw
        or not raw.endswith(b"\n")
        or raw.count(b"\n") != RAMAN_VARIABLE_COUNT + 1
    ):
        raise AnalysisError(f"Fold {fold} coefficient CSV is not canonical LF.")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AnalysisError(f"Fold {fold} coefficient CSV is not ASCII.") from exc

    with io.StringIO(text, newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != INPUT_HEADER:
            raise AnalysisError(f"Fold {fold} coefficient schema changed.")
        rows = list(reader)
    if len(rows) != RAMAN_VARIABLE_COUNT or any(None in row for row in rows):
        raise AnalysisError(f"Fold {fold} coefficient row count is invalid.")

    axis = np.empty(RAMAN_VARIABLE_COUNT, dtype=np.float64)
    coefficient = np.empty(RAMAN_VARIABLE_COUNT, dtype=np.float64)
    observed_indices: set[int] = set()
    for expected_index, row in enumerate(rows):
        if set(row) != set(INPUT_HEADER):
            raise AnalysisError(f"Fold {fold} coefficient row schema changed.")
        index_token = row["axis_index"]
        if index_token != str(expected_index):
            raise AnalysisError(f"Fold {fold} axis index sequence changed.")
        axis_index = int(index_token)
        if axis_index in observed_indices:
            raise AnalysisError(f"Fold {fold} contains a duplicate axis index.")
        observed_indices.add(axis_index)
        axis[axis_index] = parse_float64(
            row["raman_shift_cm_1"],
            f"fold {fold} Raman shift {axis_index}",
            np,
        )
        coefficient[axis_index] = parse_float64(
            row["coefficient"],
            f"fold {fold} coefficient {axis_index}",
            np,
        )

    if observed_indices != set(range(RAMAN_VARIABLE_COUNT)):
        raise AnalysisError(f"Fold {fold} axis coverage changed.")
    if (
        axis.shape != (RAMAN_VARIABLE_COUNT,)
        or axis.dtype != np.dtype(np.float64)
        or coefficient.shape != (RAMAN_VARIABLE_COUNT,)
        or coefficient.dtype != np.dtype(np.float64)
        or not np.isfinite(axis).all()
        or not np.isfinite(coefficient).all()
        or not np.all(np.diff(axis) > np.float64(0.0))
    ):
        raise AnalysisError(f"Fold {fold} coefficient contract failed.")
    axis.setflags(write=False)
    coefficient.setflags(write=False)
    OPERATION_COUNTERS["coefficient_files_parsed"] += 1
    return CoefficientTable(axis=axis, coefficient=coefficient)


def require_identical_axis(fold_4: CoefficientTable, fold_5: CoefficientTable, np: Any) -> None:
    if not np.array_equal(
        fold_4.axis.view(np.uint64),
        fold_5.axis.view(np.uint64),
    ):
        raise AnalysisError("Raman axes differ between folds.")


def within_fold_importance(table: CoefficientTable, np: Any) -> FoldImportance:
    absolute = np.abs(table.coefficient)
    if (
        absolute.shape != (RAMAN_VARIABLE_COUNT,)
        or absolute.dtype != np.dtype(np.float64)
        or not np.isfinite(absolute).all()
    ):
        raise AnalysisError("Absolute coefficient contract failed.")
    denominator = np.max(absolute)
    if not np.isfinite(denominator) or denominator <= np.float64(0.0):
        raise AnalysisError("Normalization denominator is invalid.")
    normalized = absolute / denominator
    if (
        normalized.shape != (RAMAN_VARIABLE_COUNT,)
        or normalized.dtype != np.dtype(np.float64)
        or not np.isfinite(normalized).all()
    ):
        raise AnalysisError("Normalized coefficient contract failed.")
    absolute.setflags(write=False)
    normalized.setflags(write=False)
    OPERATION_COUNTERS["within_fold_normalizations"] += 1
    return FoldImportance(
        coefficient=table.coefficient,
        absolute=absolute,
        normalized=normalized,
    )


def product_moment_formula(left: Any, right: Any, np: Any) -> Any:
    if (
        left.shape != (RAMAN_VARIABLE_COUNT,)
        or right.shape != (RAMAN_VARIABLE_COUNT,)
        or left.dtype != np.dtype(np.float64)
        or right.dtype != np.dtype(np.float64)
        or not np.isfinite(left).all()
        or not np.isfinite(right).all()
    ):
        raise AnalysisError("Product-moment input contract failed.")
    left_centered = left - np.mean(left, dtype=np.float64)
    right_centered = right - np.mean(right, dtype=np.float64)
    numerator = np.sum(
        left_centered * right_centered,
        dtype=np.float64,
    )
    left_sum = np.sum(left_centered * left_centered, dtype=np.float64)
    right_sum = np.sum(right_centered * right_centered, dtype=np.float64)
    denominator = np.sqrt(left_sum * right_sum)
    if (
        not np.isfinite(numerator)
        or not np.isfinite(denominator)
        or denominator <= np.float64(0.0)
    ):
        raise AnalysisError("Product-moment denominator is zero or non-finite.")
    result = numerator / denominator
    if not np.isfinite(result):
        raise AnalysisError("Product-moment result is non-finite.")
    return np.float64(result)


def exact_average_ranks(values: Any, np: Any) -> Any:
    if (
        values.shape != (RAMAN_VARIABLE_COUNT,)
        or values.dtype != np.dtype(np.float64)
        or not np.isfinite(values).all()
    ):
        raise AnalysisError("Rank input contract failed.")
    order = np.argsort(values, kind="stable")
    ranks = np.empty(RAMAN_VARIABLE_COUNT, dtype=np.float64)
    start = 0
    while start < RAMAN_VARIABLE_COUNT:
        end = start + 1
        tied_value = values[order[start]]
        while (
            end < RAMAN_VARIABLE_COUNT
            and values[order[end]] == tied_value
        ):
            end += 1
        average_rank = np.float64((start + 1 + end) / 2.0)
        ranks[order[start:end]] = average_rank
        start = end
    if not np.isfinite(ranks).all():
        raise AnalysisError("Average-rank result is non-finite.")
    ranks.setflags(write=False)
    return ranks


def sign_agreement_fraction(left: Any, right: Any, np: Any) -> Any:
    left_sign = np.sign(left)
    right_sign = np.sign(right)
    agreement_count = np.count_nonzero(left_sign == right_sign)
    result = np.float64(agreement_count) / np.float64(RAMAN_VARIABLE_COUNT)
    if not np.isfinite(result):
        raise AnalysisError("Sign-agreement result is non-finite.")
    return result


def fixed_top_k_overlap(
    left_absolute: Any,
    right_absolute: Any,
    k: int,
    np: Any,
) -> Any:
    if k not in TOP_K_VALUES:
        raise AnalysisError("Unauthorized top-k value.")
    indices = np.arange(RAMAN_VARIABLE_COUNT, dtype=np.int64)
    left_order = np.lexsort((indices, -left_absolute))
    right_order = np.lexsort((indices, -right_absolute))
    left_top = {int(value) for value in left_order[:k]}
    right_top = {int(value) for value in right_order[:k]}
    overlap = np.float64(len(left_top.intersection(right_top))) / np.float64(k)
    if not np.isfinite(overlap):
        raise AnalysisError("Top-k overlap result is non-finite.")
    return overlap


def calculate_authorized_descriptives(
    fold_4: FoldImportance,
    fold_5: FoldImportance,
    np: Any,
) -> tuple[dict[str, Any], Any]:
    pearson_signed = product_moment_formula(
        fold_4.coefficient,
        fold_5.coefficient,
        np,
    )
    OPERATION_COUNTERS["pearson_signed_calculations"] += 1

    fold_4_ranks = exact_average_ranks(fold_4.absolute, np)
    fold_5_ranks = exact_average_ranks(fold_5.absolute, np)
    spearman_absolute = product_moment_formula(
        fold_4_ranks,
        fold_5_ranks,
        np,
    )
    OPERATION_COUNTERS["spearman_absolute_calculations"] += 1

    sign_fraction = sign_agreement_fraction(
        fold_4.coefficient,
        fold_5.coefficient,
        np,
    )
    OPERATION_COUNTERS["sign_agreement_calculations"] += 1

    top_k_overlap: dict[str, Any] = {}
    for k in TOP_K_VALUES:
        top_k_overlap[f"k{k}"] = fixed_top_k_overlap(
            fold_4.absolute,
            fold_5.absolute,
            k,
            np,
        )
        OPERATION_COUNTERS["top_k_overlap_calculations"] += 1

    consensus = (
        fold_4.normalized + fold_5.normalized
    ) / np.float64(2.0)
    if (
        consensus.shape != (RAMAN_VARIABLE_COUNT,)
        or consensus.dtype != np.dtype(np.float64)
        or not np.isfinite(consensus).all()
    ):
        raise AnalysisError("Consensus-importance contract failed.")
    consensus.setflags(write=False)
    OPERATION_COUNTERS["consensus_importance_calculations"] += 1

    metrics = {
        "pearson_signed_coefficients": pearson_signed,
        "spearman_absolute_coefficients": spearman_absolute,
        "sign_agreement_fraction": sign_fraction,
        "top_k_overlap": top_k_overlap,
    }
    return metrics, consensus


def exact_float64_token(value: Any, np: Any) -> str:
    scalar = np.float64(value)
    if not np.isfinite(scalar):
        raise AnalysisError("Non-finite output scalar is prohibited.")
    token = repr(float(scalar))
    restored = np.float64(token)
    if scalar.view(np.uint64).item() != restored.view(np.uint64).item():
        raise AnalysisError("Float64 serialization is not exact.")
    return token


def fold_output_csv_bytes(
    axis: Any,
    importance: FoldImportance,
    np: Any,
) -> bytes:
    if (
        axis.shape != (RAMAN_VARIABLE_COUNT,)
        or importance.coefficient.shape != (RAMAN_VARIABLE_COUNT,)
        or importance.absolute.shape != (RAMAN_VARIABLE_COUNT,)
        or importance.normalized.shape != (RAMAN_VARIABLE_COUNT,)
    ):
        raise AnalysisError("Fold output arrays have invalid shape.")
    lines = [",".join(FOLD_OUTPUT_HEADER)]
    for axis_index in range(RAMAN_VARIABLE_COUNT):
        lines.append(
            ",".join(
                (
                    str(axis_index),
                    exact_float64_token(axis[axis_index], np),
                    exact_float64_token(
                        importance.coefficient[axis_index],
                        np,
                    ),
                    exact_float64_token(importance.absolute[axis_index], np),
                    exact_float64_token(
                        importance.normalized[axis_index],
                        np,
                    ),
                )
            )
        )
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw or raw.count(b"\n") != RAMAN_VARIABLE_COUNT + 1:
        raise AnalysisError("Fold output CSV is not canonical LF.")
    return raw


def consensus_csv_bytes(
    axis: Any,
    fold_4: FoldImportance,
    fold_5: FoldImportance,
    consensus: Any,
    np: Any,
) -> bytes:
    if (
        axis.shape != (RAMAN_VARIABLE_COUNT,)
        or fold_4.normalized.shape != (RAMAN_VARIABLE_COUNT,)
        or fold_5.normalized.shape != (RAMAN_VARIABLE_COUNT,)
        or consensus.shape != (RAMAN_VARIABLE_COUNT,)
    ):
        raise AnalysisError("Consensus output arrays have invalid shape.")
    lines = [",".join(CONSENSUS_HEADER)]
    for axis_index in range(RAMAN_VARIABLE_COUNT):
        lines.append(
            ",".join(
                (
                    str(axis_index),
                    exact_float64_token(axis[axis_index], np),
                    exact_float64_token(
                        fold_4.normalized[axis_index],
                        np,
                    ),
                    exact_float64_token(
                        fold_5.normalized[axis_index],
                        np,
                    ),
                    exact_float64_token(consensus[axis_index], np),
                )
            )
        )
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw or raw.count(b"\n") != RAMAN_VARIABLE_COUNT + 1:
        raise AnalysisError("Consensus output CSV is not canonical LF.")
    return raw


def build_summary(
    *,
    observed_authority_hashes: dict[str, str],
    script_hash: str,
    metrics: dict[str, Any],
) -> dict[str, Any]:
    expected_counters = {
        "coefficient_files_parsed": 2,
        "within_fold_normalizations": 2,
        "pearson_signed_calculations": 1,
        "spearman_absolute_calculations": 1,
        "sign_agreement_calculations": 1,
        "top_k_overlap_calculations": 3,
        "consensus_importance_calculations": 1,
        "inferential_calculations": 0,
        "performance_calculations": 0,
        "phase_b_c_d_access": 0,
        "latent_component_access": 0,
    }
    if OPERATION_COUNTERS != expected_counters:
        raise AnalysisError("Operation counters violate the frozen boundary.")
    top_k = metrics.get("top_k_overlap")
    if not isinstance(top_k, dict) or set(top_k) != {"k20", "k50", "k100"}:
        raise AnalysisError("Top-k output membership changed.")

    authority_record = {
        relative: observed_authority_hashes[relative]
        for relative in sorted(observed_authority_hashes)
    }
    authority_record[SCRIPT_RELATIVE] = script_hash
    summary = {
        "status": "PASS",
        "authority_hashes": authority_record,
        "outer_folds": list(OUTER_FOLDS),
        "raman_variable_count": RAMAN_VARIABLE_COUNT,
        "pearson_signed_coefficients": float(
            metrics["pearson_signed_coefficients"]
        ),
        "spearman_absolute_coefficients": float(
            metrics["spearman_absolute_coefficients"]
        ),
        "sign_agreement_fraction": float(
            metrics["sign_agreement_fraction"]
        ),
        "top_k_overlap": {
            "k20": float(top_k["k20"]),
            "k50": float(top_k["k50"]),
            "k100": float(top_k["k100"]),
        },
        **INTERPRETATION_LABELS,
        "operation_counters": dict(OPERATION_COUNTERS),
    }
    if set(summary) != SUMMARY_KEYS:
        raise AnalysisError("Summary JSON membership changed.")
    return summary


def canonical_json_bytes(value: dict[str, Any]) -> bytes:
    try:
        text = json.dumps(
            value,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    except (TypeError, ValueError) as exc:
        raise AnalysisError("Summary JSON is not canonically serializable.") from exc
    raw = (text + "\n").encode("ascii")
    if b"\r" in raw:
        raise AnalysisError("Summary JSON must be LF-only.")
    return raw


def canonical_sidecar_bytes(member_hashes: dict[str, str]) -> bytes:
    expected_members = {
        f"{OUTPUT_DIRECTORY_RELATIVE}/{FOLD_OUTPUT_FILES[4]}",
        f"{OUTPUT_DIRECTORY_RELATIVE}/{FOLD_OUTPUT_FILES[5]}",
        f"{OUTPUT_DIRECTORY_RELATIVE}/{SUMMARY_FILENAME}",
        f"{OUTPUT_DIRECTORY_RELATIVE}/{CONSENSUS_FILENAME}",
        SCRIPT_RELATIVE,
        PROTOCOL_RELATIVE,
        AMENDMENT_01_RELATIVE,
        RECONSTRUCTION_AUDIT_RELATIVE,
        RECONSTRUCTION_SIDECAR_RELATIVE,
    }
    if set(member_hashes) != expected_members:
        raise AnalysisError("Analysis sidecar membership changed.")
    lines: list[str] = []
    for relative in sorted(member_hashes):
        validate_relative_path(relative)
        digest = member_hashes[relative]
        if (
            len(digest) != 64
            or digest != digest.lower()
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise AnalysisError("Invalid sidecar digest.")
        lines.append(f"{digest}  {relative}")
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw:
        raise AnalysisError("Analysis sidecar must be LF-only.")
    return raw


def file_identity(path: Path) -> tuple[int, int]:
    details = os.stat(path, follow_symlinks=False)
    return int(details.st_dev), int(details.st_ino)


def owned_artifact_matches(path: Path, artifact: OwnedArtifact) -> bool:
    try:
        details = os.stat(path, follow_symlinks=False)
        return (
            path.is_file()
            and not is_link_or_reparse(path)
            and stat.S_ISREG(details.st_mode)
            and file_identity(path) == artifact.identity
            and path.read_bytes() == artifact.expected_bytes
            and sha256_file(path) == artifact.sha256
        )
    except OSError:
        return False


def write_staged_file(path: Path, content: bytes) -> OwnedArtifact:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor: int | None = None
    identity: tuple[int, int] | None = None
    try:
        descriptor = os.open(path, flags, 0o600)
        details = os.fstat(descriptor)
        identity = (int(details.st_dev), int(details.st_ino))
        view = memoryview(content)
        written = 0
        while written < len(content):
            count = os.write(descriptor, view[written:])
            if count <= 0:
                raise AnalysisError("Staged write did not make progress.")
            written += count
        os.fsync(descriptor)
    except Exception:
        if descriptor is not None:
            os.close(descriptor)
            descriptor = None
        if identity is not None and path_lexists(path):
            try:
                if file_identity(path) == identity and not is_link_or_reparse(path):
                    os.unlink(path)
            except OSError:
                pass
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)

    if identity is None:
        raise AnalysisError("Staged file identity was not captured.")
    artifact = OwnedArtifact(identity, content, sha256_bytes(content))
    if not owned_artifact_matches(path, artifact):
        try:
            if path_lexists(path) and file_identity(path) == identity:
                os.unlink(path)
        finally:
            raise AnalysisError("Staged artifact validation failed.")
    return artifact


def publish_link(staged: Path, final: Path, artifact: OwnedArtifact) -> None:
    if path_lexists(final):
        raise AnalysisError(f"Refusing to overwrite: {final.name}")
    os.link(staged, final, follow_symlinks=False)
    if not owned_artifact_matches(final, artifact):
        try:
            if path_lexists(final) and file_identity(final) == artifact.identity:
                os.unlink(final)
        finally:
            raise AnalysisError(
                f"Published artifact validation failed: {final.name}"
            )


def remove_owned(path: Path, artifact: OwnedArtifact) -> None:
    if not path_lexists(path):
        return
    if not owned_artifact_matches(path, artifact):
        raise AnalysisError(f"Refusing to remove unproven artifact: {path}")
    os.unlink(path)


def directory_identity(path: Path) -> tuple[int, int]:
    details = os.stat(path, follow_symlinks=False)
    if not stat.S_ISDIR(details.st_mode):
        raise AnalysisError(f"Expected directory: {path}")
    return int(details.st_dev), int(details.st_ino)


def remove_owned_empty_directory(
    path: Path,
    identity: tuple[int, int] | None,
) -> None:
    if identity is None or not path_lexists(path):
        return
    if (
        not path.is_dir()
        or is_link_or_reparse(path)
        or directory_identity(path) != identity
        or any(path.iterdir())
    ):
        raise AnalysisError(f"Refusing to remove unproven directory: {path}")
    os.rmdir(path)


def verify_prepublication_integrity(
    root: Path,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    reauthenticated_hashes = verify_authority_hashes(root)
    if reauthenticated_hashes != initially_authenticated_hashes:
        raise AnalysisError("An authority changed during descriptive analysis.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if sha256_file(script_path) != initially_authenticated_script_hash:
        raise AnalysisError("Script 41 changed during descriptive analysis.")


def publish_outputs(
    root: Path,
    contents: dict[str, bytes],
    *,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    if tuple(contents) != AUTHORIZED_OUTPUT_FILENAMES:
        raise AnalysisError("Output publication order or membership changed.")
    phase_a_root = (
        root / "05_modeling" / "participant_disjoint_nested_cv_phase_a"
    )
    require_safe_directory(phase_a_root, root / "05_modeling")
    output_parent = root.joinpath(*PurePosixPath(OUTPUT_PARENT_RELATIVE).parts)
    output_directory = root.joinpath(
        *PurePosixPath(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    require_outputs_absent(root)

    output_identity: tuple[int, int] | None = None
    staged: dict[str, tuple[Path, OwnedArtifact]] = {}
    published: dict[str, tuple[Path, OwnedArtifact]] = {}
    success = False
    try:
        require_safe_directory(output_parent, phase_a_root)
        if path_lexists(output_directory):
            raise AnalysisError("Analysis directory appeared during publication.")
        os.mkdir(output_directory, 0o700)
        output_identity = directory_identity(output_directory)

        token = uuid.uuid4().hex
        for name, content in contents.items():
            staged_path = output_directory / f".stage-{token}-{name}"
            artifact = write_staged_file(staged_path, content)
            staged[name] = (staged_path, artifact)

        verify_prepublication_integrity(
            root,
            initially_authenticated_hashes,
            initially_authenticated_script_hash,
        )

        for name in AUTHORIZED_OUTPUT_FILENAMES:
            staged_path, artifact = staged[name]
            final_path = output_directory / name
            publish_link(staged_path, final_path, artifact)
            published[name] = (final_path, artifact)

        for name in AUTHORIZED_OUTPUT_FILENAMES:
            staged_path, artifact = staged[name]
            remove_owned(staged_path, artifact)

        if set(path.name for path in output_directory.iterdir()) != set(
            AUTHORIZED_OUTPUT_FILENAMES
        ):
            raise AnalysisError("Unexpected output member after publication.")
        for name, (final_path, artifact) in published.items():
            if not owned_artifact_matches(final_path, artifact):
                raise AnalysisError(f"Final output changed: {name}")
        success = True
    finally:
        if not success:
            cleanup_errors: list[Exception] = []
            for name in reversed(AUTHORIZED_OUTPUT_FILENAMES):
                item = published.get(name)
                if item is not None:
                    try:
                        remove_owned(item[0], item[1])
                    except Exception as exc:
                        cleanup_errors.append(exc)
            for name in reversed(AUTHORIZED_OUTPUT_FILENAMES):
                item = staged.get(name)
                if item is not None and path_lexists(item[0]):
                    try:
                        remove_owned(item[0], item[1])
                    except Exception as exc:
                        cleanup_errors.append(exc)
            try:
                remove_owned_empty_directory(output_directory, output_identity)
            except Exception as exc:
                cleanup_errors.append(exc)
            if cleanup_errors and sys.exc_info()[0] is None:
                raise AnalysisError("Transactional cleanup failed.")


def run_analysis() -> tuple[str, dict[str, str]]:
    root = PROJECT_ROOT
    require_safe_directory(root)
    if not same_path(root.resolve(strict=True), PROJECT_ROOT):
        raise AnalysisError("Project root resolved unexpectedly.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if not same_path(Path(__file__).resolve(strict=True), script_path):
        raise AnalysisError("Script 41 execution path is not authoritative.")

    require_outputs_absent(root)
    observed_hashes = verify_authority_hashes(root)
    validate_reconstruction_audit(root)
    script_hash = validate_script_source(script_path)

    np = configure_and_import_numpy()
    tables = {
        fold: load_coefficient_table(root, fold, np)
        for fold in OUTER_FOLDS
    }
    require_identical_axis(tables[4], tables[5], np)
    importance = {
        fold: within_fold_importance(tables[fold], np)
        for fold in OUTER_FOLDS
    }
    metrics, consensus = calculate_authorized_descriptives(
        importance[4],
        importance[5],
        np,
    )

    fold_contents = {
        fold: fold_output_csv_bytes(
            tables[fold].axis,
            importance[fold],
            np,
        )
        for fold in OUTER_FOLDS
    }
    consensus_content = consensus_csv_bytes(
        tables[4].axis,
        importance[4],
        importance[5],
        consensus,
        np,
    )
    summary_document = build_summary(
        observed_authority_hashes=observed_hashes,
        script_hash=script_hash,
        metrics=metrics,
    )
    summary_content = canonical_json_bytes(summary_document)

    member_hashes = {
        f"{OUTPUT_DIRECTORY_RELATIVE}/{FOLD_OUTPUT_FILES[4]}": sha256_bytes(
            fold_contents[4]
        ),
        f"{OUTPUT_DIRECTORY_RELATIVE}/{FOLD_OUTPUT_FILES[5]}": sha256_bytes(
            fold_contents[5]
        ),
        f"{OUTPUT_DIRECTORY_RELATIVE}/{SUMMARY_FILENAME}": sha256_bytes(
            summary_content
        ),
        f"{OUTPUT_DIRECTORY_RELATIVE}/{CONSENSUS_FILENAME}": sha256_bytes(
            consensus_content
        ),
        SCRIPT_RELATIVE: script_hash,
        PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
        AMENDMENT_01_RELATIVE: EXPECTED_AMENDMENT_01_HASH,
        RECONSTRUCTION_AUDIT_RELATIVE: EXPECTED_RECONSTRUCTION_AUDIT_HASH,
        RECONSTRUCTION_SIDECAR_RELATIVE: (
            EXPECTED_RECONSTRUCTION_SIDECAR_HASH
        ),
    }
    sidecar_content = canonical_sidecar_bytes(member_hashes)

    output_contents = {
        FOLD_OUTPUT_FILES[4]: fold_contents[4],
        FOLD_OUTPUT_FILES[5]: fold_contents[5],
        SUMMARY_FILENAME: summary_content,
        CONSENSUS_FILENAME: consensus_content,
        SIDECAR_FILENAME: sidecar_content,
    }
    publish_outputs(
        root,
        output_contents,
        initially_authenticated_hashes=observed_hashes,
        initially_authenticated_script_hash=script_hash,
    )
    output_hashes = {
        name: sha256_bytes(content)
        for name, content in output_contents.items()
    }
    return script_hash, output_hashes


def print_inert_summary() -> None:
    print("SELECTED PLS COEFFICIENT DESCRIPTIVE ANALYSIS")
    print("")
    print("Status: INERT")
    print("Explicit --analyze supplied: False")
    print("Statistics calculated: 0")
    print("Performance calculations: 0")
    print("Phase B/C/D access: 0")
    print("STOP.")


def print_success_summary(
    script_hash: str,
    output_hashes: dict[str, str],
) -> None:
    print("SELECTED PLS COEFFICIENT DESCRIPTIVE ANALYSIS")
    print("")
    print("Status: PASS")
    print("Descriptive only: True")
    print("Inferential: False")
    print("Performance calculations: 0")
    print("Phase B/C/D access: 0")
    print(f"Script 41 SHA-256: {script_hash}")
    for name in AUTHORIZED_OUTPUT_FILENAMES:
        print(f"{name} SHA-256: {output_hashes[name]}")
    print("STOP.")


def main() -> int:
    arguments = parse_args()
    if not arguments.analyze:
        print_inert_summary()
        return 0
    try:
        script_hash, output_hashes = run_analysis()
    except Exception as exc:
        print("SELECTED PLS COEFFICIENT DESCRIPTIVE ANALYSIS")
        print("")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print("Performance calculations: 0")
        print("Phase B/C/D access: 0")
        print("STOP.")
        return 1
    print_success_summary(script_hash, output_hashes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
