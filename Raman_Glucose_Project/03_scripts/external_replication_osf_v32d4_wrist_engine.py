"""Frozen OSF V32D4 wrist protocol execution engine (source audit required).

No stage runs on import or without an explicit positional stage argument.
Stages: prepare, splits, fit_predict, evaluate. Invoke each only with separate
user authorization. No publication-unit conversion or cross-project access.

Encoding contract: JSON sorted keys, UTF-8, two-space indent, finite numbers;
CSV explicit schemas, LF, bool lowercase, float64 .17g, integer base ten;
JSONL canonical compact JSON, one record per LF. All outputs end with LF.
State hashes: SHA-256 of tagged, length-prefixed recursive encoding. Arrays
are finite little-endian float64, C order, with explicit shape; integers retain
integer type. Estimator state includes every instance attribute and parameters.
Hash scopes are deliberately distinct from scientific coefficient analysis.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import struct
import sys
import tempfile
import warnings
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal


ROOT = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
SOURCE = ROOT / "03_scripts/external_replication_osf_v32d4_wrist_engine.py"
OUT = ROOT / "08_external_replication/OSF_V32D4_wrist_replication_v1"
PYTHON = r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe"
PINS = {
    "02_audit/external_replication_osf_v32d4_wrist_protocol.md":
        "9fa9bd5b3121c99371a0a029fbbf70b945d2372c0ef422249c82df437dd936ef",
    "02_audit/external_replication_osf_v32d4_wrist_protocol_part_b.md":
        "a69947190b374164696468cbb349b2359bc15c0ceaf44b1cf9881c35ef51a42c",
    "08_external_replication/v32d4-osfstorage-archive.zip":
        "86489c192f4df44171b61c2a94a973da5396e83d0656204a0f43688b1c954535",
}
ZIP = ROOT / "08_external_replication/v32d4-osfstorage-archive.zip"
VERSIONS = {"numpy": "2.2.6", "pandas": "2.3.3", "scipy": "1.15.3",
            "scikit-learn": "1.7.2", "openpyxl": "3.1.5", "threadpoolctl": "3.6.0"}
RAW = "Raw Raman spectra/Raman spectra of Volunteers (Folders)/"
BOOK = "Volunteers_information.xlsx"
MAIN = tuple(p for p in range(1, 47) if p != 17)
CONFLICT = (2, 8, 10, 11, 15, 34, 41, 42)
MASTER = 20260908
SL_LABEL = ("Intentional participant-stratified spectrum-level same-participant "
            "leakage stress test. Not a valid estimate of unseen-participant generalization.")
CI_LABEL = ("These are conditional participant-bootstrap uncertainty intervals based on "
            "the frozen repeated-CV predictions. They do not capture the full variability "
            "from training, tuning, or recruitment of a new cohort, and nominal population "
            "coverage is not established.")
RESTRICTIONS = ["No Phase C replication claim.", "No longitudinal or repeated-day validation claim.",
                "No claim of within-person glucose tracking.",
                "No claim that participant identity effects have been isolated from session effects.",
                "No interpretation of spectrum-level performance as evidence of unseen-participant clinical validity.",
                "Evaluation-regime contrasts are not causal estimates of patient overlap alone.",
                "Cross-participant source ownership conflicts remain unresolved."]
STAGES = {
    "prepare": ("authority_manifest.json", "environment_manifest.json", "source_inventory.csv",
                "participant_manifest.csv", "duplicate_manifest.csv", "retained_spectra_manifest.csv",
                "raman_axis.csv", "candidate_registry.json", "preflight.json"),
    "splits": ("outer_split_manifest.csv", "training_budget_manifest.csv", "inner_split_manifest.csv",
               "split_audit.json"),
    "fit_predict": ("inner_selection_scores.csv", "selected_candidates.csv", "fit_audit.jsonl",
                    "outer_predictions_reference_free.csv", "execution_audit.json"),
    "evaluate": ("patient_metrics.csv", "headline_metrics.json", "bootstrap_draws.csv",
                 "bootstrap_results.csv", "replication_report.md", "evaluation_audit.json"),
}
LOCKS = dict(zip(STAGES, ("preparation_lock.sha256", "split_lock.sha256",
                         "prediction_lock.sha256", "results_lock.sha256")))
KEY = ("cohort", "budget", "regime", "repetition", "outer_fold")
SCHEMA = {
    "source_inventory.csv": ("member_path", "bytes", "sha256", "role", "spectrum_id"),
    "participant_manifest.csv": ("participant_id", "original_id", "canonical_id", "alias_rule",
                                 "acquisition_date", "main", "provenance_exclusion", "exclusion_reason"),
    "duplicate_manifest.csv": ("group_id", "spectrum_id", "participant_id", "site", "acquisition",
                               "source_sha256", "status", "representative_id"),
    "retained_spectra_manifest.csv": ("spectrum_id", "participant_id", "site", "acquisition",
                                      "source_sha256", "numeric_sha256", "main", "provenance_exclusion"),
    "raman_axis.csv": ("raw_position", "raman_shift_cm_inverse", "retained"),
    "outer_split_manifest.csv": ("cohort", "regime", "repetition", "outer_fold", "spectrum_id",
                                  "participant_id", "role", "rng_key"),
    "training_budget_manifest.csv": KEY + ("spectrum_id", "participant_id", "role", "rng_key"),
    "inner_split_manifest.csv": KEY + ("inner_fold", "spectrum_id", "participant_id", "role", "rng_key"),
    "inner_selection_scores.csv": KEY + ("candidate_id", "inner_pb_mae_mg_dL", "selected"),
    "selected_candidates.csv": KEY + ("candidate_id", "training_spectra", "training_participants",
                                       "test_spectra", "test_participants"),
    "outer_predictions_reference_free.csv": KEY + ("spectrum_id", "participant_id", "candidate_id",
        "prediction_mg_dL", "preprocessing_state_sha256", "model_state_sha256", "split_lock_sha256"),
    "patient_metrics.csv": ("cohort", "budget", "regime", "participant_id", "retained_spectra",
                            "repetitions", "MAE_p_mg_dL", "MSE_p_mg_dL_squared", "RMSE_p_mg_dL", "Bias_p_mg_dL"),
    "bootstrap_draws.csv": ("replicate", "draw_position", "participant_id"),
    "bootstrap_results.csv": ("replicate", "EXT_PD_PB_MAE", "EXT_PD_PB_RMSE",
                              "EXT_SL_PB_MAE", "EXT_SL_PB_RMSE", "D_MAE", "D_RMSE"),
}
# Exhaustive audited wrist duplicate groups, integer acquisition names.
WRIST_DUP = {
    1: [(7,8)], 2: [(2,3)], 3: [], 4: [(7,8)], 5: [(6,7)], 6: [(6,7)],
    7: [(2,3),(5,6),(7,8)], 8: [(2,3),(4,5),(8,9)], 9: [(4,5),(7,8)],
    10: [(3,4),(7,8)], 11: [(3,4),(7,8)], 12: [(5,6),(8,9)], 13: [(5,6),(8,9)],
    14: [(5,6)], 15: [(3,4),(7,8)], 16: [(5,6),(8,9)],
    18: [(2,3),(6,7),(8,9)], 19: [(3,4),(5,6),(8,9)], 20: [(1,2),(5,6)],
    21: [(1,2),(5,6),(8,9)], 22: [(3,4),(6,7)], 23: [(2,3),(5,6),(8,9)],
    24: [(3,4),(6,7)], 25: [(4,5),(7,8)], 26: [(1,2),(4,5),(7,8)],
    27: [(3,4),(5,6)], 28: [(2,3),(5,6),(7,8)], 29: [(2,3),(6,7)],
    30: [(1,2),(5,6),(8,9)], 31: [(1,2),(4,5),(8,9)], 32: [(3,10),(4,5),(7,8)],
    33: [(3,4),(6,7)], 34: [(1,3),(6,7)], 35: [(3,4),(7,8)],
    36: [(2,3),(5,6),(8,9)], 37: [(3,4),(7,8)], 38: [(1,2),(5,6)],
    39: [(2,3),(6,7),(9,10)], 40: [(1,2),(3,4),(6,7)],
    41: [(2,3),(5,6),(9,10)], 42: [(3,4),(6,7)], 43: [(3,4),(7,8)],
    44: [(1,2),(5,6)], 45: [(2,3),(5,6)], 46: [(2,3),(7,8)],
}


class GovernanceError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise GovernanceError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def safe_path(path):
    path = Path(path).absolute()
    require(path.is_relative_to(ROOT), "Path outside project")
    for parent in (path, *path.parents):
        if parent.exists():
            st = parent.lstat()
            require(not parent.is_symlink() and not (getattr(st, "st_file_attributes", 0) & 1024),
                    "Reparse/symlink path rejected")
        if parent == ROOT:
            break
    return path


def rel(path):
    return Path(path).relative_to(ROOT).as_posix()


def jb(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")


def compact(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def token(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        require(math.isfinite(value), "Nonfinite output")
        return format(value, ".17g")
    return str(value)


def cb(name, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=SCHEMA[name], lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    for row in rows:
        require(set(row) == set(SCHEMA[name]), "Output schema mismatch: " + name)
        writer.writerow({k: token(v) for k, v in row.items()})
    return stream.getvalue().encode("utf-8")


def state_bytes(value):
    # Each payload is framed, eliminating concatenation and shape ambiguities.
    def frame(tag, raw):
        return tag + struct.pack("<Q", len(raw)) + raw
    if isinstance(value, np.ndarray):
        a = np.asarray(value, dtype="<f8", order="C")
        require(np.isfinite(a).all(), "Nonfinite state")
        return frame(b"A", state_bytes(list(a.shape)) + frame(b"D", b"<f8") + a.tobytes(order="C"))
    if isinstance(value, np.generic):
        value = value.item()
    if value is None:
        return frame(b"N", b"")
    if isinstance(value, bool):
        return frame(b"B", b"1" if value else b"0")
    if isinstance(value, int):
        return frame(b"I", str(value).encode("ascii"))
    if isinstance(value, float):
        require(math.isfinite(value), "Nonfinite state scalar")
        return frame(b"F", struct.pack("<d", value))
    if isinstance(value, str):
        return frame(b"S", value.encode("utf-8"))
    if isinstance(value, (list, tuple)):
        return frame(b"L", b"".join(state_bytes(v) for v in value))
    if isinstance(value, dict):
        require(all(isinstance(k, str) for k in value), "Nonstring state key")
        return frame(b"M", b"".join(state_bytes(k) + state_bytes(value[k]) for k in sorted(value)))
    raise GovernanceError("Unsupported state type: " + type(value).__name__)


def registry():
    rows = []
    for prep in ("P0", "P1"):
        for alpha in (1000.0, 100.0, 10.0, 1.0, 0.1, 0.01, 0.001):
            rows.append({"id": prep + "_RIDGE_" + str(alpha), "prep": prep, "family": "Ridge", "alpha": alpha})
        for n in (1, 2, 4, 6):
            rows.append({"id": prep + "_PLS_" + str(n), "prep": prep, "family": "PLS", "n_components": n})
    return rows


def load_libraries():
    global np, pd, scipy, sklearn, openpyxl, StandardScaler, Ridge, PLSRegression
    global threadpool_info, threadpool_limits, ConvergenceWarning
    import numpy as np
    import pandas as pd
    import scipy
    import sklearn
    import openpyxl
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import Ridge
    from sklearn.cross_decomposition import PLSRegression
    from sklearn.exceptions import ConvergenceWarning
    from threadpoolctl import threadpool_info, threadpool_limits


class Run:
    def __init__(self, stage, authorized_source_sha256):
        self.stage = stage
        require(isinstance(authorized_source_sha256, str) and
                re.fullmatch(r"[0-9a-f]{64}", authorized_source_sha256) is not None,
                "An externally supplied audited source SHA-256 is required")
        require(Path(__file__).resolve() == SOURCE, "Noncanonical executing source")
        require(os.path.normcase(sys.executable) == os.path.normcase(PYTHON), "Wrong interpreter")
        require(platform.python_version() == "3.10.11", "Wrong Python version")
        self.authorities = dict(PINS)
        self.authorities[rel(SOURCE)] = authorized_source_sha256
        self.authenticate()
        require({k: importlib.metadata.version(k) for k in VERSIONS} == VERSIONS, "Environment versions differ")
        self.counts = dict.fromkeys(("raw_spectra_parsed", "reference_mapping_values", "training_target_values",
            "inner_validation_target_values", "outer_evaluation_target_values", "preprocessing_fits", "model_fits",
            "inner_predictions", "outer_predictions", "inner_selection_metrics", "outer_performance_evaluations",
            "bootstrap_replicates", "publication_conversions"), 0)

    def authenticate(self):
        for name, expected in self.authorities.items():
            require(file_sha(safe_path(ROOT / name)) == expected, "Authority SHA-256 mismatch: " + name)

    def environment(self):
        return {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
                "machine": platform.machine(), "packages": VERSIONS, "numerical_threads": 1,
                "threadpools": [dict(pool, binary_sha256=file_sha(Path(pool["filepath"]))) for pool in threadpool_info()],
                "thread_environment": {k: os.environ.get(k) for k in
                    ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}}

    def check_destination(self):
        safe_path(OUT)
        if self.stage == "prepare":
            require(not OUT.exists(), "Preparation refuses existing output directory")
            return
        require(OUT.is_dir(), "Missing prepared output directory")
        expected = set()
        for stage in list(STAGES)[:list(STAGES).index(self.stage)]:
            expected.update(STAGES[stage])
            expected.add(LOCKS[stage])
        require({p.name for p in OUT.iterdir()} == expected, "Existing, partial, or unexpected outputs: refusing stage")
        require(all(safe_path(OUT / name).is_file() for name in expected), "Invalid existing stage members")

    def lock_members(self, stage):
        names = set(self.authorities)
        names.update(rel(OUT / n) for n in STAGES[stage])
        order = list(STAGES)
        index = order.index(stage)
        if index:
            names.add(rel(OUT / LOCKS[order[index - 1]]))
            names.add(rel(OUT / "environment_manifest.json"))
        return names

    def verify_prior(self):
        for stage in list(STAGES)[:list(STAGES).index(self.stage)]:
            raw = safe_path(OUT / LOCKS[stage]).read_bytes()
            require(raw.endswith(b"\n") and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf"), "Bad lock encoding")
            entries = {}
            lines = raw.decode("utf-8").splitlines()
            for line in lines:
                match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_./-]+)", line)
                require(match is not None, "Malformed lock entry")
                digest, name = match.groups()
                require(name not in entries and ".." not in PurePosixPath(name).parts, "Duplicate/unsafe lock entry")
                entries[name] = digest
            require(list(entries) == sorted(entries) and set(entries) == self.lock_members(stage), "Lock membership differs")
            for name, expected in entries.items():
                require(file_sha(safe_path(ROOT / name)) == expected, "Stage member changed: " + name)
        if self.stage != "prepare":
            require(self.read_json("authority_manifest.json")["authorities"] == self.authorities, "Execution source/authority changed")
            require(self.read_json("environment_manifest.json") == self.environment(), "Numerical environment changed")
            require(self.read_json("candidate_registry.json")["candidates"] == registry(), "Registry changed")

    def read_json(self, name):
        raw = safe_path(OUT / name).read_bytes()
        value = json.loads(raw)
        require(raw == jb(value), "Noncanonical JSON")
        return value

    def read_csv(self, name):
        raw = safe_path(OUT / name).read_bytes()
        require(b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf") and raw.endswith(b"\n"), "Bad CSV encoding")
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
        require(tuple(reader.fieldnames or ()) == SCHEMA[name], "CSV schema differs")
        rows = list(reader)
        require(all(None not in row and None not in row.values() for row in rows), "Ragged CSV")
        return rows

    def publish(self, payloads):
        require(set(payloads) == set(STAGES[self.stage]), "Unauthorized output membership")
        allowed_operations = {
            "prepare": {"raw_spectra_parsed", "reference_mapping_values"},
            "splits": set(),
            "fit_predict": {"raw_spectra_parsed", "training_target_values", "inner_validation_target_values",
                            "preprocessing_fits", "model_fits", "inner_predictions", "outer_predictions", "inner_selection_metrics"},
            "evaluate": {"outer_evaluation_target_values", "outer_performance_evaluations", "bootstrap_replicates"},
        }
        require(all(value == 0 for name, value in self.counts.items() if name not in allowed_operations[self.stage]),
                "Unauthorized operation for stage")
        safe_path(OUT)
        if self.stage == "prepare":
            require(not OUT.exists(), "Output directory already exists")
        else:
            require(OUT.is_dir(), "Missing prepared output directory")
        targets = [OUT / n for n in (*STAGES[self.stage], LOCKS[self.stage])]
        require(all(not p.exists() for p in targets), "Refusing overwrite")
        for raw in payloads.values():
            raw.decode("utf-8", errors="strict")
            require(raw.endswith(b"\n") and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf"), "Noncanonical output")
        made, new_root = [], False
        # Only this call's private staging and newly linked files are rolled back.
        with tempfile.TemporaryDirectory(prefix=".osf_wrist_", dir=OUT.parent) as td:
            temp = Path(td)
            for name, raw in payloads.items():
                write_binary(temp / name, raw)
            self.authenticate()
            self.verify_prior()
            digests = {name: file_sha(ROOT / name) for name in self.lock_members(self.stage)
                       if name not in {rel(OUT / n) for n in payloads}}
            digests.update({rel(OUT / n): sha(raw) for n, raw in payloads.items()})
            lock = "".join(f"{digests[n]}  {n}\n" for n in sorted(digests)).encode("utf-8")
            write_binary(temp / LOCKS[self.stage], lock)
            try:
                if self.stage == "prepare":
                    OUT.mkdir()
                    new_root = True
                for name in (*sorted(payloads), LOCKS[self.stage]):
                    if name == LOCKS[self.stage]:
                        self.authenticate()
                        self.verify_prior()
                        for n, expected in digests.items():
                            require(file_sha(safe_path(ROOT / n)) == expected, "Pre-lock integrity failure")
                    target = OUT / name
                    os.link(temp / name, target)  # Atomic exclusive publication, never replaces.
                    st = target.stat()
                    made.append((target, st.st_dev, st.st_ino))
                    require(file_sha(target) == file_sha(temp / name), "Published bytes differ")
            except BaseException:
                for target, dev, ino in reversed(made):
                    st = target.lstat()
                    require((st.st_dev, st.st_ino) == (dev, ino), "Rollback target changed; manual review needed")
                    target.unlink()
                if new_root:
                    OUT.rmdir()
                raise
        print(compact({"stage": self.stage, "status": "PASS", "lock_sha256": file_sha(OUT / LOCKS[self.stage]),
                       "operations": self.counts, "STOP": True}))


def write_binary(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "Staged bytes differ")


def sid(p, site, acq):
    return f"V{p:02d}_{site.upper().replace(' ', '_')}_{acq:03d}"


def numeric_decimal(tok):
    require(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", tok) is not None,
            "Invalid numeric token")
    d = Decimal(tok)
    require(d.is_finite() and math.isfinite(float(d)), "Nonfinite numeric token")
    return d


def exact_decimal_text(d):
    # No Decimal.normalize(): it can round under the current decimal context.
    if d == 0:
        return "0"
    s = format(d, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def parse_spectrum(raw, run):
    lines = raw.decode("utf-8-sig").splitlines()
    require(len(lines) == 1044, "Raw spectrum must have 1044 rows")
    pairs = []
    for line in lines:
        parts = line.split()
        require(len(parts) == 2, "Raw spectrum must have two columns")
        pairs.append(tuple(numeric_decimal(v) for v in parts))
    axis = tuple(v[0] for v in pairs)
    require(all(b > a for a, b in zip(axis, axis[1:])), "Nonmonotonic Raman axis")
    canonical = "\n".join(" ".join(exact_decimal_text(v) for v in pair) for pair in pairs).encode("ascii")
    run.counts["raw_spectra_parsed"] += 1
    return axis, [float(v[1]) for v in pairs], sha(canonical), tuple(pairs)


class Workbook:
    def __init__(self, raw, run):
        self.run = run
        self.book = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=False)
        self.sheet = self.book["Volunteers data"]
        header = tuple(self.sheet.cell(1, c).value for c in range(1, 5))
        require(header == ("Acquisition date ", "ID", "Glucose (mg/dL)", "HbA1c (%)"), "Workbook mapping schema differs")
        self.rows, self.info = {}, {}
        for r in range(2, self.sheet.max_row + 1):
            original = self.sheet.cell(r, 2).value
            if original is None:
                require(self.sheet.cell(r, 1).value is None, "Unmapped workbook row")
                continue
            canonical = "V25" if original == "V25 " else original
            require(isinstance(canonical, str) and re.fullmatch(r"V[1-9][0-9]*", canonical), "Noncanonical participant ID")
            p = int(canonical[1:])
            require(p not in self.rows, "Duplicate participant mapping")
            date = self.sheet.cell(r, 1).value
            require(hasattr(date, "strftime"), "Missing acquisition date")
            self.rows[p] = r
            self.info[p] = (original, date.strftime("%Y-%m-%d"))
        require(set(self.rows) == set(range(1, 47)), "Workbook participant coverage differs")
        require(self.info[25][0] == "V25 ", "Expected alias differs")
        self.allowed = set()

    def numeric(self, p, column):
        value = self.sheet.cell(self.rows[p], column).value
        require(type(value) in (int, float), "Reference must be stored numeric, not formula")
        return numeric_decimal(str(value))

    def targets(self, pids, purpose):
        require(purpose in ("training", "inner_validation", "outer_evaluation"), "Unknown target purpose")
        require(set(pids) <= self.allowed, "Targets outside authorized training/evaluation cohort")
        require((self.run.stage == "fit_predict" and purpose != "outer_evaluation") or
                (self.run.stage == "evaluate" and purpose == "outer_evaluation"), "Target stage boundary")
        values = np.asarray([float(self.numeric(p, 3)) for p in pids], dtype=np.float64)
        self.run.counts[purpose + "_target_values"] += len(pids)
        return values

    def close(self):
        self.book.close()


def prepare(run):
    require(not OUT.exists(), "Preparation refuses an existing output directory")
    inventory, retained, duplicates, participant_rows = [], [], [], []
    with zipfile.ZipFile(ZIP, "r") as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "Duplicate ZIP member names")
        require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and "\\" not in n for n in names), "Unsafe ZIP path")
        folders = {}
        for name in names:
            if not name.startswith(RAW):
                continue
            folder = name[len(RAW):].split("/")[0]
            if not folder:
                continue
            m = re.fullmatch(r"([0-9.]+)_([0-9.]+) (V[1-9][0-9]*)", folder)
            require(m is not None, "Unexpected raw participant folder")
            p = int(m[3][1:])
            require(p not in folders or folders[p] == folder, "Multiple folders for participant")
            folders[p] = folder
        require(set(folders) == set(range(1, 47)), "Raw participant folders differ")
        require(not any(n.startswith(RAW + folders[17] + "/") and not n.endswith("/") for n in names), "V17 is not empty")
        book_raw = z.read(BOOK)
        inventory.append(dict(member_path=BOOK, bytes=len(book_raw), sha256=sha(book_raw), role="reference_mapping", spectrum_id=""))
        book = Workbook(book_raw, run)
        try:
            for p in range(1, 47):
                hba, glu = folders[p].split(" ")[0].split("_")
                require(numeric_decimal(glu) == book.numeric(p, 3) and numeric_decimal(hba) == book.numeric(p, 4), "Folder/reference mismatch")
                run.counts["reference_mapping_values"] += 2
                original, date = book.info[p]
                participant_rows.append(dict(participant_id=p, original_id=original, canonical_id=f"V{p}",
                    alias_rule="V25 trailing-space comparison-only" if p == 25 else "none", acquisition_date=date,
                    main=p in MAIN, provenance_exclusion=p in MAIN and p not in CONFLICT,
                    exclusion_reason="no_raw_spectra" if p == 17 else "provenance_sensitivity_only" if p in CONFLICT else ""))
            cross = []
            for a, b in ((8, 34), (10, 11)):
                for n in range(1, 12):
                    cross.append(((a, "Serum", n), (b, "Serum", n)))
            cross += [((15, "Index finger", 3), (2, "Index finger", 1)),
                      ((41, "Index finger", 3), (42, "Forearm", 1))]
            allowed = {(p, "Wrist", n) for p in MAIN for n in range(1, 11)}
            allowed.update(item for pair in cross for item in pair)
            actual_wrist = {n for n in names if n.startswith(RAW) and "/Wrist/" in n and not n.endswith("/")}
            expected_wrist = {RAW + folders[p] + f"/Wrist/{n}.txt" for p in MAIN for n in range(1, 11)}
            require(actual_wrist == expected_wrist, "Wrist raw membership differs")
            records, axis = {}, None
            for p, site, acq in sorted(allowed):
                name = RAW + folders[p] + f"/{site}/{acq}.txt"
                raw = z.read(name)
                ax, intensities, nh, pairs = parse_spectrum(raw, run)
                if axis is None:
                    axis = ax
                require(ax == axis, "Inconsistent Raman axis")
                ident = sid(p, site, acq)
                records[(p, site, acq)] = dict(raw=raw, numeric=nh, pairs=pairs, ident=ident)
                inventory.append(dict(member_path=name, bytes=len(raw), sha256=sha(raw),
                                      role="wrist" if site == "Wrist" else "known_conflict_verification", spectrum_id=ident))
            for a, b in cross:
                require(records[a]["raw"] == records[b]["raw"] and records[a]["pairs"] == records[b]["pairs"], "Known conflicting pair differs")
                require(book.numeric(a[0], 3) != book.numeric(b[0], 3), "Expected conflicting labels differ")
            groups = defaultdict(list)
            for key, rec in records.items():
                groups[rec["numeric"]].append(key)
            found_cross = set()
            observed_wrist = defaultdict(list)
            for nh, members in sorted(groups.items()):
                members.sort()
                if len({p for p, _, _ in members}) > 1:
                    require(all(site != "Wrist" for _, site, _ in members), "Conflicting wrist duplicate")
                    found_cross.add(frozenset(members))
                    status = "quarantine"
                    representative = ""
                else:
                    require(all(site == "Wrist" for _, site, _ in members), "Unexpected non-wrist conflict group")
                    p = members[0][0]
                    if len(members) > 1:
                        observed_wrist[p].append(tuple(n for _, _, n in members))
                    representative = records[members[0]]["ident"]
                    status = "retained"
                    rec = records[members[0]]
                    retained.append(dict(spectrum_id=representative, participant_id=p, site="Wrist", acquisition=members[0][2],
                        source_sha256=sha(rec["raw"]), numeric_sha256=nh, main=True, provenance_exclusion=p not in CONFLICT))
                for member in members:
                    rec = records[member]
                    require(rec["raw"] == records[members[0]]["raw"], "Additional numeric duplicate hidden by formatting")
                    require(rec["pairs"] == records[members[0]]["pairs"], "Numeric digest collision")
                    if len(members) > 1:
                        duplicates.append(dict(group_id=nh, spectrum_id=rec["ident"], participant_id=member[0], site=member[1],
                            acquisition=member[2], source_sha256=sha(rec["raw"]),
                            status=status if status == "quarantine" or rec["ident"] == representative else "duplicate_copy", representative_id=representative))
            require(found_cross == {frozenset(pair) for pair in cross}, "Cross-participant conflict scope differs")
            require(all(sorted(observed_wrist[p]) == sorted(WRIST_DUP[p]) for p in MAIN), "Wrist duplicate pattern differs")
        finally:
            book.close()
    retained.sort(key=lambda r: (r["participant_id"], r["acquisition"]))
    require(len(retained) == 353 and {r["participant_id"] for r in retained} == set(MAIN), "Retained cohort mismatch")
    axis_rows = [dict(raw_position=j, raman_shift_cm_inverse=float(x), retained=Decimal(200) <= x <= Decimal(1800)) for j, x in enumerate(axis)]
    require(sum(r["retained"] for r in axis_rows) > 6, "Insufficient frozen features")
    payloads = {
        "authority_manifest.json": jb({"authorities": run.authorities, "status": "PASS"}),
        "environment_manifest.json": jb(run.environment()),
        "source_inventory.csv": cb("source_inventory.csv", inventory),
        "participant_manifest.csv": cb("participant_manifest.csv", participant_rows),
        "duplicate_manifest.csv": cb("duplicate_manifest.csv", duplicates),
        "retained_spectra_manifest.csv": cb("retained_spectra_manifest.csv", retained),
        "raman_axis.csv": cb("raman_axis.csv", axis_rows),
        "candidate_registry.json": jb({"candidates": registry(), "schemas": SCHEMA, "state_encoding": __doc__,
                                       "master_entropy": MASTER, "numeric_threads": 1}),
        "preflight.json": jb({"status": "PASS", "main_participants": 45, "retained_spectra": 353,
            "raw_wrist_files": 450, "provenance_exclusion_participants": 37, "crop": [200, 1800],
            "crop_features": sum(r["retained"] for r in axis_rows), "known_cross_participant_groups": len(cross),
            "non_wrist_access_scope": "48 known conflicting raw records only; no other-site analysis",
            "operations": run.counts, "restrictions": RESTRICTIONS}),
    }
    run.publish(payloads)


def rng(key):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(key)))


def get_cohort(run):
    rows = run.read_csv("retained_spectra_manifest.csv")
    require(len(rows) == 353 and len({r["spectrum_id"] for r in rows}) == 353, "Retained identity count")
    require(len({r["numeric_sha256"] for r in rows}) == 353, "Retained duplicate spectrum")
    for row in rows:
        p, n = int(row["participant_id"]), int(row["acquisition"])
        require(p in MAIN and row["site"] == "Wrist" and row["main"] == "true", "Ineligible record")
        require(row["provenance_exclusion"] == token(p not in CONFLICT), "Sensitivity eligibility differs")
        require(row["spectrum_id"] == sid(p, "Wrist", n), "Target-free identity differs")
    require({int(r["participant_id"]) for r in rows} == set(MAIN), "Participant count differs")
    return {r["spectrum_id"]: r for r in rows}


def sorted_ids(ids, records):
    return sorted(ids, key=lambda i: (int(records[i]["participant_id"]), int(records[i]["acquisition"])))


def pid(i, records):
    return int(records[i]["participant_id"])


def assignment(ids, records, k, key_prefix, participant_disjoint):
    """No targets, source paths, dates, or spectral values enter this function."""
    persons = sorted({pid(i, records) for i in ids})
    result, keys = {}, {}
    if participant_disjoint:
        key = list(key_prefix)  # PD outer omits participant 0; caller adds it for inner.
        perm = rng(key).permutation(persons)
        for f, group in enumerate(np.array_split(perm, k), 1):
            for i in ids:
                if pid(i, records) in group:
                    result[i], keys[i] = f, key
    else:
        for p in persons:
            key = [*key_prefix, p]
            gen = rng(key)
            own = sorted_ids([i for i in ids if pid(i, records) == p], records)
            shuffled = gen.permutation(own)
            chunks = np.array_split(shuffled, k)
            labels = gen.permutation(np.arange(1, k + 1))
            require(all(len(chunk) > 0 for chunk in chunks), "Participant cannot cover every fold")
            for chunk, label in zip(chunks, labels):
                for i in chunk:
                    result[str(i)], keys[str(i)] = int(label), key
    require(set(result) == set(ids) and set(result.values()) == set(range(1, k + 1)), "Incomplete fold assignment")
    return result, keys


def check_partition(train, test, records, disjoint):
    require(train and test and not set(train) & set(test), "Empty/overlapping partition")
    require(not {records[i]["numeric_sha256"] for i in train} &
            {records[i]["numeric_sha256"] for i in test}, "Exact duplicate train/test overlap")
    a, b = {pid(i, records) for i in train}, {pid(i, records) for i in test}
    require(not (a & b) if disjoint else a == b, "Participant coverage/overlap differs")


def splits(run):
    records = get_cohort(run)
    outer_rows, budget_rows, inner_rows, audit = [], [], [], []
    dates = {int(r["participant_id"]): r["acquisition_date"] for r in run.read_csv("participant_manifest.csv")}
    for c in (0, 1):
        ids = sorted_ids([i for i in records if c == 0 or pid(i, records) not in CONFLICT], records)
        require(len({pid(i, records) for i in ids}) == (45 if c == 0 else 37), "Wrong cohort")
        for g in (0, 1):
            for r in range(1, 6):
                prefix = [MASTER, 10 if g == 0 else 20, c, r]
                assigned, seeds = assignment(ids, records, 5, prefix, g == 0)
                for i in ids:
                    outer_rows.append(dict(cohort=c, regime=g, repetition=r, outer_fold=assigned[i], spectrum_id=i,
                                           participant_id=pid(i, records), role="test", rng_key=compact(seeds[i])))
                for f in range(1, 6):
                    test = [i for i in ids if assigned[i] == f]
                    pool = [i for i in ids if assigned[i] != f]
                    check_partition(pool, test, records, g == 0)
                    if g == 0:
                        require(len({pid(i, records) for i in test}) == (9 if c == 0 else (8 if f <= 2 else 7)), "PD fold size")
                    for b in ((0, 1) if c == 0 else (0,)):
                        job = dict(zip(KEY, (c, b, g, r, f)))
                        selection_keys = {}
                        if b == 0:
                            train = pool[:]
                        else:
                            train = []
                            for p in sorted({pid(i, records) for i in pool}):
                                own = [i for i in pool if pid(i, records) == p]
                                key = [MASTER, 40, g, r, f, p]
                                count = 5 if g == 0 else 4
                                require(len(own) >= count, "Matched budget infeasible")
                                train.extend(str(i) for i in rng(key).permutation(own)[:count])
                                selection_keys[p] = key
                            train = sorted_ids(train, records)
                            require(len(train) == 180, "Matched count differs")
                        check_partition(train, test, records, g == 0)
                        train_set = set(train)
                        for i in ids:
                            role = "test" if i in test else "train" if i in train_set else "unused"
                            key = selection_keys.get(pid(i, records), []) if b else []
                            budget_rows.append(dict(job, spectrum_id=i, participant_id=pid(i, records), role=role, rng_key=compact(key)))
                        key = [MASTER, 30, c, b, g, r, f]
                        inner, inner_keys = assignment(train, records, 4, key + ([0] if g == 0 else []), g == 0)
                        for h in range(1, 5):
                            itrain = [i for i in train if inner[i] != h]
                            valid = [i for i in train if inner[i] == h]
                            check_partition(itrain, valid, records, g == 0)
                        for i in train:
                            inner_rows.append(dict(job, inner_fold=inner[i], spectrum_id=i, participant_id=pid(i, records),
                                                   role="validation", rng_key=compact(inner_keys[i])))
                        audit.append(dict(job, train_spectra=len(train), train_participants=len({pid(i, records) for i in train}),
                                          test_spectra=len(test), test_participants=len({pid(i, records) for i in test}),
                                          train_dates={str(p): dates[p] for p in sorted({pid(i, records) for i in train})},
                                          test_dates={str(p): dates[p] for p in sorted({pid(i, records) for i in test})}))
    require(len(audit) == 150, "Unexpected outer fit job count")
    run.publish({"outer_split_manifest.csv": cb("outer_split_manifest.csv", outer_rows),
                 "training_budget_manifest.csv": cb("training_budget_manifest.csv", budget_rows),
                 "inner_split_manifest.csv": cb("inner_split_manifest.csv", inner_rows),
                 "split_audit.json": jb({"status": "PASS", "jobs": audit, "operations": run.counts,
                                          "dates_used_for_splitting": False, "targets_used_for_splitting": False})})


def expected_jobs():
    return [(c, b, g, r, f) for c in (0, 1) for b in ((0, 1) if c == 0 else (0,))
            for g in (0, 1) for r in range(1, 6) for f in range(1, 6)]


def read_jobs(run, records):
    budget = defaultdict(dict)
    inners = defaultdict(dict)
    outer = defaultdict(dict)
    for row in run.read_csv("outer_split_manifest.csv"):
        k = tuple(int(row[n]) for n in ("cohort", "regime", "repetition"))
        i = row["spectrum_id"]
        require(i in records and i not in outer[k] and row["role"] == "test", "Duplicate/invalid outer identity")
        require(int(row["participant_id"]) == pid(i, records), "Outer patient differs")
        outer[k][i] = int(row["outer_fold"])
    require(set(outer) == {(c, g, r) for c in (0, 1) for g in (0, 1) for r in range(1, 6)}, "Outer run coverage")
    for row in run.read_csv("training_budget_manifest.csv"):
        k = tuple(int(row[n]) for n in KEY)
        i = row["spectrum_id"]
        require(i in records and i not in budget[k], "Duplicate budget identity")
        require(int(row["participant_id"]) == pid(i, records) and row["role"] in ("train", "test", "unused"), "Budget schema values")
        budget[k][i] = row["role"]
    for row in run.read_csv("inner_split_manifest.csv"):
        k = tuple(int(row[n]) for n in KEY)
        i = row["spectrum_id"]
        require(i in records and i not in inners[k] and row["role"] == "validation", "Duplicate inner identity")
        require(int(row["participant_id"]) == pid(i, records), "Inner participant differs")
        inners[k][i] = int(row["inner_fold"])
    require(set(budget) == set(inners) == set(expected_jobs()), "Fit jobs differ")
    jobs = []
    for k in expected_jobs():
        c, b, g, r, f = k
        ids = {i for i in records if c == 0 or pid(i, records) not in CONFLICT}
        require(set(budget[k]) == set(outer[c,g,r]) == ids, "Cohort identity coverage differs")
        require(set(outer[c,g,r].values()) == set(range(1, 6)), "Outer fold domain")
        train = sorted_ids([i for i in ids if budget[k][i] == "train"], records)
        test = sorted_ids([i for i in ids if budget[k][i] == "test"], records)
        require(set(test) == {i for i in ids if outer[c,g,r][i] == f}, "Test assignment differs")
        require(set(inners[k]) == set(train) and set(inners[k].values()) == {1,2,3,4}, "Inner coverage differs")
        if not b:
            require(set(train) == ids - set(test), "Full budget is incomplete")
        else:
            counts = Counter(pid(i, records) for i in train)
            require(len(train) == 180 and len(counts) == (36 if g == 0 else 45), "Matched counts differ")
            require(set(counts.values()) == {5 if g == 0 else 4}, "Matched per-patient budget differs")
        check_partition(train, test, records, g == 0)
        if g == 0:
            require(len({pid(i, records) for i in test}) == (9 if c == 0 else 8 if f <= 2 else 7), "PD test coverage differs")
        for h in range(1, 5):
            check_partition([i for i in train if inners[k][i] != h], [i for i in train if inners[k][i] == h], records, g == 0)
        jobs.append((k, train, test, inners[k]))
    return jobs


def read_features(run, records):
    axis_rows = run.read_csv("raman_axis.csv")
    require(len(axis_rows) == 1044, "Axis size differs")
    axis = np.asarray([float(r["raman_shift_cm_inverse"]) for r in axis_rows], dtype=np.float64)
    mask = np.asarray([r["retained"] == "true" for r in axis_rows], dtype=bool)
    require(all(int(r["raw_position"]) == j for j, r in enumerate(axis_rows)), "Axis positions differ")
    require(np.array_equal(mask, (axis >= 200) & (axis <= 1800)), "Crop differs")
    require(np.isfinite(axis).all() and np.all(np.diff(axis) > 0), "Invalid axis")
    sources = {}
    for row in run.read_csv("source_inventory.csv"):
        if row["role"] == "wrist":
            require(row["spectrum_id"] not in sources, "Source identity duplicated")
            sources[row["spectrum_id"]] = row
    features = {}
    with zipfile.ZipFile(ZIP, "r") as z:
        for i in sorted_ids(records, records):
            rec = sources[i]
            require(rec["sha256"] == records[i]["source_sha256"], "Source binding differs")
            raw = z.read(rec["member_path"])
            require(sha(raw) == rec["sha256"], "Raw source changed")
            ax, intensities, nh, _ = parse_spectrum(raw, run)
            require(np.array_equal(np.asarray([float(v) for v in ax]), axis) and nh == records[i]["numeric_sha256"], "Raw numeric content differs")
            features[i] = np.asarray(intensities, dtype=np.float64)[mask]
    return axis[mask], features


def per_spectrum(x, axis, prep):
    require(x.dtype == np.float64 and x.ndim == 2 and x.shape[1] == len(axis) and np.isfinite(x).all(), "Invalid feature matrix")
    if prep == "P0":
        return x.copy()
    require(prep == "P1", "Unregistered preprocessing")
    design = np.column_stack((np.ones(len(axis), dtype=np.float64), axis))
    # Explicit rcond; row-local regression against physical Raman coordinates.
    trend_coefficients = np.linalg.lstsq(design, x.T, rcond=None)[0]
    residual = x - (design @ trend_coefficients).T
    center = residual.mean(axis=1, keepdims=True)
    sd = residual.std(axis=1, ddof=1, keepdims=True)
    require(np.isfinite(sd).all() and np.all(sd > 0), "Invalid SNV denominator")
    result = (residual - center) / sd
    require(np.isfinite(result).all(), "Nonfinite P1 output")
    return result


def fit_one(run, candidate, ids, records, features, axis, book):
    raw = np.vstack([features[i] for i in ids])
    transformed = per_spectrum(raw, axis, candidate["prep"])
    scaler = StandardScaler(copy=True, with_mean=True, with_std=True)
    train = scaler.fit_transform(transformed)
    run.counts["preprocessing_fits"] += 1
    require(np.isfinite(train).all(), "Nonfinite standardized training features")
    target = book.targets([pid(i, records) for i in ids], "training")
    if candidate["family"] == "Ridge":
        model = Ridge(alpha=candidate["alpha"], fit_intercept=True, copy_X=True,
                      max_iter=None, tol=0.0001, solver="svd", positive=False, random_state=None)
    else:
        require(candidate["family"] == "PLS", "Unregistered model family")
        model = PLSRegression(n_components=candidate["n_components"], scale=False, max_iter=1000, tol=1e-6, copy=True)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        model.fit(train, target)
    run.counts["model_fits"] += 1
    preprocess_hash = sha(state_bytes({"encoding": "OSF_WRIST_STATE_V1", "pipeline": candidate["prep"],
        "crop": [200,1800], "axis": axis, "training_ids": ids, "scaler": vars(scaler)}))
    model_hash = sha(state_bytes({"encoding": "OSF_WRIST_STATE_V1", "candidate": candidate,
        "training_ids": ids, "preprocessing_hash": preprocess_hash,
        "parameters": model.get_params(deep=False), "instance_state": vars(model)}))
    return scaler, model, preprocess_hash, model_hash


def predict_one(run, candidate, fitted, ids, features, axis, outer):
    scaler, model, _, _ = fitted
    raw = np.vstack([features[i] for i in ids])
    x = scaler.transform(per_spectrum(raw, axis, candidate["prep"]))
    require(np.isfinite(x).all(), "Nonfinite transformed test features")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        values = np.asarray(model.predict(x), dtype=np.float64)
    require(values.shape == (len(ids),) and np.isfinite(values).all(), "Invalid prediction shape/values")
    run.counts["outer_predictions" if outer else "inner_predictions"] += len(ids)
    return values


def fit_audit_record(run, job, candidate, fitted, training_ids, validation_ids, axis, inner_fold, purpose):
    """Snapshot audit metadata only; do not perform or alter scientific operations."""
    scaler, model, preprocessing_hash, model_hash = fitted
    p1 = candidate["prep"] == "P1"
    preprocessing = {
        "pipeline_id": candidate["prep"],
        "dtype": "float64",
        "crop_cm_inverse": {"lower": 200, "upper": 1800, "inclusive": True},
        "raman_axis_cm_inverse": axis.tolist(),
        "axis_order": "deposited order; no interpolation or resampling",
        "operation_order": (["fixed_crop", "linear_detrending", "SNV", "feature_standardization"]
                            if p1 else ["fixed_crop", "feature_standardization"]),
        "linear_detrending": {"enabled": p1, "scope": "per spectrum", "intercept": True,
                              "linear_term": "actual retained Raman coordinates",
                              "solver": "numpy.linalg.lstsq", "rcond": None},
        "SNV": {"enabled": p1, "scope": "per spectrum", "subtract_mean": True, "ddof": 1,
                "zero_or_nonfinite_denominator": "fail closed"},
        "feature_standardization": {"class": "StandardScaler", "parameters": dict(scaler.get_params(deep=False)),
                                    "scope": "current training partition only", "ddof": 0,
                                    "constant_features": "scale one; no deletion"},
    }
    return dict(job, candidate_id=candidate["id"], inner_fold=inner_fold, purpose=purpose,
                training_ids=list(training_ids), validation_ids=list(validation_ids),
                parameters=dict(candidate), preprocessing_settings=preprocessing,
                estimator_class=type(model).__name__, estimator_parameters=dict(model.get_params(deep=False)),
                preprocessing_state_sha256=preprocessing_hash, model_state_sha256=model_hash,
                status="PASS", convergence_status="CONVERGED", convergence_warning=False,
                operations_snapshot=dict(run.counts))


def fit_predict(run):
    records = get_cohort(run)
    jobs = read_jobs(run, records)
    axis, features = read_features(run, records)
    with zipfile.ZipFile(ZIP, "r") as z:
        book = Workbook(z.read(BOOK), run)
    score_rows, selected_rows, prediction_rows, fit_rows = [], [], [], []
    candidates = registry()
    split_hash = file_sha(OUT / LOCKS["splits"])
    try:
        for job_no, (key, train, test, inner) in enumerate(jobs, 1):
            job = dict(zip(KEY, key))
            book.allowed = {pid(i, records) for i in train}
            scores = []
            for candidate in candidates:
                errors = defaultdict(list)
                coverage = set()
                for h in range(1, 5):
                    itrain = [i for i in train if inner[i] != h]
                    valid = [i for i in train if inner[i] == h]
                    fitted = fit_one(run, candidate, itrain, records, features, axis, book)
                    prediction = predict_one(run, candidate, fitted, valid, features, axis, outer=False)
                    target = book.targets([pid(i, records) for i in valid], "inner_validation")
                    for i, value, truth in zip(valid, prediction, target):
                        require(i not in coverage, "Repeated inner prediction")
                        coverage.add(i)
                        errors[pid(i, records)].append(abs(float(value) - float(truth)))
                    fit_rows.append(fit_audit_record(run, job, candidate, fitted, itrain, valid, axis,
                                                     inner_fold=h, purpose="inner_selection"))
                require(coverage == set(train) and set(errors) == book.allowed, "Inner OOF coverage differs")
                score = float(np.mean([np.mean(errors[p]) for p in sorted(errors)]))
                require(math.isfinite(score), "Nonfinite inner selection metric")
                run.counts["inner_selection_metrics"] += 1
                scores.append(score)
            best = min(scores)
            chosen_index = next(j for j, v in enumerate(scores) if v <= best + 1e-10)
            chosen = candidates[chosen_index]
            for j, candidate in enumerate(candidates):
                score_rows.append(dict(job, candidate_id=candidate["id"], inner_pb_mae_mg_dL=scores[j], selected=j == chosen_index))
            fitted = fit_one(run, chosen, train, records, features, axis, book)
            pred = predict_one(run, chosen, fitted, test, features, axis, outer=True)
            # No outer test reference request occurs in this stage.
            for i, value in zip(test, pred):
                prediction_rows.append(dict(job, spectrum_id=i, participant_id=pid(i, records), candidate_id=chosen["id"],
                    prediction_mg_dL=float(value), preprocessing_state_sha256=fitted[2], model_state_sha256=fitted[3], split_lock_sha256=split_hash))
            selected_rows.append(dict(job, candidate_id=chosen["id"], training_spectra=len(train),
                training_participants=len({pid(i, records) for i in train}), test_spectra=len(test),
                test_participants=len({pid(i, records) for i in test})))
            fit_rows.append(fit_audit_record(run, job, chosen, fitted, train, test, axis,
                                             inner_fold=0, purpose="outer_refit"))
            print(compact({"completed_outer_jobs": job_no, "total_outer_jobs": len(jobs)}), flush=True)
    finally:
        book.close()
    require(run.counts["model_fits"] == len(jobs) * (len(candidates) * 4 + 1), "Unexpected fit count")
    require(run.counts["outer_evaluation_target_values"] == run.counts["outer_performance_evaluations"] == 0, "Premature outer evaluation")
    validate_predictions(prediction_rows, jobs, records, selected_rows, split_hash)
    run.publish({"inner_selection_scores.csv": cb("inner_selection_scores.csv", score_rows),
        "selected_candidates.csv": cb("selected_candidates.csv", selected_rows),
        "fit_audit.jsonl": ("\n".join(compact(r) for r in fit_rows) + "\n").encode("utf-8"),
        "outer_predictions_reference_free.csv": cb("outer_predictions_reference_free.csv", prediction_rows),
        "execution_audit.json": jb({"status": "PASS", "operations": run.counts,
            "outer_test_performance_calculated": False, "EXT_SL_label": SL_LABEL, "restrictions": RESTRICTIONS})})


def validate_predictions(rows, jobs, records, selections, split_hash):
    grouped, selected = defaultdict(dict), {}
    for row in selections:
        k = tuple(int(row[n]) for n in KEY)
        require(k not in selected, "Duplicate selected candidate")
        selected[k] = row
    valid_candidates = {r["id"] for r in registry()}
    for row in rows:
        require(set(row) == set(SCHEMA["outer_predictions_reference_free.csv"]), "Prediction schema differs")
        k = tuple(int(row[n]) for n in KEY)
        i = row["spectrum_id"]
        require(i in records and i not in grouped[k], "Duplicate/unexpected prediction identity")
        require(int(row["participant_id"]) == pid(i, records), "Prediction patient differs")
        require(math.isfinite(float(row["prediction_mg_dL"])), "Nonfinite prediction")
        require(row["split_lock_sha256"] == split_hash, "Prediction split authority differs")
        require(row["candidate_id"] in valid_candidates, "Invalid selected candidate")
        grouped[k][i] = row
    require(set(grouped) == set(selected) == {k for k, _, _, _ in jobs}, "Prediction job coverage differs")
    repeated = Counter()
    for k, train, test, _ in jobs:
        require(set(grouped[k]) == set(test), "Exact test identity coverage differs")
        selection = selected[k]
        for field, expected in (("training_spectra",len(train)), ("test_spectra",len(test)),
            ("training_participants",len({pid(i,records) for i in train})), ("test_participants",len({pid(i,records) for i in test}))):
            require(int(selection[field]) == expected, "Selection counts differ")
        for field in ("candidate_id", "preprocessing_state_sha256", "model_state_sha256"):
            values = {v[field] for v in grouped[k].values()}
            require(len(values) == 1, "Nonconstant model state within fold")
            if field == "candidate_id":
                require(values == {selection[field]}, "Candidate selection disagrees")
            else:
                require(re.fullmatch(r"[0-9a-f]{64}", next(iter(values))) is not None, "Malformed state hash")
        for i in test:
            repeated[k[0],k[1],k[2],k[3],i] += 1
    require(set(repeated.values()) == {1}, "Spectrum repeated within outer repetition")
    for c, b in ((0,0),(0,1),(1,0)):
        ids = {i for i in records if c == 0 or pid(i,records) not in CONFLICT}
        for g in (0,1):
            for r in range(1,6):
                require({key[4] for key in repeated if key[:4] == (c,b,g,r)} == ids, "Incomplete OOF repetition")
    return grouped


def evaluate(run):
    # Recursive prediction lock verification occurs before reference access.
    run.verify_prior()
    records = get_cohort(run)
    jobs = read_jobs(run, records)
    rows = run.read_csv("outer_predictions_reference_free.csv")
    selected = run.read_csv("selected_candidates.csv")
    validate_predictions(rows, jobs, records, selected, file_sha(OUT / LOCKS["splits"]))
    require(run.read_json("execution_audit.json")["outer_test_performance_calculated"] is False, "Invalid prediction audit")
    with zipfile.ZipFile(ZIP, "r") as z:
        book = Workbook(z.read(BOOK), run)
    try:
        book.allowed = set(MAIN)
        values = book.targets(list(MAIN), "outer_evaluation")
        references = dict(zip(MAIN, values))
    finally:
        book.close()
    errors = defaultdict(list)
    for row in rows:
        c,b,g = (int(row[n]) for n in ("cohort","budget","regime"))
        p = int(row["participant_id"])
        errors[c,b,g,p].append(float(row["prediction_mg_dL"]) - float(references[p]))
    counts = Counter(pid(i,records) for i in records)
    patient_rows, summary, metrics = [], {}, {}
    for c,b in ((0,0),(0,1),(1,0)):
        people = [p for p in MAIN if c == 0 or p not in CONFLICT]
        for g in (0,1):
            data, pooled = [], []
            for p in people:
                e = np.asarray(errors[c,b,g,p], dtype=np.float64)
                require(e.shape == (5 * counts[p],) and np.isfinite(e).all(), "Patient error coverage differs")
                mae, mse, bias = float(np.mean(np.abs(e))), float(np.mean(e * e)), float(np.mean(e))
                rmse = math.sqrt(mse)
                patient_rows.append(dict(cohort=c,budget=b,regime=g,participant_id=p,retained_spectra=counts[p],repetitions=5,
                    MAE_p_mg_dL=mae,MSE_p_mg_dL_squared=mse,RMSE_p_mg_dL=rmse,Bias_p_mg_dL=bias))
                data.append((mae,mse,bias))
                pooled.extend(e.tolist())
            matrix = np.asarray(data, dtype=np.float64)
            metrics[c,b,g] = matrix
            pooled = np.asarray(pooled, dtype=np.float64)
            summary[f"{c}:{b}:{g}"] = dict(cohort=c,budget=b,regime=g,participants=len(people),
                retained_spectra=sum(counts[p] for p in people), PB_MAE=float(np.mean(matrix[:,0])),
                PB_RMSE=float(np.sqrt(np.mean(matrix[:,1]))),mean_patient_bias=float(np.mean(matrix[:,2])),
                pooled_MAE=float(np.mean(np.abs(pooled))),pooled_RMSE=float(np.sqrt(np.mean(pooled*pooled))))
            run.counts["outer_performance_evaluations"] += 1
    contrasts = {}
    for c,b in ((0,0),(0,1),(1,0)):
        a,s = summary[f"{c}:{b}:0"], summary[f"{c}:{b}:1"]
        contrasts[f"{c}:{b}"] = {"D_MAE":a["PB_MAE"]-s["PB_MAE"],"D_RMSE":a["PB_RMSE"]-s["PB_RMSE"]}
    draw_rows, boot_rows = [], []
    gen = rng([MASTER,90])
    a,s = metrics[0,0,0],metrics[0,0,1]
    for rep in range(1,10001):
        indices = gen.integers(0,45,size=45)
        for j, index in enumerate(indices,1):
            draw_rows.append(dict(replicate=rep,draw_position=j,participant_id=MAIN[int(index)]))
        am,ar = float(np.mean(a[indices,0])),float(np.sqrt(np.mean(a[indices,1])))
        sm,sr = float(np.mean(s[indices,0])),float(np.sqrt(np.mean(s[indices,1])))
        boot_rows.append(dict(replicate=rep,EXT_PD_PB_MAE=am,EXT_PD_PB_RMSE=ar,
                              EXT_SL_PB_MAE=sm,EXT_SL_PB_RMSE=sr,D_MAE=am-sm,D_RMSE=ar-sr))
        run.counts["bootstrap_replicates"] += 1
    intervals = {}
    for field in SCHEMA["bootstrap_results.csv"][1:]:
        low,high = np.quantile([row[field] for row in boot_rows],[0.025,0.975],method="linear")
        intervals[field] = {"lower":float(low),"upper":float(high)}
    headline = {"status":"PASS","units":"mg/dL","MSE_units":"(mg/dL)^2","point_estimates":summary,
        "external_evaluation_regime_contrasts":contrasts,"main_full_training_conditional_intervals":intervals,
        "EXT_SL_label":SL_LABEL,"CI_qualification":CI_LABEL,"restrictions":RESTRICTIONS,
        "prediction_lock_sha256":file_sha(OUT / LOCKS["fit_predict"]),"publication_conversion_performed":False}
    report = ["# OSF V32D4 wrist external replication", "", "EXT-PD: participant-disjoint unseen-participant evaluation.",
        "", SL_LABEL, "", CI_LABEL, "", "All values below are mg/dL. Sensitivities are descriptive only.", "",
        "Cohort 0: main; cohort 1: provenance exclusion. Budget 0: full; budget 1: matched 180. Regime 0: EXT-PD; regime 1: EXT-SL.", "",
        "Point estimates and intervals are the same stored quantities as headline_metrics.json; no extra calculations.", "",
        "```json", jb(headline).decode("utf-8").rstrip("\n"), "```", "", *RESTRICTIONS, "",
        "STOP. No figures or cross-project analysis authorized."]
    require(run.counts["model_fits"] == run.counts["preprocessing_fits"] == run.counts["outer_predictions"] == 0, "Evaluation operation boundary")
    run.publish({"patient_metrics.csv":cb("patient_metrics.csv",patient_rows),"headline_metrics.json":jb(headline),
        "bootstrap_draws.csv":cb("bootstrap_draws.csv",draw_rows),"bootstrap_results.csv":cb("bootstrap_results.csv",boot_rows),
        "replication_report.md":("\n".join(report)+"\n").encode("utf-8"),
        "evaluation_audit.json":jb({"status":"PASS","operations":run.counts,"prediction_lock_verified_before_targets":True,
                                    "bootstrap_unit":"participant","bootstrap_shared_draws":True,"redraws":0})})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", nargs="?", choices=tuple(STAGES), help="Separately authorized stage only")
    parser.add_argument("--authorized-source-sha256", help="Externally supplied independently audited source SHA-256")
    args = parser.parse_args(argv)
    if args.stage is None:
        print("INERT: supply a separately authorized stage. No inputs parsed or outputs created.")
        return 0
    if args.authorized_source_sha256 is None or re.fullmatch(r"[0-9a-f]{64}", args.authorized_source_sha256) is None:
        parser.error("Every stage requires --authorized-source-sha256 with exactly 64 lowercase hexadecimal characters")
    load_libraries()
    with threadpool_limits(limits=1):
        run = Run(args.stage, args.authorized_source_sha256)
        run.check_destination()
        run.verify_prior()
        functions = {"prepare":prepare,"splits":splits,"fit_predict":fit_predict,"evaluate":evaluate}
        functions[args.stage](run)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL CLOSED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
