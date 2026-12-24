#!/usr/bin/env python3
"""B05X: eigenes elektrothermisches Modell "Einschalten auf Fehlerwiderstand" fuer das Motion-Gate.
Netzliste: R34 180k (PU->Gate), C400 47 nF + R400 1k nach BATT_N, Q7||Q8 (Drain Eingang), Q9||Q10 (Drain Ausgang), RSH2 0,5 mOhm,
R32 2k74 (SCP), R31 39k7 (OCP), R33 100k / C10 10 uF (TMR).
Quellen: SLUSEE5E S. 8-10, 20; PSMN1R4-100ASE 20.10.2025 S. 3-8 (Kurven digitalisiert, B05X_daten.py).
Unterschiede zum ersten Pruefer: Zth als exakte Faltung der abgelesenen Zth-Kurve (nicht Foster), Gatekapazitaet aus der Ladungskurve Fig. 13
und QG(ID=0), Rs-Kopplung (Quellknoten steigt mit I*R), Zth typisch (0,123/0,16) getrennt von maximal."""
import sys, itertools
sys.path.insert(0,'A/rechnungen')
import numpy as np
import B05X_daten as D
C400,R34,RSH=47e-9,180e3,0.5e-3
def lauf(R_f=0.005,R_q=0.060,Vq=42.,dVth=0.3,Tmb=65.,VB=12.0,kC=1.0,Isc=100.,Ioc=61.2,tocp=0.144,kZ=1.0,C4=C400,R3=R34,
         C_last=0.0,I_last=0.0,dt=2e-5,tmax=0.25,abbruch=None,alle_in_einem=False):
    """abbruch=(I_schwelle, V_bus_max, t_reaktion)"""
    n=int(tmax/dt); t=np.arange(n)*dt
    # Zth-Faltung: Sprungantwort -> Zuwachs je Zeitschritt
    zs=D.zth(np.maximum(np.arange(1,n+1)*dt,1e-6))*kZ
    # Ersatz durch Prony-Fit (nichtnegativ) nur zur schnellen Auswertung; Fehler wird geprueft
    tau=np.logspace(-5.5,-0.7,18)
    M=1-np.exp(-np.outer(np.r_[np.logspace(-5,0,120)],1/tau))
    from scipy.optimize import nnls
    r,_=nnls(M,D.zth(np.logspace(-5,0,120))*kZ)
    e=np.exp(-dt/tau)
    x=np.zeros((2,len(tau)))
    Cq=17.8e-9*kC; Cr=21.8e-9*kC     # Q7/Q8: 81 nC / 4,54 V;  Q9/Q10: 218 nC / 10 V (QG bei VDS=0)
    CG=2*Cq+2*Cr
    vg=0.;vs=0.;vbus=0.
    P=np.zeros((n,2)); I=np.zeros(n); Tj=np.zeros((n,2)); VDS=np.zeros(n); VBUS=np.zeros(n)
    ioc_t=0.; aus=None; trig=None; q=0.
    for k in range(n):
        T=Tmb+x.sum(1)
        Tj[k]=T
        # Quellknoten so bestimmen, dass I_FET(VGS)=I_Last(VS)
        def ifet(vgs):
            i=[0,0]
            for j,off in enumerate((0.,dVth)):
                v=vgs-off
                a=np.interp(v,D.V25,D.I25); b=np.interp(v,D.V175,D.I175)
                i[j]=max(0.,a+(b-a)*(min(T[j],250)-25)/150)
            if alle_in_einem: i[1]=0.
            return i
        # Verbraucher: R_f gegen Masse, dazu C_last (Bus) und Konstantstrom
        lo,hi=-0.5,Vq
        def bil(v):
            ii=sum(ifet(vg-v)); vd=Vq-ii*(R_q+RSH); vds=max(vd-v,0.0)
            # ohmsche Grenze
            if ii>0: ii=min(ii, max(Vq-v,0)/(R_q+RSH+0.6e-3))
            vb=v-0.35*min(ii/0.5,1.0)   # Q9/Q10 leiten mit gleicher VGS: 0,25-0,4 V ueber Kanal und Diode
            il=vb/R_f+I_last*min(max(vb-5,0)/2,1)
            if C_last>0: il+=C_last*(vb-vbus)/dt
            return ii-il,ii,vb,vd
        for _ in range(45):
            m=.5*(lo+hi); f=bil(m)[0]
            if f>0: lo=m
            else: hi=m
        vsn=.5*(lo+hi); _,ii,vb,vd=bil(vsn)
        i2=ifet(vg-vsn); s=sum(i2) or 1.
        i2=np.array(i2)*ii/s
        vds=max(vd-vsn,0)
        P[k]=i2*vds; I[k]=ii; VDS[k]=vds; VBUS[k]=vb
        x=x*e+np.outer(P[k],r*(1-e))
        # Gate
        ipu=(vsn+VB-q/5.6e-6-vg)/R3
        dvs=vsn-vs
        dvg=(ipu*dt+CG*dvs)/(C4+CG)
        q+=ipu*dt-100e-6*dt; q=max(q,0)
        vg+=dvg; vs=vsn; vbus=vb
        # Schutz
        if aus is None and ii>Isc: aus=('Kurzschluss',t[k])
        ioc_t=ioc_t+dt if ii>Ioc else 0.
        if aus is None and ioc_t>tocp: aus=('Ueberstrom',t[k])
        if abbruch and trig is None and ii>abbruch[0] and vb<abbruch[1]: trig=t[k]
        if abbruch and aus is None and trig is not None and t[k]-trig>=abbruch[2]: aus=('Firmware',t[k])
        if aus: break
    K=k+1
    P,I,Tj,VDS,VBUS,t=P[:K],I[:K],Tj[:K],VDS[:K],VBUS[:K],t[:K]
    E=P.sum(0)*dt
    j=int(np.argmax(E)); pk=P[:,j].max(); kp=int(P[:,j].argmax()); vpk=VDS[kp]; tp=E[j]/pk if pk>0 else 0
    ui={T:pk/vpk/D.soa(vpk,max(tp,1e-5),T) for T in (25,125)} if pk>0 else {25:0,125:0}
    uT=pk/vpk/D.soa(vpk,max(tp,1e-5),Tmb) if pk>0 else 0
    tb=t[np.argmax(I>2)] if (I>2).any() else np.nan
    return dict(E=E,Ppk=pk,Vpk=vpk,tp=tp,u25=ui[25],u125=ui[125],uT=uT,Tj=Tj.max(),aus=aus,Imax=I.max(),t_leit=t[-1]-tb,t_beg=tb,t=t,I=I,P=P,TJ=Tj,VBUS=VBUS)
def zeile(n,r):
    print('  %-66s I %5.1f A  E %5.2f/%5.2f J  Ppk %5.0f W@%4.1f V  tp %5.2f ms  ab 2 A %5.1f ms  SOA25 %.2f SOA(Tmb) %.2f SOA125 %.2f  Tj %4.0f  %s'%(
        n,r['Imax'],r['E'][0],r['E'][1],r['Ppk'],r['Vpk'],r['tp']*1e3,r['t_leit']*1e3,r['u25'],r['uT'],r['u125'],r['Tj'],('%s %.1f ms'%(r['aus'][0],r['aus'][1]*1e3)) if r['aus'] else 'kein Aus'))
if __name__=='__main__':
    print('A. Klemmenkurzschluss 5 mOhm, Quelle 42 V/60 mOhm')
    for n,kw in [
      ('gleiche FETs, Tmb 25, Zth typisch',dict(dVth=0,Tmb=25,kZ=0.123/0.16)),
      ('gleiche FETs, Tmb 25, Zth max',dict(dVth=0,Tmb=25)),
      ('gleiche FETs, Tmb 40, Zth max',dict(dVth=0,Tmb=40)),
      ('dVth 0,3 V, Tmb 25, Zth typisch',dict(dVth=.3,Tmb=25,kZ=0.123/0.16)),
      ('dVth 0,3 V, Tmb 25, Zth max',dict(dVth=.3,Tmb=25)),
      ('dVth 0,3 V, Tmb 65, Zth typisch',dict(dVth=.3,Tmb=65,kZ=0.123/0.16)),
      ('dVth 0,3 V, Tmb 65, Zth max',dict(dVth=.3,Tmb=65)),
      ('dVth 0,3 V, Tmb 100 (Wiedereinschalten warm), Zth max',dict(dVth=.3,Tmb=100)),
      ('dVth 0,6 V, Tmb 65, Zth max',dict(dVth=.6,Tmb=65)),
      ('guenstigst: gleich, 86,6 A, VB 13 V, C min, Tmb 25, Zth typ',dict(dVth=0,Tmb=25,Isc=86.6,VB=13,kC=.6,kZ=0.123/0.16)),
      ('unguenstig: 0,6 V, 115 A, VB 11 V, C max, Tmb 65, Zth max',dict(dVth=.6,Tmb=65,Isc=115,VB=11,kC=1.4)),
      ('Akku 33 V, dVth 0,3 V, Tmb 65',dict(dVth=.3,Tmb=65,Vq=33)),
      ('Quelle 40 mOhm, dVth 0,3 V, Tmb 65',dict(dVth=.3,Tmb=65,R_q=.04)),
      ('Quelle 100 mOhm, dVth 0,3 V, Tmb 65',dict(dVth=.3,Tmb=65,R_q=.1)),
      ]: zeile(n,lauf(**kw))
    print('B. Fehlerwiderstand (Leitungsende), dVth 0,3 V, Tmb 65, Zth max, ohne Buskapazitaet')
    for R in (.02,.05,.1,.2,.3,.4,.5,.7,1.0,1.5):
        zeile('R_f = %.2f Ohm'%R,lauf(R_f=R,tmax=.3))
    print('C. wie B mit 4,33 mF am Bus')
    for R in (.05,.1,.2,.3,.5,.7):
        zeile('R_f = %.2f Ohm, 4,33 mF'%R,lauf(R_f=R,C_last=4.33e-3,tmax=.3))
