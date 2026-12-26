#!/usr/bin/python3.12
"""LA2: Prüfung des Lösers an geschlossenen Lösungen und an den Nexperia-Kennwerten."""
import numpy as np, math, time
from LA2_netz import *
def lc():
    """RLC-Reihenkreis, Sprung auf 42 V: Spitze und Periode gegen die geschlossene Lösung"""
    for L,C,Rr in ((1e-6,.1e-6,.05),(25e-9,67e-9,.02),(10e-9,5e-9,.05)):
        n=Netz(); n.quelle('q',0,42,1e-4); n.l('L','a','b',L=L,R=Rr); n.schalter('q','a',1e5,1e-9,1e-9,tau=1e-12); n.c('b',0,C); n.r('b',0,1e9); n.r('a',0,1e6); n.mess('u',[('b',1)])
        e=n.lauf(10*math.sqrt(L*C)*1.2+2e-9,guess=0,hmin=.05e-9,tolv=.25); w0=1/math.sqrt(L*C); d=Rr/2/L; w=math.sqrt(w0*w0-d*d); sp=42*(1+math.exp(-d*math.pi/w))
        print('RLC L=%g C=%g: Spitze %.3f V (genau %.3f), Zeit %.2f ns (genau %.2f), %d Schritte'%(L,C,e['u']['max'],sp,(e['u']['tmax']-1e-9)*1e9,math.pi/w*1e9,e['schritte']))
def gate(typ,vdd,idd,rg,rint,name):
    """Schaltzeiten wie im Datenblatt: VDS 50 V, RL 2 Ohm, VGS 10 V, RG(ext) 5 Ohm"""
    n=Netz(); n.quelle('dd',0,vdd,1e-3); n.r('dd','d',vdd/idd); n.r('gi','g',rint); n.r('ga','gi',rg); n.quelle('ga',0,0,1e-3) if 0 else None
    n.schalter('p','ga',1e3,1e-9,1e-7,2e-6,tau=1e-9); n.quelle('p',0,10,1e-3); n.schalter('ga',0,1e3,1e-9,2e-6,tau=1e-9); n.r('ga',0,1e4); n.fet('T','d','g',0,typ); n.mess('vga',[('ga',1)]); n.mess('vd',[('d',1)]); n.mess('vg',[('g',1)])
    e=n.lauf(4e-6,guess=0,hmin=.5e-9,hmax=2e-9,ndump=4000); s=e['spur']; t=s['t']*1e9; vd=s['vd']; vg=s['vga']
    def q(v,w,ab,r):
        for i in range(1,len(t)):
            if t[i]>ab and (v[i]-w)*(v[i-1]-w)<=0 and (v[i]-v[i-1])*r>0: return t[i]
        return float('nan')
    t0=q(vg,1.,0,1); a=q(vd,.9*vdd,t0,-1); b=q(vd,.1*vdd,t0,-1); t1=q(vg,9.,1999,-1); c=q(vd,.1*vdd,t1,1); d=q(vd,.9*vdd,t1,1)
    print('%s: td(on) %.0f, tr %.0f, td(off) %.0f, tf %.0f ns | Datenblatt %s'%(typ,a-t0,b-a,c-t1,d-c,name))
def ladung(typ,vdd,idd,ist):
    n=Netz(); n.quelle('dd',0,vdd,1e-3); n.last('dd','x',0); n.r('dd','d',vdd/idd*.02 if 0 else 1e-2)
    # Konstantstrom idd im Drain über Diode an vdd: Ersatz durch Lastwiderstand (Datenblatt: Konstantstrom); hier Integral der Kapazitäten
    T=FT[typ]; Q=lambda v:T['Cgs']*v; q=T['Cgs']*10+np.interp(vdd,GR,T['FQd'])-np.interp(-10,GR,T['FQd']); print('%s: QG(10 V) aus den Tabellen %.0f nC, Datenblatt %s'%(typ,q*1e9,ist))
lc(); ladung('ASE14',50,25,'122/244/366'); ladung('ASF10',50,25,'180/359/539')
gate('ASE14',50,25,5,1.01,'65/66/142/86'); gate('ASF10',50,25,5,1.28,'92/90/232/129')
