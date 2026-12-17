# Frozen External-Replication Publication-Integration Protocol

Status: **FROZEN PROTOCOL — EXECUTION NOT AUTHORIZED**

## 1. Authority chain

Creation of this protocol was authorized only after exact SHA-256 authentication of the following files:

| Authority | SHA-256 | Governed role |
|---|---|---|
| `07_publication/external_replication_publication_integration_plan.md` | `cda32701d1328e0efcb16042dfdbb0dad25aaa913a92e21` | Primary publication-integration planning authority |
| `08_external_replication/OSF_V32D4_wrist_replication_v1/headline_metrics.json` | `4013ba8419703da6a692f8f6e259ad694d6eefcf76e73c3e3fe78c65275aeac6` | Canonical scientific results in mg/dL |
| `08_external_replication/OSF_V32D4_wrist_replication_v1/results_lock.sha256` | `6fd653b61a74cec60ec1cd37bf5ff1e7e660c33df085902383802fce2b693c06` | Frozen final-results membership and integrity |
| `07_publication/external_replication_osf_v32d4_wrist_publication_harmonization.json` | `2fc272594eb34abf8be73ea26abd11b18b96f835003a98e05ea9c40126d44929` | Frozen publication-display mmol/L values |

These exact authorities and hashes must be reauthenticated before every later gate. No alternate result source is permitted. Canonical scientific authority remains the stored mg/dL result. The frozen mmol/L harmonization is authorized only for publication display.

## 2. Fixed publication role and terminology

The integrated publication must preserve the central question: **whether same-patient spectrum-level validation produces more favorable Raman glucose estimates than participant-disjoint unseen-patient validation**.

OSF V32D4 Wrist is an **independent external methodological replication** of this validation-design question. It must never be called Phase E or a Phase C replication.

The following definitions are mandatory:

- **EXT-PD** is participant-disjoint unseen-participant evaluation.
- **EXT-SL** is an intentional participant-stratified spectrum-level same-participant leakage stress test and is not a valid estimate of unseen-participant generalization.
- The external D_MAE and D_RMSE contrasts compare complete evaluation procedures, including tuning, and are not causal estimates of patient overlap alone.
- Same-participant effects may contain participant identity plus same-session similarity.
- No Phase C, repeated-day, longitudinal, or within-person glucose-tracking claim is authorized.

## 3. Exact final manuscript insertion text

Only the text in this section is authorized for later insertion into a versioned manuscript copy. Headings and paragraph text are frozen exactly as written. The four bracketed publication-administration tokens in Section 3.5 are the only unresolved replacements and may not change scientific wording or expand permission beyond CC BY 4.0.

### 3.1 Methods

Subsection heading:

**Independent external methodological replication**

Insertion paragraph:

> We evaluated the validation-design question in the independently sourced OSF V32D4 dataset using raw in-vivo wrist Raman spectra. The external analysis followed a prospectively frozen, hash-authenticated protocol. EXT-PD used participant-disjoint evaluation and therefore assessed performance for unseen participants. EXT-SL used an intentional participant-stratified spectrum-level same-participant split as a leakage stress test and was not treated as an estimate of unseen-participant generalization. Both procedures used the frozen 200–1800 cm⁻¹ range, prespecified preprocessing and Ridge/PLS candidate registry, nested selection, and patient-balanced endpoint definitions. Exact within-participant/site duplicates were handled deterministically, conflicting cross-participant duplicate records were quarantined, and target-containing folder names were excluded from features and split logic. Conditional participant-bootstrap intervals followed the frozen external protocol. A matched-training-count sensitivity addressed unequal effective training counts, and a provenance-exclusion sensitivity omitted participants implicated in known provenance conflicts. Canonical external results were retained in mg/dL; deterministic division by 18.0 was used only to display corresponding mmol/L values alongside the original study.

The final manuscript must cross-reference the frozen external-replication protocols and the public OSF V32D4 dataset record without renaming this analysis Phase E or Phase C.

### 3.2 Results

Subsection heading:

**Independent external replication of validation-design sensitivity**

Insertion paragraphs:

> In the 45-participant, 353-spectrum primary external analysis, EXT-PD produced a PB-MAE of 54.075502573771196 mg/dL (3.004 mmol/L) and PB-RMSE of 70.80447449651439 mg/dL (3.934 mmol/L). EXT-SL produced a PB-MAE of 37.4457683370608 mg/dL (2.080 mmol/L) and PB-RMSE of 50.98312976712395 mg/dL (2.832 mmol/L). The prespecified procedural contrasts were D_MAE = 16.629734236710398 mg/dL (0.924 mmol/L; conditional 95% interval 10.217286144479983–23.101120630292307 mg/dL, 0.568–1.283 mmol/L) and D_RMSE = 19.82134472939044 mg/dL (1.101 mmol/L; conditional 95% interval 11.015518362377797–27.321928069699915 mg/dL, 0.612–1.518 mmol/L). These contrasts compare complete evaluation procedures, including tuning, and do not isolate a causal effect of participant overlap.

> The direction was preserved in the matched-training-count sensitivity (D_MAE 17.246456921360327 mg/dL [0.958 mmol/L]; D_RMSE 20.381468462081763 mg/dL [1.132 mmol/L]) and in the provenance-exclusion sensitivity involving 37 participants and 290 spectra (D_MAE 23.022736171269386 mg/dL [1.279 mmol/L]; D_RMSE 29.796347957157067 mg/dL [1.655 mmol/L]). These sensitivities are descriptive supporting evidence.

> These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established.

No significance language may be inferred from whether an interval crosses zero.

### 3.3 Discussion

Insertion paragraph:

> The independently sourced OSF V32D4 wrist analysis reproduced the same qualitative validation-design pattern: error estimates were more favorable under the intentional same-participant spectrum-level leakage stress test than under participant-disjoint evaluation. This external result strengthens the methodological conclusion that validation design materially affects apparent Raman glucose performance. It does not establish a pooled cross-dataset effect, an invariant effect size, or a causal effect of participant identity alone. EXT-PD and EXT-SL differed as complete evaluation procedures, including their tuning context, and same-participant effects may reflect both participant identity and same-session spectral similarity.

The original-dataset and external estimates must remain separate. The manuscript must not rank datasets, pool estimates, or describe a numerical cross-dataset difference.

### 3.4 Limitations

Insertion paragraph:

> The external dataset provides an independent methodological test but does not support Phase C, repeated-day, longitudinal, or within-person glucose-tracking claims. Repeated spectra can share acquisition-session characteristics; consequently, the EXT-SL advantage may include identity and same-session similarity. The external contrasts compare full evaluation procedures, including tuning, rather than identifying the causal contribution of patient overlap alone. The modest participant count, conditional nature of the bootstrap intervals, and quarantined provenance conflicts limit population-level generalization. The archive does not by itself establish biological participant non-overlap with every prior cohort, so “independent” refers to the separately sourced public dataset and prespecified external analysis rather than a verified registry-level identity linkage.

### 3.5 Data and Code Availability

Insertion paragraph:

> The OSF V32D4 dataset is publicly available under the verified CC BY 4.0 license [FINAL JOURNAL-SPECIFIC CITATION] [FINAL JOURNAL-SPECIFIC ATTRIBUTION] [FINAL ACCESS DATE]. The external analysis used raw in-vivo wrist Raman spectra under the frozen exclusion and deduplication rules. Its reproducibility chain comprises the frozen Part A and Part B protocols, governed execution source, authority manifest, stage locks, reference-free prediction locks, final results lock, canonical `headline_metrics.json`, and publication harmonization record. Canonical results are stored in mg/dL; mmol/L values are deterministic publication-only conversions using `mmol/L = mg/dL / 18.0`. Any dataset redistribution statement must use [FINAL JOURNAL-SPECIFIC REDISTRIBUTION WORDING] consistent with CC BY 4.0 and must not infer or grant permission beyond that verified license.

The four bracketed tokens may be replaced only with final journal-specific citation, attribution, access-date, and redistribution wording. Dataset license identification is resolved: CC BY 4.0 is verified. No replacement may modify scientific content, analysis interpretation, the authority chain, or the scope of permission.

## 4. Frozen Table 4 contract

### 4.1 Title

**Independent external replication of validation-design sensitivity in OSF V32D4 wrist spectra**

### 4.2 Exact schema and cell contents

The columns, in exact order, are:

1. Analysis set
2. Participants
3. Retained spectra
4. EXT-PD PB-MAE
5. EXT-PD PB-RMSE
6. EXT-SL PB-MAE
7. EXT-SL PB-RMSE
8. D_MAE
9. D_RMSE

The three rows, in exact order, and their authorized cell contents are:

| Analysis set | Participants | Retained spectra | EXT-PD PB-MAE | EXT-PD PB-RMSE | EXT-SL PB-MAE | EXT-SL PB-RMSE | D_MAE | D_RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary full-training | 45 | 353 | 3.004 (54.075502573771196) | 3.934 (70.80447449651439) | 2.080 (37.4457683370608) | 2.832 (50.98312976712395) | 0.924 (16.629734236710398); conditional 95% interval 0.568–1.283 (10.217286144479983–23.101120630292307) | 1.101 (19.82134472939044); conditional 95% interval 0.612–1.518 (11.015518362377797–27.321928069699915) |
| Matched-training-count sensitivity | 45 | 353 | 3.065 (55.16526036428765) | 4.000 (71.99205987196531) | 2.107 (37.91880344292732) | 2.867 (51.61059140988355) | 0.958 (17.246456921360327) | 1.132 (20.381468462081763) |
| Provenance-exclusion sensitivity | 37 | 290 | 3.201 (57.62020879037933) | 4.223 (76.01022017731934) | 1.922 (34.59747261910994) | 2.567 (46.21387222016227) | 1.279 (23.022736171269386) | 1.655 (29.796347957157067) |

Every metric cell uses publication-display mmol/L first and canonical mg/dL in parentheses. Table headers or the unit key must state exactly: **mmol/L (mg/dL)**. Machine-readable scientific authority remains in mg/dL. The renderer must copy these frozen values and must not calculate, convert, round, aggregate, or infer any value.

Only the primary D_MAE and D_RMSE cells contain their frozen conditional 95% intervals. The matched-training-count and provenance-exclusion rows are descriptive sensitivities and must not receive confidence intervals unless a new protocol separately authorizes them.

### 4.3 Exact mandatory Table 4 notes

The following note text is frozen exactly:

> EXT-PD is participant-disjoint unseen-participant evaluation. EXT-SL is an intentional participant-stratified spectrum-level same-participant leakage stress test and is not a valid estimate of unseen-participant generalization. D_MAE and D_RMSE compare complete evaluation procedures, including tuning, and are not causal estimates of patient overlap alone. These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established. mmol/L values are publication-only deterministic harmonizations obtained by division of canonical mg/dL values by 18.0; machine-readable scientific authority remains in mg/dL. No cross-dataset pooling or inference is authorized.

## 5. Fixed publication structure

- Table 4 is a new main table governed by Section 4.
- No new external figure is authorized.
- No supplementary Table S2 is authorized. Any later supplementary table requires a separate protocol and explicit authorization.
- No existing table, figure, manuscript, renderer, analysis artifact, protocol, or governed result may be edited during Table 4 implementation.

## 6. Protection of frozen publication artifacts

All previously frozen publication artifacts must remain byte-for-byte unchanged, including at minimum:

- Tables 1–3;
- Table S1;
- Figures 1–4;
- the COMPLETE_AND_LOCKED Predicted-vs-Reference figure and its governed files;
- every other already frozen publication artifact.

Later manuscript integration may occur only in a newly versioned manuscript copy under explicit authorization. It must not overwrite or modify any frozen manuscript or publication asset.

## 7. Scientific and interpretive prohibitions

Publication integration must not introduce:

- a cross-dataset numerical difference;
- a pooled estimate or pooled dataset;
- a combined confidence interval;
- a p-value;
- a meta-analysis;
- any cross-dataset inferential comparison;
- a claim that effect sizes are equivalent, quantitatively transportable, or generated by identical mechanisms;
- a causal estimate of patient overlap alone;
- a claim that EXT-SL estimates unseen-participant generalization;
- a Phase E label or Phase C-replication label;
- a repeated-day, longitudinal, or within-person glucose-tracking claim;
- a claim of clinical accuracy, diagnostic utility, prospective deployment readiness, or universal generalization across Raman systems, populations, or acquisition settings.

The same-participant effect may contain participant identity plus same-session similarity. Unit harmonization is descriptive only and does not make the two datasets a pooled or directly commensurate biological cohort.

No scientific value, metric, contrast, confidence interval, prediction, or model output may be recalculated during publication integration.

## 8. Dataset license boundary

The OSF V32D4 dataset license is verified as **CC BY 4.0**. License identification is not unresolved. Only final journal-specific citation, attribution, access-date, and redistribution wording remain administrative. Those items must comply with the verified license and may not infer or grant any additional permission.

## 9. Fail-closed execution gates

The mandatory sequence is:

**protocol audit/freeze → Table 4 renderer source creation → renderer source audit → Table 4 generation → Table 4 audit/freeze → versioned manuscript integration → final manuscript/publication audit**

No gate may begin until the preceding gate is complete, independently audited where specified, and separately authorized. Before each gate, all applicable authorities must be rehashed and matched exactly. Any missing authority, hash mismatch, unexpected existing output, unauthorized operation, schema difference, value difference, unit difference, label difference, note difference, or attempted modification of a protected artifact must stop execution before publication and produce no output.

Creation of this protocol executes none of these gates. It does not authorize a renderer, Table 4 generation, manuscript editing, or publication-package modification.

## 10. Unresolved administrative items

Only these items remain unresolved:

1. final journal-specific citation wording;
2. final journal-specific CC BY 4.0 attribution wording;
3. final access-date formatting;
4. final journal-specific redistribution wording consistent with CC BY 4.0.

They are publication-administration items only. They may not change a scientific result, number, unit, table cell, manuscript scientific statement, interpretation, restriction, authority, or permission boundary.

STOP. PROTOCOL FROZEN; EXECUTION NOT AUTHORIZED.
