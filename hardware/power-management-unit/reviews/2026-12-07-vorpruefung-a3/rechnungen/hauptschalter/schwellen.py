#!/usr/bin/env python3
"""Nachrechnung aller Schwellen/Zeiten von U1 (LM74930-Q1, SNOSDF6 Tab. 6.5/6.6) fuer den Zielzustand A3.
Aufruf: python3 schwellen.py   -> ergebnisse/schwellen.json"""
import json, math, os, itertools
here=os.path.dirname(os.path.abspath(__file__)); res={}
tol=0.001+25e-6*100            # 0,1 % + 25 ppm/K ueber 100 K (wie POWER_STAGE.md)
par=lambda a,b:a*b/(a+b)
def teiler(vth,Rt,Rb,ileak=0.0,IR=None):
    Rb=Rb if IR is None else par(Rb,IR); return (vth/par(Rt,Rb)+ileak)*Rt
def ecken(vths,Rt,Rb,IR=None,leak=(-200e-9,200e-9)):
    v=[teiler(vt,Rt*(1+a*tol),Rb*(1-a*tol),l,IR) for vt in vths for a in (-1,1) for l in leak]
    return round(min(v),2),round(max(v),2)
R25,R26,R27,R28=523e3,10.1e3,732e3,10e3
res['UVLO_fallend_V']=dict(nom=round(teiler(0.55,R25,R26),2),grenzen=ecken((0.533,0.573),R25,R26))
res['UVLO_steigend_V']=dict(nom=round(teiler(0.60,R25,R26),2),grenzen=ecken((0.585,0.63),R25,R26))
res['OV_steigend_V']=dict(nom=round(teiler(0.60,R27,R28),2),grenzen=ecken((0.585,0.63),R27,R28))
res['OV_fallend_V']=dict(nom=round(teiler(0.55,R27,R28),2),grenzen=ecken((0.533,0.573),R27,R28))
res['OV_Pin_bei_42V_V']=round(42*R28/(R27+R28),4)
res['UVLO_mit_Isolationswiderstand_C6']={f'{ir/1e6:g}MOhm':dict(fallend_nom=round(teiler(0.55,R25,R26,IR=ir),2),fallend_max=ecken((0.533,0.573),R25,R26,ir)[1],steigend_nom=round(teiler(0.60,R25,R26,IR=ir),2),steigend_max=ecken((0.585,0.63),R25,R26,ir)[1]) for ir in (2.13e6,1e6,0.5e6,0.2e6)}
# Ueberstrom: RILIM = 12*RSET/(ILIM*RSNS) (Gl. 3). Modell: Vsns_trip = Vth*10*RSET/RILIM*(90/G) - Vos
RSET,RILIM,RS=49.9,14.7e3+301,0.5e-3
res['OC_nom_TI_Gl3_A']=round(12*RSET/(RILIM*RS),2)
def oc(vth,G,vos,a=0,b=0,c=0): return (vth*10*RSET*(1+a*tol)/(RILIM*(1+b*tol))*(90/G)-vos)/(RS*(1+c*0.015))
res['OC_typ_mit_1V22_A']=round(oc(1.22,90,0),2)
res['OC_min_A']=round(oc(1.08,97,2.1e-3,-1,1,1),1); res['OC_max_A']=round(oc(1.32,82,-2.1e-3,1,-1,-1),1)
d=[(1.08/1.22-1),(90/97-1),-2.1e-3/(oc(1.22,90,0)*RS)]; u=[(1.32/1.22-1),(90/82-1),2.1e-3/(oc(1.22,90,0)*RS)]
res['OC_quadratisch_A']=[round(oc(1.22,90,0)*(1-math.sqrt(sum(x*x for x in d))),1),round(oc(1.22,90,0)*(1+math.sqrt(sum(x*x for x in u))),1)]
res['OC_Messspannung_mV']=round(oc(1.22,90,0)*RS*1e3,1)
res['OC_alt_18k4_A']=round(12*RSET/(18.4e3*RS),2)
# Kurzschluss Gl. 6
R23=3.65e3
scp=lambda v,i,a=0,c=0:(v+i*R23*(1+a*tol))/(RS*(1+c*0.02))
res['SCP_A']=dict(nom=round(scp(20e-3,11e-6),1),min=round(scp(17.4e-3,9.5e-6,-1,1),1),max=round(scp(22e-3,12e-6,1,-1),1))
res['Abstand_OCmax_zu_SCPmin_A']=round(res['SCP_A']['min']-res['OC_max_A'],1)
# Zeitglied C3||R24
def tmr(vth,i,C=33e-6,R=100e3,leak=0): 
    x=1-vth/(R*(i-leak)); return None if x<=0 else -R*C*math.log(x)
res['TMR_TI_Gl4_s']=round(1.2*33e-6/82.3e-6,3)
for nm,(lo,ty,hi) in dict(FLT=(1.04,1.1,1.2),Gate_aus=(1.1,1.2,1.4)).items():
    res[f'TMR_{nm}_s']=dict(nom=round(tmr(ty,85e-6),3),min=round(tmr(lo,97e-6,33e-6*0.88),3),max=round(tmr(hi,65e-6,33e-6*1.12,100e3*(1+tol),1e-6),3))
res['TMR_Klemmspannung_Retry_V']=[round(1.94e-6*1e5,3),round(3.5e-6*1e5,3)]
# Rueckstrom, Gate, Ladungspumpe
res['Rueckstrom_bis_Ansprechen_A']={k:[round(v/r,0) for v in (5e-3,10.5e-3,16e-3)] for k,r in dict(typ25=0.78e-3/3,max25=0.99e-3/3,max100=1.6e-3/3).items()}
res['Vorwaertsregelung_10mV5_bis_A']=round(10.5e-3/(0.99e-3/3),1)
res['Gate']=dict(HGATE_min_V=10.0,DGATE_min_V=9.2,Last_10M_uA=round(11/(10e6/3)*1e6,1),HGATE_Quelle_uA=[39,55,75],
  t_voll_3xQG_ms={k:round(3*q/i*1e3,1) for k,(q,i) in dict(typ=(359e-9,55e-6),max=(539e-9,39e-6-3.3e-6)).items()},
  t_aus_3xQGmax_us=round(3*539e-9/0.128*1e6,1))
Ciss=(14.41e-9,24.017e-9,33.624e-9)
res['Ladungspumpe']=dict(C2_uF=1.0,TI_Empfehlung_10xCiss_uF=[round(10*6*c*1e6,2) for c in Ciss],
  Einbruch_CAP_bei_DGATE_ein_V=[round(3*q/0.8e-6,2) for q in (359e-9,539e-9)],t_Freigabe_ms=[round(175e-6*1e3+1e-6*6.6/i*1e3,2) for i in (2.7e-3,1.3e-3)],
  t_Freigabe_max_UVLO7V9_ms=round(0.175+1e-6*7.9/1.3e-3*1e3,2))
# R259 (A3-02) Pegel MAIN_FAULT_GPIO_N
res['R259_330k_Pegel_V']={k:round(v*330e3*(1-0.01)/(47e3*1.01+5+330e3*0.99),3) for k,v in dict(AON_min=3.193,AON_nom=3.343).items()}
res['ESP32_VIH_V']=dict(bei_3V3=round(0.75*3.3,3),bei_3V4=round(0.75*3.4,3))
json.dump(res,open(os.path.join(here,'ergebnisse','schwellen.json'),'w'),indent=1,ensure_ascii=False)
for k,v in res.items(): print(k,':',v)
