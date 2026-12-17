"""Step 1: inspect the MATLAB file structure without extracting any arrays."""

from __future__ import annotations

import sys
from pathlib import Path

from scipy.io import loadmat


EXPECTED_XFILT_FIELDS = {"Data", "ID", "NumDate", "Settings", "Skin", "Yref", "Axis"}


def locate_project_root(start: Path) -> Path:
    """Return the nearest ancestor containing the immutable 00_source directory."""
    for candidate in (start, *start.parents):
        if (candidate / "00_source").is_dir():
            return candidate
    raise FileNotFoundError(
        "Could not locate the project root: no ancestor contains 00_source/."
    )


def x_filt_field_names(xfilt: object) -> list[str]:
    """Read structure metadata only; do not access or extract field contents."""
    field_names = getattr(xfilt, "_fieldnames", None)
    if field_names is None:
        raise TypeError(
            "Xfilt was loaded but is not a MATLAB struct with _fieldnames metadata."
        )
    return list(field_names)


def main() -> int:
    try:
        project_root = locate_project_root(Path(__file__).resolve().parent)
        mat_path = (project_root / "00_source" / "pone.0197134.s005.mat").resolve()

        print(f"Resolved MAT file path: {mat_path}")
        print(f"MAT file exists: {mat_path.is_file()}")
        if not mat_path.is_file():
            print("ERROR: Required MAT file is missing; no data were loaded.")
            return 1

        # loadmat performs a read-only load. No arrays are extracted or saved.
        mat_contents = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
        top_level_variables = sorted(
            name for name in mat_contents if not name.startswith("__")
        )
        print(f"Top-level MATLAB variables: {top_level_variables}")

        has_xfilt = "Xfilt" in mat_contents
        print(f"Xfilt exists: {has_xfilt}")
        if not has_xfilt:
            print("ERROR: Required Xfilt structure is missing from the MAT file.")
            return 1

        xfilt = mat_contents["Xfilt"]
        print(f"Xfilt Python type: {type(xfilt).__module__}.{type(xfilt).__name__}")
        fields = x_filt_field_names(xfilt)
        print(f"Available Xfilt field names: {fields}")

        missing_expected = sorted(EXPECTED_XFILT_FIELDS - set(fields))
        unexpected = sorted(set(fields) - EXPECTED_XFILT_FIELDS)
        print(f"Missing documented Xfilt fields: {missing_expected}")
        print(f"Unexpected Xfilt fields: {unexpected}")
        return 0

    except (FileNotFoundError, OSError, TypeError, ValueError, NotImplementedError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
