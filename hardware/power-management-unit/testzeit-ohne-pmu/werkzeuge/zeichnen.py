#!/usr/bin/env python3
"""Zeichnet die Bilder der Verdrahtung für die Testzeit und schreibt Klemmenplan und Messliste in ../README.md.

Aufruf:  python3 zeichnen.py            (schreibt ../bilder/*.svg und die beiden Tabellen)
         python3 zeichnen.py --pruefen  (schreibt nichts; Rückgabewert 1, wenn Bilder oder Tabellen nicht zur Schaltung passen)

Die Schaltung steht nur einmal, in schaltung_pruefen.py. Jedes gezeichnete Teil meldet, zwischen welchen Punkten es liegt.
Am Ende müssen alle Teile genau einmal und genau dort gezeichnet sein, wo die Rechnung sie annimmt.
"""
import math
import pathlib
import sys

from schaltung_pruefen import AUTOMAT, HANDKABEL, TEILE, messliste

HIER = pathlib.Path(__file__).resolve().parent.parent
ROT, ORANGE, GRUEN, BLAU, GRAU, TEXT, HELL = '#b3261e', '#b45309', '#2e7d32', '#1565c0', '#4a5560', '#1d252c', '#c5ccd3'
FARBE = {'S0': ROT, 'S3': ORANGE, 'S4': '#111111', 'S1': GRUEN, 'S2': GRUEN}
SCHUTZ = {'V1': ('M+', 'MINUS'), 'V2': ('D+', 'MINUS'), 'V3': ('9', '0a'), 'V4': ('16', '0b')}      # Schutzdioden, in der Rechnung nicht enthalten
UNTEN = {
    'F2': ('6 A',), 'F5': ('6 A',), 'F8': ('6 A',), 'S0.1': ('Not-Halt', 'am Kasten'), 'S0.2': ('Not-Halt', 'am Kasten'), 'S0.3': ('Not-Halt', 'am Kasten'),
    'S3.1': ('Not-Halt', 'in der Hand'), 'S3.2': ('Not-Halt', 'in der Hand'), 'S3.3': ('Not-Halt', 'in der Hand'), 'S4.1': ('„Räder aus“', 'in der Hand'),
    'S1.1': ('„Motoren', 'ein“'), 'S1.3': ('zweiter', 'Kontakt'), 'S1.2': ('„Motoren', 'ein“'), 'S2.1': ('„Räder', 'ein“'), 'S2.3': ('zweiter', 'Kontakt'), 'S2.2': ('„Räder', 'ein“'),
    'R1': ('4,7 Ω 50 W',), 'R2': ('4,7 Ω 50 W',), 'KA1': ('hält sich', 'selbst'), 'KA2': ('hält sich', 'selbst'), 'BR': ('Brücke, Platz', 'für später'),
    'R5': ('1 kΩ 3 W',), 'R6': ('1 kΩ 3 W',), 'R7': ('220 Ω 25 W',), 'R8': ('220 Ω 25 W',), 'KA1.2': ('zu, wenn KA1', 'abgefallen ist'), 'KA2.2': ('zu, wenn KA2', 'abgefallen ist'), 'H1': ('Arme', 'haben Strom'), 'H2': ('Räder und Lift', 'haben Strom'),
    'F1': ('10 A',), 'F3': ('25 A',), 'F4': ('25 A',), 'F6': ('10 A',), 'F7': ('10 A',),
}


class Blatt:
    """Ein Bild. Merkt sich jedes gezeichnete Teil mit seinen beiden Punkten."""

    def __init__(self, breite, hoehe, titel):
        self.b, self.h, self.s, self.teile = breite, hoehe, [], {}
        self.text(30, 42, titel, 26, 700)

    def text(self, x, y, t, gr=18, dick=400, anker='start', farbe=TEXT):
        t = t.replace('&', '&amp;').replace('<', '&lt;')
        self.s.append(f'<text x="{x:g}" y="{y:g}" font-size="{gr}" font-weight="{dick}" text-anchor="{anker}" fill="{farbe}">{t}</text>')

    def linie(self, *p, dick=2.5, farbe=GRAU, strich=None, spitze=None):
        punkte = ' '.join(f'{x:g},{y:g}' for x, y in p)
        extra = (f' stroke-dasharray="{strich}"' if strich else '') + (f' marker-end="url(#{spitze})"' if spitze else '')
        self.s.append(f'<polyline points="{punkte}" fill="none" stroke="{farbe}" stroke-width="{dick}" stroke-linejoin="round"{extra}/>')

    def kasten(self, x, y, b, h, zeilen=(), fuell='#ffffff', rand=GRAU, dick=2, gr=18, strich=None, rund=8, farbe=TEXT):
        extra = f' stroke-dasharray="{strich}"' if strich else ''
        self.s.append(f'<rect x="{x:g}" y="{y:g}" width="{b:g}" height="{h:g}" rx="{rund}" fill="{fuell}" stroke="{rand}" stroke-width="{dick}"{extra}/>')
        zeilen = [zeilen] if isinstance(zeilen, str) else list(zeilen)
        start = y + h / 2 - (len(zeilen) - 1) * gr * 0.62 + gr * 0.35
        for i, z in enumerate(zeilen):
            self.text(x + b / 2, start + i * gr * 1.24, z.lstrip('*'), gr, 700 if z.startswith('*') else 400, 'middle', farbe)

    def punkt(self, x, y, r=5, farbe=GRAU):
        self.s.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{farbe}"/>')

    def klemme(self, x, y, name):
        """Nummerierte Klemme. C1 bis C3 sind kurze Brücken in den Tastern und bekommen nur einen Punkt."""
        if name.startswith('C'):
            self.punkt(x, y, 4)
        elif name[0].isdigit():
            self.s.append(f'<circle cx="{x:g}" cy="{y:g}" r="15" fill="#ffffff" stroke="{TEXT}" stroke-width="2"/>')
            self.text(x, y + 6, name, 17 if name.isdigit() else 15, 700, 'middle')
        else:
            b = 92 if name == 'MINUS' else 50
            self.s.append(f'<rect x="{x - b / 2:g}" y="{y - 16:g}" width="{b}" height="32" rx="5" fill="{"#dfe5ea" if name == "MINUS" else "#ffe9b8"}" stroke="{TEXT}" stroke-width="2"/>')
            self.text(x, y + 6, name, 17, 700, 'middle')

    def teil(self, name, a, b, x1, x2, y, mitte=None, oben=True, senkrecht=False):
        """Zeichnet ein Teil zwischen (x1, y) und (x2, y). senkrecht: dreht es um den Punkt (x1, y) nach unten."""
        ziel = SCHUTZ if name in SCHUTZ else TEILE
        assert name not in self.teile, f'{name} doppelt gezeichnet'
        assert ziel[name][:2] == (a, b), f'{name}: gezeichnet {a}-{b}, gerechnet {ziel[name][:2]}'
        self.teile[name] = (a, b)
        gr, m = name.split('.')[0], mitte or (x1 + x2) / 2
        f, l, r = FARBE.get(gr, TEXT), m - 17, m + 17
        if senkrecht:
            self.s.append(f'<g transform="rotate(90 {x1:g} {y:g})">')
        if 'Spule' in name:
            l, r = m - 34, m + 34
        elif gr[0] == 'R':
            l, r = m - 23, m + 23
        self.linie((x1, y), (l, y))
        self.linie((r, y), (x2, y))
        if gr in ('S0', 'S3', 'S4') or TEILE.get(name, ' ')[-1] == 'o':      # Öffner
            f = BLAU if gr[0] == 'K' else f
            self.linie((r, y), (r, y - 15), dick=3, farbe=f)
            self.linie((l, y), (r + 5, y - 13), dick=3.5, farbe=f)
        elif gr in ('S1', 'S2'):                                         # Schließer
            self.linie((l, y), (r - 2, y - 17), dick=3.5, farbe=f)
        elif 'Spule' in name:
            self.s.append(f'<rect x="{l:g}" y="{y - 16:g}" width="68" height="32" fill="#e3f0fb" stroke="{BLAU}" stroke-width="2.5"/>')
            self.text(m, y + 6, gr, 17, 700, 'middle', BLAU)
            oben = False
        elif gr[0] == 'K':                                               # Kontakt von Schütz oder Relais
            self.linie((l, y), (r - 2, y - 17), dick=4.5, farbe=BLAU)
            f = BLAU
        elif gr[0] == 'F':                                               # Automat
            self.linie((l, y), (r - 2, y - 15), dick=3.5, farbe=TEXT)
            self.linie((r - 5, y - 5), (r + 5, y + 5), farbe=TEXT)
            self.linie((r - 5, y + 5), (r + 5, y - 5), farbe=TEXT)
        elif gr[0] == 'R':
            self.s.append(f'<rect x="{l:g}" y="{y - 9:g}" width="46" height="18" fill="#ffffff" stroke="{TEXT}" stroke-width="2.5"/>')
        elif gr[0] == 'D':
            self.linie((l, y), (r, y))
            self.s.append(f'<path d="M{m - 12:g},{y - 11:g} L{m + 10:g},{y:g} L{m - 12:g},{y + 11:g} Z" fill="{TEXT}"/>')
            self.linie((m + 11, y - 11), (m + 11, y + 11), dick=3.5, farbe=TEXT)
        elif gr[0] == 'V':                                               # Schutzdiode; V1 und V2 mit Ring an Plus
            self.linie((l, y), (r, y))
            self.s.append(f'<path d="M{m + 13:g},{y - 11:g} L{m - 8:g},{y:g} L{m + 13:g},{y + 11:g} Z" fill="#7b3fa0"/>')
            if name in ('V3', 'V4'):                                     # beidseitig wirkend
                self.s.append(f'<path d="M{m - 30:g},{y - 11:g} L{m - 9:g},{y:g} L{m - 30:g},{y + 11:g} Z" fill="#7b3fa0"/>')
            self.linie((m - 13, y - 14), (m - 9, y - 11), (m - 9, y + 11), (m - 5, y + 14), dick=3.5, farbe='#7b3fa0')
            f = '#7b3fa0'
        elif gr[0] == 'H':
            self.linie((l, y), (r, y))
            self.s.append(f'<circle cx="{m:g}" cy="{y:g}" r="15" fill="#fff3c4" stroke="{TEXT}" stroke-width="2.5"/>')
            self.linie((m - 10, y - 10), (m + 10, y + 10), farbe=TEXT)
            self.linie((m - 10, y + 10), (m + 10, y - 10), farbe=TEXT)
        else:                                                            # Brücke und Draht W0
            self.linie((l, y), (r, y), dick=5, farbe='#7b3fa0')
        if senkrecht:
            self.s.append('</g>')
        elif oben and name[0] != 'W':
            self.text(m, y - 24, name, 17, 700, 'middle', f)
            for i, z in enumerate(UNTEN.get(name, ())):
                self.text(m, y + 27 + i * 17, z, 14, 400, 'middle')

    def reihe(self, y, folge, x, mitten=None, ohne=()):
        """folge: Punkt, Teil, Punkt, Teil, Punkt …; x je Punkt."""
        punkte = list(zip(folge[::2], x))
        for i, name in enumerate(folge[1::2]):
            (a, xa), (b, xb) = punkte[i], punkte[i + 1]
            self.teil(name, a, b, xa, xb, y, (mitten or {}).get(name))
        for p, px in punkte:
            if p not in ohne:
                self.klemme(px, y, p)

    def svg(self):
        spitzen = ''.join(f'<marker id="{k}" markerWidth="13" markerHeight="13" refX="7" refY="4" orient="auto" markerUnits="userSpaceOnUse" viewBox="0 0 9 8">'
                          f'<path d="M0,0 L9,4 L0,8 Z" fill="{f}"/></marker>' for k, f in (('p', GRAU), ('r', ROT), ('s', '#111111')))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.b} {self.h}" font-family="Helvetica,Arial,sans-serif"><defs>{spitzen}</defs>'
                f'<rect width="{self.b}" height="{self.h}" fill="#ffffff"/>\n' + '\n'.join(self.s) + '</svg>\n')


def uebersicht():
    s = Blatt(1240, 610, 'So schaltet die Verdrahtung')
    y = 300
    for x, b, z, f in ((30, 120, ('Akku',), '#ffffff'), (200, 150, ('Haupt-', 'schalter'), '#ffffff'), (470, 170, ('*Schütz 1', 'Motoren'), '#e3f0fb'),
                       (770, 170, ('*Schütz 2', 'Räder und Lift'), '#e3f0fb'), (1040, 170, ('Räder', 'Lift'), '#eef2f5')):
        s.kasten(x, y - 40, b, 80, z, f, BLAU if z[0][0] == '*' else GRAU, 3 if z[0][0] == '*' else 2, 20)
    for x1, x2 in ((150, 196), (350, 466), (640, 766), (940, 1036)):
        s.linie((x1, y), (x2, y), dick=4, spitze='p')
    for x, z in ((408, ('*Rechner, L2', 'immer an')), (703, ('*Arme',))):
        s.punkt(x, y, 6)
        s.linie((x, y), (x, 436), dick=4, spitze='p')
        s.kasten(x - 85, 440, 170, 70, z, '#eef2f5', gr=20)
    s.kasten(440, 90, 290, 76, ('*Not-Halt', 'am Kasten und in der Hand'), '#fbe4e2', ROT, 3, 19, farbe='#8c1d18')
    s.linie((555, 166), (555, 256), dick=4, farbe=ROT, spitze='r')
    s.linie((730, 128), (825, 128), (825, 256), dick=4, farbe=ROT, spitze='r')
    s.kasten(880, 90, 220, 76, ('*„Räder aus“', 'in der Hand'), '#e6e6e6', '#111111', 3, 19)
    s.linie((900, 166), (900, 256), dick=4, farbe='#111111', spitze='s')
    s.text(30, 560, 'Beide Schütze sind offen, solange niemand „Motoren ein“ und danach „Räder ein“ drückt.', 20)
    s.text(30, 590, 'Nach einem Not-Halt bleibt alles aus, auch wenn der Taster wieder gelöst ist.', 20)
    return s


def leistung():
    s = Blatt(1500, 1030, 'Leistung')
    sp, mi = 330, 620                                                    # Stammleitung, Minusschiene
    s.kasten(285, 78, 430, 930, (), '#f7f9fb', GRAU, 2, strich='10 6')
    s.text(300, 994, 'Kasten', 18, 700)
    s.text(470, 994, 'dicke Linien: 6 mm²', 15)
    s.kasten(180, 120, 76, 96, (), '#f7f9fb', GRAU, 2, strich='6 4')
    s.text(218, 236, 'eigenes Gehäuse', 14, 400, 'middle')
    s.text(218, 253, 'direkt am Akku', 14, 400, 'middle')
    s.kasten(30, 120, 124, 96, ('*Akku', '36 V', '33 bis 42 V'), gr=17)
    s.teil('F0', 'AKKU', 'B+', 154, sp, 170, 218, oben=False)
    s.text(218, 140, 'F0', 17, 700, 'middle')
    s.text(218, 203, '40 A', 14, 400, 'middle')
    for p in (((154, 170), (199, 170)), ((237, 170), (sp, 170))):
        s.linie(*p, dick=6)
    # Minus: Akku, Messwiderstand, Schiene
    s.linie((92, 120), (92, 100), (mi, 100), (mi, 965), dick=6, farbe='#1f3a5f')
    s.kasten(370, 82, 150, 36, 'SmartShunt', '#ffffff', '#1f3a5f', gr=16)
    s.text(mi + 14, 118, 'Minus-', 16, 700)
    s.text(mi + 14, 137, 'schiene', 16, 700)
    # Stamm
    s.linie((sp, 170), (sp, 276), dick=6)
    s.linie((sp, 344), (sp, 622), dick=6)
    s.linie((sp, 708), (sp, 955), dick=6)
    for name, a, b, oben, mitte, unten in (('K1', 'B+', 'M+', 270, 310, 350), ('K2', 'M+', 'D+', 625, 665, 705)):
        s.teil(name, a, b, sp, sp + unten - oben, oben, sp + mitte - oben, oben=False, senkrecht=True)
    for y, k, z in ((306, 'K1', 'Schütz „Motoren“'), (661, 'K2', 'Schütz „Räder und Lift“')):
        s.text(366, y, k, 20, 700, 'start', BLAU)
        s.text(398, y, z, 15)

    def ab(name, a, b, y):
        s.teil(name, a, b, sp, 560, y, 430)

    def last(y, zeilen, kabel, fuell='#eef2f5', breite=250):
        """Zweiadriges Kabel vom Kasten zum Verbraucher."""
        s.linie((560, y), (810, y), dick=3.5)
        s.linie((mi, y + 26), (810, y + 26), dick=3.5, farbe='#1f3a5f')
        s.punkt(mi, y + 26, 6, '#1f3a5f')
        s.text(762, y - 9, kabel, 15, 700, 'middle')
        s.kasten(810, y - 20, breite, 66, zeilen, fuell, gr=17)
    ab('F1', 'B+', 'PC', 170)
    last(170, ('*12-V-Wandler', 'Orion 48/12-9'), '2 × 1,5 mm²')
    ab('F3', 'M+', 'ARM_L', 375)
    last(375, ('*linker Arm',), '2 × 4 mm²')
    ab('F4', 'M+', 'ARM_R', 450)
    last(450, ('*rechter Arm',), '2 × 4 mm²')
    ab('F6', 'D+', 'RAEDER', 730)
    last(730, ('*Räder', '2 × ESS23'), '2 × 1,5 mm²')
    ab('F7', 'D+', 'LIFT', 805)
    last(805, ('*Lift-Wandler', 'Orion 48/24-5'), '2 × 1 mm²')
    for y, oben, unten, z in ((170, 'zum Rechner 2 × 4 mm² Silikon', 'zum L2 2 × 0,75 mm² mit RUEF250', ('*Rechner', '*L2')), (805, '2 × 2,5 mm²', '23,5 V einstellen', ('*Liftmotoren',))):
        s.linie((1060, y + 13), (1310, y + 13), dick=3.5, spitze='p')
        s.text(1184, y + 2, oben, 14, 700, 'middle')
        s.text(1184, y + 34, unten, 14, 400, 'middle')
        s.kasten(1316, y - 20, 150, 66, z, '#eef2f5', gr=17)
    # Abgriffe für die Steuerung und Schutzdioden
    for name, a, b, y in (('F2', 'B+', '1', 245), ('F5', 'M+', '5', 600), ('F8', 'D+', '11', 955)):
        ab(name, a, b, y)
        s.klemme(560, y, b)
        s.text(730, y + 6, 'zur Steuerung, 1 mm²', 15)
    for name, a, y in (('V1', 'M+', 525), ('V2', 'D+', 880)):
        s.teil(name, a, 'MINUS', sp, mi, y, 430)
        s.punkt(mi, y, 6, '#1f3a5f')
        s.text(730, y + 6, 'Schutzdiode 5KP43A, Ring an Plus', 15)
    for p, y in (('B+', 170), ('M+', 375), ('D+', 730)):
        s.klemme(sp, y, p)
    s.text(730, 631, 'Dazu direkt am Bolzen M+: R1, R5 und R7, am Bolzen D+: R2, R6 und R8 (Bild „Steuerung“).', 15)
    return s


def steuerung():
    s = Blatt(1500, 1190, 'Steuerung')
    s.text(190, 42, 'Ruhezustand: kein Taster gedrückt, beide Schütze offen. Kreis mit Zahl = Klemme und Drahtnummer.', 17)
    for x, y, h, t in ((38, 66, 424, 'Schütz K1: Strom für die Arme und für Schütz K2'), (245, 505, 424, 'Schütz K2: Strom für Räder und Lift')):
        s.kasten(20, y, 1460, h, (), '#f7f9fb', HELL, 1.5)
        s.text(x, y + 30, t, 20, 700)
    for x, y, b in ((388, 138, 114), (688, 278, 114), (538, 718, 214)):
        s.kasten(x, y, b, 100, (), '#fff6cf', '#d9b84a', 1.5, strich='6 4')
    s.text(1075, 96, 'gelb: im Handtaster am Kabel', 16)
    s.text(1075, 118, 'rosa: Drähte 1, 2, 8 und 9 je im eigenen Schlauch', 16)
    s.text(1075, 140, 'S0.1 und S3.1: selbstüberwachende Kontakte', 16)
    y1, y2, y3, y4, y5, y6, y7 = 190, 330, 440, 625, 770, 880, 1015
    x5, x3, x7, x8, x9, x0 = 220, 520, 670, 820, 1060, 1290
    # Halo für die beiden Drähte mit eigenem Schlauch
    for p in (((145, y1), (442, y1)), ((748, y2), (x9, y2)), ((x9, y2 - 52), (x9, y2 + 52))):
        s.linie(*p, dick=15, farbe='#f8cfcb')
    # senkrechte Verbindungen
    s.linie((x3, y1), (x3, y2))
    s.linie((x7, y3), (x7, y2))
    s.linie((x5, y3), (x5, y5))
    s.linie((x3, y6), (x3, y5))
    s.reihe(y1, ('B+', 'F2', '1', 'S0.1', '2', 'S3.1', '3', 'S1.1', 'C1', 'S1.3', '4', 'R1', 'M+'), (80, x5, 370, x3, 650, 780, 930))
    s.reihe(y2, ('3', 'KA1', '7', 'S3.2', '8', 'S0.2', '9'), (x3, x7, x8, x9), {'S0.2': 920}, ohne=('3',))
    s.reihe(y3, ('M+', 'F5', '5', 'S1.2', '6', 'D1', '7'), (80, x5, 370, x7), {'D1': 450}, ohne=('7',))
    s.reihe(y4, ('5', 'S2.1', 'C2', 'S2.3', '10', 'R2', 'D+'), (x5, 650, 780, 930), {'S2.1': 585}, ohne=('5',))
    s.reihe(y5, ('5', 'KA2', '13', 'S3.3', 'C3', 'S4.1', '14', 'S0.3', '15', 'BR', '16'), (x5, x3, 645, 775, 920, x9), {'KA2': 370}, ohne=('5',))
    s.reihe(y6, ('D+', 'F8', '11', 'S2.2', '12', 'D2', '13'), (80, x5, 370, x3), ohne=('13',))
    s.punkt(x3, y2, 4)
    s.punkt(x5, y4, 5)
    for knoten, null, y, teile in (('9', '0a', y2, ('V3', 'K1.Spule', 'KA1.Spule')), ('16', '0b', y5, ('V4', 'K2.Spule', 'KA2.Spule'))):
        s.linie((x9, y - 52), (x9, y + 52))
        s.linie((x0, y - 52), (x0, y + 52))
        for name, dy in zip(teile, (-52, 0, 52)):
            s.teil(name, knoten, null, x9, x0, y + dy, oben=name[0] == 'V')
        s.text(1200, y - 76, 'P6KE68CA', 14)
        s.klemme(x9, y, knoten)
        s.klemme(x0, y, null)
    s.reihe(y7, ('M+', 'R5', '17', 'H1', '0a'), (80, 260, 430))
    s.reihe(y7, ('D+', 'R6', '18', 'H2', '0b'), (560, 740, 910))
    s.reihe(y7, ('0a', 'W0a', 'MINUS'), (1060, 1190))
    s.reihe(y7, ('0b', 'W0b', 'MINUS'), (1290, 1420))
    s.reihe(y7 + 105, ('M+', 'R7', '19', 'KA1.2', '0a'), (80, 260, 430))
    s.reihe(y7 + 105, ('D+', 'R8', '20', 'KA2.2', '0b'), (560, 740, 910))
    s.text(1010, y7 + 101, 'Entladen: Nach dem Ausschalten sind die Geräte', 16)
    s.text(1010, y7 + 123, 'nach rund zwei Sekunden ohne Spannung.', 16)
    s.text(1240, y7 + 42, '0a und 0b: je ein eigener Draht zur Minusschiene', 14, 400, 'middle')
    return s


def aufbau():
    s = Blatt(1500, 800, 'Kasten, Tür und Handtaster (Vorschlag, ungefähr maßstäblich)')
    ox, oy, k = 40, 110, 2.3                                             # Montageplatte 350 × 250 mm
    s.text(ox, 92, 'Montageplatte im Kasten, etwa 350 × 250 mm', 18, 700)
    s.kasten(ox, oy, 350 * k, 250 * k, (), '#eef2f5', GRAU, 2)

    def t(x, y, b, h, z, fuell='#ffffff', gr=15, rand=GRAU):
        s.kasten(ox + x * k, oy + y * k, b * k, h * k, z, fuell, rand, 1.8, gr, rund=3)
    t(5, 62, 340, 7, (), '#c5ccd3')
    for x, n in zip((10, 28, 50, 68, 86, 108, 126, 144), ('F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8')):
        t(x, 20, 18, 90, ('*' + n, f'{AUTOMAT[n]} A'))
    for x, n in ((170, 'KA1'), (186, 'KA2')):
        t(x, 26, 16, 78, ('*' + n,), '#e3f0fb', 12, BLAU)
    t(212, 30, 118, 70, ('Klemmen 1 bis 18,', '0a und 0b'))
    for x, n, z in ((15, 'K1', 'Motoren'), (75, 'K2', 'Räder, Lift')):
        t(x, 150, 42, 81, ('*' + n, z), '#e3f0fb', 15, BLAU)
    for y, n in ((124, 'R1'), (157, 'R2')):
        t(135, y, 50, 29, ('*' + n, '4,7 Ω'), '#fff3c4', 14)
    for y, n in ((190, 'R7'), (216, 'R8')):
        t(135, y, 50, 22, (f'*{n} 220 Ω',), '#fff3c4', 13)
    t(205, 130, 130, 46, ('*Minusschiene',), '#dfe5ea', 16)
    t(205, 188, 130, 48, ('*SmartShunt',), '#ffffff', 16)
    s.text(ox + 12, oy + 250 * k + 26, 'B+, M+ und D+ je im eigenen Schlauch. R1, R2, R7 und R8 auf das Blech schrauben (sie werden warm).', 16)
    s.text(ox + 12, oy + 250 * k + 50, 'Die Platte bleibt frei: weder mit Plus noch mit Minus verbinden.', 16)
    s.text(ox + 12, oy + 250 * k + 74, 'D1 zwischen die Klemmen 6 und 7, D2 zwischen 12 und 13, V3 und V4 an die Spulen von K1 und K2.', 16)
    tx = 900
    s.text(tx, 92, 'Tür von außen', 18, 700)
    s.kasten(tx, oy, 330, 250, (), '#eef2f5')
    s.s.append(f'<circle cx="{tx + 80}" cy="{oy + 92}" r="56" fill="#f6d32d" stroke="{GRAU}" stroke-width="2"/><circle cx="{tx + 80}" cy="{oy + 92}" r="38" fill="{ROT}"/>')
    s.text(tx + 80, oy + 172, 'S0 Not-Halt', 16, 700, 'middle')
    for x, l, z, kn, z2 in ((190, 'H1', 'Arme', 'S1', 'Motoren ein'), (280, 'H2', 'Räder, Lift', 'S2', 'Räder ein')):
        s.s.append(f'<circle cx="{tx + x}" cy="{oy + 50}" r="19" fill="#fff3c4" stroke="{GRAU}" stroke-width="2"/><circle cx="{tx + x}" cy="{oy + 150}" r="25" fill="{GRUEN}" stroke="{GRAU}" stroke-width="2"/>')
        s.text(tx + x, oy + 88, l, 15, 700, 'middle')
        s.text(tx + x, oy + 104, z, 13, 400, 'middle')
        s.text(tx + x, oy + 194, kn, 15, 700, 'middle')
        s.text(tx + x, oy + 211, z2, 13, 400, 'middle')
    hx = 1290
    s.text(hx, 92, 'Handtaster', 18, 700)
    s.kasten(hx, oy, 150, 290, (), '#eef2f5')
    s.s.append(f'<circle cx="{hx + 75}" cy="{oy + 78}" r="54" fill="#f6d32d" stroke="{GRAU}" stroke-width="2"/><circle cx="{hx + 75}" cy="{oy + 78}" r="37" fill="{ROT}"/>'
               f'<circle cx="{hx + 75}" cy="{oy + 202}" r="26" fill="#111111" stroke="{GRAU}" stroke-width="2"/>')
    s.text(hx + 75, oy + 152, 'S3 Not-Halt', 15, 700, 'middle')
    s.text(hx + 75, oy + 250, 'S4 Räder aus', 15, 700, 'middle')
    s.linie((hx + 75, oy + 290), (hx + 75, oy + 350), (tx + 165, oy + 350), (tx + 165, oy + 254), dick=6, spitze='p')
    s.text(tx + 185, oy + 340, '7 × 0,75 mm², 5 m', 15)
    s.text(tx, oy + 410, 'Adern im Handkabel', 18, 700)
    was = {'2': 'S3.1', '3': 'S3.1', '7': 'S3.2', '8': 'S3.2', '13': 'S3.3', '14': 'S4.1'}
    s.kasten(tx + 8, oy + 432, 116, 116, (), '#ffffff', GRAU, 3, rund=58)
    s.text(tx + 66, oy + 496, 'Minus', 14, 400, 'middle')
    for i, n in enumerate(HANDKABEL):                                    # Querschnitt: so liegen die Adern im Kreis
        x, y = tx + 66 + 40 * math.sin(i * math.pi / 3), oy + 490 - 40 * math.cos(i * math.pi / 3)
        s.text(x, y + 6, n, 16, 700, 'middle', ROT if n in ('2', '8') else TEXT)
        s.text(tx + 160 + (i % 2) * 170, oy + 450 + (i // 2) * 24, f'Klemme {n}: an {was[n]}', 15)
    s.text(tx + 160, oy + 524, 'Mittlere Ader: Minusschiene, im Handtaster isolieren.', 15)
    s.text(tx + 160, oy + 546, '2 und 8 liegen sich gegenüber. S3.3 und S4.1 verbinden.', 15)
    return s


# ---- Klemmenplan -----------------------------------------------------------------------------------------------------------------------
ENDE = {'KA1': ('KA1:11', 'KA1:14'), 'KA2': ('KA2:11', 'KA2:14'), 'KA1.2': ('KA1:22', 'KA1:21'), 'KA2.2': ('KA2:22', 'KA2:21'), 'KA1.Spule': ('KA1:A1', 'KA1:A2'), 'KA2.Spule': ('KA2:A1', 'KA2:A2'), 'K1.Spule': ('Spule K1', 'Spule K1'),
        'K2.Spule': ('Spule K2', 'Spule K2'), 'D1': ('D1 ohne Ring', 'D1 mit Ring'), 'D2': ('D2 ohne Ring', 'D2 mit Ring'), 'BR': ('Brücke', 'Brücke'), 'W0a': ('Minusschiene', ''), 'W0b': ('Minusschiene', '')}
HINWEIS = {'1': 'eigener Schlauch', '2': 'eigener Schlauch', '8': 'eigener Schlauch', '9': 'eigener Schlauch', '0a': 'eigener Draht zur Minusschiene', '0b': 'eigener Draht zur Minusschiene', '15': 'Steckbrücke zu 16; Platz für ein späteres Relais', '19': 'Draht ohne Klemme, direkt zur Fassung', '20': 'Draht ohne Klemme, direkt zur Fassung'}


def klemmenplan():
    z = ['| Klemme | Was dort angeschlossen ist | Hinweis |', '|---|---|---|']
    alle = [(n, a, b) for n, (a, b, *_) in TEILE.items()] + [(n, a, b) for n, (a, b) in SCHUTZ.items()]
    for k in [str(i) for i in range(1, 21)] + ['0a', '0b']:
        an = []
        for n, a, b in alle:
            for seite, knoten in enumerate((a, b)):
                if knoten == k:
                    ader = ' (Handkabel)' if n[:2] in ('S3', 'S4') else ''
                    an.append(ENDE.get(n, (n, n))[seite] + ader)
        z.append(f'| **{k}** | {", ".join(an)} | {HINWEIS.get(k, "")} |')
    return '\n'.join(z)


def ohmliste():
    name = {'S0': 'Not-Halt am Kasten', 'S3': 'Not-Halt in der Hand', 'S4': '„Räder aus“', 'S1': '„Motoren ein“', 'S2': '„Räder ein“'}
    z = ['| Nr. | zwischen | und | gedrückt | richtig ist |', '|---|---|---|---|---|']
    for i, m in enumerate(messliste(), 1):
        ohm = m['soll']
        soll = 'kein Durchgang' if ohm is None else 'Durchgang' if ohm == 0 else {195: '170 bis 230 Ω', 4.7: '4 bis 6 Ω', 220: '200 bis 240 Ω', 440: '400 bis 480 Ω', 1000: '0,9 bis 1,1 kΩ'}[ohm]
        ort = {'MINUS': 'Minusschiene', 'C1': 'Draht im Taster „Motoren ein“', 'C2': 'Draht im Taster „Räder ein“'}
        z.append(f'| {i} | {ort.get(m["von"], m["von"])} | {ort.get(m["nach"], m["nach"])} | {", ".join(name[t] for t in m["gedrueckt"]) or "nichts"} | {soll} |')
    return '\n'.join(z)


def main():
    nur = '--pruefen' in sys.argv[1:]
    blaetter = {'uebersicht': uebersicht(), 'leistung': leistung(), 'steuerung': steuerung(), 'aufbau': aufbau()}
    gezeichnet = {}
    for b in blaetter.values():
        for n, p in b.teile.items():
            assert n not in gezeichnet or n in ('F2', 'F5', 'F8'), f'{n} in zwei Bildern'
            gezeichnet[n] = p
    soll = {n for n in TEILE if not n.startswith('Last')} | set(SCHUTZ)
    fehler = [f'nicht gezeichnet: {sorted(soll - set(gezeichnet))}'] if soll - set(gezeichnet) else []
    inhalt = {HIER / 'bilder' / f'{n}.svg': b.svg() for n, b in blaetter.items()}
    lies = HIER / 'README.md'
    if lies.exists():
        t = lies.read_text(encoding='utf-8')
        for name, tabelle in (('klemmenplan', klemmenplan()), ('messliste', ohmliste())):
            a, e = f'<!-- {name}: von werkzeuge/zeichnen.py -->\n', f'\n<!-- {name}: Ende -->'
            if a in t and e in t:
                t = t[:t.index(a) + len(a)] + tabelle + t[t.index(e):]
            else:
                fehler.append(f'README.md hat keinen Platz für: {name}')
        inhalt[lies] = t
    for p, t in inhalt.items():
        if nur:
            if not p.exists() or p.read_text(encoding='utf-8') != t:
                fehler.append(f'{p.name} passt nicht zur Schaltung: zeichnen.py ohne --pruefen aufrufen')
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_text(t, encoding='utf-8')
    print(f'{len(soll)} Teile gezeichnet, jedes zwischen denselben Punkten wie in der Rechnung' if not fehler else '\n'.join(fehler))
    return 1 if fehler else 0


if __name__ == '__main__':
    sys.exit(main())
