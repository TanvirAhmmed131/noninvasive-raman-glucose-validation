# External Replication Protocol: OSF V32D4 Raw Wrist Raman Spectra

**Status:** FROZEN_AND_APPROVED.

## 1. Purpose and interpretation

Evaluate whether the contrast between participant-disjoint evaluation and intentional spectrum-level participant overlap is reproduced in a separate public Raman dataset.

Two evaluation regimes are authorized in principle:

- **Primary:** participant-disjoint evaluation of unseen participants.
- **Secondary:** intentional spectrum-level same-participant leakage stress test.

Mandatory secondary label:

> Intentional spectrum-level same-participant leakage stress test. Not a valid estimate of unseen-participant generalization.

This is a replication of an evaluation-design contrast, not a reproduction of the original instrument, acquisition protocol, cohort, or trained model.

## 2. Source authority and immutability

Sole data source:

`C:\Users\admin\Desktop\Study\Raman_Glucose_Project\08_external_replication\v32d4-osfstorage-archive.zip`

Required raw-byte SHA-256:

`86489c192f4df44171b61c2a94a973da5396e83d0656204a0f43688b1c954535`

The archive must authenticate before parsing. It must not be modified, normalized, or overwritten.

Permitted archive members are:

- Raw Raman files needed for the wrist cohort.
- Raw files from other sites solely when necessary to verify the previously identified exact-duplicate conflicts.
- `Volunteers_information.xlsx` for participant/reference mapping.
- Deposited documentation for provenance verification.

Non-wrist spectra must not enter preprocessing, model fitting, prediction, or performance evaluation. Filtered or otherwise processed spectra must not be used.

## 3. Primary replication cohort

Include **raw in-vivo wrist spectra only**.

Expected cohort after the approved exact-duplicate handling:

- **45 participants:** V1–V16 and V18–V46.
- **450 deposited wrist files before deduplication.**
- **353 distinct wrist spectra after deduplication.**

These are audit-derived expectations, not quantities to repair the data toward.

**V17 is excluded** because its raw participant folder is empty. A reference record alone does not establish spectral eligibility.

V37 remains eligible because its wrist spectra are present; its missing finger measurements do not affect wrist eligibility.

Exclude serum and all forearm, finger, and processed spectra from the analysis cohort. Do not pool sites.

Any departure from these expected identities or counts must stop execution for review.

## 4. Participant/reference mapping

Use the workbook participant ID as the reference-mapping key, subject only to this explicit exception:

> For comparison and mapping only, the exact workbook value `V25 ` is mapped to canonical participant ID `V25`.

Preserve the original value and document the alias. Do not modify the workbook or apply unrestricted trimming, case conversion, or other identity repair.

Require:

- One unique reference record per eligible canonical participant.
- Exact agreement between participant-folder identity and workbook identity.
- Agreement between the deposited folder glucose/HbA1c labels and workbook references.
- No missing, ambiguous, or duplicate reference mapping.

Glucose is stored in **mg/dL**. Canonical analysis remains in mg/dL; publication-only unit conversion is governed exclusively by Protocol Part B.

## 5. Exact-duplicate policy

### Within-participant wrist duplicates

Identify duplicates using the complete stored Raman axis and intensity sequence, with exact equality and no tolerance, rounding, smoothing, or normalization.

Use SHA-256 for byte-identity indexing and confirm equality within matching groups. Also verify that exact numeric equality does not reveal additional groups hidden by text formatting.

For each within-participant wrist duplicate group:

1. Retain the file with the smallest integer filename stem.
2. Record all excluded copies and their relationship to the retained file.
3. Apply this selection before generating either evaluation split.

Do not average duplicate copies. Do not select representatives using glucose, model performance, or spectral quality judgments.

Only retained representatives may enter either evaluation regime. Consequently, duplicate copies cannot cross train/test boundaries.

The expected retained count is **353**. An unexpected duplicate pattern or count requires review rather than an automatic adjustment.

### Cross-participant or cross-site conflicts

All members of the audited cross-participant duplicate groups remain quarantined:

- V8 versus V34: serum files 1–11.
- V10 versus V11: serum files 1–11.
- V15 finger file 3 versus V2 finger file 1.
- V41 finger file 3 versus V42 forearm file 1.

Do not infer which conflicting label is correct or retain an arbitrary member.

These known conflicts do not involve wrist files. They therefore do not, by themselves, exclude the affected participants’ wrist measurements. Their existence must nevertheless be disclosed as a provenance limitation.

If verification reveals any additional conflict involving a wrist record, stop before modeling. No silent cohort revision is permitted.

## 6. Target and identifier isolation

Glucose/HbA1c-containing folder names must never be model inputs or inputs to split generation.

Paths may be used only for file retrieval, identity reconciliation, and provenance records. Split logic may use canonical participant IDs and target-free spectrum identifiers—not target-bearing paths or labels.

Exclude glucose, HbA1c, participant ID, acquisition date, filenames, and directory names from spectral predictors.

Reference access for mapping does not authorize their use for feature selection, split selection, preprocessing selection, tuning, or cohort selection.

## 7. Evaluation boundaries

### Primary participant-disjoint evaluation

Every outer-test participant must be absent from the corresponding training data. All retained spectra belonging to that participant must remain together.

Any later-authorized tuning must remain inside the corresponding training partition and preserve participant separation appropriate to the primary design.

Test references must not influence model development.

### Secondary leakage stress test

Use the same retained wrist cohort and the same approved preprocessing/model methodology.

Intentional participant overlap may occur between training and test sets, but an individual retained spectrum—or an exact duplicate of it—must not appear in both.

The result must not be described as unseen-participant generalization.

Differences in model family or preprocessing must not be introduced to favor either evaluation regime.

## 8. Scientific restrictions

This dataset provides one recorded acquisition date and one glucose reference per participant. It does not establish repeated-day measurements within participants.

Accordingly:

- No Phase C replication claim.
- No longitudinal or repeated-day validation claim.
- No claim of within-person glucose tracking.
- No claim that participant identity effects have been isolated from session effects.
- No interpretation of spectrum-level performance as evidence of unseen-participant clinical validity.

The source is a separate deposited dataset; biological participant independence from other studies is not established by archive structure alone.

## 9. Execution parameters governed by Part B

Part A freezes cohort and governance decisions only. The completed eligibility audit does **not** determine the following scientific choices, which must not be guessed:

- Outer-fold counts, split-generation algorithms, seeds, and repetitions.
- Secondary train/test proportions and participant-coverage constraints.
- Any inner-validation or tuning design.
- Spectral range, preprocessing, scaling, model family, and hyperparameters.
- Performance metrics, aggregation, uncertainty procedures, and permitted contrasts.
- Whether cross-regime training sizes will be matched.
- Output schemas, authority sidecars, and publication procedure.

These choices are frozen in Protocol Part B and remain binding before any modeling. Earlier Raman project settings are not inherited automatically.

## 10. Approval gate

The frozen protocol and execution specification do not authorize execution until the separately required execution authorization is granted:

- No preprocessing.
- No model fitting.
- No CV or split execution.
- No predictions.
- No performance analysis.
- No analysis-driven exclusions.

Authority mismatches, ambiguous mappings, unexpected counts, or new duplicate conflicts must fail closed.
