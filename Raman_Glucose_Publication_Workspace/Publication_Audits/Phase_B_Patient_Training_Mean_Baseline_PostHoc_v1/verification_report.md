# Phase B Patient-Training-Mean Baseline Post-Hoc Verification

Status: COMPLETE_AND_LOCKED, conditional on the valid final results lock.

Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization.

This comparator was authorized after original Phase B outcomes were known. It is descriptive and post-hoc, not preregistered. It uses explicit patient IDs to retrieve training means, does not learn/test patient recognition, and is not the original global Dummy-mean candidate.

## Full-precision results (mmol/L)

| Endpoint | Patient-training-mean baseline | Original Phase B (stored) | Phase B minus baseline |
|---|---:|---:|---:|
| PB-MAE | 2.9153181433577546 | 2.322708839210933 | -0.5926093041468214 |
| PB-RMSE | 3.7568807082030604 | 3.0410882870698015 | -0.7157924211332589 |

Positive differences mean higher original Phase B error. No uncertainty interval or significance test is supplied.

## Coverage and arithmetic checks

- Exactly 175 patient-fold constants, 4,341 unique out-of-fold predictions, all 35 patients including 18 and 29, and five original folds.
- Fold 1: 3,472 development and 869 test spectra; folds 2-5: 3,473 development and 868 test spectra each.
- Every patient has nonempty development and test subsets in each fold; no development/test spectrum identity overlap.
- Before the new lock, a separate process independently reconstructed all masks, fitted 175 mean-only Dummy constants on zero placeholders, and verified all serialized predictions and training-identity bindings.
- Original prediction files were parsed only for identity fields before locking. No pre-lock accuracy/residual calculation or original patient-performance parsing occurred.
- Patient metrics pool each patient's five-fold out-of-fold predictions before MAE/MSE; PB-RMSE is sqrt(mean(patient MSE)), not mean patient RMSE or equal-weight fold metrics.
- Separate Python/math.fsum patient/headline arithmetic and both descriptive differences passed rtol=0, atol=1e-12.
- Post-lock original patient MAE/MSE and two original headline point estimates were reproduced solely as evaluation-code checks. Original CIs, bootstrap and the frozen A-B gap were not recalculated.

## Honest reference-access boundary

This is cross-fitting, not a single sealed temporal holdout. Each spectrum's reference legitimately enters development in four folds. The primary calculation converted 17,364 training target occurrences spanning all 4,341 unique spectrum identities before the consolidated lock; the independent pre-lock verifier did likewise. Each prediction nevertheless excludes every target in its own test fold and uses only its patient's remaining spectra. No global unseen-evaluation-glucose or restored-historical-blinding claim is made. The lock prevents later prediction changes, not prior outcome knowledge.

## Provenance, preservation and limits

The comparison-audit FILE_COMPARISON.json matches its user pin and audit receipt; its identical-files entry binds the self-excluded package receipt. That authenticated package receipt binds SOURCE_MANIFEST.csv, whose specified records bind the Phase B authorities and all five fold receipts. Each fold receipt additionally agrees with the original final-evaluation audit. Consulted prediction/checkpoint/run-manifest members match their receipt entries, and all checkpoints are COMPLETE_AND_LOCKED. Only consulted historical members were verified, not every member of any historical fold lock. Exact source-to-ledger locators, scope lists and hashes are in source_manifest.json.

All consulted sources and new code/protocol bindings were rechecked unchanged at stage boundaries and completion. The original research, manuscripts, completed baseline/publication packages and prior audit files were not modified. No older-workspace file was accessed. New text uses exclusive binary-safe UTF-8 without BOM, LF-only and terminal LF; the final lock covers all eleven other files and excludes itself.

The comparison tests a simple patient-level training-mean rule under this existing design. It does not establish patient recognition by the original model, identity causation of the optimism gap, glucose-specific tracking, clinical utility or unseen-patient performance. No patient-win count, explained-leakage percentage, baseline decomposition or cross-phase comparison was calculated. Hash checks certify consulted bytes and bindings, not correctness of unrerun historical model internals or biological interpretation.

Unresolved computational verification issues: none. Post-hoc/descriptive and cross-fitting limitations remain.
