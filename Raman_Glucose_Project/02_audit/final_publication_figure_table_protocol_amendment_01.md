# Final Publication Figure and Table Protocol — Amendment 01

## Status and immutable relationship to the original protocol

| Field | Frozen value |
|---|---|
| Amendment | 01 |
| Status | Frozen governance amendment; no figure rendered and no joined dataset created |
| Additional figure | Predicted-vs-Reference Glucose: Phase A versus Phase B |
| Raman overview | Existing audited representative raw Raman spectra authorized for reuse |

This amendment supplements but does not replace, edit, or otherwise modify the immutable `02_audit/final_publication_figure_table_protocol.md`. Except for the two narrow authorizations stated below, every scientific, interpretive, computational, access, visual-style, and publication-governance boundary in the original protocol remains mandatory and unchanged.

The authenticated original publication authority chain is:

| Governed authority | SHA-256 |
|---|---|
| `02_audit/final_publication_figure_table_protocol.md` | `f2154bbd8dc286cd3a729e5c42bec4362a1963a49125f6fdbea05dcf3b2be8ee` |
| `02_audit/final_publication_figure_table_protocol_hashes.sha256` | `a2a66a3da81d25135dad17bbe4051ad2d1b5895c9f9cf7dfe46e417f14cf866b` |
| `08_code/46_freeze_final_publication_figure_table_protocol.py` | `6b4c5dbdb14b5674b773bb7efaa52350e453f123285488b88d4008908d83ac84` |

The original sidecar contains and authenticates the original protocol and Script 46 entries shown above. Amendment 01 makes exactly these narrow changes to the original publication plan:

1. It adds exactly one authorized publication figure, identified by the scientific identity `PREDICTED_VS_REFERENCE_PHASE_A_VS_PHASE_B`, beyond the original Figure 1–4 membership. It does not renumber Figures 1–4 or force main-manuscript versus Supplement placement; a later governed rendering/publication step may assign its display number without changing this contract.
2. Solely for that future figure, it permits read-only parsing of the exact reference manifests and locked prediction files authenticated below, followed by the identity-only validation/join frozen here. This is a narrow exception to the original prohibition on reading original prediction and target/reference values during publication rendering. It does not authorize `metadata.csv`, any other target source, any residual or metric calculation, or any broader access.
3. It authorizes reuse of the exact already-audited Raman overview files authenticated below. Reuse does not authorize reading raw spectral arrays, re-rendering the source data, selecting another spectrum, or aggregating spectra.

## Additional publication figure authorization

### Scientific identity and two-panel scope

The additional figure is titled:

> Predicted-vs-Reference Glucose: Phase A versus Phase B

It contains exactly two scientific panels:

- **Panel A — Phase A participant-disjoint unseen-patient evaluation.** Phase A is the valid estimate of unseen-patient performance in this project.
- **Panel B — Phase B intentional random spectrum-level subject-leakage stress test.** The mandatory label is: **“Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.”**

For each panel, and only after all authority, schema, row-count, uniqueness, coverage, and fold-consistency gates pass:

- x-coordinate: the exact stored `glucose_mmol_L` value from that phase's authenticated reference manifest;
- y-coordinate: the exact stored `prediction_glucose_mmol_L` value from that phase's authenticated locked prediction artifact or artifacts.

Only already-frozen values may be displayed. This authorization does not permit a model or preprocessing rerun, prediction generation, metric recalculation, residual calculation, fitted regression or trend line, Pearson or Spearman correlation, R2, MAE, RMSE, bias, confidence interval, hypothesis test, or any other statistic or inference.

A fixed `y = x` identity reference line is authorized because it is a geometric reference and is not fitted to the data. No fitted line is authorized.

## Authenticated Phase A authorities

The following exact raw-byte SHA-256 values are frozen for future rendering:

| Governed Phase A authority | SHA-256 | Role |
|---|---|---|
| `02_audit/participant_disjoint_outer_fold_manifest.csv` | `6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f` | Reference values, identities, and frozen outer-test fold membership |
| `02_audit/participant_disjoint_validation_hashes.sha256` | `75d9798f92978524dcfa42e34965e475541b87c42b5bdec8bff61a96aa761a2a` | Directly binds the participant-disjoint outer manifest |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv` | `d096fc8694ad9b2ea4aac2f44597c2cf570e3e5a430382d62fc2b464d6ecfab1` | Locked consolidated Phase A predictions |
| `05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256` | `46fa37c16e4c40e7135606ca0188a212b3d962810db66d91a265065bde3c764d` | Directly binds the consolidated prediction file and lock manifest |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json` | `3803942ef3d55d5e7ebf2eee35f6fcbc7e64fe49db63687a84937e1092bc282d` | Records the exact five fold-lock hashes and that reference glucose is absent from locked predictions |
| `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_final_evaluation_audit.json` | `485a442ad76ec88280587132ccac7c51e4aea99d633cf210974727fe82c6b562` | PASS audit recording 4,341 one-to-one joined rows and no spectrum-level reference/residual output file |

The Phase A reference-manifest schema must be exactly, in order:

```text
spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,outer_test_fold,primary_cohort_included,split_unit,assignment_seed,assignment_reason
```

The Phase A prediction schema must be exactly, in order:

```text
spectrum_id,source_row,patient_id,outer_fold,selected_joint_candidate_id,selected_pipeline_id,selected_model_config_id,prediction_glucose_mmol_L,prediction_order,preprocessing_state_hash,model_state_hash
```

Each file must contain exactly 4,341 data rows. The participant-disjoint validation sidecar binds the reference manifest, the Phase A sidecar binds the consolidated prediction file, and the final-evaluation audit records that the locked predictions and references matched one-to-one on all four identifiers.

For this display only, `02_audit/participant_disjoint_outer_fold_manifest.csv` is the authorized source of the stored Phase A `glucose_mmol_L` values. The original Phase A evaluation provenance and its use of `metadata.csv` are not changed. The prior audit's recorded one-to-one agreement between metadata identities, the frozen fold manifest, and locked predictions is preserved; this amendment does not authorize opening `metadata.csv`.

## Authenticated Phase B authorities

### Reference and split authority

| Governed Phase B authority | SHA-256 | Role |
|---|---|---|
| `05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv` | `63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0` | Reference values, identities, and frozen outer-test fold membership |
| `05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256` | `7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4` | Directly binds the Phase B outer manifest and split protocol |

The Phase B reference-manifest schema must be exactly, in order:

```text
spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,skin_thickness_um,outer_test_fold,split_unit,stratification_label,random_seed
```

It must contain exactly 4,341 data rows.

For this display only, `05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv` is expressly authorized as the source of the stored Phase B `glucose_mmol_L` values. The Phase B final-evaluation protocol's designation of `01_raw_extracted/metadata.csv` as the evaluation reference authority remains unchanged for the completed evaluation. This amendment authorizes the already-frozen outer manifest as a publication-display reference source because the governed split and final-evaluation audits record preserved reference mapping, exact manifest coverage, and a 4,341-row one-to-one join. It does not authorize opening `metadata.csv`.

### Locked prediction and fold-lock authorities

Every Phase B prediction file must have exactly this schema, in order:

```text
spectrum_id,source_row,patient_id,outer_fold,selected_joint_candidate_id,selected_pipeline_id,selected_model_config_id,prediction_glucose_mmol_L,prediction_order,preprocessing_state_hash,model_state_hash
```

| Outer fold | Locked prediction authority | Expected rows | Prediction SHA-256 | Prediction-lock authority | Prediction-lock SHA-256 |
|---:|---|---:|---|---|---|
| 1 | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/outer_predictions_unreferenced.csv` | 869 | `6bced13600e25c21a956cb7b3d6cf5875f40e562f12eee1143d39170a363e5cf` | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_01/outer_prediction_lock.sha256` | `56465290d4286febafff31d234a6e97803127a4ec0ca96983dcd59c9f9acc276` |
| 2 | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_02/outer_predictions_unreferenced.csv` | 868 | `b66f2fd945ec5849aa7ca38a779f34791519ce6aba96c0a1e3f35e42b80ad01a` | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_02/outer_prediction_lock.sha256` | `792d85859b838a59a449af3c66f4d667cfb540db75dbaae39ef22087a9ff6ca7` |
| 3 | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_03/outer_predictions_unreferenced.csv` | 868 | `516e8d85c0ecceb3fb2712192be921737e81a0b659547c828baacb73c978d7d5` | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_03/outer_prediction_lock.sha256` | `b6fa3c24ce547c2376033e3008e398fa8bfb77edbb62f7c6adfaa2edb9c23009` |
| 4 | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_04/outer_predictions_unreferenced.csv` | 868 | `a90738c757b404cb7851306ff0ff4f2a4842960747a1a9c6af943a645800a035` | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_04/outer_prediction_lock.sha256` | `e6e9d900cd251d3ea21ae89bc2b7ff5f32528803d66a70f517711b00f626d8bc` |
| 5 | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_05/outer_predictions_unreferenced.csv` | 868 | `941c81268d5ad358669f79e986fd79a581c086b937a94eb052938b6d8d40006e` | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_05/outer_prediction_lock.sha256` | `4d147ff0d999b4a3e4cc96e84293898240fbd1d482f2653f6a7efcb341568bd8` |

Each lock binds its corresponding prediction file, the outer manifest, the Phase B split sidecar, and the governed fold runtime. All five lock files must validate exactly before any prediction row is parsed. The five prediction files must contribute exactly 4,341 rows in total, with no duplicate identity across files.

### Phase B final-audit authority

| Governed Phase B authority | SHA-256 | Role |
|---|---|---|
| `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_audit.json` | `ea1cabb090ad246c4888f779e7bb3b69a52c17354d5a6212fa8123acd40b4e87` | PASS audit pinning the five lock hashes and outer-manifest hash and recording a 4,341-row one-to-one reference join |
| `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_hashes.sha256` | `5111ae122dcf3ccadbe6e8eb284ca7e152a4715f9f838a4bf16b73ce659d6fb2` | Directly binds the final audit and frozen Phase B final outputs |

The final audit also records `spectrum_level_reference_residual_or_error_file_created` as false. No completed Phase B evaluation artifact is changed by this amendment.

## Frozen identity-only join rule

The future governed renderer must fail closed unless every requirement below passes before any plotting:

1. Authenticate every authority used for the applicable phase against the exact raw-byte SHA-256 in this amendment. Validate every referenced sidecar or prediction lock against its exact frozen entries. Authentication reads bytes only and is not scientific computation.
2. Require the exact schemas and row counts frozen above. No column alias, inferred field, repaired token, fallback schema, or alternate source is permitted.
3. Define the shared composite spectrum identity for each phase as exactly `(spectrum_id, source_row, patient_id)`. Require `spectrum_id` uniqueness, `source_row` uniqueness, and composite-identity uniqueness independently in the manifest and prediction collection.
4. Require fold identity consistency as an additional equality gate for the same composite identity: `manifest.outer_test_fold == prediction.outer_fold`.
5. For Phase B, also require every prediction row's `outer_fold` to equal the fold encoded by its `runtime/outer_fold_XX` source directory, and require the five fold prediction collections to be mutually identity-disjoint.
6. Require an exact one-to-one identity mapping, with no missing manifest row, missing prediction row, duplicate identity, extra prediction row, remapped patient, or fold conflict. Any failure stops before plotting; no row may be dropped, reassigned, imputed, repaired, or substituted.
7. Require exactly 4,341 joined Phase A rows and exactly 4,341 joined Phase B rows. All joined observations must be retained for display; no filtering, smoothing, aggregation, density transformation, hexbinning, or subsampling is authorized.
8. After the identity gates pass, assign x directly from the stored manifest `glucose_mmol_L` token and y directly from the stored prediction `prediction_glucose_mmol_L` token. Numeric parsing for a plotting coordinate is permitted; arithmetic between x and y is not. No residual or other derived column may be formed.
9. The identity join may exist only transiently in memory during a later explicitly authorized rendering run. It must not be written, cached, exported, logged at row level, or published as a joined dataset.
10. Re-authenticate every used governed authority and the future renderer immediately before publication. Any intervening byte change stops publication and produces no figure.

This rule is identity validation and display assembly only. It is not a scientific recalculation.

## Frozen display boundaries for the parity figure

- Exactly two panels are authorized, in Phase A then Phase B order.
- Both panels must use identical x-axis and y-axis limits.
- Within each panel, x and y must use equal scale and a square scientific plotting region.
- The fixed `y = x` identity reference line is permitted.
- All 4,341 observations must be shown in each phase if the authenticated and validated rows can be rendered; the authorized default is small semi-transparent points.
- No fitted line, metric annotation, error annotation, density contour, hexbin aggregation, smoothing, aggregation, or subsampling is authorized.
- Exact numeric axis limits are not frozen by this amendment. Before rendering, a later governed source/protocol step must freeze an explicit deterministic display-limit rule that gives both panels the same x and y limits without creating a new scientific statistic.
- The original protocol's clean, minimal, publication-oriented visual-style boundary remains in force.

## Audited Raman spectral-overview reuse

Reuse is authorized only for these exact existing display artifacts and provenance authorities:

| Governed Raman authority | SHA-256 | Role |
|---|---|---|
| `02_audit/figures/08_representative_raw_spectra_across_patients.svg` | `cd7a38602f93bcf8ca899cb7ae18d57b528f70894720c84a651ca36d620dad62` | Audited vector display artifact authorized for reuse |
| `02_audit/figures/08_representative_raw_spectra_across_patients.png` | `dbe25582b5ca5ca2c967f68841689af136e44867d3338c7795ea4d3389531384` | Audited raster display artifact authorized for reuse |
| `02_audit/raw_qc_figure_manifest.csv` | `b6a82f5d49cdb290b2bd46579d8625ebe1ff3b1a84d6ecf08232a210f4585cf5` | Frozen selection and display provenance for Figure 8 |
| `02_audit/audit_report.md` | `640c8b295018f0b97ba30acc4df61c644d8c6e57e2e54c76a8f0ef3d607f90de` | Audit report recording Figure 8 selection, no preprocessing, and the exact artifact hashes |
| `02_audit/audit_report.sha256` | `b537e5ffe27b837ea7f7d709011c38bc3705b88a14b66ed908e34623a80ba23d` | Directly binds `audit_report.md` |

The frozen wording is:

> Representative raw Raman spectra across patients; raw absolute intensities, no vertical offsets.

The existing manifest's deterministic selection provenance remains unchanged: ten unique rounded positions from sorted patient IDs; per patient, timestamp nearest the median and then smallest `source_row` on ties. Display transformation is `none`.

Authorization is limited to reuse of the authenticated SVG or PNG as already rendered. There is no authorization for glucose-band assignment, biomarker interpretation, biochemical or molecular-band attribution, a new spectrum selection, averaging, normalization, preprocessing, vertical offsets, or any other transformation. Any request to select a different trace or calculate an aggregate requires a separate governed rule and is outside Amendment 01.

## Preserved scientific and computational prohibitions

Neither authorization changes any frozen metric, result, validation regime, interpretation, or inference. In particular, Amendment 01 authorizes none of the following:

- model fitting or refitting;
- preprocessing fitting or application;
- prediction generation or regeneration;
- metric, residual, error, correlation, R2, confidence-interval, hypothesis-test, bootstrap, permutation, or other statistical calculation;
- a fitted regression or trend line;
- a new or recomputed Phase A-minus-Phase B Validation Optimism Gap;
- patient, spectrum, or fold exclusion;
- a joined prediction/reference output;
- raw spectral-array access or metadata access;
- causal, biomarker, glucose-band, or biochemical interpretation.

The Phase A and Phase B scientific labels remain mandatory. The Phase B panel must never be presented as an estimate of unseen-patient generalization.

## Amendment-step operation record and future status

| Operation or status | Frozen value |
|---|---|
| Predicted-vs-Reference figure | AUTHORIZED FOR FUTURE GOVERNED RENDERING |
| Raman spectral overview | AUTHORIZED FOR REUSE |
| Figure rendered in this amendment step | No |
| Joined dataset created | No |
| Model run | No |
| Preprocessing run | No |
| Prediction generated | No |
| Metric or statistic calculated | No |
| Existing governed artifact modified | No |

The canonical sidecar `02_audit/final_publication_figure_table_protocol_amendment_01_hashes.sha256` contains exactly one entry for this amendment, uses lowercase SHA-256, two ASCII spaces, the project-relative forward-slash path, UTF-8 without BOM, LF termination, and excludes itself. No freezer source is invented by this amendment task.

## Machine-readable contract

```text
AMENDMENT_KIND=FINAL_PUBLICATION_FIGURE_TABLE_PROTOCOL_AMENDMENT_01
ORIGINAL_PROTOCOL_SHA256=f2154bbd8dc286cd3a729e5c42bec4362a1963a49125f6fdbea05dcf3b2be8ee
ORIGINAL_PROTOCOL_SIDECAR_SHA256=a2a66a3da81d25135dad17bbe4051ad2d1b5895c9f9cf7dfe46e417f14cf866b
ADDITIONAL_FIGURE_ID=PREDICTED_VS_REFERENCE_PHASE_A_VS_PHASE_B
PREDICTED_VS_REFERENCE_STATUS=AUTHORIZED_FOR_FUTURE_GOVERNED_RENDERING
RAMAN_SPECTRAL_OVERVIEW_STATUS=AUTHORIZED_FOR_REUSE
PHASE_A_REFERENCE_COLUMN=glucose_mmol_L
PHASE_A_PREDICTION_COLUMN=prediction_glucose_mmol_L
PHASE_B_REFERENCE_COLUMN=glucose_mmol_L
PHASE_B_PREDICTION_COLUMN=prediction_glucose_mmol_L
COMPOSITE_IDENTITY=spectrum_id|source_row|patient_id
FOLD_EQUALITY=manifest.outer_test_fold==prediction.outer_fold
PHASE_A_REQUIRED_JOINED_ROWS=4341
PHASE_B_REQUIRED_JOINED_ROWS=4341
PANEL_COUNT=2
IDENTICAL_X_Y_LIMITS_REQUIRED=True
EQUAL_X_Y_SCALE_REQUIRED=True
SQUARE_PLOTTING_REGION_REQUIRED=True
FIXED_IDENTITY_LINE_AUTHORIZED=True
FITTED_LINE_AUTHORIZED=False
SUBSAMPLING_AUTHORIZED=False
JOINED_DATASET_OUTPUT_AUTHORIZED=False
METADATA_ACCESS_AUTHORIZED=False
RAW_SPECTRAL_ARRAY_ACCESS_AUTHORIZED=False
FIGURES_CREATED=0
JOINED_DATASETS_CREATED=0
PREPROCESSING_OPERATIONS=0
MODELS_FITTED=0
PREDICTIONS_GENERATED=0
METRICS_CALCULATED=0
SCIENTIFIC_STATISTICS_CALCULATED=0
EXISTING_GOVERNED_ARTIFACTS_MODIFIED=0
AMENDMENT_OUTPUT=02_audit/final_publication_figure_table_protocol_amendment_01.md
SIDECAR_OUTPUT=02_audit/final_publication_figure_table_protocol_amendment_01_hashes.sha256
SIDECAR_MEMBER_COUNT=1
```
