"""Tests des Motortests mit einem nachgebildeten Motor an einer echten seriellen Schnittstelle (Pseudo-Terminal, Linux und Mac).

    python3 -m unittest discover -s tools/radmotortest

Der Motor hier laeuft auf Wunsch ohne Signal weiter oder haelt nach einer Zeit an. Was der echte tut, ist gerade die Frage.
Seine Antworten kommen so spaet an wie an den Adaptern von HomeMY: Deren FTDI-Chip gibt sie erst nach bis zu 16 ms weiter.
"""
import json
import math
import os
import pty
import select
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tty
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import radmotortest as r  # noqa: E402

JE_UMDREHUNG = 4000


class Motor(threading.Thread):
    """ESS-Motor an einem Pseudo-Terminal. haelt_nach: so viele Sekunden ohne gueltige Anfrage, None: nie."""
    def __init__(self, ordner, nr=1, haelt_nach=None, hoert_stopp=True, echo=False, umgekehrt=False, ruckelt=False, rollt_aus=0.0, verzug=0.016):
        super().__init__(daemon=True)
        self.port, self.nr, self.haelt_nach, self.hoert_stopp, self.echo = str(Path(ordner) / "adapter"), nr, haelt_nach, hoert_stopp, echo
        self.reg = {0x0000: 0x0305, 0x0001: 0x0100, 0x0011: JE_UMDREHUNG, 0x0019: int(umgekehrt)}
        self.lage, self.v, self.ziel, self.taub, self.ende, self.ruckelt = 7.0e4, 0.0, None, False, False, ruckelt
        self.rollt_aus, self.sollwert_um, self.steht_um = rollt_aus, 0.0, None       # Sekunden, nach einem ganz frischen Sollwert
        self.zuletzt = self.zeit = time.monotonic()
        self.geschrieben, self.wann, self.schloss, self.verzug = [], [], threading.Lock(), verzug
        self.einstecken()
        self.start()

    def einstecken(self):
        self.fd, slave = pty.openpty()
        tty.setraw(self.fd)
        name = os.ttyname(slave)
        self.slave = slave                          # offen halten, sonst endet das Terminal mit dem ersten Programm
        if os.path.islink(self.port):
            os.unlink(self.port)
        os.symlink(name, self.port)

    def abziehen(self):
        os.unlink(self.port)
        os.close(self.slave)
        os.close(self.fd)
        self.fd = None

    def rechnen(self):
        jetzt = time.monotonic()
        dt, self.zeit = jetzt - self.zeit, jetzt
        if self.haelt_nach is not None and jetzt - self.zuletzt > self.haelt_nach:
            self.v, self.ziel = 0.0, None
        if self.steht_um is not None and jetzt > self.steht_um:
            self.v, self.steht_um = 0.0, None
        if self.ziel is not None:
            nenn, n = self.reg[0x23] / 60 * JE_UMDREHUNG, 1 + int(dt / 0.001)
            for _ in range(n):                                  # Rampen von 99 ms, auch vor dem Ziel
                rest, a = self.ziel - self.lage, nenn / 0.099
                self.v = min(nenn, self.v + a * dt / n, math.sqrt(2 * a * abs(rest)))
                self.lage += math.copysign(min(self.v * dt / n, abs(rest)), rest)
        else:
            self.lage += self.v * dt

    def run(self):
        puffer = b""
        while not self.ende:
            with self.schloss:
                self.rechnen()
                fd = self.fd
            if fd is None:
                time.sleep(0.01)
                continue
            try:
                if not select.select([fd], [], [], 0.002)[0]:
                    continue
                puffer += os.read(fd, 256)
            except (OSError, ValueError):
                puffer = b""
                time.sleep(0.01)
                continue
            laenge = 8 if len(puffer) < 7 or puffer[1] != 16 else 9 + puffer[6]
            if len(puffer) < laenge:
                continue
            f, puffer = puffer[:laenge], b""
            if self.echo and not self.taub:
                os.write(fd, f)
            if self.taub or f[0] != self.nr or r.crc(f[:-2]) != f[-2:]:
                continue
            with self.schloss:
                self.rechnen()
                self.zuletzt = time.monotonic()
                a = self.antwort(f)
            time.sleep(self.verzug)
            try:
                os.write(fd, a + r.crc(a))
            except OSError:                                     # der Stecker ist inzwischen abgezogen
                pass

    def antwort(self, f):
        adresse, zahl = f[2] << 8 | f[3], f[4] << 8 | f[5]
        if f[1] == 3:
            w = int(self.lage) & 0xFFFFFFFF
            hoch, tief = w >> 16, w & 0xFFFF
            self.reg[0x0A], self.reg[0x0B] = (tief, hoch) if self.reg[0x19] else (hoch, tief)
            return f[:2] + bytes((2 * zahl,)) + b"".join(self.reg.get(adresse + i, 0).to_bytes(2, "big") for i in range(zahl))
        werte = [zahl] if f[1] == 6 else [f[7 + 2 * i] << 8 | f[8 + 2 * i] for i in range(zahl)]
        for i, w in enumerate(werte):
            self.geschrieben.append((adresse + i, w))
            self.wann.append(time.monotonic())
            self.reg[adresse + i] = w
        if adresse == r.DREHZAHL and self.v:
            self.sollwert_um = time.monotonic()
        if adresse == r.BEFEHL and werte[0] == r.LAUF:
            self.v, self.ziel = self.reg[r.DREHZAHL] / 60 * JE_UMDREHUNG, None
        elif adresse == r.BEFEHL and werte[0] == r.STOPP and self.hoert_stopp:
            if self.v and self.rollt_aus and time.monotonic() - self.sollwert_um < 0.1:
                self.steht_um = time.monotonic() + self.rollt_aus
            elif self.steht_um is None:
                self.v, self.ziel = 0.0, None
        elif adresse == r.BEFEHL and werte[0] == r.ZIEL:
            a, b = self.reg[0x24], self.reg[0x25]
            z = (b << 16 | a) if self.reg[0x19] else (a << 16 | b)
            self.ziel = z - (1 << 32) if z >= 1 << 31 else z
            self.v = 0.0 if self.ruckelt else self.v            # ruckelt: faengt mit jedem neuen Ziel von vorn an
        return f[:6]


class Radmotortest(unittest.TestCase):
    def lauf(self, nur, antworten=None, dauer=1.5, waehrend=None, optionen=(), **motor):
        """Das ganze Programm. antworten: Text in der Frage -> Antwort, sonst Enter."""
        with tempfile.TemporaryDirectory() as ordner:
            m, gesagt, datei = Motor(ordner, **motor), [], Path(ordner) / "e.json"
            antworten = {"JA": "JA", **(antworten or {})}

            def frage(text):
                if antworten.get("niemand"):
                    raise EOFError
                return next((a for k, a in antworten.items() if k in text), "")

            def sag(text=""):
                gesagt.append(str(text))
                if waehrend:
                    waehrend(m, str(text))
            try:
                rc = r.main(["--port", m.port, "--nur", nur, "--dauer", str(dauer), "--ergebnis", str(datei), *optionen], frage, sag)
                time.sleep(0.05)
                with m.schloss:
                    dreht = m.v != 0 and m.ziel is None
                self.motor = m
                return rc, json.loads(datei.read_text()) if datei.exists() else None, "\n".join(gesagt), m.geschrieben, dreht
            finally:
                m.ende = True
                m.join()

    def test_a_motor_that_runs_on(self):
        rc, e, text, _, dreht = self.lauf("stille,absturz")
        self.assertEqual((rc, dreht), (0, False))
        for name in ("stille", "absturz"):
            self.assertEqual(e["ergebnis"][name]["urteil"], "läuft weiter", e["ergebnis"])
        self.assertIn("=> Ohne Signal läuft der Motor weiter.", text)
        self.assertAlmostEqual(e["schritte_je_umdrehung"], JE_UMDREHUNG, delta=120)

    def test_a_motor_that_stops_by_itself(self):
        rc, e, text, _, _ = self.lauf("stille,absturz", haelt_nach=0.4)
        self.assertEqual(rc, 0)
        for name in ("stille", "absturz"):
            self.assertEqual(e["ergebnis"][name]["urteil"], "bleibt stehen")
            self.assertAlmostEqual(e["ergebnis"][name]["weitergelaufen_s"], 0.4, delta=0.12)
        self.assertIn("von selbst stehen, spätestens nach 0.", text)

    def test_the_data_cable(self):
        def hand(m, text):
            if "JETZT A und B" in text:
                threading.Timer(0.5, setattr, (m, "taub", True)).start()
            elif "wieder anstecken" in text:
                threading.Timer(0.5, setattr, (m, "taub", False)).start()
        for haelt_nach, urteil, auge in ((None, "läuft weiter", "j"), (0.3, "bleibt stehen", "n")):
            rc, e, text, _, dreht = self.lauf("kabel", {"weitergedreht": auge}, waehrend=hand, haelt_nach=haelt_nach)
            self.assertEqual((rc, dreht, e["ergebnis"]["kabel"]["urteil"], e["ergebnis"]["kabel"]["gesehen"]), (0, False, urteil, auge))

    def test_a_plug_that_takes_the_power_along(self):
        """Am Motor stecken Strom und Daten in einem Stecker. Ohne Strom steht jeder Motor, das beantwortet die Frage nicht."""
        def hand(m, text):
            if "JETZT A und B" in text:
                threading.Timer(0.5, self.unter_schloss, (m, lambda: (setattr(m, "taub", True), setattr(m, "v", 0.0)))).start()
            elif "wieder anstecken" in text:
                threading.Timer(0.5, self.unter_schloss, (m, lambda: (setattr(m, "taub", False), setattr(m, "lage", 0.0),
                                                                     m.reg.update({r.MERKSTELLE: 60})))).start()
        rc, e, text, _, dreht = self.lauf("kabel", waehrend=hand)
        self.assertEqual((rc, dreht, e["ergebnis"]["kabel"]["urteil"]), (0, False, "war ohne Strom"))
        self.assertIn("ZÄHLT NICHT", text)
        self.assertNotIn("=>", text)

    def test_the_usb_plug(self):
        def hand(m, text):
            if "JETZT den USB" in text:
                threading.Timer(0.5, self.unter_schloss, (m, m.abziehen)).start()
            elif "wieder anstecken" in text:
                threading.Timer(0.5, self.unter_schloss, (m, m.einstecken)).start()
        rc, e, text, _, dreht = self.lauf("usb", waehrend=hand)
        self.assertEqual((rc, dreht, e["ergebnis"]["usb"]["urteil"]), (0, False, "läuft weiter"), text)

    @staticmethod
    def unter_schloss(m, tun):
        with m.schloss:
            tun()

    def test_steps(self):
        for verzug in (0.0, 0.016):
            rc, e, text, _, _ = self.lauf("schritte", {"gleichmäßig": "j"}, verzug=verzug)
            s = e["ergebnis"]["schritte"]
            self.assertEqual((rc, s["urteil"], s["gesehen"]), (0, "läuft rund", "j"), s)
            self.assertAlmostEqual(s["mittel"], 1.0, delta=0.05)
            self.assertLess(s["nachlauf_umdrehungen"], 0.35)
            self.assertIn("für Sie lief er gleichmäßig", text)

    def test_steps_that_start_from_zero_every_time(self):
        s = self.lauf("schritte", {"gleichmäßig": "n"}, ruckelt=True)[1]["ergebnis"]["schritte"]
        self.assertEqual((s["urteil"], s["gesehen"]), ("ruckelt", "n"), s)

    def test_a_stop_right_after_a_tiny_speed(self):
        rc, e, text, geschrieben, dreht = self.lauf("nachlauf", rollt_aus=0.5)
        halt = e["ergebnis"]["nachlauf"]["halt"]
        self.assertEqual((rc, dreht, list(halt)), (0, False, ["0", "20", "40", "60"]))
        self.assertLess(halt["0"]["steht_nach_s"], 0.08)
        winzig = [i for i, g in enumerate(geschrieben) if g == (r.DREHZAHL, 2)]
        for ms, i in zip((20, 40, 60), winzig):
            self.assertEqual(geschrieben[i + 1], (r.BEFEHL, r.STOPP))
            wirklich = 1000 * (self.motor.wann[i + 1] - self.motor.wann[i])
            self.assertAlmostEqual(wirklich, ms, delta=8)           # so kam es beim Motor an, trotz spaeter Antworten
            self.assertAlmostEqual(halt[str(ms)]["abstand_ms"], wirklich, delta=5)
            self.assertAlmostEqual(halt[str(ms)]["steht_nach_s"], 0.5, delta=0.08)
            self.assertAlmostEqual(halt[str(ms)]["umdrehungen"], 0.5, delta=0.08)
        self.assertEqual(len(winzig), 3)
        self.assertIn("ms nach winziger Drehzahl", text)
        self.assertNotIn("=>", text)                            # sagt nichts darueber, was ohne Signal passiert

    def test_nothing_moves_without_yes(self):
        rc, e, text, geschrieben, _ = self.lauf("stille", {"JA": "ja"})
        self.assertEqual((rc, e, geschrieben), (1, None, []))
        self.assertIn("Nichts gemacht", text)

    def test_only_searching_and_nobody_at_the_keyboard(self):
        for optionen, antworten, rc, wort in ((["--suchen"], {"niemand": True}, 0, "nur gelesen"), ([], {"niemand": True}, 1, "Nichts gemacht")):
            ist, e, text, geschrieben, _ = self.lauf("stille", antworten, optionen=optionen)
            self.assertEqual((ist, e, geschrieben), (rc, None, []))
            self.assertIn("Gefunden: Adresse 1", text)
            self.assertIn(wort, text)

    def test_closing_the_window_stops_the_motor(self):
        for nur, bis in (("stille", "kein einziges Signal"), ("absturz", "Versuch absturz")):
            with tempfile.TemporaryDirectory() as ordner:
                m = Motor(ordner)
                p = subprocess.Popen([sys.executable, r.__file__, "--port", m.port, "--nur", nur, "--dauer", "30"], cwd=ordner, text=True,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                p.stdin.write("JA\n\n")
                p.stdin.flush()
                while bis not in p.stdout.readline():
                    self.assertIsNone(p.poll())
                ende = time.monotonic() + 10
                while not m.v and time.monotonic() < ende:
                    time.sleep(0.05)
                time.sleep(1.0)
                self.assertTrue(m.v, "dreht vorher nicht")
                p.stdout.close()                                    # das Fenster ist weg, jede Ausgabe schlaegt fehl
                p.send_signal(signal.SIGHUP)
                p.wait(20)
                p.stdin.close()
                m.ende = True
                m.join()
                self.assertEqual((m.v, m.geschrieben[-1]), (0.0, (r.BEFEHL, r.STOPP)), nur)

    def test_a_motor_that_ignores_the_stop(self):
        rc, e, text, _, _ = self.lauf("stille", hoert_stopp=False)
        self.assertEqual((rc, e["ergebnis"]), (3, {}))
        self.assertIn("STROM AUS", text)

    def test_ctrl_c_stops_the_motor(self):
        def hand(m, text):
            if "kein einziges Signal" in text:
                threading.Timer(0.2, os.kill, (os.getpid(), signal.SIGINT)).start()
        rc, _, text, geschrieben, dreht = self.lauf("stille", waehrend=hand)
        self.assertEqual((rc, dreht, geschrieben[-1]), (1, False, (r.BEFEHL, r.STOPP)), text)

    def test_other_address_word_order_and_an_adapter_that_hears_itself(self):
        rc, e, _, _, _ = self.lauf("stille,schritte", nr=3, echo=True, umgekehrt=True, haelt_nach=0.4)
        self.assertEqual((rc, e["motor"]["adresse"], e["ergebnis"]["stille"]["urteil"]), (0, 3, "bleibt stehen"))
        self.assertLess(e["ergebnis"]["schritte"]["nachlauf_umdrehungen"], 0.35)

    def test_known_frames_of_the_manual(self):
        self.assertEqual((bytes.fromhex("010600270100") + r.crc(bytes.fromhex("010600270100"))).hex(), "0106002701003851")
        self.assertEqual(r.crc(bytes.fromhex("010600270002")).hex(), "b800")

    def test_no_measurement_is_ever_overwritten(self):
        with tempfile.TemporaryDirectory() as ordner:
            namen = []
            for _ in range(3):
                datei = r.freie_datei(str(Path(ordner) / "ergebnis.json"))
                datei.write_text("x")
                namen.append(datei.name)
        self.assertEqual(namen, ["ergebnis.json", "ergebnis_2.json", "ergebnis_3.json"])

    def test_speed_limit(self):
        with self.assertRaises(SystemExit), open(os.devnull, "w") as nichts:
            sys.stderr, alt = nichts, sys.stderr
            try:
                r.main(["--rpm", "400"])
            finally:
                sys.stderr = alt


if __name__ == "__main__":
    unittest.main()
