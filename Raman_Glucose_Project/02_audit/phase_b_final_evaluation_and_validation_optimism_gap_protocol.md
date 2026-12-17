# Phase B Final Evaluation and Validation Optimism Gap Protocol

## 1. Protocol status and boundary

- Protocol version: 1.0
- Protocol date: 2026-08-11
- Status: FROZEN BEFORE PHASE B OUTER-TEST REFERENCE JOIN OR PERFORMANCE CALCULATION
- Bootstrap unit: PATIENT
- Bootstrap replicates: 10000
- Bootstrap seed: 20260804
- Paired Phase A/Phase B draws: True
- Primary gap sign: PHASE_A_MINUS_PHASE_B
- PB-RMSE definition: SQRT_MEAN_PATIENT_MSE

This is a protocol-freeze document only. No Phase B outer-test reference glucose may be loaded, no Phase B outer-test performance may be calculated, and no Validation Optimism Gap may be calculated during this freeze step. Phase A results must not be recalculated. The evaluation remains blocked until all five Phase B outer folds are `COMPLETE_AND_LOCKED` and every lock passes the checks below.

The mandatory Phase B label is: "Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization."

Phase B must not be described as independent test performance, external validation, patient-generalization performance, or clinical validation. Its purpose is to quantify how much random spectrum-level splitting underestimates error relative to participant-disjoint evaluation. No result may be interpreted before all five Phase B folds are locked and this frozen procedure is executed.

## 2. Governed designs

Phase A is participant-disjoint nested cross-validation and estimates unseen-patient generalization. Phase B is the intentional random spectrum-level subject-leakage stress test. Phase B contains 4,341 spectra, 35 patients, five outer spectrum-level folds, intentional same-patient development/test overlap, and prohibited spectrum overlap.

The expected Phase B outer-test counts are fixed:

| Outer fold | Expected predictions |
|---:|---:|
| 1 | 869 |
| 2 | 868 |
| 3 | 868 |
| 4 | 868 |
| 5 | 868 |
| Total | 4,341 |

## 3. Phase B final prediction-set gate

Only after all five folds are `COMPLETE_AND_LOCKED`, consolidate the five locked, reference-free outer prediction files. Before loading or joining any reference, require all of the following:

1. All five fold locks are present, valid, and internally consistent.
2. Each prediction file has the exact frozen reference-free schema listed below.
3. Fold counts are exactly 869, 868, 868, 868, and 868 for folds 1 through 5.
4. Consolidated coverage is exactly 4,341 predictions, 4,341 unique `spectrum_id` values, 4,341 unique `source_row` values, and 35 patients.
5. Each fold's composite prediction identities equal exactly that fold's outer-test membership in the frozen Phase B outer manifest.
6. Every spectrum occurs exactly once; no spectrum identity is duplicated, missing, or extra.
7. No reference, residual, absolute-error, squared-error, or performance column is present.
8. The selected candidate identity and preprocessing/model state hashes are constant and internally consistent within each fold.
9. Every prediction is numeric and finite.

Any failed gate must stop evaluation before reference loading. Locked prediction files are immutable and must never be altered, repaired, filtered, reordered in place, or overwritten.

The authoritative prediction-generation and lock-validation implementation is `08_code/25_run_phase_b_random_spectrum_leakage.py` at SHA-256 `e4691d2bf6449c68158c05450202678bf7b5dfa02cae8c6ca77e71e178440406`. For outer fold `XX`, the prediction file is `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_XX/outer_predictions_unreferenced.csv`, its commit marker is `outer_prediction_lock.sha256`, and `checkpoint_state.json` must report `COMPLETE_AND_LOCKED`. The exact prediction columns, in order, are:

```text
spectrum_id
source_row
patient_id
outer_fold
selected_joint_candidate_id
selected_pipeline_id
selected_model_config_id
prediction_glucose_mmol_L
prediction_order
preprocessing_state_hash
model_state_hash
```

The complete lock member set and every member hash must validate, followed by the semantic locked-fold checks frozen in the authoritative implementation. Candidate identities may legitimately differ between outer folds; constancy is required only within a fold.

## 4. Reference-join contract

Reference glucose may be loaded only after every prediction-set gate passes. The sole authoritative Phase B reference mapping is `01_raw_extracted/metadata.csv` at SHA-256 `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`. Its exact columns, in order, are `spectrum_id`, `source_row`, `patient_id`, `analysis_day`, `timestamp_raw`, `glucose_mmol_L`, `collection_depth_um`, and `skin_thickness_um`. The evaluation must verify this file hash before parsing any reference value and must load only `spectrum_id`, `source_row`, `patient_id`, and `glucose_mmol_L` for the reference join.

Join the consolidated predictions to that mapping by the exact composite identity:

```text
(spectrum_id, source_row, patient_id)
```

The join must be one-to-one and must yield exactly 4,341 matched rows. A duplicate identity, missing identity, remapped patient, missing prediction, extra prediction, nonfinite reference, or nonfinite prediction must stop the evaluation. No row may be dropped, repaired, clipped, winsorized, imputed, reassigned, or otherwise altered. Evaluation outputs must later be created separately from the locked predictions.

## 5. Frozen Phase B metrics

For patient `p`, use all of that patient's consolidated Phase B out-of-fold predictions. Within a patient, spectra receive equal weight. Define the residual sign as prediction minus reference:

```text
residual_i = prediction_i - reference_i
MAE_p = mean_i(abs(prediction_i - reference_i))
MSE_p = mean_i((prediction_i - reference_i)^2)
RMSE_p = sqrt(MSE_p)
Bias_p = mean_i(prediction_i - reference_i)
```

Positive patient bias means overprediction. The primary Phase B aggregate metrics give each of the 35 patients equal weight:

```text
Phase_B_PB_MAE = mean_p(MAE_p)
Phase_B_PB_RMSE = sqrt(mean_p(MSE_p))
Phase_B_mean_patient_bias = mean_p(Bias_p)
```

`Phase_B_PB_RMSE` is not `mean_p(RMSE_p)`.

The only authorized secondary Phase B metrics are equal-spectrum-weighted pooled errors:

```text
Phase_B_pooled_MAE = mean_i(abs(prediction_i - reference_i))
Phase_B_pooled_RMSE = sqrt(mean_i((prediction_i - reference_i)^2))
```

No additional metric is authorized. In particular, do not calculate MARD, R-squared, regression slope or intercept, glucose-range-stratified performance, Consensus Error Grid results, Bland-Altman results, or correlation unless a separate amendment is frozen before evaluation.

## 6. Patient-stratified paired bootstrap

The uncertainty procedure uses the frozen Phase A outer-fold patient groups as five bootstrap strata, with exactly seven patients in each stratum and 35 patients total. The patient is the resampling unit. Spectrum-level bootstrap is prohibited.

Use exactly one continuing deterministic generator:

```text
rng = numpy.random.default_rng(20260804)
```

Generate exactly 10,000 sequential replicates. Within every replicate, process Phase A outer-fold strata in the fixed order 1, 2, 3, 4, 5. For each stratum, sort its seven patient IDs in ascending numeric order and make exactly one draw equivalent to:

```text
rng.choice(sorted_stratum_patient_ids, size=7, replace=True)
```

Concatenate the five stratum draws to obtain exactly 35 patient occurrences. A repeated patient contributes once per sampled occurrence. Use the same 35 sampled patient occurrences within that replicate for every Phase A metric, every Phase B metric, and every Validation Optimism Gap metric. The generator must never be reinitialized during the 10,000-replicate sequence.

For Phase B replicate `b`, calculate:

```text
Phase_B_PB_MAE_b = mean_sampled_occurrences(MAE_p)
Phase_B_PB_RMSE_b = sqrt(mean_sampled_occurrences(MSE_p))
Phase_B_mean_patient_bias_b = mean_sampled_occurrences(Bias_p)
```

For the paired Phase A side, do not recalculate any patient metric from Phase A predictions. Instead, re-aggregate only the already frozen Phase A patient-level MAE, MSE, and bias values under the identical 35 sampled patient occurrences:

```text
Phase_A_PB_MAE_b = mean_sampled_occurrences(Phase_A_MAE_p)
Phase_A_PB_RMSE_b = sqrt(mean_sampled_occurrences(Phase_A_MSE_p))
Phase_A_mean_patient_bias_b = mean_sampled_occurrences(Phase_A_Bias_p)
```

This re-aggregation exists solely to form paired bootstrap replicates and does not recompute Phase A patient metrics, models, predictions, governed headline point estimates, or governed marginal confidence intervals.

PB-RMSE must always use sampled patient MSE values and must never be the mean of sampled patient RMSE values. All 10,000 replicates must be valid and finite. No invalid replicate may be discarded, redrawn, replaced, or omitted; any invalid or nonfinite replicate stops the complete evaluation.

For each authorized bootstrap interval, use the 2.5th and 97.5th percentiles with exactly:

```text
numpy.quantile(values, [0.025, 0.975], method="linear")
```

Point estimates remain the original observed 35-patient metrics, never bootstrap means or medians. These intervals quantify patient-sampling uncertainty conditional on the frozen folds, selected models, fitted states, and locked predictions; they are not full pipeline-retraining uncertainty.

## 7. Validation Optimism Gap

The two primary scientific comparison outcomes and their signs are frozen as:

```text
Gap_MAE = Phase_A_PB_MAE - Phase_B_PB_MAE
Gap_RMSE = Phase_A_PB_RMSE - Phase_B_PB_RMSE
```

For every bootstrap replicate, use the same sampled patient occurrences on both sides:

```text
Gap_MAE_b = Phase_A_PB_MAE_b - Phase_B_PB_MAE_b
Gap_RMSE_b = Phase_A_PB_RMSE_b - Phase_B_PB_RMSE_b
```

Report each observed gap point estimate and its paired patient-bootstrap 95% percentile confidence interval. The sign must never be redefined after results are seen.

- A positive gap means random spectrum-level evaluation reports artificially lower prediction error than participant-disjoint evaluation.
- A zero gap means no observed optimism difference.
- A negative gap means random-spectrum evaluation performed worse.

The optional secondary descriptive bias comparison is:

```text
Bias_difference = Phase_A_mean_patient_bias - Phase_B_mean_patient_bias
```

Bias difference is not a primary Validation Optimism Gap outcome. No additional inferential treatment of this secondary comparison is authorized without a pre-evaluation amendment.

## 8. Frozen Phase A input contract

Use only the already frozen Phase A patient-level final-evaluation outputs and separately governed Phase A headline values and confidence intervals. Do not retrain, refit, repair, or replace any Phase A model, prediction, patient metric, headline metric, or interval. Do not recompute Phase A patient metrics from predictions. The only authorized Phase A calculation is re-aggregation of frozen patient-level MAE, MSE, and bias values under the shared paired-bootstrap draws defined in Section 6.

The authoritative Phase A inputs for the later paired comparison are frozen at these exact project-relative paths and SHA-256 values:

```text
5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48  05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv
39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227  05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json
6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f  02_audit/participant_disjoint_outer_fold_manifest.csv
5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18  02_audit/phase_a_final_evaluation_protocol.md
bd8a50e89730482f2ac380410317f534b8040a5b2d1972eca3d5dfba6c250fa2  02_audit/phase_a_final_evaluation_ci_amendment_01.md
```

The frozen Phase A patient metrics supply the governed per-patient MAE, MSE, and bias inputs required for paired draws. The frozen Phase A headline output supplies the already governed Phase A point estimates, marginal intervals, pooled MAE, and pooled RMSE for reporting; those values must be read verbatim and not reconstructed. The frozen participant-disjoint outer manifest is the sole bootstrap-stratum assignment.

The exact Phase A patient-metric columns, in order, are `patient_id`, `outer_fold`, `n_spectra`, `mae_mmol_L`, `mse_mmol2_L2`, `rmse_mmol_L`, and `bias_mmol_L`. `patient_id` and `outer_fold` must be finite exact integers. The patient table must contain exactly 35 unique patients, and its `outer_fold` mapping must equal the frozen participant-disjoint outer manifest before it may supply paired-bootstrap values.

Match `patient_id` exactly between the frozen Phase A patient metrics and the later Phase B patient metrics. Require exactly 35 unique common patients and a one-to-one patient match. No patient is weighted by number of spectra in the primary patient-balanced metrics or paired bootstrap.

## 9. Frozen primary paper table

The main Phase A-versus-Phase B table is pre-specified as follows:

| Section | Measures |
|---|---|
| Phase A | PB-MAE, PB-RMSE, mean patient bias |
| Phase B | PB-MAE, PB-RMSE, mean patient bias |
| Validation Optimism Gap | PB-MAE difference, PB-RMSE difference |

Phase A and Phase B primary error metrics must be reported with their governed 95% patient-bootstrap confidence intervals. Phase A and Phase B mean patient bias must also be reported with 95% patient-bootstrap confidence intervals: use the frozen Phase A marginal interval verbatim and the frozen Phase B bootstrap procedure in Section 6. The two primary Validation Optimism Gap errors must be reported with paired 95% patient-bootstrap confidence intervals. Phase A and Phase B pooled MAE and pooled RMSE must be reported as secondary point estimates. No confidence interval for the secondary bias difference or pooled metrics is authorized. Pooled metrics must not be the headline scientific conclusion.

## 10. Execution prohibition during freeze

The freeze script may validate this document, calculate cryptographic hashes, and verify byte-level immutability. It must not parse Phase B prediction values, load any Phase B outer-test glucose value, calculate any Phase B residual or performance value, calculate any Validation Optimism Gap, recalculate any Phase A result, start Phase B Outer Fold 2, or modify any frozen Phase A or Phase B artifact.

The later evaluation remains unauthorized until all five Phase B outer folds are complete and locked and a separately approved evaluation command executes this exact frozen contract.

<!-- BEGIN_PHASE_B_FINAL_EVALUATION_MACHINE_CONTRACT -->
PROTOCOL_VERSION=1.0
PROTOCOL_DATE=2026-08-11
STATUS=FROZEN_BEFORE_PHASE_B_REFERENCE_JOIN
REQUIRED_LABEL=Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.
PHASE_B_SPECTRA=4341
PHASE_B_PATIENTS=35
OUTER_FOLDS=5
OUTER_TEST_COUNTS=1:869,2:868,3:868,4:868,5:868
ALL_FIVE_LOCKS_REQUIRED=True
LOCKS_VALIDATED_BEFORE_REFERENCE_JOIN=True
PREDICTION_SCHEMA_EXCLUDES_REFERENCE_AND_ERROR=True
PREDICTIONS_FINITE=True
PREDICTION_SCHEMA=spectrum_id|source_row|patient_id|outer_fold|selected_joint_candidate_id|selected_pipeline_id|selected_model_config_id|prediction_glucose_mmol_L|prediction_order|preprocessing_state_hash|model_state_hash
PREDICTION_LOCK_AUTHORITY=08_code/25_run_phase_b_random_spectrum_leakage.py
PREDICTION_LOCK_AUTHORITY_SHA256=e4691d2bf6449c68158c05450202678bf7b5dfa02cae8c6ca77e71e178440406
COMPOSITE_IDENTITY=spectrum_id|source_row|patient_id
REFERENCE_JOIN_CARDINALITY=ONE_TO_ONE_4341
REFERENCE_MAPPING=01_raw_extracted/metadata.csv
REFERENCE_MAPPING_SHA256=42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd
REFERENCE_COLUMNS=spectrum_id|source_row|patient_id|glucose_mmol_L
PATIENT_METRIC_MAE=mean(abs(prediction-reference))
PATIENT_METRIC_MSE=mean((prediction-reference)^2)
PATIENT_METRIC_RMSE=sqrt(MSE_p)
PATIENT_METRIC_BIAS=mean(prediction-reference)
PHASE_B_PB_MAE=mean_35_patient_MAE
PHASE_B_PB_RMSE=sqrt(mean_35_patient_MSE)
PHASE_B_PB_RMSE_NOT_MEAN_PATIENT_RMSE=True
PHASE_B_MEAN_PATIENT_BIAS=mean_35_patient_Bias
PHASE_B_POOLED_MAE=mean_4341_absolute_errors
PHASE_B_POOLED_RMSE=sqrt(mean_4341_squared_errors)
BOOTSTRAP_UNIT=PATIENT
SPECTRUM_LEVEL_BOOTSTRAP_PROHIBITED=True
BOOTSTRAP_STRATA=FROZEN_PHASE_A_OUTER_FOLDS_1_TO_5
BOOTSTRAP_PATIENTS_PER_STRATUM=7
BOOTSTRAP_DRAWS_PER_REPLICATE=35
BOOTSTRAP_REPLICATES=10000
BOOTSTRAP_SEED=20260804
BOOTSTRAP_GENERATOR=numpy.random.default_rng(20260804)
BOOTSTRAP_STREAM=ONE_CONTINUING_RNG
BOOTSTRAP_ORDER=REPLICATE_1_TO_10000_THEN_STRATUM_1_TO_5
BOOTSTRAP_STRATUM_IDS=SORTED_ASCENDING_NUMERIC
BOOTSTRAP_DRAW_CALL=rng.choice(sorted_stratum_patient_ids,size=7,replace=True)
PAIRED_PHASE_A_PHASE_B_DRAWS=True
PHASE_A_PB_MAE_REPLICATE=mean_sampled_occurrences(Phase_A_MAE_p)
PHASE_A_PB_RMSE_REPLICATE=sqrt(mean_sampled_occurrences(Phase_A_MSE_p))
PHASE_A_MEAN_PATIENT_BIAS_REPLICATE=mean_sampled_occurrences(Phase_A_Bias_p)
INVALID_REPLICATE_ACTION=STOP_NO_DISCARD_NO_REDRAW
CI_PERCENTILES=2.5,97.5
CI_QUANTILE_METHOD=linear
POINT_ESTIMATES=ORIGINAL_35_PATIENT_METRICS
PRIMARY_GAP_SIGN=PHASE_A_MINUS_PHASE_B
GAP_MAE=Phase_A_PB_MAE-Phase_B_PB_MAE
GAP_RMSE=Phase_A_PB_RMSE-Phase_B_PB_RMSE
GAP_MAE_REPLICATE=Phase_A_PB_MAE_b-Phase_B_PB_MAE_b
GAP_RMSE_REPLICATE=Phase_A_PB_RMSE_b-Phase_B_PB_RMSE_b
BIAS_DIFFERENCE=Phase_A_mean_patient_bias-Phase_B_mean_patient_bias
PHASE_A_RETRAIN_OR_RECALCULATION_PROHIBITED=True
PHASE_A_PHASE_B_COMMON_PATIENTS=35
PHASE_A_PATIENT_METRIC_SCHEMA=patient_id|outer_fold|n_spectra|mae_mmol_L|mse_mmol2_L2|rmse_mmol_L|bias_mmol_L
PHASE_B_MEAN_PATIENT_BIAS_CI=PATIENT_BOOTSTRAP_95_PERCENTILE
BIAS_DIFFERENCE_CI=NOT_AUTHORIZED
PHASE_A_POOLED_MAE_RMSE_REPORTING=REQUIRED_SECONDARY_POINT_ESTIMATES
PHASE_B_POOLED_MAE_RMSE_REPORTING=REQUIRED_SECONDARY_POINT_ESTIMATES
PHASE_B_OUTER_TEST_GLUCOSE_LOADED_DURING_FREEZE=False
PHASE_B_PERFORMANCE_CALCULATED_DURING_FREEZE=False
VALIDATION_OPTIMISM_GAP_CALCULATED_DURING_FREEZE=False
OUTER_FOLD_2_STARTED_DURING_FREEZE=False
PROHIBITED_ADDITIONAL_METRICS=MARD|R2|SLOPE_INTERCEPT|GLUCOSE_RANGE|CONSENSUS_ERROR_GRID|BLAND_ALTMAN|CORRELATION
<!-- END_PHASE_B_FINAL_EVALUATION_MACHINE_CONTRACT -->
