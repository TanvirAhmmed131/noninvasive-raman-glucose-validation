"""Independent verifier revision for declared categorical display offsets only."""
import argparse,json
import verify_library_v001 as base
from source_catalog_v001 import L,sha,exclusive,json_bytes
_xy=base.xy
def xy(snap,gid,x,y):
    if gid in ("a_model","b_model","c_model"):x=[float(v)-.08 for v in x]
    if gid in ("a_baseline","b_baseline","c_baseline"):x=[float(v)+.08 for v in x]
    return _xy(snap,gid,x,y)
base.xy=xy;base.__file__=__file__
if __name__=="__main__":
    r=json.loads((L/"00_plan/CODE_REVISION_003.json").read_text(encoding="utf-8"));assert sha(__file__)==r["independent_checker_sha256"]
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args()
    for fid in a.figures:
        folder=L/"working"/fid/a.attempt;result=base.verify(fid,folder);exclusive(folder/"independent_verification.json",json_bytes(result));print(fid,result["status"])
