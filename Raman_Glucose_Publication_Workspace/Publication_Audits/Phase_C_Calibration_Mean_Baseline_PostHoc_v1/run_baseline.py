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

def structural_membership():
    import pandas as pd
    def frame(relative, columns):
        raw = authenticated_raw(relative)
        return pd.read_csv(io.BytesIO(raw), usecols=list(columns), dtype=str, keep_default_na=False).to_dict("records")
    meta_rows = frame(METADATA, IDENTITY)
    split_rows = frame(SPLIT, IDENTITY + ("benchmark_patient_eligible", "benchmark_role"))
    summary_fields = ("patient_id", "spectra_count", "unique_analysis_day_count", "benchmark_patient_eligible",
                      "calibration_day_count", "validation_day_count", "unassigned_middle_day_count",
                      "calibration_spectra_count", "validation_spectra_count", "unassigned_middle_spectra_count", "ineligible_spectra_count")
    summary_rows = frame(SUMMARY, summary_fields)
    inner_rows = frame(INNER, IDENTITY + ("phase_c_role", "inner_block"))
    require(len(meta_rows) == len(split_rows) == 4341 and len(summary_rows) == 35 and len(inner_rows) == 3279,
            "Structural authority row counts differ")
    meta = {ident(row) for row in meta_rows}
    require(len(meta) == 4341 and {key[1] for key in meta} == set(range(4341))
            and len({key[0] for key in meta}) == 4341 and {key[2] for key in meta} == set(range(1, 36))
            and all(key[3] >= 0 for key in meta), "Metadata composite identity coverage differs")
    by_role = {role: set() for role in EXPECTED_ROLES}
    all_split = set()
    for row in split_rows:
        key, role = ident(row), row["benchmark_role"]
        require(key not in all_split and role in by_role, "Duplicate split identity or unknown role")
        all_split.add(key)
        eligible = key[2] in ELIGIBLE
        require(row["benchmark_patient_eligible"] == str(eligible), "Patient eligibility flag differs")
        require((eligible and role != "ineligible_insufficient_days") or (not eligible and role == "ineligible_insufficient_days"),
                "Role conflicts with frozen patient eligibility")
        by_role[role].add(key)
    require(all_split == meta and {role: len(keys) for role, keys in by_role.items()} == EXPECTED_ROLES,
            "Split/metadata identity or role-count conflict")
    summaries = {int_token(row["patient_id"]): row for row in summary_rows}
    require(set(summaries) == set(range(1, 36)), "Patient summary IDs differ")
    for person in range(1, 36):
        row = summaries[person]
        patient_keys = [key for key in meta if key[2] == person]
        require(row["benchmark_patient_eligible"] == str(person in ELIGIBLE)
                and int_token(row["spectra_count"]) == len(patient_keys)
                and int_token(row["unique_analysis_day_count"]) == len({key[3] for key in patient_keys}),
                "Patient summary coverage differs")
        for role, spectra_field, days_field in (
            ("calibration", "calibration_spectra_count", "calibration_day_count"),
            ("validation", "validation_spectra_count", "validation_day_count"),
            ("unassigned_middle", "unassigned_middle_spectra_count", "unassigned_middle_day_count"),
            ("ineligible_insufficient_days", "ineligible_spectra_count", None)):
            keys = [key for key in by_role[role] if key[2] == person]
            require(int_token(row[spectra_field]) == len(keys), "Patient summary role-spectrum count differs")
            if days_field:
                require(int_token(row[days_field]) == len({key[3] for key in keys}), "Patient summary role-day count differs")
        if person in ELIGIBLE:
            cal = {key[3] for key in by_role["calibration"] if key[2] == person}
            val = {key[3] for key in by_role["validation"] if key[2] == person}
            require(len(cal) == 25 and len(val) == 5 and cal.isdisjoint(val), "Calibration/validation days conflict")
            days = sorted({key[3] for key in patient_keys})
            # Check the existing assignment; do not use this to create or replace membership.
            require(cal == set(days[:25]) and val == set(days[-5:]), "Frozen day-order contract differs")
    inner_set, day_blocks = set(), {}
    for row in inner_rows:
        key = ident(row)
        block = int_token(row["inner_block"])
        require(key not in inner_set and row["phase_c_role"] == "calibration" and 1 <= block <= 10,
                "Inner manifest role/block conflict")
        inner_set.add(key)
        day_blocks.setdefault((key[2], key[3]), set()).add(block)
    require(inner_set == by_role["calibration"] and all(len(value) == 1 for value in day_blocks.values()),
            "Inner/calibration composite identities differ")
    for person in ELIGIBLE:
        block_days = [sum(1 for (pat, day), blocks in day_blocks.items() if pat == person and block in blocks)
                      for block in range(1, 11)]
        require(block_days == [3, 3, 3, 3, 3, 2, 2, 2, 2, 2], "Inner block day counts differ")
    return by_role


def freeze(args):
    memberships(INITIAL)
    authorized(args, include_manifest=False)
    sources, bindings = authenticate()
    env = environment()
    require(env["bytecode_disabled"], "Bytecode must be disabled")
    manifest = {"status": "SOURCES_FROZEN_BEFORE_BASELINE_CALCULATION", "created_at_utc": timestamp(),
                "scientific_label": LABEL, "post_hoc": True, "prospective_preregistration": False,
                "source_files": sources, "source_to_governing_record_bindings": bindings,
                "research_root_read_only": str(ROOT), "output_directory": str(OUT),
                "source_code_sha256": {"run_baseline.py": args.authorized_run_sha256,
                                       "verify_baseline.py": args.authorized_verifier_sha256},
                "protocol_sha256": args.authorized_protocol_sha256,
                "environment": env, "freeze_argv": sys.argv,
                "authorization_attachment": r"C:\Users\admin\.codex\attachments\b3feae3b-8350-4aef-8f82-9c15b88bb06d\Pasted text.txt",
                "execution_stages": ["run_baseline.py --freeze", "run_baseline.py --analyze (invokes separate --prelock verifier before lock)",
                                     "verify_baseline.py --final"],
                "expected_role_counts": EXPECTED_ROLES, "eligible_patient_ids": list(ELIGIBLE),
                "ineligible_patient_ids": [18, 29], "baseline_constants_calculated": 0, "performance_calculations": 0,
                "integrity_scope": "Targeted authority/ledger/member byte integrity and this new calculation; not independent rerunning or biological validation of original models."}
    write("source_manifest.json", jbytes(manifest))
    write("protocol_hashes.sha256", lock_bytes({"protocol.md"}))
    memberships(FROZEN)
    authorized(args, include_manifest=False)
    authenticate()
    verify_lock("protocol_hashes.sha256", {"protocol.md"})
    print(json.dumps({"status": "PROTOCOL_AND_SOURCES_FROZEN", "protocol_sha256": sha(OUT / "protocol.md"),
                      "source_manifest_sha256": sha(OUT / "source_manifest.json"),
                      "authenticated_unique_source_files": len(sources), "baseline_or_performance_calculations": 0}, indent=2))


def analyze(args):
    import numpy as np
    import subprocess
    memberships(FROZEN)
    authorized(args)
    authenticate()
    environment()
    roles = structural_membership()
    calibration = target_values(roles["calibration"], "calibration")
    require(len(calibration) == 3279, "Calibration target count differs")
    constants, calibration_hashes, membership_records = {}, {}, []
    for person in ELIGIBLE:
        keys = sorted((key for key in roles["calibration"] if key[2] == person), key=lambda key: key[1])
        values = np.array([calibration[key] for key in keys], dtype=np.float64)
        constants[person] = float(np.mean(values, dtype=np.float64))
        require(math.isfinite(constants[person]), "Nonfinite calibration mean")
        calibration_hashes[person] = identity_hash(keys)
        val_keys = [key for key in roles["validation"] if key[2] == person]
        membership_records.append({"patient_id": person, "calibration_spectra": len(keys),
                                   "calibration_days": len({key[3] for key in keys}),
                                   "validation_spectra": len(val_keys), "validation_days": len({key[3] for key in val_keys}),
                                   "ordered_calibration_identity_sha256": calibration_hashes[person]})
    del calibration
    rows = []
    for key in sorted(roles["validation"], key=lambda key: (key[2], key[1])):
        rows.append(dict(zip(PRED_SCHEMA, (*key, "PATIENT_CALIBRATION_MEAN", constants[key[2]], calibration_hashes[key[2]]))))
    require(len(rows) == 666 and {ident(row) for row in rows} == roles["validation"], "Baseline prediction coverage differs")
    authenticate()
    authorized(args)
    write("baseline_predictions_reference_free.csv", cbytes(PRED_SCHEMA, rows))
    # A distinct process independently checks the actual serialized predictions before any prediction lock exists.
    command = [str(PYTHON), "-B", "-X", "utf8", str(OUT / "verify_baseline.py"), "--prelock",
               "--authorized-run-sha256", args.authorized_run_sha256,
               "--authorized-verifier-sha256", args.authorized_verifier_sha256,
               "--authorized-protocol-sha256", args.authorized_protocol_sha256,
               "--authorized-manifest-sha256", args.authorized_manifest_sha256]
    verified = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False, cwd=str(OUT))
    require(verified.returncode == 0 and not verified.stderr.strip(),
            "Independent pre-lock verifier failed: " + verified.stdout + verified.stderr)
    prelock = json.loads(verified.stdout)
    require(prelock["status"] == "PRELOCK_PASS" and prelock["validation_target_values_materialized"] == 0
            and prelock["original_performance_records_parsed"] == 0 and prelock["predictions_verified"] == 666
            and prelock["constants_verified"] == 33 and prelock["prediction_file_sha256"] == sha(OUT / "baseline_predictions_reference_free.csv"),
            "Independent pre-lock contract failed")
    authenticate()
    authorized(args)
    memberships(PRED_MEMBERS)
    write("baseline_prediction_lock.sha256", lock_bytes(PRED_MEMBERS))
    verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    lock_verified_at = timestamp()
    # Validation references and original patient/performance files may only be parsed after this point.
    references = target_values(roles["validation"], "validation")
    baseline_rows = list(csv.DictReader(io.StringIO((OUT / "baseline_predictions_reference_free.csv").read_text("utf-8"), newline="")))
    baseline = {ident(row): float(row["prediction_glucose_mmol_L"]) for row in baseline_rows}
    require(len(baseline) == 666 and set(baseline) == set(references), "Locked baseline/reference join differs")
    original_rows = list(csv.DictReader(io.StringIO(authenticated_raw(C + "final_evaluation/phase_c_final_predictions_with_reference.csv").decode("utf-8"), newline="")))
    original = {ident(row): row for row in original_rows}
    require(len(original_rows) == len(original) == 666 and set(original) == roles["validation"], "Original validation identities differ")
    for key, row in original.items():
        reference = float(row["glucose_mmol_L"])
        require(math.isfinite(reference) and abs(reference - references[key]) <= ATOL, "Original/canonical validation reference mismatch")
    stored_rows = list(csv.DictReader(io.StringIO(authenticated_raw(C + "final_evaluation/phase_c_patient_metrics.csv").decode("utf-8"), newline="")))
    stored = {int_token(row["patient_id"]): row for row in stored_rows}
    require(len(stored_rows) == 33 and set(stored) == set(ELIGIBLE), "Original patient metric cohort differs")
    metrics, reproduced_original = [], []
    check_maxima = {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0}
    for person in ELIGIBLE:
        keys = sorted((key for key in roles["validation"] if key[2] == person), key=lambda key: key[1])
        ref = np.array([references[key] for key in keys], dtype=np.float64)
        pred = np.array([baseline[key] for key in keys], dtype=np.float64)
        old_pred = np.array([float(original[key]["prediction_mmol_L"]) for key in keys], dtype=np.float64)
        require(np.isfinite(ref).all() and np.isfinite(pred).all() and np.isfinite(old_pred).all(), "Nonfinite evaluation pair")
        error = pred - ref
        mae, mse = float(np.mean(np.abs(error))), float(np.mean(error * error))
        metrics.append(dict(zip(METRIC_SCHEMA, (person, len(keys), mae, mse))))
        original_error = old_pred - ref
        old_mae, old_mse = float(np.mean(np.abs(original_error))), float(np.mean(original_error * original_error))
        reproduced_original.append((old_mae, old_mse))
        require(int_token(stored[person]["n_validation_spectra"]) == len(keys), "Original patient spectrum count differs")
        for field, value in (("mae_mmol_L", old_mae), ("mse_mmol2_L2", old_mse)):
            difference = abs(value - float(stored[person][field]))
            require(difference <= ATOL, "Original patient metric reproduction failed")
            check_maxima[field] = max(check_maxima[field], difference)
    pb_mae = float(np.mean([row["mae_mmol_L"] for row in metrics], dtype=np.float64))
    pb_rmse = math.sqrt(float(np.mean([row["mse_mmol2_L2"] for row in metrics], dtype=np.float64)))
    original_mae_check = float(np.mean([row[0] for row in reproduced_original], dtype=np.float64))
    original_rmse_check = math.sqrt(float(np.mean([row[1] for row in reproduced_original], dtype=np.float64)))
    headline = json.loads(authenticated_raw(C + "final_evaluation/phase_c_final_metrics.json"))
    require(headline["status"] == "PASS" and headline["scientific_label"] == LABEL
            and headline["cohort"]["eligible_patient_ids"] == list(ELIGIBLE)
            and headline["cohort"]["patient_count"] == 33 and headline["cohort"]["final_validation_spectrum_count"] == 666,
            "Original headline label/cohort differs")
    old_mae = headline["primary_metrics"]["patient_balanced_mae"]["point_estimate_mmol_L"]
    old_rmse = headline["primary_metrics"]["patient_balanced_rmse"]["point_estimate_mmol_L"]
    require(abs(old_mae - 2.5060477729346413) <= ATOL and abs(old_rmse - 3.4286989736043036) <= ATOL,
            "Stored original endpoints differ from authorization")
    require(abs(old_mae - original_mae_check) <= ATOL and abs(old_rmse - original_rmse_check) <= ATOL,
            "Original headline reproduction failed")
    comparison = {
        "status": "PRIMARY_CHECKS_PASS", "completion_authorities": ["independent_verification.json", "results_lock.sha256"],
        "scientific_label": LABEL, "post_hoc": True, "historical_blinding_restored": False,
        "baseline": {"pb_mae_mmol_L": pb_mae, "pb_rmse_mmol_L": pb_rmse},
        "original_phase_c_stored": {"pb_mae_mmol_L": old_mae, "pb_rmse_mmol_L": old_rmse},
        "descriptive_phase_c_minus_baseline": {"pb_mae_mmol_L": old_mae - pb_mae, "pb_rmse_mmol_L": old_rmse - pb_rmse},
        "difference_direction": "Positive means higher original Phase C error.",
        "unit": "mmol/L", "cohort": {"eligible_patient_ids": list(ELIGIBLE), "excluded_patient_ids": [18, 29],
            "eligible_patients": 33, "role_counts": EXPECTED_ROLES, "calibration_days_per_patient": 25, "validation_days_per_patient": 5},
        "calibration_constants_mmol_L": constants, "per_patient_membership": membership_records,
        "mean_definition": "Ordinary spectrum-weighted float64 arithmetic mean; ascending source_row within patient.",
        "prelock_independent_verification": prelock,
        "prelock_verifier_stdout_sha256": hashlib.sha256(verified.stdout.encode("utf-8")).hexdigest(),
        "prelock_verifier_command": command, "prediction_lock_verified_before_evaluation_at_utc": lock_verified_at,
        "original_evaluation_code_check": {"status": "PASS", "patients": 33, "rtol": 0, "atol": ATOL,
            "maximum_patient_absolute_differences": check_maxima, "reproduced_pb_mae_mmol_L": original_mae_check,
            "reproduced_pb_rmse_mmol_L": original_rmse_check, "original_confidence_intervals_recalculated": False},
        "operation_counters": {"baseline_constants_calculated": 33, "baseline_prediction_rows_generated": 666,
            "calibration_targets_materialized_primary": 3279, "validation_targets_materialized_primary_after_lock": 666,
            "unassigned_middle_or_ineligible_targets_materialized": 0, "baseline_patient_mae_mse_rows": 33,
            "baseline_headline_endpoints": 2, "descriptive_differences": 2, "original_patient_mae_mse_rows_reproduced_for_checks": 33,
            "original_headline_endpoints_reproduced_for_checks": 2, "original_models_fitted": 0, "preprocessing_operations": 0,
            "original_evaluation_scripts_executed": 0, "model_selection_operations": 0, "spectral_intensity_access": 0,
            "new_bootstrap_or_confidence_intervals": 0, "original_confidence_intervals_recalculated": 0,
            "p_values": 0, "correlations_or_r_squared": 0, "clinical_metrics": 0, "patient_win_counts": 0,
            "bias_or_pooled_metrics": 0, "cross_phase_contrasts": 0},
        "environment": environment(), "source_manifest_sha256": args.authorized_manifest_sha256,
        "prediction_lock_sha256": sha(OUT / "baseline_prediction_lock.sha256"),
        "execution_binding": {"argv": sys.argv, "run_source_sha256": args.authorized_run_sha256}}
    authenticate()
    authorized(args)
    verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    write("baseline_patient_metrics.csv", cbytes(METRIC_SCHEMA, metrics))
    write("baseline_comparison.json", jbytes(comparison))
    memberships(PRIMARY_MEMBERS)
    print(json.dumps({"status": comparison["status"], "baseline": comparison["baseline"],
        "original_phase_c_stored": comparison["original_phase_c_stored"],
        "descriptive_phase_c_minus_baseline": comparison["descriptive_phase_c_minus_baseline"],
        "prelock_independent_checks": prelock["status"],
        "original_evaluation_code_check": comparison["original_evaluation_code_check"],
        "prediction_lock_sha256": comparison["prediction_lock_sha256"]}, indent=2))


def main():
    parser = parser_arguments("Bounded post-hoc Phase C patient calibration-mean comparison")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--freeze", action="store_true")
    stages.add_argument("--analyze", action="store_true")
    args = parser.parse_args()
    if not args.freeze and not args.analyze:
        print("INERT: explicit --freeze or --analyze required")
        return
    require(Path(__file__).resolve() == OUT / "run_baseline.py" and sys.dont_write_bytecode, "Execution path/bytecode policy differs")
    for name in FILES:
        require(len(str(OUT / name).encode("utf-16-le")) // 2 < 260, "Output path exceeds Windows path limit")
    freeze(args) if args.freeze else analyze(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        diagnostic_failure(exc)
        raise
