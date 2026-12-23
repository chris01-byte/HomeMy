#!/usr/bin/env python3
"""A4 Schritt 4: Abschluss der Leiterplatte (nach Schritt 3).

Aufruf:  /usr/bin/python3 a4_schritt4_abschluss.py <kicad-ordner> <teil> [<teil> ...]

Teile, jeder wird genau einmal angewandt, in dieser Reihenfolge (Kennungen siehe AENDERUNGSLISTE_A4.md):
  messpunkte       A4-18: Abstand der Messpunkte zu fremden Lötflächen
  ringe_loecher    A4-23: kupferfreie Ringe um die Befestigungslöcher
  vias_einzeln     A4-22: enge Stellen von Hand
  vias_neben_pads  A4-22: Vias mindestens 0,20 mm neben Lötflächen
  efuse_ausgang    A4-21: Minus von C22 und C27 breit anbinden
  naht             A4-25: Teilfläche der Minusseite neben U2 anbinden
  zweite_vias      A4-13: zweites Via an jeder Stelle der Freigabe- und Weckkette
  waermefallen     A4-22: schmale Anbindung kleiner Bauteile an große Flächen
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a4_bauteil_hilfen import *  # noqa: E402,F401,F403
import a4_geometrie  # noqa: E402
from a4_bauteil_hilfen import S4, HV, _nah, _pads, _rechteck, masse, stummel, tp_setzen, geo, ringe, kein_kupfer, gruppe, LNAME  # noqa: E402

TEILE = sys.argv[2:]


# Neue Plätze der Messpunkte (x, y) und Anschlusspunkt am Netz (x, y, Lage); gesucht mit tp_neu() aus den Hilfen
TP_NEU = {
    'TP19': (143.00, 190.00, (143.000, 191.472, 'F')),
    'TP26': (230.75, 165.50, (230.669, 165.581, 'F')),
    'TP27': (188.50, 171.75, (188.568, 171.818, 'F')),
    'TP30': (221.25, 219.75, (216.700, 215.000, 'F')),
    'TP34': (215.00, 211.25, (214.334, 213.100, 'F')),
    'TP23': (187.25, 201.25, (185.864, 200.666, 'F')),
}


def messpunkte():
    """A4-18: Messpunkte mindestens 3 mm neben fremde Lötflächen, TP30 und TP34 aus dem 42-V-Bereich."""
    weg('V3V3', 'F', (198.00, 201.00), (198.00, 202.50))
    versetze('TP14', 196.0, 200.75)
    bahn('V3V3', 'F', [(196.00, 200.75), (196.25, 200.75), (198.00, 202.50)], 0.25)
    for r in TP_NEU:                                 # Stichleitungen am alten Platz entfernen
        P.fp(r).SetPosition(V(-60, -60))
        stummel([P.pad(r, '1').GetNetname()])
    for r, (x, y, q) in TP_NEU.items():
        tp_setzen(r, x, y, q)
    CF = 'CHOP_FAULT_N'
    weg(CF, 'F', (196.00, 189.00), (194.70, 189.00))
    wegvia(CF, 194.70, 189.00)
    weg(CF, 'B', (194.70, 189.00), (194.70, 213.90))
    versetze('TP29', 194.5, 195.75)
    via(CF, 194.70, 197.60)
    bahn(CF, 'B', [(194.70, 197.60), (194.70, 213.90)])
    bahn(CF, 'F', [(194.70, 197.60), (194.50, 195.75)])
    versetze('TP37', 46.75, 186.75)                  # liegt auf der Bahn PC_EFUSE_FAULT_N
    stummel(['PC_EFUSE_FAULT_N'])
    PG, LF, LG = 'PC_EFUSE_PGOOD', 'LOGIC_EFUSE_FAULT_N', 'LOGIC_EFUSE_PGOOD'
    weg(PG, 'In2', (40.73, 181.34), (37.43, 181.34))
    wegvia(PG, 37.43, 181.34)
    weg(PG, 'F', (37.43, 181.34), (38.66, 181.34))
    weg(PG, 'F', (38.66, 181.34), (39.00, 181.00))
    versetze('TP38', 42.0, 182.5)
    via(PG, 40.73, 181.34)
    bahn(PG, 'F', [(40.73, 181.34), (42.00, 182.50)])
    wegwo(LF, lambda x, y, l: x < 96 and not (l == 'F' and x > 91.9))
    weg(LF, 'In2', (95.86, 176.63), (96.31, 177.09))
    wegvia(LF, 96.31, 177.09)
    versetze('TP39', 103.0, 180.75)
    bahn(LF, 'F', [(96.31, 177.09), (97.72, 178.50), (100.75, 178.50), (103.00, 180.75)])
    weg(LG, 'F', (97.25, 171.00), (89.00, 171.00))
    versetze('TP40', 90.5, 169.5)
    # mehr als 1 mm neben C27 Pin 2: Näher daran ordnet die KiCad-Prüfung die 0,2-mm-Bahn der Leistungsklasse des Pads zu
    weg(LG, 'F', (97.96, 171.71), (97.25, 171.00))
    weg(LG, 'F', (97.96, 173.30), (97.96, 171.71))
    bahn(LG, 'F', [(97.96, 173.30), (97.96, 171.51), (97.70, 171.25), (92.25, 171.25), (90.50, 169.50)])


def ringe_loecher():
    """A4-23: kupferfreie Ringe außen um die Befestigungslöcher, passend für Scheiben und Abstandshalter bis 7 mm."""
    for r in ('H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'H7', 'H8', 'H9', 'H10'):
        c = P.fp(r).GetPosition()
        if r == 'H10':                               # Überspannungsteiler von U3 um den Ring herumführen
            OV = 'PC_OVP'
            weg(OV, 'F', (21.30, 173.21), (21.59, 173.50))
            weg(OV, 'F', (21.59, 173.50), (27.00, 178.91))
            bahn(OV, 'F', [(21.30, 173.21), (22.65, 173.60), (24.40, 175.35), (25.15, 177.60), (25.15, 178.20), (25.86, 178.91), (27.00, 178.91)])
        for lage in ('F', 'B'):
            kein_kupfer(lage, mm(c.x), mm(c.y), 4.1 if r == 'H9' else 3.8, f'A4/{r}_ohne_Kupfer_{lage}')


def vias_einzeln():
    """A4-22: Vias an engen Stellen, für die Bauteile oder Bahnen etwas weichen müssen."""
    # --- R421: 0,7 mm nach unten, das Via kommt über die Lötfläche
    NT, NC, MB = 'CHOP_NTC', 'CHOP_NTC_CMP', 'MOTION_BUS_P'
    wegwo(NT, lambda x, y, l: l in 'FV' and 180.6 < x < 181.3 and 179.6 < y < 180.4)
    weg(NT, 'B', (180.70, 178.00), (180.70, 180.30))
    wegwo(NC, lambda x, y, l: l == 'F' and 181.1 < x < 182.6 and 180.2 < y < 181.7, vias=False)
    c = P.fp('R421').GetPosition()
    versetze('R421', mm(c.x), round(mm(c.y) + 0.70, 3))
    x1, y1 = P.pp('R421', 1)
    x2, y2 = P.pp('R421', 2)
    weg(MB, 'In2', (168.70, 179.69), (187.65, 179.69))
    bahn(MB, 'In2', [(168.70, 179.69), (180.00, 179.69), (180.51, 180.20), (181.69, 180.20), (182.20, 179.69), (187.65, 179.69)])
    via(NT, 181.19, 179.42)
    bahn(NT, 'B', [(180.80, 178.11), (181.19, 178.50), (181.19, 179.42)])
    bahn(NT, 'F', [(181.19, 179.42), (x1, y1)])
    weg(NC, 'F', (182.90, 180.30), (182.50, 180.30))
    bahn(NC, 'F', [(182.30, 180.30), (182.90, 180.30), (182.90, 181.80), (182.43, y2), (x2, y2)])
    # --- C503: 0,35 mm nach rechts, Platz für das Via der Messleitung
    c = P.fp('C503').GetPosition()
    versetze('C503', round(mm(c.x) + 0.35, 3), mm(c.y))
    schiebe_via('BATT_N', (185.10, 94.50), (185.45, 94.50))
    schiebe_via('MOTION_CSP_F', (180.30, 94.40), (180.20, 94.40))
    # --- R21: Bahn MAIN_CAP und Masche von SYS_BUS_P auf In1 weichen nach links
    CAP, SYS = 'MAIN_CAP', 'SYS_BUS_P'
    for a, b in (((66.10, 95.85), (66.10, 98.75)), ((66.10, 98.75), (67.01, 99.66)), ((66.95, 95.00), (66.10, 95.85)), ((70.53, 95.00), (66.95, 95.00))):
        weg(CAP, 'F', a, b)
    bahn(CAP, 'F', [(70.53, 95.00), (66.65, 95.00), (65.80, 95.85), (65.80, 98.45), (67.01, 99.66)])
    for a, b in (((66.19, 92.47), (65.915, 92.74)), ((66.19, 101.41), (65.915, 101.145)), ((66.19, 100.40), (65.915, 100.165))):
        punkt(SYS, 'In1', a, b)
    c = P.fp('R21').GetPosition()
    versetze('R21', round(mm(c.x) + 0.03, 3), mm(c.y))
    schiebe_via('MAIN_KELVIN_P', (66.80, 96.60), (66.515, 96.60))
    # --- U2 Pin 13: Via unter dem Baustein weiter weg von der Lötfläche
    punkt('MOTION_PU', 'F', (169.00, 100.33), (168.80, 100.53))
    punkt('MOTION_PU', 'F', (169.00, 101.60), (168.80, 101.40))
    schiebe_via('MOTION_COMMON', (170.10, 100.25), (169.92, 100.33))
    # --- U400: Bahn CHOP_READY_N weiter außen herum
    CR = 'CHOP_READY_N'
    wegwo(CR, lambda x, y, l: l == 'F' and 146.6 < x < 149.7 and 207.1 < y < 210.45 and not (x < 148.7 and y > 210.3), vias=False)
    wegwo(CR, lambda x, y, l: l == 'F' and 148.55 < x < 149.7 and 210.35 < y < 210.45, vias=False)
    bahn(CR, 'F', [(146.70, 207.20), (149.30, 207.20), (150.60, 208.50), (150.60, 209.80), (150.00, 210.40), (148.60, 210.40)])
    wegwo('LOGIC_GND', lambda x, y, l: 147.9 < x < 149.0 and 209.3 < y < 209.7)
    via('LOGIC_GND', 149.45, 209.65)
    bahn('LOGIC_GND', 'F', [P.pp('U400', 3), (149.23, 209.43), (149.45, 209.65)])
    # --- U10 Pin 24: Via außen vor dem Pin, ESP_WDI auf In1 weicht aus
    WD, PS = 'ESP_WDI', 'MOTION_PERMIT_SENSE'
    weg(WD, 'In1', (239.00, 218.22), (242.64, 218.22))
    weg(WD, 'In1', (239.00, 233.50), (239.00, 218.22))
    bahn(WD, 'In1', [(242.64, 218.22), (242.64, 221.00), (239.00, 224.64), (239.00, 233.50)])
    wegwo(PS, lambda x, y, l: l in 'FV' and 239.5 < x < 239.7 and 219.4 < y < 219.9)
    weg(PS, 'B', (238.50, 220.90), (239.60, 219.80))
    for x in (239.40, 240.20):                       # gleich doppelt, unter C512
        via(PS, x, 218.15)
    bahn(PS, 'F', [(239.56, 219.50), (239.56, 218.15)])
    for lage in ('F', 'B'):
        bahn(PS, lage, [(239.40, 218.15), (239.56, 218.15), (240.20, 218.15)])
    bahn(PS, 'B', [(239.56, 218.15), (239.56, 219.84), (238.50, 220.90)])
    # --- C206 (3,3 V) 1,0 mm neben C241 (42 V), 3,3-V-Via weg von der Messleitung auf In2
    V33, IV = 'V3V3', 'INA_VBUS'
    for a, b in (((33.45, 80.00), (33.45, 82.05)), ((33.45, 82.05), (34.47, 83.07)), ((34.47, 83.07), (36.05, 83.07))):
        weg(IV, 'F', a, b)
    bahn(IV, 'F', [(33.45, 80.00), (33.45, 82.65), (33.97, 83.17), (35.95, 83.17), (36.05, 83.07)])
    weg(V33, 'F', (34.45, 81.00), (34.90, 81.45))
    weg(V33, 'F', (34.90, 81.45), (34.90, 82.00))
    weg(V33, 'B', (34.90, 82.00), (32.10, 83.80))
    wegvia(V33, 34.90, 82.00)
    versetze('C206', 35.50, 81.20)
    versetze('C241', 35.00, 78.00)
    via(V33, 34.40, 82.45)
    bahn(V33, 'F', [P.pp('C206', 1), (34.40, 82.45)], 0.25)
    bahn(V33, 'B', [(34.40, 82.45), (32.10, 83.80)], 0.25)
    # --- Meldeleitung und Fühlerleitung an der 42-V-Lötfläche von C501 vorbei
    MF, TM = 'MAIN_FAULT_N', 'TEMP_MAIN_SENSE'
    weg(MF, 'In2', (128.45, 105.49), (73.84, 105.49))
    bahn(MF, 'In2', [(73.84, 105.49), (96.90, 105.49), (97.50, 104.89), (101.50, 104.89), (102.10, 105.49), (128.45, 105.49)])
    weg(TM, 'In1', (90.00, 108.59), (106.09, 108.59))
    bahn(TM, 'In1', [(90.00, 108.59), (96.70, 108.59), (97.30, 109.19), (101.50, 109.19), (102.10, 108.59), (106.09, 108.59)])


def vias_neben_pads():
    """A4-22: Vias mindestens 0,20 mm neben Lötflächen; ausgenommen die verschlossenen Vias in den Kühlflächen von U3 und U4."""
    pads = []
    for f in P.b.GetFootprints():
        for q in f.Pads():
            if q.GetNumber() and q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and q.IsOnLayer(pcbnew.F_Cu) and not (f.GetReference() in ('U3', 'U4') and q.GetNumber() == '25'):
                k = q.GetBoundingBox()
                pads.append(((mm(k.GetX()), mm(k.GetY()), mm(k.GetRight()), mm(k.GetBottom())), f.GetReference(), q))
    faelle = []
    for t in [t for t in P.b.GetTracks() if t.GetClass() == 'PCB_VIA']:
        x, y, r = mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)) / 2
        g = t.GetParentGroup()
        if g is not None and g.GetName() == 'EFUSE_KUEHLFLAECHE':
            continue
        nah = [(ref, q) for k, ref, q in pads if _rechteck(x, y, k) < r + 0.2 - 1e-3]
        if nah:
            faelle.append((t, x, y, nah, g))
    fest, G = 0, geo(True)
    for t, x, y, nah, g in sorted(faelle, key=lambda f: (f[1], f[2])):
        net, d, h = t.GetNetname(), mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrillValue())
        enden = [s for s in P.b.GetTracks() if s.GetClass() != 'PCB_VIA' and s.GetNetname() == net and (_nah(s.GetStart(), (x, y), 0.02) or _nah(s.GetEnd(), (x, y), 0.02))]
        andere = [((mm(s.GetEnd().x), mm(s.GetEnd().y)) if _nah(s.GetStart(), (x, y), 0.02) else (mm(s.GetStart().x), mm(s.GetStart().y)), mm(s.GetWidth()), LNAME[s.GetLayer()]) for s in enden]
        zonen = [l for l in LAY if P.fill_hit(net, x, y, l)]
        # Lötfläche, in der das Via liegt und an der keine Bahn endet: kurze Bahn ergänzen
        dazu = [((mm(q.GetPosition().x), mm(q.GetPosition().y)), 0.2) for ref, q in nah
                if q.GetNetname() == net and not any(l == 'F' for _, _, l in andere) and not P.fill_hit(net, x, y, 'F')]
        G.weg(t, *enden)
        neu = None
        for stufe, (nx, ny, _) in [(0, q) for q in ringe(x, y, 0.05, 1.8)] + [(1, q) for q in ringe(x, y, 0.05, 1.8)]:
            if not G.via_frei(net, nx, ny, d, h):
                continue
            if zonen and not (all if stufe == 0 else any)(P.fill_hit(net, nx, ny, l) for l in zonen):
                continue
            if all(G.bahn_frei(net, a, (nx, ny), w, l) for a, w, l in andere) and all(G.bahn_frei(net, a, (nx, ny), w, 'F') for a, w in dazu):
                neu = (nx, ny)
                break
        if neu is None:
            OFFEN.append(f'Via {net} ({x:.2f}, {y:.2f}) an {nah[0][0]}: kein Platz')
            G.dazu(t, *enden)
            continue
        P.rm(t)
        v = P.via(net, *neu, d, h)
        if g is not None:
            gruppe(g.GetName(), [v])
        for s in enden:
            if _nah(s.GetStart(), (x, y), 0.02):
                s.SetStart(V(*neu))
            else:
                s.SetEnd(V(*neu))
        for a, w in dazu:
            G.dazu(*bahn(net, 'F', [a, neu], w))
        G.dazu(v, *enden)
        fest += 1
        P.log.append(f'Via {net} an {nah[0][0]}.{nah[0][1].GetNumber()}: ({x:.2f} | {y:.2f}) -> ({neu[0]:.2f} | {neu[1]:.2f})')
    P.log.append(f'{fest} von {len(faelle)} Vias versetzt')


def efuse_ausgang():
    """A4-21: Minus der Ausgangskondensatoren C22 und C27 breit und mit zwei Vias statt über eine 0,2 mm breite Bahn."""
    GN = 'BATT_N'
    for dx, ref, x1, y1, vias in ((0.0, 'C27', 98.7, 170.75, ((94.1, 168.7), (97.9, 168.7))), (-50.0, 'C22', 49.0, 171.2, ((44.1, 168.7), (47.95, 168.9)))):
        flaeche(GN, 'F', (93.45 + dx, 168.1, x1, y1), f'A4/{ref}_BATT_N')
        for x, y in vias:
            via(GN, x, y, 0.8, 0.4)
        if ref == 'C27':                             # Bezugsvia vom Rand in die Fläche rücken
            v = P.own_via_near(GN, 97.74, 170.44, 0.2)
            schiebe_via(GN, v[1:], (98.35, 170.25))
            wegwo(GN, lambda x, y, l: l == 'F' and 95.9 < x < 98.4 and 169.4 < y < 170.7, vias=False)
        # die schmale Bahn vom Pad zum Bezugsvia liegt jetzt in der Fläche und entfällt
        wegwo(GN, lambda x, y, l: l == 'F' and 95.9 + dx < x < 98.5 + dx and 169.4 < y < 170.7, vias=False)


def naht():
    """A4-25: Teilfläche BATT_N auf der Rückseite rechts von U2 hing an einem einzigen kleinen Via; drei weitere in die Fläche auf In2."""
    G, n = geo(True), 0
    for x0, y0 in ((174.0, 107.5), (188.0, 107.5), (202.0, 107.5)):
        for x, y, _ in ringe(x0, y0, 0.0, 4.0, schritt=0.2):
            if G.via_frei('BATT_N', x, y, 0.8, 0.4) and all(P.fill_hit('BATT_N', x, y, l, 0.5) for l in ('In2', 'B')):
                G.dazu(via('BATT_N', x, y, 0.8, 0.4))
                n += 1
                break
        else:
            OFFEN.append(f'Naht-Via bei ({x0}, {y0}): kein Platz')
    P.log.append(f'{n} Naht-Vias gesetzt')
    # Unter U2 ist die Fläche auf In2 durch Vias und Messleitungen geteilt: Teil mit dem Masse-Via von C506 zu Pin 6 führen
    v = P.own_via_near('BATT_N', 168.95, 96.20, 0.5)
    q = P.own_via_near('BATT_N', 165.03, 97.30, 0.3)
    bahn('BATT_N', 'B', [v[1:], (167.90, 96.20), (166.80, 97.30), q[1:]], 0.3)
    # 3,3-V-Teilfläche auf In2 rechts neben der Freigabeleitung (R263, U65): an die 3,3-V-Bahn auf In1 anbinden
    G, gesetzt = geo(True), []
    for i in range(0, 60):
        y = round(224.9 + 0.1 * i, 2)
        if all(abs(y - q) > 1.5 for q in gesetzt) and G.via_frei('V3V3', 206.23, y) and P.fill_hit('V3V3', 206.23, y, 'In2', 0.35):
            G.dazu(via('V3V3', 206.23, y))
            gesetzt.append(y)
            if len(gesetzt) == 2:
                break
    P.log.append(f'3,3-V-Vias auf der In1-Bahn x = 206,23: y = {gesetzt}')
    if not gesetzt:
        OFFEN.append('3,3-V-Teilfläche bei R263: kein Platz für ein Via')


# Netze der Stopp-, Watchdog- und Weckkette: Hinter jedem Via hängt eine Schutzfunktion
KETTEN = ['MOTION_PERMIT_RAW', 'MOTION_PERMIT', 'MOTION_LOCAL_OK', 'MOTION_FAULTS_OK', 'MOTION_ARMED', 'MOTION_GATE_EN', 'MOTION_INP_U2',
          'ESP_WDO_N', 'ESP_WDI', 'ESP_CHIP_EN', 'SW_RESET_N', 'MOTION_FLT_N', 'MOTION_TEMP_FLT_N', 'CHOP_FAULT_N', 'MOTION_FLT_U2', 'MOTION_TFLT_U2',
          'AON_3V3', 'AON_WAKE_EN', 'AON_RESET_N', 'WAKE_RAW_EN', 'WAKE_KILL', 'PB_CONNECTOR', 'PB_PRESSED', 'PB_RELEASED', 'PB_LTC_N',
          'BUTTON_ARM_SET_N', 'MAIN_LATCH_OK', 'MAIN_FAULT_SET_N', 'MAIN_FAULT_N', 'MAIN_EN', 'SW_RESET_ASSERTED', 'SW_BROWNOUT', 'SW_POWER_CLK']
KETTEN += ['MOTION_PERMIT_SENSE',
           # Gate- und Messleitungen der beiden Hauptschalter
           'MAIN_HGATE', 'MAIN_DGATE', 'MOTION_GATE_DRIVE', 'MAIN_VS', 'MAIN_KELVIN_P', 'MAIN_KELVIN_N', 'MOTION_KELVIN_P', 'MOTION_KELVIN_N',
           'MOTION_CSP_F', 'MOTION_CSN_F',
           # Bremschopper mit 46-V- und Temperaturabschaltung
           'CHOP_10V', 'CHOP_GATE', 'CHOP_NTC', 'CHOP_NTC_CMP', 'CHOP_OV_OK', 'CHOP_QUALIFY_N', 'CHOP_REF2V5', 'CHOP_REQUEST', 'CHOP_SENSE',
           'CHOP_TEMP_HIGH', 'CHOP_THERMAL_OK']
EINZELNE = [('MOTION_BUS_P', 184.67, 158.89)]        # speist die Teiler R302 (Chopper) und R308 (46-V-Stufe)
AUSLASSEN = [('ESP_WDI', 219.40, 241.54)]            # ein zweites Via trennte dort die Massefläche um R236 ab; ein Riss führt zu „aus“
KETTEN_3V3 = (160.0, 205.0, 204.0, 236.0)            # 3,3 V an U27, U28, U29, U50, U54, U61
KETTEN_MASSE = [('U61', 3), ('R238', 2), ('R506', 2), ('U54', 2), ('U29', 2), ('U28', 2), ('U50', 2), ('U27', 4), ('U25', 2), ('U23', 1), ('U23', 4), ('U22', 3), ('U19', 4), ('U16', 4)]


def _erreichbar(bahnen, lage, a, r=3.0):
    """Punkte, die von a aus auf dieser Lage über Bahnen desselben Netzes im Umkreis r erreichbar sind."""
    st = [((mm(s.GetStart().x), mm(s.GetStart().y)), (mm(s.GetEnd().x), mm(s.GetEnd().y))) for s in bahnen if LNAME[s.GetLayer()] == lage]
    da, offen = [a], [a]
    while offen:
        p0 = offen.pop()
        for u, v in st:
            for e, f in ((u, v), (v, u)):
                if math.hypot(e[0] - p0[0], e[1] - p0[1]) < 0.1 and math.hypot(f[0] - a[0], f[1] - a[1]) < r and all(math.hypot(f[0] - d[0], f[1] - d[1]) > 0.02 for d in da):
                    da.append(f)
                    offen.append(f)
    return da


def _knick(G, net, a, b, w, lage):
    """Freier Weg von a nach b mit höchstens einem Knick oder None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = min(abs(dx), abs(dy))
    sx, sy = math.copysign(m, dx), math.copysign(m, dy)
    for k in ((), ((b[0], a[1]),), ((a[0], b[1]),), ((a[0] + sx, a[1] + sy),), ((b[0] - sx, b[1] - sy),)):
        pts = [a, *((round(q[0], 3), round(q[1], 3)) for q in k), b]
        if all(math.hypot(u[0] - v[0], u[1] - v[1]) < 1e-3 or G.bahn_frei(net, u, v, w, lage) for u, v in zip(pts, pts[1:])):
            return [u for i, u in enumerate(pts) if i == 0 or math.hypot(u[0] - pts[i - 1][0], u[1] - pts[i - 1][1]) > 1e-3]
    return None


def zweite_vias():
    """A4-13: zweites Via neben jedes einzelne Via der Freigabe- und Weckkette, der Gate- und Messleitungen und des Choppers, zweites
    Masse-Via an den Bausteinen. Mindestens 0,8 mm Mittenabstand: So bleiben 0,2 mm zwischen den Lötringen."""
    G, n, ohne = geo(True), 0, []
    m = 0
    for ref, pin in KETTEN_MASSE:
        x, y = P.pp(ref, pin)
        wege = [(s, e) for s, e in ((s, e) for s in P.b.GetTracks() if s.GetNetname() == 'LOGIC_GND' and s.GetClass() != 'PCB_VIA' and s.GetLayer() == pcbnew.F_Cu
                                    and P.pad(ref, pin).HitTest(s.GetStart() if not P.pad(ref, pin).HitTest(s.GetEnd()) else s.GetEnd()) for e in (s,))]
        n_vias = sum(1 for t in P.b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'LOGIC_GND' and
                     any(_nah(t.GetPosition(), (mm(q.x), mm(q.y)), 0.25) for s, _e in wege for q in (s.GetStart(), s.GetEnd())))
        if n_vias >= 2:                              # schon zwei Vias an diesem Pin
            m += 1
            continue
        for nx, ny, _ in ringe(x, y, 0.6, 3.5, schritt=0.1, winkel=36):
            if G.via_frei('LOGIC_GND', nx, ny) and any(P.fill_hit('LOGIC_GND', nx, ny, l) for l in ('In1', 'B')) and G.bahn_frei('LOGIC_GND', (x, y), (nx, ny), 0.2, 'F'):
                v = P.own_via_near('LOGIC_GND', nx, ny, 0.79)
                if v is not None:
                    continue
                G.dazu(via('LOGIC_GND', nx, ny), *bahn('LOGIC_GND', 'F', [(x, y), (nx, ny)]))
                m += 1
                break
        else:
            ohne.append(f'LOGIC_GND an {ref}.{pin}')
    x0, y0, x1, y1 = KETTEN_3V3
    def im_feld(t):
        return x0 < mm(t.GetPosition().x) < x1 and y0 < mm(t.GetPosition().y) < y1
    alle = [t for t in P.b.GetTracks() if t.GetClass() == 'PCB_VIA' and
            ((mm(t.GetWidth(pcbnew.F_Cu)) < 0.7 and (t.GetNetname() in KETTEN or (t.GetNetname() == 'V3V3' and im_feld(t)))) or
             any(t.GetNetname() == e and _nah(t.GetPosition(), (ex, ey), 0.05) for e, ex, ey in EINZELNE))]
    doppelt = 0
    for t in sorted(alle, key=lambda t: (t.GetNetname(), t.GetPosition().x, t.GetPosition().y)):
        net, x, y, d, h = t.GetNetname(), mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrillValue())
        bahnen = [s for s in P.b.GetTracks() if s.GetClass() != 'PCB_VIA' and s.GetNetname() == net]
        if any(net == e and math.hypot(x - ex, y - ey) < 0.1 for e, ex, ey in AUSLASSEN):
            ohne.append(f'{net} ({x:.2f} | {y:.2f})')
            continue
        lagen = {}
        for s in bahnen:
            if _nah(s.GetStart(), (x, y), 0.25) or _nah(s.GetEnd(), (x, y), 0.25):
                l = LNAME[s.GetLayer()]
                lagen[l] = max(lagen.get(l, 0.2), min(mm(s.GetWidth()), 0.5))
            elif a4_geometrie.pkt_seg(x, y, mm(s.GetStart().x), mm(s.GetStart().y), mm(s.GetEnd().x), mm(s.GetEnd().y)) < 0.05:
                lagen.setdefault(LNAME[s.GetLayer()], 0.2)               # Bahn läuft ohne Ende über das Via
        zonen = {l for l in LAY if P.fill_hit(net, x, y, l)}
        # schon doppelt: ein anderes Via desselben Netzes, auf jeder beteiligten Lage unmittelbar verbunden
        andere = [(mm(v.GetPosition().x), mm(v.GetPosition().y)) for v in alle if v.GetNetname() == net and 0.1 < math.hypot(mm(v.GetPosition().x) - x, mm(v.GetPosition().y) - y) < 2.5]
        if len(lagen) > 1 and any(all(l in zonen or any(math.hypot(q[0] - e[0], q[1] - e[1]) < 0.1 for e in _erreichbar(bahnen, l, (x, y))) for l in lagen) for q in andere):
            doppelt += 1
            continue
        for nx, ny, _ in ringe(x, y, d + 0.2, 2.6) if len(set(lagen) | zonen) > 1 else ():
            if G.via_frei(net, nx, ny, d, h) and all(P.fill_hit(net, nx, ny, l) for l in zonen) and all(G.bahn_frei(net, (x, y), (nx, ny), w, l) for l, w in lagen.items()):
                neu = [via(net, nx, ny, d, h)]
                for l, w in sorted(lagen.items()):
                    neu += bahn(net, l, [(x, y), (nx, ny)], w)
                G.dazu(*neu)
                n += 1
                break
        else:
            # weiter weg, mit einem Knick je Lage, auch an einen Nachbarpunkt derselben Bahn oder an die Lötfläche
            ziele = {}
            for l in lagen:
                ziele[l] = _erreichbar(bahnen, l, (x, y), 5.0)
                if l == 'F':
                    ziele[l] = ziele[l] + [(mm(q.GetPosition().x), mm(q.GetPosition().y)) for f in P.b.GetFootprints() for q in f.Pads() if q.GetNetname() == net and
                                           q.IsOnLayer(pcbnew.F_Cu) and any(q.HitTest(V(*e)) for e in ziele[l])]
            for nx, ny, _ in ringe(x, y, d + 0.2, 4.5, schritt=0.1) if len(set(lagen) | zonen) > 1 else ():
                if not G.via_frei(net, nx, ny, d, h) or not all(P.fill_hit(net, nx, ny, l) for l in zonen):
                    continue
                wege = {}
                for l, w in lagen.items():
                    for e in sorted(ziele[l], key=lambda e: math.hypot(e[0] - nx, e[1] - ny)):
                        wege[l] = _knick(G, net, e, (nx, ny), w, l)
                        if wege[l]:
                            break
                    if not wege.get(l):
                        break
                else:
                    neu = [via(net, nx, ny, d, h)]
                    for l, w in sorted(lagen.items()):
                        neu += bahn(net, l, wege[l], w)
                    G.dazu(*neu)
                    n += 1
                    break
            else:
                ohne.append(f'{net} ({x:.2f} | {y:.2f})')
    n += doppelt
    P.log.append(f'{n} von {len(alle)} Signal-Vias und {m} von {len(KETTEN_MASSE)} Masseanschlüsse verdoppelt; ohne zweites Via: {ohne}')


def waermefallen():
    """A4-22: Kleine Bauteile mit einer massiv in einer Leistungsfläche liegenden Seite hängen dort nur noch an einer Bahn von 0,5 mm."""
    import a4_hv_regel
    G, getan = geo(True), []
    for ref in a4_hv_regel.SCHMALE_PADS + ['R33']:
        ps = [q for q in P.fp(ref).Pads() if q.GetNumber() and q.IsOnLayer(pcbnew.F_Cu)]
        voll = []
        for q in ps:
            x, y, n, k = mm(q.GetPosition().x), mm(q.GetPosition().y), q.GetNetname(), q.GetBoundingBox()
            a, b = mm(k.GetWidth()) / 2, mm(k.GetHeight()) / 2
            voll.append(sum(P.fill_hit(n, x + (a + 0.35) * c, y + (b + 0.35) * d, 'F') for c, d in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))))
        i = 0 if voll[0] > voll[1] else 1
        if voll[i] < 3:
            OFFEN.append(f'{ref}: keine Seite in einer Fläche {voll}')
            continue
        q, o = ps[i], ps[1 - i]
        x, y, n, k = mm(q.GetPosition().x), mm(q.GetPosition().y), q.GetNetname(), q.GetBoundingBox()
        ox, oy = mm(o.GetPosition().x), mm(o.GetPosition().y)
        hat = [s for s in P.b.GetTracks() if s.GetClass() != 'PCB_VIA' and s.GetNetname() == n and s.GetLayer() == pcbnew.F_Cu and
               (q.HitTest(s.GetStart()) or q.HitTest(s.GetEnd()))]
        q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
        if not hat:
            a, b = mm(k.GetWidth()) / 2 + 1.1, mm(k.GetHeight()) / 2 + 1.1
            # weg vom zweiten Pad zuerst, dann quer dazu
            r = sorted(((1, 0), (-1, 0), (0, 1), (0, -1)), key=lambda d: d[0] * (ox - x) + d[1] * (oy - y))
            for dx, dy in r[:3]:
                z = (round(x + a * dx, 3), round(y + b * dy, 3))
                if P.fill_hit(n, *z, 'F', 0.3) and G.bahn_frei(n, (x, y), z, 0.5, 'F'):
                    G.dazu(*bahn(n, 'F', [(x, y), z], 0.5))
                    break
            else:
                OFFEN.append(f'{ref}.{q.GetNumber()}: keine Richtung für die Anbindung')
        getan.append(f'{ref}.{q.GetNumber()}')
    P.log.append(f'Schmale Anbindung an {len(getan)} Lötflächen: {" ".join(getan)}')


if __name__ == '__main__':
    if not TEILE:
        sys.exit(__doc__)
    for t in TEILE:
        globals()[t]()
    fertig()
