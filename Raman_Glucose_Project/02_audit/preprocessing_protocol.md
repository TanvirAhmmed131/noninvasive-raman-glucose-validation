# Leakage-Safe Raman Preprocessing Protocol

## 1. Scientific Purpose

This protocol freezes a small, reproducible candidate set before model results are available. It supports global participant-disjoint nested cross-validation, a separate approximate paper-inspired benchmark, transparent comparison against minimally processed spectra, and leakage-safe fitting of all sample-dependent parameters.

## 2. Frozen Primary Data Policy

All 4341 structurally valid spectra from all 35 patients remain retained across the complete released 940-variable Raman range. No QC flag, manual QC, glucose value, depth, skin thickness, original-style eligibility, fold membership, or model result may exclude data. The first modelling stage uses all 940 variables without cropping, resampling, interpolation, peak removal, clipping, winsorization, imputation, synthetic noise, DWT, ALS, derivatives as model inputs, feature selection, or peak selection.

## 3. Frozen Candidate Set

Exactly four candidates are frozen: PP00_RAW_MC, PP01_SG15P1_MC, PP02_SG15P1_SNV_MC, and PP03_SG15P1_EMSC6_MC. The candidate set is intentionally small to make later inner-fold comparison auditable. PP00 retains raw spectra as the minimal-preprocessing baseline.

## 4. Savitzky-Golay Policy

Savitzky-Golay smoothing is a fixed local transform using `scipy.signal.savgol_filter` along the 940-variable Raman dimension with window_length=15, polyorder=1, deriv=0, delta=1.0, and mode=interp. These parameters are frozen globally and are not tuned. No derivative spectrum is calculated.

## 5. SNV Policy

SNV is spectrum-wise and leakage-safe because each spectrum x is transformed independently as `(x - mean(x)) / std(x, ddof=1)`. It must fail explicitly if the standard deviation is non-finite or less than 1e-12; the denominator must not be replaced.

## 6. Sixth-Order EMSC Policy

For every training partition, EMSC uses the arithmetic mean of that partition's Savitzky-Golay-smoothed spectra as its reference. With `t = 2 * (axis - axis_min) / (axis_max - axis_min) - 1`, the design matrix is `B = [reference, t^0, t^1, t^2, t^3, t^4, t^5, t^6]`. For each smoothed spectrum x, solve `coefficients = numpy.linalg.lstsq(B, x, rcond=None)`. The first coefficient b is multiplicative; the remaining seven form the additive polynomial baseline. The corrected spectrum is `(x - additive_baseline) / b`.

The EMSC reference is training-derived because it must never use inner-validation, outer-test, all-4341, future held-out-patient, glucose, or prediction information. Test-patient-specific and validation-fold-specific references are prohibited. A non-finite b or `abs(b) < 1e-8` is an explicit failure; b is not clipped or replaced, and negative b values are logged rather than automatically removed.

## 7. Feature Mean-Centering Policy

Every candidate ends with feature-wise mean-centering. The center vector is `mean(transformed_training_spectra, axis=0)` for the current training partition and is applied unchanged to its inner-validation or outer-test spectra. Unit-variance feature scaling is not performed here and remains separate from later model-specific scaling.

## 7A. Shared Fit and Per-Spectrum Application Contract

Shared fitted preprocessing state consists of the training-derived EMSC reference, the training-derived feature center vector, and any later model-specific scaler. Inner-validation and outer-test spectra must never contribute to, update, or otherwise modify any shared fitted preprocessing state.

SNV is an application-time per-spectrum transform: it computes its mean and standard deviation independently from the spectrum currently being transformed, including an inner-validation or outer-test spectrum. This calculation is not shared fitting and is not leakage.

EMSC coefficient calculation is likewise an application-time per-spectrum transform: coefficients are solved independently using only the spectrum currently being transformed, the fixed Raman-axis basis, and the frozen training-derived EMSC reference. The fixed axis basis and the frozen training-derived reference are applied while transforming validation and test spectra; neither is modified by them. Per-spectrum SNV statistics and EMSC coefficient calculations do not constitute shared fitting or leakage.

## 8. Nested-CV Fit/Apply Sequence

For each outer fold, seven outer-test patients remain untouched. Within inner CV, EMSC references and center vectors are fitted using only the 21 inner-training patients, then applied to the seven inner-validation patients. Fitted preprocessing objects are never reused across inner folds. After inner preprocessing/model selection, the selected candidate is refitted on all 28 outer-development patients and applied once to seven untouched outer-test patients. Outer-test data cannot influence any design choice.

## 9. Numerical Failure Policy

A candidate is invalid for an outer fold if any output contains NaN or Inf, an SNV denominator or EMSC multiplicative coefficient is invalid, output shape or Raman-variable order changes, or the transform is not deterministic. Do not remove only failed spectra, impute failed outputs, or replace a failed candidate after viewing results. Later fold-level logs must record each failure and reason.

## 10. Later Pipeline Selection

No pipeline is selected in this step. Later selection occurs only inside four inner participant-disjoint folds using patient-balanced MAE, then patient-balanced RMSE, then lower complexity rank as tie-breakers. Differences smaller than 1e-12 are ties. Do not use pooled spectrum error alone, outer-test results, visual preference, post-transform glucose correlation, PCA separation, peak sharpness, fold balance, depth, or QC prevalence.

## 11. Separation from Model-Specific Scaling and QC

Any later model-specific scaling, such as StandardScaler for SVR, is separate and must be fitted in the same training partition. QC Policy Amendment 001 keeps all spectra in the primary cohort; QC decisions do not alter these preprocessing candidates or participant-disjoint folds.

## 12. Separation from the Original-Style Benchmark

The approximate original-style patient-specific temporal benchmark is separate. PP03 is paper-inspired, not an exact reproduction, because the original EMSC reference, implementation details, and design-matrix conventions are unavailable. In that separate benchmark only, any future PP03 reference and center vector may be fitted using that patient's calibration spectra, never validation spectra. This benchmark is not implemented or run here.

## 13. Amendment Policy

This protocol cannot be changed after preprocessing or model results are viewed without a new numbered and dated protocol amendment.
