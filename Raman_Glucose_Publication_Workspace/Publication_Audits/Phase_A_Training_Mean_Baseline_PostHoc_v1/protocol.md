# Phase A Training-Mean Baseline Post-Hoc Comparison v1

Status after creation of protocol_hashes.sha256: FROZEN_POST_HOC.
Protocol date: 2026-11-05.
Scope: the limited comparison expressly authorized by the user, not prospective preregistration.

## 1. Timing and immutable boundary

This comparison was proposed after the original Phase A results and Claude's exploratory approximate baseline PB-MAE 3.340 mmol/L and PB-RMSE 4.205 mmol/L were known. Those estimates are UNVERIFIED expectations, not target values, acceptance criteria, or reasons to change this specification. This is not a previously completed frozen experiment. All original research, selected configurations, predictions, performance results, protocols and locks remain immutable. No original preprocessing, model selection, model training, Phase A/B comparison, or manuscript revision is authorized.

Research inputs are read-only under C:/Users/admin/Desktop/Study/Raman_Glucose_Project.
Every new file is confined to C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Publication_Audits/Phase_A_Training_Mean_Baseline_PostHoc_v1.
No access to the old Desktop Publication Workspace is permitted.

## 2. Authorities and execution authentication

Before scientific use, require exact raw-byte SHA-256 equality both to the fixed pins below and to the governing ledger entries. Authenticate each ledger before parsing it. The separately sealed source_manifest.json enumerates all 23 targeted input/implementation/ledger authorities, exact paths, pins, observed digests and ledger bindings; it records both new source hashes and the environment before scientific execution.

- `01_raw_extracted/metadata.csv`: `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`.
- `02_audit/participant_disjoint_outer_fold_manifest.csv`: `6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f`.
- `05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv`: `d096fc8694ad9b2ea4aac2f44597c2cf570e3e5a430382d62fc2b464d6ecfab1`.
- `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json`: `39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227`.
- `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv`: `5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48`.
- `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_fold_metrics.csv`: `4f826b504ef1f39862ddbe0a62f2a1f121801b63a055e5e39bb1a72917fc41d2`.

Metadata is bound by run_manifest.json -> source_hashes; the outer manifest by participant_disjoint_validation_hashes.sha256; original predictions by outer_prediction_lock_manifest.json -> hashes; the three final metric files by phase_a_final_evaluation_audit.json -> output_file_sha256. The original run manifest is additionally bound by phase_a_hashes.sha256. Supporting source pins and their existing ledger links are frozen in the analysis code and source manifest. The final evaluation audit has no embedded self-hash; its raw-byte snapshot is pinned explicitly as 485a442ad76ec88280587132ccac7c51e4aea99d633cf210974727fe82c6b562.

Every stage must authenticate externally supplied hashes for the executing source, companion verifier, and this protocol. Analysis also requires the externally supplied frozen source-manifest hash. No current-source self-acceptance is allowed. Original implementation modules are inspected/authenticated only, never imported or executed.

Required executable: C:/Users/admin/AppData/Local/Programs/Python/Python310/python.exe.
Required exact versions: Python 3.10.11; NumPy 2.2.6; pandas 2.3.3; scikit-learn 1.7.2. Stop on any difference. Record versions and invocation bindings.

## 3. Cohort and comparator

Retain all 4,341 spectra and all 35 patients under the original five exhaustive, non-overlapping participant-disjoint outer-test folds, seven test patients and 28 development patients per fold. Test spectrum counts are exactly 718, 900, 936, 843 and 944.

For each fold, sort all development spectra by spectrum_id, parse only those development glucose tokens to float64, and calculate their ordinary unweighted spectrum-level arithmetic mean. Assign this one constant to every test spectrum in that fold. The comparator is the original DUMMY_MEAN convention, DummyRegressor(strategy="mean"), eligible originally with PP00_RAW_MC. No Raman intensities, preprocessing or original estimator execution are needed: mean-centering cannot affect a Dummy constant.

Do not use global, patient-balanced-training, patient-specific, median, inner-fold-averaged or test-derived constants. Do not transform or clip targets or predictions. Each fold's training-target conversion is restricted to its development population. CSV parsing may retain target strings opaquely for identity validation. A person is legitimately development data in four other folds; this is not complete historical target blinding. Schema inspection and historical result availability do not constitute prospective blinding.

## 4. Strict execution order and fail-closed gates

1. Freeze this protocol and its hash sidecar, both source hashes, source manifest and environment before any baseline constant/prediction/error calculation.
2. Validate exact schemas, 4,341 unique spectrum IDs and source rows (0..4340), 35 patients, metadata/manifest/original-prediction identity agreement, one test fold per patient and spectrum, and exact seven-patient fold membership.
3. Generate constants using only development targets. Produce reference-free baseline rows with spectrum_id, source_row, patient_id, outer_fold, comparator_id, prediction_glucose_mmol_L and development_spectrum_id_sha256.
4. BEFORE locking, require complete identity coverage, fold membership, finite fold-constant predictions and agreement with all 718 original fold-1 DUMMY_MEAN predictions, rtol=0 and atol=1e-12 mmol/L. Record the maximum absolute prediction difference.
5. Reauthenticate all sources, then write all reference-free baseline predictions and baseline_prediction_lock.sha256. This lock covers the prediction CSV, both new source files, frozen protocol, protocol sidecar and source manifest. Re-read/verify every member before any evaluation reference conversion.
6. AFTER locking, re-read metadata and join reference targets exactly on spectrum_id, source_row, patient_id and the outer_fold supplied by the frozen manifest. No dropping, imputation, reassignment or repair.
7. Calculate only the endpoints in Section 5. Require fold-1 baseline PB-MAE and PB-RMSE across its seven test patients to match the authenticated stored phase_a_fold_metrics.csv values, respectively 3.56222366590386 and 4.5200539055678393 mmol/L, with rtol=0 and atol=1e-12. These are verification checks, not additional reporting endpoints.
8. A separate verifier re-reads authenticated original files and locked predictions in a separate process. It independently fits five sklearn DummyRegressor(strategy="mean") constants on one-column zero placeholder features and sorted development float64 targets, versus the primary NumPy float64 means. It independently computes errors and patient/headline metrics using Python arithmetic and math.fsum, without calling primary metric functions. Require absolute agreement <=1e-12 for each constant, prediction, patient MAE/MSE/RMSE, headline endpoint and descriptive difference. No original model is refitted.
9. Rehash every original input and both source files after execution and before final publication. Any mismatch or verification failure stops immediately; retain identifiable partial outputs and do not clean up, adjust tolerances, overwrite or retry destructively.

## 5. Authorized endpoints only

For each patient p, using its locked baseline predictions:
- n_p: retained spectrum count.
- MAE_p = mean_i(abs(prediction_i - reference_i)), mmol/L.
- MSE_p = mean_i((prediction_i - reference_i)^2), (mmol/L)^2.
- RMSE_p = sqrt(MSE_p), mmol/L.

Baseline PB-MAE = mean of the 35 patient MAEs.
Baseline PB-RMSE = sqrt(mean of the 35 patient MSEs), not mean patient RMSE.
Read original Phase A PB-MAE and PB-RMSE directly from their authenticated headline JSON; never recompute them.
Descriptive differences = original Phase A endpoint minus corresponding baseline endpoint; positive means higher error for the original Phase A procedure.

No bias, pooled error, CI, bootstrap, p-value, correlation, R2, clinical metric, extra baseline, other comparison, or cross-dataset calculation is authorized. Verification differences/tolerances and identity/count/hash checks are not scientific estimands. Preserve unrounded float64 values with round-trippable serialization. Claude's two expectations may be compared only after completion, using agreement at three-decimal display precision, never to tune the analysis.

## 6. Exact deliverables and serialization

Exactly twelve nonempty regular files, no subdirectories:
- protocol.md
- protocol_hashes.sha256
- source_manifest.json
- run_baseline.py
- verify_baseline.py
- baseline_predictions_reference_free.csv
- baseline_prediction_lock.sha256
- baseline_patient_metrics.csv
- baseline_comparison.json
- independent_verification.json
- verification_report.md
- results_lock.sha256

All text is UTF-8 without BOM, LF-only with terminal LF, written in exclusive binary mode including O_BINARY on Windows. Compute hashes from the bytes actually written. Refuse overwrite and any unexpected member or reparse point. Publish the final results lock last, covering exactly the eleven other members, never itself. Verify all final lock members and exact membership after writing; report the final lock's own digest externally.

Primary comparison status does not replace independent verification. Only the separate verifier and final lock can establish COMPLETE_AND_LOCKED. No previously existing publication file, completed Paper Source Package or original scientific artifact may change.

## 7. Interpretation

This is a post-hoc descriptive comparator for incremental predictive usefulness under the existing Phase A folds. A lower baseline error would not show that Raman spectra contain no glucose information or that all Raman methods fail. A higher baseline error would not establish clinical usefulness. The original A-B contrast remains unchanged and compares evaluation procedures, not an isolated causal effect of patient overlap. No submission-readiness claim follows.

STOP after this bounded calculation and verification.
