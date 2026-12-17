"""Repeat the Phase A and Phase B nested cross-validation with other seeds.

Only the random fold assignment changes. Everything else follows the original runs:
- folds: Phase A uses KFold(5, shuffle=True, random_state=seed) on the sorted patient IDs and, inside outer fold k,
  KFold(4, shuffle=True, random_state=seed + k) on the 28 sorted development patients (08_code/15_...py).
  Phase B uses StratifiedKFold(5, shuffle=True, random_state=seed) on the spectra in source_row order with patient_id
  as the label and, inside outer fold k, StratifiedKFold(4, shuffle=True, random_state=seed + k) (08_code/21_...py);
- candidates: the 129 joint candidates of 02_audit/joint_preprocessing_model_registry.csv, fitted with the frozen
  numerical code 08_code/raman_preprocessing.py and raman_models.py (imported, unmodified). Phase A uses the frozen
  classes as they are. Phase B training sets contain all 35 patients, which the frozen classes refuse; as in the
  Phase B adapters, the patient-count guards are skipped and the frozen numerical fit is executed unchanged;
- a candidate-fold is invalid after any exception (including ConvergenceWarning, which the frozen class raises);
  a candidate is valid only if all four inner folds succeed;
- selection: patient-balanced inner MAE, then RMSE, tolerance 1e-12, then preprocessing rank, model-family rank,
  within-family rank and candidate ID (same function as both original runs). Phase A averages the 28 patient rows,
  Phase B the 4 x 35 patient-fold rows;
- threading: BLAS threading changes the EMSC least-squares output at the 1e-15 level, which the iterative Ridge (lsqr)
  solver can amplify (PP03 + Ridge differed by up to 0.05 mmol/L in inner MAE). The stored runs are reproduced exactly
  only when every step is single-threaded, so each inner and outer task runs entirely under a 1-thread BLAS limit;
- refit on the outer development set: Phase A falls back to the next-ranked candidate if a refit fails, Phase B uses
  rank 1 only (both as in the original runs); then the outer test spectra are predicted. No prediction is clipped.

Subcommands (PROJECT_ROOT is read only; all output goes to OUT_DIR):
  validate PROJECT_ROOT OUT_DIR                      checks the runner against the stored seed-20260804 runs
  inner    PROJECT_ROOT OUT_DIR SEED PHASE OUTER INNER
  outer    PROJECT_ROOT OUT_DIR SEED PHASE OUTER
  run      PROJECT_ROOT OUT_DIR SEED[,SEED...] WORKERS   schedules all inner and outer tasks in parallel
  summarize PROJECT_ROOT OUT_DIR
Run as: python -I -B 05_multiseed_nested_cv.py ...
"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, StratifiedKFold
from threadpoolctl import threadpool_limits

PIPELINES = ("PP00_RAW_MC", "PP01_SG15P1_MC", "PP02_SG15P1_SNV_MC", "PP03_SG15P1_EMSC6_MC")
TIE = 1e-12
ORIGINAL_SEED = 20260804


# ----------------------------------------------------------------------------------------------------------- setup
def setup(project: Path):
    sys.path.insert(0, str(project / "08_code"))
    import raman_preprocessing as RP
    import raman_models as RM
    return RP, RM


def load_inputs(project: Path):
    meta = pd.read_csv(project / "01_raw_extracted" / "metadata.csv", float_precision="round_trip")
    if not np.array_equal(meta["source_row"].to_numpy(), np.arange(len(meta))):
        raise SystemExit("metadata is not in source_row order")
    spectra = np.load(project / "01_raw_extracted" / "spectra.npy", allow_pickle=False, mmap_mode="r")
    axis = np.load(project / "01_raw_extracted" / "raman_axis.npy", allow_pickle=False)
    joint = pd.read_csv(project / "02_audit" / "joint_preprocessing_model_registry.csv", float_precision="round_trip")
    models = pd.read_csv(project / "02_audit" / "model_candidate_registry.csv", float_precision="round_trip")
    if len(joint) != 129 or spectra.shape != (4341, 940):
        raise SystemExit("unexpected registry or spectra dimensions")
    return meta, spectra, axis, joint, {r["model_config_id"]: r for r in models.to_dict("records")}


# ----------------------------------------------------------------------------------------------------------- folds
def folds(meta: pd.DataFrame, seed: int, phase: str) -> pd.DataFrame:
    """One row per (outer_fold, spectrum): outer_test (bool) and inner_fold (1..4 for development spectra)."""
    rows = []
    if phase == "A":
        pids = np.array(sorted(meta["patient_id"].unique()), dtype=np.int64)
        outer_of = {}
        for k, (_, te) in enumerate(KFold(5, shuffle=True, random_state=seed).split(pids), start=1):
            for p in pids[te]:
                outer_of[int(p)] = k
        for k in range(1, 6):
            dev = pids[[outer_of[int(p)] != k for p in pids]]
            inner_of = {}
            for j, (_, va) in enumerate(KFold(4, shuffle=True, random_state=seed + k).split(dev), start=1):
                for p in dev[va]:
                    inner_of[int(p)] = j
            rows.append(pd.DataFrame({"outer_fold": k, "spectrum_id": meta["spectrum_id"],
                                      "outer_test": meta["patient_id"].map(outer_of).eq(k).to_numpy(),
                                      "inner_fold": meta["patient_id"].map(inner_of).fillna(0).astype(int).to_numpy()}))
    else:
        labels = meta["patient_id"].to_numpy(dtype=np.int64)
        outer = np.zeros(len(meta), dtype=np.int64)
        for k, (_, te) in enumerate(StratifiedKFold(5, shuffle=True, random_state=seed)
                                    .split(np.zeros((len(meta), 1), np.uint8), labels), start=1):
            outer[te] = k
        for k in range(1, 6):
            dev_pos = np.flatnonzero(outer != k)  # source_row order
            inner = np.zeros(len(meta), dtype=np.int64)
            for j, (_, va) in enumerate(StratifiedKFold(4, shuffle=True, random_state=seed + k)
                                        .split(np.zeros((len(dev_pos), 1), np.uint8), labels[dev_pos]), start=1):
                inner[dev_pos[va]] = j
            rows.append(pd.DataFrame({"outer_fold": k, "spectrum_id": meta["spectrum_id"],
                                      "outer_test": outer == k, "inner_fold": inner}))
    return pd.concat(rows, ignore_index=True)


# ------------------------------------------------------------------------------------------------ numerical classes
def classes(RP, RM, phase: str):
    if phase == "A":
        return RP.RamanPreprocessor, RM.FrozenRamanRegressor

    class PreB(RP.RamanPreprocessor):
        def fit(self, X_train, spectrum_ids, patient_ids):  # frozen fit without the patient-count guards
            X = self._validate_matrix(X_train)
            ids = self._validate_spectrum_ids(spectrum_ids, X.shape[0])
            patients = self._validate_patient_ids(patient_ids, X.shape[0])
            unique_patients = np.unique(patients)
            order = np.argsort(ids, kind="mergesort")
            X, ids, patients = X[order], ids[order], patients[order]
            self.training_patient_ids = np.sort(unique_patients)
            self.training_spectrum_count = int(X.shape[0])
            self.emsc_reference = None
            if self.pipeline_id == "PP03_SG15P1_EMSC6_MC":
                smoothed = self._savgol(X)
                self.emsc_reference = np.mean(smoothed, axis=0, dtype=np.float64)
                self.emsc_reference.setflags(write=False)
            prior, _ = self._prior_operations(X)
            self.center_vector = np.mean(prior, axis=0, dtype=np.float64)
            self.center_vector.setflags(write=False)
            self.shared_state_hash = "phase_b_revision"
            self.is_fitted = True
            return self

    class ModB(RM.FrozenRamanRegressor):
        def fit(self, X_train, y_train, spectrum_ids, patient_ids):  # frozen fit without the patient-count guards
            X = self._X(X_train)
            y = np.asarray(np.asarray(y_train), dtype=np.float64)
            if y.ndim != 1 or len(y) != len(X) or not np.isfinite(y).all():
                raise RM.ModelContractError("y_train must be finite and match X rows.", "INVALID_Y")
            ids = self._spectrum_ids(spectrum_ids, len(X))
            self._patient_ids(patient_ids, len(X))
            order = np.argsort(ids, kind="mergesort")
            X, y = X[order], y[order]
            self.scaler = RM.StandardScaler(**RM.SCALER_PARAMETERS) if self.uses_scaler else None
            if self.scaler is not None:
                X_fit = self.scaler.fit_transform(X)
                if not all(RM._finite(getattr(self.scaler, n)) for n in ("mean_", "var_", "scale_")):
                    raise RM.ModelNumericalError("Non-finite scaler state.", "NONFINITE_SCALER_STATE")
            else:
                X_fit = X
            self.estimator = self._estimator()
            self.warning_messages = self._fit_with_warning_capture(self.estimator, X_fit, y)
            self._validate_estimator_state()
            self.complete_model_state_hash = "phase_b_revision"
            self.is_fitted = True
            return self

    return PreB, ModB


# ------------------------------------------------------------------------------------------------------- inner task
def run_inner(project: Path, out: Path, seed: int, phase: str, k: int, j: int, assignment: pd.DataFrame | None = None):
    with threadpool_limits(limits=1):
        return _run_inner(project, out, seed, phase, k, j, assignment)


def _run_inner(project: Path, out: Path, seed: int, phase: str, k: int, j: int, assignment: pd.DataFrame | None = None):
    target = out / f"seed_{seed}" / f"phase_{phase}" / f"outer_{k}" / f"inner_{j}_metrics.csv"
    if target.exists():
        return str(target)
    RP, RM = setup(project)
    meta, spectra, axis, joint, cfg = load_inputs(project)
    Pre, Mod = classes(RP, RM, phase)
    a = folds(meta, seed, phase) if assignment is None else assignment
    a = a[a["outer_fold"] == k].merge(meta[["spectrum_id", "source_row", "patient_id"]], on="spectrum_id")
    dev = a[~a["outer_test"]]
    tr = dev[dev["inner_fold"] != j].sort_values("spectrum_id", kind="mergesort")
    va = dev[dev["inner_fold"] == j].sort_values("spectrum_id", kind="mergesort")
    y = meta.set_index("spectrum_id")["glucose_mmol_L"]
    Xtr = np.asarray(spectra[tr["source_row"].to_numpy(int)], dtype=np.float64)
    Xva = np.asarray(spectra[va["source_row"].to_numpy(int)], dtype=np.float64)
    ytr, yva = y.reindex(tr["spectrum_id"]).to_numpy(), y.reindex(va["spectrum_id"]).to_numpy()
    idtr, ptr = tr["spectrum_id"].to_numpy(str), tr["patient_id"].to_numpy(int)
    pva = va["patient_id"].to_numpy(int)
    metric_rows, status_rows = [], []
    for pipe in PIPELINES:
        cands = joint[joint["pipeline_id"] == pipe].to_dict("records")
        try:
            pre = Pre(pipe, axis, "INNER_TRAIN", k, j)
            pre.fit(Xtr, idtr, ptr)
            Ttr, Tva = pre.transform(Xtr), pre.transform(Xva)
        except Exception as exc:
            for c in cands:
                status_rows.append({"joint_candidate_id": c["joint_candidate_id"], "success": False,
                                    "failure": f"PREPROCESSING:{type(exc).__name__}:{exc}"[:300], "n_pred": 0})
            continue
        for c in cands:
            t0 = time.perf_counter()
            try:
                m = Mod(cfg[c["model_config_id"]], "INNER_TRAIN", k, j)
                with threadpool_limits(limits=1):
                    m.fit(Ttr, ytr, idtr, ptr)
                    pred = m.predict(Tva)
            except Exception as exc:
                status_rows.append({"joint_candidate_id": c["joint_candidate_id"], "success": False,
                                    "failure": f"{type(exc).__name__}:{exc}"[:300], "n_pred": 0,
                                    "seconds": time.perf_counter() - t0})
                continue
            status_rows.append({"joint_candidate_id": c["joint_candidate_id"], "success": True, "failure": "",
                                "n_pred": len(pred), "seconds": time.perf_counter() - t0})
            r = pred - yva
            for p in np.unique(pva):
                mk = pva == p
                metric_rows.append({"joint_candidate_id": c["joint_candidate_id"], "patient_id": int(p),
                                    "n": int(mk.sum()), "mae": float(np.mean(np.abs(r[mk]))),
                                    "mse": float(np.mean(r[mk] ** 2)), "bias": float(np.mean(r[mk]))})
    target.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(status_rows).to_csv(target.with_name(f"inner_{j}_status.csv"), index=False)
    tmp = target.with_suffix(".tmp")
    pd.DataFrame(metric_rows).to_csv(tmp, index=False)
    os.replace(tmp, target)  # the metrics file is written last and marks completion
    return str(target)


# ------------------------------------------------------------------------------------------------------- selection
def rank(summary: pd.DataFrame) -> list[dict]:
    remaining = summary[summary["valid"]].to_dict("records")
    ranked = []
    while remaining:
        best = remaining[0]
        for row in remaining[1:]:
            for metric in ("pb_mae", "pb_rmse"):
                d = float(row[metric]) - float(best[metric])
                if abs(d) < TIE:
                    continue
                if d < 0:
                    best = row
                break
            else:
                key = lambda r: (int(r["preprocessing_complexity_rank"]), int(r["model_family_complexity_rank"]),
                                 int(r["within_family_rank"]), str(r["joint_candidate_id"]))
                if key(row) < key(best):
                    best = row
        ranked.append(best)
        remaining.remove(best)
    return ranked


def summarize_inner(metrics: list[pd.DataFrame], status: list[pd.DataFrame], joint: pd.DataFrame,
                    expected_rows: int) -> pd.DataFrame:
    mt, st = pd.concat(metrics, ignore_index=True), pd.concat(status, ignore_index=True)
    rows = []
    for c in joint.to_dict("records"):
        cid = c["joint_candidate_id"]
        s = st[st["joint_candidate_id"] == cid]
        m = mt[mt["joint_candidate_id"] == cid]
        valid = bool(len(s) == 4 and s["success"].map(lambda v: str(v) == "True").all() and len(m) == expected_rows
                     and np.isfinite(m[["mae", "mse", "bias"]].to_numpy(float)).all())
        rows.append({**{k: c[k] for k in ("joint_candidate_id", "pipeline_id", "model_config_id",
                                          "preprocessing_complexity_rank", "model_family_complexity_rank",
                                          "within_family_rank")},
                     "valid": valid, "pb_mae": float(m["mae"].mean()) if valid else np.nan,
                     "pb_rmse": float(np.sqrt(m["mse"].mean())) if valid else np.nan})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------------- outer task
def run_outer(project: Path, out: Path, seed: int, phase: str, k: int, assignment: pd.DataFrame | None = None,
              forced_candidate: str | None = None):
    with threadpool_limits(limits=1):
        return _run_outer(project, out, seed, phase, k, assignment, forced_candidate)


def _run_outer(project: Path, out: Path, seed: int, phase: str, k: int, assignment: pd.DataFrame | None = None,
               forced_candidate: str | None = None):
    base = out / f"seed_{seed}" / f"phase_{phase}" / f"outer_{k}"
    target = base / "outer_predictions.csv"
    if target.exists() and forced_candidate is None:
        return str(target)
    RP, RM = setup(project)
    meta, spectra, axis, joint, cfg = load_inputs(project)
    Pre, Mod = classes(RP, RM, phase)
    a = folds(meta, seed, phase) if assignment is None else assignment
    a = a[a["outer_fold"] == k].merge(meta[["spectrum_id", "source_row", "patient_id"]], on="spectrum_id")
    dev = a[~a["outer_test"]].sort_values("spectrum_id", kind="mergesort")
    test = a[a["outer_test"]].sort_values("spectrum_id", kind="mergesort")
    if forced_candidate is None:
        n_dev_patients = dev["patient_id"].nunique()
        expected = n_dev_patients if phase == "A" else 4 * n_dev_patients
        summary = summarize_inner([pd.read_csv(base / f"inner_{j}_metrics.csv") for j in range(1, 5)],
                                  [pd.read_csv(base / f"inner_{j}_status.csv") for j in range(1, 5)], joint, expected)
        summary.to_csv(base / "candidate_summary.csv", index=False)
        ranked = rank(summary)
        if not ranked:
            raise SystemExit(f"no valid candidate: seed {seed} phase {phase} outer {k}")
        attempts = ranked if phase == "A" else ranked[:1]
    else:
        attempts = [joint[joint["joint_candidate_id"] == forced_candidate].iloc[0].to_dict()]
    y = meta.set_index("spectrum_id")["glucose_mmol_L"]
    Xd = np.asarray(spectra[dev["source_row"].to_numpy(int)], dtype=np.float64)
    yd = y.reindex(dev["spectrum_id"]).to_numpy()
    tried, chosen = [], None
    for c in attempts:
        try:
            pre = Pre(c["pipeline_id"], axis, "OUTER_DEVELOPMENT_REFIT", k, None)
            pre.fit(Xd, dev["spectrum_id"].to_numpy(str), dev["patient_id"].to_numpy(int))
            Td = pre.transform(Xd)
            m = Mod(cfg[c["model_config_id"]], "OUTER_DEVELOPMENT_REFIT", k, None)
            with threadpool_limits(limits=1):
                m.fit(Td, yd, dev["spectrum_id"].to_numpy(str), dev["patient_id"].to_numpy(int))
            chosen = c
            tried.append({"candidate": c["joint_candidate_id"], "refit": "ok"})
            break
        except Exception as exc:
            tried.append({"candidate": c["joint_candidate_id"], "refit": f"{type(exc).__name__}:{exc}"[:300]})
    if chosen is None:
        raise SystemExit(f"all refits failed: seed {seed} phase {phase} outer {k}")
    Xt = np.asarray(spectra[test["source_row"].to_numpy(int)], dtype=np.float64)
    Tt = pre.transform(Xt)
    with threadpool_limits(limits=1):
        pred = m.predict(Tt)
    frame = pd.DataFrame({"spectrum_id": test["spectrum_id"].to_numpy(), "patient_id": test["patient_id"].to_numpy(),
                          "outer_fold": k, "selected_joint_candidate_id": chosen["joint_candidate_id"],
                          "prediction_mmol_L": pred})
    if forced_candidate is not None:
        return frame
    (base / "selection.json").write_text(json.dumps({"seed": seed, "phase": phase, "outer_fold": k,
                                                     "selected": chosen["joint_candidate_id"],
                                                     "refit_attempts": tried}, indent=2), encoding="utf-8")
    tmp = target.with_suffix(".tmp")
    frame.to_csv(tmp, index=False)
    os.replace(tmp, target)
    return str(target)


# ----------------------------------------------------------------------------------------------------------- run
def _inner_job(args):
    return run_inner(*args)


def _outer_job(args):
    return run_outer(*args)


def run_all(project: Path, out: Path, seeds: list[int], workers: int):
    meta = load_inputs(project)[0]
    pending_inner = {}
    for s in seeds:
        for ph in ("A", "B"):
            for k in range(1, 6):
                pending_inner[(s, ph, k)] = {j for j in range(1, 5)
                                             if not (out / f"seed_{s}/phase_{ph}/outer_{k}/inner_{j}_metrics.csv").exists()}
    log = out / "run_log.txt"
    def note(msg):
        with log.open("a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    note(f"start seeds={seeds} workers={workers}")
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futures = {}
        for (s, ph, k), js in pending_inner.items():  # seed-major order: earlier seeds finish first
            for j in sorted(js):
                futures[ex.submit(_inner_job, (project, out, s, ph, k, j))] = ("inner", s, ph, k, j)
        for (s, ph, k), js in pending_inner.items():
            if not js and not (out / f"seed_{s}/phase_{ph}/outer_{k}/outer_predictions.csv").exists():
                futures[ex.submit(_outer_job, (project, out, s, ph, k))] = ("outer", s, ph, k, 0)
        while futures:
            for f in as_completed(list(futures)):
                kind, s, ph, k, j = futures.pop(f)
                try:
                    f.result()
                    note(f"done {kind} seed={s} phase={ph} outer={k} inner={j}")
                except Exception as exc:
                    note(f"FAILED {kind} seed={s} phase={ph} outer={k} inner={j}: {type(exc).__name__}: {exc}")
                    continue
                if kind == "inner":
                    pending_inner[(s, ph, k)].discard(j)
                    if not pending_inner[(s, ph, k)]:
                        futures[ex.submit(_outer_job, (project, out, s, ph, k))] = ("outer", s, ph, k, 0)
                break
    note("all tasks finished")


# ------------------------------------------------------------------------------------------------------- summary
def patient_metrics(pred: pd.DataFrame, meta: pd.DataFrame) -> pd.DataFrame:
    d = pred.merge(meta[["spectrum_id", "glucose_mmol_L"]], on="spectrum_id")
    r = d["prediction_mmol_L"] - d["glucose_mmol_L"]
    g = pd.DataFrame({"p": d["patient_id"], "ae": r.abs(), "se": r ** 2}).groupby("p")
    return pd.DataFrame({"mae": g["ae"].mean(), "mse": g["se"].mean()})


def summarize(project: Path, out: Path):
    meta = load_inputs(project)[0]
    rows = []
    for sd in sorted(out.glob("seed_*")):
        seed = int(sd.name.split("_")[1])
        res = {"seed": seed}
        ok = True
        for ph in ("A", "B"):
            files = [sd / f"phase_{ph}/outer_{k}/outer_predictions.csv" for k in range(1, 6)]
            if not all(f.exists() for f in files):
                ok = False
                break
            pred = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
            if len(pred) != 4341 or not pred["spectrum_id"].is_unique:
                raise SystemExit(f"seed {seed} phase {ph}: predictions do not cover the 4,341 spectra once")
            m = patient_metrics(pred, meta)
            res[f"{ph}_pb_mae"], res[f"{ph}_pb_rmse"] = float(m["mae"].mean()), float(np.sqrt(m["mse"].mean()))
            res[f"{ph}_selected"] = ";".join(pred.groupby("outer_fold")["selected_joint_candidate_id"].first())
        if ok:
            res["gap_mae"] = res["A_pb_mae"] - res["B_pb_mae"]
            res["gap_rmse"] = res["A_pb_rmse"] - res["B_pb_rmse"]
            rows.append(res)
    df = pd.DataFrame(rows)
    df.to_csv(out / "multiseed_summary.csv", index=False)
    new = df[df["seed"] != ORIGINAL_SEED]
    doc = {"seeds_completed": df["seed"].tolist(), "per_seed": df.to_dict("records")}
    if len(new):
        doc["new_seeds"] = {"n": len(new), "gap_mae_min": float(new["gap_mae"].min()),
                            "gap_mae_max": float(new["gap_mae"].max()), "gap_mae_mean": float(new["gap_mae"].mean()),
                            "gap_rmse_min": float(new["gap_rmse"].min()), "gap_rmse_max": float(new["gap_rmse"].max())}
    (out / "multiseed_summary.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    print(json.dumps(doc, indent=2))


# ------------------------------------------------------------------------------------------------------- validate
def validate(project: Path, out: Path):
    """Checks against the stored seed-20260804 runs; writes validation.json. Stops at the first failure."""
    meta, spectra, axis, joint, cfg = load_inputs(project)
    rep = {}
    # 1. fold assignments
    aA, aB = folds(meta, ORIGINAL_SEED, "A"), folds(meta, ORIGINAL_SEED, "B")
    om = pd.read_csv(project / "02_audit/participant_disjoint_outer_fold_manifest.csv")
    im = pd.read_csv(project / "02_audit/participant_disjoint_inner_fold_manifest.csv")
    po = om.groupby("patient_id")["outer_test_fold"].first()
    mine = aA[aA["outer_test"]].merge(meta[["spectrum_id", "patient_id"]]).groupby("patient_id")["outer_fold"].first()
    ok_outer = mine.sort_index().equals(po.sort_index().astype(mine.dtype))
    dv = im[im["outer_role"] == "DEVELOPMENT"]
    mi = aA[(~aA["outer_test"])].merge(meta[["spectrum_id", "patient_id"]]).groupby(["outer_fold", "patient_id"])["inner_fold"].first()
    st = dv.set_index(["outer_fold", "patient_id"])["inner_validation_fold"].astype(int).sort_index()
    rep["phase_A_folds_match"] = bool(ok_outer and mi.sort_index().astype(int).equals(st))
    bo = pd.read_csv(project / "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv")
    bi = pd.read_csv(project / "05_modeling/phase_b_random_spectrum_leakage/inner_spectrum_fold_manifest.csv")
    mo = aB[aB["outer_test"]].set_index("spectrum_id")["outer_fold"]
    ok_bo = mo.sort_index().equals(bo.set_index("spectrum_id")["outer_test_fold"].sort_index().astype(mo.dtype))
    mb = aB[~aB["outer_test"]].set_index(["outer_fold", "spectrum_id"])["inner_fold"].sort_index()
    sb = bi.set_index(["outer_fold", "spectrum_id"])["inner_validation_fold"].sort_index().astype(mb.dtype)
    rep["phase_B_folds_match"] = bool(ok_bo and mb.equals(sb))
    if not (rep["phase_A_folds_match"] and rep["phase_B_folds_match"]):
        raise SystemExit(f"fold check failed: {rep}")
    # 2. selection reproduced from the stored inner metrics
    selA, selB = {}, {}
    ca = project / "05_modeling/participant_disjoint_nested_cv_phase_a/checkpoints"
    cb = project / "05_modeling/phase_b_random_spectrum_leakage/runtime"
    for k in range(1, 6):
        mets, stats = [], []
        for j in range(1, 5):
            led = pd.read_csv(ca / f"outer_fold_{k:02d}/inner_fold_{j:02d}_fit_ledger.csv")
            pm = pd.read_csv(ca / f"outer_fold_{k:02d}/inner_fold_{j:02d}_patient_metrics.csv")
            stats.append(pd.DataFrame({"joint_candidate_id": led["joint_candidate_id"],
                                       "success": (led["fit_success"].astype(str) == "True") &
                                                  (led["predict_success"].astype(str) == "True") &
                                                  led["failure_code"].fillna("").astype(str).eq("")}))
            mets.append(pm.rename(columns={"mae_mmol_L": "mae", "mse_mmol2_L2": "mse", "bias_mmol_L": "bias"}))
        selA[k] = rank(summarize_inner(mets, stats, joint, 28))[0]["joint_candidate_id"]
        mets, stats = [], []
        for j in range(1, 5):
            led = pd.read_csv(cb / f"outer_fold_{k:02d}/inner_fold_{j:02d}/fit_ledger.csv")
            pm = pd.read_csv(cb / f"outer_fold_{k:02d}/inner_fold_{j:02d}/patient_metrics.csv")
            stats.append(pd.DataFrame({"joint_candidate_id": led["joint_candidate_id"],
                                       "success": (led["fit_success"].astype(str) == "True") &
                                                  (led["predict_success"].astype(str) == "True") &
                                                  led["failure_code"].fillna("").astype(str).eq("")}))
            mets.append(pm.rename(columns={"mae_mmol_L": "mae", "mse_mmol2_L2": "mse", "bias_mmol_L": "bias"}))
        selB[k] = rank(summarize_inner(mets, stats, joint, 4 * 35))[0]["joint_candidate_id"]
    pa = pd.read_csv(project / "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv")
    pbs = pd.concat([pd.read_csv(cb / f"outer_fold_{k:02d}/outer_predictions_unreferenced.csv") for k in range(1, 6)])
    storedA = pa.groupby("outer_fold")["selected_joint_candidate_id"].first().to_dict()
    storedB = pbs.groupby("outer_fold")["selected_joint_candidate_id"].first().to_dict()
    rep["selection_from_stored_inner_metrics"] = {"A": selA, "B": selB}
    rep["selection_matches_stored"] = bool(selA == storedA and selB == storedB)
    if not rep["selection_matches_stored"]:
        raise SystemExit(f"selection check failed: {rep}")
    # 3. outer refit + prediction of the stored selected candidate, every fold, both phases
    diffs = {}
    for ph, stored, a in (("A", pa, aA), ("B", pbs, aB)):
        for k in range(1, 6):
            cand = (storedA if ph == "A" else storedB)[k]
            f = run_outer(project, out, ORIGINAL_SEED, ph, k, a, forced_candidate=cand)
            m = f.merge(stored[stored["outer_fold"] == k][["spectrum_id", "prediction_glucose_mmol_L"]], on="spectrum_id")
            if len(m) != len(f) or len(m) != (stored["outer_fold"] == k).sum():
                raise SystemExit(f"refit rows differ: phase {ph} fold {k}")
            diffs[f"{ph}{k}"] = float((m["prediction_mmol_L"] - m["prediction_glucose_mmol_L"]).abs().max())
    rep["outer_refit_max_abs_difference"] = diffs
    rep["outer_refit_matches"] = bool(max(diffs.values()) <= 1e-9)
    # 4. full inner partition (outer 1, inner 1) recomputed for all 129 candidates, both phases
    inner_diffs = {}
    vdir = out / "validation"
    with ProcessPoolExecutor(max_workers=2) as ex:
        paths = {ph: ex.submit(_inner_job, (project, vdir, ORIGINAL_SEED, ph, 1, 1, a)) for ph, a in (("A", aA), ("B", aB))}
        paths = {ph: f.result() for ph, f in paths.items()}
    for ph, stored_metrics, stored_ledger in (
            ("A", ca / "outer_fold_01/inner_fold_01_patient_metrics.csv", ca / "outer_fold_01/inner_fold_01_fit_ledger.csv"),
            ("B", cb / "outer_fold_01/inner_fold_01/patient_metrics.csv", cb / "outer_fold_01/inner_fold_01/fit_ledger.csv")):
        path = paths[ph]
        mine = pd.read_csv(path)
        st = pd.read_csv(stored_metrics)
        m = mine.merge(st, on=["joint_candidate_id", "patient_id"], how="outer", indicator=True)
        led = pd.read_csv(stored_ledger)
        stat = pd.read_csv(Path(path).with_name("inner_1_status.csv"))
        stored_ok = set(led.loc[(led["fit_success"].astype(str) == "True") & led["failure_code"].fillna("").astype(str).eq(""),
                                "joint_candidate_id"])
        inner_diffs[ph] = {"rows_only_one_side": int((m["_merge"] != "both").sum()),
                           "max_abs_mae_diff": float((m["mae"] - m["mae_mmol_L"]).abs().max()),
                           "max_abs_mse_diff": float((m["mse"] - m["mse_mmol2_L2"]).abs().max()),
                           "same_successful_candidates": set(stat.loc[stat["success"], "joint_candidate_id"]) == stored_ok}
    rep["inner_partition_1_1"] = inner_diffs
    rep["inner_matches"] = all(v["rows_only_one_side"] == 0 and v["max_abs_mae_diff"] <= 1e-9 and v["max_abs_mse_diff"] <= 1e-8
                               and v["same_successful_candidates"] for v in inner_diffs.values())
    rep["ALL_PASS"] = bool(rep["outer_refit_matches"] and rep["inner_matches"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "validation.json").write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
    print(json.dumps(rep, indent=2, default=str))


if __name__ == "__main__":
    cmd, project, out = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
    if cmd == "validate":
        validate(project, out)
    elif cmd == "inner":
        run_inner(project, out, int(sys.argv[4]), sys.argv[5], int(sys.argv[6]), int(sys.argv[7]))
    elif cmd == "outer":
        run_outer(project, out, int(sys.argv[4]), sys.argv[5], int(sys.argv[6]))
    elif cmd == "run":
        run_all(project, out, [int(s) for s in sys.argv[4].split(",")], int(sys.argv[5]))
    elif cmd == "summarize":
        summarize(project, out)
    else:
        raise SystemExit("unknown command")
