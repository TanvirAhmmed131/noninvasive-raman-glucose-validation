# Repeated Controlled Patient-Overlap Leakage-Severity Analysis Protocol

Status: frozen prospectively before any leakage-severity partition, model fit, prediction, or metric calculation

## 1. Mandatory label and purpose

Mandatory label:

"Repeated controlled patient-overlap leakage-severity analysis using a fixed probe model; supporting descriptive analysis, not a replacement for the frozen Phase A or Phase B evaluations."

Scientific question:

Does glucose-prediction error change systematically as same-patient train/test identity overlap increases, when test spectra, model family, preprocessing, and training-set size are controlled?

This is a new supporting analysis. It does not modify, replace, reproduce, or redefine Phase A, Phase B, the frozen Phase A-minus-Phase B Validation Optimism Gap, Phase C, Phase D, or the Subject-Fingerprint Analysis. It must not be called a "Phase B replication" or a "new validation optimism gap."

## 2. Frozen authorities and freeze-stage access

| Authority | Raw-byte SHA-256 | Freeze-stage access |
|---|---|---|
| `02_audit/participant_disjoint_outer_fold_manifest.csv` | `6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f` | Identity/day prefix fields only |
| `01_raw_extracted/spectra.npy` | `eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d` | Raw-byte authentication only; values not loaded |
| `01_raw_extracted/metadata.csv` | `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd` | Raw-byte authentication only; target not parsed |
| `02_audit/preprocessing_protocol.md` | `9f4cd1c64445f682a9ec6b626c72e4baa2d7d01ef121dec9e212c7fcb56f9949` | Raw-byte authentication only |
| `02_audit/preprocessing_config.json` | `51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422` | Raw-byte authentication only |
| `02_audit/preprocessing_candidate_registry.csv` | `6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba` | Selected pipeline row only |
| `02_audit/model_candidate_registry.csv` | `5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15` | Selected model row only |
| `02_audit/joint_preprocessing_model_registry.csv` | `54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd` | Selected joint-candidate row only |
| `02_audit/participant_disjoint_validation_protocol.md` | `89e87f178bfedcd7f7c5022b54ef8383e7854a72d3dee6a516fb189ec5458c07` | Raw-byte authentication only |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/outer_selection.json` | `6445a4080a39902aef75dabb0231c73d7f51f95659217e796a76e191db518f5c` | Selected joint-candidate ID only |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_02/outer_selection.json` | `aa54c1e94c100b524941751a89396a5eb9ccb73d957806999e5934fd9e3693a2` | Selected joint-candidate ID only |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_03/outer_selection.json` | `ef7011a4b838701a412fcdbfd4991d3995e4f2e16c5b623cab1e67f6d9bbd3f2` | Selected joint-candidate ID only |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_04/outer_selection.json` | `66ac6604629f395687592a20e8d1e9fe38a74b2f0454a302373fcf51f93ae0db` | Selected joint-candidate ID only |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_05/outer_selection.json` | `c0ab8dd8677eb9d7491742584aea8f4944026fbe06d4980d6de5b510ef6e0673` | Selected joint-candidate ID only |
| `08_code/44_freeze_leakage_severity_protocol.py` | `16ce38f6d1e080cc9e4c1c734dc6b95eca82569376721e7c1ef7a8d3646b4295` | Freezer source only |

The identity/day manifest parser decodes only `spectrum_id`, `source_row`, `patient_id`, and `analysis_day`. Every trailing field is opaque. The target-bearing metadata and raw spectra are authenticated by raw-byte SHA-256 only. No metadata target value or spectral-array value is loaded during protocol freezing.

The five Phase B selection records are raw-hash authenticated. Only the `selected_joint_candidate_id` line is extracted. Their performance fields are not decoded or parsed.

## 3. Frozen cohort

- Spectra: exactly 4,341 structurally valid released spectra.
- Patients: exactly 35, with IDs exactly 1 through 35.
- Raman variables: exactly 940.
- QC-based exclusion: none.
- `analysis_day` is a canonical nonnegative governed label.
- `analysis_day = 0` is retained as observed and valid.
- Its protocol/calendar meaning is unresolved; no calendar meaning is inferred from its numeric value.
- Every patient must have at least two distinct observed day labels so that both probe and reserve sets are non-empty.

The authenticated structural inventory contained exactly 4341 spectrum identities and patient IDs 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35. Observed `analysis_day = 0`: true.

## 4. Repeated patient-level outer splits

Freeze exactly these ten repeat seeds:

`20260804, 20260805, 20260806, 20260807, 20260808, 20260809, 20260810, 20260811, 20260812, 20260813`

For each repeat:

1. Sort the unique patient IDs ascending as 1 through 35.
2. Apply `KFold(n_splits=5, shuffle=True, random_state=repeat_seed)` to patients, never spectra.
3. Every fold has 28 development patients and 7 test patients.
4. Every patient appears in test exactly once per repeat.
5. All spectra inherit their patient's outer role.
6. No target-based or outcome-based balancing, seed search, or post-hoc reassignment is permitted.

Only repeat seed 20260804 shares the original Phase A split seed. This design must not be described as repeated Phase A evaluation.

## 5. Day-disjoint probe and reserve assignment

Within every repeat and outer fold, take each of the seven outer-test patients separately and enumerate that patient's distinct observed `analysis_day` labels.

For each day calculate the deterministic rank key exactly as:

```text
SHA256(UTF8(f"{repeat_seed}|probe_day|{patient_id}|{analysis_day}")).hexdigest()
```

Sort by ascending SHA-256 hexadecimal digest, then by lower numeric `analysis_day` for an exact digest tie.

Let:

```text
probe_day_count = ceil(number_of_observed_days / 2)
```

The first `probe_day_count` ranked days are PROBE/TEST days. Every remaining day is a RESERVE day. Both sets must be non-empty or the analysis fails closed.

The test set consists of every spectrum on a probe day for the seven outer-test patients. Within a repeat/fold this exact test set is immutable across all severity levels. Reserve spectra are never test spectra. A test spectrum and a probe day can never enter training.

Consequently, including at maximum severity:

- train/test spectrum overlap is zero;
- train/test same-day overlap is zero.

## 6. Leakage-severity levels

Freeze exactly `k = 0, 1, 2, 3, 4, 5, 6, 7`, with:

```text
overlap_fraction = k / 7
```

For each repeat/fold, rank the seven outer-test patient IDs using:

```text
SHA256(UTF8(f"{repeat_seed}|outer_fold_{outer_fold}|overlap_patient|{patient_id}")).hexdigest()
```

Sort by ascending digest, then lower numeric patient ID for an exact digest tie.

At severity `k`, the first `k` ranked outer-test patients are LEAKED patients. Training receives all reserve-day spectra from those patients and zero spectra from the other `7-k` outer-test patients.

- `k=0`: zero of seven test-patient identities appear in training.
- `k=7`: all seven test-patient identities appear in training.

`k=7` is not an exact Phase B replication.

## 7. Constant training size and nested development retention

For each repeat/fold define `N_dev` as the number of spectra belonging to its 28 development patients. At severity `k`, define `N_leak` as the number of admitted reserve-day spectra belonging to its `k` leaked test patients.

Training size must remain exactly `N_dev` at every severity. Therefore training contains exactly:

```text
(N_dev - N_leak) retained development spectra + N_leak leakage spectra
```

Rank every development spectrum once per repeat/fold using:

```text
SHA256(UTF8(f"{repeat_seed}|outer_fold_{outer_fold}|development_row|{spectrum_id}")).hexdigest()
```

Sort by ascending digest, then lower `source_row` for an exact digest tie. At severity `k`, retain the first `N_dev - N_leak` ranked development spectra. The retained development sets are thereby nested as severity increases. The ranking is target-free and cannot be adapted.

Every repeat/fold/severity must satisfy all of the following:

- `N_leak < N_dev`;
- every one of the 28 development patients retains at least one spectrum;
- exact training size equals `N_dev`;
- the exact test identity set is unchanged across `k`;
- no `source_row` occurs in both training and test;
- every admitted same-patient leakage spectrum is from a reserve day and every corresponding test spectrum is from a probe day;
- `sample_overlap_count = 0`;
- `same_day_overlap_count = 0`.

Any failure stops the future analysis. No ranking repair, redraw, adaptive removal, or fallback is authorized.

## 8. Fixed probe candidate and provenance

Freeze exactly one joint candidate:

`PP02_SG15P1_SNV_MC__RIDGE_A0001`

No candidate selection, inner cross-validation, tuning, fallback candidate, or severity-specific hyperparameter change is permitted.

This candidate was the common selected Phase B winner in all five independent Phase B outer folds. It is frozen here only as a fixed probe model for relative sensitivity to patient overlap. This supporting analysis is NOT an independent validation of that candidate's optimality.

## 9. Frozen preprocessing

Pipeline ID: `PP02_SG15P1_SNV_MC`.

Operation order:

1. Use all 940 raw Raman variables in governed axis order.
2. Savitzky-Golay smoothing with `window_length=15`, `polyorder=1`, `deriv=0`, `delta=1.0`, and `mode=interp`.
3. Spectrum-wise SNV with `ddof=1`. Fail if the spectrum standard deviation is non-finite or below `1e-12`.
4. Fit the feature mean on training spectra only and subtract that frozen training mean from training and test spectra.

EMSC is disabled. No other preprocessing is authorized. Test spectra never contribute to a fitted preprocessing state.

## 10. Frozen model

Model ID: `RIDGE_A0001`.

Estimator: `sklearn.linear_model.Ridge` with exactly:

- `alpha=0.01`
- `copy_X=true`
- `fit_intercept=true`
- `max_iter=10000`
- `positive=false`
- `solver=lsqr`
- `tol=1e-6`

Model-specific scaler: `sklearn.preprocessing.StandardScaler` with exactly `copy=true`, `with_mean=false`, and `with_std=true`. Fit it on transformed training features only and apply its frozen state to test features.

Target scaling is `NONE`. Fit Ridge with ordinary unweighted spectrum-level loss.

## 11. Test-target isolation and operation order

Partition generation may use only `spectrum_id`, `source_row`, `patient_id`, and `analysis_day`; it may never use glucose.

For every fit, the future implementation must execute in this order:

1. Generate and lock train/test identities without a target.
2. Fit preprocessing using training spectra only.
3. Fit the scaler using training transformed features only.
4. Fit Ridge using training glucose only.
5. Transform test features.
6. Generate every test prediction.
7. Only after all predictions exist, join test glucose references.
8. Calculate only the metrics authorized below.

Test glucose must never influence partition generation, severity definition, development-row removal, preprocessing fit, scaler fit, model fit, or candidate choice.

## 12. Authorized metrics

Within every repeat and severity, every patient appears in probe/test exactly once across the five folds. Using only each patient's probe/test spectra, calculate exactly:

- `MAE_p`
- `MSE_p`
- `RMSE_p`
- `Bias_p`

Then calculate exactly:

```text
PB-MAE = mean(MAE_p across 35 patients)
PB-RMSE = sqrt(mean(MSE_p across 35 patients))
mean_patient_bias = mean(Bias_p across 35 patients)
```

Secondary metrics are exactly pooled MAE and pooled RMSE.

For every repeat and severity `k`, calculate:

```text
delta_PB_MAE_vs_k0 = PB_MAE(k=0) - PB_MAE(k)
delta_PB_RMSE_vs_k0 = PB_RMSE(k=0) - PB_RMSE(k)
```

A positive delta denotes lower error after patient overlap is introduced. These deltas are not the frozen Phase A-minus-Phase B Validation Optimism Gap.

No other metric or statistic is authorized.

## 13. Across-repeat descriptive summary

For every severity across the ten repeats report exactly:

- mean PB-MAE;
- PB-MAE sample SD with `ddof=1`;
- minimum and maximum PB-MAE;
- mean PB-RMSE;
- PB-RMSE sample SD with `ddof=1`;
- minimum and maximum PB-RMSE;
- mean `delta_PB_MAE_vs_k0`;
- mean `delta_PB_RMSE_vs_k0`.

No p-value, confidence interval, bootstrap, permutation test, or significance claim is authorized. Individual repeat curves remain authoritative. Across-repeat means are descriptive robustness evidence only.

## 14. Interpretation boundary

Allowed if supported:

"Prediction error decreased as controlled same-patient identity overlap increased under a fixed probe model."

"Repeated patient-level partitions showed that the observed leakage sensitivity was not confined to the original patient split."

Forbidden interpretations include causal proof that patient identity alone caused Phase B performance, exact reproduction of Phase B, replacement or recalculation of the frozen Phase A-minus-Phase B gap, a clinical-performance claim, an external-generalizability claim, or a universal leakage-magnitude claim.

## 15. Future analysis output contract

A separately created and independently audited future implementation may create only the following six outputs. No figure is authorized.

1. `leakage_severity_fit_design.csv`

Exact columns:

```text
repeat_seed,outer_fold,severity_k,overlap_fraction,n_development_patients,n_test_patients,n_overlapped_test_patients,n_original_development_spectra,n_leakage_training_spectra,n_retained_development_spectra,n_training_spectra,n_test_spectra,sample_overlap_count,same_day_overlap_count,overlapped_patient_ids
```

Expected rows: `10 * 5 * 8 = 400`.

2. `leakage_severity_patient_metrics.csv`

Exact columns:

```text
repeat_seed,severity_k,patient_id,n_test_spectra,mae_mmol_L,mse_mmol2_L2,rmse_mmol_L,bias_mmol_L
```

Expected rows: `10 * 8 * 35 = 2800`.

3. `leakage_severity_repeat_summary.csv`

Exact columns:

```text
repeat_seed,severity_k,overlap_fraction,pb_mae_mmol_L,pb_rmse_mmol_L,mean_patient_bias_mmol_L,pooled_mae_mmol_L,pooled_rmse_mmol_L,delta_pb_mae_vs_k0_mmol_L,delta_pb_rmse_vs_k0_mmol_L
```

Expected rows: `10 * 8 = 80`.

4. `leakage_severity_across_repeat_summary.csv`

Exact columns:

```text
severity_k,overlap_fraction,n_repeats,mean_pb_mae_mmol_L,sd_pb_mae_mmol_L,min_pb_mae_mmol_L,max_pb_mae_mmol_L,mean_pb_rmse_mmol_L,sd_pb_rmse_mmol_L,min_pb_rmse_mmol_L,max_pb_rmse_mmol_L,mean_delta_pb_mae_vs_k0_mmol_L,mean_delta_pb_rmse_vs_k0_mmol_L
```

Expected rows: `8` with `n_repeats=10` in every row.

5. `leakage_severity_summary.json`

It must include the exact governance declarations:

```text
supporting_analysis = true
replaces_phase_a = false
replaces_phase_b = false
redefines_frozen_ab_gap = false
fixed_probe_model = true
inferential = false
```

It must also record all authenticated authority hashes, protocol and implementation hashes, structural and operation counters, the ten repeat seeds, eight severity levels, fixed candidate definition, per-repeat summaries, and the across-repeat descriptive summary. It may contain no unauthorized statistic.

6. `leakage_severity_analysis_hashes.sha256`

The future sidecar must cover every authorized result and its analysis script, exclude itself, use canonical LF, and be written last. Publication figures require a later governed step.

## 16. Future implementation fail-closed boundary

The future analysis must fail before model fitting if any authority hash, cohort identity, dimension, patient split, day split, ranking key, train/test identity, constant-size condition, nested-retention condition, or fixed-candidate definition differs from this protocol.

It must fail before reference access if predictions are incomplete, non-finite, duplicated, or do not exactly cover the locked probe/test identities. It must never overwrite an existing output or modify a Phase A, B, C, D, Subject-Fingerprint, raw, audit, manifest, prediction, runtime, or lock artifact.

## 17. Protocol-freezer governance

Script 44 is inert unless `--freeze` is explicitly supplied. An authorized freeze creates only `02_audit/leakage_severity_analysis_protocol.md` and `02_audit/leakage_severity_analysis_protocol_hashes.sha256`, refuses overwrite, uses deterministic UTF-8 LF serialization and binary-safe exclusive staging, and publishes the protocol first and the sidecar last.

The protocol sidecar contains exactly the protocol and Script 44 and excludes itself. Immediately before publication, all 14 pinned authorities and Script 44 are re-hashed. Any change stops publication and transactional cleanup removes only byte-and-identity-proven artifacts owned by the current process.

## 18. Protocol-freezer activity declaration

- Authority files authenticated: 14
- Manifest identity/day rows parsed: 4341
- Structural inventories completed: 1
- Registry rows validated: 3
- Phase B selected candidate IDs validated: 5
- Metadata target values accessed: 0
- Spectra array values loaded: 0
- Severity partitions generated: 0
- Preprocessing fits: 0
- Models fitted: 0
- Predictions generated: 0
- Prediction values accessed: 0
- Metrics calculated: 0

## 19. Machine-readable contract

```text
ANALYSIS_NAME=Repeated Controlled Patient-Overlap Leakage-Severity Analysis
ANALYSIS_LABEL=Repeated controlled patient-overlap leakage-severity analysis using a fixed probe model; supporting descriptive analysis, not a replacement for the frozen Phase A or Phase B evaluations.
SUPPORTING_ANALYSIS=true
REPLACES_PHASE_A=false
REPLACES_PHASE_B=false
REDEFINES_FROZEN_AB_GAP=false
FIXED_PROBE_MODEL=true
INFERENTIAL=false
SPECTRUM_COUNT=4341
PATIENT_COUNT=35
PATIENT_IDS=1..35
RAMAN_VARIABLE_COUNT=940
REPEAT_COUNT=10
REPEAT_SEEDS=20260804,20260805,20260806,20260807,20260808,20260809,20260810,20260811,20260812,20260813
OUTER_FOLDS_PER_REPEAT=5
DEVELOPMENT_PATIENTS_PER_FOLD=28
TEST_PATIENTS_PER_FOLD=7
PATIENT_SPLITTER=KFold(n_splits=5,shuffle=True,random_state=repeat_seed)
PROBE_DAY_HASH=SHA256(UTF8({repeat_seed}|probe_day|{patient_id}|{analysis_day})).hexdigest()
PROBE_DAY_COUNT=ceil(number_of_observed_days/2)
PROBE_DAY_TIEBREAK=LOWER_ANALYSIS_DAY
RESERVE_DAYS=ALL_NON_PROBE_DAYS
TEST_SET=ALL_PROBE_DAY_SPECTRA_OF_SEVEN_TEST_PATIENTS
TEST_SET_CONSTANT_ACROSS_K=true
SEVERITY_LEVELS=0,1,2,3,4,5,6,7
OVERLAP_FRACTION=k/7
OVERLAP_PATIENT_HASH=SHA256(UTF8({repeat_seed}|outer_fold_{outer_fold}|overlap_patient|{patient_id})).hexdigest()
OVERLAP_PATIENT_TIEBREAK=LOWER_PATIENT_ID
DEVELOPMENT_ROW_HASH=SHA256(UTF8({repeat_seed}|outer_fold_{outer_fold}|development_row|{spectrum_id})).hexdigest()
DEVELOPMENT_ROW_TIEBREAK=LOWER_SOURCE_ROW
TRAIN_SIZE=N_dev
RETAINED_DEVELOPMENT_COUNT=N_dev-N_leak
SAMPLE_OVERLAP_COUNT=0
SAME_DAY_OVERLAP_COUNT=0
FIXED_CANDIDATE_ID=PP02_SG15P1_SNV_MC__RIDGE_A0001
PIPELINE_ID=PP02_SG15P1_SNV_MC
MODEL_ID=RIDGE_A0001
RIDGE_ALPHA=0.01
TARGET_SCALING=NONE
INNER_CV=NONE
CANDIDATE_SELECTION=NONE
METRICS=MAE_p,MSE_p,RMSE_p,Bias_p,PB-MAE,PB-RMSE,mean_patient_bias,pooled_MAE,pooled_RMSE,delta_PB_MAE_vs_k0,delta_PB_RMSE_vs_k0
INFERENCE=NONE
PROTOCOL_FREEZE_TARGET_VALUES_ACCESSED=0
PROTOCOL_FREEZE_SPECTRAL_VALUES_LOADED=0
PROTOCOL_FREEZE_SEVERITY_PARTITIONS_GENERATED=0
PROTOCOL_FREEZE_MODELS_FITTED=0
PROTOCOL_FREEZE_METRICS_CALCULATED=0
SCRIPT_44_SHA256=16ce38f6d1e080cc9e4c1c734dc6b95eca82569376721e7c1ef7a8d3646b4295
```
