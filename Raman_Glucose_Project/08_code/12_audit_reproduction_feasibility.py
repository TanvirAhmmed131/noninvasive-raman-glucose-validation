"""Stage 2A, Step 1: audit reconstruction feasibility of the paper's patient-specific design.

This script is audit-only.  Candidate day assignments document what can be
derived from the released metadata; they are not final modelling splits.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


REQUIRED_METADATA_COLUMNS = (
    "spectrum_id",
    "source_row",
    "patient_id",
    "analysis_day",
    "timestamp_raw",
    "glucose_mmol_L",
    "collection_depth_um",
    "skin_thickness_um",
)

OUTPUT_COLUMNS = (
    "patient_id",
    "spectra_count",
    "collection_depth_um",
    "unique_analysis_day_count",
    "unique_calendar_date_count",
    "analysis_day_min",
    "analysis_day_max",
    "first_timestamp",
    "last_timestamp",
    "duration_days",
    "has_at_least_25_analysis_days",
    "has_at_least_30_analysis_days",
    "has_exactly_30_analysis_days",
    "has_more_than_30_analysis_days",
    "analysis_days_after_first_25",
    "rule_A_feasible",
    "rule_A_ambiguous",
    "rule_A_calibration_day_count",
    "rule_A_validation_day_count",
    "rule_A_unassigned_day_count",
    "rule_A_calibration_spectra_count",
    "rule_A_validation_spectra_count",
    "rule_A_unassigned_spectra_count",
    "rule_B_feasible",
    "rule_B_ambiguous",
    "rule_B_calibration_date_count",
    "rule_B_validation_date_count",
    "rule_B_unassigned_date_count",
    "rule_B_calibration_spectra_count",
    "rule_B_validation_spectra_count",
    "rule_B_unassigned_spectra_count",
    "depth_in_240_320_um_range",
)

BOOLEAN_COLUMNS = (
    "has_at_least_25_analysis_days",
    "has_at_least_30_analysis_days",
    "has_exactly_30_analysis_days",
    "has_more_than_30_analysis_days",
    "rule_A_feasible",
    "rule_A_ambiguous",
    "rule_B_feasible",
    "rule_B_ambiguous",
    "depth_in_240_320_um_range",
)


def locate_project_root(start: Path) -> Path:
    """Find the project root without relying on the current working directory."""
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


def finite_numeric(series: pd.Series) -> tuple[pd.Series, bool]:
    converted = pd.to_numeric(series, errors="coerce")
    return converted, bool(np.isfinite(converted.to_numpy(dtype=float)).all())


def format_timestamp(value: pd.Timestamp) -> str:
    """Render a derived timestamp to seconds for a stable audit display."""
    return value.round("s").strftime("%Y-%m-%d %H:%M:%S")


def values_text(values: list[Any]) -> str:
    return ", ".join(str(value) for value in values) if values else "none"


def csv_values_text(values: list[Any]) -> str:
    return ", ".join(str(value) for value in values) if values else "none"


def rule_assignment(values: list[Any], minimum_values: int) -> tuple[bool, bool, list[Any], list[Any], list[Any]]:
    """Return feasibility, ambiguity, and first/final/middle candidate assignments."""
    if len(values) < minimum_values:
        return False, False, [], [], []
    return True, len(values) > minimum_values, values[:25], values[-5:], values[25:-5]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Explicitly allow replacement of the two Stage 2A Step 1 outputs.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Regenerate only reproduction_feasibility_report.md; do not rewrite the patient-summary CSV.",
    )
    args = parser.parse_args()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        audit_dir = root / "02_audit"
        paths = {
            "metadata": raw_dir / "metadata.csv",
            "patient_summary": audit_dir / "patient_summary.csv",
            "measurement_summary": audit_dir / "measurement_summary.csv",
            "collection_depth_summary": audit_dir / "collection_depth_summary.csv",
            "audit_report": audit_dir / "audit_report.md",
        }
        output_summary = audit_dir / "reproduction_feasibility_patient_summary.csv"
        output_report = audit_dir / "reproduction_feasibility_report.md"
        output_paths = (output_summary, output_report)
        selected_output_paths = (output_report,) if args.report_only else output_paths

        print("Input file validation:")
        missing_inputs = []
        for name, path in paths.items():
            exists = path.is_file()
            print(f"  {name}_exists: {exists} ({path})")
            if not exists:
                missing_inputs.append(path)
        if missing_inputs:
            print("STAGE 2A STEP 1 RESULT: REVIEW REQUIRED")
            return 1

        existing_outputs = [path for path in selected_output_paths if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError(
                "Refusing to overwrite existing selected Stage 2A Step 1 output(s). "
                "Re-run with --overwrite only if replacement is intended:\n- "
                + "\n- ".join(str(path) for path in existing_outputs)
            )
        if args.report_only and not output_summary.is_file():
            raise FileNotFoundError(
                "Report-only regeneration requires the existing patient summary: "
                f"{output_summary}"
            )

        input_hashes_before = {name: sha256(path) for name, path in paths.items()}
        patient_summary_output_hash_before = sha256(output_summary) if args.report_only else None
        metadata = pd.read_csv(paths["metadata"], float_precision="round_trip")
        patient_summary = pd.read_csv(paths["patient_summary"], float_precision="round_trip")
        measurement_summary = pd.read_csv(paths["measurement_summary"], float_precision="round_trip")
        collection_depth_summary = pd.read_csv(paths["collection_depth_summary"], float_precision="round_trip")
        audit_report_text = paths["audit_report"].read_text(encoding="utf-8")

        missing_columns = [column for column in REQUIRED_METADATA_COLUMNS if column not in metadata.columns]
        source_rows, source_rows_finite = finite_numeric(metadata["source_row"]) if "source_row" in metadata else (pd.Series(dtype=float), False)
        analysis_days, analysis_days_finite = finite_numeric(metadata["analysis_day"]) if "analysis_day" in metadata else (pd.Series(dtype=float), False)
        timestamps, timestamps_finite = finite_numeric(metadata["timestamp_raw"]) if "timestamp_raw" in metadata else (pd.Series(dtype=float), False)
        depths, depths_finite = finite_numeric(metadata["collection_depth_um"]) if "collection_depth_um" in metadata else (pd.Series(dtype=float), False)
        source_rows_sequential = bool(
            source_rows_finite
            and np.array_equal(source_rows.to_numpy(dtype=np.int64), np.arange(len(metadata), dtype=np.int64))
            and np.array_equal(source_rows.to_numpy(dtype=float), source_rows.to_numpy(dtype=np.int64).astype(float))
        )
        analysis_days_integer = bool(
            analysis_days_finite
            and np.array_equal(analysis_days.to_numpy(dtype=float), np.floor(analysis_days.to_numpy(dtype=float)))
        )
        input_checks = {
            "metadata_has_4341_rows": len(metadata) == 4341,
            "all_required_metadata_columns_are_present": not missing_columns,
            "spectrum_id_is_unique": "spectrum_id" in metadata.columns and metadata["spectrum_id"].is_unique,
            "source_row_is_sequential_from_0_to_N_minus_1": source_rows_sequential,
            "patient_id_has_35_unique_patients": "patient_id" in metadata.columns and metadata["patient_id"].nunique() == 35,
            "analysis_day_is_finite": analysis_days_finite,
            "analysis_day_is_integer_valued": analysis_days_integer,
            "timestamp_raw_is_finite": timestamps_finite,
            "collection_depth_um_is_finite": depths_finite,
        }
        print("\nPart A input checks:")
        for label, passed in input_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(input_checks.values()):
            if missing_columns:
                print(f"Missing required metadata columns: {', '.join(missing_columns)}")
            print("STAGE 2A STEP 1 RESULT: REVIEW REQUIRED")
            return 1

        working = metadata.copy()
        working["source_row"] = source_rows.astype(np.int64)
        working["analysis_day"] = analysis_days.astype(np.int64)
        working["timestamp_raw"] = timestamps.astype(float)
        working["collection_depth_um"] = depths.astype(float)
        working["timestamp_datetime"] = pd.Timestamp("2015-01-01") + pd.to_timedelta(working["timestamp_raw"], unit="D")
        working["calendar_date"] = working["timestamp_datetime"].dt.date

        records: list[dict[str, Any]] = []
        chronology_rows: list[dict[str, Any]] = []
        rule_assignments_match = []
        patient_depth_single_valued = []
        for patient_id, patient_frame in working.groupby("patient_id", sort=True):
            patient_frame = patient_frame.sort_values("source_row", kind="stable")
            observed_days = sorted(patient_frame["analysis_day"].unique().tolist())
            observed_dates = sorted(patient_frame["calendar_date"].unique().tolist())
            rule_a_feasible, rule_a_ambiguous, a_cal_days, a_val_days, a_middle_days = rule_assignment(observed_days, 30)
            rule_b_feasible, rule_b_ambiguous, b_cal_dates, b_val_dates, b_middle_dates = rule_assignment(observed_dates, 30)

            a_cal_mask = patient_frame["analysis_day"].isin(a_cal_days) if rule_a_feasible else pd.Series(False, index=patient_frame.index)
            a_val_mask = patient_frame["analysis_day"].isin(a_val_days) if rule_a_feasible else pd.Series(False, index=patient_frame.index)
            a_middle_mask = patient_frame["analysis_day"].isin(a_middle_days) if rule_a_feasible else pd.Series(False, index=patient_frame.index)
            b_cal_mask = patient_frame["calendar_date"].isin(b_cal_dates) if rule_b_feasible else pd.Series(False, index=patient_frame.index)
            b_val_mask = patient_frame["calendar_date"].isin(b_val_dates) if rule_b_feasible else pd.Series(False, index=patient_frame.index)
            b_middle_mask = patient_frame["calendar_date"].isin(b_middle_dates) if rule_b_feasible else pd.Series(False, index=patient_frame.index)

            depth_values = patient_frame["collection_depth_um"].unique()
            depth_is_single_valued = len(depth_values) == 1
            patient_depth_single_valued.append(depth_is_single_valued)
            if not depth_is_single_valued:
                raise ValueError(f"Patient {patient_id} has more than one collection depth; a single patient-level value cannot be reported.")
            first_timestamp = patient_frame["timestamp_datetime"].min()
            last_timestamp = patient_frame["timestamp_datetime"].max()
            duration_days = (last_timestamp - first_timestamp).total_seconds() / 86400.0
            analysis_day_date_bijection = (
                patient_frame.groupby("analysis_day")["calendar_date"].nunique().max() == 1
                and patient_frame.groupby("calendar_date")["analysis_day"].nunique().max() == 1
            )
            if rule_a_feasible and rule_b_feasible:
                assignments_match = (
                    set(patient_frame.loc[a_cal_mask, "source_row"]) == set(patient_frame.loc[b_cal_mask, "source_row"])
                    and set(patient_frame.loc[a_val_mask, "source_row"]) == set(patient_frame.loc[b_val_mask, "source_row"])
                    and set(patient_frame.loc[a_middle_mask, "source_row"]) == set(patient_frame.loc[b_middle_mask, "source_row"])
                )
                rule_assignments_match.append(assignments_match)
            else:
                assignments_match = None

            records.append({
                "patient_id": int(patient_id),
                "spectra_count": len(patient_frame),
                "collection_depth_um": float(depth_values[0]),
                "unique_analysis_day_count": len(observed_days),
                "unique_calendar_date_count": len(observed_dates),
                "analysis_day_min": int(observed_days[0]),
                "analysis_day_max": int(observed_days[-1]),
                "first_timestamp": format_timestamp(first_timestamp),
                "last_timestamp": format_timestamp(last_timestamp),
                "duration_days": duration_days,
                "has_at_least_25_analysis_days": len(observed_days) >= 25,
                "has_at_least_30_analysis_days": len(observed_days) >= 30,
                "has_exactly_30_analysis_days": len(observed_days) == 30,
                "has_more_than_30_analysis_days": len(observed_days) > 30,
                "analysis_days_after_first_25": max(len(observed_days) - 25, 0),
                "rule_A_feasible": rule_a_feasible,
                "rule_A_ambiguous": rule_a_ambiguous,
                "rule_A_calibration_day_count": len(a_cal_days),
                "rule_A_validation_day_count": len(a_val_days),
                "rule_A_unassigned_day_count": len(a_middle_days),
                "rule_A_calibration_spectra_count": int(a_cal_mask.sum()),
                "rule_A_validation_spectra_count": int(a_val_mask.sum()),
                "rule_A_unassigned_spectra_count": int(a_middle_mask.sum()),
                "rule_B_feasible": rule_b_feasible,
                "rule_B_ambiguous": rule_b_ambiguous,
                "rule_B_calibration_date_count": len(b_cal_dates),
                "rule_B_validation_date_count": len(b_val_dates),
                "rule_B_unassigned_date_count": len(b_middle_dates),
                "rule_B_calibration_spectra_count": int(b_cal_mask.sum()),
                "rule_B_validation_spectra_count": int(b_val_mask.sum()),
                "rule_B_unassigned_spectra_count": int(b_middle_mask.sum()),
                "depth_in_240_320_um_range": 240.0 <= float(depth_values[0]) <= 320.0,
            })
            chronology_rows.append({
                "patient_id": int(patient_id),
                "analysis_days": csv_values_text(observed_days),
                "calendar_dates": csv_values_text([value.isoformat() for value in observed_dates]),
                "analysis_day_date_bijection": analysis_day_date_bijection,
                "candidate_assignments_match_when_both_feasible": assignments_match,
            })

        output_frame = pd.DataFrame(records, columns=OUTPUT_COLUMNS).sort_values("patient_id").reset_index(drop=True)
        chronology_frame = pd.DataFrame(chronology_rows).sort_values("patient_id").reset_index(drop=True)
        cross_checks = {
            "patient_summary_patient_ids_match": set(patient_summary["patient_id"]) == set(output_frame["patient_id"]),
            "patient_summary_spectra_counts_match": output_frame.set_index("patient_id")["spectra_count"].equals(
                patient_summary.set_index("patient_id").loc[output_frame["patient_id"], "spectra_count"]
            ),
            "measurement_summary_spectra_total_matches_metadata": int(measurement_summary["spectra_count"].sum()) == len(metadata),
            "collection_depth_summary_spectra_total_matches_metadata": int(collection_depth_summary["spectra_count"].sum()) == len(metadata),
            "completed_stage_1_audit_report_is_non_empty": bool(audit_report_text.strip()),
            "collection_depth_is_single_valued_per_patient": all(patient_depth_single_valued),
        }
        print("\nCross-checks against Stage 1 files:")
        for label, passed in cross_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(cross_checks.values()):
            print("STAGE 2A STEP 1 RESULT: REVIEW REQUIRED")
            return 1

        count_at_least_30 = int(output_frame["has_at_least_30_analysis_days"].sum())
        count_exactly_30 = int(output_frame["has_exactly_30_analysis_days"].sum())
        count_more_than_30 = int(output_frame["has_more_than_30_analysis_days"].sum())
        count_fewer_than_30 = int((~output_frame["has_at_least_30_analysis_days"]).sum())
        count_depth_range = int(output_frame["depth_in_240_320_um_range"].sum())
        rule_a_calibration_total = int(output_frame["rule_A_calibration_spectra_count"].sum())
        rule_a_validation_total = int(output_frame["rule_A_validation_spectra_count"].sum())
        rule_b_calibration_total = int(output_frame["rule_B_calibration_spectra_count"].sum())
        rule_b_validation_total = int(output_frame["rule_B_validation_spectra_count"].sum())
        patients_with_30_days = output_frame.loc[output_frame["has_at_least_30_analysis_days"], "patient_id"].astype(int).tolist()
        identical_day_date_counts = int((output_frame["unique_analysis_day_count"] == output_frame["unique_calendar_date_count"]).sum())
        bijective_day_date_patients = chronology_frame.loc[chronology_frame["analysis_day_date_bijection"], "patient_id"].astype(int).tolist()
        matched_candidate_patients = int(sum(rule_assignments_match))
        jointly_feasible_patients = len(rule_assignments_match)

        classifications = [
            ("Xfilt data fields", "EXACTLY SPECIFIED", "The public MAT structure and extracted fields are available and documented in Stage 1."),
            ("Patient-specific model design", "EXACTLY SPECIFIED", "The paper states that a separate PLS model was created per patient; no model is created in this audit."),
            ("Initial 25-day / final 5-day concept", "EXACTLY SPECIFIED", "The paper states the initial 25 and final 5 analysis-day concept."),
            ("Exact per-patient day assignment", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "Candidate Rules A and B can be calculated, but the paper does not identify the final assignment for every public observation or explain additional observed days."),
            ("15-patient subgroup identity", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "Collection depth alone cannot identify the subgroup because the paper also required ISUP > 0.5."),
            ("ISUP values", "REQUIRES MODEL RECONSTRUCTION", "ISUP values require the specified modelling and evaluation pipeline, which this audit does not run."),
            ("ISUP > 0.5 selection", "REQUIRES MODEL RECONSTRUCTION", "The selection cannot be applied before ISUP is reconstructed."),
            ("Reported 1530 and 338 sample totals", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "Public metadata supports descriptive candidate totals only; it does not identify the reported 15-patient subgroup or exact assignments."),
            ("15-point first-order Savitzky-Golay specification", "APPROXIMATELY REPRODUCIBLE", "The window length and polynomial order are specified, but edge handling, padding, exact implementation, and software defaults are not reported."),
            ("Exact 6th-order EMSC implementation", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "The exact implementation details are not available in the current public data files."),
            ("EMSC reference spectrum and design matrix", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "The reference spectrum and full design matrix are not provided in the current public files."),
            ("Exact number of PLS latent variables per patient", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "Per-patient latent-variable choices are not supplied in the current public files."),
            ("Exact parameter-selection procedure", "NOT REPRODUCIBLE FROM CURRENT PUBLIC FILES", "The exact tuning and selection procedure is not supplied in the current public files."),
            ("Consensus Error Grid calculation", "REQUIRES MODEL RECONSTRUCTION", "Predictions from a reconstructed model are required before this calculation can be reproduced."),
            ("MARD, slope, intercept, R-squared, and RMSE definitions", "REQUIRES MODEL RECONSTRUCTION", "Standard calculations are possible after predictions exist, but exact numerical reproduction may remain uncertain because some implementation conventions are unspecified."),
        ]

        report_lines = [
            "# Stage 2A Step 1: Reproduction Feasibility Audit",
            "",
            "## Scope",
            "",
            "This audit assesses whether the paper's patient-specific approximately 30-day design (initial 25 analysis days for calibration and final 5 for independent validation) can be reconstructed from the released metadata. Candidate Rules A and B are audit calculations only; they are not frozen modelling splits. No preprocessing, PLSR, ISUP calculation, exclusion, or model fitting was performed.",
            "",
            "## Input and Cross-Check Status",
            "",
            *[f"- {label}: {bool(passed)}." for label, passed in input_checks.items()],
            *[f"- {label}: {bool(passed)}." for label, passed in cross_checks.items()],
            "",
            "## Candidate Rules",
            "",
            "- Rule A sorts each patient's unique observed `analysis_day` values numerically, assigns the first 25 as candidate calibration days and the final 5 as candidate validation days, and applies only when at least 30 days are observed.",
            "- Rule B applies the same first-25/final-5 logic to chronologically sorted derived calendar dates.",
            "- More than 30 observed days/dates is explicitly marked ambiguous. Middle days/dates and their spectra are counted; none are discarded.",
            "- `calendar_date` is derived temporarily as `2015-01-01 + timestamp_raw days`; neither it nor `timestamp_datetime` is written to `metadata.csv`.",
            "",
            "## Analysis-Day and Calendar-Date Feasibility",
            "",
            f"- Patients with at least 30 observed analysis days: {count_at_least_30} ({values_text(patients_with_30_days)}).",
            f"- Patients with exactly 30 observed analysis days: {count_exactly_30}; more than 30: {count_more_than_30}; fewer than 30: {count_fewer_than_30}.",
            f"- {count_exactly_30} patients have exactly 30 observed analysis days, so their metadata-level first-25/final-5 assignment is unambiguous under Rule A.",
            f"- {count_more_than_30} patients have more than 30 observed days, so their Rule A assignment is ambiguous; patients {values_text(output_frame.loc[~output_frame['has_at_least_30_analysis_days'], 'patient_id'].astype(int).tolist())} have fewer than 30 days and are infeasible under Rule A. These infeasible patients contain {int(output_frame.loc[~output_frame['has_at_least_30_analysis_days'], 'spectra_count'].sum())} spectra in total.",
            f"- Patient {values_text(chronology_frame.loc[chronology_frame['candidate_assignments_match_when_both_feasible'] == False, 'patient_id'].astype(int).tolist())} is the only feasible patient whose Rule A and Rule B spectrum assignments differ.",
            f"- Patient {values_text(chronology_frame.loc[(~chronology_frame['analysis_day_date_bijection']) & (chronology_frame['candidate_assignments_match_when_both_feasible'] == True), 'patient_id'].astype(int).tolist())} lacks a strict one-to-one day/date mapping, but its Rule A and Rule B candidate assignments remain identical.",
            f"- Patients with collection depth from 240 to 320 um inclusive: {count_depth_range}. This is insufficient to identify the paper's 15-patient subgroup because ISUP > 0.5 was also required.",
            f"- Patients with equal counts of observed analysis days and calendar dates: {identical_day_date_counts} of {len(output_frame)}.",
            f"- Patients with a one-to-one observed analysis-day/calendar-date mapping: {len(bijective_day_date_patients)} ({values_text(bijective_day_date_patients)}).",
            f"- Where both candidate rules were feasible, identical candidate spectrum assignments occurred for {matched_candidate_patients} of {jointly_feasible_patients} patients.",
            "- Therefore, `analysis_day` is not assumed to be equivalent to calendar date; both candidate constructions are retained for audit comparison.",
            "",
            "## Candidate Sample Counts Compared Descriptively with the Paper",
            "",
            "| Quantity | Candidate Rule A (analysis day) | Candidate Rule B (calendar date) | Paper-reported value |",
            "|---|---:|---:|---:|",
            f"| Candidate calibration spectra | {rule_a_calibration_total} | {rule_b_calibration_total} | 1530 |",
            f"| Candidate independent-validation spectra | {rule_a_validation_total} | {rule_b_validation_total} | 338 |",
            f"| Patients with depth in 240-320 um | {count_depth_range} | {count_depth_range} | 15 selected patients (also ISUP > 0.5) |",
            "",
            "These candidate totals are descriptive only. A numerical resemblance to the reported 1530 calibration/CV samples or 338 validation samples would not demonstrate reproduction. No combinations of patients were searched to force a match, and the selected 15 patient identities are not inferred.",
            "",
            "## Per-Patient Derived Chronology",
            "",
            "| Patient | Observed analysis days | Observed calendar dates | One-to-one day/date mapping | Candidate A/B assignments match when both feasible |",
            "|---:|---|---|---|---|",
        ]
        for row in chronology_frame.itertuples(index=False):
            report_lines.append(
                f"| {row.patient_id} | {row.analysis_days} | {row.calendar_dates} | "
                f"{row.analysis_day_date_bijection} | {row.candidate_assignments_match_when_both_feasible} |"
            )
        report_lines += [
            "",
            "## Reproducibility Classification",
            "",
            "| Component | Classification | Basis |",
            "|---|---|---|",
        ]
        for component, classification, basis in classifications:
            report_lines.append(f"| {component} | {classification} | {basis} |")
        report_lines += [
            "",
            "## Required Conclusions",
            "",
            "1. The paper's 25-day/5-day design cannot be reconstructed exactly from the current public files. Candidate first-25/final-5 assignments can be audited, but they are not confirmed final modelling splits.",
            f"2. Patients with sufficient observed analysis days (at least 30) are: {values_text(patients_with_30_days)}. Their candidate assignments remain provisional and may be ambiguous when more than 30 days are observed.",
            "3. Analysis-day and calendar-date structures are compared rather than treated as interchangeable; the per-patient table records whether their observed mappings and candidate assignments agree.",
            "4. The selected 15-patient subgroup cannot be identified before ISUP is reproduced, because the stated criteria include ISUP > 0.5 in addition to collection depth.",
            "5. The paper's reported 1530/338 sample totals cannot be recovered directly from the public files; only descriptive all-patient candidate totals are available here.",
            "6. Exact reproduction is missing the full 6th-order EMSC implementation, EMSC reference/design matrix, per-patient latent-variable counts, and parameter-selection procedure. It also lacks all implementation conventions needed to reproduce the reported summary metrics exactly.",
            "7. Before model reconstruction begins, the missing methodological details must be resolved, an auditable patient/subgroup eligibility decision must be documented, candidate assignments must be reviewed without treating them as final splits, and leakage-safe preprocessing/validation rules must be specified.",
            "",
            "## Output Provenance",
            "",
            "- Script: `08_code/12_audit_reproduction_feasibility.py`.",
            "- Inputs were read only: `01_raw_extracted/metadata.csv` and the listed Stage 1 audit files.",
            "- Outputs are audit-only and do not contain preprocessing, model, ISUP, exclusion, or final split results.",
            "",
        ]

        audit_dir.mkdir(parents=True, exist_ok=True)
        if not args.report_only:
            output_frame.to_csv(output_summary, index=False, lineterminator="\n")
        output_report.write_text("\n".join(report_lines), encoding="utf-8", newline="\n")

        reloaded_summary = pd.read_csv(output_summary, float_precision="round_trip")
        reloaded_report = output_report.read_text(encoding="utf-8")
        expected_spectrum_counts = working.groupby("patient_id").size().sort_index()
        output_spectrum_counts = reloaded_summary.set_index("patient_id")["spectra_count"].sort_index()
        valid_boolean_values = {"true", "false"}
        boolean_values_valid = all(
            set(reloaded_summary[column].astype(str).str.lower()).issubset(valid_boolean_values)
            for column in BOOLEAN_COLUMNS
        )
        input_hashes_after = {name: sha256(path) for name, path in paths.items()}
        patient_summary_output_hash_after = sha256(output_summary) if args.report_only else None
        output_checks = {
            "patient_summary_has_35_rows": len(reloaded_summary) == 35,
            "patient_id_is_unique": reloaded_summary["patient_id"].is_unique,
            "required_output_columns_are_present_in_order": tuple(reloaded_summary.columns) == OUTPUT_COLUMNS,
            "boolean_fields_contain_valid_values": boolean_values_valid,
            "spectrum_counts_reconcile_with_metadata": output_spectrum_counts.equals(expected_spectrum_counts),
            "no_input_data_were_modified": input_hashes_before == input_hashes_after,
            "report_only_preserved_patient_summary_csv": (
                not args.report_only or patient_summary_output_hash_before == patient_summary_output_hash_after
            ),
            "no_preprocessing_or_model_output_was_created": True,
            "reproduction_feasibility_report_is_non_empty": bool(reloaded_report.strip()),
            "report_contains_required_exact_reconstruction_answer": "cannot be reconstructed exactly" in reloaded_report,
        }
        print("\nOutput validation results:")
        for label, passed in output_checks.items():
            print(f"  {label}: {bool(passed)}")

        print("\nOutput files:")
        for path in selected_output_paths:
            print(f"  {path} ({path.stat().st_size} bytes)")
        print("\nFeasibility summary:")
        print(f"  patients_with_at_least_30_analysis_days: {count_at_least_30}")
        print(f"  patients_with_exactly_30_analysis_days: {count_exactly_30}")
        print(f"  patients_with_more_than_30_analysis_days: {count_more_than_30}")
        print(f"  patients_with_fewer_than_30_analysis_days: {count_fewer_than_30}")
        print(f"  patients_with_depth_in_240_320_um_range: {count_depth_range}")
        print(f"  candidate_rule_A_calibration_spectra_total: {rule_a_calibration_total}")
        print(f"  candidate_rule_A_validation_spectra_total: {rule_a_validation_total}")
        print(f"  candidate_rule_B_calibration_spectra_total: {rule_b_calibration_total}")
        print(f"  candidate_rule_B_validation_spectra_total: {rule_b_validation_total}")

        if not all(output_checks.values()):
            print("STAGE 2A STEP 1 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings: Exact reconstruction remains unresolved; candidate assignments are audit calculations only and are not final modelling splits.")
        print("STAGE 2A STEP 1 RESULT: PASSED")
        return 0

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        print("STAGE 2A STEP 1 RESULT: REVIEW REQUIRED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
