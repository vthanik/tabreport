import pandas as pd
from great_tables import GT, md, loc, style, vals
d=pd.DataFrame({"g":["A","A","B"],"p":["x","y","z"],"a":[1.5,None,3.0],"b":[1,2,3]})
g=(GT(d,rowname_col="p",groupname_col="g").tab_header("T","S").tab_spanner("SP",["a","b"]).cols_label(a="LA").fmt_number("a",decimals=2).sub_missing(missing_text="NM")
 .cols_width({"a":"90px"}).cols_align("center","b").tab_footnote("FN",loc.body("a",[0])).tab_source_note("SN").tab_stubhead("SH")
 .tab_style([style.text(weight="bold",color="red"),style.fill("yellow"),style.borders("top","solid","blue","2px")],loc.body("b",[1])))
try: g=g.grand_summary_rows(fns={"Tot":lambda x: x[["b"]].sum()})
except Exception as e: print("summary call:",e)
b=g._build_data("html")
print(b._heading, b._stubhead, [ (c.var,c.column_label,c.column_align,c.column_width) for c in b._boxhead._d])
print(b._spanners[0].spanner_label,b._spanners[0].vars,[(r.group_label,list(r.indices)) for r in b._stub.group_rows])
print(b._body.body.to_dict("list"),b._source_notes,b._footnotes[0].footnotes)
print([[(getattr(r,"id",None),getattr(r,"label",None),getattr(r,"values",None)) for r in (v if isinstance(v,list) else [v])] for v in b._summary_rows_grand._d.values()])
