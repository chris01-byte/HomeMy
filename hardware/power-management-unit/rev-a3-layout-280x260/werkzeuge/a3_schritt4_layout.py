#!/usr/bin/env python3
"""A3 Schritt 4: restliche Layoutpunkte nach Schritt 3e.

Aufruf:  /usr/bin/python3 a3_schritt4_layout.py <kicad-ordner> <teil> [<teil> ...]

Teile (jeder Teil wird genau einmal angewandt, in dieser Reihenfolge):
  paste   A3-34  Lötpastenfenster: CCPAK1212 (Q1–Q10) sechs Fenster auf der Kühlfläche und kleinere Fenster an den
                 Anschlüssen (Nexperia), U1 vier Fenster auf der Mittelfläche (TI RGE0024T). Platine und Projektbibliothek.
  efuse   A3-34  U3/U4: das Via in der Massefläche als von der Rückseite verschlossen gekennzeichnet (Fertigungsvorgabe)
  u12     A3-34  Kühlfläche an der Ausgangsfahne von U12 (V3V3) mit Vias in die 3,3-V-Innenlage

Was nicht gelingt, steht am Ende unter OFFEN.
"""
import os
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


ALLE = {'paste': paste, 'efuse': efuse, 'u12': u12}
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
