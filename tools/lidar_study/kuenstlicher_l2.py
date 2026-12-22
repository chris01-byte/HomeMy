"""Künstlicher L2 im Netzwerk vor den Haushaltsszenen der Studie, auf Wunsch mit Robotermodell.

Sendet dieselben UDP-Pakete wie das Gerät (Paket src/homemy_l2). Mit --roboter sieht er auch Körper
und Arme; das braucht das Netz aus step_lesen.py und das Arm-Repo (siehe README).
"""
import argparse, sys
from pathlib import Path
import abtastung as ab
import strahlen
from faelle import FAELLE, MOUNTS, robot_parts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src' / 'homemy_l2'))
from homemy_l2.cli import add_sensor_options, run
from homemy_l2.scene import Pose

EINBAU = Pose.mounted(*MOUNTS['A Stirn 0,96 m'])


class Netzszene:
    """Haushaltsszene als Umgebung des künstlichen L2."""

    def __init__(self, fall, abstand, yaw=0.0, roboter=()):
        umgebung = [(n, m) for n, m, _ in ab.szene(fall, abstand, yaw_deg=yaw)]
        self.netze = strahlen.Szene(list(roboter) + umgebung)

    def cast(self, origins, directions):
        return self.netze.cast(origins, directions)[0]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fall', choices=FAELLE, default='tisch')
    ap.add_argument('--abstand', type=float, default=0.5, help='Gegenstand vor der Sockelkante (m)')
    ap.add_argument('--drehung', type=float, default=0.0, help='Grad')
    ap.add_argument('--roboter', metavar='STELLUNG', help='Robotermodell mit dieser Armstellung, z. B. ruhe')
    add_sensor_options(ap)
    args = ap.parse_args()
    teile = robot_parts(args.roboter) if args.roboter else ()
    run(Netzszene(args.fall, args.abstand, args.drehung, teile), args, EINBAU)
