# Subject-Fingerprint Analysis in Raman Spectra Protocol

Status: frozen prospectively before any fingerprint calculation

## 1. Purpose and scientific boundary

This protocol governs a descriptive subject-fingerprint analysis using day-held-out raw Raman spectra. Its purpose is to determine whether the measured spectra contain reproducible patient-specific spectral structure across different observed days.

This is supporting mechanistic evidence for the existing subject-leakage study. It is not a causal analysis of any validation-performance difference.

Allowed later wording:

"Patient-specific spectral structure provides a plausible mechanism by which same-patient train/test overlap could contribute to optimistic random-spectrum validation."

Forbidden wording:

"Patient fingerprinting proves that leakage caused the Phase B advantage."

## 2. Frozen authorities and access limits

| Authority | Raw-byte SHA-256 | Freeze-stage access |
|---|---|---|
| `02_audit/participant_disjoint_outer_fold_manifest.csv` | `6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f` | Identity/day prefix fields only |
| `01_raw_extracted/spectra.npy` | `eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d` | Raw-byte authentication only; values not loaded |
| `01_raw_extracted/raman_axis.npy` | `883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c` | Raw-byte authentication only; values not loaded |
| `08_code/42_freeze_subject_fingerprint_protocol.py` | `b137bbbc43a414d0b82ab1c894271c1a4800bbab1a728d13109caef391b9139b` | Freezer source |

The manifest projection reads only `spectrum_id`, `source_row`, `patient_id`, and `analysis_day`. Every trailing manifest field is opaque and is neither decoded nor parsed. The freezer does not open target-bearing metadata, predictions, or any Phase A, B, C, or D result artifact.

Expected dimensions are exactly 4,341 spectra, 35 patients, and 940 Raman variables.

`analysis_day = 0` is retained as an observed governed day label. Its protocol/calendar meaning is unresolved, and no calendar meaning is inferred from the numeric analysis_day value.

## 3. Frozen eligibility inventory

- Exact patient cohort: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35
- Total spectra: 4341
- Total patient-day units: 1065
- Minimum distinct observed-day count across patients: 6
- Maximum distinct observed-day count across patients: 34
- Median distinct observed-day count across patients: 31

| patient_id | spectrum_count | distinct_analysis_day_count |
|---:|---:|---:|
| 1 | 121 | 31 |
| 2 | 236 | 31 |
| 3 | 120 | 31 |
| 4 | 126 | 32 |
| 5 | 117 | 31 |
| 6 | 115 | 30 |
| 7 | 121 | 31 |
| 8 | 122 | 31 |
| 9 | 114 | 30 |
| 10 | 121 | 31 |
| 11 | 120 | 30 |
| 12 | 122 | 33 |
| 13 | 108 | 31 |
| 14 | 122 | 31 |
| 15 | 121 | 31 |
| 16 | 221 | 31 |
| 17 | 118 | 31 |
| 18 | 220 | 29 |
| 19 | 116 | 31 |
| 20 | 123 | 33 |
| 21 | 122 | 34 |
| 22 | 115 | 31 |
| 23 | 126 | 32 |
| 24 | 118 | 31 |
| 25 | 123 | 32 |
| 26 | 120 | 30 |
| 27 | 114 | 30 |
| 28 | 78 | 30 |
| 29 | 11 | 6 |
| 30 | 118 | 30 |
| 31 | 119 | 31 |
| 32 | 114 | 33 |
| 33 | 119 | 32 |
| 34 | 121 | 31 |
| 35 | 119 | 32 |

Every patient has at least two distinct observed analysis-day values. These are structural inventory quantities only; no spectral similarity or fingerprint result was calculated during protocol freezing.

## 4. Primary representation

The primary representation is the RAW Raman spectrum with exactly 940 variables. No Savitzky-Golay operation, SNV, EMSC, mean-centering preprocessing, normalization, smoothing, baseline correction, feature selection, or dimensionality reduction is allowed before similarity calculations.

The purpose is to test whether patient-specific information exists in the measured spectra themselves, not whether it can be created by preprocessing.

## 5. Patient-day evaluation unit

The fundamental evaluation unit is PATIENT-DAY, not an individual spectrum. For patient p and observed day d:

DayMean(p,d) = the feature-by-feature arithmetic mean of all raw spectra belonging to patient p on day d across the 940 Raman variables.

Each observed patient-day contributes exactly one day-level test object. Replicate-rich patients or days therefore do not dominate the evaluation.

## 6. Leave-one-day-out patient templates

For patient p and held-out day d, OwnTemplate(p,-d) is the feature-by-feature arithmetic mean of all raw spectra from patient p after excluding every spectrum from day d.

For each q not equal to p, OtherTemplate(q) is the feature-by-feature arithmetic mean of all raw spectra from patient q across every observed day available for q.

The held-out day contributes nothing to its own template. Impostor templates may use their complete available records. This is intentionally conservative because each impostor may use its complete record while the true patient's template excludes the held-out day. No glucose value enters any template.

## 7. Primary similarity

Similarity is Pearson product-moment correlation between two 940-variable spectral vectors, implemented directly as:

sum((x-mean(x))*(y-mean(y))) / sqrt(sum((x-mean(x))^2)*sum((y-mean(y))^2))

No scipy.stats.pearsonr call and no p-value are authorized. Every numerator, denominator, and correlation must be finite. A zero or non-finite denominator is an immediate fail-closed STOP.

For each held-out patient-day, calculate exactly:

1. `within_patient_similarity`: correlation of DayMean(p,d) with OwnTemplate(p,-d).
2. `mean_between_patient_similarity`: arithmetic mean of the 34 correlations of DayMean(p,d) with OtherTemplate(q), for every q not equal to p.
3. `within_minus_between_similarity`: within_patient_similarity minus mean_between_patient_similarity.

## 8. Day-disjoint patient identification

For each held-out patient-day, compare DayMean(p,d) with exactly 35 candidate templates. Candidate p uses OwnTemplate(p,-d); every other candidate q uses OtherTemplate(q).

The predicted patient ID is the candidate with the highest Pearson correlation. Sort by higher correlation first and, for an exact tie, lower numeric patient_id first.

Set identification_correct to true exactly when predicted_patient_id equals the true patient_id; otherwise set it to false.

For each patient, accuracy_p equals correct held-out days divided by all held-out days for that patient. The primary identification metric is the arithmetic mean of accuracy_p across exactly 35 patients.

Pooled patient-day top-1 accuracy is secondary descriptive information and equals the total number of correctly identified held-out patient-days divided by the total number of held-out patient-days. Random-chance top-1 accuracy is the fixed reference 1/35 = 0.02857142857142857.

No binomial test, permutation test, confidence interval, or hypothesis test is authorized.

## 9. Frozen subject-fingerprint outcomes

Primary outcomes are exactly:

1. `patient_macro_mean_within_patient_similarity`: calculate each patient's mean within-patient similarity across held-out days, then average the 35 patient means.
2. `patient_macro_mean_between_patient_similarity`: calculate each patient's mean between-patient similarity across held-out days, then average the 35 patient means.
3. `patient_macro_mean_within_minus_between_similarity`: calculate each patient's mean within-minus-between value across held-out days, then average the 35 patient means.
4. `patient_macro_top1_identification_accuracy`: arithmetic mean of the 35 patient-specific held-out-day top-1 accuracies.

The sole secondary descriptive outcome is `pooled_patient_day_top1_accuracy`. The sole random reference is `random_chance_top1_accuracy = 1/35`.

No inferential statistic is authorized.

## 10. PCA supporting visualization

PCA is authorized only as descriptive visualization. The input matrix has one row per Patient-Day Mean spectrum. Order rows by ascending patient_id and then ascending analysis_day, and preserve the governed Raman-axis column order. Globally mean-center each of the 940 Raman variables across patient-day rows, apply no variance scaling or normalization, and compute deterministic PCA using SVD without target information.

Use the thin decomposition X_centered = U diag(S) Vt with singular values in descending order. PC k scores equal U[:,k-1] * S[k-1]. An exact singular-value tie affecting PC1 or PC2 is a fail-closed STOP.

For each of PC1 and PC2, find the loading position with the largest absolute magnitude, breaking an exact tie by lower axis_index. Orient the component so that this pivot loading is positive, flipping its scores and loading together.

PC k explained variance ratio equals S[k-1]^2 divided by the sum of squared singular values across all returned components. The denominator and every authorized PCA value must be finite and the denominator strictly positive.

Only PC1 scores, PC2 scores, PC1 explained variance ratio, and PC2 explained variance ratio are authorized.

PCA may not choose features, tune a model, calculate glucose prediction, define clusters automatically, or support a claim of statistically significant patient separation.

## 11. Prohibited analysis

The later analysis may not access a glucose target, generate a glucose prediction, recalculate Phase A/B/C/D metrics, fit a supervised glucose model, or use any machine-learning patient classifier. Patient identification is permitted only through the frozen template-correlation procedure.

SVM, Random Forest, neural networks, LDA, QDA, kNN classification, UMAP, t-SNE, clustering, feature selection, VIP, SHAP, permutation importance, biochemical band assignment, peak detection, and Raman band labeling are prohibited.

P-values, confidence intervals, bootstrap, permutation tests, and hypothesis tests are prohibited. Patient identification uses only the frozen template-correlation procedure.

## 12. Interpretation boundary

Mandatory analysis label:

"Descriptive subject-fingerprint analysis using day-held-out raw Raman spectra."

Allowed conclusion if supported:

"Raw Raman spectra retain patient-specific structure across observed days."

Allowed connection to the leakage study:

"This patient-specific structure provides a plausible mechanism by which same-patient overlap in random spectrum-level validation could contribute to optimistic performance."

The results cannot establish causal proof of the Phase A/B gap, a universal Raman patient biomarker, a disease mechanism, a glucose-specific Raman signature, external generalizability, or clinical identification capability.

## 13. Future numerical-analysis output contract

A separately audited later implementation may create only:

1. `subject_fingerprint_patient_day_results.csv`

Exact schema: `patient_id,analysis_day,n_spectra,within_patient_similarity,mean_between_patient_similarity,within_minus_between_similarity,predicted_patient_id,identification_correct`

2. `subject_fingerprint_patient_summary.csv`

Exact schema: `patient_id,n_observed_days,mean_within_patient_similarity,mean_between_patient_similarity,mean_within_minus_between_similarity,top1_identification_accuracy`

3. `subject_fingerprint_summary.json`

It must contain only:

- `status`
- `representation = RAW`
- `number_of_patients`
- `number_of_patient_days`
- `patient_macro_mean_within_patient_similarity`
- `patient_macro_mean_between_patient_similarity`
- `patient_macro_mean_within_minus_between_similarity`
- `patient_macro_top1_identification_accuracy`
- `pooled_patient_day_top1_accuracy`
- `random_chance_top1_accuracy`
- `descriptive_only = true`
- `inferential = false`
- `causal_mechanism_proven = false`

4. `subject_fingerprint_pca_coordinates.csv`

Exact schema: `patient_id,analysis_day,n_spectra,PC1,PC2`

5. `subject_fingerprint_pca_summary.json`

It must contain only:

- `PC1_explained_variance_ratio`
- `PC2_explained_variance_ratio`
- `pca_descriptive_only = true`

6. `subject_fingerprint_analysis_hashes.sha256`

No numerical-analysis figure is authorized. Publication figures require a later separately governed step.

## 14. Protocol-freezer output governance

Script 42 creates only `02_audit/subject_fingerprint_analysis_protocol.md` and `02_audit/subject_fingerprint_analysis_protocol_hashes.sha256`, refuses overwrite, uses deterministic UTF-8 LF serialization and binary-safe exclusive staging, publishes the protocol first, and publishes its sidecar last.

The sidecar contains exactly the protocol and Script 42. It excludes itself. Immediately before publication, every pinned input and Script 42 are re-hashed; any change stops publication.

## 15. Protocol-freezer activity declaration

- Manifest identity/day rows parsed: 4341
- Structural inventories completed: 1
- Spectra array values loaded: 0
- Raman axis values loaded: 0
- Spectral statistics calculated: 0
- Fingerprint results calculated: 0
- Target values accessed: 0
- Models fitted: 0
- Phase result artifacts accessed: 0

## 16. Machine-readable contract

```text
ANALYSIS_NAME=Subject-Fingerprint Analysis in Raman Spectra
ANALYSIS_LABEL=Descriptive subject-fingerprint analysis using day-held-out raw Raman spectra.
REPRESENTATION=RAW
SPECTRUM_COUNT=4341
PATIENT_COUNT=35
RAMAN_VARIABLE_COUNT=940
UNIT=PATIENT_DAY
DAY_MEAN=MEAN_ALL_RAW_SPECTRA_FOR_PATIENT_DAY
OWN_TEMPLATE=MEAN_ALL_RAW_PATIENT_SPECTRA_EXCLUDING_HELD_OUT_DAY
OTHER_TEMPLATE=MEAN_ALL_RAW_PATIENT_SPECTRA_ALL_DAYS
SIMILARITY=PEARSON_PRODUCT_MOMENT_DIRECT_FORMULA
IDENTIFICATION=TEMPLATE_CORRELATION_TOP1
TIE_RULE=HIGHER_CORRELATION_THEN_LOWER_PATIENT_ID
IDENTIFICATION_CORRECT=PREDICTED_PATIENT_ID_EQUALS_TRUE_PATIENT_ID
PRIMARY_IDENTIFICATION=PATIENT_MACRO_TOP1_ACCURACY
SECONDARY_IDENTIFICATION=POOLED_PATIENT_DAY_TOP1_ACCURACY
POOLED_TOP1=TOTAL_CORRECT_PATIENT_DAYS_DIV_TOTAL_PATIENT_DAYS
RANDOM_CHANCE_TOP1=0.02857142857142857
PCA_INPUT=PATIENT_DAY_MEANS
PCA_ROW_ORDER=PATIENT_ID_ASC_THEN_ANALYSIS_DAY_ASC
PCA_CENTERING=GLOBAL_FEATURE_MEAN_CENTER_ONLY
PCA_SCALING=NONE
PCA_METHOD=DETERMINISTIC_SVD
PCA_COMPONENT_ORDER=SINGULAR_VALUE_DESC
PCA_TIE_POLICY=STOP_IF_EXACT_TIE_AFFECTS_PC1_OR_PC2
PCA_SIGN=PIVOT_MAX_ABS_LOADING_LOWER_AXIS_TIE_PIVOT_POSITIVE
PCA_EVR=SINGULAR_VALUE_SQUARED_DIV_SUM_ALL_SINGULAR_VALUES_SQUARED
PCA_OUTPUTS=PC1_PC2_AND_EXPLAINED_VARIANCE_RATIOS
DESCRIPTIVE_ONLY=true
INFERENTIAL=false
CAUSAL_MECHANISM_PROVEN=false
TOTAL_PATIENT_DAYS=1065
MIN_DISTINCT_DAYS=6
MAX_DISTINCT_DAYS=34
MEDIAN_DISTINCT_DAYS=31
MANIFEST_SHA256=6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f
SPECTRA_SHA256=eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d
RAMAN_AXIS_SHA256=883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c
SCRIPT_42_SHA256=b137bbbc43a414d0b82ab1c894271c1a4800bbab1a728d13109caef391b9139b
SPECTRAL_STATISTICS_DURING_FREEZE=0
FINGERPRINT_RESULTS_DURING_FREEZE=0
TARGET_ACCESS_DURING_FREEZE=0
MODELS_FITTED_DURING_FREEZE=0
```
