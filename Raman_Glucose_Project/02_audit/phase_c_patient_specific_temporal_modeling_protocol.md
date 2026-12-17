# Phase C patient-specific temporal modeling and inner-selection protocol

## Protocol status and required label

Status: **FROZEN BEFORE PHASE C MODEL FITTING OR PERFORMANCE EVALUATION**  
Protocol date: 2026-08-18

Every Phase C protocol, execution audit, result, table, and figure must use this statement verbatim:

> Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

This protocol freezes modeling, inner latent-variable selection, future final refitting, and future evaluation rules. This freeze does not fit a model, calculate a prediction, or calculate a performance result.

## Frozen temporal authorities

| Governed authority | SHA-256 |
|---|---|
| `02_audit/original_style_reconstruction_protocol.md` | `a7c883e305c0e6d18a5b52a2d5a66d9413383d484587e0e10113b3b6bac15279` |
| `02_audit/original_style_candidate_split_manifest.csv` | `b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080` |
| `02_audit/original_style_candidate_patient_summary.csv` | `851426111da3df9290adea144a109927427bd3c9246ac1aec138b6c6030d2a71` |

The frozen population is 33 eligible patients. Patients 18 and 29 are ineligible for Phase C. The authority assigns 3,279 spectra to `calibration`, 666 to `validation`, 165 to `unassigned_middle`, and 231 to `ineligible_insufficient_days`.

For an eligible patient, `analysis_day` is sorted numerically. The first 25 observed days are calibration, the final five observed days are independent validation, and intervening observed days are retained as `unassigned_middle` but unused. Every spectrum on an assigned day inherits that day's role. No glucose value, quality flag, depth, or model result affects this assignment.

## Patient-local model scope and leakage boundary

- Fit one independent model for each of the 33 eligible patients.
- Never pool spectra across patients for preprocessing fitting, LV selection, PLSR fitting, refitting, or fallback.
- A patient's final validation spectra and reference values must never contribute to preprocessing fitting, LV selection, model fitting, failure handling, or fallback decisions.
- `unassigned_middle` spectra are not used for training, tuning, validation, fallback, or reporting.
- Spectra from patients 18 and 29 are not used in Phase C.
- The future execution must authorize data by the exact frozen patient/spectrum/source-row/day membership, not by patient count alone.

## Sole preprocessing pipeline

The only authorized pipeline is `PP03_SG15P1_EMSC6_MC`:

1. all 940 raw Raman variables in their frozen order;
2. `scipy.signal.savgol_filter` along the Raman-variable axis with window length 15, polynomial order 1, derivative 0, delta 1.0, and mode `interp`;
3. sixth-order EMSC using a reference derived only from the current training partition; and
4. feature mean-centering using a center vector derived only from the current training partition.

The EMSC reference is the arithmetic mean of Savitzky-Golay-smoothed training spectra. The normalized axis basis and EMSC degree-six numerical contract remain those in the frozen preprocessing configuration and implementation. Held-out calibration spectra and final-validation spectra may be transformed only with the already fitted training reference and center; they cannot update shared state. No SNV, unit-variance scaling, preprocessing selection, cropping, interpolation, denoising, or other preprocessing is authorized.

This is the project's **approximate paper-inspired** pipeline. It must not be described as the source paper's exact EMSC implementation.

Frozen preprocessing authorities:

| Artifact | SHA-256 |
|---|---|
| `02_audit/preprocessing_candidate_registry.csv` | `6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba` |
| `02_audit/preprocessing_config.json` | `51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422` |
| `08_code/raman_preprocessing.py` | `5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0` |

The frozen `raman_preprocessing.py` numerical implementation is protected and must not be edited or monkey-patched. Its present fit authorization is specific to the participant-disjoint Phase A partition sizes, so it cannot directly authorize a one-patient Phase C fit. Before Phase C execution, a separately governed Phase C membership adapter must preserve the pinned PP03 numerical operations exactly, pass explicit numerical-equivalence and leakage tests, and authorize the exact patient-local calibration membership. This protocol freeze does not create that adapter.

## Sole model family and candidates

The sole model family is PLSR using `sklearn.cross_decomposition.PLSRegression`. The eight frozen LV candidates are:

`[2, 4, 6, 8, 10, 12, 15, 20]`

For each candidate, use `copy=True`, `max_iter=500`, `scale=False`, and `tol=1e-6`, with `n_components` equal to the candidate LV count. No model-specific scaler or target scaling is used. These definitions are anchored by `02_audit/model_candidate_registry.csv` (SHA-256 `5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15`) and `08_code/raman_models.py` (SHA-256 `211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb`). Its current Phase A fit guard also requires a separately governed Phase C membership adapter; the frozen file must not be edited or bypassed.

Ridge, SVR, ElasticNet, Dummy mean, and every other model family are prohibited as selection competitors. This is intentionally a paper-inspired PLSR temporal benchmark, not a general model-search benchmark.

## Deterministic calibration-day blocks

For each eligible patient:

1. Select only the 25 frozen `calibration` analysis days.
2. Sort their unique integer `analysis_day` values numerically.
3. Call `numpy.array_split(sorted_25_day_array, 10)` exactly once.
4. Number the returned blocks 1 through 10 in chronological order.
5. Assign every spectrum from a day to that day's one block.

“Contiguous” means contiguous positions in the sorted observed-day sequence; the numeric day values need not be consecutive integers. Under `numpy.array_split`, blocks 1–5 contain three complete days each and blocks 6–10 contain two complete days each.

`phase_c_inner_day_block_manifest.csv` is a 3,279-row held-out-block assignment, not a 10-times-expanded train/validation ledger. In future inner fold `b`, rows with `inner_block == b` are held out and the same patient's rows with every other block number are training rows.

## Calibration-only inner CV and LV selection

For each patient and each of the eight LV candidates, run ten calibration-only folds. For fold `b`:

- fit a fresh PP03 preprocessing state on that patient's nine training blocks only;
- fit a fresh PLSR candidate on the same nine training blocks only;
- transform and predict the held-out complete-day block without updating preprocessing or model state; and
- do not load or access any final-validation or unassigned-middle reference or spectrum.

Across ten folds, every calibration spectrum receives exactly one OOF prediction for each LV candidate. OOF values are pooled across all of that patient's calibration spectra; folds and days are not averaged as equal-weight units.

For each LV candidate, define calibration OOF RMSE as

`sqrt(mean((prediction - reference)^2))`

over all calibration spectra for that patient. This unrounded pooled OOF RMSE is the sole selection metric. Let `r_min` be the smallest unrounded OOF RMSE. The tie set contains candidates satisfying `abs(r_i - r_min) < 1e-12`; a difference exactly equal to `1e-12` is not a tie. Select the smallest LV count in the tie set. Record pooled calibration OOF MAE descriptively, but it must not influence selection.

The exact source-paper implementation of “simultaneous minimization” is unavailable. This deterministic calibration-only CV-RMSE rule is a transparent approximation; no unreported simultaneous-minimization formula is invented.

A candidate is eligible for selection only if all ten folds complete with finite OOF predictions and no governed numerical or convergence failure. There is no validation-informed retry or fallback. If no LV candidate is valid, stop that patient's execution for review before accessing final validation. A final-refit failure also stops evaluation; it does not authorize trying another LV based on validation behavior.

## Future final patient-specific refit

Future execution only:

- refit PP03 once on all and only the patient's frozen calibration spectra;
- fit PLSR once with that patient's selected LV count on the same calibration spectra;
- transform and predict every spectrum from that patient's frozen final five validation days exactly once;
- do not use `unassigned_middle` spectra; and
- do not use another patient's spectra.

Final validation remains sealed until LV selection has been irreversibly frozen for that patient.

## Frozen future Phase C evaluation

This section authorizes definitions for later execution but no calculation during this freeze.

For patient `p`, across all of that patient's frozen final-validation spectra, let residual `e = prediction - reference`. Report:

- `n_validation_spectra_p`;
- selected LV count;
- `MAE_p = mean(abs(e))`;
- `MSE_p = mean(e^2)`;
- `RMSE_p = sqrt(MSE_p)`; and
- `Bias_p = mean(e)`, where positive bias means overprediction.

Across the 33 patients, the headline patient-balanced metrics are:

- `PB-MAE = mean(MAE_p)`;
- `PB-RMSE = sqrt(mean(MSE_p))`, explicitly not mean patient RMSE; and
- `Mean patient bias = mean(Bias_p)`.

Secondary point estimates are pooled spectrum-level MAE and pooled spectrum-level RMSE across all 666 final-validation spectra, with every spectrum weighted equally. They are not headline patient-balanced metrics.

Compute 95% patient-bootstrap intervals only for the three headline patient-balanced metrics. Use one continuing `numpy.random.default_rng(20260804)` stream. For each of exactly 10,000 sequential replicates, call `rng.choice(sorted_patient_ids, size=33, replace=True)` exactly once and use the same 33 patient occurrences for PB-MAE, PB-RMSE, and mean bias. A repeated patient contributes once per occurrence. PB-RMSE is `sqrt(mean(sampled MSE_p))`. Do not discard or redraw a replicate; any invalid or non-finite replicate stops evaluation. Use `numpy.quantile(values, [0.025, 0.975], method="linear")`. Observed point estimates use the original 33 patient records, never a bootstrap mean or median. No spectrum-level bootstrap or pooled-metric interval is authorized.

MARD, R-squared, regression slope/intercept, Consensus Error Grid, ISUP, correlation, glucose-range stratification, and every other unlisted metric are unauthorized unless a later pre-evaluation frozen amendment explicitly adds them.

## Inner-manifest contract

The exact columns and order are:

`patient_id,spectrum_id,source_row,analysis_day,phase_c_role,inner_block`

The manifest must contain exactly 3,279 unique calibration spectra and source rows from the 33 eligible patients. Every patient must have exactly 25 unique calibration days and blocks 1–10. Every patient/day pair must map to exactly one block; block day counts must be `[3,3,3,3,3,2,2,2,2,2]`. The identity set must equal the calibration identity set in the frozen temporal split authority. No validation, `unassigned_middle`, or ineligible spectrum may occur. The manifest contains no glucose, reference, prediction, residual, error, or performance field.

## Freeze provenance and non-execution statement

`08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py` verifies all pinned temporal, preprocessing, and model governance hashes before structural parsing. It reads only structural fields from the temporal CSV authorities, deterministically creates this protocol and the calibration-only inner manifest, and writes `02_audit/phase_c_temporal_protocol_hashes.sha256` with project-relative governed paths. The sidecar excludes itself to avoid a circular hash; its SHA-256 is reported in the terminal.

No Raman array or glucose value is loaded. No preprocessing, model fit, prediction, OOF error, final-validation result, or performance metric is calculated in this freeze.
