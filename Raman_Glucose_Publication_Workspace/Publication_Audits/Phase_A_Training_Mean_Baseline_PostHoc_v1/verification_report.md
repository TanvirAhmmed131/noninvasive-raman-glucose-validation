# Post-hoc Phase A Training-Mean Baseline Verification

Status: COMPLETE_AND_LOCKED, conditional on the accompanying valid final results lock.

This is a disclosed post-hoc analysis after original results and exploratory estimates were known. It is not prospective preregistration or complete historical target blinding. No original scientific result was recalculated or changed.

## Authorized results (unrounded, mmol/L)

| Endpoint | Training-mean baseline | Original Phase A (stored) | Phase A minus baseline |
|---|---:|---:|---:|
| PB-MAE | 3.340158622068491 | 3.4515890927376183 | 0.11143047066912715 |
| PB-RMSE | 4.2053998255778815 | 4.430578182248001 | 0.22517835667011976 |

Positive differences mean higher original Phase A error.

## Verification

- All 23 original authority hashes match the frozen source manifest before and after computation.
- All six explicitly required sources match both their supplied pins and their recorded governing ledgers.
- Exact coverage: 4,341 unique spectra/source rows, 35 patients, five original folds, seven test patients per fold.
- Baseline predictions were locked and re-read before evaluation reference conversion.
- Pre-lock fold-1 Dummy maximum absolute prediction difference: 0.0 mmol/L; PASS at rtol=0, atol=1e-12.
- Post-lock fold-1 baseline PB-MAE/PB-RMSE match stored seven-patient endpoints at the same tolerance.
- All five NumPy means agree with independent sklearn Dummy constants at the same tolerance.
- Independently computed Python/math.fsum patient metrics, headlines and descriptive differences agree at the same tolerance.
- Independent constant fits used only zero placeholder features, not Raman spectra or original scientific models.

Claude's exploratory values agree at three-decimal display precision: True. These expectations were not acceptance criteria and no method was adjusted to match them.

## Interpretation and limitations

This comparator assesses incremental predictive usefulness relative to the fold-specific spectrum-weighted development mean. Positive differences indicate that the selected original Phase A procedure had higher error than this baseline in the frozen evaluation. The comparison is descriptive and post-hoc: no uncertainty interval, significance test or causal attribution is supplied. It does not show that Raman data contain no glucose information, invalidate all Raman methods, or change the original A-B validation-design contrast. It neither establishes clinical usefulness nor manuscript submission readiness.

Exact input paths, hashes, ledger locators, code hashes and execution/environment bindings are in source_manifest.json, baseline_comparison.json and independent_verification.json. Per-fold development/test patient provenance is in baseline_comparison.json. Targets were excluded only from their own fold's constant generation; they legitimately contributed to other folds' development sets.

## Preserved artifacts

Original research and existing publication materials, including the completed Paper Source Package, were not written. All writes were exclusive, binary-safe UTF-8 without BOM, LF-only and confined to this new analysis directory. No old Publication Workspace access, cleanup, model selection, spectral processing, original-model training, or A-B recomputation occurred.

Unresolved computational verification issues: none. Post-hoc/descriptive and no-CI limitations remain explicit.
