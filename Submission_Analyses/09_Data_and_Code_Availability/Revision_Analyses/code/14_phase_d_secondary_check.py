"""Verify the stored secondary collection-depth analyses before they are
added to S1 Table.

The Phase D protocol (02_audit/phase_d_statistical_analysis_protocol.md, section 11) froze three secondary Spearman
tests with Benjamini-Hochberg adjustment (m = 3), a descriptive collection-depth group summary and a leave-one-patient-out
influence analysis. Their results are stored in 06_diagnostics/phase_d/results/ but were not reported. This script
recomputes all of them independently from the stored patient table and the locked Phase A predictions:
- the patient table's MAE, RMSE and bias equal those recomputed from the locked Phase A predictions;
- Spearman rho with average ranks; Monte Carlo permutation p-values with the frozen rule (numpy default_rng(seed),
  rng.permutation of the outcome vector, 100,000 permutations, abs(rho_perm) >= abs(rho_obs), (b + 1) / (B + 1)) and
  the frozen seeds 20260805 (SC-MAE), 20260806 (CD-RMSE), 20260807 (CD-bias);
- Benjamini-Hochberg q-values over the three p-values;
- group summaries for the frozen depth ranges 140-200, 240-270 and 280-320 um;
- the 35 leave-one-patient-out rho values for the primary association (collection depth vs Phase A MAE).
Every value is compared with the stored one; the run stops on any difference. Writes s1_table_values.json.

Usage:  python -I -B 14_phase_d_secondary_check.py STUDY_ROOT OUT_DIR
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rev_common import check, load_predictions, patient_metrics  # noqa: E402


def rho(x, y):
    xr, yr = rankdata(x, method="average"), rankdata(y, method="average")
    xc, yc = xr - xr.mean(), yr - yr.mean()
    return float(np.clip(np.dot(xc, yc) / np.sqrt(np.dot(xc, xc) * np.dot(yc, yc)), -1, 1))


def perm_p(x, y, seed, B=100_000):
    obs = rho(x, y)
    rng = np.random.default_rng(seed)
    b = sum(abs(rho(x, rng.permutation(np.asarray(y, np.float64)))) >= abs(obs) for _ in range(B))
    return (b + 1) / (B + 1)


def bh(p):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q


if __name__ == "__main__":
    study, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    R = study / "Raman_Glucose_Project/06_diagnostics/phase_d/results"
    pt = pd.read_csv(R / "phase_d_patient_analysis_table.csv")
    check(len(pt) == 35 and pt["patient_id"].is_unique, "patient table")
    mA = patient_metrics(load_predictions(study)["A"]).reindex(pt["patient_id"])
    check(np.allclose(pt["mae_mmol_L"], mA["mae"], rtol=0, atol=1e-9), "patient table MAE differs from locked predictions")
    check(np.allclose(pt["rmse_mmol_L"], np.sqrt(mA["mse"]), rtol=0, atol=1e-9), "patient table RMSE differs")
    check(np.allclose(pt["bias_mmol_L"], mA["bias"], rtol=0, atol=1e-9), "patient table bias differs")

    sec = pd.read_csv(R / "phase_d_secondary_results.csv").set_index("hypothesis_id")
    tests = {"SC_MAE": ("skin_thickness_um", "mae_mmol_L", 20260805),
             "CD_RMSE": ("collection_depth_um", "rmse_mmol_L", 20260806),
             "CD_BIAS": ("collection_depth_um", "bias_mmol_L", 20260807)}
    res = {}
    for h, (x, y, seed) in tests.items():
        r, p = rho(pt[x].to_numpy(float), pt[y].to_numpy(float)), perm_p(pt[x].to_numpy(float), pt[y].to_numpy(float), seed)
        check(abs(r - sec.loc[h, "spearman_rho"]) < 1e-12, f"{h} rho differs")
        check(abs(p - sec.loc[h, "nominal_monte_carlo_p_value"]) < 1e-12, f"{h} p differs")
        res[h] = {"n": 35, "rho": r, "p": p}
    q = bh([res[h]["p"] for h in tests])
    for h, qq in zip(tests, q):
        check(abs(qq - sec.loc[h, "bh_adjusted_q_value"]) < 1e-12, f"{h} q differs")
        res[h]["q_bh"] = float(qq)

    groups = pd.read_csv(R / "phase_d_cd_group_summary.csv").set_index("cd_group")
    gres = {}
    for name, lo, hi in (("CD_140_200", 140, 200), ("CD_240_270", 240, 270), ("CD_280_320", 280, 320)):
        v = pt.loc[pt["collection_depth_um"].between(lo, hi), "mae_mmol_L"]
        s = groups.loc[name]
        check(len(v) == s["n_patients"] and np.allclose([v.mean(), v.median(), v.min(), v.max()],
                                                       [s["mean_mae_mmol_L"], s["median_mae_mmol_L"],
                                                        s["minimum_mae_mmol_L"], s["maximum_mae_mmol_L"]],
                                                       rtol=0, atol=1e-12), f"{name} differs")
        gres[name] = {"n": int(len(v)), "mean": float(v.mean()), "median": float(v.median()),
                      "min": float(v.min()), "max": float(v.max())}
    unmapped = ~(pt["collection_depth_um"].between(140, 200) | pt["collection_depth_um"].between(240, 270)
                 | pt["collection_depth_um"].between(280, 320))
    check(int(unmapped.sum()) == 0 and groups.loc["UNMAPPED", "n_patients"] == 0, "unmapped patients")

    loo = pd.read_csv(R / "phase_d_leave_one_out_influence.csv").set_index("omitted_patient_id")
    full = rho(pt["collection_depth_um"].to_numpy(float), pt["mae_mmol_L"].to_numpy(float))
    vals = {}
    for p in pt["patient_id"]:
        k = pt["patient_id"] != p
        vals[int(p)] = rho(pt.loc[k, "collection_depth_um"].to_numpy(float), pt.loc[k, "mae_mmol_L"].to_numpy(float))
        check(abs(vals[int(p)] - loo.loc[p, "spearman_rho_without_patient"]) < 1e-12, f"LOO {p} differs")
    v = np.array(list(vals.values()))
    lres = {"full_rho": full, "min": float(v.min()), "max": float(v.max()),
            "largest_abs_change": float(np.abs(v - full).max()),
            "n_sign_reversals": int(np.sum(np.sign(v) != np.sign(full))),
            "sign_reversal_patients": [p for p, x in vals.items() if np.sign(x) != np.sign(full)]}
    doc = {"secondary_tests": res, "depth_groups": gres, "leave_one_out": lres, "all_values_match_stored": True}
    (out / "s1_table_values.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(json.dumps(doc, indent=2))
