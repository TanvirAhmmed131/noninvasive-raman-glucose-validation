"""Independent verification: sklearn Dummy constants plus Python/math.fsum patient arithmetic."""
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
from pathlib import Path

OUT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Publication_Workspace\Publication_Audits\Phase_A_Training_Mean_Baseline_PostHoc_v1")
ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
A = "05_modeling/participant_disjoint_nested_cv_phase_a/"
PYTHON = Path(r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe")
ATOL = 1e-12
REQUIRED = {
  "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
  "02_audit/participant_disjoint_outer_fold_manifest.csv": "6758d6a6fc3e4dbae2da588606a9a135ac80ba3a266accfd6ce195037f63347f",
  "05_modeling/participant_disjoint_nested_cv_phase_a/outer_test_predictions_locked.csv": "d096fc8694ad9b2ea4aac2f44597c2cf570e3e5a430382d62fc2b464d6ecfab1",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_headline_metrics.json": "39c7c46dc8c1f719aa4e71916a3b9577b2a3b61a5f6bc578d450944c26d8e227",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_patient_metrics.csv": "5d2cfa4b0e687d97f95658fa5810bc4606aa5e8617fa9808a76e8f6780d1db48",
  "05_modeling/participant_disjoint_nested_cv_phase_a/final_evaluation/phase_a_fold_metrics.csv": "4f826b504ef1f39862ddbe0a62f2a1f121801b63a055e5e39bb1a72917fc41d2"
}
BEFORE = {"protocol.md", "protocol_hashes.sha256", "source_manifest.json", "run_baseline.py",
          "verify_baseline.py", "baseline_predictions_reference_free.csv", "baseline_prediction_lock.sha256",
          "baseline_patient_metrics.csv", "baseline_comparison.json"}
FINAL = BEFORE | {"independent_verification.json", "verification_report.md", "results_lock.sha256"}


def need(value, message):
    if not value:
        raise RuntimeError(message)


def hash_file(path):
    for ancestor in (path, *path.parents):
        if ancestor.exists():
            need(not ancestor.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                 "Reparse path refused: " + str(ancestor))
    need(path.is_file(), "Missing file: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path):
    with path.open("r", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def key(row, fold="outer_fold"):
    return row["spectrum_id"], int(row["source_row"]), int(row["patient_id"]), int(row[fold])


def read_lock(name, expected_members):
    entries = {}
    for line in (OUT / name).read_text("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.]+)", line)
        need(match is not None and match[2] not in entries, "Invalid/duplicate lock member")
        entries[match[2]] = match[1]
    need(set(entries) == expected_members, "Independent lock membership failure")
    for member, expected in entries.items():
        need(hash_file(OUT / member) == expected, "Independent lock hash failure: " + member)
    return entries


def publish(name, raw):
    need(name in FINAL - BEFORE and not (OUT / name).exists(), "Output/overwrite refused")
    need(not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"), "Noncanonical output")
    raw.decode("utf-8")
    path = OUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    need(path.read_bytes() == raw and hash_file(path) == hashlib.sha256(raw).hexdigest(), "Output byte verification failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--authorized-source-sha256")
    parser.add_argument("--authorized-primary-sha256")
    parser.add_argument("--authorized-protocol-sha256")
    parser.add_argument("--authorized-manifest-sha256")
    args = parser.parse_args()
    if not args.verify:
        print("INERT: --verify required")
        return
    need(Path(__file__).resolve() == OUT / "verify_baseline.py", "Unexpected executing path")
    need({p.name for p in OUT.iterdir()} == BEFORE and all(p.is_file() for p in OUT.iterdir()), "Unexpected/partial package")
    for name, expected in (("verify_baseline.py", args.authorized_source_sha256),
                           ("run_baseline.py", args.authorized_primary_sha256),
                           ("protocol.md", args.authorized_protocol_sha256),
                           ("source_manifest.json", args.authorized_manifest_sha256)):
        need(isinstance(expected, str) and re.fullmatch("[0-9a-f]{64}", expected) is not None
             and hash_file(OUT / name) == expected, "Externally authorized local digest differs: " + name)
    manifest = json.loads((OUT / "source_manifest.json").read_bytes())
    need(manifest["code_sha256"] == {"run_baseline.py": args.authorized_primary_sha256,
                                     "verify_baseline.py": args.authorized_source_sha256}
         and manifest["protocol_sha256"] == args.authorized_protocol_sha256, "Manifest source binding differs")
    source_pins = {row["relative_path"]: row["expected_sha256"] for row in manifest["source_files"]}
    need(len(source_pins) == 23 and all(source_pins.get(f) == h for f, h in REQUIRED.items()), "Required source pins differ")
    def authenticate_sources():
        for rel, expected in source_pins.items():
            need(hash_file(ROOT / rel) == expected, "Independent original-source hash differs: " + rel)
    authenticate_sources()
    # Independent checks of the user-specified governing ledger bindings.
    run = json.loads((ROOT / (A + "run_manifest.json")).read_bytes())
    old_lock = json.loads((ROOT / (A + "outer_prediction_lock_manifest.json")).read_bytes())
    old_audit = json.loads((ROOT / (A + "final_evaluation/phase_a_final_evaluation_audit.json")).read_bytes())
    need(run["source_hashes"]["01_raw_extracted/metadata.csv"] == REQUIRED["01_raw_extracted/metadata.csv"], "Metadata ledger differs")
    need(old_lock["hashes"][A + "outer_test_predictions_locked.csv"] == REQUIRED[A + "outer_test_predictions_locked.csv"], "Prediction ledger differs")
    split_lines = (ROOT / "02_audit/participant_disjoint_validation_hashes.sha256").read_text("utf-8").splitlines()
    need(REQUIRED["02_audit/participant_disjoint_outer_fold_manifest.csv"] + "  participant_disjoint_outer_fold_manifest.csv" in split_lines,
         "Split ledger differs")
    for name in ("phase_a_headline_metrics.json", "phase_a_patient_metrics.csv", "phase_a_fold_metrics.csv"):
        need(old_audit["output_file_sha256"][name] == REQUIRED[A + "final_evaluation/" + name], "Result ledger differs")
    import numpy as np
    import pandas as pd
    import sklearn
    from sklearn.dummy import DummyRegressor
    versions = {"python": platform.python_version(), "numpy": np.__version__,
                "pandas": pd.__version__, "scikit_learn": sklearn.__version__}
    need(versions == {"python": "3.10.11", "numpy": "2.2.6", "pandas": "2.3.3", "scikit_learn": "1.7.2"}
         and Path(sys.executable).resolve() == PYTHON.resolve(), "Independent environment differs")
    read_lock("protocol_hashes.sha256", {"protocol.md"})
    prediction_members = {"protocol.md", "protocol_hashes.sha256", "source_manifest.json",
                          "run_baseline.py", "verify_baseline.py", "baseline_predictions_reference_free.csv"}
    read_lock("baseline_prediction_lock.sha256", prediction_members)
    initial_payload_hashes = {name: hash_file(OUT / name) for name in BEFORE}
    # Re-read original identities and target strings rather than sharing primary arrays/functions.
    split = records(ROOT / "02_audit/participant_disjoint_outer_fold_manifest.csv")
    metadata = records(ROOT / "01_raw_extracted/metadata.csv")
    original = records(ROOT / (A + "outer_test_predictions_locked.csv"))
    baseline = records(OUT / "baseline_predictions_reference_free.csv")
    need(len(split) == len(metadata) == len(original) == len(baseline) == 4341, "Independent count failure")
    schema = ("spectrum_id", "source_row", "patient_id", "outer_fold", "comparator_id",
              "prediction_glucose_mmol_L", "development_spectrum_id_sha256")
    need(tuple(baseline[0]) == schema, "Independent baseline schema differs")
    identities = {row["spectrum_id"]: key(row, "outer_test_fold") for row in split}
    meta = {row["spectrum_id"]: row for row in metadata}
    old = {row["spectrum_id"]: row for row in original}
    pred = {row["spectrum_id"]: row for row in baseline}
    need(len(identities) == len(meta) == len(old) == len(pred) == 4341, "Independent duplicate spectrum ID")
    need(set(identities) == set(meta) == set(old) == set(pred), "Independent spectrum coverage differs")
    need({item[1] for item in identities.values()} == set(range(4341))
         and {item[2] for item in identities.values()} == set(range(1, 36)), "Independent cohort differs")
    for sid, expected in identities.items():
        need(expected == key(pred[sid]) == key(old[sid])
             and expected[:3] == (sid, int(meta[sid]["source_row"]), int(meta[sid]["patient_id"])), "Independent join differs")
    comparison = json.loads((OUT / "baseline_comparison.json").read_bytes())
    need(comparison["status"] == "PRIMARY_VERIFICATION_PASS", "Primary verification did not pass")
    constant_checks = []
    for fold, expected_count in enumerate((718, 900, 936, 843, 944), 1):
        test_ids = sorted(sid for sid, item in identities.items() if item[3] == fold)
        test_people = {identities[sid][2] for sid in test_ids}
        need(len(test_ids) == expected_count and len(test_people) == 7, "Independent fold coverage differs")
        train_ids = sorted(sid for sid, item in identities.items() if item[2] not in test_people)
        train_people = {identities[sid][2] for sid in train_ids}
        need(len(train_people) == 28 and train_people.isdisjoint(test_people), "Independent training isolation failed")
        targets = np.array([float(meta[sid]["glucose_mmol_L"]) for sid in train_ids], dtype=np.float64)
        need(np.isfinite(targets).all(), "Independent development targets nonfinite")
        dummy = DummyRegressor(strategy="mean")
        dummy.fit(np.zeros((len(train_ids), 1), dtype=np.float64), targets)
        need(dummy.constant_.shape == (1, 1), "Unexpected Dummy constant shape")
        constant = float(dummy.constant_[0, 0])
        stored_constant = comparison["fold_constants_mmol_L"][str(fold)]
        need(math.isfinite(constant) and abs(constant - stored_constant) <= ATOL, "Independent constant failure")
        train_hash = hashlib.sha256(("\n".join(train_ids) + "\n").encode("utf-8")).hexdigest()
        largest = 0.0
        for sid in test_ids:
            value = float(pred[sid]["prediction_glucose_mmol_L"])
            need(math.isfinite(value) and pred[sid]["comparator_id"] == "DUMMY_MEAN"
                 and pred[sid]["development_spectrum_id_sha256"] == train_hash, "Independent prediction provenance failure")
            difference = abs(value - constant)
            need(difference <= ATOL, "Independent prediction/constant failure")
            largest = max(largest, difference)
        constant_checks.append({"outer_fold": fold, "numpy_primary_constant_mmol_L": stored_constant,
                                "sklearn_dummy_constant_mmol_L": constant,
                                "absolute_difference_mmol_L": abs(constant - stored_constant),
                                "maximum_locked_prediction_difference_mmol_L": largest, "status": "PASS"})
        del targets, dummy
    # Evaluation references are converted only after the entire prediction lock has been verified.
    primary_metrics = records(OUT / "baseline_patient_metrics.csv")
    need(len(primary_metrics) == 35 and tuple(primary_metrics[0]) ==
         ("patient_id", "outer_fold", "n_spectra", "mae_mmol_L", "mse_mmol2_L2", "rmse_mmol_L"), "Independent metric schema/count failure")
    saved_patients = {int(row["patient_id"]): row for row in primary_metrics}
    need(set(saved_patients) == set(range(1, 36)), "Independent patient coverage failure")
    independent = {}
    maxima = {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0, "rmse_mmol_L": 0.0}
    for person in range(1, 36):
        selected = sorted(sid for sid, item in identities.items() if item[2] == person)
        errors = [float(pred[sid]["prediction_glucose_mmol_L"]) - float(meta[sid]["glucose_mmol_L"]) for sid in selected]
        need(all(math.isfinite(e) for e in errors), "Independent errors nonfinite")
        count = len(errors)
        mae = math.fsum(abs(e) for e in errors) / count
        mse = math.fsum(e * e for e in errors) / count
        rmse = math.sqrt(mse)
        independent[person] = {"mae_mmol_L": mae, "mse_mmol2_L2": mse, "rmse_mmol_L": rmse}
        saved = saved_patients[person]
        folds = {identities[sid][3] for sid in selected}
        need(len(folds) == 1 and int(saved["outer_fold"]) == next(iter(folds))
             and int(saved["n_spectra"]) == count, "Independent patient identity/count differs")
        for field, value in independent[person].items():
            difference = abs(value - float(saved[field]))
            need(difference <= ATOL, "Independent patient arithmetic failure")
            maxima[field] = max(maxima[field], difference)
    pb_mae = math.fsum(row["mae_mmol_L"] for row in independent.values()) / 35
    pb_rmse = math.sqrt(math.fsum(row["mse_mmol2_L2"] for row in independent.values()) / 35)
    need(abs(pb_mae - comparison["baseline"]["pb_mae_mmol_L"]) <= ATOL
         and abs(pb_rmse - comparison["baseline"]["pb_rmse_mmol_L"]) <= ATOL, "Independent headline failure")
    headline = json.loads((ROOT / (A + "final_evaluation/phase_a_headline_metrics.json")).read_bytes())
    for metric, value, original_field in (("pb_mae_mmol_L", pb_mae, "pb_mae"), ("pb_rmse_mmol_L", pb_rmse, "pb_rmse")):
        original_value = headline[original_field]["point_estimate_mmol_L"]
        need(comparison["original_phase_a_read_from_stored_headline"][metric] == original_value,
             "Original endpoint was not copied exactly")
        need(abs((original_value - value) - comparison["descriptive_phase_a_minus_baseline"][metric]) <= ATOL,
             "Independent descriptive difference failure")
    fold1_people = [person for person in independent if int(saved_patients[person]["outer_fold"]) == 1]
    fold1_mae = math.fsum(independent[p]["mae_mmol_L"] for p in fold1_people) / 7
    fold1_rmse = math.sqrt(math.fsum(independent[p]["mse_mmol2_L2"] for p in fold1_people) / 7)
    saved_fold1 = next(row for row in records(ROOT / (A + "final_evaluation/phase_a_fold_metrics.csv")) if int(row["outer_fold"]) == 1)
    need(len(fold1_people) == 7 and abs(fold1_mae - float(saved_fold1["pb_mae_mmol_L"])) <= ATOL
         and abs(fold1_rmse - float(saved_fold1["pb_rmse_mmol_L"])) <= ATOL, "Independent fold-1 endpoint failure")
    fold1_max = max(abs(float(pred[sid]["prediction_glucose_mmol_L"]) -
                       float(old[sid]["prediction_glucose_mmol_L"])) for sid, item in identities.items() if item[3] == 1)
    need(fold1_max <= ATOL and comparison["fold_1_prelock_prediction_check"]["status"] == "PASS"
         and comparison["fold_1_postlock_metric_check"]["status"] == "PASS", "Independent fold-1 prediction failure")
    authenticate_sources()
    need(all(hash_file(OUT / name) == h for name, h in initial_payload_hashes.items()), "Local payload changed during verification")
    verification = {
        "status": "COMPLETE_AND_LOCKED", "post_hoc": True,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "independent_implementation": "Separate process; sklearn DummyRegressor on zero placeholders; Python math.fsum metrics; no primary arithmetic helpers imported.",
        "environment": {**versions, "executable": str(Path(sys.executable).resolve())},
        "absolute_tolerance": ATOL, "relative_tolerance": 0,
        "identity_coverage": {"prediction_rows": 4341, "unique_spectrum_ids": 4341, "unique_source_rows": 4341,
                              "patients": 35, "outer_folds": 5, "status": "PASS"},
        "constant_checks": constant_checks, "patient_metric_maximum_absolute_differences": maxima,
        "independent_headline": {"pb_mae_mmol_L": pb_mae, "pb_rmse_mmol_L": pb_rmse},
        "fold_1_prediction_maximum_absolute_difference_mmol_L": fold1_max,
        "fold_1_metric_check": {"status": "PASS", "pb_mae_mmol_L": fold1_mae, "pb_rmse_mmol_L": fold1_rmse},
        "original_source_hashes_unchanged": True, "original_authorities_checked": len(source_pins),
        "original_files_modified": 0, "existing_publication_files_modified": 0,
        "verification_operation_counters": {"dummy_constant_fits_on_placeholder_features": 5,
            "original_models_fitted_or_refitted": 0, "preprocessing_operations": 0,
            "original_metrics_recalculated": 0, "new_confidence_intervals": 0, "bootstrap_replicates": 0,
            "p_values": 0, "correlations": 0, "additional_scientific_endpoints": 0},
        "execution_binding": {"argv": sys.argv, "source_sha256": args.authorized_source_sha256},
        "local_payload_sha256_before_independent_verification": initial_payload_hashes,
        "completion_condition": "Valid results_lock.sha256 with exact eleven-member coverage must also be present."}
    report = (
        "# Post-hoc Phase A Training-Mean Baseline Verification\n\n"
        "Status: COMPLETE_AND_LOCKED, conditional on the accompanying valid final results lock.\n\n"
        "This is a disclosed post-hoc analysis after original results and exploratory estimates were known. "
        "It is not prospective preregistration or complete historical target blinding. No original scientific result was recalculated or changed.\n\n"
        "## Authorized results (unrounded, mmol/L)\n\n"
        "| Endpoint | Training-mean baseline | Original Phase A (stored) | Phase A minus baseline |\n"
        "|---|---:|---:|---:|\n")
    for field, label in (("pb_mae_mmol_L", "PB-MAE"), ("pb_rmse_mmol_L", "PB-RMSE")):
        report += "| " + label + " | " + repr(comparison["baseline"][field]) + " | " + repr(comparison["original_phase_a_read_from_stored_headline"][field]) + " | " + repr(comparison["descriptive_phase_a_minus_baseline"][field]) + " |\n"
    report += (
        "\nPositive differences mean higher original Phase A error.\n\n"
        "## Verification\n\n"
        "- All 23 original authority hashes match the frozen source manifest before and after computation.\n"
        "- All six explicitly required sources match both their supplied pins and their recorded governing ledgers.\n"
        "- Exact coverage: 4,341 unique spectra/source rows, 35 patients, five original folds, seven test patients per fold.\n"
        "- Baseline predictions were locked and re-read before evaluation reference conversion.\n"
        "- Pre-lock fold-1 Dummy maximum absolute prediction difference: " + repr(fold1_max) + " mmol/L; PASS at rtol=0, atol=1e-12.\n"
        "- Post-lock fold-1 baseline PB-MAE/PB-RMSE match stored seven-patient endpoints at the same tolerance.\n"
        "- All five NumPy means agree with independent sklearn Dummy constants at the same tolerance.\n"
        "- Independently computed Python/math.fsum patient metrics, headlines and descriptive differences agree at the same tolerance.\n"
        "- Independent constant fits used only zero placeholder features, not Raman spectra or original scientific models.\n\n"
        "Claude's exploratory values agree at three-decimal display precision: "
        + str(comparison["exploratory_expectations"]["confirmed_at_three_decimal_display_precision"]) + ". "
        "These expectations were not acceptance criteria and no method was adjusted to match them.\n\n"
        "## Interpretation and limitations\n\n"
        "This comparator assesses incremental predictive usefulness relative to the fold-specific spectrum-weighted development mean. "
        "Positive differences indicate that the selected original Phase A procedure had higher error than this baseline in the frozen evaluation. "
        "The comparison is descriptive and post-hoc: no uncertainty interval, significance test or causal attribution is supplied. "
        "It does not show that Raman data contain no glucose information, invalidate all Raman methods, or change the original A-B validation-design contrast. "
        "It neither establishes clinical usefulness nor manuscript submission readiness.\n\n"
        "Exact input paths, hashes, ledger locators, code hashes and execution/environment bindings are in source_manifest.json, "
        "baseline_comparison.json and independent_verification.json. Per-fold development/test patient provenance is in baseline_comparison.json. "
        "Targets were excluded only from their own fold's constant generation; they legitimately contributed to other folds' development sets.\n\n"
        "## Preserved artifacts\n\n"
        "Original research and existing publication materials, including the completed Paper Source Package, were not written. "
        "All writes were exclusive, binary-safe UTF-8 without BOM, LF-only and confined to this new analysis directory. "
        "No old Publication Workspace access, cleanup, model selection, spectral processing, original-model training, or A-B recomputation occurred.\n\n"
        "Unresolved computational verification issues: none. Post-hoc/descriptive and no-CI limitations remain explicit.\n")
    publish("independent_verification.json", (json.dumps(verification, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8"))
    publish("verification_report.md", report.encode("utf-8"))
    authenticate_sources()
    need(all(hash_file(OUT / name) == h for name, h in initial_payload_hashes.items()), "Pre-publication payload changed")
    need({p.name for p in OUT.iterdir()} == FINAL - {"results_lock.sha256"}, "Pre-publication membership failure")
    final_lock = "".join(hash_file(OUT / name) + "  " + name + "\n" for name in sorted(FINAL - {"results_lock.sha256"}))
    publish("results_lock.sha256", final_lock.encode("utf-8"))
    read_lock("results_lock.sha256", FINAL - {"results_lock.sha256"})
    need({p.name for p in OUT.iterdir()} == FINAL, "Final membership differs")
    for path in OUT.iterdir():
        raw = path.read_bytes()
        need(raw and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf") and raw.endswith(b"\n"), "Final text encoding failure")
        raw.decode("utf-8")
    print(json.dumps({"status": "COMPLETE_AND_LOCKED", "baseline": comparison["baseline"],
        "original_phase_a": comparison["original_phase_a_read_from_stored_headline"],
        "descriptive_phase_a_minus_baseline": comparison["descriptive_phase_a_minus_baseline"],
        "fold1_maximum_prediction_difference": fold1_max, "source_integrity": "PASS",
        "independent_arithmetic": "PASS", "files": [
            {"path": str(OUT / name), "bytes": (OUT / name).stat().st_size, "sha256": hash_file(OUT / name)}
            for name in sorted(FINAL)]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
