"""Virtuelle Tischanfahrt: hinfahren, Kante messen, zum Greifen oder Abstellen stehen, zurücksetzen, wegdrehen, abfahren.

Echter Code aus src/homemy_l2: Treiber, Filter, Kantenmessung, Anfahrt, Tempo-Regler, Haltezonen, Haltespeicher.
Nachgebildet sind Sensoren, Antrieb und Odometrie. Der Arm springt zwischen seinen festen Haltungen, das Greifen
selbst wird nicht gerechnet, auch nicht, ob der Arm anderen Dingen auf dem Tisch ausweicht. Kein ROS, keine Hardware.

Aufruf: python tischanfahrt.py streuung|hoch|fach|tuer|rund|stuehle|herum|noch|abstellen|faelle|alles <arm.urdf> [--fahrten 40] [--rauschen 0.01]
        [--json datei]

Wie weit weg er steht, sagt die Regel des Arms. Dafür muss dessen Paket roboterarm_planning in PYTHONPATH liegen (integration/arm), für
„abstellen“ eine Fassung, die standplatz.abstellen kennt.
"""
import argparse
import json
import math
import os
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import testfahrten as T
from homemy_l2.approach import OUTWARD, SHOULDER, TableApproach, arm_rule, on_the_edge, rule_to_put_down
from homemy_l2.drive import Drivetrain, VirtualRobot
from homemy_l2.edge import EYE, MOST, EdgeFinder, is_known
from homemy_l2.scene import Boxes, room, round_table, shelf, table
from homemy_l2.shapes import Shape
from homemy_l2.sim import Faults

# Haltungen des Arms in Grad (Arm-Repo, contracts/gelenke.md)
RUHE, KAMERA_VORN, BEREIT = (0,) * 6, (0, 0, 0, 50, 90, 0), (0, 35, 0, 90, 90, -20)
TRAGEN, TRAGEN_AM_TISCH = (0, 0, 0, 90, 90, 0), (-55, 88, 134, 107, 161, 41)
# Hält der Arm still, statt in „Tragen am Tisch“ zu gehen, über 0,79 m immer: Griff und 8 cm angehoben, 10 cm hinter der Kante und
# 5 cm außen neben der Schulter, gerechnet mit roboterarm_planning/erreichbar.py (Arm-Repo 3a83348). Höhe der Fläche: (Griff, angehoben)
GRIFFE = {0.75: ((-72, 42, 89, 99, 132, -7), (-62, 42, 59, 115, 137, -38)), 0.80: ((-62, 46, 72, 100, 136, -20), (-49, 49, 40, 111, 140, -51)),
          0.85: ((-47, 67, 76, 75, 154, -7), (-43, 71, 54, 81, 151, -30)),
          0.90: ((-24, 58, 26, 79, 119, -41), (-21, 70, 17, 79, 119, -55)), 0.92: ((-23, 61, 23, 80, 119, -45), (-20, 73, 16, 78, 119, -58))}
# Über dem Platz, 42 cm vor der Kante, 10 cm tief, mit 20 Grad geneigt gegriffen, gerechnet mit roboterarm_nachmessen/platz.py (Arm-Repo 87ccaee)
UEBER = {0.62: (-5, 40, 0, 51, 90, -20), 0.75: (-5, 49, 0, 78, 90, -57), 0.85: (-21, 66, 19, 80, 118, -71), 0.92: (-19, 78, 14, 76, 119, -80)}
ZIMMER = room(4.0, 4.0, 4.0, ceiling=True)
GREIFFELD = -0.22, 0.12     # m neben der Schulter nach außen und innen, docs/knowledge/table-approach.md
NEBEN_TUER = -0.27          # Neben einer Tür soll er bis 20 cm außen liegen, dazu kommen 5 cm Fehler der Kamera. Mit 25 cm gelangen im
                            # Arm-Repository noch 51 von 52 Griffen (27.12.2026).
# velocity_smoother vor der Kette (homemy_navigation/config/nav2.yaml): vor, zurück, drehen, dann Anfahren und Bremsen je Achse
TEMPO, RAMPEN = (0.12, 0.05, 0.25), ((0.12, 0.30), (0.30, 0.60))
DOSE = (0.066, 0.12)        # m Durchmesser und Höhe


def winkel(rechts, links=RUHE):
    return {arm: dict(zip(T._modell.arm.names, np.radians(w))) for arm, w in (('rechts', rechts), ('links', links))}


def fahrhaltung(neigung):
    """So trägt er von Raum zu Raum (docs/decisions/2026-12-29-carrying-pose.md). neigung: Grad, die der Greifer beim Greifen nach unten zeigte"""
    return 0, 0, 5, 25 + neigung / 4, 90, 65 - 1.25 * neigung


def armregel():
    """Wo der Arm stehen will, None ohne sein Paket"""
    try:
        return arm_rule()
    except ImportError:
        return None


def zeile(hoehe, darauf=0, seed=0, links=-1.3, rechts=1.3):
    """Küchenzeile oder Kommode vor einer Wand: 4 cm Überstand, Sockel, Hängeschränke 52 cm darüber. darauf: Anteil der Breite, der voll steht."""
    teile = [((0.0, links, hoehe - 0.04), (0.61, rechts, hoehe)), ((0.04, links, 0.10), (0.61, rechts, hoehe - 0.04)),
             ((0.09, links, 0.0), (0.61, rechts, 0.10)), ((0.61, links - 0.5, 0.0), (0.71, rechts + 0.5, 2.5)),
             ((0.26, links, hoehe + 0.52), (0.61, rechts, 2.2))]
    z, y = np.random.default_rng(seed), links + 0.1
    while darauf and y < rechts - 0.3:
        breit, tief = z.uniform(0.07, 0.30), z.uniform(0.05, 0.35)
        if z.random() < darauf and not -0.35 < y + breit / 2 < 0.35:        # der Platz des Gegenstands ist frei
            teile.append(((tief, y, hoehe), (min(0.6, tief + z.uniform(0.07, 0.25)), y + breit, hoehe + z.uniform(0.05, 0.35))))
        y += breit + z.uniform(0.02, 0.12)
    return teile


class Fahrt:
    """Ein Roboter vor einem Tisch, dessen Kante bei x = 0 liegt. abstand: m von der Robotermitte zur Kante.

    gesagt: Höhe der Fläche im Auftrag, None: Niemand kennt sie. rund: Halbmesser eines runden Tisches, sein vorderster Punkt liegt bei (0, 0).
    traegt: (Name aus testfahrten.GEGENSTAENDE, neigung für fahrhaltung), das soll er bei ding abstellen. None: Er soll ding greifen."""

    def __init__(self, abstand=1.3, seitlich=0.0, schief=0.0, ding=(0.15, 0.0), hoehe=0.75, dazu=(), fehler=(0.0, 0.0), gesagt=None, rund=0.0,
                 drift=(0.0, 0.0), seed=0, bremse=0.5, verzug=0.1, faults=None, mute=None, tisch=None, arm='rechts', trugbild=0.0, traegt=None):
        self.rund, self.traegt = rund, traegt
        self.tisch = (round_table(0.0, rund, hoehe) if rund else table(0.0, hoehe) if tisch is None else tisch) + list(dazu)
        r, h = DOSE[0] / 2, DOSE[1]
        self.dose = [((ding[0] - r, ding[1] - r, hoehe), (ding[0] + r, ding[1] + r, hoehe + h))] if ding and not traegt else []
        self.ding = np.array(ding if ding else (0.15, 0.0))
        self.beim_halt = None                   # Haltung des Arms ab dem ersten Halt, sonst hängt er bis zum Tisch
        self.r = r = VirtualRobot(T._modell, self.tisch, Boxes(self.tisch + self.dose + ZIMMER), winkel(RUHE), seed=seed, head_hz=T._kopf,
                                  noise=T._rauschen, governor=T._regler, drivetrain=Drivetrain(delay=verzug, braking=bremse), drift=drift,
                                  mute=mute, **({'faults': faults} if faults else {}))
        # seitlich: so weit links von der Stelle, an der der Gegenstand mitten im Greiffeld steht
        self.arm, self.links = arm, -1 if arm == 'links' else 1
        if traegt:
            self.arm_nach(fahrhaltung(traegt[1]), T.GEGENSTAENDE[traegt[0]])
        r.x, r.y, r.yaw = -abstand, self.ding[1] + self.links * (SHOULDER + OUTWARD) + seitlich, math.radians(schief)
        r.believed = r.x, r.y, r.yaw
        r.track = [(0.0, *r.believed)]
        self.hoehe = hoehe
        self.finder = EdgeFinder(from_afar=True, height=gesagt)
        self.anfahrt = TableApproach(tuple(self.ding + fehler), arm, rule=rule_to_put_down() if traegt else armregel(), puts_down=bool(traegt))
        self.geglaettet = 0.0, 0.0
        r.on_surroundings = self._kante
        self.phase, self.engste = 'hin', {}
        self.hand, self.quer = None, 0.0        # Gegenstand im Greifer, im Rahmen des Roboters; so weit wandert er über der Fläche zur Seite
        self.richtung = 0.0                     # rad, in die der Roboter zum Greifen schaut
        self.wechsel = {}                       # {Zeit: Funktion}, etwas geschieht unterwegs
        self.trugbild = math.radians(trugbild)  # so schief sieht die Kante aus, solange er weiter als 0,6 m weg ist

    def arm_nach(self, haltung, haelt=None):
        """Der Arm, der arbeitet, nimmt diese Haltung ein, der andere hängt. In der Fahrhaltung sagt das Tor, dass eine Hand vorn ist."""
        self.r.move_arms(winkel(*((RUHE, haltung) if self.arm == 'links' else (haltung,))), (self.arm,) if haelt else (), haelt)
        self.r.hands = bool(haelt) and haltung[3] < 40

    def _kante(self, stamp, points, where):
        self.anfahrt.space.on_way(points, where)
        view, self.finder.measured = self.anfahrt.view(where), self.anfahrt.height
        kante, warum = self.finder.add(stamp, points, where, view)
        if kante and kante.distance > 0.6:
            kante = replace(kante, angle=kante.angle + self.trugbild)
        self.anfahrt.on_edge(stamp, view, kante, warum)

    def schritt(self, v, w):
        """0,05 s lang diesen Befehl geben, durch den velocity_smoother."""
        for t in [t for t in self.wechsel if self.r.now >= t]:
            self.wechsel.pop(t)(self)
        soll = min(max(v, -TEMPO[1]), TEMPO[0]), min(max(w, -TEMPO[2]), TEMPO[2])
        self.geglaettet = v, w = tuple(
            ist + min(max(s - ist, -g / 20), g / 20) for s, ist, (an, ab) in zip(soll, self.geglaettet, RAMPEN)
            for g in [an if abs(s) >= abs(ist) and s * ist >= 0 else ab])
        for _ in range(10):
            self.r.step(v, w)
        self.engste[self.phase] = min(self.engste.get(self.phase, 1.0), self.r.gap(coarse=True))
        if self.hand is not None and self.phase == 'zurueck':       # der Arm hält still, bis der Roboter weg ist
            c, s = math.cos(self.r.yaw), math.sin(self.r.yaw)
            x, y = self.r.x + c * self.hand[0] - s * self.hand[1], self.r.y + s * self.hand[0] + c * self.hand[1]
            if (self.rund - math.hypot(x - self.rund, y) if self.rund else x) > -DOSE[0] / 2:
                a, b = math.cos(self.richtung), math.sin(self.richtung)
                self.quer = max(self.quer, abs(a * (y - self.ding[1]) - b * (x - self.ding[0])))

    def regeln(self, laenger=120.0):
        """Die Anfahrt fahren lassen, bis sie fertig ist."""
        ende = self.r.now + laenger
        while not self.anfahrt.done and self.r.now < ende and self.engste.get(self.phase, 1.0) > 0:
            self.schritt(*self.anfahrt.update(self.r.now, self.r.believed))
            if self.beim_halt and self.anfahrt.state == 'creeps to the table':
                self.r.move_arms(winkel(self.beim_halt))
                self.beim_halt = None
        for _ in range(10):
            self.schritt(0.0, 0.0)
        return self.anfahrt.state

    def umbauen(self, dazu=()):
        """Anderes steht herum. Der Gegenstand zählt nicht als Berührung: Die Hand soll ja hin."""
        self.r.place(self.tisch + list(dazu), Boxes(self.tisch + list(dazu) + self.dose + ZIMMER))

    def stand(self):
        """(m zur Kante, m des Gegenstands neben der Schulter, nach innen positiv, Grad schief), alles in Wahrheit

        Vor einem runden Tisch ist es die Gerade quer zum Roboter, die den Tisch vorn berührt. Schief dazu kann er nicht stehen."""
        c, s = math.cos(self.r.yaw), math.sin(self.r.yaw)
        dx, dy = self.ding - [self.r.x, self.r.y]
        neben = self.links * (-s * dx + c * dy) + SHOULDER
        if self.rund:
            return c * (self.rund - self.r.x) - s * self.r.y - self.rund, neben, 0.0
        return -self.r.x, neben, math.degrees(self.r.yaw)

    def tiefe(self):
        """m, die der Gegenstand hinter der Kante liegt, in Wahrheit"""
        c, s = math.cos(self.r.yaw), math.sin(self.r.yaw)
        return c * (self.ding[0] - self.r.x) + s * (self.ding[1] - self.r.y) - self.stand()[0]

    def mitte(self):
        """Grad, die die Mitte des runden Tisches neben dem Gegenstand liegt, so wie der Roboter schaut, nach außen positiv, in Wahrheit"""
        return -self.links * math.degrees(math.remainder(math.atan2(-self.ding[1], self.rund - self.ding[0]) - self.r.yaw, math.tau))

    def was_der_arm_hoert(self, sekunden=3.0):
        """So lange fragt er am Standplatz, wenn es klappt: Kanten wie aus edge_node.py, und der Platz wie aus table_node.py"""
        r, a, kanten, bekannt = self.r, self.anfahrt, [], self.anfahrt.edge()
        finder, bekannt = EdgeFinder(height=bekannt[3]), (*on_the_edge(*bekannt), bekannt[3], bekannt[0])
        platz, vorher, finder.measured = a.space.look(r.believed, a.errors(r.believed)[0]), r.on_surroundings, finder.height

        def hoeren(stamp, points, where):
            platz.add(points, np.array(EYE))
            kante, _ = finder.add(stamp, points, where)
            if kante and finder.used >= MOST and is_known(kante, where, bekannt):
                kanten.append(kante)
        r.on_surroundings = hoeren
        for _ in range(round(20 * sekunden)):
            self.schritt(0.0, 0.0)
        r.on_surroundings = vorher
        return kanten, *platz.space()

    def noch_einmal(self):
        """Der Arm kam nicht an den Gegenstand: weg vom Tisch, und derselbe Auftrag noch einmal, mit dem Ort, den der Arm gemessen hat."""
        r, vorher = self.r, self.anfahrt
        d = self.ding - [r.x, r.y]
        weit, seite = math.hypot(*d), math.atan2(d[1], d[0]) - r.yaw + r.believed[2]
        ort = r.believed[0] + weit * math.cos(seite), r.believed[1] + weit * math.sin(seite)
        r.latch.way_at = (r.latch.way_at or r.now) - 90         # so lange hat der Arm es versucht
        self.phase = 'zurueck'
        vorher.leave(r.now)
        if self.regeln() == 'is away':
            self.finder.forget()
            self.phase, self.anfahrt = 'hin', TableApproach(ort, self.arm, rule=vorher.rule)
            self.anfahrt.space, self.anfahrt.again = vorher.space, True         # wie table_node.py
            self.regeln()
        return self.anfahrt


def was_er_daraus_macht(kanten, weit, schief, hoehe):
    """(m, Grad, m, m): So viel weiter weg als in Wahrheit hält der Arm die Kante höchstens, bis 20 cm neben dem, was der L2 von ihr sieht, so viel
    schiefer und höher, und seine Reserve (Arm-Repository, flaeche.py). weit, schief: m und Grad in Wahrheit, auf der Mittellinie des Roboters."""
    neben, fehler = np.array([(k.across, k.distance_error) if k.radius else k.best for k in kanten]).T
    ab, grad, hoch, drehfehler = np.median([(k.distance, math.degrees(k.angle), k.height, k.angle_error) for k in kanten], axis=0)
    zu_weit = [ab - weit - (math.tan(math.radians(grad)) - math.tan(math.radians(schief))) * y for y in (np.median(neben) - 0.2, np.median(neben) + 0.2)]
    return [round(float(v), 4) for v in (max(zu_weit, key=abs), grad - schief, hoch - hoehe, 2 * np.median(fehler) + 0.7 * drehfehler)]


def aufgabe(auftrag):
    """Die ganze Kette. auftrag: Name, Zufallszahl und was an der Fahrt anders ist."""
    name, seed, anders = auftrag
    eigenes = 'dann', 'beim_halt', 'beim_greifen', 'haengt', 'tuer', 'noch', 'zurueck'
    dann, beim_halt, beim_greifen, haengt, tuer, noch, zurueck = (anders.get(k) for k in eigenes)
    anders = {k: v for k, v in anders.items() if k not in eigenes}
    f = Fahrt(seed=seed, **anders)
    r, a = f.r, f.anfahrt
    r.wait(0.9)
    r.latch.release(r.now)
    f.wechsel.update(dann or {})
    f.beim_halt = beim_halt
    ergebnis = dict(name=name, seed=seed, start=[round(-r.x, 2), round(r.y - f.ding[1] - SHOULDER - OUTWARD, 2), round(math.degrees(r.yaw), 1)])
    f.regeln()
    if noch and a.state == 'stands at the table':
        ergebnis['zuerst'], a = round(f.mitte()), f.noch_einmal()
    ab, neben, schief = f.stand()
    ergebnis.update(hin=a.state, warum=a.why, dauer=round(r.now, 1), versuche=a.tries + 1, abstand=round(ab, 4), neben=round(neben, 4),
                    schief=round(schief, 2), ablauf=[(round(t, 1), s, w) for t, s, w in a.history], hoehe=f.hoehe, soll=a.stand,
                    rund=f.rund, tiefe=round(f.tiefe(), 3), herum=round(math.degrees(r.yaw)), mitte=round(f.mitte()), reicht=a.rule is None or a.rule(f.hoehe, f.tiefe(), a.stand) is not None)
    if a.state == 'stands at the table':
        f.phase = 'greifen'
        # Was der Arm über den Platz neben dem Roboter hört, und wie viel dort in Wahrheit ist, neben der Mitte des Roboters
        platz, warum = a.space.look(r.believed, a.errors(r.believed)[0]).space()
        if f.traegt:
            kanten, platz, warum = f.was_der_arm_hoert()
            schraeg = 0.0 if f.rund else r.yaw              # an einem runden Tisch gilt die Gerade quer zum Roboter
            wahr = f.stand()[0] / math.cos(schraeg) + (zurueck or 0.0), -math.degrees(schraeg), f.hoehe
            ergebnis['kanten'], ergebnis['kante'] = len(kanten), was_er_daraus_macht(kanten, *wahr) if kanten else None
        ergebnis['platz'] = [round(float(v), 3) for v in platz] if platz else warum
        if tuer:
            ergebnis['tuer'], ergebnis['tuer_gemeldet'] = round(tuer + abs(r.y - f.ding[1]), 3), platz and round(platz[1 if f.links > 0 else 0], 3)
        # An Tischen hält der Arm mal still und mal nicht, das hängt davon ab, ob er dort freien Platz gesehen hat.
        hoch = next((GRIFFE[h] for h in sorted(GRIFFE) if f.hoehe > 0.79 and h > f.hoehe - 0.03 or seed % 2 and h > f.hoehe - 0.01), None)
        # Aus einem Fach und zwischen Stühlen greift er jedes Mal anders, das rechnet das Arm-Repository. Hier bleibt der Arm dann hängen.
        for haltung in () if haengt or f.traegt else (KAMERA_VORN, hoch[0] if hoch else BEREIT):
            r.move_arms(winkel(haltung))
            for _ in range(40):
                f.schritt(0.0, 0.0)
        if f.traegt:
            was, neigung = f.traegt
            if neigung == 20 and not haengt:
                f.arm_nach(UEBER[min(UEBER, key=lambda h: abs(h - f.hoehe))], T.GEGENSTAENDE[was])
                for _ in range(40):
                    f.schritt(0.0, 0.0)
            f.arm_nach(RUHE)
        elif not haengt:
            r.move_arms(winkel(hoch[1] if hoch else TRAGEN_AM_TISCH), ('rechts',), dose())
        f.dose = []
        f.umbauen()
        if beim_greifen:
            beim_greifen(f)
        for _ in range(40):
            f.schritt(0.0, 0.0)
        c, s = math.cos(r.yaw), math.sin(r.yaw)
        dx, dy = f.ding - [r.x, r.y]
        f.hand = c * dx + s * dy, -s * dx + c * dy
        r.latch.way_at = (r.latch.way_at or r.now) - 90         # so lange hat der Arm gearbeitet
        f.phase, start, f.richtung = 'zurueck', r.now, r.yaw if f.rund else 0.0
        a.leave(r.now)                                          # der Arm hält so lange still
        ergebnis['zurueck'], ergebnis['zurueck_warum'] = f.regeln(100.0), a.why
        ergebnis['zurueck_auf'], ergebnis['quer'] = round(f.stand()[0], 3), round(f.quer, 4)
        if a.state == 'is away' and not f.traegt:
            r.move_arms(winkel(*((RUHE, TRAGEN) if f.arm == 'links' else (TRAGEN,))), (f.arm or 'rechts',), dose())
            for _ in range(40):
                f.schritt(0.0, 0.0)
        if a.state == 'is away':
            # Zur Seite, zu der mehr Platz ist, wie es ein Planer tut. Ist beides frei, mal links, mal rechts.
            links, rechts = (min(r.governor.arms[1 + i], r.governor.seen[i]) for i in (0, 1))
            seite = (1 if links > rechts else -1) if min(links, rechts) < 0.6 < max(links, rechts) else 1 if seed % 2 else -1
            ergebnis['drehen_frei'] = [round(math.degrees(x)) for x in (links, rechts, r.yaw)]
            f.phase, yaw = 'wegdrehen', r.yaw
            ende = r.now + 40
            while r.now < ende and abs(r.yaw - yaw) < math.pi - 0.05:
                f.schritt(0.0, 0.3 * seite)
            ergebnis['gedreht'] = round(math.degrees(abs(r.yaw - yaw)))
            f.phase, x, y, ende = 'abfahren', r.x, r.y, r.now + 30     # höchstens 0,12 m/s, neben dem Tisch noch weniger
            while r.now < ende and math.dist((x, y), (r.x, r.y)) < 0.8:
                f.schritt(0.3, 0.0)
            ergebnis['abgefahren'] = round(math.dist((x, y), (r.x, r.y)), 2)
        ergebnis['dauer_weg'] = round(r.now - start, 1)
    ergebnis.update(engste={k: round(v, 4) for k, v in f.engste.items()}, person=r.latch.needs_person, grund=r.latch.reason)
    return ergebnis


def dose():
    """In halber Höhe gegriffen, im Rahmen des Greifpunkts, dessen x nach oben zeigt"""
    from homemy_l2.frames import rpy
    return Shape('cylinder', rpy(0, math.pi / 2, 0), np.zeros(3), np.array([DOSE[0] / 2, DOSE[1]]))


def gelungen(e):
    return (e['hin'] == 'stands at the table' and -0.03 <= e['abstand'] - e['soll'] <= 0.02 and abs(e['schief']) <= 3
            and (NEBEN_TUER if 'tuer' in e else GREIFFELD[0]) <= e['neben'] <= GREIFFELD[1] and e.get('gedreht', 0) >= 170 and e.get('abgefahren', 0) >= 0.7
            and min(e['engste'].values()) > 0 and e['quer'] < 0.03 and not e['person'] and ('kanten' not in e or not woran(e)))


def woran(e):
    """Woran es läge, dass der Arm nach dem Heranfahren nicht abstellt (Arm-Repository, contracts/flaeche.md), '' sonst"""
    if e['kanten'] < 5:
        return f"nur {e['kanten']} Kanten"
    weiter, _, hoeher, reserve = e['kante']             # zu nah gemeldet schadet weniger, denn die Handkamera sieht nach, was dort ist
    if reserve > 0.030 or not -0.03 < weiter < max(0.010, reserve) or abs(hoeher) > 0.010:
        return f"Kante ungenau {e['kante']}"
    if isinstance(e['platz'], str):
        return e['platz']
    zu_viel = 'tuer' in e and e['tuer_gemeldet'] > e['tuer']
    return f"Platz {e['platz']}" if e['platz'][3] < 0.10 or zu_viel else ''


# ---- Reihen --------------------------------------------------------------------------------------------------------

def zufall(seed):
    """Wie die Navigation ihn abliefert: 0,95 bis 1,6 m vor der Kante, bis 20 cm daneben, bis 15 Grad schief."""
    z = np.random.default_rng(seed).uniform
    return dict(abstand=z(0.95, 1.6), seitlich=z(-0.2, 0.2), schief=z(-15, 15), ding=(z(0.10, 0.24), z(-0.45, 0.35)),
                hoehe=[0.72, 0.75, 0.78][seed % 3], fehler=(z(-0.05, 0.05), z(-0.05, 0.05)), drift=(z(-0.03, 0.03), z(-0.03, 0.03)))


def hohe_flaeche(seed):
    """Dasselbe an Kommode und Küchenzeile, halb voll gestellt. Aus der Küche wird er 0,85 bis 1,3 m davor abgeliefert."""
    z, hoehe = np.random.default_rng(seed).uniform, (0.80, 0.85, 0.88, 0.91, 0.92)[seed % 5]
    ding = z(0.08, 0.18), z(-0.10, 0.10)
    return dict(abstand=z(0.85, 1.3), seitlich=z(-0.2, 0.2), schief=z(-15, 15), ding=ding, hoehe=hoehe, tisch=zeile(hoehe, 0.5, seed),
                fehler=(z(-0.05, 0.05), z(-0.05, 0.05)), drift=(z(-0.03, 0.03), z(-0.03, 0.03)))


def im_fach(seed):
    """Regale mit einem Boden zwischen 0,56 und 0,92 m, 33 bis 80 cm breit, innen 26 bis 42 cm hoch wie im Arm-Repository, voll gestellt.

    Gesagt ist die Höhe des Bodens auf 5 cm.
    """
    w = np.random.default_rng(7000 + seed)
    z, arm, hoehe = w.uniform, ('rechts', 'links')[seed % 2], w.uniform(0.56, 0.92)
    breit, licht, tief = z(0.33, 0.80), z(0.26, 0.42), z(0.28, 0.38)
    rechts = -z(0.11, max(breit - 0.11, 0.12))
    fach = shelf(0.0, hoehe, rechts, rechts + breit, licht, tief, recessed=(zurueck := z(0, 0.02)))
    return dict(zurueck=zurueck, abstand=z(0.85, 1.3), seitlich=z(-0.2, 0.2), schief=z(-15, 15), ding=(z(0.06, 0.18), 0.0), hoehe=hoehe, arm=arm, haengt=True,
                tisch=fach + eingeraeumt(w, hoehe, rechts, rechts + breit, licht, tief), gesagt=min(0.93, max(0.55, hoehe + z(-0.05, 0.05))),
                fehler=(z(-0.05, 0.05), z(-0.05, 0.05)), drift=(z(-0.03, 0.03), z(-0.03, 0.03)))


def mit_tuer(seed):
    """Dieselben Fächer in einem Schrank, dessen Tür auf der Seite des Arms im rechten Winkel absteht.

    Ab 60 cm Breite hat er zwei Türen, die andere ist zu. Daneben stehen oft noch andere Schränke. Geschlossene Türen stehen 2 cm vor, mit
    Griffen 5,5 cm.
    """
    w = np.random.default_rng(8000 + seed)
    z, anders = w.uniform, im_fach(seed)
    seite, hoehe = (-1, 1)[seed % 2], anders['hoehe']
    breit, licht, tief, zurueck = z(0.36, 1.0), z(0.26, 0.42), z(0.28, 0.38), z(0, 0.02)
    offen = breit if breit < 0.6 else breit / 2
    aussen = z(0.11, offen - 0.11)                                       # so weit steht die Tür neben dem Gegenstand
    rechts, links = (-aussen, breit - aussen) if seite < 0 else (aussen - breit, aussen)
    zu = [] if offen == breit else [(rechts + offen + 0.002, links) if seite < 0 else (rechts, links - offen - 0.002)]
    zu += [(links + 0.02, links + 0.5)] * (seed % 3 != 0) + [(rechts - 0.5, rechts - 0.02)] * (seed % 4 != 0)
    fach = shelf(0.0, hoehe, rechts, links, licht, tief, zurueck, door=offen, side=seite, shut=zu, handles=seed % 5 != 0)
    return anders | dict(tisch=fach + eingeraeumt(w, hoehe, rechts, links, licht, tief), tuer=aussen, zurueck=zurueck)


def am_runden(seed, seite=50, ab=0.95, stuehle=0):
    """Runde Tische von 0,6 bis 1,5 m. Der Gegenstand liegt 5 bis 20 cm hinter dem Rand, bis so viele Grad neben der Richtung zur Tischmitte.

    stuehle: So viele stehen darum, die Lehnen 5 bis 35 cm vor dem Rand und mindestens 60 Grad neben seiner Vorderseite. Bei jedem vierten Tisch
    nennt der Auftrag die Höhe, auf 5 cm genau.
    """
    z = np.random.default_rng(9000 + seed).uniform
    halb, rand, neben = z(0.30, 0.75), z(0.05, 0.20), math.radians(z(-seite, seite))
    ding = halb - (halb - rand) * math.cos(neben), (halb - rand) * math.sin(neben)
    hoehe = (0.72, 0.75, 0.78, 0.65)[seed // 2 % 4]
    fahrt = dict(abstand=z(ab, 1.6), seitlich=z(-0.2, 0.2), schief=z(-15, 15), ding=ding, hoehe=hoehe, rund=halb,
                 arm=('rechts', 'links')[seed % 2], fehler=(z(-0.05, 0.05), z(-0.05, 0.05)), drift=(z(-0.03, 0.03), z(-0.03, 0.03)),
                 gesagt=hoehe + z(-0.05, 0.05) if seed % 4 == 1 else None)
    plaetze = (z(60, 80), -z(60, 80), z(130, 170), -z(130, 170))[:stuehle]
    return fahrt | dict(dazu=[teil for grad in plaetze for teil in stuhl_am(halb, grad, z(0.05, 0.35))], haengt=bool(plaetze))


def abstellen(seed):
    """Mit vollem Greifer an alles, worauf er etwas abstellt: Tisch, Zeile, runder Tisch, Regalfach, Schrank mit offener Tür, ab 0,61 m hoch."""
    wohin, nummer = seed % 5, seed // 5
    neigung = np.random.default_rng(6000 + seed).uniform(0, 40)
    while (anders := (zufall, hohe_flaeche, am_runden, im_fach, mit_tuer)[wohin](nummer))['hoehe'] < 0.61:
        nummer += 1000
    return anders | dict(traegt=(list(T.GEGENSTAENDE)[nummer % 3], 20 if nummer % 2 else neigung), arm=('rechts', 'links')[nummer % 2 if wohin > 1 else nummer // 2 % 2])


def stuhl_am(halb, grad, weg):
    """Ein Stuhl an einem runden Tisch, so viele Grad neben HomeMYs Weg, die Lehne so viele m vor dem Rand."""
    a, dinge = math.radians(180 - grad), []

    def bei(hinaus, quer, dick, unten, oben):
        dinge.append((halb + hinaus * math.cos(a) - quer * math.sin(a), hinaus * math.sin(a) + quer * math.cos(a), dick, unten, oben))
    lehne = halb + weg
    bei(lehne - 0.21, 0.0, 0.21, 0.43, 0.46)
    for quer in (-0.18, -0.09, 0.0, 0.09, 0.18):
        bei(lehne, quer, 0.015, 0.46, 0.92)
    for hinaus, quer in ((0.0, -0.18), (0.0, 0.18), (-0.36, -0.15), (-0.36, 0.15)):
        bei(lehne + hinaus, quer, 0.015, 0.0, 0.46)
    return dinge


def eingeraeumt(w, hoehe, rechts, links, licht, tief):
    """Kästen auf dem Boden dieser Höhe und auf denen darüber und darunter. Der Platz des Gegenstands bei y = 0 ist frei."""
    dinge = []
    for h in (hoehe + n * (licht + 0.018) for n in (-1, 0, 1)):
        y = rechts + 0.01
        while y < links - 0.08:
            breit, vorn = w.uniform(0.05, 0.20), w.uniform(0.01, tief - 0.10)
            ende = min(y + breit, links - 0.005)
            if w.random() < 0.5 and not (h == hoehe and ende > -0.09 and y < 0.09):
                dinge.append(((vorn, y, h), (min(tief, vorn + w.uniform(0.06, 0.20)), ende, h + w.uniform(0.05, licht - 0.03))))
            y += breit + w.uniform(0.01, 0.10)
    return dinge


def davor(x0, x1, y0=-0.2, y1=0.2, hoehe=1.7):
    return [((x0, y0, 0), (x1, y1, hoehe))]


def tritt_hin(weg, breit=0.2):
    """Eine Person tritt zwischen Roboter und Tisch und geht nach so vielen Sekunden wieder."""
    def kommt(f):
        vorn = f.r.x + 0.20 + 0.25              # 25 cm vor dem Sockel
        f.umbauen(davor(vorn, vorn + 0.25, f.r.y - breit, f.r.y + breit))
        f.wechsel[f.r.now + weg] = lambda f: f.umbauen()
    return kommt


def steht_hinten(weg):
    """Während der Arm arbeitet, stellt sich jemand 25 cm hinter den Roboter."""
    def kommt(f):
        f.umbauen(davor(f.r.x - 0.55, f.r.x - 0.45, f.r.y - 0.15, f.r.y + 0.15))
        f.wechsel[f.r.now + weg] = lambda f: f.umbauen()
    return kommt


def ovaler_tisch(lang=1.8, breit=1.0, hoehe=0.75, streifen=0.01):
    """Mit der langen Seite zum Roboter, auf einem Fuß in der Mitte."""
    y = np.arange(-lang / 2, lang / 2 - streifen / 2, streifen)
    vorn = breit / 2 * (1 - np.sqrt(1 - ((y + streifen / 2) / (lang / 2)) ** 2))
    platte = [((a, b, hoehe - 0.03), (breit - a, b + streifen, hoehe)) for a, b in zip(vorn, y)]
    return platte + [((breit / 2 - 0.04, -0.04, 0), (breit / 2 + 0.04, 0.04, hoehe - 0.03))]


STUHL = [((-0.30, 0.05, 0.43), (0.10, 0.45, 0.46)), ((-0.30, 0.05, 0.46), (-0.27, 0.45, 0.9))] + [
    ((x, y, 0), (x + 0.03, y + 0.03, 0.43)) for x in (-0.30, 0.07) for y in (0.05, 0.42)]
AB = 'gave up'
# Name: (Änderungen, was herauskommen soll: None = die ganze Aufgabe, sonst Aufgeben mit diesem Grund)
FAELLE = {
    'gerade davor': ({}, None),
    'nur 0,75 m davor, 20 cm daneben': (dict(abstand=0.75, seitlich=0.2), None),
    'nur 0,65 m davor, 10 cm daneben': (dict(abstand=0.65, seitlich=-0.1), None),
    '40 Grad schief': (dict(schief=40), None),
    '35 cm daneben': (dict(abstand=1.5, seitlich=-0.35), None),
    'Tisch 0,60 m hoch': (dict(hoehe=0.60), None),
    'Tisch 0,79 m hoch': (dict(hoehe=0.785), None),
    'Gegenstand an der linken Tischecke': (dict(ding=(0.15, 0.50)), None),
    'Gegenstand an der rechten Tischecke': (dict(ding=(0.15, -0.52)), None),
    'Vase und Teller am Tischrand': (dict(dazu=[((0.03, 0.24, 0.75), (0.13, 0.34, 1.0)), ((0.02, -0.45, 0.75), (0.24, -0.23, 0.77))]), None),
    'Tischdecke hängt 20 cm herunter': (dict(dazu=[((-0.005, -0.6, 0.55), (0.0, 0.6, 0.752))]), None),
    'Kante sieht von weitem 8 Grad schief aus': (dict(trugbild=8), None),
    'Küchenzeile sieht von weitem 8 Grad schief aus': (dict(tisch=zeile(0.92, 0.5), hoehe=0.92, trugbild=-8), None),
    'Person tritt für 6 s dazwischen': (dict(dann={3.0: tritt_hin(6)}), None),
    'Netzwerkkabel 2 s ab, beim Fahren': (dict(faults=Faults(unplugged=((5.0, 7.0),))), None),
    'Netzwerkkabel 2 s ab, beim Kriechen': (dict(faults=Faults(unplugged=((12.0, 14.0),))), None),
    'L2 startet neu, 40 s': (dict(faults=Faults(unplugged=((5.0, 45.0),))), None),
    'Scan vom Sockel fehlt 5 s': (dict(mute={'scan': ((5.0, 10.0),)}), None),
    'schwache Bremse 0,25 m/s², 0,25 s': (dict(bremse=0.25, verzug=0.25), None),
    'Odometrie 10 % falsch': (dict(drift=(0.10, -0.10)), None),
    'Person steht 10 s hinter ihm': (dict(beim_greifen=steht_hinten(12)), None),
    'Scan fehlt beim Zurück 8 s': (dict(mute={'scan': ((18.0, 32.0),)}), None),
    'Stuhl steht davor': (dict(dazu=STUHL), ''),
    'Küchenzeile 0,92 m, leer': (dict(tisch=zeile(0.92), hoehe=0.92), None),
    'Küchenzeile 0,92 m, 1,3 m davor, 15 Grad schief': (dict(tisch=zeile(0.92, 0.5), hoehe=0.92, abstand=1.3, schief=15), None),
    'Küchenzeile, Kühlschrank gleich daneben': (dict(tisch=zeile(0.92, links=-0.75) + [((0.0, -1.36, 0.0), (0.61, -0.76, 1.8))], hoehe=0.92), None),
    'Kommode 0,85 m, 80 cm breit': (dict(tisch=zeile(0.85, links=-0.4, rechts=0.4)[:4], hoehe=0.85), None),
    'offene Schublade in der Küchenzeile': (dict(tisch=zeile(0.92) + [((-0.30, -0.3, 0.70), (0.04, 0.3, 0.84))], hoehe=0.92), ''),
    'Anrichte 0,96 m': (dict(tisch=zeile(0.96), hoehe=0.96, ding=None), ''),
    'Gegenstand 45 cm hinter der Kante': (dict(ding=(0.45, 0.0)), 'the arm reaches'),
    'Wand statt Tisch': (dict(tisch=[((0, -1.5, 0), (0.1, 1.5, 2.4))], ding=None), 'no table top'),
    'runder Tisch, 1,2 m': (dict(rund=0.6, ding=(0.15, 0.0)), None),
    'runder Tisch, 0,6 m': (dict(rund=0.3, ding=(0.15, 0.0)), None),
    'runder Tisch, Gegenstand 60 Grad seitlich': (dict(rund=0.5, ding=(0.5 - 0.42 * 0.5, 0.42 * 0.866)), None),
    'runder Tisch, Gegenstand in der Mitte': (dict(rund=0.6, ding=(0.6, 0.0)), 'the arm reaches'),
    'runder Tisch, Person tritt für 6 s dazwischen': (dict(rund=0.5, ding=(0.15, 0.0), dann={3.0: tritt_hin(6)}), None),
    'runder Tisch, Stuhl steht davor': (dict(rund=0.5, ding=(0.15, 0.0), dazu=stuhl_am(0.5, 15, 0.15)), ''),
    'ovaler Tisch, 1,8 x 1,0 m': (dict(tisch=ovaler_tisch(), ding=(0.15, 0.0)), None),
    'Arm schon beim ersten Halt in „Bereit“': (dict(beim_halt=BEREIT), 'something is in the way'),        # die Hand käme der Dose zu nah
    'Arm schon beim ersten Halt in „Kamera vorn“': (dict(beim_halt=KAMERA_VORN), None),
    'Rechner stockt: Wolken fehlen 3 s': (dict(mute={'clouds': ((6.0, 9.0),)}), None),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('was', choices=['streuung', 'hoch', 'fach', 'tuer', 'rund', 'stuehle', 'herum', 'noch', 'abstellen', 'faelle', 'alles'])
    parser.add_argument('urdf')
    parser.add_argument('--fahrten', type=int, default=40)
    parser.add_argument('--ab', type=int, default=0, help='erste Zufallszahl')
    parser.add_argument('--rauschen', type=float, default=0.01)
    parser.add_argument('--nur', help='nur Fälle, deren Name das enthält')
    parser.add_argument('--json')
    args = parser.parse_args()
    auftraege, start = [], time.time()
    if args.was in ('streuung', 'alles'):
        auftraege += [('streuung', s, zufall(s)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('hoch', 'alles'):
        auftraege += [('hohe Fläche', s, hohe_flaeche(s)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('fach', 'alles'):
        auftraege += [('Regalfach', s, im_fach(s)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('tuer', 'alles'):
        auftraege += [('Schrank mit offener Tür', s, mit_tuer(s)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('rund', 'alles'):
        auftraege += [('runder Tisch', s, am_runden(s)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('stuehle', 'alles'):
        auftraege += [('runder Tisch mit Stühlen', s, am_runden(s, stuehle=2 + s % 3)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('herum', 'alles'):
        auftraege += [('um den runden Tisch herum', s, am_runden(1000 + s, 100, 0.70)) for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('noch', 'alles'):
        auftraege += [('runder Tisch, noch einmal', s, am_runden(s, stuehle=s % 3) | dict(noch=True, haengt=True))
                      for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('abstellen', 'alles'):
        auftraege += [(('Tisch', 'hohe Fläche', 'runder Tisch', 'Regalfach', 'Schrank mit offener Tür')[s % 5] + ', abstellen', s, abstellen(s))
                      for s in range(args.ab, args.ab + args.fahrten)]
    if args.was in ('faelle', 'alles'):
        auftraege += [(n, s) for n in FAELLE if not args.nur or args.nur in n for s in range(args.ab, args.ab + (1 if args.nur else 2))]
    ergebnisse = []
    with Pool(os.cpu_count(), T.vorbereiten, (args.urdf, 4.36, True, args.rauschen)) as pool:
        for e in pool.imap(_eine, auftraege, chunksize=1):
            ergebnisse.append(e)
            print(('ok   ' if e['gut'] else 'NICHT'), f"{e['name'][:38]:38s} {e['seed']:3d} {e['hin']:20s} {100 * e['abstand']:5.1f} cm {100 * e['neben']:+5.1f} cm "
                  f"{e['schief']:+5.1f}° Versuche {e['versuche']} enge {100 * min(e['engste'].values()):5.1f} cm {e['dauer']:5.1f} s {e.get('dauer_weg', 0):5.1f} s "
                  f"gedreht {e.get('gedreht', '-')} {'Tür {} gemeldet {}'.format(e['tuer'], e['tuer_gemeldet']) if 'tuer' in e else ''}"
                  f"{'{:.0f} cm breit, {:.0f} cm tief, {}° herum{} '.format(200 * e['rund'], 100 * e['tiefe'], e['herum'], '' if e['reicht'] else ', zu tief') if e['rund'] else ''}"
                  f"{'Mitte {}° außen {}'.format(e['mitte'], 'zuerst {}° '.format(e['zuerst']) if 'zuerst' in e else '') if e['rund'] else ''}"
                  f"{'{} Kanten {} '.format(e['kanten'], woran(e)) if 'kanten' in e else ''}| {e['warum']} {'PERSON ' + e['grund'] if e['person'] else ''}", flush=True)
    print(f"{sum(e['gut'] for e in ergebnisse)} von {len(ergebnisse)} wie gewünscht, {time.time() - start:.0f} s")
    if args.json:
        Path(args.json).write_text(json.dumps(ergebnisse, indent=0, ensure_ascii=False, default=float), encoding='utf-8')


def _eine(auftrag):
    name, seed, *anders = auftrag
    anders, soll = (anders[0], None) if anders else FAELLE[name]
    e = aufgabe((name, seed, anders))
    e['gut'] = bool(gelungen(e)) if soll is None else (e['hin'] == AB and soll in e['warum'] and min(e['engste'].values()) > 0 and not e['person'])
    return e


if __name__ == '__main__':
    main()
