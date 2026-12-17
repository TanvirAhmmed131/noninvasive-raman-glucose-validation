# Preprocessing Leakage Test Plan

These are test specifications only. They must be implemented before modelling; this step does not implement the full preprocessing pipeline.

1. Changing outer-test spectra must not change any fitted preprocessing parameter.
2. Changing inner-validation spectra must not change the preprocessing object fitted on inner-training spectra.
3. EMSC reference hash must depend only on training spectrum IDs.
4. Center-vector hash must depend only on training spectrum IDs.
5. Repeated fitting on the same ordered training data must produce identical fitted parameters.
6. Reordering training spectra may change floating-point summation only within a documented tolerance of 1e-12.
7. Applying a fitted transformer twice to the same spectrum must produce identical output.
8. Output shape must remain n_spectra x 940.
9. Raman variable order must remain unchanged.
10. No fitted object may contain patient IDs from inner-validation or outer-test partitions.
11. No transform may access glucose labels.
12. Global fitting on all 4341 spectra must be rejected by the implementation.
