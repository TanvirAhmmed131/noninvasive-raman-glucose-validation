#!/usr/bin/env python3
"""Freeze the selected-PLS interpretation protocol and nothing else.

The module is inert unless ``--freeze`` is supplied.  The authorized freeze
path performs provenance and structural checks and writes only the protocol
Markdown and its SHA-256 sidecar.  It never imports the scientific stack,
loads a Raman array, parses a glucose value, fits or transforms a model,
generates a prediction, extracts a coefficient, or calculates a statistic.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import io
import json
import os
import re
import stat
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

sys.dont_write_bytecode = True


EXPECTED_PROJECT_ROOT = Path(
    r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project"
)
EXPECTED_INTERPRETER = Path(
    r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
)
EXPECTED_PYTHON_VERSION = (3, 10, 11)

SCRIPT_REL = "08_code/39_freeze_selected_pls_interpretation_protocol.py"
PROTOCOL_REL = "02_audit/selected_pls_interpretation_protocol.md"
SIDECAR_REL = "02_audit/selected_pls_interpretation_protocol_hashes.sha256"

PROTOCOL_VERSION = "1.0"
PROTOCOL_DATE = "2026-08-28"
PIPELINE_ID = "PP03_SG15P1_EMSC6_MC"
RAMAN_VARIABLE_COUNT = 940
TOP_K_VALUES = (20, 50, 100)

MODEL_FIT_OR_REFIT_COUNT = 0
PREPROCESSING_FIT_OR_TRANSFORM_COUNT = 0
PREDICTION_GENERATION_COUNT = 0
PREDICTION_CONTENT_PARSE_COUNT = 0
TARGET_VALUE_PARSE_COUNT = 0
SPECTRA_ARRAY_LOAD_COUNT = 0
RAMAN_AXIS_ARRAY_LOAD_COUNT = 0
COEFFICIENT_EXTRACTION_OR_CALCULATION_COUNT = 0
NEW_STATISTIC_CALCULATION_COUNT = 0
PERFORMANCE_CALCULATION_COUNT = 0
PHASE_B_C_D_ACCESS_COUNT = 0


EXPECTED_INPUT_HASHES = {
    "01_raw_extracted/metadata.csv": (
        "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
    ),
    "01_raw_extracted/raman_axis.npy": (
        "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
    ),
    "01_raw_extracted/spectra.npy": (
        "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
    ),
    "02_audit/joint_preprocessing_model_registry.csv": (
        "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd"
    ),
    "02_audit/model_candidate_registry.csv": (
        "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15"
    ),
    "02_audit/model_fit_apply_contract.csv": (
        "f5edcdee07a03a795630e50f06e0b3135c629d0a62860cc18950872b62a0b7d0"
    ),
    "02_audit/model_implementation_hashes.sha256": (
        "777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7"
    ),
    "02_audit/model_protocol_hashes.sha256": (
        "1223798a3d44de45827bd1d73909e8ba61c60450bc131bfd16bea7f4f74c8fdd"
    ),
    "02_audit/model_selection_config.json": (
        "c1aed1eb74a8050e1fa6369ffae28a724969bcd8dab4fc3fb81dc544a593a32d"
    ),
    "02_audit/model_selection_protocol.md": (
        "8bd39f40c84fa5208bc1c5e7f94226f5a589dcf71ce5f27c6076d460403aed25"
    ),
    "02_audit/participant_disjoint_inner_fold_manifest.csv": (
        "3d4ed0830169f16561060d6c22c10492ce6305c68864eec7fbbefcddeafde140"
    ),
    "02_audit/participant_disjoint_outer_fold_manifest.csv": (
        "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f"
    ),
    "02_audit/participant_disjoint_validation_hashes.sha256": (
        "75d9798f92978524dcfa42e34965e475541b87c42b5bdec8bff61a96aa761a2a"
    ),
    "02_audit/participant_disjoint_validation_protocol.md": (
        "89e87f178bfedcd7f7c5022b54ef8383e7854a72d3dee6a516fb189ec5458c07"
    ),
    "02_audit/phase_a_final_evaluation_protocol.md": (
        "5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18"
    ),
    "02_audit/preprocessing_candidate_registry.csv": (
        "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba"
    ),
    "02_audit/preprocessing_config.json": (
        "51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422"
    ),
    "02_audit/preprocessing_fit_apply_contract.csv": (
        "41762450b9812517b5b03d5df5993f44a149c27288be076f320d85e2014aa231"
    ),
    "02_audit/preprocessing_implementation_hashes.sha256": (
        "7dcace053ffecd21582b7b3680de812dc8a1767728f4ae4a39cc3d7938eb5bd3"
    ),
    "02_audit/preprocessing_protocol.md": (
        "9f4cd1c64445f682a9ec6b626c72e4baa2d7d01ef121dec9e212c7fcb56f9949"
    ),
    "02_audit/preprocessing_protocol_hashes.sha256": (
        "00e87fcafdcf22b8d88bb0c812e2469b17eb62c1dd981e2aab0bf7e3ea9558d4"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/checkpoint_state.json": (
        "452c816e0e1a89c1db399a849e3bf15fc2f0b44b15bad15924e829697ba65c96"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_prediction_lock.sha256": (
        "e3593b4cef3170c0fa346dd6629298492523da7a97acb81e23c194cf60d11edf"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_refit_audit.json": (
        "b3e3712d9cc7ebd94dc4ad1b843c3b99ffbd755753d2523141822ee36b70bff0"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_selection.json": (
        "7367a54856bcdacb71018c1edb8ac0f0f48594b0862b24bfdaf5d2b346cadf8c"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/checkpoint_state.json": (
        "db4d48ccd6e40bcc71fab033379e0d176954acbe7a172b2390344dc3c78c65bd"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_prediction_lock.sha256": (
        "92d2bdf2893b9026dd9b98c2db3235bebb4ea8430e9e9683717bf1811033458b"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_refit_audit.json": (
        "81b7b15ed08111afa4bcc2165f798886736d551906e089a6f4093e41a0ccdb03"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_selection.json": (
        "0d15fd3af417ea5093d9ed476fce614e1f6685ea095734c502330ca169b2222a"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json": (
        "546be81ea83cebd1be90bdad44266b4913f080179ad41769514d42e9d05c1339"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json": (
        "3803942ef3d55d5e7ebf2eee35f6fcbc7e64fe49db63687a84937e1092bc282d"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv": (
        "142b228c06ffbf8968b43034833e075b9184bf1dcd968c7d9eee36613532991a"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv": (
        "9b147ed1895c0ba442380a493cefc9aa0a7a875170fd4dde0b8041262a47604d"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256": (
        "46fa37c16e4c40e7135606ca0188a212b3d962810db66d91a265065bde3c764d"
    ),
    "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json": (
        "d0688f8b60cd156aacb81193314df310e89145994871695cc0dd87d0fe804623"
    ),
    "08_code/20_run_nested_cv_phase_a.py": (
        "b16d9412237f712de5646ec0d97651a29b537fdb9d8082f725b67aafbd82e94d"
    ),
    "08_code/raman_models.py": (
        "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
    ),
    "08_code/raman_preprocessing.py": (
        "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0"
    ),
}


EXPECTED_ALL_SELECTIONS = {
    1: ("PP00_RAW_MC", "DUMMY_MEAN", "MEAN_ONLY"),
    2: ("PP01_SG15P1_MC", "RIDGE_A0100", "RIDGE"),
    3: ("PP01_SG15P1_MC", "SVR_C01_E02", "RBF_SVR"),
    4: (PIPELINE_ID, "PLS_N06", "PLSR"),
    5: (PIPELINE_ID, "PLS_N02", "PLSR"),
}

SELECTED_PLS_FOLDS = {
    4: {
        "joint_candidate_id": "PP03_SG15P1_EMSC6_MC__PLS_N06",
        "model_config_id": "PLS_N06",
        "n_components": 6,
        "development_spectrum_count": 3498,
        "outer_test_spectrum_count": 843,
        "development_patient_ids": (
            1, 2, 5, 6, 7, 8, 10, 11, 13, 15, 16, 17, 18, 20,
            21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35,
        ),
        "outer_test_patient_ids": (3, 4, 9, 12, 14, 19, 25),
        "preprocessing_state_hash": (
            "be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae"
        ),
        "model_state_hash": (
            "15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843"
        ),
    },
    5: {
        "joint_candidate_id": "PP03_SG15P1_EMSC6_MC__PLS_N02",
        "model_config_id": "PLS_N02",
        "n_components": 2,
        "development_spectrum_count": 3397,
        "outer_test_spectrum_count": 944,
        "development_patient_ids": (
            2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 19,
            21, 22, 23, 24, 25, 27, 28, 29, 31, 32, 33, 35,
        ),
        "outer_test_patient_ids": (1, 7, 18, 20, 26, 30, 34),
        "preprocessing_state_hash": (
            "161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068"
        ),
        "model_state_hash": (
            "2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c"
        ),
    },
}


SELECTION_HEADER = (
    "outer_fold",
    "selection_rank",
    "joint_candidate_id",
    "pipeline_id",
    "model_config_id",
    "model_family",
    "selected_after_development_refit",
    "fallback_reason",
)
REFIT_HEADER = (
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

MACHINE_START = "<!-- SELECTED_PLS_INTERPRETATION_MACHINE_CONTRACT_START -->"
MACHINE_END = "<!-- SELECTED_PLS_INTERPRETATION_MACHINE_CONTRACT_END -->"
MACHINE_LINES = (
    "PROTOCOL_VERSION=1.0",
    "PROTOCOL_DATE=2026-08-28",
    "AUTHORIZED_OUTER_FOLDS=4|5",
    "PROHIBITED_OUTER_FOLDS=1|2|3",
    "AUTHORIZED_PIPELINE=PP03_SG15P1_EMSC6_MC",
    "FOLD_4_MODEL=PLS_N06",
    "FOLD_4_N_COMPONENTS=6",
    "FOLD_4_PREPROCESSING_STATE_HASH=be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae",
    "FOLD_4_MODEL_STATE_HASH=15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843",
    "FOLD_5_MODEL=PLS_N02",
    "FOLD_5_N_COMPONENTS=2",
    "FOLD_5_PREPROCESSING_STATE_HASH=161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068",
    "FOLD_5_MODEL_STATE_HASH=2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c",
    "PLS_SCALE=False",
    "PLS_COPY=True",
    "PLS_MAX_ITER=500",
    "PLS_TOL=1e-6",
    "PRIMARY_OBJECT=coef_",
    "COEFFICIENT_LENGTH=940",
    "COEFFICIENT_SPACE=FOLD_SPECIFIC_TRANSFORMED_PP03",
    "RAMAN_AXIS=01_raw_extracted/raman_axis.npy",
    "HASH_GATE_ACTION=STOP_BEFORE_COEFFICIENT_ACCEPTANCE",
    "PREDICTION_METHOD_CALLS_AUTHORIZED=0",
    "PHASE_A_METRIC_CALCULATIONS_AUTHORIZED=0",
    "PHASE_B_C_D_ACCESS_AUTHORIZED=0",
    "LATENT_COMPONENT_ANALYSIS_AUTHORIZED=0",
    "NORMALIZED_ABS_COEF=abs(coef_j)/max(abs(coef))_WITHIN_FOLD",
    "CROSS_FOLD_PEARSON=SIGNED_RAW_940_POSITION_VECTORS",
    "CROSS_FOLD_SPEARMAN=AVERAGE_RANKS_OF_ABSOLUTE_RAW_VECTORS",
    "SIGN_ZERO_POLICY=numpy.sign_WITH_ZERO_EQUAL_TO_ZERO_NO_TOLERANCE",
    "TOP_K=20|50|100",
    "TOP_K_TIE_BREAK=DESCENDING_ABS_THEN_ASCENDING_AXIS_INDEX",
    "TOP_K_OVERLAP=INTERSECTION_SIZE_DIVIDED_BY_K",
    "CONSENSUS_IMPORTANCE=(NORMALIZED_ABS_FOLD_4+NORMALIZED_ABS_FOLD_5)/2",
    "P_VALUES_AUTHORIZED=0",
    "CONFIDENCE_INTERVALS_AUTHORIZED=0",
    "BIOCHEMICAL_BAND_ASSIGNMENT_AUTHORIZED=0",
    "FIVE_FOLD_STABILITY_CLAIM_AUTHORIZED=0",
)
EXPECTED_MACHINE_BLOCK = (
    MACHINE_START + "\n" + "\n".join(MACHINE_LINES) + "\n" + MACHINE_END
)


REQUIRED_PROTOCOL_SNIPPETS = (
    "This is not a new model-selection experiment.",
    "This is not a new predictive-performance experiment.",
    "Phase A predictions and headline performance remain frozen and untouched.",
    "No PLS model may be created for outer folds 1, 2, or 3.",
    "Any state-hash mismatch requires an immediate STOP",
    "Original validation or test predictions must not be regenerated or compared.",
    "No Phase A headline metric may be recalculated.",
    "No Phase B, Phase C, or Phase D model or artifact may be accessed.",
    "The primary interpretation object is the final PLS regression coefficient vector `coef_`.",
    "exactly 940 finite scalar coefficients",
    "fold-specific transformed feature space",
    "No component-by-component analysis is authorized.",
    "Pearson correlation of the two signed coefficient vectors",
    "Spearman correlation of the two absolute coefficient vectors",
    "No p-value or confidence interval is authorized.",
    "This is not a five-fold stability analysis",
    "No band may be labeled glucose-specific solely because its coefficient magnitude is high.",
)


STRUCTURED_JSON_AUTHORITIES = frozenset(
    {
        "02_audit/model_selection_config.json",
        "02_audit/preprocessing_config.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/checkpoint_state.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_refit_audit.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_selection.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/checkpoint_state.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_refit_audit.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_selection.json",
    }
)
STRUCTURED_CSV_AUTHORITIES = frozenset(
    {
        "02_audit/joint_preprocessing_model_registry.csv",
        "02_audit/model_candidate_registry.csv",
        "02_audit/preprocessing_candidate_registry.csv",
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv",
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv",
    }
)


class FreezeError(RuntimeError):
    """A fail-closed selected-PLS protocol-freeze error."""


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Freeze the selected-PLS interpretation protocol only."
    )
    parser.add_argument(
        "--freeze",
        action="store_true",
        help="Explicitly authorize creation of the protocol and hash sidecar.",
    )
    return parser.parse_args()


def validate_relative_path(relative: str) -> PurePosixPath:
    if not relative or "\\" in relative or "\x00" in relative:
        raise FreezeError(f"Unsafe governed relative path: {relative!r}")
    parsed = PurePosixPath(relative)
    if parsed.is_absolute() or any(part in ("", ".", "..") for part in parsed.parts):
        raise FreezeError(f"Unsafe governed relative path: {relative!r}")
    if parsed.as_posix() != relative:
        raise FreezeError(f"Non-canonical governed relative path: {relative!r}")
    return parsed


def is_link_or_reparse(path: Path) -> bool:
    details = path.lstat()
    attributes = getattr(details, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return path.is_symlink() or bool(attributes & reparse_flag)


def path_lexists(path: Path) -> bool:
    return os.path.lexists(os.fspath(path))


def require_regular_file(root: Path, relative: str) -> Path:
    parsed = validate_relative_path(relative)
    path = root.joinpath(*parsed.parts)
    if not path_lexists(path) or is_link_or_reparse(path) or not path.is_file():
        raise FreezeError(f"Required regular file is missing or unsafe: {relative}")
    try:
        path.resolve(strict=True).relative_to(root.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise FreezeError(f"Required file escapes the project root: {relative}") from exc
    return path


def require_safe_directory(path: Path, expected_parent: Path | None = None) -> None:
    if not path_lexists(path) or is_link_or_reparse(path) or not path.is_dir():
        raise FreezeError(f"Required directory is missing or unsafe: {path}")
    if expected_parent is not None:
        try:
            path.resolve(strict=True).relative_to(expected_parent.resolve(strict=True))
        except (OSError, ValueError) as exc:
            raise FreezeError(f"Directory escapes its governed parent: {path}") from exc


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_runtime() -> tuple[Path, Path]:
    root = EXPECTED_PROJECT_ROOT
    require_safe_directory(root)
    audit_dir = root / "02_audit"
    code_dir = root / "08_code"
    require_safe_directory(audit_dir, root)
    require_safe_directory(code_dir, root)
    script_path = require_regular_file(root, SCRIPT_REL)
    if script_path.resolve(strict=True) != Path(__file__).resolve(strict=True):
        raise FreezeError("Script 39 is not running from its exact governed path.")
    if tuple(sys.version_info[:3]) != EXPECTED_PYTHON_VERSION:
        raise FreezeError(f"Unexpected Python version: {sys.version.split()[0]}")
    if not EXPECTED_INTERPRETER.is_file() or not os.path.samefile(
        sys.executable, EXPECTED_INTERPRETER
    ):
        raise FreezeError(f"Unexpected Python interpreter: {sys.executable}")
    return root, script_path


def require_outputs_absent(root: Path) -> None:
    for relative in (PROTOCOL_REL, SIDECAR_REL):
        path = root.joinpath(*validate_relative_path(relative).parts)
        if path_lexists(path):
            raise FreezeError(f"Refusing to overwrite existing output: {path}")


def verify_expected_inputs(root: Path) -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative in sorted(EXPECTED_INPUT_HASHES):
        actual = sha256_file(require_regular_file(root, relative))
        expected = EXPECTED_INPUT_HASHES[relative]
        if actual != expected:
            raise FreezeError(
                f"Governed input hash mismatch for {relative}: "
                f"expected {expected}, observed {actual}"
            )
        observed[relative] = actual
    return observed


def reject_duplicate_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise FreezeError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_nonfinite_constant(token: str) -> None:
    raise FreezeError(f"Non-finite JSON constant is prohibited: {token}")


def load_json_authority(root: Path, relative: str) -> dict[str, Any]:
    if relative not in STRUCTURED_JSON_AUTHORITIES:
        raise FreezeError(f"JSON authority is not allowlisted: {relative}")
    raw = require_regular_file(root, relative).read_bytes()
    try:
        text = raw.decode("utf-8")
        document = json.loads(
            text,
            object_pairs_hook=reject_duplicate_object,
            parse_constant=reject_nonfinite_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise FreezeError(f"Invalid governed JSON: {relative}") from exc
    if not isinstance(document, dict):
        raise FreezeError(f"Governed JSON root is not an object: {relative}")
    return document


def load_csv_authority(root: Path, relative: str) -> tuple[tuple[str, ...], list[dict[str, str]]]:
    if relative not in STRUCTURED_CSV_AUTHORITIES:
        raise FreezeError(f"CSV authority is not allowlisted: {relative}")
    raw = require_regular_file(root, relative).read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FreezeError(f"Invalid UTF-8 governed CSV: {relative}") from exc
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames is None:
        raise FreezeError(f"Governed CSV has no header: {relative}")
    rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise FreezeError(f"Governed CSV has malformed row width: {relative}")
    return tuple(reader.fieldnames), rows


def as_int(value: Any, label: str) -> int:
    if isinstance(value, bool):
        raise FreezeError(f"Boolean is not an integer for {label}")
    try:
        integer = int(value)
    except (TypeError, ValueError) as exc:
        raise FreezeError(f"Invalid integer for {label}: {value!r}") from exc
    if isinstance(value, float) and value != integer:
        raise FreezeError(f"Non-integral numeric value for {label}: {value!r}")
    if isinstance(value, str) and str(integer) != value.strip():
        raise FreezeError(f"Non-canonical integer for {label}: {value!r}")
    return integer


def validate_fold_selection_records(root: Path) -> None:
    selection_rel = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/"
        "outer_selected_configurations.csv"
    )
    header, rows = load_csv_authority(root, selection_rel)
    if header != SELECTION_HEADER or len(rows) != 5:
        raise FreezeError("Consolidated outer-selection schema/count is not exact.")
    by_fold: dict[int, dict[str, str]] = {}
    for row in rows:
        fold = as_int(row["outer_fold"], "outer selection fold")
        if fold in by_fold:
            raise FreezeError("Duplicate consolidated outer-selection fold.")
        by_fold[fold] = row
    if set(by_fold) != set(EXPECTED_ALL_SELECTIONS):
        raise FreezeError("Consolidated outer-selection fold set is not exact.")
    for fold, (pipeline, model, family) in EXPECTED_ALL_SELECTIONS.items():
        row = by_fold[fold]
        expected_joint = f"{pipeline}__{model}"
        checks = {
            "selection_rank": "1",
            "joint_candidate_id": expected_joint,
            "pipeline_id": pipeline,
            "model_config_id": model,
            "model_family": family,
            "selected_after_development_refit": "True",
            "fallback_reason": "",
        }
        if any(row[key] != value for key, value in checks.items()):
            raise FreezeError(f"Outer-fold {fold} consolidated selection changed.")

    refit_rel = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv"
    )
    refit_header, refit_rows = load_csv_authority(root, refit_rel)
    if refit_header != REFIT_HEADER or len(refit_rows) != 5:
        raise FreezeError("Consolidated outer-refit schema/count is not exact.")
    refit_by_fold = {
        as_int(row["outer_fold"], "outer refit fold"): row for row in refit_rows
    }
    if set(refit_by_fold) != set(EXPECTED_ALL_SELECTIONS):
        raise FreezeError("Consolidated outer-refit fold set is not exact.")

    for fold, expected in SELECTED_PLS_FOLDS.items():
        checkpoint_dir = (
            "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
            f"outer_fold_{fold:02d}"
        )
        selection = load_json_authority(root, f"{checkpoint_dir}/outer_selection.json")
        expected_selection = {
            "outer_fold": fold,
            "selected_rank": 1,
            "selected_joint_candidate_id": expected["joint_candidate_id"],
            "selected_pipeline_id": PIPELINE_ID,
            "selected_model_config_id": expected["model_config_id"],
            "fallback_attempt_count": 1,
        }
        if any(selection.get(key) != value for key, value in expected_selection.items()):
            raise FreezeError(f"Fold {fold} selection identity is not exact.")

        refit = load_json_authority(root, f"{checkpoint_dir}/outer_refit_audit.json")
        attempts = refit.get("attempts")
        if refit.get("outer_fold") != fold or not isinstance(attempts, list) or len(attempts) != 1:
            raise FreezeError(f"Fold {fold} refit audit shape is not exact.")
        attempt = attempts[0]
        expected_attempt = {
            "outer_fold": fold,
            "attempt_rank": 1,
            "joint_candidate_id": expected["joint_candidate_id"],
            "pipeline_id": PIPELINE_ID,
            "model_config_id": expected["model_config_id"],
            "development_refit_success": True,
            "outer_prediction_success": True,
            "preprocessing_state_hash": expected["preprocessing_state_hash"],
            "model_state_hash": expected["model_state_hash"],
            "failure_code": "",
            "failure_message": "",
        }
        if not isinstance(attempt, dict) or any(
            attempt.get(key) != value for key, value in expected_attempt.items()
        ):
            raise FreezeError(f"Fold {fold} refit attempt changed.")
        provenance = refit.get("target_provenance")
        if not isinstance(provenance, dict):
            raise FreezeError(f"Fold {fold} target provenance is missing.")
        development_patients = list(expected["development_patient_ids"])
        if (
            provenance.get("allowed_target_patient_ids") != development_patients
            or provenance.get("loaded_target_patient_ids") != development_patients
            or provenance.get("loaded_target_spectrum_count")
            != expected["development_spectrum_count"]
        ):
            raise FreezeError(f"Fold {fold} development-target provenance changed.")

        checkpoint = load_json_authority(root, f"{checkpoint_dir}/checkpoint_state.json")
        lock_rel = f"{checkpoint_dir}/outer_prediction_lock.sha256"
        checkpoint_checks = {
            "outer_fold": fold,
            "status": "COMPLETE_AND_LOCKED",
            "inner_folds_completed": 4,
            "selected_joint_candidate_id": expected["joint_candidate_id"],
            "outer_prediction_count": expected["outer_test_spectrum_count"],
            "outer_prediction_lock_sha256": EXPECTED_INPUT_HASHES[lock_rel],
        }
        if any(checkpoint.get(key) != value for key, value in checkpoint_checks.items()):
            raise FreezeError(f"Fold {fold} checkpoint authority changed.")

        consolidated = refit_by_fold[fold]
        consolidated_checks = {
            "attempt_rank": "1",
            "joint_candidate_id": expected["joint_candidate_id"],
            "pipeline_id": PIPELINE_ID,
            "model_config_id": expected["model_config_id"],
            "development_refit_success": "True",
            "outer_prediction_success": "True",
            "preprocessing_state_hash": expected["preprocessing_state_hash"],
            "model_state_hash": expected["model_state_hash"],
            "failure_code": "",
            "failure_message": "",
        }
        if any(consolidated[key] != value for key, value in consolidated_checks.items()):
            raise FreezeError(f"Fold {fold} consolidated refit record changed.")


def validate_registries_and_environment(root: Path) -> None:
    preprocessing_header, preprocessing_rows = load_csv_authority(
        root, "02_audit/preprocessing_candidate_registry.csv"
    )
    required_preprocessing_fields = {
        "pipeline_id",
        "sg_window_length",
        "sg_polyorder",
        "sg_deriv",
        "sg_delta",
        "sg_mode",
        "emsc_enabled",
        "emsc_polynomial_degree",
        "feature_mean_centering",
        "requires_training_fit",
        "primary_status",
    }
    if not required_preprocessing_fields.issubset(preprocessing_header):
        raise FreezeError("Preprocessing registry schema is missing required fields.")
    pp03 = [row for row in preprocessing_rows if row["pipeline_id"] == PIPELINE_ID]
    if len(pp03) != 1:
        raise FreezeError("PP03 preprocessing registry row is not unique.")
    expected_pp03 = {
        "sg_window_length": "15",
        "sg_polyorder": "1",
        "sg_deriv": "0",
        "sg_delta": "1.0",
        "sg_mode": "interp",
        "emsc_enabled": "True",
        "emsc_polynomial_degree": "6",
        "feature_mean_centering": "True",
        "requires_training_fit": "True",
        "primary_status": "FROZEN_CANDIDATE",
    }
    if any(pp03[0][key] != value for key, value in expected_pp03.items()):
        raise FreezeError("PP03 preprocessing registry definition changed.")

    model_header, model_rows = load_csv_authority(
        root, "02_audit/model_candidate_registry.csv"
    )
    required_model_fields = {
        "model_config_id",
        "model_family",
        "estimator_module",
        "estimator_class",
        "parameter_json",
        "uses_model_specific_scaler",
        "target_scaling",
        "deterministic",
        "primary_status",
    }
    if not required_model_fields.issubset(model_header):
        raise FreezeError("Model registry schema is missing required fields.")
    models = {row["model_config_id"]: row for row in model_rows}
    for fold, expected in SELECTED_PLS_FOLDS.items():
        model_id = str(expected["model_config_id"])
        if model_id not in models:
            raise FreezeError(f"Fold {fold} selected model is absent from registry.")
        row = models[model_id]
        try:
            parameters = json.loads(row["parameter_json"])
        except json.JSONDecodeError as exc:
            raise FreezeError(f"Invalid parameter JSON for {model_id}.") from exc
        exact_parameters = {
            "copy": True,
            "max_iter": 500,
            "n_components": expected["n_components"],
            "scale": False,
            "tol": 1e-6,
        }
        exact_fields = {
            "model_family": "PLSR",
            "estimator_module": "sklearn.cross_decomposition",
            "estimator_class": "PLSRegression",
            "uses_model_specific_scaler": "False",
            "target_scaling": "NONE",
            "deterministic": "True",
            "primary_status": "FROZEN_CANDIDATE",
        }
        if parameters != exact_parameters or any(
            row[key] != value for key, value in exact_fields.items()
        ):
            raise FreezeError(f"Frozen PLS definition changed for {model_id}.")

    joint_header, joint_rows = load_csv_authority(
        root, "02_audit/joint_preprocessing_model_registry.csv"
    )
    required_joint_fields = {
        "joint_candidate_id",
        "pipeline_id",
        "model_config_id",
        "model_family",
        "selectable",
    }
    if not required_joint_fields.issubset(joint_header):
        raise FreezeError("Joint registry schema is missing required fields.")
    joints = {row["joint_candidate_id"]: row for row in joint_rows}
    for fold, expected in SELECTED_PLS_FOLDS.items():
        joint_id = str(expected["joint_candidate_id"])
        row = joints.get(joint_id)
        if row is None or (
            row["pipeline_id"] != PIPELINE_ID
            or row["model_config_id"] != expected["model_config_id"]
            or row["model_family"] != "PLSR"
            or row["selectable"] != "True"
        ):
            raise FreezeError(f"Joint candidate definition changed for fold {fold}.")

    environment = load_json_authority(
        root, "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json"
    )
    expected_versions = {
        "numpy": "2.2.6",
        "pandas": "2.3.3",
        "scikit_learn": "1.7.2",
        "scipy": "1.15.3",
    }
    expected_thread_environment = {
        "BLIS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
    }
    if (
        environment.get("executable") != str(EXPECTED_INTERPRETER)
        or environment.get("python") != "3.10.11"
        or environment.get("software_versions") != expected_versions
        or environment.get("thread_environment") != expected_thread_environment
        or environment.get("threadpool_limit") != 1
        or environment.get("run_manifest_sha256")
        != EXPECTED_INPUT_HASHES[
            "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json"
        ]
    ):
        raise FreezeError("Frozen Phase A Python environment changed.")

    preprocessing_config = load_json_authority(root, "02_audit/preprocessing_config.json")
    if preprocessing_config.get("expected_axis_length") != RAMAN_VARIABLE_COUNT:
        raise FreezeError("Frozen preprocessing axis length changed.")
    pipeline_rows = preprocessing_config.get("pipelines")
    if not isinstance(pipeline_rows, list):
        raise FreezeError("Frozen preprocessing pipeline list is missing.")
    selected_pipeline = [
        row for row in pipeline_rows
        if isinstance(row, dict) and row.get("pipeline_id") == PIPELINE_ID
    ]
    if len(selected_pipeline) != 1 or (
        selected_pipeline[0].get("emsc_enabled") is not True
        or selected_pipeline[0].get("feature_mean_centering") is not True
        or selected_pipeline[0].get("uses_all_940_raman_variables") is not True
    ):
        raise FreezeError("Frozen PP03 preprocessing configuration changed.")

    model_config = load_json_authority(root, "02_audit/model_selection_config.json")
    configurations = model_config.get("model_configurations")
    if not isinstance(configurations, list):
        raise FreezeError("Frozen model configuration list is missing.")
    config_by_id = {
        row.get("model_config_id"): row for row in configurations if isinstance(row, dict)
    }
    for fold, expected in SELECTED_PLS_FOLDS.items():
        row = config_by_id.get(expected["model_config_id"])
        expected_json = json.dumps(
            {
                "copy": True,
                "max_iter": 500,
                "n_components": expected["n_components"],
                "scale": False,
                "tol": 1e-6,
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        if (
            not isinstance(row, dict)
            or row.get("model_family") != "PLSR"
            or row.get("parameter_json") != expected_json
            or row.get("uses_model_specific_scaler") is not False
        ):
            raise FreezeError(f"Frozen model config JSON changed for fold {fold}.")


def parse_frozen_manifest(raw: bytes, label: str) -> dict[str, str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FreezeError(f"Non-ASCII frozen manifest: {label}") from exc
    entries: dict[str, str] = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise FreezeError(f"Malformed frozen manifest line in {label}: {line!r}")
        digest, relative = match.groups()
        validate_relative_path(relative)
        if relative in entries:
            raise FreezeError(f"Duplicate frozen manifest member in {label}: {relative}")
        entries[relative] = digest
    if not entries:
        raise FreezeError(f"Empty frozen manifest: {label}")
    return entries


def validate_binding_manifests(root: Path) -> None:
    script20 = "08_code/20_run_nested_cv_phase_a.py"
    preprocessing_script = "08_code/raman_preprocessing.py"
    model_script = "08_code/raman_models.py"
    run_manifest_rel = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json"
    )
    for fold in sorted(SELECTED_PLS_FOLDS):
        checkpoint_dir = (
            "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
            f"outer_fold_{fold:02d}"
        )
        lock_rel = f"{checkpoint_dir}/outer_prediction_lock.sha256"
        lock = parse_frozen_manifest(
            require_regular_file(root, lock_rel).read_bytes(), lock_rel
        )
        expected_bindings = {
            f"{checkpoint_dir}/outer_selection.json": EXPECTED_INPUT_HASHES[
                f"{checkpoint_dir}/outer_selection.json"
            ],
            f"{checkpoint_dir}/outer_refit_audit.json": EXPECTED_INPUT_HASHES[
                f"{checkpoint_dir}/outer_refit_audit.json"
            ],
            run_manifest_rel: EXPECTED_INPUT_HASHES[run_manifest_rel],
            script20: EXPECTED_INPUT_HASHES[script20],
            preprocessing_script: EXPECTED_INPUT_HASHES[preprocessing_script],
            model_script: EXPECTED_INPUT_HASHES[model_script],
            "02_audit/participant_disjoint_validation_hashes.sha256": EXPECTED_INPUT_HASHES[
                "02_audit/participant_disjoint_validation_hashes.sha256"
            ],
            "02_audit/preprocessing_protocol_hashes.sha256": EXPECTED_INPUT_HASHES[
                "02_audit/preprocessing_protocol_hashes.sha256"
            ],
            "02_audit/preprocessing_implementation_hashes.sha256": EXPECTED_INPUT_HASHES[
                "02_audit/preprocessing_implementation_hashes.sha256"
            ],
            "02_audit/model_protocol_hashes.sha256": EXPECTED_INPUT_HASHES[
                "02_audit/model_protocol_hashes.sha256"
            ],
            "02_audit/model_implementation_hashes.sha256": EXPECTED_INPUT_HASHES[
                "02_audit/model_implementation_hashes.sha256"
            ],
        }
        if any(lock.get(path) != digest for path, digest in expected_bindings.items()):
            raise FreezeError(f"Fold {fold} lock binding changed.")
        prediction_member = f"{checkpoint_dir}/outer_predictions_unreferenced.csv"
        if prediction_member not in lock:
            raise FreezeError(f"Fold {fold} lock lacks its opaque prediction member.")

    outer_lock_manifest_rel = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/"
        "outer_prediction_lock_manifest.json"
    )
    outer_lock_manifest = load_json_authority(root, outer_lock_manifest_rel)
    fold_locks = outer_lock_manifest.get("outer_fold_locks")
    if not isinstance(fold_locks, dict):
        raise FreezeError("Final outer-fold lock map is missing.")
    for fold in sorted(SELECTED_PLS_FOLDS):
        lock_rel = (
            "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
            f"outer_fold_{fold:02d}/outer_prediction_lock.sha256"
        )
        if fold_locks.get(str(fold)) != EXPECTED_INPUT_HASHES[lock_rel]:
            raise FreezeError(f"Final lock manifest binding changed for fold {fold}.")

    phase_hashes_rel = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256"
    )
    phase_hashes = parse_frozen_manifest(
        require_regular_file(root, phase_hashes_rel).read_bytes(), phase_hashes_rel
    )
    for relative in (
        run_manifest_rel,
        "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json",
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv",
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv",
        outer_lock_manifest_rel,
    ):
        if phase_hashes.get(relative) != EXPECTED_INPUT_HASHES[relative]:
            raise FreezeError(f"Phase A final hash binding changed: {relative}")

    run_manifest = load_json_authority(root, run_manifest_rel)
    source_hashes = run_manifest.get("source_hashes")
    if not isinstance(source_hashes, dict):
        raise FreezeError("Phase A run-manifest source hashes are missing.")
    for relative in (
        "01_raw_extracted/metadata.csv",
        "01_raw_extracted/raman_axis.npy",
        "01_raw_extracted/spectra.npy",
        "02_audit/joint_preprocessing_model_registry.csv",
        "02_audit/model_candidate_registry.csv",
        "02_audit/model_fit_apply_contract.csv",
        "02_audit/model_selection_config.json",
        "02_audit/participant_disjoint_outer_fold_manifest.csv",
        "02_audit/preprocessing_candidate_registry.csv",
        "02_audit/preprocessing_config.json",
        "02_audit/preprocessing_fit_apply_contract.csv",
        preprocessing_script,
        model_script,
    ):
        if source_hashes.get(relative) != EXPECTED_INPUT_HASHES[relative]:
            raise FreezeError(f"Run-manifest source binding changed: {relative}")
    if run_manifest.get("execution_script_hash") != EXPECTED_INPUT_HASHES[script20]:
        raise FreezeError("Run-manifest Script 20 binding changed.")


def validate_all_zero_counters() -> None:
    counters = {
        "model_fit_or_refit": MODEL_FIT_OR_REFIT_COUNT,
        "preprocessing_fit_or_transform": PREPROCESSING_FIT_OR_TRANSFORM_COUNT,
        "prediction_generation": PREDICTION_GENERATION_COUNT,
        "prediction_content_parse": PREDICTION_CONTENT_PARSE_COUNT,
        "target_value_parse": TARGET_VALUE_PARSE_COUNT,
        "spectra_array_load": SPECTRA_ARRAY_LOAD_COUNT,
        "raman_axis_array_load": RAMAN_AXIS_ARRAY_LOAD_COUNT,
        "coefficient_extraction_or_calculation": COEFFICIENT_EXTRACTION_OR_CALCULATION_COUNT,
        "new_statistic_calculation": NEW_STATISTIC_CALCULATION_COUNT,
        "performance_calculation": PERFORMANCE_CALCULATION_COUNT,
        "phase_b_c_d_access": PHASE_B_C_D_ACCESS_COUNT,
    }
    nonzero = {name: value for name, value in counters.items() if value != 0}
    if nonzero:
        raise FreezeError(f"Unauthorized operation counter is nonzero: {nonzero}")


def protocol_text() -> str:
    authority_rows = "\n".join(
        f"| `{relative}` | `{EXPECTED_INPUT_HASHES[relative]}` |"
        for relative in sorted(EXPECTED_INPUT_HASHES)
    )
    fold_rows: list[str] = []
    for fold in sorted(SELECTED_PLS_FOLDS):
        record = SELECTED_PLS_FOLDS[fold]
        fold_rows.append(
            "| "
            f"{fold} | `{PIPELINE_ID}` | `{record['model_config_id']}` | "
            f"{record['n_components']} | `{record['preprocessing_state_hash']}` | "
            f"`{record['model_state_hash']}` |"
        )
    folds_table = "\n".join(fold_rows)
    development_rows: list[str] = []
    for fold in sorted(SELECTED_PLS_FOLDS):
        record = SELECTED_PLS_FOLDS[fold]
        development = ",".join(str(value) for value in record["development_patient_ids"])
        outer_test = ",".join(str(value) for value in record["outer_test_patient_ids"])
        development_rows.append(
            f"| {fold} | `{development}` | {record['development_spectrum_count']} | "
            f"`{outer_test}` |"
        )
    development_table = "\n".join(development_rows)

    return f"""# Selected Phase A PLS Reconstruction and Interpretation Protocol

Protocol version: {PROTOCOL_VERSION}  
Protocol date: {PROTOCOL_DATE}  
Status: frozen before reconstruction, coefficient extraction, visualization, or descriptive analysis

## Purpose and scientific identity

This protocol prospectively governs a narrow deterministic reconstruction and descriptive interpretation of only the two Phase A outer-development refits that originally selected PLSR. This is not a new model-selection experiment. This is not a new predictive-performance experiment. It does not change, repair, replace, validate, or extend Phase A. Phase A predictions and headline performance remain frozen and untouched.

Exactly two later reconstruction fits may be authorized: outer fold 4 and outer fold 5. No PLS model may be created for outer folds 1, 2, or 3. No candidate may be reselected, tuned, substituted, ranked, or explored. No fallback may be attempted.

## Exact selected estimators and original state-hash gates

| Outer fold | Preprocessing | Model | `n_components` | Original `preprocessing_state_hash` | Original `model_state_hash` |
|---:|---|---|---:|---|---|
{folds_table}

Both estimators are `sklearn.cross_decomposition.PLSRegression(scale=False, copy=True, max_iter=500, tol=1e-6)`. They have no model-specific scaler. The preprocessing candidate is Savitzky-Golay window 15, polynomial order 1, derivative 0, `delta=1.0`, `mode='interp'`, then a training-partition sixth-order EMSC reference and training-partition feature mean centering.

## Exact reconstruction cohorts

| Outer fold | Exact 28 development patients | Development spectra | Excluded seven outer-test patients |
|---:|---|---:|---|
{development_table}

A later implementation may reconstruct only the two original `OUTER_DEVELOPMENT_REFIT` operations. It must use the exact frozen source bytes, fold membership, development-only target rows, stable spectrum-ID ordering, float64 numerical path, implementation modules, model configuration, Python environment, and one-thread policy recorded below. It may parse `patient_id` first and then parse `glucose_mmol_L` only for the exact relevant development-patient rows. It must never materialize an excluded outer-test target or use an outer-test spectrum.

The reconstructed preprocessor's `shared_state_hash` and reconstructed regressor's `complete_model_state_hash` must exactly equal the original governed values in the table before any coefficient is accepted, saved, mapped, visualized, or summarized. Any state-hash mismatch requires an immediate STOP before coefficient access or output publication. No tolerance, repair, alternate version, fallback, approximate match, or post-hoc adjustment is allowed.

Original validation or test predictions must not be regenerated or compared. The prediction method must not be called. No Phase A headline metric may be recalculated. No reference/prediction comparison or predictive-performance calculation is authorized. No Phase B, Phase C, or Phase D model or artifact may be accessed.

## Primary coefficient object and Raman-axis mapping

The primary interpretation object is the final PLS regression coefficient vector `coef_`. Under the frozen scikit-learn 1.7.2 single-target contract, its accepted estimator shape is exactly `(940, 1)`; select column zero without transpose, silent flattening, reshaping, or orientation guessing. The resulting object must contain exactly 940 finite scalar coefficients. Save the exact float64 values without rounding, thresholding, clipping, smoothing, or sign manipulation.

The coefficient at governed zero-based position `j` maps one-to-one to `01_raw_extracted/raman_axis.npy[j]`. Before mapping, the axis must pass its frozen raw-byte hash gate and later execution must require shape `(940,)`, finite values, strictly increasing order, and unchanged index order. Script 39 itself does not load the axis array.

Each coefficient is a slope in its fold-specific transformed feature space, after Savitzky-Golay smoothing, spectrum-specific EMSC, and fold-specific feature centering. It is not a coefficient on raw Raman intensity, not a direct raw-spectrum effect, and not a causal or biochemical effect. Fold 4 and fold 5 have separately fitted EMSC references and centering vectors, different preprocessing-state hashes, different development cohorts, and different component counts. Their coefficients are not assumed numerically exchangeable in raw spectral space. The common axis/order permits positional descriptive comparison only.

PP03 includes the spectrum-specific transform `(x - additive_polynomial_baseline) / b`; therefore this protocol does not authorize a single simple back-projection of `coef_` into a raw-intensity coefficient curve.

## Prohibited latent-component analysis

No component-by-component analysis is authorized. Do not extract, save, compare, align, sign-flip, correlate, rank, plot, or interpret `x_weights_`, `x_loadings_`, `x_scores_`, rotations, y-side component attributes, latent components, or equivalent component-level objects. Fold 4 has six components and fold 5 has two; their supervised latent bases have sign/basis ambiguity, and none is needed for the primary `coef_` interpretation. This ambiguity applies to latent components and must not be misattributed to the final regression coefficient vector.

## Authorized within-fold coefficient material

After both state hashes for a fold match exactly, later execution may save that fold's exact signed `coef_` vector, its exact absolute-coefficient vector, and the one-to-one Raman-axis mapping. Within-fold visualization may show only signed coefficient versus Raman shift and absolute coefficient magnitude versus Raman shift. No smoothing, interpolation, aggregation, thresholding, peak picking, annotation, or alternate rescaling is allowed.

For fold `f` and position `j`, define only:

`u_fj = abs(c_fj) / max_l(abs(c_fl))`, for `l = 1,...,940`.

Normalization is calculated separately within each fold. Every coefficient and the denominator must be finite, and the denominator must be strictly positive; otherwise STOP.

## Authorized two-fold descriptive summaries

Only the following cross-fold descriptive stability diagnostics are authorized, using the same 940 governed positions. They are not inferential.

1. Pearson correlation of the two signed coefficient vectors. Use the raw signed vectors and the exact product-moment formula `sum((c4-mean(c4))*(c5-mean(c5))) / sqrt(sum((c4-mean(c4))^2)*sum((c5-mean(c5))^2))`. A zero or non-finite denominator requires STOP.
2. Spearman correlation of the two absolute coefficient vectors. Assign average ranks for exact ties separately to each raw absolute vector, then apply the same product-moment formula to the two rank vectors. Return only the coefficient; no p-value may be calculated.
3. Sign agreement fraction `A = (1/940) * sum_j I[sign(c4_j) == sign(c5_j)]`. Use literal sign, with exact zero mapped to zero, no tolerance, and no excluded position.
4. Top-k absolute-variable overlap for fixed `k = 20, 50, 100`. For each fold, order positions by descending absolute coefficient and then ascending governed zero-based axis index. Let `T_f(k)` be the first `k` indices. Report only `O_k = size(T_4(k) intersection T_5(k)) / k`; do not substitute Jaccard, an overlap count, or data-dependent `k`.
5. Exploratory consensus importance `q_j = (u_4j + u_5j) / 2`, with equal fold weight at every one of 940 positions.

No p-value or confidence interval is authorized. Do not bootstrap, permute, resample, redraw, test a hypothesis, or calculate an uncertainty interval. Do not calculate any other coefficient, stability, performance, subgroup, spectral-band, peak, cross-phase, or inferential statistic. VIP, selectivity ratio, SHAP, permutation importance, alternate normalization, performance weighting, sample weighting, band aggregation, peak detection, and outcome correlation are prohibited.

Consensus importance is exploratory only. It is not a fitted model, a pooled coefficient, a Phase A-wide importance estimate, a performance-weighted summary, or evidence of validation, robustness, reproducibility, or generalizability. Neighboring smoothed Raman variables are not independent observations, and all findings are conditioned on the original inner-CV selections.

## Interpretation and biochemical restrictions

This is not a five-fold stability analysis and must not be called one. It cannot support a claim of Phase A-wide coefficient stability. It cannot establish a mechanism, biochemical causality, a glucose Raman signature, clinical validity, or general spectral importance.

Do not assign a Raman band, peak, molecule, biochemical mechanism, or glucose identity in this stage. No band may be labeled glucose-specific solely because its coefficient magnitude is high. Biochemical band matching is reserved for a later separately frozen protocol supported by a prospectively documented literature/source table with citations, wavenumber ranges, uncertainty, and non-post-hoc matching rules. Coefficient results must not be used to choose literature labels.

## Exact governed source paths and raw-byte SHA-256 values

The exact project root is `{EXPECTED_PROJECT_ROOT}`. Every path below is project-relative to that root. A later protocol-freeze or interpretation implementation must verify every required raw-byte hash before parsing an authority or importing project code. Missing, unsafe, unexpected, or hash-mismatched sources require STOP.

| Governed source path | SHA-256 |
|---|---|
{authority_rows}

The exact reconstruction environment is `{EXPECTED_INTERPRETER}`, Python 3.10.11, NumPy 2.2.6, pandas 2.3.3, SciPy 1.15.3, and scikit-learn 1.7.2. The six recorded numerical thread environment variables and the runtime threadpool limit are all exactly one. An environment mismatch is a blocking failure, not a warning.

The Phase A prediction locks are authenticated only as frozen authority bytes in this protocol-freeze stage. Script 39 does not traverse or parse their prediction members. It does not open the consolidated prediction CSV or any Phase A performance-result JSON. Those governed artifacts remain outside the interpretation input set and unchanged.

## Later execution and output governance

Script 39 freezes this protocol only. It creates exactly `02_audit/selected_pls_interpretation_protocol.md` and `02_audit/selected_pls_interpretation_protocol_hashes.sha256`, refuses overwrite, writes the protocol first and the sidecar last, and includes exactly the protocol and Script 39 in the sidecar. The sidecar excludes itself to avoid a circular hash.

Script 39 performs zero model fits/refits, preprocessing fits/transforms, predictions, target-value parses, spectra/axis array loads, coefficient operations, performance calculations, and new statistics. A separate later implementation source and exact output schema must be independently audited before reconstruction or interpretation is executed. No coefficient or interpretation output path is created by Script 39.

{EXPECTED_MACHINE_BLOCK}
"""


def validate_protocol(raw: bytes) -> None:
    if not raw or raw.startswith(b"\xef\xbb\xbf") or b"\r" in raw or not raw.endswith(b"\n"):
        raise FreezeError("Generated protocol is not canonical UTF-8 with LF endings.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FreezeError("Generated protocol is not valid UTF-8.") from exc
    if text.count(MACHINE_START) != 1 or text.count(MACHINE_END) != 1:
        raise FreezeError("Protocol machine-contract delimiters are not unique.")
    if EXPECTED_MACHINE_BLOCK not in text:
        raise FreezeError("Protocol machine-contract block is not exact.")
    for snippet in REQUIRED_PROTOCOL_SNIPPETS:
        if snippet not in text:
            raise FreezeError(f"Required protocol clause is missing: {snippet}")
    for relative, digest in EXPECTED_INPUT_HASHES.items():
        expected_row = f"| `{relative}` | `{digest}` |"
        if text.count(expected_row) != 1:
            raise FreezeError(f"Protocol authority row is missing or duplicated: {relative}")
    for fold, expected in SELECTED_PLS_FOLDS.items():
        for digest_key in ("preprocessing_state_hash", "model_state_hash"):
            if text.count(str(expected[digest_key])) != 2:
                raise FreezeError(
                    f"Fold {fold} {digest_key} is missing or unexpectedly repeated."
                )


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise FreezeError("Script 39 source does not parse.") from exc
    forbidden_imports = {
        "joblib",
        "numpy",
        "pandas",
        "pickle",
        "scipy",
        "sklearn",
        "subprocess",
        "threadpoolctl",
    }
    forbidden_calls = {
        "compile",
        "corrcoef",
        "cov",
        "eval",
        "exec",
        "fit",
        "fit_transform",
        "genfromtxt",
        "inverse_transform",
        "load",
        "loadtxt",
        "mean",
        "median",
        "partial_fit",
        "pearsonr",
        "percentile",
        "predict",
        "quantile",
        "rankdata",
        "spearmanr",
        "std",
        "transform",
        "var",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots = {alias.name.split(".", 1)[0] for alias in node.names}
            if roots & forbidden_imports:
                raise FreezeError(f"Forbidden Script 39 import: {sorted(roots & forbidden_imports)}")
        elif isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".", 1)[0]
            if root in forbidden_imports:
                raise FreezeError(f"Forbidden Script 39 import: {root}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                call_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                call_name = node.func.attr
            else:
                call_name = ""
            if call_name in forbidden_calls:
                raise FreezeError(f"Forbidden Script 39 operation call: {call_name}")
    validate_all_zero_counters()
    return hashlib.sha256(raw).hexdigest()


def canonical_sidecar(protocol_hash: str, script_hash: str) -> bytes:
    members = {PROTOCOL_REL: protocol_hash, SCRIPT_REL: script_hash}
    lines = [f"{members[relative]}  {relative}" for relative in sorted(members)]
    return ("\n".join(lines) + "\n").encode("ascii")


def parse_canonical_sidecar(raw: bytes) -> dict[str, str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FreezeError("Selected-PLS sidecar is not ASCII.") from exc
    if not text or not text.endswith("\n") or "\r" in text:
        raise FreezeError("Selected-PLS sidecar does not use canonical LF endings.")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise FreezeError(f"Malformed selected-PLS sidecar line: {line!r}")
        digest, relative = match.groups()
        validate_relative_path(relative)
        if relative in entries or previous is not None and relative <= previous:
            raise FreezeError("Selected-PLS sidecar is duplicate or unsorted.")
        entries[relative] = digest
        previous = relative
    if set(entries) != {PROTOCOL_REL, SCRIPT_REL}:
        raise FreezeError("Selected-PLS sidecar membership is not exact.")
    return entries


def file_identity(path: Path) -> tuple[int, int]:
    details = path.stat()
    return int(details.st_dev), int(details.st_ino)


def owned_artifact_matches(path: Path, artifact: OwnedArtifact) -> bool:
    try:
        return (
            path_lexists(path)
            and not is_link_or_reparse(path)
            and path.is_file()
            and file_identity(path) == artifact.identity
            and path.read_bytes() == artifact.expected_bytes
            and sha256_file(path) == artifact.sha256
        )
    except (OSError, FreezeError):
        return False


def write_staged_file(path: Path, content: bytes) -> OwnedArtifact:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        view = memoryview(content)
        written = 0
        while written < len(content):
            count = os.write(descriptor, view[written:])
            if count <= 0:
                raise FreezeError("Staged write did not make progress.")
            written += count
        os.fsync(descriptor)
        details = os.fstat(descriptor)
        identity = int(details.st_dev), int(details.st_ino)
    finally:
        os.close(descriptor)
    artifact = OwnedArtifact(
        identity=identity,
        expected_bytes=content,
        sha256=hashlib.sha256(content).hexdigest(),
    )
    if not owned_artifact_matches(path, artifact):
        raise FreezeError("Staged output failed ownership/byte/hash validation.")
    return artifact


def publish_link(staged: Path, final: Path, artifact: OwnedArtifact) -> None:
    if path_lexists(final):
        raise FreezeError(f"Refusing to overwrite output during publication: {final}")
    try:
        os.link(staged, final)
    except FileExistsError as exc:
        raise FreezeError(f"Refusing to overwrite output during publication: {final}") from exc
    if not owned_artifact_matches(final, artifact):
        raise FreezeError(f"Published output failed ownership validation: {final}")


def remove_owned(path: Path, artifact: OwnedArtifact) -> None:
    if not path_lexists(path):
        return
    if not owned_artifact_matches(path, artifact):
        raise FreezeError(f"Refusing to remove an unproven artifact: {path}")
    path.unlink()


def run_freeze(root: Path, script_path: Path) -> tuple[str, str, str]:
    require_outputs_absent(root)
    before = verify_expected_inputs(root)
    validate_fold_selection_records(root)
    validate_registries_and_environment(root)
    validate_binding_manifests(root)
    validate_all_zero_counters()

    script_hash = validate_script_source(script_path)
    protocol_raw = protocol_text().encode("utf-8")
    validate_protocol(protocol_raw)
    protocol_hash = hashlib.sha256(protocol_raw).hexdigest()
    sidecar_raw = canonical_sidecar(protocol_hash, script_hash)
    if parse_canonical_sidecar(sidecar_raw) != {
        PROTOCOL_REL: protocol_hash,
        SCRIPT_REL: script_hash,
    }:
        raise FreezeError("Canonical selected-PLS sidecar construction failed.")

    if verify_expected_inputs(root) != before:
        raise FreezeError("A governed input changed during freeze validation.")
    if sha256_file(script_path) != script_hash:
        raise FreezeError("Script 39 changed during freeze validation.")
    require_outputs_absent(root)

    audit_dir = root / "02_audit"
    staging = Path(tempfile.mkdtemp(prefix=".selected_pls_protocol_", dir=audit_dir))
    require_safe_directory(staging, audit_dir)
    staging_identity = file_identity(staging)
    staged_protocol = staging / Path(PROTOCOL_REL).name
    staged_sidecar = staging / Path(SIDECAR_REL).name
    final_protocol = root / PROTOCOL_REL
    final_sidecar = root / SIDECAR_REL
    protocol_artifact: OwnedArtifact | None = None
    sidecar_artifact: OwnedArtifact | None = None
    protocol_published = False
    sidecar_published = False
    try:
        protocol_artifact = write_staged_file(staged_protocol, protocol_raw)
        sidecar_artifact = write_staged_file(staged_sidecar, sidecar_raw)
        validate_protocol(staged_protocol.read_bytes())
        if parse_canonical_sidecar(staged_sidecar.read_bytes()) != {
            PROTOCOL_REL: protocol_hash,
            SCRIPT_REL: script_hash,
        }:
            raise FreezeError("Staged selected-PLS sidecar is invalid.")
        if verify_expected_inputs(root) != before or sha256_file(script_path) != script_hash:
            raise FreezeError("A governed authority changed before publication.")
        require_outputs_absent(root)

        publish_link(staged_protocol, final_protocol, protocol_artifact)
        protocol_published = True
        publish_link(staged_sidecar, final_sidecar, sidecar_artifact)
        sidecar_published = True

        if not owned_artifact_matches(final_protocol, protocol_artifact):
            raise FreezeError("Published protocol changed.")
        if not owned_artifact_matches(final_sidecar, sidecar_artifact):
            raise FreezeError("Published sidecar changed.")
        validate_protocol(final_protocol.read_bytes())
        final_entries = parse_canonical_sidecar(final_sidecar.read_bytes())
        if final_entries != {
            PROTOCOL_REL: sha256_file(final_protocol),
            SCRIPT_REL: sha256_file(script_path),
        }:
            raise FreezeError("Published sidecar member hashes are invalid.")
        if final_sidecar.stat().st_mtime_ns < final_protocol.stat().st_mtime_ns:
            raise FreezeError("Selected-PLS sidecar was not written last.")
        if verify_expected_inputs(root) != before or sha256_file(script_path) != script_hash:
            raise FreezeError("A governed authority changed during publication.")
        validate_all_zero_counters()
        return protocol_hash, script_hash, sidecar_artifact.sha256
    except BaseException:
        cleanup_errors: list[str] = []
        for final, artifact, published in (
            (final_sidecar, sidecar_artifact, sidecar_published),
            (final_protocol, protocol_artifact, protocol_published),
        ):
            if published and artifact is not None and path_lexists(final):
                try:
                    remove_owned(final, artifact)
                except Exception as cleanup_error:
                    cleanup_errors.append(str(cleanup_error))
        if cleanup_errors:
            raise FreezeError("; ".join(cleanup_errors))
        raise
    finally:
        for staged, artifact in (
            (staged_sidecar, sidecar_artifact),
            (staged_protocol, protocol_artifact),
        ):
            if artifact is not None and path_lexists(staged):
                try:
                    remove_owned(staged, artifact)
                except Exception:
                    pass
        try:
            if (
                path_lexists(staging)
                and not is_link_or_reparse(staging)
                and staging.is_dir()
                and file_identity(staging) == staging_identity
                and not any(staging.iterdir())
            ):
                staging.rmdir()
        except OSError:
            pass


def print_inert_summary() -> None:
    print("SELECTED PLS INTERPRETATION PROTOCOL FREEZER")
    print()
    print("Status: INERT")
    print("Action: none; pass --freeze only after independent source audit")
    print("Models fitted/refitted: 0")
    print("Coefficients calculated: 0")
    print("New statistics calculated: 0")
    print("STOP")


def print_freeze_summary(
    status: str,
    protocol_hash: str,
    script_hash: str,
    sidecar_hash: str,
    error: str | None = None,
) -> None:
    print("SELECTED PLS INTERPRETATION PROTOCOL FREEZE")
    print()
    print(f"Status: {status}")
    print(f"Protocol SHA-256: {protocol_hash}")
    print(f"Script 39 SHA-256: {script_hash}")
    print(f"Sidecar SHA-256: {sidecar_hash}")
    print("Models fitted/refitted: 0")
    print("Coefficients calculated: 0")
    print("New statistics calculated: 0")
    if error is not None:
        print(f"ERROR: {error}")
    print("STOP")


def main() -> int:
    args = parse_args()
    if not args.freeze:
        print_inert_summary()
        return 0

    protocol_hash = "NOT_CREATED"
    script_hash = "UNAVAILABLE"
    sidecar_hash = "NOT_CREATED"
    try:
        root, script_path = verify_runtime()
        script_hash = sha256_file(script_path)
        protocol_hash, script_hash, sidecar_hash = run_freeze(root, script_path)
    except Exception as exc:
        print_freeze_summary(
            "FAIL", protocol_hash, script_hash, sidecar_hash, str(exc)
        )
        return 1
    print_freeze_summary("PASS", protocol_hash, script_hash, sidecar_hash)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
