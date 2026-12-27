"""Tests des Schritttests mit einem nachgebildeten Motor, der Rampen faehrt, zu weit laeuft und zurueckkommt.

    python3 -m unittest discover -s tools/radmotortest

rampe "wechsel": Jeder Tempowechsel dauert 99 ms. rampe "neu": Er rechnet die Rampe aus dem neuen Tempo und bremst auf ein kleines
nur langsam. Welcher der echte ist, soll der Versuch zeigen; hier muss die Auswertung beide auseinanderhalten.
"""
import json
import math
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import radmotortest as r  # noqa: E402
import schritttest as s  # noqa: E402
from test_radmotortest import Motor  # noqa: E402

JE_U = 1000


class Schrittmotor(Motor):
    def __init__(self, ordner, rampe="wechsel", totzeit=0.01, stur=False, lage=70000.0, block=True, schweigt=(), **k):
        self.block, self.schweigt, self.starts = block, list(schweigt), 0
        self.rampe, self.totzeit, self.stur, self.nenn, self.wartet = rampe, totzeit, stur, 0.0, []
        self.wechselrate = self.bremsrate = 1.0
        super().__init__(ordner, **k)
        with self.schloss:
            self.reg.update({0x0011: JE_U, 0x0006: 0, 0x0007: 1})
            self.lage = lage

    def rechnen(self):
        jetzt = time.monotonic()
        while self.wartet and self.wartet[0][0] <= jetzt:
            zeit, befehl = self.wartet.pop(0)
            self.bis(zeit)
            self.uebernimm(*befehl)
        self.bis(jetzt)

    def bis(self, zeit):
        n = max(1, int((zeit - self.zeit) / 0.001))
        for _ in range(n):
            self.ruck((zeit - self.zeit) / n)
        self.zeit = zeit

    def uebernimm(self, was, nenn=0.0, ziel=None):
        alt = abs(self.v)
        if was == "ziel" and self.stur and self.v and (ziel - self.lage) * self.v < 0:
            self.ziel = self.lage + self.v * 1000                       # hoert nicht auf ein Ziel hinter sich
            return
        self.nenn, self.ziel = nenn, ziel
        neu = math.copysign(nenn, ziel - self.lage) if was == "ziel" else 0.0
        basis = nenn if self.rampe == "neu" else max(abs(neu - self.v), 1.0)
        self.wechselrate = (basis or alt or 1.0) / 0.099
        self.bremsrate = (nenn or alt or 1.0) / 0.099

    def ruck(self, h):
        if self.ziel is None:
            soll, rate = 0.0, self.bremsrate
        else:
            rest = self.ziel - self.lage
            if abs(rest) < 0.6 and abs(self.v) <= self.bremsrate * 0.004:
                self.lage, self.v = self.ziel, 0.0
                return
            frei = math.sqrt(2 * self.bremsrate * abs(rest))
            soll = math.copysign(min(self.nenn, frei), rest)
            rate = self.wechselrate if frei >= self.nenn else max(self.bremsrate, self.wechselrate)
        self.v += max(-rate * h, min(rate * h, soll - self.v))
        self.lage += self.v * h

    def antwort(self, f):
        if f[1] == 16 and f[3] == s.TEMPO and not self.block:
            return bytes((f[0], 0x90, 3))                               # Fehler 03, wie bei einem leeren Register
        self.starts += f[1] == 6 and f[2] << 8 | f[3] == r.BEFEHL
        if self.starts in self.schweigt:
            self.schweigt.remove(self.starts)
            return b""                                                  # diese Antwort geht verloren
        if f[1] == 6 and f[2] << 8 | f[3] == r.BEFEHL:
            wert, wann = f[4] << 8 | f[5], time.monotonic() + self.totzeit
            self.geschrieben.append((r.BEFEHL, wert))
            if wert == s.STARTBEFEHL:
                a, b = self.reg[0x24], self.reg[0x25]
                z = (b << 16 | a) if self.reg[0x19] else (a << 16 | b)
                nah = (z - int(self.lage) + (1 << 31)) % (1 << 32) - (1 << 31)      # wie der echte ueber den Ueberlauf hinweg
                self.wartet.append((wann, ("ziel", self.reg[0x23] / 60 * JE_U, self.lage + nah)))
            elif wert == s.STOPPBEFEHL:
                self.wartet.append((wann, ("halt",)))
            return f[:6]
        return super().antwort(f)


class Schritttest(unittest.TestCase):
    def lauf(self, nur, fahrt=None, antwort="JA", **motor):
        with tempfile.TemporaryDirectory() as ordner:
            m, gesagt, datei = Schrittmotor(ordner, **motor), [], Path(ordner) / "e.json"
            if fahrt:
                (Path(ordner) / "fahrt.json").write_text(json.dumps(fahrt))
            try:
                rc = s.main(["--port", m.port, "--nur", nur, "--ergebnis", str(datei)], lambda t: antwort if "JA" in t else "", gesagt.append)
                time.sleep(0.2)
                with m.schloss:
                    m.rechnen()
                    self.assertLess(abs(m.v), 20, "steht am Ende nicht")
                self.motor, self.text = m, "\n".join(str(g) for g in gesagt)
                return rc, json.loads(datei.read_text()) if datei.exists() else None
            finally:
                m.ende = True
                m.join()

    def test_the_time_before_it_turns_and_every_change_of_speed(self):
        rc, e = self.lauf("anlauf,tempo")
        self.assertEqual(rc, 0, self.text)
        self.assertAlmostEqual(e["ergebnis"]["anlauf"]["totzeit_ms"], 10, delta=8)
        for w in e["ergebnis"]["tempo"]["wechsel"]:
            self.assertTrue(w["erreicht"], w)
            self.assertAlmostEqual(w["dauer_ms"], 99, delta=40, msg=str(w))
            self.assertGreater(w["kleinstes_tempo_rpm"], 0.75 * min(w["von"], w["auf"]), w)

    def test_a_motor_that_brakes_slowly_to_a_low_speed_is_found_out(self):
        rc, e = self.lauf("anlauf,tempo", rampe="neu", totzeit=0.09)
        self.assertAlmostEqual(e["ergebnis"]["anlauf"]["totzeit_ms"], 90, delta=10)
        wechsel = {(w["von"], w["auf"]): w for w in e["ergebnis"]["tempo"]["wechsel"]}
        self.assertAlmostEqual(wechsel[(150, 30)]["dauer_ms"], 396, delta=70)
        self.assertLess(wechsel[(60, 150)]["dauer_ms"], 130)

    def test_a_motor_that_reacts_late_does_not_shoot_past_its_targets(self):
        """Fund der Fahr-Sitzung: Das zweite Ziel nach starkem Abbremsen lag zu nah, solange er das erste noch nicht umgesetzt hatte."""
        rc, e = self.lauf("tempo", totzeit=0.09)
        self.assertEqual(rc, 0, self.text)
        for w in e["ergebnis"]["tempo"]["wechsel"]:
            self.assertGreater(w["kleinstes_tempo_rpm"], 0.6 * min(w["von"], w["auf"]), w)

    def test_a_target_behind_the_shaft_and_one_that_is_too_near(self):
        rc, e = self.lauf("umkehr,nah")
        self.assertEqual(rc, 0, self.text)
        for w in e["ergebnis"]["umkehr"]["einzeln"]:
            self.assertEqual(w["urteil"], "kehrt um", w)
            self.assertLess(w["noch_vorwaerts_umdrehungen"], 0.15)
        nah = e["ergebnis"]["nah"]
        self.assertAlmostEqual(nah["ueber_das_ziel_schritte"], 124 - 20 + 25, delta=40)       # Bremsweg 124, dazu die Totzeit
        self.assertLess(abs(nah["endet_daneben_schritte"]), 4)

    def test_a_motor_that_does_not_turn_round_is_stopped(self):
        rc, e = self.lauf("umkehr", stur=True)
        self.assertIn("ABGEBROCHEN", e["ergebnis"]["umkehr"]["einzeln"][1]["urteil"])
        self.assertIn((r.BEFEHL, r.STOPP), self.motor.geschrieben)

    def test_stopping_and_gaps(self):
        rc, e = self.lauf("halt,luecke")
        self.assertEqual(rc, 0, self.text)
        for w in e["ergebnis"]["halt"]["einzeln"]:
            self.assertAlmostEqual(w["steht_nach_ms"], 110, delta=40)
            self.assertAlmostEqual(w["umdrehungen"], w["rpm"] / 60 * 0.06, delta=0.03)
        tief = [w["kleinstes_tempo_rpm"] for w in e["ergebnis"]["luecke"]["einzeln"]]
        self.assertTrue(tief[0] > 50 and tief[3] < 5, tief)
        self.assertEqual({w["urteil"] for w in e["ergebnis"]["luecke"]["einzeln"]}, {"läuft normal weiter"})

    def test_very_slow_and_over_the_end_of_the_counter(self):
        rc, e = self.lauf("langsam,halt", lage=2.0 ** 31 - 600, umgekehrt=True)
        self.assertEqual(rc, 0, self.text)
        for w in e["ergebnis"]["langsam"]["einzeln"]:
            self.assertAlmostEqual(w["mittel"], 1.0, delta=0.1)
            self.assertGreater(w["langsamstes_stueck"], 0.6)
        self.assertAlmostEqual(e["ergebnis"]["halt"]["einzeln"][1]["umdrehungen"], 0.15, delta=0.04)

    def test_a_drive_with_a_turn_of_direction(self):
        werte = [min(150, 5 * i) for i in range(60)] + [0] * 6 + [-60] * 40 + [0] * 10
        rc, e = self.lauf("fahrt", fahrt=dict(takt_s=0.05, rpm=werte))
        f = e["ergebnis"]["fahrt"]
        self.assertEqual(rc, 0, self.text)
        self.assertLess(abs(f["am_ende_daneben_mm"]), 15, f)
        self.assertLess(abs(f["hoechstens_daneben_mm"]), 25, f)
        tempo = [i for i, g in enumerate(self.motor.geschrieben) if g[0] == s.TEMPO]
        self.assertGreater(len(tempo), 30)
        for i in tempo[1:]:                                             # nach der Probe ohne Start: Tempo, Ziel hoch, Ziel tief, Start
            self.assertEqual([g[0] for g in self.motor.geschrieben[i:i + 4]], [0x23, 0x24, 0x25, r.BEFEHL])
            self.assertEqual(self.motor.geschrieben[i + 3][1], s.STARTBEFEHL)
        self.assertNotIn((r.BEFEHL, r.LAUF), self.motor.geschrieben)

    def test_one_visit_to_the_table_is_enough(self):
        """Lehnt der Motor das Sammeltelegramm ab, geht es einzeln weiter; geht eine Antwort verloren, noch einmal."""
        rc, e = self.lauf("halt", block=False, schweigt=[5])
        self.assertEqual((rc, e["ein_telegramm"]), (0, False), self.text)
        self.assertIn("ich sende sie einzeln", self.text)
        self.assertIn("noch einmal", self.text)
        self.assertAlmostEqual(e["ergebnis"]["halt"]["einzeln"][1]["umdrehungen"], 0.15, delta=0.04)

    def test_nothing_without_yes_and_no_drive_without_its_file(self):
        rc, e = self.lauf("tempo", antwort="ja")
        self.assertEqual((rc, e, self.motor.geschrieben), (1, None, []))
        rc, e = self.lauf("fahrt")
        self.assertEqual((rc, e["ergebnis"]["fahrt"]["urteil"]), (0, "ausgelassen, fahrt.json fehlt"))

    def test_the_target_never_lies_nearer_than_the_way_to_brake(self):
        v = lambda rpm: rpm / 60 * JE_U                                 # noqa: E731
        self.assertAlmostEqual(s.ziel(0, v(60), v(60)), 350)
        self.assertAlmostEqual(s.ziel(0, v(150), v(10)), v(10) * 0.35 + v(140) * s.BREMS_S)
        self.assertAlmostEqual(s.ziel(0, v(60), v(-60)), 1000 * s.BREMS_S - 350)
        for alt in range(0, 251, 10):
            for neu in range(0, 251, 10):
                self.assertGreaterEqual(s.ziel(0, v(alt), v(neu)), v(alt) * 0.099 / 2)


if __name__ == "__main__":
    unittest.main()
