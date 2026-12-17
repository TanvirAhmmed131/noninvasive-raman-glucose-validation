"""Visual-QA-only revision: ignore Matplotlib ticks outside the drawn axis interval."""
import argparse,json
import render_library_v001 as base
from source_catalog_v001 import L,sha
_snapshot=base.snapshot
_verify=base.verify_freeze

def snapshot(fig):
    result=_snapshot(fig)
    inactive=[]
    renderer=fig.canvas.get_renderer()
    for ax in fig.axes:
        for axis in (ax.xaxis,ax.yaxis):
            drawn={id(t) for t in axis._update_ticks()}
            for tick in list(axis.majorTicks)+list(axis.minorTicks):
                if id(tick) not in drawn:
                    for label in (tick.label1,tick.label2):
                        bb=label.get_window_extent(renderer)
                        inactive.append((label.get_text(),[bb.x0,bb.y0,bb.x1,bb.y1]))
    def keep(r): return (r["text"],r["bounds_px"]) not in inactive
    result["text"]=[r for r in result["text"] if keep(r)]
    result["outside_canvas"]=[r for r in result["outside_canvas"] if keep(r)]
    result["undrawn_out_of_interval_tick_labels_excluded_from_qa"]=len(inactive)
    return result

def verify():
    result=_verify()
    revision=json.loads((L/"00_plan/CODE_REVISION_002.json").read_text(encoding="utf-8"))
    assert sha(__file__)==revision["new_code_sha256"]
    return result

base.snapshot=snapshot
base.verify_freeze=verify
base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args()
    base.render(a.figures,a.attempt)
