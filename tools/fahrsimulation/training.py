#!/usr/bin/env python3
"""Gerechnete Übungsfahrten zum Ansehen: fährt eine Folge von Räumen am Stück und schreibt sie für die App auf.

wegprobe.py rechnet Fahrten mit dem echten Planer, der echten Türregel, der echten Bewegungsfreigabe und voller Physik, einige
Male schneller als in Wirklichkeit und ohne den Rest der Software. Bisher kamen dabei nur Zahlen heraus. Hier entsteht dieselbe
Datei wie aus rekorder.py, mit Lage, Laserbildern, Wegen und Meldungen der Türregel.

    python3 training.py zuhause_2 --folge kueche,bad,schlafzimmer,flur --saat 1 --kennung training_1 [--traegt both:mug]

Eine Welt außerhalb des Repositorys: ihr Pfad statt des Namens, und --ablage für die Aufnahme.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER))
import wegprobe  # noqa: E402
from rekorder import SCAN_PAUSE, TAKT, WARTEN, b64  # noqa: E402

from homemy_simulation import mujoco_world  # noqa: E402
from homemy_simulation.carried import parse  # noqa: E402

SPALTEN = "x y yaw nick roll hoehe v w vSoll wSoll abstand radL radR".split()
JEDER = 3                   # nur jeder dritte Laserstrahl kommt in die Datei, sonst wird sie für das Handy zu groß


def deutsch(wert, stellen=1):
    return f"{wert:.{stellen}f}".replace(".", ",")


class Mitschrift:
    """Hört der Rechnung zu. Die Zeit zählt in Schritten der Physik, über alle Fahrten hinweg."""

    def __init__(self, wohnung, verzug):
        self.wohnung, self.verzug = wohnung, verzug
        self.lagen, self.scans, self.plaene, self.logs, self.marken = [], [], [], [], []
        self.abstand, self.umriss, self.raeder, self.wartet, self.weg, self.ging = 1.0, 1.0, np.zeros(2), "", 0.0, False
        self.gesagt = []                                    # (was, Tür), das seit dem letzten Auftrag schon im Protokoll steht
        self.anhaken()

    @property
    def jetzt(self):
        return len(self.lagen) * wegprobe.SCHRITT

    @property
    def achse(self):
        """Lage der Achse nach dem letzten Schritt."""
        x, y, g = self.lagen[-1][:3]
        return x + wegprobe.AXLE * math.cos(g), y + wegprobe.AXLE * math.sin(g), g

    def ereignis(self, text, art="gut", quelle="Übung"):
        print(f"[{self.jetzt:6.1f}] {text}", flush=True)
        self.gesagt.clear()
        self.marken.append([round(self.jetzt, 2), art, text])
        self.logs.append([round(self.jetzt, 2), "ereignis", quelle, text])

    def melden(self, stufe, quelle, text):
        self.logs.append([round(self.jetzt, 2), stufe, quelle, text])

    def anhaken(self):
        def nach(klasse, name, tun):
            vorher = getattr(klasse, name)

            def neu(selbst, *werte, **mehr):
                ergebnis = vorher(selbst, *werte, **mehr)
                tun(selbst, ergebnis, *werte, **mehr)
                return ergebnis
            setattr(klasse, name, neu)

        nach(mujoco_world.HomeWorld3D, "integrate_span", self._schritt)
        nach(wegprobe.Wohnung, "physik", self._beginn)
        nach(wegprobe.Wohnung, "scan", self._scan)
        nach(wegprobe.Wohnung, "abstand", self._abstand)
        nach(wegprobe.DoorPath, "result", self._tuer)
        nach(wegprobe.WayBack, "ask", self._zurueck)

    def _beginn(self, _, welt, *__):
        """Eine neue Fahrt beginnt mit einem neuen Modell: Die Räder drehen dort weiter, wo sie standen."""
        self.raeder = np.array(self.lagen[-1][11:13]) if self.lagen else np.zeros(2)
        self.ging = False

    def _schritt(self, welt, _, befehl, __):
        (nick, roll), mitte, (v, w) = welt.tilt, welt.centre, welt.body_velocity
        winkel = self.raeder + welt.wheel_angles / welt.wheel_radius
        zeile = (float(mitte[0]), float(mitte[1]), float(welt.pose[2]), nick, roll, float(mitte[2]), v, w, float(befehl[0]), float(befehl[1]),
                 self.abstand, float(winkel[0]), float(winkel[1]))
        if self.lagen:
            self.weg += math.dist(zeile[:2], self.lagen[-1][:2])
        self.lagen.append(zeile)

    def _abstand(self, _, wert, __, klinken=None):
        """Erst der Umriss zu Wänden und Möbeln, danach, wenn es welche gibt, die Arme zu den Klinken."""
        if klinken is None:
            self.umriss = wert
        self.abstand = min(self.umriss, wert)

    def _scan(self, wohnung, punkte, x, y, *__):
        """Nur was von der jetzigen Stelle aus gemessen ist: Die Türregel rechnet mit einem etwas älteren Bild."""
        if not self.lagen or math.dist((x, y), self.achse[:2]) > 1e-3 or self.scans and self.jetzt - self.scans[-1][0] < SCAN_PAUSE:
            return
        r = wegprobe.Wohnung.strahlen(punkte)[1][::JEDER]
        self.scans.append((self.jetzt, np.where(np.isfinite(r), np.rint(np.nan_to_num(r) * 1000), 0).astype(np.uint16)))

    def in_die_wohnung(self, punkte):
        """Von der verzogenen Karte zurück in die wahre Wohnung."""
        k, v = np.asarray(punkte, dtype=float), self.verzug
        p = k.copy()
        for _ in range(4):
            p = p + wegprobe.lagen(k - v.karte(p), 0.0, 0.0, -v.dreh)
        return p

    def _einmal(self, was, tuer, text):
        if all(w != was or math.dist(tuer, t) > 0.3 for w, t in self.gesagt):
            self.gesagt.append((was, tuer))
            self.melden("info", "door_path", text)

    def _tuer(self, regel, weg, *_):
        if regel.waiting != self.wartet:
            self.wartet = regel.waiting
            if self.wartet:
                self.melden("info", "door_path", f"Wartet vor der Tür: {WARTEN.get(self.wartet, self.wartet)}")
        for p in regel.passages:
            ort = p.door.x, p.door.y
            if p.passed or p.seen is None:
                continue
            daneben = 100 * float(p.door.local([(p.seen.x, p.seen.y)])[0, 1])
            self._einmal("Maß", ort, f"Tür gemessen: {100 * p.seen.width:.0f} cm breit, Mitte {deutsch(abs(daneben))} cm weiter {'links' if daneben > 0 else 'rechts'} als auf der Karte")
            if vor := p.beside(regel.limits):
                weit = max(100 * (p.width() / 2 - jut.tip) for jut in vor.values())
                self._einmal("Klinke", ort, f"Klinke erkannt: Der L2 sieht etwas {weit:.0f} cm in den Weg stehen, der Roboter weicht aus")
            if p.fitted and p.used is not None and p.used.course is not None:
                platz = p.used.course[(p.used.course[:, 0] > max(-0.3, p.used.course[0, 0] + 0.04)) & (p.used.course[:, 0] < 0.95), 3]
                if len(platz):
                    self._einmal("Linie", ort, f"Die übliche Linie ist zu eng. Er sucht die mit dem meisten Platz: überall mindestens {deutsch(100 * float(platz.min()))} cm")
        lauf = np.r_[0.0, np.cumsum(np.hypot(*np.diff(weg, axis=0).T))]
        p = self.in_die_wohnung(np.stack([np.interp(np.arange(0.0, lauf[-1] + 0.08, 0.08), lauf, spalte) for spalte in weg.T], 1))
        alt = self.plaene[-1] if self.plaene else None
        if alt is None or len(alt[1]) != len(p) or np.hypot(*(alt[1] - p).T).max() > 0.02:
            self.plaene.append((self.jetzt, p))

    def _zurueck(self, rueckweg, *_, **__):
        if rueckweg.going and not self.ging:
            self.melden("warn", "door_path", "Kommt nicht weiter und setzt auf der eigenen Spur zurück")
        self.ging = rueckweg.going

    def schreiben(self, pfad, kennung, zuhause, zahlen, traegt=None):
        roh, t = np.array(self.lagen), np.arange(len(self.lagen)) * wegprobe.SCHRITT
        z = np.arange(0.0, t[-1], TAKT)
        spur = {name: b64(np.interp(z, t, np.unwrap(roh[:, i]) if name == "yaw" else roh[:, i]), "<f4") for i, name in enumerate(SPALTEN)}
        daten = dict(format=1, id=kennung, zuhause=zuhause, takt=TAKT, dauer=round(float(z[-1]), 2), vMax=0.15, spur=spur,
                     scans=dict(t=[round(s[0], 2) for s in self.scans], n=len(self.scans[0][1]), winkel0=float(wegprobe.WINKEL[0]),
                                schritt=float(wegprobe.WINKEL[1] - wegprobe.WINKEL[0]) * JEDER, mm=b64(np.concatenate([s[1] for s in self.scans]), "<u2")),
                     karten=[], plaene=[dict(t=round(a, 2), xy=[round(float(v), 3) for v in p.ravel()]) for a, p in self.plaene],
                     kartenlage=[0.0, 0.0, 0.0], logs=self.logs, marken=self.marken, zahlen=zahlen)
        if traegt:
            daten["traegt"] = traegt
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def ueben(welt, folge, saat, kennung, ablage, domain):
    rng = np.random.default_rng(saat)
    wohnung = wegprobe.Wohnung(welt, physik=True)
    titel = {name: r["titel"] for name, r in json.loads(Path(welt).read_text())["rooms"].items()}
    unbekannt = [r for r in folge if r not in wohnung.ziele]
    if unbekannt or len(folge) < 2:
        raise SystemExit(f"Räume mit Ziel: {', '.join(wohnung.ziele)}; unbekannt: {', '.join(unbekannt) or 'keiner'}")
    verzug = wegprobe.Verzug(rng, wohnung.welt.start)
    planer = wegprobe.Planer(wohnung, verzug, rng, domain, {})
    schrift, ergebnisse = Mitschrift(wohnung, verzug), []
    try:
        lage = wohnung.ziele[folge[0]]
        for ziel in folge[1:]:
            schrift.ereignis(f"Auftrag: Fahre in Raum {titel[ziel]}.")
            von, vorher = schrift.jetzt, schrift.weg
            an, anlauf, eng, klemmen, *_ = wegprobe.fahren(wohnung, planer, verzug, rng, lage, wohnung.ziele[ziel], streuen=0.0)
            lage = schrift.achse
            ergebnisse.append((an, anlauf, eng))
            schrift.ereignis(f"Angekommen in {titel[ziel]}{'' if anlauf == 1 else f' im {anlauf}. Anlauf'}: {deutsch(schrift.weg - vorher)} m in {schrift.jetzt - von:.0f} s, "
                             f"nie näher als {deutsch(100 * eng)} cm an etwas." if an else f"{titel[ziel]} nicht erreicht: {klemmen[-1][0] if klemmen else 'Zeit um'}.",
                             "gut" if an else "schlecht")
            if not an:
                lage = wohnung.ziele[ziel]
    finally:
        planer.ende()
    if schrift.lagen:
        zahlen = [[f"{sum(e[0] for e in ergebnisse)} von {len(ergebnisse)}", "angekommen"], [f"{sum(e[0] and e[1] == 1 for e in ergebnisse)}", "im ersten Anlauf"],
                  [f"{deutsch(schrift.weg)} m", "gefahren"], [f"{deutsch(100 * min(e[2] for e in ergebnisse))} cm", "kleinster Abstand"]]
        name = Path(welt).stem
        schrift.schreiben(Path(ablage) / f"{kennung}.json", kennung, name, zahlen, parse(wegprobe.IN_DEN_HAENDEN) if wegprobe.TRAEGT else None)
        print("#" + json.dumps(dict(id=kennung, zahlen=zahlen, dauer=round(schrift.jetzt)), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("welt", help="Name in homemy_simulation/worlds oder Pfad einer Welt")
    a.add_argument("--folge", required=True, help="Räume mit Komma; im ersten beginnt er")
    a.add_argument("--saat", type=int, default=1)
    a.add_argument("--kennung", default=f"training_{int(time.time())}")
    a.add_argument("--ablage", default=str(HIER.parent / "fahrsimulation_app" / "daten" / "fahrten"))
    a.add_argument("--domain", type=int, default=178)
    a.add_argument("--traegt", default="", metavar="HAND:WAS", help="Gegenstand in der Hand, zum Beispiel right:mug oder both:bottle")
    w = a.parse_args()
    if w.traegt:
        parse(w.traegt)
        wegprobe.TRAEGT, wegprobe.IN_DEN_HAENDEN = True, w.traegt
    datei = Path(w.welt) if Path(w.welt).suffix == ".json" else wegprobe.QUELLE / "homemy_simulation" / "worlds" / f"{w.welt}.json"
    ueben(datei, w.folge.split(","), w.saat, w.kennung, w.ablage, w.domain)
