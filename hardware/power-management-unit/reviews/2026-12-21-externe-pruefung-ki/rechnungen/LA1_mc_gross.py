#!/usr/bin/python3.12
"""LA1: Streuungsrechnung mit dem Gesamtmodell (Kurzschluss an der Klemme J3 bzw. am 1-m-Kabel): Anteil der Grenzwertverletzungen, Auslösen von U1. Ziehungen werden gesichert (LA1_mc_gross.json)."""
import sys; sys.dont_write_bytecode=True
import json,os,time
from multiprocessing import Pool
from LA1_tab12 import *
from LA1_mc import tri,ltri
F2='LA1_mc_gross.json'
def zug(k,ev):
    r=np.random.default_rng(1000+k); lk9=tri(r,.2,.5,1.); lk10=tri(r,.2,.5,1.); fet='RGI=%.2f DVT=%.2f KC=%.2f KGD=%.2f'%(tri(r,.6,1.28,2.),tri(r,-.3,0,.3),tri(r,.8,1.,1.15),tri(r,.7,1.,1.3)); f7='RGI=%.2f DVT=%.2f KC=%.2f KGD=%.2f RDX=0.6m'%(tri(r,.5,1.01,1.6),tri(r,-.3,0,.3),tri(r,.8,1.,1.15),tri(r,.7,1.,1.3))
    p=dict(U0=tri(r,33.,42.,42.0001),RQ=tri(r,23.9e-3,40.8e-3,81.6e-3),LQ=tri(r,.56e-6,.96e-6,2.22e-6),CPC=tri(r,100e-6,470e-6,1000e-6),RPC=tri(r,20e-3,50e-3,200e-3),LPC=ltri(r,.02e-6,.05e-6,5e-6),LK9=lk9*.75e-6,RK9=lk9*52e-3+4e-3,C5V=tri(r,544e-6,680e-6,816e-6),R5V=tri(r,50e-3,90e-3,250e-3),L5V=ltri(r,.3e-6,2e-6,10e-6),LK10=lk10*.75e-6,RK10=lk10*52e-3+4e-3,PPC=tri(r,10.,35.,65.),
      RPD=tri(r,.7,1.,1.4),VBST=tri(r,10.8,11.8,13.),TSC2=tri(r,2.7,3.7,5.),THSC2=tri(r,.2e-3,7.24e-3,14.5e-3),FET1=fet,FET4=fet,FET7=f7,VBR1=tri(r,48.,51.5,53.),VBR2=tri(r,48.,51.5,53.),VBR60=tri(r,47.8,50.3,52.8),KCS=tri(r,.75,.95,1.08),KC1=tri(r,.8,1.,1.15),TSC1=tri(r,1.8,2.6,5.5),THSC1=tri(r,12e-3,20e-3,27e-3),RHG=tri(r,20.,28.,42.),IHG=tri(r,.2,.28,.45),VREV=tri(r,5e-3,10.5e-3,16e-3),TREV=tri(r,.46,.63,.9),TFT=tri(r,2.2,3.2,4.5),TSCP=tri(r,.05,.2,1.),TFALL=tri(r,.13,.25,.45),TRCB=tri(r,.15,.28,.4),TOVP=tri(r,8.5,11.,14.))
    cfa=tri(r,.4,1.,1.8); p.update(C3=cfa*1288e-6,C5=cfa*1288e-6,C8=cfa*815e-6)
    if ev=='J3 Klemme': p.update(fehler='J3',LF=ltri(r,5e-9,30e-9,100e-9),RF=ltri(r,.5e-3,2e-3,10e-3))
    else: l=tri(r,.3,1.,3.); p.update(fehler='KAB',LKF=l*tri(r,.55e-6,.75e-6,1.5e-6),RKF=l*9.9e-3,LF=30e-9,RF=5e-3)
    b=(tri(r,130e-6,200e-6,264e-6),tri(r,.02,.04,.12),14e-9,.15); return p,b
def mach(a):
    k,ev,sn=a; p,b=zug(k,ev); s=S12[sn]; q=dict(s('typ') if callable(s) else s)
    if 'BULK' in q: q['BULK']=(b[0],b[1],q['BULK'][2],b[3])
    p.update(q)
    try: r=kenn(lauf('gr_%d'%os.getpid(),p,'2n 40u 0 25n' if ev=='J3 Klemme' else '2n 60u 0 40n',timeout=150)); r={x:round(float(y),4) for x,y in r.items()}
    except Exception as e: r=dict(FEHLER=str(e)[-100:])
    return '%s|%s|%d'%(ev,sn,k),r
def aus(G,ev,sn):
    R=[r for k,r in G.items() if k.startswith('%s|%s|'%(ev,sn)) and 'FEHLER' not in r]; n=len(R)
    if not n: return
    f=lambda k:np.array([r[k] for r in R]); q=lambda k,ps=(5,50,95):'/'.join('%.0f'%x for x in np.percentile(f(k),ps)); a=lambda m:'%.0f %%'%(100*m.mean())
    print('%-9s %-14s n %d | SRC %s V (<-30: %s) | CS- 33 ns auf %s, ab %s V/us, 100 ns %s (>60: %s / %s) | IN3 %s V, max %.0f (>67: %s, >60,3: %s) | VDS7 %s (>100: %s) | VS min %s max %s | RSH1 min %s | U1 löst aus %s | U1 sperrt %s | U3 rück %s A | I2 %s'%(ev,sn,n,q('SRCmin'),a(f('SRCmin')<-30),q('SR33auf'),q('SR33ab'),q('SR100'),a(f('SR33')>60),a(f('SR100')>60),q('IN3max'),f('IN3max').max(),a(np.maximum(f('IN3max'),f('IN4max'))>67),a(np.maximum(f('IN3max'),f('IN4max'))>60.3),q('VDS7'),a(f('VDS7')>100),q('VS1min'),q('VS1max'),q('CS1min'),a(f('t_lh1')>=0),a(f('t_ld1')>=0),q('i3min'),q('I7')),flush=True)
if __name__=='__main__':
    G=json.load(open(F2)) if os.path.exists(F2) else {}; evs=sys.argv[1].split(';'); sn=sys.argv[2].split(','); N=int(sys.argv[3]); J=[(k,e,s) for k in range(N) for e in evs for s in sn if '%s|%s|%d'%(e,s,k) not in G]; t0=time.time()
    with Pool(2) as po:
        for k,r in po.imap_unordered(mach,J):
            G[k]=r; json.dump(G,open(F2,'w'))
            if time.time()-t0>550: po.terminate(); break
    for e in evs:
        for s in sn: aus(G,e,s)
