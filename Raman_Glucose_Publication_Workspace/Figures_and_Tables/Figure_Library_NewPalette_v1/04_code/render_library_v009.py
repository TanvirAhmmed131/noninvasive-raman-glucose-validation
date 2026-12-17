"""F11 visual-only top-row title clearance."""
import os
os.environ["MPLCONFIGDIR"]=r"C:\Users\admin\Desktop\Study\Raman_Glucose_Publication_Workspace\Figures_and_Tables\Figure_Library_NewPalette_v1\working\mplconfig"
import argparse,json
import render_library_v008 as revision8
base=revision8.base
from source_catalog_v001 import L,sha
_f11=base.FUNCTIONS["F11"]
def f11(cat):
    fig,tables,extra=_f11(cat)
    factor=(.90-.06)/(.94-.06)
    for ax in fig.axes:
        p=ax.get_position();ax.set_position([p.x0,.06+(p.y0-.06)*factor,p.width,p.height*factor])
    return fig,tables,extra
def verify():
    result=revision8.verify();r=json.loads((L/"00_plan/CODE_REVISION_009.json").read_text(encoding="utf-8"));assert sha(__file__)==r["new_code_sha256"];return result
base.FUNCTIONS["F11"]=f11;base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
