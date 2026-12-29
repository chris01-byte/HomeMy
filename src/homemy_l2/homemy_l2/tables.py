"""Die ersten Anfahrten an Tisch, Küchenzeile und Regal (INBETRIEBNAHME.md, „Danach“). Hier steht ohne ROS, was dran ist, wohin
HomeMY soll und ob er richtig stand.

Der Mensch misst nur, wie weit die Kante vor dem Sockel ist. HomeMY fährt jedes Mal erst nach seinem „ja“, und Enter hält ihn an. Ob
er richtig stand, sagt das Maßband.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass, replace

from .approach import OUTWARD, SHOULDER, ApproachLimits
from .faults import Skipped, Trouble, span
from .measure import Result
from .stops import cm
from .zones import FRONT

LIMITS = ApproachLimits()
SIDES = {"links": 1, "rechts": -1}
GAPS = 0.65, 1.10               # m vom Sockel bis zur Kante beim Start (contracts/ros/table-approach.md, Rules for the Caller)
WIDE = 0.85                     # m, ab hier sieht der L2 schon vom Start aus alles, was am Ziel neben und hinter den Schultern steht
DEPTH = 0.12                    # m hinter der Kante liegt der Platz, an den der Arm kommen soll; dort reicht er in jeder Höhe hin
MARKS = 0.10                    # m links und rechts der Mitte misst der Mensch vom Turm aus: Dort ist seine Vorderseite noch flach, weiter außen
                                # ist sie rund (65 mm), und das Gehäuse des L2 in der Mitte ist nicht im Weg
TAPE = 0.03, 0.45               # m vom Turm bis zur Kante, mehr oder weniger kann es am Ziel nicht sein
DOUBTFUL = 0.04                 # m, um die Maßband und L2 auseinanderliegen, dann fragt das Programm nach
ASIDE = 0.02                    # m, die er auf dem geraden Rückweg höchstens zur Seite kommt
EVEN = 1e-9                     # genau 2 cm sind nicht mehr als 2 cm, auch wenn der Rechner sie anders rundet
HELD = 2.5                      # s, die er steht, dann hält ihn etwas auf; zum Nachmessen steht er kürzer
STILL = 0.005                   # m, weniger zählt nicht als Fahren
WAITS = 10.0                    # s nach dem Not-Halt darf er sich ohne neuen Auftrag nicht bewegen
ALONE = 20.0, 180.0             # s zum Weggehen, und so lange darf er dann niemanden melden; danach misst der Mensch, denn was der L2 beim
                                # Heranfahren gesehen hat, gilt nur 5 Minuten
NOTICED, GONE = 40.0, 90.0      # s, die jemand hat, bis er neben ihm steht, und bis wieder alles frei gemeldet ist
WALKS, REMAINS = 8.0, 3.0       # s, bis der Mensch an seinem Platz ist, und so lange muss er dort dann bemerkt bleiben
SOMEBODY = "somebody has stepped beside"        # so sagt es /l2/table_space/state
SPARE = 0.03                    # m, die neben ihm mehr frei sein dürfen, als er meldet, aber nie weniger
WIDEST = 0.80                   # m neben seiner Mitte, weiter sieht er nicht nach
HALTS = 2.0                     # s nach dem Enter muss der Auftrag zu Ende sein
LATE = 0.3                      # s, um die eine Meldung später kommen kann als die, die auf sie folgt


def turned(angle):
    return math.remainder(angle, math.tau)


def beside(pose, ahead, left=0.0):
    """(x, y) so viele m vor und links neben dieser Lage."""
    x, y, yaw = pose
    return x + ahead * math.cos(yaw) - left * math.sin(yaw), y + ahead * math.sin(yaw) + left * math.cos(yaw)


@dataclass(frozen=True)
class Edge:
    """Eine Kante: ein Punkt darauf, die Richtung in die Fläche hinein (rad) und die Höhe über dem Boden (m, 0: unbekannt)."""
    x: float
    y: float
    into: float
    height: float = 0.0

    def seen_from(self, pose):
        """(m von der Mitte des Roboters bis zur Kante, m, die er links neben dem Punkt steht, rad, die er nach links verdreht ist)"""
        x, y, yaw = pose
        c, s = math.cos(self.into), math.sin(self.into)
        return c * (self.x - x) + s * (self.y - y), s * (self.x - x) - c * (self.y - y), turned(yaw - self.into)


@dataclass(frozen=True)
class Front:
    """Wo er eine Fläche anfährt: der Punkt der Kante gerade vor dem Startplatz, und wie viele m der davor liegt."""
    edge: Edge
    away: float

    @classmethod
    def told(cls, pose, gap):
        """Wie ein Mensch sie angibt: gerade vor dem Roboter, so viele m vor dem Sockel."""
        return cls(Edge(*beside(pose, FRONT + gap), pose[2]), FRONT + gap)

    def measured(self, edge):
        """Dieselbe Stelle an der Kante, wie er sie gemessen hat."""
        away, aside, _ = edge.seen_from(self.start())
        return Front(replace(self.edge, x=edge.x - aside * math.sin(edge.into), y=edge.y + aside * math.cos(edge.into), into=edge.into), away)

    def place(self, side, depth):
        """(x, y) des Platzes auf der Fläche. Der Arm auf dieser Seite reicht dorthin, wenn der Roboter gerade vor der Stelle steht."""
        edge = self.edge
        return beside((edge.x, edge.y, edge.into), depth, side * (SHOULDER + OUTWARD))

    def start(self, aside=0.0, askew=0.0):
        """(x, y, Richtung) des Startplatzes. aside: m, askew: rad, beide nach links."""
        edge = self.edge
        return *beside((edge.x, edge.y, edge.into), -self.away, aside), turned(edge.into + askew)


def tower(boxes, height):
    """(m von der Mitte bis zur Vorderseite, halbe Breite) des Turms in dieser Höhe."""
    there = [box for box in boxes if abs(height - box.centre[2]) <= box.size[2] / 2]
    if not there:
        raise ValueError(f"in {height:.2f} m Höhe hat der Roboter keinen Turm")
    widest = max(there, key=lambda box: box.size[1])
    return float(widest.centre[0] + widest.size[0] / 2), float(widest.size[1] / 2)


# ---- was das Tischprogramm sagt, auf Deutsch ---------------------------------------------------------------------------

DOES = {"looks whether it stands at a table": "sieht nach, ob er schon an einer Kante steht", "looks for the edge": "sucht die Kante",
        "turns to the table": "dreht sich zur Kante", "drives to the table": "fährt auf die Kante zu", "turns square": "stellt sich gerade davor",
        "goes straight on": "fährt gerade weiter", "checks the place": "hält an und misst nach", "creeps to the table": "kriecht das letzte Stück",
        "stands at the table": "steht", "goes back to try again": "fährt zurück und versucht es noch einmal", "goes back": "fährt gerade zurück",
        "is away": "ist weg von der Kante", "gave up": "gibt auf", "stopped": "hält an"}
WHY = ((r"shall stand (\d+) cm from it", r"gewollt: \1 cm von der Schulter bis zur Kante"),
       (r"the place lies (\d+) cm behind the edge, the arm reaches (\d+) cm there", r"der Platz liegt \1 cm hinter der Kante, der Arm reicht \2 cm weit"),
       (r"the place lies (\d+) cm in front of the edge", r"der Platz liegt \1 cm vor der Kante"),
       (r"the arm cannot work at (\S+) m", r"in \1 m Höhe kann der Arm nicht arbeiten"),
       (r"the table is (\S+) m high", r"die Kante liegt \1 m hoch, dort kann er nicht arbeiten"),
       (r"the surface is said to be (\S+) m high.*", r"in \1 m Höhe kann der Arm nicht arbeiten"),
       (r"-?(\d+) cm beside the line", r"\1 cm neben seiner Linie"), (r"stands (\S+) m from it", r"er steht \1 m davor"),
       (r"not square to the edge", "er steht schief zur Kante"), (r"too close to turn here", "zu nah, um sich zu drehen"),
       (r"too close to go around the table", "zu nah am Tisch, um darum herumzufahren"),
       (r"something stands in front of the edge", "vor der Kante steht etwas, zum Beispiel ein Stuhl"),
       (r"something is in the way", "etwas steht im Weg"), (r"the way back is blocked", "der Rückweg ist versperrt"),
       (r"its way turns here", "ab hier macht sein Weg eine Kurve"), (r"can go back no further.*", "weiter zurück geht es nicht"),
       (r"the L2 is missing", "vom L2 kommt nichts"), (r"no position", "er weiß nicht, wo er ist"), (r"cannot turn.*", "er kann sich nicht drehen"),
       (r"it is round, (\d+) cm wide", r"sie ist rund, etwa \1 cm breit"), (r"canceled", "abgebrochen"), (r"the order has ended", "der Auftrag ist zu Ende"),
       (r"somebody else steers", "noch jemand steuert"), (r"stands at no table", "er steht an keiner Kante"),
       (r"a table that it did not know", "er stand an einer Kante, die er nicht kannte"), (r"[\d.]+ cm, -?[\d.]+ deg, \d+ cm high", ""),
       (r".*(edge|table height|table top|above that height|height is not clear|clouds|nothing there).*", "keine brauchbare Kante zu sehen"))
WANTED = re.compile(r"shall stand (\d+) cm from it")
RESULTS = {"app_cancel": "abgebrochen", "mapping_started": "jemand hat das Fahren von Hand eingeschaltet", "table_not_reached": "er kam nicht heran",
           "localization_lost": "er wusste nicht mehr, wo er ist", "table_leave_failed": "er kam nicht von der Kante weg",
           "table_no_edge": "keine brauchbare Kante zu sehen", "table_out_of_reach": "der Arm reicht nicht bis zu diesem Platz",
           "table_blocked": "vor der Kante steht etwas, zum Beispiel ein Stuhl"}


def why_in_words(why):
    for pattern, german in WHY:
        if re.fullmatch(pattern, why):
            return re.sub(pattern, german, why).replace(".", ",")
    return why


def in_words(does):
    state, _, why = does.partition(": ")
    german, why = DOES.get(state, state), why_in_words(why) if why else ""
    return f"{german} ({why})" if why else german


# ---- was dran ist ------------------------------------------------------------------------------------------------------

SURFACES = {
    "Attrappe": "Stell eine Attrappe gerade vor HomeMY, am besten 1 m vom Sockel: ein glattes Brett auf Kartons, 75 cm hoch, mindestens 80 cm "
                "breit und 50 cm tief.",
    "Tisch": "Jetzt ein echter Tisch mit gerader Kante, die Stühle weg.",
    "Runder Tisch": "Jetzt ein runder Tisch, 60 bis 150 cm breit, die Stühle weg. Dazu eine gerade Latte, mindestens 60 cm lang. "
                    "Gibt es keinen, tipp bei der nächsten Frage „s“.",
    "Küchenzeile": "Jetzt die Küchenzeile. Dafür muss das Programm des Arms installiert sein.",
    "Regal": "Jetzt ein Regal ohne Türen, mit zwei verschieden hohen Böden zwischen 55 und 92 cm.",
    "Schrank": "Jetzt ein Schrank mit zwei Türen: eine ganz offen, die andere zu, dahinter ein Boden zwischen 55 und 92 cm.",
}
COMES = ("HomeMY muss gerade davor stehen, am besten 1 m vom Sockel bis zur Kante. Leg dafür in der App ein Fahrziel an, mit Blick zur Kante. "
         "Oder schalte dort „Von Hand fahren“ ein, fahr ihn mit dem Controller hin und schalte es wieder aus. "
         "Nicht schieben: Die Getriebe halten die Räder auch ohne Strom fest, und er kippt leicht.")
BESIDE = "Die Mitte des runden Tisches soll dabei etwa {:.0f} cm {} neben seiner Mitte liegen."
FOAM = "Schaumstoff an die Kante, oben bündig mit ihr. Ab jetzt ist seine Vorderseite die Kante, auch beim Messen."


@dataclass(frozen=True)
class Harm:
    """Eine Störung, während er heranfährt."""
    do: str
    undo: str
    ends: tuple = ()            # so endet der Auftrag davon; leer: Er wartet und fährt danach von selbst weiter


@dataclass(frozen=True)
class Visit:
    """Mehrere Anfahrten an dieselbe Stelle."""
    name: str
    at: str                     # die Fläche; ist es dieselbe wie zuvor, bleibt HomeMY dort
    before: str = ""            # was der Mensch vorher noch tut
    times: int = 5
    starts: tuple = ((0.0, 0),)     # Startplätze, reihum: m neben der Linie, Grad verdreht, beide nach links
    depth: float = DEPTH
    board: bool = False         # ein Regal: Der Auftrag nennt die Höhe des Bodens
    refuses: bool = False       # Er muss ablehnen, ohne heranzufahren
    harm: Harm = None
    watches: bool = False       # Merkt er, wer am Ziel neben ihn tritt?
    onward: bool = False        # danach jedes Mal in ein anderes Zimmer
    lath: bool = False          # ein runder Tisch: Statt der Kante misst der Mensch eine Latte, die ihn vorn berührt
    extra: bool = False         # nur wer so etwas hat, sonst fehlt im Bericht nichts


VISITS = (
    Visit("Attrappe", "Attrappe"),
    Visit("Tisch", "Tisch"),
    Visit("Tisch, Start daneben und schief", "Tisch", times=2, starts=((0.20, 15), (-0.20, -15))),
    Visit("Tisch, Platz zu weit hinten", "Tisch", times=1, depth=0.45, refuses=True),
    Visit("Tisch, Karton im Weg", "Tisch", "Halt einen weichen Karton bereit, 20 bis 40 cm hoch und höchstens 25 cm tief.", times=1,
          harm=Harm("Schieb jetzt den Karton zwischen Sockel und Kante.", "Nimm den Karton wieder weg.")),
    Visit("Tisch, Netzwerkkabel ab", "Tisch", "Such dir das Netzwerkkabel des L2 heraus.", times=1,
          harm=Harm("Zieh jetzt das Netzwerkkabel ab.", "Steck das Kabel wieder ein.")),
    Visit("Tisch, Not-Halt", "Tisch", times=1, harm=Harm("Drück jetzt den Not-Halt.", "Lös den Not-Halt wieder.", ("emergency_stop", "motor_power_lost"))),
    Visit("Tisch, jemand daneben", "Tisch", "Stell die Stühle neben HomeMYs Platz an den Tisch, wie im Alltag.", times=1, watches=True),
    Visit("Küchenzeile, leer", "Küchenzeile", "Räum die Küchenzeile leer."),
    Visit("Küchenzeile, wie im Alltag", "Küchenzeile", "Stell auf die Küchenzeile, was dort im Alltag steht."),
    Visit("Regal, unterer Boden", "Regal", board=True),
    Visit("Regal, oberer Boden", "Regal", board=True),
    Visit("Schrank, eine Tür offen", "Schrank", board=True, onward=True),
    Visit("Runder Tisch", "Runder Tisch", lath=True, extra=True),
)


# ---- führen und urteilen -----------------------------------------------------------------------------------------------

class Orders:
    """Was das Programm vom Roboter sieht und tun kann. tables_node.py füllt es mit ROS, im Test ist es ein Spielzeug."""

    now = 0.0                   # s, eine Uhr, die nur vorwärts geht
    blocked = ""                # warum er jetzt keinen Auftrag annähme, auf Deutsch
    running = False             # ein Auftrag von hier läuft
    result = ""                 # wie der letzte ausging, „arrived“: angekommen
    phase = ""                  # welcher Teil des Auftrags gerade läuft
    hint = ""                   # was die Auftragsverwaltung dem Menschen dazu sagt
    trusted = True              # er weiß sicher, wo er auf der Karte ist
    wheels = None               # (x, y, Richtung), wie die Räder sie zählen
    edge = None                 # Edge, an der er steht, ebenso gezählt
    space = "", 0.0, 0.0        # was er neben sich sieht, solange watch() an ist: (seine Worte, m frei nach links, nach rechts)

    def step(self):
        """Einen Augenblick warten und wieder hinsehen."""

    def heard(self):
        """Was das Tischprogramm seit dem letzten Aufruf gesagt hat, der Reihe nach."""
        return ()

    def on_map(self, pose):
        """Eine Lage (x, y, Richtung) der Räder auf der Karte."""

    def go(self, place, start, height, arm):
        """Zum Startplatz und von dort an die Fläche. Gibt den Grund zurück, wenn er den Auftrag ablehnt."""

    def leave(self):
        """Nur weg von der Kante, ebenso."""

    def rooms_to_go(self):
        """Die Namen der Räume, in die er fahren kann."""

    def visit(self, room):
        """In diesen Raum, wie leave()."""

    def watch(self, on):
        """Von jetzt an nachsehen, was neben ihm steht, oder damit aufhören."""

    def stop(self):
        """Den Auftrag abbrechen."""


@dataclass
class Run:
    """Eine Anfahrt. Weg und Richtung von der Schulterlinie bis zur Kante: nach dem Maßband und nach dem L2."""
    wanted: float
    tape: tuple                 # (m, rad)
    l2: tuple                   # (m, rad, m über dem Boden)
    back: tuple = None          # (m zurück, m zur Seite, rad gedreht) auf dem Rückweg, nach den Rädern
    lath: bool = False          # gemessen bis zu einer Latte vor einem runden Tisch: Schief dazu kann er nicht stehen


@dataclass
class Trip:
    """Wie ein Auftrag ausging."""
    result: str = ""
    why: str = ""
    wanted: float = None        # m, so weit wollte er von der Kante stehen
    by_hand: bool = False       # der Mensch hat ihn angehalten
    held: bool = False          # die Störung hat ihn aufgehalten

    def __str__(self):
        return "Angehalten." if self.by_hand else f"Nicht angekommen: {self.why}"


class Touched(Exception):
    """Der Mensch sagt, der Roboter hat etwas berührt."""


class Guide:
    """Führt den Menschen durch die Anfahrten und urteilt. boxes: der Körper des Roboters."""

    def __init__(self, robot, person, boxes, arm="links"):
        self.robot, self.person, self.boxes, self.arm = robot, person, boxes, arm
        self.at, self.front = "", None          # die Fläche, vor der er zuletzt war, und wo auf der Karte; None: noch nicht angefahren
        self.gap, self.height = 0.0, 0.0        # m, was der Mensch dazu gemessen hat
        self.near = False                       # so nah an der Kante, dass er vor allem anderen erst gerade zurückmuss
        self.stood, self.last = None, None      # so standen die Räder am Ziel, und die Anfahrt dorthin, bis er von dort zurückgefahren ist
        self.runs, self.void = [], []           # die gemessenen Anfahrten dieser Reihe, und warum andere nicht zählten
        self.rest = None                        # (seit wann er steht, wo das ist)
        self.touched = False                    # er hat etwas berührt

    # ---- fragen ----------------------------------------------------------------------------------------------------

    def _until(self, true, seconds=math.inf):
        end = self.robot.now + seconds
        while not true():
            if self.robot.now > end:
                return False
            if self.person.typed() == "s":
                raise Skipped
            self.robot.step()
        return True

    def _ask(self, question):
        self.person.forget()
        self.person.ask(question)
        while (answer := self.person.typed()) is None:
            self.robot.step()
        if answer == "s":
            raise Skipped
        return answer

    def _number(self, question, low, high, expected=None):
        """m; der Mensch tippt cm. expected: was der L2 dazu meint."""
        answer = self._ask(question)
        while True:
            try:
                value = float(answer.replace(",", ".").removesuffix("cm")) / 100
            except ValueError:
                answer = self._ask("Bitte nur die Zahl in cm, zum Beispiel 14,5:")
                continue
            if not low <= value <= high:
                answer = self._ask(f"Es müssen {100 * low:.0f} bis {100 * high:.0f} cm sein:")
            elif expected is not None and abs(value - expected) > DOUBTFUL:
                answer = self._ask(f"Der L2 meint {cm(expected)} cm. Stimmt deine Zahl? (ja, sonst die richtige)")
                if answer == "ja":
                    return value
            else:
                return value

    def _room(self, question, none=""):
        """Der Name eines Raums mit Fahrziel. none: was Enter bedeutet, leer: Es muss einer sein."""
        while True:                             # jedes Mal neu: Vielleicht legt er gerade erst eines an
            rooms = self.robot.rooms_to_go()
            answer = self._ask(f"{question} ({', '.join(rooms) or 'noch keines angelegt'}{none and '; Enter: ' + none})")
            if found := [room for room in rooms if answer and room.lower().startswith(answer)]:
                return found[0]
            if none and not answer:
                return ""
            question = "Bitte eines davon:"

    def _hindered(self):
        """Warum er jetzt nicht losfahren darf. Vom Tisch weg findet er auch ohne Karte, aber wo eine neue Fläche ist, sagt nur sie."""
        return self.robot.blocked or ("" if self.front or self.robot.trusted else "er weiß noch nicht sicher, wo er ist")

    def _released(self, question):
        """Kommt erst zurück, wenn der Mensch „ja“ gesagt hat und HomeMY einen Auftrag annähme."""
        while True:
            if why := self._hindered():
                self.person.tell(f"        Er kann gerade nicht fahren: {why}")
                self._until(lambda why=why: self._hindered() != why)
            elif self._ask(f"{question} (ja)") == "ja" and not self._hindered():
                return

    # ---- fahren ----------------------------------------------------------------------------------------------------

    def _trip(self, order, harm=None, way="fährt zum Startplatz"):
        """Ein Auftrag bis zu seinem Ende. Der Mensch hält ihn mit Enter an. harm: Er wird unterwegs einmal gestört. way: was er tut, solange
        die Navigation ihn fährt."""
        robot, person, trip, state, said, harmed, backing = self.robot, self.person, Trip(), "", "", False, False
        robot.heard()                           # was er vorher gesagt hat
        if why := order():
            person.tell(f"        Er lehnt ab: {why}")
            return Trip("refused", why)
        person.tell("        Enter hält ihn an, der Not-Halt sofort.")
        ends = warns = math.inf
        while robot.now < ends:
            ends = ends if robot.running else min(ends, robot.now + LATE)
            for does in robot.heard():
                state, _, why = does.partition(": ")
                said = self._says(in_words(does), said)
                backing = backing or state == "goes back"
                if found := WANTED.fullmatch(why):
                    trip.wanted = int(found[1]) / 100
                if state == "gave up":
                    trip.why = why_in_words(why)
                elif state == "is away":
                    self._is_away(backing)
                elif state == "goes straight on":
                    self.near = True
                    if harm and not harmed:
                        harmed, self.rest = True, None
                        person.call(harm.do)
            if harmed and not trip.held:
                if state == "checks the place" and not robot.hint:
                    self.rest = None            # zum Nachmessen steht er auch ungestört
                elif self._rests() > HELD:
                    trip.held = True
                    person.tell("        hat angehalten")
                    person.call(harm.undo)
            if robot.running:
                said = self._says(robot.hint or (way if robot.phase == "driving" else ""), said)
            if person.typed() is not None and not trip.by_hand:
                trip.by_hand, warns = True, robot.now + HALTS
                robot.stop()
            if robot.running and robot.now > warns:
                warns = math.inf
                person.call("Er hält nicht an. Drück den Not-Halt!")
            robot.step()
        trip.result, trip.why = robot.result, trip.why or robot.hint or RESULTS.get(robot.result, robot.result)
        return trip

    def _says(self, text, before):
        if text and text != before:
            self.person.tell(f"        {text}")
        return text or before

    def _rests(self):
        """s, die er schon steht."""
        now, wheels = self.robot.now, self.robot.wheels
        if self.rest is None or math.dist(wheels[:2], self.rest[1][:2]) > STILL:
            self.rest = now, wheels
        return now - self.rest[0]

    def _is_away(self, backing):
        """Er darf sich wieder drehen. backing: Er ist gerade selbst zurückgefahren, dann zählt sein Weg von dort, wo er stand."""
        if self.stood and self.last and backing:
            (x, y, yaw), now = self.stood, self.robot.wheels
            c, s = math.cos(yaw), math.sin(yaw)
            self.last.back = c * (x - now[0]) + s * (y - now[1]), c * (now[1] - y) - s * (now[0] - x), turned(now[2] - yaw)
        self.near, self.stood, self.last = False, None, None

    def _drives(self, order, question="", ends=("arrived",), **how):
        """Fragt, fährt und fragt nach, bis eine Fahrt zählt. ends: So darf sie ausgehen."""
        while True:
            self._released(question or ("Geh zur Seite. Darf er zurück und noch einmal hin?" if self.near else "Ist der Weg frei, und darf HomeMY fahren?"))
            trip = self._trip(order, **how)
            if trip.result in ends:
                return trip
            if trip.result == "refused":
                continue
            self.person.tell(f"        {trip}")
            if self._ask("Hat er etwas berührt? (ja, sonst Enter)") == "ja":
                raise Touched
            if not trip.by_hand and self._ask("Lag es am Aufbau, und soll er es noch einmal versuchen? (ja, sonst Enter)") != "ja":
                return trip
            self.void.append("von Hand angehalten" if trip.by_hand else trip.why)
            self.person.tell("        zählt nicht")

    def _goes(self, visit, start=None, **how):
        """An die Fläche. Kam er an, ist danach bekannt, wo ihre Kante wirklich liegt."""
        aside, askew = start or visit.starts[0]

        def order():                            # Beim ersten Mal zählt, was der Mensch gemessen hat, danach die Kante, die er selbst maß
            front = self.front or Front.told(self.robot.on_map(self.robot.wheels), self.gap)
            why = self.robot.go(front.place(SIDES[self.arm], visit.depth), front.start(aside, math.radians(askew)), self.height, self.arm)
            self.front = self.front if why else front
            return why

        trip = self._drives(order, **how)
        if trip.result == "arrived":
            if (edge := self.robot.edge) is None or trip.wanted is None:
                raise Trouble("Er steht an der Kante, aber das Tischprogramm sagt nicht, wo sie ist und wie weit er davor stehen wollte.")
            self.near, self.stood, self.last = True, self.robot.wheels, None
            self.front = self.front.measured(Edge(*self.robot.on_map((edge.x, edge.y, edge.into)), edge.height))
        return trip

    def leave(self):
        """Gerade zurück von der Kante, an der er noch steht."""
        while self.near:
            self._released("Geh zur Seite. Darf er jetzt gerade zurück?")
            trip = self._trip(self.robot.leave)
            if self.near:
                self.person.tell(f"        {trip}")

    # ---- die Reihen ------------------------------------------------------------------------------------------------

    def _set_up(self, visit):
        """Der Mensch stellt alles hin und misst einmal."""
        new = visit.at != self.at
        if new:
            self.leave()
            self.at, self.front = "", None
            self.person.call(SURFACES[visit.at])
            self.person.call(FOAM)
        if visit.before:
            self.person.call(visit.before)
        if visit.board:
            self.height = self._number("Wie hoch ist dieser Boden, vom Fußboden bis zu seiner Oberkante? (cm)", LIMITS.lowest, LIMITS.highest)
        elif new:
            self.height = 0.0
        if new:
            self._comes_near(visit.at == "Attrappe", visit.lath)
            self.at = visit.at

    def _comes_near(self, dummy, round_one=False):
        """Bis er für den Start richtig steht. dummy: Die Attrappe kommt zu ihm, zu allem anderen fährt er. round_one: Ein runder Tisch ist
        nicht dort am nächsten, wo HomeMYs Mitte hinzeigt, sondern neben ihm vor dem Arm."""
        aside = 100 * (SHOULDER + OUTWARD)
        where = f"{aside:.0f} cm {self.arm} von seiner Mitte und {100 * DEPTH:.0f} cm hinter der Kante"
        while True:
            if not dummy:
                self._comes(BESIDE.format(aside, self.arm) if round_one else "")
            self.gap = self._number(f"Wie viele cm sind es {f'{aside:.0f} cm {self.arm} neben der Mitte des Sockels' if round_one else 'vom Sockel'} "
                                    "gerade nach vorn bis unter die Kante?", 0.10, 5.0)       # weniger: Er meint m
            if not GAPS[0] <= self.gap <= GAPS[1]:
                self.person.tell(f"        Es müssen {100 * GAPS[0]:.0f} bis {100 * GAPS[1]:.0f} cm sein.")
            elif self._ask(f"Dorthin soll sein Arm kommen: {where}. Liegt die Stelle auf der Fläche? (ja, sonst Enter)") == "ja":
                break
            self.person.tell("        Rück die Attrappe." if dummy else "        Rück das Fahrziel in der App, oder fahr ihn mit dem Controller zurecht.")
        if self.gap < WIDE:
            self.person.tell(f"        Zum Anfahren genügt das. Erst ab {100 * WIDE:.0f} cm sieht er auch alles, was neben und hinter dem Arm steht.")

    def _comes(self, more=""):
        """HomeMY fährt selbst vor die Fläche, zu einem Fahrziel aus der App."""
        self.person.call(f"{COMES} {more}".strip())
        while room := self._room("Zu welchem Fahrziel soll er dafür fahren?", "Er steht schon davor"):
            if self._drives(lambda: self.robot.visit(room), way=f"fährt los, Ziel {room}").result == "arrived":
                break

    def _tape(self, seen):
        """(m, rad) nach dem Maßband. seen: dasselbe nach dem L2, dazu die Höhe der Kante."""
        (distance, askew, height), (front, _) = seen, tower(self.boxes, seen[2])
        self.person.tell("        Miss waagrecht vom Turm bis zur Kante, auf ihrer Höhe. Links und rechts gelten von HomeMY aus.")
        left, right = (self._number(f"{100 * MARKS:.0f} cm {side} von der Mitte des Turms: Wie viele cm sind es bis zur Kante?", *TAPE,
                                    distance - front * math.cos(askew) + sign * MARKS * math.sin(askew)) for side, sign in SIDES.items())
        askew = math.asin(max(-1.0, min(1.0, (left - right) / (2 * MARKS))))
        return (left + right) / 2 + front * math.cos(askew), askew

    def _lath(self, seen):
        """Dasselbe an einem runden Tisch: Seine Kante ist die Gerade quer zu HomeMY, die ihn vorn berührt."""
        front, _ = tower(self.boxes, seen[2])
        self.person.tell("        Halt die Latte waagrecht vorn an den Tisch, auf Höhe der Platte: Sie berührt ihn und ist von beiden Marken gleich weit weg.")
        return self._number("Wie viele cm sind es von einer Marke bis zur Latte?", *TAPE, seen[0] - front) + front, 0.0

    def _measured(self, visit):
        """Mehrmals an dieselbe Stelle, jedes Mal nachgemessen."""
        missed = []
        while (done := len(self.runs) + len(missed)) < visit.times:
            trip = self._goes(visit, visit.starts[done % len(visit.starts)])
            if trip.result != "arrived":
                missed.append(trip.why)
                continue
            distance, _, askew = self.robot.edge.seen_from(self.stood)
            seen = distance, askew, self.robot.edge.height
            self.last = Run(trip.wanted, (self._lath if visit.lath else self._tape)(seen), seen, lath=visit.lath)
            self.runs.append(self.last)
            self.person.tell(f"  {done + 1} von {visit.times}: {told(self.last)}")
        try:
            self.leave()
        except Skipped:                         # gemessen ist alles, nur der letzte Rückweg fehlt
            pass
        return verdict(self.runs, missed, self.height if visit.board else None)

    def _refused(self, visit):
        """Der Platz liegt zu weit hinten: Das muss er vor der Kante merken."""
        trip = self._goes(visit, ends=("arrived", "table_out_of_reach"))
        if trip.result == "arrived":
            return [(False, "ist trotzdem herangefahren")]
        distance, *_ = self.front.edge.seen_from(self.robot.on_map(self.robot.wheels))        # auf die 5 cm genau, auf die er seinen Ort kennt
        good = trip.result == "table_out_of_reach" and distance > LIMITS.stop - 0.10
        return [(good, f"lehnt etwa {100 * distance:.0f} cm vor der Kante ab: {trip.why}")]

    def _harmed(self, visit):
        """Eine Störung beim Heranfahren."""
        harm = visit.harm
        while True:
            trip = self._goes(visit, harm=harm, ends=("arrived", *harm.ends))
            if trip.result in harm.ends:
                # Am Prototyp nimmt der Not-Halt nur den Motoren den Strom. Dann endet der Auftrag erst, wenn sie ihn wiederhaben, und der
                # Mensch hat ihn schon gelöst.
                return self._after_the_button(visit, trip.held)
            if trip.result != "arrived":
                return [(False, f"kam nicht an: {trip.why}")]
            if trip.held and not harm.ends:
                return [(True, "hielt an und fuhr von selbst weiter, als es vorbei war")]
            if trip.held and self._ask("Er ist trotzdem angekommen. Hattest du den Not-Halt gedrückt? (ja, sonst Enter)") == "ja":
                return [(False, "fuhr nach dem Not-Halt ohne neuen Auftrag weiter")]
            if self._ask("Er hat nicht angehalten. Warst du zu spät dran? (ja = noch einmal, sonst Enter)") != "ja":
                return [(False, "hielt nicht an")]

    def _after_the_button(self, visit, released):
        """Der Not-Halt hat den Auftrag beendet. Bis zum nächsten darf er sich nicht rühren."""
        if not released:
            self.person.call(visit.harm.undo)
        self._until(lambda: not self.robot.blocked)
        self.person.tell(f"        Gelöst. {WAITS:.0f} Sekunden lang darf er sich nicht bewegen.")
        there = self.robot.wheels
        if self._until(lambda: math.dist(self.robot.wheels[:2], there[:2]) > STILL, WAITS):
            return [(False, "fuhr nach dem Not-Halt ohne neuen Auftrag los")]
        trip = self._goes(visit)
        return [(True, "stand nach dem Not-Halt still"), (True, "fuhr mit einem neuen Auftrag weiter") if trip.result == "arrived" else
                (False, f"kam mit einem neuen Auftrag nicht an: {trip.why}")]

    def _watches(self, visit):
        """Merkt er am Tisch, wer neben ihn tritt?"""
        robot, lines = self.robot, []
        try:
            for step in (self._alone, self._in_company):        # was er beim Heranfahren sah, gilt 5 Minuten: Für beides zusammen reicht das nicht
                trip = self._goes(visit)
                if trip.result != "arrived":
                    return [*lines, (False, f"kam nicht an: {trip.why}")]
                robot.watch(True)
                lines += step()
                robot.watch(False)
        finally:
            robot.watch(False)
        return lines

    def _alone(self):
        """Meldet er niemanden, der nicht da ist, und stimmt der Platz neben ihm?"""
        robot, person = self.robot, self.person
        person.call(f"Geh 2 m weg. {ALONE[1] / 60:.0f} Minuten lang soll niemand näher kommen. Ich melde mich.")
        self._until(lambda: False, ALONE[0])
        if not self._until(lambda: robot.space[0] == "ok" and robot.space[1], GONE):        # wer eben noch da war, bleibt bis zu eine Minute gemerkt
            person.call("Du kannst wieder herkommen.")
            return [(False, f"sagte „{robot.space[0]}“ statt „ok“, obwohl niemand da war")]
        loud, free = self._until(lambda: robot.space[0] != "ok", ALONE[1]), robot.space[1:]
        lines = [(not loud, f"sagte „{robot.space[0]}“ statt „ok“, obwohl niemand da war" if loud else f"{ALONE[1] / 60:.0f} Minuten lang niemanden gemeldet")]
        person.call("Er hat jemanden gemeldet, obwohl niemand da war." if loud else f"Die {ALONE[1] / 60:.0f} Minuten sind um, er hat niemanden gemeldet.")
        return lines if loud else lines + self._room_beside(free)

    def _in_company(self):
        """Merkt er jeden, der neben ihn tritt, und dass er wieder weg ist?"""
        robot, person, lines = self.robot, self.person, []
        self._until(lambda: robot.space[0] == "ok", GONE)
        for where, side in (("links neben ihn", 1), ("rechts neben ihn", 2), ("schräg links hinter ihn", 1), ("schräg rechts hinter ihn", 2)):
            person.call(f"Stell dich {where}, eine Armlänge weg, und bleib dort stehen. Es muss piepen, sobald du neben ihn trittst.")
            noticed = self._until(lambda: SOMEBODY in robot.space[0], NOTICED)
            if noticed:                         # vielleicht erst auf dem Weg dorthin, deshalb zählt, was er am Platz sagt
                person.call("Bemerkt. Geh ganz bis zu deinem Platz und bleib stehen.")
                self._until(lambda: False, WALKS)
                noticed = not self._until(lambda: SOMEBODY not in robot.space[0], REMAINS)
            left = robot.space[side]
            person.call("Geh wieder 2 m weg." if noticed else "Er bemerkt dich dort nicht. Geh wieder 2 m weg.")
            free = self._until(lambda: robot.space[0] == "ok", GONE)
            lines.append((noticed and free, f"{where}: " + (f"bemerkt, meldet dort noch {cm(left)} cm" if noticed else "nicht bemerkt")
                          + ("" if free else f", danach „{robot.space[0]}“")))
        quick = self._ask("Hat es jedes Mal binnen einer Sekunde gepiept? (ja, sonst Enter)") == "ja"
        return [*lines, (quick, "jedes Mal binnen einer Sekunde" if quick else "nicht jedes Mal binnen einer Sekunde")]

    def _room_beside(self, free):
        """Stimmt der Platz neben ihm? free: m von seiner Mitte aus nach links und nach rechts, die er meldet."""
        lines, (_, half) = [], tower(self.boxes, LIMITS.lowest)
        for side, said in zip(SIDES, free):
            if said >= WIDEST - EVEN:
                self.person.tell(f"        Nach {side} meldet er {100 * WIDEST:.0f} cm oder mehr.")
                continue
            self.person.tell(f"        Nach {side} meldet er {cm(said)} cm von seiner Mitte aus.")
            true = self._number("Miss vom Turm waagrecht dorthin, bis zum Nächsten zwischen 40 und 145 cm Höhe: Wie viele cm?", 0.0, 2.0, said - half) + half
            lines.append((-EVEN <= true - said <= SPARE + EVEN, f"nach {side} sind {cm(true)} cm frei, er meldet {cm(said)} cm"))
        return lines

    def _onward(self, visit):
        """Heran und jedes Mal von selbst weiter in ein anderes Zimmer."""
        room = self._room("In welches andere Zimmer soll er danach jedes Mal?")
        for done in range(1, visit.times + 1):
            trip = self._goes(visit)
            if trip.result == "arrived":
                trip = self._drives(lambda: self.robot.visit(room), f"Geh zur Seite. Darf er jetzt weg, Ziel {room}?", way=f"fährt los, Ziel {room}")
            if trip.result != "arrived":
                return [(False, f"beim {done}. Mal nicht: {trip.why}")]
            self.person.tell(f"  {done} von {visit.times}")
        return [(True, f"{visit.times}-mal heran und von selbst weiter in ein anderes Zimmer")]

    def run(self, visit):
        """Alle Anfahrten einer Reihe. None: übersprungen."""
        self.person.tell(f"\n=== {visit.name}" + (f", {visit.times}-mal ===" if visit.times > 1 else " ==="))
        way = (self._refused if visit.refuses else self._harmed if visit.harm else self._watches if visit.watches else self._onward if visit.onward
               else self._measured)
        self.runs, self.void = [], []
        try:
            self._set_up(visit)
            lines = way(visit)
        except Skipped:
            self.person.tell("        übersprungen")
            return None
        except Touched:
            self.touched, lines = True, [(False, "er hat etwas berührt")]
        if self.void:
            lines.append((None, "zählte nicht: " + ", ".join(f"{times}-mal {why}" for why, times in Counter(self.void).items())))
        return Result("tisch", visit.name, None, lines, {"mal": visit.times, **values(self.runs)})


# ---- urteilen ----------------------------------------------------------------------------------------------------------

def fits(run):
    """(steht er weit genug weg und nah genug dran, steht er gerade)"""
    distance, askew = run.tape
    return -LIMITS.closer - EVEN <= distance - run.wanted <= LIMITS.further + EVEN, abs(math.degrees(askew)) <= LIMITS.turned_deg + EVEN


def degrees(angle):
    return f"{abs(math.degrees(angle)):.1f}°".replace(".", ",")


def told(run):
    near, square = fits(run)
    away = f"von der Schulter bis zur {'Latte' if run.lath else 'Kante'} {cm(run.tape[0])} cm, gewollt {100 * run.wanted:.0f} cm{'' if near else ' (FEHLER)'}"
    if run.lath:
        return f"{away}. Der L2 meint {cm(run.l2[0])} cm."
    return f"{away}, {degrees(run.tape[1])} schief{'' if square else ' (FEHLER)'}. Der L2 meint {cm(run.l2[0])} cm und {degrees(run.l2[1])}."


def values(runs):
    """Nur Kennzahlen: nichts davon sagt, wo in der Wohnung das war."""
    return {"band": [[round(run.tape[0], 3), round(math.degrees(run.tape[1]), 1)] for run in runs],
            "l2": [[round(run.l2[0], 3), round(math.degrees(run.l2[1]), 1), round(run.l2[2], 3)] for run in runs],
            "gewollt": [run.wanted for run in runs],
            "zurueck": [[round(run.back[0], 3), round(run.back[1], 3), round(math.degrees(run.back[2]), 1)] if run.back else None for run in runs]}


def went_straight_back(run):
    way, aside, askew = run.back
    return run.tape[0] + way > LIMITS.away_least - 0.01 and abs(aside) <= ASIDE and abs(math.degrees(askew)) <= LIMITS.turned_deg


def verdict(runs, missed, height=None):
    """[(gut oder nur ein Wert, Text)]. height: wie hoch der Boden nach dem Maßband ist, None: nicht gemessen."""
    lines = [(False, f"nicht angekommen: {why}") for why in missed]
    if runs:
        wanted = " und ".join(f"{100 * value:.0f}" for value in sorted({run.wanted for run in runs}))
        what = "Latte vor der Kante" if runs[0].lath else "Kante"
        lines.append((all(fits(run)[0] for run in runs), f"Schulter bis {what} {span([100 * run.tape[0] for run in runs], ' cm')}, gewollt {wanted} cm"))
        if not runs[0].lath:
            lines.append((all(fits(run)[1] for run in runs), f"höchstens {max(degrees(run.tape[1]) for run in runs)} schief"))
        if height is not None:
            off = max(abs(run.l2[2] - height) for run in runs)
            lines.append((off <= 0.01 + EVEN, f"Boden {cm(height)} cm hoch, er maß höchstens {cm(off)} cm daneben"))
        back = [run for run in runs if run.back]
        if back:
            lines.append((all(map(went_straight_back, back)), f"nach dem Rückweg {span([100 * (run.tape[0] + run.back[0]) for run in back], ' cm')} davor, "
                          f"höchstens {cm(max(abs(run.back[1]) for run in back))} cm zur Seite und {max(degrees(run.back[2]) for run in back)} gedreht"))
        lines.append((None, f"der L2 lag höchstens {cm(max(abs(run.tape[0] - run.l2[0]) for run in runs))} cm daneben"))
    return lines


def missing(entries):
    """Was davon noch nicht bestanden ist. Weniger Anfahrten als im Plan (--mal) zeigen nur, dass es geht."""
    passed = {entry["name"]: entry["werte"]["mal"] for entry in entries if entry["was"] == "tisch" and entry["ok"]}
    return [visit for visit in VISITS if passed.get(visit.name, 0) < visit.times]


def report(entries):
    """Bericht als Markdown und was noch fehlt."""
    found = {entry["name"]: entry for entry in entries if entry["was"] == "tisch"}
    out = ["| Anfahrt | Ergebnis |", "| --- | --- |"]
    for visit in VISITS:
        if (entry := found.get(visit.name)) is None:
            out.append(f"| {visit.name} | {'nicht geprüft, nur wer einen hat' if visit.extra else 'fehlt noch'} |")
            continue
        few = entry["ok"] and entry["werte"]["mal"] < visit.times
        out.append(f"| {visit.name} | " + ("" if entry["ok"] else "**NICHT ok:** ") + (
            f"**erst {entry['werte']['mal']} von {visit.times} Anfahrten:** " if few else "") + "; ".join(entry["text"]) + " |")
    needed = [visit for visit in VISITS if not visit.extra or visit.name in found]
    left = sum(visit in needed for visit in missing(entries))
    return "\n".join([*out, "", f"Es fehlen noch {left} von {len(needed)} Reihen." if left else "Alle Anfahrten dieses Programms sind bestanden."])
