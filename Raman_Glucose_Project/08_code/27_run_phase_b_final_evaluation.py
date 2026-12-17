"""Governed Phase B final-evaluation engine.

``--preflight`` validates only frozen hashes, locked reference-free prediction
packages, prediction structure, and exact Phase B outer-manifest identities.
It never opens metadata as CSV and cannot reach reference, metric, bootstrap,
or Validation Optimism Gap routines.

``--evaluate`` is implemented for a later, explicit authorization.  It reruns
the complete structural gate before minting a private evaluation capability.
This file must be invoked with ``--preflight`` for the current step.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


# Thread policy is fixed before numerical libraries are imported.
for _thread_variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
):
    os.environ[_thread_variable] = "1"

import numpy as np
import pandas as pd


ENGINE_VERSION = "1.0"
EXPECTED_SPECTRA = 4_341
EXPECTED_PATIENTS = 35
EXPECTED_FOLD_COUNTS = {1: 869, 2: 868, 3: 868, 4: 868, 5: 868}
EXPECTED_CANDIDATES = 129
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20260804
CONSISTENCY_RTOL = 1e-12
CONSISTENCY_ATOL = 1e-12
REQUIRED_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. "
    "Not a valid estimate of unseen-patient generalization."
)
PB_RMSE_DEFINITION = "SQRT_MEAN_PATIENT_MSE"
PRIMARY_GAP_SIGN = "PHASE_A_MINUS_PHASE_B"

PHASE_B_RELATIVE = Path("05_modeling/phase_b_random_spectrum_leakage")
RUNTIME_RELATIVE = PHASE_B_RELATIVE / "runtime"
FINAL_EVALUATION_RELATIVE = PHASE_B_RELATIVE / "final_evaluation"
EVALUATION_RESULTS_RELATIVE = FINAL_EVALUATION_RELATIVE / "results"
PREFLIGHT_RELATIVE = (
    FINAL_EVALUATION_RELATIVE / "phase_b_final_evaluation_preflight.json"
)
SCRIPT_RELATIVE = Path("08_code/27_run_phase_b_final_evaluation.py")
PROTOCOL_RELATIVE = Path(
    "02_audit/phase_b_final_evaluation_and_validation_optimism_gap_protocol.md"
)
FREEZE_SCRIPT_RELATIVE = Path("08_code/26_freeze_phase_b_final_evaluation_protocol.py")
PROTOCOL_SIDECAR_RELATIVE = Path(
    "02_audit/phase_b_final_evaluation_protocol_hashes.sha256"
)
OUTER_MANIFEST_RELATIVE = (
    PHASE_B_RELATIVE / "outer_spectrum_fold_manifest.csv"
)
INNER_MANIFEST_RELATIVE = (
    PHASE_B_RELATIVE / "inner_spectrum_fold_manifest.csv"
)
JOINT_REGISTRY_RELATIVE = Path(
    "02_audit/joint_preprocessing_model_registry.csv"
)
METADATA_RELATIVE = Path("01_raw_extracted/metadata.csv")
SCRIPT_25_RELATIVE = Path("08_code/25_run_phase_b_random_spectrum_leakage.py")
PREFLIGHT_V2_RELATIVE = PHASE_B_RELATIVE / "phase_b_execution_preflight_v2.json"

EXPECTED_PROTOCOL_SHA256 = (
    "dc97734374a34678781ba2512865daea322faaa44288863cd7f0cbc192200b40"
)
EXPECTED_FREEZE_SCRIPT_SHA256 = (
    "47e7429fa57f6df162f09f443affdfb5d19d1362d6a18c532caef83668f019e6"
)
EXPECTED_PROTOCOL_SIDECAR_SHA256 = (
    "3b86ac1c69454630bf265f28a2b8d0177598e079d17302c6267925164b5668a0"
)
EXPECTED_SCRIPT_25_SHA256 = (
    "e4691d2bf6449c68158c05450202678bf7b5dfa02cae8c6ca77e71e178440406"
)
EXPECTED_PREFLIGHT_V2_SHA256 = (
    "aef3946be53217b2d2e52dd3f5768dd400938defd1d1f1247bd51d371e315f04"
)

EXPECTED_PHASE_A_HASHES = {
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv": "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48",
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json": "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227",
    "02_audit/participant_disjoint_outer_fold_manifest.csv": "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f",
    "02_audit/phase_a_final_evaluation_protocol.md": "5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18",
    "02_audit/phase_a_final_evaluation_ci_amendment_01.md": "bd8a50e89730482f2ac380410317f534b8040a5b2d1972eca3d5dfba6c250fa2",
}

# These are the 22 source roots frozen into every Script-25 outer lock.
EXPECTED_PHASE_B_SOURCE_HASHES = {
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md": "10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8",
    "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv": "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0",
    "05_modeling/phase_b_random_spectrum_leakage/inner_spectrum_fold_manifest.csv": "a7b7ee17d530c01f3910ab6a32008013cb2e2f4c6c802ab2256a37c120a063e4",
    "05_modeling/phase_b_random_spectrum_leakage/split_balance_report.md": "94868578917ecd949e904fcd6be585cc7c23f48d95cd73adc0e84fac129e356e",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_audit.json": "33143279ee8e8fcb01c10a924c55752ce3aeb9810bcb3992e97da45e7961d407",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256": "7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4",
    "02_audit/preprocessing_candidate_registry.csv": "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba",
    "02_audit/model_candidate_registry.csv": "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15",
    "02_audit/joint_preprocessing_model_registry.csv": "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd",
    "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
    "01_raw_extracted/spectra.npy": "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d",
    "01_raw_extracted/raman_axis.npy": "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c",
    "08_code/raman_preprocessing.py": "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0",
    "08_code/raman_models.py": "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb",
    "08_code/23_run_phase_b_random_spectrum_leakage.py": "f1eea62af9d8db6dbe2cd02a66e86ff43019ce3ce62dbb8368c12fecb677ce9e",
    "02_audit/phase_b_implementation_contract_amendment_01.md": "954c3b584303e98c02f75d44b7a1fdbdf0e8266026d4125f81ec8609c6d7be0d",
    "08_code/phase_b_preprocessing_adapter.py": "b28a1c4f99f4dd531239e63db83d590321c2661f4a5dc8c4330f6b39fbcfcbe7",
    "08_code/phase_b_model_adapter.py": "ee71d9bea148c60a555428789356cbe87bc571c88cb06121fdc67b6519fafc29",
    "08_code/24_validate_phase_b_compatibility.py": "b736ec0f6f409edecefc2e106dadcfe8e70dd41ed1e685b00a9acff01427ded3",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_implementation_compatibility_audit.json": "91f4a41674d474f3dcc9a5a0e1de242988240e219dbdb47c3603b9956a1513ad",
    "02_audit/phase_b_implementation_compatibility_hashes.sha256": "e2b526d7ecca13b6ec17987237d214dd50a42efc0de91c7aea127c84aa73dbc9",
    "05_modeling/phase_b_random_spectrum_leakage/phase_b_execution_preflight.json": "b994f426b8567963f8fe1adb1009d1c24247eb0554b18b9a1fcf35796fe0db96",
}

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
OUTER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_test_fold",
)
PATIENT_METRIC_COLUMNS = (
    "patient_id",
    "n_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
PHASE_A_PATIENT_COLUMNS = (
    "patient_id",
    "outer_fold",
    "n_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
BOOTSTRAP_COLUMNS = (
    "bootstrap_replicate",
    "phase_a_pb_mae_mmol_L",
    "phase_a_pb_rmse_mmol_L",
    "phase_a_mean_patient_bias_mmol_L",
    "phase_b_pb_mae_mmol_L",
    "phase_b_pb_rmse_mmol_L",
    "phase_b_mean_patient_bias_mmol_L",
    "gap_mae_mmol_L",
    "gap_rmse_mmol_L",
)
EVALUATION_OUTPUT_NAMES = (
    "phase_b_patient_metrics.csv",
    "phase_b_paired_bootstrap_replicates.csv",
    "phase_b_final_metrics_and_validation_optimism_gap.json",
    "phase_b_final_evaluation_audit.json",
    "phase_b_final_evaluation_hashes.sha256",
)
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


# Activity counters are process-local evidence.  The preflight report requires
# every one of these to remain zero.
REFERENCE_ROWS_LOADED = 0
PHASE_B_PERFORMANCE_CALCULATIONS = 0
PHASE_A_PATIENT_METRIC_RECALCULATIONS = 0
BOOTSTRAP_REPLICATES_EXECUTED = 0
VALIDATION_OPTIMISM_GAP_CALCULATIONS = 0


class PhaseBFinalEvaluationError(RuntimeError):
    """Fail-closed protocol, structural, or evaluation error."""


class CheckRecorder:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []

    def add(
        self,
        check_id: str,
        expected: Any,
        observed: Any,
        passed: bool,
        details: str = "",
    ) -> None:
        self.checks.append(
            {
                "id": str(check_id),
                "expected": json_safe(expected),
                "observed": json_safe(observed),
                "status": "PASS" if bool(passed) else "FAIL",
                "details": str(details),
            }
        )

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(
            row["status"] == "PASS" for row in self.checks
        )


@dataclass
class StructuralContext:
    predictions: pd.DataFrame
    outer_manifest: pd.DataFrame
    lock_entries: dict[int, dict[str, str]]
    lock_hashes: dict[int, str]


_EVALUATION_SENTINEL = object()


class _EvaluationCapability:
    """Private capability minted only after a fresh complete structural PASS."""

    def __init__(
        self,
        sentinel: object,
        structural_report_sha256: str,
        script_sha256: str,
        published_preflight_sha256: str,
    ) -> None:
        if sentinel is not _EVALUATION_SENTINEL:
            raise PhaseBFinalEvaluationError("Invalid evaluation capability.")
        self._sentinel = sentinel
        self.structural_report_sha256 = str(structural_report_sha256)
        self.script_sha256 = str(script_sha256)
        self.published_preflight_sha256 = str(published_preflight_sha256)


def locate_root() -> Path:
    root = Path(__file__).resolve().parents[1]
    if not (root / "08_code").is_dir() or not (root / PHASE_B_RELATIVE).is_dir():
        raise PhaseBFinalEvaluationError(
            f"Project root could not be resolved from {__file__}."
        )
    return root


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_array(value: np.ndarray) -> str:
    array = np.ascontiguousarray(value)
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode("utf-8"))
    digest.update(str(tuple(array.shape)).encode("utf-8"))
    digest.update(array.tobytes())
    return digest.hexdigest()


def canonical_identity_hash(keys: Iterable[tuple[str, int, int]]) -> str:
    records = sorted(
        f"{str(spectrum_id)}|{int(source_row)}|{int(patient_id)}"
        for spectrum_id, source_row, patient_id in keys
    )
    return hashlib.sha256("\n".join(records).encode("utf-8")).hexdigest()


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_safe(item) for item in value]
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        raise PhaseBFinalEvaluationError("Non-finite value cannot be serialized.")
    return value


def json_numbers_are_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(json_numbers_are_finite(item) for item in value.values())
    if isinstance(value, list):
        return all(json_numbers_are_finite(item) for item in value)
    if isinstance(value, float):
        return bool(np.isfinite(value))
    return True


def read_json(path: Path) -> dict[str, Any]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise PhaseBFinalEvaluationError(f"Expected JSON object: {path}")
    return document


def require_regular_file(root: Path, relative: str | Path) -> Path:
    candidate = root / relative
    if candidate.is_symlink() or not candidate.is_file():
        raise PhaseBFinalEvaluationError(
            f"Required regular file is missing or unsafe: {relative}"
        )
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise PhaseBFinalEvaluationError(
            f"Required path escapes the project root: {relative}"
        ) from exc
    return resolved


def project_relative(root: Path, path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(root.resolve()).as_posix()
    except ValueError as exc:
        raise PhaseBFinalEvaluationError(
            f"Path escapes project root: {path}"
        ) from exc


def read_header(path: Path) -> tuple[str, ...]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return tuple(next(csv.reader(handle)))


def integral_array(series: pd.Series, name: str) -> np.ndarray:
    numeric = pd.to_numeric(series, errors="coerce").to_numpy(dtype=np.float64)
    if not np.isfinite(numeric).all() or not np.all(numeric == np.floor(numeric)):
        raise PhaseBFinalEvaluationError(
            f"Column {name} must contain finite exact integers."
        )
    return numeric.astype(np.int64)


def read_sidecar_strict(
    root: Path,
    sidecar: Path,
    *,
    expected_members: dict[str, str] | None = None,
) -> dict[str, str]:
    if sidecar.is_symlink() or not sidecar.is_file():
        raise PhaseBFinalEvaluationError(f"Missing or unsafe sidecar: {sidecar}")
    raw = sidecar.read_bytes()
    if not raw or not raw.endswith(b"\n") or b"\r" in raw:
        raise PhaseBFinalEvaluationError(
            f"Sidecar must be non-empty canonical LF text: {sidecar}"
        )
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise PhaseBFinalEvaluationError(f"Sidecar is not ASCII: {sidecar}") from exc
    lines = text[:-1].split("\n")
    entries: dict[str, str] = {}
    ordered_members: list[str] = []
    for line_number, line in enumerate(lines, start=1):
        match = re.fullmatch(r"([0-9a-f]{64})  ([^\\]+)", line)
        if match is None:
            raise PhaseBFinalEvaluationError(
                f"Malformed sidecar line {line_number} in {sidecar}: {line!r}"
            )
        digest, member = match.groups()
        member_path = Path(member)
        if (
            member in entries
            or member_path.is_absolute()
            or ".." in member_path.parts
            or member_path.as_posix() != member
        ):
            raise PhaseBFinalEvaluationError(
                f"Unsafe or duplicate sidecar member: {member}"
            )
        resolved = (root / member_path).resolve()
        try:
            resolved.relative_to(root.resolve())
        except ValueError as exc:
            raise PhaseBFinalEvaluationError(
                f"Sidecar member escapes project root: {member}"
            ) from exc
        entries[member] = digest
        ordered_members.append(member)
    if not entries or ordered_members != sorted(ordered_members):
        raise PhaseBFinalEvaluationError(
            f"Sidecar is empty or members are not lexically ordered: {sidecar}"
        )
    if expected_members is not None and entries != expected_members:
        raise PhaseBFinalEvaluationError(
            f"Sidecar member set or governed digests are not exact: {sidecar}"
        )
    return entries


def verify_entries(root: Path, entries: dict[str, str]) -> None:
    mismatches: dict[str, dict[str, str]] = {}
    for member, expected in entries.items():
        path = root / member
        observed = sha256(path) if path.is_file() and not path.is_symlink() else "MISSING"
        if observed != expected:
            mismatches[member] = {"expected": expected, "observed": observed}
    if mismatches:
        raise PhaseBFinalEvaluationError(
            f"Locked member SHA-256 mismatch: {mismatches}"
        )


def _verify_protocol_and_governance(
    root: Path, recorder: CheckRecorder
) -> dict[str, str]:
    protocol_hash = sha256(require_regular_file(root, PROTOCOL_RELATIVE))
    freeze_hash = sha256(require_regular_file(root, FREEZE_SCRIPT_RELATIVE))
    sidecar_hash = sha256(require_regular_file(root, PROTOCOL_SIDECAR_RELATIVE))
    protocol_sidecar = read_sidecar_strict(
        root,
        root / PROTOCOL_SIDECAR_RELATIVE,
        expected_members={
            PROTOCOL_RELATIVE.as_posix(): EXPECTED_PROTOCOL_SHA256,
            FREEZE_SCRIPT_RELATIVE.as_posix(): EXPECTED_FREEZE_SCRIPT_SHA256,
        },
    )
    verify_entries(root, protocol_sidecar)
    recorder.add(
        "protocol_sha256",
        EXPECTED_PROTOCOL_SHA256,
        protocol_hash,
        protocol_hash == EXPECTED_PROTOCOL_SHA256,
    )
    recorder.add(
        "freeze_script_26_sha256",
        EXPECTED_FREEZE_SCRIPT_SHA256,
        freeze_hash,
        freeze_hash == EXPECTED_FREEZE_SCRIPT_SHA256,
    )
    recorder.add(
        "protocol_hash_sidecar_sha256",
        EXPECTED_PROTOCOL_SIDECAR_SHA256,
        sidecar_hash,
        sidecar_hash == EXPECTED_PROTOCOL_SIDECAR_SHA256,
    )
    recorder.add(
        "protocol_hash_sidecar_exact_members",
        True,
        True,
        protocol_sidecar
        == {
            PROTOCOL_RELATIVE.as_posix(): EXPECTED_PROTOCOL_SHA256,
            FREEZE_SCRIPT_RELATIVE.as_posix(): EXPECTED_FREEZE_SCRIPT_SHA256,
        },
    )

    observed_phase_a: dict[str, str] = {}
    for relative, expected in EXPECTED_PHASE_A_HASHES.items():
        observed = sha256(require_regular_file(root, relative))
        observed_phase_a[relative] = observed
        recorder.add(
            f"phase_a_governed_hash::{relative}",
            expected,
            observed,
            observed == expected,
        )

    observed_phase_b: dict[str, str] = {}
    for relative, expected in EXPECTED_PHASE_B_SOURCE_HASHES.items():
        observed = sha256(require_regular_file(root, relative))
        observed_phase_b[relative] = observed
        recorder.add(
            f"phase_b_governed_hash::{relative}",
            expected,
            observed,
            observed == expected,
        )
    script_25_hash = sha256(require_regular_file(root, SCRIPT_25_RELATIVE))
    preflight_v2_hash = sha256(require_regular_file(root, PREFLIGHT_V2_RELATIVE))
    recorder.add(
        "script_25_lock_authority_sha256",
        EXPECTED_SCRIPT_25_SHA256,
        script_25_hash,
        script_25_hash == EXPECTED_SCRIPT_25_SHA256,
    )
    recorder.add(
        "phase_b_preflight_v2_sha256",
        EXPECTED_PREFLIGHT_V2_SHA256,
        preflight_v2_hash,
        preflight_v2_hash == EXPECTED_PREFLIGHT_V2_SHA256,
    )
    recorder.add(
        "metadata_access_during_preflight",
        "SHA256_BYTES_ONLY",
        "SHA256_BYTES_ONLY",
        observed_phase_b.get(METADATA_RELATIVE.as_posix())
        == EXPECTED_PHASE_B_SOURCE_HASHES[METADATA_RELATIVE.as_posix()],
        "metadata.csv was never opened as CSV and glucose_mmol_L was not parsed",
    )
    if not recorder.passed:
        raise PhaseBFinalEvaluationError("Governing hash gate failed.")
    return {
        "protocol_sha256": protocol_hash,
        "freeze_script_26_sha256": freeze_hash,
        "protocol_sidecar_sha256": sidecar_hash,
        "script_25_sha256": script_25_hash,
        "phase_b_preflight_v2_sha256": preflight_v2_hash,
        "metadata_sha256": observed_phase_b[METADATA_RELATIVE.as_posix()],
        "outer_manifest_sha256": observed_phase_b[
            OUTER_MANIFEST_RELATIVE.as_posix()
        ],
    }


def _load_joint_candidate_ids(root: Path) -> list[str]:
    registry = pd.read_csv(
        root / "02_audit/joint_preprocessing_model_registry.csv",
        usecols=["joint_candidate_id"],
        dtype={"joint_candidate_id": str},
    )
    candidate_ids = registry["joint_candidate_id"].astype(str).tolist()
    if (
        len(candidate_ids) != EXPECTED_CANDIDATES
        or len(set(candidate_ids)) != EXPECTED_CANDIDATES
        or any(not value or "/" in value or "\\" in value for value in candidate_ids)
    ):
        raise PhaseBFinalEvaluationError(
            "Frozen joint registry does not define exactly 129 safe candidate IDs."
        )
    return candidate_ids


def _load_authoritative_semantic_inputs(
    root: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load only target-free structural membership and the frozen registry."""

    inner_columns = (
        "spectrum_id",
        "source_row",
        "patient_id",
        "outer_fold",
        "inner_validation_fold",
    )
    inner = pd.read_csv(
        root / INNER_MANIFEST_RELATIVE,
        usecols=list(inner_columns),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(inner_columns)]
    for column in (
        "source_row",
        "patient_id",
        "outer_fold",
        "inner_validation_fold",
    ):
        inner[column] = integral_array(inner[column], column)
    if (
        len(inner) != EXPECTED_SPECTRA * 4
        or set(inner["outer_fold"]) != set(EXPECTED_FOLD_COUNTS)
        or set(inner["inner_validation_fold"]) != {1, 2, 3, 4}
        or inner.duplicated(["outer_fold", "spectrum_id"]).any()
        or inner.duplicated(["outer_fold", "source_row"]).any()
    ):
        raise PhaseBFinalEvaluationError(
            "Frozen Phase B inner-manifest structural contract failed."
        )
    joint = pd.read_csv(
        root / JOINT_REGISTRY_RELATIVE,
        float_precision="round_trip",
    )
    if (
        "joint_candidate_id" not in joint.columns
        or len(joint) != EXPECTED_CANDIDATES
        or not joint["joint_candidate_id"].astype(str).is_unique
    ):
        raise PhaseBFinalEvaluationError(
            "Frozen joint registry semantic input is invalid."
        )
    return inner, joint


def _load_script25_lock_authority(root: Path) -> Any:
    """Hash-gate Script 25 before executing its read-only lock validators."""

    path = require_regular_file(root, SCRIPT_25_RELATIVE)
    before = sha256(path)
    if before != EXPECTED_SCRIPT_25_SHA256:
        raise PhaseBFinalEvaluationError(
            "Authoritative Script 25 hash mismatch before import."
        )
    sys.dont_write_bytecode = True
    specification = importlib.util.spec_from_file_location(
        "_phase_b_frozen_lock_authority_for_final_evaluation", path
    )
    if specification is None or specification.loader is None:
        raise PhaseBFinalEvaluationError(
            "Authoritative Script 25 could not be loaded."
        )
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    if sha256(path) != before:
        raise PhaseBFinalEvaluationError(
            "Authoritative Script 25 changed during import."
        )
    for function_name in (
        "load_script23_module",
        "validate_all_inner_evidence",
        "validate_locked_fold",
    ):
        if not callable(getattr(module, function_name, None)):
            raise PhaseBFinalEvaluationError(
                f"Authoritative Script 25 lacks {function_name}."
            )
    return module


def _load_outer_manifest(root: Path) -> pd.DataFrame:
    # The manifest contains a glucose column, so only the four structural
    # columns are selected.  No glucose series is materialized.
    frame = pd.read_csv(
        root / OUTER_MANIFEST_RELATIVE,
        usecols=list(OUTER_SAFE_COLUMNS),
        dtype={"spectrum_id": str},
    ).loc[:, list(OUTER_SAFE_COLUMNS)]
    frame["source_row"] = integral_array(frame["source_row"], "source_row")
    frame["patient_id"] = integral_array(frame["patient_id"], "patient_id")
    frame["outer_test_fold"] = integral_array(
        frame["outer_test_fold"], "outer_test_fold"
    )
    if (
        len(frame) != EXPECTED_SPECTRA
        or not frame["spectrum_id"].is_unique
        or not frame["source_row"].is_unique
        or int(frame["patient_id"].nunique()) != EXPECTED_PATIENTS
        or set(frame["outer_test_fold"]) != set(EXPECTED_FOLD_COUNTS)
    ):
        raise PhaseBFinalEvaluationError(
            "Frozen Phase B outer-manifest structural contract failed."
        )
    return frame


def _expected_runtime_files(
    fold_runtime: Path, candidate_ids: list[str]
) -> set[Path]:
    expected = {
        fold_runtime / "run_manifest.json",
        fold_runtime / "environment.json",
        fold_runtime / "checkpoint_state.json",
        fold_runtime / "inner_candidate_summary.csv",
        fold_runtime / "inner_failure_log.csv",
        fold_runtime / "candidate_ranking.csv",
        fold_runtime / "outer_selection.json",
        fold_runtime / "refit_intent.json",
        fold_runtime / "outer_refit_audit.json",
        fold_runtime / "outer_predictions_unreferenced.csv",
    }
    for inner_fold in range(1, 5):
        inner_runtime = fold_runtime / f"inner_fold_{inner_fold:02d}"
        expected.add(inner_runtime / "fit_ledger.csv")
        expected.add(inner_runtime / "patient_metrics.csv")
        expected.update(
            inner_runtime / "candidates" / f"{candidate_id}.json"
            for candidate_id in candidate_ids
        )
    return {path.resolve() for path in expected}


def _validate_runtime_inventory(
    fold_runtime: Path, candidate_ids: list[str]
) -> set[Path]:
    expected_files = _expected_runtime_files(fold_runtime, candidate_ids)
    # Script 25 permits only reconciled pipeline-wide numerical-failure
    # markers.  Validate any such governed marker instead of assuming none.
    for inner_fold in range(1, 5):
        inner_runtime = fold_runtime / f"inner_fold_{inner_fold:02d}"
        for marker in inner_runtime.glob("pipeline_*_failure.json"):
            match = re.fullmatch(r"pipeline_(.+)_failure\.json", marker.name)
            document = read_json(marker)
            ledger = pd.read_csv(
                inner_runtime / "fit_ledger.csv", float_precision="round_trip"
            )
            pipeline_id = match.group(1) if match is not None else ""
            rows = ledger.loc[ledger["pipeline_id"].astype(str).eq(pipeline_id)]
            marker_code = str(document.get("failure_code", ""))
            marker_valid = bool(
                match is not None
                and document.get("outer_fold")
                == int(fold_runtime.name.rsplit("_", 1)[-1])
                and document.get("inner_fold") == inner_fold
                and document.get("pipeline_id") == pipeline_id
                and marker_code
                and len(rows) > 0
                and rows["failure_code"].fillna("").astype(str).eq(marker_code).all()
                and not rows["fit_success"]
                .astype(str)
                .str.strip()
                .str.lower()
                .isin({"true", "1"})
                .any()
            )
            if not marker_valid:
                raise PhaseBFinalEvaluationError(
                    f"Pipeline failure marker is not reconciled: {marker}"
                )
            expected_files.add(marker.resolve())
    lock_path = (fold_runtime / "outer_prediction_lock.sha256").resolve()
    actual_files = {
        path.resolve()
        for path in fold_runtime.rglob("*")
        if path.is_file() and path.resolve() != lock_path
    }
    expected_directories = {
        fold_runtime.resolve(),
        (fold_runtime / ".staging").resolve(),
    }
    for inner_fold in range(1, 5):
        inner_runtime = (fold_runtime / f"inner_fold_{inner_fold:02d}").resolve()
        expected_directories.add(inner_runtime)
        expected_directories.add((inner_runtime / "candidates").resolve())
    actual_directories = {
        path.resolve() for path in fold_runtime.rglob("*") if path.is_dir()
    } | {fold_runtime.resolve()}
    staging = fold_runtime / ".staging"
    staging_entries = list(staging.iterdir()) if staging.is_dir() else [staging]
    if (
        actual_files != expected_files
        or actual_directories != expected_directories
        or staging_entries
    ):
        raise PhaseBFinalEvaluationError(
            "Locked fold runtime inventory is not exact: "
            f"{fold_runtime.name}; missing={len(expected_files - actual_files)}; "
            f"extra={len(actual_files - expected_files)}; "
            f"unexpected_directories={len(actual_directories - expected_directories)}; "
            f"staging_entries={len(staging_entries)}"
        )
    return expected_files


def _expected_lock_members(
    root: Path, fold_runtime: Path, candidate_ids: list[str]
) -> set[str]:
    runtime_files = _validate_runtime_inventory(fold_runtime, candidate_ids)
    members = set(EXPECTED_PHASE_B_SOURCE_HASHES)
    members.add(SCRIPT_25_RELATIVE.as_posix())
    members.add(PREFLIGHT_V2_RELATIVE.as_posix())
    members.update(project_relative(root, path) for path in runtime_files)
    return members


def _load_prediction_frame(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(
        path,
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    )
    if tuple(frame.columns) != PREDICTION_COLUMNS:
        raise PhaseBFinalEvaluationError(
            f"Prediction schema is not exact: {path}"
        )
    prohibited = (
        "reference",
        "residual",
        "absolute_error",
        "squared_error",
        "performance",
    )
    if any(
        token in str(column).lower()
        for column in frame.columns
        for token in prohibited
    ):
        raise PhaseBFinalEvaluationError(
            f"Prediction artifact contains a prohibited column: {path}"
        )
    return frame


def _validate_fold(
    root: Path,
    outer_fold: int,
    outer_manifest: pd.DataFrame,
    candidate_ids: list[str],
) -> tuple[dict[str, Any], pd.DataFrame, dict[str, str]]:
    fold_runtime = root / RUNTIME_RELATIVE / f"outer_fold_{outer_fold:02d}"
    if fold_runtime.is_symlink() or not fold_runtime.is_dir():
        raise PhaseBFinalEvaluationError(
            f"Missing Phase B runtime folder: {fold_runtime}"
        )
    expected_members = _expected_lock_members(root, fold_runtime, candidate_ids)
    lock_path = fold_runtime / "outer_prediction_lock.sha256"
    lock_entries = read_sidecar_strict(root, lock_path)
    if set(lock_entries) != expected_members:
        raise PhaseBFinalEvaluationError(
            f"Fold {outer_fold} lock member set is not exact."
        )
    verify_entries(root, lock_entries)

    checkpoint = read_json(fold_runtime / "checkpoint_state.json")
    selection = read_json(fold_runtime / "outer_selection.json")
    refit = read_json(fold_runtime / "outer_refit_audit.json")
    intent = read_json(fold_runtime / "refit_intent.json")
    run_manifest = read_json(fold_runtime / "run_manifest.json")
    environment = read_json(fold_runtime / "environment.json")

    prediction_path = fold_runtime / "outer_predictions_unreferenced.csv"
    predictions = _load_prediction_frame(prediction_path)
    expected_rows = EXPECTED_FOLD_COUNTS[outer_fold]
    sources = integral_array(predictions["source_row"], "source_row")
    patients = integral_array(predictions["patient_id"], "patient_id")
    folds = integral_array(predictions["outer_fold"], "outer_fold")
    orders = integral_array(predictions["prediction_order"], "prediction_order")
    prediction_values = pd.to_numeric(
        predictions["prediction_glucose_mmol_L"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    if not np.isfinite(prediction_values).all():
        raise PhaseBFinalEvaluationError(
            f"Fold {outer_fold} contains a non-finite prediction."
        )
    predictions = predictions.copy()
    predictions["source_row"] = sources
    predictions["patient_id"] = patients
    predictions["outer_fold"] = folds
    predictions["prediction_order"] = orders
    predictions["prediction_glucose_mmol_L"] = prediction_values

    expected_identity = (
        outer_manifest.loc[
            outer_manifest["outer_test_fold"].eq(outer_fold),
            ["spectrum_id", "source_row", "patient_id", "outer_test_fold"],
        ]
        .rename(columns={"outer_test_fold": "outer_fold"})
        .sort_values("source_row", kind="mergesort")
        .reset_index(drop=True)
    )
    observed_identity = predictions.loc[
        :, ["spectrum_id", "source_row", "patient_id", "outer_fold"]
    ].reset_index(drop=True)

    selected_joint = str(selection.get("selected_joint_candidate_id", ""))
    selected_pipeline = str(selection.get("selected_pipeline_id", ""))
    selected_model = str(selection.get("selected_model_config_id", ""))
    preprocessing_hash = str(refit.get("preprocessing_state_hash", ""))
    model_hash = str(refit.get("model_state_hash", ""))
    selected_crosslinks = bool(
        selected_joint
        and selected_pipeline
        and selected_model
        and selection.get("outer_fold") == outer_fold
        and selection.get("selected_rank") == 1
        and selection.get("fallback_candidate_authorized") is False
        and selection.get("selection_uses_outer_test_reference") is False
        and intent.get("outer_fold") == outer_fold
        and intent.get("status") == "IRREVERSIBLE_REFIT_INTENT"
        and intent.get("refit_attempts_authorized") == 1
        and intent.get("fallback_authorized") is False
        and intent.get("selected_joint_candidate_id") == selected_joint
        and intent.get("selected_pipeline_id") == selected_pipeline
        and intent.get("selected_model_config_id") == selected_model
        and intent.get("selection_sha256")
        == sha256(fold_runtime / "outer_selection.json")
        and refit.get("outer_fold") == outer_fold
        and refit.get("status") == "PASS"
        and refit.get("selected_joint_candidate_id") == selected_joint
        and refit.get("selected_pipeline_id") == selected_pipeline
        and refit.get("selected_model_config_id") == selected_model
        and refit.get("selected_rank") == 1
        and refit.get("refit_attempt_count") == 1
        and refit.get("fallback_used") is False
        and refit.get("spectrum_overlap") == 0
        and refit.get("outer_test_reference_loaded") is False
        and refit.get("outer_test_performance_calculated") is False
        and refit.get("outer_test_spectra") == expected_rows
        and refit.get("outer_test_patients") == EXPECTED_PATIENTS
        and checkpoint.get("selected_joint_candidate_id") == selected_joint
    )
    prediction_constants = bool(
        set(predictions["selected_joint_candidate_id"].astype(str))
        == {selected_joint}
        and set(predictions["selected_pipeline_id"].astype(str))
        == {selected_pipeline}
        and set(predictions["selected_model_config_id"].astype(str))
        == {selected_model}
        and set(predictions["preprocessing_state_hash"].astype(str))
        == {preprocessing_hash}
        and set(predictions["model_state_hash"].astype(str)) == {model_hash}
        and SHA256_PATTERN.fullmatch(preprocessing_hash) is not None
        and SHA256_PATTERN.fullmatch(model_hash) is not None
    )
    checkpoint_valid = bool(
        checkpoint.get("status") == "COMPLETE_AND_LOCKED"
        and checkpoint.get("outer_fold") == outer_fold
        and checkpoint.get("completed_candidate_partitions") == 516
        and checkpoint.get("expected_candidate_partitions") == 516
        and checkpoint.get("outer_prediction_rows") == expected_rows
        and checkpoint.get("outer_prediction_sha256") == sha256(prediction_path)
        and checkpoint.get("outer_refit_audit_sha256")
        == sha256(fold_runtime / "outer_refit_audit.json")
        and checkpoint.get("lock_commit_marker") == "outer_prediction_lock.sha256"
        and checkpoint.get("lock_written_last") is True
        and checkpoint.get("outer_test_reference_loaded") is False
        and checkpoint.get("outer_test_performance_calculated") is False
    )
    run_identity_valid = bool(
        run_manifest.get("engine_version") == "1.0"
        and run_manifest.get("outer_fold") == outer_fold
        and run_manifest.get("prediction_schema") == list(PREDICTION_COLUMNS)
        and run_manifest.get("required_label") == REQUIRED_LABEL
        and run_manifest.get("script_25_sha256") == EXPECTED_SCRIPT_25_SHA256
        and run_manifest.get("preflight_v2_sha256") == EXPECTED_PREFLIGHT_V2_SHA256
        and run_manifest.get("source_hashes") == EXPECTED_PHASE_B_SOURCE_HASHES
        and environment.get("run_manifest_sha256")
        == sha256(fold_runtime / "run_manifest.json")
        and environment.get("threadpool_limit") == 1
    )
    identity_hash = canonical_identity_hash(
        (
            str(row.spectrum_id),
            int(row.source_row),
            int(row.patient_id),
        )
        for row in observed_identity.itertuples(index=False)
    )
    prediction_vector_hash = hash_array(prediction_values)
    structural_valid = bool(
        len(predictions) == expected_rows
        and predictions["spectrum_id"].is_unique
        and predictions["source_row"].is_unique
        and predictions["spectrum_id"].astype(str).str.fullmatch(r"S\d{6}").all()
        and set(folds) == {outer_fold}
        and orders.tolist() == list(range(1, expected_rows + 1))
        and observed_identity.equals(expected_identity)
        and int(predictions["patient_id"].nunique()) == EXPECTED_PATIENTS
        and prediction_vector_hash == str(refit.get("prediction_hash"))
        and identity_hash == str(refit.get("outer_test_identity_hash"))
    )
    selection_hashes_valid = bool(
        selection.get("candidate_ranking_sha256")
        == sha256(fold_runtime / "candidate_ranking.csv")
        and selection.get("candidate_summary_sha256")
        == sha256(fold_runtime / "inner_candidate_summary.csv")
    )
    if not all(
        (
            checkpoint_valid,
            run_identity_valid,
            selected_crosslinks,
            prediction_constants,
            structural_valid,
            selection_hashes_valid,
        )
    ):
        raise PhaseBFinalEvaluationError(
            f"Fold {outer_fold} locked semantic validation failed."
        )

    fold_report = {
        "outer_fold": outer_fold,
        "checkpoint_status": "COMPLETE_AND_LOCKED",
        "expected_prediction_rows": expected_rows,
        "observed_prediction_rows": int(len(predictions)),
        "lock_sha256": sha256(lock_path),
        "lock_member_count": int(len(lock_entries)),
        "lock_member_set_exact": True,
        "lock_member_hashes_verified": True,
        "prediction_file_sha256": sha256(prediction_path),
        "prediction_schema_exact": True,
        "prediction_order_exact": True,
        "identities_unique": True,
        "manifest_membership_exact": True,
        "predictions_finite": True,
        "candidate_and_state_identity_constant_within_fold": True,
        "outer_test_reference_loaded": False,
        "outer_test_performance_calculated": False,
    }
    return fold_report, predictions, lock_entries


def _verify_evaluate_path_implemented(script_path: Path) -> tuple[bool, dict[str, Any]]:
    source = script_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = {
        node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
    }
    sensitive_functions = {
        "run_evaluate_mode",
        "_load_reference_mapping",
        "_load_phase_a_inputs",
        "_join_references",
        "_calculate_phase_b_metrics",
        "_run_paired_bootstrap",
        "_build_evaluation_results",
        "_publish_evaluation_outputs",
        "_mint_evaluation_capability",
    }
    required_functions = sensitive_functions - {"_mint_evaluation_capability"}
    call_graph: dict[str, set[str]] = {}
    for name, node in functions.items():
        call_graph[name] = {
            call.func.id
            for call in ast.walk(node)
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
        }
    reachable: set[str] = set()
    pending = ["run_preflight_mode"]
    while pending:
        name = pending.pop()
        if name in reachable:
            continue
        reachable.add(name)
        pending.extend(
            called
            for called in call_graph.get(name, set())
            if called in functions and called not in reachable
        )
    evaluate_sequence = (
        "_build_preflight_report",
        "_mint_evaluation_capability",
        "_load_reference_mapping",
        "_load_phase_a_inputs",
        "_join_references",
        "_calculate_phase_b_metrics",
        "_run_paired_bootstrap",
        "_build_evaluation_results",
        "_publish_evaluation_outputs",
    )
    evaluate_node = functions.get("run_evaluate_mode")
    evaluate_calls = [
        call.func.id
        for call in ast.walk(evaluate_node)
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
    ] if evaluate_node is not None else []
    call_positions = [
        evaluate_calls.index(name) if name in evaluate_calls else -1
        for name in evaluate_sequence
    ]
    sequence_exact = bool(
        all(position >= 0 for position in call_positions)
        and call_positions == sorted(call_positions)
    )
    capability_guarded = all(
        any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "_require_capability"
            for call in ast.walk(functions[name])
        )
        for name in (
            "_load_reference_mapping",
            "_load_phase_a_inputs",
            "_join_references",
            "_calculate_phase_b_metrics",
            "_run_paired_bootstrap",
            "_build_evaluation_results",
            "_publish_evaluation_outputs",
        )
    )
    numerical_contract = bool(
        BOOTSTRAP_REPLICATES == 10_000
        and BOOTSTRAP_SEED == 20260804
        and PB_RMSE_DEFINITION == "SQRT_MEAN_PATIENT_MSE"
        and PRIMARY_GAP_SIGN == "PHASE_A_MINUS_PHASE_B"
    )
    implemented = bool(
        required_functions.issubset(functions)
        and not (reachable & sensitive_functions)
        and "--evaluate" in source
        and sequence_exact
        and capability_guarded
        and numerical_contract
    )
    return implemented, {
        "required_functions_present": required_functions.issubset(functions),
        "preflight_reaches_evaluation_function": bool(
            reachable & sensitive_functions
        ),
        "evaluate_call_sequence_exact": sequence_exact,
        "sensitive_functions_capability_guarded": capability_guarded,
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "pb_rmse_definition": PB_RMSE_DEFINITION,
        "primary_gap_sign": PRIMARY_GAP_SIGN,
    }


def _run_structural_gate(
    root: Path, recorder: CheckRecorder
) -> tuple[StructuralContext, dict[str, Any], dict[str, str]]:
    hashes = _verify_protocol_and_governance(root, recorder)
    candidate_ids = _load_joint_candidate_ids(root)
    recorder.add(
        "joint_candidate_count_for_lock_inventory",
        EXPECTED_CANDIDATES,
        len(candidate_ids),
        len(candidate_ids) == EXPECTED_CANDIDATES,
    )
    outer_manifest = _load_outer_manifest(root)
    recorder.add(
        "outer_manifest_structural_rows",
        EXPECTED_SPECTRA,
        len(outer_manifest),
        len(outer_manifest) == EXPECTED_SPECTRA,
    )
    inner_manifest, joint_registry = _load_authoritative_semantic_inputs(root)
    recorder.add(
        "authoritative_semantic_registry_order",
        candidate_ids,
        joint_registry["joint_candidate_id"].astype(str).tolist(),
        candidate_ids
        == joint_registry["joint_candidate_id"].astype(str).tolist(),
    )
    script25_authority = _load_script25_lock_authority(root)
    selector_authority = script25_authority.load_script23_module(root)

    fold_reports: list[dict[str, Any]] = []
    prediction_frames: list[pd.DataFrame] = []
    all_lock_entries: dict[int, dict[str, str]] = {}
    lock_hashes: dict[int, str] = {}
    for outer_fold in range(1, 6):
        fold_report, predictions, entries = _validate_fold(
            root, outer_fold, outer_manifest, candidate_ids
        )
        fold_runtime = (
            root / RUNTIME_RELATIVE / f"outer_fold_{outer_fold:02d}"
        )
        authoritative_summary = script25_authority.validate_all_inner_evidence(
            fold_runtime,
            outer_fold,
            outer_manifest,
            inner_manifest,
            joint_registry,
        )
        authoritative_result = script25_authority.validate_locked_fold(
            root,
            fold_runtime,
            outer_fold,
            outer_manifest,
            authoritative_summary,
            selector_authority,
        )
        authoritative_valid = bool(
            authoritative_result.get("status") == "COMPLETE_AND_LOCKED"
            and authoritative_result.get("outer_fold") == outer_fold
            and authoritative_result.get("prediction_rows")
            == EXPECTED_FOLD_COUNTS[outer_fold]
            and authoritative_result.get("outer_test_reference_loaded") is False
            and authoritative_result.get("outer_test_performance_calculated")
            is False
        )
        if not authoritative_valid:
            raise PhaseBFinalEvaluationError(
                f"Fold {outer_fold} failed authoritative Script-25 semantic "
                "locked-fold validation."
            )
        fold_report["authoritative_script_25_semantic_validation"] = True
        fold_reports.append(fold_report)
        prediction_frames.append(predictions)
        all_lock_entries[outer_fold] = entries
        lock_hashes[outer_fold] = fold_report["lock_sha256"]
        recorder.add(
            f"outer_fold_{outer_fold:02d}_complete_and_locked",
            True,
            True,
            fold_report["checkpoint_status"] == "COMPLETE_AND_LOCKED",
        )
        recorder.add(
            f"outer_fold_{outer_fold:02d}_prediction_rows",
            EXPECTED_FOLD_COUNTS[outer_fold],
            fold_report["observed_prediction_rows"],
            fold_report["observed_prediction_rows"]
            == EXPECTED_FOLD_COUNTS[outer_fold],
        )
        recorder.add(
            f"outer_fold_{outer_fold:02d}_lock_valid",
            True,
            True,
            bool(
                fold_report["lock_member_set_exact"]
                and fold_report["lock_member_hashes_verified"]
                and fold_report[
                    "authoritative_script_25_semantic_validation"
                ]
            ),
        )

    consolidated = pd.concat(prediction_frames, ignore_index=True)
    consolidated = consolidated.sort_values("source_row", kind="mergesort").reset_index(
        drop=True
    )
    manifest_aligned = (
        outer_manifest.loc[
            :, ["spectrum_id", "source_row", "patient_id", "outer_test_fold"]
        ]
        .rename(columns={"outer_test_fold": "outer_fold"})
        .sort_values("source_row", kind="mergesort")
        .reset_index(drop=True)
    )
    consolidated_identity = consolidated.loc[
        :, ["spectrum_id", "source_row", "patient_id", "outer_fold"]
    ]
    fold_counts = {
        int(key): int(value)
        for key, value in consolidated.groupby("outer_fold").size().to_dict().items()
    }
    one_fold_each = bool(
        consolidated.groupby("spectrum_id")["outer_fold"].nunique().eq(1).all()
    )
    exact_spectrum_ids = consolidated["spectrum_id"].astype(str).tolist() == [
        f"S{index:06d}" for index in range(1, EXPECTED_SPECTRA + 1)
    ]
    exact_source_rows = consolidated["source_row"].astype(int).tolist() == list(
        range(EXPECTED_SPECTRA)
    )
    global_conditions = {
        "rows": len(consolidated) == EXPECTED_SPECTRA,
        "unique_spectrum_id": consolidated["spectrum_id"].is_unique,
        "unique_source_row": consolidated["source_row"].is_unique,
        "patients": int(consolidated["patient_id"].nunique()) == EXPECTED_PATIENTS,
        "fold_counts": fold_counts == EXPECTED_FOLD_COUNTS,
        "one_fold_each": one_fold_each,
        "manifest_coverage": consolidated_identity.equals(manifest_aligned),
        "exact_spectrum_sequence": exact_spectrum_ids,
        "exact_source_row_sequence": exact_source_rows,
    }
    for name, passed in global_conditions.items():
        recorder.add(f"global_prediction_{name}", True, bool(passed), bool(passed))

    evaluate_implemented, evaluate_details = _verify_evaluate_path_implemented(
        root / SCRIPT_RELATIVE
    )
    recorder.add(
        "future_evaluate_command_implemented",
        True,
        evaluate_implemented,
        evaluate_implemented,
        json.dumps(evaluate_details, sort_keys=True),
    )

    # Full second-pass hash validation closes the interval between individual
    # fold validation and report publication.  Duplicate governed roots are
    # de-duplicated by project-relative path.
    unique_entries: dict[str, str] = {}
    for entries in all_lock_entries.values():
        for member, digest in entries.items():
            prior = unique_entries.setdefault(member, digest)
            if prior != digest:
                raise PhaseBFinalEvaluationError(
                    f"Outer locks disagree on governed member: {member}"
                )
    verify_entries(root, unique_entries)
    end_lock_hashes = {
        outer_fold: sha256(
            root
            / RUNTIME_RELATIVE
            / f"outer_fold_{outer_fold:02d}"
            / "outer_prediction_lock.sha256"
        )
        for outer_fold in range(1, 6)
    }
    stable_locks = end_lock_hashes == lock_hashes
    recorder.add(
        "all_lock_members_stable_through_preflight",
        True,
        stable_locks,
        stable_locks,
    )
    if not recorder.passed:
        raise PhaseBFinalEvaluationError("Structural preflight gate failed.")

    observed = {
        "outer_folds": len(fold_reports),
        "fold_prediction_counts": {
            str(key): value for key, value in sorted(fold_counts.items())
        },
        "total_predictions": int(len(consolidated)),
        "unique_spectra": int(consolidated["spectrum_id"].nunique()),
        "unique_source_rows": int(consolidated["source_row"].nunique()),
        "unique_composite_identities": int(
            len(
                consolidated.drop_duplicates(
                    ["spectrum_id", "source_row", "patient_id"]
                )
            )
        ),
        "patients": int(consolidated["patient_id"].nunique()),
        "all_five_complete_and_locked": True,
        "all_fold_locks_valid": True,
        "global_manifest_alignment": bool(global_conditions["manifest_coverage"]),
        "one_fold_assignment_per_spectrum": one_fold_each,
        "predictions_all_finite": True,
        "prohibited_columns_present": False,
    }
    context = StructuralContext(
        predictions=consolidated,
        outer_manifest=outer_manifest,
        lock_entries=all_lock_entries,
        lock_hashes=lock_hashes,
    )
    return context, {"folds": fold_reports, "observed": observed}, hashes


def _operation_counters() -> dict[str, int]:
    return {
        "reference_rows_loaded": int(REFERENCE_ROWS_LOADED),
        "phase_b_metric_calculations": int(PHASE_B_PERFORMANCE_CALCULATIONS),
        "phase_a_patient_metric_recalculations": int(
            PHASE_A_PATIENT_METRIC_RECALCULATIONS
        ),
        "bootstrap_replicates_executed": int(BOOTSTRAP_REPLICATES_EXECUTED),
        "validation_optimism_gap_calculations": int(
            VALIDATION_OPTIMISM_GAP_CALCULATIONS
        ),
    }


def _build_preflight_report(
    root: Path,
) -> tuple[dict[str, Any], StructuralContext]:
    recorder = CheckRecorder()
    context, structural, hashes = _run_structural_gate(root, recorder)
    counters = _operation_counters()
    zero_activity = all(value == 0 for value in counters.values())
    recorder.add(
        "preflight_reference_performance_gap_activity_zero",
        True,
        zero_activity,
        zero_activity,
    )
    script_hash = sha256(root / SCRIPT_RELATIVE)
    report = {
        "schema_version": "1.0",
        "engine_version": ENGINE_VERSION,
        "artifact_type": "PHASE_B_FINAL_EVALUATION_PREFLIGHT",
        "mode": "PREFLIGHT_ONLY",
        "status": "PASS" if recorder.passed and zero_activity else "FAIL",
        "created_at_utc": utc_now(),
        "scientific_label": REQUIRED_LABEL,
        "evaluation_authorized_by_this_run": False,
        "evaluate_command_implemented": True,
        "reference_boundary": {
            "metadata_access_mode": "SHA256_BYTES_ONLY",
            "metadata_header_parsed": False,
            "metadata_glucose_values_parsed": False,
            "metadata_glucose_values_loaded": False,
            "prediction_reference_join_executed": False,
        },
        "operation_counters": counters,
        "semantic_lock_validation_activity": {
            "inner_selection_evidence_read": True,
            "inner_selection_metrics_reaggregated": True,
            "inner_selection_ranking_recomputed": True,
            "purpose": "AUTHORITATIVE_LOCK_VALIDATION_ONLY",
            "outer_test_reference_loaded": False,
            "outer_test_performance_calculated": False,
        },
        "expected": {
            "outer_folds": 5,
            "fold_prediction_counts": {
                str(key): value for key, value in EXPECTED_FOLD_COUNTS.items()
            },
            "total_predictions": EXPECTED_SPECTRA,
            "unique_spectra": EXPECTED_SPECTRA,
            "unique_source_rows": EXPECTED_SPECTRA,
            "patients": EXPECTED_PATIENTS,
            "composite_identity": ["spectrum_id", "source_row", "patient_id"],
            "prediction_schema": list(PREDICTION_COLUMNS),
            "checkpoint_status": "COMPLETE_AND_LOCKED",
        },
        "observed": structural["observed"],
        "folds": structural["folds"],
        "hashes": {
            **hashes,
            "script_27_sha256": script_hash,
            "phase_a_governed_inputs": dict(EXPECTED_PHASE_A_HASHES),
            "fold_lock_sha256": {
                str(key): value for key, value in context.lock_hashes.items()
            },
        },
        "frozen_evaluation_contract": {
            "patient_metrics": ["MAE_p", "MSE_p", "RMSE_p", "Bias_p"],
            "pb_mae": "mean(patient MAE)",
            "pb_rmse": "sqrt(mean(patient MSE))",
            "mean_patient_bias": "mean(patient Bias)",
            "secondary_metrics": ["pooled MAE", "pooled RMSE"],
            "bootstrap_unit": "PATIENT",
            "bootstrap_strata": "FROZEN_PHASE_A_OUTER_FOLDS_1_TO_5",
            "patients_drawn_per_stratum": 7,
            "bootstrap_replicates": BOOTSTRAP_REPLICATES,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "rng": "numpy.random.default_rng(20260804)",
            "rng_stream": "ONE_CONTINUING_STREAM",
            "paired_phase_a_phase_b_draws": True,
            "ci": "numpy.quantile(values,[0.025,0.975],method='linear')",
            "gap_mae": "Phase_A_PB_MAE - Phase_B_PB_MAE",
            "gap_rmse": "Phase_A_PB_RMSE - Phase_B_PB_RMSE",
            "additional_metrics_authorized": False,
        },
        "checks": recorder.checks,
        "outputs": {"preflight_json": PREFLIGHT_RELATIVE.as_posix()},
    }
    if report["status"] != "PASS" or not json_numbers_are_finite(report):
        raise PhaseBFinalEvaluationError("Refusing to publish failed preflight.")
    return report, context


def _exclusive_text(path: Path, text: str) -> None:
    if path.exists() or path.is_symlink():
        raise PhaseBFinalEvaluationError(f"Refusing to overwrite output: {path}")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    created = False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if temporary.read_text(encoding="utf-8") != text:
            raise PhaseBFinalEvaluationError("Staged output failed byte validation.")
        if os.name == "nt":
            os.rename(temporary, path)
            created = True
        else:
            os.link(temporary, path)
            created = True
            temporary.unlink()
    except BaseException:
        if created and path.is_file():
            path.unlink()
        raise
    finally:
        if temporary.exists():
            temporary.unlink()


def _publish_preflight(root: Path, report: dict[str, Any]) -> str:
    output_directory = root / FINAL_EVALUATION_RELATIVE
    output_path = root / PREFLIGHT_RELATIVE
    if output_directory.exists() or output_directory.is_symlink():
        raise PhaseBFinalEvaluationError(
            f"Refusing to overwrite existing final-evaluation area: {output_directory}"
        )
    staging = Path(
        tempfile.mkdtemp(prefix=".phase_b_final_evaluation_preflight.", dir=root / PHASE_B_RELATIVE)
    )
    published = False
    try:
        staged_path = staging / output_path.name
        text = json.dumps(
            json_safe(report), indent=2, sort_keys=True, allow_nan=False
        ) + "\n"
        with staged_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        reloaded = read_json(staged_path)
        if reloaded != report or not json_numbers_are_finite(reloaded):
            raise PhaseBFinalEvaluationError(
                "Staged preflight failed exact round-trip validation."
            )
        staging.rename(output_directory)
        published = True
        if read_json(output_path) != report:
            raise PhaseBFinalEvaluationError(
                "Published preflight failed exact round-trip validation."
            )
        return sha256(output_path)
    except BaseException:
        if published and output_directory.is_dir() and not output_directory.is_symlink():
            shutil.rmtree(output_directory)
        raise
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)


def _failure_report(root: Path, exc: BaseException) -> dict[str, Any]:
    script_hash = sha256(root / SCRIPT_RELATIVE) if (root / SCRIPT_RELATIVE).is_file() else "UNAVAILABLE"
    return {
        "schema_version": "1.0",
        "engine_version": ENGINE_VERSION,
        "artifact_type": "PHASE_B_FINAL_EVALUATION_PREFLIGHT",
        "mode": "PREFLIGHT_ONLY",
        "status": "FAIL",
        "created_at_utc": utc_now(),
        "scientific_label": REQUIRED_LABEL,
        "evaluation_authorized_by_this_run": False,
        "evaluate_command_implemented": False,
        "reference_boundary": {
            "metadata_access_mode": "SHA256_BYTES_ONLY_OR_NONE",
            "metadata_header_parsed": False,
            "metadata_glucose_values_parsed": False,
            "metadata_glucose_values_loaded": False,
            "prediction_reference_join_executed": False,
        },
        "operation_counters": _operation_counters(),
        "expected": {
            "outer_folds": 5,
            "fold_prediction_counts": {
                str(key): value for key, value in EXPECTED_FOLD_COUNTS.items()
            },
            "total_predictions": EXPECTED_SPECTRA,
            "unique_spectra": EXPECTED_SPECTRA,
            "unique_source_rows": EXPECTED_SPECTRA,
            "patients": EXPECTED_PATIENTS,
        },
        "observed": {
            "outer_folds": None,
            "total_predictions": None,
            "unique_spectra": None,
            "unique_source_rows": None,
            "patients": None,
            "all_five_complete_and_locked": None,
            "all_fold_locks_valid": None,
            "global_manifest_alignment": None,
        },
        "folds": [],
        "hashes": {"script_27_sha256": script_hash},
        "checks": [
            {
                "id": "preflight_exception",
                "expected": "NO_EXCEPTION",
                "observed": type(exc).__name__,
                "status": "FAIL",
                "details": str(exc),
            }
        ],
        "outputs": {"preflight_json": PREFLIGHT_RELATIVE.as_posix()},
    }


def print_preflight_summary(
    report: dict[str, Any], script_hash: str, preflight_hash: str
) -> None:
    observed = report.get("observed", {})
    print("PHASE B FINAL EVALUATION PREFLIGHT")
    print()
    print(f"Status: {report.get('status', 'FAIL')}")
    print(f"Locked outer folds: {observed.get('outer_folds', 'UNAVAILABLE')}")
    print(
        f"Reference-free predictions: {observed.get('total_predictions', 'UNAVAILABLE')}"
    )
    print(f"Unique spectrum IDs: {observed.get('unique_spectra', 'UNAVAILABLE')}")
    print(f"Unique source rows: {observed.get('unique_source_rows', 'UNAVAILABLE')}")
    print(f"Patients: {observed.get('patients', 'UNAVAILABLE')}")
    print(
        f"All fold locks valid: "
        f"{observed.get('all_fold_locks_valid') if observed.get('all_fold_locks_valid') is not None else 'UNAVAILABLE'}"
    )
    print(
        "Exact outer-manifest coverage: "
        f"{observed.get('global_manifest_alignment') if observed.get('global_manifest_alignment') is not None else 'UNAVAILABLE'}"
    )
    print("Outer-test glucose loaded: False")
    print("Phase B performance calculated: False")
    print("Validation Optimism Gap calculated: False")
    print(
        f"Evaluate command implemented: {report.get('evaluate_command_implemented', False)}"
    )
    print(f"Script 27 SHA-256: {script_hash}")
    print(f"Preflight SHA-256: {preflight_hash}")
    print("STOP.")


def run_preflight_mode() -> int:
    root = locate_root()
    output_directory = root / FINAL_EVALUATION_RELATIVE
    if output_directory.exists() or output_directory.is_symlink():
        raise PhaseBFinalEvaluationError(
            f"Refusing to overwrite existing final-evaluation area: {output_directory}"
        )
    try:
        report, _ = _build_preflight_report(root)
    except BaseException as exc:
        report = _failure_report(root, exc)
    preflight_hash = _publish_preflight(root, report)
    script_hash = sha256(root / SCRIPT_RELATIVE)
    print_preflight_summary(report, script_hash, preflight_hash)
    return 0 if report.get("status") == "PASS" else 1


def _require_capability(capability: _EvaluationCapability) -> None:
    if (
        not isinstance(capability, _EvaluationCapability)
        or capability._sentinel is not _EVALUATION_SENTINEL
    ):
        raise PhaseBFinalEvaluationError("Evaluation capability is absent or invalid.")


def _mint_evaluation_capability(
    report: dict[str, Any],
    structural_report_sha256: str,
    script_sha256: str,
    published_preflight_sha256: str,
) -> _EvaluationCapability:
    if (
        report.get("status") != "PASS"
        or report.get("evaluation_authorized_by_this_run") is not False
        or any(int(value) != 0 for value in report["operation_counters"].values())
    ):
        raise PhaseBFinalEvaluationError(
            "A fresh complete structural PASS is required before evaluation."
        )
    if (
        report.get("hashes", {}).get("script_27_sha256") != script_sha256
        or SHA256_PATTERN.fullmatch(structural_report_sha256) is None
        or SHA256_PATTERN.fullmatch(script_sha256) is None
        or SHA256_PATTERN.fullmatch(published_preflight_sha256) is None
    ):
        raise PhaseBFinalEvaluationError(
            "Evaluation capability provenance is incomplete or invalid."
        )
    return _EvaluationCapability(
        _EVALUATION_SENTINEL,
        structural_report_sha256,
        script_sha256,
        published_preflight_sha256,
    )


def _deterministic_preflight_equal(
    published: dict[str, Any], fresh: dict[str, Any]
) -> bool:
    left = json.loads(json.dumps(json_safe(published), allow_nan=False))
    right = json.loads(json.dumps(json_safe(fresh), allow_nan=False))
    left.pop("created_at_utc", None)
    right.pop("created_at_utc", None)
    return left == right


def _published_preflight_authenticates_fresh_gate(
    published: dict[str, Any], fresh: dict[str, Any]
) -> bool:
    """Allow only explicitly expected post-publication environmental drift.

    Script 27 itself and the five fold locks remain byte-bound.  Any other
    deterministic change fails.  A newly created process-lock backing file is
    outside governed fold evidence and does not enter either report.
    """

    return _deterministic_preflight_equal(published, fresh)


def _load_reference_mapping(
    capability: _EvaluationCapability, root: Path
) -> pd.DataFrame:
    global REFERENCE_ROWS_LOADED
    _require_capability(capability)
    metadata_path = root / METADATA_RELATIVE
    if sha256(metadata_path) != EXPECTED_PHASE_B_SOURCE_HASHES[
        METADATA_RELATIVE.as_posix()
    ]:
        raise PhaseBFinalEvaluationError(
            "Metadata hash changed before reference loading."
        )
    columns = ("spectrum_id", "source_row", "patient_id", "glucose_mmol_L")
    references = pd.read_csv(
        metadata_path,
        usecols=list(columns),
        dtype={"spectrum_id": str},
        float_precision="round_trip",
    ).loc[:, list(columns)]
    REFERENCE_ROWS_LOADED = int(len(references))
    references["source_row"] = integral_array(references["source_row"], "source_row")
    references["patient_id"] = integral_array(references["patient_id"], "patient_id")
    glucose = pd.to_numeric(
        references["glucose_mmol_L"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    references["glucose_mmol_L"] = glucose
    if (
        len(references) != EXPECTED_SPECTRA
        or references.duplicated(["spectrum_id", "source_row", "patient_id"]).any()
        or not np.isfinite(glucose).all()
        or sha256(metadata_path)
        != EXPECTED_PHASE_B_SOURCE_HASHES[METADATA_RELATIVE.as_posix()]
    ):
        raise PhaseBFinalEvaluationError(
            "Authoritative Phase B reference mapping failed integrity checks."
        )
    return references


def _load_phase_a_inputs(
    capability: _EvaluationCapability, root: Path
) -> tuple[pd.DataFrame, dict[str, Any]]:
    _require_capability(capability)
    for relative, expected in EXPECTED_PHASE_A_HASHES.items():
        if sha256(root / relative) != expected:
            raise PhaseBFinalEvaluationError(
                f"Frozen Phase A input changed before evaluation: {relative}"
            )
    patient_path = root / next(
        relative
        for relative in EXPECTED_PHASE_A_HASHES
        if relative.endswith("phase_a_patient_metrics.csv")
    )
    headline_path = root / next(
        relative
        for relative in EXPECTED_PHASE_A_HASHES
        if relative.endswith("phase_a_headline_metrics.json")
    )
    participant_manifest_path = root / "02_audit/participant_disjoint_outer_fold_manifest.csv"
    patient = pd.read_csv(
        patient_path, dtype={"patient_id": str}, float_precision="round_trip"
    )
    if tuple(patient.columns) != PHASE_A_PATIENT_COLUMNS:
        raise PhaseBFinalEvaluationError("Frozen Phase A patient schema is not exact.")
    patient["patient_id"] = integral_array(patient["patient_id"], "patient_id")
    patient["outer_fold"] = integral_array(patient["outer_fold"], "outer_fold")
    patient["n_spectra"] = integral_array(patient["n_spectra"], "n_spectra")
    numeric_columns = [
        "mae_mmol_L",
        "mse_mmol2_L2",
        "rmse_mmol_L",
        "bias_mmol_L",
    ]
    patient[numeric_columns] = patient[numeric_columns].apply(
        pd.to_numeric, errors="coerce"
    )
    if (
        len(patient) != EXPECTED_PATIENTS
        or not patient["patient_id"].is_unique
        or not np.isfinite(patient[numeric_columns].to_numpy(dtype=float)).all()
        or patient.groupby("outer_fold").size().to_dict()
        != {fold: 7 for fold in range(1, 6)}
    ):
        raise PhaseBFinalEvaluationError(
            "Frozen Phase A patient metrics failed structural validation."
        )
    participant = pd.read_csv(
        participant_manifest_path,
        usecols=["patient_id", "outer_test_fold"],
    )
    participant["patient_id"] = integral_array(participant["patient_id"], "patient_id")
    participant["outer_test_fold"] = integral_array(
        participant["outer_test_fold"], "outer_test_fold"
    )
    mapping = (
        participant.loc[:, ["patient_id", "outer_test_fold"]]
        .drop_duplicates()
        .rename(columns={"outer_test_fold": "outer_fold"})
        .sort_values("patient_id", kind="mergesort")
        .reset_index(drop=True)
    )
    patient_mapping = (
        patient.loc[:, ["patient_id", "outer_fold"]]
        .sort_values("patient_id", kind="mergesort")
        .reset_index(drop=True)
    )
    if len(mapping) != EXPECTED_PATIENTS or not mapping.equals(patient_mapping):
        raise PhaseBFinalEvaluationError(
            "Phase A patient bootstrap strata differ from the frozen manifest."
        )
    headline = read_json(headline_path)
    expected_headline_keys = {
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
    }
    if (
        set(headline) != expected_headline_keys
        or headline.get("n_patients") != EXPECTED_PATIENTS
        or not json_numbers_are_finite(headline)
    ):
        raise PhaseBFinalEvaluationError(
            "Frozen Phase A headline output failed exact validation."
        )
    return patient.sort_values("patient_id", kind="mergesort").reset_index(drop=True), headline


def _join_references(
    capability: _EvaluationCapability,
    context: StructuralContext,
    references: pd.DataFrame,
) -> pd.DataFrame:
    _require_capability(capability)
    predictions = context.predictions.copy()
    joined = predictions.merge(
        references,
        on=["spectrum_id", "source_row", "patient_id"],
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    if len(joined) != EXPECTED_SPECTRA or not joined["_merge"].eq("both").all():
        raise PhaseBFinalEvaluationError(
            "Predictions and references do not join exactly one-to-one."
        )
    joined = joined.drop(columns="_merge").sort_values(
        "source_row", kind="mergesort"
    ).reset_index(drop=True)
    if not np.isfinite(
        joined[["prediction_glucose_mmol_L", "glucose_mmol_L"]].to_numpy(
            dtype=np.float64
        )
    ).all():
        raise PhaseBFinalEvaluationError("Joined predictions/references are non-finite.")
    return joined


def _calculate_phase_b_metrics(
    capability: _EvaluationCapability, joined: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, float]]:
    global PHASE_B_PERFORMANCE_CALCULATIONS
    _require_capability(capability)
    residual = (
        joined["prediction_glucose_mmol_L"].to_numpy(dtype=np.float64)
        - joined["glucose_mmol_L"].to_numpy(dtype=np.float64)
    )
    if not np.isfinite(residual).all():
        raise PhaseBFinalEvaluationError("A Phase B residual is non-finite.")
    working = joined.loc[:, ["patient_id"]].copy()
    working["residual"] = residual
    rows: list[dict[str, Any]] = []
    for patient_id, group in working.groupby("patient_id", sort=True):
        patient_residual = group["residual"].to_numpy(dtype=np.float64)
        patient_mse = float(np.mean(np.square(patient_residual)))
        rows.append(
            {
                "patient_id": int(patient_id),
                "n_spectra": int(len(patient_residual)),
                "mae_mmol_L": float(np.mean(np.abs(patient_residual))),
                "mse_mmol2_L2": patient_mse,
                "rmse_mmol_L": float(np.sqrt(patient_mse)),
                "bias_mmol_L": float(np.mean(patient_residual)),
            }
        )
    patient_metrics = pd.DataFrame(rows, columns=PATIENT_METRIC_COLUMNS).sort_values(
        "patient_id", kind="mergesort"
    ).reset_index(drop=True)
    if (
        len(patient_metrics) != EXPECTED_PATIENTS
        or int(patient_metrics["n_spectra"].sum()) != EXPECTED_SPECTRA
        or not np.isfinite(
            patient_metrics[
                ["mae_mmol_L", "mse_mmol2_L2", "rmse_mmol_L", "bias_mmol_L"]
            ].to_numpy(dtype=float)
        ).all()
    ):
        raise PhaseBFinalEvaluationError("Phase B patient metrics are invalid.")
    phase_b_pb_mae = float(patient_metrics["mae_mmol_L"].mean())
    phase_b_pb_rmse = float(np.sqrt(patient_metrics["mse_mmol2_L2"].mean()))
    phase_b_mean_bias = float(patient_metrics["bias_mmol_L"].mean())
    headline = {
        "pb_mae_mmol_L": phase_b_pb_mae,
        "pb_rmse_mmol_L": phase_b_pb_rmse,
        "mean_patient_bias_mmol_L": phase_b_mean_bias,
        "pooled_mae_mmol_L": float(np.mean(np.abs(residual))),
        "pooled_rmse_mmol_L": float(np.sqrt(np.mean(np.square(residual)))),
    }
    if not np.isfinite(np.asarray(list(headline.values()), dtype=float)).all():
        raise PhaseBFinalEvaluationError("A Phase B authorized metric is non-finite.")
    PHASE_B_PERFORMANCE_CALCULATIONS += 1
    return patient_metrics, headline


def _run_paired_bootstrap(
    capability: _EvaluationCapability,
    phase_a_patient: pd.DataFrame,
    phase_b_patient: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, tuple[float, float]]]:
    global BOOTSTRAP_REPLICATES_EXECUTED
    _require_capability(capability)
    if set(phase_a_patient["patient_id"]) != set(phase_b_patient["patient_id"]):
        raise PhaseBFinalEvaluationError(
            "Phase A and Phase B patient identities do not match exactly."
        )
    a = phase_a_patient.set_index("patient_id", verify_integrity=True)
    b = phase_b_patient.set_index("patient_id", verify_integrity=True)
    strata: dict[int, np.ndarray] = {}
    for fold in range(1, 6):
        ids = np.sort(
            phase_a_patient.loc[
                phase_a_patient["outer_fold"].eq(fold), "patient_id"
            ].to_numpy(dtype=np.int64)
        )
        if len(ids) != 7:
            raise PhaseBFinalEvaluationError(
                f"Phase A bootstrap stratum {fold} does not contain seven patients."
            )
        strata[fold] = ids
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    values = np.empty((BOOTSTRAP_REPLICATES, 8), dtype=np.float64)
    for replicate_index in range(BOOTSTRAP_REPLICATES):
        sampled: list[int] = []
        for fold in range(1, 6):
            sampled.extend(
                int(patient_id)
                for patient_id in rng.choice(strata[fold], size=7, replace=True)
            )
        if len(sampled) != EXPECTED_PATIENTS:
            raise PhaseBFinalEvaluationError(
                "A bootstrap replicate did not contain 35 patient occurrences."
            )
        a_rows = a.loc[sampled]
        b_rows = b.loc[sampled]
        a_mae = float(a_rows["mae_mmol_L"].mean())
        a_rmse = float(np.sqrt(a_rows["mse_mmol2_L2"].mean()))
        a_bias = float(a_rows["bias_mmol_L"].mean())
        b_mae = float(b_rows["mae_mmol_L"].mean())
        b_rmse = float(np.sqrt(b_rows["mse_mmol2_L2"].mean()))
        b_bias = float(b_rows["bias_mmol_L"].mean())
        row = np.asarray(
            [
                a_mae,
                a_rmse,
                a_bias,
                b_mae,
                b_rmse,
                b_bias,
                a_mae - b_mae,
                a_rmse - b_rmse,
            ],
            dtype=np.float64,
        )
        if not np.isfinite(row).all():
            raise PhaseBFinalEvaluationError(
                "Invalid bootstrap replicate; stopped without discard or redraw."
            )
        values[replicate_index] = row
    BOOTSTRAP_REPLICATES_EXECUTED = BOOTSTRAP_REPLICATES
    bootstrap = pd.DataFrame(
        {
            "bootstrap_replicate": np.arange(
                1, BOOTSTRAP_REPLICATES + 1, dtype=np.int64
            ),
            **{
                column: values[:, index]
                for index, column in enumerate(BOOTSTRAP_COLUMNS[1:])
            },
        },
        columns=BOOTSTRAP_COLUMNS,
    )
    intervals: dict[str, tuple[float, float]] = {}
    for column in (
        "phase_b_pb_mae_mmol_L",
        "phase_b_pb_rmse_mmol_L",
        "phase_b_mean_patient_bias_mmol_L",
        "gap_mae_mmol_L",
        "gap_rmse_mmol_L",
    ):
        column_values = bootstrap[column].to_numpy(dtype=np.float64)
        limits = np.quantile(column_values, [0.025, 0.975], method="linear")
        if not np.isfinite(limits).all():
            raise PhaseBFinalEvaluationError(
                f"Bootstrap interval is non-finite: {column}"
            )
        intervals[column] = (float(limits[0]), float(limits[1]))
    return bootstrap, intervals


def _build_evaluation_results(
    capability: _EvaluationCapability,
    phase_a_headline: dict[str, Any],
    phase_b_headline: dict[str, float],
    intervals: dict[str, tuple[float, float]],
) -> dict[str, Any]:
    global VALIDATION_OPTIMISM_GAP_CALCULATIONS
    _require_capability(capability)
    phase_a_pb_mae = float(phase_a_headline["pb_mae"]["point_estimate_mmol_L"])
    phase_a_pb_rmse = float(phase_a_headline["pb_rmse"]["point_estimate_mmol_L"])
    phase_a_bias = float(
        phase_a_headline["mean_patient_bias"]["point_estimate_mmol_L"]
    )
    gap_mae = phase_a_pb_mae - phase_b_headline["pb_mae_mmol_L"]
    gap_rmse = phase_a_pb_rmse - phase_b_headline["pb_rmse_mmol_L"]
    VALIDATION_OPTIMISM_GAP_CALCULATIONS = 2
    result = {
        "scientific_label": REQUIRED_LABEL,
        "n_patients": EXPECTED_PATIENTS,
        "n_spectra": EXPECTED_SPECTRA,
        "phase_a_verbatim": {
            "pb_mae": phase_a_headline["pb_mae"],
            "pb_rmse": phase_a_headline["pb_rmse"],
            "mean_patient_bias": phase_a_headline["mean_patient_bias"],
            "pooled_mae_mmol_L": phase_a_headline["pooled_mae_mmol_L"],
            "pooled_rmse_mmol_L": phase_a_headline["pooled_rmse_mmol_L"],
        },
        "phase_b": {
            "pb_mae": {
                "point_estimate_mmol_L": phase_b_headline["pb_mae_mmol_L"],
                "ci_95_percentile_mmol_L": {
                    "lower": intervals["phase_b_pb_mae_mmol_L"][0],
                    "upper": intervals["phase_b_pb_mae_mmol_L"][1],
                },
            },
            "pb_rmse": {
                "point_estimate_mmol_L": phase_b_headline["pb_rmse_mmol_L"],
                "ci_95_percentile_mmol_L": {
                    "lower": intervals["phase_b_pb_rmse_mmol_L"][0],
                    "upper": intervals["phase_b_pb_rmse_mmol_L"][1],
                },
                "definition": "sqrt(mean of patient MSE values); not mean patient RMSE",
            },
            "mean_patient_bias": {
                "point_estimate_mmol_L": phase_b_headline[
                    "mean_patient_bias_mmol_L"
                ],
                "ci_95_percentile_mmol_L": {
                    "lower": intervals["phase_b_mean_patient_bias_mmol_L"][0],
                    "upper": intervals["phase_b_mean_patient_bias_mmol_L"][1],
                },
            },
            "pooled_mae_mmol_L": phase_b_headline["pooled_mae_mmol_L"],
            "pooled_rmse_mmol_L": phase_b_headline["pooled_rmse_mmol_L"],
        },
        "validation_optimism_gap": {
            "sign": PRIMARY_GAP_SIGN,
            "gap_mae": {
                "point_estimate_mmol_L": gap_mae,
                "paired_ci_95_percentile_mmol_L": {
                    "lower": intervals["gap_mae_mmol_L"][0],
                    "upper": intervals["gap_mae_mmol_L"][1],
                },
            },
            "gap_rmse": {
                "point_estimate_mmol_L": gap_rmse,
                "paired_ci_95_percentile_mmol_L": {
                    "lower": intervals["gap_rmse_mmol_L"][0],
                    "upper": intervals["gap_rmse_mmol_L"][1],
                },
            },
        },
        "secondary_bias_difference_mmol_L": phase_a_bias
        - phase_b_headline["mean_patient_bias_mmol_L"],
        "secondary_bias_difference_ci_authorized": False,
        "pooled_metric_ci_authorized": False,
        "additional_metrics_calculated": False,
        "bootstrap": {
            "unit": "PATIENT",
            "replicates": BOOTSTRAP_REPLICATES,
            "seed": BOOTSTRAP_SEED,
            "paired_phase_a_phase_b_draws": True,
            "quantile_method": "linear",
            "invalid_replicates_discarded_or_redrawn": False,
        },
    }
    if not json_numbers_are_finite(result):
        raise PhaseBFinalEvaluationError("Evaluation result is non-finite.")
    return result


def _verify_evaluation_inputs_unchanged(
    capability: _EvaluationCapability,
    root: Path,
    context: StructuralContext,
) -> None:
    _require_capability(capability)
    immutable_authorities = {
        PROTOCOL_RELATIVE.as_posix(): EXPECTED_PROTOCOL_SHA256,
        FREEZE_SCRIPT_RELATIVE.as_posix(): EXPECTED_FREEZE_SCRIPT_SHA256,
        PROTOCOL_SIDECAR_RELATIVE.as_posix(): EXPECTED_PROTOCOL_SIDECAR_SHA256,
        SCRIPT_25_RELATIVE.as_posix(): EXPECTED_SCRIPT_25_SHA256,
        PREFLIGHT_V2_RELATIVE.as_posix(): EXPECTED_PREFLIGHT_V2_SHA256,
        SCRIPT_RELATIVE.as_posix(): capability.script_sha256,
        PREFLIGHT_RELATIVE.as_posix(): capability.published_preflight_sha256,
    }
    for relative, expected in immutable_authorities.items():
        path = root / relative
        if path.is_symlink() or not path.is_file() or sha256(path) != expected:
            raise PhaseBFinalEvaluationError(
                f"An evaluation authority changed during evaluation: {relative}"
            )
    if sha256(root / METADATA_RELATIVE) != EXPECTED_PHASE_B_SOURCE_HASHES[
        METADATA_RELATIVE.as_posix()
    ]:
        raise PhaseBFinalEvaluationError("Metadata changed during evaluation.")
    for relative, expected in EXPECTED_PHASE_A_HASHES.items():
        if sha256(root / relative) != expected:
            raise PhaseBFinalEvaluationError(
                f"A frozen Phase A input changed during evaluation: {relative}"
            )
    unique_entries: dict[str, str] = {}
    for entries in context.lock_entries.values():
        for member, digest in entries.items():
            prior = unique_entries.setdefault(member, digest)
            if prior != digest:
                raise PhaseBFinalEvaluationError(
                    f"Fold locks disagree during evaluation: {member}"
                )
    verify_entries(root, unique_entries)
    observed_lock_hashes = {
        fold: sha256(
            root
            / RUNTIME_RELATIVE
            / f"outer_fold_{fold:02d}"
            / "outer_prediction_lock.sha256"
        )
        for fold in range(1, 6)
    }
    if observed_lock_hashes != context.lock_hashes:
        raise PhaseBFinalEvaluationError("A fold lock changed during evaluation.")


def _publish_evaluation_outputs(
    capability: _EvaluationCapability,
    root: Path,
    context: StructuralContext,
    preflight_report: dict[str, Any],
    patient_metrics: pd.DataFrame,
    bootstrap: pd.DataFrame,
    results: dict[str, Any],
) -> dict[str, str]:
    _require_capability(capability)
    final_directory = root / FINAL_EVALUATION_RELATIVE
    if (
        final_directory.is_symlink()
        or not final_directory.is_dir()
        or final_directory.resolve().parent != (root / PHASE_B_RELATIVE).resolve()
    ):
        raise PhaseBFinalEvaluationError(
            "Final-evaluation directory is missing, unsafe, or outside the project."
        )
    results_directory = root / EVALUATION_RESULTS_RELATIVE
    if results_directory.exists() or results_directory.is_symlink():
        raise PhaseBFinalEvaluationError(
            f"Refusing to overwrite evaluation result package: {results_directory}"
        )
    target_names = EVALUATION_OUTPUT_NAMES
    staging = Path(
        tempfile.mkdtemp(prefix=".phase_b_final_evaluation.", dir=root / PHASE_B_RELATIVE)
    )
    targets = {name: results_directory / name for name in target_names}
    published = False
    try:
        patient_path = staging / target_names[0]
        bootstrap_path = staging / target_names[1]
        results_path = staging / target_names[2]
        audit_path = staging / target_names[3]
        sidecar_path = staging / target_names[4]
        patient_metrics.to_csv(patient_path, index=False, lineterminator="\n")
        bootstrap.to_csv(bootstrap_path, index=False, lineterminator="\n")
        results_path.write_text(
            json.dumps(json_safe(results), indent=2, sort_keys=True, allow_nan=False)
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        patient_reload = pd.read_csv(patient_path, float_precision="round_trip")
        bootstrap_reload = pd.read_csv(bootstrap_path, float_precision="round_trip")
        if (
            tuple(patient_reload.columns) != PATIENT_METRIC_COLUMNS
            or tuple(bootstrap_reload.columns) != BOOTSTRAP_COLUMNS
            or not np.array_equal(
                patient_reload.to_numpy(dtype=float),
                patient_metrics.to_numpy(dtype=float),
            )
            or not np.array_equal(
                bootstrap_reload.to_numpy(dtype=float), bootstrap.to_numpy(dtype=float)
            )
            or read_json(results_path) != results
        ):
            raise PhaseBFinalEvaluationError(
                "Staged evaluation outputs failed exact round-trip validation."
            )
        data_hashes = {
            target_names[0]: sha256(patient_path),
            target_names[1]: sha256(bootstrap_path),
            target_names[2]: sha256(results_path),
        }
        audit = {
            "schema_version": "1.0",
            "status": "PASS",
            "created_at_utc": utc_now(),
            "scientific_label": REQUIRED_LABEL,
            "preflight_sha256": sha256(root / PREFLIGHT_RELATIVE),
            "structural_gate_status": preflight_report["status"],
            "governing_hashes": preflight_report["hashes"],
            "reference_join": {
                "rows": EXPECTED_SPECTRA,
                "one_to_one": True,
                "references_finite": True,
                "predictions_finite": True,
            },
            "metric_contract": {
                "patient_metrics": list(PATIENT_METRIC_COLUMNS),
                "pb_mae": "mean(patient MAE)",
                "pb_rmse": "sqrt(mean(patient MSE))",
                "mean_patient_bias": "mean(patient Bias)",
                "secondary": ["pooled MAE", "pooled RMSE"],
            },
            "bootstrap_contract": {
                "unit": "PATIENT",
                "strata": [1, 2, 3, 4, 5],
                "draws_per_stratum": 7,
                "replicates": BOOTSTRAP_REPLICATES,
                "seed": BOOTSTRAP_SEED,
                "one_continuing_rng": True,
                "paired_draws": True,
                "quantile_method": "linear",
                "discard_or_redraw": False,
            },
            "gap_sign": PRIMARY_GAP_SIGN,
            "operation_counters": _operation_counters(),
            "additional_metrics_calculated": False,
            "spectrum_level_reference_residual_or_error_file_created": False,
            "output_hashes": data_hashes,
        }
        audit_path.write_text(
            json.dumps(json_safe(audit), indent=2, sort_keys=True, allow_nan=False)
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        if read_json(audit_path) != audit:
            raise PhaseBFinalEvaluationError("Evaluation audit round trip failed.")
        sidecar_members = {
            (EVALUATION_RESULTS_RELATIVE / target_names[0]).as_posix(): sha256(
                patient_path
            ),
            (EVALUATION_RESULTS_RELATIVE / target_names[1]).as_posix(): sha256(
                bootstrap_path
            ),
            (EVALUATION_RESULTS_RELATIVE / target_names[2]).as_posix(): sha256(
                results_path
            ),
            (EVALUATION_RESULTS_RELATIVE / target_names[3]).as_posix(): sha256(
                audit_path
            ),
        }
        sidecar_text = "".join(
            f"{digest}  {member}\n"
            for member, digest in sorted(sidecar_members.items())
        )
        sidecar_path.write_text(sidecar_text, encoding="ascii", newline="\n")
        staged_entries = read_sidecar_strict(root, sidecar_path)
        if staged_entries != sidecar_members:
            raise PhaseBFinalEvaluationError(
                "Staged evaluation sidecar is invalid."
            )
        # Revalidate every authority and lock immediately before the single
        # directory-level commit.  The complete package, including its
        # sidecar, becomes visible atomically; partial named outputs never do.
        _verify_evaluation_inputs_unchanged(capability, root, context)
        staging.rename(results_directory)
        published = True
        _verify_evaluation_inputs_unchanged(capability, root, context)
        final_entries = read_sidecar_strict(root, targets[target_names[-1]])
        if final_entries != sidecar_members:
            raise PhaseBFinalEvaluationError("Final evaluation sidecar is invalid.")
        verify_entries(root, final_entries)
        return {name: sha256(path) for name, path in targets.items()}
    except BaseException:
        if published and results_directory.is_dir() and not results_directory.is_symlink():
            shutil.rmtree(results_directory)
        raise
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)


def run_evaluate_mode() -> int:
    """Execute the frozen evaluation only when explicitly invoked later."""

    root = locate_root()
    final_directory = root / FINAL_EVALUATION_RELATIVE
    if (
        final_directory.is_symlink()
        or not final_directory.is_dir()
        or final_directory.resolve().parent != (root / PHASE_B_RELATIVE).resolve()
    ):
        raise PhaseBFinalEvaluationError(
            "Final-evaluation directory is missing, unsafe, or outside the project."
        )
    preflight_path = root / PREFLIGHT_RELATIVE
    if preflight_path.is_symlink() or not preflight_path.is_file():
        raise PhaseBFinalEvaluationError(
            "A published PASS preflight is required before evaluation."
        )
    actual_inventory = {path.name for path in final_directory.iterdir()}
    if actual_inventory != {preflight_path.name}:
        raise PhaseBFinalEvaluationError(
            "Final-evaluation area must contain only the authenticated preflight "
            "before reference loading."
        )
    published_preflight = read_json(preflight_path)
    if (
        published_preflight.get("status") != "PASS"
        or published_preflight.get("hashes", {}).get("script_27_sha256")
        != sha256(root / SCRIPT_RELATIVE)
        or any(
            int(value) != 0
            for value in published_preflight.get("operation_counters", {}).values()
        )
    ):
        raise PhaseBFinalEvaluationError(
            "Published preflight is stale, failed, or not bound to this engine."
        )
    results_directory = root / EVALUATION_RESULTS_RELATIVE
    if results_directory.exists() or results_directory.is_symlink():
        raise PhaseBFinalEvaluationError(
            f"Refusing to overwrite existing evaluation result package: "
            f"{results_directory}"
        )
    # Rerun every lock, schema, provenance, and structural check in memory.
    fresh_report, context = _build_preflight_report(root)
    # The timestamp is the only intentionally variable preflight field.  Every
    # deterministic byte-governed count, check, fold, hash, schema, boundary,
    # and zero-activity field must match the published report exactly.
    if not _published_preflight_authenticates_fresh_gate(
        published_preflight, fresh_report
    ):
        raise PhaseBFinalEvaluationError(
            "Published preflight does not authenticate the fresh structural gate."
        )
    fresh_bytes = json.dumps(
        json_safe(fresh_report), sort_keys=True, allow_nan=False
    ).encode("utf-8")
    capability = _mint_evaluation_capability(
        fresh_report,
        hashlib.sha256(fresh_bytes).hexdigest(),
        str(fresh_report["hashes"]["script_27_sha256"]),
        sha256(preflight_path),
    )
    references = _load_reference_mapping(capability, root)
    phase_a_patient, phase_a_headline = _load_phase_a_inputs(capability, root)
    joined = _join_references(capability, context, references)
    phase_b_patient, phase_b_headline = _calculate_phase_b_metrics(
        capability, joined
    )
    bootstrap, intervals = _run_paired_bootstrap(
        capability, phase_a_patient, phase_b_patient
    )
    results = _build_evaluation_results(
        capability, phase_a_headline, phase_b_headline, intervals
    )
    _verify_evaluation_inputs_unchanged(capability, root, context)
    output_hashes = _publish_evaluation_outputs(
        capability,
        root,
        context,
        fresh_report,
        phase_b_patient,
        bootstrap,
        results,
    )
    print("PHASE B FINAL EVALUATION")
    print("Status: PASS")
    print(REQUIRED_LABEL)
    print("SHA-256:")
    for name, digest in output_hashes.items():
        print(f"{name}: {digest}")
    print("STOP.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Preflight or explicitly execute the frozen Phase B final evaluation."
        )
    )
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--preflight",
        action="store_true",
        help="Validate frozen reference-free predictions and locks only.",
    )
    modes.add_argument(
        "--evaluate",
        action="store_true",
        help="Execute the frozen evaluation after a fresh passing gate.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.preflight:
        return run_preflight_mode()
    if args.evaluate:
        return run_evaluate_mode()
    raise PhaseBFinalEvaluationError("Exactly one mode is required.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PhaseBFinalEvaluationError as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print("STOP.")
        raise SystemExit(1)
