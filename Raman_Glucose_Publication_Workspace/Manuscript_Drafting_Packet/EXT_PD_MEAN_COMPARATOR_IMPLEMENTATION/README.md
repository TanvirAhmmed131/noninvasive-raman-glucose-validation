# EXT-PD training-mean comparator

This folder contains the code for the mean-value comparator of the participant-disjoint external analysis (EXT-PD), reported in Table 3 of the manuscript.

## What it computes

For each outer split of the stored EXT-PD analysis, every test spectrum is predicted by the mean reference glucose of the training data of that split. Two versions are computed:
- the primary comparator, a training mean weighted by spectrum;
- a sensitivity version, a training mean weighted by participant.

Both are scored with the same patient-balanced error metrics as EXT-PD (PB-MAE and PB-RMSE, in mg/dL). The differences EXT-PD minus comparator are reported. No model is refitted, and the stored EXT-PD predictions are not changed.

## Files

| File | Role |
|---|---|
| `run_ext_pd_mean_comparator.py` | Runner: builds the split-wise comparator predictions, locks them by checksum, then scores them |
| `verify_ext_pd_mean_comparator.py` | Independent verifier: recomputes memberships, predictions and scores with separate parsing and summation code |
| `test_ext_pd_mean_comparator.py` | 17 synthetic tests on generated fixtures |
| `../EXT_PD_MEAN_COMPARATOR_PROTOCOL_DRAFT.md` | Protocol of the comparator, written before the run |

The outputs of the run are in `Raman_Glucose_Publication_Workspace/Publication_Audits/EXT_PD_Training_Mean_Baseline_PostHoc_v1/`. That folder contains:
- the pre-run execution record;
- the reference-free prediction files and their checksums;
- the results, the per-participant metrics and the report.

## Running

Use Python 3.10.11 with the packages in the repository's `requirements.txt` (openpyxl 3.1.5 is used for date and format utilities only).

From this folder, the synthetic tests run on any computer:

```
python -B -X utf8 test_ext_pd_mean_comparator.py
```

The production run is started with `run_ext_pd_mean_comparator.py --execute --pre-run-record <path to the pre-run record> --record-sha256 <SHA-256 of that record>`. The record used is `pre_run_execution_record.md` in the output folder. The runner and verifier check the SHA-256 of their own source files, the protocol and the stored external-cohort outputs before reading any data. They also require the OSF V32D4 archive and the original project layout. The repository README lists these rerun-only inputs. The reported comparator values can be checked without rerunning, from the included output files.

Results are kept in mg/dL; the report rounds half up to two decimals.
