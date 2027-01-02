"""Baut aus schaltung.py die drei Platinen für KiCad: legt die Bauteile, verlegt die Leiterbahnen, füllt die Flächen, prüft mit kicad-cli.

    python3 kicad_platine.py [S L W]        braucht KiCad 10 mit seinem Python-Modul, numpy und scipy; rund zwei Minuten
    python3 kicad_platine.py S:1            nimmt nur die erste von acht zufälligen Anordnungen

Feste Lagen stehen in BRETT. Alle kleinen Teile legt das Programm selbst so, dass die Wege kurz werden. Die Wege sucht es auf einem Raster
von 0,5 mm in zwei Lagen und verlegt neu, was im Weg liegt. Ob alles stimmt, sagen danach die Prüfung von KiCad (DRC) und zwei eigene Messungen
am fertigen Kupfer: der Abstand zum Akku und was unter blankem Metall liegt.
"""
import heapq
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from multiprocessing import Pool

import numpy as np
import pcbnew
from scipy.ndimage import distance_transform_edt

from schaltung import AKKUNETZE, NAMEN, PLATINEN, TRENNUNG

HIER = os.path.dirname(os.path.abspath(__file__))
BUECHEREI = '/usr/share/kicad/footprints'
MM, FEIN, RASTER = pcbnew.FromMM, 0.25, 0.5                         # mm: Karte der Abstände, Wegsuche
ABSTAND, WEIT, TRENN = 0.35, 2.05, 3.0                              # mm zwischen Netzen, zum Akku, zwischen getrennten Gruppen
DUENN, STARK, HALS = 0.5, 3.5, 1.7                                  # mm breite Bahnen; HALS: an eng stehenden Anschlüssen
VIA, LOCH = 1.0, 0.5
FASSUNG = {'S': 3, 'L': 3, 'W': 2}                                 # steht auf der Platine

# Eigene Fassungen von Gehäusen aus KiCad: Quelle, und was anders ist. Sie liegen danach in kicad/homemy.pretty
EIGEN = {
    'TO-220-3_Bohrung_1.3mm': ('Package_TO_SOT_THT:TO-220-3_Vertical', dict(bohrung=1.3)),              # Beine bis 1,18 mm (Infineon)
    'TO-220F-3_Bohrung_1.3mm': ('Package_TO_SOT_THT:TO-220F-3_Vertical', dict(bohrung=1.3)),            # Beine bis 1,22 mm (ST)
    'XT30UPB-M_Bohrung_1.9mm': ('Connector_AMASS:AMASS_XT30UPB-M_1x02_P5.0mm_Vertical', dict(bohrung=1.9)),
    'SOIC-8_Luecke_3.85mm': ('Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', dict(flaeche=(1.55, 2.70))),        # TI empfiehlt beim TMCS1108 diese Lücke
    'RaspberryPi_Pico_ohne_Funk': ('Module:RaspberryPi_Pico_Common_THT', dict(ohne_sperren=True)),      # keine Antenne, also auch keine Sperrfläche dafür
    'Kuehlkoerper_SK104': ('Heatsink:Heatsink_Fischer_SK104-STC-STIC_35x13mm_2xDrill2.5mm', dict(ohne_hof=True)),        # der Transistor steht mitten darin
}
# Kühlkörper SK 104, von seiner Mitte aus: hier steht Metall auf der Platine, dazu 0,5 mm. In der offenen Mitte steht das Bauteil
KK_METALL = ((-18.0, -7.0, -7.3, 7.0), (7.3, -7.0, 18.0, 7.0), (-7.3, -7.0, 7.3, 1.3))
KK_FREI = 1.5                                                        # mm um seine Lötstifte
KK_HINTER = {'TO-220F-3_Bohrung_1.3mm': 3.81, 'TO-220-3_Bohrung_1.3mm': 4.11}    # mm von der Reihe der Beine zu seiner Mitte; beim zweiten liegt eine Isolierscheibe dazwischen

# Maße, Bohrungen, feste Teile (x, y, Drehung), starke Wege, Flächen, Bauteile mit Kühlkörper. gebiete: wo die getrennten Gruppen 1 und 2
# liegen, Gruppe 0 hat den Rest. raum: wohin ein freies Teil darf. rand: so weit bleibt Kupfer vom Rand weg (mm). blank: hier liegt blankes Metall über der Platine, oben kein fremdes Kupfer
BRETT = {
    'S': dict(groesse=(150, 100), rand=1.5, loecher=((4, 4), (146, 4), (4, 96), (146, 96)),
              fest={'X2': (8, 15, 270), 'X1': (8, 74, 270), 'X3': (142, 52, 90), 'X4': (142, 76, 90), 'J1': (112, 94, 0), 'J2': (128, 94, 0), 'Q1': (52, 12.5, 0), 'Q3': (57, 87.5, 180),
                    'K1': (98, 40, 0), 'U3': (22, 58, 90), 'U2': (22, 12, 0)},
              stark={'P24': (('X2', '2'), ('Q1', '3')), 'S_Q': (('Q1', '2'), ('K1', '11')), 'S+': (('K1', '14'), ('X3', '2')), 'CH': (('X1', '1'), ('Q3', '3')),
                     'B_M': (('Q3', '2'), ('X4', '1')), 'B_I': (('X4', '2'), ('K1', '21')), 'B+': (('K1', '24'), ('X3', '1')), 'M': (('X3', '3'), ('X2', '1'), ('X1', '2'))},
              flaechen={'M': ((1.5, 1.5), (148.5, 1.5), (148.5, 98.5), (1.5, 98.5))}, kuehler=('Q1',), sperren=((0, 42, 19.5, 56), (46, 89, 69, 100), (12, 18.5, 60, 24)),       # das USB-Kabel des Pico; Platz für einen Kühlkörper am Q3; der Weg der 24 V
              binder=((8, 42.5), (8, 55.5)), titel=(75, 97), oben=(100, 2.6),
              strom={'P24': 5.5, 'S_Q': 5.5, 'S+': 5.5, 'CH': 2, 'B_M': 2, 'B_I': 2, 'B+': 2, 'M': 7.5}),
    'L': dict(groesse=(126, 120), rand=3.0, loecher=((4, 4), (122, 4), (4, 116), (122, 116)),
              fest={'X1': (8, 20, 270), 'X3': (8, 50, 270), 'K1': (22, 22, 0), 'D8': (27, 49.5, 270), 'D1': (70, 17, 0), 'U1': (104, 26, 90), 'F1': (113, 38, 270), 'X2': (117, 80, 90), 'J1': (103, 9, 0),
                    'C1': (98.5, 22.5, 90), 'J2': (8, 88, 270), 'J4': (8, 70, 270), 'U3': (32, 81.8, 90), 'U4': (44, 81.8, 90), 'U5': (58, 74.2, 270), 'U6': (38, 115, 90), 'J3': (103, 104, 270)},
              stark={'B+': (('X1', '1'), ('K1', '11')), 'B_Z': (('K1', '14'), ('K1', '21')), 'B_K': (('D1', '2'), ('U1', '1'), ('U1', '2')), 'B_A': (('K1', '24'), ('D1', '1'), ('D1', '3')),
                     'BAT': (('U1', '4'), ('U1', '3'), ('F1', '1')), 'AKKU': (('F1', '2'), ('X2', '2')), 'S_W': (('D8', '2'), ('X3', '1')), 'S+': (('X1', '2'), ('D8', '1'), ('D8', '3')),
                     'M': (('X1', '3'), ('X3', '2'), ('X2', '1'))},
              flaechen={'M': ((3, 3), (90.5, 3), (90.5, 27.5), (123, 27.5), (123, 117), (110.5, 117), (110.5, 76.5), (24.5, 76.5), (24.5, 117), (3, 117)),
                        'GND_U': ((27.5, 79.5), (107.5, 79.5), (107.5, 117), (27.5, 117)), 'GND_P': ((93.5, 3), (118, 3), (118, 24.5), (93.5, 24.5))},
              inseln={'B_K': ('U1', ('1', '2'), 101.45, 27.9, 103.7, 34), 'BAT': ('U1', ('3', '4'), 104.3, 27.9, 106.55, 34)},
              beine=('B_K', 'B_A', 66.4, 11.8, 78.7, 21.2),         # D1: nur hier dürfen diese beiden enger liegen als 2 mm
              gebiete={1: ((92, 0, 126, 26),), 2: ((26, 78, 109, 120),)}, kuehler=('D1', 'D8'), blank={'F1': (108.2, 39.9, 117.8, 66.6)},
              sperren=((90, 0, 126, 29.5), (100, 27, 109, 37), (69, 20, 102, 34), (108.5, 34, 126, 92), (0, 99, 36, 113)), weit={'R3': 1.4},
              raum={**{r: (28, 83, 107, 119) for r in ('R7', 'R8', 'R10', 'R11', 'C4')}, **{r: (6, 15, 109, 76) for r in ('D2', 'Q1', 'R1', 'R2', 'D3', 'C2', 'U2', 'R3', 'R4', 'R5', 'R12', 'C3', 'D4', 'D5', 'R6', 'D6', 'D9', 'R9', 'D7')}},
              binder=((12, 99.5), (12, 112.5)), titel=(14, 5), hinweis=(84, 81.2),
              strom={'B+': 2, 'B_Z': 2, 'B_A': 2, 'B_K': 2, 'BAT': 2, 'AKKU': 2, 'S+': 5.5, 'S_W': 5.5, 'M': 7.5}),
    'W': dict(groesse=(100, 70), rand=3.0, loecher=((4, 4), (96, 4), (4, 66), (96, 66)),
              fest={'X1': (8, 22, 270), 'X3': (8, 38, 270), 'X2': (8, 54, 270), 'X4': (92, 36, 90), 'X5': (92, 58, 90), 'X6': (93, 17, 90), 'D1': (43, 14, 0), 'D2': (52, 50, 180), 'U1': (76, 20, 0)},
              stark={'J9P': (('X1', '1'), ('D1', '1')), 'A12': (('D1', '2'), ('X4', '1')), 'V43': (('X3', '1'), ('D1', '3'), ('D2', '3')), 'J10P': (('X2', '1'), ('D2', '1')), 'A5': (('D2', '2'), ('X5', '1')),
                     'N9': (('X1', '2'), ('X3', '2'), ('X4', '2')), 'N10': (('X2', '2'), ('X5', '2'))},
              flaechen={'N9': ((3, 3), (78.3, 3), (78.3, 27), (97, 27), (97, 49), (3, 49)), 'N10': ((3, 50), (97, 50), (97, 67), (3, 67))},
              gebiete={1: ((79.8, 0, 100, 24),)}, kuehler=('D1',), raum={r: (40, 17, 79, 48) for r in ('D3', 'R1')},
              titel=(9, 66), hinweis=(54, 66),
              strom={'J9P': 5.2, 'A12': 5.2, 'V43': 2.8, 'J10P': 0.3, 'A5': 0.3, 'N9': 5.2, 'N10': 0.3}),
}


def drehen(x, y, grad):
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[grad % 360]
    return x * c + y * s, -x * s + y * c


def laden(fp):
    """Ein Gehäuse aus der Bücherei von KiCad oder eine eigene Fassung davon."""
    b, n = fp.split(':')
    if b != 'homemy':
        f = pcbnew.FootprintLoad(f'{BUECHEREI}/{b}.pretty', n)
    else:
        (b, quelle), anders = EIGEN[n][0].split(':'), EIGEN[n][1]
        f = pcbnew.FootprintLoad(f'{BUECHEREI}/{b}.pretty', quelle)
        for p in f.Pads():
            if 'bohrung' in anders:
                p.SetDrillSize(pcbnew.VECTOR2I(MM(anders['bohrung']), MM(anders['bohrung'])))
            if 'flaeche' in anders:
                lang, mitte = anders['flaeche']
                p.SetSize(pcbnew.VECTOR2I(MM(lang), p.GetSize().y))
                p.SetPosition(pcbnew.VECTOR2I(MM(math.copysign(mitte, p.GetPosition().x)), p.GetPosition().y))
        if anders.get('ohne_sperren'):
            for z in f.Zones():
                for art in ('Tracks', 'Vias', 'Pads', 'ZoneFills', 'Footprints'):
                    getattr(z, 'SetDoNotAllow' + art)(False)
        if anders.get('ohne_hof'):
            for g in [g for g in f.GraphicalItems() if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd)]:
                f.Delete(g)
    f.SetFPID(pcbnew.LIB_ID(*fp.split(':')))
    return f


def eigene_buecherei():
    """Legt die eigenen Fassungen neben die Platinen, damit KiCad sie beim Öffnen findet."""
    ordner = os.path.join(HIER, 'kicad', 'homemy.pretty')
    os.makedirs(ordner, exist_ok=True)
    schreiber = pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP)
    for n in EIGEN:
        schreiber.FootprintSave(ordner, laden(f'homemy:{n}'))
    with open(os.path.join(HIER, 'kicad', 'fp-lib-table'), 'w', encoding='utf-8') as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "homemy")(type "KiCad")(uri "${KIPRJMOD}/homemy.pretty")(options "")(descr "Eigene Fassungen, angelegt von kicad_platine.py"))\n)\n')


class Teil:
    def __init__(self, ref, t):
        f = laden(t['fp'])
        h = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
        self.ref, self.t = ref, t
        self.hof = tuple(pcbnew.ToMM(v) for v in (h.GetLeft(), h.GetTop(), h.GetRight(), h.GetBottom()))
        self.pins = [(p.GetNumber(), pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), t['pins'].get(p.GetNumber(), 'NC')) for p in f.Pads()]
        self.x = self.y = self.grad = 0

    def setze(self, x, y, grad):
        self.x, self.y, self.grad = x, y, grad
        ecken = [drehen(a, b, grad) for a in (self.hof[0], self.hof[2]) for b in (self.hof[1], self.hof[3])]
        self.kasten = (x + min(e[0] for e in ecken), y + min(e[1] for e in ecken), x + max(e[0] for e in ecken), y + max(e[1] for e in ecken))
        self.orte = [(nr, x + drehen(a, b, grad)[0], y + drehen(a, b, grad)[1], netz) for nr, a, b, netz in self.pins]


def kuehlkoerper(brett, teile):
    """Mitte und Drehung der Kühlkörper: Name, Bauteil, x, y, Grad. Die Fläche des Bauteils liegt an seinem Steg."""
    for i, ref in enumerate(brett.get('kuehler', ())):
        t = teile[ref]
        dx, dy = drehen(2.54, -KK_HINTER[t.t['fp'].split(':')[1]], t.grad)
        yield f'KK{i + 1}', ref, t.x + dx, t.y + dy, t.grad


def metall(brett, teile):
    """Wo blankes Metall auf oder dicht über der Platine liegt: Rechtecke. Dort hat oben fremdes Kupfer nichts zu suchen."""
    aus = [(ref, k) for ref, k in brett.get('blank', {}).items()]
    for name, _, x, y, grad in kuehlkoerper(brett, teile):
        for x0, y0, x1, y1 in KK_METALL:
            (a, b), (c, d) = drehen(x0, y0, grad), drehen(x1, y1, grad)
            aus.append((name, (x + min(a, c), y + min(b, d), x + max(a, c), y + max(b, d))))
    return aus


def gruppe_von(name, netz):
    return next((i for i, g in enumerate(TRENNUNG.get(name, ())) if netz in g), 0)


def legen(name, brett, saat=1, zuege=160_000):
    """Legt die freien Teile durch Abkühlen: kurze Wege, keine Überschneidung."""
    teile = {r: Teil(r, t) for r, t in PLATINEN[name].items()}
    b, h = brett['groesse']
    for r, lage in brett['fest'].items():
        teile[r].setze(*lage)
    frei = [r for r in teile if r not in brett['fest']]
    z = random.Random(saat)
    raum = brett.get('raum', {})
    sperren = [(x - 4, y - 4, x + 4, y + 4) for x, y in brett['loecher'] + brett.get('binder', ())] + list(brett.get('sperren', ()))
    for _, _, x, y, grad in kuehlkoerper(brett, teile):
        bx, by = (18, 7) if grad in (0, 180) else (7, 18)
        sperren.append((x - bx, y - by, x + bx, y + by))
    for r in brett['fest']:                                         # Platz für die Beschriftung der Klemmen
        k = teile[r].kasten
        if teile[r].t['typ'].startswith(('Schraubklemme', 'JST')):
            if teile[r].grad in (90, 270):
                sperren.append((k[2], k[1] + 1, k[2] + 8, k[3] - 1) if teile[r].x < b / 2 else (k[0] - 8, k[1] + 1, k[0], k[3] - 1))
            else:
                sperren.append((k[0], k[1] - 5, k[2], k[1]) if teile[r].y > h / 2 else (k[0], k[3], k[2], k[3] + 5))
    for r in frei:
        x0, y0, x1, y1 = raum.get(r, (6, 6, b - 6, h - 6))
        teile[r].setze(z.uniform(x0, x1), z.uniform(y0, y1), 0)
    netze = {}
    for r, t in teile.items():
        for i, (_, _, _, n) in enumerate(t.orte):
            if n != 'NC' and n not in brett['flaechen']:
                netze.setdefault(n, []).append((r, i))
    an = {r: {n for _, _, _, n in t.pins if n in netze} for r, t in teile.items()}

    def laenge(n):
        p = [teile[r].orte[i] for r, i in netze[n]]
        return max(q[1] for q in p) - min(q[1] for q in p) + max(q[2] for q in p) - min(q[2] for q in p)

    def ueber(r):
        k, summe, luft = teile[r].kasten, 0.0, 0.45 + brett.get('weit', {}).get(r, 0) / 2
        x0, y0, x1, y1 = raum.get(r, (1.5, 1.5, b - 1.5, h - 1.5))
        summe += 20 * (max(0, x0 - k[0]) + max(0, y0 - k[1]) + max(0, k[2] - x1) + max(0, k[3] - y1))
        for q, o in [(q, teile[q].kasten) for q in teile if q != r] + [('', o) for o in sperren]:
            l = luft + brett.get('weit', {}).get(q, 0) / 2
            dx, dy = min(k[2], o[2]) - max(k[0], o[0]) + 2 * l, min(k[3], o[3]) - max(k[1], o[1]) + 2 * l
            if dx > 0 and dy > 0:
                summe += 4 + 3 * min(dx, dy) + dx * dy * 0.5
        return summe
    for i in range(zuege):
        warm = 30.0 * (1 - i / zuege) ** 2 + 0.05
        r = z.choice(frei)
        t, alt = teile[r], (teile[r].x, teile[r].y, teile[r].grad)
        partner = None
        vorher = sum(laenge(n) for n in an[r]) + ueber(r)
        if z.random() < 0.12:
            partner = z.choice(frei)
            p = teile[partner]
            if partner == r:
                continue
            alt2 = p.x, p.y, p.grad
            vorher += sum(laenge(n) for n in an[partner] - an[r]) + ueber(partner)
            t.setze(alt2[0], alt2[1], alt[2])
            p.setze(alt[0], alt[1], alt2[2])
            nachher = sum(laenge(n) for n in an[r] | an[partner]) + ueber(r) + ueber(partner)
        else:
            weit = 2 + 40 * (1 - i / zuege)
            x, y, g = alt
            if z.random() < 0.3:
                g = z.choice((0, 90, 180, 270))
            else:
                x, y = round(2 * (x + z.uniform(-weit, weit))) / 2, round(2 * (y + z.uniform(-weit, weit))) / 2
            t.setze(x, y, g)
            nachher = sum(laenge(n) for n in an[r]) + ueber(r)
        if nachher > vorher and z.random() > math.exp((vorher - nachher) / warm):
            t.setze(*alt)
            if partner:
                teile[partner].setze(*alt2)
    rest = sum(ueber(r) for r in frei)
    return teile, sum(laenge(n) for n in netze), rest


def brett_bauen(name, brett, teile):
    b = pcbnew.BOARD()
    e = b.GetDesignSettings()
    e.SetCopperLayerCount(2)
    e.m_TrackMinWidth, e.m_MinClearance, e.m_CopperEdgeClearance = MM(0.3), MM(0.2), MM(0.5)
    e.m_ViasMinSize, e.m_MinThroughDrill, e.m_MinResolvedSpokes = MM(0.8), MM(0.4), 1
    netz = {}
    for t in PLATINEN[name].values():
        for n in t['pins'].values():
            if n != 'NC' and n not in netz:
                netz[n] = pcbnew.NETINFO_ITEM(b, n)
                b.Add(netz[n])
    for r, t in teile.items():
        f = laden(t.t['fp'])
        f.SetReference(r)
        f.SetValue(t.t['wert'])
        f.SetDNP(bool(t.t.get('option')))
        b.Add(f)
        f.SetOrientationDegrees(t.grad)
        f.SetPosition(pcbnew.VECTOR2I(MM(t.x), MM(t.y)))
        for p in f.Pads():
            n = t.t['pins'].get(p.GetNumber(), 'NC')
            if n != 'NC':
                p.SetNet(netz[n])
        f.Value().SetVisible(False)                                 # der Wert steht auf dem Bestückungsplan, den bestueckungsplan() zeichnet
        f.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.9), MM(0.9)))
        f.Reference().SetTextThickness(MM(0.15))
        if 'Axial' in t.t['fp'] or t.t['fp'].startswith(('Diode', 'Capacitor_THT:C_')):           # Name auf dem Körper, zwischen den Anschlüssen
            p = [q.GetPosition() for q in f.Pads()]
            f.Reference().SetPosition(pcbnew.VECTOR2I((p[0].x + p[1].x) // 2, (p[0].y + p[1].y) // 2))
            f.Reference().SetTextAngleDegrees(90 if t.grad in (90, 270) else 0)
            f.Reference().SetKeepUpright(True)
        elif t.t['typ'].startswith(('Schraubklemme', 'JST', 'AMASS')):                                  # mitten auf den Körper: daneben steht, was wohin gehört
            k = t.kasten
            f.Reference().SetPosition(pcbnew.VECTOR2I(MM((k[0] + k[2]) / 2 + (1.9 if t.grad in (90, 270) else 0)), MM((k[1] + k[3]) / 2 + (1.9 if t.grad in (0, 180) else 0))))
            f.Reference().SetTextAngleDegrees(90 if t.grad in (90, 270) else 0)
    for name_, ref, x, y, grad in kuehlkoerper(brett, teile):
        f = laden('homemy:Kuehlkoerper_SK104')
        f.SetReference(name_)
        f.SetValue(f'SK 104 25,4 STS für {ref}')
        f.Value().SetVisible(False)
        b.Add(f)
        for p in f.Pads():                                          # er hängt an nichts, und an Q1 trennt ihn nur eine Scheibe von den 24 V
            p.SetLocalClearance(MM(KK_FREI))
        f.SetOrientationDegrees(grad)
        f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        dx, dy = drehen(-12.9, -3.9, grad)
        f.Reference().SetPosition(pcbnew.VECTOR2I(MM(x + dx), MM(y + dy)))
        f.Reference().SetTextAngleDegrees(0)
        f.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.9), MM(0.9)))
        f.Reference().SetTextThickness(MM(0.15))
    for name_, (x0, y0, x1, y1) in metall(brett, teile):            # oben weder Bahn noch Fläche: Lack allein trennt nicht sicher
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True)
        z.SetZoneName(f'Metall {name_}')
        z.SetLayer(pcbnew.F_Cu)
        for art, verboten in (('Tracks', True), ('Vias', True), ('Pads', False), ('ZoneFills', True), ('Footprints', False)):
            getattr(z, 'SetDoNotAllow' + art)(verboten)
        z.Outline().NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            z.Outline().Append(MM(x), MM(y))
        b.Add(z)
    w, h = brett['groesse']
    for p, q in (((0, 0), (w, 0)), ((w, 0), (w, h)), ((w, h), (0, h)), ((0, h), (0, 0))):
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        s.SetStart(pcbnew.VECTOR2I(MM(p[0]), MM(p[1])))
        s.SetEnd(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
        b.Add(s)
    for i, (x, y) in enumerate(brett['loecher'] + brett.get('binder', ())):
        f = pcbnew.FootprintLoad(f'{BUECHEREI}/MountingHole.pretty', 'MountingHole_3.2mm_M3')
        f.SetFPID(pcbnew.LIB_ID('MountingHole', 'MountingHole_3.2mm_M3'))
        f.SetReference(f'H{i + 1}')
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        for p in f.Pads():                                          # 4 mm um die Mitte frei: Ein Schraubenkopf darf kein Kupfer berühren
            p.SetLocalClearance(MM(2.45))
        b.Add(f)
    return b, netz


SCHILD = {'S_W': 'Wandler +', 'P24': '+24 V', 'CH': '+42 V', 'M': '-', 'B_M': 'IN+', 'B_I': 'IN-', 'J9P': 'J9 +', 'N9': '-', 'J10P': 'J10 +', 'N10': '-', 'V43': '43 V +', 'A12': '12-V-W. +', 'A5': '5-V-W. +',
          'FH': 'H', 'FL': 'L', 'BAT': 'AKKU +', '3V3_P': '3V3', 'SIG': 'SIG', 'GND_P': 'GND', 'NT': 'NTC1', 'NT2': 'NTC2', 'GND_U': 'GND', 'V12': 'TH', 'TH': 'TH', 'LA_R': 'rot', 'LA_G': 'grün', 'LA_B': 'blau'}


def beschriften(board, name, brett, teile):
    """Was an welche Klemme gehört, auf der Seite zur Platinenmitte."""
    def text(t, x, y, seite, gross=1.1, grad=0, lage=pcbnew.F_SilkS):
        s = pcbnew.PCB_TEXT(board)
        s.SetText(t)
        s.SetLayer(lage)
        s.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        s.SetTextSize(pcbnew.VECTOR2I(MM(gross), MM(gross)))
        s.SetTextThickness(MM(0.17))
        s.SetTextAngleDegrees(grad)
        s.SetHorizJustify({-1: pcbnew.GR_TEXT_H_ALIGN_LEFT, 0: pcbnew.GR_TEXT_H_ALIGN_CENTER, 1: pcbnew.GR_TEXT_H_ALIGN_RIGHT}[seite])
        board.Add(s)
    w, h = brett['groesse']
    for r, t in teile.items():
        if t.t['typ'].startswith(('Schraubklemme', 'JST')):
            k = t.kasten
            for _, x, y, n in t.orte:
                if t.grad in (90, 270):
                    links = t.x < w / 2
                    text(SCHILD.get(n, n), k[2] + 0.5 if links else k[0] - 0.5, y, -1 if links else 1)
                else:
                    text(SCHILD.get(n, n), x, k[1] - 0.6 if t.y > h / 2 else k[3] + 0.6, -1 if t.y > h / 2 else 1, 0.9, 90)
        elif t.t['wert'].startswith('XT30'):
            links = t.x < w / 2
            for nr, x, y, n in t.orte:
                text({'AKKU': 'AKKU +', 'P24': '+24 V'}.get(n, '-'), t.kasten[2] + 0.6 if links else t.kasten[0] - 0.6, y, -1 if links else 1)
    x, y = brett['titel']
    text(f'HomeMY {NAMEN[name]} {FASSUNG[name]}, 2027-01', x, y, -1, 1.2)
    if 'oben' in brett:
        text('im Gehäuse: diese Kante unten', *brett['oben'], 0, 1.1)
    if 'hinweis' in brett:
        text('Nur Schrauben und Abstandshalter aus Kunststoff', *brett['hinweis'], -1 if name == 'W' else 0, 0.9)


class Verleger:
    """Sucht Wege. Kupfer steht als Liste von Strecken mit Halbmesser je Lage: (Netz, Lage, x0, y0, x1, y1, r)."""

    def __init__(self, name, brett, board, metall_flaechen=()):
        self.name, self.brett = name, brett
        self.w, self.h = brett['groesse']
        self.nx, self.ny = int(self.w / RASTER) + 1, int(self.h / RASTER) + 1
        self.fx, self.fy = int(self.w / FEIN) + 1, int(self.h / FEIN) + 1
        self.gx, self.gy = np.meshgrid(np.arange(self.fx) * FEIN, np.arange(self.fy) * FEIN)
        self.pads, self.bahnen = [], {}                             # bahnen: Netz -> Liste von Strecken
        self.ort, jj, ii = {}, *np.mgrid[0:self.ny, 0:self.nx] * RASTER
        self.kein_loch = np.zeros((self.ny, self.nx), bool)         # hier läge eine Durchkontaktierung zu nah an einem anderen Loch
        for f in board.GetFootprints():
            for p in f.Pads():
                x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
                k = p.GetBoundingBox()
                bx, by = pcbnew.ToMM(k.GetWidth()) / 2, pcbnew.ToMM(k.GetHeight()) / 2
                r, netz = min(bx, by), p.GetNetname()
                lagen = (0, 1) if p.GetDrillSize().x else (0,)
                if p.GetDrillSize().x:
                    self.kein_loch |= np.hypot(ii - x, jj - y) < (pcbnew.ToMM(p.GetDrillSize().x) + LOCH) / 2 + 0.3
                if p.GetNumber() == '' and not netz:                # Befestigungsloch
                    r = bx = by = 3.75
                elif f.GetReference().startswith('KK'):
                    r = bx = by = r + KK_FREI - ABSTAND
                eckig = p.GetShape() in (pcbnew.PAD_SHAPE_RECTANGLE, pcbnew.PAD_SHAPE_ROUNDRECT, pcbnew.PAD_SHAPE_CUSTOM)
                for l in lagen:
                    self.pads.append((netz, l, x - bx + r, y - by + r, x + bx - r, y + by - r, r))
                    if eckig:
                        for a, c in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                            self.pads.append((netz, l, x, y, x + a * (bx - 0.1), y + c * (by - 0.1), 0.1))
                self.ort[f.GetReference(), p.GetNumber()] = (x, y, lagen, min(bx, by), netz)
        for ref, (x0, y0, x1, y1) in metall_flaechen:               # '#': Die Sicherung gehört selbst zum Akku, deren Abstand steckt schon in der Fläche
            self.pads += [('#' if ref in brett.get('blank', {}) else '', 0, x0 + 0.5, y, x1 - 0.5, y, 0.5) for y in [*np.arange(y0 + 0.5, y1 - 0.5, 0.9), y1 - 0.5]]
        self.inseln = {}
        for netz, (ref, nummern, x0, y0, x1, y1) in brett.get('inseln', {}).items():        # Kupferflächen vor eng stehenden Anschlüssen
            self.pads += [(netz, 0, x0 + 0.5, y, x1 - 0.5, y, 0.5) for y in np.arange(y0 + 0.5, y1 - 0.4, 0.5)]
            self.inseln.update({(ref, n): [(0, j, i) for j in range(math.ceil((y0 + 1.5) / RASTER), int((y1 - 0.5) / RASTER) + 1)
                                           for i in range(math.ceil((x0 + 0.4) / RASTER), int((x1 - 0.4) / RASTER) + 1)] for n in nummern})

    def karte(self, strecken):
        """Abstand jedes Punkts zum nächsten Kupfer der Strecken, je Lage."""
        aus = []
        for l in (0, 1):
            frei = np.ones((self.fy, self.fx), bool)
            for _, lage, x0, y0, x1, y1, r in strecken:
                if lage != l:
                    continue
                i0, i1 = max(0, int((min(x0, x1) - r) / FEIN) - 1), min(self.fx, int((max(x0, x1) + r) / FEIN) + 3)
                j0, j1 = max(0, int((min(y0, y1) - r) / FEIN) - 1), min(self.fy, int((max(y0, y1) + r) / FEIN) + 3)
                px, py = self.gx[j0:j1, i0:i1] - x0, self.gy[j0:j1, i0:i1] - y0
                dx, dy = x1 - x0, y1 - y0
                t = np.clip((px * dx + py * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
                frei[j0:j1, i0:i1] &= np.hypot(px - t * dx, py - t * dy) > r + FEIN / 2        # so irrt die Karte höchstens um eine halbe Masche
            aus.append(distance_transform_edt(frei) * FEIN if not frei.all() else np.full(frei.shape, 99.0))
        return np.array(aus)

    def gebiet(self, g):
        """Abstand bis zum Rand des Gebiets, in dem diese Gruppe bleiben muss."""
        fremd = np.zeros((self.fy, self.fx), bool)
        for i, kaesten in self.brett['gebiete'].items():
            innen = np.zeros_like(fremd)
            for x0, y0, x1, y1 in kaesten:
                innen |= (self.gx >= x0) & (self.gx <= x1) & (self.gy >= y0) & (self.gy <= y1)
            fremd |= ~innen if i == g else innen if g == 0 else np.zeros_like(fremd)
        return distance_transform_edt(~fremd) * FEIN

    def noetig(self, n, m):
        """Abstand in mm zwischen zwei Netzen."""
        if '#' in (n, m):
            return ABSTAND
        if n and m and gruppe_von(self.name, n) != gruppe_von(self.name, m):
            return TRENN
        a = AKKUNETZE.get(self.name, ())
        return WEIT if (n in a) != (m in a) else ABSTAND

    def luft(self, netz, ohne=()):
        """Wie breit darf die halbe Bahn an jeder Stelle sein? Auf dem groben Raster. Dazu das Kupfer fremder Bahnen einzeln."""
        g, klassen, beine = gruppe_von(self.name, netz), {ABSTAND: []}, self.brett.get('beine', ('', '', 0, 0, 0, 0))
        for s in self.pads + [s for n, b in self.bahnen.items() if n not in ohne for s in b]:
            if s[0] != netz or not netz:
                klassen.setdefault('beine' if {netz, s[0]} == set(beine[:2]) else self.noetig(netz, s[0]), []).append(s)
        a = np.full((2, self.fy, self.fx), 99.0)
        for k, strecken in klassen.items():
            if k == 'beine':
                hier = (self.gx >= beine[2]) & (self.gx <= beine[4]) & (self.gy >= beine[3]) & (self.gy <= beine[5])
                k = np.where(hier, ABSTAND, WEIT)[None]
            a = np.minimum(a, self.karte(strecken) - k)
        rand = np.minimum(np.minimum(self.gx, self.w - self.gx), np.minimum(self.gy, self.h - self.gy)) - self.brett['rand']
        if self.brett.get('gebiete'):
            a = np.minimum(a, self.gebiet(g) - TRENN / 2)
        a = np.minimum(a, rand) - FEIN / 2
        k = int(RASTER / FEIN)
        return a[:, ::k, ::k]

    def weg(self, luft, start, ziel, halb, hals, nur=None, strafe=None):
        """A*: von den Zellen `start` zu den Zellen `ziel`, beide (Lage, j, i). halb: halbe Breite, in der Nähe der Anschlüsse `hals`."""
        ny, nx = self.ny, self.nx
        erlaubt = luft >= halb - 1e-6
        if hals < halb:
            nahe = np.zeros((ny, nx), bool)
            jj, ii = np.mgrid[0:ny, 0:nx]
            for _, j, i in list(start)[:40] + list(ziel)[:40]:
                nahe |= np.hypot(jj - j, ii - i) * RASTER < 7.0
            erlaubt |= nahe[None] & (luft >= hals - 1e-6)
        via = (luft[0] >= VIA / 2) & (luft[1] >= VIA / 2) & ~self.kein_loch
        ziel, g, von, auf = set(ziel), {}, {}, []
        zj, zi = np.mean([z[1] for z in ziel]), np.mean([z[2] for z in ziel])
        reich = max(max(abs(z[1] - zj), abs(z[2] - zi)) for z in ziel)
        h = lambda j, i: max(0.0, max(abs(j - zj), abs(i - zi)) - reich)
        kosten_lage = (1.0, 1.25)
        for s in start:
            if nur is None or s[0] in nur:
                g[s] = 0.0
                heapq.heappush(auf, (h(s[1], s[2]), 0.0, s, None))
        fertig = set()
        while auf:
            _, c, p, v = heapq.heappop(auf)
            if p in fertig:
                continue
            fertig.add(p)
            von[p] = v
            if p in ziel:
                w = [p]
                while von[w[-1]] is not None:
                    w.append(von[w[-1]])
                return w[::-1]
            l, j, i = p
            for dj, di, d in ((0, 1, 1.0), (0, -1, 1.0), (1, 0, 1.0), (-1, 0, 1.0), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
                a, b = j + dj, i + di
                q = (l, a, b)
                if 0 <= a < ny and 0 <= b < nx and q not in fertig and (erlaubt[l, a, b] or q in ziel):
                    knick = 0.3 if v is not None and v[0] == l and (j - v[1], i - v[2]) != (dj, di) else 0.0
                    k = c + d * kosten_lage[l] + knick + (strafe[l, a, b] if strafe is not None else 0.0)
                    if k < g.get(q, 1e9):
                        g[q] = k
                        heapq.heappush(auf, (k + h(a, b), k, q, p))
            q = (1 - l, j, i)
            if nur is None and via[j, i] and q not in fertig and halb <= 0.6:
                k = c + 12.0
                if k < g.get(q, 1e9):
                    g[q] = k
                    heapq.heappush(auf, (k + h(j, i), k, q, p))
        return None

    def zellen(self, ref, nr):
        """Rasterpunkte auf einem Anschluss, mindestens der nächste."""
        if (ref, nr) in self.inseln:
            return self.inseln[ref, nr]
        x, y, lagen, r, _ = self.ort[ref, nr]
        aus = []
        i0, j0 = round(x / RASTER), round(y / RASTER)
        for j in range(j0 - 2, j0 + 3):
            for i in range(i0 - 2, i0 + 3):
                if math.hypot(i * RASTER - x, j * RASTER - y) < max(0.3, r - 0.25) or (i, j) == (i0, j0):
                    aus += [(l, j, i) for l in lagen]
        return aus

    def strecken(self, netz, weg, luft, halb, hals):
        """Aus Rasterpunkten werden Strecken mit der größten Breite, die überall passt."""
        aus, i = [], 0
        while i < len(weg) - 1:
            if weg[i][0] != weg[i + 1][0]:
                aus += [(netz, l, weg[i][2] * RASTER, weg[i][1] * RASTER, weg[i][2] * RASTER, weg[i][1] * RASTER, VIA / 2) for l in (0, 1)]
                i += 1
                continue
            d = (weg[i + 1][1] - weg[i][1], weg[i + 1][2] - weg[i][2])
            passt = lambda k: min(halb, max(0.25, float(luft[weg[k]])))
            r, j = min(passt(i), passt(i + 1)), i + 1
            while j < len(weg) - 1 and weg[j + 1][0] == weg[j][0] and (weg[j + 1][1] - weg[j][1], weg[j + 1][2] - weg[j][2]) == d and abs(min(passt(j), passt(j + 1)) - r) < 0.15:
                r = min(r, passt(j + 1))
                j += 1
            aus.append((netz, weg[i][0], weg[i][2] * RASTER, weg[i][1] * RASTER, weg[j][2] * RASTER, weg[j][1] * RASTER, r))
            i = j
        return aus

    def verbinde(self, netz, ziele, halb, hals, nur=None, drueber=False, strafe=None):
        """Verbindet alle Anschlüsse eines Netzes zu einem Baum. drueber: darf über fremde Bahnen, die werden danach neu verlegt."""
        fremde = [n for n in self.bahnen if n != netz] if drueber else ()
        luft = self.luft(netz, ohne=fremde)
        fertig, offen = [ziele[0]], list(ziele[1:])
        zellen = set(self.zellen(*ziele[0]))
        neu = []
        for s in self.bahnen.get(netz, []):                         # starke Bahnen desselben Netzes gelten schon als verbunden
            zellen |= self._punkte(s)
        while offen:
            offen.sort(key=lambda z: -min(abs(self.ort[z][0] - self.ort[f][0]) + abs(self.ort[z][1] - self.ort[f][1]) for f in fertig))
            z = offen.pop()
            if set(self.zellen(*z)) & zellen:
                fertig.append(z)
                continue
            w = self.weg(luft, zellen, self.zellen(*z), halb, hals, nur, strafe)
            if w is None:
                return None
            for l, j, i in (w[0], w[-1]):                           # vom Rasterpunkt genau zur Mitte des Anschlusses
                for o in (*fertig, z):
                    x, y, _, r, _ = self.ort[o]
                    if 0.01 < math.hypot(i * RASTER - x, j * RASTER - y) < r + 0.3:
                        neu.append((netz, l, i * RASTER, j * RASTER, x, y, min(halb, hals, r, max(0.25, float(luft[l, j, i])))))
            neu += self.strecken(netz, w, luft, halb, hals)
            zellen |= set(w) | set(self.zellen(*z))
            zellen |= {(1 - l, j, i) for k, (l, j, i) in enumerate(w[:-1]) if w[k + 1][0] != l}
            fertig.append(z)
        return neu

    def _punkte(self, s):
        _, l, x0, y0, x1, y1, r = s
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / RASTER * 1.5))
        return {(l, round((y0 + (y1 - y0) * k / n) / RASTER), round((x0 + (x1 - x0) * k / n) / RASTER)) for k in range(n + 1)}

    def alles(self, laut=True):
        stark = self.brett['stark']
        for n, ziele in stark.items():
            nur = (1,) if n in self.brett['flaechen'] else (0,)
            for z in ziele[1:]:                                     # einen Anschluss nach dem anderen, jeden so breit wie möglich
                for halb, lagen in ((STARK / 2, nur), (STARK / 2, (0, 1)), (1.25, (0, 1))):
                    b = self.verbinde(n, [ziele[0], z], halb, HALS / 2, lagen)
                    if b is not None:
                        break
                else:
                    print(f'  {n}: kein starker Weg')
                    return False
                self.bahnen[n] = self.bahnen.get(n, []) + b
        if not self.erden():
            return False
        fest = {n: list(b) for n, b in self.bahnen.items()}
        ziele = {}
        for (r, nr), (_, _, _, _, n) in self.ort.items():
            if n and n not in self.brett['flaechen']:
                ziele.setdefault(n, []).append((r, nr))
        ziele = {n: sorted(z, key=lambda o: o not in stark.get(n, ())) for n, z in ziele.items() if len(z) > 1}      # starke Anschlüsse zuerst
        spanne = lambda n: max(self.ort[z][0] for z in ziele[n]) - min(self.ort[z][0] for z in ziele[n]) + max(self.ort[z][1] for z in ziele[n]) - min(self.ort[z][1] for z in ziele[n])
        offen = sorted(ziele, key=spanne)
        strafe, runde = np.zeros((2, self.ny, self.nx)), 0
        while offen and runde < 400:
            runde += 1
            n = offen.pop(0)
            neu = self.verbinde(n, ziele[n], DUENN / 2, DUENN / 2)
            if neu is None:                                         # über fremde Bahnen hinweg, und die dann neu
                eigene, self.bahnen = self.bahnen, {k: v for k, v in self.bahnen.items()}
                feste = {k: fest[k] for k in fest}
                alle = self.bahnen
                self.bahnen = {**{k: v for k, v in alle.items() if k not in fest}}
                self.pads += [s for v in feste.values() for s in v]
                neu = self.verbinde(n, ziele[n], DUENN / 2, DUENN / 2, drueber=True, strafe=strafe)
                del self.pads[len(self.pads) - sum(len(v) for v in feste.values()):]
                self.bahnen = eigene
                if neu is None:
                    print(f'  {n}: kein Weg, auch nicht über fremde Bahnen')
                    return False
                punkte = {}
                for s in neu:
                    for l, j, i in self._punkte(s):
                        punkte[l, j, i] = s[6]
                for m in [m for m in self.bahnen if m != n]:
                    if m in fest:
                        rest = self.bahnen[m][len(fest[m]):]
                    else:
                        rest = self.bahnen[m]
                    if any(self._zu_nah(s, q) for s in rest for q in neu):
                        for s in rest:
                            for l, j, i in self._punkte(s):
                                if 0 <= j < self.ny and 0 <= i < self.nx:
                                    strafe[l, max(0, j - 1):j + 2, max(0, i - 1):i + 2] += 0.4
                        if m in fest:
                            self.bahnen[m] = list(fest[m])
                        else:
                            del self.bahnen[m]
                        offen.append(m)
            self.bahnen[n] = self.bahnen.get(n, []) + neu if n in fest else neu
        if laut:
            print(f'  verlegt in {runde} Schritten, offen: {offen or "nichts"}')
        return not offen

    def erden(self):
        """Flache Anschlüsse eines Flächennetzes bekommen eine Durchkontaktierung zur anderen Lage, dort ist die Fläche zusammenhängend."""
        for (ref, nr), (x, y, lagen, r, n) in self.ort.items():
            if n in self.brett['flaechen'] and lagen == (0,):
                luft = self.luft(n)
                jj, ii = np.mgrid[0:self.ny, 0:self.nx]
                gut = (luft[0] >= VIA / 2) & (luft[1] >= VIA / 2) & ~self.kein_loch & (np.hypot(jj * RASTER - y, ii * RASTER - x) > r + VIA / 2 + 0.3)
                nah = np.argsort(np.where(gut, np.hypot(jj * RASTER - y, ii * RASTER - x), 1e9), axis=None)[:60]
                w = self.weg(luft, set(self.zellen(ref, nr)), {(0, *np.unravel_index(k, gut.shape)) for k in nah}, DUENN / 2, DUENN / 2, (0,))
                if w is None:
                    print(f'  {ref} {nr}: keine Durchkontaktierung möglich')
                    return False
                _, j, i = w[-1]
                neu = self.strecken(n, w, luft, DUENN / 2, DUENN / 2) + [(n, l, i * RASTER, j * RASTER, i * RASTER, j * RASTER, VIA / 2) for l in (0, 1)]
                self.bahnen[n] = self.bahnen.get(n, []) + neu
        return True

    def flicken(self, lose):
        """Umringen Bahnen einen Anschluss an der Minusfläche, erreicht ihn die Fläche nicht. Dann bekommt er eine eigene Bahn zum nächsten."""
        neu = False
        for text in {i['description'] for m in lose for i in m['items']}:
            m = re.search(r'ad (\w+) \[(.+?)\] of (\w+)', text)
            if not m or m.group(2) not in self.brett['flaechen']:
                continue
            nr, n, ref = m.groups()
            x, y = self.ort[ref, nr][:2]
            for ziel in sorted((z for z, o in self.ort.items() if o[4] == n and z != (ref, nr)), key=lambda z: math.hypot(self.ort[z][0] - x, self.ort[z][1] - y))[:12]:
                vorher, self.bahnen[n] = self.bahnen.get(n, []), []                 # nicht auf einer alten Bahn enden, die selbst lose sein könnte
                b = self.verbinde(n, [ziel, (ref, nr)], DUENN / 2, DUENN / 2)
                self.bahnen[n] = vorher
                if b and math.hypot(self.ort[ziel][0] - x, self.ort[ziel][1] - y) > 6:
                    self.bahnen[n] = vorher + b
                    print(f'  {ref} {nr}: eigene Bahn nach {ziel[0]} {ziel[1]}')
                    neu = True
                    break
        return neu

    def stutzen(self, meldungen):
        """Kurze Enden, die an keinem Anschluss und keiner anderen Bahn hängen, kommen weg."""
        weg = 0
        for m in meldungen:
            for i in m['items']:
                f = re.match(r'Track \[(.+?)\] .*length ([\d.]+) mm', i['description'])
                if m['type'] == 'track_dangling' and f and float(f.group(2)) < 2:
                    n, x, y = f.group(1), i['pos']['x'], i['pos']['y']
                    gleich = [s for s in self.bahnen[n] if abs(math.hypot(s[4] - s[2], s[5] - s[3]) - float(f.group(2))) < 0.01 and min(math.hypot(s[2] - x, s[3] - y), math.hypot(s[4] - x, s[5] - y)) < 0.02]
                    self.bahnen[n] = [s for s in self.bahnen[n] if s not in gleich[:1]]
                    weg += len(gleich[:1])
        return weg

    def _zu_nah(self, s, q):
        if s[1] != q[1]:
            return False
        noetig = s[6] + q[6] + self.noetig(s[0], q[0])
        n = max(2, int(math.hypot(s[4] - s[2], s[5] - s[3]) / 0.3) + 2)
        t = np.linspace(0, 1, n)
        px, py = s[2] + t * (s[4] - s[2]) - q[2], s[3] + t * (s[5] - s[3]) - q[3]
        dx, dy = q[4] - q[2], q[5] - q[3]
        u = np.clip((px * dx + py * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        return np.hypot(px - u * dx, py - u * dy).min() < noetig - 0.02


def stuecke(strecken):
    """Teilt Strecken in Stücke von 1 mm. Die Ausnahme an den Beinen von D1 gilt so nur für Kupfer, das ganz in ihrem Feld liegt."""
    for n, l, x0, y0, x1, y1, r in strecken:
        k = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0)))
        for i in range(k):
            yield n, l, x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k, x0 + (x1 - x0) * (i + 1) / k, y0 + (y1 - y0) * (i + 1) / k, r


def eintragen(board, netz, v, brett):
    lage, gesetzt = (pcbnew.F_Cu, pcbnew.B_Cu), set()
    beine = brett.get('beine')
    for n, strecken in v.bahnen.items():
        for _, l, x0, y0, x1, y1, r in (stuecke(strecken) if beine and n in beine[:2] else strecken):
            if (x0, y0) == (x1, y1):
                if l == 0 and (x0, y0) not in gesetzt:
                    gesetzt.add((x0, y0))
                    via = pcbnew.PCB_VIA(board)
                    via.SetPosition(pcbnew.VECTOR2I(MM(x0), MM(y0)))
                    via.SetWidth(MM(VIA))
                    via.SetDrill(MM(LOCH))
                    via.SetNet(netz[n])
                    board.Add(via)
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
            t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
            t.SetWidth(MM(round(2 * r, 2)))
            t.SetLayer(lage[l])
            t.SetNet(netz[n])
            board.Add(t)
    w, h = brett['groesse']
    if beine:
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetZoneName('Beine')
        z.SetLayerSet(pcbnew.LSET.AllCuMask(2))
        for art in ('Tracks', 'Vias', 'Pads', 'ZoneFills', 'Footprints'):
            getattr(z, 'SetDoNotAllow' + art)(False)
        z.Outline().NewOutline()
        x0, y0, x1, y1 = beine[2] - 5, beine[3] - 5, beine[4] + 5, beine[5] + 5
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            z.Outline().Append(MM(x), MM(y))
        board.Add(z)
    for n, (_, _, x0, y0, x1, y1) in brett.get('inseln', {}).items():
        z = pcbnew.ZONE(board)
        z.SetLayer(pcbnew.F_Cu)
        z.SetNet(netz[n])
        z.Outline().NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            z.Outline().Append(MM(x), MM(y))
        z.SetAssignedPriority(1)
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        board.Add(z)
    for n, ecken in brett['flaechen'].items():
        for l in lage:                                              # was unter blankem Metall liegt, sparen die Sperrflächen aus
            z = pcbnew.ZONE(board)
            z.SetLayer(l)
            z.SetNet(netz[n])
            z.Outline().NewOutline()
            for x, y in ecken or ((0.6, 0.6), (w - 0.6, 0.6), (w - 0.6, h - 0.6), (0.6, h - 0.6)):
                z.Outline().Append(MM(x), MM(y))
            z.SetLocalClearance(MM(0.4))
            z.SetMinThickness(MM(0.3))
            z.SetThermalReliefGap(MM(0.5))
            z.SetThermalReliefSpokeWidth(MM(0.9))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            board.Add(z)


def regeln(name, brett, pfad):
    """3 mm zwischen den getrennten Gruppen und 2 mm um den Akku als eigene Regeln: Danach füllt und prüft KiCad."""
    aus, namen = ['(version 1)'], lambda w, g: ' || '.join(f"{w}.NetName == '{n}'" for n in sorted(g))
    g = TRENNUNG.get(name, ())
    for i in range(len(g)):
        for j in range(i + 1, len(g)):
            aus.append(f'(rule "getrennt {i} {j}"\n  (condition "({namen("A", g[i])}) && ({namen("B", g[j])})")\n  (constraint clearance (min {TRENN:.0f}mm)))')
    if name in AKKUNETZE:
        a = AKKUNETZE[name]
        fremd = ' && '.join(f"B.NetName != '{n}'" for n in sorted(a))
        aus.append(f'(rule "Akku ohne Sicherung"\n  (condition "({namen("A", a)}) && {fremd}")\n  (constraint clearance (min 2mm)))')
        p, q = brett['beine'][:2]                                   # die letzte passende Regel gilt
        aus.append(f'(rule "Beine von D1"\n  (condition "A.NetName == \'{p}\' && B.NetName == \'{q}\' && A.enclosedByArea(\'Beine\') && B.enclosedByArea(\'Beine\')")\n  (constraint clearance (min 0.3mm)))')
    if g:
        with open(pfad[:-10] + '.kicad_dru', 'w', encoding='utf-8') as f:
            f.write('\n'.join(aus) + '\n')


def erwaermung(v, brett):
    """Verlust und Erwärmung der starken Wege nach IPC-2221 (35 um Kupfer außen), an der schmalsten Stelle, die länger als 3 mm ist."""
    for n, ziele in brett['stark'].items():
        strom = brett['strom'][n]
        s = [(math.hypot(b[4] - b[2], b[5] - b[3]), 2 * b[6]) for b in v.bahnen[n] if b[6] > 0.3 and math.hypot(b[4] - b[2], b[5] - b[3]) > 0]
        ohm = sum(0.0000175 * l / (w * 0.035) for l, w in s)
        schmal = min((w for l, w in s if l > 3), default=min(w for _, w in s))
        warm = (strom / (0.048 * (schmal * 0.035 / 0.000645) ** 0.725)) ** (1 / 0.44)
        print(f'  {n:5s} {strom:3.1f} A: {sum(l for l, _ in s):4.0f} mm, {1000 * ohm:4.1f} mOhm, {strom ** 2 * ohm:5.2f} W, schmalste längere Stelle {schmal:.1f} mm, dort rund {warm:.0f} K wärmer')


def projekt(pfad):
    """Ein Steg je Lage genügt: Die Anschlüsse hängen an den Flächen beider Lagen."""
    p = pfad[:-10] + '.kicad_pro'
    with open(p, encoding='utf-8') as f:
        d = json.load(f)
    d.setdefault('board', {}).setdefault('design_settings', {}).setdefault('rules', {})['min_resolved_spokes'] = 1
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, indent=2)
        f.write('\n')


def akku_messen(name, pfad):
    """Misst den Abstand noch einmal am fertigen Kupfer, unabhängig von den Regeln: Jedes Stück am Akku gegen jedes fremde."""
    board, nah = pcbnew.LoadBoard(pfad), []
    akku, beine = AKKUNETZE[name], BRETT[name]['beine']
    flaechen = [(z, l) for z in board.Zones() if not z.GetIsRuleArea() for l in (pcbnew.F_Cu, pcbnew.B_Cu) if z.IsOnLayer(l)]
    dinge = [d for d in list(board.GetTracks()) + [p for f in board.GetFootprints() for p in f.Pads()]]
    for l in (pcbnew.F_Cu, pcbnew.B_Cu):
        a = [(d.GetNetname(), d.GetPosition(), d.GetEffectiveShape(l)) for d in dinge if d.IsOnLayer(l) and d.GetNetname() in akku]
        b = [(d.GetNetname(), d.GetPosition(), d.GetEffectiveShape(l)) for d in dinge if d.IsOnLayer(l) and d.GetNetname() not in akku]
        b += [(z.GetNetname(), None, z.GetFilledPolysList(l)) for z, m in flaechen if m == l and z.GetNetname() not in akku]
        for n, p, s in a:
            for m, q, t in b:
                if t.Collide(s, MM(1.98)):
                    bei_d1 = {n, m} == set(beine[:2]) and all(beine[2] - 5 < pcbnew.ToMM(o.x) < beine[4] + 5 and beine[3] - 5 < pcbnew.ToMM(o.y) < beine[5] + 5 for o in (p, q))
                    if not bei_d1:
                        nah.append(f'{n} und {m} bei {pcbnew.ToMM(p.x):.1f}, {pcbnew.ToMM(p.y):.1f}')
    if nah:
        sys.exit(f'{NAMEN[name]}: weniger als 2 mm zum Akku: ' + '; '.join(nah[:6]))
    print('  Akku: überall mindestens 2 mm zu allem anderen, außer an den Beinen von D1')


def metall_messen(name, pfad, flaechen):
    """Misst am fertigen Kupfer: Liegt oben unter einem Kühlkörper oder unter der Sicherung etwas Fremdes? Nur Lack läge dazwischen."""
    board, fund = pcbnew.LoadBoard(pfad), []
    voll = [(z.GetNetname(), z.GetFilledPolysList(pcbnew.F_Cu)) for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.F_Cu)]
    bahnen = [(d.GetNetname(), d.GetEffectiveShape(pcbnew.F_Cu)) for d in board.GetTracks() if d.IsOnLayer(pcbnew.F_Cu)]
    for wo, (x0, y0, x1, y1) in flaechen:
        kasten = pcbnew.SHAPE_RECT(pcbnew.VECTOR2I(MM(x0 + 0.3), MM(y0 + 0.3)), MM(x1 - x0 - 0.6), MM(y1 - y0 - 0.6))
        fund += [f'{n or "Kupfer"} unter {wo}' for n, s in voll + bahnen if s.Collide(kasten, 0)]
    if fund:
        sys.exit(f'{NAMEN[name]}: ' + '; '.join(sorted(set(fund))))
    print('  Metall: unter Kühlkörpern und Sicherung liegt oben kein Kupfer')


def bestueckungsplan(name, pfad, teile, brett):
    """Zeichnet, was wohin gelötet wird: Umriss, Name und Wert je Teil, nichts übereinander."""
    w, h = brett['groesse']
    aus = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * 2}mm" height="{h * 2}mm" viewBox="-1 -1 {w + 2} {h + 2}" font-family="Helvetica, Arial, sans-serif" text-anchor="middle">',
           f'<rect x="-1" y="-1" width="{w + 2}" height="{h + 2}" fill="#fff"/><rect width="{w}" height="{h}" rx="0.5" fill="none" stroke="#000" stroke-width="0.25"/>']
    aus += [f'<circle cx="{x}" cy="{y}" r="1.6" fill="none" stroke="#000" stroke-width="0.2"/>' for x, y in brett['loecher'] + brett.get('binder', ())]
    for kk, ref, x, y, grad in kuehlkoerper(brett, teile):
        bx, by = (17.5, 6.5) if grad in (0, 180) else (6.5, 17.5)
        aus.append(f'<rect x="{x - bx:.2f}" y="{y - by:.2f}" width="{2 * bx}" height="{2 * by}" fill="#eef" stroke="#88a" stroke-width="0.2"/>')
        dx, dy = drehen(-12.9, -4.3, grad)
        aus.append(f'<text x="{x + dx:.2f}" y="{y + dy + 0.4:.2f}" font-size="1.3">{kk}</text>')
    for ref, t in teile.items():
        x0, y0, x1, y1 = (v + d for v, d in zip(t.kasten, (0.3, 0.3, -0.3, -0.3)))
        leer = t.t.get('option')
        aus.append(f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" rx="0.4" fill="{"#eee" if leer else "#fff"}" stroke="#000" stroke-width="0.18"{" stroke-dasharray=\"0.8 0.5\"" if leer else ""}/>')
        loch = {p.GetNumber(): pcbnew.ToMM(p.GetSize().x) / 2 for p in laden(t.t['fp']).Pads()}
        aus += [f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{min(1.0, loch[nr]):.2f}" fill="{"#c33" if nr == "1" and len(t.orte) > 2 else "#bbb"}"/>' for nr, x, y, _ in t.orte]
        a = t.orte[0]
        if t.t['fp'].startswith('Diode'):                           # Ring der Diode
            b = t.orte[1]
            f = 0.27
            x, y = a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])
            s = (y1 - y0) / 2 - 0.2 if abs(b[1] - a[1]) > abs(b[2] - a[2]) else (x1 - x0) / 2 - 0.2
            aus.append(f'<path d="M{x:.2f} {y - s:.2f}V{y + s:.2f}" stroke="#000" stroke-width="0.6"/>' if abs(b[1] - a[1]) > abs(b[2] - a[2]) else f'<path d="M{x - s:.2f} {y:.2f}H{x + s:.2f}" stroke="#000" stroke-width="0.6"/>')
        elif 'Elko' in t.t['typ']:
            aus.append(f'<text x="{a[1]:.2f}" y="{a[2] + 0.5:.2f}" font-size="1.6" font-weight="bold">+</text>')
        wert = t.t['wert'].split(' (')[0] if not leer else t.t['wert'] + ', leer'
        breit, hoch = x1 - x0, y1 - y0
        steht = hoch > breit * 1.3
        lang, kurz = (hoch, breit) if steht else (breit, hoch)
        frei = (lang - 3.4 if 'Axial' in t.t['fp'] or t.t['fp'].startswith('Diode') else lang - 0.6)
        # Bei Kondensatoren auch die Spannung: Zwei mit 22 µ sehen sonst gleich aus, und der kleine läge an 42 V. Was nicht passt, steht in der Stückliste
        volt = re.search(r' (\d+ V)\b', t.t['typ']) if t.t['fp'].startswith('Capacitor') else None
        for zeilen in ([[ref, f'{wert} {volt[1]}']] if volt else []) + [[ref, wert], [ref]]:
            if kurz < 4.2 or len(t.orte) == 2 and lang > 2 * kurz:  # eine Zeile zwischen den Anschlüssen
                zeilen = [' '.join(zeilen)]
            g = min(1.5, kurz / (1.25 * len(zeilen)), frei / (0.58 * max(map(len, zeilen))))
            if g >= 0.75:
                break
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if t.t['fp'].startswith('Diode'):
            x, y = x + 0.06 * (t.orte[1][1] - a[1]), y + 0.06 * (t.orte[1][2] - a[2])
        for i, z in enumerate(zeilen):
            v = (i - (len(zeilen) - 1) / 2) * 1.2 * g + 0.35 * g
            ort = f'x="{x + v:.2f}" y="{y:.2f}" transform="rotate(-90 {x + v:.2f} {y:.2f})"' if steht else f'x="{x:.2f}" y="{y + v:.2f}"'
            # Der weiße Rand als eigener Text darunter: Nur Browser kennen paint-order, in LibreOffice fehlte sonst jede Schrift
            aus += [f'<text {ort} font-size="{g:.2f}" stroke="#fff" stroke-width="{0.28 * g:.2f}">{z}</text>', f'<text {ort} font-size="{g:.2f}">{z}</text>']
    with open(pfad, 'w', encoding='utf-8') as f:
        f.write('\n'.join(aus) + '\n</svg>\n')


def fertigung(name, pfad, teile):
    """Gerber- und Bohrdaten als zip, dazu der Bestückungsplan mit den Werten und ein Bild."""
    fertig, kurz = os.path.join(HIER, 'fertigung'), os.path.basename(pfad)[:-10]
    os.makedirs(fertig, exist_ok=True)
    with tempfile.TemporaryDirectory() as o:
        ruf = lambda *a: subprocess.run(['kicad-cli', 'pcb', *a], capture_output=True, text=True, check=True)
        ruf('export', 'gerbers', '--layers', 'F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts', '-o', o + '/', pfad)
        ruf('export', 'drill', '--excellon-separate-th', '-o', o + '/', pfad)            # Löcher ohne Kupfer in einer eigenen Datei
        with zipfile.ZipFile(os.path.join(fertig, kurz + '.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
            for d in sorted(os.listdir(o)):
                z.write(os.path.join(o, d), d)
    bestueckungsplan(name, os.path.join(HIER, 'plaene', kurz + '_bestueckung.svg'), teile, BRETT[name])
    w, h = BRETT[name]['groesse']
    ruf('render', '--side', 'top', '--zoom', '1.45' if w / h > 1.45 else '1.12' if w / h > 1.1 else '1.0', '-w', '1400', '-h', str(int(1400 * h / w)), '-o', os.path.join(HIER, 'plaene', kurz + '_platine.png'), pfad)


def gleich_wie_der_plan(name, pfad):
    """Vergleicht jeden Anschluss der Platine mit dem Schaltplan, den kicad_plan.py daneben gelegt hat. Freie Anschlüsse zählen nicht."""
    with tempfile.TemporaryDirectory() as o:
        subprocess.run(['kicad-cli', 'pcb', 'drc', '--schematic-parity', '--format', 'json', '--severity-all', '-o', o + '/p.json', pfad], capture_output=True, text=True, check=True)
        with open(o + '/p.json', encoding='utf-8') as f:
            m = [x for x in json.load(f)['schematic_parity'] if x['type'] not in ('footprint_symbol_field_mismatch', 'extra_footprint') and 'unconnected-' not in x['description']]
    if m:
        sys.exit(f'{NAMEN[name]}: Platine und Schaltplan weichen ab: ' + '; '.join(x['description'] for x in m[:5]))
    print('  Platine und Schaltplan stimmen in jedem Anschluss überein')


def pruefen(pfad):
    """Die Prüfung von KiCad. Gibt die Meldungen nach Art zurück."""
    aus = pfad[:-10] + '_drc.json'
    with tempfile.TemporaryDirectory() as o:                        # eine eigene Einstellung, in der KiCad seine Büchereien kennt
        os.makedirs(o + '/10.0')
        shutil.copy('/usr/share/kicad/template/fp-lib-table', o + '/10.0/fp-lib-table')
        umgebung = dict(os.environ, KICAD_CONFIG_HOME=o, KICAD10_FOOTPRINT_DIR=BUECHEREI)
        # Zweimal: Erst der zweite Durchgang sieht die Flächen so, wie sie gespeichert sind
        for dazu in (('--refill-zones', '--save-board'), ()):
            subprocess.run(['kicad-cli', 'pcb', 'drc', *dazu, '--format', 'json', '--severity-all', '-o', aus, pfad], capture_output=True, text=True, check=True, env=umgebung)
    with open(aus, encoding='utf-8') as f:
        d = json.load(f)
    os.remove(aus)
    return d


if __name__ == '__main__':
    eigene_buecherei()
    for wunsch in sys.argv[1:] or list(BRETT):
        name, *saaten = wunsch.split(':')
        brett, saaten = BRETT[name], [int(s) for s in saaten] or list(range(1, 13))
        pfad = os.path.join(HIER, 'kicad', f'homemy_{NAMEN[name].lower()}.kicad_pcb')
        with Pool() as pool:
            lagen = pool.starmap(legen, [(name, brett, saat) for saat in saaten])
        for saat, (teile, laenge, rest) in sorted(zip(saaten, lagen), key=lambda l: l[1][1]):
            print(f'{NAMEN[name]}, Saat {saat}: Wege zusammen {laenge:.0f} mm, Überschneidung {rest:.1f}', flush=True)
            if rest > 0:
                continue
            board, netz = brett_bauen(name, brett, teile)
            v = Verleger(name, brett, board, metall(brett, teile))
            if not v.alles():
                continue
            for _ in range(5):
                eintragen(board, netz, v, brett)
                beschriften(board, name, brett, teile)
                board.Save(pfad)
                regeln(name, brett, pfad)
                projekt(pfad)
                d = pruefen(pfad)
                if not (v.flicken(d['unconnected_items']) if d['unconnected_items'] else v.stutzen(d['violations'])):
                    break
                board, netz = brett_bauen(name, brett, teile)
            arten = {}
            for m in d['violations'] + d['unconnected_items']:
                arten[m['type'], m['severity']] = arten.get((m['type'], m['severity']), 0) + 1
            print('  Prüfung von KiCad:', arten or 'nichts gefunden', flush=True)
            if not d['unconnected_items'] and not any(m['severity'] == 'error' for m in d['violations']):
                break
        else:
            sys.exit(f'{NAMEN[name]}: keine Anordnung ohne Fehler gefunden')
        erwaermung(v, brett)
        gleich_wie_der_plan(name, pfad)
        if name in AKKUNETZE:
            akku_messen(name, pfad)
        metall_messen(name, pfad, metall(brett, teile))
        fertigung(name, pfad, teile)
        for d in os.listdir(os.path.dirname(pfad)):                 # Ansichtseinstellungen und Sicherungen von KiCad
            if d.startswith(os.path.basename(pfad)[:-10]) and (d.endswith('.kicad_prl') or 'kicad-save' in d):
                os.remove(os.path.join(os.path.dirname(pfad), d))
