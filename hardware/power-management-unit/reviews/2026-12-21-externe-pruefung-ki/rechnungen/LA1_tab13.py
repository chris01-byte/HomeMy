from LA1_tab12 import *
def m(f,**k): return (lambda e: dict(f(e) if callable(f) else f,**k))
SV={}
for n,f in (('heute',{}),('K4',K4),('OE47',OE47)):
    SV[n+' o.Wandler']=m(f,wandler=False); SV[n+' o.Antriebe']=m(f,antriebe=False)
if __name__=='__main__': rechne_tab(sys.argv[1].split(';'),sys.argv[2].split(','),SV)
