exec(open("gt.py").read().split("for k,t in T.items()")[0])
import gridwell
for k in T:
  x=gridwell.Table(T[k]); print(k,"warnings:",(x.warnings() if callable(x.warnings) else x.warnings))
