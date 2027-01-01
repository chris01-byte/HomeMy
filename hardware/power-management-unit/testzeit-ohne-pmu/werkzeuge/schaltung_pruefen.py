#!/usr/bin/env python3
"""Prüft die Schaltung für die Testzeit ohne PMU (../README.md) mit dem Rechner, ohne Hardware.

Aufruf:  python3 schaltung_pruefen.py [--bericht <datei.json>]      (numpy; wenige Sekunden)

1. Ablauf: einschalten, Räder aus, Not-Halt, wieder lösen. Was hat danach Strom, was zeigen die Lampen?
2. Einzelfehler: jeder Kontakt klebt oder schließt nicht, jede Leitung ist unterbrochen, je zwei Steuerleitungen berühren sich.
   Nimmt der Not-Halt den Motoren dann noch den Strom? Fällt der Fehler bei der täglichen Probe auf?
3. Vorladen: Zeit, Ströme und Spannungssprung beim Einschalten, vom leeren bis zum vollen Akku, mit warmen und kalten Spulen.
4. Zeitverlauf mit Spulen und Kondensatoren: sehr kurzes Antippen, Prellen, zwei Tasten zugleich. Zieht nichts von selbst wieder an?
5. Leitungen: Passt der Automat zum Querschnitt?

Rückgabewert 0 nur, wenn jede Erwartung eintrifft. Rechenwerte, keine Messung.
"""
import argparse
import copy
import itertools
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

# ---- Werte -------------------------------------------------------------------------------------------------------------------------
SPULE_K, SPULE_KA, R_VOR, R_LAMPE = 216.0, 2000.0, 4.7, 1000.0    # SW60B 36 V/6 W; Finder 40.52.9.036; Vorladen; vor den Lampen
AN_K, AB_K = 23.8, 6.0                                         # SW60: zieht spätestens bei 66 % an, fällt bei 10 bis 25 % ab (Datenblatt)
AN_KA, AB_KA = 26.3, 3.6                                       # Finder 40, 36 V: zieht spätestens bei 26,3 V an (Datenblatt)
R_ENTLADE = 220.0                                              # leert M+ und D+, sobald das Hilfsrelais abgefallen ist
R_AKKU = 0.08                                                  # Akku, Kabel, Hauptschalter; im Projekt mit 0,06 bis 0,10 Ohm angenommen
AUTOMAT = {'F0': 40, 'F1': 10, 'F2': 6, 'F3': 25, 'F4': 25, 'F5': 6, 'F6': 10, 'F7': 10, 'F8': 6}
LEITER, KURZ = 1e-3, 1e-2                                      # Ohm
AUS_V = 5.0                                                    # darunter gilt ein Abgang als stromlos

# Name: (Knoten, Knoten, Widerstand, Art). Art: f fest, k Taster, s Schütz- oder Relaiskontakt, o Ruhekontakt des Relais, a Automat,
# d Diode (leitet vom ersten zum zweiten).
# Knoten: 1 bis 18 Klemmen, 19 und 20 Drähte ohne Klemme, 0a und 0b Minus der Steuerung von K1 und K2, MINUS Minusschiene, B+ Akku, M+ Motoren, D+ Räder und Lift, C1 bis C3 innen in den Tastern.
# Taster: S0 Not-Halt am Kasten, S1 Motoren ein, S2 Räder ein, S3 Not-Halt in der Hand, S4 Räder aus in der Hand.
TEILE = {
    'F0': ('AKKU', 'B+', R_AKKU, 'a'), 'F1': ('B+', 'PC', LEITER, 'a'), 'F2': ('B+', '1', LEITER, 'a'),
    'K1': ('B+', 'M+', LEITER, 's'), 'F3': ('M+', 'ARM_L', LEITER, 'a'), 'F4': ('M+', 'ARM_R', LEITER, 'a'), 'F5': ('M+', '5', LEITER, 'a'),
    'K2': ('M+', 'D+', LEITER, 's'), 'F6': ('D+', 'RAEDER', LEITER, 'a'), 'F7': ('D+', 'LIFT', LEITER, 'a'), 'F8': ('D+', '11', LEITER, 'a'),
    # K1. Der Not-Halt am Kasten unterbricht als Erster hinter dem Automaten und als Letzter vor der Spule.
    'S0.1': ('1', '2', LEITER, 'k'), 'S3.1': ('2', '3', LEITER, 'k'), 'S1.1': ('3', 'C1', LEITER, 'k'), 'S1.3': ('C1', '4', LEITER, 'k'), 'R1': ('4', 'M+', R_VOR, 'f'),
    'S1.2': ('5', '6', LEITER, 'k'), 'D1': ('6', '7', LEITER, 'd'), 'KA1': ('3', '7', LEITER, 's'),
    'S3.2': ('7', '8', LEITER, 'k'), 'S0.2': ('8', '9', LEITER, 'k'), 'K1.Spule': ('9', '0a', SPULE_K, 'f'), 'KA1.Spule': ('9', '0a', SPULE_KA, 'f'),
    # K2 hängt hinter K1; dazu je ein Öffner beider Not-Halte und „Räder aus“
    'S2.1': ('5', 'C2', LEITER, 'k'), 'S2.3': ('C2', '10', LEITER, 'k'), 'R2': ('10', 'D+', R_VOR, 'f'),
    'S2.2': ('11', '12', LEITER, 'k'), 'D2': ('12', '13', LEITER, 'd'), 'KA2': ('5', '13', LEITER, 's'),
    'S3.3': ('13', 'C3', LEITER, 'k'), 'S4.1': ('C3', '14', LEITER, 'k'), 'S0.3': ('14', '15', LEITER, 'k'), 'BR': ('15', '16', LEITER, 'f'),
    'K2.Spule': ('16', '0b', SPULE_K, 'f'), 'KA2.Spule': ('16', '0b', SPULE_KA, 'f'),
    # Lampen: eigener Abgriff mit Widerstand, unabhängig von jedem Automaten
    'R5': ('M+', '17', R_LAMPE, 'f'), 'H1': ('17', '0a', 1000.0, 'f'), 'R6': ('D+', '18', R_LAMPE, 'f'), 'H2': ('18', '0b', 1000.0, 'f'),
    # Entladen: Ruhekontakt des Hilfsrelais. So verlieren die Geräte ihren Strom in Sekunden, und die Software merkt es.
    'R7': ('M+', '19', R_ENTLADE, 'f'), 'KA1.2': ('19', '0a', LEITER, 'o'), 'R8': ('D+', '20', R_ENTLADE, 'f'), 'KA2.2': ('20', '0b', LEITER, 'o'),
    'W0a': ('0a', 'MINUS', LEITER, 'f'), 'W0b': ('0b', 'MINUS', LEITER, 'f'),          # je ein eigener Draht zur Minusschiene
    'Last_PC': ('PC', 'MINUS', 25.0, 'f'), 'Last_ARM_L': ('ARM_L', 'MINUS', 150.0, 'f'), 'Last_ARM_R': ('ARM_R', 'MINUS', 150.0, 'f'),
    'Last_RAEDER': ('RAEDER', 'MINUS', 120.0, 'f'), 'Last_LIFT': ('LIFT', 'MINUS', 300.0, 'f'),
}
RELAIS = ('K1', 'KA1', 'K2', 'KA2')
# Schwellen von Schütz und Hilfsrelais in Volt: Anzug, Abfall. Die Datenblätter nennen nur Grenzen, also wird an den Grenzen gerechnet.
MITTEL = (AN_K, AB_K, AN_KA, AB_KA)
GRENZEN = [(a_k, b_k, a_r, b_r) for a_k, a_r in ((18.0, 18.0), (AN_K, AN_KA)) for b_k, b_r in ((3.6, 3.6), (9.0, 12.0))]
HANDKABEL = ['2', '3', '13', '8', '7', '14']                   # die sechs äußeren Adern zum Handtaster, so wie sie im Kreis liegen: 2 und 8 gegenüber
MITTE = 'MINUS'                                                # die Ader in der Mitte liegt an der Minusschiene
DICK = {'B+', 'M+', 'D+', 'MINUS'}
STEUER = [str(i) for i in range(1, 21)] + ['0a', '0b', 'C1', 'C2', 'C3', 'B+', 'M+', 'D+', 'MINUS']
EIGENER_SCHLAUCH = {'1', '2', '8', '9', 'B+'}                # Regel für den Aufbau: diese Leitungen liegen einzeln und berühren keine andere Steuerleitung


class Netz:
    """Gleichstromnetz mit Kontakten, Spulen und Automaten; löst so lange, bis kein Kontakt mehr umschaltet."""

    def __init__(self, akku=38.0, fehler=None, teile=TEILE, schwellen=MITTEL):
        an_k, ab_k, an_r, ab_r = schwellen
        self.an, self.ab = ({r: (b if 'A' in r else a) for r in RELAIS} for a, b in ((an_k, an_r), (ab_k, ab_r)))
        self.u, self.fehler, self.taster, self.teile = akku, fehler or {}, set(), teile
        self.nr = {k: i for i, k in enumerate(sorted({k for a, b, *_ in teile.values() for k in (a, b)} - {'MINUS', 'AKKU'}))}
        self.zu = {r: False for r in RELAIS}
        self.raus, self.v, self.ueberlast = set(), {}, set()
        self.diode = {n: True for n, x in teile.items() if x[3] == 'd'}

    def _leitet(self, n):
        f = self.fehler.get(n)
        if f is not None:
            return f == 'zu'
        if n in self.raus:
            return False
        if self.teile[n][3] == 'k':
            s = n.split('.')[0]
            return (s in self.taster) == (s in ('S1', 'S2'))            # S1 und S2 schließen beim Drücken, die anderen öffnen
        if self.teile[n][3] == 'o':
            return not self.zu[n.split('.')[0]]
        return self.diode[n] if n in self.diode else self.zu.get(n, True)

    def _loese(self):
        NR = self.nr
        g, q = np.zeros((len(NR), len(NR))), np.zeros(len(NR))
        g[np.diag_indices_from(g)] = 1e-9
        aeste = [(n, a, b, r) for n, (a, b, r, _) in self.teile.items() if self._leitet(n)]
        if 'schluss' in self.fehler:
            k = self.fehler['schluss']
            aeste += [('schluss', a, b, KURZ) for a, b in zip(k, k[1:])]
        for _, a, b, r in aeste:
            for x, y in ((a, b), (b, a)):
                if x in NR:
                    g[NR[x], NR[x]] += 1 / r
                    if y in NR:
                        g[NR[x], NR[y]] -= 1 / r
                    elif y == 'AKKU':
                        q[NR[x]] += self.u / r
        v = np.linalg.solve(g, q)
        self.v = {k: float(v[i]) for k, i in NR.items()} | {'MINUS': 0.0, 'AKKU': self.u}
        return {n: abs(self.v[a] - self.v[b]) / r for n, a, b, r in aeste}

    def beruhigen(self):
        self.diodenwechsel = 0
        for _ in range(400):
            i = self._loese()
            neu = {f for f, n in AUTOMAT.items() if i.get(f, 0) > 5 * n}            # B-Automat trennt ab drei- bis fünffachem Strom sofort
            if neu - self.raus:
                self.raus |= neu
                continue
            self.ueberlast = {f for f, n in AUTOMAT.items() if i.get(f, 0) > 1.45 * n}
            # Dioden: sperrt, wenn der Strom rückwärts liefe; leitet, wenn vorn mehr Spannung liegt als hinten
            kippt = [n for n, an in self.diode.items() if (self.v[self.teile[n][0]] < self.v[self.teile[n][1]] - 1e-9 if an else self.v[self.teile[n][0]] > self.v[self.teile[n][1]] + 1e-6)]
            if kippt and self.diodenwechsel < 200:
                self.diodenwechsel += 1
                self.diode[kippt[0]] = not self.diode[kippt[0]]
                continue
            vorher = dict(self.zu)
            for r in RELAIS:
                plus, minus = self.teile[f'{r}.Spule'][:2]
                u = self.v[plus] - self.v[minus] if self._leitet(f'{r}.Spule') else 0.0
                self.zu[r] = u >= self.an[r] if not self.zu[r] else u > self.ab[r]
            if self.zu == vorher:
                return self
        raise RuntimeError('kommt nicht zur Ruhe')

    def druecken(self, *t):
        self.taster |= set(t)
        return self.beruhigen()

    def loslassen(self, *t):
        self.taster -= set(t)
        return self.beruhigen()

    def bild(self):
        return {'arme': max(self.v['ARM_L'], self.v['ARM_R']) > AUS_V, 'raeder': self.v['RAEDER'] > AUS_V, 'lift': self.v['LIFT'] > AUS_V,
                'lampe1': self._leitet('H1') and self.v['17'] - self.v['0a'] > 3, 'lampe2': self._leitet('H2') and self.v['18'] - self.v['0b'] > 3, 'rechner': self.v['PC'] > 20}


AUS = 'R'                                                      # nur der Rechner hat Strom
ALLES = 'RA1DL2'
SOLL = [  # die tägliche Probe aus ../README.md: Schritt, drücken, loslassen, danach erwartet (R Rechner, A Arme, D Räder, L Lift, 1 und 2 Lampen)
    ('Hauptschalter ein', (), (), AUS), ('nur Räder ein', ('S2',), ('S2',), AUS), ('Motoren ein', ('S1',), ('S1',), 'RA1'), ('Räder ein', ('S2',), ('S2',), ALLES),
    ('Räder aus gedrückt', ('S4',), (), 'RA1'), ('Räder aus losgelassen', (), ('S4',), 'RA1'), ('Räder wieder ein', ('S2',), ('S2',), ALLES),
    ('Not-Halt am Kasten', ('S0',), (), AUS), ('gedrückt, dazu Motoren ein', ('S1',), ('S1',), AUS), ('gedrückt, dazu Räder ein', ('S2',), ('S2',), AUS),
    ('Kasten gelöst', (), ('S0',), AUS), ('Motoren ein zum zweiten', ('S1',), ('S1',), 'RA1'), ('Räder ein zum zweiten', ('S2',), ('S2',), ALLES),
    ('Not-Halt in der Hand', ('S3',), (), AUS), ('Hand gedrückt, dazu Motoren ein', ('S1',), ('S1',), AUS), ('Hand gelöst', (), ('S3',), AUS),
    ('Motoren ein zum dritten', ('S1',), ('S1',), 'RA1'), ('Räder ein zum dritten', ('S2',), ('S2',), ALLES)]


def erwartet(s):
    return {'rechner': 'R' in s, 'arme': 'A' in s, 'lampe1': '1' in s, 'raeder': 'D' in s, 'lift': 'L' in s, 'lampe2': '2' in s}


def ablauf(akku=38.0, fehler=None, teile=TEILE, schwellen=MITTEL):
    n, aus = Netz(akku, fehler, teile, schwellen), []
    n.beruhigen()
    for name, druck, los, soll in SOLL:
        if druck:
            n.druecken(*druck)
        waehrend = n.bild()
        if los:
            n.loslassen(*los)
        aus.append((name, n.bild(), erwartet(soll), waehrend))
    return aus, n


def fehlerliste():
    for n, (*_, art) in TEILE.items():
        if n.startswith('Last') or n == 'F0':
            continue
        if art in 'ksdo':
            yield f'{n} klebt (bleibt zu)', {n: 'zu'}
        yield f'{n} unterbrochen', {n: 'auf'}
    for a, b in itertools.combinations(STEUER, 2):
        if {a, b} <= DICK or {a, b} <= {'0a', '0b', 'MINUS'}:
            continue                                          # dicke Leitungen untereinander: Aufbau, kein Steuerkabel
        yield f'{a} berührt {b}', {'schluss': (a, b)}


def einzelfehler(satz=(38.0, MITTEL)):
    liste = []
    for name, f in fehlerliste():
        try:
            schritte, n = ablauf(satz[0], f, TEILE, satz[1])
        except RuntimeError as e:
            liste.append({'fehler': name, 'ergebnis': str(e)})
            continue
        d = {s: (ist, soll, w) for s, ist, soll, w in schritte}
        nh, hand = d['Not-Halt am Kasten'][0], d['Not-Halt in der Hand'][0]
        gedrueckt = [d[s][2] for s in ('gedrückt, dazu Motoren ein', 'gedrückt, dazu Räder ein', 'Hand gedrückt, dazu Motoren ein')]
        folge = [d[s][0] for s in ('Kasten gelöst', 'Hand gelöst')]
        lampen = any((ist['lampe1'], ist['lampe2']) != (soll['lampe1'], soll['lampe2']) for _, ist, soll, _ in schritte)
        lampen |= any(w['lampe1'] or w['lampe2'] for s, _, _, w in schritte if 'gedrückt, dazu' in s)      # Starttaster bei gedrücktem Not-Halt: bleibt dunkel
        motoren = any(any(ist[k] != soll[k] for k in ('arme', 'raeder', 'lift')) for _, ist, soll, _ in schritte)
        liste.append({'fehler': name, 'not_halt_arme_aus': not nh['arme'], 'not_halt_raeder_aus': not (nh['raeder'] or nh['lift']),
                      'aus_auch_mit_starttaster': not any(x['arme'] or x['raeder'] or x['lift'] for x in gedrueckt),
                      'hand_arme_aus': not hand['arme'], 'hand_raeder_aus': not (hand['raeder'] or hand['lift']),
                      'bleibt_aus_nach_loesen': not any(x['arme'] or x['raeder'] for x in folge),
                      'raeder_aus_wirkt': not d['Räder aus gedrückt'][0]['raeder'],
                      'probe_zeigt_es': lampen or motoren or bool(n.raus), 'automat': sorted(n.raus | n.ueberlast)})
    return liste


FAELLE = [(38.0, MITTEL)] + [(u, g) for u in (33.0, 42.0) for g in GRENZEN]


def zusammen(listen):
    """Je Fehler das schlechteste Ergebnis aus allen Akkuspannungen und Schwellen. Kondensatoren sind hier nicht dabei, siehe Zeitverlauf."""
    aus = []
    for zeilen in zip(*listen):
        gut = {k: all(z.get(k, False) for z in zeilen) for k in zeilen[0] if isinstance(zeilen[0][k], bool)} if not any('ergebnis' in z for z in zeilen) else {}
        sicher = ('not_halt_arme_aus', 'not_halt_raeder_aus', 'bleibt_aus_nach_loesen')
        aus.append({'fehler': zeilen[0]['fehler'], 'unruhig': any('ergebnis' in z for z in zeilen),
                    'gefahr_unbemerkt': any('ergebnis' not in z and not all(z[k] for k in sicher) and not z['probe_zeigt_es'] for z in zeilen)} | gut)
    return aus


def handkabel():
    """Kabel zum Handtaster: je zwei Adern berühren sich, das Kabel ist gequetscht (zwei bis sechs benachbarte Adern, mit oder ohne die mittlere) oder ab.
    Welcher Not-Halt wirkt dann noch?"""
    ring = [[HANDKABEL[(i + k) % 6] for k in range(n)] for n in range(2, 7) for i in range(6 if n < 6 else 1)]
    paare = [list(p) for p in itertools.combinations(HANDKABEL + [MITTE], 2)]
    gequetscht = [x + m for x in ring for m in ([], [MITTE])]
    kasten, hand = [], []
    for schluss in paare + gequetscht:
        try:
            d = {s: ist for s, ist, *_ in ablauf(38.0, {'schluss': schluss})[0]}
        except RuntimeError:
            d = None
        for liste, schritt in ((kasten, 'Not-Halt am Kasten'), (hand, 'Not-Halt in der Hand')):
            if d is None or any(d[schritt][k] for k in ('arme', 'raeder', 'lift')):
                liste.append('-'.join(schluss))
    ab = ablauf(38.0, {'S3.1': 'auf', 'S3.2': 'auf', 'S3.3': 'auf'})[0]
    return {'faelle': len(paare + gequetscht), 'kasten_gestoert_durch': kasten, 'hand_gestoert_durch': sorted(set(hand), key=lambda x: (len(x), x)), 'kabel_ab_heisst_aus': not any(ist['arme'] or ist['raeder'] for _, ist, *_ in ab)}


def halter_ab():
    """Der Halter mit allen Kontakten löst sich vom roten Kopf: Gewöhnliche Öffner bleiben dann zu. Der selbstüberwachende (S0.1, S3.1) öffnet."""
    aus = {}
    for s in ('S0', 'S3'):
        for art, erster in (('gewöhnlich', 'zu'), ('selbstüberwachend', 'auf')):
            b = ablauf(38.0, {f'{s}.1': erster, f'{s}.2': 'zu', f'{s}.3': 'zu'})[0]
            d = {n: ist for n, ist, *_ in b}['Not-Halt am Kasten' if s == 'S0' else 'Not-Halt in der Hand']
            aus[f'{s} {art}'] = not (d['arme'] or d['raeder'] or d['lift'])
    return aus


def widerstand(a, b, taster=(), fehler=None):
    """Ohm zwischen zwei Punkten, alles stromlos, Automaten aus, Verbraucher ab; Dioden und LED-Lampen gelten als offen."""
    n = Netz(0.0, {k: 'auf' for k in TEILE if k in AUTOMAT or k.startswith(('Last', 'H')) or k in RELAIS or TEILE[k][3] == 'd'} | (fehler or {}))
    n.taster = set(taster)
    nr = n.nr
    g = np.zeros((len(nr), len(nr)))
    g[np.diag_indices_from(g)] = 1e-9
    for k, (x, y, r, _) in TEILE.items():
        if n._leitet(k):
            for u, v in ((x, y), (y, x)):
                if u in nr:
                    g[nr[u], nr[u]] += 1 / r
                    if v in nr:
                        g[nr[u], nr[v]] -= 1 / r
    q = np.zeros(len(nr))
    for k, s in ((a, 1.0), (b, -1.0)):
        if k in nr:
            q[nr[k]] += s
    v = np.linalg.solve(g, q)
    return float((v[nr[a]] if a in nr else 0.0) - (v[nr[b]] if b in nr else 0.0))


MESSLISTE = [  # Punkt, Punkt, gedrückt, Soll in Ohm (None: kein Durchgang)
    ('B+', 'M+', (), None), ('M+', 'D+', (), 2 * R_ENTLADE), ('B+', 'MINUS', (), None), ('0a', 'MINUS', (), 0), ('0b', 'MINUS', (), 0),
    ('1', '2', (), 0), ('1', '2', ('S0',), None), ('2', '3', (), 0), ('2', '3', ('S3',), None),
    ('7', '8', (), 0), ('7', '8', ('S3',), None), ('8', '9', (), 0), ('8', '9', ('S0',), None),
    ('13', '14', (), 0), ('13', '14', ('S3',), None), ('13', '14', ('S4',), None), ('14', '15', (), 0), ('14', '15', ('S0',), None), ('15', '16', (), 0),
    ('3', '4', (), None), ('3', '4', ('S1',), 0), ('5', '6', (), None), ('5', '6', ('S1',), 0),
    ('5', '10', (), None), ('5', '10', ('S2',), 0), ('11', '12', (), None), ('11', '12', ('S2',), 0),
    ('3', 'C1', (), None), ('C1', '4', (), None), ('5', 'C2', (), None), ('C2', '10', (), None),           # zwei Kontakte in Reihe: nur einzeln messbar
    ('4', 'M+', (), R_VOR), ('10', 'D+', (), R_VOR), ('9', '0a', (), 195), ('16', '0b', (), 195), ('17', 'M+', (), R_LAMPE), ('18', 'D+', (), R_LAMPE),
    ('M+', '0a', (), R_ENTLADE), ('D+', '0b', (), R_ENTLADE)]


def messliste(fehler=None):
    aus = []
    for a, b, taster, soll in MESSLISTE:
        r = widerstand(a, b, taster, fehler)
        gut = r > 1500 if soll is None else abs(r - soll) <= max(0.1, 0.02 * soll)
        aus.append({'von': a, 'nach': b, 'gedrueckt': list(taster), 'soll': soll, 'gerechnet': round(min(r, 1e6), 2), 'passt': gut})
    return aus


# ---- Zeitverlauf ---------------------------------------------------------------------------------------------------------------------
def vorladen(akku, c, last_w, warm, anzug, r_quelle=0.10, traege=0.015, kurz_ohm=None, t_ende=0.5):
    """Taster „ein“ gedrückt: Der Bus lädt über den Vorladewiderstand, bis das Schütz anzieht. Seine Spule hängt am selben Bus."""
    rs = SPULE_K * (1.25 if warm else 1.0)                    # warme Spule: 25 % mehr Widerstand, also auch 25 % höhere Anzugsspannung
    schwelle = anzug * 36 * (1.25 if warm else 1.0)
    dt, u, t, joule, k_t, i_max, r = 2e-5, 0.0, 0.0, 0.0, None, 0.0, R_VOR + r_quelle
    while t < t_ende:
        i_last = 0.0 if u < 12 else min(last_w / u, 5.0)      # Elektronik der Motoren: feste Leistung ab rund 12 V
        g = 1 / r + 1 / (R_LAMPE + 1000) + 1 / R_ENTLADE + 1 / rs + (1 / kurz_ohm if kurz_ohm else 0.0)
        u = (u + dt / c * (akku / r - i_last)) / (1 + dt / c * g)
        i = (akku - u) / r
        joule, i_max, t = joule + i * i * R_VOR * dt, max(i_max, i), t + dt
        if k_t is None and u - 0.8 >= schwelle:                   # 0,8 V an der Diode
            k_t = t + traege
        if k_t is not None and t >= k_t:
            return {'zu': True, 'zeit_ms': t * 1e3, 'sprung_v': akku - u, 'stoss_a': (akku - u) / (r_quelle + 0.045), 'taster_a': i_max, 'r_joule': joule}
    return {'zu': False, 'zeit_ms': None, 'sprung_v': akku - u, 'stoss_a': 0.0, 'taster_a': i_max, 'r_joule': joule}


def einschalten():
    """Busse: M+ mit 0 bis 12 Armmotoren (gemessen 286 µF je RS02, 72 µF je RS00), D+ mit zwei ESS23 (202 µF) und Lift-Wandler (nicht gemessen; angenommen bis 4,7 mF, dazu 20 % Toleranz)."""
    busse = {'M+ ohne Arme': 20e-6, 'M+ ein Arm': 1.29e-3, 'M+ beide Arme': 2.58e-3, 'D+ Räder': 0.405e-3, 'D+ Räder und Lift': 6.0e-3}
    zeilen = []
    for (name, c), akku, last, warm, anzug in itertools.product(busse.items(), (33.0, 35.0, 38.0, 42.0), (0.0, 12.0, 18.0), (False, True), (0.5, 0.66)):
        for r_q, traege in ((0.10, 0.015), (0.06, 0.008)):           # schwache Quelle und träges Schütz; starke Quelle und flinkes Schütz
            zeilen.append({'bus': name, 'akku': akku, 'last_w': last, 'warm': warm, 'anzug': anzug, 'r_quelle': r_q} | vorladen(akku, c, last, warm, anzug, r_q, traege))
    kurz = [vorladen(a, c, 0.0, False, 0.5, kurz_ohm=r) for a in (33.0, 42.0) for c in busse.values() for r in (0.01, 0.1, 1.0, 3.0)]
    return zeilen, kurz


class Lauf:
    """Zeitverlauf mit Kondensatoren, Spulen und der Trägheit der Anker. Tasten: wer wann gedrückt ist. Schritt 50 µs."""
    SPULEN = {'K1': (SPULE_K, 1.5, 0.66, 0.15), 'K2': (SPULE_K, 1.5, 0.66, 0.15), 'KA1': (SPULE_KA, 8.0, 0.73, 0.1), 'KA2': (SPULE_KA, 8.0, 0.73, 0.1)}   # Ohm, Henry, Anzug, Abfall (Anteil von 36 V)

    def __init__(self, akku, c_m, c_d, last_m, last_d, flink):
        self.u, self.cm, self.cd, self.pm, self.pd = akku, c_m, c_d, last_m, last_d
        self.vm = self.vd = self.t = 0.0
        self.i = dict.fromkeys(self.SPULEN, 0.0)
        self.zu = dict.fromkeys(self.SPULEN, False)
        self.seit = dict.fromkeys(self.SPULEN, None)
        an, ab = ((0.008, 0.004), (0.003, 0.002))[::1 if not flink else -1]        # wer zuerst schaltet, Schütz oder Hilfsrelais, soll egal sein
        self.traege = {k: (an if k in ('K1', 'K2') else ab) for k in self.SPULEN}
        self.ereignis = []

    def schritt(self, tasten, dt=5e-5):
        s0, s1, s2, s3, s4 = (x in tasten for x in ('S0', 'S1', 'S2', 'S3', 'S4'))
        n3 = self.u if not (s0 or s3) else None
        # Spulenknoten: höchste Quelle gewinnt, hinter der Diode 0,8 V weniger
        q7 = [q for q in (n3 if self.zu['KA1'] else None, self.vm - 0.8 if s1 else None) if q is not None]
        q13 = [q for q in (self.vm if self.zu['KA2'] else None, self.vd - 0.8 if s2 else None) if q is not None]
        v9 = max(q7) if q7 and not (s3 or s0) else None
        v16 = max(q13) if q13 and not (s3 or s4 or s0) else None
        for v, paar in ((v9, ('K1', 'KA1')), (v16, ('K2', 'KA2'))):
            for k in paar:
                r, l, an, ab = self.SPULEN[k]
                treib = max(v, 0.0) if v is not None else (-68.0 if sum(self.i[x] for x in paar) > 1e-4 else 0.0)      # offen: die Schutzdiode klemmt
                self.i[k] = max(0.0 if v is None else -1.0, self.i[k] + dt / l * (treib - r * self.i[k]))
                will = self.i[k] * r >= an * 36 if not self.zu[k] else self.i[k] * r > ab * 36
                if will == self.zu[k]:
                    self.seit[k] = None
                else:
                    self.seit[k] = self.t if self.seit[k] is None else self.seit[k]
                    if self.t - self.seit[k] >= self.traege[k][0 if will else 1]:
                        self.zu[k], self.seit[k] = will, None
                        sprung = {'K1': self.u - self.vm, 'K2': self.vm - self.vd}.get(k)
                        self.ereignis.append((self.t, k, will, sprung))
        # Kondensatoren, implizit: M+ hängt an B+ (K1, R1) und an D+ (K2, R2)
        gb = (1 / (R_AKKU + 0.045) if self.zu['K1'] else 0.0) + (1 / (R_VOR + R_AKKU) if s1 and n3 is not None else 0.0)
        gd = (1 / 0.045 if self.zu['K2'] else 0.0) + (1 / R_VOR if s2 else 0.0)
        im = (self.pm / self.vm if self.vm > 12 else 0.0) + self.vm / (R_LAMPE + 1000) + (0.0 if self.zu['KA1'] else self.vm / R_ENTLADE)
        id_ = (self.pd / self.vd if self.vd > 20 else 0.0) + self.vd / (R_LAMPE + 1000) + (0.0 if self.zu['KA2'] else self.vd / R_ENTLADE)
        a, b = self.cm / dt + gb + gd, self.cd / dt + gd
        r1, r2 = self.cm / dt * self.vm + gb * self.u - im, self.cd / dt * self.vd - id_
        det = a * b - gd * gd
        self.vm, self.vd = max((r1 * b + gd * r2) / det, 0.0), max((a * r2 + gd * r1) / det, 0.0)
        self.t += dt

    def bis(self, t_ende, tasten=()):
        while self.t < t_ende:
            self.schritt(tasten)
        return self


def zeitlauf():
    """Spielt Bedienfehler durch. Fehler ist: ein Schütz schließt wieder, obwohl sein Hilfsrelais schon gefallen war, es schließt auf mehr als 16 V
    Unterschied, oder es ist nach einem Druck von 50 ms noch zu. Ein Druck von wenigen Millisekunden darf ohne Wirkung bleiben."""
    fehler, zu_kurz, n = [], {'S4': 0, 'S0': 0, 'S3': 0}, 0
    for akku, flink in itertools.product((35.0, 42.0), (False, True)):
        an = Lauf(akku, 2.58e-3, 6.0e-3, 12.0, 6.0, flink).bis(0.1).bis(0.6, ('S1',)).bis(0.8).bis(1.5, ('S2',)).bis(1.7)
        for taste, ms in itertools.product(('S4', 'S0', 'S3'), (1, 2, 4, 6, 8, 10, 15, 20, 30, 50)):
            x, n = copy.deepcopy(an), n + 1
            if not (x.zu['K1'] and x.zu['K2']):
                fehler.append(f'{akku} V: nicht eingeschaltet')
                continue
            ab = len(x.ereignis)
            x.bis(1.7 + ms / 1e3, (taste,)).bis(2.1)
            danach = x.ereignis[ab:]
            weg = {'S4': ('K2',), 'S0': ('K1', 'K2'), 'S3': ('K1', 'K2')}[taste]
            if any(ein and k in ('K1', 'K2') and (sprung > 3 or self_an(danach, k)) for _, k, ein, sprung in danach):
                fehler.append(f'{akku} V, {taste} {ms} ms: zieht von selbst wieder an')
            if ms >= 50 and any(x.zu[k] for k in weg):
                fehler.append(f'{akku} V, {taste} {ms} ms: noch eingeschaltet')
            if any(x.zu[k] for k in weg):
                zu_kurz[taste] = max(zu_kurz[taste], ms)
            if taste == 'S4' and not x.zu['K1']:
                fehler.append(f'{akku} V, S4 {ms} ms: die Arme verlieren den Strom')
        for name, folge in {'S1 und S2 zugleich': ((1.1, ('S1', 'S2')),), 'S1 prellt': ((0.13, ('S1',)), (0.133, ()), (0.15, ('S1',)), (0.152, ()), (1.1, ('S1',))),
                            'S0 während S1': ((0.5, ('S1',)), (0.8, ('S1', 'S0')), (1.1, ('S0',))), 'Not-Halt lösen und sofort S1': ((1.1, ('S1',)), (1.2, ('S0',)), (2.0, ('S1',)))}.items():
            x, n = Lauf(akku, 2.58e-3, 6.0e-3, 12.0, 6.0, flink).bis(0.1), n + 1
            for bis, tasten in folge:
                x.bis(bis, tasten)
            x.bis(x.t + 0.5)
            soll = name != 'S0 während S1'
            if x.zu['K1'] != soll or any(ein and k in ('K1', 'K2') and sprung > 16 for _, k, ein, sprung in x.ereignis):
                fehler.append(f'{akku} V, {name}: K1 {x.zu["K1"]}, {[(round(z, 3), k, ein, s and round(s, 1)) for z, k, ein, s in x.ereignis]}')
    return {'laeufe': n, 'laengster_druck_ohne_wirkung_ms': zu_kurz, 'fehler': fehler}


def self_an(danach, k):
    """Ein Schütz war schon offen und schließt wieder, obwohl sein Hilfsrelais gefallen war."""
    hilfe, offen, relais_weg = {'K1': 'KA1', 'K2': 'KA2'}[k], False, False
    for _, wer, an, _ in danach:
        offen |= wer == k and not an
        relais_weg |= wer == hilfe and not an
        if wer == k and an and offen and relais_weg:
            return True
    return False


# ---- Leitungen ------------------------------------------------------------------------------------------------------------------------
GLEICHSTROM = {6: 1.7, 10: 1.7, 25: 1.8, 40: 2.0}              # so viel später löst der Magnet bei Gleichstrom aus: Siemens 5SL6, Projektierungshandbuch S. 94; 40 A vorsichtig angesetzt
LEITUNGEN = [  # Name, mm², Automat oder Grenze in A, höchster Dauerstrom, höchste Spitze, Länge einfach in m
    ('Akku bis Hauptschalter und K1', 6.0, 40, 35, 45, 0.6), ('K1 zu den Armen, je Arm', 4.0, 25, 10, 25, 1.5),
    ('K2 zu den Rädern', 1.5, 10, 5, 8, 1.5), ('K2 zum Lift-Wandler', 1.0, 10, 4.4, 5.6, 1.5),
    ('Hauptschalter zum 12-V-Wandler', 1.5, 10, 4.0, 5.5, 1.0), ('Steuerleitungen', 1.0, 6, 0.4, 0.4, 1.0), ('Handkabel', 0.75, 6, 0.4, 0.4, 5.0)]
BELASTBAR = {0.75: 12, 1.0: 15, 1.5: 18, 4.0: 34, 6.0: 44}              # A dauernd, einzeln in Luft bei 30 °C, PVC 70 °C, vorsichtig angesetzt


def leitungen():
    aus = []
    for name, q, i_n, dauer, spitze, l in LEITUNGEN:
        r = 2 * l * 0.0175 / q
        r_kreis = R_AKKU + r
        i_kurz = 33.0 / r_kreis                               # leerer Akku: kleinster Kurzschlussstrom am Kabelende
        t_bis_160 = (115 * q) ** 2 / i_kurz ** 2              # so lange hält PVC-Kupfer, adiabatisch
        aus.append({'leitung': name, 'mm2': q, 'automat_a': i_n, 'belastbar_a': BELASTBAR[q], 'abfall_v': round(r * spitze, 2), 'kurzschluss_a': round(i_kurz),
                    'haelt_s': round(t_bis_160, 2), 'passt': i_n <= BELASTBAR[q] and dauer <= i_n and spitze <= 1.45 * i_n and (i_kurz > 5 * i_n * GLEICHSTROM[i_n] or t_bis_160 > 2.5)})
    return aus


def dunkel():
    """Sekunden vom Öffnen der Schütze, bis die Spannung unter 8 V liegt: Lampe dunkel, Elektronik der Motoren aus. Ohne Hilfe der Geräte gerechnet."""
    faelle = {'Arme': 2.58e-3, 'Räder und Lift': 6.0e-3}
    mit, ohne = 1 / (1 / R_ENTLADE + 1 / (R_LAMPE + 1000)), R_LAMPE + 1000
    return {n: {'mit_entladung': round(mit * c * math.log(42 / 8), 1), 'entladung_defekt': round(ohne * c * math.log(42 / 8), 1)} for n, c in faelle.items()}


def nachlauf():
    """Nach dem Öffnen von K2 versorgen die Kondensatoren an D+ die Räder noch kurz. Sekunden bis 20 V, darunter arbeitet der ESS23 (24 bis 48 V) nicht mehr."""
    aus = {}
    for name, c in (('Lift-Wandler 0,5 mF', 0.9e-3), ('Lift-Wandler 5,6 mF (größter angenommener)', 6.0e-3)):
        for p in (5.0, 20.0):
            u, t_, dt = 42.0, 0.0, 1e-4
            while u > 20.0:
                u -= dt / c * (p / u + u / R_ENTLADE + u / (R_LAMPE + 1000))
                t_ += dt
            aus[f'{name}, Räder nehmen {p:.0f} W'] = round(t_, 2)
    return aus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--bericht')
    a = ap.parse_args()
    fehler = []
    print('1. Ablauf')
    for akku in (33.0, 38.0, 42.0):
        schritte, _ = ablauf(akku)
        for name, ist, soll, _ in schritte:
            if ist != soll:
                fehler.append(f'Ablauf bei {akku} V, {name}: {ist}')
    print('   ', len(SOLL), 'Schritte bei 33, 38 und 42 V:', 'wie erwartet' if not fehler else fehler[:3])
    ohne_last = {k: v for k, v in TEILE.items() if not k.startswith('Last_ARM') and k not in ('Last_RAEDER', 'Last_LIFT')} | {
        k: (*TEILE[k][:2], 1e6, 'f') for k in ('Last_ARM_L', 'Last_ARM_R', 'Last_RAEDER', 'Last_LIFT')}
    netzteil = [f'{u} V, {s}: {ist}' for u in (28.0, 30.0) for s, ist, soll, _ in ablauf(u, None, ohne_last)[0] if ist != soll]
    print('    am Labornetzteil mit 28 und 30 V, ohne Verbraucher:', netzteil[:3] or 'wie erwartet')
    if netzteil:
        fehler.append(f'Probe am Labornetzteil: {netzteil[:3]}')
    with ProcessPoolExecutor() as pool:
        teile, zeit = [pool.submit(einzelfehler, s) for s in FAELLE], pool.submit(zeitlauf)
        liste, tippen = zusammen([x.result() for x in teile]), zeit.result()
    arme = [f['fehler'] for f in liste if not f.get('not_halt_arme_aus', True)]
    raeder = [f['fehler'] for f in liste if not f.get('not_halt_raeder_aus', True)]
    anlauf = [f['fehler'] for f in liste if not f.get('bleibt_aus_nach_loesen', True) and f['not_halt_arme_aus'] and f['not_halt_raeder_aus']]
    wirkungslos = [f['fehler'] for f in liste if not f.get('raeder_aus_wirkt', True)]
    versteckt = [f['fehler'] for f in liste if 'probe_zeigt_es' in f and not f['probe_zeigt_es']]
    unbemerkt = [f['fehler'] for f in liste if f['gefahr_unbemerkt']]
    unruhig = [f for f in liste if f['unruhig']]
    print(f'2. Einzelfehler: {len(liste)} geprüft, jeder mit {len(FAELLE)} Sätzen aus Akkuspannung und Schwellen')
    print('    Not-Halt nimmt den Armen den Strom nicht:', arme)
    print('    Not-Halt nimmt Rädern oder Lift den Strom nicht:', raeder)
    print('    geht nach dem Lösen des Not-Halts von selbst an:', anlauf)
    print('    Not-Halt gedrückt, aber ein Starttaster gibt Strom, solange er gedrückt ist:', [f['fehler'] for f in liste if not f.get('aus_auch_mit_starttaster', True) and f['not_halt_arme_aus'] and f['not_halt_raeder_aus'] and 'berührt' not in f['fehler']])
    print('    „Räder aus“ wirkt nicht:', wirkungslos)
    print('    gefährlich und bei der täglichen Probe unsichtbar:', unbemerkt)
    print('    unsichtbar, aber ohne Folge für den Not-Halt:', len(versteckt) - len(unbemerkt), 'Fälle')
    print('    kommt nicht zur Ruhe:', [f['fehler'] for f in unruhig])
    if unbemerkt:
        fehler.append(f'unbemerkte gefährliche Einzelfehler: {unbemerkt}')
    if unruhig:
        fehler.append('Schaltung flattert')
    nur_bau = [x for x in arme + raeder if 'berührt' not in x]
    hand = [f['fehler'] for f in liste if not (f.get('hand_arme_aus', True) and f.get('hand_raeder_aus', True))]
    ohne_regel = [x for x in arme + raeder + hand if 'berührt' in x and not EIGENER_SCHLAUCH & set(x.split(' berührt '))]
    print('    Berührungen, bei denen der Not-Halt in der Hand nicht wirkt:', [x for x in hand if 'berührt' in x])
    print('    Berührungen, gegen die die eigenen Schläuche für 1, 2, 8 und 9 nicht helfen:', ohne_regel)
    if ohne_regel:
        fehler.append(f'Berührung setzt den Not-Halt außer Kraft: {ohne_regel}')
    print('    davon Bauteile, nicht Berührungen von Drähten:', nur_bau)
    if set(nur_bau) - {'K1 klebt (bleibt zu)'}:
        fehler.append(f'ein einzelnes Bauteil setzt den Not-Halt außer Kraft: {nur_bau}')
    hk, hl = handkabel(), halter_ab()
    print('    Kabel des Handtasters:', hk)
    print('    Halter löst sich vom roten Kopf, Not-Halt wirkt noch:', hl)
    if not (hl['S0 selbstüberwachend'] and hl['S3 selbstüberwachend']):
        fehler.append('selbstüberwachender Kontakt hilft nicht')
    if any(len(x.split('-')) < 4 for x in hk['hand_gestoert_durch'] if x != '2-8'):
        fehler.append('Handkabel: schon weniger als vier benachbarte Adern setzen den Not-Halt in der Hand außer Kraft')
    if hk['kasten_gestoert_durch'] or not hk['kabel_ab_heisst_aus']:
        fehler.append(f'Handkabel: {hk}')
    bau = [f for f in liste if 'berührt' not in f['fehler']]
    print('    Bauteilfehler, die die tägliche Probe nicht zeigt:', [f['fehler'] for f in bau if not f['probe_zeigt_es']])
    hand_bau = [f['fehler'] for f in bau if not (f['hand_arme_aus'] and f['hand_raeder_aus'])]
    print('    Bauteilfehler, die den Not-Halt in der Hand stören:', hand_bau)
    ml = messliste()
    print(f'    Messliste stromlos: {sum(m["passt"] for m in ml)} von {len(ml)} Sollwerten stimmen mit der Schaltung überein', [m for m in ml if not m['passt']])
    if not all(m['passt'] for m in ml):
        fehler.append('Messliste')
    monatlich = slice(5, 31)                                  # Zeilen 6 bis 31 der Messliste
    verborgen = [n for n in TEILE if TEILE[n][3] == 'k' and not next(f for f in bau if f['fehler'] == f'{n} klebt (bleibt zu)')['probe_zeigt_es']]
    unentdeckt = [n for n in verborgen if all(m['passt'] for m in messliste({n: 'zu'})[monatlich])]
    print(f'    klebende Kontakte, die die tägliche Probe nicht zeigt: {len(verborgen)}; davon findet die monatliche Messung nicht:', unentdeckt)
    if unentdeckt:
        fehler.append(f'weder Probe noch Messung findet: {unentdeckt}')
    zeilen, kurz = einschalten()
    ab35 = [z for z in zeilen if z['akku'] >= 35]
    nicht = [z for z in ab35 if not z['zu']]
    zu = [z for z in zeilen if z['zu']]
    print(f'3. Vorladen: {len(zeilen)} Fälle; ab 35 V zieht es {len(ab35) - len(nicht)} von {len(ab35)}-mal an, bei 33 V {sum(z["zu"] for z in zeilen if z["akku"] < 35)} von {sum(z["akku"] < 35 for z in zeilen)}-mal')
    print(f'    längste Zeit {max(z["zeit_ms"] for z in zu):.0f} ms, größter Sprung {max(z["sprung_v"] for z in zu):.1f} V, größter Stoß {max(z["stoss_a"] for z in zu):.0f} A, Taster höchstens {max(z["taster_a"] for z in zu):.1f} A, Widerstand {max(z["r_joule"] for z in zu):.1f} J')
    print(f'    Kurzschluss am Motorbus (bis 3 Ohm): angezogen {sum(z["zu"] for z in kurz)} von {len(kurz)}; Widerstand dabei {42 ** 2 / R_VOR:.0f} W')
    for z in nicht:
        print('    zieht nicht an:', {k: z[k] for k in ('bus', 'akku', 'last_w', 'warm', 'anzug')})
        fehler.append('zieht bei einem Akku ab 35 V nicht an')
    if any(z['zu'] for z in kurz):
        fehler.append('schaltet auf einen Kurzschluss')
    print(f'4. Zeitverlauf: {tippen["laeufe"]} Abläufe mit sehr kurzem Druck, Prellen und zwei Tasten zugleich; Auffälligkeiten:', tippen['fehler'][:4] or 'keine', '; längster Druck, der noch wirkungslos bleiben kann, in ms:', tippen['laengster_druck_ohne_wirkung_ms'])
    fehler += tippen['fehler']
    kabel = leitungen()
    print('5. Leitungen')
    for k in kabel:
        print('   ', k)
        if not k['passt']:
            fehler.append(f'Leitung {k["leitung"]}')
    vor = max(z['taster_a'] for z in zeilen)
    quadrat = vor ** 2 * 3, (115 * 0.75) ** 2
    print(f'    Vorladestrom {vor:.1f} A: unter 18 A, der Automat B6 löst nicht aus; 3 s lang im Handkabel {quadrat[0]:.0f} von {quadrat[1]:.0f} A²s')
    if vor >= 18 or quadrat[0] > quadrat[1]:
        fehler.append('Vorladestrom zu hoch')
    aus_nach = dunkel()
    print('6. Lampen dunkel nach höchstens', aus_nach, 's')
    if max(z['mit_entladung'] for z in aus_nach.values()) > 3:
        fehler.append('Entladung dauert zu lange')
    nach = nachlauf()
    print('7. Räder laufen nach, höchstens so viele Sekunden:', nach)
    print('Fehler:', fehler if fehler else 'keine')
    if a.bericht:
        inhalt = {'schema': 'homemy.pmu.testzeit-schaltung.v1', 'hinweis': 'Rechenwerte, keine Messung', 'ablauf': {'schritte': len(SOLL), 'akku_v': [33, 38, 42], 'labornetzteil_v': [28, 30]},
                  'einzelfehler': {'geprueft': len(liste), 'saetze_je_fehler': len(FAELLE), 'not_halt_ohne_wirkung_auf_arme': arme, 'not_halt_ohne_wirkung_auf_raeder_oder_lift': raeder, 'startet_nach_dem_loesen_von_selbst': anlauf,
                                   'not_halt_in_der_hand_ohne_wirkung': hand, 'raeder_aus_ohne_wirkung': wirkungslos, 'gefaehrlich_und_in_der_probe_unsichtbar': unbemerkt,
                                   'bauteilfehler_die_die_probe_nicht_zeigt': [f['fehler'] for f in bau if not f['probe_zeigt_es']], 'klebende_kontakte_die_auch_die_monatliche_messung_nicht_findet': unentdeckt, 'handkabel': hk, 'halter_geloest_not_halt_wirkt': hl},
                  'messliste_stimmt': f'{sum(m["passt"] for m in ml)} von {len(ml)}',
                  'vorladen': {'faelle': len(zeilen), 'zieht_ab_35_v_an': f'{len(ab35) - len(nicht)} von {len(ab35)}', 'laengste_zeit_ms': round(max(z['zeit_ms'] for z in zu)), 'groesster_sprung_v': round(max(z['sprung_v'] for z in zu), 1),
                               'groesster_stoss_a': round(max(z['stoss_a'] for z in zu)), 'taster_hoechstens_a': round(vor, 1), 'widerstand_j': round(max(z['r_joule'] for z in zu), 1), 'zieht_auf_kurzschluss_an': sum(z['zu'] for z in kurz)},
                  'zeitverlauf': tippen, 'leitungen': kabel, 'lampe_dunkel_nach_s': aus_nach, 'raeder_laufen_nach_s': nach, 'fehler': fehler}
        with open(a.bericht, 'w', encoding='utf-8') as f:
            json.dump(inhalt, f, ensure_ascii=False, indent=1)
            f.write('\n')
    return 1 if fehler else 0


if __name__ == '__main__':
    sys.exit(main())
