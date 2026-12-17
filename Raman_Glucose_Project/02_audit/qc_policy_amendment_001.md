# QC Policy Amendment 001

Date: 2026-08-04

## Decision

The planned full blinded manual QC review is deferred.

No spectrum will be excluded from the primary analysis based on provisional
statistical flags, manual visual review, or AI-assisted visual review.

The primary cohort remains all 4341 structurally valid released spectra.

## Use of Existing QC Information

The provisional QC flags will be reported descriptively only.

The previously prepared blinded review packets, reviewer instructions,
review forms, and review key will be preserved without modification for
possible future use.

No first-pass manual review, AI-assisted review, adjudication, or
QC-based exclusion will be performed before the primary modelling stage.

## Future Sensitivity Analysis

Any later manual or AI-assisted review may be used only for a clearly
labelled secondary strict-QC sensitivity analysis.

Any later QC decision must not alter:

- the primary all-spectrum cohort
- participant-disjoint data splits
- preprocessing choices
- model selection
- hyperparameter selection
- primary reported results

Any later review must remain independent of glucose labels, model
predictions, and model performance.

## Superseded Requirement

This amendment supersedes the earlier requirement that final visual QC
decisions must be completed before preprocessing or modelling.

The primary analysis will proceed using all 4341 structurally valid
released spectra.

## Rationale

The released dataset has already passed structural validation.

The main scientific objective is leakage-safe, subject-independent glucose
estimation. A complete 422-item visual review is not required for this
primary objective.

Avoiding QC-based exclusions before modelling also reduces the risk of
subjective selection and outcome-informed exclusion.

## Governance

This amendment was created before preprocessing and model evaluation.

Any future change to this policy requires another numbered and dated
protocol amendment.