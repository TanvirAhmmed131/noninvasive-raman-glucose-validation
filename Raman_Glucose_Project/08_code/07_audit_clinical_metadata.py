"""Step 6: descriptive audit of glucose, collection depth, and skin thickness."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


METADATA_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
    "glucose_mmol_L", "collection_depth_um", "skin_thickness_um",
)
PATIENT_CLINICAL_COLUMNS = (
    "patient_id", "spectra_count", "unique_analysis_days", "glucose_count",
    "glucose_min_mmol_L", "glucose_max_mmol_L", "glucose_range_mmol_L",
    "glucose_mean_mmol_L", "glucose_median_mmol_L", "glucose_std_mmol_L",
    "glucose_q25_mmol_L", "glucose_q75_mmol_L", "glucose_iqr_mmol_L",
    "unique_glucose_count", "timestamp_raw_min", "timestamp_raw_max",
    "collection_depth_unique_count", "skin_thickness_unique_count",
)
DEPTH_COLUMNS = (
    "collection_depth_um", "spectra_count", "spectra_percentage",
    "unique_patient_count", "patient_ids",
)
SKIN_COLUMNS = (
    "skin_thickness_um", "spectra_count", "spectra_percentage",
    "unique_patient_count", "patient_ids",
)
SUMMARY_COLUMNS = ("category", "metric", "value", "status", "notes")


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable 01_raw_extracted directory."""
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate the project root containing 01_raw_extracted/.")


def display(value: Any) -> str:
    """Store values in the tidy summary without unnecessary numerical rounding."""
    if isinstance(value, (bool, np.bool_)):
        return str(bool(value))
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        return format(float(value), ".17g")
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, default=str, separators=(",", ":"))
    return str(value)


def is_integer_valued(series: pd.Series) -> bool:
    """Return True only for complete finite whole-number series."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.isna().any():
        return False
    values = numeric.to_numpy(dtype=float)
    return bool(np.isfinite(values).all() and np.equal(values, np.floor(values)).all())


@dataclass
class Reporter:
    """Collect the requested status-coded tidy audit-summary entries."""

    entries: list[dict[str, str]] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)

    def add(self, category: str, metric: str, value: Any, status: str, notes: str) -> None:
        if status not in {"PASSED", "FAILED", "INFORMATIONAL", "PROVISIONAL"}:
            raise ValueError(f"Unexpected audit status: {status}")
        self.entries.append({
            "category": category, "metric": metric, "value": display(value),
            "status": status, "notes": notes,
        })
        if status == "FAILED":
            self.failures.append(f"{category}.{metric}: {notes}")

    def check(self, category: str, metric: str, passed: bool, notes: str) -> None:
        self.add(category, metric, passed, "PASSED" if passed else "FAILED", notes)
        print(f"  {'PASSED' if passed else 'FAILED'} | {metric}: {passed}")

    @staticmethod
    def info(metric: str, value: Any, notes: str = "") -> None:
        suffix = f" ({notes})" if notes else ""
        print(f"  INFORMATIONAL | {metric}: {value}{suffix}")


def descriptive_stats(series: pd.Series, include_variance: bool = True) -> dict[str, Any]:
    """Return unrounded descriptive statistics for a complete numeric series."""
    values = series.to_numpy(dtype=float)
    quantiles = series.quantile([0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99])
    mean = series.mean()
    stats: dict[str, Any] = {
        "count": int(series.count()), "missing_count": int(series.isna().sum()),
        "non_finite_count": int((~np.isfinite(values)).sum()), "minimum": series.min(),
        "maximum": series.max(), "mean": mean, "median": series.median(),
        "standard_deviation": series.std(), "p01": quantiles.loc[0.01], "p05": quantiles.loc[0.05],
        "p10": quantiles.loc[0.10], "p25": quantiles.loc[0.25], "p50": quantiles.loc[0.50],
        "p75": quantiles.loc[0.75], "p90": quantiles.loc[0.90], "p95": quantiles.loc[0.95],
        "p99": quantiles.loc[0.99], "interquartile_range": quantiles.loc[0.75] - quantiles.loc[0.25],
        "unique_value_count": int(series.nunique()),
    }
    if include_variance:
        stats["variance"] = series.var()
    stats["coefficient_of_variation"] = stats["standard_deviation"] / mean if mean != 0 else "N/A"
    return stats


def constant_profiles(metadata: pd.DataFrame, column: str) -> pd.DataFrame:
    """Determine patient and patient-day constancy without averaging variable values."""
    rows: list[dict[str, Any]] = []
    for patient_id, group in metadata.groupby("patient_id", sort=True):
        day_value_sets = [tuple(sorted(day_group[column].unique())) for _, day_group in group.groupby("analysis_day", sort=True)]
        patient_day_unique_counts = group.groupby("analysis_day")[column].nunique()
        unique_count = group[column].nunique()
        rows.append({
            "patient_id": patient_id,
            "unique_value_count": unique_count,
            "minimum": group[column].min(),
            "maximum": group[column].max(),
            "constant_within_patient": bool(unique_count == 1),
            "changes_across_analysis_days": bool(len(set(day_value_sets)) > 1),
            "changes_within_same_patient_day": bool((patient_day_unique_counts > 1).any()),
        })
    return pd.DataFrame(rows).sort_values("patient_id", kind="stable").reset_index(drop=True)


def value_distribution(metadata: pd.DataFrame, column: str, output_columns: tuple[str, ...]) -> pd.DataFrame:
    """Create a frequency table per exact collection depth or skin-thickness value."""
    rows: list[dict[str, Any]] = []
    for value, group in metadata.groupby(column, sort=True):
        rows.append({
            column: value,
            "spectra_count": len(group),
            "spectra_percentage": len(group) / len(metadata) * 100,
            "unique_patient_count": group["patient_id"].nunique(),
            "patient_ids": ";".join(str(int(patient_id)) for patient_id in sorted(group["patient_id"].unique())),
        })
    return pd.DataFrame(rows, columns=output_columns).sort_values(column, kind="stable").reset_index(drop=True)


def patient_clinical_summary(metadata: pd.DataFrame) -> pd.DataFrame:
    """Create the requested patient-level descriptive glucose summary."""
    rows: list[dict[str, Any]] = []
    for patient_id, group in metadata.groupby("patient_id", sort=True):
        glucose = group["glucose_mmol_L"]
        q25, q75 = glucose.quantile([0.25, 0.75])
        rows.append({
            "patient_id": patient_id, "spectra_count": len(group),
            "unique_analysis_days": group["analysis_day"].nunique(), "glucose_count": glucose.count(),
            "glucose_min_mmol_L": glucose.min(), "glucose_max_mmol_L": glucose.max(),
            "glucose_range_mmol_L": glucose.max() - glucose.min(), "glucose_mean_mmol_L": glucose.mean(),
            "glucose_median_mmol_L": glucose.median(), "glucose_std_mmol_L": glucose.std(),
            "glucose_q25_mmol_L": q25, "glucose_q75_mmol_L": q75,
            "glucose_iqr_mmol_L": q75 - q25, "unique_glucose_count": glucose.nunique(),
            "timestamp_raw_min": group["timestamp_raw"].min(), "timestamp_raw_max": group["timestamp_raw"].max(),
            "collection_depth_unique_count": group["collection_depth_um"].nunique(),
            "skin_thickness_unique_count": group["skin_thickness_um"].nunique(),
        })
    return pd.DataFrame(rows, columns=PATIENT_CLINICAL_COLUMNS).sort_values("patient_id", kind="stable").reset_index(drop=True)


def glucose_coverage(metadata: pd.DataFrame, reporter: Reporter) -> list[dict[str, Any]]:
    """Describe fixed numerical glucose intervals, without clinical interpretation."""
    glucose = metadata["glucose_mmol_L"]
    minimum = glucose.min()
    bins: list[tuple[str, pd.Series]] = [
        (f"[{display(minimum)}, 3)", (glucose >= minimum) & (glucose < 3)),
        ("[3, 4)", (glucose >= 3) & (glucose < 4)),
        ("[4, 5)", (glucose >= 4) & (glucose < 5)),
        ("[5, 7)", (glucose >= 5) & (glucose < 7)),
        ("[7, 10)", (glucose >= 7) & (glucose < 10)),
        ("[10, 15)", (glucose >= 10) & (glucose < 15)),
        ("[15, 20)", (glucose >= 15) & (glucose < 20)),
        ("[20, 25)", (glucose >= 20) & (glucose < 25)),
        ("[25, 30]", (glucose >= 25) & (glucose <= 30)),
        ("above 30", glucose > 30),
    ]
    rows: list[dict[str, Any]] = []
    for label, mask in bins:
        subset = metadata.loc[mask]
        count = len(subset)
        percentage = count / len(metadata) * 100
        very_few = count / len(metadata) < 0.01
        rows.append({"interval": label, "spectra_count": count, "spectra_percentage": percentage, "unique_patient_count": subset["patient_id"].nunique(), "very_few": very_few})
        reporter.add("glucose_coverage", f"{label}_spectra_count", count, "INFORMATIONAL", "Descriptive numerical interval only; not a clinical category.")
        reporter.add("glucose_coverage", f"{label}_spectra_percentage", percentage, "INFORMATIONAL", "Percentage of all spectra in this descriptive numerical interval.")
        reporter.add("glucose_coverage", f"{label}_unique_patient_count", subset["patient_id"].nunique(), "INFORMATIONAL", "Unique patients represented in this descriptive numerical interval.")
        reporter.add("glucose_coverage", f"{label}_very_few_coverage", very_few, "PROVISIONAL", "PROVISIONAL descriptive rule: fewer than 1% of all spectra; not a clinical or quality classification.")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly permit replacement of all Step 6 output CSV files.")
    args = parser.parse_args()
    reporter = Reporter()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        metadata_path = root / "01_raw_extracted" / "metadata.csv"
        reference_patient_path = root / "02_audit" / "patient_summary.csv"
        reference_measurement_path = root / "02_audit" / "measurement_summary.csv"
        reference_dataset_path = root / "02_audit" / "dataset_summary.csv"
        output_dir = root / "02_audit"
        clinical_path = output_dir / "clinical_metadata_summary.csv"
        patient_path = output_dir / "patient_clinical_summary.csv"
        depth_path = output_dir / "collection_depth_summary.csv"
        skin_path = output_dir / "skin_thickness_summary.csv"
        output_paths = (clinical_path, patient_path, depth_path, skin_path)

        print(f"Input metadata path: {metadata_path}")
        print(f"Input metadata exists: {metadata_path.is_file()}")
        print(f"Input metadata file size (bytes): {metadata_path.stat().st_size if metadata_path.is_file() else 'N/A'}")
        print(f"Reference files for consistency checking only: {reference_patient_path}, {reference_measurement_path}, {reference_dataset_path}")
        if not metadata_path.is_file():
            raise FileNotFoundError("Required read-only metadata.csv is missing.")
        missing_references = [path for path in (reference_patient_path, reference_measurement_path, reference_dataset_path) if not path.is_file()]
        if missing_references:
            raise FileNotFoundError("Required Step 4/5 reference file(s) are missing: " + ", ".join(str(path) for path in missing_references))
        existing_outputs = [path for path in output_paths if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 6 output(s). Re-run with --overwrite only if replacement is intended:\n- " + "\n- ".join(str(path) for path in existing_outputs))

        metadata = pd.read_csv(metadata_path, float_precision="round_trip")
        print("\nInput validation results:")
        columns_match = tuple(metadata.columns) == METADATA_COLUMNS
        reporter.check("input_validation", "metadata_columns_exactly_match_specification", columns_match, "Required column names and order.")
        if not columns_match:
            raise ValueError("Unexpected metadata columns; no Step 6 output files were written.")
        reporter.check("input_validation", "total_rows_equal_4341", len(metadata) == 4341, "Expected extracted dataset row count.")
        reporter.check("input_validation", "spectrum_id_is_unique", metadata["spectrum_id"].is_unique, "Each spectrum identifier must be unique.")
        source_sequential = is_integer_valued(metadata["source_row"]) and np.array_equal(metadata["source_row"].to_numpy(dtype=np.int64), np.arange(len(metadata)))
        reporter.check("input_validation", "source_row_is_unique_and_sequential", metadata["source_row"].is_unique and source_sequential, "source_row must be unique and run from 0 to N-1.")
        reporter.check("input_validation", "patient_id_has_no_missing_values", not metadata["patient_id"].isna().any(), "patient_id must be present for every row.")
        for column in ("glucose_mmol_L", "collection_depth_um", "skin_thickness_um"):
            numeric = pd.api.types.is_numeric_dtype(metadata[column])
            finite = numeric and bool(np.isfinite(metadata[column].to_numpy(dtype=float)).all())
            reporter.check("input_validation", f"{column}_is_numeric_and_finite", numeric and finite, f"{column} must be numeric and finite.")
        no_clinical_missing = not metadata[["glucose_mmol_L", "collection_depth_um", "skin_thickness_um"]].isna().any().any()
        reporter.check("input_validation", "clinical_metadata_fields_have_no_missing_values", no_clinical_missing, "Glucose, collection depth, and skin thickness must be complete.")
        if reporter.failures:
            raise ValueError("Structural input validation failed; no Step 6 output files were written.")

        glucose = metadata["glucose_mmol_L"]
        glucose_stats = descriptive_stats(glucose)
        print("\nOverall glucose statistics:")
        for metric, value in glucose_stats.items():
            Reporter.info(metric, value, "Descriptive only; no clinical categories are assigned.")
            reporter.add("glucose_overall", metric, value, "INFORMATIONAL", "Descriptive glucose statistic only; no clinical interpretation.")

        print("\nDescriptive glucose coverage:")
        print("  Fixed numerical intervals are descriptive only and are not clinical categories.")
        coverage_rows = glucose_coverage(metadata, reporter)
        for row in coverage_rows:
            Reporter.info(row["interval"], {"spectra_count": row["spectra_count"], "spectra_percentage": row["spectra_percentage"], "unique_patient_count": row["unique_patient_count"], "very_few_provisional": row["very_few"]})

        patient_clinical = patient_clinical_summary(metadata)
        ranges = patient_clinical["glucose_range_mmol_L"]
        min_range_patient = patient_clinical.loc[ranges.idxmin(), "patient_id"]
        max_range_patient = patient_clinical.loc[ranges.idxmax(), "patient_id"]
        below_two = patient_clinical.loc[ranges < 2, "patient_id"].tolist()
        above_ten = patient_clinical.loc[ranges > 10, "patient_id"].tolist()
        print("\nPatient-specific glucose-range statistics:")
        for metric, value in {
            "patient_with_smallest_glucose_range": min_range_patient,
            "patient_with_largest_glucose_range": max_range_patient,
            "minimum_patient_specific_glucose_range": ranges.min(),
            "maximum_patient_specific_glucose_range": ranges.max(),
            "median_patient_specific_glucose_range": ranges.median(),
            "patients_with_observed_range_less_than_2_mmol_L": below_two,
            "patients_with_observed_range_exceeding_10_mmol_L": above_ten,
        }.items():
            Reporter.info(metric, value, "Descriptive threshold/value only; no clinical interpretation.")
            reporter.add("glucose_patient", metric, value, "INFORMATIONAL", "Descriptive patient-level range only; no clinical interpretation.")

        depth = metadata["collection_depth_um"]
        depth_stats = descriptive_stats(depth, include_variance=False)
        depth_distribution = value_distribution(metadata, "collection_depth_um", DEPTH_COLUMNS)
        depth_profiles = constant_profiles(metadata, "collection_depth_um")
        print("\nCollection-depth distribution:")
        for metric in ("count", "minimum", "maximum", "mean", "median", "standard_deviation", "unique_value_count"):
            Reporter.info(metric, depth_stats[metric])
            reporter.add("collection_depth", metric, depth_stats[metric], "INFORMATIONAL", "Descriptive collection-depth statistic.")
        Reporter.info("unique_values", depth_distribution["collection_depth_um"].tolist())
        reporter.add("collection_depth", "unique_values", depth_distribution["collection_depth_um"].tolist(), "INFORMATIONAL", "Exact observed collection-depth values.")
        for _, row in depth_distribution.iterrows():
            reporter.add("collection_depth", f"depth_{display(row['collection_depth_um'])}_spectra_count", row["spectra_count"], "INFORMATIONAL", "Spectra at this exact observed depth.")
            reporter.add("collection_depth", f"depth_{display(row['collection_depth_um'])}_spectra_percentage", row["spectra_percentage"], "INFORMATIONAL", "Percentage of all spectra at this exact observed depth.")
            reporter.add("collection_depth", f"depth_{display(row['collection_depth_um'])}_unique_patient_count", row["unique_patient_count"], "INFORMATIONAL", "Unique patients at this exact observed depth.")
        depth_one = int((depth_profiles["unique_value_count"] == 1).sum())
        depth_many = int((depth_profiles["unique_value_count"] > 1).sum())
        depth_multi_day = int(
            (metadata.groupby(["patient_id", "analysis_day"])["collection_depth_um"].nunique() > 1).sum()
        )
        Reporter.info("patients_with_one_unique_depth", depth_one)
        Reporter.info("patients_with_more_than_one_unique_depth", depth_many)
        Reporter.info("patient_day_groups_with_more_than_one_depth", depth_multi_day)
        Reporter.info("depth_is_globally_constant", depth.nunique() == 1)
        Reporter.info("depth_is_constant_per_patient", depth_many == 0)
        for metric, value in {
            "patients_with_one_unique_depth": depth_one, "patients_with_more_than_one_unique_depth": depth_many,
            "patient_day_groups_with_more_than_one_depth": depth_multi_day,
            "depth_is_globally_constant": depth.nunique() == 1, "depth_is_constant_per_patient": depth_many == 0,
        }.items():
            reporter.add("collection_depth", metric, value, "INFORMATIONAL", "Descriptive dataset property; depth is not assumed to be an experimental treatment.")
        for _, row in depth_profiles.iterrows():
            for metric in ("unique_value_count", "minimum", "maximum", "constant_within_patient", "changes_across_analysis_days", "changes_within_same_patient_day"):
                reporter.add("collection_depth", f"patient_{int(row['patient_id'])}_{metric}", row[metric], "INFORMATIONAL", "Patient-level descriptive depth property; variable values are not averaged.")

        skin = metadata["skin_thickness_um"]
        skin_stats = descriptive_stats(skin)
        skin_distribution = value_distribution(metadata, "skin_thickness_um", SKIN_COLUMNS)
        skin_profiles = constant_profiles(metadata, "skin_thickness_um")
        print("\nSkin-thickness distribution:")
        for metric in ("count", "minimum", "maximum", "mean", "median", "standard_deviation", "variance", "p01", "p05", "p25", "p50", "p75", "p95", "p99", "unique_value_count"):
            Reporter.info(metric, skin_stats[metric])
            reporter.add("skin_thickness", metric, skin_stats[metric], "INFORMATIONAL", "Descriptive skin-thickness statistic.")
        Reporter.info("unique_values", skin_distribution["skin_thickness_um"].tolist())
        reporter.add("skin_thickness", "unique_values", skin_distribution["skin_thickness_um"].tolist(), "INFORMATIONAL", "Exact observed skin-thickness values.")
        for _, row in skin_distribution.iterrows():
            reporter.add("skin_thickness", f"thickness_{display(row['skin_thickness_um'])}_spectra_count", row["spectra_count"], "INFORMATIONAL", "Spectra at this exact observed skin thickness.")
            reporter.add("skin_thickness", f"thickness_{display(row['skin_thickness_um'])}_spectra_percentage", row["spectra_percentage"], "INFORMATIONAL", "Percentage of all spectra at this exact observed skin thickness.")
            reporter.add("skin_thickness", f"thickness_{display(row['skin_thickness_um'])}_unique_patient_count", row["unique_patient_count"], "INFORMATIONAL", "Unique patients at this exact observed skin thickness.")
        skin_one = int((skin_profiles["unique_value_count"] == 1).sum())
        skin_many = int((skin_profiles["unique_value_count"] > 1).sum())
        skin_multi_day = int(
            (metadata.groupby(["patient_id", "analysis_day"])["skin_thickness_um"].nunique() > 1).sum()
        )
        Reporter.info("patients_with_one_unique_skin_thickness", skin_one)
        Reporter.info("patients_with_more_than_one_unique_skin_thickness", skin_many)
        Reporter.info("patient_day_groups_with_more_than_one_skin_thickness", skin_multi_day)
        Reporter.info("skin_thickness_is_globally_constant", skin.nunique() == 1)
        Reporter.info("skin_thickness_is_constant_per_patient", skin_many == 0)
        for metric, value in {
            "patients_with_one_unique_skin_thickness": skin_one, "patients_with_more_than_one_unique_skin_thickness": skin_many,
            "patient_day_groups_with_more_than_one_skin_thickness": skin_multi_day,
            "skin_thickness_is_globally_constant": skin.nunique() == 1, "skin_thickness_is_constant_per_patient": skin_many == 0,
        }.items():
            reporter.add("skin_thickness", metric, value, "INFORMATIONAL", "Descriptive dataset property only.")
        for _, row in skin_profiles.iterrows():
            for metric in ("unique_value_count", "minimum", "maximum", "constant_within_patient", "changes_across_analysis_days", "changes_within_same_patient_day"):
                reporter.add("skin_thickness", f"patient_{int(row['patient_id'])}_{metric}", row[metric], "INFORMATIONAL", "Patient-level descriptive skin-thickness property; variable values are not averaged.")

        relation = depth_profiles.merge(skin_profiles, on="patient_id", suffixes=("_depth", "_skin"))
        eligible = relation[relation["constant_within_patient_depth"] & relation["constant_within_patient_skin"]].copy()
        eligible["representative_collection_depth_um"] = eligible["minimum_depth"]
        eligible["representative_skin_thickness_um"] = eligible["minimum_skin"]
        included = len(eligible)
        excluded = len(relation) - included
        pearson = eligible["representative_collection_depth_um"].corr(eligible["representative_skin_thickness_um"], method="pearson") if included >= 2 else np.nan
        spearman = eligible["representative_collection_depth_um"].corr(eligible["representative_skin_thickness_um"], method="spearman") if included >= 2 else np.nan
        print("\nDescriptive depth-skin relationship:")
        Reporter.info("patients_included_with_constant_depth_and_skin_values", included, "Only constant-within-patient values are used; variable patient values are not averaged.")
        Reporter.info("patients_excluded_due_to_non_constant_depth_or_skin", excluded)
        Reporter.info("pearson_correlation_descriptive_only", pearson, "No significance testing or causal interpretation is performed.")
        Reporter.info("spearman_correlation_descriptive_only", spearman, "No significance testing or causal interpretation is performed.")
        for metric, value in {
            "patients_included_with_constant_depth_and_skin_values": included,
            "patients_excluded_due_to_non_constant_depth_or_skin": excluded,
            "pearson_correlation_descriptive_only": pearson,
            "spearman_correlation_descriptive_only": spearman,
        }.items():
            reporter.add("depth_skin_relationship", metric, value, "INFORMATIONAL", "DESCRIPTIVE only; no significance test, causal interpretation, or protocol inference.")

        reference_patient = pd.read_csv(reference_patient_path, float_precision="round_trip")
        reference_measurement = pd.read_csv(reference_measurement_path, float_precision="round_trip")
        metadata_patient_counts = metadata.groupby("patient_id").size().sort_index()
        metadata_day_counts = metadata.groupby("patient_id")["analysis_day"].nunique().sort_index()
        reference_patient_sorted = reference_patient.sort_values("patient_id")
        cross_checks = {
            "patient_ids_match_patient_summary": np.array_equal(reference_patient_sorted["patient_id"].to_numpy(), metadata_patient_counts.index.to_numpy()),
            "spectra_counts_per_patient_match_patient_summary": np.array_equal(reference_patient_sorted["spectra_count"].to_numpy(), metadata_patient_counts.to_numpy()),
            "unique_analysis_day_counts_match_patient_summary": np.array_equal(reference_patient_sorted["unique_analysis_days"].to_numpy(), metadata_day_counts.to_numpy()),
            "total_spectra_across_patient_clinical_summary_equals_4341": patient_clinical["spectra_count"].sum() == 4341,
            "collection_depth_spectra_counts_sum_to_4341": depth_distribution["spectra_count"].sum() == 4341,
            "skin_thickness_spectra_counts_sum_to_4341": skin_distribution["spectra_count"].sum() == 4341,
            "every_metadata_row_is_represented_exactly_once_in_summaries": patient_clinical["spectra_count"].sum() == len(metadata) and depth_distribution["spectra_count"].sum() == len(metadata) and skin_distribution["spectra_count"].sum() == len(metadata),
            "measurement_summary_spectra_count_matches_metadata_rows": reference_measurement["spectra_count"].sum() == len(metadata),
        }
        print("\nCross-check results:")
        for metric, passed in cross_checks.items():
            reporter.check("cross_check", metric, bool(passed), "Cross-check against metadata and existing Step 5 summaries.")

        output_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(reporter.entries, columns=SUMMARY_COLUMNS).to_csv(clinical_path, index=False)
        patient_clinical.to_csv(patient_path, index=False)
        depth_distribution.to_csv(depth_path, index=False)
        skin_distribution.to_csv(skin_path, index=False)

        saved_clinical = pd.read_csv(clinical_path, float_precision="round_trip")
        saved_patient = pd.read_csv(patient_path, float_precision="round_trip")
        saved_depth = pd.read_csv(depth_path, float_precision="round_trip")
        saved_skin = pd.read_csv(skin_path, float_precision="round_trip")
        round_trip_checks = {
            "clinical_metadata_summary_has_exact_required_columns": tuple(saved_clinical.columns) == SUMMARY_COLUMNS,
            "patient_clinical_summary_has_one_row_per_patient": len(saved_patient) == metadata["patient_id"].nunique(),
            "patient_clinical_summary_patient_ids_are_unique": saved_patient["patient_id"].is_unique,
            "collection_depth_summary_has_one_row_per_unique_depth": len(saved_depth) == metadata["collection_depth_um"].nunique(),
            "skin_thickness_summary_has_one_row_per_unique_skin_thickness": len(saved_skin) == metadata["skin_thickness_um"].nunique(),
            "all_output_spectra_count_totals_equal_4341": saved_patient["spectra_count"].sum() == 4341 and saved_depth["spectra_count"].sum() == 4341 and saved_skin["spectra_count"].sum() == 4341,
            "no_required_output_columns_are_missing": not set(SUMMARY_COLUMNS).difference(saved_clinical.columns) and not set(PATIENT_CLINICAL_COLUMNS).difference(saved_patient.columns) and not set(DEPTH_COLUMNS).difference(saved_depth.columns) and not set(SKIN_COLUMNS).difference(saved_skin.columns),
            "no_output_rows_are_duplicated_unexpectedly": not saved_patient.duplicated().any() and not saved_depth.duplicated().any() and not saved_skin.duplicated().any() and not saved_clinical.duplicated().any(),
        }
        print("\nOutput paths and table shapes:")
        for path, frame in ((clinical_path, saved_clinical), (patient_path, saved_patient), (depth_path, saved_depth), (skin_path, saved_skin)):
            print(f"  {path}: {frame.shape}")
        print("\nRound-trip output validation:")
        for metric, passed in round_trip_checks.items():
            reporter.check("cross_check", metric, bool(passed), "Reloaded using pandas.read_csv(float_precision='round_trip').")

        statuses = pd.Series([entry["status"] for entry in reporter.entries]).value_counts()
        print(f"\nNumber of PASSED checks: {int(statuses.get('PASSED', 0))}")
        print(f"Number of FAILED checks: {int(statuses.get('FAILED', 0))}")
        print(f"Number of INFORMATIONAL entries: {int(statuses.get('INFORMATIONAL', 0))}")
        print(f"Number of PROVISIONAL entries: {int(statuses.get('PROVISIONAL', 0))}")
        if reporter.failures:
            print("Warnings and unresolved findings:")
            for failure in reporter.failures:
                print(f"  - {failure}")
            print("STEP 6 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings and unresolved findings: None")
        print("STEP 6 RESULT: PASSED WITH NO STRUCTURAL FAILURES")
        return 0

    except (FileNotFoundError, FileExistsError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
