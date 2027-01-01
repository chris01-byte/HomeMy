"""Wie genau trifft HomeMY die Ladestation? Viele Anfahrten mit zufälligen Fehlern, nur gerechnet.

Der kleine LiDAR (STL-27L) misst die Kerbe der Station, der Roboter fährt danach die letzten 70 cm geradeaus heran. Kein ROS,
kein echter Code aus src/, keine Hardware. Es geht nur um die Frage, wie viel Versatz die Kontakte vertragen müssen.

    python3 anfahrt.py [--fahrten 2000] [--streng]

Maße aus docs/knowledge/robot-geometry.md und src/homemy_description/config/geometry.yaml. Fehler des LiDARs aus dem Datenblatt
(STL-27L V0.3, 7.2: im Mittel ±15 mm bis 2 m, Streuung 5 mm). Alles mit „angenommen“ ist nicht gemessen. --streng verdoppelt es.
"""
import argparse
from multiprocessing import Pool

import numpy as np

ACHSE = 0.0906                      # m, Radachse vor der Robotermitte
NASE = 0.200 - ACHSE                # m von der Achse bis zur Vorderkante, dort sitzen die Kontakte
LIDAR = 0.156 - ACHSE               # m von der Achse bis zum LiDAR
STRAHL = np.radians(360 / 2160) * 2 # Winkel zwischen zwei Strahlen, nur jeder zweite gerechnet: eher zu ungenau
TAKT = 0.1                          # s je Umdrehung
# Kerbe in 16 cm Höhe, von oben gesehen. x zeigt von der Station ins Zimmer, x = 0 ist die Ebene der Kontakte.
# Ränder 0,5 cm dahinter, Spitze 9,5 cm dahinter, 20 cm breit, daneben je 10 cm ebene Fläche.
ECKEN = np.array([(-0.005, -0.20), (-0.005, -0.10), (-0.095, 0.0), (-0.005, 0.10), (-0.005, 0.20)])


def strahlen(px, py, blick, rng, streuung, versatz):
    """Abstände aller Strahlen zur Station. Form: (Fahrten, Strahlen)."""
    winkel = np.arange(-np.radians(75), np.radians(75), STRAHL)
    richtung = blick[:, None] + winkel[None]
    cx, cy = np.cos(richtung), np.sin(richtung)
    best = np.full(richtung.shape, np.inf)
    wand = np.zeros(richtung.shape, int)
    for i, (a, b) in enumerate(zip(ECKEN[:-1], ECKEN[1:])):
        ex, ey = b - a
        nenner = cx * ey - cy * ex
        with np.errstate(divide='ignore', invalid='ignore'):
            t = ((a[0] - px[:, None]) * ey - (a[1] - py[:, None]) * ex) / nenner
            s = ((a[0] - px[:, None]) * cy - (a[1] - py[:, None]) * cx) / nenner
        ok = (t > 0.02) & (s >= 0) & (s <= 1) & (t < best)
        best, wand = np.where(ok, t, best), np.where(ok, i, wand)
    gemessen = best + rng.normal(0, streuung, best.shape) + np.take_along_axis(versatz, wand, axis=1)
    return winkel, np.where(np.isfinite(best), gemessen, np.nan)


def einpassen(winkel, abstand, x, y, w):
    """Lage des LiDARs zur Station aus einem Umlauf, kleinste Quadrate von der letzten bekannten Lage aus."""
    a, b = ECKEN[:-1], ECKEN[1:]
    richtung = (b - a) / np.linalg.norm(b - a, axis=1)[:, None]
    normale = np.stack([-richtung[:, 1], richtung[:, 0]], axis=1)
    for _ in range(3):
        px = x[:, None] + abstand * np.cos(w[:, None] + winkel)
        py = y[:, None] + abstand * np.sin(w[:, None] + winkel)
        # Abstand jedes Punkts zu jeder der vier Flächen, die nächste zählt
        rx, ry = px[..., None] - a[:, 0], py[..., None] - a[:, 1]
        laengs = np.clip(rx * richtung[:, 0] + ry * richtung[:, 1], 0, np.linalg.norm(b - a, axis=1))
        fern = np.hypot(rx - laengs * richtung[:, 0], ry - laengs * richtung[:, 1])
        k = np.nanargmin(np.where(np.isnan(fern), np.inf, fern), axis=-1)
        n = normale[k]
        rest = (px - a[k, 0]) * n[..., 0] + (py - a[k, 1]) * n[..., 1]
        gut = np.isfinite(rest) & (np.abs(rest) < 0.04)
        j = np.stack([n[..., 0], n[..., 1], -(py - y[:, None]) * n[..., 0] + (px - x[:, None]) * n[..., 1]], axis=-1)
        j, r = np.where(gut[..., None], j, 0), np.where(gut, rest, 0)
        h = np.einsum('fsi,fsj->fij', j, j) + np.eye(3) * 1e-6
        d = np.linalg.solve(h, np.einsum('fsi,fs->fi', j, r)[..., None])[..., 0]
        x, y, w = x - d[:, 0], y - d[:, 1], w - d[:, 2]
    return x, y, w


def fahren(zahl, rng, faktor):
    """Ergebnis je Fahrt an den Kontakten: Versatz zur Seite, Schräge, Ende der Fahrt gegen das Soll."""
    # Nach dem Hindrehen steht er 0,70 m vor der Station, mit dem Rest, den das Drehen übrig lässt (angenommen)
    x = NASE + 0.70 + rng.normal(0, 0.02, zahl)
    y, w = rng.normal(0, 0.025 * faktor, zahl), np.pi + rng.normal(0, np.radians(2.0) * faktor, zahl)
    versatz = rng.uniform(-0.015, 0.015, (zahl, 1)) + rng.normal(0, 0.003 * faktor, (zahl, 4))      # m, je Fläche etwas anders: angenommen
    einbau_y, einbau_w = rng.normal(0, 0.0015 * faktor, zahl), rng.normal(0, np.radians(0.3) * faktor, zahl)     # nach dem Einmessen
    rad = rng.normal(0, 0.005 * faktor, zahl)                                                       # ungleiche Räder, Krümmung in 1/m ~ rad/Spur
    rolle = rng.normal(0, np.radians(1.5) * faktor, zahl)                                           # Stützrollen schwenken beim Anfahren
    sx, sy, sw = x + LIDAR * np.cos(w), y + LIDAR * np.sin(w), w.copy()                             # geschätzte Lage des LiDARs
    sx, sy, sw = sx + rng.normal(0, .01, zahl), sy + rng.normal(0, .01, zahl), sw + rng.normal(0, .02, zahl)
    weg, drehen = np.zeros(zahl), np.zeros(zahl)
    unterwegs = np.ones(zahl, bool)
    ende = np.zeros(zahl)
    for schritt in range(400):
        lx, ly = x + LIDAR * np.cos(w) - einbau_y * np.sin(w), y + LIDAR * np.sin(w) + einbau_y * np.cos(w)
        winkel, abstand = strahlen(lx, ly, w + einbau_w, rng, 0.005 * faktor, versatz)
        mx, my, mw = einpassen(winkel, abstand, sx, sy, sw)
        sx, sy, sw = sx + 0.4 * (mx - sx), sy + 0.4 * (my - sy), sw + 0.4 * (mw - sw)
        # Regler: auf die Mittellinie und gerade. Der Befehl wirkt einen Takt später.
        ay, aw = sy - LIDAR * np.sin(sw), np.pi - sw
        nase = sx - 0.044                                                                           # so weit ist die Nase noch weg
        v = np.where(nase > 0.15, 0.10, 0.05) * unterwegs
        l = 0.14
        befehl = np.clip(v * (2 / l * aw + ay / l ** 2), -0.25, 0.25) * unterwegs
        for _ in range(5):
            dt = TAKT / 5
            stoss = (rng.random(zahl) < v * dt / 0.3) * rng.normal(0, np.radians(0.3) * faktor, zahl)   # Fugen
            gier = drehen + v * rad / 0.40 + np.where(weg < 0.05, v * rolle / 0.05, 0)
            x, y, w = x + v * np.cos(w) * dt, y + v * np.sin(w) * dt, w + gier * dt + stoss * unterwegs
            weg += v * dt
            sx, sy, sw = sx + v * np.cos(sw) * dt - drehen * dt * LIDAR * np.sin(sw), sy + v * np.sin(sw) * dt + drehen * dt * LIDAR * np.cos(sw), sw + drehen * dt
        drehen = befehl
        angekommen = unterwegs & (sx - 0.044 <= 0)
        ende = np.where(angekommen, x + NASE * np.cos(w), ende)
        unterwegs &= ~angekommen
        if not unterwegs.any():
            break
    return y + NASE * np.sin(w), np.degrees(w - np.pi), ende, unterwegs


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--fahrten', type=int, default=2000)
    p.add_argument('--streng', action='store_true')
    a = p.parse_args()
    with Pool() as pool:
        teile = pool.starmap(fahren, [(100, np.random.default_rng(i), 2.0 if a.streng else 1.0) for i in range(max(1, a.fahrten // 100))])
    seite, schraeg, ende, offen = (np.concatenate(t) for t in zip(*teile))
    print(f'{len(seite)} Fahrten, {"doppelte" if a.streng else "einfache"} Fehler, nicht angekommen: {offen.sum()}')
    for name, wert, einheit in (('Versatz zur Seite', seite * 1000, 'mm'), ('Schräge', schraeg, 'Grad'), ('Ende der Fahrt ohne Anschlag', ende * 1000, 'mm')):
        b = np.abs(wert)
        print(f'{name:30s} Mitte {wert.mean():6.1f}  95 % {np.percentile(b, 95):5.1f}  99,9 % {np.percentile(b, 99.9):5.1f}  größter {b.max():5.1f} {einheit}')
    for name, grenze, winkel in (('Kontaktfeld mit vier Streifen', 40, 5), ('Stecker TE 2400405, quer eingebaut', 10, 5)):
        gut = (np.abs(seite) * 1000 <= grenze) & (np.abs(schraeg) <= winkel)
        print(f'{name}: {grenze} mm und {winkel} Grad erlaubt, {(~gut).sum()} von {len(gut)} daneben')
