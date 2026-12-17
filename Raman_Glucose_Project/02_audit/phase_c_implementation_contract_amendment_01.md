# Phase C Implementation-Contract Amendment 01

## Status and scope

- Amendment identifier: `PHASE_C_IMPLEMENTATION_CONTRACT_AMENDMENT_01`
- Date: 2026-08-18
- Scope: compatibility adapters and compatibility validation for the frozen Phase C patient-specific temporal benchmark only
- Required benchmark label: **Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.**
- This amendment does not authorize Phase C patient modeling, OOF prediction generation, LV selection, final patient refitting, final-validation prediction, or performance calculation.

The following frozen Phase C authorities remain unchanged:

- `02_audit/phase_c_patient_specific_temporal_modeling_protocol.md` — `fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43`
- `02_audit/phase_c_inner_day_block_manifest.csv` — `72bf2182f957d1bd4eb57ada9b45c869b7835d276058e35c820188a5f4733e9a`
- `08_code/29_freeze_phase_c_patient_specific_temporal_protocol.py` — `597fbfc6ce2a07dcd2caf0a948be1bad89fce4b7b378784021ad9fec18110fff`
- `02_audit/phase_c_temporal_protocol_hashes.sha256` — `b23082453e546f14be2b88c4b14d54ccbb9e9322dc319e7688a57df0a666365e`

The frozen Phase A numerical modules remain immutable:

- `08_code/raman_preprocessing.py` — `5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0`
- `08_code/raman_models.py` — `211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb`

## Compatibility problem

The frozen Phase A constructors recognize only `INNER_TRAIN` with inner folds 1–4 and `OUTER_DEVELOPMENT_REFIT`. Their fit methods require exactly 21 and 28 unique training patients, respectively. These guards correctly enforce the participant-disjoint Phase A design, but they reject the valid Phase C design before numerical fitting because Phase C uses one patient per model and ten calibration-day blocks.

The patient-count and four-fold guards are partition-authorization rules, not Savitzky–Golay, EMSC, mean-centering, PLSRegression, or prediction mathematics. They must remain unchanged for Phase A.

## Authorized compatibility change

Separate Phase C adapters may replace only the Phase A-specific stage, fold-count, patient-count, and membership authorization. They must hash-gate the unchanged frozen modules before import and reuse the frozen numerical methods or an exact copied numerical suffix whose equivalence is proven with legally callable Phase A fixtures.

The adapters may not change:

- the Raman axis, feature count, feature order, or raw spectrum values;
- Savitzky–Golay window length 15, polynomial order 1, derivative 0, delta 1.0, mode `interp`, or axis of application;
- the sixth-order EMSC reference, axis basis, solver, coefficient interpretation, correction formula, failure threshold, diagnostics, or operation order;
- feature mean-centering mathematics or training-only fit/apply behavior;
- PLSRegression estimator class, `copy=True`, `max_iter=500`, `scale=False`, `tol=1e-6`, or the selected `n_components` value;
- target scaling, prediction reshaping, state validation, warning policy, or prediction mathematics;
- the Phase C pipeline ID, PLS candidate IDs, LV set, inner blocks, selection rule, or evaluation rule; or
- any frozen Phase A or Phase C file.

Monkey-patching frozen constants, editing a frozen module, faking 21 or 28 patient identities, splitting one fit into pseudo-fits, authorizing by counts alone, or exposing a bypass flag is prohibited.

## Exact Phase C identity and membership contract

The canonical Phase C identity is:

`(spectrum_id, source_row, patient_id, analysis_day)`

All production membership contracts must be immutable, token-sealed, and derived internally from the hash-verified frozen Phase C inner-day manifest plus the hash-verified temporal split authority while materializing structural columns only.

For eligible patient `p` and held-out block `b` in 1–10:

- inner-training authorization is exactly patient `p`'s calibration identities for which `inner_block != b`;
- inner-held-out authorization is exactly patient `p`'s calibration identities for which `inner_block == b`;
- the two sets must be disjoint and their union must equal all of patient `p`'s frozen calibration identities; and
- final-validation, unassigned-middle, ineligible, and every other patient's identities are prohibited from fit state.

For patient `p`'s final-refit contract:

- training authorization is exactly all frozen calibration identities for patient `p`;
- no inner-held-out set exists; and
- patient `p`'s final-validation identities remain reserved and prohibited from fit state.

Every received identity vector must have equal length, contain no duplicate composite identity, and equal the authorized set exactly. Missing, extra, duplicated, remapped, another-patient, validation, middle, and ineligible identities must raise an explicit authorization error before numerical preprocessing, target exposure, scaler construction, estimator fitting, or prediction.

The supplied Raman axis must exactly equal the hash-pinned `raman_axis.npy`. Before preprocessing fit or authorized application, each raw feature row must exactly equal `spectra.npy[source_row]` for the received canonical identity. This prevents a valid identifier from being paired with a substituted spectrum.

## Bound feature application

The production preprocessor must seal transformed features with an immutable binding that includes:

- Phase C fit scope, patient, and held-out block;
- purpose (`TRAINING`, `INNER_HELDOUT`, or `FINAL_VALIDATION`);
- exact canonical-identity hash;
- Phase C-bound preprocessing-state hash; and
- transformed feature-matrix hash.

Training, held-out, and final-validation transforms must use separate exact authorization methods. An unbound generic production transform is not an authorized Phase C route. The model adapter must validate the training feature binding before target exposure or fit and must validate an application binding before prediction.

## Calibration-target boundary

The production model adapter must not accept a free-standing target array. Training targets may enter only through an immutable calibration-target binding issued by a hash-gated loader for the exact authorized training identities.

The loader must skip nonauthorized physical metadata rows before target conversion, then require exact canonical identity equality, finite calibration target values, and no intersection with final-validation identities. The binding must seal scope, patient, block, authorized identity hash, ordered identity-to-value mapping, target-value hash, and source hashes. Reordered, missing, extra, substituted, ungoverned, middle, ineligible, or final-validation targets must be rejected before fit.

Final-validation glucose is unavailable during compatibility validation, preprocessing fitting, LV selection, final refitting, transformation, and prediction. A later separately authorized evaluation may join final-validation references only after Phase C validation predictions have been irreversibly locked.

## Preserved numerical contract

### PP03

Training rows are stable-sorted lexically by `spectrum_id`. The adapter uses the unchanged frozen sequence:

1. convert finite input to a C-order float64 matrix with exactly 940 variables;
2. apply the frozen Savitzky–Golay operation;
3. calculate the training EMSC reference as the float64 arithmetic mean of smoothed training spectra;
4. build the frozen reference-plus-degree-six polynomial design;
5. solve with `numpy.linalg.lstsq(..., rcond=None)` and apply the frozen EMSC correction and failure rules;
6. calculate the float64 feature center from corrected training spectra; and
7. transform application spectra with the frozen reference and subtract the frozen center without changing shared state.

### PLSR

Only `PLS_N02`, `PLS_N04`, `PLS_N06`, `PLS_N08`, `PLS_N10`, `PLS_N12`, `PLS_N15`, and `PLS_N20` are accepted. Training rows and targets are stable-sorted together by `spectrum_id`. No model-specific scaler is used. Estimator construction, warning capture, fitted-state validation, float64 prediction, flattening, finiteness checks, and state-immutability checks remain those of the frozen module.

## Required compatibility evidence

Before a Phase C production execution engine may be created, `08_code/30_validate_phase_c_compatibility.py` must demonstrate:

1. all four Phase C authorities and both frozen Phase A modules match their pinned hashes before and after validation;
2. exactly 33 eligible patients, 3,279 calibration spectra, 666 reserved validation spectra, 330 inner-training contracts, 330 inner-held-out contracts, and 33 final-refit contracts;
3. exact acceptance and rejection behavior for every governed contract, including missing, extra, duplicate, remapped, held-out, validation, middle, ineligible, and another-patient identities;
4. PP03 transformed-training output, held-out transform, EMSC reference, and feature center are numerically equivalent to the frozen implementation on legal Phase A fixtures at both frozen fit stages;
5. all eight PLSR configurations and predictions are numerically equivalent to the frozen implementation on a legal Phase A fixture;
6. the real Phase C target loader is not called and final-validation glucose is never materialized;
7. a synthetic parser canary proves that an unauthorized nonnumeric target token is skipped before conversion; and
8. no Phase C OOF prediction, LV selection, final refit, validation prediction, or performance calculation occurs.

Synthetic numerical fits and predictions used solely to compare two implementations are compatibility probes, not Phase C modeling or performance. They must use synthetic spectra and synthetic targets and be reported separately from the required zero Phase C activity counters.

## Stop boundary

Successful compatibility validation authorizes only later development of a separate Phase C production execution engine. It does not authorize that engine, a patient model, an OOF prediction, an LV choice, a final refit, a validation prediction, or a performance result in this step.
