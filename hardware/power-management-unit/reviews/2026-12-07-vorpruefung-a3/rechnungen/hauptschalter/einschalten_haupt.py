#!/usr/bin/env python3
"""Einschalten des Hauptschalters U1/Q1-Q3 (HGATE-Stromquelle 39/55/75 uA, kein dV/dt-Kondensator) in die
Kapazitaet an SYS_BUS_P, dazu eFuse-Last waehrend der Gate-Rampe und Einschalten auf einen Kurzschluss.
Modell wie reviews/2026-11-16-rev-a2-gegenpruefung/werkzeuge/inrush_sim.py (Sourcefolger, I_D = K (U_GS-U_th)^2,
Crss(U) stueckweise, SOA PSMN1R0-100ASF Fig. 3 bei 25 C als Geraden), hier mit Konstantstrom-Gate und 3 FETs.
Vereinfachungen: keine Zuleitungsinduktivitaet, Q4-Q6 als ideal leitend (Bodydiode vernachlaessigt),
SOA-Vergleich konservativ: EIN FET traegt den ganzen Strom; 125 C ueber linearen Leistungsfaktor (175-125)/(175-25)=0,33.
Aufruf: python3 einschalten_haupt.py  -> ergebnisse/einschalten_haupt.json"""
import math, json, os
here=os.path.dirname(os.path.abspath(__file__))
def crss(vds,c50=123e-12):
    s=c50/107e-12; return s*(5e-9 if vds<8 else 5e-9*(8.0/vds)**2.1)
def soa_asf(vds,t):
    vds=max(vds,1.0)
    pts=[(1e-4,11000.0/vds),(1e-3,440*(10.0/vds)**2.1 if vds>10 else 1400*(3.0/vds)**0.96),(1e-2,1.7*(100.0/vds)**1.752),(1e-1,0.95*(100.0/vds)**1.477)]
    if t<=pts[0][0]: return pts[0][1]
    for (t0,i0),(t1,i1) in zip(pts,pts[1:]):
        if t<=t1:
            f=(math.log10(t)-math.log10(t0))/(math.log10(t1)-math.log10(t0)); return 10**(math.log10(i0)+f*(math.log10(i1)-math.log10(i0)))
    return pts[-1][1]
def run(Cload=0.3e-6,Ig0=55e-6,Iload=0.0,Vin=42.0,Vth=3.0,K1=14.8,c50=123e-12,n=3,Ciss=24e-9,Rshort=None,Rsrc=0.07,Iscp=120.3,t_resp=20e-6,dt=1e-7,tmax=0.08):
    Rb=10e6/n; Cgs=n*Ciss; K=K1*n; vgs=0.0; vo=0.0; t=0.0
    ipk=ppk=e=worst=0.0; wat=None; t_on=None; t_full=None; t_trip=None; t_vo=None
    while t<tmax:
        idsat=K*max(0.0,vgs-Vth)**2
        ig=(Ig0-vgs/Rb) if vgs<11.0 else 0.0
        if Rshort is not None:                     # Einschalten auf Kurzschluss: vo = I*Rshort
            i=min(idsat,Vin/(Rsrc+Rshort)); vds=Vin-i*(Rsrc+Rshort); dvo=0.0; vo=i*Rshort
            if t_trip is None and i>=Iscp: t_trip=t
            if t_trip is not None and t>=t_trip+t_resp: break
        else:
            il=Iload if vo>24.1 else 0.0
            vds=Vin-vo
            i=idsat if vds>1e-3 else min(idsat,il)
            dvo=(i-il)/Cload
            if vds<=1e-3 and dvo>0: dvo=0.0
        cgd=n*crss(max(vds,0.0),c50)
        vgs+=(ig-cgd*dvo)/(Cgs+cgd)*dt
        if Rshort is None: vo=min(Vin,max(0.0,vo+dvo*dt))
        t+=dt
        if i>0.01 and t_on is None: t_on=t
        if t_vo is None and vo>=Vin-0.05: t_vo=t
        p=i*vds; e+=p*dt; ipk=max(ipk,i); ppk=max(ppk,p)
        if t_on is not None and vds>1.0 and i>0.05:
            lim=soa_asf(vds,max(t-t_on,1e-4)); q=i/lim
            if q>worst: worst=q; wat=(round((t-t_on)*1e3,3),round(vds,1),round(i,2),round(lim,1))
        if vgs>=10.0 and t_full is None: t_full=t
        if Rshort is None and t_full is not None: break
    return dict(t_Schwelle_ms=round((t_on or 0)*1e3,2),t_Bus_voll_ms=None if t_vo is None else round(t_vo*1e3,2),t_UGS_10V_ms=None if t_full is None else round(t_full*1e3,1),
        I_spitze_A=round(ipk,2),P_spitze_W=round(ppk,1),E_FETs_J=round(e,4),SOA_Ausnutzung_25C_1FET=round(worst,3),SOA_Ausnutzung_125C_1FET=round(worst/0.33,3),bei_ms_V_A_Grenze=wat,
        t_Abschaltung_ms=None if t_trip is None else round(t_trip*1e3,2))
res={}
res['1_Ist_0u3F_ohne_Last']={f'Ig={int(ig*1e6)}uA':run(Ig0=ig) for ig in (39e-6,55e-6,75e-6)}
res['2_Ist_0u3F_eFuse_Last_ab_24V']={f'{il}A':run(Iload=il) for il in (2.5,5.0,10.0)}
res['2b_eFuse_Last_5A_unguenstig(Ig39uA,Ciss33n6,Vth4V)']=run(Iload=5.0,Ig0=39e-6,Ciss=33.6e-9,Vth=4.0)
res['3_Empfindlichkeit_Zusatzkapazitaet_direkt_am_SYS_BUS']={f'{int(c*1e6)}uF':run(Cload=c,Ig0=75e-6,c50=12e-12 if False else 123e-12) for c in (10e-6,100e-6,470e-6,1000e-6)}
res['3b_Zusatzkapazitaet_Crss50_min_12pF']={f'{int(c*1e6)}uF':run(Cload=c,Ig0=75e-6,c50=12e-12) for c in (100e-6,470e-6,1000e-6)}
res['4_Einschalten_auf_Kurzschluss_5mOhm']={k:run(Rshort=0.005,**kw) for k,kw in {
   'typ(55uA,K14.8,SCP120A)':dict(), 'langsam(39uA,Ciss33n6,SCP134A)':dict(Ig0=39e-6,Ciss=33.6e-9,Iscp=134.6), 'steil(75uA,K40,Ciss14n4,SCP102A)':dict(Ig0=75e-6,K1=40.0,Ciss=14.4e-9,Iscp=101.9)}.items()}
res['SOA_ASF_25C_bei_42V_A']={k:round(soa_asf(42,t),1) for k,t in (('100us',1e-4),('1ms',1e-3),('10ms',1e-2),('100ms',1e-1))}
json.dump(res,open(os.path.join(here,'ergebnisse','einschalten_haupt.json'),'w'),indent=1,ensure_ascii=False)
for k,v in res.items(): print(k); [print('   ',a,b) for a,b in v.items()] if isinstance(v,dict) and all(isinstance(x,dict) for x in v.values()) else print('   ',v)
