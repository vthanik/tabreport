import pandas as pd, json
from great_tables import GT, md, loc, style
d=pd.DataFrame({"g":["A","A","B"],"p":["x","y","z"],"a":[1.5,None,3.0],"b":[10,20,30]})
base=GT(d,rowname_col="p",groupname_col="g").tab_header("T",md("**S**")).tab_spanner("SP",["a","b"]).cols_label(a="LA").fmt_number("a",decimals=2).sub_missing(missing_text="NM").cols_width({"a":"90px"}).tab_footnote("FN",loc.body("a",[0])).tab_source_note("SN")
full=(base.opt_stylize(style=5,color="blue").opt_row_striping().tab_options(table_font_names="Courier New",table_font_size="11px",heading_align="left",column_labels_background_color="#003366",data_row_padding="2px",table_width="80%")
 .data_color("b",palette=["white","red"]).tab_style([style.text(weight="bold",style="italic",decorate="underline",color="red"),style.fill("yellow"),style.borders(sides="top",color="blue",style="solid",weight="2px")],loc.body("b",[1])).tab_style(style.text(color="green"),loc.column_labels("a")).fmt_markdown("p"))
for n,g in (("base",base),("full",full)):
    j=json.loads(g.as_gridwell()); open(f"gw_{n}.json","w").write(json.dumps(j,indent=1)); print(n,len(json.dumps(j)),list(j))
print(json.dumps(j)[:6500])
open("full.html","w").write(full.as_raw_html(make_page=True))
