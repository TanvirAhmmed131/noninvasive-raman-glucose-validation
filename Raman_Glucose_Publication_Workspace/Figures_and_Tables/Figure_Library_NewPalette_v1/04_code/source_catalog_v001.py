"""Read-only, pinned authority resolution for the new figure library. No science."""
from pathlib import Path
import csv, hashlib, io, json, os, re, sys

R = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Project")
W = Path(r"C:\Users\admin\Desktop\Study\Raman_Glucose_Publication_Workspace")
L = W / "Figures_and_Tables/Figure_Library_NewPalette_v1"
P = W / "Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02"
A = "05_modeling/participant_disjoint_nested_cv_phase_a/"
B = "05_modeling/phase_b_random_spectrum_leakage/"
C = "05_modeling/phase_c_patient_specific_temporal/"
E = "08_external_replication/OSF_V32D4_wrist_replication_v1/"
F = "06_diagnostics/subject_fingerprint_analysis/"
PLS = A + "selected_pls_interpretation/descriptive_analysis/"

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()

def safe_source(path):
    p = Path(path).absolute()
    if not (p.is_relative_to(R) or p.is_relative_to(W)):
        raise RuntimeError("Source outside the two approved Study roots: " + str(p))
    for q in (p, *p.parents):
        if q == R.parent: break
        if q.exists() and q.lstat().st_file_attributes & 0x400:
            raise RuntimeError("Reparse source boundary: " + str(q))
    return p

def exclusive(path, data):
    p = Path(path).absolute()
    if not p.is_relative_to(L): raise RuntimeError("Write outside new library")
    for q in (p.parent, *p.parent.parents):
        if q == L.parent: break
        if q.exists() and q.lstat().st_file_attributes & 0x400:
            raise RuntimeError("Reparse output boundary")
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str): data = data.encode("utf-8")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != data: raise RuntimeError("Written bytes differ")

def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")

class Catalog:
    def __init__(self):
        self.records = {}; self.paths = {}; self.missing = {}
        self.pin(L / "RUN_IDENTITY.json", "90e0270ad138cd3d2d67d3cfd5af5a6a225ac361b09f79693cd8a88fdea59ccf", "task initialization identity")
        comparison = W / "Publication_Audits/Workspace_Comparison_20261102T105257Z"
        cr = self.pin(comparison / "SHA256SUMS.txt", "d2a5598b2ba60ad1c36ccd78e979d02d45c522f4410427f29a80602a1785daac", "previously authenticated comparison receipt")
        cj = self.pin(comparison / "FILE_COMPARISON.json", "536c250ddfbdc88b21f15fda5eaf3279f375fcd4fd27925812669c2ab5bed360", str(cr) + " / FILE_COMPARISON.json")
        self.require_record(cr, "536c250ddfbdc88b21f15fda5eaf3279f375fcd4fd27925812669c2ab5bed360", "FILE_COMPARISON.json")
        rel = "Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02/PACKAGE_SHA256SUMS.txt"
        match = [x for x in json.loads(cj.read_text(encoding="utf-8"))["identical_files"] if x["relative_path"].replace("\\", "/") == rel]
        assert len(match) == 1 and "4cd3f511ff73c0baa28272f882637551bcbbebf18330fa00f36b39b1f003be8c" in json.dumps(match[0])
        receipt = self.pin(P / "PACKAGE_SHA256SUMS.txt", "4cd3f511ff73c0baa28272f882637551bcbbebf18330fa00f36b39b1f003be8c", str(cj) + " / identical_files / " + rel)
        manifest = self.pin(P / "00_SCOPE/SOURCE_MANIFEST.csv", "fd16692be37ae172a331ef07ea1e2a101eb005c827d55c01126b04f028edbafe", str(receipt) + " / 00_SCOPE/SOURCE_MANIFEST.csv")
        self.require_record(receipt, sha(manifest), "00_SCOPE/SOURCE_MANIFEST.csv")
        self.rows = list(csv.DictReader(manifest.open(encoding="utf-8")))
        self.by_path = {str(Path(x["source"])): x for x in self.rows}
        self.by_id = {x["id"]: x for x in self.rows}
        self.register = self.pin(P / "09_FIGURES/FIGURE_REGISTER.csv", "7fe19f8cbe612733fe3547f29ef784455724a985582966a1d0f5b573158fef46", str(receipt) + " / 09_FIGURES/FIGURE_REGISTER.csv")
        self.require_record(receipt, sha(self.register), "09_FIGURES/FIGURE_REGISTER.csv")
        self.figures = list(csv.DictReader(self.register.open(encoding="utf-8")))
        assert len(self.figures) == 7
        for row in self.figures:
            for x in json.loads(row["frozen_artifacts"]): self.package(x["source"])
        self.dependencies = {}
        for row in self.figures:
            for d in json.loads(row["reference_only_dependencies"]):
                self.dependencies[d["original_absolute_path"]] = d

    def pin(self, path, expected, governor):
        p = safe_source(path)
        if not p.is_file(): raise FileNotFoundError(str(p))
        assert re.fullmatch("[0-9a-f]{64}", expected)
        actual = sha(p)
        if actual != expected: raise RuntimeError("AUTHENTICATION FAILURE " + str(p) + " expected=" + expected + " actual=" + actual)
        self.records[str(p)] = dict(path=str(p), expected_sha256=expected, actual_sha256=actual, bytes=p.stat().st_size, governing_locator=governor)
        return p

    def require_record(self, ledger, expected, locator):
        text = Path(ledger).read_text(encoding="utf-8-sig")
        lines = text.splitlines()
        candidates = [x for x in lines if expected in x and locator.replace("\\", "/") in x.replace("\\", "/")]
        if not candidates:
            # JSON authorities can put the key and its digest on adjacent lines.
            if expected not in text or locator not in text: raise RuntimeError("Missing governing binding: " + str(ledger) + " / " + locator)

    def package(self, path):
        p = safe_source(path); r = self.by_path.get(str(p))
        if r:
            for field in ("expected_sha256", "verified_source_sha256", "verified_copy_sha256"):
                if r.get(field): assert r[field] == r["sha256"]
            p = self.pin(p, r["sha256"], str(P / "00_SCOPE/SOURCE_MANIFEST.csv") + " / id=" + r["id"] + " / sha256; original binding_records=" + r["binding_records"])
            return p
        d = self.dependencies.get(str(p))
        if d:
            authority = self.package(self.by_id[d["source_authority_id"]]["source"])
            assert sha(authority) == d["source_authority_sha256"]
            self.require_record(authority, d["expected_sha256"], p.name)
            return self.pin(p, d["expected_sha256"], str(authority) + " / line=" + d["binding_line"] + "; dependency=" + d["dependency_id"])
        raise KeyError("No authenticated mapping: " + str(p))

    def governed(self, path, ledger, expected=None):
        p = safe_source(path)
        if expected is None:
            text = Path(ledger).read_text(encoding="utf-8-sig")
            matches = [line for line in text.splitlines() if p.name in line]
            hashes = set(h for line in matches for h in re.findall(r"\b[0-9a-f]{64}\b", line))
            if len(hashes) != 1: raise RuntimeError("Ambiguous ledger member " + str(p))
            expected = hashes.pop()
        self.require_record(ledger, expected, p.name)
        return self.pin(p, expected, str(ledger) + " / member=" + p.name)

    def add(self, alias, relative):
        try: self.paths[alias] = self.package(R / relative)
        except FileNotFoundError as e: self.missing[alias] = str(e)
        return self.paths.get(alias)

    def build(self):
        names = {
            "manuscript":"07_publication/manuscript_draft_v1.md", "audit":"02_audit/audit_report.md", "run_a":A+"run_manifest.json",
            "patient_summary":"02_audit/patient_summary.csv", "raw_manifest":"02_audit/raw_qc_figure_manifest.csv",
            "a_head":A+"final_evaluation/phase_a_headline_metrics.json", "a_patient":A+"final_evaluation/phase_a_patient_metrics.csv", "a_inner":A+"inner_candidate_summary.csv",
            "a_predictions":A+"outer_test_predictions_locked.csv", "b_head":B+"final_evaluation/results/phase_b_final_metrics_and_validation_optimism_gap.json",
            "b_patient":B+"final_evaluation/results/phase_b_patient_metrics.csv", "b_lock":B+"final_evaluation/results/phase_b_final_evaluation_hashes.sha256",
            "c_head":C+"final_evaluation/phase_c_final_metrics.json", "c_patient":C+"final_evaluation/phase_c_patient_metrics.csv",
            "c_summary":"02_audit/original_style_candidate_patient_summary.csv", "c_split":"02_audit/original_style_candidate_split_manifest.csv",
            "leak_summary":"06_diagnostics/leakage_severity_analysis/leakage_severity_summary.json", "leak_across":"06_diagnostics/leakage_severity_analysis/leakage_severity_across_repeat_summary.csv", "leak_repeat":"06_diagnostics/leakage_severity_analysis/leakage_severity_repeat_summary.csv",
            "fp_summary":F+"subject_fingerprint_summary.json", "fp_patient":F+"subject_fingerprint_patient_summary.csv", "fp_lock":F+"subject_fingerprint_analysis_hashes.sha256",
            "pls_summary":PLS+"selected_pls_cross_fold_descriptive_summary.json", "pls4":PLS+"fold_04_coefficient_importance.csv", "pls5":PLS+"fold_05_coefficient_importance.csv", "pls_consensus":PLS+"selected_pls_consensus_importance.csv",
            "pls_protocol":"02_audit/selected_pls_interpretation_protocol.md", "pls_amendment":"02_audit/selected_pls_interpretation_protocol_amendment_01.md",
            "d_summary":"06_diagnostics/phase_d/results/phase_d_analysis_results.json", "d_patient":"06_diagnostics/phase_d/results/phase_d_patient_analysis_table.csv",
            "e_head":E+"headline_metrics.json", "e_lock":E+"results_lock.sha256", "e_patient":E+"patient_metrics.csv", "e_manifest":E+"participant_manifest.csv", "e_report":E+"replication_report.md",
            "e_harmonized":"07_publication/external_replication_osf_v32d4_wrist_publication_harmonization.json", "e_table":"07_publication/tables/table_4_external_replication_validation_design.md",
            "preproc":"02_audit/preprocessing_protocol.md", "preproc_config":"02_audit/preprocessing_config.json", "preproc_registry":"02_audit/preprocessing_candidate_registry.csv", "preproc_report":"02_audit/preprocessing_implementation_report.md",
            "model_registry":"02_audit/model_candidate_registry.csv", "joint_registry":"02_audit/joint_preprocessing_model_registry.csv",
            "parity_rule":"02_audit/predicted_vs_reference_display_limit_protocol.md", "parity_authority":"02_audit/final_publication_figure_table_protocol_amendment_01.md",
        }
        # Registry filenames are selected by their frozen basename, never by guessed data values.
        for alias in ("model_registry",):
            candidates=[r for r in self.rows if Path(r["source"]).name in ("model_registry.csv", "model_candidate_registry.csv")]
            if len(candidates)==1: names[alias]=str(Path(candidates[0]["source"]).relative_to(R))
        for alias, relative in names.items(): self.add(alias, relative)
        for i in range(1,6):
            self.add("b_inner"+str(i), B+f"runtime/outer_fold_{i:02d}/inner_candidate_summary.csv")
            self.add("b_predictions"+str(i), B+f"runtime/outer_fold_{i:02d}/outer_predictions_unreferenced.csv")
            lock=self.package(R / (B+f"runtime/outer_fold_{i:02d}/outer_prediction_lock.sha256"))
            for key in ("b_inner"+str(i), "b_predictions"+str(i)):
                self.require_record(lock, sha(self.paths[key]), self.paths[key].name)
        raw_pins={"metadata":("metadata.csv","42e49cb7281bd29425aae4e7dedabfa0c8105d48d94612d77b435924bc50cfdd"), "spectra":("spectra.npy","eb3d7a1c831fecd36d46a9c826abb8a65be419553ea3acbac9adbcd369fc5e3d"), "axis":("raman_axis.npy","883498f3e48a314ca68564378d931ec3dd768bf2c761e6cd455bdbc7135ab86c")}
        run=json.loads(self.paths["run_a"].read_text(encoding="utf-8"))
        for alias,(name,digest) in raw_pins.items():
            self.require_record(self.paths["audit"],digest,name)
            assert digest in json.dumps(run["source_hashes"])
            self.paths[alias]=self.pin(R/"01_raw_extracted"/name,digest,str(self.paths["audit"])+" / Report Provenance; "+str(self.paths["run_a"])+" / source_hashes")
        self.paths["clinical"]=self.governed(R/"02_audit/patient_clinical_summary.csv",self.paths["audit"])
        self.paths["fp_day"]=self.governed(R/(F+"subject_fingerprint_patient_day_results.csv"),self.paths["fp_lock"])
        self.paths["bootstrap"]=self.governed(R/(B+"final_evaluation/results/phase_b_paired_bootstrap_replicates.csv"),self.paths["b_lock"])
        c_lock_candidates=[r for r in self.rows if C+"final_evaluation/" in r["source"].replace("\\","/") and Path(r["source"]).suffix==".sha256"]
        assert len(c_lock_candidates)==1
        clock=self.package(c_lock_candidates[0]["source"])
        self.paths["c_predictions"]=self.governed(R/(C+"final_evaluation/phase_c_final_predictions_with_reference.csv"),clock)
        for alias in ("e_head","e_patient","e_report"):
            self.require_record(self.paths["e_lock"],sha(self.paths[alias]),self.paths[alias].name)
        previous=self.paths["e_lock"]
        for name in ("prediction_lock.sha256","split_lock.sha256","preparation_lock.sha256"):
            member=self.package(R/(E+name))
            self.require_record(previous,sha(member),name)
            previous=member
        self.require_record(previous,sha(self.paths["e_manifest"]),"participant_manifest.csv")
        bases=[("a","Phase_A_Training_Mean_Baseline_PostHoc_v1","8ad096c4e49709a3e7c07a40bdb7bc7649882fd422da922e65efece3907b6481"),("b","Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1","83451c95239621841fa6d696388d84c0f168388dd84f1bcf69616e2fc1a022b4"),("c","Phase_C_Calibration_Mean_Baseline_PostHoc_v1","f0f0245a0ee488f5e81599fe067e221ee1241abedacfe9f6846e15f33f51f3f8")]
        for phase,dirname,digest in bases:
            folder=W/"Publication_Audits"/dirname
            lock=self.pin(folder/"results_lock.sha256",digest,"user-approved completed baseline package anchor")
            for name in ("baseline_comparison.json","patient_metrics.csv","baseline_predictions_locked.csv"):
                target=folder/name
                if not target.exists():
                    options=[x for x in folder.iterdir() if (("patient" in x.name and x.suffix==".csv") if name=="patient_metrics.csv" else ("prediction" in x.name and x.suffix==".csv"))]
                    if len(options)!=1: raise RuntimeError("Ambiguous baseline payload "+name)
                    target=options[0]
                key=phase+"_base_"+{"baseline_comparison.json":"head","patient_metrics.csv":"patient","baseline_predictions_locked.csv":"pred"}[name]
                self.paths[key]=self.governed(target,lock)
        return self

    def manifest(self):
        return dict(scope="Consulted sources only, not a project-wide audit; source payloads remain in situ", records=sorted(self.records.values(),key=lambda x:x["path"]), aliases={k:str(v) for k,v in sorted(self.paths.items())}, missing=self.missing)

def compact_json(x,depth=0):
    if isinstance(x,dict): return {k:compact_json(v,depth+1) for k,v in x.items() if not isinstance(v,list) or len(v)<10}
    if isinstance(x,list): return x[:3]
    return x

if __name__ == "__main__":
    cat=Catalog().build()
    print("AUTHENTICATED",len(cat.records),"MISSING",cat.missing)
    for alias,p in cat.paths.items():
        if len(sys.argv)>1 and alias not in sys.argv[1:]: continue
        if p.suffix==".csv":
            rows=list(csv.DictReader(p.open(encoding="utf-8-sig",newline="")))
            print(alias,"ROWS",len(rows),"HEADER",list(rows[0]) if rows else [],"FIRST",rows[:1])
        elif p.suffix==".json": print(alias,json.dumps(compact_json(json.loads(p.read_text(encoding="utf-8"))),ensure_ascii=False)[:18000])
