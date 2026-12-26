#!/usr/bin/env python3
"""B03aX: Gegenrechnung zu B03A-02. Kurzschluss im Armkabel (J3 gegen J4), Spannung an U30 (TPS7A4001) IN/EN und OUT gegen IN.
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
        dv10=-(i4+0.005)/10e-6 if v10>-0.3 else 0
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
    t=np.array(ts); Y=np.array(ys); vbus=Y[:,5]; ov=Y[:,7]-vbus; d=np.diff(t,append=t[-1])
    i4=np.array([i64(v) for v in ov]); isub=np.array([(-v-0.7)/Rsub if v<-0.7 else 0 for v in vbus])
    return dict(toff=st['toff']*1e6 if st['toff'] else float('nan'),vmin=vbus.min(),tneg=(d*(vbus<-0.3)).sum()*1e6,ov=ov.max(),tov=(d*(ov>0.3)).sum()*1e6,i64=i4.max(),i2t=(i4**2*d).sum(),isub=isub.max(),i2ts=(isub**2*d).sum(),q=(isub*d).sum()*1e6,ik=Y[:,6].max())
if __name__=='__main__':
    print('Spalte D60: kurve = typische Kurve Fig. 8 und D63 bei 125 C; 3,5V = Datenblattgrenze D60 (3,5 V bei 100 A) und D63 bei 25 C')
    print('Ls uH | Rs mOhm | D60 | Elkos/ESR | uebrige Antriebe | U2 aus us | Ik A | U30.IN min V | Zeit < -0,3 V us | OUT-IN max V | Zeit > 0,3 V us | I D64 A | I Substrat A | I2t Substrat A2s')
    faelle=[]
    for Ls in (0.5e-6,1.0e-6,1.5e-6,3e-6):
        for Rs in (10e-3,20e-3,30e-3):
            faelle.append((Ls,Rs,'kurve',940e-6,12.5e-3,None))
    faelle+=[(0.5e-6,10e-3,'3,5V',940e-6,12.5e-3,None),(1.0e-6,10e-3,'3,5V',940e-6,12.5e-3,None),(1.0e-6,20e-3,'3,5V',940e-6,12.5e-3,None),(1.5e-6,10e-3,'3,5V',940e-6,12.5e-3,None),(1.5e-6,20e-3,'3,5V',940e-6,12.5e-3,None),(1.0e-6,20e-3,'kurve',752e-6,12.5e-3,None),(1.0e-6,20e-3,'kurve',1128e-6,8e-3,None),
             (1.0e-6,20e-3,'kurve',940e-6,12.5e-3,(2000e-6,1.5e-6,25e-3)),(1.5e-6,10e-3,'kurve',940e-6,12.5e-3,(3500e-6,1e-6,15e-3)),(1.0e-6,50e-3,'kurve',940e-6,12.5e-3,None)]
    for Ls,Rs,a,C,E,an in faelle:
        r=lauf(Ls,Rs,a,C,E,an)
        print(f"{Ls*1e6:4.1f} | {Rs*1e3:3.0f} | {a:5s} | {C*1e6:5.0f}uF/{E*1e3:.1f}m | {'%.0f uF' % (an[0]*1e6) if an else 'ohne':8s} | {r['toff']:5.1f} | {r['ik']:5.0f} | {r['vmin']:5.2f} | {r['tneg']:4.0f} | {r['ov']:4.1f} | {r['tov']:4.0f} | {r['i64']:4.1f} | {r['isub']:4.1f} | {r['i2ts']:.1e}",flush=True)
    import math
    for L in (0.3e-6,0.5e-6,1e-6,1.5e-6,3e-6): print(f"Grenze aperiodisch bei L={L*1e6:.1f} uH: Gesamtwiderstand {2*math.sqrt(L/940e-6)*1e3:.0f} mOhm (ESR 12,5 mOhm + Kabel + Fehlerstelle)")
