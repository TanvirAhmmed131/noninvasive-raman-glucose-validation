# Independent external replication of validation-design sensitivity in OSF V32D4 wrist spectra

Unit convention: **mmol/L (mg/dL)**

| Analysis set | Participants | Retained spectra | EXT-PD PB-MAE | EXT-PD PB-RMSE | EXT-SL PB-MAE | EXT-SL PB-RMSE | D_MAE | D_RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary full-training | 45 | 353 | 3.004 (54.075502573771196) | 3.934 (70.80447449651439) | 2.080 (37.4457683370608) | 2.832 (50.98312976712395) | 0.924 (16.629734236710398); conditional 95% interval 0.568–1.283 (10.217286144479983–23.101120630292307) | 1.101 (19.82134472939044); conditional 95% interval 0.612–1.518 (11.015518362377797–27.321928069699915) |
| Matched-training-count sensitivity | 45 | 353 | 3.065 (55.16526036428765) | 4.000 (71.99205987196531) | 2.107 (37.91880344292732) | 2.867 (51.61059140988355) | 0.958 (17.246456921360327) | 1.132 (20.381468462081763) |
| Provenance-exclusion sensitivity | 37 | 290 | 3.201 (57.62020879037933) | 4.223 (76.01022017731934) | 1.922 (34.59747261910994) | 2.567 (46.21387222016227) | 1.279 (23.022736171269386) | 1.655 (29.796347957157067) |

Note: EXT-PD is participant-disjoint unseen-participant evaluation. EXT-SL is an intentional participant-stratified spectrum-level same-participant leakage stress test and is not a valid estimate of unseen-participant generalization. D_MAE and D_RMSE compare complete evaluation procedures, including tuning, and are not causal estimates of patient overlap alone. These are conditional participant-bootstrap uncertainty intervals based on the frozen repeated-CV predictions. They do not capture the full variability from training, tuning, or recruitment of a new cohort, and nominal population coverage is not established. mmol/L values are publication-only deterministic harmonizations obtained by division of canonical mg/dL values by 18.0; machine-readable scientific authority remains in mg/dL. No cross-dataset pooling or inference is authorized.

<!--
GOVERNED_TABLE4_PROVENANCE
authorized_renderer_source_sha256: 4fc3316275a1ec2eaf0dc49d5390390e31158357e89aea90f37e63fab42a0af1
authority_sha256: ec9a3fa6f196c9cb7c45ecbf41252cffa344d86c339501ba16729ab88269b065  02_audit/external_replication_publication_integration_protocol.md
authority_sha256: cda32701d1328e0efcb16042dfdbb1729a219a1b41bdbb0dad25aaa913a92e21  07_publication/external_replication_publication_integration_plan.md
authority_sha256: 4013ba8419703da6a692f8f6e259ad694d6eefcf76e73c3e3fe78c65275aeac6  08_external_replication/OSF_V32D4_wrist_replication_v1/headline_metrics.json
authority_sha256: 6fd653b61a74cec60ec1cd37bf5ff1e7e660c33df085902383802fce2b693c06  08_external_replication/OSF_V32D4_wrist_replication_v1/results_lock.sha256
authority_sha256: 2fc272594eb34abf8be73ea26abd11b18b96f835003a98e05ea9c40126d44929  07_publication/external_replication_osf_v32d4_wrist_publication_harmonization.json
operation_counter_metric_calculations: 0
operation_counter_conversions: 0
operation_counter_model_operations: 0
operation_counter_predictions: 0
operation_counter_bootstrap: 0
operation_counter_inference: 0
operation_counter_cross_dataset_calculations: 0
protected_publication_artifacts_modified: 0
END_GOVERNED_TABLE4_PROVENANCE
-->
