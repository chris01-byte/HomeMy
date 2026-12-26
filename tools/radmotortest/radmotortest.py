#!/usr/bin/env python3
"""Was macht ein ESS-Motor, wenn beim Drehen das Signal ausbleibt?

Dreht EINEN ESS23-RS oder ESS17-RS am Tisch langsam, genau mit den Befehlen von homemy_drivebase, lässt dann die Verbindung
abreissen und rechnet aus dem Encoder des Motors aus, wie lange er ohne Signal weitergelaufen ist. Anleitung: README.md.

    python3 radmotortest.py                 alles der Reihe nach, mit Fragen vor jedem Versuch
    python3 radmotortest.py --suchen        nur Adapter und Motor suchen, bewegt nichts, fragt nichts
    python3 radmotortest.py --nur stille    nur einzelne Versuche: stille,absturz,kabel,usb,schritte,nachlauf

Braucht nur Python ab 3.8 und pyserial. Im Motor wird nichts gespeichert: Nach dem Aus- und Einschalten ist alles wie vorher.
"""
import argparse
import json
import platform
import signal
import subprocess
import sys
import time
from pathlib import Path

RPM_MAX = 150                       # an der Motorwelle
RAMPE_MS, STARTDREHZAHL = 99, 5     # wie src/homemy_drivebase/config/homemy_drivebase.yaml
MERKSTELLE, MERKZEICHEN = 0x0023, 77    # Tempo für Positionsfahrten: steht nach einem Stromausfall nicht mehr da
VORAUS_S = 0.3                      # schritte: so weit liegt jedes Ziel vor der Welle
FEHLER, STATUS, LAGE, SCHRITTE_JE_U, WORTFOLGE = 0x0006, 0x0007, 0x000A, 0x0011, 0x0019
DREHZAHL, BEFEHL = 0x001D, 0x0027
LAUF, STOPP, ZIEL = 0x0002, 0x0100, 0x000D      # Drehzahlbetrieb; Stopp; absolute Position, laufende Bewegung ersetzen
VERSUCHE = {
    "stille": "Das Programm sendet nichts mehr",
    "absturz": "Das Programm wird mitten in der Fahrt abgeschossen",
    "kabel": "Sie trennen die Datenleitung am Adapter, der Strom am Motor bleibt an",
    "usb": "Sie ziehen den USB-Stecker am Rechner ab",
    "schritte": "Kurze Positionsschritte, die sich gegenseitig ersetzen",
    "nachlauf": "Wie lange dreht er nach einem Stopp nach? Viermal, es dauert eine Viertelminute"}


class KeineAntwort(Exception):
    """Der Motor schweigt oder antwortet Unsinn."""


class PortWeg(KeineAntwort):
    """Der USB-Adapter ist nicht mehr da."""


class NichtAngehalten(Exception):
    """Der Motor hat den Stopp nicht bestätigt oder dreht noch."""


def crc(daten):
    c = 0xFFFF
    for b in daten:
        c ^= b
        for _ in range(8):
            c = c >> 1 ^ (0xA001 if c & 1 else 0)
    return bytes((c & 0xFF, c >> 8))


class Bus:
    """Modbus RTU, nur was hier gebraucht wird."""
    def __init__(self, port, baud):
        import serial
        self.port, self.baud, self.echo, self.fehler = port, baud, False, (serial.SerialException, OSError)
        try:
            import termios
            self.fehler += (termios.error,)                     # Mac und Linux, wenn der Adapter plötzlich weg ist
        except ImportError:
            pass
        try:
            self.s = serial.Serial(port, baud, timeout=0.1, write_timeout=0.5)
        except self.fehler as e:
            raise PortWeg(str(e)) from None

    def frage(self, motor, funktion, nutzlast, laenge):
        rahmen = bytes((motor, funktion)) + nutzlast
        rahmen += crc(rahmen)
        try:
            time.sleep(0.003)                                   # Pause zwischen zwei Telegrammen
            self.s.reset_input_buffer()
            self.gesendet = time.time()
            self.s.write(rahmen)
            a = self.s.read(laenge)
            if self.echo or funktion == 3 and len(a) >= 7 and rahmen.startswith(a[:len(rahmen)]):
                self.echo = True                                # der Adapter hoert sich selbst
                a = (a + self.s.read(len(rahmen)))[len(rahmen):]
        except self.fehler as e:
            raise PortWeg(str(e)) from None
        a = a[:laenge]
        if len(a) < laenge or a[:2] != rahmen[:2] or crc(a[:-2]) != a[-2:]:
            raise KeineAntwort(f"Antwort {a.hex() or 'leer'}")
        return a

    def zu(self):
        try:
            self.s.close()
        except self.fehler:
            pass


class Motor:
    def __init__(self, bus, nr):
        self.bus, self.nr, self.umgekehrt = bus, nr, False

    def lies(self, register, anzahl=1):
        a = self.bus.frage(self.nr, 3, bytes((register >> 8, register & 255, 0, anzahl)), 5 + 2 * anzahl)
        return [a[3 + 2 * i] << 8 | a[4 + 2 * i] for i in range(anzahl)]

    def schreib(self, register, *werte):
        werte = [w & 0xFFFF for w in werte]
        if len(werte) == 1:
            self.bus.frage(self.nr, 6, bytes((register >> 8, register & 255, werte[0] >> 8, werte[0] & 255)), 8)
        else:
            daten = b"".join(bytes((w >> 8, w & 255)) for w in werte)
            self.bus.frage(self.nr, 16, bytes((register >> 8, register & 255, 0, len(werte), len(daten))) + daten, 8)

    def worte(self, wert):
        hoch, tief = wert >> 16 & 0xFFFF, wert & 0xFFFF
        return (tief, hoch) if self.umgekehrt else (hoch, tief)

    def lage(self):
        a, b = self.lies(LAGE, 2)
        w = (b << 16 | a) if self.umgekehrt else (a << 16 | b)
        return w - (1 << 32) if w >= 1 << 31 else w

    def probe(self):
        """(Zeit, Lage) in dem Moment, in dem die Frage hinausging. Die Antwort braucht am USB-Adapter bis zu 20 ms."""
        lage = self.lage()
        return self.bus.gesendet, lage

    def lauf(self, rpm):
        self.schreib(0x001E, RAMPE_MS)
        self.schreib(0x001F, RAMPE_MS)
        self.schreib(0x0020, STARTDREHZAHL)
        self.schreib(DREHZAHL, rpm)
        self.schreib(BEFEHL, LAUF)

    def stopp(self):
        """Haelt an und sieht nach, ob er wirklich steht."""
        for _ in range(12):
            try:
                self.schreib(BEFEHL, STOPP)
                time.sleep(0.4)
                a = self.lage()
                time.sleep(0.2)
                if abs(weg(a, self.lage())) <= 3:
                    return
            except PortWeg:
                break
            except KeineAntwort:
                time.sleep(0.05)
        raise NichtAngehalten

    def proben(self, sekunden):
        """[(Zeit, Lage)], alle 50 ms."""
        p, ende = [], time.time() + sekunden
        while time.time() < ende:
            p.append(self.probe())
            time.sleep(0.05)
        return p


def weg(a, b):
    """Weg von a nach b, auch ueber den 32-Bit-Ueberlauf."""
    return (b - a + (1 << 31)) % (1 << 32) - (1 << 31)


def tempo(proben):
    """Schritte je Sekunde in der letzten Sekunde."""
    ende = proben[-1]
    anfang = next(p for p in proben if ende[0] - p[0] <= 1.0)
    return weg(anfang[1], ende[1]) / (ende[0] - anfang[0])


def urteil(vor, nach, v):
    """Der Motor lief ohne Signal mit v weiter: wie lange? vor und nach: letzte und erste Probe mit Verbindung."""
    ohne, lief = nach[0] - vor[0], weg(vor[1], nach[1]) / v
    return dict(ohne_signal_s=round(ohne, 2), weitergelaufen_s=round(lief, 2),
                urteil="läuft weiter" if lief > 0.9 * ohne else "bleibt stehen")


class Test:
    def __init__(self, motor, rpm, dauer, frage=input, sag=print):
        self.m, self.rpm, self.dauer, self.frage, self.sag, self.je_umdrehung, self.roh = motor, rpm, dauer, frage, sag, None, {}

    def anlaufen(self, sekunden=2.0):
        self.m.lauf(self.rpm)
        p = self.m.proben(sekunden)
        v = tempo(p)
        if abs(v) < 1:
            raise RuntimeError(f"Der Motor dreht nicht (Fehlercode {self.m.lies(FEHLER)[0]}, Status {self.m.lies(STATUS)[0]:#06x})")
        return p, v

    def vorprobe(self):
        """Dreht er, und hält er auf Befehl an? Erst danach gibt es Versuche ohne Signal."""
        p, v = self.anlaufen(2.5)
        self.je_umdrehung = abs(v) * 60 / self.rpm
        self.m.stopp()
        self.sag(f"  Er dreht mit {self.rpm} U/min und hält auf Befehl an ({self.je_umdrehung:.0f} Schritte je Umdrehung).")

    def stille(self):
        p, v = self.anlaufen()
        self.sag(f"  Jetzt {self.dauer:.0f} s kein einziges Signal. Schauen Sie auf die Welle.")
        time.sleep(self.dauer)
        self.roh["stille"] = p
        return urteil(p[-1], self.m.probe(), v)

    def absturz(self):
        b = self.m.bus
        b.zu()
        kind = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--kind", b.port, str(b.baud), str(self.m.nr),
                                 str(self.rpm), str(int(self.m.umgekehrt))], stdout=subprocess.PIPE, text=True)
        p = []
        try:
            while len(p) < 30 or p[-1][0] - p[0][0] < 2.0:
                zeile = kind.stdout.readline()
                if not zeile:
                    raise RuntimeError("Das zweite Programm kam nicht an den Motor")
                p.append(tuple(json.loads(zeile)))
        finally:
            kind.kill()
            kind.wait()
            kind.stdout.close()
        self.sag(f"  Programm abgeschossen. {self.dauer:.0f} s warten. Schauen Sie auf die Welle.")
        time.sleep(self.dauer)
        self.verbinden(10)
        self.roh["absturz"] = p
        return urteil(p[-1], self.m.probe(), tempo(p))

    def kabel(self):
        self.sag("  Nur A und B am Adapter trennen, nicht den Stecker am Motor: Darin steckt auch der Strom.")
        return self.abziehen("A und B am Adapter", "kabel")

    def usb(self):
        return self.abziehen("den USB-Stecker am Rechner", "usb")

    def abziehen(self, was, name):
        self.m.schreib(MERKSTELLE, MERKZEICHEN)
        self.frage(f"  Gleich dreht er. Ziehen Sie dann {was} ab. Bereit? [Enter] ")
        p, v = self.anlaufen()
        self.sag(f"  >>> JETZT {was} abziehen <<<")
        ende = time.time() + 120
        while True:
            try:
                p.append(self.m.probe())
                if len(p) > 60:
                    v = tempo(p)
                if time.time() > ende:
                    self.sag("  Zwei Minuten lang ist nichts passiert, ich halte an.")
                    return dict(urteil="nicht gemacht")
            except KeineAntwort:
                if time.time() - p[-1][0] > 0.5:
                    break
            time.sleep(0.05)
        self.sag(f"  Verbindung weg. Schauen Sie auf die Welle, {self.dauer:.0f} s lang.")
        time.sleep(self.dauer)
        self.sag("  >>> Jetzt wieder anstecken <<<   (dreht er und das Anstecken geht nicht: Strom aus)")
        self.verbinden(120)
        if self.m.lies(MERKSTELLE)[0] != MERKZEICHEN:
            return dict(urteil="war ohne Strom")
        r = urteil(p[-1], self.m.probe(), v)
        self.m.stopp()
        r["gesehen"] = self.frage("  Hat sich die Welle ohne Kabel weitergedreht? [j/n] ").strip().lower()[:1]
        self.roh[name] = p
        return r

    def verbinden(self, sekunden):
        """Bis der Motor wieder antwortet; nach dem Abziehen kann der Adapter anders heissen."""
        ende, alt = time.time() + sekunden, self.m.bus
        while time.time() < ende:
            try:
                self.m.lage()
                return
            except PortWeg:
                alt.zu()
                for port in [alt.port] + [q for q in anschluesse() if q != alt.port]:
                    try:
                        self.m.bus = Bus(port, alt.baud)
                        self.m.lage()
                        return
                    except KeineAntwort:
                        self.m.bus.zu()
            except KeineAntwort:
                pass
            time.sleep(0.2)
        raise NichtAngehalten

    def schritte(self):
        """Alle 0,1 s ein neues Ziel kurz vor der Welle. Läuft er rund, und steht er ohne neue Ziele gleich?"""
        self.sag("  Schauen und hören Sie 3 s lang hin: Läuft die Welle gleichmäßig?")
        soll = self.je_umdrehung * self.rpm / 60
        self.m.schreib(0x0021, RAMPE_MS)
        self.m.schreib(0x0022, RAMPE_MS)
        self.m.schreib(0x0023, self.rpm)
        p, ende = [], time.time() + 3.0
        while time.time() < ende:
            p.append(self.m.probe())
            self.m.schreib(0x0024, *self.m.worte(int(p[-1][1] + soll * VORAUS_S)))
            self.m.schreib(BEFEHL, ZIEL)
            naechstes = p[-1][0] + 0.1
            while time.time() < naechstes:
                p.append(self.m.probe())
        vor = p[-1]
        time.sleep(2.0)
        nach = self.m.lage()
        self.roh["schritte"] = p
        spaet = [q for q in p if q[0] - p[0][0] > 1.0]                  # nach dem Anlaufen, Tempo über je mindestens 40 ms
        paare = [(q, next((w for w in spaet[i:] if w[0] - q[0] >= 0.04), None)) for i, q in enumerate(spaet)]
        tempi = sorted(weg(q[1], w[1]) / (w[0] - q[0]) / soll for q, w in paare if w)
        rund = tempi[len(tempi) // 20] if tempi else 0.0                # einzelne Ausreißer des Rechners zählen nicht
        r = dict(langsamstes_stueck=round(rund, 2), mittel=round(sum(tempi) / max(1, len(tempi)), 2),
                 nachlauf_umdrehungen=round(weg(vor[1], nach) / self.je_umdrehung, 3), urteil="läuft rund" if rund > 0.8 else "ruckelt")
        r["gesehen"] = self.frage("  Lief die Welle gleichmäßig, ohne Ruckeln und Rattern? [j/n] ").strip().lower()[:1]
        return r

    def nachlauf(self):
        """Stopp aus der Fahrt, danach 20, 40 und 60 ms nach einer winzigen Drehzahl: Dann bremst er vielleicht nur in deren Tempo."""
        halt = {}
        for ms in (0, 20, 40, 60):
            self.anlaufen(1.2)
            winzig = None
            if ms:
                self.m.schreib(DREHZAHL, 2)
                winzig = self.m.bus.gesendet
                time.sleep(max(0.0, winzig + ms / 1000 - 0.003 - time.time()))
            self.m.schreib(BEFEHL, STOPP)
            anfang, p = self.m.bus.gesendet, []
            while time.time() < anfang + 1.5:
                t, lage = self.m.probe()
                p.append((t - anfang, lage))
            steht = next(t for t, q in p if abs(weg(q, p[-1][1])) <= 3)
            halt[ms] = dict(abstand_ms=round(1000 * (anfang - winzig)) if ms else None, steht_nach_s=round(steht, 2),
                            umdrehungen=round(abs(weg(p[0][1], p[-1][1])) / self.je_umdrehung, 3))
            self.roh[f"nachlauf_{ms}"] = p
            self.m.stopp()
        return dict(urteil="gemessen", halt=halt)


def anschluesse():
    from serial.tools import list_ports
    return [p.device for p in list_ports.comports() if p.vid is not None]


def finde_motor(port, sag=print, bauds=(115200, 38400, 19200, 9600), nummern=range(1, 32)):
    for baud in bauds:
        sag(f"  {baud} Baud")
        bus = Bus(port, baud)
        for nr in nummern:
            m = Motor(bus, nr)
            for _ in range(2 if baud == 115200 else 1):
                try:
                    m.lies(0x0000)
                    m.umgekehrt = m.lies(WORTFOLGE)[0] == 1
                    return m
                except PortWeg:
                    raise
                except KeineAntwort:
                    pass
        bus.zu()
    return None


def signale(handlung):
    """Strg-C, geschlossenes Fenster und Beenden von außen sollen dasselbe bewirken."""
    for name in ("SIGINT", "SIGHUP", "SIGTERM"):
        if hasattr(signal, name):                               # SIGHUP gibt es unter Windows nicht
            signal.signal(getattr(signal, name), handlung)


def sagen(text=""):
    """Ist das Fenster schon zu, darf eine Ausgabe das Anhalten nicht verhindern."""
    try:
        print(text, flush=True)
    except OSError:
        pass


def freie_datei(name):
    """Frühere Messungen werden nie überschrieben: ergebnis.json, ergebnis_2.json, ..."""
    pfad = Path(name)
    nummer = 1
    while pfad.exists():
        nummer += 1
        pfad = Path(name).with_name(f"{Path(name).stem}_{nummer}{Path(name).suffix}")
    return pfad


def kind(port, baud, nr, rpm, umgekehrt):
    """Läuft im zweiten Programm, das beim Versuch "absturz" abgeschossen wird."""
    signale(signal.SIG_DFL)
    m = Motor(Bus(port, int(baud)), int(nr))
    m.umgekehrt = umgekehrt == "1"
    m.lauf(int(rpm))
    while True:
        print(json.dumps(m.probe()), flush=True)
        time.sleep(0.05)


SICHERHEIT = """
Bitte zuerst prüfen:
  1. Der Motor ist festgeklemmt. Am besten nur der Motor, ohne Rad und ohne Getriebe.
     Mit Getriebe hat die Welle zehnmal so viel Kraft: Finger, Haare und Kabel weg.
  2. Es hängt nur dieser eine Motor am Datenkabel, und kein anderes Programm benutzt den Adapter.
  3. Sie erreichen den Schalter oder Stecker der Stromversorgung sofort.
     In diesem Test kann der Motor weiterlaufen, ohne dass das Programm ihn anhalten kann. Dann: Strom aus.
  4. Der Stecker am Motor bleibt immer stecken. Darin sind Strom und Daten zusammen.
"""


def main(argv=None, eingabe=input, sag=sagen):
    a = argparse.ArgumentParser(description="Was macht ein ESS-Motor ohne Signal?")
    a.add_argument("--suchen", action="store_true", help="nur Adapter und Motor suchen, es bewegt sich nichts")
    a.add_argument("--port", help="zum Beispiel COM5, /dev/ttyUSB0 oder /dev/cu.usbserial-1420")
    a.add_argument("--rpm", type=int, default=60, help=f"Drehzahl der Motorwelle, höchstens {RPM_MAX}")
    a.add_argument("--dauer", type=float, default=10.0, help="so viele Sekunden ohne Signal")
    a.add_argument("--nur", default=",".join(VERSUCHE), help="Versuche, mit Komma getrennt")
    a.add_argument("--ergebnis", default="radmotortest_ergebnis.json")
    o = a.parse_args(argv)
    if not 10 <= o.rpm <= RPM_MAX:
        a.error(f"--rpm zwischen 10 und {RPM_MAX}")
    unbekannt = [n for n in o.nur.split(",") if n not in VERSUCHE]
    if unbekannt:
        a.error(f"unbekannter Versuch: {unbekannt[0]}")

    def frage(text):
        try:
            return eingabe(text)
        except (EOFError, OSError):                             # niemand mehr da: wie Strg-C
            raise KeyboardInterrupt from None

    def vor_dem_start(text):
        """Hier dreht noch nichts, darum darf die Antwort ausbleiben."""
        try:
            return frage(text).strip()
        except KeyboardInterrupt:
            sag()
            return ""

    signale(signal.default_int_handler)
    try:
        import serial  # noqa: F401
    except ImportError:
        sag("Es fehlt pyserial, siehe README.md: python3 -m pip install pyserial")
        return 2
    port = o.port
    if not port:
        da = anschluesse()
        if not da:
            sag("Kein USB-Adapter gefunden. Steckt er? Sonst mit --port angeben.")
            return 2
        for i, p in enumerate(da, 1):
            sag(f"  {i}: {p}")
        nummer = "1" if len(da) == 1 else vor_dem_start("Welcher ist der Adapter des Motors? Nummer: ")
        if nummer not in [str(i) for i in range(1, len(da) + 1)]:
            sag("Bitte den richtigen mit --port angeben.")
            return 2
        port = da[int(nummer) - 1]
    sag(f"Suche den Motor an {port} (es bewegt sich noch nichts) ...")
    try:
        m = finde_motor(port, sag)
    except PortWeg as e:
        sag(f"Der Anschluss lässt sich nicht öffnen: {e}")
        return 2
    if m is None:
        sag("Kein Motor antwortet. Bitte prüfen, Kabel und Schalter nur ohne Strom ändern:\n"
            "  - Leuchtet das grüne Licht am Motor?\n"
            "  - A+ des Motors an A des Adapters, B- an B? Sonst einmal tauschen.\n"
            "  - Kleine Schalter am Motor: SW2 auf ON, SW3 bis SW5 auf OFF, das ist Adresse 1.\n"
            "    Nie SW2 bis SW5 alle auf ON: Damit setzt sich der Motor auf Werkseinstellungen zurück.")
        return 2
    kennung = dict(adresse=m.nr, baud=m.bus.baud, modell=f"{m.lies(0)[0]:#06x}", version=f"{m.lies(1)[0]:#06x}",
                   schritte_eingestellt=m.lies(SCHRITTE_JE_U)[0], fehlercode=m.lies(FEHLER)[0])
    sag(f"Gefunden: Adresse {m.nr}, {m.bus.baud} Baud, Modell {kennung['modell']}, Version {kennung['version']}")
    if kennung["fehlercode"]:
        sag(f"Der Motor meldet Fehler {kennung['fehlercode']}. Strom aus und wieder ein, dann noch einmal starten.")
        return 2
    if o.suchen:
        sag("Es wurde nur gelesen und nichts bewegt.")
        m.bus.zu()
        return 0
    sag(SICHERHEIT)
    if vor_dem_start(f'Der Motor dreht gleich mit {o.rpm} U/min. Zum Starten JA eintippen: ') != "JA":
        sag("Nichts gemacht. Starten kann nur ein Mensch, der neben dem Motor sitzt und in diesem Fenster JA eintippt.")
        return 1
    t, ergebnis, rc = Test(m, o.rpm, o.dauer, frage, sag), {}, 0
    try:
        sag("\nVorprobe: anlaufen und anhalten")
        t.vorprobe()
        for name in o.nur.split(","):
            sag(f"\nVersuch {name}: {VERSUCHE[name]}")
            wahl = frage("  Enter = los, s = auslassen, q = Schluss: ").strip().lower()[:1]
            if wahl == "q":
                break
            if wahl == "s":
                continue
            ergebnis[name] = getattr(t, name)()
            m.stopp()
            sag(f"  Ergebnis: {satz(name, ergebnis[name])}")
    except NichtAngehalten:
        rc = 3
    except (KeineAntwort, RuntimeError) as e:
        sag(f"Abgebrochen: {e or 'keine Antwort vom Motor'}")
        rc = 2
    except KeyboardInterrupt:
        sag("\nAbgebrochen.")
        rc = 1
    signale(signal.SIG_IGN)                                     # das letzte Anhalten unterbricht nichts mehr
    try:
        t.verbinden(5)                                          # beim Versuch absturz gehört der Anschluss dem zweiten Programm
        m.stopp()
    except NichtAngehalten:
        rc = 3
    signale(signal.default_int_handler)
    if rc == 3:
        sag("\n!!! Der Motor hat das Anhalten nicht bestätigt. Dreht er noch: STROM AUS !!!")
    schluss(ergebnis, sag)
    datei = freie_datei(o.ergebnis)
    datei.write_text(json.dumps(dict(motor=kennung, rpm=o.rpm, schritte_je_umdrehung=t.je_umdrehung, system=platform.system(),
                                     ergebnis=ergebnis, proben=t.roh), indent=1), encoding="utf-8")
    sag(f"Alle Messwerte stehen in {datei.resolve()}")
    m.bus.zu()
    return rc


def satz(name, r):
    if r["urteil"] == "nicht gemacht":
        return "nicht gemacht"
    if r["urteil"] == "war ohne Strom":
        return f"ZÄHLT NICHT, der Motor war zwischendurch ohne Strom. Bitte mit --nur {name} wiederholen, das grüne Licht muss anbleiben"
    if name == "schritte":
        return (f"{r['urteil']} (langsamstes Stück {100 * r['langsamstes_stueck']:.0f} % "
                f"der Drehzahl), ohne neue Schritte steht er nach {r['nachlauf_umdrehungen']} Umdrehungen"
                + {"j": ", für Sie lief er gleichmäßig", "n": ", für Sie lief er nicht gleichmäßig"}.get(r["gesehen"], ""))
    if name == "nachlauf":
        return "steht nach " + ", ".join(f"{h['steht_nach_s']} s ({'normaler Stopp' if not ms else str(h['abstand_ms']) + ' ms nach winziger Drehzahl'})"
                                         for ms, h in r["halt"].items())
    auge = {"j": ", Sie haben ihn weiterdrehen sehen", "n": ", Sie haben ihn stehen sehen"}.get(r.get("gesehen"), "")
    if r["urteil"] == "läuft weiter":
        return f"LÄUFT WEITER, die ganzen {r['ohne_signal_s']} s ohne Signal{auge}"
    return f"BLEIBT STEHEN, {max(0.0, r['weitergelaufen_s']):.1f} s nach dem letzten Signal{auge}"


def schluss(ergebnis, sag):
    sag("\n==================== Zusammenfassung ====================")
    for name, r in ergebnis.items():
        sag(f"{name:9s} {satz(name, r)}")
    ohne = [r for r in ergebnis.values() if r["urteil"] in ("bleibt stehen", "läuft weiter")]
    if ohne and all(r["urteil"] == "bleibt stehen" for r in ohne):
        sag(f"=> Ohne Signal bleibt der Motor von selbst stehen, spätestens nach {max(r['weitergelaufen_s'] for r in ohne):.1f} s.")
    elif ohne and all(r["urteil"] == "läuft weiter" for r in ohne):
        sag("=> Ohne Signal läuft der Motor weiter.")
    elif ohne:
        sag("=> Es kommt darauf an, wie das Signal ausfällt, siehe oben.")
    sag("=========================================================")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--kind"]:
        kind(*sys.argv[2:])
    sys.exit(main())
