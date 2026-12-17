"""Independent check of mard_results.json (separate code path: numpy arrays, own parsing and own hash checks).
Exits with status 1 on any mismatch or failed check.
Usage: python -I verify_mard.py STUDY_DIR mard_results.json"""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np

STUDY = Path(sys.argv[1]); RES = json.load(open(sys.argv[2], encoding="utf-8"))
P = STUDY / "Raman_Glucose_Project"
problems = []

def need(cond, msg):
    if not cond:
        problems.append(msg)

def table(rel):
    with open(P / rel, encoding="utf-8", newline="") as f:
        rd = csv.reader(f); head = next(rd)
        return head, [row for row in rd]

# 1. every recorded digest equals the file on disk and appears in a lock record next to the file name
LOCKS = {
    "01_raw_extracted/metadata.csv": "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/phase_b_final_evaluation_preflight.json",
    "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv": "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json",
    "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_predictions_with_reference.csv": "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_evaluation_lock.sha256",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/outer_predictions_reference_free.csv": "08_external_replication/OSF_V32D4_wrist_replication_v1/prediction_lock.sha256",
    "08_external_replication/OSF_V32D4_wrist_replication_v1/patient_metrics.csv": "08_external_replication/OSF_V32D4_wrist_replication_v1/results_lock.sha256",
}
for rel, digest in {**RES["input_sha256"], **RES["authority_sha256"]}.items():
    need(hashlib.sha256((P / rel).read_bytes()).hexdigest() == digest, f"digest differs on disk: {rel}")
    if rel in LOCKS:
        lines = (P / LOCKS[rel]).read_text(encoding="utf-8").splitlines()
        name = rel.split("/")[-1]
        hit = any(digest in ln and name in ln for ln in lines)
        if not hit:   # JSON: digest and file name within the same object (a few lines apart)
            idx = [i for i, ln in enumerate(lines) if digest in ln]
            hit = any(name in "".join(lines[max(0, i - 6): i + 6]) for i in idx)
        need(hit, f"digest of {rel} not found next to its name in {LOCKS[rel]}")

# 2. recompute MARD
h, m = table("01_raw_extracted/metadata.csv")
sid = [r[h.index("spectrum_id")] for r in m]
need(len(sid) == len(set(sid)), "metadata spectrum_id not unique")
gl = {r[h.index("spectrum_id")]: float(r[h.index("glucose_mmol_L")]) for r in m}

def mard_pair(pid, pred, ref, label):
    pid = np.asarray(pid)
    need(np.all(np.isfinite(pred)) and np.all(np.isfinite(ref)) and np.all(ref > 0), f"{label}: non-finite value or non-positive reference")
    ard = np.abs(pred - ref) / ref * 100.0
    pats = np.unique(pid)
    return ard.mean(), np.mean([ard[pid == p].mean() for p in pats]), len(pats), len(ard)

def from_files(rels, pcol, label):
    pid, pred, ref, ids = [], [], [], []
    for rel in rels:
        hh, data = table(rel)
        for r in data:
            s = r[hh.index("spectrum_id")]
            ids.append(s); pid.append(r[hh.index("patient_id")]); pred.append(float(r[hh.index(pcol)])); ref.append(gl[s])
    need(len(ids) == len(set(ids)), f"{label}: duplicate spectrum ids")
    return mard_pair(pid, np.array(pred), np.array(ref), label)

got = {}
got["Phase A"] = from_files(["05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv"], "prediction_glucose_mmol_L", "Phase A")
got["Phase B"] = from_files([f"05_modeling/phase_b_random_spectrum_leakage/runtime/outer_fold_0{k}/outer_predictions_unreferenced.csv" for k in range(1, 6)], "prediction_glucose_mmol_L", "Phase B")
got["Phase C"] = from_files(["05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_predictions_with_reference.csv"], "prediction_mmol_L", "Phase C")

X = "08_external_replication/OSF_V32D4_wrist_replication_v1/"
hp, dp = table(X + "outer_predictions_reference_free.csv")
hm, dm = table(X + "patient_metrics.csv")
for regime, name in (("0", "EXT-PD"), ("1", "EXT-SL")):
    sel = [r for r in dp if r[hp.index("cohort")] == "0" and r[hp.index("budget")] == "0" and r[hp.index("regime")] == regime]
    keys = [(r[hp.index("repetition")], r[hp.index("spectrum_id")]) for r in sel]
    need(len(keys) == len(set(keys)), f"{name}: duplicate prediction events")
    pid = np.array([r[hp.index("participant_id")] for r in sel]); pred = np.array([float(r[hp.index("prediction_mg_dL")]) for r in sel])
    mrows = [r for r in dm if r[hm.index("cohort")] == "0" and r[hm.index("budget")] == "0" and r[hm.index("regime")] == regime]
    need(len(mrows) == len({r[hm.index("participant_id")] for r in mrows}) == 45, f"{name}: metrics rows not one per participant")
    bias = {r[hm.index("participant_id")]: float(r[hm.index("Bias_p_mg_dL")]) for r in mrows}
    refp = {p: pred[pid == p].mean() - bias[p] for p in np.unique(pid)}
    print(f"{name}: recovered references, max distance from a whole mg/dL value = {max(abs(v - round(v)) for v in refp.values()):.2e}")
    got[name] = mard_pair(pid, pred, np.array([refp[p] for p in pid]), name)

for k, (pooled, pb, npat, nev) in got.items():
    r = RES["tasks"][k]
    d = max(abs(pooled - r["pooled_mard_percent"]), abs(pb - r["patient_balanced_mard_percent"]))
    need(d <= 1e-9, f"{k}: MARD differs from results by {d:.2e}")
    need((npat, nev) == (r["n_patients"], r["n_prediction_events"]), f"{k}: counts differ")
    print(f"{k:8s} pooled {pooled:.6f}%  PB {pb:.6f}%  n {npat}/{nev}  max diff vs results {d:.2e}")

if problems:
    print("VERIFY FAIL"); [print(" -", p) for p in problems]
    sys.exit(1)
print("VERIFY PASS")
