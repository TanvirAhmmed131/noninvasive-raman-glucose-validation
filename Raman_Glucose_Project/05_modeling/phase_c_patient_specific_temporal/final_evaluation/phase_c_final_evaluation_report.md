# Phase C Final Evaluation

**Status:** PASS

**Scientific label:** Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation.

## Cohort

- Eligible patients: 33
- Final-validation spectra: 666
- Identity coverage: 666/666

## Frozen primary metrics

- Patient-balanced MAE: 2.5060477729346413 mmol/L (95% bootstrap CI 2.2321182264680988 to 2.8146676978119283)
- Patient-balanced RMSE: 3.4286989736043036 mmol/L (95% bootstrap CI 2.9757393089733921 to 3.9615170634497625)
- Mean patient bias: 0.024433608802243233 mmol/L (95% bootstrap CI -0.42988727217252276 to 0.53727348640364869)

PB-RMSE is `sqrt(mean(MSE_p))`; it is not mean patient RMSE.

## Descriptive pooled metrics

- Pooled MAE: 2.5256951207888707 mmol/L
- Pooled RMSE: 3.4302829987791879 mmol/L

No pooled mean bias, Phase A/B comparison, optimism gap, additional metric, or publication figure was calculated.

## Governance

- Target source: `01_raw_extracted/metadata.csv`
- Target source SHA-256: `42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd`
- Script 35 SHA-256: `4bc5f6a5290d1d4b6101c2956683de3be4cdf286b13ce761cffc2df4ed4cceab`
- Preflight JSON SHA-256: `16571198f79e7497376b172217d11148f121a275fa00ff9967655914e88067d3`
- Patient manifest SHA-256: `c3005d0a6f44000f4d3b07c66cd1da33239feb60204fb10f67ab7a51cae845ad`
- Patient runtime remained byte-identical.
- The final-evaluation lock was written last.
