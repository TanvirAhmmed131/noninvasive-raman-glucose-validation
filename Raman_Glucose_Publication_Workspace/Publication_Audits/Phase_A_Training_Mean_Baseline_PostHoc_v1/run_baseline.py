"""Governed, bounded post-hoc Phase A training-mean comparator. No original code execution."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
import os
import platform
import re
import stat
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
WORKSPACE = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Publication_Workspace")
OUT = WORKSPACE / "Publication_Audits" / "Phase_A_Training_Mean_Baseline_PostHoc_v1"
PYTHON = Path(r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe")
A = "05_modeling/participant_disjoint_nested_cv_phase_a/"
PINS = {
  "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
  "02_audit/participant_disjoint_outer_fold_manifest.csv": "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f",
  "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv": "d096fc8694ad9b2ea4aac2f44597c2cf570e3e5a430382d62fc2b464d6ecfab1",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json": "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv": "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_fold_metrics.csv": "4f826b504ef1f39862ddbe0a62f2a1f121801b63a055e5e39bb1a72917fc41d2",
  "05_modeling/participant_disjoint_nested_cv_phase_a/run_manifest.json": "d0688f8b60cd156aacb81193314df310e89145994871695cc0dd87d0fe804623",
  "05_modeling/participant_disjoint_nested_cv_phase_a/phase_a_hashes.sha256": "46fa37c16e4c40e7135606ca0188a212b3d962810db66d91a265065bde3c764d",
  "05_modeling/participant_disjoint_nested_cv_phase_a/outer_prediction_lock_manifest.json": "3803942ef3d55d5e7ebf2eee35f6fcbc7e64fe49db63687a84937e1092bc282d",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_final_evaluation_audit.json": "485a442ad76ec88280587132ccac7c51e4aea99d633cf210974727fe82c6b562",
  "02_audit/participant_disjoint_validation_hashes.sha256": "75d9798f92978524dcfa42e34965e475541b87c42b5bdec8bff61a96aa761a2a",
  "02_audit/model_protocol_hashes.sha256": "1223798a3d44de45827bd1d73909e8ba61c60450bc131bfd16bea7f4f74c8fdd",
  "02_audit/model_implementation_hashes.sha256": "777ae7e7d4a63fc27e4932f6e2166be2758016269c689565f6abc8e36431feb7",
  "02_audit/model_selection_protocol.md": "8bd39f40c84fa5208bc1c5e7f94226f5a589dcf71ce5f27c6076d460403aed25",
  "02_audit/model_selection_config.json": "c1aed1eb74a8050e1fa6369ffae28a724969bcd8dab4fc3fb81dc544a593a32d",
  "02_audit/model_candidate_registry.csv": "5bedabc6103021925fec8b09cf450b3c85cedffa0f6a0a7f7b6837f344bffe15",
  "02_audit/participant_disjoint_validation_protocol.md": "89e87f178bfedcd7f7c5022b54ef8383e7854a72d3dee6a516fb189ec5458c07",
  "02_audit/phase_a_final_evaluation_protocol.md": "5ba1f8bd7e3341056062bb24cef2f490044487dac0282fa267e117861b8c3f18",
  "02_audit/phase_a_final_evaluation_ci_amendment_01.md": "bd8a50e89730482f2ac380410317f534b8040a5b2d1972eca3d5dfba6c250fa2",
  "08_code/raman_models.py": "211880e080b41b29989763729e7bcbd57f0ef0e51bc542541f848afd6ad6ddbb",
  "08_code/20_run_nested_cv_phase_a.py": "b16d9412237f712de5646ec0d97651a29b537fdb9d8082f725b67aafbd82e94d",
  "05_modeling/participant_disjoint_nested_cv_phase_a/outer_selected_configurations.csv": "9b147ed1895c0ba442380a493cefc9aa0a7a875170fd4dde0b8041262a47604d",
  "05_modeling/participant_disjoint_nested_cv_phase_a/outer_refit_audit.csv": "142b228c06ffbf8968b43034833e075b9184bf1dcd968c7d9eee36613532991a"
}
ENV = {"python": "3.10.11", "numpy": "2.2.6", "pandas": "2.3.3", "scikit_learn": "1.7.2"}
ATOL = 1e-12
FOLD_COUNTS = {1: 718, 2: 900, 3: 936, 4: 843, 5: 944}
FILES = {"protocol.md", "protocol_hashes.sha256", "source_manifest.json",
         "run_baseline.py", "verify_baseline.py", "baseline_predictions_reference_free.csv",
         "baseline_prediction_lock.sha256", "baseline_patient_metrics.csv",
         "baseline_comparison.json", "independent_verification.json",
         "verification_report.md", "results_lock.sha256"}
INITIAL = {"protocol.md", "run_baseline.py", "verify_baseline.py"}
FROZEN = INITIAL | {"protocol_hashes.sha256", "source_manifest.json"}
PRIMARY = FROZEN | {"baseline_predictions_reference_free.csv", "baseline_prediction_lock.sha256",
                    "baseline_patient_metrics.csv", "baseline_comparison.json"}
PRED_FIELDS = ("spectrum_id", "source_row", "patient_id", "outer_fold", "comparator_id",
               "prediction_glucose_mmol_L", "development_spectrum_id_sha256")
META_FIELDS = ("spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
               "glucose_mmol_L", "collection_depth_um", "skin_thickness_um")
SPLIT_FIELDS = ("spectrum_id", "source_row", "patient_id", "analysis_day", "timestamp_raw",
                "glucose_mmol_L", "collection_depth_um", "outer_test_fold",
                "primary_cohort_included", "split_unit", "assignment_seed", "assignment_reason")
ORIGINAL_FIELDS = ("spectrum_id", "source_row", "patient_id", "outer_fold",
                   "selected_joint_candidate_id", "selected_pipeline_id", "selected_model_config_id",
                   "prediction_glucose_mmol_L", "prediction_order", "preprocessing_state_hash",
                   "model_state_hash")
PATIENT_FIELDS = ("patient_id", "outer_fold", "n_spectra", "mae_mmol_L", "mse_mmol2_L2", "rmse_mmol_L")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def safe(path):
    require(path.is_absolute(), "Absolute paths required")
    for item in (path, *path.parents):
        if item.exists():
            require(not item.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    "Reparse point refused: " + str(item))
    return path


def digest(path):
    safe(path)
    require(path.is_file(), "Missing regular file: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(raw):
    require(not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"),
            "New output must be UTF-8 without BOM, LF-only and terminal LF")
    raw.decode("utf-8", errors="strict")
    return raw


def write(name, raw):
    path = OUT / name
    require(name in FILES and path.parent == OUT, "Unauthorized output")
    safe(path)
    require(not path.exists(), "Overwrite refused: " + str(path))
    canonical(raw)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    require(path.read_bytes() == raw, "Written bytes differ: " + name)
    require(digest(path) == hashlib.sha256(raw).hexdigest(), "Written hash differs: " + name)


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def csv_bytes(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def read_csv(path, fields=None):
    # Original input CRLF is accepted without rewriting; all target tokens remain strings.
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if fields is not None:
            require(tuple(reader.fieldnames or ()) == tuple(fields), "Schema differs: " + str(path))
        rows = list(reader)
    require(all(None not in row and None not in row.values() for row in rows), "Malformed CSV")
    return rows


def integer(token):
    number = Decimal(token)
    require(number.is_finite() and number == number.to_integral_value(), "Invalid integer")
    return int(number)


def identity(row, fold_key="outer_fold"):
    return (row["spectrum_id"], integer(row["source_row"]), integer(row["patient_id"]), integer(row[fold_key]))


def sidecar(path):
    entries = {}
    for line in path.read_text("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        require(match is not None and match[2] not in entries, "Invalid/duplicate hash member")
        entries[match[2]] = match[1]
    return entries


def membership(expected):
    safe(OUT)
    require(OUT.is_dir() and OUT.resolve() == OUT, "Output path differs")
    members = list(OUT.iterdir())
    require(all(p.is_file() and not p.is_symlink() for p in members), "Non-file output member")
    require({p.name for p in members} == expected, "Unexpected/partial output membership")
    for path in members:
        safe(path)


def environment():
    import numpy as np
    import pandas as pd
    import sklearn
    result = {"python": platform.python_version(), "numpy": np.__version__,
              "pandas": pd.__version__, "scikit_learn": sklearn.__version__}
    require(result == ENV and Path(sys.executable).resolve() == PYTHON.resolve(), "Environment differs")
    return {**result, "executable": str(Path(sys.executable).resolve())}


def authenticate():
    # Hash every authority before any content parsing.
    rows = []
    for relative, expected in PINS.items():
        actual = digest(ROOT / relative)
        require(actual == expected, "Source hash mismatch: " + relative)
        rows.append({"relative_path": relative, "path": str(ROOT / relative),
                     "expected_sha256": expected, "observed_sha256": actual, "status": "PASS"})
    run = json.loads((ROOT / (A + "run_manifest.json")).read_bytes())
    lock = json.loads((ROOT / (A + "outer_prediction_lock_manifest.json")).read_bytes())
    audit = json.loads((ROOT / (A + "final_evaluation/phase_a_final_evaluation_audit.json")).read_bytes())
    split_lock = sidecar(ROOT / "02_audit/participant_disjoint_validation_hashes.sha256")
    phase_lock = sidecar(ROOT / (A + "phase_a_hashes.sha256"))
    model_lock = sidecar(ROOT / "02_audit/model_protocol_hashes.sha256")
    implementation_lock = sidecar(ROOT / "02_audit/model_implementation_hashes.sha256")
    bindings = []
    def bind(relative, recorded, locator):
        require(recorded == PINS[relative], "Governing ledger mismatch: " + relative)
        bindings.append({"relative_path": relative, "governing_locator": locator,
                         "recorded_sha256": recorded, "status": "PASS"})
    for relative in PINS:
        if relative in run["source_hashes"]:
            bind(relative, run["source_hashes"][relative], A + "run_manifest.json#/source_hashes/" + relative)
        if relative in lock["hashes"]:
            bind(relative, lock["hashes"][relative], A + "outer_prediction_lock_manifest.json#/hashes/" + relative)
        if relative in phase_lock:
            bind(relative, phase_lock[relative], A + "phase_a_hashes.sha256::" + relative)
    bind("02_audit/participant_disjoint_outer_fold_manifest.csv",
         split_lock["participant_disjoint_outer_fold_manifest.csv"],
         "02_audit/participant_disjoint_validation_hashes.sha256::participant_disjoint_outer_fold_manifest.csv")
    for name in ("phase_a_headline_metrics.json", "phase_a_patient_metrics.csv", "phase_a_fold_metrics.csv"):
        bind(A + "final_evaluation/" + name, audit["output_file_sha256"][name],
             A + "final_evaluation/phase_a_final_evaluation_audit.json#/output_file_sha256/" + name)
    for name in ("model_selection_config.json", "model_selection_protocol.md"):
        bind("02_audit/" + name, model_lock[name], "02_audit/model_protocol_hashes.sha256::" + name)
    bind("08_code/raman_models.py", implementation_lock["raman_models.py"],
         "02_audit/model_implementation_hashes.sha256::raman_models.py")
    bind("08_code/20_run_nested_cv_phase_a.py", run["execution_script_hash"], A + "run_manifest.json#/execution_script_hash")
    for name in ("phase_a_final_evaluation_protocol.md", "phase_a_final_evaluation_ci_amendment_01.md"):
        rel = "02_audit/" + name
        saved = audit["governing_protocol_hashes"][rel]
        require(saved["match"] is True and saved["observed"] == saved["expected"], "Protocol ledger mismatch")
        bind(rel, saved["expected"], A + "final_evaluation/phase_a_final_evaluation_audit.json#/governing_protocol_hashes/" + rel)
    require(audit["overall_status"] == "PASS", "Original evaluation audit not PASS")
    config = json.loads((ROOT / "02_audit/model_selection_config.json").read_bytes())
    dummy = [m for m in config["model_configurations"] if m["model_config_id"] == "DUMMY_MEAN"]
    require(len(dummy) == 1 and dummy[0]["estimator_class"] == "DummyRegressor"
            and json.loads(dummy[0]["parameter_json"]) == {"strategy": "mean"}
            and dummy[0]["target_scaling"] == "NONE", "Original Dummy contract differs")
    require(config["training_weight_policy"] == "Ordinary unweighted spectrum-level fitting; patient-balanced selection metrics.",
            "Original weight contract differs")
    return rows, bindings


def authenticate_local(args):
    for name, expected in (("run_baseline.py", args.authorized_source_sha256),
                           ("verify_baseline.py", args.authorized_verifier_sha256),
                           ("protocol.md", args.authorized_protocol_sha256)):
        require(isinstance(expected, str) and re.fullmatch("[0-9a-f]{64}", expected) is not None,
                "Externally authorized digest required")
        require(digest(OUT / name) == expected, "Local authorized hash mismatch: " + name)
        canonical((OUT / name).read_bytes())


def lock_bytes(names):
    return "".join(digest(OUT / name) + "  " + name + "\n" for name in sorted(names)).encode("utf-8")


def verify_local_lock(name, names):
    entries = sidecar(OUT / name)
    require(set(entries) == set(names), "Lock membership differs")
    for member, expected in entries.items():
        require(digest(OUT / member) == expected, "Lock hash differs: " + member)


def load_identities():
    metadata = read_csv(ROOT / "01_raw_extracted/metadata.csv", META_FIELDS)
    split = read_csv(ROOT / "02_audit/participant_disjoint_outer_fold_manifest.csv", SPLIT_FIELDS)
    original = read_csv(ROOT / (A + "outer_test_predictions_locked.csv"), ORIGINAL_FIELDS)
    require(len(metadata) == len(split) == len(original) == 4341, "Cohort row count differs")
    mappings = []
    for records in (metadata, split, original):
        by_id = {row["spectrum_id"]: row for row in records}
        require(len(by_id) == 4341 and {integer(row["source_row"]) for row in records} == set(range(4341)),
                "Duplicate/incomplete spectrum or source row")
        require({integer(row["patient_id"]) for row in records} == set(range(1, 36)), "Patient cohort differs")
        mappings.append(by_id)
    meta, outer, old = mappings
    require(set(meta) == set(outer) == set(old), "Spectrum coverage differs")
    ids = {}
    for sid in sorted(meta):
        m, f, o = meta[sid], outer[sid], old[sid]
        key = identity(f, "outer_test_fold")
        require(key == identity(o) and key[:3] == (sid, integer(m["source_row"]), integer(m["patient_id"])),
                "Metadata/manifest/prediction identity mismatch")
        require(f["primary_cohort_included"] == "True" and f["split_unit"] == "patient_id"
                and integer(f["assignment_seed"]) == 20260804, "Frozen split rule differs")
        ids[sid] = key
    patient_fold = {}
    for key in ids.values():
        patient_fold.setdefault(key[2], set()).add(key[3])
    require(all(len(folds) == 1 for folds in patient_fold.values()), "Patient belongs to multiple test folds")
    for fold, count in FOLD_COUNTS.items():
        selected = [key for key in ids.values() if key[3] == fold]
        require(len(selected) == count and len({key[2] for key in selected}) == 7, "Fold coverage differs")
    require({key[3] for key in ids.values()} == set(FOLD_COUNTS), "Unexpected outer fold")
    return meta, old, ids


def freeze(args):
    membership(INITIAL)
    authenticate_local(args)
    env = environment()
    records, bindings = authenticate()
    manifest = {
        "status": "SOURCES_AUTHENTICATED_BEFORE_BASELINE_CALCULATION",
        "created_at_utc": now(), "post_hoc": True, "prospective_preregistration": False,
        "research_root_read_only": str(ROOT), "output_directory": str(OUT),
        "source_files": records, "existing_governing_ledger_bindings": bindings,
        "ledger_snapshot_note": "Governing ledgers are also raw-byte pinned; final evaluation audit has no embedded self-hash.",
        "environment": env,
        "code_sha256": {"run_baseline.py": args.authorized_source_sha256,
                        "verify_baseline.py": args.authorized_verifier_sha256},
        "protocol_sha256": args.authorized_protocol_sha256,
        "execution_contract": {"freeze_argv": sys.argv, "required_analysis_flag": "--analyze",
            "required_external_authorities": ["source", "verifier", "protocol", "source_manifest"],
            "independent_verifier_flag": "--verify",
            "analysis_source": str(OUT / "run_baseline.py"), "independent_source": str(OUT / "verify_baseline.py")},
        "baseline_predictions_generated": 0, "performance_calculations": 0}
    write("source_manifest.json", json_bytes(manifest))
    write("protocol_hashes.sha256", lock_bytes({"protocol.md"}))
    membership(FROZEN)
    authenticate_local(args)
    authenticate()
    verify_local_lock("protocol_hashes.sha256", {"protocol.md"})
    print(json.dumps({"status": "PROTOCOL_AND_SOURCES_FROZEN", "source_manifest_sha256": digest(OUT / "source_manifest.json"),
                      "protocol_sha256": digest(OUT / "protocol.md"), "baseline_calculations": 0}, indent=2))


def analyze(args):
    import numpy as np
    membership(FROZEN)
    authenticate_local(args)
    environment()
    authenticate()
    require(isinstance(args.authorized_manifest_sha256, str)
            and re.fullmatch("[0-9a-f]{64}", args.authorized_manifest_sha256) is not None
            and digest(OUT / "source_manifest.json") == args.authorized_manifest_sha256, "Manifest authorization differs")
    manifest = json.loads((OUT / "source_manifest.json").read_bytes())
    require(manifest["code_sha256"] == {"run_baseline.py": args.authorized_source_sha256,
                                      "verify_baseline.py": args.authorized_verifier_sha256}
            and manifest["protocol_sha256"] == args.authorized_protocol_sha256, "Frozen local authority differs")
    verify_local_lock("protocol_hashes.sha256", {"protocol.md"})
    meta, original, ids = load_identities()
    constants, development_hashes, access = {}, {}, []
    all_patients = set(range(1, 36))
    for fold in range(1, 6):
        test_patients = {key[2] for key in ids.values() if key[3] == fold}
        development_patients = all_patients - test_patients
        dev_ids = sorted(sid for sid, key in ids.items() if key[2] in development_patients)
        require(len(development_patients) == 28 and not development_patients & test_patients, "Development isolation failure")
        # No conversion of this fold's test target tokens occurs here.
        y = np.array([float(meta[sid]["glucose_mmol_L"]) for sid in dev_ids], dtype=np.float64)
        require(len(y) == 4341 - FOLD_COUNTS[fold] and np.isfinite(y).all(), "Development targets invalid")
        constants[fold] = float(np.mean(y, dtype=np.float64))
        require(math.isfinite(constants[fold]), "Nonfinite constant")
        development_hashes[fold] = hashlib.sha256(("\n".join(dev_ids) + "\n").encode("utf-8")).hexdigest()
        access.append({"outer_fold": fold, "development_patient_ids": sorted(development_patients),
                       "test_patient_ids_excluded_from_this_fold_target_conversion": sorted(test_patients),
                       "development_spectrum_count": len(dev_ids),
                       "ordered_development_spectrum_id_sha256": development_hashes[fold]})
        del y
    predictions = []
    fold1_differences = []
    for sid, key in ids.items():
        _, source_row, patient, fold = key
        prediction = constants[fold]
        if fold == 1:
            require(original[sid]["selected_model_config_id"] == "DUMMY_MEAN"
                    and original[sid]["selected_joint_candidate_id"] == "PP00_RAW_MC__DUMMY_MEAN",
                    "Fold-1 original is not the governed Dummy")
            stored = float(original[sid]["prediction_glucose_mmol_L"])
            require(math.isfinite(stored), "Nonfinite original Dummy prediction")
            fold1_differences.append(abs(prediction - stored))
        predictions.append(dict(zip(PRED_FIELDS, (sid, source_row, patient, fold, "DUMMY_MEAN",
                                  prediction, development_hashes[fold]))))
    max_fold1_difference = max(fold1_differences)
    require(len(fold1_differences) == 718 and max_fold1_difference <= ATOL, "Pre-lock fold-1 prediction agreement failed")
    require({identity(row) for row in predictions} == set(ids.values()) and len(predictions) == 4341,
            "Pre-lock baseline identity coverage failed")
    authenticate()
    authenticate_local(args)
    write("baseline_predictions_reference_free.csv", csv_bytes(PRED_FIELDS, predictions))
    prediction_members = FROZEN | {"baseline_predictions_reference_free.csv"}
    write("baseline_prediction_lock.sha256", lock_bytes(prediction_members))
    verify_local_lock("baseline_prediction_lock.sha256", prediction_members)
    locked_at = now()
    # All five reference-free baseline folds are now locked. Only now join evaluation references.
    locked_rows = read_csv(OUT / "baseline_predictions_reference_free.csv", PRED_FIELDS)
    locked = {row["spectrum_id"]: row for row in locked_rows}
    require(len(locked) == 4341 and {identity(row) for row in locked_rows} == set(ids.values()), "Locked coverage changed")
    fresh_meta = read_csv(ROOT / "01_raw_extracted/metadata.csv", META_FIELDS)
    references = {row["spectrum_id"]: row for row in fresh_meta}
    require(len(references) == 4341 and set(references) == set(locked), "Reference join coverage differs")
    metrics = []
    for patient in range(1, 36):
        sids = sorted(sid for sid, key in ids.items() if key[2] == patient)
        folds = {ids[sid][3] for sid in sids}
        require(len(folds) == 1, "Metric patient fold conflict")
        for sid in sids:
            row = references[sid]
            require(identity(locked[sid])[:3] == (sid, integer(row["source_row"]), integer(row["patient_id"])),
                    "Post-lock reference join identity mismatch")
        ref = np.array([float(references[sid]["glucose_mmol_L"]) for sid in sids], dtype=np.float64)
        pred = np.array([float(locked[sid]["prediction_glucose_mmol_L"]) for sid in sids], dtype=np.float64)
        require(np.isfinite(ref).all() and np.isfinite(pred).all(), "Nonfinite evaluation pair")
        residual = pred - ref
        mae = float(np.mean(np.abs(residual), dtype=np.float64))
        mse = float(np.mean(residual * residual, dtype=np.float64))
        metrics.append(dict(zip(PATIENT_FIELDS, (patient, next(iter(folds)), len(sids), mae, mse, math.sqrt(mse)))))
    old_patient = read_csv(ROOT / (A + "final_evaluation/phase_a_patient_metrics.csv"))
    require(len(old_patient) == 35 and {integer(row["patient_id"]) for row in old_patient} == set(range(1, 36)),
            "Original patient metric identity coverage differs")
    for row in old_patient:
        patient = integer(row["patient_id"])
        new = metrics[patient - 1]
        require(integer(row["outer_fold"]) == new["outer_fold"] and integer(row["n_spectra"]) == new["n_spectra"],
                "Original patient counts differ")
    stored_folds = read_csv(ROOT / (A + "final_evaluation/phase_a_fold_metrics.csv"))
    require(len(stored_folds) == 5 and {integer(row["outer_fold"]) for row in stored_folds} == set(range(1, 6)),
            "Original fold metric coverage differs")
    fold1 = [row for row in metrics if row["outer_fold"] == 1]
    f1_mae = float(np.mean([row["mae_mmol_L"] for row in fold1], dtype=np.float64))
    f1_rmse = math.sqrt(float(np.mean([row["mse_mmol2_L2"] for row in fold1], dtype=np.float64)))
    saved = next(row for row in stored_folds if integer(row["outer_fold"]) == 1)
    saved_mae, saved_rmse = float(saved["pb_mae_mmol_L"]), float(saved["pb_rmse_mmol_L"])
    require(len(fold1) == 7 and integer(saved["n_patients"]) == 7 and integer(saved["n_spectra"]) == 718,
            "Fold-1 stored metric cohort differs")
    require(abs(saved_mae - 3.56222366590386) <= ATOL and abs(saved_rmse - 4.5200539055678393) <= ATOL,
            "Fold-1 explicitly authorized stored endpoints differ")
    require(abs(f1_mae - saved_mae) <= ATOL and abs(f1_rmse - saved_rmse) <= ATOL, "Post-lock fold-1 metric agreement failed")
    pb_mae = float(np.mean([row["mae_mmol_L"] for row in metrics], dtype=np.float64))
    pb_rmse = math.sqrt(float(np.mean([row["mse_mmol2_L2"] for row in metrics], dtype=np.float64)))
    headline = json.loads((ROOT / (A + "final_evaluation/phase_a_headline_metrics.json")).read_bytes())
    require(headline["n_patients"] == 35 and headline["n_spectra"] == 4341, "Original endpoint cohort differs")
    old_mae = headline["pb_mae"]["point_estimate_mmol_L"]
    old_rmse = headline["pb_rmse"]["point_estimate_mmol_L"]
    comparison = {
        "status": "PRIMARY_VERIFICATION_PASS", "post_hoc": True,
        "complete_status_authority": "independent_verification.json and results_lock.sha256",
        "n_patients": 35, "n_spectra": 4341, "unit": "mmol/L",
        "baseline": {"pb_mae_mmol_L": pb_mae, "pb_rmse_mmol_L": pb_rmse},
        "original_phase_a_read_from_stored_headline": {"pb_mae_mmol_L": old_mae, "pb_rmse_mmol_L": old_rmse},
        "descriptive_phase_a_minus_baseline": {"pb_mae_mmol_L": old_mae - pb_mae,
                                               "pb_rmse_mmol_L": old_rmse - pb_rmse},
        "difference_direction": "Positive means higher original Phase A error.",
        "fold_constants_mmol_L": constants, "training_target_access_by_fold": access,
        "target_blinding_qualification": "Post-hoc; each fold excluded its test targets from constant construction, but targets can be development data in other folds.",
        "prediction_lock_verified_before_evaluation_reference_conversion_at_utc": locked_at,
        "fold_1_prelock_prediction_check": {"status": "PASS", "rows": 718, "rtol": 0, "atol_mmol_L": ATOL,
                                          "max_absolute_difference_mmol_L": max_fold1_difference},
        "fold_1_postlock_metric_check": {"status": "PASS", "patients": 7, "rtol": 0, "atol": ATOL,
            "baseline_pb_mae_mmol_L": f1_mae, "stored_pb_mae_mmol_L": saved_mae,
            "baseline_pb_rmse_mmol_L": f1_rmse, "stored_pb_rmse_mmol_L": saved_rmse},
        "exploratory_expectations": {"pb_mae_approx": "3.340", "pb_rmse_approx": "4.205",
            "not_acceptance_criteria": True,
            "confirmed_at_three_decimal_display_precision":
                format(pb_mae, ".3f") == "3.340" and format(pb_rmse, ".3f") == "4.205"},
        "operation_counters": {"original_models_fitted_or_refitted": 0, "preprocessing_operations": 0,
            "raman_intensity_files_accessed": 0, "model_selection_operations": 0, "original_metrics_recalculated": 0,
            "baseline_constants_calculated": 5, "baseline_prediction_rows_generated": 4341,
            "baseline_patient_metric_rows": 35, "baseline_headline_endpoints": 2, "descriptive_endpoint_differences": 2,
            "new_confidence_intervals": 0, "bootstrap_replicates": 0, "p_values": 0,
            "correlations": 0, "r_squared": 0, "clinical_metrics": 0, "pooled_metrics": 0, "bias_metrics": 0},
        "source_manifest_sha256": digest(OUT / "source_manifest.json"),
        "baseline_prediction_lock_sha256": digest(OUT / "baseline_prediction_lock.sha256"),
        "environment": environment(),
        "execution_binding": {"argv": sys.argv, "source_sha256": args.authorized_source_sha256}}
    authenticate()
    authenticate_local(args)
    verify_local_lock("baseline_prediction_lock.sha256", prediction_members)
    write("baseline_patient_metrics.csv", csv_bytes(PATIENT_FIELDS, metrics))
    write("baseline_comparison.json", json_bytes(comparison))
    membership(PRIMARY)
    print(json.dumps(comparison, indent=2, sort_keys=True, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--freeze", action="store_true")
    stage.add_argument("--analyze", action="store_true")
    parser.add_argument("--authorized-source-sha256")
    parser.add_argument("--authorized-verifier-sha256")
    parser.add_argument("--authorized-protocol-sha256")
    parser.add_argument("--authorized-manifest-sha256")
    args = parser.parse_args()
    if not args.freeze and not args.analyze:
        print("INERT: explicit --freeze or --analyze required")
        return
    require(Path(__file__).resolve() == OUT / "run_baseline.py", "Executing path differs")
    for name in FILES:
        require(len(str(OUT / name).encode("utf-16-le")) // 2 < 260, "Output path too long")
    freeze(args) if args.freeze else analyze(args)


if __name__ == "__main__":
    main()
