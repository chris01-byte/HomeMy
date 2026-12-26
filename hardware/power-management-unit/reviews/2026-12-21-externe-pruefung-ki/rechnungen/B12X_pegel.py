#!/usr/bin/env python3
"""B12X: Pegel an IO35 (MAIN_FAULT_ESP_N) und EN, eigene Eckenrechnung; Stoereinkopplung auf IO35.
Quellen: LT3014B Rev. B S. 3 (1,18..1,26 V), R202 174 k / R203 100 k 1 %; TLV1117LV SBVS160C S. 5 (+-1,5 %, Last 35 mV/1 A);
SN74LVC1G14 SCES218AA S. 7 (II +-5 uA); LM74930 SNOSDF6 S. 6 (I_FLT 0,4 uA); ESP32-S3-WROOM-1 v1.8 S. 27 (50 nA, VIH 0,75 VDD, 2 pF);
TMUX1511 SCDS390B S. 6 (ION 50 nA); TPS3839 SBVS193D S. 7 (VOH VDD-0,4 V bei 0,5 mA).
"""
from itertools import product
def aon(vr, a, b): return vr*(1+174e3*a/(100e3*b))
A = [aon(v, a, b) for v in (1.18, 1.26) for a in (.99, 1.01) for b in (.99, 1.01)]
print('AON_3V3 %.3f / %.3f / %.3f V' % (min(A), aon(1.22, 1, 1), max(A)))
v33 = (3.3*.985-0.035*.28, 3.3, 3.3*1.015)
print('V3V3 %.3f / %.3f / %.3f V; VIH bei V3V3 max %.3f V' % (*v33, .75*v33[2]))
def io35(va, k47, k330, r410, i_node, i_esp):
    g = 1/(47e3*k47)+1/(330e3*k330)
    vk = (va/(47e3*k47)-i_node-i_esp)/g
    return vk-i_esp*330e3*r410
w = min(io35(min(A), a, b, c, 5e-6+.4e-6+50e-9, 50e-9) for a, b, c in product((.99, 1.01), repeat=3))
o = min(io35(min(A), a, b, c, .4e-6+50e-9, 50e-9) for a, b, c in product((.99, 1.01), repeat=3))
t = io35(aon(1.22, 1, 1), 1, 1, 1, 0, 0)
print('IO35 high: %.3f V (alle Hoechstwerte), %.3f V (ohne 5 uA von U53), typ %.3f V -> Reserve %+.0f / %+.0f mV gegen VIH' % (w, o, t, (w-.75*v33[2])*1e3, (o-.75*v33[2])*1e3))
R = 330e3+1/(1/47e3+1/330e3)
C = 2e-12+31.5e-3*110e-12+3*.4e-12+1.3e-12
print('IO35: Quelle %.0f kOhm, Knoten rund %.1f pF -> tau %.1f us' % (R/1e3, C*1e12, R*C*1e6))
for dv in (1, 3, 42):
    print('   Sprung %.0f V am MOTION_BUS_P ueber 1,3 pF (12 mm Bahn auf In1 unter der Flaeche): %.2f V am Pin' % (dv, dv*1.3e-12/C))
print('EN min: %.3f V gegen 0,75 VDD = %.3f V' % ((v33[0]-.4)*(99e3/(99e3+1.01e3)), .75*v33[0]))
print('Ohne Akku (nur 5 V an J11): AON_3V3 = 0 -> MAIN_FAULT_N = 0 V -> IO35 low -> Ereignis 0x0401 ab dem ersten Zyklus')
