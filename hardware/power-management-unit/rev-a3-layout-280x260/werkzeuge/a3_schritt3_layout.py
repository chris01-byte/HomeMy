#!/usr/bin/env python3
"""A3 Schritt 3: Layoutpunkte der Änderungsliste, die keine neuen Bauteile brauchen.

Aufruf:  /usr/bin/python3 a3_schritt3_layout.py <kicad-ordner> <teil> [<teil> ...]

Teile (jeder Teil wird genau einmal auf den Stand nach Schritt 2 angewandt, in dieser Reihenfolge):
  tvs     A3-30  D1, D2, D60, D61: beide Anschlüsse über Kupferflächen und Vias 0,8/0,4 mm, Stichbahnen entfernt
  masse   A3-32  NT9 und NT10 als 2 mm breite Netzbrücke, Logik-/Referenzseite mit je vier Vias 0,8/0,4 mm
  mechanik  A3-35, A3-40, A3-41 (Rand an H1–H4), D63-Bohrung, Beschriftung A.3, Passermarken
  schienen  A3-31  Schraubstellen BC1–BC15 entfernt, Sternbrücken NT1–NT8 ohne Schraubloch, NT1/NT2 an den oberen
                   Rand des Rückleiters (BATT_N läuft auf F und B durch), ARM_R_N breiter, BATT_N-Vias
  bestueckung  A3-34 (Teil), L-04 (Teil), L-05  Padbreiten an neun ICs, U3/U4 Pad–Massefläche, Pin-1-Marken,
                   V3V3-Bahn unter U51, I2C weg vom Rand, Feinraster-Ausnahmeregeln gelöscht
  waermefallen  L-02  Wärmefallen an den von Hand zu lötenden bedrahteten Pins (nicht an den Einpressklemmen J1–J6)

Feste Lagen stehen hier im Skript; jede feste Via-Lage wird vor dem Setzen exakt gegen alle Lagen geprüft.
Was nicht gelingt, steht am Ende unter OFFEN.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TEILE = sys.argv[2:]
from a3_bauteil_hilfen import *  # noqa: E402,F401,F403

# kleine Flächen aus Schritt 2 kennen (Überlappungsregel) und Prioritäten fortsetzen
for z in P.b.Zones():
    if z.GetZoneName().startswith('A3/'):
        bb = z.GetBoundingBox()
        PATCH.setdefault(z.GetNetname(), []).append((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())))
    if not z.GetIsRuleArea():
        PRIO[0] = max(PRIO[0], z.GetAssignedPriority())
F_DURCH['CHOP_GND'] = ('CHOPPER_N',)


def bahnen_weg(net, win, grund, lagen=('F',), vias=False):
    """Bahnstücke (und auf Wunsch Vias) eines Netzes entfernen, die ganz im Fenster liegen."""
    x0, y0, x1, y1 = win

    def drin(p):
        return x0 <= mm(p.x) <= x1 and y0 <= mm(p.y) <= y1

    def trifft(t):
        if t.GetNetname() != net or not (drin(t.GetStart()) and drin(t.GetEnd())):
            return False
        if t.GetClass() == 'PCB_VIA':
            return vias
        return any(t.GetLayer() == LAY[l] for l in lagen)

    n = P.del_tracks(trifft)
    P.log.append(f'{net}: {n} Bahnstücke{"/Vias" if vias else ""} entfernt ({grund})')
    return n


def vias_fest(net, sites, wer, d=0.8, drill=0.4):
    """Vias an festen Lagen setzen; jede Lage wird exakt gegen fremdes Kupfer und Bohrungen aller Lagen geprüft."""
    ok = []
    for x, y in sites:
        if not P.via_clear(net, x, y, d, 0.2, drill):
            OFFEN.append(f'{wer}: Via bei ({x}, {y}) hält den Abstand nicht ein')
            continue
        P.via(net, x, y, d, drill)
        ok.append((x, y))
    return ok


def flaeche(net, rect, name):
    PATCH.setdefault(net, []).append(rect)
    return P.add_zone(net, 'F', rect, name, prio=prio())


def tausche_fp(ref, lib, name, x, y, th):
    """Footprint eines vorhandenen Bauteils ersetzen; Netze, Wert, Felder und Schaltplanbezug bleiben."""
    alt = P.fp(ref)
    nets = {q.GetNumber(): q.GetNetname() for q in alt.Pads()}
    felder = {f.GetName(): f.GetText() for f in alt.GetFields() if f.GetName() not in ('Reference', 'Value', 'Footprint')}
    pfad, blatt, datei, attr, wert = alt.GetPath(), alt.GetSheetname(), alt.GetSheetfile(), alt.GetAttributes(), alt.GetValue()
    P.rm(alt)
    f = P.add_fp(lib, name, ref, wert, x, y, rot=th, nets=nets, fields=felder)
    f.SetPath(pfad)
    f.SetSheetname(blatt)
    f.SetSheetfile(datei)
    f.SetAttributes(attr)
    return f


def schaltplan_footprint(datei, alt, neu, anzahl):
    p = os.path.join(KICAD, datei)
    s = open(p, encoding='utf-8').read()
    a, b = f'(property "Footprint" "{alt}"', f'(property "Footprint" "{neu}"'
    if s.count(a) != anzahl:
        raise SystemExit(f'{datei}: {s.count(a)} statt {anzahl} Einträge "{alt}"')
    open(p, 'w', encoding='utf-8').write(s.replace(a, b))


# =====================================================================================================
def tvs():
    """A3-30 (GP-01): Überspannungsdioden breit und kurz anschließen."""
    # --- D1 (Eingang). Bisher: Pad 1 über 0,2 mm F, Via, 14 mm 0,2 mm auf In1, Via zur Fläche; Pad 2 über 0,2 mm.
    # Das Bauteil wird um 180° gedreht, damit Pad 1 (BATT_FUSED_P) zur Fläche des Batterieeingangs zeigt.
    bahnen_weg('BATT_FUSED_P', (32.0, 60.5, 35.1, 75.0), 'alte Anbindung D1.1', lagen=('F', 'In1'), vias=True)
    bahnen_weg('BATT_N', (30.1, 68.7, 35.1, 69.2), 'alte Stichbahn D1.2; das Via bleibt für die In1-Bezugsleitung')
    P.fp('D1').SetOrientationDegrees(270)
    P.log.append('D1 um 180° gedreht (jetzt 270°): Pad 1 bei %s, Pad 2 bei %s' % (P.pp('D1', '1'), P.pp('D1', '2')))
    # Pad 1: Fläche 7,1 mm breit bis in die Eingangsfläche (12…33 | 39…61), Überlappung 2,5 x 2,5 mm
    flaeche('BATT_FUSED_P', (30.5, 58.5, 37.6, 67.83), 'A3/D1_1_BATT_FUSED_P')
    # Pad 2: vier Vias links neben dem Pad in die BATT_N-Lage In2; die Fläche reicht 0,3 mm über den Gehäuseumriss
    # (31,95…38,05 | 65,95…74,05) hinaus und hält damit die +42-V-Fläche rechts 0,5 mm vom Gehäuse fern.
    vias_fest('BATT_N', [(31.9, 69.0), (31.9, 70.35), (31.9, 71.7), (31.9, 73.05)], 'D1.2')
    flaeche('BATT_N', (31.2, 68.3, 38.35, 74.35), 'A3/D1_2_BATT_N')

    # --- D2 (Systembus). Pad 1 liegt in der SYS_BUS_P-Fläche. Pad 2: vier Vias links neben dem Pad nach In2.
    bahnen_weg('BATT_N', (107.9, 83.6, 111.3, 84.1), 'alte Stichbahn D2.2; das Via bleibt für die In1-Bezugsleitung')
    vias_fest('BATT_N', [(104.9, 82.0), (104.9, 83.35), (104.9, 84.7), (104.9, 86.05)], 'D2.2')
    flaeche('BATT_N', (104.2, 80.65, 111.35, 86.68), 'A3/D2_2_BATT_N')

    # --- D60, D61 (Chopper). Pad 1 liegt jeweils in seiner Fläche. Pad 2 (CHOPPER_N): vier Vias in die Rückleiterfläche B.
    bahnen_weg('CHOPPER_N', (258.3, 208.7, 258.8, 212.1), 'alte Stichbahn D60.2; das Via bleibt für die In2-Leitung')
    flaechenanschluss('D60', '2', n_vias=4, dmax=3.0)
    # D61.2 liegt mitten in der Drain-Fläche (Kühlfläche). Je zwei Vias links und rechts neben dem Pad; die kleine
    # Fläche nimmt der Drain-Fläche dort 1,3 mm (links bleiben 1,25 mm, unten 2 mm, rechts die volle Breite).
    bahnen_weg('CHOPPER_N', (224.9, 192.3, 226.1, 194.6), 'alte Stichbahn D61.2; das Via bleibt und liegt jetzt in der Fläche')
    vias_fest('CHOPPER_N', [(222.8, 191.75), (222.8, 193.1), (227.2, 191.75), (227.2, 193.1)], 'D61.2')
    flaeche('CHOPPER_N', (222.1, 191.05, 227.9, 195.0), 'A3/D61_2_CHOPPER_N')


# =====================================================================================================
NT_W2 = '''(footprint "NetTie_Logic_2_W2" (version 20260206) (generator "homemy_pmu_a3") (layer "F.Cu")
(descr "Sternpunkt-Netzbruecke, 2 mm breit (A3-32, GP-02): zwei Flaechen 2 x 2 mm, durchgehende Kupferbruecke 4 x 2 mm.") (attr smd)
(property "Reference" "REF**" (at 0 -2.0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
(property "Value" "NetTie_Logic_2_W2" (at 0 2.0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
(fp_rect (start -2.0 -1.0) (end 2.0 1.0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))
(fp_rect (start -2.2 -1.2) (end 2.2 1.2) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))
(pad "1" smd rect (at -1.0 0) (size 2.0 2.0) (layers "F.Cu" "F.Paste" "F.Mask"))
(pad "2" smd rect (at 1.0 0) (size 2.0 2.0) (layers "F.Cu" "F.Paste" "F.Mask"))
(net_tie_pad_groups "1,2")
(fp_rect (start -2.0 -1.0) (end 2.0 1.0) (stroke (width 0) (type default)) (fill solid) (layer "F.Cu"))
)
'''


def masse():
    """A3-32 (GP-02): Netzbrücken NT9 (LOGIC_GND–BATT_N) und NT10 (CHOP_GND–CHOPPER_N) 2 mm breit, je vier Vias."""
    ziel = os.path.join(KICAD, 'libraries', 'PMU_RevA.pretty', 'NetTie_Logic_2_W2.kicad_mod')
    open(ziel, 'w', encoding='utf-8').write(NT_W2)
    schaltplan_footprint('09b_star_and_measurements_p1.kicad_sch', 'PMU_RevA:NetTie_Logic_2', 'PMU_RevA:NetTie_Logic_2_W2', 4)
    schaltplan_footprint('PMU_RevA.kicad_sym', 'PMU_RevA:NetTie_Logic_2', 'PMU_RevA:NetTie_Logic_2_W2', 2)
    # --- NT9: 0,5 mm nach rechts (Abstand zum Hof von D411), Logikseite links
    bahnen_weg('LOGIC_GND', (107.4, 148.9, 107.9, 150.7), 'alte Stichbahn und Via 0,6 an NT9.1', vias=True)
    tausche_fp('NT9', 'PMU_RevA', 'NetTie_Logic_2_W2', 108.5, 149.0, 0)
    # Logikseite: drei neue Vias in einer Reihe unter der Brücke (Mittenabstand 1,35 mm, die Freistellungen in der
    # BATT_N-Fläche auf B verschmelzen zu einem Schlitz) plus das Via 0,8 von D411 bei (105,8 | 148,7) in derselben
    # Fläche = vier Vias 0,8/0,4 nach In1. Die Fläche auf B stellt Vias mit 0,5 mm frei; deshalb mindestens 2,8 mm
    # Mittenabstand zu allen anderen Vias (sonst bleibt ein Steg unter 1 mm).
    vias_fest('LOGIC_GND', [(106.2, 151.6), (107.55, 151.6), (108.9, 151.6)], 'NT9.1')
    flaeche('LOGIC_GND', (105.0, 147.9, 109.6, 152.3), 'A3/NT9_1_LOGIC_GND')
    # BATT_N-Seite: Fläche über dem Pad nach oben (1,85 mm breit) und nach rechts in die BATT_N-Fläche; sie hat die
    # höhere Priorität und begrenzt die Logikfläche an der Padgrenze.
    flaeche('BATT_N', (108.75, 146.0, 113.2, 150.1), 'A3/NT9_2_BATT_N')
    # --- NT10: gedreht, Referenzseite (CHOP_GND) nach unten in die freie Zone, CHOPPER_N-Seite in die Fläche darüber
    bahnen_weg('CHOP_GND', (227.9, 171.7, 229.2, 172.6), 'alte Stichbahn und Via 0,6 an NT10.1', vias=True)
    bahnen_weg('CHOPPER_N', (227.9, 171.9, 230.1, 173.6), 'alte 0,3-mm-Bahn an NT10.2; das Via 0,8 bleibt')
    tausche_fp('NT10', 'PMU_RevA', 'NetTie_Logic_2_W2', 228.3, 174.2, 90)
    flaechenanschluss('NT10', '1', n_vias=4, dmax=3.8)
    flaeche('CHOPPER_N', (227.2, 171.0, 229.4, 174.3), 'A3/NT10_2_CHOPPER_N')


def linie(a, b, breite, lage=pcbnew.F_SilkS):
    g = pcbnew.PCB_SHAPE(P.b, pcbnew.SHAPE_T_SEGMENT)
    g.SetStart(V(*a))
    g.SetEnd(V(*b))
    g.SetWidth(MM(breite))
    g.SetLayer(lage)
    P.b.Add(g)
    return g


def text(inhalt, x, y, h=1.5, dick=0.25, lage=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(P.b)
    t.SetText(inhalt)
    t.SetLayer(lage)
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h)))
    t.SetTextThickness(MM(dick))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetPosition(V(x, y))
    P.b.Add(t)
    return t


def mechanik():
    """A3-35, A3-40, A3-41 (Rest), D63, Beschriftung, Passermarken."""
    # --- A3-40 (GP-10): J2 um 180° drehen. Das Lochbild ist punktsymmetrisch, alle acht Stifte liegen an BATT_N;
    # Kupfer und Bohrungen bleiben deckungsgleich, es dreht sich nur die Einbaulage der Klemme.
    vor = sorted(P.pp('J2', str(i)) for i in range(1, 9))
    P.fp('J2').SetOrientationDegrees(180)
    if sorted(P.pp('J2', str(i)) for i in range(1, 9)) != vor:
        raise SystemExit('J2: Lochbild nach dem Drehen nicht deckungsgleich')
    P.log.append('J2 um 180° gedreht, Lochbild deckungsgleich')
    # großes Plus / Minus links neben den Klemmen (Linien statt Schriftzeichen, 5 mm, Strich 0,8 mm)
    linie((5.5, 50.0), (10.5, 50.0), 0.8)
    linie((8.0, 47.5), (8.0, 52.5), 0.8)
    text('BATT +', 8.0, 55.0)
    linie((5.5, 112.0), (10.5, 112.0), 0.8)
    text('BATT -', 8.0, 115.0)

    # --- A3-41 (GP-13): 1,5 mm kupferfreier Rand auch an H1–H4 (H5–H10 haben ihn seit Schritt 2).
    # An H3 lag CAN_RX auf In2 0,93 mm neben der Lochwand: das Stück wird um 0,67 mm nach oben versetzt.
    alt = [t for t in P.b.GetTracks() if t.GetNetname() == 'CAN_RX' and t.GetClass() != 'PCB_VIA' and t.GetLayer() == LAY['In2']
           and abs(mm(t.GetStart().y) - 248.37) < 0.01 and abs(mm(t.GetEnd().y) - 248.37) < 0.01
           and min(mm(t.GetStart().x), mm(t.GetEnd().x)) < 197 and max(mm(t.GetStart().x), mm(t.GetEnd().x)) > 207]
    if len(alt) != 1:
        raise SystemExit(f'CAN_RX an H3: {len(alt)} passende Bahnstücke statt 1')
    a, b = alt[0].GetStart(), alt[0].GetEnd()
    xr, xl = max(mm(a.x), mm(b.x)), min(mm(a.x), mm(b.x))
    weg = [(xr, 248.37), (207.5, 248.37), (206.83, 247.7), (197.17, 247.7), (196.5, 248.37), (xl, 248.37)]
    P.rm(alt[0])
    for u, v in zip(weg, weg[1:]):
        if not P.seg_clear('CAN_RX', u, v, 0.2, 'In2', 0.2):
            OFFEN.append(f'CAN_RX an H3: Stück {u}–{v} hält den Abstand nicht ein')
    P.track('CAN_RX', weg, 0.2, 'In2')
    for ref in ('H1', 'H2', 'H3', 'H4'):
        for q in P.fp(ref).Pads():
            q.SetLocalClearance(MM(1.5))
    P.log.append('H1–H4: 1,5 mm Rand; CAN_RX an H3 auf In2 nach y = 247,7 versetzt')

    # --- A3-35 (GP-13): MOTION_BUS_P mindestens 2 mm vom rechten Rand (Kante x = 280): Flächenkanten 279 -> 278
    n = 0
    for z in P.b.Zones():
        if z.GetNetname() != 'MOTION_BUS_P' or z.GetIsRuleArea():
            continue
        o = z.Outline()
        for i in range(o.TotalVertices()):
            c = o.CVertex(i)
            if mm(c.x) > 278.0:
                o.SetVertex(i, pcbnew.VECTOR2I(MM(278.0), c.y))
                n += 1
        z.UnHatchBorder() if hasattr(z, 'UnHatchBorder') else None
        z.HatchBorder()
    P.log.append(f'MOTION_BUS_P: {n} Flächenecken von x > 278 auf 278 gesetzt')

    # --- D63: Bohrung 1,1 -> 1,3 mm (Anschlussdiagonale bis 1,09 mm), Lötauge 2,0 -> 2,2 mm
    src = open(os.path.join(KICAD, 'libraries', 'Package_TO_SOT_THT.pretty', 'TO-220-2_Vertical.kicad_mod'), encoding='utf-8').read()
    neu = src.replace('(footprint "TO-220-2_Vertical"', '(footprint "TO-220-2_Vertical_D1.3"')
    if neu.count('(drill 1.1)') != 2:
        raise SystemExit('TO-220-2_Vertical: Bohrung 1,1 mm nicht zweimal gefunden')
    neu = neu.replace('(drill 1.1)', '(drill 1.3)')
    import re
    neu, k = re.subn(r'\(size (1\.905|2) 2\)', '(size 2.2 2.2)', neu)
    if k != 2:
        raise SystemExit(f'TO-220-2_Vertical: {k} Lötaugen statt 2 angepasst')
    open(os.path.join(KICAD, 'libraries', 'PMU_RevA.pretty', 'TO-220-2_Vertical_D1.3.kicad_mod'), 'w', encoding='utf-8').write(neu)
    schaltplan_footprint('04_brake_chopper_p1.kicad_sch', 'Package_TO_SOT_THT:TO-220-2_Vertical', 'PMU_RevA:TO-220-2_Vertical_D1.3', 2)
    schaltplan_footprint('PMU_RevA.kicad_sym', 'Package_TO_SOT_THT:TO-220-2_Vertical', 'PMU_RevA:TO-220-2_Vertical_D1.3', 1)
    f = P.fp('D63')
    x, y, th = mm(f.GetPosition().x), mm(f.GetPosition().y), f.GetOrientationDegrees()
    tausche_fp('D63', 'PMU_RevA', 'TO-220-2_Vertical_D1.3', x, y, th)

    # --- Beschriftung und Schriftfeld
    n = 0
    for d in P.b.GetDrawings():
        if d.GetClass() == 'PCB_TEXT' and 'PMU A.2 280x260' in d.GetText():
            d.SetText(d.GetText().replace('PMU A.2 280x260', 'PMU A.3 280x260'))
            n += 1
    if n != 1:
        raise SystemExit(f'Platinenaufdruck: {n} Texte statt 1 geändert')
    tb = P.b.GetTitleBlock()
    tb.SetTitle('HomeMy PMU Rev A.3 — WIP / NOT RELEASED')
    tb.SetRevision('A.3-280x260')
    tb.SetDate('2026-12-11')

    # --- Passermarken (L-01): drei Marken 1 mm, Lötstoppöffnung 2 mm, Kupfer ringsum 0,6 mm frei
    for i, (ax, ay) in enumerate(((6.0, 22.0), (274.0, 22.0), (6.0, 246.0)), start=1):
        c = P.find_free(ax, ay, 3.4, 3.4, rmax=18, zones_block=True)
        if not c:
            OFFEN.append(f'FID{i}: kein freier Platz bei ({ax}, {ay})')
            continue
        x, y = c[0], c[1]
        f = P.add_fp('Fiducial', 'Fiducial_1mm_Mask2mm', f'FID{i}', 'Fiducial', round(x, 2), round(y, 2))
        f.SetAttributes(pcbnew.FP_SMD | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM)
        for q in f.Pads():
            q.SetLocalClearance(MM(0.6))
        f.Reference().SetVisible(False)


# =====================================================================================================
def _nt_via():
    """Footprint der Leistungs-Netzbrücke ohne Schraubloch: Flächen wie bisher auf allen Lagen, statt der Bohrung
    3,2 mm je neun Bohrungen 0,4 mm (zusammen etwa derselbe Hülsenquerschnitt), von Lötstopplack bedeckt."""
    z = ['(footprint "NetTie_Power_2_Via" (version 20260206) (generator "homemy_pmu_a3") (layer "F.Cu")',
         '(descr "Sternpunkt-Netzbruecke Leistung ohne Schraubstelle (A3-31, E1): zwei Flaechen 10 x 10 mm auf allen Lagen, '
         'je neun Bohrungen 0,4 mm als Lagenverbindung, Bruecke 20 x 10 mm auf F.Cu, mit Loetstopplack bedeckt.") '
         '(attr through_hole exclude_from_pos_files exclude_from_bom)',
         '(property "Reference" "REF**" (at 0 -6.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '(property "Value" "NetTie_Power_2_Via" (at 0 6.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
         '(fp_rect (start -10.0 -5.0) (end 10.0 5.0) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
         '(fp_rect (start -10.5 -5.5) (end 10.5 5.5) (stroke (width 0.05) (type default)) (fill none) (layer "F.CrtYd"))']
    for num, cx in (('1', -5.0), ('2', 5.0)):
        z.append(f'(pad "{num}" thru_hole rect (at {cx} 0) (size 10.0 10) (drill 0.4) (layers "*.Cu"))')
        for dx in (-3.0, 0.0, 3.0):
            for dy in (-3.0, 0.0, 3.0):
                if dx or dy:
                    z.append(f'(pad "{num}" thru_hole circle (at {cx + dx} {dy}) (size 0.8 0.8) (drill 0.4) (layers "*.Cu"))')
    z += ['(net_tie_pad_groups "1,2")',
          '(fp_rect (start -10.0 -5.0) (end 10.0 5.0) (stroke (width 0) (type default)) (fill solid) (layer "F.Cu"))', ')', '']
    return '\n'.join(z)


def schaltplan_entferne(datei, refs):
    """Symbole mit einem Anschluss samt Draht, Netzmarke und Bibliothekskopie aus einem Blatt nehmen."""
    p = os.path.join(KICAD, datei)
    z = open(p, encoding='utf-8').read().split('\n')
    for ref in refs:
        i = next(k for k, t in enumerate(z) if t.startswith(f'(symbol (lib_id "PMU_RevA:{ref}")'))
        j = next(k for k in range(i, len(z)) if z[k].startswith('(instances '))
        if not (z[j + 1].startswith('(wire ') and z[j + 2].startswith('(global_label ') and not z[j + 3].startswith(('(wire', '(global_label'))):
            raise SystemExit(f'{ref}: unerwarteter Aufbau im Schaltplan')
        del z[i:j + 3]
        i = next(k for k, t in enumerate(z) if t.startswith(f'(symbol "PMU_RevA:{ref}" '))
        j = next(k for k in range(i, len(z)) if z[k] == '))')
        del z[i:j + 1]
    open(p, 'w', encoding='utf-8').write('\n'.join(z))


def umriss(name, pts):
    """Umriss benannter Flächen (alle Lagen dieses Namens) ersetzen."""
    n = 0
    for zn in P.b.Zones():
        if zn.GetZoneName() == name:
            o = zn.Outline()
            o.RemoveAllContours()
            o.NewOutline()
            for x, y in pts:
                o.Append(MM(x), MM(y))
            zn.UnFill()
            zn.HatchBorder()
            n += 1
    P.log.append(f'Fläche {name}: neuer Umriss auf {n} Lagen: {pts}')
    return n


def schienen():
    """A3-31 (E1, GP-03, GP-11): keine Schienen und Schraubbrücken mehr; BATT_N läuft an den Arm-Sternpunkten durch."""
    blatt = '09b_star_and_measurements_p1.kicad_sch'
    # --- 1. Schraubkontakte der Schienen BB1–BB7
    bc = [f'BC{i}' for i in range(1, 16)]
    schaltplan_entferne(blatt, bc)
    for r in bc:
        P.rm(P.fp(r))
    P.log.append('BC1–BC15 (Schraubkontakte der Schienen) aus Schaltplan und Leiterplatte entfernt')
    # --- 2. Sternbrücken ohne Schraubloch
    open(os.path.join(KICAD, 'libraries', 'PMU_RevA.pretty', 'NetTie_Power_2_Via.kicad_mod'), 'w', encoding='utf-8').write(_nt_via())
    schaltplan_footprint(blatt, 'PMU_RevA:NetTie_Power_2', 'PMU_RevA:NetTie_Power_2_Via', 16)
    schaltplan_footprint('PMU_RevA.kicad_sym', 'PMU_RevA:NetTie_Power_2', 'PMU_RevA:NetTie_Power_2_Via', 8)
    for r in ('NT3', 'NT4', 'NT5', 'NT6', 'NT7', 'NT8'):
        x, y = P.fp(r).GetPosition()
        tausche_fp(r, 'PMU_RevA', 'NetTie_Power_2_Via', mm(x), mm(y), P.fp(r).GetOrientationDegrees())
    # --- 3. NT1 und NT2 an den oberen Rand des Rückleiterbands (y = 104…114 Arm, 114…124 BATT_N), Anschluss 1 oben.
    # Bisher lagen sie bei y = 138; die Arm-Korridore zerschnitten BATT_N auf F und B von y = 104 bis 143 (GP-11).
    # NT1 bei x = 214 statt 213: MOTION_GATE_EN läuft auf In1 bei x = 208 (0,9 mm Abstand zur Fläche).
    bahnen_weg('ARM_R_N', (251.0, 103.0, 255.0, 121.0), 'Vias im Bereich der versetzten Brücke NT2', lagen=(), vias=True)
    tausche_fp('NT1', 'PMU_RevA', 'NetTie_Power_2_Via', 214.0, 114.0, 270)
    tausche_fp('NT2', 'PMU_RevA', 'NetTie_Power_2_Via', 252.8, 114.0, 270)
    for r, soll in (('NT1', (214.0, 109.0)), ('NT2', (252.8, 109.0))):
        if tuple(round(v, 2) for v in P.pp(r, '1')) != soll:
            raise SystemExit(f'{r}: Anschluss 1 liegt bei {P.pp(r, "1")}, erwartet {soll}')
    umriss('A2/ARM_LEFT', [(235, 43), (271, 43), (271, 57), (247, 57), (247, 113), (219, 113), (219, 114), (207, 114),
                           (207, 101), (235, 101)])
    # ARM_R_N: Streifen 6 mm (x 250…256) -> 10,6 mm (x 247,5…258,1) zwischen ARM_L_N (bis 247) und DRIVE_N (ab 258,6)
    umriss('A2/ARM_RIGHT', [(250, 75), (271, 75), (271, 89), (258.1, 89), (258.1, 114), (247.5, 114), (247.5, 89.5),
                            (250, 89.5)])
    P.fill()
    # --- 4. BATT_N-Vias 0,8/0,4 mm im frei gewordenen Band (F, In2 und B verbinden), Raster 4 mm wie die vorhandenen
    lagen = [(x, y) for x in (210, 214, 218) for y in (128, 133, 138)]
    lagen += [(x, y) for x in (222, 226, 230, 234) for y in (133, 138)]
    lagen += [(x, y) for x in (238, 242, 246) for y in (123, 128, 133, 138)]
    lagen += [(x, y) for x in (250, 254) for y in (133, 138)]
    ok = vias_fest('BATT_N', [(float(x), float(y)) for x, y in lagen], 'BATT_N-Band')
    P.log.append(f'BATT_N: {len(ok)} von {len(lagen)} Vias 0,8/0,4 im Band gesetzt')


# =====================================================================================================
import re  # noqa: E402

FEIN_BLEIBT = []      # Feinraster-Ausnahmeregeln, die nach der Probe noch gebraucht werden (leer = alle 47 gelöscht)


def _bib(lib, name, ersetze):
    """Footprint-Datei der Projektbibliothek ändern; ersetze = Liste (Muster, Ersatz, erwartete Anzahl)."""
    p = os.path.join(KICAD, 'libraries', lib + '.pretty', name + '.kicad_mod')
    t = open(p, encoding='utf-8').read()
    for muster, ersatz, anzahl in ersetze:
        t, n = re.subn(muster, ersatz, t)
        if n != anzahl:
            raise SystemExit(f'{name}: {n} statt {anzahl} Treffer für {muster}')
    open(p, 'w', encoding='utf-8').write(t)


def padbreite(refs, lib, name, lang, alt, neu):
    """Schmale Seite der Anschlusspads verkleinern (Platine und Projektbibliothek)."""
    n = 0
    for r in refs:
        for q in P.fp(r).Pads():
            if abs(mm(q.GetSize().x) - lang) < 1e-6 and abs(mm(q.GetSize().y) - alt) < 1e-6:
                q.SetSize(pcbnew.VECTOR2I(MM(lang), MM(neu)))
                n += 1
    _bib(lib, name, [(r'\(size %s %s\)' % (re.escape(f'{lang:g}'), re.escape(f'{alt:g}')), f'(size {lang:g} {neu:g})', n // len(refs))])
    P.log.append(f'{", ".join(refs)}: {n} Pads {lang} x {alt} -> {lang} x {neu} mm (Abstand +{round(alt - neu, 3)} mm)')


def _druck_daten():
    pads, druck, vias = [], [], []
    for f in P.b.GetFootprints():
        for q in f.Pads():
            if q.IsOnLayer(pcbnew.F_Cu) or q.GetDrillSize().x > 0:
                bb = q.GetBoundingBox()
                pads.append((mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())))
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS:
                druck.append(g)
        for fld in f.GetFields():
            if fld.IsVisible() and fld.GetLayer() == pcbnew.F_SilkS:
                druck.append(fld)
    for g in P.b.GetDrawings():
        if g.GetLayer() == pcbnew.F_SilkS:
            druck.append(g)
    for t in P.b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            vias.append((mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu))))
    return pads, druck, vias


def _druck_frei(x, y, r, daten):
    pads, druck, vias = daten
    if not (1.5 <= x <= 278.5 and 1.5 <= y <= 258.5):
        return False
    m = r + 0.2
    if any(a - m <= x <= c + m and b - m <= y <= d + m for a, b, c, d in pads):
        return False
    if any(math.hypot(x - vx, y - vy) < r + vd / 2 + 0.1 for vx, vy, vd in vias):
        return False
    if P.courtyard_hits(x, y, 2 * r + 0.1, 2 * r + 0.1):
        return False
    pt = V(x, y)
    return not any(g.HitTest(pt, MM(r + 0.15)) for g in druck)


def marke(ref, r, daten, buchstabe=None, text_weg=()):
    """Punkt im Bestückungsdruck neben Anschluss 1, außerhalb des Bauteilumrisses. text_weg: Bauteile, deren
    Referenztext der Marke weichen darf (er wird danach an die nächste freie Stelle gesetzt)."""
    if text_weg:
        weich = [g for g in daten[1] if hasattr(g, 'GetParentFootprint') and g.GetParentFootprint() is not None
                 and g.GetClass() == 'PCB_FIELD' and g.GetParentFootprint().GetReference() in text_weg]
        daten = (daten[0], [g for g in daten[1] if not any(g is w for w in weich)], daten[2])
    f = P.fp(ref)
    px, py = P.pp(ref, '1')
    cb = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
    x0, y0, x1, y1 = mm(cb.GetLeft()), mm(cb.GetTop()), mm(cb.GetRight()), mm(cb.GetBottom())
    m = r + 0.25
    seiten = sorted([(px - x0, 'l'), (x1 - px, 'r'), (py - y0, 'o'), (y1 - py, 'u')])
    sx, sy = (-1 if px - x0 <= x1 - px else 1), (-1 if py - y0 <= y1 - py else 1)      # Richtung zur nächsten Ecke
    ex, ey = (x0 if sx < 0 else x1), (y0 if sy < 0 else y1)

    def an(seite, d):
        return {'l': (x0 - m, py + sy * d, -1, 0), 'r': (x1 + m, py + sy * d, 1, 0),
                'o': (px + sx * d, y0 - m, 0, -1), 'u': (px + sx * d, y1 + m, 0, 1)}[seite]

    # Die Marke muss eindeutig bei Anschluss 1 liegen: an der nächsten Seite auf Höhe des Pads (höchstens 0,6 mm zur
    # Ecke hin verschoben), sonst schräg vor der nächsten Ecke, sonst an der zweitnächsten Seite auf Höhe des Pads.
    kand = [an(seiten[0][1], d) for d in (0.0, 0.3, 0.6)]
    kand.append((ex + sx * 0.75 * m, ey + sy * 0.75 * m, sx, sy))
    kand.append(an(seiten[1][1], 0.0))
    for x, y, nx, ny in kand:
        if not _druck_frei(x, y, r, daten):
            continue
        g = pcbnew.PCB_SHAPE(P.b, pcbnew.SHAPE_T_CIRCLE)
        g.SetCenter(V(x, y))
        g.SetEnd(V(x + r / 2, y))
        g.SetWidth(MM(r))
        g.SetLayer(pcbnew.F_SilkS)
        P.b.Add(g)
        daten[1].append(g)
        zusatz = ''
        if buchstabe:
            for tx, ty in ((x + nx * (r + 1.3), y + ny * (r + 1.3)), (x + abs(ny) * (r + 1.3), y + abs(nx) * (r + 1.3)),
                           (x - abs(ny) * (r + 1.3), y - abs(nx) * (r + 1.3))):
                if _druck_frei(tx, ty, 0.75, daten):
                    t = text(buchstabe, tx, ty - 0.5, h=1.0, dick=0.15)
                    daten[1].append(t)
                    zusatz = f', „{buchstabe}“ bei ({round(tx, 2)} | {round(ty, 2)})'
                    break
            else:
                zusatz = f', kein Platz für „{buchstabe}“'
        for w in text_weg:
            neu = P.place_ref(w)
            zusatz += f', Text {w} versetzt nach {None if neu is None else (round(neu[0], 2), round(neu[1], 2))}'
        P.log.append(f'{ref}: Marke Ø {2 * r} mm bei ({round(x, 2)} | {round(y, 2)}), Anschluss 1 bei ({px} | {py}){zusatz}')
        return True
    OFFEN.append(f'{ref}: kein freier Platz für die Pin-1-Marke')
    return False


def _seg(net, lage, a, b):
    """Bahnstück mit genau diesen Endpunkten (beliebige Richtung) finden."""
    for t in P.b.GetTracks():
        if t.GetClass() == 'PCB_VIA' or t.GetNetname() != net or t.GetLayer() != LAY[lage]:
            continue
        e = {(round(mm(t.GetStart().x), 3), round(mm(t.GetStart().y), 3)), (round(mm(t.GetEnd().x), 3), round(mm(t.GetEnd().y), 3))}
        if e == {a, b}:
            return t
    raise SystemExit(f'{net}: Bahnstück {a}-{b} auf {lage} nicht gefunden')


def _via_bei(net, x, y):
    for t in P.b.GetTracks():
        if t.GetClass() == 'PCB_VIA' and t.GetNetname() == net and abs(mm(t.GetPosition().x) - x) < 2e-3 and abs(mm(t.GetPosition().y) - y) < 2e-3:
            return t
    raise SystemExit(f'{net}: Via bei ({x}, {y}) nicht gefunden')


def umlegen(net, wer, weg, neu, via_alt=None, via_neu=None, kuerzen=(), melde=True):
    """Bahnstücke ersetzen. weg: [(lage, a, b)], neu: [(lage, [punkte])], kuerzen: [(lage, a, b, neues_ende_statt_b)].
    Erst prüfen (ohne die alten Stücke), dann ändern; bei einem Abstandsfehler bleibt alles, wie es war."""
    alt = [_seg(net, lage, a, b) for lage, a, b in weg]
    kz = [(_seg(net, lage, a, b), b, ziel) for lage, a, b, ziel in kuerzen]
    va = _via_bei(net, *via_alt) if via_alt else None
    for lage, pts in neu:
        for a, b in zip(pts, pts[1:]):
            if not P.seg_clear(net, a, b, 0.2, lage):
                if melde:
                    OFFEN.append(f'{wer}: neues Bahnstück {a}-{b} auf {lage} hält den Abstand nicht ein; nichts geändert')
                return False
    if via_neu:
        d, bohr = mm(va.GetWidth(pcbnew.F_Cu)), mm(va.GetDrill())
        if not P.via_clear(net, via_neu[0], via_neu[1], d, 0.2, bohr):
            if melde:
                OFFEN.append(f'{wer}: neues Via bei {via_neu} hält den Abstand nicht ein; nichts geändert')
            return False
    for t in alt:
        P.rm(t)
    for t, b, ziel in kz:
        if (round(mm(t.GetEnd().x), 3), round(mm(t.GetEnd().y), 3)) == b:
            t.SetEnd(V(*ziel))
        else:
            t.SetStart(V(*ziel))
    if va is not None:
        P.rm(va)
        if via_neu:
            P.via(net, via_neu[0], via_neu[1], d, bohr)
    for lage, pts in neu:
        P.track(net, pts, 0.2, lage)
    P.log.append(f'{wer}: {len(alt)} Bahnstücke ersetzt, {len(kz)} gekürzt'
                 + (f', Via {via_alt} -> {via_neu}' if via_neu else f', Via {via_alt} entfernt' if via_alt else ''))
    return True


def bestueckung():
    """A3-34 (GP-12) in Teilen, L-05, L-04 in Teilen."""
    # --- Padabstand 0,15 -> 0,20 mm: schmale Seite der Pads um 0,05 mm kleiner (entspricht den Hersteller-Landmustern)
    padbreite(['U11'], 'Package_SO', 'MSOP-10_3x3mm_P0.5mm', 1.5, 0.35, 0.3)
    padbreite(['U18', 'U19', 'U23', 'U24', 'U27', 'U55'], 'Package_SO', 'VSSOP-8_2.3x2mm_P0.5mm', 1.25, 0.35, 0.3)
    padbreite(['U16'], 'Package_TO_SOT_SMD', 'TSOT-23-8', 1.325, 0.5, 0.45)
    padbreite(['U30'], 'Package_SO', 'Texas_DGN0008B_VSSOP-8-1EP_3x3mm_P0.65mm_EP2x3mm_Mask1.88x1.98mm_ThermalVias', 1.45, 0.5, 0.45)
    # --- U3/U4 (eFuse, 42 V): Abstand Anschlusspad - Massefläche 0,20 -> 0,275 mm. Pads 0,825 -> 0,75 mm lang, die
    # Außenkante bleibt (Mitte 1,9625 -> 2,0 mm).
    n = 0
    for r in ('U3', 'U4'):
        f = P.fp(r)
        if abs(f.GetOrientationDegrees()) > 1e-6:
            raise SystemExit(f'{r}: Drehlage nicht 0°')
        cx, cy = mm(f.GetPosition().x), mm(f.GetPosition().y)
        for q in f.Pads():
            sx, sy = mm(q.GetSize().x), mm(q.GetSize().y)
            x, y = mm(q.GetPosition().x), mm(q.GetPosition().y)
            if abs(sx - 0.825) < 1e-6 and abs(sy - 0.25) < 1e-6:
                q.SetSize(pcbnew.VECTOR2I(MM(0.75), MM(0.25)))
                q.SetPosition(V(cx + math.copysign(2.0, x - cx), y))
                n += 1
            elif abs(sx - 0.25) < 1e-6 and abs(sy - 0.825) < 1e-6:
                q.SetSize(pcbnew.VECTOR2I(MM(0.25), MM(0.75)))
                q.SetPosition(V(x, cy + math.copysign(2.0, y - cy)))
                n += 1
    _bib('Package_DFN_QFN', 'Texas_RGE0024H_VQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm',
         [(r'\(at (-?)1\.9625 (-?[0-9.]+)\)(\s+)\(size 0\.825 0\.25\)', r'(at \g<1>2 \2)\3(size 0.75 0.25)', 12),
          (r'\(at (-?[0-9.]+) (-?)1\.9625\)(\s+)\(size 0\.25 0\.825\)', r'(at \1 \g<2>2)\3(size 0.25 0.75)', 12)])
    P.log.append(f'U3, U4: {n} Pads auf 0,75 mm gekürzt, Abstand zur Massefläche 0,275 mm')
    # --- V3V3-Bahn unter U51 (lief bei y = 240,43 unter der Gehäusekante an den Stegen der Massefläche entlang):
    # jetzt außen herum bei y = 240,9 (0,4 mm unter der Gehäusekante)
    umlegen('V3V3', 'U51 V3V3',
            weg=[('F', (210.998, 239.325), (210.998, 240.255)), ('F', (210.998, 240.255), (211.175, 240.432)),
                 ('F', (211.175, 240.432), (213.943, 240.432)), ('F', (213.943, 240.432), (214.4, 239.975))],
            neu=[('F', [(210.998, 239.325), (210.998, 240.6), (211.298, 240.9), (214.1, 240.9), (214.4, 240.6), (214.4, 239.975)])])
    # --- L-05: I2C-Leitungen mindestens 2 mm vom Platinenrand und über die Bezugsfläche
    # I2C_SDA lief auf In1 bei x = 1,0 zwischen dem Rand und der 4 mm breiten BATT_SENSED_P-Leitung (x 2…6). Auf In1 ist
    # weiter innen kein Weg (Querstück bei y = 199). Deshalb läuft die Leitung jetzt auf In2 bis zum vorhandenen Via.
    for k in range(66, 121):                 # erste freie Spur auf In2 zwischen x = 6,6 und 12,0 mm
        x = round(k / 10, 1)
        if umlegen('I2C_SDA', f'I2C_SDA linker Rand (In2, x = {x})',
                   weg=[('In1', (1.005, 154.709), (1.005, 219.288)), ('In1', (1.005, 219.288), (13.485, 231.768)),
                        ('In1', (13.455, 231.797), (13.485, 231.768))],
                   neu=[('In2', [(x, 154.709), (x, round(231.768 - (13.485 - x), 3)), (13.485, 231.768)])],
                   via_alt=(1.005, 154.709),       # am Ziel (13,485 | 231,768) sitzt schon ein Via dieser Leitung
                   kuerzen=[('In2', (13.863, 154.709), (1.005, 154.709), (x, 154.709))], melde=False):
            break
    else:
        OFFEN.append('I2C_SDA linker Rand: keine freie Spur auf In2 zwischen x = 6,6 und 12 mm; nichts geändert')
    umlegen('I2C_SCL', 'I2C_SCL unterer Rand',
            weg=[('In2', (13.314, 256.816), (15.893, 259.395)), ('In2', (15.893, 259.395), (132.55, 259.1)),
                 ('In1', (134.182, 257.763), (132.55, 259.1))],
            neu=[('In2', [(13.314, 256.816), (14.098, 257.6), (134.182, 257.6)])],
            via_alt=(132.55, 259.1), via_neu=(134.182, 257.6),
            kuerzen=[('In1', (134.182, 249.772), (134.182, 257.763), (134.182, 257.6))])
    # --- Pin-1-Marken im Bestückungsdruck (GP-12). J1–J6 brauchen keine: alle acht Stifte je Klemme liegen am selben Netz.
    daten = _druck_daten()
    for r in ('D1', 'D2'):
        marke(r, 0.5, daten, buchstabe='K')
    for r in ['RSH1', 'RSH2'] + [f'Q{i}' for i in range(1, 11)]:
        marke(r, 0.5, daten)
    marke('U1', 0.25, daten, text_weg=('C4',))       # links liegen zwei Vias, an der Ecke stand der Text von C4
    marke('U2', 0.25, daten)
    daten = _druck_daten()
    marke('U51', 0.25, daten, text_weg=('U51',))     # links liegt C226; über der Ecke stand der eigene Text
    # --- L-04: Ausnahmeregeln "Reviewed fine-pitch land pattern" (Padabstand 0,15 mm) löschen
    p = os.path.join(KICAD, 'HomeMy_PMU_RevA.kicad_dru')
    t = open(p, encoding='utf-8').read()
    muster = re.compile(r'\(rule "Reviewed fine-pitch land pattern (\w+)"\n[^\n]*\n[^\n]*\n')
    weg = [m.group(1) for m in muster.finditer(t) if m.group(1) not in FEIN_BLEIBT]
    t = muster.sub(lambda m: m.group(0) if m.group(1) in FEIN_BLEIBT else '', t)
    open(p, 'w', encoding='utf-8').write(t)
    P.log.append(f'Regeldatei: {len(weg)} Ausnahmeregeln "Reviewed fine-pitch land pattern" gelöscht, geblieben: {FEIN_BLEIBT or "keine"}')


# =====================================================================================================
# L-02: bedrahtete Lötpins, die bisher massiv in Kupferflächen sitzen. (Steg, Spalt) in mm je Klasse:
#   Signal (unter 1 A)                  0,5 / 0,3
#   Versorgung und Rückleiter (einige A) 1,0 / 0,4
#   Netze der Leistungsklassen (Regel: Verbindung auf Außenlagen mindestens 1,0 mm)  1,2 / 0,4
WF_SIGNAL = ['J14', 'J15', 'J20', 'J21', 'J22', 'J23']
WF_STROM = ['C246', 'J9', 'J10', 'J11', 'J18', 'J7', 'J8', 'J12', 'C312', 'C313', 'D63', 'C3', 'C10']
WF_LEISTUNG = ('BATT_FUSED_P', 'BATT_SENSED_P', 'MAIN_COMMON', 'BATT_N', 'SYS_BUS_P', 'MOTION_SENSED_P', 'MOTION_COMMON',
               'MOTION_BUS_P', 'ARM_L_N', 'ARM_R_N')
# Bleiben massiv: Diese Pads liegen am Rand einer schmalen Fläche; mit Wärmefalle bliebe nur ein Steg oder eine Insel
# (Probe: 13 Meldungen starved_thermal). Für sie gilt die Lötvorschrift mit Vorwärmen.
WF_MASSIV = [('J7', '1'), ('J8', '1'), ('J12', '1'), ('J12', '2'), ('C312', '1'), ('C313', '1'), ('J18', '1'), ('J14', '2'),
             ('J22', '3')]
WF_MASSIV.append(('J7', '2'))     # DRIVE_N, Rückleiter der Fahrantriebe: nur zwei Stege möglich, bleibt massiv


def waermefallen():
    """L-02: Wärmefallen mit vier Stegen an den von Hand zu lötenden bedrahteten Pins, die in einer Fläche liegen."""
    zonen = [z for z in P.b.Zones() if not z.GetIsRuleArea()]
    n = {}
    for refs, klasse in ((WF_SIGNAL, 'Signal'), (WF_STROM, 'Strom')):
        for r in refs:
            for q in P.fp(r).Pads():
                if q.GetDrillSize().x <= 0 or not q.GetNetname() or (r, q.GetNumber()) in WF_MASSIV:
                    continue
                if not any(z.GetNetname() == q.GetNetname() and z.IsOnLayer(lid) and z.HitTestFilledArea(lid, q.GetPosition(), int(q.GetSize().x / 2) + MM(0.3))
                           for z in zonen for lid in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)):
                    continue                    # Pad hängt nur an Bahnen
                k = 'Leistung' if q.GetNetname() in WF_LEISTUNG else klasse
                steg, spalt = {'Signal': (0.5, 0.3), 'Strom': (1.0, 0.4), 'Leistung': (1.2, 0.4)}[k]
                q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
                q.SetLocalThermalSpokeWidthOverride(MM(steg))
                q.SetThermalGap(MM(spalt))
                n.setdefault(k, []).append(f'{r}.{q.GetNumber()}')
    for k, v in n.items():
        P.log.append(f'Wärmefallen {k}: {len(v)} Pads: {", ".join(v)}')


ALLE = {'tvs': tvs, 'masse': masse, 'mechanik': mechanik, 'schienen': schienen, 'bestueckung': bestueckung,
        'waermefallen': waermefallen}
if __name__ == '__main__':
    if not TEILE or any(t not in ALLE for t in TEILE):
        raise SystemExit(f'Teil angeben: {", ".join(ALLE)}')
    for t in TEILE:
        ALLE[t]()
    P.fill()
    print('\n'.join(P.log))
    print('OFFEN:', len(OFFEN))
    for o in OFFEN:
        print('  ', o)
    P.save()
