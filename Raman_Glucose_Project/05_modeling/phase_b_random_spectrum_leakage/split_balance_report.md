# Phase B Spectrum-Level Split Balance Report

> Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

## Outer-fold balance

| outer_fold | development_spectra | outer_test_spectra | development_patients | outer_test_patients | overlapping_patients | overlapping_spectra |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3472 | 869 | 35 | 35 | 35 | 0 |
| 2 | 3473 | 868 | 35 | 35 | 35 | 0 |
| 3 | 3473 | 868 | 35 | 35 | 35 | 0 |
| 4 | 3473 | 868 | 35 | 35 | 35 | 0 |
| 5 | 3473 | 868 | 35 | 35 | 35 | 0 |

Every outer partition has zero spectrum overlap and intentional same-patient overlap between development and test.

## Inner-fold balance

| outer_fold | inner_fold | training_spectra | validation_spectra | training_patients | validation_patients | overlapping_patients | overlapping_spectra |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | 2604 | 868 | 35 | 35 | 35 | 0 |
| 1 | 2 | 2604 | 868 | 35 | 35 | 35 | 0 |
| 1 | 3 | 2604 | 868 | 35 | 35 | 35 | 0 |
| 1 | 4 | 2604 | 868 | 35 | 35 | 35 | 0 |
| 2 | 1 | 2604 | 869 | 35 | 35 | 35 | 0 |
| 2 | 2 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 2 | 3 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 2 | 4 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 3 | 1 | 2604 | 869 | 35 | 35 | 35 | 0 |
| 3 | 2 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 3 | 3 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 3 | 4 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 4 | 1 | 2604 | 869 | 35 | 35 | 35 | 0 |
| 4 | 2 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 4 | 3 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 4 | 4 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 5 | 1 | 2604 | 869 | 35 | 35 | 35 | 0 |
| 5 | 2 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 5 | 3 | 2605 | 868 | 35 | 35 | 35 | 0 |
| 5 | 4 | 2605 | 868 | 35 | 35 | 35 | 0 |

Every inner partition has zero spectrum overlap and intentional same-patient overlap between training and validation.

## Audit results

| check | status |
| --- | --- |
| metadata_columns_exact | PASS |
| exactly_4341_spectra | PASS |
| spectrum_ids_unique | PASS |
| source_rows_unique | PASS |
| source_rows_zero_based_sequential | PASS |
| exactly_35_patients | PASS |
| no_qc_exclusion | PASS |
| outer_reference_mapping_preserved | PASS |
| inner_reference_mapping_preserved | PASS |
| five_outer_folds | PASS |
| outer_fold_labels_exact | PASS |
| each_spectrum_once_as_outer_test | PASS |
| development_test_spectrum_overlap_zero | PASS |
| same_patient_development_test_overlap_present | PASS |
| patient_stratification_even_as_feasible | PASS |
| four_inner_folds_per_outer | PASS |
| each_development_spectrum_once_as_inner_validation | PASS |
| training_validation_spectrum_overlap_zero | PASS |
| same_patient_training_validation_overlap_present | PASS |
| patient_stratification_even_as_feasible | PASS |
| four_pipeline_ids_unchanged | PASS |
| model_configuration_count | PASS |
| joint_candidate_count | PASS |
| dummy_mean_baseline_preserved | PASS |
| stratified_spectrum_splitter_only | PASS |
| no_patient_disjoint_rule | PASS |
| no_preprocessing_fit | PASS |
| no_model_fit | PASS |
| no_predictions | PASS |
| no_phase_a_outer_metric_calculation | PASS |
| outer_manifest_schema_exact | PASS |
| inner_manifest_schema_exact | PASS |
| outer_manifest_row_count | PASS |
| inner_manifest_row_count | PASS |
| outer_mapping_round_trip | PASS |
| inner_mapping_round_trip | PASS |
| all_frozen_hashes_match | PASS |
| no_phase_a_files_modified | PASS |
| no_existing_protected_file_modified | PASS |

## Frozen SHA-256 values

- `phase_b_random_spectrum_validation_protocol.md`: `10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8`
- `outer_spectrum_fold_manifest.csv`: `63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0`
- `inner_spectrum_fold_manifest.csv`: `a7b7ee17d530c01f3910ab6a32008013cb2e2f4c6c802ab2256a37c120a063e4`

No preprocessing or estimator was fitted, no prediction was generated, and no Phase A outer-test metric was calculated.
