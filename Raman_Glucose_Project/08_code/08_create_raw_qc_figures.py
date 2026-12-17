"""Step 7: create deterministic raw Raman quality-control figures with Matplotlib."""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt


METADATA_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
    "glucose_mmol_L", "collection_depth_um", "skin_thickness_um",
)
MANIFEST_COLUMNS = (
    "figure_number", "figure_name", "png_path", "svg_path", "data_type",
    "selection_rule", "patient_ids", "spectrum_ids", "display_transformation", "notes",
)
FIGURE_BASENAMES = (
    "01_spectra_per_patient",
    "02_analysis_days_per_patient",
    "03_spectra_per_patient_day_distribution",
    "04_glucose_distribution",
    "05_patient_glucose_ranges",
    "06_collection_depth_distribution",
    "07_skin_thickness_distribution",
    "08_representative_raw_spectra_across_patients",
    "09_same_patient_across_days",
    "10_raw_spectral_heatmap",
)


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable raw extraction directory."""
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate project root containing 01_raw_extracted/.")


def file_hash(path: Path) -> str:
    """Return a SHA-256 hash for a read-only input integrity check."""
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        while block := file_handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def is_integer_sequential(series: pd.Series) -> bool:
    """Return True when a complete series equals zero-based row indices in order."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.isna().any():
        return False
    values = numeric.to_numpy(dtype=float)
    return bool(np.isfinite(values).all() and np.equal(values, np.floor(values)).all() and np.array_equal(values.astype(np.int64), np.arange(len(values))))


@dataclass
class Reporter:
    """Collect structural failures and print requested True/False checks."""

    failures: list[str] = field(default_factory=list)

    def check(self, label: str, passed: bool, notes: str = "") -> None:
        print(f"  {label}: {passed}" + (f" ({notes})" if notes else ""))
        if not passed:
            self.failures.append(f"{label}: {notes}".rstrip(": "))


def save_figure(figure: plt.Figure, png_path: Path, svg_path: Path | None = None) -> None:
    """Save a publication-quality PNG and, when requested, a vector SVG."""
    figure.tight_layout()
    figure.savefig(png_path, dpi=300, bbox_inches="tight")
    if svg_path is not None:
        figure.savefig(svg_path, bbox_inches="tight")
    plt.close(figure)


def selected_patient_positions(patient_ids: list[int], count: int) -> list[int]:
    """Choose unique rounded positions from sorted IDs at approximately even spacing."""
    positions = np.round(np.linspace(0, len(patient_ids) - 1, count)).astype(int)
    return [patient_ids[index] for index in dict.fromkeys(positions)]


def nearest_median_row(group: pd.DataFrame) -> pd.Series:
    """Select timestamp nearest its group median, then the smallest source_row on ties."""
    median_timestamp = group["timestamp_raw"].median()
    return group.assign(_distance=(group["timestamp_raw"] - median_timestamp).abs()).sort_values(
        ["_distance", "source_row"], kind="stable"
    ).iloc[0]


def add_manifest_row(
    rows: list[dict[str, str]],
    number: int,
    basename: str,
    figure_dir: Path,
    data_type: str,
    selection_rule: str,
    patient_ids: list[int] | None,
    spectrum_ids: list[str] | None,
    display_transformation: str,
    notes: str,
) -> None:
    """Append one complete, explicit manifest record."""
    png_path = (figure_dir / f"{basename}.png").resolve()
    svg_path = (figure_dir / f"{basename}.svg").resolve() if number < 10 else None
    rows.append({
        "figure_number": str(number), "figure_name": basename,
        "png_path": str(png_path), "svg_path": str(svg_path) if svg_path else "",
        "data_type": data_type, "selection_rule": selection_rule,
        "patient_ids": ";".join(str(value) for value in patient_ids or []),
        "spectrum_ids": ";".join(spectrum_ids or []),
        "display_transformation": display_transformation, "notes": notes,
    })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly permit replacement of Step 7 figures and manifest.")
    args = parser.parse_args()
    reporter = Reporter()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        spectra_path = raw_dir / "spectra.npy"
        axis_path = raw_dir / "raman_axis.npy"
        metadata_path = raw_dir / "metadata.csv"
        figure_dir = root / "02_audit" / "figures"
        manifest_path = root / "02_audit" / "raw_qc_figure_manifest.csv"
        png_paths = [figure_dir / f"{basename}.png" for basename in FIGURE_BASENAMES]
        svg_paths = [figure_dir / f"{basename}.svg" for basename in FIGURE_BASENAMES[:9]]
        all_outputs = [*png_paths, *svg_paths, manifest_path]
        raw_paths = (spectra_path, axis_path, metadata_path)
        raw_hashes_before = {path: file_hash(path) for path in raw_paths if path.is_file()}

        print("Input files:")
        for path in raw_paths:
            print(f"  {path}")
            print(f"    Exists: {path.is_file()}")
            print(f"    File size (bytes): {path.stat().st_size if path.is_file() else 'N/A'}")
        if not all(path.is_file() for path in raw_paths):
            raise FileNotFoundError("One or more required raw input files are missing.")
        existing_outputs = [path for path in all_outputs if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError("Refusing to overwrite existing Step 7 output(s). Re-run with --overwrite only if replacement is intended:\n- " + "\n- ".join(str(path) for path in existing_outputs))

        spectra = np.load(spectra_path, mmap_mode="r", allow_pickle=False)
        raman_axis = np.load(axis_path, mmap_mode="r", allow_pickle=False)
        metadata = pd.read_csv(metadata_path, float_precision="round_trip")
        print("\nInput shapes:")
        print(f"  spectra: {spectra.shape}")
        print(f"  raman_axis: {raman_axis.shape}")
        print(f"  metadata: {metadata.shape}")
        print("\nInput validation:")
        reporter.check("spectra_shape_is_4341_by_940", spectra.shape == (4341, 940))
        reporter.check("raman_axis_shape_is_940", raman_axis.shape == (940,))
        reporter.check("metadata_has_4341_rows", len(metadata) == 4341)
        reporter.check("metadata_row_count_equals_spectra_row_count", len(metadata) == spectra.shape[0])
        reporter.check("raman_axis_length_equals_spectral_column_count", raman_axis.size == spectra.shape[1])
        reporter.check("source_row_is_sequential_0_to_N_minus_1", "source_row" in metadata and is_integer_sequential(metadata["source_row"]))
        reporter.check("spectrum_id_is_unique", "spectrum_id" in metadata and metadata["spectrum_id"].is_unique)
        reporter.check("all_required_metadata_columns_are_present", set(METADATA_COLUMNS).issubset(metadata.columns))
        reporter.check("spectra_contains_no_nan_or_inf", bool(np.isfinite(spectra).all()))
        reporter.check("raman_axis_contains_no_nan_or_inf", bool(np.isfinite(raman_axis).all()))
        if reporter.failures:
            raise ValueError("Input validation failed; no Step 7 output files were created.")

        figure_dir.mkdir(parents=True, exist_ok=True)
        print(f"\nOutput directory: {figure_dir.resolve()}")
        patient_counts = metadata.groupby("patient_id", sort=True).size()
        patient_ids = [int(value) for value in patient_counts.index]
        patient_day_counts = metadata.groupby(["patient_id", "analysis_day"], sort=True).size()
        unique_day_counts = metadata.groupby("patient_id", sort=True)["analysis_day"].nunique()
        manifest_rows: list[dict[str, str]] = []

        # Figure 1: spectra per patient.
        fig, ax = plt.subplots(figsize=(10, 5))
        median_spectra = patient_counts.median()
        ax.bar(patient_ids, patient_counts.to_numpy(), color="tab:blue")
        ax.axhline(median_spectra, color="tab:red", linestyle="--", linewidth=1.5, label=f"Median = {median_spectra:g}")
        ax.set(title="Spectra per patient", xlabel="Patient ID", ylabel="Number of spectra")
        ax.set_xticks(patient_ids)
        ax.legend()
        save_figure(fig, png_paths[0], svg_paths[0])
        print(f"Created: {png_paths[0].name}, {svg_paths[0].name}")
        add_manifest_row(manifest_rows, 1, FIGURE_BASENAMES[0], figure_dir, "raw metadata counts", "All patient IDs sorted numerically; one bar per patient.", patient_ids, None, "none", f"Median spectra count = {median_spectra:g}; no balance classification is applied.")

        # Figure 2: observed analysis days per patient.
        fig, ax = plt.subplots(figsize=(10, 5))
        median_days = unique_day_counts.median()
        ax.bar(patient_ids, unique_day_counts.to_numpy(), color="tab:orange")
        ax.axhline(median_days, color="tab:red", linestyle="--", linewidth=1.5, label=f"Median = {median_days:g}")
        ax.set(title="Observed analysis days per patient", xlabel="Patient ID", ylabel="Number of unique analysis days")
        ax.set_xticks(patient_ids)
        ax.legend()
        save_figure(fig, png_paths[1], svg_paths[1])
        print(f"Created: {png_paths[1].name}, {svg_paths[1].name}")
        add_manifest_row(manifest_rows, 2, FIGURE_BASENAMES[1], figure_dir, "raw metadata counts", "All patient IDs sorted numerically; analysis_day = 0 retained.", patient_ids, None, "none", f"Median observed analysis-day count = {median_days:g}.")

        # Figure 3: spectra per patient-day distribution.
        min_count, max_count = int(patient_day_counts.min()), int(patient_day_counts.max())
        count_bins = np.arange(min_count - 0.5, max_count + 1.5, 1)
        below_four, equal_four, above_four = int((patient_day_counts < 4).sum()), int((patient_day_counts == 4).sum()), int((patient_day_counts > 4).sum())
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.hist(patient_day_counts.to_numpy(), bins=count_bins, color="tab:green", edgecolor="black")
        ax.set(title="Spectra per patient-day distribution", xlabel="Spectra per patient-day", ylabel="Number of patient-day groups")
        ax.set_xticks(range(min_count, max_count + 1))
        ax.legend([f"<4: {below_four}; =4: {equal_four}; >4: {above_four}"], title="Study-protocol reference only")
        save_figure(fig, png_paths[2], svg_paths[2])
        print(f"Created: {png_paths[2].name}, {svg_paths[2].name}")
        add_manifest_row(manifest_rows, 3, FIGURE_BASENAMES[2], figure_dir, "raw metadata counts", "All unique patient_id + analysis_day groups; integer-centered histogram.", patient_ids, None, "none", f"Groups below/equal/above four spectra: {below_four}/{equal_four}/{above_four}; not validity labels.")

        # Figure 4: glucose histogram using fixed 1 mmol/L bins.
        glucose = metadata["glucose_mmol_L"]
        glucose_bins = np.arange(np.floor(glucose.min()), np.ceil(glucose.max()) + 1 + 1, 1.0)
        median_glucose = glucose.median()
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.hist(glucose.to_numpy(), bins=glucose_bins, color="tab:purple", edgecolor="black")
        ax.axvline(median_glucose, color="tab:red", linestyle="--", linewidth=1.5, label=f"Median = {median_glucose:.3g} mmol/L")
        ax.set(title="Overall reference glucose distribution", xlabel="Reference glucose (mmol/L)", ylabel="Number of spectra")
        ax.legend()
        save_figure(fig, png_paths[3], svg_paths[3])
        print(f"Created: {png_paths[3].name}, {svg_paths[3].name}")
        print(f"Figure 4 histogram bin edges (mmol/L): {glucose_bins.tolist()}")
        add_manifest_row(manifest_rows, 4, FIGURE_BASENAMES[3], figure_dir, "raw metadata glucose values", "All spectra; fixed 1 mmol/L bins with edges recorded in terminal output.", patient_ids, None, "none", f"Histogram bin edges: {glucose_bins.tolist()}; median = {median_glucose:.17g}; no clinical labels.")

        # Figure 5: patient-specific glucose ranges.
        glucose_patient = metadata.groupby("patient_id", sort=True)["glucose_mmol_L"].agg(["min", "max", "median"])
        fig, ax = plt.subplots(figsize=(9, 10))
        y_positions = np.arange(len(patient_ids))
        ax.hlines(y_positions, glucose_patient["min"], glucose_patient["max"], color="tab:blue", linewidth=2)
        ax.scatter(glucose_patient["median"], y_positions, color="tab:red", s=25, label="Patient median")
        ax.set(title="Patient-specific reference glucose ranges", xlabel="Reference glucose (mmol/L)", ylabel="Patient ID", yticks=y_positions, yticklabels=patient_ids)
        ax.legend()
        save_figure(fig, png_paths[4], svg_paths[4])
        print(f"Created: {png_paths[4].name}, {svg_paths[4].name}")
        add_manifest_row(manifest_rows, 5, FIGURE_BASENAMES[4], figure_dir, "raw metadata glucose values", "All patients sorted by numeric patient_id; horizontal minimum-to-maximum line and median marker.", patient_ids, None, "none", "No patient performance ranking is implied.")

        # Figure 6: collection-depth distribution.
        depth_counts = metadata.groupby("collection_depth_um", sort=True).size()
        depth_constant_per_patient = bool((metadata.groupby("patient_id")["collection_depth_um"].nunique() == 1).all())
        fig, ax = plt.subplots(figsize=(11, 5))
        ax.bar(depth_counts.index.astype(str), depth_counts.to_numpy(), color="tab:cyan")
        ax.set(title="Collection-depth distribution", xlabel="Collection depth (µm)", ylabel="Number of spectra")
        ax.tick_params(axis="x", rotation=45)
        if depth_constant_per_patient:
            fig.text(0.5, 0.01, "Verified from input metadata: collection depth is constant within each patient.", ha="center", fontsize=9)
            fig.tight_layout(rect=(0, 0.04, 1, 1))
        save_figure(fig, png_paths[5], svg_paths[5])
        print(f"Created: {png_paths[5].name}, {svg_paths[5].name}")
        add_manifest_row(manifest_rows, 6, FIGURE_BASENAMES[5], figure_dir, "raw metadata collection-depth values", "All exact collection_depth_um values sorted numerically.", patient_ids, None, "none", f"Depth constant within patient verified from metadata: {depth_constant_per_patient}; no causal interpretation.")

        # Figure 7: skin-thickness distribution.
        skin_counts = metadata.groupby("skin_thickness_um", sort=True).size()
        fig, ax = plt.subplots(figsize=(12, 5))
        ax.bar(skin_counts.index.astype(str), skin_counts.to_numpy(), color="tab:pink")
        ax.set(title="Stratum corneum thickness distribution", xlabel="Stratum corneum thickness (µm)", ylabel="Number of spectra")
        ax.tick_params(axis="x", rotation=45)
        save_figure(fig, png_paths[6], svg_paths[6])
        print(f"Created: {png_paths[6].name}, {svg_paths[6].name}")
        add_manifest_row(manifest_rows, 7, FIGURE_BASENAMES[6], figure_dir, "raw metadata skin-thickness values", "All exact skin_thickness_um values sorted numerically.", patient_ids, None, "none", "No biological causation is inferred.")

        # Figure 8: representative raw spectrum across ten patients.
        selected_patients_8 = selected_patient_positions(patient_ids, 10)
        selected_rows_8 = [nearest_median_row(metadata[metadata["patient_id"] == patient_id]) for patient_id in selected_patients_8]
        fig, ax = plt.subplots(figsize=(11, 6))
        for row in selected_rows_8:
            ax.plot(raman_axis, spectra[int(row["source_row"])], linewidth=1.0, label=f"P{int(row['patient_id'])} | {row['spectrum_id']}")
        ax.set(title="Representative raw spectra across selected patients", xlabel="Raman shift (cm$^{-1}$)", ylabel="Raw intensity")
        ax.legend(fontsize=8, ncol=2)
        save_figure(fig, png_paths[7], svg_paths[7])
        selected_spectra_8 = [str(row["spectrum_id"]) for row in selected_rows_8]
        selected_source_rows_8 = [int(row["source_row"]) for row in selected_rows_8]
        print(f"Created: {png_paths[7].name}, {svg_paths[7].name}")
        print(f"Figure 8 selected patient IDs: {selected_patients_8}")
        print(f"Figure 8 selected spectrum IDs: {selected_spectra_8}")
        print(f"Figure 8 selected source rows: {selected_source_rows_8}")
        add_manifest_row(manifest_rows, 8, FIGURE_BASENAMES[7], figure_dir, "raw Raman intensity", "Ten unique rounded positions from sorted patient IDs; per patient, timestamp nearest median then smallest source_row on ties.", selected_patients_8, selected_spectra_8, "none", f"Selected source rows: {selected_source_rows_8}; raw absolute intensities, no vertical offsets.")

        # Figure 9: one selected patient over up to six observed days.
        eligible_day_counts = unique_day_counts[unique_day_counts >= 5]
        median_eligible_days = eligible_day_counts.median()
        selected_patient_9 = int(min(eligible_day_counts.index, key=lambda patient_id: (abs(eligible_day_counts.loc[patient_id] - median_eligible_days), patient_id)))
        days_9 = sorted(int(value) for value in metadata.loc[metadata["patient_id"] == selected_patient_9, "analysis_day"].unique())
        selected_days_9 = selected_patient_positions(days_9, min(6, len(days_9)))
        selected_rows_9 = [nearest_median_row(metadata[(metadata["patient_id"] == selected_patient_9) & (metadata["analysis_day"] == day)]) for day in selected_days_9]
        fig, ax = plt.subplots(figsize=(11, 6))
        for row in selected_rows_9:
            ax.plot(raman_axis, spectra[int(row["source_row"])], linewidth=1.0, label=f"Day {int(row['analysis_day'])} | {row['spectrum_id']} | {row['glucose_mmol_L']:.3g} mmol/L")
        ax.set(title=f"Raw same-patient spectra across observed days (patient {selected_patient_9})", xlabel="Raman shift (cm$^{-1}$)", ylabel="Raw intensity")
        ax.legend(fontsize=8, ncol=2)
        save_figure(fig, png_paths[8], svg_paths[8])
        selected_spectra_9 = [str(row["spectrum_id"]) for row in selected_rows_9]
        selected_glucose_9 = [float(row["glucose_mmol_L"]) for row in selected_rows_9]
        print(f"Created: {png_paths[8].name}, {svg_paths[8].name}")
        print(f"Figure 9 selected patient ID: {selected_patient_9}")
        print(f"Figure 9 selected analysis days: {selected_days_9}")
        print(f"Figure 9 selected spectrum IDs: {selected_spectra_9}")
        print(f"Figure 9 selected glucose values (mmol/L): {selected_glucose_9}")
        add_manifest_row(manifest_rows, 9, FIGURE_BASENAMES[8], figure_dir, "raw Raman intensity", "Eligible patients have at least five observed days; patient closest to median unique-day count then smallest ID; up to six rounded observed-day positions; per day timestamp nearest median then smallest source_row on ties.", [selected_patient_9], selected_spectra_9, "none", f"Selected analysis days: {selected_days_9}; glucose values (mmol/L): {selected_glucose_9}; raw same-patient across-day variation only.")

        # Figure 10: heatmap of all raw spectra, sorted deterministically.
        sort_rule = "patient_id, analysis_day, timestamp_raw, source_row (ascending)"
        sorted_metadata = metadata.sort_values(["patient_id", "analysis_day", "timestamp_raw", "source_row"], kind="stable")
        sorted_rows = sorted_metadata["source_row"].to_numpy(dtype=np.int64)
        heatmap_data = spectra[sorted_rows, :]
        lower_percentile, upper_percentile = 1.0, 99.0
        vmin, vmax = np.percentile(spectra, [lower_percentile, upper_percentile])
        fig, ax = plt.subplots(figsize=(12, 8))
        image = ax.imshow(heatmap_data, aspect="auto", interpolation="nearest", cmap="viridis", vmin=vmin, vmax=vmax, extent=(raman_axis[0], raman_axis[-1], len(sorted_rows), 0))
        boundaries = sorted_metadata.groupby("patient_id", sort=True).size().cumsum().iloc[:-1]
        for boundary in boundaries:
            ax.axhline(boundary, color="white", linewidth=0.35, alpha=0.65)
        colorbar = fig.colorbar(image, ax=ax)
        colorbar.set_label("Raw intensity")
        ax.set(title="Raw spectral heatmap (display clipped at 1st–99th percentiles)", xlabel="Raman shift (cm$^{-1}$)", ylabel="Spectra sorted by patient, day, and time")
        save_figure(fig, png_paths[9])
        print(f"Created: {png_paths[9].name}")
        print(f"Figure 10 spectra displayed: {heatmap_data.shape[0]}")
        print(f"Figure 10 Raman variables displayed: {heatmap_data.shape[1]}")
        print(f"Figure 10 sorting rule: {sort_rule}")
        print(f"Figure 10 display percentiles: {lower_percentile:g}, {upper_percentile:g}")
        print(f"Figure 10 display color limits: vmin={vmin:.17g}, vmax={vmax:.17g}")
        add_manifest_row(manifest_rows, 10, FIGURE_BASENAMES[9], figure_dir, "raw Raman intensity", f"All 4341 spectra and all 940 Raman variables sorted by {sort_rule}.", patient_ids, None, f"display clipping only: {lower_percentile:.17g}th percentile={vmin:.17g}; {upper_percentile:.17g}th percentile={vmax:.17g}; raw data unchanged", "PNG only to avoid an excessively large SVG; horizontal patient boundaries are shown.")

        manifest = pd.DataFrame(manifest_rows, columns=MANIFEST_COLUMNS)
        manifest.to_csv(manifest_path, index=False)
        saved_manifest = pd.read_csv(manifest_path, float_precision="round_trip")
        raw_hashes_after = {path: file_hash(path) for path in raw_paths}
        print(f"\nManifest path: {manifest_path}")
        print(f"Manifest shape: {saved_manifest.shape}")
        print("\nOutput validation:")
        reporter.check("all_10_png_files_exist", all(path.is_file() for path in png_paths))
        reporter.check("figures_1_through_9_svg_files_exist", all(path.is_file() for path in svg_paths))
        reporter.check("every_output_file_has_non_zero_size", all(path.stat().st_size > 0 for path in all_outputs))
        reporter.check("manifest_contains_exactly_10_rows", len(saved_manifest) == 10)
        reporter.check("manifest_figure_numbers_are_unique", saved_manifest["figure_number"].is_unique)
        manifest_paths_match = all(Path(row.png_path) == png_paths[int(row.figure_number) - 1].resolve() and (int(row.figure_number) == 10 or Path(row.svg_path) == svg_paths[int(row.figure_number) - 1].resolve()) for row in saved_manifest.itertuples())
        reporter.check("manifest_paths_match_actual_files", manifest_paths_match)
        manifest_8 = saved_manifest.loc[saved_manifest["figure_number"] == 8, "spectrum_ids"].iloc[0]
        manifest_9 = saved_manifest.loc[saved_manifest["figure_number"] == 9, "spectrum_ids"].iloc[0]
        reporter.check("figure_8_manifest_contains_recorded_spectrum_ids", manifest_8 == ";".join(selected_spectra_8))
        reporter.check("figure_9_manifest_contains_recorded_spectrum_ids", manifest_9 == ";".join(selected_spectra_9))
        reporter.check("no_raw_input_file_was_modified", raw_hashes_before == raw_hashes_after)
        reporter.check("no_preprocessing_output_folder_was_created", not (root / "03_preprocessed").exists())
        if reporter.failures:
            print("Warnings or unresolved findings:")
            for failure in reporter.failures:
                print(f"  - {failure}")
            print("STEP 7 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings or unresolved findings: None")
        print("STEP 7 RESULT: PASSED WITH ALL FIGURES CREATED")
        return 0

    except (FileNotFoundError, FileExistsError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
