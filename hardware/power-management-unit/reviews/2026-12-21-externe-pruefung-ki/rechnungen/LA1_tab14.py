from LA1_tab12 import *
SL={}
for n,f in (('heute',{}),('K4',K4)):
    for l,r in ((1e-9,1e-3),(5e-9,2e-3),(30e-9,3e-3)): SL['%s %g nH'%(n,l*1e9)]=(lambda e,f=f,l=l,r=r: dict(f(e) if callable(f) else f,LF=l,RF=r))
if __name__=='__main__': rechne_tab(['SYS Motion aus','SYS Motion an'],['typ'],SL)
