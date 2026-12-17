"""Step 2: read-only audit of Xfilt dimensions and alignment."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.io import loadmat


REQUIRED_FIELDS = ("Data", "ID", "NumDate", "Settings", "Skin", "Yref", "Axis")


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable 00_source directory."""
    for candidate in (start, *start.parents):
        if (candidate / "00_source").is_dir():
            return candidate
    raise FileNotFoundError(
        "Could not locate the project root: no ancestor contains 00_source/."
    )


def print_field_metadata(name: str, value: Any) -> np.ndarray:
    """Print standard NumPy metadata and return a view for read-only inspection."""
    array = np.asarray(value)
    print(f"{name}:")
    print(f"  Python type: {type(value).__module__}.{type(value).__name__}")
    print(f"  NumPy dtype: {array.dtype}")
    print(f"  shape: {array.shape}")
    print(f"  ndim: {array.ndim}")
    print(f"  size: {array.size}")
    return array


def flattened_preview(array: np.ndarray, count: int = 5) -> np.ndarray:
    """Return up to count values without modifying or saving the source array."""
    return array.reshape(-1)[:count]


def run_alignment_checks(
    data: np.ndarray,
    identifier: np.ndarray,
    num_date: np.ndarray,
    settings: np.ndarray,
    skin: np.ndarray,
    yref: np.ndarray,
    axis: np.ndarray,
) -> None:
    """Print all requested dimensional-alignment checks, including abnormal cases."""
    spectra_count = data.shape[0] if data.ndim >= 1 else None
    raman_count = data.shape[1] if data.ndim >= 2 else None
    axis_length = axis.size
    id_rows = identifier.shape[0] if identifier.ndim >= 1 else None
    id_columns = identifier.shape[1] if identifier.ndim >= 2 else None

    print("\nDimension summary:")
    print(f"  Number of spectra in Data: {spectra_count}")
    print(f"  Number of Raman variables in Data: {raman_count}")
    print(f"  Number of Axis values: {axis_length}")
    print(f"  Number of ID rows: {id_rows}")
    print(f"  Number of ID columns: {id_columns}")
    print(f"  Length of NumDate: {num_date.size}")
    print(f"  Length of Settings: {settings.size}")
    print(f"  Length of Skin: {skin.size}")
    print(f"  Length of Yref: {yref.size}")

    checks = {
        "Data.shape[1] == Axis length": data.ndim == 2 and data.shape[1] == axis_length,
        "Data.shape[0] == ID rows": data.ndim == 2
        and identifier.ndim == 2
        and data.shape[0] == identifier.shape[0],
        "Data.shape[0] == NumDate length": data.ndim == 2
        and data.shape[0] == num_date.size,
        "Data.shape[0] == Settings length": data.ndim == 2
        and data.shape[0] == settings.size,
        "Data.shape[0] == Skin length": data.ndim == 2 and data.shape[0] == skin.size,
        "Data.shape[0] == Yref length": data.ndim == 2 and data.shape[0] == yref.size,
        "ID has exactly 2 columns": identifier.ndim == 2 and identifier.shape[1] == 2,
    }

    print("\nAlignment checks:")
    for description, passed in checks.items():
        print(f"  {description}: {passed}")

    if data.ndim != 2:
        print(f"WARNING: Data has {data.ndim} dimensions; a 2D spectra-by-variable array was expected.")
    if identifier.ndim != 2:
        print(f"WARNING: ID has {identifier.ndim} dimensions; a 2D row-by-column array was expected.")
    if axis.ndim != 1:
        print(f"WARNING: Axis has {axis.ndim} dimensions; a 1D Raman-axis array was expected.")


def main() -> int:
    try:
        project_root = locate_project_root(Path(__file__).resolve().parent)
        mat_path = (project_root / "00_source" / "pone.0197134.s005.mat").resolve()

        print(f"Resolved MAT file path: {mat_path}")
        print(f"MAT file exists: {mat_path.is_file()}")
        if not mat_path.is_file():
            print("ERROR: Required MAT file is missing; no data were loaded.")
            return 1

        # This loads the source file into memory for inspection only; nothing is saved.
        mat_contents = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
        if "Xfilt" not in mat_contents:
            print("ERROR: Required Xfilt structure is missing from the MAT file.")
            return 1

        xfilt = mat_contents["Xfilt"]
        missing_fields = [name for name in REQUIRED_FIELDS if not hasattr(xfilt, name)]
        if missing_fields:
            print(f"ERROR: Xfilt is missing required field(s): {missing_fields}")
            return 1

        print("\nField metadata:")
        arrays = {
            name: print_field_metadata(name, getattr(xfilt, name))
            for name in REQUIRED_FIELDS
        }

        data = arrays["Data"]
        identifier = arrays["ID"]
        num_date = arrays["NumDate"]
        settings = arrays["Settings"]
        skin = arrays["Skin"]
        yref = arrays["Yref"]
        axis = arrays["Axis"]

        print("\nPreviews:")
        if data.ndim >= 2 and data.shape[0] > 0:
            print(f"  Data first spectrum, first 5 intensity values: {data[0, :5]}")
        else:
            print("  Data first spectrum, first 5 intensity values: unavailable (Data is not a non-empty 2D array)")
        if identifier.ndim >= 2:
            print(f"  ID first 5 rows: {identifier[:5, :]}")
        else:
            print("  ID first 5 rows: unavailable (ID is not a 2D array)")
        print(f"  NumDate first 5 values: {flattened_preview(num_date)}")
        print(f"  Settings first 5 values: {flattened_preview(settings)}")
        print(f"  Skin first 5 values: {flattened_preview(skin)}")
        print(f"  Yref first 5 values: {flattened_preview(yref)}")
        print(f"  Axis first 5 values: {flattened_preview(axis)}")
        print(f"  Axis last 5 values: {axis.reshape(-1)[-5:]}")

        run_alignment_checks(data, identifier, num_date, settings, skin, yref, axis)
        return 0

    except (FileNotFoundError, OSError, TypeError, ValueError, NotImplementedError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
