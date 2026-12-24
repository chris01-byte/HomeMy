#!/usr/bin/python3
"""Lochbild von A4 für den Träger: ../mechanik/lochbild.csv (maßgeblich) und lochbild.svg (Kontrolle, 1:1 auf A3 quer).

  /usr/bin/python3 a4_lochbild.py

Liest die Platine nur. Gebohrt wird nach der Tabelle; vor dem Benutzen eines Ausdrucks die 100-mm-Strecke nachmessen.
"""
import csv
import os

import pcbnew

HIER = os.path.dirname(os.path.abspath(__file__))
A4 = os.path.dirname(HIER)
b = pcbnew.LoadBoard(os.path.join(A4, 'kicad', 'HomeMy_PMU_RevA.kicad_pcb'))
bb = b.GetBoardEdgesBoundingBox()
strich = max((d.GetWidth() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts), default=0) / 1e6
x0, y0 = bb.GetX() / 1e6 + strich / 2, bb.GetY() / 1e6 + strich / 2
W, H = round(bb.GetWidth() / 1e6 - strich, 2), round(bb.GetHeight() / 1e6 - strich, 2)
loecher = sorted(((f.GetReference(), round(p.GetPosition().x / 1e6 - x0, 2), round(p.GetPosition().y / 1e6 - y0, 2), p.GetDrillSize().x / 1e6)
                  for f in b.GetFootprints() if f.GetReference().startswith('H') for p in f.Pads() if p.GetDrillSize().x > 0), key=lambda z: int(z[0][1:]))
aus = os.path.join(A4, 'mechanik')
os.makedirs(aus, exist_ok=True)
with open(os.path.join(aus, 'lochbild.csv'), 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['loch', 'x_von_links_mm', 'y_von_oben_mm', 'y_von_unten_mm', 'bohrung_platine_mm', 'bohrung_traeger_mm'])
    w.writerows([r, f'{x:g}', f'{y:g}', f'{H - y:g}', f'{d:g}', '3,4 bis 3,6'] for r, x, y, d in loecher)
RX, RY = 25, 13                                        # A3 quer: 420 x 297 mm
z = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + 2 * RX:g}mm" height="{H + 2 * RY:g}mm" viewBox="{-RX} {-RY} {W + 2 * RX:g} {H + 2 * RY:g}" '
     'font-family="sans-serif" font-size="4.5">',
     f'<rect x="{-RX}" y="{-RY}" width="{W + 2 * RX:g}" height="{H + 2 * RY:g}" fill="white"/>',
     f'<rect width="{W:g}" height="{H:g}" fill="none" stroke="black" stroke-width="0.4"/>',
     f'<text x="{W / 2:g}" y="-5" text-anchor="middle">PMU Rev A4, Ansicht von oben (Bestückungsseite), {W:g} × {H:g} mm, Maße von links oben; maßgeblich ist lochbild.csv</text>',
     f'<path d="M90 {H + 4:g} v4 m0 -2 h100 m0 -2 v4" fill="none" stroke="black" stroke-width="0.3"/>',
     f'<text x="194" y="{H + 7.5:g}">Kontrollstrecke 100 mm</text>']
for r, x, y, d in loecher:
    rechts = x < W - 50
    z += [f'<circle cx="{x:g}" cy="{y:g}" r="{d / 2:g}" fill="none" stroke="black" stroke-width="0.3"/>',
          f'<path d="M{x - 4:g} {y:g} h8 M{x:g} {y - 4:g} v8" stroke="black" stroke-width="0.15"/>',
          f'<text x="{x + (5 if rechts else -5):g}" y="{y - 1:g}" text-anchor="{"start" if rechts else "end"}">{r}  x {x:g}  y {y:g}</text>']
open(os.path.join(aus, 'lochbild.svg'), 'w', encoding='utf-8').write('\n'.join(z + ['</svg>']) + '\n')
print(f'Platine {W:g} x {H:g} mm, {len(loecher)} Löcher')
