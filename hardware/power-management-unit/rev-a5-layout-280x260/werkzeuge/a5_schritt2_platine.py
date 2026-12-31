#!/usr/bin/env python3
"""A5 Schritt 2: der Schalter für Räder und Lift auf der Leiterplatte.

Aufruf:  /usr/bin/python3 a5_schritt2_platine.py <kicad-ordner> <teil> [<teil> ...]     in dieser Reihenfolge, jeder Teil einmal

  leistung   Flächen umhängen, Messwiderstand, Transistor, Stützkondensatoren, Freilauf; Weg zu J7 und J8
  treiber    U601 mit Strommessung, Gate-Beschaltung und Zeitgliedern im Streifen zwischen MOTION_BUS_P und der Rückleitung des linken Arms
  logik      Freigabe U602, Messung und Rückmeldung beim ESP32
  leitungen  Verbindungen zwischen Treiber, Freigabe und ESP32

Danach folgt a5_schritt3_abschluss.py.
Maße in mm ab der linken oberen Ecke. Der Strom läuft: MOTION_BUS_P (oben) -> RSH3 -> Q601 -> 30 Vias -> In1 und In2 unter der
Rückleitung des linken Arms hindurch -> 40 Vias -> rechter Rand auf Oberseite, In1 und In2 -> J7 und J8. J12 und der Bremschopper hängen am
rechten Rand an der Unterseite.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a5_bauteil_hilfen import *  # noqa: E402,F401,F403
from a5_bauteil_hilfen import P, S5, zone, umriss, viafeld, BEZUG, gruppe  # noqa: E402,F401

TEILE = sys.argv[2:]
BUS, ZW, SEN, GND, LOG = 'MOTION_BUS_P', 'DRIVE_BUS_P', 'DRIVE_SENSED_P', 'BATT_N', 'LOGIC_GND'
KP, KN, CP, CN, CS, IS = 'DRIVE_KELVIN_P', 'DRIVE_KELVIN_N', 'DRIVE_CSP_F', 'DRIVE_CSN_F', 'DRIVE_CS_P', 'DRIVE_ISCP'
GD, G, RC, PU, BST, VS = 'DRIVE_GATE_DRIVE', 'Q601_G', 'DRIVE_GATE_RC', 'DRIVE_PU', 'DRIVE_BST', 'DRIVE_VS'


def werte():
    for ref, value, mpn, url, _ in S5.WERTE:
        f = P.fp(ref)
        f.SetValue(value)
        f.SetField('MPN', mpn)
        f.SetField('Datasheet', url)


def kuehlung():
    """U3 trägt seit A5-07 dauernd bis 4,8 A und gibt dann 1,2 W ab. 16 statt 6 Bohrungen führen die Wärme aus seiner Kühlfläche auf In2; die
    Meldeleitung, die dort die dritte Reihe versperrte, macht einen Bogen darum."""
    F = 'PC_EFUSE_FAULT_N'
    weg(F, 'In2', (34.119, 176.704), (42.651, 176.704))
    weg(F, 'In2', (42.651, 176.704), (43.464, 177.518))
    bahn(F, 'In2', [(34.119, 176.704), (36.604, 176.704), (37.85, 177.95), (43.032, 177.95), (43.464, 177.518)])
    for x, y in ((39.0, 174.95), (40.0, 174.95), (41.0, 174.95), (39.0, 175.9), (40.0, 176.0), (41.0, 175.9)):
        wegvia('BATT_N', x, y)
    neu = [via('BATT_N', 38.95 + 0.7 * i, 174.95 + 0.7 * k, gruppe=False) for i in range(4) for k in range(4)]
    for v in neu:
        v.SetBackPluggingMode(pcbnew.PLUGGING_MODE_PLUGGED)      # wie bei A4: von hinten verschlossen, damit kein Lot abfließt
    gruppe(EFUSE_EP, neu)


def leistung():
    for ref in ('J7', 'J8'):
        padnetz(ref, 1, ZW)
    # --- vorhandene Flächen von MOTION_BUS_P zurücknehmen
    umriss(zone('A2/MOTION_LOCAL')['F'], [(181.1, 17), (219, 17), (219, 73.2), (213, 73.2), (213, 92), (181.1, 92)])
    rand = zone('A2/MOTION_EDGE_SPINE')
    umriss(rand['F'], [(261, 27), (278, 27), (278, 57), (271.6, 57), (271.6, 33.4), (261, 33.4)])
    umriss(rand['B'], [(261, 27), (278, 27), (278, 162), (267.8, 162), (267.8, 158), (271.6, 158), (271.6, 153.6), (259.6, 153.6), (259.6, 90), (271.6, 90), (271.6, 33.4), (261, 33.4)])
    flaeche(BUS, 'F', (267.8, 158, 278, 162), 'A5/J12_MOTION_BUS_P', abst=0.5)
    umriss(zone('A2/MOTION_AUXILIARY_SPINE')['In2'],
           [(278, 218), (275, 218), (275, 162.5), (163, 162.5), (163, 160), (122, 160), (122, 182.01), (115.95, 182.01), (115.95, 178.01), (118, 178.01),
            (118, 156), (163, 156), (163, 154.5), (278, 154.5)])
    # --- Messwiderstand und Transistor untereinander, Strom von oben nach unten
    teil('RSH3', 229.6, 43.6, 270)
    teil('Q601', 228.2, 57.4, 0)
    sens = [(225.6, 46.0), (231.8, 46.0), (231.8, 50.7), (234.4, 50.7), (234.4, 61.4), (222.1, 61.4), (222.1, 50.4), (225.6, 50.4)]
    flaeche(SEN, 'F', sens, 'A5/DRIVE_SENSED_P_F', abst=0.5)
    flaeche(SEN, 'B', (222.1, 49.0, 232.6, 61.4), 'A5/DRIVE_SENSED_P_B', abst=0.5)     # nur zum Verteilen der Wärme
    viafeld(SEN, [226.4 + 1.3 * i for i in range(5)], [49.75])
    # --- Stützkondensatoren am rechten Rand von MOTION_BUS_P
    for i, y in enumerate((38.3, 41.7, 45.1, 48.5), 1):
        teil(f'C60{i}', 219.85, y, 0)
        viafeld(GND, [223.15], [y - 0.7, y + 0.7])
    flaeche(GND, 'F', (220.4, 36.3, 224.0, 50.4), 'A5/C601_C604_BATT_N', abst=0.5)
    # --- Zweig hinter dem Transistor: Vias, Innenlage In2, rechter Rand
    flaeche(ZW, 'F', [(224.4, 61.95), (234.4, 61.95), (234.4, 73.6), (224.9, 73.6), (224.9, 64.5), (224.4, 64.5)], 'A5/DRIVE_BUS_P_Q601', abst=0.5)
    viafeld(ZW, [225.8 + 1.4 * i for i in range(6)], [65.4 + 1.4 * i for i in range(5)])
    # Innenlagen: quer unter der Rückleitung hindurch, dann am rechten Rand hinunter bis J8, mit einem Finger an J7.1. Auf In2 bleibt links neben
    # dem Streifen die Minusfläche für D601, R601 und C605; auf In1 liegt dort nur LOGIC_GND als Bezugsfläche.
    links, rechts = [(236, 74.4), (234.6, 72.2), (224.9, 72.2), (224.9, 64.6), (236, 64.6), (242.5, 58.1)], [(278, 58.1), (278, 136.6), (273.6, 136.6), (273.6, 110.5), (266.9, 110.5), (266.9, 105.5)]
    flaeche(ZW, 'In1', links + rechts + [(269, 105.5), (269, 74.4)], 'A5/DRIVE_BUS_P_In1', abst=0.4)
    flaeche(ZW, 'In2', links + rechts + [(272, 105.5), (272, 66.4), (262.6, 66.4), (262.6, 74.4)], 'A5/DRIVE_BUS_P_In2', abst=0.4)
    viafeld(ZW, [274.4, 275.8, 277.2], [133.2, 134.6])
    viafeld(ZW, [257.0 + 1.4 * i for i in range(4)], [59.4 + 1.4 * i for i in range(10)])
    flaeche(ZW, 'F', [(256.2, 57.7), (278, 57.7), (278, 137), (271.6, 137), (271.6, 136), (267.8, 136), (267.8, 132), (271.6, 132), (271.6, 110), (267.8, 110),
                      (267.8, 106), (271.6, 106), (271.6, 74.4), (256.2, 74.4)], 'A5/DRIVE_BUS_P_RAND', abst=0.5)
    # --- Freilaufdiode, Entladewiderstand, Kondensator, Messpunkt
    teil('D601', 266.5, 70.7, 0)
    flaeche(GND, 'F', [(268.2, 67.7), (268.9, 67.7), (268.9, 65.8), (270.5, 65.8), (270.5, 67.7), (271.2, 67.7), (271.2, 73.9), (268.2, 73.9)], 'A5/D601_BATT_N', abst=0.5)
    viafeld(GND, [269.0, 270.6], [68.25, 73.2])
    teil('C605', 269.7, 65.5, 270)
    teil('R601', 267.4, 90.6, 180)
    teil('R631', 267.4, 93.6, 180)
    flaeche(ZW, 'F', (268.2, 90.1, 272.0, 91.1), 'A5/R601_DRIVE_BUS_P')
    flaeche(ZW, 'F', (268.2, 93.1, 272.0, 94.1), 'A5/R631_DRIVE_BUS_P')
    for x, y, a in ((264.2, 90.6, (265.93, 90.6)), (264.2, 93.6, (265.93, 93.6))):
        via(GND, x, y)
        bahn(GND, 'F', [a, (x, y)], 0.5)
    teil('TP47', 267.5, 61.5)
    teil('R630', 262.6, 93.4, 270)
    bahn(ZW, 'F', [(262.6, 92.49), (262.99, 92.1), (272.0, 92.1)])


def treiber():
    # --- Gate: Widerstände, Klemmdiode und Rampe zwischen Transistor und Baustein; Source-Bezug an der Fläche
    teil('R605', 220.7, 66.9, 90)
    teil('R606', 223.1, 66.9, 270)
    teil('D602', 222.2, 71.2, 0)
    teil('C609', 222.0, 74.2, 0)
    teil('R604', 227.2, 75.0, 0)
    bahn(G, 'F', [(223.2, 63.07), (223.1, 63.6), (223.1, 65.99), (220.7, 65.99)], 0.3)
    bahn(GD, 'F', [(220.7, 67.81), (220.55, 68.5), (220.55, 74.2)], 0.3)
    bahn(ZW, 'F', [(223.1, 67.81), (225.2, 67.81)], 0.5)
    bahn(ZW, 'F', [(223.85, 71.2), (225.2, 71.2)], 0.5)
    bahn(RC, 'F', [(223.48, 74.2), (225.0, 74.6), (226.29, 75.0)])
    # --- U601 und Gate-Leitung auf In1, daneben die Source-Leitung
    teil('U601', 219.5, 86.0, 0)
    padnetz('U601', 4, 'unconnected-(U601-FLT_T_N-Pad4)')
    padnetz('U601', 11, 'unconnected-(U601-G-Pad11)')
    teil('R603', 221.9, 91.7, 270)
    teil('C608', 227.0, 90.4, 0)
    for y in (76.0, 77.0):
        via(GD, 220.35 if y > 76.5 else 220.55, y)
    bahn(GD, 'F', [(220.55, 74.2), (220.55, 76.0), (220.35, 77.0)], 0.3)
    bahn(GD, 'In1', [(220.55, 76.0), (220.35, 77.0), (220.35, 88.3), (220.35, 92.35), (221.9, 93.9)], 0.3)
    bahn(GD, 'F', [(221.7, 86.75), (220.9, 86.75), (220.35, 87.3), (220.35, 88.3)])
    via(GD, 220.35, 87.4)
    via(GD, 220.35, 88.3)
    via(GD, 221.9, 93.9)
    bahn(GD, 'F', [(221.9, 92.61), (221.9, 93.9)], 0.3)
    bahn(PU, 'F', [(221.7, 86.25), (220.6, 86.25), (219.55, 87.3), (219.55, 89.45), (220.89, 90.79), (221.9, 90.79)])
    bahn(ZW, 'F', [(221.7, 87.25), (223.2, 87.25), (223.85, 87.9), (228.18, 87.9), (228.48, 88.2), (228.48, 90.4)], 0.2)
    bahn(BST, 'F', [(221.7, 87.75), (222.5, 87.75), (224.9, 90.15), (225.53, 90.4)], 0.2)
    bahn(ZW, 'F', [(228.48, 90.4), (229.95, 90.4), (229.95, 91.4)], 0.5)
    via(ZW, 229.95, 90.4)
    via(ZW, 229.95, 91.4)
    bahn(ZW, 'In1', [(229.95, 91.4), (229.95, 90.4), (228.6, 89.05), (228.6, 71.0)], 0.5)
    # --- Versorgung und Unterspannung
    teil('R602', 220.9, 78.4 + 0.3, 0)
    teil('C606', 224.3, 78.8, 0)
    teil('C607', 220.4, 81.8, 180)
    via(BUS, 218.4, 78.7)
    bahn(BUS, 'F', [(219.99, 78.7), (218.4, 78.7)])
    bahn(VS, 'F', [(221.81, 78.7), (223.39, 78.8)])
    bahn(VS, 'F', [(223.39, 78.8), (223.39, 79.9), (221.8, 81.5), (221.31, 81.8)])
    bahn(VS, 'F', [(221.31, 81.8), (221.7, 82.6), (221.7, 83.75)])
    via(GND, 218.35, 81.8)
    bahn(GND, 'F', [(219.49, 81.8), (218.35, 81.8)])
    via(GND, 226.5, 78.8)
    bahn(GND, 'F', [(225.21, 78.8), (226.5, 78.8)])
    teil('R614', 215.6, 76.4, 0)
    teil('R615', 215.6, 79.0, 180)
    teil('C615', 215.6, 81.6, 180)
    bahn('DRIVE_UVLO', 'F', [(216.51, 76.4), (216.51, 83.45), (216.81, 83.75), (217.3, 83.75)])
    bahn(BUS, 'F', [(214.69, 76.4), (211.9, 76.4)], 0.5)
    bahn(GND, 'F', [(214.69, 79.0), (214.69, 82.9)])
    via(GND, 214.69, 80.3)
    via(GND, 214.69, 82.95)
    # --- Masse des Bausteins: Pins 2, 6 und 10 unter dem Gehäuse
    for y, vs in ((84.25, (84.25,)), (86.25, (85.85, 86.7)), (88.25, (88.25,))):
        for v in vs:
            via(GND, 218.65, v)
            bahn(GND, 'F', [(217.3, y), (218.65 - abs(v - y), y), (218.65, v)])
    # --- Strommessung: Fühlerleitungen vom Messwiderstand am rechten Rand des Streifens, Filter rechts neben dem Baustein
    teil('C613', 225.5, 82.2, 0)
    teil('C612', 224.5, 85.5, 270)
    teil('R607', 227.2, 85.3, 90)
    teil('R609', 229.3, 85.75, 90)
    teil('R610', 229.3, 79.7, 90)
    teil('C610', 231.9, 82.8, 0)
    teil('C611', 231.9, 76.7, 0)
    teil('R608', 232.9, 79.85, 270)
    bahn(KP, 'F', [(232.8, 39.57), (232.8, 41.6), (233.3, 42.1)])
    via(KP, 233.3, 42.1)
    bahn(KP, 'B', [(233.3, 42.1), (234.2, 43.0), (234.2, 78.8), (234.1, 78.94)])
    via(KP, 234.1, 78.94)
    bahn(KP, 'F', [(234.1, 78.94), (232.9, 78.94)])
    bahn(KN, 'F', [(232.8, 47.63), (232.95, 49.75)])
    via(KN, 232.95, 49.75)
    # KN bleibt auf B.Cu: Ein Schlitz in der Minusfläche auf In2 verlängert dort den Rückweg beim Abschalten eines Kurzschlusses
    bahn(KN, 'B', [(232.95, 49.75), (233.7, 50.5), (233.7, 76.1), (227.2, 82.6), (227.2, 87.2)])
    via(KN, 227.2, 87.2)
    bahn(KN, 'F', [(227.2, 87.2), (227.2, 86.21)])
    bahn(IS, 'F', [(221.7, 84.25), (222.55, 84.25), (222.92, 83.88), (222.92, 82.93), (223.65, 82.2), (224.59, 82.2)])
    bahn(IS, 'F', [(224.59, 82.2), (224.59, 81.2), (225.05, 80.75), (227.3, 80.75), (227.7, 80.35), (227.7, 79.2), (228.11, 78.79), (229.3, 78.79)])
    bahn(CS, 'F', [(221.7, 84.75), (223.1, 84.75), (224.34, 84.75), (224.5, 84.59)])
    via(CS, 223.1, 84.75)
    via(CS, 223.62, 83.5)
    for lage in 'FB':
        bahn(CS, lage, [(223.1, 84.75), (223.62, 84.23), (223.62, 83.5)])
    via(CS, 230.7, 84.84)
    bahn(CS, 'B', [(223.1, 84.75), (223.1, 85.6), (225.7, 88.2), (228.3, 88.2), (229.0, 87.5), (229.0, 85.6), (229.76, 84.84), (230.7, 84.84)])
    bahn(CS, 'F', [(230.7, 84.84), (229.3, 84.84)])
    bahn(CN, 'F', [(221.7, 85.25), (222.6, 85.25), (223.76, 86.41), (224.5, 86.41)])
    bahn(CN, 'F', [(224.5, 86.41), (225.43, 86.41), (225.88, 85.96), (225.88, 84.9), (226.39, 84.39), (227.2, 84.39)])
    bahn(CN, 'F', [(226.41, 82.2), (227.2, 82.99), (227.2, 84.39)])
    bahn(CN, 'F', [(227.2, 84.39), (227.9, 83.69), (227.9, 83.5), (228.6, 82.8), (230.43, 82.8)])
    bahn(CP, 'F', [(229.3, 80.61), (231.5, 80.75), (232.9, 80.76)])
    bahn(CP, 'F', [(230.43, 76.7), (230.9, 77.17), (230.9, 80.71)])
    via(CP, 231.5, 80.75)
    bahn(CP, 'B', [(231.5, 80.75), (231.5, 85.9), (230.5, 86.9)])
    via(CP, 230.5, 86.9)
    bahn(CP, 'F', [(230.5, 86.9), (229.3, 86.66)])
    for x, y, a in ((232.3, 74.95, (233.0, 76.5)), (231.2, 74.95, (232.3, 74.95)), (233.0, 84.2, (233.3, 83.0)), (234.0, 84.2, (233.4, 83.0)), (229.4, 75.0, (228.11, 75.0))):
        via(GND, x, y)
        bahn(GND, 'F', [a, (x, y)])
    # --- Zeitglied, Schwelle, Strommonitor, Meldung und Freigabe unter dem Baustein
    for ref, y, th in (('R612', 91.2, 0), ('C614', 93.3, 0), ('R611', 95.4, 0), ('R613', 97.5, 0), ('R618', 99.6, 180)):
        teil(ref, 217.9, y, th)
    bahn('DRIVE_TMR', 'F', [(217.3, 87.75), (216.35, 87.75), (216.2, 87.9), (216.2, 90.41), (216.99, 91.2), (216.99, 93.3)])
    bahn('DRIVE_IWRN', 'F', [(217.3, 87.25), (216.15, 87.25), (215.8, 87.6), (215.8, 94.6), (216.6, 95.4), (216.99, 95.4)])
    bahn('DRIVE_IMON', 'F', [(217.3, 86.75), (216.05, 86.75), (215.4, 87.4), (215.4, 96.7), (216.2, 97.5), (216.99, 97.5)])
    bahn('DRIVE_FLT_U601', 'F', [(217.3, 85.75), (215.8, 85.75), (215.0, 86.55), (215.0, 98.7), (215.9, 99.6), (216.99, 99.6)])
    bahn(GND, 'F', [(218.81, 91.2), (218.81, 97.5)], 1.0)
    for y in (94.35, 96.45):
        via(GND, 220.1, y)
        bahn(GND, 'F', [(218.81, y), (220.1, y)])
    teil('R616', 224.3, 96.0, 180)
    teil('R617', 224.3, 98.4, 0)
    INP = 'DRIVE_INP'
    bahn(INP, 'F', [(217.3, 84.75), (215.4, 84.75), (214.6, 85.55), (214.6, 93.1), (214.3, 93.4)])
    via(INP, 214.3, 93.4)
    bahn(INP, 'B', [(214.3, 93.4), (216.2, 95.3), (221.4, 95.3), (222.1, 96.0)])
    via(INP, 222.1, 96.0)
    bahn(INP, 'F', [(222.1, 96.0), (223.39, 96.0), (223.39, 98.4)])
    via(GND, 226.5, 98.4)
    bahn(GND, 'F', [(225.21, 98.4), (226.5, 98.4)])


def logik():
    for ref, pin, net in (('U10', 14, 'DRIVE_FLT_ESP_N'), ('U10', 15, 'DRIVE_BUS_ADC'), ('U10', 16, 'ESP_DRIVE_REQUEST'), ('U65', 8, 'DRIVE_BUS_ADC'),
                          ('U65', 9, 'DRIVE_BUS_DIV'), ('U65', 10, 'SW_RESET_N')):
        padnetz(ref, pin, net)
    # --- Freigabe über dem Steuerteil, wo In2 leer ist; die 10-kOhm-Widerstände R620 und R621 sitzen am Abgriff der alten Leitungen
    for ref, x, y, th in (('U602', 212.3, 200.8, 0), ('C616', 216.6, 200.6, 0), ('R619', 208.3, 199.55, 180), ('R628', 208.3, 201.6, 180),
                          ('R629', 216.6, 198.4, 0), ('R622', 216.15, 202.9, 0), ('R626', 207.4, 183.6, 0), ('R627', 212.6, 183.6, 0)):
        teil(ref, x, y, th)
    teil('R620', 200.1, 202.2, 90)
    teil('R621', 195.6, 219.8, 90)
    # --- Messung: Teiler neben J7, damit 42 V dort bleiben; Kondensator und Ableitwiderstand am ESP32: Eine Unterbrechung davor liest sich als 0 V
    teil('R623', 260.2, 93.4, 270)
    bahn('DRIVE_DIV_MID', 'F', [(262.6, 94.31), (261.27, 94.31), (261.27, 92.76), (261.0, 92.49), (260.2, 92.49)])
    teil('R624', 261.2, 96.6, 180)
    teil('C617', 264.7, 96.6, 0)
    teil('C618', 258.0, 219.4, 0)
    teil('R625', 261.6, 219.3, 0)


def leitungen():
    DIV, ADC, REQ, FE, FN, GE, AI, PI = ('DRIVE_BUS_DIV', 'DRIVE_BUS_ADC', 'ESP_DRIVE_REQUEST', 'DRIVE_FLT_ESP_N', 'DRIVE_FLT_N', 'DRIVE_GATE_EN',
                                         'DRIVE_ARMED_IN', 'DRIVE_PERMIT_IN')
    # --- U65: Kanal 3 hing unbenutzt an Masse
    wegwo(LOG, lambda x, y, l: 212.7 < x < 214.8 and 221.4 < y < 222.5)
    # --- Meldung, Freigabe und Messung vom Treiber zum Steuerteil: In1 unter der Rückleitung des linken Arms, B.Cu unter LIFT_N, dann neben
    #     der Freigabeleitung des Motion-Schalters durch den Rand der Choppermasse
    bahn(FN, 'F', [(218.81, 99.6), (220.2, 99.6)])
    via(FN, 220.2, 99.6)
    bahn(FN, 'In1', [(220.2, 99.6), (222.2, 99.6), (223.2, 100.6)])
    bahn(GE, 'F', [(225.21, 96.0), (226.6, 96.0)])
    via(GE, 226.6, 96.0)
    bahn(GE, 'In1', [(226.6, 96.0), (224.0, 98.6), (224.0, 101.0)])
    bahn(DIV, 'F', [(260.2, 94.31), (260.2, 95.0), (261.5, 95.0), (262.11, 95.61), (262.11, 97.9)])
    bahn(DIV, 'F', [(262.11, 96.6), (263.75, 96.6)])
    via(DIV, 262.11, 97.9)
    bahn(FN, 'In1', [(223.2, 100.6), (223.2, 128.9), (222.4, 129.7), (212.0, 129.7), (211.0, 130.7), (211.0, 142.6)])
    bahn(GE, 'In1', [(224.0, 101.0), (224.0, 129.7), (223.2, 130.5), (212.8, 130.5), (212.0, 131.3), (212.0, 142.6)])
    bahn(DIV, 'In1', [(262.11, 97.9), (258.4, 101.6), (245.3, 101.6), (244.0, 102.9), (244.0, 130.5), (243.2, 131.3), (213.8, 131.3), (213.0, 132.1), (213.0, 142.6)])
    for net, x in ((FN, 211.0), (GE, 212.0), (DIV, 213.0)):
        via(net, x, 142.6)
        via(net, x, 155.2)
        bahn(net, 'B', [(x, 142.6), (x, 155.2)])
        bahn(net, 'In1', [(x, 155.2), (x - 1, 156.2), (x - 1, 169.5)])
        via(net, x - 1, 169.5)
    bahn(FN, 'In2', [(210.0, 169.5), (210.6, 170.1), (210.6, 183.6)])
    bahn(GE, 'In2', [(211.0, 169.5), (212.1, 170.6), (212.1, 190.0), (211.3, 190.8), (211.3, 202.3), (212.3, 203.3)])
    bahn(DIV, 'In2', [(212.0, 169.5), (213.6, 171.1), (213.6, 203.6)])
    # --- 3,3 V, Rücksetzleitung und die kurzen Anschlüsse von U602, R626 und R627
    bahn('SW_RESET_N', 'F', [(212.86, 221.65), (210.55, 221.65)])
    bahn('V3V3', 'F', [(213.44, 200.8), (214.62, 200.8), (215.65, 200.6)])
    via('V3V3', 214.62, 200.8)
    bahn('V3V3', 'B', [(214.62, 200.8), (215.6, 201.78), (215.6, 207.1)], 0.3)
    via('V3V3', 215.6, 207.1)
    via('V3V3', 205.2, 183.6)
    bahn('V3V3', 'F', [(205.2, 183.6), (206.49, 183.6)])
    via(GE, 212.3, 203.3)
    bahn(GE, 'F', [(212.3, 203.3), (213.0, 202.6), (213.44, 201.75)])
    bahn(GE, 'F', [(213.44, 201.75), (214.29, 202.6), (215.24, 202.9)])
    bahn(PI, 'F', [(213.44, 199.85), (214.24, 199.85), (215.69, 198.4)])
    bahn(AI, 'F', [(211.16, 201.75), (209.21, 201.6)])
    bahn(REQ, 'F', [(211.16, 199.85), (210.36, 199.85), (210.06, 199.55), (209.21, 199.55)])
    via(FN, 210.6, 183.6)
    bahn(FN, 'F', [(208.31, 183.6), (211.69, 183.6)])
    # Masse von U602 über ein Via unter dem Gehäuse, zweiter Weg zwischen R619 und R628 hindurch zu deren Via
    bahn(LOG, 'F', [(211.16, 200.8), (211.825, 200.8), (212.3, 200.325)])
    via(LOG, 212.3, 200.325)
    bahn(LOG, 'F', [(211.16, 200.8), (210.4, 200.8), (210.175, 200.575), (207.39, 200.575)])
    bahn(LOG, 'F', [(207.39, 199.55), (207.39, 200.575), (207.39, 201.6)])
    bahn(LOG, 'F', [(207.39, 201.6), (207.39, 202.8)])
    via(LOG, 207.39, 202.8)
    bahn(LOG, 'F', [(217.51, 198.4), (217.55, 200.6), (217.06, 202.9)])                   # R629, C616 und R622 teilen sich zwei Vias
    for ref, pin in (('C616', 2), ('R622', 2), ('R624', 2), ('C617', 2), ('R625', 2), ('C618', 2)):
        masse(ref, pin)
    bahn(ADC, 'F', [(257.225, 219.4), (257.225, 220.55), (259.9, 220.55), (260.69, 219.76), (260.69, 219.3)])
    # --- lange Wege; ESP_DRIVE_REQUEST hält auf B.Cu 0,8 mm zu D63
    bahn(REQ, 'B', [(227.6, 207.5), (233.0, 207.5)])
    frei = dict(layers=('F', 'B', 'In1', 'In2'), via_any=True, max_nodes=4_000_000, layer_cost={'In2': 2.5, 'B': 1.0, 'F': 1.1, 'In1': 1.8})
    for net, folge in ((DIV, [(213.6, 203.6, 'In2'), ('U65', 9)]), (PI, [('R629', 1), ('R621', 2)]), ('MOTION_PERMIT', [('U61', 4), ('R621', 1)]),
                       (AI, [('R628', 1), ('R620', 2)]), ('MOTION_ARMED', [('R240', 1), ('R620', 1)]), (REQ, [('R619', 1), (227.6, 207.5, 'B')]), (REQ, [(233.0, 207.5, 'B'), ('U10', 16)]),
                       (FE, [('R627', 2), ('U10', 14)]), (ADC, [('U10', 15), ('C618', 1)]), (ADC, [('U65', 8), ('U10', 15)])):
        verlege(net, folge, **frei)
    # --- Messpunkte im Streifen unter dem Treiber
    teil('TP48', 231.0, 98.4)
    bahn(GE, 'F', [(226.6, 96.0), (228.6, 96.0), (231.0, 98.4)])
    teil('TP49', 233.1, 93.4)
    bahn(FN, 'B', [(220.2, 99.6), (220.65, 100.05), (232.6, 100.05), (233.1, 99.55), (233.1, 93.4)])


for t in TEILE:
    globals()[t]()
fertig()
