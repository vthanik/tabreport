import time,pandas as pd
exec(open("gt.py").read().split("for k,t in T.items()")[0])
import gridwell
for n in(61,1000,5000):
  d=pd.concat([a]*(n//61+1)).head(n).reset_index(drop=True)
  t=GT(d,rowname_col="term").cols_hide(["soc","row_type","indent_level","n_total","soc_n"])
  s=time.time(); t.gtsave("x/s.rtf"); al=time.time()-s
  g=gridwell.Table(t); s=time.time(); g.render_rtf(); print(n,"rows: gtsave",round(al,3),"s; Rust writer alone",round(time.time()-s,4),"s")
