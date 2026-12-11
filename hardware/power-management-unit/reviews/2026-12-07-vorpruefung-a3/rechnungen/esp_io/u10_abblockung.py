#!/usr/bin/python3
"""Abstand der V3V3-Kondensatoren zu U10 Pad 2 (3V3). Liest nur eine KOPIE der A2-Leiterplatte.
Aufruf: /usr/bin/python3 -I skripte/u10_abblockung.py kicad_kopie/HomeMy_PMU_RevA.kicad_pcb"""
import sys, math, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
mm = lambda v: v / 1e6
u10 = b.FindFootprintByReference("U10")
p2 = [p for p in u10.Pads() if p.GetNumber() == "2"][0]
x0, y0 = mm(p2.GetPosition().x), mm(p2.GetPosition().y)
print(f"U10 Mitte ({mm(u10.GetPosition().x):.1f},{mm(u10.GetPosition().y):.1f}) Pad2 {p2.GetNetname()} ({x0:.2f},{y0:.2f})")
rows = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if not ref.startswith("C"):
        continue
    nets = {p.GetNetname() for p in fp.Pads()}
    if "V3V3" in nets:
        d = min(math.hypot(mm(p.GetPosition().x) - x0, mm(p.GetPosition().y) - y0) for p in fp.Pads() if p.GetNetname() == "V3V3")
        rows.append((d, ref, fp.GetValue(), mm(fp.GetPosition().x), mm(fp.GetPosition().y)))
for d, ref, val, x, y in sorted(rows)[:10]:
    print(f"{ref:5s} {val:6s} ({x:6.1f},{y:6.1f}) Abstand V3V3-Pad zu U10.2: {d:5.1f} mm")
for ref in ("U12", "C238", "C239", "C237", "J21", "J15", "C310", "R324"):
    fp = b.FindFootprintByReference(ref)
    print(f"{ref}: ({mm(fp.GetPosition().x):.1f},{mm(fp.GetPosition().y):.1f})")
