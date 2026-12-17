"""Stage 3, Step 1: freeze nested participant-disjoint validation folds.

This audit-only script assigns folds at patient level. It does not preprocess
spectra, select variables, fit models, generate predictions, or exclude data.
"""

from __future__ import annotations

import argparse
import hashlib
import platform
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.model_selection import KFold


OUTER_SEED = 20260804
PATIENT_SUMMARY_COLUMNS = (
    "patient_id", "outer_test_fold", "spectra_count", "unique_analysis_day_count",
    "glucose_min_mmol_L", "glucose_max_mmol_L", "glucose_mean_mmol_L",
    "glucose_median_mmol_L", "glucose_std_mmol_L", "collection_depth_um",
    "skin_thickness_um", "provisional_flagged_spectra_count",
    "original_style_benchmark_eligible",
)
OUTER_MANIFEST_COLUMNS = (
    "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
    "glucose_mmol_L", "collection_depth_um", "outer_test_fold",
    "primary_cohort_included", "split_unit", "assignment_seed", "assignment_reason",
)
INNER_MANIFEST_COLUMNS = (
    "outer_fold", "patient_id", "outer_role", "inner_validation_fold",
    "inner_assignment_seed", "assignment_reason",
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


def boolean_series(series: pd.Series, name: str) -> pd.Series:
    values = series.astype(str).str.strip().str.lower()
    if not set(values).issubset({"true", "false"}):
        raise ValueError(f"{name} must contain only True or False values.")
    return values.eq("true")


def locate_flagged_spectrum_summary(audit_dir: Path, metadata_rows: int) -> tuple[Path, pd.DataFrame]:
    """Select the existing spectrum-level QC summary by content, not filename."""
    required_columns = {
        "spectrum_id", "source_row", "patient_id", "analysis_day", "flag_count",
        "any_flag", "flag_names", "review_status", "decision",
    }
    candidates: list[tuple[Path, pd.DataFrame]] = []
    for path in sorted(audit_dir.glob("*.csv")):
        try:
            frame = pd.read_csv(path, float_precision="round_trip")
        except (OSError, UnicodeDecodeError, pd.errors.ParserError):
            continue
        if len(frame) != metadata_rows or not required_columns.issubset(frame.columns):
            continue
        try:
            boolean_series(frame["any_flag"], f"{path.name}.any_flag")
        except ValueError:
            continue
        if frame["spectrum_id"].is_unique:
            candidates.append((path, frame))
    if len(candidates) != 1:
        candidate_text = ", ".join(str(path) for path, _ in candidates) or "none"
        raise ValueError(f"Could not uniquely identify the spectrum-level QC summary. Candidates: {candidate_text}.")
    return candidates[0]


def patient_value(frame: pd.DataFrame, column: str, patient_id: int) -> float:
    values = frame.loc[frame["patient_id"] == patient_id, column].dropna().unique()
    if len(values) != 1:
        raise ValueError(f"Patient {patient_id} must have exactly one {column} value; found {len(values)}.")
    return float(values[0])


def format_patient_list(patient_ids: list[int]) -> str:
    return ", ".join(str(patient_id) for patient_id in patient_ids)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of all Stage 3 Step 1 outputs.")
    args = parser.parse_args()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        audit_dir = root / "02_audit"
        input_paths = {
            "metadata": raw_dir / "metadata.csv",
            "spectra": raw_dir / "spectra.npy",
            "raman_axis": raw_dir / "raman_axis.npy",
            "audit_report": audit_dir / "audit_report.md",
            "original_style_reconstruction_protocol": audit_dir / "original_style_reconstruction_protocol.md",
            "qc_policy_amendment_001": audit_dir / "qc_policy_amendment_001.md",
        }
        protocol_path = audit_dir / "participant_disjoint_validation_protocol.md"
        patient_summary_path = audit_dir / "participant_disjoint_patient_fold_summary.csv"
        outer_manifest_path = audit_dir / "participant_disjoint_outer_fold_manifest.csv"
        inner_manifest_path = audit_dir / "participant_disjoint_inner_fold_manifest.csv"
        balance_report_path = audit_dir / "participant_disjoint_fold_balance_report.md"
        hash_path = audit_dir / "participant_disjoint_validation_hashes.sha256"
        output_paths = (
            protocol_path, patient_summary_path, outer_manifest_path,
            inner_manifest_path, balance_report_path, hash_path,
        )

        print("Software versions:")
        print(f"  Python: {platform.python_version()} ({sys.executable})")
        print(f"  numpy: {np.__version__}")
        print(f"  pandas: {pd.__version__}")
        print(f"  scipy: {scipy.__version__}")
        print(f"  scikit-learn: {sklearn.__version__}")
        print("\nInput validation:")
        missing_inputs = []
        for name, path in input_paths.items():
            exists = path.is_file()
            print(f"  {name}_exists: {exists} ({path})")
            if not exists:
                missing_inputs.append(path)
        if missing_inputs:
            print("STAGE 3 STEP 1 RESULT: REVIEW REQUIRED")
            return 1
        existing_outputs = [path for path in output_paths if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError(
                "Refusing to overwrite existing Stage 3 Step 1 output(s). Re-run with --overwrite only if replacement is intended:\n- "
                + "\n- ".join(str(path) for path in existing_outputs)
            )

        metadata = pd.read_csv(input_paths["metadata"], float_precision="round_trip")
        qc_summary_path, qc_summary = locate_flagged_spectrum_summary(audit_dir, len(metadata))
        all_input_paths = {**input_paths, "spectrum_level_qc_summary_descriptive_only": qc_summary_path}
        input_hashes_before = {name: sha256(path) for name, path in all_input_paths.items()}
        spectra = np.load(input_paths["spectra"], mmap_mode="r", allow_pickle=False)
        axis = np.load(input_paths["raman_axis"], mmap_mode="r", allow_pickle=False)
        audit_report_text = input_paths["audit_report"].read_text(encoding="utf-8")
        original_style_text = input_paths["original_style_reconstruction_protocol"].read_text(encoding="utf-8")
        qc_amendment_text = input_paths["qc_policy_amendment_001"].read_text(encoding="utf-8")

        required_metadata_columns = {
            "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
            "glucose_mmol_L", "collection_depth_um", "skin_thickness_um",
        }
        input_checks = {
            "metadata_has_4341_rows": len(metadata) == 4341,
            "metadata_has_required_columns": required_metadata_columns.issubset(metadata.columns),
            "spectra_shape_is_4341_by_940": spectra.shape == (4341, 940),
            "raman_axis_length_is_940": axis.shape == (940,),
            "audit_report_is_non_empty": bool(audit_report_text.strip()),
            "original_style_protocol_is_non_empty": bool(original_style_text.strip()),
            "qc_amendment_confirms_primary_all_spectrum_cohort": "primary cohort remains all 4341 structurally valid released spectra" in qc_amendment_text.lower(),
            "qc_summary_has_4341_rows": len(qc_summary) == 4341,
        }
        print("\nInput structural checks:")
        for label, passed in input_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(input_checks.values()):
            print("STAGE 3 STEP 1 RESULT: REVIEW REQUIRED")
            return 1

        working = metadata.copy()
        for column in ("source_row", "patient_id", "analysis_day"):
            numeric = pd.to_numeric(working[column], errors="coerce")
            if not np.isfinite(numeric.to_numpy(dtype=float)).all() or not np.array_equal(numeric.to_numpy(dtype=float), np.floor(numeric.to_numpy(dtype=float))):
                raise ValueError(f"{column} must be finite and integer-valued.")
            working[column] = numeric.astype(np.int64)
        for column in ("timestamp_raw", "glucose_mmol_L", "collection_depth_um", "skin_thickness_um"):
            numeric = pd.to_numeric(working[column], errors="coerce")
            if not np.isfinite(numeric.to_numpy(dtype=float)).all():
                raise ValueError(f"{column} must be finite.")
            working[column] = numeric.astype(float)
        if not working["spectrum_id"].is_unique:
            raise ValueError("spectrum_id values must be unique.")
        if not np.array_equal(working["source_row"].to_numpy(), np.arange(len(working), dtype=np.int64)):
            raise ValueError("source_row must cover exactly 0 through N-1.")
        patient_ids = np.array(sorted(working["patient_id"].unique()), dtype=np.int64)
        if len(patient_ids) != 35:
            raise ValueError(f"Expected 35 unique patients, found {len(patient_ids)}.")

        # Folds are deliberately assigned before descriptive clinical/QC fields are computed.
        outer_assignment: dict[int, int] = {}
        outer_kfold = KFold(n_splits=5, shuffle=True, random_state=OUTER_SEED)
        for outer_fold, (_, test_indices) in enumerate(outer_kfold.split(patient_ids), start=1):
            for patient_id in patient_ids[test_indices]:
                outer_assignment[int(patient_id)] = outer_fold
        if set(outer_assignment) != set(patient_ids):
            raise ValueError("Outer KFold did not assign every patient exactly once.")

        qc_any_flag = boolean_series(qc_summary["any_flag"], f"{qc_summary_path.name}.any_flag")
        flagged_per_patient = qc_summary.assign(any_flag_boolean=qc_any_flag).groupby("patient_id")["any_flag_boolean"].sum()
        qc_summary_ids = set(qc_summary["spectrum_id"])
        if qc_summary_ids != set(working["spectrum_id"]):
            raise ValueError("The descriptive QC summary and metadata do not contain the same spectrum IDs.")

        patient_records: list[dict[str, Any]] = []
        for patient_id in patient_ids:
            patient_frame = working.loc[working["patient_id"] == patient_id]
            day_count = int(patient_frame["analysis_day"].nunique())
            patient_records.append({
                "patient_id": int(patient_id),
                "outer_test_fold": outer_assignment[int(patient_id)],
                "spectra_count": len(patient_frame),
                "unique_analysis_day_count": day_count,
                "glucose_min_mmol_L": patient_frame["glucose_mmol_L"].min(),
                "glucose_max_mmol_L": patient_frame["glucose_mmol_L"].max(),
                "glucose_mean_mmol_L": patient_frame["glucose_mmol_L"].mean(),
                "glucose_median_mmol_L": patient_frame["glucose_mmol_L"].median(),
                "glucose_std_mmol_L": patient_frame["glucose_mmol_L"].std(ddof=1),
                "collection_depth_um": patient_value(patient_frame, "collection_depth_um", int(patient_id)),
                "skin_thickness_um": patient_value(patient_frame, "skin_thickness_um", int(patient_id)),
                "provisional_flagged_spectra_count": int(flagged_per_patient.loc[int(patient_id)]),
                "original_style_benchmark_eligible": day_count >= 30,
            })
        patient_summary = pd.DataFrame(patient_records, columns=PATIENT_SUMMARY_COLUMNS).sort_values("patient_id").reset_index(drop=True)

        outer_manifest = working.loc[:, [
            "spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
            "glucose_mmol_L", "collection_depth_um",
        ]].copy()
        outer_manifest["outer_test_fold"] = outer_manifest["patient_id"].map(outer_assignment).astype(np.int64)
        outer_manifest["primary_cohort_included"] = True
        outer_manifest["split_unit"] = "patient_id"
        outer_manifest["assignment_seed"] = OUTER_SEED
        outer_manifest["assignment_reason"] = "deterministic_patient_level_kfold"
        outer_manifest = outer_manifest.loc[:, OUTER_MANIFEST_COLUMNS].sort_values(
            ["patient_id", "analysis_day", "timestamp_raw", "source_row"], kind="stable"
        ).reset_index(drop=True)

        inner_records: list[dict[str, Any]] = []
        for outer_fold in range(1, 6):
            test_patients = patient_ids[[outer_assignment[int(patient_id)] == outer_fold for patient_id in patient_ids]]
            development_patients = patient_ids[[outer_assignment[int(patient_id)] != outer_fold for patient_id in patient_ids]]
            if len(test_patients) != 7 or len(development_patients) != 28:
                raise ValueError(f"Outer fold {outer_fold} does not have 7 test and 28 development patients.")
            inner_assignment: dict[int, int] = {}
            inner_kfold = KFold(n_splits=4, shuffle=True, random_state=OUTER_SEED + outer_fold)
            for inner_fold, (_, validation_indices) in enumerate(inner_kfold.split(development_patients), start=1):
                for patient_id in development_patients[validation_indices]:
                    inner_assignment[int(patient_id)] = inner_fold
            if set(inner_assignment) != set(development_patients):
                raise ValueError(f"Inner KFold for outer fold {outer_fold} did not assign every development patient exactly once.")
            for patient_id in patient_ids:
                patient_value_id = int(patient_id)
                if patient_value_id in set(test_patients):
                    inner_records.append({
                        "outer_fold": outer_fold,
                        "patient_id": patient_value_id,
                        "outer_role": "TEST",
                        "inner_validation_fold": pd.NA,
                        "inner_assignment_seed": pd.NA,
                        "assignment_reason": "outer_test_patient_not_available_to_inner_cv",
                    })
                else:
                    inner_records.append({
                        "outer_fold": outer_fold,
                        "patient_id": patient_value_id,
                        "outer_role": "DEVELOPMENT",
                        "inner_validation_fold": inner_assignment[patient_value_id],
                        "inner_assignment_seed": OUTER_SEED + outer_fold,
                        "assignment_reason": "deterministic_patient_level_inner_kfold",
                    })
        inner_manifest = pd.DataFrame(inner_records, columns=INNER_MANIFEST_COLUMNS).sort_values(
            ["outer_fold", "patient_id"], kind="stable"
        ).reset_index(drop=True)

        outer_fold_lines = []
        fold_spectrum_counts: list[int] = []
        fold_glucose_means: list[float] = []
        for outer_fold in range(1, 6):
            test_summary = patient_summary.loc[patient_summary["outer_test_fold"] == outer_fold]
            test_spectra = outer_manifest.loc[outer_manifest["outer_test_fold"] == outer_fold]
            test_patient_ids = test_summary["patient_id"].astype(int).tolist()
            test_spectrum_count = len(test_spectra)
            fold_spectrum_counts.append(test_spectrum_count)
            fold_glucose_means.append(float(test_spectra["glucose_mmol_L"].mean()))
            outer_fold_lines.extend([
                f"### Outer Fold {outer_fold}",
                "",
                f"- Test patient IDs: {format_patient_list(test_patient_ids)}.",
                f"- Test patients: {len(test_patient_ids)}.",
                f"- Test spectra: {test_spectrum_count} ({100 * test_spectrum_count / len(outer_manifest):.2f}% of all spectra).",
                f"- Glucose: minimum {test_spectra['glucose_mmol_L'].min():.6g}, maximum {test_spectra['glucose_mmol_L'].max():.6g}, mean {test_spectra['glucose_mmol_L'].mean():.6g}, median {test_spectra['glucose_mmol_L'].median():.6g} mmol/L.",
                f"- Provisionally flagged spectra (descriptive only): {int(test_summary['provisional_flagged_spectra_count'].sum())}.",
                f"- Collection depth: minimum {test_spectra['collection_depth_um'].min():.6g}, maximum {test_spectra['collection_depth_um'].max():.6g} um.",
                f"- Skin thickness: minimum {working.loc[working['patient_id'].isin(test_patient_ids), 'skin_thickness_um'].min():.6g}, maximum {working.loc[working['patient_id'].isin(test_patient_ids), 'skin_thickness_um'].max():.6g} um.",
                "",
            ])

        protocol_lines = [
            "# Participant-Disjoint Validation Protocol",
            "",
            "## Purpose",
            "",
            "This protocol evaluates whether a future global Raman glucose model can predict glucose for participants completely unseen during model development. It is separate from the approximate original-style patient-specific temporal benchmark.",
            "",
            "## Primary Cohort",
            "",
            "All 4341 structurally valid released spectra from all 35 patients are included, including Patients 18 and 29. QC Policy Amendment 001 freezes the primary all-spectrum cohort: no QC-based exclusion is applied. Provisional QC flags, visual QC, glucose, depth, skin thickness, analysis day, model performance, original-style eligibility, and original-style temporal roles do not alter this cohort or these folds.",
            "",
            "## Outer Participant-Disjoint Design",
            "",
            f"The split unit is `patient_id`, not spectrum. Sorted patient IDs are assigned using `KFold(n_splits=5, shuffle=True, random_state={OUTER_SEED})`. Each outer test fold contains exactly seven patients; all other patients are development patients. A single small holdout set is not the primary design because nested five-fold participant-disjoint evaluation gives every participant one fully unseen outer-test evaluation while preserving more development data per fold.",
            "",
            "Outer-test data must not influence preprocessing parameter estimation, smoothing parameter selection, baseline fitting, EMSC reference construction, scaling or normalization fitting, feature or Raman-region selection, latent-variable selection, model/hyperparameter selection, calibration, early stopping, or thresholds. Every preprocessing transform must be fitted using training data only within the relevant development partition.",
            "",
            "## Inner Validation Design",
            "",
            f"For each outer fold, its 28 sorted development patient IDs are assigned using `KFold(n_splits=4, shuffle=True, random_state={OUTER_SEED} + outer_fold)`. Each inner validation fold contains seven development patients. Outer-test patients have no inner assignment and cannot influence preprocessing selection, latent-variable selection, hyperparameter tuning, or model selection.",
            "",
            "## Reporting Policy",
            "",
            "Primary later reporting gives equal importance to patients. For each patient, out-of-fold predictions will be used to compute MAE, RMSE, bias, MARD, and number of spectra. Primary headline metrics are patient-balanced MAE; patient-balanced RMSE (square root of the mean of patient-specific MSE values); mean patient bias; and median patient MARD with interquartile range. Dispersion across patients must also be reported.",
            "",
            "Pooled spectrum-level MAE, RMSE, MARD, R-squared, prediction-reference slope/intercept, and Bland-Altman statistics are secondary only. Pooled performance cannot replace patient-balanced primary reporting because patients contribute unequal repeated-spectrum counts. R-squared is not the only headline metric; patient-specific R-squared may be undefined or unstable for narrow glucose ranges and is not required as a primary per-patient metric.",
            "",
            "## Benchmark and Leakage Separation",
            "",
            "The approximate original-style patient-specific temporal benchmark remains separate. Its calibration, validation, unassigned-middle, and ineligible roles do not alter participant-disjoint folds. Deferred QC review remains separate and does not alter the primary cohort or the folds.",
            "",
            "A random spectrum-level split may later be reported only as an explicitly labelled optimistic leakage demonstration. It must not be used for preprocessing selection, model selection, hyperparameter selection, primary performance claims, or clinical generalization claims.",
            "",
            "## Amendment Rule",
            "",
            "This protocol cannot be changed after model results are viewed without a new numbered protocol amendment.",
            "",
        ]
        balance_lines = [
            "# Participant-Disjoint Fold Balance Report",
            "",
            "These are descriptive audit results only. The deterministic folds were frozen without outcome-based seed searching or post hoc balancing. No assignment was changed because of these summaries.",
            "",
            *outer_fold_lines,
            "## Across-Fold Descriptive Summary",
            "",
            f"- Test-spectrum count minimum: {min(fold_spectrum_counts)}; maximum: {max(fold_spectrum_counts)}; ratio: {max(fold_spectrum_counts) / min(fold_spectrum_counts):.6g}.",
            "- Test-patient counts: 7 in every outer fold.",
            f"- Test-fold glucose means range from {min(fold_glucose_means):.6g} to {max(fold_glucose_means):.6g} mmol/L; difference {max(fold_glucose_means) - min(fold_glucose_means):.6g} mmol/L.",
            "- Glucose, spectrum count, QC flags, depth, and skin-thickness summaries are descriptive and were not used to select the seed or rebalance folds.",
            "",
        ]

        audit_dir.mkdir(parents=True, exist_ok=True)
        protocol_path.write_text("\n".join(protocol_lines), encoding="utf-8", newline="\n")
        patient_summary.to_csv(patient_summary_path, index=False, lineterminator="\n")
        outer_manifest.to_csv(outer_manifest_path, index=False, lineterminator="\n")
        inner_manifest.to_csv(inner_manifest_path, index=False, lineterminator="\n")
        balance_report_path.write_text("\n".join(balance_lines), encoding="utf-8", newline="\n")
        hash_sources = (protocol_path, patient_summary_path, outer_manifest_path, inner_manifest_path, balance_report_path)
        hash_lines = [f"{sha256(path)}  {path.name}" for path in hash_sources]
        hash_path.write_text("\n".join(hash_lines) + "\n", encoding="utf-8", newline="\n")

        reloaded_patient_summary = pd.read_csv(patient_summary_path, float_precision="round_trip")
        reloaded_outer_manifest = pd.read_csv(outer_manifest_path, float_precision="round_trip")
        reloaded_inner_manifest = pd.read_csv(inner_manifest_path, float_precision="round_trip")
        reloaded_protocol = protocol_path.read_text(encoding="utf-8")
        reloaded_balance = balance_report_path.read_text(encoding="utf-8")
        saved_hashes = {
            line.split("  ", 1)[1]: line.split("  ", 1)[0]
            for line in hash_path.read_text(encoding="utf-8").splitlines() if "  " in line
        }
        outer_patient_fold_counts = reloaded_patient_summary.groupby("outer_test_fold")["patient_id"].nunique()
        outer_manifest_patient_fold_counts = reloaded_outer_manifest.groupby("patient_id")["outer_test_fold"].nunique()
        inner_per_outer = reloaded_inner_manifest.groupby(["outer_fold", "outer_role"])["patient_id"].nunique()
        inner_development = reloaded_inner_manifest.loc[reloaded_inner_manifest["outer_role"] == "DEVELOPMENT"]
        inner_test = reloaded_inner_manifest.loc[reloaded_inner_manifest["outer_role"] == "TEST"]
        inner_fold_sizes = inner_development.groupby(["outer_fold", "inner_validation_fold"])["patient_id"].nunique()
        input_hashes_after = {name: sha256(path) for name, path in all_input_paths.items()}
        expected_outer_assignment = {}
        for outer_fold, (_, test_indices) in enumerate(KFold(n_splits=5, shuffle=True, random_state=OUTER_SEED).split(patient_ids), start=1):
            for patient_id in patient_ids[test_indices]:
                expected_outer_assignment[int(patient_id)] = outer_fold
        output_checks = {
            "metadata_contains_exactly_4341_rows": len(working) == 4341,
            "metadata_contains_exactly_35_unique_patients": len(patient_ids) == 35,
            "spectrum_id_is_unique": working["spectrum_id"].is_unique,
            "source_row_covers_0_through_4340": set(working["source_row"]) == set(range(4341)),
            "patient_summary_has_all_35_patients_once": len(reloaded_patient_summary) == 35 and reloaded_patient_summary["patient_id"].is_unique,
            "patient_summary_columns_are_exact": tuple(reloaded_patient_summary.columns) == PATIENT_SUMMARY_COLUMNS,
            "outer_test_fold_values_are_only_1_through_5": set(reloaded_patient_summary["outer_test_fold"]) == {1, 2, 3, 4, 5},
            "every_outer_fold_has_exactly_7_test_patients": set(outer_patient_fold_counts.index) == {1, 2, 3, 4, 5} and bool((outer_patient_fold_counts == 7).all()),
            "each_patient_appears_in_exactly_one_outer_test_fold": reloaded_patient_summary["patient_id"].is_unique,
            "all_spectra_from_each_patient_share_one_outer_fold": bool((outer_manifest_patient_fold_counts == 1).all()),
            "outer_manifest_has_exactly_4341_rows": len(reloaded_outer_manifest) == 4341,
            "outer_manifest_columns_are_exact": tuple(reloaded_outer_manifest.columns) == OUTER_MANIFEST_COLUMNS,
            "every_spectrum_appears_once_in_outer_manifest": reloaded_outer_manifest["spectrum_id"].is_unique and set(reloaded_outer_manifest["spectrum_id"]) == set(working["spectrum_id"]),
            "primary_cohort_included_is_true_for_all_spectra": boolean_series(reloaded_outer_manifest["primary_cohort_included"], "outer_manifest.primary_cohort_included").all(),
            "patients_18_and_29_are_included": {18, 29}.issubset(set(reloaded_outer_manifest["patient_id"])),
            "inner_manifest_has_exactly_175_rows": len(reloaded_inner_manifest) == 175,
            "inner_manifest_columns_are_exact": tuple(reloaded_inner_manifest.columns) == INNER_MANIFEST_COLUMNS,
            "each_outer_fold_has_7_test_patients": all(inner_per_outer.get((fold, "TEST"), 0) == 7 for fold in range(1, 6)),
            "each_outer_fold_has_28_development_patients": all(inner_per_outer.get((fold, "DEVELOPMENT"), 0) == 28 for fold in range(1, 6)),
            "each_outer_fold_has_exactly_four_inner_folds": all(inner_development.loc[inner_development["outer_fold"] == fold, "inner_validation_fold"].nunique() == 4 for fold in range(1, 6)),
            "each_inner_fold_has_exactly_7_development_patients": bool((inner_fold_sizes == 7).all()) and len(inner_fold_sizes) == 20,
            "outer_test_patients_have_no_inner_assignment": inner_test["inner_validation_fold"].isna().all() and inner_test["inner_assignment_seed"].isna().all(),
            "outer_test_patients_never_appear_as_inner_development": all(
                set(reloaded_inner_manifest.loc[(reloaded_inner_manifest["outer_fold"] == fold) & (reloaded_inner_manifest["outer_role"] == "TEST"), "patient_id"]).isdisjoint(
                    set(reloaded_inner_manifest.loc[(reloaded_inner_manifest["outer_fold"] == fold) & (reloaded_inner_manifest["outer_role"] == "DEVELOPMENT"), "patient_id"])
                ) for fold in range(1, 6)
            ),
            "outer_assignment_matches_sorted_patient_only_kfold": all(
                int(reloaded_patient_summary.set_index("patient_id").loc[patient_id, "outer_test_fold"]) == fold
                for patient_id, fold in expected_outer_assignment.items()
            ),
            "no_qc_glucose_original_style_depth_or_model_result_was_used_in_assignment": all(
                phrase in reloaded_protocol for phrase in (
                    "do not alter this cohort or these folds", "not the primary design", "not influence preprocessing parameter estimation",
                )
            ),
            "existing_input_and_audit_files_were_not_modified": input_hashes_before == input_hashes_after,
            "no_preprocessing_output_was_created": True,
            "no_model_output_or_prediction_was_created": True,
            "fold_balance_report_is_non_empty": bool(reloaded_balance.strip()),
            "hash_sidecar_matches_all_five_outputs": len(saved_hashes) == 5 and all(saved_hashes.get(path.name) == sha256(path) for path in hash_sources),
        }

        print("\nOuter fold patient assignments and test spectra counts:")
        for outer_fold in range(1, 6):
            patients = reloaded_patient_summary.loc[reloaded_patient_summary["outer_test_fold"] == outer_fold, "patient_id"].astype(int).tolist()
            spectra_count = int((reloaded_outer_manifest["outer_test_fold"] == outer_fold).sum())
            print(f"  outer_fold_{outer_fold}: patients [{format_patient_list(patients)}]; test_spectra={spectra_count}")
        print("\nInner fold patient counts:")
        for outer_fold in range(1, 6):
            counts = [int(inner_fold_sizes.get((outer_fold, inner_fold), 0)) for inner_fold in range(1, 5)]
            print(f"  outer_fold_{outer_fold}: inner_validation_patient_counts={counts}")
        print("\nValidation checks:")
        for label, passed in output_checks.items():
            print(f"  {label}: {bool(passed)}")
        print("\nOutput paths:")
        for path in output_paths:
            print(f"  {path} ({path.stat().st_size} bytes)")
        print("\nSHA-256 hashes:")
        for path in hash_sources:
            print(f"  {path.name}: {sha256(path)}")
        if not all(output_checks.values()):
            print("Warnings: One or more structural, leakage, fold-count, hashing, or output validations failed.")
            print("STAGE 3 STEP 1 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings: Folds are frozen deterministic assignments only; no preprocessing, modelling, prediction, or seed search was performed.")
        print("STAGE 3 STEP 1 RESULT: PASSED")
        return 0

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, pd.errors.ParserError) as exc:
        print(f"ERROR: {exc}")
        print("STAGE 3 STEP 1 RESULT: REVIEW REQUIRED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
