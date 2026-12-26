#!/usr/bin/python3.12
"""LA2: Nachbildung dreier Messbilder von TI mit dem eigenen Löser (gemessene Werte: W03_messwerte.txt, aus den Vektordaten der TI-Unterlagen gelesen).
 (1) SLUSEE5E Bild 9-13 (Platine TPS48111Q1EVM, SLUUCO3A S. 3, 12): harter Kurzschluss 48 V
 (2) SNOSDF6 Bild 8-13 (LM74930Q1EVM, SLUUCW6 S. 11, 14 bis 16): Kurzschluss 12 V
 (3) SLVUBQ5A Bild 8 (TPS16630, 32 V): Kurzschluss am eFuse-Ausgang"""
import sys
from LA2_netz import *
def erste(t,v,w,ab,r):
    for i in range(1,len(t)):
        if t[i]>ab and (v[i]-w)*(v[i-1]-w)<=0 and v[i]!=v[i-1] and (v[i]-v[i-1])*r>0: return t[i-1]+(t[i]-t[i-1])*(w-v[i-1])/(v[i]-v[i-1])
    return float('nan')
def evm4811(kgd=1.0,rpd=1.0,ipd=3.0,tpd=25e-9,verzug=.3785e-6,Lk=.40e-6,Rk=22e-3,Lin=48e-9,ld2=4e-9,rgi=1.0):
    n=Netz(); tk=.2e-6; n.quelle('b',0,48,30e-3); n.l('Lb','b','vin',L=2e-6); n.c('vin','e1',47e-6); n.r('e1',0,.35); n.c('vin','c19',5e-6); n.r('c19',0,4e-3); n.c('vin','c16',.6e-6); n.r('c16',0,6e-3)
    n.l('Lin','vin','d',L=Lin,R=1e-4); n.r('vin','d',20.); n.fet('Q1','d','g1','out','IAUS300',m=1,kgd=kgd); n.fet('Q2','d','g2','out','IAUS300',m=1,kgd=kgd); n.r('gk','g1',2.21+rgi); n.r('gk','g2',2.21+rgi)
    n.quelle('gk','out',13.2,1e5); n.l('Ld2','od','out',L=ld2); n.diode('D2',0,'od',.45,22e-3); n.c('out',0,30e-12); n.l('Lk','out','k1',L=Lk,R=Rk); n.schalter('k1',0,1/2e-4,1e-6,tk,tau=2e-9); n.r('out',0,1000)
    n.u2.update(Vscp2=1.,tscp2=1.,tau2=1e-6,Rsh2=1e-3,Lsh2=0,Ipd=ipd,Rpd=rpd,tpd=tpd,toff2=round((tk+verzug)/.25e-9)*.25e-9,entpr2=1); n.u2k=[n.k('gk'),n.k('out'),n.zw('Lin'),-1]
    n.mess('out',[('out',1)]); n.mess('outf',[('out',1)],tau=1/(2*math.pi*20e6)); n.mess('gs',[('gk',1),('out',-1)])
    e=n.lauf(8.8e-6,hmax=8e-9,guess=48,ndump=9000); s=e['spur']; t=s['t']; o=s['outf']; i=s['i_Lk']; toff=tk+verzug; w=43.5
    print('(1) TPS4811-EVM kgd %.2f, PD %.2f Ohm: Strom bei PD %.1f A (gemessen 38,5), Spitze %.1f A (53,2) nach %.2f µs (0,54), PD bis VOUT 90 %% %.0f ns (110), 90-10 %% %.0f ns (59), VOUT min %.1f V (-1,5), 2/6 µs nach Spitze %.1f/%.1f A (38,1/21,1); %d Schritte'%(kgd,rpd,np.interp(toff,t,i),i.max(),(t[i.argmax()]-tk)*1e6,(erste(t,o,.9*w,toff,-1)-toff)*1e9,(erste(t,o,.1*w,toff,-1)-erste(t,o,.9*w,toff,-1))*1e9,o[(t>toff)&(t<toff+.8e-6)].min(),np.interp(t[i.argmax()]+2e-6,t,i),np.interp(t[i.argmax()]+6e-6,t,i),e['schritte']))
def evm74930(Ls=.11e-6,Rs=66e-3,Lk=.50e-6,Rk=25e-3,esr=.221,verzug=2.95e-6,Ihg=.28,Rhg=28.,kgd=1.):
    n=Netz(); tk=1e-6; n.quelle('b',0,12.1,1e-3); n.l('Lb','b','vin',L=Ls,R=Rs); n.c('vin',0,.09e-6); n.fet('Q3','vin','g3','com','IPB320',kgd=kgd,vav=210); n.r('hg','g3',2.5); n.c('com',0,.09e-6); n.fet('Q4','outx','g4','com','TQM050',vav=66); n.quelle('g4','com',7.,1.5)
    n.l('Rsh','outx','out',L=.5e-9,R=1e-3); n.c('out','c5',2.0e-6); n.r('c5',0,5e-3); n.c('out','c10',100e-6); n.l('L10','c10','c10b',L=15e-9,R=esr); n.r('c10b',0,1e-4); n.r('hg','h6',100); n.c('h6',0,10e-9); n.quelle('hg','com',11.1,2e5)
    n.l('Lk','out','k1',L=Lk,R=Rk); n.schalter('k1',0,1/2e-4,1e-6,tk,tau=2e-9); n.u1.update(Vscp1=9.,tscp1=1.,tau1=1e-6,Rsh1=1e-3,Ihg=Ihg,Rhg=Rhg,rcb=0,toff1=round((tk+verzug)/.25e-9)*.25e-9,tauac=5e-8,Rdg=1.,Idg=1.,Vg46=7.); n.u1k=[n.k('hg'),n.k('com'),n.k('g4'),n.k('com'),n.k('outx'),n.zw('Rsh') if 0 else 2,-1,-1,n.k('com')]
    n.mess('out',[('out',1)]); n.mess('hg',[('hg',1)]); n.mess('vin',[('vin',1)]); e=n.lauf(32e-6,hmax=32e-9,guess=12.,ndump=12000); s=e['spur']; t=s['t']; i=s['i_Lk']; o=s['out']; to=tk+verzug; q=lambda x:np.interp(tk+x*1e-6,t,i)
    print('(2) LM74930-EVM Senke %.2f A/%.0f Ohm: I(2,95 µs) %.1f A (51,5), Spitze %.1f A (58,0) nach %.2f µs (3,75), VOUT 7,6 auf 1 V in %.2f µs (0,87), HGATE nach 0,15 µs %.1f V (12,0), 10/20/30 µs %.1f/%.1f/%.1f A (37,3/17,6/7,3), VOUT min %.2f V (-0,9); %d Schritte'%(Ihg,Rhg,q(2.95),i.max(),(t[i.argmax()]-tk)*1e6,(erste(t,o,1.,to,-1)-erste(t,o,7.6,to,-1))*1e6,np.interp(to+.15e-6,t,s['hg']),q(10),q(20),q(30),o.min(),e['schritte']))
def evm2663(Li=.23e-6,Ri=.247,Lk=.64e-6,Rk=.314,ttr=2.15e-6,tf=.362e-6):
    n=Netz(); tk=1e-6; n.quelle('b',0,32,1e-3); n.l('Lb','b','vin',L=Li,R=Ri); n.nk('vin','cix','X7R105',.95); n.r('cix',0,5e-3); n.efuse('E','vin','out',Ron=.031,Isat=300,Vd=.7,Rd=.02,I3=1e9,tft=1,Iscp=41.4,tscp=1e-10,tfall=tf,Vrev=-1e9,trcb=1,Ovr=1e9,Ovf=0,tov=1,tauov=0,IOL=1,tpause=1,tovein=1)
    n.nk('out','cox','X7R105',.95); n.r('cox',0,5e-3); n.diode('DD',0,'out',.4,.02); n.l('Lk','out','k1',L=Lk,R=Rk); n.schalter('k1',0,1/2e-4,1e-6,tk,tau=2e-9); n.r('out',0,1000); n.mess('vin',[('vin',1)]); n.mess('out',[('out',1)])
    e=n.lauf(6.5e-6,hmax=8e-9,guess=32,ndump=6000); s=e['spur']; t=s['t']; i=s['i_Lb']; print('(3) TPS16630-EVM: Eingangsstrom Spitze %.1f A (gemessen 50,3; ngspice W03 47,4), VIN min %.1f V (18,3; 16,5), VIN Spitze %.1f V (57,1; 53,7), Strom min %.1f A (-24,4; -24,3); eFuse trennt bei %.2f µs (2,15); %d Schritte'%(i.max(),s['vin'][(t<tk+2.2e-6)].min(),s['vin'].max(),i.min(),(e['E_E']['taus']-tk)*1e6,e['schritte']))
for kg in (1.0,1.3): evm4811(kgd=kg)
evm4811(kgd=1.3,rpd=1.34); evm74930(); evm74930(Ihg=.2,Rhg=42.); evm2663()
