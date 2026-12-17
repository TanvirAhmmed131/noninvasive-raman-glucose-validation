# Protocol Part B: Execution Specification

**Status:** FROZEN_AND_APPROVED. No execution authorized.

Part B supplements the approved cohort/provenance protocol. It does not override its exclusions, duplicate handling, source immutability, or interpretation restrictions.

## 1. Objectives and analysis hierarchy

Use these external-study identifiers, avoiding confusion with the existing project’s Phase A/B results:

- **EXT-PD:** primary participant-disjoint, unseen-participant evaluation.
- **EXT-SL:** intentional participant-stratified spectrum-level same-participant leakage stress test.

Mandatory EXT-SL label:

> Intentional participant-stratified spectrum-level same-participant leakage stress test. Not a valid estimate of unseen-participant generalization.

EXT-SL must not be described as ordinary unrestricted random spectrum-level CV.

The main analysis compares the two **evaluation procedures**, including tuning appropriate to each procedure. It must not be interpreted as a causal estimate of patient overlap alone.

Prespecified supporting analyses:

1. Exclusion of participants implicated in cross-participant provenance conflicts.
2. Exact outer-training-spectrum-count matching.

No additional analysis may be added after inspecting performance without a separately approved amendment.

## 2. Cohort and source gates

Retain Part A’s requirements:

- Raw wrist spectra only.
- V17 excluded.
- Comparison-only `V25 ` → `V25` alias.
- Deterministic within-participant deduplication.
- Quarantine of cross-participant conflicting records.
- No serum or processed-spectrum analysis.
- No target-bearing path information in predictors or split logic.

Main-cohort expectations remain **45 participants and 353 retained wrist spectra**.

Authenticate the ZIP against:

`86489c192f4df44171b61c2a94a973da5396e83d0656204a0f43688b1c954535`

Authenticate the frozen Part A and Part B files before execution; their SHA-256 values must be recorded in the execution authority manifest.

Create target-free spectrum identifiers from canonical participant ID, the constant site label `WRIST`, and integer acquisition filename. Do not derive split identifiers from glucose-containing paths.

## 3. Outer split designs

| Property | EXT-PD | EXT-SL |
|---|---|---|
| Outer folds | 5 | 5 |
| Independent repetitions | 5 | 5 |
| Assignment unit | Participant | Retained spectrum within participant |
| Participant overlap | Prohibited | Required in every train/test fold |
| Test coverage | Every participant tested once per repetition | Every retained spectrum tested once per repetition |
| Exact duplicate overlap | Prohibited | Prohibited |

### EXT-PD construction

For each repetition:

1. Start with canonical participant IDs sorted numerically.
2. Apply the prescribed random permutation.
3. Partition the permutation into five consecutive, near-equal groups. Earlier groups receive any remainder.
4. Use each group once as the outer-test participants.
5. Include all retained spectra of the remaining participants in the eligible training pool.

For the main cohort, each fold contains **9 test participants and 36 training participants**.

No glucose stratification, spectrum-count optimization, or outcome-informed fold selection.

**Justification:** equal participant counts align the split with the patient-balanced estimand. Group separation is essential when several observations belong to the same person. [Scikit-learn cross-validation guidance](https://scikit-learn.org/stable/modules/cross_validation.html)

### EXT-SL construction

For each participant and repetition:

1. Sort retained acquisitions by integer filename.
2. Randomly permute them.
3. Partition into five consecutive, near-equal chunks.
4. Independently permute the five fold labels for that participant.
5. Combine corresponding chunks across participants.

Every fold must contain test spectra and remaining training spectra from **every eligible participant**.

This is an **intentional participant-stratified spectrum-level same-participant leakage stress test**, not unrestricted global random splitting. It guarantees the intended same-participant exposure without using glucose.

**Justification:** it produces the specified leakage condition reliably, while keeping individual spectra disjoint.

### Repetition rationale

Five repetitions reduce reliance on one arbitrary partition while keeping nested tuning bounded. Repetitions are not independent cohorts and must not be treated as independent observations for statistical tests.

## 4. Randomness and reproducibility

Use explicitly:

`numpy.random.Generator(numpy.random.PCG64(numpy.random.SeedSequence(...)))`

Master entropy: **20260908**.

Use independent, explicitly keyed streams:

| Operation | SeedSequence input |
|---|---|
| EXT-PD outer permutation | `[20260908, 10, cohort_code, repetition]` |
| EXT-SL spectrum permutation and fold-label permutation | `[20260908, 20, cohort_code, repetition, participant_number]` |
| Inner splits | `[20260908, 30, cohort_code, budget_code, regime_code, repetition, outer_fold, participant_number]` |
| Matched-budget subsampling | `[20260908, 40, regime_code, repetition, outer_fold, participant_number]` |
| Main-analysis bootstrap | `[20260908, 90]` |

Definitions:

- `cohort_code`: main = 0; provenance-exclusion = 1.
- `budget_code`: all eligible training spectra = 0; matched budget = 1.
- `regime_code`: EXT-PD = 0; EXT-SL = 1.
- Repetition and fold numbers are one-based.
- Use `participant_number = 0` for an inner participant permutation.
- For EXT-SL, consume each stream in the stated order: spectrum permutation, then fold-label permutation.

No global RNG, unrecorded randomness, seed search, rerandomization, or rejection-based split balancing.

These are new external-study seeds, not inherited project seeds. The explicit bit generator avoids relying on the implementation selected by a convenience default. [NumPy random-generation documentation](https://numpy.org/doc/stable/reference/random/)

## 5. Inner validation and selection

Use **four inner folds, one inner repetition**, within each outer-training set.

- **EXT-PD:** permute outer-training participants and partition them into four near-equal participant groups.
- **EXT-SL:** partition each participant’s outer-training spectra into four near-equal chunks, with independently permuted fold labels.

All candidates within an outer fold must use identical inner assignments.

Selection procedure:

1. Fit each candidate separately on each inner-training partition.
2. Predict its inner-validation partition.
3. Assemble complete inner out-of-fold predictions.
4. Calculate each participant’s validation MAE across their validation spectra.
5. Select the candidate minimizing the unweighted mean of these participant MAEs.

Do not select using pooled MAE, outer-test performance, or an unweighted average of inner-fold scores.

Candidates within **\(10^{-10}\) mg/dL** of the minimum are tied. Resolve ties by:

1. Preprocessing P0 before P1.
2. Ridge before PLS.
3. Larger Ridge alpha or fewer PLS components.

Refit the selected candidate once on the authorized outer-training set.

Any failed fit, nonfinite result, or PLS convergence warning stops the analysis; do not silently drop candidates or change parameters.

Nested evaluation separates tuning from outer performance assessment. [Nested-CV documentation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html)

## 6. Spectral range and preprocessing

### Fixed spectral range

Retain stored coordinates satisfying:

**200 ≤ Raman shift ≤ 1800 cm⁻¹**, inclusive.

- Preserve the deposited axis and column order.
- No interpolation or resampling.
- Freeze the retained axis and feature count during the authorized preparation stage.
- Do not impose the earlier project’s feature count.

**Justification:** the associated González-Viveros et al. dataset paper, *Quantification of glycated hemoglobin and glucose in vivo using Raman spectroscopy and artificial neural networks*, explicitly used **200–1800 cm⁻¹** in its regression analyses, including wrist spectra. This interval is therefore selected for direct spectral-range alignment with the source study—not because of performance observed in this replication. The paper also investigated another interval; no range search is authorized here. [Associated dataset paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC9708775/)

Matching the interval does not authorize reuse of the paper’s processed data, preprocessing, models, or validation design.

### Two preprocessing candidates

| ID | Operations, in order |
|---|---|
| P0 | Fixed crop → training-fitted feature standardization |
| P1 | Fixed crop → per-spectrum linear detrending → per-spectrum SNV → training-fitted feature standardization |

Exact definitions:

- **Linear detrending:** least-squares subtraction of an intercept and linear term against the actual retained Raman coordinates, separately for each spectrum.
- **SNV:** subtract that spectrum’s mean and divide by its standard deviation using `ddof=1`.
- **Feature standardization:** training-column means and standard deviations using `ddof=0`, equivalent to `StandardScaler(with_mean=True, with_std=True)`.
- Constant training features use the standard scaler’s scale-one behavior; no feature deletion.
- Zero SNV denominator or nonfinite output is a hard failure.

Per-spectrum transformations may use that spectrum’s intensities, but never its reference or another test spectrum. All population-level parameters must be learned from the current training partition only.

No smoothing, derivatives, EMSC, nonlinear baseline fitting, peak selection, outlier removal, or augmentation.

**Justification:** P0 is a minimal processing comparator; P1 tests a simple offset/slope and intensity-normalization alternative. The small candidate set limits tuning opportunities. It does not claim complete fluorescence removal or state-of-the-art optimization.

## 7. Models and hyperparameters

Use the same registry in both regimes and all sensitivities.

| Family | Frozen search |
|---|---|
| Ridge | `alpha ∈ {0.001, 0.01, 0.1, 1, 10, 100, 1000}` |
| PLS regression | `n_components ∈ {1, 2, 4, 6}` |

Exact settings:

- Ridge: `fit_intercept=True`, `solver="svd"`, `positive=False`, `copy_X=True`.
- PLS: `scale=False`, `max_iter=1000`, `tol=1e-6`, `copy=True`.
- Float64 features and one-dimensional glucose targets in **mg/dL**.
- No target normalization, log transformation, prediction clipping, or post-hoc calibration.
- Ordinary spectrum-level fitting; patient balancing applies to selection and reporting, not an undeclared fitting weight.

Both preprocessing candidates are crossed with both model grids. Model family is selected inside inner validation.

**Justification:** Ridge regularizes a correlated, high-dimensional predictor matrix; low-component PLS offers a bounded supervised latent regression alternative. Their inclusion is justified by this dataset’s small participant count and many spectral features—not by previous winning candidates. Explicit scaling avoids PLS applying an additional automatic scaling step. [Ridge documentation](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html), [PLS documentation](https://scikit-learn.org/stable/modules/generated/sklearn.cross_decomposition.PLSRegression.html)

No separate family-specific headline claims or coefficient interpretation are authorized.

## 8. Training-size control

### Main comparison

Use all eligible outer-training spectra.

Both regimes use five-fold evaluation, but **exact training-spectrum counts are not matched**. Record actual training-spectrum and training-participant counts for every fit.

This estimates the contrast between the two practical validation procedures. It must not be called a pure patient-overlap effect.

### Prespecified matched-count sensitivity

On the **main cohort only**, preserve the main outer-test assignments and use exactly **180 training spectra per outer fold**:

- EXT-PD: randomly retain **5 spectra from each of 36 training participants**.
- EXT-SL: randomly retain **4 spectra from each of 45 training participants**.

Sampling uses only the dedicated target-free streams. All eligible test spectra remain unchanged. Unselected training spectra are unused for that fold.

Repeat four-fold inner tuning within these selected training sets. Do not transfer hyperparameters selected using additional training spectra.

If the required per-participant counts are unavailable, fail closed.

This controls outer-training spectrum count, **not** participant count, test composition, or all aspects of inner-training size. Those remaining differences must be disclosed.

## 9. Metrics, aggregation, and publication units

### Canonical analysis units

All modeling, targets, tuning scores, stored predictions, performance calculations, bootstrap calculations, and canonical metric artifacts remain in **mg/dL**, with MSE expressed in **(mg/dL)²**.

Do not convert targets before fitting, predictions before evaluation, or scores before candidate selection.

Let \(e_{pri}=\hat y_{pri}-y_p\), where:

- \(p\) is participant;
- \(r\) is outer repetition;
- \(i\) is a retained spectrum;
- each spectrum receives exactly one outer-test prediction per repetition.

For \(R=5\) repetitions and \(n_p\) retained spectra:

\[
MAE_p=\frac{1}{Rn_p}\sum_{r,i}|e_{pri}|
\]

\[
MSE_p=\frac{1}{Rn_p}\sum_{r,i}e_{pri}^{2},
\quad RMSE_p=\sqrt{MSE_p},
\quad Bias_p=\frac{1}{Rn_p}\sum_{r,i}e_{pri}.
\]

Report:

- **Primary:** \(PB\text{-}MAE=\operatorname{mean}_p(MAE_p)\).
- **Key secondary:** \(PB\text{-}RMSE=\sqrt{\operatorname{mean}_p(MSE_p)}\).
- Descriptive mean patient bias.
- Descriptive pooled MAE and pooled RMSE.

Do not average predictions across repetitions before calculating errors: that would evaluate an ensemble instead of the specified repeated-CV procedure.

Prespecified external contrasts:

\[
D_{MAE}=PB\text{-}MAE_{EXT-PD}-PB\text{-}MAE_{EXT-SL}
\]

\[
D_{RMSE}=PB\text{-}RMSE_{EXT-PD}-PB\text{-}RMSE_{EXT-SL}.
\]

Call these **external evaluation-regime contrasts**, not the original frozen Phase A−Phase B Validation Optimism Gap.

Patient-balanced aggregation is reused because participants—not their numbers of spectra—are the intended reporting units.

No R², correlation, MARD, error grids, pooled mean bias, p-values, or additional performance metrics.

### Pre-authorized publication-only conversion

For subsequent authorized publication and descriptive cross-dataset comparison with the original Raman Glucose study, permit deterministic conversion of already-frozen values to mmol/L.

Freeze the conversion convention as:

\[
c=18.0\ \frac{\mathrm{mg/dL}}{\mathrm{mmol/L}}
\]

\[
v_{\mathrm{mmol/L}}=\frac{v_{\mathrm{mg/dL}}}{18.0}.
\]

The divisor **18.0 is exact as this protocol’s operational reporting convention**. It is the conventional clinical conversion, not a claim of exact molecular-mass equivalence. [ADA/AACC laboratory guidelines, *Diabetes Care* (2023), “Guidelines and Recommendations for Laboratory Analysis in the Diagnosis and Management of Diabetes Mellitus”](https://diabetesjournals.org/care/article/46/10/e151/153425/Guidelines-and-Recommendations-for-Laboratory)

Apply this rule to publication representations of:

- Stored glucose references and predictions.
- Already-calculated MAE, RMSE, bias, and authorized regime contrasts.
- Already-calculated confidence-interval endpoints.

If an already-authorized MSE value is displayed in squared SI units, use:

\[
MSE_{(\mathrm{mmol/L})^2}
=
\frac{MSE_{(\mathrm{mg/dL})^2}}{18.0^2}.
\]

Requirements:

1. Canonical targets, predictions, metrics, and bootstrap artifacts remain unchanged in their original units.
2. Conversion occurs only after the relevant mg/dL artifacts are frozen and authenticated.
3. Convert stored, unrounded values; apply display rounding only afterward.
4. Do not rerun models, evaluation, aggregation, contrasts, or bootstrapping in mmol/L.
5. Every converted publication value must remain linked to its original mg/dL value, original unit, source-file SHA-256, and exact source field or row identifier.
6. Preserve the conversion formula, divisor, converted value, and any display-rounding rule in the publication provenance record.
7. For a converted prediction display, retain the original spectrum identity and mg/dL prediction; do not replace the governed prediction file with converted values.
8. For CI displays, convert the stored lower and upper endpoints directly; do not calculate a new CI.
9. Unit harmonization authorizes descriptive comparison only. It does not authorize new cross-dataset differences, pooled estimates, inferential comparisons, or modification of the original Raman Glucose study’s artifacts.

This conversion permission does not itself authorize figure rendering or additional publication files. Their output contracts and creation remain subject to later explicit authorization.

## 10. Uncertainty procedure

For the main-cohort, full-training analysis only:

- **10,000 participant bootstrap replicates.**
- Draw 45 participants with replacement per replicate.
- Draw from numerically sorted eligible IDs.
- Use one continuing bootstrap RNG stream.
- Use the same participant draws for both regimes and every bootstrapped metric.
- Carry each selected participant’s complete, repetition-aggregated error record.
- Do not resample spectra, folds, or repetitions independently.
- No refitting within the bootstrap.
- No redraws.
- Use linear 2.5% and 97.5% quantiles.

Provide intervals for:

- EXT-PD PB-MAE and PB-RMSE.
- EXT-SL PB-MAE and PB-RMSE.
- \(D_{MAE}\) and \(D_{RMSE}\).

All interval calculations and canonical endpoints remain in mg/dL. Publication-only conversion follows Section 9.

No bootstrap intervals for bias, pooled metrics, or sensitivity analyses.

Mandatory qualification:

> These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established.

Do not use fold-wise standard errors or a t-test over repetitions. Cross-validation errors share fitted training data, so naive independence assumptions are inappropriate. [Bates, Hastie and Tibshirani](https://arxiv.org/abs/2104.00673)

The 10,000-replicate convention is independently justified as a bounded Monte Carlo procedure; the earlier project’s seed and stratification are **not** inherited. Linear quantiles are explicitly specified for reproducibility. [NumPy quantile documentation](https://numpy.org/doc/stable/reference/generated/numpy.quantile.html)

## 11. Provenance-exclusion sensitivity and acquisition dates

### Provenance-exclusion cohort

Exclude these participants entirely, including their wrist measurements:

**V2, V8, V10, V11, V15, V34, V41, V42.**

They are implicated in the known cross-participant duplicate conflicts, even though those conflicts do not involve wrist files.

- V17 remains excluded.
- Expected participant count: **37**.
- Derive and authenticate the exact retained-spectrum manifest during preparation.
- Rebuild both regimes using the prescribed sensitivity-cohort RNG namespace.
- Use five outer folds repeated five times and four-fold inner tuning.
- Participant-disjoint test groups contain 8, 8, 7, 7 and 7 participants.
- Use all eligible training spectra; do not combine this sensitivity with the matched-budget analysis.

Report the same point metrics and regime contrasts descriptively. No sensitivity p-values, additional CIs, or outcome-driven changes to the primary cohort.

### Acquisition date

Use acquisition date **only as provenance metadata**.

Do not use it for:

- Predictors.
- Split balancing or stratification.
- Tuning.
- Exclusion.
- A repeated-day or longitudinal claim.

Record date membership by partition for transparency, without adding a date-based performance analysis.

**Justification:** participants have one recorded date each. Date balancing would introduce a different conditional design without establishing within-person longitudinal information.

## 12. Outputs, integrity, and execution gates

Proposed future output root:

`C:\Users\admin\Desktop\Study\Raman_Glucose_Project\08_external_replication\OSF_V32D4_wrist_replication_v1\`

No directory or file is created now.

### Exact planned output membership

| Stage | Files |
|---|---|
| Preparation | `authority_manifest.json`, `environment_manifest.json`, `source_inventory.csv`, `participant_manifest.csv`, `duplicate_manifest.csv`, `retained_spectra_manifest.csv`, `raman_axis.csv`, `candidate_registry.json`, `preflight.json`, `preparation_lock.sha256` |
| Split freezing | `outer_split_manifest.csv`, `training_budget_manifest.csv`, `inner_split_manifest.csv`, `split_audit.json`, `split_lock.sha256` |
| Fitting and prediction | `inner_selection_scores.csv`, `selected_candidates.csv`, `fit_audit.jsonl`, `outer_predictions_reference_free.csv`, `execution_audit.json`, `prediction_lock.sha256` |
| Evaluation | `patient_metrics.csv`, `headline_metrics.json`, `bootstrap_draws.csv`, `bootstrap_results.csv`, `replication_report.md`, `evaluation_audit.json`, `results_lock.sha256` |

No figures, joined cross-project datasets, deployable final model, or spectral-interpretation outputs.

Publication-only unit conversion does not change this execution-output membership.

### Manifest contracts

- **Source inventory:** archive member path, byte count, SHA-256 and source role. Target-bearing paths remain confined to provenance records.
- **Participant manifest:** original/canonical ID, alias rule, acquisition date, cohort membership and exclusion reason; no glucose/HbA1c values.
- **Duplicate manifest:** exact group identity, members, conflict status, retained representative or quarantine reason.
- **Retained-spectrum manifest:** target-free spectrum ID, participant, site, acquisition integer, source-member hash and cohort eligibility.
- **Split manifests:** cohort, budget, regime, repetition, outer/inner fold, target-free spectrum ID, participant, role and RNG key.
- **Reference-free predictions:** cohort, budget, regime, repetition, outer fold, spectrum ID, participant ID, candidate ID, prediction in mg/dL, preprocessing-state hash, model-state hash and split-lock hash. No reference, error, or performance columns.
- **Fit audit:** exact ordered training/validation identities, parameters, state hashes, convergence status and operation counters.
- **Metric artifacts:** the authorized definitions, canonical units, cohort counts and uncertainty qualifications above.

Exact serialization schemas and state-hash encoding must be embedded in the independently audited implementation before execution; unspecified fields or implicit library defaults must not be accepted.

### Hash and publication rules

- SHA-256 over raw bytes.
- Newly generated text: UTF-8, LF-only.
- Sidecars: lowercase digest, two spaces, project-relative forward-slash path.
- No self-entry or duplicate sidecar member.
- Each lock covers every non-lock artifact in its stage, the preceding stage lock where applicable, and the bound protocol/source/environment authorities.
- Use binary-safe staging writes and publish the stage lock last.
- Reauthenticate inputs and executing source before each stage and immediately before publication.
- Refuse overwrite; never delete or repair existing governed artifacts automatically.
- Store exact Python/package versions and numerical-library/thread configuration. The intended Python310 executable is not, by itself, a complete environment pin.

### Mandatory fail-closed checks

Stop on:

- Authority or source hash mismatch.
- Unexpected cohort, spectrum, axis, mapping or duplicate pattern.
- Any target-bearing field entering split logic or model features.
- Participant overlap in EXT-PD.
- Missing same-participant train/test coverage in EXT-SL.
- Exact duplicate train/test overlap.
- Incomplete or repeated out-of-fold coverage.
- Incorrect matched training budget.
- Preprocessing fitted outside the current training partition.
- Candidate failure, convergence warning or nonfinite values.
- Unauthorized model, metric, cohort, output or operation.
- Unit conversion entering modeling, tuning, canonical prediction storage, or performance calculation.
- Publication conversion using an unapproved factor, rounded source value, or untraceable source.
- Any authority/source change during execution.

Outer-test reference use for performance must occur only after the complete reference-free prediction stage is locked. Reference mapping checks do not authorize test-informed training decisions.

**Execution authorization sequence:** audit the execution source and environment → authorize preparation/splits → authorize fitting/prediction → authorize evaluation. The frozen protocol alone does not authorize a run.

**STOP. PROTOCOL FROZEN; EXECUTION NOT YET AUTHORIZED.**
