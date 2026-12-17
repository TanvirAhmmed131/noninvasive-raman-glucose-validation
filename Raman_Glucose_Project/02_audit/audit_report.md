# Stage 1 Dataset Audit Report

## 1. Source Dataset and Study Context

The dataset source is Lundsgaard-Nielsen et al., *Critical-depth Raman spectroscopy enables home-use non-invasive glucose monitoring*, PLOS ONE (2018), DOI: 10.1371/journal.pone.0197134.

- S1 Dataset file: `00_source/pone.0197134.s005.mat`.
- S2 Appendix file: `00_source/pone.0197134.s004.pdf`.
- The original paper PDF is retained in `00_source/file.pdf`.
- The MATLAB structure is named `Xfilt`.
- Documented fields: `Data`, `ID`, `NumDate`, `Settings`, `Skin`, `Yref`, and `Axis`.

The released S1 Dataset contains spectra used in the authors' analysis after the original study had already removed saturated spectra, error-prone measurements, and reference measurements above 30 mmol/L. This audit characterizes the released dataset as provided, not every acquisition originally recorded during the clinical study.

## 2. Audit Scope and Non-Goals

Stage 1 included source-file structure verification, raw extraction, permanent spectrum traceability, dimension and alignment checks, missing-value and duplicate checks, patient/day/timestamp hierarchy auditing, glucose/depth/thickness description, raw QC figures, same-patient different-day similar-glucose pair analysis, and provisional anomaly flagging.

Stage 1 did not include preprocessing, exclusion decisions, baseline correction, fluorescence removal, normalization, denoising, PCA, PLSR, SVR, CNN, train/test splitting, subject-wise validation, day-independent validation, or clinical performance claims.

## 3. Project Traceability Structure

- `01_raw_extracted/spectra.npy` contains the stored raw Raman intensity values.
- `01_raw_extracted/raman_axis.npy` contains the common Raman-shift axis.
- `01_raw_extracted/metadata.csv` preserves row-aligned metadata.
- `spectrum_id` runs from `S000001` to `S004341`.
- `source_row` runs from 0 to 4340 and is zero-based.
- Metadata row *i* corresponds to spectra row *i*.
- Every later preprocessing output must preserve `spectrum_id` and `source_row`.

## 4. Verified Dataset Structure

- Spectra: 4341 rows × 940 Raman variables; dtype `float64`.
- Raman axis: 940 values; dtype `float64`; range 306 to 1798.410638297893 cm⁻¹.
- Median adjacent Raman-axis spacing: 1.5893617021276896 cm⁻¹.
- Patients: 35.
- Metadata fields: `spectrum_id`, `source_row`, `patient_id`, `analysis_day`, `timestamp_raw`, `glucose_mmol_L`, `collection_depth_um`, `skin_thickness_um`.
- All audited row, column, and Raman-axis alignment checks passed.

## 5. Data Integrity Results

- Spectral NaN count: 0.
- Spectral Inf count: 0.
- All-zero spectra: 0.
- Zero-variance spectra: 0.
- Exact duplicate spectrum groups: 0; spectra involved: 0.
- Exact duplicate metadata rows: 0.
- Raman axis strictly increasing: True.
- Raman-axis spacing uniform at `rtol=1e-10`, `atol=1e-10`: True.
- Finite raw-intensity range: 4199.2259271516969 to 55363.62189420309.
- Structural failures in `dataset_summary.csv`: 0. No structural failure was detected.

## 6. Patient and Repeated-Measurement Hierarchy

The 4341 spectra are repeated observations from 35 patients and must not be treated as 4341 independent subjects.

- Spectra per patient: minimum 11 (patient 29), maximum 236 (patient 2), median 120, mean 124.02857142857142.
- Descriptive maximum/minimum spectrum-count ratio: 21.454545454545453; no balance label is assigned.
- Patient-day groups: 1065; below four spectra: 164; exactly four: 784; above four: 117; single-spectrum groups: 37.
- Patient-day groups with repeated exact timestamps: 0.

## 7. Analysis-Day and Timestamp Structure

- Global `analysis_day` range: 0 to 69 with 69 unique labels.
- Missing global integer labels: 68.
- `analysis_day = 0` is observed: True; its protocol meaning remains unresolved.
- Unique observed days per patient range from 6 to 34; median 31.
- Derived datetime conversion: `2015-01-01 + timestamp_raw days`; fractional-day time is retained.
- Earliest derived timestamp: 2015-12-17 10:25:06; latest: 2017-03-20 22:27:39; total raw timestamp range: 459.50177083333335 days.
- Timestamp order is not non-decreasing in source-row order for patients: 3, 21, 23.
- Analysis-day labels are non-decreasing after chronological sorting for every patient: True.
Missing integer labels and large temporal gaps are not automatically errors. `analysis_day` is not assumed to be identical to calendar date.

## 8. Glucose Distribution

- Minimum: 1.8 mmol/L; maximum: 30 mmol/L.
- Mean: 9.6426834753979751 mmol/L; median: 8.8333333333333339 mmol/L; standard deviation: 4.1590392811393535 mmol/L.
- Quantiles: 1%=3.2133333333333352, 5%=4.2333333333333325, 25%=6.5, 75%=12.1, 95%=17.300000000000004, 99%=21.843636363636392 mmol/L.
The Step 6 numerical intervals were descriptive bins only, not clinical categories:

- `[1.8, 3)`: 18 spectra (0.414651002073255%).
- `[3, 4)`: 136 spectra (3.13291868233126%).
- `[4, 5)`: 277 spectra (6.3810181985717573%).
- `[5, 7)`: 902 spectra (20.778622437226446%).
- `[7, 10)`: 1277 spectra (29.417184980419258%).
- `[10, 15)`: 1237 spectra (28.495738309145359%).
- `[15, 20)`: 406 spectra (9.3526837134300855%).
- `[20, 25)`: 75 spectra (1.7277125086385625%).
- `[25, 30]`: 13 spectra (0.2994701681640175%).
- `above 30`: 0 spectra (0%).

PROVISIONAL: The fewer-than-1%-coverage rule identified these sparsely represented intervals: [1.8, 3), [25, 30], above 30.
- Patient-specific glucose range: minimum 8.9999999999999947, maximum 26.400000000000002, median 17.092569659442731 mmol/L.
No clinical labels are assigned.

## 9. Collection Depth

- Observed range: 140 to 318 µm across 20 unique values.
- Mean: 237.91269292789679 µm; median: 250 µm; standard deviation: 51.198250056994546 µm.
- Globally constant: False.
- Constant within every patient: True.
- Patient-day groups with more than one depth: 0.
No causal effect of collection depth on spectral quality is inferred.

## 10. Skin Thickness

- Observed range: 109 to 201 µm across 29 unique values.
- Mean: 153.91407509790372 µm; median: 161 µm; standard deviation: 26.623665670515258 µm.
- Constant within every patient: True.
- Patient-day groups with more than one thickness: 0.
- DESCRIPTIVE Pearson depth–thickness correlation: -0.049126170588878477; DESCRIPTIVE Spearman correlation: -0.12095543313465945.
These correlations do not establish causation.

## 11. Raw Spectral Quality-Control Figures

Figures 1–9 use no spectral preprocessing. Figure 10 uses raw spectra with percentile-based display clipping only; clipping changes visualization limits, not stored data. Visual patterns are not interpreted as proven causes.

| Figure | Name | PNG path | Data type | Selection rule | Display transformation | Notes |
|---:|---|---|---|---|---|---|
| 1 | `01_spectra_per_patient` | `02_audit/figures/01_spectra_per_patient.png` | raw metadata counts | All patient IDs sorted numerically; one bar per patient. | none | Median spectra count = 120; no balance classification is applied. |
| 2 | `02_analysis_days_per_patient` | `02_audit/figures/02_analysis_days_per_patient.png` | raw metadata counts | All patient IDs sorted numerically; analysis_day = 0 retained. | none | Median observed analysis-day count = 31. |
| 3 | `03_spectra_per_patient_day_distribution` | `02_audit/figures/03_spectra_per_patient_day_distribution.png` | raw metadata counts | All unique patient_id + analysis_day groups; integer-centered histogram. | none | Groups below/equal/above four spectra: 164/784/117; not validity labels. |
| 4 | `04_glucose_distribution` | `02_audit/figures/04_glucose_distribution.png` | raw metadata glucose values | All spectra; fixed 1 mmol/L bins with edges recorded in terminal output. | none | Histogram bin edges: [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0]; median = 8.8333333333333339; no clinical labels. |
| 5 | `05_patient_glucose_ranges` | `02_audit/figures/05_patient_glucose_ranges.png` | raw metadata glucose values | All patients sorted by numeric patient_id; horizontal minimum-to-maximum line and median marker. | none | No patient performance ranking is implied. |
| 6 | `06_collection_depth_distribution` | `02_audit/figures/06_collection_depth_distribution.png` | raw metadata collection-depth values | All exact collection_depth_um values sorted numerically. | none | Depth constant within patient verified from metadata: True; no causal interpretation. |
| 7 | `07_skin_thickness_distribution` | `02_audit/figures/07_skin_thickness_distribution.png` | raw metadata skin-thickness values | All exact skin_thickness_um values sorted numerically. | none | No biological causation is inferred. |
| 8 | `08_representative_raw_spectra_across_patients` | `02_audit/figures/08_representative_raw_spectra_across_patients.png` | raw Raman intensity | Ten unique rounded positions from sorted patient IDs; per patient, timestamp nearest median then smallest source_row on ties. | none | Selected source rows: [399, 1579, 3021, 3379, 110, 1699, 2905, 2537, 3686, 4048]; raw absolute intensities, no vertical offsets. |
| 9 | `09_same_patient_across_days` | `02_audit/figures/09_same_patient_across_days.png` | raw Raman intensity | Eligible patients have at least five observed days; patient closest to median unique-day count then smallest ID; up to six rounded observed-day positions; per day timestamp nearest median then smallest source_row on ties. | none | Selected analysis days: [1, 10, 17, 26, 35, 48]; glucose values (mmol/L): [8.866666666666669, 8.033333333333335, 17.16666666666667, 17.154545454545453, 13.366666666666672, 14.366666666666672]; raw same-patient across-day variation only. |
| 10 | `10_raw_spectral_heatmap` | `02_audit/figures/10_raw_spectral_heatmap.png` | raw Raman intensity | All 4341 spectra and all 940 Raman variables sorted by patient_id, analysis_day, timestamp_raw, source_row (ascending). | display clipping only: 1st percentile=8397.8146517954156; 99th percentile=43330.308272698916; raw data unchanged | PNG only to avoid an excessively large SVG; horizontal patient boundaries are shown. |

## 12. Similar-Glucose Across-Day Spectral Variability

Eligibility required the same patient, different analysis days, and absolute glucose difference ≤ 0.1 mmol/L. The threshold is PROVISIONAL and descriptive.

- `spectral_correlation`: Pearson correlation across all 940 raw Raman variables.
- `raw_RMSE`: `sqrt(mean((spectrum_A - spectrum_B)^2))`.
- `pair_mean_raw_intensity`: `0.5 * (mean(spectrum_A) + mean(spectrum_B))`.
- `normalized_RMSE_percent`: `100 * raw_RMSE / pair_mean_raw_intensity`.

- Same-patient candidate comparisons: 290627; qualifying pairs: 5233.
- Patients represented: 34 (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33, 34, 35); patients with zero pairs: 29.
- Absolute glucose difference: median 0.050000000000000711; range 0 to 0.099999999999999645 mmol/L.
- Absolute time difference: median 13.006041666666704; range 0.026759259259279133 to 64.930509259259225 days.
- Spectral correlation: median 0.99560148534246184; range 0.85113439542317249 to 0.99997312164978569.
- Raw RMSE: median 3405.5883594430079; range 117.68932568387572 to 25299.305337540853 raw-intensity units.
- Normalized RMSE: median 14.133688528286505; range 0.39318727764035655 to 81.593362868911882%.
- Lowest correlation: pair `P003850` (S002874 / S002904), 0.85113439542317249.
- Highest raw RMSE: pair `P003048` (S000604 / S000643), 25299.305337540853.
- Highest normalized RMSE: pair `P003811` (S002857 / S002944), 81.593362868911882%.

Across-day raw spectral variability was observed among qualifying pairs; normalized RMSE ranged from 0.39% to 81.59%, with a median of 14.13%. This does not prove glucose causation, calibration drift, or instrument instability.

## 13. Provisional Raw-Spectral Anomaly Flags

- Total triggered flag records: 539.
- Unique flagged spectra: 388 (8.938032711356831%); unflagged spectra: 3953.
- Patients with at least one flag: 19; maximum flags on one spectrum: 5.
- Count by flag type:
  - `contains_nan`: 0.
  - `contains_inf`: 0.
  - `all_zero`: 0.
  - `zero_variance`: 0.
  - `exact_duplicate`: 0.
  - `very_low_total_intensity`: 0.
  - `very_high_total_intensity`: 17.
  - `unusual_median_intensity`: 18.
  - `unusual_spectral_range`: 25.
  - `unusual_spectral_standard_deviation`: 19.
  - `large_single_point_jump`: 36.
  - `unusual_second_difference`: 327.
  - `possible_spike`: 94.
  - `unusual_endpoint_level_difference`: 3.
  - `possible_saturation`: 0.

All thresholds are provisional audit thresholds or fixed pattern checks, not final exclusion criteria. No spectrum was excluded; flagged spectra remain retained pending review. `possible_spike` does not prove a cosmic ray, `unusual_second_difference` does not prove corruption, `unusual_endpoint_level_difference` does not prove baseline drift, and `possible_saturation` is only a pattern flag.

PROVISIONAL: Patients 7, 11, and 2 had 121, 94, and 75 flagged spectra, respectively (not total flag records). This may reflect patient-specific spectral structure, acquisition characteristics, or noise patterns; the cause is UNRESOLVED.

## 14. Data-Leakage Risks

1. Multiple spectra belong to the same patient.
2. Multiple spectra belong to the same patient-day.
3. Collection depth and skin thickness are constant per patient.
4. Random spectrum-level splitting may place patient-specific characteristics in both training and test sets.
5. Preprocessing parameters learned globally before splitting may cause leakage.
6. Audit thresholds calculated from the full dataset must not automatically be reused inside final model evaluation.
7. Feature selection, PCA, scaling, PLS components, hyperparameter tuning, and preprocessing optimization must occur inside training folds only.

Primary validation must later use participant-disjoint evaluation. Day-independent evaluation should also be considered separately.

## 15. Verified Findings

- VERIFIED: The released dataset contains 4341 spectra from 35 patients.
- VERIFIED: Each spectrum contains 940 Raman variables on a common axis.
- VERIFIED: No NaN or Inf values were detected in the raw spectral array.
- VERIFIED: No exact duplicate, all-zero, or zero-variance spectra were detected.
- VERIFIED: The Raman axis is strictly increasing and uniformly spaced under the recorded tolerance.
- VERIFIED: Collection depth is constant within each patient in the released dataset.
- VERIFIED: Skin thickness is constant within each patient in the released dataset.
- VERIFIED: All 4341 spectra remain retained after Stage 1.

## 16. Provisional Findings

- PROVISIONAL: The glucose-similarity threshold is 0.1 mmol/L and is descriptive only.
- PROVISIONAL: The robust-z cutoff is 3.5.
- PROVISIONAL: Raw-spectral anomaly flags are review aids, not final exclusion criteria.
- PROVISIONAL: Fewer than 1% of spectra defines a sparsely represented numerical interval for this audit only.
- PROVISIONAL: Every data-driven QC threshold requires leakage review before any later reuse.

## 17. Unresolved Questions

- UNRESOLVED: Whether `analysis_day = 0` has a special protocol meaning.
- UNRESOLVED: Why global analysis-day label(s) 68 are absent.
- UNRESOLVED: Why source-row timestamp ordering is non-monotonic for patients 3, 21, 23.
- UNRESOLVED: Whether high second-difference flags in patients 7 and 11 reflect noise, patient-specific structure, or acquisition effects.
- UNRESOLVED: Whether any provisionally flagged spectra should later be excluded.
- UNRESOLVED: Whether preprocessing methods preserve glucose information while reducing patient/session variability.
- UNRESOLVED: How subject-independent performance compares with patient-specific performance.
- UNRESOLVED: Whether day-independent validation is feasible for all patients.
- UNRESOLVED: Whether collection depth should be stratified or adjusted in later modeling.

## 18. Stage 1 Limitations

- The released dataset was already filtered by the original authors; acquisitions removed before public release are unavailable.
- Raw spectral flags are data-driven and provisional, and manual spectral review is incomplete.
- No preprocessing sensitivity analysis or subject-independent model evaluation has been performed.
- No causal source of across-day variation has been identified.
- Reference glucose measurement error and physiological lag are not resolved by this dataset audit.

## 19. Recommendation for Stage 2

Recommend only **Stage 2: Freeze eligibility and exclusion rules**.

1. Review provisionally flagged spectra visually.
2. Determine whether any exclusion criterion is scientifically defensible.
3. Define each exclusion rule mathematically.
4. Preserve `spectrum_id`, `source_row`, reason, reviewer decision, and final status.
5. Separate structural invalidity, acquisition-quality concerns, and extreme but potentially valid biological or spectral observations.
6. Decide whether exclusions are fixed before validation.
7. Fit any data-derived QC rule within training data when required to avoid leakage.
8. Do not begin preprocessing or modeling until Stage 2 is approved.

## 20. Stage 1 Approval Checklist

- [x] Raw source files preserved
- [x] `Xfilt` structure verified
- [x] Raw extraction completed
- [x] Traceability preserved
- [x] Dimensions aligned
- [x] Data-integrity checks completed
- [x] Patient/day hierarchy audited
- [x] Glucose distribution audited
- [x] Collection depth audited
- [x] Skin thickness audited
- [x] Raw QC figures created
- [x] Similar-glucose across-day analysis completed
- [x] Provisional anomaly flags created
- [x] No spectra excluded
- [x] No preprocessing performed
- [x] No train/test split created
- [x] No model fitted

### Report Provenance

- Report generation script: `08_code/11_compile_audit_report.py`.
- Report generation date and time: `2026-08-04T13:56:48.320313+09:00`.
- Final report SHA-256: stored after report creation in `02_audit/audit_report.sha256`.
- Input files and SHA-256 hashes:
  - `01_raw_extracted/metadata.csv` — `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`
  - `01_raw_extracted/spectra.npy` — `eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d`
  - `01_raw_extracted/raman_axis.npy` — `883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c`
  - `02_audit/dataset_summary.csv` — `1f71b1a4c8fc8791276d118bb34c672f89305ee22c36a1913377550ef59fd031`
  - `02_audit/patient_summary.csv` — `07ef92f676aa59ae3a425ae5a1eda2411001e316003fb14699d36ecf22e15af7`
  - `02_audit/measurement_summary.csv` — `711eb80b281febad0605394f5f1f344faa60fd57bfd1c258e8f405b6948c79ed`
  - `02_audit/clinical_metadata_summary.csv` — `539d34d9539a2bb7249dea5f4f3e613f988cc3e45eaf28027b58e96ac97be7ac`
  - `02_audit/patient_clinical_summary.csv` — `fe4daeb06344c4242b797927069ed57af39b034e71d9656420aca9c9a84e477f`
  - `02_audit/collection_depth_summary.csv` — `bb2e94cea9b4f919e981757d7ad2887c3b62a48d41bbb55b065e06fcb366b9fb`
  - `02_audit/skin_thickness_summary.csv` — `1f834caf9a9dfc1c6eb630c7212dd9c64a828d748071fae291e964a9fb64550e`
  - `02_audit/raw_qc_figure_manifest.csv` — `b6a82f5d49cdb290b2bd46579d8625ebe1ff3b1a84d6ecf08232a210f4585cf5`
  - `02_audit/similar_glucose_pairs.csv` — `6801a35cbb59aed53ba67d9bac16f2b6a3e09614f010e6c69e886b88877a0e50`
  - `02_audit/similar_glucose_pair_summary.csv` — `629f637d6f9f0ac89a76ea7b95649bdceb2c9455d6b76a9e8e454d3537ec42a5`
  - `02_audit/raw_spectral_qc_metrics.csv` — `0081ad9a171bf9a1888582e96f23b3cdfd3cc6df22122207b57a6988004bd547`
  - `02_audit/raw_spectral_qc_thresholds.csv` — `88af211bad5f16889e9dc25da210c63035f03ae7eeca953cd560bd40d05c49c1`
  - `02_audit/audit_flags.csv` — `f8ce7c186cc1059ce49caeefbe8c0c2047c4b9e5ea00a237afe3be81f3bb90ed`
  - `02_audit/flagged_spectra_summary.csv` — `a9eaf39016c9dda5079990049a83fbd774a36a0207dad3cca6839a12ed5ab398`
  - `00_source/pone.0197134.s005.mat` — `be546cc04a5eb8d5277be5b0d4db19d8b7af6c61ebff6e67ced4c4a41271445a`
  - `00_source/pone.0197134.s004.pdf` — `6d787fae78afe4befae80dd75a9a8262eec8e7819c9966796620d9967059be88`
  - `00_source/file.pdf` — `be8b7440d3c59b39adfdaf27ddead1c59f780dcbdfd5d5e254832380dc3ac79b`
  - `02_audit/figures/01_spectra_per_patient.png` — `72d9cc5b01335f0e878105045ec6fd0a43effa97501b77e2bca8c814ced44b90`
  - `02_audit/figures/01_spectra_per_patient.svg` — `9487654bf4e817face620b03451fd4b5aa8e725500de7a2fae0f781ebb4981ed`
  - `02_audit/figures/02_analysis_days_per_patient.png` — `efbe1868eab4daa4b1715d23515c920a29635a765123d01ecd275e7663956fc5`
  - `02_audit/figures/02_analysis_days_per_patient.svg` — `f5c388141f8716f70c1b725b9d9b7f09d5e7e38773d279aa9cf0863413a13af3`
  - `02_audit/figures/03_spectra_per_patient_day_distribution.png` — `8d5d62d825228c90061aa8cf26f62fb9a6b0e2f1b02d2589a6c09210f462a432`
  - `02_audit/figures/03_spectra_per_patient_day_distribution.svg` — `b980851f55fbc0625a39811b07f00c71d9fc6f47a4eabe1b2297a090037e9de5`
  - `02_audit/figures/04_glucose_distribution.png` — `7ae0fb24e60bd213b3dd89ed00bce7c3c19c053b6ae08b07d98e14a506be3ef7`
  - `02_audit/figures/04_glucose_distribution.svg` — `782231dc59a2d3145b5eb66b1089d666948aab50de8c1cd0b6666d86d823cabf`
  - `02_audit/figures/05_patient_glucose_ranges.png` — `0f351f0b8c126825d6b87c242c439cd6829e2444dae9320180f3104dd87bd39f`
  - `02_audit/figures/05_patient_glucose_ranges.svg` — `6e4bf7dad994338c32c7f9264ce0d7d8bbdde1466fc008b369a3c5440eb65633`
  - `02_audit/figures/06_collection_depth_distribution.png` — `2b85c9f664d977949b949ae4715c45e0be752934e06b839302dca432a93a3d14`
  - `02_audit/figures/06_collection_depth_distribution.svg` — `8e5390b173e3a8c39428a4ffc376046ca0677fe5ca51fffebc62da4f516c1e8f`
  - `02_audit/figures/07_skin_thickness_distribution.png` — `84d30b9d995f9599a040e91bf9a62b8f61493a6795d6e8ad9a77dab599aaf154`
  - `02_audit/figures/07_skin_thickness_distribution.svg` — `b5081fe8501b4fee7069d398e9d2ee2da13a5c3816471d90ee5b360ca9b05207`
  - `02_audit/figures/08_representative_raw_spectra_across_patients.png` — `dbe25582b5ca5ca2c967f68841689af136e44867d3338c7795ea4d3389531384`
  - `02_audit/figures/08_representative_raw_spectra_across_patients.svg` — `cd7a38602f93bcf8ca899cb7ae18d57b528f70894720c84a651ca36d620dad62`
  - `02_audit/figures/09_same_patient_across_days.png` — `99e50ffcbb54a5bb8fbc9291b72a81df28d8b15085f4466fb27b1d97af2f3f2a`
  - `02_audit/figures/09_same_patient_across_days.svg` — `39d57c5ad2afffb0bdfddb7d8d59918aa485a2d711da4f42b90e46c72adb363c`
  - `02_audit/figures/10_raw_spectral_heatmap.png` — `61df27a0cba6ac18a794baa7b93f0569db8b00098cb1d2f2154e24566bc4b5a9`
