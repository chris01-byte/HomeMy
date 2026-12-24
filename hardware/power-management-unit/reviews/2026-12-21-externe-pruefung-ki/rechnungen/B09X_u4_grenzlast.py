#!/usr/bin/env python3
"""B09X: größte 5-V-Last beim Start, mit der U4 den DDR-30L-5 bei 42 V noch hochbringt (Modell und Quellen in B09X_anlauf.py).
Empfindlichkeit: Eichfaktor der Zth 0,8 (trifft Bild 8-4) oder 1,0 (Zth unverändert aus Bild 6-18)."""
import B09X_anlauf as m
def grenze(C, iol, r, **kw):
    ok = lambda P: m.anlauf(42., C, m.Sanft(5., 3.4e-3, 7.2e-3, P, 18.5, 17.4), r=r, iol=iol, **kw)[0] == 'hoch'
    lo, hi = 0.2, 30.
    if not ok(lo): return 0.
    if ok(hi): return hi
    for _ in range(6):
        p = (lo + hi) / 2
        if ok(p): lo = p
        else: hi = p
    return lo
for f, t in ((1.0, 'Eichung Bild 8-4 (Faktor 0,8)'), (1.25, 'ohne Eichung (Faktor 1,0)')):
    r = [a * f for a in m.R_PL]; e = [a * f for a in m.R_EVM]
    print(t)
    for nm, C, iol, kw in (('typisch, 40 °C, 680 uF', 680e-6, 1.98, m.TYP), ('ungünstig, 55 °C, 816 uF', 816e-6, 1.82, dict(m.UNG, Tb=55.)), ('ungünstig, 63 °C, 816 uF', 816e-6, 1.82, dict(m.UNG, Tb=63.)), ('ungünstig, 70 °C, 816 uF', 816e-6, 1.82, m.UNG)):
        print('  %-28s Startlast höchstens %5.1f W   (mit der Zth des EVM %5.1f W)' % (nm, grenze(C, iol, r, **kw), grenze(C, iol, e, **kw)), flush=True)
