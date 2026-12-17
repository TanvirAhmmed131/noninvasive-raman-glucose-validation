"""Synthetic-only tests. No repository data paths or production entry points used."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from xml.sax.saxutils import escape
import zipfile

import run_ext_pd_mean_comparator as runner
import verify_ext_pd_mean_comparator as v

X = v.X[1:-1]
R = v.R[1:-1]
P = v.P[1:-1]
STAMP = "2023-03-15"


def zipped(members):
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return target.getvalue()


def xlsx(*, sheet="Volunteers data", header=v.SCHEMA, id_override=None, omit=(),
         bad=None, override=None, shared=False, phonetic=False, date_override=None,
         date_mode="serial", reverse=False, escaped_shared=False):
    """Build raw OOXML parser fixtures, including deliberately malformed cells."""
    strings = []

    def string(cell, s):
        if shared:
            idx = len(strings)
            strings.append(s)
            return f'<c r="{cell}" t="s"><v>{idx}</v></c>'
        return f'<c r="{cell}" t="inlineStr"><is><t xml:space="preserve">{escape(s)}</t></is></c>'

    rs = ['<row r="1">' + "".join(string(k + "1", s) for k, s in zip("ABCD", header)) + '</row>']
    ids = range(46, 0, -1) if reverse else range(1, 47)
    for row, pid in enumerate(ids, 2):
        if pid in omit:
            continue
        name = (id_override or {}).get(pid, "V25 " if pid == 25 else f"V{pid}")
        value = (override or {}).get(pid, {1: 100.0, 2: 160.0, 25: 220.0}.get(pid, 90.0 + pid))
        ref = f'<c r="C{row}"><v>{value}</v></c>'
        if bad and bad[0] == pid:
            ref = {
                "missing": "",
                "formula": f'<c r="C{row}"><f>1+2</f><v>3</v></c>',
                "nonnumeric": string(f"C{row}", "not-numeric"),
                "date-styled": f'<c r="C{row}" s="1"><v>100</v></c>',
                "overflow": f'<c r="C{row}"><v>1e999</v></c>',
            }[bad[1]]
        if date_mode in ("iso", "iso_time"):
            stamp = STAMP + ("T12:34:56.123" if date_mode == "iso_time" else "")
            date_cell = f'<c r="A{row}" t="d"><v>{stamp}</v></c>'
        else:
            serial = 43538 if date_mode == "mac" else 45000
            date_cell = f'<c r="A{row}" s="1"><v>{serial}</v></c>'
        if date_override and pid in date_override:
            date_cell = date_override[pid].format(row=row)
        rs.append(f'<row r="{row}">' + date_cell + string(f"B{row}", name) + ref + "</row>")
    sheet_xml = f'<worksheet xmlns="{X}"><sheetData>' + "".join(rs) + "</sheetData></worksheet>"
    files = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + ('<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>' if shared else '')
        + '</Types>',
        "_rels/.rels": f'<Relationships xmlns="{P}"><Relationship Id="rId1" '
                       f'Type="{R}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{X}" xmlns:r="{R}"><sheets>'
                           f'<sheet name="{sheet}" sheetId="1" r:id="rId1"/></sheets>'
                           + ('<workbookPr date1904="1"/>' if date_mode == "mac" else '')
                           + '</workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{P}"><Relationship Id="rId1" '
                                      f'Type="{R}/worksheet" Target="/xl/worksheets/sheet1.xml"/>'
        + (f'<Relationship Id="rId2" Type="{R}/sharedStrings" Target="sharedStrings.xml"/>' if shared else '')
        + f'<Relationship Id="rId3" Type="{R}/styles" Target="styles.xml"/>'
        + '</Relationships>',
        "xl/worksheets/sheet1.xml": sheet_xml,
        "xl/styles.xml": f'<styleSheet xmlns="{X}">'
        + ('<numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd"/></numFmts>'
           if date_mode == "custom" else '')
        + '<cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="'
        + ('164' if date_mode == "custom" else '14') + '"/></cellXfs></styleSheet>',
    }
    if shared:
        def shared_item(s):
            if phonetic and s == "V25 ":
                first = "Vx005F_" if escaped_shared else "V"
                return f'<si><r><t>{first}</t></r><r><t xml:space="preserve">25 </t></r><rPh sb="0" eb="3"><t>PHONETIC</t></rPh></si>'
            return f'<si><t xml:space="preserve">{escape(s)}</t></si>'
        files["xl/sharedStrings.xml"] = f'<sst xmlns="{X}">' + "".join(map(shared_item, strings)) + "</sst>"
    return zipped(files)


def record(protocol, runner_path, verifier_path, bad_role=None):
    d = {"protocol": protocol, "runner": runner_path, "verifier": verifier_path}
    pairs = [("authorization", "APPROVED_FOR_EXECUTION"), ("run_id", "v1"),
             ("protocol_revision", "SYNTHETIC fixture"),
             ("prior_runs_and_changes", "None. Generated synthetic data only.")]
    pairs += [(role + "_sha256", "0" * 64 if bad_role == role else v.hash_bytes(f.read_bytes()))
              for role, f in d.items()]
    return ("# EXT-PD pre-run execution record\n\n"
            + "".join(f"{k}: {val}\n" for k, val in pairs)).encode()


class Fixture:
    def __init__(self, root, *, workbook=None, problem=None, full=False):
        self.root = root
        p, w = root / "SYNTHETIC_PROJECT", root / "SYNTHETIC_WORKSPACE"
        self.p, self.w = p, w
        self.files = {}
        parents = w / "Publication_Audits"
        parents.mkdir(parents=True)
        ids = set(range(1, 46)) if full else {1, 2, 25}
        repetitions = tuple(range(1, 6))
        folds = tuple(range(1, 6)) if full else (1, 2, 3)
        spectrum_counts = {i: (8 if i <= 38 else 7) for i in ids} if full else {1: 2, 2: 1, 25: 1}
        sid_pid = {f"V{i}_WRIST_{n:03}": i for i, cnt in spectrum_counts.items()
                   for n in range(1, cnt + 1)}
        book = xlsx(shared=True) if workbook is None else workbook
        archive = zipped({v.MEMBER: book, "SYNTHETIC_DO_NOT_INSPECT/secret.txt": b"unused"})
        self.arc = p / v.ARCHIVE
        self.put(self.arc, archive, pin=False)
        self.cfg = v.Settings(p, w, parents, repetitions, folds, len(ids), len(sid_pid),
                              36 if full else 2, 9 if full else 1, len(sid_pid)*len(repetitions),
                              v.hash_bytes(archive), v.hash_bytes(book))
        self.output = parents / "EXT_PD_Training_Mean_Baseline_PostHoc_v1"
        e = p / v.E
        self.ids = ids
        self.put(e / "participant_manifest.csv", v.csv_bytes(v.PARTICIPANTS, (
            (i, "V25 " if i == 25 else f"V{i}", f"V{i}", "none", STAMP, str(i in ids).lower(),
             "false", "") for i in range(1, 47))))
        self.put(e / "retained_spectra_manifest.csv", v.csv_bytes(v.RETAINED, (
            (s, i, "wrist", 1, "0"*64, "0"*64, "true", "false") for s, i in sid_pid.items())))
        budget, outer, predictions = [], [], []
        for r in repetitions:
            for f in folds:
                hold = ({i for i in ids if (i + r - 2) % 5 == f - 1} if full
                        else {sorted(ids)[(f + r - 2) % 3]})
                for s, i in sid_pid.items():
                    k = (0, 0, 0, r, f, s, i)
                    role = "test" if i in hold else "train"
                    budget.append((*k, role, "unused"))
                    outer.append((0, 0, r, f, s, i, role, "unused"))
                    if role == "test":
                        predictions.append(k)
        if problem == "overlap":
            sample = next(x for x in budget if x[-2] == "test")
            budget.append((*sample[:-2], "train", "unused"))
        if problem == "missing":
            predictions.pop()
        if problem == "duplicate":
            predictions.append(predictions[0])
        self.put(e / "training_budget_manifest.csv", v.csv_bytes(v.BUDGET, budget))
        self.put(e / "outer_split_manifest.csv", v.csv_bytes(v.OUTER, outer))
        # Invalid UTF-8 in the value tail proves the real reader decodes only identity fields.
        raw = ",".join(v.ORIGINAL_PRED).encode() + b"\n" + b"".join(
            ",".join(map(str, k)).encode() + b",not-a-candidate,\xff,opaque,opaque,opaque\n"
            for k in predictions)
        self.put(e / "outer_predictions_reference_free.csv", raw)
        self.put(e / "source_inventory.csv", v.csv_bytes(
            ("member_path", "bytes", "sha256", "role", "spectrum_id"),
            [(v.MEMBER, len(book), self.cfg.member_sha, "reference_mapping", ""),
             ("SYNTHETIC_DO_NOT_INSPECT/secret.txt", 1, "0"*64, "spectrum", "unused")]))
        self.put(e / "candidate_registry.json",
                 b'{"candidates":[{"family":"Ridge"},{"family":"PLS"}]}\n')
        self.put(e / "replication_report.md", b"SYNTHETIC report\n")
        self.put(e / "headline_metrics.json", (json.dumps({
            "units": "mg/dL", "point_estimates": {"0:0:0": {
                **v.ID_KEYS, "participants": len(ids), "retained_spectra": len(sid_pid),
                "PB_MAE": 22.0, "PB_RMSE": 300.0}}}) + "\n").encode())
        for part in (v.PART_A, v.PART_B, v.ENGINE):
            self.put(p / part, b"synthetic authority, never executed\n")
        for item in (v.PHASE_A, v.DRAFT4, v.TABLE5):
            self.put(w / item, b"synthetic authority\n")
        entries = [w / v.PHASE_A, e / "headline_metrics.json"]
        self.put(w / v.INDEX, "".join(f"| \x60{f}\x60 | {f.stat().st_size} | "
                                    f"\x60{self.files[f]}\x60 | synthetic |\n" for f in entries).encode())
        self.ledger(e / "preparation_lock.sha256", (
            "participant_manifest.csv", "retained_spectra_manifest.csv",
            "source_inventory.csv", "candidate_registry.json"), (self.arc,))
        self.ledger(e / "split_lock.sha256", (
            "outer_split_manifest.csv", "training_budget_manifest.csv", "preparation_lock.sha256"),
            (p / v.PART_A, p / v.PART_B, p / v.ENGINE, self.arc))
        self.ledger(e / "prediction_lock.sha256", ("split_lock.sha256", "outer_predictions_reference_free.csv"),
                    (self.arc,))
        self.ledger(e / "results_lock.sha256", (
            "prediction_lock.sha256", "headline_metrics.json", "replication_report.md"), (self.arc,))
        self.protocol = root / "SYNTHETIC_protocol.md"
        self.put(self.protocol, ("# Synthetic protocol\n\n### Consulted files and governing SHA-256 digests\n"
                                 + "".join(f"- \x60{f}\x60 — \x60{h}\x60. Synthetic.\n"
                                           for f, h in self.files.items())
                                 + "\n### Open gates and unverified dependencies\n").encode("utf-8"),
                 pin=False)
        self.record = root / runner.RECORD_NAME
        self.runner_path = Path(runner.__file__).resolve()
        self.verifier_path = Path(v.__file__).resolve()

    def put(self, f, data, pin=True):
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("xb") as stream:
            stream.write(data)
        if pin:
            self.files[f] = v.hash_bytes(data)

    def ledger(self, f, local, other):
        files = [f.parent / n for n in local] + list(other)
        self.put(f, "".join(f"{v.hash_bytes(x.read_bytes())}  {x.relative_to(self.p).as_posix()}\n"
                            for x in files).encode())

    def auth(self, *, missing=False, bad=None):
        raw = record(self.protocol, self.runner_path, self.verifier_path, bad_role=bad)
        if not missing:
            self.put(self.record, raw, pin=False)
        return runner.Authorization(self.record, v.hash_bytes(raw), self.protocol,
                                    v.hash_bytes(self.protocol.read_bytes()),
                                    self.runner_path, self.verifier_path)

    def run(self, auth, observe=lambda *_: None):
        return runner.run(auth, lambda _: self.cfg, observe)


@contextmanager
def track_access(archive):
    events = Counter()
    path_open, zip_open = Path.open, zipfile.ZipFile

    def trace_file(path, *args, **kw):
        if path == archive:
            events["archive"] += 1
        return path_open(path, *args, **kw)

    def trace_zip(file, *args, **kw):
        events["zip"] += 1
        return zip_open(file, *args, **kw)

    with mock.patch.object(Path, "open", trace_file), mock.patch.object(zipfile, "ZipFile", trace_zip):
        yield events


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="EXT_PD_SYNTHETIC_TEST_")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def fixture(self, name="fixture", **kw):
        return Fixture(self.root / name, **kw)

    @staticmethod
    def reader_paths(f, auth):
        protocol = f.protocol.read_bytes()
        return (
            lambda: runner.open_runner_book(
                auth, runner.load_runner_inputs(f.cfg, v, protocol), v),
            lambda: v.open_book(auth, v.load_inputs(f.cfg, protocol)),
        )

    def test_weighting_and_own_fold_exclusion(self):
        a = self.fixture("first")
        b = self.fixture("changed", workbook=xlsx(override={25: 999.0}))
        outputs = []
        for f in (a, b):
            final = f.run(f.auth())
            outputs.append({rule: {
                (row["spectrum_id"], row["participant_id"]): float(row["prediction_mg_dL"])
                for row in v.csv_rows((final / v.prediction_name(rule)).read_bytes(), v.PRED)
                if row["repetition"] == "1" and row["outer_fold"] == "3"
            } for rule in v.RULES})
        expected = {v.RULES[0]: {("V25_WRIST_001", "25"): 120.0},
                    v.RULES[1]: {("V25_WRIST_001", "25"): 130.0}}
        self.assertEqual(outputs, [expected, expected])

    def test_patient_metrics_direction_and_decimal_rounding(self):
        pred = {(0, 0, 0, 1, 1, "A", 1): 101.0, (0, 0, 0, 1, 1, "B", 1): 97.0,
                (0, 0, 0, 1, 2, "C", 2): 156.0}
        refs = {1: 100.0, 2: 160.0}
        by_pid, endpoints = runner.participant_scores(pred, refs)
        verify_pid, verify_endpoints = v.independent_scores(pred, refs)
        self.assertEqual(by_pid, verify_pid)
        self.assertEqual(endpoints, {"PB_MAE": 3.0, "PB_RMSE": math.sqrt(10.5)})
        self.assertEqual(tuple(endpoints.values()), verify_endpoints)
        vals = runner.compare({"PB_MAE": 4.0, "PB_RMSE": 2.0}, endpoints)
        self.assertEqual(vals["PB_MAE"]["original_minus_comparator_mg_dL"], 1.0)
        self.assertEqual(vals["PB_RMSE"]["original_minus_comparator_mg_dL"], 2.0 - math.sqrt(10.5))
        self.assertEqual(runner.display(2.675), "2.68")
        self.assertEqual(runner.display(-2.675), "-2.68")
        self.assertEqual(runner.display(18.009, mmol=True), "1.001")

    def test_full_shape_and_final_lock(self):
        f = self.fixture(full=True)
        stages = []
        auth = f.auth()
        out = f.run(auth, lambda phase, _: stages.append(phase))
        self.assertEqual(stages, ["identity_only_complete", "before_training_archive",
                                  "predictions_written", "independent_prediction_checks_passed",
                                  "prediction_checksums_written", "before_evaluation_archive",
                                  "results_written", "independent_score_checks_passed",
                                  "report_written", "package_checksums_written"])
        self.assertEqual(out, f.output)
        self.assertEqual((out / runner.RECORD_NAME).read_bytes(), f.record.read_bytes())
        verify = json.loads((out / "verification.json").read_bytes())
        self.assertEqual((verify["status"], verify["splits"], verify["predictions_per_rule"]),
                         ("PASS", 25, 1765))
        files = {p.name: p.read_bytes() for p in out.iterdir() if p.name != "results_checksums.sha256"}
        self.assertEqual((out / "results_checksums.sha256").read_bytes(), v.checksums(files))
        self.assertEqual(files["prediction_checksums.sha256"], v.checksums(v.read_prediction_files(out)))
        self.assertTrue(all(b"SYNTHETIC_DO_NOT_INSPECT" not in value for value in files.values()))
        for rule in v.RULES:
            results = json.loads(files["comparison_results.json"])["rules"][rule]
            self.assertEqual(results["PB_MAE"]["original_mg_dL"], 22.0)
            self.assertEqual(results["PB_RMSE"]["original_mg_dL"], 300.0)
        with track_access(f.arc) as access, self.assertRaisesRegex(Exception, "already exists"):
            f.run(auth)
        self.assertEqual(access, Counter())

    def test_missing_record_and_three_source_digests_block_archive_and_workbook(self):
        for kind in ("missing", "protocol", "runner", "verifier"):
            with self.subTest(kind=kind):
                f = self.fixture(kind)
                auth = f.auth(missing=(kind == "missing"), bad=None if kind == "missing" else kind)
                before = set(f.cfg.output_parent.iterdir())
                with track_access(f.arc) as access, self.assertRaisesRegex(
                        Exception, "record is missing" if kind == "missing" else kind + " SHA-256 mismatch"):
                    f.run(auth)
                self.assertEqual(access, Counter())
                self.assertFalse(f.output.exists())
                self.assertEqual(set(f.cfg.output_parent.iterdir()), before)

    def test_source_lock_and_membership_fail_before_archive(self):
        for problem in ("overlap", "duplicate", "missing", "lock"):
            with self.subTest(problem=problem):
                f = self.fixture(problem, problem=problem)
                auth = f.auth()
                if problem == "lock":
                    (f.p / v.E / "preparation_lock.sha256").write_bytes(b"changed\n")
                with track_access(f.arc) as access, self.assertRaisesRegex(
                        Exception, "overlap|identities differ|SHA-256 mismatch"):
                    f.run(auth)
                self.assertEqual(access, Counter())
                self.assertFalse(f.output.exists())

    def test_prediction_check_failure_leaves_no_checksum(self):
        for bad in ("numeric", "duplicate", "missing"):
            with self.subTest(problem=bad):
                f = self.fixture(bad)
                checked = []

                def inject(phase, stage):
                    if phase == "predictions_written":
                        checked.append(stage)
                        path = stage / v.prediction_name(v.RULES[0])
                        rows = path.read_bytes().splitlines(keepends=True)
                        if bad == "numeric":
                            rows[1] = rows[1].rsplit(b",", 1)[0] + b",99999.0\n"
                        elif bad == "duplicate":
                            rows.append(rows[1])
                        else:
                            rows.pop()
                        path.write_bytes(b"".join(rows))
                with self.assertRaisesRegex(Exception, "numerical check failed|prediction identity"):
                    f.run(f.auth(), inject)
                self.assertEqual(len(checked), 1)
                self.assertFalse(list(checked[0].glob("*.sha256")))
                self.assertFalse(f.output.exists())

    def test_checksum_missing_mismatch_and_rehashed_tamper_block_eval_archive(self):
        for problem in ("missing", "mismatch", "prediction-tamper", "tamper-with-rehash",
                        "post-gate-tamper"):
            with self.subTest(problem=problem):
                f = self.fixture(problem)
                auth = f.auth()
                snapshots = []
                with track_access(f.arc) as access:
                    def inject(phase, stage):
                        trigger = "before_evaluation_archive" if problem == "post-gate-tamper" else "prediction_checksums_written"
                        if phase != trigger:
                            return
                        snapshots.append(access.copy())
                        ledger = stage / "prediction_checksums.sha256"
                        if problem == "missing":
                            ledger.unlink()
                        elif problem == "mismatch":
                            ledger.write_bytes(b"bad checksum\n")
                        else:
                            path = stage / v.prediction_name(v.RULES[1])
                            path.write_bytes(path.read_bytes() + b"\n")
                            if problem == "tamper-with-rehash":
                                ledger.write_bytes(v.checksums(v.read_prediction_files(stage)))
                    with self.assertRaisesRegex(Exception, "checksum|changed since"):
                        f.run(auth, inject)
                    self.assertEqual(snapshots, [access])
                self.assertFalse(f.output.exists())

    def test_workbook_sheet_header_ids_and_exact_alias(self):
        variations = [
            ("sheet", {"sheet": "Wrong sheet"}, "Wrong workbook sheet"),
            ("header", {"header": ("Acquisition date ", "ID", "Wrong", "HbA1c (%)")}, "Wrong workbook header"),
            ("duplicate", {"id_override": {2: "V1"}}, "Duplicate workbook ID"),
            ("missing", {"omit": (46,)}, "Missing workbook ID"),
            ("space", {"id_override": {2: "V2 "}}, "Noncanonical workbook ID"),
            ("case", {"id_override": {2: "v2"}}, "Noncanonical workbook ID"),
            ("alias-variant", {"id_override": {25: "V25  "}}, "Noncanonical workbook ID"),
            ("alias-missing", {"id_override": {25: "V25"}}, "Unexpected workbook ID or alias"),
        ]
        for label, kw, message in variations:
            with self.subTest(label=label):
                f = self.fixture(label, workbook=xlsx(**kw))
                auth = f.auth()
                for book in self.reader_paths(f, auth):
                    with self.assertRaisesRegex(Exception, message):
                        book()
        for shared in (False, True):
            f = self.fixture(f"valid-{shared}", workbook=xlsx(shared=shared))
            auth = f.auth()
            for book in self.reader_paths(f, auth):
                self.assertEqual(book().references({25}), {25: 220.0})

    def test_reference_cells_and_nonfinite_boundary(self):
        for problem, message in (("missing", "Missing reference"), ("formula", "Formula reference"),
                                 ("nonnumeric", "Nonnumeric reference"), ("date-styled", "Nonnumeric reference"),
                                 ("overflow", "Nonfinite reference")):
            with self.subTest(problem=problem):
                f = self.fixture(problem, workbook=xlsx(bad=(25, problem)))
                auth = f.auth()
                for factory in self.reader_paths(f, auth):
                    book = factory()
                    # The invalid held-out cell is not decoded in a training batch.
                    self.assertEqual(book.references({1, 2}), {1: 100.0, 2: 160.0})
                    with self.assertRaisesRegex(Exception, message):
                        book.references({25})
        # XLSX has no ordinary NaN/Inf numeric-cell representation. Test the validator directly.
        for x in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaisesRegex(Exception, "Nonfinite reference"):
                v.reference_number(x)

    def test_failed_scoring_verification_prevents_finalization(self):
        f = self.fixture()
        stages = []

        def corrupt(phase, stage):
            if phase == "results_written":
                stages.append(stage)
                p = stage / "comparison_results.json"
                j = json.loads(p.read_bytes())
                j["rules"][v.RULES[0]]["PB_MAE"]["original_mg_dL"] += 1.0
                p.write_bytes(json.dumps(j).encode())
        with self.assertRaisesRegex(Exception, "Original value differs"):
            f.run(f.auth(), corrupt)
        self.assertFalse(f.output.exists())
        self.assertFalse((stages[0] / "results_checksums.sha256").exists())

    def test_checked_scores_report_and_final_record_tampering(self):
        cases = [
            ("comparison_results.json", "independent_score_checks_passed"),
            ("participant_metrics.csv", "independent_score_checks_passed"),
            ("comparison_report.md", "report_written"),
            ("comparison_report.md", "package_checksums_written"),
            ("results_checksums.sha256", "package_checksums_written"),
        ]
        for i, (name, phase) in enumerate(cases):
            with self.subTest(name=name, phase=phase):
                f = self.fixture(str(i))
                stages = []
                expected_comparison = []

                def corrupt(event, stage):
                    if event == phase:
                        stages.append(stage)
                        expected_comparison.append((stage / "comparison_results.json").read_bytes())
                        p = stage / name
                        p.write_bytes(p.read_bytes() + b"\n")

                with mock.patch.object(runner, "report_bytes", wraps=runner.report_bytes) as report:
                    with self.assertRaisesRegex(Exception, "artifact bytes changed|checksum verification failed"):
                        f.run(f.auth(), corrupt)
                self.assertEqual(report.call_count, 1)
                self.assertEqual(report.call_args.args[0], expected_comparison[0])
                self.assertFalse(f.output.exists())
                if phase != "package_checksums_written":
                    self.assertFalse((stages[0] / "results_checksums.sha256").exists())

    def test_report_uses_verified_comparison_snapshot(self):
        f = self.fixture()
        checked = []

        def reserialize(event, stage):
            if event == "results_written":
                p = stage / "comparison_results.json"
                exact = (json.dumps(json.loads(p.read_bytes()), separators=(",", ":")) + "\n").encode()
                p.write_bytes(exact)
                checked.append(exact)

        auth = f.auth()
        rec = runner.record_fields(f.record.read_bytes())
        with mock.patch.object(runner, "report_bytes", wraps=runner.report_bytes) as report:
            out = f.run(auth, reserialize)
        self.assertEqual(report.call_args.args[0], checked[0])
        self.assertEqual((out / "comparison_results.json").read_bytes(), checked[0])
        self.assertEqual((out / "comparison_report.md").read_bytes(), runner.report_bytes(checked[0], rec))
        audit = json.loads((out / "verification.json").read_bytes())
        for name in ("comparison_results.json", "participant_metrics.csv"):
            self.assertEqual(audit["verified_score_sha256"][name], v.hash_bytes((out / name).read_bytes()))

    def test_independent_membership_and_reference_maps(self):
        f = self.fixture(workbook=xlsx(shared=True, phonetic=True, reverse=True))
        proto = f.protocol.read_bytes()
        mine = runner.load_runner_inputs(f.cfg, v, proto)
        other = v.load_inputs(f.cfg, proto)
        known = {"V1_WRIST_001": 1, "V1_WRIST_002": 1, "V2_WRIST_001": 2, "V25_WRIST_001": 25}
        self.assertEqual(mine.spectra, known)
        self.assertEqual(other.spectra, known)
        for inp in (mine, other):
            train, test = inp.splits[(1, 3)]
            self.assertEqual({k[5] for k in train}, set(known) - {"V25_WRIST_001"})
            self.assertEqual({k[5] for k in test}, {"V25_WRIST_001"})
            self.assertEqual(inp.tests[(0, 0, 0, 1, 3, "V25_WRIST_001", 25)], 1)
            self.assertEqual(inp.workbook_ids[25], ("V25 ", STAMP))
        self.assertEqual(runner.runner_original(mine), {"PB_MAE": 22.0, "PB_RMSE": 300.0})
        self.assertEqual(v.read_original(other), {"PB_MAE": 22.0, "PB_RMSE": 300.0})
        for factory in self.reader_paths(f, f.auth()):
            book = factory()
            self.assertEqual(book.mapping[25], 23)
            self.assertEqual(book.references({1, 2, 25}), {1: 100.0, 2: 160.0, 25: 220.0})

    def test_plausible_one_sided_membership_error_is_detected(self):
        f = self.fixture()
        actual = runner.load_runner_inputs

        def swap_two_outer_assignments(*args):
            inp = actual(*args)
            first, second = (1, 1), (1, 2)
            pids_a = {k[-1] for k in inp.splits[first][1]}
            pids_b = {k[-1] for k in inp.splits[second][1]}
            for fold, pids in ((first, pids_b), (second, pids_a)):
                all_keys = inp.splits[fold][0] + inp.splits[fold][1]
                inp.splits[fold] = (tuple(k for k in all_keys if k[-1] not in pids),
                                    tuple(k for k in all_keys if k[-1] in pids))
            inp.tests = Counter(k for _, test in inp.splits.values() for k in test)
            return inp

        with mock.patch.object(runner, "load_runner_inputs", side_effect=swap_two_outer_assignments):
            with self.assertRaisesRegex(Exception, "prediction identity"):
                f.run(f.auth())
        self.assertFalse(f.output.exists())
        self.assertFalse(list(f.cfg.output_parent.glob(".extpd-*/*.sha256")))

    def test_plausible_one_sided_reference_map_error_is_detected(self):
        f = self.fixture()
        actual = runner.open_runner_book

        def swap_rows(*args):
            book = actual(*args)
            book.mapping[1], book.mapping[2] = book.mapping[2], book.mapping[1]
            return book

        with mock.patch.object(runner, "open_runner_book", side_effect=swap_rows):
            with self.assertRaisesRegex(Exception, "Independent numerical check failed"):
                f.run(f.auth())
        self.assertFalse(f.output.exists())
        self.assertFalse(list(f.cfg.output_parent.glob(".extpd-*/*.sha256")))

    def test_both_training_readers_capture_only_authorized_cells(self):
        f = self.fixture(workbook=xlsx(shared=True, phonetic=True, reverse=True))
        allowed = []
        phases = []
        called = Counter()
        expected = runner.load_runner_inputs(f.cfg, v, f.protocol.read_bytes())
        for split in sorted(expected.splits):
            train, test = expected.splits[split]
            allowed.append(({k[-1] for k in train}, {k[-1] for k in test}))

        def trace_open(label, opener):
            def open_and_instrument(*args):
                book = opener(*args)
                get = book.references
                events = []
                book.trace = lambda event, pid: events.append((event, pid))

                def verify(ids):
                    events.clear()
                    vals = get(ids)
                    if "prediction_checksums_written" not in phases:
                        permitted, withheld = allowed[called[label]]
                        self.assertEqual(set(ids), permitted)
                        self.assertTrue(permitted.isdisjoint(withheld))
                        self.assertEqual(Counter(events), Counter(
                            (kind, p) for p in permitted for kind in ("capture", "convert")))
                        called[label] += 1
                    return vals

                book.references = verify
                return book
            return open_and_instrument

        authenticated = runner.load_verifier
        def verifier(auth):
            module = authenticated(auth)
            module.open_book = trace_open("verifier", module.open_book)
            return module

        with mock.patch.object(runner, "open_runner_book", trace_open("runner", runner.open_runner_book)):
            with mock.patch.object(runner, "load_verifier", verifier):
                f.run(f.auth(), lambda stage, _: phases.append(stage))
        self.assertEqual(called, Counter({"runner": len(allowed), "verifier": len(allowed)}))

    def test_both_date_readers_and_phonetic_id(self):
        for mode in ("serial", "custom", "mac", "iso", "iso_time"):
            with self.subTest(valid=mode):
                f = self.fixture(mode, workbook=xlsx(shared=True, phonetic=True, date_mode=mode,
                                                     escaped_shared=mode == "custom"))
                for factory in self.reader_paths(f, f.auth()):
                    self.assertEqual(factory().references({25}), {25: 220.0})
        invalid = (
            ("missing", "", "Missing or invalid workbook acquisition date"),
            ("bad-date", '<c r="A{row}" t="d"><v>2023-02-30</v></c>', "Invalid workbook acquisition date"),
            ("different", '<c r="A{row}" s="1"><v>45001</v></c>', "date differs from manifest"),
            ("unstyled", '<c r="A{row}"><v>45000</v></c>', "lacks a date format"),
            ("tz-iso", '<c r="A{row}" t="d"><v>2023-03-15T00:00:00Z</v></c>', "Invalid workbook ISO acquisition date"),
        )
        for label, value, message in invalid:
            with self.subTest(invalid=label):
                # Use an ineligible participant to enforce dates for every mapped ID.
                f = self.fixture(label, workbook=xlsx(date_override={46: value}))
                for factory in self.reader_paths(f, f.auth()):
                    with self.assertRaisesRegex(Exception, message):
                        factory()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run synthetic tests without optimization.")
    unittest.main(verbosity=2)
