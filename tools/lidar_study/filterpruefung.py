"""Prüft Hindernisfilter und Tischkante (src/homemy_l2) gegen die echten Oberflächen: Körper aus dem CAD, beide
Arme aus ihren Netzen, Haushaltsszenen.

Aufruf: python filterpruefung.py arme|faelle|kante|umriss <arm.urdf>
arm.urdf: xacro .../roboterarm_description/urdf/roboterarm.urdf.xacro > arm.urdf
"""
import os
import sys
from collections import deque
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import yaml
import abtastung as ab
import strahlen, welt
from faelle import FAELLE

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'src' / 'homemy_l2'))
from homemy_l2 import protocol as p
from homemy_l2.drive import Monitor
from homemy_l2.edge import MOST, find_edge
from homemy_l2.obstacles import ObstacleFilter, beyond_the_outline
from homemy_l2.robot_model import ArmModel, RobotModel, load_body
from homemy_l2.scene import Pose
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Limits, Stream

LAGE = Pose.mounted()
GRENZEN = np.degrees([(-2.094, 0.174), (0, 1.832), (-0.523, 2.617), (-2.059, 2.059), (-0.174, 3.49), (-2.076, 1.745)])
STELLUNGEN = dict(ruhe=(0, 0, 0, 0, 0, 0), tragen=(0, 0, 0, 90, 90, 0), bereit=(0, 35, 0, 90, 90, -20),
                  tragen_am_tisch=(-55, 88, 134, 107, 161, 41), unterwegs=(0, 0, 5, 25, 90, 65), unterwegs_40_grad=(0, 0, 5, 35, 90, 15))


class Netze:
    def __init__(self, roboter, umgebung):
        self.s = strahlen.Zwei(roboter, umgebung)
        self.roboter = len(roboter.names)

    def cast(self, o, d):
        return self.s.cast(o, d)[0]


def wolke(l2, dauer=0.115):
    daten = [d for _, g in l2.advance(l2.now + dauer) for k, d in p.unpack(g)[0] if k == p.POINTS]
    return l2.pose.to_base(np.vstack([p.points(d, Limits().apart)[0] for d in daten]))


def roboter(q, hub=0.0):
    return strahlen.Szene([('koerper', welt.body()[0]), ('rechts', welt.arm_mesh(q, 'rechts', hub)),
                           ('links', welt.arm_mesh(q, 'links', hub))])


def winkel(modell, q):
    return {a: dict(zip(modell.arm.names, np.radians(q))) for a in modell.body.arms}


def boden():
    return [t[:2] for t in ab.szene('kabel', 9.0)[1:]]      # nur der Boden


def still(auftrag):
    """5 s in einem leeren Raum, mit dem Gedächtnis des Filters wie im Betrieb: (übrige Zellen, Wolken mit Halt, Punkte auf den Armen)"""
    q, hub, kanten, faehrt_so = auftrag
    l2, strom, f, waechter = SimulatedL2(Netze(roboter(q, hub), boden()), LAGE, seed=1, edges=kanten), Stream(), ObstacleFilter(_modell), Monitor()
    uebrig, halte, eigen = 0, 0, 0
    for t, g in l2.advance(5.0):
        for c in strom.feed(g, 1e9 + t)[0]:
            e = f.process(l2.pose.to_base(c.points), winkel(_modell, q), hub, (), t, (0.0, 0.0, 0.0), hands=faehrt_so)
            uebrig, eigen = max(uebrig, len(e.near)), eigen + e.counts['arms']
            halte += any(waechter.stops(v, w, e.near) for v, w in ((0.12, 0.0), (0.0, 0.4)))
    return uebrig, halte, eigen


def arme(modell):
    """Was übrig bleibt, ist ein Punkt des Roboters, den der Filter nicht erkannt hat, oder einer in der Luft neben einer Kante der Arme."""
    rng = np.random.default_rng(5)
    proben = [(n, q, h) for n, q in STELLUNGEN.items() for h in ((0, 0.05) if n == 'ruhe' else (0, 0.25))]
    proben += [(f'zufall {i}', tuple(rng.uniform(GRENZEN[:, 0], GRENZEN[:, 1])), rng.uniform(0, .25)) for i in range(60)]
    for kanten, was in ((0.0, 'saubere Kanten'), (0.5, 'neben jeder Kante jeder zweite Strahl in der Luft')):
        with Pool(os.cpu_count(), _merken, (modell,)) as pool:
            alle = pool.map(still, [(q, h, kanten, n.startswith('unterwegs')) for n, q, h in proben], chunksize=1)
        print(f'{was}: {len(alle)} Stellungen, {sum(e for *_, e in alle)} Punkte auf den Armen, in {sum(u > 0 for u, *_ in alle)} bleibt etwas übrig, '
              f'in {sum(h > 0 for _, h, _ in alle)} hielte es den Roboter an')
        for (name, q, hub), (uebrig, halte, _) in zip(proben, alle):
            if uebrig and (halte or not name.startswith('zufall')):
                print(f'  {name:18s} Hub {hub:.2f}: bis zu {uebrig} Zellen, Halt in {halte} von 43 Wolken  Winkel {np.round(q).astype(int).tolist()}')


def _merken(modell):
    global _modell
    _modell = modell


def faelle(modell):
    """Kleinste Zahl Hindernispunkte an der gefährlichen Kante, je Abstand 4 Wolken."""
    q = STELLUNGEN['tragen']
    rob = roboter(q)
    for fall in FAELLE[:-1]:
        zeile = []
        for abstand in (0.02, .05, .1, .2, .4, .8, 1.2, 1.6, 2.0):
            l2, f = SimulatedL2(Netze(rob, [(n, m) for n, m, _ in ab.szene(fall, abstand)]), LAGE, seed=2), ObstacleFilter(modell)
            n = []
            for _ in range(4):
                h = f.process(wolke(l2), winkel(modell, q), 0).obstacles
                n.append(int(((np.abs(h[:, 0] - 0.2 - abstand) < 0.08) & (np.abs(h[:, 1]) < 0.5)).sum()))
            zeile.append(min(n))
        print(f'  {fall:14s}', ' '.join(f'{v:4d}' for v in zeile), '  (0,02 0,05 0,1 0,2 0,4 0,8 1,2 1,6 2,0 m vor dem Sockel)')


def kante(modell, stellung='ruhe'):
    """Ganze Kette vom Paket bis zur Kante: am Standplatz sechs Wolken je Messung, von weiter weg zwei, wie beim Fahren."""
    q = STELLUNGEN[stellung]
    rob = roboter(q)
    for hoehe in (0.60, 0.75, 0.92):
        for e in (.26, .28, .35, .43, .5, .75, 1.0, 1.5):
            fehler, versuche = [], 0
            for yaw in ((0,) if e < .45 else (0, 10, -20)):
                teile = [(n, m) for n, m, _ in ab.szene('tisch', e - .2, yaw_deg=yaw)]
                for _, m in teile[:-1]:
                    m.apply_translation((0, 0, hoehe - .75))
                l2, strom, f = SimulatedL2(Netze(rob, teile), LAGE, seed=int(e * 100) + yaw), Stream(), ObstacleFilter(modell)
                zuletzt = deque(maxlen=MOST if e < .45 else 2)
                for t, g in l2.advance(3.0 if e < .45 else 1.6):
                    for c in strom.feed(g, 1e9 + t)[0]:
                        zuletzt.append(f.process(l2.pose.to_base(c.points), winkel(modell, q), 0).surroundings)
                        if len(zuletzt) == zuletzt.maxlen:
                            k, _ = find_edge(np.vstack(zuletzt), clouds=len(zuletzt))
                            versuche += 1
                            if k:
                                fehler.append((1e3 * (k.distance - e), np.degrees(k.angle) - yaw, 1e3 * (k.height - hoehe)))
            groesster = np.abs(fehler).max(axis=0).round(1).tolist() if fehler else '-'
            print(f'  Tisch {hoehe:.2f} m, Kante {e:.2f} m: gefunden {len(fehler)}/{versuche}, größter Fehler mm, Grad, mm: {groesster}')


def umriss(modell):
    """Bleibt der Arm in jeder Haltung, die die Bewegungsfreigabe gelten lässt, auch für den L2 in ihrem Umriss? Sonst bewacht er an einer
    engen Tür Pfosten und Türblatt selbst und hält davor an."""
    haltungen = yaml.safe_load((REPO / 'src' / 'homemy_description' / 'config' / 'geometry.yaml').read_text())['arm_poses']
    for name, grenzen in haltungen.items():
        tief, hoch = (np.array(grenzen[ende], float) for ende in ('lowest', 'highest'))
        alle = [np.array(q) for q in (*product(*zip(tief, hoch)), *np.random.default_rng(0).uniform(tief, hoch, (2000, 6)))]
        if name == 'carrying':                  # J4 und J6 gehören zusammen, siehe geometry.yaml, auf 2 Grad genau
            alle = [q for q in alle if abs(q[3] - 25 - (90 - q[3] - q[5]) / 4) <= 2]
        aus = 0
        for q in alle:
            w = winkel(modell, q)
            traegt = {arm: modell.up_in_the_gripper(w[arm]) for arm in w} if name == 'carrying' else {}
            aus += beyond_the_outline(modell.moving(w, 0.0, traegt), hands=name == 'carrying')
        print(f'  {name:9s} {len(alle)} Haltungen im Bereich der Bewegungsfreigabe, {aus} davon ragen für den L2 über ihren Umriss hinaus')


if __name__ == '__main__':
    m = RobotModel(load_body(REPO / 'hardware' / 'arm-body-model' / 'homemy.yaml'), ArmModel(Path(sys.argv[2]).read_text()))
    dict(arme=arme, faelle=faelle, kante=kante, umriss=umriss)[sys.argv[1]](m)
