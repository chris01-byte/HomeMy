#!/usr/bin/env python3
"""A3 Schritt 4: restliche Layoutpunkte nach Schritt 3e.

Aufruf:  /usr/bin/python3 a3_schritt4_layout.py <kicad-ordner> <teil> [<teil> ...]

Teile (jeder Teil wird genau einmal angewandt, in dieser Reihenfolge):
  paste   A3-34  Lötpastenfenster: CCPAK1212 (Q1–Q10) sechs Fenster auf der Kühlfläche und kleinere Fenster an den
                 Anschlüssen (Nexperia), U1 vier Fenster auf der Mittelfläche (TI RGE0024T). Platine und Projektbibliothek.
  efuse   A3-34  U3/U4: das Via in der Massefläche als von der Rückseite verschlossen gekennzeichnet (Fertigungsvorgabe)
  u12     A3-34  Kühlfläche an der Ausgangsfahne von U12 (V3V3) mit Vias in die 3,3-V-Innenlage
  paste_lage  A3-34  Lage der sechs Pastenfenster der MOSFETs nach Nexperia Fig. 19 (Abstand 0,26 mm, Rand 0,40 mm)
  ccpak_land  A3-34  Anschlussflächen der MOSFETs auf das Herstellermaß (1,30 x 1,65 mm, Mitte +-5,675 mm; Kühlfläche
                     10,8 x 7,26 mm)
  kabelrichtung  A3-40  Aufdruck an J1 und J2: Die Akkukabel führen nach außen zum linken Platinenrand
                     (Entscheidung des Projektinhabers vom 2026-12-18)
  leistungsvias  A3-31  Vias 0,8/0,4 mm an den Kraftpads der Messwiderstände und an Fahne und Source-Anschlüssen
                     der MOSFETs, damit Ober- und Unterseite dort gemeinsam tragen (GP-11)
  kleber  A3-42  Klebeflächen neben C312, C313 und D63: Sperrfläche für Bauteile und Umriss mit „KLEBER“ im
                     Bestückungsdruck (Entscheidung E7: die hohen Bauteile werden festgeklebt)

Was nicht gelingt, steht am Ende unter OFFEN.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TEILE = sys.argv[2:]
import a3_schritt3_layout as s3  # noqa: E402  (Hilfsfunktionen; führt nichts aus)
from a3_bauteil_hilfen import *  # noqa: E402,F401,F403


def _nur_paste(fp, x, y, w, h):
    """Pad ohne Nummer nur auf der Pastenlage, Lage (x, y) im Koordinatensystem des Footprints."""
    q = pcbnew.PAD(fp)
    q.SetNumber('')
    q.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    q.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
    q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(w), MM(h)))
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Paste)
    q.SetLayerSet(ls)
    q.SetOrientation(fp.GetOrientation())
    fp.Add(q)
    q.SetFPRelativePosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    return q


def _paste_weg(q):
    ls = q.GetLayerSet()
    ls.RemoveLayer(pcbnew.F_Paste)
    q.SetLayerSet(ls)


def _zeile(x, y, w, h):
    return f'(pad "" smd rect (at {x:g} {y:g}) (size {w:g} {h:g})  (layers "F.Paste"))'


# CCPAK1212 / SOT8000A nach Nexperia PSMN1R0-100ASF, Fig. 19 (Maße aus der Footprint-Prüfung vom 2026-11-16):
# Kühlfläche sechs Fenster 3,16 x 3,10 mm (75 %), Anschlüsse 1,15 x 1,5 mm, Schablone 0,15 mm.
# Die Lage der sechs Fenster ist gleichmäßig verteilt (Zeichnung war nicht erneut abrufbar).
CC_FENSTER = (3.16, 3.10)
CC_PAD = (10.8, 7.25)
CC_X = [round(i * (CC_FENSTER[0] + (CC_PAD[0] - 3 * CC_FENSTER[0]) / 4), 3) for i in (-1, 0, 1)]
CC_Y = [round(s * (CC_FENSTER[1] + (CC_PAD[1] - 2 * CC_FENSTER[1]) / 3) / 2, 3) for s in (-1, 1)]
CC_ANSCHLUSS = (1.15, 1.5, 5.675)          # Breite, Länge, Mitte in y (Nexperia-Landmitte)
# U1 LM74930 RGE0024T nach TI: vier Fenster 0,94 x 0,94 mm, Mitten bei +-0,57 mm (77 %)
U1_FENSTER = (0.94, 0.57)


def paste():
    refs = [f'Q{i}' for i in range(1, 11)]
    neu = []
    for r in refs:
        fp = P.fp(r)
        if str(fp.GetFPID().GetLibItemName()) != 'CCPAK1212_SOT8000A':
            raise SystemExit(f'{r}: unerwarteter Footprint')
        if any(q.GetNumber() == '' for q in fp.Pads()):
            raise SystemExit(f'{r}: Pastenfenster sind schon vorhanden')
        for q in list(fp.Pads()):
            _paste_weg(q)
        for x in CC_X:
            for y in CC_Y:
                _nur_paste(fp, x, y, *CC_FENSTER)
        for x in (-5, -3, -1, 1, 3, 5):
            for s in (-1, 1):
                _nur_paste(fp, x, s * CC_ANSCHLUSS[2], CC_ANSCHLUSS[0], CC_ANSCHLUSS[1])
    zeilen = [_zeile(x, y, *CC_FENSTER) for x in CC_X for y in CC_Y] + \
             [_zeile(x, s * CC_ANSCHLUSS[2], CC_ANSCHLUSS[0], CC_ANSCHLUSS[1]) for x in (-5, -3, -1, 1, 3, 5) for s in (-1, 1)]
    s3._bib('PMU_RevA', 'CCPAK1212_SOT8000A', [
        (r'\(layers "F\.Cu" "F\.Paste" "F\.Mask"\)', '(layers "F.Cu" "F.Mask")', 13),
        (r'(\(pad "13" smd rect \(at 0 0\) \(size 10\.8 7\.25\)  \(layers "F\.Cu" "F\.Mask"\)\))', r'\1\n' + '\n'.join(zeilen), 1)])
    anteil = 6 * CC_FENSTER[0] * CC_FENSTER[1] / (CC_PAD[0] * CC_PAD[1])
    P.log.append(f'Q1–Q10: Kühlfläche 6 Fenster {CC_FENSTER[0]} x {CC_FENSTER[1]} mm bei x {CC_X}, y {CC_Y} '
                 f'({anteil * 100:.1f} % statt 100 %), Anschlüsse 12 Fenster {CC_ANSCHLUSS[0]} x {CC_ANSCHLUSS[1]} mm '
                 f'({CC_ANSCHLUSS[0] * CC_ANSCHLUSS[1] / (1.2 * 1.9) * 100:.0f} % der Padfläche)')
    fp = P.fp('U1')
    if str(fp.GetFPID().GetLibItemName()) != 'VQFN_RGE24_4x4_P0.5_EP_FLOAT' or any(q.GetNumber() == '' for q in fp.Pads()):
        raise SystemExit('U1: unerwarteter Footprint oder Fenster schon vorhanden')
    _paste_weg([q for q in fp.Pads() if q.GetNumber() == '25'][0])
    w, m = U1_FENSTER
    for x in (-m, m):
        for y in (-m, m):
            _nur_paste(fp, x, y, w, w)
    s3._bib('PMU_RevA', 'VQFN_RGE24_4x4_P0.5_EP_FLOAT', [
        (r'(\(pad "25" smd rect \(at 0 0\) \(size 2\.1 2\.1\)  \(layers "F\.Cu") "F\.Paste" ("F\.Mask"\)\))',
         r'\1 \2\n' + '\n'.join(_zeile(x, y, w, w) for x in (-m, m) for y in (-m, m)), 1)])
    P.log.append(f'U1: Mittelfläche 4 Fenster {w} x {w} mm bei +-{m} mm ({4 * w * w / 2.1 ** 2 * 100:.0f} % der Fläche statt 100 %)')


def efuse():
    """Die Vias in den Masseflächen bleiben in Größe und Lage (0,8/0,4 mm an U3 nach der Regel für Leistungsvias,
    0,6/0,3 mm an U4 als bestehendes Mitglied von PWR_TAP_CONTROL). Sie werden als von der Rückseite verschlossen
    gekennzeichnet (IPC-4761 Typ III-a). Ohne Verschluss zieht die Bohrung beim Löten Lot von der Massefläche ab:
    0,20 mm3 bei 0,4 mm Bohrung gegen rund 0,26 mm3 Lot aus den vier Pastenfenstern."""
    for r in ('U3', 'U4'):
        c = P.fp(r).GetPosition()
        cx, cy = mm(c.x), mm(c.y)
        vias = [t for t in P.b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'BATT_N'
                and abs(mm(t.GetPosition().x) - cx) < 1.3 and abs(mm(t.GetPosition().y) - cy) < 1.3]
        if len(vias) != 1:
            raise SystemExit(f'{r}: {len(vias)} Vias in der Massefläche statt 1')
        v = vias[0]
        v.SetBackPluggingMode(pcbnew.PLUGGING_MODE_PLUGGED)
        P.log.append(f'{r}: Via {mm(v.GetWidth(pcbnew.F_Cu))}/{mm(v.GetDrill())} mm bei ({cx}, {cy}) als von der Rückseite '
                     f'verschlossen gekennzeichnet')


def u12():
    tab = [q for q in P.fp('U12').Pads() if q.GetNumber() == '2' and mm(q.GetSize().y) > 3][0]
    if tab.GetNetname() != 'V3V3':
        raise SystemExit('U12: Fahne liegt nicht an V3V3')
    rect = (82.2, 149.2, 90.6, 153.5)
    P.add_zone('V3V3', 'F', rect, 'A3/U12_KUEHL', prio=prio())
    PATCH.setdefault('V3V3', []).append(rect)
    ok = s3.vias_fest('V3V3', [(83.4, 151.0), (83.4, 152.6), (85.4, 152.6), (87.4, 152.6), (89.4, 152.6), (87.4, 151.0)],
                      'U12 Kühlfläche', d=0.6, drill=0.3)
    P.log.append(f'U12: Kühlfläche V3V3 auf F, {len(ok)} Vias 0,6/0,3 mm in die 3,3-V-Innenlage')


# Nexperia PSMN1R0-100ASF, Fig. 19 "Reflow soldering footprint for CCPAK1212 (SOT8000A)", Ausgabe 24-08-26,
# vom Projektinhaber am 2026-12-18 als Bild übermittelt: Fenster 3,16 (3x) x 3,10 (2x), Abstand 0,26 mm (2x und
# zwischen den Reihen), Lötfläche 10,8 x 7,26 mm; Anschlüsse Lötfläche 1,30 x 1,65 mm, Paste 1,15 x 1,5 mm,
# Raster 2,0 mm, Abstand Anschlussfläche zur Kühlfläche 1,22 mm; Schablone 0,15 mm.
F19_X = [round(i * (3.16 + 0.26), 3) for i in (-1, 0, 1)]         # -3,42 / 0 / 3,42
F19_Y = [round(s * (3.10 + 0.26) / 2, 3) for s in (-1, 1)]        # -1,68 / 1,68
F19_LAND = (1.30, 1.65, round(7.26 / 2 + 1.22 + 1.65 / 2, 3))     # Breite, Länge, Mitte 5,675
F19_BASIS = (10.8, 7.26)


def paste_lage():
    alt_x = {x: n for x, n in zip(CC_X, F19_X)}
    alt_y = {y: n for y, n in zip(CC_Y, F19_Y)}
    n = 0
    for r in [f'Q{i}' for i in range(1, 11)]:
        fp = P.fp(r)
        for q in fp.Pads():
            if q.GetNumber() != '' or abs(mm(q.GetSize().x) - CC_FENSTER[0]) > 1e-6:
                continue
            rel = q.GetFPRelativePosition()
            x, y = round(mm(rel.x), 3), round(mm(rel.y), 3)
            if x not in alt_x or y not in alt_y:
                raise SystemExit(f'{r}: Fenster bei ({x}, {y}) nicht erwartet')
            q.SetFPRelativePosition(pcbnew.VECTOR2I(MM(alt_x[x]), MM(alt_y[y])))
            n += 1
    if n != 60:
        raise SystemExit(f'{n} Fenster statt 60')
    ers = []
    for x in CC_X:
        for y in CC_Y:
            ers.append((re.escape(f'(at {x:g} {y:g}) (size {CC_FENSTER[0]:g} {CC_FENSTER[1]:g})'),
                        f'(at {alt_x[x]:g} {alt_y[y]:g}) (size {CC_FENSTER[0]:g} {CC_FENSTER[1]:g})', 1))
    s3._bib('PMU_RevA', 'CCPAK1212_SOT8000A', ers)
    rand_x = (F19_BASIS[0] - 3 * CC_FENSTER[0] - 2 * 0.26) / 2
    P.log.append(f'Q1–Q10: 60 Pastenfenster auf die Lage nach Nexperia Fig. 19 gesetzt: Mitten x {F19_X}, y {F19_Y} '
                 f'(vorher x {CC_X}, y {CC_Y}); Abstand 0,26 mm, Rand {rand_x:.2f} mm')


def ccpak_land():
    w, l, m = F19_LAND
    n = 0
    for r in [f'Q{i}' for i in range(1, 11)]:
        fp = P.fp(r)
        for q in fp.Pads():
            if q.GetNumber() in [str(i) for i in range(1, 13)]:
                rel = q.GetFPRelativePosition()
                x, y = round(mm(rel.x), 3), round(mm(rel.y), 3)
                if abs(abs(y) - 5.65) > 1e-6 or abs(mm(q.GetSize().x) - 1.2) > 1e-6:
                    raise SystemExit(f'{r}.{q.GetNumber()}: unerwartete Lage oder Größe')
                q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(w), MM(l)))
                q.SetFPRelativePosition(pcbnew.VECTOR2I(MM(x), MM(math.copysign(m, y))))
                n += 1
            elif q.GetNumber() == '13':
                q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(F19_BASIS[0]), MM(F19_BASIS[1])))
    if n != 120:
        raise SystemExit(f'{n} Anschlussflächen statt 120')
    s3._bib('PMU_RevA', 'CCPAK1212_SOT8000A', [
        (r'\(at (-?\d+) (-?)5\.65\) \(size 1\.2 1\.9\)', rf'(at \1 \g<2>{m:g}) (size {w:g} {l:g})', 12),
        (r'\(size 10\.8 7\.25\)', f'(size {F19_BASIS[0]:g} {F19_BASIS[1]:g})', 1)])
    P.log.append(f'Q1–Q10: 120 Anschlussflächen 1,2 x 1,9 mm (Mitte +-5,65) -> {w} x {l} mm (Mitte +-{m}); '
                 f'Kühlfläche 10,8 x 7,25 -> {F19_BASIS[0]} x {F19_BASIS[1]} mm; Abstand zur Kühlfläche 1,075 -> 1,22 mm')


def kabelrichtung():
    daten = s3._druck_daten()
    for ref in ('J1', 'J2'):
        c = P.fp(ref).GetPosition()
        ok = None
        for dy in (-6.0, -6.5, -7.0, -7.5, -8.0, -5.5, 6.5, 7.0, 7.5, 8.0):
            y = round(mm(c.y) + dy, 2)
            pfeil = [(4.0 + 0.5 * i, y) for i in range(19)] + [(4.8, y - 0.6), (5.5, y - 1.0), (4.8, y + 0.6), (5.5, y + 1.0)]
            schrift = [(5.0 + 0.5 * i, y - 2.4 + 0.5 * j) for i in range(15) for j in range(3)]
            if all(s3._druck_frei(x, yy, 0.3, daten) for x, yy in pfeil + schrift):
                ok = y
                break
        if ok is None:
            OFFEN.append(f'{ref}: kein freier Platz für den Aufdruck der Kabelrichtung')
            continue
        s3.linie((13.0, ok), (4.0, ok), 0.3)
        s3.linie((4.0, ok), (5.5, ok - 1.0), 0.3)
        s3.linie((4.0, ok), (5.5, ok + 1.0), 0.3)
        s3.text('KABEL', 8.5, ok - 1.7, h=1.2, dick=0.2)
        P.log.append(f'{ref}: Pfeil nach links bei y {ok} mit Schriftzug KABEL (Akkukabel führt zum linken Platinenrand)')


def leistungsvias():
    import a3_hv_regel as hvr
    hv = set(hvr.HV_NETZE)

    def box(q):
        bb = q.GetBoundingBox()
        return (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))

    def setze(ref, pads, n, wer):
        fp = P.fp(ref)
        eigene = [q for q in fp.Pads() if q.GetNumber() in pads]
        net = eigene[0].GetNetname()
        if any(q.GetNetname() != net for q in eigene):
            raise SystemExit(f'{ref}: Pads {pads} liegen nicht an einem Netz')
        bx = [box(q) for q in eigene]
        b = (min(v[0] for v in bx), min(v[1] for v in bx), max(v[2] for v in bx), max(v[3] for v in bx))
        meiden = [box(q) for q in fp.Pads() if q.IsOnCopperLayer()]
        # 42-V-Regel: Vias eines 42-V-Netzes halten 0,45 mm zu fremden Pads, fremde Vias 0,45 mm zu 42-V-Pads
        P.pad_zuschlag = lambda pad, own, layer: 0.15 if (net in hv or pad.GetNetname() in hv) else 0.0
        try:
            sites = via_sites(net, b, n, (0.8, 0.4), ref, meiden=meiden, dmax=3.0)
        finally:
            P.pad_zuschlag = None
        for x, y in sites:
            P.via(net, x, y, 0.8, 0.4)
        P.log.append(f'{wer} {net}: {len(sites)} von {n} Vias gesetzt')
        return len(sites)

    summe = 0
    for ref in ('RSH1', 'RSH2'):
        for num in ('1', '4'):
            summe += setze(ref, (num,), 6, f'{ref}.{num} Kraftpad')
    for i in range(1, 11):
        ref = f'Q{i}'
        summe += setze(ref, ('13',), 4, f'{ref} Fahne')
        summe += setze(ref, ('2', '3', '4', '5', '6'), 4, f'{ref} Source')
    P.log.append(f'leistungsvias: {summe} Vias 0,8/0,4 mm gesetzt')


KLEBER = {            # Name: (x0, y0, x1, y1) – freie Streifen neben den hohen Bauteilen
    'C312_C313': (250.0, 182.4, 260.0, 185.6),      # zwischen den beiden Elkos (Lücke 3,9 mm)
    'C312': (261.9, 171.0, 265.9, 180.0),           # rechts neben C312
    'C313': (244.1, 188.0, 248.1, 197.0),           # links neben C313
    'D63': (231.9, 199.0, 235.9, 207.0),            # rechts neben D63
}


def kleber():
    daten = s3._druck_daten()
    for name, (x0, y0, x1, y1) in KLEBER.items():
        # frei von Bauteilen (Umrisse beider Seiten zählen nicht: nur die Bestückungsseite wird geklebt)
        treffer = P.courtyard_hits((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)
        if treffer:
            OFFEN.append(f'Klebefläche {name}: Bauteile im Weg: {sorted(treffer)}')
            continue
        z = pcbnew.ZONE(P.b)
        z.SetIsRuleArea(True)
        z.SetLayer(pcbnew.F_Cu)
        z.SetZoneName(f'A3/KLEBER_{name}')
        z.SetDoNotAllowFootprints(True)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowZoneFills(False)
        o = z.Outline()
        o.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            o.Append(MM(x), MM(y))
        P.b.Add(z)
        rand = [(x0 + 0.5 * i, y) for y in (y0, y1) for i in range(int((x1 - x0) / 0.5) + 1)] + \
               [(x, y0 + 0.5 * i) for x in (x0, x1) for i in range(int((y1 - y0) / 0.5) + 1)]
        # Der Umriss darf über abgedeckten Vias liegen, aber nicht über Lötflächen oder vorhandenem Druck.
        pads, druck, _ = daten
        frei = not any(pa - 0.3 <= x <= pc + 0.3 and pb - 0.3 <= y <= pd + 0.3 for x, y in rand for pa, pb, pc, pd in pads) \
            and not any(g.HitTest(V(x, y), MM(0.3)) for x, y in rand for g in druck)
        if frei:
            for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                s3.linie(a, b, 0.15)
            hoch = (y1 - y0) > (x1 - x0)
            t = s3.text('KLEBER', (x0 + x1) / 2, (y0 + y1) / 2, h=1.0, dick=0.15)
            if hoch:
                t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        P.log.append(f'Klebefläche {name}: ({x0}, {y0})–({x1}, {y1}), {(x1 - x0) * (y1 - y0):.0f} mm², '
                     f'Sperrfläche für Bauteile' + (', Umriss im Bestückungsdruck' if frei else ', kein Platz für den Aufdruck'))


ALLE = {'paste': paste, 'efuse': efuse, 'u12': u12, 'paste_lage': paste_lage, 'ccpak_land': ccpak_land,
        'kabelrichtung': kabelrichtung, 'leistungsvias': leistungsvias, 'kleber': kleber}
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
