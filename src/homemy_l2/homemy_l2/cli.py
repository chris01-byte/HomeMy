"""Kommandozeile: künstlicher L2 im Netzwerk, ohne Gerät und ohne ROS."""

import argparse

from . import protocol as p
from .scene import Boxes, Pose, room, table
from .server import serve
from .sim import Faults, SimulatedL2


def window(text):
    start, _, end = text.partition("-")
    return float(start), float(end)


def add_sensor_options(parser):
    parser.add_argument("--dauer", type=float, help="Sekunden, sonst bis Strg+C")
    parser.add_argument("--kopf-hz", type=float, default=4.36,
                        help="Kopfdrehung; gemessen 4,36, Datenblatt 5,55")
    parser.add_argument("--standardwinkel", action="store_true", help="180 statt 192 Grad")
    parser.add_argument("--anlauf", type=float, default=0.0, help="Sekunden ohne Punkte beim Start")
    parser.add_argument("--uhr", type=float, default=0.5, help="Gang der Geräteuhr, 1 = richtig")
    parser.add_argument("--verlust", type=float, default=0.0, help="Anteil verlorener Pakete, 0 bis 1")
    parser.add_argument("--defekt", type=float, default=0.0, help="Anteil beschädigter Pakete")
    parser.add_argument("--ohne-echo", type=float, default=0.0, help="Anteil Messungen ohne Echo")
    parser.add_argument("--abgezogen", type=window, action="append", default=[], metavar="VON-BIS",
                        help="Kabel in diesem Zeitraum ab, z. B. 5-8")
    parser.add_argument("--kopf-fest", type=window, action="append", default=[], metavar="VON-BIS",
                        help="Kopf in diesem Zeitraum blockiert")
    parser.add_argument("--ziel", default="127.0.0.1", help="Adresse des Empfängers")
    parser.add_argument("--eigene", default="127.0.0.1", help="Adresse des künstlichen L2")


def run(scene, args, pose=None):
    faults = Faults(drop=args.verlust, corrupt=args.defekt, no_echo=args.ohne_echo,
                    unplugged=tuple(args.abgezogen), head_held=tuple(args.kopf_fest))
    sensor = SimulatedL2(scene, pose or Pose.mounted(), mode=0 if args.standardwinkel else p.MODE_WIDE,
                         head_hz=args.kopf_hz, clock_rate=args.uhr, warmup=args.anlauf, faults=faults)
    print(f"Künstlicher L2 {args.eigene}:{p.LIDAR_PORT} sendet an {args.ziel}:{p.HOST_PORT}, "
          "Ende mit Strg+C", flush=True)
    try:
        serve(sensor, (args.eigene, p.LIDAR_PORT), (args.ziel, p.HOST_PORT), args.dauer)
    except KeyboardInterrupt:
        pass


def main(argv=None):
    parser = argparse.ArgumentParser(prog="homemy_l2", description=__doc__)
    commands = parser.add_subparsers(required=True)
    sim = commands.add_parser("kuenstlich", help="künstlichen L2 vor einem Tisch senden lassen")
    sim.add_argument("--tisch", type=float, default=0.6, help="Tischkante vor der Robotermitte (m)")
    add_sensor_options(sim)
    sim.set_defaults(run=lambda args: run(Boxes(table(args.tisch) + room()), args))
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
