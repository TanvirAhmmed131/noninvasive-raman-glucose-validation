# Predicted-vs-Reference Display-Limit Protocol

## Status and scope

| Field | Frozen value |
|---|---|
| Status | FROZEN |
| Figure identity | `PREDICTED_VS_REFERENCE_PHASE_A_VS_PHASE_B` |
| Purpose | Common display geometry for the authorized Phase A versus Phase B Predicted-vs-Reference publication figure |
| Scientific computation | None; the only arithmetic performed was the expressly authorized display-geometry calculation |

This protocol supplements the authenticated `02_audit/final_publication_figure_table_protocol_amendment_01.md`. It freezes only the common numeric display limits and related geometric requirements required by that amendment. It does not authorize figure rendering, an identity join, a joined dataset, model fitting or refitting, preprocessing, prediction generation or regeneration, metric recalculation, or scientific statistical calculation.

These bounds are display geometry only. They are not scientific results, performance metrics, estimates, or inferential statistics.

## Authenticated Amendment 01 binding

The following raw-byte SHA-256 values were authenticated before any governed plotting column was parsed:

| Governed authority | SHA-256 |
|---|---|
| `02_audit/final_publication_figure_table_protocol_amendment_01.md` | `b6b457908e4af7fc557068990be2d4a7d99de76004cf2b358169b0871c1049b5` |
| `02_audit/final_publication_figure_table_protocol_amendment_01_hashes.sha256` | `bd51248f2acd36fcb9f5abf23d0228d5487432e7ba55c66728e1be83de7349e2` |

The Amendment 01 sidecar was also validated as the exact canonical one-member record that binds Amendment 01. No alternate reference or prediction source was used.

## Authenticated Phase A authorities

Every Phase A authority frozen in Amendment 01 was authenticated by exact raw-byte SHA-256 before the stored plotting coordinates were inspected:

| Governed Phase A authority | SHA-256 | Role |
|---|---|---|
| `02_audit/participant_disjoint_outer_fold_manifest.csv` | `6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f` | Authorized stored Phase A references and outer-test identities |
| `02_audit/participant_disjoint_validation_hashes.sha256` | `75d9798f92978524dcfa42e34965e475541b87c42b5bdec8bff61a96aa761a2a` | Direct binding for the participant-disjoint outer manifest |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv` | `d096fc8694ad9b2ea4aac2f44597c2cf570e3e5a430382d62fc2b464d6ecfab1` | Authorized stored Phase A predictions |
| `05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256` | `46fa37c16e4c40e7135606ca0188a212b3d962810db66d91a265065bde3c764d` | Direct binding for the consolidated prediction file and lock manifest |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json` | `3803942ef3d55d5e7ebf2eee35f6fcbc7e64fe49db63687a84937e1092bc282d` | Five-fold prediction-lock authority and reference-free prediction declaration |
| `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_final_evaluation_audit.json` | `485a442ad76ec88280587132ccac7c51e4aea99d633cf210974727fe82c6b562` | PASS final-evaluation audit and one-to-one coverage authority |

The exact Phase A reference-manifest schema was required, in order:

```text
spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,outer_test_fold,primary_cohort_included,split_unit,assignment_seed,assignment_reason
```

The exact Phase A locked-prediction schema was required, in order:

```text
spectrum_id,source_row,patient_id,outer_fold,selected_joint_candidate_id,selected_pipeline_id,selected_model_config_id,prediction_glucose_mmol_L,prediction_order,preprocessing_state_hash,model_state_hash
```

Each authenticated Phase A file contained exactly 4,341 data rows. Only `glucose_mmol_L` from the reference manifest and `prediction_glucose_mmol_L` from the locked prediction file were parsed for display geometry. Both coordinate streams contained exactly 4,341 finite numeric tokens.

## Authenticated Phase B authorities

Every Phase B authority frozen in Amendment 01 was authenticated by exact raw-byte SHA-256 before the stored plotting coordinates were inspected:

| Governed Phase B authority | SHA-256 | Role |
|---|---|---|
| `05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv` | `63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0` | Authorized stored Phase B references and outer-test identities |
| `05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256` | `7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4` | Direct binding for the Phase B outer manifest and split authority |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/outer_predictions_unreferenced.csv` | `6bced13600e25c21a956cb7b3d6cf5875f40e562f12eee1143d39170a363e5cf` | Authorized stored Phase B fold 1 predictions; 869 rows |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/outer_prediction_lock.sha256` | `56465290d4286febafff31d234a6e97803127a4ec0ca96983dcd59c9f9acc276` | Fold 1 prediction-lock authority |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_02/outer_predictions_unreferenced.csv` | `b66f2fd945ec5849aa7ca38a779f34791519ce6aba96c0a1e3f35e42b80ad01a` | Authorized stored Phase B fold 2 predictions; 868 rows |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_02/outer_prediction_lock.sha256` | `792d85859b838a59a449af3c66f4d667cfb540db75dbaae39ef22087a9ff6ca7` | Fold 2 prediction-lock authority |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_03/outer_predictions_unreferenced.csv` | `516e8d85c0ecceb3fb2712192be921737e81a0b659547c828baacb73c978d7d5` | Authorized stored Phase B fold 3 predictions; 868 rows |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_03/outer_prediction_lock.sha256` | `b6fa3c24ce547c2376033e3008e398fa8bfb77edbb62f7c6adfaa2edb9c23009` | Fold 3 prediction-lock authority |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_04/outer_predictions_unreferenced.csv` | `a90738c757b404cb7851306ff0ff4f2a4842960747a1a9c6af943a645800a035` | Authorized stored Phase B fold 4 predictions; 868 rows |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_04/outer_prediction_lock.sha256` | `e6e9d900cd251d3ea21ae89bc2b7ff5f32528803d66a70f517711b00f626d8bc` | Fold 4 prediction-lock authority |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_05/outer_predictions_unreferenced.csv` | `941c81268d5ad358669f79e986fd79a581c086b937a94eb052938b6d8d40006e` | Authorized stored Phase B fold 5 predictions; 868 rows |
| `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_05/outer_prediction_lock.sha256` | `4d147ff0d999b4a3e4cc96e84293898240fbd1d482f2653f6a7efcb341568bd8` | Fold 5 prediction-lock authority |
| `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_audit.json` | `ea1cabb090ad246c4888f779e7bb3b69a52c17354d5a6212fa8123acd40b4e87` | PASS final-evaluation audit and one-to-one coverage authority |
| `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_hashes.sha256` | `5111ae122dcf3ccadbe6e8eb284ca7e152a4715f9f838a4bf16b73ce659d6fb2` | Direct binding for the final audit and frozen Phase B final outputs |

The exact Phase B reference-manifest schema was required, in order:

```text
spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,skin_thickness_um,outer_test_fold,split_unit,stratification_label,random_seed
```

Every authenticated Phase B prediction file was required to have exactly this schema, in order:

```text
spectrum_id,source_row,patient_id,outer_fold,selected_joint_candidate_id,selected_pipeline_id,selected_model_config_id,prediction_glucose_mmol_L,prediction_order,preprocessing_state_hash,model_state_hash
```

The authenticated Phase B reference manifest contained exactly 4,341 data rows. The five authenticated prediction files contained 869, 868, 868, 868, and 868 rows respectively, for exactly 4,341 prediction rows. Only `glucose_mmol_L` from the reference manifest and `prediction_glucose_mmol_L` from the five locked prediction files were parsed for display geometry. Both combined coordinate streams contained exactly 4,341 finite numeric tokens.

The five prediction locks, the split sidecar, and the final-evaluation sidecar/audit bindings were validated before coordinate parsing. No alternate source was used.

## Authorized display-only inspection

Exactly these stored coordinate streams were inspected:

| Phase | Stored plotting column | Authenticated rows inspected | Validation |
|---|---|---:|---|
| Phase A | `glucose_mmol_L` | 4,341 | Exact schema, row count, source hash, finite numeric tokens |
| Phase A | `prediction_glucose_mmol_L` | 4,341 | Exact schema, row count, source hash, finite numeric tokens |
| Phase B | `glucose_mmol_L` | 4,341 | Exact schema, row count, source hash, finite numeric tokens |
| Phase B | `prediction_glucose_mmol_L` | 4,341 | Exact schema, fold row counts, source and lock hashes, finite numeric tokens |

No identity join was performed. No joined dataset was created. No reference-minus-prediction value, residual, error, metric, fitted line, trend, correlation, R2, MAE, RMSE, bias, confidence interval, hypothesis test, bootstrap, permutation result, or other scientific statistic was calculated.

## Frozen display-limit calculation

The only permitted arithmetic was applied across the union of all four authenticated stored coordinate streams. Decimal values were parsed directly from the stored tokens; no coordinate was transformed, repaired, rounded, filtered, aggregated, or paired.

| Display-geometry field | Frozen value |
|---|---:|
| Display-only global minimum | `-9.962465123818278` mmol/L |
| Display-only global maximum | `30.0` mmol/L |
| All stored coordinate values nonnegative | `False` |
| Initial lower multiple of 5 | `-10` mmol/L |
| Initial upper multiple of 5 | `30` mmol/L |
| Maximum exactly equals initial upper limit | `True` |
| Required upper padding applied | `+5` mmol/L |
| Minimum exactly equals initial lower limit | `False` |
| Required lower padding applied | `0` mmol/L |
| Nonnegative lower-limit clamp applied | `False` |
| **Frozen common lower limit** | **`-10` mmol/L** |
| **Frozen common upper limit** | **`35` mmol/L** |

The deterministic rule was applied exactly as follows:

```text
lower_limit = 5 * floor(global_display_min / 5)
upper_limit = 5 * ceil(global_display_max / 5)
```

Because the display-only global maximum `30.0` was exactly equal to the initial upper limit `30`, the upper limit was increased by exactly `5` to `35`. The display-only global minimum was not exactly equal to the initial lower limit, so no lower padding was applied. Not all stored coordinates were nonnegative, so the nonnegative clamp did not apply.

## Frozen common display geometry

The future governed renderer must use the following literal values directly and must not scan coordinates, calculate extrema, infer padding, or otherwise recompute limits:

- Phase A x-axis limits: `[-10, 35]` mmol/L.
- Phase A y-axis limits: `[-10, 35]` mmol/L.
- Phase B x-axis limits: `[-10, 35]` mmol/L.
- Phase B y-axis limits: `[-10, 35]` mmol/L.
- Tick spacing on every x-axis and y-axis: exactly `5` mmol/L.
- x and y must use equal scale in both panels.
- Each scientific plotting region must be square.
- The fixed `y = x` identity line must run exactly from `(-10, -10)` to `(35, 35)` in each panel.

The future renderer must not calculate per-file, per-phase, per-panel, or union extrema. It must not alter, auto-expand, pad, clip, round, or derive the frozen limits. Any inability to honor these literal bounds must fail closed before publication.

## Preserved boundaries and operation record

This protocol does not change the validation-regime labels, identity-only join contract, scientific restrictions, or publication boundaries frozen in Amendment 01. In particular, Phase A remains participant-disjoint unseen-patient evaluation, and Phase B remains an intentional random spectrum-level subject-leakage stress test that is not a valid estimate of unseen-patient generalization.

| Operation or status | Frozen value |
|---|---:|
| Figures created | `0` |
| Joined datasets created | `0` |
| Model fits or refits | `0` |
| Preprocessing operations | `0` |
| Predictions generated or regenerated | `0` |
| Performance metrics calculated or recalculated | `0` |
| Scientific statistics calculated | `0` |
| Existing governed artifacts modified | `0` |
| Display-geometry protocol files created | `2` |

The companion sidecar `02_audit/predicted_vs_reference_display_limit_protocol_hashes.sha256` has exactly one member: this protocol. It uses one lowercase SHA-256 digest, two ASCII spaces, the project-relative forward-slash path, UTF-8 without BOM, and LF termination. It excludes itself.

## Machine-readable contract

```text
PROTOCOL_KIND=PREDICTED_VS_REFERENCE_DISPLAY_LIMIT_PROTOCOL
STATUS=FROZEN
AMENDMENT_01_SHA256=b6b457908e4af7fc557068990be2d4a7d99de76004cf2b358169b0871c1049b5
AMENDMENT_01_SIDECAR_SHA256=bd51248f2acd36fcb9f5abf23d0228d5487432e7ba55c66728e1be83de7349e2
PHASE_A_REFERENCE_COLUMN=glucose_mmol_L
PHASE_A_REFERENCE_ROWS_INSPECTED=4341
PHASE_A_PREDICTION_COLUMN=prediction_glucose_mmol_L
PHASE_A_PREDICTION_ROWS_INSPECTED=4341
PHASE_B_REFERENCE_COLUMN=glucose_mmol_L
PHASE_B_REFERENCE_ROWS_INSPECTED=4341
PHASE_B_PREDICTION_COLUMN=prediction_glucose_mmol_L
PHASE_B_PREDICTION_ROWS_INSPECTED=4341
FINITE_NUMERIC_TOKENS_REQUIRED=True
IDENTITY_JOIN_PERFORMED=False
JOINED_DATASET_CREATED=False
GLOBAL_DISPLAY_MIN=-9.962465123818278
GLOBAL_DISPLAY_MAX=30.0
ALL_STORED_VALUES_NONNEGATIVE=False
FROZEN_COMMON_LOWER_LIMIT=-10
FROZEN_COMMON_UPPER_LIMIT=35
TICK_SPACING_MMOL_L=5
PHASE_A_X_LIMITS=-10|35
PHASE_A_Y_LIMITS=-10|35
PHASE_B_X_LIMITS=-10|35
PHASE_B_Y_LIMITS=-10|35
EQUAL_X_Y_SCALE_REQUIRED=True
SQUARE_PANEL_REQUIRED=True
IDENTITY_LINE_START=-10|-10
IDENTITY_LINE_END=35|35
FUTURE_RENDERER_LIMIT_RECALCULATION_AUTHORIZED=False
FIGURES_CREATED=0
JOINED_DATASETS_CREATED=0
PREPROCESSING_OPERATIONS=0
MODELS_FITTED_OR_REFITTED=0
PREDICTIONS_GENERATED_OR_REGENERATED=0
PERFORMANCE_METRICS_RECALCULATED=0
SCIENTIFIC_STATISTICS_CALCULATED=0
EXISTING_GOVERNED_ARTIFACTS_MODIFIED=0
PROTOCOL_OUTPUT=02_audit/predicted_vs_reference_display_limit_protocol.md
SIDECAR_OUTPUT=02_audit/predicted_vs_reference_display_limit_protocol_hashes.sha256
SIDECAR_MEMBER_COUNT=1
```
