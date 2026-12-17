# Phase D Statistical Analysis Protocol

## Protocol status

| Field | Frozen specification |
|---|---|
| Protocol version | 1.0 |
| Protocol date | 2026-08-07 |
| Status | Frozen before examination of locked Phase A prediction performance |
| Analysis population | Full 35-patient participant-disjoint Phase A cohort |
| Primary statistical unit | Patient |
| Primary diagnostic variable | `collection_depth_um` / Critical Depth (CD) |
| CD role | Pre-specified primary diagnostic variable for a non-causal observational association analysis |
| CD exogeneity classification | PARTIALLY PERFORMANCE-INFORMED |
| Primary outcome | Patient-level outer-test MAE in mmol/L |
| Primary statistic and test | Spearman rho with a two-sided patient-level Monte Carlo permutation test |
| Primary permutation count | 100,000 |
| Primary permutation seed | 20260804 |
| Primary alpha | 0.05, two-sided |
| Primary confidence interval | 95% patient-level percentile-bootstrap CI for Spearman rho |
| Bootstrap replicates | 10,000 valid replicates |
| Bootstrap seed | 20260804 |
| Primary multiplicity rule | No adjustment; one frozen primary inferential test |
| Secondary multiplicity rule | Benjamini-Hochberg FDR at q = 0.05 across the three frozen secondary Monte Carlo permutation p-values |

This protocol is a pre-analysis freeze. It was written without calculating patient-level error, examining Phase A outer-test prediction/reference relationships, running a Phase B model, or executing any Phase D statistical test.

## 1. Purpose and inferential boundary

Phase D will evaluate whether recorded Critical Depth is monotonically associated with patient-level prediction error from the already locked participant-disjoint Phase A analysis. The analysis is diagnostic, observational, and non-causal.

CD must not be treated as randomized or exogenous. The completed CD audit classifies its published-study role as **PARTIALLY PERFORMANCE-INFORMED**: the initial exact patient-level allocation rule was not documented, while study-level depth qualification and the source paper's favorable validation subset were informed by predictive-performance evidence.

The full 35-patient Phase A cohort is the primary population. The source paper's 15-patient CD/ISUP-selected validation subset is not the primary population and must not replace it.

## 2. Analysis unit and cohort construction

1. The patient is the primary statistical unit; intended primary `n = 35`.
2. Repeated spectra are not independent observations for the primary CD association analysis.
3. Each patient receives one locked patient-level error value calculated only from spectra for which that patient was held out in the corresponding Phase A outer test fold.
4. Each patient contributes one equally weighted pair, `(patient CD, patient MAE)`, to the primary Spearman analysis. Patients are not weighted by their numbers of spectra.
5. Spectra may contribute to construction of a patient's error summary, but may not be entered as separate observations in the primary association test or bootstrap.
6. No patient may be excluded because of prediction error, CD, ISUP, influence, or membership outside the source paper's favorable subset.
7. A missing or structurally invalid locked prediction is handled under the missing-data and integrity rules below; it must not be converted into a performance-based exclusion.

## 3. Data provenance and leakage restrictions

The later Phase D implementation may derive patient-level errors only from:

- already locked Phase A outer-test predictions;
- the original reference-glucose mapping associated with those prediction rows; and
- frozen patient metadata, including `patient_id`, `collection_depth_um`, and `skin_thickness_um`.

Before outcome calculation, the implementation must verify the governing Phase A prediction lock, row identifiers, patient mapping, and one-to-one prediction/reference alignment. Those checks may verify structure but must not be used to change this protocol.

The implementation is prohibited from:

- using Phase B results to define or revise any Phase D hypothesis;
- using Phase A performance to alter CD thresholds, groups, outcomes, or analysis rules;
- using error values to select or exclude patients;
- recalibrating, refitting, or otherwise changing any predictive model for Phase D;
- fitting a new predictive model with CD or skin thickness as a predictor;
- using the source paper's ISUP threshold to define the primary cohort; or
- modifying any frozen Phase A or Phase B file.

## 4. Metadata readiness and patient-level variable construction

A read-only audit of `01_raw_extracted/metadata.csv` was performed before this protocol was written. It examined only `patient_id`, `collection_depth_um`, and `skin_thickness_um`.

- Metadata rows: 4,341.
- Unique patients: 35.
- Patients with complete, within-patient constant CD: 35.
- Patients with complete, within-patient constant SC thickness: 35.
- Missing CD rows or patients: 0.
- Missing SC-thickness rows or patients: 0.
- Patients with more than one recorded CD: 0.
- Patients with more than one recorded SC thickness: 0.

For later analysis, a patient's CD and SC-thickness value must be obtained by verifying that exactly one unique finite value exists for that patient across metadata rows. If multiple distinct values are found, the implementation must stop for structural review; it must not silently choose a mean, median, mode, first value, or last value.

## 5. Primary diagnostic variable

The primary diagnostic variable is `collection_depth_um`, interpreted as the recorded confocal acquisition setting for Critical Depth.

- Role: pre-specified primary diagnostic variable.
- Classification: **PARTIALLY PERFORMANCE-INFORMED**.
- Scale: continuous recorded depth in um for the primary Spearman analysis.
- Interpretation: observational and non-causal.
- Prohibited use: no patient exclusion, model selection, threshold optimization, or causal claim.

`skin_thickness_um` is a separate secondary/exploratory anatomical variable. It is not a co-primary variable and will not be used to redefine CD.

## 6. Outcome definitions

For patient `i`, let `n_i` be the number of that patient's locked Phase A outer-test prediction rows, `y_ij` the original reference glucose in mmol/L, and `yhat_ij` the corresponding locked prediction. Define the residual as:

`e_ij = yhat_ij - y_ij`

### 6.1 Primary outcome

The single primary outcome is patient-level mean absolute error:

`MAE_i = (1 / n_i) * sum_j |e_ij|`

The unit is mmol/L. This outcome is frozen before any patient-level error is calculated and may not be replaced after results are inspected.

Within a patient, every valid locked outer-test spectrum receives equal weight in MAE, RMSE, and bias. Equal patient weight is then used in the association analysis, regardless of how many spectra contributed to each patient's outcome.

### 6.2 Frozen secondary outcomes

The following are retained only as secondary/exploratory patient-level outcomes:

- Patient-level RMSE: `RMSE_i = sqrt((1 / n_i) * sum_j e_ij^2)` in mmol/L.
- Patient-level bias: `BIAS_i = (1 / n_i) * sum_j e_ij` in mmol/L, where positive values mean predictions exceed references on average.

No spectrum-level outcome will be treated as an independent patient-level observation.

## 7. Primary hypothesis

The single frozen primary hypothesis is two-sided and does not specify a favorable direction.

**H0:** There is no monotonic association between Critical Depth and patient-level outer-test MAE.

**H1:** There is a monotonic association between Critical Depth and patient-level outer-test MAE.

Operationally, the null is assessed as Spearman `rho = 0` versus the two-sided alternative `rho != 0`.

## 8. Primary association statistic and test

1. Calculate Spearman rank correlation between patient-level `collection_depth_um` and patient-level MAE.
2. Report Spearman rho and a two-sided Monte Carlo permutation p-value.
3. Use average ranks for tied CD or MAE values.
4. Preserve the observed CD values and MAE values, but under H0 randomly permute the patient pairing by permuting the complete patient-level MAE vector relative to the fixed complete patient-level CD vector. No spectrum-level permutation is permitted.
5. Use `B = 100000` random patient-level permutations and an independently initialized deterministic generator created by `numpy.random.default_rng(20260804)`.
6. For each permutation, calculate Spearman `rho_perm` with the same average-rank tie handling as the observed `rho_obs`.
7. The exact frozen two-sided extremeness rule is `abs(rho_perm) >= abs(rho_obs)`. Equality counts as at least as extreme.
8. Let `b` be the number of the 100,000 permuted statistics satisfying that rule. Calculate the primary p-value using the conservative plus-one Monte Carlo correction: `p = (b + 1) / (B + 1)`.
9. This is a Monte Carlo permutation p-value, not an exact permutation p-value. The statistic may be calculated with `scipy.stats.spearmanr(...).statistic`, but the function's returned asymptotic p-value must not be used.
10. The Python, SciPy, and NumPy versions must be recorded when Phase D is executed.
11. If either primary variable is constant across the actual complete-case cohort, rho and its permutation p-value are non-estimable; stop for integrity review and report this fact without substituting another test.
12. The primary decision rule is `p < 0.05`, two-sided.
13. Do not substitute Pearson correlation as the primary test.
14. Do not fit a causal regression model.
15. Do not switch test, outcome, direction, permutation rule, or covariate after inspecting results.

The Monte Carlo permutation p-value is the primary hypothesis-test p-value. The bootstrap below supplies the confidence interval and does not replace or redefine that p-value. The permutation and bootstrap procedures each use a separately initialized NumPy generator, even though both primary seeds are 20260804.

## 9. Primary uncertainty: patient-level bootstrap

The 95% confidence interval for primary Spearman rho will use a nonparametric patient-level percentile bootstrap.

Frozen settings:

- Resampling unit: patient pair `(CD_i, MAE_i)`.
- Sampling: sample `n` patient pairs with replacement from the primary complete-case cohort.
- Replicates: 10,000 valid bootstrap replicates.
- Random seed: 20260804.
- Random-number generator: `numpy.random.default_rng(20260804)`, which uses NumPy's PCG64 generator.
- Statistic per replicate: Spearman rho using average ranks for ties.
- Interval method: percentile bootstrap.
- Limits: empirical 2.5th and 97.5th percentiles, using NumPy quantiles with `method="linear"`.

Validation/test spectra must never be resampled independently. Resampling spectra would create pseudo-replication and is prohibited.

If a bootstrap sample produces undefined rho because either resampled variable is constant, that draw will be recorded as invalid and redrawn using the continuing deterministic random-number stream until 10,000 valid rho values are obtained. The attempted, valid, and rejected draw counts must be reported. No result-dependent switch to BCa, studentized, or parametric intervals is permitted.

## 10. Primary significance level and multiplicity

- Primary alpha: 0.05, two-sided.
- The CD-versus-patient-MAE test is the single frozen primary inferential test.
- No multiplicity correction is applied to that single primary test.
- Descriptive summaries and sensitivity diagnostics are not inferential tests and are not included in a false-discovery-rate family.

## 11. Frozen secondary and exploratory analyses

### 11.1 Secondary inferential hypothesis family

Exactly three secondary two-sided Spearman association tests are frozen:

1. `skin_thickness_um` versus patient-level MAE.
2. `collection_depth_um` versus patient-level RMSE.
3. `collection_depth_um` versus patient-level bias.

All three are secondary/exploratory and non-causal. For each estimable test, report rho, nominal two-sided p-value, analysis `n`, and multiplicity-adjusted q-value. They may not be promoted to primary based on their results.

All three secondary tests use the same average-rank tie handling, `B = 100000` random patient-level permutations, two-sided extremeness rule `abs(rho_perm) >= abs(rho_obs)`, and plus-one correction `p = (b + 1) / (B + 1)` frozen for the primary test. For each hypothesis, permute its patient-level outcome vector relative to its fixed patient-level diagnostic-variable vector. These are Monte Carlo permutation p-values, not exact p-values.

The deterministic secondary permutation seeds, frozen before analysis, are:

| Secondary hypothesis | Permutation seed |
|---|---:|
| `skin_thickness_um` versus patient-level MAE | 20260805 |
| `collection_depth_um` versus patient-level RMSE | 20260806 |
| `collection_depth_um` versus patient-level bias | 20260807 |

Each secondary test uses its own independently initialized `numpy.random.default_rng(seed)`. Do not switch a secondary test to an asymptotic, exact, Pearson, or regression-based p-value method after viewing results. A secondary test with a constant variable is non-estimable.

Benjamini-Hochberg FDR correction at `q = 0.05` will be applied only across these three secondary Monte Carlo permutation p-values, with planned family size `m = 3`. Descriptive CD-group summaries, the primary permutation p-value, bootstrap interval limits, and leave-one-patient-out diagnostics are not included in this family. A non-estimable secondary test must be reported and may not be replaced with a new hypothesis or silently removed from the family. For conservative BH bookkeeping, any non-estimable member is placed after all estimable p-values and represented as `p = 1.0` solely for adjustment; its result remains labeled non-estimable and cannot be declared significant.

### 11.2 CD depth-group description

The source-paper depth grouping is reserved only for a descriptive/sensitivity summary:

- 140-200 um, inclusive;
- 240-270 um, inclusive; and
- 280-320 um, inclusive.

These ranges must not be optimized or changed. A CD value falling in a gap or outside the listed ranges will be labeled `UNMAPPED` and reported separately rather than reassigned. No new threshold search and no inferential group-comparison p-value are permitted. The grouped description cannot replace the continuous full-cohort primary Spearman result.

## 12. Sensitivity and influence analyses

The following rules are frozen:

1. The full 35-patient cohort is primary.
2. No exclusion is permitted on the basis of prediction error, CD, ISUP, or apparent influence.
3. The primary analysis must not be restricted to the source paper's 15-patient CD/ISUP-selected validation subset.
4. The source paper's stated optimal collection-depth range of 250-300 um may be identified descriptively, but must not replace or redefine the primary result. Keep this distinct from the source validation-selection criterion of CD within 240-320 um (described in the paper as greater than 240 um) together with ISUP above 0.5; that selection-conditioned criterion may be reported only as provenance and must not define an inferential Phase D subset.
5. Perform a leave-one-patient-out influence analysis once for every patient in the actual primary complete-case cohort: 35 recalculations if the expected full cohort is complete. No patient may be chosen for this diagnostic only after observing an extreme error.
6. Report every leave-one-out rho, its change from full-cohort rho, the minimum and maximum leave-one-out rho, the largest absolute change, and whether any omission reverses the sign of rho.
7. The influence analysis is diagnostic only. It has no hypothesis-test p-value, is excluded from the FDR family, and cannot justify removing a patient from the primary result.

## 13. Missing-data and structural-failure rules

The metadata readiness audit found complete CD and SC thickness for all 35 patients. Nevertheless, the implementation must apply these frozen rules:

- The primary CD analysis uses every patient with one valid CD and one valid locked patient-level MAE.
- Any patient lacking CD or a computable locked MAE must be reported explicitly, including the reason and resulting primary `n`.
- CD will not be imputed.
- Patient-level MAE, RMSE, or bias will not be imputed.
- The secondary SC-thickness analysis uses complete cases for `skin_thickness_um` and patient-level MAE, and its `n` must be reported explicitly.
- Missingness does not authorize a replacement hypothesis, outcome, subgroup, or threshold.
- Duplicate, mismatched, unlocked, or incomplete prediction/reference rows constitute a provenance or structural failure and must stop analysis for review; they must not be silently dropped.

## 14. Interpretation restrictions

All reporting must state that:

- association does not establish causation;
- CD assignment was not demonstrated to be randomized;
- the source-study depth qualification was partly performance-informed;
- skin thickness and other acquisition or anatomical factors may confound the association;
- a significant association would be diagnostic evidence, not proof that changing measurement depth will improve glucose prediction;
- a null association would not prove that measurement depth is irrelevant;
- a full-cohort result is observational and potentially confounded; and
- an analysis conditioned on the source paper's favorable CD/ISUP subset would have additional selection/circularity concerns.

Spearman rho measures monotonic association only. A positive rho means higher CD ranks accompany higher MAE ranks, while a negative rho means higher CD ranks accompany lower MAE ranks. Both directions remain descriptive and non-causal.

No causal language such as "effect," "impact," "improves," or "causes" may be used for the CD-MAE association unless explicitly negated or identified as unsupported.

## 15. Reserved later spectral interpretation

The following analyses are reserved for a separate interpretability stage and will not be executed or mixed into the primary CD hypothesis test:

- overlay of PLS regression coefficients against known glucose-related Raman bands; and
- assessment of coefficient stability across outer folds.

These analyses cannot be used retrospectively to change the Phase D primary hypothesis, outcome, statistic, CD definition, or patient cohort.

## 16. Protocol lock and amendments

The frozen elements are version, date, population, analysis unit, primary hypothesis, primary variable, primary outcome, statistical test, alpha, bootstrap method, bootstrap seed, secondary hypothesis family, multiplicity method, sensitivity rules, missing-data rules, provenance restrictions, and interpretation restrictions.

After this protocol's SHA-256 is calculated, no frozen element may be changed in response to Phase A or Phase D results. Any unavoidable future amendment must be versioned, dated, justified, and documented before the affected result is calculated whenever possible. The original frozen primary result must remain reportable under version 1.0; an amendment cannot silently replace it.

The protocol hash is reported externally after file completion so the file does not contain a self-referential hash.

## Frozen summary

- Primary hypothesis: two-sided monotonic association between CD and patient-level outer-test MAE.
- Primary outcome: patient-level outer-test MAE in mmol/L.
- Primary statistic: Spearman rho with a two-sided patient-level Monte Carlo permutation test; 100,000 permutations; seed 20260804; `abs(rho_perm) >= abs(rho_obs)`; plus-one correction.
- Bootstrap: 10,000 patient-level percentile-bootstrap replicates; 95% CI; seed 20260804; NumPy PCG64.
- Secondary permutation seeds: SC-MAE 20260805; CD-RMSE 20260806; CD-bias 20260807.
- Multiplicity: no adjustment for the single primary permutation test; Benjamini-Hochberg FDR at q = 0.05 only across the three frozen secondary permutation p-values.
- CD classification: **PARTIALLY PERFORMANCE-INFORMED**.
- Interpretation: primary diagnostic, observational, and non-causal.
