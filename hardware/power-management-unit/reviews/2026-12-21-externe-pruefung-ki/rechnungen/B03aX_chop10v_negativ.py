#!/usr/bin/env python3
"""B03aX: Folge des Falls B03A-02 fuer CHOP_10V. D64 (Anode CHOP_10V, Kathode MOTION_BUS_P) zieht CHOP_10V dem negativen Bus nach; danach uebernehmen die
Substratdioden von U31 (REF5025, VIN -0,3 V), U32 (LM339B, VCC -0,3 V), U33 (UCC27511, VDD -0,3 V) und D416 (BAT54S, zwei Dioden in Reihe CHOP_GND -> CHOP_10V) den Strom von D64.
Eigene Zustandsgleichungen (scipy, BDF), nicht das ngspice-Netz des Erstpruefers.
Quellen: TPS7A4001 SBVS162B S. 4 (IN/EN gegen GND -0,3 V; OUT gegen IN +0,3 V; FB gegen IN +0,3 V); TPS4811-Q1 SLUSEE5E S. 9-10 (Kurzschluss 4 typ/5 max us);
KYC E1001A S. 2 (470 uF +-20 %, ESR 25 mOhm max bei 20 C); SMCJ43A Littelfuse 10/29/20 S. 1 (VF <= 3,5 V bei 100 A) und S. 4 Fig. 8 (typische Kurve: 10 A 0,9 V; 30 A 1,9 V; 100 A rund 5 V);
IPT015N10N5 S. 4 (VSD 0,85 typ/1,2 max bei 100 A); MBR10100 S. 1-2 mit Fig. 3 (dynamisch 12 mOhm bei 125 C, 25 mOhm bei 25 C); BAT46W 86406 S. 2 (0,45 V bei 10 mA, 1,0 V bei 250 mA max, IFSM 0,75 A).
Annahmen: Akku 42 V, 40 mOhm, 1,0 uH; Armkabel + Kurzschluss Ls/Rs; Systembus 8 uF; CHOP_10V 10 uF; U30-Substratdiode 0,7 V + 1,5 Ohm (nicht im Datenblatt)."""
import numpy as np
from scipy.integrate import solve_ivp
def i60(v,art):       # v = Durchlassspannung D60
    if v<=0.6: return 0.0
    if art=='kurve': return float(np.interp(v,[0.6,0.8,0.9,1.2,1.9,3.0,5.0,8.0],[0,3,10,20,30,50,100,180]))
    return (v-0.75)/0.0275 if v>0.75 else 0.0      # 3,5 V bei 100 A
def i63(v,art):       # Koerperdiode Q40 + D63 in Reihe; D63 nach MBR10100 Fig. 3: 125 C 0,55 V/10 A, 0,67 V/20 A (12 mOhm); 25 C 0,70 V/10 A, 0,95 V/20 A (25 mOhm)
    v0,r=(1.20,14e-3) if art=='kurve' else (1.30,27e-3)
    return (v-v0)/r if v>v0 else 0.0
def i64(v):           # BAT46WS, v = v10 - vbus
    return 0.0 if v<0.35 else (v-0.45)/2.2 if v>0.47 else 0.01*(v-0.35)/0.12
def kl(v):       # Klemmstrom in CHOP_10V hinein, wenn negativ
    sub=(-v-0.7)/0.3 if v<-0.7 else 0.0
    d416=(-v-0.7)/2.0 if v<-0.7 else 0.0
    return sub+d416
def lauf(Ls,Rs,art,C=940e-6,ESR=12.5e-3,andere=None,Rsub=1.5,Rb=0.04,Lb=1e-6,Isc=100.,tsc=4.5e-6,schutz=False,T=700e-6):
    st={'toff':None,'t0':None}
    Cbus=1e-6; Lesl=8e-9; Lg=40e-9; Rg=2.4e-3
    def f(t,y):
        iL,vs,ig,ib,vb,vbus,ik,v10,io,vo=y
        on = st['toff'] is None or t<st['toff']
        vd2=0.0
        if vs>51: vd2=(vs-51)/6e-3
        if vs<-0.4: vd2=(vs+0.4)/20e-3
        diL=(42-iL*(Rb+2e-3)-vs)/Lb
        dig=(vs-ig*Rg-vbus)/Lg if on else -ig/50e-9
        dvs=(iL-ig-vd2)/8e-6
        n=-vbus; isub=(n-0.7)/Rsub if n>0.7 else 0.0
        i4=i64(v10-vbus)
        dvbus=(ig+ib-ik+i60(n,art)+i63(n,art)+i4+isub+io)/Cbus
        dib=(vb-ib*ESR-vbus)/Lesl; dvb=-ib/C
        dik=(vbus-ik*Rs)/Ls
        dv10=(-(i4+(0.005 if v10>1 else 0))+kl(v10))/10e-6
        if andere: dio=(vo-io*andere[2]-vbus)/andere[1]; dvo=-io/andere[0]
        else: dio=0;dvo=0
        return [diL,dvs,dig,dib,dvb,dvbus,dik,dv10,dio,dvo]
    y=np.array([0,42,0,0,42,42,0,10,0,42.0]); t=0; ts=[0]; ys=[y]
    # in Abschnitten integrieren, Ausloesung von U2 dazwischen erkennen
    while t<T:
        te=min(T,t+(0.5e-6 if st['toff'] is None or t<st['toff']+1e-6 else 10e-6))
        s=solve_ivp(f,(t,te),y,method='BDF',rtol=1e-6,atol=1e-6,max_step=(te-t)/5)
        ts+=list(s.t[1:]); ys+=list(s.y.T[1:]); y=s.y[:,-1]; t=te
        if st['t0'] is None and y[2]>Isc: st['t0']=t; st['toff']=t+tsc+0.7e-6
    t=np.array(ts); Y=np.array(ys); vbus=Y[:,5]; v10=Y[:,7]; d=np.diff(t,append=t[-1])
    ik=np.array([kl(v) for v in v10]); i4=np.array([i64(a-b_) for a,b_ in zip(v10,vbus)])
    return dict(vbus=vbus.min(),v10=v10.min(),t10=(d*(v10<-0.3)).sum()*1e6,ikl=ik.max(),q=(ik*d).sum()*1e6,i64=i4.max(),t64=(d*(i4>0.75)).sum()*1e6,i2t64=(i4**2*d).sum())
if __name__=='__main__':
    print('Ls uH | Rs mOhm | Bus min V | CHOP_10V min V | Zeit CHOP_10V < -0,3 V us | Strom in U31/U32/U33/D416 zusammen max A | Ladung uC | I(D64) max A | Zeit I(D64) > 0,75 A us')
    for Ls in (0.5e-6,1.0e-6,1.5e-6,3e-6):
        for Rs in (10e-3,20e-3,30e-3):
            r=lauf(Ls,Rs,'kurve'); print(f"{Ls*1e6:4.1f} | {Rs*1e3:3.0f} | {r['vbus']:5.2f} | {r['v10']:5.2f} | {r['t10']:4.0f} | {r['ikl']:4.1f} | {r['q']:4.0f} | {r['i64']:4.1f} | {r['t64']:4.0f}",flush=True)
    r=lauf(1.5e-6,10e-3,'kurve',andere=(3500e-6,1e-6,15e-3)); print(f"mit 3500 uF der uebrigen Antriebe (1,5 uH, 10 mOhm): Bus {r['vbus']:.2f} V, CHOP_10V {r['v10']:.2f} V fuer {r['t10']:.0f} us, Klemmstrom {r['ikl']:.1f} A")
