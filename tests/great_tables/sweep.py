import pandas as pd, inspect, re, collections, warnings
from great_tables import GT, loc, style
warnings.simplefilter("ignore")
d=pd.DataFrame({"g":["A","A","B"],"p":["x","y","z"],"a":[1.5,None,3.0],"b":[10,20,30]})
def mk(): return GT(d,rowname_col="p",groupname_col="g",id="t").tab_header("T","S").tab_spanner("SP",["a","b"]).tab_stubhead("H").tab_footnote("FN",loc.body("a",[0])).tab_source_note("SN").opt_row_striping()
b=mk(); J=b.as_gridwell(); H=b.as_raw_html()
def val(n,cur):
    if "color" in n: return "#123456"
    if n.endswith("style"): return "dashed" if "border" in n or "line" in n else "italic"
    if n.endswith("weight"): return "900"
    if n.endswith("transform"): return "uppercase"
    if n.endswith("align"): return "left" if cur!="left" else "right"
    if n.endswith("names"): return ["Courier New"]
    if isinstance(cur,bool): return not cur
    if any(n.endswith(x) for x in("width","size","padding","padding_horizontal","height","left","right")): return "17px"
    return None
rows=[]
for n,p in inspect.signature(GT.tab_options).parameters.items():
    if n=="self": continue
    o=getattr(b._options,n,None); v=val(n,getattr(o,"value",None))
    if v is None: rows.append((n,"?","?")); continue
    try:
        g=mk().tab_options(**{n:v}); rows.append((n,g.as_gridwell()!=J,g.as_raw_html()!=H))
    except Exception as e: rows.append((n,"err",str(e)[:60]))
c=collections.Counter((r[1],r[2]) for r in rows if r[1]!="err"); print(len(rows),c)
print("HTML only:",[r[0] for r in rows if r[1] is False and r[2] is True]); print("neither/unknown:",[r for r in rows if r[1] in("?","err") or (r[1] is False and r[2] is False)]); print("JSON only:",[r[0] for r in rows if r[1] is True and r[2] is False])
