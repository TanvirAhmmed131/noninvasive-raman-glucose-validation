"""Visual-only batch-three spacing; no data extraction or summary definition changed."""
import argparse,json
from matplotlib.ticker import MaxNLocator
import matplotlib.patheffects as pe
import render_library_v006 as revision6
base=revision6.base
from source_catalog_v001 import L,sha
_f07=base.FUNCTIONS["F07"];_f08=base.FUNCTIONS["F08"];_f09=base.FUNCTIONS["F09"]
def f07(cat):
    fig,tables,extra=_f07(cat)
    a,m,c=fig.axes;a.set_position([.12,.73,.80,.18]);m.set_position([.20,.10,.60,.45]);c.set_position([.76,.10,.024,.45])
    m.set_xticks([1,5,10,15,20,25,30,35]);m.set_yticks([1,5,10,15,20,25,30,35])
    handles,labels=a.get_legend_handles_labels();a.get_legend().remove();fig.legend(handles,labels,loc="lower left",bbox_to_anchor=(.12,.625),ncol=2,frameon=False)
    for t in fig.texts:
        if t.get_text().startswith("Copied macro similarity"):t.set_y(.60)
    return fig,tables,extra
def f08(cat):
    fig,tables,extra=_f08(cat);fig.set_size_inches(base.WIDTH,6.0)
    handles,labels=fig.axes[0].get_legend_handles_labels()
    for ax in fig.axes:
        if ax.get_legend():ax.get_legend().remove()
    fig.axes[0].set_position([.29,.61,.67,.24]);fig.axes[1].set_position([.29,.18,.67,.24])
    fig.legend(handles,labels,loc="upper left",bbox_to_anchor=(.29,.945),ncol=2,frameon=False)
    return fig,tables,extra
def f09(cat):
    fig,tables,extra=_f09(cat)
    for ax in fig.axes[2:]:
        ax.xaxis.set_major_locator(MaxNLocator(nbins=6,integer=True))
        for line in ax.lines:
            if line.get_color()==base.AMBER:line.set_path_effects([pe.Stroke(linewidth=2.4,foreground=base.INK),pe.Normal()])
    return fig,tables,extra
def verify():
    result=revision6.verify();r=json.loads((L/"00_plan/CODE_REVISION_007.json").read_text(encoding="utf-8"));assert sha(__file__)==r["new_code_sha256"];return result
base.FUNCTIONS.update(F07=f07,F08=f08,F09=f09);base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
