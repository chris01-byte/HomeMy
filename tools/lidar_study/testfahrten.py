"""Virtuelle Testfahrten: Der Roboter fährt auf Hindernisse zu, der Schutz durch den L2 muss ihn anhalten.

Treiber, Filter, Haltezonen und Haltespeicher sind der echte Code aus src/homemy_l2, Sensor und Antrieb sind
nachgebildet (homemy_l2/drive.py). Kein ROS, keine Hardware.

Aufruf: python testfahrten.py hindernisse|bremse|drehen|kriechen|alles <arm.urdf> [--fahrten 3] [--json datei]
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
from homemy_l2.drive import Drivetrain, VirtualRobot, start_gap  # noqa: E402
from homemy_l2.robot_model import ArmModel, RobotModel, load_body  # noqa: E402
from homemy_l2.scene import Boxes, table  # noqa: E402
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
UEBER_SOCKEL = 0.20         # m, so weit ragt die Flasche vor die Sockelvorderkante
NACHHAKEN = 12.0            # s, so lange kommt der Fahrbefehl in Fahrt 0 nach dem Halt weiter: 2,5 s Gedächtnis, dann gibt er sich nach 5 s freiem Weg frei
_modell, _kopf = None, 4.36        # Kopfdrehungen je Sekunde: aufgezeichnet 4,36, laut Unitree 5,55


def vorbereiten(urdf, kopf=4.36):
    global _modell, _kopf
    _kopf = kopf
    _modell = RobotModel(load_body(REPO / 'hardware' / 'arm-body-model' / 'homemy.yaml'), ArmModel(Path(urdf).read_text()))


def roboter(kaesten, haltung, x, seed, **mehr):
    winkel, haelt = HALTUNGEN[haltung]
    angles = {arm: dict(zip(_modell.arm.names, np.radians(winkel))) for arm in _modell.body.arms}
    return VirtualRobot(_modell, kaesten, Boxes(kaesten), angles, x=x, holding=haelt, seed=seed, head_hz=_kopf, **mehr)


def geradeaus(auftrag):
    """auftrag: (Hindernis, Haltung, m/s, Fahrt, Bremse m/s^2, Verzögerung s)"""
    name, haltung, tempo, seed, bremse, verzug = auftrag
    anlauf = start_gap(tempo) + (UEBER_SOCKEL if haltung != 'ohne Last' else 0) + np.random.default_rng(seed).uniform(0, 0.06)
    r = roboter(HINDERNISSE[name], haltung, -FRONT - anlauf, seed, drivetrain=Drivetrain(delay=verzug, braking=bremse))
    e = r.drive(tempo, insist=NACHHAKEN if seed == 0 else 0)
    return dict(hindernis=name, haltung=haltung, tempo=tempo, fahrt=seed, bremse=bremse, verzug=verzug, haelt=e.stopped,
                grund=e.reason, abstand=round(e.gap, 4), sockel=round(e.ahead, 4), schnellste=round(e.fastest, 3))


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
                grund=e.reason, abstand=round(e.gap, 4), gedreht=round(math.degrees(e.turned)))


def zeile(gruppe):
    """Kleinster Abstand in cm; ! unter 2 cm, X Berührung, - kein Halt, S gar nicht erst losgefahren"""
    a = min(g['abstand'] for g in gruppe)
    if all(g['haelt'] and g.get('gedreht') == 0 for g in gruppe):
        return 'S'
    marke = ' X' if a <= 0 else ' !' if a < 0.02 else ' -' if not all(g['haelt'] for g in gruppe) else ''
    return f"{100 * a:.1f}{marke}"


def tabelle(titel, ergebnisse, reihen, spalten):
    print(f'\n{titel}\n')
    werte = list(dict.fromkeys(spalten(e) for e in ergebnisse))
    print('| | ' + ' | '.join(str(w) for w in werte) + ' |\n|' + ' --- |' * (len(werte) + 1))
    for reihe in dict.fromkeys(reihen(e) for e in ergebnisse):
        gruppen = [[e for e in ergebnisse if reihen(e) == reihe and spalten(e) == w] for w in werte]
        print(f'| {reihe} | ' + ' | '.join(zeile(g) if g else '' for g in gruppen) + ' |')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('was', choices=['hindernisse', 'bremse', 'drehen', 'kriechen', 'alles'])
    parser.add_argument('urdf')
    parser.add_argument('--fahrten', type=int, default=3)
    parser.add_argument('--kopf', type=float, default=4.36, help='Kopfdrehungen je Sekunde')
    parser.add_argument('--json')
    args = parser.parse_args()
    fahrten, alles, start = range(args.fahrten), {}, time.time()
    will = lambda was: args.was in (was, 'alles')
    with Pool(os.cpu_count(), vorbereiten, (args.urdf, args.kopf)) as pool:
        if will('hindernisse'):
            e = alles['hindernisse'] = pool.map(geradeaus, [(n, h, v, s, 0.5, 0.1) for h in HALTUNGEN for n in HINDERNISSE
                                                            for v in SPEEDS for s in fahrten], chunksize=1)
            for h in HALTUNGEN:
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
            e = alles['drehen'] = pool.map(drehen, [(n, h, w, a, s, f) for h in HALTUNGEN for n in ('Pfosten', 'Tischkante', 'Regalbrett')
                                                    for a in (0.40, 0.50) for s in (-1, 1) for w in (0.2, 0.3, 0.4, 0.6)
                                                    for f in fahrten], chunksize=1)
            for h in HALTUNGEN:
                tabelle(f'Drehen, {h}, Hindernis daneben: kleinster Abstand in cm', [x for x in e if x['haltung'] == h],
                        lambda x: f"{x['hindernis']} {x['neben']} m", lambda x: f"{x['tempo']} rad/s")
        if will('kriechen'):
            e = alles['kriechen'] = pool.map(geradeaus, [('Tisch 0,75 m', 'ohne Last', v, s, 0.5, 0.1) for v in (0.02, 0.05)
                                                         for s in fahrten], chunksize=1)
            print('\nHerankriechen an den Tisch: Schulter bis Tischkante, wenn der Schutz hält (gebraucht: 0,25 bis 0,30 m)\n')
            for v in (0.02, 0.05):
                m = [x['sockel'] + FRONT for x in e if x['tempo'] == v]
                print(f'- {v:.2f} m/s: {min(m):.3f} bis {max(m):.3f} m')
    print(f'\n{sum(len(e) for e in alles.values())} Fahrten in {time.time() - start:.0f} s')
    if args.json:
        Path(args.json).write_text(json.dumps(alles, indent=0, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    main()
