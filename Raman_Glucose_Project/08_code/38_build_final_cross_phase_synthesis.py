#!/usr/bin/env python3
"""Build the governed final cross-phase synthesis from frozen results only.

The program is inert unless ``--build`` is supplied. Its authorized build path
authenticates frozen result and lock/audit authorities before parsing exactly
five result JSON files, then copies whitelisted frozen values into a new
synthesis package. It performs no model, preprocessing, prediction, target,
reference, resampling, inferential, or new metric operation.
"""

from __future__ import annotations

import argparse
import ast
import copy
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


EXPECTED_PROJECT_ROOT = Path(
    r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project"
)
EXPECTED_PYTHON = Path(
    r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
)
SCRIPT_REL = "08_code/38_build_final_cross_phase_synthesis.py"

PHASE_A_SOURCE_REL = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
    "phase_a_headline_metrics.json"
)
PHASE_A_AUDIT_REL = (
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
    "phase_a_final_evaluation_audit.json"
)
PHASE_B_SOURCE_REL = (
    "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
    "phase_b_final_metrics_and_validation_optimism_gap.json"
)
PHASE_B_LOCK_REL = (
    "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
    "phase_b_final_evaluation_hashes.sha256"
)
COMMON33_SOURCE_REL = (
    "05_modeling/cross_phase_synthesis/common33_descriptive/"
    "common33_descriptive_metrics.json"
)
COMMON33_LOCK_REL = (
    "05_modeling/cross_phase_synthesis/common33_descriptive/"
    "common33_descriptive_lock.sha256"
)
PHASE_C_SOURCE_REL = (
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
    "phase_c_final_metrics.json"
)
PHASE_C_LOCK_REL = (
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
    "phase_c_final_evaluation_lock.sha256"
)
PHASE_C_PROTOCOL_REL = (
    "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"
)
PHASE_D_SOURCE_REL = "06_diagnostics/phase_d/results/phase_d_analysis_results.json"
PHASE_D_LOCK_REL = "06_diagnostics/phase_d/results/phase_d_results_hashes.sha256"
PHASE_D_AUDIT_REL = "06_diagnostics/phase_d/results/phase_d_execution_audit.json"
PHASE_D_PREFLIGHT_REL = "06_diagnostics/phase_d/phase_d_execution_preflight.json"
PHASE_D_PROTOCOL_REL = "02_audit/phase_d_statistical_analysis_protocol.md"
PHASE_D_PROTOCOL_SIDECAR_REL = (
    "02_audit/phase_d_statistical_analysis_protocol.sha256"
)
SCRIPT_28_REL = "08_code/28_run_phase_d_diagnostic.py"

CROSS_PROTOCOL_REL = "02_audit/cross_phase_comparison_protocol.md"
CROSS_PROTOCOL_SIDECAR_REL = (
    "02_audit/cross_phase_comparison_protocol_hashes.sha256"
)
SCRIPT_35_REL = "08_code/35_run_phase_c_final_evaluation.py"
SCRIPT_36_REL = "08_code/36_freeze_cross_phase_comparison_protocol.py"
SCRIPT_37_REL = "08_code/37_run_cross_phase_common33_descriptive.py"

OUTPUT_PARENT_REL = "05_modeling/cross_phase_synthesis"
OUTPUT_REL = f"{OUTPUT_PARENT_REL}/final_synthesis"
JSON_OUTPUT_REL = f"{OUTPUT_REL}/final_cross_phase_synthesis.json"
REPORT_OUTPUT_REL = f"{OUTPUT_REL}/final_cross_phase_synthesis_report.md"
OUTPUT_NAMES = (
    "final_cross_phase_synthesis.json",
    "final_cross_phase_synthesis_report.md",
    "final_cross_phase_synthesis_lock.sha256",
)

SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
OUTPUT_PARENT = PROJECT_ROOT / Path(*PurePosixPath(OUTPUT_PARENT_REL).parts)
OUTPUT_DIR = PROJECT_ROOT / Path(*PurePosixPath(OUTPUT_REL).parts)

EXPECTED_RESULT_HASHES = {
    PHASE_A_SOURCE_REL: (
        "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227"
    ),
    PHASE_B_SOURCE_REL: (
        "22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8"
    ),
    COMMON33_SOURCE_REL: (
        "22c30bfb3394ea2e08438486ebd110b3ed36819b6a019cdaa5b96abcad787504"
    ),
    PHASE_C_SOURCE_REL: (
        "7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c"
    ),
    PHASE_D_SOURCE_REL: (
        "a014920b30f42d9d51e30299843f86a8f9c1404a4396a84c591fcbdc7f7abb14"
    ),
}

EXPECTED_RAW_HASHES = {
    **EXPECTED_RESULT_HASHES,
    PHASE_A_AUDIT_REL: (
        "485a442ad76ec88280587132ccac7c51e4aea99d633cf210974727fe82c6b562"
    ),
    PHASE_B_LOCK_REL: (
        "5111ae122dcf3ccadbe6e8eb284ca7e152a4715f9f838a4bf16b73ce659d6fb2"
    ),
    COMMON33_LOCK_REL: (
        "8f4771ccb44071f8b48a4a88bea9193bf496ee1581752de1696774a65f55a1d9"
    ),
    PHASE_C_LOCK_REL: (
        "acfb84fdedda92263f20ede095348687d5322b2a0435a3984dc79b034bae1476"
    ),
    PHASE_C_PROTOCOL_REL: (
        "fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43"
    ),
    PHASE_D_LOCK_REL: (
        "e7e9572ee808a7c34cf4877855e03b029e11151d2cd65ce86c26f7f50932e522"
    ),
    PHASE_D_AUDIT_REL: (
        "5536b32f5b59884631d95d5b40f845804ca4d71feb1b8f0449eed85c6cadb631"
    ),
    PHASE_D_PREFLIGHT_REL: (
        "2f68c195c25ecf347da480c526b67a66527d95d80f1ca0df515ff18b0d00098a"
    ),
    PHASE_D_PROTOCOL_REL: (
        "082ddabe013d86de3d5a93d972a6ab75095992ff0c0feb09ad9d9c2a1f2176f3"
    ),
    PHASE_D_PROTOCOL_SIDECAR_REL: (
        "f7f8e6d7412bef13bcf8d025669fee82ca63c8697cb378104462107643495022"
    ),
    SCRIPT_28_REL: (
        "5ee3c2d876a83e9ab7ffeaf8e0ad0fb906bdc7d41a49910ca470893421f76274"
    ),
    CROSS_PROTOCOL_REL: (
        "124b8cd8f06b11686073e5f67bce5ee3466863ee3fa6c187fa3a4c9730b737bf"
    ),
    CROSS_PROTOCOL_SIDECAR_REL: (
        "5e4818d0762c10f504221dd0d1dd852d45286a254c0f79497837984d8433b310"
    ),
    SCRIPT_35_REL: (
        "4bc5f6a5290d1d4b6101c2956683de3be4cdf286b13ce761cffc2df4ed4cceab"
    ),
    SCRIPT_36_REL: (
        "98784455707ccc545d6aed278807ed4bd854753eada5bf1cc6f9a524bc451ef2"
    ),
    SCRIPT_37_REL: (
        "d285210388c88f7a4a05c2eae8df6f031bb654d6b9b2284134a17317fc4ad2b8"
    ),
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_final_evaluation_audit.json"
    ): "ea1cabb090ad246c4888f779e7bb3b69a52c17354d5a6212fa8123acd40b4e87",
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_paired_bootstrap_replicates.csv"
    ): "8fcd4adfa4c0f399b8ef00f2fd03c53071a32695db1e70f4c9fd936adf2a66f3",
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_patient_metrics.csv"
    ): "e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc",
    (
        "05_modeling/cross_phase_synthesis/common33_descriptive/"
        "common33_descriptive_report.md"
    ): "314a237dfd0a2ae7bed193375e3ff596f26906207ab751bca66dd330cd52d95b",
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
        "phase_a_patient_metrics.csv"
    ): "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48",
    (
        "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
        "phase_c_patient_metrics.csv"
    ): "e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617",
    (
        "06_diagnostics/phase_d/results/phase_d_cd_group_summary.csv"
    ): "3d988127e2ca98a372b55019848919b0de3fc766256619a340040c9bdad884ac",
    (
        "06_diagnostics/phase_d/results/phase_d_leave_one_out_influence.csv"
    ): "f95c4fe5c92f2e35192863344d03d5190c01e55ff27e26c7c5a569f04d57e7cf",
    (
        "06_diagnostics/phase_d/results/phase_d_patient_analysis_table.csv"
    ): "fc97726ccc86165b108eda341187c8976aa41bf1a5b168eb1ad8b66f55bb3f94",
    (
        "06_diagnostics/phase_d/results/phase_d_secondary_results.csv"
    ): "6e88259768aacebbfe58bf627532cb87da57a1029e3b21adc5c0ae71e3859fc8",
}

EXPECTED_PHASE_B_LOCK = {
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_final_evaluation_audit.json"
    ): "ea1cabb090ad246c4888f779e7bb3b69a52c17354d5a6212fa8123acd40b4e87",
    PHASE_B_SOURCE_REL: EXPECTED_RESULT_HASHES[PHASE_B_SOURCE_REL],
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_paired_bootstrap_replicates.csv"
    ): "8fcd4adfa4c0f399b8ef00f2fd03c53071a32695db1e70f4c9fd936adf2a66f3",
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_patient_metrics.csv"
    ): "e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc",
}

EXPECTED_COMMON33_LOCK = {
    CROSS_PROTOCOL_REL: EXPECTED_RAW_HASHES[CROSS_PROTOCOL_REL],
    CROSS_PROTOCOL_SIDECAR_REL: EXPECTED_RAW_HASHES[CROSS_PROTOCOL_SIDECAR_REL],
    COMMON33_SOURCE_REL: EXPECTED_RESULT_HASHES[COMMON33_SOURCE_REL],
    (
        "05_modeling/cross_phase_synthesis/common33_descriptive/"
        "common33_descriptive_report.md"
    ): "314a237dfd0a2ae7bed193375e3ff596f26906207ab751bca66dd330cd52d95b",
    PHASE_A_SOURCE_REL: EXPECTED_RESULT_HASHES[PHASE_A_SOURCE_REL],
    (
        "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
        "phase_a_patient_metrics.csv"
    ): "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48",
    PHASE_B_SOURCE_REL: EXPECTED_RESULT_HASHES[PHASE_B_SOURCE_REL],
    (
        "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/"
        "phase_b_patient_metrics.csv"
    ): "e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc",
    PHASE_C_LOCK_REL: EXPECTED_RAW_HASHES[PHASE_C_LOCK_REL],
    PHASE_C_SOURCE_REL: EXPECTED_RESULT_HASHES[PHASE_C_SOURCE_REL],
    (
        "05_modeling/phase_c_patient_specific_temporal/final_evaluation/"
        "phase_c_patient_metrics.csv"
    ): "e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617",
    SCRIPT_35_REL: EXPECTED_RAW_HASHES[SCRIPT_35_REL],
    SCRIPT_36_REL: EXPECTED_RAW_HASHES[SCRIPT_36_REL],
    SCRIPT_37_REL: EXPECTED_RAW_HASHES[SCRIPT_37_REL],
}

EXPECTED_PHASE_D_LOCK = {
    PHASE_D_SOURCE_REL: EXPECTED_RESULT_HASHES[PHASE_D_SOURCE_REL],
    (
        "06_diagnostics/phase_d/results/phase_d_cd_group_summary.csv"
    ): "3d988127e2ca98a372b55019848919b0de3fc766256619a340040c9bdad884ac",
    PHASE_D_AUDIT_REL: EXPECTED_RAW_HASHES[PHASE_D_AUDIT_REL],
    (
        "06_diagnostics/phase_d/results/phase_d_leave_one_out_influence.csv"
    ): "f95c4fe5c92f2e35192863344d03d5190c01e55ff27e26c7c5a569f04d57e7cf",
    (
        "06_diagnostics/phase_d/results/phase_d_patient_analysis_table.csv"
    ): "fc97726ccc86165b108eda341187c8976aa41bf1a5b168eb1ad8b66f55bb3f94",
    (
        "06_diagnostics/phase_d/results/phase_d_secondary_results.csv"
    ): "6e88259768aacebbfe58bf627532cb87da57a1029e3b21adc5c0ae71e3859fc8",
}

EXPECTED_CROSS_PROTOCOL_SIDECAR = {
    CROSS_PROTOCOL_REL: EXPECTED_RAW_HASHES[CROSS_PROTOCOL_REL],
    SCRIPT_36_REL: EXPECTED_RAW_HASHES[SCRIPT_36_REL],
}
EXPECTED_PHASE_D_PROTOCOL_SIDECAR = {
    "phase_d_statistical_analysis_protocol.md": EXPECTED_RAW_HASHES[
        PHASE_D_PROTOCOL_REL
    ]
}

PHASE_A_LABEL = "True participant-disjoint / unseen-patient evaluation."
PHASE_B_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. Not a valid "
    "estimate of unseen-patient generalization."
)
PHASE_C_LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)
COMMON33_LABEL = "DESCRIPTIVE SENSITIVITY ANALYSIS ONLY"
PHASE_D_LABEL = "Observational, diagnostic, non-causal."
COMMON_PATIENT_IDS = tuple(
    patient_id for patient_id in range(1, 36) if patient_id not in (18, 29)
)
EXCLUDED_PATIENT_IDS = (18, 29)

ALLOWED_INTERPRETATIONS = (
    "Phase A represents participant-disjoint unseen-patient generalization.",
    "Phase B is an intentional same-patient spectrum-level leakage stress test.",
    "Phase C is a patient-specific temporal benchmark after historical calibration.",
    "The common-33 values are descriptive sensitivity results only.",
    "Phase D is an observational diagnostic analysis and is not causal evidence.",
)
INTERPRETATION_RESTRICTIONS = (
    "The validation regimes are not identical prediction tasks and are not exchangeable.",
    "No inferential A-C or B-C comparison is authorized or calculated.",
    "Lower Phase C error must not be interpreted as unseen-patient superiority.",
    "The Phase D null result does not prove that collection depth is irrelevant.",
    "No clinical-readiness, causal-mechanism, or universal-superiority claim is authorized.",
)

RESULT_ARTIFACTS_PARSED = 0
GOVERNANCE_ARTIFACTS_PARSED = 0
NEW_METRICS_CALCULATED = 0
NEW_STATISTICS_CALCULATED = 0
NEW_INFERENTIAL_STATISTICS_CALCULATED = 0
NEW_CONFIDENCE_INTERVALS_CALCULATED = 0
NEW_P_VALUES_CALCULATED = 0
BOOTSTRAP_OPERATIONS_EXECUTED = 0
PERMUTATION_OPERATIONS_EXECUTED = 0
CORRELATION_OPERATIONS_EXECUTED = 0
CROSS_PHASE_DIFFERENCES_CALCULATED = 0
OPTIMISM_GAP_RECOMPUTED = 0
MODEL_OPERATIONS_EXECUTED = 0
PREPROCESSING_OPERATIONS_EXECUTED = 0
PREDICTION_FILES_ACCESSED = 0
REFERENCE_FILES_ACCESSED = 0
METADATA_FILES_ACCESSED = 0
EXISTING_PROJECT_FILES_WRITTEN = 0


class SynthesisError(RuntimeError):
    """A fail-closed final-synthesis error."""


@dataclass(frozen=True)
class TreeSnapshot:
    directories: tuple[str, ...]
    files: tuple[tuple[str, int, int, int, int, int, int], ...]
    canonical_sha256: str


@dataclass(frozen=True)
class PreparseContext:
    script_sha256: str
    authority_hashes: dict[str, str]
    frozen_snapshot: TreeSnapshot
    governance_digest: str


_CAPABILITY_TOKEN = object()


class _BuildCapability:
    __slots__ = ("_token", "governance_digest")

    def __init__(self, token: object, governance_digest: str):
        if token is not _CAPABILITY_TOKEN:
            raise SynthesisError("Build capability construction denied.")
        self._token = token
        self.governance_digest = governance_digest


def require_capability(
    capability: _BuildCapability, context: PreparseContext
) -> None:
    if (
        not isinstance(capability, _BuildCapability)
        or capability._token is not _CAPABILITY_TOKEN
        or capability.governance_digest != context.governance_digest
    ):
        raise SynthesisError("A valid frozen-result build capability is required.")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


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
        raise SynthesisError(f"Cannot stat governed path: {path}") from exc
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
        raise SynthesisError(f"Backslash is forbidden in governed path: {relative}")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or "." in pure.parts or ".." in pure.parts:
        raise SynthesisError(f"Unsafe project-relative path: {relative}")
    return pure


def project_path(relative: str) -> Path:
    pure = validate_relative_path(relative)
    return PROJECT_ROOT / Path(*pure.parts)


def require_safe_directory(path: Path, name: str) -> Path:
    if not path_lexists(path) or is_link_or_reparse(path) or not path.is_dir():
        raise SynthesisError(f"Missing or unsafe governed directory: {name}")
    return path


def require_regular_file(relative: str) -> Path:
    pure = validate_relative_path(relative)
    current = PROJECT_ROOT
    for part in pure.parts:
        current = current / part
        if not path_lexists(current) or is_link_or_reparse(current):
            raise SynthesisError(f"Missing or unsafe governed file: {relative}")
    if not current.is_file():
        raise SynthesisError(f"Governed path is not a regular file: {relative}")
    try:
        current.resolve().relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise SynthesisError(f"Governed file escapes project root: {relative}") from exc
    return current


def require_output_absent() -> None:
    require_safe_directory(OUTPUT_PARENT, OUTPUT_PARENT_REL)
    if path_lexists(OUTPUT_DIR):
        raise SynthesisError("Final synthesis output exists; overwrite refused.")


def reject_duplicate_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise SynthesisError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_nonfinite_constant(value: str) -> None:
    raise SynthesisError(f"Non-finite JSON constant is forbidden: {value}")


def parse_json_payload(payload: bytes, name: str) -> Any:
    if (
        not payload
        or not payload.endswith(b"\n")
        or b"\r" in payload
        or payload.startswith(b"\xef\xbb\xbf")
    ):
        raise SynthesisError(f"JSON encoding/line endings are invalid: {name}")
    try:
        text = payload.decode("utf-8")
        return json.loads(
            text,
            object_pairs_hook=reject_duplicate_object,
            parse_constant=reject_nonfinite_constant,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise SynthesisError(f"Invalid governed JSON: {name}") from exc


def strict_sha256_manifest(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise SynthesisError(f"SHA-256 manifest is not ASCII: {path}") from exc
    if not text or not text.endswith("\n") or "\r" in text:
        raise SynthesisError(f"SHA-256 manifest line endings are invalid: {path}")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise SynthesisError(f"Malformed SHA-256 manifest line: {line!r}")
        digest, relative = match.groups()
        validate_relative_path(relative)
        if relative in entries or previous is not None and relative <= previous:
            raise SynthesisError("SHA-256 manifest is duplicate or unsorted.")
        entries[relative] = digest
        previous = relative
    return entries


def strict_phase_d_protocol_sidecar(path: Path) -> dict[str, str]:
    member = "phase_d_statistical_analysis_protocol.md"
    expected_hash = EXPECTED_RAW_HASHES[PHASE_D_PROTOCOL_REL]
    expected_raw = f"{expected_hash}  {member}\r\n".encode("ascii")
    if path.read_bytes() != expected_raw:
        raise SynthesisError(
            "Phase D protocol sidecar is not the exact governed CRLF record."
        )
    return {member: expected_hash}


def snapshot_authorized_state() -> TreeSnapshot:
    authorized_relatives = (SCRIPT_REL, *sorted(EXPECTED_RAW_HASHES))
    directories = tuple(
        sorted(
            {
                PurePosixPath(relative).parent.as_posix()
                for relative in authorized_relatives
            }
        )
    )
    files: list[tuple[str, int, int, int, int, int, int]] = []
    for relative in authorized_relatives:
        path = require_regular_file(relative)
        details = path.lstat()
        files.append(
            (
                relative,
                int(details.st_size),
                int(details.st_mtime_ns),
                int(details.st_ctime_ns),
                int(details.st_dev),
                int(details.st_ino),
                int(details.st_mode),
            )
        )
    files_tuple = tuple(sorted(files))
    digest = hashlib.sha256()
    for relative in directories:
        digest.update(f"D\0{relative}\n".encode("utf-8"))
    for relative, size, mtime_ns, ctime_ns, device, inode, mode in files_tuple:
        digest.update(
            (
                f"F\0{relative}\0{size}\0{mtime_ns}\0{ctime_ns}\0{device}\0"
                f"{inode}\0{mode}\n"
            ).encode("utf-8")
        )
    return TreeSnapshot(directories, files_tuple, digest.hexdigest())


def verify_environment() -> None:
    invoked = Path(os.path.abspath(__file__))
    if path_lexists(invoked) and is_link_or_reparse(invoked):
        raise SynthesisError("Script 38 may not be invoked through a link/reparse point.")
    if os.path.normcase(str(PROJECT_ROOT)) != os.path.normcase(
        str(EXPECTED_PROJECT_ROOT)
    ):
        raise SynthesisError("Script 38 is outside the exact governed project root.")
    if os.path.normcase(str(invoked)) != os.path.normcase(str(project_path(SCRIPT_REL))):
        raise SynthesisError("Script 38 is not at its exact governed path.")
    if os.path.normcase(str(Path(sys.executable).resolve())) != os.path.normcase(
        str(EXPECTED_PYTHON.resolve())
    ):
        raise SynthesisError("Script 38 is running under the wrong interpreter.")
    if sys.version_info[:2] != (3, 10):
        raise SynthesisError("Script 38 requires Python 3.10.")
    require_safe_directory(PROJECT_ROOT, "project root")
    require_regular_file(SCRIPT_REL)


def nearest_function_name(node: ast.AST, parents: Mapping[ast.AST, ast.AST]) -> str:
    current = parents.get(node)
    while current is not None:
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return current.name
        current = parents.get(current)
    return "<module>"


def validate_script_safety() -> str:
    source = require_regular_file(SCRIPT_REL).read_bytes()
    script_hash = sha256_bytes(source)
    try:
        tree = ast.parse(source, filename=str(SCRIPT_PATH))
    except SyntaxError as exc:
        raise SynthesisError("Script 38 source does not parse.") from exc
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    forbidden_import_roots = {
        "numpy",
        "pandas",
        "scipy",
        "sklearn",
        "statistics",
        "random",
        "subprocess",
        "importlib",
        "pickle",
        "joblib",
        "raman_models",
        "raman_preprocessing",
    }
    forbidden_calls = {
        "fit",
        "fit_transform",
        "partial_fit",
        "predict",
        "transform",
        "mean",
        "sum",
        "min",
        "max",
        "abs",
        "round",
        "pow",
        "sqrt",
        "average",
        "std",
        "var",
        "median",
        "quantile",
        "corr",
        "corrcoef",
        "dot",
        "prod",
        "cumsum",
        "r2_score",
        "pearsonr",
        "spearmanr",
        "choice",
        "shuffle",
        "bootstrap",
        "permutation_test",
        "ttest_ind",
        "ttest_rel",
        "polyfit",
        "eval",
        "exec",
        "compile",
        "getattr",
        "__import__",
    }
    authorized_call_owners = {
        "open": {"sha256_file", "write_exclusive"},
        "read_bytes": {
            "strict_sha256_manifest",
            "strict_phase_d_protocol_sidecar",
            "load_governance_json",
            "load_result_authority",
            "validate_script_safety",
            "validate_staged_outputs",
        },
        "read_text": {"validate_staged_outputs"},
        "loads": {
            "parse_json_payload",
            "validate_staged_outputs",
        },
        "write": {"write_exclusive"},
        "unlink": {"write_exclusive"},
        "rmtree": {"remove_owned_flat_directory"},
        "mkdir": {"publish_outputs"},
        "rename": {"publish_outputs"},
        "rmdir": {"publish_outputs"},
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] in forbidden_import_roots:
                    raise SynthesisError(f"Forbidden Script 38 import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".", 1)[0] in forbidden_import_roots:
                raise SynthesisError(f"Forbidden Script 38 import: {node.module}")
        elif isinstance(node, ast.Call):
            owner = nearest_function_name(node, parents)
            if isinstance(node.func, ast.Attribute):
                call_name = node.func.attr
            elif isinstance(node.func, ast.Name):
                call_name = node.func.id
            else:
                call_name = ""
            if call_name in forbidden_calls:
                raise SynthesisError(f"Forbidden Script 38 operation call: {call_name}")
            if (
                call_name in authorized_call_owners
                and owner not in authorized_call_owners[call_name]
            ):
                raise SynthesisError(
                    f"Script 38 {call_name} call exists outside its authorized owner."
                )
            if call_name == "walk":
                qualifier = (
                    node.func.value.id
                    if isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    else ""
                )
                if (qualifier, owner) != ("ast", "validate_script_safety"):
                    raise SynthesisError("Script 38 contains an unauthorized walk call.")
    source_text = source.decode("utf-8")
    forbidden_tokens = (
        "metadata" + ".csv",
        "glucose_" + "mmol_L",
        "final_" + "predictions_unreferenced.csv",
        "final_" + "predictions_with_reference.csv",
        "outer_" + "predictions.csv",
    )
    found = [token for token in forbidden_tokens if token in source_text]
    if found:
        raise SynthesisError(f"Script 38 contains a forbidden source token: {found}")
    return script_hash


def verify_expected_hashes() -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_RAW_HASHES.items():
        actual = sha256_file(require_regular_file(relative))
        if actual != expected:
            raise SynthesisError(f"Frozen authority hash mismatch: {relative}")
        observed[relative] = actual
    return observed


def load_governance_json(relative: str) -> Mapping[str, Any]:
    path = require_regular_file(relative)
    raw = path.read_bytes()
    if sha256_bytes(raw) != EXPECTED_RAW_HASHES[relative]:
        raise SynthesisError(f"Governance JSON hash changed: {relative}")
    document = parse_json_payload(raw, relative)
    if not isinstance(document, dict):
        raise SynthesisError(f"Governance JSON root is not an object: {relative}")
    return document


def validate_governance_artifacts() -> str:
    global GOVERNANCE_ARTIFACTS_PARSED
    phase_b_lock = strict_sha256_manifest(require_regular_file(PHASE_B_LOCK_REL))
    common_lock = strict_sha256_manifest(require_regular_file(COMMON33_LOCK_REL))
    phase_c_lock = strict_sha256_manifest(require_regular_file(PHASE_C_LOCK_REL))
    phase_d_lock = strict_sha256_manifest(require_regular_file(PHASE_D_LOCK_REL))
    cross_sidecar = strict_sha256_manifest(
        require_regular_file(CROSS_PROTOCOL_SIDECAR_REL)
    )
    phase_d_sidecar = strict_phase_d_protocol_sidecar(
        require_regular_file(PHASE_D_PROTOCOL_SIDECAR_REL)
    )
    if phase_b_lock != EXPECTED_PHASE_B_LOCK:
        raise SynthesisError("Phase B result hash manifest is not exact.")
    if common_lock != EXPECTED_COMMON33_LOCK:
        raise SynthesisError("Common-33 lock membership is not exact.")
    if (
        len(phase_c_lock) != 77
        or phase_c_lock.get(PHASE_C_SOURCE_REL)
        != EXPECTED_RESULT_HASHES[PHASE_C_SOURCE_REL]
        or phase_c_lock.get(PHASE_C_PROTOCOL_REL)
        != EXPECTED_RAW_HASHES[PHASE_C_PROTOCOL_REL]
        or phase_c_lock.get(SCRIPT_35_REL) != EXPECTED_RAW_HASHES[SCRIPT_35_REL]
    ):
        raise SynthesisError("Phase C lock/source binding is invalid.")
    if phase_d_lock != EXPECTED_PHASE_D_LOCK:
        raise SynthesisError("Phase D result hash manifest is not exact.")
    if cross_sidecar != EXPECTED_CROSS_PROTOCOL_SIDECAR:
        raise SynthesisError("Cross-phase protocol sidecar is not exact.")
    if phase_d_sidecar != EXPECTED_PHASE_D_PROTOCOL_SIDECAR:
        raise SynthesisError("Phase D protocol sidecar is not exact.")

    phase_a_audit = load_governance_json(PHASE_A_AUDIT_REL)
    phase_a_outputs = phase_a_audit.get("output_file_sha256")
    if (
        phase_a_audit.get("overall_status") != "PASS"
        or not isinstance(phase_a_outputs, dict)
        or phase_a_outputs.get("phase_a_headline_metrics.json")
        != EXPECTED_RESULT_HASHES[PHASE_A_SOURCE_REL]
    ):
        raise SynthesisError("Phase A final audit/source binding is invalid.")

    phase_d_audit = load_governance_json(PHASE_D_AUDIT_REL)
    phase_d_outputs = phase_d_audit.get("output_hashes")
    if (
        phase_d_audit.get("schema_version") != "1.0"
        or phase_d_audit.get("status") != "PASS"
        or phase_d_audit.get("patient_rows") != 35
        or phase_d_audit.get("patient_identity_unique") is not True
        or phase_d_audit.get("observational_non_causal") is not True
        or phase_d_audit.get("model_fit_or_refit_performed") is not False
        or phase_d_audit.get("phase_b_result_used") is not False
        or phase_d_audit.get("patient_exclusion_performed") is not False
        or phase_d_audit.get("preflight_sha256")
        != EXPECTED_RAW_HASHES[PHASE_D_PREFLIGHT_REL]
        or phase_d_audit.get("protocol_sha256")
        != EXPECTED_RAW_HASHES[PHASE_D_PROTOCOL_REL]
        or phase_d_audit.get("script_28_sha256")
        != EXPECTED_RAW_HASHES[SCRIPT_28_REL]
        or not isinstance(phase_d_outputs, dict)
        or phase_d_outputs.get("phase_d_analysis_results.json")
        != EXPECTED_RESULT_HASHES[PHASE_D_SOURCE_REL]
    ):
        raise SynthesisError("Phase D audit/source authority chain is invalid.")

    GOVERNANCE_ARTIFACTS_PARSED = 8
    digest_payload = json.dumps(
        {
            "phase_b_lock": phase_b_lock,
            "common_lock": common_lock,
            "phase_c_lock_sha256": EXPECTED_RAW_HASHES[PHASE_C_LOCK_REL],
            "phase_d_lock": phase_d_lock,
            "cross_sidecar": cross_sidecar,
            "phase_d_sidecar": phase_d_sidecar,
            "phase_a_audit_sha256": EXPECTED_RAW_HASHES[PHASE_A_AUDIT_REL],
            "phase_d_audit_sha256": EXPECTED_RAW_HASHES[PHASE_D_AUDIT_REL],
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256_bytes(digest_payload)


def pre_result_counters_are_clean() -> bool:
    return (
        RESULT_ARTIFACTS_PARSED == 0
        and GOVERNANCE_ARTIFACTS_PARSED == 8
        and all_new_activity_is_zero()
    )


def all_new_activity_is_zero() -> bool:
    return all(
        value == 0
        for value in (
            NEW_METRICS_CALCULATED,
            NEW_STATISTICS_CALCULATED,
            NEW_INFERENTIAL_STATISTICS_CALCULATED,
            NEW_CONFIDENCE_INTERVALS_CALCULATED,
            NEW_P_VALUES_CALCULATED,
            BOOTSTRAP_OPERATIONS_EXECUTED,
            PERMUTATION_OPERATIONS_EXECUTED,
            CORRELATION_OPERATIONS_EXECUTED,
            CROSS_PHASE_DIFFERENCES_CALCULATED,
            OPTIMISM_GAP_RECOMPUTED,
            MODEL_OPERATIONS_EXECUTED,
            PREPROCESSING_OPERATIONS_EXECUTED,
            PREDICTION_FILES_ACCESSED,
            REFERENCE_FILES_ACCESSED,
            METADATA_FILES_ACCESSED,
            EXISTING_PROJECT_FILES_WRITTEN,
        )
    )


def build_preparse_context() -> PreparseContext:
    verify_environment()
    require_output_absent()
    script_hash = validate_script_safety()
    hashes = verify_expected_hashes()
    governance_artifact_digest = validate_governance_artifacts()
    if not pre_result_counters_are_clean():
        raise SynthesisError("Pre-result operation boundary is contaminated.")
    frozen_snapshot = snapshot_authorized_state()
    if verify_expected_hashes() != hashes:
        raise SynthesisError("A frozen authority changed during the preparse gate.")
    if validate_script_safety() != script_hash:
        raise SynthesisError("Script 38 changed during the preparse gate.")
    if snapshot_authorized_state() != frozen_snapshot:
        raise SynthesisError("An authorized artifact changed preparse.")
    require_output_absent()
    digest = hashlib.sha256()
    for value in (
        script_hash,
        governance_artifact_digest,
        frozen_snapshot.canonical_sha256,
        *(hashes[relative] for relative in sorted(hashes)),
    ):
        digest.update(value.encode("ascii"))
    return PreparseContext(
        script_sha256=script_hash,
        authority_hashes=hashes,
        frozen_snapshot=frozen_snapshot,
        governance_digest=digest.hexdigest(),
    )


def reverify_context(context: PreparseContext) -> None:
    if sha256_file(require_regular_file(SCRIPT_REL)) != context.script_sha256:
        raise SynthesisError("Script 38 changed during the build.")
    if verify_expected_hashes() != context.authority_hashes:
        raise SynthesisError("A frozen authority changed during the build.")
    if snapshot_authorized_state() != context.frozen_snapshot:
        raise SynthesisError("An authorized artifact changed during the build.")


def reverify_context_without_snapshot(context: PreparseContext) -> None:
    if sha256_file(require_regular_file(SCRIPT_REL)) != context.script_sha256:
        raise SynthesisError("Script 38 changed during publication.")
    if verify_expected_hashes() != context.authority_hashes:
        raise SynthesisError("A frozen authority changed during publication.")


def mint_build_capability(context: PreparseContext) -> _BuildCapability:
    reverify_context(context)
    require_output_absent()
    if not pre_result_counters_are_clean():
        raise SynthesisError("Build capability boundary is contaminated.")
    return _BuildCapability(_CAPABILITY_TOKEN, context.governance_digest)


def load_result_authority(
    capability: _BuildCapability,
    context: PreparseContext,
    relative: str,
) -> Mapping[str, Any]:
    global RESULT_ARTIFACTS_PARSED
    require_capability(capability, context)
    if relative not in EXPECTED_RESULT_HASHES:
        raise SynthesisError(f"Unauthorized result authority: {relative}")
    path = require_regular_file(relative)
    raw = path.read_bytes()
    if sha256_bytes(raw) != context.authority_hashes[relative]:
        raise SynthesisError(f"Result authority changed before parsing: {relative}")
    document = parse_json_payload(raw, relative)
    RESULT_ARTIFACTS_PARSED += 1
    if not isinstance(document, dict):
        raise SynthesisError(f"Result authority root is not an object: {relative}")
    if sha256_bytes(raw) != EXPECTED_RESULT_HASHES[relative]:
        raise SynthesisError(f"Result authority buffer hash is invalid: {relative}")
    return document


def exact_keys(value: Any, expected: set[str], name: str) -> Mapping[str, Any]:
    if not isinstance(value, dict) or set(value) != expected:
        raise SynthesisError(f"{name} schema is not exact.")
    return value


def require_finite_number(value: Any, name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SynthesisError(f"{name} must be a native JSON number.")
    if not math.isfinite(value):
        raise SynthesisError(f"{name} is non-finite.")
    return value


def all_json_numbers_are_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(all_json_numbers_are_finite(item) for item in value.values())
    if isinstance(value, list):
        return all(all_json_numbers_are_finite(item) for item in value)
    if isinstance(value, bool):
        return True
    if isinstance(value, (int, float)):
        return math.isfinite(value)
    return True


def validate_interval(record: Any, key: str, name: str) -> None:
    mapping = exact_keys(record, {"lower", "upper"}, name)
    require_finite_number(mapping["lower"], f"{name}.lower")
    require_finite_number(mapping["upper"], f"{name}.upper")


def validate_headline_metric(record: Any, name: str, definition: bool = False) -> None:
    expected = {"point_estimate_mmol_L", "ci_95_percentile_mmol_L"}
    if definition:
        expected.add("definition")
    mapping = exact_keys(record, expected, name)
    require_finite_number(mapping["point_estimate_mmol_L"], f"{name}.point")
    validate_interval(mapping["ci_95_percentile_mmol_L"], "ci", f"{name}.ci")


def select_phase_a(document: Mapping[str, Any]) -> dict[str, Any]:
    exact_keys(
        document,
        {
            "bootstrap_design",
            "bootstrap_replicate_count",
            "bootstrap_seed",
            "mean_patient_bias",
            "n_patients",
            "n_spectra",
            "numpy_version",
            "pb_mae",
            "pb_rmse",
            "pooled_mae_mmol_L",
            "pooled_rmse_mmol_L",
            "python_version",
            "residual_convention",
        },
        "Phase A headline",
    )
    expected_residual = (
        "prediction_" + "glucose_" + "mmol_L - " + "glucose_" + "mmol_L"
    )
    if (
        document["n_patients"] != 35
        or document["n_spectra"] != 4341
        or document["bootstrap_replicate_count"] != 10000
        or document["bootstrap_seed"] != 20260804
        or document["residual_convention"] != expected_residual
    ):
        raise SynthesisError("Phase A frozen identity/cohort contract is invalid.")
    validate_headline_metric(document["pb_mae"], "Phase A PB-MAE")
    validate_headline_metric(document["mean_patient_bias"], "Phase A bias")
    validate_headline_metric(document["pb_rmse"], "Phase A PB-RMSE", definition=True)
    if (
        document["pb_rmse"]["definition"]
        != "sqrt(mean of patient MSE values); not mean patient RMSE"
    ):
        raise SynthesisError("Phase A PB-RMSE definition is invalid.")
    require_finite_number(document["pooled_mae_mmol_L"], "Phase A pooled MAE")
    require_finite_number(document["pooled_rmse_mmol_L"], "Phase A pooled RMSE")
    return {
        "source": PHASE_A_SOURCE_REL,
        "value_origin": "FROZEN_PHASE_A_HEADLINE_VALUES_COPIED_NOT_RECALCULATED",
        "validation_regime": PHASE_A_LABEL,
        "cohort": {"patient_count": 35, "spectrum_count": 4341},
        "frozen_headline_metrics": {
            "pb_mae": copy.deepcopy(document["pb_mae"]),
            "pb_rmse": copy.deepcopy(document["pb_rmse"]),
            "mean_patient_bias": copy.deepcopy(document["mean_patient_bias"]),
            "pooled_mae_mmol_L": document["pooled_mae_mmol_L"],
            "pooled_rmse_mmol_L": document["pooled_rmse_mmol_L"],
        },
        "frozen_uncertainty_provenance": {
            "bootstrap_replicate_count": document["bootstrap_replicate_count"],
            "bootstrap_seed": document["bootstrap_seed"],
            "bootstrap_design": copy.deepcopy(document["bootstrap_design"]),
        },
    }


def select_phase_b(
    document: Mapping[str, Any], phase_a_document: Mapping[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    exact_keys(
        document,
        {
            "additional_metrics_calculated",
            "bootstrap",
            "n_patients",
            "n_spectra",
            "phase_a_verbatim",
            "phase_b",
            "pooled_metric_ci_authorized",
            "scientific_label",
            "secondary_bias_difference_ci_authorized",
            "secondary_bias_difference_mmol_L",
            "validation_optimism_gap",
        },
        "Phase B final",
    )
    if (
        document["n_patients"] != 35
        or document["n_spectra"] != 4341
        or document["scientific_label"] != PHASE_B_LABEL
        or document["additional_metrics_calculated"] is not False
        or document["pooled_metric_ci_authorized"] is not False
        or document["secondary_bias_difference_ci_authorized"] is not False
    ):
        raise SynthesisError("Phase B frozen identity/cohort contract is invalid.")
    phase_b_metrics = exact_keys(
        document["phase_b"],
        {
            "mean_patient_bias",
            "pb_mae",
            "pb_rmse",
            "pooled_mae_mmol_L",
            "pooled_rmse_mmol_L",
        },
        "Phase B metrics",
    )
    validate_headline_metric(phase_b_metrics["pb_mae"], "Phase B PB-MAE")
    validate_headline_metric(phase_b_metrics["mean_patient_bias"], "Phase B bias")
    validate_headline_metric(phase_b_metrics["pb_rmse"], "Phase B PB-RMSE", True)
    if (
        phase_b_metrics["pb_rmse"]["definition"]
        != "sqrt(mean of patient MSE values); not mean patient RMSE"
    ):
        raise SynthesisError("Phase B PB-RMSE definition is invalid.")
    require_finite_number(phase_b_metrics["pooled_mae_mmol_L"], "Phase B pooled MAE")
    require_finite_number(phase_b_metrics["pooled_rmse_mmol_L"], "Phase B pooled RMSE")
    expected_phase_a_verbatim = {
        "mean_patient_bias": phase_a_document["mean_patient_bias"],
        "pb_mae": phase_a_document["pb_mae"],
        "pb_rmse": phase_a_document["pb_rmse"],
        "pooled_mae_mmol_L": phase_a_document["pooled_mae_mmol_L"],
        "pooled_rmse_mmol_L": phase_a_document["pooled_rmse_mmol_L"],
    }
    if document["phase_a_verbatim"] != expected_phase_a_verbatim:
        raise SynthesisError("Phase B's frozen Phase A copy is inconsistent.")
    gap = exact_keys(
        document["validation_optimism_gap"],
        {"gap_mae", "gap_rmse", "sign"},
        "Frozen A-B optimism gap",
    )
    if gap["sign"] != "PHASE_A_MINUS_PHASE_B":
        raise SynthesisError("Frozen A-B optimism-gap sign is invalid.")
    for metric in ("gap_mae", "gap_rmse"):
        record = exact_keys(
            gap[metric],
            {"point_estimate_mmol_L", "paired_ci_95_percentile_mmol_L"},
            f"Frozen {metric}",
        )
        require_finite_number(record["point_estimate_mmol_L"], f"{metric}.point")
        validate_interval(record["paired_ci_95_percentile_mmol_L"], "ci", metric)
    phase_block = {
        "source": PHASE_B_SOURCE_REL,
        "value_origin": "FROZEN_PHASE_B_HEADLINE_VALUES_COPIED_NOT_RECALCULATED",
        "validation_regime": PHASE_B_LABEL,
        "cohort": {"patient_count": 35, "spectrum_count": 4341},
        "frozen_headline_metrics": copy.deepcopy(phase_b_metrics),
        "frozen_uncertainty_provenance": copy.deepcopy(document["bootstrap"]),
    }
    gap_block = {
        "source": PHASE_B_SOURCE_REL,
        "value_origin": "FROZEN_PHASE_A_MINUS_PHASE_B_GAP_COPIED_NOT_RECOMPUTED",
        "frozen_validation_optimism_gap": copy.deepcopy(gap),
    }
    return phase_block, gap_block


def select_common33(document: Mapping[str, Any]) -> dict[str, Any]:
    exact_keys(
        document,
        {
            "analysis_label",
            "artifact_type",
            "common_cohort",
            "created_at_utc",
            "governance",
            "operation_counters",
            "output_package",
            "phase_a_common33",
            "phase_b_common33",
            "phase_c_common33",
            "safety_markers",
            "schema_version",
            "scientific_purpose",
            "scientific_scope",
            "status",
        },
        "Common-33 result",
    )
    cohort = document["common_cohort"]
    if (
        document["schema_version"] != "1.0"
        or document["status"] != "PASS"
        or document["artifact_type"]
        != "CROSS_PHASE_COMMON33_DESCRIPTIVE_SENSITIVITY"
        or document["analysis_label"] != COMMON33_LABEL
        or not isinstance(cohort, dict)
        or cohort.get("patient_count") != 33
        or cohort.get("patient_ids") != list(COMMON_PATIENT_IDS)
        or cohort.get("excluded_patients") != list(EXCLUDED_PATIENT_IDS)
        or cohort.get("phase_a_full_cohort_count") != 35
        or cohort.get("phase_b_full_cohort_count") != 35
        or cohort.get("phase_c_frozen_cohort_count") != 33
    ):
        raise SynthesisError("Common-33 cohort/identity contract is invalid.")
    safety = document["safety_markers"]
    if not isinstance(safety, dict) or any(safety.values()):
        raise SynthesisError("Common-33 safety boundary is invalid.")
    if document["operation_counters"].get("unauthorized_metrics_calculated") != 0:
        raise SynthesisError("Common-33 reports unauthorized metric activity.")
    phase_a = exact_keys(
        document["phase_a_common33"],
        {
            "mean_patient_bias_mmol_L",
            "patient_balanced_mae_mmol_L",
            "patient_balanced_rmse_mmol_L",
            "patient_count",
            "source",
            "value_origin",
        },
        "Common-33 Phase A",
    )
    phase_b = exact_keys(
        document["phase_b_common33"],
        {
            "mean_patient_bias_mmol_L",
            "patient_balanced_mae_mmol_L",
            "patient_balanced_rmse_mmol_L",
            "patient_count",
            "scientific_label",
            "source",
            "value_origin",
        },
        "Common-33 Phase B",
    )
    phase_c = document["phase_c_common33"]
    if (
        phase_a["patient_count"] != 33
        or phase_b["patient_count"] != 33
        or phase_b["scientific_label"] != PHASE_B_LABEL
        or not isinstance(phase_c, dict)
        or phase_c.get("patient_count") != 33
        or phase_c.get("scientific_label") != PHASE_C_LABEL
    ):
        raise SynthesisError("Common-33 phase labels/counts are invalid.")
    for phase_name, block in (("A", phase_a), ("B", phase_b)):
        for key in (
            "mean_patient_bias_mmol_L",
            "patient_balanced_mae_mmol_L",
            "patient_balanced_rmse_mmol_L",
        ):
            require_finite_number(block[key], f"Common-33 Phase {phase_name}.{key}")
    return {
        "source": COMMON33_SOURCE_REL,
        "value_origin": "FROZEN_COMMON33_VALUES_COPIED_NOT_REAGGREGATED",
        "analysis_label": COMMON33_LABEL,
        "common_cohort": copy.deepcopy(cohort),
        "phase_a_common33": copy.deepcopy(phase_a),
        "phase_b_common33": copy.deepcopy(phase_b),
    }


def select_phase_c(document: Mapping[str, Any]) -> dict[str, Any]:
    exact_keys(
        document,
        {
            "artifact_type",
            "bootstrap",
            "cohort",
            "created_at_utc",
            "data_access",
            "descriptive_pooled_metrics",
            "governance",
            "operation_counters",
            "output_package",
            "primary_metrics",
            "schema_version",
            "scientific_label",
            "scope_exclusions",
            "status",
        },
        "Phase C final",
    )
    cohort = document["cohort"]
    if (
        document["schema_version"] != "1.0"
        or document["status"] != "PASS"
        or document["artifact_type"] != "PHASE_C_FINAL_EVALUATION_METRICS"
        or document["scientific_label"] != PHASE_C_LABEL
        or not isinstance(cohort, dict)
        or cohort.get("patient_count") != 33
        or cohort.get("eligible_patient_ids") != list(COMMON_PATIENT_IDS)
        or cohort.get("ineligible_patient_ids") != list(EXCLUDED_PATIENT_IDS)
        or cohort.get("final_validation_spectrum_count") != 666
        or cohort.get("identity_coverage") != "666/666"
    ):
        raise SynthesisError("Phase C frozen identity/cohort contract is invalid.")
    primary = exact_keys(
        document["primary_metrics"],
        {"mean_patient_bias", "patient_balanced_mae", "patient_balanced_rmse"},
        "Phase C primary metrics",
    )
    mae = primary["patient_balanced_mae"]
    rmse = primary["patient_balanced_rmse"]
    bias = primary["mean_patient_bias"]
    if (
        mae.get("definition") != "mean(MAE_p)"
        or rmse.get("definition") != "sqrt(mean(MSE_p)); not mean(RMSE_p)"
        or rmse.get("definition_code") != "SQRT_MEAN_PATIENT_MSE"
        or bias.get("definition")
        != "mean(Bias_p), where Bias_p=mean(prediction-reference)"
    ):
        raise SynthesisError("Phase C frozen metric definitions are invalid.")
    for name, record in (("mae", mae), ("rmse", rmse), ("bias", bias)):
        require_finite_number(record.get("point_estimate_mmol_L"), f"Phase C {name}")
    return {
        "source": PHASE_C_SOURCE_REL,
        "value_origin": "FROZEN_PHASE_C_POINT_ESTIMATES_COPIED_NOT_RECALCULATED",
        "validation_regime": PHASE_C_LABEL,
        "cohort": {
            "patient_count": 33,
            "eligible_patient_ids": list(COMMON_PATIENT_IDS),
            "ineligible_patient_ids": list(EXCLUDED_PATIENT_IDS),
            "identity_coverage": "666/666",
        },
        "frozen_point_estimates": {
            "patient_balanced_mae": {
                "definition": mae["definition"],
                "point_estimate_mmol_L": mae["point_estimate_mmol_L"],
            },
            "patient_balanced_rmse": {
                "definition": rmse["definition"],
                "definition_code": rmse["definition_code"],
                "point_estimate_mmol_L": rmse["point_estimate_mmol_L"],
            },
            "mean_patient_bias": {
                "definition": bias["definition"],
                "point_estimate_mmol_L": bias["point_estimate_mmol_L"],
            },
        },
    }


def select_phase_d(document: Mapping[str, Any]) -> dict[str, Any]:
    exact_keys(
        document,
        {
            "analysis_population",
            "cd_group_sensitivity",
            "interpretation",
            "leave_one_out_influence",
            "operation_counters",
            "primary",
            "rho_direction_interpretation",
            "schema_version",
            "secondary",
            "software",
            "statistical_unit",
            "status",
        },
        "Phase D result",
    )
    interpretation = document["interpretation"]
    primary = document["primary"]
    if (
        document["schema_version"] != "1.0"
        or document["status"] != "PASS"
        or document["analysis_population"] != "FULL_35_PATIENT_PHASE_A_COHORT"
        or document["statistical_unit"] != "PATIENT"
        or not isinstance(primary, dict)
        or primary.get("n_patients") != 35
        or primary.get("diagnostic_variable") != "collection_depth_um"
        or primary.get("outcome") != "mae_mmol_L"
        or not isinstance(interpretation, dict)
        or interpretation.get("classification") != "PARTIALLY PERFORMANCE-INFORMED"
        or interpretation.get("observational_non_causal") is not True
        or interpretation.get("null_association_does_not_prove_depth_irrelevant")
        is not True
        or interpretation.get("association_establishes_causation") is not False
        or interpretation.get("patient_exclusion_performed") is not False
    ):
        raise SynthesisError("Phase D frozen identity/interpretation contract is invalid.")
    for key in ("spearman_rho", "monte_carlo_two_sided_p_value", "alpha"):
        require_finite_number(primary.get(key), f"Phase D primary.{key}")
    interval = primary.get("bootstrap_95_percent_ci")
    if not isinstance(interval, dict):
        raise SynthesisError("Phase D frozen primary interval is missing.")
    for key in ("rho_ci_lower", "rho_ci_upper", "confidence_level"):
        require_finite_number(interval.get(key), f"Phase D primary interval.{key}")
    return {
        "source": PHASE_D_SOURCE_REL,
        "value_origin": "FROZEN_PHASE_D_PRIMARY_RESULT_COPIED_NOT_REANALYZED",
        "scientific_label": PHASE_D_LABEL,
        "analysis_population": document["analysis_population"],
        "statistical_unit": document["statistical_unit"],
        "frozen_primary_diagnostic_result": copy.deepcopy(primary),
        "source_interpretation": copy.deepcopy(interpretation),
    }


def validate_cross_source_consistency(
    common_document: Mapping[str, Any], phase_c_document: Mapping[str, Any]
) -> None:
    common_c = common_document["phase_c_common33"]
    primary_c = phase_c_document["primary_metrics"]
    expected_pairs = (
        (
            common_c["patient_balanced_mae_mmol_L"],
            primary_c["patient_balanced_mae"]["point_estimate_mmol_L"],
        ),
        (
            common_c["patient_balanced_rmse_mmol_L"],
            primary_c["patient_balanced_rmse"]["point_estimate_mmol_L"],
        ),
        (
            common_c["mean_patient_bias_mmol_L"],
            primary_c["mean_patient_bias"]["point_estimate_mmol_L"],
        ),
    )
    if any(left != right for left, right in expected_pairs):
        raise SynthesisError("Frozen Common-33 and Phase C point estimates disagree.")


def validate_postparse_boundary() -> None:
    if (
        RESULT_ARTIFACTS_PARSED != 5
        or GOVERNANCE_ARTIFACTS_PARSED != 8
        or not all_new_activity_is_zero()
    ):
        raise SynthesisError("Final-synthesis operation boundary is invalid.")


def operation_counters() -> dict[str, int]:
    return {
        "governed_result_artifacts_parsed": RESULT_ARTIFACTS_PARSED,
        "governance_lock_or_audit_artifacts_parsed": GOVERNANCE_ARTIFACTS_PARSED,
        "new_metrics_calculated": NEW_METRICS_CALCULATED,
        "new_statistics_calculated": NEW_STATISTICS_CALCULATED,
        "new_inferential_statistics_calculated": NEW_INFERENTIAL_STATISTICS_CALCULATED,
        "new_confidence_intervals_calculated": NEW_CONFIDENCE_INTERVALS_CALCULATED,
        "new_p_values_calculated": NEW_P_VALUES_CALCULATED,
        "bootstrap_operations_executed": BOOTSTRAP_OPERATIONS_EXECUTED,
        "permutation_operations_executed": PERMUTATION_OPERATIONS_EXECUTED,
        "correlation_operations_executed": CORRELATION_OPERATIONS_EXECUTED,
        "cross_phase_differences_calculated": CROSS_PHASE_DIFFERENCES_CALCULATED,
        "validation_optimism_gap_recomputed": OPTIMISM_GAP_RECOMPUTED,
        "model_operations_executed": MODEL_OPERATIONS_EXECUTED,
        "preprocessing_operations_executed": PREPROCESSING_OPERATIONS_EXECUTED,
        "prediction_files_accessed": PREDICTION_FILES_ACCESSED,
        "reference_files_accessed": REFERENCE_FILES_ACCESSED,
        "metadata_files_accessed": METADATA_FILES_ACCESSED,
        "existing_project_files_written": EXISTING_PROJECT_FILES_WRITTEN,
    }


def build_output_document(
    context: PreparseContext,
    phase_a: Mapping[str, Any],
    phase_b: Mapping[str, Any],
    frozen_gap: Mapping[str, Any],
    common33: Mapping[str, Any],
    phase_c: Mapping[str, Any],
    phase_d: Mapping[str, Any],
) -> dict[str, Any]:
    document = {
        "schema_version": "1.0",
        "artifact_type": "FINAL_CROSS_PHASE_FROZEN_RESULT_SYNTHESIS",
        "status": "PASS",
        "created_at_utc": utc_now(),
        "scientific_purpose": (
            "Synthesize already-frozen Phase A, Phase B, Common-33, Phase C, and "
            "Phase D results without recalculation or new inference."
        ),
        "source_only_synthesis": True,
        "phase_a": dict(phase_a),
        "phase_b": dict(phase_b),
        "preserved_phase_a_minus_phase_b_validation_optimism_gap": dict(frozen_gap),
        "common33_descriptive": dict(common33),
        "phase_c": dict(phase_c),
        "phase_d": dict(phase_d),
        "allowed_scientific_interpretation": list(ALLOWED_INTERPRETATIONS),
        "interpretation_restrictions": list(INTERPRETATION_RESTRICTIONS),
        "governance": {
            "script_38_sha256": context.script_sha256,
            "source_sha256": dict(sorted(EXPECTED_RESULT_HASHES.items())),
            "authority_sha256": dict(sorted(context.authority_hashes.items())),
            "all_source_lock_bindings_verified_before_result_parsing": True,
            "phase_c_lock_member_files_traversed": False,
            "preparse_authority_snapshot_sha256": (
                context.frozen_snapshot.canonical_sha256
            ),
        },
        "operation_counters": operation_counters(),
        "safety_markers": {
            "new_metrics_calculated": False,
            "new_statistics_calculated": False,
            "new_inferential_statistics_calculated": False,
            "new_confidence_intervals_calculated": False,
            "new_p_values_calculated": False,
            "bootstrap_executed": False,
            "permutation_executed": False,
            "correlation_executed": False,
            "new_a_c_or_b_c_differences_calculated": False,
            "validation_optimism_gap_recomputed": False,
            "models_or_preprocessing_executed": False,
            "predictions_accessed": False,
            "references_accessed": False,
            "metadata_accessed": False,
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
    exact_keys(
        document,
        {
            "schema_version",
            "artifact_type",
            "status",
            "created_at_utc",
            "scientific_purpose",
            "source_only_synthesis",
            "phase_a",
            "phase_b",
            "preserved_phase_a_minus_phase_b_validation_optimism_gap",
            "common33_descriptive",
            "phase_c",
            "phase_d",
            "allowed_scientific_interpretation",
            "interpretation_restrictions",
            "governance",
            "operation_counters",
            "safety_markers",
            "output_package",
        },
        "Final synthesis output",
    )
    if (
        document["schema_version"] != "1.0"
        or document["artifact_type"]
        != "FINAL_CROSS_PHASE_FROZEN_RESULT_SYNTHESIS"
        or document["status"] != "PASS"
        or document["source_only_synthesis"] is not True
        or document["phase_a"]["validation_regime"] != PHASE_A_LABEL
        or document["phase_b"]["validation_regime"] != PHASE_B_LABEL
        or document["phase_c"]["validation_regime"] != PHASE_C_LABEL
        or document["common33_descriptive"]["analysis_label"] != COMMON33_LABEL
        or document["phase_d"]["scientific_label"] != PHASE_D_LABEL
    ):
        raise SynthesisError("Final synthesis identity/label contract is invalid.")
    if document["common33_descriptive"]["common_cohort"]["patient_ids"] != list(
        COMMON_PATIENT_IDS
    ):
        raise SynthesisError("Final synthesis common cohort is invalid.")
    if document["governance"]["source_sha256"] != dict(
        sorted(EXPECTED_RESULT_HASHES.items())
    ):
        raise SynthesisError("Final synthesis source hashes are invalid.")
    if document["operation_counters"] != operation_counters():
        raise SynthesisError("Final synthesis operation counters are invalid.")
    if any(document["safety_markers"].values()):
        raise SynthesisError("A prohibited final-synthesis safety marker is true.")
    if document["output_package"] != {
        "directory": OUTPUT_REL,
        "files": list(OUTPUT_NAMES),
        "lock_written_last": True,
    }:
        raise SynthesisError("Final synthesis output-package contract is invalid.")
    if not all_json_numbers_are_finite(document):
        raise SynthesisError("Final synthesis contains a non-finite number.")


def number_text(value: Any, name: str) -> str:
    require_finite_number(value, name)
    return json.dumps(value, allow_nan=False)


def interval_text(record: Mapping[str, Any], key: str, name: str) -> str:
    interval = record[key]
    lower = number_text(interval["lower"], f"{name}.lower")
    upper = number_text(interval["upper"], f"{name}.upper")
    return f"[{lower}, {upper}]"


def build_report(document: Mapping[str, Any]) -> str:
    phase_a = document["phase_a"]["frozen_headline_metrics"]
    phase_b = document["phase_b"]["frozen_headline_metrics"]
    phase_c = document["phase_c"]["frozen_point_estimates"]
    common = document["common33_descriptive"]
    common_a = common["phase_a_common33"]
    common_b = common["phase_b_common33"]
    gap = document[
        "preserved_phase_a_minus_phase_b_validation_optimism_gap"
    ]["frozen_validation_optimism_gap"]
    phase_d = document["phase_d"]["frozen_primary_diagnostic_result"]
    d_interval = phase_d["bootstrap_95_percent_ci"]
    lines = [
        "# Final Cross-Phase Frozen-Result Synthesis",
        "",
        "FROZEN-RESULT SYNTHESIS ONLY — no new statistic or metric was calculated.",
        "",
        f"**Phase A:** {PHASE_A_LABEL}",
        "",
        f"**Phase B:** {PHASE_B_LABEL}",
        "",
        f"**Phase C:** {PHASE_C_LABEL}",
        "",
        f"**Common-33:** {COMMON33_LABEL}",
        "",
        f"**Phase D:** {PHASE_D_LABEL}",
        "",
        "## Frozen Phase A headline metrics",
        "",
        "| Metric | Frozen point estimate | Frozen 95% interval |",
        "|---|---:|---:|",
        (
            "| PB-MAE | "
            f"{number_text(phase_a['pb_mae']['point_estimate_mmol_L'], 'A MAE')} | "
            f"{interval_text(phase_a['pb_mae'], 'ci_95_percentile_mmol_L', 'A MAE')} |"
        ),
        (
            "| PB-RMSE | "
            f"{number_text(phase_a['pb_rmse']['point_estimate_mmol_L'], 'A RMSE')} | "
            f"{interval_text(phase_a['pb_rmse'], 'ci_95_percentile_mmol_L', 'A RMSE')} |"
        ),
        (
            "| Mean patient bias | "
            f"{number_text(phase_a['mean_patient_bias']['point_estimate_mmol_L'], 'A bias')} | "
            f"{interval_text(phase_a['mean_patient_bias'], 'ci_95_percentile_mmol_L', 'A bias')} |"
        ),
        (
            "| Pooled MAE | "
            f"{number_text(phase_a['pooled_mae_mmol_L'], 'A pooled MAE')} | — |"
        ),
        (
            "| Pooled RMSE | "
            f"{number_text(phase_a['pooled_rmse_mmol_L'], 'A pooled RMSE')} | — |"
        ),
        "",
        "## Frozen Phase B headline metrics",
        "",
        "| Metric | Frozen point estimate | Frozen 95% interval |",
        "|---|---:|---:|",
        (
            "| PB-MAE | "
            f"{number_text(phase_b['pb_mae']['point_estimate_mmol_L'], 'B MAE')} | "
            f"{interval_text(phase_b['pb_mae'], 'ci_95_percentile_mmol_L', 'B MAE')} |"
        ),
        (
            "| PB-RMSE | "
            f"{number_text(phase_b['pb_rmse']['point_estimate_mmol_L'], 'B RMSE')} | "
            f"{interval_text(phase_b['pb_rmse'], 'ci_95_percentile_mmol_L', 'B RMSE')} |"
        ),
        (
            "| Mean patient bias | "
            f"{number_text(phase_b['mean_patient_bias']['point_estimate_mmol_L'], 'B bias')} | "
            f"{interval_text(phase_b['mean_patient_bias'], 'ci_95_percentile_mmol_L', 'B bias')} |"
        ),
        (
            "| Pooled MAE | "
            f"{number_text(phase_b['pooled_mae_mmol_L'], 'B pooled MAE')} | — |"
        ),
        (
            "| Pooled RMSE | "
            f"{number_text(phase_b['pooled_rmse_mmol_L'], 'B pooled RMSE')} | — |"
        ),
        "",
        "## Existing frozen Phase A-minus-Phase B Validation Optimism Gap",
        "",
        "This result is copied exactly from the frozen Phase B authority and was not recomputed.",
        "",
        "| Frozen gap | Point estimate | Frozen paired 95% interval |",
        "|---|---:|---:|",
        (
            "| MAE | "
            f"{number_text(gap['gap_mae']['point_estimate_mmol_L'], 'gap MAE')} | "
            f"{interval_text(gap['gap_mae'], 'paired_ci_95_percentile_mmol_L', 'gap MAE')} |"
        ),
        (
            "| RMSE | "
            f"{number_text(gap['gap_rmse']['point_estimate_mmol_L'], 'gap RMSE')} | "
            f"{interval_text(gap['gap_rmse'], 'paired_ci_95_percentile_mmol_L', 'gap RMSE')} |"
        ),
        "",
        "## Common-33 descriptive sensitivity values",
        "",
        "No common-33 value was reaggregated by this synthesis.",
        "",
        "| Frozen regime | PB-MAE | PB-RMSE | Mean patient bias |",
        "|---|---:|---:|---:|",
        (
            "| Phase A common-33 | "
            f"{number_text(common_a['patient_balanced_mae_mmol_L'], 'common A MAE')} | "
            f"{number_text(common_a['patient_balanced_rmse_mmol_L'], 'common A RMSE')} | "
            f"{number_text(common_a['mean_patient_bias_mmol_L'], 'common A bias')} |"
        ),
        (
            "| Phase B common-33 | "
            f"{number_text(common_b['patient_balanced_mae_mmol_L'], 'common B MAE')} | "
            f"{number_text(common_b['patient_balanced_rmse_mmol_L'], 'common B RMSE')} | "
            f"{number_text(common_b['mean_patient_bias_mmol_L'], 'common B bias')} |"
        ),
        "",
        "## Frozen Phase C point estimates",
        "",
        "| Metric | Frozen point estimate |",
        "|---|---:|",
        (
            "| PB-MAE | "
            f"{number_text(phase_c['patient_balanced_mae']['point_estimate_mmol_L'], 'C MAE')} |"
        ),
        (
            "| PB-RMSE | "
            f"{number_text(phase_c['patient_balanced_rmse']['point_estimate_mmol_L'], 'C RMSE')} |"
        ),
        (
            "| Mean patient bias | "
            f"{number_text(phase_c['mean_patient_bias']['point_estimate_mmol_L'], 'C bias')} |"
        ),
        "",
        "## Frozen Phase D primary diagnostic result",
        "",
        (
            "The displayed diagnostic was copied from the frozen Phase D authority "
            "and was not reanalyzed."
        ),
        "",
        f"- Analysis population: {document['phase_d']['analysis_population']}",
        f"- Diagnostic variable: {phase_d['diagnostic_variable']}",
        f"- Outcome: {phase_d['outcome']}",
        f"- Frozen Spearman rho: {number_text(phase_d['spearman_rho'], 'D rho')}",
        (
            "- Frozen two-sided Monte Carlo p-value: "
            f"{number_text(phase_d['monte_carlo_two_sided_p_value'], 'D p-value')}"
        ),
        (
            "- Frozen bootstrap 95% interval for rho: "
            f"[{number_text(d_interval['rho_ci_lower'], 'D lower')}, "
            f"{number_text(d_interval['rho_ci_upper'], 'D upper')}]"
        ),
        "",
        "## Allowed scientific interpretation",
        "",
        *(f"- {statement}" for statement in ALLOWED_INTERPRETATIONS),
        "",
        "## Interpretation restrictions",
        "",
        *(f"- {statement}" for statement in INTERPRETATION_RESTRICTIONS),
        "",
        (
            "No new statistic, metric, confidence interval, p-value, bootstrap, "
            "permutation, correlation, cross-phase difference, or optimism gap was calculated."
        ),
        "",
    ]
    report = "\n".join(lines)
    required = (
        PHASE_A_LABEL,
        PHASE_B_LABEL,
        PHASE_C_LABEL,
        COMMON33_LABEL,
        PHASE_D_LABEL,
        "The Phase D null result does not prove that collection depth is irrelevant.",
    )
    if any(statement not in report for statement in required):
        raise SynthesisError("Final synthesis report is missing a required boundary.")
    return report


def write_exclusive(path: Path, payload: bytes) -> str:
    expected_hash = sha256_bytes(payload)
    created_identity: tuple[int, int] | None = None
    try:
        with path.open("xb") as handle:
            details = os.fstat(handle.fileno())
            created_identity = (int(details.st_dev), int(details.st_ino))
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if sha256_file(path) != expected_hash:
            raise SynthesisError(f"Exclusive output write did not round trip: {path}")
        return expected_hash
    except BaseException:
        if created_identity is not None and path_lexists(path):
            try:
                if (
                    is_link_or_reparse(path)
                    or not path.is_file()
                    or directory_identity(path) != created_identity
                ):
                    raise SynthesisError(
                        f"Refused to remove an unproven partial output: {path}"
                    )
                path.unlink()
            except BaseException as cleanup_exc:
                raise SynthesisError(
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
    except (OSError, SynthesisError):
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
        raise SynthesisError(f"Refused to remove an unproven output directory: {path}")
    shutil.rmtree(path)


def validate_lock_members(entries: Mapping[str, str], staging: Path | None = None) -> None:
    staged_members = {
        JSON_OUTPUT_REL: "final_cross_phase_synthesis.json",
        REPORT_OUTPUT_REL: "final_cross_phase_synthesis_report.md",
    }
    for relative, expected in entries.items():
        if staging is not None and relative in staged_members:
            path = staging / staged_members[relative]
            if is_link_or_reparse(path) or not path.is_file():
                raise SynthesisError(f"Missing staged lock member: {relative}")
        else:
            path = require_regular_file(relative)
        if sha256_file(path) != expected:
            raise SynthesisError(f"Final synthesis lock member changed: {relative}")


def validate_staged_outputs(
    staging: Path,
    expected_document: Mapping[str, Any],
    expected_report: str,
    expected_lock_entries: Mapping[str, str],
) -> None:
    if {member.name for member in staging.iterdir()} != set(OUTPUT_NAMES):
        raise SynthesisError("Staged final-synthesis member set is not exact.")
    json_path = staging / "final_cross_phase_synthesis.json"
    report_path = staging / "final_cross_phase_synthesis_report.md"
    lock_path = staging / "final_cross_phase_synthesis_lock.sha256"
    reloaded = parse_json_payload(json_path.read_bytes(), str(json_path))
    if reloaded != expected_document:
        raise SynthesisError("Staged synthesis JSON round trip changed frozen values.")
    validate_output_document(reloaded)
    if report_path.read_text(encoding="utf-8") != expected_report:
        raise SynthesisError("Staged synthesis report round trip failed.")
    if strict_sha256_manifest(lock_path) != dict(expected_lock_entries):
        raise SynthesisError("Staged final-synthesis lock is invalid.")
    validate_lock_members(expected_lock_entries, staging=staging)
    lock_mtime = lock_path.stat().st_mtime_ns
    if any(
        (staging / name).stat().st_mtime_ns > lock_mtime for name in OUTPUT_NAMES[:-1]
    ):
        raise SynthesisError("Final-synthesis lock was not written last.")


def publish_outputs(
    capability: _BuildCapability,
    context: PreparseContext,
    document: Mapping[str, Any],
    report: str,
) -> dict[str, str]:
    require_capability(capability, context)
    require_output_absent()
    reverify_context(context)
    staging = OUTPUT_PARENT / f".final_synthesis.{uuid.uuid4().hex}.tmp"
    staging_identity: tuple[int, int] | None = None
    owned_hashes: dict[str, str] = {}
    published = False
    try:
        staging.mkdir()
        staging_identity = directory_identity(staging)
        json_bytes = (
            json.dumps(document, indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode("utf-8")
        report_bytes = report.encode("utf-8")
        owned_hashes["final_cross_phase_synthesis.json"] = write_exclusive(
            staging / "final_cross_phase_synthesis.json", json_bytes
        )
        owned_hashes["final_cross_phase_synthesis_report.md"] = write_exclusive(
            staging / "final_cross_phase_synthesis_report.md", report_bytes
        )
        lock_entries = {
            JSON_OUTPUT_REL: owned_hashes["final_cross_phase_synthesis.json"],
            REPORT_OUTPUT_REL: owned_hashes["final_cross_phase_synthesis_report.md"],
            SCRIPT_REL: context.script_sha256,
            **context.authority_hashes,
        }
        lock_bytes = canonical_lock(lock_entries)
        owned_hashes["final_cross_phase_synthesis_lock.sha256"] = write_exclusive(
            staging / "final_cross_phase_synthesis_lock.sha256", lock_bytes
        )
        validate_staged_outputs(staging, document, report, lock_entries)
        reverify_context_without_snapshot(context)
        if snapshot_authorized_state() != context.frozen_snapshot:
            raise SynthesisError("An authorized artifact changed before output commit.")
        if path_lexists(OUTPUT_DIR):
            raise SynthesisError("Final synthesis output appeared before commit.")
        os.rename(staging, OUTPUT_DIR)
        published = True
        if staging_identity is None or not owned_flat_directory_matches(
            OUTPUT_DIR, staging_identity, owned_hashes, exact_names=True
        ):
            raise SynthesisError("Published final-synthesis ownership check failed.")
        published_lock = strict_sha256_manifest(
            OUTPUT_DIR / "final_cross_phase_synthesis_lock.sha256"
        )
        if published_lock != lock_entries:
            raise SynthesisError("Published final-synthesis lock changed.")
        validate_lock_members(published_lock)
        reverify_context_without_snapshot(context)
        if snapshot_authorized_state() != context.frozen_snapshot:
            raise SynthesisError("An authorized artifact changed after output commit.")
        return {
            f"{OUTPUT_REL}/{name}": sha256_file(OUTPUT_DIR / name)
            for name in OUTPUT_NAMES
        }
    except BaseException:
        cleanup_target = OUTPUT_DIR if published else staging
        if staging_identity is not None and path_lexists(cleanup_target):
            remove_owned_flat_directory(
                cleanup_target,
                staging_identity,
                owned_hashes,
                exact_names=published,
            )
        raise


def run_build() -> None:
    context = build_preparse_context()
    capability = mint_build_capability(context)
    phase_a_document = load_result_authority(
        capability, context, PHASE_A_SOURCE_REL
    )
    phase_b_document = load_result_authority(
        capability, context, PHASE_B_SOURCE_REL
    )
    common_document = load_result_authority(capability, context, COMMON33_SOURCE_REL)
    phase_c_document = load_result_authority(capability, context, PHASE_C_SOURCE_REL)
    phase_d_document = load_result_authority(capability, context, PHASE_D_SOURCE_REL)
    for name, document in (
        ("Phase A", phase_a_document),
        ("Phase B", phase_b_document),
        ("Common-33", common_document),
        ("Phase C", phase_c_document),
        ("Phase D", phase_d_document),
    ):
        if not all_json_numbers_are_finite(document):
            raise SynthesisError(f"{name} frozen authority contains a non-finite number.")
    phase_a = select_phase_a(phase_a_document)
    phase_b, frozen_gap = select_phase_b(phase_b_document, phase_a_document)
    common33 = select_common33(common_document)
    phase_c = select_phase_c(phase_c_document)
    phase_d = select_phase_d(phase_d_document)
    validate_cross_source_consistency(common_document, phase_c_document)
    validate_postparse_boundary()
    reverify_context(context)
    document = build_output_document(
        context, phase_a, phase_b, frozen_gap, common33, phase_c, phase_d
    )
    report = build_report(document)
    output_hashes = publish_outputs(capability, context, document, report)
    print("FINAL CROSS-PHASE FROZEN-RESULT SYNTHESIS")
    print("Status: PASS")
    print("Governed result artifacts parsed: 5")
    print("New statistics calculated: 0")
    print("Model/preprocessing operations: 0")
    print("Prediction/reference/metadata access: 0")
    print(f"Script 38 SHA-256: {context.script_sha256}")
    for relative, digest in output_hashes.items():
        print(f"{relative} SHA-256: {digest}")
    print("STOP")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the governed final frozen-result cross-phase synthesis."
    )
    parser.add_argument(
        "--build",
        action="store_true",
        help="Build the authorized read-only synthesis output package.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.build:
        print("No action selected; governed result contents were not parsed.")
        return 0
    try:
        run_build()
    except Exception as exc:
        print("FINAL CROSS-PHASE FROZEN-RESULT SYNTHESIS")
        print("Status: FAIL")
        print(f"Reason: {type(exc).__name__}: {exc}")
        print(f"Governed result artifacts parsed: {RESULT_ARTIFACTS_PARSED}")
        print(f"New statistics calculated: {NEW_STATISTICS_CALCULATED}")
        print(f"Prediction files accessed: {PREDICTION_FILES_ACCESSED}")
        print(f"Reference files accessed: {REFERENCE_FILES_ACCESSED}")
        print(f"Metadata files accessed: {METADATA_FILES_ACCESSED}")
        print("STOP")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
