"""Run the governed repeated patient-overlap leakage-severity analysis.

This source is inert unless ``--analyze`` is explicitly supplied.  The
authorized path authenticates every frozen authority, generates and validates
all 400 target-free fit designs, and only then imports the remaining scientific
libraries and loads the spectra array.

Training target tokens are converted separately for each fit.  Test target
tokens are converted only after the corresponding prediction batch has been
generated and validated.  No Phase A/B prediction or final-metric artifact is
an input, and no inferential statistic is authorized.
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
import stat
import sys
import uuid
import warnings
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any


PROJECT_ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
ANALYSIS_LABEL = (
    "Repeated controlled patient-overlap leakage-severity analysis using a "
    "fixed probe model; supporting descriptive analysis, not a replacement "
    "for the frozen Phase A or Phase B evaluations."
)

SCRIPT_RELATIVE = "08_code/45_run_leakage_severity_analysis.py"
PROTOCOL_RELATIVE = "02_audit/leakage_severity_analysis_protocol.md"
PROTOCOL_SIDECAR_RELATIVE = (
    "02_audit/leakage_severity_analysis_protocol_hashes.sha256"
)
SCRIPT_44_RELATIVE = "08_code/44_freeze_leakage_severity_protocol.py"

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

OUTPUT_DIRECTORY_RELATIVE = "06_diagnostics/leakage_severity_analysis"
FIT_DESIGN_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/leakage_severity_fit_design.csv"
)
PATIENT_METRICS_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/leakage_severity_patient_metrics.csv"
)
REPEAT_SUMMARY_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/leakage_severity_repeat_summary.csv"
)
ACROSS_REPEAT_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/leakage_severity_across_repeat_summary.csv"
)
SUMMARY_JSON_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/leakage_severity_summary.json"
)
HASH_SIDECAR_OUTPUT_RELATIVE = (
    OUTPUT_DIRECTORY_RELATIVE + "/leakage_severity_analysis_hashes.sha256"
)

RESULT_OUTPUT_RELATIVES = (
    FIT_DESIGN_OUTPUT_RELATIVE,
    PATIENT_METRICS_OUTPUT_RELATIVE,
    REPEAT_SUMMARY_OUTPUT_RELATIVE,
    ACROSS_REPEAT_OUTPUT_RELATIVE,
    SUMMARY_JSON_OUTPUT_RELATIVE,
)
AUTHORIZED_OUTPUT_RELATIVES = RESULT_OUTPUT_RELATIVES + (
    HASH_SIDECAR_OUTPUT_RELATIVE,
)
HASH_SIDECAR_MEMBER_RELATIVES = RESULT_OUTPUT_RELATIVES + (
    SCRIPT_RELATIVE,
    PROTOCOL_RELATIVE,
    PROTOCOL_SIDECAR_RELATIVE,
)

EXPECTED_PROTOCOL_HASH = (
    "c033606244721c8af9a4e4393f79787a59ddd60ec03a6d309c9ed4719680f444"
)
EXPECTED_PROTOCOL_SIDECAR_HASH = (
    "5400751341943387e1f704cca62117e58311902e8a7cbaec2423b1ccd6f1597c"
)
EXPECTED_SCRIPT_44_HASH = (
    "16ce38f6d1e080cc9e4c1c734dc6b95eca82569376721e7c1ef7a8d3646b4295"
)

FROZEN_ANALYSIS_AUTHORITY_HASHES = {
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

EXPECTED_AUTHORITY_HASHES = {
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    PROTOCOL_SIDECAR_RELATIVE: EXPECTED_PROTOCOL_SIDECAR_HASH,
    SCRIPT_44_RELATIVE: EXPECTED_SCRIPT_44_HASH,
    **FROZEN_ANALYSIS_AUTHORITY_HASHES,
}
EXPECTED_PROTOCOL_SIDECAR_MEMBERS = {
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    SCRIPT_44_RELATIVE: EXPECTED_SCRIPT_44_HASH,
}

EXPECTED_SPECTRUM_COUNT = 4341
EXPECTED_PATIENT_COUNT = 35
EXPECTED_RAMAN_VARIABLE_COUNT = 940
EXPECTED_PATIENT_IDS = tuple(range(1, EXPECTED_PATIENT_COUNT + 1))
REPEAT_SEEDS = tuple(range(20260804, 20260814))
SEVERITY_LEVELS = tuple(range(8))
EXPECTED_OUTER_FOLDS_PER_REPEAT = 5
EXPECTED_DEVELOPMENT_PATIENTS = 28
EXPECTED_TEST_PATIENTS = 7
EXPECTED_OUTER_FOLD_COUNT = 50
EXPECTED_FIT_DESIGN_COUNT = 400
EXPECTED_PATIENT_METRIC_ROWS = 2800
EXPECTED_REPEAT_SUMMARY_ROWS = 80
EXPECTED_ACROSS_REPEAT_ROWS = 8

FIXED_CANDIDATE_ID = "PP02_SG15P1_SNV_MC__RIDGE_A0001"
FIXED_PIPELINE_ID = "PP02_SG15P1_SNV_MC"
FIXED_MODEL_ID = "RIDGE_A0001"

REQUIRED_MANIFEST_PREFIX = (
    b"spectrum_id",
    b"source_row",
    b"patient_id",
    b"analysis_day",
)
METADATA_SCHEMA = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "glucose_mmol_L",
    "collection_depth_um",
    "skin_thickness_um",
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

FIT_DESIGN_SCHEMA = (
    "repeat_seed",
    "outer_fold",
    "severity_k",
    "overlap_fraction",
    "n_development_patients",
    "n_test_patients",
    "n_overlapped_test_patients",
    "n_original_development_spectra",
    "n_leakage_training_spectra",
    "n_retained_development_spectra",
    "n_training_spectra",
    "n_test_spectra",
    "sample_overlap_count",
    "same_day_overlap_count",
    "overlapped_patient_ids",
)
PATIENT_METRICS_SCHEMA = (
    "repeat_seed",
    "severity_k",
    "patient_id",
    "n_test_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
REPEAT_SUMMARY_SCHEMA = (
    "repeat_seed",
    "severity_k",
    "overlap_fraction",
    "pb_mae_mmol_L",
    "pb_rmse_mmol_L",
    "mean_patient_bias_mmol_L",
    "pooled_mae_mmol_L",
    "pooled_rmse_mmol_L",
    "delta_pb_mae_vs_k0_mmol_L",
    "delta_pb_rmse_vs_k0_mmol_L",
)
ACROSS_REPEAT_SCHEMA = (
    "severity_k",
    "overlap_fraction",
    "n_repeats",
    "mean_pb_mae_mmol_L",
    "sd_pb_mae_mmol_L",
    "min_pb_mae_mmol_L",
    "max_pb_mae_mmol_L",
    "mean_pb_rmse_mmol_L",
    "sd_pb_rmse_mmol_L",
    "min_pb_rmse_mmol_L",
    "max_pb_rmse_mmol_L",
    "mean_delta_pb_mae_vs_k0_mmol_L",
    "mean_delta_pb_rmse_vs_k0_mmol_L",
)
SUMMARY_JSON_KEYS = (
    "status",
    "analysis_label",
    "supporting_analysis",
    "replaces_phase_a",
    "replaces_phase_b",
    "redefines_frozen_ab_gap",
    "fixed_probe_model",
    "inferential",
    "protocol_sha256",
    "protocol_sidecar_sha256",
    "script_44_sha256",
    "script_45_sha256",
    "frozen_analysis_authority_hashes",
    "cohort_dimensions",
    "repeat_seeds",
    "severity_levels",
    "fixed_candidate_definition",
    "operation_counters",
    "repeat_severity_summaries",
    "across_repeat_summaries",
)

OPERATION_COUNTERS = {
    "authority_files_authenticated": 0,
    "protocol_sidecar_members_validated": 0,
    "manifest_identity_day_rows_parsed": 0,
    "registry_rows_validated": 0,
    "phase_b_selected_candidate_ids_validated": 0,
    "target_free_outer_folds_generated": 0,
    "target_free_fit_designs_generated": 0,
    "metadata_identity_rows_validated": 0,
    "spectra_arrays_loaded": 0,
    "preprocessing_fits": 0,
    "scaler_fits": 0,
    "ridge_fits": 0,
    "prediction_batches_generated": 0,
    "prediction_values_generated": 0,
    "training_target_batches_accessed": 0,
    "training_target_values_accessed": 0,
    "test_target_batches_accessed_after_prediction": 0,
    "test_target_values_accessed_after_prediction": 0,
    "test_target_batches_accessed_before_prediction": 0,
    "patient_metric_rows_calculated": 0,
    "repeat_summary_rows_calculated": 0,
    "across_repeat_summary_rows_calculated": 0,
    "candidate_selections_performed": 0,
    "inner_cv_partitions_generated": 0,
    "phase_a_b_prediction_values_accessed": 0,
    "inferential_statistics_calculated": 0,
}


class AnalysisError(RuntimeError):
    """A fail-closed leakage-severity analysis error."""


@dataclass(frozen=True)
class ManifestRecord:
    spectrum_id: str
    source_row: int
    patient_id: int
    analysis_day: int


@dataclass(frozen=True)
class MetadataRecord:
    spectrum_id: str
    source_row: int
    patient_id: int
    analysis_day: int
    target_token: bytes


@dataclass(frozen=True)
class FitDesign:
    repeat_seed: int
    outer_fold: int
    severity_k: int
    development_patient_ids: tuple[int, ...]
    test_patient_ids: tuple[int, ...]
    overlapped_patient_ids: tuple[int, ...]
    original_development_rows: tuple[int, ...]
    retained_development_rows: tuple[int, ...]
    leakage_training_rows: tuple[int, ...]
    training_rows: tuple[int, ...]
    test_rows: tuple[int, ...]
    sample_overlap_count: int
    same_day_overlap_count: int


@dataclass(frozen=True)
class ExpectedCounterTotals:
    training_target_values: int
    test_target_values: int


@dataclass(frozen=True)
class PreprocessingState:
    feature_mean: Any


@dataclass(frozen=True)
class PredictionBatch:
    repeat_seed: int
    outer_fold: int
    severity_k: int
    source_rows: tuple[int, ...]
    predictions: Any


@dataclass(frozen=True)
class PredictionRecord:
    repeat_seed: int
    outer_fold: int
    severity_k: int
    source_row: int
    patient_id: int
    prediction: Any
    reference: Any


@dataclass(frozen=True)
class PatientMetric:
    repeat_seed: int
    severity_k: int
    patient_id: int
    n_test_spectra: int
    mae: Any
    mse: Any
    rmse: Any
    bias: Any


@dataclass(frozen=True)
class RepeatSummary:
    repeat_seed: int
    severity_k: int
    pb_mae: Any
    pb_rmse: Any
    mean_patient_bias: Any
    pooled_mae: Any
    pooled_rmse: Any
    delta_pb_mae_vs_k0: Any
    delta_pb_rmse_vs_k0: Any


@dataclass(frozen=True)
class AcrossRepeatSummary:
    severity_k: int
    n_repeats: int
    mean_pb_mae: Any
    sd_pb_mae: Any
    min_pb_mae: Any
    max_pb_mae: Any
    mean_pb_rmse: Any
    sd_pb_rmse: Any
    min_pb_rmse: Any
    max_pb_rmse: Any
    mean_delta_pb_mae_vs_k0: Any
    mean_delta_pb_rmse_vs_k0: Any


@dataclass(frozen=True)
class AnalysisProducts:
    designs: tuple[FitDesign, ...]
    patient_metrics: tuple[PatientMetric, ...]
    repeat_summaries: tuple[RepeatSummary, ...]
    across_repeat_summaries: tuple[AcrossRepeatSummary, ...]
    expected_counter_totals: ExpectedCounterTotals


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the governed Repeated Controlled Patient-Overlap "
            "Leakage-Severity Analysis."
        ),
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


def validate_authority_membership() -> None:
    underlying_expected = {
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
    all_expected = underlying_expected | {
        PROTOCOL_RELATIVE,
        PROTOCOL_SIDECAR_RELATIVE,
        SCRIPT_44_RELATIVE,
    }
    if (
        set(FROZEN_ANALYSIS_AUTHORITY_HASHES) != underlying_expected
        or len(FROZEN_ANALYSIS_AUTHORITY_HASHES) != 14
        or set(EXPECTED_AUTHORITY_HASHES) != all_expected
        or len(EXPECTED_AUTHORITY_HASHES) != 17
    ):
        raise AnalysisError("Frozen authority membership changed.")
    prohibited_fragments = (
        "outer_predictions",
        "candidate_ranking",
        "inner_candidate_summary",
        "final_evaluation/results",
        "participant_disjoint_nested_cv_phase_a",
        "phase_c_patient_specific_temporal",
        "06_diagnostics/phase_d",
    )
    if any(
        fragment in relative.lower()
        for relative in EXPECTED_AUTHORITY_HASHES
        for fragment in prohibited_fragments
    ):
        raise AnalysisError("A prohibited prediction/result authority was added.")


def authenticate_authorities(root: Path) -> dict[str, str]:
    validate_authority_membership()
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
    expected_sidecar = canonical_hash_sidecar_bytes(
        EXPECTED_PROTOCOL_SIDECAR_MEMBERS,
        {PROTOCOL_RELATIVE, SCRIPT_44_RELATIVE},
    )
    if sidecar_path.read_bytes() != expected_sidecar:
        raise AnalysisError("Frozen protocol sidecar bytes or membership changed.")
    return observed


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise AnalysisError("Script 45 source is not valid Python.") from exc

    prohibited_import_roots = {"numpy", "pandas", "scipy", "sklearn"}
    dynamic_modules: list[str] = []
    numpy_load_calls = 0
    kfold_calls = 0
    savgol_calls = 0
    scaler_calls = 0
    ridge_calls = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name.split(".")[0] in prohibited_import_roots
                for alias in node.names
            ):
                raise AnalysisError("A top-level scientific import exists.")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".")[0]
            if root in prohibited_import_roots:
                raise AnalysisError("A top-level scientific import exists.")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if (
                node.func.attr == "import_module"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "importlib"
            ):
                if (
                    len(node.args) != 1
                    or not isinstance(node.args[0], ast.Constant)
                    or not isinstance(node.args[0].value, str)
                ):
                    raise AnalysisError("Unexpected dynamic import syntax.")
                dynamic_modules.append(node.args[0].value)
            elif (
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
            elif node.func.attr == "KFold":
                kfold_calls += 1
            elif node.func.attr == "savgol_filter":
                savgol_calls += 1
            elif node.func.attr == "StandardScaler":
                scaler_calls += 1
            elif node.func.attr == "Ridge":
                ridge_calls += 1

    expected_dynamic_modules = [
        "sklearn.model_selection",
        "numpy",
        "scipy.signal",
        "sklearn.preprocessing",
        "sklearn.linear_model",
    ]
    if dynamic_modules != expected_dynamic_modules:
        raise AnalysisError("Scientific lazy-import order or membership changed.")
    if (numpy_load_calls, kfold_calls, savgol_calls, scaler_calls, ridge_calls) != (
        1,
        1,
        1,
        1,
        1,
    ):
        raise AnalysisError("Scientific execution surface changed.")

    source_text = raw.decode("utf-8")
    required_fragments = (
        "if not arguments.analyze:",
        'f"{repeat_seed}|probe_day|{patient_id}|{analysis_day}"',
        'f"{repeat_seed}|outer_fold_{outer_fold}|overlap_patient|{patient_id}"',
        'f"{repeat_seed}|outer_fold_{outer_fold}|development_row|{spectrum_id}"',
        "getattr(os, \"O_BINARY\", 0)",
        "AUTHORIZED_OUTPUT_RELATIVES = RESULT_OUTPUT_RELATIVES + (",
        "HASH_SIDECAR_MEMBER_RELATIVES = RESULT_OUTPUT_RELATIVES + (",
    )
    if any(fragment not in source_text for fragment in required_fragments):
        raise AnalysisError("A required governed source contract is missing.")
    forbidden_source_fragments = (
        "outer_predictions_" + "unreferenced",
        "phase_b_final_" + "metrics",
        "phase_a_headline_" + "metrics",
        "GridSearch" + "CV",
        "RandomizedSearch" + "CV",
        "cross_val_" + "score",
        "boot" + "strap",
        "permutation_" + "test",
        "scipy." + "stats",
    )
    if any(fragment in source_text for fragment in forbidden_source_fragments):
        raise AnalysisError("An unauthorized result or inferential surface exists.")
    return sha256_bytes(raw)


def require_output_location_absent(root: Path) -> None:
    output_directory = root.joinpath(
        *validate_relative_path(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    if path_lexists(output_directory):
        raise AnalysisError("Governed output directory already exists.")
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
        raise AnalysisError(f"{label} is not a canonical integer.")
    try:
        text = token.decode("ascii")
        value = int(text)
    except (UnicodeDecodeError, ValueError) as exc:
        raise AnalysisError(f"{label} is not a valid integer.") from exc
    if str(value) != text or (positive and value <= 0):
        raise AnalysisError(f"{label} is outside its valid integer domain.")
    return value


def parse_ascii_identity(token: bytes, *, label: str) -> str:
    if (
        not token
        or token != token.strip()
        or any(value < 33 or value > 126 for value in token)
    ):
        raise AnalysisError(f"Invalid {label}.")
    try:
        return token.decode("ascii")
    except UnicodeDecodeError as exc:
        raise AnalysisError(f"Non-ASCII {label}.") from exc


def parse_manifest_identity_day_prefix(root: Path) -> tuple[ManifestRecord, ...]:
    path = require_regular_file(root, MANIFEST_RELATIVE)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_AUTHORITY_HASHES[MANIFEST_RELATIVE]:
        raise AnalysisError("Manifest changed before target-free parsing.")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AnalysisError("Manifest must use canonical LF termination.")
    lines = raw[:-1].split(b"\n")
    if len(lines) != EXPECTED_SPECTRUM_COUNT + 1:
        raise AnalysisError("Manifest row count changed.")
    header_parts = lines[0].split(b",", 4)
    if len(header_parts) != 5 or tuple(header_parts[:4]) != REQUIRED_MANIFEST_PREFIX:
        raise AnalysisError("Manifest identity/day prefix schema changed.")

    records: list[ManifestRecord] = []
    spectrum_ids: set[str] = set()
    source_rows: set[int] = set()
    patient_ids: set[int] = set()
    patient_days = {patient_id: set() for patient_id in EXPECTED_PATIENT_IDS}
    analysis_day_zero_observed = False
    for row_number, line in enumerate(lines[1:], start=1):
        parts = line.split(b",", 4)
        if len(parts) != 5:
            raise AnalysisError(f"Malformed manifest row {row_number}.")
        spectrum_id = parse_ascii_identity(
            parts[0], label=f"spectrum_id at manifest row {row_number}"
        )
        source_row = parse_canonical_integer(
            parts[1],
            label=f"source_row at manifest row {row_number}",
            positive=False,
        )
        patient_id = parse_canonical_integer(
            parts[2],
            label=f"patient_id at manifest row {row_number}",
            positive=True,
        )
        analysis_day = parse_canonical_integer(
            parts[3],
            label=f"analysis_day at manifest row {row_number}",
            positive=False,
        )
        if spectrum_id in spectrum_ids or source_row in source_rows:
            raise AnalysisError("Manifest spectrum identities are not unique.")
        if patient_id not in patient_days:
            raise AnalysisError("Manifest patient cohort differs from 1 through 35.")
        spectrum_ids.add(spectrum_id)
        source_rows.add(source_row)
        patient_ids.add(patient_id)
        patient_days[patient_id].add(analysis_day)
        analysis_day_zero_observed |= analysis_day == 0
        records.append(
            ManifestRecord(spectrum_id, source_row, patient_id, analysis_day)
        )

    if len(spectrum_ids) != EXPECTED_SPECTRUM_COUNT:
        raise AnalysisError("Unique spectrum_id count changed.")
    if source_rows != set(range(EXPECTED_SPECTRUM_COUNT)):
        raise AnalysisError("source_row does not exactly cover 0 through 4340.")
    if patient_ids != set(EXPECTED_PATIENT_IDS):
        raise AnalysisError("Patient IDs do not exactly cover 1 through 35.")
    if not analysis_day_zero_observed:
        raise AnalysisError("The governed analysis_day zero label disappeared.")
    if any(len(days) < 2 for days in patient_days.values()):
        raise AnalysisError("A patient lacks non-empty probe/reserve day capacity.")

    ordered = tuple(sorted(records, key=lambda item: item.source_row))
    if tuple(item.source_row for item in ordered) != tuple(
        range(EXPECTED_SPECTRUM_COUNT)
    ):
        raise AnalysisError("Manifest source-row ordering failed.")
    OPERATION_COUNTERS["manifest_identity_day_rows_parsed"] = len(ordered)
    return ordered


def read_registry_rows(root: Path, relative: str) -> list[dict[str, str]]:
    path = require_regular_file(root, relative)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_AUTHORITY_HASHES[relative]:
        raise AnalysisError(f"Registry changed before parsing: {relative}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AnalysisError(f"Registry is not UTF-8: {relative}") from exc
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise AnalysisError(f"Registry header is invalid: {relative}")
    rows = list(reader)
    if not rows or any(None in row or None in row.values() for row in rows):
        raise AnalysisError(f"Registry rows are malformed: {relative}")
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
        raise AnalysisError(f"Expected one registry row for {identity_value}.")
    row = matches[0]
    for field, expected in expected_fields.items():
        if row.get(field) != expected:
            raise AnalysisError(
                f"Frozen registry mismatch for {identity_value}: {field}"
            )


def validate_fixed_candidate_authorities(root: Path) -> None:
    require_registry_row(
        read_registry_rows(root, PREPROCESSING_REGISTRY_RELATIVE),
        identity_field="pipeline_id",
        identity_value=FIXED_PIPELINE_ID,
        expected_fields=EXPECTED_PREPROCESSING_ROW,
    )
    OPERATION_COUNTERS["registry_rows_validated"] += 1
    require_registry_row(
        read_registry_rows(root, MODEL_REGISTRY_RELATIVE),
        identity_field="model_config_id",
        identity_value=FIXED_MODEL_ID,
        expected_fields=EXPECTED_MODEL_ROW,
    )
    OPERATION_COUNTERS["registry_rows_validated"] += 1
    require_registry_row(
        read_registry_rows(root, JOINT_REGISTRY_RELATIVE),
        identity_field="joint_candidate_id",
        identity_value=FIXED_CANDIDATE_ID,
        expected_fields=EXPECTED_JOINT_ROW,
    )
    OPERATION_COUNTERS["registry_rows_validated"] += 1

    key = b'"selected_joint_candidate_id"'
    expected_line = (
        b'"selected_joint_candidate_id": "'
        + FIXED_CANDIDATE_ID.encode("ascii")
        + b'",'
    )
    for relative in SELECTION_RELATIVES:
        path = require_regular_file(root, relative)
        raw = path.read_bytes()
        if sha256_bytes(raw) != EXPECTED_AUTHORITY_HASHES[relative]:
            raise AnalysisError(f"Selection record changed: {relative}")
        matching_lines = [line.strip() for line in raw.splitlines() if key in line]
        if matching_lines != [expected_line]:
            raise AnalysisError(f"Phase B common-winner mismatch: {relative}")
        OPERATION_COUNTERS["phase_b_selected_candidate_ids_validated"] += 1


def sha256_rank(preimage: str) -> str:
    return hashlib.sha256(preimage.encode("utf-8")).hexdigest()


def generate_target_free_designs(
    records: tuple[ManifestRecord, ...],
    model_selection: Any,
) -> tuple[FitDesign, ...]:
    if REPEAT_SEEDS != tuple(range(20260804, 20260814)):
        raise AnalysisError("Repeat-seed contract changed.")
    if SEVERITY_LEVELS != tuple(range(8)):
        raise AnalysisError("Severity-level contract changed.")

    record_by_row = {record.source_row: record for record in records}
    records_by_patient = {
        patient_id: tuple(
            record for record in records if record.patient_id == patient_id
        )
        for patient_id in EXPECTED_PATIENT_IDS
    }
    if any(not patient_records for patient_records in records_by_patient.values()):
        raise AnalysisError("A patient has no manifest records.")

    designs: list[FitDesign] = []
    completed_outer_folds = 0
    patient_vector = list(EXPECTED_PATIENT_IDS)
    for repeat_seed in REPEAT_SEEDS:
        splitter = model_selection.KFold(
            n_splits=5,
            shuffle=True,
            random_state=repeat_seed,
        )
        test_appearance_count = {
            patient_id: 0 for patient_id in EXPECTED_PATIENT_IDS
        }
        repeat_fold_count = 0
        for outer_fold, (development_indices, test_indices) in enumerate(
            splitter.split(patient_vector),
            start=1,
        ):
            repeat_fold_count += 1
            completed_outer_folds += 1
            development_patient_ids = tuple(
                sorted(patient_vector[int(index)] for index in development_indices)
            )
            test_patient_ids = tuple(
                sorted(patient_vector[int(index)] for index in test_indices)
            )
            if (
                len(development_patient_ids) != EXPECTED_DEVELOPMENT_PATIENTS
                or len(test_patient_ids) != EXPECTED_TEST_PATIENTS
                or set(development_patient_ids) & set(test_patient_ids)
                or set(development_patient_ids) | set(test_patient_ids)
                != set(EXPECTED_PATIENT_IDS)
            ):
                raise AnalysisError("Patient-level outer-fold contract failed.")
            for patient_id in test_patient_ids:
                test_appearance_count[patient_id] += 1

            probe_days: dict[int, frozenset[int]] = {}
            reserve_days: dict[int, frozenset[int]] = {}
            for patient_id in test_patient_ids:
                observed_days = sorted(
                    {record.analysis_day for record in records_by_patient[patient_id]}
                )
                ranked_days = sorted(
                    observed_days,
                    key=lambda analysis_day: (
                        sha256_rank(
                            f"{repeat_seed}|probe_day|{patient_id}|{analysis_day}"
                        ),
                        analysis_day,
                    ),
                )
                probe_day_count = (len(observed_days) + 1) // 2
                probe = frozenset(ranked_days[:probe_day_count])
                reserve = frozenset(ranked_days[probe_day_count:])
                if not probe or not reserve or probe & reserve:
                    raise AnalysisError("Probe/reserve day split failed.")
                if probe | reserve != set(observed_days):
                    raise AnalysisError("Probe/reserve day coverage failed.")
                probe_days[patient_id] = probe
                reserve_days[patient_id] = reserve

            test_rows = tuple(
                sorted(
                    record.source_row
                    for patient_id in test_patient_ids
                    for record in records_by_patient[patient_id]
                    if record.analysis_day in probe_days[patient_id]
                )
            )
            if not test_rows or len(test_rows) != len(set(test_rows)):
                raise AnalysisError("Probe/test spectrum identities are invalid.")

            original_development_rows = tuple(
                sorted(
                    record.source_row
                    for patient_id in development_patient_ids
                    for record in records_by_patient[patient_id]
                )
            )
            ranked_development_rows = tuple(
                sorted(
                    original_development_rows,
                    key=lambda source_row: (
                        sha256_rank(
                            f"{repeat_seed}|outer_fold_{outer_fold}|development_row|"
                            f"{record_by_row[source_row].spectrum_id}"
                        ),
                        source_row,
                    ),
                )
            )
            ranked_test_patients = tuple(
                sorted(
                    test_patient_ids,
                    key=lambda patient_id: (
                        sha256_rank(
                            f"{repeat_seed}|outer_fold_{outer_fold}|overlap_patient|"
                            f"{patient_id}"
                        ),
                        patient_id,
                    ),
                )
            )

            previous_retained = set(original_development_rows)
            previous_leaked: set[int] = set()
            previous_n_leak = -1
            for severity_k in SEVERITY_LEVELS:
                overlapped_patient_ids = ranked_test_patients[:severity_k]
                leakage_training_rows = tuple(
                    sorted(
                        record.source_row
                        for patient_id in overlapped_patient_ids
                        for record in records_by_patient[patient_id]
                        if record.analysis_day in reserve_days[patient_id]
                    )
                )
                n_dev = len(original_development_rows)
                n_leak = len(leakage_training_rows)
                if n_leak >= n_dev or n_leak <= previous_n_leak:
                    raise AnalysisError("Leakage-row count contract failed.")
                retain_count = n_dev - n_leak
                retained_development_rows = ranked_development_rows[:retain_count]
                training_rows = tuple(
                    sorted(retained_development_rows + leakage_training_rows)
                )

                training_set = set(training_rows)
                test_set = set(test_rows)
                retained_set = set(retained_development_rows)
                leaked_set = set(overlapped_patient_ids)
                sample_overlap_count = len(training_set & test_set)
                training_day_pairs = {
                    (
                        record_by_row[source_row].patient_id,
                        record_by_row[source_row].analysis_day,
                    )
                    for source_row in training_rows
                }
                test_day_pairs = {
                    (
                        record_by_row[source_row].patient_id,
                        record_by_row[source_row].analysis_day,
                    )
                    for source_row in test_rows
                }
                same_day_overlap_count = len(training_day_pairs & test_day_pairs)
                actual_overlapped_patients = {
                    record_by_row[source_row].patient_id for source_row in training_rows
                } & set(test_patient_ids)
                retained_development_patients = {
                    record_by_row[source_row].patient_id
                    for source_row in retained_development_rows
                }

                if (
                    len(training_rows) != n_dev
                    or len(training_rows) != len(training_set)
                    or sample_overlap_count != 0
                    or same_day_overlap_count != 0
                    or actual_overlapped_patients != leaked_set
                    or len(actual_overlapped_patients) != severity_k
                    or retained_development_patients != set(development_patient_ids)
                    or not retained_set <= previous_retained
                    or not previous_leaked <= leaked_set
                    or len(overlapped_patient_ids) != severity_k
                ):
                    raise AnalysisError("Constant-size severity design failed.")
                for source_row in leakage_training_rows:
                    record = record_by_row[source_row]
                    if (
                        record.patient_id not in leaked_set
                        or record.analysis_day not in reserve_days[record.patient_id]
                    ):
                        raise AnalysisError("Unauthorized leakage spectrum admitted.")
                for source_row in test_rows:
                    record = record_by_row[source_row]
                    if record.analysis_day not in probe_days[record.patient_id]:
                        raise AnalysisError("Non-probe spectrum entered test.")

                designs.append(
                    FitDesign(
                        repeat_seed=repeat_seed,
                        outer_fold=outer_fold,
                        severity_k=severity_k,
                        development_patient_ids=development_patient_ids,
                        test_patient_ids=test_patient_ids,
                        overlapped_patient_ids=overlapped_patient_ids,
                        original_development_rows=original_development_rows,
                        retained_development_rows=retained_development_rows,
                        leakage_training_rows=leakage_training_rows,
                        training_rows=training_rows,
                        test_rows=test_rows,
                        sample_overlap_count=sample_overlap_count,
                        same_day_overlap_count=same_day_overlap_count,
                    )
                )
                previous_retained = retained_set
                previous_leaked = leaked_set
                previous_n_leak = n_leak

            fold_designs = designs[-len(SEVERITY_LEVELS):]
            if any(item.test_rows != test_rows for item in fold_designs):
                raise AnalysisError("Test identities changed across severity.")

        if repeat_fold_count != EXPECTED_OUTER_FOLDS_PER_REPEAT:
            raise AnalysisError("Outer-fold count changed within a repeat.")
        if any(count != 1 for count in test_appearance_count.values()):
            raise AnalysisError("A patient was not test exactly once in a repeat.")

    ordered = tuple(designs)
    expected_keys = tuple(
        (repeat_seed, outer_fold, severity_k)
        for repeat_seed in REPEAT_SEEDS
        for outer_fold in range(1, EXPECTED_OUTER_FOLDS_PER_REPEAT + 1)
        for severity_k in SEVERITY_LEVELS
    )
    observed_keys = tuple(
        (item.repeat_seed, item.outer_fold, item.severity_k) for item in ordered
    )
    if (
        len(ordered) != EXPECTED_FIT_DESIGN_COUNT
        or observed_keys != expected_keys
        or completed_outer_folds != EXPECTED_OUTER_FOLD_COUNT
    ):
        raise AnalysisError("Target-free fit-design inventory changed.")
    OPERATION_COUNTERS["target_free_outer_folds_generated"] = completed_outer_folds
    OPERATION_COUNTERS["target_free_fit_designs_generated"] = len(ordered)
    return ordered


def expected_counter_totals(
    designs: tuple[FitDesign, ...],
) -> ExpectedCounterTotals:
    if len(designs) != EXPECTED_FIT_DESIGN_COUNT:
        raise AnalysisError("Cannot derive counters from incomplete designs.")
    return ExpectedCounterTotals(
        training_target_values=sum(len(item.training_rows) for item in designs),
        test_target_values=sum(len(item.test_rows) for item in designs),
    )


def validate_prefit_operation_boundary() -> None:
    expected = {
        "authority_files_authenticated": len(EXPECTED_AUTHORITY_HASHES),
        "protocol_sidecar_members_validated": 2,
        "manifest_identity_day_rows_parsed": EXPECTED_SPECTRUM_COUNT,
        "registry_rows_validated": 3,
        "phase_b_selected_candidate_ids_validated": 5,
        "target_free_outer_folds_generated": EXPECTED_OUTER_FOLD_COUNT,
        "target_free_fit_designs_generated": EXPECTED_FIT_DESIGN_COUNT,
        "metadata_identity_rows_validated": 0,
        "spectra_arrays_loaded": 0,
        "preprocessing_fits": 0,
        "scaler_fits": 0,
        "ridge_fits": 0,
        "prediction_batches_generated": 0,
        "prediction_values_generated": 0,
        "training_target_batches_accessed": 0,
        "training_target_values_accessed": 0,
        "test_target_batches_accessed_after_prediction": 0,
        "test_target_values_accessed_after_prediction": 0,
        "test_target_batches_accessed_before_prediction": 0,
        "patient_metric_rows_calculated": 0,
        "repeat_summary_rows_calculated": 0,
        "across_repeat_summary_rows_calculated": 0,
        "candidate_selections_performed": 0,
        "inner_cv_partitions_generated": 0,
        "phase_a_b_prediction_values_accessed": 0,
        "inferential_statistics_calculated": 0,
    }
    if OPERATION_COUNTERS != expected:
        raise AnalysisError("Target-free prefit operation boundary changed.")


def load_spectra_once(root: Path, numpy: Any) -> Any:
    if OPERATION_COUNTERS["spectra_arrays_loaded"] != 0:
        raise AnalysisError("Spectra may be loaded exactly once.")
    path = require_regular_file(root, SPECTRA_RELATIVE)
    if sha256_file(path) != EXPECTED_AUTHORITY_HASHES[SPECTRA_RELATIVE]:
        raise AnalysisError("Spectra changed before loading.")
    spectra = numpy.load(path, allow_pickle=False)
    OPERATION_COUNTERS["spectra_arrays_loaded"] += 1
    if (
        not isinstance(spectra, numpy.ndarray)
        or spectra.shape != (
            EXPECTED_SPECTRUM_COUNT,
            EXPECTED_RAMAN_VARIABLE_COUNT,
        )
        or not numpy.issubdtype(spectra.dtype, numpy.floating)
        or not bool(numpy.isfinite(spectra).all())
    ):
        raise AnalysisError("Raw spectra shape, dtype, or finiteness changed.")
    return spectra


def parse_metadata_target_opaque(
    root: Path,
    manifest_records: tuple[ManifestRecord, ...],
) -> tuple[MetadataRecord, ...]:
    path = require_regular_file(root, METADATA_RELATIVE)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_AUTHORITY_HASHES[METADATA_RELATIVE]:
        raise AnalysisError("Metadata changed before identity validation.")
    lines = raw.splitlines()
    if len(lines) != EXPECTED_SPECTRUM_COUNT + 1:
        raise AnalysisError("Metadata row count changed.")
    expected_header = ",".join(METADATA_SCHEMA).encode("ascii")
    if lines[0] != expected_header or METADATA_SCHEMA.count("glucose_mmol_L") != 1:
        raise AnalysisError("Metadata schema or unique target column changed.")

    manifest_by_row = {item.source_row: item for item in manifest_records}
    records: dict[int, MetadataRecord] = {}
    for row_number, line in enumerate(lines[1:], start=1):
        fields = line.split(b",")
        if len(fields) != len(METADATA_SCHEMA):
            raise AnalysisError(f"Malformed metadata row {row_number}.")
        spectrum_id = parse_ascii_identity(
            fields[0], label=f"metadata spectrum_id at row {row_number}"
        )
        source_row = parse_canonical_integer(
            fields[1],
            label=f"metadata source_row at row {row_number}",
            positive=False,
        )
        patient_id = parse_canonical_integer(
            fields[2],
            label=f"metadata patient_id at row {row_number}",
            positive=True,
        )
        analysis_day = parse_canonical_integer(
            fields[3],
            label=f"metadata analysis_day at row {row_number}",
            positive=False,
        )
        if source_row in records or source_row not in manifest_by_row:
            raise AnalysisError("Metadata source_row mapping is not one-to-one.")
        manifest_record = manifest_by_row[source_row]
        if (
            spectrum_id != manifest_record.spectrum_id
            or patient_id != manifest_record.patient_id
            or analysis_day != manifest_record.analysis_day
        ):
            raise AnalysisError("Metadata identity mapping differs from manifest.")
        records[source_row] = MetadataRecord(
            spectrum_id=spectrum_id,
            source_row=source_row,
            patient_id=patient_id,
            analysis_day=analysis_day,
            target_token=fields[5],
        )

    if set(records) != set(range(EXPECTED_SPECTRUM_COUNT)):
        raise AnalysisError("Metadata source_row coverage changed.")
    ordered = tuple(records[index] for index in range(EXPECTED_SPECTRUM_COUNT))
    OPERATION_COUNTERS["metadata_identity_rows_validated"] = len(ordered)
    return ordered


def parse_target_token(token: bytes, *, source_row: int, numpy: Any) -> Any:
    if not token or token != token.strip():
        raise AnalysisError(f"Invalid target token at source_row {source_row}.")
    try:
        text = token.decode("ascii")
        value = numpy.float64(text)
    except (UnicodeDecodeError, ValueError, TypeError) as exc:
        raise AnalysisError(
            f"Non-numeric target token at source_row {source_row}."
        ) from exc
    if not bool(numpy.isfinite(value)):
        raise AnalysisError(f"Non-finite target at source_row {source_row}.")
    return value


def parse_training_target_batch(
    metadata_records: tuple[MetadataRecord, ...],
    source_rows: tuple[int, ...],
    numpy: Any,
) -> Any:
    values = numpy.asarray(
        [
            parse_target_token(
                metadata_records[source_row].target_token,
                source_row=source_row,
                numpy=numpy,
            )
            for source_row in source_rows
        ],
        dtype=numpy.float64,
    )
    if values.shape != (len(source_rows),) or not bool(numpy.isfinite(values).all()):
        raise AnalysisError("Training target batch is invalid.")
    OPERATION_COUNTERS["training_target_batches_accessed"] += 1
    OPERATION_COUNTERS["training_target_values_accessed"] += len(source_rows)
    return values


def parse_test_target_batch_after_prediction(
    metadata_records: tuple[MetadataRecord, ...],
    prediction_batch: PredictionBatch,
    numpy: Any,
) -> Any:
    if (
        prediction_batch.predictions.shape != (len(prediction_batch.source_rows),)
        or len(prediction_batch.source_rows) != len(set(prediction_batch.source_rows))
        or not bool(numpy.isfinite(prediction_batch.predictions).all())
    ):
        OPERATION_COUNTERS["test_target_batches_accessed_before_prediction"] += 1
        raise AnalysisError("Test target access attempted before valid predictions.")
    values = numpy.asarray(
        [
            parse_target_token(
                metadata_records[source_row].target_token,
                source_row=source_row,
                numpy=numpy,
            )
            for source_row in prediction_batch.source_rows
        ],
        dtype=numpy.float64,
    )
    if values.shape != prediction_batch.predictions.shape or not bool(
        numpy.isfinite(values).all()
    ):
        raise AnalysisError("Test target batch is invalid.")
    OPERATION_COUNTERS["test_target_batches_accessed_after_prediction"] += 1
    OPERATION_COUNTERS["test_target_values_accessed_after_prediction"] += len(
        prediction_batch.source_rows
    )
    return values


def finite_array(array: Any, *, shape: tuple[int, ...], label: str, numpy: Any) -> Any:
    value = numpy.asarray(array, dtype=numpy.float64)
    if value.shape != shape or not bool(numpy.isfinite(value).all()):
        raise AnalysisError(f"Non-finite or wrong-shaped array: {label}")
    return value


def savgol_snv(raw_rows: Any, *, scipy_signal: Any, numpy: Any) -> Any:
    if raw_rows.ndim != 2 or raw_rows.shape[1] != EXPECTED_RAMAN_VARIABLE_COUNT:
        raise AnalysisError("Raw preprocessing input shape changed.")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        smoothed = scipy_signal.savgol_filter(
            raw_rows,
            window_length=15,
            polyorder=1,
            deriv=0,
            delta=1.0,
            mode="interp",
            axis=1,
        )
    smoothed = finite_array(
        smoothed,
        shape=raw_rows.shape,
        label="Savitzky-Golay output",
        numpy=numpy,
    )
    row_mean = numpy.mean(smoothed, axis=1, keepdims=True, dtype=numpy.float64)
    row_std = numpy.std(
        smoothed,
        axis=1,
        ddof=1,
        keepdims=True,
        dtype=numpy.float64,
    )
    if (
        row_mean.shape != (raw_rows.shape[0], 1)
        or row_std.shape != (raw_rows.shape[0], 1)
        or not bool(numpy.isfinite(row_mean).all())
        or not bool(numpy.isfinite(row_std).all())
        or bool((row_std < numpy.float64(1e-12)).any())
    ):
        raise AnalysisError("SNV row mean/std contract failed.")
    with numpy.errstate(over="raise", divide="raise", invalid="raise"):
        transformed = (smoothed - row_mean) / row_std
    return finite_array(
        transformed,
        shape=raw_rows.shape,
        label="SNV output",
        numpy=numpy,
    )


def fit_preprocessing(
    training_raw: Any,
    *,
    scipy_signal: Any,
    numpy: Any,
) -> tuple[PreprocessingState, Any]:
    training_snv = savgol_snv(
        training_raw,
        scipy_signal=scipy_signal,
        numpy=numpy,
    )
    feature_mean = numpy.mean(
        training_snv,
        axis=0,
        dtype=numpy.float64,
    )
    feature_mean = finite_array(
        feature_mean,
        shape=(EXPECTED_RAMAN_VARIABLE_COUNT,),
        label="training feature mean",
        numpy=numpy,
    )
    with numpy.errstate(over="raise", invalid="raise"):
        centered = training_snv - feature_mean
    centered = finite_array(
        centered,
        shape=training_snv.shape,
        label="centered training features",
        numpy=numpy,
    )
    OPERATION_COUNTERS["preprocessing_fits"] += 1
    return PreprocessingState(feature_mean.copy()), centered


def apply_preprocessing(
    test_raw: Any,
    state: PreprocessingState,
    *,
    scipy_signal: Any,
    numpy: Any,
) -> Any:
    test_snv = savgol_snv(test_raw, scipy_signal=scipy_signal, numpy=numpy)
    feature_mean = finite_array(
        state.feature_mean,
        shape=(EXPECTED_RAMAN_VARIABLE_COUNT,),
        label="frozen training feature mean",
        numpy=numpy,
    )
    with numpy.errstate(over="raise", invalid="raise"):
        centered = test_snv - feature_mean
    return finite_array(
        centered,
        shape=test_snv.shape,
        label="centered test features",
        numpy=numpy,
    )


def fit_scaler(
    training_features: Any,
    *,
    sklearn_preprocessing: Any,
    numpy: Any,
) -> tuple[Any, Any]:
    scaler = sklearn_preprocessing.StandardScaler(
        copy=True,
        with_mean=False,
        with_std=True,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        scaler.fit(training_features)
    if int(scaler.n_features_in_) != EXPECTED_RAMAN_VARIABLE_COUNT:
        raise AnalysisError("Scaler feature count changed.")
    for name in ("scale_", "var_"):
        state = finite_array(
            getattr(scaler, name),
            shape=(EXPECTED_RAMAN_VARIABLE_COUNT,),
            label=f"scaler {name}",
            numpy=numpy,
        )
        if name == "scale_" and bool((state <= 0.0).any()):
            raise AnalysisError("Scaler has non-positive scale.")
    if getattr(scaler, "mean_", None) is not None:
        finite_array(
            scaler.mean_,
            shape=(EXPECTED_RAMAN_VARIABLE_COUNT,),
            label="scaler mean",
            numpy=numpy,
        )
    OPERATION_COUNTERS["scaler_fits"] += 1
    transformed = scaler.transform(training_features)
    transformed = finite_array(
        transformed,
        shape=training_features.shape,
        label="scaled training features",
        numpy=numpy,
    )
    return scaler, transformed


def fit_ridge(
    training_features: Any,
    training_targets: Any,
    *,
    sklearn_linear_model: Any,
    numpy: Any,
) -> Any:
    if training_targets.shape != (training_features.shape[0],):
        raise AnalysisError("Training feature/target row count differs.")
    ridge = sklearn_linear_model.Ridge(
        alpha=0.01,
        copy_X=True,
        fit_intercept=True,
        max_iter=10000,
        positive=False,
        solver="lsqr",
        tol=1e-6,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        ridge.fit(training_features, training_targets)
    if int(ridge.n_features_in_) != EXPECTED_RAMAN_VARIABLE_COUNT:
        raise AnalysisError("Ridge feature count changed.")
    finite_array(
        ridge.coef_,
        shape=(EXPECTED_RAMAN_VARIABLE_COUNT,),
        label="Ridge coefficients",
        numpy=numpy,
    )
    intercept = numpy.float64(ridge.intercept_)
    if not bool(numpy.isfinite(intercept)):
        raise AnalysisError("Ridge intercept is non-finite.")
    OPERATION_COUNTERS["ridge_fits"] += 1
    return ridge


def generate_prediction_batch(
    design: FitDesign,
    test_raw: Any,
    preprocessing_state: PreprocessingState,
    scaler: Any,
    ridge: Any,
    *,
    scipy_signal: Any,
    numpy: Any,
) -> PredictionBatch:
    test_features = apply_preprocessing(
        test_raw,
        preprocessing_state,
        scipy_signal=scipy_signal,
        numpy=numpy,
    )
    scaled_test = scaler.transform(test_features)
    scaled_test = finite_array(
        scaled_test,
        shape=test_features.shape,
        label="scaled test features",
        numpy=numpy,
    )
    predictions = ridge.predict(scaled_test)
    predictions = finite_array(
        predictions,
        shape=(len(design.test_rows),),
        label="test predictions",
        numpy=numpy,
    )
    if len(design.test_rows) != len(set(design.test_rows)):
        raise AnalysisError("Prediction source rows are duplicated.")
    batch = PredictionBatch(
        repeat_seed=design.repeat_seed,
        outer_fold=design.outer_fold,
        severity_k=design.severity_k,
        source_rows=design.test_rows,
        predictions=predictions.copy(),
    )
    OPERATION_COUNTERS["prediction_batches_generated"] += 1
    OPERATION_COUNTERS["prediction_values_generated"] += len(design.test_rows)
    return batch


def execute_all_fits(
    designs: tuple[FitDesign, ...],
    manifest_records: tuple[ManifestRecord, ...],
    metadata_records: tuple[MetadataRecord, ...],
    spectra: Any,
    *,
    numpy: Any,
    scipy_signal: Any,
    sklearn_preprocessing: Any,
    sklearn_linear_model: Any,
) -> tuple[PredictionRecord, ...]:
    manifest_by_row = {record.source_row: record for record in manifest_records}
    prediction_records: list[PredictionRecord] = []
    for design in designs:
        training_raw = spectra[list(design.training_rows), :]
        preprocessing_state, training_features = fit_preprocessing(
            training_raw,
            scipy_signal=scipy_signal,
            numpy=numpy,
        )
        scaler, scaled_training = fit_scaler(
            training_features,
            sklearn_preprocessing=sklearn_preprocessing,
            numpy=numpy,
        )
        training_targets = parse_training_target_batch(
            metadata_records,
            design.training_rows,
            numpy,
        )
        ridge = fit_ridge(
            scaled_training,
            training_targets,
            sklearn_linear_model=sklearn_linear_model,
            numpy=numpy,
        )
        test_raw = spectra[list(design.test_rows), :]
        prediction_batch = generate_prediction_batch(
            design,
            test_raw,
            preprocessing_state,
            scaler,
            ridge,
            scipy_signal=scipy_signal,
            numpy=numpy,
        )
        test_targets = parse_test_target_batch_after_prediction(
            metadata_records,
            prediction_batch,
            numpy,
        )
        for index, source_row in enumerate(prediction_batch.source_rows):
            manifest_record = manifest_by_row[source_row]
            if manifest_record.patient_id not in set(design.test_patient_ids):
                raise AnalysisError("Prediction row belongs to a non-test patient.")
            prediction_records.append(
                PredictionRecord(
                    repeat_seed=design.repeat_seed,
                    outer_fold=design.outer_fold,
                    severity_k=design.severity_k,
                    source_row=source_row,
                    patient_id=manifest_record.patient_id,
                    prediction=prediction_batch.predictions[index],
                    reference=test_targets[index],
                )
            )
    return tuple(prediction_records)


def finite_float64(value: Any, *, label: str, numpy: Any) -> Any:
    try:
        scalar = numpy.float64(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AnalysisError(f"Invalid float64 value: {label}") from exc
    if not bool(numpy.isfinite(scalar)):
        raise AnalysisError(f"Non-finite float64 value: {label}")
    return scalar


def mean_float64(values: Any, *, label: str, numpy: Any) -> Any:
    array = numpy.asarray(values, dtype=numpy.float64)
    if array.ndim != 1 or array.size == 0 or not bool(numpy.isfinite(array).all()):
        raise AnalysisError(f"Invalid values for mean: {label}")
    with numpy.errstate(over="raise", invalid="raise"):
        result = numpy.mean(array, dtype=numpy.float64)
    return finite_float64(result, label=label, numpy=numpy)


def calculate_metrics(
    designs: tuple[FitDesign, ...],
    predictions: tuple[PredictionRecord, ...],
    *,
    numpy: Any,
) -> tuple[tuple[PatientMetric, ...], tuple[RepeatSummary, ...]]:
    predictions_by_key: dict[tuple[int, int], list[PredictionRecord]] = {}
    for item in predictions:
        predictions_by_key.setdefault(
            (item.repeat_seed, item.severity_k), []
        ).append(item)
    designs_by_key: dict[tuple[int, int], list[FitDesign]] = {}
    for item in designs:
        designs_by_key.setdefault((item.repeat_seed, item.severity_k), []).append(item)

    patient_metrics: list[PatientMetric] = []
    point_summaries: dict[tuple[int, int], dict[str, Any]] = {}
    repeat_test_rows: dict[int, tuple[int, ...]] = {}
    for repeat_seed in REPEAT_SEEDS:
        for severity_k in SEVERITY_LEVELS:
            key = (repeat_seed, severity_k)
            batches = sorted(
                designs_by_key.get(key, []), key=lambda item: item.outer_fold
            )
            if len(batches) != EXPECTED_OUTER_FOLDS_PER_REPEAT:
                raise AnalysisError("Five fold designs were not available for metrics.")
            expected_rows = tuple(
                sorted(source_row for design in batches for source_row in design.test_rows)
            )
            if severity_k == 0:
                repeat_test_rows[repeat_seed] = expected_rows
            elif expected_rows != repeat_test_rows[repeat_seed]:
                raise AnalysisError("Repeat test identities changed across severity.")

            rows = sorted(
                predictions_by_key.get(key, []), key=lambda item: item.source_row
            )
            if (
                tuple(item.source_row for item in rows) != expected_rows
                or len(rows) != len({item.source_row for item in rows})
            ):
                raise AnalysisError("Prediction coverage differs from fit designs.")
            patients = {item.patient_id for item in rows}
            if patients != set(EXPECTED_PATIENT_IDS):
                raise AnalysisError("Metric cohort does not contain all 35 patients.")

            key_patient_metrics: list[PatientMetric] = []
            all_errors: list[Any] = []
            for patient_id in EXPECTED_PATIENT_IDS:
                patient_rows = [item for item in rows if item.patient_id == patient_id]
                if not patient_rows or len({item.outer_fold for item in patient_rows}) != 1:
                    raise AnalysisError("Patient test rows span an invalid fold set.")
                prediction_values = numpy.asarray(
                    [item.prediction for item in patient_rows], dtype=numpy.float64
                )
                reference_values = numpy.asarray(
                    [item.reference for item in patient_rows], dtype=numpy.float64
                )
                with numpy.errstate(over="raise", invalid="raise"):
                    errors = prediction_values - reference_values
                    absolute_errors = numpy.abs(errors)
                    squared_errors = errors * errors
                if not (
                    bool(numpy.isfinite(errors).all())
                    and bool(numpy.isfinite(absolute_errors).all())
                    and bool(numpy.isfinite(squared_errors).all())
                ):
                    raise AnalysisError("Patient error vector is non-finite.")
                mae = mean_float64(
                    absolute_errors, label="patient MAE", numpy=numpy
                )
                mse = mean_float64(squared_errors, label="patient MSE", numpy=numpy)
                rmse = finite_float64(
                    numpy.sqrt(mse), label="patient RMSE", numpy=numpy
                )
                bias = mean_float64(errors, label="patient bias", numpy=numpy)
                metric = PatientMetric(
                    repeat_seed,
                    severity_k,
                    patient_id,
                    len(patient_rows),
                    mae,
                    mse,
                    rmse,
                    bias,
                )
                patient_metrics.append(metric)
                key_patient_metrics.append(metric)
                all_errors.extend(errors.tolist())

            pb_mae = mean_float64(
                [item.mae for item in key_patient_metrics],
                label="PB-MAE",
                numpy=numpy,
            )
            mean_patient_mse = mean_float64(
                [item.mse for item in key_patient_metrics],
                label="mean patient MSE",
                numpy=numpy,
            )
            pb_rmse = finite_float64(
                numpy.sqrt(mean_patient_mse), label="PB-RMSE", numpy=numpy
            )
            mean_patient_bias = mean_float64(
                [item.bias for item in key_patient_metrics],
                label="mean patient bias",
                numpy=numpy,
            )
            pooled_errors = numpy.asarray(all_errors, dtype=numpy.float64)
            with numpy.errstate(over="raise", invalid="raise"):
                pooled_absolute = numpy.abs(pooled_errors)
                pooled_squared = pooled_errors * pooled_errors
            pooled_mae = mean_float64(
                pooled_absolute, label="pooled MAE", numpy=numpy
            )
            pooled_mse = mean_float64(
                pooled_squared, label="pooled MSE", numpy=numpy
            )
            pooled_rmse = finite_float64(
                numpy.sqrt(pooled_mse), label="pooled RMSE", numpy=numpy
            )
            point_summaries[key] = {
                "pb_mae": pb_mae,
                "pb_rmse": pb_rmse,
                "mean_patient_bias": mean_patient_bias,
                "pooled_mae": pooled_mae,
                "pooled_rmse": pooled_rmse,
            }

    repeat_summaries: list[RepeatSummary] = []
    for repeat_seed in REPEAT_SEEDS:
        baseline = point_summaries[(repeat_seed, 0)]
        for severity_k in SEVERITY_LEVELS:
            current = point_summaries[(repeat_seed, severity_k)]
            with numpy.errstate(over="raise", invalid="raise"):
                delta_mae = numpy.float64(baseline["pb_mae"] - current["pb_mae"])
                delta_rmse = numpy.float64(
                    baseline["pb_rmse"] - current["pb_rmse"]
                )
            delta_mae = finite_float64(
                delta_mae, label="delta PB-MAE", numpy=numpy
            )
            delta_rmse = finite_float64(
                delta_rmse, label="delta PB-RMSE", numpy=numpy
            )
            if severity_k == 0 and (delta_mae != 0.0 or delta_rmse != 0.0):
                raise AnalysisError("k=0 delta is not exact zero.")
            repeat_summaries.append(
                RepeatSummary(
                    repeat_seed,
                    severity_k,
                    current["pb_mae"],
                    current["pb_rmse"],
                    current["mean_patient_bias"],
                    current["pooled_mae"],
                    current["pooled_rmse"],
                    delta_mae,
                    delta_rmse,
                )
            )

    if len(patient_metrics) != EXPECTED_PATIENT_METRIC_ROWS:
        raise AnalysisError("Patient-metric row count changed.")
    if len(repeat_summaries) != EXPECTED_REPEAT_SUMMARY_ROWS:
        raise AnalysisError("Repeat-summary row count changed.")
    OPERATION_COUNTERS["patient_metric_rows_calculated"] = len(patient_metrics)
    OPERATION_COUNTERS["repeat_summary_rows_calculated"] = len(repeat_summaries)
    return tuple(patient_metrics), tuple(repeat_summaries)


def calculate_across_repeat_summaries(
    repeat_summaries: tuple[RepeatSummary, ...],
    *,
    numpy: Any,
) -> tuple[AcrossRepeatSummary, ...]:
    output: list[AcrossRepeatSummary] = []
    for severity_k in SEVERITY_LEVELS:
        rows = [item for item in repeat_summaries if item.severity_k == severity_k]
        if (
            len(rows) != len(REPEAT_SEEDS)
            or tuple(item.repeat_seed for item in rows) != REPEAT_SEEDS
        ):
            raise AnalysisError("Across-repeat input ordering changed.")
        pb_mae = numpy.asarray([item.pb_mae for item in rows], dtype=numpy.float64)
        pb_rmse = numpy.asarray([item.pb_rmse for item in rows], dtype=numpy.float64)
        delta_mae = numpy.asarray(
            [item.delta_pb_mae_vs_k0 for item in rows], dtype=numpy.float64
        )
        delta_rmse = numpy.asarray(
            [item.delta_pb_rmse_vs_k0 for item in rows], dtype=numpy.float64
        )
        values = AcrossRepeatSummary(
            severity_k=severity_k,
            n_repeats=len(rows),
            mean_pb_mae=mean_float64(pb_mae, label="mean PB-MAE", numpy=numpy),
            sd_pb_mae=finite_float64(
                numpy.std(pb_mae, ddof=1, dtype=numpy.float64),
                label="SD PB-MAE",
                numpy=numpy,
            ),
            min_pb_mae=finite_float64(
                numpy.min(pb_mae), label="min PB-MAE", numpy=numpy
            ),
            max_pb_mae=finite_float64(
                numpy.max(pb_mae), label="max PB-MAE", numpy=numpy
            ),
            mean_pb_rmse=mean_float64(
                pb_rmse, label="mean PB-RMSE", numpy=numpy
            ),
            sd_pb_rmse=finite_float64(
                numpy.std(pb_rmse, ddof=1, dtype=numpy.float64),
                label="SD PB-RMSE",
                numpy=numpy,
            ),
            min_pb_rmse=finite_float64(
                numpy.min(pb_rmse), label="min PB-RMSE", numpy=numpy
            ),
            max_pb_rmse=finite_float64(
                numpy.max(pb_rmse), label="max PB-RMSE", numpy=numpy
            ),
            mean_delta_pb_mae_vs_k0=mean_float64(
                delta_mae, label="mean delta PB-MAE", numpy=numpy
            ),
            mean_delta_pb_rmse_vs_k0=mean_float64(
                delta_rmse, label="mean delta PB-RMSE", numpy=numpy
            ),
        )
        output.append(values)
    if len(output) != EXPECTED_ACROSS_REPEAT_ROWS:
        raise AnalysisError("Across-repeat summary row count changed.")
    OPERATION_COUNTERS["across_repeat_summary_rows_calculated"] = len(output)
    return tuple(output)


def validate_success_counters(expected: ExpectedCounterTotals) -> None:
    required = {
        "authority_files_authenticated": len(EXPECTED_AUTHORITY_HASHES),
        "protocol_sidecar_members_validated": 2,
        "manifest_identity_day_rows_parsed": EXPECTED_SPECTRUM_COUNT,
        "registry_rows_validated": 3,
        "phase_b_selected_candidate_ids_validated": 5,
        "target_free_outer_folds_generated": EXPECTED_OUTER_FOLD_COUNT,
        "target_free_fit_designs_generated": EXPECTED_FIT_DESIGN_COUNT,
        "metadata_identity_rows_validated": EXPECTED_SPECTRUM_COUNT,
        "spectra_arrays_loaded": 1,
        "preprocessing_fits": EXPECTED_FIT_DESIGN_COUNT,
        "scaler_fits": EXPECTED_FIT_DESIGN_COUNT,
        "ridge_fits": EXPECTED_FIT_DESIGN_COUNT,
        "prediction_batches_generated": EXPECTED_FIT_DESIGN_COUNT,
        "prediction_values_generated": expected.test_target_values,
        "training_target_batches_accessed": EXPECTED_FIT_DESIGN_COUNT,
        "training_target_values_accessed": expected.training_target_values,
        "test_target_batches_accessed_after_prediction": EXPECTED_FIT_DESIGN_COUNT,
        "test_target_values_accessed_after_prediction": expected.test_target_values,
        "test_target_batches_accessed_before_prediction": 0,
        "patient_metric_rows_calculated": EXPECTED_PATIENT_METRIC_ROWS,
        "repeat_summary_rows_calculated": EXPECTED_REPEAT_SUMMARY_ROWS,
        "across_repeat_summary_rows_calculated": EXPECTED_ACROSS_REPEAT_ROWS,
        "candidate_selections_performed": 0,
        "inner_cv_partitions_generated": 0,
        "phase_a_b_prediction_values_accessed": 0,
        "inferential_statistics_calculated": 0,
    }
    if OPERATION_COUNTERS != required:
        raise AnalysisError("Successful-run operation counters changed.")


def float64_token(value: Any, *, label: str, numpy: Any) -> str:
    scalar = finite_float64(value, label=label, numpy=numpy)
    token = repr(float(scalar))
    round_trip = numpy.float64(token)
    if scalar.tobytes() != round_trip.tobytes():
        raise AnalysisError(f"Float64 token is not exact round-trip: {label}")
    return token


def json_float(value: Any, *, label: str, numpy: Any) -> float:
    return float(float64_token(value, label=label, numpy=numpy))


def canonical_text_bytes(lines: list[str]) -> bytes:
    if not lines or any("\n" in line or "\r" in line for line in lines):
        raise AnalysisError("Output lines are not canonical single lines.")
    raw = ("\n".join(lines) + "\n").encode("utf-8")
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise AnalysisError("Output serialization is not canonical UTF-8 LF.")
    return raw


def fit_design_csv_bytes(designs: tuple[FitDesign, ...], numpy: Any) -> bytes:
    if len(designs) != EXPECTED_FIT_DESIGN_COUNT:
        raise AnalysisError("Fit-design output row count changed.")
    lines = [",".join(FIT_DESIGN_SCHEMA)]
    for item in designs:
        lines.append(
            ",".join(
                (
                    str(item.repeat_seed),
                    str(item.outer_fold),
                    str(item.severity_k),
                    float64_token(
                        numpy.float64(item.severity_k / 7.0),
                        label="overlap_fraction",
                        numpy=numpy,
                    ),
                    str(len(item.development_patient_ids)),
                    str(len(item.test_patient_ids)),
                    str(len(item.overlapped_patient_ids)),
                    str(len(item.original_development_rows)),
                    str(len(item.leakage_training_rows)),
                    str(len(item.retained_development_rows)),
                    str(len(item.training_rows)),
                    str(len(item.test_rows)),
                    str(item.sample_overlap_count),
                    str(item.same_day_overlap_count),
                    "|".join(str(value) for value in item.overlapped_patient_ids),
                )
            )
        )
    return canonical_text_bytes(lines)


def patient_metrics_csv_bytes(
    rows: tuple[PatientMetric, ...], numpy: Any
) -> bytes:
    if len(rows) != EXPECTED_PATIENT_METRIC_ROWS:
        raise AnalysisError("Patient-metrics output row count changed.")
    lines = [",".join(PATIENT_METRICS_SCHEMA)]
    for item in rows:
        lines.append(
            ",".join(
                (
                    str(item.repeat_seed),
                    str(item.severity_k),
                    str(item.patient_id),
                    str(item.n_test_spectra),
                    float64_token(item.mae, label="MAE_p", numpy=numpy),
                    float64_token(item.mse, label="MSE_p", numpy=numpy),
                    float64_token(item.rmse, label="RMSE_p", numpy=numpy),
                    float64_token(item.bias, label="Bias_p", numpy=numpy),
                )
            )
        )
    return canonical_text_bytes(lines)


def repeat_summary_mapping(item: RepeatSummary, numpy: Any) -> dict[str, object]:
    return {
        "repeat_seed": item.repeat_seed,
        "severity_k": item.severity_k,
        "overlap_fraction": json_float(
            numpy.float64(item.severity_k / 7.0),
            label="overlap fraction",
            numpy=numpy,
        ),
        "pb_mae_mmol_L": json_float(item.pb_mae, label="PB-MAE", numpy=numpy),
        "pb_rmse_mmol_L": json_float(
            item.pb_rmse, label="PB-RMSE", numpy=numpy
        ),
        "mean_patient_bias_mmol_L": json_float(
            item.mean_patient_bias, label="mean patient bias", numpy=numpy
        ),
        "pooled_mae_mmol_L": json_float(
            item.pooled_mae, label="pooled MAE", numpy=numpy
        ),
        "pooled_rmse_mmol_L": json_float(
            item.pooled_rmse, label="pooled RMSE", numpy=numpy
        ),
        "delta_pb_mae_vs_k0_mmol_L": json_float(
            item.delta_pb_mae_vs_k0, label="delta PB-MAE", numpy=numpy
        ),
        "delta_pb_rmse_vs_k0_mmol_L": json_float(
            item.delta_pb_rmse_vs_k0, label="delta PB-RMSE", numpy=numpy
        ),
    }


def repeat_summary_csv_bytes(
    rows: tuple[RepeatSummary, ...], numpy: Any
) -> bytes:
    if len(rows) != EXPECTED_REPEAT_SUMMARY_ROWS:
        raise AnalysisError("Repeat-summary output row count changed.")
    lines = [",".join(REPEAT_SUMMARY_SCHEMA)]
    for item in rows:
        mapping = repeat_summary_mapping(item, numpy)
        lines.append(
            ",".join(
                str(mapping[column]).lower()
                if isinstance(mapping[column], bool)
                else repr(mapping[column])
                if isinstance(mapping[column], float)
                else str(mapping[column])
                for column in REPEAT_SUMMARY_SCHEMA
            )
        )
    return canonical_text_bytes(lines)


def across_repeat_mapping(
    item: AcrossRepeatSummary, numpy: Any
) -> dict[str, object]:
    return {
        "severity_k": item.severity_k,
        "overlap_fraction": json_float(
            numpy.float64(item.severity_k / 7.0),
            label="overlap fraction",
            numpy=numpy,
        ),
        "n_repeats": item.n_repeats,
        "mean_pb_mae_mmol_L": json_float(
            item.mean_pb_mae, label="mean PB-MAE", numpy=numpy
        ),
        "sd_pb_mae_mmol_L": json_float(
            item.sd_pb_mae, label="SD PB-MAE", numpy=numpy
        ),
        "min_pb_mae_mmol_L": json_float(
            item.min_pb_mae, label="min PB-MAE", numpy=numpy
        ),
        "max_pb_mae_mmol_L": json_float(
            item.max_pb_mae, label="max PB-MAE", numpy=numpy
        ),
        "mean_pb_rmse_mmol_L": json_float(
            item.mean_pb_rmse, label="mean PB-RMSE", numpy=numpy
        ),
        "sd_pb_rmse_mmol_L": json_float(
            item.sd_pb_rmse, label="SD PB-RMSE", numpy=numpy
        ),
        "min_pb_rmse_mmol_L": json_float(
            item.min_pb_rmse, label="min PB-RMSE", numpy=numpy
        ),
        "max_pb_rmse_mmol_L": json_float(
            item.max_pb_rmse, label="max PB-RMSE", numpy=numpy
        ),
        "mean_delta_pb_mae_vs_k0_mmol_L": json_float(
            item.mean_delta_pb_mae_vs_k0,
            label="mean delta PB-MAE",
            numpy=numpy,
        ),
        "mean_delta_pb_rmse_vs_k0_mmol_L": json_float(
            item.mean_delta_pb_rmse_vs_k0,
            label="mean delta PB-RMSE",
            numpy=numpy,
        ),
    }


def across_repeat_csv_bytes(
    rows: tuple[AcrossRepeatSummary, ...], numpy: Any
) -> bytes:
    if len(rows) != EXPECTED_ACROSS_REPEAT_ROWS:
        raise AnalysisError("Across-repeat output row count changed.")
    lines = [",".join(ACROSS_REPEAT_SCHEMA)]
    for item in rows:
        mapping = across_repeat_mapping(item, numpy)
        lines.append(
            ",".join(
                repr(mapping[column])
                if isinstance(mapping[column], float)
                else str(mapping[column])
                for column in ACROSS_REPEAT_SCHEMA
            )
        )
    return canonical_text_bytes(lines)


def canonical_json_bytes(mapping: dict[str, object]) -> bytes:
    if tuple(mapping) != SUMMARY_JSON_KEYS:
        raise AnalysisError("Summary JSON key order changed.")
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


def fixed_candidate_definition() -> dict[str, object]:
    return {
        "joint_candidate_id": FIXED_CANDIDATE_ID,
        "pipeline_id": FIXED_PIPELINE_ID,
        "raman_variables": EXPECTED_RAMAN_VARIABLE_COUNT,
        "savgol": {
            "window_length": 15,
            "polyorder": 1,
            "deriv": 0,
            "delta": 1.0,
            "mode": "interp",
            "axis": 1,
        },
        "snv": {"per_spectrum": True, "ddof": 1, "minimum_std": 1e-12},
        "emsc_enabled": False,
        "feature_mean_centering": "training_only",
        "model_id": FIXED_MODEL_ID,
        "standard_scaler": {
            "copy": True,
            "with_mean": False,
            "with_std": True,
            "fit_scope": "training_transformed_features_only",
        },
        "ridge": {
            "alpha": 0.01,
            "copy_X": True,
            "fit_intercept": True,
            "max_iter": 10000,
            "positive": False,
            "solver": "lsqr",
            "tol": 1e-6,
        },
        "target_scaling": "NONE",
        "training_loss": "ordinary_unweighted_spectrum_level",
        "candidate_selection": "NONE",
        "inner_cv": "NONE",
    }


def build_summary_json(
    products: AnalysisProducts,
    *,
    script_hash: str,
    authenticated_hashes: dict[str, str],
    numpy: Any,
) -> dict[str, object]:
    frozen_hashes = {
        relative: authenticated_hashes[relative]
        for relative in FROZEN_ANALYSIS_AUTHORITY_HASHES
    }
    if len(frozen_hashes) != 14:
        raise AnalysisError("Summary authority-hash membership changed.")
    summary: dict[str, object] = {
        "status": "PASS",
        "analysis_label": ANALYSIS_LABEL,
        "supporting_analysis": True,
        "replaces_phase_a": False,
        "replaces_phase_b": False,
        "redefines_frozen_ab_gap": False,
        "fixed_probe_model": True,
        "inferential": False,
        "protocol_sha256": authenticated_hashes[PROTOCOL_RELATIVE],
        "protocol_sidecar_sha256": authenticated_hashes[
            PROTOCOL_SIDECAR_RELATIVE
        ],
        "script_44_sha256": authenticated_hashes[SCRIPT_44_RELATIVE],
        "script_45_sha256": script_hash,
        "frozen_analysis_authority_hashes": frozen_hashes,
        "cohort_dimensions": {
            "spectra": EXPECTED_SPECTRUM_COUNT,
            "patients": EXPECTED_PATIENT_COUNT,
            "raman_variables": EXPECTED_RAMAN_VARIABLE_COUNT,
        },
        "repeat_seeds": list(REPEAT_SEEDS),
        "severity_levels": list(SEVERITY_LEVELS),
        "fixed_candidate_definition": fixed_candidate_definition(),
        "operation_counters": dict(OPERATION_COUNTERS),
        "repeat_severity_summaries": [
            repeat_summary_mapping(item, numpy) for item in products.repeat_summaries
        ],
        "across_repeat_summaries": [
            across_repeat_mapping(item, numpy)
            for item in products.across_repeat_summaries
        ],
    }
    if tuple(summary) != SUMMARY_JSON_KEYS:
        raise AnalysisError("Summary JSON construction order changed.")
    return summary


def serialize_products(
    products: AnalysisProducts,
    *,
    script_hash: str,
    authenticated_hashes: dict[str, str],
    numpy: Any,
) -> dict[str, bytes]:
    validate_success_counters(products.expected_counter_totals)
    result_contents = {
        FIT_DESIGN_OUTPUT_RELATIVE: fit_design_csv_bytes(products.designs, numpy),
        PATIENT_METRICS_OUTPUT_RELATIVE: patient_metrics_csv_bytes(
            products.patient_metrics, numpy
        ),
        REPEAT_SUMMARY_OUTPUT_RELATIVE: repeat_summary_csv_bytes(
            products.repeat_summaries, numpy
        ),
        ACROSS_REPEAT_OUTPUT_RELATIVE: across_repeat_csv_bytes(
            products.across_repeat_summaries, numpy
        ),
        SUMMARY_JSON_OUTPUT_RELATIVE: canonical_json_bytes(
            build_summary_json(
                products,
                script_hash=script_hash,
                authenticated_hashes=authenticated_hashes,
                numpy=numpy,
            )
        ),
    }
    if tuple(result_contents) != RESULT_OUTPUT_RELATIVES:
        raise AnalysisError("Result output membership or order changed.")

    sidecar_hashes = {
        relative: sha256_bytes(result_contents[relative])
        for relative in RESULT_OUTPUT_RELATIVES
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
    csv_contracts = (
        (FIT_DESIGN_OUTPUT_RELATIVE, FIT_DESIGN_SCHEMA, EXPECTED_FIT_DESIGN_COUNT),
        (
            PATIENT_METRICS_OUTPUT_RELATIVE,
            PATIENT_METRICS_SCHEMA,
            EXPECTED_PATIENT_METRIC_ROWS,
        ),
        (
            REPEAT_SUMMARY_OUTPUT_RELATIVE,
            REPEAT_SUMMARY_SCHEMA,
            EXPECTED_REPEAT_SUMMARY_ROWS,
        ),
        (
            ACROSS_REPEAT_OUTPUT_RELATIVE,
            ACROSS_REPEAT_SCHEMA,
            EXPECTED_ACROSS_REPEAT_ROWS,
        ),
    )
    for relative, schema, expected_rows in csv_contracts:
        lines = contents[relative][:-1].split(b"\n")
        if (
            lines[0].decode("ascii") != ",".join(schema)
            or len(lines) != expected_rows + 1
        ):
            raise AnalysisError(f"Serialized CSV contract failed: {relative}")
    summary = json.loads(contents[SUMMARY_JSON_OUTPUT_RELATIVE].decode("utf-8"))
    if (
        tuple(summary) != SUMMARY_JSON_KEYS
        or summary["status"] != "PASS"
        or summary["analysis_label"] != ANALYSIS_LABEL
        or summary["supporting_analysis"] is not True
        or summary["replaces_phase_a"] is not False
        or summary["replaces_phase_b"] is not False
        or summary["redefines_frozen_ab_gap"] is not False
        or summary["fixed_probe_model"] is not True
        or summary["inferential"] is not False
        or len(summary["frozen_analysis_authority_hashes"]) != 14
        or len(summary["repeat_severity_summaries"]) != EXPECTED_REPEAT_SUMMARY_ROWS
        or len(summary["across_repeat_summaries"]) != EXPECTED_ACROSS_REPEAT_ROWS
    ):
        raise AnalysisError("Serialized summary JSON contract failed.")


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
        raise AnalysisError("Script 45 changed during analysis.")


def publish_outputs(
    root: Path,
    contents: dict[str, bytes],
    *,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
    expected_counter_totals_value: ExpectedCounterTotals,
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
        validate_success_counters(expected_counter_totals_value)
        require_output_location_absent(root)

        output_directory_identity = create_owned_output_directory(
            output_directory,
            diagnostics_directory,
        )
        for relative in RESULT_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            final_path = root.joinpath(*validate_relative_path(relative).parts)
            publish_link(staged_path, final_path, artifact)
            published[relative] = (final_path, artifact)
        sidecar_staged, sidecar_artifact = staged[HASH_SIDECAR_OUTPUT_RELATIVE]
        sidecar_final = root.joinpath(
            *validate_relative_path(HASH_SIDECAR_OUTPUT_RELATIVE).parts
        )
        publish_link(sidecar_staged, sidecar_final, sidecar_artifact)
        published[HASH_SIDECAR_OUTPUT_RELATIVE] = (
            sidecar_final,
            sidecar_artifact,
        )

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            staged_path, artifact = staged[relative]
            remove_owned_file(staged_path, artifact)

        for relative in AUTHORIZED_OUTPUT_RELATIVES:
            final_path, artifact = published[relative]
            if not owned_artifact_matches(final_path, artifact):
                raise AnalysisError(f"Final governed output changed: {relative}")
            if os.stat(final_path, follow_symlinks=False).st_nlink != 1:
                raise AnalysisError(f"Final output link count changed: {relative}")
        expected_final_sidecar = contents[HASH_SIDECAR_OUTPUT_RELATIVE]
        if sidecar_final.read_bytes() != expected_final_sidecar:
            raise AnalysisError("Final analysis sidecar binding changed.")
        verify_prepublication_integrity(
            root,
            initially_authenticated_hashes,
            initially_authenticated_script_hash,
        )
        validate_success_counters(expected_counter_totals_value)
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
        raise AnalysisError("Script 45 execution path is not authoritative.")
    if any(OPERATION_COUNTERS.values()):
        raise AnalysisError("Operation counters were not zero at analysis start.")

    require_output_location_absent(root)
    authenticated_hashes = authenticate_authorities(root)
    OPERATION_COUNTERS["authority_files_authenticated"] = len(
        authenticated_hashes
    )
    OPERATION_COUNTERS["protocol_sidecar_members_validated"] = len(
        EXPECTED_PROTOCOL_SIDECAR_MEMBERS
    )
    script_hash = validate_script_source(script_path)
    manifest_records = parse_manifest_identity_day_prefix(root)
    validate_fixed_candidate_authorities(root)

    model_selection = importlib.import_module("sklearn.model_selection")
    designs = generate_target_free_designs(manifest_records, model_selection)
    counter_totals = expected_counter_totals(designs)
    validate_prefit_operation_boundary()

    numpy = importlib.import_module("numpy")
    scipy_signal = importlib.import_module("scipy.signal")
    sklearn_preprocessing = importlib.import_module("sklearn.preprocessing")
    sklearn_linear_model = importlib.import_module("sklearn.linear_model")
    spectra = load_spectra_once(root, numpy)
    metadata_records = parse_metadata_target_opaque(root, manifest_records)

    prediction_records = execute_all_fits(
        designs,
        manifest_records,
        metadata_records,
        spectra,
        numpy=numpy,
        scipy_signal=scipy_signal,
        sklearn_preprocessing=sklearn_preprocessing,
        sklearn_linear_model=sklearn_linear_model,
    )
    patient_metrics, repeat_summaries = calculate_metrics(
        designs,
        prediction_records,
        numpy=numpy,
    )
    across_repeat_summaries = calculate_across_repeat_summaries(
        repeat_summaries,
        numpy=numpy,
    )
    products = AnalysisProducts(
        designs,
        patient_metrics,
        repeat_summaries,
        across_repeat_summaries,
        counter_totals,
    )
    validate_success_counters(counter_totals)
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
        expected_counter_totals_value=counter_totals,
    )
    output_hashes = {
        relative: sha256_bytes(contents[relative])
        for relative in AUTHORIZED_OUTPUT_RELATIVES
    }
    return script_hash, output_hashes


def print_inert_summary() -> None:
    print("LEAKAGE-SEVERITY ANALYSIS")
    print("")
    print("Status: INERT")
    print("Explicit --analyze supplied: False")
    print("Severity partitions generated: 0")
    print("Spectra arrays loaded: 0")
    print("Glucose target values accessed: 0")
    print("Models fitted: 0")
    print("Predictions generated: 0")
    print("Metrics calculated: 0")
    print("Outputs created: 0")
    print("STOP.")


def print_success_summary(
    script_hash: str,
    output_hashes: dict[str, str],
) -> None:
    print("LEAKAGE-SEVERITY ANALYSIS")
    print("")
    print("Status: PASS")
    print(f"Analysis label: {ANALYSIS_LABEL}")
    for name, value in OPERATION_COUNTERS.items():
        print(f"{name}: {value}")
    print(f"Script 45 SHA-256: {script_hash}")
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
        print("LEAKAGE-SEVERITY ANALYSIS")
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
