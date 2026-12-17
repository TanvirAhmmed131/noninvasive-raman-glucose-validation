"""Step 5: read-only patient, day, timestamp, and measurement-hierarchy audit."""

from __future__ import annotations

import argparse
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
MEASUREMENT_COLUMNS = (
    "patient_id", "analysis_day", "spectra_count", "unique_timestamp_count",
    "repeated_timestamp_count", "first_source_row", "last_source_row",
    "first_spectrum_id", "last_spectrum_id", "timestamp_raw_min", "timestamp_raw_max",
    "timestamp_datetime_min", "timestamp_datetime_max", "within_day_duration_minutes",
    "glucose_min_mmol_L", "glucose_max_mmol_L", "glucose_mean_mmol_L",
    "collection_depth_unique_count", "skin_thickness_unique_count",
)
PATIENT_COLUMNS = (
    "patient_id", "spectra_count", "unique_analysis_days", "analysis_day_min",
    "analysis_day_max", "missing_day_label_count", "spectra_per_day_min",
    "spectra_per_day_max", "spectra_per_day_mean", "spectra_per_day_median",
    "unique_timestamp_count", "duplicate_timestamp_count", "timestamp_raw_min",
    "timestamp_raw_max", "timestamp_datetime_min", "timestamp_datetime_max", "duration_days",
    "timestamp_non_decreasing_in_source_order", "analysis_day_non_decreasing_in_time_order",
    "minimum_gap_minutes", "median_gap_minutes", "maximum_gap_days", "zero_length_gap_count",
    "patient_days_spanning_multiple_calendar_dates", "calendar_dates_with_multiple_analysis_days",
)


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable 01_raw_extracted directory."""
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate the project root containing 01_raw_extracted/.")


def format_timestamp(value: pd.Timestamp) -> str:
    """Return a non-rounded, ISO-like datetime string for a derived output only."""
    return value.isoformat(sep=" ")


def is_integer_valued(series: pd.Series) -> bool:
    """Return True only if a complete numeric series contains finite whole numbers."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.isna().any():
        return False
    values = numeric.to_numpy(dtype=float)
    return bool(np.isfinite(values).all() and np.equal(values, np.floor(values)).all())


def missing_integer_labels(values: pd.Series) -> list[int]:
    """Return integer labels absent between the observed minimum and maximum."""
    unique_values = sorted(int(value) for value in values.unique())
    if not unique_values:
        return []
    observed = set(unique_values)
    return [value for value in range(unique_values[0], unique_values[-1] + 1) if value not in observed]


@dataclass
class Reporter:
    """Print structural status and retain failures for the final Step 5 result."""

    failures: list[str] = field(default_factory=list)

    def check(self, label: str, passed: bool, notes: str) -> None:
        status = "PASSED" if passed else "FAILED"
        print(f"  [{status}] {label}: {passed} ({notes})")
        if not passed:
            self.failures.append(f"{label}: {notes}")

    @staticmethod
    def info(label: str, value: Any, notes: str = "") -> None:
        suffix = f" ({notes})" if notes else ""
        print(f"  [INFORMATIONAL] {label}: {value}{suffix}")


def validate_metadata(metadata: pd.DataFrame, reporter: Reporter) -> bool:
    """Run all requested metadata alignment and type checks before aggregation."""
    print("\nMetadata validation:")
    columns_match = tuple(metadata.columns) == METADATA_COLUMNS
    reporter.check("metadata_columns_exactly_match_specification", columns_match, "Column order and names must match the extraction specification.")
    if not columns_match:
        return False

    reporter.check("spectrum_id_is_unique", metadata["spectrum_id"].is_unique, "Each spectrum must have one deterministic identifier.")
    reporter.check("source_row_is_unique", metadata["source_row"].is_unique, "Each stored source row must occur once.")
    source_sequential = is_integer_valued(metadata["source_row"]) and np.array_equal(
        metadata["source_row"].to_numpy(dtype=np.int64), np.arange(len(metadata))
    )
    reporter.check("source_row_is_sequential_0_to_N_minus_1", source_sequential, "source_row uses zero-based original row indices.")
    reporter.check("patient_id_has_no_missing_values", not metadata["patient_id"].isna().any(), "patient_id must be present for every observation.")
    reporter.check("analysis_day_has_no_missing_values", not metadata["analysis_day"].isna().any(), "analysis_day must be present for every observation.")
    timestamp_numeric = pd.api.types.is_numeric_dtype(metadata["timestamp_raw"])
    timestamp_finite = timestamp_numeric and bool(np.isfinite(metadata["timestamp_raw"].to_numpy(dtype=float)).all())
    reporter.check("timestamp_raw_has_no_missing_or_non_finite_values", not metadata["timestamp_raw"].isna().any() and timestamp_finite, "timestamp_raw must be complete and finite.")
    reporter.check("patient_id_is_integer_valued", is_integer_valued(metadata["patient_id"]), "patient_id must contain whole-number labels.")
    reporter.check("analysis_day_is_integer_valued", is_integer_valued(metadata["analysis_day"]), "analysis_day must contain whole-number labels; day 0 is valid.")
    reporter.check("timestamp_raw_is_numeric", timestamp_numeric, "timestamp_raw must be numeric before conversion.")
    return all((columns_match, timestamp_numeric, timestamp_finite, not reporter.failures))


def build_measurement_summary(metadata: pd.DataFrame) -> pd.DataFrame:
    """Create one retained row per patient_id + analysis_day group."""
    rows: list[dict[str, Any]] = []
    for (patient_id, analysis_day), group in metadata.groupby(["patient_id", "analysis_day"], sort=True):
        source_ordered = group.sort_values("source_row", kind="stable")
        timestamp_min = group["timestamp_raw"].min()
        timestamp_max = group["timestamp_raw"].max()
        datetime_min = group["timestamp_datetime"].min()
        datetime_max = group["timestamp_datetime"].max()
        rows.append({
            "patient_id": patient_id,
            "analysis_day": analysis_day,
            "spectra_count": len(group),
            "unique_timestamp_count": group["timestamp_raw"].nunique(),
            "repeated_timestamp_count": len(group) - group["timestamp_raw"].nunique(),
            "first_source_row": source_ordered["source_row"].iloc[0],
            "last_source_row": source_ordered["source_row"].iloc[-1],
            "first_spectrum_id": source_ordered["spectrum_id"].iloc[0],
            "last_spectrum_id": source_ordered["spectrum_id"].iloc[-1],
            "timestamp_raw_min": timestamp_min,
            "timestamp_raw_max": timestamp_max,
            "timestamp_datetime_min": format_timestamp(datetime_min),
            "timestamp_datetime_max": format_timestamp(datetime_max),
            "within_day_duration_minutes": (timestamp_max - timestamp_min) * 24 * 60,
            "glucose_min_mmol_L": group["glucose_mmol_L"].min(),
            "glucose_max_mmol_L": group["glucose_mmol_L"].max(),
            "glucose_mean_mmol_L": group["glucose_mmol_L"].mean(),
            "collection_depth_unique_count": group["collection_depth_um"].nunique(),
            "skin_thickness_unique_count": group["skin_thickness_um"].nunique(),
        })
    return pd.DataFrame(rows, columns=MEASUREMENT_COLUMNS).sort_values(
        ["patient_id", "analysis_day", "timestamp_raw_min"], kind="stable"
    ).reset_index(drop=True)


def temporal_statistics(metadata: pd.DataFrame) -> dict[int, dict[str, Any]]:
    """Calculate requested source-order and chronological-order checks per patient."""
    results: dict[int, dict[str, Any]] = {}
    for patient_id, group in metadata.groupby("patient_id", sort=True):
        source_ordered = group.sort_values("source_row", kind="stable")
        source_diffs = source_ordered["timestamp_raw"].diff().iloc[1:]
        time_ordered = group.sort_values("timestamp_raw", kind="stable")
        day_diffs = time_ordered["analysis_day"].diff().iloc[1:]
        gaps_days = time_ordered["timestamp_raw"].diff().iloc[1:]
        results[int(patient_id)] = {
            "timestamp_non_decreasing_in_source_order": bool((source_diffs >= 0).all()),
            "analysis_day_non_decreasing_in_time_order": bool((day_diffs >= 0).all()),
            "minimum_gap_minutes": gaps_days.min() * 24 * 60 if not gaps_days.empty else 0.0,
            "median_gap_minutes": gaps_days.median() * 24 * 60 if not gaps_days.empty else 0.0,
            "maximum_gap_minutes": gaps_days.max() * 24 * 60 if not gaps_days.empty else 0.0,
            "maximum_gap_days": gaps_days.max() if not gaps_days.empty else 0.0,
            "zero_length_gap_count": int((gaps_days == 0).sum()),
            "negative_gaps_in_source_order": int((source_diffs < 0).sum()),
            "duration_days": time_ordered["timestamp_raw"].iloc[-1] - time_ordered["timestamp_raw"].iloc[0],
        }
    return results


def calendar_consistency(metadata: pd.DataFrame) -> dict[int, dict[str, Any]]:
    """Describe patient-local relationships between analysis-day and calendar-date labels."""
    results: dict[int, dict[str, Any]] = {}
    for patient_id, group in metadata.groupby("patient_id", sort=True):
        patient_day_dates = group.groupby("analysis_day")["calendar_date"].nunique()
        patient_calendar_days = group.groupby("calendar_date")["analysis_day"].nunique()
        results[int(patient_id)] = {
            "analysis_day_maps_to_multiple_calendar_dates": bool((patient_day_dates > 1).any()),
            "calendar_date_maps_to_multiple_analysis_days": bool((patient_calendar_days > 1).any()),
            "patient_days_spanning_multiple_calendar_dates": int((patient_day_dates > 1).sum()),
            "calendar_dates_with_multiple_analysis_days": int((patient_calendar_days > 1).sum()),
        }
    return results


def build_patient_summary(
    metadata: pd.DataFrame,
    measurement_summary: pd.DataFrame,
    temporal: dict[int, dict[str, Any]],
    calendar: dict[int, dict[str, Any]],
) -> pd.DataFrame:
    """Create one retained row per patient using only derived Step 5 statistics."""
    rows: list[dict[str, Any]] = []
    for patient_id, group in metadata.groupby("patient_id", sort=True):
        patient_id_int = int(patient_id)
        patient_days = measurement_summary[measurement_summary["patient_id"] == patient_id]
        day_counts = patient_days["spectra_count"]
        missing_days = missing_integer_labels(group["analysis_day"])
        rows.append({
            "patient_id": patient_id,
            "spectra_count": len(group),
            "unique_analysis_days": group["analysis_day"].nunique(),
            "analysis_day_min": group["analysis_day"].min(),
            "analysis_day_max": group["analysis_day"].max(),
            "missing_day_label_count": len(missing_days),
            "spectra_per_day_min": day_counts.min(),
            "spectra_per_day_max": day_counts.max(),
            "spectra_per_day_mean": day_counts.mean(),
            "spectra_per_day_median": day_counts.median(),
            "unique_timestamp_count": group["timestamp_raw"].nunique(),
            "duplicate_timestamp_count": len(group) - group["timestamp_raw"].nunique(),
            "timestamp_raw_min": group["timestamp_raw"].min(),
            "timestamp_raw_max": group["timestamp_raw"].max(),
            "timestamp_datetime_min": format_timestamp(group["timestamp_datetime"].min()),
            "timestamp_datetime_max": format_timestamp(group["timestamp_datetime"].max()),
            "duration_days": temporal[patient_id_int]["duration_days"],
            "timestamp_non_decreasing_in_source_order": temporal[patient_id_int]["timestamp_non_decreasing_in_source_order"],
            "analysis_day_non_decreasing_in_time_order": temporal[patient_id_int]["analysis_day_non_decreasing_in_time_order"],
            "minimum_gap_minutes": temporal[patient_id_int]["minimum_gap_minutes"],
            "median_gap_minutes": temporal[patient_id_int]["median_gap_minutes"],
            "maximum_gap_days": temporal[patient_id_int]["maximum_gap_days"],
            "zero_length_gap_count": temporal[patient_id_int]["zero_length_gap_count"],
            "patient_days_spanning_multiple_calendar_dates": calendar[patient_id_int]["patient_days_spanning_multiple_calendar_dates"],
            "calendar_dates_with_multiple_analysis_days": calendar[patient_id_int]["calendar_dates_with_multiple_analysis_days"],
        })
    return pd.DataFrame(rows, columns=PATIENT_COLUMNS).sort_values("patient_id", kind="stable").reset_index(drop=True)


def print_patient_day_structure(measurement_summary: pd.DataFrame) -> None:
    """Print requested repeated-measurement findings as informational results."""
    counts = measurement_summary["spectra_count"]
    repeated_groups = measurement_summary[measurement_summary["repeated_timestamp_count"] > 0]
    timestamp_patient_counts = measurement_summary  # Name keeps the reporting code readable.
    del timestamp_patient_counts  # No separate aggregation is needed for this informational heading.
    print("\nPatient-day measurement statistics:")
    Reporter.info("patient_day_groups_with_more_than_one_spectrum", int((counts > 1).sum()))
    Reporter.info("patient_day_groups_with_exactly_one_spectrum", int((counts == 1).sum()))
    Reporter.info("minimum_spectra_per_patient_day", counts.min())
    Reporter.info("maximum_spectra_per_patient_day", counts.max())
    Reporter.info("median_spectra_per_patient_day", counts.median())
    Reporter.info("patient_day_groups_with_repeated_exact_timestamp_raw", len(repeated_groups))
    Reporter.info("total_duplicate_timestamp_occurrences_beyond_first", int(measurement_summary["repeated_timestamp_count"].sum()))
    Reporter.info("patient_day_groups_with_spectra_count_below_4", int((counts < 4).sum()), "Informational only; fewer than four sessions is not automatically invalid.")
    Reporter.info("patient_day_groups_with_spectra_count_equal_4", int((counts == 4).sum()), "Informational comparison with four sessions per day.")
    Reporter.info("patient_day_groups_with_spectra_count_above_4", int((counts > 4).sum()), "Informational only; more than four sessions is not automatically invalid.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of both Step 5 summary CSV files.")
    args = parser.parse_args()
    reporter = Reporter()

    try:
        project_root = locate_project_root(Path(__file__).resolve().parent)
        metadata_path = project_root / "01_raw_extracted" / "metadata.csv"
        audit_reference_path = project_root / "02_audit" / "dataset_summary.csv"
        patient_output_path = project_root / "02_audit" / "patient_summary.csv"
        measurement_output_path = project_root / "02_audit" / "measurement_summary.csv"

        print(f"Input metadata path: {metadata_path}")
        print(f"Input metadata exists: {metadata_path.is_file()}")
        print(f"Input metadata file size (bytes): {metadata_path.stat().st_size if metadata_path.is_file() else 'N/A'}")
        print(f"Existing audit reference path (not modified): {audit_reference_path}")
        if not metadata_path.is_file():
            raise FileNotFoundError("Required read-only input metadata.csv is missing.")
        existing_outputs = [path for path in (patient_output_path, measurement_output_path) if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 5 output(s). Re-run with --overwrite only if replacement is intended:\n- " + "\n- ".join(str(path) for path in existing_outputs))

        metadata = pd.read_csv(metadata_path, float_precision="round_trip")
        if not validate_metadata(metadata, reporter):
            raise ValueError("Metadata validation failed; no Step 5 output files were written.")

        origin = pd.Timestamp("2015-01-01")
        print("\nTimestamp conversion rule:")
        print("  timestamp_datetime = pandas.Timestamp('2015-01-01') + pandas.to_timedelta(timestamp_raw, unit='D')")
        print("  NumDate/timestamp_raw is preserved unchanged; timestamp_datetime is derived only in this audit script.")
        metadata = metadata.copy()
        metadata["timestamp_datetime"] = origin + pd.to_timedelta(metadata["timestamp_raw"], unit="D")
        if metadata["timestamp_datetime"].isna().any():
            raise ValueError("Timestamp conversion produced invalid dates; no Step 5 output files were written.")
        metadata["calendar_date"] = metadata["timestamp_datetime"].dt.date
        earliest = metadata["timestamp_datetime"].min()
        latest = metadata["timestamp_datetime"].max()
        print("\nOverall date range:")
        Reporter.info("earliest_derived_datetime", format_timestamp(earliest))
        Reporter.info("latest_derived_datetime", format_timestamp(latest))
        Reporter.info("total_study_time_span_days", (latest - earliest).total_seconds() / 86400, "Fractional days retained in the datetime conversion.")

        patient_counts = metadata.groupby("patient_id", sort=True).size()
        patient_ids = patient_counts.index.tolist()
        print("\nOverall patient distribution:")
        Reporter.info("total_number_of_spectra", len(metadata))
        Reporter.info("number_of_unique_patients", len(patient_counts))
        Reporter.info("sorted_patient_ids", patient_ids)
        Reporter.info("spectra_per_patient", patient_counts.to_dict())
        Reporter.info("minimum_spectra_per_patient", patient_counts.min())
        Reporter.info("maximum_spectra_per_patient", patient_counts.max())
        Reporter.info("mean_spectra_per_patient", patient_counts.mean())
        Reporter.info("median_spectra_per_patient", patient_counts.median())
        Reporter.info("standard_deviation_spectra_per_patient", patient_counts.std(ddof=0), "Population standard deviation across patients.")
        Reporter.info("spectra_per_patient_imbalance_ratio", patient_counts.max() / patient_counts.min(), "Descriptive maximum/minimum ratio; no balance threshold is applied.")

        global_missing_days = missing_integer_labels(metadata["analysis_day"])
        global_day_labels = sorted(int(value) for value in metadata["analysis_day"].unique())
        print("\nAnalysis-day statistics:")
        Reporter.info("minimum_analysis_day", min(global_day_labels))
        Reporter.info("maximum_analysis_day", max(global_day_labels))
        Reporter.info("number_of_unique_analysis_day_labels", len(global_day_labels))
        Reporter.info("sorted_global_analysis_day_labels", global_day_labels)
        Reporter.info("missing_integer_labels_between_global_minimum_and_maximum", global_missing_days, "INFORMATIONAL: analysis-day labels need not be continuous and day 0 is valid.")

        measurement_summary = build_measurement_summary(metadata)
        temporal = temporal_statistics(metadata)
        calendar = calendar_consistency(metadata)
        patient_summary = build_patient_summary(metadata, measurement_summary, temporal, calendar)

        print("\nPer-patient analysis-day structure:")
        for patient_id, group in metadata.groupby("patient_id", sort=True):
            day_counts = measurement_summary.loc[measurement_summary["patient_id"] == patient_id, "spectra_count"]
            observed_days = sorted(int(value) for value in group["analysis_day"].unique())
            Reporter.info(
                f"patient_{patient_id}",
                {
                    "spectra": len(group), "unique_days": len(observed_days), "day_min": observed_days[0],
                    "day_max": observed_days[-1], "observed_days": observed_days,
                    "missing_day_label_count": len(missing_integer_labels(group["analysis_day"])),
                    "spectra_per_day_min": int(day_counts.min()), "spectra_per_day_max": int(day_counts.max()),
                    "spectra_per_day_mean": float(day_counts.mean()), "spectra_per_day_median": float(day_counts.median()),
                },
                "INFORMATIONAL: missing labels are not assumed to be invalid.",
            )

        print_patient_day_structure(measurement_summary)
        timestamp_patient_counts = metadata.groupby("timestamp_raw")["patient_id"].nunique()
        same_patient_timestamp_counts = metadata.groupby(["patient_id", "timestamp_raw"]).size()
        print("\nRepeated timestamp findings:")
        Reporter.info("timestamps_shared_across_different_patients", int((timestamp_patient_counts > 1).sum()))
        Reporter.info("timestamps_shared_within_the_same_patient", int((same_patient_timestamp_counts > 1).sum()))

        print("\nTemporal ordering findings:")
        for patient_id in sorted(temporal):
            result = temporal[patient_id]
            Reporter.info(
                f"patient_{patient_id}",
                {
                    "timestamp_non_decreasing_in_source_order": result["timestamp_non_decreasing_in_source_order"],
                    "analysis_day_non_decreasing_in_time_order": result["analysis_day_non_decreasing_in_time_order"],
                    "minimum_gap_minutes": result["minimum_gap_minutes"],
                    "median_gap_minutes": result["median_gap_minutes"],
                    "maximum_gap_minutes": result["maximum_gap_minutes"],
                    "maximum_gap_days": result["maximum_gap_days"],
                    "zero_length_gap_count": result["zero_length_gap_count"],
                    "negative_gaps_in_source_row_order": result["negative_gaps_in_source_order"],
                    "patient_duration_days": result["duration_days"],
                },
                "INFORMATIONAL: large temporal gaps are not errors.",
            )

        print("\nCalendar-date consistency findings:")
        for patient_id in sorted(calendar):
            result = calendar[patient_id]
            Reporter.info(f"patient_{patient_id}", result, "INFORMATIONAL: analysis_day is not assumed to equal calendar date.")

        patient_output_path.parent.mkdir(parents=True, exist_ok=True)
        patient_summary.to_csv(patient_output_path, index=False)
        measurement_summary.to_csv(measurement_output_path, index=False)

        saved_patient = pd.read_csv(patient_output_path, float_precision="round_trip")
        saved_measurement = pd.read_csv(measurement_output_path, float_precision="round_trip")
        unique_patient_ids = np.sort(metadata["patient_id"].unique())
        expected_group_count = metadata.groupby(["patient_id", "analysis_day"]).ngroups
        round_trip_checks = {
            "patient_summary_row_count_equals_unique_patients": len(saved_patient) == len(unique_patient_ids),
            "each_patient_appears_exactly_once": saved_patient["patient_id"].is_unique,
            "measurement_summary_row_count_equals_unique_patient_day_groups": len(saved_measurement) == expected_group_count,
            "each_patient_id_analysis_day_pair_appears_exactly_once": not saved_measurement.duplicated(["patient_id", "analysis_day"]).any(),
            "measurement_summary_spectra_count_sum_equals_metadata_rows": saved_measurement["spectra_count"].sum() == len(metadata),
            "patient_summary_spectra_count_sum_equals_metadata_rows": saved_patient["spectra_count"].sum() == len(metadata),
            "patient_ids_match_metadata": np.array_equal(saved_patient["patient_id"].to_numpy(), unique_patient_ids),
            "patient_summary_has_all_required_columns": not set(PATIENT_COLUMNS).difference(saved_patient.columns),
            "measurement_summary_has_all_required_columns": not set(MEASUREMENT_COLUMNS).difference(saved_measurement.columns),
        }
        print("\nOutput files:")
        print(f"  patient_summary.csv path: {patient_output_path}")
        print(f"  patient_summary.csv shape: {saved_patient.shape}")
        print(f"  measurement_summary.csv path: {measurement_output_path}")
        print(f"  measurement_summary.csv shape: {saved_measurement.shape}")
        print("\nRound-trip output validation:")
        for label, passed in round_trip_checks.items():
            reporter.check(label, bool(passed), "Reloaded using pandas.read_csv(float_precision='round_trip').")

        if reporter.failures:
            print("\nWarnings or unresolved findings:")
            for failure in reporter.failures:
                print(f"  - {failure}")
            print("STEP 5 RESULT: REVIEW REQUIRED")
            return 1

        print("\nWarnings or unresolved findings: None")
        print("STEP 5 RESULT: PASSED WITH NO STRUCTURAL FAILURES")
        return 0

    except (FileNotFoundError, FileExistsError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
