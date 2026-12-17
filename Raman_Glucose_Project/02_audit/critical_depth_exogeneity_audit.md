# Critical Depth Definition and Exogeneity Audit

## Scope and source boundary

This is a documentation and methodology audit only. No model was run, no new statistical analysis was performed, and no Phase A outer-test glucose values, predictions, or performance relationships were inspected or calculated. Frozen Phase A and Phase B files were treated as read-only.

Sources reviewed under `00_source/`:

- `file.pdf` - Lundsgaard-Nielsen et al. (2018), *Critical-depth Raman spectroscopy enables home-use non-invasive glucose monitoring*, 11 PDF pages. SHA-256: `be8b7440d3c59b39adfdaf27ddead1c59f780dcbdfd5d5e254832380dc3ac79b`.
- `pone.0197134.s004.pdf` - S2 Appendix, *Description of data fields in S1 Dataset*, 2 PDF pages. SHA-256: `6d787fae78afe4befae80dd75a9a8262eec8e7819c9966796620d9967059be88`.

Depths are written as `um`, meaning micrometres, to keep the audit files ASCII-safe.

The primary paper refers to a ClinicalTrials.gov protocol and an S1 Appendix, but neither document is present in the local `00_source/` package. The paper describes S1 Appendix as a skin-model supplement. The exact individual CD-allocation algorithm therefore cannot be checked beyond the primary paper and locally available S2 Appendix.

## Executive conclusion

The source study uses Critical Depth (CD) in two related but methodologically distinct ways:

1. **Acquisition setting:** a patient-specific, fixed device focus/collection-depth setting below the skin-surface reference plane.
2. **Performance-qualified study choice:** a depth range judged favorable after comparing predictive performance across depth groups, followed by independent validation in a subset selected jointly by CD and ISUP.

The physical setting is documented as fixed for each patient, but the documents do not state how an individual patient was allocated to a particular setting, whether allocation was randomized, or whether an individual setting was derived from that patient's skin thickness. In contrast, the study-level designation of an optimal depth range and the reported independent-validation subset were explicitly informed by predictive-performance evidence. The most supportable overall classification is therefore **PARTIALLY PERFORMANCE-INFORMED**, not fully exogenous.

## Answers to the audit questions

### 1. What is the exact definition of Critical Depth?

**Explicit primary-paper statement:** In the Instrumentation section, CD is the confocal device's focus/collection depth below the skin surface. It is controlled by changing the distance between the probe lens and the hand's reference plane (`file.pdf`, PDF p. 3, Instrumentation; Fig. 1). The Abstract describes the intended tissue region as interstitial fluid below the stratum corneum (SC) and above underlying adipose tissue (`file.pdf`, PDF p. 1, Abstract).

**Supplementary evidence:** S2 Appendix defines `Xfilt.Settings` as the device setting for collection depth in micrometres and `Xfilt.Skin` as thenar SC thickness in micrometres (`pone.0197134.s004.pdf`, PDF p. 2).

**Cautious methodological interpretation:** `collection_depth_um` is best understood as the configured confocal focus/collection-depth setting, not as a direct measurement of the exact anatomical origin of every detected Raman photon. The paper's simulations show a distributed signal-acquisition volume that changes with depth (`file.pdf`, PDF pp. 3-4, Fig. 2).

### 2. At what stage of the source-study workflow was CD determined?

**Explicit primary-paper statement:** The Study protocol says that the device CD was fixed for each patient and remained within 140-320 um (`file.pdf`, PDF p. 4, Study protocol). This places the patient-level device setting at or before spectral acquisition for that patient's home-study measurements.

**Explicit primary-paper statement:** After data capture and model-based evaluation, the Results compare three depth groups, describe the CD-ISUP relationship, and select 250-300 um as an optimal collection-depth range for the subsequent study (`file.pdf`, PDF p. 6, Results; Fig. 3).

**Cautious methodological interpretation:** There are therefore two stages: an acquisition-stage fixed setting for each patient, and a later analysis-stage performance qualification of depth ranges. The paper does not provide a chronological, reproducible algorithm for assigning each patient's exact acquisition setting.

### 3. Was CD assigned independently for each patient?

**Explicit primary-paper statement:** CD was "fixed for each patient" (`file.pdf`, PDF p. 4, Study protocol).

**Cautious methodological interpretation:** This supports a patient-level constant setting, but not a claim that each patient's CD was independently optimized. The paper does not report random allocation, an allocation schedule, concealment, or a formula linking an individual patient's SC thickness to CD. It also does not state that each patient's predictive results were used to retune that same patient's CD.

### 4. What measurements or criteria were used to determine CD?

The documents support several criteria, but at different levels:

- **Anatomical and optical rationale:** SC thickness at the thenar was measured by optical coherence tomography. The mean was reported as 166 +/- 40 um, and six patients with SC thickness greater than 206 um were excluded from subsequent data analysis (`file.pdf`, PDF p. 4, Study protocol).
- **Simulation:** Optical simulations at 150, 200, 250, and 300 um indicated that deeper settings collect a larger fraction of signal from below the SC (`file.pdf`, PDF pp. 3-4, Instrumentation; Fig. 2).
- **Signal-quality boundary:** 320 um was used as a depth limit because signal gradually deteriorated below that threshold (`file.pdf`, PDF p. 6, Results).
- **Predictive-performance comparison:** Three patient depth groups were evaluated using ISUP, and the paper reports a positive CD-ISUP association before choosing 250-300 um as optimal (`file.pdf`, PDF p. 6, Results; Fig. 3).
- **Performance-threshold support:** The ISUP threshold of 0.5 was supported by patient cross-validation results, the calibration-model regression vector, and comparison with a reference glucose-solution spectrum (`file.pdf`, PDF p. 6, Results; Fig. 3 caption).

The paper does **not** report an exact rule that maps any one patient's measured SC thickness or other baseline characteristic to that patient's exact `Settings` value.

### 5. Was prediction accuracy, correlation, ISUP, spectral quality, or another performance-related quantity used when choosing CD?

**Yes for the study-level depth choice.** The Introduction explicitly says that systematically studying the relationship between probing depth and prospective glucometer performance allowed the investigators to define a critical depth (`file.pdf`, PDF p. 2, Introduction). ISUP is a prediction-performance composite based on consensus error-grid zones A and B, MARD, slope, R-squared, and median reference glucose (`file.pdf`, PDF pp. 5-6, Data analysis, Eq. 1). The Results use ISUP by depth group, cross-validated results, regression-vector glucose similarity, and signal deterioration to support the acceptable threshold, upper depth boundary, and optimal 250-300 um range (`file.pdf`, PDF p. 6, Results; Fig. 3).

**Unresolved for the initial exact patient-level assignment.** The paper says the setting was fixed for each patient according to selection criteria in Results, but the Results do not state a reproducible per-patient allocation rule. The documents therefore do not prove that the original exact setting was independent of performance, nor do they prove that it was tuned from each patient's predictions.

### 6. Were patients grouped according to CD or candidate measurement depths?

**Yes.** The 35-patient analysis cohort was assigned to three depth ranges for analytical-performance determination: 140-200 um (`n = 14`), 240-270 um (`n = 12`), and 280-320 um (`n = 9`) (`file.pdf`, PDF p. 6, Results; Fig. 3 caption). The source does not state that these group assignments were randomized.

### 7. Was a final analysis or validation subset selected partly on predictive performance or ISUP?

**Yes.** Five days were independently validated in 15 patients who met both an ISUP criterion above 0.5 and a CD criterion within 240-320 um (`file.pdf`, PDF p. 6, Results). The Discussion again describes the reported independent validation as arising from selection on CD greater than 240 um and ISUP greater than 0.5 (`file.pdf`, PDF p. 8, Discussion).

This is explicit performance-conditioned subset selection. It does not show that the original CD setting for every patient was outcome-tuned, but it does show that the favorable CD range and final reported validation cohort were not selected independently of predictive performance.

### 8. How should `collection_depth_um` be classified?

**PARTIALLY PERFORMANCE-INFORMED.**

Rationale:

- The variable records a physical acquisition setting that was fixed for each patient.
- The exact individual allocation mechanism is not reported, so full exogeneity cannot be established.
- The paper explicitly used prediction-derived ISUP and related model evidence to compare depth ranges, designate an optimal range, and select the reported independent-validation subset.

This classification applies to its role in the published study workflow. It does not assert that every individual `collection_depth_um` value was directly optimized against that patient's prediction error.

### 9. What limitation does this create for later correlation between CD and patient-level prediction error?

For the full 35-patient cohort, a later CD-error correlation would be observational and vulnerable to confounding or design endogeneity: the source gives no random or otherwise demonstrably exogenous CD-allocation rule, and skin thickness affected cohort inclusion. It is not automatically circular merely because CD is a recorded acquisition setting.

Selection/circularity is a direct concern if the analysis is restricted to the published 15-patient validation subset, reuses the ISUP threshold, or otherwise conditions on the favorable depth/performance criteria, because that subset was selected jointly on CD and prediction-derived ISUP.

Accordingly, a later association cannot be interpreted as the causal effect of measurement depth on prediction error or as an unbiased estimate from randomly assigned depths. It may reflect acquisition depth, skin/anatomical differences, unreported allocation factors, model-derived selection, or conditioning on the favorable CD/ISUP subset.

## Permitted and prohibited uses in later Phase D

CD **may** be used later as:

- a recorded acquisition-setting descriptor;
- a pre-specified primary diagnostic variable for a non-causal observational association analysis;
- the basis of a clearly labeled descriptive association with locked patient-level errors, preferably using the full eligible cohort and accompanied by sensitivity analyses that expose the published depth grouping and any subset restriction;
- context for discussing optical plausibility together with SC thickness, without asserting causation.

CD **may not** be used later as:

- a randomized or proven exogenous exposure;
- an instrumental variable or causal identification device;
- evidence that changing depth alone will change prediction error;
- a basis for post hoc patient exclusion, model selection, threshold optimization, or favorable-subset reporting;
- justification for treating the 15-patient CD/ISUP-selected validation subset as representative of all 35 patients.

Any Phase D use should preserve the distinction between the raw device setting and the source paper's performance-qualified designation of an "optimal" depth range.

FINAL CONSERVATIVE CLASSIFICATION: **PARTIALLY PERFORMANCE-INFORMED**
