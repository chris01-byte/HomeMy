"""Tischanfahrt in der ganzen Simulation: hinfahren mit Nav2, an den Tisch, stehen, vom Tisch weg, weiterfahren.

Die echte Robotersoftware fährt gegen nachgebildete Geräte, gestartet wie bei tools/fahrsimulation/fahrt.py. Dieses Programm
spielt die Auftragssteuerung, so wie contracts/ros/table-approach.md sie vorsieht; die echte hält es solange an.
Nur Simulation. ROS, Pakete und Herstellertreiber müssen gesourct sein.

Aufruf: python3 tischfahrt.py <fall> --lager <Ordner mit Karte von Zuhause 2> [--kennung name] [--start x,y,Grad]
Fälle: siehe FAELLE unten. --merken <Ordner>: Karte und Lage vor dem Tisch dort ablegen, für kürzere Fahrten danach.
"""
import argparse
import json
import math
import os
import shutil
import signal
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "fahrsimulation")]
import fahrt  # noqa: E402
from action_msgs.msg import GoalStatus  # noqa: E402
from fahrt import Gescheitert, set_parameter  # noqa: E402
from nav2_msgs.action import DockRobot, NavigateToPose, UndockRobot  # noqa: E402
from rclpy.action import ActionClient  # noqa: E402
from std_msgs.msg import Bool, String  # noqa: E402

KANTE, MITTE = 2.02, 6.15           # m, Vorderkante des Küchentischs in Zuhause 2 und seine Mitte
START = 1.0                         # m vor der Kante, dorthin bringt ihn Nav2
SCHULTER = 0.31                     # m neben der Robotermitte liegt die Mitte des Greiffelds

# Name: (Arm, Stelle auf dem Tisch neben seiner Mitte, was unterwegs geschieht)
FAELLE = {
    "links": ("links", 0.0, ""),
    "geradeaus": ("", 0.0, ""),
    "schief": ("links", 0.0, "Nav2 lässt ihn 80 Grad vom Tisch weggedreht stehen"),
    "nothalt": ("links", 0.0, "Not-Halt beim Kriechen"),
    "ausfall": ("links", 0.0, "L2 fehlt 5 s beim Kriechen"),
    "absturz": ("links", 0.0, "Programm stürzt am Tisch ab"),
    "eingeschoben": ("", 0.0, "genau dort ein Stuhl unter dem Tisch, die Lehne an der Kante: Er muss ablehnen"),
}
STUHL = MITTE - 0.21, KANTE - 0.05                                          # m, seine Ecke; er ist 0,42 m breit und tief


class Auftrag:
    """Was später der mission_manager tut."""

    def __init__(self, f):
        self.f, self.aktiv, self.zustand = f, False, ""
        for p in fahrt.programme(f.node.context.get_domain_id(), ["mission_manager"]):
            os.kill(int(p.name), signal.SIGSTOP)
            self.angehalten = int(p.name)
        self.senden = f.node.create_publisher(Bool, "/homemy/mission/drive_active", fahrt.LATCHED)
        f.node.create_timer(0.1, lambda: self.senden.publish(Bool(data=self.aktiv)))
        f.node.create_subscription(String, "/table_approach/state", self._zustand, fahrt.LATCHED)
        self.wege = {art: ActionClient(f.node, art, name) for art, name in (
            (NavigateToPose, "/navigate_to_pose"), (DockRobot, "/table_approach"), (UndockRobot, "/table_leave"))}

    def _zustand(self, m):
        self.zustand = m.data
        self.f.rek.ereignis(f"Tischanfahrt: {m.data}", quelle="L2")

    def fahre(self, art, ziel, frist, unterwegs=None):
        """(Status, Ergebnis). unterwegs: wird dabei immer wieder gerufen und darf den Auftrag ändern."""
        self.f.bis(self.wege[art].server_is_ready, 20, f"{art.__name__} bereit")
        self.f.warte(0.3)                                                   # der Auftrag muss angekommen sein
        ruf = self.wege[art].send_goal_async(ziel)
        self.f.bis(ruf.done, 10, f"Antwort auf {art.__name__}")
        if not ruf.result().accepted:
            raise Gescheitert(f"{art.__name__} abgelehnt")
        ergebnis, ende = ruf.result().get_result_async(), time.monotonic() + frist
        while not ergebnis.done():
            self.f.warte(0.05)
            if self.f.rek.zustand["touched"]:
                raise Gescheitert(f"Berührung mit {self.f.rek.zustand['touched']}")
            if time.monotonic() > ende:
                raise Gescheitert(f"{art.__name__} nach {frist:.0f} s nicht fertig, zuletzt: {self.zustand}")
            if unterwegs:
                unterwegs()
        return ergebnis.result().status, ergebnis.result().result

    def in_karte(self, pose, x, y, w=0.0):
        pose.header.frame_id, (mx, my) = "map", self.f.zu_karte(x, y)
        w -= self.f.start_karte[2]
        pose.pose.position.x, pose.pose.position.y = float(mx), float(my)
        pose.pose.orientation.z, pose.pose.orientation.w = math.sin(w / 2), math.cos(w / 2)

    def nach(self, x, y, w, frist=240):
        """Mit Nav2 dorthin; x, y ist die Achse des Roboters in der Wohnung."""
        ziel = NavigateToPose.Goal()
        self.in_karte(ziel.pose, x, y, w)
        for _ in range(3):                                                  # der mission_manager versucht es ebenso oft
            status, _ = self.fahre(NavigateToPose, ziel, frist)
            if status == GoalStatus.STATUS_SUCCEEDED:
                return
            self.f.warte(3.0)
        raise Gescheitert("Nav2 kommt nicht hin")

    def an_den_tisch(self, arm, x, y, unterwegs=None):
        ziel = DockRobot.Goal(use_dock_id=False, navigate_to_staging_pose=False, dock_type=arm)
        self.in_karte(ziel.dock_pose, x, y)
        return self.fahre(DockRobot, ziel, 150, unterwegs)

    def vom_tisch(self):
        return self.fahre(UndockRobot, UndockRobot.Goal(max_undocking_time=90.0), 100)


def vor_der_kante(f):
    """(m von der Robotermitte zur Kante, Grad schief, m neben der Tischmitte), in Wahrheit"""
    z = f.rek.zustand
    return KANTE - z["y"], math.degrees(math.remainder(z["yaw"] - math.pi / 2, 2 * math.pi)), z["x"] - MITTE


def pruefe(was, wahr):
    if not wahr:
        raise Gescheitert(was)


def tisch(f, args):
    """Tritt an die Stelle von fahrt.raum."""
    rek = f.rek
    arm, neben, _ = FAELLE[args.fall]
    f.bis(lambda: rek.zustand and "mission" in f.status, 60, "Software läuft")
    fahrt.vorrang(f.node.context.get_domain_id())
    f.bis(lambda: f.status.get("ortung", {}).get("ready"), 120, "Ortung nach dem Einschalten")
    f.bis(lambda: not f.status["mission"].get("start_block_reason"), 60, "Navigation bereit")
    f.warte(2.0)
    fahrt.riegel_freigeben(f)
    rek.beginnen()
    a = Auftrag(f)
    f.warte(1.0)
    a.aktiv = True
    x = MITTE + neben - {"links": -SCHULTER, "rechts": SCHULTER}.get(arm, 0.0)
    if abs(rek.zustand["y"] - (KANTE - START)) > 0.15 or abs(rek.zustand["x"] - x) > 0.15:
        rek.ereignis("Auftrag: zum Küchentisch.")
        a.nach(x, KANTE - START + 0.09, math.pi / 2)
        f.warte(1.0)
    if args.fall == "schief":
        a.nach(rek.zustand["x"], rek.zustand["y"] + 0.09, math.pi / 2 + math.radians(80))
        f.warte(1.0)
    ab, schief, _ = vor_der_kante(f)
    rek.ereignis(f"Nav2 bringt ihn {100 * ab:.0f} cm vor die Kante, {100 * (rek.zustand['x'] - x):+.0f} cm neben die Linie, {schief:+.0f} Grad schief.")
    if args.merken:
        ziel = Path(args.merken).expanduser()
        shutil.rmtree(ziel, ignore_errors=True)
        f.warte(3.0)
        shutil.copytree(f.stack["storage"], ziel / "speicher", ignore=shutil.ignore_patterns("homemy_*"))
        (ziel / "lage.json").write_text(json.dumps(dict(ende=[round(v, 4) for v in f.lage()], start_karte=list(f.start_karte))))

    getan = []

    def stoere():
        kriecht = a.zustand == "creeps to the table" and vor_der_kante(f)[0] < 0.42
        if kriecht and not getan and args.fall == "nothalt":
            getan.append(rek.ereignis("Not-Halt gedrückt. Der Auftrag endet."))
            set_parameter(f.stack, "lifecycle_bridge", "estop_pressed", True)
            a.aktiv = False
        if kriecht and not getan and args.fall == "ausfall":
            getan.append(rek.ereignis("L2: 5 s lang kommt nichts."))
            for p in fahrt.programme(f.node.context.get_domain_id(), ["sim_l2"]):
                os.kill(int(p.name), signal.SIGSTOP)
                f.warte(5.0)
                os.kill(int(p.name), signal.SIGCONT)

    status, ergebnis = a.an_den_tisch(arm, MITTE + neben, KANTE + 0.15, stoere)
    if args.fall == "nothalt":
        pruefe(f"nach dem Not-Halt: {ergebnis.error_msg}", status == GoalStatus.STATUS_ABORTED and "order" in ergebnis.error_msg)
        f.warte(3.0)
        set_parameter(f.stack, "lifecycle_bridge", "estop_pressed", False)
        ort = f.lage()
        rek.ereignis("Not-Halt gelöst. Es gibt keinen Auftrag.")
        f.warte(8.0)
        pruefe("der Roboter fuhr nach dem Not-Halt von selbst", math.dist(ort[:2], f.lage()[:2]) < 0.005)
        rek.ereignis("Neuer Auftrag: erst vom Tisch weg, dann noch einmal hin.")
        a.aktiv = True
        status, ergebnis = a.vom_tisch()
        pruefe(f"kommt nicht weg: {ergebnis.error_msg}", ergebnis.success)
        status, ergebnis = a.an_den_tisch(arm, MITTE + neben, KANTE + 0.15)
    if args.fall == "eingeschoben":
        rek.ereignis(f"Lehnt ab, {100 * vor_der_kante(f)[0]:.0f} cm vor der Kante: {ergebnis.error_msg}")
        pruefe(f"Stuhl nicht bemerkt: {ergebnis.error_code} {ergebnis.error_msg}", ergebnis.error_code == 904)
    else:
        pruefe(f"kommt nicht an: {ergebnis.error_code} {ergebnis.error_msg}", ergebnis.success)
        f.warte(1.0)
        ab, schief, seite = vor_der_kante(f)
        daneben = rek.zustand["x"] - x
        rek.ereignis(f"Steht am Tisch: {100 * ab:.1f} cm vor der Kante, {schief:+.1f} Grad schief, {100 * daneben:+.1f} cm neben der Linie.")
        pruefe("steht nicht dort, wo der Arm arbeiten kann", 0.25 <= ab <= 0.30 and abs(schief) <= 3 and abs(daneben) <= 0.17)
        a.aktiv = False                                                     # der Arm arbeitet
        ort = f.lage()
        if args.fall == "absturz":
            rek.ereignis("table_approach stürzt ab und startet neu.")
            for p in fahrt.programme(f.node.context.get_domain_id(), ["table_approach"]):
                os.kill(int(p.name), signal.SIGKILL)
        f.warte(6.0)
        pruefe("bewegt sich, während der Arm arbeitet", math.dist(ort[:2], f.lage()[:2]) < 0.005)
        a.aktiv = True
    status, ergebnis = a.vom_tisch()
    pruefe(f"kommt nicht weg: {ergebnis.error_msg}", ergebnis.success)
    ab, schief, _ = vor_der_kante(f)
    rek.ereignis(f"Weg vom Tisch: {100 * ab:.0f} cm vor der Kante, {schief:+.0f} Grad ({ergebnis.error_msg or 'zurückgefahren'}).")
    pruefe("zu nah, um sich zu drehen", ab >= 0.59)
    x, y, w = fahrt.ziel(f.welt["rooms"][args.danach])
    a.nach(x, y, w)
    rek.ereignis(f"Weiter mit Nav2, angekommen in {f.welt['rooms'][args.danach]['titel']}.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("fall", choices=FAELLE)
    p.add_argument("--lager", required=True)
    p.add_argument("--kennung")
    p.add_argument("--start")
    p.add_argument("--merken")
    p.add_argument("--danach", default="kueche", help="Raum, zu dem er danach fährt")
    args = p.parse_args()
    vorher = fahrt.json.loads
    if args.fall == "eingeschoben":                                         # ein Stuhl mehr in der Wohnung
        def mit_stuhl(text, *a, **k):
            d = vorher(text, *a, **k)
            if isinstance(d, dict) and "bodies" in d and "rooms" in d:
                d["bodies"].append({"name": "Stuhl davor", "farbe": "#c9a06b", "stuhl": [*STUHL, "s"]})
            return d
        fahrt.json.loads = mit_stuhl
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("abgebrochen"))        # sonst liefe die Robotersoftware ohne uns weiter
    fahrt.raum = lambda f, _: tisch(f, args)
    sys.argv = ["fahrt.py", "raum", "--l2", "--zuhause", "zuhause_2", "--lager", args.lager, "--kennung", args.kennung or f"tisch_{args.fall}",
                *(["--start", args.start] if args.start else [])]
    return fahrt.main()


if __name__ == "__main__":
    sys.exit(main())
