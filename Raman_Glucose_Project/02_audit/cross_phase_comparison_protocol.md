# Frozen Cross-Phase Comparison Protocol

## Status and scope

This document freezes the governance contract for a later cross-phase synthesis of the Raman Glucose Project. This freeze step creates no comparison result and authorizes no calculation during protocol freezing.

The scientific purpose is to explain validation realism across three distinct regimes: unseen-patient generalization, same-patient spectrum-level leakage, and patient-specific temporal calibration. The three regimes are not identical prediction tasks and must not be represented as though they were exchangeable validation designs.

No new Phase A, Phase B, or Phase C comparison metric may be calculated during this protocol freeze. No model, preprocessing, prediction, bootstrap, statistical test, glucose reference, or scientific interpretation is accessed or executed by the freeze.

## Scientific identity of each phase

Phase A is the true participant-disjoint, unseen-patient evaluation.

Phase B is the intentional random spectrum-level subject-leakage stress test. Its mandatory label is exactly:

> Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

Phase C is the approximate original-style patient-specific temporal benchmark. Its mandatory label is exactly:

> Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

Phase A represents unseen-patient generalization. Phase B quantifies the effect of same-patient spectrum-level leakage relative to Phase A. Phase C represents performance after patient-specific historical calibration. Phase C must never be presented as unseen-patient validation.

## Frozen input authorities

The following inputs are immutable authorities for a later implementation. During protocol freezing they are verified by raw-byte SHA-256 only; their CSV or JSON contents are not parsed and their numerical metric values are not inspected.

| Authority | Project-relative path | Expected SHA-256 |
|---|---|---|
| Phase A patient metrics | `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv` | `5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48` |
| Phase A headline metrics | `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json` | `39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227` |
| Phase B patient metrics | `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv` | `e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc` |
| Phase B final metrics and existing Validation Optimism Gap | `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json` | `22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8` |
| Phase C patient metrics | `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv` | `e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617` |
| Phase C final metrics | `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json` | `7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c` |
| Phase C final-evaluation lock | `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_evaluation_lock.sha256` | `acfb84fdedda92263f20ede095348687d5322b2a0435a3984dc79b034bae1476` |
| Script 35 | `08_code/35_run_phase_c_final_evaluation.py` | `4bc5f6a5290d1d4b6101c2956683de3be4cdf286b13ce761cffc2df4ed4cceab` |

Any missing, unsafe, linked, replaced, or hash-mismatched authority stops the later work. A later cross-phase script may use only these governed result artifacts within the scope authorized below. It must not access original predictions or glucose references for the common-cohort sensitivity analysis.

## Cohort contract

Phase A primary cohort: exactly 35 patients.

Phase B primary cohort: exactly 35 patients.

Phase C cohort: exactly 33 patients.

The Phase C and common-33 cohort excludes Patients 18 and 29.

The exact ordered common-33 patient IDs are:

`1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,19,20,21,22,23,24,25,26,27,28,30,31,32,33,34,35`

Phase A and Phase B full-cohort results remain governed 35-patient results; Phase C remains its governed 33-patient result; side-by-side display is not a direct paired three-way statistical comparison.

Full-cohort Phase A and Phase B results must remain their original governed 35-patient results. Phase C must remain its original governed 33-patient result. Their headline values may later be displayed side-by-side only as results from different validation regimes. They must not be described as a direct paired three-way statistical comparison.

The existing frozen Phase A-minus-Phase B Validation Optimism Gap inference, including its published point estimates and paired 95% confidence intervals, is preserved and must not be redefined or recomputed.

No additional inferential A-C or B-C comparison is authorized by this protocol.

## Common-33 descriptive sensitivity analysis authorized for later

The common-33 analysis is DESCRIPTIVE SENSITIVITY ANALYSIS ONLY.

This analysis may occur only after this protocol and its freeze implementation have been independently audited and frozen. Phase A and Phase B common-33 quantities must be reaggregated only from their already-frozen per-patient metrics. Phase C common-33 headline quantities must be read from its already-frozen output because the full Phase C evaluated cohort is already exactly the common 33 patients.

The only authorized common-33 reaggregations are:

- `PB-MAE = mean(MAE_p)`
- `PB-RMSE = sqrt(mean(MSE_p))`
- `mean patient bias = mean(Bias_p)`

No new common-33 confidence interval or p-value is authorized.

No new A-C or B-C inferential test is authorized.

The common-33 sensitivity analysis must not calculate:

- p-values or hypothesis tests;
- bootstrap confidence intervals;
- permutation tests;
- correlation;
- R2;
- MARD;
- Bland-Altman quantities;
- error-grid metrics;
- glucose-range stratification;
- pooled mean bias; or
- any other new metric.

Do not call an A-C or B-C difference an "optimism gap."

The common-33 analysis may access only the frozen Phase A and Phase B patient-metric files and the frozen Phase C headline output. Original predictions and glucose references are forbidden.

## Main cross-phase reporting contract

A later main cross-phase synthesis may report the following values from the frozen outputs without redefining or recomputing the governed full-cohort estimates or confidence intervals. Display-only formatting must not change their numerical meaning.

For Phase A:

- PB-MAE and its governed 95% confidence interval;
- PB-RMSE and its governed 95% confidence interval;
- mean patient bias and its governed 95% confidence interval; and
- pooled MAE and pooled RMSE as secondary descriptive metrics.

For Phase B:

- PB-MAE and its governed 95% confidence interval;
- PB-RMSE and its governed 95% confidence interval;
- mean patient bias and its governed 95% confidence interval;
- pooled MAE and pooled RMSE as secondary descriptive metrics; and
- the existing frozen Phase A-minus-Phase B Validation Optimism Gap for MAE and RMSE with its existing paired 95% confidence intervals.

For Phase C:

- PB-MAE and its governed 95% confidence interval;
- PB-RMSE and its governed 95% confidence interval;
- mean patient bias and its governed 95% confidence interval; and
- pooled MAE and pooled RMSE as secondary descriptive metrics.

The later synthesis must not generate a new confidence interval, p-value, hypothesis test, or other inferential result for A-C or B-C. It must not recalculate or replace any full-cohort Phase A, Phase B, or Phase C headline point estimate or governed interval.

## Interpretation boundary

Allowed later conclusions, only when supported by the frozen outputs, are:

- Phase A represents unseen-patient generalization.
- Phase B quantifies the effect of same-patient spectrum-level leakage relative to Phase A.
- Phase C represents performance after patient-specific historical calibration.
- Phase C must never be presented as unseen-patient validation.
- Differences between Phase C and Phase A or Phase B reflect both validation regime and calibration/task differences, not simply model quality.

The later synthesis must not claim clinical deployment readiness, causal spectral mechanisms, universal superiority of a Phase C model, or statistical significance of A-C or B-C differences without a separately frozen analysis.

Lower Phase C error must not be interpreted as evidence of unseen-patient superiority because Phase C is patient-specific and calibration-dependent.

## Freeze and later-execution boundary

Script 36 is a protocol-freeze utility only. It may hash governed inputs as raw bytes, validate this protocol and its own source, and exclusively publish the deterministic two-member protocol sidecar. It must not parse a governed metric CSV or JSON file, calculate a metric, run a model, or produce an evaluation artifact.

A later evaluation script is not created or authorized by this freeze step. Any later implementation must independently verify this protocol sidecar and all frozen input hashes before parsing a governed result artifact.

<!-- CROSS_PHASE_MACHINE_CONTRACT_START -->
PHASE_A_PRIMARY_COHORT=35_PATIENTS
PHASE_B_PRIMARY_COHORT=35_PATIENTS
PHASE_C_COHORT=33_PATIENTS
COMMON_33_EXCLUDED_PATIENTS=18,29
COMMON_33_PATIENT_IDS=1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,19,20,21,22,23,24,25,26,27,28,30,31,32,33,34,35
COMMON_33_PB_MAE=mean(MAE_p)
COMMON_33_PB_RMSE=sqrt(mean(MSE_p))
COMMON_33_MEAN_PATIENT_BIAS=mean(Bias_p)
COMMON_33_ANALYSIS=DESCRIPTIVE_SENSITIVITY_ANALYSIS_ONLY
COMMON_33_NEW_CI_OR_P_VALUE_AUTHORIZED=False
NEW_A_C_OR_B_C_INFERENTIAL_TEST_AUTHORIZED=False
EXISTING_A_MINUS_B_OPTIMISM_GAP_INFERENCE=PRESERVED_NOT_REDEFINED_NOT_RECOMPUTED
PHASE_B_MANDATORY_LABEL=Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.
PHASE_C_MANDATORY_LABEL=Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.
ORIGINAL_PREDICTION_ACCESS_AUTHORIZED=False
GLUCOSE_REFERENCE_ACCESS_AUTHORIZED=False
COMMON_33_PROHIBITED=PVALUE|HYPOTHESIS_TEST|BOOTSTRAP_CI|PERMUTATION_TEST|CORRELATION|R2|MARD|BLAND_ALTMAN|ERROR_GRID|GLUCOSE_RANGE|POOLED_MEAN_BIAS|ANY_NEW_METRIC
A_C_OR_B_C_DIFFERENCE_NAME_OPTIMISM_GAP_AUTHORIZED=False
NEW_CROSS_PHASE_METRICS_CALCULATED_DURING_FREEZE=0
<!-- CROSS_PHASE_MACHINE_CONTRACT_END -->
