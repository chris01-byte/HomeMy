#!/usr/bin/env python3
"""A3-04: C6 = 47 uF X5R an MAIN_UVLO (R25 523k / R26 10k1). Analytisch + Zeitschritt-Simulation.
Aufruf: python3 uvlo_c6.py   -> ergebnisse/uvlo_c6.json, ergebnisse/uvlo_c6_verlauf.csv"""
import math, json, os, csv
here=os.path.dirname(os.path.abspath(__file__))
R25,R26=523e3,10.1e3; par=lambda a,b:a*b/(a+b)
VR=dict(min=0.585,typ=0.60,max=0.63); VF=dict(min=0.533,typ=0.55,max=0.573)
# wirksame Kapazitaet: nom 47 uF; min = -20 % Toleranz, -15 % Temperatur (X5R), -10 % Alterung/Kleinsignal (Annahme); max = +20 %, +15 %
CAP=dict(min=47e-6*0.8*0.85*0.9,nom=47e-6,max=47e-6*1.2*1.15)
def mdl(C,IR=None):
    Rb=R26 if IR is None else par(R26,IR); return Rb/(R25+Rb), par(R25,Rb)*C
def t_sprung(V1,V2,vth,C=47e-6,IR=None):
    k,tau=mdl(C,IR); a,b=k*V1,k*V2
    if not (min(a,b)<vth<max(a,b)): return None
    return tau*math.log((a-b)/(vth-b))
r=lambda x:None if x is None else round(x,3)
res={'tau_s':{k:r(mdl(c)[1]) for k,c in CAP.items()},'C_wirksam_uF':{k:round(c*1e6,1) for k,c in CAP.items()}}
# A Akku anstecken: Zeit bis UVLO-Freigabe (steigende Schwelle)
res['A_Anstecken_Zeit_bis_Freigabe_s']={f'{V}V':dict(nom=r(t_sprung(0,V,VR['typ'])),min=r(t_sprung(0,V,VR['min'],CAP['min'])),max=r(t_sprung(0,V,VR['max'],CAP['max']))) for V in (42,38,36,34,33,32)}
# B Spannungssprung V1 -> V2: Zeit bis Abschaltung (fallende Schwelle)
B={}
for V1 in (42,36,33,31.5):
    for V2 in (28.5,28,27,25,20,10,0):
        B[f'{V1}->{V2}V']=dict(nom=r(t_sprung(V1,V2,VF['typ'])),schnellst=r(t_sprung(V1,V2,VF['max'],CAP['min'])),langsamst=r(t_sprung(V1,V2,VF['min'],CAP['max'])))
res['B_Sprung_Zeit_bis_UV_Abschaltung_s']=B
# C Lastsprung 45 A / 80 A an Quellwiderstand
Cc={}
for ocv in (36,34,33,32):
    for Rq in (0.06,0.10):
        for I in (45,80):
            V2=ocv-I*Rq; Cc[f'OCV{ocv}V_{int(Rq*1e3)}mOhm_{I}A(->{V2:.1f}V)']=dict(nom=r(t_sprung(ocv,V2,VF['typ'])),schnellst=r(t_sprung(ocv,V2,VF['max'],CAP['min'])))
res['C_Lastsprung_Zeit_bis_UV_s']=Cc
# D Akku-Unterbrechung: wie lange haelt C6 den Pin ueber der fallenden Schwelle (Entladung ueber R26 bzw. R25||R26)
res['D_Haltezeit_bei_Unterbrechung_s']={f'{V}V':dict(nom=r(mdl(47e-6)[1]*math.log(mdl(47e-6)[0]*V/VF['typ'])),max=r(R26*CAP['max']*math.log(mdl(47e-6)[0]*V/VF['min']))) for V in (42,36,33)}
# E nach UV-Abschaltung: Akku erholt sich auf V; Zeit bis Wiederfreigabe (Pin von fallender zu steigender Schwelle)
E={}
for V in (36,34,33):
    k,tau=mdl(47e-6); kx,tx=mdl(CAP['max'])
    E[f'{V}V']=dict(nom=r(tau*math.log((k*V-VF['typ'])/(k*V-VR['typ']))),max=r(tx*math.log((k*V-VF['min'])/(k*V-VR['max'])) if k*V>VR['max'] else None))
res['E_Erholung_nach_UV_bis_Freigabe_s']=E
# F Startfolge: frueheste EN-Flanke nach Anstecken = Reset U17 (0,12..0,35 s) + ONT (0,174 s); FLT-Erfassung 1..5,5 ms danach
res['F_fruehestes_EN_nach_Anstecken_s']=[round(0.12+0.174,3),round(0.35+0.174,3)]
res['F_Hinweis']='Tastendruck frueher als Zeile A => UVLO noch aktiv => FLT low => Hauptfehler-Latch nach 1-5,5 ms; zweiter Tastendruck noetig'
res['F_Startfenster_s']=dict(Firmware_Halt_spaetestens=4.7,Verzug_durch_C6_bei_geladenem_C6=0.0)
# H Zeitschritt-Simulation (Euler) mit Komparator-Hysterese, FLT und Hauptfehler-Latch
def verlauf(C=47e-6,IR=None,dt=1e-4,vth_r=0.60,vth_f=0.55,rows=None):
    k,tau=mdl(C,IR); Rb=R26 if IR is None else par(R26,IR)
    ev=[]; vp=0.0; uv=True; en=False; latch=False; t=0.0
    def vbat(t):   # Szenario: Anstecken 36 V bei 0; Lastsprung auf 27 V bei 5 s (bis zur Abschaltung); danach 34 V
        if t<5.0: return 36.0
        return 27.0 if not ev_has('UV_aus') else 34.0
    ev_has=lambda n:any(e[0]==n for e in ev)
    press=[0.6,3.0,None]  # 1. Tastendruck 0,6 s (zu frueh), 2. bei 3 s; 3. sofort nach UV-Abschaltung +0,1 s, 4. +1,5 s
    while t<12.0:
        vb=vbat(t); vp+= ((vb-vp)/R25 - vp/Rb)/C*dt
        if uv and vp>=vth_r: uv=False; ev.append(('UVLO_frei',round(t,3)))
        if (not uv) and vp<=vth_f: uv=True; ev.append(('UV_aus',round(t,3)))
        for p in list(press):
            if p is not None and t>=p and not en:
                en=True; latch=False; t_en=t; press.remove(p); ev.append(('EN_high',round(t,3)))
        if ev_has('UV_aus') and not ev_has('p3'):
            ev.append(('p3',round(t,3))); press+= [t+0.1,t+1.5]
        if en and uv and t>=t_en+0.0055:   # FLT low wird nach Maske erfasst
            en=False; latch=True; ev.append(('Latch_EN_low',round(t,3)))
        if rows is not None and int(round(t/dt))%100==0: rows.append((round(t,2),vb,round(vp,4),int(uv),int(en),int(latch)))
        t+=dt
    return ev
rows=[]; res['H_Ereignisse_nominal']=[e for e in verlauf(rows=rows) if e[0]!='p3']
res['H_Ereignisse_Cmin_Schwellen_unguenstig']=[e for e in verlauf(C=CAP['min'],vth_r=0.63,vth_f=0.573) if e[0]!='p3']
with open(os.path.join(here,'ergebnisse','uvlo_c6_verlauf.csv'),'w',newline='') as f:
    w=csv.writer(f); w.writerow(['t_s','Vbatt_V','V_UVLO_Pin_V','UV_aktiv','EN','Latch']); w.writerows(rows)
json.dump(res,open(os.path.join(here,'ergebnisse','uvlo_c6.json'),'w'),indent=1,ensure_ascii=False)
for k,v in res.items(): print(k,':',json.dumps(v,ensure_ascii=False))
