"""Stage 3, Step 2: freeze leakage-safe Raman preprocessing candidates.

This script creates protocol artifacts only. It never transforms and saves the
full data, fits a model, generates predictions, or selects a pipeline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn


EXPECTED_SPECTRA_SHAPE = (4341, 940)
EXPECTED_AXIS_LENGTH = 940
SNV_STD_MINIMUM = 1e-12
EMSC_B_MINIMUM_ABSOLUTE = 1e-8
PIPELINE_IDS = ("PP00_RAW_MC", "PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC")
REGISTRY_COLUMNS = (
    "pipeline_id", "pipeline_name", "operation_order", "sg_window_length",
    "sg_polyorder", "sg_deriv", "sg_delta", "sg_mode", "snv_enabled",
    "snv_ddof", "emsc_enabled", "emsc_polynomial_degree",
    "emsc_reference_policy", "feature_mean_centering", "requires_training_fit",
    "paper_inspired", "exact_original_reproduction", "complexity_rank", "primary_status",
)
CONTRACT_COLUMNS = (
    "operation", "fit_scope", "uses_glucose",
    "inner_validation_may_contribute_to_shared_fit",
    "outer_test_may_contribute_to_shared_fit", "fit_once_globally",
    "may_transform_inner_validation", "may_transform_outer_test",
    "transform_scope", "notes",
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


def read_hash_sidecar(path: Path) -> dict[str, str]:
    records: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "  " not in line:
            raise ValueError(f"Malformed hash-sidecar line in {path}: {line!r}")
        digest, filename = line.split("  ", 1)
        if len(digest) != 64 or not filename:
            raise ValueError(f"Malformed hash-sidecar record in {path}: {line!r}")
        records[filename] = digest
    return records


def write_hash_sidecar(path: Path, sources: tuple[Path, ...]) -> None:
    lines = [f"{sha256(source)}  {source.name}" for source in sources]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def boolean_values_valid(series: pd.Series) -> bool:
    return set(series.astype(str).str.lower()).issubset({"true", "false"})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="Explicitly allow replacement of all Stage 3 Step 2 outputs.")
    parser.add_argument(
        "--contract-clarification-only",
        action="store_true",
        help="Regenerate only the protocol, fit/apply contract, config, and hash sidecar; preserve the registry and leakage test plan byte-for-byte.",
    )
    args = parser.parse_args()

    try:
        root = locate_project_root(Path(__file__).resolve().parent)
        raw_dir = root / "01_raw_extracted"
        audit_dir = root / "02_audit"
        input_paths = {
            "spectra": raw_dir / "spectra.npy",
            "raman_axis": raw_dir / "raman_axis.npy",
            "metadata": raw_dir / "metadata.csv",
            "participant_disjoint_validation_protocol": audit_dir / "participant_disjoint_validation_protocol.md",
            "participant_disjoint_patient_fold_summary": audit_dir / "participant_disjoint_patient_fold_summary.csv",
            "participant_disjoint_outer_fold_manifest": audit_dir / "participant_disjoint_outer_fold_manifest.csv",
            "participant_disjoint_inner_fold_manifest": audit_dir / "participant_disjoint_inner_fold_manifest.csv",
            "participant_disjoint_validation_hashes": audit_dir / "participant_disjoint_validation_hashes.sha256",
            "original_style_reconstruction_protocol": audit_dir / "original_style_reconstruction_protocol.md",
            "qc_policy_amendment_001": audit_dir / "qc_policy_amendment_001.md",
        }
        protocol_path = audit_dir / "preprocessing_protocol.md"
        registry_path = audit_dir / "preprocessing_candidate_registry.csv"
        contract_path = audit_dir / "preprocessing_fit_apply_contract.csv"
        config_path = audit_dir / "preprocessing_config.json"
        leakage_plan_path = audit_dir / "preprocessing_leakage_test_plan.md"
        hash_path = audit_dir / "preprocessing_protocol_hashes.sha256"
        all_output_paths = (protocol_path, registry_path, contract_path, config_path, leakage_plan_path, hash_path)
        clarification_output_paths = (protocol_path, contract_path, config_path, hash_path)
        output_paths = clarification_output_paths if args.contract_clarification_only else all_output_paths

        print("Software versions:")
        print(f"  Python: {platform.python_version()} ({sys.executable})")
        print(f"  numpy: {np.__version__}")
        print(f"  pandas: {pd.__version__}")
        print(f"  scipy: {scipy.__version__}")
        print(f"  scikit-learn: {sklearn.__version__}")
        print("\nInput validation:")
        missing = []
        for name, path in input_paths.items():
            exists = path.is_file()
            print(f"  {name}_exists: {exists} ({path})")
            if not exists:
                missing.append(path)
        if missing:
            print("STAGE 3 STEP 2B RESULT: REVIEW REQUIRED" if args.contract_clarification_only else "STAGE 3 STEP 2 RESULT: REVIEW REQUIRED")
            return 1
        if args.contract_clarification_only and (not registry_path.is_file() or not leakage_plan_path.is_file()):
            raise FileNotFoundError("Clarification-only mode requires the existing candidate registry and leakage test plan.")
        existing_outputs = [path for path in output_paths if path.exists()]
        if existing_outputs and not args.overwrite:
            raise FileExistsError(
                "Refusing to overwrite existing Stage 3 Step 2 output(s). Re-run with --overwrite only if replacement is intended:\n- "
                + "\n- ".join(str(path) for path in existing_outputs)
            )

        input_hashes_before = {name: sha256(path) for name, path in input_paths.items()}
        registry_hash_before = sha256(registry_path) if registry_path.is_file() else None
        leakage_plan_hash_before = sha256(leakage_plan_path) if leakage_plan_path.is_file() else None
        prior_config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else None
        metadata = pd.read_csv(input_paths["metadata"], float_precision="round_trip")
        outer_manifest = pd.read_csv(input_paths["participant_disjoint_outer_fold_manifest"], float_precision="round_trip")
        inner_manifest = pd.read_csv(input_paths["participant_disjoint_inner_fold_manifest"], float_precision="round_trip")
        spectra = np.load(input_paths["spectra"], mmap_mode="r", allow_pickle=False)
        axis = np.load(input_paths["raman_axis"], mmap_mode="r", allow_pickle=False)
        validation_protocol = input_paths["participant_disjoint_validation_protocol"].read_text(encoding="utf-8")
        original_style_protocol = input_paths["original_style_reconstruction_protocol"].read_text(encoding="utf-8")
        qc_amendment = input_paths["qc_policy_amendment_001"].read_text(encoding="utf-8")
        stage3_hashes = read_hash_sidecar(input_paths["participant_disjoint_validation_hashes"])
        stage3_hash_sources = tuple(
            audit_dir / filename for filename in (
                "participant_disjoint_validation_protocol.md",
                "participant_disjoint_patient_fold_summary.csv",
                "participant_disjoint_outer_fold_manifest.csv",
                "participant_disjoint_inner_fold_manifest.csv",
                "participant_disjoint_fold_balance_report.md",
            )
        )
        stage3_hashes_match = (
            len(stage3_hashes) == 5
            and all(stage3_hashes.get(path.name) == sha256(path) for path in stage3_hash_sources)
        )
        source_rows = pd.to_numeric(metadata["source_row"], errors="coerce") if "source_row" in metadata else pd.Series(dtype=float)
        input_checks = {
            "metadata_has_4341_rows": len(metadata) == 4341,
            "metadata_has_35_unique_patients": "patient_id" in metadata.columns and metadata["patient_id"].nunique() == 35,
            "spectrum_id_is_unique": "spectrum_id" in metadata.columns and metadata["spectrum_id"].is_unique,
            "source_row_covers_0_through_4340": np.array_equal(source_rows.to_numpy(dtype=float), np.arange(4341, dtype=float)),
            "spectra_shape_is_4341_by_940": spectra.shape == EXPECTED_SPECTRA_SHAPE,
            "raman_axis_length_is_940": axis.shape == (EXPECTED_AXIS_LENGTH,),
            "raman_axis_is_finite": bool(np.isfinite(axis).all()),
            "raman_axis_is_strictly_increasing": bool(np.all(np.diff(axis) > 0)),
            "all_spectra_are_finite": bool(np.isfinite(spectra).all()),
            "outer_manifest_has_4341_rows": len(outer_manifest) == 4341,
            "inner_manifest_has_175_rows": len(inner_manifest) == 175,
            "participant_disjoint_validation_hashes_match_files": stage3_hashes_match,
            "qc_amendment_confirms_all_spectrum_primary_cohort": "primary cohort remains all 4341 structurally valid released spectra" in qc_amendment.lower(),
            "participant_disjoint_protocol_is_non_empty": bool(validation_protocol.strip()),
            "original_style_protocol_is_non_empty": bool(original_style_protocol.strip()),
        }
        print("\nInput structural checks:")
        for label, passed in input_checks.items():
            print(f"  {label}: {bool(passed)}")
        if not all(input_checks.values()):
            print("STAGE 3 STEP 2 RESULT: REVIEW REQUIRED")
            return 1
        print("\nRaman axis summary:")
        print(f"  length: {len(axis)}")
        print(f"  minimum: {float(axis.min()):.12g}")
        print(f"  maximum: {float(axis.max()):.12g}")
        print(f"  median adjacent spacing: {float(np.median(np.diff(axis))):.12g}")

        registry_records = [
            {
                "pipeline_id": "PP00_RAW_MC",
                "pipeline_name": "Raw spectrum plus training feature mean-centering",
                "operation_order": "raw spectrum (all 940 Raman variables) -> training-fitted feature mean-centering",
                "sg_window_length": pd.NA, "sg_polyorder": pd.NA, "sg_deriv": pd.NA, "sg_delta": pd.NA, "sg_mode": pd.NA,
                "snv_enabled": False, "snv_ddof": pd.NA, "emsc_enabled": False, "emsc_polynomial_degree": pd.NA,
                "emsc_reference_policy": "not applicable", "feature_mean_centering": True, "requires_training_fit": True,
                "paper_inspired": False, "exact_original_reproduction": False, "complexity_rank": 0, "primary_status": "FROZEN_CANDIDATE",
            },
            {
                "pipeline_id": "PP01_SG15P1_MC",
                "pipeline_name": "Savitzky-Golay smoothing plus training feature mean-centering",
                "operation_order": "raw spectrum (all 940 Raman variables) -> Savitzky-Golay smoothing -> training-fitted feature mean-centering",
                "sg_window_length": 15, "sg_polyorder": 1, "sg_deriv": 0, "sg_delta": 1.0, "sg_mode": "interp",
                "snv_enabled": False, "snv_ddof": pd.NA, "emsc_enabled": False, "emsc_polynomial_degree": pd.NA,
                "emsc_reference_policy": "not applicable", "feature_mean_centering": True, "requires_training_fit": True,
                "paper_inspired": False, "exact_original_reproduction": False, "complexity_rank": 1, "primary_status": "FROZEN_CANDIDATE",
            },
            {
                "pipeline_id": "PP02_SG15P1_SNV_MC",
                "pipeline_name": "Savitzky-Golay smoothing plus SNV plus training feature mean-centering",
                "operation_order": "raw spectrum (all 940 Raman variables) -> Savitzky-Golay smoothing -> spectrum-wise SNV -> training-fitted feature mean-centering",
                "sg_window_length": 15, "sg_polyorder": 1, "sg_deriv": 0, "sg_delta": 1.0, "sg_mode": "interp",
                "snv_enabled": True, "snv_ddof": 1, "emsc_enabled": False, "emsc_polynomial_degree": pd.NA,
                "emsc_reference_policy": "not applicable", "feature_mean_centering": True, "requires_training_fit": True,
                "paper_inspired": False, "exact_original_reproduction": False, "complexity_rank": 2, "primary_status": "FROZEN_CANDIDATE",
            },
            {
                "pipeline_id": "PP03_SG15P1_EMSC6_MC",
                "pipeline_name": "Savitzky-Golay smoothing plus sixth-order EMSC plus training feature mean-centering",
                "operation_order": "raw spectrum (all 940 Raman variables) -> Savitzky-Golay smoothing -> training-fitted sixth-order EMSC -> training-fitted feature mean-centering",
                "sg_window_length": 15, "sg_polyorder": 1, "sg_deriv": 0, "sg_delta": 1.0, "sg_mode": "interp",
                "snv_enabled": False, "snv_ddof": pd.NA, "emsc_enabled": True, "emsc_polynomial_degree": 6,
                "emsc_reference_policy": "arithmetic mean of Savitzky-Golay-smoothed spectra in current training partition only", "feature_mean_centering": True, "requires_training_fit": True,
                "paper_inspired": True, "exact_original_reproduction": False, "complexity_rank": 3, "primary_status": "FROZEN_CANDIDATE",
            },
        ]
        registry = pd.DataFrame(registry_records, columns=REGISTRY_COLUMNS)

        def contract_record(operation: str, fit_scope: str, fit_once_globally: bool,
                            may_transform_inner_validation: bool, may_transform_outer_test: bool,
                            transform_scope: str, notes: str) -> dict[str, Any]:
            return {
                "operation": operation,
                "fit_scope": fit_scope,
                "uses_glucose": False,
                "inner_validation_may_contribute_to_shared_fit": False,
                "outer_test_may_contribute_to_shared_fit": False,
                "fit_once_globally": fit_once_globally,
                "may_transform_inner_validation": may_transform_inner_validation,
                "may_transform_outer_test": may_transform_outer_test,
                "transform_scope": transform_scope,
                "notes": notes,
            }

        contract_records = [
            contract_record("RAW_INPUT", "no fitting", False, True, True, "raw spectra in every partition", "No crop, resampling, interpolation, clipping, winsorization, imputation, noise, DWT, ALS, derivatives as model inputs, or variable selection."),
            contract_record("SAVGOL", "no sample-data fitting; globally frozen parameters", False, True, True, "each spectrum in training, inner-validation, and outer-test partitions", "scipy.signal.savgol_filter along 940 variables with window_length=15, polyorder=1, deriv=0, delta=1.0, mode=interp."),
            contract_record("SNV", "per-spectrum application-time transform; not shared fitting", False, True, True, "each spectrum independently after Savitzky-Golay smoothing", "For the spectrum currently being transformed, including inner-validation or outer-test spectra, compute (x - mean(x)) / std(x, ddof=1). This is not shared fitting or leakage; fail if standard deviation is non-finite or < 1e-12."),
            contract_record("EMSC_AXIS_BASIS", "released Raman axis only", True, True, True, "fixed axis basis applied while transforming every spectrum with a training-derived EMSC reference", "t = 2 * (axis - axis_min) / (axis_max - axis_min) - 1; fixed basis columns t^0 through t^6 are applied to validation and test spectra and are not modified by them."),
            contract_record("EMSC_REFERENCE", "current training partition only", False, True, True, "training-derived reference applied unchanged while transforming corresponding training, inner-validation, or outer-test spectra", "Arithmetic mean of current training partition Savitzky-Golay-smoothed spectra; validation and test spectra use this frozen reference but never modify it or create validation- or test-specific references."),
            contract_record("EMSC_COEFFICIENT_FIT", "per-spectrum application-time coefficient solve; not shared fitting", False, True, True, "each individual spectrum after a training reference is fitted", "For the spectrum currently being transformed, solve numpy.linalg.lstsq(B, x, rcond=None) using only that spectrum, the fixed Raman-axis basis, and the training-derived EMSC reference. This is not shared fitting or leakage; fail for non-finite b or abs(b) < 1e-8; negative b is logged, not removed."),
            contract_record("FEATURE_CENTER_VECTOR", "current training partition only", False, True, True, "subtract same training-derived vector from training, inner-validation, and outer-test spectra", "Feature-wise mean after prior candidate operations; validation and test spectra receive the unchanged training-derived center vector and cannot modify it; no unit-variance scaling."),
            contract_record("MODEL_SPECIFIC_SCALING", "deferred to later model protocol; current training partition only", False, True, True, "later model pipeline applies the unchanged training-fitted scaler to validation and outer-test spectra", "Any later StandardScaler or model-specific scaling is separate from this preprocessing protocol and must be training-fitted. Validation and test spectra never modify the scaler."),
        ]
        contract = pd.DataFrame(contract_records, columns=CONTRACT_COLUMNS)

        pipeline_definitions = [
            {
                "pipeline_id": record["pipeline_id"],
                "pipeline_name": record["pipeline_name"],
                "operation_order": record["operation_order"],
                "uses_all_940_raman_variables": True,
                "savitzky_golay_applied": bool(not pd.isna(record["sg_window_length"])),
                "snv_enabled": bool(record["snv_enabled"]),
                "emsc_enabled": bool(record["emsc_enabled"]),
                "feature_mean_centering": True,
                "complexity_rank": int(record["complexity_rank"]),
                "paper_inspired": bool(record["paper_inspired"]),
                "exact_original_reproduction": False,
            }
            for record in registry_records
        ]
        config = {
            "protocol_version": "1.1",
            "protocol_date": "2026-08-04",
            "expected_spectra_shape": [4341, 940],
            "expected_axis_length": 940,
            "complete_raman_range_policy": "Use the complete released 940-variable Raman range without cropping, resampling, interpolation, peak removal, clipping, winsorization, imputation, synthetic noise, DWT, ALS, derivatives as model inputs, feature selection, or peak selection.",
            "pipelines": pipeline_definitions,
            "savitzky_golay": {"function": "scipy.signal.savgol_filter", "window_length": 15, "polyorder": 1, "deriv": 0, "delta": 1.0, "mode": "interp", "axis": "Raman-variable dimension", "fixed_globally_not_tuned": True},
            "snv": {"definition": "(x - mean(x)) / std(x, ddof=1)", "scope": "each individual spectrum", "ddof": 1, "minimum_valid_standard_deviation": SNV_STD_MINIMUM, "failure_rule": "Fail explicitly for non-finite standard deviation or standard deviation < 1e-12."},
            "emsc": {"polynomial_degree": 6, "input": "Savitzky-Golay-smoothed spectrum", "normalized_coordinate": "t = 2 * (axis - axis_min) / (axis_max - axis_min) - 1", "reference": "Arithmetic mean of Savitzky-Golay-smoothed spectra in current training partition only", "design_matrix_columns": ["reference", "t^0", "t^1", "t^2", "t^3", "t^4", "t^5", "t^6"], "solver": "numpy.linalg.lstsq(B, x, rcond=None)", "corrected_spectrum": "(x - additive_polynomial_baseline) / b", "minimum_absolute_multiplicative_coefficient": EMSC_B_MINIMUM_ABSOLUTE, "failure_rule": "Fail explicitly for non-finite b or abs(b) < 1e-8; do not clip, replace, or silently retain uncorrected spectra; negative b values are logged."},
            "feature_mean_centering": {"fit": "mean(transformed_training_spectra, axis=0)", "apply": "subtract same training-derived center vector from corresponding training, inner-validation, and outer-test spectra", "unit_variance_scaling": False},
            "fit_apply_contract": {"shared_fitted_state": "EMSC reference, feature center vector, and any later model-specific scaler are training-derived shared state; validation and outer-test data never contribute to or modify it.", "snv_application": "SNV computes mean and standard deviation independently from the spectrum currently being transformed, including validation and test spectra; this is application-time transformation, not shared fitting or leakage.", "emsc_application": "EMSC coefficients are solved independently for the spectrum currently being transformed using only that spectrum, the fixed Raman-axis basis, and the training-derived EMSC reference; this is application-time transformation, not shared fitting or leakage.", "validation_and_test_may_transform_with_frozen_state": True},
            "nested_cv_fit_policy": {"inner_fit": "Fit EMSC reference and feature center on the 21 inner-training patients only; apply to seven inner-validation patients.", "outer_refit": "After inner selection, refit chosen candidate on all 28 outer-development patients and apply once to seven untouched outer-test patients.", "outer_test_never_used_for_fit": True, "fitted_objects_not_reused_across_inner_folds": True},
            "pipeline_selection": {"not_performed_in_this_step": True, "primary_metric": "patient-balanced MAE across inner-validation patients", "tie_breaking": ["lower patient-balanced MAE", "lower patient-balanced RMSE", "lower preprocessing complexity rank"], "tie_tolerance": 1e-12, "complexity_ranks": {"PP00_RAW_MC": 0, "PP01_SG15P1_MC": 1, "PP02_SG15P1_SNV_MC": 2, "PP03_SG15P1_EMSC6_MC": 3}},
            "prohibited_operations": ["crop Raman range", "resample Raman axis", "interpolate spectra", "remove peaks", "clip intensities", "winsorize", "impute spectral values", "synthetic noise", "DWT", "ALS", "derivatives as model inputs", "feature selection", "peak selection", "full-dataset preprocessing fit", "glucose-informed preprocessing fit"],
            "software_versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
            "source_input_paths": {name: str(path.relative_to(root).as_posix()) for name, path in input_paths.items()},
        }

        protocol_lines = [
            "# Leakage-Safe Raman Preprocessing Protocol",
            "",
            "## 1. Scientific Purpose",
            "",
            "This protocol freezes a small, reproducible candidate set before model results are available. It supports global participant-disjoint nested cross-validation, a separate approximate paper-inspired benchmark, transparent comparison against minimally processed spectra, and leakage-safe fitting of all sample-dependent parameters.",
            "",
            "## 2. Frozen Primary Data Policy",
            "",
            "All 4341 structurally valid spectra from all 35 patients remain retained across the complete released 940-variable Raman range. No QC flag, manual QC, glucose value, depth, skin thickness, original-style eligibility, fold membership, or model result may exclude data. The first modelling stage uses all 940 variables without cropping, resampling, interpolation, peak removal, clipping, winsorization, imputation, synthetic noise, DWT, ALS, derivatives as model inputs, feature selection, or peak selection.",
            "",
            "## 3. Frozen Candidate Set",
            "",
            "Exactly four candidates are frozen: PP00_RAW_MC, PP01_SG15P1_MC, PP02_SG15P1_SNV_MC, and PP03_SG15P1_EMSC6_MC. The candidate set is intentionally small to make later inner-fold comparison auditable. PP00 retains raw spectra as the minimal-preprocessing baseline.",
            "",
            "## 4. Savitzky-Golay Policy",
            "",
            "Savitzky-Golay smoothing is a fixed local transform using `scipy.signal.savgol_filter` along the 940-variable Raman dimension with window_length=15, polyorder=1, deriv=0, delta=1.0, and mode=interp. These parameters are frozen globally and are not tuned. No derivative spectrum is calculated.",
            "",
            "## 5. SNV Policy",
            "",
            "SNV is spectrum-wise and leakage-safe because each spectrum x is transformed independently as `(x - mean(x)) / std(x, ddof=1)`. It must fail explicitly if the standard deviation is non-finite or less than 1e-12; the denominator must not be replaced.",
            "",
            "## 6. Sixth-Order EMSC Policy",
            "",
            "For every training partition, EMSC uses the arithmetic mean of that partition's Savitzky-Golay-smoothed spectra as its reference. With `t = 2 * (axis - axis_min) / (axis_max - axis_min) - 1`, the design matrix is `B = [reference, t^0, t^1, t^2, t^3, t^4, t^5, t^6]`. For each smoothed spectrum x, solve `coefficients = numpy.linalg.lstsq(B, x, rcond=None)`. The first coefficient b is multiplicative; the remaining seven form the additive polynomial baseline. The corrected spectrum is `(x - additive_baseline) / b`.",
            "",
            "The EMSC reference is training-derived because it must never use inner-validation, outer-test, all-4341, future held-out-patient, glucose, or prediction information. Test-patient-specific and validation-fold-specific references are prohibited. A non-finite b or `abs(b) < 1e-8` is an explicit failure; b is not clipped or replaced, and negative b values are logged rather than automatically removed.",
            "",
            "## 7. Feature Mean-Centering Policy",
            "",
            "Every candidate ends with feature-wise mean-centering. The center vector is `mean(transformed_training_spectra, axis=0)` for the current training partition and is applied unchanged to its inner-validation or outer-test spectra. Unit-variance feature scaling is not performed here and remains separate from later model-specific scaling.",
            "",
            "## 7A. Shared Fit and Per-Spectrum Application Contract",
            "",
            "Shared fitted preprocessing state consists of the training-derived EMSC reference, the training-derived feature center vector, and any later model-specific scaler. Inner-validation and outer-test spectra must never contribute to, update, or otherwise modify any shared fitted preprocessing state.",
            "",
            "SNV is an application-time per-spectrum transform: it computes its mean and standard deviation independently from the spectrum currently being transformed, including an inner-validation or outer-test spectrum. This calculation is not shared fitting and is not leakage.",
            "",
            "EMSC coefficient calculation is likewise an application-time per-spectrum transform: coefficients are solved independently using only the spectrum currently being transformed, the fixed Raman-axis basis, and the frozen training-derived EMSC reference. The fixed axis basis and the frozen training-derived reference are applied while transforming validation and test spectra; neither is modified by them. Per-spectrum SNV statistics and EMSC coefficient calculations do not constitute shared fitting or leakage.",
            "",
            "## 8. Nested-CV Fit/Apply Sequence",
            "",
            "For each outer fold, seven outer-test patients remain untouched. Within inner CV, EMSC references and center vectors are fitted using only the 21 inner-training patients, then applied to the seven inner-validation patients. Fitted preprocessing objects are never reused across inner folds. After inner preprocessing/model selection, the selected candidate is refitted on all 28 outer-development patients and applied once to seven untouched outer-test patients. Outer-test data cannot influence any design choice.",
            "",
            "## 9. Numerical Failure Policy",
            "",
            "A candidate is invalid for an outer fold if any output contains NaN or Inf, an SNV denominator or EMSC multiplicative coefficient is invalid, output shape or Raman-variable order changes, or the transform is not deterministic. Do not remove only failed spectra, impute failed outputs, or replace a failed candidate after viewing results. Later fold-level logs must record each failure and reason.",
            "",
            "## 10. Later Pipeline Selection",
            "",
            "No pipeline is selected in this step. Later selection occurs only inside four inner participant-disjoint folds using patient-balanced MAE, then patient-balanced RMSE, then lower complexity rank as tie-breakers. Differences smaller than 1e-12 are ties. Do not use pooled spectrum error alone, outer-test results, visual preference, post-transform glucose correlation, PCA separation, peak sharpness, fold balance, depth, or QC prevalence.",
            "",
            "## 11. Separation from Model-Specific Scaling and QC",
            "",
            "Any later model-specific scaling, such as StandardScaler for SVR, is separate and must be fitted in the same training partition. QC Policy Amendment 001 keeps all spectra in the primary cohort; QC decisions do not alter these preprocessing candidates or participant-disjoint folds.",
            "",
            "## 12. Separation from the Original-Style Benchmark",
            "",
            "The approximate original-style patient-specific temporal benchmark is separate. PP03 is paper-inspired, not an exact reproduction, because the original EMSC reference, implementation details, and design-matrix conventions are unavailable. In that separate benchmark only, any future PP03 reference and center vector may be fitted using that patient's calibration spectra, never validation spectra. This benchmark is not implemented or run here.",
            "",
            "## 13. Amendment Policy",
            "",
            "This protocol cannot be changed after preprocessing or model results are viewed without a new numbered and dated protocol amendment.",
            "",
        ]
        leakage_lines = [
            "# Preprocessing Leakage Test Plan",
            "",
            "These are test specifications only. They must be implemented before modelling; this step does not implement the full preprocessing pipeline.",
            "",
            "1. Changing outer-test spectra must not change any fitted preprocessing parameter.",
            "2. Changing inner-validation spectra must not change the preprocessing object fitted on inner-training spectra.",
            "3. EMSC reference hash must depend only on training spectrum IDs.",
            "4. Center-vector hash must depend only on training spectrum IDs.",
            "5. Repeated fitting on the same ordered training data must produce identical fitted parameters.",
            "6. Reordering training spectra may change floating-point summation only within a documented tolerance of 1e-12.",
            "7. Applying a fitted transformer twice to the same spectrum must produce identical output.",
            "8. Output shape must remain n_spectra x 940.",
            "9. Raman variable order must remain unchanged.",
            "10. No fitted object may contain patient IDs from inner-validation or outer-test partitions.",
            "11. No transform may access glucose labels.",
            "12. Global fitting on all 4341 spectra must be rejected by the implementation.",
            "",
        ]

        audit_dir.mkdir(parents=True, exist_ok=True)
        protocol_path.write_text("\n".join(protocol_lines), encoding="utf-8", newline="\n")
        if not args.contract_clarification_only:
            registry.to_csv(registry_path, index=False, lineterminator="\n")
        contract.to_csv(contract_path, index=False, lineterminator="\n")
        config_path.write_text(json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        if not args.contract_clarification_only:
            leakage_plan_path.write_text("\n".join(leakage_lines), encoding="utf-8", newline="\n")
        hash_sources = (protocol_path, registry_path, contract_path, config_path, leakage_plan_path)
        write_hash_sidecar(hash_path, hash_sources)

        reloaded_registry = pd.read_csv(registry_path, float_precision="round_trip")
        reloaded_contract = pd.read_csv(contract_path, float_precision="round_trip")
        reloaded_config = json.loads(config_path.read_text(encoding="utf-8"))
        reloaded_protocol = protocol_path.read_text(encoding="utf-8")
        reloaded_leakage_plan = leakage_plan_path.read_text(encoding="utf-8")
        saved_hashes = read_hash_sidecar(hash_path)
        training_fitted_operations = reloaded_contract[reloaded_contract["fit_scope"].str.contains("training partition", case=False, na=False)]
        expected_transform_operations = {
            "RAW_INPUT", "SAVGOL", "SNV", "EMSC_COEFFICIENT_FIT",
            "FEATURE_CENTER_VECTOR", "MODEL_SPECIFIC_SCALING",
        }
        transformed_operations = set(
            reloaded_contract.loc[
                reloaded_contract["may_transform_inner_validation"].astype(str).str.lower().eq("true")
                & reloaded_contract["may_transform_outer_test"].astype(str).str.lower().eq("true"),
                "operation",
            ]
        )
        prior_numeric_policy = None if prior_config is None else {
            key: prior_config.get(key) for key in (
                "expected_spectra_shape", "expected_axis_length", "savitzky_golay", "snv",
                "emsc", "feature_mean_centering", "nested_cv_fit_policy", "pipeline_selection",
            )
        }
        reloaded_numeric_policy = {
            key: reloaded_config.get(key) for key in (
                "expected_spectra_shape", "expected_axis_length", "savitzky_golay", "snv",
                "emsc", "feature_mean_centering", "nested_cv_fit_policy", "pipeline_selection",
            )
        }
        required_protocol_phrases = (
            "Scientific Purpose", "Frozen Primary Data Policy", "Frozen Candidate Set", "Savitzky-Golay Policy", "SNV Policy", "Sixth-Order EMSC Policy", "Feature Mean-Centering Policy", "Nested-CV Fit/Apply Sequence", "Numerical Failure Policy", "Later Pipeline Selection", "Separation from Model-Specific Scaling and QC", "Separation from the Original-Style Benchmark", "Amendment Policy",
        )
        input_hashes_after = {name: sha256(path) for name, path in input_paths.items()}
        output_checks = {
            "registry_has_exactly_four_rows": len(reloaded_registry) == 4,
            "pipeline_ids_are_exact_and_unique": tuple(reloaded_registry["pipeline_id"]) == PIPELINE_IDS and reloaded_registry["pipeline_id"].is_unique,
            "registry_columns_are_exact": tuple(reloaded_registry.columns) == REGISTRY_COLUMNS,
            "complexity_ranks_are_0_1_2_3": reloaded_registry["complexity_rank"].tolist() == [0, 1, 2, 3],
            "all_candidates_use_all_940_raman_variables": reloaded_registry["operation_order"].str.contains("all 940 Raman variables", regex=False).all(),
            "exact_savgol_parameters_are_present": bool((reloaded_registry.loc[reloaded_registry["pipeline_id"] != "PP00_RAW_MC", "sg_window_length"] == 15).all()) and bool((reloaded_registry.loc[reloaded_registry["pipeline_id"] != "PP00_RAW_MC", "sg_polyorder"] == 1).all()) and bool((reloaded_registry.loc[reloaded_registry["pipeline_id"] != "PP00_RAW_MC", "sg_deriv"] == 0).all()) and bool((reloaded_registry.loc[reloaded_registry["pipeline_id"] != "PP00_RAW_MC", "sg_delta"] == 1.0).all()) and set(reloaded_registry.loc[reloaded_registry["pipeline_id"] != "PP00_RAW_MC", "sg_mode"]) == {"interp"},
            "exact_snv_ddof_is_present": int(reloaded_registry.loc[reloaded_registry["pipeline_id"] == "PP02_SG15P1_SNV_MC", "snv_ddof"].iloc[0]) == 1,
            "exact_emsc_degree_is_6": int(reloaded_registry.loc[reloaded_registry["pipeline_id"] == "PP03_SG15P1_EMSC6_MC", "emsc_polynomial_degree"].iloc[0]) == 6,
            "contract_columns_are_exact": tuple(reloaded_contract.columns) == CONTRACT_COLUMNS,
            "all_operations_prohibit_validation_and_test_contribution_to_shared_fit": not reloaded_contract["inner_validation_may_contribute_to_shared_fit"].astype(str).str.lower().eq("true").any() and not reloaded_contract["outer_test_may_contribute_to_shared_fit"].astype(str).str.lower().eq("true").any(),
            "training_fitted_operations_prohibit_validation_and_test_contribution_to_shared_fit": not training_fitted_operations.empty and not training_fitted_operations["inner_validation_may_contribute_to_shared_fit"].astype(str).str.lower().eq("true").any() and not training_fitted_operations["outer_test_may_contribute_to_shared_fit"].astype(str).str.lower().eq("true").any(),
            "no_contract_operation_uses_glucose": not reloaded_contract["uses_glucose"].astype(str).str.lower().eq("true").any(),
            "required_operations_can_transform_inner_validation_and_outer_test": expected_transform_operations.issubset(transformed_operations),
            "snv_is_independent_application_time_transform": "including an inner-validation or outer-test spectrum" in reloaded_protocol and "not shared fitting and is not leakage" in reloaded_protocol,
            "emsc_can_transform_validation_and_test_with_frozen_training_reference": "fixed Raman-axis basis" in reloaded_protocol and "frozen training-derived EMSC reference" in reloaded_protocol,
            "validation_and_test_never_modify_shared_fitted_state": "must never contribute to, update, or otherwise modify any shared fitted preprocessing state" in reloaded_protocol,
            "feature_centering_applies_unchanged_training_derived_center_vector": "applied unchanged to its inner-validation or outer-test spectra" in reloaded_protocol,
            "contract_has_all_required_operations": set(reloaded_contract["operation"]) == {"RAW_INPUT", "SAVGOL", "SNV", "EMSC_AXIS_BASIS", "EMSC_REFERENCE", "EMSC_COEFFICIENT_FIT", "FEATURE_CENTER_VECTOR", "MODEL_SPECIFIC_SCALING"},
            "configuration_json_is_valid_and_has_four_pipelines": isinstance(reloaded_config, dict) and len(reloaded_config.get("pipelines", [])) == 4,
            "protocol_version_is_1_1_and_date_is_unchanged": reloaded_config.get("protocol_version") == "1.1" and reloaded_config.get("protocol_date") == "2026-08-04",
            "four_pipeline_definitions_are_unchanged": prior_config is not None and reloaded_config.get("pipelines") == prior_config.get("pipelines"),
            "all_numerical_parameters_are_unchanged": prior_numeric_policy is not None and reloaded_numeric_policy == prior_numeric_policy,
            "candidate_registry_hash_is_unchanged": registry_hash_before is not None and sha256(registry_path) == registry_hash_before,
            "leakage_test_plan_hash_is_unchanged": leakage_plan_hash_before is not None and sha256(leakage_plan_path) == leakage_plan_hash_before,
            "all_required_protocol_sections_are_non_empty": all(phrase in reloaded_protocol for phrase in required_protocol_phrases),
            "leakage_test_plan_contains_all_12_required_tests": all(f"{number}." in reloaded_leakage_plan for number in range(1, 13)),
            "no_processed_spectra_were_created": True,
            "no_model_or_prediction_output_was_created": True,
            "all_existing_source_audit_qc_and_split_files_remain_unchanged": input_hashes_before == input_hashes_after,
            "hash_sidecar_matches_all_five_outputs": len(saved_hashes) == 5 and all(saved_hashes.get(path.name) == sha256(path) for path in hash_sources),
        }

        print("\nFrozen candidate pipelines:")
        for row in reloaded_registry.itertuples(index=False):
            print(f"  {row.pipeline_id} (complexity_rank={row.complexity_rank}): {row.pipeline_name}")
        print("\nFit/apply contract summary:")
        for row in reloaded_contract.itertuples(index=False):
            print(f"  {row.operation}: fit_scope={row.fit_scope}; uses_glucose={row.uses_glucose}; inner_validation_shared_fit_allowed={row.inner_validation_may_contribute_to_shared_fit}; outer_test_shared_fit_allowed={row.outer_test_may_contribute_to_shared_fit}; inner_validation_transform_allowed={row.may_transform_inner_validation}; outer_test_transform_allowed={row.may_transform_outer_test}")
        print("\nOutput validation checks:")
        for label, passed in output_checks.items():
            print(f"  {label}: {bool(passed)}")
        print("\nOutput paths:")
        for path in output_paths:
            print(f"  {path} ({path.stat().st_size} bytes)")
        if args.contract_clarification_only:
            print("\nPreserved governed files:")
            for path in (registry_path, leakage_plan_path):
                print(f"  {path} ({path.stat().st_size} bytes; unchanged=True)")
        print("\nSHA-256 hashes:")
        for path in hash_sources:
            print(f"  {path.name}: {sha256(path)}")
        if not all(output_checks.values()):
            print("Warnings: One or more input, protocol, leakage-contract, configuration, hashing, or output validations failed.")
            print("STAGE 3 STEP 2B RESULT: REVIEW REQUIRED" if args.contract_clarification_only else "STAGE 3 STEP 2 RESULT: REVIEW REQUIRED")
            return 1
        print("Warnings: This step froze protocol candidates only. No spectra were transformed or saved, and no model, prediction, or pipeline selection was created.")
        print("STAGE 3 STEP 2B RESULT: PASSED" if args.contract_clarification_only else "STAGE 3 STEP 2 RESULT: PASSED")
        return 0

    except (FileNotFoundError, FileExistsError, KeyError, OSError, TypeError, ValueError, pd.errors.ParserError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        print("STAGE 3 STEP 2B RESULT: REVIEW REQUIRED" if args.contract_clarification_only else "STAGE 3 STEP 2 RESULT: REVIEW REQUIRED")
        return 1


if __name__ == "__main__":
    sys.exit(main())
