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
OUT = WORKSPACE / "Publication_Audits" / "Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1"
PACKAGE = WORKSPACE / "Paper_Source_Packages" / "Raman_Glucose_Paper_Source_v1_2026-11-02"
COMPARISON_DIR = WORKSPACE / "Publication_Audits" / "Workspace_Comparison_20261102T105257Z"
PYTHON = Path(r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe")
PINS = {
  "01_raw_extracted/metadata.csv": "42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd",
  "05_modeling/phase_b_random_spectrum_leakage/outer_spectrum_fold_manifest.csv": "63d455b1ffa10805947b82fc5793d1ee63d4475142945e36a12b4d92cabcc4e0",
  "05_modeling/phase_b_random_spectrum_leakage/phase_b_random_spectrum_validation_protocol.md": "10cc2968d35e0c87b7c609d1429633f387bd7eeed421f6d7cc4f6d494a9163f8",
  "05_modeling/phase_b_random_spectrum_leakage/phase_b_split_hashes.sha256": "7cb0805028a01d65c7ba74bf451cf0df6c6c67683bc419b40197aee5f75b25b4",
  "02_audit/phase_b_final_evaluation_and_validation_optimism_gap_protocol.md": "dc97734374a34678781ba2512865daea322faaa44288863cd7f0cbc192200b40",
  "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json": "22900786ab10d963f3ed8d92cf5333a1041803a3b89db1a53a8bfda0838628b8",
  "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_patient_metrics.csv": "e9f3b628eca6c55270fa021706df25298279542fa529e016c9f03ce6af450abc",
  "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_audit.json": "ea1cabb090ad246c4888f779e7bb3b69a52c17354d5a6212fa8123acd40b4e87",
  "05_modeling/phase_b_random_spectrum_leakage/final_evaluation/results/phase_b_final_evaluation_hashes.sha256": "5111ae122dcf3ccadbe6e8eb284ca7e152a4715f9f838a4bf16b73ce659d6fb2"
}
B = "05_modeling/phase_b_random_spectrum_leakage/"
METADATA = "01_raw_extracted/metadata.csv"
SPLIT = B + "outer_spectrum_fold_manifest.csv"
SPLIT_RECEIPT = B + "phase_b_split_hashes.sha256"
RESULTS = B + "final_evaluation/results/"
AUDIT = RESULTS + "phase_b_final_evaluation_audit.json"
RESULT_RECEIPT = RESULTS + "phase_b_final_evaluation_hashes.sha256"
EVAL_PROTOCOL = "02_audit/phase_b_final_evaluation_and_validation_optimism_gap_protocol.md"
EVAL_RECEIPT = "02_audit/phase_b_final_evaluation_protocol_hashes.sha256"
EVAL_RECEIPT_SHA = "3b86ac1c69454630bf265f28a2b8d0177598e079d17302c6267925164b5668a0"
ORIGINAL_CODE = "08_code/27_run_phase_b_final_evaluation.py"
ORIGINAL_CODE_SHA = "e2ea25f66a6e5ab46ac10c18290d70bfc0a07ed4e5b887588f6474a031c446d6"
FOLD_RECEIPTS = {
    1: "56465290d4286febafff31d234a6e97803127a4ec0ca96983dcd59c9f9acc276",
    2: "792d85859b838a59a449af3c66f4d667cfb540db75dbaae39ef22087a9ff6ca7",
    3: "b6fa3c24ce547c2376033e3008e398fa8bfb77edbb62f7c6adfaa2edb9c23009",
    4: "e6e9d900cd251d3ea21ae89bc2b7ff5f32528803d66a70f517711b00f626d8bc",
    5: "4d147ff0d999b4a3e4cc96e84293898240fbd1d482f2653f6a7efcb341568bd8"}
WORKSPACE_PINS = {
    COMPARISON_DIR / "FILE_COMPARISON.json": "536c250ddfbdc88b21f15fda5eaf3279f375fcd4fd27925812669c2ab5bed360",
    COMPARISON_DIR / "SHA256SUMS.txt": "d2a5598b2ba60ad1c36ccd78e979d02d45c522f4410427f29a80602a1785daac",
    PACKAGE / "PACKAGE_SHA256SUMS.txt": "4cd3f511ff73c0baa28272f882637551bcbbebf18330fa00f36b39b1f003be8c",
    PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv": "fd16692be37ae172a331ef07ea1e2a101eb005c827d55c01126b04f028edbafe"}
LABEL = "Intentional random spectrum-level subject-leakage stress test. Not a valid estimate of unseen-patient generalization."
ATOL = 1e-12
PATIENTS = tuple(range(1, 36))
FOLD_COUNTS = {1: 869, 2: 868, 3: 868, 4: 868, 5: 868}
ENV = {"python": "3.10.11", "numpy": "2.2.6", "pandas": "2.3.3", "scikit_learn": "1.7.2"}
ID3 = ("spectrum_id", "source_row", "patient_id")
SPLIT_COLS = ID3 + ("outer_test_fold",)
ORIGINAL_ID_COLS = ID3 + ("outer_fold",)
PRED_SCHEMA = ("spectrum_id", "source_row", "patient_id", "outer_fold", "comparator_id",
               "prediction_glucose_mmol_L", "patient_training_identity_sha256")
PATIENT_SCHEMA = ("patient_id", "n_spectra", "mae_mmol_L", "mse_mmol2_L2")
FILES = {"protocol.md", "protocol_hashes.sha256", "source_manifest.json", "run_baseline.py", "verify_baseline.py",
         "baseline_predictions_reference_free.csv", "baseline_prediction_lock.sha256", "baseline_patient_metrics.csv",
         "baseline_comparison.json", "independent_verification.json", "verification_report.md", "results_lock.sha256"}
INITIAL = {"protocol.md", "run_baseline.py", "verify_baseline.py"}
FROZEN = INITIAL | {"protocol_hashes.sha256", "source_manifest.json"}
PRED_MEMBERS = FROZEN | {"baseline_predictions_reference_free.csv"}
PRIMARY_MEMBERS = PRED_MEMBERS | {"baseline_prediction_lock.sha256", "baseline_patient_metrics.csv", "baseline_comparison.json"}
ROOT_PINS = {}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def safe(path):
    require(path.is_absolute(), "Absolute path required")
    for ancestor in (path, *path.parents):
        if ancestor.exists():
            require(not ancestor.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                    "Reparse point refused: " + str(ancestor))
    return path


def digest(path):
    safe(path)
    require(path.is_file(), "Missing regular source: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(raw):
    require(raw and not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"), "Noncanonical new text")
    raw.decode("utf-8")
    return raw


def write(name, raw):
    require(name in FILES, "Unauthorized output member")
    path = safe(OUT / name)
    require(path.parent == OUT and not path.exists(), "Overwrite refused: " + str(path))
    canonical(raw)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw and digest(path) == hashlib.sha256(raw).hexdigest(), "Output bytes/hash differ")


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def csv_bytes(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def parse_receipt(raw):
    members = {}
    for line in raw.decode("utf-8").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        require(m is not None and m[2] not in members, "Malformed/duplicate receipt")
        path = Path(m[2])
        require(not path.is_absolute() and ".." not in path.parts and "\\" not in m[2], "Unsafe receipt member")
        members[m[2]] = m[1]
    return members


def selected_json(raw, wanted):
    """Lexically skip unselected top-level values, without decoding performance/gap subtrees."""
    text = raw.decode("utf-8")
    decoder = json.JSONDecoder()
    def end_value(i):
        depth, quoted, escaped = 0, False, False
        while i < len(text):
            char = text[i]
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in "[{":
                depth += 1
            elif char in "]}":
                if depth == 0:
                    return i
                depth -= 1
            elif char == "," and depth == 0:
                return i
            i += 1
        return i
    require(text.lstrip().startswith("{"), "Expected JSON object")
    i, result = text.index("{") + 1, {}
    while True:
        while text[i].isspace() or text[i] == ",":
            i += 1
        if text[i] == "}":
            break
        key, i = decoder.raw_decode(text, i)
        require(isinstance(key, str), "Invalid JSON object key")
        while text[i].isspace():
            i += 1
        require(text[i] == ":", "Invalid JSON object separator")
        i += 1
        while text[i].isspace():
            i += 1
        end = end_value(i)
        if key in wanted:
            require(key not in result, "Duplicate selected JSON key")
            result[key] = json.loads(text[i:end])
        i = end
    require(set(result) == set(wanted), "Missing selected JSON fields: " + repr(set(wanted) - set(result)))
    return result


def authenticate():
    global ROOT_PINS
    records, bindings, hashes, scopes = [], [], {}, []
    def check(path, expected, locator):
        actual = digest(path)
        require(actual == expected, "Authority hash mismatch: " + str(path))
        key = str(path)
        if key in hashes:
            require(hashes[key] == expected, "Conflicting recorded expected hashes")
        else:
            hashes[key] = expected
            records.append({"path": key, "expected_sha256": expected, "observed_sha256": actual, "status": "PASS"})
        bindings.append({"path": key, "recorded_sha256": expected, "governing_locator": locator, "status": "PASS"})
    for rel, expected in PINS.items():
        check(ROOT / rel, expected, "Explicit user pin")
    for path, expected in WORKSPACE_PINS.items():
        check(path, expected, "Explicit user pin or previously verified comparison-receipt digest")
    comparison_receipt = parse_receipt((COMPARISON_DIR / "SHA256SUMS.txt").read_bytes())
    require(comparison_receipt["FILE_COMPARISON.json"] == WORKSPACE_PINS[COMPARISON_DIR / "FILE_COMPARISON.json"], "Comparison audit receipt binding differs")
    bindings.append({"path": str(COMPARISON_DIR / "FILE_COMPARISON.json"),
                     "recorded_sha256": comparison_receipt["FILE_COMPARISON.json"],
                     "governing_locator": str(COMPARISON_DIR / "SHA256SUMS.txt") + "::FILE_COMPARISON.json", "status": "PASS"})
    comparison = json.loads((COMPARISON_DIR / "FILE_COMPARISON.json").read_bytes())
    package_rel = "Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02/PACKAGE_SHA256SUMS.txt"
    rows = [row for row in comparison["identical_files"] if row["relative_path"] == package_rel]
    require(len(rows) == 1 and rows[0]["sha256"] == WORKSPACE_PINS[PACKAGE / "PACKAGE_SHA256SUMS.txt"], "Package receipt historical binding differs")
    check(PACKAGE / "PACKAGE_SHA256SUMS.txt", rows[0]["sha256"],
          str(COMPARISON_DIR / "FILE_COMPARISON.json") + "#/identical_files[relative_path=" + package_rel + "]/sha256")
    package_receipt = parse_receipt((PACKAGE / "PACKAGE_SHA256SUMS.txt").read_bytes())
    check(PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv", package_receipt["00_SCOPE/SOURCE_MANIFEST.csv"],
          str(PACKAGE / "PACKAGE_SHA256SUMS.txt") + "::00_SCOPE/SOURCE_MANIFEST.csv")
    package_rows = list(csv.DictReader(io.StringIO((PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv").read_text("utf-8"), newline="")))
    ids = {"B1.01": B + "phase_b_random_spectrum_validation_protocol.md", "B1.02": SPLIT_RECEIPT, "B1.04": SPLIT,
           "A1.03": EVAL_PROTOCOL, "A1.04": EVAL_RECEIPT, "B2.04": RESULT_RECEIPT}
    for fold in range(1, 6):
        ids[f"B{fold:02d}.04"] = B + f"runtime/outer_fold_{fold:02d}/outer_prediction_lock.sha256"
    for package_id, rel in ids.items():
        matched = [row for row in package_rows if row["id"] == package_id and row["source"] == str(ROOT / rel)]
        require(len(matched) == 1, "Missing/ambiguous package source binding: " + package_id)
        row = matched[0]
        if rel in PINS:
            expected = PINS[rel]
        elif rel == EVAL_RECEIPT:
            expected = EVAL_RECEIPT_SHA
        else:
            expected = FOLD_RECEIPTS[int(package_id[1:3])]
        require(all(row[field] == expected for field in ("sha256", "expected_sha256", "verified_source_sha256", "verified_copy_sha256")),
                "Package source recorded hashes disagree: " + rel)
        check(ROOT / rel, expected, str(PACKAGE / "00_SCOPE/SOURCE_MANIFEST.csv") + "::id=" + package_id)
    result_receipt = parse_receipt((ROOT / RESULT_RECEIPT).read_bytes())
    result_consulted = [AUDIT, RESULTS + "phase_b_final_metrics_and_validation_optimism_gap.json", RESULTS + "phase_b_patient_metrics.csv"]
    for rel in result_consulted:
        require(result_receipt[rel] == PINS[rel], "Result receipt differs from user pin")
        check(ROOT / rel, result_receipt[rel], RESULT_RECEIPT + "::" + rel)
    scopes.append({"receipt": str(ROOT / RESULT_RECEIPT), "total_members": len(result_receipt), "consulted_members": result_consulted,
                   "entire_historical_member_set_verified": False})
    split_receipt = parse_receipt((ROOT / SPLIT_RECEIPT).read_bytes())
    for name in ("phase_b_random_spectrum_validation_protocol.md", "outer_spectrum_fold_manifest.csv"):
        check(ROOT / (B + name), split_receipt[name], SPLIT_RECEIPT + "::" + name)
    scopes.append({"receipt": str(ROOT / SPLIT_RECEIPT), "total_members": len(split_receipt),
                   "consulted_members": ["phase_b_random_spectrum_validation_protocol.md", "outer_spectrum_fold_manifest.csv"],
                   "entire_historical_member_set_verified": False})
    audit = selected_json((ROOT / AUDIT).read_bytes(), {"governing_hashes", "output_hashes", "status", "scientific_label"})
    require(audit["status"] == "PASS" and audit["scientific_label"] == LABEL, "Original audit status/label differs")
    governed = audit["governing_hashes"]
    require(governed["metadata_sha256"] == PINS[METADATA] and governed["outer_manifest_sha256"] == PINS[SPLIT]
            and governed["protocol_sha256"] == PINS[EVAL_PROTOCOL]
            and governed["protocol_sidecar_sha256"] == EVAL_RECEIPT_SHA
            and governed["script_27_sha256"] == ORIGINAL_CODE_SHA, "Original audit authority bindings differ")
    for rel, field in ((METADATA, "metadata_sha256"), (SPLIT, "outer_manifest_sha256"), (EVAL_PROTOCOL, "protocol_sha256"),
                       (EVAL_RECEIPT, "protocol_sidecar_sha256"), (ORIGINAL_CODE, "script_27_sha256")):
        check(ROOT / rel, governed[field], AUDIT + "#/governing_hashes/" + field)
    evaluation_receipt = parse_receipt((ROOT / EVAL_RECEIPT).read_bytes())
    check(ROOT / EVAL_PROTOCOL, evaluation_receipt[EVAL_PROTOCOL], EVAL_RECEIPT + "::" + EVAL_PROTOCOL)
    for name in ("phase_b_final_metrics_and_validation_optimism_gap.json", "phase_b_patient_metrics.csv"):
        check(ROOT / (RESULTS + name), audit["output_hashes"][name], AUDIT + "#/output_hashes/" + name)
    for fold in range(1, 6):
        folder = B + f"runtime/outer_fold_{fold:02d}/"
        receipt_rel = folder + "outer_prediction_lock.sha256"
        require(governed["fold_lock_sha256"][str(fold)] == FOLD_RECEIPTS[fold], "Audit/package fold receipt disagreement")
        check(ROOT / receipt_rel, governed["fold_lock_sha256"][str(fold)], AUDIT + "#/governing_hashes/fold_lock_sha256/" + str(fold))
        receipt = parse_receipt((ROOT / receipt_rel).read_bytes())
        consulted = [METADATA, SPLIT, SPLIT_RECEIPT, B + "phase_b_random_spectrum_validation_protocol.md",
                     folder + "checkpoint_state.json", folder + "outer_predictions_unreferenced.csv", folder + "run_manifest.json"]
        for rel in consulted:
            check(ROOT / rel, receipt[rel], receipt_rel + "::" + rel)
        checkpoint = selected_json((ROOT / (folder + "checkpoint_state.json")).read_bytes(), {"status", "outer_fold"})
        require(checkpoint == {"status": "COMPLETE_AND_LOCKED", "outer_fold": fold}, "Original checkpoint not complete/locked")
        scopes.append({"receipt": str(ROOT / receipt_rel), "total_members": len(receipt), "consulted_members": consulted,
                       "entire_historical_member_set_verified": False})
    ROOT_PINS = {str(Path(path).relative_to(ROOT)).replace("\\", "/"): expected
                 for path, expected in hashes.items() if Path(path).is_relative_to(ROOT)}
    return records, bindings, scopes


def authorized(args, manifest=True):
    for name, value in (("run_baseline.py", args.authorized_run_sha256), ("verify_baseline.py", args.authorized_verifier_sha256),
                        ("protocol.md", args.authorized_protocol_sha256)):
        require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None and digest(OUT / name) == value,
                "Externally authorized local digest differs: " + name)
        canonical((OUT / name).read_bytes())
    if manifest:
        value = args.authorized_manifest_sha256
        require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None
                and digest(OUT / "source_manifest.json") == value, "Source manifest authorization differs")
        data = json.loads((OUT / "source_manifest.json").read_bytes())
        require(data["code_sha256"] == {"run_baseline.py": args.authorized_run_sha256, "verify_baseline.py": args.authorized_verifier_sha256}
                and data["protocol_sha256"] == args.authorized_protocol_sha256, "Frozen local binding differs")
        verify_lock("protocol_hashes.sha256", {"protocol.md"})


def membership(expected):
    safe(OUT)
    require(OUT.resolve() == OUT and OUT.is_dir(), "Output directory differs")
    members = list(OUT.iterdir())
    require({p.name for p in members} == expected and all(p.is_file() for p in members), "Unexpected/partial output membership")
    for p in members:
        safe(p)


def lock_bytes(names):
    return "".join(digest(OUT / name) + "  " + name + "\n" for name in sorted(names)).encode("utf-8")


def verify_lock(name, names):
    entries = parse_receipt((OUT / name).read_bytes())
    require(set(entries) == names and name not in entries, "Local lock membership differs")
    for member, expected in entries.items():
        require(digest(OUT / member) == expected, "Local lock hash differs: " + member)


def environment():
    import numpy as np
    import pandas as pd
    import sklearn
    values = {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__}
    require(values == ENV and Path(sys.executable).resolve() == PYTHON.resolve() and sys.dont_write_bytecode, "Environment/bytecode policy differs")
    return {**values, "executable": str(Path(sys.executable).resolve()), "bytecode_disabled": True}


def original_bytes(relative):
    require(relative in ROOT_PINS, "Source must be authenticated before parsing: " + relative)
    raw = (ROOT / relative).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == ROOT_PINS[relative], "Source changed before parsing: " + relative)
    return raw


def integer(token):
    value = Decimal(str(token))
    require(value.is_finite() and value == value.to_integral_value(), "Invalid integer identity")
    return int(value)


def id3(row):
    return str(row["spectrum_id"]), integer(row["source_row"]), integer(row["patient_id"])


def training_hash(patient, fold, keys):
    text = f"patient_id={patient}|outer_fold={fold}\n"
    text += "".join("|".join(map(str, key)) + "\n" for key in sorted(keys, key=lambda key: key[1]))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def selected_targets(allowed_keys, evaluation=False):
    if evaluation:
        verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    raw = original_bytes(METADATA)
    lines = raw.splitlines()
    require(len(lines) == 4342 and lines[0] ==
            b"spectrum_id,source_row,patient_id,analysis_day,timestamp_raw,glucose_mmol_L,collection_depth_um,skin_thickness_um",
            "Canonical metadata header/count differs")
    result = {}
    for line in lines[1:]:
        fields = line.split(b",")
        require(len(fields) == 8 and b'"' not in line, "Unsupported canonical metadata layout")
        key = (fields[0].decode("ascii"), int(fields[1]), int(fields[2]))
        if key in allowed_keys:
            require(key not in result, "Duplicate authorized target")
            value = float(fields[5])
            require(math.isfinite(value), "Nonfinite authorized target")
            result[key] = value
    require(set(result) == allowed_keys, "Selected target identity coverage differs")
    return result


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--authorized-run-sha256")
    parser.add_argument("--authorized-verifier-sha256")
    parser.add_argument("--authorized-protocol-sha256")
    parser.add_argument("--authorized-manifest-sha256")
    return parser


def failure(exc):
    if OUT.is_dir() and not (OUT / "verification_report.md").exists():
        import traceback
        text = "# Phase B baseline FAILED/PARTIAL\n\nCompletion is not certified.\n\n" + type(exc).__name__ + ": " + str(exc) + "\n\n" + traceback.format_exc()
        write("verification_report.md", (text.rstrip() + "\n").encode("utf-8"))

def structural_membership():
    import pandas as pd
    def structural(relative, columns):
        return pd.read_csv(io.BytesIO(original_bytes(relative)), usecols=list(columns),
                           dtype=str, keep_default_na=False).to_dict("records")
    metadata = structural(METADATA, ID3)
    split_rows = structural(SPLIT, SPLIT_COLS)
    require(len(metadata) == len(split_rows) == 4341, "Metadata/split row count differs")
    meta_keys = {id3(row) for row in metadata}
    assignments = {id3(row): integer(row["outer_test_fold"]) for row in split_rows}
    require(len(meta_keys) == len(assignments) == 4341 and set(assignments) == meta_keys
            and len({key[0] for key in meta_keys}) == 4341 and {key[1] for key in meta_keys} == set(range(4341))
            and {key[2] for key in meta_keys} == set(PATIENTS), "Frozen composite identity coverage differs")
    require(set(assignments.values()) == set(FOLD_COUNTS), "Unexpected test fold")
    original_keys = set()
    for fold in range(1, 6):
        expected = {key for key, assigned in assignments.items() if assigned == fold}
        development = set(assignments) - expected
        require(len(expected) == FOLD_COUNTS[fold] and len(development) == 4341 - FOLD_COUNTS[fold]
                and expected.isdisjoint(development)
                and {key[2] for key in expected} == {key[2] for key in development} == set(PATIENTS),
                "Fold spectrum counts/patient coverage differ")
        rel = B + f"runtime/outer_fold_{fold:02d}/outer_predictions_unreferenced.csv"
        # Pre-lock parsing deliberately excludes original numeric predictions.
        rows = structural(rel, ORIGINAL_ID_COLS)
        keys = {id3(row) for row in rows}
        require(len(rows) == len(keys) == FOLD_COUNTS[fold] and keys == expected
                and all(integer(row["outer_fold"]) == fold for row in rows), "Original locked prediction membership differs")
        require(not original_keys.intersection(keys), "Original spectrum predicted in multiple folds")
        original_keys.update(keys)
        for patient in PATIENTS:
            require(any(key[2] == patient for key in expected) and any(key[2] == patient for key in development),
                    "Empty patient-fold subset")
    require(original_keys == set(assignments), "Original consolidated prediction identity coverage differs")
    return assignments


def freeze(args):
    membership(INITIAL)
    authorized(args, manifest=False)
    sources, bindings, scopes = authenticate()
    env = environment()
    record = {"status": "SOURCES_FROZEN_BEFORE_NEW_CONSTANTS_OR_PERFORMANCE", "created_at_utc": stamp(),
        "scientific_label": LABEL, "post_hoc": True, "historical_blinding_restored": False,
        "research_root_read_only": str(ROOT), "output_directory": str(OUT), "source_files": sources,
        "source_to_governing_ledger_bindings": bindings, "consulted_historical_receipt_scopes": scopes,
        "code_sha256": {"run_baseline.py": args.authorized_run_sha256, "verify_baseline.py": args.authorized_verifier_sha256},
        "protocol_sha256": args.authorized_protocol_sha256, "environment": env, "freeze_argv": sys.argv,
        "stages": ["--freeze", "--analyze with separate --prelock verifier", "separate --final verifier"],
        "baseline_constants_calculated": 0, "performance_calculations": 0,
        "cross_fitting_reference_boundary": "Every spectrum is development data in four folds; only its own prediction's full test fold is excluded.",
        "scope_limit": "Targeted consulted member/ledger byte integrity; not entire historical locks, original inner selection or model retraining."}
    write("source_manifest.json", json_bytes(record))
    write("protocol_hashes.sha256", lock_bytes({"protocol.md"}))
    membership(FROZEN)
    authorized(args, manifest=False)
    authenticate()
    verify_lock("protocol_hashes.sha256", {"protocol.md"})
    print(json.dumps({"status": "PROTOCOL_AND_SOURCES_FROZEN", "source_manifest_sha256": digest(OUT / "source_manifest.json"),
                      "protocol_sha256": digest(OUT / "protocol.md"), "consulted_source_files": len(sources),
                      "new_constants_predictions_or_performance": 0}, indent=2))


def analyze(args):
    import numpy as np
    import subprocess
    membership(FROZEN)
    authorized(args)
    authenticate()
    environment()
    assignment = structural_membership()
    constant_records, constants, identity_hashes, access = [], {}, {}, []
    materialized_union, total_materializations = set(), 0
    for fold in range(1, 6):
        test_keys = {key for key, value in assignment.items() if value == fold}
        train_keys = {key for key, value in assignment.items() if value != fold}
        require(test_keys.isdisjoint(train_keys) and len(train_keys) == 4341 - FOLD_COUNTS[fold],
                "Fold-specific target exclusion failure")
        training_targets = selected_targets(train_keys)
        require(set(training_targets) == train_keys and not test_keys.intersection(training_targets),
                "Training target mask differs from development membership")
        materialized_union.update(training_targets)
        total_materializations += len(training_targets)
        for patient in PATIENTS:
            training = sorted((key for key in train_keys if key[2] == patient), key=lambda key: key[1])
            testing = sorted((key for key in test_keys if key[2] == patient), key=lambda key: key[1])
            require(training and testing and all(key[2] == patient and assignment[key] != fold for key in training),
                    "Empty/cross-patient/test-contaminated mean subset")
            y = np.array([training_targets[key] for key in training], dtype=np.float64)
            value = float(np.mean(y, dtype=np.float64))
            require(math.isfinite(value), "Nonfinite patient-fold mean")
            constants[(patient, fold)] = value
            identity_hashes[(patient, fold)] = training_hash(patient, fold, training)
            constant_records.append({"patient_id": patient, "outer_fold": fold, "mean_glucose_mmol_L": value,
                "training_spectra_count": len(training), "test_spectra_count": len(testing),
                "patient_training_identity_sha256": identity_hashes[(patient, fold)],
                "entire_test_fold_excluded": True, "other_patient_targets_used": False})
            del y
        access.append({"outer_fold": fold, "development_targets_converted": len(training_targets),
                       "excluded_test_fold_spectra": len(test_keys), "entire_test_fold_excluded": True})
        del training_targets
    require(len(constant_records) == len(constants) == 175 and len(materialized_union) == 4341
            and total_materializations == 17364, "Cross-fitting constant/access coverage differs")
    rows = []
    for key in sorted(assignment, key=lambda key: (assignment[key], key[1])):
        fold = assignment[key]
        rows.append(dict(zip(PRED_SCHEMA, (*key, fold, "PATIENT_OUTER_DEVELOPMENT_MEAN",
                                          constants[(key[2], fold)], identity_hashes[(key[2], fold)]))))
    require(len(rows) == 4341 and {id3(row) for row in rows} == set(assignment), "Baseline prediction coverage differs")
    authenticate()
    authorized(args)
    write("baseline_predictions_reference_free.csv", csv_bytes(PRED_SCHEMA, rows))
    child = [str(PYTHON), "-B", "-X", "utf8", str(OUT / "verify_baseline.py"), "--prelock",
             "--authorized-run-sha256", args.authorized_run_sha256,
             "--authorized-verifier-sha256", args.authorized_verifier_sha256,
             "--authorized-protocol-sha256", args.authorized_protocol_sha256,
             "--authorized-manifest-sha256", args.authorized_manifest_sha256]
    completed = subprocess.run(child, cwd=str(OUT), capture_output=True, text=True, encoding="utf-8", check=False)
    require(completed.returncode == 0 and not completed.stderr.strip(),
            "Independent pre-lock verification failed: " + completed.stdout + completed.stderr)
    prelock = json.loads(completed.stdout)
    require(prelock["status"] == "PRELOCK_PASS" and prelock["constants_verified"] == 175
            and prelock["predictions_verified"] == 4341 and prelock["accuracy_calculations"] == 0
            and prelock["original_patient_performance_records_parsed"] == 0
            and prelock["prediction_sha256"] == digest(OUT / "baseline_predictions_reference_free.csv"),
            "Independent pre-lock evidence incomplete")
    authenticate()
    authorized(args)
    membership(PRED_MEMBERS)
    write("baseline_prediction_lock.sha256", lock_bytes(PRED_MEMBERS))
    verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    lock_verified_at = stamp()
    # All consolidated predictions are now sealed; the evaluation join and first residuals follow.
    references = selected_targets(set(assignment), evaluation=True)
    locked_rows = list(csv.DictReader(io.StringIO((OUT / "baseline_predictions_reference_free.csv").read_text("utf-8"), newline="")))
    baseline = {id3(row): float(row["prediction_glucose_mmol_L"]) for row in locked_rows}
    require(len(locked_rows) == len(baseline) == 4341 and set(baseline) == set(references), "Locked reference join differs")
    original = {}
    for fold in range(1, 6):
        rel = B + f"runtime/outer_fold_{fold:02d}/outer_predictions_unreferenced.csv"
        old_rows = list(csv.DictReader(io.StringIO(original_bytes(rel).decode("utf-8"), newline="")))
        for row in old_rows:
            key = id3(row)
            require(key not in original and assignment[key] == fold and integer(row["outer_fold"]) == fold,
                    "Original evaluation prediction identity conflict")
            original[key] = float(row["prediction_glucose_mmol_L"])
    require(set(original) == set(assignment), "Original evaluation coverage differs")
    old_rows = list(csv.DictReader(io.StringIO(original_bytes(RESULTS + "phase_b_patient_metrics.csv").decode("utf-8"), newline="")))
    stored = {integer(row["patient_id"]): row for row in old_rows}
    require(len(old_rows) == len(stored) == 35 and set(stored) == set(PATIENTS), "Original patient metric cohort differs")
    metrics, reproduced = [], []
    maxima = {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0}
    for patient in PATIENTS:
        # Pool this patient's five outer-fold predictions before either metric is calculated.
        keys = sorted((key for key in assignment if key[2] == patient), key=lambda key: key[1])
        ref = np.array([references[key] for key in keys], dtype=np.float64)
        pred = np.array([baseline[key] for key in keys], dtype=np.float64)
        old = np.array([original[key] for key in keys], dtype=np.float64)
        require(np.isfinite(ref).all() and np.isfinite(pred).all() and np.isfinite(old).all(), "Nonfinite evaluation value")
        error = pred - ref
        mae, mse = float(np.mean(np.abs(error))), float(np.mean(error * error))
        metrics.append(dict(zip(PATIENT_SCHEMA, (patient, len(keys), mae, mse))))
        original_error = old - ref
        original_mae, original_mse = float(np.mean(np.abs(original_error))), float(np.mean(original_error * original_error))
        reproduced.append((original_mae, original_mse))
        require(integer(stored[patient]["n_spectra"]) == len(keys), "Original patient sample count differs")
        for field, value in (("mae_mmol_L", original_mae), ("mse_mmol2_L2", original_mse)):
            delta = abs(value - float(stored[patient][field]))
            require(delta <= ATOL, "Original patient metric reproduction failed")
            maxima[field] = max(maxima[field], delta)
    pb_mae = float(np.mean([row["mae_mmol_L"] for row in metrics], dtype=np.float64))
    pb_rmse = math.sqrt(float(np.mean([row["mse_mmol2_L2"] for row in metrics], dtype=np.float64)))
    original_mae_check = float(np.mean([item[0] for item in reproduced], dtype=np.float64))
    original_rmse_check = math.sqrt(float(np.mean([item[1] for item in reproduced], dtype=np.float64)))
    headline = selected_json(original_bytes(RESULTS + "phase_b_final_metrics_and_validation_optimism_gap.json"),
                             {"scientific_label", "n_patients", "n_spectra", "phase_b"})
    require(headline["scientific_label"] == LABEL and headline["n_patients"] == 35 and headline["n_spectra"] == 4341,
            "Original headline label/cohort differs")
    old_mae = headline["phase_b"]["pb_mae"]["point_estimate_mmol_L"]
    old_rmse = headline["phase_b"]["pb_rmse"]["point_estimate_mmol_L"]
    require(abs(old_mae - 2.322708839210933) <= ATOL and abs(old_rmse - 3.0410882870698015) <= ATOL
            and abs(original_mae_check - old_mae) <= ATOL and abs(original_rmse_check - old_rmse) <= ATOL,
            "Original headline reproduction/authorization check failed")
    comparison = {"status": "PRIMARY_CHECKS_PASS", "scientific_label": LABEL, "post_hoc": True,
        "completion_authorities": ["independent_verification.json", "results_lock.sha256"],
        "baseline": {"pb_mae_mmol_L": pb_mae, "pb_rmse_mmol_L": pb_rmse},
        "original_phase_b_stored": {"pb_mae_mmol_L": old_mae, "pb_rmse_mmol_L": old_rmse},
        "descriptive_phase_b_minus_baseline": {"pb_mae_mmol_L": old_mae - pb_mae, "pb_rmse_mmol_L": old_rmse - pb_rmse},
        "difference_direction": "Positive means higher original Phase B error.", "unit": "mmol/L",
        "coverage": {"patients": 35, "patient_ids": list(PATIENTS), "spectra": 4341, "outer_folds": 5,
                     "patient_fold_constants": 175, "test_spectra_per_fold": FOLD_COUNTS},
        "patient_fold_constants": constant_records,
        "reference_access": {"mode": "CROSS_FITTING", "per_fold_training_target_access": access,
            "primary_training_numeric_materializations": total_materializations,
            "unique_reference_identities_materialized_before_lock": len(materialized_union),
            "training_reuse_per_spectrum": 4, "own_test_fold_excluded_for_every_prediction": True,
            "all_evaluation_glucose_globally_unseen_before_lock": False, "historical_blinding_restored": False,
            "evaluation_reference_joins_after_lock": 4341},
        "prelock_independent_verification": prelock, "prelock_verifier_argv": child,
        "prelock_stdout_sha256": hashlib.sha256(completed.stdout.encode("utf-8")).hexdigest(),
        "prediction_lock_verified_before_first_evaluation_residual_at_utc": lock_verified_at,
        "original_evaluation_code_check": {"status": "PASS", "patient_records": 35,
            "patient_maximum_absolute_differences": maxima, "reproduced_pb_mae_mmol_L": original_mae_check,
            "reproduced_pb_rmse_mmol_L": original_rmse_check, "rtol": 0, "atol": ATOL,
            "original_confidence_intervals_recalculated": False, "frozen_a_minus_b_gap_recalculated": False},
        "operation_counters": {"new_baseline_constants": 175, "new_baseline_prediction_rows": 4341,
            "new_patient_mae_mse_rows": 35, "new_headline_endpoints": 2, "descriptive_differences": 2,
            "original_patient_mae_mse_rows_reproduced_for_checks": 35, "original_headline_endpoints_reproduced_for_checks": 2,
            "original_models_fitted_or_refitted": 0, "original_preprocessing_or_model_selection": 0,
            "original_prediction_or_evaluation_scripts_executed": 0, "raman_intensity_access": 0,
            "new_confidence_intervals_or_bootstrap": 0, "original_confidence_intervals_recalculated": 0,
            "p_values": 0, "correlations_or_r_squared": 0, "bias_or_pooled_metrics": 0, "patient_win_counts": 0,
            "clinical_metrics": 0, "additional_baselines_or_permutations": 0, "frozen_a_b_gap_recalculated": 0,
            "leakage_explained_percentages_or_decomposition": 0, "cross_phase_comparisons": 0},
        "environment": environment(), "source_manifest_sha256": args.authorized_manifest_sha256,
        "prediction_lock_sha256": digest(OUT / "baseline_prediction_lock.sha256"),
        "execution_binding": {"argv": sys.argv, "run_source_sha256": args.authorized_run_sha256}}
    authenticate()
    authorized(args)
    verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    write("baseline_patient_metrics.csv", csv_bytes(PATIENT_SCHEMA, metrics))
    write("baseline_comparison.json", json_bytes(comparison))
    membership(PRIMARY_MEMBERS)
    print(json.dumps({"status": comparison["status"], "baseline": comparison["baseline"],
                     "original_phase_b_stored": comparison["original_phase_b_stored"],
                     "descriptive_phase_b_minus_baseline": comparison["descriptive_phase_b_minus_baseline"],
                     "prelock_independent_check": prelock["status"], "original_evaluation_code_check": comparison["original_evaluation_code_check"],
                     "prediction_lock_sha256": comparison["prediction_lock_sha256"]}, indent=2))


def main():
    parser = arguments("Post-hoc Phase B explicit-patient training-mean comparator")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--freeze", action="store_true")
    stages.add_argument("--analyze", action="store_true")
    args = parser.parse_args()
    if not args.freeze and not args.analyze:
        print("INERT: --freeze or --analyze required")
        return
    require(Path(__file__).resolve() == OUT / "run_baseline.py" and sys.dont_write_bytecode, "Executing path/bytecode policy differs")
    for name in FILES:
        require(len(str(OUT / name).encode("utf-16-le")) // 2 < 260, "Windows output path too long")
    freeze(args) if args.freeze else analyze(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        failure(exc)
        raise
