#!/usr/bin/python3.12
"""B18X: Kräfte an der Einpressklemme 7461103 (Würth Rev. 001.005, S. 1: 2,2 N·m, 40 N/30 N je Stift min., Reihen 7,62 mm, Teilung 2,54 mm, Körper 9 x 9 mm,
Schraubachse 14,0-5,0 = 9,0 mm über der Platine, Stufe 14,0-10,9 = 3,1 mm) und Plattendehnung beim Anziehen ohne Gegenhalten."""
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, 'A/rechnungen')
import numpy as np
from B18X_platte import Platte, LOCH
T, a, halb, faus, fein = 2.2, 7.62e-3, 4.5e-3, 30.0, 40.0
print('reines Kräftepaar: %.0f N je Reihe, %.0f N je Stift' % (T / a, T / a / 4))
r = np.array([halb + a / 2, halb - a / 2])  # Kippen um die Körperkante
F = T * r / (4 * np.sum(r**2))
print('Kippen um die Körperkante: %.0f N je Stift der gezogenen Reihe, %.0f N in der nahen' % tuple(F))
print('Haltemoment bei 30 N je Stift: linear %.2f N·m, alle acht voll %.2f N·m; Verhältnis zu 2,2: %.0f %% / %.0f %%' % (4 * faus * np.sum(r**2) / r[0], 4 * faus * np.sum(r), 100 * 4 * faus * np.sum(r**2) / r[0] / T, 100 * 4 * faus * np.sum(r) / T))
for Fz in (20, 50, 100):
    print('Kabelzug %d N in 9 mm Höhe: Moment %.2f N·m, %.0f N je Stift (Kräftepaar), %.0f N je Stift (Kippen quer zur Reihe)' % (Fz, Fz * 9e-3, Fz * 9e-3 / a / 4, Fz * 9e-3 * r[0] / (4 * np.sum(r**2))))
# Kabelzug längs der Stiftreihe (Kabel liegt quer zur Schraubachse -> Zug in x; Moment um y): wie oben.  Zug in Schraubrichtung: Moment um x, Stifte y=+-1,27,+-3,81
y = np.array([halb + 3.81e-3, halb + 1.27e-3, halb - 1.27e-3, halb - 3.81e-3])
for Fz in (50,):
    print('Zug %d N in Schraubrichtung: %.0f N am höchstbelasteten Stift' % (Fz, Fz * 9e-3 * y[0] / (2 * np.sum(y**2))))
print('Schraubachse 9,0 mm über Platine, Stufe 3,1 mm: %.1f mm Freiraum -> Kabelschuh bis %.1f mm Breite; +-0,2 mm: %.1f mm' % (9 - 3.1, 2 * 5.9, 2 * 5.7))
print('Einpressen: mindestens %.0f N je Klemme' % (8 * fein))
H = list(LOCH.values())
kl = {'J1': (20, 50, 0), 'J2': (20, 112, 0), 'J3': (222, 18, 0), 'J4': (263, 50, 90), 'J5': (252, 18, 0), 'J6': (263, 82, 90)}
for D in (14.0, 7.7):
    p = Platte(D, .15, 28, H)
    print('D = %.1f N·m' % D)
    for n, (x, y0, w) in kl.items():
        last, press = [], []
        for s in (-1, 1):
            for t in (-3.81, -1.27, 1.27, 3.81):
                dx, dy = (s * 3.81, t) if w == 0 else (t, s * 3.81)
                last.append((x + dx, y0 + dy, s * T / a / 4))
                press.append((x + dx, y0 + dy, 40.0))
        q = p.loesen(last)
        e = []
        for d in (8.0, 9.3, 12.0):
            X, Y = (x + d, y0) if w == 0 else (x, y0 + d)
            kx, ky, kxy = q.kruemmung(X, Y)
            e.append(1e6 * np.max(np.abs(np.linalg.eigvalsh(0.8e-3 * np.array([[kx, kxy], [kxy, ky]])))))
        kipp = (q.w(x + 3.81, y0) - q.w(x - 3.81, y0)) / 7.62 if w == 0 else (q.w(x, y0 + 3.81) - q.w(x, y0 - 3.81)) / 7.62
        wp = p.loesen(press).w(x, y0)
        print('   %s: Dehnung in 8,0/9,3/12 mm Abstand von der Klemmenmitte %s µm/m; Verdrehung der Klemme %.1f Grad; Einpressen 320 N ohne Matrix %.1f mm' % (n, ' / '.join('%.0f' % v for v in e), np.degrees(np.arctan(kipp)), wp))
