import re
s=open("r/demo.rtf",encoding="latin-1").read()
cells=[int(x) for x in re.findall(r"\\cellx(\d+)",s)][:5]
def widen(t,k):
    m={c:c+k*(i+1) for i,c in enumerate(cells)}
    return re.sub(r"\\cellx(\d+)",lambda g:"\\cellx%d"%m[int(g[1])],t)
w=lambda n,t:open(f"x/tbx_{n}.rtf","w",encoding="latin-1").write(t)
w("base",s)
for k in(5,20,60,120): w(f"wide{k}",widen(s,k))
def ri(m):
    n=m[2].count("\\u160?"); return m[1].replace("\\qc","\\ri%d\\qc"%(120*n))+m[3] if n else m[0]
# trailing pad -> right indent
t=re.sub(r"(?m)^(\\pard\\plain\\intbl .*?)((?:\\u160\?)+)(\\cell)$",ri,s); w("indent",t)
w("figsp",re.sub(r"(?m)((?:\\u160\?)+)(\\cell)$",lambda m:"\\u8199?"*m[1].count("u160")+m[2],s))
