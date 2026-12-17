# Phase A Final Evaluation Confidence-Interval Amendment 01

## Amendment status

| Field | Frozen specification |
|---|---|
| Amendment version | 01 |
| Amendment date | 2026-08-10 |
| Status | FROZEN PRE-ANALYSIS |
| Governing protocol | `02_audit/phase_a_final_evaluation_protocol.md` |
| Governing protocol SHA-256 | `5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18` |
| Phase A performance calculated before this amendment | No |

This amendment resolves only the confidence-interval specification identified as blocking in the governing Phase A final-evaluation protocol. It does not change any existing Phase A point-estimate definition, locked prediction, selected model, patient or fold assignment, or reporting hierarchy. No reference glucose value, prediction-reference relationship, residual, error, or performance result was loaded, inspected, or calculated while preparing this amendment.

## 1. Confidence-interval targets

Confidence intervals will be calculated only for the three primary Phase A headline metrics already defined by the governing protocol:

- patient-balanced mean absolute error (PB-MAE);
- patient-balanced root mean squared error (PB-RMSE); and
- mean patient bias.

No confidence interval is authorized for an individual patient's metric, an individual outer-fold metric, pooled spectrum-level MAE or RMSE, MARD, a glucose-range metric, a Consensus Error Grid result, or any other deferred metric or analysis. Those items remain point estimates or deferred exactly as specified by the governing protocol.

## 2. Patient-level bootstrap inputs

The patient is the sole resampling unit. Spectra must never be independently resampled.

The later bootstrap operates only on the three finite patient-level quantities already constructed under the unchanged governing formulas for each patient `p`:

- `MAE_p`;
- `MSE_p`; and
- `BIAS_p`.

For every bootstrap sample:

- PB-MAE is the arithmetic mean of the sampled `MAE_p` values;
- PB-RMSE is `sqrt(mean of the sampled MSE_p values)`; and
- mean patient bias is the arithmetic mean of the sampled `BIAS_p` values.

PB-RMSE must not be calculated as the arithmetic mean of sampled patient RMSE values. A patient sampled more than once contributes its patient-level quantities once for each sampled occurrence.

## 3. Stratification by frozen outer fold

The bootstrap is a stratified patient-level bootstrap that preserves the frozen five-fold evaluation design. Each frozen outer fold contains exactly seven test patients.

For each bootstrap replicate:

1. Sample seven patient IDs with replacement from the seven frozen test patients in outer fold 1.
2. Independently repeat the same within-fold sampling for outer folds 2, 3, 4, and 5, in ascending fold order.
3. Combine the five sampled strata to form exactly 35 sampled patient occurrences: seven occurrences from each frozen outer fold.

Outer-fold membership must not change. Sampling is confined to each patient's existing frozen outer-test fold. This preserves the fixed contribution of the five locked outer-fold models.

## 4. Replicate count and shared resampling draws

Exactly 10,000 bootstrap replicates are required.

Within each replicate, the same 35 sampled patient occurrences must be used to calculate PB-MAE, PB-RMSE, and mean patient bias. The three bootstrap distributions must therefore correspond to identical resampling draws; separate samples must not be generated for different headline metrics.

## 5. Random-number generator

Initialize one deterministic NumPy generator explicitly for the Phase A performance bootstrap:

`rng = numpy.random.default_rng(20260804)`

The frozen seed is `20260804`. Use this single generator throughout the 10,000-replicate procedure. Later implementation must process replicates sequentially and, within each replicate, process outer folds 1 through 5 in ascending order. Within each fold, form a one-dimensional array of its seven frozen patient IDs sorted in ascending numeric `patient_id` order, then make exactly one call to `rng.choice(fold_patient_ids, size=7, replace=True)` using the continuing generator stream. The NumPy version must be recorded during later execution.

The generator must not be reinitialized between folds, metrics, or replicates.

## 6. Confidence level and interval construction

For each of PB-MAE, PB-RMSE, and mean patient bias, calculate a 95% nonparametric percentile-bootstrap confidence interval from its 10,000 completed bootstrap values.

- Lower limit: empirical 2.5th percentile.
- Upper limit: empirical 97.5th percentile.
- Required implementation: `numpy.quantile(values, [0.025, 0.975], method="linear")`.

Do not switch to BCa, studentized, normal-theory, basic-bootstrap, or another interval method after results are inspected.

## 7. Invalid-replicate rule

Before bootstrapping, every patient-level `MAE_p`, `MSE_p`, and `BIAS_p` value must be present, numeric, and finite. Under that requirement, every replicate should be mathematically estimable.

Exactly 10,000 valid completed replicates are required. If any replicate produces a non-finite or undefined PB-MAE, PB-RMSE, or mean patient bias:

- stop the entire evaluation;
- report a structural or integrity failure;
- do not discard the replicate;
- do not redraw a replacement replicate; and
- do not calculate or report a confidence interval from an incomplete set.

## 8. Point estimates

The original observed PB-MAE, PB-RMSE, and mean patient bias point estimates must each be calculated once from all 35 patients using the unchanged formulas in the governing protocol.

The bootstrap distributions are used only to construct confidence intervals. The original observed point estimate must not be replaced by a bootstrap mean, bootstrap median, bias-corrected estimate, or any other bootstrap-derived center.

## 9. Interpretation boundary

These confidence intervals quantify patient-sampling uncertainty conditional on:

- the frozen five outer folds;
- the frozen selected model for each outer fold; and
- the already locked Phase A predictions.

They do not estimate uncertainty that would arise from repeating the complete nested-cross-validation model-selection and training process under new fold assignments. They must not be described as full pipeline-retraining uncertainty.

## 10. No methodological expansion

This amendment does not define or authorize MARD, glucose-range thresholds or metrics, Consensus Error Grid conventions, Bland-Altman conventions, R-squared, or any new performance metric. All such items remain deferred exactly as stated in the governing protocol.

This amendment also does not authorize loading references, calculating performance, or updating the evaluation script during the amendment step. Later evaluation remains subject to a separate explicit execution instruction and all structural safeguards in the governing protocol.

## 11. Amendment lock

This amendment is frozen before Phase A performance evaluation. Its SHA-256 must be calculated after the document is complete and reported externally so the document does not contain a self-referential hash. Any future change requires a separately numbered and dated pre-analysis amendment; this file must not be silently revised in response to observed results.

## Frozen summary

- CI targets: PB-MAE, PB-RMSE, and mean patient bias only.
- Resampling unit: patient; spectra are never independently resampled.
- Fold stratification: sample seven patient IDs with replacement within each of the five frozen outer folds, then combine the strata.
- Patients sampled per fold per replicate: 7.
- Total patient occurrences per replicate: 35.
- Replicate count: 10,000.
- Random seed: 20260804.
- RNG: one explicitly initialized `numpy.random.default_rng(20260804)` with a continuing stream.
- Shared draws: all three headline metrics use the same sampled patient indices within each replicate.
- PB-RMSE rule: square root of the mean sampled patient MSE values, not the mean patient RMSE.
- Confidence interval: 95% nonparametric percentile bootstrap.
- Quantile rule: `numpy.quantile(..., [0.025, 0.975], method="linear")`.
- Invalid replicate rule: STOP; do not discard or redraw; exactly 10,000 valid completed replicates are required.
- Point estimates: retain the original observed metrics calculated once from all 35 patients; do not replace them with bootstrap centers.
- Interpretation: patient-sampling uncertainty conditional on frozen folds, selected outer-fold models, and locked predictions; not full pipeline-retraining uncertainty.
