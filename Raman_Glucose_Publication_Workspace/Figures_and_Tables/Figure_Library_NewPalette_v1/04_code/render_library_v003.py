"""Visual-only: clear F03 title/legend and close paired markers; readable F02 ID ticks."""
import argparse,json
import render_library_v002 as revision2
base=revision2.base
from source_catalog_v001 import L,sha
_f02=base.FUNCTIONS["F02"]
_f03=base.FUNCTIONS["F03"]
def f02(cat):
    fig,tables,extra=_f02(cat)
    for ax in fig.axes[1:]: ax.set_xticks(range(1,36,2))
    return fig,tables,extra
def f03(cat):
    fig,tables,extra=_f03(cat)
    handles,labels=fig.axes[0].get_legend_handles_labels()
    for ax in fig.axes:
        if ax.get_legend(): ax.get_legend().remove()
        for col in ax.collections:
            gid=col.get_gid() or ""
            if gid.endswith("_model") or gid.endswith("_baseline"):
                xy=col.get_offsets().copy();xy[:,0]+=-.08 if gid.endswith("_model") else .08;col.set_offsets(xy)
        for line in ax.lines:
            x=list(line.get_xdata())
            if len(x)==2 and x[0]==x[1]: line.set_xdata([x[0]+.08,x[0]-.08])
    fig.legend(handles,labels,loc="lower left",bbox_to_anchor=(.12,.005),frameon=False,ncol=2)
    extra["category_display_offsets"]={"procedure":-.08,"baseline":.08}
    return fig,tables,extra
def verify():
    result=revision2.verify()
    record=json.loads((L/"00_plan/CODE_REVISION_003.json").read_text(encoding="utf-8"))
    assert sha(__file__)==record["new_code_sha256"]
    return result
base.FUNCTIONS["F02"]=f02;base.FUNCTIONS["F03"]=f03;base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
