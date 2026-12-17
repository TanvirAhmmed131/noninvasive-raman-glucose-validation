# Preprocessing Implementation and Leakage-Test Report

## Governed Input Hash Verification

All participant-disjoint and preprocessing governed hashes were verified before execution.

## Code Architecture

`RamanPreprocessor` is a label-free reusable class. Its fit API accepts only X_train, spectrum_ids, and patient_ids; transform accepts only X and optional diagnostics.

## Exact Frozen Pipelines

PP00 uses raw spectra then training-derived feature centering. PP01 uses fixed SG(15, 1, deriv=0, delta=1.0, mode=interp) then centering. PP02 uses SG, per-spectrum SNV, then centering. PP03 uses SG, sixth-order EMSC with a training-derived reference, then centering.

## Shared Fit versus Per-Spectrum Application

Only EMSC references, feature center vectors, and later model-specific scalers are shared training-fitted state. SNV statistics and EMSC coefficients are independently calculated while transforming each spectrum and do not update shared state.

## Determinism and Coverage

Training rows are sorted internally by spectrum ID before all shared state is calculated. The audit executed 80 inner-partition rows and 20 outer-development refit rows. Real outer-test spectra were never transformed; each outer refit used only a synthetic probe derived from its outer-development training spectra.

## Leakage Tests

All 48 leakage tests were executed. Statuses: {'PASS': 45, 'NOT_APPLICABLE_PASS': 3}.

## Numerical Diagnostics

Numerical failures logged: 0. Negative EMSC-b observations across ephemeral transforms: 0. EMSC rank and condition-number diagnostics are recorded in the partition audit; rank or condition warnings do not create a new exclusion threshold.

## Candidate Validity

Candidate validity is reported by outer fold without selecting a winner. No pipeline was selected.

## Output and Model Boundary

All transformed arrays were ephemeral only. No processed array was saved. No regression or classification model, prediction, glucose correlation, or preprocessing selection was created.

## Software

Python 3.10.11; NumPy 2.2.6; pandas 2.3.3; SciPy 1.15.3; scikit-learn 1.7.2.

## Amendment Rule

The implementation must not be changed after model results are viewed without a new numbered and dated protocol amendment.

## Leakage Test Detail

| Test | PP00 | PP01 | PP02 | PP03 |
|---:|---|---|---|---|
| 1 | PASS | PASS | PASS | PASS |
| 2 | PASS | PASS | PASS | PASS |
| 3 | NOT_APPLICABLE_PASS | NOT_APPLICABLE_PASS | NOT_APPLICABLE_PASS | PASS |
| 4 | PASS | PASS | PASS | PASS |
| 5 | PASS | PASS | PASS | PASS |
| 6 | PASS | PASS | PASS | PASS |
| 7 | PASS | PASS | PASS | PASS |
| 8 | PASS | PASS | PASS | PASS |
| 9 | PASS | PASS | PASS | PASS |
| 10 | PASS | PASS | PASS | PASS |
| 11 | PASS | PASS | PASS | PASS |
| 12 | PASS | PASS | PASS | PASS |

## EMSC Design Diagnostics

Across the 25 PP03 audit fits, design-matrix rank ranged from 8 to 8; condition number ranged from 2.27098e+06 to 2.44392e+06. These are warnings-only diagnostics under the frozen policy.
