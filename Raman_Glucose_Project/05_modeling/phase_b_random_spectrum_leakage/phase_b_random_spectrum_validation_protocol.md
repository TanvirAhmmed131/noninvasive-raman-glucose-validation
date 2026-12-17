# Phase B Random Spectrum-Level Validation Protocol

Protocol version: 1.0  
Protocol date: 2026-08-07  
Outer seed: 20260804

> Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

## Scientific purpose

Phase B is a deliberate subject-leakage stress test. It measures how validation can appear more favorable when repeated spectra from the same patient are allowed in both fitting and evaluation partitions. It is not an estimate of performance for a completely unseen patient. A later, separately authorized step may compare locked Phase B results with locked participant-disjoint Phase A through a Validation Optimism Gap.

## Dataset and inclusion

All 4,341 spectra from all 35 patients are included. The split unit is `spectrum_id`. Source order and the `spectrum_id`, `source_row`, `patient_id`, and `glucose_mmol_L` mapping are preserved. No spectrum is removed using descriptive QC flags.

Metadata SHA-256: `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`

## Outer split

Five shuffled stratified folds are created with `StratifiedKFold(n_splits=5, shuffle=True, random_state=20260804)`. The individual spectrum is the split unit. `patient_id` is used only as a stratification label; it is not a grouping constraint. GroupKFold and patient-disjoint rules are prohibited. Every spectrum is outer test exactly once, and development/test spectrum overlap is zero. Same-patient development/test overlap is intentional and must be quantified.

## Inner split

For outer fold `k`, only its development spectra are split with `StratifiedKFold(n_splits=4, shuffle=True, random_state=20260804 + k)`. Every outer-development spectrum is inner validation exactly once. Training/validation spectrum overlap is zero, while same-patient overlap is intentional and quantified.

## Preserved frozen modeling definitions

Later Phase B modeling must use the unchanged pipelines `PP00_RAW_MC`, `PP01_SG15P1_MC`, `PP02_SG15P1_SNV_MC`, and `PP03_SG15P1_EMSC6_MC`; the unchanged preprocessing parameters and fit/apply contract; all 33 frozen model configurations; all 129 compatible joint candidates; and the Dummy mean baseline.

The unchanged selection order is unrounded patient-balanced MAE, patient-balanced RMSE, preprocessing complexity rank, model-family complexity rank, within-family rank, and lexical joint-candidate ID. Metric differences strictly smaller than `1e-12` are ties.

Frozen registry SHA-256 values:

- preprocessing candidate registry: `6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba`
- model candidate registry: `5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15`
- joint candidate registry: `54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd`

## Leakage boundary

The intended leakage is only subject identity and repeated-measure overlap produced by spectrum-level splitting. Preprocessing, centering, EMSC references, model-specific scaling, and estimator state must still be fitted only on the current training partition. Validation and test spectra must never contribute to shared fitted state. Target leakage remains prohibited.

## Step 1 boundary

This step creates only the protocol, split manifests, balance report, audit JSON, and hashes. It performs no preprocessing fitting, estimator fitting, prediction, candidate selection, Phase A reference access, Phase A outer-test performance calculation, or Validation Optimism Gap calculation.

## Frozen manifest interpretation

`outer_spectrum_fold_manifest.csv` contains one row per spectrum. `outer_test_fold` is the single fold in which that spectrum is outer test; it is development in the other four folds.

`inner_spectrum_fold_manifest.csv` contains one row for each outer-development spectrum within each outer fold. `inner_validation_fold` is the single inner fold in which that spectrum is validation; it is training in the other three inner folds.

## Amendment rule

After freezing, any change to the seed, fold count, split unit, stratification rule, manifest membership, preprocessing/model registries, or selection hierarchy requires a numbered and dated protocol amendment before Phase B modeling begins.
