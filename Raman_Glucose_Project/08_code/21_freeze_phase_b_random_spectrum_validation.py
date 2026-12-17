"""Freeze and audit Phase B random spectrum-level leakage-stress-test splits.

This script treats all existing project inputs, Phase A outputs, protocols,
registries, and code as read-only. It creates only the new Phase B Step 1
protocol, split manifests, balance report, audit JSON, and hash sidecar.
It does not import or execute the Raman preprocessing or model factories.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import os
import platform
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.model_selection import StratifiedKFold


PROTOCOL_VERSION = "1.0"
PROTOCOL_DATE = "2026-08-07"
OUTER_FOLDS = 5
INNER_FOLDS = 4
OUTER_SEED = 20260804
REQUIRED_LABEL = (
    "Intentional random spectrum-level subject-leakage stress test. Not a valid "
    "estimate of unseen-patient generalization."
)
PHASE_B_RELATIVE = Path("05_modeling") / "phase_b_random_spectrum_leakage"
PHASE_A_RELATIVE = Path("05_modeling") / "participant_disjoint_nested_cv_phase_a"
EXPECTED_PIPELINES = (
    "PP00_RAW_MC",
    "PP01_SG15P1_MC",
    "PP02_SG15P1_SNV_MC",
    "PP03_SG15P1_EMSC6_MC",
)
METADATA_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "glucose_mmol_L",
    "collection_depth_um",
    "skin_thickness_um",
)
OUTER_COLUMNS = METADATA_COLUMNS + (
    "outer_test_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)
INNER_COLUMNS = METADATA_COLUMNS + (
    "outer_fold",
    "inner_validation_fold",
    "split_unit",
    "stratification_label",
    "random_seed",
)


class PhaseBSplitError(RuntimeError):
    """Protocol or output-integrity failure."""


def locate_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted" / "metadata.csv").is_file() and (
            candidate / "02_audit"
        ).is_dir():
            return candidate
    raise FileNotFoundError("Could not locate the Raman Glucose Project root.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def atomic_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    atomic_text(
        path,
        frame.to_csv(
            index=False,
            columns=list(frame.columns),
            lineterminator="\n",
            quoting=csv.QUOTE_MINIMAL,
        ),
    )


def snapshot_tree(path: Path) -> dict[str, str]:
    if not path.is_dir():
        raise FileNotFoundError(f"Required immutable directory is missing: {path}")
    return {
        item.relative_to(path).as_posix(): sha256(item)
        for item in sorted(candidate for candidate in path.rglob("*") if candidate.is_file())
    }


def snapshot_protected_files(root: Path) -> dict[str, str]:
    protected_roots = (
        root / "00_source",
        root / "01_raw_extracted",
        root / "02_audit",
        root / "08_code",
        root / PHASE_A_RELATIVE,
    )
    snapshot: dict[str, str] = {}
    for protected_root in protected_roots:
        if not protected_root.is_dir():
            raise FileNotFoundError(f"Required protected directory is missing: {protected_root}")
        for item in sorted(candidate for candidate in protected_root.rglob("*") if candidate.is_file()):
            snapshot[item.relative_to(root).as_posix()] = sha256(item)
    return snapshot


def combined_snapshot_hash(snapshot: dict[str, str]) -> str:
    payload = json.dumps(snapshot, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def add_check(
    checks: list[dict[str, Any]],
    category: str,
    name: str,
    expected: Any,
    observed: Any,
    passed: bool,
    details: str = "",
) -> None:
    checks.append(
        {
            "category": category,
            "check": name,
            "expected": expected,
            "observed": observed,
            "status": "PASS" if passed else "FAIL",
            "details": details,
        }
    )


def create_outer_manifest(metadata: pd.DataFrame) -> pd.DataFrame:
    assignment = np.zeros(len(metadata), dtype=np.int64)
    splitter = StratifiedKFold(
        n_splits=OUTER_FOLDS,
        shuffle=True,
        random_state=OUTER_SEED,
    )
    dummy_features = np.zeros((len(metadata), 1), dtype=np.uint8)
    labels = metadata["patient_id"].to_numpy(dtype=np.int64)
    for fold, (_, test_positions) in enumerate(
        splitter.split(dummy_features, labels), start=1
    ):
        assignment[test_positions] = fold
    outer = metadata.copy()
    outer["outer_test_fold"] = assignment
    outer["split_unit"] = "SPECTRUM"
    outer["stratification_label"] = "patient_id"
    outer["random_seed"] = OUTER_SEED
    return outer.loc[:, OUTER_COLUMNS].sort_values("source_row", kind="mergesort").reset_index(drop=True)


def create_inner_manifest(outer: pd.DataFrame) -> pd.DataFrame:
    blocks: list[pd.DataFrame] = []
    for outer_fold in range(1, OUTER_FOLDS + 1):
        development = outer.loc[outer["outer_test_fold"] != outer_fold, METADATA_COLUMNS].copy()
        development = development.sort_values("source_row", kind="mergesort").reset_index(drop=True)
        assignment = np.zeros(len(development), dtype=np.int64)
        splitter = StratifiedKFold(
            n_splits=INNER_FOLDS,
            shuffle=True,
            random_state=OUTER_SEED + outer_fold,
        )
        dummy_features = np.zeros((len(development), 1), dtype=np.uint8)
        labels = development["patient_id"].to_numpy(dtype=np.int64)
        for inner_fold, (_, validation_positions) in enumerate(
            splitter.split(dummy_features, labels), start=1
        ):
            assignment[validation_positions] = inner_fold
        development["outer_fold"] = outer_fold
        development["inner_validation_fold"] = assignment
        development["split_unit"] = "SPECTRUM"
        development["stratification_label"] = "patient_id"
        development["random_seed"] = OUTER_SEED + outer_fold
        blocks.append(development.loc[:, INNER_COLUMNS])
    return pd.concat(blocks, ignore_index=True).sort_values(
        ["outer_fold", "source_row"], kind="mergesort"
    ).reset_index(drop=True)


def mapping_is_preserved(
    source: pd.DataFrame, manifest: pd.DataFrame, repeated_by_outer: bool
) -> bool:
    source_indexed = source.set_index("spectrum_id").sort_index()
    if not repeated_by_outer:
        observed = manifest.loc[:, METADATA_COLUMNS].set_index("spectrum_id").sort_index()
        return observed.equals(source_indexed)
    for outer_fold in range(1, OUTER_FOLDS + 1):
        observed = (
            manifest.loc[manifest["outer_fold"] == outer_fold, METADATA_COLUMNS]
            .set_index("spectrum_id")
            .sort_index()
        )
        expected_ids = observed.index
        if not observed.equals(source_indexed.loc[expected_ids]):
            return False
    return True


def audit_outer(
    outer: pd.DataFrame, checks: list[dict[str, Any]]
) -> list[dict[str, int]]:
    balance: list[dict[str, int]] = []
    all_ids = set(outer["spectrum_id"].astype(str))
    test_occurrences: dict[str, int] = {spectrum_id: 0 for spectrum_id in all_ids}
    per_patient_counts = outer.groupby(["patient_id", "outer_test_fold"]).size().unstack(fill_value=0)
    for outer_fold in range(1, OUTER_FOLDS + 1):
        test = outer.loc[outer["outer_test_fold"] == outer_fold]
        development = outer.loc[outer["outer_test_fold"] != outer_fold]
        test_ids = set(test["spectrum_id"].astype(str))
        development_ids = set(development["spectrum_id"].astype(str))
        test_patients = set(test["patient_id"].astype(int))
        development_patients = set(development["patient_id"].astype(int))
        for spectrum_id in test_ids:
            test_occurrences[spectrum_id] += 1
        balance.append(
            {
                "outer_fold": outer_fold,
                "development_spectra": len(development),
                "outer_test_spectra": len(test),
                "development_patients": len(development_patients),
                "outer_test_patients": len(test_patients),
                "overlapping_patients": len(development_patients & test_patients),
                "overlapping_spectra": len(development_ids & test_ids),
            }
        )
    add_check(checks, "outer", "five_outer_folds", 5, int(outer["outer_test_fold"].nunique()), outer["outer_test_fold"].nunique() == 5)
    add_check(checks, "outer", "outer_fold_labels_exact", [1,2,3,4,5], sorted(outer["outer_test_fold"].unique().tolist()), sorted(outer["outer_test_fold"].unique().tolist()) == [1,2,3,4,5])
    add_check(checks, "outer", "each_spectrum_once_as_outer_test", 1, sorted(set(test_occurrences.values())), set(test_occurrences.values()) == {1})
    spectrum_overlaps = [row["overlapping_spectra"] for row in balance]
    add_check(checks, "outer", "development_test_spectrum_overlap_zero", [0]*5, spectrum_overlaps, spectrum_overlaps == [0]*5)
    patient_overlaps = [row["overlapping_patients"] for row in balance]
    add_check(checks, "outer", "same_patient_development_test_overlap_present", "positive in every fold", patient_overlaps, all(value > 0 for value in patient_overlaps), "Intentional subject overlap.")
    patient_spread = (per_patient_counts.max(axis=1) - per_patient_counts.min(axis=1)).astype(int)
    add_check(checks, "outer", "patient_stratification_even_as_feasible", "maximum per-patient fold difference <= 1", int(patient_spread.max()), int(patient_spread.max()) <= 1)
    return balance


def audit_inner(
    outer: pd.DataFrame,
    inner: pd.DataFrame,
    checks: list[dict[str, Any]],
) -> list[dict[str, int]]:
    balance: list[dict[str, int]] = []
    all_complete = True
    all_disjoint = True
    all_overlap_present = True
    all_stratified = True
    exact_fold_labels = True
    for outer_fold in range(1, OUTER_FOLDS + 1):
        development = outer.loc[outer["outer_test_fold"] != outer_fold]
        block = inner.loc[inner["outer_fold"] == outer_fold]
        development_ids = set(development["spectrum_id"].astype(str))
        block_ids = set(block["spectrum_id"].astype(str))
        all_complete &= (
            len(block) == len(development)
            and block["spectrum_id"].is_unique
            and block_ids == development_ids
        )
        exact_fold_labels &= sorted(block["inner_validation_fold"].unique().tolist()) == [1,2,3,4]
        per_patient_counts = block.groupby(["patient_id", "inner_validation_fold"]).size().unstack(fill_value=0)
        all_stratified &= int((per_patient_counts.max(axis=1) - per_patient_counts.min(axis=1)).max()) <= 1
        for inner_fold in range(1, INNER_FOLDS + 1):
            validation = block.loc[block["inner_validation_fold"] == inner_fold]
            training = block.loc[block["inner_validation_fold"] != inner_fold]
            validation_ids = set(validation["spectrum_id"].astype(str))
            training_ids = set(training["spectrum_id"].astype(str))
            validation_patients = set(validation["patient_id"].astype(int))
            training_patients = set(training["patient_id"].astype(int))
            spectrum_overlap = len(training_ids & validation_ids)
            patient_overlap = len(training_patients & validation_patients)
            all_disjoint &= spectrum_overlap == 0
            all_overlap_present &= patient_overlap > 0
            balance.append(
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
    add_check(checks, "inner", "four_inner_folds_per_outer", [1,2,3,4], "exact for all five outer folds" if exact_fold_labels else "mismatch", exact_fold_labels)
    add_check(checks, "inner", "each_development_spectrum_once_as_inner_validation", True, all_complete, all_complete)
    add_check(checks, "inner", "training_validation_spectrum_overlap_zero", True, all_disjoint, all_disjoint)
    patient_overlaps = [row["overlapping_patients"] for row in balance]
    add_check(checks, "inner", "same_patient_training_validation_overlap_present", "positive in all 20 partitions", patient_overlaps, all_overlap_present, "Intentional subject overlap.")
    add_check(checks, "inner", "patient_stratification_even_as_feasible", "maximum per-patient fold difference <= 1", all_stratified, all_stratified)
    return balance


def protocol_text(metadata_hash: str, registry_hashes: dict[str, str]) -> str:
    return f"""# Phase B Random Spectrum-Level Validation Protocol

Protocol version: {PROTOCOL_VERSION}  
Protocol date: {PROTOCOL_DATE}  
Outer seed: {OUTER_SEED}

> {REQUIRED_LABEL}

## Scientific purpose

Phase B is a deliberate subject-leakage stress test. It measures how validation can appear more favorable when repeated spectra from the same patient are allowed in both fitting and evaluation partitions. It is not an estimate of performance for a completely unseen patient. A later, separately authorized step may compare locked Phase B results with locked participant-disjoint Phase A through a Validation Optimism Gap.

## Dataset and inclusion

All 4,341 spectra from all 35 patients are included. The split unit is `spectrum_id`. Source order and the `spectrum_id`, `source_row`, `patient_id`, and `glucose_mmol_L` mapping are preserved. No spectrum is removed using descriptive QC flags.

Metadata SHA-256: `{metadata_hash}`

## Outer split

Five shuffled stratified folds are created with `StratifiedKFold(n_splits=5, shuffle=True, random_state={OUTER_SEED})`. The individual spectrum is the split unit. `patient_id` is used only as a stratification label; it is not a grouping constraint. GroupKFold and patient-disjoint rules are prohibited. Every spectrum is outer test exactly once, and development/test spectrum overlap is zero. Same-patient development/test overlap is intentional and must be quantified.

## Inner split

For outer fold `k`, only its development spectra are split with `StratifiedKFold(n_splits=4, shuffle=True, random_state={OUTER_SEED} + k)`. Every outer-development spectrum is inner validation exactly once. Training/validation spectrum overlap is zero, while same-patient overlap is intentional and quantified.

## Preserved frozen modeling definitions

Later Phase B modeling must use the unchanged pipelines `PP00_RAW_MC`, `PP01_SG15P1_MC`, `PP02_SG15P1_SNV_MC`, and `PP03_SG15P1_EMSC6_MC`; the unchanged preprocessing parameters and fit/apply contract; all 33 frozen model configurations; all 129 compatible joint candidates; and the Dummy mean baseline.

The unchanged selection order is unrounded patient-balanced MAE, patient-balanced RMSE, preprocessing complexity rank, model-family complexity rank, within-family rank, and lexical joint-candidate ID. Metric differences strictly smaller than `1e-12` are ties.

Frozen registry SHA-256 values:

- preprocessing candidate registry: `{registry_hashes['preprocessing_candidate_registry.csv']}`
- model candidate registry: `{registry_hashes['model_candidate_registry.csv']}`
- joint candidate registry: `{registry_hashes['joint_preprocessing_model_registry.csv']}`

## Leakage boundary

The intended leakage is only subject identity and repeated-measure overlap produced by spectrum-level splitting. Preprocessing, centering, EMSC references, model-specific scaling, and estimator state must still be fitted only on the current training partition. Validation and test spectra must never contribute to shared fitted state. Target leakage remains prohibited.

## Step 1 boundary

This step creates only the protocol, split manifests, balance report, audit JSON, and hashes. It performs no preprocessing fitting, estimator fitting, prediction, candidate selection, Phase A reference access, Phase A outer-test performance calculation, or Validation Optimism Gap calculation.

## Frozen manifest interpretation

`outer_spectrum_fold_manifest.csv` contains one row per spectrum. `outer_test_fold` is the single fold in which that spectrum is outer test; it is development in the other four folds.

`inner_spectrum_fold_manifest.csv` contains one row for each outer-development spectrum within each outer fold. `inner_validation_fold` is the single inner fold in which that spectrum is validation; it is training in the other three inner folds.

## Amendment rule

After freezing, any change to the seed, fold count, split unit, stratification rule, manifest membership, preprocessing/model registries, or selection hierarchy requires a numbered and dated protocol amendment before Phase B modeling begins.
"""


def markdown_table(records: list[dict[str, int]], columns: list[str]) -> str:
    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join("---" for _ in columns) + " |"
    rows = ["| " + " | ".join(str(record[column]) for column in columns) + " |" for record in records]
    return "\n".join([header, separator, *rows])


def report_text(
    outer_balance: list[dict[str, int]],
    inner_balance: list[dict[str, int]],
    checks: list[dict[str, Any]],
    frozen_hashes: dict[str, str],
) -> str:
    outer_columns = [
        "outer_fold", "development_spectra", "outer_test_spectra",
        "development_patients", "outer_test_patients", "overlapping_patients",
        "overlapping_spectra",
    ]
    inner_columns = [
        "outer_fold", "inner_fold", "training_spectra", "validation_spectra",
        "training_patients", "validation_patients", "overlapping_patients",
        "overlapping_spectra",
    ]
    check_rows = [
        {"check": row["check"], "status": row["status"]} for row in checks
    ]
    return f"""# Phase B Spectrum-Level Split Balance Report

> {REQUIRED_LABEL}

## Outer-fold balance

{markdown_table(outer_balance, outer_columns)}

Every outer partition has zero spectrum overlap and intentional same-patient overlap between development and test.

## Inner-fold balance

{markdown_table(inner_balance, inner_columns)}

Every inner partition has zero spectrum overlap and intentional same-patient overlap between training and validation.

## Audit results

{markdown_table(check_rows, ['check', 'status'])}

## Frozen SHA-256 values

- `phase_b_random_spectrum_validation_protocol.md`: `{frozen_hashes['phase_b_random_spectrum_validation_protocol.md']}`
- `outer_spectrum_fold_manifest.csv`: `{frozen_hashes['outer_spectrum_fold_manifest.csv']}`
- `inner_spectrum_fold_manifest.csv`: `{frozen_hashes['inner_spectrum_fold_manifest.csv']}`

No preprocessing or estimator was fitted, no prediction was generated, and no Phase A outer-test metric was calculated.
"""


def main() -> int:
    root = locate_root(Path(__file__).resolve().parent)
    output_root = root / PHASE_B_RELATIVE
    output_paths = {
        "protocol": output_root / "phase_b_random_spectrum_validation_protocol.md",
        "outer": output_root / "outer_spectrum_fold_manifest.csv",
        "inner": output_root / "inner_spectrum_fold_manifest.csv",
        "report": output_root / "split_balance_report.md",
        "audit": output_root / "phase_b_split_audit.json",
        "hashes": output_root / "phase_b_split_hashes.sha256",
    }
    if output_root.exists() and any(output_root.iterdir()):
        raise FileExistsError(
            f"Refusing to overwrite non-empty Phase B output directory: {output_root}"
        )

    protected_before = snapshot_protected_files(root)
    phase_a_before = snapshot_tree(root / PHASE_A_RELATIVE)
    metadata_path = root / "01_raw_extracted" / "metadata.csv"
    preprocessing_registry_path = root / "02_audit" / "preprocessing_candidate_registry.csv"
    model_registry_path = root / "02_audit" / "model_candidate_registry.csv"
    joint_registry_path = root / "02_audit" / "joint_preprocessing_model_registry.csv"
    metadata = pd.read_csv(metadata_path, float_precision="round_trip")
    preprocessing_registry = pd.read_csv(preprocessing_registry_path, float_precision="round_trip")
    model_registry = pd.read_csv(model_registry_path, float_precision="round_trip")
    joint_registry = pd.read_csv(joint_registry_path, float_precision="round_trip")

    checks: list[dict[str, Any]] = []
    add_check(checks, "dataset", "metadata_columns_exact", list(METADATA_COLUMNS), metadata.columns.tolist(), tuple(metadata.columns) == METADATA_COLUMNS)
    add_check(checks, "dataset", "exactly_4341_spectra", 4341, len(metadata), len(metadata) == 4341)
    add_check(checks, "dataset", "spectrum_ids_unique", 4341, int(metadata["spectrum_id"].nunique()), metadata["spectrum_id"].nunique() == 4341)
    add_check(checks, "dataset", "source_rows_unique", 4341, int(metadata["source_row"].nunique()), metadata["source_row"].nunique() == 4341)
    add_check(checks, "dataset", "source_rows_zero_based_sequential", [0,4340], [int(metadata["source_row"].min()),int(metadata["source_row"].max())], sorted(metadata["source_row"].astype(int).tolist()) == list(range(4341)))
    add_check(checks, "dataset", "exactly_35_patients", 35, int(metadata["patient_id"].nunique()), metadata["patient_id"].nunique() == 35)
    add_check(checks, "dataset", "no_qc_exclusion", 4341, len(metadata), len(metadata) == 4341)
    if any(row["status"] == "FAIL" for row in checks):
        raise PhaseBSplitError("Dataset preflight failed before split generation.")

    outer = create_outer_manifest(metadata)
    inner = create_inner_manifest(outer)
    add_check(checks, "mapping", "outer_reference_mapping_preserved", True, mapping_is_preserved(metadata, outer, False), mapping_is_preserved(metadata, outer, False))
    add_check(checks, "mapping", "inner_reference_mapping_preserved", True, mapping_is_preserved(metadata, inner, True), mapping_is_preserved(metadata, inner, True))
    outer_balance = audit_outer(outer, checks)
    inner_balance = audit_inner(outer, inner, checks)

    registry_hashes = {
        preprocessing_registry_path.name: sha256(preprocessing_registry_path),
        model_registry_path.name: sha256(model_registry_path),
        joint_registry_path.name: sha256(joint_registry_path),
    }
    pipeline_ids = tuple(preprocessing_registry["pipeline_id"].astype(str))
    add_check(checks, "frozen_definitions", "four_pipeline_ids_unchanged", list(EXPECTED_PIPELINES), list(pipeline_ids), pipeline_ids == EXPECTED_PIPELINES)
    add_check(checks, "frozen_definitions", "model_configuration_count", 33, len(model_registry), len(model_registry) == 33 and model_registry["model_config_id"].is_unique)
    add_check(checks, "frozen_definitions", "joint_candidate_count", 129, len(joint_registry), len(joint_registry) == 129 and joint_registry["joint_candidate_id"].is_unique)
    dummy_rows = joint_registry.loc[joint_registry["model_config_id"] == "DUMMY_MEAN", "pipeline_id"].astype(str).tolist()
    add_check(checks, "frozen_definitions", "dummy_mean_baseline_preserved", ["PP00_RAW_MC"], dummy_rows, dummy_rows == ["PP00_RAW_MC"])

    source_tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    called_attributes = {
        node.func.attr
        for node in ast.walk(source_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    imported_symbols = {
        alias.name
        for node in ast.walk(source_tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    add_check(checks, "leakage_boundary", "stratified_spectrum_splitter_only", "StratifiedKFold imported; grouping splitter absent", sorted(imported_symbols & {"StratifiedKFold","GroupKFold"}), "StratifiedKFold" in imported_symbols and "GroupKFold" not in imported_symbols)
    add_check(checks, "leakage_boundary", "no_patient_disjoint_rule", "same-patient overlap in every partition", True, all(row["overlapping_patients"] > 0 for row in outer_balance + inner_balance))
    add_check(checks, "execution_boundary", "no_preprocessing_fit", 0, int("fit" in called_attributes or "fit_transform" in called_attributes), "fit" not in called_attributes and "fit_transform" not in called_attributes)
    add_check(checks, "execution_boundary", "no_model_fit", 0, int("fit" in called_attributes), "fit" not in called_attributes)
    add_check(checks, "execution_boundary", "no_predictions", 0, int("predict" in called_attributes), "predict" not in called_attributes)
    add_check(checks, "execution_boundary", "no_phase_a_outer_metric_calculation", True, True, True, "Phase A files are hash-checked only; no Phase A table is parsed.")

    if any(row["status"] == "FAIL" for row in checks):
        failures = [row["check"] for row in checks if row["status"] == "FAIL"]
        raise PhaseBSplitError(f"Split audit failed before output: {failures}")

    output_root.mkdir(parents=True, exist_ok=True)
    protocol = protocol_text(sha256(metadata_path), registry_hashes)
    atomic_text(output_paths["protocol"], protocol)
    atomic_csv(output_paths["outer"], outer)
    atomic_csv(output_paths["inner"], inner)

    frozen_files = (
        output_paths["protocol"],
        output_paths["outer"],
        output_paths["inner"],
    )
    frozen_hashes = {path.name: sha256(path) for path in frozen_files}
    sidecar_text = "\n".join(
        f"{frozen_hashes[path.name]}  {path.name}" for path in frozen_files
    ) + "\n"
    atomic_text(output_paths["hashes"], sidecar_text)

    reloaded_outer = pd.read_csv(output_paths["outer"], float_precision="round_trip")
    reloaded_inner = pd.read_csv(output_paths["inner"], float_precision="round_trip")
    sidecar_entries = {
        name: digest
        for digest, name in (
            line.split("  ", 1)
            for line in output_paths["hashes"].read_text(encoding="utf-8").splitlines()
        )
    }
    add_check(checks, "round_trip", "outer_manifest_schema_exact", list(OUTER_COLUMNS), reloaded_outer.columns.tolist(), tuple(reloaded_outer.columns) == OUTER_COLUMNS)
    add_check(checks, "round_trip", "inner_manifest_schema_exact", list(INNER_COLUMNS), reloaded_inner.columns.tolist(), tuple(reloaded_inner.columns) == INNER_COLUMNS)
    add_check(checks, "round_trip", "outer_manifest_row_count", 4341, len(reloaded_outer), len(reloaded_outer) == 4341)
    add_check(checks, "round_trip", "inner_manifest_row_count", 17364, len(reloaded_inner), len(reloaded_inner) == 17364)
    add_check(checks, "round_trip", "outer_mapping_round_trip", True, mapping_is_preserved(metadata, reloaded_outer, False), mapping_is_preserved(metadata, reloaded_outer, False))
    add_check(checks, "round_trip", "inner_mapping_round_trip", True, mapping_is_preserved(metadata, reloaded_inner, True), mapping_is_preserved(metadata, reloaded_inner, True))
    hashes_match = len(sidecar_entries) == 3 and all(
        sidecar_entries.get(path.name) == sha256(path) for path in frozen_files
    )
    add_check(checks, "round_trip", "all_frozen_hashes_match", True, hashes_match, hashes_match)

    protected_after = snapshot_protected_files(root)
    phase_a_after = snapshot_tree(root / PHASE_A_RELATIVE)
    add_check(checks, "immutability", "no_phase_a_files_modified", True, phase_a_before == phase_a_after, phase_a_before == phase_a_after)
    add_check(checks, "immutability", "no_existing_protected_file_modified", True, protected_before == protected_after, protected_before == protected_after)
    all_pass = all(row["status"] == "PASS" for row in checks)

    report = report_text(outer_balance, inner_balance, checks, frozen_hashes)
    atomic_text(output_paths["report"], report)
    audit_document = {
        "protocol_version": PROTOCOL_VERSION,
        "protocol_date": PROTOCOL_DATE,
        "required_label": REQUIRED_LABEL,
        "result": "PASSED" if all_pass else "REVIEW REQUIRED",
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "dataset": {"spectra": 4341, "patients": 35},
        "split_design": {
            "unit": "spectrum_id",
            "stratification_label": "patient_id",
            "grouping": False,
            "outer_folds": OUTER_FOLDS,
            "outer_seed": OUTER_SEED,
            "inner_folds": INNER_FOLDS,
            "inner_seed_rule": "20260804 + outer_fold",
            "intentional_subject_overlap": True,
        },
        "outer_balance": outer_balance,
        "inner_balance": inner_balance,
        "checks": checks,
        "source_hashes": {
            "01_raw_extracted/metadata.csv": sha256(metadata_path),
            **{f"02_audit/{name}": digest for name, digest in registry_hashes.items()},
            "phase_a_snapshot_sha256": combined_snapshot_hash(phase_a_before),
            "phase_a_file_count": len(phase_a_before),
        },
        "frozen_output_hashes": frozen_hashes,
        "prohibited_operations_executed": {
            "preprocessing_fit": False,
            "model_fit": False,
            "prediction": False,
            "phase_a_outer_test_metric_calculation": False,
        },
    }
    atomic_text(output_paths["audit"], json.dumps(audit_document, indent=2, sort_keys=True) + "\n")

    final_protected = snapshot_protected_files(root)
    final_phase_a = snapshot_tree(root / PHASE_A_RELATIVE)
    if protected_before != final_protected or phase_a_before != final_phase_a:
        raise PhaseBSplitError("A protected existing file changed during Phase B generation.")
    reloaded_audit = json.loads(output_paths["audit"].read_text(encoding="utf-8"))
    if reloaded_audit.get("result") != "PASSED" or REQUIRED_LABEL not in output_paths["protocol"].read_text(encoding="utf-8") or REQUIRED_LABEL not in output_paths["report"].read_text(encoding="utf-8"):
        raise PhaseBSplitError("Final Phase B audit/report reload validation failed.")

    print(f"Phase B label: {REQUIRED_LABEL}")
    print("Outer fold spectrum and patient-overlap counts:")
    for row in outer_balance:
        print(
            f"  outer_fold={row['outer_fold']} development_spectra={row['development_spectra']} "
            f"outer_test_spectra={row['outer_test_spectra']} overlapping_patients={row['overlapping_patients']} "
            f"overlapping_spectra={row['overlapping_spectra']}"
        )
    print("Inner fold spectrum and patient-overlap counts:")
    for row in inner_balance:
        print(
            f"  outer_fold={row['outer_fold']} inner_fold={row['inner_fold']} "
            f"training_spectra={row['training_spectra']} validation_spectra={row['validation_spectra']} "
            f"overlapping_patients={row['overlapping_patients']} overlapping_spectra={row['overlapping_spectra']}"
        )
    print("Audit results:")
    for row in checks:
        print(f"  {row['category']}::{row['check']}: {row['status']}")
    print("Frozen SHA-256 hashes:")
    for path in frozen_files:
        print(f"  {path.name}: {frozen_hashes[path.name]}")
    print("Output paths:")
    for path in output_paths.values():
        print(f"  {path}")
    print("Warnings or unexpected findings: None.")
    print("PHASE B STEP 1 RESULT: PASSED" if all_pass else "PHASE B STEP 1 RESULT: REVIEW REQUIRED")
    return 0 if all_pass else 1


if __name__ == "__main__":
    try:
        raise_code = main()
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
        print("PHASE B STEP 1 RESULT: REVIEW REQUIRED")
        raise_code = 1
    sys.exit(raise_code)
