"""Druckteile der Ladestation und des Kontaktfelds am Roboter.

    python3 teile.py            prüft und schreibt druck/*.stl, ladestation.step und kontaktfeld.step      (braucht cadquery)

Millimeter. Achsen wie im Vertrag (contracts/hardware/charging-station.md): x von der Wand in den Raum, y nach links von der Wand aus,
z nach oben, Ursprung am Boden in der Kontaktebene. Der angedockte Roboter steht mit seiner Rückseite bei x = 0.
"""
import math
import os
import sys

import cadquery as cq

HIER = os.path.dirname(os.path.abspath(__file__))

# Lage der Kontakte, gemeinsam für beide Seiten
MITTE_Y, UNTEN_Z, OBEN_Z, STIFT_Y = 75.0, 70.0, 105.0, 8.0          # Mitte eines Felds, untere und obere Reihe, Stifte links und rechts davon
MITTE_Z = (UNTEN_Z + OBEN_Z) / 2
# Station
BREITE, VORN, HINTEN, KASTEN_H, HOCH, WAND = 400.0, -12.0, -97.0, 130.0, 220.0, 3.0
KERBE_Y, KERBE_X = 100.0, -100.0                                    # dort beginnen die Schrägen, dort treffen sie sich
# Schlitten mit den Federkontakten (PTR 1060/G in Hülse H1060/G-L: Spitze steht 10,7 mm vor, davon 5,5 mm Federweg)
SPITZE, VORSTAND, HUB = 16.0, 10.7, 23.0
S_B, S_H, KRAGEN, SPIEL = 58.0, 51.0, 3.0, 0.4
S_VORN = SPITZE - VORSTAND                                          # Vorderseite des Schlittens in Ruhe
F_HINTEN = -59.0                                                    # Rückseite der Führung
FEDER_Y = 22.0
# Kontaktfeld am Roboter
STREIFEN = (116.0, 18.0, 2.0)
FENSTER, SCHALE = (121.0, 58.0), 5.8                                # Ausschnitt in der Schale, ihre Dicke (im CAD 5,5 bis 6)


def quader(x0, x1, y0, y1, z0, z1):
    return cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def stab(x0, x1, y, z, d):
    """Zylinder entlang x."""
    return cq.Workplane('YZ').circle(d / 2).extrude(x1 - x0).translate((x0, y, z))


def prisma(punkte, z0, z1):
    return cq.Workplane('XY').polyline(punkte).close().extrude(z1 - z0).translate((0, 0, z0))


def schraege(y):
    """x der schrägen Fläche bei y."""
    return KERBE_X + (VORN - KERBE_X) * y / KERBE_Y


def gehaeuse(licht):
    """Linke Hälfte (y > 0), hinten offen. Liegt beim Drucken auf der Vorderseite. licht: mit dem Loch für die Leuchtdiode."""
    b, w = BREITE / 2, WAND
    y_wand = (HINTEN - KERBE_X) / (VORN - KERBE_X) * KERBE_Y        # dort läuft die Schräge in die Rückwand
    oben = [(HINTEN, y_wand), (VORN, KERBE_Y), (VORN, b), (HINTEN, b)]
    quer = w / 0.751                                                # Wanddicke der Schräge entlang y gemessen (Winkel 48,7 Grad)
    innen = [(HINTEN, y_wand + quer), (VORN - w, KERBE_Y + quer - w * KERBE_Y / (VORN - KERBE_X)), (VORN - w, b - w), (HINTEN, b - w)]
    t = quader(HINTEN, VORN, 0, b, 0, KASTEN_H).union(prisma(oben, KASTEN_H, HOCH))
    t = t.cut(quader(HINTEN, VORN - w, 0, b - w, w, KASTEN_H - w)).cut(prisma(innen, KASTEN_H - w, HOCH - w))
    # Fenster für den Schlitten und vier Dome für seine Führung
    t = t.cut(quader(VORN - w, VORN, MITTE_Y - S_B / 2 - SPIEL, MITTE_Y + S_B / 2 + SPIEL, MITTE_Z - S_H / 2 - SPIEL, MITTE_Z + S_H / 2 + SPIEL))
    for y in (-30, 30):
        for z in (-35, 35):
            t = t.union(stab(VORN - w - 6, VORN - w, MITTE_Y + y, MITTE_Z + z, 9).intersect(quader(-50, 0, 0, b, w, KASTEN_H - 1)))
            t = t.cut(stab(VORN - w - 6, VORN - w, MITTE_Y + y, MITTE_Z + z, 4.0))                  # Einpressmutter M3 x 5
    # Vier Dome für die Rückwand, zwei Laschen zur anderen Hälfte
    for y, z in ((b - 8, 8), (b - 8, HOCH - 8), (66, HOCH - 8), (30, 8)):
        vorn = min(VORN - w, schraege(y) - w / 0.66) if z > KASTEN_H else VORN - w
        t = t.union(stab(HINTEN, vorn, y, z, 10).intersect(quader(-200, 0, 0, b - 1, 1, HOCH - 1))).cut(stab(HINTEN, HINTEN + 7, y, z, 4.0))
    for z0, z1 in ((w, 16), (KASTEN_H - 16, KASTEN_H - w)):
        t = t.union(quader(-45, VORN - w, 0, 5, z0, z1)).cut(cq.Workplane('XZ').circle(1.7).extrude(-5).translate((-35, 0, (z0 + z1) / 2)))
    # Luft für die Netzteile, unten und oben; Kabel hinten unten
    for i in range(7):
        y = 118 + 10.5 * i
        t = t.cut(quader(-85, -35, y, y + 3, 0, w)).cut(quader(-85, -45, y, y + 3, HOCH - w, HOCH))
    t = t.cut(quader(HINTEN, HINTEN + 11, b - 32, b - 20, 0, w))
    return t.cut(cq.Workplane('XY').circle(2.6).extrude(w).translate((-28, 150, HOCH - w))) if licht else t


def rueckwand():
    """Eine Platte 5 mm, gesägt oder in zwei Hälften gedruckt. Trägt Netzteile, Platine und hält die Station an der Wand."""
    t = quader(HINTEN - 5, HINTEN, -BREITE / 2, BREITE / 2, 0, HOCH)
    for s in (-1, 1):
        for y, z in ((192, 8), (192, HOCH - 8), (66, HOCH - 8), (30, 8)):
            t = t.cut(stab(HINTEN - 5, HINTEN, s * y, z, 3.4))
        for y in (118, 190):                                        # Schlitze für Kabelbinder um die Netzteile
            for z in (45, 160):
                t = t.cut(quader(HINTEN - 5, HINTEN, s * y - 2, s * y + 2, z, z + 8))
        for z in (30, 190):                                         # an die Wand
            t = t.cut(stab(HINTEN - 5, HINTEN, s * 100, z, 5))
        for z in (19, 111):                                         # Platine 150 x 100 auf Abstandsbolzen M3 x 5
            t = t.cut(stab(HINTEN - 5, HINTEN, s * 71, z, 3.4))
    return t


def schlitten(erkennung):
    """Trägt vier Federkontakte und gleitet 23 mm nach hinten. erkennung: die obere Reihe steht 2 mm zurück (R)."""
    mitte = lambda x0, x1, b, h: quader(x0, x1, MITTE_Y - b / 2, MITTE_Y + b / 2, MITTE_Z - h / 2, MITTE_Z + h / 2)
    t = mitte(-30, S_VORN, S_B, S_H).edges('>X').chamfer(1.5).union(mitte(-30, VORN - WAND, S_B + 2 * KRAGEN, S_H + 2 * KRAGEN))
    t = t.cut(mitte(-30, -10, S_B - 2 * KRAGEN, S_H - 2 * KRAGEN))
    for y in (-STIFT_Y, STIFT_Y):
        for z in (UNTEN_Z, OBEN_Z):
            t = t.cut(stab(-10, S_VORN, MITTE_Y + y, z, 3.05))
            if erkennung and z == OBEN_Z:
                t = t.cut(stab(S_VORN - 2, S_VORN, MITTE_Y + y, z, 5))
    for y in (-FEDER_Y, FEDER_Y):
        t = t.cut(stab(-10, -5, MITTE_Y + y, MITTE_Z, 11.5))
    return t


def fuehrung():
    """Schacht hinter dem Fenster, hält die Federn. Vier Schrauben M3 x 8 in die Dome."""
    b, h, w = S_B + 2 * KRAGEN + 2 * SPIEL, S_H + 2 * KRAGEN + 2 * SPIEL, 3.0
    mitte = lambda x0, x1, b, h: quader(x0, x1, MITTE_Y - b / 2, MITTE_Y + b / 2, MITTE_Z - h / 2, MITTE_Z + h / 2)
    vorn = VORN - WAND - 6                                          # auf den Domen
    t = mitte(F_HINTEN, VORN - WAND, b + 2 * w, h + 2 * w)
    for y in (-30, 30):
        for z in (-35, 35):
            t = t.union(quader(vorn - 4, vorn, MITTE_Y + y - 5, MITTE_Y + y + 5, *sorted((MITTE_Z + z * 1.11, MITTE_Z + z * 0.8))))
            t = t.cut(stab(vorn - 4, vorn, MITTE_Y + y, MITTE_Z + z, 3.4)).cut(stab(vorn, VORN - WAND, MITTE_Y + y, MITTE_Z + z, 9.6))
    t = t.cut(mitte(F_HINTEN + w, VORN - WAND, b, h))
    for y in (-FEDER_Y, FEDER_Y):
        t = t.union(stab(F_HINTEN + 1, F_HINTEN + w + 12, MITTE_Y + y, MITTE_Z, 5.0))
    return t.cut(mitte(F_HINTEN, F_HINTEN + w, 26, 34))             # Leitungen


def feld():
    """Kontaktfeld am Roboter, von außen in den Ausschnitt gesteckt. In Achsen der Station, angedockt. Zwei gleiche Stück."""
    b, h = FENSTER
    mitte = lambda x0, x1, b, h: quader(x0, x1, MITTE_Y - b / 2, MITTE_Y + b / 2, MITTE_Z - h / 2, MITTE_Z + h / 2)
    t = mitte(-1, 0, b + 7, h + 7).edges('<X').edges('|Y or |Z').chamfer(0.5).union(mitte(0, 7.5, b - 0.6, h - 0.6))
    for z in (UNTEN_Z, OBEN_Z):
        l, s, d = STREIFEN
        t = t.cut(quader(-1, -1 + d, MITTE_Y - l / 2 - 0.2, MITTE_Y + l / 2 + 0.2, z - s / 2 - 0.2, z + s / 2 + 0.2))
        for y in (-54, 54):
            t = t.cut(stab(-1, 7.5, MITTE_Y + y, z, 3.3))
    for y in (-30, 30):
        t = t.cut(stab(1.5, 7.5, MITTE_Y + y, MITTE_Z, 4.0))        # Einpressmutter M3 x 5 von hinten
    return t


def haube():
    """Klemmt das Feld von innen gegen die Schale und deckt die Anschlüsse ab. Zwei Schrauben M3 x 20."""
    b, h = FENSTER
    mitte = lambda x0, x1, b, h: quader(x0, x1, MITTE_Y - b / 2, MITTE_Y + b / 2, MITTE_Z - h / 2, MITTE_Z + h / 2)
    t = mitte(SCHALE, SCHALE + 18, b + 7, h + 7).cut(mitte(SCHALE, SCHALE + 15.5, b + 1, h + 1))
    for y in (-30, 30):
        t = t.union(stab(8.2, SCHALE + 17, MITTE_Y + y, MITTE_Z, 8)).cut(stab(7, SCHALE + 18, MITTE_Y + y, MITTE_Z, 3.4))
    t = t.cut(quader(SCHALE - 1, SCHALE + 8.5, MITTE_Y - 70, MITTE_Y + 70, 50, 63))          # unten wird die Schale dicker, dort liegt sie nicht an
    return t.cut(quader(SCHALE + 6, SCHALE + 15.5, MITTE_Y - 20, MITTE_Y + 20, MITTE_Z + h / 2, MITTE_Z + h / 2 + 5))          # Leitungen nach oben


def schale():
    """Rückwand des Roboters mit Ausschnitt, innen nach dem CAD des Roboters: 5,8 mm dick, unter 62 mm Höhe zunehmend dicker."""
    t = cq.Workplane('XZ').polyline([(0, 42), (0, 144), (SCHALE, 144), (SCHALE, 62), (15.3, 52), (17, 50), (17, 42)]).close().extrude(-128).translate((0, 13, 0))
    return t.cut(quader(-1, 20, MITTE_Y - FENSTER[0] / 2, MITTE_Y + FENSTER[0] / 2, MITTE_Z - FENSTER[1] / 2, MITTE_Z + FENSTER[1] / 2))


def streifen():
    l, s, d = STREIFEN
    t = quader(-1, -1 + d, MITTE_Y - l / 2, MITTE_Y + l / 2, UNTEN_Z - s / 2, UNTEN_Z + s / 2)
    for y in (-54, 54):
        t = t.cut(stab(-1, 1, MITTE_Y + y, UNTEN_Z, 3.2)).cut(cq.Workplane('YZ').circle(3.1).workplane(offset=1.5).circle(1.6).loft().translate((-1, MITTE_Y + y, UNTEN_Z)))
    return t


def kontakt(y, z, zurueck=0.0, gedrueckt=0.0):
    """Federkontakt in seiner Hülse, entspannt oder um so viel eingedrückt."""
    v, k = S_VORN - zurueck, VORSTAND - gedrueckt
    return stab(v - 27, v, y, z, 3.0).union(stab(v, v + 2, y, z, 3.2)).union(stab(v + 2, v + k - 3, y, z, 1.8)).union(stab(v + k - 3, v + k, y, z, 3.0))


def spiegel(t):
    return t.mirror('XZ')


def bauen():
    """Alle Teile an ihrem Platz: Name -> (Körper, Farbe)."""
    hell, grau, dunkel, gold = (0.93, 0.93, 0.90), (0.60, 0.63, 0.66), (0.25, 0.27, 0.30), (0.85, 0.68, 0.25)
    links, rechts = gehaeuse(True), spiegel(gehaeuse(False))
    a = {'gehaeuse_links': (links, hell), 'gehaeuse_rechts': (rechts, hell), 'rueckwand': (rueckwand(), grau),
         'schlitten_r_s': (schlitten(True), dunkel), 'schlitten_b_m': (spiegel(schlitten(False)), dunkel),
         'fuehrung_links': (fuehrung(), grau), 'fuehrung_rechts': (spiegel(fuehrung()), grau)}
    for s in (-1, 1):
        for i, y in enumerate((-STIFT_Y, STIFT_Y)):
            for z in (UNTEN_Z, OBEN_Z):
                a[f'kontakt_{"rl"[s > 0]}{i}{"uo"[z == OBEN_Z]}'] = (kontakt(s * MITTE_Y + y, z, 2.0 if s > 0 and z == OBEN_Z else 0.0), gold)
    # Gekaufte Teile als Klötze: Netzteil Mean Well OWA-200E (195 x 68 x 39,5), Platz für das Ladegerät, Platine
    a['netzteil_24V'] = (quader(HINTEN, HINTEN + 39.5, -185, -117, 6, 201), dunkel)
    a['platz_ladegeraet'] = (quader(HINTEN, HINTEN + 75, 112, 186, 14, 204), dunkel)
    a['platine'] = (quader(HINTEN + 5, HINTEN + 6.6, -75, 75, 15, 115), (0.1, 0.45, 0.25))
    r = {'feld_links': (feld(), dunkel), 'feld_rechts': (spiegel(feld()), dunkel), 'haube_links': (haube(), grau), 'haube_rechts': (spiegel(haube()), grau)}
    for s, n in ((1, 'links'), (-1, 'rechts')):
        for dz, h in ((0, 'unten'), (OBEN_Z - UNTEN_Z, 'oben')):
            t = streifen().translate((0, 0, dz))
            r[f'streifen_{n}_{h}'] = (t if s > 0 else spiegel(t), gold)
    return a, r


def kraefte(n_mm=0.115, lang=77.5):
    """Kraft aller acht Kontakte zusammen, je nachdem, wie weit sie gedrückt sind. Kontakt: 0,8 N entspannt, 3,0 N nach 4,4 mm (PTR)."""
    platz = -5 - (F_HINTEN + 3)                                     # Länge der Feder in Ruhe
    def schlitten_weg(druck, zurueck):
        for i in range(0, 2301):                                    # bis die Federn so stark drücken wie die Kontakte
            s = i / 100
            stifte = sum(2 * (0.8 + 0.5 * min(5.5, max(0, druck - z - s))) if druck - z - s > 0 else 0 for z in (0, zurueck))
            if 2 * n_mm * (lang - platz + s) >= stifte:
                return s, stifte
        return 23.0, stifte
    for druck in (3, 6, 11, 16, 21, 26, 28):
        b, r = schlitten_weg(druck, 0), schlitten_weg(druck, 2)
        print(f'{druck:2d} mm gedrückt: {b[1] + r[1]:4.1f} N, die Schlitten sind {b[0]:4.1f} und {r[0]:4.1f} mm zurückgewichen')


def volumen(a, b):
    return a.intersect(b).val().Volume() if a.intersect(b).vals() else 0.0


def pruefen(a, r):
    """Nichts steckt ineinander, in Ruhe und ganz eingedrückt, und der Roboter berührt nur die Kontakte."""
    fehler, koerper = [], {n: k for n, (k, _) in a.items()}
    kaesten = {n: k.val().BoundingBox() for n, k in koerper.items()}

    def nah(p, q):
        return all(getattr(p, c + 'min') < getattr(q, c + 'max') - 1e-6 and getattr(q, c + 'min') < getattr(p, c + 'max') - 1e-6 for c in 'xyz')
    namen = list(koerper)
    for i, n in enumerate(namen):
        for m in namen[i + 1:]:
            if nah(kaesten[n], kaesten[m]) and not (('kontakt' in n) ^ ('kontakt' in m) and ('schlitten' in n or 'schlitten' in m)):
                v = volumen(koerper[n], koerper[m])
                if v > 0.5:
                    fehler.append(f'{n} und {m} überschneiden sich um {v:.0f} mm3')
    for n in ('schlitten_r_s', 'schlitten_b_m'):                    # ganz eingedrückt
        t = koerper[n].translate((-HUB, 0, 0))
        fehler += [f'{n} stößt eingedrückt an {m}' for m in ('fuehrung_links', 'fuehrung_rechts', 'gehaeuse_links', 'gehaeuse_rechts', 'platine') if volumen(t, koerper[m]) > 0.5]
    hoch = quader(HINTEN + 6.6, HINTEN + 6.6 + 28, -75, 75, 15, 115)        # Bauteile auf der Platine, höchstens 28 mm hoch
    fehler += [f'Bauteile der Platine stoßen an {n}' for n, k in koerper.items() if n != 'platine' and nah(hoch.val().BoundingBox(), kaesten[n]) and volumen(hoch, k) > 0.5]
    # Die Platine sitzt um 180 Grad gedreht, ihre Kante y = 0 unten. So hat der Stecker X2 (8, 15) mit Gegenstück und Kabelbogen Platz; oben säße er hinter der Führung
    stecker = quader(HINTEN + 6.6, HINTEN + 6.6 + 45, 75 - 8 - 9, 75 - 8 + 9, 15 + 15 - 9, 15 + 15 + 9)
    fehler += [f'Stecker X2 stößt an {n}' for n, k in koerper.items() if n != 'platine' and nah(stecker.val().BoundingBox(), kaesten[n]) and volumen(stecker, k) > 0.5]
    # Der Roboter: Rückseite eben bis |y| = 150, dann Rundung 100 mm. So weit es geht herangefahren, müssen alle acht Kontakte gedrückt sein
    bogen = [(100 - 100 * math.cos(math.radians(g)), 150 + 100 * math.sin(math.radians(g))) for g in range(0, 91, 10)]
    roboter = prisma([(x, -y) for x, y in reversed(bogen)] + bogen, 42, 240)
    fest = [n for n in namen if n.startswith(('gehaeuse', 'rueckwand', 'fuehrung'))]
    for dy, grad in ((0, 0), (40, 0), (40, 5), (-40, 5), (40, -5), (0, 5)):
        lage = lambda dx: roboter.rotate((200, 0, 0), (200, 0, 1), grad).translate((dx, dy, 0))
        dx = next(dx for dx in range(-13, 30) if not any(nah(lage(dx).val().BoundingBox(), kaesten[n]) and volumen(lage(dx), koerper[n]) > 0.5 for n in fest))
        w = math.radians(grad)
        weg = []
        for y in (MITTE_Y - STIFT_Y, MITTE_Y + STIFT_Y, -MITTE_Y - STIFT_Y, -MITTE_Y + STIFT_Y):        # wo die Rückseite bei diesem y steht
            weg.append(SPITZE - (dx + 200 - 200 * math.cos(w) - ((y - dy + 200 * math.sin(w)) / math.cos(w)) * math.sin(w)))
        print(f'Roboter {dy:+3d} mm seitlich, {grad:+d} Grad: Anschlag {-dx:3d} mm hinter der Kontaktebene, Kontakte dort {min(weg):.0f} bis {max(weg):.0f} mm gedrückt')
        fehler += [f'Kontakte bei {dy} mm, {grad} Grad nur {min(weg):.1f} mm gedrückt'] if min(weg) < 2 + 2 else []
        fehler += [f'Schlitten bei {dy} mm, {grad} Grad am Anschlag'] if max(weg) > HUB + 5.5 else []
    rk = {n: k for n, (k, _) in r.items()}
    fehler += [f'{n} steckt in der Schale' for n in ('feld_links', 'haube_links') if volumen(rk[n], schale()) > 0.5]
    for n, k in rk.items():
        if n.startswith('haube'):
            fehler += [f'{n} überschneidet {m}' for m, l in rk.items() if m != n and volumen(k, l) > 0.5]
    teile = {n: k for n, k in list(koerper.items()) + list(rk.items()) if n.startswith(('gehaeuse', 'schlitten', 'fuehrung', 'feld', 'haube', 'rueckwand'))}
    fehler += [f'{n} besteht aus {len(k.solids().vals())} Stücken' for n, k in teile.items() if len(k.solids().vals()) != 1]
    fehler += [f'{n} ist kein gültiger Körper' for n, k in teile.items() if not k.val().isValid()]
    return fehler


if __name__ == '__main__':
    station, am_roboter = bauen()
    fehler = pruefen(station, am_roboter)
    print('\n'.join(fehler) or 'Nichts stößt aneinander, jedes Druckteil ist ein Stück')
    kraefte()
    os.makedirs(os.path.join(HIER, 'druck'), exist_ok=True)
    for name, (t, _) in {**station, **am_roboter}.items():
        if name.startswith(('gehaeuse', 'schlitten', 'fuehrung_links', 'feld_links', 'haube_links')):
            k = t.val().BoundingBox()
            print(f'{name:16s} {k.xlen:5.0f} x {k.ylen:5.0f} x {k.zlen:5.0f} mm, {t.val().Volume() / 1000:5.0f} cm3')
            # liegt zum Drucken auf der Fläche, die am besten haftet
            g = t.rotate((0, 0, 0), (0, 1, 0), 90 if name.startswith(('gehaeuse', 'schlitten', 'haube')) else -90)
            k = g.val().BoundingBox()
            datei = name if 'gehaeuse' in name else name.replace('_links', '')
            cq.exporters.export(g.translate((-k.xmin, -k.ymin, -k.zmin)), os.path.join(HIER, 'druck', datei + '.stl'), tolerance=0.05, angularTolerance=0.2)
    for datei, gruppe in (('ladestation.step', station), ('kontaktfeld.step', am_roboter)):
        bau = cq.Assembly(name=datei[:-5])
        for name, (t, farbe) in gruppe.items():
            bau.add(t, name=name, color=cq.Color(*farbe))
        bau.export(os.path.join(HIER, datei))
    sys.exit(bool(fehler))
