import pandas as pd, inspect, json, warnings, sys
from great_tables import GT, loc, style, md, vals
warnings.simplefilter("ignore")
d=pd.DataFrame({"g":["A","A","B"],"p":["x","y","z"],"a":[1.5,None,3.0],"b":[10,20,30]})
def mk(side=False):
    g=(GT(d,rowname_col="p",groupname_col="g",id="t").tab_header("T","S").tab_spanner("SP",["a","b"]).tab_stubhead("H").tab_footnote("FN",loc.body("a",[0])).tab_footnote("F2",loc.body("b",[1])).tab_source_note("SN").tab_source_note("SN2").opt_row_striping()
      .grand_summary_rows(fns={"Tot":lambda x: x[["b"]].sum()}).summary_rows(fns={"Sub":lambda x: x[["b"]].sum()}))
    return g.tab_options(row_group_as_column=True) if side else g
def out(g):
    return g.as_raw_html(inline_css=True)
exec(open("sweep.py").read().split("rows=[]")[0].split("def val")[1].join(["def val",""]))
S={"container_padding_x":"17px","container_padding_y":"17px","container_overflow_x":"hidden","container_overflow_y":"hidden","table_layout":"auto","table_additional_css":[".gt_row {color: #123456;}"],"stub_indent_length":"17px","footnotes_marks":"letters","footnotes_spec_ref":"^b","footnotes_spec_ftr":"^b","footnotes_order":"marks_first","source_notes_sep":" @@ "}
R={"_base":out(mk()),"_side":out(mk(True))}; err={}
b=mk()
for n in inspect.signature(GT.tab_options).parameters:
    if n=="self" or n.startswith("ihtml"): continue
    v=S.get(n, val(n,getattr(getattr(b._options,n,None),"value",None)))
    if v is None: err[n]="no value"; continue
    extra={"source_notes_multiline":False} if n=="source_notes_sep" else {}
    try:
        R[n]=out(mk().tab_options(**{n:v},**extra)); R["side:"+n]=out(mk(True).tab_options(**{n:v},**extra))
    except Exception as e: err[n]=str(e)[:80]
json.dump(R,open("sweep2.json","w")); print(len(R),err)
