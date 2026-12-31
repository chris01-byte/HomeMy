"""Virtuelle Testfahrten: Der Roboter fährt auf Hindernisse zu, der Schutz durch den L2 muss ihn anhalten.

Treiber, Filter, Haltezonen und Haltespeicher sind der echte Code aus src/homemy_l2, Sensor und Antrieb sind
nachgebildet (homemy_l2/drive.py). Kein ROS, keine Hardware.

Aufruf: python testfahrten.py hindernisse|bremse|drehen|schwenken|zurueck|kriechen|stoerungen|tueren|alles <arm.urdf> [--fahrten 3] [--ohne-regler]
        python testfahrten.py zufall <arm.urdf> [--fahrten 320] [--ab 0] [--haltung 'Flasche unterwegs'], nach jeder Änderung am Schutz
        python testfahrten.py volle_haende <arm.urdf> [--fahrten 4], durch Türen von 68 und 81 cm
        python testfahrten.py kanten <arm.urdf> [--fahrten 48] [--ab 0], dicht an etwas in Armhöhe vorbei und dann drehen
        python testfahrten.py schwelle <arm.urdf> [--fahrten 48] [--ab 0], daran vorbei, von einer Schwelle verdreht, dann zurück
        python testfahrten.py vorbei <arm.urdf> [--fahrten 3] [--rauschen 0.01], wie nah darf ein Arm an etwas vorbei?
        python testfahrten.py nebenan <arm.urdf> [--fahrten 1] [--rauschen 0.01], wie weit dreht er sich neben etwas, und bis auf wie viele cm?
"""
import argparse
import json
import math
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'src' / 'homemy_l2'))
from homemy_l2.drive import Drivetrain, VirtualRobot, _rolled, bottle, start_gap, surface  # noqa: E402
from homemy_l2.robot_model import ArmModel, RobotModel, load_body  # noqa: E402
from homemy_l2.scene import Boxes, narrow_door, room, table  # noqa: E402
from homemy_l2.sim import Faults  # noqa: E402
from homemy_l2.zones import FRONT, SPEEDS  # noqa: E402

# Vorderkante jeweils bei x = 0, Fahrt in +x
HINDERNISSE = {
    'Wand': [((0, -1.5, 0), (0.1, 1.5, 2.5))],
    'Tisch 0,75 m': table(0.0),
    'Küchenzeile 0,92 m': [((0, -1, 0.88), (0.6, 1, 0.92)), ((0.05, -1, 0.1), (0.6, 1, 0.88))],
    'Stuhl': [((0, -0.2, 0.43), (0.42, 0.2, 0.46)), ((0.40, -0.2, 0.46), (0.43, 0.2, 0.9))]
             + [((x, y, 0), (x + 0.03, y + 0.03, 0.43)) for x in (0.0, 0.39) for y in (-0.2, 0.17)],
    'Regalbrett 1,00 m': [((0, -0.4, 0.98), (0.3, 0.4, 1.0))],
    'schmales Brett vor dem L2': [((0, -0.05, 0.94), (0.3, 0.05, 0.96))],
    'Hängeschrank ab 1,20 m': [((0, -0.4, 1.2), (0.35, 0.4, 1.9))],
    'offene Schublade': [((0, -0.25, 0.62), (0.4, 0.25, 0.76))],
    'Schuh': [((0, -0.05, 0), (0.28, 0.05, 0.1))],
    'Würfel 5 cm': [((0, -0.025, 0), (0.05, 0.025, 0.05))],
    'Stuhlbein mittig': [((0, -0.0125, 0), (0.025, 0.0125, 0.45))],
    'Stuhlbein am Rand': [((0, -0.30, 0), (0.025, -0.275, 0.45))],
    'Podest 4 cm': [((0, -1, 0), (1.0, 1, 0.04))],
}
HALTUNGEN = {'ohne Last': ((0, 0, 0, 0, 0, 0), ()), 'Flasche rechts': ((0, 0, 0, 90, 90, 0), ('rechts',))}
UNTERWEGS = {'Flasche unterwegs': ((0, 0, 5, 25, 90, 65), ('rechts',))}         # so trägt er von Raum zu Raum: Der Arm hängt, nur die Hand
                                                                                # steht vorn (docs/decisions/2026-12-29-carrying-pose.md)
UEBER_SOCKEL = 0.20         # m, so weit ragt die Flasche vor die Sockelvorderkante
NACHHAKEN = 12.0            # s, so lange kommt der Fahrbefehl in Fahrt 0 nach dem Halt weiter: 2,5 s Gedächtnis, dann gibt er sich nach 5 s freiem Weg frei
_rauschen = 0.01             # m
_regler = True               # ohne ihn wird nur der harte Halt dahinter geprüft
_modell, _kopf = None, 4.36        # Kopfdrehungen je Sekunde: aufgezeichnet 4,36, laut Unitree 5,55


def vorbereiten(urdf, kopf=4.36, regler=True, rauschen=0.01):
    global _modell, _kopf, _regler, _rauschen
    _kopf, _regler, _rauschen = kopf, regler, rauschen
    _modell = RobotModel(load_body(REPO / 'hardware' / 'arm-body-model' / 'homemy.yaml'), ArmModel(Path(urdf).read_text()))


def roboter(kaesten, haltung, x, seed, **mehr):
    winkel, haelt = (HALTUNGEN | UNTERWEGS)[haltung]
    angles = {arm: dict(zip(_modell.arm.names, np.radians(winkel))) for arm in _modell.body.arms}
    return VirtualRobot(_modell, kaesten, Boxes(kaesten), angles, x=x, holding=haelt, seed=seed, head_hz=_kopf, noise=_rauschen, governor=_regler,
                        hands=haltung in UNTERWEGS, **mehr)


def geradeaus(auftrag):
    """auftrag: (Hindernis, Haltung, m/s, Fahrt, Bremse m/s^2, Verzögerung s)"""
    name, haltung, tempo, seed, bremse, verzug = auftrag
    anlauf = start_gap(tempo) + (UEBER_SOCKEL if haltung != 'ohne Last' else 0) + np.random.default_rng(seed).uniform(0, 0.06)
    r = roboter(HINDERNISSE[name], haltung, -FRONT - anlauf, seed, drivetrain=Drivetrain(delay=verzug, braking=bremse))
    e = r.drive(tempo, insist=NACHHAKEN if seed == 0 else 0)
    return dict(hindernis=name, haltung=haltung, tempo=tempo, fahrt=seed, bremse=bremse, verzug=verzug, haelt=e.stopped,
                grund=e.reason, person=e.person, abstand=round(e.gap, 4), sockel=round(e.ahead, 4), schnellste=round(e.fastest, 3))


def neben(was, abstand, seite):
    """Hindernis neben dem Roboter, abstand m von der Mitte; seite: 1 links, -1 rechts"""
    if was == 'Pfosten':            # 10 Grad hinter der Schulterlinie, dort verdeckt ihn der Turm
        x, y = -abstand * math.sin(math.radians(10)), seite * abstand * math.cos(math.radians(10))
        return [((x - 0.0125, y - 0.0125, 0), (x + 0.0125, y + 0.0125, 1.1))]
    unten, oben = dict(Tischkante=(0.72, 0.75), Regalbrett=(0.88, 0.90))[was]
    y = sorted((seite * abstand, seite * (abstand + 0.5)))
    return [((-0.6, y[0], unten), (0.6, y[1], oben))]


def drehen(auftrag):
    """Der Roboter dreht sich auf der Stelle zu dem Hindernis neben ihm."""
    was, haltung, tempo, abstand, seite, seed = auftrag
    r = roboter(neben(was, abstand, seite), haltung, 0.0, seed)
    e = r.drive(0.0, seite * tempo, limit=1.4 / tempo + 1.0, insist=NACHHAKEN if seed == 0 else 0)
    return dict(hindernis=was, haltung=haltung, tempo=tempo, neben=abstand, seite=seite, fahrt=seed, haelt=e.stopped,
                grund=e.reason, person=e.person, abstand=round(e.gap, 4), gedreht=round(math.degrees(e.turned)))


def losfahren(kaesten, haltung, x, seed, **mehr):
    r = roboter(kaesten, haltung, x, seed, **mehr)
    r.wait(0.9)
    r.latch.release(r.now)
    return r


def schwenken(auftrag):
    """Der Roboter dreht um die Radachse, das Heck schwenkt dabei weit aus, meist zur Gegenseite.

    Er fährt erst 0,8 m an der Wand oder dem Pfosten entlang und dreht sich dann davon weg, oder er
    dreht sich vor einer Wand um. abstand: m von der Robotermitte.
    """
    was, haltung, tempo, abstand, seite, seed = auftrag
    if was == 'Wand davor':
        r = losfahren([((abstand, -2, 0), (abstand + 0.1, 2, 2.5))], haltung, 0.0, seed)
    else:
        y = sorted((-seite * abstand, -seite * (abstand + (0.025 if was == 'Pfosten am Heck' else 0.1))))
        x = (-0.15, -0.125) if was == 'Pfosten am Heck' else (-3, 3)
        r = losfahren([((x[0], y[0], 0), (x[1], y[1], 1.1))], haltung, -0.8, seed)
        while r.x < 0 and r.now < 12:
            r.step(0.15, 0.0)
    kam, ziel = r.x >= -0.01 or was == 'Wand davor', math.pi if was == 'Wand davor' else math.pi / 2
    enge, bewegt, warten = r.gap(coarse=True), r.now, NACHHAKEN if seed == 0 else 1.5
    while kam and r.now - bewegt < warten and seite * r.yaw < ziel and enge > 0 and r.now < 60:
        for _ in range(10):
            r.step(0.0, seite * tempo)
        bewegt = r.now if abs(r.drivetrain.turning) > 0.01 else bewegt
        enge = min(enge, r.gap(coarse=True))
    return dict(hindernis=was, haltung=haltung, tempo=tempo, neben=abstand, seite=seite, fahrt=seed, kam=kam,
                haelt=seite * r.yaw < ziel, grund=r.latch.reason, person=r.latch.needs_person, abstand=round(enge, 4),
                gedreht=round(math.degrees(seite * r.yaw)))


def hinter(winkel, abstand, dicke):
    """Etwas Senkrechtes, vom Scanner aus gesehen; winkel in Grad, 0 vorn, links positiv. abstand: m vom Scanner"""
    x, y = 0.16 + abstand * math.cos(math.radians(winkel)), abstand * math.sin(math.radians(winkel))
    return [((x - dicke / 2, y - dicke / 2, 0), (x + dicke / 2, y + dicke / 2, 1.0))]


# Was hinter oder neben dem Roboter auftaucht, während er steht, und was er danach tun soll: (m/s, rad/s)
HINTEN = {
    'nichts': ([], (-0.1, 0.0)),
    'Beine 15 cm hinter ihm': (hinter(175, 0.565, 0.10), (-0.1, 0.0)),
    'Beine 30 cm hinter ihm': (hinter(175, 0.715, 0.10), (-0.1, 0.0)),
    'Stuhlbein 15 cm hinter ihm': (hinter(180, 0.52, 0.03), (-0.1, 0.0)),
    'Stuhlbein im toten Winkel hinten': (hinter(158.6, 0.55, 0.03), (-0.1, 0.0)),
    'Beine im toten Winkel hinten': (hinter(158.6, 0.58, 0.10), (-0.1, 0.0)),
    'Schuhkarton hinter ihm': ([((-0.55, -0.15, 0), (-0.35, 0.15, 0.12))], (-0.1, 0.0)),
    'Beine neben dem Heck': (hinter(-145, 0.50, 0.10), (0.0, 0.3)),
    'Stuhlbein im toten Winkel neben dem Heck': (hinter(-132.4, 0.44, 0.03), (0.0, 0.3)),
    'Beine im toten Winkel neben dem Heck': (hinter(-132.4, 0.47, 0.10), (0.0, 0.3)),
}


def zurueck(auftrag):
    """Er fährt 0,8 m vor, steht dann 90 s, etwas taucht auf, und er soll zurück oder sich wegdrehen. Danach ist es weg."""
    was, haltung, seed = auftrag
    da, (v, w) = HINTEN[was]
    r = losfahren([], haltung, -0.8, seed)
    while r.x < 0 and r.now < 12:
        r.step(0.15, 0.0)
    r.wait(1.5)
    halt = r.x, r.y, r.yaw                                  # das Hindernis steht fest im Raum, gemessen an diesem Halt
    da = [((lo[0] + r.x, *lo[1:]), (hi[0] + r.x, *hi[1:])) for lo, hi in da]
    r.place(da, Boxes(da))
    r.wait(1.0)
    r.latch.way_at -= 90                                    # so lange stand er, ohne dass die Simulation wartet
    enge, start = r.gap(coarse=True) if da else 1.0, r.now
    while r.now - start < 8:
        for _ in range(10):
            r.step(v, w)
        enge = min(enge, r.gap(coarse=True)) if da else enge
    weit = r.x - halt[0] if v else math.degrees(r.yaw)
    r.place([], Boxes([]))
    start, weiter = r.now, None
    while r.now - start < 10 and weiter is None:
        for _ in range(10):
            r.step(v, w)
        if abs(r.drivetrain.linear) + abs(r.drivetrain.turning) > 0.03:
            weiter = r.now - start
    return dict(hindernis=was, haltung=haltung, fahrt=seed, abstand=round(enge, 4), weit=round(weit, 3), weiter=weiter,
                person=r.latch.needs_person, grund=r.latch.reason, ende=round(r.x, 3))


STOERUNGEN = {
    'Person bleibt 3 s im Weg stehen': {},
    'Netzwerkkabel 2 s ab': dict(faults=Faults(unplugged=((3.0, 5.0),))),
    'L2 sendet 10 s keine Punkte': dict(faults=Faults(no_points=((3.0, 13.0),))),
    'L2 startet neu, 40 s': dict(faults=Faults(unplugged=((3.0, 43.0),))),
    'Hindernismeldung fehlt 2 s': dict(mute={'clouds': ((3.0, 5.0),)}),
    'Armstellung fehlt 2 s': dict(mute={'arms': ((3.0, 5.0),)}),
    'Kollisionswächter stumm 2 s': dict(mute={'monitor': ((3.0, 5.0),)}),
    'Wackelkontakt, 5 Mal kurz': dict(faults=Faults(unplugged=tuple((3.0 + 4 * i, 3.8 + 4 * i) for i in range(5)))),
}
PERSON = [((0.0, -0.2, 0), (0.3, 0.2, 1.7))]


def stoerung(auftrag):
    """Der Fahrbefehl geht einfach weiter. Wie lange nach dem Ende der Störung fährt der Roboter wieder?"""
    name, haltung, seed = auftrag
    mehr = STOERUNGEN[name]
    fenster = [w for f in (mehr.get('faults'),) if f for w in f.unplugged + f.no_points] + [
        w for f in mehr.get('mute', {}).values() for w in f] or [(3.0, 6.0)]
    ende = fenster[-1][1]
    r = losfahren([], haltung, -1.5, seed, **mehr)
    abstand, war, wieder = 1.0, None, None
    while r.now < ende + 60 and wieder is None:
        if not mehr and war is None and r.now >= 3.0:       # die Person tritt 0,7 m vor den Sockel oder die Flasche
            vorn = r.x + FRONT + (UEBER_SOCKEL if haltung != 'ohne Last' else 0) + 0.7
            war = [((lo[0] + vorn, *lo[1:]), (hi[0] + vorn, *hi[1:])) for lo, hi in PERSON]
            r.place(war, Boxes(war))
        if war and r.now >= ende:
            r.place([], Boxes([]))
        for _ in range(10):
            r.step(0.3, 0.0)
        abstand = min(abstand, r.gap(coarse=True))
        if r.now > ende and r.drivetrain.linear > 0.05:
            wieder = r.now - ende
    return dict(stoerung=name, haltung=haltung, fahrt=seed, wieder=wieder and round(wieder, 1), person=r.latch.needs_person,
                abstand=round(abstand, 3))


def tuer(auftrag):
    breite, versatz, haltung, seed = auftrag
    h, a = breite / 2, versatz
    kaesten = [((0, a + h, 0), (0.12, a + h + 1.5, 2.0)), ((0, a - h - 1.5, 0), (0.12, a - h, 2.0)), ((0, -1.5, 2.0), (0.12, 1.5, 2.4))]
    r = losfahren(kaesten, haltung, -1.3, seed)
    start, abstand = r.now, 1.0
    while r.now - start < 30 and r.x < 0.7:
        for _ in range(10):
            r.step(0.3, 0.0)
        abstand = min(abstand, r.gap(coarse=True))
    return dict(breite=breite, versatz=versatz, haltung=haltung, fahrt=seed, durch=r.x >= 0.7, dauer=round(r.now - start, 1),
                abstand=round(abstand, 3), person=r.latch.needs_person)


GEGENSTAENDE = {'Flasche': bottle(0.040, 0.300), 'Tasse': bottle(0.042, 0.095), 'Dose': bottle(0.033, 0.115)}


TUEREN = {0.68: (-9.0, 9.0), 0.81: None}     # breit in m: von wo bis wo die Türregel sagt, dass er auf der gemessenen Linie einer engen Tür ist


def in_der_tuer(breite, haende, was, x, seed, dazu=()):
    """Mitten in einer Tür, das Blatt links offen. dazu: was an diesem Blatt vorragt."""
    kaesten = narrow_door(ahead=0.0, width=breite, handle=False) + list(dazu)
    angles = {arm: dict(zip(_modell.arm.names, np.radians(UNTERWEGS['Flasche unterwegs'][0] if arm in haende else (0,) * 6))) for arm in _modell.body.arms}
    r = VirtualRobot(_modell, kaesten, Boxes(kaesten), angles, x=x, holding=haende, held=GEGENSTAENDE.get(was), seed=seed, head_hz=_kopf,
                     noise=_rauschen, governor=_regler, door=TUEREN[breite], hands=bool(haende))
    r.wait(0.9)
    r.latch.release(r.now)
    return r


def volle_haende(auftrag):
    """Mit etwas in der Hand durch die Tür. Strahlen, die Hand oder Gegenstand streifen, enden zwischen ihr und dem Türblatt in der Luft, und
    solche Punkte hielten den Roboter dort minutenlang fest (29.12.2026)."""
    breite, haende, was, seed = auftrag
    r = in_der_tuer(breite, haende, was, -0.7, seed)
    start, halte, zu, abstand = r.now, 0, False, 1.0
    while r.now - start < 70 and r.x < 1.05:
        for _ in range(10):
            r.step(0.05, 0.04 * math.cos(r.now - start) if seed % 2 else 0.0)        # er pendelt um 2 Grad
        halte, zu, abstand = halte + (r.latch.closed and not zu), r.latch.closed, min(abstand, r.gap(coarse=True))
    return dict(breite=breite, haende='+'.join(haende) or 'leer', was=was, fahrt=seed, durch=r.x >= 1.05, dauer=round(r.now - start, 1), halte=halte,
                abstand=round(abstand, 3))


def ragt_vor(auftrag):
    """Am Türblatt ragt neben der vollen Hand etwas vor, zufällig hoch, dick, lang und weit im Weg. Der Roboter fährt stur darauf zu."""
    breite, seed = auftrag
    z = np.random.default_rng(seed).uniform
    was, hoch, dick, lang, weit, x = list(GEGENSTAENDE)[seed % 3], z(0.45, 1.05), z(0.02, 0.06), z(0.02, 0.13), z(0.003, 0.04), 0.55
    teil = (x, 0.31 - weit, hoch - dick / 2), (x + lang, breite / 2 + 0.005, hoch + dick / 2)
    r = in_der_tuer(breite, ('links',), was, -0.15, seed, [teil])
    r.obstacles = r.coarse = surface([teil], 0.005)
    im_weg = min(r.gap((-0.15 + 0.03 * i, 0.0, 0.0)) for i in range(30)) <= 0
    start, abstand = r.now, r.gap()
    while r.now - start < 14 and abstand > 0:
        for _ in range(10):
            r.step(0.05, 0.0)
        abstand = min(abstand, r.gap())
    return dict(breite=breite, fahrt=seed, was=was, hoehe=round(hoch, 2), weit=round(weit, 4), im_weg=im_weg, abstand=round(abstand, 4))


def neben_dem_arm(z):
    """(Name, Kästen) in Armhöhe, vom kleinen LiDAR nicht zu sehen: eine Platte auf dünnen Beinen oder eine Klinke am Türblatt.

    Die Kante liegt bei y = 0, alles andere links davon.
    """
    if z.uniform() < 0.6:
        x, lang, tief, dick, hoch, bein = (z.uniform(*q) for q in ((-0.6, 0.1), (0.3, 1.2), (0.3, 0.6), (0.02, 0.04), (0.35, 1.05), (0.0, 0.15)))
        return f'Platte {hoch:.2f} m', [((x, 0.0, hoch - dick), (x + lang, tief, hoch))] + [
            ((a, b, 0.0), (a + 0.018, b + 0.018, hoch - dick)) for a in (x + 0.01, x + lang - 0.03) for b in (bein, tief - 0.02)]
    x = z.uniform(-0.35, 0.15)
    return 'Klinke', [((x, 0.0, 1.04), (x + 0.13, 0.055, 1.06)), ((x - 0.65, 0.055, 0.0), (x + 0.18, 0.095, 2.0))]


def frei_zum_drehen(r, seite):
    """Grad, die er sich hier wirklich drehen könnte, bis ihm etwas näher als 4 cm kommt, oder näher, als es schon ist."""
    grenze = min(0.04, r.gap() - 0.001)
    return next((grad - 1 for grad in range(1, 76) if r.gap(_rolled((r.x, r.y, r.yaw), 0.0, seite * math.radians(grad))) < grenze), 75)


def kanten(seed):
    """Mit hängenden Armen dicht an einer Kante vorbei, manchmal dort stehen, dann auf der Stelle hin und wieder her drehen.

    In fremden Wohnungen berührte ein Arm dabei dreimal etwas (Gegenprobe der ganzen Software, 29.12.2026): Was er verdeckte, war vergessen.
    """
    z = np.random.default_rng(seed)
    was, kaesten = neben_dem_arm(z)
    luft, schief, tempo, drehen = z.uniform(0.0, 0.07), math.radians(z.uniform(-6, 6)), z.uniform(0.05, 0.12), z.choice([-1, 1]) * z.uniform(0.15, 0.25)
    halt, seite, warten = z.uniform(-0.25, 0.25), int(z.choice([-1, 1])), float(z.choice([0.0, 0.0, 3.0, 8.0]))
    kaesten = [((a[0], a[1] + 0.31 + luft, a[2]), (b[0], b[1] + 0.31 + luft, b[2])) for a, b in kaesten]
    if seite < 0:
        kaesten = [((a[0], -b[1], a[2]), (b[0], -a[1], b[2])) for a, b in kaesten]
    r = roboter(kaesten, 'ohne Last', -1.0, seed)
    r.y, r.yaw = -math.tan(schief), schief
    r.believed = r.x, r.y, r.yaw
    r.track = [(0.0, *r.believed)]
    r.wait(0.9)
    r.latch.release(r.now)
    anfangs, start, gedreht, moeglich, halte = r.gap(), r.now, [], [], []
    abstand = anfangs

    def weiter(v, w):
        nonlocal abstand
        for _ in range(10):
            r.step(v, w)
        a = r.gap(coarse=True)
        abstand = min(abstand, r.gap() if a < 0.03 else a)
        if r.latch.closed and (not halte or halte[-1] != r.latch.reason):
            halte.append(r.latch.reason)
    while r.x < halt and r.now - start < 28 and abstand > 0:
        weiter(tempo, 0.0)
    r.wait(warten)
    for w in (drehen, -drehen):
        start, von = r.now, r.yaw
        moeglich.append(frei_zum_drehen(r, 1 if w > 0 else -1))
        halte.append('gedreht')
        while r.now - start < 9 and abs(r.yaw - von) < 1.3 and abstand > 0:
            weiter(0.0, w)
        gedreht.append(round(math.degrees(r.yaw - von)))
    return dict(fahrt=seed, hindernis=was, gueltig=anfangs > 0, abstand=round(abstand, 4), gedreht=gedreht, moeglich=moeglich, halte=halte, weit=round(r.x, 2),
                person=r.latch.needs_person)


def schwelle(auftrag):
    """An etwas in Armhöhe vorbei, dort verdreht ihn eine Türschwelle, und die Räder merken nichts davon. Dann lenkt ihn die Türregel zurück.

    So streifte ein hängender Arm die Ecke einer Konsole (Wohnung w6_3 der Gegenprobe, 29.12.2026). berichtigt: Der kleine LiDAR sagt dem
    Filter, wo der Roboter wirklich steht (homemy_l2/footing.py); ohne das zählen nur die Räder.
    """
    seed, berichtigt = auftrag
    z = np.random.default_rng(seed)
    was, kaesten = neben_dem_arm(z)
    luft, dreht, weg, lenkt, hier = z.uniform(0.04, 0.10), math.radians(z.uniform(8, 35)), z.uniform(0.3, 1.0), z.choice([0.0, 0.05, 0.1]), z.uniform(-0.3, 0.1)
    kaesten = [((a[0], a[1] + 0.31 + luft, a[2]), (b[0], b[1] + 0.31 + luft, b[2])) for a, b in kaesten]
    seite = int(z.choice([-1, 1]))
    if seite < 0:
        kaesten = [((a[0], -b[1], a[2]), (b[0], -a[1], b[2])) for a, b in kaesten]
    r = VirtualRobot(_modell, kaesten, Boxes(kaesten + room(3.0, 3.0, 3.0, ceiling=True)), {arm: dict.fromkeys(_modell.arm.names, 0.0) for arm in _modell.body.arms},
                     x=-1.0, seed=seed, head_hz=_kopf, noise=_rauschen, governor=_regler, sills=((hier, hier + 0.12, -seite * dreht / 0.12, weg),))
    if not berichtigt:
        r.footing.update = lambda *_: None
    r.wait(0.9)
    r.latch.release(r.now)
    start, vorher = r.now, r.gap()
    while r.x < hier + 0.16 and r.now - start < 30 and vorher > 0:
        for _ in range(10):
            r.step(0.10, 0.0)
        a = r.gap(coarse=True)
        vorher = min(vorher, r.gap() if a < 0.03 else a)
    r.wait(1.0)
    start, x, y, abstand, platz, lage = r.now, r.x, r.y, vorher, 0.0, (r.x, r.y, r.yaw)
    while platz < 0.30 and r.gap(lage) > min(0.03, vorher) - 1e-3:              # so weit käme er auf dieser Kurve mit 3 cm daneben
        platz, lage = platz + 0.01, _rolled(lage, -0.01, -seite * lenkt * 0.2)
    while r.now - start < 9 and abstand > 0:
        r.latch.on_steered_back(r.now)
        for _ in range(10):
            r.step(-0.05, -seite * lenkt)
        a = r.gap(coarse=True)
        abstand = min(abstand, r.gap() if a < 0.03 else a)
    return dict(fahrt=seed, berichtigt=berichtigt, hindernis=was, gueltig=vorher > 0 and r.now - start > 1, verdreht=round(math.degrees(dreht)), abstand=round(abstand, 4),
                platz=round(platz, 2), zurueck=round(math.hypot(r.x - x, r.y - y), 3), hielt=r.latch.behind or r.drivetrain.linear == 0.0)


NEBENAN = {                     # Kästen, deren Kante bei y = 0 liegt, alles andere links davon
    'Wand': [((-2.0, 0.0, 0.0), (2.0, 0.1, 2.2))],
    'Tischplatte': [((-0.5, 0.0, 0.72), (0.7, 0.5, 0.75))] + [((a, b, 0.0), (a + 0.02, b + 0.02, 0.72)) for a in (-0.45, 0.65) for b in (0.12, 0.45)],
    'Klinke': [((0.02, 0.0, 1.04), (0.15, 0.055, 1.06)), ((-0.7, 0.055, 0.0), (0.25, 0.095, 2.0))],
    'Pfosten': [((0.02, 0.0, 0.0), (0.045, 0.025, 1.1))]}
SO_NAH = 2.4, 2.8, 3.0, 3.2, 3.4, 3.6, 3.8, 4.4         # cm neben dem Arm, der außen bei 31,1 cm endet


def vorbei(auftrag):
    """In wie viel der Wolken lässt der Schutz einen hängenden Arm geradeaus weiter? Der Roboter fährt ungebremst daneben und bleibt dort stehen."""
    was, cm, seed = auftrag
    kaesten = [((a[0], a[1] + 0.311 + cm / 100, a[2]), (b[0], b[1] + 0.311 + cm / 100, b[2])) for a, b in NEBENAN[was]]
    r = VirtualRobot(_modell, kaesten, Boxes(kaesten + room(3.0, 3.0, 3.0, ceiling=True)), {arm: dict.fromkeys(_modell.arm.names, 0.0) for arm in _modell.body.arms},
                     x=-0.9, seed=seed, head_hz=_kopf, noise=_rauschen, governor=False)
    r._control, filtern, frei = lambda v, w: r.drivetrain.command(v, w, r.now), r.filter.process, []

    def process(*args, **mehr):
        ergebnis = filtern(*args, **mehr)
        frei.append((r.now, ergebnis.arms_free[0] > 0.25))
        return ergebnis
    r.filter.process = process
    r.wait(0.6)
    halt = np.random.default_rng(seed).uniform(-0.03, 0.03)
    while r.x < halt:
        r.step(0.10, 0.0)
    da = r.now + 0.8
    r.wait(4.0)
    return dict(hindernis=was, cm=cm, fahrt=seed, frei=float(np.mean([f for t, f in frei if t > da])))


DANEBEN = 4.5, 6.0, 8.0, 11.0                            # cm neben dem Umriss mit hängenden Armen, bevor er sich dreht


def nebenan(auftrag):
    """Der Roboter dreht sich auf der Stelle neben etwas, hin, solange er darf, und dann wieder weg. Die Grenze des Besitzers: 4 cm (30.12.2026)."""
    was, haltung, cm, seite, seed = auftrag
    kaesten = [((a[0], a[1] + 0.311 + cm / 100, a[2]), (b[0], b[1] + 0.311 + cm / 100, b[2])) for a, b in NEBENAN[was]]
    if haltung in UNTERWEGS:                            # neben dem Arm, der trägt
        kaesten = [((a[0], -b[1], a[2]), (b[0], -a[1], b[2])) for a, b in kaesten]
    halt = np.random.default_rng(seed).uniform(-0.08, 0.08)
    r = roboter(kaesten, haltung, halt - 0.45, seed)
    r.obstacles, r.coarse = (p[(np.hypot(p[:, 0] - halt, p[:, 1]) < 0.95) & (p[:, 2] < 1.4)] for p in (r.obstacles, r.coarse))      # nur Rechenzeit
    r.wait(0.9)
    r.latch.release(r.now)
    while r.x < halt and r.now < 8:                     # er kommt daran entlang
        r.step(0.12, 0.0)
    r.wait(0.5)
    moeglich, abstand, gedreht, dauer, halte = [], r.gap(), [], [], []
    for w in (0.4 * seite, -0.4 * seite):
        moeglich.append(frei_zum_drehen(r, np.sign(w)))
        start = steht = r.now
        von = zuletzt = r.yaw
        while r.now - start < 15 and r.now - steht < 4 and abs(r.yaw - von) < 1.3 and abstand > 0:
            for _ in range(10):
                r.step(0.0, w)
            a = r.gap(coarse=True)
            abstand = min(abstand, r.gap() if a < 0.05 else a)
            if abs(r.yaw - zuletzt) > 0.01:
                steht, zuletzt = r.now, r.yaw
            if r.latch.closed and r.latch.reason not in halte:
                halte.append(r.latch.reason)
        gedreht.append(round(math.degrees(r.yaw - von) * np.sign(w)))
        dauer.append(round(steht - start, 1))
    return dict(hindernis=was, haltung=haltung, cm=cm, seite=seite, fahrt=seed, moeglich=moeglich, gedreht=gedreht, dauer=dauer,
                abstand=round(abstand, 4), halte=halte, person=r.latch.needs_person)


def etwas(z):
    """(Name, Kasten) von etwas Zufälligem vor dem Roboter oder neben ihm, 0,36 bis 1,1 m von seiner Mitte"""
    name = str(z.choice(['Pfosten', 'Pfosten', 'dicker Pfosten', 'Tischkante', 'Brett', 'Kiste']))
    weit, winkel = z.uniform(0.36, 1.1), math.radians(z.uniform(-125, 125))
    x, y, unten = weit * math.cos(winkel), weit * math.sin(winkel), 0.0
    if name in ('Pfosten', 'dicker Pfosten'):
        tief = breit = 0.0125 if name == 'Pfosten' else z.uniform(0.03, 0.08)
        oben = z.uniform(0.6, 1.8 if name == 'Pfosten' else 2.0)
    elif name == 'Kiste':
        (tief, breit), oben = z.uniform(0.05, 0.2, 2), z.uniform(0.12, 0.6)
    else:
        oben = z.uniform(0.70, 0.78) if name == 'Tischkante' else z.uniform(0.40, 1.30)
        (tief, breit), unten = z.uniform(0.15, 0.5, 2), oben - 0.03
    return name, ((x - tief, y - breit, unten), (x + tief, y + breit, oben))


def zufall(auftrag):
    """Ein bis drei zufällige Hindernisse, zufällige Haltung, zufälliger Fahrbefehl, der nach jedem Halt weitergeht.

    Die anderen Reihen prüfen nur, woran jemand gedacht hat. Am 28.12.2026 war der Rand neben den Armen, in dem der L2 nichts
    glaubt, zu breit und verbarg Pfosten. Diese Reihe findet das in 3 von 320 Fahrten. Der Schutz darf aber auch nicht zu streng sein:
    Derselbe Rand hielt den Roboter danach bei 52 von 159 Drehbefehlen ganz fest, ohne ihn sind es 9.
    """
    seed, haltung = auftrag
    z = np.random.default_rng(seed)
    haltung = (haltung, str(z.choice(['ohne Last', 'Flasche rechts', 'Flasche rechts'])))[haltung is None]
    while True:
        namen, kaesten = zip(*[etwas(z) for _ in range(z.integers(1, 4))])
        r = roboter(list(kaesten), haltung, 0.0, seed)
        if r.gap() > 0.05:
            break
    auf_der_stelle, geradeaus, im_bogen = ((0.0, z.choice([-1, 1]) * z.uniform(0.2, 0.6)), (z.uniform(0.05, 0.3), 0.0),
                                           (z.uniform(0.05, 0.12), z.choice([-1, 1]) * z.uniform(0.1, 0.3)))
    v, w = map(float, (auf_der_stelle, auf_der_stelle, geradeaus, im_bogen)[z.integers(4)])
    e = r.drive(v, w, limit=min(14.0, 2.6 / abs(w)) if w else 6.0, insist=NACHHAKEN)
    return dict(fahrt=seed, haltung=haltung, hindernis=', '.join(namen), tempo=round(v, 3), drehen=round(w, 3), abstand=round(e.gap, 4),
                gedreht=round(math.degrees(e.turned)), weg=round(math.hypot(r.x, r.y), 3), grund=e.reason, person=e.person)


def zeile(gruppe):
    """Kleinster Abstand in cm; ! unter 2 cm, X Berührung, - kein Halt, S gar nicht erst losgefahren, P braucht eine Person"""
    a = min(g['abstand'] for g in gruppe)
    if all(g['haelt'] and g.get('gedreht') == 0 for g in gruppe):
        return 'S'
    marke = ' X' if a <= 0 else ' !' if a < 0.02 else ' -' if not all(g['haelt'] for g in gruppe) else ''
    return f"{100 * a:.1f}{marke}" + (' P' if any(g['person'] for g in gruppe) else '')


def tabelle(titel, ergebnisse, reihen, spalten):
    print(f'\n{titel}\n')
    werte = list(dict.fromkeys(spalten(e) for e in ergebnisse))
    print('| | ' + ' | '.join(str(w) for w in werte) + ' |\n|' + ' --- |' * (len(werte) + 1))
    for reihe in dict.fromkeys(reihen(e) for e in ergebnisse):
        gruppen = [[e for e in ergebnisse if reihen(e) == reihe and spalten(e) == w] for w in werte]
        print(f'| {reihe} | ' + ' | '.join(zeile(g) if g else '' for g in gruppen) + ' |')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('was', choices=['hindernisse', 'bremse', 'drehen', 'schwenken', 'zurueck', 'kriechen', 'stoerungen', 'tueren', 'alles',
                                        'zufall', 'volle_haende', 'kanten', 'schwelle', 'vorbei', 'nebenan'])
    parser.add_argument('urdf')
    parser.add_argument('--fahrten', type=int, help='je Zeile, sonst 3, bei nebenan 1; bei zufall, kanten, und schwelle insgesamt, sonst 320, 48, und 48')
    parser.add_argument('--ab', type=int, default=0, help='erste Zufallszahl bei zufall, kanten, und schwelle')
    parser.add_argument('--haltung', choices=[*HALTUNGEN, *UNTERWEGS], help='nur diese, statt beider und bei zufall statt gewürfelter')
    parser.add_argument('--kopf', type=float, default=4.36, help='Kopfdrehungen je Sekunde')
    parser.add_argument('--rauschen', type=float, default=0.01, help='Messrauschen in m, aus homemy_l2 messen bericht')
    parser.add_argument('--ohne-regler', action='store_true', help='nur den harten Halt prüfen')
    parser.add_argument('--json')
    args = parser.parse_args()
    fahrten, alles, start = range(args.fahrten or 3), {}, time.time()
    will, haltungen = lambda was: args.was in (was, 'alles'), [args.haltung] if args.haltung else list(HALTUNGEN)
    with Pool(os.cpu_count(), vorbereiten, (args.urdf, args.kopf, not args.ohne_regler, args.rauschen)) as pool:
        if args.was == 'zufall':
            e = alles['zufall'] = pool.map(zufall, [(s, args.haltung) for s in range(args.ab, args.ab + (args.fahrten or 320))], chunksize=1)
            print(f"\nZufällige Hindernisse und Befehle: {sum(x['abstand'] <= 0 for x in e)} Berührungen, "
                  f"{sum(x['abstand'] < 0.02 for x in e)} unter 2 cm, Person nötig {sum(x['person'] for x in e)}")
            for was, g in (('auf der Stelle drehen', [x for x in e if not x['tempo']]), ('fahren', [x for x in e if x['tempo']])):
                print(f"- {was}: {len(g)} Befehle, gar nicht erst losgefahren {sum(abs(x['gedreht']) < 3 and x['weg'] < 0.01 for x in g)}, "
                      f"im Mittel {np.mean([abs(x['gedreht']) for x in g]):.0f}° und {100 * np.mean([x['weg'] for x in g]):.0f} cm")
            for x in (x for x in e if x['abstand'] <= 0):
                print(f"- Fahrt {x['fahrt']}, {x['haltung']}: {x['hindernis']}; {x['tempo']} m/s, {x['drehen']} rad/s, {100 * x['abstand']:.1f} cm")
        if args.was == 'kanten':
            e = alles['kanten'] = [x for x in pool.map(kanten, range(args.ab, args.ab + (args.fahrten or 48)), chunksize=1) if x['gueltig']]
            print(f"\nDicht an einer Kante vorbei und dann drehen, {len(e)} Fahrten: {sum(x['abstand'] <= 0 for x in e)} Berührungen, "
                  f"{sum(x['abstand'] < 0.01 for x in e)} unter 1 cm, {sum(x['abstand'] < 0.02 for x in e)} unter 2 cm\n"
                  f"- im Mittel {100 * np.mean([x['weit'] for x in e]):.0f} cm weit und {np.mean([max(map(abs, x['gedreht'])) for x in e]):.0f}° gedreht, "
                  f"gar nicht gedreht {sum(max(map(abs, x['gedreht'])) < 3 for x in e)}, Person nötig {sum(x['person'] for x in e)}")
            for x in (x for x in e if x['abstand'] < 0.01):
                print(f"- Fahrt {x['fahrt']}: {x['hindernis']}, {100 * x['abstand']:.1f} cm")
        if args.was == 'schwelle':
            e = alles['schwelle'] = [x for x in pool.map(schwelle, [(s, b) for s in range(args.ab, args.ab + (args.fahrten or 48)) for b in (False, True)],
                                                         chunksize=1) if x['gueltig']]
            for b, wie in ((False, 'nur die Räder'), (True, 'der kleine LiDAR berichtigt sie')):
                g = [x for x in e if x['berichtigt'] == b]
                eng, weit = [x for x in g if x['platz'] < 0.25], [x for x in g if x['platz'] >= 0.30]
                print(f"\nVon einer Schwelle verdreht, dann zurück, {wie}, {len(g)} Fahrten: {sum(x['abstand'] <= 0 for x in g)} Berührungen, "
                      f"{sum(x['abstand'] < 0.01 for x in g)} unter 1 cm, {sum(x['abstand'] < 0.02 for x in g)} unter 2 cm\n"
                      f"- weniger als 25 cm Platz auf seiner Kurve (3 cm daneben frei): {len(eng)}, da im Mittel {100 * np.mean([x['platz'] for x in eng]):.0f} cm, "
                      f"zurück {100 * np.mean([x['zurueck'] for x in eng]):.0f} cm\n"
                      f"- 30 cm frei: {len(weit)}, zurück im Mittel {100 * np.mean([x['zurueck'] for x in weit]):.0f} cm")
                for x in (x for x in g if x['abstand'] < 0.01):
                    print(f"- Fahrt {x['fahrt']}: {x['hindernis']}, um {x['verdreht']}° verdreht, {100 * x['abstand']:.1f} cm")
        if args.was == 'vorbei':
            e = alles['vorbei'] = pool.map(vorbei, [(w, c, s) for w in NEBENAN for c in SO_NAH for s in fahrten], chunksize=1)
            print(f"\nSo viel der Wolken lassen einen Arm geradeaus weiter, Rauschen {100 * args.rauschen:.1f} cm:\n\n| cm daneben | "
                  + ' | '.join(f'{c:.1f}' for c in SO_NAH) + ' |\n' + '| --- ' * (len(SO_NAH) + 1) + '|')
            for w in NEBENAN:
                print(f'| {w} | ' + ' | '.join(f"{100 * np.mean([x['frei'] for x in e if (x['hindernis'], x['cm']) == (w, c)]):.0f} %" for c in SO_NAH) + ' |')
        if args.was == 'nebenan':
            e = alles['nebenan'] = pool.map(nebenan, [(w, h, c, s, f) for f in range(args.ab, args.ab + (args.fahrten or 1))
                                                      for h in ([args.haltung] if args.haltung else ['ohne Last', *UNTERWEGS])
                                                      for w in NEBENAN for c in DANEBEN for s in (-1, 1)], chunksize=1)
            print(f"\nAuf der Stelle drehen neben etwas, {len(e)} Fahrten, Rauschen {100 * args.rauschen:.1f} cm: "
                  f"{sum(x['abstand'] <= 0 for x in e)} Berührungen, kleinster Abstand {100 * min(x['abstand'] for x in e):.1f} cm, "
                  f"{sum(x['abstand'] < 0.035 for x in e)} unter 3,5 cm, Person nötig {sum(x['person'] for x in e)}\n\n"
                  "| cm daneben | bis 4 cm möglich, hin | gedreht | s | gar nicht, obwohl 3° möglich | wieder weg |\n" + '| --- ' * 6 + '|')
            for c in DANEBEN:
                g = [x for x in e if x['cm'] == c]
                print(f"| {c:.1f} | {np.mean([x['moeglich'][0] for x in g]):.0f}° | {np.mean([x['gedreht'][0] for x in g]):.0f}° | "
                      f"{np.mean([x['dauer'][0] for x in g]):.0f} | {sum(x['gedreht'][0] < 1 for x in g if x['moeglich'][0] >= 3)} von "
                      f"{sum(x['moeglich'][0] >= 3 for x in g)} | {np.mean([x['gedreht'][1] for x in g]):.0f}° |")
        if args.was == 'volle_haende':
            e = alles['volle_haende'] = pool.map(volle_haende, [(b, h, w, s) for b in TUEREN for h, w in (
                ((), ''), (('links',), 'Flasche'), (('rechts',), 'Tasse'), (('rechts', 'links'), 'Dose')) for s in fahrten], chunksize=1)
            for b, h, w in dict.fromkeys((x['breite'], x['haende'], x['was']) for x in e):
                g = [x for x in e if (x['breite'], x['haende'], x['was']) == (b, h, w)]
                print(f"- {b:.2f} m, {h} {w}: durch {sum(x['durch'] for x in g)} von {len(g)}, {min(x['dauer'] for x in g):.0f} bis {max(x['dauer'] for x in g):.0f} s, "
                      f"Riegel zu {sum(x['halte'] for x in g)}-mal, kleinster Abstand {100 * min(x['abstand'] for x in g):.1f} cm")
            e = alles['ragt_vor'] = pool.map(ragt_vor, [(b, s) for b in TUEREN for s in range(args.ab, args.ab + 8 * len(fahrten))], chunksize=1)
            for b, (unter, ueber) in ((b, w) for b in TUEREN for w in ((0.0, 0.01), (0.01, 0.02), (0.02, 1.0))):
                g = [x for x in e if x['breite'] == b and x['im_weg'] and unter <= x['weit'] < ueber]
                print(f"- {b:.2f} m, etwas am Türblatt {100 * unter:.0f} bis {100 * min(ueber, 0.04):.0f} cm im Weg: {len(g)}, berührt {sum(x['abstand'] <= 0 for x in g)}")
        if will('hindernisse'):
            e = alles['hindernisse'] = pool.map(geradeaus, [(n, h, v, s, 0.5, 0.1) for h in haltungen for n in HINDERNISSE
                                                            for v in SPEEDS for s in fahrten], chunksize=1)
            for h in haltungen:
                tabelle(f'{h}: kleinster Abstand in cm', [x for x in e if x['haltung'] == h],
                        lambda x: x['hindernis'], lambda x: f"{x['tempo']:.2f} m/s")
        if will('bremse'):
            gegen = {'ohne Last': 'Stuhl', 'Flasche rechts': 'Tisch 0,75 m'}       # trifft den Sockel, trifft die Flasche
            faelle = [(b, d) for b in (0.5, 0.35, 0.25, 0.15) for d in (0.1, 0.25)]
            e = alles['bremse'] = pool.map(geradeaus, [(n, h, v, s, b, d) for h, n in gegen.items() for b, d in faelle
                                                       for v in SPEEDS for s in fahrten], chunksize=1)
            for h, n in gegen.items():
                tabelle(f'{n}, {h}, andere Bremse: kleinster Abstand in cm', [x for x in e if x['haltung'] == h],
                        lambda x: f"{x['bremse']} m/s², {x['verzug']} s", lambda x: f"{x['tempo']:.2f} m/s")
        if will('drehen'):
            e = alles['drehen'] = pool.map(drehen, [(n, h, w, a, s, f) for h in haltungen for n in ('Pfosten', 'Tischkante', 'Regalbrett')
                                                    for a in (0.40, 0.50) for s in (-1, 1) for w in (0.2, 0.3, 0.4, 0.6)
                                                    for f in fahrten], chunksize=1)
            for h in haltungen:
                tabelle(f'Drehen, {h}, Hindernis daneben: kleinster Abstand in cm', [x for x in e if x['haltung'] == h],
                        lambda x: f"{x['hindernis']} {x['neben']} m", lambda x: f"{x['tempo']} rad/s")
        if will('schwenken'):
            faelle = [('Wand daneben', a) for a in (0.36, 0.38, 0.42)] + [('Pfosten am Heck', a) for a in (0.36, 0.40)] + [
                ('Wand davor', a) for a in (0.42, 0.47, 0.53)]
            e = alles['schwenken'] = pool.map(schwenken, [(n, h, w, a, s, f) for h in haltungen for n, a in faelle for s in (-1, 1)
                                                          for w in (0.2, 0.3, 0.6) for f in fahrten], chunksize=1)
            print('\nHeck schwenkt aus: kleinster Abstand in cm, in Klammern die Drehung in Grad (Ziel 90, vor der Wand 180)')
            for h in haltungen:
                print(f'\n{h}:\n\n| | 0.2 rad/s | 0.3 rad/s | 0.6 rad/s |\n| --- | --- | --- | --- |')
                for n, a in faelle:
                    felder = []
                    for w in (0.2, 0.3, 0.6):
                        g = [x for x in e if (x['hindernis'], x['neben'], x['haltung'], x['tempo']) == (n, a, h, w)]
                        felder.append(f"{100 * min(x['abstand'] for x in g):.1f} ({min(x['gedreht'] for x in g)} bis {max(x['gedreht'] for x in g)})"
                                      + (' X' if any(x['abstand'] <= 0 for x in g) else '') + (' P' if any(x['person'] for x in g) else ''))
                    print(f'| {n} {a:.2f} m | ' + ' | '.join(felder) + ' |')
        if will('zurueck'):
            e = alles['zurueck'] = pool.map(zurueck, [(n, h, f) for n in HINTEN for h in haltungen for f in fahrten], chunksize=1)
            print('\nZurück und wegdrehen nach 90 s Stehen: kleinster Abstand, in Klammern so weit kam er\n\n| | '
                  + ' | '.join(haltungen) + ' | Person nötig |\n|' + ' --- |' * (len(haltungen) + 2))
            for n, (_, (v, _)) in HINTEN.items():
                felder = []
                for h in haltungen:
                    g = [x for x in e if (x['hindernis'], x['haltung']) == (n, h)]
                    a, weit = min(x['abstand'] for x in g), max((x['weit'] for x in g), key=abs)
                    felder.append(('' if a == 1 else f"{100 * a:.1f} cm" + (' X' if a <= 0 else '') + ' ')
                                  + (f'({abs(100 * weit):.0f} cm)' if v else f'({abs(weit):.0f}°)'))
                print(f'| {n} | ' + ' | '.join(felder) + f" | {'ja' if any(x['person'] for x in e if x['hindernis'] == n) else 'nein'} |")
        if will('kriechen'):
            e = alles['kriechen'] = pool.map(geradeaus, [('Tisch 0,75 m', 'ohne Last', v, s, 0.5, 0.1) for v in (0.02, 0.05)
                                                         for s in fahrten], chunksize=1)
            print('\nHerankriechen an den Tisch: Schulter bis Tischkante, wenn der Schutz hält (gebraucht: 0,25 bis 0,30 m)\n')
            for v in (0.02, 0.05):
                m = [x['sockel'] + FRONT for x in e if x['tempo'] == v]
                print(f'- {v:.2f} m/s: {min(m):.3f} bis {max(m):.3f} m')
        if args.was in ('stoerungen', 'alles'):
            e = alles['stoerungen'] = pool.map(stoerung, [(n, h, f) for n in STOERUNGEN for h in haltungen for f in fahrten], chunksize=1)
            print('\nStörungen: Zeit vom Ende der Störung, bis der Roboter wieder fährt\n\n| | '
                  + ' | '.join(haltungen) + ' | Person nötig |\n|' + ' --- |' * (len(haltungen) + 2))
            for n in STOERUNGEN:
                g = [x for x in e if x['stoerung'] == n]
                zeiten = [[x['wieder'] for x in g if x['haltung'] == h] for h in haltungen]
                print(f'| {n} | ' + ' | '.join('steht' if None in z else f'{min(z):.1f} bis {max(z):.1f} s' for z in zeiten)
                      + f" | {'ja' if any(x['person'] for x in g) else 'nein'} |")
        if args.was in ('tueren', 'alles'):
            e = alles['tueren'] = pool.map(tuer, [(b, v, h, f) for h in haltungen for b, v in
                                                  ((0.90, 0), (0.80, 0), (0.80, 0.03), (0.76, 0), (0.74, 0), (0.70, 0)) for f in fahrten], chunksize=1)
            print('\nTüren: Dauer für 2 m durch die Tür, in Klammern der kleinste Abstand\n\n| Breite, Versatz | '
                  + ' | '.join(haltungen) + ' |\n|' + ' --- |' * (len(haltungen) + 1))
            for b, v in dict.fromkeys((x['breite'], x['versatz']) for x in e):
                felder = []
                for h in haltungen:
                    g = [x for x in e if (x['breite'], x['versatz'], x['haltung']) == (b, v, h)]
                    felder.append(f"{max(x['dauer'] for x in g):.0f} s ({100 * min(x['abstand'] for x in g):.0f} cm)" if all(x['durch'] for x in g)
                                  else f"{sum(x['durch'] for x in g)} von {len(g)}")
                print(f'| {b:.2f} m, {100 * v:.0f} cm | ' + ' | '.join(felder) + ' |')
    print(f'\n{sum(len(e) for e in alles.values())} Fahrten in {time.time() - start:.0f} s')
    if args.json:
        Path(args.json).write_text(json.dumps(alles, indent=0, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
