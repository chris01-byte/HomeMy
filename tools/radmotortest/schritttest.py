#!/usr/bin/env python3
"""Faehrt EINEN ESS-Motor am Tisch in kurzen Positionsschritten, mit genau den Telegrammen, die homemy_drivebase dafuer senden wird.

Fortsetzung von radmotortest.py, das im selben Ordner liegen muss. Anleitung: README.md.

    python3 schritttest.py                  alle Versuche der Reihe nach, nach einem einzigen JA
    python3 schritttest.py --nur tempo,nah  nur einzelne Versuche

Ohne neue Ziele bleibt der Motor in dieser Betriebsart von selbst stehen (gemessen 2026-12-26).
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

import radmotortest as r

TEMPO, STARTBEFEHL, STOPPBEFEHL = 0x0023, 0x000D, 0x0100
RAMPE_S, REAKTION_S = 0.099, 0.10
TAKT_S, VORAUS_S = 0.11, 0.35                           # ein Ziel je Takt; so weit liegt es voraus
BREMS_S = REAKTION_S + RAMPE_S / 2                      # Zuschlag beim Langsamerwerden
NACHWIRKUNG_S = REAKTION_S + RAMPE_S                    # so lange kann er noch mit dem vorigen Tempo unterwegs sein
RPM_MAX = 251                                           # 0,20 m/s am Rad, mehr faehrt HomeMY nicht
RAD_MM_JE_U = 47.88                                     # Weg des Rads je Motorumdrehung: 2 pi 76,2 mm / 10
VERSUCHE = {
    "anlauf": "Aus dem Stand losfahren, sechsmal",
    "tempo": "Tempowechsel: 60, 150, 30, 10, 150 U/min",
    "langsam": "Sehr langsam: 5 und 2 U/min",
    "umkehr": "Die Richtung in voller Fahrt umkehren, bei 10 und 60 U/min",
    "nah": "Aus voller Fahrt ein Ziel, das zu nah zum Bremsen ist",
    "halt": "Anhalten aus 60 und 150 U/min",
    "luecke": "Die Ziele bleiben kurz aus und kommen dann wieder",
    "fahrt": "Eine echte Fahrt aus der Simulation, rund eine Minute"}


class Abbruch(Exception):
    """Der Motor tut etwas, das er nicht soll."""


def vorzeichen(x):
    return (x > 0) - (x < 0)


def ziel(p, v_alt, v_neu):
    """Wie im Treiber (homemy_drivebase, position_steps.py): weit genug voraus, dass er gleichmaessig laeuft, und nie naeher als der
    Bremsweg. v_alt: das schnellste Tempo, mit dem er noch unterwegs sein kann."""
    if v_alt * v_neu < 0:
        return p + v_alt * BREMS_S + v_neu * VORAUS_S
    return p + v_neu * VORAUS_S + max(0.0, abs(v_alt) - abs(v_neu)) * BREMS_S * vorzeichen(v_alt)


def gerade(p):
    """Ausgleichsgerade durch [(Zeit, Weg)]: Tempo und Weg bei Zeit 0."""
    tm, xm = sum(t for t, _ in p) / len(p), sum(x for _, x in p) / len(p)
    v = sum((t - tm) * (x - xm) for t, x in p) / sum((t - tm) ** 2 for t, _ in p)
    return v, xm - v * tm


def tempi(p, fenster):
    """[(Mitte, Tempo)] ueber je mindestens so viele Sekunden."""
    aus = []
    for i, (t, x) in enumerate(p):
        b = next((q for q in p[i:] if q[0] - t >= fenster), None)
        if b:
            aus.append(((t + b[0]) / 2, (b[1] - x) / (b[0] - t)))
    return aus


class Fahrt:
    """Ein Versuch. Zeiten zaehlen ab seinem Beginn, Wege in Schritten ab der Lage davor."""
    def __init__(self, motor, je_u, block=True):
        self.block = block
        self.m, self.je_u, self.v, self.p, self.befehle, self.grenze = motor, je_u, 0.0, [], [], None
        self.t0, self.null = motor.probe()
        self.p.append((0.0, 0))

    def v_aus(self, rpm):
        return rpm / 60 * self.je_u

    def lies(self):
        t, lage = self.m.probe()
        self.p.append((t - self.t0, r.weg(self.null, lage)))
        if self.grenze and self.grenze(*self.p[-1]):
            self.m.schreib(r.BEFEHL, STOPPBEFEHL)
            raise Abbruch

    def jetzt(self):
        return time.time() - self.t0

    def ort(self):
        """Wo die Welle jetzt sein muesste: letzte Lesung plus Tempo mal ihr Alter."""
        t, x = self.p[-1]
        return x + self.v * (self.jetzt() - t)

    def sende(self, rpm, x):
        """Tempo und Ziel in einem Telegramm, dann der Start. Gibt zurueck, wann der Start hinausging."""
        lage = (self.null + int(round(x)) + (1 << 31)) % (1 << 32) - (1 << 31)
        if self.block:
            self.m.schreib(TEMPO, abs(rpm), *self.m.worte(lage))
        else:
            self.m.schreib(TEMPO, abs(rpm))
            self.m.schreib(TEMPO + 1, *self.m.worte(lage))
        self.m.schreib(r.BEFEHL, STARTBEFEHL)
        self.v = self.v_aus(rpm)
        self.befehle.append((round(self.m.bus.gesendet - self.t0, 4), rpm, int(round(x))))
        return self.m.bus.gesendet - self.t0

    def v_alt(self, v_neu):
        """Das schnellste Tempo in dieselbe Richtung, das in den letzten 0,2 s galt. Das zuletzt befohlene hat er vielleicht noch nicht
        umgesetzt: Aus 150 auf 10 U/min laege das zweite Ziel sonst zu nah, und er schoesse darueber hinaus."""
        seit, schnellstes = self.jetzt() - NACHWIRKUNG_S, 0.0
        for t, rpm, _ in reversed(self.befehle):
            if rpm * v_neu > 0:
                schnellstes = max(schnellstes, abs(self.v_aus(rpm)))
            if t <= seit:                                       # galt noch zu Beginn dieser Zeit, alles davor nicht mehr
                break
        return schnellstes * vorzeichen(v_neu)

    def schritt(self, rpm):
        v_neu = self.v_aus(rpm)
        v_alt = self.v if self.v * v_neu < 0 else self.v_alt(v_neu)
        t, x = self.p[-1]
        return self.sende(rpm, ziel(x + v_alt * (self.jetzt() - t), v_alt, v_neu))

    def fahre(self, rpm, sekunden):
        """So lange im Takt neue Ziele. Gibt zurueck, wann das erste mit diesem Tempo hinausging."""
        erster, ende = None, self.jetzt() + sekunden
        while self.jetzt() < ende:
            beginn = self.jetzt()
            t = self.schritt(rpm)
            erster = t if erster is None else erster
            self.warte(beginn + TAKT_S)
        return erster

    def warte(self, bis):
        while self.jetzt() < bis:
            self.lies()

    def halt(self, sekunden=0.6):
        t = self.stopp()
        self.warte(t + sekunden)
        return t

    def stopp(self):
        self.m.schreib(r.BEFEHL, STOPPBEFEHL)
        t, self.v = self.m.bus.gesendet - self.t0, 0.0
        self.befehle.append((round(t, 4), 0, None))
        return t

    def zwischen(self, a, b):
        return [q for q in self.p if a <= q[0] <= b]


class Schritttest:
    def __init__(self, motor, je_u, sag=r.sagen, ordner=Path(".")):
        self.m, self.je_u, self.sag, self.ordner, self.roh, self.totzeit, self.block = motor, je_u, sag, Path(ordner), {}, None, True

    def vorbereiten(self):
        """Einmal beim Verbinden, wie im Treiber."""
        for register in (0x001E, 0x001F, 0x0021, 0x0022):
            self.m.schreib(register, r.RAMPE_MS)
        self.m.schreib(0x0020, r.STARTDREHZAHL)
        for _ in range(3):                                      # nimmt er Tempo und Ziel in einem Telegramm? Ohne Start bewegt das nichts
            try:
                self.m.schreib(TEMPO, 60, *self.m.worte(self.m.lage()))
                return
            except r.PortWeg:
                raise
            except r.KeineAntwort:
                time.sleep(0.05)
        self.block = False
        self.sag("Der Motor nimmt Tempo und Ziel nicht in einem Telegramm an, ich sende sie einzeln.")

    def neu(self, name):
        f = Fahrt(self.m, self.je_u, self.block)
        self.roh.setdefault(name, []).append(dict(proben=f.p, befehle=f.befehle))
        return f

    def rpm(self, v):
        return v / self.je_u * 60

    def anlauf(self):
        """Wann beginnt er zu drehen? Aus dem Weg gerechnet, denn zwischen zwei Lesungen vergehen am Mac rund 20 ms."""
        aus = []
        for rpm in (60, 150) * 3:
            f = self.neu("anlauf")
            t = f.fahre(rpm, 1.0)
            v, x0 = gerade(f.zwischen(t + 0.4, t + 1.0))
            f.halt()
            mitte = -x0 / v - t                                     # als waere er in diesem Augenblick sprungartig losgelaufen
            erste = next((q[0] - t for q in f.p if q[0] > t and abs(q[1]) >= 2), None)
            aus.append(dict(rpm=rpm, totzeit_ms=round(1000 * (mitte - RAMPE_S / 2 * (1 - r.STARTDREHZAHL / rpm))),
                            erste_bewegung_gesehen_ms=round(1000 * erste) if erste is not None else None, tempo_rpm=round(self.rpm(v), 1)))
            time.sleep(0.2)
        werte = sorted(a["totzeit_ms"] for a in aus)
        self.totzeit = (werte[2] + werte[3]) / 2
        return dict(totzeit_ms=self.totzeit, einzeln=aus)

    def tempo(self):
        stufen = ((60, 1.2), (150, 1.2), (30, 1.2), (10, 1.6), (150, 1.2))
        f, zeiten = self.neu("tempo"), []
        for rpm, dauer in stufen:
            zeiten.append(f.fahre(rpm, dauer))
        ende = f.jetzt()
        f.halt()
        tot, aus = (self.totzeit if self.totzeit is not None else 10) / 1000, []
        for i in range(1, len(stufen)):
            alt, neu, t = stufen[i - 1][0], stufen[i][0], zeiten[i]
            bis = zeiten[i + 1] if i + 1 < len(stufen) else ende
            v1, a = gerade(f.zwischen(t - 0.5, t))
            v2, b = gerade(f.zwischen(bis - 0.5, bis))
            erreicht = abs(self.rpm(v2) / neu - 1) < 0.15
            mitte = (a - b) / (v2 - v1) - t if abs(v2 - v1) > 1 else 0.0
            kleinstes = min((self.rpm(v) for z, v in tempi(f.zwischen(t, t + 0.6), 0.06)), default=0.0)
            aus.append(dict(von=alt, auf=neu, erreicht=erreicht, dauer_ms=round(2000 * (mitte - tot)) if erreicht else None,
                            mitte_ms=round(1000 * mitte), tempo_danach_rpm=round(self.rpm(v2), 1), kleinstes_tempo_rpm=round(kleinstes, 1)))
        return dict(wechsel=aus)

    def langsam(self):
        aus = []
        for rpm in (5, 2):
            f = self.neu("langsam")
            t = f.fahre(rpm, 3.0)
            ruhig = f.zwischen(t + 0.5, t + 3.0)
            f.halt()
            werte, steht, seit = [self.rpm(v) / rpm for _, v in tempi(ruhig, 0.4)], 0.0, ruhig[0]
            for q in ruhig:
                if q[1] != seit[1]:
                    seit = q
                steht = max(steht, q[0] - seit[0])
            aus.append(dict(rpm=rpm, langsamstes_stueck=round(min(werte), 2), schnellstes_stueck=round(max(werte), 2),
                            mittel=round(self.rpm(gerade(ruhig)[0]) / rpm, 2), laengster_stillstand_ms=round(1000 * steht)))
        return dict(einzeln=aus)

    def umkehr(self):
        aus = []
        for rpm in (10, 60):
            f = self.neu("umkehr")
            f.fahre(rpm, 1.0)
            hier = f.ort()
            f.grenze = lambda t, x: x - hier > self.je_u / 2        # noqa: B023  laeuft er vorwaerts weiter: sofort anhalten
            try:
                t = f.fahre(-rpm, 1.4)
            except Abbruch:
                aus.append(dict(rpm=rpm, urteil="ABGEBROCHEN, lief mehr als eine halbe Umdrehung in die alte Richtung weiter"))
                self.m.stopp()
                continue
            f.grenze = None
            danach = f.zwischen(t, t + 1.4)
            hoch = max(danach, key=lambda q: q[1])
            v, _ = gerade(f.zwischen(t + 0.9, t + 1.4))
            f.halt()
            aus.append(dict(rpm=rpm, noch_vorwaerts_umdrehungen=round((hoch[1] - hier) / self.je_u, 3), wendet_nach_ms=round(1000 * (hoch[0] - t)),
                            tempo_danach_rpm=round(self.rpm(v), 1), urteil="kehrt um" if self.rpm(v) < -0.85 * rpm else "kehrt nicht richtig um"))
        return dict(einzeln=aus)

    def nah(self):
        f = self.neu("nah")
        f.fahre(150, 1.0)
        x = f.ort() + 20
        t = f.sende(150, x)
        f.v = 0.0
        f.warte(t + 1.5)
        ende = f.p[-1][1]
        steht = next(q[0] for q in f.p if q[0] >= t and all(abs(w[1] - ende) <= 2 for w in f.p if w[0] >= q[0]))
        ueber = max(q[1] for q in f.p if q[0] >= t) - x
        return dict(ueber_das_ziel_schritte=round(ueber), endet_daneben_schritte=round(ende - x), steht_nach_ms=round(1000 * (steht - t)),
                    fehlercode=self.m.lies(r.FEHLER)[0], status=f"{self.m.lies(r.STATUS)[0]:#06x}")

    def halt(self):
        aus = []
        for rpm in (60, 150):
            f = self.neu("halt")
            f.fahre(rpm, 1.0)
            v, x0 = gerade(f.zwischen(f.jetzt() - 0.5, f.jetzt()))
            t = f.halt()
            ende = f.p[-1][1]
            steht = next(q[0] for q in f.p if q[0] >= t and abs(q[1] - ende) <= 2)
            aus.append(dict(rpm=rpm, steht_nach_ms=round(1000 * (steht - t)), umdrehungen=round((ende - x0 - v * t) / self.je_u, 3)))
        return dict(einzeln=aus)

    def luecke(self):
        aus = []
        for pause in (0.2, 0.3, 0.4, 0.6):
            f = self.neu("luecke")
            f.fahre(60, 1.0)
            letzter = f.befehle[-1][0]                          # das letzte Ziel vor der Luecke
            f.warte(letzter + pause)
            t = f.fahre(60, 1.0)
            v, _ = gerade(f.zwischen(t + 0.5, t + 1.0))
            waehrend = tempi(f.zwischen(letzter, t + 0.5), 0.04)
            tief = min(waehrend, key=lambda q: q[1])
            wieder = next((z for z, w in waehrend if z > tief[0] and self.rpm(w) > 54), None)
            f.halt()
            aus.append(dict(pause_s=pause, kleinstes_tempo_rpm=round(self.rpm(tief[1]), 1), tempo_danach_rpm=round(self.rpm(v), 1),
                            wieder_normal_nach_ms=round(1000 * (wieder - t)) if wieder else None, fehlercode=self.m.lies(r.FEHLER)[0],
                            urteil="läuft normal weiter" if 54 < self.rpm(v) < 66 else "läuft nicht normal weiter"))
        return dict(einzeln=aus)

    def fahrt(self):
        """fahrt.json: {"takt_s": 0.05, "rpm": [...]}. Richtungswechsel wie im Treiber: Halt, warten bis er steht, neu anfahren."""
        datei = self.ordner / "fahrt.json"
        if not datei.exists():
            return dict(urteil="ausgelassen, fahrt.json fehlt")
        plan = json.loads(datei.read_text(encoding="utf-8"))
        takt, werte = plan["takt_s"], [max(-RPM_MAX, min(RPM_MAX, int(round(w)))) for w in plan["rpm"]]
        f, soll, summe = self.neu("fahrt"), [0.0], 0.0
        for w in werte:
            summe += f.v_aus(w) * takt
            soll.append(summe)
        while f.jetzt() < takt * len(werte):
            beginn = f.jetzt()
            rpm = werte[min(len(werte) - 1, int(beginn / takt))]
            if rpm == 0 or rpm * f.v < 0:
                if f.v:
                    f.stopp()
                f.warte(beginn + TAKT_S)
                while rpm and abs(f.p[-1][1] - f.p[-3][1]) > 1:
                    f.lies()
            else:
                f.schritt(rpm)
                f.warte(beginn + TAKT_S)
        f.halt(1.0)

        def geplant(t):
            i = min(len(soll) - 2, int(t / takt))
            return soll[i] + (soll[i + 1] - soll[i]) * min(1.0, t / takt - i)
        neben = [(x - geplant(t)) / self.je_u * RAD_MM_JE_U for t, x in f.p if t <= takt * len(werte)]
        ende = (f.p[-1][1] - soll[-1]) / self.je_u * RAD_MM_JE_U
        return dict(dauer_s=round(takt * len(werte), 1), weg_mm=round(sum(abs(w) for w in werte) / 60 * takt * RAD_MM_JE_U),
                    am_ende_daneben_mm=round(ende, 1), hoechstens_daneben_mm=round(max(neben, key=abs), 1))


def satz(name, e):
    if "urteil" in e:
        return e["urteil"]
    if name == "anlauf":
        return f"beginnt {e['totzeit_ms']:.0f} ms nach dem Startbefehl zu drehen"
    if name == "tempo":
        return "; ".join(f"{w['von']} auf {w['auf']}: " + (f"{w['dauer_ms']} ms" if w["erreicht"] else f"NICHT ERREICHT ({w['tempo_danach_rpm']})")
                         for w in e["wechsel"])
    if name == "langsam":
        return "; ".join(f"{w['rpm']} U/min: {100 * w['langsamstes_stueck']:.0f} bis {100 * w['schnellstes_stueck']:.0f} % des Tempos" for w in e["einzeln"])
    if name == "umkehr":
        return "; ".join(f"{w['rpm']} U/min: {w['urteil']}" + (f", wendet nach {w['wendet_nach_ms']} ms" if "wendet_nach_ms" in w else "") for w in e["einzeln"])
    if name == "nah":
        return (f"{e['ueber_das_ziel_schritte']} Schritte über das Ziel, endet {e['endet_daneben_schritte']} daneben, steht nach {e['steht_nach_ms']} ms, "
                f"Fehlercode {e['fehlercode']}")
    if name == "halt":
        return "; ".join(f"{w['rpm']} U/min: steht nach {w['steht_nach_ms']} ms und {w['umdrehungen']} Umdrehungen" for w in e["einzeln"])
    if name == "luecke":
        return "; ".join(f"{w['pause_s']} s: {w['urteil']}, dazwischen {max(0, round(w['kleinstes_tempo_rpm']))} U/min" for w in e["einzeln"])
    return f"{e['weg_mm']} mm gefahren, am Ende {e['am_ende_daneben_mm']} mm daneben, höchstens {e['hoechstens_daneben_mm']} mm"


def main(argv=None, eingabe=input, sag=r.sagen):
    a = argparse.ArgumentParser(description="Ein ESS-Motor in kurzen Positionsschritten")
    a.add_argument("--port", help="zum Beispiel /dev/cu.usbserial-1420 oder COM5")
    a.add_argument("--nur", default=",".join(VERSUCHE), help="Versuche, mit Komma getrennt")
    a.add_argument("--ergebnis", default="schritttest_ergebnis.json")
    o = a.parse_args(argv)
    namen = o.nur.split(",")
    if [n for n in namen if n not in VERSUCHE]:
        a.error("unbekannter Versuch, möglich sind: " + ", ".join(VERSUCHE))

    def frage(text):
        try:
            return eingabe(text).strip()
        except (EOFError, OSError, KeyboardInterrupt):
            sag()
            return ""

    r.signale(r.signal.default_int_handler)
    try:
        import serial  # noqa: F401
    except ImportError:
        sag("Es fehlt pyserial, siehe README.md: python3 -m pip install pyserial")
        return 2
    da = [o.port] if o.port else r.anschluesse()
    if len(da) != 1:
        sag("Kein USB-Adapter gefunden. Steckt er?" if not da else "Mehrere Adapter, bitte den richtigen mit --port angeben: " + ", ".join(da))
        return 2
    sag(f"Suche den Motor an {da[0]} (es bewegt sich noch nichts) ...")
    try:
        m = r.finde_motor(da[0], sag)
    except r.PortWeg as e:
        sag(f"Der Anschluss lässt sich nicht öffnen: {e}")
        return 2
    if m is None:
        sag("Kein Motor antwortet. Bitte zuerst radmotortest.py --suchen ausführen, dort stehen Hinweise.")
        return 2
    kennung = dict(adresse=m.nr, baud=m.bus.baud, modell=f"{m.lies(0)[0]:#06x}", version=f"{m.lies(1)[0]:#06x}",
                   schritte_je_umdrehung=m.lies(r.SCHRITTE_JE_U)[0], fehlercode=m.lies(r.FEHLER)[0])
    sag(f"Gefunden: Adresse {m.nr}, Modell {kennung['modell']}, {kennung['schritte_je_umdrehung']} Schritte je Umdrehung")
    if kennung["fehlercode"]:
        sag(f"Der Motor meldet Fehler {kennung['fehlercode']}. Strom aus und wieder ein, dann noch einmal starten.")
        return 2
    sag(r.SICHERHEIT)
    sag("Nach dem JA laufen diese Versuche ohne weitere Fragen hintereinander, zusammen rund zwei bis drei Minuten:")
    for n in namen:
        sag(f"  {n:8s} {VERSUCHE[n]}")
    sag("Die Welle wechselt dabei Tempo und Richtung, höchstens gut vier Umdrehungen je Sekunde. Strg-C hält sofort an.\n")
    if frage("Zum Starten JA eintippen: ") != "JA":
        sag("Nichts gemacht. Starten kann nur ein Mensch, der neben dem Motor sitzt und in diesem Fenster JA eintippt.")
        return 1
    t, ergebnis, rc = Schritttest(m, kennung["schritte_je_umdrehung"], sag, Path(o.ergebnis).resolve().parent), {}, 0
    try:
        t.vorbereiten()
        for n in namen:
            sag(f"\n{n}: {VERSUCHE[n]}")
            for versuch in (1, 2):
                try:
                    ergebnis[n] = getattr(t, n)()
                    break
                except r.PortWeg:
                    raise
                except (r.KeineAntwort, Abbruch, ZeroDivisionError, StopIteration, ValueError) as e:
                    ergebnis[n] = dict(urteil=f"abgebrochen: {e or type(e).__name__}")
                    m.stopp()
                    sag(f"  {ergebnis[n]['urteil']}" + (", noch einmal" if versuch == 1 else ""))
            m.stopp()
            sag(f"  {satz(n, ergebnis[n])}")
            code = m.lies(r.FEHLER)[0]
            if code:
                sag(f"Der Motor meldet Fehler {code}, ich höre auf. Strom aus und wieder ein.")
                ergebnis[n]["fehlercode_danach"], rc = code, 2
                break
            time.sleep(0.5)
    except r.NichtAngehalten:
        rc = 3
    except r.KeineAntwort as e:
        sag(f"Abgebrochen: {e or 'keine Antwort vom Motor'}")
        rc = 2
    except KeyboardInterrupt:
        sag("\nAbgebrochen.")
        rc = 1
    r.signale(r.signal.SIG_IGN)
    try:
        m.stopp()
    except r.NichtAngehalten:
        rc = 3
        sag("\n!!! Der Motor hat das Anhalten nicht bestätigt. Dreht er noch: STROM AUS !!!")
    r.signale(r.signal.default_int_handler)
    sag("\n==================== Zusammenfassung ====================")
    for n, e in ergebnis.items():
        sag(f"{n:8s} {satz(n, e)}")
    gesehen = frage("\nIst Ihnen etwas aufgefallen, zum Beispiel Ruckeln, Rattern oder Brummen, und wobei? (Enter = nein) ") if rc < 3 else ""
    datei = r.freie_datei(o.ergebnis)
    datei.write_text(json.dumps(dict(motor=kennung, system=platform.system(), takt_s=TAKT_S, voraus_s=VORAUS_S, brems_s=BREMS_S, ein_telegramm=t.block, ergebnis=ergebnis,
                                     gesehen=gesehen, proben=t.roh)), encoding="utf-8")
    sag(f"Alle Messwerte stehen in {datei.resolve()}")
    m.bus.zu()
    return rc


if __name__ == "__main__":
    sys.exit(main())
