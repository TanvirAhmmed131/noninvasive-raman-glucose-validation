# Phase B Implementation-Contract Amendment 01

## Status and scope

- Amendment identifier: `PHASE_B_IMPLEMENTATION_CONTRACT_AMENDMENT_01`
- Date: 2026-08-10
- Scope: compatibility validation for the intentional Phase B random spectrum-level subject-leakage stress test only
- Required Phase B label: **Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.**
- This amendment does not authorize a Phase B outer-fold run, prediction-performance calculation, Validation Optimism Gap calculation, or any change to the Phase B execution engine.

The frozen Phase A modules `08_code/raman_preprocessing.py` and `08_code/raman_models.py` remain immutable. Their original patient-count guards are valid for the participant-disjoint Phase A design and remain authoritative for Phase A.

## Compatibility problem

The frozen Phase A preprocessing and model implementations require exactly 21 unique patients for `INNER_TRAIN` and exactly 28 unique patients for `OUTER_DEVELOPMENT_REFIT`. They also reject a fit containing all 35 patients. These are Phase A partition-validation guards, not parts of the numerical preprocessing or regression definitions.

Phase B intentionally splits individual spectra while using `patient_id` only for stratification. Consequently, every frozen Phase B inner-training partition and every frozen Phase B outer-development partition contains all 35 patients by design. Applying the Phase A patient-count guards to those valid Phase B partitions produces `PHASE_B_IMPLEMENTATION_CONTRACT_INCOMPATIBLE` even though the authorized spectrum sets exclude the current validation or outer-test spectra.

## Authorized compatibility change

Separate, Phase B-specific compatibility adapters may replace only the Phase A-specific partition-membership validation. The adapters must reuse the frozen numerical implementation wherever technically possible and must remain pinned to the unchanged Phase A module hashes.

The compatibility code may not change:

- Savitzky–Golay window length, polynomial order, derivative, delta, mode, axis, or operation order;
- the SNV formula, `ddof`, or failure threshold;
- the EMSC reference construction, polynomial basis, solver, correction formula, diagnostics, or failure threshold;
- feature mean-centering or any shared-state fit/apply rule;
- model families, estimators, model hyperparameters, or model-specific scaling;
- target handling, target scaling, convergence-warning policy, or numerical-failure policy;
- preprocessing pipeline IDs, model configuration IDs, joint candidate IDs, or the 129-candidate registry;
- candidate ranking, ranking hierarchy, lexical tie-break, or the `1e-12` tie tolerance.

No monkey-patching of a frozen module, modification of its constants, fake patient identifiers, chunked pseudo-fits, patient-count-only authorization, or bypass flag is permitted.

## Frozen Phase B membership contract

Fit authorization is based on the exact stable identity tuple:

`(spectrum_id, source_row, patient_id)`

The authorized set must be derived internally from the hash-verified frozen Phase B manifests while reading only structural identifier and fold columns. Patient count is a diagnostic consequence of the split, never the authorization rule.

For `INNER_TRAIN` at outer fold `k` and inner fold `j`, the authorized set is exactly the rows in the frozen inner manifest for which:

`outer_fold == k and inner_validation_fold != j`

The current inner-validation rows and all current outer-test rows are prohibited from the fit.

For `OUTER_DEVELOPMENT_REFIT` at outer fold `k`, the authorized set is exactly the rows in the frozen outer manifest for which:

`outer_test_fold != k`

The current outer-test rows are prohibited from the fit.

Before any numerical preprocessing fit, model fit, or use of training targets, the adapter must require exact set equality between the received identity tuples and the authorized set. Any duplicate, missing, extra, remapped, or otherwise unauthorized spectrum must cause an explicit STOP. A correct spectrum count or patient count cannot compensate for an identity mismatch.

For preprocessing fit, the Raman axis must exactly match the hash-pinned `raman_axis.npy`, and each received raw feature row must exactly match the hash-pinned `spectra.npy` row named by its authorized `source_row`; authorized identifiers may not be paired with substituted feature rows. The fitted preprocessor must seal the resulting transformed training-feature identity, and the model adapter must require that binding before fitting. These provenance checks do not alter the preprocessing or model mathematics.

The original full-dataset prohibition remains: all 4,341 spectra may never enter a fit state. Outer-test spectra must never contribute to preprocessing state, scaler state, estimator state, or model selection.

## Target boundary

Development reference glucose may be loaded only for the exact hash-verified development spectrum set of the current outer fold. Authorization must be spectrum-identity based, not patient based, because the same patients intentionally appear on both sides of the Phase B split.

The production model adapter must not accept a free-standing target array. It may receive training targets only through an immutable binding issued by the hash-gated development-target loader. That binding must seal the fit stage, fold, exact authorized composite-identity hash, identity-to-value mapping, target-value hash, and source hashes. The adapter must validate the binding before target conversion or model fitting; reordered, substituted, missing, extra, ungoverned, or outer-test targets must cause STOP.

Outer-test reference glucose remains unavailable during preprocessing, model fitting, inner selection, outer refit, outer-test transformation, prediction generation, and prediction locking. A later, separately authorized locked-prediction evaluation may join outer-test references only after prediction locking. Prediction locking must not require outer-test reference glucose.

## Required compatibility evidence

Before any Phase B execution-engine update, a separately numbered compatibility validator must demonstrate:

1. numerical equivalence with the legally callable frozen Phase A implementation for all four preprocessing pipelines;
2. equivalent configuration, scaling, fit, prediction, warning, and failure behavior for all 33 frozen model configurations;
3. exact acceptance of all 20 frozen inner-training sets and all five frozen outer-development sets;
4. rejection of missing, extra, remapped, inner-validation, and outer-test spectra;
5. resistance to fake-patient and patient-count-only bypass attempts;
6. preservation of the development-only target boundary without materializing real outer-test glucose;
7. unchanged hashes for both frozen Phase A modules and all frozen Phase B split artifacts; and
8. no Phase B performance calculation, Validation Optimism Gap calculation, model selection, or benchmark execution.

The pre-existing failed Phase B execution preflight is retained unchanged as the audit record that motivated this amendment.
