"""Standalone caption authority for v2. No new performance calculation."""
from bindings import tab

PHASE_B = "Phase B deliberately permits patient overlap in a spectrum-level split. It is a subject-leakage stress test, not an estimate of generalization to unseen patients."
PHASE_C = "Phase C is an approximate original-style patient-specific temporal benchmark. It is neither an exact reproduction nor an unseen-patient evaluation."
POST = "These comparisons are post-hoc and descriptive because the original outcomes were already known. Each procedure is compared only with its own locked comparator. No new confidence intervals or significance tests are calculated."
EXTERNAL = "This is independent external methodological replication, not model transfer or Phase C replication. EXT-PD holds participants disjoint; EXT-SL is an intentional participant-stratified spectrum-level same-participant leakage stress test, not an estimate of generalization to unseen participants. The contrast concerns complete evaluation procedures, including tuning, rather than the causal effect of overlap alone. Same-participant effects may include identity and same-session similarity. One glucose reference per participant cannot establish within-person tracking, repeated-day or longitudinal performance. Display units are mmol/L using the frozen mg/dL ÷ 18.0 conversion; original mg/dL values remain in the plotting tables."
UNCERTAINTY = "These conditional participant-bootstrap intervals use frozen repeated-CV predictions. They do not capture full training, tuning or new-cohort variability, and nominal population coverage is not established."

TITLES={
"F01":"Study design and evidence dependencies",
"F02":"Raw spectra, dataset structure and quality control",
"F03":"Within-task headline errors and mean baselines",
"F04":"Predicted versus reference glucose",
"F05":"Inner-selection scores and locked outer-fold choices",
"F06":"Controlled patient-overlap severity",
"F07":"Patient-specific spectral fingerprint",
"F08":"Independent external methodological replication",
"F09":"Phase C temporal design, errors and validation observations",
"F10":"Selected PLS coefficient concordance",
"F11":"Frozen representative raw Raman spectra",
"F12":"Preprocessing pathways and train-only fitting",
"F13":"Stored patient errors under Phase A and Phase B",
"F14":"Stored Validation Optimism Gap bootstrap distributions",
"F15":"Collection depth and Phase A patient error",
"F16":"External per-participant errors"}

CHANGES={
"F01":"Aligned equal phase boxes and vertical branch arrows; explicit raw-dataset, Phase A error and Phase B fixed-probe dependencies.",
"F02":"Compact QC layout, glucose-summary symbol key, spectrum-level summary scope and 388/8.9% retained-flag annotation.",
"F03":"Complete per-panel marker keys; scoped the post-hoc Phase B comparator caveat to F03 only.",
"F04":"Removed global title and comparator caveat; retained all frozen pairs and square -10 to 35 mmol/L scales.",
"F05":"Ten authenticated selected-cell outlines, shared full-range linear color scale and separate invalid marks.",
"F06":"Compact title-free two-panel repeat display; moved prose to caption.",
"F07":"Unconnected patient markers, stored row-normalized matrix and both authenticated accuracy weightings.",
"F08":"Explicit 180 training spectra per outer fold; separated training budget from evaluated cohort size.",
"F09":"Companion panels A–B and C–E; preserved all 33 pairs and auxiliary sequences; single-task post-hoc wording.",
"F10":"Title-free fold panels; stored concordance annotations moved to caption.",
"F11":"Compact 5 × 2 grid preserving all ten frozen examples and all raw channels.",
"F12":"Title-free preprocessing schematic with retained no-data tag.",
"F13":"Compact 35-row paired layout with shared patient labels; measured final dimensions.",
"F14":"No in-axes estimate/CI boxes; preserved histogram bins and rules with numeric estimates in caption.",
"F15":"Caption notes nine patients at 250 µm; stored coordinates and observational interpretation retained.",
"F16":"Compact 45-row paired layout, original numbering, authenticated V17 exclusion and stored unit conversion."
}

def captions(a):
    rs=tab("F03","headline_and_own_baseline")
    ds="; ".join("Phase "+p+" "+", ".join(f"{float(r['stored_procedure_minus_baseline']):+.3f}" for r in rs if r["phase"]==p) for p in "ABC")
    ann=tab("F14","stored_point_and_ci")
    h="; ".join("PB-"+r["metric"].upper()+f" {float(r['point_estimate_mmol_L']):.3f} (95% CI {float(r['ci_lower_mmol_L']):.3f} to {float(r['ci_upper_mmol_L']):.3f})" for r in ann)
    ext=tab("F08","external_stored_harmonization")
    def q(k,endpoint): return float(next(r["mmol_L"] for r in ext if r["metric"]==k and r["regime"]=="conditional_ci" and r["endpoint"]==endpoint))
    hd=tab("F10","stored_concordance")[0]
    dp=tab("F15","stored_primary_annotation")[0]
    extd="; ".join(g+": "+", ".join(f"{float(r['mmol_L']):.3f}" for r in ext if r["analysis"]==g and r["regime"]=="contrast") for g in ["Primary","Matched training count","Provenance exclusion"])
    c={
    "F01":("The original public Raman dataset supports the participant-disjoint Phase A evaluation, the spectrum-level Phase B patient-overlap stress test and the Phase C temporal calibration benchmark. "
           "Phase B permits the same patient to contribute distinct spectra to training and testing. The fingerprint analysis uses raw spectra; the observational collection-depth diagnostic uses Phase A patient errors. "
           "The controlled-overlap analysis uses the original cohort and its own controlled folds. Its fixed probe, PP02_SG15P1_SNV_MC__RIDGE_A0001, was the common selected candidate across all five Phase B outer folds. "
           "Later locked post-hoc mean baselines are distinct from the original analyses. A separately sourced wrist dataset supports independent external methodological replication, not model transfer or Phase C replication. "+PHASE_B+" "+PHASE_C),
    "F02":("A, spectrum-weighted arithmetic mean and one sample standard deviation across all 4,341 raw spectra at all 940 channels. The band shows variability across spectra, not a confidence interval or independent-participant uncertainty. "
           "B and C, stored spectrum and observed-day counts for all 35 patients. D, each patient’s glucose summary describes that patient’s spectra. Gray ranges show the minimum and maximum, navy bars the interquartile range (IQR), and outlined amber dots the median. "
           f"Raw intensities are unnormalized, unsmoothed, unshifted and not baseline-corrected. The original QC found no nonfinite, exact duplicate, all-zero or zero-variance raw spectra. {a['f02_flags']} spectra ({a['f02_percent_display']}) received provisional anomaly flags and all were retained. No biochemical or glucose-band assignment is implied."),
    "F03":("A, participant-disjoint Phase A versus its outer-development global training mean; B, spectrum-level Phase B versus patient-specific outer-development means; C, Phase C versus each patient’s calibration-only mean. "
           "Selected procedures are marked by navy circles, red squares and green triangles, respectively; outlined amber diamonds denote their own mean baselines. "
           f"Stored procedure-minus-comparator differences (PB-MAE, PB-RMSE; mmol/L) are {ds}. "
           +POST+" For the Phase B comparator, each spectrum contributes to development in four folds and testing in one fold. Each prediction excludes all targets in its own test fold and uses only that patient’s remaining spectra. Global outcome blinding was neither present nor claimed for this comparator. "
           +PHASE_B+" "+PHASE_C+" These panels do not support causal ranking across tasks."),
    "F04":("A, participant-disjoint Phase A; B, spectrum-level Phase B with patient overlap. Each panel retains all 4,341 frozen prediction/reference pairs at their original coordinates. Both square axes span −10 to 35 mmol/L with 5 mmol/L ticks and equal x/y scales. The outlined amber diagonal is the identity line, not a fitted regression. "
           +PHASE_B+" The comparison concerns complete selected procedures, not an isolated causal identity effect."),
    "F05":("A and B show stored inner patient-balanced MAE (PB-MAE) for 129 eligible preprocessing-model candidates and five outer folds in each phase. Rows follow the frozen joint registry. The shared linear color scale covers the full valid score range without a cap; gray crosses mark invalid or missing scores, not zeros. "
           "One outlined cell per outer fold marks the saved, locked selection. Phase A selected five distinct configurations, including Dummy mean in fold 1; Phase B selected the same PP02–SNV–Ridge configuration in all five folds. "
           "Phase A averages 28 development-patient records, each held out once across four inner folds. Phase B averages 140 patient-fold records from 35 patients appearing in each of four inner folds, not 140 independent patients. These inner scores address different tasks and are not interchangeable. "+PHASE_B),
    "F06":("A, PB-MAE; B, PB-RMSE. Thin gray lines show all ten stored repeats of the fixed-probe analysis; navy lines and bands show stored means and ±1 repeat SD, not confidence intervals. "
           "Severity k = 0–7 varies same-patient exposure while keeping probe/test spectra fixed and controlling training-set size. There is no sample or same-day overlap. This descriptive sensitivity analysis changes training composition under one fixed candidate; it is not the frozen Phase A-minus-Phase B gap or a universal causal estimate."),
    "F07":("A, stored mean within- and between-patient similarities for all 35 patients, displayed as unconnected markers because patient ID is categorical. B, the stored identification matrix from 1,065 patient-days, with true patients on rows and predicted patients on columns. Percentages are normalized within each true patient. "
           f"Top-1 patient-macro accuracy ({a['f07_accuracy']['patient_macro_top1_identification_accuracy']:.3f}) gives patients equal weight. Pooled patient-day accuracy ({a['f07_accuracy']['pooled_patient_day_top1_accuracy']:.3f}) gives patient-days equal weight. "
           "The structure is descriptive evidence of patient specificity, not proof of a glucose shortcut or its biological/device origin."),
    "F08":("A, PB-MAE; B, PB-RMSE for OSF V32D4 wrist spectra. Primary and matched-count analyses evaluate 45 participants and 353 spectra. The matched training budget is 180 training spectra per outer fold, not the number evaluated. Provenance exclusion evaluates 37 participants and 290 spectra. Gray connectors pair stored regime results, not uncertainty limits. "
           f"Stored EXT-PD minus EXT-SL differences (PB-MAE, PB-RMSE; mmol/L) are {extd}. Primary conditional 95% intervals are {q('D_MAE','lower'):.3f} to {q('D_MAE','upper'):.3f} for the PB-MAE difference and {q('D_RMSE','lower'):.3f} to {q('D_RMSE','upper'):.3f} for the PB-RMSE difference. Sensitivity rows are descriptive. "+UNCERTAINTY+" "+EXTERNAL),
    "F09":("Companion A–B: A, the first 25 observed days provide calibration, intervening observed days remain unused and the last five observed days provide validation. Observed days need not be consecutive calendar days. "
           "B, paired model and calibration-mean MAEs for all 33 eligible patients in fixed numeric order; patients 18 and 29 are ineligible. Companion C–E: stored validation observations for patients 27, 26 and 6, at ranks 9, 17 and 25 by stored Phase C MAE (ties resolved by numeric patient ID). "
           "This is an outcome-based post-hoc illustration, not prospective selection. Circles and triangles show stored reference and prediction values at discrete observation indices; the outlined amber line is the locked calibration mean. Dotted separators mark observed-day boundaries. No interpolation or continuous glucose trajectory is implied. The auxiliary overview retains all 33 patients. "+POST+" "+PHASE_C+" No tracking metric, correlation, patient-win count or clinical claim is added."),
    "F10":("A and B display the stored absolute PLS coefficients for outer folds 4 and 5, each normalized by its own maximum absolute coefficient. Both use SG(15,1), sixth-order EMSC and feature centering; fold 4 selected six components and fold 5 selected two. "
           f"Stored signed Pearson r = {float(hd['pearson_signed_coefficients']):.3f} and absolute-coefficient Spearman ρ = {float(hd['spearman_absolute_coefficients']):.3f}. "
           "The development cohorts, EMSC references and feature centers differ; the curves support positional description, not comparison of raw coefficient amplitudes or raw-intensity effects. This is not five-fold stability, biochemical attribution or a biomarker claim."),
    "F11":("A–J show the ten originally selected raw spectra, with patient and spectrum IDs on each panel. All 940 channels per spectrum are retained without offset, smoothing, normalization or baseline removal. Panel y-axis ranges may differ. The frozen selection used fixed positions among ordered patient IDs and within-patient timestamp-nearest-median examples; it was not based on favorable predictions. No biochemical band assignment or clinical interpretation is made."),
    "F12":("The four frozen preprocessing pathways retain all 940 variables. Savitzky–Golay (SG) uses window 15, order 1, derivative 0, delta 1.0 and interpolation mode. Standard normal variate (SNV) uses each spectrum’s sample SD; extended multiplicative scatter correction (EMSC) uses a sixth-order polynomial and a training-only reference. "
           "The EMSC reference, feature center and any model-specific scaler are fitted on the current training partition and held fixed for held-out application. Per-spectrum operations do not update shared fitted state. This schematic shows no transformed arrays or evidence of preprocessing performance."),
    "F13":("A, MAE; B, RMSE for all 35 original patients in fixed numeric order. Navy circles and red squares show stored outer-test errors for Phase A and Phase B, respectively. Gray connectors pair the same patient; they are not trajectories or uncertainty bars. "
           +PHASE_B+" The two complete selected procedures differ in validation and tuning context. No patient-win count, new difference summary or inference is calculated."),
    "F14":("A, PB-MAE gap; B, PB-RMSE gap. Each histogram preserves the 40 frozen equal-width bins and all 10,000 stored paired patient-bootstrap replicates of the Phase A-minus-Phase B Validation Optimism Gap. The last bin includes its upper edge. "
           f"The outlined amber rule marks the point estimate and dashed rules the 95% percentile CI boundaries: {h}, in mmol/L. "
           "Intervals condition on the frozen folds, selected models and locked predictions; they do not represent full retraining or tuning uncertainty. The gap compares complete procedures, not a causal decomposition of patient identity. "+PHASE_B),
    "F15":("All 35 frozen collection-depth/Phase A patient-MAE pairs are shown at their original coordinates without jitter. Nine patients share the 250 µm collection depth. "
           f"The stored primary Spearman ρ is {float(dp['spearman_rho']):.3f}, with two-sided Monte Carlo permutation p = {float(dp['p_value']):.3f} and patient-bootstrap 95% CI {float(dp['ci_lower']):.3f} to {float(dp['ci_upper']):.3f}. "
           "This partly performance-informed diagnostic is observational and potentially confounded. A near-null association does not establish the absence of a depth effect. No trend, smoothing or influence analysis is added."),
    "F16":("A, MAE; B, RMSE for all 45 eligible participants in the primary full-training external cohort. Pairs use the frozen participant IDs and stored five-repetition errors without re-averaging. Participant 17 (original ID V17) had no raw spectra. Participant numbers are not reassigned. "+EXTERNAL)
    }
    return {k:TITLES[k]+". "+s for k,s in c.items()}

AUX=("All eligible Phase C validation sequences. The nine-page auxiliary overview preserves all 33 eligible patients and all 666 stored observations in fixed patient and observation order. "
     "Circles and triangles are stored glucose references and predictions, the outlined amber line is the locked calibration mean, and dotted boundaries separate observed days. Observation indices are discrete; no interpolation or continuous time trace is implied. "+PHASE_C+" "+POST)
