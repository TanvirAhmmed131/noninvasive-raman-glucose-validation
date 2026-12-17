"""Freeze the governed repeated leakage-severity analysis protocol.

This source is inert unless --freeze is explicitly supplied.  The authorized
freeze path authenticates the frozen authorities, audits only structural
identity/day fields, verifies only the selected candidate identifier in each
Phase B selection record, and publishes exactly the protocol plus its
two-member hash sidecar.

The freezer never loads spectral values, parses a glucose target, constructs a
severity partition, fits preprocessing or a model, generates a prediction, or
calculates a metric.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import os
import stat
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


PROJECT_ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
SCRIPT_RELATIVE = "08_code/44_freeze_leakage_severity_protocol.py"
PROTOCOL_RELATIVE = "02_audit/leakage_severity_analysis_protocol.md"
SIDECAR_RELATIVE = (
    "02_audit/leakage_severity_analysis_protocol_hashes.sha256"
)
AUTHORIZED_OUTPUT_RELATIVES = (PROTOCOL_RELATIVE, SIDECAR_RELATIVE)

MANIFEST_RELATIVE = "02_audit/participant_disjoint_outer_fold_manifest.csv"
SPECTRA_RELATIVE = "01_raw_extracted/spectra.npy"
METADATA_RELATIVE = "01_raw_extracted/metadata.csv"
PREPROCESSING_PROTOCOL_RELATIVE = "02_audit/preprocessing_protocol.md"
PREPROCESSING_CONFIG_RELATIVE = "02_audit/preprocessing_config.json"
PREPROCESSING_REGISTRY_RELATIVE = (
    "02_audit/preprocessing_candidate_registry.csv"
)
MODEL_REGISTRY_RELATIVE = "02_audit/model_candidate_registry.csv"
JOINT_REGISTRY_RELATIVE = (
    "02_audit/joint_preprocessing_model_registry.csv"
)
PHASE_A_PROTOCOL_RELATIVE = (
    "02_audit/participant_disjoint_validation_protocol.md"
)

SELECTION_RELATIVES = tuple(
    "05_modeling/phase_b_random_spectrum_leakage/runtime/"
    f"outer_fold_{fold:02d}/outer_selection.json"
    for fold in range(1, 6)
)

EXPECTED_INPUT_HASHES = {
    MANIFEST_RELATIVE: (
        "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f"
    ),
    SPECTRA_RELATIVE: (
        "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
    ),
    METADATA_RELATIVE: (
        "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
    ),
    PREPROCESSING_PROTOCOL_RELATIVE: (
        "9f4cd1c64445f682a9ec6b626c72e4baa2d7d01ef121dec9e212c7fcb56f9949"
    ),
    PREPROCESSING_CONFIG_RELATIVE: (
        "51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422"
    ),
    PREPROCESSING_REGISTRY_RELATIVE: (
        "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba"
    ),
    MODEL_REGISTRY_RELATIVE: (
        "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15"
    ),
    JOINT_REGISTRY_RELATIVE: (
        "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd"
    ),
    PHASE_A_PROTOCOL_RELATIVE: (
        "89e87f178bfedcd7f7c5022b54ef8383e7854a72d3dee6a516fb189ec5458c07"
    ),
    SELECTION_RELATIVES[0]: (
        "6445a4080a39902aef75dabb0231c73d7f51f95659217e796a76e191db518f5c"
    ),
    SELECTION_RELATIVES[1]: (
        "aa54c1e94c100b524941751a89396a5eb9ccb73d957806999e5934fd9e3693a2"
    ),
    SELECTION_RELATIVES[2]: (
        "ef7011a4b838701a412fcdbfd4991d3995e4f2e16c5b623cab1e67f6d9bbd3f2"
    ),
    SELECTION_RELATIVES[3]: (
        "66ac6604629f395687592a20e8d1e9fe38a74b2f0454a302373fcf51f93ae0db"
    ),
    SELECTION_RELATIVES[4]: (
        "c0ab8dd8677eb9d7491742584aea8f4944026fbe06d4980d6de5b510ef6e0673"
    ),
}

EXPECTED_SPECTRUM_COUNT = 4341
EXPECTED_PATIENT_COUNT = 35
EXPECTED_RAMAN_VARIABLE_COUNT = 940
EXPECTED_PATIENT_IDS = tuple(range(1, EXPECTED_PATIENT_COUNT + 1))
REPEAT_SEEDS = tuple(range(20260804, 20260814))
SEVERITY_LEVELS = tuple(range(8))

FIXED_CANDIDATE_ID = "PP02_SG15P1_SNV_MC__RIDGE_A0001"
FIXED_PIPELINE_ID = "PP02_SG15P1_SNV_MC"
FIXED_MODEL_ID = "RIDGE_A0001"

REQUIRED_MANIFEST_PREFIX = (
    b"spectrum_id",
    b"source_row",
    b"patient_id",
    b"analysis_day",
)

EXPECTED_PREPROCESSING_ROW = {
    "pipeline_id": FIXED_PIPELINE_ID,
    "operation_order": (
        "raw spectrum (all 940 Raman variables) -> Savitzky-Golay "
        "smoothing -> spectrum-wise SNV -> training-fitted feature "
        "mean-centering"
    ),
    "sg_window_length": "15",
    "sg_polyorder": "1",
    "sg_deriv": "0",
    "sg_delta": "1.0",
    "sg_mode": "interp",
    "snv_enabled": "True",
    "snv_ddof": "1",
    "emsc_enabled": "False",
    "feature_mean_centering": "True",
    "requires_training_fit": "True",
    "primary_status": "FROZEN_CANDIDATE",
}

EXPECTED_MODEL_ROW = {
    "model_config_id": FIXED_MODEL_ID,
    "model_family": "RIDGE",
    "estimator_module": "sklearn.linear_model",
    "estimator_class": "Ridge",
    "parameter_json": (
        '{"alpha":0.01,"copy_X":true,"fit_intercept":true,'
        '"max_iter":10000,"positive":false,"solver":"lsqr",'
        '"tol":1e-06}'
    ),
    "uses_model_specific_scaler": "True",
    "scaler_module": "sklearn.preprocessing",
    "scaler_class": "StandardScaler",
    "scaler_parameter_json": (
        '{"copy":true,"with_mean":false,"with_std":true}'
    ),
    "target_scaling": "NONE",
    "selectable": "True",
    "deterministic": "True",
    "primary_status": "FROZEN_CANDIDATE",
}

EXPECTED_JOINT_ROW = {
    "joint_candidate_id": FIXED_CANDIDATE_ID,
    "pipeline_id": FIXED_PIPELINE_ID,
    "model_config_id": FIXED_MODEL_ID,
    "model_family": "RIDGE",
    "uses_model_specific_scaler": "True",
    "selectable": "True",
    "compatibility_reason": (
        "Compatible frozen Raman preprocessing and model configuration."
    ),
}

OPERATION_COUNTERS = {
    "authority_files_authenticated": 0,
    "manifest_identity_day_rows_parsed": 0,
    "structural_inventory_completed": 0,
    "registry_rows_validated": 0,
    "selection_candidate_ids_validated": 0,
    "metadata_target_values_accessed": 0,
    "spectra_array_values_loaded": 0,
    "severity_partitions_generated": 0,
    "preprocessing_fits": 0,
    "models_fitted": 0,
    "predictions_generated": 0,
    "prediction_values_accessed": 0,
    "metrics_calculated": 0,
}


class FreezeError(RuntimeError):
    """A fail-closed leakage-severity protocol-freeze error."""


@dataclass(frozen=True)
class StructuralInventory:
    patient_ids: tuple[int, ...]
    patient_spectrum_counts: tuple[tuple[int, int], ...]
    patient_distinct_day_counts: tuple[tuple[int, int], ...]
    total_spectrum_count: int
    analysis_day_zero_observed: bool


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Freeze the Repeated Controlled Patient-Overlap "
            "Leakage-Severity Analysis protocol."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "--freeze",
        action="store_true",
        help="Explicitly authorize protocol freezing.",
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
        raise FreezeError(f"Non-canonical governed path: {relative}")
    candidate = PurePosixPath(relative)
    if (
        candidate.is_absolute()
        or not candidate.parts
        or any(part in {"", ".", ".."} for part in candidate.parts)
    ):
        raise FreezeError(f"Unsafe governed path: {relative}")
    return candidate


def require_safe_directory(path: Path, expected_parent: Path | None = None) -> None:
    if not path.is_dir() or is_link_or_reparse(path):
        raise FreezeError(f"Unsafe or missing directory: {path}")
    if expected_parent is not None and path.parent != expected_parent:
        raise FreezeError(f"Unexpected directory parent: {path}")


def require_regular_file(root: Path, relative: str) -> Path:
    normalized = validate_relative_path(relative)
    path = root.joinpath(*normalized.parts)
    cursor = root
    for part in normalized.parts[:-1]:
        cursor = cursor / part
        if not cursor.is_dir() or is_link_or_reparse(cursor):
            raise FreezeError(f"Unsafe governed parent: {cursor}")
    if not path.is_file() or is_link_or_reparse(path):
        raise FreezeError(f"Missing or unsafe governed file: {relative}")
    details = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise FreezeError(f"Governed file is not singly linked: {relative}")
    if not same_path(path.resolve(strict=True), path):
        raise FreezeError(f"Governed file resolved unexpectedly: {relative}")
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


def validate_authority_membership() -> None:
    expected = {
        MANIFEST_RELATIVE,
        SPECTRA_RELATIVE,
        METADATA_RELATIVE,
        PREPROCESSING_PROTOCOL_RELATIVE,
        PREPROCESSING_CONFIG_RELATIVE,
        PREPROCESSING_REGISTRY_RELATIVE,
        MODEL_REGISTRY_RELATIVE,
        JOINT_REGISTRY_RELATIVE,
        PHASE_A_PROTOCOL_RELATIVE,
        *SELECTION_RELATIVES,
    }
    if set(EXPECTED_INPUT_HASHES) != expected or len(expected) != 14:
        raise FreezeError("Pinned authority membership changed.")
    prohibited_fragments = (
        "outer_predictions",
        "candidate_ranking",
        "inner_candidate_summary",
        "final_evaluation/results",
        "phase_c_patient_specific_temporal",
        "06_diagnostics/phase_d",
    )
    for relative in EXPECTED_INPUT_HASHES:
        lowered = relative.lower()
        if any(fragment in lowered for fragment in prohibited_fragments):
            raise FreezeError("An unauthorized result authority was added.")


def verify_input_hashes(root: Path) -> dict[str, str]:
    validate_authority_membership()
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_INPUT_HASHES.items():
        path = require_regular_file(root, relative)
        actual = sha256_file(path)
        observed[relative] = actual
        if actual != expected:
            raise FreezeError(f"Pinned raw-byte hash mismatch: {relative}")
    return observed


def require_outputs_absent(root: Path) -> None:
    if AUTHORIZED_OUTPUT_RELATIVES != (PROTOCOL_RELATIVE, SIDECAR_RELATIVE):
        raise FreezeError("Authorized output membership or order changed.")
    for relative in AUTHORIZED_OUTPUT_RELATIVES:
        path = root.joinpath(*validate_relative_path(relative).parts)
        if path_lexists(path):
            raise FreezeError(f"Refusing to overwrite governed output: {relative}")


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise FreezeError("Script 44 source is not valid Python.") from exc

    prohibited_import_roots = {"numpy", "pandas", "scipy", "sklearn"}
    prohibited_call_attributes = {
        "fit",
        "fit_transform",
        "predict",
        "score",
        "transform",
        "mean",
        "std",
        "sqrt",
        "quantile",
        "percentile",
        "corrcoef",
    }
    prohibited_call_names = {"KFold", "StratifiedKFold", "GroupKFold"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name.split(".")[0] in prohibited_import_roots
                for alias in node.names
            ):
                raise FreezeError("A scientific import is prohibited.")
        if isinstance(node, ast.ImportFrom):
            module = (node.module or "").split(".")[0]
            if module in prohibited_import_roots:
                raise FreezeError("A scientific import is prohibited.")
        if isinstance(node, ast.Call):
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in prohibited_call_attributes
            ):
                raise FreezeError("A scientific calculation call is prohibited.")
            if (
                isinstance(node.func, ast.Name)
                and node.func.id in prohibited_call_names
            ):
                raise FreezeError("Partition generation is prohibited.")

    source_text = raw.decode("utf-8")
    forbidden_target_field = "glucose_" + "mmol_" + "L"
    if forbidden_target_field in source_text:
        raise FreezeError("A target-field parser exists in Script 44.")
    required_source_fragments = (
        "if not arguments.freeze:",
        "getattr(os, \"O_BINARY\", 0)",
        "Refusing to overwrite governed output",
        "AUTHORIZED_OUTPUT_RELATIVES = (PROTOCOL_RELATIVE, SIDECAR_RELATIVE)",
    )
    if any(fragment not in source_text for fragment in required_source_fragments):
        raise FreezeError("A required source-governance control is missing.")
    return sha256_bytes(raw)


def parse_canonical_nonnegative_integer(
    token: bytes,
    *,
    label: str,
    positive: bool,
) -> int:
    if not token or any(value < 48 or value > 57 for value in token):
        raise FreezeError(f"{label} is not a canonical integer.")
    try:
        text = token.decode("ascii")
        value = int(text)
    except (UnicodeDecodeError, ValueError) as exc:
        raise FreezeError(f"{label} is not a valid integer.") from exc
    if str(value) != text or (positive and value <= 0):
        raise FreezeError(f"{label} is outside its valid integer domain.")
    return value


def parse_spectrum_id(token: bytes, row_number: int) -> str:
    if (
        not token
        or token != token.strip()
        or any(value < 33 or value > 126 for value in token)
    ):
        raise FreezeError(f"Invalid spectrum_id at manifest row {row_number}.")
    try:
        return token.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FreezeError(
            f"Non-ASCII spectrum_id at manifest row {row_number}."
        ) from exc


def audit_identity_day_manifest(root: Path) -> StructuralInventory:
    path = require_regular_file(root, MANIFEST_RELATIVE)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_INPUT_HASHES[MANIFEST_RELATIVE]:
        raise FreezeError("Manifest changed before structural parsing.")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise FreezeError("Manifest must use canonical LF termination.")
    lines = raw[:-1].split(b"\n")
    if len(lines) != EXPECTED_SPECTRUM_COUNT + 1:
        raise FreezeError("Manifest row count changed.")

    header_parts = lines[0].split(b",", 4)
    if len(header_parts) != 5 or tuple(header_parts[:4]) != REQUIRED_MANIFEST_PREFIX:
        raise FreezeError("Manifest identity/day prefix schema changed.")

    spectrum_ids: set[str] = set()
    source_rows: set[int] = set()
    patient_spectrum_counts = {
        patient_id: 0 for patient_id in EXPECTED_PATIENT_IDS
    }
    patient_days = {patient_id: set() for patient_id in EXPECTED_PATIENT_IDS}
    analysis_day_zero_observed = False

    for row_number, line in enumerate(lines[1:], start=1):
        parts = line.split(b",", 4)
        if len(parts) != 5:
            raise FreezeError(f"Malformed manifest row {row_number}.")
        spectrum_id = parse_spectrum_id(parts[0], row_number)
        source_row = parse_canonical_nonnegative_integer(
            parts[1],
            label=f"source_row at manifest row {row_number}",
            positive=False,
        )
        patient_id = parse_canonical_nonnegative_integer(
            parts[2],
            label=f"patient_id at manifest row {row_number}",
            positive=True,
        )
        analysis_day = parse_canonical_nonnegative_integer(
            parts[3],
            label=f"analysis_day at manifest row {row_number}",
            positive=False,
        )
        if spectrum_id in spectrum_ids or source_row in source_rows:
            raise FreezeError("Manifest spectrum identities are not unique.")
        if patient_id not in patient_spectrum_counts:
            raise FreezeError("Patient cohort differs from IDs 1 through 35.")
        spectrum_ids.add(spectrum_id)
        source_rows.add(source_row)
        patient_spectrum_counts[patient_id] += 1
        patient_days[patient_id].add(analysis_day)
        analysis_day_zero_observed |= analysis_day == 0

    if len(spectrum_ids) != EXPECTED_SPECTRUM_COUNT:
        raise FreezeError("Unique spectrum_id count changed.")
    if source_rows != set(range(EXPECTED_SPECTRUM_COUNT)):
        raise FreezeError("source_row does not exactly cover 0 through 4340.")
    if set(patient_spectrum_counts) != set(EXPECTED_PATIENT_IDS):
        raise FreezeError("Patient cohort coverage changed.")
    if any(count <= 0 for count in patient_spectrum_counts.values()):
        raise FreezeError("An expected patient has no spectra.")
    if any(len(days) < 2 for days in patient_days.values()):
        raise FreezeError("Each patient must have probe and reserve day capacity.")
    if not analysis_day_zero_observed:
        raise FreezeError("The governed analysis_day zero label disappeared.")

    OPERATION_COUNTERS["manifest_identity_day_rows_parsed"] = (
        EXPECTED_SPECTRUM_COUNT
    )
    OPERATION_COUNTERS["structural_inventory_completed"] = 1
    return StructuralInventory(
        patient_ids=EXPECTED_PATIENT_IDS,
        patient_spectrum_counts=tuple(
            (patient_id, patient_spectrum_counts[patient_id])
            for patient_id in EXPECTED_PATIENT_IDS
        ),
        patient_distinct_day_counts=tuple(
            (patient_id, len(patient_days[patient_id]))
            for patient_id in EXPECTED_PATIENT_IDS
        ),
        total_spectrum_count=EXPECTED_SPECTRUM_COUNT,
        analysis_day_zero_observed=True,
    )


def read_registry_rows(root: Path, relative: str) -> list[dict[str, str]]:
    path = require_regular_file(root, relative)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_INPUT_HASHES[relative]:
        raise FreezeError(f"Registry changed before parsing: {relative}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FreezeError(f"Registry is not UTF-8: {relative}") from exc
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise FreezeError(f"Registry header is invalid: {relative}")
    rows = list(reader)
    if not rows or any(None in row for row in rows):
        raise FreezeError(f"Registry rows are malformed: {relative}")
    return rows


def require_registry_row(
    rows: list[dict[str, str]],
    *,
    identity_field: str,
    identity_value: str,
    expected_fields: dict[str, str],
) -> None:
    matches = [row for row in rows if row.get(identity_field) == identity_value]
    if len(matches) != 1:
        raise FreezeError(f"Expected exactly one registry row for {identity_value}.")
    row = matches[0]
    for field, expected in expected_fields.items():
        if row.get(field) != expected:
            raise FreezeError(
                f"Frozen registry contract mismatch for {identity_value}: {field}"
            )


def validate_fixed_candidate_registries(root: Path) -> None:
    preprocessing_rows = read_registry_rows(root, PREPROCESSING_REGISTRY_RELATIVE)
    require_registry_row(
        preprocessing_rows,
        identity_field="pipeline_id",
        identity_value=FIXED_PIPELINE_ID,
        expected_fields=EXPECTED_PREPROCESSING_ROW,
    )
    OPERATION_COUNTERS["registry_rows_validated"] += 1

    model_rows = read_registry_rows(root, MODEL_REGISTRY_RELATIVE)
    require_registry_row(
        model_rows,
        identity_field="model_config_id",
        identity_value=FIXED_MODEL_ID,
        expected_fields=EXPECTED_MODEL_ROW,
    )
    OPERATION_COUNTERS["registry_rows_validated"] += 1

    joint_rows = read_registry_rows(root, JOINT_REGISTRY_RELATIVE)
    require_registry_row(
        joint_rows,
        identity_field="joint_candidate_id",
        identity_value=FIXED_CANDIDATE_ID,
        expected_fields=EXPECTED_JOINT_ROW,
    )
    OPERATION_COUNTERS["registry_rows_validated"] += 1


def validate_common_phase_b_winner(root: Path) -> None:
    key = b'"selected_joint_candidate_id"'
    expected_line = (
        b'"selected_joint_candidate_id": "'
        + FIXED_CANDIDATE_ID.encode("ascii")
        + b'",'
    )
    for relative in SELECTION_RELATIVES:
        path = require_regular_file(root, relative)
        raw = path.read_bytes()
        if sha256_bytes(raw) != EXPECTED_INPUT_HASHES[relative]:
            raise FreezeError(f"Selection record changed before parsing: {relative}")
        matching_key_lines = [
            line.strip() for line in raw.splitlines() if key in line
        ]
        if matching_key_lines != [expected_line]:
            raise FreezeError(
                f"Phase B common-winner candidate mismatch: {relative}"
            )
        OPERATION_COUNTERS["selection_candidate_ids_validated"] += 1


def validate_freezer_counters() -> None:
    expected = {
        "authority_files_authenticated": len(EXPECTED_INPUT_HASHES),
        "manifest_identity_day_rows_parsed": EXPECTED_SPECTRUM_COUNT,
        "structural_inventory_completed": 1,
        "registry_rows_validated": 3,
        "selection_candidate_ids_validated": 5,
        "metadata_target_values_accessed": 0,
        "spectra_array_values_loaded": 0,
        "severity_partitions_generated": 0,
        "preprocessing_fits": 0,
        "models_fitted": 0,
        "predictions_generated": 0,
        "prediction_values_accessed": 0,
        "metrics_calculated": 0,
    }
    if OPERATION_COUNTERS != expected:
        raise FreezeError("Protocol-freezer operation boundary changed.")


PROTOCOL_TEMPLATE = """# Repeated Controlled Patient-Overlap Leakage-Severity Analysis Protocol

Status: frozen prospectively before any leakage-severity partition, model fit, prediction, or metric calculation

## 1. Mandatory label and purpose

Mandatory label:

"Repeated controlled patient-overlap leakage-severity analysis using a fixed probe model; supporting descriptive analysis, not a replacement for the frozen Phase A or Phase B evaluations."

Scientific question:

Does glucose-prediction error change systematically as same-patient train/test identity overlap increases, when test spectra, model family, preprocessing, and training-set size are controlled?

This is a new supporting analysis. It does not modify, replace, reproduce, or redefine Phase A, Phase B, the frozen Phase A-minus-Phase B Validation Optimism Gap, Phase C, Phase D, or the Subject-Fingerprint Analysis. It must not be called a "Phase B replication" or a "new validation optimism gap."

## 2. Frozen authorities and freeze-stage access

| Authority | Raw-byte SHA-256 | Freeze-stage access |
|---|---|---|
@@AUTHORITY_TABLE_ROWS@@
| `@@SCRIPT_RELATIVE@@` | `@@SCRIPT_SHA256@@` | Freezer source only |

The identity/day manifest parser decodes only `spectrum_id`, `source_row`, `patient_id`, and `analysis_day`. Every trailing field is opaque. The target-bearing metadata and raw spectra are authenticated by raw-byte SHA-256 only. No metadata target value or spectral-array value is loaded during protocol freezing.

The five Phase B selection records are raw-hash authenticated. Only the `selected_joint_candidate_id` line is extracted. Their performance fields are not decoded or parsed.

## 3. Frozen cohort

- Spectra: exactly 4,341 structurally valid released spectra.
- Patients: exactly 35, with IDs exactly 1 through 35.
- Raman variables: exactly 940.
- QC-based exclusion: none.
- `analysis_day` is a canonical nonnegative governed label.
- `analysis_day = 0` is retained as observed and valid.
- Its protocol/calendar meaning is unresolved; no calendar meaning is inferred from its numeric value.
- Every patient must have at least two distinct observed day labels so that both probe and reserve sets are non-empty.

The authenticated structural inventory contained exactly @@SPECTRUM_COUNT@@ spectrum identities and patient IDs @@PATIENT_IDS@@. Observed `analysis_day = 0`: @@ANALYSIS_DAY_ZERO_OBSERVED@@.

## 4. Repeated patient-level outer splits

Freeze exactly these ten repeat seeds:

`20260804, 20260805, 20260806, 20260807, 20260808, 20260809, 20260810, 20260811, 20260812, 20260813`

For each repeat:

1. Sort the unique patient IDs ascending as 1 through 35.
2. Apply `KFold(n_splits=5, shuffle=True, random_state=repeat_seed)` to patients, never spectra.
3. Every fold has 28 development patients and 7 test patients.
4. Every patient appears in test exactly once per repeat.
5. All spectra inherit their patient's outer role.
6. No target-based or outcome-based balancing, seed search, or post-hoc reassignment is permitted.

Only repeat seed 20260804 shares the original Phase A split seed. This design must not be described as repeated Phase A evaluation.

## 5. Day-disjoint probe and reserve assignment

Within every repeat and outer fold, take each of the seven outer-test patients separately and enumerate that patient's distinct observed `analysis_day` labels.

For each day calculate the deterministic rank key exactly as:

```text
SHA256(UTF8(f"{repeat_seed}|probe_day|{patient_id}|{analysis_day}")).hexdigest()
```

Sort by ascending SHA-256 hexadecimal digest, then by lower numeric `analysis_day` for an exact digest tie.

Let:

```text
probe_day_count = ceil(number_of_observed_days / 2)
```

The first `probe_day_count` ranked days are PROBE/TEST days. Every remaining day is a RESERVE day. Both sets must be non-empty or the analysis fails closed.

The test set consists of every spectrum on a probe day for the seven outer-test patients. Within a repeat/fold this exact test set is immutable across all severity levels. Reserve spectra are never test spectra. A test spectrum and a probe day can never enter training.

Consequently, including at maximum severity:

- train/test spectrum overlap is zero;
- train/test same-day overlap is zero.

## 6. Leakage-severity levels

Freeze exactly `k = 0, 1, 2, 3, 4, 5, 6, 7`, with:

```text
overlap_fraction = k / 7
```

For each repeat/fold, rank the seven outer-test patient IDs using:

```text
SHA256(UTF8(f"{repeat_seed}|outer_fold_{outer_fold}|overlap_patient|{patient_id}")).hexdigest()
```

Sort by ascending digest, then lower numeric patient ID for an exact digest tie.

At severity `k`, the first `k` ranked outer-test patients are LEAKED patients. Training receives all reserve-day spectra from those patients and zero spectra from the other `7-k` outer-test patients.

- `k=0`: zero of seven test-patient identities appear in training.
- `k=7`: all seven test-patient identities appear in training.

`k=7` is not an exact Phase B replication.

## 7. Constant training size and nested development retention

For each repeat/fold define `N_dev` as the number of spectra belonging to its 28 development patients. At severity `k`, define `N_leak` as the number of admitted reserve-day spectra belonging to its `k` leaked test patients.

Training size must remain exactly `N_dev` at every severity. Therefore training contains exactly:

```text
(N_dev - N_leak) retained development spectra + N_leak leakage spectra
```

Rank every development spectrum once per repeat/fold using:

```text
SHA256(UTF8(f"{repeat_seed}|outer_fold_{outer_fold}|development_row|{spectrum_id}")).hexdigest()
```

Sort by ascending digest, then lower `source_row` for an exact digest tie. At severity `k`, retain the first `N_dev - N_leak` ranked development spectra. The retained development sets are thereby nested as severity increases. The ranking is target-free and cannot be adapted.

Every repeat/fold/severity must satisfy all of the following:

- `N_leak < N_dev`;
- every one of the 28 development patients retains at least one spectrum;
- exact training size equals `N_dev`;
- the exact test identity set is unchanged across `k`;
- no `source_row` occurs in both training and test;
- every admitted same-patient leakage spectrum is from a reserve day and every corresponding test spectrum is from a probe day;
- `sample_overlap_count = 0`;
- `same_day_overlap_count = 0`.

Any failure stops the future analysis. No ranking repair, redraw, adaptive removal, or fallback is authorized.

## 8. Fixed probe candidate and provenance

Freeze exactly one joint candidate:

`PP02_SG15P1_SNV_MC__RIDGE_A0001`

No candidate selection, inner cross-validation, tuning, fallback candidate, or severity-specific hyperparameter change is permitted.

This candidate was the common selected Phase B winner in all five independent Phase B outer folds. It is frozen here only as a fixed probe model for relative sensitivity to patient overlap. This supporting analysis is NOT an independent validation of that candidate's optimality.

## 9. Frozen preprocessing

Pipeline ID: `PP02_SG15P1_SNV_MC`.

Operation order:

1. Use all 940 raw Raman variables in governed axis order.
2. Savitzky-Golay smoothing with `window_length=15`, `polyorder=1`, `deriv=0`, `delta=1.0`, and `mode=interp`.
3. Spectrum-wise SNV with `ddof=1`. Fail if the spectrum standard deviation is non-finite or below `1e-12`.
4. Fit the feature mean on training spectra only and subtract that frozen training mean from training and test spectra.

EMSC is disabled. No other preprocessing is authorized. Test spectra never contribute to a fitted preprocessing state.

## 10. Frozen model

Model ID: `RIDGE_A0001`.

Estimator: `sklearn.linear_model.Ridge` with exactly:

- `alpha=0.01`
- `copy_X=true`
- `fit_intercept=true`
- `max_iter=10000`
- `positive=false`
- `solver=lsqr`
- `tol=1e-6`

Model-specific scaler: `sklearn.preprocessing.StandardScaler` with exactly `copy=true`, `with_mean=false`, and `with_std=true`. Fit it on transformed training features only and apply its frozen state to test features.

Target scaling is `NONE`. Fit Ridge with ordinary unweighted spectrum-level loss.

## 11. Test-target isolation and operation order

Partition generation may use only `spectrum_id`, `source_row`, `patient_id`, and `analysis_day`; it may never use glucose.

For every fit, the future implementation must execute in this order:

1. Generate and lock train/test identities without a target.
2. Fit preprocessing using training spectra only.
3. Fit the scaler using training transformed features only.
4. Fit Ridge using training glucose only.
5. Transform test features.
6. Generate every test prediction.
7. Only after all predictions exist, join test glucose references.
8. Calculate only the metrics authorized below.

Test glucose must never influence partition generation, severity definition, development-row removal, preprocessing fit, scaler fit, model fit, or candidate choice.

## 12. Authorized metrics

Within every repeat and severity, every patient appears in probe/test exactly once across the five folds. Using only each patient's probe/test spectra, calculate exactly:

- `MAE_p`
- `MSE_p`
- `RMSE_p`
- `Bias_p`

Then calculate exactly:

```text
PB-MAE = mean(MAE_p across 35 patients)
PB-RMSE = sqrt(mean(MSE_p across 35 patients))
mean_patient_bias = mean(Bias_p across 35 patients)
```

Secondary metrics are exactly pooled MAE and pooled RMSE.

For every repeat and severity `k`, calculate:

```text
delta_PB_MAE_vs_k0 = PB_MAE(k=0) - PB_MAE(k)
delta_PB_RMSE_vs_k0 = PB_RMSE(k=0) - PB_RMSE(k)
```

A positive delta denotes lower error after patient overlap is introduced. These deltas are not the frozen Phase A-minus-Phase B Validation Optimism Gap.

No other metric or statistic is authorized.

## 13. Across-repeat descriptive summary

For every severity across the ten repeats report exactly:

- mean PB-MAE;
- PB-MAE sample SD with `ddof=1`;
- minimum and maximum PB-MAE;
- mean PB-RMSE;
- PB-RMSE sample SD with `ddof=1`;
- minimum and maximum PB-RMSE;
- mean `delta_PB_MAE_vs_k0`;
- mean `delta_PB_RMSE_vs_k0`.

No p-value, confidence interval, bootstrap, permutation test, or significance claim is authorized. Individual repeat curves remain authoritative. Across-repeat means are descriptive robustness evidence only.

## 14. Interpretation boundary

Allowed if supported:

"Prediction error decreased as controlled same-patient identity overlap increased under a fixed probe model."

"Repeated patient-level partitions showed that the observed leakage sensitivity was not confined to the original patient split."

Forbidden interpretations include causal proof that patient identity alone caused Phase B performance, exact reproduction of Phase B, replacement or recalculation of the frozen Phase A-minus-Phase B gap, a clinical-performance claim, an external-generalizability claim, or a universal leakage-magnitude claim.

## 15. Future analysis output contract

A separately created and independently audited future implementation may create only the following six outputs. No figure is authorized.

1. `leakage_severity_fit_design.csv`

Exact columns:

```text
repeat_seed,outer_fold,severity_k,overlap_fraction,n_development_patients,n_test_patients,n_overlapped_test_patients,n_original_development_spectra,n_leakage_training_spectra,n_retained_development_spectra,n_training_spectra,n_test_spectra,sample_overlap_count,same_day_overlap_count,overlapped_patient_ids
```

Expected rows: `10 * 5 * 8 = 400`.

2. `leakage_severity_patient_metrics.csv`

Exact columns:

```text
repeat_seed,severity_k,patient_id,n_test_spectra,mae_mmol_L,mse_mmol2_L2,rmse_mmol_L,bias_mmol_L
```

Expected rows: `10 * 8 * 35 = 2800`.

3. `leakage_severity_repeat_summary.csv`

Exact columns:

```text
repeat_seed,severity_k,overlap_fraction,pb_mae_mmol_L,pb_rmse_mmol_L,mean_patient_bias_mmol_L,pooled_mae_mmol_L,pooled_rmse_mmol_L,delta_pb_mae_vs_k0_mmol_L,delta_pb_rmse_vs_k0_mmol_L
```

Expected rows: `10 * 8 = 80`.

4. `leakage_severity_across_repeat_summary.csv`

Exact columns:

```text
severity_k,overlap_fraction,n_repeats,mean_pb_mae_mmol_L,sd_pb_mae_mmol_L,min_pb_mae_mmol_L,max_pb_mae_mmol_L,mean_pb_rmse_mmol_L,sd_pb_rmse_mmol_L,min_pb_rmse_mmol_L,max_pb_rmse_mmol_L,mean_delta_pb_mae_vs_k0_mmol_L,mean_delta_pb_rmse_vs_k0_mmol_L
```

Expected rows: `8` with `n_repeats=10` in every row.

5. `leakage_severity_summary.json`

It must include the exact governance declarations:

```text
supporting_analysis = true
replaces_phase_a = false
replaces_phase_b = false
redefines_frozen_ab_gap = false
fixed_probe_model = true
inferential = false
```

It must also record all authenticated authority hashes, protocol and implementation hashes, structural and operation counters, the ten repeat seeds, eight severity levels, fixed candidate definition, per-repeat summaries, and the across-repeat descriptive summary. It may contain no unauthorized statistic.

6. `leakage_severity_analysis_hashes.sha256`

The future sidecar must cover every authorized result and its analysis script, exclude itself, use canonical LF, and be written last. Publication figures require a later governed step.

## 16. Future implementation fail-closed boundary

The future analysis must fail before model fitting if any authority hash, cohort identity, dimension, patient split, day split, ranking key, train/test identity, constant-size condition, nested-retention condition, or fixed-candidate definition differs from this protocol.

It must fail before reference access if predictions are incomplete, non-finite, duplicated, or do not exactly cover the locked probe/test identities. It must never overwrite an existing output or modify a Phase A, B, C, D, Subject-Fingerprint, raw, audit, manifest, prediction, runtime, or lock artifact.

## 17. Protocol-freezer governance

Script 44 is inert unless `--freeze` is explicitly supplied. An authorized freeze creates only `@@PROTOCOL_RELATIVE@@` and `@@SIDECAR_RELATIVE@@`, refuses overwrite, uses deterministic UTF-8 LF serialization and binary-safe exclusive staging, and publishes the protocol first and the sidecar last.

The protocol sidecar contains exactly the protocol and Script 44 and excludes itself. Immediately before publication, all 14 pinned authorities and Script 44 are re-hashed. Any change stops publication and transactional cleanup removes only byte-and-identity-proven artifacts owned by the current process.

## 18. Protocol-freezer activity declaration

- Authority files authenticated: @@AUTHORITY_COUNT@@
- Manifest identity/day rows parsed: @@MANIFEST_ROWS_PARSED@@
- Structural inventories completed: @@STRUCTURAL_INVENTORIES@@
- Registry rows validated: @@REGISTRY_ROWS_VALIDATED@@
- Phase B selected candidate IDs validated: @@SELECTION_IDS_VALIDATED@@
- Metadata target values accessed: 0
- Spectra array values loaded: 0
- Severity partitions generated: 0
- Preprocessing fits: 0
- Models fitted: 0
- Predictions generated: 0
- Prediction values accessed: 0
- Metrics calculated: 0

## 19. Machine-readable contract

```text
ANALYSIS_NAME=Repeated Controlled Patient-Overlap Leakage-Severity Analysis
ANALYSIS_LABEL=Repeated controlled patient-overlap leakage-severity analysis using a fixed probe model; supporting descriptive analysis, not a replacement for the frozen Phase A or Phase B evaluations.
SUPPORTING_ANALYSIS=true
REPLACES_PHASE_A=false
REPLACES_PHASE_B=false
REDEFINES_FROZEN_AB_GAP=false
FIXED_PROBE_MODEL=true
INFERENTIAL=false
SPECTRUM_COUNT=4341
PATIENT_COUNT=35
PATIENT_IDS=1..35
RAMAN_VARIABLE_COUNT=940
REPEAT_COUNT=10
REPEAT_SEEDS=20260804,20260805,20260806,20260807,20260808,20260809,20260810,20260811,20260812,20260813
OUTER_FOLDS_PER_REPEAT=5
DEVELOPMENT_PATIENTS_PER_FOLD=28
TEST_PATIENTS_PER_FOLD=7
PATIENT_SPLITTER=KFold(n_splits=5,shuffle=True,random_state=repeat_seed)
PROBE_DAY_HASH=SHA256(UTF8({repeat_seed}|probe_day|{patient_id}|{analysis_day})).hexdigest()
PROBE_DAY_COUNT=ceil(number_of_observed_days/2)
PROBE_DAY_TIEBREAK=LOWER_ANALYSIS_DAY
RESERVE_DAYS=ALL_NON_PROBE_DAYS
TEST_SET=ALL_PROBE_DAY_SPECTRA_OF_SEVEN_TEST_PATIENTS
TEST_SET_CONSTANT_ACROSS_K=true
SEVERITY_LEVELS=0,1,2,3,4,5,6,7
OVERLAP_FRACTION=k/7
OVERLAP_PATIENT_HASH=SHA256(UTF8({repeat_seed}|outer_fold_{outer_fold}|overlap_patient|{patient_id})).hexdigest()
OVERLAP_PATIENT_TIEBREAK=LOWER_PATIENT_ID
DEVELOPMENT_ROW_HASH=SHA256(UTF8({repeat_seed}|outer_fold_{outer_fold}|development_row|{spectrum_id})).hexdigest()
DEVELOPMENT_ROW_TIEBREAK=LOWER_SOURCE_ROW
TRAIN_SIZE=N_dev
RETAINED_DEVELOPMENT_COUNT=N_dev-N_leak
SAMPLE_OVERLAP_COUNT=0
SAME_DAY_OVERLAP_COUNT=0
FIXED_CANDIDATE_ID=PP02_SG15P1_SNV_MC__RIDGE_A0001
PIPELINE_ID=PP02_SG15P1_SNV_MC
MODEL_ID=RIDGE_A0001
RIDGE_ALPHA=0.01
TARGET_SCALING=NONE
INNER_CV=NONE
CANDIDATE_SELECTION=NONE
METRICS=MAE_p,MSE_p,RMSE_p,Bias_p,PB-MAE,PB-RMSE,mean_patient_bias,pooled_MAE,pooled_RMSE,delta_PB_MAE_vs_k0,delta_PB_RMSE_vs_k0
INFERENCE=NONE
PROTOCOL_FREEZE_TARGET_VALUES_ACCESSED=0
PROTOCOL_FREEZE_SPECTRAL_VALUES_LOADED=0
PROTOCOL_FREEZE_SEVERITY_PARTITIONS_GENERATED=0
PROTOCOL_FREEZE_MODELS_FITTED=0
PROTOCOL_FREEZE_METRICS_CALCULATED=0
SCRIPT_44_SHA256=@@SCRIPT_SHA256@@
```
"""


def build_authority_table_rows(
    observed_hashes: dict[str, str],
) -> str:
    access = {
        MANIFEST_RELATIVE: "Identity/day prefix fields only",
        SPECTRA_RELATIVE: "Raw-byte authentication only; values not loaded",
        METADATA_RELATIVE: "Raw-byte authentication only; target not parsed",
        PREPROCESSING_PROTOCOL_RELATIVE: "Raw-byte authentication only",
        PREPROCESSING_CONFIG_RELATIVE: "Raw-byte authentication only",
        PREPROCESSING_REGISTRY_RELATIVE: "Selected pipeline row only",
        MODEL_REGISTRY_RELATIVE: "Selected model row only",
        JOINT_REGISTRY_RELATIVE: "Selected joint-candidate row only",
        PHASE_A_PROTOCOL_RELATIVE: "Raw-byte authentication only",
    }
    for relative in SELECTION_RELATIVES:
        access[relative] = "Selected joint-candidate ID only"
    if set(access) != set(EXPECTED_INPUT_HASHES):
        raise FreezeError("Authority access declaration changed.")
    return "\n".join(
        f"| `{relative}` | `{observed_hashes[relative]}` | {access[relative]} |"
        for relative in EXPECTED_INPUT_HASHES
    )


def canonical_protocol_bytes(
    inventory: StructuralInventory,
    observed_hashes: dict[str, str],
    script_hash: str,
) -> bytes:
    validate_freezer_counters()
    replacements = {
        "@@AUTHORITY_TABLE_ROWS@@": build_authority_table_rows(observed_hashes),
        "@@SCRIPT_RELATIVE@@": SCRIPT_RELATIVE,
        "@@SCRIPT_SHA256@@": script_hash,
        "@@SPECTRUM_COUNT@@": str(inventory.total_spectrum_count),
        "@@PATIENT_IDS@@": ", ".join(str(value) for value in inventory.patient_ids),
        "@@ANALYSIS_DAY_ZERO_OBSERVED@@": str(
            inventory.analysis_day_zero_observed
        ).lower(),
        "@@PROTOCOL_RELATIVE@@": PROTOCOL_RELATIVE,
        "@@SIDECAR_RELATIVE@@": SIDECAR_RELATIVE,
        "@@AUTHORITY_COUNT@@": str(OPERATION_COUNTERS["authority_files_authenticated"]),
        "@@MANIFEST_ROWS_PARSED@@": str(
            OPERATION_COUNTERS["manifest_identity_day_rows_parsed"]
        ),
        "@@STRUCTURAL_INVENTORIES@@": str(
            OPERATION_COUNTERS["structural_inventory_completed"]
        ),
        "@@REGISTRY_ROWS_VALIDATED@@": str(
            OPERATION_COUNTERS["registry_rows_validated"]
        ),
        "@@SELECTION_IDS_VALIDATED@@": str(
            OPERATION_COUNTERS["selection_candidate_ids_validated"]
        ),
    }
    text = PROTOCOL_TEMPLATE
    for token, value in replacements.items():
        if text.count(token) == 0:
            raise FreezeError(f"Missing protocol-template token: {token}")
        text = text.replace(token, value)
    if "@@" in text:
        raise FreezeError("An unresolved protocol-template token remains.")
    if not text.endswith("\n"):
        raise FreezeError("Protocol must end with exactly one LF.")
    raw = text.encode("utf-8")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise FreezeError("Protocol serialization is not canonical UTF-8 LF.")
    return raw


def canonical_sidecar_bytes(protocol_hash: str, script_hash: str) -> bytes:
    member_hashes = {
        PROTOCOL_RELATIVE: protocol_hash,
        SCRIPT_RELATIVE: script_hash,
    }
    if set(member_hashes) != {PROTOCOL_RELATIVE, SCRIPT_RELATIVE}:
        raise FreezeError("Protocol sidecar membership changed.")
    lines: list[str] = []
    for relative in sorted(member_hashes):
        validate_relative_path(relative)
        digest = member_hashes[relative]
        if (
            len(digest) != 64
            or digest != digest.lower()
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise FreezeError("Invalid sidecar digest.")
        lines.append(f"{digest}  {relative}")
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw:
        raise FreezeError("Protocol sidecar must be LF-only.")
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
                raise FreezeError("Staged write did not make progress.")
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
        raise FreezeError("Staged file identity was not captured.")
    artifact = OwnedArtifact(identity, content, sha256_bytes(content))
    if not owned_artifact_matches(path, artifact):
        try:
            if path_lexists(path) and file_identity(path) == identity:
                os.unlink(path)
        finally:
            raise FreezeError("Staged artifact validation failed.")
    return artifact


def publish_link(staged: Path, final: Path, artifact: OwnedArtifact) -> None:
    if path_lexists(final):
        raise FreezeError(f"Refusing to overwrite: {final.name}")
    os.link(staged, final, follow_symlinks=False)
    if not owned_artifact_matches(final, artifact):
        try:
            if path_lexists(final) and file_identity(final) == artifact.identity:
                os.unlink(final)
        finally:
            raise FreezeError(
                f"Published artifact validation failed: {final.name}"
            )


def remove_owned(path: Path, artifact: OwnedArtifact) -> None:
    if not path_lexists(path):
        return
    if not owned_artifact_matches(path, artifact):
        raise FreezeError(f"Refusing to remove unproven artifact: {path}")
    os.unlink(path)


def verify_prepublication_integrity(
    root: Path,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    current_hashes = verify_input_hashes(root)
    if current_hashes != initially_authenticated_hashes:
        raise FreezeError("A pinned authority changed during protocol freezing.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if sha256_file(script_path) != initially_authenticated_script_hash:
        raise FreezeError("Script 44 changed during protocol freezing.")


def publish_outputs(
    root: Path,
    contents: dict[str, bytes],
    *,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    if tuple(contents) != AUTHORIZED_OUTPUT_RELATIVES:
        raise FreezeError("Publication order or output membership changed.")
    audit_directory = root / "02_audit"
    require_safe_directory(audit_directory, root)
    require_outputs_absent(root)

    token = uuid.uuid4().hex
    staged: dict[str, tuple[Path, OwnedArtifact]] = {}
    published: dict[str, tuple[Path, OwnedArtifact]] = {}
    success = False
    try:
        for relative, content in contents.items():
            filename = PurePosixPath(relative).name
            staged_path = audit_directory / f".stage-{token}-{filename}"
            artifact = write_staged_file(staged_path, content)
            staged[relative] = (staged_path, artifact)

        verify_prepublication_integrity(
            root,
            initially_authenticated_hashes,
            initially_authenticated_script_hash,
        )
        validate_freezer_counters()
        require_outputs_absent(root)

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            final_path = root.joinpath(*PurePosixPath(relative).parts)
            publish_link(staged_path, final_path, artifact)
            published[relative] = (final_path, artifact)

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            remove_owned(staged_path, artifact)

        for relative, (final_path, artifact) in published.items():
            if not owned_artifact_matches(final_path, artifact):
                raise FreezeError(f"Final governed output changed: {relative}")
            if os.stat(final_path, follow_symlinks=False).st_nlink != 1:
                raise FreezeError(f"Final output link count changed: {relative}")

        expected_final_sidecar = canonical_sidecar_bytes(
            sha256_bytes(contents[PROTOCOL_RELATIVE]),
            initially_authenticated_script_hash,
        )
        if published[SIDECAR_RELATIVE][0].read_bytes() != expected_final_sidecar:
            raise FreezeError("Final sidecar membership or binding changed.")
        verify_prepublication_integrity(
            root,
            initially_authenticated_hashes,
            initially_authenticated_script_hash,
        )
        validate_freezer_counters()
        success = True
    finally:
        if not success:
            cleanup_errors: list[Exception] = []
            for relative in reversed(AUTHORIZED_OUTPUT_RELATIVES):
                item = published.get(relative)
                if item is not None:
                    try:
                        remove_owned(item[0], item[1])
                    except Exception as exc:
                        cleanup_errors.append(exc)
            for relative in reversed(AUTHORIZED_OUTPUT_RELATIVES):
                item = staged.get(relative)
                if item is not None and path_lexists(item[0]):
                    try:
                        remove_owned(item[0], item[1])
                    except Exception as exc:
                        cleanup_errors.append(exc)
            if cleanup_errors and sys.exc_info()[0] is None:
                raise FreezeError("Transactional cleanup failed.")


def run_freeze() -> tuple[str, dict[str, str]]:
    root = PROJECT_ROOT
    require_safe_directory(root)
    if not same_path(root.resolve(strict=True), PROJECT_ROOT):
        raise FreezeError("Project root resolved unexpectedly.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if not same_path(Path(__file__).resolve(strict=True), script_path):
        raise FreezeError("Script 44 execution path is not authoritative.")

    require_outputs_absent(root)
    observed_hashes = verify_input_hashes(root)
    OPERATION_COUNTERS["authority_files_authenticated"] = len(observed_hashes)
    script_hash = validate_script_source(script_path)
    inventory = audit_identity_day_manifest(root)
    validate_fixed_candidate_registries(root)
    validate_common_phase_b_winner(root)
    validate_freezer_counters()

    protocol_content = canonical_protocol_bytes(
        inventory,
        observed_hashes,
        script_hash,
    )
    protocol_hash = sha256_bytes(protocol_content)
    sidecar_content = canonical_sidecar_bytes(protocol_hash, script_hash)
    contents = {
        PROTOCOL_RELATIVE: protocol_content,
        SIDECAR_RELATIVE: sidecar_content,
    }
    publish_outputs(
        root,
        contents,
        initially_authenticated_hashes=observed_hashes,
        initially_authenticated_script_hash=script_hash,
    )
    output_hashes = {
        relative: sha256_bytes(content) for relative, content in contents.items()
    }
    return script_hash, output_hashes


def print_inert_summary() -> None:
    print("LEAKAGE-SEVERITY ANALYSIS PROTOCOL FREEZER")
    print("")
    print("Status: INERT")
    print("Explicit --freeze supplied: False")
    print("Protocol outputs created: False")
    print("Glucose target values accessed: 0")
    print("Spectral values loaded: 0")
    print("Models fitted: 0")
    print("Severity partitions generated: 0")
    print("Metrics calculated: 0")
    print("STOP.")


def print_success_summary(
    script_hash: str,
    output_hashes: dict[str, str],
) -> None:
    print("LEAKAGE-SEVERITY ANALYSIS PROTOCOL FREEZER")
    print("")
    print("Status: PASS")
    print("Glucose target values accessed: 0")
    print("Spectral values loaded: 0")
    print("Models fitted: 0")
    print("Severity partitions generated: 0")
    print("Metrics calculated: 0")
    print(f"Script 44 SHA-256: {script_hash}")
    for relative in AUTHORIZED_OUTPUT_RELATIVES:
        print(f"{relative} SHA-256: {output_hashes[relative]}")
    print("STOP.")


def main() -> int:
    arguments = parse_args()
    if not arguments.freeze:
        print_inert_summary()
        return 0
    try:
        script_hash, output_hashes = run_freeze()
    except Exception as exc:
        print("LEAKAGE-SEVERITY ANALYSIS PROTOCOL FREEZER")
        print("")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print("Glucose target values accessed: 0")
        print("Spectral values loaded: 0")
        print("Models fitted: 0")
        print("Severity partitions generated: 0")
        print("Metrics calculated: 0")
        print("STOP.")
        return 1
    print_success_summary(script_hash, output_hashes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
