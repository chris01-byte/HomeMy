#!/usr/bin/env python3
"""Lochzeichnung der A3-Platine für die Halterung (A3-41): Tabelle und Zeichnung der Befestigungslöcher.

Aufruf:  /usr/bin/python3 a3_lochbild.py [<kicad-ordner>] [<ausgabeordner>]
Liest die Platine nur und schreibt lochbild.csv und lochbild.svg (Ansicht von oben, Maße in mm).
"""
import csv
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'kicad')
AUS = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'mechanik')
b = pcbnew.LoadBoard(os.path.join(KICAD, 'HomeMy_PMU_RevA.kicad_pcb'))
bb = b.GetBoardEdgesBoundingBox()
# Der Umriss ist die Mittellinie der Randlinie; die Hüllbox enthält deren halbe Strichbreite.
strich = max((d.GetWidth() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts), default=0) / 1e6
x0, y0 = round(bb.GetX() / 1e6 + strich / 2, 3), round(bb.GetY() / 1e6 + strich / 2, 3)
W, H = round(bb.GetWidth() / 1e6 - strich, 3), round(bb.GetHeight() / 1e6 - strich, 3)
loecher = []
for f in b.GetFootprints():
    if not f.GetReference().startswith('H'):
        continue
    for p in f.Pads():
        if p.GetDrillSize().x > 0:
            loecher.append((f.GetReference(), round(p.GetPosition().x / 1e6 - x0, 3), round(p.GetPosition().y / 1e6 - y0, 3),
                            round(p.GetDrillSize().x / 1e6, 3), p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH))
loecher.sort(key=lambda l: int(l[0][1:]))
os.makedirs(AUS, exist_ok=True)
with open(os.path.join(AUS, 'lochbild.csv'), 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh)
    w.writerow(['loch', 'x_von_links_mm', 'y_von_oben_mm', 'y_von_unten_mm', 'bohrung_mm', 'durchkontaktiert'])
    for r, x, y, d, npth in loecher:
        w.writerow([r, f'{x:g}', f'{y:g}', f'{H - y:g}', f'{d:g}', 'nein' if npth else 'ja'])
s = 3.0
rand = 25
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{(W + 2 * rand) * s:g}" height="{(H + 2 * rand) * s:g}" '
       f'viewBox="{-rand} {-rand} {W + 2 * rand} {H + 2 * rand}" font-family="sans-serif">',
       f'<rect x="{-rand}" y="{-rand}" width="{W + 2 * rand}" height="{H + 2 * rand}" fill="white"/>',
       f'<rect x="0" y="0" width="{W:g}" height="{H:g}" fill="none" stroke="black" stroke-width="0.5"/>',
       f'<text x="{W / 2:g}" y="-12" font-size="7" text-anchor="middle">PMU Rev A3 – Befestigungslöcher, Ansicht von oben '
       f'(Bestückungsseite), Platine {W:g} × {H:g} mm</text>',
       f'<text x="{W / 2:g}" y="{H + 14:g}" font-size="5" text-anchor="middle">Maße in mm ab linker und oberer Kante; '
       f'kupferfreier Ring 1,5 mm um jedes Loch; Tabelle: lochbild.csv</text>']
for r, x, y, d, npth in loecher:
    svg.append(f'<circle cx="{x:g}" cy="{y:g}" r="{d / 2:g}" fill="none" stroke="black" stroke-width="0.4"/>')
    svg.append(f'<line x1="{x - 3:g}" y1="{y:g}" x2="{x + 3:g}" y2="{y:g}" stroke="black" stroke-width="0.15"/>')
    svg.append(f'<line x1="{x:g}" y1="{y - 3:g}" x2="{x:g}" y2="{y + 3:g}" stroke="black" stroke-width="0.15"/>')
    tx = x + 4 if x < W - 40 else x - 4
    anker = 'start' if x < W - 40 else 'end'
    svg.append(f'<text x="{tx:g}" y="{y - 1:g}" font-size="5" text-anchor="{anker}">{r} Ø{d:g}</text>')
    svg.append(f'<text x="{tx:g}" y="{y + 5:g}" font-size="4.2" text-anchor="{anker}">x {x:g} / y {y:g}</text>')
svg.append('</svg>')
open(os.path.join(AUS, 'lochbild.svg'), 'w', encoding='utf-8').write('\n'.join(svg) + '\n')
print(f'Platine {W:g} x {H:g} mm, {len(loecher)} Löcher')
for l in loecher:
    print(' ', l)
