"""Post hoc, descriptive MARD for the five validation tasks (read-only on the project folders).

MARD = mean of |prediction - reference| / reference x 100.
  pooled MARD           : mean over all held-out prediction events
  patient-balanced MARD : mean over patients of each patient's MARD

Inputs are the locked held-out predictions only; no model is refitted and nothing is selected.
Every input and every stored-metric authority file is authenticated against its exact entry in its
lock record. Joins are checked for identity and uniqueness, values for finiteness and positive
references, and the joined data must reproduce the stored PB-MAE, PB-RMSE, pooled MAE and pooled RMSE
of every task (absolute tolerance 1e-9). The results file is written only if every check passes; any
failure stops the run with a nonzero exit status (checks do not rely on `assert`).
External cohort (primary full-training analysis only): each participant has one reference, recovered
as mean(prediction_p) - Bias_p from the locked patient_metrics.csv. It is reproduced to stored numerical
precision (both regimes must give the same reference, and every stored MAE_p and MSE_p must be met).

Usage: python -I compute_mard.py STUDY_DIR NEW_OUTPUT_JSON   (an existing output file is never overwritten)
"""
import csv, json, hashlib, math, sys
from collections import Counter, defaultdict
from pathlib import Path

def fail(msg):
    print("FAIL:", msg, file=sys.stderr)
    sys.exit(1)

def check(cond, msg):
    if not cond:
        fail(msg)

STUDY = Path(sys.argv[1]); OUT = Path(sys.argv[2])
check(not OUT.exists(), f"output exists, refusing to overwrite: {OUT}")
P = STUDY / "Raman_Glucose_Project"
TOL = 1e-9

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def pin_sha256(rel, lock_rel):
    """The hash must appear in the lock line that names exactly this relative path."""
    h = sha(P / rel)
    for line in (P / lock_rel).read_text(encoding="utf-8").splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and parts[1].lstrip("*").strip() == rel:
            check(parts[0] == h, f"hash mismatch for {rel} in {lock_rel}")
            return h
    fail(f"{rel} not listed in {lock_rel}")

def pin_json(rel, lock_rel, match):
    """The hash must be the value of an entry whose JSON object identifies this file (match(key, obj))."""
    h = sha(P / rel)
    found = []
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if v == h and match(k, o):
                    found.append(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.load(open(P / lock_rel, encoding="utf-8")))
    check(found, f"{rel}: hash not bound to this file in {lock_rel}")
    return h

def rows(rel):
    with open(P / rel, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def fnum(x, what):
    v = float(x)
    check(math.isfinite(v), f"non-finite value: {what}")
    return v

def jget(rel, key):
    d = json.load(open(P / rel, encoding="utf-8"))
    for k in key.split("/"):
        d = d[k]
    return float(d)

def metrics(events):
    """events: list of (patient, prediction, reference); references must be > 0."""
    by = defaultdict(list)
    for g, yhat, y in events:
        check(y > 0, f"non-positive reference for patient {g}")
        by[g].append((yhat, y))
    mae_p, mse_p, mard_p = [], [], []
    for g in sorted(by):
        e = [(yh - y, y) for yh, y in by[g]]
        mae_p.append(sum(abs(r) for r, _ in e) / len(e))
        mse_p.append(sum(r * r for r, _ in e) / len(e))
        mard_p.append(100.0 * sum(abs(r) / y for r, y in e) / len(e))
    allr = [(yh - y, y) for _, yh, y in events]
    return {
        "n_patients": len(by), "n_prediction_events": len(events),
        "pb_mae": sum(mae_p) / len(mae_p), "pb_rmse": math.sqrt(sum(mse_p) / len(mse_p)),
        "pooled_mae": sum(abs(r) for r, _ in allr) / len(allr),
        "pooled_rmse": math.sqrt(sum(r * r for r, _ in allr) / len(allr)),
        "pooled_mard_percent": 100.0 * sum(abs(r) / y for r, y in allr) / len(allr),
        "patient_balanced_mard_percent": sum(mard_p) / len(mard_p),
        "min_reference": min(y for _, _, y in events),
    }

def gate(name, got, stored):
    res = {}
    for k, v in stored.items():
        d = abs(got[k] - v)
        check(d <= TOL, f"GATE {name} {k}: recomputed {got[k]!r} vs stored {v!r}")
        res[k] = {"stored": v, "recomputed": got[k], "abs_diff": d}
    return res

out = {"status": None, "tolerance": TOL, "input_sha256": {}, "authority_sha256": {}, "tasks": {}}

# ---- metadata (references for A-C) ----
MD = "01_raw_extracted/metadata.csv"
out["input_sha256"][MD] = pin_json(MD, "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/phase_b_final_evaluation_preflight.json",
                                   lambda k, o: str(o.get("id", "")).endswith(MD))
md_rows = rows(MD)
ids = [r["spectrum_id"] for r in md_rows]
check(len(ids) == len(set(ids)) == 4341, "metadata spectrum_id not unique or count != 4341")
meta = {r["spectrum_id"]: (r["patient_id"], fnum(r["glucose_mmol_L"], "metadata glucose"), r["source_row"]) for r in md_rows}

def join_ab(files, pred_col, name):
    ev, seen = [], set()
    for f in files:
        for r in rows(f):
            sid = r["spectrum_id"]
            check(sid in meta and sid not in seen, f"{name}: unknown or duplicate spectrum {sid}")
            seen.add(sid)
            g, y, src = meta[sid]
            check(g == r["patient_id"] and src == r["source_row"], f"{name}: patient/source_row mismatch for {sid}")
            ev.append((g, fnum(r[pred_col], f"{name} prediction {sid}"), y))
    check(seen == set(meta), f"{name}: spectrum set differs from the 4,341 metadata spectra")
    return ev

# ---- Phase A ----
FA = "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv"
out["input_sha256"][FA] = pin_json(FA, "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json", lambda k, o: k == FA)
A = "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json"
out["authority_sha256"][A] = pin_json(A, "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_final_evaluation_audit.json",
                                      lambda k, o: k == "phase_a_headline_metrics.json")
m = metrics(join_ab([FA], "prediction_glucose_mmol_L", "Phase A"))
m["gate"] = gate("Phase A", m, {"pb_mae": jget(A, "pb_mae/point_estimate_mmol_L"), "pb_rmse": jget(A, "pb_rmse/point_estimate_mmol_L"),
                                 "pooled_mae": jget(A, "pooled_mae_mmol_L"), "pooled_rmse": jget(A, "pooled_rmse_mmol_L")})
m["units_of_error_metrics"] = "mmol/L"
out["tasks"]["Phase A"] = m

# ---- Phase B ----
PRE = "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/phase_b_final_evaluation_preflight.json"
FB = [f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/outer_predictions_unreferenced.csv" for k in range(1, 6)]
for k, f in enumerate(FB, start=1):
    out["input_sha256"][f] = pin_json(f, PRE, lambda key, o, k=k: key == "prediction_file_sha256" and o.get("outer_fold") == k)
B = "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json"
out["authority_sha256"][B] = pin_sha256(B, "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_hashes.sha256")
m = metrics(join_ab(FB, "prediction_glucose_mmol_L", "Phase B"))
m["gate"] = gate("Phase B", m, {"pb_mae": jget(B, "phase_b/pb_mae/point_estimate_mmol_L"), "pb_rmse": jget(B, "phase_b/pb_rmse/point_estimate_mmol_L"),
                                 "pooled_mae": jget(B, "phase_b/pooled_mae_mmol_L"), "pooled_rmse": jget(B, "phase_b/pooled_rmse_mmol_L")})
m["units_of_error_metrics"] = "mmol/L"
out["tasks"]["Phase B"] = m

# ---- Phase C ----
CL = "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_evaluation_lock.sha256"
FC = "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_predictions_with_reference.csv"
C = "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json"
out["input_sha256"][FC] = pin_sha256(FC, CL)
out["authority_sha256"][C] = pin_sha256(C, CL)
ev, seen = [], set()
for r in rows(FC):
    sid = r["spectrum_id"]
    check(sid in meta and sid not in seen, f"Phase C: unknown or duplicate spectrum {sid}")
    seen.add(sid)
    g, y, src = meta[sid]
    check(g == r["patient_id"] and src == r["source_row"], f"Phase C: patient/source_row mismatch for {sid}")
    check(abs(fnum(r["glucose_mmol_L"], "Phase C glucose") - y) <= 1e-12, f"Phase C: reference differs from metadata for {sid}")
    ev.append((g, fnum(r["prediction_mmol_L"], f"Phase C prediction {sid}"), y))
check(len(seen) == 666 and len({e[0] for e in ev}) == 33, "Phase C: expected 666 unique spectra from 33 patients")
m = metrics(ev)
m["gate"] = gate("Phase C", m, {"pb_mae": jget(C, "primary_metrics/patient_balanced_mae/point_estimate_mmol_L"),
                                 "pb_rmse": jget(C, "primary_metrics/patient_balanced_rmse/point_estimate_mmol_L"),
                                 "pooled_mae": jget(C, "descriptive_pooled_metrics/pooled_mae_mmol_L"),
                                 "pooled_rmse": jget(C, "descriptive_pooled_metrics/pooled_rmse_mmol_L")})
m["units_of_error_metrics"] = "mmol/L"
out["tasks"]["Phase C"] = m

# ---- External, primary full-training analysis (cohort 0, budget 0) ----
XD = "08_external_replication/OSF_V32D4_wrist_replication_v1/"
FX, PM, SM, H = XD + "outer_predictions_reference_free.csv", XD + "patient_metrics.csv", XD + "outer_split_manifest.csv", XD + "headline_metrics.json"
out["input_sha256"][FX] = pin_sha256(FX, XD + "prediction_lock.sha256")
out["input_sha256"][PM] = pin_sha256(PM, XD + "results_lock.sha256")
out["input_sha256"][SM] = pin_sha256(SM, XD + "split_lock.sha256")
out["authority_sha256"][H] = pin_sha256(H, XD + "results_lock.sha256")
preds = [r for r in rows(FX) if r["cohort"] == "0" and r["budget"] == "0"]
pm = [r for r in rows(PM) if r["cohort"] == "0" and r["budget"] == "0"]
split = [r for r in rows(SM) if r["cohort"] == "0" and r["role"] == "test"]
refs = {}
for regime, name in (("0", "EXT-PD"), ("1", "EXT-SL")):
    sel = [r for r in preds if r["regime"] == regime]
    keys = [(r["repetition"], r["spectrum_id"]) for r in sel]
    check(len(keys) == len(set(keys)), f"{name}: duplicate (repetition, spectrum) prediction events")
    roster = {(r["repetition"], r["spectrum_id"]): (r["participant_id"], r["outer_fold"]) for r in split if r["regime"] == regime}
    check(set(keys) == set(roster), f"{name}: prediction events differ from the locked test roster")
    for r in sel:
        check(roster[(r["repetition"], r["spectrum_id"])] == (r["participant_id"], r["outer_fold"]), f"{name}: participant/fold mismatch {r['spectrum_id']}")
    stats_rows = [r for r in pm if r["regime"] == regime]
    cnt = Counter(r["participant_id"] for r in stats_rows)
    check(all(v == 1 for v in cnt.values()), f"{name}: more than one metrics row for a participant")
    stats = {r["participant_id"]: r for r in stats_rows}
    pr = defaultdict(list)
    for r in sel:
        pr[r["participant_id"]].append(fnum(r["prediction_mg_dL"], f"{name} prediction"))
    check(set(pr) == set(stats) and len(pr) == 45, f"{name}: participant sets differ or count != 45")
    ev, mae_res, mse_res = [], 0.0, 0.0
    for g, v in pr.items():
        s = stats[g]
        check(len(v) == int(s["retained_spectra"]) * int(s["repetitions"]), f"{name}: event count mismatch for participant {g}")
        ref = sum(v) / len(v) - fnum(s["Bias_p_mg_dL"], "Bias_p")
        check(ref > 0, f"{name}: non-positive recovered reference for participant {g}")
        mae_res = max(mae_res, abs(sum(abs(x - ref) for x in v) / len(v) - fnum(s["MAE_p_mg_dL"], "MAE_p")))
        mse_res = max(mse_res, abs(sum((x - ref) ** 2 for x in v) / len(v) - fnum(s["MSE_p_mg_dL_squared"], "MSE_p")))
        refs.setdefault(g, []).append(ref)
        ev += [(g, x, ref) for x in v]
    check(mae_res <= 1e-9 and mse_res <= 1e-6, f"{name}: participant MAE/MSE not reproduced ({mae_res}, {mse_res})")
    key = f"point_estimates/0:0:{regime}/"
    m = metrics(ev)
    m["gate"] = gate(name, m, {"pb_mae": jget(H, key + "PB_MAE"), "pb_rmse": jget(H, key + "PB_RMSE"),
                               "pooled_mae": jget(H, key + "pooled_MAE"), "pooled_rmse": jget(H, key + "pooled_RMSE")})
    m["participant_max_abs_residual"] = {"MAE_p_mg_dL": mae_res, "MSE_p_mg_dL_squared": mse_res}
    m["units_of_error_metrics"] = "mg/dL"
    out["tasks"][name] = m
agree = max(abs(v[0] - v[1]) for v in refs.values())
check(all(len(v) == 2 for v in refs.values()) and agree <= 1e-9, "external: the two regimes recover different references")
out["external_reference_regime_agreement_max_abs_mg_dL"] = agree

out["status"] = "PASS: inputs authenticated, joins checked, stored metrics reproduced"
with open(OUT, "x", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
for k, v in out["tasks"].items():
    print(f"{k:8s} n={v['n_patients']:2d}/{v['n_prediction_events']:4d}  pooled MARD {v['pooled_mard_percent']:.6f}%  PB-MARD {v['patient_balanced_mard_percent']:.6f}%  "
          f"max gate diff {max(x['abs_diff'] for x in v['gate'].values()):.2e}")
print("external reference agreement between regimes (mg/dL):", f"{agree:.2e}")
print(out["status"])
