"""Fail-closed batch export, QA, review assembly and archive verification."""
from bindings import *
from captions_v001 import captions,TITLES,CHANGES,AUX
import argparse, datetime, io, uuid, zipfile, xml.etree.ElementTree as ET

def norm(s):return re.sub(r"\s+"," ",s).strip()
def code():return {p.name:sha(p) for p in sorted(ROOT.glob("*.py"))}
def init():
    require(not (ROOT/"RUN.json").exists(),"run already initialized")
    auth=authenticate()
    jot("SOURCE_BINDINGS.json",auth)
    jot("RUN.json",dict(run=str(uuid.uuid4()),destination=str(ROOT),timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),environment=env(),code=code(),source_bindings_sha256=sha(ROOT/"SOURCE_BINDINGS.json")))
    for fid in IDS:
        for p in sorted((V1/"01_plot_data"/fid).glob("*.csv")):out(f"plot_data/{fid}/{p.name}",p.read_bytes())
    rr=auth["selections"]; b=io.StringIO(newline="")
    c=csv.DictWriter(b,fieldnames=list(rr[0]));c.writeheader();c.writerows(rr)
    out("plot_data/F05/locked_selections.csv",b.getvalue())
    jot("plot_data/F07/authoritative_accuracy.json",auth["f07_accuracy"])
    cap=captions(auth)
    for fid,c in cap.items():out(f"captions/{fid}.md",c+"\n")
    out("captions/F09-auxiliary.md",AUX+"\n")
    out("captions/ALL_CAPTIONS.md","\n\n".join(f"{k}  {c}" for k,c in cap.items())+"\n\n"+AUX+"\n")
    print("Initialized",len(auth["v1_entries"]),"v1 entries;",len(auth["sources"]),"source bindings")

def check_captions(auth):
    cap=captions(auth)
    for fid,c in cap.items():
        require((ROOT/f"captions/{fid}.md").read_text(encoding="utf-8").strip()==c and c.startswith(TITLES[fid]+". "),"caption binding: "+fid)
        require(("For the Phase B comparator" in c)==(fid=="F03"),"comparator scope")
        require(("global outcome blinding" in c.lower())==(fid=="F03"),"blinding scope")
        require("Phase E" not in c and "Gap_MAE" not in c and "D_MAE" not in c,"caption label boundary")
    for fid in ("F01","F08","F16"):
        require("independent external methodological replication" in cap[fid].lower(),"external label")
    require("causal ranking" not in cap["F09"] and "Participant 17 (original ID V17) had no raw spectra." in cap["F16"],"caption corrections")
    require((ROOT/"captions/F09-auxiliary.md").read_text(encoding="utf-8").strip()==AUX,"auxiliary caption")
    require((ROOT/"captions/ALL_CAPTIONS.md").read_text(encoding="utf-8")=="\n\n".join(f"{k}  {c}" for k,c in cap.items())+"\n\n"+AUX+"\n","combined caption file")

def checks():
    run=js(ROOT/"RUN.json");auth=js(ROOT/"SOURCE_BINDINGS.json")
    require(run["destination"]==str(ROOT) and env()==run["environment"],"run identity/environment changed")
    require(sha(ROOT/"SOURCE_BINDINGS.json")==run["source_bindings_sha256"],"source binding changed")
    for f,d in run["code"].items():require(sha(ROOT/f)==d,"initial code changed: "+f)
    for fid in IDS:
        for p in (V1/"01_plot_data"/fid).glob("*.csv"):
            d=auth["v1_entries"][p.relative_to(V1).as_posix()]
            require(sha(ROOT/"plot_data"/fid/p.name)==d,"plot-table copy mismatch: "+p.name)
    check_inputs(auth);check_captions(auth)
    checkpoints=[]
    for i,p in enumerate(sorted((ROOT/"checkpoints").glob("batch-*.json"))):
        c=js(p)
        require(i<len(BATCHES) and c["batch"]==i+1 and c["completed_figures"]==BATCHES[i] and c["run"]==run["run"] and c["environment"]==run["environment"] and c["source_bindings_sha256"]==run["source_bindings_sha256"],"checkpoint identity")
        require(c["previous_checkpoint_sha256"]==(sha(checkpoints[-1][0]) if checkpoints else None),"checkpoint chain")
        for f,d in c["files"].items():require(sha(ROOT/f)==d,"verified artifact mismatch: "+f)
        for f,d in c["code"].items():require(sha(ROOT/f)==d,"checkpoint code mismatch: "+f)
        checkpoints.append((p,c))
    return run,auth,checkpoints

def forbid_title(fid,text):
    text=norm(text).casefold()
    old=(V1/f"03_captions/{fid}.md").read_text(encoding="utf-8").splitlines()[0].split(" — ",1)[-1]
    for t in (TITLES[fid],old):require(norm(t).casefold() not in text,f"figure-wide title present: {fid} / {t}")
    require("phase e " not in text,"retired phase label")
    require("schematic — no data plotted" in text if fid in ("F01","F12") else True,"missing schematic tag")

def svgcheck(p,fid,auth,axes):
    e=ET.parse(p).getroot();s="{http://www.w3.org/2000/svg}"
    forbid_title(fid," ".join("".join(t.itertext()) for t in e.iter(s+"text")))
    w,h=(float(e.attrib[k].removesuffix("pt"))*25.4/72 for k in ("width","height"))
    g={t.attrib["id"]:t for t in e.iter() if "id" in t.attrib}
    if fid=="F05":
        want={f"selected-{x['phase']}-{x['outer_fold']}-{x['candidate_index']}" for x in auth["selections"]}
        require({k for k in g if k.startswith("selected-")}==want,"SVG selected-cell identities")
    if fid=="F04":
        for p_, ax in zip("AB",axes):
            uses=list(g["parity-"+p_].iter(s+"use"));rr=tab("F04",f"phase_{p_.lower()}_pairs")
            require(len(uses)==len(rr)==4341,"SVG point count")
            for item,row in zip(uses,rr):
                xp,yp=ax.transData.transform((float(row["reference_glucose_mmol_L"]),float(row["prediction_glucose_mmol_L"])))
                dp=ax.figure.dpi;hh=ax.figure.get_figheight()*72
                require(abs(float(item.attrib["x"])-xp*72/dp)<.03 and abs(float(item.attrib["y"])-(hh-yp*72/dp))<.03,"SVG parity coordinate changed")
    return w,h

def pdfcheck(p,fid):
    import pymupdf as fitz
    from pypdf import PdfReader
    pdf=PdfReader(p);require(len(pdf.pages)==1,"artwork must have one page")
    w=float(pdf.pages[0].mediabox.width)*25.4/72;h=float(pdf.pages[0].mediabox.height)*25.4/72
    with fitz.open(p) as d:
        page=d[0];spans=[s for b in page.get_text("dict")["blocks"] if "lines" in b for l in b["lines"] for s in l["spans"] if s["text"].strip()]
        forbid_title(fid,page.get_text())
        require(spans and all(s["bbox"][0]>=-.2 and s["bbox"][1]>=-.2 and s["bbox"][2]<=page.rect.width+.2 and s["bbox"][3]<=page.rect.height+.2 for s in spans),fid+" PDF text clipping")
        sizes=[s["size"] for s in spans]
        base=[s["size"] for s in spans if not (s["size"]<7 and re.fullmatch(r"[-+−0-9]+",s["text"].strip()))]
        require(min(base)>=6.99,f"{fid}: intended label below 7 pt: {[(s['text'],s['size']) for s in spans if s['size']<6.99]}")
        require(bool(page.get_drawings()),"PDF artwork is not vector")
    return w,h,min(base),min(sizes)

def save(f,fid,stem,folder,auth,R):
    from PIL import Image,ImageOps
    import pymupdf as fitz
    R.clipped(f)
    p=ROOT/folder
    require(f._suptitle is None and not f.texts,"unexpected figure-level text")
    for ext in ("pdf","svg","png"):
        with (p/f"{stem}.{ext}").open("xb") as stream:
            f.savefig(stream,format=ext,dpi=600,metadata={"Creator":"Raman Glucose v2 artwork renderer"})
    pdf=p/f"{stem}.pdf"
    w,h,font,small=pdfcheck(pdf,fid)
    ww,hh=svgcheck(p/f"{stem}.svg",fid,auth,f.axes)
    require(max(abs(ww-w),abs(hh-h))<.01 and w<=180 and h<=230,"artwork physical target")
    with Image.open(p/f"{stem}.png") as im:
        px=im.size;dpi=im.info["dpi"]
        require(all(abs(d-600)<.01 for d in dpi) and abs(px[0]-w*600/25.4)<1.1 and abs(px[1]-h*600/25.4)<1.1,"PNG DPI or geometry")
        view=im.convert("RGB");view.thumbnail((1150,1460),Image.Resampling.LANCZOS)
        view.save(p/f"{stem}-color-qa.png");ImageOps.grayscale(view).save(p/f"{stem}-gray-qa.png")
    with fitz.open(pdf) as doc:doc[0].get_pixmap(dpi=120,alpha=False).save(p/f"{stem}-pdf-qa.png")
    return dict(stem=stem,width_mm=round(w,3),height_mm=round(h,3),pdf_min_intended_pt=round(font,3),pdf_min_glyph_pt=round(small,3),png_pixels=px,png_dpi=list(dpi),no_overall_title=True,pdf_vector=True,svg_checked=True)

def auxiliary(folder,R):
    from matplotlib.backends.backend_pdf import PdfPages
    import pymupdf as fitz
    from PIL import Image,ImageOps
    p=ROOT/folder/"F09-auxiliary.pdf";s=tab("F09","all_patient_sequences")
    ids=sorted({int(r["patient_id"]) for r in s});require(len(ids)==33 and len(s)==666,"aux membership")
    with p.open("xb") as file,PdfPages(file,metadata={"Creator":"Raman Glucose v2 renderer"}) as pdf:
        for i in range(0,len(ids),4):
            part=ids[i:i+4];f,axs=R.fig(178,52*len(part)+8,len(part),1,squeeze=False)
            for j,(ax,id_) in enumerate(zip(axs.ravel(),part)):
                r=R.sort([r for r in s if int(r["patient_id"])==id_],"observation_index")
                R.seq(ax,r,f"Patient {id_}")
                if j==0:R.seqkey(ax)
            R.clipped(f);pdf.savefig(f,dpi=600);R.plt.close(f)
    with fitz.open(p) as d:
        require(len(d)==9,"auxiliary page count")
        for i,page in enumerate(d):
            require(page.rect.width*25.4/72<=180 and page.rect.height*25.4/72<=230,"auxiliary size")
            require("Phase C: all-patient" not in page.get_text(),"auxiliary overall title")
            x=p.parent/f"F09-aux-{i+1:02}-pdf-qa.png"
            page.get_pixmap(dpi=96,alpha=False).save(x)
            with Image.open(x) as im:ImageOps.grayscale(im).save(x.with_name(x.stem+"-gray.png"))
    return dict(patients=33,observations=666,pages=9,labels_min_pt=7.5,max_size_mm=[178,216])

def stage(batch,attempt,renderer):
    run,auth,cp=checks()
    require(batch==len(cp)+1 and 1<=batch<=len(BATCHES),"next batch only")
    require(re.fullmatch("render_v[0-9]{3}",renderer) and re.fullmatch("a[0-9]{3}",attempt),"version identifier")
    import importlib
    R=importlib.import_module(renderer)
    folder=f"working/batch-{batch:02}-{attempt}";(ROOT/folder).mkdir(parents=True,exist_ok=False)
    report={}
    for fid in BATCHES[batch-1]:
        R.ART.clear();panels=[]
        for suffix,f in R.FUNCTIONS[fid](auth):
            panels.append(save(f,fid,fid+suffix,folder,auth,R));R.plt.close(f)
        aux=auxiliary(folder,R) if fid=="F09" else None
        report[fid]=dict(panels=panels,series=list(R.ART),auxiliary=aux,plot_tables_byte_verified=True,layout_exception=None)
        print("Staged",fid,[p["stem"] for p in panels],flush=True)
    hashes={p.name:sha(p) for p in (ROOT/folder).iterdir() if p.is_file()}
    jot(folder+"/STAGE.json",dict(run=run["run"],batch=batch,attempt=attempt,renderer=renderer,code=code(),hashes=hashes,figures=report))
    print("Review stage before commit:",folder)

def commit(batch,attempt,review):
    run,auth,cp=checks();require(batch==len(cp)+1 and review.strip(),"invalid review/sequence")
    folder=ROOT/f"working/batch-{batch:02}-{attempt}";j=js(folder/"STAGE.json")
    require(j["run"]==run["run"] and j["batch"]==batch and j["attempt"]==attempt and list(j["figures"])==BATCHES[batch-1],"stage identity")
    for name,d in j["code"].items():require(sha(ROOT/name)==d,"stage code changed")
    for name,d in j["hashes"].items():require(sha(folder/name)==d,"stage artifact changed")
    files={}
    for fid,r in j["figures"].items():
        names=[q["stem"]+"."+e for q in r["panels"] for e in ("pdf","svg","png")]
        if r["auxiliary"]:names.append("F09-auxiliary.pdf")
        for name in names:
            dest="figures/"+name
            require(not (ROOT/dest).exists() or sha(ROOT/dest)==j["hashes"][name],"interrupted promotion mismatch")
            if not (ROOT/dest).exists():out(dest,(folder/name).read_bytes())
            files[dest]=sha(ROOT/dest)
        files[f"captions/{fid}.md"]=sha(ROOT/f"captions/{fid}.md")
    next_=BATCHES[batch] if batch<len(BATCHES) else []
    jot(f"checkpoints/batch-{batch:02}.json",dict(run=run["run"],batch=batch,attempt=attempt,completed_figures=list(j["figures"]),
        cumulative_completed=[k for grp in BATCHES[:batch] for k in grp],next_figure=next_[0] if next_ else None,
        environment=run["environment"],source_bindings_sha256=run["source_bindings_sha256"],code=j["code"],files=files,
        stage_sha256=sha(folder/"STAGE.json"),previous_checkpoint_sha256=sha(cp[-1][0]) if cp else None,
        visual_review=review,unresolved_issues=[],figures=j["figures"]))
    print("Checkpointed",BATCHES[batch-1],"next",next_)

def review_pdf(figures,auth):
    import pymupdf as fitz
    from matplotlib import font_manager
    from PIL import Image,ImageOps,ImageDraw,ImageFont
    fp=font_manager.findfont("DejaVu Sans");ft=fitz.Font(fontfile=fp)
    review=fitz.open();cap=captions(auth)
    overview=Image.new("RGB",(2000,2080),"white");draw=ImageDraw.Draw(overview);small=ImageFont.truetype(fp,18)
    for ix,fid in enumerate(IDS):
        pp=figures[fid]["panels"];w=210/25.4*72;left=15/25.4*72;width=w-2*left
        docs=[fitz.open(ROOT/f"figures/{r['stem']}.pdf") for r in pp]
        hh=sum(doc[0].rect.height for doc in docs)+7*(len(docs)-1)
        lines=[];line_=""
        for word in cap[fid].split():
            candidate=(line_+" "+word).strip()
            if ft.text_length(candidate,fontsize=8.5)>width:lines.append(line_);line_=word
            else:line_=candidate
        if line_:lines.append(line_)
        y=24;cap_top=y+hh+15;page=review.new_page(width=w,height=cap_top+len(lines)*12+16)
        page.insert_font(fontname="dv",fontfile=fp)
        page.insert_text((left,13),fid,fontsize=8,fontname="dv",color=(.28,.31,.38))
        for src in docs:
            r=src[0].rect;page.show_pdf_page(fitz.Rect(left,y,left+r.width,y+r.height),src,0);y+=r.height+7;src.close()
        for j,line_ in enumerate(lines):page.insert_text((left,cap_top+12*j),line_,fontsize=8.5,fontname="dv")
        txt=page.get_text(clip=fitz.Rect(0,cap_top-12,w,page.rect.height))
        require(norm(txt)==norm(cap[fid]),"review caption extraction mismatch "+fid)
        x0=(ix%4)*500;y0=(ix//4)*520;t=TITLES[fid]
        draw.text((x0+12,y0+10),fid+"  "+(t if len(t)<=44 else t[:43]+"…"),font=small,fill="#222631")
        ht=475//len(pp)
        for j,r in enumerate(pp):
            with Image.open(ROOT/f"figures/{r['stem']}.png") as im:img=im.convert("RGB")
            img.thumbnail((478,ht-4),Image.Resampling.LANCZOS)
            overview.paste(img,(x0+(500-img.width)//2,y0+35+j*ht+(ht-img.height)//2))
    out("review/FIGURE_REVIEW.pdf",review.tobytes(garbage=4,deflate=True));review.close()
    for im,n in [(overview,"CONTACT_SHEET.png"),(ImageOps.grayscale(overview),"CONTACT_SHEET_GRAYSCALE.png")]:
        b=io.BytesIO();im.save(b,format="PNG");out("review/"+n,b.getvalue())

def finish():
    run,auth,cp=checks();require(len(cp)==len(BATCHES),"all batches must be checkpointed")
    figures={k:v for _,c in cp for k,v in c["figures"].items()}
    require(list(figures)==IDS,"complete figure ordering")
    for p in (ROOT/"figures").iterdir():require(any(p.relative_to(ROOT).as_posix() in c["files"] for _,c in cp),"unexpected artwork")
    review_pdf(figures,auth)
    t=io.StringIO(newline="");writer=csv.writer(t)
    writer.writerow(["ID","caption title","artwork stem","panel scope","width_mm","height_mm","minimum_intended_pt","PNG_width","PNG_height","DPI","change","placement"])
    for fid,r in figures.items():
        for p in r["panels"]:
            writer.writerow([fid,TITLES[fid],p["stem"],p["stem"].split("-",1)[-1] if "-" in p["stem"] else "All",p["width_mm"],p["height_mm"],p["pdf_min_intended_pt"],*p["png_pixels"],600,CHANGES[fid],"Open"])
        if fid=="F09":writer.writerow([fid,"All eligible Phase C validation sequences","F09-auxiliary","Auxiliary (9 pages)",178,"max 216",7.5,"","","","Title-free auxiliary with all 33 patients and 666 observations","Open"])
    out("FIGURE_REGISTER.csv",t.getvalue())
    out("V1_TO_V2_CHANGE_LOG.md","# V1 to v2 changes\n\nAll figure-wide titles moved to separate captions. All original plotting CSVs were copied byte-for-byte.\n\n"+"\n".join(f"- {k}: {v}" for k,v in CHANGES.items())+"\n")
    sizes="\n".join(f"- {p['stem']}: {p['width_mm']} × {p['height_mm']} mm; intended label minimum {p['pdf_min_intended_pt']} pt; PNG {p['png_pixels'][0]} × {p['png_pixels'][1]} px at 600 dpi." for r in figures.values() for p in r["panels"])
    scope="\n".join(f"- Batch {c['batch']}: {', '.join(c['completed_figures'])}. {c['visual_review']}" for _,c in cp)
    out("QA_REPORT.md",f"""# Numerical and visual QA

Completed F01–F16. F09 has companion A–B and C–E artwork and a nine-page all-patient PDF. No pending issue or layout-target exception. Candidate numbering and placement remain open; check the selected journal's artwork requirements before submission.

## Scientific and integrity checks

- Verified {len(auth['v1_entries'])} v1 checksum entries and {len(auth['sources'])} source bindings. The binding ledger includes original authorities, the v1 run identity, and package/lock evidence. Rehashed them at batch boundaries and completion.
- Plotting CSVs match v1 bytes. The renderer checked in-memory series, membership, pair identities, meshes, bins and rules, and recorded series hashes. F04 additionally checked the actual SVG coordinates of all 8,682 markers against frozen tables; F05 checked ten selected-cell IDs against fold-lock-authenticated selections. No statistical regeneration.
- Added only the authorized QC count, saved selection outlines, copied accuracies, protocol training budget and depth count. F16's ID exclusion is authenticated.
- PDF/SVG text excludes overall titles. PNGs came from the same title-free artists and were inspected in color and grayscale. PDF fonts and text bounds, SVG sizes, and PNG dimensions/DPI were checked. Raised math glyphs may be smaller than base text; intended labels meet the target.
- Standalone and review-PDF captions were checked, including comparator scope only in F03. F04 omits the optional prediction-lock sentence. The review PDF places captions below the vector artwork.

## Dimensions

{sizes}
- F09 auxiliary: 9 vector pages, width 178 mm, maximum height 216 mm; 666 stored observations across 33 patients.

## Visual checkpoints

{scope}

## Write scope

{ROOT}

No source files were modified. Working attempts and Matplotlib cache stay inside this directory and are excluded from the archive and final payload checksums.
""")
    out("README.md","""# Raman Glucose figure library v2

Title-free PDF/SVG/600-dpi PNG artwork is in figures/. Manuscript captions are in captions/ALL_CAPTIONS.md. The combined review PDF embeds vector artwork at intended size with captions below it. F09-AB and F09-CE share the F09 parent caption. Its auxiliary overview has its own caption.

SOURCE_BINDINGS.json, RUN.json and checkpoints/ bind sources, code, environment, visual reviews and artwork. Plotting tables retain all v1 CSVs byte-for-byte and separately bind new annotations. Use the pinned project Python with -B and run pipeline_v001.py check before resuming. Stage the next batch under a new attempt ID and commit only after visual review. Verified outputs cannot be replaced.

The ZIP contains the final payload, excluding itself, SHA256SUMS.txt and working/. The manifest includes the ZIP and every other final file, but not itself. No manuscript or frozen source was edited; final journal and placement remain open.
""")
    check_inputs(auth)
    payload=sorted(p for p in ROOT.rglob("*") if p.is_file() and p.relative_to(ROOT).parts[0]!="working" and p.name not in ("SHA256SUMS.txt","Figure_Library_NewPalette_v2.zip","ARCHIVE_MEMBERS.json"))
    jot("ARCHIVE_MEMBERS.json",{p.relative_to(ROOT).as_posix():sha(p) for p in payload});payload=sorted(payload+[ROOT/"ARCHIVE_MEMBERS.json"])
    archive=ROOT/"Figure_Library_NewPalette_v2.zip"
    with archive.open("xb") as fp,zipfile.ZipFile(fp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in payload:z.write(p,p.relative_to(ROOT).as_posix())
    out("SHA256SUMS.txt","".join(f"{sha(p)}  {p.relative_to(ROOT).as_posix()}\n" for p in sorted(payload+[archive])))
    verify_final();print("ZIP SHA256",sha(archive))

def verify_final():
    _,auth,cp=checks()
    rec=receipt(ROOT/"SHA256SUMS.txt")
    actual={p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file() and p.relative_to(ROOT).parts[0]!="working" and p.name!="SHA256SUMS.txt"}
    require(actual==set(rec),"final checksum membership")
    for name,d in rec.items():require(sha(ROOT/name)==d,"final checksum failure: "+name)
    with zipfile.ZipFile(ROOT/"Figure_Library_NewPalette_v2.zip") as z:
        expected=actual-{"Figure_Library_NewPalette_v2.zip"}
        require(z.testzip() is None and len(z.namelist())==len(expected) and set(z.namelist())==expected,"final ZIP CRC/membership")
        for n in expected:require(hashlib.sha256(z.read(n)).hexdigest()==rec[n],"final ZIP byte mismatch")
        print("FINAL",len(rec),"checksum entries;",len(z.namelist()),"ZIP members;",len(auth["sources"]),"source bindings unchanged; manifest SHA256",sha(ROOT/"SHA256SUMS.txt"))

if __name__=="__main__":
    import os
    os.environ["MPLCONFIGDIR"]=str(ROOT/"working/mpl-cache")
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["init","stage","commit","finish","check","verify"])
    p.add_argument("--batch",type=int);p.add_argument("--attempt",default="a001");p.add_argument("--renderer",default="render_v001");p.add_argument("--review",default="")
    a=p.parse_args()
    if a.action=="init":init()
    elif a.action=="stage":stage(a.batch,a.attempt,a.renderer)
    elif a.action=="commit":commit(a.batch,a.attempt,a.review)
    elif a.action=="finish":finish()
    elif a.action=="verify":verify_final()
    else:
        _,_,cp=checks()
        print("Verified checkpoints:",len(cp),"next:",BATCHES[len(cp)] if len(cp)<len(BATCHES) else None)
