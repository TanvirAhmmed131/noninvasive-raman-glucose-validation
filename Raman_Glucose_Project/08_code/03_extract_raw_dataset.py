"""Step 3: extract validated raw Xfilt arrays with deterministic traceability.

``source_row`` is deliberately zero-based: it preserves the original Python/MAT
array row index, beginning with 0 and ending with N - 1.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import loadmat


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
REQUIRED_FIELDS = ("Data", "Axis", "ID", "NumDate", "Yref", "Settings", "Skin")


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable 00_source directory."""
    for candidate in (start, *start.parents):
        if (candidate / "00_source").is_dir():
            return candidate
    raise FileNotFoundError(
        "Could not locate the project root: no ancestor contains 00_source/."
    )


def format_number(value: Any) -> str:
    """Format a numeric scalar so parsing it back as the same type is exact."""
    if isinstance(value, (np.floating, float)):
        return format(float(value), ".17g")
    if isinstance(value, (np.integer, int)):
        return str(int(value))
    raise TypeError(f"Metadata value is not numeric: {value!r}")


def validate_dimensions(
    spectra: np.ndarray,
    raman_axis: np.ndarray,
    identifier: np.ndarray,
    observation_arrays: dict[str, np.ndarray],
) -> None:
    """Reject missing or abnormal dimensions before any output is written."""
    errors: list[str] = []
    if spectra.ndim != 2:
        errors.append(f"spectra must be 2D, but has shape {spectra.shape}.")
    if raman_axis.ndim != 1:
        errors.append(f"raman_axis must be 1D, but has shape {raman_axis.shape}.")
    if identifier.ndim != 2 or identifier.shape[1:] != (2,):
        errors.append(f"ID must have exactly two columns, but has shape {identifier.shape}.")

    if spectra.ndim == 2:
        n_spectra = spectra.shape[0]
        if raman_axis.ndim == 1 and spectra.shape[1] != raman_axis.size:
            errors.append(
                "spectra.shape[1] must equal raman_axis length "
                f"({spectra.shape[1]} != {raman_axis.size})."
            )
        if identifier.ndim == 2 and identifier.shape[0] != n_spectra:
            errors.append(
                "ID row count must equal spectra row count "
                f"({identifier.shape[0]} != {n_spectra})."
            )
        for name, array in observation_arrays.items():
            if array.ndim != 1:
                errors.append(f"{name} must be 1D, but has shape {array.shape}.")
            elif array.size != n_spectra:
                errors.append(
                    f"{name} length must equal spectra row count "
                    f"({array.size} != {n_spectra})."
                )

    if errors:
        raise ValueError("Invalid dataset dimensions:\n- " + "\n- ".join(errors))


def output_paths(project_root: Path) -> tuple[Path, Path, Path]:
    """Return the three Step 3 output paths without creating any directory."""
    output_dir = project_root / "01_raw_extracted"
    return (
        output_dir / "spectra.npy",
        output_dir / "raman_axis.npy",
        output_dir / "metadata.csv",
    )


def check_output_targets(paths: tuple[Path, Path, Path], overwrite: bool) -> None:
    """Refuse existing files unless the caller has explicitly allowed overwrite."""
    existing = [path for path in paths if path.exists()]
    if existing and not overwrite:
        formatted_paths = "\n- ".join(str(path) for path in existing)
        raise FileExistsError(
            "Refusing to overwrite existing output file(s). Re-run with --overwrite "
            f"only if replacement is intended:\n- {formatted_paths}"
        )


def write_metadata(
    path: Path,
    patient_id: np.ndarray,
    analysis_day: np.ndarray,
    timestamp_raw: np.ndarray,
    glucose_mmol_l: np.ndarray,
    collection_depth_um: np.ndarray,
    skin_thickness_um: np.ndarray,
) -> None:
    """Write metadata in the required column order, retaining source row order."""
    with path.open("w", newline="", encoding="utf-8") as metadata_file:
        writer = csv.writer(metadata_file)
        writer.writerow(METADATA_COLUMNS)
        for row_index in range(patient_id.size):
            writer.writerow(
                (
                    f"S{row_index + 1:06d}",
                    row_index,
                    format_number(patient_id[row_index]),
                    format_number(analysis_day[row_index]),
                    format_number(timestamp_raw[row_index]),
                    format_number(glucose_mmol_l[row_index]),
                    format_number(collection_depth_um[row_index]),
                    format_number(skin_thickness_um[row_index]),
                )
            )


def load_metadata(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """Reload the CSV without altering its values or column order."""
    with path.open("r", newline="", encoding="utf-8") as metadata_file:
        reader = csv.DictReader(metadata_file)
        return reader.fieldnames or [], list(reader)


def metadata_values_equal_original(
    rows: list[dict[str, str]],
    patient_id: np.ndarray,
    analysis_day: np.ndarray,
    timestamp_raw: np.ndarray,
    glucose_mmol_l: np.ndarray,
    collection_depth_um: np.ndarray,
    skin_thickness_um: np.ndarray,
) -> bool:
    """Confirm all persisted observation values exactly match their MAT source values."""
    if len(rows) != patient_id.size:
        return False
    for index, row in enumerate(rows):
        expected = (
            format_number(patient_id[index]),
            format_number(analysis_day[index]),
            format_number(timestamp_raw[index]),
            format_number(glucose_mmol_l[index]),
            format_number(collection_depth_um[index]),
            format_number(skin_thickness_um[index]),
        )
        actual = (
            row["patient_id"],
            row["analysis_day"],
            row["timestamp_raw"],
            row["glucose_mmol_L"],
            row["collection_depth_um"],
            row["skin_thickness_um"],
        )
        if actual != expected:
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Explicitly permit replacement of existing Step 3 output files.",
    )
    args = parser.parse_args()

    try:
        project_root = locate_project_root(Path(__file__).resolve().parent)
        mat_path = (project_root / "00_source" / "pone.0197134.s005.mat").resolve()
        spectra_path, axis_path, metadata_path = output_paths(project_root)

        print(f"Resolved MAT file path: {mat_path}")
        print(f"MAT file exists: {mat_path.is_file()}")
        print("source_row convention: zero-based original MAT/Python row index (0 to N-1).")
        if not mat_path.is_file():
            print("ERROR: Required MAT file is missing; no data were loaded.")
            return 1

        # The source MAT file is read-only; no source file is changed.
        mat_contents = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
        if "Xfilt" not in mat_contents:
            raise KeyError("Required Xfilt structure is missing from the MAT file.")
        xfilt = mat_contents["Xfilt"]
        missing_fields = [field for field in REQUIRED_FIELDS if not hasattr(xfilt, field)]
        if missing_fields:
            raise KeyError(f"Xfilt is missing required field(s): {missing_fields}")

        spectra = np.asarray(xfilt.Data)
        raman_axis = np.asarray(xfilt.Axis)
        identifier = np.asarray(xfilt.ID)
        timestamp_raw = np.asarray(xfilt.NumDate)
        glucose_mmol_l = np.asarray(xfilt.Yref)
        collection_depth_um = np.asarray(xfilt.Settings)
        skin_thickness_um = np.asarray(xfilt.Skin)

        validate_dimensions(
            spectra,
            raman_axis,
            identifier,
            {
                "NumDate": timestamp_raw,
                "Yref": glucose_mmol_l,
                "Settings": collection_depth_um,
                "Skin": skin_thickness_um,
            },
        )
        print("Pre-save dimension validation: True")

        patient_id = identifier[:, 0]
        analysis_day = identifier[:, 1]
        check_output_targets((spectra_path, axis_path, metadata_path), args.overwrite)
        spectra_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(spectra_path, spectra)
        np.save(axis_path, raman_axis)
        write_metadata(
            metadata_path,
            patient_id,
            analysis_day,
            timestamp_raw,
            glucose_mmol_l,
            collection_depth_um,
            skin_thickness_um,
        )

        saved_spectra = np.load(spectra_path, allow_pickle=False)
        saved_axis = np.load(axis_path, allow_pickle=False)
        metadata_columns, metadata_rows = load_metadata(metadata_path)
        source_rows = [int(row["source_row"]) for row in metadata_rows]
        spectrum_ids = [row["spectrum_id"] for row in metadata_rows]
        n_spectra = spectra.shape[0]

        checks = {
            "Spectra shape unchanged": saved_spectra.shape == spectra.shape,
            "Raman axis shape unchanged": saved_axis.shape == raman_axis.shape,
            "Metadata row count equals number of spectra": len(metadata_rows) == n_spectra,
            "Metadata columns exactly match specification": tuple(metadata_columns)
            == METADATA_COLUMNS,
            "spectrum_id values are unique": len(set(spectrum_ids)) == len(spectrum_ids),
            "source_row values are unique": len(set(source_rows)) == len(source_rows),
            "source_row values are sequential from 0 to N-1": source_rows
            == list(range(n_spectra)),
            "First spectrum_id is S000001": bool(spectrum_ids)
            and spectrum_ids[0] == "S000001",
            "Last spectrum_id is S004341": bool(spectrum_ids)
            and spectrum_ids[-1] == "S004341",
            "First metadata row corresponds to first original MAT row": bool(metadata_rows)
            and metadata_values_equal_original(
                metadata_rows[:1],
                patient_id[:1],
                analysis_day[:1],
                timestamp_raw[:1],
                glucose_mmol_l[:1],
                collection_depth_um[:1],
                skin_thickness_um[:1],
            ),
            "Last metadata row corresponds to last original MAT row": bool(metadata_rows)
            and metadata_values_equal_original(
                metadata_rows[-1:],
                patient_id[-1:],
                analysis_day[-1:],
                timestamp_raw[-1:],
                glucose_mmol_l[-1:],
                collection_depth_um[-1:],
                skin_thickness_um[-1:],
            ),
            "Saved metadata values exactly equal original MAT values": metadata_values_equal_original(
                metadata_rows,
                patient_id,
                analysis_day,
                timestamp_raw,
                glucose_mmol_l,
                collection_depth_um,
                skin_thickness_um,
            ),
            "Saved spectra values exactly equal original Data array": np.array_equal(
                saved_spectra, spectra
            ),
            "Saved Raman axis values exactly equal original Axis array": np.array_equal(
                saved_axis, raman_axis
            ),
        }

        print("\nOutput files:")
        for path in (spectra_path, axis_path, metadata_path):
            print(f"  {path}")
            print(f"    File size (bytes): {path.stat().st_size}")
        print(f"Saved spectra shape: {saved_spectra.shape}")
        print(f"Saved Raman axis shape: {saved_axis.shape}")
        print(f"Metadata shape: ({len(metadata_rows)}, {len(metadata_columns)})")
        print("First 3 metadata rows:")
        for row in metadata_rows[:3]:
            print(f"  {row}")
        print("Last 3 metadata rows:")
        for row in metadata_rows[-3:]:
            print(f"  {row}")
        print("\nRound-trip verification:")
        for description, passed in checks.items():
            print(f"  {description}: {passed}")

        return 0 if all(checks.values()) else 1

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, csv.Error) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
