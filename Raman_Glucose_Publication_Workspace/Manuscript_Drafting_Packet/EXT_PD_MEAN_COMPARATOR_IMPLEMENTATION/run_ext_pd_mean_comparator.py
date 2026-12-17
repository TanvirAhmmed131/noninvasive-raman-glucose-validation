"""Governed EXT-PD mean comparator. No work happens without --execute."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import decimal
import hashlib
import io
import json
import math
import os
import platform
import posixpath
import re
import stat
import sys
import tempfile
import types
from xml.parsers import expat
import zlib
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import xml.etree.ElementTree as ET
import xml.sax
from xml.sax.handler import ContentHandler, feature_namespaces, feature_external_ges, property_lexical_handler
import zipfile

ROOT = Path("C:/Users/admin/Desktop/Study")
WORKSPACE = ROOT / "Raman_Glucose_Publication_Workspace"
PROTOCOL = WORKSPACE / "Manuscript_Drafting_Packet/EXT_PD_MEAN_COMPARATOR_PROTOCOL_DRAFT.md"
PROTOCOL_PIN = "4d05464a69cd730011b11b0e0c0ad7fd11127633bcf08220ea19ebef42360d00"
RECORD_NAME = "pre_run_execution_record.md"
VERIFIER_NAME = "verify_ext_pd_mean_comparator.py"
RULES = ("primary_spectrum_weighted", "sensitivity_participant_weighted")
ENDPOINTS = ("PB_MAE", "PB_RMSE")
HEX = r"[a-f0-9]{64}"


class Blocked(Exception):
    """Messages are fixed and never contain workbook or archive payloads."""


def require(condition, message):
    if not condition:
        raise Blocked(message)


def ordinary(path, directory=False):
    for item in (path, *path.parents):
        info = item.lstat()
        require(not (getattr(info, "st_file_attributes", 0) & 0x400)
                and not stat.S_ISLNK(info.st_mode), "Reparse point or symlink refused.")
        wanted = stat.S_ISDIR if item != path or directory else stat.S_ISREG
        require(wanted(info.st_mode), "Unexpected file or directory type.")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record_fields(raw):
    require(not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw
            and raw.endswith(b"\n"), "Invalid pre-run record encoding.")
    lines = raw.decode("utf-8").splitlines()
    require(lines[:2] == ["# EXT-PD pre-run execution record", ""],
            "Invalid pre-run record heading.")
    schema = {
        "authorization": r"APPROVED_FOR_EXECUTION",
        "run_id": r"v[1-9][0-9]{0,5}",
        "protocol_revision": r"[A-Za-z0-9][A-Za-z0-9 ._()\-]{0,159}",
        "protocol_sha256": HEX,
        "runner_sha256": HEX,
        "verifier_sha256": HEX,
        "prior_runs_and_changes": r"[A-Za-z0-9][A-Za-z0-9 ._,:();+\-]{0,499}",
    }
    fields = {}
    for line in lines[2:]:
        key, sep, value = line.partition(": ")
        require(sep and key in schema and key not in fields
                and re.fullmatch(schema[key], value), "Invalid pre-run record fields.")
        fields[key] = value
    require(fields.keys() == schema.keys(), "Incomplete pre-run record.")
    return fields


@dataclass(frozen=True)
class Authorization:
    record: Path
    record_sha: str
    protocol: Path
    protocol_pin: str
    runner: Path
    verifier: Path

    def authenticate(self):
        require(self.record.name == RECORD_NAME and re.fullmatch(HEX, self.record_sha),
                "A pinned standalone pre-run record is required.")
        require(len({self.record, self.protocol, self.runner, self.verifier}) == 4,
                "Pre-run record must be a separate file.")
        try:
            ordinary(self.record)
        except FileNotFoundError:
            raise Blocked("Standalone pre-run record is missing.") from None
        raw = self.record.read_bytes()
        require(digest(raw) == self.record_sha, "Pre-run record SHA-256 mismatch.")
        fields = record_fields(raw)
        result = {}
        for role, path in (("protocol", self.protocol), ("runner", self.runner),
                           ("verifier", self.verifier)):
            ordinary(path)
            data = path.read_bytes()
            h = digest(data)
            require(h == fields[role + "_sha256"],
                    f"Authorized {role} SHA-256 mismatch.")
            if role == "protocol":
                require(h == self.protocol_pin, "Unsupported protocol revision digest.")
            result[role] = data
        return raw, fields, result


def load_verifier(auth):
    # Compile the authenticated bytes, not a cached import or a second unpinned read.
    _, _, sources = auth.authenticate()
    name = "_ext_pd_authenticated_verifier"
    mod = types.ModuleType(name)
    mod.__file__ = str(auth.verifier)
    sys.modules[name] = mod
    exec(compile(sources["verifier"], str(auth.verifier), "exec"), mod.__dict__)
    return mod

@dataclass
class RunnerInputs:
    cfg: object
    sources: dict
    archive_records: list
    member_record: tuple
    workbook_ids: dict
    eligible: set
    spectra: dict
    splits: dict
    tests: Counter
    headline: bytes


def runner_read(path):
    ordinary(path)
    return path.read_bytes()


def runner_json(raw):
    def build(pairs):
        data = dict(pairs)
        require(len(data) == len(pairs), "Duplicate JSON field.")
        return data

    def reject(_):
        raise Blocked("Nonfinite JSON token.")

    return json.loads(raw, object_pairs_hook=build, parse_constant=reject)


def runner_rows(raw, header):
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    require(rows.fieldnames == list(header), "Input CSV header mismatch.")
    for row in rows:
        require(None not in row and None not in row.values(), "Input CSV row shape mismatch.")
        yield row


def runner_int(token, zero=False):
    require(re.fullmatch(r"(?:0|[1-9][0-9]*)" if zero else r"[1-9][0-9]*", token),
            "Invalid manifest integer.")
    return int(token)


def runner_identity(row, keys):
    prefix = tuple(runner_int(row[k], zero=i < 3) for i, k in enumerate(keys[:5]))
    spectrum = row["spectrum_id"]
    require(re.fullmatch(r"[A-Za-z0-9_]+", spectrum), "Invalid spectrum identity.")
    return (*prefix, spectrum, runner_int(row["participant_id"]))


def runner_membership(cfg, schema, raw_part, raw_ret, raw_budget, raw_outer, raw_pred):
    all_ids, eligible = {}, set()
    for r in runner_rows(raw_part, schema.PARTICIPANTS):
        p = runner_int(r["participant_id"])
        expected = f"V{p}" + (" " if p == 25 else "")
        stamp = r["acquisition_date"]
        try:
            normalized = date.fromisoformat(stamp).isoformat()
        except ValueError:
            raise Blocked("Invalid manifest acquisition date.") from None
        require(p not in all_ids and r["original_id"] == expected
                and r["canonical_id"] == f"V{p}" and r["main"] in ("false", "true")
                and normalized == stamp, "Participant manifest identity or date mismatch.")
        all_ids[p] = (expected, stamp)
        if r["main"] == "true":
            eligible.add(p)
    require(set(all_ids) == set(range(1, 47)) and len(eligible) == cfg.n_participants,
            "Participant cohort coverage mismatch.")
    owner = {}
    for r in runner_rows(raw_ret, schema.RETAINED):
        require(r["main"] in ("false", "true"), "Invalid retained eligibility flag.")
        if r["main"] == "true":
            p, s = runner_int(r["participant_id"]), r["spectrum_id"]
            require(s not in owner and p in eligible and r["site"].casefold() == "wrist",
                    "Retained spectrum membership mismatch.")
            owner[s] = p
    require(len(owner) == cfg.n_spectra and set(owner.values()) == eligible,
            "Retained wrist cohort coverage mismatch.")

    def in_scope(r):
        return tuple(runner_int(r[k], True) for k in schema.KEY[:3]) == (0, 0, 0)

    fold_map = {}
    for r in runner_rows(raw_budget, schema.BUDGET):
        if not in_scope(r):
            continue
        k = runner_identity(r, schema.KEY)
        role = r["role"]
        require(role in ("train", "test") and owner.get(k[5]) == k[6],
                "Invalid budget role or spectrum ownership.")
        assignments = fold_map.setdefault(k[3:5], {})
        require(k not in assignments or assignments[k] == role,
                "Training/test participant or spectrum overlap.")
        require(k not in assignments, "Duplicate budget identity.")
        assignments[k] = role
    require(set(fold_map) == {(r, f) for r in cfg.repetitions for f in cfg.folds},
            "Outer split grid mismatch.")
    splits, test_keys = {}, []
    for fold, assignment in sorted(fold_map.items()):
        train = tuple(k for k, role in assignment.items() if role == "train")
        test = tuple(k for k, role in assignment.items() if role == "test")
        train_ids = {k[6] for k in train}
        test_ids = {k[6] for k in test}
        require(not (train_ids & test_ids)
                and not ({k[5] for k in train} & {k[5] for k in test}),
                "Training/test participant or spectrum overlap.")
        require(len(train_ids) == cfg.train_participants and len(test_ids) == cfg.test_participants
                and Counter(k[5] for k in assignment) == Counter(owner.keys()),
                "Split ownership or count mismatch.")
        splits[fold] = train, test
        test_keys.extend(test)
    outer_keys = []
    for r in runner_rows(raw_outer, schema.OUTER):
        r["budget"] = "0"
        if in_scope(r):
            require(r["role"] in ("train", "test"), "Invalid outer role.")
            if r["role"] == "test":
                outer_keys.append(runner_identity(r, schema.KEY))
    with io.BytesIO(raw_pred) as stream:
        require(stream.readline().rstrip(b"\r\n") == ",".join(schema.ORIGINAL_PRED).encode(),
                "Original prediction header mismatch.")
        pred_keys = []
        for line in stream:
            prefix = line.split(b",", 7)
            require(len(prefix) == 8, "Original prediction identity prefix missing.")
            r = {k: x.decode("ascii") for k, x in zip(schema.KEY, prefix[:7])}
            if in_scope(r):
                pred_keys.append(runner_identity(r, schema.KEY))
    require(sorted(test_keys) == sorted(outer_keys) == sorted(pred_keys)
            and len(test_keys) == cfg.prediction_count, "Budget, outer and original prediction identities differ.")
    require(all(sorted(k[5] for k in test_keys if k[3] == rep) == sorted(owner)
                for rep in cfg.repetitions), "Repetition test identities differ.")
    return all_ids, eligible, owner, splits, Counter(test_keys)


def load_runner_inputs(cfg, schema, protocol):
    text = protocol.decode("utf-8")
    region = text.split("### Consulted files and governing SHA-256 digests\n")
    require(len(region) == 2, "Protocol authority section missing.")
    body = region[1].split("### Open gates and unverified dependencies")[0]
    rows = re.findall(r"^- \x60([^\x60]+)\x60 — \x60([0-9a-f]{64})\x60\.", body, flags=re.M)
    pins = {Path(path): value for path, value in rows}
    require(len(rows) == len(pins) == 20, "Protocol authority membership mismatch.")
    p, w = cfg.project, cfg.workspace
    e = p / schema.E
    used = {}

    def from_lock(ledger, raw, target):
        suffix = "  " + target.relative_to(p).as_posix()
        selected = [(line_no, line[:64]) for line_no, line in enumerate(raw.decode().splitlines(), 1)
                    if line[64:] == suffix and re.fullmatch(HEX, line[:64])]
        require(len(selected) == 1, "Missing or duplicate governed lock member.")
        i, h = selected[0]
        return ledger, i, h

    def take(f, *bindings):
        require(f in pins, "Source missing from authenticated protocol.")
        raw = runner_read(f)
        require(digest(raw) == pins[f] and all(h == pins[f] for _, _, h in bindings),
                "Governed input SHA-256 mismatch.")
        used[f] = {"sha256": pins[f], "authorities": [
            {"path": str(path), "line": line} for path, line, _ in bindings
        ] or [{"locator": "Exact path in the authenticated protocol; request pin"}]}
        return raw

    lr, lp, ls, la = [e / x for x in ("results_lock.sha256", "prediction_lock.sha256",
                                       "split_lock.sha256", "preparation_lock.sha256")]
    results = take(lr)
    preds = take(lp, from_lock(lr, results, lp))
    split = take(ls, from_lock(lp, preds, ls))
    prep = take(la, from_lock(ls, split, la))
    ix = w / schema.INDEX
    idx = take(ix).decode().splitlines()

    def from_index(target):
        prefix = "| \x60" + str(target) + "\x60 | "
        matches = [(i, line[len(prefix):].split(" | ")) for i, line in enumerate(idx, 1)
                   if line.startswith(prefix)]
        require(len(matches) == 1, "Missing or duplicate exact source-index entry.")
        i, fields = matches[0]
        require(len(fields) >= 3 and fields[0].isdigit() and
                re.fullmatch("\x60" + HEX + "\x60", fields[1]), "Invalid source-index digest.")
        return ix, i, fields[1][1:-1]

    take(w / schema.PHASE_A, from_index(w / schema.PHASE_A))
    take(w / schema.TABLE5)
    take(w / schema.DRAFT4)
    head = e / "headline_metrics.json"
    headline = take(head, from_lock(lr, results, head), from_index(head))
    report = e / "replication_report.md"
    take(report, from_lock(lr, results, report))
    for part in (schema.PART_A, schema.PART_B, schema.ENGINE):
        f = p / part
        take(f, from_lock(ls, split, f))

    def member(name, sidecar, raw):
        return take(e / name, from_lock(sidecar, raw, e / name))

    original = member("outer_predictions_reference_free.csv", lp, preds)
    outer = member("outer_split_manifest.csv", ls, split)
    budget = member("training_budget_manifest.csv", ls, split)
    part = member("participant_manifest.csv", la, prep)
    ret = member("retained_spectra_manifest.csv", la, prep)
    inventory = member("source_inventory.csv", la, prep)
    registry = runner_json(member("candidate_registry.json", la, prep))
    require({item["family"] for item in registry["candidates"]} == {"Ridge", "PLS"}
            and used.keys() == pins.keys(), "Governed source membership mismatch.")
    archive_records = []
    for sidecar, raw in ((lr, results), (lp, preds), (ls, split), (la, prep)):
        src, line, h = from_lock(sidecar, raw, p / schema.ARCHIVE)
        require(h == cfg.archive_sha, "Archive ledger SHA-256 mismatch.")
        archive_records.append({"path": str(src), "line": line})
    head_line, _, remainder = inventory.partition(b"\n")
    inv_cols = ("member_path", "bytes", "sha256", "role", "spectrum_id")
    require(head_line.rstrip(b"\r") == ",".join(inv_cols).encode(), "Inventory schema mismatch.")
    match = [(i, l) for i, l in enumerate(io.BytesIO(remainder), 2)
             if l.startswith((b"Volunteers_information.xlsx,", b'"Volunteers_information.xlsx",'))]
    require(len(match) == 1, "Reference inventory member not unique.")
    no, found = match[0]
    row, = runner_rows(head_line + b"\n" + found, inv_cols)
    require(row["member_path"] == schema.MEMBER and row["role"] == "reference_mapping"
            and row["sha256"] == cfg.member_sha, "Reference inventory binding mismatch.")
    return RunnerInputs(cfg, used, archive_records, (no, runner_int(row["bytes"])),
                        *runner_membership(cfg, schema, part, ret, budget, outer, original),
                        headline)


def runner_original(inp):
    meta = runner_json(inp.headline)
    row = meta["point_estimates"]["0:0:0"]
    dimensions = dict(cohort=0, budget=0, regime=0, participants=inp.cfg.n_participants,
                      retained_spectra=inp.cfg.n_spectra)
    require(meta["units"] == "mg/dL" and all(type(row[k]) is int and row[k] == v
                                           for k, v in dimensions.items()),
            "Original headline scope mismatch.")
    a, b = (row[k] for k in ENDPOINTS)
    require(all(type(x) in (int, float) and math.isfinite(x) for x in (a, b)),
            "Invalid original headline value.")
    return {"PB_MAE": float(a), "PB_RMSE": float(b)}


def runner_original_binding(inp, schema):
    path = inp.cfg.project / schema.E / "headline_metrics.json"
    return {"path": str(path), "sha256": inp.sources[path]["sha256"],
            "keys": {key: f"/point_estimates/0:0:0/{key}" for key in ENDPOINTS}}

SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
DOCREL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKGREL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def runner_zip_info(z, path):
    hit = [entry for entry in z.infolist() if entry.filename == path and not entry.is_dir()]
    require(len(hit) == 1, "Required ZIP member not unique.")
    return hit[0]


def runner_xml(z, path):
    raw = z.read(runner_zip_info(z, path))
    require(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "XML declarations refused.")
    return ET.fromstring(raw)


class WorksheetProjection(ContentHandler):
    """SAX projection. Only accepted cell tokens reach application storage."""

    def __init__(self, choose, deliver, trace):
        super().__init__()
        self.choose, self.deliver, self.trace = choose, deliver, trace
        self.path = []
        self.row, self.last = 0, 0
        self.cols, self.cells = set(), {}
        self.cell = None

    def startDTD(self, *_):
        raise Blocked("Worksheet XML declarations refused.")

    def endDTD(self): pass
    def comment(self, _): pass
    def startCDATA(self): pass
    def endCDATA(self): pass

    def startElementNS(self, name, _, attrs):
        uri, local = name
        self.path.append(local if uri == SHEET_NS else "")
        if self.path[-2:] == ["sheetData", "row"]:
            self.row = runner_int(attrs.get((None, "r"), ""))
            require(self.row > self.last, "Duplicate or out-of-order worksheet row.")
            self.last, self.cols, self.cells = self.row, set(), {}
        if self.path[-2:] == ["row", "c"] and self.row:
            address = re.fullmatch(r"([A-Z]+)([1-9][0-9]*)", attrs.get((None, "r"), ""))
            require(address and int(address[2]) == self.row and address[1] not in self.cols,
                    "Duplicate or mismatched worksheet cell.")
            col = address[1]
            self.cols.add(col)
            if self.choose(self.row, col):
                self.cell = [attrs.get((None, "t"), "n"), attrs.get((None, "s"), "0"),
                             [], [], False, False, col, False]
        if self.cell is not None and self.path[-2:] == ["c", "f"]:
            self.cell[4] = True
        if self.cell is not None and (self.path[-2:] == ["c", "v"] or self.path[-2:] == ["c", "is"]):
            require(not self.cell[5], "Duplicate workbook cell value.")
            self.cell[5] = True

    def characters(self, content):
        if self.cell is None:
            return
        if self.path[-2:] == ["c", "v"]:
            if not self.cell[7]:
                self.trace(self.row, self.cell[6])
                self.cell[7] = True
            self.cell[2].append(content)
        elif self.path[-3:] == ["c", "is", "t"] or self.path[-4:] == ["c", "is", "r", "t"]:
            if not self.cell[7]:
                self.trace(self.row, self.cell[6])
                self.cell[7] = True
            self.cell[3].append(content)

    def endElementNS(self, _name, _qname):
        if self.path[-2:] == ["row", "c"] and self.cell is not None:
            self.cells[self.cell[6]] = (self.cell[0], self.cell[1], "".join(self.cell[2]),
                                         "".join(self.cell[3]), self.cell[4], self.cell[5])
            self.cell = None
        if self.path[-2:] == ["sheetData", "row"]:
            self.deliver(self.row, self.cells)
            self.row = 0
        self.path.pop()


class SharedStringProjection(ContentHandler):
    def __init__(self, index):
        super().__init__()
        self.index, self.position = index, -1
        self.parts, self.path = [], []
        self.found = False

    def startElementNS(self, name, _, attrs):
        self.path.append(name[1] if name[0] == SHEET_NS else "")
        if self.path == ["sst", "si"]:
            self.position += 1
            self.found |= self.position == self.index

    def endElementNS(self, *_):
        self.path.pop()

    def characters(self, content):
        if self.position == self.index and self.path in (
                ["sst", "si", "t"], ["sst", "si", "r", "t"]):
            self.parts.append(content)

    startDTD = WorksheetProjection.startDTD
    endDTD = WorksheetProjection.endDTD
    comment = WorksheetProjection.comment
    startCDATA = WorksheetProjection.startCDATA
    endCDATA = WorksheetProjection.endCDATA


class RunnerWorkbook:
    def __init__(self, data, expected, schema):
        self.data, self.expected, self.schema = data, expected, schema
        self.trace = lambda event, pid: None
        self.mapping, self.strings = {}, {}
        self.numfmts, self.custom = [], {}
        self.header_ok = False
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            ns = "{" + SHEET_NS + "}"
            doc = runner_xml(z, "xl/workbook.xml")
            props = doc.find(ns + "workbookPr")
            flag = props.get("date1904", "0") if props is not None else "0"
            require(flag in {"1", "0", "true", "false"}, "Invalid workbook date system.")
            self.uses_1904 = flag in {"1", "true"}
            group = doc.find(ns + "sheets")
            sheets = [] if group is None else [
                elem.get("{" + DOCREL_NS + "}id") for elem in group
                if elem.tag == ns + "sheet" and elem.get("name") == "Volunteers data"
            ]
            require(len(sheets) == 1 and sheets[0], "Wrong workbook sheet.")
            rels = runner_xml(z, "xl/_rels/workbook.xml.rels")
            links = [r for r in rels if r.tag == "{" + PKGREL_NS + "}Relationship"
                     and r.get("Id") == sheets[0]]
            require(len(links) == 1 and links[0].get("Type") == DOCREL_NS + "/worksheet"
                    and links[0].get("TargetMode", "Internal") == "Internal",
                    "Invalid worksheet relationship.")
            target = links[0].get("Target", "")
            require(target and ".." not in target.split("/") and "\\" not in target,
                    "Invalid worksheet relationship target.")
            target = target[1:] if target.startswith("/") else posixpath.join("xl", target)
            require(re.fullmatch(r"xl/worksheets/[A-Za-z0-9_.-]+\.xml", target),
                    "Unsupported worksheet relationship target.")
            self.sheet = target
            if "xl/styles.xml" in z.namelist():
                style = runner_xml(z, "xl/styles.xml")
                custom = style.find(ns + "numFmts")
                xfs = style.find(ns + "cellXfs")
                if custom is not None:
                    for el in custom:
                        if el.tag == ns + "numFmt":
                            k = runner_int(el.get("numFmtId", ""), True)
                            require(k not in self.custom and el.get("formatCode"),
                                    "Invalid workbook number format.")
                            self.custom[k] = el.get("formatCode")
                if xfs is not None:
                    self.numfmts = [runner_int(x.get("numFmtId", "0"), True) for x in xfs
                                   if x.tag == ns + "xf"]
            self.project(z, lambda row, col: col in ("ABCD" if row == 1 else "AB"),
                         lambda row, cells: self.map_row(z, row, cells))
        require(self.header_ok, "Wrong workbook header.")
        require(self.mapping.keys() == expected.keys() == set(range(1, 47)),
                "Missing workbook ID within 1–46.")

    def project(self, z, choose, deliver, trace=lambda *_: None):
        self.parse(z, self.sheet, WorksheetProjection(choose, deliver, trace))

    @staticmethod
    def parse(z, name, handler):
        parser = xml.sax.make_parser()
        parser.setFeature(feature_namespaces, True)
        parser.setFeature(feature_external_ges, False)
        parser.setContentHandler(handler)
        parser.setProperty(property_lexical_handler, handler)
        with z.open(runner_zip_info(z, name)) as stream:
            parser.parse(stream)

    def string(self, z, cell):
        if cell is None or not (cell[4] or cell[5]):
            return None
        kind, _, scalar, inline, formula, _ = cell
        require(not formula, "Formula in workbook identity or header.")
        if kind == "inlineStr":
            return inline
        if kind == "str":
            return scalar
        require(kind == "s", "Workbook identity or header must be text.")
        index = runner_int(scalar, True)
        if index not in self.strings:
            proj = SharedStringProjection(index)
            self.parse(z, "xl/sharedStrings.xml", proj)
            require(proj.found, "Workbook string index missing.")
            # Match the original openpyxl shared-string decoding, not inline strings.
            self.strings[index] = "".join(proj.parts).replace("x005F_", "")
        return self.strings[index]

    def number_format(self, style):
        from openpyxl.styles.numbers import BUILTIN_FORMATS
        i = runner_int(style, True)
        require(i == 0 or i < len(self.numfmts), "Workbook cell style out of range.")
        fid = self.numfmts[i] if i < len(self.numfmts) else 0
        return self.custom.get(fid, BUILTIN_FORMATS.get(fid, ""))

    def acquisition(self, cell):
        from openpyxl.styles.numbers import is_date_format, is_timedelta_format
        from openpyxl.utils.datetime import MAC_EPOCH, WINDOWS_EPOCH, from_excel, from_ISO8601
        require(cell is not None and not cell[4] and cell[2], "Missing or invalid workbook acquisition date.")
        kind, style, token = cell[:3]
        try:
            if kind == "d":
                require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?)?", token),
                        "Invalid workbook ISO acquisition date.")
                parsed = from_ISO8601(token)
            else:
                require(kind == "n", "Invalid workbook acquisition date type.")
                fmt = self.number_format(style)
                require(is_date_format(fmt) and not is_timedelta_format(fmt),
                        "Workbook acquisition serial lacks a date format.")
                numeric = float(token)
                require(math.isfinite(numeric), "Invalid workbook acquisition serial.")
                parsed = from_excel(numeric, epoch=MAC_EPOCH if self.uses_1904 else WINDOWS_EPOCH)
        except (ValueError, OverflowError):
            raise Blocked("Invalid workbook acquisition date.") from None
        require(isinstance(parsed, date), "Workbook acquisition cell has no calendar date.")
        return (parsed.date() if isinstance(parsed, datetime) else parsed).isoformat()

    def map_row(self, z, row, cells):
        if row == 1:
            require(tuple(self.string(z, cells.get(c)) for c in "ABCD") == self.schema.SCHEMA,
                    "Wrong workbook header.")
            self.header_ok = True
            return
        src = self.string(z, cells.get("B"))
        if src is None:
            require("A" not in cells or not (cells["A"][4] or cells["A"][5]),
                    "Unmapped workbook row.")
            return
        canonical = "V25" if src == "V25 " else src
        require(re.fullmatch(r"V[1-9][0-9]*", canonical), "Noncanonical workbook ID.")
        p = int(canonical[1:])
        require(p not in self.mapping, "Duplicate workbook ID.")
        require(p in self.expected and self.expected[p][0] == src, "Unexpected workbook ID or alias.")
        require(self.acquisition(cells.get("A")) == self.expected[p][1],
                "Workbook acquisition date differs from manifest.")
        self.mapping[p] = row

    def references(self, allowed):
        from openpyxl.styles.numbers import is_date_format
        require(allowed and set(allowed) <= self.mapping.keys(), "Invalid reference access scope.")
        by_row = {self.mapping[p]: p for p in allowed}
        targets = {}

        def consume(row, cells):
            if row not in by_row:
                return
            p = by_row[row]
            cell = cells.get("C")
            require(cell is not None and (cell[4] or cell[5]), "Missing reference.")
            require(not cell[4], "Formula reference.")
            require(cell[0] == "n" and not is_date_format(self.number_format(cell[1])) and re.fullmatch(
                r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", cell[2]),
                "Nonnumeric reference.")
            self.trace("convert", p)
            value = float(cell[2])
            require(math.isfinite(value), "Nonfinite reference.")
            targets[p] = value

        with zipfile.ZipFile(io.BytesIO(self.data)) as z:
            self.project(z, lambda row, col: row in by_row and col == "C", consume,
                         lambda row, col: self.trace("capture", by_row[row]))
        require(targets.keys() == set(allowed), "Missing authorized reference.")
        return targets


def runner_archive_hash(stream):
    hashed = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        hashed.update(chunk)
    return hashed.hexdigest()


def open_runner_book(auth, inputs, schema):
    auth.authenticate()
    path = inputs.cfg.project / schema.ARCHIVE
    ordinary(path)
    with path.open("rb") as stream:
        old = os.fstat(stream.fileno())
        require(runner_archive_hash(stream) == inputs.cfg.archive_sha, "Archive SHA-256 mismatch.")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            info = runner_zip_info(archive, schema.MEMBER)
            require(info.file_size == inputs.member_record[1], "Workbook member size mismatch.")
            data = archive.read(info)
        new = os.fstat(stream.fileno())
        require((old.st_size, old.st_mtime_ns) == (new.st_size, new.st_mtime_ns)
                and len(data) == inputs.member_record[1]
                and digest(data) == inputs.cfg.member_sha, "Workbook member SHA-256 mismatch.")
    return RunnerWorkbook(data, inputs.workbook_ids, schema)


def runner_eval_gate(stage, inp, schema, expected):
    ledger = stage / "prediction_checksums.sha256"
    require(ledger.is_file(), "Prediction checksum record missing.")
    files = {schema.prediction_name(rule): runner_read(stage / schema.prediction_name(rule))
             for rule in RULES}
    require(runner_read(ledger) == schema.checksums(files), "Prediction checksums mismatch.")
    require(files == expected, "Prediction bytes changed since independent checks.")
    preds = {}
    for rule in RULES:
        raw = files[schema.prediction_name(rule)]
        require(not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"),
                "Noncanonical prediction encoding.")
        series = {}
        for row in runner_rows(raw, schema.PRED):
            key = runner_identity(row, schema.KEY)
            require(key not in series, "Duplicate prediction identity.")
            n = float(row["prediction_mg_dL"])
            require(math.isfinite(n), "Nonfinite prediction.")
            series[key] = n
        require(Counter(series.keys()) == inp.tests and list(series) == sorted(series),
                "Missing, extra or mismatched prediction identity.")
        preds[rule] = series
    return preds, files


def arithmetic_mean(values):
    values = list(values)
    require(bool(values), "Empty mean.")
    result = sum(values, 0.0) / len(values)
    require(math.isfinite(result), "Nonfinite arithmetic.")
    return result


def training_constants(rows, refs):
    require(set(refs) == {key[-1] for key in rows}, "Wrong training references.")
    primary = arithmetic_mean(refs[k[-1]] for k in sorted(rows, key=lambda k: k[-2]))
    sensitivity = arithmetic_mean(refs[pid] for pid in sorted(refs))
    return dict(zip(RULES, (primary, sensitivity)))


def predictions(inputs, book):
    result = {rule: {} for rule in RULES}
    for split in sorted(inputs.splits):
        train, test = inputs.splits[split]
        ids = {k[-1] for k in train}
        require(ids.isdisjoint(k[-1] for k in test), "Own-fold participant overlap.")
        constants = training_constants(train, book.references(ids))
        for rule in RULES:
            for key in test:
                require(key not in result[rule], "Duplicate prediction identity.")
                result[rule][key] = constants[rule]
    return result


def participant_scores(pred, refs):
    by_pid = {p: [[], []] for p in refs}
    for key, value in sorted(pred.items(), key=lambda pair: (
            pair[0][-1], pair[0][3], pair[0][4], pair[0][-2])):
        pid = key[-1]
        residual = value - refs[pid]
        by_pid[pid][0].append(abs(residual))
        by_pid[pid][1].append(residual * residual)
    result = {pid: (len(a), arithmetic_mean(a), arithmetic_mean(s))
              for pid, (a, s) in sorted(by_pid.items())}
    return result, {"PB_MAE": arithmetic_mean(row[1] for row in result.values()),
                    "PB_RMSE": math.sqrt(arithmetic_mean(row[2] for row in result.values()))}


def display(x, mmol=False):
    value = float(x) / 18.0 if mmol else float(x)
    require(math.isfinite(value), "Nonfinite display value.")
    return str(Decimal(repr(float(value))).quantize(
        Decimal("0.001" if mmol else "0.01"), rounding=ROUND_HALF_UP))


def compare(original, endpoints):
    result = {}
    for endpoint in ENDPOINTS:
        a, b = original[endpoint], endpoints[endpoint]
        diff = a - b
        result[endpoint] = {"original_mg_dL": a, "comparator_mg_dL": b,
                            "original_minus_comparator_mg_dL": diff}
        require(math.isfinite(diff), "Nonfinite difference.")
    return result


def report_bytes(checked_comparison, rec):
    comparison = runner_json(checked_comparison)["rules"]
    lines = ["# EXT-PD training-mean comparison", "",
             "Post hoc and descriptive; historical EXT-PD is the reference.",
             "Positive differences indicate higher observed original error.",
             "Prior runs and protocol changes: " + rec["prior_runs_and_changes"], "",
             "Each participant may supply a development target in the other four folds "
             "of a repetition. The exclusion is for the prediction's own test fold; "
             "there is no global outcome blinding.", "",
             "| Rule | Endpoint | Original mg/dL | Comparator mg/dL | Original minus comparator mg/dL |",
             "|---|---|---:|---:|---:|"]
    for rule in RULES:
        for endpoint in ENDPOINTS:
            row = comparison[rule][endpoint]
            lines.append(f"| {rule} | {endpoint} | "
                         + " | ".join(display(row[k]) for k in (
                             "original_mg_dL", "comparator_mg_dL",
                             "original_minus_comparator_mg_dL")) + " |")
    return ("\n".join(lines) + "\n").encode("utf-8")


def runner_recheck(inp, schema):
    for path, metadata in inp.sources.items():
        require(digest(runner_read(path)) == metadata["sha256"], "Consulted input SHA-256 changed.")
    archive = inp.cfg.project / schema.ARCHIVE
    ordinary(archive)
    with archive.open("rb") as stream:
        require(runner_archive_hash(stream) == inp.cfg.archive_sha, "Archive SHA-256 changed.")


def run(auth, settings_factory, observe=lambda stage, path: None):
    # settings_factory and observe are in-process test seams, never CLI arguments.
    require(sys.float_info.mant_dig == 53 and sys.float_info.radix == 2
            and sys.float_info.max_exp == 1024, "IEEE-754 binary64 is required.")
    raw, rec, sources = auth.authenticate()
    v = load_verifier(auth)
    cfg = settings_factory(v)
    ordinary(cfg.output_parent, directory=True)
    final = cfg.output_parent / ("EXT_PD_Training_Mean_Baseline_PostHoc_" + rec["run_id"])
    require(not os.path.lexists(final), "Output destination already exists.")
    inputs = load_runner_inputs(cfg, v, sources["protocol"])
    observe("identity_only_complete", final)
    stage = Path(tempfile.mkdtemp(prefix=".extpd-", dir=cfg.output_parent))
    v.write(stage / RECORD_NAME, raw)
    observe("before_training_archive", stage)
    book = open_runner_book(auth, inputs, v)
    pred = predictions(inputs, book)
    del book
    for rule in RULES:
        v.write(stage / v.prediction_name(rule),
                v.prediction_bytes(pred[rule]))
    del pred
    observe("predictions_written", stage)
    # Verifier reauthenticates sources and constructs constants independently.
    auth.authenticate()
    checked = v.verify_predictions(auth, cfg, stage)
    observe("independent_prediction_checks_passed", stage)
    require(checked == v.read_prediction_files(stage),
            "Predictions changed after independent checks.")
    v.write(stage / "prediction_checksums.sha256", v.checksums(checked))
    observe("prediction_checksums_written", stage)
    runner_eval_gate(stage, inputs, v, checked)
    observe("before_evaluation_archive", stage)
    locked, scored_prediction_files = runner_eval_gate(stage, inputs, v, checked)
    book = open_runner_book(auth, inputs, v)
    refs = book.references(set(inputs.eligible))
    del book
    original = runner_original(inputs)
    all_participants, comparison = {}, {}
    for rule in RULES:
        all_participants[rule], endpoints = participant_scores(locked[rule], refs)
        comparison[rule] = compare(original, endpoints)
    del refs
    v.write(stage / "participant_metrics.csv", v.participant_bytes(all_participants))
    comparison_doc = {
        "analysis_keys": {"cohort": 0, "budget": 0, "regime": 0},
        "units": "mg/dL", "design": "post hoc descriptive",
        "difference_direction": "original EXT-PD minus comparator",
        "original_binding": runner_original_binding(inputs, v),
        "rules": comparison,
    }
    v.write_json(stage / "comparison_results.json", comparison_doc)
    observe("results_written", stage)
    auth.authenticate()
    verified, verified_scores = v.verify_scores(auth, cfg, stage, checked)
    observe("independent_score_checks_passed", stage)
    require(scored_prediction_files == v.read_prediction_files(stage),
            "Predictions changed since scoring.")
    checked_artifacts = {**checked, **verified_scores,
                         RECORD_NAME: raw, "prediction_checksums.sha256": v.checksums(checked)}
    checked_artifacts["verification.json"] = v.write_json(stage / "verification.json", verified)
    checked_artifacts["source_manifest.json"] = v.write_json(
        stage / "source_manifest.json", v.provenance(inputs, auth, rec))
    import openpyxl
    checked_artifacts["environment.json"] = v.write_json(stage / "environment.json", {
        "python": sys.version, "executable": sys.executable,
        "platform": platform.platform(), "openpyxl_date_utilities": openpyxl.__version__,
        "expat": expat.EXPAT_VERSION, "zlib_runtime": zlib.ZLIB_RUNTIME_VERSION,
        "libmpdec": decimal.__libmpdec_version__,
    })
    report = report_bytes(verified_scores["comparison_results.json"], rec)
    checked_artifacts["comparison_report.md"] = v.write(stage / "comparison_report.md", report)
    observe("report_written", stage)
    auth.authenticate()
    runner_recheck(inputs, v)
    v.verify_package(stage, final, checked_artifacts)
    observe("package_checksums_written", stage)
    # Windows os.rename refuses an existing destination. Never use replace.
    require(os.name == "nt", "No-overwrite promotion is supported on Windows only.")
    ordinary(cfg.output_parent, directory=True)
    require(not os.path.lexists(final), "Output destination already exists.")
    v.check_package_bytes(stage, checked_artifacts, final_record=True)
    os.rename(stage, final)
    return final


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--pre-run-record", type=Path)
    parser.add_argument("--record-sha256")
    args = parser.parse_args(argv)
    if not args.execute:
        parser.exit(0, "Inert: no --execute.\n")
    if args.pre_run_record is None or not args.record_sha256:
        parser.error("--execute requires --pre-run-record and --record-sha256")
    runner = Path(__file__).absolute()
    auth = Authorization(args.pre_run_record.absolute(), args.record_sha256, PROTOCOL,
                         PROTOCOL_PIN, runner, runner.with_name(VERIFIER_NAME))
    try:
        out = run(auth, lambda v: v.production_settings(ROOT, WORKSPACE))
    except Blocked as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        verifier = sys.modules.get("_ext_pd_authenticated_verifier")
        rejected = getattr(verifier, "Rejected", ())
        if isinstance(error, rejected):
            print(f"STOP: {error}", file=sys.stderr)
            return 1
        # Never propagate external archive filenames, cells, or CSV payloads.
        print("STOP: validation, execution or publication failed; no successful commit.",
              file=sys.stderr)
        return 1
    print(f"COMPLETE: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
