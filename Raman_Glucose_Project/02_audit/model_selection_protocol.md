# Global Participant-Independent Model Selection Protocol

## 1. Scientific Purpose

This compact model search is frozen before any glucose-model result is viewed. The primary question is whether a global Raman model can predict glucose for completely unseen participants. The approximate original-style patient-specific benchmark remains separate.

## 2. Cohort, Features, Target, and Weights

The primary cohort is all 4341 spectra from all 35 patients across all 940 Raman variables, five frozen outer folds, four frozen inner folds, and four frozen preprocessing candidates. No spectrum or patient may be excluded for QC, glucose, depth, skin thickness, day, eligibility, appearance, or performance. Models receive only preprocessed Raman variables; no identifier, timing, clinical, QC, or fold covariate is included. The target is original-unit `glucose_mmol_L`; target scaling, transformation, clipping, weighting, and resampling are prohibited. Fitting is ordinary unweighted spectrum-level fitting, while selection uses patient-balanced metrics.

## 3. Frozen Models and Scaling

The selectable mean-only baseline uses `DummyRegressor(strategy='mean')` and PP00 only. PLSR uses `PLSRegression(scale=False, max_iter=500, tol=1e-6, copy=True)` with components 2, 4, 6, 8, 10, 12, 15, and 20. Ridge uses alpha 0.01, 0.1, 1, 10, 100, and 1000. ElasticNet uses alpha 0.001, 0.01, 0.1, and 1 crossed with l1_ratio 0.1, 0.5, and 0.9. RBF-SVR uses C 1, 10, and 100 crossed with epsilon 0.1 and 0.5; gamma is fixed at `scale`. Ridge, ElasticNet, and SVR use training-only `StandardScaler(copy=True, with_mean=False, with_std=True)`. PLSR has no additional scaler.

## 4. Nested Selection and Tie-Breaking

Within each outer fold, each joint candidate is fitted using 21 inner-training patients, then predicts seven held-out inner-validation patients in each of four folds. All 28 development patients receive exactly one out-of-fold prediction. Selection uses lower patient-balanced MAE, then lower patient-balanced RMSE, then lower preprocessing rank, model-family rank, within-family rank, and lexical joint ID, using tolerance 1e-12. Pooled error, R-squared, MARD, plots, and outer-test results are not selection criteria.

## 5. Failure, Refit, Lock, and Determinism

Any invalid arithmetic, shape, fitted state, prediction, convergence warning, preprocessing failure, leakage, or invalid SVR status invalidates that candidate-fold. After inner selection, only the selected joint candidate is refitted on all 28 development patients and predicts the seven untouched outer-test patients. Selected configuration and predictions must be saved and hashed before references are merged or outer metrics are calculated. Caching is ephemeral and restricted to identical partition and state hashes. No transformed arrays are saved.

## 6. Workload and Amendment Policy

There are 33 model configurations and 129 joint candidates. Future execution has 516 inner model fits per outer fold, 2580 inner fits total, five final outer-development fits, and 2585 expected estimator fits. This protocol cannot be changed after model selection, predictions, or performance results are viewed without a new numbered and dated protocol amendment.
