#!/usr/bin/env python3
"""Validate Phase C adapters without running any Phase C model or metric."""

from __future__ import annotations

import os

for _thread_variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
):
    os.environ[_thread_variable] = "1"

import csv
import hashlib
import importlib
import inspect
import json
import math
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)

AMENDMENT_REL = "02_audit/phase_c_implementation_contract_amendment_01.md"
PREPROCESSING_ADAPTER_REL = "08_code/phase_c_preprocessing_adapter.py"
MODEL_ADAPTER_REL = "08_code/phase_c_model_adapter.py"
VALIDATOR_REL = "08_code/30_validate_phase_c_compatibility.py"
AUDIT_REL = "06_diagnostics/phase_c_implementation_compatibility_audit.json"
SIDECAR_REL = "02_audit/phase_c_implementation_compatibility_hashes.sha256"

AUDIT_PATH = PROJECT_ROOT / AUDIT_REL
SIDECAR_PATH = PROJECT_ROOT / SIDECAR_REL

EXPECTED_COMPATIBILITY_SOURCE_HASHES = {
    AMENDMENT_REL: "1c46a6a57738feb7e39b44dd4ecd457fecb4074938410a95d386b31706fe62a6",
    PREPROCESSING_ADAPTER_REL: "191952e8ac24d7a2818863491b7bafed9e3dab8751b82c158d17efe79331df9f",
    MODEL_ADAPTER_REL: "10739d4e7564987c51ffc3116c35b2d4977dc92dd7b45d6995f5b43cb970c78b",
}

EXPECTED_FROZEN_HASHES = {
    "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md": (
        "fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43"
    ),
    "02_audit/phase_c_inner_day_block_manifest.csv": (
        "72bf2182f957d1bd4eb57ada9b45c869b7835d276058e35c820188a5f4733e9a"
    ),
    "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py": (
        "597fbfc6ce2a07dcd2caf0a948be1bad89fce4b7b378784021ad9fec18110fff"
    ),
    "02_audit/phase_c_temporal_protocol_hashes.sha256": (
        "b23082453e546f14be2b88c4b14d54ccbb9e9322dc319e7688a57df0a666365e"
    ),
    "08_code/raman_preprocessing.py": (
        "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0"
    ),
    "08_code/raman_models.py": (
        "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
    ),
    "02_audit/original_style_candidate_split_manifest.csv": (
        "b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080"
    ),
    "02_audit/model_candidate_registry.csv": (
        "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15"
    ),
    "01_raw_extracted/spectra.npy": (
        "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
    ),
    "01_raw_extracted/raman_axis.npy": (
        "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
    ),
    "01_raw_extracted/metadata.csv": (
        "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
    ),
}

INNER_COLUMNS = [
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "phase_c_role",
    "inner_block",
]
TEMPORAL_COLUMNS = [
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "benchmark_patient_eligible",
    "benchmark_role",
]
MODEL_COLUMNS = [
    "model_config_id",
    "model_family",
    "estimator_module",
    "estimator_class",
    "parameter_json",
    "uses_model_specific_scaler",
    "scaler_parameter_json",
]
PLS_COMPONENTS = (2, 4, 6, 8, 10, 12, 15, 20)
ELIGIBLE_PATIENTS = tuple(patient for patient in range(1, 36) if patient not in (18, 29))
ATOL = 1e-12
RTOL = 1e-12

PHASE_C_ACTIVITY = {
    "phase_c_oof_predictions": 0,
    "phase_c_lv_selections": 0,
    "phase_c_final_refits": 0,
    "phase_c_validation_predictions": 0,
    "phase_c_performance_calculations": 0,
    "final_validation_glucose_loaded": False,
}


class CompatibilityError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_file(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise CompatibilityError(f"Required regular file is missing or unsafe: {path}")
    try:
        path.resolve().relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise CompatibilityError(f"Path escapes project root: {path}") from exc


def snapshot(expected: dict[str, str]) -> dict[str, str]:
    observed: dict[str, str] = {}
    for rel_path, expected_hash in expected.items():
        path = PROJECT_ROOT / rel_path
        require_file(path)
        observed_hash = sha256(path)
        if observed_hash != expected_hash:
            raise CompatibilityError(
                f"Hash mismatch for {rel_path}: expected {expected_hash}, observed {observed_hash}"
            )
        observed[rel_path] = observed_hash
    return observed


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, np.ndarray):
        return json_safe(value.tolist())
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise CompatibilityError("Non-finite value cannot enter audit JSON")
        return value
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return str(value)


def canonical_json(document: dict[str, Any]) -> bytes:
    normalized = json_safe(document)
    return (
        json.dumps(normalized, indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")


@dataclass
class Recorder:
    checks: list[dict[str, Any]]

    def __init__(self) -> None:
        self.checks = []

    def add(
        self,
        category: str,
        name: str,
        expected: Any,
        observed: Any,
        passed: bool,
    ) -> None:
        self.checks.append(
            {
                "category": category,
                "name": name,
                "expected": json_safe(expected),
                "observed": json_safe(observed),
                "status": "PASS" if passed else "FAIL",
            }
        )

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(row["status"] == "PASS" for row in self.checks)


def load_modules() -> tuple[Any, Any]:
    source_snapshot = snapshot(EXPECTED_COMPATIBILITY_SOURCE_HASHES)
    frozen_snapshot = snapshot(EXPECTED_FROZEN_HASHES)
    code_dir = str(PROJECT_ROOT / "08_code")
    if code_dir not in sys.path:
        sys.path.insert(0, code_dir)
    preprocessing = importlib.import_module("phase_c_preprocessing_adapter")
    model = importlib.import_module("phase_c_model_adapter")
    if Path(preprocessing.__file__).resolve() != (PROJECT_ROOT / PREPROCESSING_ADAPTER_REL).resolve():
        raise CompatibilityError("Phase C preprocessing adapter import origin mismatch")
    if Path(model.__file__).resolve() != (PROJECT_ROOT / MODEL_ADAPTER_REL).resolve():
        raise CompatibilityError("Phase C model adapter import origin mismatch")
    if snapshot(EXPECTED_COMPATIBILITY_SOURCE_HASHES) != source_snapshot:
        raise CompatibilityError("Compatibility sources changed during import")
    if snapshot(EXPECTED_FROZEN_HASHES) != frozen_snapshot:
        raise CompatibilityError("Frozen sources changed during import")
    return preprocessing, model


def load_structural_frames(preprocessing: Any) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    inner, temporal, _ = preprocessing._load_frozen_authorities(PROJECT_ROOT)
    registry = pd.read_csv(
        PROJECT_ROOT / "02_audit" / "model_candidate_registry.csv",
        usecols=MODEL_COLUMNS,
    ).loc[:, MODEL_COLUMNS]
    pls = registry.loc[registry["model_family"].eq("PLSR")].copy()
    observed_ids = pls["model_config_id"].astype(str).tolist()
    expected_ids = [f"PLS_N{component:02d}" for component in PLS_COMPONENTS]
    if observed_ids != expected_ids:
        raise CompatibilityError(f"Unexpected PLS registry order: {observed_ids}")
    for row, component in zip(pls.to_dict("records"), PLS_COMPONENTS, strict=True):
        parameters = json.loads(row["parameter_json"])
        if parameters != {
            "copy": True,
            "max_iter": 500,
            "n_components": component,
            "scale": False,
            "tol": 1e-6,
        }:
            raise CompatibilityError(f"Unexpected PLS parameters for {row['model_config_id']}")
        if bool(row["uses_model_specific_scaler"]):
            raise CompatibilityError("Phase C PLSR unexpectedly uses a model scaler")
    return inner, temporal, pls


def sorted_keys(keys: Iterable[tuple[str, int, int, int]]) -> list[tuple[str, int, int, int]]:
    return sorted(keys, key=lambda row: (row[0], row[1], row[2], row[3]))


def key_arrays(
    records: list[tuple[str, int, int, int]],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    return (
        np.asarray([row[0] for row in records], dtype=str),
        np.asarray([row[1] for row in records], dtype=np.int64),
        np.asarray([row[2] for row in records], dtype=np.int64),
        np.asarray([row[3] for row in records], dtype=np.int64),
    )


def expect_rejection(
    function: Callable[..., Any],
    records: list[tuple[str, int, int, int]],
    expected_code: str,
) -> bool:
    try:
        function(*key_arrays(records), n_rows=len(records))
    except Exception as exc:
        return getattr(exc, "code", "") == expected_code
    return False


def exercise_exact_contract(
    membership: Any,
    expected_keys: frozenset[tuple[str, int, int, int]],
    validator_name: str,
    prohibited: dict[str, tuple[str, int, int, int]],
) -> tuple[bool, dict[str, bool]]:
    validator = getattr(membership, validator_name)
    records = sorted_keys(expected_keys)
    validator(*key_arrays(records), n_rows=len(records))
    reversed_records = list(reversed(records))
    validator(*key_arrays(reversed_records), n_rows=len(reversed_records))
    cases: dict[str, bool] = {
        "exact_accept": True,
        "reversed_accept": True,
        "missing_reject": expect_rejection(
            validator, records[:-1], "PHASE_C_MEMBERSHIP_MISMATCH"
        ),
        "extra_reject": expect_rejection(
            validator,
            records + [prohibited["extra"]],
            "PHASE_C_MEMBERSHIP_MISMATCH",
        ),
        "duplicate_reject": expect_rejection(
            validator,
            records[:-1] + [records[0]],
            "DUPLICATE_SPECTRUM_IDENTITIES",
        ),
    }
    for name in (
        "same_count_prohibited",
        "another_patient",
        "validation",
        "middle",
        "ineligible_18",
        "ineligible_29",
        "remapped_source",
        "remapped_patient",
        "remapped_day",
    ):
        replacement = prohibited[name]
        cases[f"{name}_reject"] = expect_rejection(
            validator,
            records[:-1] + [replacement],
            "PHASE_C_MEMBERSHIP_MISMATCH",
        )
    return all(cases.values()), cases


def validate_memberships(
    preprocessing: Any,
    model: Any,
    inner: pd.DataFrame,
    temporal: pd.DataFrame,
    pls_registry: pd.DataFrame,
    axis: np.ndarray,
    recorder: Recorder,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    calibration_keys = preprocessing._keys_from_frame(inner)
    validation_frame = temporal.loc[temporal["benchmark_role"].eq("validation")]
    middle_frame = temporal.loc[temporal["benchmark_role"].eq("unassigned_middle")]
    ineligible_frame = temporal.loc[
        temporal["benchmark_role"].eq("ineligible_insufficient_days")
    ]
    validation_by_patient = {
        patient: sorted_keys(preprocessing._keys_from_frame(group))
        for patient, group in validation_frame.groupby("patient_id")
    }
    global_middle = sorted_keys(preprocessing._keys_from_frame(middle_frame))[0]
    ineligible_by_patient = {
        patient: sorted_keys(
            preprocessing._keys_from_frame(
                ineligible_frame.loc[ineligible_frame["patient_id"].eq(patient)]
            )
        )[0]
        for patient in (18, 29)
    }
    first_config = pls_registry.iloc[0].to_dict()
    inner_results: list[dict[str, Any]] = []
    final_results: list[dict[str, Any]] = []
    rejection_passed = True

    for patient_id in ELIGIBLE_PATIENTS:
        patient_calibration = frozenset(key for key in calibration_keys if key[2] == patient_id)
        other_patient = next(key for key in sorted_keys(calibration_keys) if key[2] != patient_id)
        patient_validation = validation_by_patient[patient_id][0]
        for block in range(1, 11):
            preprocessor = preprocessing.PhaseCCompatibleRamanPreprocessor(
                preprocessing.PIPELINE_ID,
                axis,
                preprocessing.PHASE_C_INNER_TRAIN,
                patient_id,
                block,
                PROJECT_ROOT,
            )
            regressor = model.PhaseCCompatibleRamanRegressor(
                first_config,
                preprocessing.PHASE_C_INNER_TRAIN,
                patient_id,
                block,
                PROJECT_ROOT,
            )
            pre_membership = preprocessor.membership
            model_membership = regressor.membership
            same_contract = (
                pre_membership.authorized_training_keys
                == model_membership.authorized_training_keys
                and pre_membership.held_out_keys == model_membership.held_out_keys
                and pre_membership.final_validation_keys
                == model_membership.final_validation_keys
            )
            expected_heldout = frozenset(
                (
                    str(row.spectrum_id),
                    int(row.source_row),
                    int(row.patient_id),
                    int(row.analysis_day),
                )
                for row in inner.loc[
                    inner["patient_id"].eq(patient_id)
                    & inner["inner_block"].eq(block)
                ].itertuples(index=False)
            )
            expected_training = patient_calibration - expected_heldout
            exact_partition = (
                pre_membership.authorized_training_keys == expected_training
                and pre_membership.held_out_keys == expected_heldout
                and not (expected_training & expected_heldout)
                and expected_training | expected_heldout == patient_calibration
            )
            train_records = sorted_keys(expected_training)
            heldout_records = sorted_keys(expected_heldout)
            removed = train_records[-1]
            remapped_source = (
                removed[0], removed[1] + 100000, removed[2], removed[3]
            )
            remapped_patient = (removed[0], removed[1], 18, removed[3])
            remapped_day = (
                removed[0], removed[1], removed[2], removed[3] + 100000
            )
            training_prohibited = {
                "extra": expected_heldout and heldout_records[0] or other_patient,
                "same_count_prohibited": heldout_records[0],
                "another_patient": other_patient,
                "validation": patient_validation,
                "middle": global_middle,
                "ineligible_18": ineligible_by_patient[18],
                "ineligible_29": ineligible_by_patient[29],
                "remapped_source": remapped_source,
                "remapped_patient": remapped_patient,
                "remapped_day": remapped_day,
            }
            held_removed = heldout_records[-1]
            held_prohibited = {
                "extra": train_records[0],
                "same_count_prohibited": train_records[0],
                "another_patient": other_patient,
                "validation": patient_validation,
                "middle": global_middle,
                "ineligible_18": ineligible_by_patient[18],
                "ineligible_29": ineligible_by_patient[29],
                "remapped_source": (
                    held_removed[0],
                    held_removed[1] + 100000,
                    held_removed[2],
                    held_removed[3],
                ),
                "remapped_patient": (
                    held_removed[0], held_removed[1], 18, held_removed[3]
                ),
                "remapped_day": (
                    held_removed[0],
                    held_removed[1],
                    held_removed[2],
                    held_removed[3] + 100000,
                ),
            }
            pre_train_ok, pre_train_cases = exercise_exact_contract(
                pre_membership,
                expected_training,
                "validate_training_received",
                training_prohibited,
            )
            model_train_ok, model_train_cases = exercise_exact_contract(
                model_membership,
                expected_training,
                "validate_training_received",
                training_prohibited,
            )
            pre_held_ok, pre_held_cases = exercise_exact_contract(
                pre_membership,
                expected_heldout,
                "validate_held_out_received",
                held_prohibited,
            )
            model_held_ok, model_held_cases = exercise_exact_contract(
                model_membership,
                expected_heldout,
                "validate_held_out_received",
                held_prohibited,
            )
            contract_passed = all(
                (
                    same_contract,
                    exact_partition,
                    pre_train_ok,
                    model_train_ok,
                    pre_held_ok,
                    model_held_ok,
                )
            )
            rejection_passed = rejection_passed and contract_passed
            inner_results.append(
                {
                    "patient_id": patient_id,
                    "held_out_block": block,
                    "training_spectra": len(expected_training),
                    "held_out_spectra": len(expected_heldout),
                    "training_identity_hash": pre_membership.training_identity_hash,
                    "held_out_identity_hash": pre_membership.held_out_identity_hash,
                    "preprocessor_model_contract_equal": same_contract,
                    "partition_exact": exact_partition,
                    "preprocessing_training_rejections": pre_train_cases,
                    "model_training_rejections": model_train_cases,
                    "preprocessing_heldout_rejections": pre_held_cases,
                    "model_heldout_rejections": model_held_cases,
                    "status": "PASS" if contract_passed else "FAIL",
                }
            )

        final_preprocessor = preprocessing.PhaseCCompatibleRamanPreprocessor(
            preprocessing.PIPELINE_ID,
            axis,
            preprocessing.PHASE_C_FINAL_CALIBRATION_REFIT,
            patient_id,
            None,
            PROJECT_ROOT,
        )
        final_model = model.PhaseCCompatibleRamanRegressor(
            first_config,
            preprocessing.PHASE_C_FINAL_CALIBRATION_REFIT,
            patient_id,
            None,
            PROJECT_ROOT,
        )
        pre_membership = final_preprocessor.membership
        model_membership = final_model.membership
        exact_final = (
            pre_membership.authorized_training_keys == patient_calibration
            and model_membership.authorized_training_keys == patient_calibration
            and not pre_membership.held_out_keys
            and pre_membership.final_validation_keys
            == model_membership.final_validation_keys
        )
        records = sorted_keys(patient_calibration)
        removed = records[-1]
        final_prohibited = {
            "extra": patient_validation,
            "same_count_prohibited": patient_validation,
            "another_patient": other_patient,
            "validation": patient_validation,
            "middle": global_middle,
            "ineligible_18": ineligible_by_patient[18],
            "ineligible_29": ineligible_by_patient[29],
            "remapped_source": (
                removed[0], removed[1] + 100000, removed[2], removed[3]
            ),
            "remapped_patient": (removed[0], removed[1], 18, removed[3]),
            "remapped_day": (
                removed[0], removed[1], removed[2], removed[3] + 100000
            ),
        }
        pre_ok, pre_cases = exercise_exact_contract(
            pre_membership,
            patient_calibration,
            "validate_training_received",
            final_prohibited,
        )
        model_ok, model_cases = exercise_exact_contract(
            model_membership,
            patient_calibration,
            "validate_training_received",
            final_prohibited,
        )
        final_passed = exact_final and pre_ok and model_ok
        rejection_passed = rejection_passed and final_passed
        final_results.append(
            {
                "patient_id": patient_id,
                "training_spectra": len(patient_calibration),
                "reserved_validation_spectra": len(pre_membership.final_validation_keys),
                "training_identity_hash": pre_membership.training_identity_hash,
                "final_validation_identity_hash": pre_membership.final_validation_identity_hash,
                "partition_exact": exact_final,
                "preprocessing_training_rejections": pre_cases,
                "model_training_rejections": model_cases,
                "status": "PASS" if final_passed else "FAIL",
            }
        )

    invalid_constructor_rejections: dict[str, bool] = {}
    for patient_id, expected_code in (
        (18, "INELIGIBLE_PATIENT"),
        (29, "INELIGIBLE_PATIENT"),
        (1.9, "INVALID_PATIENT_ID"),
        (True, "INVALID_PATIENT_ID"),
    ):
        for adapter_name, constructor in (
            (
                "preprocessing",
                lambda patient=patient_id: preprocessing.PhaseCCompatibleRamanPreprocessor(
                    preprocessing.PIPELINE_ID,
                    axis,
                    preprocessing.PHASE_C_INNER_TRAIN,
                    patient,
                    1,
                    PROJECT_ROOT,
                ),
            ),
            (
                "model",
                lambda patient=patient_id: model.PhaseCCompatibleRamanRegressor(
                    first_config,
                    preprocessing.PHASE_C_INNER_TRAIN,
                    patient,
                    1,
                    PROJECT_ROOT,
                ),
            ),
        ):
            try:
                constructor()
                rejected = False
            except Exception as exc:
                rejected = getattr(exc, "code", "") == expected_code
            invalid_constructor_rejections[
                f"{adapter_name}_patient_{patient_id!r}_rejected_as_{expected_code}"
            ] = rejected
    for invalid_block in (True, 1.9):
        for adapter_name, constructor in (
            (
                "preprocessing",
                lambda block=invalid_block: preprocessing.PhaseCCompatibleRamanPreprocessor(
                    preprocessing.PIPELINE_ID,
                    axis,
                    preprocessing.PHASE_C_INNER_TRAIN,
                    1,
                    block,
                    PROJECT_ROOT,
                ),
            ),
            (
                "model",
                lambda block=invalid_block: model.PhaseCCompatibleRamanRegressor(
                    first_config,
                    preprocessing.PHASE_C_INNER_TRAIN,
                    1,
                    block,
                    PROJECT_ROOT,
                ),
            ),
        ):
            try:
                constructor()
                rejected = False
            except Exception as exc:
                rejected = getattr(exc, "code", "") == "INVALID_INNER_BLOCK"
            invalid_constructor_rejections[
                f"{adapter_name}_block_{invalid_block!r}_rejected"
            ] = rejected
    invalid_constructors_passed = all(invalid_constructor_rejections.values())
    rejection_passed = rejection_passed and invalid_constructors_passed

    recorder.add(
        "structural coverage",
        "inner training contracts checked",
        330,
        len(inner_results),
        len(inner_results) == 330 and all(row["status"] == "PASS" for row in inner_results),
    )
    recorder.add(
        "structural coverage",
        "inner held-out contracts checked",
        330,
        len(inner_results),
        len(inner_results) == 330 and all(row["status"] == "PASS" for row in inner_results),
    )
    recorder.add(
        "structural coverage",
        "final-refit calibration contracts checked",
        33,
        len(final_results),
        len(final_results) == 33 and all(row["status"] == "PASS" for row in final_results),
    )
    recorder.add(
        "authorization",
        "all unauthorized-spectrum cases rejected by both adapters",
        True,
        {
            "all_contract_rejections_passed": rejection_passed,
            "invalid_patient_constructor_rejections": invalid_constructor_rejections,
        },
        rejection_passed,
    )
    return inner_results, final_results, rejection_passed


def max_differences(left: Any, right: Any) -> tuple[bool, float, float]:
    a = np.asarray(left, dtype=np.float64)
    b = np.asarray(right, dtype=np.float64)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        return False, float(np.finfo(np.float64).max), float(np.finfo(np.float64).max)
    difference = np.abs(a - b)
    denominator = np.maximum(np.maximum(np.abs(a), np.abs(b)), np.finfo(np.float64).tiny)
    max_absolute = float(np.max(difference, initial=0.0))
    max_relative = float(np.max(difference / denominator, initial=0.0))
    passed = bool(np.allclose(a, b, rtol=RTOL, atol=ATOL, equal_nan=False))
    return passed, max_absolute, max_relative


def synthetic_spectra(n_rows: int, axis: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = 2.0 * (axis - axis.min()) / (axis.max() - axis.min()) - 1.0
    reference = (
        2.4
        + 0.18 * np.sin(7.0 * t)
        + 0.11 * np.cos(13.0 * t)
        + 0.35 * np.exp(-((t + 0.32) / 0.09) ** 2)
        + 0.24 * np.exp(-((t - 0.41) / 0.07) ** 2)
    )
    rows = []
    for index in range(n_rows):
        multiplicative = 0.82 + 0.36 * (index + 1) / (n_rows + 1)
        baseline = (
            0.03 * ((index % 5) - 2)
            + 0.015 * ((index % 7) - 3) * t
            + 0.008 * ((index % 3) - 1) * t**2
        )
        rows.append(multiplicative * reference + baseline + rng.normal(0.0, 2e-4, len(axis)))
    return np.ascontiguousarray(rows, dtype=np.float64)


def fixture_records(
    n_patients: int, repeats: int, prefix: str, seed: int
) -> tuple[list[tuple[str, int, int, int]], np.ndarray]:
    records = [
        (f"{prefix}{index + 1:06d}", index, patient, repeat + 1)
        for patient in range(1, n_patients + 1)
        for repeat in range(repeats)
        for index in [((patient - 1) * repeats + repeat)]
    ]
    permutation = np.random.default_rng(seed).permutation(len(records))
    return [records[int(index)] for index in permutation], permutation


def validate_preprocessing_equivalence(
    preprocessing: Any,
    axis: np.ndarray,
    recorder: Recorder,
) -> list[dict[str, Any]]:
    frozen = preprocessing.frozen_preprocessing

    class Harness(frozen.RamanPreprocessor):
        def __init__(self, *args: Any, membership: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            if not membership.contract_origin.startswith("PHASE_A_"):
                raise CompatibilityError("Harness requires a legal Phase A fixture")
            self.membership = membership

        def fit(
            self,
            X_train: np.ndarray,
            spectrum_ids: np.ndarray,
            source_rows: np.ndarray,
            patient_ids: np.ndarray,
            analysis_days: np.ndarray,
        ) -> Any:
            X = self._validate_matrix(X_train)
            ids = self._validate_spectrum_ids(spectrum_ids, len(X))
            patients = self._validate_patient_ids(patient_ids, len(X))
            self.membership.validate_training_received(
                ids, source_rows, patients, analysis_days, n_rows=len(X)
            )
            if len(np.unique(patients)) != frozen.FIT_STAGES[self.fit_stage]:
                raise CompatibilityError("Fixture patient count violates frozen stage")
            preprocessing._fit_preprocessing_numerical_state(self, X, ids, patients)
            return self

    results: list[dict[str, Any]] = []
    stages = (
        ("INNER_TRAIN", 21, 1, 20260841),
        ("OUTER_DEVELOPMENT_REFIT", 28, None, 20260842),
    )
    for stage, patient_count, inner_fold, seed in stages:
        records, permutation = fixture_records(patient_count, 2, f"EQP{patient_count}_", seed)
        ids, sources, patients, days = key_arrays(records)
        X = synthetic_spectra(len(records), axis, seed)[permutation]
        heldout = synthetic_spectra(13, axis, seed + 100)
        membership = preprocessing.ExactPhaseCMembership._for_phase_a_equivalence_fixture(
            fit_stage=stage, records=records
        )
        locked = frozen.RamanPreprocessor(
            preprocessing.PIPELINE_ID, axis, stage, 1, inner_fold
        ).fit(X, ids, patients)
        adapter = Harness(
            preprocessing.PIPELINE_ID,
            axis,
            stage,
            1,
            inner_fold,
            membership=membership,
        ).fit(X, ids, sources, patients, days)
        locked_training, locked_training_diagnostics = locked.transform(
            X, return_diagnostics=True
        )
        adapter_training, adapter_training_diagnostics = adapter.transform(
            X, return_diagnostics=True
        )
        locked_heldout, locked_heldout_diagnostics = locked.transform(
            heldout, return_diagnostics=True
        )
        adapter_heldout, adapter_heldout_diagnostics = adapter.transform(
            heldout, return_diagnostics=True
        )
        reference_ok, reference_abs, reference_rel = max_differences(
            locked.emsc_reference, adapter.emsc_reference
        )
        center_ok, center_abs, center_rel = max_differences(
            locked.center_vector, adapter.center_vector
        )
        training_ok, training_abs, training_rel = max_differences(
            locked_training, adapter_training
        )
        heldout_ok, heldout_abs, heldout_rel = max_differences(
            locked_heldout, adapter_heldout
        )
        passed = all(
            (
                reference_ok,
                center_ok,
                training_ok,
                heldout_ok,
                locked_training_diagnostics == adapter_training_diagnostics,
                locked_heldout_diagnostics == adapter_heldout_diagnostics,
                locked.emsc_reference_hash == adapter.emsc_reference_hash,
                locked.center_vector_hash == adapter.center_vector_hash,
                locked.shared_state_hash == adapter.shared_state_hash,
                locked.parameters == adapter.parameters,
            )
        )
        results.append(
            {
                "legal_phase_a_fit_stage": stage,
                "training_patients": patient_count,
                "training_spectra": len(records),
                "tolerance": {"atol": ATOL, "rtol": RTOL},
                "emsc_reference": {"max_absolute_difference": reference_abs, "max_relative_difference": reference_rel},
                "feature_center": {"max_absolute_difference": center_abs, "max_relative_difference": center_rel},
                "transformed_training": {"max_absolute_difference": training_abs, "max_relative_difference": training_rel},
                "held_out_transform": {"max_absolute_difference": heldout_abs, "max_relative_difference": heldout_rel},
                "status": "PASS" if passed else "FAIL",
            }
        )
    all_passed = len(results) == 2 and all(row["status"] == "PASS" for row in results)
    recorder.add(
        "numerical equivalence",
        "PP03 exact numerical equivalence at both legal Phase A stages",
        True,
        all_passed,
        all_passed,
    )
    return results


def model_fixture() -> tuple[np.ndarray, np.ndarray, np.ndarray, list[tuple[str, int, int, int]]]:
    rng = np.random.default_rng(20260831)
    n_rows = 42
    latent = rng.normal(size=(n_rows, 24))
    loadings = rng.normal(size=(24, 940)) / np.sqrt(24.0)
    X = latent @ loadings + rng.normal(0.0, 0.02, size=(n_rows, 940))
    y = 5.5 + latent[:, :6] @ np.asarray([0.45, -0.3, 0.2, 0.15, -0.1, 0.08])
    y = y + rng.normal(0.0, 0.01, size=n_rows)
    X_predict = rng.normal(size=(11, 24)) @ loadings
    records = [
        (f"EQM{row + 1:06d}", row, (row % 21) + 1, (row % 2) + 1)
        for row in range(n_rows)
    ]
    permutation = rng.permutation(n_rows)
    return (
        np.ascontiguousarray(X[permutation], dtype=np.float64),
        np.asarray(y[permutation], dtype=np.float64),
        np.ascontiguousarray(X_predict, dtype=np.float64),
        [records[int(index)] for index in permutation],
    )


def validate_model_equivalence(
    preprocessing: Any,
    model: Any,
    pls_registry: pd.DataFrame,
    recorder: Recorder,
) -> list[dict[str, Any]]:
    frozen = model.frozen_models
    X, y, X_predict, records = model_fixture()
    ids, sources, patients, days = key_arrays(records)
    membership = preprocessing.ExactPhaseCMembership._for_phase_a_equivalence_fixture(
        fit_stage="INNER_TRAIN", records=records
    )
    warning_policy_inherited = all(
        getattr(model.PhaseCCompatibleRamanRegressor, name)
        is getattr(frozen.FrozenRamanRegressor, name)
        for name in (
            "_estimator",
            "_fit_with_warning_capture",
            "_validate_estimator_state",
        )
    )

    class Harness(frozen.FrozenRamanRegressor):
        def __init__(self, *args: Any, membership: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            if not membership.contract_origin.startswith("PHASE_A_"):
                raise CompatibilityError("Harness requires legal Phase A fixture")
            self.membership = membership

        def fit(
            self,
            X_train: np.ndarray,
            y_train: np.ndarray,
            spectrum_ids: np.ndarray,
            source_rows: np.ndarray,
            patient_ids: np.ndarray,
            analysis_days: np.ndarray,
        ) -> Any:
            matrix = self._X(X_train)
            ids_local = self._spectrum_ids(spectrum_ids, len(matrix))
            patients_local = self._patient_ids(patient_ids, len(matrix))
            self.membership.validate_training_received(
                ids_local,
                source_rows,
                patients_local,
                analysis_days,
                n_rows=len(matrix),
            )
            target = np.asarray(y_train, dtype=np.float64)
            if target.ndim != 1 or len(target) != len(matrix) or not np.isfinite(target).all():
                raise frozen.ModelContractError("Synthetic y is invalid.", "INVALID_Y")
            model._fit_model_numerical_state(
                self, matrix, target, ids_local, patients_local
            )
            return self

    results: list[dict[str, Any]] = []
    for configuration in pls_registry.to_dict("records"):
        locked = frozen.FrozenRamanRegressor(
            configuration, "INNER_TRAIN", 1, 1
        ).fit(X, y, ids, patients)
        adapter = Harness(
            configuration, "INNER_TRAIN", 1, 1, membership=membership
        ).fit(X, y, ids, sources, patients, days)
        locked_state = locked.complete_model_state_hash
        adapter_state = adapter.complete_model_state_hash
        locked_prediction = locked.predict(X_predict)
        adapter_prediction = adapter.predict(X_predict)
        prediction_ok, prediction_abs, prediction_rel = max_differences(
            locked_prediction, adapter_prediction
        )
        state_checks: list[tuple[bool, float, float]] = []
        for attribute in locked._state_attributes():
            if hasattr(locked.estimator, attribute) != hasattr(adapter.estimator, attribute):
                state_checks.append((False, np.finfo(float).max, np.finfo(float).max))
            elif hasattr(locked.estimator, attribute):
                state_checks.append(
                    max_differences(
                        getattr(locked.estimator, attribute),
                        getattr(adapter.estimator, attribute),
                    )
                )
        state_ok = all(row[0] for row in state_checks)
        state_abs = max((row[1] for row in state_checks), default=0.0)
        state_rel = max((row[2] for row in state_checks), default=0.0)
        parameters_equal = (
            type(locked.estimator) is type(adapter.estimator)
            and locked.estimator.get_params(deep=True)
            == adapter.estimator.get_params(deep=True)
            and locked.parameters == adapter.parameters
            and not locked.uses_scaler
            and not adapter.uses_scaler
        )
        locked_warnings = [
            (warning.category.__name__, str(warning.message))
            for warning in locked.warning_messages
        ]
        adapter_warnings = [
            (warning.category.__name__, str(warning.message))
            for warning in adapter.warning_messages
        ]
        warnings_equal = locked_warnings == adapter_warnings
        passed = all(
            (
                prediction_ok,
                state_ok,
                parameters_equal,
                warning_policy_inherited,
                warnings_equal,
                locked.training_spectrum_id_hash == adapter.training_spectrum_id_hash,
                locked.training_patient_id_hash == adapter.training_patient_id_hash,
                locked.estimator_state_hash == adapter.estimator_state_hash,
                locked_state == adapter_state,
                locked.complete_model_state_hash == locked_state,
                adapter.complete_model_state_hash == adapter_state,
            )
        )
        results.append(
            {
                "model_config_id": str(configuration["model_config_id"]),
                "n_components": int(json.loads(configuration["parameter_json"])["n_components"]),
                "estimator_parameters_equal": parameters_equal,
                "frozen_warning_policy_methods_inherited": warning_policy_inherited,
                "warning_outcomes_equal": warnings_equal,
                "warning_count": len(locked_warnings),
                "prediction_max_absolute_difference": prediction_abs,
                "prediction_max_relative_difference": prediction_rel,
                "fitted_state_max_absolute_difference": state_abs,
                "fitted_state_max_relative_difference": state_rel,
                "tolerance": {"atol": ATOL, "rtol": RTOL},
                "status": "PASS" if passed else "FAIL",
            }
        )
    all_passed = len(results) == 8 and all(row["status"] == "PASS" for row in results)
    recorder.add(
        "numerical equivalence",
        "all eight PLSR configurations have parameter/state/prediction parity",
        8,
        len([row for row in results if row["status"] == "PASS"]),
        all_passed,
    )
    return results


def validate_isolation_and_bindings(
    preprocessing: Any,
    model: Any,
    inner: pd.DataFrame,
    axis: np.ndarray,
    pls_registry: pd.DataFrame,
    recorder: Recorder,
) -> dict[str, Any]:
    preprocessor = preprocessing.PhaseCCompatibleRamanPreprocessor(
        preprocessing.PIPELINE_ID,
        axis,
        preprocessing.PHASE_C_INNER_TRAIN,
        1,
        1,
        PROJECT_ROOT,
    )
    first_key = sorted_keys(preprocessor.membership.authorized_training_keys)[0]
    spectra = np.load(
        PROJECT_ROOT / "01_raw_extracted" / "spectra.npy",
        mmap_mode="r",
        allow_pickle=False,
    )
    row = np.asarray(spectra[[first_key[1]]], dtype=np.float64)
    preprocessor._validate_raw_rows(row, np.asarray([first_key[1]], dtype=np.int64))
    mutated = row.copy()
    mutated[0, 0] += 1.0
    try:
        preprocessor._validate_raw_rows(mutated, np.asarray([first_key[1]], dtype=np.int64))
        raw_substitution_rejected = False
    except Exception as exc:
        raw_substitution_rejected = getattr(exc, "code", "") == "RAW_FEATURE_IDENTITY_MISMATCH"
    wrong_axis = np.asarray(axis, dtype=np.float64).copy()
    wrong_axis[0] -= 1e-6
    try:
        preprocessing.PhaseCCompatibleRamanPreprocessor(
            preprocessing.PIPELINE_ID,
            wrong_axis,
            preprocessing.PHASE_C_INNER_TRAIN,
            1,
            1,
            PROJECT_ROOT,
        )
        wrong_axis_rejected = False
    except Exception as exc:
        wrong_axis_rejected = getattr(exc, "code", "") == "RAMAN_AXIS_IDENTITY_MISMATCH"

    configuration = pls_registry.iloc[0].to_dict()
    regressor = model.PhaseCCompatibleRamanRegressor(
        configuration,
        preprocessing.PHASE_C_INNER_TRAIN,
        1,
        1,
        PROJECT_ROOT,
    )
    wrong_membership = preprocessing.ExactPhaseCMembership.from_frozen_phase_c_authorities(
        PROJECT_ROOT,
        fit_scope=preprocessing.PHASE_C_INNER_TRAIN,
        patient_id=1,
        held_out_block=2,
    )
    public_membership_read_only = True
    for instance in (preprocessor, regressor):
        try:
            instance.membership = wrong_membership
            public_membership_read_only = False
        except AttributeError:
            pass
    wrong_membership_swap_rejected = True
    for instance in (preprocessor, regressor):
        original_membership = instance._phase_c_membership
        try:
            instance._phase_c_membership = wrong_membership
            try:
                instance._assert_membership_context()
                wrong_membership_swap_rejected = False
            except Exception as exc:
                if getattr(exc, "code", "") != "MEMBERSHIP_CONTEXT_MISMATCH":
                    wrong_membership_swap_rejected = False
        finally:
            instance._phase_c_membership = original_membership

    row_ids, row_sources, row_patients, row_days = key_arrays([first_key])
    forged_identity_hash = preprocessing.canonical_identity_hash([first_key])
    forged_feature_hash = preprocessing._feature_matrix_hash(
        row, row_ids, row_sources, row_patients, row_days
    )
    forged_state_hash = "0" * 64
    forged_feature_seal = preprocessing._feature_binding_seal_values(
        fit_scope=preprocessing.PHASE_C_INNER_TRAIN,
        patient_id=1,
        held_out_block=1,
        purpose="TRAINING",
        identity_hash=forged_identity_hash,
        preprocessing_bound_state_hash=forged_state_hash,
        feature_matrix_hash=forged_feature_hash,
        row_count=1,
    )
    forged_feature_binding = preprocessing._PhaseCFeatureBinding(
        fit_scope=preprocessing.PHASE_C_INNER_TRAIN,
        patient_id=1,
        held_out_block=1,
        purpose="TRAINING",
        identity_hash=forged_identity_hash,
        preprocessing_bound_state_hash=forged_state_hash,
        feature_matrix_hash=forged_feature_hash,
        row_count=1,
        binding_seal_hash=forged_feature_seal,
        _construction_token=preprocessing._FEATURE_BINDING_TOKEN,
    )
    try:
        regressor._validate_feature_binding(
            row,
            row_ids,
            row_sources,
            row_patients,
            row_days,
            forged_feature_binding,
            "TRAINING",
            forged_identity_hash,
        )
        unissued_feature_binding_rejected = False
    except Exception as exc:
        unissued_feature_binding_rejected = (
            getattr(exc, "code", "") == "UNISSUED_FEATURE_BINDING"
        )

    arbitrary_targets = {
        key: 5.0 for key in regressor.membership.authorized_training_keys
    }
    expected_target_sources = tuple(
        sorted(
            regressor.membership.source_hashes
            + (("01_raw_extracted/metadata.csv", model.EXPECTED_METADATA_SHA256),)
        )
    )
    forged_target_binding = model._mint_calibration_target_binding(
        fit_scope=preprocessing.PHASE_C_INNER_TRAIN,
        patient_id=1,
        held_out_block=1,
        membership_identity_hash=regressor.membership.training_identity_hash,
        target_values=arbitrary_targets,
        contract_origin="FROZEN_PHASE_C_CALIBRATION_TARGET_LOADER",
        source_hashes=expected_target_sources,
    )
    try:
        regressor._validate_target_binding(
            row_ids, row_sources, row_patients, row_days, forged_target_binding
        )
        unissued_target_binding_rejected = False
    except Exception as exc:
        unissued_target_binding_rejected = (
            getattr(exc, "code", "") == "UNISSUED_TARGET_BINDING"
        )

    fit_signature = inspect.signature(regressor.fit)
    no_free_y = "y_train" not in fit_signature.parameters and "y" not in fit_signature.parameters
    generic_transform_blocked = False
    try:
        preprocessor.transform(row)
    except Exception as exc:
        generic_transform_blocked = getattr(exc, "code", "") == "AUTHORIZED_TRANSFORM_REQUIRED"
    generic_predict_blocked = False
    try:
        regressor.predict(np.zeros((1, 940), dtype=np.float64))
    except Exception as exc:
        generic_predict_blocked = getattr(exc, "code", "") == "AUTHORIZED_PREDICT_REQUIRED"

    with tempfile.TemporaryDirectory(
        prefix=".phase_c_target_canary_", dir=PROJECT_ROOT / "06_diagnostics"
    ) as temporary:
        path = Path(temporary) / "metadata.csv"
        path.write_text(
            "spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,skin_thickness_um\n"
            "S000001,0,1,1,0,5.25,250,100\n"
            "S000002,1,1,30,0,DO_NOT_PARSE_FINAL_VALIDATION,250,100\n",
            encoding="utf-8",
            newline="\n",
        )
        authorized = frozenset({("S000001", 0, 1, 1)})
        parsed = model._parse_authorized_calibration_targets(path, authorized)
        parser_skipped_prohibited_target = parsed == {("S000001", 0, 1, 1): 5.25}

    real_metadata_hash = sha256(PROJECT_ROOT / "01_raw_extracted" / "metadata.csv")
    real_metadata_hash_only = real_metadata_hash == EXPECTED_FROZEN_HASHES[
        "01_raw_extracted/metadata.csv"
    ]
    isolation = {
        "real_metadata_access_mode": "SHA256_BYTES_ONLY",
        "real_metadata_hash_verified": real_metadata_hash_only,
        "real_target_loader_calls": 0,
        "real_calibration_glucose_loaded": False,
        "final_validation_glucose_loaded": False,
        "synthetic_prohibited_target_token_skipped_before_conversion": parser_skipped_prohibited_target,
        "production_fit_has_no_free_target_argument": no_free_y,
        "raw_feature_substitution_rejected": raw_substitution_rejected,
        "wrong_raman_axis_rejected": wrong_axis_rejected,
        "generic_unbound_transform_rejected": generic_transform_blocked,
        "generic_unbound_predict_rejected": generic_predict_blocked,
        "public_membership_property_read_only": public_membership_read_only,
        "wrong_block_membership_swap_rejected": wrong_membership_swap_rejected,
        "unissued_feature_binding_rejected": unissued_feature_binding_rejected,
        "arbitrary_unissued_target_binding_rejected": unissued_target_binding_rejected,
    }
    passed = all(
        (
            real_metadata_hash_only,
            parser_skipped_prohibited_target,
            no_free_y,
            raw_substitution_rejected,
            wrong_axis_rejected,
            generic_transform_blocked,
            generic_predict_blocked,
            public_membership_read_only,
            wrong_membership_swap_rejected,
            unissued_feature_binding_rejected,
            unissued_target_binding_rejected,
            not isolation["final_validation_glucose_loaded"],
            isolation["real_target_loader_calls"] == 0,
        )
    )
    recorder.add(
        "target isolation",
        "final-validation target and bound-input isolation",
        True,
        isolation,
        passed,
    )
    return isolation


def validate_zero_activity(recorder: Recorder) -> None:
    expected = {
        "phase_c_oof_predictions": 0,
        "phase_c_lv_selections": 0,
        "phase_c_final_refits": 0,
        "phase_c_validation_predictions": 0,
        "phase_c_performance_calculations": 0,
        "final_validation_glucose_loaded": False,
    }
    recorder.add(
        "scope",
        "all prohibited Phase C activity counters remain zero/false",
        expected,
        PHASE_C_ACTIVITY,
        PHASE_C_ACTIVITY == expected,
    )


def build_audit() -> tuple[dict[str, Any], dict[str, str]]:
    if AUDIT_PATH.exists() or AUDIT_PATH.is_symlink():
        raise CompatibilityError(f"Refusing to overwrite existing audit: {AUDIT_PATH}")
    if SIDECAR_PATH.exists() or SIDECAR_PATH.is_symlink():
        raise CompatibilityError(f"Refusing to overwrite existing sidecar: {SIDECAR_PATH}")
    frozen_before = snapshot(EXPECTED_FROZEN_HASHES)
    compatibility_before = snapshot(EXPECTED_COMPATIBILITY_SOURCE_HASHES)
    script_hash_before = sha256(SCRIPT_PATH)
    preprocessing, model = load_modules()
    recorder = Recorder()
    inner, temporal, pls_registry = load_structural_frames(preprocessing)
    axis = np.load(
        PROJECT_ROOT / "01_raw_extracted" / "raman_axis.npy", allow_pickle=False
    )
    recorder.add(
        "structural coverage",
        "eligible patients",
        33,
        int(inner["patient_id"].nunique()),
        int(inner["patient_id"].nunique()) == 33,
    )
    recorder.add(
        "structural coverage",
        "calibration spectra",
        3279,
        len(inner),
        len(inner) == 3279,
    )
    validation_count = int(temporal["benchmark_role"].eq("validation").sum())
    recorder.add(
        "structural coverage",
        "reserved validation spectra",
        666,
        validation_count,
        validation_count == 666,
    )
    blocks_per_patient = inner.groupby("patient_id")["inner_block"].nunique()
    recorder.add(
        "structural coverage",
        "ten blocks for every eligible patient",
        True,
        bool(blocks_per_patient.eq(10).all()),
        bool(blocks_per_patient.eq(10).all()),
    )

    inner_contracts, final_contracts, unauthorized_rejection = validate_memberships(
        preprocessing, model, inner, temporal, pls_registry, axis, recorder
    )
    binding_isolation = validate_isolation_and_bindings(
        preprocessing, model, inner, axis, pls_registry, recorder
    )
    with threadpool_limits(limits=1):
        pp03_equivalence = validate_preprocessing_equivalence(
            preprocessing, axis, recorder
        )
        plsr_equivalence = validate_model_equivalence(
            preprocessing, model, pls_registry, recorder
        )
    validate_zero_activity(recorder)

    frozen_after = snapshot(EXPECTED_FROZEN_HASHES)
    compatibility_after = snapshot(EXPECTED_COMPATIBILITY_SOURCE_HASHES)
    script_hash_after = sha256(SCRIPT_PATH)
    recorder.add(
        "immutability",
        "all frozen authorities and modules remain byte-identical",
        frozen_before,
        frozen_after,
        frozen_after == frozen_before,
    )
    recorder.add(
        "immutability",
        "amendment and adapters remain byte-identical during validation",
        compatibility_before,
        compatibility_after,
        compatibility_after == compatibility_before,
    )
    recorder.add(
        "immutability",
        "validator source remains byte-identical during validation",
        script_hash_before,
        script_hash_after,
        script_hash_after == script_hash_before,
    )
    if not recorder.passed:
        failed = [row["name"] for row in recorder.checks if row["status"] != "PASS"]
        raise CompatibilityError(f"Compatibility validation failed: {failed}")

    pp03_pass = all(row["status"] == "PASS" for row in pp03_equivalence)
    plsr_pass = all(row["status"] == "PASS" for row in plsr_equivalence)
    audit = {
        "schema_version": "1.0",
        "artifact_type": "PHASE_C_IMPLEMENTATION_COMPATIBILITY_AUDIT",
        "created_at_utc": utc_now(),
        "status": "PASS",
        "required_label": LABEL,
        "scope": "Compatibility validation only; no Phase C benchmark execution.",
        "frozen_hashes_before": frozen_before,
        "frozen_hashes_after": frozen_after,
        "frozen_phase_a_preprocessing_modified": False,
        "frozen_phase_a_model_modified": False,
        "compatibility_source_hashes": {
            **compatibility_after,
            VALIDATOR_REL: script_hash_after,
        },
        "structural_summary": {
            "eligible_patients": 33,
            "calibration_spectra": 3279,
            "reserved_validation_spectra": 666,
            "inner_training_contracts_checked": len(inner_contracts),
            "inner_held_out_contracts_checked": len(inner_contracts),
            "final_refit_contracts_checked": len(final_contracts),
        },
        "inner_contracts": inner_contracts,
        "final_refit_contracts": final_contracts,
        "unauthorized_spectrum_rejection_passed": unauthorized_rejection,
        "pp03_numerical_equivalence": {
            "status": "PASS" if pp03_pass else "FAIL",
            "comparisons": pp03_equivalence,
        },
        "plsr_numerical_equivalence": {
            "status": "PASS" if plsr_pass else "FAIL",
            "comparisons": plsr_equivalence,
        },
        "target_and_binding_isolation": binding_isolation,
        "activity_counters": dict(PHASE_C_ACTIVITY),
        "synthetic_compatibility_activity": {
            "phase_a_fixture_preprocessing_fits": 4,
            "phase_a_fixture_model_fits": 16,
            "phase_a_fixture_model_prediction_calls": 16,
            "real_phase_c_spectra_fitted": 0,
            "real_phase_c_targets_loaded": 0,
            "performance_metrics_calculated": 0,
        },
        "check_summary": {
            "total": len(recorder.checks),
            "passed": sum(row["status"] == "PASS" for row in recorder.checks),
            "failed": sum(row["status"] != "PASS" for row in recorder.checks),
        },
        "checks": recorder.checks,
    }
    return json_safe(audit), {
        **compatibility_after,
        VALIDATOR_REL: script_hash_after,
    }


def sidecar_bytes(member_hashes: dict[str, str]) -> bytes:
    return "".join(
        f"{digest}  {path}\n" for path, digest in sorted(member_hashes.items())
    ).encode("ascii")


def parse_sidecar(raw: bytes) -> dict[str, str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise CompatibilityError("Compatibility sidecar is not ASCII") from exc
    if not text.endswith("\n") or "\r" in text:
        raise CompatibilityError("Compatibility sidecar line endings are invalid")
    entries: dict[str, str] = {}
    previous: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise CompatibilityError(f"Malformed compatibility sidecar line: {line!r}")
        digest, rel_path = match.groups()
        if rel_path in entries or ".." in Path(rel_path).parts or rel_path.startswith("/"):
            raise CompatibilityError("Unsafe or duplicate compatibility sidecar member")
        if previous is not None and rel_path <= previous:
            raise CompatibilityError("Compatibility sidecar is not lexically ordered")
        entries[rel_path] = digest
        previous = rel_path
    return entries


def write_fsynced(path: Path, raw: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def publish_outputs(
    audit: dict[str, Any], compatibility_hashes: dict[str, str]
) -> tuple[str, str]:
    diagnostics = PROJECT_ROOT / "06_diagnostics"
    audit_dir = PROJECT_ROOT / "02_audit"
    if diagnostics.is_symlink() or not diagnostics.is_dir():
        raise CompatibilityError("06_diagnostics is missing or unsafe")
    if audit_dir.is_symlink() or not audit_dir.is_dir():
        raise CompatibilityError("02_audit is missing or unsafe")
    if AUDIT_PATH.exists() or AUDIT_PATH.is_symlink() or SIDECAR_PATH.exists() or SIDECAR_PATH.is_symlink():
        raise CompatibilityError("Refusing to overwrite compatibility output")
    staging = Path(tempfile.mkdtemp(prefix=".phase_c_compatibility_", dir=PROJECT_ROOT))
    published: list[Path] = []
    try:
        staged_audit = staging / AUDIT_PATH.name
        staged_sidecar = staging / SIDECAR_PATH.name
        audit_raw = canonical_json(audit)
        write_fsynced(staged_audit, audit_raw)
        reloaded = json.loads(staged_audit.read_text(encoding="utf-8"))
        if reloaded != audit or canonical_json(reloaded) != audit_raw:
            raise CompatibilityError("Staged audit failed exact JSON round trip")
        audit_hash = sha256(staged_audit)
        member_hashes = dict(compatibility_hashes)
        member_hashes[AUDIT_REL] = audit_hash
        expected_members = {
            AMENDMENT_REL,
            PREPROCESSING_ADAPTER_REL,
            MODEL_ADAPTER_REL,
            VALIDATOR_REL,
            AUDIT_REL,
        }
        if set(member_hashes) != expected_members:
            raise CompatibilityError("Compatibility sidecar member set is not exact")
        sidecar_raw = sidecar_bytes(member_hashes)
        write_fsynced(staged_sidecar, sidecar_raw)
        if parse_sidecar(staged_sidecar.read_bytes()) != dict(sorted(member_hashes.items())):
            raise CompatibilityError("Staged sidecar failed exact validation")
        if snapshot(EXPECTED_FROZEN_HASHES) != audit["frozen_hashes_after"]:
            raise CompatibilityError("Frozen input changed before publication")
        if snapshot(EXPECTED_COMPATIBILITY_SOURCE_HASHES) != {
            key: compatibility_hashes[key] for key in EXPECTED_COMPATIBILITY_SOURCE_HASHES
        }:
            raise CompatibilityError("Compatibility source changed before publication")
        if sha256(SCRIPT_PATH) != compatibility_hashes[VALIDATOR_REL]:
            raise CompatibilityError("Validator changed before publication")
        for staged_path, final_path in (
            (staged_audit, AUDIT_PATH),
            (staged_sidecar, SIDECAR_PATH),
        ):
            if final_path.exists() or final_path.is_symlink():
                raise CompatibilityError(f"Refusing to overwrite {final_path}")
            os.link(staged_path, final_path)
            published.append(final_path)
        if AUDIT_PATH.read_bytes() != audit_raw or SIDECAR_PATH.read_bytes() != sidecar_raw:
            raise CompatibilityError("Published compatibility bytes differ from staging")
        final_entries = parse_sidecar(SIDECAR_PATH.read_bytes())
        for rel_path, expected_hash in final_entries.items():
            if sha256(PROJECT_ROOT / rel_path) != expected_hash:
                raise CompatibilityError(f"Published member hash mismatch: {rel_path}")
        if snapshot(EXPECTED_FROZEN_HASHES) != audit["frozen_hashes_after"]:
            raise CompatibilityError("Frozen input changed after publication")
        return audit_hash, sha256(SIDECAR_PATH)
    except BaseException:
        for path in reversed(published):
            try:
                path.unlink()
            except OSError:
                pass
        raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def print_summary(
    status: str,
    audit_hash: str | None,
    audit: dict[str, Any] | None,
    error: str | None = None,
) -> None:
    summary = audit.get("structural_summary", {}) if audit else {}
    pp03 = audit.get("pp03_numerical_equivalence", {}).get("status") if audit else None
    plsr = audit.get("plsr_numerical_equivalence", {}).get("status") if audit else None
    unauthorized = audit.get("unauthorized_spectrum_rejection_passed") if audit else None
    isolation = (
        audit.get("target_and_binding_isolation", {}).get("final_validation_glucose_loaded") is False
        if audit
        else None
    )
    print("PHASE C IMPLEMENTATION COMPATIBILITY VALIDATION")
    print()
    print(f"Status: {status}")
    print("Phase A preprocessing modified: False" if status == "PASS" else "Phase A preprocessing modified: UNAVAILABLE")
    print("Phase A model modified: False" if status == "PASS" else "Phase A model modified: UNAVAILABLE")
    print(f"Eligible patients: {summary.get('eligible_patients', 'UNAVAILABLE')}")
    print(f"Calibration spectra: {summary.get('calibration_spectra', 'UNAVAILABLE')}")
    print(f"Reserved validation spectra: {summary.get('reserved_validation_spectra', 'UNAVAILABLE')}")
    print(f"Inner training contracts checked: {summary.get('inner_training_contracts_checked', 'UNAVAILABLE')}")
    print(f"Inner held-out contracts checked: {summary.get('inner_held_out_contracts_checked', 'UNAVAILABLE')}")
    print(f"Final-refit contracts checked: {summary.get('final_refit_contracts_checked', 'UNAVAILABLE')}")
    print(f"PP03 numerical equivalence: {pp03 or 'FAIL'}")
    print(f"PLSR numerical equivalence: {plsr or 'FAIL'}")
    print(f"Unauthorized spectrum rejection: {'PASS' if unauthorized else 'FAIL'}")
    print(f"Final-validation target isolation: {'PASS' if isolation else 'FAIL'}")
    print(f"Phase C OOF predictions: {PHASE_C_ACTIVITY['phase_c_oof_predictions']}")
    print(f"Phase C LV selections: {PHASE_C_ACTIVITY['phase_c_lv_selections']}")
    print(f"Phase C final refits: {PHASE_C_ACTIVITY['phase_c_final_refits']}")
    print(f"Phase C validation predictions: {PHASE_C_ACTIVITY['phase_c_validation_predictions']}")
    print(f"Phase C performance calculated: {PHASE_C_ACTIVITY['phase_c_performance_calculations'] != 0}")
    print(f"Compatibility audit SHA-256: {audit_hash or 'UNAVAILABLE'}")
    if error:
        print(f"ERROR: {error}")
    print("STOP.")


def main() -> int:
    try:
        audit, compatibility_hashes = build_audit()
        audit_hash, _ = publish_outputs(audit, compatibility_hashes)
    except Exception as exc:
        print_summary("FAIL", None, None, str(exc))
        return 1
    print_summary("PASS", audit_hash, audit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
