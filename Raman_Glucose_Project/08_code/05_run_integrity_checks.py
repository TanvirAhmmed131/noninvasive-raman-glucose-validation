"""Step 4: read-only basic integrity audit for the extracted Raman dataset."""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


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
INTEGER_METADATA_COLUMNS = (
    "source_row",
    "patient_id",
    "analysis_day",
    "collection_depth_um",
    "skin_thickness_um",
)


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing 01_raw_extracted."""
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir():
            return candidate
    raise FileNotFoundError(
        "Could not locate the project root: no ancestor contains 01_raw_extracted/."
    )


def display_value(value: Any) -> str:
    """Serialize audit values without losing numerical precision in the CSV."""
    if isinstance(value, (np.bool_, bool)):
        return str(bool(value))
    if isinstance(value, (np.integer, int)):
        return str(int(value))
    if isinstance(value, (np.floating, float)):
        return format(float(value), ".17g")
    if isinstance(value, tuple):
        return str(value)
    return str(value)


@dataclass
class AuditReporter:
    """Collect and print auditable PASSED, FAILED, and INFORMATIONAL results."""

    entries: list[dict[str, str]] = field(default_factory=list)
    failed_messages: list[str] = field(default_factory=list)

    def add(
        self,
        category: str,
        metric: str,
        value: Any,
        status: str,
        notes: str,
    ) -> None:
        if status not in {"PASSED", "FAILED", "INFORMATIONAL"}:
            raise ValueError(f"Invalid audit status: {status}")
        self.entries.append(
            {
                "category": category,
                "metric": metric,
                "value": display_value(value),
                "status": status,
                "notes": notes,
            }
        )
        if status == "FAILED":
            self.failed_messages.append(f"{category}.{metric}: {notes}")

    def structural_check(
        self, category: str, metric: str, passed: bool, notes: str
    ) -> None:
        self.add(category, metric, passed, "PASSED" if passed else "FAILED", notes)

    def print_category(self, category: str, title: str) -> None:
        print(f"\n{title}:")
        for entry in self.entries:
            if entry["category"] == category:
                print(
                    f"  [{entry['status']}] {entry['metric']}: "
                    f"{entry['value']} ({entry['notes']})"
                )


def input_paths(project_root: Path) -> tuple[Path, Path, Path]:
    """Return the immutable Step 3 input file paths."""
    input_dir = project_root / "01_raw_extracted"
    return (
        input_dir / "spectra.npy",
        input_dir / "raman_axis.npy",
        input_dir / "metadata.csv",
    )


def axis_duplicate_count(axis: np.ndarray) -> int:
    """Count duplicate values exactly, including repeat non-finite values."""
    return int(pd.Series(axis).duplicated().sum())


def normalized_row_digest(row: np.ndarray) -> bytes:
    """Hash a raw row while treating +0.0 and -0.0 as NumPy-equal values."""
    contiguous = np.ascontiguousarray(row)
    if np.issubdtype(contiguous.dtype, np.floating) and np.any(contiguous == 0):
        contiguous = contiguous.copy()
        contiguous[contiguous == 0] = 0.0
    return hashlib.sha256(contiguous.tobytes()).digest()


def exact_duplicate_counts(spectra: np.ndarray) -> tuple[int, int, int]:
    """Find duplicate raw rows using hash candidates confirmed by NumPy equality."""
    candidates: dict[bytes, list[list[int]]] = {}
    for index in range(spectra.shape[0]):
        row = spectra[index]
        digest = normalized_row_digest(row)
        groups = candidates.setdefault(digest, [])
        for group in groups:
            if np.array_equal(row, spectra[group[0]]):
                group.append(index)
                break
        else:
            groups.append([index])

    duplicate_groups = [group for groups in candidates.values() for group in groups if len(group) > 1]
    return (
        len(duplicate_groups),
        sum(len(group) for group in duplicate_groups),
        sum(len(group) - 1 for group in duplicate_groups),
    )


def finite_row_constant_counts(spectra: np.ndarray) -> tuple[int, int]:
    """Return zero-variance count and rows lacking finite values.

    A zero-variance/constant row has at least one finite value and all its finite
    values are exactly identical. Non-finite values are intentionally excluded
    from the comparison and reported separately by the caller.
    """
    constant_count = 0
    no_finite_count = 0
    for row in spectra:
        finite_values = row[np.isfinite(row)]
        if finite_values.size == 0:
            no_finite_count += 1
        elif np.all(finite_values == finite_values[0]):
            constant_count += 1
    return constant_count, no_finite_count


def is_integer_valued(series: pd.Series) -> bool:
    """Return False for missing/non-numeric values and True only for whole numbers."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.isna().any() or not np.isfinite(numeric.to_numpy(dtype=float)).all():
        return False
    values = numeric.to_numpy(dtype=float)
    return bool(np.equal(values, np.floor(values)).all())


def inspect_spectra(spectra: np.ndarray, reporter: AuditReporter) -> None:
    """Record requested raw spectral integrity metrics without transformation."""
    finite = np.isfinite(spectra)
    nan_mask = np.isnan(spectra)
    positive_inf_mask = np.isposinf(spectra)
    negative_inf_mask = np.isneginf(spectra)
    inf_mask = np.isinf(spectra)
    finite_values = spectra[finite]
    zero_variance_count, no_finite_count = finite_row_constant_counts(spectra)
    duplicate_groups, duplicate_spectra, duplicate_copies = exact_duplicate_counts(spectra)

    reporter.add("spectra_integrity", "total_spectral_values", spectra.size, "INFORMATIONAL", "All raw intensity cells.")
    reporter.add("spectra_integrity", "nan_count", int(nan_mask.sum()), "INFORMATIONAL", "NaN values are counted explicitly.")
    reporter.add("spectra_integrity", "positive_inf_count", int(positive_inf_mask.sum()), "INFORMATIONAL", "Positive infinity values are counted explicitly.")
    reporter.add("spectra_integrity", "negative_inf_count", int(negative_inf_mask.sum()), "INFORMATIONAL", "Negative infinity values are counted explicitly.")
    reporter.add("spectra_integrity", "total_non_finite_count", int((~finite).sum()), "INFORMATIONAL", "NaN and both signs of infinity.")
    reporter.add("spectra_integrity", "spectra_with_at_least_one_nan", int(nan_mask.any(axis=1).sum()), "INFORMATIONAL", "Rows containing one or more NaN values.")
    reporter.add("spectra_integrity", "spectra_with_at_least_one_inf", int(inf_mask.any(axis=1).sum()), "INFORMATIONAL", "Rows containing one or more positive or negative infinity values.")
    reporter.add("spectra_integrity", "all_zero_spectra", int(np.all(spectra == 0, axis=1).sum()), "INFORMATIONAL", "A row is all-zero only when every raw intensity equals exactly 0.")
    reporter.add("spectra_integrity", "zero_variance_spectra", zero_variance_count, "INFORMATIONAL", "All finite intensity values in a row are exactly identical; rows without finite values are excluded.")
    reporter.add("spectra_integrity", "constant_spectra", zero_variance_count, "INFORMATIONAL", "Equivalent to zero-variance spectra in this audit: all finite values are identical.")
    reporter.add("spectra_integrity", "spectra_without_finite_values", no_finite_count, "INFORMATIONAL", "Explicitly excluded from finite minimum/maximum and constant-row calculations.")
    reporter.add("spectra_integrity", "global_minimum_finite_intensity", np.min(finite_values) if finite_values.size else "N/A", "INFORMATIONAL", "Minimum calculated over finite raw intensities only.")
    reporter.add("spectra_integrity", "global_maximum_finite_intensity", np.max(finite_values) if finite_values.size else "N/A", "INFORMATIONAL", "Maximum calculated over finite raw intensities only.")
    reporter.add("spectra_integrity", "exact_duplicate_spectrum_groups", duplicate_groups, "INFORMATIONAL", "Complete raw rows are hash-candidates and each candidate is confirmed by exact NumPy equality.")
    reporter.add("spectra_integrity", "spectra_in_exact_duplicate_groups", duplicate_spectra, "INFORMATIONAL", "Number of spectra belonging to duplicate groups, including first occurrences.")
    reporter.add("spectra_integrity", "duplicate_copies_beyond_first", duplicate_copies, "INFORMATIONAL", "Sum of duplicate-group sizes minus one; no duplicates are removed.")


def inspect_metadata(metadata: pd.DataFrame, n_spectra: int, reporter: AuditReporter) -> None:
    """Record field-level metadata diagnostics and requested structural checks."""
    for column in metadata.columns:
        series = metadata[column]
        prefix = f"{column}_"
        reporter.add("metadata_integrity", f"{prefix}dtype", series.dtype, "INFORMATIONAL", "Pandas dtype after round-trip CSV read.")
        reporter.add("metadata_integrity", f"{prefix}missing_value_count", int(series.isna().sum()), "INFORMATIONAL", "Pandas-recognized missing values.")
        reporter.add("metadata_integrity", f"{prefix}non_missing_count", int(series.notna().sum()), "INFORMATIONAL", "Pandas-recognized non-missing values.")
        reporter.add("metadata_integrity", f"{prefix}unique_value_count", int(series.nunique(dropna=True)), "INFORMATIONAL", "Unique non-missing values.")
        if pd.api.types.is_numeric_dtype(series):
            reporter.add("metadata_integrity", f"{prefix}minimum", series.min(skipna=True), "INFORMATIONAL", "Minimum non-missing numeric value.")
            reporter.add("metadata_integrity", f"{prefix}maximum", series.max(skipna=True), "INFORMATIONAL", "Maximum non-missing numeric value.")

    spectrum_ids = metadata["spectrum_id"] if "spectrum_id" in metadata else pd.Series(dtype="object")
    source_rows = metadata["source_row"] if "source_row" in metadata else pd.Series(dtype="object")
    reporter.structural_check("metadata_integrity", "spectrum_id_has_no_missing_values", not spectrum_ids.isna().any(), "Every spectrum_id must be present.")
    reporter.structural_check("metadata_integrity", "spectrum_id_values_are_unique", spectrum_ids.is_unique, "spectrum_id must uniquely identify a spectrum.")
    spectrum_id_format = bool(spectrum_ids.astype("string").str.fullmatch(r"S\d{6}").fillna(False).all())
    reporter.structural_check("metadata_integrity", "spectrum_id_format_is_S_plus_six_digits", spectrum_id_format, "Required exact format: S followed by six digits.")
    reporter.structural_check("metadata_integrity", "first_spectrum_id_is_S000001", len(spectrum_ids) > 0 and spectrum_ids.iloc[0] == "S000001", "First row must retain the deterministic first identifier.")
    reporter.structural_check("metadata_integrity", "last_spectrum_id_is_S004341", len(spectrum_ids) > 0 and spectrum_ids.iloc[-1] == "S004341", "Last row must retain the deterministic last identifier.")
    reporter.structural_check("metadata_integrity", "source_row_has_no_missing_values", not source_rows.isna().any(), "Every zero-based source row must be present.")
    reporter.structural_check("metadata_integrity", "source_row_values_are_unique", source_rows.is_unique, "Each source_row must occur exactly once.")
    reporter.structural_check("metadata_integrity", "source_row_is_integer_valued", is_integer_valued(source_rows), "source_row must contain whole-number source indices.")
    sequential_rows = False
    if is_integer_valued(source_rows) and len(source_rows) == n_spectra:
        sequential_rows = np.array_equal(source_rows.to_numpy(dtype=np.int64), np.arange(n_spectra))
    reporter.structural_check("metadata_integrity", "source_row_is_sequential_0_to_N_minus_1", sequential_rows, "source_row is zero-based and must equal 0, 1, ..., N-1 in row order.")

    for column in INTEGER_METADATA_COLUMNS[1:]:
        series = metadata[column] if column in metadata else pd.Series(dtype="object")
        reporter.structural_check("metadata_integrity", f"{column}_is_integer_valued", is_integer_valued(series), f"{column} must contain whole-number values.")
    for column in ("glucose_mmol_L", "timestamp_raw"):
        series = metadata[column] if column in metadata else pd.Series(dtype="object")
        reporter.structural_check("metadata_integrity", f"{column}_is_numeric", pd.api.types.is_numeric_dtype(series), f"{column} must be read as a numeric pandas column.")

    exact_duplicate_rows = int(metadata.duplicated(keep="first").sum())
    description_columns = [column for column in metadata.columns if column not in {"spectrum_id", "source_row"}]
    duplicate_description_rows = int(metadata.duplicated(subset=description_columns, keep="first").sum()) if description_columns else 0
    reporter.add("metadata_integrity", "exact_duplicate_metadata_rows", exact_duplicate_rows, "INFORMATIONAL", "Exact duplicate copies across all metadata columns; no rows are removed.")
    reporter.add("metadata_integrity", "duplicate_measurement_description_rows", duplicate_description_rows, "INFORMATIONAL", "Duplicate copies after excluding spectrum_id and source_row; repeated measurements may be legitimate.")


def inspect_axis(axis: np.ndarray, reporter: AuditReporter) -> None:
    """Record Raman-axis values, monotonicity, duplicate, and spacing checks."""
    finite = np.isfinite(axis)
    finite_axis = axis[finite]
    differences = np.diff(axis)
    finite_differences = differences[np.isfinite(differences)]
    has_complete_finite_axis = bool(finite.all())
    strictly_increasing = has_complete_finite_axis and bool(np.all(differences > 0))
    if finite_differences.size:
        median_spacing = np.median(finite_differences)
        uniform_spacing = has_complete_finite_axis and bool(
            np.allclose(differences, median_spacing, rtol=1e-10, atol=1e-10)
        )
        maximum_deviation = np.max(np.abs(finite_differences - median_spacing))
    else:
        median_spacing = "N/A"
        uniform_spacing = False
        maximum_deviation = "N/A"

    reporter.add("raman_axis", "axis_length", axis.size, "INFORMATIONAL", "Number of raw Raman-shift values.")
    reporter.add("raman_axis", "minimum_raman_shift", np.min(finite_axis) if finite_axis.size else "N/A", "INFORMATIONAL", "Minimum finite raw Raman shift.")
    reporter.add("raman_axis", "maximum_raman_shift", np.max(finite_axis) if finite_axis.size else "N/A", "INFORMATIONAL", "Maximum finite raw Raman shift.")
    reporter.add("raman_axis", "nan_count", int(np.isnan(axis).sum()), "INFORMATIONAL", "NaN axis values are counted explicitly.")
    reporter.add("raman_axis", "inf_count", int(np.isinf(axis).sum()), "INFORMATIONAL", "Positive and negative infinity axis values are counted explicitly.")
    reporter.add("raman_axis", "duplicate_axis_value_count", axis_duplicate_count(axis), "INFORMATIONAL", "Exact duplicate copies among raw axis values; no rounding is applied.")
    reporter.structural_check("raman_axis", "values_are_strictly_increasing", strictly_increasing, "Every finite adjacent raw difference must be greater than 0, with no non-finite axis values.")
    reporter.add("raman_axis", "minimum_adjacent_spacing", np.min(finite_differences) if finite_differences.size else "N/A", "INFORMATIONAL", "Minimum finite value of np.diff(raman_axis), with no rounding.")
    reporter.add("raman_axis", "maximum_adjacent_spacing", np.max(finite_differences) if finite_differences.size else "N/A", "INFORMATIONAL", "Maximum finite value of np.diff(raman_axis), with no rounding.")
    reporter.add("raman_axis", "mean_adjacent_spacing", np.mean(finite_differences) if finite_differences.size else "N/A", "INFORMATIONAL", "Mean finite value of np.diff(raman_axis), with no rounding.")
    reporter.add("raman_axis", "median_adjacent_spacing", median_spacing, "INFORMATIONAL", "Median finite value of np.diff(raman_axis), with no rounding.")
    reporter.add("raman_axis", "standard_deviation_adjacent_spacing", np.std(finite_differences) if finite_differences.size else "N/A", "INFORMATIONAL", "Population standard deviation of finite adjacent spacings, with no rounding.")
    reporter.add("raman_axis", "maximum_absolute_deviation_from_median_spacing", maximum_deviation, "INFORMATIONAL", "Maximum absolute finite spacing deviation from the unrounded median spacing.")
    reporter.structural_check("raman_axis", "spacing_is_uniform", uniform_spacing, "np.allclose(np.diff(raman_axis), np.median(np.diff(raman_axis)), rtol=1e-10, atol=1e-10); no rounding is applied.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of dataset_summary.csv.")
    args = parser.parse_args()
    reporter = AuditReporter()

    try:
        project_root = locate_project_root(Path(__file__).resolve().parent)
        spectra_path, axis_path, metadata_path = input_paths(project_root)
        summary_path = project_root / "02_audit" / "dataset_summary.csv"
        input_file_paths = (spectra_path, axis_path, metadata_path)

        print("Input files:")
        for path in input_file_paths:
            exists = path.is_file()
            reporter.structural_check("file", f"{path.name}_exists", exists, "Required read-only input file exists.")
            print(f"  {path}")
            print(f"    Exists: {exists}")
            print(f"    File size (bytes): {path.stat().st_size if exists else 'N/A'}")
        if not all(path.is_file() for path in input_file_paths):
            raise FileNotFoundError("One or more required input files are missing; no audit summary was created.")
        if summary_path.exists() and not args.overwrite:
            raise FileExistsError(
                "Refusing to overwrite existing dataset_summary.csv. Re-run with "
                f"--overwrite only if replacement is intended: {summary_path}"
            )

        spectra = np.load(spectra_path, mmap_mode="r", allow_pickle=False)
        raman_axis = np.load(axis_path, mmap_mode="r", allow_pickle=False)
        metadata = pd.read_csv(metadata_path, float_precision="round_trip")

        spectra_is_numeric = isinstance(spectra, np.ndarray) and np.issubdtype(spectra.dtype, np.number)
        axis_is_numeric = isinstance(raman_axis, np.ndarray) and np.issubdtype(raman_axis.dtype, np.number)
        metadata_is_dataframe = isinstance(metadata, pd.DataFrame)
        reporter.structural_check("dimension", "spectra_is_numpy_numeric_array", spectra_is_numeric, "Loaded safely with NumPy read-only memory mapping.")
        reporter.structural_check("dimension", "spectra_is_two_dimensional", spectra.ndim == 2, "Expected spectra-by-Raman-variable matrix.")
        reporter.structural_check("dimension", "raman_axis_is_numpy_numeric_array", axis_is_numeric, "Loaded safely with NumPy read-only memory mapping.")
        reporter.structural_check("dimension", "raman_axis_is_one_dimensional", raman_axis.ndim == 1, "Expected one-dimensional Raman-shift vector.")
        reporter.structural_check("dimension", "metadata_is_pandas_dataframe", metadata_is_dataframe, "Loaded with pandas.read_csv(float_precision='round_trip').")
        metadata_matches_spectra = spectra.ndim == 2 and len(metadata) == spectra.shape[0]
        axis_matches_spectra = spectra.ndim == 2 and raman_axis.ndim == 1 and raman_axis.size == spectra.shape[1]
        reporter.structural_check("dimension", "metadata_row_count_equals_spectra_rows", metadata_matches_spectra, "One metadata row is required for each spectrum.")
        reporter.structural_check("dimension", "raman_axis_length_equals_spectra_columns", axis_matches_spectra, "One Raman-axis value is required for each spectral column.")
        reporter.structural_check("dimension", "metadata_columns_exactly_match_specification", tuple(metadata.columns) == METADATA_COLUMNS, "Required ordered metadata columns are used.")
        reporter.add("dimension", "spectra_shape", spectra.shape, "INFORMATIONAL", "Raw NumPy array shape.")
        reporter.add("dimension", "spectra_dtype", spectra.dtype, "INFORMATIONAL", "Raw NumPy dtype.")
        reporter.add("dimension", "raman_axis_shape", raman_axis.shape, "INFORMATIONAL", "Raw NumPy array shape.")
        reporter.add("dimension", "raman_axis_dtype", raman_axis.dtype, "INFORMATIONAL", "Raw NumPy dtype.")
        reporter.add("dimension", "metadata_shape", metadata.shape, "INFORMATIONAL", "Pandas DataFrame shape.")
        reporter.add("dimension", "metadata_dtypes", metadata.dtypes.to_dict(), "INFORMATIONAL", "Pandas dtypes by metadata column.")

        reporter.print_category("dimension", "Dimension results")
        if not (spectra_is_numeric and axis_is_numeric and spectra.ndim == 2 and raman_axis.ndim == 1):
            raise ValueError("Abnormal array type or dimensions prevent integrity calculations.")
        if tuple(metadata.columns) != METADATA_COLUMNS:
            raise ValueError("Unexpected metadata columns prevent required metadata checks.")

        inspect_spectra(spectra, reporter)
        inspect_metadata(metadata, spectra.shape[0], reporter)
        inspect_axis(raman_axis, reporter)
        reporter.print_category("spectra_integrity", "Spectral integrity results")
        reporter.print_category("metadata_integrity", "Metadata integrity results")
        reporter.print_category("raman_axis", "Raman-axis results")

        duplicate_entries = [entry for entry in reporter.entries if entry["metric"] in {"exact_duplicate_spectrum_groups", "spectra_in_exact_duplicate_groups", "duplicate_copies_beyond_first"}]
        print("\nExact duplicate summary:")
        for entry in duplicate_entries:
            print(f"  {entry['metric']}: {entry['value']}")

        summary_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(reporter.entries, columns=("category", "metric", "value", "status", "notes")).to_csv(summary_path, index=False)
        summary_shape = pd.read_csv(summary_path, float_precision="round_trip").shape
        print(f"\ndataset_summary.csv path: {summary_path}")
        print(f"dataset_summary.csv shape: {summary_shape}")

        status_counts = pd.Series([entry["status"] for entry in reporter.entries]).value_counts()
        print(f"Number of PASSED checks: {int(status_counts.get('PASSED', 0))}")
        print(f"Number of FAILED checks: {int(status_counts.get('FAILED', 0))}")
        print(f"Number of INFORMATIONAL entries: {int(status_counts.get('INFORMATIONAL', 0))}")
        if reporter.failed_messages:
            print("Warnings or unresolved findings:")
            for message in reporter.failed_messages:
                print(f"  - {message}")
            print("STEP 4 RESULT: REVIEW REQUIRED")
            return 1

        print("Warnings or unresolved findings: None")
        print("STEP 4 RESULT: PASSED WITH NO FAILED STRUCTURAL CHECKS")
        return 0

    except (FileNotFoundError, FileExistsError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
