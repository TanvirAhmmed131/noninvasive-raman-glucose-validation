# Phase B Patient-Training-Mean Baseline Post-Hoc Protocol v1

Status after protocol_hashes.sha256 is written and verified: FROZEN_POST_HOC.
Protocol date: 2026-11-05.

> Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

## 1. Timing, scope and preservation

Original Phase B outcomes were known before this comparison was proposed. This is a separately authorized post-hoc descriptive comparator, not preregistered research. Report either direction of result. It uses explicit patient IDs to retrieve means, does not learn/test patient recognition, and is not the original global Dummy-mean selection candidate. Original candidate selections remain unchanged.

Research root, read-only: C:/Users/admin/Desktop/Study/Raman_Glucose_Project.
Active workspace: C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace.
Only output directory: C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Publication_Audits/Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1.
The destination was required to be absent before creation. No overwrite or silent reuse is allowed.

Preserve the original research, existing audit records, completed baseline packages, Paper Source Package, manuscripts, tables and figures unchanged. No old Desktop Publication Workspace file may be accessed. Historical path strings in authenticated audit records are provenance, not permission to access those paths. No original preprocessing, tuning, model fitting, prediction generation, evaluation script, inner-selection validation or bootstrap is executed.

## 2. Raw-byte authentication and ledger bindings

Before scientific use, each user-pinned source must match both its fixed digest and existing governing records. Relative paths resolve only under the read-only research root.

- `01_raw_extracted/metadata.csv`: `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`.
- `05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv`: `63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0`.
- `05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md`: `10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8`.
- `05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256`: `7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4`.
- `02_audit/phase_b_final_evaluation_and_validation_optimism_gap_protocol.md`: `dc97734374a34678781ba2512865daea322faaa44288863cd7f0cbc192200b40`.
- `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json`: `22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8`.
- `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv`: `e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc`.
- `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_audit.json`: `ea1cabb090ad246c4888f779e7bb3b69a52c17354d5a6212fa8123acd40b4e87`.
- `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_hashes.sha256`: `5111ae122dcf3ccadbe6e8eb284ca7e152a4715f9f838a4bf16b73ce659d6fb2`.

### 2.1 Completed-package receipt chain

Use only the completed Study package:
C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02.

PACKAGE_SHA256SUMS.txt excludes itself. Its required digest is 4cd3f511ff73c0baa28272f882637551bcbbebf18330fa00f36b39b1f003be8c. Establish its recorded provenance through:
C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Publication_Audits/Workspace_Comparison_20261102T105257Z/FILE_COMPARISON.json,
required SHA-256 536c250ddfbdc88b21f15fda5eaf3279f375fcd4fd27925812669c2ab5bed360.

Before parsing that JSON, verify the digest and its FILE_COMPARISON.json entry in the same directory's SHA256SUMS.txt. That receipt's previously verified raw-byte digest is d2a5598b2ba60ad1c36ccd78e979d02d45c522f4410427f29a80602a1785daac. In identical_files, require the unique relative_path Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02/PACKAGE_SHA256SUMS.txt to record the same required package-receipt digest as the current bytes.

The authenticated package receipt binds 00_SCOPE/SOURCE_MANIFEST.csv, required SHA-256 fd16692be37ae172a331ef07ea1e2a101eb005c827d55c01126b04f028edbafe. Verify its source/expected/verified-copy digests for B1.01, B1.02, B1.04, A1.03, A1.04, B2.04 and B01.04-B05.04. Authenticate only package members actually consulted; no whole-package re-audit is claimed.

### 2.2 Original scientific authority links

- phase_b_split_hashes.sha256 binds the split protocol and outer manifest.
- The final-evaluation results sidecar binds the original audit, combined result and patient metrics.
- Parse only the final audit's governing_hashes/output_hashes/status/scientific_label subtrees before locking; lexically skip unrelated result-bearing subtrees.
- The audit's fold_lock_sha256 values must equal both the expected five receipt digests and package B01.04-B05.04 records.
- Each of the five original fold receipts binds its prediction CSV, checkpoint_state.json and run_manifest.json. Verify those consulted bytes and relevant common input bindings. Require COMPLETE_AND_LOCKED with the correct outer_fold.
- Metadata, outer manifest and evaluation protocol/sidecar must agree with the audit's governing hashes. The evaluation protocol sidecar is also package-bound under A1.04.
- The only original implementation source consulted for metric definitions is 08_code/27_run_phase_b_final_evaluation.py, SHA-256 e2ea25f66a6e5ab46ac10c18290d70bfc0a07ed4e5b887588f6474a031c446d6, recorded in the authenticated audit. Read-only inspection is permitted; import or execution is prohibited.

source_manifest.json records exact paths, before-execution hashes, source-to-ledger locators, consulted-versus-total historical receipt membership, new source/protocol hashes, environment and invocation bindings. Raw authentication of a receipt plus selected members is not verification of its entire historical member set. Unconsulted bootstrap, inner-selection, spectral-array and unrelated phase files are not opened.

## 3. Freeze and exact cohort

Write and hash this protocol, run_baseline.py, verify_baseline.py, source_manifest.json and environment before any new constant, prediction or performance. Enforce externally supplied SHA-256 digests for both sources and protocol on every stage; scientific stages also require the frozen source-manifest digest. Do not accept the current executing source merely by calculating its own hash.

Use all 4,341 spectra and all 35 patients, including 18 and 29. There is no temporal eligibility or day-disjoint restriction. Preserve the existing five folds; do not create splits.

Read outer_spectrum_fold_manifest.csv with usecols limited exactly to:
spectrum_id, source_row, patient_id, outer_test_fold.
Do not materialize its glucose column. Obtain numeric glucose exclusively from authenticated metadata.csv.

Each spectrum has one outer_test_fold; it is development data in the other four folds. Reconcile spectrum_id/source_row/patient_id one-to-one with metadata and the original locked predictions. Before locking, parse original prediction identity fields only.

Require:
- fold 1: 3,472 development spectra and 869 test spectra;
- folds 2-5: 3,473 development spectra and 868 test spectra each;
- every patient appears in development and test in every fold;
- all patient-fold training/test subsets are nonempty;
- train/test spectrum identity overlap is zero;
- 4,341 unique spectrum IDs and source rows, 35 patients, no missing/extra prediction.

## 4. Comparator and target access

For patient p and outer fold k:

T[p,k] = all spectra belonging to p whose outer_test_fold != k.
V[p,k] = all spectra belonging to p whose outer_test_fold == k.
c[p,k] = arithmetic mean of canonical glucose_mmol_L over T[p,k].

Exactly 175 constants are required. Every test spectrum in V[p,k] receives c[p,k].

Use equal weight per training spectrum, not per day. Sort training identities by ascending source_row within each patient-fold. Convert canonical decimal tokens with Python float's correctly rounded decimal-to-binary64 parsing, then use float64 arrays. Preserve unrounded values with round-trippable serialization.

Each fold uses an explicit target mask containing all and only its development spectra. Each constant then selects all and only its own patient's masked targets. Exclude the entire relevant test fold from that fold's target materialization and mean. No global all-spectrum patient mean, other-patient glucose, global mean, target transformation, clipping, selection, fallback or tuning is permitted.

This is cross-fitting, not a single sealed temporal holdout. Generating all five folds legitimately converts 17,364 training target occurrences spanning all 4,341 unique spectrum identities before the consolidated prediction lock: every spectrum is training data four times and test data once. The independent pre-lock check performs the same authorized reuse separately.

Do not claim that zero test-labelled values were globally materialized, that all evaluation glucose remained globally unseen, or that historical blinding was restored. The enforceable boundary is per prediction: its own full test fold is excluded and its mean uses only its patient's development targets.

Before locking, calculate constants, reference-free predictions and structural/mean-verification differences only. No residual, accuracy calculation or original patient-performance parsing is allowed. Raw whole-file hashing and opaque unselected metadata bytes are distinct from numeric target materialization.

## 5. Exact prediction schema, binding and pre-lock verification

Write exactly:
spectrum_id,source_row,patient_id,outer_fold,comparator_id,prediction_glucose_mmol_L,patient_training_identity_sha256

comparator_id = PATIENT_OUTER_DEVELOPMENT_MEAN.
Order rows by outer_fold then source_row. Do not include reference or error columns.

For each patient-fold training-identity hash:
- Start UTF-8 bytes with the literal context line "patient_id={p}|outer_fold={k}\n", using decimal integers.
- Append every training identity sorted by source_row as "spectrum_id|source_row|patient_id\n".
- Use LF only and SHA-256 of that exact sequence.
No glucose value is included in the hash encoding.

Before any new prediction lock, run verify_baseline.py --prelock in a separate process with the frozen external source/protocol/manifest digests. It independently derives all 175 training/test subsets, checks full test-fold exclusion and exact coverage, fits sklearn DummyRegressor(strategy="mean") on zero placeholder features and the corresponding training targets, and checks all 4,341 serialized predictions plus training bindings at rtol=0, atol=1e-12 mmol/L.

The 175 placeholder Dummy fits are authorized only as constant verification, never original model fitting or patient-recognition training. The scientific membership reconciliation and mean implementation are separate from the primary NumPy implementation; duplicated security/hash/serialization utilities do not themselves constitute arithmetic independence.

Reject any nonzero verifier exit, stderr, incomplete checks, hash change, empty subset, identity conflict or tolerance failure. Preserve the independent response and process/source bindings in the later audit records.

Only after that PASS, publish baseline_prediction_lock.sha256 covering exactly:
both scripts, protocol.md, protocol_hashes.sha256, source_manifest.json, and baseline_predictions_reference_free.csv.
Exclude the lock itself. Re-read and verify all six members before evaluation. The lock controls subsequent prediction changes, not unseen outcomes or historical blinding.

## 6. Authorized evaluation and separate arithmetic check

After the verified lock, join all 4,341 baseline out-of-fold predictions to canonical metadata references on spectrum_id/source_row/patient_id, with exact frozen outer-fold agreement. Only now parse original prediction values and original patient performance.

Pool each patient's predictions across all five folds before calculating:
- n_spectra;
- MAE_p = mean(abs(prediction - reference));
- MSE_p = mean((prediction - reference)^2).

Across the 35 patients:
PB-MAE = mean(MAE_p).
PB-RMSE = sqrt(mean(MSE_p)), not mean(patient RMSE).

Never average fold or patient-fold errors as equal-weight units.

Read unchanged original Phase B point estimates from authenticated stored results:
PB-MAE = 2.322708839210933 mmol/L.
PB-RMSE = 3.0410882870698015 mmol/L.

Report only original Phase B minus baseline for these two endpoints. Positive means higher original Phase B error.

After locking, reproduce original patient MAE/MSE and both original headline endpoints from the five stored prediction CSVs and canonical metadata solely as evaluation-code checks. Compare to stored results using rtol=0, atol=1e-12; do not replace or modify them, execute original evaluation code or recalculate their CIs.

Run a separate --final verifier process using Python scalar errors/math.fsum rather than primary NumPy arithmetic or primary scientific helper calls. It checks every baseline patient MAE/MSE, both baseline endpoints, original-result reproductions and both descriptive differences at the same tolerance. Record all 175 constants, training/test counts and identity hashes in baseline_comparison.json, including embedded independent records.

No new CI, bootstrap, significance test, correlation, R2, bias, pooled metric, patient-win count, clinical metric, permutation, additional baseline, explained-leakage percentage, A-B baseline decomposition or cross-phase contrast is permitted. The frozen A-B Validation Optimism Gap remains untouched and is not recalculated.

## 7. Environment, exact files and publication

Use only C:/Users/admin/AppData/Local/Programs/Python/Python310/python.exe with bytecode writing disabled (-B).
Require Python 3.10.11, NumPy 2.2.6, pandas 2.3.3 and scikit-learn 1.7.2. Record versions; stop on mismatch. Do not install/update packages.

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

Write text exclusively in binary-safe mode, including O_BINARY where available, UTF-8 without BOM, LF-only and terminal LF. Hash/verify bytes after writing. Refuse overwrites, unexpected members, reparse points and unsafe paths. Write results_lock.sha256 last, covering exactly the eleven other files and excluding itself; verify it and report its own hash externally.

Recheck every consulted source and the new code/protocol bindings at stage boundaries and completion. On any failure preserve identifiable partial/diagnostic outputs, report and stop. Do not repair sources, overwrite, adjust tolerances, adapt the method or retry to force agreement.

## 8. Interpretation, integrity scope and stop

This comparator assesses a simple explicit-patient training-mean rule under the existing Phase B stress-test design. Its result does not establish that the original model recognizes patients, that identity causes the optimism gap, or that lower error proves glucose-specific tracking. It is not unseen-patient performance or clinical validation.

Integrity checks establish consulted byte identities, recorded authority bindings and this bounded arithmetic. They do not revalidate every historical lock member, original inner selection or original model internals. The result is post-hoc and descriptive, with no new inferential uncertainty estimate.

Finish only this comparison and its verification, then STOP.
