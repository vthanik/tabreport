import json, polars as pl, pandas as pd, narwhals as nw
src=open("sweep2.py").read().split('def mk(')[0]; exec(src)
def out(g):
    b=g._build_data("html"); return "<style>"+compile_scss(g,id="t",compress=False,all_important=False,variables=False)+"</style>"+b._render_as_html(make_page=False,all_important=False,variables=False)
df=pl.DataFrame({"country":["A","B","C"],"2022":[1,2,3],"2023":[4,None,6],"2024":[None,8,9]}); year_cols=["2022","2023","2024"]
g=GT(df,id="t").tab_style(style=style.fill(color="lightgray"),locations=[loc.body(columns=col,rows=pl.col(col).is_null()) for col in year_cols[-2:]])
json.dump({"x":out(g)},open("nulls.json","w"))
# our own rows=: an expression is worked out on the report's own data
print("polars expr", df.select(pl.col("2023").is_null()).to_series().to_list())
print("narwhals expr on polars", nw.from_native(df).select(nw.col("2023").is_null())["2023"].to_list())
p=pd.DataFrame(df.to_dict(as_series=False)); print("pandas", pd.__version__, hasattr(pd,"col"))
if hasattr(pd,"col"): print("pandas expr", type(pd.col("2023").isna()), p.assign(z=pd.col("2023").isna())["z"].tolist())
s=p.sort_values("country",ascending=False); print("expr follows a new order", s.assign(z=pd.col("2023").isna())["z"].tolist())
