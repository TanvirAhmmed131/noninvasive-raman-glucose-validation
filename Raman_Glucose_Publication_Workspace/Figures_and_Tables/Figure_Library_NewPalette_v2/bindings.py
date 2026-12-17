"""Authenticate frozen inputs; no research code is loaded."""
from pathlib import Path
from decimal import Decimal
import csv, hashlib, importlib.metadata as md, json, re, sys

ROOT = Path(__file__).resolve().parent
STUDY = ROOT.parents[2]
RESEARCH = STUDY / "Raman_Glucose_Project"
WORKSPACE = ROOT.parents[1]
V1 = ROOT.with_name("Figure_Library_NewPalette_v1")
PIN = "1b23ba80d535fcbdadb91d16cb614264d40e07a67c089c04550947fa03c9e68f"
IDS = [f"F{i:02}" for i in range(1, 17)]
BATCHES = [IDS[:3], IDS[3:6], IDS[6:9], IDS[9:12], IDS[12:14], IDS[14:]]
EXPECTED = {"matplotlib":"3.10.8","pypdf":"6.19.0","PyMuPDF":"1.28.2","Pillow":"12.1.1","numpy":"2.2.6"}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def sha(p):
    with Path(p).open("rb") as f:
        h = hashlib.sha256()
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
    return h.hexdigest()

def js(p): return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def rows(p):
    with Path(p).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))
def tab(fid, name): return rows(V1 / "01_plot_data" / fid / (name + ".csv"))
def out(p, data):
    p = ROOT / p
    require(p.resolve().is_relative_to(ROOT), f"outside write scope: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("xb") as f: f.write(data if isinstance(data,bytes) else data.encode("utf-8"))
def jot(p, x): out(p,json.dumps(x, indent=2, ensure_ascii=False, allow_nan=False)+"\n")

def env():
    versions = {k:md.version(k) for k in EXPECTED}
    py = Path(r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe")
    require(sys.version_info[:3] == (3,10,11) and Path(sys.executable) == py and sys.dont_write_bytecode and versions == EXPECTED, "Environment mismatch")
    return dict(python=sys.version.split()[0], executable=sys.executable, packages=versions, bytecode_disabled=True)

def receipt(p):
    result={}
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip(): continue
        d, r = line.split(maxsplit=1)
        r=r.strip().replace("\\","/")
        require(re.fullmatch("[0-9a-fA-F]{64}",d) and r not in result, f"invalid receipt {p}: {r}")
        result[r]=d.lower()
    return result

def authenticate():
    require(sha(V1/"SHA256SUMS.txt")==PIN,"v1 manifest pin mismatch")
    v1=receipt(V1/"SHA256SUMS.txt")
    for r,d in v1.items():
        p=(V1/r).resolve()
        require(p.is_relative_to(V1) and sha(p)==d,f"v1 payload mismatch: {r}")
    found={p.relative_to(V1).as_posix() for p in V1.rglob("*") if p.is_file() and p.relative_to(V1).parts[0]!="working" and p.name!="SHA256SUMS.txt"}
    require(found==set(v1),"v1 final payload membership mismatch")
    manifest=js(V1/"00_plan/SOURCE_MANIFEST_v001.json")
    bindings={}
    def bind(p,d,authority):
        p=Path(p).resolve()
        require(p.is_relative_to(RESEARCH) or p.is_relative_to(WORKSPACE),f"outside active Study workspace: {p}")
        require(sha(p)==d,f"source mismatch: {p}")
        previous=bindings.get(str(p))
        require(previous is None or previous["sha256"]==d,f"conflicting binding: {p}")
        bindings[str(p)]=dict(sha256=d,authority=authority)
        return p
    for r in manifest["records"]:
        bind(r["path"],r["expected_sha256"],r["governing_locator"])
    package=WORKSPACE/"Paper_Source_Packages/Raman_Glucose_Paper_Source_v1_2026-11-02/00_SCOPE/SOURCE_MANIFEST.csv"
    require(str(package) in bindings,"package manifest is not pinned by v1")
    pk={Path(r["source"]):r for r in rows(package)}
    def original(rel):
        p=RESEARCH/rel
        if str(p) in bindings: return p
        r=pk[p]
        require(r["sha256"]==r["expected_sha256"]==r["verified_source_sha256"],f"package source binding disagreement: {p}")
        return bind(p,r["sha256"],f"{package} / {r['id']}")
    audit=original("02_audit/audit_report.md").read_text(encoding="utf-8")
    require(re.search(r"(?s)## 13[.\s].*?Unique flagged spectra: 388 \(8\.938032711356831%\)",audit) is not None,"QC annotation binding")
    protocol=original("02_audit/leakage_severity_analysis_protocol.md").read_text(encoding="utf-8")
    candidate="PP02_SG15P1_SNV_MC__RIDGE_A0001"
    require(candidate in protocol and "common selected Phase B winner in all five" in protocol,"probe provenance")
    budget=original("02_audit/external_replication_osf_v32d4_wrist_protocol_part_b.md").read_text(encoding="utf-8")
    require("180 training spectra per outer fold" in budget.split("### Prespecified matched-count sensitivity",1)[1].split("\n### ",1)[0],"matched count binding")
    base=WORKSPACE/"Publication_Audits/Phase_B_Patient_Training_Mean_Baseline_PostHoc_v1"
    lock=base/"results_lock.sha256"
    require(str(lock) in bindings,"missing baseline lock")
    note=bind(base/"verification_report.md",receipt(lock)["verification_report.md"],str(lock)).read_text(encoding="utf-8")
    boundary=note.split("## Honest reference-access boundary",1)[1].split("\n## ",1)[0]
    require(all(s in boundary for s in ("development in four folds","excludes every target in its own test fold","No global unseen-evaluation-glucose")),"baseline boundary")
    ar="05_modeling/participant_disjoint_nested_cv_phase_a"
    br="05_modeling/phase_b_random_spectrum_leakage"
    al=original(ar+"/outer_prediction_lock_manifest.json")
    a_locks=js(al)["outer_fold_locks"]
    scores={(r["phase"],int(r["outer_fold"]),r["joint_candidate_id"]):r for r in tab("F05","inner_selection_scores")}
    require(len(scores)==1290 and all(sum(k[0]==p and k[1]==f for k in scores)==129 for p in "AB" for f in range(1,6)),"heatmap grid membership")
    selections=[]
    for phase,folder in [("A",ar+"/checkpoints"),("B",br+"/runtime")]:
        for fold in range(1,6):
            prefix=f"{folder}/outer_fold_{fold:02}"
            lockrel=prefix+"/outer_prediction_lock.sha256"
            rec=bind(RESEARCH/lockrel,a_locks[str(fold)],str(al)) if phase=="A" else original(lockrel)
            selrel=prefix+"/outer_selection.json"
            sel=bind(RESEARCH/selrel,receipt(rec)[selrel],str(rec))
            j=js(sel)
            cid=j["selected_joint_candidate_id"]
            r=scores[phase,fold,cid]
            require(j["outer_fold"]==fold and r["valid"]=="True","selection mapping mismatch")
            selections.append(dict(phase=phase,outer_fold=fold,selected_joint_candidate_id=cid,candidate_index=int(r["candidate_index"]),selection_sha256=sha(sel),fold_lock_sha256=sha(rec)))
    require(len({r["selected_joint_candidate_id"] for r in selections[:5]})==5 and selections[0]["selected_joint_candidate_id"]=="PP00_RAW_MC__DUMMY_MEAN","Phase A configuration assertion")
    require(all(r["selected_joint_candidate_id"]==candidate for r in selections[5:]),"Phase B configuration assertion")
    summary=js(original("06_diagnostics/subject_fingerprint_analysis/subject_fingerprint_summary.json"))
    keys=("patient_macro_top1_identification_accuracy","pooled_patient_day_top1_accuracy")
    accuracy={k:summary[k] for k in keys}
    require(all(float(tab("F07","stored_headline")[0][k])==accuracy[k] for k in keys),"accuracy v1/source mismatch")
    require([f"{accuracy[k]:.3f}" for k in keys]==["0.837","0.840"],"accuracy display values")
    depth=rows(original("06_diagnostics/phase_d/results/phase_d_patient_analysis_table.csv"))
    cols=("patient_id","collection_depth_um","mae_mmol_L")
    def pairs(rs): return sorted(tuple(Decimal(r[k]) for k in cols) for r in rs)
    require(pairs(depth)==pairs(tab("F15","stored_depth_error_pairs")) and len(depth)==35 and sum(Decimal(r["collection_depth_um"])==250 for r in depth)==9,"depth coordinates/count")
    ext=rows(original("08_external_replication/OSF_V32D4_wrist_replication_v1/participant_manifest.csv"))
    excluded=[r for r in ext if r["participant_id"]=="17"]
    require(len(excluded)==1 and "V17" in excluded[0].values() and "no_raw_spectra" in excluded[0].values(),"V17 provenance")
    extp=tab("F16","stored_external_participant_errors")
    ids={int(r["participant_id"]) for r in ext if r["participant_id"]!="17"}
    require(len(ids)==45 and len(extp)==90 and {(int(r["participant_id"]),r["regime"]) for r in extp}=={(i,s) for i in ids for s in ("0","1")} and all(r["cohort"]==r["budget"]=="0" and r["divisor"]=="18" for r in extp),"external cohort mismatch")
    return dict(v1_manifest_sha256=PIN, v1_entries=v1, sources=bindings, selections=selections, f07_accuracy=accuracy, f02_flags=388, f02_percent_display="8.9%", f08_training_spectra_per_outer_fold=180, f15_at_250_um=9, f16_exclusion=excluded[0])

def check_inputs(auth):
    require(sha(V1/"SHA256SUMS.txt")==PIN,"v1 manifest changed")
    for r,d in auth["v1_entries"].items():
        require(sha(V1/r)==d,f"v1 payload changed: {r}")
    for p,b in auth["sources"].items():
        require(sha(p)==b["sha256"],f"frozen source changed: {p}")
