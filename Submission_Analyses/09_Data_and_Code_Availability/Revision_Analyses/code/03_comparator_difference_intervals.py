"""Intervals for the procedure-minus-comparator differences.

Item 8 applies the existing paired patient bootstrap to Phase A, Phase B, Phase C and EXT-PD minus their mean-value
comparators. Item 9 reports the Phase C intervals that the Phase C evaluation had already computed.

Nothing is refitted. Every patient-level error is recomputed from the locked prediction files and the reference values,
and checked against the stored patient metrics. The bootstrap reuses the stored settings exactly:
- Phases A and B: numpy.random.default_rng(20260804); per replicate, 7 patients drawn with replacement from each of the
  five Phase A outer-fold strata (sorted patient IDs), 10,000 replicates. The script first checks that its replicates
  reproduce the stored Phase A and Phase B replicate values, which shows that the draws are the same.
- Phase C: numpy.random.default_rng(20260804); per replicate, 33 patients drawn with replacement from the sorted
  eligible IDs, 10,000 replicates. No Phase C replicates were stored, so the draws are checked through the six stored
  interval endpoints (PB-MAE, PB-RMSE, bias), which this script reproduces to 1e-12.
- External cohort: the 10,000 stored participant draws (bootstrap_draws.csv), checked against the stored EXT-PD
  replicate values.
Interval: numpy.quantile(values, [0.025, 0.975], method="linear"). A non-finite replicate stops the run.
The same drawn patients enter the procedure and its comparator, so each difference is paired.

Usage:  python -I -B 03_comparator_difference_intervals.py STUDY_ROOT OUT_DIR
STUDY_ROOT contains Raman_Glucose_Project, Raman_Glucose_Publication_Workspace and "Submission_Analyses"
(read only). OUT_DIR receives the JSON summary and the replicate CSV files.
"""
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

STUDY = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
PROJ = STUDY / "Raman_Glucose_Project"
AUD = STUDY / "Raman_Glucose_Publication_Workspace" / "Publication_Audits"
RERUN01 = (STUDY / "Submission_Analyses" / "09_Data_and_Code_Availability" / "Revision_Analyses" / "outputs"
           / "item06_patient01_rerun_v2" / "final_predictions_unreferenced.csv")
SEED, B = 20260804, 10_000
ATOL = 1e-9


def check(cond, msg):
    if not cond:
        raise SystemExit("CHECK FAILED: " + msg)


def ci(values):
    lo, hi = np.quantile(values, [0.025, 0.975], method="linear")
    check(np.isfinite([lo, hi]).all(), "non-finite interval")
    return [float(lo), float(hi)]


def patient_metrics(df, unit, pred, ref):
    """Per-unit MAE, MSE and mean signed error, averaging over all predictions of the unit."""
    r = df[pred] - df[ref]
    g = pd.DataFrame({"unit": df[unit], "ae": r.abs(), "se": r ** 2, "e": r}).groupby("unit")
    out = pd.DataFrame({"n": g.size(), "mae": g["ae"].mean(), "mse": g["se"].mean(), "bias": g["e"].mean()})
    check(np.isfinite(out[["mae", "mse", "bias"]].to_numpy()).all(), "non-finite patient metric")
    return out


def same(a, b, msg, atol=ATOL):
    check(np.allclose(np.asarray(a, float), np.asarray(b, float), rtol=0, atol=atol), msg)


def pb(m):
    return float(m["mae"].mean()), float(np.sqrt(m["mse"].mean()))


meta = pd.read_csv(PROJ / "01_raw_extracted" / "metadata.csv")
check(meta["spectrum_id"].is_unique and len(meta) == 4341, "metadata identity")
ref = meta.set_index("spectrum_id")["glucose_mmol_L"]


def attach_ref(df):
    check(df["spectrum_id"].is_unique, "duplicate spectrum in prediction file")
    out = df.copy()
    out["ref"] = ref.reindex(out["spectrum_id"]).to_numpy()
    check(out["ref"].notna().all(), "prediction without reference")
    return out


# ---------------- Phase A and Phase B ----------------
pa = attach_ref(pd.read_csv(PROJ / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv"))
pb_parts = [pd.read_csv(PROJ / f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/outer_predictions_unreferenced.csv")
            for k in range(1, 6)]
pbm = attach_ref(pd.concat(pb_parts, ignore_index=True))
ca = attach_ref(pd.read_csv(AUD / "Phase_A_Training_Mean_Baseline_PostHoc_v1/baseline_predictions_reference_free.csv"))
cb = attach_ref(pd.read_csv(AUD / "Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1/baseline_predictions_reference_free.csv"))
for name, d in [("Phase A", pa), ("Phase B", pbm), ("Phase A comparator", ca), ("Phase B comparator", cb)]:
    check(len(d) == 4341 and set(d["spectrum_id"]) == set(ref.index), f"{name}: not all 4,341 spectra")

mA = patient_metrics(pa, "patient_id", "prediction_glucose_mmol_L", "ref")
mB = patient_metrics(pbm, "patient_id", "prediction_glucose_mmol_L", "ref")
mAc = patient_metrics(ca, "patient_id", "prediction_glucose_mmol_L", "ref")
mBc = patient_metrics(cb, "patient_id", "prediction_glucose_mmol_L", "ref")

sA = pd.read_csv(PROJ / "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv").set_index("patient_id")
sB = pd.read_csv(PROJ / "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv").set_index("patient_id")
sAc = pd.read_csv(AUD / "Phase_A_Training_Mean_Baseline_PostHoc_v1/baseline_patient_metrics.csv").set_index("patient_id")
sBc = pd.read_csv(AUD / "Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1/baseline_patient_metrics.csv").set_index("patient_id")
for name, m, s in [("Phase A", mA, sA), ("Phase B", mB, sB), ("Phase A comparator", mAc, sAc), ("Phase B comparator", mBc, sBc)]:
    s = s.reindex(m.index)
    same(m["mae"], s["mae_mmol_L"], f"{name}: patient MAE differs from stored")
    same(m["mse"], s["mse_mmol2_L2"], f"{name}: patient MSE differs from stored")
    check((m["n"].to_numpy() == s["n_spectra"].to_numpy()).all(), f"{name}: spectrum counts differ")
same(mA["bias"], sA.reindex(mA.index)["bias_mmol_L"], "Phase A bias differs")
same(mB["bias"], sB.reindex(mB.index)["bias_mmol_L"], "Phase B bias differs")

fold_of = pa.groupby("patient_id")["outer_fold"].agg(lambda s: s.unique().tolist())
check(fold_of.map(len).eq(1).all(), "patient in more than one Phase A fold")
fold_of = fold_of.map(lambda v: int(v[0]))
strata = {f: np.sort(fold_of[fold_of == f].index.to_numpy(dtype=np.int64)) for f in range(1, 6)}
check(all(len(v) == 7 for v in strata.values()), "Phase A strata are not 7 patients each")

ids = mA.index.to_numpy(dtype=np.int64)
pos = {int(p): i for i, p in enumerate(ids)}
arr = {k: (m.reindex(ids)["mae"].to_numpy(), m.reindex(ids)["mse"].to_numpy())
       for k, m in [("A", mA), ("B", mB), ("Ac", mAc), ("Bc", mBc)]}
rng = np.random.default_rng(SEED)
cols = ["A_mae", "A_rmse", "B_mae", "B_rmse", "Ac_mae", "Ac_rmse", "Bc_mae", "Bc_rmse"]
vals = np.empty((B, len(cols)))
for b in range(B):
    drawn = []
    for f in range(1, 6):
        drawn.extend(int(p) for p in rng.choice(strata[f], size=7, replace=True))
    idx = np.fromiter((pos[p] for p in drawn), dtype=np.int64, count=35)
    row = []
    for k in ["A", "B", "Ac", "Bc"]:
        row += [arr[k][0][idx].mean(), np.sqrt(arr[k][1][idx].mean())]
    vals[b] = row
check(np.isfinite(vals).all(), "invalid Phase A/B replicate")
rAB = pd.DataFrame(vals, columns=cols)
rAB.insert(0, "replicate", np.arange(1, B + 1))
stored = pd.read_csv(PROJ / "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_paired_bootstrap_replicates.csv")
same(rAB["A_mae"], stored["phase_a_pb_mae_mmol_L"], "Phase A replicates differ from the stored draws", 1e-12)
same(rAB["A_rmse"], stored["phase_a_pb_rmse_mmol_L"], "Phase A RMSE replicates differ", 1e-12)
same(rAB["B_mae"], stored["phase_b_pb_mae_mmol_L"], "Phase B replicates differ from the stored draws", 1e-12)
same(rAB["B_rmse"], stored["phase_b_pb_rmse_mmol_L"], "Phase B RMSE replicates differ", 1e-12)
for p in ["A", "B"]:
    rAB[f"{p}_minus_comp_mae"] = rAB[f"{p}_mae"] - rAB[f"{p}c_mae"]
    rAB[f"{p}_minus_comp_rmse"] = rAB[f"{p}_rmse"] - rAB[f"{p}c_rmse"]

# ---------------- Phase C ----------------
pc = pd.read_csv(PROJ / "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_predictions_with_reference.csv")
pc_ref = pc["glucose_mmol_L"].to_numpy()
pc = attach_ref(pc.drop(columns=["glucose_mmol_L"]))
same(pc["ref"], pc_ref, "Phase C reference differs from metadata", 1e-12)
cc = attach_ref(pd.read_csv(AUD / "Phase_C_Calibration_Mean_Baseline_PostHoc_v1/baseline_predictions_reference_free.csv"))
check(len(pc) == 666 and set(pc["spectrum_id"]) == set(cc["spectrum_id"]), "Phase C validation sets differ")
# The item-6 rerun must equal the stored patient-01 runtime predictions exactly. The final-evaluation CSV re-serialized
# all runtime predictions as text, which moves some values by at most a few 1e-15 (all patients), hence 1e-12 there.
r01 = pd.read_csv(RERUN01)
rt01 = pd.read_csv(PROJ / "05_modeling/phase_c_patient_specific_temporal/runtime/patient_01/final_predictions_unreferenced.csv")
x01 = rt01.merge(r01, on=["patient_id", "spectrum_id"], how="outer", indicator=True)
check(len(x01) == 20 and (x01["_merge"] == "both").all(), "patient 01 rerun rows do not match the stored runtime")
check(np.array_equal(x01["prediction_mmol_L_x"].to_numpy(), x01["prediction_mmol_L_y"].to_numpy()),
      "patient 01 rerun predictions differ from the stored runtime predictions")
s01 = pc[pc["patient_id"] == 1].merge(r01, on=["patient_id", "spectrum_id"], how="outer", indicator=True)
check(len(s01) == 20 and (s01["_merge"] == "both").all(), "patient 01 rerun rows do not match")
same(s01["prediction_mmol_L_x"], s01["prediction_mmol_L_y"], "patient 01 rerun differs from final evaluation", 1e-12)
mC = patient_metrics(pc, "patient_id", "prediction_mmol_L", "ref")
mCc = patient_metrics(cc, "patient_id", "prediction_glucose_mmol_L", "ref")
sC = pd.read_csv(PROJ / "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv").set_index("patient_id")
sCc = pd.read_csv(AUD / "Phase_C_Calibration_Mean_Baseline_PostHoc_v1/baseline_patient_metrics.csv").set_index("patient_id")
same(mC["mae"], sC.reindex(mC.index)["mae_mmol_L"], "Phase C patient MAE differs")
same(mC["mse"], sC.reindex(mC.index)["mse_mmol2_L2"], "Phase C patient MSE differs")
same(mC["bias"], sC.reindex(mC.index)["mean_bias_mmol_L"], "Phase C patient bias differs")
same(mCc["mae"], sCc.reindex(mCc.index)["mae_mmol_L"], "Phase C comparator MAE differs")
same(mCc["mse"], sCc.reindex(mCc.index)["mse_mmol2_L2"], "Phase C comparator MSE differs")
check(list(mC.index) == list(mCc.index) and len(mC) == 33, "Phase C patient sets differ")

idsC = np.sort(mC.index.to_numpy(dtype=np.int64))
posC = {int(p): i for i, p in enumerate(idsC)}
C = {k: (m.reindex(idsC)["mae"].to_numpy(), m.reindex(idsC)["mse"].to_numpy(), m.reindex(idsC)["bias"].to_numpy())
     for k, m in [("C", mC), ("Cc", mCc)]}
rng = np.random.default_rng(SEED)
valsC = np.empty((B, 5))
for b in range(B):
    drawn = rng.choice(idsC, size=33, replace=True)
    idx = np.fromiter((posC[int(p)] for p in drawn), dtype=np.int64, count=33)
    valsC[b] = [C["C"][0][idx].mean(), np.sqrt(C["C"][1][idx].mean()), C["C"][2][idx].mean(),
                C["Cc"][0][idx].mean(), np.sqrt(C["Cc"][1][idx].mean())]
check(np.isfinite(valsC).all(), "invalid Phase C replicate")
rC = pd.DataFrame(valsC, columns=["C_mae", "C_rmse", "C_bias", "Cc_mae", "Cc_rmse"])
rC.insert(0, "replicate", np.arange(1, B + 1))
rC["C_minus_comp_mae"] = rC["C_mae"] - rC["Cc_mae"]
rC["C_minus_comp_rmse"] = rC["C_rmse"] - rC["Cc_rmse"]
cm = json.loads((PROJ / "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json").read_text(encoding="utf-8"))["primary_metrics"]
stored_C = {k: [cm[n]["ci_95_percentile_mmol_L"]["lower"], cm[n]["ci_95_percentile_mmol_L"]["upper"]]
            for k, n in [("C_mae", "patient_balanced_mae"), ("C_rmse", "patient_balanced_rmse"), ("C_bias", "mean_patient_bias")]}
for k in stored_C:
    same(ci(rC[k]), stored_C[k], f"Phase C {k} interval differs from the stored interval", 1e-12)

# ---------------- External cohort (mg/dL) ----------------
EXT = PROJ / "08_external_replication/OSF_V32D4_wrist_replication_v1"
man = pd.read_csv(EXT / "participant_manifest.csv")
with zipfile.ZipFile(PROJ / "08_external_replication/v32d4-osfstorage-archive.zip") as z:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(z.read("Volunteers_information.xlsx")), data_only=True, read_only=True)
    rows = list(wb["Volunteers data"].iter_rows(values_only=True))
check(rows[0][1] == "ID" and rows[0][2] == "Glucose (mg/dL)", "workbook header differs")
book = {}
for r in rows[1:]:
    if r[1] is None:
        continue
    key = str(r[1]).strip()
    check(key not in book, f"duplicate workbook ID {key}")
    book[key] = float(r[2])
man = man[man["main"].astype(str).str.lower() == "true"]
check(len(man) == 45, "external manifest is not 45 participants")
ext_ref = {int(p): book[str(c).strip()] for p, c in zip(man["participant_id"], man["canonical_id"])}

def ext_metrics(df, pred):
    d = df.copy()
    d["ref"] = d["participant_id"].map(ext_ref)
    check(d["ref"].notna().all(), "external prediction without reference")
    return patient_metrics(d, "participant_id", pred, "ref")

op = pd.read_csv(EXT / "outer_predictions_reference_free.csv")
op = op[(op["cohort"] == 0) & (op["budget"] == 0) & (op["regime"] == 0)]
check(len(op) == 353 * 5, "EXT-PD primary rows are not 353 x 5")
mE = ext_metrics(op, "prediction_mg_dL")
sE = pd.read_csv(EXT / "patient_metrics.csv")
sE = sE[(sE["cohort"] == 0) & (sE["budget"] == 0) & (sE["regime"] == 0)].set_index("participant_id").reindex(mE.index)
same(mE["mae"], sE["MAE_p_mg_dL"], "EXT-PD participant MAE differs")
same(mE["mse"], sE["MSE_p_mg_dL_squared"], "EXT-PD participant MSE differs", 1e-7)
EB = AUD / "EXT_PD_Training_Mean_Baseline_PostHoc_v1"
sEc = pd.read_csv(EB / "participant_metrics.csv")
mEc = {}
for rule, fname in [("primary_spectrum_weighted", "primary_spectrum_weighted_predictions_reference_free.csv"),
                    ("sensitivity_participant_weighted", "sensitivity_participant_weighted_predictions_reference_free.csv")]:
    d = pd.read_csv(EB / fname)
    check(len(d) == 353 * 5, f"{rule}: rows are not 353 x 5")
    m = ext_metrics(d, "prediction_mg_dL")
    s = sEc[sEc["rule"] == rule].set_index("participant_id").reindex(m.index)
    same(m["mae"], s["MAE_mg_dL"], f"{rule}: participant MAE differs")
    same(m["mse"], s["MSE_mg_dL_squared"], f"{rule}: participant MSE differs", 1e-7)
    mEc[rule] = m

draws = pd.read_csv(EXT / "bootstrap_draws.csv").sort_values(["replicate", "draw_position"])
check(draws["replicate"].nunique() == B and draws.groupby("replicate").size().eq(45).all(), "stored external draws")
D = draws["participant_id"].to_numpy(dtype=np.int64).reshape(B, 45)
def ext_rep(m):
    mae = m["mae"].reindex(D.ravel()).to_numpy().reshape(B, 45).mean(axis=1)
    rmse = np.sqrt(m["mse"].reindex(D.ravel()).to_numpy().reshape(B, 45).mean(axis=1))
    return mae, rmse
rE = pd.DataFrame({"replicate": np.arange(1, B + 1)})
rE["E_mae"], rE["E_rmse"] = ext_rep(mE)
sbr = pd.read_csv(EXT / "bootstrap_results.csv").sort_values("replicate")
same(rE["E_mae"], sbr["EXT_PD_PB_MAE"], "EXT-PD replicates differ from the stored draws", 1e-9)
same(rE["E_rmse"], sbr["EXT_PD_PB_RMSE"], "EXT-PD RMSE replicates differ", 1e-9)
for tag, rule in [("sw", "primary_spectrum_weighted"), ("pw", "sensitivity_participant_weighted")]:
    rE[f"Ec_{tag}_mae"], rE[f"Ec_{tag}_rmse"] = ext_rep(mEc[rule])
    rE[f"E_minus_comp_{tag}_mae"] = rE["E_mae"] - rE[f"Ec_{tag}_mae"]
    rE[f"E_minus_comp_{tag}_rmse"] = rE["E_rmse"] - rE[f"Ec_{tag}_rmse"]
check(np.isfinite(rE.to_numpy()).all(), "invalid external replicate")

# ---------------- Summary ----------------
def entry(model, comp, reps, key, unit):
    est = model - comp
    lo, hi = ci(reps[key])
    e = {"procedure": model, "comparator": comp, "difference": est, "ci95": [lo, hi],
         "share_of_replicates_below_zero": float((reps[key] < 0).mean()), "unit": unit}
    if unit == "mg/dL":
        e["difference_mmol_L"] = est / 18.0
        e["ci95_mmol_L"] = [lo / 18.0, hi / 18.0]
    return e

res = {"description": __doc__.splitlines()[0], "seed_original_cohort": SEED,
       "external_draws": "stored bootstrap_draws.csv of the external evaluation (master seed 20260908)",
       "replicates": B, "quantile_method": "linear",
       "difference_direction": "procedure minus comparator; negative = lower procedure error"}
for p, m, mc in [("A", mA, mAc), ("B", mB, mBc)]:
    (a1, a2), (c1, c2) = pb(m), pb(mc)
    res[f"Phase_{p}_minus_comparator"] = {"PB_MAE": entry(a1, c1, rAB, f"{p}_minus_comp_mae", "mmol/L"),
                                          "PB_RMSE": entry(a2, c2, rAB, f"{p}_minus_comp_rmse", "mmol/L")}
(c1, c2), (k1, k2) = pb(mC), pb(mCc)
res["Phase_C_minus_comparator"] = {"PB_MAE": entry(c1, k1, rC, "C_minus_comp_mae", "mmol/L"),
                                   "PB_RMSE": entry(c2, k2, rC, "C_minus_comp_rmse", "mmol/L")}
res["Phase_C_intervals_item9"] = {"PB_MAE": [c1, ci(rC["C_mae"])], "PB_RMSE": [c2, ci(rC["C_rmse"])],
                                  "mean_patient_bias": [float(mC["bias"].mean()), ci(rC["C_bias"])],
                                  "matches_stored_phase_c_final_metrics": True}
e1, e2 = pb(mE)
for tag, rule in [("sw", "primary_spectrum_weighted"), ("pw", "sensitivity_participant_weighted")]:
    k1, k2 = pb(mEc[rule])
    res[f"EXT_PD_minus_comparator_{rule}"] = {"PB_MAE": entry(e1, k1, rE, f"E_minus_comp_{tag}_mae", "mg/dL"),
                                              "PB_RMSE": entry(e2, k2, rE, f"E_minus_comp_{tag}_rmse", "mg/dL")}
res["checks_passed"] = [
    "all patient/participant MAE and MSE recomputed from locked predictions match the stored metrics",
    "Phase A and Phase B replicates reproduce the stored paired-bootstrap replicates (same draws)",
    "Phase C intervals reproduce the six stored Phase C interval endpoints to 1e-12 (no Phase C replicates were stored)",
    "EXT-PD replicates reproduce the stored external bootstrap replicates (same draws)",
    "Phase C patient 01 stored predictions equal the item-6 rerun predictions",
]
OUT.mkdir(parents=True, exist_ok=True)
rAB.to_csv(OUT / "phase_ab_comparator_bootstrap_replicates.csv", index=False)
rC.to_csv(OUT / "phase_c_comparator_bootstrap_replicates.csv", index=False)
rE.to_csv(OUT / "ext_pd_comparator_bootstrap_replicates.csv", index=False)
(OUT / "comparator_difference_intervals.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
print(json.dumps(res, indent=2))
