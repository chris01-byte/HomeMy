#!/usr/bin/env python3
"""Gegenprüfung B03B-03 (J22) und B03B-04 (D40). Eigene Rechnung.
Quellen: R238 1,5k 1 %, R239/R401 220R 1 %, C243 100 nF X7R 10 % (Netzliste/Stückliste). SN74LVC1G17 SCES351Y S.6:
VT- 0,89..1,20 V bei 3 V, 1,51..1,97 V bei 4,5 V. V3V3 3,3 V +-1,5 % (SBVS160C: 1,5 %)."""
import math, itertools
def vt(v, a, b): return a + (b-a)*(v-3.0)/1.5
print('J22: Zeit vom Öffnen des Kontakts bis VT- an U61')
alle = []
for v, r238, r1, r2, c, art in itertools.product((3.25,3.30,3.35),(1485,1500,1515),(217.8,220,222.2),(217.8,220,222.2),(100e-9*0.9*0.85,100e-9,100e-9*1.1*1.0),('min','max')):
    u0 = v*r238/(r238+r1+r2); t = vt(v,0.89,1.51) if art=='min' else vt(v,1.20,1.97)
    alle.append((r238*c*math.log(u0/t)*1e6, v, u0, t, c*1e9))
alle.sort(); print('  min %.0f µs (V=%.2f U0=%.2f VT-=%.2f C=%.0f nF)' % alle[0]); print('  max %.0f µs (V=%.2f U0=%.2f VT-=%.2f C=%.0f nF)' % alle[-1])
u0 = 3.3*1500/1940; print('  typisch (Mitte VT- %.2f V): %.0f µs; U0 %.2f V; Schleifenstrom %.2f mA' % ((vt(3.3,.89,1.51)+vt(3.3,1.2,1.97))/2, 1500*100e-9*math.log(u0/((vt(3.3,.89,1.51)+vt(3.3,1.2,1.97))/2))*1e6, u0, 3.3/1940*1e3))
print('D40: Dauerstrom und Kurzschluss gegen den Motion-Bus')
for tu in (25,40,60): p=(150-tu)/291.5; print('  TU %d °C: %.2f W -> %.1f mA bei 30 V' % (tu, p, p/30*1e3))
rho=0.0172; S=0.128  # AWG 26
k2=226**2*math.log((234.5+160)/(234.5+40))
for U in (27.5,36,42):
    for L in (0.5,1,3):
        R=rho*L/S*1.2; # 1,2: mittlere Erwärmung
        I=(U-30)/(R+0.35) if U>30 else 0
        If=U/R
        t=(S*S*k2/I**2) if I else float('inf')
        print('  U=%.1f V L=%.1f m: Strom über D40 (30 V + 0,35 Ohm) %.1f A, Ader 160 °C nach %.2f s; D40 kurzgeschlossen %.0f A' % (U,L,I,t,If))
