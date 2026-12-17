# Final Cross-Phase Frozen-Result Synthesis

FROZEN-RESULT SYNTHESIS ONLY — no new statistic or metric was calculated.

**Phase A:** True participant-disjoint / unseen-patient evaluation.

**Phase B:** Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

**Phase C:** Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

**Common-33:** DESCRIPTIVE SENSITIVITY ANALYSIS ONLY

**Phase D:** Observational, diagnostic, non-causal.

## Frozen Phase A headline metrics

| Metric | Frozen point estimate | Frozen 95% interval |
|---|---:|---:|
| PB-MAE | 3.4515890927376183 | [3.1342941877389054, 3.791128818196817] |
| PB-RMSE | 4.430578182248001 | [4.000545773352847, 4.860323004764722] |
| Mean patient bias | -0.4821647190065892 | [-1.2367031504291106, 0.2571283016580346] |
| Pooled MAE | 3.4393373676431707 | — |
| Pooled RMSE | 4.406461936392549 | — |

## Frozen Phase B headline metrics

| Metric | Frozen point estimate | Frozen 95% interval |
|---|---:|---:|
| PB-MAE | 2.322708839210933 | [2.190009105376268, 2.464800221701025] |
| PB-RMSE | 3.0410882870698015 | [2.8663985328789083, 3.2224005688611945] |
| Mean patient bias | -0.011426415060929661 | [-0.1413270054905143, 0.13090773980993817] |
| Pooled MAE | 2.3109535303564113 | — |
| Pooled RMSE | 3.0216213054177685 | — |

## Existing frozen Phase A-minus-Phase B Validation Optimism Gap

This result is copied exactly from the frozen Phase B authority and was not recomputed.

| Frozen gap | Point estimate | Frozen paired 95% interval |
|---|---:|---:|
| MAE | 1.128880253526685 | [0.8514306094836461, 1.4335569662823646] |
| RMSE | 1.3894898951781998 | [1.0316225836381392, 1.764106488117472] |

## Common-33 descriptive sensitivity values

No common-33 value was reaggregated by this synthesis.

| Frozen regime | PB-MAE | PB-RMSE | Mean patient bias |
|---|---:|---:|---:|
| Phase A common-33 | 3.4540751404694596 | 4.438040316564667 | -0.48136088881228345 |
| Phase B common-33 | 2.2908862220683446 | 3.0084452196696656 | -0.03092044968343337 |

## Frozen Phase C point estimates

| Metric | Frozen point estimate |
|---|---:|
| PB-MAE | 2.5060477729346413 |
| PB-RMSE | 3.4286989736043036 |
| Mean patient bias | 0.024433608802243233 |

## Frozen Phase D primary diagnostic result

The displayed diagnostic was copied from the frozen Phase D authority and was not reanalyzed.

- Analysis population: FULL_35_PATIENT_PHASE_A_COHORT
- Diagnostic variable: collection_depth_um
- Outcome: mae_mmol_L
- Frozen Spearman rho: -0.010180012799630343
- Frozen two-sided Monte Carlo p-value: 0.9548904510954891
- Frozen bootstrap 95% interval for rho: [-0.39724488528583346, 0.37952082269208265]

## Allowed scientific interpretation

- Phase A represents participant-disjoint unseen-patient generalization.
- Phase B is an intentional same-patient spectrum-level leakage stress test.
- Phase C is a patient-specific temporal benchmark after historical calibration.
- The common-33 values are descriptive sensitivity results only.
- Phase D is an observational diagnostic analysis and is not causal evidence.

## Interpretation restrictions

- The validation regimes are not identical prediction tasks and are not exchangeable.
- No inferential A-C or B-C comparison is authorized or calculated.
- Lower Phase C error must not be interpreted as unseen-patient superiority.
- The Phase D null result does not prove that collection depth is irrelevant.
- No clinical-readiness, causal-mechanism, or universal-superiority claim is authorized.

No new statistic, metric, confidence interval, p-value, bootstrap, permutation, correlation, cross-phase difference, or optimism gap was calculated.
