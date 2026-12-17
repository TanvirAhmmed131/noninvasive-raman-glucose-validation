"""Final F07 geometry and F09 reference legend outline; visual-only."""
import os
os.environ["MPLCONFIGDIR"]=r"C:\Users\admin\Desktop\Study\Raman_Glucose_Publication_Workspace\Figures_and_Tables\Figure_Library_NewPalette_v1\working\mplconfig"
import argparse,json
import render_library_v007 as revision7
base=revision7.base
from source_catalog_v001 import L,sha
_f07=base.FUNCTIONS["F07"];_f09=base.FUNCTIONS["F09"]
def f07(cat):
    fig,tables,extra=_f07(cat);a,m,c=fig.axes
    m.set_anchor("C");m.set_position([.25,.10,.42*7.0/base.WIDTH,.42]);c.set_position([.70,.10,.024,.42])
    return fig,tables,extra
def f09(cat):
    fig,tables,extra=_f09(cat)
    for ax in fig.axes:
        legend=ax.get_legend()
        if legend:
            for line in legend.legend_handles:
                if hasattr(line,"get_color") and line.get_color()==base.AMBER:line.set_path_effects([revision7.pe.Stroke(linewidth=2.4,foreground=base.INK),revision7.pe.Normal()])
    return fig,tables,extra
def verify():
    result=revision7.verify();r=json.loads((L/"00_plan/CODE_REVISION_008.json").read_text(encoding="utf-8"));assert sha(__file__)==r["new_code_sha256"];return result
base.FUNCTIONS.update(F07=f07,F09=f09);base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
