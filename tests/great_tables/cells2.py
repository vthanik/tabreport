import polars as pl, pandas as pd, narwhals as nw
df=pl.DataFrame({"a":[1,-1],"b":[2,-2]})
for n,c in {"dup":[pl.col("a")<0,pl.col("a")>0],"two":(pl.col("a")>0)&(pl.col("b")>0),"alias":((pl.col("a")>0)&(pl.col("b")>0)).alias("b"),"agg":pl.col("a").max()>0,"when":pl.lit(True)}.items():
    try: print(n, df.select(c).to_dict(as_series=False))
    except Exception as e: print(n, type(e).__name__)
