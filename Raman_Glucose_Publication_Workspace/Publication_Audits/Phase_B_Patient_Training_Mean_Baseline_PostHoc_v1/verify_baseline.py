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

def independent_subsets():
    import pandas as pd
    def rows(relative, fields):
        return pd.read_csv(io.BytesIO(original_bytes(relative)), usecols=list(fields),
                           dtype=str, keep_default_na=False).to_dict("records")
    split_rows = rows(SPLIT, SPLIT_COLS)
    metadata_rows = rows(METADATA, ID3)
    require(len(split_rows) == len(metadata_rows) == 4341, "Independent split/metadata counts differ")
    assignments, persons = {}, {patient: [] for patient in PATIENTS}
    for row in split_rows:
        key, fold = id3(row), integer(row["outer_test_fold"])
        require(key not in assignments and key[2] in persons and fold in FOLD_COUNTS, "Independent split identity invalid")
        assignments[key] = fold
        persons[key[2]].append(key)
    meta = [id3(row) for row in metadata_rows]
    require(len(set(meta)) == 4341 and set(meta) == set(assignments)
            and len({key[0] for key in assignments}) == 4341
            and {key[1] for key in assignments} == set(range(4341))
            and {key[2] for key in assignments} == set(PATIENTS), "Independent metadata/split reconciliation differs")
    pairs, original_seen = {}, set()
    for fold in range(1, 6):
        expected_test = {key for key, value in assignments.items() if value == fold}
        expected_training = {key for key in assignments if assignments[key] != fold}
        require(len(expected_test) == FOLD_COUNTS[fold] and len(expected_training) == 4341 - FOLD_COUNTS[fold]
                and expected_test.isdisjoint(expected_training)
                and {key[2] for key in expected_test} == set(PATIENTS)
                and {key[2] for key in expected_training} == set(PATIENTS), "Independent fold coverage differs")
        old_rows = rows(B + f"runtime/outer_fold_{fold:02d}/outer_predictions_unreferenced.csv", ORIGINAL_ID_COLS)
        old_keys = [id3(row) for row in old_rows]
        require(len(old_keys) == len(set(old_keys)) == FOLD_COUNTS[fold]
                and set(old_keys) == expected_test and not original_seen.intersection(old_keys)
                and all(integer(row["outer_fold"]) == fold for row in old_rows), "Independent original prediction identities differ")
        original_seen.update(old_keys)
        for patient, person_keys in persons.items():
            training = sorted((key for key in person_keys if assignments[key] != fold), key=lambda key: key[1])
            testing = sorted((key for key in person_keys if assignments[key] == fold), key=lambda key: key[1])
            require(training and testing and set(training).isdisjoint(testing)
                    and set(training).issubset(expected_training)
                    and all(key[2] == patient and assignments[key] != fold for key in training), "Independent patient-fold mask invalid")
            pairs[(patient, fold)] = (training, testing)
    require(len(pairs) == 175 and original_seen == set(assignments), "Independent complete subset coverage differs")
    return assignments, pairs


def baseline_rows(assignments):
    raw = (OUT / "baseline_predictions_reference_free.csv").read_bytes()
    canonical(raw)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
    require(tuple(reader.fieldnames or ()) == PRED_SCHEMA, "Independent exact baseline schema differs")
    rows = list(reader)
    indexed = {id3(row): row for row in rows}
    require(len(rows) == len(indexed) == 4341 and set(indexed) == set(assignments), "Independent baseline identity coverage differs")
    order = [(integer(row["outer_fold"]), integer(row["source_row"])) for row in rows]
    require(order == sorted(order), "Baseline serialization order differs")
    for key, row in indexed.items():
        require(integer(row["outer_fold"]) == assignments[key]
                and row["comparator_id"] == "PATIENT_OUTER_DEVELOPMENT_MEAN"
                and math.isfinite(float(row["prediction_glucose_mmol_L"])), "Independent prediction token/fold invalid")
    return indexed


def prelock(args):
    import numpy as np
    from sklearn.dummy import DummyRegressor
    membership(PRED_MEMBERS)
    authorized(args)
    authenticate()
    environment()
    require(not (OUT / "baseline_prediction_lock.sha256").exists(), "Pre-lock verifier must precede new lock")
    assignments, pairs = independent_subsets()
    predictions = baseline_rows(assignments)
    checks, accesses, union = [], [], set()
    total = 0
    for fold in range(1, 6):
        mask = {key for key in assignments if assignments[key] != fold}
        excluded = {key for key in assignments if assignments[key] == fold}
        require(mask.isdisjoint(excluded) and mask | excluded == set(assignments), "Independent full test-fold exclusion failed")
        targets = selected_targets(mask)
        require(set(targets) == mask and not excluded.intersection(targets), "Independent target mask mismatch")
        total += len(targets)
        union.update(targets)
        for patient in PATIENTS:
            training, testing = pairs[(patient, fold)]
            y = np.asarray([targets[key] for key in training], dtype=np.float64)
            require(np.isfinite(y).all(), "Independent training targets nonfinite")
            dummy = DummyRegressor(strategy="mean")
            dummy.fit(np.zeros((len(y), 1), dtype=np.float64), y)
            require(dummy.constant_.shape == (1, 1), "Unexpected independent Dummy shape")
            constant = float(dummy.constant_[0, 0])
            signature = training_hash(patient, fold, training)
            maximum = 0.0
            for key in testing:
                difference = abs(float(predictions[key]["prediction_glucose_mmol_L"]) - constant)
                require(difference <= ATOL and predictions[key]["patient_training_identity_sha256"] == signature,
                        "Independent constant/prediction/training-binding disagreement")
                maximum = max(maximum, difference)
            checks.append({"patient_id": patient, "outer_fold": fold, "dummy_constant_mmol_L": constant,
                           "training_spectra_count": len(training), "test_spectra_count": len(testing),
                           "patient_training_identity_sha256": signature,
                           "maximum_prediction_absolute_difference_mmol_L": maximum,
                           "entire_test_fold_excluded": True, "other_patient_targets_used": False, "status": "PASS"})
            del dummy, y
        accesses.append({"outer_fold": fold, "training_targets_materialized": len(targets), "excluded_test_targets": len(excluded)})
        del targets
    require(len(checks) == 175 and total == 17364 and len(union) == 4341, "Independent cross-fitting coverage differs")
    authenticate()
    authorized(args)
    membership(PRED_MEMBERS)
    result = {"status": "PRELOCK_PASS", "created_at_utc": stamp(), "scientific_label": LABEL,
        "constants_verified": 175, "predictions_verified": 4341, "patients": 35, "outer_folds": 5,
        "rtol": 0, "atol": ATOL, "patient_fold_checks": checks, "per_fold_target_access": accesses,
        "numeric_training_materializations": total, "unique_reference_identities_materialized": len(union),
        "training_reuse_per_spectrum": 4, "all_evaluation_glucose_globally_unseen_before_lock": False,
        "own_test_fold_targets_used_for_any_prediction": False, "historical_blinding_restored": False,
        "accuracy_calculations": 0, "original_patient_performance_records_parsed": 0,
        "placeholder_dummy_constant_fits": 175, "original_models_fitted": 0, "preprocessing_or_model_selection": 0,
        "prediction_sha256": digest(OUT / "baseline_predictions_reference_free.csv"),
        "source_verifier_sha256": args.authorized_verifier_sha256,
        "execution_binding": {"argv": sys.argv, "run_source_sha256": args.authorized_run_sha256},
        "environment": environment()}
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))


def final_verify(args):
    membership(PRIMARY_MEMBERS)
    authorized(args)
    sources, bindings, scopes = authenticate()
    environment()
    verify_lock("baseline_prediction_lock.sha256", PRED_MEMBERS)
    initial_hashes = {name: digest(OUT / name) for name in PRIMARY_MEMBERS}
    assignments, pairs = independent_subsets()
    predictions = baseline_rows(assignments)
    references = selected_targets(set(assignments), evaluation=True)
    comparison = json.loads((OUT / "baseline_comparison.json").read_bytes())
    require(comparison["status"] == "PRIMARY_CHECKS_PASS" and comparison["scientific_label"] == LABEL, "Primary status/label differs")
    evidence = comparison["prelock_independent_verification"]
    require(evidence["status"] == "PRELOCK_PASS" and evidence["source_verifier_sha256"] == args.authorized_verifier_sha256
            and evidence["prediction_sha256"] == digest(OUT / "baseline_predictions_reference_free.csv")
            and evidence["constants_verified"] == 175 and evidence["predictions_verified"] == 4341
            and evidence["accuracy_calculations"] == 0 and evidence["original_patient_performance_records_parsed"] == 0
            and evidence["numeric_training_materializations"] == 17364
            and evidence["unique_reference_identities_materialized"] == 4341
            and evidence["all_evaluation_glucose_globally_unseen_before_lock"] is False,
            "Recorded pre-lock verification/reference access differs")
    primary_constants = {(row["patient_id"], row["outer_fold"]): row for row in comparison["patient_fold_constants"]}
    checked_constants = {(row["patient_id"], row["outer_fold"]): row for row in evidence["patient_fold_checks"]}
    require(len(comparison["patient_fold_constants"]) == len(evidence["patient_fold_checks"]) == 175
            and set(primary_constants) == set(checked_constants) == set(pairs), "Constant record coverage differs")
    for pair, (training, testing) in pairs.items():
        patient, fold = pair
        primary, independent = primary_constants[pair], checked_constants[pair]
        signature = training_hash(patient, fold, training)
        require(independent["status"] == "PASS" and independent["entire_test_fold_excluded"]
                and independent["maximum_prediction_absolute_difference_mmol_L"] <= ATOL
                and primary["training_spectra_count"] == independent["training_spectra_count"] == len(training)
                and primary["test_spectra_count"] == independent["test_spectra_count"] == len(testing)
                and primary["patient_training_identity_sha256"] == independent["patient_training_identity_sha256"] == signature
                and abs(primary["mean_glucose_mmol_L"] - independent["dummy_constant_mmol_L"]) <= ATOL,
                "Recorded independent constant/membership binding differs")
        require(all(abs(float(predictions[key]["prediction_glucose_mmol_L"]) - independent["dummy_constant_mmol_L"]) <= ATOL
                    for key in testing), "Locked predictions differ from independently checked constant")
    baseline_rows_file = list(csv.DictReader(io.StringIO((OUT / "baseline_patient_metrics.csv").read_text("utf-8"), newline="")))
    require(len(baseline_rows_file) == 35 and tuple(baseline_rows_file[0]) == PATIENT_SCHEMA, "Baseline patient schema/count differs")
    primary_metrics = {integer(row["patient_id"]): row for row in baseline_rows_file}
    original_rows_file = list(csv.DictReader(io.StringIO(original_bytes(RESULTS + "phase_b_patient_metrics.csv").decode("utf-8"), newline="")))
    stored_metrics = {integer(row["patient_id"]): row for row in original_rows_file}
    require(len(original_rows_file) == 35 and set(primary_metrics) == set(stored_metrics) == set(PATIENTS), "Patient metric IDs differ")
    original_predictions = {}
    for fold in range(1, 6):
        rel = B + f"runtime/outer_fold_{fold:02d}/outer_predictions_unreferenced.csv"
        old_rows = list(csv.DictReader(io.StringIO(original_bytes(rel).decode("utf-8"), newline="")))
        require(len(old_rows) == FOLD_COUNTS[fold], "Original evaluation fold count differs")
        for row in old_rows:
            key = id3(row)
            require(key not in original_predictions and assignments[key] == fold and integer(row["outer_fold"]) == fold,
                    "Original evaluation identity/fold differs")
            value = float(row["prediction_glucose_mmol_L"])
            require(math.isfinite(value), "Original prediction is nonfinite")
            original_predictions[key] = value
    require(set(original_predictions) == set(assignments), "Original consolidated evaluation coverage differs")
    bmaes, bmses, omaes, omses = [], [], [], []
    maximum_baseline, maximum_original = {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0}, {"mae_mmol_L": 0.0, "mse_mmol2_L2": 0.0}
    checks = []
    for patient in PATIENTS:
        keys = sorted((key for key in assignments if key[2] == patient), key=lambda key: key[1])
        errors = [float(predictions[key]["prediction_glucose_mmol_L"]) - references[key] for key in keys]
        original_errors = [original_predictions[key] - references[key] for key in keys]
        require(all(math.isfinite(e) for e in errors + original_errors), "Independent error nonfinite")
        count = len(keys)
        mae, mse = math.fsum(abs(e) for e in errors) / count, math.fsum(e * e for e in errors) / count
        omae, omse = math.fsum(abs(e) for e in original_errors) / count, math.fsum(e * e for e in original_errors) / count
        bmaes.append(mae); bmses.append(mse); omaes.append(omae); omses.append(omse)
        require(integer(primary_metrics[patient]["n_spectra"]) == count
                and integer(stored_metrics[patient]["n_spectra"]) == count, "Independent patient sample count differs")
        for field, value, old_value in (("mae_mmol_L", mae, omae), ("mse_mmol2_L2", mse, omse)):
            delta = abs(value - float(primary_metrics[patient][field]))
            old_delta = abs(old_value - float(stored_metrics[patient][field]))
            require(delta <= ATOL and old_delta <= ATOL, "Independent patient arithmetic/original reproduction failed")
            maximum_baseline[field] = max(maximum_baseline[field], delta)
            maximum_original[field] = max(maximum_original[field], old_delta)
        checks.append({"patient_id": patient, "n_spectra": count, "baseline_mae_mse_check": "PASS",
                       "original_mae_mse_reproduction_check": "PASS"})
    bmae, brmse = math.fsum(bmaes) / 35, math.sqrt(math.fsum(bmses) / 35)
    omae, ormse = math.fsum(omaes) / 35, math.sqrt(math.fsum(omses) / 35)
    original_headline = selected_json(original_bytes(RESULTS + "phase_b_final_metrics_and_validation_optimism_gap.json"),
                                      {"scientific_label", "n_patients", "n_spectra", "phase_b"})
    require(original_headline["scientific_label"] == LABEL and original_headline["n_patients"] == 35
            and original_headline["n_spectra"] == 4341, "Independent original headline label/cohort differs")
    stored_mae = original_headline["phase_b"]["pb_mae"]["point_estimate_mmol_L"]
    stored_rmse = original_headline["phase_b"]["pb_rmse"]["point_estimate_mmol_L"]
    require(abs(stored_mae - 2.322708839210933) <= ATOL and abs(stored_rmse - 3.0410882870698015) <= ATOL
            and abs(omae - stored_mae) <= ATOL and abs(ormse - stored_rmse) <= ATOL,
            "Independent original headline reproduction failed")
    for field, new_value, old_value in (("pb_mae_mmol_L", bmae, stored_mae), ("pb_rmse_mmol_L", brmse, stored_rmse)):
        require(abs(comparison["baseline"][field] - new_value) <= ATOL
                and comparison["original_phase_b_stored"][field] == old_value
                and abs(comparison["descriptive_phase_b_minus_baseline"][field] - (old_value - new_value)) <= ATOL,
                "Independent headline/descriptive comparison failed")
    authenticate()
    authorized(args)
    require(all(digest(OUT / name) == expected for name, expected in initial_hashes.items()), "Payload changed during verification")
    verification = {"status": "COMPLETE_AND_LOCKED", "scientific_label": LABEL, "post_hoc": True,
        "completed_at_utc": stamp(), "independent_prelock_verification": evidence,
        "independent_final_method": "Separate process; Python scalar errors and math.fsum, no primary scientific helpers imported.",
        "rtol": 0, "atol": ATOL, "per_patient_checks": checks,
        "baseline_patient_maximum_absolute_differences": maximum_baseline,
        "original_patient_reproduction_maximum_absolute_differences": maximum_original,
        "independent_baseline_headlines": {"pb_mae_mmol_L": bmae, "pb_rmse_mmol_L": brmse},
        "original_headline_reproductions": {"pb_mae_mmol_L": omae, "pb_rmse_mmol_L": ormse},
        "authenticated_consulted_source_files": len(sources), "consulted_source_hashes_unchanged": True,
        "historical_receipt_scope": scopes, "entire_historical_lock_sets_verified": False,
        "original_research_files_modified": 0, "existing_publication_files_modified": 0,
        "cross_fitting_disclosure": comparison["reference_access"],
        "operation_counters": {"authorized_placeholder_dummy_fits_before_lock": 175, "additional_dummy_fits_in_final_check": 0,
            "baseline_patient_mae_mse_verifications": 35, "original_patient_mae_mse_reproductions": 35,
            "original_headline_endpoint_reproductions": 2, "original_ci_or_bootstrap_recalculated": 0,
            "original_experiment_or_evaluation_scripts_executed": 0, "original_models_fitted": 0,
            "new_bias_or_pooled_or_clinical_metrics": 0, "patient_win_counts": 0,
            "significance_tests_or_correlations_or_r_squared": 0, "frozen_a_b_gap_or_decomposition_calculated": 0,
            "cross_phase_comparisons": 0},
        "source_manifest_sha256": args.authorized_manifest_sha256,
        "local_payload_sha256_before_final_verification": initial_hashes,
        "execution_binding": {"argv": sys.argv, "source_sha256": args.authorized_verifier_sha256},
        "environment": environment(),
        "integrity_limits": ["Consulted source/ledger member byte authentication is not verification of every historical receipt member.",
            "The calculation is cross-fitting and post-hoc; the prediction lock does not certify globally unseen glucose or restored historical blinding.",
            "The explicit-ID comparator neither learns nor tests patient recognition and supplies no causal decomposition.",
            "Original fitting/selection and original uncertainty intervals were not rerun; this is not a new scientific validation of those pipelines.",
            "Completion also requires the valid final eleven-member results lock and exact twelve-file directory membership."]}
    report = "# Phase B Patient-Training-Mean Baseline Post-Hoc Verification\n\n"
    report += "Status: COMPLETE_AND_LOCKED, conditional on the valid final results lock.\n\n" + LABEL + "\n\n"
    report += ("This comparator was authorized after original Phase B outcomes were known. It is descriptive and post-hoc, not preregistered. "
               "It uses explicit patient IDs to retrieve training means, does not learn/test patient recognition, and is not the original global Dummy-mean candidate.\n\n")
    report += "## Full-precision results (mmol/L)\n\n| Endpoint | Patient-training-mean baseline | Original Phase B (stored) | Phase B minus baseline |\n|---|---:|---:|---:|\n"
    for field, label in (("pb_mae_mmol_L", "PB-MAE"), ("pb_rmse_mmol_L", "PB-RMSE")):
        report += "| " + label + " | " + repr(comparison["baseline"][field]) + " | " + repr(comparison["original_phase_b_stored"][field]) + " | " + repr(comparison["descriptive_phase_b_minus_baseline"][field]) + " |\n"
    report += ("\nPositive differences mean higher original Phase B error. No uncertainty interval or significance test is supplied.\n\n"
        "## Coverage and arithmetic checks\n\n"
        "- Exactly 175 patient-fold constants, 4,341 unique out-of-fold predictions, all 35 patients including 18 and 29, and five original folds.\n"
        "- Fold 1: 3,472 development and 869 test spectra; folds 2-5: 3,473 development and 868 test spectra each.\n"
        "- Every patient has nonempty development and test subsets in each fold; no development/test spectrum identity overlap.\n"
        "- Before the new lock, a separate process independently reconstructed all masks, fitted 175 mean-only Dummy constants on zero placeholders, and verified all serialized predictions and training-identity bindings.\n"
        "- Original prediction files were parsed only for identity fields before locking. No pre-lock accuracy/residual calculation or original patient-performance parsing occurred.\n"
        "- Patient metrics pool each patient's five-fold out-of-fold predictions before MAE/MSE; PB-RMSE is sqrt(mean(patient MSE)), not mean patient RMSE or equal-weight fold metrics.\n"
        "- Separate Python/math.fsum patient/headline arithmetic and both descriptive differences passed rtol=0, atol=1e-12.\n"
        "- Post-lock original patient MAE/MSE and two original headline point estimates were reproduced solely as evaluation-code checks. Original CIs, bootstrap and the frozen A-B gap were not recalculated.\n\n"
        "## Honest reference-access boundary\n\n"
        "This is cross-fitting, not a single sealed temporal holdout. Each spectrum's reference legitimately enters development in four folds. "
        "The primary calculation converted 17,364 training target occurrences spanning all 4,341 unique spectrum identities before the consolidated lock; "
        "the independent pre-lock verifier did likewise. Each prediction nevertheless excludes every target in its own test fold and uses only its patient's remaining spectra. "
        "No global unseen-evaluation-glucose or restored-historical-blinding claim is made. The lock prevents later prediction changes, not prior outcome knowledge.\n\n"
        "## Provenance, preservation and limits\n\n"
        "The comparison-audit FILE_COMPARISON.json matches its user pin and audit receipt; its identical-files entry binds the self-excluded package receipt. "
        "That authenticated package receipt binds SOURCE_MANIFEST.csv, whose specified records bind the Phase B authorities and all five fold receipts. "
        "Each fold receipt additionally agrees with the original final-evaluation audit. Consulted prediction/checkpoint/run-manifest members match their receipt entries, and all checkpoints are COMPLETE_AND_LOCKED. "
        "Only consulted historical members were verified, not every member of any historical fold lock. Exact source-to-ledger locators, scope lists and hashes are in source_manifest.json.\n\n"
        "All consulted sources and new code/protocol bindings were rechecked unchanged at stage boundaries and completion. The original research, manuscripts, completed baseline/publication packages and prior audit files were not modified. "
        "No older-workspace file was accessed. New text uses exclusive binary-safe UTF-8 without BOM, LF-only and terminal LF; the final lock covers all eleven other files and excludes itself.\n\n"
        "The comparison tests a simple patient-level training-mean rule under this existing design. It does not establish patient recognition by the original model, identity causation of the optimism gap, glucose-specific tracking, clinical utility or unseen-patient performance. "
        "No patient-win count, explained-leakage percentage, baseline decomposition or cross-phase comparison was calculated. "
        "Hash checks certify consulted bytes and bindings, not correctness of unrerun historical model internals or biological interpretation.\n\n"
        "Unresolved computational verification issues: none. Post-hoc/descriptive and cross-fitting limitations remain.\n")
    write("independent_verification.json", json_bytes(verification))
    write("verification_report.md", report.encode("utf-8"))
    authenticate()
    authorized(args)
    require(all(digest(OUT / name) == expected for name, expected in initial_hashes.items()), "Pre-publication payload changed")
    membership(FILES - {"results_lock.sha256"})
    write("results_lock.sha256", lock_bytes(FILES - {"results_lock.sha256"}))
    verify_lock("results_lock.sha256", FILES - {"results_lock.sha256"})
    membership(FILES)
    for name in FILES:
        canonical((OUT / name).read_bytes())
    print(json.dumps({"status": "COMPLETE_AND_LOCKED", "baseline": comparison["baseline"],
        "original_phase_b_stored": comparison["original_phase_b_stored"],
        "descriptive_phase_b_minus_baseline": comparison["descriptive_phase_b_minus_baseline"],
        "consulted_source_files": len(sources), "independent_prelock_and_final_verification": "PASS",
        "original_result_reproduction_checks": "PASS", "files": [
            {"path": str(OUT / name), "bytes": (OUT / name).stat().st_size, "sha256": digest(OUT / name)}
            for name in sorted(FILES)]}, indent=2, sort_keys=True))


def main():
    parser = arguments("Independent Phase B patient-training-mean baseline checks")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--prelock", action="store_true")
    stages.add_argument("--final", action="store_true")
    args = parser.parse_args()
    if not args.prelock and not args.final:
        print("INERT: --prelock or --final required")
        return
    require(Path(__file__).resolve() == OUT / "verify_baseline.py" and sys.dont_write_bytecode, "Executing verifier path/bytecode differs")
    prelock(args) if args.prelock else final_verify(args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        failure(exc)
        raise
