# External-Replication Figure Protocol — Amendment 01

Status: **FROZEN GOVERNANCE AMENDMENT — RENDERER AND FIGURE NOT CREATED**

## 1. Authority and immutable relationship

This amendment supplements, but does not edit, replace, weaken, or otherwise modify, the frozen external-integration protocol and manuscript-assembly protocol. It overrides only their prior restriction against a new external-replication figure. Every other scientific, computational, interpretive, publication, access, and artifact-protection boundary remains mandatory and unchanged.

The following authorities were authenticated by exact raw-byte SHA-256 before creation of this amendment:

| Frozen authority | SHA-256 | Governed role |
|---|---|---|
| `02_audit/external_replication_publication_integration_protocol.md` | `ec9a3fa6f196c9cb7c45ecbf41252cffa344d86c339501ba16729ab88269b065` | External manuscript and Table 4 integration boundary |
| `02_audit/manuscript_assembly_protocol.md` | `2c32d70fe205147fef82bd4868d5f6b82c6e9bbea7f76e6b3eafd43c3737f9e1` | Manuscript structure, evidence, and asset-protection boundary |
| `08_external_replication/OSF_V32D4_wrist_replication_v1/headline_metrics.json` | `4013ba8419703da6a692f8f6e259ad694d6eefcf76e73c3e3fe78c65275aeac6` | Canonical scientific values in mg/dL |
| `07_publication/external_replication_osf_v32d4_wrist_publication_harmonization.json` | `2fc272594eb34abf8be73ea26abd11b18b96f835003a98e05ea9c40126d44929` | Frozen publication-display mmol/L values |
| `07_publication/tables/table_4_external_replication_validation_design.md` | `eff0ea8f224d1fb6a28a7b69bbda66aa44586a345364af7daba7c78925705221` | COMPLETE_AND_LOCKED tabular external summary |
| `02_audit/final_publication_figure_table_protocol.md` | `f2154bbd8dc286cd3a729e5c42bec4362a1963a49125f6fdbea05dcf3b2be8ee` | Original frozen publication-asset plan |
| `02_audit/final_publication_figure_table_protocol_amendment_01.md` | `b6b457908e4af7fc557068990be2d4a7d99de76004cf2b358169b0871c1049b5` | Additional-figure and artifact-reuse governance |

No alternate authority or value source is permitted. Every authority must be reauthenticated before any later renderer source is created or any render is attempted.

## 2. Narrow override

This amendment makes exactly one change to the frozen publication plan:

> Exactly one new main-manuscript external-replication summary figure is authorized.

Its scientific identity is exactly:

```text
EXTERNAL_REPLICATION_VALIDATION_DESIGN_SUMMARY
```

Its intended placement is **MAIN MANUSCRIPT**. Its final display number is **[UNRESOLVED]** until later manuscript figure numbering is separately frozen. It must not displace, renumber, replace, or modify any existing figure.

No second external figure, supplementary external figure, new table, or manuscript change is authorized by this amendment.

## 3. Exact two-panel scientific scope

The figure contains exactly two scientific panels:

- **Panel A — PB-MAE (mmol/L)**
- **Panel B — PB-RMSE (mmol/L)**

Each panel contains exactly these three analysis rows, in this order:

1. Primary full-training
2. Matched-training-count sensitivity
3. Provenance-exclusion sensitivity

For each row, the panel must display:

1. the exact stored EXT-PD point;
2. the exact stored EXT-SL point; and
3. one simple connector joining those two point positions.

The connector is display geometry only. It does not represent a continuum, fitted function, regression, trajectory, temporal change, dose response, causal pathway, uncertainty interval, or inferential comparison.

No cross-dataset point, original Phase A/B value, pooled value, model output, or other scientific mark may be added.

## 4. Frozen Panel A values

Panel A displays PB-MAE in mmol/L. The renderer must copy only the following frozen publication-display tokens:

| Analysis row | EXT-PD | EXT-SL | Authorized D_MAE text | Authorized primary conditional 95% interval text |
|---|---:|---:|---:|---:|
| Primary full-training | `3.004` | `2.080` | `0.924` | `0.568–1.283` |
| Matched-training-count sensitivity | `3.065` | `2.107` | `0.958` | Not authorized for this sensitivity row |
| Provenance-exclusion sensitivity | `3.201` | `1.922` | `1.279` | Not authorized for this sensitivity row |

The D_MAE tokens may be copied as textual annotations. No renderer may obtain them by subtraction. The primary conditional 95% interval token may be copied in the figure caption or as a textual annotation. It must not be calculated, transformed, regenerated, or depicted as point-estimate uncertainty for EXT-PD or EXT-SL.

## 5. Frozen Panel B values

Panel B displays PB-RMSE in mmol/L. The renderer must copy only the following frozen publication-display tokens:

| Analysis row | EXT-PD | EXT-SL | Authorized D_RMSE text | Authorized primary conditional 95% interval text |
|---|---:|---:|---:|---:|
| Primary full-training | `3.934` | `2.832` | `1.101` | `0.612–1.518` |
| Matched-training-count sensitivity | `4.000` | `2.867` | `1.132` | Not authorized for this sensitivity row |
| Provenance-exclusion sensitivity | `4.223` | `2.567` | `1.655` | Not authorized for this sensitivity row |

The D_RMSE tokens may be copied as textual annotations. No renderer may obtain them by subtraction. The primary conditional 95% interval token may be copied in the figure caption or as a textual annotation. It must not be calculated, transformed, regenerated, or depicted as point-estimate uncertainty for EXT-PD or EXT-SL.

## 6. Frozen labels and interpretation

These labels are mandatory wherever the figure or caption defines the procedures:

> **EXT-PD = participant-disjoint unseen-participant evaluation.**

> **EXT-SL = intentional participant-stratified spectrum-level same-participant leakage stress test; not a valid estimate of unseen-participant generalization.**

The figure and caption must preserve all of the following interpretations:

- the figure compares complete evaluation procedures, including tuning;
- D_MAE and D_RMSE are not causal estimates of patient overlap alone;
- same-participant effects may include participant identity plus same-session similarity;
- the matched-training-count and provenance-exclusion rows are descriptive sensitivities;
- no Phase C, repeated-day, longitudinal, or within-person claim is supported;
- no clinical-accuracy, diagnostic-utility, deployment-readiness, or universal-generalization claim is supported.

The primary conditional intervals carry this mandatory qualification:

> These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established.

## 7. Display and calculation boundaries

The future renderer may place the two stored points at their exact numeric positions and draw the authorized simple connector. This is display assembly only.

The renderer must not:

- subtract EXT-SL from EXT-PD;
- convert or round a value;
- calculate or regenerate D_MAE or D_RMSE;
- calculate, transform, regenerate, or reinterpret a confidence interval;
- calculate a metric, pooled result, summary, difference, ratio, percentage, slope, trend, correlation, regression, p-value, bootstrap, meta-analysis, or any other statistic;
- run preprocessing, fit/refit a model, generate a prediction, or access prediction-level or reference-level data;
- add confidence bars, uncertainty bands, significance symbols, fitted lines, trend lines, or regression annotations;
- display original-project Phase A/B/C/D values or any cross-dataset numerical comparison;
- produce a pooled cross-dataset result, combined confidence interval, or cross-dataset inference.

The only authorized scientific numeric tokens are those listed in Sections 4 and 5. Canonical external results remain governed in mg/dL; the figure uses only the already frozen publication-display mmol/L tokens.

## 8. Relationship to Table 4

Table 4 remains **COMPLETE_AND_LOCKED**, authoritative, and byte-for-byte unchanged. Its frozen file is `07_publication/tables/table_4_external_replication_validation_design.md` at SHA-256 `eff0ea8f224d1fb6a28a7b69bbda66aa44586a345364af7daba7c78925705221`.

The authorized figure complements Table 4. It does not replace, revise, supersede, summarize by new calculation, or modify Table 4. Any apparent visual separation between points must be interpreted only through the stored D_MAE and D_RMSE tokens and the mandatory procedural-contrast qualification.

## 9. Existing publication-asset protection

All existing frozen publication artifacts must remain byte-for-byte unchanged, including at minimum:

- Tables 1–4 and Table S1;
- Figures 1–4 and their sidecars;
- the COMPLETE_AND_LOCKED Predicted-vs-Reference figure and sidecar;
- the authorized representative raw-spectra artifacts and provenance;
- every frozen manuscript/publication protocol and amendment;
- every existing renderer source, analysis artifact, result, lock, manifest, and other governed publication artifact.

The future renderer must refuse overwrite and must write only separately frozen output paths. No existing asset may be moved, renamed, renumbered, recreated, edited, normalized, replaced, or deleted.

## 10. Future output contract

A later separately authorized renderer must publish exactly these formats for the single scientific identity:

- PDF;
- SVG;
- PNG;
- one SHA-256 sidecar governing the rendered outputs and the separately audited renderer source as specified by its later source contract.

The final output basename/path, physical dimensions, resolution, typography, colors, marker forms, panel arrangement, axis limits/ticks, D-token placement, primary-interval placement, and final figure number are **[UNRESOLVED]** display/governance details. A later renderer-source specification must freeze them without changing any scientific token or interpretation in this amendment.

No DOCX, XLSX, table, supplementary table, manuscript file, or additional figure is authorized.

## 11. Amendment operation record

| Operation | Value |
|---|---:|
| New figure authorized | 1 |
| Renderer sources created | 0 |
| Figures created | 0 |
| Tables created or modified | 0 |
| Existing publication artifacts modified | 0 |
| Metrics or differences calculated | 0 |
| Confidence intervals calculated | 0 |
| Models/preprocessing/predictions executed | 0 |
| Bootstraps or statistical inferences executed | 0 |
| Cross-dataset calculations executed | 0 |

## 12. Fail-closed execution gates

The mandatory sequence is:

**amendment audit/freeze → figure renderer source creation → renderer source audit → figure generation → figure visual/scientific audit and freeze → manuscript-assembly protocol reconciliation → manuscript drafting**

No gate may begin until the preceding gate is complete, independently audited where specified, and separately authorized. Every later gate must authenticate this amendment and all applicable upstream authorities. Any hash mismatch, value difference, label difference, unauthorized calculation, unexpected output, overwrite condition, or attempted modification of a protected artifact must stop before publication and produce no governed figure.

Creation of this amendment executes none of the later gates.

STOP. AMENDMENT FROZEN; RENDERER AND FIGURE NOT CREATED.
