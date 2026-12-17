# OSF V32D4 wrist external replication

EXT-PD: participant-disjoint unseen-participant evaluation.

Intentional participant-stratified spectrum-level same-participant leakage stress test. Not a valid estimate of unseen-participant generalization.

These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established.

All values below are mg/dL. Sensitivities are descriptive only.

Cohort 0: main; cohort 1: provenance exclusion. Budget 0: full; budget 1: matched 180. Regime 0: EXT-PD; regime 1: EXT-SL.

Point estimates and intervals are the same stored quantities as headline_metrics.json; no extra calculations.

```json
{
  "CI_qualification": "These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established.",
  "EXT_SL_label": "Intentional participant-stratified spectrum-level same-participant leakage stress test. Not a valid estimate of unseen-participant generalization.",
  "MSE_units": "(mg/dL)^2",
  "external_evaluation_regime_contrasts": {
    "0:0": {
      "D_MAE": 16.629734236710398,
      "D_RMSE": 19.82134472939044
    },
    "0:1": {
      "D_MAE": 17.246456921360327,
      "D_RMSE": 20.381468462081763
    },
    "1:0": {
      "D_MAE": 23.022736171269386,
      "D_RMSE": 29.796347957157067
    }
  },
  "main_full_training_conditional_intervals": {
    "D_MAE": {
      "lower": 10.217286144479983,
      "upper": 23.101120630292307
    },
    "D_RMSE": {
      "lower": 11.015518362377797,
      "upper": 27.321928069699915
    },
    "EXT_PD_PB_MAE": {
      "lower": 42.48303721084992,
      "upper": 67.47412343686433
    },
    "EXT_PD_PB_RMSE": {
      "lower": 53.20577995896025,
      "upper": 89.56065156217049
    },
    "EXT_SL_PB_MAE": {
      "lower": 29.325784441287073,
      "upper": 46.689764375637594
    },
    "EXT_SL_PB_RMSE": {
      "lower": 38.62501482995456,
      "upper": 63.8223609185524
    }
  },
  "point_estimates": {
    "0:0:0": {
      "PB_MAE": 54.075502573771196,
      "PB_RMSE": 70.80447449651439,
      "budget": 0,
      "cohort": 0,
      "mean_patient_bias": 0.69696296906088,
      "participants": 45,
      "pooled_MAE": 53.697350528813196,
      "pooled_RMSE": 70.59856532262206,
      "regime": 0,
      "retained_spectra": 353
    },
    "0:0:1": {
      "PB_MAE": 37.4457683370608,
      "PB_RMSE": 50.98312976712395,
      "budget": 0,
      "cohort": 0,
      "mean_patient_bias": -0.7616044908214955,
      "participants": 45,
      "pooled_MAE": 37.04294660430899,
      "pooled_RMSE": 50.76509825440273,
      "regime": 1,
      "retained_spectra": 353
    },
    "0:1:0": {
      "PB_MAE": 55.16526036428765,
      "PB_RMSE": 71.99205987196531,
      "budget": 1,
      "cohort": 0,
      "mean_patient_bias": 0.6045636936384565,
      "participants": 45,
      "pooled_MAE": 54.669654230699166,
      "pooled_RMSE": 71.69340754074163,
      "regime": 0,
      "retained_spectra": 353
    },
    "0:1:1": {
      "PB_MAE": 37.91880344292732,
      "PB_RMSE": 51.61059140988355,
      "budget": 1,
      "cohort": 0,
      "mean_patient_bias": -0.6027850431669072,
      "participants": 45,
      "pooled_MAE": 37.50535208405275,
      "pooled_RMSE": 51.396582733069835,
      "regime": 1,
      "retained_spectra": 353
    },
    "1:0:0": {
      "PB_MAE": 57.62020879037933,
      "PB_RMSE": 76.01022017731934,
      "budget": 0,
      "cohort": 1,
      "mean_patient_bias": 3.3995863207418866,
      "participants": 37,
      "pooled_MAE": 57.49514777018295,
      "pooled_RMSE": 76.11035153003826,
      "regime": 0,
      "retained_spectra": 290
    },
    "1:0:1": {
      "PB_MAE": 34.59747261910994,
      "PB_RMSE": 46.21387222016227,
      "budget": 0,
      "cohort": 1,
      "mean_patient_bias": -1.1120247601857682,
      "participants": 37,
      "pooled_MAE": 34.49695860893414,
      "pooled_RMSE": 46.27883379034666,
      "regime": 1,
      "retained_spectra": 290
    }
  },
  "prediction_lock_sha256": "f202e03d190943f3f1f78c78f93fd5679bc7b49cd24ae22308097a1c1e66cdec",
  "publication_conversion_performed": false,
  "restrictions": [
    "No Phase C replication claim.",
    "No longitudinal or repeated-day validation claim.",
    "No claim of within-person glucose tracking.",
    "No claim that participant identity effects have been isolated from session effects.",
    "No interpretation of spectrum-level performance as evidence of unseen-participant clinical validity.",
    "Evaluation-regime contrasts are not causal estimates of patient overlap alone.",
    "Cross-participant source ownership conflicts remain unresolved."
  ],
  "status": "PASS",
  "units": "mg/dL"
}
```

No Phase C replication claim.
No longitudinal or repeated-day validation claim.
No claim of within-person glucose tracking.
No claim that participant identity effects have been isolated from session effects.
No interpretation of spectrum-level performance as evidence of unseen-participant clinical validity.
Evaluation-regime contrasts are not causal estimates of patient overlap alone.
Cross-participant source ownership conflicts remain unresolved.

STOP. No figures or cross-project analysis authorized.
