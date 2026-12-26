#!/usr/bin/env python3
"""B05X: kompakte Netzliste der Motion-Gate-Umgebung direkt aus modell/netz.net (KiCad-Export), eigener Parser."""
import re, sys, json
from pathlib import Path
A=Path('A')
txt=(A/'modell/netz.net').read_text(encoding='utf-8')
# einfacher S-Expr-Parser
tok=re.compile(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()]+')
def parse(s):
    st=[[]]
    for m in tok.finditer(s):
        t=m.group(0)
        if t=='(' : st.append([])
        elif t==')':
            x=st.pop(); st[-1].append(x)
        else: st[-1].append(t[1:-1] if t[0]=='"' else t)
    return st[0][0]
tree=parse(txt)
def get(n,k): return [x for x in n if isinstance(x,list) and x and x[0]==k]
comps={}
for c in get(get(tree,'components')[0],'comp'):
    ref=get(c,'ref')[0][1]; val=get(c,'value')[0][1]
    props={p[1][1] if isinstance(p[1],list) else p[1]:(p[2][1] if len(p)>2 and isinstance(p[2],list) else None) for p in get(c,'property')}
    comps[ref]=(val,props)
nets={}
pin={}
for n in get(get(tree,'nets')[0],'net'):
    name=get(n,'name')[0][1]
    nets[name]=[(get(k,'ref')[0][1],get(k,'pin')[0][1],(get(k,'pinfunction') or [['','']])[0][1]) for k in get(n,'node')]
    for r,p,f in nets[name]: pin[(r,p)]=(name,f)
if __name__=='__main__':
    for a in sys.argv[1:]:
        if a in comps:
            print(a,comps[a][0], {k:v for k,v in comps[a][1].items() if k and k.lower() in('mpn','dnp','manufacturer part','lcsc','bestueckt')})
            for (r,p),(n,f) in sorted(pin.items()):
                if r==a: print('   ',p,f,n)
        elif a in nets:
            print('NET',a)
            agg={}
            for r,p,f in nets[a]: agg.setdefault(r,[]).append(p)
            for r in sorted(agg): print('    %-8s %-22s %s'%(r,','.join(agg[r]),comps[r][0]))
