# Model Factory Implementation Report

## Governed Inputs and Architecture

All governed hashes were verified before execution. `FrozenRamanRegressor` accepts only frozen configuration dictionaries and its strict APIs accept training X, y, spectrum IDs, and patient IDs for fit, and X only for predict. It does not read project files.

## Representative Partition and Isolation

Only outer fold 1 / inner fold 1 was used: 21 inner-training patients, seven inner-validation patients, and seven outer-test patients. Only the 21 training-patient targets were used. No inner-validation target array or real outer-test target array was constructed or accessed. Real outer-test spectra were not transformed or predicted.

## Factory, Smoke, and Leakage Results

All 33 configurations were instantiated exactly. All 129 joint candidates were smoke-tested: 105 succeeded and 24 failed due to ElasticNet convergence warnings. All 60 leakage/unit tests genuinely covered the five families with 58 PASS and 2 NOT_APPLICABLE_PASS (Test 5 only for Mean-only and PLSR). ENET_A03_L01 replaced ENET_A01_L01 only for implementation test coverage because it was the lowest successful ElasticNet representative for PP02; no configuration was removed or changed, and this cannot influence future nested-CV selection. No performance metric, candidate ranking, or selection was calculated.

## State and Numerical Handling

Training rows are sorted by spectrum ID. Model, scaler, and complete fitted-state hashes were deterministic. Numerical failures logged: 24. Zero-variance variables are retained and recorded in the smoke audit. Convergence warnings are captured and invalidate the candidate-fold; no fitted estimator or prediction value was saved.

## Environment and Amendment Rule

Python 3.10.11; NumPy 2.2.6; pandas 2.3.3; SciPy 1.15.3; scikit-learn 1.7.2. The model implementation must not be changed after nested model-selection or outer-test results are viewed without a new numbered and dated protocol amendment.
