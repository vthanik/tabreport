import polars as pl, pandas as pd, narwhals as nw
p=pd.DataFrame({"a":[1,None],"b":[2,3]}); print(pd.__version__)
if hasattr(pd,"col"):
    c=pd.col("a").isna(); print(repr(c), [x for x in dir(c) if not x.startswith("__")][:8]); print(p.loc[c])
try: nw.from_native(p).select(pl.col("a").is_null())
except Exception as e: print("pl on pandas:",type(e).__name__,str(e)[:90])
