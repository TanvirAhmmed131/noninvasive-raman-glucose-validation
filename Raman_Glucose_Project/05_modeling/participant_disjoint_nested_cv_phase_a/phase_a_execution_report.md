# Phase-A Nested-CV Execution Report

Five participant-disjoint outer folds completed and were locked independently before consolidation. The final output contains one prediction-only row for each of 4,341 spectra. No outer-test reference glucose was loaded, merged, summarized, or used to calculate performance in Phase A.

Candidate selection used only inner validation results from each outer-development set. Any fallback was based only on the frozen inner ranking and development-only refit success. The consolidated prediction file and all selection, refit, inner-ledger, patient-metric, failure-log, implementation, and governed-sidecar inputs are sealed in `outer_prediction_lock_manifest.json`.
