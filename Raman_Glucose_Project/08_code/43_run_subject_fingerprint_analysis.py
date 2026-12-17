"""Run the governed descriptive Subject-Fingerprint Analysis.

This source is inert unless ``--analyze`` is explicitly supplied.  The
authorized path authenticates every frozen authority before importing NumPy or
performing any scientific calculation.  It uses only raw Raman spectra and the
four governed identity/day manifest prefix fields.

The analysis is descriptive only.  It does not access a glucose target or any
validation-phase result, fit a model, perform inferential analysis, or create a
figure.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib
import json
import os
import stat
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


PROJECT_ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
ANALYSIS_LABEL = (
    "Descriptive subject-fingerprint analysis using day-held-out raw Raman spectra."
)

SCRIPT_RELATIVE = "08_code/43_run_subject_fingerprint_analysis.py"
PROTOCOL_RELATIVE = "02_audit/subject_fingerprint_analysis_protocol.md"
PROTOCOL_SIDECAR_RELATIVE = (
    "02_audit/subject_fingerprint_analysis_protocol_hashes.sha256"
)
SCRIPT_42_RELATIVE = "08_code/42_freeze_subject_fingerprint_protocol.py"
MANIFEST_RELATIVE = "02_audit/participant_disjoint_outer_fold_manifest.csv"
SPECTRA_RELATIVE = "01_raw_extracted/spectra.npy"
RAMAN_AXIS_RELATIVE = "01_raw_extracted/raman_axis.npy"

OUTPUT_DIRECTORY_RELATIVE = "06_diagnostics/subject_fingerprint_analysis"
PATIENT_DAY_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/subject_fingerprint_patient_day_results.csv"
)
PATIENT_SUMMARY_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/subject_fingerprint_patient_summary.csv"
)
SUMMARY_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/subject_fingerprint_summary.json"
)
PCA_COORDINATES_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/subject_fingerprint_pca_coordinates.csv"
)
PCA_SUMMARY_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/subject_fingerprint_pca_summary.json"
)
HASH_SIDECAR_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/subject_fingerprint_analysis_hashes.sha256"
)

NUMERICAL_OUTPUT_RELATIVES = (
    PATIENT_DAY_OUTPUT_RELATIVE,
    PATIENT_SUMMARY_OUTPUT_RELATIVE,
    SUMMARY_OUTPUT_RELATIVE,
    PCA_COORDINATES_OUTPUT_RELATIVE,
    PCA_SUMMARY_OUTPUT_RELATIVE,
)
AUTHORIZED_OUTPUT_RELATIVES = NUMERICAL_OUTPUT_RELATIVES + (
    HASH_SIDECAR_OUTPUT_RELATIVE,
)
HASH_SIDECAR_MEMBER_RELATIVES = NUMERICAL_OUTPUT_RELATIVES + (
    SCRIPT_RELATIVE,
    PROTOCOL_RELATIVE,
    PROTOCOL_SIDECAR_RELATIVE,
)

EXPECTED_PROTOCOL_HASH = (
    "4435bef60171028a2d687c0998ab89f1feb2a66d9977d6efabcbdaf30ec00ccf"
)
EXPECTED_PROTOCOL_SIDECAR_HASH = (
    "efc0b6f64bfb20ec24e81a9725c5190bd4b9f73f7136189fd9c5bbdde7a4fcdd"
)
EXPECTED_SCRIPT_42_HASH = (
    "b137bbbc43a414d0b82ab1c894271c1a4800bbab1a728d13109caef391b9139b"
)
EXPECTED_MANIFEST_HASH = (
    "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f"
)
EXPECTED_SPECTRA_HASH = (
    "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
)
EXPECTED_RAMAN_AXIS_HASH = (
    "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
)

EXPECTED_AUTHORITY_HASHES = {
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    PROTOCOL_SIDECAR_RELATIVE: EXPECTED_PROTOCOL_SIDECAR_HASH,
    SCRIPT_42_RELATIVE: EXPECTED_SCRIPT_42_HASH,
    MANIFEST_RELATIVE: EXPECTED_MANIFEST_HASH,
    SPECTRA_RELATIVE: EXPECTED_SPECTRA_HASH,
    RAMAN_AXIS_RELATIVE: EXPECTED_RAMAN_AXIS_HASH,
}
EXPECTED_PROTOCOL_SIDECAR_MEMBERS = {
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    SCRIPT_42_RELATIVE: EXPECTED_SCRIPT_42_HASH,
}

EXPECTED_SPECTRUM_COUNT = 4341
EXPECTED_PATIENT_COUNT = 35
EXPECTED_RAMAN_VARIABLE_COUNT = 940
EXPECTED_PATIENT_DAY_COUNT = 1065
EXPECTED_PATIENT_IDS = tuple(range(1, EXPECTED_PATIENT_COUNT + 1))
EXPECTED_OTHER_CORRELATIONS_PER_DAY = EXPECTED_PATIENT_COUNT - 1
EXPECTED_CANDIDATE_CORRELATIONS_PER_DAY = (
    1 + EXPECTED_OTHER_CORRELATIONS_PER_DAY
)
EXPECTED_PEARSON_CORRELATION_COUNT = (
    EXPECTED_PATIENT_DAY_COUNT * EXPECTED_CANDIDATE_CORRELATIONS_PER_DAY
)

EXPECTED_PATIENT_SPECTRUM_COUNTS = {
    1: 121,
    2: 236,
    3: 120,
    4: 126,
    5: 117,
    6: 115,
    7: 121,
    8: 122,
    9: 114,
    10: 121,
    11: 120,
    12: 122,
    13: 108,
    14: 122,
    15: 121,
    16: 221,
    17: 118,
    18: 220,
    19: 116,
    20: 123,
    21: 122,
    22: 115,
    23: 126,
    24: 118,
    25: 123,
    26: 120,
    27: 114,
    28: 78,
    29: 11,
    30: 118,
    31: 119,
    32: 114,
    33: 119,
    34: 121,
    35: 119,
}
EXPECTED_PATIENT_DAY_COUNTS = {
    1: 31,
    2: 31,
    3: 31,
    4: 32,
    5: 31,
    6: 30,
    7: 31,
    8: 31,
    9: 30,
    10: 31,
    11: 30,
    12: 33,
    13: 31,
    14: 31,
    15: 31,
    16: 31,
    17: 31,
    18: 29,
    19: 31,
    20: 33,
    21: 34,
    22: 31,
    23: 32,
    24: 31,
    25: 32,
    26: 30,
    27: 30,
    28: 30,
    29: 6,
    30: 30,
    31: 31,
    32: 33,
    33: 32,
    34: 31,
    35: 32,
}

REQUIRED_MANIFEST_PREFIX = (
    b"spectrum_id",
    b"source_row",
    b"patient_id",
    b"analysis_day",
)
PATIENT_DAY_SCHEMA = (
    "patient_id",
    "analysis_day",
    "n_spectra",
    "within_patient_similarity",
    "mean_between_patient_similarity",
    "within_minus_between_similarity",
    "predicted_patient_id",
    "identification_correct",
)
PATIENT_SUMMARY_SCHEMA = (
    "patient_id",
    "n_observed_days",
    "mean_within_patient_similarity",
    "mean_between_patient_similarity",
    "mean_within_minus_between_similarity",
    "top1_identification_accuracy",
)
SUMMARY_KEYS = (
    "status",
    "representation",
    "number_of_patients",
    "number_of_patient_days",
    "patient_macro_mean_within_patient_similarity",
    "patient_macro_mean_between_patient_similarity",
    "patient_macro_mean_within_minus_between_similarity",
    "patient_macro_top1_identification_accuracy",
    "pooled_patient_day_top1_accuracy",
    "random_chance_top1_accuracy",
    "descriptive_only",
    "inferential",
    "causal_mechanism_proven",
)
PCA_COORDINATES_SCHEMA = (
    "patient_id",
    "analysis_day",
    "n_spectra",
    "PC1",
    "PC2",
)
PCA_SUMMARY_KEYS = (
    "PC1_explained_variance_ratio",
    "PC2_explained_variance_ratio",
    "pca_descriptive_only",
)

OPERATION_COUNTERS = {
    "spectra_arrays_loaded": 0,
    "spectra_rows_used": 0,
    "patient_day_means_calculated": 0,
    "own_templates_calculated": 0,
    "other_templates_calculated": 0,
    "pearson_correlations_calculated": 0,
    "patient_day_identifications_calculated": 0,
    "pca_svd_calls": 0,
    "glucose_target_accesses": 0,
    "phase_result_accesses": 0,
    "models_fitted": 0,
    "inferential_statistics_calculated": 0,
}


class AnalysisError(RuntimeError):
    """A fail-closed governed-analysis error."""


@dataclass(frozen=True)
class ManifestRecord:
    spectrum_id: str
    source_row: int
    patient_id: int
    analysis_day: int


@dataclass(frozen=True)
class PatientDayResult:
    patient_id: int
    analysis_day: int
    n_spectra: int
    within_patient_similarity: Any
    mean_between_patient_similarity: Any
    within_minus_between_similarity: Any
    predicted_patient_id: int
    identification_correct: bool


@dataclass(frozen=True)
class PatientSummary:
    patient_id: int
    n_observed_days: int
    mean_within_patient_similarity: Any
    mean_between_patient_similarity: Any
    mean_within_minus_between_similarity: Any
    top1_identification_accuracy: Any


@dataclass(frozen=True)
class PcaCoordinate:
    patient_id: int
    analysis_day: int
    n_spectra: int
    pc1: Any
    pc2: Any


@dataclass(frozen=True)
class AnalysisProducts:
    patient_day_results: tuple[PatientDayResult, ...]
    patient_summaries: tuple[PatientSummary, ...]
    summary: dict[str, object]
    pca_coordinates: tuple[PcaCoordinate, ...]
    pca_summary: dict[str, object]


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the governed descriptive Subject-Fingerprint Analysis.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--analyze",
        action="store_true",
        help="Explicitly authorize the frozen numerical analysis.",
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


def is_lower_sha256(digest: str) -> bool:
    return (
        len(digest) == 64
        and digest == digest.lower()
        and all(character in "0123456789abcdef" for character in digest)
    )


def forbidden_result_path_fragments() -> tuple[str, str, str, str]:
    return (
        "05_modeling/" + "participant_disjoint_nested_cv_" + "phase_a",
        "05_modeling/" + "phase_" + "b",
        "05_modeling/" + "phase_" + "c",
        "06_diagnostics/" + "phase_" + "d",
    )


def canonical_hash_sidecar_bytes(
    member_hashes: dict[str, str],
    expected_members: tuple[str, ...] | set[str],
) -> bytes:
    expected_set = set(expected_members)
    if set(member_hashes) != expected_set or len(member_hashes) != len(expected_set):
        raise AnalysisError("Hash-sidecar membership changed.")
    lines: list[str] = []
    for relative in sorted(member_hashes):
        validate_relative_path(relative)
        digest = member_hashes[relative]
        if not is_lower_sha256(digest):
            raise AnalysisError("Invalid hash-sidecar digest.")
        lines.append(f"{digest}  {relative}")
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AnalysisError("Hash sidecar is not canonical LF-only ASCII.")
    return raw


def authenticate_authorities(root: Path) -> dict[str, str]:
    expected_members = {
        PROTOCOL_RELATIVE,
        PROTOCOL_SIDECAR_RELATIVE,
        SCRIPT_42_RELATIVE,
        MANIFEST_RELATIVE,
        SPECTRA_RELATIVE,
        RAMAN_AXIS_RELATIVE,
    }
    if (
        set(EXPECTED_AUTHORITY_HASHES) != expected_members
        or len(EXPECTED_AUTHORITY_HASHES) != len(expected_members)
    ):
        raise AnalysisError("Frozen authority membership changed.")
    if any(
        fragment in relative.lower()
        for relative in EXPECTED_AUTHORITY_HASHES
        for fragment in forbidden_result_path_fragments()
    ):
        raise AnalysisError("A validation-phase result path is prohibited.")

    observed: dict[str, str] = {}
    for relative, expected_hash in EXPECTED_AUTHORITY_HASHES.items():
        if not is_lower_sha256(expected_hash):
            raise AnalysisError("A frozen authority pin is malformed.")
        path = require_regular_file(root, relative)
        actual_hash = sha256_file(path)
        observed[relative] = actual_hash
        if actual_hash != expected_hash:
            raise AnalysisError(f"Frozen authority hash mismatch: {relative}")

    sidecar_path = require_regular_file(root, PROTOCOL_SIDECAR_RELATIVE)
    observed_sidecar = sidecar_path.read_bytes()
    expected_sidecar = canonical_hash_sidecar_bytes(
        EXPECTED_PROTOCOL_SIDECAR_MEMBERS,
        {PROTOCOL_RELATIVE, SCRIPT_42_RELATIVE},
    )
    if observed_sidecar != expected_sidecar:
        raise AnalysisError("Frozen protocol sidecar bytes or membership changed.")
    return observed


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise AnalysisError("Script 43 source is not valid Python.") from exc

    prohibited_import_roots = {
        "numpy",
        "pan" + "das",
        "sc" + "ipy",
        "sk" + "learn",
    }
    prohibited_call_attributes = {
        "pearson" + "r",
        "corr" + "coef",
        "f" + "it",
        "fit_" + "transform",
        "trans" + "form",
        "pre" + "dict",
        "predict_" + "proba",
    }
    numpy_import_calls = 0
    numpy_load_calls = 0
    numpy_svd_calls = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name.split(".")[0] in prohibited_import_roots
                for alias in node.names
            ):
                raise AnalysisError("A prohibited scientific import exists.")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in prohibited_import_roots:
                raise AnalysisError("A prohibited scientific import exists.")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                if node.func.attr in prohibited_call_attributes:
                    raise AnalysisError("A prohibited scientific call exists.")
                if (
                    node.func.attr == "import_module"
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "importlib"
                ):
                    if (
                        len(node.args) != 1
                        or not isinstance(node.args[0], ast.Constant)
                        or node.args[0].value != "numpy"
                    ):
                        raise AnalysisError("Unexpected dynamic import exists.")
                    numpy_import_calls += 1
                if (
                    node.func.attr == "load"
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "numpy"
                ):
                    keywords = {keyword.arg: keyword.value for keyword in node.keywords}
                    allow_pickle = keywords.get("allow_pickle")
                    if (
                        len(node.args) != 1
                        or not isinstance(allow_pickle, ast.Constant)
                        or allow_pickle.value is not False
                    ):
                        raise AnalysisError("NumPy load contract changed.")
                    numpy_load_calls += 1
                if (
                    node.func.attr == "svd"
                    and isinstance(node.func.value, ast.Attribute)
                    and node.func.value.attr == "linalg"
                    and isinstance(node.func.value.value, ast.Name)
                    and node.func.value.value.id == "numpy"
                ):
                    keywords = {keyword.arg: keyword.value for keyword in node.keywords}
                    full_matrices = keywords.get("full_matrices")
                    if (
                        len(node.args) != 1
                        or not isinstance(full_matrices, ast.Constant)
                        or full_matrices.value is not False
                    ):
                        raise AnalysisError("PCA SVD contract changed.")
                    numpy_svd_calls += 1

    source_text = raw.decode("utf-8")
    forbidden_target_field = "glucose_" + "mmol_" + "L"
    if forbidden_target_field in source_text:
        raise AnalysisError("A glucose-target field access exists in Script 43.")
    if any(
        fragment in source_text.lower()
        for fragment in forbidden_result_path_fragments()
    ):
        raise AnalysisError("A validation-phase result path exists in Script 43.")
    if "--analyze" not in source_text or "if not arguments.analyze:" not in source_text:
        raise AnalysisError("Explicit analyze gate is missing.")
    if (numpy_import_calls, numpy_load_calls, numpy_svd_calls) != (1, 1, 1):
        raise AnalysisError("Scientific import/load/SVD surface changed.")
    return sha256_bytes(raw)


def require_output_location_absent(root: Path) -> None:
    output_directory = root.joinpath(
        *validate_relative_path(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    if path_lexists(output_directory):
        raise AnalysisError(
            "Refusing to use an existing governed analysis output directory."
        )
    for relative in AUTHORIZED_OUTPUT_RELATIVES:
        path = root.joinpath(*validate_relative_path(relative).parts)
        if path_lexists(path):
            raise AnalysisError(f"Refusing to overwrite governed output: {relative}")


def parse_canonical_integer(
    token: bytes,
    *,
    label: str,
    positive: bool,
) -> int:
    if not token or any(value < 48 or value > 57 for value in token):
        raise AnalysisError(f"{label} is not a finite canonical integer.")
    try:
        text = token.decode("ascii")
        value = int(text)
    except (UnicodeDecodeError, ValueError) as exc:
        raise AnalysisError(f"{label} is not a valid integer.") from exc
    if str(value) != text or (positive and value <= 0):
        raise AnalysisError(f"{label} is outside its valid integer domain.")
    return value


def parse_spectrum_id(token: bytes, row_number: int) -> str:
    if (
        not token
        or token != token.strip()
        or any(value < 33 or value > 126 for value in token)
    ):
        raise AnalysisError(f"Invalid spectrum_id at manifest row {row_number}.")
    try:
        return token.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AnalysisError(
            f"Non-ASCII spectrum_id at manifest row {row_number}."
        ) from exc


def parse_manifest_identity_day_prefix(root: Path) -> tuple[ManifestRecord, ...]:
    path = require_regular_file(root, MANIFEST_RELATIVE)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_MANIFEST_HASH:
        raise AnalysisError("Manifest changed before governed prefix parsing.")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AnalysisError("Manifest must use canonical LF termination.")
    lines = raw[:-1].split(b"\n")
    if len(lines) != EXPECTED_SPECTRUM_COUNT + 1:
        raise AnalysisError("Manifest row count changed.")

    header_parts = lines[0].split(b",", 4)
    if (
        len(header_parts) != 5
        or tuple(header_parts[:4]) != REQUIRED_MANIFEST_PREFIX
    ):
        raise AnalysisError("Manifest identity/day prefix schema changed.")

    records: list[ManifestRecord] = []
    spectrum_ids: set[str] = set()
    source_rows: set[int] = set()
    patient_spectrum_counts = {
        patient_id: 0 for patient_id in EXPECTED_PATIENT_IDS
    }
    patient_days = {patient_id: set() for patient_id in EXPECTED_PATIENT_IDS}

    for row_number, line in enumerate(lines[1:], start=1):
        parts = line.split(b",", 4)
        if len(parts) != 5:
            raise AnalysisError(f"Malformed manifest row {row_number}.")
        governed_prefix = parts[:4]
        spectrum_id = parse_spectrum_id(governed_prefix[0], row_number)
        source_row = parse_canonical_integer(
            governed_prefix[1],
            label=f"source_row at manifest row {row_number}",
            positive=False,
        )
        patient_id = parse_canonical_integer(
            governed_prefix[2],
            label=f"patient_id at manifest row {row_number}",
            positive=True,
        )
        analysis_day = parse_canonical_integer(
            governed_prefix[3],
            label=f"analysis_day at manifest row {row_number}",
            positive=False,
        )
        if spectrum_id in spectrum_ids:
            raise AnalysisError("Duplicate spectrum_id in manifest.")
        if source_row in source_rows:
            raise AnalysisError("Duplicate source_row in manifest.")
        if patient_id not in patient_spectrum_counts:
            raise AnalysisError("Patient cohort differs from IDs 1 through 35.")
        spectrum_ids.add(spectrum_id)
        source_rows.add(source_row)
        patient_spectrum_counts[patient_id] += 1
        patient_days[patient_id].add(analysis_day)
        records.append(
            ManifestRecord(
                spectrum_id=spectrum_id,
                source_row=source_row,
                patient_id=patient_id,
                analysis_day=analysis_day,
            )
        )

    if len(spectrum_ids) != EXPECTED_SPECTRUM_COUNT:
        raise AnalysisError("Unique spectrum_id count changed.")
    if source_rows != set(range(EXPECTED_SPECTRUM_COUNT)):
        raise AnalysisError("source_row must exactly cover 0 through 4340.")
    if patient_spectrum_counts != EXPECTED_PATIENT_SPECTRUM_COUNTS:
        raise AnalysisError("Frozen per-patient spectrum counts changed.")
    observed_day_counts = {
        patient_id: len(patient_days[patient_id])
        for patient_id in EXPECTED_PATIENT_IDS
    }
    if observed_day_counts != EXPECTED_PATIENT_DAY_COUNTS:
        raise AnalysisError("Frozen per-patient observed-day counts changed.")
    if sum(observed_day_counts.values()) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("Frozen patient-day count changed.")
    if any(day < 0 for days in patient_days.values() for day in days):
        raise AnalysisError("A negative analysis_day was admitted.")

    records.sort(key=lambda record: record.source_row)
    if tuple(record.source_row for record in records) != tuple(
        range(EXPECTED_SPECTRUM_COUNT)
    ):
        raise AnalysisError("Deterministic source_row ordering failed.")
    return tuple(records)


def require_zero_unauthorized_operations() -> None:
    for name in (
        "glucose_target_accesses",
        "phase_result_accesses",
        "models_fitted",
        "inferential_statistics_calculated",
    ):
        if OPERATION_COUNTERS[name] != 0:
            raise AnalysisError(f"Unauthorized operation counter is nonzero: {name}")


def load_raw_spectra(root: Path, numpy: Any) -> Any:
    path = require_regular_file(root, SPECTRA_RELATIVE)
    if sha256_file(path) != EXPECTED_SPECTRA_HASH:
        raise AnalysisError("Raw spectra changed before array loading.")
    spectra = numpy.load(path, allow_pickle=False)
    OPERATION_COUNTERS["spectra_arrays_loaded"] += 1
    if not isinstance(spectra, numpy.ndarray):
        raise AnalysisError("Raw spectra input is not a NumPy array.")
    if spectra.shape != (EXPECTED_SPECTRUM_COUNT, EXPECTED_RAMAN_VARIABLE_COUNT):
        raise AnalysisError("Raw spectra shape changed.")
    if not numpy.issubdtype(spectra.dtype, numpy.floating):
        raise AnalysisError("Raw spectra dtype must be floating numeric.")
    if not bool(numpy.isfinite(spectra).all()):
        raise AnalysisError("Raw spectra contain a non-finite value.")
    return spectra


def finite_float64(value: Any, *, label: str, numpy: Any) -> Any:
    scalar = numpy.float64(value)
    if scalar.ndim != 0 or not bool(numpy.isfinite(scalar)):
        raise AnalysisError(f"Non-finite float64 value: {label}")
    return scalar


def direct_pearson(x: Any, y: Any, numpy: Any) -> Any:
    if (
        x.shape != (EXPECTED_RAMAN_VARIABLE_COUNT,)
        or y.shape != (EXPECTED_RAMAN_VARIABLE_COUNT,)
    ):
        raise AnalysisError("Pearson vectors do not have exactly 940 values.")
    x64 = numpy.asarray(x, dtype=numpy.float64)
    y64 = numpy.asarray(y, dtype=numpy.float64)
    if not bool(numpy.isfinite(x64).all()) or not bool(numpy.isfinite(y64).all()):
        raise AnalysisError("Pearson input contains a non-finite value.")
    x_centered = x64 - numpy.mean(x64, dtype=numpy.float64)
    y_centered = y64 - numpy.mean(y64, dtype=numpy.float64)
    numerator = numpy.sum(x_centered * y_centered, dtype=numpy.float64)
    x_sum_squares = numpy.sum(x_centered * x_centered, dtype=numpy.float64)
    y_sum_squares = numpy.sum(y_centered * y_centered, dtype=numpy.float64)
    denominator_product = x_sum_squares * y_sum_squares
    if (
        not bool(numpy.isfinite(numerator))
        or not bool(numpy.isfinite(x_sum_squares))
        or not bool(numpy.isfinite(y_sum_squares))
        or not bool(numpy.isfinite(denominator_product))
        or denominator_product <= numpy.float64(0.0)
    ):
        raise AnalysisError("Pearson numerator or denominator is invalid.")
    denominator = numpy.sqrt(denominator_product)
    if not bool(numpy.isfinite(denominator)) or denominator <= numpy.float64(0.0):
        raise AnalysisError("Pearson denominator is zero or non-finite.")
    result = numpy.float64(numerator / denominator)
    if not bool(numpy.isfinite(result)):
        raise AnalysisError("Pearson result is non-finite.")
    OPERATION_COUNTERS["pearson_correlations_calculated"] += 1
    return result


def arithmetic_mean_float64(values: list[Any], *, label: str, numpy: Any) -> Any:
    if not values:
        raise AnalysisError(f"Cannot average an empty collection: {label}")
    array = numpy.asarray(values, dtype=numpy.float64)
    if array.ndim != 1 or not bool(numpy.isfinite(array).all()):
        raise AnalysisError(f"Invalid values for arithmetic mean: {label}")
    return finite_float64(
        numpy.mean(array, dtype=numpy.float64),
        label=label,
        numpy=numpy,
    )


def build_group_inventory(
    records: tuple[ManifestRecord, ...],
) -> tuple[
    dict[tuple[int, int], tuple[int, ...]],
    dict[int, tuple[int, ...]],
]:
    patient_day_rows_mutable: dict[tuple[int, int], list[int]] = {}
    patient_rows_mutable = {
        patient_id: [] for patient_id in EXPECTED_PATIENT_IDS
    }
    for record in records:
        key = (record.patient_id, record.analysis_day)
        patient_day_rows_mutable.setdefault(key, []).append(record.source_row)
        patient_rows_mutable[record.patient_id].append(record.source_row)

    patient_day_rows = {
        key: tuple(rows) for key, rows in patient_day_rows_mutable.items()
    }
    patient_rows = {
        patient_id: tuple(patient_rows_mutable[patient_id])
        for patient_id in EXPECTED_PATIENT_IDS
    }
    if len(patient_day_rows) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("Patient-day grouping count changed.")
    if tuple(sorted(patient_rows)) != EXPECTED_PATIENT_IDS:
        raise AnalysisError("Patient grouping membership changed.")
    if sum(len(rows) for rows in patient_day_rows.values()) != len(records):
        raise AnalysisError("Patient-day groups do not cover every source row once.")
    return patient_day_rows, patient_rows


def raw_row_mean(spectra: Any, rows: tuple[int, ...], numpy: Any) -> Any:
    if not rows:
        raise AnalysisError("A required raw-spectrum row group is empty.")
    index = numpy.asarray(rows, dtype=numpy.intp)
    result = numpy.mean(
        spectra[index, :],
        axis=0,
        dtype=numpy.float64,
    )
    if (
        result.shape != (EXPECTED_RAMAN_VARIABLE_COUNT,)
        or result.dtype != numpy.dtype(numpy.float64)
        or not bool(numpy.isfinite(result).all())
    ):
        raise AnalysisError("A raw-spectrum arithmetic mean is invalid.")
    return result


def calculate_patient_day_means(
    spectra: Any,
    patient_day_rows: dict[tuple[int, int], tuple[int, ...]],
    numpy: Any,
) -> dict[tuple[int, int], Any]:
    means: dict[tuple[int, int], Any] = {}
    for key in sorted(patient_day_rows):
        means[key] = raw_row_mean(spectra, patient_day_rows[key], numpy)
        OPERATION_COUNTERS["patient_day_means_calculated"] += 1
    if len(means) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("Patient-day mean count changed.")
    return means


def calculate_other_templates(
    spectra: Any,
    patient_rows: dict[int, tuple[int, ...]],
    numpy: Any,
) -> dict[int, Any]:
    templates: dict[int, Any] = {}
    for patient_id in EXPECTED_PATIENT_IDS:
        templates[patient_id] = raw_row_mean(
            spectra,
            patient_rows[patient_id],
            numpy,
        )
        OPERATION_COUNTERS["other_templates_calculated"] += 1
    if tuple(templates) != EXPECTED_PATIENT_IDS:
        raise AnalysisError("Other-patient template membership changed.")
    return templates


def calculate_patient_day_results(
    spectra: Any,
    patient_day_rows: dict[tuple[int, int], tuple[int, ...]],
    patient_rows: dict[int, tuple[int, ...]],
    patient_day_means: dict[tuple[int, int], Any],
    other_templates: dict[int, Any],
    numpy: Any,
) -> tuple[PatientDayResult, ...]:
    results: list[PatientDayResult] = []
    for patient_id, analysis_day in sorted(patient_day_rows):
        key = (patient_id, analysis_day)
        held_rows = set(patient_day_rows[key])
        own_training_rows = tuple(
            source_row
            for source_row in patient_rows[patient_id]
            if source_row not in held_rows
        )
        if not own_training_rows or held_rows.intersection(own_training_rows):
            raise AnalysisError("Held-out day was not excluded from own template.")
        own_template = raw_row_mean(spectra, own_training_rows, numpy)
        OPERATION_COUNTERS["own_templates_calculated"] += 1

        test_day_mean = patient_day_means[key]
        candidate_scores: list[tuple[int, Any]] = []
        between_scores: list[Any] = []
        within_score: Any | None = None
        for candidate_patient_id in EXPECTED_PATIENT_IDS:
            if candidate_patient_id == patient_id:
                template = own_template
            else:
                template = other_templates[candidate_patient_id]
            score = direct_pearson(test_day_mean, template, numpy)
            candidate_scores.append((candidate_patient_id, score))
            if candidate_patient_id == patient_id:
                within_score = score
            else:
                between_scores.append(score)

        if within_score is None:
            raise AnalysisError("Within-patient correlation is missing.")
        if (
            len(candidate_scores) != EXPECTED_CANDIDATE_CORRELATIONS_PER_DAY
            or len(between_scores) != EXPECTED_OTHER_CORRELATIONS_PER_DAY
        ):
            raise AnalysisError("Candidate-template comparison count changed.")

        predicted_patient_id, _ = max(
            candidate_scores,
            key=lambda item: (item[1], -item[0]),
        )
        mean_between = arithmetic_mean_float64(
            between_scores,
            label="mean between-patient similarity",
            numpy=numpy,
        )
        difference = finite_float64(
            within_score - mean_between,
            label="within-minus-between similarity",
            numpy=numpy,
        )
        results.append(
            PatientDayResult(
                patient_id=patient_id,
                analysis_day=analysis_day,
                n_spectra=len(patient_day_rows[key]),
                within_patient_similarity=within_score,
                mean_between_patient_similarity=mean_between,
                within_minus_between_similarity=difference,
                predicted_patient_id=predicted_patient_id,
                identification_correct=predicted_patient_id == patient_id,
            )
        )
        OPERATION_COUNTERS["patient_day_identifications_calculated"] += 1

    if len(results) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("Patient-day identification count changed.")
    return tuple(results)


def calculate_patient_summaries(
    results: tuple[PatientDayResult, ...],
    numpy: Any,
) -> tuple[PatientSummary, ...]:
    summaries: list[PatientSummary] = []
    for patient_id in EXPECTED_PATIENT_IDS:
        patient_results = [
            result for result in results if result.patient_id == patient_id
        ]
        if len(patient_results) != EXPECTED_PATIENT_DAY_COUNTS[patient_id]:
            raise AnalysisError("Patient-specific held-out-day count changed.")
        summaries.append(
            PatientSummary(
                patient_id=patient_id,
                n_observed_days=len(patient_results),
                mean_within_patient_similarity=arithmetic_mean_float64(
                    [result.within_patient_similarity for result in patient_results],
                    label=f"patient {patient_id} mean within similarity",
                    numpy=numpy,
                ),
                mean_between_patient_similarity=arithmetic_mean_float64(
                    [
                        result.mean_between_patient_similarity
                        for result in patient_results
                    ],
                    label=f"patient {patient_id} mean between similarity",
                    numpy=numpy,
                ),
                mean_within_minus_between_similarity=arithmetic_mean_float64(
                    [
                        result.within_minus_between_similarity
                        for result in patient_results
                    ],
                    label=f"patient {patient_id} mean similarity difference",
                    numpy=numpy,
                ),
                top1_identification_accuracy=arithmetic_mean_float64(
                    [
                        numpy.float64(result.identification_correct)
                        for result in patient_results
                    ],
                    label=f"patient {patient_id} top-1 accuracy",
                    numpy=numpy,
                ),
            )
        )
    if tuple(summary.patient_id for summary in summaries) != EXPECTED_PATIENT_IDS:
        raise AnalysisError("Patient summary ordering changed.")
    return tuple(summaries)


def calculate_primary_summary(
    results: tuple[PatientDayResult, ...],
    summaries: tuple[PatientSummary, ...],
    numpy: Any,
) -> dict[str, object]:
    if len(summaries) != EXPECTED_PATIENT_COUNT:
        raise AnalysisError("Patient macro denominator changed.")
    summary: dict[str, object] = {
        "status": "PASS",
        "representation": "RAW",
        "number_of_patients": EXPECTED_PATIENT_COUNT,
        "number_of_patient_days": EXPECTED_PATIENT_DAY_COUNT,
        "patient_macro_mean_within_patient_similarity": arithmetic_mean_float64(
            [item.mean_within_patient_similarity for item in summaries],
            label="patient-macro mean within similarity",
            numpy=numpy,
        ),
        "patient_macro_mean_between_patient_similarity": arithmetic_mean_float64(
            [item.mean_between_patient_similarity for item in summaries],
            label="patient-macro mean between similarity",
            numpy=numpy,
        ),
        "patient_macro_mean_within_minus_between_similarity": (
            arithmetic_mean_float64(
                [item.mean_within_minus_between_similarity for item in summaries],
                label="patient-macro mean similarity difference",
                numpy=numpy,
            )
        ),
        "patient_macro_top1_identification_accuracy": arithmetic_mean_float64(
            [item.top1_identification_accuracy for item in summaries],
            label="patient-macro top-1 accuracy",
            numpy=numpy,
        ),
        "pooled_patient_day_top1_accuracy": arithmetic_mean_float64(
            [numpy.float64(item.identification_correct) for item in results],
            label="pooled patient-day top-1 accuracy",
            numpy=numpy,
        ),
        "random_chance_top1_accuracy": finite_float64(
            numpy.float64(1.0) / numpy.float64(EXPECTED_PATIENT_COUNT),
            label="random-chance top-1 accuracy",
            numpy=numpy,
        ),
        "descriptive_only": True,
        "inferential": False,
        "causal_mechanism_proven": False,
    }
    if tuple(summary) != SUMMARY_KEYS:
        raise AnalysisError("Subject-fingerprint summary key contract changed.")
    return summary


def orient_pca_component(
    loading: Any,
    scores: Any,
    *,
    label: str,
    numpy: Any,
) -> tuple[Any, Any]:
    if loading.shape != (EXPECTED_RAMAN_VARIABLE_COUNT,):
        raise AnalysisError(f"{label} loading shape changed.")
    absolute_loading = numpy.abs(loading)
    pivot_absolute = numpy.max(absolute_loading)
    if not bool(numpy.isfinite(pivot_absolute)) or pivot_absolute <= numpy.float64(0.0):
        raise AnalysisError(f"{label} orientation pivot is invalid.")
    tied_positions = numpy.flatnonzero(absolute_loading == pivot_absolute)
    if tied_positions.size == 0:
        raise AnalysisError(f"{label} orientation pivot is missing.")
    pivot_index = int(tied_positions[0])
    oriented_loading = numpy.asarray(loading, dtype=numpy.float64).copy()
    oriented_scores = numpy.asarray(scores, dtype=numpy.float64).copy()
    if oriented_loading[pivot_index] < numpy.float64(0.0):
        oriented_loading *= numpy.float64(-1.0)
        oriented_scores *= numpy.float64(-1.0)
    if (
        oriented_loading[pivot_index] <= numpy.float64(0.0)
        or not bool(numpy.isfinite(oriented_loading).all())
        or not bool(numpy.isfinite(oriented_scores).all())
    ):
        raise AnalysisError(f"{label} deterministic sign orientation failed.")
    return oriented_loading, oriented_scores


def calculate_pca(
    patient_day_rows: dict[tuple[int, int], tuple[int, ...]],
    patient_day_means: dict[tuple[int, int], Any],
    numpy: Any,
) -> tuple[tuple[PcaCoordinate, ...], dict[str, object]]:
    ordered_keys = tuple(sorted(patient_day_means))
    if len(ordered_keys) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("PCA patient-day row count changed.")
    matrix = numpy.stack(
        [patient_day_means[key] for key in ordered_keys],
        axis=0,
    ).astype(numpy.float64, copy=False)
    if matrix.shape != (
        EXPECTED_PATIENT_DAY_COUNT,
        EXPECTED_RAMAN_VARIABLE_COUNT,
    ):
        raise AnalysisError("PCA input matrix shape changed.")
    feature_mean = numpy.mean(matrix, axis=0, dtype=numpy.float64)
    centered = matrix - feature_mean
    if not bool(numpy.isfinite(centered).all()):
        raise AnalysisError("Mean-centered PCA input is non-finite.")

    u_matrix, singular_values, vt_matrix = numpy.linalg.svd(
        centered,
        full_matrices=False,
    )
    OPERATION_COUNTERS["pca_svd_calls"] += 1
    if (
        u_matrix.shape
        != (EXPECTED_PATIENT_DAY_COUNT, EXPECTED_RAMAN_VARIABLE_COUNT)
        or singular_values.shape != (EXPECTED_RAMAN_VARIABLE_COUNT,)
        or vt_matrix.shape
        != (EXPECTED_RAMAN_VARIABLE_COUNT, EXPECTED_RAMAN_VARIABLE_COUNT)
    ):
        raise AnalysisError("Thin SVD output shapes changed.")
    if (
        not bool(numpy.isfinite(u_matrix).all())
        or not bool(numpy.isfinite(singular_values).all())
        or not bool(numpy.isfinite(vt_matrix).all())
    ):
        raise AnalysisError("PCA SVD output is non-finite.")
    if bool(numpy.any(singular_values[:-1] < singular_values[1:])):
        raise AnalysisError("SVD singular values are not descending.")
    if (
        singular_values[0] == singular_values[1]
        or singular_values[1] == singular_values[2]
    ):
        raise AnalysisError("Exact singular-value tie affects PC1 or PC2.")

    pc1_raw = u_matrix[:, 0] * singular_values[0]
    pc2_raw = u_matrix[:, 1] * singular_values[1]
    _, pc1_scores = orient_pca_component(
        vt_matrix[0, :], pc1_raw, label="PC1", numpy=numpy
    )
    _, pc2_scores = orient_pca_component(
        vt_matrix[1, :], pc2_raw, label="PC2", numpy=numpy
    )
    squared_singular_values = singular_values * singular_values
    variance_denominator = numpy.sum(
        squared_singular_values,
        dtype=numpy.float64,
    )
    if (
        not bool(numpy.isfinite(squared_singular_values).all())
        or not bool(numpy.isfinite(variance_denominator))
        or variance_denominator <= numpy.float64(0.0)
    ):
        raise AnalysisError("PCA explained-variance denominator is invalid.")
    pc1_ratio = finite_float64(
        squared_singular_values[0] / variance_denominator,
        label="PC1 explained variance ratio",
        numpy=numpy,
    )
    pc2_ratio = finite_float64(
        squared_singular_values[1] / variance_denominator,
        label="PC2 explained variance ratio",
        numpy=numpy,
    )

    coordinates = tuple(
        PcaCoordinate(
            patient_id=patient_id,
            analysis_day=analysis_day,
            n_spectra=len(patient_day_rows[(patient_id, analysis_day)]),
            pc1=finite_float64(
                pc1_scores[index], label="PC1 score", numpy=numpy
            ),
            pc2=finite_float64(
                pc2_scores[index], label="PC2 score", numpy=numpy
            ),
        )
        for index, (patient_id, analysis_day) in enumerate(ordered_keys)
    )
    pca_summary: dict[str, object] = {
        "PC1_explained_variance_ratio": pc1_ratio,
        "PC2_explained_variance_ratio": pc2_ratio,
        "pca_descriptive_only": True,
    }
    if tuple(pca_summary) != PCA_SUMMARY_KEYS:
        raise AnalysisError("PCA summary key contract changed.")
    return coordinates, pca_summary


def calculate_products(
    records: tuple[ManifestRecord, ...],
    spectra: Any,
    numpy: Any,
) -> AnalysisProducts:
    patient_day_rows, patient_rows = build_group_inventory(records)
    day_means = calculate_patient_day_means(spectra, patient_day_rows, numpy)
    other_templates = calculate_other_templates(spectra, patient_rows, numpy)
    day_results = calculate_patient_day_results(
        spectra,
        patient_day_rows,
        patient_rows,
        day_means,
        other_templates,
        numpy,
    )
    patient_summaries = calculate_patient_summaries(day_results, numpy)
    summary = calculate_primary_summary(day_results, patient_summaries, numpy)
    pca_coordinates, pca_summary = calculate_pca(
        patient_day_rows,
        day_means,
        numpy,
    )
    OPERATION_COUNTERS["spectra_rows_used"] += len(records)
    return AnalysisProducts(
        patient_day_results=day_results,
        patient_summaries=patient_summaries,
        summary=summary,
        pca_coordinates=pca_coordinates,
        pca_summary=pca_summary,
    )


def validate_operation_counters() -> None:
    expected = {
        "spectra_arrays_loaded": 1,
        "spectra_rows_used": EXPECTED_SPECTRUM_COUNT,
        "patient_day_means_calculated": EXPECTED_PATIENT_DAY_COUNT,
        "own_templates_calculated": EXPECTED_PATIENT_DAY_COUNT,
        "other_templates_calculated": EXPECTED_PATIENT_COUNT,
        "pearson_correlations_calculated": EXPECTED_PEARSON_CORRELATION_COUNT,
        "patient_day_identifications_calculated": EXPECTED_PATIENT_DAY_COUNT,
        "pca_svd_calls": 1,
        "glucose_target_accesses": 0,
        "phase_result_accesses": 0,
        "models_fitted": 0,
        "inferential_statistics_calculated": 0,
    }
    if EXPECTED_CANDIDATE_CORRELATIONS_PER_DAY != EXPECTED_PATIENT_COUNT:
        raise AnalysisError("Derived candidate-correlation count changed.")
    if OPERATION_COUNTERS != expected:
        raise AnalysisError("Governed operation-counter contract failed.")


def float64_token(value: Any, *, label: str, numpy: Any) -> str:
    scalar = finite_float64(value, label=label, numpy=numpy)
    token = repr(float(scalar))
    round_trip = numpy.float64(token)
    if scalar.tobytes() != round_trip.tobytes():
        raise AnalysisError(f"Float64 token is not exact round-trip: {label}")
    return token


def canonical_text_bytes(lines: list[str]) -> bytes:
    if not lines or any("\n" in line or "\r" in line for line in lines):
        raise AnalysisError("Output lines are not canonical single lines.")
    raw = ("\n".join(lines) + "\n").encode("utf-8")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AnalysisError("Output serialization is not canonical UTF-8 LF.")
    return raw


def patient_day_csv_bytes(
    results: tuple[PatientDayResult, ...],
    numpy: Any,
) -> bytes:
    lines = [",".join(PATIENT_DAY_SCHEMA)]
    for item in results:
        lines.append(
            ",".join(
                (
                    str(item.patient_id),
                    str(item.analysis_day),
                    str(item.n_spectra),
                    float64_token(
                        item.within_patient_similarity,
                        label="within-patient similarity",
                        numpy=numpy,
                    ),
                    float64_token(
                        item.mean_between_patient_similarity,
                        label="mean between-patient similarity",
                        numpy=numpy,
                    ),
                    float64_token(
                        item.within_minus_between_similarity,
                        label="within-minus-between similarity",
                        numpy=numpy,
                    ),
                    str(item.predicted_patient_id),
                    "true" if item.identification_correct else "false",
                )
            )
        )
    return canonical_text_bytes(lines)


def patient_summary_csv_bytes(
    summaries: tuple[PatientSummary, ...],
    numpy: Any,
) -> bytes:
    lines = [",".join(PATIENT_SUMMARY_SCHEMA)]
    for item in summaries:
        lines.append(
            ",".join(
                (
                    str(item.patient_id),
                    str(item.n_observed_days),
                    float64_token(
                        item.mean_within_patient_similarity,
                        label="patient mean within similarity",
                        numpy=numpy,
                    ),
                    float64_token(
                        item.mean_between_patient_similarity,
                        label="patient mean between similarity",
                        numpy=numpy,
                    ),
                    float64_token(
                        item.mean_within_minus_between_similarity,
                        label="patient mean similarity difference",
                        numpy=numpy,
                    ),
                    float64_token(
                        item.top1_identification_accuracy,
                        label="patient top-1 accuracy",
                        numpy=numpy,
                    ),
                )
            )
        )
    return canonical_text_bytes(lines)


def pca_coordinates_csv_bytes(
    coordinates: tuple[PcaCoordinate, ...],
    numpy: Any,
) -> bytes:
    lines = [",".join(PCA_COORDINATES_SCHEMA)]
    for item in coordinates:
        lines.append(
            ",".join(
                (
                    str(item.patient_id),
                    str(item.analysis_day),
                    str(item.n_spectra),
                    float64_token(item.pc1, label="PC1 score", numpy=numpy),
                    float64_token(item.pc2, label="PC2 score", numpy=numpy),
                )
            )
        )
    return canonical_text_bytes(lines)


def json_ready_mapping(
    mapping: dict[str, object],
    *,
    float_keys: set[str],
    expected_keys: tuple[str, ...],
    numpy: Any,
) -> dict[str, object]:
    if tuple(mapping) != expected_keys or set(float_keys) - set(mapping):
        raise AnalysisError("JSON key contract changed.")
    ready: dict[str, object] = {}
    for key, value in mapping.items():
        if key in float_keys:
            token = float64_token(value, label=key, numpy=numpy)
            ready[key] = float(token)
        else:
            ready[key] = value
    return ready


def canonical_json_bytes(mapping: dict[str, object]) -> bytes:
    text = json.dumps(
        mapping,
        ensure_ascii=True,
        allow_nan=False,
        indent=2,
        separators=(",", ": "),
    ) + "\n"
    raw = text.encode("utf-8")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AnalysisError("JSON serialization is not canonical UTF-8 LF.")
    return raw


def serialize_products(
    products: AnalysisProducts,
    *,
    script_hash: str,
    authenticated_hashes: dict[str, str],
    numpy: Any,
) -> dict[str, bytes]:
    if len(products.patient_day_results) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("Patient-day output row count changed.")
    if len(products.patient_summaries) != EXPECTED_PATIENT_COUNT:
        raise AnalysisError("Patient-summary output row count changed.")
    if len(products.pca_coordinates) != EXPECTED_PATIENT_DAY_COUNT:
        raise AnalysisError("PCA-coordinate output row count changed.")

    summary_ready = json_ready_mapping(
        products.summary,
        float_keys={
            "patient_macro_mean_within_patient_similarity",
            "patient_macro_mean_between_patient_similarity",
            "patient_macro_mean_within_minus_between_similarity",
            "patient_macro_top1_identification_accuracy",
            "pooled_patient_day_top1_accuracy",
            "random_chance_top1_accuracy",
        },
        expected_keys=SUMMARY_KEYS,
        numpy=numpy,
    )
    pca_summary_ready = json_ready_mapping(
        products.pca_summary,
        float_keys={
            "PC1_explained_variance_ratio",
            "PC2_explained_variance_ratio",
        },
        expected_keys=PCA_SUMMARY_KEYS,
        numpy=numpy,
    )
    result_contents = {
        PATIENT_DAY_OUTPUT_RELATIVE: patient_day_csv_bytes(
            products.patient_day_results, numpy
        ),
        PATIENT_SUMMARY_OUTPUT_RELATIVE: patient_summary_csv_bytes(
            products.patient_summaries, numpy
        ),
        SUMMARY_OUTPUT_RELATIVE: canonical_json_bytes(summary_ready),
        PCA_COORDINATES_OUTPUT_RELATIVE: pca_coordinates_csv_bytes(
            products.pca_coordinates, numpy
        ),
        PCA_SUMMARY_OUTPUT_RELATIVE: canonical_json_bytes(pca_summary_ready),
    }
    if tuple(result_contents) != NUMERICAL_OUTPUT_RELATIVES:
        raise AnalysisError("Numerical output membership or order changed.")

    sidecar_hashes = {
        relative: sha256_bytes(result_contents[relative])
        for relative in NUMERICAL_OUTPUT_RELATIVES
    }
    sidecar_hashes[SCRIPT_RELATIVE] = script_hash
    sidecar_hashes[PROTOCOL_RELATIVE] = authenticated_hashes[PROTOCOL_RELATIVE]
    sidecar_hashes[PROTOCOL_SIDECAR_RELATIVE] = authenticated_hashes[
        PROTOCOL_SIDECAR_RELATIVE
    ]
    sidecar_content = canonical_hash_sidecar_bytes(
        sidecar_hashes,
        HASH_SIDECAR_MEMBER_RELATIVES,
    )
    contents = dict(result_contents)
    contents[HASH_SIDECAR_OUTPUT_RELATIVE] = sidecar_content
    if tuple(contents) != AUTHORIZED_OUTPUT_RELATIVES:
        raise AnalysisError("Publication membership or sidecar-last order changed.")
    validate_serialized_outputs(contents)
    return contents


def validate_serialized_outputs(contents: dict[str, bytes]) -> None:
    if tuple(contents) != AUTHORIZED_OUTPUT_RELATIVES:
        raise AnalysisError("Serialized output membership changed.")
    for relative, content in contents.items():
        if not content or b"\r" in content or not content.endswith(b"\n"):
            raise AnalysisError(f"Non-canonical serialized output: {relative}")
        content.decode("utf-8")

    patient_day_lines = contents[PATIENT_DAY_OUTPUT_RELATIVE][:-1].split(b"\n")
    if (
        patient_day_lines[0].decode("ascii") != ",".join(PATIENT_DAY_SCHEMA)
        or len(patient_day_lines) != EXPECTED_PATIENT_DAY_COUNT + 1
    ):
        raise AnalysisError("Serialized patient-day CSV contract failed.")
    patient_summary_lines = contents[PATIENT_SUMMARY_OUTPUT_RELATIVE][:-1].split(
        b"\n"
    )
    if (
        patient_summary_lines[0].decode("ascii") != ",".join(PATIENT_SUMMARY_SCHEMA)
        or len(patient_summary_lines) != EXPECTED_PATIENT_COUNT + 1
    ):
        raise AnalysisError("Serialized patient-summary CSV contract failed.")
    pca_lines = contents[PCA_COORDINATES_OUTPUT_RELATIVE][:-1].split(b"\n")
    if (
        pca_lines[0].decode("ascii") != ",".join(PCA_COORDINATES_SCHEMA)
        or len(pca_lines) != EXPECTED_PATIENT_DAY_COUNT + 1
    ):
        raise AnalysisError("Serialized PCA-coordinate CSV contract failed.")

    summary = json.loads(contents[SUMMARY_OUTPUT_RELATIVE].decode("utf-8"))
    if (
        tuple(summary) != SUMMARY_KEYS
        or summary["status"] != "PASS"
        or summary["representation"] != "RAW"
        or summary["number_of_patients"] != EXPECTED_PATIENT_COUNT
        or summary["number_of_patient_days"] != EXPECTED_PATIENT_DAY_COUNT
        or summary["descriptive_only"] is not True
        or summary["inferential"] is not False
        or summary["causal_mechanism_proven"] is not False
    ):
        raise AnalysisError("Serialized summary JSON contract failed.")
    pca_summary = json.loads(
        contents[PCA_SUMMARY_OUTPUT_RELATIVE].decode("utf-8")
    )
    if (
        tuple(pca_summary) != PCA_SUMMARY_KEYS
        or pca_summary["pca_descriptive_only"] is not True
    ):
        raise AnalysisError("Serialized PCA-summary JSON contract failed.")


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
            raise AnalysisError(f"Published artifact validation failed: {final.name}")


def remove_owned_file(path: Path, artifact: OwnedArtifact) -> None:
    if not path_lexists(path):
        return
    if not owned_artifact_matches(path, artifact):
        raise AnalysisError(f"Refusing to remove unproven artifact: {path}")
    os.unlink(path)


def create_owned_output_directory(path: Path, expected_parent: Path) -> tuple[int, int]:
    if path_lexists(path):
        raise AnalysisError("Governed output directory appeared before publication.")
    os.mkdir(path, 0o700)
    require_safe_directory(path, expected_parent)
    return file_identity(path)


def remove_owned_output_directory(path: Path, identity: tuple[int, int]) -> None:
    if not path_lexists(path):
        return
    if (
        not path.is_dir()
        or is_link_or_reparse(path)
        or file_identity(path) != identity
    ):
        raise AnalysisError("Refusing to remove an unproven output directory.")
    os.rmdir(path)


def verify_prepublication_integrity(
    root: Path,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    current_hashes = authenticate_authorities(root)
    if current_hashes != initially_authenticated_hashes:
        raise AnalysisError("A frozen authority changed during analysis.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if sha256_file(script_path) != initially_authenticated_script_hash:
        raise AnalysisError("Script 43 changed during analysis.")


def publish_outputs(
    root: Path,
    contents: dict[str, bytes],
    *,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    if tuple(contents) != AUTHORIZED_OUTPUT_RELATIVES:
        raise AnalysisError("Publication output order changed.")
    diagnostics_directory = root / "06_diagnostics"
    require_safe_directory(diagnostics_directory, root)
    output_directory = root.joinpath(
        *validate_relative_path(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    require_output_location_absent(root)

    token = uuid.uuid4().hex
    staged: dict[str, tuple[Path, OwnedArtifact]] = {}
    published: dict[str, tuple[Path, OwnedArtifact]] = {}
    output_directory_identity: tuple[int, int] | None = None
    success = False
    cleanup_errors: list[Exception] = []
    try:
        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            filename = PurePosixPath(relative).name
            staged_path = diagnostics_directory / f".stage-{token}-{filename}"
            artifact = write_staged_file(staged_path, contents[relative])
            staged[relative] = (staged_path, artifact)

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            if not owned_artifact_matches(staged_path, artifact):
                raise AnalysisError(f"Staged output changed: {relative}")

        verify_prepublication_integrity(
            root,
            initially_authenticated_hashes,
            initially_authenticated_script_hash,
        )
        require_zero_unauthorized_operations()
        validate_operation_counters()
        require_output_location_absent(root)

        output_directory_identity = create_owned_output_directory(
            output_directory,
            diagnostics_directory,
        )
        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            final_path = root.joinpath(*validate_relative_path(relative).parts)
            publish_link(staged_path, final_path, artifact)
            published[relative] = (final_path, artifact)

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            remove_owned_file(staged_path, artifact)

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            final_path, artifact = published[relative]
            if not owned_artifact_matches(final_path, artifact):
                raise AnalysisError(f"Final governed output changed: {relative}")
        success = True
    finally:
        if not success:
            for relative in reversed(AUTHORIZED_OUTPUT_RELATIVES):
                item = published.get(relative)
                if item is not None:
                    try:
                        remove_owned_file(item[0], item[1])
                    except Exception as exc:
                        cleanup_errors.append(exc)
            for relative in reversed(AUTHORIZED_OUTPUT_RELATIVES):
                item = staged.get(relative)
                if item is not None and path_lexists(item[0]):
                    try:
                        remove_owned_file(item[0], item[1])
                    except Exception as exc:
                        cleanup_errors.append(exc)
            if output_directory_identity is not None and path_lexists(
                output_directory
            ):
                try:
                    remove_owned_output_directory(
                        output_directory,
                        output_directory_identity,
                    )
                except Exception as exc:
                    cleanup_errors.append(exc)
            if cleanup_errors:
                active_error = sys.exc_info()[1]
                if active_error is None:
                    raise AnalysisError("Transactional cleanup failed.")
                raise AnalysisError("Transactional cleanup failed.") from active_error


def run_analysis() -> tuple[str, dict[str, str]]:
    root = PROJECT_ROOT
    require_safe_directory(root)
    if not same_path(root.resolve(strict=True), PROJECT_ROOT):
        raise AnalysisError("Project root resolved unexpectedly.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if not same_path(Path(__file__).resolve(strict=True), script_path):
        raise AnalysisError("Script 43 execution path is not authoritative.")
    if any(OPERATION_COUNTERS.values()):
        raise AnalysisError("Operation counters were not zero at analysis start.")

    require_output_location_absent(root)
    authenticated_hashes = authenticate_authorities(root)
    script_hash = validate_script_source(script_path)
    require_zero_unauthorized_operations()
    records = parse_manifest_identity_day_prefix(root)

    numpy = importlib.import_module("numpy")
    spectra = load_raw_spectra(root, numpy)
    products = calculate_products(records, spectra, numpy)
    require_zero_unauthorized_operations()
    validate_operation_counters()
    contents = serialize_products(
        products,
        script_hash=script_hash,
        authenticated_hashes=authenticated_hashes,
        numpy=numpy,
    )
    publish_outputs(
        root,
        contents,
        initially_authenticated_hashes=authenticated_hashes,
        initially_authenticated_script_hash=script_hash,
    )
    output_hashes = {
        relative: sha256_bytes(contents[relative])
        for relative in AUTHORIZED_OUTPUT_RELATIVES
    }
    return script_hash, output_hashes


def print_inert_summary() -> None:
    print("SUBJECT-FINGERPRINT ANALYSIS")
    print("")
    print("Status: INERT")
    print("Explicit --analyze supplied: False")
    print("Spectral arrays loaded: 0")
    print("Fingerprint statistics calculated: 0")
    print("Glucose target access: 0")
    print("Phase A/B/C/D result access: 0")
    print("Outputs created: 0")
    print("STOP.")


def print_success_summary(
    script_hash: str,
    output_hashes: dict[str, str],
) -> None:
    print("SUBJECT-FINGERPRINT ANALYSIS")
    print("")
    print("Status: PASS")
    print(f"Analysis label: {ANALYSIS_LABEL}")
    for name, value in OPERATION_COUNTERS.items():
        print(f"{name}: {value}")
    print(f"Script 43 SHA-256: {script_hash}")
    for relative in AUTHORIZED_OUTPUT_RELATIVES:
        print(f"{relative} SHA-256: {output_hashes[relative]}")
    print("STOP.")


def main() -> int:
    arguments = parse_args()
    if not arguments.analyze:
        print_inert_summary()
        return 0
    try:
        script_hash, output_hashes = run_analysis()
    except Exception as exc:
        print("SUBJECT-FINGERPRINT ANALYSIS")
        print("")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        for name, value in OPERATION_COUNTERS.items():
            print(f"{name}: {value}")
        print("STOP.")
        return 1
    print_success_summary(script_hash, output_hashes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
