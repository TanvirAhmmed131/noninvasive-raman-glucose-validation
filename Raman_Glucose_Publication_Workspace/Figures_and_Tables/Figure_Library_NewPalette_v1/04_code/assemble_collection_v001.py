"""Collection-only assembly and additional independent display checks. No original metric code."""
import os
os.environ["MPLCONFIGDIR"]=r"C:\Users\admin\Desktop\Study\Raman_Glucose_Publication_Workspace\Figures_and_Tables\Figure_Library_NewPalette_v1\working\mplconfig"
import sys, json, csv, io, math, re, textwrap, argparse, datetime, zipfile, hashlib, ast
from pathlib import Path
from source_catalog_v001 import L,R,W,Catalog,sha,exclusive,json_bytes
from figure_specs_v001 import SPECS,PALETTE,BATCHES
from manage_library_v001 import existing
import render_library_v009 as revision9
base=revision9.base
from verify_library_v003 import verify
import pymupdf
from PIL import Image,ImageOps,ImageDraw,ImageFont
import xml.etree.ElementTree as ET

def check_code():
    record=json.loads((L/"00_plan/ASSEMBLY_CODE_FREEZE_v001.json").read_text(encoding="utf-8"))
    assert sha(__file__)==record["sha256"]
    base.verify_freeze()
    completed,files,last=existing();assert set(completed)==set(SPECS) and len(completed)==16
    # Every retained used code revision is independently checked, not only the base freeze.
    for p in sorted((L/"00_plan").glob("CODE_REVISION_*.json")):
        r=json.loads(p.read_text(encoding="utf-8"))
        version=int(r["version"][1:]);assert sha(L/"04_code"/f"render_library_v{version:03d}.py")==r["new_code_sha256"]
        if "independent_checker_sha256" in r:
            filename="verify_library_v002.py" if version==3 else "verify_library_v003.py"
            assert sha(L/"04_code"/filename)==r["independent_checker_sha256"]
    return completed,files,last

def text_table(rows):return base.csv_bytes(rows)
def read(path):return list(csv.DictReader(Path(path).open(encoding="utf-8-sig",newline="")))
def load(path):return json.loads(Path(path).read_text(encoding="utf-8"))

def actual_parity_svg_check():
    """Check actual SVG use positions against original identities, independent of plot tables."""
    manifest=load(L/"00_plan/SOURCE_MANIFEST_v001.json");paths=manifest["aliases"]
    metadata={r["spectrum_id"]:r for r in read(paths["metadata"])}
    ns={"s":"http://www.w3.org/2000/svg"};root=ET.parse(next((L/"02_figures/F04").glob("*.svg"))).getroot();counts={}
    for phase,idx in (("a",1),("b",2)):
        ax=root.find(".//s:g[@id='axes_"+str(idx)+"']",ns)
        patch=next(g for g in ax.findall("s:g",ns) if (g.attrib.get("id") or "").startswith("patch_"))
        nums=[float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?",patch.find("s:path",ns).attrib["d"])]
        xs=nums[0::2];ys=nums[1::2];left,right=min(xs),max(xs);top,bottom=min(ys),max(ys)
        point_group=ax.find(".//s:g[@id='data_"+phase+"_pairs']",ns);uses=point_group.findall(".//s:use",ns)
        predictions=read(paths["a_predictions"]) if phase=="a" else [r for i in range(1,6) for r in read(paths["b_predictions"+str(i)])]
        predictions=sorted(predictions,key=lambda r:int(r["source_row"]));assert len(uses)==len(predictions)==4341
        for use,p in zip(uses,predictions):
            m=metadata[p["spectrum_id"]];x=float(m["glucose_mmol_L"]);y=float(p["prediction_glucose_mmol_L"])
            ex=left+(x+10)/45*(right-left);ey=bottom-(y+10)/45*(bottom-top)
            assert abs(float(use.attrib["x"])-ex)<2e-6 and abs(float(use.attrib["y"])-ey)<2e-6
        counts[phase.upper()]=len(uses)
    return dict(status="PASS",actual_svg_coordinate_checks=counts,tolerance_svg_points=2e-6,source="original authenticated predictions and metadata, not exported plotting CSV")

def wrap_pdf(text,width,font,size):
    words=text.split();lines=[];line=""
    for word in words:
        proposed=(line+" "+word).strip()
        if font.text_length(proposed,fontsize=size)>width and line:lines.append(line);line=word
        else:line=proposed
    if line:lines.append(line)
    return lines

def build_reviews():
    completed,files,last=check_code();cat=Catalog().build();root_map=load(L/"00_plan/SOURCE_MANIFEST_v001.json")["aliases"]
    # Recheck final promoted data/artist records against originals, not just hashes.
    verifications=[]
    for fid in sorted(SPECS):
        record=load(L/"05_review"/fid/"figure_record.json");attempt=L/"working"/fid/record["attempt"]
        result=verify(fid,attempt);assert result["status"]=="NUMERICAL_AND_FORMAT_PASS";verifications.append(result)
        for p in (L/"01_plot_data"/fid).iterdir():assert sha(p)==sha(attempt/p.name)
        for p in (L/"02_figures"/fid).iterdir():assert sha(p)==sha(attempt/p.name)
    parity=actual_parity_svg_check()
    exclusive(L/"05_review/FINAL_NUMERICAL_RECHECK.json",json_bytes(dict(status="PASS",figures=verifications,actual_parity_svg_check=parity,all_consulted_sources_reauthenticated=len(cat.records))))
    registers=[];mappings=[];captions=[]
    old={"F01":"New evidence schematic (related to registered Figure1)","F02":"New dataset/QC display, derived raw summary", "F03":"Registered Figure1 redesigned with later baselines", "F04":"Registered Figure4", "F05":"New candidate-selection display", "F06":"Registered Figure2", "F07":"Registered Figure3 expanded with identification matrix", "F08":"Registered Figure5", "F09":"New temporal/baseline/sequence display", "F10":"Registered SupplementaryFigureS1; legacy basename figure_04", "F11":"Registered SupplementaryFigureS2; legacy raw QC figure08", "F12":"New schematic", "F13":"New patient-error display", "F14":"New display of stored bootstrap replicates", "F15":"New diagnostic display", "F16":"New external participant-error display"}
    for fid,s in sorted(SPECS.items()):
        regs=dict(figure_id=fid,question=s["title"],status="COMPLETE_VERIFIED_CANDIDATE",origin=s["kind"],sources=json.dumps({k:root_map[k] for k in s["sources"]},sort_keys=True),governing_records="00_plan/SOURCE_MANIFEST_v001.json / records / governing_locator",transformations=s["recipe"],interpretation_limits=s["caption"],plotted_data_directory="01_plot_data/"+fid,vector_and_png_directory="02_figures/"+fid,caption="03_captions/"+fid+".md",source_numbering=old[fid],final_manuscript_number="UNDECIDED",readiness="Numerical/visual QA passed; candidate editorial selection only")
        registers.append(regs);mappings.append(dict(candidate_id=fid,original_to_new=old[fid],new_kind=s["kind"],originals_modified=0));captions.append((L/"03_captions"/(fid+".md")).read_text(encoding="utf-8"))
    exclusive(L/"00_plan/FIGURE_REGISTER.csv",text_table(registers));exclusive(L/"00_plan/ORIGINAL_TO_NEW_MAPPING.csv",text_table(mappings));exclusive(L/"03_captions/ALL_CAPTIONS.md","# Candidate figure captions\n\n"+"\n".join(captions))
    exclusive(L/"00_plan/SOURCE_MANIFEST.csv",text_table(cat.manifest()["records"]))
    # Retain exact scope distinction of the current seven frozen registered figures.
    old_rows=[]
    for r in cat.figures:
        old_rows.append({k:r[k] for k in ("display_id","location","purpose","frozen_artifacts","numerical_sources","reference_only_dependencies","renderer_sources","authority_sources","exact_data_locators","limitations","verification_status")})
    exclusive(L/"00_plan/EXISTING_SEVEN_FIGURES.csv",text_table(old_rows))
    # Exact180mm-wide vector placement, with caption below on custom-height review pages.
    doc=pymupdf.open();font=pymupdf.Font("helv");page_width=210/25.4*72;figure_width=180/25.4*72;margin=(page_width-figure_width)/2
    contact=Image.new("RGB",(2400,2400),"white");draw=ImageDraw.Draw(contact);label_font=ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf",22)
    grayscale=Image.new("RGB",(2400,2400),"white");gdraw=ImageDraw.Draw(grayscale)
    for i,fid in enumerate(sorted(SPECS)):
        path=next((L/"02_figures"/fid).glob("*.pdf"));src=pymupdf.open(path);height=src[0].rect.height*figure_width/src[0].rect.width
        text=(L/"03_captions"/(fid+".md")).read_text(encoding="utf-8").split("\n\n",1)[1].strip();lines=wrap_pdf(text,figure_width,font,9)
        page_height=24+height+18+12*len(lines)+25;page=doc.new_page(width=page_width,height=page_height)
        page.insert_text((margin,15),fid+" | Candidate figure | original-size review",fontsize=9,fontname="helv")
        page.show_pdf_page(pymupdf.Rect(margin,24,margin+figure_width,24+height),src,0)
        for n,line in enumerate(lines):page.insert_text((margin,24+height+18+12*n),line,fontsize=9,fontname="helv")
        src.close();im=Image.open(next((L/"02_figures"/fid).glob("*.png"))).convert("RGB");im.thumbnail((570,540),Image.Resampling.LANCZOS)
        cx=(i%4)*600;cy=(i//4)*600;x=cx+(600-im.width)//2;y=cy+45+(540-im.height)//2
        contact.paste(im,(x,y));grayscale.paste(ImageOps.grayscale(im).convert("RGB"),(x,y))
        draw.text((cx+20,cy+12),fid+"  "+SPECS[fid]["title"][:35],fill="#202027",font=label_font)
        gdraw.text((cx+20,cy+12),fid+"  "+SPECS[fid]["title"][:35],fill="#202027",font=label_font)
    exclusive(L/"05_review/FIGURE_REVIEW.pdf",doc.tobytes(garbage=4,deflate=True));doc.close()
    for name,im in (("CONTACT_SHEET.png",contact),("CONTACT_SHEET_GRAYSCALE.png",grayscale)):
        out=io.BytesIO();im.save(out,format="PNG");exclusive(L/"05_review"/name,out.getvalue())
    # Practical auxiliary all33-patient overview using the already verified F09 plotting table.
    sequence=read(L/"01_plot_data/F09/all_patient_sequences.csv");patients=sorted({int(r["patient_id"]) for r in sequence});assert len(patients)==33
    from matplotlib.backends.backend_pdf import PdfPages
    import matplotlib.pyplot as plt
    out=io.BytesIO();aux_snapshots=[]
    with PdfPages(out,metadata={"Title":"Auxiliary Phase C all33 stored observation sequences","CreationDate":None,"ModDate":None}) as pp:
        for start in range(0,33,4):
            fig=base.newfig(10.0,"Phase C: all-patient stored sequence overview")
            gs=fig.add_gridspec(4,1,left=.12,right=.96,top=.91,bottom=.06,hspace=.89)
            for j,pid in enumerate(patients[start:start+4]):
                ax=fig.add_subplot(gs[j]);rr=[r for r in sequence if int(r["patient_id"])==pid]
                base.sequence_panel(ax,rr,"Patient "+str(pid),legend=False);ax.xaxis.set_major_locator(revision9.revision8.revision7.MaxNLocator(nbins=6,integer=True))
            fig.text(.12,.015,"Discrete observations; circles=reference, triangles=prediction; outlined amber=calibration mean",fontsize=8.5)
            snap=base.snapshot(fig);assert not snap["outside_canvas"];aux_snapshots.append(snap);pp.savefig(fig);plt.close(fig)
    exclusive(L/"05_review/F09_AUXILIARY_ALL33_SEQUENCES.pdf",out.getvalue())
    exclusive(L/"05_review/F09_AUXILIARY_ARTIST_SNAPSHOTS.json",json_bytes(aux_snapshots))
    seen={}
    for snap in aux_snapshots:
        for artist in snap["artists"]:
            if artist["gid"].startswith("data_ref_"):
                pid=int(artist["gid"].rsplit("_",1)[1]);rr=[r for r in sequence if int(r["patient_id"])==pid];assert len(artist["xy"])==len(rr)
                for xy,r in zip(artist["xy"],rr):assert xy==[float(r["observation_index"]),float(r["glucose_mmol_L"])]
                seen[pid]=len(rr)
            if artist["gid"].startswith("data_prediction_"):
                pid=int(artist["gid"].rsplit("_",1)[1]);rr=[r for r in sequence if int(r["patient_id"])==pid]
                for xy,r in zip(artist["xy"],rr):assert xy==[float(r["observation_index"]),float(r["prediction_mmol_L"])]
    assert len(seen)==33 and sum(seen.values())==666
    exclusive(L/"05_review/F09_AUXILIARY_VERIFICATION.json",json_bytes(dict(status="PASS",patients=33,observations=666,pages=9,source_table_sha256=sha(L/"01_plot_data/F09/all_patient_sequences.csv"),no_new_scientific_calculation=True,all_original_sources_rechecked=True)))
    # Render actual review PDF pages for final visual QA; working previews only.
    review=pymupdf.open(L/"05_review/FIGURE_REVIEW.pdf");assert len(review)==16
    for i in range(16):exclusive(L/"working/collection_review_a001"/f"page_{i+1:02d}.png",review[i].get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False).tobytes("png"))
    review.close()
    aux=pymupdf.open(L/"05_review/F09_AUXILIARY_ALL33_SEQUENCES.pdf");assert len(aux)==9
    for i in range(9):exclusive(L/"working/collection_review_a001"/f"aux_{i+1:02d}.png",aux[i].get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False).tobytes("png"))
    aux.close()
    summary=dict(status="REVIEW_ASSETS_READY",figures=16,pending=[],source_records=len(cat.records),review_pages=16,auxiliary_pages=9,parity_svg_check=parity,source_payloads_copied=False)
    exclusive(L/"05_review/COLLECTION_REVIEW_MANIFEST.json",json_bytes(dict(summary=summary,files={p.relative_to(L).as_posix():sha(p) for p in L.rglob("*") if p.is_file() and not p.is_relative_to(L/"working")})))
    print(json.dumps(summary))

def finalize():
    completed,files,last=check_code();cat=Catalog().build();review=load(L/"05_review/COLLECTION_REVIEW_MANIFEST.json")
    for rel,digest in review["files"].items():assert sha(L/rel)==digest,rel
    qa="""# Figure library QA report

Status: PASS — all16 scientifically supported candidate figures complete; no PENDING_SOURCE.

## Numerical and source integrity

115 consulted source/authority bindings (114 external files plus this run's identity) authenticated against supplied pins and existing package/lock/governing records; all rehashed unchanged at finalization. This is a consulted-source audit, not a new project-wide audit. The seven current publication figures were distinguished from legacy basenames and inspected without modification. Reference-only numerical dependencies stay at their exact original paths; no large raw or original prediction file is copied. Source manifest records exact expected/current hashes and governing locators.

Separate verification reads original sources afresh, checks exported full-precision plotting tables and actual plotted artist arrays; final parity verification also parses actual SVG marker positions against all4341 original identities perphase, independent of exported plotting CSVs. All integer counts/identity membership exact; spectral summaries checked by independent math.fsum/two-pass arithmetic with scale-appropriate tolerances; row percentages and unit conversions checked against frozen rules. Each stored bootstrap histogram totals10000, without generating any resamples. PhaseC ranks9/17/25 identify patients27/26/6, verified from stored MAE/tie rules. All666 sequence identities are traceable, including the auxiliary all33 display.

## Visual and format QA

Every candidate PDF was rendered and reviewed at its intended180mm width in color and grayscale. Labels, units, legends, markers, line styles, axis geometry, clipping and annotation placement were checked. Circles/squares/triangles and line styles make meaning redundant with color. Amber rules/markers have dark outlines. Default tick font8.5pt; principal text9pt or larger. Actual PDF and SVG figure exports remain vector; PNGs are600dpi. The combined review uses180mm-wide vector placement at original size with captions on custom-height pages. Contact sheets are thumbnails, not publication-size proofs. Dense patient/matrix figures should not be reduced to single-column width.

Failed/intermediate layout attempts are preserved under working/. Every used correction is versioned with a pre-use reason/hash; no frozen source result, cohort, metric definition or scientific recipe changed. The registry display-index schema correction uses authenticated physical row order, because selection_order is policy text, not a numeric column. Earlier code versions remain preserved. Original input artifacts and completed/checkpointed outputs were never overwritten. Checkpoints are append-only and hash-chain their predecessors.

## Scientific operation boundary

Original model fitting/refitting=0; preprocessing applications=0; prediction generation=0; original performance-metric recalculation=0; new CI/bootstrap/test/correlation/p-value/patient-win/cross-dataset inferential calculations=0. New descriptive display work is limited to F02 raw mean/sample SD, F07 count matrix/row percentages, F09 prespecified rank-based illustration, F14 histograms of existing resamples, and publication-unit conversion/display indexing. Some unfinished layouts regenerated the same authorized summaries in new preserved attempts, never new scientific recipes. F12 is schematic only.

## Limits

Figures are candidates; final manuscript placement/numbering remains undecided. PhaseA/B compare complete selected procedures, not a causal identity effect. PhaseC is approximate personal temporal calibration, not unseen-patient evaluation. Baselines are post-hoc after original outcomes were known, with no new CI or significance test. PhaseB cross-fitting does not restore global/historical blinding. Repeat SD is not CI; existing CIs are conditional on locked predictions. PLS covers two selected folds in different fitted feature spaces; fingerprint is descriptive; depth is observational. External replication is methodological, not model transfer or within-person tracking; no cross-dataset pooling or inference. No biochemical or clinical/deployment claim and no journal acceptance claim follows.

## Preservation and packaging

Writes confined to the new library. Original research, manuscript, figures, locks, baseline packages, completed Paper Source Package and all pre-existing outside materials remain unchanged. No access to the old Desktop workspace. SHA256SUMS.txt covers all retained deliverables including the ZIP, excludes itself and the entire working/ attempt/cache directory. The ZIP excludes itself and the outer receipt, and does not include source datasets or original prediction files. Its exact member list and byte hashes are verified. This is not a self-contained attachment or raw-data archive.
"""
    exclusive(L/"05_review/QA_REPORT.md",qa)
    readme="""# Raman Glucose candidate figure library — NewPalette v1

All16 candidate figures F01-F16 passed numerical and visual QA. Start with [figure review](05_review/FIGURE_REVIEW.pdf), [contact sheet](05_review/CONTACT_SHEET.png), [all captions](03_captions/ALL_CAPTIONS.md), [register](00_plan/FIGURE_REGISTER.csv), and [QA report](05_review/QA_REPORT.md). Each figure has PDF/SVG vector and600dpi PNG in02_figures/Fxx. Full-precision plotted data in01_plot_data/Fxx distinguish extracted source values from new display summaries. F09 also has a9-page all33-patient sequence overview under05_review.

The library is a separate visualization amendment, not a manuscript edit or new modeling study. The research manuscript and frozen publication artifacts remain unchanged. Final main/supplementary numbering and journal choice are not made here. See03_captions for task-specific limitations and post-hoc baseline disclosures; F12 is schematic only.

## Traceability

00_plan contains the frozen figure protocol/specifications,115-source manifest with governing locators, original seven-figure register extract, code freezes/revisions, environment and append-only checkpoints.04_code preserves the initial renderer and every used revision, plus independent checkers and this collection assembler. Execute nothing from the original research code. The exact required interpreter/environment is recorded in00_plan/ENVIRONMENT_v001.json. No packages were installed.

## Reproducibility and resumption

RUN_IDENTITY.json uniquely identifies this run. Verify its hash, all freeze/revision/checkpoint bindings, completed hashes, environment and consulted originals before any continuation. Existing verified outputs and attempts must not be overwritten; new requests need a separately recorded amendment/version and exclusive new outputs. No current continuation is required: this collection is complete. Historical failed/incomplete attempts remain unchanged inworking/, which is not part of the ZIP or final checksum payload. Never run the render CLI again against completed figure IDs.

## Archive and checksum rules

Figure_Library_NewPalette_v1.zip contains the retained deliverable payload, not raw source binaries, itself or the outerSHA256SUMS.txt (self-reference avoidance). ARCHIVE_MEMBERS.json gives the exact payload list/hash. SHA256SUMS.txt covers retained final files plus ZIP, excluding itself andworking/. Archive byte checks and CRC were performed after writing. Source paths and SHA256 identities are references to approved original evidence, not a redistribution of the research datasets. No old Desktop workspace was accessed.

Exact authorized write root: C:/Users/admin/Desktop/Study/Raman_Glucose_Publication_Workspace/Figures_and_Tables/Figure_Library_NewPalette_v1
"""
    exclusive(L/"README.md",readme)
    final=dict(status="COMPLETE_AND_VERIFIED",completed_ids=sorted(SPECS),pending_ids=[],source_records_reauthenticated=len(cat.records),environment=base.environment(),originals_unchanged=True,scientific_counters=dict(original_model_fits=0,preprocessing_operations=0,predictions_generated=0,original_metrics_recalculated=0,new_confidence_intervals=0,bootstrap_draws=0,new_correlations=0,new_tests=0,patient_win_counts=0,cross_dataset_inference=0),new_display_recipes=["F02 mean/sampleSD","F07 count matrix/rowpercent","F09 fixed rank selection","F14 40-bin histograms","external unit conversion/display indexing"],last_figure_checkpoint=last.relative_to(L).as_posix(),last_figure_checkpoint_sha256=sha(last),write_root=str(L),created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),working_excluded=True)
    exclusive(L/"00_plan/FINAL_COLLECTION_STATUS.json",json_bytes(final))
    # Member inventory excludes itself by design; ZIP includes the inventory file too.
    payload=sorted(p for p in L.rglob("*") if p.is_file() and not p.is_relative_to(L/"working") and p.name not in ("SHA256SUMS.txt","Figure_Library_NewPalette_v1.zip"))
    member_records=[dict(path=p.relative_to(L).as_posix(),sha256=sha(p),bytes=p.stat().st_size) for p in payload]
    exclusive(L/"ARCHIVE_MEMBERS.json",json_bytes(dict(excludes=["working/","SHA256SUMS.txt","Figure_Library_NewPalette_v1.zip","ARCHIVE_MEMBERS.json (self only)"],payload_members=member_records)))
    payload.append(L/"ARCHIVE_MEMBERS.json");payload=sorted(payload)
    archive=L/"Figure_Library_NewPalette_v1.zip"
    # Exclusive binary descriptor, never a default-overwrite ZipFile path.
    fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_BINARY",0),0o600)
    with os.fdopen(fd,"wb") as f:
        with zipfile.ZipFile(f,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
            for p in payload:z.write(p,p.relative_to(L).as_posix())
        f.flush();os.fsync(f.fileno())
    with zipfile.ZipFile(archive,"r") as z:
        assert z.testzip() is None and sorted(z.namelist())==sorted(p.relative_to(L).as_posix() for p in payload)
        for p in payload:assert hashlib.sha256(z.read(p.relative_to(L).as_posix())).hexdigest()==sha(p)
    receipt_payload=sorted(payload+[archive]);receipt="".join(sha(p)+"  "+p.relative_to(L).as_posix()+"\n" for p in receipt_payload)
    exclusive(L/"SHA256SUMS.txt",receipt)
    assert len(receipt.splitlines())==len(receipt_payload)
    for line in receipt.splitlines():digest,rel=line.split("  ",1);assert sha(L/rel)==digest
    print(json.dumps(dict(status="COMPLETE_AND_VERIFIED",figures=16,pending=[],retained_deliverables_checked=len(receipt_payload),zip_members=len(payload),zip_sha256=sha(archive),final_checksum_sha256=sha(L/"SHA256SUMS.txt"),source_files_unchanged=len(cat.records)),indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("action",choices=["review_assets","finalize"]);a=p.parse_args()
    if a.action=="review_assets":build_reviews()
    else:finalize()
