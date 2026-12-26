#!/usr/bin/env python3
"""Gegenprüfung B03.3 (Teil b): eigene Nachrechnung der engsten Grenzwerte. Werte aus Netzliste und Datenblatt.
LT3014B Rev. B S.3: ADJ 1,180..1,260 V über Temperatur, Eingangsspannung und Last, IADJ max 10 nA (typ 4). R202 174k 1 %, R203 100k 1 %.
TLV1117LV33 SBVS160C S.5: +-1,5 % (25 °C), Leitungs-/Lastregelung 5/35 mV. TMUX1511 SCDS390B S.4: VS/VD 3,6 V bei VDD < 1,5 V, 5,5 V sonst, absolut 6 V.
TPS3839 SBVS193D S.7. ESP32-S3-WROOM-1 v1.8: 3V3 3,0..3,6 V. PTVS1-043C-H und SMCJ43A: Klemmspannung 56 bzw. 69,4 V (Datenblattwerte wie B03c)."""
import itertools
aon = [vr*(1+174e3*(1+a)/(100e3*(1+b))) + i*174e3*(1+a) for vr in (1.18,1.26) for a in (-.01,.01) for b in (-.01,.01) for i in (0,10e-9)]
aonn = 1.22*(1+1.74); print('AON_3V3 %.3f / %.3f / %.3f V' % (min(aon), aonn, max(aon)))
v33 = (3.3*0.985-0.035-0.005, 3.3, 3.3*1.015+0.005); print('V3V3 %.3f / %.3f / %.3f V' % v33)
print('U17 K33: Freigabe höchstens %.3f V, Abstand zu AON min %.0f mV; mit G33 %.0f mV' % (2.974+.029, (min(aon)-3.003)*1e3, (min(aon)-3.157)*1e3))
print('U26 G33: Freigabe höchstens %.3f V, Abstand zu V3V3 min %.0f mV; Auslösung mindestens 3,003 V >= 3,0 V (Modul)' % (3.126+.031, (v33[0]-3.157)*1e3))
t = lambda v, up, lo, tol=0.01: v*lo*(1+tol)/(lo*(1+tol)+up*(1-tol))
for n, v in (('voll',42.0),('Haupt-OV max',46.98),('PTVS1',56.0),('SMCJ43A',69.4)):
    aus = t(v, 200e3, 10e3); lo = 1/(1/10e3+1/100e3); an = t(v, 200e3, lo)
    print('Busteiler bei %-13s %.1f V: U60 aus %.2f V (Grenze 3,6), U60 ein %.2f V am ADC (Grenze V3V3+0,3 = %.2f)' % (n, v, aus, an, v33[0]+.3))
print('U60.12 stromlos: %.3f V gegen 3,6 V, Abstand %.0f mV' % (max(aon), (3.6-max(aon))*1e3))
g = 330e3/(330e3+47e3); print('IO35 über U60 aus AON: %.2f V bei V3V3 min %.2f V (+0,3 = %.2f)' % (max(aon)*330*1.01/(330*1.01+47*.99), v33[0], v33[0]+.3))
raw = 3.355*1515/(1515+2*217.8); print('U61.2 geschlossen max %.2f V; min %.2f V gegen VT+ max 2,08 V (bei 3,3 V)' % (raw, 3.21*1485/(1485+2*222.2)))
# J22.2 mit Fremdspannung
for u in (5.0, 12.0, 24.0): print('J22.2 = %.0f V ohne Klemmung: RAW %.2f V (U61 VI absolut 6,5 V, D401 VRWM 5,5 V)' % (u, u*1500/1720))
# R419 bei CAN_GND an 42 V
print('R419 100 Ohm 0805 bei CAN_GND = 42 V: %.1f W (Nennlast 0,125 W)' % (42**2/100))
