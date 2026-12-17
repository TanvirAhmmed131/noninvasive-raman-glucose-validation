# Phase C execution contract Amendment 02: Patient 1 forensic recovery

## Status and scope

Status: **FROZEN FORENSIC-RECOVERY AMENDMENT**  
Date: 2026-08-24

Required Phase C label:

> Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

This amendment governs only the forensic validation of the already-created,
immutable Patient 1 Phase C runtime. It does not authorize a Patient 1 rerun,
resume, refit, new prediction, reference join, or performance evaluation.

The historical authorities are:

- `08_code/31_run_phase_c_patient_specific_temporal.py`, SHA-256
  `0245eb21d1a73adc87b491bc83eccebb98fd1148310acc5ec619b585bad4be5c`;
- `05_modeling/phase_c_patient_specific_temporal/phase_c_execution_preflight.json`,
  SHA-256
  `b3684a9f9dd2add2cb7aaffab9b22792bb280a73a5f53c305746de09849e4dbb`;
  and
- the immutable runtime at
  `05_modeling/phase_c_patient_specific_temporal/runtime/patient_01`.

## Historical validation defect

The observed terminal failure, `Locked candidate summary differs from
recomputation.`, is attributable to a validation/serialization defect in the
historical Script 31.

Script 31's `json_safe` explicitly converts `numpy.integer` and
`numpy.floating`, but it does not explicitly convert `numpy.bool_`. In
`aggregate_and_select_candidate`, the candidate-validity expression can take
its value from `numpy.isfinite(...).all()`, which is a `numpy.bool_`. The
historical serializer therefore falls through to `str(value)` and writes a
candidate field such as:

```json
"valid": "True"
```

rather than:

```json
"valid": true
```

The later locked-runtime validator reloads the historical value as a string,
independently recomputes a Boolean-like value, and compares the complete
objects for exact equality. That type mismatch can produce a false validation
failure even when the underlying evidence is scientifically and
cryptographically coherent.

This defect is confined to archival serialization and validation. It is not a
split, fitting, prediction, metric-definition, or candidate-selection defect.

## Scientific invariants that remain unchanged

This amendment does not change, recalculate from raw references, or authorize
changes to any of the following:

- the Phase C temporal split, patient eligibility, calibration membership, or
  reserved final-validation membership;
- PP03 preprocessing, its fitted states, or its numerical operations;
- the eight PLSR candidates or any fitted model state;
- any calibration OOF prediction or final-validation prediction;
- pooled calibration OOF RMSE or pooled calibration OOF MAE definitions;
- the original selection rule: lowest unrounded pooled OOF RMSE, ties only when
  `abs(r_i-r_min) < 1e-12`, then the smallest latent-variable count;
- the selected candidate or selected latent-variable count; or
- any stored final prediction value.

No final-validation reference may be loaded, and no final-validation
performance may be calculated under this amendment.

## Forensic comparison rules

All historical files and hashes are validated before any in-memory semantic
normalization. Historical bytes are never rewritten.

For the narrow semantic comparison only, candidate `valid` fields may be
normalized in memory as follows:

- the exact string `"True"` becomes Boolean `true`; and
- the exact string `"False"` becomes Boolean `false`.

No other string, field, object, or byte sequence may be normalized. The
historical selection-ranking hash remains a hash of the historical
string-valued payload and must be validated as such.

Exact whole-object equality is not a robust archival validator for aggregate
floating-point evidence independently recomputed from governed sufficient
statistics. Last-bit differences can arise from valid floating-point
aggregation. An absolute tolerance of `1e-12`, with no relative tolerance, may
be used only to compare a stored aggregate value against its independently
recomputed archival counterpart. This comparison tolerance must never enter
candidate ranking, tie determination, candidate selection, model fitting, or
prediction generation. Ranking is always recomputed using the original
unrounded values and the original strict selection rule.

## Patient 1 admissibility criteria

Patient 1 may be accepted without rerun only if a read-only forensic audit
confirms all of the following:

1. The runtime has exactly 88 regular files: 80 immutable inner bundles and
   exactly the eight governed top-level artifacts, with no missing or extra
   runtime file.
2. Every inner bundle has a valid self-digest, exact Patient 1/configuration/
   block membership, `SUCCESS` status, finite predictions, and exact governed
   training and held-out identity hashes.
3. Each candidate has ten successful blocks and exactly 97 unique calibration
   OOF identities; its pooled RMSE and descriptive MAE can be independently
   reconstructed from the committed bundle SSE and SAE values without loading
   metadata glucose.
4. The original strict selection rule independently selects `PLS_N15` with 15
   components, and all stored selection evidence agrees within the narrowly
   authorized archival comparison rule.
5. The candidate-summary and selection-lock candidate `valid` fields contain
   the confirmed historical string-Boolean defect, and normalization of only
   those fields removes that semantic type mismatch.
6. The candidate-summary, selection-lock, final-refit-intent, final-refit-audit,
   checkpoint, prediction CSV, and patient prediction-lock chain is complete
   and hash-consistent.
7. The final prediction CSV is reference-free, has exactly the frozen schema
   and 20 finite Patient 1 predictions, and independently reproduces its
   prediction-vector and final-validation-identity hashes.
8. The strict patient prediction lock lists every runtime artifact except
   itself, plus the historical engine, preflight, and governed external
   authorities, with every listed hash matching current bytes.
9. Runtime byte hashes are identical before and after the forensic audit.
10. No fit, new prediction, target load, reference join, or final-validation
    performance calculation occurs during recovery.

Recovery PASS is permitted only when all scientific and provenance evidence is
coherent and the confirmed serialization/validator defect is the sole blocker.

## Recovery decision and future execution boundary

On PASS, the recovery audit must state exactly:

> Patient 1 existing runtime is accepted as an immutable completed Phase C reference-free prediction commit under Amendment 02.

No rerun is authorized or required.

Historical Script 31 must not be used for any new patient. A corrected v2
production engine requires a separate governed implementation and separate
PASS preflight before any additional Phase C patient execution.

This recovery amendment and audit do not authorize Phase C final-performance
evaluation. That remains a separate future governed stage.
