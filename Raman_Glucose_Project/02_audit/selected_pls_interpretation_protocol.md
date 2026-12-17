# Selected Phase A PLS Reconstruction and Interpretation Protocol

Protocol version: 1.0  
Protocol date: 2026-08-28  
Status: frozen before reconstruction, coefficient extraction, visualization, or descriptive analysis

## Purpose and scientific identity

This protocol prospectively governs a narrow deterministic reconstruction and descriptive interpretation of only the two Phase A outer-development refits that originally selected PLSR. This is not a new model-selection experiment. This is not a new predictive-performance experiment. It does not change, repair, replace, validate, or extend Phase A. Phase A predictions and headline performance remain frozen and untouched.

Exactly two later reconstruction fits may be authorized: outer fold 4 and outer fold 5. No PLS model may be created for outer folds 1, 2, or 3. No candidate may be reselected, tuned, substituted, ranked, or explored. No fallback may be attempted.

## Exact selected estimators and original state-hash gates

| Outer fold | Preprocessing | Model | `n_components` | Original `preprocessing_state_hash` | Original `model_state_hash` |
|---:|---|---|---:|---|---|
| 4 | `PP03_SG15P1_EMSC6_MC` | `PLS_N06` | 6 | `be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae` | `15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843` |
| 5 | `PP03_SG15P1_EMSC6_MC` | `PLS_N02` | 2 | `161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068` | `2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c` |

Both estimators are `sklearn.cross_decomposition.PLSRegression(scale=False, copy=True, max_iter=500, tol=1e-6)`. They have no model-specific scaler. The preprocessing candidate is Savitzky-Golay window 15, polynomial order 1, derivative 0, `delta=1.0`, `mode='interp'`, then a training-partition sixth-order EMSC reference and training-partition feature mean centering.

## Exact reconstruction cohorts

| Outer fold | Exact 28 development patients | Development spectra | Excluded seven outer-test patients |
|---:|---|---:|---|
| 4 | `1,2,5,6,7,8,10,11,13,15,16,17,18,20,21,22,23,24,26,27,28,29,30,31,32,33,34,35` | 3498 | `3,4,9,12,14,19,25` |
| 5 | `2,3,4,5,6,8,9,10,11,12,13,14,15,16,17,19,21,22,23,24,25,27,28,29,31,32,33,35` | 3397 | `1,7,18,20,26,30,34` |

A later implementation may reconstruct only the two original `OUTER_DEVELOPMENT_REFIT` operations. It must use the exact frozen source bytes, fold membership, development-only target rows, stable spectrum-ID ordering, float64 numerical path, implementation modules, model configuration, Python environment, and one-thread policy recorded below. It may parse `patient_id` first and then parse `glucose_mmol_L` only for the exact relevant development-patient rows. It must never materialize an excluded outer-test target or use an outer-test spectrum.

The reconstructed preprocessor's `shared_state_hash` and reconstructed regressor's `complete_model_state_hash` must exactly equal the original governed values in the table before any coefficient is accepted, saved, mapped, visualized, or summarized. Any state-hash mismatch requires an immediate STOP before coefficient access or output publication. No tolerance, repair, alternate version, fallback, approximate match, or post-hoc adjustment is allowed.

Original validation or test predictions must not be regenerated or compared. The prediction method must not be called. No Phase A headline metric may be recalculated. No reference/prediction comparison or predictive-performance calculation is authorized. No Phase B, Phase C, or Phase D model or artifact may be accessed.

## Primary coefficient object and Raman-axis mapping

The primary interpretation object is the final PLS regression coefficient vector `coef_`. Under the frozen scikit-learn 1.7.2 single-target contract, its accepted estimator shape is exactly `(940, 1)`; select column zero without transpose, silent flattening, reshaping, or orientation guessing. The resulting object must contain exactly 940 finite scalar coefficients. Save the exact float64 values without rounding, thresholding, clipping, smoothing, or sign manipulation.

The coefficient at governed zero-based position `j` maps one-to-one to `01_raw_extracted/raman_axis.npy[j]`. Before mapping, the axis must pass its frozen raw-byte hash gate and later execution must require shape `(940,)`, finite values, strictly increasing order, and unchanged index order. Script 39 itself does not load the axis array.

Each coefficient is a slope in its fold-specific transformed feature space, after Savitzky-Golay smoothing, spectrum-specific EMSC, and fold-specific feature centering. It is not a coefficient on raw Raman intensity, not a direct raw-spectrum effect, and not a causal or biochemical effect. Fold 4 and fold 5 have separately fitted EMSC references and centering vectors, different preprocessing-state hashes, different development cohorts, and different component counts. Their coefficients are not assumed numerically exchangeable in raw spectral space. The common axis/order permits positional descriptive comparison only.

PP03 includes the spectrum-specific transform `(x - additive_polynomial_baseline) / b`; therefore this protocol does not authorize a single simple back-projection of `coef_` into a raw-intensity coefficient curve.

## Prohibited latent-component analysis

No component-by-component analysis is authorized. Do not extract, save, compare, align, sign-flip, correlate, rank, plot, or interpret `x_weights_`, `x_loadings_`, `x_scores_`, rotations, y-side component attributes, latent components, or equivalent component-level objects. Fold 4 has six components and fold 5 has two; their supervised latent bases have sign/basis ambiguity, and none is needed for the primary `coef_` interpretation. This ambiguity applies to latent components and must not be misattributed to the final regression coefficient vector.

## Authorized within-fold coefficient material

After both state hashes for a fold match exactly, later execution may save that fold's exact signed `coef_` vector, its exact absolute-coefficient vector, and the one-to-one Raman-axis mapping. Within-fold visualization may show only signed coefficient versus Raman shift and absolute coefficient magnitude versus Raman shift. No smoothing, interpolation, aggregation, thresholding, peak picking, annotation, or alternate rescaling is allowed.

For fold `f` and position `j`, define only:

`u_fj = abs(c_fj) / max_l(abs(c_fl))`, for `l = 1,...,940`.

Normalization is calculated separately within each fold. Every coefficient and the denominator must be finite, and the denominator must be strictly positive; otherwise STOP.

## Authorized two-fold descriptive summaries

Only the following cross-fold descriptive stability diagnostics are authorized, using the same 940 governed positions. They are not inferential.

1. Pearson correlation of the two signed coefficient vectors. Use the raw signed vectors and the exact product-moment formula `sum((c4-mean(c4))*(c5-mean(c5))) / sqrt(sum((c4-mean(c4))^2)*sum((c5-mean(c5))^2))`. A zero or non-finite denominator requires STOP.
2. Spearman correlation of the two absolute coefficient vectors. Assign average ranks for exact ties separately to each raw absolute vector, then apply the same product-moment formula to the two rank vectors. Return only the coefficient; no p-value may be calculated.
3. Sign agreement fraction `A = (1/940) * sum_j I[sign(c4_j) == sign(c5_j)]`. Use literal sign, with exact zero mapped to zero, no tolerance, and no excluded position.
4. Top-k absolute-variable overlap for fixed `k = 20, 50, 100`. For each fold, order positions by descending absolute coefficient and then ascending governed zero-based axis index. Let `T_f(k)` be the first `k` indices. Report only `O_k = size(T_4(k) intersection T_5(k)) / k`; do not substitute Jaccard, an overlap count, or data-dependent `k`.
5. Exploratory consensus importance `q_j = (u_4j + u_5j) / 2`, with equal fold weight at every one of 940 positions.

No p-value or confidence interval is authorized. Do not bootstrap, permute, resample, redraw, test a hypothesis, or calculate an uncertainty interval. Do not calculate any other coefficient, stability, performance, subgroup, spectral-band, peak, cross-phase, or inferential statistic. VIP, selectivity ratio, SHAP, permutation importance, alternate normalization, performance weighting, sample weighting, band aggregation, peak detection, and outcome correlation are prohibited.

Consensus importance is exploratory only. It is not a fitted model, a pooled coefficient, a Phase A-wide importance estimate, a performance-weighted summary, or evidence of validation, robustness, reproducibility, or generalizability. Neighboring smoothed Raman variables are not independent observations, and all findings are conditioned on the original inner-CV selections.

## Interpretation and biochemical restrictions

This is not a five-fold stability analysis and must not be called one. It cannot support a claim of Phase A-wide coefficient stability. It cannot establish a mechanism, biochemical causality, a glucose Raman signature, clinical validity, or general spectral importance.

Do not assign a Raman band, peak, molecule, biochemical mechanism, or glucose identity in this stage. No band may be labeled glucose-specific solely because its coefficient magnitude is high. Biochemical band matching is reserved for a later separately frozen protocol supported by a prospectively documented literature/source table with citations, wavenumber ranges, uncertainty, and non-post-hoc matching rules. Coefficient results must not be used to choose literature labels.

## Exact governed source paths and raw-byte SHA-256 values

The exact project root is `C:\Users\admin\Desktop\Study\Raman_Glucose_Project`. Every path below is project-relative to that root. A later protocol-freeze or interpretation implementation must verify every required raw-byte hash before parsing an authority or importing project code. Missing, unsafe, unexpected, or hash-mismatched sources require STOP.

| Governed source path | SHA-256 |
|---|---|
| `01_raw_extracted/metadata.csv` | `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd` |
| `01_raw_extracted/raman_axis.npy` | `883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c` |
| `01_raw_extracted/spectra.npy` | `eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d` |
| `02_audit/joint_preprocessing_model_registry.csv` | `54e334268f3b9623d25af83ba2b6483de2cd7841fbe03c3f6ab2da210694b7fd` |
| `02_audit/model_candidate_registry.csv` | `5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15` |
| `02_audit/model_fit_apply_contract.csv` | `f5edcdee07a03a795630e50f06e0b3135c629d0a62860cc18950872b62a0b7d0` |
| `02_audit/model_implementation_hashes.sha256` | `777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7` |
| `02_audit/model_protocol_hashes.sha256` | `1223798a3d44de45827bd1d73909e8ba61c60450bc131bfd16bea7f4f74c8fdd` |
| `02_audit/model_selection_config.json` | `c1aed1eb74a8050e1fa6369ffae28a724969bcd8dab4fc3fb81dc544a593a32d` |
| `02_audit/model_selection_protocol.md` | `8bd39f40c84fa5208bc1c5e7f94226f5a589dcf71ce5f27c6076d460403aed25` |
| `02_audit/participant_disjoint_inner_fold_manifest.csv` | `3d4ed0830169f16561060d6c22c10492ce6305c68864eec7fbbefcddeafde140` |
| `02_audit/participant_disjoint_outer_fold_manifest.csv` | `6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f` |
| `02_audit/participant_disjoint_validation_hashes.sha256` | `75d9798f92978524dcfa42e34965e475541b87c42b5bdec8bff61a96aa761a2a` |
| `02_audit/participant_disjoint_validation_protocol.md` | `89e87f178bfedcd7f7c5022b54ef8383e7854a72d3dee6a516fb189ec5458c07` |
| `02_audit/phase_a_final_evaluation_protocol.md` | `5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18` |
| `02_audit/preprocessing_candidate_registry.csv` | `6a4c02a3cee08417c9292db5d95b6b7d7984c4d27e0a8b0c57709d42621df4ba` |
| `02_audit/preprocessing_config.json` | `51bdb087f4388999c710fcd9a02e4b737d0328ace89c6dcd3c12fe7ead648422` |
| `02_audit/preprocessing_fit_apply_contract.csv` | `41762450b9812517b5b03d5df5993f44a149c27288be076f320d85e2014aa231` |
| `02_audit/preprocessing_implementation_hashes.sha256` | `7dcace053ffecd21582b7b3680de812dc8a1767728f4ae4a39cc3d7938eb5bd3` |
| `02_audit/preprocessing_protocol.md` | `9f4cd1c64445f682a9ec6b626c72e4baa2d7d01ef121dec9e212c7fcb56f9949` |
| `02_audit/preprocessing_protocol_hashes.sha256` | `00e87fcafdcf22b8d88bb0c812e2469b17eb62c1dd981e2aab0bf7e3ea9558d4` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/checkpoint_state.json` | `452c816e0e1a89c1db399a849e3bf15fc2f0b44b15bad15924e829697ba65c96` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_prediction_lock.sha256` | `e3593b4cef3170c0fa346dd6629298492523da7a97acb81e23c194cf60d11edf` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_refit_audit.json` | `b3e3712d9cc7ebd94dc4ad1b843c3b99ffbd755753d2523141822ee36b70bff0` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_04/outer_selection.json` | `7367a54856bcdacb71018c1edb8ac0f0f48594b0862b24bfdaf5d2b346cadf8c` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/checkpoint_state.json` | `db4d48ccd6e40bcc71fab033379e0d176954acbe7a172b2390344dc3c78c65bd` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_prediction_lock.sha256` | `92d2bdf2893b9026dd9b98c2db3235bebb4ea8430e9e9683717bf1811033458b` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_refit_audit.json` | `81b7b15ed08111afa4bcc2165f798886736d551906e089a6f4093e41a0ccdb03` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints/outer_fold_05/outer_selection.json` | `0d15fd3af417ea5093d9ed476fce614e1f6685ea095734c502330ca169b2222a` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/environment.json` | `546be81ea83cebd1be90bdad44266b4913f080179ad41769514d42e9d05c1339` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json` | `3803942ef3d55d5e7ebf2eee35f6fcbc7e64fe49db63687a84937e1092bc282d` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv` | `142b228c06ffbf8968b43034833e075b9184bf1dcd968c7d9eee36613532991a` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv` | `9b147ed1895c0ba442380a493cefc9aa0a7a875170fd4dde0b8041262a47604d` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256` | `46fa37c16e4c40e7135606ca0188a212b3d962810db66d91a265065bde3c764d` |
| `05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json` | `d0688f8b60cd156aacb81193314df310e89145994871695cc0dd87d0fe804623` |
| `08_code/20_run_nested_cv_phase_a.py` | `b16d9412237f712de5646ec0d97651a29b537fdb9d8082f725b67aafbd82e94d` |
| `08_code/raman_models.py` | `211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb` |
| `08_code/raman_preprocessing.py` | `5590e2a409d4060b733688d241bd2380e7465a8a9b726de742fbf32a3cda5bd0` |

The exact reconstruction environment is `C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe`, Python 3.10.11, NumPy 2.2.6, pandas 2.3.3, SciPy 1.15.3, and scikit-learn 1.7.2. The six recorded numerical thread environment variables and the runtime threadpool limit are all exactly one. An environment mismatch is a blocking failure, not a warning.

The Phase A prediction locks are authenticated only as frozen authority bytes in this protocol-freeze stage. Script 39 does not traverse or parse their prediction members. It does not open the consolidated prediction CSV or any Phase A performance-result JSON. Those governed artifacts remain outside the interpretation input set and unchanged.

## Later execution and output governance

Script 39 freezes this protocol only. It creates exactly `02_audit/selected_pls_interpretation_protocol.md` and `02_audit/selected_pls_interpretation_protocol_hashes.sha256`, refuses overwrite, writes the protocol first and the sidecar last, and includes exactly the protocol and Script 39 in the sidecar. The sidecar excludes itself to avoid a circular hash.

Script 39 performs zero model fits/refits, preprocessing fits/transforms, predictions, target-value parses, spectra/axis array loads, coefficient operations, performance calculations, and new statistics. A separate later implementation source and exact output schema must be independently audited before reconstruction or interpretation is executed. No coefficient or interpretation output path is created by Script 39.

<!-- SELECTED_PLS_INTERPRETATION_MACHINE_CONTRACT_START -->
PROTOCOL_VERSION=1.0
PROTOCOL_DATE=2026-08-28
AUTHORIZED_OUTER_FOLDS=4|5
PROHIBITED_OUTER_FOLDS=1|2|3
AUTHORIZED_PIPELINE=PP03_SG15P1_EMSC6_MC
FOLD_4_MODEL=PLS_N06
FOLD_4_N_COMPONENTS=6
FOLD_4_PREPROCESSING_STATE_HASH=be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae
FOLD_4_MODEL_STATE_HASH=15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843
FOLD_5_MODEL=PLS_N02
FOLD_5_N_COMPONENTS=2
FOLD_5_PREPROCESSING_STATE_HASH=161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068
FOLD_5_MODEL_STATE_HASH=2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c
PLS_SCALE=False
PLS_COPY=True
PLS_MAX_ITER=500
PLS_TOL=1e-6
PRIMARY_OBJECT=coef_
COEFFICIENT_LENGTH=940
COEFFICIENT_SPACE=FOLD_SPECIFIC_TRANSFORMED_PP03
RAMAN_AXIS=01_raw_extracted/raman_axis.npy
HASH_GATE_ACTION=STOP_BEFORE_COEFFICIENT_ACCEPTANCE
PREDICTION_METHOD_CALLS_AUTHORIZED=0
PHASE_A_METRIC_CALCULATIONS_AUTHORIZED=0
PHASE_B_C_D_ACCESS_AUTHORIZED=0
LATENT_COMPONENT_ANALYSIS_AUTHORIZED=0
NORMALIZED_ABS_COEF=abs(coef_j)/max(abs(coef))_WITHIN_FOLD
CROSS_FOLD_PEARSON=SIGNED_RAW_940_POSITION_VECTORS
CROSS_FOLD_SPEARMAN=AVERAGE_RANKS_OF_ABSOLUTE_RAW_VECTORS
SIGN_ZERO_POLICY=numpy.sign_WITH_ZERO_EQUAL_TO_ZERO_NO_TOLERANCE
TOP_K=20|50|100
TOP_K_TIE_BREAK=DESCENDING_ABS_THEN_ASCENDING_AXIS_INDEX
TOP_K_OVERLAP=INTERSECTION_SIZE_DIVIDED_BY_K
CONSENSUS_IMPORTANCE=(NORMALIZED_ABS_FOLD_4+NORMALIZED_ABS_FOLD_5)/2
P_VALUES_AUTHORIZED=0
CONFIDENCE_INTERVALS_AUTHORIZED=0
BIOCHEMICAL_BAND_ASSIGNMENT_AUTHORIZED=0
FIVE_FOLD_STABILITY_CLAIM_AUTHORIZED=0
<!-- SELECTED_PLS_INTERPRETATION_MACHINE_CONTRACT_END -->
