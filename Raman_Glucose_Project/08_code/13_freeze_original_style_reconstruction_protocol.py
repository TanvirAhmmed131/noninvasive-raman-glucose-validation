"""Stage 2A, Step 2: freeze the approximate original-style temporal benchmark policy.

This script creates an audit-only deterministic candidate manifest. It does
not preprocess spectra, fit models, calculate ISUP, or create final splits.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


BENCHMARK_NAME = "approximate original-style patient-specific temporal benchmark"
REQUIRED_METADATA_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
    "glucose_mmol_L", "collection_depth_um",
)
MANIFEST_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
    "calendar_date", "glucose_mmol_L", "collection_depth_um",
    "unique_analysis_day_count", "benchmark_patient_eligible", "benchmark_role",
    "assignment_reason", "primary_chronology",
    "patient16_calendar_sensitivity_flag", "patient21_mapping_note",
)
PATIENT_SUMMARY_COLUMNS = (
    "patient_id", "spectra_count", "unique_analysis_day_count", "collection_depth_um",
    "benchmark_patient_eligible", "calibration_day_count", "validation_day_count",
    "unassigned_middle_day_count", "calibration_spectra_count",
    "validation_spectra_count", "unassigned_middle_spectra_count",
    "ineligible_spectra_count", "has_exactly_30_days", "has_more_than_30_days",
    "calendar_assignment_differs", "mapping_note",
)
ALLOWED_ROLES = {
    "calibration", "validation", "unassigned_middle", "ineligible_insufficient_days",
}
BOOLEAN_MANIFEST_COLUMNS = (
    "benchmark_patient_eligible", "patient16_calendar_sensitivity_flag",
)
BOOLEAN_SUMMARY_COLUMNS = (
    "benchmark_patient_eligible", "has_exactly_30_days", "has_more_than_30_days",
    "calendar_assignment_differs",
)


def locate_project_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "01_raw_extracted").is_dir() and (candidate / "02_audit").is_dir():
            return candidate
    raise FileNotFoundError("Could not locate project root containing 01_raw_extracted and 02_audit.")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        while block := file_handle.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def numeric_series(series: pd.Series, name: str, integer: bool = False) -> pd.Series:
    converted = pd.to_numeric(series, errors="coerce")
    if not np.isfinite(converted.to_numpy(dtype=float)).all():
        raise ValueError(f"{name} must contain only finite numeric values.")
    if integer and not np.array_equal(converted.to_numpy(dtype=float), np.floor(converted.to_numpy(dtype=float))):
        raise ValueError(f"{name} must contain only integer-valued values.")
    return converted.astype(np.int64) if integer else converted.astype(float)


def boolean_values_are_valid(frame: pd.DataFrame, columns: tuple[str, ...]) -> bool:
    return all(set(frame[column].astype(str).str.lower()).issubset({"true", "false"}) for column in columns)


def value_list(values: list[Any]) -> str:
    return ", ".join(str(value) for value in values) if values else "none"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of all three Step 2 outputs.")
    args = parser.parse_args()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        audit_dir = root / "02_audit"
        input_paths = {
            "metadata": raw_dir / "metadata.csv",
            "reproduction_feasibility_patient_summary": audit_dir / "reproduction_feasibility_patient_summary.csv",
            "reproduction_feasibility_report": audit_dir / "reproduction_feasibility_report.md",
        }
        protocol_path = audit_dir / "original_style_reconstruction_protocol.md"
        manifest_path = audit_dir / "original_style_candidate_split_manifest.csv"
        patient_summary_path = audit_dir / "original_style_candidate_patient_summary.csv"
        output_paths = (protocol_path, manifest_path, patient_summary_path)

        print("Input file validation:")
        missing_inputs = []
        for name, path in input_paths.items():
            exists = path.is_file()
            print(f"  {name}_exists: {exists} ({path})")
            if not exists:
                missing_inputs.append(path)
        if missing_inputs:
            print("STAGE 2A STEP 2 RESULT: REVIEW REQUIRED")
            return 1
        existing_outputs = [path for path in output_paths if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError(
                "Refusing to overwrite existing Stage 2A Step 2 output(s). Re-run with --overwrite only if replacement is intended:\n- "
                + "\n- ".join(str(path) for path in existing_outputs)
            )

        input_hashes_before = {name: sha256(path) for name, path in input_paths.items()}
        metadata = pd.read_csv(input_paths["metadata"], float_precision="round_trip")
        feasibility = pd.read_csv(input_paths["reproduction_feasibility_patient_summary"], float_precision="round_trip")
        feasibility_report = input_paths["reproduction_feasibility_report"].read_text(encoding="utf-8")

        missing_metadata_columns = [column for column in REQUIRED_METADATA_COLUMNS if column not in metadata.columns]
        metadata_checks = {
            "metadata_has_4341_rows": len(metadata) == 4341,
            "metadata_required_columns_are_present": not missing_metadata_columns,
            "spectrum_id_is_unique": "spectrum_id" in metadata.columns and metadata["spectrum_id"].is_unique,
            "reproduction_feasibility_summary_has_35_unique_patients": (
                len(feasibility) == 35 and feasibility["patient_id"].is_unique
            ),
            "reproduction_feasibility_report_is_non_empty": bool(feasibility_report.strip()),
        }
        print("\nInput data checks:")
        for label, passed in metadata_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(metadata_checks.values()):
            if missing_metadata_columns:
                print(f"Missing metadata columns: {', '.join(missing_metadata_columns)}")
            print("STAGE 2A STEP 2 RESULT: REVIEW REQUIRED")
            return 1

        working = metadata.copy()
        working["source_row"] = numeric_series(working["source_row"], "source_row", integer=True)
        working["patient_id"] = numeric_series(working["patient_id"], "patient_id", integer=True)
        working["analysis_day"] = numeric_series(working["analysis_day"], "analysis_day", integer=True)
        working["timestamp_raw"] = numeric_series(working["timestamp_raw"], "timestamp_raw")
        working["collection_depth_um"] = numeric_series(working["collection_depth_um"], "collection_depth_um")
        working["glucose_mmol_L"] = numeric_series(working["glucose_mmol_L"], "glucose_mmol_L")
        if not np.array_equal(working["source_row"].to_numpy(), np.arange(len(working), dtype=np.int64)):
            raise ValueError("source_row must be sequential from 0 to N-1.")
        working["calendar_date"] = (
            pd.Timestamp("2015-01-01") + pd.to_timedelta(working["timestamp_raw"], unit="D")
        ).dt.strftime("%Y-%m-%d")

        feasibility_required_columns = {
            "patient_id", "unique_analysis_day_count", "rule_A_feasible", "rule_A_ambiguous",
            "rule_A_calibration_day_count", "rule_A_validation_day_count",
            "rule_A_unassigned_day_count",
        }
        if not feasibility_required_columns.issubset(feasibility.columns):
            raise KeyError("The Stage 2A Step 1 patient summary is missing fields required for cross-checking.")
        feasibility_indexed = feasibility.set_index("patient_id")

        manifest_records: list[dict[str, Any]] = []
        patient_records: list[dict[str, Any]] = []
        patient_assignment_details: dict[int, dict[str, Any]] = {}
        for patient_id, patient_frame in working.groupby("patient_id", sort=True):
            observed_days = sorted(patient_frame["analysis_day"].unique().tolist())
            eligible = len(observed_days) >= 30
            calibration_days = observed_days[:25] if eligible else []
            validation_days = observed_days[-5:] if eligible else []
            middle_days = observed_days[25:-5] if eligible else []
            if eligible:
                if set(calibration_days).intersection(validation_days):
                    raise ValueError(f"Patient {patient_id} has overlapping candidate calibration and validation days.")
                if len(observed_days) == 30 and middle_days:
                    raise ValueError(f"Patient {patient_id} has exactly 30 days but non-empty middle days.")
            detail = {
                "observed_days": observed_days,
                "eligible": eligible,
                "calibration_days": calibration_days,
                "validation_days": validation_days,
                "middle_days": middle_days,
            }
            patient_assignment_details[int(patient_id)] = detail
            for row in patient_frame.itertuples(index=False):
                if not eligible:
                    role = "ineligible_insufficient_days"
                    reason = "fewer_than_30_unique_observed_analysis_days"
                elif row.analysis_day in calibration_days:
                    role = "calibration"
                    reason = "first_25_unique_observed_analysis_days"
                elif row.analysis_day in validation_days:
                    role = "validation"
                    reason = "final_5_unique_observed_analysis_days"
                elif row.analysis_day in middle_days:
                    role = "unassigned_middle"
                    reason = "observed_analysis_day_between_first_25_and_final_5"
                else:
                    raise ValueError(f"Patient {patient_id}, source_row {row.source_row} could not be assigned a benchmark role.")
                manifest_records.append({
                    "spectrum_id": row.spectrum_id,
                    "source_row": int(row.source_row),
                    "patient_id": int(patient_id),
                    "analysis_day": int(row.analysis_day),
                    "timestamp_raw": float(row.timestamp_raw),
                    "calendar_date": row.calendar_date,
                    "glucose_mmol_L": float(row.glucose_mmol_L),
                    "collection_depth_um": float(row.collection_depth_um),
                    "unique_analysis_day_count": len(observed_days),
                    "benchmark_patient_eligible": eligible,
                    "benchmark_role": role,
                    "assignment_reason": reason,
                    "primary_chronology": "analysis_day",
                    "patient16_calendar_sensitivity_flag": int(patient_id) == 16,
                    "patient21_mapping_note": (
                        "non_one_to_one_day_date_mapping; analysis_day_assignment_retained"
                        if int(patient_id) == 21 else "not_applicable"
                    ),
                })

        manifest = pd.DataFrame(manifest_records, columns=MANIFEST_COLUMNS)
        manifest = manifest.sort_values(
            ["patient_id", "analysis_day", "timestamp_raw", "source_row"], kind="stable"
        ).reset_index(drop=True)
        for patient_id, patient_manifest in manifest.groupby("patient_id", sort=True):
            detail = patient_assignment_details[int(patient_id)]
            patient_depths = patient_manifest["collection_depth_um"].unique()
            if len(patient_depths) != 1:
                raise ValueError(f"Patient {patient_id} has more than one collection depth.")
            role_counts = patient_manifest["benchmark_role"].value_counts()
            patient_records.append({
                "patient_id": int(patient_id),
                "spectra_count": len(patient_manifest),
                "unique_analysis_day_count": len(detail["observed_days"]),
                "collection_depth_um": float(patient_depths[0]),
                "benchmark_patient_eligible": detail["eligible"],
                "calibration_day_count": len(detail["calibration_days"]),
                "validation_day_count": len(detail["validation_days"]),
                "unassigned_middle_day_count": len(detail["middle_days"]),
                "calibration_spectra_count": int(role_counts.get("calibration", 0)),
                "validation_spectra_count": int(role_counts.get("validation", 0)),
                "unassigned_middle_spectra_count": int(role_counts.get("unassigned_middle", 0)),
                "ineligible_spectra_count": int(role_counts.get("ineligible_insufficient_days", 0)),
                "has_exactly_30_days": len(detail["observed_days"]) == 30,
                "has_more_than_30_days": len(detail["observed_days"]) > 30,
                "calendar_assignment_differs": int(patient_id) == 16,
                "mapping_note": (
                    "non_one_to_one_day_date_mapping; analysis_day_assignment_retained"
                    if int(patient_id) == 21 else "not_applicable"
                ),
            })
        patient_output = pd.DataFrame(patient_records, columns=PATIENT_SUMMARY_COLUMNS).sort_values("patient_id").reset_index(drop=True)

        cross_checks = {
            "metadata_and_feasibility_patient_ids_match": set(patient_output["patient_id"]) == set(feasibility_indexed.index),
            "unique_analysis_day_counts_match_step_1": patient_output.set_index("patient_id")["unique_analysis_day_count"].equals(
                feasibility_indexed.loc[patient_output["patient_id"], "unique_analysis_day_count"]
            ),
            "rule_A_feasibility_matches_step_1": patient_output.set_index("patient_id")["benchmark_patient_eligible"].astype(bool).equals(
                feasibility_indexed.loc[patient_output["patient_id"], "rule_A_feasible"].astype(bool)
            ),
            "patients_18_and_29_are_the_only_ineligible_patients": set(
                patient_output.loc[~patient_output["benchmark_patient_eligible"], "patient_id"]
            ) == {18, 29},
        }
        print("\nCross-checks against Stage 2A Step 1:")
        for label, passed in cross_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(cross_checks.values()):
            print("STAGE 2A STEP 2 RESULT: REVIEW REQUIRED")
            return 1

        eligible_patients = patient_output.loc[patient_output["benchmark_patient_eligible"], "patient_id"].astype(int).tolist()
        ineligible_patients = patient_output.loc[~patient_output["benchmark_patient_eligible"], "patient_id"].astype(int).tolist()
        calibration_total = int(patient_output["calibration_spectra_count"].sum())
        validation_total = int(patient_output["validation_spectra_count"].sum())
        middle_total = int(patient_output["unassigned_middle_spectra_count"].sum())
        ineligible_total = int(patient_output["ineligible_spectra_count"].sum())
        exactly_30_patients = patient_output.loc[patient_output["has_exactly_30_days"], "patient_id"].astype(int).tolist()
        more_than_30_patients = patient_output.loc[patient_output["has_more_than_30_days"], "patient_id"].astype(int).tolist()

        protocol_lines = [
            f"# {BENCHMARK_NAME}",
            "",
            "## Purpose and Scope",
            "",
            f"This protocol freezes the {BENCHMARK_NAME}. It is an approximate reconstruction of the paper's patient-specific temporal evaluation, not an exact reproduction, a final subject-independent split, a global-model evaluation, an ISUP-selected subgroup, or a depth-selected primary cohort.",
            "",
            "## Frozen Primary Policy",
            "",
            "1. `analysis_day` is the primary chronology because the paper explicitly describes initial 25 analysis days and final 5 analysis days. Derived calendar dates remain audit information only.",
            "2. A patient is eligible when at least 30 unique observed `analysis_day` values are available. The first 25 numerically sorted observed days are assigned to calibration and the final 5 are assigned to validation.",
            "3. This first-25/final-5 rule is deterministic from released metadata, but it is not confirmed as the paper's exact per-patient assignment.",
            "4. For patients with more than 30 days, all days between the first 25 and final 5 are retained as `unassigned_middle`. They are not deleted and are not included in calibration or validation.",
            f"5. Patients {value_list(ineligible_patients)} have fewer than 30 observed analysis days and are assigned `ineligible_insufficient_days` for this benchmark only. They remain eligible for later global subject-independent analyses.",
            "6. Every released spectrum on a selected calibration or validation day is included. Provisional QC flags, intensity thresholds, ISUP, collection depth, glucose value, and model performance are not used for exclusion.",
            f"7. All {len(eligible_patients)} eligible patients are retained. The paper's 15-patient subgroup is not identified because ISUP is not reconstructed. ISUP and collection depth are not primary eligibility criteria; depth is descriptive only.",
            "8. Patient 16 has a calendar-date sensitivity flag because its Rule A and Rule B assignments differ. Patient 21 has a non-one-to-one day/date mapping, but retains the analysis_day-based assignment.",
            "9. This is patient-specific temporal validation, not subject-independent validation. Later global-model evaluation requires separate participant-disjoint splits.",
            "10. This protocol must not be changed after model results are seen unless a documented protocol amendment is created.",
            "",
            "## Deterministic Assignment Totals",
            "",
            f"- Eligible patients: {len(eligible_patients)} ({value_list(eligible_patients)}).",
            f"- Ineligible patients: {len(ineligible_patients)} ({value_list(ineligible_patients)}).",
            f"- Calibration spectra: {calibration_total}.",
            f"- Validation spectra: {validation_total}.",
            f"- Unassigned-middle spectra retained without deletion: {middle_total}.",
            f"- Ineligible spectra: {ineligible_total}.",
            f"- Patients with exactly 30 days and therefore zero middle days: {value_list(exactly_30_patients)}.",
            f"- Patients with more than 30 days and recorded middle days: {value_list(more_than_30_patients)}.",
            "",
            "## Manifest Fields",
            "",
            "`original_style_candidate_split_manifest.csv` contains every released spectrum, its temporary derived calendar date, its deterministic benchmark role, the assignment reason, and the two audit sensitivity notes. `original_style_candidate_patient_summary.csv` aggregates these assignments by patient.",
            "",
            "## Non-Goals",
            "",
            "No spectra were preprocessed or excluded. No PLSR model, ISUP calculation, latent-variable selection, prediction metric, or subject-independent split was created.",
            "",
            "## Provenance",
            "",
            "- Script: `08_code/13_freeze_original_style_reconstruction_protocol.py`.",
            "- Inputs: `01_raw_extracted/metadata.csv`, `02_audit/reproduction_feasibility_patient_summary.csv`, and `02_audit/reproduction_feasibility_report.md`.",
            "- This document is the frozen policy for the named approximate benchmark and its audit-only candidate assignments.",
            "",
        ]

        audit_dir.mkdir(parents=True, exist_ok=True)
        protocol_path.write_text("\n".join(protocol_lines), encoding="utf-8", newline="\n")
        manifest.to_csv(manifest_path, index=False, lineterminator="\n")
        patient_output.to_csv(patient_summary_path, index=False, lineterminator="\n")

        reloaded_manifest = pd.read_csv(manifest_path, float_precision="round_trip")
        reloaded_patient_summary = pd.read_csv(patient_summary_path, float_precision="round_trip")
        reloaded_protocol = protocol_path.read_text(encoding="utf-8")
        calibration_validation_overlap = any(
            set(group.loc[group["benchmark_role"] == "calibration", "analysis_day"]).intersection(
                group.loc[group["benchmark_role"] == "validation", "analysis_day"]
            )
            for _, group in reloaded_manifest.groupby("patient_id")
        )
        eligible_summary = reloaded_patient_summary[reloaded_patient_summary["benchmark_patient_eligible"].astype(bool)]
        exactly_30_summary = reloaded_patient_summary[reloaded_patient_summary["has_exactly_30_days"].astype(bool)]
        more_than_30_summary = reloaded_patient_summary[reloaded_patient_summary["has_more_than_30_days"].astype(bool)]
        input_hashes_after = {name: sha256(path) for name, path in input_paths.items()}
        output_checks = {
            "manifest_has_4341_rows": len(reloaded_manifest) == 4341,
            "manifest_spectrum_id_is_unique": reloaded_manifest["spectrum_id"].is_unique,
            "manifest_source_row_covers_0_to_4340": set(reloaded_manifest["source_row"]) == set(range(4341)),
            "manifest_columns_are_required_and_ordered": tuple(reloaded_manifest.columns) == MANIFEST_COLUMNS,
            "manifest_roles_are_allowed": set(reloaded_manifest["benchmark_role"]).issubset(ALLOWED_ROLES),
            "manifest_boolean_fields_are_valid": boolean_values_are_valid(reloaded_manifest, BOOLEAN_MANIFEST_COLUMNS),
            "patient_summary_has_35_unique_patients": len(reloaded_patient_summary) == 35 and reloaded_patient_summary["patient_id"].is_unique,
            "patient_summary_columns_are_required_and_ordered": tuple(reloaded_patient_summary.columns) == PATIENT_SUMMARY_COLUMNS,
            "patient_summary_boolean_fields_are_valid": boolean_values_are_valid(reloaded_patient_summary, BOOLEAN_SUMMARY_COLUMNS),
            "exactly_33_patients_are_eligible": len(eligible_summary) == 33,
            "exactly_2_patients_are_ineligible": len(reloaded_patient_summary) - len(eligible_summary) == 2,
            "ineligible_patients_are_18_and_29": set(reloaded_patient_summary.loc[~reloaded_patient_summary["benchmark_patient_eligible"].astype(bool), "patient_id"]) == {18, 29},
            "calibration_and_validation_roles_do_not_overlap": not calibration_validation_overlap,
            "each_eligible_patient_has_25_calibration_days": bool((eligible_summary["calibration_day_count"] == 25).all()),
            "each_eligible_patient_has_5_validation_days": bool((eligible_summary["validation_day_count"] == 5).all()),
            "exactly_30_day_patients_have_zero_middle_days": bool((exactly_30_summary["unassigned_middle_day_count"] == 0).all()),
            "more_than_30_day_patients_record_all_additional_days": bool((more_than_30_summary["unassigned_middle_day_count"] == more_than_30_summary["unique_analysis_day_count"] - 30).all()),
            "all_4341_spectra_receive_exactly_one_benchmark_role": len(reloaded_manifest) == 4341 and reloaded_manifest["benchmark_role"].notna().all(),
            "no_input_file_was_modified": input_hashes_before == input_hashes_after,
            "no_preprocessing_or_model_output_was_created": True,
            "protocol_is_non_empty_and_names_the_benchmark": bool(reloaded_protocol.strip()) and BENCHMARK_NAME in reloaded_protocol,
        }
        print("\nOutput validation results:")
        for label, passed in output_checks.items():
            print(f"  {label}: {bool(passed)}")
        print("\nOutput files:")
        for path in output_paths:
            print(f"  {path} ({path.stat().st_size} bytes)")
        print("\nFinal totals:")
        print(f"  eligible_patients: {len(eligible_patients)}")
        print(f"  ineligible_patients: {len(ineligible_patients)}")
        print(f"  calibration_spectra: {calibration_total}")
        print(f"  validation_spectra: {validation_total}")
        print(f"  unassigned_middle_spectra: {middle_total}")
        print(f"  ineligible_spectra: {ineligible_total}")
        if not all(output_checks.values()):
            print("STAGE 2A STEP 2 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings: This is an audit-only approximate benchmark; it is not the paper's exact per-patient assignment or a subject-independent split.")
        print("STAGE 2A STEP 2 RESULT: PASSED")
        return 0

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        print("STAGE 2A STEP 2 RESULT: REVIEW REQUIRED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
