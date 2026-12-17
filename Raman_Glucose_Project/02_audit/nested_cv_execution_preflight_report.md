# Nested-CV Phase-A Execution Preflight Report

## 1. Scientific purpose

The future engine performs frozen participant-disjoint nested selection for prediction in completely unseen participants.

## 2. Why prediction-first locking is required

Selected configurations and reference-free predictions are sealed before outer references can be loaded or merged. This prevents outer outcomes from influencing selection, fallback, refitting, or prediction generation.

## 3. Why Step 6A does not run models

Step 6A is structural preflight only. Instrumentation confirmed zero preprocessing fits, zero estimator fits, and zero prediction calls; the modelling runtime directory remains absent.

## 4. Exact workload

There are 4 preprocessing pipelines, 33 model configurations, and 129 compatible joint candidates. The plan contains 129 estimator fits per inner fold, 516 per outer fold, 2,580 inner fits, 5 expected final refits, and 2,585 expected estimator fits. It expects 645 candidate summaries, at most 18,060 patient-metric rows, and 4,341 final prediction rows.

## 5. Thread control

`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, and `BLIS_NUM_THREADS` are set to 1 before numerical imports. Estimator execution is additionally enclosed by `threadpool_limits(limits=1)`. Multiprocessing, joblib parallelism, and concurrent candidates are prohibited.

## 6. Checkpoint and resume design

Each completed candidate-partition row is atomically committed under `(outer_fold, inner_fold, joint_candidate_id)` using temporary write, flush, fsync, and atomic replacement. Resume verifies the sealed run-manifest hash, governed/source and code hashes, exact schemas, registry identity, unique completed keys, and ledger-to-patient-metric completeness. Completed rows are immutable.

## 7. Candidate validity and selection

A candidate is valid only with four successful fit/prediction records, exact prediction coverage, one patient-metric row for each of 28 development patients, finite predictions, and no convergence, preprocessing, model, or contract failure. Valid candidates rank by unrounded patient-balanced MAE, patient-balanced RMSE, preprocessing complexity, model-family complexity, within-family rank, and lexical joint ID. Differences strictly below `1e-12` are ties; the mean-only candidate remains eligible.

## 8. Development-refit-only fallback

Ranked candidates are refitted on all 28 development patients. A failure before outer-test transformation advances to the next frozen inner-ranked valid candidate, using only development-refit success.

## 9. Outer-test prediction failure policy

Outer-test spectra are materialized only after a development refit succeeds, then transformed and predicted once. A transformation or prediction failure makes the fold incomplete; no candidate fallback is permitted after that point.

## 10. Outer-target isolation

The target helper reads metadata sequentially with `csv.DictReader`, parses patient ID first, and parses glucose only for an allowed development patient. Outer-test glucose is never parsed, converted, retained, hashed, summarized, or inspected. Provenance records allowed patients, loaded patients, and loaded spectrum count.

## 11. Per-fold prediction locking

Each sorted prediction-only CSV is immediately locked with its full selection record, refit audit, run manifest, execution/preprocessing/model code, and all five governed sidecars. A valid existing lock makes that fold immutable.

## 12. Final 4,341-row prediction-only file

Finalization is permitted only after five valid fold locks. It consolidates exactly one row per spectrum into `outer_test_predictions_locked.csv` and creates a lock manifest covering all prediction, selection, refit, inner-audit, failure, code, and governed-sidecar files.

## 13. No outer metrics in Step 6

The outer prediction schema contains no reference, target, residual, error, MAE, RMSE, MARD, R-squared, correlation, slope, or clinical-grid field. Step 6 calculates no outer-test performance.

## 14. Expected runtime risks

Risks include the fixed 2,585-fit workload, deterministic single-thread runtime, convergence or numerical failures, interrupted two-file checkpoint commits, storage integrity, and one-shot outer transformation/prediction failures. Such events are logged and invalid or partial states require review; parameters are never modified or retried opportunistically.

## 15. Amendment rule

The execution engine and frozen model search must not be changed after any inner-CV result, selected candidate, or outer-test prediction is viewed without a numbered and dated protocol amendment.
