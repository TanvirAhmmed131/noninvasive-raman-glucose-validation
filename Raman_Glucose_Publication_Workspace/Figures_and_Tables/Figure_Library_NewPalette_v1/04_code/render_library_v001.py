"""Publication-only renderer. No original script import, model, preprocessing or metric code."""
import os, sys
from pathlib import Path
from source_catalog_v001 import L, R, W, Catalog, sha, exclusive, json_bytes
os.environ["MPLCONFIGDIR"]=str(L/"working/mplconfig")
for _key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"): os.environ[_key]="1"
import csv, io, json, math, platform, argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.text import Text
from matplotlib.collections import PathCollection, QuadMesh
import pymupdf
from PIL import Image, ImageOps
import pypdf, PIL, pandas
from figure_specs_v001 import SPECS, PALETTE, BATCHES, REPRESENTATIVES

NAVY="#121358"; RED="#D51C39"; GREEN="#276F27"; AMBER="#FFC94D"; GREY="#BFC1C7"; INK="#202027"
WIDTH=7.086614173228347 # exactly 180 mm
CMAP=LinearSegmentedColormap.from_list("white_navy",["#FFFFFF",NAVY])
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.titlesize":10,"axes.labelsize":9,"xtick.labelsize":8.5,"ytick.labelsize":8.5,"legend.fontsize":8.5,"figure.facecolor":"white","axes.facecolor":"white","savefig.facecolor":"white","pdf.fonttype":42,"ps.fonttype":42,"svg.fonttype":"none","svg.hashsalt":"RG-FIGLIB-9e646125-b203-4f67-bb81-5ce1d80e1274","axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":INK,"text.color":INK,"axes.labelcolor":INK,"grid.alpha":0.35,"grid.color":"#DCDDDF"})

def environment():
    got=dict(python=platform.python_version(),numpy=np.__version__,pandas=pandas.__version__,matplotlib=matplotlib.__version__,pypdf=pypdf.__version__,PyMuPDF=pymupdf.VersionBind,Pillow=PIL.__version__)
    expected=dict(python="3.10.11",numpy="2.2.6",pandas="2.3.3",matplotlib="3.10.8",pypdf="6.19.0",PyMuPDF="1.28.2",Pillow="12.1.1")
    assert got==expected and sys.executable.lower()==r"C:\Users\admin\AppData\Local\Programs\Python\Python310\python.exe".lower()
    assert sys.dont_write_bytecode and matplotlib.get_backend().lower()=="agg"
    return dict(versions=got,executable=sys.executable,matplotlib_backend="Agg",mpl_config_directory=os.environ["MPLCONFIGDIR"],bytecode_disabled=True,thread_environment={k:os.environ[k] for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")})

def csv_bytes(rows):
    if not rows: raise RuntimeError("Empty plotted table")
    fields=list(dict.fromkeys(k for row in rows for k in row))
    s=io.StringIO(newline="");w=csv.DictWriter(s,fieldnames=fields,lineterminator="\n");w.writeheader()
    for r in rows:
        w.writerow({k:(format(v,".17g") if isinstance(v,(float,np.floating)) else v) for k,v in r.items()})
    return s.getvalue().encode("utf-8")

def rows(cat,key): return list(csv.DictReader(cat.paths[key].open(encoding="utf-8-sig",newline="")))
def obj(cat,key): return json.loads(cat.paths[key].read_text(encoding="utf-8"))
def numeric(xs):
    a=np.asarray(xs,dtype=np.float64);assert np.all(np.isfinite(a));return a
def ordered(rs): return sorted(rs,key=lambda r:int(r["patient_id"]))
def scatter(ax,x,y,*,gid,color=NAVY,marker="o",s=22,**kw):
    z=ax.scatter(x,y,color=color,marker=marker,s=s,zorder=3,**kw);z.set_gid("data_"+gid);return z
def trace(ax,x,y,*,gid,color=NAVY,**kw):
    z,=ax.plot(x,y,color=color,**kw);z.set_gid("data_"+gid);return z
def setup(ax,title="",xlabel=None,ylabel=None,grid="y"):
    if title: ax.set_title(title,loc="left",fontweight="bold",pad=9)
    if xlabel: ax.set_xlabel(xlabel)
    if ylabel: ax.set_ylabel(ylabel)
    if grid: ax.grid(axis=grid,zorder=0)
def newfig(height,title):
    fig=plt.figure(figsize=(WIDTH,height));fig.suptitle(title,x=.085,y=.985,ha="left",fontsize=11,fontweight="bold");return fig
def box(ax,x,y,w,h,text,color=NAVY,fill="white",fs=9):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.008,rounding_size=0.014",fc=fill,ec=color,lw=1.25))
    ax.text(x+w/2,y+h/2,text,ha="center",va="center",fontsize=fs,color=INK,linespacing=1.35)
def arrow(ax,x1,y1,x2,y2,color=INK): ax.annotate("",xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle="->",color=color,lw=1.0))
def table_copy(rs,alias): return [dict(record_kind="EXTRACTED",source_alias=alias,source_row_index=i,**r) for i,r in enumerate(rs)]

def f01(cat):
    fig=newfig(6.4,SPECS["F01"]["title"]);ax=fig.add_axes([.05,.06,.90,.85]);ax.set(xlim=(0,1),ylim=(0,1));ax.axis("off")
    box(ax,.24,.84,.52,.11,"Original public human Raman dataset\n35 patients | 4,341 spectra | 940 variables")
    defs=[(.02,NAVY,"Phase A\nParticipant-disjoint\nUnseen-patient evaluation"),(.35,RED,"Phase B\nIntentional spectrum overlap\nNot unseen-patient evaluation"),(.68,GREEN,"Phase C\nPersonal temporal calibration\nApproximate benchmark")]
    for x,col,text in defs:
        box(ax,x,.58,.30,.17,text,col);arrow(ax,.5,.84,x+.15,.75)
    box(ax,.04,.35,.92,.13,"Supporting evidence: controlled overlap | spectral fingerprint | collection depth\nDescriptive support / observational diagnostics; not causal decomposition",fs=9)
    for x,col,_ in defs: arrow(ax,x+.15,.58,x+.15,.49,col)
    ax.plot([.01,.99],[.30,.30],color=GREY,ls="--");ax.text(.02,.275,"LATER ADDITIONS",ha="left",fontsize=9,fontweight="bold")
    box(ax,.03,.065,.44,.16,"Locked post-hoc mean baselines\nSeparate comparators within A / B / C\nOriginal outcomes already known",INK,fill="#FFF6DA")
    box(ax,.53,.065,.44,.16,"Independent wrist-dataset replication\nEXT-PD versus intentional EXT-SL\nMethodological replication, not transfer",NAVY)
    return fig,{"evidence_scope": [dict(record_kind="EXTRACTED_SCOPE",source_alias="manuscript",original_patients=35,original_spectra=4341,raman_channels=940,phase_c_eligible_patients=33,external_main_participants=45,external_main_spectra=353)]},{}

def f02(cat):
    raw=np.load(cat.paths["spectra"],allow_pickle=False);axis=np.load(cat.paths["axis"],allow_pickle=False)
    assert raw.shape==(4341,940) and axis.shape==(940,) and np.isfinite(raw).all() and np.isfinite(axis).all() and np.all(np.diff(axis)>0)
    meta=rows(cat,"metadata");assert len(meta)==4341 and [int(r["source_row"]) for r in meta]==list(range(4341))
    mean=np.mean(raw,dtype=np.float64,axis=0);sd=np.std(raw,dtype=np.float64,axis=0,ddof=1)
    s=ordered(rows(cat,"patient_summary"));g=ordered(rows(cat,"clinical"));assert len(s)==len(g)==35
    fig=newfig(8.6,SPECS["F02"]["title"]);gs=fig.add_gridspec(4,1,left=.11,right=.96,top=.93,bottom=.06,hspace=.69,height_ratios=[1.6,1,1,1.5]);axs=[fig.add_subplot(gs[i]) for i in range(4)]
    axs[0].fill_between(axis,mean-sd,mean+sd,color=NAVY,alpha=.17,label="One sample SD")
    trace(axs[0],axis,mean,gid="mean",lw=1.1,label="Raw mean")
    setup(axs[0],"A  Raw, spectrum-weighted summary",r"Raman shift (cm$^{-1}$)","Intensity (raw units)");axs[0].legend(frameon=False,loc="upper right")
    ids=[int(r["patient_id"]) for r in s]
    for ax,key,title in [(axs[1],"spectra_count","B  Stored spectrum counts"),(axs[2],"unique_analysis_days","C  Stored observed-day counts")]:
        ax.bar(ids,[int(r[key]) for r in s],color=NAVY,width=.72);setup(ax,title,"Patient ID", "Spectra" if key=="spectra_count" else "Observed days");ax.set_xticks(ids);ax.set_xlim(.25,35.75)
    for i,r in enumerate(g):
        pid=int(r["patient_id"])
        axs[3].vlines(pid,float(r["glucose_min_mmol_L"]),float(r["glucose_max_mmol_L"]),color=GREY,lw=1.4)
        axs[3].vlines(pid,float(r["glucose_q25_mmol_L"]),float(r["glucose_q75_mmol_L"]),color=NAVY,lw=3)
    scatter(axs[3],ids,[float(r["glucose_median_mmol_L"]) for r in g],gid="median",color=AMBER,s=14,edgecolors=INK,linewidths=.5)
    setup(axs[3],"D  Stored glucose ranges, quartiles and medians","Patient ID","Glucose (mmol/L)");axs[3].set_xticks(ids);axs[3].set_xlim(.25,35.75)
    derived=[dict(record_kind="NEW_DISPLAY_SUMMARY",source_alias="spectra;axis",axis_index=j,raman_shift_cm_1=float(axis[j]),raw_mean=float(mean[j]),raw_sample_sd=float(sd[j]),n_spectra=4341,ddof=1) for j in range(940)]
    return fig,{"raw_mean_sd":derived,"patient_counts":table_copy(s,"patient_summary"),"stored_glucose_summary":table_copy(g,"clinical")},{"authorized_new_summary":"all-spectrum arithmetic mean/sample SD only"}

def f03(cat):
    fig=newfig(6.25,SPECS["F03"]["title"]);gs=fig.add_gridspec(3,1,left=.14,right=.73,top=.90,bottom=.09,hspace=.83);out=[]
    for i,(phase,color,marker,label) in enumerate([("a",NAVY,"o","A  Participant-disjoint"),("b",RED,"s","B  Spectrum-level stress test"),("c",GREEN,"^","C  Personal temporal calibration")]):
        j=obj(cat,phase+"_base_head");orig=j[{"a":"original_phase_a_read_from_stored_headline","b":"original_phase_b_stored","c":"original_phase_c_stored"}[phase]];baseline=j["baseline"];diff=j["descriptive_phase_"+phase+"_minus_baseline"]
        ax=fig.add_subplot(gs[i]);x=[0,1];keys=["pb_mae_mmol_L","pb_rmse_mmol_L"]
        scatter(ax,x,[orig[k] for k in keys],gid=phase+"_model",color=color,marker=marker,s=40,label="Selected procedure")
        scatter(ax,x,[baseline[k] for k in keys],gid=phase+"_baseline",color=AMBER,marker="D",s=34,edgecolors=INK,linewidths=.8,label="Own mean baseline")
        for k,xi in zip(keys,x):
            ax.plot([xi,xi],[baseline[k],orig[k]],color=GREY,lw=1,zorder=1)
            out.append(dict(record_kind="EXTRACTED",source_alias=phase+"_base_head",phase=phase.upper(),metric=k,procedure=orig[k],baseline=baseline[k],stored_procedure_minus_baseline=diff[k]))
        setup(ax,label,None,"Error (mmol/L)");ax.set(xticks=x,xticklabels=["PB-MAE","PB-RMSE"],xlim=(-.45,1.45),ylim=(0,5.3))
        ax.text(1.07,.86,"Stored differences\nProcedure - baseline\nMAE  {:+.3f}\nRMSE {:+.3f}".format(diff[keys[0]],diff[keys[1]]),transform=ax.transAxes,va="top",fontsize=9,linespacing=1.4)
        if i==0: ax.legend(loc="lower left",bbox_to_anchor=(-.01,1.29),ncol=2,frameon=False)
    return fig,{"headline_and_own_baseline":out},{}

def parity_data(cat):
    meta=rows(cat,"metadata");by={r["spectrum_id"]:r for r in meta};assert len(by)==4341
    tables={}
    for phase in ("a","b"):
        pr=rows(cat,"a_predictions") if phase=="a" else [r for i in range(1,6) for r in rows(cat,"b_predictions"+str(i))]
        assert len(pr)==4341 and {r["spectrum_id"] for r in pr}==set(by) and len({r["source_row"] for r in pr})==4341
        out=[]
        for p in sorted(pr,key=lambda r:int(r["source_row"])):
            m=by[p["spectrum_id"]];assert (m["source_row"],m["patient_id"])==(p["source_row"],p["patient_id"])
            x=float(m["glucose_mmol_L"]);y=float(p["prediction_glucose_mmol_L"])
            assert math.isfinite(x) and math.isfinite(y) and -10<=x<=35 and -10<=y<=35
            out.append(dict(record_kind="EXTRACTED_IDENTITY_JOIN",phase=phase.upper(),spectrum_id=p["spectrum_id"],source_row=p["source_row"],patient_id=p["patient_id"],outer_fold=p["outer_fold"],reference_glucose_mmol_L=m["glucose_mmol_L"],prediction_glucose_mmol_L=p["prediction_glucose_mmol_L"]))
        tables[phase]=out
    return tables

def f04(cat):
    data=parity_data(cat);fig=newfig(4.2,SPECS["F04"]["title"]);gs=fig.add_gridspec(1,2,left=.095,right=.97,bottom=.20,top=.82,wspace=.38)
    for i,(phase,color,marker,title) in enumerate([("a",NAVY,"o","A  Phase A\nUnseen-patient evaluation"),("b",RED,"s","B  Phase B\nSame-patient leakage stress test")]):
        ax=fig.add_subplot(gs[i]);rs=data[phase]
        ax.plot([-10,35],[-10,35],lw=2.3,color=INK,zorder=1);ax.plot([-10,35],[-10,35],lw=1.3,color=AMBER,zorder=1)
        scatter(ax,[float(r["reference_glucose_mmol_L"]) for r in rs],[float(r["prediction_glucose_mmol_L"]) for r in rs],gid=phase+"_pairs",color=color,marker=marker,s=3.2,alpha=.38,linewidths=0)
        ax.set(xlim=(-10,35),ylim=(-10,35),xticks=np.arange(-10,36,5),yticks=np.arange(-10,36,5));ax.set_aspect("equal",adjustable="box")
        setup(ax,title,"Reference glucose (mmol/L)","Predicted glucose (mmol/L)","both")
    fig.text(.095,.055,"4,341 frozen pairs per phase | Identity line only | No regression or new statistic",fontsize=9)
    return fig,{"phase_a_pairs":data["a"],"phase_b_pairs":data["b"]},{"coordinate_limits":[-10,35],"pairs_per_phase":4341}

def selection_data(cat):
    reg=sorted([r for r in rows(cat,"joint_registry") if r["selectable"]=="True"],key=lambda r:int(r["selection_order"]))
    assert len(reg)==129 and len({r["joint_candidate_id"] for r in reg})==129
    out=[]
    for phase in ("A","B"):
        rs=rows(cat,"a_inner") if phase=="A" else [r for i in range(1,6) for r in rows(cat,"b_inner"+str(i))]
        look={(int(r["outer_fold"]),r["joint_candidate_id"]):r for r in rs};assert len(look)==len(rs)==645
        for ix,c in enumerate(reg,1):
            for fold in range(1,6):
                r=look.get((fold,c["joint_candidate_id"]))
                valid=r is not None and r["candidate_valid"]=="True"
                score=r["patient_balanced_mae_mmol_L"] if valid else ""
                if valid: assert math.isfinite(float(score))
                out.append(dict(record_kind="EXTRACTED",phase=phase,candidate_index=ix,outer_fold=fold,joint_candidate_id=c["joint_candidate_id"],pipeline_id=c["pipeline_id"],model_family=c["model_family"],valid=valid,stored_inner_pb_mae_mmol_L=score,invalid_reason=(r["invalid_reason"] if r else "MISSING")))
    return out,reg

def f05(cat):
    data,reg=selection_data(cat);fig=newfig(10.6,SPECS["F05"]["title"]);gs=fig.add_gridspec(1,2,left=.24,right=.83,top=.92,bottom=.10,wspace=.60)
    vals=[float(r["stored_inner_pb_mae_mmol_L"]) for r in data if r["valid"]];norm=Normalize(vmin=min(vals),vmax=max(vals));groupstarts=[]
    for i,r in enumerate(reg):
        if i==0 or (r["pipeline_id"],r["model_family"])!=(reg[i-1]["pipeline_id"],reg[i-1]["model_family"]): groupstarts.append(i)
    for idx,phase in enumerate(("A","B")):
        ax=fig.add_subplot(gs[idx]);mat=np.full((129,5),np.nan)
        for r in data:
            if r["phase"]==phase and r["valid"]: mat[int(r["candidate_index"])-1,int(r["outer_fold"])-1]=float(r["stored_inner_pb_mae_mmol_L"])
        cmap=CMAP.copy();cmap.set_bad("#D8D8DC");im=ax.pcolormesh(np.arange(6)+.5,np.arange(130)+.5,np.ma.masked_invalid(mat),cmap=cmap,norm=norm,shading="flat",rasterized=False);ax.set_ylim(129.5,.5)
        ys,xs=np.where(~np.isfinite(mat))
        if len(xs): ax.scatter(xs+1,ys+1,color=INK,marker="x",s=10,lw=.5)
        ticks=[];labs=[]
        for q,start in enumerate(groupstarts):
            end=groupstarts[q+1] if q+1<len(groupstarts) else 129
            ticks.append((start+1+end)/2);r=reg[start];labs.append(r["pipeline_id"][:4]+" / "+r["model_family"].replace("MEAN_ONLY","Dummy"))
            ax.axhline(start+.5,color="#99999F",lw=.45)
        ax.set(xticks=range(1,6),yticks=ticks,yticklabels=labs,xlabel="Outer fold",ylabel="Candidate blocks (registry order)" if idx==0 else None)
        ax.tick_params(axis="y",length=0,labelsize=8.5);ax.set_title("Phase "+phase+" inner PB-MAE",loc="left",pad=12,fontweight="bold")
    cax=fig.add_axes([.88,.25,.023,.48]);fig.colorbar(im,cax=cax,label="Stored inner PB-MAE (mmol/L)")
    fig.text(.10,.025,"129 candidates x 5 outer folds per design. Grey x = invalid/missing.\nFull candidate IDs and indices are supplied in the plotted tables.",fontsize=9,linespacing=1.4)
    return fig,{"inner_selection_scores":data,"candidate_index":table_copy(reg,"joint_registry")},{"color_limits_display_only":[norm.vmin,norm.vmax]}

def f06(cat):
    ac=rows(cat,"leak_across");re=rows(cat,"leak_repeat");assert len(ac)==8 and len(re)==80
    fig=newfig(4.8,SPECS["F06"]["title"]);gs=fig.add_gridspec(1,2,left=.10,right=.96,top=.83,bottom=.20,wspace=.37)
    for i,(metric,ylab) in enumerate([("mae","PB-MAE (mmol/L)"),("rmse","PB-RMSE (mmol/L)")]):
        ax=fig.add_subplot(gs[i]);x=[int(r["severity_k"]) for r in ac]
        for seed in sorted({r["repeat_seed"] for r in re}):
            rr=sorted([r for r in re if r["repeat_seed"]==seed],key=lambda r:int(r["severity_k"]));assert len(rr)==8
            trace(ax,[int(r["severity_k"]) for r in rr],[float(r["pb_"+metric+"_mmol_L"]) for r in rr],gid=metric+"_repeat_"+seed,color=GREY,lw=.75,alpha=.8)
        y=numeric([r["mean_pb_"+metric+"_mmol_L"] for r in ac]);sd=numeric([r["sd_pb_"+metric+"_mmol_L"] for r in ac])
        ax.fill_between(x,y-sd,y+sd,color=NAVY,alpha=.12);trace(ax,x,y,gid=metric+"_mean",marker="o",lw=1.8,ms=4)
        setup(ax,chr(65+i)+"  "+ylab.split(" ")[0],"Severity k",ylab);ax.set_xticks(x);ax.set_xlim(-.45,7.45)
        ax.annotate(format(y[0],".3f"),xy=(0,y[0]),xytext=(5,11),textcoords="offset points",ha="left",fontsize=9,bbox=dict(fc="white",ec="none",pad=1))
        ax.annotate(format(y[-1],".3f"),xy=(7,y[-1]),xytext=(-5,-19),textcoords="offset points",ha="right",fontsize=9,bbox=dict(fc="white",ec="none",pad=1))
    fig.text(.10,.06,"10 stored repeats | Mean +/- stored SD, not CI\nFixed probe/test set; controlled training size; no sample or same-day overlap",fontsize=9,linespacing=1.4)
    return fig,{"stored_across_repeat_summary":table_copy(ac,"leak_across"),"all_stored_repeats":table_copy(re,"leak_repeat")},{}

def f07(cat):
    rs=rows(cat,"fp_day");ps=ordered(rows(cat,"fp_patient"));summary=obj(cat,"fp_summary");assert len(rs)==1065 and len(ps)==35
    counts=np.zeros((35,35),dtype=np.int64)
    for r in rs: counts[int(r["patient_id"])-1,int(r["predicted_patient_id"])-1]+=1
    totals=counts.sum(axis=1);assert np.all(totals>0)
    pct=counts/totals[:,None]*100.0
    fig=newfig(7.0,SPECS["F07"]["title"]);gs=fig.add_gridspec(2,1,left=.12,right=.92,top=.92,bottom=.09,hspace=.80,height_ratios=[1,2.1]);ax=fig.add_subplot(gs[0]);ids=range(1,36)
    trace(ax,ids,[float(r["mean_within_patient_similarity"]) for r in ps],gid="within",marker="o",ms=3,lw=1,label="Within patient")
    trace(ax,ids,[float(r["mean_between_patient_similarity"]) for r in ps],gid="between",color="#686870",marker="s",ls="--",ms=3,lw=1,label="Between patients")
    setup(ax,"A  Stored patient-level similarity","Patient ID","Mean similarity");ax.legend(frameon=False,ncol=2,loc="lower left");ax.set_xticks(range(1,36,2));ax.set_xlim(.5,35.5)
    ax=fig.add_subplot(gs[1]);im=ax.pcolormesh(np.arange(36)+.5,np.arange(36)+.5,pct,cmap=CMAP,vmin=0,vmax=100,shading="flat",rasterized=False);ax.set(xticks=range(1,36,2),yticks=range(1,36,2),ylim=(35.5,.5));ax.set_aspect("equal");setup(ax,"B  Stored patient-day identification, row-normalized","Predicted patient ID","True patient ID",None)
    fig.colorbar(im,ax=ax,pad=.03,fraction=.045,label="Patient-days in row (%)")
    fig.text(.12,.015,"Copied patient-macro top-1 accuracy: {:.3f} | 1,065 patient-day votes; different weighting".format(summary["patient_macro_top1_identification_accuracy"]),fontsize=9)
    cnt=[dict(record_kind="NEW_DISPLAY_SUMMARY",true_patient_id=i+1,predicted_patient_id=j+1,count=int(counts[i,j]),row_total=int(totals[i])) for i in range(35) for j in range(35)]
    pc=[dict(record_kind="NEW_DISPLAY_SUMMARY",true_patient_id=i+1,predicted_patient_id=j+1,row_percent=float(pct[i,j])) for i in range(35) for j in range(35)]
    return fig,{"identification_counts":cnt,"identification_row_percent":pc,"stored_patient_summary":table_copy(ps,"fp_patient"),"stored_headline":[dict(record_kind="EXTRACTED",source_alias="fp_summary",**summary)]},{"votes":1065,"weighting":"one per patient-day, not patient macro"}

def external_head_data(cat):
    h=obj(cat,"e_head");hm=obj(cat,"e_harmonized");mp={r["source_field_identifier"]:r for r in hm["converted_items"]};out=[]
    for cohort,budget,label in [(0,0,"Primary"),(0,1,"Matched training count"),(1,0,"Provenance exclusion")]:
        for regime in (0,1):
            key=f"{cohort}:{budget}:{regime}"
            for metric in ("PB_MAE","PB_RMSE"):
                loc=f"point_estimates.{key}.{metric}";r=mp[loc];v=h["point_estimates"][key][metric];assert r["original_unrounded_value"]==v and r["converted_unrounded_value"]==v/18.0
                out.append(dict(record_kind="EXTRACTED_FROZEN_HARMONIZATION",analysis=label,cohort=cohort,budget=budget,regime=regime,metric=metric,source_field_identifier=loc,mg_dL=v,mmol_L=r["converted_unrounded_value"],participants=h["point_estimates"][key]["participants"],spectra=h["point_estimates"][key]["retained_spectra"]))
        for metric in ("D_MAE","D_RMSE"):
            loc=f"external_evaluation_regime_contrasts.{cohort}:{budget}.{metric}";r=mp[loc]
            out.append(dict(record_kind="EXTRACTED_FROZEN_HARMONIZATION",analysis=label,cohort=cohort,budget=budget,regime="contrast",metric=metric,source_field_identifier=loc,mg_dL=r["original_unrounded_value"],mmol_L=r["converted_unrounded_value"]))
    for metric in ("D_MAE","D_RMSE"):
        for side in ("lower","upper"):
            loc=f"main_full_training_conditional_intervals.{metric}.{side}";r=mp[loc]
            out.append(dict(record_kind="EXTRACTED_FROZEN_HARMONIZATION",analysis="Primary",regime="conditional_ci",metric=metric,endpoint=side,source_field_identifier=loc,mg_dL=r["original_unrounded_value"],mmol_L=r["converted_unrounded_value"]))
    return out

def f08(cat):
    data=external_head_data(cat);fig=newfig(5.6,SPECS["F08"]["title"]);gs=fig.add_gridspec(2,1,left=.29,right=.96,top=.89,bottom=.15,hspace=.87)
    labels=["Primary\n45 people / 353 spectra","Matched count\n45 people / 353 spectra","Provenance exclusion\n37 people / 290 spectra"]
    for i,metric in enumerate(("PB_MAE","PB_RMSE")):
        ax=fig.add_subplot(gs[i]);a=[r for r in data if r.get("metric")==metric and r["regime"]==0];b=[r for r in data if r.get("metric")==metric and r["regime"]==1];d=[r for r in data if r.get("metric")==metric.replace("PB_","D_") and r["regime"]=="contrast"]
        y=[2,1,0]
        for n in range(3):
            ax.plot([a[n]["mmol_L"],b[n]["mmol_L"]],[y[n],y[n]],color=GREY,lw=1.3)
            ax.text(2.62 if i==0 else 3.42,y[n]+.18,metric.replace("PB_","D_")+" = "+format(d[n]["mmol_L"],".3f"),ha="center",va="bottom",fontsize=9)
        scatter(ax,[r["mmol_L"] for r in a],y,gid=metric+"_PD",color=NAVY,s=34,label="EXT-PD")
        scatter(ax,[r["mmol_L"] for r in b],y,gid=metric+"_SL",color=RED,marker="s",s=28,label="EXT-SL")
        ax.set(yticks=y,yticklabels=labels,xlim=(0,5.6),ylim=(-.5,2.8),xticks=range(6));setup(ax,chr(65+i)+"  "+metric.replace("_","-"),"Error (mmol/L)",None,"x")
        if i==0: ax.legend(frameon=False,ncol=2,loc="lower left",bbox_to_anchor=(0,1.23))
    fig.text(.10,.035,"Stored primary conditional 95% intervals for D: MAE 0.568-1.283; RMSE 0.612-1.518 mmol/L\nSensitivity rows descriptive only. Connectors are not uncertainty bars.",fontsize=9,linespacing=1.4)
    return fig,{"external_stored_harmonization":data},{"conditional_ci_text_copied":True}

def phase_c_data(cat):
    ps=ordered(rows(cat,"c_patient"));bs={int(r["patient_id"]):r for r in rows(cat,"c_base_patient")};assert len(ps)==len(bs)==33
    ranked=sorted(ps,key=lambda r:(float(r["mae_mmol_L"]),int(r["patient_id"])))
    selected=[(rank,int(ranked[rank-1]["patient_id"])) for rank in (9,17,25)]
    sequence=[];pred=rows(cat,"c_predictions");base=rows(cat,"c_base_pred");bm={(r["spectrum_id"],int(r["source_row"]),int(r["patient_id"])):r for r in base};split=rows(cat,"c_split");sm={r["spectrum_id"]:r for r in split};assert len(pred)==len(base)==666
    for p in ps:
        pid=int(p["patient_id"]);ss=sorted([r for r in pred if int(r["patient_id"])==pid],key=lambda r:(int(r["analysis_day"]),int(r["source_row"])))
        for j,r in enumerate(ss,1):
            key=(r["spectrum_id"],int(r["source_row"]),pid);b=bm[key];s=sm[r["spectrum_id"]]
            assert s["benchmark_role"]=="validation" and s["patient_id"]==r["patient_id"] and s["source_row"]==r["source_row"] and s["analysis_day"]==r["analysis_day"]
            sequence.append(dict(record_kind="EXTRACTED_WITH_DISPLAY_INDEX",patient_id=pid,spectrum_id=r["spectrum_id"],source_row=r["source_row"],analysis_day=r["analysis_day"],observation_index=j,glucose_mmol_L=r["glucose_mmol_L"],prediction_mmol_L=r["prediction_mmol_L"],calibration_mean_mmol_L=b["prediction_glucose_mmol_L"]))
    pair=[dict(record_kind="EXTRACTED",patient_id=r["patient_id"],model_mae_mmol_L=r["mae_mmol_L"],baseline_mae_mmol_L=bs[int(r["patient_id"])]["mae_mmol_L"],n_validation_spectra=r["n_validation_spectra"]) for r in ps]
    rankrows=[dict(record_kind="NEW_DISPLAY_SELECTION",rank=i,patient_id=int(r["patient_id"]),stored_phase_c_mae_mmol_L=r["mae_mmol_L"],selected=i in (9,17,25)) for i,r in enumerate(ranked,1)]
    return pair,sequence,selected,rankrows

def sequence_panel(ax,rs,title,legend=False):
    x=[int(r["observation_index"]) for r in rs]
    scatter(ax,x,[float(r["glucose_mmol_L"]) for r in rs],gid="ref_"+str(rs[0]["patient_id"]),color=INK,s=18,marker="o",label="Stored reference")
    scatter(ax,x,[float(r["prediction_mmol_L"]) for r in rs],gid="prediction_"+str(rs[0]["patient_id"]),color=GREEN,s=24,marker="^",facecolors="none",label="Stored prediction")
    ax.axhline(float(rs[0]["calibration_mean_mmol_L"]),color=INK,lw=2.4,zorder=1);ax.axhline(float(rs[0]["calibration_mean_mmol_L"]),color=AMBER,lw=1.4,ls="--",zorder=2,label="Calibration mean")
    for i in range(1,len(rs)):
        if rs[i]["analysis_day"]!=rs[i-1]["analysis_day"]: ax.axvline(i+.5,color=GREY,ls=":",lw=.8,zorder=0)
    setup(ax,title,"Discrete validation observation index","Glucose (mmol/L)");ax.set_xlim(.3,len(rs)+.7)
    if legend: ax.legend(loc="lower left",bbox_to_anchor=(0,1.13),frameon=False,ncol=3)

def f09(cat):
    pair,seq,selected,ranked=phase_c_data(cat);fig=newfig(11.5,SPECS["F09"]["title"]);gs=fig.add_gridspec(5,1,left=.115,right=.96,top=.93,bottom=.055,hspace=.94,height_ratios=[.65,1.4,1,1,1])
    ax=fig.add_subplot(gs[0]);ax.axis("off");ax.set(xlim=(0,1),ylim=(0,1));box(ax,.01,.24,.37,.55,"First 25 observed days\nCalibration",GREEN);box(ax,.42,.24,.20,.55,"Intervening days\nUnused",INK,fill="#F0F0F2");box(ax,.67,.24,.32,.55,"Last 5 observed days\nValidation",GREEN);ax.set_title("A  Temporal membership schematic",loc="left",fontweight="bold")
    ax=fig.add_subplot(gs[1]);x=[int(r["patient_id"]) for r in pair]
    for r in pair: ax.plot([int(r["patient_id"])]*2,[float(r["model_mae_mmol_L"]),float(r["baseline_mae_mmol_L"])],color=GREY,lw=1)
    scatter(ax,x,[float(r["model_mae_mmol_L"]) for r in pair],gid="all_model_mae",color=GREEN,marker="^",s=27,label="Phase C")
    scatter(ax,x,[float(r["baseline_mae_mmol_L"]) for r in pair],gid="all_baseline_mae",color=AMBER,marker="D",edgecolors=INK,linewidths=.6,s=22,label="Calibration mean")
    setup(ax,"B  Stored MAE for all 33 eligible patients","Patient ID","MAE (mmol/L)");ax.set_xticks(range(1,36,2));ax.set_xlim(.3,35.7);ax.legend(frameon=False,ncol=2,loc="upper left")
    for i,(rank,pid) in enumerate(selected):
        ax=fig.add_subplot(gs[i+2]);rs=[r for r in seq if r["patient_id"]==pid];sequence_panel(ax,rs,chr(67+i)+f"  Patient {pid} | stored MAE rank {rank}/33",legend=i==0)
    return fig,{"all_patient_mae_pairs":pair,"all_patient_sequences":seq,"mae_display_selection":ranked,"stored_temporal_patient_summary":table_copy(rows(cat,"c_summary"),"c_summary")},{"illustrative_selection":[dict(rank=rank,patient_id=pid) for rank,pid in selected],"selection":"outcome-based post-hoc; ascending stored MAE then numeric patient ID"}

def f10(cat):
    summary=obj(cat,"pls_summary");a=rows(cat,"pls4");b=rows(cat,"pls5");axis=np.load(cat.paths["axis"],allow_pickle=False)
    assert len(a)==len(b)==940 and all(float(r["raman_shift_cm_1"])==axis[i] for i,r in enumerate(a))
    fig=newfig(5.9,SPECS["F10"]["title"]);gs=fig.add_gridspec(2,1,left=.12,right=.96,top=.87,bottom=.22,hspace=.68)
    for i,(fold,nc,rs,ls) in enumerate([(4,6,a,"-"),(5,2,b,"--")]):
        ax=fig.add_subplot(gs[i]);trace(ax,[float(r["raman_shift_cm_1"]) for r in rs],[float(r["normalized_absolute_coefficient"]) for r in rs],gid=f"fold_{fold}",lw=.85,ls=ls)
        setup(ax,chr(65+i)+f"  Fold {fold}: SG + EMSC6 + centering; PLS {nc} components",r"Raman shift (cm$^{-1}$)","Stored normalized |coef.|");ax.set_ylim(-.04,1.08);ax.set_xlim(axis[0],axis[-1])
    fig.text(.12,.075,"Copied concordance: signed Pearson r = {:.3f}; absolute Spearman rho = {:.3f}\nSeparate fold-specific transformed feature spaces. No five-fold stability or band attribution.".format(summary["pearson_signed_coefficients"],summary["spearman_absolute_coefficients"]),fontsize=9,linespacing=1.5)
    return fig,{"fold04_stored_importance":table_copy(a,"pls4"),"fold05_stored_importance":table_copy(b,"pls5"),"stored_consensus":table_copy(rows(cat,"pls_consensus"),"pls_consensus"),"stored_concordance":[dict(record_kind="EXTRACTED",source_alias="pls_summary",pearson_signed_coefficients=summary["pearson_signed_coefficients"],spearman_absolute_coefficients=summary["spearman_absolute_coefficients"])]},{}

def f11(cat):
    m=rows(cat,"metadata");spec=np.load(cat.paths["spectra"],allow_pickle=False);axis=np.load(cat.paths["axis"],allow_pickle=False)
    record=next(r for r in rows(cat,"raw_manifest") if r["figure_number"]=="8")
    assert record["spectrum_ids"].split(";")==[x[0] for x in REPRESENTATIVES]
    assert "[399, 1579, 3021, 3379, 110, 1699, 2905, 2537, 3686, 4048]" in record["notes"]
    fig=newfig(10.2,SPECS["F11"]["title"]);gs=fig.add_gridspec(5,2,left=.12,right=.97,top=.94,bottom=.06,hspace=.90,wspace=.38);data=[]
    for i,(sid,row) in enumerate(REPRESENTATIVES):
        mm=m[row];assert mm["spectrum_id"]==sid and int(mm["source_row"])==row
        ax=fig.add_subplot(gs[i//2,i%2]);trace(ax,axis,spec[row],gid=sid,lw=.8)
        setup(ax,f"{chr(65+i)}  Patient {mm['patient_id']} | {sid}",r"Raman shift (cm$^{-1}$)","Raw intensity");ax.set_xlim(axis[0],axis[-1]);ax.ticklabel_format(axis="y",style="sci",scilimits=(0,0),useMathText=True)
        for j in range(940): data.append(dict(record_kind="EXTRACTED_RAW",spectrum_id=sid,source_row=row,patient_id=mm["patient_id"],axis_index=j,raman_shift_cm_1=float(axis[j]),raw_intensity=float(spec[row,j])))
    return fig,{"frozen_representative_raw_spectra":data},{}

def f12(cat):
    config=obj(cat,"preproc_config");assert len(config["pipelines"])==4
    fig=newfig(6.7,SPECS["F12"]["title"]);ax=fig.add_axes([.05,.06,.90,.85]);ax.axis("off");ax.set(xlim=(0,1),ylim=(0,1))
    ax.text(.02,.965,"SCHEMATIC ONLY | All 940 variables retained",fontweight="bold",fontsize=10)
    labels=["PP00  Raw -> training mean centering","PP01  Raw -> SG -> training mean centering","PP02  Raw -> SG -> spectrum-wise SNV -> centering","PP03  Raw -> SG -> training-reference EMSC6 -> centering"]
    for i,label in enumerate(labels): box(ax,.03,.79-i*.12,.94,.085,label,NAVY,fs=9)
    ax.plot([.02,.98],[.35,.35],color=GREY,ls="--")
    box(ax,.04,.115,.42,.18,"FIT: current training partition only\nEMSC reference + center vector\nModel-specific scaler when required",NAVY)
    box(ax,.55,.115,.41,.18,"APPLY: validation / test\nFrozen shared fitted state\nNever updated from held-out spectra",INK)
    arrow(ax,.46,.205,.55,.205);ax.text(.04,.02,"SG: 15 points, order 1, deriv. 0 | SNV: ddof=1 | EMSC: polynomial degree 6\nNo saved processed arrays; no preprocessing is run for this figure.",fontsize=9,linespacing=1.5)
    return fig,{"frozen_preprocessing_pathways":[dict(record_kind="EXTRACTED_SCHEMATIC_CONTRACT",**r) for r in rows(cat,"preproc_registry")]},{"schematic_only":True,"preprocessing_operations":0}

def f13(cat):
    a=ordered(rows(cat,"a_patient"));b=ordered(rows(cat,"b_patient"));assert len(a)==len(b)==35 and [r["patient_id"] for r in a]==[r["patient_id"] for r in b]
    fig=newfig(9.2,SPECS["F13"]["title"]);gs=fig.add_gridspec(1,2,left=.10,right=.97,top=.88,bottom=.08,wspace=.40)
    data=[]
    for i,(metric,name) in enumerate((('mae_mmol_L','MAE'),('rmse_mmol_L','RMSE'))):
        ax=fig.add_subplot(gs[i]);y=np.arange(35)
        for j in range(35): ax.plot([float(a[j][metric]),float(b[j][metric])],[j,j],color=GREY,lw=.8)
        scatter(ax,[float(r[metric]) for r in a],y,gid=name+"_A",color=NAVY,s=22,label="Phase A")
        scatter(ax,[float(r[metric]) for r in b],y,gid=name+"_B",color=RED,marker="s",s=20,label="Phase B")
        ax.set(yticks=y,yticklabels=[r["patient_id"] for r in a],ylim=(34.7,-.7),xlim=(0,None));setup(ax,chr(65+i)+"  "+name,name+" (mmol/L)","Patient ID","x")
        if i==0: ax.legend(frameon=False,ncol=2,loc="lower left",bbox_to_anchor=(-.03,1.07))
    for j in range(35): data.append(dict(record_kind="EXTRACTED_IDENTITY_PAIR",patient_id=a[j]["patient_id"],phase_a_mae_mmol_L=a[j]["mae_mmol_L"],phase_b_mae_mmol_L=b[j]["mae_mmol_L"],phase_a_rmse_mmol_L=a[j]["rmse_mmol_L"],phase_b_rmse_mmol_L=b[j]["rmse_mmol_L"]))
    return fig,{"stored_patient_errors":data},{}

def f14(cat):
    rr=rows(cat,"bootstrap");assert len(rr)==10000;summary=obj(cat,"b_head")["validation_optimism_gap"]
    fig=newfig(4.65,SPECS["F14"]["title"]);gs=fig.add_gridspec(1,2,left=.10,right=.96,top=.82,bottom=.21,wspace=.36);bins=[];annotations=[]
    for i,metric in enumerate(("mae","rmse")):
        values=numeric([r["gap_"+metric+"_mmol_L"] for r in rr]);ct,edges=np.histogram(values,bins=40,range=(values.min(),values.max()));assert ct.sum()==10000
        ax=fig.add_subplot(gs[i]);ax.stairs(ct,edges,fill=True,color=NAVY,alpha=.83,lw=.7);rec=summary["gap_"+metric];point=rec["point_estimate_mmol_L"];ci=rec["paired_ci_95_percentile_mmol_L"]
        ax.axvline(point,color=INK,lw=2.3);ax.axvline(point,color=AMBER,lw=1.3)
        for end in ("lower","upper"): ax.axvline(ci[end],color=INK,ls="--",lw=1.1)
        setup(ax,chr(65+i)+"  Gap_"+metric.upper(),"Phase A - Phase B (mmol/L)","Stored replicates")
        ax.text(.03,.97,"Point {:.3f}\n95% CI {:.3f}-{:.3f}".format(point,ci["lower"],ci["upper"]),transform=ax.transAxes,va="top",fontsize=9,bbox=dict(fc="white",ec="none",alpha=.90))
        for j,n in enumerate(ct): bins.append(dict(record_kind="NEW_DISPLAY_SUMMARY",metric=metric,bin_index=j,lower_edge=float(edges[j]),upper_edge=float(edges[j+1]),count=int(n),upper_inclusive=j==39))
        annotations.append(dict(record_kind="EXTRACTED",metric=metric,point_estimate_mmol_L=point,ci_lower_mmol_L=ci["lower"],ci_upper_mmol_L=ci["upper"]))
    fig.text(.10,.045,"40 bins per stored vector | 10,000 existing paired patient-bootstrap replicates\nConditional on frozen folds, selected models and predictions; no resampling here",fontsize=9,linespacing=1.5)
    return fig,{"bootstrap_histogram_counts":bins,"stored_point_and_ci":annotations},{}

def f15(cat):
    rs=ordered(rows(cat,"d_patient"));j=obj(cat,"d_summary")["primary"];assert len(rs)==35
    fig=newfig(4.5,SPECS["F15"]["title"]);ax=fig.add_axes([.12,.20,.55,.61])
    scatter(ax,[float(r["collection_depth_um"]) for r in rs],[float(r["mae_mmol_L"]) for r in rs],gid="depth_mae_pairs",s=32,alpha=.85)
    setup(ax,"35 stored patient pairs",r"Collection depth ($\mu$m)","Phase A patient MAE (mmol/L)","both")
    ci=j["bootstrap_95_percent_ci"]
    fig.text(.72,.73,"Copied primary result\n\nSpearman rho = {:.3f}\np = {:.3f}\n95% CI\n{:.3f} to {:.3f}\n\nObservational;\nnot causal evidence\nof irrelevance".format(j["spearman_rho"],j["monte_carlo_two_sided_p_value"],ci["rho_ci_lower"],ci["rho_ci_upper"]),va="top",fontsize=9,linespacing=1.45)
    fig.text(.12,.055,"No trend fit, smoothing, new correlation or influence calculation",fontsize=9)
    return fig,{"stored_depth_error_pairs":table_copy(rs,"d_patient"),"stored_primary_annotation":[dict(record_kind="EXTRACTED",spearman_rho=j["spearman_rho"],p_value=j["monte_carlo_two_sided_p_value"],ci_lower=ci["rho_ci_lower"],ci_upper=ci["rho_ci_upper"])]},{}

def f16(cat):
    src=rows(cat,"e_patient");manifest=rows(cat,"e_manifest");eligible={int(r["participant_id"]) for r in manifest if r["main"]=="true"};assert len(eligible)==45 and 17 not in eligible
    pr=[r for r in src if r["cohort"]=="0" and r["budget"]=="0"];assert len(pr)==90
    lk={(int(r["participant_id"]),int(r["regime"])):r for r in pr};assert len(lk)==90 and {k[0] for k in lk}==eligible
    data=[]
    for pid in sorted(eligible):
        for regime in (0,1):
            r=lk[(pid,regime)];assert r["repetitions"]=="5"
            data.append(dict(record_kind="EXTRACTED_WITH_PUBLICATION_UNIT_CONVERSION",participant_id=pid,cohort=0,budget=0,regime=regime,retained_spectra=r["retained_spectra"],repetitions=5,mae_mg_dL=r["MAE_p_mg_dL"],rmse_mg_dL=r["RMSE_p_mg_dL"],mae_mmol_L=float(r["MAE_p_mg_dL"])/18.0,rmse_mmol_L=float(r["RMSE_p_mg_dL"])/18.0,divisor=18.0))
    fig=newfig(11.1,SPECS["F16"]["title"]);gs=fig.add_gridspec(1,2,left=.10,right=.97,top=.90,bottom=.07,wspace=.39);ids=sorted(eligible)
    for i,(metric,label) in enumerate((("mae","MAE"),("rmse","RMSE"))):
        ax=fig.add_subplot(gs[i]);a=[r for r in data if r["regime"]==0];b=[r for r in data if r["regime"]==1];y=range(45)
        for n in range(45): ax.plot([a[n][metric+"_mmol_L"],b[n][metric+"_mmol_L"]],[n,n],color=GREY,lw=.75)
        scatter(ax,[r[metric+"_mmol_L"] for r in a],y,gid=metric+"_PD",s=20,color=NAVY,label="EXT-PD")
        scatter(ax,[r[metric+"_mmol_L"] for r in b],y,gid=metric+"_SL",s=19,color=RED,marker="s",label="EXT-SL")
        ax.set(yticks=list(y),yticklabels=ids,ylim=(44.8,-.8),xlim=(0,None));setup(ax,chr(65+i)+"  "+label,label+" (mmol/L)","Participant ID","x")
        if i==0: ax.legend(frameon=False,ncol=2,loc="lower left",bbox_to_anchor=(-.02,1.05))
    return fig,{"stored_external_participant_errors":data},{"cohort":0,"budget":0,"regimes":[0,1],"participants":45,"publication_unit_conversions":180}

FUNCTIONS={"F%02d"%i:globals()["f%02d"%i] for i in range(1,17)}

def snapshot(fig):
    fig.canvas.draw();renderer=fig.canvas.get_renderer();bounds=fig.bbox;data=[];text=[];outside=[]
    for ax in fig.axes:
        for artist in list(ax.lines)+list(ax.collections):
            gid=artist.get_gid()
            if gid and gid.startswith("data_"):
                if isinstance(artist,PathCollection): xy=np.asarray(artist.get_offsets(),dtype=np.float64)
                else: xy=np.column_stack((artist.get_xdata(),artist.get_ydata())).astype(np.float64)
                assert np.isfinite(xy).all();data.append(dict(gid=gid,xy=xy.tolist()))
    for artist in fig.findobj(match=Text):
        if artist.get_visible() and artist.get_text().strip():
            bb=artist.get_window_extent(renderer)
            # Hidden alternate ticks have no drawn extent; test only real nonzero bounds.
            if bb.width>0 and bb.height>0:
                item=dict(text=artist.get_text(),font_size_pt=artist.get_fontsize(),bounds_px=[bb.x0,bb.y0,bb.x1,bb.y1]);text.append(item)
                if bb.x0 < -1 or bb.y0 < -1 or bb.x1>bounds.width+1 or bb.y1>bounds.height+1: outside.append(item)
    images=[]
    for ax in fig.axes:
        for im in ax.images:
            v=np.ma.asarray(im.get_array());images.append(dict(shape=list(v.shape),values=np.where(np.ma.getmaskarray(v),-1,np.asarray(v)).tolist(),extent=list(im.get_extent())))
        for im in ax.collections:
            if isinstance(im,QuadMesh) and len(im.get_array().shape)==2:
                v=np.ma.asarray(im.get_array());images.append(dict(shape=list(v.shape),values=np.where(np.ma.getmaskarray(v),-1,np.asarray(v)).tolist()))
    return dict(figure_inches=fig.get_size_inches().tolist(),png_dpi=600,axes_count=len(fig.axes),artists=data,images=images,text=text,outside_canvas=outside)

def verify_freeze():
    environment();freeze=json.loads((L/"00_plan/FREEZE_v001.json").read_text(encoding="utf-8"))
    for rel,digest in freeze["bindings"].items(): assert sha(L/rel)==digest, "Frozen artifact mismatch: "+rel
    m=json.loads((L/"00_plan/SOURCE_MANIFEST_v001.json").read_text(encoding="utf-8"))
    for r in m["records"]: assert sha(r["path"])==r["expected_sha256"],"Source changed: "+r["path"]
    return freeze

def render(ids,attempt):
    verify_freeze();cat=Catalog().build()
    for fid in ids:
        assert fid in SPECS and not (L/"02_figures"/fid).exists(),"Refuse existing final figure"
        folder=L/"working"/fid/attempt
        if folder.exists(): raise RuntimeError("Refuse existing attempt "+str(folder))
        missing=[s for s in SPECS[fid]["sources"] if s not in cat.paths]
        if missing:
            exclusive(folder/"PENDING_SOURCE.json",json_bytes(dict(figure=fid,missing=missing)));continue
        fig,tables,extra=FUNCTIONS[fid](cat)
        for name,data in tables.items(): exclusive(folder/(name+".csv"),csv_bytes(data))
        snap=snapshot(fig);exclusive(folder/"artist_snapshot.json",json_bytes(snap))
        if snap["outside_canvas"]: raise RuntimeError("Text outside canvas; preserved attempt "+str(folder)+" "+json.dumps(snap["outside_canvas"]))
        base=fid+"_"+SPECS[fid]["title"].lower().replace(" ","_").replace("/","_").replace(",","").replace("-","_")
        for fmt in ("pdf","svg","png"):
            out=io.BytesIO();kwargs={"format":fmt}
            if fmt=="png":kwargs["dpi"]=600
            if fmt=="pdf":kwargs["metadata"]={"Title":SPECS[fid]["title"],"Author":"Raman Glucose Project: publication-only figure library","Creator":"Frozen render_library_v001.py","CreationDate":None,"ModDate":None}
            if fmt=="svg":kwargs["metadata"]={"Date":None,"Title":SPECS[fid]["title"]}
            fig.savefig(out,**kwargs);exclusive(folder/(base+"."+fmt),out.getvalue())
        plt.close(fig)
        pdf=pymupdf.open(folder/(base+".pdf"));assert len(pdf)==1
        pix=pdf[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),alpha=False);exclusive(folder/"preview_color.png",pix.tobytes("png"));pdf.close()
        im=Image.open(folder/"preview_color.png");gray=ImageOps.grayscale(im);out=io.BytesIO();gray.save(out,format="PNG");exclusive(folder/"preview_grayscale.png",out.getvalue())
        meta=dict(figure_id=fid,title=SPECS[fid]["title"],source_aliases=SPECS[fid]["sources"],recipe=SPECS[fid]["recipe"],tables=list(tables),caption=SPECS[fid]["caption"],extra=extra,attempt=attempt,scientific_operation_counters=dict(model_fits=0,preprocessing_operations=0,predictions_generated=0,performance_metrics_recalculated=0,new_confidence_intervals=0,bootstrap_draws=0,correlations_calculated=0,p_values_calculated=0,patient_win_counts=0,cross_dataset_inference=0),code_sha256=sha(__file__))
        exclusive(folder/"figure_record.json",json_bytes(meta));print("RENDERED",fid,folder,flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--figures",nargs="+");parser.add_argument("--attempt",default="a001");args=parser.parse_args()
    if args.figures: render(args.figures,args.attempt)
