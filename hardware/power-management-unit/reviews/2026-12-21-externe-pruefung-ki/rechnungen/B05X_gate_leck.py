#!/usr/bin/env python3
"""B05X: Gate-Source-Spannung im eingeschalteten Zustand bei einem Leckpfad an MOTION_GATE_DRIVE (180 kOhm Vorwiderstand R34, 4 x 10 MOhm R17-R20).
G-S: Leck zwischen Gate-Leitung und MOTION_COMMON (U2 Pin 13/14, 0,2 mm Abstand); G-Masse: Leck nach BATT_N (Gate-Leitung liegt auf SYS + VGS).
V(BST-SRC) 11,0 / 12,0 / 13,0 V (SLUSEE5E S. 8). RDS(on) aus Fig. 9 (typisch, 25 degC), Saettigungsstrom Fig. 10."""
import sys; sys.path.insert(0,'A/rechnungen')
import numpy as np, B05X_daten as D
from B05X_kennlinien import pfade,svg,achse
fx=achse(341.0,0,500.8,20,False); fy=achse(148.3,6,308.1,0,False)
R9=None
for q in pfade(svg(7)):
    if q['n']==157: R9=(fx(q['p'][:,0]),fy(q['p'][:,1]))
o=np.argsort(R9[0]); ron=lambda v: float(np.interp(v,R9[0][o],R9[1][o]))
B=2500.
def gs(R,VB,R34=180.): return VB/(1+R34/B+R34/R)
def gm(R,VB,Vs=42.,R34=180.): return (VB-R34*Vs/R)/(1+R34/B+R34/R)
print('Leck G-S:   R      VGS bei VB 11/12/13 V')
for R in (10000,3000,1000,500,300,100): print('   %6.0f kOhm   %5.2f %5.2f %5.2f'%(R,*[gs(R,v) for v in (11,12,13)]))
print('Leck G-Masse (SYS 42 V):  R      VGS bei VB 11/12/13 V     RDS(on) typ. bei VB 12 V; I_sat je FET')
for R in (10000,5000,3000,2000,1500,1300,1000,700):
    v=[gm(R,x) for x in (11,12,13)]; i=np.interp(v[1],D.V25,D.I25)
    print('   %6.0f kOhm   %5.2f %5.2f %5.2f     %s mOhm; %.0f A'%(R,*v,('%.1f'%ron(v[1])) if v[1]>6.1 else '> 6',i))
print('Mit R34 39 kOhm (C400 220 nF, gleiche Rampe):')
for R in (2000,1000,500,300): print('   %6.0f kOhm   %5.2f %5.2f %5.2f'%(R,*[gm(R,x,R34=39.) for x in (11,12,13)]))
from scipy.optimize import brentq
for z in (8,6,5): print('VGS %g V bei Leck G-Masse von %.2f MOhm (R34 180 k), %.2f MOhm (39 k), VB 12 V'%(z,brentq(lambda R:gm(R,12)-z,300,1e5)/1e3,brentq(lambda R:gm(R,12,R34=39.)-z,60,1e5)/1e3))
# ---- Temperatur (Gegenprobe zu B05-03): Skalierung der Entwurfsrechnung (laeufe/erwaermung.log, eingebaut, 40 degC, 50 A)
print('\nTemperatur, Skalierung mit I^2, RDS(on) max(T), Kupfer(T): Anteile an Q7 50/30/20 % FET/Kupfer/Shunt')
def T(I):
    t=120.
    for _ in range(100):
        rf=1+(3.1/2.2-1)*(t-100)/75; rc=1+0.0039*(t-105)*.8
        k=(I/50)**2*(.5*rf+.3*rc+.2); t=40+65.4*k
    return t,40+48.8*k,40+66.6*(I/50)**2*(.35*rf+.3*rc+.35)
for I in (45,50,57.4,61.2,64.2): print('  %4.1f A: Q7 %3.0f, Q11 %3.0f, RSH2 %3.0f degC'%(I,*T(I)))
for q in (140,150,160): print('  Q11 %d degC -> Q7 rund %.0f degC'%(q,40+(q-40)*65.4/48.8))
