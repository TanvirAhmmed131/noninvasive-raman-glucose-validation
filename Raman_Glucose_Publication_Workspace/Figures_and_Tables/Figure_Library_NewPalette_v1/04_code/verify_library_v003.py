"""Independent source-to-table and source-to-artist checks. Never calculates original errors."""
from pathlib import Path
import sys, csv, json, math, collections, bisect, argparse
from decimal import Decimal
from source_catalog_v001 import L, R, Catalog, sha, exclusive, json_bytes

def read(path): return list(csv.DictReader(Path(path).open(encoding="utf-8-sig",newline="")))
def load(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def eq(a,b,atol=0,rtol=0):
    a=float(a);b=float(b)
    assert math.isfinite(a) and math.isfinite(b) and abs(a-b)<=atol+rtol*abs(b), (a,b,atol,rtol)
def exact_rows(actual,source,extra=True):
    assert len(actual)==len(source)
    for a,b in zip(actual,source):
        for k,v in b.items():
            if k not in a: raise AssertionError("Missing source field "+k)
            try: eq(a[k],v)
            except ValueError: assert a[k]==v,(k,a[k],v)
def xy(snap,gid,x,y):
    if gid in ("a_model","b_model","c_model"): x=[float(v)-.08 for v in x]
    if gid in ("a_baseline","b_baseline","c_baseline"): x=[float(v)+.08 for v in x]
    found=[r for r in snap["artists"] if r["gid"]=="data_"+gid];assert len(found)==1,(gid,len(found))
    z=found[0]["xy"];assert len(z)==len(x)==len(y)
    for a,b,c in zip(z,x,y): eq(a[0],b);eq(a[1],c)

def verify(fid,folder):
    # Each invocation independently hashes the frozen binding and each original source.
    freeze=load(L/"00_plan/FREEZE_v001.json")
    for rel,digest in freeze["bindings"].items(): assert sha(L/rel)==digest
    catalog=load(L/"00_plan/SOURCE_MANIFEST_v001.json")
    for r in catalog["records"]: assert sha(r["path"])==r["expected_sha256"],r["path"]
    paths={k:Path(v) for k,v in catalog["aliases"].items()}
    def src(key): return read(paths[key])
    def obj(key): return load(paths[key])
    def tab(name): return read(folder/(name+".csv"))
    snap=load(folder/"artist_snapshot.json");meta=load(folder/"figure_record.json")
    assert meta["figure_id"]==fid and not snap["outside_canvas"]
    assert all(v==0 for v in meta["scientific_operation_counters"].values())
    details=[]
    if fid=="F01":
        r=tab("evidence_scope")[0];assert int(r["original_patients"])==obj("a_head")["n_patients"]==35
        assert int(r["original_spectra"])==obj("a_head")["n_spectra"]==4341
        assert int(r["external_main_participants"])==obj("e_head")["point_estimates"]["0:0:0"]["participants"]==45
        assert int(r["external_main_spectra"])==obj("e_head")["point_estimates"]["0:0:0"]["retained_spectra"]==353
    elif fid=="F02":
        import numpy as np
        raw=np.load(paths["spectra"],allow_pickle=False);axis=np.load(paths["axis"],allow_pickle=False);m=src("metadata")
        assert raw.shape==(4341,940) and len(axis)==940 and len(m)==4341
        assert [int(r["source_row"]) for r in m]==list(range(4341)) and len({r["spectrum_id"] for r in m})==4341
        rr=tab("raw_mean_sd");assert len(rr)==940
        for j,r in enumerate(rr):
            eq(r["raman_shift_cm_1"],axis[j]);assert int(r["axis_index"])==j
            mu=math.fsum(float(v) for v in raw[:,j])/4341
            sd=math.sqrt(math.fsum((float(v)-mu)**2 for v in raw[:,j])/4340)
            eq(r["raw_mean"],mu,atol=1e-8,rtol=5e-12);eq(r["raw_sample_sd"],sd,atol=1e-8,rtol=5e-12)
        exact_rows(tab("patient_counts"),sorted(src("patient_summary"),key=lambda r:int(r["patient_id"])))
        exact_rows(tab("stored_glucose_summary"),sorted(src("clinical"),key=lambda r:int(r["patient_id"])))
        xy(snap,"mean",axis,[float(r["raw_mean"]) for r in rr]);details.append("Independent math.fsum two-pass mean/SD, all 940 channels; scale-appropriate tolerance")
    elif fid=="F03":
        rr=tab("headline_and_own_baseline");assert len(rr)==6
        for r in rr:
            p=r["phase"].lower();j=obj(p+"_base_head");key=r["metric"]
            original=j[{"a":"original_phase_a_read_from_stored_headline","b":"original_phase_b_stored","c":"original_phase_c_stored"}[p]]
            eq(r["procedure"],original[key]);eq(r["baseline"],j["baseline"][key]);eq(r["stored_procedure_minus_baseline"],j["descriptive_phase_"+p+"_minus_baseline"][key])
        for p in ("a","b","c"):
            r=[x for x in rr if x["phase"].lower()==p];xy(snap,p+"_model",[0,1],[x["procedure"] for x in r]);xy(snap,p+"_baseline",[0,1],[x["baseline"] for x in r])
    elif fid=="F04":
        references={r["spectrum_id"]:r for r in src("metadata")};assert len(references)==4341
        for phase in ("a","b"):
            predictions=src("a_predictions") if phase=="a" else [r for i in range(1,6) for r in src("b_predictions"+str(i))]
            mp={r["spectrum_id"]:r for r in predictions};rr=tab("phase_"+phase+"_pairs")
            assert len(rr)==len(predictions)==len(mp)==4341 and set(mp)==set(references)=={r["spectrum_id"] for r in rr}
            for r in rr:
                p=mp[r["spectrum_id"]];m=references[r["spectrum_id"]]
                for k in ("patient_id","source_row"): assert r[k]==p[k]==m[k]
                assert r["outer_fold"]==p["outer_fold"]
                eq(r["reference_glucose_mmol_L"],m["glucose_mmol_L"]);eq(r["prediction_glucose_mmol_L"],p["prediction_glucose_mmol_L"])
            xy(snap,phase+"_pairs",[r["reference_glucose_mmol_L"] for r in rr],[r["prediction_glucose_mmol_L"] for r in rr])
        assert meta["extra"]["coordinate_limits"]==[-10,35];details.append("All 8682 identities/coordinates reconciled, no regenerated predictions")
    elif fid=="F05":
        rr=tab("inner_selection_scores");reg=[r for r in src("joint_registry") if r["selectable"]=="True"]
        assert len(rr)==1290 and len(reg)==129
        for phase in ("A","B"):
            source=src("a_inner") if phase=="A" else [r for i in range(1,6) for r in src("b_inner"+str(i))]
            mp={(int(r["outer_fold"]),r["joint_candidate_id"]):r for r in source};assert len(mp)==645
            for r in (x for x in rr if x["phase"]==phase):
                c=reg[int(r["candidate_index"])-1];assert r["joint_candidate_id"]==c["joint_candidate_id"]
                a=mp[(int(r["outer_fold"]),r["joint_candidate_id"])];assert r["valid"]==a["candidate_valid"]
                if r["valid"]=="True": eq(r["stored_inner_pb_mae_mmol_L"],a["patient_balanced_mae_mmol_L"])
                else: assert r["stored_inner_pb_mae_mmol_L"]=="" and r["invalid_reason"]==a["invalid_reason"]
            image=snap["images"][0 if phase=="A" else 1];assert image["shape"]==[129,5]
            for r in (x for x in rr if x["phase"]==phase): eq(image["values"][int(r["candidate_index"])-1][int(r["outer_fold"])-1],r["stored_inner_pb_mae_mmol_L"] if r["valid"]=="True" else -1)
    elif fid=="F06":
        ac=src("leak_across");re=src("leak_repeat");exact_rows(tab("stored_across_repeat_summary"),ac);exact_rows(tab("all_stored_repeats"),re);assert len(re)==80
        for metric in ("mae","rmse"):
            xy(snap,metric+"_mean",[r["severity_k"] for r in ac],[r["mean_pb_"+metric+"_mmol_L"] for r in ac])
            for seed in sorted({r["repeat_seed"] for r in re}):
                rs=sorted([r for r in re if r["repeat_seed"]==seed],key=lambda r:int(r["severity_k"]));xy(snap,metric+"_repeat_"+seed,[r["severity_k"] for r in rs],[r["pb_"+metric+"_mmol_L"] for r in rs])
    elif fid=="F07":
        rr=src("fp_day");ct=collections.Counter((int(r["patient_id"]),int(r["predicted_patient_id"])) for r in rr);total=collections.Counter(int(r["patient_id"]) for r in rr)
        counts=tab("identification_counts");pct=tab("identification_row_percent");assert len(counts)==len(pct)==1225 and sum(ct.values())==1065
        for a,b in zip(counts,pct):
            i=int(a["true_patient_id"]);j=int(a["predicted_patient_id"]);assert int(a["count"])==ct[i,j] and int(a["row_total"])==total[i]
            eq(b["row_percent"],100*ct[i,j]/total[i],atol=1e-10);eq(snap["images"][0]["values"][i-1][j-1],b["row_percent"])
        for r in src("fp_patient"): assert int(r["n_observed_days"])==total[int(r["patient_id"])]
        exact_rows(tab("stored_patient_summary"),sorted(src("fp_patient"),key=lambda r:int(r["patient_id"])));details.append("Independent Counter integer matrix and patient-day totals; row percentages tolerance 1e-10")
    elif fid=="F08":
        mp={x["source_field_identifier"]:x for x in obj("e_harmonized")["converted_items"]};rr=tab("external_stored_harmonization");assert len(rr)==22
        for r in rr:
            a=mp[r["source_field_identifier"]];eq(r["mg_dL"],a["original_unrounded_value"]);eq(r["mmol_L"],a["converted_unrounded_value"])
        for metric in ("PB_MAE","PB_RMSE"):
            for regime,name in (("0","PD"),("1","SL")):
                r=[x for x in rr if x["metric"]==metric and x["regime"]==regime];xy(snap,metric+"_"+name,[x["mmol_L"] for x in r],[2,1,0])
        text="\n".join(r["text"] for r in snap["text"])
        for r in rr:
            if r["regime"]=="contrast": assert format(float(r["mmol_L"]),".3f") in text
    elif fid=="F09":
        patients=src("c_patient");ranked=sorted(patients,key=lambda r:(Decimal(r["mae_mmol_L"]),int(r["patient_id"])));display=tab("mae_display_selection");assert len(display)==33
        for i,(a,b) in enumerate(zip(display,ranked),1):
            assert int(a["rank"])==i and a["patient_id"]==b["patient_id"] and (a["selected"]=="True")== (i in (9,17,25))
        selected=[(i,int(ranked[i-1]["patient_id"])) for i in (9,17,25)];assert meta["extra"]["illustrative_selection"]==[dict(rank=i,patient_id=p) for i,p in selected]
        pr={r["spectrum_id"]:r for r in src("c_predictions")};ba={r["spectrum_id"]:r for r in src("c_base_pred")};sp={r["spectrum_id"]:r for r in src("c_split")};seq=tab("all_patient_sequences");assert len(seq)==len(pr)==666
        for r in seq:
            p=pr[r["spectrum_id"]];b=ba[r["spectrum_id"]];s=sp[r["spectrum_id"]]
            for k in ("patient_id","source_row","analysis_day"): assert r[k]==p[k]==b[k]==s[k]
            assert s["benchmark_role"]=="validation";eq(r["glucose_mmol_L"],p["glucose_mmol_L"]);eq(r["prediction_mmol_L"],p["prediction_mmol_L"]);eq(r["calibration_mean_mmol_L"],b["prediction_glucose_mmol_L"])
        for i,pid in selected:
            r=[x for x in seq if int(x["patient_id"])==pid];assert [int(x["observation_index"]) for x in r]==list(range(1,len(r)+1))
            assert [(int(x["analysis_day"]),int(x["source_row"])) for x in r]==sorted((int(x["analysis_day"]),int(x["source_row"])) for x in r)
            xy(snap,"ref_"+str(pid),[x["observation_index"] for x in r],[x["glucose_mmol_L"] for x in r]);xy(snap,"prediction_"+str(pid),[x["observation_index"] for x in r],[x["prediction_mmol_L"] for x in r])
        bp={r["patient_id"]:r for r in src("c_base_patient")}
        for r in tab("all_patient_mae_pairs"):
            p=next(x for x in patients if x["patient_id"]==r["patient_id"]);eq(r["model_mae_mmol_L"],p["mae_mmol_L"]);eq(r["baseline_mae_mmol_L"],bp[r["patient_id"]]["mae_mmol_L"])
        details.append("Selection independently sorted using Decimal stored MAE; all 666 stored sequence identities checked")
    elif fid=="F10":
        for key,name,fold in (("pls4","fold04_stored_importance",4),("pls5","fold05_stored_importance",5)):
            s=src(key);exact_rows(tab(name),s);xy(snap,"fold_"+str(fold),[r["raman_shift_cm_1"] for r in s],[r["normalized_absolute_coefficient"] for r in s])
        exact_rows(tab("stored_consensus"),src("pls_consensus"))
        r=tab("stored_concordance")[0];j=obj("pls_summary")
        for k in ("pearson_signed_coefficients","spearman_absolute_coefficients"):eq(r[k],j[k])
    elif fid=="F11":
        import numpy as np
        raw=np.load(paths["spectra"],allow_pickle=False);axis=np.load(paths["axis"],allow_pickle=False);meta=src("metadata");r=next(x for x in src("raw_manifest") if x["figure_number"]=="8")
        ids=r["spectrum_ids"].split(";");indices=[399,1579,3021,3379,110,1699,2905,2537,3686,4048];rr=tab("frozen_representative_raw_spectra");assert len(rr)==9400
        for sid,row in zip(ids,indices):
            selected=[x for x in rr if x["spectrum_id"]==sid];assert len(selected)==940 and meta[row]["spectrum_id"]==sid
            for j,s in enumerate(selected): assert int(s["source_row"])==row and s["patient_id"]==meta[row]["patient_id"];eq(s["raman_shift_cm_1"],axis[j]);eq(s["raw_intensity"],raw[row,j])
            xy(snap,sid,axis,raw[row])
    elif fid=="F12":
        exact_rows(tab("frozen_preprocessing_pathways"),src("preproc_registry"));assert meta["extra"]["schematic_only"] and meta["extra"]["preprocessing_operations"]==0
        assert "All transformed arrays were ephemeral only. No processed array was saved." in paths["preproc_report"].read_text(encoding="utf-8")
    elif fid=="F13":
        a={r["patient_id"]:r for r in src("a_patient")};b={r["patient_id"]:r for r in src("b_patient")};rr=tab("stored_patient_errors");assert len(rr)==35
        for r in rr:
            for p,mp in (("a",a),("b",b)):
                for metric in ("mae","rmse"): eq(r["phase_"+p+"_"+metric+"_mmol_L"],mp[r["patient_id"]][metric+"_mmol_L"])
        for metric in ("mae","rmse"):
            for p in ("a","b"): xy(snap,metric.upper()+"_"+p.upper(),[r["phase_"+p+"_"+metric+"_mmol_L"] for r in rr],range(35))
    elif fid=="F14":
        original=src("bootstrap");assert len(original)==10000;table=tab("bootstrap_histogram_counts");assert len(table)==80
        for metric in ("mae","rmse"):
            values=[float(r["gap_"+metric+"_mmol_L"]) for r in original];rr=[r for r in table if r["metric"]==metric];edges=[float(r["lower_edge"]) for r in rr]+[float(rr[-1]["upper_edge"])]
            assert len(rr)==40;eq(edges[0],min(values));eq(edges[-1],max(values))
            for i,e in enumerate(edges):eq(e,min(values)+(max(values)-min(values))*i/40,atol=1e-12)
            ct=[0]*40
            for v in values: ct[min(39,bisect.bisect_right(edges,v)-1)]+=1
            assert ct==[int(r["count"]) for r in rr] and sum(ct)==10000
        for r in tab("stored_point_and_ci"):
            s=obj("b_head")["validation_optimism_gap"]["gap_"+r["metric"]];eq(r["point_estimate_mmol_L"],s["point_estimate_mmol_L"])
            for side in ("lower","upper"):eq(r["ci_"+side+"_mmol_L"],s["paired_ci_95_percentile_mmol_L"][side])
        details.append("Independent bisect counting of original vectors; 10000 per histogram; no resampling or new CI")
    elif fid=="F15":
        rr=sorted(src("d_patient"),key=lambda r:int(r["patient_id"]));exact_rows(tab("stored_depth_error_pairs"),rr)
        xy(snap,"depth_mae_pairs",[r["collection_depth_um"] for r in rr],[r["mae_mmol_L"] for r in rr]);assert len(rr)==35
        p=obj("d_summary")["primary"];a=tab("stored_primary_annotation")[0];eq(a["spearman_rho"],p["spearman_rho"]);eq(a["p_value"],p["monte_carlo_two_sided_p_value"])
        for side in ("lower","upper"):eq(a["ci_"+side],p["bootstrap_95_percent_ci"]["rho_ci_"+side])
    elif fid=="F16":
        eligible={r["participant_id"] for r in src("e_manifest") if r["main"]=="true"};assert len(eligible)==45
        original={(r["participant_id"],r["regime"]):r for r in src("e_patient") if r["cohort"]=="0" and r["budget"]=="0"};rr=tab("stored_external_participant_errors");assert len(rr)==90
        assert {r["participant_id"] for r in rr}==eligible and {r["regime"] for r in rr}=={"0","1"}
        for r in rr:
            a=original[r["participant_id"],r["regime"]];assert a["repetitions"]==r["repetitions"]=="5"
            for metric,key in (("mae","MAE_p_mg_dL"),("rmse","RMSE_p_mg_dL")):
                eq(r[metric+"_mg_dL"],a[key]);eq(r[metric+"_mmol_L"],float(a[key])/18.0,atol=1e-12)
        for metric in ("mae","rmse"):
            for reg,name in (("0","PD"),("1","SL")):
                t=[r for r in rr if r["regime"]==reg];xy(snap,metric+"_"+name,[r[metric+"_mmol_L"] for r in t],range(45))
    else: raise AssertionError("Unknown figure")
    # Check actual output format, page bounds, high resolution and parseable vector exports.
    import pymupdf
    from PIL import Image
    import xml.etree.ElementTree as ET
    pdfs=list(folder.glob("F*.pdf"));svgs=list(folder.glob("F*.svg"));pngs=list(folder.glob("F*.png"));assert len(pdfs)==len(svgs)==len(pngs)==1
    d=pymupdf.open(pdfs[0]);assert len(d)==1;page=d[0];expected=snap["figure_inches"]
    eq(page.rect.width,expected[0]*72,atol=.001);eq(page.rect.height,expected[1]*72,atol=.001)
    assert len(page.get_drawings())>0 and len(page.get_images())==0, "PDF must remain vector";d.close()
    im=Image.open(pngs[0]);dims=im.size;assert abs(dims[0]-expected[0]*600)<1.1 and abs(dims[1]-expected[1]*600)<1.1
    root=ET.parse(svgs[0]).getroot();assert root.tag.endswith("svg") and root.findall(".//{http://www.w3.org/2000/svg}path")
    for p in folder.glob("*"):
        if p.suffix in (".csv",".json"):
            b=p.read_bytes();assert not b.startswith(b"\xef\xbb\xbf") and b.endswith(b"\n") and b"\r" not in b;b.decode("utf-8")
    result=dict(status="NUMERICAL_AND_FORMAT_PASS",figure_id=fid,independent_checker=Path(__file__).name,checker_sha256=sha(__file__),source_manifest_sha256=sha(L/"00_plan/SOURCE_MANIFEST_v001.json"),details=details,actual_png_dimensions=list(dims),pdf_vector=True,all_forbidden_scientific_operations_zero=True,visual_review_required=True)
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--figures",nargs="+",required=True);parser.add_argument("--attempt",required=True);args=parser.parse_args()
    for fid in args.figures:
        folder=L/"working"/fid/args.attempt;result=verify(fid,folder);exclusive(folder/"independent_verification.json",json_bytes(result));print(fid,result["status"],flush=True)
