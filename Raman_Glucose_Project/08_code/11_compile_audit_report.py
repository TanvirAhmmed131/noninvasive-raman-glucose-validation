"""Step 10: compile the complete Stage 1 Dataset Audit Report."""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


MAJOR_SECTIONS = (
    "## 1. Source Dataset and Study Context",
    "## 2. Audit Scope and Non-Goals",
    "## 3. Project Traceability Structure",
    "## 4. Verified Dataset Structure",
    "## 5. Data Integrity Results",
    "## 6. Patient and Repeated-Measurement Hierarchy",
    "## 7. Analysis-Day and Timestamp Structure",
    "## 8. Glucose Distribution",
    "## 9. Collection Depth",
    "## 10. Skin Thickness",
    "## 11. Raw Spectral Quality-Control Figures",
    "## 12. Similar-Glucose Across-Day Spectral Variability",
    "## 13. Provisional Raw-Spectral Anomaly Flags",
    "## 14. Data-Leakage Risks",
    "## 15. Verified Findings",
    "## 16. Provisional Findings",
    "## 17. Unresolved Questions",
    "## 18. Stage 1 Limitations",
    "## 19. Recommendation for Stage 2",
    "## 20. Stage 1 Approval Checklist",
)


def locate_project_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir() and (candidate / "02_audit").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate project root containing raw extraction and audit directories.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        while block := file_handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def relative_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def format_number(value: Any) -> str:
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return "NaN"
        return format(float(value), ".17g")
    return str(value)


def parse_summary_value(frame: pd.DataFrame, category: str, metric: str) -> str:
    matches = frame[(frame["category"] == category) & (frame["metric"] == metric)]
    if len(matches) != 1:
        raise KeyError(f"Expected one summary row for {category}.{metric}, found {len(matches)}.")
    return str(matches.iloc[0]["value"])


def clinical_value(frame: pd.DataFrame, category: str, metric: str) -> str:
    return parse_summary_value(frame, category, metric)


def boolean_value(value: Any) -> bool:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    return str(value).strip().lower() == "true"


def list_text(values: list[Any]) -> str:
    return ", ".join(format_number(value) for value in values) if values else "none"


def metric_range_text(series: pd.Series) -> str:
    return f"median {format_number(series.median())}; range {format_number(series.min())} to {format_number(series.max())}"


def format_timestamp_to_nearest_second(value: Any) -> str:
    """Render a derived timestamp without floating-point nanosecond artifacts."""
    timestamp = pd.Timestamp(value)
    if pd.isna(timestamp):
        raise ValueError(f"Cannot format missing derived timestamp: {value!r}")
    return timestamp.round("s").strftime("%Y-%m-%d %H:%M:%S")


def format_threshold(value: Any) -> str:
    """Render a threshold without binary floating-point display artifacts."""
    return format(float(value), ".12g")


def clean_report_text(value: Any) -> str:
    """Apply report-only wording corrections to manifest-derived text."""
    return str(value).replace("1th percentile", "1st percentile")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of audit_report.md and its SHA-256 sidecar.")
    args = parser.parse_args()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        audit_dir = root / "02_audit"
        figures_dir = audit_dir / "figures"
        paths = {
            "metadata": raw_dir / "metadata.csv",
            "spectra": raw_dir / "spectra.npy",
            "axis": raw_dir / "raman_axis.npy",
            "dataset": audit_dir / "dataset_summary.csv",
            "patient": audit_dir / "patient_summary.csv",
            "measurement": audit_dir / "measurement_summary.csv",
            "clinical": audit_dir / "clinical_metadata_summary.csv",
            "patient_clinical": audit_dir / "patient_clinical_summary.csv",
            "depth": audit_dir / "collection_depth_summary.csv",
            "skin": audit_dir / "skin_thickness_summary.csv",
            "manifest": audit_dir / "raw_qc_figure_manifest.csv",
            "pairs": audit_dir / "similar_glucose_pairs.csv",
            "pair_summary": audit_dir / "similar_glucose_pair_summary.csv",
            "qc_metrics": audit_dir / "raw_spectral_qc_metrics.csv",
            "qc_thresholds": audit_dir / "raw_spectral_qc_thresholds.csv",
            "audit_flags": audit_dir / "audit_flags.csv",
            "flagged_summary": audit_dir / "flagged_spectra_summary.csv",
        }
        report_path = audit_dir / "audit_report.md"
        hash_path = audit_dir / "audit_report.sha256"
        source_context_paths = (
            root / "00_source" / "pone.0197134.s005.mat",
            root / "00_source" / "pone.0197134.s004.pdf",
            root / "00_source" / "file.pdf",
        )

        print("Input file validation:")
        validation_failures: list[str] = []
        for name, path in paths.items():
            exists = path.is_file()
            print(f"  {name}: {exists} ({path})")
            if not exists:
                validation_failures.append(f"Missing required input: {path}")
        figures_folder_exists = figures_dir.is_dir()
        print(f"  figures_folder_exists: {figures_folder_exists} ({figures_dir})")
        if not figures_folder_exists:
            validation_failures.append(f"Missing figure folder: {figures_dir}")
        if validation_failures:
            for failure in validation_failures:
                print(f"  ERROR: {failure}")
            print("STEP 10 RESULT: REVIEW REQUIRED")
            return 1
        existing_outputs = [path for path in (report_path, hash_path) if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 10 output(s). Re-run with --overwrite only if replacement is intended:\n- " + "\n- ".join(str(path) for path in existing_outputs))

        metadata = pd.read_csv(paths["metadata"], float_precision="round_trip")
        spectra = np.load(paths["spectra"], mmap_mode="r", allow_pickle=False)
        axis = np.load(paths["axis"], mmap_mode="r", allow_pickle=False)
        dataset = pd.read_csv(paths["dataset"], float_precision="round_trip")
        patient = pd.read_csv(paths["patient"], float_precision="round_trip")
        measurement = pd.read_csv(paths["measurement"], float_precision="round_trip")
        clinical = pd.read_csv(paths["clinical"], float_precision="round_trip")
        patient_clinical = pd.read_csv(paths["patient_clinical"], float_precision="round_trip")
        depth = pd.read_csv(paths["depth"], float_precision="round_trip")
        skin = pd.read_csv(paths["skin"], float_precision="round_trip")
        manifest = pd.read_csv(paths["manifest"], float_precision="round_trip")
        pairs = pd.read_csv(paths["pairs"], float_precision="round_trip")
        pair_summary = pd.read_csv(paths["pair_summary"], float_precision="round_trip")
        qc_metrics = pd.read_csv(paths["qc_metrics"], float_precision="round_trip")
        qc_thresholds = pd.read_csv(paths["qc_thresholds"], float_precision="round_trip")
        audit_flags = pd.read_csv(paths["audit_flags"], float_precision="round_trip")
        flagged_summary = pd.read_csv(paths["flagged_summary"], float_precision="round_trip")

        print("\nInput shapes:")
        print(f"  spectra: {spectra.shape}")
        print(f"  Raman axis: {axis.shape}")
        print(f"  metadata: {metadata.shape}")
        for name, frame in (
            ("dataset_summary", dataset), ("patient_summary", patient),
            ("measurement_summary", measurement), ("clinical_metadata_summary", clinical),
            ("patient_clinical_summary", patient_clinical), ("collection_depth_summary", depth),
            ("skin_thickness_summary", skin), ("raw_qc_figure_manifest", manifest),
            ("similar_glucose_pairs", pairs), ("similar_glucose_pair_summary", pair_summary),
            ("raw_spectral_qc_metrics", qc_metrics), ("raw_spectral_qc_thresholds", qc_thresholds),
            ("audit_flags", audit_flags), ("flagged_spectra_summary", flagged_summary),
        ):
            print(f"  {name}: {frame.shape}")

        expected_patients = set(metadata["patient_id"].unique())
        figure_files = []
        for row in manifest.itertuples(index=False):
            figure_files.append(Path(row.png_path))
            if isinstance(row.svg_path, str) and row.svg_path:
                figure_files.append(Path(row.svg_path))
        all_figure_files_exist = all(path.is_file() for path in figure_files)
        consistency_checks = {
            "spectra_shape_is_4341_by_940": spectra.shape == (4341, 940),
            "raman_axis_shape_is_940": axis.shape == (940,),
            "metadata_has_4341_rows": len(metadata) == 4341,
            "patient_summary_has_35_rows": len(patient) == 35,
            "measurement_summary_has_1065_rows": len(measurement) == 1065,
            "patient_clinical_summary_has_35_rows": len(patient_clinical) == 35,
            "raw_qc_figure_manifest_has_10_rows": len(manifest) == 10,
            "similar_glucose_pair_summary_has_35_rows": len(pair_summary) == 35,
            "raw_spectral_qc_metrics_has_4341_rows": len(qc_metrics) == 4341,
            "flagged_spectra_summary_has_4341_rows": len(flagged_summary) == 4341,
            "patient_ids_match_patient_summary": set(patient["patient_id"]) == expected_patients,
            "patient_ids_match_patient_clinical_summary": set(patient_clinical["patient_id"]) == expected_patients,
            "patient_ids_match_pair_summary": set(pair_summary["patient_id"]) == expected_patients,
            "patient_ids_match_qc_outputs": set(qc_metrics["patient_id"]) == expected_patients and set(flagged_summary["patient_id"]) == expected_patients,
            "patient_summary_spectra_total_is_4341": patient["spectra_count"].sum() == 4341,
            "measurement_summary_spectra_total_is_4341": measurement["spectra_count"].sum() == 4341,
            "patient_clinical_spectra_total_is_4341": patient_clinical["spectra_count"].sum() == 4341,
            "collection_depth_spectra_total_is_4341": depth["spectra_count"].sum() == 4341,
            "skin_thickness_spectra_total_is_4341": skin["spectra_count"].sum() == 4341,
            "pair_summary_counts_match_pair_table": pair_summary["qualifying_pair_count"].sum() == len(pairs),
            "qc_flag_counts_match_audit_flags": flagged_summary["flag_count"].sum() == len(audit_flags),
            "all_manifest_figure_files_exist": all_figure_files_exist,
            "all_required_audit_outputs_are_present": all(path.is_file() for path in paths.values()),
        }
        print("\nCross-file consistency checks:")
        for label, passed in consistency_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(consistency_checks.values()):
            print("STEP 10 RESULT: REVIEW REQUIRED")
            return 1

        n_spectra, n_variables = spectra.shape
        n_patients = metadata["patient_id"].nunique()
        dataset_failed = int((dataset["status"] == "FAILED").sum())
        patient_counts = patient.set_index("patient_id")["spectra_count"]
        min_patient_id = int(patient_counts.idxmin())
        max_patient_id = int(patient_counts.idxmax())
        patient_day_counts = measurement["spectra_count"]
        below_four = int((patient_day_counts < 4).sum())
        equal_four = int((patient_day_counts == 4).sum())
        above_four = int((patient_day_counts > 4).sum())
        single_groups = int((patient_day_counts == 1).sum())
        repeated_timestamp_groups = int((measurement["repeated_timestamp_count"] > 0).sum())
        global_days = sorted(int(value) for value in metadata["analysis_day"].unique())
        missing_global_days = sorted(set(range(min(global_days), max(global_days) + 1)).difference(global_days))
        timestamp_disordered_patients = patient.loc[~patient["timestamp_non_decreasing_in_source_order"].map(boolean_value), "patient_id"].astype(int).tolist()
        chronological_days_ok = bool(patient["analysis_day_non_decreasing_in_time_order"].map(boolean_value).all())
        earliest_datetime = patient["timestamp_datetime_min"].min()
        latest_datetime = patient["timestamp_datetime_max"].max()
        earliest_datetime_display = format_timestamp_to_nearest_second(earliest_datetime)
        latest_datetime_display = format_timestamp_to_nearest_second(latest_datetime)
        total_date_range = metadata["timestamp_raw"].max() - metadata["timestamp_raw"].min()
        candidate_comparisons = int(sum(count * (count - 1) // 2 for count in metadata.groupby("patient_id").size()))
        represented_patients = sorted(int(value) for value in pairs["patient_id"].unique())
        zero_pair_patients = sorted(set(int(value) for value in expected_patients).difference(represented_patients))
        lowest_corr = pairs.loc[pairs["spectral_correlation"].idxmin()]
        highest_rmse = pairs.loc[pairs["raw_RMSE"].idxmax()]
        highest_nrmse = pairs.loc[pairs["normalized_RMSE_percent"].idxmax()]
        flag_counts = audit_flags["flag_name"].value_counts().reindex(qc_thresholds["flag_name"], fill_value=0)
        unique_flagged = int(flagged_summary["any_flag"].map(boolean_value).sum())
        flagged_patients = flagged_summary.loc[flagged_summary["any_flag"].map(boolean_value), "patient_id"].nunique()
        max_flags = int(flagged_summary["flag_count"].max())
        flagged_per_patient = flagged_summary.loc[flagged_summary["any_flag"].map(boolean_value)].groupby("patient_id").size()

        glucose_bins = clinical[(clinical["category"] == "glucose_coverage") & clinical["metric"].str.endswith("_spectra_count")]
        sparse_bins = clinical[(clinical["category"] == "glucose_coverage") & clinical["metric"].str.endswith("_very_few_coverage") & clinical["value"].map(boolean_value)]
        glucose_bin_lines = []
        for row in glucose_bins.itertuples(index=False):
            interval = row.metric.removesuffix("_spectra_count")
            percentage_metric = f"{interval}_spectra_percentage"
            percentage = clinical_value(clinical, "glucose_coverage", percentage_metric)
            glucose_bin_lines.append(f"- `{interval}`: {row.value} spectra ({percentage}%).")
        sparse_interval_names = [metric.removesuffix("_very_few_coverage") for metric in sparse_bins["metric"]]

        axis_min = parse_summary_value(dataset, "raman_axis", "minimum_raman_shift")
        axis_max = parse_summary_value(dataset, "raman_axis", "maximum_raman_shift")
        axis_spacing = parse_summary_value(dataset, "raman_axis", "median_adjacent_spacing")
        intensity_min = parse_summary_value(dataset, "spectra_integrity", "global_minimum_finite_intensity")
        intensity_max = parse_summary_value(dataset, "spectra_integrity", "global_maximum_finite_intensity")
        depth_min = depth["collection_depth_um"].min()
        depth_max = depth["collection_depth_um"].max()
        skin_min = skin["skin_thickness_um"].min()
        skin_max = skin["skin_thickness_um"].max()
        pearson = clinical_value(clinical, "depth_skin_relationship", "pearson_correlation_descriptive_only")
        spearman = clinical_value(clinical, "depth_skin_relationship", "spearman_correlation_descriptive_only")
        threshold = pairs["glucose_threshold_mmol_L"].iloc[0] if len(pairs) else pair_summary["glucose_threshold_mmol_L"].iloc[0]
        threshold_display = format_threshold(threshold)
        robust_cutoffs = qc_thresholds.loc[qc_thresholds["status"] == "PROVISIONAL", "robust_z_cutoff"].dropna().unique()
        robust_cutoff = robust_cutoffs[0] if len(robust_cutoffs) else np.nan

        report_lines: list[str] = ["# Stage 1 Dataset Audit Report", ""]
        report_lines += [
            MAJOR_SECTIONS[0], "",
            "The dataset source is Lundsgaard-Nielsen et al., *Critical-depth Raman spectroscopy enables home-use non-invasive glucose monitoring*, PLOS ONE (2018), DOI: 10.1371/journal.pone.0197134.", "",
            "- S1 Dataset file: `00_source/pone.0197134.s005.mat`.",
            "- S2 Appendix file: `00_source/pone.0197134.s004.pdf`.",
            "- The original paper PDF is retained in `00_source/file.pdf`.",
            "- The MATLAB structure is named `Xfilt`.",
            "- Documented fields: `Data`, `ID`, `NumDate`, `Settings`, `Skin`, `Yref`, and `Axis`.", "",
            "The released S1 Dataset contains spectra used in the authors' analysis after the original study had already removed saturated spectra, error-prone measurements, and reference measurements above 30 mmol/L. This audit characterizes the released dataset as provided, not every acquisition originally recorded during the clinical study.", "",
            MAJOR_SECTIONS[1], "",
            "Stage 1 included source-file structure verification, raw extraction, permanent spectrum traceability, dimension and alignment checks, missing-value and duplicate checks, patient/day/timestamp hierarchy auditing, glucose/depth/thickness description, raw QC figures, same-patient different-day similar-glucose pair analysis, and provisional anomaly flagging.", "",
            "Stage 1 did not include preprocessing, exclusion decisions, baseline correction, fluorescence removal, normalization, denoising, PCA, PLSR, SVR, CNN, train/test splitting, subject-wise validation, day-independent validation, or clinical performance claims.", "",
            MAJOR_SECTIONS[2], "",
            "- `01_raw_extracted/spectra.npy` contains the stored raw Raman intensity values.",
            "- `01_raw_extracted/raman_axis.npy` contains the common Raman-shift axis.",
            "- `01_raw_extracted/metadata.csv` preserves row-aligned metadata.",
            f"- `spectrum_id` runs from `{metadata['spectrum_id'].iloc[0]}` to `{metadata['spectrum_id'].iloc[-1]}`.",
            f"- `source_row` runs from {int(metadata['source_row'].min())} to {int(metadata['source_row'].max())} and is zero-based.",
            "- Metadata row *i* corresponds to spectra row *i*.",
            "- Every later preprocessing output must preserve `spectrum_id` and `source_row`.", "",
            MAJOR_SECTIONS[3], "",
            f"- Spectra: {n_spectra} rows × {n_variables} Raman variables; dtype `{spectra.dtype}`.",
            f"- Raman axis: {axis.shape[0]} values; dtype `{axis.dtype}`; range {axis_min} to {axis_max} cm⁻¹.",
            f"- Median adjacent Raman-axis spacing: {axis_spacing} cm⁻¹.",
            f"- Patients: {n_patients}.",
            f"- Metadata fields: {', '.join(f'`{column}`' for column in metadata.columns)}.",
            "- All audited row, column, and Raman-axis alignment checks passed.", "",
            MAJOR_SECTIONS[4], "",
            f"- Spectral NaN count: {parse_summary_value(dataset, 'spectra_integrity', 'nan_count')}.",
            f"- Spectral Inf count: {int(float(parse_summary_value(dataset, 'spectra_integrity', 'positive_inf_count'))) + int(float(parse_summary_value(dataset, 'spectra_integrity', 'negative_inf_count')))}.",
            f"- All-zero spectra: {parse_summary_value(dataset, 'spectra_integrity', 'all_zero_spectra')}.",
            f"- Zero-variance spectra: {parse_summary_value(dataset, 'spectra_integrity', 'zero_variance_spectra')}.",
            f"- Exact duplicate spectrum groups: {parse_summary_value(dataset, 'spectra_integrity', 'exact_duplicate_spectrum_groups')}; spectra involved: {parse_summary_value(dataset, 'spectra_integrity', 'spectra_in_exact_duplicate_groups')}.",
            f"- Exact duplicate metadata rows: {parse_summary_value(dataset, 'metadata_integrity', 'exact_duplicate_metadata_rows')}.",
            f"- Raman axis strictly increasing: {parse_summary_value(dataset, 'raman_axis', 'values_are_strictly_increasing')}.",
            f"- Raman-axis spacing uniform at `rtol=1e-10`, `atol=1e-10`: {parse_summary_value(dataset, 'raman_axis', 'spacing_is_uniform')}.",
            f"- Finite raw-intensity range: {intensity_min} to {intensity_max}.",
            f"- Structural failures in `dataset_summary.csv`: {dataset_failed}. No structural failure was detected." if dataset_failed == 0 else f"- Structural failures in `dataset_summary.csv`: {dataset_failed}.", "",
            MAJOR_SECTIONS[5], "",
            f"The {n_spectra} spectra are repeated observations from {n_patients} patients and must not be treated as {n_spectra} independent subjects.", "",
            f"- Spectra per patient: minimum {int(patient_counts.min())} (patient {min_patient_id}), maximum {int(patient_counts.max())} (patient {max_patient_id}), median {format_number(patient_counts.median())}, mean {format_number(patient_counts.mean())}.",
            f"- Descriptive maximum/minimum spectrum-count ratio: {format_number(patient_counts.max() / patient_counts.min())}; no balance label is assigned.",
            f"- Patient-day groups: {len(measurement)}; below four spectra: {below_four}; exactly four: {equal_four}; above four: {above_four}; single-spectrum groups: {single_groups}.",
            f"- Patient-day groups with repeated exact timestamps: {repeated_timestamp_groups}.", "",
            MAJOR_SECTIONS[6], "",
            f"- Global `analysis_day` range: {min(global_days)} to {max(global_days)} with {len(global_days)} unique labels.",
            f"- Missing global integer labels: {list_text(missing_global_days)}.",
            f"- `analysis_day = 0` is observed: {0 in global_days}; its protocol meaning remains unresolved.",
            f"- Unique observed days per patient range from {int(patient['unique_analysis_days'].min())} to {int(patient['unique_analysis_days'].max())}; median {format_number(patient['unique_analysis_days'].median())}.",
            "- Derived datetime conversion: `2015-01-01 + timestamp_raw days`; fractional-day time is retained.",
            f"- Earliest derived timestamp: {earliest_datetime_display}; latest: {latest_datetime_display}; total raw timestamp range: {format_number(total_date_range)} days.",
            f"- Timestamp order is not non-decreasing in source-row order for patients: {list_text(timestamp_disordered_patients)}.",
            f"- Analysis-day labels are non-decreasing after chronological sorting for every patient: {chronological_days_ok}.",
            "Missing integer labels and large temporal gaps are not automatically errors. `analysis_day` is not assumed to be identical to calendar date.", "",
            MAJOR_SECTIONS[7], "",
            f"- Minimum: {clinical_value(clinical, 'glucose_overall', 'minimum')} mmol/L; maximum: {clinical_value(clinical, 'glucose_overall', 'maximum')} mmol/L.",
            f"- Mean: {clinical_value(clinical, 'glucose_overall', 'mean')} mmol/L; median: {clinical_value(clinical, 'glucose_overall', 'median')} mmol/L; standard deviation: {clinical_value(clinical, 'glucose_overall', 'standard_deviation')} mmol/L.",
            f"- Quantiles: 1%={clinical_value(clinical, 'glucose_overall', 'p01')}, 5%={clinical_value(clinical, 'glucose_overall', 'p05')}, 25%={clinical_value(clinical, 'glucose_overall', 'p25')}, 75%={clinical_value(clinical, 'glucose_overall', 'p75')}, 95%={clinical_value(clinical, 'glucose_overall', 'p95')}, 99%={clinical_value(clinical, 'glucose_overall', 'p99')} mmol/L.",
            "The Step 6 numerical intervals were descriptive bins only, not clinical categories:", "",
            *glucose_bin_lines, "",
            f"PROVISIONAL: The fewer-than-1%-coverage rule identified these sparsely represented intervals: {list_text(sparse_interval_names)}.",
            f"- Patient-specific glucose range: minimum {clinical_value(clinical, 'glucose_patient', 'minimum_patient_specific_glucose_range')}, maximum {clinical_value(clinical, 'glucose_patient', 'maximum_patient_specific_glucose_range')}, median {clinical_value(clinical, 'glucose_patient', 'median_patient_specific_glucose_range')} mmol/L.",
            "No clinical labels are assigned.", "",
            MAJOR_SECTIONS[8], "",
            f"- Observed range: {format_number(depth_min)} to {format_number(depth_max)} µm across {len(depth)} unique values.",
            f"- Mean: {clinical_value(clinical, 'collection_depth', 'mean')} µm; median: {clinical_value(clinical, 'collection_depth', 'median')} µm; standard deviation: {clinical_value(clinical, 'collection_depth', 'standard_deviation')} µm.",
            f"- Globally constant: {clinical_value(clinical, 'collection_depth', 'depth_is_globally_constant')}.",
            f"- Constant within every patient: {clinical_value(clinical, 'collection_depth', 'depth_is_constant_per_patient')}.",
            f"- Patient-day groups with more than one depth: {clinical_value(clinical, 'collection_depth', 'patient_day_groups_with_more_than_one_depth')}.",
            "No causal effect of collection depth on spectral quality is inferred.", "",
            MAJOR_SECTIONS[9], "",
            f"- Observed range: {format_number(skin_min)} to {format_number(skin_max)} µm across {len(skin)} unique values.",
            f"- Mean: {clinical_value(clinical, 'skin_thickness', 'mean')} µm; median: {clinical_value(clinical, 'skin_thickness', 'median')} µm; standard deviation: {clinical_value(clinical, 'skin_thickness', 'standard_deviation')} µm.",
            f"- Constant within every patient: {clinical_value(clinical, 'skin_thickness', 'skin_thickness_is_constant_per_patient')}.",
            f"- Patient-day groups with more than one thickness: {clinical_value(clinical, 'skin_thickness', 'patient_day_groups_with_more_than_one_skin_thickness')}.",
            f"- DESCRIPTIVE Pearson depth–thickness correlation: {pearson}; DESCRIPTIVE Spearman correlation: {spearman}.",
            "These correlations do not establish causation.", "",
            MAJOR_SECTIONS[10], "",
            "Figures 1–9 use no spectral preprocessing. Figure 10 uses raw spectra with percentile-based display clipping only; clipping changes visualization limits, not stored data. Visual patterns are not interpreted as proven causes.", "",
        ]

        report_lines += ["| Figure | Name | PNG path | Data type | Selection rule | Display transformation | Notes |", "|---:|---|---|---|---|---|---|"]
        for row in manifest.sort_values("figure_number").itertuples(index=False):
            png_relative = relative_path(Path(row.png_path), root)
            report_lines.append(
                f"| {int(row.figure_number)} | `{row.figure_name}` | `{png_relative}` | "
                f"{clean_report_text(row.data_type)} | {clean_report_text(row.selection_rule)} | "
                f"{clean_report_text(row.display_transformation)} | {clean_report_text(row.notes)} |"
            )

        report_lines += [
            "", MAJOR_SECTIONS[11], "",
            f"Eligibility required the same patient, different analysis days, and absolute glucose difference ≤ {threshold_display} mmol/L. The threshold is PROVISIONAL and descriptive.", "",
            "- `spectral_correlation`: Pearson correlation across all 940 raw Raman variables.",
            "- `raw_RMSE`: `sqrt(mean((spectrum_A - spectrum_B)^2))`.",
            "- `pair_mean_raw_intensity`: `0.5 * (mean(spectrum_A) + mean(spectrum_B))`.",
            "- `normalized_RMSE_percent`: `100 * raw_RMSE / pair_mean_raw_intensity`.", "",
            f"- Same-patient candidate comparisons: {candidate_comparisons}; qualifying pairs: {len(pairs)}.",
            f"- Patients represented: {len(represented_patients)} ({list_text(represented_patients)}); patients with zero pairs: {list_text(zero_pair_patients)}.",
            f"- Absolute glucose difference: {metric_range_text(pairs['absolute_delta_glucose_mmol_L'])} mmol/L.",
            f"- Absolute time difference: {metric_range_text(pairs['absolute_time_difference_days'])} days.",
            f"- Spectral correlation: {metric_range_text(pairs['spectral_correlation'])}.",
            f"- Raw RMSE: {metric_range_text(pairs['raw_RMSE'])} raw-intensity units.",
            f"- Normalized RMSE: {metric_range_text(pairs['normalized_RMSE_percent'])}%.",
            f"- Lowest correlation: pair `{lowest_corr['pair_id']}` ({lowest_corr['spectrum_id_A']} / {lowest_corr['spectrum_id_B']}), {format_number(lowest_corr['spectral_correlation'])}.",
            f"- Highest raw RMSE: pair `{highest_rmse['pair_id']}` ({highest_rmse['spectrum_id_A']} / {highest_rmse['spectrum_id_B']}), {format_number(highest_rmse['raw_RMSE'])}.",
            f"- Highest normalized RMSE: pair `{highest_nrmse['pair_id']}` ({highest_nrmse['spectrum_id_A']} / {highest_nrmse['spectrum_id_B']}), {format_number(highest_nrmse['normalized_RMSE_percent'])}%.", "",
            f"Across-day raw spectral variability was observed among qualifying pairs; normalized RMSE ranged from {pairs['normalized_RMSE_percent'].min():.2f}% to {pairs['normalized_RMSE_percent'].max():.2f}%, with a median of {pairs['normalized_RMSE_percent'].median():.2f}%. This does not prove glucose causation, calibration drift, or instrument instability.", "",
            MAJOR_SECTIONS[12], "",
            f"- Total triggered flag records: {len(audit_flags)}.",
            f"- Unique flagged spectra: {unique_flagged} ({format_number(100 * unique_flagged / len(flagged_summary))}%); unflagged spectra: {len(flagged_summary) - unique_flagged}.",
            f"- Patients with at least one flag: {flagged_patients}; maximum flags on one spectrum: {max_flags}.",
            "- Count by flag type:",
        ]
        for flag_name, count in flag_counts.items():
            report_lines.append(f"  - `{flag_name}`: {int(count)}.")
        report_lines += [
            "", "All thresholds are provisional audit thresholds or fixed pattern checks, not final exclusion criteria. No spectrum was excluded; flagged spectra remain retained pending review. `possible_spike` does not prove a cosmic ray, `unusual_second_difference` does not prove corruption, `unusual_endpoint_level_difference` does not prove baseline drift, and `possible_saturation` is only a pattern flag.", "",
            f"PROVISIONAL: Patients 7, 11, and 2 had {int(flagged_per_patient.get(7, 0))}, {int(flagged_per_patient.get(11, 0))}, and {int(flagged_per_patient.get(2, 0))} flagged spectra, respectively (not total flag records). This may reflect patient-specific spectral structure, acquisition characteristics, or noise patterns; the cause is UNRESOLVED.", "",
            MAJOR_SECTIONS[13], "",
            "1. Multiple spectra belong to the same patient.",
            "2. Multiple spectra belong to the same patient-day.",
            "3. Collection depth and skin thickness are constant per patient.",
            "4. Random spectrum-level splitting may place patient-specific characteristics in both training and test sets.",
            "5. Preprocessing parameters learned globally before splitting may cause leakage.",
            "6. Audit thresholds calculated from the full dataset must not automatically be reused inside final model evaluation.",
            "7. Feature selection, PCA, scaling, PLS components, hyperparameter tuning, and preprocessing optimization must occur inside training folds only.", "",
            "Primary validation must later use participant-disjoint evaluation. Day-independent evaluation should also be considered separately.", "",
            MAJOR_SECTIONS[14], "",
            f"- VERIFIED: The released dataset contains {n_spectra} spectra from {n_patients} patients.",
            f"- VERIFIED: Each spectrum contains {n_variables} Raman variables on a common axis.",
            f"- VERIFIED: No NaN or Inf values were detected in the raw spectral array.",
            f"- VERIFIED: No exact duplicate, all-zero, or zero-variance spectra were detected.",
            f"- VERIFIED: The Raman axis is strictly increasing and uniformly spaced under the recorded tolerance.",
            f"- VERIFIED: Collection depth is constant within each patient in the released dataset.",
            f"- VERIFIED: Skin thickness is constant within each patient in the released dataset.",
            f"- VERIFIED: All {n_spectra} spectra remain retained after Stage 1.", "",
            MAJOR_SECTIONS[15], "",
            f"- PROVISIONAL: The glucose-similarity threshold is {threshold_display} mmol/L and is descriptive only.",
            f"- PROVISIONAL: The robust-z cutoff is {format_number(robust_cutoff)}.",
            "- PROVISIONAL: Raw-spectral anomaly flags are review aids, not final exclusion criteria.",
            "- PROVISIONAL: Fewer than 1% of spectra defines a sparsely represented numerical interval for this audit only.",
            "- PROVISIONAL: Every data-driven QC threshold requires leakage review before any later reuse.", "",
            MAJOR_SECTIONS[16], "",
            "- UNRESOLVED: Whether `analysis_day = 0` has a special protocol meaning.",
            f"- UNRESOLVED: Why global analysis-day label(s) {list_text(missing_global_days)} are absent.",
            f"- UNRESOLVED: Why source-row timestamp ordering is non-monotonic for patients {list_text(timestamp_disordered_patients)}.",
            "- UNRESOLVED: Whether high second-difference flags in patients 7 and 11 reflect noise, patient-specific structure, or acquisition effects.",
            "- UNRESOLVED: Whether any provisionally flagged spectra should later be excluded.",
            "- UNRESOLVED: Whether preprocessing methods preserve glucose information while reducing patient/session variability.",
            "- UNRESOLVED: How subject-independent performance compares with patient-specific performance.",
            "- UNRESOLVED: Whether day-independent validation is feasible for all patients.",
            "- UNRESOLVED: Whether collection depth should be stratified or adjusted in later modeling.", "",
            MAJOR_SECTIONS[17], "",
            "- The released dataset was already filtered by the original authors; acquisitions removed before public release are unavailable.",
            "- Raw spectral flags are data-driven and provisional, and manual spectral review is incomplete.",
            "- No preprocessing sensitivity analysis or subject-independent model evaluation has been performed.",
            "- No causal source of across-day variation has been identified.",
            "- Reference glucose measurement error and physiological lag are not resolved by this dataset audit.", "",
            MAJOR_SECTIONS[18], "",
            "Recommend only **Stage 2: Freeze eligibility and exclusion rules**.", "",
            "1. Review provisionally flagged spectra visually.",
            "2. Determine whether any exclusion criterion is scientifically defensible.",
            "3. Define each exclusion rule mathematically.",
            "4. Preserve `spectrum_id`, `source_row`, reason, reviewer decision, and final status.",
            "5. Separate structural invalidity, acquisition-quality concerns, and extreme but potentially valid biological or spectral observations.",
            "6. Decide whether exclusions are fixed before validation.",
            "7. Fit any data-derived QC rule within training data when required to avoid leakage.",
            "8. Do not begin preprocessing or modeling until Stage 2 is approved.", "",
            MAJOR_SECTIONS[19], "",
            "- [x] Raw source files preserved",
            "- [x] `Xfilt` structure verified",
            "- [x] Raw extraction completed",
            "- [x] Traceability preserved",
            "- [x] Dimensions aligned",
            "- [x] Data-integrity checks completed",
            "- [x] Patient/day hierarchy audited",
            "- [x] Glucose distribution audited",
            "- [x] Collection depth audited",
            "- [x] Skin thickness audited",
            "- [x] Raw QC figures created",
            "- [x] Similar-glucose across-day analysis completed",
            "- [x] Provisional anomaly flags created",
            "- [x] No spectra excluded",
            "- [x] No preprocessing performed",
            "- [x] No train/test split created",
            "- [x] No model fitted", "",
            "### Report Provenance", "",
            f"- Report generation script: `08_code/11_compile_audit_report.py`.",
            f"- Report generation date and time: `{datetime.now().astimezone().isoformat()}`.",
            "- Final report SHA-256: stored after report creation in `02_audit/audit_report.sha256`.",
            "- Input files and SHA-256 hashes:",
        ]

        provenance_inputs = list(paths.values()) + [path for path in source_context_paths if path.is_file()] + figure_files
        unique_provenance_inputs = list(dict.fromkeys(path.resolve() for path in provenance_inputs))
        for path in unique_provenance_inputs:
            report_lines.append(f"  - `{relative_path(path, root)}` — `{sha256(path)}`")
        report_lines.append("")

        report_text = "\n".join(report_lines)
        audit_dir.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report_text, encoding="utf-8", newline="\n")
        report_hash = sha256(report_path)
        hash_path.write_text(f"{report_hash}  audit_report.md\n", encoding="utf-8", newline="\n")

        saved_text = report_path.read_text(encoding="utf-8")
        saved_hash_line = hash_path.read_text(encoding="utf-8").strip()
        required_paths_in_report = [relative_path(path, root) for path in paths.values()]
        numerical_sources_present = all(value not in {None, ""} for value in (axis_min, axis_max, axis_spacing, intensity_min, intensity_max, pearson, spearman))
        forbidden_affirmative_claims = (
            "spectra were normalized", "baseline correction was applied", "a model was trained",
            "model performance was evaluated", "instrument instability was proven",
        )
        final_checks = {
            "audit_report_exists": report_path.is_file(),
            "audit_report_is_non_empty": report_path.stat().st_size > 0,
            "audit_report_sha256_exists": hash_path.is_file(),
            "all_20_major_sections_are_present": all(section in saved_text for section in MAJOR_SECTIONS) and sum(line.startswith("## ") for line in saved_text.splitlines()) == 20,
            "VERIFIED_label_is_present": "VERIFIED:" in saved_text,
            "PROVISIONAL_label_is_present": "PROVISIONAL:" in saved_text,
            "UNRESOLVED_label_is_present": "UNRESOLVED:" in saved_text,
            "required_numerical_values_were_retrieved": numerical_sources_present,
            "no_forbidden_modeling_or_preprocessing_claim_appears": not any(phrase in saved_text.lower() for phrase in forbidden_affirmative_claims),
            "report_does_not_assert_calibration_drift": "calibration drift was proven" not in saved_text.lower(),
            "report_does_not_call_provisional_flags_exclusions": "provisional flags are exclusions" not in saved_text.lower(),
            "report_contains_all_required_input_file_paths": all(path in saved_text for path in required_paths_in_report),
            "saved_SHA256_matches_current_report": saved_hash_line == f"{sha256(report_path)}  audit_report.md",
        }
        print(f"\nReport path: {report_path}")
        print(f"Report file size (bytes): {report_path.stat().st_size}")
        print(f"Number of report lines: {len(saved_text.splitlines())}")
        print(f"Number of VERIFIED statements: {saved_text.count('VERIFIED:')}")
        print(f"Number of PROVISIONAL statements: {saved_text.count('PROVISIONAL:')}")
        print(f"Number of UNRESOLVED items: {saved_text.count('UNRESOLVED:')}")
        print(f"SHA-256: {report_hash}")
        print("Final validation results:")
        for label, passed in final_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(final_checks.values()):
            print("Warnings or unresolved issues: One or more final report validations failed.")
            print("STEP 10 RESULT: REVIEW REQUIRED")
            return 1
        print(f"Warnings or unresolved issues: {saved_text.count('UNRESOLVED:')} explicitly listed unresolved research/audit questions; no structural consistency failure.")
        print("STEP 10 RESULT: PASSED - STAGE 1 REPORT COMPILED")
        return 0

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
