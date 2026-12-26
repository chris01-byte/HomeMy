#!/usr/bin/env python3
"""A4 Schritt 3: Steuerteil auf der Leiterplatte (nach Schritt 2).

Aufruf:  /usr/bin/python3 a4_schritt3_steuerung.py <kicad-ordner> <teil> [<teil> ...]

Teile, jeder wird genau einmal angewandt, in dieser Reihenfolge (Kennungen siehe AENDERUNGSLISTE_A4.md):
  stecker  A4-11, A4-14, A4-16: J22 und J20 mit Schraubflansch am unteren Rand, Schutzbeschaltung an J21
  stopp    A4-11 bis A4-13: Stopp-Schleife, Freigabekette U29, U50, U54, U27, U28 mit Ableitwiderständen und Filtern
  weck     A4-12, A4-13, A4-19: Hauptfehlerspeicher U23, Weckkette U25, U19, U22, U16, Klemmung der Dauerversorgung
  can      A4-15, A4-17: Widerstand in CAN_RX, je Stecker eigene Masseableitung, Schirmableitung am Stecker
  regler   A4-21: zweites Masse-Via am 3,3-V-Regler U12
  esp      A4-12, A4-15: Filter an die Pins des ESP32, EN-Beschaltung, Fühlerleitungen mit Reihenwiderstand
  reste    Stummel an den alten Plätzen entfernen
  punkte   A4-18: Messpunkt CHOP_GND
  drei     A4-15, A4-21: 3,3-V-Fläche des ESP32 breit anbinden, zweite Anschlüsse an U51 und U27
  hall     A4-15: Schutzdiode D402 in den Weg des Fühlersignals
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a4_bauteil_hilfen import *  # noqa: E402,F401,F403
from a4_bauteil_hilfen import S4, _nah, tausche_fp, netz_weg, verlege, masse, stummel, stellen_messpunkt, kein_kupfer, waermefalle, aussparen  # noqa: E402

TEILE = sys.argv[2:]
C0603 = S4.C0603
MC = S4.MC
Y_MC = 252.0                    # Stiftreihe; die Front der Leiste (8,0 mm davor) liegt bündig auf dem Platinenrand bei y = 260


def erde(ref, pin, x, y, *ueber, net='LOGIC_GND'):
    """Massepad über eine kurze Bahn an ein eigenes Via legen, mindestens 0,2 mm neben der Lötfläche."""
    if P.own_via_near(net, x, y, 0.05) is None:
        via(net, x, y)
    bahn(net, 'F', [P.pp(ref, pin), *ueber, (x, y)])


def schraubloecher(ref):
    """Kupferfreie Flächen um die zwei Schraublöcher der Leiste: auf der Lötseite für den Schraubenkopf (4 mm), sonst um das Loch."""
    for i, q in enumerate(q for q in P.fp(ref).Pads() if not q.GetNumber()):
        x, y = mm(q.GetPosition().x), mm(q.GetPosition().y)
        for lage, r in (('F', 1.8), ('In1', 1.8), ('In2', 1.8), ('B', 2.6)):
            kein_kupfer(lage, x, y, r, f'A4/{ref}_Schraubloch{i + 1}_{lage}')


def stecker():
    SU, CO = 'MOTION_PERMIT_SUPPLY', 'MOTION_PERMIT_CONNECTOR'
    # --- alte Anbindungen entfernen
    for n in (SU, CO, 'UART_RX_CONNECTOR', 'UART_TX_CONNECTOR', 'PB_CONNECTOR'):
        netz_weg(n)
    netz_weg('ESP_BOOT_N', lambda x, y, l: l in 'FV' and x > 231.8 and y < 221.6)
    # EN-Leitung: der lange Weg von U26 quer über die Platine entfällt, R218 sitzt künftig am ESP32
    netz_weg('ESP_CHIP_EN')
    # --- J22 Stopp-Schleife: 1 = 3,3 V über 120 Ohm, 2 = Masse, 3 = Rückleitung
    tausche_fp('J22', MC % 3, 165.2, Y_MC, 0)
    TM = 'TEMP_MOTION_ADC'                           # Fühlerleitung weicht dem linken Schraubloch aus
    weg(TM, 'In2', (135.00, 251.30), (159.50, 251.30))
    weg(TM, 'In2', (159.50, 251.30), (159.50, 258.50))
    schiebe_via(TM, (159.50, 258.50), (157.30, 258.50))
    bahn(TM, 'In2', [(135.00, 251.30), (157.30, 251.30), (157.30, 258.50)])
    schraubloecher('J22')
    waermefalle('J22', 2)
    versetze('D400', 165.2, 246.0, 90)               # darunter bleibt eine Zeile für die Zeichen an den Stiften frei
    versetze('D401', 172.82, 246.0, 90)
    versetze('R401', 162.3, 247.2, 270)
    bahn(SU, 'F', [(165.20, Y_MC), (165.20, 246.70)], 0.3)
    bahn(SU, 'F', [(165.20, 248.50), (163.10, 248.50), (162.30, 248.11)], 0.3)
    bahn(CO, 'F', [(172.82, Y_MC), (172.82, 246.70)], 0.3)
    for r in ('D400', 'D401'):
        masse(r, 2)
    via('V3V3', 162.30, 242.60)
    bahn('V3V3', 'F', [(162.30, 246.29), (162.30, 242.60)])
    # --- J21 nach rechts, je Leitung Schutzdiode am Stift, dahinter der Reihenwiderstand
    versetze('J21', 186.2, 255.0)
    for r, pin, net in (('J21', 4, 'BOOT_CONNECTOR'), ('J21', 5, 'EN_CONNECTOR')):
        padnetz(r, pin, net)
    padnetz('U65', 2, 'UART_RX_SERVICE')
    padnetz('U65', 5, 'UART_TX_SERVICE')
    xs = {n: 186.2 + 2.54 * (n - 1) for n in range(1, 6)}
    for pin, d, r, net in ((2, 'D505', 'R530', 'UART_RX_CONNECTOR'), (3, 'D506', 'R533', 'UART_TX_CONNECTOR'),
                           (4, 'D507', 'R531', 'BOOT_CONNECTOR'), (5, 'D508', 'R532', 'EN_CONNECTOR')):
        x = xs[pin]
        teil(d, round(x - 0.75, 3), 251.6, 90)
        bahn(net, 'F', [(x, 255.0), (x, 252.30), (round(x - 0.75, 3), 252.30)])
        masse(d, 2)
        teil(r, round(x + 0.35, 3), 248.3, 90)
        bahn(net, 'F', [(x, 252.30), (round(x + 0.35, 3), 251.95), (round(x + 0.35, 3), 249.21)])
    # --- J20 Taster am unteren Rand, Schutzdiode am Stift
    tausche_fp('J20', MC % 2, 83.0, Y_MC, 0)
    schraubloecher('J20')
    waermefalle('J20', 2)
    aussparen('A2/LOGIC_BACK_REFERENCE', 82.0, 248.5, 90.0, 256.5)      # schmaler Rest dieser Fläche um J20 in der 5-V-Rückleitung
    versetze('D407', 83.0, 246.0, 90)
    bahn('PB_CONNECTOR', 'F', [(83.00, Y_MC), (83.00, 246.70)], 0.3)
    masse('D407', 2)
    verbinde('PB_CONNECTOR', (83.00, 246.70, 'F'), pad_xy('R205', 1))
    verbinde('UART_TX_SERVICE', pad_xy('R533', 2), pad_xy('U65', 5))
    verbinde('UART_RX_SERVICE', pad_xy('R530', 2), pad_xy('U65', 2))
    verbinde('ESP_BOOT_N', pad_xy('R531', 2), pad_xy('R220', 2))


def stopp():
    GN, V33 = 'LOGIC_GND', 'V3V3'
    SU, CO, RAW, PE = 'MOTION_PERMIT_SUPPLY', 'MOTION_PERMIT_CONNECTOR', 'MOTION_PERMIT_RAW', 'MOTION_PERMIT'
    CN, CF, AR = 'MOTION_CLEAR_N', 'MOTION_CLEAR_F', 'MOTION_ARMED'
    LO, FO, WD, RG = 'MOTION_LOCAL_OK', 'MOTION_FAULTS_OK', 'ESP_WDO_N', 'CHOP_READY_GPIO_N'
    WEIT = dict(clr=0.3)                         # Freigabeleitungen halten mehr Abstand als nötig
    # --- alte Stücke entfernen
    netz_weg(PE)
    netz_weg(AR)
    wegwo(RG, lambda x, y, l: 167.3 < x < 179.3 and 207.2 < y < 211.9)
    wegwo(GN, lambda x, y, l: l == 'F' and 170.9 < x < 177 and 209.8 < y < 210.1, vias=False)
    # --- Bauteile setzen
    teil('R506', 186.0, 227.0, 90)
    teil('R510', 170.3, 231.2, 180)
    teil('R514', 170.3, 234.8, 180)
    teil('R513', 181.4, 236.0, 180)
    teil('R511', 174.1, 207.3, 180)
    teil('R512', 172.5, 209.4, 180)
    teil('R507', 189.6, 210.3, 0)
    versetze('R330', 197.5, 205.6)
    versetze('C222', 200.3, 209.03)
    teil('C508', 196.0, 207.65, 180)
    teil('C507', 199.05, 211.54, 270)
    teil('R508', 201.9, 211.25, 0)
    teil('TP41', 178.6, 241.8)
    teil('TP42', 164.4, 238.4)
    teil('TP43', 170.3, 239.8)
    # --- U29: Freigabe an Pin 1 neben Masse, EN an Pin 6; U28: CHOP_FAULT_N an Pin 1 neben Masse, MOTION_FLT_N an Pin 6
    padnetz('R402', 1, RAW)
    padnetz('U29', 1, PE)
    padnetz('U29', 6, 'ESP_CHIP_EN')
    for pin, alt in ((1, 'MOTION_FLT_N'), (6, 'CHOP_FAULT_N')):
        P.strip(alt, [f'U28.{pin}'])
    padnetz('U28', 1, 'CHOP_FAULT_N')
    padnetz('U28', 6, 'MOTION_FLT_N')
    # --- U27: Leitung MOTION_CLEAR_N zwischen R507 und Pin 6 heißt jetzt MOTION_CLEAR_F
    weg(CN, 'F', (179.64, 211.45), (195.47, 211.45))
    umbenennen(CN, CF, lambda x, y, l: x > 195.4)
    padnetz('U27', 6, CF)
    bahn(CN, 'F', [(179.64, 211.45), (187.54, 211.45), (188.69, 210.30)])
    bahn(CF, 'F', [(190.51, 210.30), (190.51, 211.00), (190.96, 211.45), (195.47, 211.45)])
    bahn(CF, 'F', [(197.40, 210.25), (198.43, 210.25), (199.05, 210.87)])
    bahn(CF, 'F', [(199.05, 210.87), (200.61, 210.87), (200.99, 211.25)])
    bahn(V33, 'F', [(197.40, 209.25), (196.95, 208.40), (196.95, 207.65)])
    erde('C507', 2, 199.00, 213.22)
    erde('R508', 2, 202.25, 213.20, (202.81, 212.64))
    erde('C508', 2, 193.95, 207.50)
    for r in ('R506', 'R510', 'R514', 'R513'):
        masse(r, 2)
    # --- U50: Ableitwiderstände auf der Empfängerseite der Durchkontaktierungen
    via(GN, 175.35, 210.00)
    bahn(GN, 'F', [(176.86, 210.00), (175.35, 210.00)])
    bahn(LO, 'F', [(175.01, 207.30), (175.55, 208.08), (176.33, 208.08)])
    bahn(FO, 'F', [(173.41, 209.40), (173.41, 210.95)])
    via(GN, 174.55, 210.00)
    bahn(GN, 'F', [(175.35, 210.00), (174.55, 210.00)])
    bahn(GN, 'F', [(171.99, 209.40), (171.40, 209.83), (170.98, 209.83)])
    bahn(GN, 'F', [(173.19, 207.30), (172.30, 208.10), (171.99, 208.60), (171.99, 209.40)])
    # --- Wecksignal: je 1k vor U50 Pin 6 und U54 Pin 6, beide neben 3,3 V
    AW, W5, W4, GE = 'AON_WAKE_EN', 'AON_WAKE_U50', 'AON_WAKE_U54', 'MOTION_GATE_EN'
    padnetz('U50', 6, W5)
    wegwo(AW, lambda x, y, l: l in 'FV' and 179 < x < 180 and 206.5 < y < 209.1)
    weg(AW, 'In2', (179.70, 208.60), (179.70, 209.00))
    teil('R534', 182.9, 207.0, 180)
    bahn(W5, 'F', [(179.14, 209.05), (179.14, 207.30), (179.86, 206.58), (181.20, 206.58), (181.62, 207.00), (181.99, 207.00)])
    bahn(AW, 'In2', [(179.70, 209.00), (182.90, 209.00), (184.80, 207.10)])
    via(AW, 184.80, 207.10)
    bahn(AW, 'F', [(184.80, 207.10), (183.81, 207.00)])
    padnetz('U54', 6, W4)
    wegwo(AW, lambda x, y, l: 184.8 < x < 187.2 and 232 < y < 238)
    weg(AW, 'In2', (184.86, 237.91), (181.18, 241.59))
    # --- Freigabeausgang U54 Pin 4: Bahn und 3,3-V-Via halten mehr als 0,5 mm Abstand
    wegwo(GE, lambda x, y, l: l == 'F' and 185.6 < x < 192.3 and 233.9 < y < 237.7)
    bahn(GE, 'F', [(187.14, 233.95), (187.14, 235.30), (186.50, 235.30)])
    bahn(GE, 'F', [(187.14, 235.30), (187.40, 235.56), (192.10, 235.56), (192.23, 235.69), (192.23, 237.68)])
    wegvia(V33, 188.00, 233.00)
    weg(V33, 'F', (189.09, 233.00), (188.00, 233.00))
    via(V33, 189.09, 234.25)
    bahn(V33, 'F', [(189.09, 233.00), (189.09, 234.25)], 0.25)
    # 3,3-V-Via von U50 an die Bahn hinter C225: unter dem alten Platz läuft jetzt das Wecksignal
    wegvia(V33, 180.10, 210.00)
    weg(V33, 'F', (181.09, 210.00), (180.10, 210.00))
    via(V33, 183.90, 208.97)
    # Rücksetzleitung 0,25 mm weiter weg vom Freigabeausgang
    SR = 'SW_RESET_N'
    for lage, a, b in (('B', (203.70, 195.80), (203.70, 203.00)), ('In1', (203.70, 203.00), (203.70, 211.52)), ('In1', (203.70, 211.52), (207.22, 211.52))):
        weg(SR, lage, a, b)
    wegvia(SR, 203.70, 203.00)
    bahn(SR, 'B', [(203.70, 195.80), (203.40, 196.10), (203.40, 203.00)])
    via(SR, 203.40, 203.00)
    bahn(SR, 'In1', [(203.40, 203.00), (203.40, 211.22), (203.70, 211.52), (207.22, 211.52)])
    teil('R538', 184.9, 236.9, 90)
    bahn(W4, 'F', [(187.14, 232.05), (186.72, 232.05), (186.00, 232.77), (186.00, 234.18), (184.90, 235.28), (184.90, 235.99)])
    bahn(AW, 'In2', [(181.18, 241.59), (183.50, 239.27)])
    via(AW, 183.50, 239.27)
    bahn(AW, 'F', [(183.50, 239.27), (184.90, 237.87)])
    # --- kurze Anschlüsse
    bahn(RAW, 'F', [(186.00, 227.91), (189.00, 227.91)])
    bahn(PE, 'F', [(171.21, 231.20), (173.01, 231.20), (173.86, 232.05)])
    bahn(WD, 'F', [(171.21, 234.80), (173.01, 234.80), (173.86, 233.95)])
    bahn(WD, 'F', [(171.21, 234.80), (170.90, 236.60), (170.30, 239.80)])
    # --- Freigabespeicher U27 Pin 5 nach R240, U54 Pin 3 und TP41
    for y in (215.30, 216.30):
        punkt('MAIN_FAULT_GPIO_N', 'B', (199.40, y), (198.30, y))
    bahn(AR, 'F', [(197.40, 210.75), (197.40, 213.31), (199.09, 215.00), (199.20, 216.40)])
    via(AR, 199.20, 216.40)
    bahn(AR, 'In2', [(199.20, 216.40), (199.20, 227.80), (198.50, 228.50), (188.75, 228.50), (183.30, 233.95)])
    via(AR, 183.30, 233.95)
    bahn(AR, 'F', [(184.86, 233.95), (183.30, 233.95), (182.31, 234.94), (182.31, 236.00)])
    bahn(AR, 'F', [(182.31, 236.00), (182.31, 238.09), (178.60, 241.80)])
    # --- suchen lassen
    verbinde(PE, pad_xy('U61', 4), (171.21, 231.20, 'F'), **WEIT)
    verbinde(PE, (164.40, 238.40, 'F'), (171.21, 231.20, 'F'))
    verbinde(RAW, pad_xy('R402', 1), (189.00, 227.91, 'F'))
    verbinde(CO, (172.82, 246.70, 'F'), pad_xy('R239', 1), **WEIT)
    an_netz('U28', 1)
    an_netz('U28', 6)
    verbinde(RG, (167.40, 211.40, 'F'), (179.30, 211.80, 'F'))


def weck():
    GN, AO = 'LOGIC_GND', 'AON_3V3'
    # --- U23: RC-Glied zwischen Fehlerleitung und Setzeingang; Dauerversorgung zuerst über C218
    SN, SF, WR = 'MAIN_FAULT_SET_N', 'MAIN_FAULT_SET_F', 'WAKE_RAW_EN'
    wegwo(SN, lambda x, y, l: l == 'F' and 128 < x < 137 and 214 < y < 216)
    weg(AO, 'F', (114.89, 214.25), (135.40, 214.25))
    weg(AO, 'F', (135.40, 214.25), (136.40, 215.25))
    bahn(AO, 'F', [(114.89, 214.25), (122.60, 214.25)])
    bahn(AO, 'F', [(122.60, 214.25), (127.05, 209.80), (138.35, 209.80), (138.35, 215.25)], 0.3)
    padnetz('U23', 7, SF)
    teil('R509', 130.6, 213.5, 0)
    teil('C509', 133.85, 213.4, 0)
    bahn(SN, 'F', [(128.44, 214.85), (129.69, 213.50)])
    bahn(SF, 'F', [(131.51, 213.50), (133.08, 213.40), (133.08, 214.25), (133.48, 214.65), (134.62, 214.65), (135.72, 215.75), (136.40, 215.75)])
    masse('C509', 2)
    teil('R537', 134.0, 211.1, 0)                    # Ableitwiderstand: offener R509 setzt den Speicher
    bahn(SF, 'F', [(133.08, 213.40), (133.08, 211.10)])
    bahn(GN, 'F', [(134.62, 213.40), (134.90, 213.10), (134.90, 211.10)])
    # --- U25: Ableitwiderstände an beiden Weckeingängen
    teil('R518', 141.3, 226.6, 90)
    teil('R515', 144.3, 226.2, 180)
    bahn('AON_RESET_N', 'F', [(145.21, 226.20), (146.14, 226.20)])
    erde('R518', 2, 143.08, 224.82)
    erde('R515', 2, 143.08, 224.82)
    # --- U19: Tasterspeicher
    teil('R516', 60.7, 212.0, 270)
    bahn('PB_PRESSED', 'F', [(60.40, 209.75), (60.40, 210.30), (60.70, 211.09)])
    masse('R516', 2)
    # --- U22: Startfreigabe
    weg(AO, 'F', (104.09, 213.00), (109.14, 218.05))
    bahn(AO, 'F', [(104.09, 213.00), (107.20, 213.00), (109.14, 214.94), (109.14, 218.05)])
    teil('R517', 106.6, 215.5, 90)
    bahn('STARTUP_GRANT', 'F', [(106.60, 216.41), (106.86, 218.05)])
    erde('R517', 2, 105.35, 214.60)
    # --- U16: R214 vom Widerstand R213 an den Eingang des Tasterbausteins
    WK = 'WAKE_KILL'
    weg(AO, 'F', (70.49, 218.01), (73.90, 214.60))
    weg(AO, 'F', (73.90, 214.60), (84.78, 214.60))
    bahn(AO, 'F', [(70.49, 218.01), (70.49, 214.60), (71.89, 213.20), (83.38, 213.20), (84.78, 214.60)])
    versetze('R214', 72.9, 215.2, 90)
    bahn(WK, 'F', [(72.17, 217.26), (72.90, 216.11)])
    erde('R214', 2, 74.15, 214.30)
    # --- D509: Klemmung der Dauerversorgung am Regler U15
    teil('D509', 37.0, 191.3, 0)
    bahn(AO, 'F', [(35.35, 191.30), (35.35, 193.35), (36.05, 194.05)], 0.3)
    v = P.own_via_near(GN, 39.55, 194.10)
    bahn(GN, 'F', [(38.65, 191.30), (39.55, 192.20), v[1:]], 0.3)
    teil('TP45', 130.0, 226.0)
    bahn(WR, 'F', [(130.00, 226.00), (134.15, 228.16)])


def can():
    GN, CH = 'LOGIC_GND', 'CHASSIS'
    # --- Empfangsleitung: 470 Ohm am Ausgang von U13
    wegwo('CAN_RX', lambda x, y, l: l == 'F' and 40 < x < 43.2 and 242.5 < y < 243.5)
    padnetz('U13', 4, 'CAN_RX_XCVR')
    netz_weg('CAN_GND')
    netz_weg(CH)
    wegwo(GN, lambda x, y, l: 43.9 < x < 44.8 and 246 < y < 249.3)
    wegwo(GN, lambda x, y, l: 20 < x < 31.4 and 249 < y < 254.2)
    versetze('R419', 34.7, 256.4, 180)
    teil('R528', 42.6, 244.9, 0)
    bahn('CAN_RX_XCVR', 'F', [(40.52, 242.91), (40.52, 243.72), (41.69, 244.90)])
    bahn('CAN_RX', 'F', [(43.04, 243.33), (43.51, 243.80), (43.51, 244.90)])
    # --- Massebezug je Stecker über eigene 100 Ohm
    padnetz('J17', 3, 'CAN_GND_OUT')
    teil('R529', 51.53, 245.0, 0)
    bahn('CAN_GND', 'F', [(35.62, 251.95), (35.62, 256.40)], 0.3)
    bahn('CAN_GND_OUT', 'F', [(50.62, 251.95), (50.62, 245.00)], 0.3)
    masse('R419', 2)
    erde('R529', 2, 53.60, 245.00)
    # --- CAN_L zwischen Via und J17 begradigen
    wegwo('CAN_L', lambda x, y, l: l == 'F' and 43.5 < x < 49.5 and 253.3 < y < 254.2)
    bahn('CAN_L', 'F', [(43.65, 253.75), (49.03, 253.75), (49.38, 253.40)])
    # --- Schirm: kurze breite Verbindung beider Stecker, Kondensator und Widerstand dazwischen
    bahn(CH, 'F', [(36.88, 251.95), (36.88, 254.85), (51.88, 254.85), (51.88, 251.95)], 0.5)
    versetze('C245', 42.5, 256.9, 0)
    versetze('R245', 38.4, 256.9, 180)
    bahn(CH, 'F', [(41.02, 254.85), (41.02, 256.90)], 0.8)
    bahn(CH, 'F', [(39.31, 254.85), (39.31, 256.90)], 0.5)
    for x in (45.30, 46.20):
        via(GN, x, 256.30)
    bahn(GN, 'F', [(43.98, 256.30), (46.20, 256.30)], 0.5)
    erde('R245', 2, 37.49, 258.25)                   # Masse-Via auf der Seite, die vom Schirm abgewandt ist


def regler():
    GN = 'LOGIC_GND'
    wegwo(GN, lambda x, y, l: l == 'F' and 78 < x < 80 and 145.5 < y < 146.1)
    via(GN, 78.28, 145.00)
    bahn(GN, 'F', [(79.85, 145.70), (78.28, 145.96)], 0.5)
    bahn(GN, 'F', [(79.85, 145.70), (78.28, 145.00)], 0.5)


def esp():
    GN, V33, EN = 'LOGIC_GND', 'V3V3', 'ESP_CHIP_EN'
    # ---------- rechte Seite: Pins 1 bis 7 ----------
    wegwo(V33, lambda x, y, l: l == 'F' and ((254.6 < x < 261.2 and 234.9 < y < 236.1) or (258.04 < x < 261.2 and 224.9 < y < 235)))
    weg(V33, 'F', (254.70, 235.99), (252.75, 235.99))
    wegwo(V33, lambda x, y, l: 263.5 < x < 264.6 and 237.3 < y < 237.6)
    wegwo(GN, lambda x, y, l: 263.5 < x < 264.6 and 235.4 < y < 235.7)
    wegwo(GN, lambda x, y, l: 256.5 < x < 257.8 and 235.9 < y < 236.2)
    wegwo(GN, lambda x, y, l: l == 'F' and 256.9 < x < 260.1 and 229.0 < y < 233.1)
    bahn(GN, 'F', [(259.95, 229.09), (259.66, 229.09)])
    TE = 'CHOP_TEMP_ADC'
    wegwo(TE, lambda x, y, l: 252.7 < x < 254.3 and 232.4 < y < 233.5)
    bahn(TE, 'F', [(252.75, 233.45), (251.30, 233.45)])
    via(TE, 251.30, 233.45)
    bahn(TE, 'In1', [(251.30, 233.45), (252.26, 232.49), (254.20, 232.49)])
    versetze('C405', 255.65, 237.50, 0)
    versetze('C205', 255.65, 235.45, 0)
    teil('C510', 255.475, 233.62, 0)
    versetze('C251', 255.75, 231.85, 0)
    tausche_fp('C250', C0603, 255.475, 230.05, 0)
    tausche_fp('C248', C0603, 255.475, 228.55, 0)
    versetze('R218', 259.60, 233.62, 180)
    versetze('C239', 260.00, 236.60, 0)
    # 3,3 V: drei Vias unter dem Modul, breit zum Pin und weiter zu beiden Kondensatoren
    for y in (235.20, 236.00, 236.80):
        via(V33, 250.80, y)
    bahn(V33, 'F', [(250.80, 235.20), (250.80, 236.80)], 0.6)
    bahn(V33, 'F', [(250.80, 235.99), (254.70, 235.99)], 0.8)
    bahn(V33, 'F', [(254.70, 235.45), (254.70, 237.50)], 0.8)
    for y in (235.25, 237.95):
        via(V33, 259.05, y)
    bahn(V33, 'F', [(259.05, 235.25), (259.05, 237.95)], 0.4)
    for r, x, y in (('C405', 257.70, 237.50), ('C205', 257.70, 235.45), ('C510', 257.20, 233.30), ('C251', 257.75, 231.85), ('C250', 257.75, 230.05), ('C248', 257.20, 228.55)):
        q = P.pp(r, 2)
        via(GN, x, y)
        bahn(GN, 'F', [q, (x, y)], 0.3)
    masse('C239', 2)
    bahn(EN, 'F', [(252.75, 234.72), (253.70, 234.72), (254.00, 234.42), (257.89, 234.42), (258.69, 233.62)])
    bahn(EN, 'F', [(254.70, 234.42), (254.70, 233.62)])
    bahn('MOTION_IMON_ADC', 'F', [(252.75, 232.18), (254.80, 232.18)])
    bahn('MOTION_BUS_ADC', 'F', [(252.75, 230.91), (253.70, 230.91), (254.56, 230.05), (254.70, 230.05)])
    bahn('SYS_BUS_ADC', 'F', [(252.75, 229.64), (253.70, 229.64), (254.70, 228.64)])
    # ---------- linke Seite: Fühlerleitungen ----------
    MS, MA, TS, TA = 'TEMP_MAIN_SENSE', 'TEMP_MAIN_ADC', 'TEMP_MOTION_SENSE', 'TEMP_MOTION_ADC'
    wegwo(MA, lambda x, y, l: x > 232.8 and 235.6 < y < 236.1)
    weg(MA, 'B', (218.10, 235.75), (232.96, 235.75))
    wegwo(TA, lambda x, y, l: x > 233.7 and 234.6 < y < 235.1)
    weg(TA, 'B', (217.40, 235.05), (233.79, 235.05))
    umbenennen(MA, MS, lambda x, y, l: True)
    umbenennen(TA, TS, lambda x, y, l: True)
    for r, pin, net in (('TH20', 1, MS), ('R260', 2, MS), ('TH21', 1, TS), ('R261', 2, TS)):
        padnetz(r, pin, net)
    AS = 'MOTION_ARMED_SENSE'
    weg(AS, 'B', (200.58, 234.40), (232.96, 234.40))
    weg(AS, 'In2', (232.96, 234.40), (232.96, 231.10))
    wegvia(AS, 232.96, 234.40)
    bahn(AS, 'B', [(200.58, 234.40), (225.50, 234.40)])
    via(AS, 225.50, 234.40)
    bahn(AS, 'In2', [(225.50, 234.40), (228.70, 231.20), (232.86, 231.20), (232.96, 231.10)])
    teil('R527', 228.99, 234.90, 0)
    teil('R526', 228.99, 236.95, 0)
    tausche_fp('C253', C0603, 232.725, 234.90, 180)
    tausche_fp('C252', C0603, 232.725, 236.85, 180)
    bahn(TA, 'F', [(235.25, 234.72), (233.50, 234.72), (232.88, 234.10), (230.70, 234.10), (229.90, 234.90)])
    bahn(MA, 'F', [(235.25, 235.99), (230.40, 235.99), (229.90, 236.49), (229.90, 236.95)])
    bahn(MA, 'F', [(233.50, 235.99), (233.50, 236.85)])
    bahn(TS, 'B', [(217.40, 235.05), (226.90, 235.05)])
    via(TS, 226.90, 235.05)
    bahn(TS, 'F', [(226.90, 235.05), (228.08, 234.90)])
    bahn(MS, 'B', [(218.10, 235.75), (226.15, 235.75), (226.90, 236.50)])
    via(MS, 226.90, 236.50)
    bahn(MS, 'F', [(226.90, 236.50), (227.35, 236.95), (228.08, 236.95)])
    for y in (234.90, 236.85):
        via(GN, 231.00, y)
        bahn(GN, 'F', [(231.95, y), (231.00, y)])
    # ---------- Hauptfehler an Pin 28, Taster an Pin 23 ----------
    MF, CF, LD = 'MAIN_FAULT_ESP_N', 'CHOP_FAULT_ESP_N', 'LED_DATA_3V3'
    weg(LD, 'F', (231.00, 222.50), (231.00, 218.70))
    weg(LD, 'F', (231.32, 222.50), (231.00, 222.50))
    weg(LD, 'F', (231.32, 225.60), (231.32, 222.50))
    bahn(LD, 'F', [(231.00, 218.70), (231.00, 223.35), (231.32, 223.67), (231.32, 225.60)])
    weg(MF, 'F', (235.25, 222.02), (233.82, 222.02))
    weg(MF, 'F', (233.82, 222.02), (231.98, 223.86))
    schiebe_via(MF, (231.98, 223.86), (231.98, 223.95))
    for a, b in (((233.10, 221.57), (232.90, 221.80)), ((232.90, 221.80), (232.70, 221.80)), ((232.70, 221.80), (231.90, 221.00))):
        weg('ESP_BOOT_N', 'F', a, b)
    teil('C511', 232.70, 222.97, 0)
    bahn(MF, 'F', [(235.25, 222.02), (234.00, 222.02), (233.84, 222.18), (232.25, 222.18), (231.93, 222.50), (231.93, 222.97), (231.98, 223.95)])
    wegwo(CF, lambda x, y, l: l == 'B' and 232.2 < x < 232.8 and 222.4 < y < 224.7)
    schiebe_via(CF, (232.30, 224.63), (232.40, 224.69))
    punkt(CF, 'F', (233.50, 225.83), (233.54, 225.83))
    bahn(CF, 'B', [(232.30, 222.50), (231.34, 223.46), (231.34, 224.26), (231.77, 224.69), (232.40, 224.69)])
    via(GN, 232.95, 224.00)
    bahn(GN, 'F', [(233.48, 222.97), (233.20, 223.60), (232.95, 224.00)])
    BI = 'BUTTON_INT_N'
    wegwo(BI, lambda x, y, l: l == 'F' and 240.7 < x < 242.0 and 217.0 < y < 219.6)
    teil('C512', 240.10, 217.05, 180)
    bahn(BI, 'F', [(240.82, 219.50), (240.82, 217.05), (241.89, 217.06)])
    via(GN, 239.00, 216.05)
    bahn(GN, 'F', [(239.32, 217.05), (239.00, 216.05)])
    # ---------- EN: vom ESP32 zum Dienststecker und zu U29, SW_RESET_N zu R218 ----------
    bahn(EN, 'F', [(252.75, 234.72), (251.60, 234.72), (251.28, 234.40), (249.60, 234.40)])
    via(EN, 249.60, 234.40)
    verbinde(EN, (249.60, 234.40, 'B'), pad_xy('R532', 2), layers=('F', 'B', 'In1'))
    verbinde(EN, pad_xy('U29', 6), pad_xy('R532', 2), layers=('F', 'B', 'In1'))
    SR = 'SW_RESET_N'
    v = P.own_via_near(SR, 207.2, 218.3, 1.5)
    verbinde(SR, pad_xy('R218', 1), (v[1], v[2], 'F'), layers=('F', 'B', 'In1'))
    teil('TP44', 144.0, 196.0)                       # Messpunkte mit Loch, Rand mehr als 3 mm neben fremden Lötflächen
    bahn(SR, 'In2', [(144.00, 196.00), (144.00, 194.30)])
    teil('R535', 200.3, 246.4, 0)                    # Ableitwiderstand an EN, falls SW_RESET_N oder R218 offen ist
    bahn(EN, 'F', [(199.39, 246.40), (198.55, 245.55)])
    masse('R535', 2)
    # ---------- lose Enden an den alten Plätzen ----------
    stummel([SR, 'SYS_BUS_ADC', 'MOTION_BUS_ADC', 'MOTION_IMON_ADC', MS, TS, 'PB_CONNECTOR', 'PB_RAW_N', 'WAKE_KILL'])


def drei():
    GN, V33, TX = 'LOGIC_GND', 'V3V3', 'CAN_TX'
    # --- CAN_TX auf In2 neben CAN_RX legen: Die 3,3-V-Fläche wird nur noch einmal durchschnitten
    for a, b in (((193.63, 243.37), (201.76, 235.24)), ((201.76, 235.24), (215.05, 235.24)), ((215.05, 235.24), (221.01, 229.28)),
                 ((221.01, 229.28), (236.01, 229.28)), ((236.01, 229.28), (238.52, 226.77))):
        weg(TX, 'In2', a, b)
    bahn(TX, 'In2', [(193.63, 243.37), (213.59, 243.37), (226.91, 230.05), (235.24, 230.05), (238.52, 226.77)])
    for a, b in (((206.23, 236.96), (207.02, 237.75)), ((207.02, 237.75), (218.78, 237.75)), ((218.78, 237.75), (219.40, 237.13))):
        weg(V33, 'In2', a, b)
    wegwo(V33, lambda x, y, l: 217.9 < x < 219.5 and 236.8 < y < 237.2)
    via(V33, 219.50, 236.45)
    bahn(V33, 'F', [(218.00, 236.91), (218.70, 236.91), (219.50, 236.45)])
    wegwo(GN, lambda x, y, l: 219.9 < x < 222.3 and 228.5 < y < 237)
    z = [z for z in P.b.Zones() if z.GetZoneName() == 'A2/3V3_ESP_FEED']
    assert len(z) == 1
    o = z[0].Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in ((217.0, 228.5), (219.0, 228.5), (219.0, 214.0), (267.0, 214.0), (267.0, 238.5), (217.0, 238.5)):
        o.Append(MM(x), MM(y))
    # --- beide 3,3-V-Flächen stoßen bei x = 217 nur aneinander: breite Bahn darüber
    bahn(V33, 'In2', [(215.90, 233.90), (218.00, 233.90)], 2.0)
    # --- U27, U50: zweites Via; U51: je Versorgungsanschluss und Masse ein eigenes Via
    via(V33, 199.30, 207.78)
    bahn(V33, 'F', [(199.35, 208.60), (199.30, 207.78)])
    via(V33, 211.60, 237.40)
    bahn(V33, 'F', [(211.60, 238.03), (211.60, 237.40)])
    wegwo(V33, lambda x, y, l: l == 'F' and 210.99 < x < 214.5 and 239.3 < y < 241 and not (abs(y - 239.32) < 0.01 and x > 211.5))
    bahn(V33, 'F', [(211.60, 239.32), (210.95, 239.32)])
    via(V33, 214.40, 240.75)
    bahn(V33, 'F', [(214.40, 239.97), (214.40, 240.75)])
    via(GN, 211.60, 240.75)
    bahn(GN, 'F', [(211.60, 239.97), (211.60, 240.75)])
    # --- Rücklesung der Freigabe: Ableitwiderstand an der Leitung zum ESP32
    PS = 'MOTION_PERMIT_SENSE'
    teil('R536', 222.8, 231.0, 0)
    via(PS, 222.52, 231.80)
    bahn(PS, 'B', [(222.52, 231.80), (222.52, 231.10)])
    bahn(PS, 'F', [(221.89, 231.00), (222.52, 231.80)])
    erde('R536', 2, 224.16, 231.78)


def hall():
    """A4-15: Fühlersignal vom Stecker J24 zuerst über die Schutzdiode D402, dann zu R403 und R404."""
    HS = 'HALL_SIGNAL'
    wegwo(HS, lambda x, y, l: l == 'F' and x > 274.05)
    wegwo(HS, lambda x, y, l: l == 'F' and 273.55 < x < 274.95 and 233.9 < y < 234.4)
    bahn(HS, 'F', [(273.60, 234.00), (273.90, 234.30), (274.90, 234.30), (275.12, 234.08), (275.12, 231.55), (274.60, 231.03), (274.30, 230.60), (274.12, 230.12)])
    bahn(HS, 'F', [(274.12, 230.12), (274.42, 230.12), (274.72, 230.42), (275.40, 231.10), (276.10, 231.10), P.pp('R403', 1)])
    bahn(HS, 'F', [P.pp('R403', 1), (275.52, 233.00), (275.52, 235.71), P.pp('R404', 1)])


def reste():
    """Masse-, 3,3-V- und Signalstummel an den alten Plätzen verschobener oder entfallener Bauteile."""
    GN = 'LOGIC_GND'
    for fenster in ((145.9, 173.5, 147.3, 174.1), (72.5, 61.9, 75, 63.1), (27.1, 225.5, 27.4, 226.6), (131.9, 166.9, 133.1, 167.3),
                    (171.9, 83.6, 173.4, 84.1), (120.9, 218.1, 122.9, 219.2), (133.9, 175.1, 134, 178.1)):
        wegwo(GN, lambda x, y, l: fenster[0] < x < fenster[2] and fenster[1] < y < fenster[3])
    weg(GN, 'F', (173.52, 83.66), (172.29, 83.66))
    weg(GN, 'F', (72.25, 62.70), (72.57, 63.03))
    weg(GN, 'F', (72.25, 61.02), (72.25, 62.70))
    weg(GN, 'F', (73.02, 60.24), (72.25, 61.02))
    wegvia(GN, 73.02, 60.24)
    weg('SW_RESET_N', 'F', (103.09, 155.00), (101.11, 155.00))
    weg('SW_RESET_N', 'F', (101.11, 155.00), (98.06, 151.95))
    weg(GN, 'F', (134.64, 174.46), (133.95, 175.15))
    wegwo('V3V3', lambda x, y, l: 206.6 < x < 207.7 and 227.9 < y < 228.2)
    for net, x, y in (('WAKE_KILL', 121.00, 220.91), ('SW_RESET_N', 103.09, 155.00)):
        weg(net, 'F', (x, y), (x, y))


def punkte():
    """TP46 steht in der Fläche CHOP_GND und braucht keine Bahn (Platz mit stellen_messpunkt gesucht)."""
    teil('TP46', 209.0, 179.0)


if __name__ == '__main__':
    if not TEILE:
        sys.exit(__doc__)
    for t in TEILE:
        globals()[t]()
    fertig()
