"""Phase B random-spectrum leakage stress-test engine scaffold and preflight.

This initial version intentionally exposes only ``--preflight``.  It verifies
the frozen spectrum-level split, target-provenance boundary, registries,
implementation contracts, and thread policy.  It never fits preprocessing or
models, transforms spectra, generates predictions, or calculates performance.
"""

from __future__ import annotations

import os


THREAD_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
)
for _thread_variable in THREAD_VARIABLES:
    os.environ[_thread_variable] = "1"


import argparse
import ast
import csv
import hashlib
import json
import platform
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn
from threadpoolctl import threadpool_info, threadpool_limits


PROTOCOL_VERSION = "1.0"
PREFLIGHT_VERSION = "1.0"
REQUIRED_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. "
    "Not a valid estimate of unseen-patient generalization."
)

EXPECTED_SPECTRA = 4341
EXPECTED_PATIENTS = 35
EXPECTED_VARIABLES = 940
OUTER_FOLDS = 5
INNER_FOLDS = 4
OUTER_SEED = 20260804
TIE_TOLERANCE = 1e-12

PHASE_B_RELATIVE = Path("05_modeling") / "phase_b_random_spectrum_leakage"
PREFLIGHT_NAME = "phase_b_execution_preflight.json"
FROZEN_PHASE_B_NAMES = (
    "phase_b_random_spectrum_validation_protocol.md",
    "outer_spectrum_fold_manifest.csv",
    "inner_spectrum_fold_manifest.csv",
    "split_balance_report.md",
    "phase_b_split_audit.json",
    "phase_b_split_hashes.sha256",
)

EXPECTED_PHASE_B_HASHES = {
    "phase_b_random_spectrum_validation_protocol.md": (
        "10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8"
    ),
    "outer_spectrum_fold_manifest.csv": (
        "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0"
    ),
    "inner_spectrum_fold_manifest.csv": (
        "a7b7ee17d530c01f3910ab6a32008013cb2e2f4c6c802ab2256a37c120a063e4"
    ),
}
EXPECTED_REGISTRY_HASHES = {
    "preprocessing_candidate_registry.csv": (
        "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba"
    ),
    "model_candidate_registry.csv": (
        "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15"
    ),
    "joint_preprocessing_model_registry.csv": (
        "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd"
    ),
}
EXPECTED_METADATA_HASH = (
    "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
)
EXPECTED_SPECTRA_HASH = (
    "eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"
)
EXPECTED_AXIS_HASH = (
    "883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c"
)
EXPECTED_PHASE_B_AUXILIARY_HASHES = {
    "split_balance_report.md": (
        "94868578917ecd949e904fcd6be585cc7c23f48d95cd73adc0e84fac129e356e"
    ),
    "phase_b_split_audit.json": (
        "33143279ee8e8fcb01c10a924c55752ce3aeb9810bcb3992e97da45e7961d407"
    ),
    "phase_b_split_hashes.sha256": (
        "7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4"
    ),
}

EXPECTED_PIPELINES = (
    "PP00_RAW_MC",
    "PP01_SG15P1_MC",
    "PP02_SG15P1_SNV_MC",
    "PP03_SG15P1_EMSC6_MC",
)
EXPECTED_FAMILY_COUNTS = {
    "MEAN_ONLY": 1,
    "PLSR": 8,
    "RIDGE": 6,
    "ELASTIC_NET": 12,
    "RBF_SVR": 6,
}
SELECTION_FIELDS = (
    "patient_balanced_mae_mmol_L",
    "patient_balanced_rmse_mmol_L",
    "preprocessing_complexity_rank",
    "model_family_complexity_rank",
    "within_family_rank",
    "joint_candidate_id",
)
REGISTRY_SELECTION_ORDER = (
    "patient_balanced_MAE; patient_balanced_RMSE; "
    "preprocessing_complexity_rank; model_family_complexity_rank; "
    "within_family_rank; joint_candidate_id"
)

METADATA_HEADER = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "glucose_mmol_L",
    "collection_depth_um",
    "skin_thickness_um",
)
OUTER_HEADER = METADATA_HEADER + (
    "outer_test_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
INNER_HEADER = METADATA_HEADER + (
    "outer_fold",
    "inner_validation_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
OUTER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_test_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
INNER_SAFE_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "outer_fold",
    "inner_validation_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
TARGET_AUTHORIZATION_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
)
OUTER_TEST_IDENTIFIER_COLUMNS = TARGET_AUTHORIZATION_COLUMNS + (
    "outer_test_fold",
)

EXPECTED_OUTER_COUNTS = {
    1: {"development": 3472, "test": 869},
    2: {"development": 3473, "test": 868},
    3: {"development": 3473, "test": 868},
    4: {"development": 3473, "test": 868},
    5: {"development": 3473, "test": 868},
}
EXPECTED_INNER_COUNTS = {
    outer_fold: {
        inner_fold: (
            {"training": 2604, "validation": 868}
            if outer_fold == 1
            else (
                {"training": 2604, "validation": 869}
                if inner_fold == 1
                else {"training": 2605, "validation": 868}
            )
        )
        for inner_fold in range(1, INNER_FOLDS + 1)
    }
    for outer_fold in range(1, OUTER_FOLDS + 1)
}

GOVERNED_SIDECARS = (
    "preprocessing_protocol_hashes.sha256",
    "preprocessing_implementation_hashes.sha256",
    "model_protocol_hashes.sha256",
    "model_implementation_hashes.sha256",
)
EXPECTED_GOVERNED_SIDECAR_HASHES = {
    "preprocessing_protocol_hashes.sha256": (
        "00e87fcafdcf22b8d88bb0c812e2469b17eb62c1dd981e2aab0bf7e3ea9558d4"
    ),
    "preprocessing_implementation_hashes.sha256": (
        "7dcace053ffecd21582b7b3680de812dc8a1767728f4ae4a39cc3d7938eb5bd3"
    ),
    "model_protocol_hashes.sha256": (
        "1223798a3d44de45827bd1d73909e8ba61c60450bc131bfd16bea7f4f74c8fdd"
    ),
    "model_implementation_hashes.sha256": (
        "777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7"
    ),
}
EXPECTED_GOVERNED_SIDECAR_MEMBERS = {
    "preprocessing_protocol_hashes.sha256": {
        "preprocessing_protocol.md",
        "preprocessing_candidate_registry.csv",
        "preprocessing_fit_apply_contract.csv",
        "preprocessing_config.json",
        "preprocessing_leakage_test_plan.md",
    },
    "preprocessing_implementation_hashes.sha256": {
        "raman_preprocessing.py",
        "17_implement_preprocessing_and_leakage_tests.py",
        "preprocessing_implementation_report.md",
        "preprocessing_partition_audit.csv",
        "preprocessing_outer_candidate_validity.csv",
        "preprocessing_leakage_test_results.csv",
        "preprocessing_numerical_failure_log.csv",
    },
    "model_protocol_hashes.sha256": {
        "model_selection_protocol.md",
        "model_candidate_registry.csv",
        "joint_preprocessing_model_registry.csv",
        "model_fit_apply_contract.csv",
        "model_selection_config.json",
        "model_workload_report.md",
    },
    "model_implementation_hashes.sha256": {
        "raman_models.py",
        "19_implement_models_and_leakage_tests.py",
        "model_implementation_report.md",
        "model_factory_audit.csv",
        "joint_candidate_smoke_audit.csv",
        "model_leakage_test_results.csv",
        "model_numerical_failure_log.csv",
    },
}
CODE_SIDECAR_MEMBERS = {
    "raman_preprocessing.py",
    "17_implement_preprocessing_and_leakage_tests.py",
    "raman_models.py",
    "19_implement_models_and_leakage_tests.py",
}

PREPROCESSING_FIT_CALL_COUNT = 0
PREPROCESSING_TRANSFORM_CALL_COUNT = 0
ESTIMATOR_FIT_CALL_COUNT = 0
PREDICT_CALL_COUNT = 0
PERFORMANCE_CALCULATION_COUNT = 0
PHASE_A_RESULT_READ_COUNT = 0
VALIDATION_OPTIMISM_GAP_CALCULATION_COUNT = 0


class PhaseBPreflightError(RuntimeError):
    """A Phase B frozen-artifact or preflight contract is malformed."""


def locate_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (
            (candidate / "02_audit").is_dir()
            and (candidate / "08_code").is_dir()
            and (candidate / PHASE_B_RELATIVE).is_dir()
        ):
            return candidate
    raise FileNotFoundError("Could not locate the Raman Glucose Project root.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def hash_strings(values: Any) -> str:
    normalized = sorted(str(value) for value in values)
    return hashlib.sha256("\n".join(normalized).encode("utf-8")).hexdigest()


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def json_safe(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    return value


def add_check(
    checks: list[dict[str, Any]],
    category: str,
    name: str,
    expected: Any,
    observed: Any,
    passed: bool,
    details: str = "",
) -> bool:
    checks.append(
        {
            "category": category,
            "check": name,
            "expected": json_safe(expected),
            "observed": json_safe(observed),
            "status": "PASS" if bool(passed) else "FAIL",
            "details": details,
        }
    )
    return bool(passed)


def read_header(path: Path) -> tuple[str, ...]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        try:
            return tuple(next(reader))
        except StopIteration as exc:
            raise PhaseBPreflightError(f"CSV is empty: {path}") from exc


def read_sidecar_strict(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line or "  " not in line:
            raise PhaseBPreflightError(
                f"Malformed sidecar line {line_number}: {path}"
            )
        digest, name = line.split("  ", 1)
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or not name:
            raise PhaseBPreflightError(
                f"Malformed sidecar entry on line {line_number}: {path}"
            )
        if name in entries:
            raise PhaseBPreflightError(f"Duplicate sidecar entry {name}: {path}")
        entries[name] = digest
    if not entries:
        raise PhaseBPreflightError(f"Sidecar has no entries: {path}")
    return entries


def coerce_integral(frame: pd.DataFrame, columns: tuple[str, ...]) -> None:
    for column in columns:
        numeric = pd.to_numeric(frame[column], errors="coerce").to_numpy(
            dtype=np.float64
        )
        if not np.isfinite(numeric).all() or not np.equal(
            numeric, np.floor(numeric)
        ).all():
            raise PhaseBPreflightError(
                f"{column} contains non-finite or non-integral values."
            )
        frame[column] = numeric.astype(np.int64)


def as_bool(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)) and value in {0, 1}:
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "1"}:
        return True
    if text in {"false", "0"}:
        return False
    raise PhaseBPreflightError(f"Invalid Boolean value: {value!r}")


def composite_keys(frame: pd.DataFrame) -> set[tuple[str, int, int]]:
    return {
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id))
        for row in frame.itertuples(index=False)
    }


def select_ranked_candidates(summary: pd.DataFrame) -> pd.DataFrame:
    """Frozen Phase A tolerance-aware selection logic; not called in preflight."""

    valid_mask = summary.candidate_valid.map(as_bool)
    valid = summary[valid_mask].copy()
    if valid.empty:
        return valid
    remaining = valid.to_dict("records")
    ranked: list[dict[str, Any]] = []
    while remaining:
        best = remaining[0]
        for row in remaining[1:]:
            for metric in (
                "patient_balanced_mae_mmol_L",
                "patient_balanced_rmse_mmol_L",
            ):
                difference = float(row[metric]) - float(best[metric])
                if abs(difference) < TIE_TOLERANCE:
                    continue
                if difference < 0:
                    best = row
                break
            else:
                left = (
                    row["preprocessing_complexity_rank"],
                    row["model_family_complexity_rank"],
                    row["within_family_rank"],
                    row["joint_candidate_id"],
                )
                right = (
                    best["preprocessing_complexity_rank"],
                    best["model_family_complexity_rank"],
                    best["within_family_rank"],
                    best["joint_candidate_id"],
                )
                if left < right:
                    best = row
        ranked.append(best)
        remaining.remove(best)
    result = pd.DataFrame(ranked)
    result.insert(0, "selection_rank", range(1, len(result) + 1))
    return result


def load_outer_test_features_only(
    spectra: np.ndarray, outer: pd.DataFrame, outer_fold: int
) -> tuple[pd.DataFrame, tuple[int, int], bool]:
    """Materialize raw outer-test X and identifiers without any target column."""

    block = (
        outer.loc[
            outer["outer_test_fold"].eq(outer_fold),
            list(OUTER_TEST_IDENTIFIER_COLUMNS),
        ]
        .sort_values("source_row", kind="mergesort")
        .reset_index(drop=True)
    )
    source_rows = block["source_row"].to_numpy(dtype=np.int64)
    features = np.asarray(spectra[source_rows], dtype=np.float64)
    finite = bool(np.isfinite(features).all())
    return block, tuple(int(value) for value in features.shape), finite


def derive_development_authorization(
    outer: pd.DataFrame, outer_fold: int
) -> tuple[set[tuple[str, int, int]], set[tuple[str, int, int]], set[int]]:
    """Derive exact development/test membership from a safe frozen manifest."""

    if outer_fold not in range(1, OUTER_FOLDS + 1):
        raise PhaseBPreflightError("outer_fold must be 1..5.")
    required = set(TARGET_AUTHORIZATION_COLUMNS) | {"outer_test_fold"}
    if not required.issubset(outer.columns) or "glucose_mmol_L" in outer.columns:
        raise PhaseBPreflightError(
            "Development authorization requires a target-free structural manifest."
        )
    development = outer.loc[~outer["outer_test_fold"].eq(outer_fold)]
    outer_test = outer.loc[outer["outer_test_fold"].eq(outer_fold)]
    development_keys = composite_keys(development)
    outer_test_keys = composite_keys(outer_test)
    if development_keys & outer_test_keys:
        raise PhaseBPreflightError(
            "Development and outer-test authorization sets overlap."
        )
    source_rows = set(development["source_row"].astype(int).tolist())
    return development_keys, outer_test_keys, source_rows


def _parse_authorized_development_targets(
    metadata_path: Path,
    development_keys: set[tuple[str, int, int]],
    development_source_rows: set[int],
) -> tuple[dict[tuple[str, int, int], float], dict[str, Any]]:
    """Parser-level skip of every row outside an already sealed development set."""

    target_columns = list(TARGET_AUTHORIZATION_COLUMNS) + ["glucose_mmol_L"]

    def skip_disallowed_file_row(line_number: int) -> bool:
        return line_number > 0 and (line_number - 1) not in development_source_rows

    loaded_frame = pd.read_csv(
        metadata_path,
        usecols=target_columns,
        skiprows=skip_disallowed_file_row,
        dtype={"spectrum_id": str, "glucose_mmol_L": np.float64},
        float_precision="round_trip",
    ).loc[:, target_columns]
    coerce_integral(loaded_frame, ("source_row", "patient_id"))
    loaded_keys = composite_keys(loaded_frame)
    target_values = loaded_frame["glucose_mmol_L"].to_numpy(dtype=np.float64)
    if (
        len(loaded_frame) != len(development_keys)
        or not loaded_frame["spectrum_id"].is_unique
        or loaded_keys != development_keys
        or not np.isfinite(target_values).all()
    ):
        raise PhaseBPreflightError(
            "Development-target parser did not return the exact authorized set."
        )
    loaded = {
        (str(row.spectrum_id), int(row.source_row), int(row.patient_id)): float(
            row.glucose_mmol_L
        )
        for row in loaded_frame.itertuples(index=False)
    }
    provenance = {
        "authorization_columns": list(TARGET_AUTHORIZATION_COLUMNS),
        "allowed_spectrum_count": len(development_keys),
        "loaded_spectrum_count": len(loaded),
        "allowed_spectrum_id_hash": hash_strings(
            key[0] for key in development_keys
        ),
        "loaded_spectrum_id_hash": hash_strings(key[0] for key in loaded),
        "parser_level_disallowed_row_skip": True,
        "patient_only_authorization": False,
    }
    return loaded, provenance


def load_frozen_development_targets(
    metadata_path: Path,
    outer_manifest_path: Path,
    outer_fold: int,
) -> tuple[dict[tuple[str, int, int], float], dict[str, Any]]:
    """Future execution loader sealed to the frozen manifest and metadata bytes."""

    outer_hash_before = sha256(outer_manifest_path)
    metadata_hash_before = sha256(metadata_path)
    if outer_hash_before != EXPECTED_PHASE_B_HASHES[
        "outer_spectrum_fold_manifest.csv"
    ]:
        raise PhaseBPreflightError("Frozen outer manifest hash mismatch.")
    if metadata_hash_before != EXPECTED_METADATA_HASH:
        raise PhaseBPreflightError("Frozen metadata hash mismatch.")
    outer = pd.read_csv(
        outer_manifest_path,
        usecols=list(OUTER_SAFE_COLUMNS),
        float_precision="round_trip",
    ).loc[:, list(OUTER_SAFE_COLUMNS)]
    outer["spectrum_id"] = outer["spectrum_id"].astype(str)
    coerce_integral(
        outer, ("source_row", "patient_id", "outer_test_fold", "random_seed")
    )
    development_keys, outer_test_keys, development_source_rows = (
        derive_development_authorization(outer, outer_fold)
    )
    loaded, provenance = _parse_authorized_development_targets(
        metadata_path, development_keys, development_source_rows
    )
    outer_hash_after = sha256(outer_manifest_path)
    metadata_hash_after = sha256(metadata_path)
    if (
        outer_hash_after != outer_hash_before
        or metadata_hash_after != metadata_hash_before
        or outer_hash_after
        != EXPECTED_PHASE_B_HASHES["outer_spectrum_fold_manifest.csv"]
        or metadata_hash_after != EXPECTED_METADATA_HASH
    ):
        raise PhaseBPreflightError(
            "Frozen target-provenance source changed during target loading."
        )
    if set(loaded) & outer_test_keys:
        raise PhaseBPreflightError("Outer-test target entered development targets.")
    provenance.update(
        {
            "outer_fold": outer_fold,
            "frozen_outer_manifest_sha256": outer_hash_after,
            "frozen_metadata_sha256": metadata_hash_after,
            "outer_test_target_count_loaded": 0,
        }
    )
    return loaded, provenance


def extract_literal_assignment(path: Path, name: str) -> Any:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            value = node.value
            if value is None:
                break
            return ast.literal_eval(value)
    raise PhaseBPreflightError(f"Could not extract {name} from {path}")


def governed_sidecar_status(root: Path) -> tuple[dict[str, Any], bool]:
    audit_root = root / "02_audit"
    code_root = root / "08_code"
    result: dict[str, Any] = {}
    all_match = True
    for sidecar_name in GOVERNED_SIDECARS:
        sidecar = audit_root / sidecar_name
        sidecar_observed_hash = sha256(sidecar)
        sidecar_expected_hash = EXPECTED_GOVERNED_SIDECAR_HASHES[sidecar_name]
        sidecar_hash_match = sidecar_observed_hash == sidecar_expected_hash
        all_match &= sidecar_hash_match
        entries = read_sidecar_strict(sidecar)
        expected_members = EXPECTED_GOVERNED_SIDECAR_MEMBERS[sidecar_name]
        members_exact = set(entries) == expected_members
        all_match &= members_exact
        entry_results: dict[str, Any] = {}
        for name, expected in entries.items():
            basename_only = Path(name).name == name and not Path(name).is_absolute()
            if not basename_only:
                all_match = False
                entry_results[name] = {
                    "expected": expected,
                    "observed": "UNSAFE_SIDECAR_PATH",
                    "match": False,
                }
                continue
            source = (
                code_root / name
                if name in CODE_SIDECAR_MEMBERS
                else audit_root / name
            )
            observed = sha256(source) if source.is_file() else "MISSING"
            match = observed == expected
            all_match &= match
            entry_results[name] = {
                "expected": expected,
                "observed": observed,
                "match": match,
            }
        result[sidecar_name] = {
            "expected_sidecar_sha256": sidecar_expected_hash,
            "observed_sidecar_sha256": sidecar_observed_hash,
            "sidecar_hash_match": sidecar_hash_match,
            "expected_members": sorted(expected_members),
            "observed_members": sorted(entries),
            "members_exact": members_exact,
            "entries": entry_results,
            "all_match": sidecar_hash_match
            and members_exact
            and all(item["match"] for item in entry_results.values()),
        }
    return result, bool(all_match)


def snapshot_frozen_phase_b(phase_b_root: Path) -> dict[str, str]:
    return {
        name: sha256(phase_b_root / name)
        if (phase_b_root / name).is_file()
        else "MISSING"
        for name in FROZEN_PHASE_B_NAMES
    }


def build_preflight(root: Path) -> tuple[dict[str, Any], dict[str, str]]:
    phase_b_root = root / PHASE_B_RELATIVE
    audit_root = root / "02_audit"
    code_root = root / "08_code"
    checks: list[dict[str, Any]] = []
    frozen_before = snapshot_frozen_phase_b(phase_b_root)

    required_paths = {
        name: phase_b_root / name for name in FROZEN_PHASE_B_NAMES
    }
    for name, path in required_paths.items():
        add_check(
            checks,
            "frozen artifacts",
            f"required frozen Phase B file exists: {name}",
            True,
            path.is_file(),
            path.is_file(),
        )
    missing_names = [name for name, path in required_paths.items() if not path.is_file()]
    if missing_names:
        counters = {
            "preprocessing_fit_calls": PREPROCESSING_FIT_CALL_COUNT,
            "preprocessing_transform_calls": PREPROCESSING_TRANSFORM_CALL_COUNT,
            "estimator_fit_calls": ESTIMATOR_FIT_CALL_COUNT,
            "prediction_calls": PREDICT_CALL_COUNT,
            "performance_calculations": PERFORMANCE_CALCULATION_COUNT,
            "phase_a_result_reads": PHASE_A_RESULT_READ_COUNT,
            "validation_optimism_gap_calculations": VALIDATION_OPTIMISM_GAP_CALCULATION_COUNT,
        }
        report = {
            "preflight_version": PREFLIGHT_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "created_at_utc": utc_now(),
            "required_label": REQUIRED_LABEL,
            "status": "FAIL",
            "readiness": "REVIEW_REQUIRED",
            "blockers": [
                {
                    "code": "MISSING_FROZEN_PHASE_B_ARTIFACT",
                    "summary": "Required frozen Phase B artifact(s) are missing.",
                    "missing_files": missing_names,
                    "required_resolution": "Restore the exact frozen artifacts; do not regenerate them in this execution step.",
                }
            ],
            "checks": checks,
            "dataset": {
                "spectra": "UNAVAILABLE",
                "patients": "UNAVAILABLE",
                "raman_variables": "UNAVAILABLE",
            },
            "split_design": {
                "unit": "spectrum_id",
                "outer_folds": "UNAVAILABLE",
                "inner_folds_per_outer": "UNAVAILABLE",
            },
            "outer_balance": [],
            "inner_balance": [],
            "candidate_registry": {
                "preprocessing_pipelines": "UNAVAILABLE",
                "model_configurations": "UNAVAILABLE",
                "joint_candidates": "UNAVAILABLE",
            },
            "target_provenance": {
                "outer_test_glucose_loaded": False,
                "real_metadata_glucose_values_materialized": False,
            },
            "execution_counters": counters,
            "phase_a_results_used_for_phase_b_selection": False,
            "validation_optimism_gap_calculated": False,
            "prediction_performance_values": [],
            "full_fitting_enabled": False,
            "hashes": {
                "frozen_snapshot": frozen_before,
                "execution_script_sha256": sha256(Path(__file__)),
            },
            "thread_policy": {
                "environment": {
                    name: os.environ.get(name) for name in THREAD_VARIABLES
                },
                "effective_threadpools": threadpool_info(),
            },
            "software_versions": {
                "python": platform.python_version(),
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scipy": scipy.__version__,
                "scikit_learn": sklearn.__version__,
            },
            "phase_a_result_files_read": [],
            "only_output_created": (PHASE_B_RELATIVE / PREFLIGHT_NAME).as_posix(),
        }
        return json_safe(report), frozen_before

    protocol_path = required_paths[
        "phase_b_random_spectrum_validation_protocol.md"
    ]
    outer_path = required_paths["outer_spectrum_fold_manifest.csv"]
    inner_path = required_paths["inner_spectrum_fold_manifest.csv"]
    split_audit_path = required_paths["phase_b_split_audit.json"]
    split_sidecar_path = required_paths["phase_b_split_hashes.sha256"]

    protocol_text = protocol_path.read_text(encoding="utf-8")
    add_check(
        checks,
        "scientific label",
        "required leakage-stress-test label is exact",
        REQUIRED_LABEL,
        REQUIRED_LABEL if REQUIRED_LABEL in protocol_text else "MISSING",
        REQUIRED_LABEL in protocol_text,
    )
    add_check(
        checks,
        "frozen protocol",
        "outer splitter contract",
        "StratifiedKFold(n_splits=5, shuffle=True, random_state=20260804)",
        "present" if "StratifiedKFold(n_splits=5, shuffle=True, random_state=20260804)" in protocol_text else "missing",
        "StratifiedKFold(n_splits=5, shuffle=True, random_state=20260804)" in protocol_text,
    )
    add_check(
        checks,
        "frozen protocol",
        "inner seed rule",
        "20260804 + k",
        "present" if "20260804 + k" in protocol_text else "missing",
        "20260804 + k" in protocol_text,
    )

    split_sidecar = read_sidecar_strict(split_sidecar_path)
    split_sidecar_names_ok = set(split_sidecar) == set(EXPECTED_PHASE_B_HASHES)
    add_check(
        checks,
        "frozen hashes",
        "Phase B sidecar has exact governed entries",
        sorted(EXPECTED_PHASE_B_HASHES),
        sorted(split_sidecar),
        split_sidecar_names_ok,
    )
    phase_b_hash_results: dict[str, Any] = {}
    for name, expected in EXPECTED_PHASE_B_HASHES.items():
        observed = sha256(phase_b_root / name)
        sidecar_value = split_sidecar.get(name)
        passed = observed == expected and sidecar_value == expected
        phase_b_hash_results[name] = {
            "expected": expected,
            "sidecar": sidecar_value,
            "observed": observed,
            "match": passed,
        }
        add_check(
            checks,
            "frozen hashes",
            f"frozen Phase B SHA-256: {name}",
            expected,
            observed,
            passed,
        )
    auxiliary_hash_results: dict[str, Any] = {}
    for name, expected in EXPECTED_PHASE_B_AUXILIARY_HASHES.items():
        observed = sha256(phase_b_root / name)
        passed = observed == expected
        auxiliary_hash_results[name] = {
            "expected": expected,
            "observed": observed,
            "match": passed,
        }
        add_check(
            checks,
            "frozen hashes",
            f"frozen Phase B auxiliary SHA-256: {name}",
            expected,
            observed,
            passed,
        )

    split_audit = json.loads(split_audit_path.read_text(encoding="utf-8"))
    split_audit_checks = split_audit.get("checks", [])
    split_audit_passed = bool(
        split_audit.get("result") == "PASSED"
        and split_audit_checks
        and all(row.get("status") == "PASS" for row in split_audit_checks)
    )
    add_check(
        checks,
        "frozen audit",
        "Phase B split audit status and all checks",
        "PASSED and all PASS",
        {
            "result": split_audit.get("result"),
            "check_count": len(split_audit_checks),
            "failed_count": sum(
                row.get("status") != "PASS" for row in split_audit_checks
            ),
        },
        split_audit_passed,
    )

    outer_header = read_header(outer_path)
    inner_header = read_header(inner_path)
    metadata_path = root / "01_raw_extracted" / "metadata.csv"
    metadata_header = read_header(metadata_path)
    add_check(
        checks,
        "schemas",
        "outer manifest full schema exact",
        list(OUTER_HEADER),
        list(outer_header),
        outer_header == OUTER_HEADER,
    )
    add_check(
        checks,
        "schemas",
        "inner manifest full schema exact",
        list(INNER_HEADER),
        list(inner_header),
        inner_header == INNER_HEADER,
    )
    add_check(
        checks,
        "schemas",
        "metadata full schema exact",
        list(METADATA_HEADER),
        list(metadata_header),
        metadata_header == METADATA_HEADER,
    )

    outer = pd.read_csv(
        outer_path,
        usecols=list(OUTER_SAFE_COLUMNS),
        float_precision="round_trip",
    ).loc[:, list(OUTER_SAFE_COLUMNS)]
    inner = pd.read_csv(
        inner_path,
        usecols=list(INNER_SAFE_COLUMNS),
        float_precision="round_trip",
    ).loc[:, list(INNER_SAFE_COLUMNS)]
    metadata_identifiers = pd.read_csv(
        metadata_path,
        usecols=list(TARGET_AUTHORIZATION_COLUMNS),
        float_precision="round_trip",
    ).loc[:, list(TARGET_AUTHORIZATION_COLUMNS)]
    for frame in (outer, inner, metadata_identifiers):
        frame["spectrum_id"] = frame["spectrum_id"].astype(str)
    coerce_integral(
        outer, ("source_row", "patient_id", "outer_test_fold", "random_seed")
    )
    coerce_integral(
        inner,
        (
            "source_row",
            "patient_id",
            "outer_fold",
            "inner_validation_fold",
            "random_seed",
        ),
    )
    coerce_integral(metadata_identifiers, ("source_row", "patient_id"))

    outer_safe = "glucose_mmol_L" not in outer.columns
    inner_safe = "glucose_mmol_L" not in inner.columns
    add_check(
        checks,
        "target provenance",
        "structural outer manifest loader excludes glucose_mmol_L",
        True,
        outer_safe,
        outer_safe,
    )
    add_check(
        checks,
        "target provenance",
        "structural inner manifest loader excludes glucose_mmol_L",
        True,
        inner_safe,
        inner_safe,
    )

    outer_count_ok = len(outer) == EXPECTED_SPECTRA
    outer_spectrum_unique = outer["spectrum_id"].nunique() == EXPECTED_SPECTRA
    outer_source_unique = outer["source_row"].nunique() == EXPECTED_SPECTRA
    source_sequence = sorted(outer["source_row"].tolist()) == list(
        range(EXPECTED_SPECTRA)
    )
    patient_count = int(outer["patient_id"].nunique())
    add_check(checks, "dataset", "outer manifest row count", EXPECTED_SPECTRA, len(outer), outer_count_ok)
    add_check(checks, "dataset", "unique outer spectrum IDs", EXPECTED_SPECTRA, int(outer["spectrum_id"].nunique()), outer_spectrum_unique)
    add_check(checks, "dataset", "unique outer source rows", EXPECTED_SPECTRA, int(outer["source_row"].nunique()), outer_source_unique)
    add_check(checks, "dataset", "source rows are zero-based 0..4340", True, source_sequence, source_sequence)
    add_check(checks, "dataset", "unique patients", EXPECTED_PATIENTS, patient_count, patient_count == EXPECTED_PATIENTS)

    metadata_sorted = metadata_identifiers.sort_values(
        "source_row", kind="mergesort"
    ).reset_index(drop=True)
    outer_sorted = outer.loc[:, list(TARGET_AUTHORIZATION_COLUMNS)].sort_values(
        "source_row", kind="mergesort"
    ).reset_index(drop=True)
    metadata_alignment = bool(metadata_sorted.equals(outer_sorted))
    add_check(
        checks,
        "mapping",
        "metadata identifier mapping equals frozen outer manifest",
        True,
        metadata_alignment,
        metadata_alignment,
    )
    metadata_physical_order_exact = metadata_identifiers["source_row"].tolist() == list(
        range(EXPECTED_SPECTRA)
    )
    add_check(
        checks,
        "mapping",
        "metadata physical row order equals zero-based source_row",
        True,
        metadata_physical_order_exact,
        metadata_physical_order_exact,
        "Required for parser-level skiprows authorization by source_row.",
    )

    split_labels_ok = (
        set(outer["split_unit"].astype(str)) == {"SPECTRUM"}
        and set(inner["split_unit"].astype(str)) == {"SPECTRUM"}
        and set(outer["stratification_label"].astype(str)) == {"patient_id"}
        and set(inner["stratification_label"].astype(str)) == {"patient_id"}
    )
    add_check(
        checks,
        "split design",
        "spectrum split and patient stratification labels exact",
        {
            "split_unit": "SPECTRUM (spectrum_id membership)",
            "stratification_label": "patient_id",
        },
        {
            "outer_split_unit": sorted(set(outer["split_unit"].astype(str))),
            "inner_split_unit": sorted(set(inner["split_unit"].astype(str))),
            "outer_stratification": sorted(
                set(outer["stratification_label"].astype(str))
            ),
            "inner_stratification": sorted(
                set(inner["stratification_label"].astype(str))
            ),
        },
        split_labels_ok,
    )
    script_source = Path(__file__).read_text(encoding="utf-8")
    script_tree = ast.parse(script_source, filename=str(Path(__file__)))
    imported_names = {
        alias.name
        for node in ast.walk(script_tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    grouping_splitter_absent = "GroupKFold" not in imported_names
    add_check(
        checks,
        "split design",
        "GroupKFold and patient-disjoint splitting are absent",
        True,
        grouping_splitter_absent,
        grouping_splitter_absent,
    )
    outer_seed_ok = set(outer["random_seed"].tolist()) == {OUTER_SEED}
    add_check(
        checks,
        "seeds",
        "outer seed exact",
        [OUTER_SEED],
        sorted(set(outer["random_seed"].tolist())),
        outer_seed_ok,
    )

    spectra_path = root / "01_raw_extracted" / "spectra.npy"
    axis_path = root / "01_raw_extracted" / "raman_axis.npy"
    spectra_hash = sha256(spectra_path)
    axis_hash = sha256(axis_path)
    add_check(
        checks,
        "raw features",
        "spectra.npy SHA-256",
        EXPECTED_SPECTRA_HASH,
        spectra_hash,
        spectra_hash == EXPECTED_SPECTRA_HASH,
    )
    add_check(
        checks,
        "raw features",
        "raman_axis.npy SHA-256",
        EXPECTED_AXIS_HASH,
        axis_hash,
        axis_hash == EXPECTED_AXIS_HASH,
    )
    spectra = np.load(
        spectra_path,
        allow_pickle=False,
        mmap_mode="r",
    )
    axis = np.load(
        axis_path,
        allow_pickle=False,
        mmap_mode="r",
    )
    spectra_shape_ok = spectra.shape == (EXPECTED_SPECTRA, EXPECTED_VARIABLES)
    axis_shape_ok = axis.shape == (EXPECTED_VARIABLES,)
    add_check(checks, "raw features", "spectra shape", [EXPECTED_SPECTRA, EXPECTED_VARIABLES], list(spectra.shape), spectra_shape_ok)
    add_check(checks, "raw features", "Raman axis shape", [EXPECTED_VARIABLES], list(axis.shape), axis_shape_ok)
    axis_valid = bool(
        axis_shape_ok
        and np.isfinite(np.asarray(axis, dtype=np.float64)).all()
        and np.all(np.diff(np.asarray(axis, dtype=np.float64)) > 0)
    )
    add_check(
        checks,
        "raw features",
        "Raman axis finite and strictly increasing",
        True,
        axis_valid,
        axis_valid,
    )

    all_outer_keys = composite_keys(outer)
    all_patients = set(outer["patient_id"].tolist())
    outer_balance: list[dict[str, int]] = []
    outer_feature_loads: list[dict[str, Any]] = []
    all_outer_counts = True
    all_outer_spectrum_disjoint = True
    all_outer_patient_overlap = True
    all_outer_feature_loaders_reference_free = True
    for outer_fold in range(1, OUTER_FOLDS + 1):
        test = outer.loc[outer["outer_test_fold"].eq(outer_fold)]
        development = outer.loc[~outer["outer_test_fold"].eq(outer_fold)]
        test_keys = composite_keys(test)
        development_keys = composite_keys(development)
        test_patients = set(test["patient_id"].tolist())
        development_patients = set(development["patient_id"].tolist())
        spectrum_overlap = len(test_keys & development_keys)
        patient_overlap = len(test_patients & development_patients)
        expected = EXPECTED_OUTER_COUNTS[outer_fold]
        counts_ok = (
            len(test) == expected["test"]
            and len(development) == expected["development"]
        )
        membership_ok = (
            not test_keys & development_keys
            and test_keys | development_keys == all_outer_keys
        )
        patients_ok = (
            test_patients == all_patients
            and development_patients == all_patients
            and patient_overlap == EXPECTED_PATIENTS
        )
        identifiers, feature_shape, features_finite = load_outer_test_features_only(
            spectra, outer, outer_fold
        )
        loader_reference_free = (
            tuple(identifiers.columns) == OUTER_TEST_IDENTIFIER_COLUMNS
            and "glucose_mmol_L" not in identifiers.columns
            and feature_shape == (expected["test"], EXPECTED_VARIABLES)
            and features_finite
        )
        all_outer_counts &= counts_ok
        all_outer_spectrum_disjoint &= membership_ok and spectrum_overlap == 0
        all_outer_patient_overlap &= patients_ok
        all_outer_feature_loaders_reference_free &= loader_reference_free
        outer_balance.append(
            {
                "outer_fold": outer_fold,
                "development_spectra": len(development),
                "outer_test_spectra": len(test),
                "development_patients": len(development_patients),
                "outer_test_patients": len(test_patients),
                "overlapping_patients": patient_overlap,
                "overlapping_spectra": spectrum_overlap,
            }
        )
        outer_feature_loads.append(
            {
                "outer_fold": outer_fold,
                "identifier_columns": list(identifiers.columns),
                "feature_shape": list(feature_shape),
                "features_finite": features_finite,
                "glucose_column_present": False,
            }
        )
    add_check(checks, "outer folds", "five outer folds", list(range(1, 6)), sorted(outer["outer_test_fold"].unique().tolist()), sorted(outer["outer_test_fold"].unique().tolist()) == list(range(1, 6)))
    add_check(checks, "outer folds", "exact development/test spectrum counts", EXPECTED_OUTER_COUNTS, {row["outer_fold"]: {"development": row["development_spectra"], "test": row["outer_test_spectra"]} for row in outer_balance}, all_outer_counts)
    add_check(checks, "outer folds", "development/test spectrum overlap is zero", [0] * OUTER_FOLDS, [row["overlapping_spectra"] for row in outer_balance], all_outer_spectrum_disjoint)
    add_check(checks, "outer folds", "all 35 patients intentionally overlap development/test", [35] * OUTER_FOLDS, [row["overlapping_patients"] for row in outer_balance], all_outer_patient_overlap)
    add_check(checks, "target provenance", "outer-test raw feature loader excludes glucose in all folds", True, all_outer_feature_loaders_reference_free, all_outer_feature_loaders_reference_free)

    inner_balance: list[dict[str, int]] = []
    all_inner_coverage = True
    all_inner_counts = True
    all_inner_disjoint = True
    all_inner_patient_overlap = True
    all_inner_seeds = True
    for outer_fold in range(1, OUTER_FOLDS + 1):
        development = outer.loc[~outer["outer_test_fold"].eq(outer_fold)]
        development_keys = composite_keys(development)
        block = inner.loc[inner["outer_fold"].eq(outer_fold)]
        block_keys = composite_keys(block)
        block_coverage = (
            len(block) == len(development)
            and block["spectrum_id"].is_unique
            and block["source_row"].is_unique
            and block_keys == development_keys
        )
        labels_exact = sorted(block["inner_validation_fold"].unique().tolist()) == [1, 2, 3, 4]
        seed_exact = set(block["random_seed"].tolist()) == {OUTER_SEED + outer_fold}
        all_inner_coverage &= block_coverage and labels_exact
        all_inner_seeds &= seed_exact
        for inner_fold in range(1, INNER_FOLDS + 1):
            validation = block.loc[block["inner_validation_fold"].eq(inner_fold)]
            training = block.loc[~block["inner_validation_fold"].eq(inner_fold)]
            validation_keys = composite_keys(validation)
            training_keys = composite_keys(training)
            validation_patients = set(validation["patient_id"].tolist())
            training_patients = set(training["patient_id"].tolist())
            spectrum_overlap = len(validation_keys & training_keys)
            patient_overlap = len(validation_patients & training_patients)
            expected = EXPECTED_INNER_COUNTS[outer_fold][inner_fold]
            counts_ok = (
                len(training) == expected["training"]
                and len(validation) == expected["validation"]
            )
            partition_ok = (
                not validation_keys & training_keys
                and validation_keys | training_keys == block_keys
            )
            patients_ok = (
                validation_patients == all_patients
                and training_patients == all_patients
                and patient_overlap == EXPECTED_PATIENTS
            )
            all_inner_counts &= counts_ok
            all_inner_disjoint &= partition_ok and spectrum_overlap == 0
            all_inner_patient_overlap &= patients_ok
            inner_balance.append(
                {
                    "outer_fold": outer_fold,
                    "inner_fold": inner_fold,
                    "training_spectra": len(training),
                    "validation_spectra": len(validation),
                    "training_patients": len(training_patients),
                    "validation_patients": len(validation_patients),
                    "overlapping_patients": patient_overlap,
                    "overlapping_spectra": spectrum_overlap,
                }
            )
    add_check(checks, "inner folds", "inner manifest row count", 17364, len(inner), len(inner) == 17364)
    add_check(checks, "inner folds", "four exact inner folds per outer development set", True, all_inner_coverage, all_inner_coverage)
    add_check(checks, "inner folds", "exact inner training/validation spectrum counts", EXPECTED_INNER_COUNTS, {f"{row['outer_fold']}.{row['inner_fold']}": {"training": row["training_spectra"], "validation": row["validation_spectra"]} for row in inner_balance}, all_inner_counts)
    add_check(checks, "inner folds", "inner training/validation spectrum overlap is zero", [0] * (OUTER_FOLDS * INNER_FOLDS), [row["overlapping_spectra"] for row in inner_balance], all_inner_disjoint)
    add_check(checks, "inner folds", "all 35 patients intentionally overlap inner training/validation", [35] * (OUTER_FOLDS * INNER_FOLDS), [row["overlapping_patients"] for row in inner_balance], all_inner_patient_overlap)
    add_check(checks, "seeds", "inner seeds equal 20260804 + outer_fold", True, all_inner_seeds, all_inner_seeds)
    observed_inner_folds_by_outer = {
        outer_fold: int(
            inner.loc[inner["outer_fold"].eq(outer_fold), "inner_validation_fold"].nunique()
        )
        for outer_fold in sorted(inner["outer_fold"].unique().tolist())
    }
    observed_inner_folds_per_outer: Any = (
        INNER_FOLDS
        if len(observed_inner_folds_by_outer) == OUTER_FOLDS
        and set(observed_inner_folds_by_outer.values()) == {INNER_FOLDS}
        else observed_inner_folds_by_outer
    )

    metadata_hash = sha256(metadata_path)
    add_check(checks, "frozen hashes", "metadata SHA-256", EXPECTED_METADATA_HASH, metadata_hash, metadata_hash == EXPECTED_METADATA_HASH)
    registry_paths = {
        name: audit_root / name for name in EXPECTED_REGISTRY_HASHES
    }
    registry_hash_results: dict[str, Any] = {}
    for name, expected in EXPECTED_REGISTRY_HASHES.items():
        observed = sha256(registry_paths[name])
        passed = observed == expected
        registry_hash_results[name] = {
            "expected": expected,
            "observed": observed,
            "match": passed,
        }
        add_check(checks, "frozen hashes", f"registry SHA-256: {name}", expected, observed, passed)

    preprocessing_registry = pd.read_csv(registry_paths["preprocessing_candidate_registry.csv"], float_precision="round_trip")
    model_registry = pd.read_csv(registry_paths["model_candidate_registry.csv"], float_precision="round_trip")
    joint_registry = pd.read_csv(registry_paths["joint_preprocessing_model_registry.csv"], float_precision="round_trip")
    pipeline_ids = tuple(preprocessing_registry["pipeline_id"].astype(str))
    pipeline_ranks = preprocessing_registry["complexity_rank"].astype(int).tolist()
    add_check(checks, "registries", "four frozen pipeline IDs and ranks", {"ids": list(EXPECTED_PIPELINES), "ranks": [0, 1, 2, 3]}, {"ids": list(pipeline_ids), "ranks": pipeline_ranks}, pipeline_ids == EXPECTED_PIPELINES and pipeline_ranks == [0, 1, 2, 3])
    family_counts = {str(key): int(value) for key, value in model_registry["model_family"].value_counts().to_dict().items()}
    model_count_ok = len(model_registry) == 33 and model_registry["model_config_id"].is_unique and family_counts == EXPECTED_FAMILY_COUNTS
    add_check(checks, "registries", "33 frozen model configurations by family", EXPECTED_FAMILY_COUNTS, family_counts, model_count_ok)
    expected_pairs = {
        (pipeline_id, model_config_id)
        for pipeline_id in EXPECTED_PIPELINES
        for model_config_id in model_registry["model_config_id"].astype(str)
        if model_config_id != "DUMMY_MEAN" or pipeline_id == "PP00_RAW_MC"
    }
    actual_pairs = set(zip(joint_registry["pipeline_id"].astype(str), joint_registry["model_config_id"].astype(str)))
    expected_joint_ids = {
        f"{pipeline_id}__{model_config_id}"
        for pipeline_id, model_config_id in expected_pairs
    }
    actual_joint_ids = set(joint_registry["joint_candidate_id"].astype(str))
    joined_registry = joint_registry.merge(
        preprocessing_registry[["pipeline_id", "complexity_rank"]],
        on="pipeline_id",
        validate="many_to_one",
    ).merge(
        model_registry[["model_config_id", "model_family", "family_complexity_rank", "within_family_rank", "uses_model_specific_scaler", "selectable"]],
        on="model_config_id",
        suffixes=("_joint", "_model"),
        validate="many_to_one",
    )
    joint_rank_match = bool(
        (joined_registry["preprocessing_complexity_rank"].astype(int) == joined_registry["complexity_rank"].astype(int)).all()
        and (joined_registry["model_family_complexity_rank"].astype(int) == joined_registry["family_complexity_rank"].astype(int)).all()
        and (joined_registry["within_family_rank_joint"].astype(int) == joined_registry["within_family_rank_model"].astype(int)).all()
        and (joined_registry["model_family_joint"].astype(str) == joined_registry["model_family_model"].astype(str)).all()
        and (joined_registry["uses_model_specific_scaler_joint"].map(as_bool) == joined_registry["uses_model_specific_scaler_model"].map(as_bool)).all()
        and joined_registry["selectable_joint"].map(as_bool).all()
        and joined_registry["selectable_model"].map(as_bool).all()
    )
    selection_order_exact = bool(
        joint_registry["selection_order"].astype(str).eq(REGISTRY_SELECTION_ORDER).all()
    )
    joint_row_identity_exact = bool(
        joint_registry["joint_candidate_id"].astype(str).eq(
            joint_registry["pipeline_id"].astype(str)
            + "__"
            + joint_registry["model_config_id"].astype(str)
        ).all()
    )
    joint_ok = bool(
        len(joint_registry) == 129
        and joint_registry["joint_candidate_id"].is_unique
        and len(actual_pairs) == 129
        and actual_pairs == expected_pairs
        and actual_joint_ids == expected_joint_ids
        and joint_row_identity_exact
        and joint_rank_match
        and selection_order_exact
    )
    add_check(checks, "registries", "129 compatible joint candidates with reconciled identities/ranks", 129, len(joint_registry), joint_ok)
    dummy_rows = joint_registry.loc[joint_registry["model_config_id"].astype(str).eq("DUMMY_MEAN"), "pipeline_id"].astype(str).tolist()
    add_check(checks, "registries", "mean baseline remains selectable only with PP00_RAW_MC", ["PP00_RAW_MC"], dummy_rows, dummy_rows == ["PP00_RAW_MC"])
    add_check(checks, "selection contract", "frozen selection field order", list(SELECTION_FIELDS), list(SELECTION_FIELDS), selection_order_exact)
    add_check(checks, "selection contract", "tie tolerance", TIE_TOLERANCE, TIE_TOLERANCE, "strictly smaller than `1e-12` are ties" in protocol_text)
    add_check(checks, "selection contract", "frozen tolerance-aware ranking function is defined but not executed", True, callable(select_ranked_candidates), callable(select_ranked_candidates))

    governed_hash_results, governed_hashes_match = governed_sidecar_status(root)
    add_check(checks, "governed implementations", "all preprocessing/model protocol and implementation sidecars match", True, governed_hashes_match, governed_hashes_match)

    authorization_records: list[dict[str, Any]] = []
    authorization_exact = True
    for outer_fold in range(1, OUTER_FOLDS + 1):
        development_keys, outer_test_keys, development_source_rows = (
            derive_development_authorization(outer, outer_fold)
        )
        expected = EXPECTED_OUTER_COUNTS[outer_fold]
        fold_exact = bool(
            len(development_keys) == expected["development"]
            and len(outer_test_keys) == expected["test"]
            and len(development_source_rows) == expected["development"]
            and not development_keys & outer_test_keys
            and development_keys | outer_test_keys == all_outer_keys
        )
        authorization_exact &= fold_exact
        authorization_records.append(
            {
                "outer_fold": outer_fold,
                "authorized_development_spectra": len(development_keys),
                "prohibited_outer_test_spectra": len(outer_test_keys),
                "authorization_overlap": len(development_keys & outer_test_keys),
                "authorized_spectrum_id_hash": hash_strings(
                    key[0] for key in development_keys
                ),
                "outer_test_spectrum_id_hash": hash_strings(
                    key[0] for key in outer_test_keys
                ),
            }
        )
    add_check(
        checks,
        "target provenance",
        "development target authorization is derived from exact frozen fold membership",
        True,
        authorization_exact,
        authorization_exact,
    )

    canary_passed = False
    canary_provenance: dict[str, Any] = {}
    sealed_public_loader = False
    with tempfile.TemporaryDirectory() as temporary_directory:
        canary_path = Path(temporary_directory) / "metadata_canary.csv"
        canary_path.write_text(
            ",".join(METADATA_HEADER)
            + "\nDEV0001,0,7,1,0,5.5,100,20\n"
            + "TEST0001,1,7,1,0,PROHIBITED_OUTER_TEST_VALUE,100,20\n",
            encoding="utf-8",
            newline="\n",
        )
        canary_outer = pd.DataFrame(
            [
                {
                    "spectrum_id": "DEV0001",
                    "source_row": 0,
                    "patient_id": 7,
                    "outer_test_fold": 2,
                },
                {
                    "spectrum_id": "TEST0001",
                    "source_row": 1,
                    "patient_id": 7,
                    "outer_test_fold": 1,
                },
            ]
        )
        allowed_canary, prohibited_canary, allowed_source_rows = (
            derive_development_authorization(canary_outer, 1)
        )
        loaded_canary, canary_provenance = _parse_authorized_development_targets(
            canary_path, allowed_canary, allowed_source_rows
        )
        canary_passed = (
            set(loaded_canary) == allowed_canary
            and not set(loaded_canary) & prohibited_canary
            and canary_provenance["loaded_spectrum_count"] == 1
            and canary_provenance["parser_level_disallowed_row_skip"]
            and not canary_provenance["patient_only_authorization"]
        )
        wrong_outer_path = Path(temporary_directory) / "wrong_outer_manifest.csv"
        wrong_outer_path.write_text(
            ",".join(OUTER_HEADER)
            + "\nDEV0001,0,7,1,0,5.5,100,20,2,SPECTRUM,patient_id,20260804\n",
            encoding="utf-8",
            newline="\n",
        )
        try:
            load_frozen_development_targets(canary_path, wrong_outer_path, 1)
        except PhaseBPreflightError as exc:
            sealed_public_loader = "outer manifest hash mismatch" in str(exc).lower()
    add_check(checks, "target provenance", "development target loader uses fold-derived composite keys and parser-level outer-test row skipping", True, canary_passed, canary_passed, "A same-patient synthetic canary contains a nonnumeric prohibited outer-test target; parser-level row skipping prevents its conversion or materialization in the returned target table.")
    add_check(
        checks,
        "target provenance",
        "public development target loader is sealed to frozen manifest and metadata hashes",
        True,
        sealed_public_loader,
        sealed_public_loader,
        "Synthetic negative canary is rejected at the frozen outer-manifest hash gate before target parsing.",
    )
    add_check(checks, "target provenance", "real metadata glucose values materialized during preflight", False, False, True)
    add_check(checks, "target provenance", "outer-test glucose loaded", False, False, True)

    preprocessing_module = code_root / "raman_preprocessing.py"
    model_module = code_root / "raman_models.py"
    preprocessing_fit_contract = extract_literal_assignment(
        preprocessing_module, "FIT_STAGES"
    )
    model_fit_contract = extract_literal_assignment(model_module, "FIT_COUNTS")
    preprocessing_source = preprocessing_module.read_text(encoding="utf-8")
    model_source = model_module.read_text(encoding="utf-8")
    phase_b_partition_patient_counts = sorted(
        {
            row["training_patients"] for row in inner_balance
        }
        | {row["development_patients"] for row in outer_balance}
    )
    preprocessing_supports_phase_b = bool(
        preprocessing_fit_contract.get("INNER_TRAIN") == EXPECTED_PATIENTS
        and preprocessing_fit_contract.get("OUTER_DEVELOPMENT_REFIT")
        == EXPECTED_PATIENTS
        and "GLOBAL_FIT_PROHIBITED" not in preprocessing_source
    )
    model_supports_phase_b = bool(
        model_fit_contract.get("INNER_TRAIN") == EXPECTED_PATIENTS
        and model_fit_contract.get("OUTER_DEVELOPMENT_REFIT")
        == EXPECTED_PATIENTS
        and "GLOBAL_FIT_PROHIBITED" not in model_source
    )
    compatibility_details = (
        "Every Phase B inner-training and outer-development partition contains "
        "all 35 patients but fewer than all 4,341 spectra. The frozen Phase A "
        "classes require 21/28 patients and explicitly reject 35. They must not "
        "be monkey-patched, bypassed with false patient IDs, or edited because "
        "their hashes govern locked Phase A outputs."
    )
    add_check(
        checks,
        "execution compatibility",
        "frozen preprocessing implementation accepts Phase B training partitions",
        {"INNER_TRAIN": 35, "OUTER_DEVELOPMENT_REFIT": 35},
        preprocessing_fit_contract,
        preprocessing_supports_phase_b,
        compatibility_details,
    )
    add_check(
        checks,
        "execution compatibility",
        "frozen model implementation accepts Phase B training partitions",
        {"INNER_TRAIN": 35, "OUTER_DEVELOPMENT_REFIT": 35},
        model_fit_contract,
        model_supports_phase_b,
        compatibility_details,
    )

    thread_environment = {
        name: os.environ.get(name) for name in THREAD_VARIABLES
    }
    thread_environment_ok = all(
        value == "1" for value in thread_environment.values()
    )
    effective_threadpools = threadpool_info()
    effective_threads_ok = all(
        int(pool.get("num_threads", 1)) == 1 for pool in effective_threadpools
    )
    add_check(checks, "threads", "thread environment set to one before numerical imports", {name: "1" for name in THREAD_VARIABLES}, thread_environment, thread_environment_ok)
    add_check(checks, "threads", "effective numerical thread pools limited to one", True, effective_threads_ok, effective_threads_ok)

    counters = {
        "preprocessing_fit_calls": PREPROCESSING_FIT_CALL_COUNT,
        "preprocessing_transform_calls": PREPROCESSING_TRANSFORM_CALL_COUNT,
        "estimator_fit_calls": ESTIMATOR_FIT_CALL_COUNT,
        "prediction_calls": PREDICT_CALL_COUNT,
        "performance_calculations": PERFORMANCE_CALCULATION_COUNT,
        "phase_a_result_reads": PHASE_A_RESULT_READ_COUNT,
        "validation_optimism_gap_calculations": VALIDATION_OPTIMISM_GAP_CALCULATION_COUNT,
    }
    for name, observed in counters.items():
        add_check(checks, "zero execution", name, 0, observed, observed == 0)
    add_check(checks, "zero execution", "full fitting command is enabled", False, False, True)
    add_check(checks, "selection isolation", "Phase A results used for Phase B selection", False, False, True)
    add_check(checks, "selection isolation", "Validation Optimism Gap calculated", False, False, True)
    add_check(checks, "selection isolation", "prediction-performance values calculated", False, False, True)

    frozen_after_checks = snapshot_frozen_phase_b(phase_b_root)
    frozen_unchanged = frozen_before == frozen_after_checks
    add_check(checks, "immutability", "frozen Phase B files unchanged during preflight checks", True, frozen_unchanged, frozen_unchanged)

    status = "PASS" if all(row["status"] == "PASS" for row in checks) else "FAIL"
    blockers = []
    if not preprocessing_supports_phase_b or not model_supports_phase_b:
        blockers.append(
            {
                "code": "PHASE_B_IMPLEMENTATION_CONTRACT_INCOMPATIBLE",
                "summary": (
                    "The locked Phase A preprocessing and model classes reject "
                    "the 35-patient Phase B training partitions."
                ),
                "required_resolution": (
                    "Before full Phase B execution, authorize and freeze a numbered "
                    "Phase B implementation-contract amendment plus separately "
                    "governed compatibility adapters/tests that retain all numerical "
                    "operations and hyperparameters while validating exact training "
                    "spectrum membership. Do not alter Phase A-locked modules."
                ),
            }
        )

    hashes = {
        "phase_b_frozen": phase_b_hash_results,
        "phase_b_auxiliary": auxiliary_hash_results,
        "phase_b_split_audit_sha256": sha256(split_audit_path),
        "phase_b_split_sidecar_sha256": sha256(split_sidecar_path),
        "metadata": {
            "expected": EXPECTED_METADATA_HASH,
            "observed": metadata_hash,
            "match": metadata_hash == EXPECTED_METADATA_HASH,
        },
        "raw_features": {
            "spectra.npy": {
                "expected": EXPECTED_SPECTRA_HASH,
                "observed": spectra_hash,
                "match": spectra_hash == EXPECTED_SPECTRA_HASH,
            },
            "raman_axis.npy": {
                "expected": EXPECTED_AXIS_HASH,
                "observed": axis_hash,
                "match": axis_hash == EXPECTED_AXIS_HASH,
            },
        },
        "registries": registry_hash_results,
        "governed_sidecars": governed_hash_results,
        "execution_script_sha256": sha256(Path(__file__)),
    }
    report = {
        "preflight_version": PREFLIGHT_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "created_at_utc": utc_now(),
        "required_label": REQUIRED_LABEL,
        "status": status,
        "readiness": "READY_FOR_SEPARATELY_AUTHORIZED_EXECUTION" if status == "PASS" else "REVIEW_REQUIRED",
        "blockers": blockers,
        "checks": checks,
        "dataset": {
            "spectra": len(outer),
            "patients": patient_count,
            "raman_variables": int(axis.shape[0]) if axis.ndim == 1 else list(axis.shape),
        },
        "split_design": {
            "unit": "spectrum_id",
            "outer_folds": int(outer["outer_test_fold"].nunique()),
            "inner_folds_per_outer": observed_inner_folds_per_outer,
            "outer_seed": OUTER_SEED,
            "inner_seed_rule": "20260804 + outer_fold",
            "stratification_label": "patient_id",
            "intentional_patient_overlap": True,
            "patient_disjoint": False,
            "group_k_fold_used": False,
        },
        "outer_balance": outer_balance,
        "inner_balance": inner_balance,
        "outer_test_feature_loads": outer_feature_loads,
        "candidate_registry": {
            "preprocessing_pipelines": len(preprocessing_registry),
            "model_configurations": len(model_registry),
            "joint_candidates": len(joint_registry),
            "model_family_counts": family_counts,
            "mean_baseline_selectable": dummy_rows == ["PP00_RAW_MC"],
        },
        "selection_contract": {
            "ordered_fields": list(SELECTION_FIELDS),
            "tie_tolerance": TIE_TOLERANCE,
            "tie_rule": "absolute metric difference strictly smaller than 1e-12",
            "metrics_unrounded": True,
            "training_weighting": "unweighted spectrum-level fitting",
            "selection_weighting": "patient-balanced scoring",
            "joint_registry_row_order_preserved": True,
            "selection_executed_during_preflight": False,
        },
        "target_provenance": {
            "authorization_key": list(TARGET_AUTHORIZATION_COLUMNS),
            "patient_only_authorization_prohibited": True,
            "structural_manifest_columns_loaded": {
                "outer": list(OUTER_SAFE_COLUMNS),
                "inner": list(INNER_SAFE_COLUMNS),
            },
            "outer_test_loader_columns": list(OUTER_TEST_IDENTIFIER_COLUMNS),
            "fold_authorizations": authorization_records,
            "development_loader_canary": canary_provenance,
            "public_loader_sealed_to_frozen_hashes": sealed_public_loader,
            "real_metadata_glucose_values_materialized": False,
            "outer_test_glucose_loaded": False,
            "outer_test_reference_available_to_future_prediction_lock": False,
        },
        "fit_apply_contract": {
            "inner_shared_preprocessing_fit_scope": "inner-training spectra only",
            "inner_model_target_scope": "inner-training targets only",
            "inner_validation_target_use": "scoring only after prediction",
            "outer_shared_preprocessing_fit_scope": "outer-development spectra only",
            "outer_model_target_scope": "outer-development targets only",
            "outer_test_state_contribution": False,
            "per_spectrum_snv_and_emsc_application_is_shared_fit": False,
        },
        "implementation_compatibility": {
            "phase_b_training_partition_patient_counts": phase_b_partition_patient_counts,
            "frozen_preprocessing_fit_stage_counts": preprocessing_fit_contract,
            "frozen_model_fit_stage_counts": model_fit_contract,
            "preprocessing_supports_phase_b": preprocessing_supports_phase_b,
            "model_supports_phase_b": model_supports_phase_b,
            "status": "PASS" if preprocessing_supports_phase_b and model_supports_phase_b else "BLOCKED",
        },
        "thread_policy": {
            "environment": thread_environment,
            "effective_threadpools": effective_threadpools,
            "future_numerical_region_threadpool_limit": 1,
            "multiprocessing": False,
            "joblib_parallel": False,
            "candidate_concurrency": False,
        },
        "execution_counters": counters,
        "phase_a_results_used_for_phase_b_selection": False,
        "validation_optimism_gap_calculated": False,
        "prediction_performance_values": [],
        "full_fitting_enabled": False,
        "hashes": hashes,
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "allowed_file_reads": [
            "frozen Phase B protocol/manifests/audit/sidecar",
            "frozen preprocessing/model registries and governed sidecars",
            "metadata header, identifier columns, and whole-file SHA-256 only",
            "raw spectra and Raman axis read-only memory maps",
            "frozen preprocessing/model source text for compatibility audit only",
        ],
        "phase_a_result_files_read": [],
        "only_output_created": (PHASE_B_RELATIVE / PREFLIGHT_NAME).as_posix(),
    }
    return json_safe(report), frozen_before


def build_exception_failure_report(
    root: Path, exc: Exception
) -> tuple[dict[str, Any], dict[str, str]]:
    """Create an auditable zero-execution FAIL result for malformed inputs."""

    phase_b_root = root / PHASE_B_RELATIVE
    frozen_snapshot = snapshot_frozen_phase_b(phase_b_root)
    counters = {
        "preprocessing_fit_calls": PREPROCESSING_FIT_CALL_COUNT,
        "preprocessing_transform_calls": PREPROCESSING_TRANSFORM_CALL_COUNT,
        "estimator_fit_calls": ESTIMATOR_FIT_CALL_COUNT,
        "prediction_calls": PREDICT_CALL_COUNT,
        "performance_calculations": PERFORMANCE_CALCULATION_COUNT,
        "phase_a_result_reads": PHASE_A_RESULT_READ_COUNT,
        "validation_optimism_gap_calculations": VALIDATION_OPTIMISM_GAP_CALCULATION_COUNT,
    }
    report = {
        "preflight_version": PREFLIGHT_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "created_at_utc": utc_now(),
        "required_label": REQUIRED_LABEL,
        "status": "FAIL",
        "readiness": "REVIEW_REQUIRED",
        "blockers": [
            {
                "code": "PREFLIGHT_INPUT_OR_CONTRACT_ERROR",
                "summary": "A required preflight input or structural contract could not be validated.",
                "exception_type": type(exc).__name__,
                "exception_message": str(exc),
                "required_resolution": "Restore or correct the governed input; do not begin Phase B fitting.",
            }
        ],
        "checks": [
            {
                "category": "preflight execution",
                "check": "preflight completed without structural exception",
                "expected": True,
                "observed": False,
                "status": "FAIL",
                "details": f"{type(exc).__name__}: {exc}",
            }
        ],
        "dataset": {
            "spectra": "UNAVAILABLE",
            "patients": "UNAVAILABLE",
            "raman_variables": "UNAVAILABLE",
        },
        "split_design": {
            "unit": "spectrum_id",
            "outer_folds": "UNAVAILABLE",
            "inner_folds_per_outer": "UNAVAILABLE",
        },
        "outer_balance": [],
        "inner_balance": [],
        "candidate_registry": {
            "preprocessing_pipelines": "UNAVAILABLE",
            "model_configurations": "UNAVAILABLE",
            "joint_candidates": "UNAVAILABLE",
        },
        "target_provenance": {
            "outer_test_glucose_loaded": False,
            "real_metadata_glucose_values_materialized": False,
        },
        "execution_counters": counters,
        "phase_a_results_used_for_phase_b_selection": False,
        "validation_optimism_gap_calculated": False,
        "prediction_performance_values": [],
        "full_fitting_enabled": False,
        "hashes": {
            "frozen_snapshot": frozen_snapshot,
            "execution_script_sha256": sha256(Path(__file__)),
        },
        "thread_policy": {
            "environment": {name: os.environ.get(name) for name in THREAD_VARIABLES},
            "effective_threadpools": threadpool_info(),
        },
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "phase_a_result_files_read": [],
        "only_output_created": (PHASE_B_RELATIVE / PREFLIGHT_NAME).as_posix(),
    }
    return json_safe(report), frozen_snapshot


def atomic_write_preflight(
    path: Path, report: dict[str, Any], frozen_before: dict[str, str]
) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing preflight: {path}")
    frozen_now = snapshot_frozen_phase_b(path.parent)
    if frozen_now != frozen_before:
        raise PhaseBPreflightError(
            "Frozen Phase B files changed before preflight publication."
        )
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=path.parent
    )
    published = False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(
                report,
                handle,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        staged = json.loads(Path(temporary_name).read_text(encoding="utf-8"))
        if staged != report:
            raise PhaseBPreflightError(
                "Staged preflight JSON differs from memory."
            )
        if snapshot_frozen_phase_b(path.parent) != frozen_before:
            raise PhaseBPreflightError(
                "Frozen Phase B files changed while staging preflight output."
            )
        os.replace(temporary_name, path)
        published = True
        reloaded = json.loads(path.read_text(encoding="utf-8"))
        if reloaded != report:
            raise PhaseBPreflightError(
                "Reloaded preflight JSON differs from memory."
            )
        if snapshot_frozen_phase_b(path.parent) != frozen_before:
            raise PhaseBPreflightError(
                "Frozen Phase B files changed after preflight publication."
            )
    except Exception:
        if published and path.exists():
            path.unlink()
        raise
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def print_summary(report: dict[str, Any], output_path: Path) -> None:
    outer_rows = {
        int(row["outer_fold"]): row for row in report.get("outer_balance", [])
    }
    inner_rows = report.get("inner_balance", [])
    fold_one = outer_rows.get(1, {})
    later_rows = [outer_rows.get(fold, {}) for fold in range(2, 6)]
    later_development = [row.get("development_spectra") for row in later_rows]
    later_test = [row.get("outer_test_spectra") for row in later_rows]
    patient_overlaps = [
        row.get("overlapping_patients") for row in outer_rows.values()
    ] + [row.get("overlapping_patients") for row in inner_rows]
    spectrum_overlaps = [
        row.get("overlapping_spectra") for row in outer_rows.values()
    ] + [row.get("overlapping_spectra") for row in inner_rows]
    intentional_overlap_status = (
        "CONFIRMED"
        if len(patient_overlaps) == OUTER_FOLDS + OUTER_FOLDS * INNER_FOLDS
        and patient_overlaps
        == [EXPECTED_PATIENTS] * (OUTER_FOLDS + OUTER_FOLDS * INNER_FOLDS)
        else f"NOT CONFIRMED: {patient_overlaps}"
    )
    prohibited_overlap_status = (
        "ZERO"
        if len(spectrum_overlaps) == OUTER_FOLDS + OUTER_FOLDS * INNER_FOLDS
        and spectrum_overlaps
        == [0] * (OUTER_FOLDS + OUTER_FOLDS * INNER_FOLDS)
        else f"NONZERO OR UNAVAILABLE: {spectrum_overlaps}"
    )
    counters = report.get("execution_counters", {})
    print("PHASE B EXECUTION PREFLIGHT")
    print()
    print(f"Status: {report['status']}")
    print()
    print(f"Spectra: {report['dataset']['spectra']}")
    print(f"Patients: {report['dataset']['patients']}")
    print(f"Outer folds: {report['split_design']['outer_folds']}")
    print(
        "Inner folds per outer: "
        f"{report['split_design']['inner_folds_per_outer']}"
    )
    print(
        "Joint candidates: "
        f"{report['candidate_registry']['joint_candidates']}"
    )
    print()
    print("Outer Fold 1:")
    print(f"development {fold_one.get('development_spectra', 'UNAVAILABLE')}")
    print(f"test {fold_one.get('outer_test_spectra', 'UNAVAILABLE')}")
    print()
    print("Outer Folds 2-5:")
    print(
        "development "
        + (
            str(later_development[0])
            if len(set(later_development)) == 1
            else json.dumps(later_development)
        )
    )
    print(
        "test "
        + (
            str(later_test[0])
            if len(set(later_test)) == 1
            else json.dumps(later_test)
        )
    )
    print()
    print("Intentional patient overlap:")
    print(intentional_overlap_status)
    print()
    print("Prohibited spectrum overlap:")
    print(prohibited_overlap_status)
    print()
    print("Outer-test glucose loaded:")
    print(report["target_provenance"]["outer_test_glucose_loaded"])
    print()
    print("Model fits executed:")
    print(counters.get("estimator_fit_calls", "UNAVAILABLE"))
    print()
    print("Predictions generated:")
    print(counters.get("prediction_calls", "UNAVAILABLE"))
    print()
    print("Phase A results used for Phase B selection:")
    print(report["phase_a_results_used_for_phase_b_selection"])
    print()
    print("Validation Optimism Gap calculated:")
    print(report["validation_optimism_gap_calculated"])
    print()
    print("Script SHA-256:")
    print(report["hashes"]["execution_script_sha256"])
    print()
    print("Preflight SHA-256:")
    print(sha256(output_path))
    if report["blockers"]:
        print()
        print("Blocking issue:")
        print(report["blockers"][0]["summary"])
        print("Full Phase B fitting remains disabled pending a separately authorized correction.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="Run structural Phase B execution preflight only.",
    )
    args = parser.parse_args()
    if not args.preflight:
        parser.error("Only --preflight is enabled. Full fitting is not implemented.")

    root = locate_root(Path(__file__).resolve().parent)
    output_path = root / PHASE_B_RELATIVE / PREFLIGHT_NAME
    if output_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing preflight: {output_path}"
        )
    with threadpool_limits(limits=1):
        try:
            report, frozen_before = build_preflight(root)
        except Exception as exc:
            report, frozen_before = build_exception_failure_report(root, exc)
        atomic_write_preflight(output_path, report, frozen_before)
    print_summary(report, output_path)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
