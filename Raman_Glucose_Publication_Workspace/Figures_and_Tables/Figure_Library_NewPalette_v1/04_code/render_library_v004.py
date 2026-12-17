"""Display-index compatibility only: frozen registry physical row order, not policy text."""
import argparse,json,math
import render_library_v003 as revision3
base=revision3.base
from source_catalog_v001 import L,sha
def selection_data(cat):
    reg=[r for r in base.rows(cat,"joint_registry") if r["selectable"]=="True"]
    assert len(reg)==129 and len({r["joint_candidate_id"] for r in reg})==129
    out=[]
    for phase in ("A","B"):
        rs=base.rows(cat,"a_inner") if phase=="A" else [r for i in range(1,6) for r in base.rows(cat,"b_inner"+str(i))]
        look={(int(r["outer_fold"]),r["joint_candidate_id"]):r for r in rs};assert len(look)==len(rs)==645
        for ix,c in enumerate(reg,1):
            for fold in range(1,6):
                r=look.get((fold,c["joint_candidate_id"]));valid=r is not None and r["candidate_valid"]=="True"
                score=r["patient_balanced_mae_mmol_L"] if valid else ""
                if valid: assert math.isfinite(float(score))
                out.append(dict(record_kind="EXTRACTED",phase=phase,candidate_index=ix,outer_fold=fold,joint_candidate_id=c["joint_candidate_id"],pipeline_id=c["pipeline_id"],model_family=c["model_family"],valid=valid,stored_inner_pb_mae_mmol_L=score,invalid_reason=(r["invalid_reason"] if r else "MISSING")))
    return out,reg
def verify():
    result=revision3.verify();r=json.loads((L/"00_plan/CODE_REVISION_004.json").read_text(encoding="utf-8"));assert sha(__file__)==r["new_code_sha256"];return result
base.selection_data=selection_data;base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
