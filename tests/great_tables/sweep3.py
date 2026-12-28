import json,re
src=open("sweep2.py").read(); pre=src.split('R={"_base"')[0].replace('"g":["A","A","B"]','"g":["aa","aa","bb"]')
exec(pre)
miss=json.load(open("miss.json")); P={}; names=set(inspect.signature(GT.tab_options).parameters)
from great_tables import GT as G
for n in miss:
    m=re.match(r"(.*(?:border(?:_(?:top|bottom|left|right|lr))?|lines))_(style|width|color)$",n)
    pin={}
    if m:
        for k,v in (("style","solid"),("width","9px"),("color","#00FF00")):
            if m[1]+"_"+k in names: pin[m[1]+"_"+k]=v
    v=S.get(n,val(n,getattr(getattr(mk()._options,n,None),"value",None)))
    if n.endswith("color") and "border" in n+"": v="#123456"
    if n.endswith("weight"): v="bold"
    def build(o,side):
        g=mk(side)
        if "stub_indent" in n: g=g.tab_stub_indent(rows=[0],indent=3) 
        if "order" in n: g=g.tab_style(style.text(weight="bold"),loc.body("a",[0]))
        return out(g.tab_options(**{**pin,**o}))
    for side in (False,True):
        P[("side:" if side else "")+n]=[build({},side),build({n:v},side)]
json.dump(P,open("sweep3.json","w")); print(len(P))
