# approximate original-style patient-specific temporal benchmark

## Purpose and Scope

This protocol freezes the approximate original-style patient-specific temporal benchmark. It is an approximate reconstruction of the paper's patient-specific temporal evaluation, not an exact reproduction, a final subject-independent split, a global-model evaluation, an ISUP-selected subgroup, or a depth-selected primary cohort.

## Frozen Primary Policy

1. `analysis_day` is the primary chronology because the paper explicitly describes initial 25 analysis days and final 5 analysis days. Derived calendar dates remain audit information only.
2. A patient is eligible when at least 30 unique observed `analysis_day` values are available. The first 25 numerically sorted observed days are assigned to calibration and the final 5 are assigned to validation.
3. This first-25/final-5 rule is deterministic from released metadata, but it is not confirmed as the paper's exact per-patient assignment.
4. For patients with more than 30 days, all days between the first 25 and final 5 are retained as `unassigned_middle`. They are not deleted and are not included in calibration or validation.
5. Patients 18, 29 have fewer than 30 observed analysis days and are assigned `ineligible_insufficient_days` for this benchmark only. They remain eligible for later global subject-independent analyses.
6. Every released spectrum on a selected calibration or validation day is included. Provisional QC flags, intensity thresholds, ISUP, collection depth, glucose value, and model performance are not used for exclusion.
7. All 33 eligible patients are retained. The paper's 15-patient subgroup is not identified because ISUP is not reconstructed. ISUP and collection depth are not primary eligibility criteria; depth is descriptive only.
8. Patient 16 has a calendar-date sensitivity flag because its Rule A and Rule B assignments differ. Patient 21 has a non-one-to-one day/date mapping, but retains the analysis_day-based assignment.
9. This is patient-specific temporal validation, not subject-independent validation. Later global-model evaluation requires separate participant-disjoint splits.
10. This protocol must not be changed after model results are seen unless a documented protocol amendment is created.

## Deterministic Assignment Totals

- Eligible patients: 33 (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33, 34, 35).
- Ineligible patients: 2 (18, 29).
- Calibration spectra: 3279.
- Validation spectra: 666.
- Unassigned-middle spectra retained without deletion: 165.
- Ineligible spectra: 231.
- Patients with exactly 30 days and therefore zero middle days: 6, 9, 11, 26, 27, 28, 30.
- Patients with more than 30 days and recorded middle days: 1, 2, 3, 4, 5, 7, 8, 10, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23, 24, 25, 31, 32, 33, 34, 35.

## Manifest Fields

`original_style_candidate_split_manifest.csv` contains every released spectrum, its temporary derived calendar date, its deterministic benchmark role, the assignment reason, and the two audit sensitivity notes. `original_style_candidate_patient_summary.csv` aggregates these assignments by patient.

## Non-Goals

No spectra were preprocessed or excluded. No PLSR model, ISUP calculation, latent-variable selection, prediction metric, or subject-independent split was created.

## Provenance

- Script: `08_code/13_freeze_original_style_reconstruction_protocol.py`.
- Inputs: `01_raw_extracted/metadata.csv`, `02_audit/reproduction_feasibility_patient_summary.csv`, and `02_audit/reproduction_feasibility_report.md`.
- This document is the frozen policy for the named approximate benchmark and its audit-only candidate assignments.
