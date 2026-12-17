"""Vector/layout-only corrections after batch-two visual inspection."""
import argparse,json
import render_library_v004 as revision4
base=revision4.base
from source_catalog_v001 import L,sha
_f04=base.FUNCTIONS["F04"];_f05=base.FUNCTIONS["F05"];_f06=base.FUNCTIONS["F06"];_snapshot=base.snapshot
def f04(cat):
    fig,tables,extra=_f04(cat)
    for ax in fig.axes:
        for c in ax.collections:
            if (c.get_gid() or "").startswith("data_"): c.set_clip_on(False)
    return fig,tables,extra
def f05(cat):
    fig,tables,extra=_f05(cat)
    fig.axes[1].tick_params(axis="y",labelleft=False)
    return fig,tables,extra
def f06(cat):
    fig,tables,extra=_f06(cat)
    for ax in fig.axes:
        ax.set_xlim(-.45,8.7)
        last=ax.texts[-1];last.set_position((8,0));last.set_ha("left");last.set_va("center")
    return fig,tables,extra
def snapshot(fig):
    for ax in fig.axes:
        for c in ax.collections: c.set_rasterized(False)
    return _snapshot(fig)
def verify():
    result=revision4.verify();r=json.loads((L/"00_plan/CODE_REVISION_005.json").read_text(encoding="utf-8"));assert sha(__file__)==r["new_code_sha256"];return result
base.FUNCTIONS.update(F04=f04,F05=f05,F06=f06);base.snapshot=snapshot;base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
