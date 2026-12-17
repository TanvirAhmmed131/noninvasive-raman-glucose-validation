"""Early partial check (read-only) of the multi-seed analysis: seed-20260804 replicate inner results vs the stored original runs.

For each phase and outer fold:
  1. every inner partition: per-patient MAE/MSE/bias rows vs stored inner patient metrics; successful-candidate sets
     vs the stored fit ledgers;
  2. candidate summary (valid flag, PB-MAE, PB-RMSE) from the replicate vs from the stored inner metrics;
  3. full candidate ranking from the replicate vs from the stored inner metrics;
  4. rank-1 (and, Phase A, the candidate the outer refit would land on) vs the selected candidate in the stored
     outer predictions.
Reads PROJECT_ROOT and RUN_OUT; writes only REPORT_JSON.
Usage: python -I -B 07_multiseed_replicate_early_check.py CODE_05 PROJECT_ROOT RUN_OUT REPORT_JSON
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

code, project, run_out, report = (Path(a).resolve() for a in sys.argv[1:5])
spec = importlib.util.spec_from_file_location("ms05", code)
M = importlib.util.module_from_spec(spec)
sys.modules["ms05"] = M
spec.loader.exec_module(M)  # defines functions only; nothing runs at import

joint = pd.read_csv(project / "02_audit/joint_preprocessing_model_registry.csv", float_precision="round_trip")
ca = project / "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints"
cb = project / "05_modeling/phase_b_random_spectrum_leakage/runtime"
pa = pd.read_csv(project / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv")
pbs = pd.concat([pd.read_csv(cb / f"outer_fold_{k:02d}/outer_predictions_unreferenced.csv") for k in range(1, 6)])
stored_sel = {"A": pa.groupby("outer_fold")["selected_joint_candidate_id"].first().to_dict(),
              "B": pbs.groupby("outer_fold")["selected_joint_candidate_id"].first().to_dict()}


def stored_paths(ph, k, j):
    if ph == "A":
        return ca / f"outer_fold_{k:02d}/inner_fold_{j:02d}_patient_metrics.csv", \
               ca / f"outer_fold_{k:02d}/inner_fold_{j:02d}_fit_ledger.csv"
    return cb / f"outer_fold_{k:02d}/inner_fold_{j:02d}/patient_metrics.csv", \
           cb / f"outer_fold_{k:02d}/inner_fold_{j:02d}/fit_ledger.csv"


def ok_set(led):
    m = ((led["fit_success"].astype(str) == "True") & (led["predict_success"].astype(str) == "True")
         & led["failure_code"].fillna("").astype(str).eq(""))
    return m


out = {"seed": M.ORIGINAL_SEED, "folds": {}}
worst = {"mae": 0.0, "mse": 0.0, "bias": 0.0}
all_ok = True
for ph in ("A", "B"):
    for k in range(1, 6):
        base = run_out / f"seed_{M.ORIGINAL_SEED}/phase_{ph}/outer_{k}"
        mine_m, mine_s, st_m, st_s, parts = [], [], [], [], {}
        for j in range(1, 5):
            mm = pd.read_csv(base / f"inner_{j}_metrics.csv")
            ms = pd.read_csv(base / f"inner_{j}_status.csv")
            spm, sled = stored_paths(ph, k, j)
            sm = pd.read_csv(spm).rename(columns={"mae_mmol_L": "mae", "mse_mmol2_L2": "mse", "bias_mmol_L": "bias"})
            sl = pd.read_csv(sled)
            ss = pd.DataFrame({"joint_candidate_id": sl["joint_candidate_id"], "success": ok_set(sl)})
            mg = mm.merge(sm[["joint_candidate_id", "patient_id", "mae", "mse", "bias"]],
                          on=["joint_candidate_id", "patient_id"], how="outer", indicator=True, suffixes=("", "_st"))
            d = {c: float((mg[c] - mg[c + "_st"]).abs().max()) for c in ("mae", "mse", "bias")}
            for c in d:
                worst[c] = max(worst[c], d[c])
            same_succ = (set(ms.loc[ms["success"].astype(str) == "True", "joint_candidate_id"])
                         == set(ss.loc[ss["success"], "joint_candidate_id"]))
            parts[j] = {"rows_only_one_side": int((mg["_merge"] != "both").sum()), "max_abs_diff": d,
                        "same_successful_candidates": bool(same_succ)}
            mine_m.append(mm); mine_s.append(ms); st_m.append(sm); st_s.append(ss)
        n_dev = 28 if ph == "A" else 4 * 35
        S_mine = M.summarize_inner(mine_m, mine_s, joint, n_dev)
        S_st = M.summarize_inner(st_m, st_s, joint, n_dev)
        same_valid = bool((S_mine["valid"].to_numpy() == S_st["valid"].to_numpy()).all())
        v = S_mine["valid"].to_numpy()
        sum_diff = {c: float(np.nanmax(np.abs(S_mine.loc[v, c].to_numpy() - S_st.loc[v, c].to_numpy())))
                    for c in ("pb_mae", "pb_rmse")}
        r_mine = [r["joint_candidate_id"] for r in M.rank(S_mine)]
        r_st = [r["joint_candidate_id"] for r in M.rank(S_st)]
        stored = stored_sel[ph][k]
        # Phase A refit falls back down the ranking; the stored selection must be the first candidate the original
        # refit accepted, so it must appear in the replicate ranking at the same position as in the stored ranking.
        pos_mine = r_mine.index(stored) + 1 if stored in r_mine else None
        pos_st = r_st.index(stored) + 1 if stored in r_st else None
        fold_ok = (all(p["rows_only_one_side"] == 0 and p["same_successful_candidates"]
                       and p["max_abs_diff"]["mae"] <= 1e-9 and p["max_abs_diff"]["mse"] <= 1e-8 for p in parts.values())
                   and same_valid and r_mine == r_st and pos_mine is not None and pos_mine == pos_st
                   and (ph == "A" or pos_mine == 1))
        all_ok &= fold_ok
        out["folds"][f"{ph}{k}"] = {
            "inner_partitions": parts, "same_valid_candidates": same_valid,
            "n_valid": int(v.sum()), "summary_max_abs_diff": sum_diff,
            "full_ranking_identical": r_mine == r_st, "replicate_rank1": r_mine[0],
            "stored_selected": stored, "stored_selected_position_replicate": pos_mine,
            "stored_selected_position_stored_metrics": pos_st, "fold_pass": bool(fold_ok)}
out["worst_inner_abs_diff"] = worst
out["ALL_PASS"] = bool(all_ok)
report.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps({"ALL_PASS": out["ALL_PASS"], "worst_inner_abs_diff": worst,
                  "folds": {f: {k2: v2[k2] for k2 in ("replicate_rank1", "stored_selected",
                                                      "stored_selected_position_replicate", "n_valid",
                                                      "full_ranking_identical", "summary_max_abs_diff", "fold_pass")}
                            for f, v2 in out["folds"].items()}}, indent=1))
