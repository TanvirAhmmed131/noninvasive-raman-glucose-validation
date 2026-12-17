# Participant-Disjoint Validation Protocol

## Purpose

This protocol evaluates whether a future global Raman glucose model can predict glucose for participants completely unseen during model development. It is separate from the approximate original-style patient-specific temporal benchmark.

## Primary Cohort

All 4341 structurally valid released spectra from all 35 patients are included, including Patients 18 and 29. QC Policy Amendment 001 freezes the primary all-spectrum cohort: no QC-based exclusion is applied. Provisional QC flags, visual QC, glucose, depth, skin thickness, analysis day, model performance, original-style eligibility, and original-style temporal roles do not alter this cohort or these folds.

## Outer Participant-Disjoint Design

The split unit is `patient_id`, not spectrum. Sorted patient IDs are assigned using `KFold(n_splits=5, shuffle=True, random_state=20260804)`. Each outer test fold contains exactly seven patients; all other patients are development patients. A single small holdout set is not the primary design because nested five-fold participant-disjoint evaluation gives every participant one fully unseen outer-test evaluation while preserving more development data per fold.

Outer-test data must not influence preprocessing parameter estimation, smoothing parameter selection, baseline fitting, EMSC reference construction, scaling or normalization fitting, feature or Raman-region selection, latent-variable selection, model/hyperparameter selection, calibration, early stopping, or thresholds. Every preprocessing transform must be fitted using training data only within the relevant development partition.

## Inner Validation Design

For each outer fold, its 28 sorted development patient IDs are assigned using `KFold(n_splits=4, shuffle=True, random_state=20260804 + outer_fold)`. Each inner validation fold contains seven development patients. Outer-test patients have no inner assignment and cannot influence preprocessing selection, latent-variable selection, hyperparameter tuning, or model selection.

## Reporting Policy

Primary later reporting gives equal importance to patients. For each patient, out-of-fold predictions will be used to compute MAE, RMSE, bias, MARD, and number of spectra. Primary headline metrics are patient-balanced MAE; patient-balanced RMSE (square root of the mean of patient-specific MSE values); mean patient bias; and median patient MARD with interquartile range. Dispersion across patients must also be reported.

Pooled spectrum-level MAE, RMSE, MARD, R-squared, prediction-reference slope/intercept, and Bland-Altman statistics are secondary only. Pooled performance cannot replace patient-balanced primary reporting because patients contribute unequal repeated-spectrum counts. R-squared is not the only headline metric; patient-specific R-squared may be undefined or unstable for narrow glucose ranges and is not required as a primary per-patient metric.

## Benchmark and Leakage Separation

The approximate original-style patient-specific temporal benchmark remains separate. Its calibration, validation, unassigned-middle, and ineligible roles do not alter participant-disjoint folds. Deferred QC review remains separate and does not alter the primary cohort or the folds.

A random spectrum-level split may later be reported only as an explicitly labelled optimistic leakage demonstration. It must not be used for preprocessing selection, model selection, hyperparameter selection, primary performance claims, or clinical generalization claims.

## Amendment Rule

This protocol cannot be changed after model results are viewed without a new numbered protocol amendment.
