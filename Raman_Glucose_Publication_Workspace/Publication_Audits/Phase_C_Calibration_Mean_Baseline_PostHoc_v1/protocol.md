# Phase C Patient-Specific Calibration-Mean Baseline Post-Hoc Protocol v1

Status after protocol_hashes.sha256 is written and verified: FROZEN_POST_HOC.
Protocol date: 2026-11-05.

> Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

## 1. Authorization, timing and preservation

The Phase C results were already known before this comparison was proposed. This is a separately authorized post-hoc descriptive benchmark, not preregistered research. The new prediction lock gives prospective control over this new calculation only; it does not restore historical blinding. Report the result regardless of direction.

This protocol does not modify or amend the original Phase C modeling protocol, original selection candidates or their interpretation. Dummy is not added as an original selection candidate. All original results, protocols, scripts, runtime files, locks, manuscripts, figures, tables, the Phase A post-hoc package and the completed Paper Source Package remain unchanged.

Research source (strictly read-only): C:/Users/admin/Desktop/Study/Raman_Glucose_Project.
Active workspace: C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace.
Only new output directory: C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Publication_Audits/Phase_C_Calibration_Mean_Baseline_PostHoc_v1.
The directory was required to be absent before creation. Never overwrite or silently reuse an existing directory. No old Desktop Publication Workspace file may be read or written.

## 2. Exact authority chain

Before scientific use, authenticate raw bytes against both these user-supplied pins and their existing governing records:

- `01_raw_extracted/metadata.csv`: `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`.
- `02_audit/original_style_candidate_split_manifest.csv`: `b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080`.
- `02_audit/original_style_candidate_patient_summary.csv`: `851426111da3df9290adea144a109927427bd3c9246ac1aec138b6c6030d2a71`.
- `02_audit/phase_c_patient_specific_temporal_modeling_protocol.md`: `fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43`.
- `02_audit/phase_c_inner_day_block_manifest.csv`: `72bf2182f957d1bd4eb57ada9b45c869b7835d276058e35c820188a5f4733e9a`.
- `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json`: `7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c`.
- `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv`: `e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617`.
- `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_predictions_with_reference.csv`: `8b3d8114761ad6fa0727acabf3bb514476dd9257a869e8c430415ee98024db3e`.
- `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_evaluation_lock.sha256`: `acfb84fdedda92263f20ede095348687d5322b2a0435a3984dc79b034bae1476`.

Metadata and the three original final-evaluation result files are bound by the exact existing phase_c_final_evaluation_lock.sha256. The split, summary, inner manifest and original Phase C protocol are bound by 02_audit/phase_c_temporal_protocol_hashes.sha256. The latter's digest is b23082453e546f14be2b88c4b14d54ccbb9e9322dc319e7688a57df0a666365e.

Authenticate the current Study Paper Source Package:
C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02.
Its PACKAGE_SHA256SUMS.txt SHA-256 is 4cd3f511ff73c0baa28272f882637551bcbbebf18330fa00f36b39b1f003be8c. It binds 00_SCOPE/SOURCE_MANIFEST.csv, SHA-256 fd16692be37ae172a331ef07ea1e2a101eb005c827d55c01126b04f028edbafe. SOURCE_MANIFEST rows C1.02 and C4.04 respectively bind the temporal ledger and final-evaluation lock. Authenticate their recorded hashes, not just current bytes. The already final-lock-bound patient_01 prediction lock provides a further recorded temporal-ledger binding.

Verify every one of the 77 members of the original final-evaluation lock and the 15 members of the temporal ledger by hash. This is targeted member-byte authentication, not execution or a new project-wide scientific audit. The scripts in those member sets must never be executed or imported.

source_manifest.json must record every exact source path, expected and observed hash, source-to-ledger locator, code hash, protocol hash, environment and execution binding before any baseline constant or performance is calculated. Each actual stage requires externally supplied audited SHA-256 digests for both new scripts and this protocol; scientific stages additionally require the frozen source-manifest digest. Reauthenticate sources at stage boundaries and completion.

## 3. Cohort and frozen membership

Use exactly the 33 eligible patients: 1-17, 19-28 and 30-35. Exclude patients 18 and 29.

Exact frozen role coverage:
- calibration: 3,279 spectra; 25 observed analysis days per eligible patient;
- final validation: 666 spectra; final five observed analysis days per eligible patient;
- unassigned_middle: 165 spectra, unused;
- ineligible_insufficient_days: 231 spectra, unused.

Authority for membership is the existing original_style_candidate_split_manifest.csv, cross-checked against original_style_candidate_patient_summary.csv and phase_c_inner_day_block_manifest.csv. Reconcile the entire four-field composite identity: spectrum_id, source_row, patient_id, analysis_day. Verify metadata identity agreement, exact per-patient summary counts, unique spectra/source rows, disjoint calibration/validation day sets, calibration-only inner membership, and the frozen ten block day counts [3,3,3,3,3,2,2,2,2,2].

Any first-25/final-five check verifies the existing assignment only; it must not create replacement membership. Never reconstruct membership from calendar dates, counts or a newly selected split. analysis_day is a nonnegative observed governed label: retain zero wherever present; infer no calendar meaning.

## 4. Comparator and numerical convention

For each eligible patient p, use all and only that patient's frozen calibration spectra. Sort by ascending source_row. Convert the selected canonical metadata glucose decimal tokens by Python float's correctly rounded decimal-to-binary64 conversion and materialize a NumPy float64 array; preserve round-trip serialization.

c_p = ordinary arithmetic mean of those calibration glucose values, with equal weight per spectrum.
Predict every one of p's frozen final-validation spectra with c_p.

Do not use equal weighting of daily means, another patient's glucose, validation glucose, unassigned-middle glucose, ineligible-patient glucose, global means or patient-specific information not authorized here. No Raman spectral intensity, transformation, clipping, preprocessing, tuning or original model fitting is needed.

Write predictions in ascending patient_id and, within patient, ascending source_row order. Bind each patient's sorted calibration composite identities using SHA-256 of the UTF-8 LF sequence "spectrum_id|source_row|patient_id|analysis_day\n". New CSV/JSON numeric serialization must preserve unrounded float64 values.

## 5. New reference boundary and independent pre-lock check

1. Write, hash and freeze this protocol, both new scripts, the source manifest and environment before calculation.
2. Parse temporal authorities with structural usecols only; exclude their glucose columns. Metadata structural inspection selects only the four identity fields. Whole-file hash reads are allowed and must not be represented as zero byte access.
3. Calibration target loading scans authenticated canonical metadata byte records, matches the four-field identity, and converts only authorized calibration glucose tokens. No validation, middle or ineligible glucose token may be decoded/converted to a number. Reading unselected tokens opaquely as input bytes is not evaluation-reference materialization.
4. Calculate 33 NumPy float64 constants and serialize all 666 reference-free predictions. Schema:
   spectrum_id,source_row,patient_id,analysis_day,comparator_id,prediction_glucose_mmol_L,calibration_identity_sha256.
   comparator_id is PATIENT_CALIBRATION_MEAN. No validation reference, residual, error or performance field is allowed.
5. Before a prediction lock exists, invoke verify_baseline.py --prelock in a separate process with the fixed external digests. It independently reconciles membership, converts only the 3,279 calibration targets, fits sklearn DummyRegressor(strategy="mean") using zero placeholder features only, and verifies all 33 constants and all 666 serialized predictions. Require rtol=0, atol=1e-12 mmol/L. Original validation references, residuals and patient performance remain unmaterialized; no performance calculation occurs.
6. The primary script must reject any nonzero verifier exit, stderr, incomplete verification, identity/count difference or prediction-file hash change. The pre-lock response and its process/source binding are preserved in the later comparison and independent audit records.
7. Reauthenticate sources, then publish baseline_prediction_lock.sha256 covering exactly the two scripts, protocol, protocol sidecar, source manifest and reference-free prediction CSV. Exclude the lock itself. Re-read and verify all six members.
8. Only after that verified lock may the 666 validation targets be converted from canonical metadata and original validation predictions/references and patient metrics be parsed. There is no Phase A fold-1 Dummy-equivalence gate.

This lock and process record provide an auditable new sequence, not independent proof of historical target blinding or a cryptographic timestamp certification.

## 6. Authorized endpoints and evaluation-code checks

Join on the exact frozen four-field composite identity. No missing/duplicate/nonfinite value, dropping, repair, imputation or altered assignment is permitted.

For each eligible patient:
- n_validation_spectra;
- MAE_p = mean(abs(baseline prediction - canonical reference)), mmol/L;
- MSE_p = mean((baseline prediction - canonical reference)^2), (mmol/L)^2.

Across the same 33 patients:
- Baseline PB-MAE = mean(MAE_p).
- Baseline PB-RMSE = sqrt(mean(MSE_p)), not mean(patient RMSE).

Read the unchanged original Phase C point estimates from their authenticated result:
- PB-MAE = 2.5060477729346413 mmol/L;
- PB-RMSE = 3.4286989736043036 mmol/L.

Report only the two descriptive original Phase C-minus-baseline endpoint differences. Positive means higher original Phase C error.

As expressly authorized evaluation-code checks after prediction locking, reproduce original MAE/MSE values for the 33 patients from the frozen original predictions and canonical metadata validation references. Compare against the stored original patient values and reproduce the two original headline endpoints. Do not run the original evaluation script, change its artifacts, or recalculate original confidence intervals. Require rtol=0, atol=1e-12 for metric/reference agreement. These reproductions are verification, not new scientific comparisons or replacement original results.

A separate final verifier independently computes baseline and original-check errors using Python scalar arithmetic/math.fsum without importing primary arithmetic functions. Validate every patient MAE/MSE, both baseline endpoints, both original endpoint checks and the two descriptive differences at rtol=0, atol=1e-12. Shared, duplicated security/hash/serialization utilities are not arithmetic independence; the scientific arithmetic and membership reconciliation must be separately implemented.

No patient RMSE reporting, bias, pooled metrics, patient-win counts, new bootstrap, CI, significance test, p-value, correlation, R2, clinical metric, cross-phase contrast, calibration-burden curve, spectral attribution, permutation or other comparison is authorized.

## 7. Environment, publication and failure rules

Use only C:/Users/admin/AppData/Local/Programs/Python/Python310/python.exe with bytecode writing disabled (-B).
Require Python 3.10.11; NumPy 2.2.6; pandas 2.3.3; scikit-learn 1.7.2. Record versions, refuse any difference and never install/update packages.

Exactly twelve final regular files, no subdirectories:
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

New text must be UTF-8 without BOM, LF-only and terminal LF, with exclusive binary-safe writes including O_BINARY where available. Hash and verify the actual written bytes. Refuse overwrites, unexpected members, reparse points and unsafe paths. Publish results_lock.sha256 last, covering all eleven other files but excluding itself; verify it afterward and report its own SHA-256 externally.

Recheck all authenticated sources, both new source files and the protocol before final publication and at completion. On any check failure, preserve partial/diagnostic outputs in this directory, report failure and stop. Do not clean up, adapt the analysis, adjust tolerances, rerun original science or retry to force agreement.

## 8. Interpretation and stop

This post-hoc descriptive comparison concerns already calibrated patients, never unseen-patient performance. Beating this comparator alone does not establish a biological glucose mechanism; failing to beat it does not establish absence of glucose information. No inference about clinical usefulness, causality, other phases, historical blinding, or submission readiness follows.

Hash and numerical checks establish the consulted byte identities, governing bindings and this bounded arithmetic. They do not independently reproduce original preprocessing/model fitting or certify their biological meaning. The original CIs are not reproduced, and no new inferential uncertainty is estimated.

Finish only this comparison and its independent verification, then STOP.
