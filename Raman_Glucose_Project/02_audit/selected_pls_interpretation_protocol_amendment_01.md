# Selected Phase A PLS Reconstruction and Interpretation Protocol — Amendment 01

Amendment status: frozen implementation-contract correction only
Amendment number: 01
Original protocol SHA-256: 34f89d706adbe76ae0cab563d6a63b1ba85ea5883b70fa30df4a8084176b2e64
Original protocol sidecar SHA-256: 5865b7977afe8d65ea4d92e4192c034bb9019240f3507a9deb53ce3d3245a66d
Original protocol freezer Script 39 SHA-256: 7c731167dffc9ced65899881cf1f23d12c9ab898fdd39f8c9684c3cd1765faad

## Authority and relationship to the original protocol

Amendment 01 supplements but does not replace or modify the immutable original protocol. The original protocol remains the scientific authority except for the single coefficient-orientation implementation contract corrected below. Every other cohort, model, preprocessing, state-hash, access, output, analysis, and interpretation boundary remains in force exactly as frozen.

## Reason for Amendment 01

The original protocol incorrectly states that the single-target fitted coefficient shape is (940, 1) and that its vector should be selected as coef_[:, 0].

scikit-learn 1.7.2 defines PLSRegression.coef_ with shape (n_targets, n_features). The governed Phase A PLS refits use one-dimensional y_train, exactly one target, and exactly 940 Raman features. Therefore the exact accepted fitted coefficient shape is (1, 940).

The coefficient vector is selected exactly as coef_[0, :].

No transpose, reshape, flattening, orientation guessing, or fallback is authorized. This amendment changes only the coefficient orientation and extraction indexing contract.

## Boundaries preserved without change

1. No Phase A model is changed.
2. No preprocessing is changed.
3. No candidate selection or tuning is changed.
4. No model parameter is changed.
5. No state-hash definition is changed.
6. No prediction is regenerated.
7. No performance metric is recalculated.
8. No Phase B, Phase C, or Phase D artifact is accessed.
9. No latent-component analysis is authorized.
10. The original preprocessing_state_hash and model_state_hash gates remain mandatory and unchanged.
11. The accepted coefficient vector remains exactly 940 finite float64 values.
12. Raman axis mapping remains coefficient position j to governed Raman axis position j.
13. All scientific interpretation restrictions in the original protocol remain unchanged.
14. The original protocol remains immutable; Amendment 01 supplements it.

The correction does not authorize coefficient calculation in the amendment-freeze stage. It does not authorize a model fit, preprocessing operation, prediction, metric, descriptive statistic, inference, latent-component access, biochemical assignment, spectral-band claim, or access to another validation phase.

## Unchanged selected-fold state-hash gates

| Outer fold | Original preprocessing_state_hash | Original model_state_hash |
|---:|---|---|
| 4 | be4bbe61094b959e84d689778ef2cf699bad8397338d022cce428c30647bb7ae | 15e033cec658c9304947cdeb3dba26fb7490192afb071a42d99ce036b22ca843 |
| 5 | 161ec782908a27165656372e1ccda992874d056d3f223a80ac7bb17efe218068 | 2d31af03707b7d0e73939a8a03b6fac6b55cee0a05f44e15e36c36e7dbc9b05c |

Both hashes for the relevant fold must still reproduce exactly before direct access to the fitted coef_ object is permitted. A mismatch remains an immediate STOP with no coefficient extraction or publication.

## Corrected coefficient acceptance contract

- Required fitted estimator object: PLSRegression.coef_
- Required fitted shape: exactly (1, 940)
- Required extraction: exactly coef_[0, :]
- Required extracted shape: exactly (940,)
- Required dtype: exactly float64
- Required values: all finite
- Required position mapping: coefficient[j] maps to governed raman_axis[j]
- Prohibited orientation handling: transpose, reshape, flatten, guessing, repair, fallback, or alternate slicing

The coefficient remains a fold-specific transformed-feature-space object. It is not a raw-spectrum causal effect. Fold-to-fold numerical exchangeability, five-fold stability, biochemical causality, glucose specificity, latent-component interpretation, and every other restriction in the original protocol remain unchanged.

## Amendment-freezer operation counters

- model_fits_or_refits: 0
- preprocessing_operations: 0
- prediction_calls: 0
- coefficient_calculations: 0
- statistical_calculations: 0
- performance_calculations: 0
- phase_b_c_d_access: 0
- latent_component_access: 0

<!-- SELECTED_PLS_INTERPRETATION_AMENDMENT_01_MACHINE_CONTRACT_START -->
AMENDMENT=01
ORIGINAL_PROTOCOL_SHA256=34f89d706adbe76ae0cab563d6a63b1ba85ea5883b70fa30df4a8084176b2e64
ORIGINAL_PROTOCOL_SIDECAR_SHA256=5865b7977afe8d65ea4d92e4192c034bb9019240f3507a9deb53ce3d3245a66d
SCRIPT_39_SHA256=7c731167dffc9ced65899881cf1f23d12c9ab898fdd39f8c9684c3cd1765faad
SCIKIT_LEARN_VERSION=1.7.2
N_TARGETS=1
N_FEATURES=940
COEF_SHAPE=(1, 940)
COEFFICIENT_EXTRACTION=coef_[0, :]
COEFFICIENT_LENGTH=940
COEFFICIENT_DTYPE=float64
RAMAN_AXIS_MAPPING=coefficient[j]->raman_axis[j]
ORIGINAL_PROTOCOL_IMMUTABLE=True
STATE_HASH_GATES_UNCHANGED=True
MODEL_CHANGE_AUTHORIZED=False
PREPROCESSING_CHANGE_AUTHORIZED=False
SELECTION_OR_TUNING_CHANGE_AUTHORIZED=False
MODEL_PARAMETER_CHANGE_AUTHORIZED=False
STATE_HASH_DEFINITION_CHANGE_AUTHORIZED=False
PREDICTION_REGENERATION_AUTHORIZED=False
PERFORMANCE_RECALCULATION_AUTHORIZED=False
PHASE_B_C_D_ACCESS_AUTHORIZED=False
LATENT_COMPONENT_ANALYSIS_AUTHORIZED=False
SCIENTIFIC_INTERPRETATION_RESTRICTIONS_UNCHANGED=True
<!-- SELECTED_PLS_INTERPRETATION_AMENDMENT_01_MACHINE_CONTRACT_END -->
