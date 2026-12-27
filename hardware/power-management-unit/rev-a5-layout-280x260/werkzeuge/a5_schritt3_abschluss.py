#!/usr/bin/env python3
"""A5 Schritt 3: Abschluss der Leiterplatte (nach Schritt 2).

Aufruf:  /usr/bin/python3 a5_schritt3_abschluss.py <kicad-ordner> <teil> [<teil> ...]     in dieser Reihenfolge, jeder Teil einmal

  pads       neue Vias mindestens 0,20 mm neben Lötflächen (Regel von A4-22)
  vias       zweites Via an jeder Stelle der neuen Freigabe-, Gate- und Messleitungen (Regel von A4-13)
  aufdruck   Schriftfeld, Bezeichner der neuen Teile, Namen der neuen Messpunkte; vorhandener Druck weicht nur dort, wo neue Teile liegen

Alle Teile benutzen die Funktionen von A4 mit den Listen von A5. Der übrige Druck von A4 bleibt, wo er ist.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from a5_bauteil_hilfen import *  # noqa: E402,F401,F403
from a5_bauteil_hilfen import P, S5, A4W, mm, OFFEN  # noqa: E402
import a4_schritt4_abschluss as A  # noqa: E402
import a4_schritt5_aufdruck as D  # noqa: E402
import pcbnew  # noqa: E402

A4_PLATINE = os.path.join(A4W, '..', 'kicad', 'HomeMy_PMU_RevA.kicad_pcb')
NEU = [c['ref'] for c in S5.NEU if not c.get('virtual')]
PIN_1 = {'Q601': (221.0, 62.6, 1.0), 'U601': (217.95, 82.45, 0.5)}      # Punkt neben Anschluss 1 wie an Q1 bis Q10, U1 und U2: (x, y, Durchmesser)
MESSPUNKTE = {47: 'ANTRIEB+ 42V', 48: 'ANTRIEB EIN', 49: 'ANTRIEB FLT'}


def pads():
    A.vias_neben_pads()
    # zwei Vias von A4 (MAIN_VS an U1, MAIN_KELVIN_N an C4) liegen seit A4 bei 0,16 und 0,19 mm und bleiben, wo sie sind
    OFFEN[:] = [o for o in OFFEN if not o.startswith(('Via MAIN_VS (69.87, 100.34)', 'Via MAIN_KELVIN_N (72.80, 99.70)'))]


def vias():
    A.KETTEN = ['DRIVE_GATE_EN', 'DRIVE_INP', 'DRIVE_PERMIT_IN', 'DRIVE_ARMED_IN', 'ESP_DRIVE_REQUEST', 'MOTION_PERMIT', 'MOTION_ARMED', 'DRIVE_FLT_N', 'DRIVE_FLT_ESP_N',
                'DRIVE_GATE_DRIVE', 'DRIVE_KELVIN_P', 'DRIVE_KELVIN_N', 'DRIVE_CS_P', 'DRIVE_CSP_F']
    A.EINZELNE, A.AUSLASSEN = [], []
    A.KETTEN_3V3 = (213.5, 199.5, 216.5, 208.0)          # 3,3 V an U602
    A.KETTEN_MASSE = []
    A.zweite_vias()


def _kasten(t):
    b = t.GetBoundingBox()
    return mm(b.GetX()), mm(b.GetY()), mm(b.GetRight()), mm(b.GetBottom())


def _trifft(a, b, rand=0.0):
    return a[0] < b[2] + rand and b[0] < a[2] + rand and a[1] < b[3] + rand and b[1] < a[3] + rand


def aufdruck():
    D.linien(sys.argv[1])
    t = P.b.GetTitleBlock()
    t.SetTitle('HomeMy PMU Rev A5 — WIP / NOT RELEASED')
    t.SetDate(S5.DATUM)
    t.SetRevision('A5')
    P.b.SetTitleBlock(t)
    titel = [g for g in P.b.GetDrawings() if g.GetClass() == 'PCB_TEXT' and g.GetText() == 'HomeMy PMU Rev A4']
    if len(titel) != 1:
        raise SystemExit('Titel der Platine nicht eindeutig gefunden')
    titel[0].SetText('HomeMy PMU Rev A5')
    for x, y, d in PIN_1.values():
        g = pcbnew.PCB_SHAPE(P.b, pcbnew.SHAPE_T_CIRCLE)
        g.SetCenter(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        g.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x + d / 4), pcbnew.FromMM(y)))
        g.SetWidth(pcbnew.FromMM(d / 2))
        g.SetLayer(pcbnew.F_SilkS)
        P.b.Add(g)
    # --- wo neue Teile und neue Bohrungen liegen, weicht der alte Druck
    belegt = []
    for r in NEU:
        f = P.fp(r)
        f.Reference().SetVisible(False)
        belegt += [(_kasten(q), 0.25) for q in f.Pads()] + [(_kasten(g), 0.2) for g in f.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS]
        c = f.GetCourtyard(pcbnew.F_CrtYd)
        belegt.append((_kasten_bbox(c.BBox()), 0.0))
    alt = {(round(mm(v.GetPosition().x), 2), round(mm(v.GetPosition().y), 2)) for v in pcbnew.LoadBoard(A4_PLATINE).GetTracks() if v.GetClass() == 'PCB_VIA'}
    for v in P.b.GetTracks():
        x, y = round(mm(v.GetPosition().x), 2), round(mm(v.GetPosition().y), 2)
        if v.GetClass() == 'PCB_VIA' and (x, y) not in alt:
            r = mm(v.GetDrillValue()) / 2
            belegt.append(((x - r, y - r, x + r, y + r), 0.1))
    weichen = []
    for f in P.b.GetFootprints():
        q = f.Reference()
        if f.GetReference() not in NEU and q.IsVisible() and any(_trifft(_kasten(q), b, m) for b, m in belegt):
            q.SetVisible(False)
            weichen.append(f.GetReference())
    texte = []
    for g in list(P.b.GetDrawings()):
        if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() == 'PCB_TEXT' and any(_trifft(_kasten(g), b, m) for b, m in belegt):
            texte.append((g.GetText(), mm(g.GetTextHeight()), mm(g.GetTextThickness())))
            P.rm(g)
    D.R[0] = D.Raster()
    for f in P.b.GetFootprints():
        if f.Reference().IsVisible():
            D.R[0].kasten(f.Reference())
    ziele = {s: (x, y) for s, (x, y), *_ in D.STECKER.values()}
    for i, s in {**D.MESSPUNKTE, **MESSPUNKTE}.items():
        ziele[f'TP{i} {s}'] = P.pp(f'TP{i}', 1)
    for s, h, d in texte:
        if s not in ziele:
            raise SystemExit(f'Text „{s}“ liegt unter neuen Teilen und hat keinen bekannten Ort')
        D.beschrifte(s, *ziele[s], h, d, 14.0, (0, 90) if s.startswith('TP') else (0,))
    for i, s in MESSPUNKTE.items():
        D.beschrifte(f'TP{i} {s}', *ziele[f'TP{i} {s}'], 1.0, 0.15, 9.0, (0, 90))
    P.log.append(f'Druck versetzt: {len(texte)} Texte {[s for s, *_ in texte]}, {len(weichen)} Bezeichner {sorted(weichen)}')
    setzen = set(weichen) | set(NEU)
    D.STECKER = {f.GetReference(): None for f in P.b.GetFootprints() if f.GetReference() not in setzen or f.GetReference().startswith('TP')}
    D.bezeichner()


def _kasten_bbox(b):
    return mm(b.GetX()), mm(b.GetY()), mm(b.GetRight()), mm(b.GetBottom())


for teil_ in sys.argv[2:]:
    globals()[teil_]()
fertig()
