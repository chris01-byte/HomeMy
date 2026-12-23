#!/usr/bin/env python3
"""A4 Schritt 2: Leistungsteil auf der Leiterplatte.

Aufruf:  /usr/bin/python3 a4_schritt2_leistung.py <kicad-ordner> <teil> [<teil> ...]

Teile, jeder wird genau einmal angewandt, in dieser Reihenfolge (Kennungen siehe AENDERUNGSLISTE_A4.md):
  bauformen  A4-21, A4-22: Messflächen von RSH1/RSH2, Pastenfenster der Schutzdioden (vor allen anderen Teilen anwenden)
  werte   Werte, Bestellnummern und Bestückung vorhandener Bauteile an den Schaltplan anpassen, entfallene Teile entfernen
  u2      A4-05, A4-09, A4-10, A4-18: Messfilter, Schutzwiderstände, Stützkondensator und Source-Anschluss am Treiber U2
  d2      A4-01, A4-02: Elko mit Dämpfungswiderstand am Systembus, breiter Minusanschluss von D2, TP6 in der eigenen Fläche
  u1      A4-06, A4-07, A4-09, A4-18: Versorgung von U1, Kondensator an MAIN_EN, zweite Vias, TP3 und TP4 über 10 kOhm
  d1      A4-21: Schutzdiode D1 mit mehr Vias und breiter Plusseite, R200 an den Anfang der Dauerversorgung
  chopper A4-08, A4-20 bis A4-22: Versorgung von U30, Hysterese an U32, Rückleiter, Elkos C312/C313, Bohrungen in Masseflächen
  schiene A4-21: Randschiene MOTION_BUS_P verbreitern
  abstaende  A4-23: enge Stellen an 42 V, R250 und die Leitung MAIN_EN
  efuse   A4-04, A4-18, A4-21: Schutzdioden und breitere Stützung an U3 und U4, Vias in den Kühlflächen, TP12
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a4_bauteil_hilfen import *  # noqa: E402,F401,F403
from a4_bauteil_hilfen import S4, _nah, gruppe, kein_kupfer, waermefalle, BEZUG, EFUSE_EP  # noqa: E402

TEILE = sys.argv[2:]


def masse_gruppe():
    """Alle Stücke von BATT_N aus der Abgriffgruppe PWR_TAP_CONTROL in die eigene Gruppe der Bezugsmassen legen."""
    g = [g for g in P.b.Groups() if g.GetName() == GRUPPE][0]
    stuecke = [t for t in P.b.GetTracks() if t.GetNetname() == 'BATT_N' and t.GetParentGroup() is not None and t.GetParentGroup().GetName() == GRUPPE]
    gruppe(BEZUG, stuecke)
    P.log.append(f'{len(stuecke)} Stücke BATT_N aus {g.GetName()} nach {BEZUG}')


def werte():
    masse_gruppe()
    for ref in S4.ENTFAELLT:
        P.rm(P.fp(ref))
    for ref, value, mpn, url, _ in S4.WERTE:
        if ref in ('J20', 'J22', 'C300'):            # neue Bauform: werden an ihrer neuen Stelle neu gesetzt
            continue
        f = P.fp(ref)
        f.SetValue(value)
        f.SetField('MPN', mpn)
        if url:
            f.SetField('Datasheet', url)
    for ref, url in S4.DATENBLATT:
        P.fp(ref).SetField('Datasheet', url)
    for ref in S4.NICHT_BESTUECKEN:
        P.fp(ref).SetDNP(True)


def u2():
    KN, KP, CN, CP = 'MOTION_KELVIN_N', 'MOTION_KELVIN_P', 'MOTION_CSN_F', 'MOTION_CSP_F'
    MC, GD, BST, VS, SYS = 'MOTION_COMMON', 'MOTION_GATE_DRIVE', 'MOTION_BST', 'MOTION_VS', 'SYS_BUS_P'
    # --- Messfilter: je 4,7 Ohm in der Leitung, 100 nF nach BATT_N, dahinter R30, R32, C11, C12 und U2
    weg(KN, 'F', (174.00, 99.45), (177.42, 100.00))
    weg(KN, 'F', (175.95, 99.45), (174.00, 99.45))
    weg(KN, 'F', (175.95, 95.20), (175.95, 99.45))
    umbenennen(KN, CN, lambda x, y, l: l == 'F' and 171.0 < x < 174.1 and 98 < y < 99.6)
    for r, n in (('U2', 17), ('C11', 2), ('C12', 2)):
        padnetz(r, n, CN)
    weg(KP, 'In2', (180.30, 101.50), (180.24, 100.36))
    umbenennen(KP, CP, lambda x, y, l: 178.9 < x < 180.4 and 93.8 < y < 100.5)
    for r in ('R30', 'R32'):
        padnetz(r, 1, CP)
    teil('R502', 176.7, 97.9, 90)
    bahn(KN, 'F', [(177.42, 100.00), (176.70, 99.28), (176.70, 98.81)])
    bahn(CN, 'F', [(175.95, 95.20), (176.70, 95.95), (176.70, 96.99), (175.90, 96.99), (175.35, 97.54), (175.35, 98.90), (174.80, 99.45), (174.00, 99.45)])
    teil('R503', 182.6, 98.6, 180)
    bahn(CP, 'F', [(180.24, 100.36), (181.00, 99.60), (181.69, 98.91), (181.69, 98.60)])
    via(KP, 183.60, 99.95)
    bahn(KP, 'F', [(183.51, 98.60), (183.60, 99.95)])
    bahn(KP, 'In2', [(180.30, 101.50), (181.20, 100.60), (182.95, 100.60), (183.60, 99.95)])
    teil('C502', 182.4, 96.1, 0)
    teil('C503', 182.4, 93.6, 0)
    bahn(CN, 'F', [(175.95, 95.20), (177.05, 95.20), (177.35, 95.50), (180.30, 95.50), (180.92, 96.10)])
    bahn(CP, 'F', [(180.30, 94.40), (180.92, 93.60)])
    flaeche('BATT_N', 'F', (183.3, 92.7, 185.8, 96.6), 'A4/C502_C503_BATT_N')
    for x, y in ((185.1, 94.5), (185.1, 95.9), (183.88, 94.85)):
        via('BATT_N', x, y)
    # --- Bootstrap-Kondensatoren 3 mm von R30 abrücken; Source-Bezug als Fläche an C9, C29 und D415
    wegwo(BST, lambda x, y, l: l == 'F' and x > 171.1)
    wegwo(MC, lambda x, y, l: l == 'F' and 180 < x < 182.4 and 101 < y < 106.5, vias=False)
    versetze('C9', 179.0, 104.4)
    versetze('C29', 179.0, 107.0)
    bahn(BST, 'F', [(171.20, 100.75), (172.20, 100.75), (173.65, 102.20)])
    bahn(BST, 'F', [(173.65, 102.20), (176.10, 102.20), (177.53, 103.63), (177.53, 107.00)], 0.3)
    for z in [z for z in P.b.Zones() if z.GetZoneName() == 'A3/D415_A_MOTION_COMMON']:
        P.rm(z)
    flaeche(MC, 'F', [(181.0, 101.2), (184.4, 101.2), (184.4, 108.0), (179.8, 108.0), (179.8, 103.2), (181.0, 103.2)], 'A4/C9_C29_D415_MOTION_COMMON')
    via(MC, 181.55, 101.72)
    # Source-Leitung von U2: zweites Via am Pin und breite Bahn auf der Unterseite unmittelbar zur Fläche MOTION_COMMON
    PU = 'MOTION_PU'
    wegwo(PU, lambda x, y, l: 169.3 < x < 171.3 and 99.2 < y < 104.2)
    bahn(PU, 'F', [(171.20, 99.25), (170.085, 99.25), (169.00, 100.335), (169.00, 101.60), (170.17, 102.77), (170.17, 104.09)])
    via(MC, 169.75, 101.35)
    bahn(MC, 'F', [(170.10, 100.25), (170.00, 100.90), (169.75, 101.35)])
    wegwo(MC, lambda x, y, l: l == 'B' and 170 < x < 181.1 and 100.2 < y < 102, vias=False)
    bahn(MC, 'B', [(169.75, 101.35), (170.10, 100.85), (170.10, 100.25)], 0.4)
    bahn(MC, 'B', [(170.10, 100.25), (171.35, 99.00), (177.90, 99.00)], 0.6)
    bahn(MC, 'B', [(177.90, 82.00), (177.90, 98.20), (178.75, 99.05), (178.75, 101.95), (181.00, 101.95)], 0.8)
    # --- Gate-Leitung: zweite Vias, D415 mit Via neben der Lötfläche, zweiter Widerstand neben R34
    wegwo(GD, lambda x, y, l: l == 'F' and 171.1 < x < 176 and 99.7 < y < 101, vias=False)
    bahn(GD, 'F', [(171.20, 99.75), (172.20, 99.75), (173.33, 100.88), (174.70, 100.88), (175.89, 100.88)])
    via(GD, 174.70, 100.88)
    bahn(GD, 'In1', [(175.89, 100.88), (174.70, 100.88)])
    wegvia(GD, 186.70, 103.20)
    weg(GD, 'In1', (186.70, 103.20), (184.80, 103.20))
    weg(GD, 'F', (186.90, 103.00), (186.70, 103.20))
    bahn(GD, 'In1', [(184.80, 103.20), (185.80, 103.20), (187.50, 101.50)])
    via(GD, 187.50, 101.50)
    bahn(GD, 'F', [(187.50, 101.50), (187.10, 102.40), (186.98, 102.86)])
    teil('R505', 177.0, 112.4, 0)
    bahn(PU, 'F', [(176.09, 110.00), (176.09, 112.40)])
    bahn(GD, 'F', [(177.91, 110.00), (177.91, 112.40)])
    via(GD, 179.48, 108.90)
    bahn(GD, 'F', [(177.91, 110.00), (178.40, 109.60), (179.48, 108.90)])
    # --- Versorgung VS: kurzer Weg, zweiter Stützkondensator zwischen Pin 20 und Masse; SYS_BUS_P weicht auf die Unterseite aus
    wegwo(VS, lambda x, y, l: True)
    bahn(VS, 'F', [(171.71, 89.80), (172.00, 90.40), (172.00, 91.20), (173.05, 92.00)])
    bahn(VS, 'F', [(173.05, 92.00), (172.20, 91.90), (171.30, 91.90), (170.85, 92.35), (170.85, 95.90), (171.20, 96.25), (171.20, 96.75)])
    wegwo(SYS, lambda x, y, l: l == 'F' and 169.8 < x < 172.6 and 89.7 < y < 95.6, vias=False)
    wegwo(SYS, lambda x, y, l: l == 'B' and 171.2 < x < 172.1 and 91.1 < y < 92, vias=False)
    wegvia(SYS, 169.97, 95.48)
    wegvia(SYS, 171.30, 91.20)
    via(SYS, 170.70, 91.20)
    bahn(SYS, 'F', [(169.89, 89.80), (169.89, 90.39), (170.70, 91.20)])
    weg(SYS, 'B', (172.00, 91.90), (172.30, 91.90))
    bahn(SYS, 'B', [(170.70, 91.20), (171.40, 91.90), (172.30, 91.90)])
    weg(SYS, 'In2', (169.97, 95.48), (168.75, 94.26))
    weg(SYS, 'In2', (168.75, 94.26), (156.45, 94.26))
    bahn(SYS, 'In2', [(164.60, 94.26), (156.45, 94.26)])
    via(SYS, 164.60, 94.26)
    bahn(SYS, 'B', [(172.52, 93.49), (171.75, 94.26), (164.60, 94.26)])
    wegvia('BATT_N', 171.81, 92.66)
    via('BATT_N', 171.72, 92.70)
    teil('C506', 169.9, 94.8, 180)
    via('BATT_N', 168.95, 96.20)
    bahn('BATT_N', 'F', [(168.95, 94.80), (168.95, 96.20), (168.30, 96.20), (167.90, 96.60), (167.90, 97.25), (166.80, 97.25)])
    # --- Reihenwiderstände an INP, FLT_T und FLT_I
    GE, IU = 'MOTION_GATE_EN', 'MOTION_INP_U2'
    weg(GE, 'B', (163.00, 98.34), (163.00, 111.50))
    weg(GE, 'B', (164.16, 98.34), (163.00, 98.34))
    wegwo(GE, lambda x, y, l: 167.3 < x < 168.2 and 97.5 < y < 98.4)
    umbenennen(GE, IU, lambda x, y, l: 160.9 < x < 168.2 and 97.5 < y < 98.5)
    for r, n in (('U2', 3), ('R39', 1)):
        padnetz(r, n, IU)
    via(IU, 168.50, 97.65)
    wegwo(IU, lambda x, y, l: l == 'F' and 166 < x < 168.2 and 97.6 < y < 97.9, vias=False)
    bahn(IU, 'F', [(166.80, 97.75), (168.20, 97.75), (168.50, 97.65)])
    bahn(IU, 'In2', [(167.33, 98.34), (168.02, 97.65), (168.50, 97.65)])
    teil('R519', 157.6, 99.2, 0)
    via(GE, 155.30, 99.20)
    bahn(GE, 'F', [(155.30, 99.20), (156.69, 99.20)])
    bahn(GE, 'B', [(163.00, 111.50), (163.00, 101.00), (162.20, 100.20), (156.30, 100.20), (155.30, 99.20)])
    bahn(IU, 'F', [(158.51, 99.20), (159.21, 98.50), (160.40, 98.50), (161.00, 97.91)])
    FT, TU, FN, FU = 'MOTION_TEMP_FLT_N', 'MOTION_TFLT_U2', 'MOTION_FLT_N', 'MOTION_FLT_U2'
    wegwo(FT, lambda x, y, l: l == 'In1' and 169.3 < x < 174.9 and 98.8 < y < 103.9, vias=False)
    weg(FT, 'In1', (174.80, 103.80), (174.80, 165.60))
    wegvia(FT, 169.67, 98.83)
    weg(FT, 'F', (169.09, 98.25), (169.67, 98.83))
    umbenennen(FT, TU, lambda x, y, l: 166 < x < 169.8 and 98 < y < 99)
    padnetz('U2', 4, TU)
    via(TU, 169.58, 98.74)
    bahn(TU, 'F', [(169.09, 98.25), (169.58, 98.74)])
    teil('R520', 168.2, 107.0, 90)              # Pin 2 (Seite U2) liegt oben
    via(TU, 168.60, 104.90)
    bahn(TU, 'In1', [(169.58, 98.74), (168.60, 99.72), (168.60, 104.90)])
    bahn(TU, 'F', [(168.60, 104.90), (168.20, 105.40), (168.20, 106.09)])
    bahn(FT, 'F', [(168.20, 107.91), (169.60, 109.30)])
    via(FT, 169.60, 109.30)
    bahn(FT, 'In1', [(169.60, 109.30), (173.70, 109.30), (174.80, 110.40), (174.80, 165.60)])
    wegwo(FN, lambda x, y, l: l == 'In1' and 168.3 < x < 171.0 and 98 < y < 102.6, vias=False)
    weg(FN, 'In2', (170.94, 102.52), (189.54, 102.52))
    weg(FN, 'In2', (189.54, 102.52), (193.96, 98.09))
    bahn(FN, 'In2', [(170.94, 102.52), (171.20, 102.78), (189.27, 102.78), (193.96, 98.09)])
    wegvia(FN, 168.40, 99.18)
    weg(FN, 'F', (167.97, 98.75), (168.40, 99.18))
    umbenennen(FN, FU, lambda x, y, l: 166 < x < 168.5 and 98 < y < 99.3)
    padnetz('U2', 5, FU)
    via(FU, 168.15, 99.30)
    bahn(FU, 'F', [(167.97, 98.75), (168.15, 98.93), (168.15, 99.30)])
    via(FU, 172.10, 102.10)
    bahn(FU, 'In1', [(168.15, 99.30), (169.35, 98.10), (170.00, 98.10), (170.94, 99.04), (170.94, 100.60), (172.10, 101.76), (172.10, 102.10)])
    teil('R521', 173.9, 104.0, 180)             # Pin 2 (Seite U2) liegt links
    bahn(FU, 'F', [(172.10, 102.10), (172.10, 103.20), (172.90, 104.00)])
    via(FN, 175.50, 105.00)
    bahn(FN, 'F', [(174.81, 104.00), (175.50, 104.69), (175.50, 105.00)])
    # --- zweite Masse-Vias an U2 Pin 6 und R36
    via('BATT_N', 164.05, 99.15)
    bahn('BATT_N', 'F', [(165.03, 99.15), (164.05, 99.15)])
    via('BATT_N', 161.00, 89.90)
    bahn('BATT_N', 'F', [(161.00, 91.09), (161.00, 89.90)])
    # --- V3V3 neben dem Via der Source-Leitung auf 0,3 mm Abstand
    weg('V3V3', 'F', (169.24, 84.76), (169.54, 85.07))
    weg('V3V3', 'F', (169.54, 85.07), (188.12, 85.07))
    weg('V3V3', 'F', (188.12, 85.07), (196.05, 93.00))
    bahn('V3V3', 'F', [(169.24, 84.76), (169.68, 85.20), (188.25, 85.20), (196.05, 93.00)])
    # --- Messpunkte TP7 und TP8 über 10 kOhm, 3 mm frei von fremden Lötflächen
    weg(KN, 'In2', (151.50, 92.85), (151.50, 91.40))
    weg(KN, 'F', (151.50, 90.50), (151.50, 91.40))
    wegvia(KN, 151.50, 91.40)
    weg(KP, 'In2', (155.00, 93.50), (155.00, 95.10))
    weg(KP, 'F', (155.00, 96.00), (155.00, 95.10))
    wegvia(KP, 155.00, 95.10)
    padnetz('TP7', 1, 'MOTION_KELVIN_P_TP')
    padnetz('TP8', 1, 'MOTION_KELVIN_N_TP')
    versetze('TP8', 143.0, 86.2)
    teil('R525', 143.0, 90.0, 90)
    via(KN, 143.00, 92.50)
    bahn(KN, 'In2', [(143.00, 92.50), (143.00, 92.85)])
    bahn(KN, 'F', [(143.00, 92.50), (143.00, 90.91)])
    bahn('MOTION_KELVIN_N_TP', 'F', [(143.00, 89.09), (143.00, 86.20)])
    versetze('TP7', 134.0, 100.2)
    teil('R524', 134.0, 96.2, 270)
    via(KP, 134.00, 93.95)
    bahn(KP, 'In2', [(134.00, 93.95), (134.00, 93.50)])
    bahn(KP, 'F', [(134.00, 93.95), (134.00, 95.29)])
    bahn('MOTION_KELVIN_P_TP', 'F', [(134.00, 97.11), (134.00, 100.20)])


def d2():
    SYS = 'SYS_BUS_P'
    # A4-02: Minus von D2 auf In2 mit eigener Fläche zwischen den Vias der Sammelschiene, dünne Bahn auf In1 entfällt
    flaeche('BATT_N', 'In2', (100.0, 76.0, 116.0, 92.0), 'A4/D2_BATT_N', abst=0.3, mind=0.5)
    n = wegwo('BATT_N', lambda x, y, l: l in ('In1', 'V') and 109.9 < x < 111.4 and 83.5 < y < 116.5 and (l != 'V' or (x, y) in ((111.27, 83.66), (110.58, 116.36))
              or abs(x - 111.27) < 0.02 or abs(y - 116.36) < 0.02))
    if n != 5:
        raise SystemExit(f'D2: {n} statt 5 Stücke der dünnen Bahn entfernt')
    # TP6 in die eigene Fläche SYS_BUS_P: keine 42 V mehr in der Minusfläche, keine lange dünne Bahn
    weg(SYS, 'F', (100.66, 90.25), (102.00, 91.58))
    weg(SYS, 'F', (102.00, 91.58), (102.00, 113.00))
    wegvia(SYS, 100.66, 90.25)
    versetze('TP6', 117.8, 80.0)
    waermefalle('TP6', 1, 1.0, 0.4)
    # A4-01: Elko mit 0,15 Ohm in Reihe; Plus läuft auf der Unterseite, unter dem Becher liegt oben kein Kupfer
    teil('R501', 100.15, 93.45, 270)
    teil('C501', 99.5, 107.0, 180)
    kein_kupfer('F', 97.0, 107.0, 6.6, 'A4/C501_ohne_Kupfer')
    DAMP = 'SYS_BUS_DAMP'
    flaeche(DAMP, 'F', (97.0, 95.3, 103.2, 98.4), 'A4/R501_SYS_BUS_DAMP')
    flaeche(DAMP, 'B', (97.0, 97.3, 103.3, 108.6), 'A4/C501_SYS_BUS_DAMP')
    for x in (97.6, 99.3, 101.0, 102.7):
        via(DAMP, x, 97.9, 0.8, 0.4)
    waermefalle('C501', 2, 1.0, 0.4)


def u1():
    BS, VS, MC, SYS, GN = 'BATT_SENSED_P', 'MAIN_VS', 'MAIN_COMMON', 'SYS_BUS_P', 'BATT_N'
    # --- A4-06: VS hinter 100 Ohm, Diode von MAIN_COMMON, Kondensator am Akkueingang
    weg(BS, 'In2', (60.24, 96.79), (61.52, 98.06))
    umbenennen(BS, VS, lambda x, y, l: 61.4 < x < 77.2 and 94.9 < y < 101.3)
    for r, n in (('U1', 22), ('C2', 2), ('C1', 1)):
        padnetz(r, n, VS)
    teil('R504', 59.6, 99.0, 0)
    bahn(BS, 'F', [(59.00, 96.91), (58.69, 97.40), (58.69, 99.00)])
    via(VS, 61.75, 99.00)
    bahn(VS, 'F', [(60.51, 99.00), (61.75, 99.00)])
    bahn(VS, 'In2', [(61.75, 99.00), (61.75, 98.29), (61.52, 98.06)])
    teil('D503', 81.0, 92.4, 90)
    bahn(VS, 'F', [(81.00, 93.80), (81.00, 95.95), (79.00, 97.95), (77.00, 97.95)], 0.4)
    teil('C504', 44.0, 92.6, 270)
    flaeche(GN, 'F', (42.9, 93.2, 45.1, 96.3), 'A4/C504_BATT_N')
    for x in (43.4, 44.7):
        via(GN, x, 95.8, 0.8, 0.4)
    # --- A4-07: Kondensator an MAIN_EN neben R29
    teil('C505', 62.9, 106.0, 90)
    bahn('MAIN_EN', 'F', [(65.00, 106.91), (62.90, 106.95)])
    bahn(GN, 'F', [(62.90, 105.05), (65.00, 105.09)], 0.5)
    # --- A4-09: zweite Vias an Pin 1, 2, 13, 15 und 24, zweiter Weg von Pin 15 zur Fläche MAIN_COMMON
    bahn(MC, 'F', [(66.82, 102.39), (65.55, 102.52)])
    via(MC, 74.50, 103.15)
    bahn(MC, 'F', [(73.57, 103.25), (74.50, 103.15)])
    bahn(MC, 'In2', [(73.76, 103.06), (74.50, 103.15)])
    bahn(MC, 'B', [(74.50, 103.15), (74.55, 102.27), (73.90, 101.60), (73.90, 90.50)], 0.6)
    via(SYS, 66.50, 100.75)
    bahn(SYS, 'In1', [(66.50, 100.75), (66.19, 100.40)])
    via(SYS, 67.50, 92.58)
    bahn(SYS, 'In1', [(66.71, 91.94), (67.50, 92.58)])
    via(SYS, 87.60, 92.58)
    bahn(SYS, 'In2', [(86.76, 92.58), (87.60, 92.58)])
    bahn(SYS, 'B', [(87.60, 92.58), (87.60, 90.50)], 0.4)
    via(GN, 72.90, 104.90)
    bahn(GN, 'F', [(72.05, 104.92), (72.90, 104.90)])
    via(GN, 63.10, 94.80)
    bahn(GN, 'F', [(63.00, 96.09), (63.10, 94.80)])
    DG = 'MAIN_DGATE'
    via(DG, 67.23, 101.57)
    bahn(DG, 'F', [(67.50, 101.75), (67.23, 101.57)])
    bahn(DG, 'In2', [(67.23, 101.57), (67.93, 100.86)])
    # --- Abstände 0,3 mm (Bahnen) und 0,5 mm (Lötflächen) an 42 V rund um U1
    CAP, HG = 'MAIN_CAP', 'MAIN_HGATE'
    wegwo(CAP, lambda x, y, l: l == 'F' and not (x > 69.2 and y > 101.05), vias=False)
    bahn(CAP, 'F', [(70.53, 95.00), (66.95, 95.00), (66.10, 95.85), (66.10, 98.75), (67.01, 99.66), (68.60, 99.66), (69.25, 100.31), (69.25, 101.10)])
    wegwo(SYS, lambda x, y, l: l == 'F' and 66.2 < x < 68.8 and 100.2 < y < 101.6, vias=False)
    bahn(SYS, 'F', [(66.27, 101.50), (67.61, 100.16), (68.25, 100.16), (68.75, 100.66), (68.75, 101.10)])
    versetze('C5', 74.0, 99.9)
    versetze('C4', 71.0, 98.8)
    schiebe_via(GN, (72.35, 97.43), (72.35, 97.25))
    schiebe_via(VS, (69.21, 97.48), (69.17, 97.48))
    schiebe_via(GN, (60.91, 94.60), (60.95, 94.60))
    OV = 'MAIN_OV'
    wegwo(OV, lambda x, y, l: l == 'F' and 59.9 < x < 67.5 and 102.9 < y < 104, vias=False)
    bahn(OV, 'F', [(60.00, 102.95), (61.12, 104.07), (62.90, 104.07), (63.17, 103.80), (67.44, 103.80), (67.50, 103.75)])
    weg(HG, 'F', (66.65, 89.41), (65.25, 88.01))
    weg(HG, 'F', (65.25, 88.01), (65.25, 86.39))
    schiebe_via(HG, (65.25, 86.39), (65.17, 86.47))
    bahn(HG, 'F', [(66.65, 89.41), (65.82, 89.41), (65.17, 88.76), (65.17, 86.47)])
    weg('Q3_G', 'F', (70.15, 89.41), (68.33, 87.59))
    wegwo('Q3_G', lambda x, y, l: l == 'F' and 66.6 < x < 68.4 and 87.5 < y < 87.7, vias=False)
    bahn('Q3_G', 'F', [(70.15, 89.41), (69.15, 89.41), (67.33, 87.59)])
    bahn('Q3_G', 'F', [(67.90, 87.59), (66.65, 87.59)], 0.3)
    via(DG, 84.60, 101.30)
    bahn(DG, 'In2', [(83.79, 101.50), (84.60, 101.30)])
    bahn(DG, 'In1', [(83.79, 101.50), (84.60, 101.30)])
    # --- A4-18: Messpunkte TP3 und TP4 über 10 kOhm, frei von fremden Lötflächen
    KN, KP = 'MAIN_KELVIN_N', 'MAIN_KELVIN_P'
    weg(KN, 'In2', (49.00, 92.85), (49.00, 91.90))
    weg(KN, 'F', (49.00, 90.80), (49.00, 91.90))
    wegvia(KN, 49.00, 91.90)
    weg(KP, 'In2', (49.00, 93.50), (49.00, 95.10))
    weg(KP, 'F', (49.00, 96.00), (49.00, 95.10))
    wegvia(KP, 49.00, 95.10)
    padnetz('TP3', 1, KP + '_TP')
    padnetz('TP4', 1, KN + '_TP')
    versetze('TP3', 48.6, 101.4)
    teil('R522', 48.6, 97.2, 270)
    via(KP, 48.60, 94.00)
    bahn(KP, 'In2', [(48.60, 94.00), (48.60, 93.50)])
    bahn(KP, 'F', [(48.60, 94.00), (48.60, 96.29)])
    bahn(KP + '_TP', 'F', [(48.60, 98.11), (48.60, 101.40)])
    versetze('TP4', 39.6, 101.4)
    teil('R523', 39.6, 97.2, 270)
    via(KN, 39.60, 92.40)
    bahn(KN, 'In2', [(39.60, 92.40), (39.60, 92.85)])
    bahn(KN, 'F', [(39.60, 92.40), (39.60, 96.29)])
    bahn(KN + '_TP', 'F', [(39.60, 98.11), (39.60, 101.40)])


def efuse():
    GN, SYS = 'BATT_N', 'SYS_BUS_P'
    # A4-04: Schutzdioden unmittelbar an den Zuleitungen von U3 und U4
    teil('D501', 34.6, 162.6, 180)
    flaeche(GN, 'F', (28.8, 160.4, 35.6, 167.4), 'A4/D501_BATT_N')
    for x, y in ((29.6, 163.0), (29.6, 164.35), (29.6, 165.7), (30.95, 165.7), (32.3, 165.7), (33.65, 165.7)):
        via(GN, x, y, 0.8, 0.4)
    teil('D502', 93.6, 158.1, 90)
    flaeche(GN, 'F', (89.8, 154.5, 97.5, 159.7), 'A4/D502_BATT_N')
    flaeche(GN, 'In2', (89.6, 154.3, 97.7, 160.5), 'A4/D502_BATT_N_INNEN', abst=0.3, mind=0.5, pr=9)
    for x in (90.4, 96.8):
        for y in (155.6, 158.9):
            via(GN, x, y, 0.8, 0.4)
    # Eingangskondensatoren C21 und C26 umdrehen: Plus kurz und breit an die Zuleitung, Minus mit zwei Vias
    wegwo(SYS, lambda x, y, l: l == 'F' and 33.9 < x < 36.3 and 165.7 < y < 169.1, vias=False)
    wegwo(GN, lambda x, y, l: l == 'F' and 35.8 < x < 36.6 and 168.9 < y < 170.7, vias=False)
    versetze('C21', 35.0, 169.0, 180)
    bahn(SYS, 'F', [(35.95, 169.00), (37.80, 169.00)], 1.0)
    via(GN, 33.00, 168.60)
    via(GN, 34.05, 170.50)
    bahn(GN, 'F', [(33.00, 168.60), (34.05, 169.00), (34.05, 170.50)], 0.5)
    wegwo(SYS, lambda x, y, l: l == 'F' and 83.9 < x < 85.3 and 165.9 < y < 169.1, vias=False)
    wegwo(GN, lambda x, y, l: l == 'F' and 84.6 < x < 86.1 and 168.9 < y < 171.1, vias=False)
    versetze('C26', 85.0, 169.0, 180)
    bahn(SYS, 'F', [(85.95, 169.00), (87.30, 169.00)], 1.0)
    via(GN, 83.00, 168.60)
    bahn(GN, 'F', [(83.00, 168.60), (84.05, 169.00), (84.05, 170.32), (84.74, 171.01)], 0.5)
    # A4-21: je fünf weitere Vias in den Kühlflächen, eigener Masseweg für Pin 8
    for cx, xs, r in ((40.0, (39.0, 40.0, 41.0), 'U3'), (90.0, (89.0, 89.8, 90.6), 'U4')):
        neu = [via(GN, x, 174.95, gruppe=False) for x in xs] + [via(GN, x, 175.9, gruppe=False) for x in (xs[0], xs[2])]
        alt = [t for t in P.b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() == GN and _nah(t.GetPosition(), (cx, 176.0), 0.05)]
        for v in neu:
            v.SetBackPluggingMode(pcbnew.PLUGGING_MODE_PLUGGED)
        for v in alt:                                # bei U3 war das mittlere Via 0,8/0,4 mm groß
            P.rm(v)
        neu.append(via(GN, cx, 176.0, gruppe=False))
        neu[-1].SetBackPluggingMode(pcbnew.PLUGGING_MODE_PLUGGED)
        gruppe(EFUSE_EP, neu)
    via(GN, 88.42, 179.165)
    bahn(GN, 'F', [(89.25, 177.96), (89.25, 178.42), (88.85, 178.82), (88.42, 179.165)])
    via(GN, 38.45, 179.19)
    # Messpunkte TP37 und TP39 und die Zuleitung von U3 halten 0,5 mm Abstand
    for ref, net, (x, y) in (('TP37', 'PC_EFUSE_FAULT_N', (35.0, 175.0)), ('TP39', 'LOGIC_EFUSE_FAULT_N', (85.0, 175.0))):
        versetze(ref, x - 0.2, y)
        punkt(net, 'F', (x, y), (x - 0.2, y))
    for y in (173.00, 174.75, 175.25, 176.75):
        punkt(SYS, 'F', (36.80, y), (36.72, y))
    # A4-18: TP12 über die breite Zuleitung setzen, weg vom Überspannungsteiler von U4
    LB = 'LOGIC_BUCK_IN_P'
    wegwo(LB, lambda x, y, l: 73.9 < x < 76.2 and 175.9 < y < 188.1)
    versetze('TP12', 91.4, 190.9)
    via(LB, 93.20, 190.90, 0.8, 0.4)
    bahn(LB, 'F', [(93.20, 190.90), (91.40, 190.90)], 0.8)


def freistellung(lage, x0, y0, x1, y1, name):
    """Rechteck ohne Flächenfüllung auf einer Lage; Bahnen und Vias bleiben erlaubt."""
    z = pcbnew.ZONE(P.b)
    z.SetIsRuleArea(True)
    z.SetLayer(LAY[lage])
    z.SetZoneName(name)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    o = z.Outline()
    o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(MM(x), MM(y))
    P.b.Add(z)


def footprint_aendern(name, refs, aendern, lib='PMU_RevA'):
    """Dieselbe Änderung am Footprint der Projektbibliothek und an den Bauteilen der Platine."""
    pfad = os.path.join(P.dir, 'libraries', lib + '.pretty')
    f = pcbnew.FootprintLoad(pfad, name)
    aendern(f)
    pcbnew.FootprintSave(pfad, f)
    for r in refs:
        aendern(P.fp(r))


def bauformen():
    """A4-21, A4-22, A4-24: Messflächen von RSH1/RSH2 auf Herstellermaß, Lötpaste der PTVS1 in vier Fenstern, Umriss und Punkt an
    ihrem Anschluss 1, Flächen der Netzbrücken 0,1 mm überlappend."""
    def rsh(f):
        for q in f.Pads():
            if q.GetNumber() in ('2', '3'):
                q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(q.GetSize().x, MM(0.90)))
                x = q.GetFPRelativePosition().x
                q.SetFPRelativePosition(pcbnew.VECTOR2I(x, MM(-3.20)))
    footprint_aendern('CSS4J_4026_Kelvin', ['RSH1', 'RSH2'], rsh)

    def ptvs(f):
        gross = [q for q in f.Pads() if q.GetNumber() == '2'][0]
        ls = gross.GetLayerSet()
        ls.RemoveLayer(pcbnew.F_Paste)
        gross.SetLayerSet(ls)
        c, w, h = gross.GetFPRelativePosition(), mm(gross.GetSize().x), mm(gross.GetSize().y)
        bw, bh = round((w - 0.35) / 2 - 0.1, 2), round((h - 0.35) / 2 - 0.1, 2)      # vier Fenster, rund 80 % Deckung
        for sx in (-1, 1):
            for sy in (-1, 1):
                q = pcbnew.PAD(f)
                q.SetNumber('')
                q.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
                q.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
                q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(bw), MM(bh)))
                l2 = pcbnew.LSET()
                l2.AddLayer(pcbnew.F_Paste)
                q.SetLayerSet(l2)
                q.SetOrientation(f.GetOrientation())
                f.Add(q)
                q.SetFPRelativePosition(pcbnew.VECTOR2I(c.x + MM(sx * (bw + 0.35) / 2), c.y + MM(sy * (bh + 0.35) / 2)))
        # Umriss an den Längsseiten und Punkt vor Anschluss 1: Um 180 Grad gedreht schlösse die große Fläche beide Netze kurz
        def ort(x, y):
            v = pcbnew.VECTOR2I(*[int(round(k * 1e6)) for k in rot(x, y, f.GetOrientationDegrees())])
            return pcbnew.VECTOR2I(v.x + f.GetPosition().x, v.y + f.GetPosition().y)
        for y in (-3.25, 3.25):
            g = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_SEGMENT)
            g.SetStart(ort(-4.05, y))
            g.SetEnd(ort(4.05, y))
            g.SetWidth(MM(0.15))
            g.SetLayer(pcbnew.F_SilkS)
            f.Add(g)
        g = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_CIRCLE)
        g.SetCenter(ort(-5.0, 0))
        g.SetEnd(ort(-4.65, 0))
        g.SetFilled(True)
        g.SetWidth(MM(0.15))
        g.SetLayer(pcbnew.F_SilkS)
        f.Add(g)
    footprint_aendern('PTVS1_DFN8x6', ['D1', 'D2'], ptvs)
    for g in list(P.b.GetDrawings()):                # einzelne Punkte an D1 und D2 aus A3, jetzt Teil der Bauform
        if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() == pcbnew.F_SilkS and g.GetShape() == pcbnew.SHAPE_T_CIRCLE and \
                any(_nah(g.GetCenter(), q, 0.3) for q in ((35.0, 64.7), (108.0, 90.3))):
            P.rm(g)

    def nt(f):
        for q in f.Pads():
            if q.GetNumber() == '1' and mm(q.GetSize().x) > 9:
                q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(10.1), MM(10.0)))
                q.SetOffset(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(0.05), 0))
    nts = [f.GetReference() for f in P.b.GetFootprints() if f.GetFPID().GetLibItemName().c_str() == 'NetTie_Power_2_Via']
    footprint_aendern('NetTie_Power_2_Via', nts, nt)
    P.log.append(f'Netzbrücken mit Überlappung: {sorted(nts)}')


def d1():
    # A4-21: Schutzdiode am Akkueingang: 16 statt 4 Vias nach Minus, breite Plusseite, keine Logikmasse darunter auf In1
    flaeche('BATT_N', 'F', (25.0, 68.4, 31.4, 76.0), 'A4/D1_BATT_N')
    for x in (25.9, 27.3, 28.7, 30.1):
        for y in (70.4, 72.2, 74.0):
            via('BATT_N', x, y, 0.8, 0.4)
    flaeche('BATT_FUSED_P', 'F', (23.0, 60.0, 30.9, 67.8), 'A4/D1_BATT_FUSED_P')
    freistellung('In1', 22.6, 60.0, 38.6, 76.4, 'A4/D1_ohne_Logikmasse')
    # Dauerversorgung: Widerstand R200 an den Anfang der Leitung, dahinter genügt eine schmale strombegrenzte Bahn
    BS, AM = 'BATT_SENSED_P', 'AON_FEED_MID'
    n = 0
    for t in [t for t in P.b.GetTracks() if t.GetNetname() == BS and t.GetClass() != 'PCB_VIA' and mm(t.GetWidth()) > 3.9]:
        P.rm(t)
        n += 1
    if n != 5:
        raise SystemExit(f'Dauerversorgung: {n} statt 5 Stücke gefunden')
    wegwo(BS, lambda x, y, l: 21.9 < x < 26.8 and 191 < y < 195)
    wegwo(AM, lambda x, y, l: y < 194)
    weg(AM, 'F', (20.00, 193.50), (20.00, 199.50))
    versetze('R200', 37.0, 28.0, 180)
    via(AM, 33.10, 28.00)
    bahn(AM, 'F', [(34.69, 28.00), (33.10, 28.00)], 0.5)
    bahn(AM, 'In1', [(33.10, 28.00), (6.00, 28.00), (4.00, 30.00), (4.00, 197.00), (6.00, 199.00), (19.70, 199.00)], 0.5)
    via(AM, 19.70, 199.00)
    bahn(AM, 'F', [(19.70, 199.00), (20.00, 199.50)])


def zone(name):
    z = [z for z in P.b.Zones() if z.GetZoneName() == name]
    if len(z) != 1:
        raise SystemExit(f'Fläche {name}: {len(z)} gefunden')
    return z[0]


def umriss(name, pts):
    """Umriss einer vorhandenen Fläche neu setzen."""
    o = zone(name).Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(x), MM(y))


def chopper():
    MB, CI, V10, GT, CD, CN = 'MOTION_BUS_P', 'CHOP_IN', 'CHOP_10V', 'CHOP_GATE', 'CHOP_DRAIN', 'CHOPPER_N'
    # --- A4-08: U30 über Diode D504 versorgt, C300 in 1210, D64 entfallen; alles auf F.Cu ohne Vias
    wegwo(V10, lambda x, y, l: l == 'F' and 218 < x < 219.6 and 159.9 < y < 161.6, vias=False)
    wegwo(MB, lambda x, y, l: 216.6 < x < 223.2 and 160.15 < y < 169.3 and l in ('In1', 'In2'))
    for x, y in ((217.42, 167.80), (223.09, 169.18)):
        wegvia(MB, x, y)
    wegwo(MB, lambda x, y, l: l == 'F' and 220.6 < x < 224.6 and 167.4 < y < 172.1, vias=False)
    alt = P.fp('C300')
    refpos, path = alt.Reference().GetPosition(), alt.GetPath().AsString()
    P.rm(alt)
    wert = {r: (w, m, u) for r, w, m, u, _ in S4.WERTE}['C300']
    f = P.add_fp('Capacitor_SMD', 'C_1210_3225Metric', 'C300', wert[0], 224.5, 166.0, rot=90, nets={'1': CI, '2': 'CHOP_GND'},
                 fields={'Datasheet': wert[2], 'MPN': wert[1], 'rev_a_engineering_prototype': 'true', 'rev_b_production': 'false'})
    f.SetPath(pcbnew.KIID_PATH(path))
    f.Reference().SetPosition(refpos)
    for n in (5, 8):
        padnetz('U30', n, CI)
    teil('D504', 218.5, 160.0, 180)
    bahn(CI, 'F', [(219.55, 160.00), (219.90, 160.35), (219.90, 167.20), (221.75, 169.05), (223.00, 167.80), (224.50, 167.47)], 0.3)
    bahn(CI, 'F', [(221.75, 169.05), (221.75, 171.66), (221.43, 171.97), (220.70, 171.97)])
    bahn(CI, 'F', [(221.75, 169.70), (221.43, 170.03), (220.70, 170.03)])
    # überflüssige Bahn MOTION_BUS_P unter dem Gate-Treiber U33
    wegwo(MB, lambda x, y, l: l == 'In1' and 220 < x < 246.8 and 158.1 < y < 159.1, vias=False)
    wegvia(MB, 246.66, 159.00)
    # --- A4-20/21: Hysterese R305, R306, R331 und Stützkondensator C304 unmittelbar an U32
    H1, H2, SE = 'CHOP_HYS_MID', 'CHOP_HYS_MID2', 'CHOP_SENSE'
    wegwo(H1, lambda x, y, l: True)
    wegwo(H2, lambda x, y, l: True)
    wegwo(SE, lambda x, y, l: l == 'F' and 178.4 < x < 182.6 and 161 < y < 169, vias=False)
    versetze('R331', 179.9, 164.6, 270)      # Pin 1 (HYS_MID2) oben, Pin 2 (CHOP_SENSE) unten
    versetze('R306', 178.6, 161.0, 0)        # Pin 1 (HYS_MID) links
    versetze('R305', 175.4, 163.6, 0)        # Pin 1 (CHOP_GATE) links
    bahn(SE, 'F', [(179.90, 165.51), (178.51, 166.90), (178.51, 168.90)])
    bahn(H2, 'F', [(179.51, 161.00), (179.90, 161.80), (179.90, 163.69)])
    bahn(H1, 'F', [(176.31, 163.60), (177.69, 162.22), (177.69, 161.00)])
    weg(GT, 'In2', (161.50, 166.75), (226.03, 166.75))
    bahn(GT, 'In2', [(161.50, 166.75), (205.20, 166.75), (205.90, 166.05), (207.10, 166.05), (207.80, 166.75), (226.03, 166.75)], 0.25)
    via(GT, 173.20, 163.60)
    bahn(GT, 'F', [(173.20, 163.60), (174.49, 163.60)])
    bahn(GT, 'In2', [(173.20, 163.60), (173.20, 166.75)], 0.25)
    weg(V10, 'F', (174.72, 183.00), (171.73, 186.00))
    weg(V10, 'F', (171.73, 186.00), (170.71, 186.00))
    wegwo('CHOP_GND', lambda x, y, l: 176.2 < x < 178.5 and 182.5 < y < 183.1)
    versetze('C304', 170.0, 173.8, 180)      # Pin 1 (10 V) rechts
    bahn(V10, 'F', [(170.78, 173.80), (171.40, 173.18), (171.40, 171.91)])
    via('CHOP_GND', 168.40, 173.80)
    bahn('CHOP_GND', 'F', [(169.22, 173.80), (168.40, 173.80)])
    # --- A4-21: Rückleiter des Choppers ohne Engstelle, Plus der Elkos auf In2 statt unter den Bechern
    umriss('A2/CHOPPER_RETURN', [(129, 155), (264, 155), (264, 216), (220, 216), (220, 209), (249, 209), (249, 197), (221, 197), (221, 188),
                                 (249, 188), (249, 184), (226, 184), (226, 165), (117, 165), (117, 133), (129, 133)])
    umriss('A2/CHOPPER_DRAIN_HEATSINK', [(221, 177), (248, 177), (248, 154), (272, 154), (272, 157.5), (252, 157.5), (252, 181), (250, 181), (250, 185),
                                         (247.7, 186.5), (247.7, 200), (250, 202), (250, 209), (221, 209)])
    for n in ('A2/CHOPPER_POSITIVE_1', 'A2/CHOPPER_POSITIVE_2'):
        P.rm(zone(n))
    versetze('C312', 259.25, 178.0)
    flaeche(MB, 'In2', (256.6, 175.6, 278.0, 180.4), 'A4/C312_MOTION_BUS_P', abst=0.4, mind=0.5, pr=66)
    umriss('A2/D63_R332_POSITIVE_COUPLER', [(228, 202.5), (252, 202.5), (252, 193), (278, 193), (278, 197.4), (258, 197.4), (258, 208), (255, 208), (255, 213.2),
                                            (250, 213.2), (250, 208), (228, 208)])
    for y in (210.6, 211.7, 212.8):
        via(MB, 254.2, y, 0.8, 0.4)
    # dünne Doppelverbindung CHOPPER_N unter dem Becher von C313 entfällt (D60 und C313 hängen breit an B.Cu)
    wegwo(CN, lambda x, y, l: 254.9 < x < 258.8 and 189.9 < y < 208.9)
    for n in ('A3/KLEBER_C312',):
        umriss(n, [(248.4, 171.0), (252.4, 171.0), (252.4, 180.0), (248.4, 180.0)])
    # Handlötstellen: mehr Abstand der Flächen zu Pins, an denen eine Brücke eine Schutzfunktion aufhebt
    for r, n, a in (('D63', 1, 0.8), ('C3', 1, 0.9), ('C10', 1, 0.9)):
        for q in P.fp(r).Pads():
            if q.GetNumber() == str(n):
                q.SetLocalClearance(MM(a))
    # --- A4-22: Bohrungen 0,30 statt 0,20 mm in den Masseflächen von U30 und U10; zwei Löcher in der Lötfläche von U30 entfallen
    def u30(f):
        for q in list(f.Pads()):
            if q.GetDrillSize().x and abs(mm(q.GetDrillSize().x) - 0.2) < 0.01:
                if abs(q.GetFPRelativePosition().y) < MM(0.5):
                    f.Remove(q)
                    P._trash.append(q)
                    continue
                q.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))
                q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(0.6), MM(0.6)))
    footprint_aendern('Texas_DGN0008B_VSSOP-8-1EP_3x3mm_P0.65mm_EP2x3mm_Mask1.88x1.98mm_ThermalVias', ['U30'], u30, 'Package_SO')

    def u10(f):
        for q in f.Pads():
            if q.GetDrillSize().x and abs(mm(q.GetDrillSize().x) - 0.2) < 0.01:
                q.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))
    footprint_aendern('ESP32-S3-WROOM-1', ['U10'], u10, 'RF_Module')


def schiene():
    """A4-21: Randschiene MOTION_BUS_P für Fahrantrieb, Lift und Chopper innen auf 6,4 mm verbreitern (F.Cu und B.Cu)."""
    pts = [(261, 27), (278, 27), (278, 162), (267.8, 162), (267.8, 158), (275, 158), (275, 154), (271.6, 154), (271.6, 136), (267.8, 136), (267.8, 132),
           (271.6, 132), (271.6, 110), (267.8, 110), (267.8, 106), (271.6, 106), (271.6, 33.4), (261, 33.4)]
    n = 0
    for z in P.b.Zones():
        if z.GetZoneName() == 'A2/MOTION_EDGE_SPINE':
            o = z.Outline()
            o.RemoveAllContours()
            o.NewOutline()
            for x, y in pts:
                o.Append(MM(x), MM(y))
            n += 1
    if n != 2:
        raise SystemExit(f'Randschiene: {n} statt 2 Flächen')


def linienzug(net, lage, bedingung, pts, w=0.2):
    """Alle Bahnen des Netzes auf der Lage in dem Bereich durch einen neuen Linienzug ersetzen."""
    if not wegwo(net, lambda x, y, l: l == lage and bedingung(x, y), vias=False):
        raise SystemExit(f'{net} {lage}: nichts ersetzt')
    bahn(net, lage, pts, w)


def abstaende():
    """A4-23: enge Stellen an 42 V auf 0,5 mm (Lötflächen) und 0,3 mm (Bahnen unter Lack) bringen."""
    SYS, GN = 'SYS_BUS_P', 'LOGIC_GND'
    # Teiler und Fühlerleitungen neben den eFuses
    linienzug('LOGIC_UVLO', 'F', lambda x, y: 81.9 < x < 88.1 and 175.8 < y < 177.6,
              [(82.02, 175.91), (82.45, 176.34), (84.15, 176.34), (85.36, 177.55), (87.73, 177.55), (88.04, 177.25)])
    schiebe_via('LOGIC_EFUSE_FAULT_N', (85.87, 176.63), (85.65, 176.63))
    for y in (170.50, 173.26, 174.75, 175.25, 176.75):
        punkt(SYS, 'F', (86.80, y), (86.72, y))
    linienzug('PC_UVLO', 'F', lambda x, y: x < 31.1 and 170 < y < 176 and not (x > 29.9 and 173.2 < y < 175.9), [(27.00, 170.09), (28.60, 170.09), (29.90, 171.39), (29.90, 172.85), (30.32, 173.27)])
    schiebe_via('PC_UVLO', (36.41, 177.69), (36.36, 177.73))
    linienzug('PC_SHDN', 'F', lambda x, y: x < 35.3 and 184 < y < 187.5 and not (y < 186 and x > 23.2),
              [(24.00, 184.09), (23.10, 184.09), (22.65, 184.54), (22.65, 187.10), (23.10, 187.55), (30.16, 187.55), (30.55, 187.16), (35.28, 187.16)])
    linienzug(SYS, 'F', lambda x, y: x < 31.2 and 185 < y < 187, [(24.00, 185.91), (25.13, 187.04), (29.21, 187.04), (31.16, 185.09)])
    linienzug('LOGIC_SHDN', 'F', lambda x, y: 73.9 < x < 78.1 and 184 < y < 186, [(74.00, 184.09), (75.00, 184.09), (76.82, 185.91), (78.00, 185.91)])
    linienzug(SYS, 'F', lambda x, y: 72.3 < x < 74.1 and 185 < y < 186, [(72.32, 185.09), (72.43, 185.20), (73.20, 185.20), (74.00, 185.91)])
    linienzug('LOGIC_EFUSE_PGOOD', 'F', lambda x, y: x > 94.9, [(94.95, 175.75), (95.51, 175.75), (97.96, 173.30), (97.96, 171.71), (97.25, 171.00)])
    # Messwiderstände und Gate-Widerstände
    schiebe_via('MOTION_SENSED_P', (130.90, 47.70), (131.05, 47.90))
    schiebe_via('BATT_SENSED_P', (40.90, 47.80), (41.05, 48.00))
    for q, alt, neu, ys in (('Q4_G', 82.10, 81.97, (20.59, 22.41, 25.00)), ('Q5_G', 82.10, 81.97, (45.59, 47.35, 50.00)), ('Q6_G', 82.10, 81.97, (70.59, 72.41, 75.00)),
                            ('Q9_G', 177.10, 176.97, (25.59, 27.35, 30.00)), ('Q10_G', 177.10, 176.97, (60.59, 62.41, 65.00))):
        for y in ys:
            punkt(q, 'F', (alt, y), (neu, y))
    schiebe_via('MAIN_DGATE', (83.54, 73.62), (83.48, 73.52))
    HG = 'MAIN_HGATE'
    linienzug(HG, 'F', lambda x, y: 65 < x < 66.7 and 62.8 < y < 64.5, [(66.65, 64.41), (65.82, 64.41), (65.12, 63.71), (65.12, 62.86)])
    schiebe_via(HG, (65.19, 62.86), (65.12, 62.86))
    # Strommessung U11 und 3,3 V daneben
    versetze('C206', 35.5, 81.0)
    linienzug('INA_VBUS', 'F', lambda x, y: 32.0 < x < 40.2 and 79.9 < y < 83.1 and not (x > 36.0 and x < 36.1),
              [(32.10, 80.00), (33.45, 80.00), (33.45, 82.05), (34.47, 83.07), (36.05, 83.07), (36.60, 83.07), (38.67, 81.00), (40.09, 81.00)])
    schiebe_via(GN, (43.14, 80.23), (43.24, 80.20))
    n = wegwo(GN, lambda x, y, l: (l == 'In2' and 30.1 < x < 33.9 and 78.2 < y < 79.5) or (l == 'In1' and 33.7 < x < 35.1 and 78.2 < y < 78.3))
    wegvia(GN, 33.78, 78.27)
    P.log.append(f'U11: {n} überflüssige Stücke LOGIC_GND entfernt (In1 ist dort Massefläche)')
    linienzug('AON_LDO_IN', 'F', lambda x, y: x < 29 and 193.9 < y < 198.8, [(28.95, 194.00), (28.95, 194.10), (24.36, 198.69), (22.00, 198.69)])
    # Unterspannungs-Latch
    schiebe_via(SYS, (201.89, 96.06), (201.85, 96.40))
    linienzug(SYS, 'F', lambda x, y: 201.8 < x < 203.1 and 96 < y < 97, [(201.85, 96.40), (202.30, 96.40), (203.00, 96.91)])
    # Temperaturdiode Q11, Fühlerleitungen und 3,3 V in der Mitte zwischen den Vias der Leistungsflächen
    linienzug('MOTION_TEMP_DIODE', 'F', lambda x, y: 167.7 < x < 174.1 and 75 < y < 78.9, [(174.06, 75.05), (174.06, 75.24), (170.52, 78.78), (167.78, 78.78)])
    linienzug('V3V3', 'F', lambda x, y: 68 < x < 73.2 and 58.2 < y < 59.2, [(73.09, 59.00), (72.09, 58.00), (69.18, 58.00), (68.02, 59.16)])
    linienzug('TEMP_MAIN_ADC', 'In1', lambda x, y: 74.6 < x < 90.1 and 60.3 < y < 108.7,
              [(74.71, 60.34), (76.00, 61.63), (76.00, 67.60), (76.40, 68.00), (79.60, 68.00), (80.00, 68.40), (80.00, 100.20), (88.39, 108.59), (90.00, 108.59)])
    schiebe_via('TEMP_MOTION_ADC', (167.92, 74.08), (168.00, 74.08))
    punkt('TEMP_MOTION_ADC', 'In1', (167.92, 79.76), (168.00, 79.76))
    # Spannungsteiler R250 an den Rand der Fläche SYS_BUS_P: kein Via und keine Lötfläche an 42 V mehr neben den Einschaltleitungen
    wegwo(SYS, lambda x, y, l: 111.9 < x < 117.1 and 153.6 < y < 158.6)
    linienzug('SYS_DIV_MID', 'F', lambda x, y: 115.5 < x < 117.1 and 155 < y < 162, [(117.00, 161.91), (117.00, 163.11), (116.21, 163.90)])
    versetze('R250', 115.3, 163.9, 0)
    # MAIN_EN nicht mehr unter SYS_BUS_P führen: auf In1 zwischen den Vias der Rückleitung, dann am Rand der Fläche auf B.Cu
    ME = 'MAIN_EN'
    wegwo(ME, lambda x, y, l: x > 100 and y > 118.2)
    weg(ME, 'In2', (124.36, 118.30), (68.01, 118.30))
    via(ME, 100.00, 118.30)
    bahn(ME, 'In2', [(68.01, 118.30), (100.00, 118.30)])
    bahn(ME, 'In1', [(100.00, 118.30), (100.00, 154.90)])
    via(ME, 100.00, 154.90)
    bahn(ME, 'B', [(100.00, 154.90), (119.54, 154.90), (120.90, 156.26)])
    via(ME, 120.90, 156.26)
    bahn(ME, 'F', [(120.90, 156.26), (119.12, 156.26)])


if __name__ == '__main__':
    if not TEILE:
        sys.exit(__doc__)
    for t in TEILE:
        globals()[t]()
    fertig()
