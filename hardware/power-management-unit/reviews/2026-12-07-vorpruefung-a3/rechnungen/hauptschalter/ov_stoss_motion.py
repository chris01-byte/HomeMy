#!/usr/bin/env python3
"""Loest das schnelle Abschalten des Motion-Gates (U2) unter Last den Ueberspannungseingang des Hauptschalters (U1 OV) aus?
Akku (Leerlaufspannung Voc, Rq, Zuleitungsinduktivitaet L) -> Knoten BATT_SENSED_P/SYS_BUS_P (0,4 uF: C1,C8,C21,C26)
-> TVS D1+D2 (PTVS1-043C-H, U_BR 48..53 V, r_d aus 56 V typ. bei 1 kA) ; Laststrom I0 faellt in t_aus auf I_rest.
OV-Pin: R27 732k / R28 10k / C7; Schwelle 0,585/0,60/0,63 V; Entprellung OV->HGATE typ 4 us, max 7 us (SNOSDF6 Tab. 6.6).
Vereinfachungen: konzentriertes L, kein Skin-/ESR-Daempfen, TVS stueckweise linear, D1/D2 ideal angebunden (A3-30).
Aufruf: python3 ov_stoss_motion.py -> ergebnisse/ov_stoss_motion.json"""
import json, os
here=os.path.dirname(os.path.abspath(__file__))
def sim(I0,Voc=42.0,L=2e-6,Rq=0.07,VBR=50.5,C=0.4e-6,C7=1e-9,vth=0.60,tdeg=4e-6,Irest=3.0,t_aus=1e-6,rd=5.5e-3/2,dt=5e-9,tmax=400e-6):
    k=10e3/742e3; tau=(732e3*10e3/742e3)*C7
    i=I0; v=Voc-Rq*I0; vp=v*k; t=0.0; above=0.0; trip=None; vmax=v; t_cl=0.0; t_hi=0.0
    while t<tmax:
        il=Irest+(I0-Irest)*max(0.0,1-t/t_aus)
        i+=(Voc-Rq*i-v)/L*dt
        v+=(i-il)/C*dt
        if v>VBR:                      # TVS leitet: algebraisch v = VBR + rd*(i-il)
            v=VBR+rd*max(i-il,0.0); t_cl+=dt
        vp+=(v*k-vp)/tau*dt
        if vp>=vth:
            above+=dt; t_hi+=dt
            if above>=tdeg and trip is None: trip=t
        else: above=0.0
        vmax=max(vmax,v); t+=dt
    return dict(ausgeloest=trip is not None,t_Ausloesung_us=None if trip is None else round(trip*1e6,1),U_max_V=round(vmax,1),t_TVS_leitet_us=round(t_cl*1e6,1),t_Pin_ueber_Schwelle_us=round(t_hi*1e6,1),Pin_Ende_V=round(vp,4))
def grenzstrom(**kw):
    lo,hi=1.0,200.0
    if not sim(hi,**kw)['ausgeloest']: return None
    for _ in range(12):
        m=(lo+hi)/2
        if sim(m,**kw)['ausgeloest']: hi=m
        else: lo=m
    return round(hi,0)
res={'Einzelfaelle_C7_1nF':{},'Grenzstrom_C7_1nF_A':{},'Grenzstrom_unguenstig_A':{},'mit_C7_100nF':{}}
for Voc,I0,L in ((42,60,2e-6),(42,100,2e-6),(42,45,2e-6),(40,60,2e-6),(38,60,2e-6),(36,100,2e-6),(42,45,4e-6),(42,30,4e-6)):
    res['Einzelfaelle_C7_1nF'][f'Voc{Voc}V_I{I0}A_L{L*1e6:g}uH']=sim(I0,Voc=Voc,L=L)
for Voc in (42,41,40,39,38,36):
    for L in (1e-6,2e-6,4e-6):
        res['Grenzstrom_C7_1nF_A'][f'Voc{Voc}V_L{L*1e6:g}uH']=dict(typ=grenzstrom(Voc=Voc,L=L),
           TVS48V=grenzstrom(Voc=Voc,L=L,VBR=48.0),TVS53V=grenzstrom(Voc=Voc,L=L,VBR=53.0))
        res['Grenzstrom_unguenstig_A'][f'Voc{Voc}V_L{L*1e6:g}uH']=grenzstrom(Voc=Voc,L=L,VBR=53.0,vth=0.585,tdeg=2e-6)
for Voc,I0,L in ((42,115,4e-6),(42,100,2e-6),(42,60,2e-6)):
    res['mit_C7_100nF'][f'Voc{Voc}V_I{I0}A_L{L*1e6:g}uH']=sim(I0,Voc=Voc,L=L,C7=100e-9,VBR=53.0,vth=0.585,tdeg=2e-6,tmax=600e-6)
res['tau_OV_us']=dict(C7_1nF=round(732e3*10e3/742e3*1e-9*1e6,2),C7_100nF=round(732e3*10e3/742e3*100e-9*1e6,1))
res['OV_Reaktion_mit_C7_100nF_ms']={f'{a}->{b}V':round(732e3*10e3/742e3*100e-9*__import__("math").log((b-a)/(b-44.52))*1e3,2) for a,b in ((42,46),(42,50),(42,60))}
json.dump(res,open(os.path.join(here,'ergebnisse','ov_stoss_motion.json'),'w'),indent=1,ensure_ascii=False)
for k,v in res.items():
    print(k)
    if isinstance(v,dict):
        for a,b in v.items(): print('   ',a,b)
