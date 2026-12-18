# noninvasive-raman-glucose-validation

Code and derived data for:

> Ahmmed T, Kim S. Validation design and reported error of noninvasive Raman glucose estimation: Participant-disjoint versus same-participant testing in two cohorts.

Archived version (v1.0.0): Zenodo, doi:10.5281/zenodo.25381826. All versions: doi:10.5281/zenodo.25381825.

The repository holds the analysis code, fold assignments, locked predictions and stored results behind every result reported in the manuscript, its tables and figures, and its supporting information. Code is under the MIT License (`LICENSE`). Derived data are under CC BY 4.0 with attribution to the two source datasets (`DATA_LICENSE.md`). Please cite the article and this repository (`CITATION.cff`).

## Quick check of the results

```
pip install -r requirements.txt
python verification/verify_results.py
```

This recomputes Table 2, Table 3, the pooled MARD of Phases A, B and C (S3 Table) and the cohort counts from the included locked predictions and stored results, and compares them with the manuscript (47 checks). It runs on any computer and needs neither raw dataset.

Of the confidence intervals, only the Phase A − Phase B gap interval is checked, from its 10,000 stored bootstrap replicates. The other intervals are not recomputed by this script; they can be traced to their stored outputs through the map below. These are the Phase A, B and C metric intervals, the external-cohort intervals, the comparator-difference intervals and the Phase D permutation and bootstrap results. The external MARD values are also not recomputed, because they need the external glucose references in the OSF archive. See `verification/README.md`.

## Layout

The files keep the folder layout in which the analysis was run, because the scripts locate their inputs by these relative paths.

| Folder | Contents |
|---|---|
| `Raman_Glucose_Project/` | The main analysis. `08_code/` holds the pipeline scripts (numbered in run order) and shared modules. `03_scripts/` holds the external-cohort scripts. `02_audit/` holds data audits, fold manifests, candidate registries and the pre-specified protocols with their hash files. `05_modeling/` holds the locked predictions and final evaluations of Phases A, B and C. `06_diagnostics/` holds controlled overlap, fingerprinting and the depth diagnostic. `08_external_replication/` holds the external cohort |
| `Raman_Glucose_Publication_Workspace/` | The post hoc mean-value comparators (`Publication_Audits/`, and the EXT-PD comparator code in `Manuscript_Drafting_Packet/`) and the figure plot data with its provenance (`Figures_and_Tables/`) |
| `Submission_Analyses/` | The analyses added during revision (`09_Data_and_Code_Availability/Revision_Analyses/`), the post hoc MARD (`.../PostHoc_MARD/`) and the figure renderers (`00_Submission_Records/figure_code/`) |
| `verification/` | Portable check of the headline results |
| `MANIFEST_SHA256.csv` | Every copied file with its original SHA-256 and its SHA-256 in this repository |

## Data

The raw datasets are public and are not redistributed here:

1. **Original cohort:** S1 Dataset of Lundsgaard-Nielsen et al., PLoS One 2018;13(5):e0197134, doi:10.1371/journal.pone.0197134.s005. Save it as `Raman_Glucose_Project/00_source/pone.0197134.s005.mat`. Script `08_code/03_extract_raw_dataset.py` writes `01_raw_extracted/spectra.npy`, `raman_axis.npy` and `metadata.csv`. `metadata.csv` (coded patient IDs, days and reference glucose) is included.
2. **External cohort:** "HbA1c and glucose in vivo Raman spectra", OSF, doi:10.17605/OSF.IO/V32D4. Save the OSF storage archive as `Raman_Glucose_Project/08_external_replication/v32d4-osfstorage-archive.zip`.

The analysis used files with these SHA-256 values. They are recorded in `Raman_Glucose_Project/02_audit/audit_report.md` and in the external engine's `authority_manifest.json`:

| File | SHA-256 |
|---|---|
| `00_source/pone.0197134.s005.mat` | `be546cc04a5eb8d5277be5b0d4db19d8b7af6c61ebff6e67ced4c4a41271445a` |
| `08_external_replication/v32d4-osfstorage-archive.zip` | `86489c192f4df44171b61c2a94a973da5396e83d0656204a0f43688b1c954535` |

A new download of the OSF storage archive may not be byte-identical to the archive used here, because OSF builds the zip on request. The spectra and references inside it can still be the same. If the hash differs, the external-cohort scripts stop at their input check. The stored outputs and `verification/verify_results.py` do not need the archive.

## Where each result comes from

Script numbers refer to `Raman_Glucose_Project/08_code/` unless stated otherwise. The numbering has intentional gaps: there is no script 04, and scripts 14 (blinded QC review packets) and 46–51 (figure protocol and renderers of an earlier full-length version) are not included, because no reported result depends on them. "Revision NN" refers to `Submission_Analyses/09_Data_and_Code_Availability/Revision_Analyses/code/`. "PA" refers to `Raman_Glucose_Publication_Workspace/Publication_Audits/`.

| Result in the manuscript | Code | Stored output |
|---|---|---|
| Cohort description (4,341 spectra, 35 patients, 940 variables), Fig 2 | 01–03, 05–07, 11 | `01_raw_extracted/metadata.csv`; `02_audit/dataset_summary.csv`, `patient_summary.csv`, `patient_clinical_summary.csv`, `measurement_summary.csv` |
| Anomaly flags (388, 8.9%), no spectra excluded | 08–11 | `02_audit/audit_flags.csv`, `flagged_spectra_summary.csv`, `audit_report.md`, `qc_policy_amendment_001.md` |
| Candidate library (129 joint candidates, 33 configurations) | 16–19 | `02_audit/joint_preprocessing_model_registry.csv`, `model_candidate_registry.csv`, `preprocessing_candidate_registry.csv` |
| Fold assignments | 15 (patient-disjoint); 21 (Phase B) | `02_audit/participant_disjoint_outer_fold_manifest.csv`, `..._inner_fold_manifest.csv`; `05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv`, `inner_spectrum_fold_manifest.csv` |
| Table 2, Phase A | 20, 22 | `05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv`, `final_evaluation/` |
| Table 2, Phase B; A − B gap and its CI | 21, 23–27 | `05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0k/outer_predictions_unreferenced.csv`, `final_evaluation/results/` |
| Table 2, Phase C; Fig 7 | 29–35 | `05_modeling/phase_c_patient_specific_temporal/runtime/patient_XX/final_predictions_unreferenced.csv`, `final_evaluation/` |
| Phase C patient 01 rerun check (S1 Appendix) | Revision 01, 02 | `.../Revision_Analyses/outputs/item06_*` |
| Fig 4 (patient-level errors against each procedure's comparator) | Revision 19 | `outputs/fig4_patient_comparators/` |
| Mean-value comparators (Tables 2 and 3, Fig 4, S6 Table, Fig 7) | PA `Phase_A_…`, `Phase_B_…`, `Phase_C_…` (`run_baseline.py`, `verify_baseline.py`); EXT-PD: `Manuscript_Drafting_Packet/EXT_PD_MEAN_COMPARATOR_IMPLEMENTATION/` | PA `*_Mean_Baseline_PostHoc_v1/` |
| Comparator difference intervals | Revision 03 | `outputs/item08_09_comparator_intervals/` |
| Ten further random partitions (S6 Table) | Revision 05, 07, 08, 17, 18 | `outputs/item16_multiseed/` |
| Controlled overlap (Fig 5, S4 Table) | 44, 45; Revision 06 (extra configurations), 12 (training-mean line), 16 (S4 Table) | `06_diagnostics/leakage_severity_analysis/`; `outputs/item14_*`, `item15_*` |
| Patient fingerprinting (Fig 6) | 42, 43 | `06_diagnostics/subject_fingerprint_analysis/` |
| Collection-depth diagnostic (S1 Table) | 28; Revision 14 | `06_diagnostics/phase_d/`; `outputs/item02_phase_d_secondary/` |
| Selected PLS coefficients (S2 Fig, S1 Appendix) | 39, 39a, 40, 41 | `05_modeling/participant_disjoint_nested_cv_phase_a/selected_pls_interpretation/` |
| Common-33 restriction | 36–38 | `05_modeling/cross_phase_synthesis/` |
| Within-patient tracking; identity-only baseline; clipping | Revision 10; 11; 13 | `outputs/item12_*`; `item13_*`; `item11_*` |
| Consensus error grid (S5 Table) | Revision 09, 16 | `outputs/item10_error_grid/` |
| Table 3, external cohort | `03_scripts/external_replication_osf_v32d4_wrist_engine.py`, `..._publication_harmonizer.py`, `render_external_replication_table_4.py`; Revision 03, 04 (comparator rows) | `08_external_replication/OSF_V32D4_wrist_replication_v1/`; `07_publication/external_replication_osf_v32d4_wrist_publication_harmonization.json`, `07_publication/tables/table_4_external_replication_validation_design.md` |
| MARD (S3 Table) | `PostHoc_MARD/compute_mard.py`, `verify_mard.py` | `PostHoc_MARD/mard_results.json` |
| Tables 2 and 3; S4, S5 and S6 Tables (rendering) | Revision 04; 16; 18 | — |

**Figures.** The renderers in `Submission_Analyses/00_Submission_Records/figure_code/` read the plot tables in `Raman_Glucose_Publication_Workspace/Figures_and_Tables/Figure_Library_NewPalette_v2/plot_data/`:

| Figure | Renderer |
|---|---|
| Fig 1 | `Figure1_Architecture_Framework_v1_render.py`, patched by Revision 15 |
| Fig 2 | `Round1_S1_S2_Fig_render.py` (saved under the full-version name `S1_Fig_Dataset…`, renamed afterwards) |
| Fig 3 | `Round2_Figure3_Figure4_render.py`, patched by Revision 15 |
| Fig 4 | Revision 19 |
| Fig 5 | `Round4_Figure6_render.py`, patched by Revision 15 |
| Fig 6 | `Round5_Figure7_render.py` |
| Fig 7 | `Round6_Figure8_render.py` |
| S1 Fig | `Round1_…` (saved under the full-version name `S2_Fig_Representative…`, renamed afterwards) |
| S2 Fig | `Round7_Figure9_S2_Fig_render.py` |
| S3 Fig | `Round2_…` |

`Round3_Figure5_render.py` belongs to the full version only.

**Plot data provenance.**
- Version 2 of the plot data keeps all 32 version 1 tables byte for byte and adds two files: `F05/locked_selections.csv` and `F07/authoritative_accuracy.json` (read for Fig 6). The v2 `pipeline_v001.py` writes these two files. The accuracy values are computed in `bindings.py` from bound sources.
- Every table can be traced to its source files through the hash records in `Figure_Library_NewPalette_v1/00_plan/`, `v2/SOURCE_BINDINGS.json`, `RUN.json` and `SHA256SUMS.txt`.
- Rebuilding the tables with the v1 code (`04_code/`), however, reads workspace and draft files that are not published, and needs pypdf 6.19.0 and PyMuPDF 1.28.2.

## Running the original pipeline

The analysis was run with Python 3.10.11 on Windows 10 (`requirements.txt`). Scripts 25, 31 and 33 import `msvcrt` and run only on Windows. Script 27 has a branch for other systems.

**Pillow version.** The versions in `requirements.txt` record the environment of the original run and are not a security recommendation. Pillow 12.1.1 has known security advisories, and some of them are fixed only in Pillow 13.0.0 or later, which needs Python 3.11 or later. The scripts use Pillow only on figure files they write themselves, to save PNG files, convert them to TIFF, make previews and check image sizes. To work with image files from other sources, use a current Pillow release in a separate environment.

**Why some original scripts stop on another computer.** The analysis ran under pre-specified protocols, and the scripts include checks that every step used the frozen protocols and inputs. All original scripts are published unchanged, so their hashes match the project records (see `MANIFEST_SHA256.csv`).
- **Fixed location or interpreter (15 scripts).** These are 35, 36, 37, 38, 39, 39a, 40, 41, 42, 43, 44, 45, the external engine, the harmonizer and `render_external_replication_table_4.py`. They require the original project folder (and for 35–39, 40 and 41 also the original Python executable), and stop otherwise; the engine and harmonizer report "Noncanonical executing source". Scripts 15–34 locate the project folder relative to themselves.
- **Other hard-coded paths.** The comparator run and verify scripts, `bindings.py` and the v1 Figure Library code also contain the original absolute paths.
- **Hash chains.** Scripts 24, 25, 26, 27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 39a, 40, 41, 43, 45 and the four `phase_b_*`/`phase_c_*` adapters check hard-coded SHA-256 values of earlier scripts. Script 23 (loaded as a module by 25 and by `phase_b_model_adapter.py`) and script 31 (which produced patient 01's Phase C predictions; script 33 produced the other patients') are included for this reason. Scripts 22, 23, 28, 42, 44, the external scripts and the table renderer also check hashes of protocols and inputs.
- **To rerun elsewhere,** either reproduce the original folder layout, or edit the check lines listed below. Every reported value can be checked without rerunning, with `verification/verify_results.py` and the stored outputs.

**Where the checks are.** Line numbers refer to the published files. Editing any of these lines changes the file's SHA-256, so any later script that checks that file must be updated too.

| File | Fixed root or interpreter check (lines) | Hard-coded hash constants begin at (lines) |
|---|---|---|
| `08_code/24_…` | — | 63, 94, 120, 128 |
| `08_code/25_…` | — | 71 |
| `08_code/26_…` | — | 26, 146 |
| `08_code/27_…` | — | 92–139 |
| `08_code/29_…` | — | 66 |
| `08_code/30_…` | — | 57, 63 |
| `08_code/31_…` | — | 166 |
| `08_code/32_…` | — | 46–67 |
| `08_code/33_…` | — | 54, 181, 209 |
| `08_code/34_…` | — | 49, 206 |
| `08_code/35_…` | 26, 29, 563, 570 | 58–76 |
| `08_code/36_…` | 26, 29, 258 | 36, 40 |
| `08_code/37_…` | 37, 40, 566, 572 | 94–104, 244 |
| `08_code/38_…` | 33, 36, 568, 574 | 109, 127 |
| `08_code/39_…` | 31, 34–35, 37, 431, 434 | 62 |
| `08_code/39a_…` | 22, 627 | 42–66 |
| `08_code/40_…` | 39, 85, 526, 1730 | 102–124 |
| `08_code/41_…` | 32, 36, 615, 1293 | 114–135 |
| `08_code/42_…` | 26, 1149 | 37–44 |
| `08_code/43_…` | 29, 1742 | 80–95 |
| `08_code/44_…` | 29, 1310 | 59–88 |
| `08_code/45_…` | 33, 2653 | 104–114, 159 |
| `08_code/phase_b_model_adapter.py` | — | 21–30 (line 47 is a hash computed at import) |
| `08_code/phase_b_preprocessing_adapter.py` | — | 21–27, 58–61 (line 44 is a hash computed at import) |
| `08_code/phase_c_model_adapter.py` | — | 17, 20 |
| `08_code/phase_c_preprocessing_adapter.py` | — | 24–45 |
| `03_scripts/external_replication_osf_v32d4_wrist_engine.py` | 38, 39, 252, 253 | (source and input authority hashes) |
| `03_scripts/external_replication_osf_v32d4_publication_harmonizer.py` | 22, 23, 338 | (lock members) |
| `03_scripts/render_external_replication_table_4.py` | 21 | (authority hashes) |

Scripts 22, 23 and 28 also check hashes of protocols and inputs.

**Inputs needed only to rerun** (not included; none is needed to verify any reported value):
- the raw datasets (see Data), including `01_raw_extracted/spectra.npy` and `raman_axis.npy` for Revision 05 and 06, and the OSF archive for Revision 03 and the harmonizer;
- `fit_audit.jsonl` (an internal fit log of the external engine, 146 MiB), the Phase B `runtime/outer_fold_0k/inner_fold_*` folders and the Phase C runtime folders other than the included prediction files and locks;
- for the Phase B and C comparators: the paper source package files `PACKAGE_SHA256SUMS.txt` and `00_SCOPE/SOURCE_MANIFEST.csv`, and for Phase B also `Workspace_Comparison_20261102T105257Z/FILE_COMPARISON.json` and `SHA256SUMS.txt`;
- for the EXT-PD comparator verifier: three manuscript-drafting files (`MANUSCRIPT_SOURCE_INDEX.md`, `TABLE_5_WORKING_COPY.md` and a working draft);
- for `render_external_replication_table_4.py`: `07_publication/external_replication_publication_integration_plan.md`, which it hash-checks;
- for Revision 02: the stored Phase C patient 01 runtime folder;
- for Revision 04 and 16: the manuscript source files `manuscript.tex` and `S4_Table.tex`, into which they render tables.

## Files edited for publication

All files are copied byte for byte from the analysis, except 22 files whose SHA-256 is not recorded in any other file (listed as `edited_in_repository = yes` in `MANIFEST_SHA256.csv`). The folder `Submission_Analyses/` is the authors' submission working folder of the original layout under a neutral name. Its contents are unchanged except as listed here:
- **The 19 revision scripts.** Internal workflow notes (revision-item numbers, dates and names) were removed from their docstrings and comments, and replaced by a plain description of what each script does. Script 03 writes its docstring's first line into its output, so that line equals the new `description` field in the JSON file below. Beyond these notes, two code lines changed: the folder name in a file path of script 03 (also updated in its docstring) and the wording of one error message in script 19. No computation changed.
- **`Revision_Analyses/code/rev_common.py`.** The folder name in one file path was updated to `Submission_Analyses`.
- **`outputs/item08_09_comparator_intervals/comparator_difference_intervals.json`.** The same note was removed from its `description` field. No value changed.
- **`Manuscript_Drafting_Packet/EXT_PD_MEAN_COMPARATOR_IMPLEMENTATION/README.md`.** Rewritten, because the original described the comparator before it was run. Its synthetic test log was not included.

## Further notes

- **Local paths.** Locked records such as environment manifests, preflights, protocols and source manifests contain the original absolute paths (`C:\Users\admin\...`). They record where each analysis ran and are kept unchanged.
- **Run authorization of the Phase C comparator.** `Publication_Audits/Phase_C_Calibration_Mean_Baseline_PostHoc_v1/run_baseline.py` (line 381) and its `source_manifest.json` record the local path of the run-authorization note (`C:\Users\admin\.codex\attachments\...`). That note is not part of this repository. The files are hash-locked and kept unchanged.
- **Phase A comparator.** The comparator protocol states that it was proposed after an exploratory approximate baseline value was known. This is part of the record of its post hoc timing and is kept unchanged.
- **Hash files listing files not published here.** `PostHoc_MARD/checksums.sha256` lists an omitted working log. `02_audit/final_publication_figure_table_protocol_hashes.sha256` lists a figure-protocol script (46) used only for the full-version figures. `outputs/item06_patient01_rerun_v2/patient_prediction_lock.sha256` lists `runtime/patient_01_rerun_v2/` paths, because the rerun was written to a working copy.
- **Not included.** Blinded QC review packets, manuscript drafts and drafting records, rendered figure files and internal working logs are not included. No reported value depends on them.
- **Windows.** Some paths in this repository are long. On Windows, enable long paths before cloning (`git config --global core.longpaths true`) or clone into a short folder. `.gitattributes` disables line-ending conversion, so file hashes stay unchanged after checkout.
