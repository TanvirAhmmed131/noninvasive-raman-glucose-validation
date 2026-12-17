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
OUT = WORKSPACE / "Publication_Audits" / "Phase_C_Calibration_Mean_Baseline_PostHoc_v1"
PACKAGE = WORKSPACE / "Paper_Source_Packages" / "Raman_Glucose_Paper_Source_v1_2026-11-02"
PYTHON = Path(r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe")
PINS = {
  "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
  "02_audit/original_style_candidate_split_manifest.csv": "b6f9dd723b1739ccef76c065cb54ceb7610e0537a995514cc4fb5ca7c6fda080",
  "02_audit/original_style_candidate_patient_summary.csv": "851426111da3df9290adea144a109927427bd3c9246ac1aec138b6c6030d2a71",
  "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md": "fe5bfcc76670e72f380030a64ab5d5b12f700f33040e01d41a60988813fadc43",
  "02_audit/phase_c_inner_day_block_manifest.csv": "72bf2182f957d1bd4eb57ada9b45c869b7835d276058e35c820188a5f4733e9a",
  "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_metrics.json": "7e1c44727c3b4271188965229264abf87f181d7cd2011c4e4c47ab5e730fb32c",
  "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_patient_metrics.csv": "e43e4732638ac3f2e2398f9989084e03fd68cb9f2dc4bfdac57397f753401617",
  "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_predictions_with_reference.csv": "8b3d8114761ad6fa0727acabf3bb514476dd9257a869e8c430415ee98024db3e",
  "05_modeling/phase_c_patient_specific_temporal/final_evaluation/phase_c_final_evaluation_lock.sha256": "acfb84fdedda92263f20ede095348687d5322b2a0435a3984dc79b034bae1476",
  "02_audit/phase_c_temporal_protocol_hashes.sha256": "b23082453e546f14be2b88c4b14d54ccbb9e9322dc319e7688a57df0a666365e"
}
PACKAGE_PINS = {
    "PACKAGE_SHA256SUMS.txt": "4cd3f511ff73c0baa28272f882637551bcbbebf18330fa00f36b39b1f003be8c",
    "00_SCOPE/SOURCE_MANIFEST.csv": "fd16692be37ae172a331ef07ea1e2a101eb005c827d55c01126b04f028edbafe"
}
C = "05_modeling/phase_c_patient_specific_temporal/"
SPLIT = "02_audit/original_style_candidate_split_manifest.csv"
SUMMARY = "02_audit/original_style_candidate_patient_summary.csv"
INNER = "02_audit/phase_c_inner_day_block_manifest.csv"
TEMPORAL = "02_audit/phase_c_temporal_protocol_hashes.sha256"
FINAL_LOCK = C + "final_evaluation/phase_c_final_evaluation_lock.sha256"
METADATA = "01_raw_extracted/metadata.csv"
LABEL = "Approximate original-style patient-specific temporal benchmark; not an exact reproduction and not an unseen-patient evaluation."
ELIGIBLE = tuple(p for p in range(1, 36) if p not in (18, 29))
ATOL = 1e-12
ENV = {"python": "3.10.11", "numpy": "2.2.6", "pandas": "2.3.3", "scikit_learn": "1.7.2"}
EXPECTED_ROLES = {"calibration": 3279, "validation": 666, "unassigned_middle": 165, "ineligible_insufficient_days": 231}
IDENTITY = ("spectrum_id", "source_row", "patient_id", "analysis_day")
PRED_SCHEMA = IDENTITY + ("comparator_id", "prediction_glucose_mmol_L", "calibration_identity_sha256")
METRIC_SCHEMA = ("patient_id", "n_validation_spectra", "mae_mmol_L", "mse_mmol2_L2")
FILES = {"protocol.md", "protocol_hashes.sha256", "source_manifest.json", "run_baseline.py", "verify_baseline.py",
         "baseline_predictions_reference_free.csv", "baseline_prediction_lock.sha256", "baseline_patient_metrics.csv",
         "baseline_comparison.json", "independent_verification.json", "verification_report.md", "results_lock.sha256"}
INITIAL = {"protocol.md", "run_baseline.py", "verify_baseline.py"}
FROZEN = INITIAL | {"protocol_hashes.sha256", "source_manifest.json"}
PRED_MEMBERS = FROZEN | {"baseline_predictions_reference_free.csv"}
PRIMARY_MEMBERS = PRED_MEMBERS | {"baseline_prediction_lock.sha256", "baseline_patient_metrics.csv", "baseline_comparison.json"}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def guard(path):
    require(path.is_absolute(), "Absolute path required")
    for ancestor in (path, *path.parents):
        if ancestor.exists():
            require(not ancestor.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    "Reparse point refused: " + str(ancestor))
    return path


def sha(path):
    guard(path)
    require(path.is_file(), "Missing regular file: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(raw):
    require(raw and not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"),
            "New text must be UTF-8 no BOM, LF-only, terminal LF")
    raw.decode("utf-8")
    return raw


def write(name, raw):
    require(name in FILES, "Unauthorized output")
    path = guard(OUT / name)
    require(path.parent == OUT and not path.exists(), "Overwrite refused: " + str(path))
    canonical(raw)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw and sha(path) == hashlib.sha256(raw).hexdigest(), "Written bytes/hash differ")


def jbytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def cbytes(fields, rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def parse_sidecar(raw):
    entries = {}
    for line in raw.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        require(match is not None and match[2] not in entries, "Malformed/duplicate sidecar")
        relative = Path(match[2])
        require(not relative.is_absolute() and ".." not in relative.parts and "\\" not in match[2],
                "Unsafe sidecar member")
        entries[match[2]] = match[1]
    return entries


def memberships(expected):
    guard(OUT)
    require(OUT.resolve() == OUT and OUT.is_dir(), "Output directory differs")
    paths = list(OUT.iterdir())
    require({p.name for p in paths} == expected and all(p.is_file() for p in paths), "Unexpected/partial output membership")
    for path in paths:
        guard(path)


def lock_bytes(names):
    return "".join(sha(OUT / name) + "  " + name + "\n" for name in sorted(names)).encode("utf-8")


def verify_lock(name, expected):
    entries = parse_sidecar((OUT / name).read_bytes())
    require(set(entries) == expected and name not in entries, "Local lock membership differs")
    for member, digest in entries.items():
        require(sha(OUT / member) == digest, "Local lock hash differs: " + member)


def environment():
    import numpy as np
    import pandas as pd
    import sklearn
    versions = {"python": platform.python_version(), "numpy": np.__version__,
                "pandas": pd.__version__, "scikit_learn": sklearn.__version__}
    require(versions == ENV and Path(sys.executable).resolve() == PYTHON.resolve(), "Environment mismatch")
    return {**versions, "executable": str(Path(sys.executable).resolve()), "bytecode_disabled": sys.dont_write_bytecode}


def authenticate():
    records, bindings, seen = [], [], {}
    def check(path, digest, locator):
        actual = sha(path)
        require(actual == digest, "Authority hash mismatch: " + str(path))
        absolute = str(path)
        if absolute in seen:
            require(seen[absolute] == digest, "Conflicting recorded source digest")
        else:
            seen[absolute] = digest
            records.append({"path": absolute, "expected_sha256": digest, "observed_sha256": actual, "status": "PASS"})
        bindings.append({"path": absolute, "recorded_sha256": digest, "governing_record_locator": locator, "status": "PASS"})
    for rel, digest in PINS.items():
        check(ROOT / rel, digest, "Explicit user pin" if rel != TEMPORAL else "Paper Source Package C1.02")
    for rel, digest in PACKAGE_PINS.items():
        check(PACKAGE / rel, digest, "Previously verified completed Paper Source Package authority")
    package_entries = parse_sidecar((PACKAGE / "PACKAGE_SHA256SUMS.txt").read_bytes())
    require(package_entries["00_SCOPE/SOURCE_MANIFEST.csv"] == PACKAGE_PINS["00_SCOPE/SOURCE_MANIFEST.csv"],
            "Package source-manifest receipt binding differs")
    bindings.append({"path": str(PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv"),
                     "recorded_sha256": PACKAGE_PINS["00_SCOPE/SOURCE_MANIFEST.csv"],
                     "governing_record_locator": str(PACKAGE / "PACKAGE_SHA256SUMS.txt") + "::00_SCOPE/SOURCE_MANIFEST.csv",
                     "status": "PASS"})
    package_rows = list(csv.DictReader(io.StringIO((PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv").read_text("utf-8"), newline="")))
    for rel, package_id in ((TEMPORAL, "C1.02"), (FINAL_LOCK, "C4.04")):
        selected = [row for row in package_rows if row["id"] == package_id and row["source"] == str(ROOT / rel)]
        require(len(selected) == 1, "Missing/ambiguous package ledger binding: " + package_id)
        row = selected[0]
        require(all(row[field] == PINS[rel] for field in ("sha256", "expected_sha256", "verified_source_sha256", "verified_copy_sha256")),
                "Package recorded digest differs: " + rel)
        check(ROOT / rel, PINS[rel], str(PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv") + "::id=" + package_id)
    final_entries = parse_sidecar((ROOT / FINAL_LOCK).read_bytes())
    require(len(final_entries) == 77, "Original final-lock member count differs")
    for rel, digest in final_entries.items():
        check(ROOT / rel, digest, FINAL_LOCK + "::" + rel)
    temporal_entries = parse_sidecar((ROOT / TEMPORAL).read_bytes())
    require(len(temporal_entries) == 15, "Temporal-ledger member count differs")
    for rel, digest in temporal_entries.items():
        check(ROOT / rel, digest, TEMPORAL + "::" + rel)
    for rel in (SPLIT, SUMMARY, INNER, "02_audit/phase_c_patient_specific_temporal_modeling_protocol.md"):
        require(temporal_entries[rel] == PINS[rel], "User/temporal-ledger disagreement")
    for rel in (METADATA, C + "final_evaluation/phase_c_final_metrics.json",
                C + "final_evaluation/phase_c_patient_metrics.csv",
                C + "final_evaluation/phase_c_final_predictions_with_reference.csv"):
        require(final_entries[rel] == PINS[rel], "User/final-lock disagreement")
    # Re-read only the already hash-bound patient lock's authority entries, not runtime metrics.
    patient_lock_rel = C + "runtime/patient_01/patient_prediction_lock.sha256"
    patient_entries = parse_sidecar((ROOT / patient_lock_rel).read_bytes())
    require(patient_entries[TEMPORAL] == PINS[TEMPORAL], "Runtime/temporal authority binding differs")
    bindings.append({"path": str(ROOT / TEMPORAL), "recorded_sha256": PINS[TEMPORAL],
                     "governing_record_locator": patient_lock_rel + "::" + TEMPORAL, "status": "PASS"})
    return records, bindings


def authorized(args, include_manifest=True):
    for name, digest in (("run_baseline.py", args.authorized_run_sha256),
                         ("verify_baseline.py", args.authorized_verifier_sha256),
                         ("protocol.md", args.authorized_protocol_sha256)):
        require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest) is not None
                and sha(OUT / name) == digest, "Externally authorized local digest differs: " + name)
        canonical((OUT / name).read_bytes())
    if include_manifest:
        digest = args.authorized_manifest_sha256
        require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest) is not None
                and sha(OUT / "source_manifest.json") == digest, "Source-manifest authorization differs")
        manifest = json.loads((OUT / "source_manifest.json").read_bytes())
        require(manifest["source_code_sha256"] == {"run_baseline.py": args.authorized_run_sha256,
                                                  "verify_baseline.py": args.authorized_verifier_sha256}
                and manifest["protocol_sha256"] == args.authorized_protocol_sha256, "Frozen local source binding differs")
        verify_lock("protocol_hashes.sha256", {"protocol.md"})


def int_token(token):
    value = Decimal(str(token))
    require(value.is_finite() and value == value.to_integral_value(), "Invalid integer identity")
    return int(value)


def ident(row):
    return (str(row["spectrum_id"]), int_token(row["source_row"]), int_token(row["patient_id"]), int_token(row["analysis_day"]))


def authenticated_raw(relative):
    raw = (ROOT / relative).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PINS[relative], "Input changed before parsing: " + relative)
    return raw


def target_values(allowed_keys, role):
    # Only the selected role's target byte token is converted; all other glucose fields remain opaque.
    require(role in ("calibration", "validation"), "Unauthorized target role")
    if role == "validation":
        verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    raw = authenticated_raw(METADATA)
    lines = raw.splitlines()
    header = b"spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,skin_thickness_um"
    require(len(lines) == 4342 and lines[0] == header, "Canonical metadata schema/row count differs")
    values = {}
    for line in lines[1:]:
        parts = line.split(b",")
        require(len(parts) == 8 and b'"' not in line, "Unsupported canonical metadata token layout")
        key = (parts[0].decode("ascii"), int(parts[1]), int(parts[2]), int(parts[3]))
        if key not in allowed_keys:
            continue
        require(key not in values, "Duplicate authorized metadata target")
        value = float(parts[5])  # Correctly rounded canonical decimal -> IEEE float64.
        require(math.isfinite(value), "Nonfinite authorized target")
        values[key] = value
    require(set(values) == allowed_keys, "Authorized target coverage differs")
    return values


def identity_hash(keys):
    ordered = sorted(keys, key=lambda key: key[1])
    text = "".join("|".join(map(str, key)) + "\n" for key in ordered)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parser_arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--authorized-run-sha256")
    parser.add_argument("--authorized-verifier-sha256")
    parser.add_argument("--authorized-protocol-sha256")
    parser.add_argument("--authorized-manifest-sha256")
    return parser


def diagnostic_failure(exc):
    # Preserve partial files; no cleanup, overwrite, tolerance change, or retry.
    if OUT.is_dir() and not (OUT / "verification_report.md").exists():
        import traceback
        report = "# Phase C post-hoc baseline: FAILED/PARTIAL\n\nNo completion is certified.\n\n" + type(exc).__name__ + ": " + str(exc) + "\n\n" + traceback.format_exc()
        write("verification_report.md", (report.rstrip() + "\n").encode("utf-8"))

def independent_membership():
    """Independent set/group reconciliation; only structural usecols are materialized."""
    import pandas as pd
    def read(relative, names):
        table = pd.read_csv(io.BytesIO(authenticated_raw(relative)), dtype=str, keep_default_na=False, usecols=list(names))
        return table.to_dict("records")
    split_rows = read(SPLIT, IDENTITY + ("benchmark_role", "benchmark_patient_eligible"))
    meta_rows = read(METADATA, IDENTITY)
    inner_rows = read(INNER, IDENTITY + ("phase_c_role", "inner_block"))
    summary_rows = read(SUMMARY, ("patient_id", "spectra_count", "unique_analysis_day_count", "benchmark_patient_eligible",
        "calibration_day_count", "validation_day_count", "unassigned_middle_day_count",
        "calibration_spectra_count", "validation_spectra_count", "unassigned_middle_spectra_count", "ineligible_spectra_count"))
    require(len(split_rows) == len(meta_rows) == 4341 and len(inner_rows) == 3279 and len(summary_rows) == 35, "Independent authority counts differ")
    assigned = {}
    patient_groups = {p: [] for p in range(1, 36)}
    for row in split_rows:
        key = ident(row)
        require(key not in assigned and key[1] >= 0 and key[3] >= 0 and key[2] in patient_groups, "Independent split identity invalid")
        role = row["benchmark_role"]
        require(role in EXPECTED_ROLES and row["benchmark_patient_eligible"] == str(key[2] in ELIGIBLE), "Independent eligibility/role token differs")
        require((key[2] in ELIGIBLE) == (role != "ineligible_insufficient_days"), "Independent ineligible inclusion")
        assigned[key] = role
        patient_groups[key[2]].append(key)
    metadata_keys = [ident(row) for row in meta_rows]
    require(len(set(metadata_keys)) == 4341 and set(metadata_keys) == set(assigned)
            and len({key[0] for key in assigned}) == 4341
            and {key[1] for key in assigned} == set(range(4341)), "Independent metadata/split composite coverage differs")
    roles = {role: {key for key, label in assigned.items() if label == role} for role in EXPECTED_ROLES}
    require({role: len(keys) for role, keys in roles.items()} == EXPECTED_ROLES, "Independent role counts differ")
    summaries = {int_token(row["patient_id"]): row for row in summary_rows}
    require(set(summaries) == set(patient_groups), "Independent summary identities differ")
    for person, all_keys in patient_groups.items():
        summary = summaries[person]
        require(summary["benchmark_patient_eligible"] == str(person in ELIGIBLE)
                and int_token(summary["spectra_count"]) == len(all_keys)
                and int_token(summary["unique_analysis_day_count"]) == len({key[3] for key in all_keys}), "Independent summary totals differ")
        for role, spectrum_field, day_field in (
            ("calibration", "calibration_spectra_count", "calibration_day_count"),
            ("validation", "validation_spectra_count", "validation_day_count"),
            ("unassigned_middle", "unassigned_middle_spectra_count", "unassigned_middle_day_count"),
            ("ineligible_insufficient_days", "ineligible_spectra_count", None)):
            selected = roles[role].intersection(all_keys)
            require(len(selected) == int_token(summary[spectrum_field]), "Independent summary role count differs")
            if day_field is not None:
                require(len({key[3] for key in selected}) == int_token(summary[day_field]), "Independent summary day count differs")
        if person in ELIGIBLE:
            cal_days = sorted({key[3] for key in roles["calibration"] if key[2] == person})
            val_days = sorted({key[3] for key in roles["validation"] if key[2] == person})
            observed = sorted({key[3] for key in all_keys})
            require(len(cal_days) == 25 and len(val_days) == 5 and not set(cal_days).intersection(val_days)
                    and cal_days == observed[:25] and val_days == observed[-5:], "Independent frozen day assignment differs")
    inner_lookup = {}
    patient_day_block = {}
    for row in inner_rows:
        key = ident(row)
        block = int_token(row["inner_block"])
        require(key not in inner_lookup and row["phase_c_role"] == "calibration" and 1 <= block <= 10, "Independent inner row differs")
        inner_lookup[key] = block
        day = (key[2], key[3])
        if day in patient_day_block:
            require(patient_day_block[day] == block, "Independent day crosses inner blocks")
        patient_day_block[day] = block
    require(set(inner_lookup) == roles["calibration"], "Independent inner/calibration identity set differs")
    for person in ELIGIBLE:
        counts = {block: set() for block in range(1, 11)}
        for (patient, day), block in patient_day_block.items():
            if patient == person:
                counts[block].add(day)
        require([len(counts[b]) for b in range(1, 11)] == [3, 3, 3, 3, 3, 2, 2, 2, 2, 2], "Independent inner block counts differ")
    return roles


def read_baseline(roles):
    raw = (OUT / "baseline_predictions_reference_free.csv").read_bytes()
    canonical(raw)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
    require(tuple(reader.fieldnames or ()) == PRED_SCHEMA, "Independent prediction schema differs")
    rows = list(reader)
    predictions = {ident(row): row for row in rows}
    require(len(rows) == len(predictions) == 666 and set(predictions) == roles["validation"], "Independent prediction identity coverage differs")
    for row in rows:
        require(row["comparator_id"] == "PATIENT_CALIBRATION_MEAN"
                and math.isfinite(float(row["prediction_glucose_mmol_L"])), "Independent baseline token invalid")
    return predictions


def prelock(args):
    import numpy as np
    from sklearn.dummy import DummyRegressor
    memberships(PRED_MEMBERS)
    authorized(args)
    authenticate()
    environment()
    require(not (OUT / "baseline_prediction_lock.sha256").exists(), "Independent pre-lock check must precede lock")
    roles = independent_membership()
    predictions = read_baseline(roles)
    cal_targets = target_values(roles["calibration"], "calibration")
    checks = []
    for person in ELIGIBLE:
        training = sorted((key for key in roles["calibration"] if key[2] == person), key=lambda key: key[1])
        require(all(key[2] == person for key in training), "Cross-patient calibration target prohibited")
        y = np.asarray([cal_targets[key] for key in training], dtype=np.float64)
        require(np.isfinite(y).all(), "Independent calibration targets nonfinite")
        model = DummyRegressor(strategy="mean")
        model.fit(np.zeros((len(y), 1), dtype=np.float64), y)
        require(model.constant_.shape == (1, 1), "Unexpected independent constant shape")
        constant = float(model.constant_[0, 0])
        maximum = 0.0
        validation = [key for key in roles["validation"] if key[2] == person]
        cal_hash = identity_hash(training)
        for key in validation:
            row = predictions[key]
            require(row["calibration_identity_sha256"] == cal_hash, "Independent calibration identity binding differs")
            difference = abs(float(row["prediction_glucose_mmol_L"]) - constant)
            require(difference <= ATOL, "Independent calibration constant/prediction differs")
            maximum = max(maximum, difference)
        checks.append({"patient_id": person, "calibration_spectra": len(training), "validation_spectra": len(validation),
                       "sklearn_dummy_constant_mmol_L": constant, "maximum_prediction_absolute_difference_mmol_L": maximum,
                       "calibration_identity_sha256": cal_hash, "status": "PASS"})
    del cal_targets
    authenticate()
    authorized(args)
    memberships(PRED_MEMBERS)
    result = {"status": "PRELOCK_PASS", "created_at_utc": timestamp(), "scientific_label": LABEL,
              "implementation": "Separate process; independent membership reconciliation; sklearn DummyRegressor on zero placeholder features.",
              "constants_verified": 33, "predictions_verified": 666, "role_counts": EXPECTED_ROLES,
              "calibration_targets_materialized": 3279, "validation_target_values_materialized": 0,
              "middle_or_ineligible_targets_materialized": 0, "original_performance_records_parsed": 0,
              "performance_calculations": 0, "patient_checks": checks,
              "prediction_file_sha256": sha(OUT / "baseline_predictions_reference_free.csv"),
              "rtol": 0, "atol": ATOL, "source_verifier_sha256": args.authorized_verifier_sha256,
              "execution_binding": {"argv": sys.argv, "run_source_sha256": args.authorized_run_sha256},
              "environment": environment(), "placeholder_dummy_constant_fits": 33,
              "original_models_fitted": 0, "preprocessing_operations": 0}
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


def final_verify(args):
    memberships(PRIMARY_MEMBERS)
    authorized(args)
    sources, bindings = authenticate()
    environment()
    verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    initial_hashes = {name: sha(OUT / name) for name in PRIMARY_MEMBERS}
    roles = independent_membership()
    baseline = read_baseline(roles)
    references = target_values(roles["validation"], "validation")
    comparison = json.loads((OUT / "baseline_comparison.json").read_bytes())
    require(comparison["status"] == "PRIMARY_CHECKS_PASS" and comparison["scientific_label"] == LABEL, "Primary status/label differs")
    before_lock = comparison["prelock_independent_verification"]
    require(before_lock["status"] == "PRELOCK_PASS" and before_lock["constants_verified"] == 33
            and before_lock["predictions_verified"] == 666 and before_lock["validation_target_values_materialized"] == 0
            and before_lock["original_performance_records_parsed"] == 0
            and before_lock["source_verifier_sha256"] == args.authorized_verifier_sha256
            and before_lock["prediction_file_sha256"] == sha(OUT / "baseline_predictions_reference_free.csv"),
            "Pre-lock independent evidence differs")
    require(len(before_lock["patient_checks"]) == 33
            and {row["patient_id"] for row in before_lock["patient_checks"]} == set(ELIGIBLE)
            and all(row["status"] == "PASS" and row["maximum_prediction_absolute_difference_mmol_L"] <= ATOL
                    for row in before_lock["patient_checks"]), "Pre-lock patient checks incomplete")
    for record in before_lock["patient_checks"]:
        person = record["patient_id"]
        constant = record["sklearn_dummy_constant_mmol_L"]
        require(abs(constant - comparison["calibration_constants_mmol_L"][str(person)]) <= ATOL,
                "Recorded primary/independent constant mismatch")
        calibration_keys = {key for key in roles["calibration"] if key[2] == person}
        validation_keys = {key for key in roles["validation"] if key[2] == person}
        require(record["calibration_identity_sha256"] == identity_hash(calibration_keys)
                and record["calibration_spectra"] == len(calibration_keys)
                and record["validation_spectra"] == len(validation_keys)
                and all(abs(float(baseline[key]["prediction_glucose_mmol_L"]) - constant) <= ATOL
                        for key in validation_keys), "Pre-lock evidence/current membership binding differs")
    primary_rows = list(csv.DictReader(io.StringIO((OUT / "baseline_patient_metrics.csv").read_text("utf-8"), newline="")))
    require(len(primary_rows) == 33 and tuple(primary_rows[0]) == METRIC_SCHEMA, "Primary patient metric schema differs")
    primary = {int_token(row["patient_id"]): row for row in primary_rows}
    require(set(primary) == set(ELIGIBLE), "Primary patient metric identities differ")
    # Original references/patient performance are only parsed after the new prediction lock is validated.
    original_rows = list(csv.DictReader(io.StringIO(authenticated_raw(C + "final_evaluation/phase_c_final_predictions_with_reference.csv").decode("utf-8"), newline="")))
    original = {ident(row): row for row in original_rows}
    stored_rows = list(csv.DictReader(io.StringIO(authenticated_raw(C + "final_evaluation/phase_c_patient_metrics.csv").decode("utf-8"), newline="")))
    stored = {int_token(row["patient_id"]): row for row in stored_rows}
    require(len(original_rows) == len(original) == 666 and set(original) == roles["validation"]
            and len(stored_rows) == 33 and set(stored) == set(ELIGIBLE), "Independent original evaluation identities differ")
    for key, row in original.items():
        reference = float(row["glucose_mmol_L"])
        require(math.isfinite(reference) and abs(reference - references[key]) <= ATOL, "Independent canonical/stored reference conflict")
    baseline_maes, baseline_mses, original_maes, original_mses = [], [], [], []
    patient_checks = []
    maximum_baseline = {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0}
    maximum_original = {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0}
    for person in ELIGIBLE:
        keys = sorted((key for key in roles["validation"] if key[2] == person), key=lambda key: key[1])
        residuals = [float(baseline[key]["prediction_glucose_mmol_L"]) - references[key] for key in keys]
        old_residuals = [float(original[key]["prediction_mmol_L"]) - references[key] for key in keys]
        require(all(math.isfinite(e) for e in residuals + old_residuals), "Independent residual nonfinite")
        count = len(keys)
        mae = math.fsum(abs(e) for e in residuals) / count
        mse = math.fsum(e * e for e in residuals) / count
        old_mae = math.fsum(abs(e) for e in old_residuals) / count
        old_mse = math.fsum(e * e for e in old_residuals) / count
        baseline_maes.append(mae)
        baseline_mses.append(mse)
        original_maes.append(old_mae)
        original_mses.append(old_mse)
        require(int_token(primary[person]["n_validation_spectra"]) == count
                and int_token(stored[person]["n_validation_spectra"]) == count, "Independent patient spectrum count differs")
        for field, value, old_value in (("mae_mmol_L", mae, old_mae), ("mse_mmol2_L2", mse, old_mse)):
            delta = abs(value - float(primary[person][field]))
            original_delta = abs(old_value - float(stored[person][field]))
            require(delta <= ATOL and original_delta <= ATOL, "Independent patient arithmetic/evaluation check failed")
            maximum_baseline[field] = max(maximum_baseline[field], delta)
            maximum_original[field] = max(maximum_original[field], original_delta)
        patient_checks.append({"patient_id": person, "n_validation_spectra": count,
                               "baseline_mae_mse_check": "PASS", "original_mae_mse_reproduction_check": "PASS"})
    bmae, brmse = math.fsum(baseline_maes) / 33, math.sqrt(math.fsum(baseline_mses) / 33)
    omae, ormse = math.fsum(original_maes) / 33, math.sqrt(math.fsum(original_mses) / 33)
    headline = json.loads(authenticated_raw(C + "final_evaluation/phase_c_final_metrics.json"))
    require(headline["scientific_label"] == LABEL and headline["status"] == "PASS"
            and headline["cohort"]["eligible_patient_ids"] == list(ELIGIBLE)
            and headline["cohort"]["patient_count"] == 33 and headline["cohort"]["final_validation_spectrum_count"] == 666,
            "Independent original headline label/cohort differs")
    stored_mae = headline["primary_metrics"]["patient_balanced_mae"]["point_estimate_mmol_L"]
    stored_rmse = headline["primary_metrics"]["patient_balanced_rmse"]["point_estimate_mmol_L"]
    require(abs(stored_mae - 2.5060477729346413) <= ATOL and abs(stored_rmse - 3.4286989736043036) <= ATOL
            and abs(omae - stored_mae) <= ATOL and abs(ormse - stored_rmse) <= ATOL, "Independent original headline check failed")
    for field, new_value, original_value in (("pb_mae_mmol_L", bmae, stored_mae), ("pb_rmse_mmol_L", brmse, stored_rmse)):
        require(abs(comparison["baseline"][field] - new_value) <= ATOL
                and comparison["original_phase_c_stored"][field] == original_value
                and abs(comparison["descriptive_phase_c_minus_baseline"][field] - (original_value - new_value)) <= ATOL,
                "Independent baseline headline/descriptive difference failed")
    authenticate()
    authorized(args)
    require(all(sha(OUT / name) == digest for name, digest in initial_hashes.items()), "New payload changed during final verification")
    verification = {"status": "COMPLETE_AND_LOCKED", "scientific_label": LABEL, "completed_at_utc": timestamp(),
        "post_hoc": True, "historical_blinding_restored": False,
        "independent_prelock_evidence": before_lock,
        "independent_evaluation_method": "Separate process, Python scalar errors and math.fsum; no primary arithmetic functions imported.",
        "rtol": 0, "atol": ATOL, "per_patient_checks": patient_checks,
        "baseline_patient_maximum_absolute_differences": maximum_baseline,
        "original_patient_reproduction_maximum_absolute_differences": maximum_original,
        "independent_baseline_headlines": {"pb_mae_mmol_L": bmae, "pb_rmse_mmol_L": brmse},
        "original_headline_reproduction": {"pb_mae_mmol_L": omae, "pb_rmse_mmol_L": ormse},
        "all_authenticated_sources_unchanged": True, "unique_authenticated_source_files": len(sources),
        "original_files_modified": 0, "existing_publication_files_modified": 0,
        "source_manifest_sha256": args.authorized_manifest_sha256,
        "primary_payload_sha256_before_final_verification": initial_hashes,
        "counters": {"prelock_dummy_placeholder_fits": 33, "final_verification_additional_dummy_fits": 0,
            "final_validation_references_materialized": 666, "original_patient_mae_mse_verification_rows": 33,
            "original_headline_endpoint_checks": 2, "original_confidence_intervals_recalculated": 0,
            "original_experiment_scripts_executed": 0, "original_models_fitted_or_refitted": 0,
            "preprocessing_or_model_selection": 0, "new_bootstrap_or_intervals": 0,
            "p_values_or_correlations_or_r_squared": 0, "patient_win_counts": 0, "cross_phase_contrasts": 0},
        "execution_binding": {"argv": sys.argv, "source_sha256": args.authorized_verifier_sha256},
        "environment": environment(),
        "integrity_limits": ["Hashes establish byte integrity/bindings for consulted sources, not validity of unrerun original model internals.",
            "This new calculation is post-hoc; locking does not recreate historical blinding.",
            "Original confidence intervals were not reproduced; no new inferential claim is authorized.",
            "Only a valid final results lock and exact twelve-file membership certify completion."]}
    report = "# Phase C Calibration-Mean Baseline Post-Hoc Verification\n\n"
    report += "Status: COMPLETE_AND_LOCKED, conditional on the valid final results lock.\n\n" + LABEL + "\n\n"
    report += ("This is a post-hoc descriptive benchmark proposed after Phase C results were known. "
               "The original Phase C protocol and selection candidates are unchanged. New prediction locking controlled this calculation but did not restore historical blinding.\n\n")
    report += "## Results (full-precision mmol/L)\n\n| Endpoint | Calibration-mean baseline | Original Phase C (stored) | Phase C minus baseline |\n|---|---:|---:|---:|\n"
    for field, label in (("pb_mae_mmol_L", "PB-MAE"), ("pb_rmse_mmol_L", "PB-RMSE")):
        report += "| " + label + " | " + repr(comparison["baseline"][field]) + " | " + repr(comparison["original_phase_c_stored"][field]) + " | " + repr(comparison["descriptive_phase_c_minus_baseline"][field]) + " |\n"
    report += ("\nPositive differences mean higher original Phase C error. The comparison is descriptive only; no CI or significance test is supplied.\n\n"
        "## Coverage and checks\n\n"
        "- 33 eligible patients; patients 18 and 29 excluded.\n"
        "- Exactly 3,279 calibration spectra and 25 observed calibration days per eligible patient.\n"
        "- Exactly 666 final-validation spectra and five observed validation days per eligible patient.\n"
        "- All 165 unassigned-middle and 231 ineligible-patient spectra excluded from target materialization and baseline calculation.\n"
        "- Exact spectrum_id/source_row/patient_id/analysis_day membership cross-checked against metadata, split manifest, patient summary and calibration-only inner manifest.\n"
        "- Day zero retained where present in the frozen authority; no calendar meaning inferred.\n"
        "- All 33 NumPy float64 means and all 666 serialized predictions independently checked against sklearn DummyRegressor before prediction locking, rtol=0 and atol=1e-12.\n"
        "- No validation target or original performance record was materialized in that pre-lock verification. Whole-file hashing is distinct from numerical parsing.\n"
        "- Independent post-lock Python/math.fsum baseline patient and headline arithmetic passed at the same tolerance.\n"
        "- Original patient MAE/MSE and two original point estimates were reproduced from stored predictions solely as authorized evaluation-code checks. No original CI was recalculated.\n"
        "- Nine user-pinned authorities match their governing ledgers; the temporal/final-lock bindings match Paper Source Package C1.02/C4.04. All 77 original final-lock members and 15 temporal-ledger members remain byte-identical.\n"
        "- Exact source-to-ledger locators and before/after hash pins are recorded in source_manifest.json. Every new source/protocol/manifest digest was fixed before baseline computation.\n"
        "- All new files use exclusive binary writes with UTF-8 no BOM, LF-only and terminal LF; no overwrite or cleanup was performed.\n\n"
        "## Scope and integrity limits\n\n"
        "This comparison concerns calibrated patients and does not estimate unseen-patient performance. Beating this mean comparator alone does not establish a biological glucose mechanism; failing to beat it does not establish absence of glucose information. "
        "No patient-win count, cross-phase contrast, clinical metric, causal inference or additional comparison is supplied. The original Phase C result, manuscript, other results and completed publication package were not changed.\n\n"
        "Hash checks certify the consulted byte identities and authority bindings, not an independent rerun of original preprocessing/model fitting or validation of their biological meaning. "
        "No original experiment, PLS fit, preprocessing, selection or evaluation script was executed. The separate verification implementations validate this bounded arithmetic, not historical blinding or submission readiness.\n\n"
        "Unresolved computational verification issues: none. Post-hoc/descriptive limitations remain.\n")
    write("independent_verification.json", jbytes(verification))
    write("verification_report.md", report.encode("utf-8"))
    authenticate()
    authorized(args)
    require(all(sha(OUT / name) == digest for name, digest in initial_hashes.items()), "Pre-publication payload changed")
    memberships(FILES - {"results_lock.sha256"})
    write("results_lock.sha256", lock_bytes(FILES - {"results_lock.sha256"}))
    verify_lock("results_lock.sha256", FILES - {"results_lock.sha256"})
    memberships(FILES)
    for name in FILES:
        canonical((OUT / name).read_bytes())
    print(json.dumps({"status": "COMPLETE_AND_LOCKED", "baseline": comparison["baseline"],
        "original_phase_c_stored": comparison["original_phase_c_stored"],
        "descriptive_phase_c_minus_baseline": comparison["descriptive_phase_c_minus_baseline"],
        "original_evaluation_checks": "PASS", "independent_prelock_and_postlock_checks": "PASS",
        "authenticated_source_files": len(sources), "files": [
            {"path": str(OUT / name), "bytes": (OUT / name).stat().st_size, "sha256": sha(OUT / name)}
            for name in sorted(FILES)]}, indent=2, sort_keys=True))


def main():
    parser = parser_arguments("Independent Phase C calibration-mean baseline verification")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--prelock", action="store_true")
    stages.add_argument("--final", action="store_true")
    args = parser.parse_args()
    if not args.prelock and not args.final:
        print("INERT: --prelock or --final required")
        return
    require(Path(__file__).resolve() == OUT / "verify_baseline.py" and sys.dont_write_bytecode, "Verifier path/bytecode policy differs")
    prelock(args) if args.prelock else final_verify(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        diagnostic_failure(exc)
        raise
