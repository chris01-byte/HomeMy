"""Kommandozeile für den L2: anschließen, einmessen, messen, Fehler erzwingen, die erste Fahrt. „fehler“ und „fahrt“ brauchen ROS 2."""

import argparse
import importlib
import os
import time
from pathlib import Path

from . import calibrate, check, faults, measure, stops, tables
from . import protocol as p
from .link import Link
from .obstacles import FilterLimits
from .robot_model import load_body
from .scene import Boxes, Pose, room, table
from .server import serve
from .sim import Faults, SimulatedL2
from .stream import Limits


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


def describe_mode(mode):
    return ", ".join([
        "192 Grad (Weitwinkel)" if mode & p.MODE_WIDE else "180 Grad",
        "2D" if mode & p.MODE_2D else "3D",
        "IMU aus" if mode & p.MODE_IMU_OFF else "IMU an",
        "seriell" if mode & p.MODE_SERIAL else "Ethernet",
        "wartet nach dem Einschalten" if mode & p.MODE_WAIT else "startet von selbst"])


def mode_command(args):
    """Liest die Betriebsart. Mit --weitwinkel stellt sie 192 Grad, 3D, IMU an und Selbststart ein."""
    try:
        link = Link((args.lidar, args.lidar_port), (args.host, args.host_port))
    except OSError as error:
        print(f"Kann auf {args.host}:{args.host_port} nicht empfangen: {error.strerror}. "
              "Läuft der Treiber noch, oder fehlt die Adresse am Netzwerkanschluss?")
        return 1
    try:
        mode = link.read_mode()
        if mode is None:
            print("Keine Antwort vom L2.")
            return 1
        print(f"Betriebsart {mode}: {describe_mode(mode)}")
        if not args.weitwinkel or mode == p.MODE_WIDE:
            return 0
        if not args.ja and input("Auf 1 umstellen und den L2 neu starten? (ja) ").strip() != "ja":
            print("Nichts geändert.")
            return 1
        link.send(p.work_mode(p.MODE_WIDE))
        time.sleep(0.2)
        link.send(p.command(p.CMD_RESET, 1))
        for _ in range(args.warten):
            time.sleep(1.0)
            mode = link.read_mode(1.0)
            if mode is not None:
                break
        print("Keine Antwort nach dem Neustart." if mode is None
              else f"Betriebsart {mode}: {describe_mode(mode)}")
        return 0 if mode == p.MODE_WIDE else 1
    finally:
        link.close()


def add_addresses(parser):
    parser.add_argument("--lidar", default=p.LIDAR_IP)
    parser.add_argument("--lidar-port", type=int, default=p.LIDAR_PORT)
    parser.add_argument("--host", default=p.HOST_IP)
    parser.add_argument("--host-port", type=int, default=p.HOST_PORT)


def check_command(args):
    good = check.run((args.lidar, args.lidar_port), (args.host, args.host_port), args.warten, args.dauer)
    return 0 if good else 1


def calibrate_command(args):
    """Misst den Einbau. Schreibt nur mit --speichern, und nur auf diesen Rechner."""
    try:
        body = load_body(args.koerper).boxes
        link = Link((args.lidar, args.lidar_port), (args.host, args.host_port))
    except (OSError, ValueError) as error:
        print(f"Geht nicht: {error}")
        return 1
    try:
        print(f"Messe {args.dauer:.0f} s. Der Roboter steht still, beide Arme hängen.", flush=True)
        halves = calibrate.collect(link, args.dauer, args.warten)
        mount, lines, good = calibrate.report(*(calibrate.measure(half, args.wand, body) for half in halves))
    except calibrate.CalibrationError as error:
        print(f"FEHLER  {error}")
        return 1
    finally:
        link.close()
    print("\n".join(lines))
    if not good:
        print("Nichts gespeichert.")
        return 1
    if not args.speichern:
        print("In Ordnung. Mit --speichern wird das Ergebnis übernommen.")
        return 0
    path = Path(args.datei)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.replace(path.with_suffix(".vorher.yaml"))
    path.write_text(calibrate.as_yaml(mount), encoding="utf-8")
    print(f"Gespeichert in {path}. Gilt ab dem nächsten Start.")
    return 0


def add_measurements(commands):
    group = commands.add_parser("messen", help="Stufe D2: messen, was der L2 kann; der Treiber muss dafür aus sein")
    kinds = group.add_subparsers(dest="was", required=True)
    for what, seconds, text in (
            ("rauschen", 10, "Streuung gegen eine freie, glatte Wand"),
            ("erkennen", 20, "wird ein Gegenstand gemeldet? 1 m dahinter frei lassen"),
            ("boden", 60, "freier Boden, 2 m vor dem Roboter leer: Hindernisse aus dem Nichts?"),
            ("kante", 10, "Kante von Tisch oder Küchenzeile gegen das Maßband"),
            ("luft", 20, "möbliertes Zimmer, nichts bewegt sich: Punkte in der Luft neben Kanten"),
            ("dauer", 3600, "Dauerlauf: Verlust, Pausen, Kopf, Temperatur"),
            ("bericht", 0, "alle Ergebnisse als Tabelle und was noch fehlt")):
        kind = kinds.add_parser(what, help=text)
        kind.add_argument("--datei", default=str(measure.LOCAL))
        kind.set_defaults(run=measure_command, name="", abstand=None)
        if what == "bericht":
            continue
        if what in ("rauschen", "erkennen", "kante"):
            kind.add_argument("--abstand", type=float, required=True, help="ab der Vorderkante des Sockels (m)")
        if what == "kante":
            kind.add_argument("--hoehe", type=float, help="Oberkante über dem Boden, mit dem Maßband gemessen (m)")
        if what == "erkennen":
            kind.add_argument("--breite", type=float, default=0.7, help="Bereich, in dem der Gegenstand steht (m)")
        if what in ("erkennen", "boden", "luft", "dauer"):
            kind.add_argument("--name", required=what == "erkennen", default="", help="zum Beispiel 'Glastür schräg'")
        if what == "luft":
            kind.add_argument("--apart", type=float, default=Limits().apart, help="wie bei l2_driver in l2.yaml, zum Ausprobieren")
            kind.add_argument("--lonely", type=int, default=FilterLimits().lonely, help="wie bei l2_filter in l2.yaml, zum Ausprobieren")
        kind.add_argument("--dauer", type=float, default=seconds, help="Sekunden Messung")
        kind.add_argument("--warten", type=float, default=120.0, help="Sekunden bis zu den ersten Punkten")
        kind.add_argument("--einbau", default=str(calibrate.LOCAL), help="Ergebnis von 'einmessen'")
        kind.add_argument("--koerper", default=os.environ.get("ROBOTERARM_KOERPER", ""),
                          help="hardware/arm-body-model/homemy.yaml")
        add_addresses(kind)


def measure_command(args):
    """Stufe D2. Ändert nichts am L2 und schreibt nur Kennzahlen in die Datei auf diesem Rechner."""
    if args.was == "bericht":
        print(measure.report(measure.load(args.datei)))
        return 0
    try:
        body = load_body(args.koerper)
        link = Link((args.lidar, args.lidar_port), (args.host, args.host_port))
    except (OSError, ValueError) as error:
        print(f"Geht nicht: {error}")
        return 1
    try:
        mount = calibrate.load(args.einbau)
        print(f"Einbau: {'eingemessen' if mount else 'nach Plan, noch nicht eingemessen'}. Messe {args.dauer:.0f} s, "
              "der Roboter steht still, beide Arme hängen.", flush=True)
        if args.dauer >= 120:
            print(time.strftime("Fertig gegen %H:%M Uhr.", time.localtime(time.time() + args.dauer)), flush=True)
        if args.was == "dauer":
            result = measure.Result("dauer", args.name, None, check.check_stream(link, args.warten, args.dauer))
        else:
            pose = (mount or calibrate.PLAN).pose()
            more = dict(every=True, apart=args.apart) if args.was == "luft" else {}
            recording = measure.record(link, args.dauer, args.warten, pose, **more)
            result = {"rauschen": lambda: measure.noise(recording, args.abstand, pose, body.boxes),
                      "erkennen": lambda: measure.see(recording, args.name, args.abstand, body, args.breite),
                      "boden": lambda: measure.floor(recording, args.name, body),
                      "luft": lambda: measure.air(recording, args.name, body, pose, args.lonely),
                      "kante": lambda: measure.edge(recording, args.abstand, body, args.hoehe)}[args.was]()
    except measure.MeasureError as error:
        print(f"FEHLER  {error}")
        return 1
    finally:
        link.close()
    for good, text in result.lines:
        print({True: "ok      ", False: "FEHLER  ", None: "        "}[good] + text)
    measure.save(result, args.datei)
    print(f"Kennzahlen gespeichert in {args.datei}. Bericht: python3 -m homemy_l2 messen bericht")
    return 0 if result.good else 1


def add_faults(commands):
    force = commands.add_parser("fehler", help="Stufe D3: Fehler erzwingen und sehen, ob der Schutz anhält; Motoren stromlos")
    force.add_argument("--bericht", action="store_true", help="alle Ergebnisse als Tabelle und was noch fehlt")
    force.add_argument("--haelfte", type=int, choices=(1, 2), help="1: nur ein Mensch gibt frei, 2: der Roboter hilft sich selbst")
    force.add_argument("--nur", action="append", default=[], metavar="WORT", help="nur Fälle, deren Name das enthält; mehrmals möglich")
    force.add_argument("--mal", type=int, help="so oft statt dreimal")
    force.add_argument("--neu", action="store_true", help="auch bestandene Fälle noch einmal")
    force.add_argument("--mit-armen", action="store_true", help="die Arme sind montiert und melden ihre Stellung")
    force.add_argument("--ja", action="store_true", help="ohne Rückfrage am Anfang")
    force.add_argument("--datei", default=str(faults.LOCAL))
    force.add_argument("--start", action="append", default=[], help=argparse.SUPPRESS)      # weitere Angaben für l2.launch.py, für Tests
    force.set_defaults(run=faults_command)


def add_drives(commands):
    kinds = commands.add_parser("fahrt", help="Stufe D4: erste Fahrt mit Halt, danach die ersten Tische").add_subparsers(dest="was", required=True)
    brake = kinds.add_parser("bremse", help="Teil 1: hört zu, während du mit dem Controller fährst, und misst den Halteweg")
    brake.add_argument("--mal", type=int, default=stops.STOPS, help="so viele Halte")
    brake.add_argument("--datei", default=str(stops.LOCAL))
    brake.set_defaults(run=lambda args: with_ros("stops_node", lambda node: node.brake(args.datei, args.mal)))
    drives = kinds.add_parser("hindernisse", help="Teil 2: Du hältst das Steuerkreuz gedrückt, der Schutz muss anhalten")
    drives.add_argument("--nur", nargs="+", default=(), metavar="WORT", help="nur diese, zum Beispiel --nur karton")
    drives.add_argument("--mal", type=int, help="so oft statt fünfmal")
    drives.add_argument("--neu", action="store_true", help="auch, was schon bestanden ist")
    drives.add_argument("--mit-armen", action="store_true", help="die Arme sind montiert und melden ihre Stellung")
    drives.add_argument("--ja", action="store_true", help="nicht fragen, ob alles bereit ist")
    drives.add_argument("--datei", default=str(stops.LOCAL))
    drives.add_argument("--start", nargs="*", default=(), metavar="NAME:=WERT", help=argparse.SUPPRESS)
    drives.set_defaults(run=lambda args: with_ros("stops_node", lambda node: node.obstacles(
        args.datei, args.nur, args.mal, args.neu, args.ja, (f"arms:={str(args.mit_armen).lower()}", *args.start))))
    table = kinds.add_parser("tisch", help="danach: an Tisch, Küchenzeile und Regal, jede Fahrt erst nach deinem „ja“")
    table.add_argument("--nur", nargs="+", default=(), metavar="WORT", help="nur diese, zum Beispiel --nur attrappe")
    table.add_argument("--mal", type=int, help="so oft statt wie im Plan")
    table.add_argument("--neu", action="store_true", help="auch, was schon bestanden ist")
    table.add_argument("--arm", choices=tables.SIDES, default="links", help="für welchen Arm er sich hinstellt")
    table.add_argument("--datei", default=str(stops.LOCAL))
    table.set_defaults(run=lambda args: with_ros("tables_node", lambda node: node.run(args.datei, args.nur, args.mal, args.neu, args.arm)))
    result = kinds.add_parser("bericht", help="alles bisher Gemessene und was noch fehlt")
    result.add_argument("--datei", default=str(stops.LOCAL))
    result.set_defaults(run=lambda args: print(stops.report(entries := measure.load(args.datei)), tables.report(entries), sep="\n\n") or 0)


def with_ros(module, run):
    """Führt aus, was ROS 2 braucht, oder sagt, dass es fehlt."""
    try:
        node = importlib.import_module(f".{module}", __package__)
    except ImportError as error:
        print(f"Geht nicht: {error}. Dafür braucht es ROS 2 und die gebaute Software; am Roboter ein neues Terminal öffnen.")
        return 1
    return run(node)


def faults_command(args):
    """Stufe D3. Startet nur die Programme des L2 und schreibt nur Kennzahlen in die Datei auf diesem Rechner."""
    if args.bericht:
        print(faults.report(measure.load(args.datei)))
        return 0
    return with_ros("faults_node", lambda node: node.run(
        args.datei, (args.haelfte,) if args.haelfte else (1, 2), args.nur, args.mal, args.neu, args.ja,
        (f"arms:={str(args.mit_armen).lower()}", *args.start)))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="homemy_l2", description=__doc__)
    commands = parser.add_subparsers(required=True)
    sim = commands.add_parser("kuenstlich", help="künstlichen L2 vor einem Tisch senden lassen")
    sim.add_argument("--tisch", type=float, default=0.6, help="Tischkante vor der Robotermitte (m)")
    add_sensor_options(sim)
    sim.set_defaults(run=lambda args: run(Boxes(table(args.tisch) + room()), args))
    mode = commands.add_parser("modus", help="Betriebsart des L2 lesen, mit --weitwinkel umstellen; "
                                             "der Treiber muss dafür aus sein")
    mode.add_argument("--weitwinkel", action="store_true", help="auf 192 Grad umstellen")
    mode.add_argument("--ja", action="store_true", help="ohne Rückfrage")
    mode.add_argument("--warten", type=int, default=20, help="Versuche nach dem Neustart, je 1 bis 2 s")
    add_addresses(mode)
    mode.set_defaults(run=mode_command)
    look = commands.add_parser("pruefen", help="Anschluss und Datenstrom prüfen, ändert nichts; "
                                               "der Treiber muss dafür aus sein")
    look.add_argument("--warten", type=float, default=120.0, help="Sekunden bis zu den ersten Punkten")
    look.add_argument("--dauer", type=float, default=10.0, help="Sekunden Messung")
    add_addresses(look)
    look.set_defaults(run=check_command)
    mount = commands.add_parser("einmessen", help="Lage des L2 an Boden und Wand messen; der Treiber muss dafür aus sein")
    mount.add_argument("--wand", type=float, required=True,
                       help="Abstand von der Vorderkante des Sockels zur Wand (m), links und rechts gleich")
    mount.add_argument("--dauer", type=float, default=10.0, help="Sekunden Messung")
    mount.add_argument("--warten", type=float, default=120.0, help="Sekunden bis zu den ersten Punkten")
    mount.add_argument("--speichern", action="store_true", help="Ergebnis auf diesem Rechner übernehmen")
    mount.add_argument("--datei", default=str(calibrate.LOCAL))
    mount.add_argument("--koerper", default=os.environ.get("ROBOTERARM_KOERPER", ""),
                       help="hardware/arm-body-model/homemy.yaml")
    add_addresses(mount)
    mount.set_defaults(run=calibrate_command)
    add_measurements(commands)
    add_faults(commands)
    add_drives(commands)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
