"""Governed Phase D diagnostic analysis engine.

The currently authorized ``--preflight`` mode performs only hash, schema,
identity, completeness, and numerical-consistency checks.  It loads exactly
the permitted metadata columns and cannot reach any association statistic,
permutation, bootstrap, multiplicity, grouped-result, or influence routine.

``--evaluate`` is implemented for a later explicit authorization and is
capability-gated behind a fresh complete structural preflight.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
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
from typing import Any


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
EXPECTED_PATIENTS = 35
EXPECTED_SPECTRA = 4_341
EXPECTED_OUTER_FOLDS = 5
EXPECTED_PATIENTS_PER_FOLD = 7
NUMERICAL_ATOL = 1e-12

PRIMARY_PERMUTATIONS = 100_000
PRIMARY_PERMUTATION_SEED = 20260804
PRIMARY_BOOTSTRAP_VALID_REPLICATES = 10_000
PRIMARY_BOOTSTRAP_SEED = 20260804
PRIMARY_ALPHA = 0.05
SECONDARY_PERMUTATIONS = 100_000
SECONDARY_SEEDS = {
    "SC_MAE": 20260805,
    "CD_RMSE": 20260806,
    "CD_BIAS": 20260807,
}
BH_FDR_Q = 0.05
CD_CLASSIFICATION = "PARTIALLY PERFORMANCE-INFORMED"
REQUIRED_INTERPRETATION = "OBSERVATIONAL_DIAGNOSTIC_NON_CAUSAL"

SCRIPT_RELATIVE = Path("08_code/28_run_phase_d_diagnostic.py")
PROTOCOL_RELATIVE = Path("02_audit/phase_d_statistical_analysis_protocol.md")
PHASE_A_PATIENT_METRICS_RELATIVE = Path(
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
    "phase_a_patient_metrics.csv"
)
PHASE_A_HEADLINE_RELATIVE = Path(
    "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/"
    "phase_a_headline_metrics.json"
)
OUTER_MANIFEST_RELATIVE = Path(
    "02_audit/participant_disjoint_outer_fold_manifest.csv"
)
METADATA_RELATIVE = Path("01_raw_extracted/metadata.csv")
DIAGNOSTICS_RELATIVE = Path("06_diagnostics")
PHASE_D_RELATIVE = DIAGNOSTICS_RELATIVE / "phase_d"
PREFLIGHT_RELATIVE = PHASE_D_RELATIVE / "phase_d_execution_preflight.json"
RESULTS_RELATIVE = PHASE_D_RELATIVE / "results"

EXPECTED_HASHES = {
    PROTOCOL_RELATIVE.as_posix(): (
        "082ddabe013d86de3d5a93d972a6ab75095992ff0c0feb09ad9d9c2a1f2176f3"
    ),
    PHASE_A_PATIENT_METRICS_RELATIVE.as_posix(): (
        "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48"
    ),
    PHASE_A_HEADLINE_RELATIVE.as_posix(): (
        "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227"
    ),
    OUTER_MANIFEST_RELATIVE.as_posix(): (
        "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f"
    ),
    METADATA_RELATIVE.as_posix(): (
        "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"
    ),
}

PATIENT_METRIC_COLUMNS = (
    "patient_id",
    "outer_fold",
    "n_spectra",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
MANIFEST_COLUMNS = ("patient_id", "outer_test_fold")
METADATA_COLUMNS = (
    "patient_id",
    "collection_depth_um",
    "skin_thickness_um",
)
PATIENT_TABLE_COLUMNS = (
    "patient_id",
    "outer_fold",
    "n_spectra",
    "collection_depth_um",
    "skin_thickness_um",
    "mae_mmol_L",
    "mse_mmol2_L2",
    "rmse_mmol_L",
    "bias_mmol_L",
)
RESULT_OUTPUT_NAMES = (
    "phase_d_patient_analysis_table.csv",
    "phase_d_analysis_results.json",
    "phase_d_secondary_results.csv",
    "phase_d_cd_group_summary.csv",
    "phase_d_leave_one_out_influence.csv",
    "phase_d_execution_audit.json",
    "phase_d_results_hashes.sha256",
)
SECONDARY_RESULT_COLUMNS = (
    "hypothesis_id",
    "diagnostic_variable",
    "outcome",
    "n_patients",
    "estimable",
    "spearman_rho",
    "permutation_seed",
    "permutations",
    "nominal_monte_carlo_p_value",
    "p_value_for_bh_only",
    "bh_adjusted_q_value",
    "bh_family_size",
    "bh_fdr_threshold",
    "nonestimable_cannot_be_significant",
)
CD_GROUP_RESULT_COLUMNS = (
    "cd_group",
    "n_patients",
    "mean_mae_mmol_L",
    "median_mae_mmol_L",
    "minimum_mae_mmol_L",
    "maximum_mae_mmol_L",
    "inferential_test_performed",
)
INFLUENCE_RESULT_COLUMNS = (
    "omitted_patient_id",
    "n_patients",
    "spearman_rho_without_patient",
    "change_from_full_rho",
    "sign_reversal",
    "p_value_calculated",
    "patient_excluded_from_primary",
)
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


# Process-local activity evidence.  Every value must remain zero/False in
# preflight mode.
PHASE_D_STATISTICS_CALCULATED = False
PERMUTATIONS_EXECUTED = 0
BOOTSTRAP_VALID_REPLICATES = 0
SECONDARY_TESTS_EXECUTED = 0
LEAVE_ONE_OUT_CALCULATIONS = 0


class PhaseDExecutionError(RuntimeError):
    """Fail-closed Phase D governance or execution error."""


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
                "expected": _json_safe(expected),
                "observed": _json_safe(observed),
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
    patient_table: pd.DataFrame
    governed_hashes: dict[str, str]
    audited_script_sha256: str


_EVALUATION_SENTINEL = object()


class _EvaluationCapability:
    def __init__(
        self,
        sentinel: object,
        script_sha256: str,
        preflight_sha256: str,
        governed_hashes: dict[str, str],
    ) -> None:
        if sentinel is not _EVALUATION_SENTINEL:
            raise PhaseDExecutionError("Invalid Phase D evaluation capability.")
        self._sentinel = sentinel
        self.script_sha256 = str(script_sha256)
        self.preflight_sha256 = str(preflight_sha256)
        self.governed_hashes = dict(governed_hashes)


def _locate_root() -> Path:
    root = Path(__file__).resolve().parents[1]
    if not (root / "08_code").is_dir() or not (root / "02_audit").is_dir():
        raise PhaseDExecutionError(
            f"Project root could not be resolved from {__file__}."
        )
    return root


def _utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_regular_file(root: Path, relative: Path | str) -> Path:
    candidate = root / Path(relative)
    if candidate.is_symlink() or not candidate.is_file():
        raise PhaseDExecutionError(f"Missing or unsafe governed file: {candidate}")
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise PhaseDExecutionError(
            f"Governed file escapes the project root: {candidate}"
        ) from exc
    return resolved


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        raise PhaseDExecutionError("Non-finite JSON value is prohibited.")
    return value


def _json_numbers_finite(value: Any) -> bool:
    if isinstance(value, dict):
        return all(_json_numbers_finite(item) for item in value.values())
    if isinstance(value, list):
        return all(_json_numbers_finite(item) for item in value)
    if isinstance(value, float):
        return bool(np.isfinite(value))
    return True


def _read_json_object(path: Path) -> dict[str, Any]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not _json_numbers_finite(document):
        raise PhaseDExecutionError(f"Invalid JSON object: {path}")
    return document


def _integral_array(series: pd.Series, label: str) -> np.ndarray:
    numeric = pd.to_numeric(series, errors="coerce").to_numpy(dtype=np.float64)
    if (
        numeric.ndim != 1
        or not np.isfinite(numeric).all()
        or not np.equal(numeric, np.trunc(numeric)).all()
    ):
        raise PhaseDExecutionError(f"{label} must be finite and integral.")
    return numeric.astype(np.int64)


def _activity_counters() -> dict[str, Any]:
    return {
        "phase_d_statistics_calculated": bool(PHASE_D_STATISTICS_CALCULATED),
        "permutations_executed": int(PERMUTATIONS_EXECUTED),
        "bootstrap_valid_replicates": int(BOOTSTRAP_VALID_REPLICATES),
        "secondary_tests_executed": int(SECONDARY_TESTS_EXECUTED),
        "leave_one_out_calculations": int(LEAVE_ONE_OUT_CALCULATIONS),
    }


def _activity_is_zero() -> bool:
    counters = _activity_counters()
    return bool(
        counters["phase_d_statistics_calculated"] is False
        and counters["permutations_executed"] == 0
        and counters["bootstrap_valid_replicates"] == 0
        and counters["secondary_tests_executed"] == 0
        and counters["leave_one_out_calculations"] == 0
    )


def _verify_governed_hashes(
    root: Path, recorder: CheckRecorder
) -> dict[str, str]:
    observed: dict[str, str] = {}
    for relative, expected in EXPECTED_HASHES.items():
        path = _require_regular_file(root, relative)
        digest = _sha256(path)
        observed[relative] = digest
        recorder.add(
            f"sha256::{relative}", expected, digest, digest == expected
        )
    if not recorder.passed:
        raise PhaseDExecutionError(
            "A governed Phase D or Phase A input hash is invalid."
        )
    return observed


def _load_phase_a_patient_metrics(
    root: Path, recorder: CheckRecorder
) -> pd.DataFrame:
    frame = pd.read_csv(
        root / PHASE_A_PATIENT_METRICS_RELATIVE,
        dtype={"patient_id": str},
        float_precision="round_trip",
    )
    if tuple(frame.columns) != PATIENT_METRIC_COLUMNS:
        raise PhaseDExecutionError("Phase A patient-metric schema is not exact.")
    frame = frame.copy()
    frame["patient_id"] = _integral_array(frame["patient_id"], "patient_id")
    frame["outer_fold"] = _integral_array(frame["outer_fold"], "outer_fold")
    frame["n_spectra"] = _integral_array(frame["n_spectra"], "n_spectra")
    metric_columns = (
        "mae_mmol_L",
        "mse_mmol2_L2",
        "rmse_mmol_L",
        "bias_mmol_L",
    )
    for column in metric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    metric_values = frame.loc[:, list(metric_columns)].to_numpy(dtype=np.float64)
    finite_metrics = bool(np.isfinite(metric_values).all())
    rmse_expected = np.sqrt(frame["mse_mmol2_L2"].to_numpy(dtype=np.float64))
    rmse_consistent = bool(
        np.allclose(
            frame["rmse_mmol_L"].to_numpy(dtype=np.float64),
            rmse_expected,
            rtol=0.0,
            atol=NUMERICAL_ATOL,
        )
    )
    fold_patient_counts = {
        int(key): int(value)
        for key, value in frame.groupby("outer_fold")["patient_id"]
        .nunique()
        .to_dict()
        .items()
    }
    conditions = {
        "rows": len(frame) == EXPECTED_PATIENTS,
        "unique_patient_id": frame["patient_id"].is_unique,
        "positive_spectrum_counts": bool((frame["n_spectra"] > 0).all()),
        "total_spectra": int(frame["n_spectra"].sum()) == EXPECTED_SPECTRA,
        "outer_folds": set(frame["outer_fold"]) == set(range(1, 6)),
        "seven_patients_per_fold": fold_patient_counts
        == {fold: EXPECTED_PATIENTS_PER_FOLD for fold in range(1, 6)},
        "metrics_finite": finite_metrics,
        "mse_nonnegative": bool((frame["mse_mmol2_L2"] >= 0.0).all()),
        "rmse_equals_sqrt_mse": rmse_consistent,
    }
    for name, passed in conditions.items():
        recorder.add(f"phase_a_patient_metrics::{name}", True, passed, passed)
    if not all(conditions.values()):
        raise PhaseDExecutionError("Phase A patient metrics are structurally invalid.")
    return frame.sort_values("patient_id", kind="mergesort").reset_index(drop=True)


def _load_outer_manifest_mapping(
    root: Path, recorder: CheckRecorder, metrics: pd.DataFrame
) -> tuple[pd.DataFrame, dict[int, int]]:
    # The frozen manifest contains other fields; only patient/fold structure is
    # selected.  No reference or outcome column is materialized.
    frame = pd.read_csv(
        root / OUTER_MANIFEST_RELATIVE,
        usecols=list(MANIFEST_COLUMNS),
        float_precision="round_trip",
    ).loc[:, list(MANIFEST_COLUMNS)]
    frame["patient_id"] = _integral_array(frame["patient_id"], "patient_id")
    frame["outer_test_fold"] = _integral_array(
        frame["outer_test_fold"], "outer_test_fold"
    )
    fold_nunique = frame.groupby("patient_id")["outer_test_fold"].nunique()
    mapping_frame = (
        frame.drop_duplicates(["patient_id", "outer_test_fold"])
        .sort_values("patient_id", kind="mergesort")
        .reset_index(drop=True)
    )
    mapping = {
        int(row.patient_id): int(row.outer_test_fold)
        for row in mapping_frame.itertuples(index=False)
    }
    row_counts = frame.groupby("patient_id").size().astype(int).to_dict()
    metric_counts = {
        int(row.patient_id): int(row.n_spectra)
        for row in metrics.itertuples(index=False)
    }
    metric_mapping = {
        int(row.patient_id): int(row.outer_fold)
        for row in metrics.itertuples(index=False)
    }
    fold_patient_counts = {
        int(key): int(value)
        for key, value in mapping_frame.groupby("outer_test_fold")["patient_id"]
        .nunique()
        .to_dict()
        .items()
    }
    conditions = {
        "rows": len(frame) == EXPECTED_SPECTRA,
        "patients": int(frame["patient_id"].nunique()) == EXPECTED_PATIENTS,
        "one_fold_per_patient": bool(fold_nunique.eq(1).all()),
        "seven_patients_per_fold": fold_patient_counts
        == {fold: EXPECTED_PATIENTS_PER_FOLD for fold in range(1, 6)},
        "patient_spectrum_counts_match": row_counts == metric_counts,
        "patient_fold_mapping_matches": mapping == metric_mapping,
    }
    for name, passed in conditions.items():
        recorder.add(f"outer_manifest::{name}", True, passed, passed)
    if not all(conditions.values()):
        raise PhaseDExecutionError(
            "Frozen participant-disjoint manifest mapping is invalid."
        )
    return frame, mapping


def _load_metadata_patient_variables(
    root: Path, recorder: CheckRecorder, metrics: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, Any]]:
    # This exact usecols contract is the complete semantic metadata access in
    # preflight.  No other metadata field is requested or retained.
    frame = pd.read_csv(
        root / METADATA_RELATIVE,
        usecols=list(METADATA_COLUMNS),
        float_precision="round_trip",
    ).loc[:, list(METADATA_COLUMNS)]
    frame["patient_id"] = _integral_array(frame["patient_id"], "patient_id")
    for column in ("collection_depth_um", "skin_thickness_um"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    depth = frame["collection_depth_um"].to_numpy(dtype=np.float64)
    skin = frame["skin_thickness_um"].to_numpy(dtype=np.float64)
    depth_unique = frame.groupby("patient_id")["collection_depth_um"].nunique(
        dropna=False
    )
    skin_unique = frame.groupby("patient_id")["skin_thickness_um"].nunique(
        dropna=False
    )
    metadata_counts = frame.groupby("patient_id").size().astype(int).to_dict()
    metric_counts = {
        int(row.patient_id): int(row.n_spectra)
        for row in metrics.itertuples(index=False)
    }
    metric_patients = set(metrics["patient_id"].astype(int))
    metadata_patients = set(frame["patient_id"].astype(int))
    conditions = {
        "rows": len(frame) == EXPECTED_SPECTRA,
        "patients": int(frame["patient_id"].nunique()) == EXPECTED_PATIENTS,
        "collection_depth_complete_finite": bool(np.isfinite(depth).all()),
        "skin_thickness_complete_finite": bool(np.isfinite(skin).all()),
        "one_collection_depth_per_patient": bool(depth_unique.eq(1).all()),
        "one_skin_thickness_per_patient": bool(skin_unique.eq(1).all()),
        "patient_identity_match": metadata_patients == metric_patients,
        "patient_spectrum_counts_match": metadata_counts == metric_counts,
    }
    for name, passed in conditions.items():
        recorder.add(f"metadata::{name}", True, passed, passed)
    if not all(conditions.values()):
        raise PhaseDExecutionError("Phase D metadata structure is invalid.")

    # Selection of the sole value occurs only after exact uniqueness and
    # completeness have been proven for every patient.
    patient_variables = (
        frame.drop_duplicates(list(METADATA_COLUMNS))
        .sort_values("patient_id", kind="mergesort")
        .reset_index(drop=True)
    )
    if len(patient_variables) != EXPECTED_PATIENTS:
        raise PhaseDExecutionError(
            "Metadata did not reduce to exactly one validated row per patient."
        )
    details = {
        "metadata_rows": int(len(frame)),
        "metadata_patients": int(frame["patient_id"].nunique()),
        "complete_collection_depth_patients": int(
            frame.loc[np.isfinite(depth), "patient_id"].nunique()
        ),
        "complete_skin_thickness_patients": int(
            frame.loc[np.isfinite(skin), "patient_id"].nunique()
        ),
        "one_collection_depth_per_patient": conditions[
            "one_collection_depth_per_patient"
        ],
        "one_skin_thickness_per_patient": conditions[
            "one_skin_thickness_per_patient"
        ],
        "patient_identity_match": conditions["patient_identity_match"],
    }
    return patient_variables, details


def _construct_patient_table(
    metrics: pd.DataFrame,
    patient_variables: pd.DataFrame,
    recorder: CheckRecorder,
) -> pd.DataFrame:
    merged = metrics.merge(
        patient_variables,
        on="patient_id",
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    if not merged["_merge"].eq("both").all():
        raise PhaseDExecutionError("Patient-level structural merge is incomplete.")
    merged = merged.drop(columns="_merge").loc[:, list(PATIENT_TABLE_COLUMNS)]
    merged = merged.sort_values("patient_id", kind="mergesort").reset_index(
        drop=True
    )
    numeric = merged.loc[:, list(PATIENT_TABLE_COLUMNS)].to_numpy(dtype=np.float64)
    conditions = {
        "rows": len(merged) == EXPECTED_PATIENTS,
        "schema": tuple(merged.columns) == PATIENT_TABLE_COLUMNS,
        "patient_id_unique": merged["patient_id"].is_unique,
        "all_values_finite": bool(np.isfinite(numeric).all()),
        "total_spectra": int(merged["n_spectra"].sum()) == EXPECTED_SPECTRA,
    }
    for name, passed in conditions.items():
        recorder.add(f"patient_structural_table::{name}", True, passed, passed)
    if not all(conditions.values()):
        raise PhaseDExecutionError(
            "The in-memory Phase D patient structural table is invalid."
        )
    return merged


def _call_name(call: ast.Call) -> str:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return ""


def _verify_evaluate_path_implemented(
    script_path: Path,
) -> tuple[bool, dict[str, Any], str]:
    source_bytes = script_path.read_bytes()
    source = source_bytes.decode("utf-8")
    audited_script_sha256 = hashlib.sha256(source_bytes).hexdigest()
    tree = ast.parse(source)
    functions = {
        node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
    }
    required = {
        "run_evaluate_mode",
        "_spearman_rho",
        "_monte_carlo_permutation_test",
        "_run_primary_analysis",
        "_bootstrap_primary_rho",
        "_run_secondary_analyses",
        "_benjamini_hochberg",
        "_build_cd_group_summary",
        "_leave_one_out_influence",
        "_build_phase_d_results",
        "_publish_evaluation_results",
    }
    sensitive = required | {"_mint_evaluation_capability"}
    call_graph: dict[str, set[str]] = {}
    for name, node in functions.items():
        call_graph[name] = {
            _call_name(call)
            for call in ast.walk(node)
            if isinstance(call, ast.Call) and _call_name(call) in functions
        }
    reachable: set[str] = set()
    pending = ["run_preflight_mode"]
    while pending:
        name = pending.pop()
        if name in reachable:
            continue
        reachable.add(name)
        pending.extend(call_graph.get(name, set()) - reachable)

    prohibited_call_names = {
        "spearmanr",
        "rankdata",
        "default_rng",
        "permutation",
        "choice",
        "quantile",
    }
    reachable_prohibited_calls = sorted(
        {
            _call_name(call)
            for name in reachable
            for call in ast.walk(functions[name])
            if isinstance(call, ast.Call)
            and _call_name(call) in prohibited_call_names
        }
    )
    evaluate_node = functions.get("run_evaluate_mode")
    ordered_calls = (
        [
            _call_name(call)
            for call in sorted(
                (node for node in ast.walk(evaluate_node) if isinstance(node, ast.Call)),
                key=lambda node: (node.lineno, node.col_offset),
            )
        ]
        if evaluate_node is not None
        else []
    )
    required_sequence = (
        "_build_preflight_report",
        "_mint_evaluation_capability",
        "_run_primary_analysis",
        "_bootstrap_primary_rho",
        "_run_secondary_analyses",
        "_build_cd_group_summary",
        "_leave_one_out_influence",
        "_build_phase_d_results",
        "_publish_evaluation_results",
    )
    positions = [
        ordered_calls.index(name) if name in ordered_calls else -1
        for name in required_sequence
    ]
    sequence_valid = bool(
        all(position >= 0 for position in positions)
        and positions == sorted(positions)
    )
    guarded = all(
        any(
            isinstance(call, ast.Call)
            and _call_name(call) == "_require_evaluation_capability"
            for call in ast.walk(functions[name])
        )
        for name in (
            "_spearman_rho",
            "_monte_carlo_permutation_test",
            "_run_primary_analysis",
            "_bootstrap_primary_rho",
            "_run_secondary_analyses",
            "_benjamini_hochberg",
            "_build_cd_group_summary",
            "_leave_one_out_influence",
            "_build_phase_d_results",
            "_publish_evaluation_results",
        )
    )
    no_asymptotic_pvalue_access = not any(
        isinstance(node, ast.Attribute) and node.attr == "pvalue"
        for node in ast.walk(tree)
    )
    constants_valid = bool(
        PRIMARY_PERMUTATIONS == 100_000
        and PRIMARY_PERMUTATION_SEED == 20260804
        and PRIMARY_BOOTSTRAP_VALID_REPLICATES == 10_000
        and PRIMARY_BOOTSTRAP_SEED == 20260804
        and SECONDARY_PERMUTATIONS == 100_000
        and SECONDARY_SEEDS
        == {"SC_MAE": 20260805, "CD_RMSE": 20260806, "CD_BIAS": 20260807}
        and BH_FDR_Q == 0.05
    )
    function_sources = {
        name: ast.get_source_segment(source, node) or ""
        for name, node in functions.items()
    }
    function_formula_snippets = {
        "_spearman_rho": (
            "rankdata(x_array, method=\"average\")",
            "rankdata(y_array, method=\"average\")",
            "len(np.unique(x_array)) < 2",
            "len(np.unique(y_array)) < 2",
        ),
        "_monte_carlo_permutation_test": (
            "rng.permutation(np.asarray(y, dtype=np.float64))",
            "if abs(permuted_rho) >= abs(observed_rho):",
            "(extreme_count + 1) / (permutations + 1)",
            "PERMUTATIONS_EXECUTED += 1",
        ),
        "_run_primary_analysis": (
            "patient_table[\"collection_depth_um\"]",
            "patient_table[\"mae_mmol_L\"]",
            "PRIMARY_PERMUTATIONS",
            "PRIMARY_PERMUTATION_SEED",
        ),
        "_bootstrap_primary_rho": (
            "np.random.default_rng(PRIMARY_BOOTSTRAP_SEED)",
            "rng.choice(indices, size=n_patients, replace=True)",
            "while valid < PRIMARY_BOOTSTRAP_VALID_REPLICATES:",
            "if rho is None:",
            "rejected += 1",
            "method=\"linear\"",
        ),
        "_benjamini_hochberg": (
            "sorted_values * 3.0 / np.arange(1, 4, dtype=np.float64)",
            "np.minimum.accumulate(adjusted_sorted[::-1])[::-1]",
        ),
        "_run_secondary_analyses": (
            "SECONDARY_SEEDS[\"SC_MAE\"]",
            "SECONDARY_SEEDS[\"CD_RMSE\"]",
            "SECONDARY_SEEDS[\"CD_BIAS\"]",
            "adjustment_values.append(1.0)",
        ),
        "_cd_group_label": (
            "140.0 <= value <= 200.0",
            "240.0 <= value <= 270.0",
            "280.0 <= value <= 320.0",
            "return \"UNMAPPED\"",
        ),
        "_leave_one_out_influence": (
            "for omitted_patient in patient_table[\"patient_id\"]",
            "rho - full_rho",
            "\"p_value_calculated\": False",
            "\"patient_excluded_from_primary\": False",
        ),
    }
    formula_checks = {
        name: all(
            snippet in function_sources.get(name, "") for snippet in snippets
        )
        for name, snippets in function_formula_snippets.items()
    }
    frozen_formulas_present = bool(formula_checks and all(formula_checks.values()))
    implemented = bool(
        required.issubset(functions)
        and not (reachable & sensitive)
        and not reachable_prohibited_calls
        and sequence_valid
        and guarded
        and no_asymptotic_pvalue_access
        and constants_valid
        and frozen_formulas_present
        and "--evaluate" in source
    )
    return implemented, {
        "required_functions_present": required.issubset(functions),
        "preflight_reaches_sensitive_function": bool(reachable & sensitive),
        "preflight_prohibited_statistical_calls": reachable_prohibited_calls,
        "evaluate_sequence_valid": sequence_valid,
        "sensitive_functions_capability_guarded": guarded,
        "asymptotic_spearman_pvalue_access_present": not no_asymptotic_pvalue_access,
        "frozen_constants_valid": constants_valid,
        "frozen_formula_snippets_present": frozen_formulas_present,
        "function_formula_checks": formula_checks,
    }, audited_script_sha256


def _run_structural_gate(
    root: Path, recorder: CheckRecorder
) -> tuple[StructuralContext, dict[str, Any]]:
    governed_hashes = _verify_governed_hashes(root, recorder)
    metrics = _load_phase_a_patient_metrics(root, recorder)
    _, manifest_mapping = _load_outer_manifest_mapping(root, recorder, metrics)
    patient_variables, metadata_details = _load_metadata_patient_variables(
        root, recorder, metrics
    )
    patient_table = _construct_patient_table(metrics, patient_variables, recorder)
    metric_patients = set(metrics["patient_id"].astype(int))
    mapping_patients = set(manifest_mapping)
    table_patients = set(patient_table["patient_id"].astype(int))
    identity_match = metric_patients == mapping_patients == table_patients
    recorder.add(
        "all_patient_identities_match",
        True,
        identity_match,
        identity_match,
    )
    (
        evaluate_implemented,
        evaluate_details,
        audited_script_sha256,
    ) = _verify_evaluate_path_implemented(
        root / SCRIPT_RELATIVE
    )
    recorder.add(
        "future_evaluate_path_implemented",
        True,
        evaluate_implemented,
        evaluate_implemented,
        json.dumps(evaluate_details, sort_keys=True),
    )
    current_hashes = {
        relative: _sha256(root / relative) for relative in EXPECTED_HASHES
    }
    hashes_stable = current_hashes == governed_hashes == EXPECTED_HASHES
    recorder.add(
        "governed_inputs_stable_through_preflight",
        True,
        hashes_stable,
        hashes_stable,
    )
    script_stable = _sha256(root / SCRIPT_RELATIVE) == audited_script_sha256
    recorder.add(
        "script_28_bytes_match_ast_audit",
        audited_script_sha256,
        _sha256(root / SCRIPT_RELATIVE),
        script_stable,
    )
    zero_activity = _activity_is_zero()
    recorder.add(
        "phase_d_preflight_activity_zero",
        True,
        zero_activity,
        zero_activity,
    )
    if not recorder.passed:
        raise PhaseDExecutionError("Phase D structural preflight gate failed.")
    observed = {
        "protocol_hash_valid": governed_hashes[PROTOCOL_RELATIVE.as_posix()]
        == EXPECTED_HASHES[PROTOCOL_RELATIVE.as_posix()],
        "phase_a_governed_inputs_valid": True,
        "phase_a_patients": int(len(metrics)),
        "phase_a_spectra": int(metrics["n_spectra"].sum()),
        "metadata_patients": metadata_details["metadata_patients"],
        "complete_collection_depth_patients": metadata_details[
            "complete_collection_depth_patients"
        ],
        "complete_skin_thickness_patients": metadata_details[
            "complete_skin_thickness_patients"
        ],
        "one_collection_depth_per_patient": metadata_details[
            "one_collection_depth_per_patient"
        ],
        "one_skin_thickness_per_patient": metadata_details[
            "one_skin_thickness_per_patient"
        ],
        "patient_identity_match": identity_match,
        "in_memory_patient_table_rows": int(len(patient_table)),
        "in_memory_patient_table_schema_exact": tuple(patient_table.columns)
        == PATIENT_TABLE_COLUMNS,
        "evaluate_path_implemented": evaluate_implemented,
    }
    return StructuralContext(
        patient_table,
        governed_hashes,
        audited_script_sha256,
    ), observed


def _build_preflight_report(root: Path) -> tuple[dict[str, Any], StructuralContext]:
    recorder = CheckRecorder()
    context, observed = _run_structural_gate(root, recorder)
    counters = _activity_counters()
    script_hash = context.audited_script_sha256
    report = {
        "schema_version": "1.0",
        "engine_version": ENGINE_VERSION,
        "artifact_type": "PHASE_D_EXECUTION_PREFLIGHT",
        "mode": "PREFLIGHT_ONLY",
        "status": "PASS" if recorder.passed and _activity_is_zero() else "FAIL",
        "created_at_utc": _utc_now(),
        "phase_d_evaluation_authorized_by_this_run": False,
        "metadata_access_boundary": {
            "permitted_columns": list(METADATA_COLUMNS),
            "columns_loaded": list(METADATA_COLUMNS),
            "access_state": "COMPLETE_PERMITTED_COLUMNS_ONLY",
            "any_other_metadata_column_loaded": False,
            "phase_b_result_accessed": False,
        },
        "operation_counters": counters,
        "expected": {
            "patients": EXPECTED_PATIENTS,
            "spectra": EXPECTED_SPECTRA,
            "outer_folds": EXPECTED_OUTER_FOLDS,
            "patients_per_fold": EXPECTED_PATIENTS_PER_FOLD,
            "patient_table_columns": list(PATIENT_TABLE_COLUMNS),
        },
        "observed": observed,
        "in_memory_patient_table": {
            "rows": int(len(context.patient_table)),
            "columns": list(context.patient_table.columns),
            "saved_during_preflight": False,
            "association_or_group_statistic_calculated": False,
        },
        "frozen_evaluate_contract": {
            "primary": "collection_depth_um vs patient MAE; Spearman rho; two-sided",
            "permutations": PRIMARY_PERMUTATIONS,
            "primary_permutation_seed": PRIMARY_PERMUTATION_SEED,
            "extreme_rule": "abs(rho_perm) >= abs(rho_obs)",
            "monte_carlo_plus_one": "(b + 1) / (B + 1)",
            "bootstrap_unit": "PATIENT_PAIR",
            "bootstrap_valid_replicates": PRIMARY_BOOTSTRAP_VALID_REPLICATES,
            "bootstrap_seed": PRIMARY_BOOTSTRAP_SEED,
            "bootstrap_rng_separate_from_permutation_rng": True,
            "bootstrap_undefined_draw_rule": "REDRAW_CONTINUING_RNG_STREAM",
            "bootstrap_interval": "LINEAR_PERCENTILE_2.5_97.5",
            "secondary_seeds": SECONDARY_SEEDS,
            "secondary_family_size": 3,
            "bh_fdr_q": BH_FDR_Q,
            "cd_groups": ["140-200", "240-270", "280-320", "UNMAPPED"],
            "leave_one_out": "EVERY_PATIENT; RHO_ONLY; NO_P_VALUES; NO_EXCLUSION",
            "interpretation": REQUIRED_INTERPRETATION,
            "cd_classification": CD_CLASSIFICATION,
        },
        "hashes": {
            **context.governed_hashes,
            SCRIPT_RELATIVE.as_posix(): script_hash,
        },
        "checks": recorder.checks,
        "outputs": {"preflight_json": PREFLIGHT_RELATIVE.as_posix()},
    }
    if report["status"] != "PASS" or not _json_numbers_finite(report):
        raise PhaseDExecutionError("Refusing to publish a failed Phase D preflight.")
    return report, context


def _verify_preflight_authorities(root: Path, report: dict[str, Any]) -> None:
    if report.get("status") != "PASS":
        return
    observed_inputs = {
        relative: _sha256(_require_regular_file(root, relative))
        for relative in EXPECTED_HASHES
    }
    reported_hashes = report.get("hashes", {})
    reported_inputs = {
        relative: reported_hashes.get(relative) for relative in EXPECTED_HASHES
    }
    script_path = _require_regular_file(root, SCRIPT_RELATIVE)
    script_hash = _sha256(script_path)
    if (
        observed_inputs != EXPECTED_HASHES
        or reported_inputs != EXPECTED_HASHES
        or reported_hashes.get(SCRIPT_RELATIVE.as_posix()) != script_hash
    ):
        raise PhaseDExecutionError(
            "A governed input or Script 28 changed before preflight publication."
        )


def _publish_preflight(root: Path, report: dict[str, Any]) -> str:
    diagnostics = root / DIAGNOSTICS_RELATIVE
    target_directory = root / PHASE_D_RELATIVE
    target_path = root / PREFLIGHT_RELATIVE
    if target_directory.exists() or target_directory.is_symlink():
        raise PhaseDExecutionError(
            f"Refusing to overwrite existing Phase D output area: {target_directory}"
        )
    created_diagnostics = False
    if diagnostics.exists() or diagnostics.is_symlink():
        if diagnostics.is_symlink() or not diagnostics.is_dir():
            raise PhaseDExecutionError(f"Unsafe diagnostics directory: {diagnostics}")
    else:
        diagnostics.mkdir()
        created_diagnostics = True
    if diagnostics.resolve().parent != root.resolve():
        raise PhaseDExecutionError("Diagnostics directory escapes the project root.")
    staging = Path(tempfile.mkdtemp(prefix=".phase_d_preflight.", dir=diagnostics))
    published = False
    try:
        staged_path = staging / target_path.name
        text = json.dumps(
            _json_safe(report), indent=2, sort_keys=True, allow_nan=False
        ) + "\n"
        with staged_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if _read_json_object(staged_path) != report:
            raise PhaseDExecutionError("Staged preflight round-trip mismatch.")
        _verify_preflight_authorities(root, report)
        staging.rename(target_directory)
        published = True
        _verify_preflight_authorities(root, report)
        if _read_json_object(target_path) != report:
            raise PhaseDExecutionError("Published preflight round-trip mismatch.")
        return _sha256(target_path)
    except BaseException:
        if published and target_directory.is_dir() and not target_directory.is_symlink():
            shutil.rmtree(target_directory)
        raise
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)
        if (
            created_diagnostics
            and diagnostics.is_dir()
            and not diagnostics.is_symlink()
            and not any(diagnostics.iterdir())
        ):
            diagnostics.rmdir()


def _failure_report(root: Path, exc: BaseException) -> dict[str, Any]:
    script_path = root / SCRIPT_RELATIVE
    script_hash = _sha256(script_path) if script_path.is_file() else "UNAVAILABLE"
    return {
        "schema_version": "1.0",
        "engine_version": ENGINE_VERSION,
        "artifact_type": "PHASE_D_EXECUTION_PREFLIGHT",
        "mode": "PREFLIGHT_ONLY",
        "status": "FAIL",
        "created_at_utc": _utc_now(),
        "phase_d_evaluation_authorized_by_this_run": False,
        "metadata_access_boundary": {
            "permitted_columns": list(METADATA_COLUMNS),
            "columns_loaded": [],
            "access_state": "UNKNOWN_OR_PARTIAL_AFTER_EXCEPTION",
            "any_other_metadata_column_loaded": None,
            "phase_b_result_accessed": False,
        },
        "operation_counters": _activity_counters(),
        "observed": {
            "protocol_hash_valid": None,
            "phase_a_governed_inputs_valid": None,
            "phase_a_patients": None,
            "phase_a_spectra": None,
            "metadata_patients": None,
            "complete_collection_depth_patients": None,
            "complete_skin_thickness_patients": None,
            "one_collection_depth_per_patient": None,
            "one_skin_thickness_per_patient": None,
            "patient_identity_match": None,
            "evaluate_path_implemented": None,
        },
        "hashes": {SCRIPT_RELATIVE.as_posix(): script_hash},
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


def _print_preflight_summary(
    report: dict[str, Any], script_hash: str, preflight_hash: str
) -> None:
    observed = report.get("observed", {})
    counters = report.get("operation_counters", {})
    def display(value: Any) -> Any:
        return "UNAVAILABLE" if value is None else value

    print("PHASE D EXECUTION PREFLIGHT")
    print()
    print(f"Status: {report.get('status', 'FAIL')}")
    print(
        "Protocol hash valid: "
        f"{display(observed.get('protocol_hash_valid'))}"
    )
    print(
        "Phase A governed inputs valid: "
        f"{display(observed.get('phase_a_governed_inputs_valid'))}"
    )
    print(f"Phase A patients: {display(observed.get('phase_a_patients'))}")
    print(f"Phase A spectra: {display(observed.get('phase_a_spectra'))}")
    print(f"Metadata patients: {display(observed.get('metadata_patients'))}")
    print(
        "Complete Critical Depth patients: "
        f"{display(observed.get('complete_collection_depth_patients'))}"
    )
    print(
        "Complete skin-thickness patients: "
        f"{display(observed.get('complete_skin_thickness_patients'))}"
    )
    print(
        "One Critical Depth per patient: "
        f"{display(observed.get('one_collection_depth_per_patient'))}"
    )
    print(
        "One skin thickness per patient: "
        f"{display(observed.get('one_skin_thickness_per_patient'))}"
    )
    print(
        "Patient identity match: "
        f"{display(observed.get('patient_identity_match'))}"
    )
    print(
        "Phase D statistics calculated: "
        f"{counters.get('phase_d_statistics_calculated', False)}"
    )
    print(f"Permutations executed: {counters.get('permutations_executed', 0)}")
    print(
        "Bootstrap valid replicates: "
        f"{counters.get('bootstrap_valid_replicates', 0)}"
    )
    print(
        "Secondary tests executed: "
        f"{counters.get('secondary_tests_executed', 0)}"
    )
    print(
        "Leave-one-out calculations: "
        f"{counters.get('leave_one_out_calculations', 0)}"
    )
    print(
        "Evaluate path implemented: "
        f"{display(observed.get('evaluate_path_implemented'))}"
    )
    print(f"Script 28 SHA-256: {script_hash}")
    print(f"Preflight SHA-256: {preflight_hash}")
    print("STOP.")


def run_preflight_mode() -> int:
    root = _locate_root()
    target = root / PHASE_D_RELATIVE
    if target.exists() or target.is_symlink():
        raise PhaseDExecutionError(
            f"Refusing to overwrite existing Phase D output area: {target}"
        )
    try:
        report, _ = _build_preflight_report(root)
    except BaseException as exc:
        report = _failure_report(root, exc)
    preflight_hash = _publish_preflight(root, report)
    script_hash = _sha256(root / SCRIPT_RELATIVE)
    _print_preflight_summary(report, script_hash, preflight_hash)
    return 0 if report.get("status") == "PASS" else 1


def _require_evaluation_capability(capability: _EvaluationCapability) -> None:
    if (
        not isinstance(capability, _EvaluationCapability)
        or capability._sentinel is not _EVALUATION_SENTINEL
    ):
        raise PhaseDExecutionError("Phase D evaluation capability is absent.")


def _deterministic_preflight_equal(
    published: dict[str, Any], fresh: dict[str, Any]
) -> bool:
    left = json.loads(json.dumps(_json_safe(published), allow_nan=False))
    right = json.loads(json.dumps(_json_safe(fresh), allow_nan=False))
    left.pop("created_at_utc", None)
    right.pop("created_at_utc", None)
    return left == right


def _mint_evaluation_capability(
    report: dict[str, Any], script_sha256: str, preflight_sha256: str
) -> _EvaluationCapability:
    if (
        report.get("status") != "PASS"
        or report.get("phase_d_evaluation_authorized_by_this_run") is not False
        or not _activity_is_zero()
        or SHA256_PATTERN.fullmatch(script_sha256) is None
        or SHA256_PATTERN.fullmatch(preflight_sha256) is None
        or report.get("hashes", {}).get(SCRIPT_RELATIVE.as_posix())
        != script_sha256
    ):
        raise PhaseDExecutionError(
            "A fresh complete zero-activity preflight is required for evaluation."
        )
    governed = {
        relative: str(report["hashes"][relative]) for relative in EXPECTED_HASHES
    }
    if governed != EXPECTED_HASHES:
        raise PhaseDExecutionError("Evaluation capability hash provenance is invalid.")
    return _EvaluationCapability(
        _EVALUATION_SENTINEL,
        script_sha256,
        preflight_sha256,
        governed,
    )


def _spearman_rho(
    capability: _EvaluationCapability,
    x: np.ndarray,
    y: np.ndarray,
) -> float | None:
    _require_evaluation_capability(capability)
    from scipy.stats import rankdata

    x_array = np.asarray(x, dtype=np.float64)
    y_array = np.asarray(y, dtype=np.float64)
    if (
        x_array.ndim != 1
        or y_array.ndim != 1
        or len(x_array) != len(y_array)
        or len(x_array) < 2
        or not np.isfinite(x_array).all()
        or not np.isfinite(y_array).all()
    ):
        raise PhaseDExecutionError("Spearman input vectors are invalid.")
    if len(np.unique(x_array)) < 2 or len(np.unique(y_array)) < 2:
        return None
    x_rank = np.asarray(rankdata(x_array, method="average"), dtype=np.float64)
    y_rank = np.asarray(rankdata(y_array, method="average"), dtype=np.float64)
    x_centered = x_rank - np.mean(x_rank)
    y_centered = y_rank - np.mean(y_rank)
    denominator = float(
        np.sqrt(np.dot(x_centered, x_centered) * np.dot(y_centered, y_centered))
    )
    if not np.isfinite(denominator) or denominator <= 0.0:
        return None
    rho = float(np.dot(x_centered, y_centered) / denominator)
    if not np.isfinite(rho):
        return None
    return float(np.clip(rho, -1.0, 1.0))


def _monte_carlo_permutation_test(
    capability: _EvaluationCapability,
    x: np.ndarray,
    y: np.ndarray,
    observed_rho: float,
    permutations: int,
    seed: int,
) -> dict[str, Any]:
    global PERMUTATIONS_EXECUTED
    _require_evaluation_capability(capability)
    if permutations != 100_000 or not np.isfinite(observed_rho):
        raise PhaseDExecutionError("Frozen permutation contract is invalid.")
    rng = np.random.default_rng(int(seed))
    extreme_count = 0
    for _ in range(int(permutations)):
        permuted_y = rng.permutation(np.asarray(y, dtype=np.float64))
        permuted_rho = _spearman_rho(capability, x, permuted_y)
        if permuted_rho is None:
            raise PhaseDExecutionError(
                "A permutation unexpectedly produced undefined Spearman rho."
            )
        if abs(permuted_rho) >= abs(observed_rho):
            extreme_count += 1
        PERMUTATIONS_EXECUTED += 1
    p_value = float((extreme_count + 1) / (permutations + 1))
    return {
        "permutations": int(permutations),
        "seed": int(seed),
        "extreme_count": int(extreme_count),
        "extreme_rule": "abs(rho_perm) >= abs(rho_obs)",
        "plus_one_correction": True,
        "monte_carlo_two_sided_p_value": p_value,
    }


def _run_primary_analysis(
    capability: _EvaluationCapability, patient_table: pd.DataFrame
) -> dict[str, Any]:
    global PHASE_D_STATISTICS_CALCULATED
    _require_evaluation_capability(capability)
    x = patient_table["collection_depth_um"].to_numpy(dtype=np.float64)
    y = patient_table["mae_mmol_L"].to_numpy(dtype=np.float64)
    observed_rho = _spearman_rho(capability, x, y)
    if observed_rho is None:
        raise PhaseDExecutionError(
            "Primary CD or MAE is constant; the frozen primary test is non-estimable."
        )
    permutation = _monte_carlo_permutation_test(
        capability,
        x,
        y,
        observed_rho,
        PRIMARY_PERMUTATIONS,
        PRIMARY_PERMUTATION_SEED,
    )
    PHASE_D_STATISTICS_CALCULATED = True
    return {
        "diagnostic_variable": "collection_depth_um",
        "outcome": "mae_mmol_L",
        "n_patients": int(len(patient_table)),
        "spearman_rho": observed_rho,
        **permutation,
        "alpha": PRIMARY_ALPHA,
        "decision_rule": "p < 0.05",
        "p_value_type": "TWO_SIDED_MONTE_CARLO_PERMUTATION",
    }


def _bootstrap_primary_rho(
    capability: _EvaluationCapability, patient_table: pd.DataFrame
) -> dict[str, Any]:
    global BOOTSTRAP_VALID_REPLICATES
    _require_evaluation_capability(capability)
    x = patient_table["collection_depth_um"].to_numpy(dtype=np.float64)
    y = patient_table["mae_mmol_L"].to_numpy(dtype=np.float64)
    n_patients = len(patient_table)
    indices = np.arange(n_patients, dtype=np.int64)
    rng = np.random.default_rng(PRIMARY_BOOTSTRAP_SEED)
    valid_values = np.empty(PRIMARY_BOOTSTRAP_VALID_REPLICATES, dtype=np.float64)
    attempted = 0
    rejected = 0
    valid = 0
    while valid < PRIMARY_BOOTSTRAP_VALID_REPLICATES:
        sampled = rng.choice(indices, size=n_patients, replace=True)
        attempted += 1
        rho = _spearman_rho(capability, x[sampled], y[sampled])
        if rho is None:
            rejected += 1
            continue
        valid_values[valid] = rho
        valid += 1
        BOOTSTRAP_VALID_REPLICATES += 1
    limits = np.quantile(valid_values, [0.025, 0.975], method="linear")
    if not np.isfinite(limits).all():
        raise PhaseDExecutionError("Primary bootstrap interval is non-finite.")
    return {
        "unit": "PATIENT_PAIR",
        "seed": PRIMARY_BOOTSTRAP_SEED,
        "rng_separate_from_permutation_rng": True,
        "attempted_draws": int(attempted),
        "valid_replicates": int(valid),
        "rejected_constant_variable_draws": int(rejected),
        "redraw_uses_continuing_rng_stream": True,
        "interval_method": "PERCENTILE_LINEAR",
        "confidence_level": 0.95,
        "rho_ci_lower": float(limits[0]),
        "rho_ci_upper": float(limits[1]),
    }


def _benjamini_hochberg(
    capability: _EvaluationCapability,
    p_values: list[float],
    estimable: list[bool],
) -> list[float]:
    _require_evaluation_capability(capability)
    values = np.asarray(p_values, dtype=np.float64)
    if (
        values.shape != (3,)
        or len(estimable) != 3
        or not np.isfinite(values).all()
        or np.any((values < 0.0) | (values > 1.0))
    ):
        raise PhaseDExecutionError("BH-FDR requires exactly three valid p-values.")
    # Non-estimable members carry p=1 only for adjustment and are placed after
    # every estimable member, including an estimable p-value exactly equal to 1.
    order = np.asarray(
        sorted(
            range(3),
            key=lambda index: (
                float(values[index]),
                0 if bool(estimable[index]) else 1,
                index,
            ),
        ),
        dtype=np.int64,
    )
    sorted_values = values[order]
    adjusted_sorted = sorted_values * 3.0 / np.arange(1, 4, dtype=np.float64)
    adjusted_sorted = np.minimum.accumulate(adjusted_sorted[::-1])[::-1]
    adjusted_sorted = np.clip(adjusted_sorted, 0.0, 1.0)
    adjusted = np.empty(3, dtype=np.float64)
    adjusted[order] = adjusted_sorted
    return [float(value) for value in adjusted]


def _run_secondary_analyses(
    capability: _EvaluationCapability, patient_table: pd.DataFrame
) -> list[dict[str, Any]]:
    global SECONDARY_TESTS_EXECUTED
    _require_evaluation_capability(capability)
    tests = (
        ("SC_MAE", "skin_thickness_um", "mae_mmol_L", SECONDARY_SEEDS["SC_MAE"]),
        ("CD_RMSE", "collection_depth_um", "rmse_mmol_L", SECONDARY_SEEDS["CD_RMSE"]),
        ("CD_BIAS", "collection_depth_um", "bias_mmol_L", SECONDARY_SEEDS["CD_BIAS"]),
    )
    results: list[dict[str, Any]] = []
    adjustment_values: list[float] = []
    for hypothesis_id, diagnostic, outcome, seed in tests:
        x = patient_table[diagnostic].to_numpy(dtype=np.float64)
        y = patient_table[outcome].to_numpy(dtype=np.float64)
        rho = _spearman_rho(capability, x, y)
        SECONDARY_TESTS_EXECUTED += 1
        if rho is None:
            result = {
                "hypothesis_id": hypothesis_id,
                "diagnostic_variable": diagnostic,
                "outcome": outcome,
                "n_patients": int(len(patient_table)),
                "estimable": False,
                "spearman_rho": None,
                "permutation_seed": int(seed),
                "permutations": 0,
                "nominal_monte_carlo_p_value": None,
                "p_value_for_bh_only": 1.0,
            }
            adjustment_values.append(1.0)
        else:
            permutation = _monte_carlo_permutation_test(
                capability,
                x,
                y,
                rho,
                SECONDARY_PERMUTATIONS,
                int(seed),
            )
            nominal = float(permutation["monte_carlo_two_sided_p_value"])
            result = {
                "hypothesis_id": hypothesis_id,
                "diagnostic_variable": diagnostic,
                "outcome": outcome,
                "n_patients": int(len(patient_table)),
                "estimable": True,
                "spearman_rho": rho,
                "permutation_seed": int(seed),
                "permutations": SECONDARY_PERMUTATIONS,
                "nominal_monte_carlo_p_value": nominal,
                "p_value_for_bh_only": nominal,
            }
            adjustment_values.append(nominal)
        results.append(result)
    adjusted = _benjamini_hochberg(
        capability,
        adjustment_values,
        [bool(result["estimable"]) for result in results],
    )
    for result, q_value in zip(results, adjusted):
        result["bh_adjusted_q_value"] = q_value
        result["bh_family_size"] = 3
        result["bh_fdr_threshold"] = BH_FDR_Q
        result["nonestimable_cannot_be_significant"] = not bool(result["estimable"])
    return results


def _cd_group_label(value: float) -> str:
    if 140.0 <= value <= 200.0:
        return "CD_140_200"
    if 240.0 <= value <= 270.0:
        return "CD_240_270"
    if 280.0 <= value <= 320.0:
        return "CD_280_320"
    return "UNMAPPED"


def _build_cd_group_summary(
    capability: _EvaluationCapability, patient_table: pd.DataFrame
) -> pd.DataFrame:
    _require_evaluation_capability(capability)
    working = patient_table.loc[:, ["collection_depth_um", "mae_mmol_L"]].copy()
    working["cd_group"] = working["collection_depth_um"].map(_cd_group_label)
    rows: list[dict[str, Any]] = []
    for label in ("CD_140_200", "CD_240_270", "CD_280_320", "UNMAPPED"):
        values = working.loc[working["cd_group"].eq(label), "mae_mmol_L"].to_numpy(
            dtype=np.float64
        )
        rows.append(
            {
                "cd_group": label,
                "n_patients": int(len(values)),
                "mean_mae_mmol_L": float(np.mean(values)) if len(values) else None,
                "median_mae_mmol_L": float(np.median(values)) if len(values) else None,
                "minimum_mae_mmol_L": float(np.min(values)) if len(values) else None,
                "maximum_mae_mmol_L": float(np.max(values)) if len(values) else None,
                "inferential_test_performed": False,
            }
        )
    return pd.DataFrame(rows)


def _leave_one_out_influence(
    capability: _EvaluationCapability,
    patient_table: pd.DataFrame,
    full_rho: float,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    global LEAVE_ONE_OUT_CALCULATIONS
    _require_evaluation_capability(capability)
    rows: list[dict[str, Any]] = []
    for omitted_patient in patient_table["patient_id"].astype(int).tolist():
        retained = patient_table.loc[
            ~patient_table["patient_id"].astype(int).eq(omitted_patient)
        ]
        rho = _spearman_rho(
            capability,
            retained["collection_depth_um"].to_numpy(dtype=np.float64),
            retained["mae_mmol_L"].to_numpy(dtype=np.float64),
        )
        LEAVE_ONE_OUT_CALCULATIONS += 1
        change = None if rho is None else float(rho - full_rho)
        sign_reversal = bool(
            rho is not None
            and ((full_rho > 0.0 and rho < 0.0) or (full_rho < 0.0 and rho > 0.0))
        )
        rows.append(
            {
                "omitted_patient_id": int(omitted_patient),
                "n_patients": int(len(retained)),
                "spearman_rho_without_patient": rho,
                "change_from_full_rho": change,
                "sign_reversal": sign_reversal,
                "p_value_calculated": False,
                "patient_excluded_from_primary": False,
            }
        )
    frame = pd.DataFrame(rows)
    finite_rhos = pd.to_numeric(
        frame["spearman_rho_without_patient"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    finite_changes = pd.to_numeric(
        frame["change_from_full_rho"], errors="coerce"
    ).to_numpy(dtype=np.float64)
    rho_mask = np.isfinite(finite_rhos)
    change_mask = np.isfinite(finite_changes)
    summary = {
        "calculations": int(len(frame)),
        "nonestimable_calculations": int((~rho_mask).sum()),
        "minimum_leave_one_out_rho": float(np.min(finite_rhos[rho_mask]))
        if rho_mask.any()
        else None,
        "maximum_leave_one_out_rho": float(np.max(finite_rhos[rho_mask]))
        if rho_mask.any()
        else None,
        "largest_absolute_change": float(
            np.max(np.abs(finite_changes[change_mask]))
        )
        if change_mask.any()
        else None,
        "any_sign_reversal": bool(frame["sign_reversal"].any()),
        "diagnostic_only": True,
        "p_values_calculated": False,
        "patient_exclusions_authorized": False,
    }
    return frame, summary


def _build_phase_d_results(
    capability: _EvaluationCapability,
    primary: dict[str, Any],
    bootstrap: dict[str, Any],
    secondary: list[dict[str, Any]],
    group_summary: pd.DataFrame,
    influence_summary: dict[str, Any],
) -> dict[str, Any]:
    _require_evaluation_capability(capability)
    import scipy

    group_records = [
        {
            str(key): None if pd.isna(value) else _json_safe(value)
            for key, value in row.items()
        }
        for row in group_summary.to_dict("records")
    ]
    result = {
        "schema_version": "1.0",
        "status": "PASS",
        "analysis_population": "FULL_35_PATIENT_PHASE_A_COHORT",
        "statistical_unit": "PATIENT",
        "primary": {**primary, "bootstrap_95_percent_ci": bootstrap},
        "rho_direction_interpretation": {
            "positive": "Higher Critical Depth ranks accompany higher MAE ranks.",
            "negative": "Higher Critical Depth ranks accompany lower MAE ranks.",
            "causal_interpretation_authorized": False,
        },
        "secondary": secondary,
        "cd_group_sensitivity": {
            "descriptive_only": True,
            "fixed_groups": ["140-200", "240-270", "280-320", "UNMAPPED"],
            "threshold_optimization_performed": False,
            "inferential_group_test_performed": False,
            "rows": group_records,
        },
        "leave_one_out_influence": influence_summary,
        "interpretation": {
            "classification": CD_CLASSIFICATION,
            "association_establishes_causation": False,
            "cd_assignment_demonstrated_randomized": False,
            "source_depth_qualification_partly_performance_informed": True,
            "skin_thickness_acquisition_and_anatomical_factors_may_confound": True,
            "significant_association_is_diagnostic_not_interventional_proof": True,
            "null_association_does_not_prove_depth_irrelevant": True,
            "full_cohort_result_is_observational_and_potentially_confounded": True,
            "favorable_subset_would_add_selection_and_circularity_concerns": True,
            "observational_non_causal": True,
            "patient_exclusion_performed": False,
            "source_15_patient_subset_used_as_primary": False,
        },
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
        "operation_counters": _activity_counters(),
    }
    if not _json_numbers_finite(_json_safe(result)):
        raise PhaseDExecutionError("Phase D result contains a non-finite value.")
    return result


def _verify_evaluation_inputs_unchanged(
    capability: _EvaluationCapability, root: Path
) -> None:
    _require_evaluation_capability(capability)
    observed = {
        relative: _sha256(_require_regular_file(root, relative))
        for relative in EXPECTED_HASHES
    }
    if observed != capability.governed_hashes or observed != EXPECTED_HASHES:
        raise PhaseDExecutionError("A governed Phase D input changed during evaluation.")
    if _sha256(root / SCRIPT_RELATIVE) != capability.script_sha256:
        raise PhaseDExecutionError("Script 28 changed during evaluation.")
    if _sha256(root / PREFLIGHT_RELATIVE) != capability.preflight_sha256:
        raise PhaseDExecutionError("Published Phase D preflight changed during evaluation.")


def _write_json(path: Path, document: dict[str, Any]) -> None:
    text = json.dumps(
        _json_safe(document), indent=2, sort_keys=True, allow_nan=False
    ) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def _parse_sidecar_text(root: Path, text: str) -> dict[str, str]:
    if not text or not text.endswith("\n") or "\r" in text:
        raise PhaseDExecutionError("Phase D sidecar is not canonical LF text.")
    entries: dict[str, str] = {}
    ordered_members: list[str] = []
    for line in text[:-1].split("\n"):
        match = re.fullmatch(r"([0-9a-f]{64})  ([^\\]+)", line)
        if match is None:
            raise PhaseDExecutionError(f"Malformed Phase D sidecar line: {line!r}")
        digest, member = match.groups()
        member_path = Path(member)
        if (
            member in entries
            or member_path.is_absolute()
            or ".." in member_path.parts
            or member_path.as_posix() != member
        ):
            raise PhaseDExecutionError(f"Unsafe Phase D sidecar member: {member}")
        resolved = (root / member_path).resolve()
        try:
            resolved.relative_to(root.resolve())
        except ValueError as exc:
            raise PhaseDExecutionError(
                f"Phase D sidecar member escapes project root: {member}"
            ) from exc
        entries[member] = digest
        ordered_members.append(member)
    if not entries or ordered_members != sorted(ordered_members):
        raise PhaseDExecutionError("Phase D sidecar members are not canonical.")
    return entries


def _publish_evaluation_results(
    capability: _EvaluationCapability,
    root: Path,
    patient_table: pd.DataFrame,
    results: dict[str, Any],
    secondary: list[dict[str, Any]],
    group_summary: pd.DataFrame,
    influence: pd.DataFrame,
) -> dict[str, str]:
    _require_evaluation_capability(capability)
    phase_d_directory = root / PHASE_D_RELATIVE
    results_directory = root / RESULTS_RELATIVE
    diagnostics = root / DIAGNOSTICS_RELATIVE
    if (
        diagnostics.is_symlink()
        or not diagnostics.is_dir()
        or diagnostics.resolve().parent != root.resolve()
        or phase_d_directory.is_symlink()
        or not phase_d_directory.is_dir()
        or phase_d_directory.resolve().parent != diagnostics.resolve()
        or results_directory.exists()
        or results_directory.is_symlink()
    ):
        raise PhaseDExecutionError("Phase D result publication target is unsafe.")
    staging = Path(tempfile.mkdtemp(prefix=".phase_d_results.", dir=diagnostics))
    if staging.resolve().parent != diagnostics.resolve():
        shutil.rmtree(staging)
        raise PhaseDExecutionError("Phase D staging directory escaped diagnostics.")
    published = False
    try:
        paths = {name: staging / name for name in RESULT_OUTPUT_NAMES}
        secondary_frame = pd.DataFrame(
            secondary, columns=list(SECONDARY_RESULT_COLUMNS)
        )
        group_frame = group_summary.loc[:, list(CD_GROUP_RESULT_COLUMNS)].copy()
        influence_frame = influence.loc[:, list(INFLUENCE_RESULT_COLUMNS)].copy()
        if (
            tuple(patient_table.columns) != PATIENT_TABLE_COLUMNS
            or len(patient_table) != EXPECTED_PATIENTS
            or tuple(secondary_frame.columns) != SECONDARY_RESULT_COLUMNS
            or len(secondary_frame) != 3
            or tuple(group_frame.columns) != CD_GROUP_RESULT_COLUMNS
            or len(group_frame) != 4
            or tuple(influence_frame.columns) != INFLUENCE_RESULT_COLUMNS
            or len(influence_frame) != EXPECTED_PATIENTS
            or not influence_frame["omitted_patient_id"].is_unique
        ):
            raise PhaseDExecutionError("Phase D result frames are structurally invalid.")
        patient_table.to_csv(
            paths[RESULT_OUTPUT_NAMES[0]], index=False, lineterminator="\n"
        )
        _write_json(paths[RESULT_OUTPUT_NAMES[1]], results)
        secondary_frame.to_csv(
            paths[RESULT_OUTPUT_NAMES[2]], index=False, lineterminator="\n"
        )
        group_frame.to_csv(
            paths[RESULT_OUTPUT_NAMES[3]], index=False, lineterminator="\n"
        )
        influence_frame.to_csv(
            paths[RESULT_OUTPUT_NAMES[4]], index=False, lineterminator="\n"
        )
        data_hashes = {
            name: _sha256(paths[name]) for name in RESULT_OUTPUT_NAMES[:5]
        }
        audit = {
            "schema_version": "1.0",
            "status": "PASS",
            "created_at_utc": _utc_now(),
            "protocol_sha256": EXPECTED_HASHES[PROTOCOL_RELATIVE.as_posix()],
            "script_28_sha256": capability.script_sha256,
            "preflight_sha256": capability.preflight_sha256,
            "governed_input_hashes": capability.governed_hashes,
            "patient_rows": int(len(patient_table)),
            "patient_identity_unique": bool(patient_table["patient_id"].is_unique),
            "operation_counters": _activity_counters(),
            "observational_non_causal": True,
            "phase_b_result_used": False,
            "model_fit_or_refit_performed": False,
            "patient_exclusion_performed": False,
            "output_hashes": data_hashes,
        }
        _write_json(paths[RESULT_OUTPUT_NAMES[5]], audit)
        governed_output_members = {
            (RESULTS_RELATIVE / name).as_posix(): _sha256(paths[name])
            for name in RESULT_OUTPUT_NAMES[:6]
        }
        sidecar_text = "".join(
            f"{digest}  {member}\n"
            for member, digest in sorted(governed_output_members.items())
        )
        paths[RESULT_OUTPUT_NAMES[6]].write_text(
            sidecar_text, encoding="ascii", newline="\n"
        )
        patient_reload = pd.read_csv(
            paths[RESULT_OUTPUT_NAMES[0]], float_precision="round_trip"
        )
        secondary_reload = pd.read_csv(
            paths[RESULT_OUTPUT_NAMES[2]], float_precision="round_trip"
        )
        group_reload = pd.read_csv(
            paths[RESULT_OUTPUT_NAMES[3]], float_precision="round_trip"
        )
        influence_reload = pd.read_csv(
            paths[RESULT_OUTPUT_NAMES[4]], float_precision="round_trip"
        )
        if (
            tuple(patient_reload.columns) != PATIENT_TABLE_COLUMNS
            or len(patient_reload) != EXPECTED_PATIENTS
            or tuple(secondary_reload.columns) != SECONDARY_RESULT_COLUMNS
            or len(secondary_reload) != 3
            or set(secondary_reload["hypothesis_id"].astype(str))
            != {"SC_MAE", "CD_RMSE", "CD_BIAS"}
            or tuple(group_reload.columns) != CD_GROUP_RESULT_COLUMNS
            or len(group_reload) != 4
            or set(group_reload["cd_group"].astype(str))
            != {"CD_140_200", "CD_240_270", "CD_280_320", "UNMAPPED"}
            or tuple(influence_reload.columns) != INFLUENCE_RESULT_COLUMNS
            or len(influence_reload) != EXPECTED_PATIENTS
            or not influence_reload["omitted_patient_id"].is_unique
            or _read_json_object(paths[RESULT_OUTPUT_NAMES[1]]) != results
            or _read_json_object(paths[RESULT_OUTPUT_NAMES[5]]) != audit
            or _parse_sidecar_text(root, sidecar_text) != governed_output_members
        ):
            raise PhaseDExecutionError("Staged Phase D results failed validation.")
        _verify_evaluation_inputs_unchanged(capability, root)
        staging.rename(results_directory)
        published = True
        _verify_evaluation_inputs_unchanged(capability, root)
        final_hashes = {
            name: _sha256(results_directory / name) for name in RESULT_OUTPUT_NAMES
        }
        final_sidecar_entries = _parse_sidecar_text(
            root,
            (results_directory / RESULT_OUTPUT_NAMES[6]).read_text(
                encoding="ascii"
            ),
        )
        if final_sidecar_entries != governed_output_members:
            raise PhaseDExecutionError("Published Phase D sidecar is invalid.")
        for member, digest in governed_output_members.items():
            if _sha256(root / member) != digest:
                raise PhaseDExecutionError(
                    "Published Phase D output hash validation failed."
                )
        return final_hashes
    except BaseException:
        if published and results_directory.is_dir() and not results_directory.is_symlink():
            shutil.rmtree(results_directory)
        raise
    finally:
        if not published and staging.exists():
            shutil.rmtree(staging)


def run_evaluate_mode() -> int:
    """Execute the frozen Phase D protocol only after later authorization."""

    root = _locate_root()
    phase_d_directory = root / PHASE_D_RELATIVE
    preflight_path = root / PREFLIGHT_RELATIVE
    results_directory = root / RESULTS_RELATIVE
    if (
        phase_d_directory.is_symlink()
        or not phase_d_directory.is_dir()
        or preflight_path.is_symlink()
        or not preflight_path.is_file()
        or results_directory.exists()
        or results_directory.is_symlink()
        or {path.name for path in phase_d_directory.iterdir()}
        != {preflight_path.name}
    ):
        raise PhaseDExecutionError(
            "A clean authenticated PASS preflight is required before evaluation."
        )
    published = _read_json_object(preflight_path)
    if (
        published.get("status") != "PASS"
        or published.get("phase_d_evaluation_authorized_by_this_run") is not False
        or published.get("hashes", {}).get(SCRIPT_RELATIVE.as_posix())
        != _sha256(root / SCRIPT_RELATIVE)
        or any(
            value not in (0, False)
            for value in published.get("operation_counters", {}).values()
        )
    ):
        raise PhaseDExecutionError("Published Phase D preflight is not authentic.")
    fresh, context = _build_preflight_report(root)
    if not _deterministic_preflight_equal(published, fresh):
        raise PhaseDExecutionError(
            "Published preflight does not match the fresh structural gate."
        )
    capability = _mint_evaluation_capability(
        fresh,
        _sha256(root / SCRIPT_RELATIVE),
        _sha256(preflight_path),
    )
    primary = _run_primary_analysis(capability, context.patient_table)
    bootstrap = _bootstrap_primary_rho(capability, context.patient_table)
    secondary = _run_secondary_analyses(capability, context.patient_table)
    group_summary = _build_cd_group_summary(capability, context.patient_table)
    influence, influence_summary = _leave_one_out_influence(
        capability, context.patient_table, float(primary["spearman_rho"])
    )
    results = _build_phase_d_results(
        capability,
        primary,
        bootstrap,
        secondary,
        group_summary,
        influence_summary,
    )
    _verify_evaluation_inputs_unchanged(capability, root)
    output_hashes = _publish_evaluation_results(
        capability,
        root,
        context.patient_table,
        results,
        secondary,
        group_summary,
        influence,
    )
    print("PHASE D DIAGNOSTIC ANALYSIS")
    print("Status: PASS")
    print("Interpretation: observational and non-causal")
    print("SHA-256:")
    for name, digest in output_hashes.items():
        print(f"{name}: {digest}")
    print("STOP.")
    return 0


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preflight or explicitly execute the frozen Phase D protocol."
    )
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument(
        "--preflight",
        action="store_true",
        help="Run structural Phase D checks only; calculate no statistics.",
    )
    modes.add_argument(
        "--evaluate",
        action="store_true",
        help="Execute the frozen Phase D analysis after a fresh PASS gate.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    if args.preflight:
        return run_preflight_mode()
    if args.evaluate:
        return run_evaluate_mode()
    raise PhaseDExecutionError("Exactly one execution mode is required.")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PhaseDExecutionError as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print("STOP.")
        raise SystemExit(1)
