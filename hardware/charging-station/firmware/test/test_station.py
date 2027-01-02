"""Die Station und der Ladebaustein gegen eine nachgebildete Welt: Kontakte, Akku, Ladegerät, Wandler, Hardware-Sperre. Gerechnet, nichts gemessen.

Der Messpunkt der Erkennung wird aus schaltung.py gerechnet, mit jedem Widerstand und Kondensator, der dort daran hängt. Die erste Fassung dieser
Tests nahm ihn als ideal an. Deshalb bestanden sie alle, obwohl die Station HomeMY nie erkannt hätte. Die Uhr läuft in allen Tests seit drei Tagen.

    python3 -m unittest discover -s test        vom Ordner firmware aus; mit micropython prüft pruefe_micropython.py dieselben Programme
"""
import copy
import math
import os
import random
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HIER, '..', 'station'), os.path.join(HIER, '..', 'ladebaustein'), os.path.join(HIER, '..', '..', 'elektronik')]

from ablauf import ERKANNT, FEHLER, LADEN, LEER, NACHSEHEN, PRUEFEN, VERSORGEN, VOLL, Ablauf, Werte, grad, kennung, licht  # noqa: E402
from ina228 import Ina228  # noqa: E402
from schaltung import PLATINEN  # noqa: E402
from zeilen import Wunsch, zustandszeile  # noqa: E402
from zeilen import grad as grad2  # noqa: E402

LADUNG = (0, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100)
RUHE = (30.0, 33.0, 34.0, 35.0, 35.9, 36.5, 37.1, 37.9, 38.9, 39.9, 40.7, 41.1, 41.9)        # V, 10 Zellen in Reihe


def ruhe(prozent):
    for i in range(1, len(LADUNG)):
        if prozent <= LADUNG[i]:
            f = (prozent - LADUNG[i - 1]) / (LADUNG[i] - LADUNG[i - 1])
            return RUHE[i - 1] + f * (RUHE[i] - RUHE[i - 1])
    return RUHE[-1]


SEIT = 3 * 86_400_000                                                       # ms, die der Pico zu Beginn jedes Tests schon läuft
PIKO = {'P6KE33A': 1.2e-9}                                                  # F bei 0 V, Vishay 88369, Bild 4


def zahl(wert):
    """'2,2 k' -> 2200.0, '330 p' -> 3.3e-10"""
    z, _, e = wert.partition(' ')
    return float(z.replace(',', '.')) * {'': 1.0, 'k': 1e3, 'M': 1e6, 'p': 1e-12, 'n': 1e-9, 'µ': 1e-6}[e]


class Messnetz:
    """Alles, was laut schaltung.py am Messpunkt R_N hängt, bis zum Eingang A_R des Pico: gelöst als Netz, nichts weggelassen."""
    OFFEN = ('R_N', 'R', 'R_F', 'A_R')                                      # ihre Spannung ist gesucht; 3V3, STARK und M stehen fest

    def __init__(self, **anders):
        self.leitwert, self.farad, self.gemerkt, self.ruhe = [], [], {}, {}
        for p in 'SL':
            for ref, t in PLATINEN[p].items():
                netze = tuple(t['pins'].values())
                if p == 'L' and ref not in ('D9',) or len(netze) != 2 or not set(netze) & set(self.OFFEN) or not set(netze) <= set(self.OFFEN) | {'3V3', 'STARK', 'M'}:
                    continue
                wert = anders.get(ref) or PIKO.get(t['wert'])
                if ref[0] == 'R':
                    self.leitwert.append((*netze, 1 / (wert or zahl(t['wert']))))
                elif ref[0] == 'C' or wert:
                    self.farad.append((*netze, wert or zahl(t['wert'])))
        self.farad.append(('R', 'M', 0.3e-9))                               # die Leitung
        assert {n for a, b, _ in self.leitwert for n in (a, b)} == {'R_N', 'R', 'R_F', 'A_R', '3V3', 'STARK'}, self.leitwert

    def loesen(self, hinten, stark, dt=None, x=None):
        """Spannungen der vier Knoten, bezogen auf Kennspannung 0 und Speisung 1. hinten: Ohm an R bis zur Kennspannung. Mit dt (s) ein Schritt rückwärts nach Euler."""
        n, a = {k: i for i, k in enumerate(self.OFFEN)}, [[0.0] * 5 for _ in range(4)]
        a[n['R']][n['R']] += 1 / hinten
        for p, q, g in self.leitwert + ([(p, q, c / dt) for p, q, c in self.farad] if dt else []):
            if 'STARK' in (p, q):
                if not stark:
                    continue
                g = 1 / (1 / g + 30)                                        # der Ausgang des Pico
            for eins, zwei in ((p, q), (q, p)):
                if eins in n:
                    a[n[eins]][n[eins]] += g
                    if zwei in n:
                        a[n[eins]][n[zwei]] -= g
                    elif zwei != 'M':
                        a[n[eins]][4] += g
        if dt:
            for p, q, c in self.farad:
                a[n[p]][4] += c / dt * x[n[p]]
        for i in range(4):
            for j in range(4):
                if j != i:
                    f = a[j][i] / a[i][i]
                    a[j] = [u - f * v for u, v in zip(a[j], a[i])]
        return [a[i][4] / a[i][i] for i in range(4)]

    def fehlt_noch(self, hinten, ms):
        """Anteil des Sprungs am Pico, der so lange nach dem Umschalten von stark auf schwach noch fehlt."""
        hinten = float('{:.2g}'.format(hinten))
        if hinten not in self.gemerkt:
            stark, schwach = self.loesen(hinten, True), self.loesen(hinten, False)
            x, t, self.gemerkt[hinten] = stark, 0.0, []
            while t < 61.0:
                dt = 0.004 if t < 0.6 else 0.25
                x, t = self.loesen(hinten, False, dt / 1000, x), t + dt
                self.gemerkt[hinten].append((t, (x[3] - schwach[3]) / (stark[3] - schwach[3])))
        return next(f for t, f in self.gemerkt[hinten] if t >= ms)

    def spannung(self, kenn, hinten, stark, ms=None, v=3.3):
        """Am Pico. ms: So lange ist schwach gespeist, davor lange stark."""
        if hinten not in self.ruhe:
            self.ruhe[hinten] = self.loesen(hinten, True)[3], self.loesen(hinten, False)[3]
        s, w = self.ruhe[hinten]
        return kenn + (v - kenn) * (s if stark else w if ms is None or ms > 60 else w + (s - w) * self.fehlt_noch(hinten, ms))


NETZ = Messnetz()
R10, R9, R37, C11 = (zahl(PLATINEN['S'][r]['wert']) for r in ('R10', 'R9', 'R37', 'C11'))


class Welt:
    """Was an den Klemmen der Stationsplatine hängt."""

    def __init__(self, prozent=40.0, celsius=22.0, lader_v=42.0, werte=Werte, rauschen=0.002, mit_d8=True, mit_r31=True, farad=1e-3, watt=50.0, minus_ohm=0.0):
        self.ablauf, self.t, self.aus, self.zufall = Ablauf(werte), 0.0, (True, False, False, False), random.Random(1)
        self.prozent, self.celsius, self.lader_v, self.rauschen = prozent, celsius, lader_v, rauschen
        self.mit_d8, self.mit_r31, self.farad, self.watt = mit_d8, mit_r31, farad, watt             # Diode vor dem Wandler, Ableitung hinter Q1, sein Kondensator, der Rechner
        self.minus_ohm = minus_ohm                                          # Leitung und Kontakte im gemeinsamen Minus
        self.roboter = self.stop = self.hold = self.relais_klebt = self.diode_durch = self.kurzschluss = self.modul_stumm = False
        self.fremd, self.nass, self.ohne_lader, self.nebenschluss = None, None, False, None         # fremd: Ohm an R; nass: zwei Stifte im Wasser; nebenschluss: Ohm von B+ nach Minus
        self.frueh = None
        self.q1_durch = self.q3_durch = self.k1_klebt = self.sperre_defekt = self.oben_defekt = self.bruecke = False     # Fehler in der Station selbst; Metall von B+ nach S+
        self.f_x, self.netz_an, self.akku_an, self.strom, self.netz_a = 0.7, False, False, 0.0, 0.0
        self.film, self.hiccup, self.tot_bis, self.gemerkt, self.stoss_a, self.an_seit = None, False, 0.0, 0, 0.0, None         # film: Ohm zwischen R und Minus; hiccup: Ein Kurzschluss legt auch den Pico lahm
        self.schwach_ms, self.netz = None, NETZ
        self.sq, self.wandler, self.k2, self.zelle, self.k1, self.stoesse, self.runde = 0.0, 0.0, False, 0.0, False, 0, 0
        self.verlauf = []

    def ms(self, dazu=0.0):
        """Die Uhr des Pico."""
        return SEIT + int(round(1000 * (self.t + dazu)))

    def messpunkt(self, stark=None, dt=0.0, ms=None):
        """Am Eingang des Pico. ms: so lange ist schon schwach gespeist."""
        stark = self.aus[0] if stark is None else stark
        ohm = Werte.feste if stark else Werte.schwache
        if self.roboter and self.stop:
            return 0.2 + 3.1 * 2200 / (2200 + ohm)
        if self.roboter or self.film:
            kenn, leit = 0.0, 1 / (self.film or 1e12)
            if self.roboter:
                fuehler = 1 / (4700 * math.exp(Werte.b * (1 / (self.celsius + 273.15) - 1 / 298.15)))
                kenn, leit = (1.235 + self.minus_ohm * (self.strom + self.netz_a)) * fuehler / (fuehler + leit), fuehler + leit
            return self.netz.spannung(kenn, 1 / leit, stark, ms)
        if self.nass:                                                     # Metall im Wasser: Spannung an den Grenzflächen, die sich langsam ändert
            reihe, kapazitaet, durch = self.nass                            # Ohm, F, und welcher Strom bei welcher Spannung durch die Grenzflächen geht
            for _ in range(40):
                strom = (3.3 - self.zelle) / (reihe + 2200 + ohm)
                self.zelle += max(-0.05, min(0.05, dt / 40 * (strom - durch(self.zelle)) / kapazitaet))
            kenn, hinten = self.zelle, reihe + 2200
        else:
            return 3.3 if self.fremd is None else 3.3 * (self.fremd + 2200) / (self.fremd + 2200 + ohm)
        return kenn + (3.3 - kenn) * hinten / (hinten + ohm)

    def klemmen(self, dt):
        """Strom und Spannungen nach den Schaltern. Die Hardware gibt nur im Fenster frei. C11 hält Q5 danach noch einige ms."""
        self.schwach_ms = None if self.aus[0] else (self.schwach_ms or 0.0) + 1000 * dt
        punkt = self.messpunkt(dt=dt, ms=self.schwach_ms)
        self.vergleicher = (punkt > 1.995 or self.sperre_defekt) and (punkt < 3.082 or self.oben_defekt)
        ziel, ohm = (0.7 + 4.3 * R37 / (R10 + R9 + R37), R37 * (R10 + R9) / (R10 + R9 + R37)) if self.vergleicher else ((0.15 * R37 + 0.7 * R9) / (R9 + R37), R37 * R9 / (R9 + R37))
        self.f_x = max(0.7, ziel + (self.f_x - ziel) * math.exp(-dt / (C11 * ohm)))
        frei = self.f_x > 0.7 + 0.035 / 200 * R37                           # 35 mA durch Q5, 200-fach verstärkt
        k1, self.frei = self.k1, frei
        self.k1 = bool(frei and self.aus[3] or self.k1_klebt)
        self.q1, self.q3 = bool(frei and self.aus[1] or self.q1_durch), bool(frei and self.aus[2] or self.q3_durch)
        # Hinter Q1, vor dem Relais. Ohne Ableitung bleibt die Ladung stehen, und schließt das Relais dann auf den leeren Wandler, reißt es Q1 mit auf
        self.sq = 24.0 if self.q1 else max(0.0, self.sq - 1000.0 * dt) if self.mit_r31 or self.k1 else self.sq
        stoss = self.k1 and not k1 and self.sq > 5.0 and self.roboter and self.wandler < self.sq - 5.0 and not self.stop
        self.stoesse += stoss
        self.netz_an, self.akku_an = self.k1 and self.q1, self.k1 and self.q3
        netz = 24.0 if self.netz_an and not self.kurzschluss else 15.0 if stoss else 0.0
        # Der Wandler 24/48 und sein Kondensator. Über 14 V arbeitet er, darunter entladen ihn nur noch Widerstände und die Spule des Relais
        self.netz_a = 0.0
        if netz > 20.0 and self.roboter:
            self.wandler, self.netz_a = netz - 0.5, self.watt / 21.0
        else:
            strom = (self.watt / max(self.wandler, 14.0) if self.wandler > 14.0 else 0.0) + self.wandler / (6800.0 if self.hold or self.mit_d8 else 800.0)
            self.wandler = max(0.0, self.wandler - strom * dt / self.farad)
        if self.roboter and not self.mit_d8 and not self.kurzschluss:
            netz = max(netz, self.wandler)
        akku_v, lader = ruhe(self.prozent), 0.0 if self.ohne_lader else self.lader_v
        self.k2 = bool(self.roboter and (self.relais_klebt or not self.hold and 25.5 < akku_v + 0.1 * self.strom < 42.6 and netz > (2.4 if self.k2 else 18.0)))
        self.strom, bplus = 0.0, 0.0
        if self.akku_an:
            quer = self.nebenschluss or 1e9
            bplus = min(lader, 2.0 * quer)
            if self.k2 and bplus > akku_v + 0.45:
                self.strom = max(0.0, min(2.0 - (akku_v + 0.45) / quer, (lader - 0.45 - akku_v) / 0.35))
                bplus = min(lader, akku_v + 0.45 + 0.35 * self.strom)
            self.an_seit = self.an_seit or self.t
            gesamt = min(2.0, self.strom + bplus / quer) + (self.stoss_a if self.strom and self.t - self.an_seit < 0.1 else 0.0)
        else:
            gesamt, bplus, self.an_seit = 0.0, akku_v if self.k2 and self.diode_durch else 0.0, None
        if self.bruecke and self.akku_an:
            netz = bplus = 33.0
        self.prozent = min(100.0, self.prozent + self.strom * dt / 3600 / 17.5 * 100)
        return punkt, netz, lader, bplus, gesamt

    def lauf(self, sekunden, dt=0.01, bis=None):
        """Bis die Zeit um ist oder `bis` zutrifft. Sagt, wie lange es gedauert hat."""
        beginn, r = self.t, lambda breite: self.zufall.gauss(0, breite)
        while self.t - beginn < sekunden - 1e-9:
            self.t += dt
            self.runde += 1
            if self.hiccup and self.kurzschluss and self.netz_an:           # Das Netzteil setzt aus, und mit ihm der Pico. Sein Zähler steht im Flash
                self.ablauf, self.aus, self.tot_bis, self.frueh = Ablauf(self.ablauf.w, abgebrochen=self.gemerkt), (True, False, False, False), self.t + 4.5, None
                self.aussetzer = getattr(self, 'aussetzer', 0) + 1
            if self.t < self.tot_bis:
                self.klemmen(dt)
                continue
            punkt, netz, lader, bplus, gesamt = self.klemmen(dt)
            modul = (None, None) if self.modul_stumm else (gesamt + r(0.003), bplus + r(0.003))
            paar = None
            if (self.runde % 10 == 0 or dt > 0.05) and self.aus[0] and self.ablauf.zustand not in (LEER, PRUEFEN):
                paar = punkt + r(0.001), self.messpunkt(False, ms=0.26) + r(0.001)
            stark, erprobt = self.aus[0], self.ablauf.zustand == PRUEFEN and self.ablauf.teil >= ERKANNT
            self.aus = self.ablauf.schritt(self.ms(), punkt + r(self.rauschen), netz * (1 + r(0.005)), lader * (1 + r(0.005)), *modul, paar, self.sq > 2.0, self.vergleicher, self.frueh)
            self.frueh = self.messpunkt(False, ms=0.36) + r(0.001) if stark and not self.aus[0] else None
            jetzt = self.ablauf.zustand == PRUEFEN and self.ablauf.teil >= ERKANNT                 # wie main.py
            self.gemerkt = self.ablauf.ausfaelle + jetzt if jetzt != erprobt else self.gemerkt
            for name, wert in vars(self.ablauf).items():                    # Kommazahlen werden auf dem Pico nach Tagen zu grob
                if name.endswith(('_seit', '_bis', '_zeit')) or name in ('seit', 'beginn', 'geladen', 'geprueft'):
                    assert wert is None or type(wert) is int, (name, wert)
            stand = self.ablauf.zustand, self.ablauf.grund
            if not self.verlauf or self.verlauf[-1][1:] != stand:
                self.verlauf.append((self.t, *stand))
            if bis and bis():
                break
        return self.t - beginn

    @property
    def zustand(self):
        return self.ablauf.zustand

    @property
    def unter_spannung(self):
        return self.netz_an or self.akku_an

    def andocken(self, **womit):
        self.lauf(1.0)
        for name, wert in womit.items():
            setattr(self, name, wert)
        self.roboter = True
        return self

    def dann(self, **womit):
        for name, wert in womit.items():
            setattr(self, name, wert)
        return self


def nie_spannung(w, sekunden, dt=0.01):
    an = []
    w.lauf(sekunden, dt, bis=lambda: an.append(w.unter_spannung))
    return not any(an)


class Erkennung(unittest.TestCase):
    def test_rechnet_kennspannung_und_temperatur(self):
        for celsius in (0.0, 25.0, 45.0):
            for hoch in (0.0, 0.13):                                        # so viel hebt der Strom im Minus
                w = Welt(celsius=celsius, minus_ohm=hoch / 2).dann(roboter=True, strom=2.0)
                volt, ohm = kennung(w.messpunkt(True), w.messpunkt(False))
                self.assertAlmostEqual(volt, 1.235 + hoch, places=4)
                self.assertAlmostEqual(grad(ohm), celsius, places=2)
        for ohm in (0.0, 2200.0, 2250.0, 1e6):
            self.assertIsNone(grad(ohm))

    def test_ohne_roboter_bleibt_alles_aus(self):
        """Offen, Kurzschluss, nasser Finger, Münze, Draht: an den Kontakten liegt nie Spannung."""
        for fremd in (None, 0.0, 100.0, 1e3, 4e3, 6.9e3, 1e4, 2e4, 3e4, 4e4, 5e4, 1e5, 1e6):
            w = Welt().dann(fremd=fremd)
            self.assertTrue(nie_spannung(w, 20), fremd)
            self.assertIn(w.zustand, (LEER, PRUEFEN), fremd)

    def test_zwei_haende_die_zittern(self):
        """Zehn Minuten lang wechselt der Widerstand, auch mitten in der Messung."""
        for kleinste, groesste in ((2e3, 4e4), (8e3, 1e5)):
            w = Welt()
            while w.t < 300:
                w.fremd = w.zufall.choice((None, w.zufall.uniform(kleinste, groesste), w.zufall.uniform(kleinste, groesste)))
                self.assertTrue(nie_spannung(w, w.zufall.uniform(0.02, 0.3)), (w.t, w.verlauf[-3:]))

    def test_nasse_stifte(self):
        """Metall in Salzwasser, Urin oder an einer Zunge wirkt wie eine Spannungsquelle mit Widerstand, fast wie HomeMY.

        Einmal mit einem Widerstand an der Grenzfläche, einmal wie echtes Metall: Je Zehnfachem an Strom steigt die Spannung um 0,06 bis 0,24 V."""
        z, falsch, nah = random.Random(7), [], 0
        for i in range(240):
            quer, eigen, je_dekade, null = 10 ** z.uniform(3.0, 5.5), z.uniform(0.0, 1.4), z.uniform(0.06, 0.24), 10 ** z.uniform(-11, -5)
            durch = (lambda v: (v - eigen) / quer) if i % 2 else (lambda v: null * (10 ** (min(v, 3.0) / je_dekade) - 1))
            w = Welt().dann(nass=(10 ** z.uniform(1.5, 4.5), 10 ** z.uniform(-6.7, -4.3), durch))
            if not nie_spannung(w, 2.0):
                falsch.append((i % 2, quer, eigen, je_dekade, null))
            nah += abs(kennung(w.messpunkt(True), w.messpunkt(False))[0] - Werte.kennung) < 0.2
        self.assertEqual(falsch, [])
        self.assertGreater(nah, 15)                                         # so viele sahen HomeMY wenigstens ähnlich


class Andocken(unittest.TestCase):
    def test_versorgt_nach_hoechstens_anderthalb_sekunden_und_laedt(self):
        for celsius in (7.0, 22.0, 38.0):
            w = Welt(celsius=celsius).andocken()
            self.assertLess(w.lauf(3, bis=lambda: w.netz_an), 1.2)
            self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 0.5)
            w.lauf(1)
            self.assertAlmostEqual(w.strom, 2.0, delta=0.01)
            self.assertAlmostEqual(w.ablauf.temperatur, celsius, delta=0.5)
            self.assertEqual(w.stoesse, 0)

    def test_das_relais_schliesst_nie_auf_einen_geladenen_knoten(self):
        """Der schwerste Fehler der ersten Fassung: Hinter Q1 blieben 24 V stehen, und K1 schloss damit auf den leeren Wandler, mit über 50 A."""
        for farad in (47e-6, 1e-3, 2.2e-3):
            w = Welt(farad=farad).andocken()
            w.lauf(4)
            self.assertEqual((w.zustand, w.stoesse), (LADEN, 0))
        w = Welt(mit_r31=False).andocken()                                  # bricht R31, merkt es Q7, ehe das Relais schließt
        w.lauf(4)
        self.assertEqual((w.zustand, w.ablauf.grund, w.stoesse, w.unter_spannung), (FEHLER, 'Station: Q1', 0, False))

    def test_zu_kalt_oder_zu_warm_wird_nur_versorgt(self):
        for celsius, wieder in ((1.5, 8.0), (44.0, 37.0)):
            w = Welt(celsius=celsius).andocken()
            w.lauf(5)
            self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (VERSORGEN, 'Temperatur', True, False))
            w.celsius = wieder
            self.assertLess(w.lauf(10, bis=lambda: w.zustand == LADEN), 5)

    def test_wird_beim_laden_zu_warm(self):
        """Auch wenn der Strom im Minus 130 mV abfallen lässt: Das täuschte der ersten Fassung einen 6 Grad kälteren Akku vor."""
        for ohm in (0.0, 0.03):
            w = Welt(minus_ohm=ohm).andocken()
            w.lauf(5)
            for zehntel in range(220, 460):
                w.celsius = zehntel / 10
                w.lauf(0.3)
                if w.zustand != LADEN:
                    break
            self.assertLess(w.celsius, 43.5)
            self.assertGreater(w.celsius, 41.0)
            w.lauf(0.05)
            self.assertEqual((w.zustand, w.netz_an, w.strom), (VERSORGEN, True, 0.0))

    def test_abziehen_und_stop_schalten_sofort_ab(self):
        for wie in ('roboter', 'stop'):
            w = Welt().andocken()
            w.lauf(5)
            self.assertTrue(w.netz_an and w.akku_an)
            setattr(w, wie, wie == 'stop')
            self.assertLessEqual(w.lauf(1, bis=lambda: not w.unter_spannung), 0.03, wie)
            w.lauf(5)
            self.assertEqual((w.zustand, w.unter_spannung), (LEER, False))

    def test_das_programm_haengt(self):
        """Dann trennt die Hardware allein. Auch wenn es mitten in der Temperaturmessung stehen bleibt."""
        for aus in ((True, True, True, True), (False, True, True, True)):
            w = Welt().andocken()
            w.lauf(5)
            w.ablauf.schritt = lambda *_: aus
            w.roboter = not aus[0]
            self.assertLess(w.lauf(1, bis=lambda: not w.unter_spannung), 0.03)

    def test_nach_stop_beginnt_es_neu(self):
        """Auch wenn sich der Kondensator des Wandlers Zeit lässt: Früher galt die Spannung, die er noch hielt, als Defekt der Station."""
        for mit_d8 in (True, False):
            for farad in (47e-6, 470e-6, 1e-3, 2.2e-3):
                for watt in (0.0, 50.0):
                    w = Welt(mit_d8=mit_d8, farad=farad, watt=watt).andocken()
                    w.lauf(5)
                    w.stop = w.hold = True
                    w.lauf(0.7)
                    w.stop = w.hold = False
                    self.assertLess(w.lauf(12, bis=lambda: w.zustand == LADEN), 1.5 if mit_d8 else 12.0, (mit_d8, farad, watt, w.verlauf[-4:]))
                    self.assertNotIn(FEHLER, [z for _, z, _ in w.verlauf])

    def test_prellende_kontakte(self):
        w = Welt()
        for _ in range(60):
            w.roboter = not w.roboter
            w.lauf(w.zufall.uniform(0.005, 0.1))
        w.roboter = True
        w.lauf(3)
        self.assertEqual(w.zustand, LADEN)

    def test_ein_kontakt_der_immer_wieder_abreisst(self):
        """Höchstens fünf Anläufe in zwei Minuten, dann zehn Minuten Ruhe. Wer wegfährt und wiederkommt, wird gleich wieder erkannt."""
        w, anlaeufe = Welt().andocken(), []
        for _ in range(400):
            w.roboter = True
            vorher = len(w.verlauf)
            w.lauf(1.2)
            anlaeufe += [t for t, z, _ in w.verlauf[vorher:] if z == PRUEFEN]
            w.roboter = False
            w.lauf(0.1)
        self.assertLessEqual(len(anlaeufe), 6)
        self.assertIn('Kontakt wackelt', [g for _, _, g in w.verlauf])
        w.lauf(4)
        w.roboter = True
        self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 1.6)


class Laden(unittest.TestCase):
    def test_bis_voll_und_wieder(self):
        w = Welt(prozent=88.0).andocken()
        w.lauf(5)
        w.lauf(4 * 3600, dt=1.0, bis=lambda: w.zustand == VOLL)
        self.assertEqual(w.zustand, VOLL)
        self.assertGreater(w.prozent, 94.5)
        self.assertLess(w.prozent, 98.5)
        w.lauf(0.1)
        self.assertTrue(w.netz_an and not w.akku_an)
        w.lauf(5 * 3600, dt=1.0)                                            # voll: kurze Blicke, kein neues Laden
        self.assertNotIn(LADEN, [z for _, z, _ in w.verlauf[w.verlauf.index(next(v for v in w.verlauf if v[1] == VOLL)):]])
        self.assertLess(w.prozent, 99.0)
        w.prozent = 85.0                                                    # der Akku ist inzwischen leerer geworden
        self.assertLess(w.lauf(3600, dt=1.0, bis=lambda: w.zustand == LADEN), 1900)

    def test_prueft_beim_laden_und_danach_immer_wieder(self):
        """Alle 30 Minuten und, wenn er voll ist, alle 2 Stunden. Danach geht es weiter wie vorher, die 10 Stunden laufen durch."""
        w = Welt(prozent=40.0).andocken()
        w.lauf(5)
        beginn = w.ablauf.beginn
        w.lauf(1795, dt=0.5)
        self.assertEqual(w.zustand, LADEN)
        self.assertLess(w.lauf(20, bis=lambda: w.zustand == PRUEFEN), 15)
        self.assertLess(w.lauf(5, bis=lambda: w.zustand == LADEN), 1.5)
        self.assertEqual((w.ablauf.beginn, w.stoesse), (beginn, 0))
        w.prozent = 97.0
        w.lauf(70, dt=0.5)
        self.assertEqual(w.zustand, VOLL)
        w.lauf(2 * 3600 - 100, dt=0.5)
        vorher = len(w.verlauf)
        w.lauf(200)
        self.assertEqual([z for _, z, _ in w.verlauf[vorher:] if z != NACHSEHEN][:2], [PRUEFEN, VOLL])

    def test_homemy_haelt_an(self):
        w = Welt(prozent=60.0).andocken()
        w.lauf(5)
        w.hold = True
        w.lauf(8)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (VERSORGEN, 'kein Strom', True, False))
        w.lauf(2 * 3600, dt=1.0)
        self.assertNotIn(FEHLER, [z for _, z, _ in w.verlauf])
        self.assertIn(NACHSEHEN, [z for _, z, _ in w.verlauf])
        self.assertAlmostEqual(w.prozent, 60.0, delta=0.05)
        w.hold, w.stop = False, True
        w.lauf(0.7)
        w.stop = False
        self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 1.5)

    def test_ein_zu_leerer_akku_wird_nicht_geladen(self):
        """Unter rund 25,5 V hält der Ladebaustein sein Relais offen. Der Rechner wird trotzdem versorgt."""
        w = Welt(prozent=-9.0).andocken()
        w.lauf(10)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.strom), (VERSORGEN, 'kein Strom', True, 0.0))

    def test_ein_akku_der_nie_voll_wird(self):
        w = Welt(prozent=30.0).andocken()
        w.lauf(5)

        def halten():
            w.prozent = 30.0
            return w.zustand == FEHLER
        while w.t < 30 * 3600 and w.zustand != FEHLER:
            w.lauf(60, dt=0.01 if w.zustand == PRUEFEN else 5.0, bis=lambda: halten() or w.zustand == PRUEFEN)
            if w.zustand == PRUEFEN:
                w.lauf(3, bis=lambda: w.zustand != PRUEFEN)
        w.lauf(0.1)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (FEHLER, 'wird nicht voll', True, False))
        self.assertGreater(w.t, 19 * 3600)


class Fehlerfaelle(unittest.TestCase):
    def danach(self, w, grund, netz_an=True):
        """Der Fehler steht fest, Akku + ist aus. Fährt HomeMY weg, ist alles aus."""
        w.lauf(6)
        self.assertEqual((w.zustand, w.netz_an, w.akku_an), (FEHLER, netz_an, False), w.verlauf)
        self.assertIn(grund, w.ablauf.grund)
        w.roboter = False
        w.lauf(3)
        self.assertEqual((w.zustand, w.unter_spannung), (LEER, False))

    def test_ein_defektes_bauteil_im_roboter_wird_bei_jedem_andocken_gefunden(self):
        self.danach(Welt().andocken(relais_klebt=True), 'Relais im Roboter')
        self.danach(Welt().andocken(diode_durch=True), 'Diode', netz_an=False)          # sonst läge Akku-Plus am Kontakt

    def test_die_diode_im_roboter_legiert_durch_waehrend_er_steht(self):
        w = Welt(prozent=60.0).andocken()
        w.lauf(5)
        w.hold = True
        w.lauf(10)
        w.diode_durch, w.hold = True, False
        self.assertLess(w.lauf(5, bis=lambda: not w.netz_an), 1.0)          # ohne Netz + öffnet das Relais im Roboter
        self.assertEqual((w.zustand, w.ablauf.grund, w.k2), (FEHLER, 'Diode im Roboter sperrt nicht', False))

    def test_falsches_oder_fehlendes_ladegeraet(self):
        for volt, grund in ((54.6, 'falsches'), (25.2, 'kein'), (43.2, 'Ladegerät: 43.2'), (40.2, 'Ladegerät: 40.2')):
            self.danach(Welt(lader_v=volt).andocken(), grund)
        w = Welt(lader_v=54.6).andocken()
        an = []
        w.lauf(10, bis=lambda: an.append(w.akku_an))
        self.assertFalse(any(an))                                           # 54,6 V kommen nie an die Kontakte
        self.danach(Welt().andocken(ohne_lader=True), 'kein Ladegerät')

    def test_nach_einem_netzausfall_kommt_das_ladegeraet_spaeter(self):
        w = Welt().andocken(ohne_lader=True)
        w.lauf(30)
        self.assertEqual(w.zustand, FEHLER)
        w.ohne_lader = False
        self.assertLess(w.lauf(30, bis=lambda: w.zustand == LADEN), 15)

    def test_messmodul_stumm(self):
        self.danach(Welt().andocken(modul_stumm=True), 'Messmodul')
        w = Welt().andocken()
        w.lauf(5)
        w.modul_stumm = True
        w.lauf(0.05)                                                        # ein paar Lesefehler machen nichts
        self.assertEqual(w.zustand, LADEN)
        self.danach(w, 'Messmodul')

    def test_kurzschluss_an_netz_plus(self):
        """Drei Versuche von höchstens 70 ms, dann bleibt es aus. Beim Laden schaltet es gleich ab."""
        w, an = Welt().andocken(kurzschluss=True), []
        w.lauf(40, bis=lambda: an.append(w.netz_an))
        self.assertEqual((w.zustand, w.ablauf.grund, w.unter_spannung), (FEHLER, 'Netz + bleibt aus', False))
        self.assertLessEqual(sum(an), 3 * 7)
        w = Welt().andocken()
        w.lauf(5)
        w.kurzschluss = True
        self.assertLess(w.lauf(1, bis=lambda: not w.unter_spannung), 0.05)

    def test_kurzschluss_und_nebenschluss_an_akku_plus(self):
        """Metall oder Flüssigkeit zwischen den Kontakten. Der Kurzschluss fällt gleich auf, was nur wenig leitet bei der nächsten Prüfung."""
        w = Welt().andocken()
        w.lauf(5)
        w.nebenschluss = 0.5
        self.assertLess(w.lauf(5, bis=lambda: not w.akku_an), 1.2)
        self.assertIn('Kurzschluss', w.ablauf.grund)
        for ohm in (21.0, 100.0, 500.0):
            w = Welt().andocken()
            w.lauf(5)
            w.nebenschluss = ohm
            w.lauf(1795, dt=0.5)
            w.lauf(20)
            self.assertEqual((w.zustand, w.akku_an), (FEHLER, False), ohm)
            self.assertIn('Strom an Akku +', w.ablauf.grund)

    def test_ein_eigener_schalter_sperrt_nicht(self):
        """Jeder einzelne Fehler fällt beim nächsten Andocken auf, und die Kontakte bleiben spannungslos: Der andere sperrt noch."""
        for defekt, grund in (('q1_durch', 'Q1'), ('q3_durch', 'Q3'), ('k1_klebt', 'K1'), ('sperre_defekt', 'Sperre')):
            w, an = Welt(), []
            setattr(w, defekt, True)
            self.assertTrue(nie_spannung(w, 20), defekt)
            w.roboter = True
            w.lauf(4, bis=lambda: an.append(w.unter_spannung))
            self.assertEqual(w.zustand, FEHLER, defekt)
            self.assertIn(grund, w.ablauf.grund)
            self.assertLess(sum(an) * 0.01, 0.07, defekt)                   # nur während der Prüfung selbst
            self.assertEqual(w.stoesse, 0, defekt)                          # auch das Relais leidet dabei nicht
            w.lauf(60, dt=0.05, bis=lambda: an.append(w.unter_spannung))
            self.assertFalse(an[-1])
        w = Welt()
        w.q1_durch = w.k1_klebt = True                                      # beide zugleich: das kann nur noch gemeldet werden
        w.lauf(4)
        self.assertEqual((w.zustand, w.ablauf.grund, w.aus), (FEHLER, 'Station defekt: Netz +', (True, False, False, False)))

    def test_ein_schalter_legiert_durch_waehrend_homemy_steht(self):
        """Dann hilft nur noch das Relais, und das schaltet spätestens nach einer Sekunde alles ab."""
        for wie in ('voll', 'zu warm', 'HomeMY hält an'):
            w = Welt(prozent=99.0 if wie == 'voll' else 60.0).andocken()
            w.lauf(70)
            w.celsius, w.hold = 44.0 if wie == 'zu warm' else 22.0, wie == 'HomeMY hält an'
            w.lauf(20)
            self.assertFalse(w.akku_an, wie)
            w.q3_durch, w.hold = True, False
            self.assertLess(w.lauf(5, bis=lambda: not w.unter_spannung), 1.0, wie)
            self.assertEqual((w.zustand, w.ablauf.grund), (FEHLER, 'Station: Q3' if w.strom or wie != 'voll' else w.ablauf.grund), wie)

    def test_der_vergleicher_gibt_ohne_homemy_frei(self):
        w = Welt().dann(oben_defekt=True)
        w.lauf(5)
        self.assertEqual((w.zustand, w.ablauf.grund, w.unter_spannung), (FEHLER, 'Station defekt: Vergleicher', False))
        w.roboter = True
        self.assertTrue(nie_spannung(w, 10))

    def test_ein_schlechter_kontakt_im_minus(self):
        w = Welt(minus_ohm=0.017).andocken()
        w.lauf(20)
        self.assertEqual(w.zustand, LADEN)
        w.minus_ohm = 0.1
        self.assertLess(w.lauf(10, bis=lambda: not w.unter_spannung), 4.0)
        self.assertEqual((w.zustand, w.ablauf.grund), (FEHLER, 'Kontakt Minus schlecht'))

    def test_metall_zwischen_akku_plus_und_netz_plus(self):
        w = Welt().andocken()
        w.lauf(5)
        w.bruecke = True
        self.assertLess(w.lauf(1, bis=lambda: not w.unter_spannung), 0.06)
        w.lauf(5)
        self.assertEqual((w.zustand, w.ablauf.grund, w.unter_spannung), (FEHLER, 'Netz + zu hoch', False))

    def test_das_relais_schaltet_ohne_strom(self):
        """Zuerst ein und zuletzt aus, außer die Erkennung fehlt plötzlich."""
        w, vorher, wechsel = Welt().andocken(), [(False, False, False)], []

        def pruefe():
            if w.k1 != vorher[0][2] and w.frei:
                wechsel.append(w.k1)
                self.assertFalse(w.q1 or w.q3 or vorher[0][0] or vorher[0][1], (w.t, vorher))
            vorher[0] = w.q1, w.q3, w.k1
        w.lauf(5, bis=pruefe)
        w.bruecke = True
        w.lauf(1, bis=pruefe)
        self.assertEqual(wechsel, [True, False])

    def test_ueberstrom_und_ueberspannung(self):
        for strom, bplus, schritte, grund in ((3.5, 40.0, 21, 'Strom'), (1.5, 43.6, 1, 'Spannung'), (1.5, 42.8, 101, 'Spannung')):
            w, gebraucht, aus = Welt().andocken(), 0, None
            w.lauf(5)
            while w.zustand == LADEN and gebraucht < 300:
                gebraucht += 1
                aus = w.ablauf.schritt(w.ms(0.01 * gebraucht), w.messpunkt(), 24.0, 42.0, strom, bplus, (w.messpunkt(True), w.messpunkt(False)))
            self.assertAlmostEqual(gebraucht, schritte, delta=1 if schritte > 1 else 0)
            self.assertEqual(aus, (True, True, False, True))
            self.assertIn(grund, w.ablauf.grund)

    def test_ohne_neue_temperatur_wird_nicht_weiter_geladen(self):
        w = Welt().andocken()
        w.lauf(5)
        for i in range(1, 400):
            w.aus = aus = w.ablauf.schritt(w.ms(0.01 * i), w.messpunkt(), 24.0, 42.0, 2.0 * w.aus[2], 40.0 * w.aus[2])
        self.assertEqual((w.zustand, w.ablauf.grund, aus), (VERSORGEN, 'Temperatur', (True, True, False, True)))

    def test_tausend_zufaellige_stoerungen(self):
        """Ohne gültige Erkennung ist nie länger als 30 ms etwas an, was auch passiert. Und das Relais schließt nie auf einen geladenen Knoten."""
        w, seit = Welt(), [0.0]

        def pruefe():
            erkannt = w.roboter and not w.stop
            seit[0] = w.t if erkannt else seit[0]
            self.assertFalse(w.unter_spannung and w.t - seit[0] > 0.0301, (w.t, w.verlauf[-4:]))
        for _ in range(1000):
            name = w.zufall.choice(('roboter', 'roboter', 'roboter', 'stop', 'hold', 'kurzschluss', 'modul_stumm', 'ohne_lader', 'relais_klebt', 'diode_durch', 'bruecke', 'q1_durch', 'q3_durch'))
            setattr(w, name, w.zufall.random() < (0.7 if name == 'roboter' else 0.25))
            w.fremd = None                                                  # zwischen HomeMY und einem Finger liegt immer ein Moment
            w.lauf(0.05, bis=pruefe)
            w.fremd = w.zufall.choice((None, None, 3e3, 1e4))
            w.lauf(w.zufall.uniform(0.05, 3.0), bis=pruefe)
        self.assertEqual(w.stoesse, 0)


class ZweiteRunde(unittest.TestCase):
    """Was der Prüfer E in der zweiten Fassung gefunden hat, siehe elektronik/PRUEFBERICHT.md."""

    def test_am_messpunkt_ist_sofort_alles_eingeschwungen(self):
        for celsius in (-5.0, 0.0, 25.0, 45.0, 60.0):
            w = Welt(celsius=celsius).dann(roboter=True)
            self.assertLess(abs(w.messpunkt(False, ms=0.3) - w.messpunkt(False)), 0.004, celsius)                   # erlaubt sind 15 mV
            self.assertAlmostEqual(grad(kennung(w.messpunkt(True), w.messpunkt(False, ms=0.2))[1]), celsius, delta=0.5)

    def test_diese_welt_haette_den_schwersten_fehler_bemerkt(self):
        """Mit dem Filter des Vergleichers am Messpunkt erkannte die Station niemanden."""
        w = Welt(celsius=25.0).andocken(netz=Messnetz(R17=47e3, C4=220e-9))
        self.assertGreater(abs(w.messpunkt(False, ms=0.3) - w.messpunkt(False)), 0.1)
        self.assertTrue(nie_spannung(w, 30))

    def test_ein_leitender_film_haelt_nichts_eingeschaltet(self):
        """Urin oder Salzwasser zwischen R und Minus, dann schiebt jemand HomeMY weg: Der Messpunkt bleibt im erlaubten Bereich, auch für die Hardware."""
        for ohm in (3e3, 6e3, 1e4, 2e4, 4e4, 1e5):
            for wie in ('laden', 'voll', 'kein Ladegerät'):
                w = Welt(prozent=99.0 if wie == 'voll' else 60.0).andocken(ohne_lader=wie == 'kein Ladegerät')
                w.lauf(70)
                self.assertTrue(w.netz_an, (ohm, wie))
                w.film, w.roboter = ohm, False
                self.assertLess(w.lauf(5, bis=lambda: not w.unter_spannung), 0.35, (ohm, wie))
                self.assertTrue(nie_spannung(w, 30), (ohm, wie))

    def test_nach_der_pause_beginnt_sie_von_selbst(self):
        w = Welt()
        for _ in range(6):                                                  # beim sechsten Anlauf steht er ruhig
            w.roboter = False
            w.lauf(0.1)
            w.roboter = True
            w.lauf(1.2)
        w.lauf(20)
        self.assertEqual((w.zustand, w.ablauf.grund, w.unter_spannung), (FEHLER, 'Kontakt wackelt', False))
        self.assertLess(w.lauf(700, bis=lambda: w.zustand == LADEN), 600)

    def test_ein_kurzschluss_der_auch_den_pico_ausschaltet(self):
        """Er vergisst dabei alles, nur der Zähler im Flash bleibt. Nach drei Versuchen zehn Minuten Ruhe."""
        w = Welt().andocken(kurzschluss=True, hiccup=True)
        w.lauf(300)
        self.assertEqual((w.aussetzer, w.zustand, w.ablauf.grund), (3, FEHLER, 'Netz + bleibt aus'))
        w.kurzschluss = False
        self.assertLess(w.lauf(700, bis=lambda: w.zustand == LADEN), 400)
        self.assertEqual(w.gemerkt, 0)

    def test_nach_langer_pause_zaehlt_sie_die_ladezeit_neu(self):
        w = Welt(prozent=60.0).andocken()
        w.lauf(5)
        w.hold = True
        w.lauf(12 * 3600, dt=1.0)
        w.hold, w.stop = False, True
        w.lauf(0.7)
        w.stop = False
        self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 1.5)
        w.lauf(1200, dt=0.5)
        self.assertEqual(w.zustand, LADEN)

    def test_nur_das_ladegeraet_faellt_aus(self):
        w = Welt().andocken()
        w.lauf(5)
        w.ohne_lader = True
        w.lauf(10)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (FEHLER, 'kein Ladegerät', True, False))
        w.ohne_lader = False
        self.assertLess(w.lauf(30, bis=lambda: w.zustand == LADEN), 15)

    def test_der_kondensator_des_ladegeraets_gilt_nicht_als_ueberstrom(self):
        w = Welt().andocken(stoss_a=12.0)
        w.lauf(20)
        self.assertEqual((w.zustand, [g for _, _, g in w.verlauf if g]), (LADEN, []))


class DritteRunde(unittest.TestCase):
    """Was derselbe Prüfer danach noch gefunden hat."""

    def test_salzwasser_zwischen_den_kontakten_gilt_nicht_lange_als_homemy(self):
        """Metall in Salzwasser hat selbst eine Spannung, manchmal fast die von HomeMY. Beim Laden fällt es auf, weil kein Strom mehr fließt, sonst fast
        immer, weil die Temperatur springt. Wer übrig bleibt, den findet die nächste Prüfung."""
        z = random.Random(11)
        for wie in ('laden', 'voll'):
            vorlage, zellen, bleiben = Welt(prozent=60.0 if wie == 'laden' else 99.0).andocken(), 0, []
            vorlage.lauf(70)
            self.assertIn(vorlage.zustand, (LADEN,) if wie == 'laden' else (VOLL, VERSORGEN))
            while zellen < 120:
                eigen, je_dekade, null = z.uniform(0.0, 0.4), z.uniform(0.12, 0.26), 10 ** z.uniform(-9, -5)         # zwei Grenzflächen, je 0,06 bis 0,13 V
                reihe, farad = 10 ** z.uniform(2.5, 4.6), 10 ** z.uniform(-6.3, -4.3)

                def durch(v, e=eigen, d=je_dekade, n=null):
                    return n * (10 ** (max(-3.0, min(3.0, v - e)) / d) - 10 ** (-max(-3.0, min(3.0, v - e)) / d))
                w = copy.copy(vorlage)
                w.ablauf, w.verlauf, w.zufall, w.roboter, w.nass = copy.copy(vorlage.ablauf), [], random.Random(zellen), False, (reihe, farad, durch)
                w.zelle = eigen
                for _ in range(40):
                    w.messpunkt(True, dt=0.02)
                if not 1.995 < w.messpunkt(True) < 3.082:                   # das trennt schon die Hardware
                    continue
                zellen += 1
                w.lauf(7.5 if wie == 'laden' else 1.0)
                if w.unter_spannung:
                    bleiben.append((reihe, eigen))
                    self.assertEqual(wie, 'voll')
                elif zellen % 10 == 0:
                    self.assertTrue(nie_spannung(w, 5))
            self.assertLessEqual(len(bleiben), 6, (wie, bleiben))           # von 120, die im Bereich der Hardware liegen

    def test_springt_die_temperatur_prueft_sie_alles_neu(self):
        w = Welt(celsius=20.0).andocken()
        w.lauf(5)
        w.celsius = 30.0                                                    # ein anderer Kontaktwiderstand sähe genauso aus
        self.assertLess(w.lauf(1, bis=lambda: not w.unter_spannung), 0.45)
        self.assertLess(w.lauf(5, bis=lambda: w.zustand == LADEN), 1.6)
        self.assertAlmostEqual(w.ablauf.temperatur, 30.0, delta=0.3)
        for _ in range(600):                                                # langsam darf sie steigen
            w.celsius += 0.01
            w.lauf(0.1)
        self.assertEqual([z for t, z, _ in w.verlauf if t > 12], [])

    def test_sperrt_die_hardware_dazwischen_beginnt_sie_neu(self):
        """main.py hat dann schon alles selbst ausgeschaltet. Auch das Relais bleibt nicht angesteuert, sonst schlösse es wieder auf Spannung."""
        w = Welt().andocken()
        w.lauf(5)
        w.lauf(0.1)
        aus = w.ablauf.schritt(w.ms(0.01), w.messpunkt(), 24.0, 42.0, 2.0, 38.0, None, True, True, None, True)
        self.assertEqual((aus, w.zustand), ((True, False, False, False), LEER))
        w.aus = aus
        self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 1.5)
        self.assertEqual(w.stoesse, 0)

    def test_das_ladegeraet_ist_kurz_weg(self):
        for sekunden in (1.5, 3.0, 5.0, 8.0):
            w = Welt().andocken()
            w.lauf(5)
            w.ohne_lader = True
            w.lauf(sekunden)
            w.ohne_lader = False
            w.lauf(590, dt=0.5)
            w.lauf(30)
            self.assertEqual(w.zustand, LADEN, sekunden)


class Kleinigkeiten(unittest.TestCase):
    def test_licht(self):
        for zustand in (LEER, LADEN, VOLL, FEHLER, VERSORGEN, NACHSEHEN, PRUEFEN):
            for t in (0, 1000, 3000):
                self.assertTrue(all(0.0 <= f <= 1.0 for f in licht(zustand, t)))
        self.assertGreater(licht(LADEN, SEIT + 1000)[0], 2 * licht(LADEN, SEIT + 3000)[0])

    def test_ina228(self):
        class Bus:
            inhalt = {0x3F: b'\x22\x81', 4: ((96000 << 4) & 0xFFFFFF).to_bytes(3, 'big'), 5: ((215040 << 4) & 0xFFFFFF).to_bytes(3, 'big')}

            def readfrom_mem(self, adresse, register, laenge):
                return self.inhalt[register]
        strom, volt = Ina228(Bus()).lesen()
        self.assertAlmostEqual(strom, 2.0, places=4)
        self.assertAlmostEqual(volt, 42.0, places=4)
        Bus.inhalt[4] = ((-4800 << 4) & 0xFFFFFF).to_bytes(3, 'big')
        self.assertAlmostEqual(Ina228(Bus()).lesen()[0], -0.1, places=4)
        Bus.inhalt[0x3F] = b'\x00\x00'
        self.assertEqual(Ina228(Bus()).lesen(), (None, None))

    def test_wuensche_des_rechners(self):
        w = Wunsch()
        self.assertEqual(w.jetzt(SEIT + 0), (False, False))
        w.zeichen('want stop=1 hold=0\nwant st', SEIT + 1000)
        w.zeichen('op=0 hold=1\r\n', SEIT + 1100)
        self.assertEqual(w.jetzt(SEIT + 1200), (False, True))
        w.zeichen('unsinn\nwant stop=2 hold=1\n' + 'x' * 500, SEIT + 1300)
        self.assertEqual(w.jetzt(SEIT + 1400), (False, True))
        self.assertLessEqual(len(w.rest), 80)
        self.assertEqual(w.jetzt(SEIT + 3200), (False, False))                      # niemand wiederholt ihn: die Station lädt allein

    def test_zeile_passt_zum_roboter(self):
        """Dieselbe Zeile liest homemy_docking."""
        sys.path.insert(0, os.path.join(HIER, '..', '..', '..', '..', 'src', 'homemy_docking'))
        from homemy_docking.module_link import ModuleState, read_line, wish_line
        self.assertEqual(read_line(zustandszeile(True, False, True, 23.44)), ModuleState(True, False, True, 23.4))
        self.assertEqual(read_line(zustandszeile(False, False, False, grad2(0.999))), ModuleState(False, False, False, None))
        w = Wunsch()
        w.zeichen(wish_line(True, False), SEIT)
        self.assertEqual(w.jetzt(SEIT + 100), (True, False))
        self.assertAlmostEqual(grad2(0.5), 25.0, places=3)
        self.assertAlmostEqual(grad2(2052 / (2052 + 4700)), 45.0, delta=0.05)           # Tabelle des Fühlers, Vishay 29094


if __name__ == '__main__':
    unittest.main()
