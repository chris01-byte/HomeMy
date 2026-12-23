#!/usr/bin/python3.12
"""LA1: Streuungsrechnung mit dem verkleinerten ngspice-Modell (LA1_klein.py). Äußere Größen: stand/randbedingungen.json; Bausteine: W03_eichung.csv (min/typ/max, Dreieck)."""
import sys; sys.dont_write_bytecode=True
import numpy as np, json, time, os
from multiprocessing import Pool
import LA1_klein as K
def tri(r,a,b,c): return r.triangular(a,b,c)
def ltri(r,a,b,c): return float(np.exp(r.triangular(np.log(a),np.log(b),np.log(c))))
def ziehe(r,U=(33.,38.,42.)):
    """eine Ziehung aller Größen"""
    lk9=tri(r,.2,.5,1.0); lk10=tri(r,.2,.5,1.0)
    return dict(U0=tri(r,*U) if isinstance(U,tuple) else U,RQ=tri(r,23.9e-3,40.8e-3,81.6e-3),LQ=tri(r,.56e-6,.96e-6,2.22e-6),
      CPC=tri(r,100e-6,470e-6,1000e-6),RPC=tri(r,20e-3,50e-3,200e-3),LPC=ltri(r,.02e-6,.05e-6,5e-6),LK9=lk9*.75e-6,RK9=lk9*52e-3+4e-3,
      C5V=tri(r,544e-6,680e-6,816e-6),R5V=tri(r,50e-3,90e-3,250e-3),L5V=ltri(r,.3e-6,2e-6,10e-6),LK10=lk10*.75e-6,RK10=lk10*52e-3+4e-3,PPC=tri(r,10.,35.,65.),
      VBR1=tri(r,48.,50.5,53.),VBR2=tri(r,48.,50.5,53.),KCS=tri(r,.75,.95,1.08),KC1=tri(r,.8,1.0,1.15),VREV=tri(r,5e-3,10.5e-3,16e-3),TREV=tri(r,.46,.63,.90),kRac=tri(r,.8,1.0,1.4),kLac=tri(r,.8,1.0,1.5),
      IOL3=2.98*tri(r,.93,1.,1.07),IOL4=1.98*tri(r,.93,1.,1.07),TFT=tri(r,2.2,3.2,4.5),TSCP=tri(r,.05,.2,1.0),TFALL=tri(r,.13,.25,.45),TRCB=tri(r,.15,.28,.40),TOVP=tri(r,8.5,11.,14.),VOVP=tri(r,1.176,1.2,1.224),FET4='RGI=%.2f DVT=%.2f KC=%.2f KGD=1'%(tri(r,.6,1.28,2.),tri(r,-.4,0,.4),tri(r,.85,1.,1.15)))
def _ein(a):
    i,p,plus=a; q=dict(p); q.update(plus)
    try:
        k=K.kenn(K.lauf('mc_%d'%(os.getpid()),q)); return i,(k if k.get('opok',1) else None)
    except Exception as e: return i,None
def mc(N,plus,seed=11,U=(33.,38.,42.),mod=None,nproc=2):
    r=np.random.default_rng(seed); P=[ziehe(r,U) for _ in range(N)]
    if mod: P=[mod(p) for p in P]
    with Pool(nproc) as po: E=sorted(po.imap_unordered(_ein,[(i,p,plus) for i,p in enumerate(P)],chunksize=4))
    return P,[e for _,e in E]
def text(E,I=''):
    g=[e for e in E if e]; f=lambda k:np.array([e[k] for e in g]); q=lambda k,ps:' '.join('%.1f'%x for x in np.percentile(f(k),ps))
    n=len(g); return '%s n=%d(%d) | U1 sperrt %3.0f %% | VS<-1 %3.0f %% | VS min 0/5/50 %%: %s | VS max 95/100: %s | SYS max 50/95/100: %s | IN3 50/95/100: %s >67: %.0f %% | IN4 100: %s | eFuse3 aus %3.0f %% OVP %3.0f %%'%(I,n,len(E),100*(f('t_rcb')>=0).mean(),100*(f('VSmin')<-1).mean(),q('VSmin',(0,5,50)),q('VSmax',(95,100)),q('SYSmax',(50,95,100)),q('IN3',(50,95,100)),100*(f('IN3')>67).mean(),q('IN4',(100,)),100*(f('t3')>=0).mean(),100*(f('ovp')).mean())
if __name__=='__main__':
    aus=open('LA1_mc_heute.txt','w')
    for rcb in ('entprellt','speichert'):
        for I in (30.,45.,60.,80.,100.):
            t0=time.time(); P,E=mc(60,dict(I0=I,RCB=rcb)); s=text(E,'heute %s %3.0f A'%(rcb,I))+' (%.0f s)'%(time.time()-t0); print(s); print(s,file=aus); aus.flush()
