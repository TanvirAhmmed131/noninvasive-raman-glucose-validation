"""Non-scientific freeze, exclusive promotion, checkpoints and final package management."""
from pathlib import Path
import argparse, csv, datetime, io, json, sys, hashlib, ast, zipfile
from source_catalog_v001 import L, R, W, Catalog, exclusive, json_bytes, sha
from figure_specs_v001 import SPECS, PALETTE, BATCHES

PROTOCOL="""# Raman Glucose candidate figure library: visualization amendment v001

Status: FROZEN_FOR_THIS_AUTHORIZED_LIBRARY. Candidate IDs F01-F16 are not final manuscript numbers.
Run: RG-FIGLIB-9e646125-b203-4f67-bb81-5ce1d80e1274.

## Scope and preservation

Only the new Figure_Library_NewPalette_v1 directory is writable. The research root, existing publication materials, manuscript, completed packages and baseline packages remain read-only. The older Desktop workspace is excluded. No original experiment/preprocessing/evaluation/renderer script is imported or executed. Missing essential authority gives PENDING_SOURCE for the affected figure; an authentication or checkpoint mismatch stops the run. No overwrite, cleanup or silent repair is permitted. Unfinished attempts are retained under working and any used code revision must be independently frozen with a reason before use.

## Scientific calculation boundary

The figure-specific recipes and captions in FIGURE_SPECIFICATIONS_v001.json are binding. The only new descriptive operations are F02 raw spectral mean and sample SD, F07 identification-matrix counts and row percentages, F09 fixed rank-based selection, F14 histogram bin counts, and documented publication unit conversion/display indexing. Identity joins, reshaping and plotting geometry are permitted. No new original performance metrics, prediction errors, correlations, win counts, confidence intervals, resampling, tests, modeling or preprocessing. Stored values and differences remain source values. The later baseline artifacts are post-hoc and do not restore global/historical outcome blinding.

## Exact recipes

F02: read all 4341 rows x 940 columns, require finite values and axis length940, strictly increasing unchanged axis. Arithmetic float64 mean along rows; float64 sample SD ddof1. Equal spectrum weights; no clipping, offsets, filtering, scaling, smoothing or baseline correction. Independent verifier uses math.fsum and a two-pass SD, not the renderer's reduction. Compare intensities with absolute1e-8 plus relative5e-12; this is not a glucose-scale tolerance.

F07: one vote per stored patient-day identification row. True ID rows, predicted ID columns; IDs1..35 in ascending order. Integer counts exactly; row totals must equal stored observed-day counts. Percent=100*count/row_total; tolerance1e-10 percentage points. No new headline accuracy; the patient-macro summary is copied. No new similarities/templates/PCA.

F09: all33 eligible patients, excludes18 and29. Sort stored PhaseC MAE ascending; tie by numeric patientID. Select one-based ranks9,17,25 only after this freeze. Independent verifier sorts stored decimal strings. Sequence order: ascending analysis_day then source_row, discrete indices1..n, boundaries between different observed day labels. No interpolation/continuous glucose trace. All666 stored observations and original locked means are traceable, including unselected patients in the plotted-data table.

F14: each of two stored10000-value gap vectors;40 equal-width bins over that vector's complete finite range. numpy.histogram counts, final bin upper-inclusive. Independent verifier validates endpoints/spacing then counts originals with bisect. Integer counts and totals exact. Original point/CI boundaries copied from combined JSON; no new resampling or interval calculation.

External: mmol/L=mg/dL/18.0. F08 copies the existing harmonization; F16 converts stored participant MAE/RMSE only. Original unrounded mg/dL and source field identities retained; converted float64 agreement absolute1e-12. No pooling/cross-dataset inferential calculation.

All other extracted numeric coordinates and annotations must round-trip identically as float64 (no approximate substitution); integers/identity sets exact. CSV preserves17 significant digits. Generally three-decimal display for glucose errors and stored concordance only. Scientific text must retain mandatory labels, task limitations, conditional uncertainty qualifications and post-hoc disclosures.

## Design rules

Navy #121358 PhaseA/EXT-PD; red #D51C39 PhaseB/EXT-SL; green #276F27 PhaseC; amber #FFC94D mean/reference with dark outlines. Neutral repeated traces and connectors. Red/green supplemented with squares/triangles and labels. No additional patient colors. White backgrounds, DejaVu Sans; nominal9pt text, minimum8.5pt ticks. Width180mm; height tailored to readable panels. PDF/SVG remain vector; PNG600dpi. Heatmaps are vector quadrilateral meshes, navy-white sequential, with invalid/missing grey crosses. Their color normalization uses full stored valid score range as display geometry only. No cross-fold score averaging.

F04 retains exactly [-10,35] axes, 5mmol/L ticks, equal scale and square panels. All4341 pairs perphase, identity join only; no regression, jitter, clipping, omission or coordinate aggregation. F10 copies already normalized within-fold absolute coefficients into separate panels; no new normalization. F11 exactly the ten frozen QC examples with original raw values. F12 is schematic only: no search for or creation of transformed arrays.

## Execution, verification and resumption

Batches: F01-F03; F04-F06; F07-F09; F10-F12; F13-F15; F16 plus collection review. New attempts are exclusive; failed/incomplete attempts remain unchanged. Independent verifier re-authenticates original inputs, checks source-to-table and source-to-artist bindings, full populations, PDF vector/page geometry, actual PNG dimensions and text encoding. Human/model visual review checks full-size color and grayscale, labels, clipping, overlap, units, readability and redundant encodings before exclusive promotion. A checkpoint records every completed final hash, protocol/code/source/environment bindings, visual findings and exact next batch. Checkpoints are append-only and hash-chain their predecessor. A resumed run verifies all these bindings before continuing.

Final SHA256SUMS covers all retained deliverables including immutable freeze/checkpoint records and source code, but excludes itself and working/. ZIP is inside the library, contains the deliverable payload but not itself or the outer final receipt (to avoid self-reference). The outer receipt includes the ZIP. The ZIP payload has its own member list and is verified byte-for-byte against retained files. Original source binaries are not copied; their exact paths/hashes/governors remain reference-only. This is not a self-contained research dataset archive.
"""

def freeze():
    if (L/"00_plan/FREEZE_v001.json").exists(): raise RuntimeError("Freeze already exists; do not recreate")
    cat=Catalog().build()
    from render_library_v001 import environment
    env=environment()
    exclusive(L/"00_plan/FIGURE_PROTOCOL_v001.md",PROTOCOL)
    exclusive(L/"00_plan/FIGURE_SPECIFICATIONS_v001.json",json_bytes(dict(specifications=SPECS,palette=PALETTE,batches=BATCHES)))
    exclusive(L/"00_plan/SOURCE_MANIFEST_v001.json",json_bytes(cat.manifest()))
    exclusive(L/"00_plan/ENVIRONMENT_v001.json",json_bytes(env))
    bindings={}
    for p in sorted((L/"04_code").glob("*_v001.py")):
        raw=p.read_bytes();assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n")
        ast.parse(raw,filename=str(p));compile(raw,str(p),"exec");bindings[p.relative_to(L).as_posix()]=sha(p)
    for p in sorted((L/"00_plan").iterdir()):
        if p.is_file(): bindings[p.relative_to(L).as_posix()]=sha(p)
    bindings["RUN_IDENTITY.json"]=sha(L/"RUN_IDENTITY.json")
    record=dict(version="v001",reason="Initial scientific recipes and independent verification frozen before any new display calculation",created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),bindings=bindings,forbidden_scientific_operations_authorized=0)
    exclusive(L/"00_plan/FREEZE_v001.json",json_bytes(record))
    print("FROZEN",len(cat.records),"consulted sources",sha(L/"00_plan/FREEZE_v001.json"))

def existing():
    cp=sorted((L/"00_plan/checkpoints").glob("CHECKPOINT_*.json")) if (L/"00_plan/checkpoints").exists() else []
    if not cp: return [],{},None
    for n,p in enumerate(cp):
        j=json.loads(p.read_text(encoding="utf-8"))
        if n: assert j["previous_checkpoint_sha256"]==sha(cp[n-1])
        for rel,digest in j["verified_final_files"].items(): assert sha(L/rel)==digest,rel
        for rel,digest in j["frozen_bindings"].items(): assert sha(L/rel)==digest,rel
    j=json.loads(cp[-1].read_text(encoding="utf-8"));return j["completed_figure_ids"],j["verified_final_files"],cp[-1]

def checkpoint(ids,attempt,visual_note):
    from render_library_v001 import verify_freeze
    verify_freeze();completed,files,previous=existing()
    assert not set(ids)&set(completed)
    for fid in ids:
        folder=L/"working"/fid/attempt
        verification=json.loads((folder/"independent_verification.json").read_text(encoding="utf-8"));assert verification["status"]=="NUMERICAL_AND_FORMAT_PASS"
        record=json.loads((folder/"figure_record.json").read_text(encoding="utf-8"))
        assert not (L/"02_figures"/fid).exists() and not (L/"01_plot_data"/fid).exists() and not (L/"03_captions"/(fid+".md")).exists()
        outmap={}
        for p in folder.iterdir():
            if p.suffix in (".pdf",".svg",".png") and p.name.startswith("F"): dest=L/"02_figures"/fid/p.name
            elif p.suffix==".csv":dest=L/"01_plot_data"/fid/p.name
            elif p.name in ("figure_record.json","artist_snapshot.json","independent_verification.json"):dest=L/"05_review"/fid/p.name
            else:continue
            exclusive(dest,p.read_bytes());assert sha(dest)==sha(p);outmap[dest.relative_to(L).as_posix()]=sha(dest)
        caption=L/"03_captions"/(fid+".md");exclusive(caption,"# "+fid+" — "+record["title"]+"\n\n"+record["caption"]+"\n")
        outmap[caption.relative_to(L).as_posix()]=sha(caption)
        visual=L/"05_review"/fid/"visual_qa.json";exclusive(visual,json_bytes(dict(status="PASS",review="Color and grayscale final-size review",note=visual_note,attempt=attempt,minimum_font_pt=8.5,scientific_changes=0)))
        outmap[visual.relative_to(L).as_posix()]=sha(visual);files.update(outmap);completed.append(fid)
    nextbatch=next((b for b in BATCHES if any(fid not in completed for fid in b)),[])
    n=1 if previous is None else int(previous.stem.split("_")[-1])+1
    freeze_path=L/"00_plan/FREEZE_v001.json";fr=json.loads(freeze_path.read_text(encoding="utf-8"));bound=dict(fr["bindings"]);bound[freeze_path.relative_to(L).as_posix()]=sha(freeze_path)
    for p in sorted((L/"00_plan").glob("CODE_REVISION_*.json")):bound[p.relative_to(L).as_posix()]=sha(p)
    exclusive(L/"00_plan/checkpoints"/f"CHECKPOINT_{n:03d}.json",json_bytes(dict(run_id="RG-FIGLIB-9e646125-b203-4f67-bb81-5ce1d80e1274",completed_figure_ids=completed,verified_final_files=files,frozen_bindings=bound,previous_checkpoint_sha256=sha(previous) if previous else None,next_batch=nextbatch,unresolved_issues=[],created_at=datetime.datetime.now(datetime.timezone.utc).isoformat())))
    print("CHECKPOINT",n,"COMPLETED",completed,"NEXT",nextbatch)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("action",choices=["freeze","checkpoint"]);p.add_argument("--figures",nargs="+");p.add_argument("--attempt");p.add_argument("--visual-note");a=p.parse_args()
    if a.action=="freeze":freeze()
    else:
        assert a.figures and a.attempt and a.visual_note;checkpoint(a.figures,a.attempt,a.visual_note)
