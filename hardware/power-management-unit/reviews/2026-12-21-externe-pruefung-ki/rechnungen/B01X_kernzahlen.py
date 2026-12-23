#!/usr/bin/env python3
"""B01X: tragende Zahlen der Urteile B01-01 bis B01-12, von Grund auf neu gerechnet (Fassung 2, unabhängig von B01X_rechnung.py).
Eingangswerte mit Quelle:
 TPS4811-Q1 SLUSEE5E S. 9: I(TMR_SRC_CB) 73/82/91 µA, V(TMR_FLT) 1,03/1,1/1,2 V, V(TMR_OC) 1,112/1,2/1,3 V
 LM74930-Q1 SNOSDF6 S. 6-7: V(OVR) 0,585/0,6/0,63 V, I(OV) max. 200 nA; V(UVLOF) 0,533/0,55/0,573 V
 TPS2663 SLVSE94G S. 6-7: V(OVPR) 1,176/1,2/1,224 V, V(SHUTR) max. 2 V
 TDK Folie, General technical information S. 10-13: PET +600 ppm/K, Drift 3 %, Feuchte 500..700 ppm je % r. F. (Annahme ±25 % r. F.)
 TDK C2012X5R0J476M / C2012X5R1E156M: DC-Bias-Kurven der Produktseiten (index_nutzer.json)
 Nippon Chemi-Con KYC (E1001A): 3,3 A bei 100 kHz, Faktor 0,85 bei 1 kHz, 0,94 bei 10 kHz (270..560 µF)
 Widerstandswerte: Netzliste (modell/bauteile.json)."""
from math import log, log10, exp, sqrt
par=lambda a,b:a*b/(a+b)
print('B01-04  Abschaltzeit Motion-Gate t = -R*C*ln(1 - V/(I*R)), R33 = 100k, Leckstrom 1 µA im langsamen Fall')
def t(C,I,V,R=1e5): return -R*C*log(1-V/(I*R))
def pet(c,tol,T0=0,T1=90): return c*(1-tol)*(1-600e-6*(20-T0))*(1-700e-6*25)*.97, c, c*(1+tol)*(1+600e-6*(T1-20))*(1+700e-6*25)*1.03
for n,c,tol in(('A3 C10 10 µF ±5 %',10e-6,.05),('A2 C10 33 µF ±10 %',33e-6,.10)):
    lo,no,hi=pet(c,tol)
    print('   %-20s mit PET-Daten: Gate aus %.3f / %.3f / %.3f s;  FLT %.3f / %.3f / %.3f s'%(n,t(lo,91e-6,1.112),t(no,82e-6,1.2),t(hi,72e-6,1.3),t(lo,91e-6,1.03),t(no,82e-6,1.1),t(hi,72e-6,1.2)))
print('   FW-50 stoppt nach 2 s: weder 0,35-0,68 s (A2) noch 0,12-0,23 s (A3) werden unterboten; kleinster einstellbarer Wert i_stop_delay_ms = 100 ms')
r=par(732e3,10e3); print('   C7 100 nF an R27||R28 = %.2f kΩ: %.2f ms; mit 1 nF %.1f µs'%(r/1e3,r*100e-9*1e3,r*1e-9*1e6))
beta=lambda R,b:1/(1/298.15+log(R/1e4)/b)-273.15
print('   NTC 1100 Ω: B 3977 -> %.1f °C, Firmware mit B 3380 -> %.1f °C'%(beta(1100,3977),beta(1100,3380)))
print('B01-06  C406 an MOTION_UVLO: R35||R36 = %.2f kΩ'%(par(226e3,10e3)/1e3))
k47=[(0,47),(1,39),(2,31),(3.15,21.5)]; k15=[(0,15),(1.25,14.3),(2,12.7)]
def ip(k,u):
    for (a,x),(b,y) in zip(k,k[1:]):
        if a<=u<=b: return x+(y-x)*(u-a)/(b-a)
for U in(28,36,42):
    u=U*10/236; c=ip(k47,u); c2=ip(k15,u); r=par(226e3,1e4)
    print('   Bus %g V: %.2f V am Kondensator; C406 %.1f µF -> %.2f s (Nennwert 0,45 s), mit -20/+20 %% und -15 %% X5R %.2f..%.2f s; C401 %.1f µF -> %.3f s'%(U,u,c,r*c*1e-6,r*c*1e-6*.8*.85,r*c*1e-6*1.2,c2,r*c2*1e-6))
print('B01-05  D415: C400 auf Bus+12 V = 54 V, Klemme 15 V: R400 1 kΩ -> %.0f mA, 10 Ω -> %.1f A'%((54-15)/1e3*1e3,(54-15)/10))
print('B01-07  Bank 2 x 8,2 Ω ±1 %%: 43 V nominal %.2f A / %.0f W'%(43/4.1,43**2/4.1))
R=4.1*.99
for U,w in((43.316,'höchste Einschaltschwelle, letzter Punkt mit Taktbetrieb'),(46.0,'dauernd ein, kein Takt')):
    I=U/R; print('   %.3f V (%s): %.2f A, J12-Abstand zu 12 A %.2f A, Rippel bei D = 0,5 je Elko %.2f A'%(U,w,I,12-I,I/4))
fmax=43.316/R/(4*752e-6*.577); f=lambda x:3.3*(.85+(.94-.85)*log10(x/1e3))
print('   größte Taktfrequenz bei 43,3 V, 752 µF, 0,577 V: %.2f kHz; zulässiger Rippel dort (zwischen 1 und 10 kHz logarithmisch) %.2f A; bei 4,7 kHz (940 µF, 0,6 V) %.2f A'%(fmax/1e3,f(fmax),f(43.316/R/(4*940e-6*.6))))
print('   Zeittafel CHOPPER_MECHANICS Z. 43: 1,339 s bei 43 V ergeben mit %.3f Ω %.0f J statt 500 J (+%.0f %%); richtig wären %.2f s'%(R,43**2/R*1.339,100*(43**2/R*1.339/500-1),500/(43**2/R)))
print('B01-10/-11  eFuse: OVP 402k %.2f/%.2f/%.2f V, mit 374k %.2f V; SHDN-Freigabe spätestens %.2f V (Widerstände nominal), %.2f V mit ±1 %%; mit 68k %.2f V'%(1.176*(1+402*.999/10.01),1.2*41.2,1.224*(1+402*1.001/9.99),1.2*38.4,2*(1+1000/82),2*(1+1010/(82*.99)),2*(1+1000/68)))
print('   Haupt-Überspannung steigend %.2f/%.2f/%.2f V (GES 4.2 nennt 44-45 V)'%(.585*(1+732*.999/10.01)-200e-9*732e3*.999,.6*74.2,.63*(1+732*1.001/9.99)+200e-9*732e3*1.001))
v=3.3*par(1e4,1e5)/(1e4+par(1e4,1e5)); print('B01-12  Ersatzteiler 2 x 10 kΩ mit R403: %.4f V, Abweichung %.0f mV = %.2f A; Abgleich nur bei |I| <= 0,30 A (charge_threshold_ma), app.c; 1-kΩ-Teiler: %.4f V'%(v,(v-1.65)*1e3,(v-1.65)/.132,3.3*par(1e3,1e5)/(1e3+par(1e3,1e5))))
print('B01-01  Toleranz ±10 %% von 1,6 mm: %.2f..%.2f mm; Nennaufbau 70+150+35+1090+35+150+70 = %d µm, also genau die Untergrenze der eigenen Vorgabe'%(1.44,1.76,70+150+35+1090+35+150+70))
