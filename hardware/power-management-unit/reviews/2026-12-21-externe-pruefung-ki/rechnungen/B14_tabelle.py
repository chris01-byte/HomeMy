#!/usr/bin/python3.12
"""B14.1: Engste Querschnitte der übrigen Leistungsabschnitte (gerade Schnitte, Bohrungen abgezogen) mit IPC-Näherungen.
Je Schnitt: Kupferbreite je Lage im genannten Fenster, Gesamtquerschnitt, mittlere Stromdichte, dT nach IPC-2221 und IPC-2152 (Kurvenanpassung)."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from B14_kern import *
from B14_schnitte_hilfe import *
from shapely.geometry import LineString
G = lade()
def breite(net, l, p, q):
    g = G['cu'][l].get(net)
    if g is None: return 0.0
    s = g.intersection(LineString([p, q]))
    L = s.length
    for v in G['vias']:
        if v['netz'] == net:
            r = v['bohrung'] / 2
            c = Point(v['x'], v['y']).buffer(r, 16).intersection(LineString([p, q]))
            L -= c.length
    return max(0.0, L)
S = [  # Abschnitt, Netz, Schnitt p-q, Strom, innen?
 ('ARM_L_N senkrechter Teil', 'ARM_L_N', (230, 80), (250, 80), (25, 50)), ('ARM_L_N waagerecht', 'ARM_L_N', (226, 100), (226, 115), (25, 50)),
 ('ARM_R_N', 'ARM_R_N', (246, 95), (262, 95), (25, 50)), ('ARM_R_N Klemme', 'ARM_R_N', (262, 74), (262, 90), (25, 50)),
 ('BATT_N unter SYS-Abgang', 'BATT_N', (118, 104), (118, 155), (50,)), ('BATT_N ganze Platine x=118', 'BATT_N', (118, 0), (118, 260), (50,)), ('BATT_N x=222 (Ostteil, Arm R)', 'BATT_N', (222, 104), (222, 155), (25, 50)),
 ('Randschiene MOTION_BUS_P', 'MOTION_BUS_P', (270, 90), (280, 90), (8, 18, 25.8, 28.5)), ('Zulauf Randschiene', 'MOTION_BUS_P', (268, 25), (268, 33), (18, 28.5)),
 ('MOTION_BUS_P Stich J7', 'MOTION_BUS_P', (273, 104), (273, 112), (8,)), ('MOTION_BUS_P Stich J8', 'MOTION_BUS_P', (273, 130), (273, 138), (10, 17.8)), ('MOTION_BUS_P Stich J12', 'MOTION_BUS_P', (273, 156), (273, 164), (10.5,)),
 ('MOTION_BUS_P Schiene unter J12', 'MOTION_BUS_P', (274, 170), (279, 170), (10.5,)),
 ('DRIVE_N senkrecht', 'DRIVE_N', (256, 118), (272, 118), (8,)), ('DRIVE_N waagerecht', 'DRIVE_N', (210, 142), (210, 157), (8,)),
 ('LIFT_N', 'LIFT_N', (230, 142), (230, 155), (10, 17.8)), ('LIFT_N senkrecht', 'LIFT_N', (257, 138), (275, 138), (10, 17.8)), ('MOTION_BUS_P Engpass J3/J5-Kopf', 'MOTION_BUS_P', (235, 5), (235, 43), (25, 50)),
 ('CHOP_DRAIN Hals an J12', 'CHOP_DRAIN', (247, 161), (253, 161), (10.5,)), ('CHOPPER_N Hals an Q40', 'CHOPPER_N', (239.2, 166.5), (242, 166.5), (10.5,)), ('CHOPPER_N Band', 'CHOPPER_N', (160, 154), (160, 166), (10.5,)),
 ('SYS_BUS_P eFuse-Zuleitung', 'SYS_BUS_P', (110, 120), (120, 120), (5,)), ('V5V Kanal In1', 'V5V', (60, 200), (60, 212), (5.6,)), ('V5V an J11', 'V5V', (5, 209.2), (17, 209.2), (5.6,)), ('LOGIC_5V_N', 'LOGIC_5V_N', (60, 211), (60, 226), (5.6,)),
 ('PC_BUCK_IN_P In1', 'PC_BUCK_IN_P', (25, 155), (25, 163), (3.3,)), ('PC_N B', 'PC_N', (10, 150), (30, 150), (3.3,)), ('LOGIC_BUCK_IN_P B', 'LOGIC_BUCK_IN_P', (60, 185), (60, 194), (2.2,)), ('LOGIC_BUCK_N In2', 'LOGIC_BUCK_N', (30, 185), (30, 200), (2.2,)),
]
print('%-32s %-14s %-42s %7s  %s' % ('Abschnitt', 'Netz', 'Breite je Lage mm (F/I1/I2/B)', 'A mm²', 'Strom: J mittel, dT IPC-2221 (außen/innen), dT IPC-2152'))
for nm, net, p, q, Is in S:
    w = {l: breite(net, l, p, q) for l in LAGEN}
    A_ = sum(w[l] * T_CU[l] * 1e3 for l in LAGEN)
    k = 0.048 if (w['F'] + w['B']) > 0.3 * sum(w.values()) else 0.024
    if A_ == 0: print(nm, 'kein Kupfer im Schnitt'); continue
    print('%-32s %-14s %-42s %7.3f  %s' % (nm, net, ' / '.join('%.1f' % w[l] for l in LAGEN), A_, '; '.join('%g A: %.0f A/mm², %.0f K, %.0f K' % (I, I / A_, dT_2221(I, A_, k), dT_2152(I, A_)) for I in Is)))
