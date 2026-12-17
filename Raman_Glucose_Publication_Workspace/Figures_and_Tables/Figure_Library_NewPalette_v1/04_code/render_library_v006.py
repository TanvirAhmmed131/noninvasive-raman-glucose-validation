"""F07 visual-only title wrapping and explicit copied similarity headline."""
import argparse,json
import render_library_v005 as revision5
base=revision5.base
from source_catalog_v001 import L,sha
_f07=base.FUNCTIONS["F07"]
def f07(cat):
    fig,tables,extra=_f07(cat)
    fig.axes[1].set_title("B  Patient-day identification\nRow-normalized; fixed ID order",loc="left",fontweight="bold",pad=9)
    j=base.obj(cat,"fp_summary")
    fig.text(.12,.61,"Copied macro similarity: within {:.3f} | between {:.3f}".format(j["patient_macro_mean_within_patient_similarity"],j["patient_macro_mean_between_patient_similarity"]),fontsize=9)
    return fig,tables,extra
def verify():
    result=revision5.verify();r=json.loads((L/"00_plan/CODE_REVISION_006.json").read_text(encoding="utf-8"));assert sha(__file__)==r["new_code_sha256"];return result
base.FUNCTIONS["F07"]=f07;base.verify_freeze=verify;base.__file__=__file__
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--figures",nargs="+",required=True);p.add_argument("--attempt",required=True);a=p.parse_args();base.render(a.figures,a.attempt)
