# Verification of the reported results

`verify_results.py` recomputes the headline results of the manuscript from files included in this repository and compares each value with the value printed in the manuscript.

```
python verification/verify_results.py
```

It needs Python 3.10 with numpy and pandas (`requirements.txt`). It runs on any operating system, uses relative paths only, retrains no model and needs neither raw dataset. Exit code 0 means every check passed. On the published version, all 47 checks pass.

## What is checked

| Result | Recomputed from |
|---|---|
| Cohort counts: 4,341 spectra and 35 patients; 353 wrist spectra and 45 participants | `Raman_Glucose_Project/01_raw_extracted/metadata.csv`; `.../OSF_V32D4_wrist_replication_v1/retained_spectra_manifest.csv` |
| Table 2, Phases A, B and C: PB-MAE, PB-RMSE and mean patient bias | Locked predictions (Phase A `outer_test_predictions_locked.csv`; Phase B `runtime/outer_fold_0k/outer_predictions_unreferenced.csv`; Phase C `runtime/patient_XX/final_predictions_unreferenced.csv`) with reference values from `metadata.csv` |
| Table 2, Phase A − Phase B gap (1.13 mmol/L) and its 95% CI | The locked predictions above; the CI from the 10,000 stored paired patient-bootstrap replicates (`phase_b_paired_bootstrap_replicates.csv`), using numpy linear percentile limits as in the original analysis |
| Table 2, mean-value comparators and procedure-minus-comparator differences | `Raman_Glucose_Publication_Workspace/Publication_Audits/Phase_*_*_Mean_Baseline_PostHoc_v1/baseline_predictions_reference_free.csv` |
| S3 Table, pooled MARD for Phases A, B and C | The locked predictions and `metadata.csv` |
| Table 3, EXT-PD and EXT-SL, their difference (+16.6 mg/dL, 0.92 mmol/L) and the EXT-PD comparator | Stored participant-level metrics (`patient_metrics.csv`; EXT-PD comparator `participant_metrics.csv`), aggregated with the manuscript's participant-balanced rule. The external glucose references belong to the OSF archive, which is not redistributed |

Patient-balanced metrics follow the manuscript (Materials and methods, performance metrics). PB-MAE is the mean of the patients' MAEs. PB-RMSE is the square root of the mean of the patients' mean squared errors. A value passes if it rounds to the number printed in the manuscript.

The following are not recomputed here:
- the Phase A, B and C metric intervals;
- the external-cohort intervals and the external MARD values;
- the intervals of the procedure-minus-comparator differences;
- the controlled-overlap analysis, the fingerprinting and the remaining supporting results. They can be traced to their stored outputs through the map in the main `README.md`.
