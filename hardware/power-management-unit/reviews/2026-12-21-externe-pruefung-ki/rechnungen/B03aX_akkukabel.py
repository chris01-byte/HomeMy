#!/usr/bin/env python3
"""B03aX: Gegenrechnung zu B03A-01. Kurzschluss der Akkuzuleitung (J1 gegen J2) bei leitendem Hauptschalter.
Eigene Zustandsgleichungen (kein Skript des Erstpruefers). Groessen und Quellen:
 - SYS_BUS_P: C408-C410 je 4,7 uF X7S 100 V 1210; bei 42 V rund 2,4..3,3 uF je Stueck (TDK-Kennlinie, nutzer/tdk_C3225X7S2A475K200AB_dcbias) -> 7..10 uF;
   dahinter ueber Q7-Q10 C312/C313 940 uF, ESR 12,5 mOhm (KYC E1001A S. 2, je 25 mOhm max.).
 - U1 LM74930 (SNOSDF6 S. 8): Rueckstromschwelle V(A)-V(C) -5/-10,5/-16 mV; tDGATE_OFF 0,5 typ / 0,95 max us (bei 10 nF).
 - Q4-Q6 PSMN1R0-100ASF: RDSon 0,78 typ / 0,99 max mOhm (25 C), 1,6 max (100 C); Ciss 14,4/24/33,6 nF; RG 0,6/1,28/2,6 Ohm; Vth 2/3/4 V; R4-R6 10 Ohm.
 - D1 PTVS1-043C-H (Rev. 06/25, 10/26 gleich): VBR 48..53 V bei 10 mA, 25 C; 0,1 %/K; VC typ 56 V bei 1 kA -> Rdyn rund 5 mOhm.
 - C1 100 nF X7R (rund 60 nF bei 42 V) an BATT_SENSED_P.
Grenzwerte: U1 VS, CS+, CS-, ISCP -1 V; C gegen A 85 V; U11 IN+/IN-/VBUS -0,3 V, 5 mA je Pin."""
import math
def lauf(Ls, Rk, vrev, Ron3, tdly, Ciss, Rg, Vth, VBR, motion, Lpcb=0.03e-6, Csys=8e-6, I0=-10.0, sub=None, dext=False, dt=1e-9, T=60e-6):
    # i>0: Strom aus der Platine in den Kurzschluss (Rueckwaertsstrom); Start: -I0 Vorwaertsstrom
    L=Ls+Lpcb; i=I0; vs=42.0; vb=42.0; vin=42.0; aus=False; tdet=None; t=0; toff=None
    Rdyn=(56-50.5)/990
    ig=0; vmin=99; imax=-99; cmax=0; tneg=0; q1=0; e1=0; isubm=0; qsub=0; ivorhandausen=0
    tg=(10+Rg)*Ciss*math.log(11.5/Vth)      # Gate bis Schwelle
    lad=0.0
    while t<T:
        # Erkennung: Spannung ueber Q4-Q6 = i*Ron3 (rueckwaerts)
        if not aus:
            if i*Ron3>vrev:
                if tdet is None: tdet=t
            if tdet is not None and t-tdet>=tdly+tg: aus=True; toff=t; ivorhandausen=i
        if not aus:
            # Schalter leitend: C1 vernachlaessigbar, vin = vs - i*(Ron3 + 0.33m*? + RSH1)
            vin=vs-i*(Ron3+0.33e-3+0.5e-3)
            di=(vin-i*Rk)/L
            isys=i
            im=((vb-vs)/(12.5e-3+3e-3)) if motion else 0.0
            vs+=(im-isys)/Csys*dt; vb-=im/940e-6*dt
            i+=di*dt
        else:
            # Knoten vin: C1 60 nF, D1, evtl. Substratdiode U1, evtl. Zusatzdiode; voll implizit (Newton) je Schritt, damit die steile Klemmung nicht ueberschwingt
            z=[(VBR,Rdyn)]+([(0.7,sub)] if sub else [])+([(0.45,3e-3)] if dext else [])
            x=vin
            for _ in range(30):
                F=(x-vin)*60e-9/dt+i-sum((-v0-x)/r for v0,r in z if x<-v0); G=60e-9/dt+sum(1/r for v0,r in z if x<-v0)
                xn=x-F/G
                if abs(xn-x)<1e-9: x=xn; break
                x=xn
            vin=x
            idd=(-VBR-vin)/Rdyn if vin<-VBR else 0.0
            isu=(-0.7-vin)/sub if sub and vin<-0.7 else 0.0
            di=(vin-i*Rk)/L; i+=di*dt
            q1+=idd*dt; e1+=idd*abs(vin)*dt; isubm=max(isubm,isu); qsub+=isu*dt
            cmax=max(cmax,vs-(vin-0.8))     # MAIN_COMMON liegt eine Koerperdiode ueber BATT_SENSED_P (Q1-Q3 noch leitend: gleich)
            if vin<-1: tneg+=dt
            if t-toff>(40e-6 if (sub or dext) else 12e-6): break
        vmin=min(vmin,vin); imax=max(imax,i); t+=dt
    return dict(ioff=ivorhandausen,vmin=vmin,ca=vs-vmin,tneg=tneg*1e6,q1=q1*1e6,isub=isubm,qsub=qsub*1e6,toff=toff*1e6 if toff else None)
faelle={
 'guenstig':dict(vrev=5e-3,Ron3=1.6e-3/3,tdly=0.5e-6,Ciss=14.4e-9,Rg=0.6,Vth=4.0,VBR=48.0),
 'typisch' :dict(vrev=10.5e-3,Ron3=0.78e-3/3,tdly=0.5e-6,Ciss=24e-9,Rg=1.28,Vth=3.0,VBR=50.5),
 'unguenstig':dict(vrev=16e-3,Ron3=0.78e-3/3,tdly=0.95e-6,Ciss=33.6e-9,Rg=2.6,Vth=2.0,VBR=53*1.03)}
if __name__=='__main__':
    print('Ls uH | Fall | Motion | Rueckstrom beim Oeffnen A | V(BATT_SENSED_P) min V | V(C)-V(A) max V | Strom je U11-Pin ueber 10 Ohm A')
    for Ls in (0.1e-6,0.3e-6,0.5e-6,1e-6,2e-6):
        for n,p in faelle.items():
            for m in (True,False):
                r=lauf(Ls,10e-3,motion=m,**p)
                print(f"{Ls*1e6:4.1f} | {n:10s} | {'ein' if m else 'aus'} | {r['ioff']:5.0f} | {r['vmin']:6.1f} | {r['ca']:5.1f} | {(-r['vmin']-0.7)/10:4.1f}")
    print('\nMit angenommener Substratdiode an U1.VS (0,7 V + R): Strom, den der Baustein uebernehmen muesste, typischer Fall, 0,5 uH')
    for rs in (0.2,0.5,1.0,2.0):
        r=lauf(0.5e-6,10e-3,motion=True,sub=rs,**faelle['typisch']); print(f"  R {rs} Ohm: VS min {r['vmin']:.1f} V, I max {r['isub']:.0f} A, Ladung {r['qsub']:.0f} uC")
    print('\nMit Zusatzdiode 0,45 V + 3 mOhm von BATT_N nach BATT_FUSED_P')
    for Ls in (0.3e-6,0.5e-6,1e-6,2e-6):
        r=lauf(Ls,10e-3,motion=True,dext=True,**faelle['unguenstig']); print(f"  {Ls*1e6:.1f} uH: VS min {r['vmin']:.2f} V, V(C)-V(A) {r['ca']:.1f} V")
    print('\nVerlangte negative Klemmspannung nach TI SNOSDF6 Abschn. 8.4.2/8.4.3: hoechstens 85 V - 42 V = 43 V; D1 klemmt fruehestens bei',48,'V')
