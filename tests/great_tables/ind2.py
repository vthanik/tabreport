import json, polars as pl
src=open("sweep2.py").read().split('def mk(')[0]; exec(src)
def out(g):
    return g.as_raw_html(inline_css=True)
g=GT(pl.DataFrame({"r":["L0","L1","L2","L3","L4","L5"],"v":list(range(6))}),rowname_col="r",id="t")
for k in range(1,6): g=g.tab_stub_indent(rows=[k],indent=k)
json.dump({"x":out(g)},open("ind2.json","w"))
