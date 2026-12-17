# Phase A Locked-Prediction Final Evaluation Protocol

## Protocol status

| Field | Frozen pre-evaluation specification |
|---|---|
| Protocol version | 1.0 |
| Protocol date | 2026-08-07 |
| Status | Pre-evaluation protocol; no Phase A outer-test performance has been calculated or inspected |
| Prediction package | `05_modeling/participant_disjoint_nested_cv_phase_a/` |
| Primary statistical unit | Patient |
| Expected cohort | 4,341 spectra from 35 patients in five participant-disjoint outer folds |
| Reference alignment key | Exact one-to-one match on `spectrum_id`, `source_row`, `patient_id`, and `outer_fold` |
| Phase A CI-definition status | **NOT FROZEN - BLOCKING FULL EVALUATION** |
| Full evaluation authorization | Not authorized until a separate pre-analysis amendment freezes the Phase A CI method and replicate count |

This document freezes the reporting definitions and safety boundary before any original reference glucose is joined to the locked outer-test predictions. Creating and running the structural preflight does not authorize calculation of errors, performance metrics, confidence intervals, Phase B comparisons, or Phase D associations.

## 1. Governing frozen sources

The following existing frozen sources govern this protocol:

- `02_audit/participant_disjoint_validation_protocol.md`, Reporting Policy: equal-patient primary reporting; patient-level MAE, RMSE, bias, MARD, and spectrum count; patient-balanced headline metrics; pooled metrics secondary.
- `02_audit/model_selection_config.json`, selection metric definitions: `mean_p(mean_i(abs(pred_i - ref_i)))`, `sqrt(mean_p(mean_i((pred_i-ref_i)^2)))`, and `mean_p(mean_i(pred_i-ref_i))`.
- `08_code/20_run_nested_cv_phase_a.py`, candidate aggregation and patient-metric implementation: patient MAE is the within-patient mean absolute error, patient MSE is the within-patient mean squared error, patient bias is the within-patient mean signed error, PB-MAE is the mean patient MAE, PB-RMSE is the square root of the mean patient MSE, and mean patient bias is the mean patient bias.
- `02_audit/phase_d_statistical_analysis_protocol.md`, Outcome Definitions: confirms the signed residual convention `prediction - reference`, within-patient equal-spectrum weighting, and the mathematical definitions of patient MAE, RMSE, and bias. Its bootstrap is specific to the Phase D Spearman association and is not a Phase A performance-CI rule.

If a later implementation conflicts with these frozen sources, it must stop. It must not silently substitute a different definition.

## 2. Locked prediction provenance

The five expected fold locks are SHA-256 hashes of the corresponding `outer_prediction_lock.sha256` sidecar files, not hashes of the prediction CSVs alone.

| Outer fold | Expected prediction rows | Expected fold-lock SHA-256 | Frozen selected joint candidate |
|---:|---:|---|---|
| 1 | 718 | `25968ee9cf083c31759fbe0d672abdea35a7a6e0e755b4bd2f8544a63c525470` | `PP00_RAW_MC__DUMMY_MEAN` |
| 2 | 900 | `8e30364c34ffeb5ebaf5300ca040a7869dcbc9bbb6f3fc4e131e10a7888e6588` | `PP01_SG15P1_MC__RIDGE_A0100` |
| 3 | 936 | `7efab09eb8e4fd91d2378d55a231fb072658def0d5c187cbd82416b447aed558` | `PP01_SG15P1_MC__SVR_C01_E02` |
| 4 | 843 | `e3593b4cef3170c0fa346dd6629298492523da7a97acb81e23c194cf60d11edf` | `PP03_SG15P1_EMSC6_MC__PLS_N06` |
| 5 | 944 | `92d2bdf2893b9026dd9b98c2db3235bebb4ea8430e9e9683717bf1811033458b` | `PP03_SG15P1_EMSC6_MC__PLS_N02` |

Before any future evaluation, all five sidecars, checkpoint states, final lock manifest, final hash sidecar, prediction schemas, counts, identifiers, fold membership, selections, and refit state hashes must validate. Any mismatch is a blocking provenance failure.

## 3. Reference-data provenance and join rule

The original frozen mapping is `01_raw_extracted/metadata.csv`, governed by the SHA-256 in the Phase A `run_manifest.json`. Full-file byte access is permitted solely to recompute and compare its cryptographic SHA-256; this does not parse or inspect any field. Parsed CSV access in preflight is limited to the header and identifier columns. The preflight must not load `glucose_mmol_L` values.

A later explicitly authorized evaluation may load the reference values only after the complete preflight passes and the missing CI rule has been frozen. The join must be one-to-one and must agree simultaneously on:

- `spectrum_id`;
- zero-based `source_row`;
- `patient_id`; and
- `outer_fold`, obtained from the frozen participant-disjoint outer-fold manifest.

Every prediction row and every expected metadata/manifest row must match exactly once. Duplicate, missing, extra, or conflicting rows require an immediate stop; no row may be dropped, imputed, reassigned, or repaired during evaluation.

## 4. Notation and common validity rule

For patient `p`, let `n_p` be the number of that patient's locked outer-test spectra. Let `y_pi` be the original reference glucose and `yhat_pi` the locked prediction, both in mmol/L. Define the signed residual only in a later authorized evaluation as:

`e_pi = yhat_pi - y_pi`

Positive bias therefore means predictions exceed references on average.

The common missing/invalid-value rule for every authorized metric is strict complete locked coverage: all 4,341 prediction/reference pairs must be present, uniquely aligned, numeric, and finite. Patient IDs and outer-fold assignments must match the frozen manifest. If any required value is missing, non-finite, duplicated, mismatched, or unlocked, the entire evaluation stops for review. There is no metric-specific deletion, imputation, winsorization, clipping, or replacement.

## 5. Primary and prominent reporting

### 5.1 Per-patient performance

For each of the 35 patients, report the frozen outer fold, spectrum count `n_p`, MAE, RMSE, and bias:

- `MAE_p = (1/n_p) * sum_i |e_pi|`, in mmol/L.
- `MSE_p = (1/n_p) * sum_i e_pi^2`, in `(mmol/L)^2`; it is an intermediate quantity needed for PB-RMSE.
- `RMSE_p = sqrt(MSE_p)`, in mmol/L.
- `BIAS_p = (1/n_p) * sum_i e_pi`, in mmol/L.

Aggregation level: one row per patient. Weighting: every valid locked spectrum has equal weight within its patient. Patients are not weighted by spectrum count when patient-level summaries are aggregated. Missing/invalid-value rule: the common strict-stop rule in Section 4.

### 5.2 Patient-balanced MAE

For `P = 35` patients:

`PB-MAE = (1/P) * sum_p MAE_p = mean_p(mean_i(|yhat_pi - y_pi|))`

Unit: mmol/L. Aggregation level: patient-balanced cohort summary. Weighting: equal weight for each spectrum within a patient, then equal weight for each patient regardless of `n_p`. Missing/invalid-value rule: the common strict-stop rule in Section 4.

This is the first primary headline metric.

### 5.3 Patient-balanced RMSE

For `P = 35` patients:

`PB-RMSE = sqrt((1/P) * sum_p MSE_p) = sqrt(mean_p(mean_i((yhat_pi - y_pi)^2)))`

Unit: mmol/L. Aggregation level: patient-balanced cohort summary. Weighting: equal weight for each spectrum within a patient, then equal weight for each patient's MSE. Missing/invalid-value rule: the common strict-stop rule in Section 4.

PB-RMSE is **not** the arithmetic mean of the 35 patient-specific RMSE values. This is the second primary headline metric.

### 5.4 Mean patient bias

For `P = 35` patients:

`mean patient bias = (1/P) * sum_p BIAS_p = mean_p(mean_i(yhat_pi - y_pi))`

Unit: mmol/L. Aggregation level: patient-balanced cohort summary. Weighting: equal weight for each spectrum within a patient, then equal weight for each patient. Missing/invalid-value rule: the common strict-stop rule in Section 4.

This is the third primary headline metric. The sign convention must always be displayed.

### 5.5 Per-fold performance

Each outer fold must be reported separately using only its seven locked outer-test patients. For fold `f`, apply the same formulas above with `P_f = 7`: fold PB-MAE is the mean of its seven patient MAEs, fold PB-RMSE is the square root of the mean of its seven patient MSEs, and fold mean patient bias is the mean of its seven patient biases. Report each patient's metrics within its fold as well.

Unit: mmol/L. Aggregation level: one summary per frozen outer fold plus its seven patient rows. Weighting: equal spectra within patient and equal patients within fold. Missing/invalid-value rule: the common strict-stop rule in Section 4. Overall cohort values must be calculated directly across all 35 patients; they must not be reconstructed by averaging rounded fold summaries.

## 6. Secondary pooled performance

The frozen Phase A Reporting Policy names pooled spectrum-level MAE and RMSE as secondary. This pre-evaluation protocol makes their conventional mathematical expansions explicit before references are joined:

- For all `N = 4,341` locked spectra, `pooled MAE = (1/N) * sum_k |e_k|`, in mmol/L.
- For all `N = 4,341` locked spectra, `pooled RMSE = sqrt((1/N) * sum_k e_k^2)`, in mmol/L.

Aggregation level: all locked spectra pooled across patients and folds. Weighting: each spectrum receives equal weight, so patients with more spectra receive more total weight. Missing/invalid-value rule: the common strict-stop rule in Section 4. These metrics are secondary and may not replace the patient-balanced headline metrics.

## 7. Deferred metrics and analyses

| Item | Definition status before evaluation | Unit / aggregation / weighting | Missing or invalid-value rule | Authorization |
|---|---|---|---|---|
| Patient or pooled MARD | The prior reporting policy names MARD, but no exact denominator, percent scaling convention, or zero-reference rule was frozen. | Would be percent at patient and/or pooled spectrum level; weighting cannot be finalized without the missing definition. | Not frozen. | **DEFERRED. Do not calculate.** Requires a separate pre-analysis definition. |
| Glucose-range-stratified performance | No Phase A performance-bin boundaries were frozen. Descriptive 1 mmol/L histogram bins elsewhere in Stage 1 are not a performance-stratification convention. | Not frozen. | Not frozen. | **DEFERRED. Do not calculate.** Do not create thresholds from observed results. |
| Consensus Error Grid | No exact grid implementation, glucose-unit convention, zone-boundary source, boundary-point rule, or classification implementation was frozen. | Would be spectrum-level zone classifications and proportions, but exact weighting is not frozen. | Not frozen. | **DEFERRED. Do not calculate.** Requires a separately validated implementation and convention. |
| Pooled MARD, R-squared, slope/intercept, and Bland-Altman statistics | Named as secondary in the earlier reporting policy, but exact Phase A evaluation conventions are not fully specified here. | Not frozen for this evaluation. | Not frozen. | Outside the authorized metric set until separately frozen before calculation. |

The conditional or deferred status of these items must be reported; omission must not be disguised as a calculated zero or as an unavailable result discovered after performance inspection.

## 8. Confidence intervals: blocking unresolved definition

The existing frozen project documents do not define an exact confidence-interval method, interval targets, replicate count, random seed, or valid-replicate handling rule for Phase A performance metrics. The 10,000-replicate patient-level percentile bootstrap in `02_audit/phase_d_statistical_analysis_protocol.md` applies only to the Phase D Spearman-rho association CI. It must not be imported into Phase A performance evaluation.

The governing principle is nevertheless fixed: **patients, not spectra, are the resampling unit**.

Therefore:

1. `Phase A CI-definition status = NOT FROZEN`.
2. Full Phase A performance evaluation is blocked.
3. No reference values may be joined to predictions and no error or metric may be calculated under this protocol version.
4. A separate numbered, dated pre-analysis amendment must freeze at least the CI targets, method, replicate count, seed, interval construction, handling of invalid replicates, and whether resampling is stratified by outer fold.
5. The amendment must be approved before any Phase A outer-test performance is calculated or inspected.

This blocker is methodological, not a failure of the locked prediction package. A structural preflight may pass while full evaluation remains unauthorized.

## 9. Preflight-only implementation contract

`08_code/22_evaluate_phase_a_locked_predictions.py --preflight` is restricted to structural, provenance, hash, schema, identifier, fold-membership, selection, refit-state, and protocol checks. Its only permitted output is:

`05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_final_evaluation_preflight.json`

The preflight must:

- validate all five per-fold lock sidecars and expected sidecar hashes;
- require five unique `COMPLETE_AND_LOCKED` checkpoint identities;
- verify expected fold counts and a 4,341-row global union;
- require globally unique `spectrum_id` and `source_row`, no duplicate rows, and numeric finite prediction values without summarizing them;
- match identifiers and patient/fold membership to the frozen participant-disjoint manifest;
- verify selected candidate, pipeline, model, preprocessing-state hash, and model-state hash against selection and refit records;
- verify the final lock manifest and final Phase A hash sidecar;
- read only identifier columns from metadata and verify one-to-one future reference mapping;
- verify that the metadata header contains `glucose_mmol_L` while leaving its values unloaded; and
- record that no performance, residual, CI, Phase B, or Phase D output was created.

The script exposes no full-evaluation command in protocol version 1.0. Reference-value loading and metric-calculation code are intentionally absent until the CI blocker is resolved by a pre-analysis amendment.

## 10. Amendment and interpretation rule

No selected candidate, locked prediction, patient/fold assignment, preprocessing or model state, raw data, Phase B artifact, or Phase D protocol may be modified by this preflight. Any future change to a definition in this document must be a numbered and dated amendment made before the affected performance result is viewed. Patient-balanced metrics remain primary; pooled metrics remain secondary.

## Frozen summary

- Primary/prominent reporting: PB-MAE, PB-RMSE, mean patient bias, all per-patient metrics, and all per-fold patient-balanced metrics.
- Secondary reporting: pooled spectrum-level MAE and pooled spectrum-level RMSE.
- MARD: not authorized because its exact denominator and zero-reference rule are not frozen.
- Glucose-range performance: not authorized because Phase A performance bins are not frozen.
- Consensus Error Grid: not authorized because an exact implementation and classification convention are not frozen.
- Confidence intervals: **NOT FROZEN - BLOCKING FULL EVALUATION**; patients are the required future resampling unit.
- Preflight may pass structurally, but no Phase A performance may be calculated under this protocol version.
