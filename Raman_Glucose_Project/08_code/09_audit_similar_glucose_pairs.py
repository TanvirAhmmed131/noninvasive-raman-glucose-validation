"""Step 8: audit same-patient, across-day raw spectra at similar glucose values."""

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
PAIR_COLUMNS = (
    "pair_id", "patient_id", "spectrum_id_A", "spectrum_id_B", "source_row_A",
    "source_row_B", "day_A", "day_B", "timestamp_raw_A", "timestamp_raw_B",
    "absolute_time_difference_days", "glucose_A_mmol_L", "glucose_B_mmol_L",
    "absolute_delta_glucose_mmol_L", "collection_depth_A_um", "collection_depth_B_um",
    "skin_thickness_A_um", "skin_thickness_B_um", "spectral_correlation", "raw_RMSE",
    "pair_mean_raw_intensity", "normalized_RMSE_percent", "glucose_threshold_mmol_L",
)
PATIENT_SUMMARY_COLUMNS = (
    "patient_id", "spectra_count", "unique_analysis_days", "qualifying_pair_count",
    "minimum_absolute_delta_glucose_mmol_L", "median_absolute_delta_glucose_mmol_L",
    "maximum_absolute_delta_glucose_mmol_L", "minimum_time_difference_days",
    "median_time_difference_days", "maximum_time_difference_days",
    "minimum_spectral_correlation", "median_spectral_correlation",
    "mean_spectral_correlation", "maximum_spectral_correlation", "minimum_raw_RMSE",
    "median_raw_RMSE", "mean_raw_RMSE", "maximum_raw_RMSE",
    "minimum_normalized_RMSE_percent", "median_normalized_RMSE_percent",
    "mean_normalized_RMSE_percent", "maximum_normalized_RMSE_percent",
    "glucose_threshold_mmol_L",
)
PAIR_SORT_COLUMNS = (
    "patient_id", "day_A", "day_B", "timestamp_raw_A", "timestamp_raw_B",
    "source_row_A", "source_row_B",
)
METRIC_COLUMNS = (
    "absolute_delta_glucose_mmol_L", "absolute_time_difference_days",
    "spectral_correlation", "raw_RMSE", "normalized_RMSE_percent",
)


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable raw extraction directory."""
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate project root containing 01_raw_extracted/.")


def source_row_is_sequential(series: pd.Series) -> bool:
    """Check for finite whole-number indices in exact zero-based row order."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.isna().any():
        return False
    values = numeric.to_numpy(dtype=float)
    return bool(
        np.isfinite(values).all()
        and np.equal(values, np.floor(values)).all()
        and np.array_equal(values.astype(np.int64), np.arange(len(values)))
    )


@dataclass
class Reporter:
    """Print checks and retain actual structural or metric validation failures."""

    failures: list[str] = field(default_factory=list)

    def check(self, label: str, passed: bool, notes: str = "", structural: bool = True) -> None:
        print(f"  {label}: {passed}" + (f" ({notes})" if notes else ""))
        if not passed and structural:
            self.failures.append(f"{label}: {notes}".rstrip(": "))


def calculate_raw_metrics(
    spectrum_a: np.ndarray, spectrum_b: np.ndarray
) -> tuple[float, float, float, float, bool, bool]:
    """Calculate direct Pearson correlation and raw-intensity RMSE metrics.

    The normalized RMSE denominator is the pair's average raw signal level; the
    spectra themselves are never normalized, transformed, or modified.
    """
    variance_a = np.var(spectrum_a)
    variance_b = np.var(spectrum_b)
    zero_variance = bool(variance_a == 0 or variance_b == 0)
    correlation = np.nan if zero_variance else float(np.corrcoef(spectrum_a, spectrum_b)[0, 1])
    raw_rmse = float(np.sqrt(np.mean((spectrum_a - spectrum_b) ** 2)))
    pair_mean = float(0.5 * (np.mean(spectrum_a) + np.mean(spectrum_b)))
    invalid_denominator = not np.isfinite(pair_mean) or pair_mean <= 0
    normalized_rmse = np.nan if invalid_denominator else float(100 * raw_rmse / pair_mean)
    return correlation, raw_rmse, pair_mean, normalized_rmse, zero_variance, invalid_denominator


def generate_pairs(
    metadata: pd.DataFrame, spectra: np.ndarray, threshold: float
) -> tuple[pd.DataFrame, int, int, list[str], list[str]]:
    """Enumerate deterministic, unique same-patient pairs and calculate raw metrics."""
    rows: list[dict[str, Any]] = []
    total_same_patient_candidates = 0
    different_day_candidates = 0
    zero_variance_pair_keys: list[str] = []
    invalid_denominator_pair_keys: list[str] = []

    for patient_id, patient_group in metadata.groupby("patient_id", sort=True):
        group = patient_group.sort_values("source_row", kind="stable").reset_index(drop=True)
        count = len(group)
        indices_a, indices_b = np.triu_indices(count, k=1)
        total_same_patient_candidates += len(indices_a)
        different_days = (
            group.loc[indices_a, "analysis_day"].to_numpy()
            != group.loc[indices_b, "analysis_day"].to_numpy()
        )
        different_day_candidates += int(different_days.sum())
        glucose_differences = np.abs(
            group.loc[indices_a, "glucose_mmol_L"].to_numpy(dtype=float)
            - group.loc[indices_b, "glucose_mmol_L"].to_numpy(dtype=float)
        )
        eligible = different_days & (glucose_differences <= threshold)

        for local_a, local_b in zip(indices_a[eligible], indices_b[eligible]):
            row_a = group.iloc[local_a]
            row_b = group.iloc[local_b]
            source_a = int(row_a["source_row"])
            source_b = int(row_b["source_row"])
            correlation, raw_rmse, pair_mean, normalized_rmse, zero_variance, invalid_denominator = calculate_raw_metrics(
                spectra[source_a], spectra[source_b]
            )
            pair_key = f"{row_a['spectrum_id']}|{row_b['spectrum_id']}"
            if zero_variance:
                zero_variance_pair_keys.append(pair_key)
            if invalid_denominator:
                invalid_denominator_pair_keys.append(pair_key)
            rows.append({
                "patient_id": patient_id,
                "spectrum_id_A": row_a["spectrum_id"],
                "spectrum_id_B": row_b["spectrum_id"],
                "source_row_A": source_a,
                "source_row_B": source_b,
                "day_A": row_a["analysis_day"],
                "day_B": row_b["analysis_day"],
                "timestamp_raw_A": row_a["timestamp_raw"],
                "timestamp_raw_B": row_b["timestamp_raw"],
                "absolute_time_difference_days": abs(row_b["timestamp_raw"] - row_a["timestamp_raw"]),
                "glucose_A_mmol_L": row_a["glucose_mmol_L"],
                "glucose_B_mmol_L": row_b["glucose_mmol_L"],
                "absolute_delta_glucose_mmol_L": abs(row_b["glucose_mmol_L"] - row_a["glucose_mmol_L"]),
                "collection_depth_A_um": row_a["collection_depth_um"],
                "collection_depth_B_um": row_b["collection_depth_um"],
                "skin_thickness_A_um": row_a["skin_thickness_um"],
                "skin_thickness_B_um": row_b["skin_thickness_um"],
                "spectral_correlation": correlation,
                "raw_RMSE": raw_rmse,
                "pair_mean_raw_intensity": pair_mean,
                "normalized_RMSE_percent": normalized_rmse,
                "glucose_threshold_mmol_L": threshold,
            })

    pairs = pd.DataFrame(rows, columns=PAIR_COLUMNS[1:])
    if not pairs.empty:
        pairs = pairs.sort_values(list(PAIR_SORT_COLUMNS), kind="stable").reset_index(drop=True)
    pairs.insert(0, "pair_id", [f"P{index:06d}" for index in range(1, len(pairs) + 1)])
    return pairs.loc[:, PAIR_COLUMNS], total_same_patient_candidates, different_day_candidates, zero_variance_pair_keys, invalid_denominator_pair_keys


def metric_summary(series: pd.Series) -> dict[str, Any]:
    """Return requested unrounded descriptive statistics, excluding explicit NaNs."""
    valid = series.dropna()
    if valid.empty:
        return {key: np.nan for key in ("count", "minimum", "maximum", "mean", "median", "standard_deviation", "p05", "p25", "p75", "p95")} | {"count": 0}
    quantiles = valid.quantile([0.05, 0.25, 0.75, 0.95])
    return {
        "count": int(valid.count()), "minimum": valid.min(), "maximum": valid.max(),
        "mean": valid.mean(), "median": valid.median(), "standard_deviation": valid.std(),
        "p05": quantiles.loc[0.05], "p25": quantiles.loc[0.25],
        "p75": quantiles.loc[0.75], "p95": quantiles.loc[0.95],
    }


def build_patient_summary(
    metadata: pd.DataFrame, pairs: pd.DataFrame, threshold: float
) -> pd.DataFrame:
    """Create one summary row for every patient, including patients with zero pairs."""
    rows: list[dict[str, Any]] = []
    for patient_id, patient_metadata in metadata.groupby("patient_id", sort=True):
        patient_pairs = pairs[pairs["patient_id"] == patient_id]

        def aggregate(column: str, statistic: str) -> float:
            if patient_pairs.empty:
                return np.nan
            return float(getattr(patient_pairs[column], statistic)())

        rows.append({
            "patient_id": patient_id,
            "spectra_count": len(patient_metadata),
            "unique_analysis_days": patient_metadata["analysis_day"].nunique(),
            "qualifying_pair_count": len(patient_pairs),
            "minimum_absolute_delta_glucose_mmol_L": aggregate("absolute_delta_glucose_mmol_L", "min"),
            "median_absolute_delta_glucose_mmol_L": aggregate("absolute_delta_glucose_mmol_L", "median"),
            "maximum_absolute_delta_glucose_mmol_L": aggregate("absolute_delta_glucose_mmol_L", "max"),
            "minimum_time_difference_days": aggregate("absolute_time_difference_days", "min"),
            "median_time_difference_days": aggregate("absolute_time_difference_days", "median"),
            "maximum_time_difference_days": aggregate("absolute_time_difference_days", "max"),
            "minimum_spectral_correlation": aggregate("spectral_correlation", "min"),
            "median_spectral_correlation": aggregate("spectral_correlation", "median"),
            "mean_spectral_correlation": aggregate("spectral_correlation", "mean"),
            "maximum_spectral_correlation": aggregate("spectral_correlation", "max"),
            "minimum_raw_RMSE": aggregate("raw_RMSE", "min"),
            "median_raw_RMSE": aggregate("raw_RMSE", "median"),
            "mean_raw_RMSE": aggregate("raw_RMSE", "mean"),
            "maximum_raw_RMSE": aggregate("raw_RMSE", "max"),
            "minimum_normalized_RMSE_percent": aggregate("normalized_RMSE_percent", "min"),
            "median_normalized_RMSE_percent": aggregate("normalized_RMSE_percent", "median"),
            "mean_normalized_RMSE_percent": aggregate("normalized_RMSE_percent", "mean"),
            "maximum_normalized_RMSE_percent": aggregate("normalized_RMSE_percent", "max"),
            "glucose_threshold_mmol_L": threshold,
        })
    return pd.DataFrame(rows, columns=PATIENT_SUMMARY_COLUMNS).sort_values("patient_id", kind="stable").reset_index(drop=True)


def recompute_saved_pair(row: pd.Series, spectra: np.ndarray) -> bool:
    """Recompute all saved spectral metrics for one round-trip validation row."""
    correlation, raw_rmse, pair_mean, normalized_rmse, _, _ = calculate_raw_metrics(
        spectra[int(row["source_row_A"])], spectra[int(row["source_row_B"])]
    )
    calculated = np.array([correlation, raw_rmse, pair_mean, normalized_rmse], dtype=float)
    saved = row[["spectral_correlation", "raw_RMSE", "pair_mean_raw_intensity", "normalized_RMSE_percent"]].to_numpy(dtype=float)
    return bool(np.allclose(saved, calculated, rtol=1e-12, atol=1e-12, equal_nan=True))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--glucose-threshold", type=float, default=0.1, help="PROVISIONAL absolute glucose-difference threshold in mmol/L (default: 0.1).")
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of both Step 8 output CSV files.")
    args = parser.parse_args()
    threshold = args.glucose_threshold
    if not np.isfinite(threshold) or threshold < 0:
        print("ERROR: --glucose-threshold must be finite and non-negative.")
        return 1

    reporter = Reporter()
    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        spectra_path = raw_dir / "spectra.npy"
        axis_path = raw_dir / "raman_axis.npy"
        metadata_path = raw_dir / "metadata.csv"
        pair_path = root / "02_audit" / "similar_glucose_pairs.csv"
        summary_path = root / "02_audit" / "similar_glucose_pair_summary.csv"
        reference_paths = (
            root / "02_audit" / "patient_summary.csv",
            root / "02_audit" / "measurement_summary.csv",
            root / "02_audit" / "dataset_summary.csv",
        )

        print("Input files:")
        for path in (spectra_path, axis_path, metadata_path):
            print(f"  {path} (exists={path.is_file()}, bytes={path.stat().st_size if path.is_file() else 'N/A'})")
        print("Cross-check reference files:")
        for path in reference_paths:
            print(f"  {path} (exists={path.is_file()})")
        if not all(path.is_file() for path in (spectra_path, axis_path, metadata_path, *reference_paths)):
            raise FileNotFoundError("One or more required input/reference files are missing.")
        existing_outputs = [path for path in (pair_path, summary_path) if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 8 output(s). Re-run with --overwrite only if replacement is intended:\n- " + "\n- ".join(str(path) for path in existing_outputs))

        spectra = np.load(spectra_path, mmap_mode="r", allow_pickle=False)
        raman_axis = np.load(axis_path, mmap_mode="r", allow_pickle=False)
        metadata = pd.read_csv(metadata_path, float_precision="round_trip")
        print(f"\nInput shapes: spectra={spectra.shape}, raman_axis={raman_axis.shape}, metadata={metadata.shape}")
        print(f"Glucose threshold used: {threshold:.17g} mmol/L (PROVISIONAL and descriptive)")
        print("\nInput validation:")
        reporter.check("spectra_shape_is_4341_by_940", spectra.shape == (4341, 940))
        reporter.check("raman_axis_shape_is_940", raman_axis.shape == (940,))
        reporter.check("metadata_has_4341_rows", len(metadata) == 4341)
        reporter.check("metadata_rows_equal_spectra_rows", len(metadata) == spectra.shape[0])
        reporter.check("raman_axis_length_equals_spectra_columns", raman_axis.size == spectra.shape[1])
        reporter.check("metadata_columns_exactly_match_specification", tuple(metadata.columns) == METADATA_COLUMNS)
        if tuple(metadata.columns) != METADATA_COLUMNS:
            raise ValueError("Unexpected metadata columns prevent required Step 8 checks.")
        reporter.check("source_row_is_sequential_0_to_N_minus_1", source_row_is_sequential(metadata["source_row"]))
        reporter.check("spectrum_id_is_unique", metadata["spectrum_id"].is_unique)
        reporter.check("spectra_contain_no_nan_or_inf", bool(np.isfinite(spectra).all()))
        reporter.check("glucose_mmol_L_contains_no_nan_or_inf", bool(np.isfinite(metadata["glucose_mmol_L"].to_numpy(dtype=float)).all()))
        reporter.check("patient_id_contains_no_missing_values", not metadata["patient_id"].isna().any())
        reporter.check("analysis_day_contains_no_missing_values", not metadata["analysis_day"].isna().any())
        if reporter.failures:
            raise ValueError("Input validation failed; no Step 8 output files were written.")

        print("\nPair eligibility definition:")
        print("  Same patient_id; different analysis_day; absolute glucose difference <= threshold;")
        print("  unique unordered pairs only; source_row_A < source_row_B; no self-pairs.")
        print("Exact metric formulas:")
        print("  spectral_correlation = Pearson correlation across all 940 stored raw intensity values")
        print("  raw_RMSE = sqrt(mean((spectrum_A - spectrum_B)^2))")
        print("  pair_mean_raw_intensity = 0.5 * (mean(spectrum_A) + mean(spectrum_B))")
        print("  normalized_RMSE_percent = 100 * raw_RMSE / pair_mean_raw_intensity")
        print("  Normalized RMSE scales only the RMSE; raw spectra are not normalized or modified.")

        pairs, candidate_count, different_day_count, zero_variance_pairs, invalid_denominator_pairs = generate_pairs(metadata, spectra, threshold)
        patient_summary = build_patient_summary(metadata, pairs, threshold)
        represented_patients = sorted(int(value) for value in pairs["patient_id"].unique()) if not pairs.empty else []
        all_patients = sorted(int(value) for value in metadata["patient_id"].unique())
        zero_pair_patients = sorted(set(all_patients).difference(represented_patients))
        pair_counts = pairs.groupby("patient_id").size() if not pairs.empty else pd.Series(dtype=int)
        print(f"\nTotal same-patient candidate comparisons considered: {candidate_count}")
        print(f"Different-analysis-day candidate comparisons: {different_day_count}")
        print(f"Total qualifying pairs: {len(pairs)}")
        print(f"Patients represented: {represented_patients}")
        print(f"Patients with zero qualifying pairs: {zero_pair_patients}")
        print(f"Qualifying pairs per represented patient: {pair_counts.to_dict()}")
        print(f"Minimum pairs per represented patient: {int(pair_counts.min()) if not pair_counts.empty else 'N/A'}")
        print(f"Maximum pairs per represented patient: {int(pair_counts.max()) if not pair_counts.empty else 'N/A'}")
        print(f"Mean pairs per represented patient: {pair_counts.mean() if not pair_counts.empty else 'N/A'}")
        print(f"Median pairs per represented patient: {pair_counts.median() if not pair_counts.empty else 'N/A'}")

        print("\nPair consistency checks:")
        no_self = pairs.empty or bool((pairs["source_row_A"] != pairs["source_row_B"]).all())
        no_unordered_duplicates = pairs.empty or not pairs.duplicated(["source_row_A", "source_row_B"]).any()
        no_same_day = pairs.empty or bool((pairs["day_A"] != pairs["day_B"]).all())
        source_order = pairs.empty or bool((pairs["source_row_A"] < pairs["source_row_B"]).all())
        threshold_ok = pairs.empty or bool((pairs["absolute_delta_glucose_mmol_L"] <= threshold).all())
        depth_same = pairs.empty or bool((pairs["collection_depth_A_um"] == pairs["collection_depth_B_um"]).all())
        skin_same = pairs.empty or bool((pairs["skin_thickness_A_um"] == pairs["skin_thickness_B_um"]).all())
        id_to_patient = metadata.set_index("spectrum_id")["patient_id"]
        id_to_source = metadata.set_index("spectrum_id")["source_row"]
        ids_exist = pairs.empty or bool(pairs["spectrum_id_A"].isin(id_to_patient.index).all() and pairs["spectrum_id_B"].isin(id_to_patient.index).all())
        same_patient = pairs.empty or bool(np.array_equal(id_to_patient.loc[pairs["spectrum_id_A"]].to_numpy(), id_to_patient.loc[pairs["spectrum_id_B"]].to_numpy()))
        sources_match_ids = pairs.empty or bool(np.array_equal(id_to_source.loc[pairs["spectrum_id_A"]].to_numpy(), pairs["source_row_A"].to_numpy()) and np.array_equal(id_to_source.loc[pairs["spectrum_id_B"]].to_numpy(), pairs["source_row_B"].to_numpy()))
        finite_core_metrics = pairs.empty or bool(np.isfinite(pairs[["absolute_time_difference_days", "absolute_delta_glucose_mmol_L", "raw_RMSE", "pair_mean_raw_intensity"]].to_numpy(dtype=float)).all())
        correlation_nonfinite_count = 0 if pairs.empty else int((~np.isfinite(pairs["spectral_correlation"])).sum())
        normalized_nonfinite_count = 0 if pairs.empty else int((~np.isfinite(pairs["normalized_RMSE_percent"])).sum())
        metrics_finite_or_flagged = (
            finite_core_metrics
            and correlation_nonfinite_count == len(zero_variance_pairs)
            and normalized_nonfinite_count == len(invalid_denominator_pairs)
        )
        reporter.check("no_pair_compares_a_spectrum_with_itself", no_self)
        reporter.check("no_duplicate_unordered_pair_exists", no_unordered_duplicates)
        reporter.check("no_reversed_duplicate_exists", no_unordered_duplicates and source_order)
        reporter.check("no_same_day_pair_exists", no_same_day)
        reporter.check("no_cross_patient_pair_exists", same_patient)
        reporter.check("pair_id_is_unique", pairs["pair_id"].is_unique)
        reporter.check("source_row_A_is_less_than_source_row_B", source_order)
        reporter.check("all_spectrum_ids_exist_in_metadata", ids_exist)
        reporter.check("all_source_rows_match_corresponding_spectrum_ids", sources_match_ids)
        reporter.check("every_pair_satisfies_configured_threshold", threshold_ok)
        reporter.check("all_metric_values_are_finite_unless_explicitly_flagged", metrics_finite_or_flagged)
        reporter.check("collection_depth_is_unchanged_for_all_pairs", depth_same, "Reported only; differences would not exclude pairs.", structural=False)
        reporter.check("skin_thickness_is_unchanged_for_all_pairs", skin_same, "Reported only; differences would not exclude pairs.", structural=False)
        reporter.check("zero_variance_correlation_pairs_are_explicitly_reported", True, f"Count={len(zero_variance_pairs)}", structural=False)
        reporter.check("invalid_normalized_RMSE_denominators_are_explicitly_reported", True, f"Count={len(invalid_denominator_pairs)}", structural=False)

        print("\nOverall metric summaries:")
        for metric in METRIC_COLUMNS:
            summary = metric_summary(pairs[metric]) if not pairs.empty else metric_summary(pd.Series(dtype=float))
            print(f"  {metric}: {summary}")
        if pairs.empty:
            lowest_correlation = highest_rmse = highest_normalized = "N/A (no qualifying pairs)"
        else:
            lowest_correlation = pairs.loc[pairs["spectral_correlation"].idxmin(), ["pair_id", "patient_id", "spectrum_id_A", "spectrum_id_B", "spectral_correlation"]].to_dict()
            highest_rmse = pairs.loc[pairs["raw_RMSE"].idxmax(), ["pair_id", "patient_id", "spectrum_id_A", "spectrum_id_B", "raw_RMSE"]].to_dict()
            highest_normalized = pairs.loc[pairs["normalized_RMSE_percent"].idxmax(), ["pair_id", "patient_id", "spectrum_id_A", "spectrum_id_B", "normalized_RMSE_percent"]].to_dict()
        print(f"Lowest-correlation pair (audit observation only): {lowest_correlation}")
        print(f"Highest-raw-RMSE pair (audit observation only): {highest_rmse}")
        print(f"Highest-normalized-RMSE pair (audit observation only): {highest_normalized}")

        pair_path.parent.mkdir(parents=True, exist_ok=True)
        pairs.to_csv(pair_path, index=False)
        patient_summary.to_csv(summary_path, index=False)
        saved_pairs = pd.read_csv(pair_path, float_precision="round_trip")
        saved_summary = pd.read_csv(summary_path, float_precision="round_trip")
        print(f"\nOutput pair table: {pair_path} shape={saved_pairs.shape}")
        print(f"Output patient summary: {summary_path} shape={saved_summary.shape}")
        print("\nRound-trip validation:")
        reporter.check("pair_table_columns_are_exact", tuple(saved_pairs.columns) == PAIR_COLUMNS)
        reporter.check("patient_summary_columns_are_exact", tuple(saved_summary.columns) == PATIENT_SUMMARY_COLUMNS)
        reporter.check("saved_pair_id_values_are_unique", saved_pairs["pair_id"].is_unique)
        reporter.check("patient_summary_contains_all_35_patients", len(saved_summary) == 35 and set(saved_summary["patient_id"]) == set(all_patients))
        reporter.check("saved_patient_ids_are_unique", saved_summary["patient_id"].is_unique)
        reporter.check("patient_pair_counts_sum_to_pair_table_rows", saved_summary["qualifying_pair_count"].sum() == len(saved_pairs))
        reporter.check("saved_pairs_all_satisfy_threshold", saved_pairs.empty or bool((saved_pairs["absolute_delta_glucose_mmol_L"] <= threshold).all()))
        reporter.check("saved_pairs_all_use_different_analysis_days", saved_pairs.empty or bool((saved_pairs["day_A"] != saved_pairs["day_B"]).all()))
        saved_same_patient = saved_pairs.empty or bool(np.array_equal(id_to_patient.loc[saved_pairs["spectrum_id_A"]].to_numpy(), id_to_patient.loc[saved_pairs["spectrum_id_B"]].to_numpy()))
        reporter.check("saved_pairs_all_belong_to_same_patient", saved_same_patient)
        reporter.check("saved_unordered_pairs_are_unique", saved_pairs.empty or not saved_pairs.duplicated(["source_row_A", "source_row_B"]).any())
        sorted_saved = saved_pairs.sort_values(list(PAIR_SORT_COLUMNS), kind="stable").reset_index(drop=True)
        deterministic_order = saved_pairs.empty or (saved_pairs[list(PAIR_SORT_COLUMNS)].reset_index(drop=True).equals(sorted_saved[list(PAIR_SORT_COLUMNS)]) and saved_pairs["pair_id"].tolist() == [f"P{index:06d}" for index in range(1, len(saved_pairs) + 1)])
        reporter.check("saved_pair_ordering_is_deterministic", deterministic_order)
        if saved_pairs.empty:
            reporter.check("sampled_saved_metrics_match_raw_recomputation", True, "No qualifying pairs; no sample metrics to fabricate.")
        else:
            sample_positions = list(dict.fromkeys([0, len(saved_pairs) // 2, len(saved_pairs) - 1]))
            sample_names = ["first", "middle", "last"] if len(sample_positions) == 3 else [f"sample_{index}" for index in range(len(sample_positions))]
            for name, position in zip(sample_names, sample_positions):
                reporter.check(f"{name}_pair_metrics_match_raw_recomputation", recompute_saved_pair(saved_pairs.iloc[position], spectra))

        if reporter.failures:
            print("Warnings and unresolved findings:")
            for failure in reporter.failures:
                print(f"  - {failure}")
            print("STEP 8 RESULT: REVIEW REQUIRED")
            return 1
        informational_findings = []
        if not depth_same:
            informational_findings.append("One or more pairs differ in collection depth; pairs were retained as required.")
        if not skin_same:
            informational_findings.append("One or more pairs differ in skin thickness; pairs were retained as required.")
        if zero_variance_pairs:
            informational_findings.append(f"{len(zero_variance_pairs)} pair correlations are NaN because of zero-variance spectra.")
        if invalid_denominator_pairs:
            informational_findings.append(f"{len(invalid_denominator_pairs)} normalized RMSE values are NaN because of invalid denominators.")
        print("Warnings and unresolved findings: " + ("; ".join(informational_findings) if informational_findings else "None"))
        print("STEP 8 RESULT: PASSED WITH NO STRUCTURAL FAILURES")
        return 0

    except (FileNotFoundError, FileExistsError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
