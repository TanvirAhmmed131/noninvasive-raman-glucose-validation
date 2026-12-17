# Final Publication Figure and Table Protocol

## Status and immutable scope

This is the frozen, governance-only publication figure/table plan for the Raman Glucose Project. It authorizes later read-only rendering from the exact authenticated artifacts listed below. It does not create a figure or table and does not authorize model fitting, preprocessing, prediction, target/reference loading, metadata loading, metric recalculation, a new bootstrap or permutation, a new confidence interval, a p-value, or any other new inference.

The frozen paper concept/title is:

> Subject Leakage and Cross-Patient Generalization in Raman-Based Glucose Estimation: A Leakage-Aware Benchmark and Diagnostic Study.

The core scientific story is that random spectrum-level same-patient validation can make Raman glucose prediction appear substantially better than true unseen-patient validation. The paper is about validation realism, subject leakage, unseen-patient generalization, patient-specific versus patient-disjoint evaluation, descriptive mechanism evidence, and reproducibility/governance. It is not primarily a new model-architecture paper.

## Authenticated publication authorities

Every listed path is relative to the project root. Hashes are SHA-256 over exact raw bytes. A later publication renderer may read only the fields/rows required by the plan and must copy already-frozen values without recalculation.

| Governed authority | SHA-256 | Authorized publication use |
|---|---|---|
| `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv` | `5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48` | Frozen Phase A patient metrics; Table 2 exact stored values only |
| `05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json` | `39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227` | Frozen Phase A headline point estimates and confidence intervals |
| `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv` | `e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc` | Frozen Phase B patient metrics; Table 2 exact stored values only |
| `05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json` | `22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8` | Frozen Phase B headline values and immutable A-minus-B optimism gap |
| `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv` | `e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617` | Frozen 33-patient Phase C patient metrics |
| `05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json` | `7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c` | Frozen Phase C point estimates, cohort, and mandatory label |
| `02_audit/phase_d_statistical_analysis_protocol.md` | `082ddabe013d86de3d5a93d972a6ab75095992ff0c0feb09ad9d9c2a1f2176f3` | Frozen Phase D diagnostic interpretation boundary |
| `06_diagnostics/phase_d/results/phase_d_analysis_results.json` | `a014920b30f42d9d51e30299843f86a8f9c1404a4396a84c591fcbdc7f7abb14` | Frozen Phase D primary observational diagnostic result |
| `06_diagnostics/subject_fingerprint_analysis/subject_fingerprint_summary.json` | `fcd28d52bb9f5cf1183311a2c2f3fd449f7e12202ce9aead9c365998f504ae1f` | Frozen subject-fingerprint descriptive summary |
| `06_diagnostics/subject_fingerprint_analysis/subject_fingerprint_pca_summary.json` | `cefee5936b9aa5299605d2f7cb4a3e88b76db709100161c741a2e4b203d0e00a` | Frozen subject-fingerprint PCA explained-variance summary |
| `06_diagnostics/subject_fingerprint_analysis/subject_fingerprint_pca_coordinates.csv` | `c90d639cc0d51bee4ec01551fe5189bb3eabd0b86e9a8340a04fac3e29bb5bef` | Optional Figure 3 descriptive PCA coordinates |
| `05_modeling/participant_disjoint_nested_cv_phase_a/selected_pls_interpretation/descriptive_analysis/selected_pls_cross_fold_descriptive_summary.json` | `d4ab2d6b435f52a423649b174c9e84b2cafe5475c4d4ef932b1ce6f29a51b78f` | Frozen folds 4/5 PLS coefficient-concordance summary |
| `05_modeling/participant_disjoint_nested_cv_phase_a/selected_pls_interpretation/descriptive_analysis/selected_pls_consensus_importance.csv` | `7df4058c548ad568776aca0279cf68f2101e5fae26497a89adea6528c362b1a6` | Frozen folds 4/5 normalized coefficient-importance values |
| `02_audit/leakage_severity_analysis_protocol.md` | `c033606244721c8af9a4e4393f79787a59ddd60ec03a6d309c9ed4719680f444` | Frozen controlled leakage-severity scientific contract |
| `08_code/45_run_leakage_severity_analysis.py` | `ee84bd808dbf8c47e9ffe784bc6cdfe2048aa98f7bbbd07f084b0b61f345921e` | Authenticated leakage-severity execution source |
| `06_diagnostics/leakage_severity_analysis/leakage_severity_repeat_summary.csv` | `d632f0d155de1392bc446188d716eb5943ed6ae47ba553f13fbceb1ed41df0d0` | Frozen ten-repeat values for Figure 2 and supplementary display |
| `06_diagnostics/leakage_severity_analysis/leakage_severity_across_repeat_summary.csv` | `d62a4608d439438ba79a85dc18ae4add7c673027906b22605b551bb730f39fe2` | Frozen across-repeat values for Figure 2 and Table 3 |
| `06_diagnostics/leakage_severity_analysis/leakage_severity_summary.json` | `53b326f9541f2d8865b301394da46126407931ae0f361178527e74ad72451a98` | Frozen leakage-severity labels, dimensions, and stored summaries |
| `05_modeling/cross_phase_synthesis/common33_descriptive/common33_descriptive_metrics.json` | `22c30bfb3394ea2e08438486ebd110b3ed36819b6a019cdaa5b96abcad787504` | Frozen common-33 descriptive sensitivity supplementary candidate |

The freezer source is `08_code/46_freeze_final_publication_figure_table_protocol.py` with SHA-256 `6b4c5dbdb14b5674b773bb7efaa52350e453f123285488b88d4008908d83ac84` at freeze time. The freezer authenticated 19 publication authorities and parsed 9 governed result JSONs only to require exact stored contract values. Raw spectra, metadata, and target-level data were not accessed.

## Locked primary results and validation-regime labels

### Phase A — true participant-disjoint / unseen-patient evaluation

- Cohort: 35 patients; 4,341 spectra.
- PB-MAE: 3.4515890927376183 mmol/L.
- 95% CI for PB-MAE: [3.1342941877389054, 3.791128818196817].
- PB-RMSE: 4.430578182248001 mmol/L.
- 95% CI for PB-RMSE: [4.000545773352847, 4.860323004764722].
- Frozen mean patient bias: -0.4821647190065892 mmol/L.

Phase A is the valid estimate of unseen-patient performance in this project.

### Phase B

Mandatory label:

> Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

- Cohort: 35 patients; 4,341 spectra.
- PB-MAE: 2.322708839210933 mmol/L.
- PB-RMSE: 3.0410882870698015 mmol/L.
- Frozen mean patient bias: -0.011426415060929661 mmol/L.

The existing frozen Phase A-minus-Phase B Validation Optimism Gap is immutable and must be copied, never recalculated or redefined:

- MAE gap: 1.128880253526685 mmol/L; paired 95% CI [0.8514306094836461, 1.4335569662823646].
- RMSE gap: 1.3894898951781998 mmol/L; paired 95% CI [1.0316225836381392, 1.764106488117472].

### Phase C

Mandatory label:

> Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

- Eligible cohort: 33 patients.
- PB-MAE: 2.5060477729346413 mmol/L.
- PB-RMSE: 3.4286989736043036 mmol/L.
- Frozen mean patient bias: 0.024433608802243233 mmol/L.

Phase C must never be called unseen-patient validation. No A-C or B-C significance test, confidence interval for a difference, or new gap is authorized.

### Phase D — observational diagnostic

- Primary Spearman rho between collection depth and Phase A outer-test patient MAE: -0.010180012799630343.
- Frozen permutation p-value: 0.9548904510954891.
- Frozen bootstrap interval: [-0.39724488528583346, 0.37952082269208265].
- Stored interpretation: no meaningful detected association.

Phase D is observational, diagnostic, and non-causal. Its null result must not be reinterpreted as proof that collection depth is irrelevant.

## Supporting descriptive evidence

### Subject fingerprint

Mandatory label:

> Descriptive subject-fingerprint analysis using day-held-out raw Raman spectra.

- Patient-macro mean within-patient similarity: 0.9978186101766445.
- Patient-macro mean between-patient similarity: 0.9399685772466739.
- Within-minus-between: 0.057850032929970596.
- Patient-macro Top-1 identification accuracy: 0.8371270886249129.
- Pooled Top-1 identification accuracy: 0.8403755868544601.
- Chance: 1/35 = 0.02857142857142857.
- PCA PC1 explained-variance ratio: 0.9221093589024288.
- PCA PC2 explained-variance ratio: 0.056874155013620344.

Allowed wording: “This patient-specific structure provides a plausible mechanism by which same-patient overlap in random spectrum-level validation could contribute to optimistic performance.” This is never causal proof.

### Selected PLS interpretation

Only Phase A outer folds 4 and 5 independently selected PLSR. The frozen descriptive results are signed Pearson coefficient concordance 0.6338074869441259, Spearman absolute coefficient correlation 0.29759545059828213, sign agreement 0.7223404255319149, and Top-k overlap of 0.20 at k=20, 0.22 at k=50, and 0.36 at k=100.

Interpretation is restricted to the fold-specific transformed feature spaces. The results must never be described as five-fold PLS stability, Phase A-wide PLS importance, stable universal biomarkers, or biochemical/glucose-specific Raman-band evidence. Biochemical band labels require a separate literature-source table and a later governed authorization. No latent-component interpretation is authorized here.

### Controlled leakage severity

Mandatory label:

> Repeated controlled patient-overlap leakage-severity analysis using a fixed probe model; supporting descriptive analysis, not a replacement for the frozen Phase A or Phase B evaluations.

Across-repeat mean PB-MAE by severity k=0..7 is: 4.453649637751849, 4.012471656416844, 3.813575272143298, 3.43991729200336, 3.1986759078226834, 2.9282139015568687, 2.6914681649989047, 2.387314637641518 mmol/L.

Across-repeat mean PB-RMSE by severity k=0..7 is: 5.923607691829933, 5.247848333690223, 5.029025544512826, 4.484112744672181, 4.203591425009599, 3.900822915404625, 3.583715661195349, 3.11041876188543 mmol/L.

The frozen k=0 to k=7 reductions are 2.06633500011033 mmol/L for mean PB-MAE (approximately 46.40%) and 2.8131889299445034 mmol/L for mean PB-RMSE (approximately 47.49%). At k=7, 10/10 repeats have lower PB-MAE and 10/10 have lower PB-RMSE than at k=0. Individual adjacent severity steps are not perfectly monotonic.

Allowed wording:

- “Prediction error decreased overall as controlled same-patient identity overlap increased under a fixed probe model.”
- “Repeated patient-level partitions showed that the observed leakage sensitivity was not confined to the original patient split.”

Forbidden interpretations include causal proof, exact Phase B replication, a new or redefined Validation Optimism Gap, an inferential/significance claim, or a universal leakage magnitude.

## Frozen main-figure plan

The exact planned main-figure membership is Figure 1, Figure 2, Figure 3, and Figure 4 only. Figure 4 may later be placed in the Supplement rather than the main manuscript without changing its scientific contract.

### Figure 1 — Validation Design and Main Performance Contrast

Purpose: show the evaluation designs and headline PB-MAE values for Phases A, B, and C.

- Panel A: a simple schematic showing Phase A as participant-disjoint, Phase B as a random spectrum-level same-patient leakage stress test, and Phase C as a patient-specific temporal benchmark.
- Panel B: PB-MAE comparison using exactly Phase A 3.4515890927376183, Phase B 2.322708839210933, and Phase C 2.5060477729346413 mmol/L.
- Phase A and Phase B may show their existing frozen confidence intervals if appropriate.
- The frozen A-B MAE gap 1.128880253526685 mmol/L and paired 95% CI [0.8514306094836461, 1.4335569662823646] may be annotated separately.
- The visual must not imply A-C or B-C significance.

### Figure 2 — Controlled Patient-Overlap Leakage Severity

Purpose: central mechanistic/robustness figure.

- X-axis: same-patient identity overlap fraction 0/7, 1/7, 2/7, 3/7, 4/7, 5/7, 6/7, 7/7, or the corresponding percentages.
- Primary Y-axis/panel: PB-MAE in mmol/L.
- Display ten individual repeat curves as light/thin lines and the exact across-repeat mean curve as a visually stronger line with markers.
- An optional second panel may show PB-RMSE with the same descriptive structure.
- Do not add confidence bands, significance markers, regression/trend lines, or any newly calculated statistic.

### Figure 3 — Patient-Specific Spectral Fingerprint

Purpose: descriptive mechanism evidence.

- Panel A: within-patient versus between-patient raw Raman similarity.
- Panel B: patient-macro Top-1 patient identification of 83.7127% versus chance 2.8571%.
- Optional Panel C: frozen PCA patient-day mean coordinates, descriptive only.
- No causal interpretation is permitted.

### Figure 4 — Selected PLS Coefficient Concordance

Purpose: supporting figure, potentially Supplementary rather than main.

- Use only outer folds 4 and 5.
- Show descriptive coefficient concordance and/or the already-frozen normalized importance.
- Never describe the result as five-fold stability or universal biomarkers.
- Do not add biochemical band labels unless a separate literature-governed step later authorizes them.

## Frozen table plan

The exact planned table membership is Table 1, Table 2, and Table 3 only.

### Table 1 — Evaluation Design Summary

Rows cover Phase A, Phase B, Phase C, and the leakage-severity supporting analysis. Columns describe phase/analysis, split unit, whether patient overlap is allowed, test-patient status, purpose, and valid interpretation.

### Table 2 — Headline Performance

Rows are Phase A, Phase B, and Phase C. Columns are PB-MAE, PB-RMSE, mean patient bias, cohort size, and evaluation interpretation. The frozen A-B optimism gap may appear as a separate row or footnote. No A-C or B-C p-value is permitted.

### Table 3 — Leakage-Severity Descriptive Summary

This table may be Supplementary. Rows are k=0..7. Columns are overlap fraction, mean PB-MAE, SD PB-MAE, minimum/maximum PB-MAE, mean PB-RMSE, SD PB-RMSE, minimum/maximum PB-RMSE, mean delta PB-MAE versus k0, and mean delta PB-RMSE versus k0. No inferential column is permitted.

## Supplementary candidates

The frozen candidates are:

1. Phase D depth diagnostic figure/table.
2. Detailed selected PLS coefficient table.
3. Common-33 descriptive sensitivity.
4. Full leakage-severity 10-repeat values.
5. Subject-fingerprint PCA.
6. Governance/reproducibility hashes and protocols.

This list does not force every candidate into the main manuscript or Supplement.

## Visual-style boundary for later rendering

Future figures must be clean, minimal, publication-oriented, and readable in grayscale where feasible; use consistent fonts and sizing; avoid decorative 3D and unnecessary color; prefer vector PDF/SVG, with PNG permitted for review; and contain no AI-generated decorative artwork. Exact colors are not frozen by this protocol.

## Interpretation and implementation restrictions

- Manuscript language must remain within the support of the frozen results and validation regimes.
- The publication stage is read-only synthesis/rendering from the listed authorities. It must not read raw spectra, metadata, original prediction files, or target/reference values.
- Exact stored metrics and intervals may be transcribed or plotted, but they must not be recomputed, reaggregated, transformed into new statistics, or used to derive new inferential claims.
- The frozen Phase A-minus-Phase B gap is the only authorized cross-regime inferential difference and must remain verbatim.
- No A-C or B-C difference, confidence interval, p-value, bootstrap, permutation, regression, correlation, R2, MARD, Bland-Altman, error-grid, pooled common-33 metric, pooled mean bias, new optimism gap, or other additional statistic may be calculated.
- Phase D remains observational/non-causal; subject fingerprint and leakage severity remain descriptive supporting analyses; PLS interpretation remains limited to folds 4/5 transformed feature spaces.
- This protocol does not authorize manuscript conclusions beyond these boundaries.

## Freezer and publication governance

Script 46 is inert unless `--freeze` is explicitly supplied. A freeze refuses overwrite, writes deterministic UTF-8 LF, uses binary-safe exclusive staging, re-authenticates all inputs and Script 46 immediately before publication, publishes the protocol first, publishes the sidecar last, and removes on failure only staging/publication artifacts proven to be owned by that invocation.

The sidecar contains exactly `02_audit/final_publication_figure_table_protocol.md` and `08_code/46_freeze_final_publication_figure_table_protocol.py` and excludes itself.

## Machine-readable contract

```text
PROTOCOL_KIND=FINAL_PUBLICATION_FIGURE_TABLE_PLAN
PAPER_TITLE=Subject Leakage and Cross-Patient Generalization in Raman-Based Glucose Estimation: A Leakage-Aware Benchmark and Diagnostic Study.
MAIN_FIGURE_IDS=FIGURE_1,FIGURE_2,FIGURE_3,FIGURE_4
MAIN_TABLE_IDS=TABLE_1,TABLE_2,TABLE_3
SUPPLEMENTARY_CANDIDATE_COUNT=6
AUTHORITY_COUNT=19
RAW_SPECTRAL_VALUES_READ=0
METADATA_FILES_READ=0
TARGET_VALUES_ACCESSED=0
PREPROCESSING_OPERATIONS=0
MODELS_FITTED=0
PREDICTIONS_GENERATED=0
METRICS_RECALCULATED=0
BOOTSTRAP_CALCULATIONS=0
PERMUTATION_CALCULATIONS=0
INFERENTIAL_STATISTICS_CALCULATED=0
FIGURES_CREATED=0
TABLES_CREATED=0
PROTOCOL_OUTPUT=02_audit/final_publication_figure_table_protocol.md
SIDECAR_OUTPUT=02_audit/final_publication_figure_table_protocol_hashes.sha256
PUBLICATION_ORDER=PROTOCOL_FIRST,SIDECAR_LAST
```
