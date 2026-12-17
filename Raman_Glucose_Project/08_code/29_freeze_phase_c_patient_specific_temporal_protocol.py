#!/usr/bin/env python3
"""Freeze the Phase C patient-specific temporal protocol and day-block manifest.

This script is deliberately limited to structural validation and deterministic
protocol/manifest generation. It does not load spectra or glucose values, fit a
preprocessor or model, calculate predictions, or calculate performance.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Iterable

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parents[1]
AUDIT_DIR = PROJECT_ROOT / "02_audit"

PROTOCOL_REL = "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"
INNER_MANIFEST_REL = "02_audit/phase_c_inner_day_block_manifest.csv"
SCRIPT_REL = "08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py"
SIDECAR_REL = "02_audit/phase_c_temporal_protocol_hashes.sha256"

PROTOCOL_PATH = PROJECT_ROOT / PROTOCOL_REL
INNER_MANIFEST_PATH = PROJECT_ROOT / INNER_MANIFEST_REL
SIDECAR_PATH = PROJECT_ROOT / SIDECAR_REL

MANDATORY_LABEL = (
    "Approximate original-style patient-specific temporal benchmark; not an exact "
    "reproduction and not an unseen-patient evaluation."
)

EXPECTED_ELIGIBLE_PATIENTS = tuple(
    patient_id for patient_id in range(1, 36) if patient_id not in (18, 29)
)
EXPECTED_INELIGIBLE_PATIENTS = (18, 29)
EXPECTED_ROLE_COUNTS = {
    "calibration": 3279,
    "validation": 666,
    "unassigned_middle": 165,
    "ineligible_insufficient_days": 231,
}
EXPECTED_TOTAL_SPECTRA = 4341
EXPECTED_CALIBRATION_DAYS = 25
EXPECTED_VALIDATION_DAYS = 5
EXPECTED_INNER_BLOCKS = 10
PLS_COMPONENTS = (2, 4, 6, 8, 10, 12, 15, 20)

MODEL_FIT_COUNT = 0
PREDICTION_COUNT = 0
PERFORMANCE_CALCULATION_COUNT = 0

EXPECTED_INPUT_HASHES = {
    "02_audit/model_candidate_registry.csv": (
        "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15"
    ),
    "02_audit/model_implementation_hashes.sha256": (
        "777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7"
    ),
    "02_audit/model_protocol_hashes.sha256": (
        "1223798a3d44de45827bd1d73909e8ba61c60450bc131bfd16bea7f4f74c8fdd"
    ),
    "02_audit/original_style_candidate_patient_summary.csv": (
        "851426111da3df9290adea144a109927427bd3c9246ac1aec138b6c6030d2a71"
    ),
    "02_audit/original_style_candidate_split_manifest.csv": (
        "b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080"
    ),
    "02_audit/original_style_reconstruction_protocol.md": (
        "a7c883e305c0e6d18a5b52a2d5a66d9413383d484587e0e10113b3b6bac15279"
    ),
    "02_audit/preprocessing_candidate_registry.csv": (
        "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba"
    ),
    "02_audit/preprocessing_config.json": (
        "51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422"
    ),
    "02_audit/preprocessing_implementation_hashes.sha256": (
        "7dcace053ffecd21582b7b3680de812dc8a1767728f4ae4a39cc3d7938eb5bd3"
    ),
    "02_audit/preprocessing_protocol_hashes.sha256": (
        "00e87fcafdcf22b8d88bb0c812e2469b17eb62c1dd981e2aab0bf7e3ea9558d4"
    ),
    "08_code/raman_models.py": (
        "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
    ),
    "08_code/raman_preprocessing.py": (
        "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0"
    ),
}

EXPECTED_PREPROCESSING_PROTOCOL_MEMBERS = {
    "preprocessing_protocol.md": (
        "9f4cd1c64445f682a9ec6b626c72e4baa2d7d01ef121dec9e212c7fcb56f9949"
    ),
    "preprocessing_candidate_registry.csv": (
        "6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba"
    ),
    "preprocessing_fit_apply_contract.csv": (
        "41762450b9812517b5b03d5df5993f44a149c27288be076f320d85e2014aa231"
    ),
    "preprocessing_config.json": (
        "51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422"
    ),
    "preprocessing_leakage_test_plan.md": (
        "1f9113d400459057abaee19aac12cdaff978788882b7b8556f113ff122b95432"
    ),
}

EXPECTED_PREPROCESSING_IMPLEMENTATION_MEMBERS = {
    "raman_preprocessing.py": (
        "5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0"
    ),
    "17_implement_preprocessing_and_leakage_tests.py": (
        "32bcc29f4245f630179e8a042d10f239ee043a6c2eaea7af60a171d646651f8a"
    ),
    "preprocessing_implementation_report.md": (
        "073c2818c9a8b046a30cf1ac74e5b8167d8191358afb5c8aa69250aaab5b01d2"
    ),
    "preprocessing_partition_audit.csv": (
        "012d03fc32294cdff974c13186442638ac035574ba3eeb9c2ac1ce2d5d89eb2e"
    ),
    "preprocessing_outer_candidate_validity.csv": (
        "574ce17d06753eb020c3bf4cba5211abe02643cefbe65f2b1ee9ba7b17e2a2c8"
    ),
    "preprocessing_leakage_test_results.csv": (
        "76f511e08a6642653cb21ca464ba408090b77292ce3d67cb6decbd5c7cefaf2e"
    ),
    "preprocessing_numerical_failure_log.csv": (
        "3f1f355aa164e79dbb66b906ed9a84b420d7cdcb601c3c2fe40647128990f4fa"
    ),
}

EXPECTED_MODEL_PROTOCOL_MEMBERS = {
    "model_selection_protocol.md": (
        "8bd39f40c84fa5208bc1c5e7f94226f5a589dcf71ce5f27c6076d460403aed25"
    ),
    "model_candidate_registry.csv": (
        "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15"
    ),
    "joint_preprocessing_model_registry.csv": (
        "54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd"
    ),
    "model_fit_apply_contract.csv": (
        "f5edcdee07a03a795630e50f06e0b3135c629d0a62860cc18950872b62a0b7d0"
    ),
    "model_selection_config.json": (
        "c1aed1eb74a8050e1fa6369ffae28a724969bcd8dab4fc3fb81dc544a593a32d"
    ),
    "model_workload_report.md": (
        "5d61fc89a9e35c153be43e88a5271b6670bee94af1b48d9d4c964c89b7865e98"
    ),
}

EXPECTED_MODEL_IMPLEMENTATION_MEMBERS = {
    "raman_models.py": (
        "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb"
    ),
    "19_implement_models_and_leakage_tests.py": (
        "43e9b985b2ccbeea1fbb5369c91edc65280cc6c5cb0b4569b0895dbf8d008c78"
    ),
    "model_implementation_report.md": (
        "d78596d3275c282fa89da8a7750de08627fbc9eac9077a9c1d29b70bb7d52e80"
    ),
    "model_factory_audit.csv": (
        "54e1d105ad29ff91203e1f30bc29c06c00b28912e4b1a7e280c58399b43cfb25"
    ),
    "joint_candidate_smoke_audit.csv": (
        "ad8c07b35f940ac1bcdc8412bd23ff9afba222a875b6c3663a4c1f7df62a0352"
    ),
    "model_leakage_test_results.csv": (
        "b85f3c9f6c67163d17d9433c806f4b462e4449cd1322ae1d5cf47cfcacedd582"
    ),
    "model_numerical_failure_log.csv": (
        "408342cf8994bd7641fdeb8b9886ad2dd044a717a6089d67a3c9360beb80a881"
    ),
}

SOURCE_MANIFEST_HEADER = [
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "calendar_date",
    "glucose_mmol_L",
    "collection_depth_um",
    "unique_analysis_day_count",
    "benchmark_patient_eligible",
    "benchmark_role",
    "assignment_reason",
    "primary_chronology",
    "patient16_calendar_sensitivity_flag",
    "patient21_mapping_note",
]

SOURCE_MANIFEST_USECOLS = [
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "benchmark_patient_eligible",
    "benchmark_role",
]

SOURCE_SUMMARY_HEADER = [
    "patient_id",
    "spectra_count",
    "unique_analysis_day_count",
    "collection_depth_um",
    "benchmark_patient_eligible",
    "calibration_day_count",
    "validation_day_count",
    "unassigned_middle_day_count",
    "calibration_spectra_count",
    "validation_spectra_count",
    "unassigned_middle_spectra_count",
    "ineligible_spectra_count",
    "has_exactly_30_days",
    "has_more_than_30_days",
    "calendar_assignment_differs",
    "mapping_note",
]

SOURCE_SUMMARY_USECOLS = [
    "patient_id",
    "spectra_count",
    "unique_analysis_day_count",
    "benchmark_patient_eligible",
    "calibration_day_count",
    "validation_day_count",
    "unassigned_middle_day_count",
    "calibration_spectra_count",
    "validation_spectra_count",
    "unassigned_middle_spectra_count",
    "ineligible_spectra_count",
]

INNER_MANIFEST_COLUMNS = [
    "patient_id",
    "spectrum_id",
    "source_row",
    "analysis_day",
    "phase_c_role",
    "inner_block",
]

PREPROCESSING_REGISTRY_HEADER = [
    "pipeline_id",
    "pipeline_name",
    "operation_order",
    "sg_window_length",
    "sg_polyorder",
    "sg_deriv",
    "sg_delta",
    "sg_mode",
    "snv_enabled",
    "snv_ddof",
    "emsc_enabled",
    "emsc_polynomial_degree",
    "emsc_reference_policy",
    "feature_mean_centering",
    "requires_training_fit",
    "paper_inspired",
    "exact_original_reproduction",
    "complexity_rank",
    "primary_status",
]

MODEL_REGISTRY_HEADER = [
    "model_config_id",
    "model_family",
    "estimator_module",
    "estimator_class",
    "parameter_json",
    "uses_model_specific_scaler",
    "scaler_module",
    "scaler_class",
    "scaler_parameter_json",
    "target_scaling",
    "selectable",
    "baseline",
    "family_complexity_rank",
    "within_family_rank",
    "deterministic",
    "convergence_failure_policy",
    "primary_status",
]


class FreezeError(RuntimeError):
    """A fail-closed Phase C freeze error."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_regular_file(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise FreezeError(f"Required regular file is missing or unsafe: {path}")
    try:
        path.resolve().relative_to(PROJECT_ROOT.resolve())
    except ValueError as exc:
        raise FreezeError(f"Required file escapes project root: {path}") from exc


def verify_expected_inputs() -> dict[str, str]:
    observed: dict[str, str] = {}
    for rel_path, expected_hash in EXPECTED_INPUT_HASHES.items():
        path = PROJECT_ROOT / rel_path
        require_regular_file(path)
        actual_hash = sha256_file(path)
        if actual_hash != expected_hash:
            raise FreezeError(
                f"Frozen input hash mismatch for {rel_path}: expected "
                f"{expected_hash}, observed {actual_hash}"
            )
        observed[rel_path] = actual_hash
    return observed


def parse_legacy_sidecar(path: Path) -> dict[str, str]:
    raw = path.read_bytes()
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FreezeError(f"Non-ASCII SHA-256 sidecar: {path}") from exc
    if not text.endswith("\n") or "\r" in text:
        raise FreezeError(f"Non-canonical line endings in SHA-256 sidecar: {path}")
    entries: dict[str, str] = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([^/\\]+)", line)
        if match is None:
            raise FreezeError(f"Malformed SHA-256 sidecar line in {path}: {line!r}")
        digest, name = match.groups()
        if name in entries:
            raise FreezeError(f"Duplicate SHA-256 sidecar member in {path}: {name}")
        entries[name] = digest
    if not entries:
        raise FreezeError(f"Empty SHA-256 sidecar: {path}")
    return entries


def verify_existing_sidecars() -> None:
    checks = [
        (
            AUDIT_DIR / "preprocessing_protocol_hashes.sha256",
            EXPECTED_PREPROCESSING_PROTOCOL_MEMBERS,
        ),
        (
            AUDIT_DIR / "preprocessing_implementation_hashes.sha256",
            EXPECTED_PREPROCESSING_IMPLEMENTATION_MEMBERS,
        ),
        (AUDIT_DIR / "model_protocol_hashes.sha256", EXPECTED_MODEL_PROTOCOL_MEMBERS),
        (
            AUDIT_DIR / "model_implementation_hashes.sha256",
            EXPECTED_MODEL_IMPLEMENTATION_MEMBERS,
        ),
    ]
    for sidecar_path, expected_entries in checks:
        observed_entries = parse_legacy_sidecar(sidecar_path)
        if observed_entries != expected_entries:
            raise FreezeError(f"Unexpected governed membership in {sidecar_path}")


def read_csv_header(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        try:
            return next(csv.reader(handle))
        except StopIteration as exc:
            raise FreezeError(f"CSV is empty: {path}") from exc


def require_header(path: Path, expected_header: list[str]) -> None:
    observed = read_csv_header(path)
    if observed != expected_header:
        raise FreezeError(
            f"Unexpected CSV header for {path}: expected {expected_header}, observed {observed}"
        )


def integer_series(series: pd.Series, name: str) -> pd.Series:
    numeric = pd.to_numeric(series, errors="raise").to_numpy(dtype=np.float64)
    if numeric.ndim != 1 or not np.isfinite(numeric).all():
        raise FreezeError(f"{name} contains non-finite values")
    rounded = np.rint(numeric)
    if not np.array_equal(numeric, rounded):
        raise FreezeError(f"{name} contains non-integer values")
    return pd.Series(rounded.astype(np.int64), index=series.index, name=name)


def require_boolean_series(series: pd.Series, name: str) -> pd.Series:
    if series.dtype == bool:
        return series.astype(bool)
    mapping = {"True": True, "False": False, True: True, False: False}
    converted = series.map(mapping)
    if converted.isna().any():
        raise FreezeError(f"{name} contains values other than True/False")
    return converted.astype(bool)


def validate_preprocessing_governance() -> None:
    registry_path = AUDIT_DIR / "preprocessing_candidate_registry.csv"
    require_header(registry_path, PREPROCESSING_REGISTRY_HEADER)
    registry = pd.read_csv(registry_path)
    row = registry.loc[registry["pipeline_id"].eq("PP03_SG15P1_EMSC6_MC")]
    if len(row) != 1:
        raise FreezeError("PP03_SG15P1_EMSC6_MC is not unique in the frozen registry")
    record = row.iloc[0]
    expected = {
        "sg_window_length": 15.0,
        "sg_polyorder": 1.0,
        "sg_deriv": 0.0,
        "sg_delta": 1.0,
        "sg_mode": "interp",
        "snv_enabled": False,
        "emsc_enabled": True,
        "emsc_polynomial_degree": 6.0,
        "feature_mean_centering": True,
        "requires_training_fit": True,
        "paper_inspired": True,
        "exact_original_reproduction": False,
        "primary_status": "FROZEN_CANDIDATE",
    }
    for field, expected_value in expected.items():
        observed = record[field]
        if isinstance(expected_value, bool):
            if bool(observed) is not expected_value:
                raise FreezeError(f"Unexpected PP03 {field}: {observed!r}")
        elif observed != expected_value:
            raise FreezeError(f"Unexpected PP03 {field}: {observed!r}")
    expected_order = (
        "raw spectrum (all 940 Raman variables) -> Savitzky-Golay smoothing -> "
        "training-fitted sixth-order EMSC -> training-fitted feature mean-centering"
    )
    if record["operation_order"] != expected_order:
        raise FreezeError("Unexpected PP03 operation order")
    expected_reference = (
        "arithmetic mean of Savitzky-Golay-smoothed spectra in current training "
        "partition only"
    )
    if record["emsc_reference_policy"] != expected_reference:
        raise FreezeError("Unexpected PP03 EMSC reference policy")

    config_path = AUDIT_DIR / "preprocessing_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    pp03 = [
        item
        for item in config.get("pipelines", [])
        if item.get("pipeline_id") == "PP03_SG15P1_EMSC6_MC"
    ]
    if len(pp03) != 1:
        raise FreezeError("PP03 is not unique in preprocessing_config.json")
    if pp03[0].get("operation_order") != expected_order:
        raise FreezeError("PP03 config operation order does not match registry")
    savgol = config.get("savitzky_golay", {})
    if (
        savgol.get("window_length"),
        savgol.get("polyorder"),
        savgol.get("deriv"),
        savgol.get("delta"),
        savgol.get("mode"),
    ) != (15, 1, 0, 1.0, "interp"):
        raise FreezeError("Frozen Savitzky-Golay parameters do not match Phase C")
    emsc = config.get("emsc", {})
    if emsc.get("polynomial_degree") != 6:
        raise FreezeError("Frozen EMSC degree is not six")
    if config.get("feature_mean_centering", {}).get("unit_variance_scaling") is not False:
        raise FreezeError("Unexpected unit-variance scaling in PP03 governance")


def validate_model_governance() -> None:
    registry_path = AUDIT_DIR / "model_candidate_registry.csv"
    require_header(registry_path, MODEL_REGISTRY_HEADER)
    registry = pd.read_csv(registry_path)
    pls = registry.loc[registry["model_family"].eq("PLSR")].copy()
    if len(pls) != len(PLS_COMPONENTS):
        raise FreezeError("Frozen model registry does not contain exactly eight PLSR rows")
    observed_components: list[int] = []
    observed_ids: list[str] = []
    for record in pls.sort_values("within_family_rank", kind="mergesort").to_dict("records"):
        parameters = json.loads(record["parameter_json"])
        component = int(parameters.get("n_components"))
        observed_components.append(component)
        observed_ids.append(str(record["model_config_id"]))
        expected_parameters = {
            "copy": True,
            "max_iter": 500,
            "n_components": component,
            "scale": False,
            "tol": 1e-6,
        }
        if parameters != expected_parameters:
            raise FreezeError(f"Unexpected frozen PLSR parameters for {record['model_config_id']}")
        if (
            record["estimator_module"] != "sklearn.cross_decomposition"
            or record["estimator_class"] != "PLSRegression"
            or bool(record["uses_model_specific_scaler"])
            or record["target_scaling"] != "NONE"
            or not bool(record["selectable"])
            or bool(record["baseline"])
            or record["primary_status"] != "FROZEN_CANDIDATE"
        ):
            raise FreezeError(f"Unexpected frozen PLSR registry contract for {record['model_config_id']}")
    expected_ids = [f"PLS_N{component:02d}" for component in PLS_COMPONENTS]
    if observed_components != list(PLS_COMPONENTS) or observed_ids != expected_ids:
        raise FreezeError(
            f"Unexpected PLSR candidate order: components={observed_components}, ids={observed_ids}"
        )


def validate_source_manifest() -> pd.DataFrame:
    path = AUDIT_DIR / "original_style_candidate_split_manifest.csv"
    require_header(path, SOURCE_MANIFEST_HEADER)
    frame = pd.read_csv(path, usecols=SOURCE_MANIFEST_USECOLS)
    if list(frame.columns) != SOURCE_MANIFEST_USECOLS:
        raise FreezeError("Source manifest structural columns are not in the frozen order")
    if len(frame) != EXPECTED_TOTAL_SPECTRA:
        raise FreezeError(f"Unexpected source manifest row count: {len(frame)}")
    frame["source_row"] = integer_series(frame["source_row"], "source_row")
    frame["patient_id"] = integer_series(frame["patient_id"], "patient_id")
    frame["analysis_day"] = integer_series(frame["analysis_day"], "analysis_day")
    frame["benchmark_patient_eligible"] = require_boolean_series(
        frame["benchmark_patient_eligible"], "benchmark_patient_eligible"
    )
    if frame[SOURCE_MANIFEST_USECOLS].isna().any().any():
        raise FreezeError("Source manifest structural fields contain missing values")
    if frame["spectrum_id"].duplicated().any() or frame["source_row"].duplicated().any():
        raise FreezeError("Source manifest identities are not globally unique")
    if set(frame["source_row"].tolist()) != set(range(EXPECTED_TOTAL_SPECTRA)):
        raise FreezeError("Source rows are not exactly 0..4340")
    expected_spectrum_ids = frame["source_row"].map(lambda value: f"S{value + 1:06d}")
    if not frame["spectrum_id"].equals(expected_spectrum_ids):
        raise FreezeError("spectrum_id is not the deterministic source_row identity")
    role_counts = frame["benchmark_role"].value_counts(dropna=False).to_dict()
    if role_counts != EXPECTED_ROLE_COUNTS:
        raise FreezeError(f"Unexpected benchmark role counts: {role_counts}")

    eligible_ids = tuple(
        sorted(frame.loc[frame["benchmark_patient_eligible"], "patient_id"].unique().tolist())
    )
    ineligible_ids = tuple(
        sorted(frame.loc[~frame["benchmark_patient_eligible"], "patient_id"].unique().tolist())
    )
    if eligible_ids != EXPECTED_ELIGIBLE_PATIENTS:
        raise FreezeError(f"Unexpected eligible patient IDs: {eligible_ids}")
    if ineligible_ids != EXPECTED_INELIGIBLE_PATIENTS:
        raise FreezeError(f"Unexpected ineligible patient IDs: {ineligible_ids}")
    if not frame.loc[~frame["benchmark_patient_eligible"], "benchmark_role"].eq(
        "ineligible_insufficient_days"
    ).all():
        raise FreezeError("An ineligible spectrum has an unexpected role")
    if frame.loc[frame["benchmark_patient_eligible"], "benchmark_role"].eq(
        "ineligible_insufficient_days"
    ).any():
        raise FreezeError("An eligible spectrum has the ineligible role")

    for patient_id, patient_rows in frame.groupby("patient_id", sort=True):
        role_counts_by_day = patient_rows.groupby("analysis_day")["benchmark_role"].nunique()
        if not role_counts_by_day.eq(1).all():
            raise FreezeError(f"Patient {patient_id} has an analysis day with multiple roles")
        sorted_days = sorted(patient_rows["analysis_day"].unique().tolist())
        roles_to_days = {
            role: set(group["analysis_day"].unique().tolist())
            for role, group in patient_rows.groupby("benchmark_role", sort=False)
        }
        if patient_id in EXPECTED_ELIGIBLE_PATIENTS:
            expected_calibration = set(sorted_days[:EXPECTED_CALIBRATION_DAYS])
            expected_validation = set(sorted_days[-EXPECTED_VALIDATION_DAYS:])
            expected_middle = set(
                sorted_days[EXPECTED_CALIBRATION_DAYS:-EXPECTED_VALIDATION_DAYS]
            )
            if roles_to_days.get("calibration", set()) != expected_calibration:
                raise FreezeError(f"Patient {patient_id} calibration days violate Rule A")
            if roles_to_days.get("validation", set()) != expected_validation:
                raise FreezeError(f"Patient {patient_id} validation days violate Rule A")
            if roles_to_days.get("unassigned_middle", set()) != expected_middle:
                raise FreezeError(f"Patient {patient_id} middle days violate Rule A")
        elif set(roles_to_days) != {"ineligible_insufficient_days"}:
            raise FreezeError(f"Patient {patient_id} has unexpected ineligible roles")
    return frame


def validate_source_summary(source_manifest: pd.DataFrame) -> None:
    path = AUDIT_DIR / "original_style_candidate_patient_summary.csv"
    require_header(path, SOURCE_SUMMARY_HEADER)
    summary = pd.read_csv(path, usecols=SOURCE_SUMMARY_USECOLS)
    if list(summary.columns) != SOURCE_SUMMARY_USECOLS:
        raise FreezeError("Source patient summary structural columns are out of order")
    integer_columns = [
        column
        for column in SOURCE_SUMMARY_USECOLS
        if column != "benchmark_patient_eligible"
    ]
    for column in integer_columns:
        summary[column] = integer_series(summary[column], column)
    summary["benchmark_patient_eligible"] = require_boolean_series(
        summary["benchmark_patient_eligible"], "benchmark_patient_eligible"
    )
    if len(summary) != 35 or summary["patient_id"].nunique() != 35:
        raise FreezeError("Source patient summary is not exactly 35 unique patients")
    if tuple(summary.sort_values("patient_id")["patient_id"].tolist()) != tuple(range(1, 36)):
        raise FreezeError("Source patient summary IDs are not exactly 1..35")
    if int(summary["spectra_count"].sum()) != EXPECTED_TOTAL_SPECTRA:
        raise FreezeError("Source patient summary spectrum total is not 4341")
    expected_totals = {
        "calibration_spectra_count": EXPECTED_ROLE_COUNTS["calibration"],
        "validation_spectra_count": EXPECTED_ROLE_COUNTS["validation"],
        "unassigned_middle_spectra_count": EXPECTED_ROLE_COUNTS["unassigned_middle"],
        "ineligible_spectra_count": EXPECTED_ROLE_COUNTS["ineligible_insufficient_days"],
    }
    for column, expected_total in expected_totals.items():
        if int(summary[column].sum()) != expected_total:
            raise FreezeError(f"Unexpected {column} total")

    calculated_rows: list[dict[str, object]] = []
    role_to_prefix = {
        "calibration": "calibration",
        "validation": "validation",
        "unassigned_middle": "unassigned_middle",
        "ineligible_insufficient_days": "ineligible",
    }
    for patient_id, rows in source_manifest.groupby("patient_id", sort=True):
        item: dict[str, object] = {
            "patient_id": int(patient_id),
            "spectra_count": int(len(rows)),
            "unique_analysis_day_count": int(rows["analysis_day"].nunique()),
            "benchmark_patient_eligible": bool(rows["benchmark_patient_eligible"].iloc[0]),
        }
        for role, prefix in role_to_prefix.items():
            selected = rows.loc[rows["benchmark_role"].eq(role)]
            if prefix != "ineligible":
                item[f"{prefix}_day_count"] = int(selected["analysis_day"].nunique())
            item[f"{prefix}_spectra_count"] = int(len(selected))
        calculated_rows.append(item)
    calculated = pd.DataFrame(calculated_rows)
    calculated = calculated[SOURCE_SUMMARY_USECOLS].sort_values("patient_id").reset_index(drop=True)
    observed = summary[SOURCE_SUMMARY_USECOLS].sort_values("patient_id").reset_index(drop=True)
    if not calculated.equals(observed):
        raise FreezeError("Patient summary does not exactly reconcile to the split manifest")


def build_inner_manifest(source_manifest: pd.DataFrame) -> pd.DataFrame:
    calibration = source_manifest.loc[
        source_manifest["benchmark_role"].eq("calibration"),
        ["patient_id", "spectrum_id", "source_row", "analysis_day"],
    ].copy()
    day_to_block: dict[tuple[int, int], int] = {}
    for patient_id, patient_rows in calibration.groupby("patient_id", sort=True):
        sorted_days = np.sort(patient_rows["analysis_day"].unique().astype(np.int64))
        if len(sorted_days) != EXPECTED_CALIBRATION_DAYS:
            raise FreezeError(f"Patient {patient_id} does not have 25 calibration days")
        blocks = np.array_split(sorted_days, EXPECTED_INNER_BLOCKS)
        if [len(block) for block in blocks] != [3, 3, 3, 3, 3, 2, 2, 2, 2, 2]:
            raise FreezeError(f"Unexpected numpy.array_split block sizes for patient {patient_id}")
        for block_number, block_days in enumerate(blocks, start=1):
            for analysis_day in block_days.tolist():
                key = (int(patient_id), int(analysis_day))
                if key in day_to_block:
                    raise FreezeError(f"Duplicate day-to-block mapping: {key}")
                day_to_block[key] = block_number
    calibration["phase_c_role"] = "calibration"
    calibration["inner_block"] = [
        day_to_block[(int(patient_id), int(analysis_day))]
        for patient_id, analysis_day in zip(
            calibration["patient_id"], calibration["analysis_day"], strict=True
        )
    ]
    calibration = calibration[INNER_MANIFEST_COLUMNS].sort_values(
        ["patient_id", "analysis_day", "source_row", "spectrum_id"], kind="mergesort"
    )
    return calibration.reset_index(drop=True)


def validate_inner_manifest(
    inner_manifest: pd.DataFrame, source_manifest: pd.DataFrame
) -> None:
    if list(inner_manifest.columns) != INNER_MANIFEST_COLUMNS:
        raise FreezeError("Phase C inner manifest has an unexpected schema")
    if len(inner_manifest) != EXPECTED_ROLE_COUNTS["calibration"]:
        raise FreezeError("Phase C inner manifest does not contain 3279 rows")
    if inner_manifest.isna().any().any():
        raise FreezeError("Phase C inner manifest contains missing values")
    if inner_manifest["spectrum_id"].duplicated().any():
        raise FreezeError("A calibration spectrum appears more than once")
    if inner_manifest["source_row"].duplicated().any():
        raise FreezeError("A calibration source row appears more than once")
    if inner_manifest["patient_id"].nunique() != len(EXPECTED_ELIGIBLE_PATIENTS):
        raise FreezeError("Phase C inner manifest does not contain 33 patients")
    if tuple(sorted(inner_manifest["patient_id"].unique().tolist())) != EXPECTED_ELIGIBLE_PATIENTS:
        raise FreezeError("Phase C inner manifest contains an unexpected patient")
    if not inner_manifest["phase_c_role"].eq("calibration").all():
        raise FreezeError("Phase C inner manifest contains a non-calibration role")
    if set(inner_manifest["inner_block"].unique().tolist()) != set(range(1, 11)):
        raise FreezeError("Phase C inner_block is not exactly 1..10")

    source_calibration = source_manifest.loc[
        source_manifest["benchmark_role"].eq("calibration"),
        ["patient_id", "spectrum_id", "source_row", "analysis_day"],
    ].sort_values(["patient_id", "analysis_day", "source_row", "spectrum_id"], kind="mergesort")
    observed_identity = inner_manifest[
        ["patient_id", "spectrum_id", "source_row", "analysis_day"]
    ].reset_index(drop=True)
    expected_identity = source_calibration.reset_index(drop=True)
    if not observed_identity.equals(expected_identity):
        raise FreezeError("Phase C inner manifest identities do not exactly match calibration")

    prohibited_ids = set(
        source_manifest.loc[
            ~source_manifest["benchmark_role"].eq("calibration"), "spectrum_id"
        ].tolist()
    )
    if set(inner_manifest["spectrum_id"].tolist()).intersection(prohibited_ids):
        raise FreezeError("A validation, middle, or ineligible spectrum entered the inner manifest")

    for patient_id, patient_rows in inner_manifest.groupby("patient_id", sort=True):
        if patient_rows["analysis_day"].nunique() != EXPECTED_CALIBRATION_DAYS:
            raise FreezeError(f"Patient {patient_id} does not have 25 inner-manifest days")
        if patient_rows.groupby("analysis_day")["inner_block"].nunique().ne(1).any():
            raise FreezeError(f"Patient {patient_id} has a day split across blocks")
        day_counts = (
            patient_rows[["analysis_day", "inner_block"]]
            .drop_duplicates()
            .groupby("inner_block")["analysis_day"]
            .nunique()
            .reindex(range(1, 11), fill_value=0)
            .tolist()
        )
        if day_counts != [3, 3, 3, 3, 3, 2, 2, 2, 2, 2]:
            raise FreezeError(f"Unexpected inner block day counts for patient {patient_id}")
        sorted_days = np.sort(patient_rows["analysis_day"].unique().astype(np.int64))
        expected_map = {
            int(day): block_number
            for block_number, block in enumerate(
                np.array_split(sorted_days, EXPECTED_INNER_BLOCKS), start=1
            )
            for day in block.tolist()
        }
        observed_map = (
            patient_rows[["analysis_day", "inner_block"]]
            .drop_duplicates()
            .set_index("analysis_day")["inner_block"]
            .astype(int)
            .to_dict()
        )
        if observed_map != expected_map:
            raise FreezeError(f"Patient {patient_id} day-block mapping is not deterministic")

    prohibited_terms = (
        "glucose",
        "prediction",
        "reference",
        "residual",
        "error",
        "mae",
        "mse",
        "rmse",
        "performance",
    )
    lowered_columns = [column.lower() for column in inner_manifest.columns]
    if any(term in column for term in prohibited_terms for column in lowered_columns):
        raise FreezeError("Phase C inner manifest contains a target/performance column")


def protocol_text() -> str:
    return f"""# Phase C patient-specific temporal modeling and inner-selection protocol

## Protocol status and required label

Status: **FROZEN BEFORE PHASE C MODEL FITTING OR PERFORMANCE EVALUATION**  
Protocol date: 2026-08-18

Every Phase C protocol, execution audit, result, table, and figure must use this statement verbatim:

> {MANDATORY_LABEL}

This protocol freezes modeling, inner latent-variable selection, future final refitting, and future evaluation rules. This freeze does not fit a model, calculate a prediction, or calculate a performance result.

## Frozen temporal authorities

| Governed authority | SHA-256 |
|---|---|
| `02_audit/original_style_reconstruction_protocol.md` | `a7c883e305c0e6d18a5b52a2d5a66d9413383d484587e0e10113b3b6bac15279` |
| `02_audit/original_style_candidate_split_manifest.csv` | `b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080` |
| `02_audit/original_style_candidate_patient_summary.csv` | `851426111da3df9290adea144a109927427bd3c9246ac1aec138b6c6030d2a71` |

The frozen population is 33 eligible patients. Patients 18 and 29 are ineligible for Phase C. The authority assigns 3,279 spectra to `calibration`, 666 to `validation`, 165 to `unassigned_middle`, and 231 to `ineligible_insufficient_days`.

For an eligible patient, `analysis_day` is sorted numerically. The first 25 observed days are calibration, the final five observed days are independent validation, and intervening observed days are retained as `unassigned_middle` but unused. Every spectrum on an assigned day inherits that day's role. No glucose value, quality flag, depth, or model result affects this assignment.

## Patient-local model scope and leakage boundary

- Fit one independent model for each of the 33 eligible patients.
- Never pool spectra across patients for preprocessing fitting, LV selection, PLSR fitting, refitting, or fallback.
- A patient's final validation spectra and reference values must never contribute to preprocessing fitting, LV selection, model fitting, failure handling, or fallback decisions.
- `unassigned_middle` spectra are not used for training, tuning, validation, fallback, or reporting.
- Spectra from patients 18 and 29 are not used in Phase C.
- The future execution must authorize data by the exact frozen patient/spectrum/source-row/day membership, not by patient count alone.

## Sole preprocessing pipeline

The only authorized pipeline is `PP03_SG15P1_EMSC6_MC`:

1. all 940 raw Raman variables in their frozen order;
2. `scipy.signal.savgol_filter` along the Raman-variable axis with window length 15, polynomial order 1, derivative 0, delta 1.0, and mode `interp`;
3. sixth-order EMSC using a reference derived only from the current training partition; and
4. feature mean-centering using a center vector derived only from the current training partition.

The EMSC reference is the arithmetic mean of Savitzky-Golay-smoothed training spectra. The normalized axis basis and EMSC degree-six numerical contract remain those in the frozen preprocessing configuration and implementation. Held-out calibration spectra and final-validation spectra may be transformed only with the already fitted training reference and center; they cannot update shared state. No SNV, unit-variance scaling, preprocessing selection, cropping, interpolation, denoising, or other preprocessing is authorized.

This is the project's **approximate paper-inspired** pipeline. It must not be described as the source paper's exact EMSC implementation.

Frozen preprocessing authorities:

| Artifact | SHA-256 |
|---|---|
| `02_audit/preprocessing_candidate_registry.csv` | `6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba` |
| `02_audit/preprocessing_config.json` | `51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422` |
| `08_code/raman_preprocessing.py` | `5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0` |

The frozen `raman_preprocessing.py` numerical implementation is protected and must not be edited or monkey-patched. Its present fit authorization is specific to the participant-disjoint Phase A partition sizes, so it cannot directly authorize a one-patient Phase C fit. Before Phase C execution, a separately governed Phase C membership adapter must preserve the pinned PP03 numerical operations exactly, pass explicit numerical-equivalence and leakage tests, and authorize the exact patient-local calibration membership. This protocol freeze does not create that adapter.

## Sole model family and candidates

The sole model family is PLSR using `sklearn.cross_decomposition.PLSRegression`. The eight frozen LV candidates are:

`[2, 4, 6, 8, 10, 12, 15, 20]`

For each candidate, use `copy=True`, `max_iter=500`, `scale=False`, and `tol=1e-6`, with `n_components` equal to the candidate LV count. No model-specific scaler or target scaling is used. These definitions are anchored by `02_audit/model_candidate_registry.csv` (SHA-256 `5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15`) and `08_code/raman_models.py` (SHA-256 `211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb`). Its current Phase A fit guard also requires a separately governed Phase C membership adapter; the frozen file must not be edited or bypassed.

Ridge, SVR, ElasticNet, Dummy mean, and every other model family are prohibited as selection competitors. This is intentionally a paper-inspired PLSR temporal benchmark, not a general model-search benchmark.

## Deterministic calibration-day blocks

For each eligible patient:

1. Select only the 25 frozen `calibration` analysis days.
2. Sort their unique integer `analysis_day` values numerically.
3. Call `numpy.array_split(sorted_25_day_array, 10)` exactly once.
4. Number the returned blocks 1 through 10 in chronological order.
5. Assign every spectrum from a day to that day's one block.

“Contiguous” means contiguous positions in the sorted observed-day sequence; the numeric day values need not be consecutive integers. Under `numpy.array_split`, blocks 1–5 contain three complete days each and blocks 6–10 contain two complete days each.

`phase_c_inner_day_block_manifest.csv` is a 3,279-row held-out-block assignment, not a 10-times-expanded train/validation ledger. In future inner fold `b`, rows with `inner_block == b` are held out and the same patient's rows with every other block number are training rows.

## Calibration-only inner CV and LV selection

For each patient and each of the eight LV candidates, run ten calibration-only folds. For fold `b`:

- fit a fresh PP03 preprocessing state on that patient's nine training blocks only;
- fit a fresh PLSR candidate on the same nine training blocks only;
- transform and predict the held-out complete-day block without updating preprocessing or model state; and
- do not load or access any final-validation or unassigned-middle reference or spectrum.

Across ten folds, every calibration spectrum receives exactly one OOF prediction for each LV candidate. OOF values are pooled across all of that patient's calibration spectra; folds and days are not averaged as equal-weight units.

For each LV candidate, define calibration OOF RMSE as

`sqrt(mean((prediction - reference)^2))`

over all calibration spectra for that patient. This unrounded pooled OOF RMSE is the sole selection metric. Let `r_min` be the smallest unrounded OOF RMSE. The tie set contains candidates satisfying `abs(r_i - r_min) < 1e-12`; a difference exactly equal to `1e-12` is not a tie. Select the smallest LV count in the tie set. Record pooled calibration OOF MAE descriptively, but it must not influence selection.

The exact source-paper implementation of “simultaneous minimization” is unavailable. This deterministic calibration-only CV-RMSE rule is a transparent approximation; no unreported simultaneous-minimization formula is invented.

A candidate is eligible for selection only if all ten folds complete with finite OOF predictions and no governed numerical or convergence failure. There is no validation-informed retry or fallback. If no LV candidate is valid, stop that patient's execution for review before accessing final validation. A final-refit failure also stops evaluation; it does not authorize trying another LV based on validation behavior.

## Future final patient-specific refit

Future execution only:

- refit PP03 once on all and only the patient's frozen calibration spectra;
- fit PLSR once with that patient's selected LV count on the same calibration spectra;
- transform and predict every spectrum from that patient's frozen final five validation days exactly once;
- do not use `unassigned_middle` spectra; and
- do not use another patient's spectra.

Final validation remains sealed until LV selection has been irreversibly frozen for that patient.

## Frozen future Phase C evaluation

This section authorizes definitions for later execution but no calculation during this freeze.

For patient `p`, across all of that patient's frozen final-validation spectra, let residual `e = prediction - reference`. Report:

- `n_validation_spectra_p`;
- selected LV count;
- `MAE_p = mean(abs(e))`;
- `MSE_p = mean(e^2)`;
- `RMSE_p = sqrt(MSE_p)`; and
- `Bias_p = mean(e)`, where positive bias means overprediction.

Across the 33 patients, the headline patient-balanced metrics are:

- `PB-MAE = mean(MAE_p)`;
- `PB-RMSE = sqrt(mean(MSE_p))`, explicitly not mean patient RMSE; and
- `Mean patient bias = mean(Bias_p)`.

Secondary point estimates are pooled spectrum-level MAE and pooled spectrum-level RMSE across all 666 final-validation spectra, with every spectrum weighted equally. They are not headline patient-balanced metrics.

Compute 95% patient-bootstrap intervals only for the three headline patient-balanced metrics. Use one continuing `numpy.random.default_rng(20260804)` stream. For each of exactly 10,000 sequential replicates, call `rng.choice(sorted_patient_ids, size=33, replace=True)` exactly once and use the same 33 patient occurrences for PB-MAE, PB-RMSE, and mean bias. A repeated patient contributes once per occurrence. PB-RMSE is `sqrt(mean(sampled MSE_p))`. Do not discard or redraw a replicate; any invalid or non-finite replicate stops evaluation. Use `numpy.quantile(values, [0.025, 0.975], method="linear")`. Observed point estimates use the original 33 patient records, never a bootstrap mean or median. No spectrum-level bootstrap or pooled-metric interval is authorized.

MARD, R-squared, regression slope/intercept, Consensus Error Grid, ISUP, correlation, glucose-range stratification, and every other unlisted metric are unauthorized unless a later pre-evaluation frozen amendment explicitly adds them.

## Inner-manifest contract

The exact columns and order are:

`patient_id,spectrum_id,source_row,analysis_day,phase_c_role,inner_block`

The manifest must contain exactly 3,279 unique calibration spectra and source rows from the 33 eligible patients. Every patient must have exactly 25 unique calibration days and blocks 1–10. Every patient/day pair must map to exactly one block; block day counts must be `[3,3,3,3,3,2,2,2,2,2]`. The identity set must equal the calibration identity set in the frozen temporal split authority. No validation, `unassigned_middle`, or ineligible spectrum may occur. The manifest contains no glucose, reference, prediction, residual, error, or performance field.

## Freeze provenance and non-execution statement

`08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py` verifies all pinned temporal, preprocessing, and model governance hashes before structural parsing. It reads only structural fields from the temporal CSV authorities, deterministically creates this protocol and the calibration-only inner manifest, and writes `02_audit/phase_c_temporal_protocol_hashes.sha256` with project-relative governed paths. The sidecar excludes itself to avoid a circular hash; its SHA-256 is reported in the terminal.

No Raman array or glucose value is loaded. No preprocessing, model fit, prediction, OOF error, final-validation result, or performance metric is calculated in this freeze.
"""


def sidecar_bytes(member_hashes: dict[str, str]) -> bytes:
    lines = [f"{member_hashes[path]}  {path}\n" for path in sorted(member_hashes)]
    return "".join(lines).encode("ascii")


def parse_project_sidecar(raw: bytes) -> dict[str, str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise FreezeError("Phase C sidecar is not ASCII") from exc
    if not text.endswith("\n") or "\r" in text:
        raise FreezeError("Phase C sidecar does not use canonical LF line endings")
    entries: dict[str, str] = {}
    previous_path: str | None = None
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.\-/]+)", line)
        if match is None:
            raise FreezeError(f"Malformed Phase C sidecar line: {line!r}")
        digest, rel_path = match.groups()
        if "\\" in rel_path or rel_path.startswith("/") or ".." in Path(rel_path).parts:
            raise FreezeError(f"Unsafe Phase C sidecar path: {rel_path}")
        if rel_path in entries:
            raise FreezeError(f"Duplicate Phase C sidecar member: {rel_path}")
        if previous_path is not None and rel_path <= previous_path:
            raise FreezeError("Phase C sidecar members are not in lexical order")
        entries[rel_path] = digest
        previous_path = rel_path
    if not entries:
        raise FreezeError("Phase C sidecar is empty")
    return entries


def verify_sidecar_members(
    raw: bytes, expected_entries: dict[str, str], staged_paths: dict[str, Path] | None = None
) -> None:
    observed = parse_project_sidecar(raw)
    if observed != dict(sorted(expected_entries.items())):
        raise FreezeError("Phase C sidecar entries do not match the governed member set")
    for rel_path, expected_hash in observed.items():
        path = staged_paths.get(rel_path, PROJECT_ROOT / rel_path) if staged_paths else PROJECT_ROOT / rel_path
        require_regular_file(path) if staged_paths is None or rel_path not in staged_paths else None
        if sha256_file(path) != expected_hash:
            raise FreezeError(f"Phase C sidecar member hash mismatch: {rel_path}")


def refuse_existing_outputs() -> None:
    for path in (PROTOCOL_PATH, INNER_MANIFEST_PATH, SIDECAR_PATH):
        if path.exists() or path.is_symlink():
            raise FreezeError(f"Refusing to overwrite existing output: {path}")


def publish_outputs(staged_to_final: Iterable[tuple[Path, Path]]) -> list[Path]:
    published: list[Path] = []
    try:
        for staged, final in staged_to_final:
            if final.exists() or final.is_symlink():
                raise FreezeError(f"Refusing to overwrite output during publication: {final}")
            os.link(staged, final)
            published.append(final)
        return published
    except BaseException:
        for path in reversed(published):
            try:
                path.unlink()
            except OSError:
                pass
        raise


def print_summary(
    status: str,
    protocol_hash: str | None,
    inner_manifest_hash: str | None,
    script_hash: str | None,
    sidecar_hash: str | None,
    error: str | None = None,
) -> None:
    print("PHASE C TEMPORAL MODELING PROTOCOL FREEZE")
    print()
    print(f"Status: {status}")
    print("Eligible patients: 33")
    print("Calibration spectra: 3279")
    print("Validation spectra reserved: 666")
    print("Unassigned-middle spectra excluded from modeling: 165")
    print("Ineligible spectra excluded from Phase C: 231")
    print("Calibration days per eligible patient: 25")
    print("Inner contiguous day blocks per patient: 10")
    print("PLS candidates: 8")
    print(f"Model fitting performed: {MODEL_FIT_COUNT != 0}")
    print(f"Predictions calculated: {PREDICTION_COUNT != 0}")
    print(f"Performance calculated: {PERFORMANCE_CALCULATION_COUNT != 0}")
    print(f"Protocol SHA-256: {protocol_hash or 'UNAVAILABLE'}")
    print(f"Inner manifest SHA-256: {inner_manifest_hash or 'UNAVAILABLE'}")
    print(f"Script 29 SHA-256: {script_hash or 'UNAVAILABLE'}")
    print(f"Sidecar SHA-256: {sidecar_hash or 'UNAVAILABLE'}")
    if error is not None:
        print(f"ERROR: {error}")
    print("STOP.")


def run_freeze() -> tuple[str, str, str, str]:
    if PROJECT_ROOT.name != "Raman_Glucose_Project":
        raise FreezeError(f"Unexpected project root: {PROJECT_ROOT}")
    if AUDIT_DIR.is_symlink() or not AUDIT_DIR.is_dir():
        raise FreezeError(f"Audit directory is missing or unsafe: {AUDIT_DIR}")
    require_regular_file(SCRIPT_PATH)
    refuse_existing_outputs()

    input_snapshot = verify_expected_inputs()
    verify_existing_sidecars()
    validate_preprocessing_governance()
    validate_model_governance()
    source_manifest = validate_source_manifest()
    validate_source_summary(source_manifest)
    inner_manifest = build_inner_manifest(source_manifest)
    validate_inner_manifest(inner_manifest, source_manifest)

    if MODEL_FIT_COUNT or PREDICTION_COUNT or PERFORMANCE_CALCULATION_COUNT:
        raise FreezeError("A prohibited modeling, prediction, or performance operation occurred")

    protocol_raw = protocol_text().encode("utf-8")
    if not protocol_raw.endswith(b"\n") or b"\r" in protocol_raw:
        raise FreezeError("Generated protocol bytes are not canonical UTF-8/LF")
    if protocol_raw.decode("utf-8").count(MANDATORY_LABEL) != 1:
        raise FreezeError("Mandatory Phase C label is missing or duplicated")

    script_hash = sha256_file(SCRIPT_PATH)
    staging_dir = Path(tempfile.mkdtemp(prefix=".phase_c_freeze_", dir=AUDIT_DIR))
    published: list[Path] = []
    try:
        staged_protocol = staging_dir / PROTOCOL_PATH.name
        staged_manifest = staging_dir / INNER_MANIFEST_PATH.name
        staged_sidecar = staging_dir / SIDECAR_PATH.name
        staged_protocol.write_bytes(protocol_raw)
        inner_manifest.to_csv(staged_manifest, index=False, lineterminator="\n")

        if staged_protocol.read_bytes() != protocol_raw:
            raise FreezeError("Staged protocol failed byte round-trip validation")
        reloaded_manifest = pd.read_csv(staged_manifest)
        for column in ("patient_id", "source_row", "analysis_day", "inner_block"):
            reloaded_manifest[column] = integer_series(reloaded_manifest[column], column)
        validate_inner_manifest(reloaded_manifest, source_manifest)
        if not reloaded_manifest.equals(inner_manifest):
            raise FreezeError("Staged inner manifest failed exact round-trip validation")

        protocol_hash = sha256_file(staged_protocol)
        inner_manifest_hash = sha256_file(staged_manifest)
        member_hashes = dict(input_snapshot)
        member_hashes.update(
            {
                PROTOCOL_REL: protocol_hash,
                INNER_MANIFEST_REL: inner_manifest_hash,
                SCRIPT_REL: script_hash,
            }
        )
        sidecar_raw = sidecar_bytes(member_hashes)
        staged_sidecar.write_bytes(sidecar_raw)
        if staged_sidecar.read_bytes() != sidecar_raw:
            raise FreezeError("Staged sidecar failed byte round-trip validation")
        verify_sidecar_members(
            sidecar_raw,
            member_hashes,
            staged_paths={
                PROTOCOL_REL: staged_protocol,
                INNER_MANIFEST_REL: staged_manifest,
            },
        )

        if verify_expected_inputs() != input_snapshot:
            raise FreezeError("A frozen input changed while the Phase C freeze was running")
        if sha256_file(SCRIPT_PATH) != script_hash:
            raise FreezeError("Script 29 changed while the Phase C freeze was running")

        published = publish_outputs(
            [
                (staged_protocol, PROTOCOL_PATH),
                (staged_manifest, INNER_MANIFEST_PATH),
                (staged_sidecar, SIDECAR_PATH),
            ]
        )
        if PROTOCOL_PATH.read_bytes() != protocol_raw:
            raise FreezeError("Published protocol failed exact validation")
        final_manifest = pd.read_csv(INNER_MANIFEST_PATH)
        for column in ("patient_id", "source_row", "analysis_day", "inner_block"):
            final_manifest[column] = integer_series(final_manifest[column], column)
        validate_inner_manifest(final_manifest, source_manifest)
        if not final_manifest.equals(inner_manifest):
            raise FreezeError("Published manifest failed exact validation")
        final_sidecar_raw = SIDECAR_PATH.read_bytes()
        if final_sidecar_raw != sidecar_raw:
            raise FreezeError("Published sidecar differs from staged canonical bytes")
        verify_sidecar_members(final_sidecar_raw, member_hashes)
        if verify_expected_inputs() != input_snapshot:
            raise FreezeError("A frozen input changed during Phase C publication")
        if sha256_file(SCRIPT_PATH) != script_hash:
            raise FreezeError("Script 29 changed during Phase C publication")
        if MODEL_FIT_COUNT or PREDICTION_COUNT or PERFORMANCE_CALCULATION_COUNT:
            raise FreezeError("A prohibited operation counter is nonzero")
        sidecar_hash = sha256_file(SIDECAR_PATH)
        return protocol_hash, inner_manifest_hash, script_hash, sidecar_hash
    except BaseException:
        for path in reversed(published):
            try:
                path.unlink()
            except OSError:
                pass
        raise
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)


def main() -> int:
    try:
        hashes = run_freeze()
    except Exception as exc:
        script_hash = sha256_file(SCRIPT_PATH) if SCRIPT_PATH.is_file() else None
        print_summary("FAIL", None, None, script_hash, None, str(exc))
        return 1
    print_summary("PASS", *hashes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
