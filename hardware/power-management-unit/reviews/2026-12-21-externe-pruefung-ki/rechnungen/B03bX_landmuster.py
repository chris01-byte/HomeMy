#!/usr/bin/env python3
"""Gegenprüfung B03b: Lage der Pads im Gehäusekoordinatensystem (Drehung herausgerechnet), Umlaufsinn, Raster, Reihenabstand.
Nur Platinendatei. Umlaufsinn: Blick auf die Bauteilseite, Pin 1 oben links, Zählung gegen den Uhrzeigersinn."""
import sys, math
sys.dont_write_bytecode = True
import pcbnew
from pathlib import Path
A = Path(__file__).resolve().parent.parent
b = pcbnew.LoadBoard(str(A/'kopie/kicad_modell/HomeMy_PMU_RevA.kicad_pcb')); mm = pcbnew.ToMM
def lokal(f):
    p0 = f.GetPosition(); w = f.GetOrientationDegrees(); a = math.radians(w)
    out = []
    for p in f.Pads():
        d = p.GetPosition(); dx, dy = mm(d.x-p0.x), mm(d.y-p0.y)
        # KiCad: y nach unten, Drehung positiv gegen den Uhrzeigersinn (Blick von oben)
        x = dx*math.cos(a) - dy*math.sin(a); y = dx*math.sin(a) + dy*math.cos(a)
        s = p.GetSize(); out.append((p.GetNumber(), round(x,3), round(y,3), round(mm(s.x),3), round(mm(s.y),3), round(mm(p.GetDrillSize().x),3), p.GetNetname()))
    return out
gruppen = {}
for f in b.GetFootprints():
    r = f.GetReference()
    if r in sys.argv[1:] or not sys.argv[1:]:
        L = [q for q in lokal(f) if q[0]]
        key = (str(f.GetFPID().GetLibItemName()), tuple(sorted((q[0],)+q[1:6] for q in L)), f.GetLayerName())
        gruppen.setdefault(key, []).append(r)
want = ('SOT-23', 'VSSOP', 'TSSOP', 'SOT-223', 'SOD-523', 'JST_GH', 'PinHeader', 'PhoenixContact', 'ESP32')
for (name, pads, lage), refs in sorted(gruppen.items()):
    if not any(w in name for w in want): continue
    print(name, lage, sorted(refs))
    num = [p for p in pads if p[0].isdigit()]
    num.sort(key=lambda p: int(p[0]))
    # Umlaufsinn über Vorzeichen der Fläche (nur wenn >= 3 Pads und keine Reihe)
    if len({p[1] for p in num}) > 1 and len(num) >= 3:
        fl = sum(num[i][1]*num[(i+1)%len(num)][2]-num[(i+1)%len(num)][1]*num[i][2] for i in range(len(num)))
        print('   Umlaufsinn:', 'gegen den Uhrzeigersinn (richtig)' if fl < 0 else 'IM UHRZEIGERSINN', 'Pin 1 bei (%.2f | %.2f)' % num[0][1:3])
    for p in (num if len(num) <= 8 else num[:3]+num[-3:]): print('   ', p[0], 'x %.3f y %.3f  %.3f x %.3f  Loch %.2f' % p[1:6])
    rest = [p for p in pads if not p[0].isdigit()]
    for p in rest[:4]: print('   ', p)
