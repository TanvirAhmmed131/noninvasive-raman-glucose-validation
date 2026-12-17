# Phase C Calibration-Mean Baseline Post-Hoc Verification

Status: COMPLETE_AND_LOCKED, conditional on the valid final results lock.

Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

This is a post-hoc descriptive benchmark proposed after Phase C results were known. The original Phase C protocol and selection candidates are unchanged. New prediction locking controlled this calculation but did not restore historical blinding.

## Results (full-precision mmol/L)

| Endpoint | Calibration-mean baseline | Original Phase C (stored) | Phase C minus baseline |
|---|---:|---:|---:|
| PB-MAE | 2.980788469445182 | 2.5060477729346413 | -0.4747406965105405 |
| PB-RMSE | 3.8589483850222557 | 3.4286989736043036 | -0.43024941141795203 |

Positive differences mean higher original Phase C error. The comparison is descriptive only; no CI or significance test is supplied.

## Coverage and checks

- 33 eligible patients; patients 18 and 29 excluded.
- Exactly 3,279 calibration spectra and 25 observed calibration days per eligible patient.
- Exactly 666 final-validation spectra and five observed validation days per eligible patient.
- All 165 unassigned-middle and 231 ineligible-patient spectra excluded from target materialization and baseline calculation.
- Exact spectrum_id/source_row/patient_id/analysis_day membership cross-checked against metadata, split manifest, patient summary and calibration-only inner manifest.
- Day zero retained where present in the frozen authority; no calendar meaning inferred.
- All 33 NumPy float64 means and all 666 serialized predictions independently checked against sklearn DummyRegressor before prediction locking, rtol=0 and atol=1e-12.
- No validation target or original performance record was materialized in that pre-lock verification. Whole-file hashing is distinct from numerical parsing.
- Independent post-lock Python/math.fsum baseline patient and headline arithmetic passed at the same tolerance.
- Original patient MAE/MSE and two original point estimates were reproduced from stored predictions solely as authorized evaluation-code checks. No original CI was recalculated.
- Nine user-pinned authorities match their governing ledgers; the temporal/final-lock bindings match Paper Source Package C1.02/C4.04. All 77 original final-lock members and 15 temporal-ledger members remain byte-identical.
- Exact source-to-ledger locators and before/after hash pins are recorded in source_manifest.json. Every new source/protocol/manifest digest was fixed before baseline computation.
- All new files use exclusive binary writes with UTF-8 no BOM, LF-only and terminal LF; no overwrite or cleanup was performed.

## Scope and integrity limits

This comparison concerns calibrated patients and does not estimate unseen-patient performance. Beating this mean comparator alone does not establish a biological glucose mechanism; failing to beat it does not establish absence of glucose information. No patient-win count, cross-phase contrast, clinical metric, causal inference or additional comparison is supplied. The original Phase C result, manuscript, other results and completed publication package were not changed.

Hash checks certify the consulted byte identities and authority bindings, not an independent rerun of original preprocessing/model fitting or validation of their biological meaning. No original experiment, PLS fit, preprocessing, selection or evaluation script was executed. The separate verification implementations validate this bounded arithmetic, not historical blinding or submission readiness.

Unresolved computational verification issues: none. Post-hoc/descriptive limitations remain.
