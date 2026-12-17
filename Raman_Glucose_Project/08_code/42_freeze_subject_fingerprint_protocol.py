"""Freeze the governed Subject-Fingerprint Analysis protocol.

This source is inert unless --freeze is explicitly supplied. The authorized
freeze path authenticates the identity/day manifest projection and both raw
array files, audits only structural patient/day eligibility, and publishes only
the protocol and its two-member hash sidecar.

The freezer never loads Raman array values, reads a glucose target field,
calculates spectral similarity, fits a model, or accesses a validation-phase
result.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import stat
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


PROJECT_ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
SCRIPT_RELATIVE = "08_code/42_freeze_subject_fingerprint_protocol.py"
MANIFEST_RELATIVE = "02_audit/participant_disjoint_outer_fold_manifest.csv"
SPECTRA_RELATIVE = "01_raw_extracted/spectra.npy"
RAMAN_AXIS_RELATIVE = "01_raw_extracted/raman_axis.npy"
PROTOCOL_RELATIVE = "02_audit/subject_fingerprint_analysis_protocol.md"
SIDECAR_RELATIVE = (
    "02_audit/subject_fingerprint_analysis_protocol_hashes.sha256"
)
AUTHORIZED_OUTPUT_RELATIVES = (PROTOCOL_RELATIVE, SIDECAR_RELATIVE)

EXPECTED_MANIFEST_HASH = (
    "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f"
)
EXPECTED_SPECTRA_HASH = (
    "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
)
EXPECTED_RAMAN_AXIS_HASH = (
    "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
)
EXPECTED_INPUT_HASHES = {
    MANIFEST_RELATIVE: EXPECTED_MANIFEST_HASH,
    SPECTRA_RELATIVE: EXPECTED_SPECTRA_HASH,
    RAMAN_AXIS_RELATIVE: EXPECTED_RAMAN_AXIS_HASH,
}

EXPECTED_SPECTRUM_COUNT = 4341
EXPECTED_PATIENT_COUNT = 35
EXPECTED_RAMAN_VARIABLE_COUNT = 940
EXPECTED_PATIENT_IDS = tuple(range(1, EXPECTED_PATIENT_COUNT + 1))
REQUIRED_MANIFEST_PREFIX = (
    b"spectrum_id",
    b"source_row",
    b"patient_id",
    b"analysis_day",
)

OPERATION_COUNTERS = {
    "manifest_identity_day_rows_parsed": 0,
    "structural_inventory_completed": 0,
    "spectra_array_values_loaded": 0,
    "raman_axis_values_loaded": 0,
    "spectral_statistics_calculated": 0,
    "fingerprint_results_calculated": 0,
    "target_values_accessed": 0,
    "models_fitted": 0,
    "phase_result_artifacts_accessed": 0,
}


class FreezeError(RuntimeError):
    """A fail-closed Subject-Fingerprint protocol-freeze error."""


@dataclass(frozen=True)
class StructuralInventory:
    patient_ids: tuple[int, ...]
    patient_spectrum_counts: tuple[tuple[int, int], ...]
    patient_day_counts: tuple[tuple[int, int], ...]
    total_spectrum_count: int
    total_patient_day_count: int
    minimum_distinct_day_count: int
    maximum_distinct_day_count: int
    median_distinct_day_count: int


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Freeze the governed Subject-Fingerprint Analysis in Raman "
            "Spectra protocol."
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


def forbidden_result_path_fragments() -> tuple[str, str, str, str]:
    return (
        "05_modeling/" + "participant_disjoint_nested_cv_phase_" + "a",
        "05_modeling/" + "phase_" + "b",
        "05_modeling/" + "phase_" + "c",
        "06_diagnostics/" + "phase_" + "d",
    )


def verify_input_hashes(root: Path) -> dict[str, str]:
    if len(EXPECTED_INPUT_HASHES) != 3:
        raise FreezeError("Pinned input membership changed.")
    if any(
        fragment in relative.lower()
        for relative in EXPECTED_INPUT_HASHES
        for fragment in forbidden_result_path_fragments()
    ):
        raise FreezeError("A validation-phase result path is prohibited.")
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_INPUT_HASHES.items():
        path = require_regular_file(root, relative)
        actual = sha256_file(path)
        observed[relative] = actual
        if actual != expected:
            raise FreezeError(f"Pinned raw-byte hash mismatch: {relative}")
    return observed


def require_outputs_absent(root: Path) -> None:
    for relative in AUTHORIZED_OUTPUT_RELATIVES:
        path = root.joinpath(*validate_relative_path(relative).parts)
        if path_lexists(path):
            raise FreezeError(f"Refusing to overwrite governed output: {relative}")


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise FreezeError("Script 42 source is not valid Python.") from exc

    prohibited_import_roots = {"numpy", "pandas", "scipy", "sklearn"}
    prohibited_array_load_calls = {"load", "loadtxt", "fromfile", "memmap"}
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
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in prohibited_array_load_calls:
                raise FreezeError("Scientific array loading is prohibited.")

    source_text = raw.decode("utf-8")
    forbidden_target_field = "glucose_" + "mmol_" + "L"
    if forbidden_target_field in source_text:
        raise FreezeError("A target field access exists in Script 42.")
    if "--freeze" not in source_text or "if not arguments.freeze:" not in (
        source_text
    ):
        raise FreezeError("Explicit freeze gate is missing.")
    if any(
        fragment in source_text.lower()
        for fragment in forbidden_result_path_fragments()
    ):
        raise FreezeError("A validation-phase result path exists in source.")
    return sha256_bytes(raw)


def parse_canonical_nonnegative_integer(
    token: bytes,
    *,
    label: str,
    positive: bool,
) -> int:
    if not token or any(value < 48 or value > 57 for value in token):
        raise FreezeError(f"{label} is not a finite canonical integer.")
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
    if sha256_bytes(raw) != EXPECTED_MANIFEST_HASH:
        raise FreezeError("Manifest changed before structural parsing.")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise FreezeError("Manifest must use canonical LF termination.")
    lines = raw[:-1].split(b"\n")
    if len(lines) != EXPECTED_SPECTRUM_COUNT + 1:
        raise FreezeError("Manifest row count changed.")

    header_parts = lines[0].split(b",", 4)
    if (
        len(header_parts) != 5
        or tuple(header_parts[:4]) != REQUIRED_MANIFEST_PREFIX
    ):
        raise FreezeError("Manifest identity/day prefix schema changed.")

    spectrum_ids: set[str] = set()
    source_rows: set[int] = set()
    patient_spectrum_counts = {
        patient_id: 0 for patient_id in EXPECTED_PATIENT_IDS
    }
    patient_days = {
        patient_id: set() for patient_id in EXPECTED_PATIENT_IDS
    }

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
        if spectrum_id in spectrum_ids:
            raise FreezeError("Duplicate spectrum_id in manifest.")
        if source_row in source_rows:
            raise FreezeError("Duplicate source_row in manifest.")
        if patient_id not in patient_spectrum_counts:
            raise FreezeError("Patient cohort differs from IDs 1 through 35.")
        spectrum_ids.add(spectrum_id)
        source_rows.add(source_row)
        patient_spectrum_counts[patient_id] += 1
        patient_days[patient_id].add(analysis_day)

    if len(spectrum_ids) != EXPECTED_SPECTRUM_COUNT:
        raise FreezeError("Unique spectrum_id count changed.")
    if source_rows != set(range(EXPECTED_SPECTRUM_COUNT)):
        raise FreezeError("source_row does not exactly cover 0 through 4340.")
    if set(patient_spectrum_counts) != set(EXPECTED_PATIENT_IDS):
        raise FreezeError("Patient cohort coverage changed.")
    if any(count <= 0 for count in patient_spectrum_counts.values()):
        raise FreezeError("An expected patient has no spectra.")

    patient_day_counts = {
        patient_id: len(patient_days[patient_id])
        for patient_id in EXPECTED_PATIENT_IDS
    }
    if any(count < 2 for count in patient_day_counts.values()):
        raise FreezeError("Every patient must have at least two observed days.")
    ordered_day_counts = [
        patient_day_counts[patient_id] for patient_id in EXPECTED_PATIENT_IDS
    ]
    sorted_day_counts = sorted(ordered_day_counts)
    median_day_count = sorted_day_counts[len(sorted_day_counts) // 2]
    total_patient_days = sum(ordered_day_counts)
    if (
        len(patient_spectrum_counts) != EXPECTED_PATIENT_COUNT
        or sum(patient_spectrum_counts.values()) != EXPECTED_SPECTRUM_COUNT
        or len(ordered_day_counts) != EXPECTED_PATIENT_COUNT
        or total_patient_days <= 0
    ):
        raise FreezeError("Structural inventory consistency check failed.")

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
        patient_day_counts=tuple(
            (patient_id, patient_day_counts[patient_id])
            for patient_id in EXPECTED_PATIENT_IDS
        ),
        total_spectrum_count=EXPECTED_SPECTRUM_COUNT,
        total_patient_day_count=total_patient_days,
        minimum_distinct_day_count=min(ordered_day_counts),
        maximum_distinct_day_count=max(ordered_day_counts),
        median_distinct_day_count=median_day_count,
    )


def validate_freezer_counters() -> None:
    expected = {
        "manifest_identity_day_rows_parsed": EXPECTED_SPECTRUM_COUNT,
        "structural_inventory_completed": 1,
        "spectra_array_values_loaded": 0,
        "raman_axis_values_loaded": 0,
        "spectral_statistics_calculated": 0,
        "fingerprint_results_calculated": 0,
        "target_values_accessed": 0,
        "models_fitted": 0,
        "phase_result_artifacts_accessed": 0,
    }
    if OPERATION_COUNTERS != expected:
        raise FreezeError("Protocol-freezer operation boundary changed.")


def build_protocol_lines(
    inventory: StructuralInventory,
    observed_hashes: dict[str, str],
    script_hash: str,
) -> list[str]:
    validate_freezer_counters()
    spectrum_counts = dict(inventory.patient_spectrum_counts)
    day_counts = dict(inventory.patient_day_counts)
    lines = [
        "# Subject-Fingerprint Analysis in Raman Spectra Protocol",
        "",
        "Status: frozen prospectively before any fingerprint calculation",
        "",
        "## 1. Purpose and scientific boundary",
        "",
        (
            "This protocol governs a descriptive subject-fingerprint analysis "
            "using day-held-out raw Raman spectra. Its purpose is to determine "
            "whether the measured spectra contain reproducible patient-specific "
            "spectral structure across different observed days."
        ),
        "",
        (
            "This is supporting mechanistic evidence for the existing "
            "subject-leakage study. It is not a causal analysis of any "
            "validation-performance difference."
        ),
        "",
        "Allowed later wording:",
        "",
        (
            "\"Patient-specific spectral structure provides a plausible "
            "mechanism by which same-patient train/test overlap could "
            "contribute to optimistic random-spectrum validation.\""
        ),
        "",
        "Forbidden wording:",
        "",
        (
            "\"Patient fingerprinting proves that leakage caused the Phase B "
            "advantage.\""
        ),
        "",
        "## 2. Frozen authorities and access limits",
        "",
        "| Authority | Raw-byte SHA-256 | Freeze-stage access |",
        "|---|---|---|",
        (
            f"| `{MANIFEST_RELATIVE}` | "
            f"`{observed_hashes[MANIFEST_RELATIVE]}` | "
            "Identity/day prefix fields only |"
        ),
        (
            f"| `{SPECTRA_RELATIVE}` | "
            f"`{observed_hashes[SPECTRA_RELATIVE]}` | "
            "Raw-byte authentication only; values not loaded |"
        ),
        (
            f"| `{RAMAN_AXIS_RELATIVE}` | "
            f"`{observed_hashes[RAMAN_AXIS_RELATIVE]}` | "
            "Raw-byte authentication only; values not loaded |"
        ),
        f"| `{SCRIPT_RELATIVE}` | `{script_hash}` | Freezer source |",
        "",
        (
            "The manifest projection reads only `spectrum_id`, `source_row`, "
            "`patient_id`, and `analysis_day`. Every trailing manifest field "
            "is opaque and is neither decoded nor parsed. The freezer does not "
            "open target-bearing metadata, predictions, or any Phase A, B, C, "
            "or D result artifact."
        ),
        "",
        "Expected dimensions are exactly 4,341 spectra, 35 patients, and 940 Raman variables.",
        "",
        (
            "`analysis_day = 0` is retained as an observed governed day label. "
            "Its protocol/calendar meaning is unresolved, and no calendar "
            "meaning is inferred from the numeric analysis_day value."
        ),
        "",
        "## 3. Frozen eligibility inventory",
        "",
        f"- Exact patient cohort: {', '.join(str(value) for value in inventory.patient_ids)}",
        f"- Total spectra: {inventory.total_spectrum_count}",
        f"- Total patient-day units: {inventory.total_patient_day_count}",
        (
            "- Minimum distinct observed-day count across patients: "
            f"{inventory.minimum_distinct_day_count}"
        ),
        (
            "- Maximum distinct observed-day count across patients: "
            f"{inventory.maximum_distinct_day_count}"
        ),
        (
            "- Median distinct observed-day count across patients: "
            f"{inventory.median_distinct_day_count}"
        ),
        "",
        "| patient_id | spectrum_count | distinct_analysis_day_count |",
        "|---:|---:|---:|",
    ]
    for patient_id in inventory.patient_ids:
        lines.append(
            f"| {patient_id} | {spectrum_counts[patient_id]} | "
            f"{day_counts[patient_id]} |"
        )
    lines.extend(
        [
            "",
            (
                "Every patient has at least two distinct observed analysis-day "
                "values. These are structural inventory quantities only; no "
                "spectral similarity or fingerprint result was calculated "
                "during protocol freezing."
            ),
            "",
            "## 4. Primary representation",
            "",
            (
                "The primary representation is the RAW Raman spectrum with "
                "exactly 940 variables. No Savitzky-Golay operation, SNV, "
                "EMSC, mean-centering preprocessing, normalization, smoothing, "
                "baseline correction, feature selection, or dimensionality "
                "reduction is allowed before similarity calculations."
            ),
            "",
            (
                "The purpose is to test whether patient-specific information "
                "exists in the measured spectra themselves, not whether it can "
                "be created by preprocessing."
            ),
            "",
            "## 5. Patient-day evaluation unit",
            "",
            (
                "The fundamental evaluation unit is PATIENT-DAY, not an "
                "individual spectrum. For patient p and observed day d:"
            ),
            "",
            (
                "DayMean(p,d) = the feature-by-feature arithmetic mean of all "
                "raw spectra belonging to patient p on day d across the 940 "
                "Raman variables."
            ),
            "",
            (
                "Each observed patient-day contributes exactly one day-level "
                "test object. Replicate-rich patients or days therefore do not "
                "dominate the evaluation."
            ),
            "",
            "## 6. Leave-one-day-out patient templates",
            "",
            (
                "For patient p and held-out day d, OwnTemplate(p,-d) is the "
                "feature-by-feature arithmetic mean of all raw spectra from "
                "patient p after excluding every spectrum from day d."
            ),
            "",
            (
                "For each q not equal to p, OtherTemplate(q) is the "
                "feature-by-feature arithmetic mean of all raw spectra from "
                "patient q across every observed day available for q."
            ),
            "",
            (
                "The held-out day contributes nothing to its own template. "
                "Impostor templates may use their complete available records. "
                "This is intentionally conservative because each impostor may "
                "use its complete record while the true patient's template "
                "excludes the held-out day. No glucose value enters any "
                "template."
            ),
            "",
            "## 7. Primary similarity",
            "",
            (
                "Similarity is Pearson product-moment correlation between two "
                "940-variable spectral vectors, implemented directly as:"
            ),
            "",
            (
                "sum((x-mean(x))*(y-mean(y))) / "
                "sqrt(sum((x-mean(x))^2)*sum((y-mean(y))^2))"
            ),
            "",
            (
                "No scipy.stats.pearsonr call and no p-value are authorized. "
                "Every numerator, denominator, and correlation must be finite. "
                "A zero or non-finite denominator is an immediate fail-closed "
                "STOP."
            ),
            "",
            "For each held-out patient-day, calculate exactly:",
            "",
            (
                "1. `within_patient_similarity`: correlation of DayMean(p,d) "
                "with OwnTemplate(p,-d)."
            ),
            (
                "2. `mean_between_patient_similarity`: arithmetic mean of the "
                "34 correlations of DayMean(p,d) with OtherTemplate(q), for "
                "every q not equal to p."
            ),
            (
                "3. `within_minus_between_similarity`: "
                "within_patient_similarity minus "
                "mean_between_patient_similarity."
            ),
            "",
            "## 8. Day-disjoint patient identification",
            "",
            (
                "For each held-out patient-day, compare DayMean(p,d) with "
                "exactly 35 candidate templates. Candidate p uses "
                "OwnTemplate(p,-d); every other candidate q uses "
                "OtherTemplate(q)."
            ),
            "",
            (
                "The predicted patient ID is the candidate with the highest "
                "Pearson correlation. Sort by higher correlation first and, "
                "for an exact tie, lower numeric patient_id first."
            ),
            "",
            (
                "Set identification_correct to true exactly when "
                "predicted_patient_id equals the true patient_id; otherwise "
                "set it to false."
            ),
            "",
            (
                "For each patient, accuracy_p equals correct held-out days "
                "divided by all held-out days for that patient. The primary "
                "identification metric is the arithmetic mean of accuracy_p "
                "across exactly 35 patients."
            ),
            "",
            (
                "Pooled patient-day top-1 accuracy is secondary descriptive "
                "information and equals the total number of correctly "
                "identified held-out patient-days divided by the total number "
                "of held-out patient-days. Random-chance top-1 accuracy is the "
                "fixed reference 1/35 = 0.02857142857142857."
            ),
            "",
            (
                "No binomial test, permutation test, confidence interval, or "
                "hypothesis test is authorized."
            ),
            "",
            "## 9. Frozen subject-fingerprint outcomes",
            "",
            "Primary outcomes are exactly:",
            "",
            (
                "1. `patient_macro_mean_within_patient_similarity`: calculate "
                "each patient's mean within-patient similarity across held-out "
                "days, then average the 35 patient means."
            ),
            (
                "2. `patient_macro_mean_between_patient_similarity`: calculate "
                "each patient's mean between-patient similarity across "
                "held-out days, then average the 35 patient means."
            ),
            (
                "3. `patient_macro_mean_within_minus_between_similarity`: "
                "calculate each patient's mean within-minus-between value "
                "across held-out days, then average the 35 patient means."
            ),
            (
                "4. `patient_macro_top1_identification_accuracy`: arithmetic "
                "mean of the 35 patient-specific held-out-day top-1 accuracies."
            ),
            "",
            (
                "The sole secondary descriptive outcome is "
                "`pooled_patient_day_top1_accuracy`. The sole random reference "
                "is `random_chance_top1_accuracy = 1/35`."
            ),
            "",
            "No inferential statistic is authorized.",
            "",
            "## 10. PCA supporting visualization",
            "",
            (
                "PCA is authorized only as descriptive visualization. The "
                "input matrix has one row per Patient-Day Mean spectrum. "
                "Order rows by ascending patient_id and then ascending "
                "analysis_day, and preserve the governed Raman-axis column "
                "order. "
                "Globally mean-center each of the 940 Raman variables across "
                "patient-day rows, apply no variance scaling or normalization, "
                "and compute deterministic PCA using SVD without target "
                "information."
            ),
            "",
            (
                "Use the thin decomposition X_centered = U diag(S) Vt with "
                "singular values in descending order. PC k scores equal "
                "U[:,k-1] * S[k-1]. An exact singular-value tie affecting PC1 "
                "or PC2 is a fail-closed STOP."
            ),
            "",
            (
                "For each of PC1 and PC2, find the loading position with the "
                "largest absolute magnitude, breaking an exact tie by lower "
                "axis_index. Orient the component so that this pivot loading "
                "is positive, flipping its scores and loading together."
            ),
            "",
            (
                "PC k explained variance ratio equals S[k-1]^2 divided by "
                "the sum of squared singular values across all returned "
                "components. The denominator and every authorized PCA value "
                "must be finite and the denominator strictly positive."
            ),
            "",
            (
                "Only PC1 scores, PC2 scores, PC1 explained variance ratio, "
                "and PC2 explained variance ratio are authorized."
            ),
            "",
            (
                "PCA may not choose features, tune a model, calculate glucose "
                "prediction, define clusters automatically, or support a claim "
                "of statistically significant patient separation."
            ),
            "",
            "## 11. Prohibited analysis",
            "",
            (
                "The later analysis may not access a glucose target, generate "
                "a glucose prediction, recalculate Phase A/B/C/D metrics, fit a "
                "supervised glucose model, or use any machine-learning patient "
                "classifier. Patient identification is permitted only through "
                "the frozen template-correlation procedure."
            ),
            "",
            (
                "SVM, Random Forest, neural networks, LDA, QDA, kNN "
                "classification, UMAP, t-SNE, clustering, feature selection, "
                "VIP, SHAP, permutation importance, biochemical band "
                "assignment, peak detection, and Raman band labeling are "
                "prohibited."
            ),
            "",
            (
                "P-values, confidence intervals, bootstrap, permutation tests, "
                "and hypothesis tests are prohibited. Patient identification "
                "uses only the frozen template-correlation procedure."
            ),
            "",
            "## 12. Interpretation boundary",
            "",
            "Mandatory analysis label:",
            "",
            (
                "\"Descriptive subject-fingerprint analysis using "
                "day-held-out raw Raman spectra.\""
            ),
            "",
            "Allowed conclusion if supported:",
            "",
            (
                "\"Raw Raman spectra retain patient-specific structure across "
                "observed days.\""
            ),
            "",
            "Allowed connection to the leakage study:",
            "",
            (
                "\"This patient-specific structure provides a plausible "
                "mechanism by which same-patient overlap in random "
                "spectrum-level validation could contribute to optimistic "
                "performance.\""
            ),
            "",
            (
                "The results cannot establish causal proof of the Phase A/B "
                "gap, a universal Raman patient biomarker, a disease mechanism, "
                "a glucose-specific Raman signature, external generalizability, "
                "or clinical identification capability."
            ),
            "",
            "## 13. Future numerical-analysis output contract",
            "",
            "A separately audited later implementation may create only:",
            "",
            "1. `subject_fingerprint_patient_day_results.csv`",
            "",
            (
                "Exact schema: `patient_id,analysis_day,n_spectra,"
                "within_patient_similarity,mean_between_patient_similarity,"
                "within_minus_between_similarity,predicted_patient_id,"
                "identification_correct`"
            ),
            "",
            "2. `subject_fingerprint_patient_summary.csv`",
            "",
            (
                "Exact schema: `patient_id,n_observed_days,"
                "mean_within_patient_similarity,"
                "mean_between_patient_similarity,"
                "mean_within_minus_between_similarity,"
                "top1_identification_accuracy`"
            ),
            "",
            "3. `subject_fingerprint_summary.json`",
            "",
            "It must contain only:",
            "",
            "- `status`",
            "- `representation = RAW`",
            "- `number_of_patients`",
            "- `number_of_patient_days`",
            "- `patient_macro_mean_within_patient_similarity`",
            "- `patient_macro_mean_between_patient_similarity`",
            "- `patient_macro_mean_within_minus_between_similarity`",
            "- `patient_macro_top1_identification_accuracy`",
            "- `pooled_patient_day_top1_accuracy`",
            "- `random_chance_top1_accuracy`",
            "- `descriptive_only = true`",
            "- `inferential = false`",
            "- `causal_mechanism_proven = false`",
            "",
            "4. `subject_fingerprint_pca_coordinates.csv`",
            "",
            "Exact schema: `patient_id,analysis_day,n_spectra,PC1,PC2`",
            "",
            "5. `subject_fingerprint_pca_summary.json`",
            "",
            "It must contain only:",
            "",
            "- `PC1_explained_variance_ratio`",
            "- `PC2_explained_variance_ratio`",
            "- `pca_descriptive_only = true`",
            "",
            "6. `subject_fingerprint_analysis_hashes.sha256`",
            "",
            (
                "No numerical-analysis figure is authorized. Publication "
                "figures require a later separately governed step."
            ),
            "",
            "## 14. Protocol-freezer output governance",
            "",
            (
                f"Script 42 creates only `{PROTOCOL_RELATIVE}` and "
                f"`{SIDECAR_RELATIVE}`, refuses overwrite, uses deterministic "
                "UTF-8 LF serialization and binary-safe exclusive staging, "
                "publishes the protocol first, and publishes its sidecar last."
            ),
            "",
            (
                "The sidecar contains exactly the protocol and Script 42. It "
                "excludes itself. Immediately before publication, every pinned "
                "input and Script 42 are re-hashed; any change stops publication."
            ),
            "",
            "## 15. Protocol-freezer activity declaration",
            "",
            f"- Manifest identity/day rows parsed: {OPERATION_COUNTERS['manifest_identity_day_rows_parsed']}",
            f"- Structural inventories completed: {OPERATION_COUNTERS['structural_inventory_completed']}",
            f"- Spectra array values loaded: {OPERATION_COUNTERS['spectra_array_values_loaded']}",
            f"- Raman axis values loaded: {OPERATION_COUNTERS['raman_axis_values_loaded']}",
            f"- Spectral statistics calculated: {OPERATION_COUNTERS['spectral_statistics_calculated']}",
            f"- Fingerprint results calculated: {OPERATION_COUNTERS['fingerprint_results_calculated']}",
            f"- Target values accessed: {OPERATION_COUNTERS['target_values_accessed']}",
            f"- Models fitted: {OPERATION_COUNTERS['models_fitted']}",
            f"- Phase result artifacts accessed: {OPERATION_COUNTERS['phase_result_artifacts_accessed']}",
            "",
            "## 16. Machine-readable contract",
            "",
            "```text",
            "ANALYSIS_NAME=Subject-Fingerprint Analysis in Raman Spectra",
            "ANALYSIS_LABEL=Descriptive subject-fingerprint analysis using day-held-out raw Raman spectra.",
            "REPRESENTATION=RAW",
            "SPECTRUM_COUNT=4341",
            "PATIENT_COUNT=35",
            "RAMAN_VARIABLE_COUNT=940",
            "UNIT=PATIENT_DAY",
            "DAY_MEAN=MEAN_ALL_RAW_SPECTRA_FOR_PATIENT_DAY",
            "OWN_TEMPLATE=MEAN_ALL_RAW_PATIENT_SPECTRA_EXCLUDING_HELD_OUT_DAY",
            "OTHER_TEMPLATE=MEAN_ALL_RAW_PATIENT_SPECTRA_ALL_DAYS",
            "SIMILARITY=PEARSON_PRODUCT_MOMENT_DIRECT_FORMULA",
            "IDENTIFICATION=TEMPLATE_CORRELATION_TOP1",
            "TIE_RULE=HIGHER_CORRELATION_THEN_LOWER_PATIENT_ID",
            "IDENTIFICATION_CORRECT=PREDICTED_PATIENT_ID_EQUALS_TRUE_PATIENT_ID",
            "PRIMARY_IDENTIFICATION=PATIENT_MACRO_TOP1_ACCURACY",
            "SECONDARY_IDENTIFICATION=POOLED_PATIENT_DAY_TOP1_ACCURACY",
            "POOLED_TOP1=TOTAL_CORRECT_PATIENT_DAYS_DIV_TOTAL_PATIENT_DAYS",
            "RANDOM_CHANCE_TOP1=0.02857142857142857",
            "PCA_INPUT=PATIENT_DAY_MEANS",
            "PCA_ROW_ORDER=PATIENT_ID_ASC_THEN_ANALYSIS_DAY_ASC",
            "PCA_CENTERING=GLOBAL_FEATURE_MEAN_CENTER_ONLY",
            "PCA_SCALING=NONE",
            "PCA_METHOD=DETERMINISTIC_SVD",
            "PCA_COMPONENT_ORDER=SINGULAR_VALUE_DESC",
            "PCA_TIE_POLICY=STOP_IF_EXACT_TIE_AFFECTS_PC1_OR_PC2",
            "PCA_SIGN=PIVOT_MAX_ABS_LOADING_LOWER_AXIS_TIE_PIVOT_POSITIVE",
            "PCA_EVR=SINGULAR_VALUE_SQUARED_DIV_SUM_ALL_SINGULAR_VALUES_SQUARED",
            "PCA_OUTPUTS=PC1_PC2_AND_EXPLAINED_VARIANCE_RATIOS",
            "DESCRIPTIVE_ONLY=true",
            "INFERENTIAL=false",
            "CAUSAL_MECHANISM_PROVEN=false",
            f"TOTAL_PATIENT_DAYS={inventory.total_patient_day_count}",
            f"MIN_DISTINCT_DAYS={inventory.minimum_distinct_day_count}",
            f"MAX_DISTINCT_DAYS={inventory.maximum_distinct_day_count}",
            f"MEDIAN_DISTINCT_DAYS={inventory.median_distinct_day_count}",
            f"MANIFEST_SHA256={observed_hashes[MANIFEST_RELATIVE]}",
            f"SPECTRA_SHA256={observed_hashes[SPECTRA_RELATIVE]}",
            f"RAMAN_AXIS_SHA256={observed_hashes[RAMAN_AXIS_RELATIVE]}",
            f"SCRIPT_42_SHA256={script_hash}",
            "SPECTRAL_STATISTICS_DURING_FREEZE=0",
            "FINGERPRINT_RESULTS_DURING_FREEZE=0",
            "TARGET_ACCESS_DURING_FREEZE=0",
            "MODELS_FITTED_DURING_FREEZE=0",
            "```",
            "",
        ]
    )
    return lines


def canonical_protocol_bytes(
    inventory: StructuralInventory,
    observed_hashes: dict[str, str],
    script_hash: str,
) -> bytes:
    lines = build_protocol_lines(inventory, observed_hashes, script_hash)
    text = "\n".join(lines)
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
        raise FreezeError("A pinned input changed during protocol freezing.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if sha256_file(script_path) != initially_authenticated_script_hash:
        raise FreezeError("Script 42 changed during protocol freezing.")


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
        raise FreezeError("Script 42 execution path is not authoritative.")

    require_outputs_absent(root)
    observed_hashes = verify_input_hashes(root)
    script_hash = validate_script_source(script_path)
    inventory = audit_identity_day_manifest(root)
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
        relative: sha256_bytes(content)
        for relative, content in contents.items()
    }
    return script_hash, output_hashes


def print_inert_summary() -> None:
    print("SUBJECT-FINGERPRINT ANALYSIS PROTOCOL FREEZER")
    print("")
    print("Status: INERT")
    print("Explicit --freeze supplied: False")
    print("Protocol outputs created: False")
    print("Spectral statistics calculated: 0")
    print("Target values accessed: 0")
    print("Phase A/B/C/D result access: 0")
    print("STOP.")


def print_success_summary(
    script_hash: str,
    output_hashes: dict[str, str],
) -> None:
    print("SUBJECT-FINGERPRINT ANALYSIS PROTOCOL FREEZER")
    print("")
    print("Status: PASS")
    print("Spectral statistics calculated: 0")
    print("Fingerprint results calculated: 0")
    print("Target values accessed: 0")
    print("Phase A/B/C/D result access: 0")
    print(f"Script 42 SHA-256: {script_hash}")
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
        print("SUBJECT-FINGERPRINT ANALYSIS PROTOCOL FREEZER")
        print("")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print("Spectral statistics calculated: 0")
        print("Target values accessed: 0")
        print("Phase A/B/C/D result access: 0")
        print("STOP.")
        return 1
    print_success_summary(script_hash, output_hashes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
