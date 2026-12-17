"""Independent EXT-PD arithmetic and verification; not a standalone execution CLI."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import xml.etree.ElementTree as ET
from xml.parsers import expat
import zipfile

from openpyxl.styles.numbers import BUILTIN_FORMATS, is_date_format, is_timedelta_format
from openpyxl.utils.datetime import MAC_EPOCH, WINDOWS_EPOCH, from_excel, from_ISO8601

E = "08_external_replication/OSF_V32D4_wrist_replication_v1"
ARCHIVE = "08_external_replication/v32d4-osfstorage-archive.zip"
PART_A = "02_audit/external_replication_osf_v32d4_wrist_protocol.md"
PART_B = "02_audit/external_replication_osf_v32d4_wrist_protocol_part_b.md"
ENGINE = "03_scripts/external_replication_osf_v32d4_wrist_engine.py"
INDEX = "Manuscript_Drafting_Packet/MANUSCRIPT_SOURCE_INDEX.md"
TABLE5 = "Manuscript_Drafting_Packet/TABLE_5_WORKING_COPY.md"
DRAFT4 = "Manuscript_Drafts/Raman_Glucose_Journal_Neutral_Working_Draft_04.md"
PHASE_A = "Publication_Audits/Phase_A_Training_Mean_Baseline_PostHoc_v1/protocol.md"
MEMBER = "Volunteers_information.xlsx"
KEY = ("cohort", "budget", "regime", "repetition", "outer_fold", "spectrum_id", "participant_id")
ORIGINAL_PRED = KEY + ("candidate_id", "prediction_mg_dL", "preprocessing_state_sha256",
                       "model_state_sha256", "split_lock_sha256")
PRED = KEY + ("prediction_mg_dL",)
BUDGET = KEY + ("role", "rng_key")
OUTER = tuple(k for k in KEY if k != "budget") + ("role", "rng_key")
PARTICIPANTS = ("participant_id", "original_id", "canonical_id", "alias_rule",
                "acquisition_date", "main", "provenance_exclusion", "exclusion_reason")
RETAINED = ("spectrum_id", "participant_id", "site", "acquisition", "source_sha256",
            "numeric_sha256", "main", "provenance_exclusion")
RULES = ("primary_spectrum_weighted", "sensitivity_participant_weighted")
ENDPOINTS = ("PB_MAE", "PB_RMSE")
ID_KEYS = {"cohort": 0, "budget": 0, "regime": 0}
METRICS = ("rule", "participant_id", "prediction_count", "MAE_mg_dL", "MSE_mg_dL_squared")
SHA = r"[0-9a-f]{64}"
SCHEMA = ("Acquisition date ", "ID", "Glucose (mg/dL)", "HbA1c (%)")


class Rejected(ValueError):
    """Fixed, non-sensitive diagnostic."""


def check(test, msg):
    if not test:
        raise Rejected(msg)


@dataclass(frozen=True)
class Settings:
    project: Path
    workspace: Path
    output_parent: Path
    repetitions: tuple
    folds: tuple
    n_participants: int
    n_spectra: int
    train_participants: int
    test_participants: int
    prediction_count: int
    archive_sha: str
    member_sha: str


def production_settings(study, workspace):
    return Settings(
        study / "Raman_Glucose_Project", workspace, workspace / "Publication_Audits",
        (1, 2, 3, 4, 5), (1, 2, 3, 4, 5), 45, 353, 36, 9, 1765,
        "86489c192f4df44171b61c2a94a973da5396e83d0656204a0f43688b1c954535",
        "dd2af9907797ef555697789e207148ca2efc9e5c23d6192465eceeae2608fce4",
    )


def hash_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_stream(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def regular(path):
    for f in (path, *path.parents):
        info = f.lstat()
        check(not (getattr(info, "st_file_attributes", 0) & 0x400)
              and not stat.S_ISLNK(info.st_mode)
              and (stat.S_ISREG(info.st_mode) if f == path else stat.S_ISDIR(info.st_mode)),
              "Unexpected file, directory or reparse point.")


def read(path):
    regular(path)
    return path.read_bytes()


def unique_dict(pairs):
    result = {}
    for k, v in pairs:
        check(k not in result, "Duplicate JSON key.")
        result[k] = v
    return result


def bad_json_constant(_):
    raise Rejected("Nonfinite JSON token.")


def json_data(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_dict,
                      parse_constant=bad_json_constant)


def csv_rows(raw, fields):
    rr = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    check(tuple(next(rr, ())) == fields, "CSV schema mismatch.")
    for row in rr:
        check(len(row) == len(fields), "CSV row shape mismatch.")
        yield dict(zip(fields, row))


def ledger_entry(raw, relative):
    matches = [(i, m[1]) for i, line in enumerate(raw.decode().splitlines(), 1)
               if (m := re.fullmatch(r"([0-9a-f]{64})  (.+)", line)) and m[2] == relative]
    check(len(matches) == 1, "Missing or duplicate governed lock member.")
    return matches[0]


def index_entry(raw, path):
    matches = [(i, m[2]) for i, line in enumerate(raw.decode().splitlines(), 1)
               if (m := re.match(r"^\| \x60([^\x60]+)\x60 \| \d+ \| \x60([0-9a-f]{64})\x60 \|", line))
               and m[1] == str(path)]
    check(len(matches) == 1, "Missing or duplicate exact source-index entry.")
    return matches[0]


def protocol_pins(raw):
    text = raw.decode("utf-8")
    section = text.split("### Consulted files and governing SHA-256 digests\n")
    check(len(section) == 2, "Protocol authority section missing.")
    tail = section[1].split("### Open gates and unverified dependencies")[0]
    pairs = [(m[1], m[2]) for l in tail.splitlines()
             if (m := re.match(r"^- \x60([^\x60]+)\x60 — \x60([0-9a-f]{64})\x60\.", l))]
    check(len(pairs) == len({p[0] for p in pairs}) == 20, "Protocol authority membership mismatch.")
    return {Path(p): h for p, h in pairs}


def reference_member(raw, expected):
    stream = io.BytesIO(raw)
    header = stream.readline().rstrip(b"\r\n")
    check(header == b"member_path,bytes,sha256,role,spectrum_id", "Inventory schema mismatch.")
    rows = [(i, line) for i, line in enumerate(stream, 2)
            if line.startswith(b"Volunteers_information.xlsx,")
            or line.startswith(b'"Volunteers_information.xlsx",')]
    check(len(rows) == 1, "Reference inventory member not unique.")
    line_no, line = rows[0]
    row = next(csv_rows(header + b"\n" + line,
                        ("member_path", "bytes", "sha256", "role", "spectrum_id")))
    check(row["member_path"] == MEMBER and row["role"] == "reference_mapping"
          and row["sha256"] == expected and re.fullmatch(r"[1-9][0-9]*", row["bytes"]),
          "Reference inventory binding mismatch.")
    return line_no, int(row["bytes"])


@dataclass
class Inputs:
    cfg: Settings
    sources: dict
    archive_records: list
    member_record: tuple
    workbook_ids: dict
    eligible: dict
    spectra: dict
    splits: dict
    tests: Counter
    headline: bytes


def number_id(value, allow_zero=False):
    check(re.fullmatch(r"0|[1-9][0-9]*" if allow_zero else r"[1-9][0-9]*", value),
          "Noncanonical numeric identity.")
    return int(value)


def spectrum_id(value):
    check(re.fullmatch(r"[A-Za-z0-9_]+", value), "Noncanonical spectrum identity.")
    return value


def identity(row):
    return (*[number_id(row[k], allow_zero=i < 3) for i, k in enumerate(KEY[:5])],
            spectrum_id(row["spectrum_id"]), number_id(row["participant_id"]))


def selected(row):
    return tuple(number_id(row[k], allow_zero=True) for k in KEY[:3]) == (0, 0, 0)


def original_identities(raw):
    stream = io.BytesIO(raw)
    header = stream.readline().rstrip(b"\r\n")
    check(header == ",".join(ORIGINAL_PRED).encode("ascii"), "Original prediction header mismatch.")
    result = Counter()
    for line in stream:
        parts = line.split(b",", 7)
        check(len(parts) == 8, "Original prediction identity prefix missing.")
        # Do not decode, tokenize, or interpret the remaining candidate/value columns.
        fields = dict(zip(KEY, (x.decode("ascii") for x in parts[:7])))
        if selected(fields):
            result[identity(fields)] += 1
    return result


def manifests(cfg, part_raw, retained_raw, budget_raw, outer_raw, original_raw):
    participants, eligible = {}, {}
    for row in csv_rows(part_raw, PARTICIPANTS):
        pid = number_id(row["participant_id"])
        canonical = f"V{pid}"
        original = "V25 " if pid == 25 else canonical
        check(pid not in participants and row["original_id"] == original
              and row["canonical_id"] == canonical and row["main"] in ("true", "false"),
              "Participant manifest identity mismatch.")
        stamp = row["acquisition_date"]
        try:
            valid_stamp = date.fromisoformat(stamp).isoformat() == stamp
        except ValueError:
            valid_stamp = False
        check(valid_stamp, "Invalid manifest acquisition date.")
        participants[pid] = (original, stamp)
        if row["main"] == "true":
            eligible[pid] = original
    check(set(participants) == set(range(1, 47)) and len(eligible) == cfg.n_participants,
          "Participant coverage mismatch.")
    spectra = {}
    for row in csv_rows(retained_raw, RETAINED):
        check(row["main"] in ("true", "false"), "Invalid retained-spectrum eligibility.")
        if row["main"] == "false":
            continue
        sid, pid = spectrum_id(row["spectrum_id"]), number_id(row["participant_id"])
        check(sid not in spectra and pid in eligible and row["site"].casefold() == "wrist",
              "Retained wrist spectrum identity mismatch.")
        spectra[sid] = pid
    check(len(spectra) == cfg.n_spectra and set(spectra.values()) == set(eligible),
          "Retained spectrum coverage mismatch.")
    groups = defaultdict(lambda: {"train": [], "test": []})
    for row in csv_rows(budget_raw, BUDGET):
        if selected(row):
            k = identity(row)
            check(row["role"] in ("train", "test") and spectra.get(k[-2]) == k[-1],
                  "Invalid budget role or spectrum ownership.")
            groups[k[3:5]][row["role"]].append(k)
    expected = {(r, f) for r in cfg.repetitions for f in cfg.folds}
    check(set(groups) == expected, "Outer split grid mismatch.")
    splits, tests = {}, Counter()
    for split, roles in sorted(groups.items()):
        train, test = roles["train"], roles["test"]
        tr, te = ({k[-1] for k in rows} for rows in (train, test))
        tr_s, te_s = ({k[-2] for k in rows} for rows in (train, test))
        check(tr.isdisjoint(te) and tr_s.isdisjoint(te_s),
              "Training/test participant or spectrum overlap.")
        check(len(tr) == cfg.train_participants and len(te) == cfg.test_participants
              and len(tr_s) == len(train) and len(te_s) == len(test)
              and tr_s | te_s == spectra.keys(), "Split membership or count mismatch.")
        splits[split] = (tuple(sorted(train)), tuple(sorted(test)))
        tests.update(test)
    outer = Counter()
    for row in csv_rows(outer_raw, OUTER):
        row["budget"] = "0"
        if selected(row):
            check(row["role"] in ("train", "test"), "Unknown outer split role.")
            if row["role"] == "test":
                outer[identity(row)] += 1
    check(tests == outer == original_identities(original_raw)
          and sum(tests.values()) == cfg.prediction_count,
          "Budget, outer and original prediction identities differ.")
    for rep in cfg.repetitions:
        check(Counter(k[-2] for k in tests if k[3] == rep) == Counter({s: 1 for s in spectra}),
              "Repetition does not test every retained spectrum exactly once.")
    return participants, eligible, spectra, splits, tests


def load_inputs(cfg, protocol):
    pins = protocol_pins(protocol)
    p, w = cfg.project, cfg.workspace
    used = {}

    def take(path, refs=()):
        check(path in pins, "Source missing from authenticated protocol.")
        data = read(path)
        want = pins[path]
        check(hash_bytes(data) == want and all(want == h for _, _, h in refs),
              "Governed input SHA-256 mismatch.")
        used[path] = {"sha256": want, "authorities": [
            {"path": str(f), "line": line} for f, line, _ in refs
        ] or [{"locator": "Exact path in the authenticated protocol; request pin"}]}
        return data

    def lock(path, authority, raw):
        line, h = ledger_entry(raw, path.relative_to(p).as_posix())
        return take(path, ((authority, line, h),))

    def e(name):
        return p / E / name

    result_path, pred_path, split_path, prep_path = (
        e(n) for n in ("results_lock.sha256", "prediction_lock.sha256",
                       "split_lock.sha256", "preparation_lock.sha256"))
    result = take(result_path)
    pred = lock(pred_path, result_path, result)
    split = lock(split_path, pred_path, pred)
    prep = lock(prep_path, split_path, split)
    index_path = w / INDEX
    index = take(index_path)
    for f in (w / TABLE5, w / DRAFT4):
        take(f)
    n, h = index_entry(index, w / PHASE_A)
    take(w / PHASE_A, ((index_path, n, h),))
    headline_path = e("headline_metrics.json")
    n, h = index_entry(index, headline_path)
    i, hh = ledger_entry(result, headline_path.relative_to(p).as_posix())
    headline = take(headline_path, ((result_path, i, hh), (index_path, n, h)))
    lock(e("replication_report.md"), result_path, result)
    for f in (PART_A, PART_B, ENGINE):
        lock(p / f, split_path, split)
    original_raw = lock(e("outer_predictions_reference_free.csv"), pred_path, pred)
    budget_raw = lock(e("training_budget_manifest.csv"), split_path, split)
    outer_raw = lock(e("outer_split_manifest.csv"), split_path, split)
    participant_raw = lock(e("participant_manifest.csv"), prep_path, prep)
    retained_raw = lock(e("retained_spectra_manifest.csv"), prep_path, prep)
    inv = lock(e("source_inventory.csv"), prep_path, prep)
    registry = json_data(lock(e("candidate_registry.json"), prep_path, prep))
    check({x["family"] for x in registry["candidates"]} == {"Ridge", "PLS"},
          "External candidate families differ.")
    check(used.keys() == pins.keys(), "Source authority membership differs.")
    archive_records = []
    for authority, raw in ((result_path, result), (pred_path, pred),
                           (split_path, split), (prep_path, prep)):
        line, h = ledger_entry(raw, ARCHIVE)
        check(h == cfg.archive_sha, "Archive ledger SHA-256 mismatch.")
        archive_records.append({"path": str(authority), "line": line})
    member_record = reference_member(inv, cfg.member_sha)
    return Inputs(cfg, used, archive_records, member_record,
                  *manifests(cfg, participant_raw, retained_raw, budget_raw, outer_raw, original_raw),
                  headline)


def read_original(inputs):
    doc = json_data(inputs.headline)
    row = doc["point_estimates"]["0:0:0"]
    check(doc["units"] == "mg/dL" and all(type(row[k]) is int and row[k] == x
          for k, x in {**ID_KEYS, "participants": inputs.cfg.n_participants,
                       "retained_spectra": inputs.cfg.n_spectra}.items()),
          "Original headline scope mismatch.")
    values = {}
    for e in ENDPOINTS:
        check(type(row[e]) in (int, float) and math.isfinite(row[e]),
              "Invalid original headline value.")
        values[e] = float(row[e])
    return values


def original_binding(inputs):
    path = inputs.cfg.project / E / "headline_metrics.json"
    return {"path": str(path), "sha256": inputs.sources[path]["sha256"],
            "keys": {e: f"/point_estimates/0:0:0/{e}" for e in ENDPOINTS}}

# Only the identity/header cells are decoded during mapping. The worksheet is
# streamed for each permitted batch; unselected glucose tokens are not extracted.
X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
P = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def exact_zip_member(z, name):
    matches = [i for i in z.infolist() if i.filename == name]
    check(len(matches) == 1 and not matches[0].is_dir(), "Required ZIP member not unique.")
    return matches[0]


def reference_number(value):
    check(type(value) in (int, float), "Nonnumeric reference.")
    number = float(value)
    check(math.isfinite(number), "Nonfinite reference.")
    return number


def xml_root(z, member):
    raw = z.read(exact_zip_member(z, member))
    check(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw, "XML declarations refused.")
    return ET.fromstring(raw)


class Workbook:
    def __init__(self, raw, expected):
        self.raw = raw
        self.strings = {}
        self.mapping = {}
        self.trace = lambda action, pid: None
        with zipfile.ZipFile(io.BytesIO(raw)) as book:
            wb = xml_root(book, "xl/workbook.xml")
            prop = wb.find(X + "workbookPr")
            mac = prop.get("date1904", "0") if prop is not None else "0"
            check(mac in ("0", "1", "false", "true"), "Invalid workbook date system.")
            self.epoch = MAC_EPOCH if mac in ("1", "true") else WINDOWS_EPOCH
            self.formats = []
            if any(i.filename == "xl/styles.xml" for i in book.infolist()):
                style = xml_root(book, "xl/styles.xml")
                custom = {}
                for fmt in style.findall(X + "numFmts/" + X + "numFmt"):
                    fid = number_id(fmt.get("numFmtId", ""), allow_zero=True)
                    check(fid not in custom and fmt.get("formatCode"), "Invalid workbook number format.")
                    custom[fid] = fmt.get("formatCode")
                self.formats = [
                    custom.get(fid, BUILTIN_FORMATS.get(fid, ""))
                    for xf in style.findall(X + "cellXfs/" + X + "xf")
                    for fid in [number_id(xf.get("numFmtId", "0"), allow_zero=True)]
                ]
            rel = xml_root(book, "xl/_rels/workbook.xml.rels")
            sheets = [s for s in wb.findall(X + "sheets/" + X + "sheet")
                      if s.get("name") == "Volunteers data"]
            check(len(sheets) == 1, "Wrong workbook sheet.")
            rid = sheets[0].get(R + "id")
            rr = [e for e in rel.findall(P + "Relationship") if e.get("Id") == rid]
            check(rid and len(rr) == 1 and rr[0].get("TargetMode", "Internal") == "Internal"
                  and rr[0].get("Type") == R[1:-1] + "/worksheet",
                  "Invalid worksheet relationship.")
            target = rr[0].get("Target", "")
            check("\\" not in target and ".." not in PurePosixPath(target).parts,
                  "Invalid worksheet relationship target.")
            self.sheet = posixpath.normpath(target.lstrip("/") if target.startswith("/")
                                            else "xl/" + target)
            check(re.fullmatch(r"xl/worksheets/[A-Za-z0-9_.-]+\.xml", self.sheet),
                  "Unsupported worksheet relationship target.")
            for idx, cells in self.rows(book):
                if idx == 1:
                    check(tuple(self.text(book, cells.get(c)) for c in "ABCD") == SCHEMA,
                          "Wrong workbook header.")
                    self.header_ok = True
                    continue
                original = self.text(book, cells.get("B"))
                if original is None:
                    check("A" not in cells or not self.present(cells["A"]),
                          "Unmapped workbook row.")
                    continue
                canonical = "V25" if original == "V25 " else original
                check(re.fullmatch(r"V[1-9][0-9]*", canonical), "Noncanonical workbook ID.")
                pid = int(canonical[1:])
                check(pid not in self.mapping, "Duplicate workbook ID.")
                check(pid in expected and expected[pid][0] == original,
                      "Unexpected workbook ID or alias.")
                check(self.acquired(cells.get("A")) == expected[pid][1],
                      "Workbook acquisition date differs from manifest.")
                self.mapping[pid] = idx
        check(getattr(self, "header_ok", False), "Wrong workbook header.")
        check(set(self.mapping) == set(expected) == set(range(1, 47)),
              "Missing workbook ID within 1–46.")

    @staticmethod
    def present(cell):
        return any(cell.find(X + tag) is not None for tag in ("v", "is", "f"))

    def acquired(self, cell):
        nodes = [] if cell is None else cell.findall(X + "v")
        check(cell is not None and cell.find(X + "f") is None and len(nodes) == 1
              and nodes[0].text, "Missing or invalid workbook acquisition date.")
        token = nodes[0].text
        try:
            kind = cell.get("t", "n")
            if kind == "d":
                check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?)?", token),
                      "Invalid workbook ISO acquisition date.")
                value = from_ISO8601(token)
            else:
                check(kind == "n", "Invalid workbook acquisition date type.")
                fmt = self.number_format(cell)
                check(is_date_format(fmt) and not is_timedelta_format(fmt),
                      "Workbook acquisition serial lacks a date format.")
                numeric = float(token)
                check(math.isfinite(numeric), "Invalid workbook acquisition serial.")
                value = from_excel(numeric, epoch=self.epoch)
        except (ValueError, OverflowError) as exc:
            if isinstance(exc, Rejected):
                raise
            raise Rejected("Invalid workbook acquisition date.") from None
        check(isinstance(value, date), "Workbook acquisition cell has no calendar date.")
        return (value.date() if isinstance(value, datetime) else value).isoformat()

    def number_format(self, cell):
        i = number_id(cell.get("s", "0"), allow_zero=True)
        check(i == 0 or i < len(self.formats), "Workbook cell style out of range.")
        return self.formats[i] if i < len(self.formats) else ""

    @staticmethod
    def visible_text(node):
        # Excel phonetic guides (rPh) are not part of the cell's ID text.
        return "".join(child.text or "" if child.tag == X + "t"
                       else "".join(t.text or "" for t in child.findall(X + "t"))
                       for child in node if child.tag in (X + "t", X + "r"))

    @staticmethod
    def indexed_text(book, wanted):
        parser = expat.ParserCreate(namespace_separator="|")
        ns = X[1:-1] + "|"
        stack, parts = [], []
        idx = -1

        def start(name, _):
            nonlocal idx
            stack.append(name)
            if stack == [ns + "sst", ns + "si"]:
                idx += 1

        def chars(text):
            if idx == wanted and stack in ([ns + "sst", ns + "si", ns + "t"],
                                           [ns + "sst", ns + "si", ns + "r", ns + "t"]):
                parts.append(text)

        def forbid(*_):
            raise Rejected("Shared strings XML declarations refused.")

        parser.StartDoctypeDeclHandler = forbid
        parser.ExternalEntityRefHandler = forbid
        parser.StartElementHandler = start
        parser.EndElementHandler = lambda _: stack.pop()
        parser.CharacterDataHandler = chars
        with book.open(exact_zip_member(book, "xl/sharedStrings.xml")) as stream:
            parser.ParseFile(stream)
        check(idx >= wanted, "Workbook string index missing.")
        return "".join(parts).replace("x005F_", "")

    def rows(self, book, reference_rows=None):
        # Expat streams XML; character data are accumulated only for the
        # selected cells. Mapping never accumulates C-column target tokens.
        parser = expat.ParserCreate(namespace_separator="|")
        ns = X[1:-1] + "|"
        row_name, cell_name = ns + "row", ns + "c"
        active_row, last = None, 0
        active_cell, nodes = None, []
        fields, seen, ready, stack = {}, set(), [], []
        tags = {ns + t: X + t for t in ("v", "is", "t", "r", "f")}

        def reject_dtd(*_):
            raise Rejected("Worksheet XML declarations refused.")

        def start(name, attrs):
            nonlocal active_row, last, active_cell, fields, seen, nodes
            parent = stack[-1] if stack else None
            stack.append(name)
            if name == row_name and parent == ns + "sheetData":
                active_row = number_id(attrs.get("r", ""))
                check(active_row > last, "Duplicate or out-of-order worksheet row.")
                last, fields, seen = active_row, {}, set()
            elif name == cell_name and parent == row_name and active_row is not None:
                address = re.fullmatch(r"([A-Z]+)([1-9][0-9]*)", attrs.get("r", ""))
                check(address and int(address[2]) == active_row and address[1] not in seen,
                      "Duplicate or mismatched worksheet cell.")
                col = address[1]
                seen.add(col)
                wanted = (col in ("A", "B", "C", "D") if active_row == 1
                          else col in ("A", "B")) if reference_rows is None else (
                              active_row in reference_rows and col == "C")
                active_cell = ET.Element(X + "c", attrs) if wanted else None
                if wanted:
                    fields[col] = active_cell
                nodes = []
            elif active_cell is not None:
                # Preserve just the children needed for exact Excel cell semantics.
                node = (ET.SubElement(nodes[-1] if nodes else active_cell, tags[name])
                        if name in tags and (not nodes or nodes[-1] is not None) else None)
                nodes.append(node)

        def characters(data):
            if active_cell is not None and nodes and nodes[-1] is not None:
                node = nodes[-1]
                # Formulas are identified by element presence, not formula text.
                if node.tag in (X + "v", X + "t"):
                    if reference_rows is not None and node.text is None:
                        self.trace("capture", reference_rows[active_row])
                    node.text = (node.text or "") + data

        def end(name):
            nonlocal active_row, active_cell
            if name == cell_name and len(stack) > 1 and stack[-2] == row_name:
                active_cell = None
            elif name == row_name and len(stack) > 1 and stack[-2] == ns + "sheetData":
                ready.append((active_row, fields))
                active_row = None
            elif active_cell is not None:
                nodes.pop()
            stack.pop()

        parser.StartDoctypeDeclHandler = reject_dtd
        parser.ExternalEntityRefHandler = reject_dtd
        parser.StartElementHandler = start
        parser.EndElementHandler = end
        parser.CharacterDataHandler = characters
        with book.open(exact_zip_member(book, self.sheet)) as stream:
            for block in iter(lambda: stream.read(8192), b""):
                parser.Parse(block, False)
                yield from ready
                ready.clear()
            parser.Parse(b"", True)
            yield from ready

    def text(self, book, cell):
        if cell is None or not self.present(cell):
            return None
        check(cell.find(X + "f") is None, "Formula in workbook identity or header.")
        kind = cell.get("t", "")
        if kind == "inlineStr":
            node = cell.find(X + "is")
            check(node is not None, "Missing workbook text.")
            return self.visible_text(node)
        if kind == "s":
            i = number_id(cell.findtext(X + "v", ""), allow_zero=True)
            if i not in self.strings:
                self.strings[i] = self.indexed_text(book, i)
            return self.strings[i]
        check(kind == "str", "Workbook identity or header must be text.")
        return cell.findtext(X + "v")

    def references(self, allowed):
        check(allowed and set(allowed) <= self.mapping.keys(), "Invalid reference access scope.")
        wanted = {self.mapping[p]: p for p in allowed}
        values = {}
        with zipfile.ZipFile(io.BytesIO(self.raw)) as book:
            for row, cells in self.rows(book, wanted):
                if row not in wanted:
                    continue
                cell = cells.get("C")
                check(cell is not None and self.present(cell), "Missing reference.")
                check(cell.find(X + "f") is None, "Formula reference.")
                check(cell.get("t", "n") == "n" and not is_date_format(self.number_format(cell)),
                      "Nonnumeric reference.")
                tokens = cell.findall(X + "v")
                check(len(tokens) == 1 and tokens[0].text is not None, "Missing reference.")
                token = tokens[0].text
                check(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?", token),
                      "Nonnumeric reference.")
                self.trace("convert", wanted[row])
                values[wanted[row]] = reference_number(float(token))
        check(values.keys() == set(allowed), "Missing authorized reference.")
        return values


def recheck_inputs(inputs, include_archive=False):
    for f, p in inputs.sources.items():
        check(hash_bytes(read(f)) == p["sha256"], "Consulted input SHA-256 changed.")
    if include_archive:
        arc = inputs.cfg.project / ARCHIVE
        regular(arc)
        with arc.open("rb") as stream:
            check(digest_stream(stream) == inputs.cfg.archive_sha, "Archive SHA-256 changed.")


def open_book(auth, inputs):
    # Same file handle for archive hash and the one allowed member. No extraction.
    auth.authenticate()
    path = inputs.cfg.project / ARCHIVE
    regular(path)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        check(digest_stream(stream) == inputs.cfg.archive_sha, "Archive SHA-256 mismatch.")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            member = exact_zip_member(archive, MEMBER)
            check(member.file_size == inputs.member_record[1], "Workbook member size mismatch.")
            data = archive.read(member)
        after = os.fstat(stream.fileno())
        check((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
              and len(data) == inputs.member_record[1]
              and hash_bytes(data) == inputs.cfg.member_sha, "Workbook member SHA-256 mismatch.")
    return Workbook(data, inputs.workbook_ids)


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    check(read(path) == raw, "Output byte verification failed.")
    return raw


def write_json(path, obj):
    return write(path, (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
                        + "\n").encode("utf-8"))


def csv_bytes(header, rows):
    f = io.StringIO(newline="")
    out = csv.writer(f, lineterminator="\n")
    out.writerow(header)
    out.writerows(rows)
    return f.getvalue().encode("utf-8")


def prediction_name(rule):
    check(rule in RULES, "Unknown prediction rule.")
    return rule + "_predictions_reference_free.csv"


def prediction_bytes(rows):
    return csv_bytes(PRED, ((*k, repr(value)) for k, value in sorted(rows.items())))


def participant_bytes(rules):
    return csv_bytes(METRICS, ((rule, pid, n, repr(mae), repr(mse))
                              for rule in RULES
                              for pid, (n, mae, mse) in sorted(rules[rule].items())))


def read_prediction_files(stage):
    return {prediction_name(rule): read(stage / prediction_name(rule)) for rule in RULES}


def parse_predictions(raw, inputs):
    check(not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n"),
          "Noncanonical prediction encoding.")
    pred, order = {}, []
    for row in csv_rows(raw, PRED):
        key = identity(row)
        check(key not in pred, "Duplicate prediction identity.")
        value = float(row["prediction_mg_dL"])
        check(math.isfinite(value), "Nonfinite prediction.")
        order.append(key)
        pred[key] = value
    check(Counter(order) == inputs.tests, "Missing, extra or mismatched prediction identity.")
    check(order == sorted(order), "Prediction order mismatch.")
    return pred


def checksums(files):
    return "".join(f"{hash_bytes(raw)}  {name}\n" for name, raw in sorted(files.items())).encode()


def evaluation_gate(stage, inputs, expected=None):
    ledger = stage / "prediction_checksums.sha256"
    check(ledger.is_file(), "Prediction checksum record missing.")
    stored = read(ledger)
    files = read_prediction_files(stage)
    check(stored == checksums(files), "Prediction checksums mismatch.")
    check(expected is None or expected == files, "Prediction bytes changed since independent checks.")
    return {rule: parse_predictions(files[prediction_name(rule)], inputs) for rule in RULES}, files


def open_for_evaluation(auth, inputs, stage, expected):
    # Evaluation reference materialization has this gate in both implementations.
    pred, files = evaluation_gate(stage, inputs, expected)
    return open_book(auth, inputs), pred, files


def close(actual, expected):
    check(math.isfinite(actual) and math.isfinite(expected)
          and math.isclose(actual, expected, rel_tol=0.0, abs_tol=1e-9),
          "Independent numerical check failed (absolute tolerance 1e-9 mg/dL).")


def verify_predictions(auth, cfg, stage):
    _, _, sources = auth.authenticate()
    inputs = load_inputs(cfg, sources["protocol"])
    files = read_prediction_files(stage)
    by_rule = {rule: parse_predictions(files[prediction_name(rule)], inputs) for rule in RULES}
    book = open_book(auth, inputs)
    for train, test in inputs.splits.values():
        ordered_p = sorted({k[6] for k in train})
        check(not set(ordered_p).intersection(k[6] for k in test),
              "Verifier detected own-fold overlap.")
        targets = book.references(set(ordered_p))
        ordered_s = sorted(train, key=lambda k: k[5])
        sp = math.fsum(targets[k[6]] for k in ordered_s) / len(ordered_s)
        pa = math.fsum(targets[p] for p in ordered_p) / len(ordered_p)
        for k in test:
            close(by_rule[RULES[0]][k], sp)
            close(by_rule[RULES[1]][k], pa)
        del targets
    return files


def independent_scores(pred, refs):
    per = {}
    for pid, y in sorted(refs.items()):
        keys = sorted(k for k in pred if k[6] == pid)
        check(bool(keys), "No test predictions for an eligible participant.")
        differences = [pred[k] - y for k in keys]
        n = len(differences)
        per[pid] = (n, math.fsum(map(abs, differences)) / n,
                    math.fsum(d ** 2 for d in differences) / n)
    return per, (math.fsum(r[1] for r in per.values()) / len(per),
                 math.sqrt(math.fsum(r[2] for r in per.values()) / len(per)))


def verify_scores(auth, cfg, stage, expected):
    _, _, sources = auth.authenticate()
    inputs = load_inputs(cfg, sources["protocol"])
    book, preds, _ = open_for_evaluation(auth, inputs, stage, expected)
    refs = book.references(set(inputs.eligible))
    original = read_original(inputs)
    checked_bytes = {name: read(stage / name)
                     for name in ("comparison_results.json", "participant_metrics.csv")}
    stored = json_data(checked_bytes["comparison_results.json"])
    check(set(stored) == {"analysis_keys", "units", "design", "difference_direction",
                          "original_binding", "rules"}
          and stored["analysis_keys"] == ID_KEYS and stored["units"] == "mg/dL"
          and stored["design"] == "post hoc descriptive"
          and stored["difference_direction"] == "original EXT-PD minus comparator"
          and stored["original_binding"] == original_binding(inputs)
          and set(stored["rules"]) == set(RULES), "Result provenance mismatch.")
    table = {}
    for row in csv_rows(checked_bytes["participant_metrics.csv"], METRICS):
        pid, rule = number_id(row["participant_id"]), row["rule"]
        k = rule, pid
        check(rule in RULES and pid in inputs.eligible and k not in table,
              "Participant metric identity mismatch.")
        table[k] = (number_id(row["prediction_count"]),
                    float(row["MAE_mg_dL"]), float(row["MSE_mg_dL_squared"]))
    check(set(table) == {(r, p) for r in RULES for p in inputs.eligible},
          "Incomplete participant metric coverage.")
    for rule in RULES:
        per, endpoints = independent_scores(preds[rule], refs)
        for pid, (n, mae, mse) in per.items():
            n_stored, mae_stored, mse_stored = table[rule, pid]
            check(n_stored == n == len(cfg.repetitions)
                  * sum(p == pid for p in inputs.spectra.values()), "Participant count mismatch.")
            check(mse_stored >= 0.0, "Negative MSE.")
            close(mae_stored, mae)
            close(math.sqrt(mse_stored), math.sqrt(mse))
        values = stored["rules"][rule]
        check(set(values) == set(ENDPOINTS), "Unexpected result endpoints.")
        for e, actual in zip(ENDPOINTS, endpoints):
            cell = values[e]
            check(set(cell) == {"original_mg_dL", "comparator_mg_dL", "original_minus_comparator_mg_dL"}
                  and cell["original_mg_dL"] == original[e], "Original value differs.")
            close(cell["comparator_mg_dL"], actual)
            close(cell["original_minus_comparator_mg_dL"], original[e] - actual)
    recheck_inputs(inputs)
    return {"status": "PASS", "splits": len(inputs.splits),
            "predictions_per_rule": sum(inputs.tests.values()),
            "prediction_checks": "independent training arithmetic, exact identities and fold exclusion",
            "participant_checks": "counts, MAE and square root of MSE",
            "headlines_and_differences": "independent arithmetic and exact original value binding",
            "rtol": 0, "atol_mg_dL": 1e-9,
            "verified_score_sha256": {name: hash_bytes(raw) for name, raw in checked_bytes.items()}}, checked_bytes


def provenance(inputs, auth, record):
    return {
        "sources": {str(path): meta for path, meta in inputs.sources.items()},
        "archive": {"path": str(inputs.cfg.project / ARCHIVE), "sha256": inputs.cfg.archive_sha,
                    "authorities": inputs.archive_records},
        "workbook_member": {"name": MEMBER, "sha256": inputs.cfg.member_sha,
                            "bytes": inputs.member_record[1],
                            "authority": str(inputs.cfg.project / E / "source_inventory.csv"),
                            "line": inputs.member_record[0]},
        "execution_sources": {role: {"path": str(getattr(auth, role)),
                                     "sha256": record[role + "_sha256"]}
                              for role in ("protocol", "runner", "verifier")},
    }


def check_package_bytes(stage, expected, *, final_record):
    pred_names = {prediction_name(rule) for rule in RULES}
    names = {"pre_run_execution_record.md", "source_manifest.json", "environment.json",
             "prediction_checksums.sha256", "participant_metrics.csv",
             "comparison_results.json", "comparison_report.md", "verification.json"} | pred_names
    ledger_name = "results_checksums.sha256"
    check(set(expected) == names, "Run package authority membership mismatch.")
    check({p.name for p in stage.iterdir()} == names | ({ledger_name} if final_record else set()),
          "Run package membership mismatch.")
    check(expected["prediction_checksums.sha256"] == checksums({n: expected[n] for n in pred_names}),
          "Final package prediction binding mismatch.")
    for n, raw in expected.items():
        check(read(stage / n) == raw, "Checked package artifact bytes changed: " + n)
    if final_record:
        check(read(stage / ledger_name) == checksums(expected), "Final results checksum verification failed.")


def verify_package(stage, final, expected):
    check(not os.path.lexists(final), "Output destination already exists.")
    check_package_bytes(stage, expected, final_record=False)
    write(stage / "results_checksums.sha256", checksums(expected))
    check_package_bytes(stage, expected, final_record=True)


if __name__ == "__main__":
    raise SystemExit("Verifier is invoked by the authenticated runner; no standalone data stage.")
