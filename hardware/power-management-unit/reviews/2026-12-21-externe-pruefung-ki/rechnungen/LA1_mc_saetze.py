#!/usr/bin/python3.12
"""LA1: Stopp unter Last mit den vollständigen Sätzen (Streuungsrechnung) samt Folgen für die PC-Versorgung (E4c: der Rechner läuft weiter)."""
import sys,time,json; sys.dont_write_bytecode=True
from LA1_mc import *
SA={'heute':dict(tf=.15e-6),'R0':dict(tf=1e-6,D2='breit',CIN=(4.7e-6,'CX7S',.33,2e-9)),'R1':dict(tf=1e-6,D2='breit',CIN=(4.7e-6,'CX7S',.33,2e-9),BULK=(220e-6,.15,15e-9)),'O':dict(tf=1e-6,C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.)),
 'R1 alt':dict(tf=1e-6,D2='breit',CIN=(4.7e-6,'CX7S',.33,2e-9),BULK=(130e-6,.20,15e-9)),'O+Elko':dict(tf=1e-6,C1=(1e-6,'CX7S',0.),CEF=(1e-6,'CX7S',0.),BULK=(220e-6,.15,30e-9))}
def pc(P,E,seed=3,covp=0.0,cmin=0.0):
    """Zeit ohne Strom am PC-Abgang (ms) und Anteil der Fälle, in denen der PC-Eingang unter 8 V fällt"""
    r=np.random.default_rng(seed); T=[]; bad=0; n=0
    for p,e in zip(P,E):
        if not e: continue
        n+=1; vf=tri(r,1.09,1.122,1.15)*41.2; vr=p['VOVP']*41.2; ceff=(3*p['KCS']*4.7e-6*.38+.3e-6); il=5.1e-3; t0=tri(r,.65e-3,.75e-3,.87e-3) if e['t3']>=0 else 0.0
        v=e['SYSend'] if e['t_rcb']>=0 else min(e['SYSend'],p['U0']); t=t0; ov=e['ovp']>0
        if covp>0:
            tau=9.76e3*covp; va=p['U0']+(v-p['U0'])*(1-np.exp(-t0/tau)); ov=va>vr
            if ov: v=max(v-il*t0/ceff,p['U0'])
        if ov:
            if v>vf: t=max(t0,ceff*(v-vf)/il)+tri(r,58e-6,129e-6,225e-6)
            else: t=max(t0,tri(r,58e-6,129e-6,225e-6))
        c=max(p['CPC'],cmin); u=p['U0']**2-2*p['PPC']*t/c; T.append(t*1e3); bad+=u<64.
    T=np.array(T); return 'PC ohne Strom 50/95/100 %%: %.2f/%.2f/%.2f ms, PC-Eingang < 8 V: %.0f %%'%(np.median(T),np.percentile(T,95),T.max(),100*bad/max(n,1)),float(bad/max(n,1)),T
if __name__=='__main__':
    aus=open('LA1_mc_saetze.txt','a'); N=int(sys.argv[2]) if len(sys.argv)>2 else 80
    for n in sys.argv[1].split(','):
        for I in (45.,60.,80.,110.):
            t0=time.time(); P,E=mc(N,dict(I0=I,**SA[n]),U=(27.5,37.,42.),seed=77); s=text(E,'%-7s %3.0f A'%(n,I)); s1=pc(P,E)[0]; s2=pc(P,E,covp=100e-9)[0]; s3=pc(P,E,cmin=220e-6)[0]
            s='%s\n          %s\n          mit 100 nF an R44: %s\n          mit C_PC >= 220 uF: %s (%.0f s)'%(s,s1,s2,s3,time.time()-t0); print(s,flush=True); print(s,file=aus); aus.flush()
            json.dump(dict(P=P,E=E),open('LA1_spice/mcs_%s_%d.json'%(n.replace(' ','_').replace('+','_'),I),'w'))
