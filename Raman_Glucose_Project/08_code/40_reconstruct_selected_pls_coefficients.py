"""Governed deterministic reconstruction of the two selected Phase A PLS models.

This source is inert unless --reconstruct is supplied. The reconstruction path
authenticates the frozen protocol and Phase A authorities, reconstructs only
outer folds 4 and 5 on their exact development partitions, requires exact
original state hashes, extracts only coef_, and publishes only the four
authorized artifacts through an exclusive staging transaction.

The development-row ordering, target-isolation procedure, preprocessing API,
regressor API, and state-hash semantics are reused unchanged from the raw-hash
governed Phase A sources 20_run_nested_cv_phase_a.py, raman_preprocessing.py,
and raman_models.py.

Script 40 never calls a prediction method and never directly accesses a latent
component attribute. The governed regressor internally hashes its original
fitted state attributes during fit; Script 40 reads only the resulting
complete_model_state_hash and, after both fold gates pass, coef_.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib
import json
import math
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
SCRIPT_RELATIVE = "08_code/40_reconstruct_selected_pls_coefficients.py"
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

OUTPUT_DIRECTORY_RELATIVE = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/"
    "selected_pls_interpretation/reconstruction"
)
OUTPUT_PARENT_RELATIVE = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/"
    "selected_pls_interpretation"
)
COEFFICIENT_FILES = {
    4: "fold_04_coefficients.csv",
    5: "fold_05_coefficients.csv",
}
AUDIT_FILENAME = "selected_pls_reconstruction_audit.json"
SIDECAR_FILENAME = "selected_pls_reconstruction_hashes.sha256"
AUTHORIZED_OUTPUT_FILENAMES = (
    COEFFICIENT_FILES[4],
    COEFFICIENT_FILES[5],
    AUDIT_FILENAME,
    SIDECAR_FILENAME,
)
COEFFICIENT_HEADER = ("axis_index", "raman_shift_cm_1", "coefficient")

PIPELINE_ID = "PP03_SG15P1_EMSC6_MC"
FIT_STAGE = "OUTER_DEVELOPMENT_REFIT"
RAMAN_VARIABLE_COUNT = 940
TOTAL_SPECTRUM_COUNT = 4341
EXPECTED_PYTHON = "3.10.11"
EXPECTED_VERSIONS = {
    "numpy": "2.2.6",
    "pandas": "2.3.3",
    "scipy": "1.15.3",
    "scikit_learn": "1.7.2",
}
THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)
EXPECTED_THREAD_ENVIRONMENT = {name: "1" for name in THREAD_VARIABLES}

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

# Every governed raw-byte source named by the frozen protocol is pinned here.
# Fold prediction locks are authenticated as opaque authority bytes; their
# prediction members are never opened or traversed by Script 40.
EXPECTED_AUTHORITY_HASHES = {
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
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_04/checkpoint_state.json"
    ): "452c816e0e1a89c1db399a849e3bf15fc2f0b44b15bad15924e829697ba65c96",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_04/outer_prediction_lock.sha256"
    ): "e3593b4cef3170c0fa346dd6629298492523da7a97acb81e23c194cf60d11edf",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_04/outer_refit_audit.json"
    ): "b3e3712d9cc7ebd94dc4ad1b843c3b99ffbd755753d2523141822ee36b70bff0",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_04/outer_selection.json"
    ): "7367a54856bcdacb71018c1edb8ac0f0f48594b0862b24bfdaf5d2b346cadf8c",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_05/checkpoint_state.json"
    ): "db4d48ccd6e40bcc71fab033379e0d176954acbe7a172b2390344dc3c78c65bd",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_05/outer_prediction_lock.sha256"
    ): "92d2bdf2893b9026dd9b98c2db3235bebb4ea8430e9e9683717bf1811033458b",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_05/outer_refit_audit.json"
    ): "81b7b15ed08111afa4bcc2165f798886736d551906e089a6f4093e41a0ccdb03",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
        "outer_fold_05/outer_selection.json"
    ): "0d15fd3af417ea5093d9ed476fce614e1f6685ea095734c502330ca169b2222a",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json"
    ): "546be81ea83cebd1be90bdad44266b4913f080179ad41769514d42e9d05c1339",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/"
        "outer_prediction_lock_manifest.json"
    ): "3803942ef3d55d5e7ebf2eee35f6fcbc7e64fe49db63687a84937e1092bc282d",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv"
    ): "142b228c06ffbf8968b43034833e075b9184bf1dcd968c7d9eee36613532991a",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/"
        "outer_selected_configurations.csv"
    ): "9b147ed1895c0ba442380a493cefc9aa0a7a875170fd4dde0b8041262a47604d",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256"
    ): "46fa37c16e4c40e7135606ca0188a212b3d962810db66d91a265065bde3c764d",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json"
    ): "d0688f8b60cd156aacb81193314df310e89145994871695cc0dd87d0fe804623",
    "08_code/20_run_nested_cv_phase_a.py": (
        "b16d9412237f712de5646ec0d97651a29b537fdb9d8082f725b67aafbd82e94d"
    ),
    "08_code/raman_models.py": (
        "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
    ),
    "08_code/raman_preprocessing.py": (
        "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0"
    ),
    PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
    PROTOCOL_SIDECAR_RELATIVE: EXPECTED_PROTOCOL_SIDECAR_HASH,
    SCRIPT_39_RELATIVE: EXPECTED_SCRIPT_39_HASH,
    AMENDMENT_01_RELATIVE: EXPECTED_AMENDMENT_01_HASH,
    AMENDMENT_01_SIDECAR_RELATIVE: EXPECTED_AMENDMENT_01_SIDECAR_HASH,
    SCRIPT_39A_RELATIVE: EXPECTED_SCRIPT_39A_HASH,
}

EXPECTED_PROTOCOL_SIDECAR_BYTES = (
    f"{EXPECTED_PROTOCOL_HASH}  {PROTOCOL_RELATIVE}\n"
    f"{EXPECTED_SCRIPT_39_HASH}  {SCRIPT_39_RELATIVE}\n"
).encode("ascii")

EXPECTED_AMENDMENT_01_SIDECAR_BYTES = (
    f"{EXPECTED_AMENDMENT_01_HASH}  {AMENDMENT_01_RELATIVE}\n"
    f"{EXPECTED_SCRIPT_39A_HASH}  {SCRIPT_39A_RELATIVE}\n"
).encode("ascii")

PROTOCOL_AUTHORITY_CHAIN = (
    PROTOCOL_RELATIVE,
    PROTOCOL_SIDECAR_RELATIVE,
    SCRIPT_39_RELATIVE,
    AMENDMENT_01_RELATIVE,
    AMENDMENT_01_SIDECAR_RELATIVE,
    SCRIPT_39A_RELATIVE,
)

FOLD_SPECS = {
    4: {
        "joint_candidate_id": "PP03_SG15P1_EMSC6_MC__PLS_N06",
        "model_config_id": "PLS_N06",
        "n_components": 6,
        "development_patient_ids": (
            1, 2, 5, 6, 7, 8, 10, 11, 13, 15, 16, 17, 18, 20,
            21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35,
        ),
        "development_spectrum_count": 3498,
        "excluded_outer_test_patient_ids": (3, 4, 9, 12, 14, 19, 25),
        "expected_preprocessing_state_hash": (
            "be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae"
        ),
        "expected_model_state_hash": (
            "15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843"
        ),
    },
    5: {
        "joint_candidate_id": "PP03_SG15P1_EMSC6_MC__PLS_N02",
        "model_config_id": "PLS_N02",
        "n_components": 2,
        "development_patient_ids": (
            2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16,
            17, 19, 21, 22, 23, 24, 25, 27, 28, 29, 31, 32, 33, 35,
        ),
        "development_spectrum_count": 3397,
        "excluded_outer_test_patient_ids": (1, 7, 18, 20, 26, 30, 34),
        "expected_preprocessing_state_hash": (
            "161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068"
        ),
        "expected_model_state_hash": (
            "2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c"
        ),
    },
}

EXPECTED_ALL_SELECTIONS = {
    1: ("PP00_RAW_MC", "DUMMY_MEAN", "MEAN_ONLY"),
    2: ("PP01_SG15P1_MC", "RIDGE_A0100", "RIDGE"),
    3: ("PP01_SG15P1_MC", "SVR_C01_E02", "RBF_SVR"),
    4: (PIPELINE_ID, "PLS_N06", "PLSR"),
    5: (PIPELINE_ID, "PLS_N02", "PLSR"),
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

OPERATION_COUNTERS = {
    "preprocessing_fit_calls": 0,
    "preprocessing_transform_calls": 0,
    "model_fit_calls": 0,
    "prediction_calls": 0,
    "performance_calculations": 0,
    "phase_b_c_d_access": 0,
    "latent_component_access": 0,
    "coefficient_extractions": 0,
    "statistical_calculations": 0,
}

FORBIDDEN_LATENT_ATTRIBUTES = frozenset(
    {
        "x_weights_",
        "x_loadings_",
        "x_scores_",
        "x_rotations_",
        "y_weights_",
        "y_loadings_",
        "y_scores_",
        "y_rotations_",
    }
)


class ReconstructionError(RuntimeError):
    """A fail-closed selected-PLS reconstruction error."""


@dataclass(frozen=True)
class OwnedArtifact:
    identity: tuple[int, int]
    expected_bytes: bytes
    sha256: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Reconstruct the two frozen selected Phase A PLS estimators and "
            "extract their governed coefficients."
        )
    )
    parser.add_argument(
        "--reconstruct",
        action="store_true",
        help="Explicitly authorize the governed reconstruction path.",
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
        raise ReconstructionError(f"Non-canonical governed path: {relative}")
    candidate = PurePosixPath(relative)
    if (
        candidate.is_absolute()
        or not candidate.parts
        or any(part in {"", ".", ".."} for part in candidate.parts)
    ):
        raise ReconstructionError(f"Unsafe governed path: {relative}")
    return candidate


def require_safe_directory(path: Path, expected_parent: Path | None = None) -> None:
    if not path.is_dir() or is_link_or_reparse(path):
        raise ReconstructionError(f"Unsafe or missing directory: {path}")
    if expected_parent is not None and path.parent != expected_parent:
        raise ReconstructionError(f"Unexpected directory parent: {path}")


def require_regular_file(root: Path, relative: str) -> Path:
    normalized = validate_relative_path(relative)
    path = root.joinpath(*normalized.parts)
    cursor = root
    for part in normalized.parts[:-1]:
        cursor = cursor / part
        if not cursor.is_dir() or is_link_or_reparse(cursor):
            raise ReconstructionError(f"Unsafe governed parent: {cursor}")
    if not path.is_file() or is_link_or_reparse(path):
        raise ReconstructionError(f"Missing or unsafe governed file: {relative}")
    details = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise ReconstructionError(f"Governed file is not singly linked: {relative}")
    if not same_path(path.resolve(strict=True), path):
        raise ReconstructionError(f"Governed file resolved unexpectedly: {relative}")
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


def reject_duplicate_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ReconstructionError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_nonfinite_constant(token: str) -> None:
    raise ReconstructionError(f"Non-finite JSON constant is prohibited: {token}")


def load_json_authority(root: Path, relative: str) -> dict[str, Any]:
    path = require_regular_file(root, relative)
    try:
        value = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=reject_duplicate_object,
            parse_constant=reject_nonfinite_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReconstructionError(f"Invalid governed JSON: {relative}") from exc
    if not isinstance(value, dict):
        raise ReconstructionError(f"Governed JSON root must be an object: {relative}")
    return value


def load_csv_authority(
    root: Path, relative: str
) -> tuple[tuple[str, ...], list[dict[str, str]]]:
    path = require_regular_file(root, relative)
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or len(set(reader.fieldnames)) != len(
            reader.fieldnames
        ):
            raise ReconstructionError(f"Invalid governed CSV header: {relative}")
        rows = list(reader)
    if any(None in row for row in rows):
        raise ReconstructionError(f"Malformed governed CSV row: {relative}")
    return tuple(reader.fieldnames), rows


def as_exact_int(value: Any, label: str) -> int:
    if isinstance(value, bool):
        raise ReconstructionError(f"{label} must be an integer.")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value and (
        value.isdigit() or (value.startswith("-") and value[1:].isdigit())
    ):
        return int(value)
    raise ReconstructionError(f"{label} must be an exact integer.")


def configure_and_verify_runtime_prefix() -> None:
    if platform.python_version() != EXPECTED_PYTHON:
        raise ReconstructionError("Python version differs from the frozen environment.")
    if not EXPECTED_INTERPRETER.is_file() or not same_path(
        Path(sys.executable), EXPECTED_INTERPRETER
    ):
        raise ReconstructionError("Interpreter differs from the frozen environment.")
    for name in THREAD_VARIABLES:
        os.environ[name] = "1"
    if {name: os.environ.get(name) for name in THREAD_VARIABLES} != (
        EXPECTED_THREAD_ENVIRONMENT
    ):
        raise ReconstructionError("One-thread environment could not be established.")


def require_outputs_absent(root: Path) -> None:
    output_parent = root.joinpath(*PurePosixPath(OUTPUT_PARENT_RELATIVE).parts)
    output_directory = root.joinpath(
        *PurePosixPath(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    if path_lexists(output_directory):
        raise ReconstructionError(
            "Reconstruction output directory already exists; overwrite is prohibited."
        )
    for name in AUTHORIZED_OUTPUT_FILENAMES:
        if path_lexists(output_directory / name):
            raise ReconstructionError(f"Authorized output already exists: {name}")
    if path_lexists(output_parent) and (
        not output_parent.is_dir() or is_link_or_reparse(output_parent)
    ):
        raise ReconstructionError("Interpretation output parent is unsafe.")


def forbidden_phase_path_fragments() -> tuple[str, str, str]:
    return (
        "05_modeling/" + "phase_" + "b",
        "05_modeling/" + "phase_" + "c",
        "06_diagnostics/" + "phase_" + "d",
    )


def verify_authority_hashes(root: Path) -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_AUTHORITY_HASHES.items():
        path = require_regular_file(root, relative)
        actual = sha256_file(path)
        observed[relative] = actual
        if actual != expected:
            raise ReconstructionError(
                f"Governed raw-byte SHA-256 mismatch: {relative}"
            )
    sidecar = require_regular_file(root, PROTOCOL_SIDECAR_RELATIVE).read_bytes()
    if sidecar != EXPECTED_PROTOCOL_SIDECAR_BYTES:
        raise ReconstructionError("Frozen protocol sidecar bytes changed.")
    amendment_sidecar = require_regular_file(
        root, AMENDMENT_01_SIDECAR_RELATIVE
    ).read_bytes()
    if amendment_sidecar != EXPECTED_AMENDMENT_01_SIDECAR_BYTES:
        raise ReconstructionError("Frozen Amendment 01 sidecar bytes changed.")
    if len(EXPECTED_AUTHORITY_HASHES) != 44:
        raise ReconstructionError("Governed authority membership changed.")
    if any(
        fragment in relative.lower()
        for relative in EXPECTED_AUTHORITY_HASHES
        for fragment in forbidden_phase_path_fragments()
    ):
        raise ReconstructionError("Cross-phase authority access is prohibited.")
    return observed


def verify_prepublication_integrity(
    root: Path,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    reauthenticated_hashes = verify_authority_hashes(root)
    if reauthenticated_hashes != initially_authenticated_hashes:
        raise ReconstructionError(
            "A governed authority changed during reconstruction."
        )
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if sha256_file(script_path) != initially_authenticated_script_hash:
        raise ReconstructionError("Script 40 changed during reconstruction.")


def validate_selection_and_refit_authorities(root: Path) -> None:
    selection_relative = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/"
        "outer_selected_configurations.csv"
    )
    header, rows = load_csv_authority(root, selection_relative)
    if header != SELECTION_HEADER or len(rows) != 5:
        raise ReconstructionError("Frozen consolidated selection schema changed.")
    by_fold: dict[int, dict[str, str]] = {}
    for row in rows:
        fold = as_exact_int(row["outer_fold"], "selection outer_fold")
        if fold in by_fold:
            raise ReconstructionError("Duplicate consolidated selection fold.")
        by_fold[fold] = row
    if set(by_fold) != set(EXPECTED_ALL_SELECTIONS):
        raise ReconstructionError("Consolidated selection fold coverage changed.")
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
            raise ReconstructionError(f"Frozen selection changed for fold {fold}.")

    refit_relative = (
        "05_modeling/participant_disjoint_nested_cv_phase_a/"
        "outer_refit_audit.csv"
    )
    header, rows = load_csv_authority(root, refit_relative)
    if header != REFIT_HEADER or len(rows) != 5:
        raise ReconstructionError("Frozen consolidated refit schema changed.")
    by_fold = {}
    for row in rows:
        fold = as_exact_int(row["outer_fold"], "refit outer_fold")
        if fold in by_fold:
            raise ReconstructionError("Duplicate consolidated refit fold.")
        by_fold[fold] = row
    if set(by_fold) != {1, 2, 3, 4, 5}:
        raise ReconstructionError("Consolidated refit fold coverage changed.")

    for fold, spec in FOLD_SPECS.items():
        consolidated = by_fold[fold]
        expected_consolidated = {
            "attempt_rank": "1",
            "joint_candidate_id": spec["joint_candidate_id"],
            "pipeline_id": PIPELINE_ID,
            "model_config_id": spec["model_config_id"],
            "development_refit_success": "True",
            "outer_prediction_success": "True",
            "preprocessing_state_hash": spec[
                "expected_preprocessing_state_hash"
            ],
            "model_state_hash": spec["expected_model_state_hash"],
            "failure_code": "",
            "failure_message": "",
        }
        if any(
            consolidated[key] != value
            for key, value in expected_consolidated.items()
        ):
            raise ReconstructionError(f"Frozen refit changed for fold {fold}.")

        checkpoint_base = (
            "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/"
            f"outer_fold_{fold:02d}"
        )
        selection = load_json_authority(
            root, f"{checkpoint_base}/outer_selection.json"
        )
        if (
            selection.get("outer_fold") != fold
            or selection.get("selected_rank") != 1
            or selection.get("fallback_attempt_count") != 1
            or selection.get("selected_joint_candidate_id")
            != spec["joint_candidate_id"]
            or selection.get("selected_pipeline_id") != PIPELINE_ID
            or selection.get("selected_model_config_id")
            != spec["model_config_id"]
        ):
            raise ReconstructionError(f"Fold {fold} selection lock changed.")
        ranking = selection.get("ranking")
        if (
            not isinstance(ranking, list)
            or not ranking
            or not isinstance(ranking[0], dict)
            or ranking[0].get("selection_rank") != 1
            or ranking[0].get("joint_candidate_id")
            != spec["joint_candidate_id"]
        ):
            raise ReconstructionError(f"Fold {fold} selected ranking changed.")

        refit = load_json_authority(root, f"{checkpoint_base}/outer_refit_audit.json")
        provenance = refit.get("target_provenance")
        attempts = refit.get("attempts")
        if (
            refit.get("outer_fold") != fold
            or not isinstance(provenance, dict)
            or not isinstance(attempts, list)
            or len(attempts) != 1
            or not isinstance(attempts[0], dict)
        ):
            raise ReconstructionError(f"Fold {fold} refit authority changed.")
        expected_patients = list(spec["development_patient_ids"])
        if (
            provenance.get("allowed_target_patient_ids") != expected_patients
            or provenance.get("loaded_target_patient_ids") != expected_patients
            or provenance.get("loaded_target_spectrum_count")
            != spec["development_spectrum_count"]
        ):
            raise ReconstructionError(f"Fold {fold} target provenance changed.")
        attempt = attempts[0]
        expected_attempt = {
            "outer_fold": fold,
            "attempt_rank": 1,
            "joint_candidate_id": spec["joint_candidate_id"],
            "pipeline_id": PIPELINE_ID,
            "model_config_id": spec["model_config_id"],
            "development_refit_success": True,
            "outer_prediction_success": True,
            "preprocessing_state_hash": spec[
                "expected_preprocessing_state_hash"
            ],
            "model_state_hash": spec["expected_model_state_hash"],
            "failure_code": "",
            "failure_message": "",
        }
        if any(attempt.get(key) != value for key, value in expected_attempt.items()):
            raise ReconstructionError(f"Fold {fold} refit attempt changed.")

        checkpoint = load_json_authority(
            root, f"{checkpoint_base}/checkpoint_state.json"
        )
        lock_relative = f"{checkpoint_base}/outer_prediction_lock.sha256"
        if (
            checkpoint.get("outer_fold") != fold
            or checkpoint.get("status") != "COMPLETE_AND_LOCKED"
            or checkpoint.get("inner_folds_completed") != 4
            or checkpoint.get("selected_joint_candidate_id")
            != spec["joint_candidate_id"]
            or checkpoint.get("outer_prediction_lock_sha256")
            != EXPECTED_AUTHORITY_HASHES[lock_relative]
        ):
            raise ReconstructionError(f"Fold {fold} checkpoint authority changed.")


def validate_registries_and_environment_authority(root: Path) -> None:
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
        raise ReconstructionError("Preprocessing registry schema changed.")
    pp03 = [
        row for row in preprocessing_rows if row["pipeline_id"] == PIPELINE_ID
    ]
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
    if len(pp03) != 1 or any(
        pp03[0][key] != value for key, value in expected_pp03.items()
    ):
        raise ReconstructionError("Frozen PP03 registry definition changed.")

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
        raise ReconstructionError("Model registry schema changed.")
    models = {row["model_config_id"]: row for row in model_rows}
    for fold, spec in FOLD_SPECS.items():
        model_id = spec["model_config_id"]
        row = models.get(model_id)
        if row is None:
            raise ReconstructionError(f"Selected model is absent for fold {fold}.")
        try:
            parameters = json.loads(
                row["parameter_json"],
                object_pairs_hook=reject_duplicate_object,
                parse_constant=reject_nonfinite_constant,
            )
        except json.JSONDecodeError as exc:
            raise ReconstructionError(f"Invalid parameters for {model_id}.") from exc
        expected_parameters = {
            "copy": True,
            "max_iter": 500,
            "n_components": spec["n_components"],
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
        if parameters != expected_parameters or any(
            row[key] != value for key, value in exact_fields.items()
        ):
            raise ReconstructionError(f"Frozen PLS definition changed for {model_id}.")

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
        raise ReconstructionError("Joint registry schema changed.")
    joints = {row["joint_candidate_id"]: row for row in joint_rows}
    for fold, spec in FOLD_SPECS.items():
        row = joints.get(spec["joint_candidate_id"])
        if row is None or (
            row["pipeline_id"] != PIPELINE_ID
            or row["model_config_id"] != spec["model_config_id"]
            or row["model_family"] != "PLSR"
            or row["selectable"] != "True"
        ):
            raise ReconstructionError(f"Joint candidate changed for fold {fold}.")

    environment = load_json_authority(
        root,
        "05_modeling/participant_disjoint_nested_cv_phase_a/environment.json",
    )
    if (
        environment.get("executable") != str(EXPECTED_INTERPRETER)
        or environment.get("python") != EXPECTED_PYTHON
        or environment.get("software_versions") != EXPECTED_VERSIONS
        or environment.get("thread_environment") != EXPECTED_THREAD_ENVIRONMENT
        or environment.get("threadpool_limit") != 1
        or environment.get("run_manifest_sha256")
        != EXPECTED_AUTHORITY_HASHES[
            "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json"
        ]
    ):
        raise ReconstructionError("Frozen Phase A environment authority changed.")

    preprocessing_config = load_json_authority(
        root, "02_audit/preprocessing_config.json"
    )
    if preprocessing_config.get("expected_axis_length") != RAMAN_VARIABLE_COUNT:
        raise ReconstructionError("Preprocessing axis contract changed.")
    pipelines = preprocessing_config.get("pipelines")
    selected_pipeline = (
        [
            row
            for row in pipelines
            if isinstance(row, dict) and row.get("pipeline_id") == PIPELINE_ID
        ]
        if isinstance(pipelines, list)
        else []
    )
    if len(selected_pipeline) != 1 or (
        selected_pipeline[0].get("emsc_enabled") is not True
        or selected_pipeline[0].get("feature_mean_centering") is not True
        or selected_pipeline[0].get("uses_all_940_raman_variables") is not True
    ):
        raise ReconstructionError("Frozen PP03 preprocessing config changed.")

    model_config = load_json_authority(root, "02_audit/model_selection_config.json")
    configurations = model_config.get("model_configurations")
    if not isinstance(configurations, list):
        raise ReconstructionError("Frozen model configuration list changed.")
    config_by_id = {
        row.get("model_config_id"): row
        for row in configurations
        if isinstance(row, dict)
    }
    for fold, spec in FOLD_SPECS.items():
        row = config_by_id.get(spec["model_config_id"])
        expected_json = json.dumps(
            {
                "copy": True,
                "max_iter": 500,
                "n_components": spec["n_components"],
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
            raise ReconstructionError(f"Model config changed for fold {fold}.")


def validate_script_source(script_path: Path) -> str:
    raw = script_path.read_bytes()
    try:
        tree = ast.parse(raw, filename=str(script_path))
    except SyntaxError as exc:
        raise ReconstructionError("Script 40 source is not valid Python.") from exc

    forbidden_call_names = {
        "predict",
        "corrcoef",
        "pearsonr",
        "spearmanr",
        "bootstrap",
        "permutation_test",
        "mean_absolute_error",
        "mean_squared_error",
    }
    forbidden_method_names = {
        "predict",
        "corr",
        "rank",
        "quantile",
        "percentile",
    }
    fit_receivers: list[str] = []
    coefficient_accesses = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_LATENT_ATTRIBUTES:
                raise ReconstructionError(
                    f"Latent-component access is prohibited: {node.attr}"
                )
            if node.attr == "coef_":
                coefficient_accesses += 1
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in forbidden_call_names:
                raise ReconstructionError(
                    f"Unauthorized call exists in Script 40: {node.func.id}"
                )
            if isinstance(node.func, ast.Attribute):
                if node.func.attr in forbidden_method_names:
                    raise ReconstructionError(
                        f"Unauthorized method exists in Script 40: {node.func.attr}"
                    )
                if node.func.attr == "fit" and isinstance(node.func.value, ast.Name):
                    fit_receivers.append(node.func.value.id)

    if sorted(fit_receivers) != ["preprocessor", "regressor"]:
        raise ReconstructionError("Script 40 fit-call surface changed.")
    if coefficient_accesses != 1:
        raise ReconstructionError("Script 40 coefficient-access surface changed.")
    source_text = raw.decode("utf-8")
    if "--reconstruct" not in source_text or "if not arguments.reconstruct:" not in (
        source_text
    ):
        raise ReconstructionError("Explicit reconstruction gate is missing.")
    if any(path in source_text.lower() for path in forbidden_phase_path_fragments()):
        raise ReconstructionError("A prohibited cross-phase path exists in source.")
    return sha256_bytes(raw)


def import_frozen_scientific_stack(root: Path) -> dict[str, Any]:
    for name in ("numpy", "pandas", "scipy", "sklearn"):
        if name in sys.modules:
            raise ReconstructionError(
                "Scientific stack was imported before governed hash gates."
            )

    np = importlib.import_module("numpy")
    pd = importlib.import_module("pandas")
    scipy = importlib.import_module("scipy")
    sklearn = importlib.import_module("sklearn")
    threadpoolctl = importlib.import_module("threadpoolctl")

    observed_versions = {
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }
    if observed_versions != EXPECTED_VERSIONS:
        raise ReconstructionError("Scientific package versions differ from Phase A.")

    code_directory = root / "08_code"
    if os.fspath(code_directory) not in sys.path:
        sys.path.insert(0, os.fspath(code_directory))
    preprocessing_module = importlib.import_module("raman_preprocessing")
    model_module = importlib.import_module("raman_models")
    if not same_path(
        Path(preprocessing_module.__file__),
        root / "08_code" / "raman_preprocessing.py",
    ) or not same_path(
        Path(model_module.__file__), root / "08_code" / "raman_models.py"
    ):
        raise ReconstructionError("Governed implementation import resolved elsewhere.")

    pool_info = threadpoolctl.threadpool_info()
    if not pool_info or any(item.get("num_threads") != 1 for item in pool_info):
        raise ReconstructionError("Numerical thread pools are not exactly one-thread.")

    return {
        "np": np,
        "pd": pd,
        "threadpool_limits": threadpoolctl.threadpool_limits,
        "threadpool_info": threadpoolctl.threadpool_info,
        "RamanPreprocessor": preprocessing_module.RamanPreprocessor,
        "FrozenRamanRegressor": model_module.FrozenRamanRegressor,
        "versions": observed_versions,
        "pool_info": pool_info,
    }


def load_allowed_targets(
    metadata_path: Path, allowed_patient_ids: set[int]
) -> tuple[dict[str, float], dict[str, Any]]:
    """Exact Phase A target-isolation procedure from Script 20 lines 148-160."""
    targets: dict[str, float] = {}
    loaded_patients: set[int] = set()
    with metadata_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or not {
            "spectrum_id",
            "patient_id",
            "glucose_mmol_L",
        }.issubset(reader.fieldnames):
            raise ReconstructionError("Metadata target schema changed.")
        for row in reader:
            patient_id = int(float(row["patient_id"]))
            if patient_id not in allowed_patient_ids:
                continue
            spectrum_id = row["spectrum_id"]
            if spectrum_id in targets:
                raise ReconstructionError("Duplicate allowed target identity.")
            value = float(row["glucose_mmol_L"])
            if not math.isfinite(value):
                raise ReconstructionError("Development target is non-finite.")
            targets[spectrum_id] = value
            loaded_patients.add(patient_id)
    if loaded_patients != allowed_patient_ids:
        raise ReconstructionError("Development target provenance mismatch.")
    provenance = {
        "allowed_target_patient_ids": sorted(allowed_patient_ids),
        "loaded_target_patient_ids": sorted(loaded_patients),
        "loaded_target_spectrum_count": len(targets),
    }
    return targets, provenance


def validate_inner_fold_authority(pd: Any, root: Path) -> None:
    inner = pd.read_csv(
        root / "02_audit" / "participant_disjoint_inner_fold_manifest.csv",
        float_precision="round_trip",
    )
    required = {
        "outer_fold",
        "patient_id",
        "outer_role",
        "inner_validation_fold",
    }
    if not required.issubset(inner.columns) or len(inner) != 175:
        raise ReconstructionError("Inner fold manifest schema or row count changed.")
    for fold, spec in FOLD_SPECS.items():
        block = inner[inner["outer_fold"].astype(int) == fold]
        development = sorted(
            block.loc[
                block["outer_role"].astype(str) == "DEVELOPMENT", "patient_id"
            ]
            .astype(int)
            .tolist()
        )
        excluded = sorted(
            block.loc[
                block["outer_role"].astype(str) == "TEST", "patient_id"
            ]
            .astype(int)
            .tolist()
        )
        if (
            development != list(spec["development_patient_ids"])
            or excluded != list(spec["excluded_outer_test_patient_ids"])
        ):
            raise ReconstructionError(f"Inner fold cohort changed for fold {fold}.")


def validate_outer_manifest(pd: Any, np: Any, root: Path) -> Any:
    outer = pd.read_csv(
        root / "02_audit" / "participant_disjoint_outer_fold_manifest.csv",
        usecols=[
            "spectrum_id",
            "source_row",
            "patient_id",
            "analysis_day",
            "timestamp_raw",
            "outer_test_fold",
        ],
        float_precision="round_trip",
    )
    if tuple(outer.columns) != (
        "spectrum_id",
        "source_row",
        "patient_id",
        "analysis_day",
        "timestamp_raw",
        "outer_test_fold",
    ):
        raise ReconstructionError("Outer manifest target-free schema changed.")
    if len(outer) != TOTAL_SPECTRUM_COUNT:
        raise ReconstructionError("Outer manifest row count changed.")
    if not outer["spectrum_id"].astype(str).is_unique:
        raise ReconstructionError("Outer manifest spectrum identities are not unique.")
    numeric_source = pd.to_numeric(outer["source_row"], errors="raise").to_numpy(
        dtype=np.float64
    )
    numeric_patient = pd.to_numeric(outer["patient_id"], errors="raise").to_numpy(
        dtype=np.float64
    )
    numeric_fold = pd.to_numeric(
        outer["outer_test_fold"], errors="raise"
    ).to_numpy(dtype=np.float64)
    if (
        not np.isfinite(numeric_source).all()
        or not np.isfinite(numeric_patient).all()
        or not np.isfinite(numeric_fold).all()
        or not np.all(numeric_source == np.floor(numeric_source))
        or not np.all(numeric_patient == np.floor(numeric_patient))
        or not np.all(numeric_fold == np.floor(numeric_fold))
    ):
        raise ReconstructionError("Outer manifest integer fields changed.")
    source_rows = numeric_source.astype(np.int64)
    if not np.array_equal(np.sort(source_rows), np.arange(TOTAL_SPECTRUM_COUNT)):
        raise ReconstructionError("Outer manifest source-row coverage changed.")
    outer = outer.copy()
    outer["source_row"] = source_rows
    outer["patient_id"] = numeric_patient.astype(np.int64)
    outer["outer_test_fold"] = numeric_fold.astype(np.int64)
    if set(outer["patient_id"].tolist()) != set(range(1, 36)):
        raise ReconstructionError("Outer manifest patient cohort changed.")
    return outer


def prepare_fold_membership(outer: Any, fold: int) -> Any:
    spec = FOLD_SPECS[fold]
    development = set(spec["development_patient_ids"])
    excluded = set(spec["excluded_outer_test_patient_ids"])
    if (
        development.intersection(excluded)
        or development.union(excluded) != set(range(1, 36))
        or len(development) != 28
        or len(excluded) != 7
    ):
        raise ReconstructionError(f"Frozen cohort constants changed for fold {fold}.")
    development_meta = outer[outer["patient_id"].isin(development)]
    excluded_meta = outer[outer["patient_id"].isin(excluded)]
    if (
        set(development_meta["patient_id"].astype(int).tolist()) != development
        or set(excluded_meta["patient_id"].astype(int).tolist()) != excluded
        or len(development_meta) != spec["development_spectrum_count"]
        or set(excluded_meta["outer_test_fold"].astype(int).tolist()) != {fold}
    ):
        raise ReconstructionError(f"Outer manifest cohort changed for fold {fold}.")
    ordered = development_meta.sort_values("spectrum_id", kind="mergesort")
    if (
        len(ordered) != spec["development_spectrum_count"]
        or not ordered["spectrum_id"].astype(str).is_unique
        or not ordered["source_row"].astype(int).is_unique
    ):
        raise ReconstructionError(f"Development identity coverage changed for fold {fold}.")
    return ordered


def load_model_configurations(pd: Any, root: Path) -> dict[str, dict[str, Any]]:
    models = pd.read_csv(
        root / "02_audit" / "model_candidate_registry.csv",
        float_precision="round_trip",
    )
    if "model_config_id" not in models.columns:
        raise ReconstructionError("Model registry schema is incomplete.")
    selected: dict[str, dict[str, Any]] = {}
    for fold, spec in FOLD_SPECS.items():
        block = models[
            models["model_config_id"].astype(str) == spec["model_config_id"]
        ]
        if len(block) != 1:
            raise ReconstructionError(f"Model registry row changed for fold {fold}.")
        record = block.iloc[0].to_dict()
        if (
            str(record.get("model_family")) != "PLSR"
            or bool(record.get("uses_model_specific_scaler")) is not False
        ):
            raise ReconstructionError(f"Selected model contract changed for fold {fold}.")
        selected[spec["model_config_id"]] = record
    return selected


def reconstruct_fold(
    *,
    fold: int,
    ordered_development: Any,
    spectra: Any,
    axis: Any,
    targets: dict[str, float],
    model_configuration: dict[str, Any],
    stack: dict[str, Any],
) -> tuple[Any, dict[str, Any]]:
    np = stack["np"]
    spec = FOLD_SPECS[fold]
    rows = ordered_development["source_row"].to_numpy(dtype=np.int64)
    development_ids = ordered_development["spectrum_id"].to_numpy(dtype=str)
    development_patient_rows = ordered_development["patient_id"].to_numpy(
        dtype=np.int64
    )
    if set(targets) != set(development_ids.tolist()):
        raise ReconstructionError(f"Target identity coverage changed for fold {fold}.")

    # Exact Phase A OUTER_DEVELOPMENT_REFIT materialization and ordering.
    X_development = np.asarray(spectra[rows], dtype=np.float64)
    y_development = np.array(
        [targets[spectrum_id] for spectrum_id in development_ids],
        dtype=np.float64,
    )
    if (
        X_development.shape != (spec["development_spectrum_count"], 940)
        or y_development.shape != (spec["development_spectrum_count"],)
        or not np.isfinite(X_development).all()
        or not np.isfinite(y_development).all()
    ):
        raise ReconstructionError(f"Development arrays changed for fold {fold}.")

    preprocessor = stack["RamanPreprocessor"](
        PIPELINE_ID,
        axis,
        FIT_STAGE,
        fold,
        None,
    )
    OPERATION_COUNTERS["preprocessing_fit_calls"] += 1
    preprocessor.fit(
        X_development,
        development_ids,
        development_patient_rows,
    )
    reconstructed_preprocessing_hash = str(preprocessor.shared_state_hash)
    preprocessing_match = (
        reconstructed_preprocessing_hash
        == spec["expected_preprocessing_state_hash"]
    )
    if not preprocessing_match:
        raise ReconstructionError(
            f"Fold {fold} preprocessing state hash did not reproduce exactly."
        )

    OPERATION_COUNTERS["preprocessing_transform_calls"] += 1
    transformed_development = preprocessor.transform(X_development)
    regressor = stack["FrozenRamanRegressor"](
        model_configuration,
        FIT_STAGE,
        fold,
        None,
    )
    OPERATION_COUNTERS["model_fit_calls"] += 1
    with stack["threadpool_limits"](limits=1):
        current_pools = stack["threadpool_info"]()
        if not current_pools or any(
            item.get("num_threads") != 1 for item in current_pools
        ):
            raise ReconstructionError(
                f"Fold {fold} model fit is not one-thread constrained."
            )
        regressor.fit(
            transformed_development,
            y_development,
            development_ids,
            development_patient_rows,
        )
    reconstructed_model_hash = str(regressor.complete_model_state_hash)
    model_match = reconstructed_model_hash == spec["expected_model_state_hash"]
    if not model_match:
        raise ReconstructionError(
            f"Fold {fold} model state hash did not reproduce exactly."
        )

    fold_audit = {
        "outer_fold": fold,
        "fold_identity": f"OUTER_FOLD_{fold:02d}_OUTER_DEVELOPMENT_REFIT",
        "pipeline_id": PIPELINE_ID,
        "model_config_id": spec["model_config_id"],
        "n_components": spec["n_components"],
        "development_patient_ids": list(spec["development_patient_ids"]),
        "development_spectrum_count": spec["development_spectrum_count"],
        "excluded_outer_test_patient_ids": list(
            spec["excluded_outer_test_patient_ids"]
        ),
        "expected_preprocessing_state_hash": spec[
            "expected_preprocessing_state_hash"
        ],
        "reconstructed_preprocessing_state_hash": reconstructed_preprocessing_hash,
        "preprocessing_hash_match": preprocessing_match,
        "expected_model_state_hash": spec["expected_model_state_hash"],
        "reconstructed_model_state_hash": reconstructed_model_hash,
        "model_hash_match": model_match,
    }
    return regressor, fold_audit


def extract_coefficients_after_all_gates(
    models: dict[int, Any],
    fold_audits: dict[int, dict[str, Any]],
    np: Any,
) -> dict[int, Any]:
    if set(models) != {4, 5} or set(fold_audits) != {4, 5}:
        raise ReconstructionError("Both selected PLS folds did not reconstruct.")
    for fold in (4, 5):
        if (
            fold_audits[fold]["preprocessing_hash_match"] is not True
            or fold_audits[fold]["model_hash_match"] is not True
        ):
            raise ReconstructionError("Both state-hash gates must pass first.")

    accepted: dict[int, Any] = {}
    for fold in (4, 5):
        raw_coefficient = models[fold].estimator.coef_
        OPERATION_COUNTERS["coefficient_extractions"] += 1
        original_shape = tuple(raw_coefficient.shape)
        if (
            not isinstance(raw_coefficient, np.ndarray)
            or original_shape != (1, RAMAN_VARIABLE_COUNT)
            or raw_coefficient.dtype != np.dtype(np.float64)
            or not np.isfinite(raw_coefficient).all()
        ):
            raise ReconstructionError(
                f"Fold {fold} coef_ does not satisfy exact (1, 940) float64 contract."
            )
        coefficient = np.array(
            raw_coefficient[0, :],
            dtype=np.float64,
            copy=True,
            order="C",
        )
        if (
            coefficient.shape != (RAMAN_VARIABLE_COUNT,)
            or coefficient.dtype != np.dtype(np.float64)
            or not np.isfinite(coefficient).all()
        ):
            raise ReconstructionError(f"Fold {fold} coefficient vector is invalid.")
        accepted[fold] = coefficient
        fold_audits[fold]["accepted_coef_original_shape"] = list(original_shape)
        fold_audits[fold]["accepted_coefficient_count"] = len(coefficient)
        fold_audits[fold]["accepted_coefficient_dtype"] = "float64"
    return accepted


def exact_float64_token(value: Any, np: Any) -> str:
    scalar = np.float64(value)
    if not np.isfinite(scalar):
        raise ReconstructionError("Non-finite CSV scalar is prohibited.")
    token = repr(float(scalar))
    restored = np.float64(token)
    if scalar.view(np.uint64).item() != restored.view(np.uint64).item():
        raise ReconstructionError("Float64 text serialization is not exact.")
    return token


def coefficient_csv_bytes(axis: Any, coefficient: Any, np: Any) -> bytes:
    if (
        axis.shape != (RAMAN_VARIABLE_COUNT,)
        or coefficient.shape != (RAMAN_VARIABLE_COUNT,)
    ):
        raise ReconstructionError("Coefficient CSV inputs have invalid shape.")
    lines = [",".join(COEFFICIENT_HEADER)]
    for axis_index in range(RAMAN_VARIABLE_COUNT):
        lines.append(
            ",".join(
                (
                    str(axis_index),
                    exact_float64_token(axis[axis_index], np),
                    exact_float64_token(coefficient[axis_index], np),
                )
            )
        )
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw or raw.count(b"\n") != RAMAN_VARIABLE_COUNT + 1:
        raise ReconstructionError("Coefficient CSV serialization is non-canonical.")
    return raw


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
        raise ReconstructionError("Audit JSON is not canonically serializable.") from exc
    raw = (text + "\n").encode("ascii")
    if b"\r" in raw:
        raise ReconstructionError("Audit JSON must be LF-only.")
    return raw


def canonical_sidecar_bytes(member_hashes: dict[str, str]) -> bytes:
    expected_members = {
        PROTOCOL_RELATIVE,
        AMENDMENT_01_RELATIVE,
        SCRIPT_RELATIVE,
        f"{OUTPUT_DIRECTORY_RELATIVE}/{COEFFICIENT_FILES[4]}",
        f"{OUTPUT_DIRECTORY_RELATIVE}/{COEFFICIENT_FILES[5]}",
        f"{OUTPUT_DIRECTORY_RELATIVE}/{AUDIT_FILENAME}",
    }
    if set(member_hashes) != expected_members:
        raise ReconstructionError("Final sidecar membership changed.")
    lines = []
    for relative in sorted(member_hashes):
        validate_relative_path(relative)
        digest = member_hashes[relative]
        if (
            len(digest) != 64
            or digest != digest.lower()
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise ReconstructionError("Invalid sidecar digest.")
        lines.append(f"{digest}  {relative}")
    raw = ("\n".join(lines) + "\n").encode("ascii")
    if b"\r" in raw:
        raise ReconstructionError("Final sidecar must be LF-only.")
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
                raise ReconstructionError("Staged write did not make progress.")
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
        raise ReconstructionError("Staged file identity was not captured.")
    artifact = OwnedArtifact(identity, content, sha256_bytes(content))
    if not owned_artifact_matches(path, artifact):
        try:
            if path_lexists(path) and file_identity(path) == identity:
                os.unlink(path)
        finally:
            raise ReconstructionError("Staged artifact validation failed.")
    return artifact


def publish_link(staged: Path, final: Path, artifact: OwnedArtifact) -> None:
    if path_lexists(final):
        raise ReconstructionError(f"Refusing to overwrite: {final.name}")
    os.link(staged, final, follow_symlinks=False)
    if not owned_artifact_matches(final, artifact):
        try:
            if path_lexists(final) and file_identity(final) == artifact.identity:
                os.unlink(final)
        finally:
            raise ReconstructionError(
                f"Published artifact validation failed: {final.name}"
            )


def remove_owned(path: Path, artifact: OwnedArtifact) -> None:
    if not path_lexists(path):
        return
    if not owned_artifact_matches(path, artifact):
        raise ReconstructionError(f"Refusing to remove unproven artifact: {path}")
    os.unlink(path)


def directory_identity(path: Path) -> tuple[int, int]:
    details = os.stat(path, follow_symlinks=False)
    if not stat.S_ISDIR(details.st_mode):
        raise ReconstructionError(f"Expected directory: {path}")
    return int(details.st_dev), int(details.st_ino)


def remove_owned_empty_directory(
    path: Path, identity: tuple[int, int] | None
) -> None:
    if identity is None or not path_lexists(path):
        return
    if (
        not path.is_dir()
        or is_link_or_reparse(path)
        or directory_identity(path) != identity
        or any(path.iterdir())
    ):
        raise ReconstructionError(f"Refusing to remove unproven directory: {path}")
    os.rmdir(path)


def publish_outputs(
    root: Path,
    contents: dict[str, bytes],
    *,
    initially_authenticated_hashes: dict[str, str],
    initially_authenticated_script_hash: str,
) -> None:
    if tuple(contents) != AUTHORIZED_OUTPUT_FILENAMES:
        raise ReconstructionError("Output publication order or membership changed.")
    phase_a_root = (
        root / "05_modeling" / "participant_disjoint_nested_cv_phase_a"
    )
    require_safe_directory(phase_a_root, root / "05_modeling")
    output_parent = root.joinpath(*PurePosixPath(OUTPUT_PARENT_RELATIVE).parts)
    output_directory = root.joinpath(
        *PurePosixPath(OUTPUT_DIRECTORY_RELATIVE).parts
    )
    require_outputs_absent(root)

    parent_created = False
    parent_identity: tuple[int, int] | None = None
    output_identity: tuple[int, int] | None = None
    staged: dict[str, tuple[Path, OwnedArtifact]] = {}
    published: dict[str, tuple[Path, OwnedArtifact]] = {}
    success = False
    try:
        if not path_lexists(output_parent):
            os.mkdir(output_parent, 0o700)
            parent_created = True
            parent_identity = directory_identity(output_parent)
        else:
            require_safe_directory(output_parent, phase_a_root)
        if path_lexists(output_directory):
            raise ReconstructionError("Output directory appeared during publication.")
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

        # Sidecar is linked last. All bytes were staged and verified first.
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
            raise ReconstructionError("Unexpected output member after publication.")
        for name, (final_path, artifact) in published.items():
            if not owned_artifact_matches(final_path, artifact):
                raise ReconstructionError(f"Final output changed: {name}")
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
            if parent_created:
                try:
                    remove_owned_empty_directory(output_parent, parent_identity)
                except Exception as exc:
                    cleanup_errors.append(exc)
            if cleanup_errors and sys.exc_info()[0] is None:
                raise ReconstructionError("Transactional cleanup failed.")


def build_audit(
    *,
    script_hash: str,
    observed_authority_hashes: dict[str, str],
    environment: dict[str, Any],
    fold_audits: dict[int, dict[str, Any]],
    coefficient_hashes: dict[int, str],
) -> dict[str, Any]:
    expected_counters = {
        "preprocessing_fit_calls": 2,
        "preprocessing_transform_calls": 2,
        "model_fit_calls": 2,
        "prediction_calls": 0,
        "performance_calculations": 0,
        "phase_b_c_d_access": 0,
        "latent_component_access": 0,
        "coefficient_extractions": 2,
        "statistical_calculations": 0,
    }
    if OPERATION_COUNTERS != expected_counters:
        raise ReconstructionError("Operation counters violate the frozen boundary.")
    folds = []
    for fold in (4, 5):
        record = dict(fold_audits[fold])
        record["coefficient_file"] = COEFFICIENT_FILES[fold]
        record["coefficient_file_sha256"] = coefficient_hashes[fold]
        folds.append(record)
    return {
        "status": "PASS",
        "protocol_sha256": EXPECTED_PROTOCOL_HASH,
        "protocol_authority_chain": {
            relative: observed_authority_hashes[relative]
            for relative in PROTOCOL_AUTHORITY_CHAIN
        },
        "script_40_sha256": script_hash,
        "environment": environment,
        "folds": folds,
        "governed_source_hashes": {
            key: observed_authority_hashes[key]
            for key in sorted(observed_authority_hashes)
        },
        "operation_counters": dict(OPERATION_COUNTERS),
        "prediction_calls": 0,
        "performance_calculations": 0,
        "phase_b_c_d_access": 0,
        "latent_component_access": 0,
    }


def run_reconstruction() -> tuple[str, dict[str, str]]:
    root = PROJECT_ROOT
    require_safe_directory(root)
    if not same_path(root.resolve(strict=True), PROJECT_ROOT):
        raise ReconstructionError("Project root resolved unexpectedly.")
    script_path = require_regular_file(root, SCRIPT_RELATIVE)
    if not same_path(Path(__file__).resolve(strict=True), script_path):
        raise ReconstructionError("Script 40 execution path is not authoritative.")

    configure_and_verify_runtime_prefix()
    require_outputs_absent(root)
    observed_hashes = verify_authority_hashes(root)
    validate_selection_and_refit_authorities(root)
    validate_registries_and_environment_authority(root)
    script_hash = validate_script_source(script_path)

    # Scientific imports occur only after every frozen raw-byte and authority gate.
    stack = import_frozen_scientific_stack(root)
    np = stack["np"]
    pd = stack["pd"]
    validate_inner_fold_authority(pd, root)
    outer = validate_outer_manifest(pd, np, root)
    ordered_development = {
        fold: prepare_fold_membership(outer, fold) for fold in (4, 5)
    }

    axis_path = require_regular_file(root, "01_raw_extracted/raman_axis.npy")
    spectra_path = require_regular_file(root, "01_raw_extracted/spectra.npy")
    axis = np.load(axis_path, allow_pickle=False)
    if (
        not isinstance(axis, np.ndarray)
        or axis.shape != (RAMAN_VARIABLE_COUNT,)
        or axis.dtype != np.dtype(np.float64)
        or not np.isfinite(axis).all()
        or not np.all(np.diff(axis) > 0)
    ):
        raise ReconstructionError("Governed Raman axis contract failed.")
    axis = np.array(axis, dtype=np.float64, copy=True, order="C")
    spectra = np.load(
        spectra_path,
        allow_pickle=False,
        mmap_mode="r",
    )
    if (
        spectra.shape != (TOTAL_SPECTRUM_COUNT, RAMAN_VARIABLE_COUNT)
        or spectra.dtype != np.dtype(np.float64)
    ):
        raise ReconstructionError("Governed spectra array contract failed.")

    model_configurations = load_model_configurations(pd, root)
    metadata_path = require_regular_file(root, "01_raw_extracted/metadata.csv")
    models: dict[int, Any] = {}
    fold_audits: dict[int, dict[str, Any]] = {}
    for fold in (4, 5):
        # Target parsing is delayed until this fold's exact membership is known
        # and this fold is the current reconstruction operation.
        allowed = set(FOLD_SPECS[fold]["development_patient_ids"])
        fold_targets, provenance = load_allowed_targets(metadata_path, allowed)
        if (
            provenance["loaded_target_spectrum_count"]
            != FOLD_SPECS[fold]["development_spectrum_count"]
            or set(provenance["loaded_target_patient_ids"])
            .intersection(FOLD_SPECS[fold]["excluded_outer_test_patient_ids"])
        ):
            raise ReconstructionError(f"Target isolation failed for fold {fold}.")
        model, fold_audit = reconstruct_fold(
            fold=fold,
            ordered_development=ordered_development[fold],
            spectra=spectra,
            axis=axis,
            targets=fold_targets,
            model_configuration=model_configurations[
                FOLD_SPECS[fold]["model_config_id"]
            ],
            stack=stack,
        )
        if fold_audit["development_spectrum_count"] != (
            provenance["loaded_target_spectrum_count"]
        ):
            raise ReconstructionError(f"Fold {fold} provenance count changed.")
        models[fold] = model
        fold_audits[fold] = fold_audit

    coefficients = extract_coefficients_after_all_gates(
        models,
        fold_audits,
        np,
    )
    coefficient_contents = {
        fold: coefficient_csv_bytes(axis, coefficients[fold], np)
        for fold in (4, 5)
    }
    coefficient_hashes = {
        fold: sha256_bytes(coefficient_contents[fold]) for fold in (4, 5)
    }

    current_pool_info = stack["threadpool_info"]()
    environment_record = {
        "interpreter": str(EXPECTED_INTERPRETER),
        "python": EXPECTED_PYTHON,
        "software_versions": dict(stack["versions"]),
        "thread_environment": {
            name: os.environ.get(name) for name in THREAD_VARIABLES
        },
        "threadpool_limit": 1,
        "threadpool_info": [dict(item) for item in current_pool_info],
        "all_observed_threadpools_one": bool(current_pool_info)
        and all(item.get("num_threads") == 1 for item in current_pool_info),
    }
    if environment_record["all_observed_threadpools_one"] is not True:
        raise ReconstructionError("Threadpool state changed before publication.")

    audit_document = build_audit(
        script_hash=script_hash,
        observed_authority_hashes=observed_hashes,
        environment=environment_record,
        fold_audits=fold_audits,
        coefficient_hashes=coefficient_hashes,
    )
    audit_content = canonical_json_bytes(audit_document)
    member_hashes = {
        PROTOCOL_RELATIVE: EXPECTED_PROTOCOL_HASH,
        AMENDMENT_01_RELATIVE: EXPECTED_AMENDMENT_01_HASH,
        SCRIPT_RELATIVE: script_hash,
        f"{OUTPUT_DIRECTORY_RELATIVE}/{COEFFICIENT_FILES[4]}": (
            coefficient_hashes[4]
        ),
        f"{OUTPUT_DIRECTORY_RELATIVE}/{COEFFICIENT_FILES[5]}": (
            coefficient_hashes[5]
        ),
        f"{OUTPUT_DIRECTORY_RELATIVE}/{AUDIT_FILENAME}": sha256_bytes(
            audit_content
        ),
    }
    sidecar_content = canonical_sidecar_bytes(member_hashes)

    # Insertion order is publication order; the final hashes sidecar is last.
    output_contents = {
        COEFFICIENT_FILES[4]: coefficient_contents[4],
        COEFFICIENT_FILES[5]: coefficient_contents[5],
        AUDIT_FILENAME: audit_content,
        SIDECAR_FILENAME: sidecar_content,
    }
    publish_outputs(
        root,
        output_contents,
        initially_authenticated_hashes=observed_hashes,
        initially_authenticated_script_hash=script_hash,
    )
    output_hashes = {
        name: sha256_bytes(content) for name, content in output_contents.items()
    }
    return script_hash, output_hashes


def print_inert_summary() -> None:
    print("SELECTED PLS RECONSTRUCTION")
    print("")
    print("Status: INERT")
    print("Explicit --reconstruct supplied: False")
    print("Models fitted/refitted: 0")
    print("Predictions generated: 0")
    print("Coefficients extracted: 0")
    print("New statistics calculated: 0")
    print("STOP.")


def print_success_summary(script_hash: str, output_hashes: dict[str, str]) -> None:
    print("SELECTED PLS RECONSTRUCTION")
    print("")
    print("Status: PASS")
    print("Authorized outer folds reconstructed: 2")
    print("Prediction calls: 0")
    print("Performance calculations: 0")
    print(f"Script 40 SHA-256: {script_hash}")
    for name in AUTHORIZED_OUTPUT_FILENAMES:
        print(f"{name} SHA-256: {output_hashes[name]}")
    print("STOP.")


def main() -> int:
    arguments = parse_args()
    if not arguments.reconstruct:
        print_inert_summary()
        return 0
    try:
        script_hash, output_hashes = run_reconstruction()
    except Exception as exc:
        print("SELECTED PLS RECONSTRUCTION")
        print("")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print("Prediction calls: 0")
        print("Performance calculations: 0")
        print("STOP.")
        return 1
    print_success_summary(script_hash, output_hashes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
