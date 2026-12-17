"""Step 9: provisional anomaly flags from unmodified raw Raman spectra."""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


ROBUST_SCALE = 0.6744897501960817
DEFAULT_CUTOFF = 3.5
METADATA_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
    "glucose_mmol_L", "collection_depth_um", "skin_thickness_um",
)
METRICS_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "total_intensity",
    "mean_intensity", "median_intensity", "minimum_intensity", "maximum_intensity",
    "spectral_range", "spectral_standard_deviation", "maximum_absolute_first_difference",
    "maximum_absolute_second_difference", "maximum_absolute_local_median_residual",
    "baseline_endpoint_difference", "exact_maximum_count", "longest_exact_maximum_run",
    "contains_nan", "contains_inf", "all_zero", "zero_variance", "exact_duplicate",
    "exact_duplicate_group", "flag_count", "any_flag",
)
THRESHOLD_COLUMNS = (
    "flag_name", "metric_name", "direction", "method", "median", "MAD",
    "robust_z_cutoff", "numeric_lower_threshold", "numeric_upper_threshold",
    "fixed_criterion", "status", "notes",
)
AUDIT_FLAG_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "flag_name",
    "metric_name", "metric_value", "threshold_or_criterion", "threshold_status",
    "flagged", "review_status", "decision", "notes",
)
FLAGGED_SUMMARY_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "flag_count",
    "any_flag", "flag_names", "review_status", "decision", "notes",
)
FLAG_ORDER = (
    "contains_nan", "contains_inf", "all_zero", "zero_variance", "exact_duplicate",
    "very_low_total_intensity", "very_high_total_intensity", "unusual_median_intensity",
    "unusual_spectral_range", "unusual_spectral_standard_deviation",
    "large_single_point_jump", "unusual_second_difference", "possible_spike",
    "unusual_endpoint_level_difference", "possible_saturation",
)


def locate_project_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate project root containing 01_raw_extracted/.")


def sequential_source_rows(series: pd.Series) -> bool:
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.isna().any():
        return False
    values = numeric.to_numpy(dtype=float)
    return bool(np.isfinite(values).all() and np.equal(values, np.floor(values)).all() and np.array_equal(values.astype(np.int64), np.arange(len(values))))


@dataclass
class Reporter:
    failures: list[str] = field(default_factory=list)

    def check(self, label: str, passed: bool, notes: str = "") -> None:
        print(f"  {label}: {passed}" + (f" ({notes})" if notes else ""))
        if not passed:
            self.failures.append(f"{label}: {notes}".rstrip(": "))


def normalized_digest(row: np.ndarray) -> bytes:
    contiguous = np.ascontiguousarray(row)
    if np.issubdtype(contiguous.dtype, np.floating) and np.any(contiguous == 0):
        contiguous = contiguous.copy()
        contiguous[contiguous == 0] = 0.0
    return hashlib.sha256(contiguous.tobytes()).digest()


def exact_duplicate_groups(spectra: np.ndarray) -> tuple[np.ndarray, np.ndarray, list[list[int]]]:
    """Hash candidate rows, confirm complete-row equality, and label groups deterministically."""
    candidates: dict[bytes, list[list[int]]] = {}
    for index in range(spectra.shape[0]):
        digest = normalized_digest(spectra[index])
        groups = candidates.setdefault(digest, [])
        for group in groups:
            if np.array_equal(spectra[index], spectra[group[0]]):
                group.append(index)
                break
        else:
            groups.append([index])
    duplicates = sorted(
        (group for groups in candidates.values() for group in groups if len(group) > 1),
        key=lambda group: group[0],
    )
    flags = np.zeros(spectra.shape[0], dtype=bool)
    labels = np.full(spectra.shape[0], "", dtype=object)
    for number, group in enumerate(duplicates, start=1):
        label = f"D{number:06d}"
        flags[group] = True
        labels[group] = label
    return flags, labels, duplicates


def longest_true_run(mask: np.ndarray) -> int:
    padded = np.concatenate(([False], mask, [False])).astype(np.int8)
    changes = np.diff(padded)
    starts = np.flatnonzero(changes == 1)
    ends = np.flatnonzero(changes == -1)
    return int(np.max(ends - starts)) if starts.size else 0


def calculate_metrics(spectra: np.ndarray, metadata: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Calculate raw-row metrics without changing or replacing any spectrum."""
    n_rows, n_variables = spectra.shape
    endpoint_points = max(1, int(np.ceil(n_variables * 0.05)))
    rows: list[dict[str, Any]] = []
    for index in range(n_rows):
        spectrum = np.asarray(spectra[index])
        contains_nan = bool(np.isnan(spectrum).any())
        contains_inf = bool(np.isinf(spectrum).any())
        finite_spectrum = spectrum[np.isfinite(spectrum)]
        if finite_spectrum.size == 0:
            minimum = maximum = mean = median = total = std = np.nan
            first_difference = second_difference = local_residual = endpoint_difference = np.nan
            exact_maximum_count = longest_maximum_run = 0
            all_zero = zero_variance = False
        else:
            minimum = float(np.min(finite_spectrum))
            maximum = float(np.max(finite_spectrum))
            mean = float(np.mean(finite_spectrum))
            median = float(np.median(finite_spectrum))
            total = float(np.sum(finite_spectrum))
            std = float(np.std(finite_spectrum, ddof=0))
            first_difference = float(np.max(np.abs(np.diff(spectrum)))) if n_variables >= 2 and not (contains_nan or contains_inf) else np.nan
            second_difference = float(np.max(np.abs(np.diff(spectrum, n=2)))) if n_variables >= 3 and not (contains_nan or contains_inf) else np.nan
            if n_variables >= 5 and not (contains_nan or contains_inf):
                neighbours = np.stack((spectrum[:-4], spectrum[1:-3], spectrum[3:-1], spectrum[4:]), axis=1)
                local_residual = float(np.max(np.abs(spectrum[2:-2] - np.median(neighbours, axis=1))))
            else:
                local_residual = np.nan
            endpoint_difference = float(np.median(spectrum[-endpoint_points:]) - np.median(spectrum[:endpoint_points])) if not (contains_nan or contains_inf) else np.nan
            maximum_mask = spectrum == maximum
            exact_maximum_count = int(maximum_mask.sum())
            longest_maximum_run = longest_true_run(maximum_mask)
            all_zero = bool(np.all(spectrum == 0))
            zero_variance = bool(np.all(spectrum == spectrum[0]))
        rows.append({
            "spectrum_id": metadata.iloc[index]["spectrum_id"],
            "source_row": metadata.iloc[index]["source_row"],
            "patient_id": metadata.iloc[index]["patient_id"],
            "analysis_day": metadata.iloc[index]["analysis_day"],
            "total_intensity": total,
            "mean_intensity": mean,
            "median_intensity": median,
            "minimum_intensity": minimum,
            "maximum_intensity": maximum,
            "spectral_range": maximum - minimum,
            "spectral_standard_deviation": std,
            "maximum_absolute_first_difference": first_difference,
            "maximum_absolute_second_difference": second_difference,
            "maximum_absolute_local_median_residual": local_residual,
            "baseline_endpoint_difference": endpoint_difference,
            "exact_maximum_count": exact_maximum_count,
            "longest_exact_maximum_run": longest_maximum_run,
            "contains_nan": contains_nan,
            "contains_inf": contains_inf,
            "all_zero": all_zero,
            "zero_variance": zero_variance,
        })
    return pd.DataFrame(rows), endpoint_points


def fixed_threshold_row(flag_name: str, metric_name: str, criterion: str, notes: str) -> dict[str, Any]:
    return {
        "flag_name": flag_name, "metric_name": metric_name, "direction": "fixed",
        "method": "Fixed Boolean structural/pattern criterion", "median": np.nan, "MAD": np.nan,
        "robust_z_cutoff": np.nan, "numeric_lower_threshold": np.nan,
        "numeric_upper_threshold": np.nan, "fixed_criterion": criterion,
        "status": "FIXED_STRUCTURAL",
        "notes": f"{notes} Audit-only flag; not a final exclusion rule.",
    }


def robust_threshold(
    flag_name: str, metric_name: str, direction: str, values: pd.Series, cutoff: float
) -> tuple[dict[str, Any], np.ndarray]:
    finite_values = values[np.isfinite(values.to_numpy(dtype=float))].to_numpy(dtype=float)
    median = float(np.median(finite_values))
    mad = float(np.median(np.abs(finite_values - median)))
    lower = upper = np.nan
    if mad == 0:
        status = "UNRESOLVED"
        flags = np.zeros(len(values), dtype=bool)
        notes = "MAD equals zero; robust z-score was not divided by zero and this metric generated no flags."
    else:
        status = "PROVISIONAL"
        robust_z = ROBUST_SCALE * (values.to_numpy(dtype=float) - median) / mad
        lower = median - cutoff * mad / ROBUST_SCALE
        upper = median + cutoff * mad / ROBUST_SCALE
        if direction == "low":
            flags = robust_z < -cutoff
        elif direction == "high":
            flags = robust_z > cutoff
        elif direction == "two-sided":
            flags = np.abs(robust_z) > cutoff
        else:
            raise ValueError(f"Unsupported threshold direction: {direction}")
        notes = "PROVISIONAL data-driven dataset-audit rule; not a final exclusion criterion."
    row = {
        "flag_name": flag_name, "metric_name": metric_name, "direction": direction,
        "method": f"robust_z = {ROBUST_SCALE:.16g} * (x - median) / MAD",
        "median": median, "MAD": mad, "robust_z_cutoff": cutoff,
        "numeric_lower_threshold": lower if direction in {"low", "two-sided"} else np.nan,
        "numeric_upper_threshold": upper if direction in {"high", "two-sided"} else np.nan,
        "fixed_criterion": "", "status": status, "notes": notes,
    }
    return row, np.asarray(flags, dtype=bool)


def threshold_description(row: pd.Series) -> str:
    if row["status"] == "FIXED_STRUCTURAL":
        return str(row["fixed_criterion"])
    if row["status"] == "UNRESOLVED":
        return "UNRESOLVED because MAD=0; no flag generated"
    if row["direction"] == "low":
        return f"metric < {row['numeric_lower_threshold']:.17g} (robust_z < -{row['robust_z_cutoff']:.17g})"
    if row["direction"] == "high":
        return f"metric > {row['numeric_upper_threshold']:.17g} (robust_z > {row['robust_z_cutoff']:.17g})"
    return f"metric < {row['numeric_lower_threshold']:.17g} or > {row['numeric_upper_threshold']:.17g} (absolute robust_z > {row['robust_z_cutoff']:.17g})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robust-z-cutoff", type=float, default=DEFAULT_CUTOFF, help="PROVISIONAL absolute robust-z cutoff (default: 3.5).")
    parser.add_argument("--overwrite", action="store_true", help="Explicitly permit replacement of all Step 9 CSV outputs.")
    args = parser.parse_args()
    if not np.isfinite(args.robust_z_cutoff) or args.robust_z_cutoff <= 0:
        print("ERROR: --robust-z-cutoff must be finite and greater than zero.")
        return 1
    reporter = Reporter()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        spectra_path = raw_dir / "spectra.npy"
        axis_path = raw_dir / "raman_axis.npy"
        metadata_path = raw_dir / "metadata.csv"
        audit_dir = root / "02_audit"
        dataset_summary_path = audit_dir / "dataset_summary.csv"
        reference_paths = (
            dataset_summary_path, audit_dir / "patient_summary.csv",
            audit_dir / "measurement_summary.csv", audit_dir / "similar_glucose_pairs.csv",
        )
        metrics_path = audit_dir / "raw_spectral_qc_metrics.csv"
        thresholds_path = audit_dir / "raw_spectral_qc_thresholds.csv"
        audit_flags_path = audit_dir / "audit_flags.csv"
        flagged_summary_path = audit_dir / "flagged_spectra_summary.csv"
        output_paths = (metrics_path, thresholds_path, audit_flags_path, flagged_summary_path)

        print("Input files:")
        for path in (spectra_path, axis_path, metadata_path):
            print(f"  {path} (exists={path.is_file()}, bytes={path.stat().st_size if path.is_file() else 'N/A'})")
        print("Cross-check reference files:")
        for path in reference_paths:
            print(f"  {path} (exists={path.is_file()})")
        if not all(path.is_file() for path in (spectra_path, axis_path, metadata_path, *reference_paths)):
            raise FileNotFoundError("One or more required input/reference files are missing.")
        existing_outputs = [path for path in output_paths if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 9 output(s). Re-run with --overwrite only if replacement is intended:\n- " + "\n- ".join(str(path) for path in existing_outputs))

        spectra = np.load(spectra_path, mmap_mode="r", allow_pickle=False)
        raman_axis = np.load(axis_path, mmap_mode="r", allow_pickle=False)
        metadata = pd.read_csv(metadata_path, float_precision="round_trip")
        print(f"\nInput shapes: spectra={spectra.shape}, raman_axis={raman_axis.shape}, metadata={metadata.shape}")
        print("Input validation:")
        reporter.check("spectra_shape_is_4341_by_940", spectra.shape == (4341, 940))
        reporter.check("raman_axis_shape_is_940", raman_axis.shape == (940,))
        reporter.check("metadata_has_4341_rows", len(metadata) == 4341)
        reporter.check("metadata_rows_equal_spectra_rows", len(metadata) == spectra.shape[0])
        reporter.check("raman_axis_length_equals_spectral_columns", raman_axis.size == spectra.shape[1])
        reporter.check("metadata_columns_are_exact", tuple(metadata.columns) == METADATA_COLUMNS)
        if tuple(metadata.columns) != METADATA_COLUMNS:
            raise ValueError("Unexpected metadata columns prevent the required Step 9 audit.")
        reporter.check("source_row_is_sequential_0_to_N_minus_1", sequential_source_rows(metadata["source_row"]))
        reporter.check("spectrum_id_is_unique", metadata["spectrum_id"].is_unique)
        reporter.check("spectra_are_numeric", np.issubdtype(spectra.dtype, np.number))
        reporter.check("spectra_contain_no_nan", not bool(np.isnan(spectra).any()))
        reporter.check("spectra_contain_no_positive_inf", not bool(np.isposinf(spectra).any()))
        reporter.check("spectra_contain_no_negative_inf", not bool(np.isneginf(spectra).any()))
        if reporter.failures:
            raise ValueError("Input validation failed; no Step 9 output files were written.")

        print("\nQC metric definitions:")
        print("  total_intensity = sum of all 940 stored raw intensity values")
        print("  spectral_range = maximum_intensity - minimum_intensity")
        print("  maximum_absolute_first_difference = max(abs(diff(raw spectrum)))")
        print("  maximum_absolute_second_difference = max(abs(diff(raw spectrum, n=2)))")
        print("  local median residual uses a five-point window and the median of the four neighbours; QC only, no smoothing")
        print("  baseline_endpoint_difference = median(last 5%) - median(first 5%); raw endpoint-level proxy only")
        print("  spectral_standard_deviation uses population ddof=0 across the 940 raw values")
        print(f"Robust-z formula: robust_z = {ROBUST_SCALE:.16g} * (x - median(x)) / MAD")
        print(f"PROVISIONAL robust-z cutoff: {args.robust_z_cutoff:.17g}; no values are rounded before thresholding")

        metrics, endpoint_points = calculate_metrics(spectra, metadata)
        duplicate_flags, duplicate_labels, duplicate_groups = exact_duplicate_groups(spectra)
        metrics["exact_duplicate"] = duplicate_flags
        metrics["exact_duplicate_group"] = duplicate_labels
        print(f"Endpoint-region size: {endpoint_points} Raman variables at each end")

        threshold_rows: list[dict[str, Any]] = []
        flag_masks: dict[str, np.ndarray] = {}
        metric_names: dict[str, str] = {}
        flag_notes: dict[str, str] = {}
        fixed_definitions = (
            ("contains_nan", "contains_nan", metrics["contains_nan"].to_numpy(dtype=bool), "contains_nan is True", "Spectrum contains at least one NaN."),
            ("contains_inf", "contains_inf", metrics["contains_inf"].to_numpy(dtype=bool), "contains_inf is True", "Spectrum contains positive or negative infinity."),
            ("all_zero", "all_zero", metrics["all_zero"].to_numpy(dtype=bool), "all 940 values equal exactly 0", "Exact all-zero pattern."),
            ("zero_variance", "zero_variance", metrics["zero_variance"].to_numpy(dtype=bool), "all 940 values are exactly identical", "Exact zero-variance pattern."),
            ("exact_duplicate", "exact_duplicate", duplicate_flags, "complete raw row exactly equals another row, confirmed by np.array_equal", "Duplicate rows are retained and assigned deterministic groups."),
            ("possible_saturation", "exact_maximum_count;longest_exact_maximum_run", ((metrics["exact_maximum_count"] >= 3) & (metrics["longest_exact_maximum_run"] >= 3)).to_numpy(), "exact_maximum_count >= 3 AND longest_exact_maximum_run >= 3", "Conservative pattern flag only; it does not prove detector saturation."),
        )
        for flag_name, metric_name, mask, criterion, notes in fixed_definitions:
            threshold_rows.append(fixed_threshold_row(flag_name, metric_name, criterion, notes))
            flag_masks[flag_name] = np.asarray(mask, dtype=bool)
            metric_names[flag_name] = metric_name
            flag_notes[flag_name] = notes

        robust_definitions = (
            ("very_low_total_intensity", "total_intensity", "low", "Unusual total intensity does not prove instrument failure."),
            ("very_high_total_intensity", "total_intensity", "high", "Unusual total intensity does not prove instrument failure."),
            ("unusual_median_intensity", "median_intensity", "two-sided", "Descriptive raw-level flag only."),
            ("unusual_spectral_range", "spectral_range", "two-sided", "Descriptive raw-range flag only."),
            ("unusual_spectral_standard_deviation", "spectral_standard_deviation", "two-sided", "Descriptive raw-variability flag only."),
            ("large_single_point_jump", "maximum_absolute_first_difference", "high", "First-difference QC metric only."),
            ("unusual_second_difference", "maximum_absolute_second_difference", "high", "Second-difference QC metric only; no derivative preprocessing."),
            ("possible_spike", "maximum_absolute_local_median_residual", "high", "Pattern flag only; it does not prove a cosmic ray."),
            ("unusual_endpoint_level_difference", "baseline_endpoint_difference", "two-sided", "Raw endpoint-level proxy only; it does not prove baseline drift or measured fluorescence baseline."),
        )
        for flag_name, metric_name, direction, notes in robust_definitions:
            row, mask = robust_threshold(flag_name, metric_name, direction, metrics[metric_name], args.robust_z_cutoff)
            row["notes"] = f"{row['notes']} {notes}"
            threshold_rows.append(row)
            flag_masks[flag_name] = mask
            metric_names[flag_name] = metric_name
            flag_notes[flag_name] = notes

        thresholds = pd.DataFrame(threshold_rows, columns=THRESHOLD_COLUMNS)
        thresholds = thresholds.set_index("flag_name").loc[list(FLAG_ORDER)].reset_index()
        print("\nThreshold table:")
        for row in thresholds.itertuples(index=False):
            print(f"  {row.flag_name}: status={row.status}, metric={row.metric_name}, direction={row.direction}, median={row.median}, MAD={row.MAD}, lower={row.numeric_lower_threshold}, upper={row.numeric_upper_threshold}, criterion={row.fixed_criterion}")

        flags_matrix = np.column_stack([flag_masks[name] for name in FLAG_ORDER])
        metrics["flag_count"] = flags_matrix.sum(axis=1).astype(int)
        metrics["any_flag"] = metrics["flag_count"] > 0
        metrics = metrics.loc[:, METRICS_COLUMNS]
        threshold_lookup = thresholds.set_index("flag_name")
        audit_rows: list[dict[str, Any]] = []
        for row_index in range(len(metrics)):
            for flag_index, flag_name in enumerate(FLAG_ORDER):
                if not flags_matrix[row_index, flag_index]:
                    continue
                metric_name = metric_names[flag_name]
                if flag_name == "possible_saturation":
                    metric_value: Any = f"{metrics.iloc[row_index]['exact_maximum_count']};{metrics.iloc[row_index]['longest_exact_maximum_run']}"
                else:
                    metric_value = metrics.iloc[row_index][metric_name]
                threshold_row = threshold_lookup.loc[flag_name]
                audit_rows.append({
                    "spectrum_id": metrics.iloc[row_index]["spectrum_id"],
                    "source_row": metrics.iloc[row_index]["source_row"],
                    "patient_id": metrics.iloc[row_index]["patient_id"],
                    "analysis_day": metrics.iloc[row_index]["analysis_day"],
                    "flag_name": flag_name, "metric_name": metric_name,
                    "metric_value": metric_value,
                    "threshold_or_criterion": threshold_description(threshold_row),
                    "threshold_status": threshold_row["status"], "flagged": True,
                    "review_status": "pending", "decision": "retain_pending_review",
                    "notes": f"{flag_notes[flag_name]} Audit-only provisional review record; no exclusion performed.",
                })
        audit_flags = pd.DataFrame(audit_rows, columns=AUDIT_FLAG_COLUMNS).sort_values(["source_row", "flag_name"], kind="stable").reset_index(drop=True)

        flags_by_source: dict[int, list[str]] = {
            int(source_row): sorted(group["flag_name"].tolist())
            for source_row, group in audit_flags.groupby("source_row", sort=True)
        }
        summary_rows: list[dict[str, Any]] = []
        for row in metrics.itertuples(index=False):
            names = flags_by_source.get(int(row.source_row), [])
            flagged = bool(names)
            summary_rows.append({
                "spectrum_id": row.spectrum_id, "source_row": row.source_row,
                "patient_id": row.patient_id, "analysis_day": row.analysis_day,
                "flag_count": len(names), "any_flag": flagged,
                "flag_names": ";".join(names),
                "review_status": "pending" if flagged else "not_required",
                "decision": "retain_pending_review" if flagged else "retain_no_provisional_flag",
                "notes": "Provisional audit flag(s); retained pending review." if flagged else "No provisional Step 9 flag; retained.",
            })
        flagged_summary = pd.DataFrame(summary_rows, columns=FLAGGED_SUMMARY_COLUMNS)

        total_flag_records = len(audit_flags)
        unique_flagged = int(flagged_summary["any_flag"].sum())
        flagged_counts = flagged_summary.loc[flagged_summary["any_flag"], "flag_count"]
        flag_type_counts = audit_flags["flag_name"].value_counts().reindex(FLAG_ORDER, fill_value=0)
        flagged_patient_counts = flagged_summary[flagged_summary["any_flag"]].groupby("patient_id").size()
        print("\nFlag summary:")
        print(f"  Total spectra: {len(metrics)}")
        print(f"  Total triggered flag records: {total_flag_records}")
        print(f"  Unique flagged spectra: {unique_flagged}")
        print(f"  Percentage with at least one flag: {100 * unique_flagged / len(metrics):.17g}")
        print(f"  Spectra with zero flags: {len(metrics) - unique_flagged}")
        print(f"  Minimum/maximum/median flags per flagged spectrum: {int(flagged_counts.min()) if not flagged_counts.empty else 'N/A'} / {int(flagged_counts.max()) if not flagged_counts.empty else 'N/A'} / {flagged_counts.median() if not flagged_counts.empty else 'N/A'}")
        print(f"  Count per flag: {flag_type_counts.to_dict()}")
        print(f"  Patients with at least one flagged spectrum: {len(flagged_patient_counts)}")
        print(f"  Flagged spectra per patient: {flagged_patient_counts.to_dict()}")
        print(f"  Exact duplicate groups: {len(duplicate_groups)}")
        print(f"  Possible saturation flags: {int(flag_type_counts['possible_saturation'])}")
        print(f"  Possible spike flags: {int(flag_type_counts['possible_spike'])}")
        print(f"  Large single-point-jump flags: {int(flag_type_counts['large_single_point_jump'])}")
        print("  First five flagged spectrum IDs per flag:")
        for flag_name in FLAG_ORDER:
            first_five = audit_flags.loc[audit_flags["flag_name"] == flag_name, "spectrum_id"].head(5).tolist()
            print(f"    {flag_name}: {first_five}")

        extreme_definitions = (
            ("minimum_total_intensity", "total_intensity", "min", False),
            ("maximum_total_intensity", "total_intensity", "max", False),
            ("largest_spectral_range", "spectral_range", "max", False),
            ("largest_first_difference", "maximum_absolute_first_difference", "max", False),
            ("largest_second_difference", "maximum_absolute_second_difference", "max", False),
            ("largest_local_median_residual", "maximum_absolute_local_median_residual", "max", False),
            ("largest_absolute_endpoint_level_difference", "baseline_endpoint_difference", "max", True),
        )
        print("\nExtreme audit observations (reported only; no exclusion):")
        for label, metric_name, selector, use_absolute in extreme_definitions:
            series = metrics[metric_name].abs() if use_absolute else metrics[metric_name]
            index = series.idxmin() if selector == "min" else series.idxmax()
            row = metrics.loc[index]
            print(f"  {label}: spectrum_id={row['spectrum_id']}, source_row={row['source_row']}, patient_id={row['patient_id']}, analysis_day={row['analysis_day']}, value={row[metric_name]:.17g}")

        dataset_summary = pd.read_csv(dataset_summary_path, float_precision="round_trip")
        spectral_reference = dataset_summary[dataset_summary["category"] == "spectra_integrity"].set_index("metric")["value"]
        grouped_flag_counts = audit_flags.groupby("source_row").size().reindex(range(len(metrics)), fill_value=0).to_numpy()
        derived_names = [";".join(flags_by_source.get(source_row, [])) for source_row in range(len(metrics))]
        cross_checks = {
            "raw_spectral_qc_metrics_has_4341_rows": len(metrics) == 4341,
            "every_spectrum_id_appears_once_in_metrics": metrics["spectrum_id"].is_unique and len(metrics) == metadata["spectrum_id"].nunique(),
            "flagged_spectra_summary_has_4341_rows": len(flagged_summary) == 4341,
            "every_spectrum_id_appears_once_in_flagged_summary": flagged_summary["spectrum_id"].is_unique,
            "audit_flags_contains_only_flagged_true": audit_flags.empty or bool(audit_flags["flagged"].all()),
            "summary_flag_count_matches_audit_rows": np.array_equal(flagged_summary["flag_count"].to_numpy(), grouped_flag_counts),
            "summary_any_flag_equals_flag_count_greater_than_zero": np.array_equal(flagged_summary["any_flag"].to_numpy(), flagged_summary["flag_count"].to_numpy() > 0),
            "summary_flag_names_match_triggered_flags": flagged_summary["flag_names"].fillna("").tolist() == derived_names,
            "all_audit_flag_names_exist_in_threshold_table": set(audit_flags["flag_name"]).issubset(set(thresholds["flag_name"])),
            "exact_duplicate_groups_match_integrity_audit": len(duplicate_groups) == int(float(spectral_reference["exact_duplicate_spectrum_groups"])),
            "exact_duplicate_spectra_match_integrity_audit": int(duplicate_flags.sum()) == int(float(spectral_reference["spectra_in_exact_duplicate_groups"])),
            "nan_count_matches_dataset_summary": int(metrics["contains_nan"].sum()) == int(float(spectral_reference["nan_count"])),
            "inf_count_matches_dataset_summary": int(metrics["contains_inf"].sum()) == int(float(spectral_reference["positive_inf_count"])) + int(float(spectral_reference["negative_inf_count"])),
            "all_zero_count_matches_dataset_summary": int(metrics["all_zero"].sum()) == int(float(spectral_reference["all_zero_spectra"])),
            "zero_variance_count_matches_dataset_summary": int(metrics["zero_variance"].sum()) == int(float(spectral_reference["zero_variance_spectra"])),
            "no_input_row_was_removed": len(metrics) == len(flagged_summary) == len(metadata),
            "source_row_and_spectrum_id_mapping_unchanged": np.array_equal(metrics["source_row"].to_numpy(), metadata["source_row"].to_numpy()) and np.array_equal(metrics["spectrum_id"].to_numpy(), metadata["spectrum_id"].to_numpy()),
        }
        print("\nCross-check results:")
        for label, passed in cross_checks.items():
            reporter.check(label, bool(passed))

        audit_dir.mkdir(parents=True, exist_ok=True)
        metrics.to_csv(metrics_path, index=False)
        thresholds.to_csv(thresholds_path, index=False)
        audit_flags.to_csv(audit_flags_path, index=False)
        flagged_summary.to_csv(flagged_summary_path, index=False)
        saved_metrics = pd.read_csv(metrics_path, float_precision="round_trip")
        saved_thresholds = pd.read_csv(thresholds_path, float_precision="round_trip")
        saved_audit_flags = pd.read_csv(audit_flags_path, float_precision="round_trip")
        saved_flagged_summary = pd.read_csv(flagged_summary_path, float_precision="round_trip")
        numeric_threshold_columns = ("median", "MAD", "robust_z_cutoff", "numeric_lower_threshold", "numeric_upper_threshold")
        threshold_precision_ok = np.allclose(
            thresholds.loc[:, numeric_threshold_columns].to_numpy(dtype=float),
            saved_thresholds.loc[:, numeric_threshold_columns].to_numpy(dtype=float),
            rtol=0, atol=0, equal_nan=True,
        )
        round_trip_checks = {
            "all_required_output_columns_are_present": tuple(saved_metrics.columns) == METRICS_COLUMNS and tuple(saved_thresholds.columns) == THRESHOLD_COLUMNS and tuple(saved_audit_flags.columns) == AUDIT_FLAG_COLUMNS and tuple(saved_flagged_summary.columns) == FLAGGED_SUMMARY_COLUMNS,
            "round_trip_output_row_counts_are_correct": len(saved_metrics) == 4341 and len(saved_thresholds) == len(FLAG_ORDER) and len(saved_audit_flags) == len(audit_flags) and len(saved_flagged_summary) == 4341,
            "round_trip_unique_spectrum_ids_where_required": saved_metrics["spectrum_id"].is_unique and saved_flagged_summary["spectrum_id"].is_unique,
            "round_trip_source_rows_remain_aligned": np.array_equal(saved_metrics["source_row"].to_numpy(), metadata["source_row"].to_numpy()) and np.array_equal(saved_flagged_summary["source_row"].to_numpy(), metadata["source_row"].to_numpy()),
            "no_unexpected_duplicate_output_rows": not saved_metrics.duplicated().any() and not saved_thresholds["flag_name"].duplicated().any() and not saved_audit_flags.duplicated(["spectrum_id", "flag_name"]).any() and not saved_flagged_summary.duplicated().any(),
            "flag_totals_survive_round_trip": len(saved_audit_flags) == total_flag_records and saved_flagged_summary["flag_count"].sum() == total_flag_records,
            "thresholds_survive_round_trip_with_sufficient_precision": bool(threshold_precision_ok),
        }
        print("\nOutput paths and shapes:")
        for path, frame in ((metrics_path, saved_metrics), (thresholds_path, saved_thresholds), (audit_flags_path, saved_audit_flags), (flagged_summary_path, saved_flagged_summary)):
            print(f"  {path}: {frame.shape}")
        print("Round-trip validation:")
        for label, passed in round_trip_checks.items():
            reporter.check(label, bool(passed))

        unresolved = thresholds.loc[thresholds["status"] == "UNRESOLVED", "flag_name"].tolist()
        if reporter.failures:
            print("Warnings and unresolved findings:")
            for failure in reporter.failures:
                print(f"  - {failure}")
            if unresolved:
                print(f"  - MAD-zero unresolved thresholds (no flags generated): {unresolved}")
            print("STEP 9 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings and unresolved findings: " + (f"MAD-zero thresholds marked UNRESOLVED with no flags: {unresolved}" if unresolved else "None"))
        print("STEP 9 RESULT: PASSED WITH NO STRUCTURAL FAILURES")
        return 0

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
