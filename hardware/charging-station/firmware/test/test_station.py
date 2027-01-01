"""Die Station und der Ladebaustein gegen eine nachgebildete Welt: Kontakte, Akku, Ladegerät, Hardware-Sperre. Gerechnet, nichts gemessen.

    python3 -m unittest discover -s test        vom Ordner firmware aus; mit micropython prüft pruefe_micropython.py dieselben Programme
"""
import math
import os
import random
import sys
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HIER, '..', 'station'), os.path.join(HIER, '..', 'ladebaustein')]

from ablauf import FEHLER, LADEN, LEER, NACHSEHEN, VERSORGEN, VOLL, Ablauf, Werte, grad, licht  # noqa: E402
from ina228 import Ina228  # noqa: E402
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


class Welt:
    """Was an den Klemmen der Stationsplatine hängt."""

    def __init__(self, prozent=40.0, celsius=22.0, lader_v=42.0, werte=Werte, rauschen=0.004):
        self.ablauf, self.t, self.aus, self.zufall = Ablauf(werte), 0.0, (True, False, False, False), random.Random(1)
        self.prozent, self.celsius, self.lader_v, self.rauschen = prozent, celsius, lader_v, rauschen
        self.roboter = self.stop = self.hold = self.relais_klebt = self.diode_durch = self.kurzschluss = self.modul_stumm = False
        self.fremd, self.ohne_lader = None, False                            # fremd: ein Widerstand in Ohm an R
        self.q1_durch = self.q3_durch = self.k1_klebt = self.sperre_defekt = self.bruecke = False      # Fehler in der Station selbst; Metall von B+ nach S+
        self.r_f, self.netz_an, self.akku_an, self.strom = 3.3, False, False, 0.0
        self.verlauf = []

    def messpunkt(self):
        ohm = Werte.feste if self.aus[0] else 82_000.0
        if self.roboter and self.stop:
            return 0.2 + 3.1 * 2200 / (2200 + ohm)
        if self.roboter:
            fuehler = 4700 * math.exp(3977 * (1 / (self.celsius + 273.15) - 1 / 298.15)) + 2200
            return 1.235 + 2.065 * fuehler / (fuehler + ohm)
        return 3.3 if self.fremd is None else 3.3 * (self.fremd + 2200) / (self.fremd + 2200 + ohm)

    def klemmen(self, dt):
        """Strom und Spannungen nach den Schaltern. Die Hardware gibt nur im Fenster frei, mit 10 ms Filter."""
        punkt = self.messpunkt()
        self.r_f += (punkt - self.r_f) * min(1.0, dt / 0.010)
        frei = 2.167 < self.r_f < 2.975 or self.sperre_defekt
        self.frei, self.k1 = frei, bool(frei and self.aus[3] or self.k1_klebt)
        self.q1, self.q3 = bool(frei and self.aus[1] or self.q1_durch), bool(frei and self.aus[2] or self.q3_durch)
        self.netz_an, self.akku_an = self.k1 and self.q1, self.k1 and self.q3
        netz = 24.0 if self.netz_an and not self.kurzschluss else 0.0
        akku_v, lader = ruhe(self.prozent), 0.0 if self.ohne_lader else self.lader_v
        relais = self.roboter and (self.relais_klebt or netz > 18.0 and not self.hold and akku_v + 0.1 * self.strom < 42.6)
        self.strom = 0.0
        if self.akku_an and relais:
            self.strom = max(0.0, min(2.0, (lader - 0.45 - akku_v) / 0.35))
        bplus = (min(lader, akku_v + 0.45 + 0.35 * self.strom) if self.strom else lader) if self.akku_an else akku_v if relais and self.diode_durch else 0.0
        if self.bruecke and self.akku_an:
            netz = bplus = 33.0
        self.prozent = min(100.0, self.prozent + self.strom * dt / 3600 / 17.5 * 100)
        return punkt, netz, lader, bplus

    def lauf(self, sekunden, dt=0.01, bis=None):
        """Bis die Zeit um ist oder `bis` zutrifft. Sagt, wie lange es gedauert hat."""
        beginn, r = self.t, lambda breite: self.zufall.gauss(0, breite)
        while self.t - beginn < sekunden - 1e-9:
            self.t += dt
            punkt, netz, lader, bplus = self.klemmen(dt)
            modul = (None, None) if self.modul_stumm else (self.strom + r(0.003), bplus + r(0.003))
            self.aus = self.ablauf.schritt(self.t, punkt + r(self.rauschen), netz * (1 + r(0.005)), lader * (1 + r(0.005)), *modul)
            stand = self.ablauf.zustand, self.ablauf.grund
            if not self.verlauf or self.verlauf[-1][1:] != stand:
                self.verlauf.append((self.t, *stand))
            if bis and bis():
                break
        return self.t - beginn

    @property
    def zustand(self):
        return self.ablauf.zustand

    def andocken(self, **womit):
        self.lauf(1.0)
        for name, wert in womit.items():
            setattr(self, name, wert)
        self.roboter = True
        return self


class Erkennung(unittest.TestCase):
    def test_rechnet_die_temperatur_richtig(self):
        self.assertAlmostEqual(grad(2.491), 25.0, delta=0.2)
        self.assertAlmostEqual(grad(2.242), 45.0, delta=0.3)
        self.assertAlmostEqual(grad(2.893), 0.0, delta=0.4)
        for unsinn in (0.0, 1.2, 3.3):
            self.assertIsNone(grad(unsinn))

    def test_ohne_roboter_bleibt_alles_aus(self):
        """Offen, Kurzschluss, nasser Finger, Münze, Draht: an den Kontakten liegt nie Spannung."""
        for fremd in (None, 0.0, 100.0, 1e3, 4e3, 6.9e3, 1e4, 2e4, 3e4, 4e4, 1e5, 1e6):
            w = Welt()
            w.fremd = fremd
            an = []
            w.lauf(20, bis=lambda: an.append(w.netz_an or w.akku_an))
            self.assertFalse(any(an), fremd)
            self.assertEqual(w.ablauf.zustand in (LEER, 'pruefen'), True, fremd)

    def test_ein_finger_der_zittert(self):
        w, an = Welt(), []
        for _ in range(400):
            w.fremd = w.zufall.choice((None, 2e3, 5e3, 1e4, 2e4, 4e4))
            w.lauf(w.zufall.uniform(0.02, 0.6), bis=lambda: an.append(w.netz_an or w.akku_an))
        self.assertFalse(any(an))


class Andocken(unittest.TestCase):
    def test_versorgt_nach_hoechstens_anderthalb_sekunden_und_laedt(self):
        for celsius in (6.0, 22.0, 39.0):
            w = Welt(celsius=celsius).andocken()
            self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 1.5)
            w.lauf(1)
            self.assertAlmostEqual(w.strom, 2.0, delta=0.01)
            self.assertAlmostEqual(w.ablauf.temperatur, celsius, delta=1.0)

    def test_zu_kalt_oder_zu_warm_wird_nur_versorgt(self):
        for celsius, wieder in ((0.5, 7.0), (44.5, 38.0)):
            w = Welt(celsius=celsius).andocken()
            w.lauf(5)
            self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (VERSORGEN, 'Temperatur', True, False))
            w.celsius = wieder
            self.assertLess(w.lauf(10, bis=lambda: w.zustand == LADEN), 5)

    def test_wird_beim_laden_zu_warm(self):
        w = Welt().andocken()
        w.lauf(5)
        for zehntel in range(220, 460):
            w.celsius = zehntel / 10
            w.lauf(0.3)
            if w.zustand != LADEN:
                break
        self.assertLess(w.celsius, 45.0)
        self.assertEqual((w.zustand, w.netz_an, w.strom), (VERSORGEN, True, 0.0))

    def test_abziehen_und_stop_schalten_sofort_ab(self):
        for wie in ('roboter', 'stop'):
            w = Welt().andocken()
            w.lauf(5)
            self.assertTrue(w.netz_an and w.akku_an)
            setattr(w, wie, wie == 'stop')
            self.assertLessEqual(w.lauf(1, bis=lambda: not w.netz_an and not w.akku_an), 0.03, wie)
            w.lauf(5)
            self.assertEqual((w.zustand, w.netz_an, w.akku_an), (LEER, False, False))

    def test_das_programm_haengt(self):
        """Dann trennt die Hardware allein."""
        w = Welt().andocken()
        w.lauf(5)
        w.ablauf.schritt = lambda *_: (True, True, True, True)
        w.roboter = False
        self.assertLess(w.lauf(1, bis=lambda: not w.netz_an and not w.akku_an), 0.03)

    def test_nach_stop_beginnt_es_neu(self):
        w = Welt().andocken()
        w.lauf(5)
        w.stop = True
        w.lauf(0.7)
        w.stop = False
        self.assertLess(w.lauf(3, bis=lambda: w.zustand == LADEN), 1.5)

    def test_prellende_kontakte(self):
        w = Welt()
        for _ in range(60):
            w.roboter = not w.roboter
            w.lauf(w.zufall.uniform(0.005, 0.1))
        w.roboter = True
        w.lauf(3)
        self.assertEqual(w.zustand, LADEN)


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
        w.lauf(4 * 3600, dt=1.0)                                            # voll: kurze Blicke, kein neues Laden
        self.assertNotIn(LADEN, [z for _, z, _ in w.verlauf[w.verlauf.index(next(v for v in w.verlauf if v[1] == VOLL)):]])
        self.assertLess(w.prozent, 99.0)
        w.prozent = 85.0                                                    # der Akku ist inzwischen leerer geworden
        self.assertLess(w.lauf(3600, dt=1.0, bis=lambda: w.zustand == LADEN), 1900)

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

    def test_ein_akku_der_nie_voll_wird(self):
        w = Welt(prozent=30.0).andocken()
        w.lauf(5)
        halten = lambda: setattr(w, 'prozent', 30.0) or w.zustand == FEHLER
        w.lauf(30 * 3600, dt=5.0, bis=halten)
        w.lauf(0.1)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (FEHLER, 'wird nicht voll', True, False))


class Fehlerfaelle(unittest.TestCase):
    def nur_versorgt(self, w, grund):
        w.lauf(6)
        self.assertEqual((w.zustand, w.netz_an, w.akku_an), (FEHLER, True, False), w.verlauf)
        self.assertIn(grund, w.ablauf.grund)
        w.roboter = False
        w.lauf(3)
        self.assertEqual((w.zustand, w.netz_an, w.akku_an), (LEER, False, False))

    def test_ein_defektes_bauteil_im_roboter_wird_bei_jedem_andocken_gefunden(self):
        self.nur_versorgt(Welt().andocken(relais_klebt=True), 'Relais')
        self.nur_versorgt(Welt().andocken(diode_durch=True), 'Diode')

    def test_falsches_oder_fehlendes_ladegeraet(self):
        for volt, grund in ((54.6, 'falsches'), (25.2, 'kein'), (43.2, 'Ladegerät: 43.2'), (40.2, 'Ladegerät: 40.2')):
            self.nur_versorgt(Welt(lader_v=volt).andocken(), grund)
        w = Welt(lader_v=54.6).andocken()
        an = []
        w.lauf(10, bis=lambda: an.append(w.akku_an))
        self.assertFalse(any(an))                                           # 54,6 V kommen nie an die Kontakte
        self.nur_versorgt(Welt().andocken(ohne_lader=True), 'kein Ladegerät')

    def test_messmodul_stumm(self):
        self.nur_versorgt(Welt().andocken(modul_stumm=True), 'Messmodul')
        w = Welt().andocken()
        w.lauf(5)
        w.modul_stumm = True
        self.nur_versorgt(w, 'Messmodul')

    def test_kurzschluss_an_netz_plus(self):
        """Drei Versuche, dann bleibt es aus. Beim Laden schaltet es gleich ab."""
        w = Welt().andocken(kurzschluss=True)
        w.lauf(40)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (FEHLER, 'Netz + bleibt aus', False, False))
        w = Welt().andocken()
        w.lauf(5)
        w.kurzschluss = True
        self.assertLess(w.lauf(1, bis=lambda: not w.netz_an and not w.akku_an), 0.05)

    def test_ein_eigener_schalter_sperrt_nicht(self):
        """Jeder einzelne Fehler fällt beim nächsten Andocken auf, und die Kontakte bleiben spannungslos: Der andere sperrt noch."""
        for defekt, grund in (('q1_durch', 'Q1'), ('q3_durch', 'Q3'), ('k1_klebt', 'K1'), ('sperre_defekt', 'Sperre')):
            w, an = Welt(), []
            setattr(w, defekt, True)
            w.lauf(20, bis=lambda: an.append(w.netz_an or w.akku_an))
            self.assertFalse(any(an), defekt)
            w.roboter = True
            w.lauf(4, bis=lambda: an.append(w.netz_an or w.akku_an))
            self.assertEqual(w.zustand, FEHLER, defekt)
            self.assertIn(grund, w.ablauf.grund)
            self.assertLess(sum(an) * 0.01, 0.07, defekt)                   # nur während der Prüfung selbst
            w.lauf(60, dt=0.05, bis=lambda: an.append(w.netz_an or w.akku_an))
            self.assertFalse(an[-1])
        w = Welt()
        w.q1_durch = w.k1_klebt = True                                      # beide zugleich: das kann nur noch gemeldet werden
        w.lauf(4)
        self.assertEqual((w.zustand, w.ablauf.grund, w.aus), (FEHLER, 'Schalter Netz +', (True, False, False, False)))

    def test_metall_zwischen_akku_plus_und_netz_plus(self):
        w = Welt().andocken()
        w.lauf(5)
        w.bruecke = True
        self.assertLess(w.lauf(1, bis=lambda: not w.netz_an and not w.akku_an), 0.06)
        w.lauf(5)
        self.assertEqual((w.zustand, w.ablauf.grund, w.netz_an, w.akku_an), (FEHLER, 'Netz + zu hoch', False, False))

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
        for strom, bplus, schritte, grund in ((3.5, 40.0, 1, 'Strom'), (1.5, 43.6, 1, 'Spannung'), (1.5, 42.8, 101, 'Spannung')):
            w, gebraucht, aus = Welt().andocken(), 0, None
            w.lauf(5)
            while w.zustand == LADEN and gebraucht < 300:
                gebraucht += 1
                aus = w.ablauf.schritt(w.t + 0.01 * gebraucht, w.messpunkt(), 24.0, 42.0, strom, bplus)
            self.assertAlmostEqual(gebraucht, schritte, delta=1 if schritte > 1 else 0)
            self.assertEqual(aus, (True, True, False, True))
            self.assertIn(grund, w.ablauf.grund)

    def test_tausend_zufaellige_stoerungen(self):
        """Ohne gültige Erkennung ist nie länger als 30 ms etwas an, was auch passiert."""
        w, seit = Welt(), [0.0]

        def pruefe():
            erkannt = w.roboter and not w.stop
            seit[0] = w.t if erkannt else seit[0]
            self.assertFalse((w.netz_an or w.akku_an) and w.t - seit[0] > 0.0301, (w.t, w.verlauf[-4:]))
        for _ in range(1000):
            name = w.zufall.choice(('roboter', 'roboter', 'roboter', 'stop', 'hold', 'kurzschluss', 'modul_stumm', 'ohne_lader', 'relais_klebt', 'diode_durch', 'bruecke', 'q1_durch', 'q3_durch'))
            setattr(w, name, w.zufall.random() < (0.7 if name == 'roboter' else 0.25))
            w.fremd = None                                                  # zwischen HomeMY und einem Finger liegt immer ein Moment
            w.lauf(0.05, bis=pruefe)
            w.fremd = w.zufall.choice((None, None, 3e3, 1e4))
            w.lauf(w.zufall.uniform(0.05, 3.0), bis=pruefe)


class Kleinigkeiten(unittest.TestCase):
    def test_licht(self):
        for zustand in (LEER, LADEN, VOLL, FEHLER, VERSORGEN, NACHSEHEN, 'pruefen'):
            for t in (0.0, 1.0, 3.0):
                self.assertTrue(all(0.0 <= f <= 1.0 for f in licht(zustand, t)))
        self.assertGreater(licht(LADEN, 1.0)[0], 2 * licht(LADEN, 3.0)[0])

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
        self.assertEqual(w.jetzt(0.0), (False, False))
        w.zeichen('want stop=1 hold=0\nwant st', 1.0)
        w.zeichen('op=0 hold=1\r\n', 1.1)
        self.assertEqual(w.jetzt(1.2), (False, True))
        w.zeichen('unsinn\nwant stop=2 hold=1\n' + 'x' * 500, 1.3)
        self.assertEqual(w.jetzt(1.4), (False, True))
        self.assertLessEqual(len(w.rest), 80)
        self.assertEqual(w.jetzt(3.2), (False, False))                      # niemand wiederholt ihn: die Station lädt allein

    def test_zeile_passt_zum_roboter(self):
        """Dieselbe Zeile liest homemy_docking."""
        sys.path.insert(0, os.path.join(HIER, '..', '..', '..', '..', 'src', 'homemy_docking'))
        from homemy_docking.module_link import ModuleState, read_line, wish_line
        self.assertEqual(read_line(zustandszeile(True, False, True, 23.44)), ModuleState(True, False, True, 23.4))
        self.assertEqual(read_line(zustandszeile(False, False, False, grad2(0.999))), ModuleState(False, False, False, None))
        w = Wunsch()
        w.zeichen(wish_line(True, False), 0.0)
        self.assertEqual(w.jetzt(0.1), (True, False))
        self.assertAlmostEqual(grad2(0.5), 25.0, places=3)


if __name__ == '__main__':
    unittest.main()
