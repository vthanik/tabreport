import polars as pl, polars.selectors as cs, pandas as pd, narwhals as nw
D={"country":["A","B","C"],"2022":[1,-2,3],"2023":[4,None,6],"2024":[None,8,-9]}; year_cols=["2022","2023","2024"]
df=pl.DataFrame(D); p=pd.DataFrame(D)
def mask(df,cells):
    r=cells(df) if callable(cells) and not isinstance(cells,(pl.Expr,nw.Expr)) else nw.from_native(df).select(cells) if isinstance(cells,nw.Expr) or (isinstance(cells,list) and isinstance(cells[0],nw.Expr)) else df.select(cells)
    r=nw.from_native(r,pass_through=False); assert len(r)==len(df) and set(r.columns)<=set(nw.from_native(df).columns)
    return {c:[bool(v) if v is not None else False for v in r[c].to_list()] for c in r.columns}
print("your list   ",mask(df,[pl.col(col).is_null() for col in year_cols[-2:]]))
print("one expr    ",mask(df,pl.col("2023","2024").is_null()))
print("negative    ",mask(df,cs.numeric()<0))
print("pandas func ",mask(p,lambda d:d[["2023","2024"]].isna()))
print("narwhals pd ",mask(p,nw.col("2023","2024").is_null()))
print("two columns ",mask(df,[(pl.col("2024")>pl.col("2023")).alias("2024")]))
