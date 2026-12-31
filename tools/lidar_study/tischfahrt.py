"""Tischanfahrt in der ganzen Simulation: hinfahren mit Nav2, an den Tisch, stehen, vom Tisch weg, weiterfahren.

Die echte Robotersoftware fährt gegen nachgebildete Geräte, gestartet wie bei tools/fahrsimulation/fahrt.py. Dieses Programm
spielt die Auftragssteuerung, so wie contracts/ros/table-approach.md sie vorsieht; die echte hält es solange an.
Nur Simulation. ROS, Pakete und Herstellertreiber müssen gesourct sein.

Aufruf: python3 tischfahrt.py <fall> --lager <Ordner mit Karte von Zuhause 2> [--kennung name] [--start x,y,Grad]
Fälle: siehe FAELLE unten. --merken <Ordner>: Karte und Lage vor dem Tisch dort ablegen, für kürzere Fahrten danach.
Zum Schrank: --start 5.75,5.55,90 --danach flur, mit roboterarm_planning aus dem Arm-Repository in PYTHONPATH. Ohne die Regel des
Arms gibt er dort auf: Der Griff der geschlossenen Tür hält ihn 2 cm zu früh auf. Die offene Tür steht nicht in der Karte. Endet
dieser Fall mit „kommt nicht weg“, hat die Ortung davor das Vertrauen verloren, wie bis zum 27.12.2026 in 4 von 5 Fahrten.
"""
import argparse
import json
import math
import os
import pty
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "fahrsimulation"), str(Path(__file__).resolve().parents[2] / "src" / "homemy_l2")]
import fahrt  # noqa: E402
from action_msgs.msg import GoalStatus  # noqa: E402
from fahrt import Gescheitert, set_parameter  # noqa: E402
from geometry_msgs.msg import PolygonStamped, PoseWithCovarianceStamped  # noqa: E402
from homemy_l2.scene import shelf  # noqa: E402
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
    "schrank": ("rechts", 0.0, "nicht der Tisch, sondern ein Fach im Kleiderschrank, neben dem Arm steht dessen Tür offen"),
    "daneben": ("links", 0.0, "am Tisch tritt jemand links neben ihn und geht wieder: So lange darf der Arm dort nicht schwenken"),
    "hilfe": ("links", 0.0, "das Hilfsprogramm „python3 -m homemy_l2 fahrt tisch“, davor ein gespielter Mensch mit Maßband"),
    "hilfe_stoerung": ("links", 0.0, "dasselbe, und er stört: Netzwerkkabel ab, Not-Halt"),
    "hilfe_daneben": ("links", 0.0, "dasselbe, und er tritt am Tisch viermal neben HomeMY"),
    "hilfe_schrank": ("rechts", 0.0, "dasselbe am Kleiderschrank mit einer offenen Tür, danach jedes Mal in die Küche"),
    "rund": ("links", 0.105, "statt des Küchentischs ein runder, 66 cm breit, mit einem Stuhl links und einem rechts, und der Gegenstand liegt "
             "30 Grad neben seiner Vorderseite"),
    "rund_noch": ("links", -0.105, "dasselbe mit dem Gegenstand auf der anderen Seite, und der Arm bekommt ihn nicht: derselbe Auftrag noch einmal"),
    "hilfe_rund": ("links", 0.0, "das Hilfsprogramm an diesem runden Tisch, der Mensch misst bis zu einer Latte"),
}
HILFE = {"hilfe": ("attrappe", "schief", "weit"), "hilfe_stoerung": ("kabel", "not-halt"), "hilfe_daneben": ("jemand",),
         "hilfe_schrank": ("schrank",), "hilfe_rund": ("runder",)}             # welche Reihen des Programms
RUND = 0.0                          # m, Halbmesser des runden Tisches, 0: Der Tisch ist gerade
TUERBLATT = 5.585                   # m, bis dorthin ragt in der Küche die offene Tür
TURM = 0.14, 0.175                  # m von der Robotermitte bis zur Vorderseite des Turms, und seine halbe Breite
MARKEN = {"10 cm links": 0.10, "10 cm rechts": -0.10}      # m neben der Mitte des Turms, von dort misst der Mensch
MENSCH = dict(zuhause="zuhause_2", steht=[5.0, 1.36, 0.0])                  # er kommt durch die Küchentür
DANEBEN = [5.77, 1.65]              # m, dort bleibt er stehen, 70 cm links neben der Mitte des Roboters
STUHL = MITTE - 0.21, KANTE - 0.05                                          # m, seine Ecke; er ist 0,42 m breit und tief
SCHRANK = 6.99, 6.05                # m, Vorderkante seiner Böden, und dort steht der Gegenstand
BODEN, GESAGT = 0.62, 0.66          # m über dem Fußboden: das Fach, und was der Auftrag dazu sagt
TUER = 0.25                         # m rechts neben dem Gegenstand steht die offene Tür


def schrank():
    """Der Kleiderschrank bekommt Böden und zwei Türen, die linke ist zu. Neben dem Gegenstand steht eine Kiste."""
    dinge = [((0.10, -0.033, BODEN), (0.166, 0.033, BODEN + 0.12)), ((0.02, 0.30, BODEN), (0.19, 0.42, BODEN + 0.20))]
    kasten = shelf(0.0, BODEN, -TUER, 1.18, depth=0.39, recessed=0.01, door=0.71, shut=[(0.465, 1.18)], handles=True)
    return [[MITTE - b[1], MITTE - a[1], KANTE + a[0], KANTE + b[0], a[2], b[2]] for a, b in kasten + dinge if a[1] > -1.5]      # ohne Wand


def runder_tisch(breit=0.02):
    """Streifen für Streifen, denn die Wohnung kennt nur Kästen. Dazu ein Bein in der Mitte."""
    streifen, y = [round(-RUND + breit * i, 3) for i in range(round(2 * RUND / breit))], KANTE + RUND
    halb = [math.sqrt(RUND ** 2 - (u + breit / 2) ** 2) for u in streifen]
    return [[MITTE + u, MITTE + u + breit, y - h, y + h, 0.72, 0.75] for u, h in zip(streifen, halb)] + [[MITTE - 0.04, MITTE + 0.04, y - 0.04, y + 0.04, 0, 0.72]]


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

    def an_den_tisch(self, arm, x, y, unterwegs=None, hoehe=0.0):
        ziel = DockRobot.Goal(use_dock_id=False, navigate_to_staging_pose=False, dock_type=arm)
        self.in_karte(ziel.dock_pose, x, y)
        ziel.dock_pose.pose.position.z = hoehe
        return self.fahre(DockRobot, ziel, 150, unterwegs)

    def vom_tisch(self):
        return self.fahre(UndockRobot, UndockRobot.Goal(max_undocking_time=90.0), 100)


def vor_der_kante(f):
    """(m von der Robotermitte zur Kante, Grad schief, m neben der Tischmitte), in Wahrheit. Die eines runden Tisches ist die Gerade quer
    zum Roboter, die ihn vorn berührt."""
    z = f.rek.zustand
    if RUND:
        return math.cos(z["yaw"]) * (MITTE - z["x"]) + math.sin(z["yaw"]) * (KANTE + RUND - z["y"]) - RUND, 0.0, z["x"] - MITTE
    return KANTE - z["y"], math.degrees(math.remainder(z["yaw"] - math.pi / 2, 2 * math.pi)), z["x"] - MITTE


def mitte_daneben(f, gegenstand):
    """Grad, die die Mitte des runden Tisches links neben dem Gegenstand liegt, so wie der Roboter schaut, in Wahrheit"""
    x, y = MITTE - gegenstand[0], KANTE + RUND - gegenstand[1]
    return math.degrees(math.remainder(math.atan2(y, x) - f.rek.zustand["yaw"], 2 * math.pi))


def pruefe(was, wahr):
    if not wahr:
        raise Gescheitert(was)


def hoere(f, art, thema):
    """Die fünfte Meldung ab jetzt, so wie der Arm fragt, wenn der Roboter steht."""
    gehoert = []
    abo = f.node.create_subscription(art, thema, gehoert.append, 5)
    f.bis(lambda: len(gehoert) >= 5, 6, f"Antwort auf {thema}")
    f.node.destroy_subscription(abo)
    return gehoert[-1]


def platz(f):
    """(m frei nach links, nach rechts), wie es der Arm hört"""
    ecken = hoere(f, PolygonStamped, "/l2/table_space").polygon.points
    return max(p.y for p in ecken), -min(p.y for p in ecken)


def jemand_daneben(f):
    """Erkennt HomeMY, dass jemand neben ihn getreten ist, und dass er wieder weg ist?"""
    mensch, vorher = fahrt.Begegnungen(f, [], {}), platz(f)
    f.rek.ereignis(f"Der Arm hört: frei bis {100 * vorher[0]:.0f} cm links und {100 * vorher[1]:.0f} cm rechts.")
    for was, weg, wenig, viel in (("Jemand tritt links neben ihn", [[5.6, 1.2], DANEBEN], 0.30, 0.50),
                                  ("Er geht wieder", [[5.6, 1.2], MENSCH["steht"][:2]], vorher[0] - 0.03, 0.81)):
        mensch.losschicken(fahrt.mensch("daneben"), weg, 0.0)
        f.warte(4.0)
        links, rechts = platz(f)
        f.rek.ereignis(f"{was}. Der Arm hört: frei bis {100 * links:.0f} cm links und {100 * rechts:.0f} cm rechts.")
        pruefe(f"{was}, und der Arm hört etwas Falsches", wenig <= links <= viel and abs(rechts - vorher[1]) < 0.03)


def arm_fragt(f):
    """Stimmt, was der Arm über Kante und Platz erfährt?"""
    lage, platz = hoere(f, PoseWithCovarianceStamped, "/l2/table_edge").pose.pose, hoere(f, PolygonStamped, "/l2/table_space").polygon.points
    kante = lage.position
    kante.x += kante.y * math.tan(2 * math.atan2(lage.orientation.z, lage.orientation.w))       # so rechnet der Arm: auf der Mittellinie des Roboters
    links, rechts, tuer, ab = max(p.y for p in platz), -min(p.y for p in platz), MITTE + TUER - f.rek.zustand["x"], vor_der_kante(f)[0]
    f.rek.ereignis(f"Der Arm hört: Kante {100 * kante.x:.1f} cm, Boden {kante.z:.3f} m, frei bis {100 * links:.0f} cm links und {100 * rechts:.0f} cm rechts. "
                   f"Wahr: {100 * ab:.1f} cm, {BODEN:.3f} m, rechts die Tür bei {100 * tuer:.0f} cm.")
    pruefe("der Arm hört etwas Falsches", abs(kante.x - ab) < 0.015 and abs(kante.z - BODEN) < 0.005 and tuer - 0.04 < rechts <= tuer)


def eingeschaltet(f):
    f.bis(lambda: f.rek.zustand and "mission" in f.status, 60, "Software läuft")
    fahrt.vorrang(f.node.context.get_domain_id())
    f.bis(lambda: f.status.get("ortung", {}).get("ready"), 120, "Ortung nach dem Einschalten")
    f.bis(lambda: not f.status["mission"].get("start_block_reason"), 60, "Navigation bereit")
    f.warte(2.0)
    fahrt.riegel_freigeben(f)
    f.rek.beginnen()


def am_bildschirm(f, befehl, antwort, dabei, frist):
    """Startet ein Hilfsprogramm in einem Terminal und spielt den Menschen davor. antwort: was er auf eine Frage tippt, dabei: was er auf
    eine Zeile hin tippt, None: nichts. Gibt den Rückgabewert des Programms zurück."""
    bildschirm, anschluss = pty.openpty()
    programm = subprocess.Popen([sys.executable, "-m", "homemy_l2", *befehl], stdin=anschluss, stdout=anschluss, stderr=anschluss, start_new_session=True,
                                env=dict(os.environ, ROS_DOMAIN_ID=str(f.node.context.get_domain_id())))
    os.close(anschluss)
    os.set_blocking(bildschirm, False)
    offen, ende, laeuft = "", time.monotonic() + frist, True
    try:
        while laeuft:
            laeuft = programm.poll() is None                                # auch was es zuletzt sagt, wird noch gelesen
            f.warte(0.05)
            pruefe(f"Berührung mit {f.rek.zustand['touched']}", not f.rek.zustand["touched"])
            pruefe(f"das Hilfsprogramm ist nach {frist:.0f} s nicht fertig", time.monotonic() < ende)
            try:
                offen += os.read(bildschirm, 65536).decode(errors="replace").replace("\r", "").replace("\a", "")
            except (BlockingIOError, OSError):                              # gerade nichts, oder zu Ende
                continue
            *zeilen, offen = offen.split("\n")
            for zeile in filter(None, map(str.strip, zeilen)):
                f.rek.ereignis(f"Bildschirm: {zeile}", quelle="L2")
                if (getippt := dabei(zeile)) is not None:
                    f.warte(0.3)
                    os.write(bildschirm, f"{getippt}\n".encode())
            if offen.startswith("  ?  "):
                pruefe(f"darauf weiß der gespielte Mensch keine Antwort: {offen}", "Bitte nur die Zahl" not in offen and "Es müssen" not in offen)
                getippt, offen = antwort(offen), ""
                f.warte(0.5)
                os.write(bildschirm, f"{getippt}\n".encode())
    finally:
        if programm.poll() is None:
            programm.terminate()
            programm.wait(20)
        os.close(bildschirm)
    return programm.returncode


class Mensch:
    """Tut, was das Hilfsprogramm verlangt, und misst am Tisch nach. An der Attrappe hält er HomeMY einmal mit Enter an."""

    DA = MENSCH["steht"][:2]                                                # dort wartet er, von dort geht er 70 cm neben HomeMYs Mitte
    WEGE = {"links neben": [[5.39, 1.2], [5.56, 1.65]], "schräg links": [[5.66, 1.3]], "rechts neben": [[5.4, 0.95], [6.94, 0.95], [6.94, 1.65]],
            "schräg rechts": [[5.4, 0.95], [6.84, 0.95], [6.84, 1.3]]}

    def __init__(self, f, fall):
        self.f, self.angehalten, self.weg = f, fall != "hilfe", []
        # Dorthin legt er in der App das Fahrziel: Der Platz für den Arm, 31 cm neben HomeMYs Mitte, muss auf der Fläche liegen.
        self.raum, self.davor = ("schlafzimmer", MITTE - SCHULTER) if "schrank" in fall else ("kueche", MITTE + (SCHULTER if RUND else 0.10))
        self.leute, self.schalter = fahrt.Begegnungen(f, [], {}), fahrt.Nothalt(f, ["schalter"])
        self.schalter.art = self.schalter.ARTEN["schalter"]                 # der des Prototyps nimmt nur den Motoren den Strom

    def antwortet(self, frage):
        ab, schief, _ = vor_der_kante(self.f)
        schief = math.radians(schief)
        if "Zu welchem Fahrziel" in frage:
            return "" if 0.70 < ab - 0.20 < 1.05 else self.legt_fahrziel_an()
        if "gerade nach vorn" in frage:
            return f"{100 * (ab / math.cos(schief) - 0.20 + 0.02):.0f}"     # er vermisst sich um 2 cm
        if "bis zur Latte" in frage:
            return f"{100 * (ab - TURM[0]):.1f}".replace(".", ",")
        for marke, wo in MARKEN.items():
            if marke in frage:
                return f"{100 * (ab - TURM[0] * math.cos(schief) + wo * math.sin(schief)):.1f}".replace(".", ",")
        if "Miss vom Turm waagrecht" in frage:                              # links neben ihm ragt das offene Türblatt der Küche herein
            return f"{100 * (self.f.rek.zustand['x'] - TUERBLATT - TURM[1]):.1f}".replace(".", ",")
        return ("ja" if any(worte in frage for worte in ("(ja)", "Liegt die Stelle", "binnen einer Sekunde")) else f"{100 * GESAGT:.0f}" if "Wie hoch" in frage
                else "kü" if "Zimmer" in frage else "")

    def legt_fahrziel_an(self):
        """In der App, 80 cm vom Sockel bis zur Kante. Gibt den Namen des Raums zurück."""
        karte = self.f.status["raeume"]["semantic_map"]
        raum = next(dict(raum) for raum in karte["rooms"] if raum["id"] == self.raum)
        x, y = self.f.zu_karte(self.davor, KANTE - 1.00 + 0.09)             # dorthin soll die Mitte zwischen den Rädern
        raum["navigation_goal"] = {"x": round(x, 3), "y": round(y, 3), "yaw": round(math.pi / 2 - self.f.start_karte[2], 4)}
        self.f.befehl("raeume", command="upsert_room", map_fingerprint=karte["map_ref"]["fingerprint"], base_revision=karte["revision"],
                      room={k: raum[k] for k in ("id", "name", "color", "polygon", "navigation_goal")})
        self.f.rek.ereignis(f"Der Mensch legt in der App das Fahrziel von {raum['name']} vor die Kante.", quelle="Prüfung")
        self.f.warte(2.0)
        return raum["name"]

    def liest(self, zeile):
        """Was er auf eine Zeile hin tut. Gibt zurück, was er tippt, None: nichts."""
        if "kriecht" in zeile and not self.angehalten:
            self.angehalten = True
            return ""
        if zeile.startswith(">>>"):
            self.f.warte(0.5)
            for worte, tut in (("Zieh jetzt", lambda: self.kabel(signal.SIGSTOP)), ("Steck das Kabel", lambda: self.kabel(signal.SIGCONT)),
                               ("Drück jetzt", lambda: self.schalter.setzen("motor_power", False)),
                               ("Lös den", lambda: self.schalter.setzen("motor_power", True)),
                               ("Geh wieder", lambda: self.geht([*self.weg[-2::-1], self.DA])),
                               *(("Stell dich " + wo, lambda weg=weg: self.geht(weg)) for wo, weg in self.WEGE.items())):
                if worte in zeile:
                    tut()
        return None

    def geht(self, weg):
        self.weg = weg
        self.leute.losschicken(fahrt.mensch("daneben"), weg, 0.0)

    def kabel(self, wie):
        for p in fahrt.programme(self.f.node.context.get_domain_id(), ["sim_l2"]):
            os.kill(int(p.name), wie)


def hilfe(f, args):
    """Tritt an die Stelle von fahrt.raum: Das Hilfsprogramm gibt die Aufträge, der Mensch sagt ja und misst."""
    eingeschaltet(f)
    datei, person, reihen = Path(f.stack["storage"]) / "fahrt.jsonl", Mensch(f, args.fall), HILFE[args.fall]
    befehl = ["fahrt", "tisch", "--nur", *reihen, "--mal", "2", "--arm", FAELLE[args.fall][0], "--datei", str(datei)]
    zurueck = am_bildschirm(f, befehl, person.antwortet, person.liest, 1200)
    fertig = [json.loads(zeile) for zeile in datei.read_text().splitlines()]
    pruefe(f"nicht bestanden, Rückgabe {zurueck}: {fertig}",
           zurueck == 0 and len(fertig) == len(reihen) and all(reihe["ok"] for reihe in fertig) and person.angehalten)


def tisch(f, args):
    """Tritt an die Stelle von fahrt.raum."""
    rek = f.rek
    arm, neben, _ = FAELLE[args.fall]
    eingeschaltet(f)
    a = Auftrag(f)
    f.warte(1.0)
    a.aktiv = True
    x = MITTE + neben - {"links": -SCHULTER, "rechts": SCHULTER}.get(arm, 0.0)
    if abs(rek.zustand["y"] - (KANTE - START)) > 0.15 or abs(rek.zustand["x"] - x) > 0.15:
        rek.ereignis("Auftrag: zum Schrank." if args.fall == "schrank" else "Auftrag: zum Küchentisch.")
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
        kriecht = a.zustand.startswith("creeps to the table") and vor_der_kante(f)[0] < 0.42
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

    gegenstand = MITTE + neben, KANTE + 0.15
    status, ergebnis = a.an_den_tisch(arm, *gegenstand, stoere, GESAGT if args.fall == "schrank" else 0.0)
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
        status, ergebnis = a.an_den_tisch(arm, *gegenstand)
    if args.fall == "eingeschoben":
        rek.ereignis(f"Lehnt ab, {100 * vor_der_kante(f)[0]:.0f} cm vor der Kante: {ergebnis.error_msg}")
        pruefe(f"Stuhl nicht bemerkt: {ergebnis.error_code} {ergebnis.error_msg}", ergebnis.error_code in (904, 907))
    else:
        pruefe(f"kommt nicht an: {ergebnis.error_code} {ergebnis.error_msg}", ergebnis.success)
        f.warte(1.0)
        ab, schief, _ = vor_der_kante(f)
        w, seite = rek.zustand["yaw"], {"links": SCHULTER, "rechts": -SCHULTER}.get(arm, 0.0)
        daneben = seite - math.cos(w) * (gegenstand[1] - rek.zustand["y"]) + math.sin(w) * (gegenstand[0] - rek.zustand["x"])
        rek.ereignis(f"Steht am Tisch: {100 * ab:.1f} cm vor der Kante, {schief:+.1f} Grad schief, {100 * daneben:+.1f} cm neben der Linie.")
        weit = 0.33 if args.fall == "schrank" else 0.30                     # vor Griffen darf er weiter weg stehen, die Regel des Arms sagt wie weit
        pruefe("steht nicht dort, wo der Arm arbeiten kann", 0.25 <= ab <= weit and abs(schief) <= 3 and abs(daneben) <= 0.17)
        a.aktiv = False                                                     # der Arm arbeitet
        ort = f.lage()
        if args.fall == "schrank":
            arm_fragt(f)
        if args.fall in ("rund", "rund_noch"):
            kante = hoere(f, PoseWithCovarianceStamped, "/l2/table_edge").pose.pose
            rek.ereignis(f"Der Arm hört: vorderster Punkt {100 * kante.position.x:.1f} cm vor und {100 * kante.position.y:.0f} cm links neben der Mitte, "
                         f"gedreht um {math.degrees(2 * math.atan2(kante.orientation.z, kante.orientation.w)):.1f} Grad. Wahr: {100 * ab:.1f} cm.")
            pruefe("der Arm hört etwas Falsches", abs(kante.position.x - ab) < 0.015 and kante.orientation.z == 0)
            rek.ereignis(f"Die Tischmitte liegt {mitte_daneben(f, gegenstand):+.0f} Grad neben dem Gegenstand.")
        if args.fall == "daneben":
            jemand_daneben(f)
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
    if args.fall == "rund_noch":
        rek.ereignis("Der Arm hat ihn nicht bekommen. Derselbe Auftrag noch einmal: zum Startplatz und an den Tisch.")
        a.nach(x, KANTE - START + 0.09, math.pi / 2)
        status, ergebnis = a.an_den_tisch(arm, *gegenstand)
        pruefe(f"kommt beim zweiten Mal nicht an: {ergebnis.error_code} {ergebnis.error_msg}", ergebnis.success)
        f.warte(1.0)
        ab, grad = vor_der_kante(f)[0], mitte_daneben(f, gegenstand)
        rek.ereignis(f"Steht wieder am Tisch: {100 * ab:.1f} cm vor der Kante, die Tischmitte {grad:+.0f} Grad neben dem Gegenstand.")
        pruefe("kommt nicht aus Richtung der Tischmitte", abs(grad) <= 15 and 0.25 <= ab <= 0.30)
        status, ergebnis = a.vom_tisch()
        pruefe(f"kommt nicht weg: {ergebnis.error_msg}", ergebnis.success)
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
    global KANTE, MITTE, RUND
    if "schrank" in args.fall:
        KANTE, MITTE = SCHRANK
    RUND = 0.33 if "rund" in args.fall else 0.0

    def eingerichtet(text, *a, **k):                                        # die Wohnung, für manche Fälle umgeräumt
        d = vorher(text, *a, **k)
        if isinstance(d, dict) and "kuechentuer" in d:                      # das sind die Begegnungen
            d["daneben"] = MENSCH
        if isinstance(d, dict) and "bodies" in d and "rooms" in d:
            if args.fall == "eingeschoben":
                d["bodies"].append({"name": "Stuhl davor", "farbe": "#c9a06b", "stuhl": [*STUHL, "s"]})
            if RUND:                                                        # die Lehnen 10 cm neben der Platte
                d["bodies"] += [{"name": f"Stuhl {seite}", "farbe": "#c9a06b", "stuhl": [MITTE + x, KANTE + RUND - 0.21, lehne]}
                                for seite, x, lehne in (("links", -RUND - 0.10, "w"), ("rechts", RUND + 0.10 - 0.42, "e"))]
            for moebel in d["bodies"]:
                if "schrank" in args.fall and moebel["name"] == "Kleiderschrank":
                    moebel["boxes"] = schrank()
                if RUND and moebel["name"] == "Küchentisch":
                    moebel["boxes"] = runder_tisch()
        return d
    fahrt.json.loads = eingerichtet
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("abgebrochen"))        # sonst liefe die Robotersoftware ohne uns weiter
    fahrt.raum = lambda f, _: (hilfe if args.fall in HILFE else tisch)(f, args)
    sys.argv = ["fahrt.py", "raum", "--l2", "--zuhause", "zuhause_2", "--lager", args.lager, "--kennung", args.kennung or f"tisch_{args.fall}",
                *(["--start", args.start] if args.start else []), *(["--menschen", "daneben"] if args.fall in ("daneben", "hilfe_daneben") else [])]
    return fahrt.main()


if __name__ == "__main__":
    sys.exit(main())
