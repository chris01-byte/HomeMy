"""Die ersten Anfahrten an Tisch, Küchenzeile und Regal (INBETRIEBNAHME.md, „Danach“). Hier steht ohne ROS, was dran ist, wohin
HomeMY soll und ob er richtig stand.

Der Mensch misst nur, wie weit die Kante vor dem Sockel ist. HomeMY fährt jedes Mal erst nach seinem „ja“, und Enter hält ihn an. Ob
er richtig stand, sagt das Maßband.
"""

import math
import re
from dataclasses import dataclass, replace

from .approach import OUTWARD, SHOULDER, ApproachLimits
from .faults import Skipped, Trouble, span
from .measure import Result
from .stops import cm
from .zones import FRONT

LIMITS = ApproachLimits()
SIDES = {"links": 1, "rechts": -1}
GAPS = 0.85, 1.10               # m vom Sockel bis zur Kante beim Start; näher sieht der L2 zu wenig von dem, was später neben den Schultern ist
DEPTH = 0.12                    # m hinter der Kante liegt der Platz, an den der Arm kommen soll; dort reicht er in jeder Höhe hin
TAPE = 0.03, 0.45               # m vom Turm bis zur Kante, mehr oder weniger kann es am Ziel nicht sein
DOUBTFUL = 0.04                 # m, um die Maßband und L2 auseinanderliegen, dann fragt das Programm nach
ASIDE = 0.02                    # m, die er auf dem geraden Rückweg höchstens zur Seite kommt
EVEN = 1e-9                     # genau 2 cm sind nicht mehr als 2 cm, auch wenn der Rechner sie anders rundet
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
    def told(cls, pose, gap, height=0.0):
        """Wie ein Mensch sie angibt: gerade vor dem Roboter, so viele m vor dem Sockel."""
        return cls(Edge(*beside(pose, FRONT + gap), pose[2], height), FRONT + gap)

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
    """(m von der Mitte bis zur Vorderseite, halbe Breite) des Turms in dieser Höhe. Von seinen vorderen Ecken aus misst der Mensch."""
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
       (r"the table is (\S+) m high", r"die Kante liegt \1 m hoch, dafür fehlt der Arm oder sein Programm"),
       (r"the surface is said to be (\S+) m high.*", r"in \1 m Höhe kann der Arm nicht arbeiten"),
       (r"-?(\d+) cm beside the line", r"\1 cm neben seiner Linie"), (r"stands (\S+) m from it", r"er steht \1 m davor"),
       (r"not square to the edge", "er steht schief zur Kante"), (r"too close to turn here", "zu nah, um sich zu drehen"),
       (r"something is in the way", "etwas steht im Weg"), (r"the way back is blocked", "der Rückweg ist versperrt"),
       (r"its way turns here", "ab hier macht sein Weg eine Kurve"), (r"can go back no further.*", "weiter zurück geht es nicht"),
       (r"the L2 is missing", "vom L2 kommt nichts"), (r"no position", "er weiß nicht, wo er ist"), (r"cannot turn.*", "er kann sich nicht drehen"),
       (r"the edge is round", "die Kante ist rund"), (r"canceled", "abgebrochen"), (r"the order has ended", "der Auftrag ist zu Ende"),
       (r"somebody else steers", "noch jemand steuert"), (r"stands at no table", "er steht an keiner Kante"),
       (r"a table that it did not know", "er stand an einer Kante, die er nicht kannte"), (r"[\d.]+ cm, -?[\d.]+ deg, \d+ cm high", ""),
       (r".*(edge|table height|table top|above that height|height is not clear|clouds|nothing there).*", "keine brauchbare Kante zu sehen"))
WANTED = re.compile(r"shall stand (\d+) cm from it")
RESULTS = {"app_cancel": "in der App abgebrochen", "mapping_started": "der Kartiermodus wurde eingeschaltet", "table_not_reached": "er kam nicht heran",
           "localization_lost": "er wusste nicht mehr, wo er ist", "table_leave_failed": "er kam nicht von der Kante weg",
           "table_no_edge": "keine brauchbare Kante zu sehen", "table_out_of_reach": "der Arm reicht nicht bis zu diesem Platz"}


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
    "Attrappe": "Attrappe hinstellen: ein glattes Brett auf Kartons, 75 cm hoch, mindestens 80 cm breit und 50 cm tief.",
    "Tisch": "Jetzt ein echter Tisch mit gerader Kante. Schaumstoff an die Kante, die Stühle weg.",
    "Küchenzeile": "Jetzt die Küchenzeile, Schaumstoff an die Kante. Dafür muss das Programm des Arms installiert sein.",
    "Regal": "Jetzt ein Regal ohne Türen, mit zwei verschieden hohen Böden zwischen 55 und 92 cm. Schaumstoff an beide Kanten.",
}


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


VISITS = (
    Visit("Attrappe", "Attrappe"),
    Visit("Tisch", "Tisch"),
    Visit("Tisch, Start daneben und schief", "Tisch", times=2, starts=((0.20, 15), (-0.20, -15))),
    Visit("Tisch, Platz zu weit hinten", "Tisch", times=1, depth=0.45, refuses=True),
    Visit("Küchenzeile, leer", "Küchenzeile", "Räum die Küchenzeile leer."),
    Visit("Küchenzeile, wie im Alltag", "Küchenzeile", "Stell auf die Küchenzeile, was dort im Alltag steht."),
    Visit("Regal, unterer Boden", "Regal", board=True),
    Visit("Regal, oberer Boden", "Regal", board=True),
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
    wheels = None               # (x, y, Richtung), wie die Räder sie zählen
    edge = None                 # Edge, an der er steht, ebenso gezählt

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

    def stop(self):
        """Den Auftrag abbrechen."""


@dataclass
class Run:
    """Eine Anfahrt. Weg und Richtung von der Schulterlinie bis zur Kante: nach dem Maßband und nach dem L2."""
    wanted: float
    tape: tuple                 # (m, rad)
    l2: tuple                   # (m, rad, m über dem Boden)
    back: tuple = None          # (m zurück, m zur Seite, rad gedreht) auf dem Rückweg, nach den Rädern


@dataclass
class Trip:
    """Wie ein Auftrag ausging."""
    result: str = ""
    why: str = ""
    wanted: float = None        # m, so weit wollte er von der Kante stehen
    back: tuple = None
    by_hand: bool = False       # der Mensch hat ihn angehalten


class Touched(Exception):
    """Der Mensch sagt, der Roboter hat etwas berührt."""


class Guide:
    """Führt den Menschen durch die Anfahrten und urteilt. boxes: der Körper des Roboters."""

    def __init__(self, robot, person, boxes, arm="links"):
        self.robot, self.person, self.boxes, self.arm = robot, person, boxes, arm
        self.at, self.front = "", None          # die Fläche, vor der er zuletzt war, und wo auf der Karte; None: noch nicht angefahren
        self.gap, self.height = 0.0, 0.0        # m, was der Mensch dazu gemessen hat
        self.stood = None                       # so standen die Räder am Ziel, bis er von dort zurückgefahren ist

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

    def _released(self, question):
        """Kommt erst zurück, wenn der Mensch „ja“ gesagt hat und HomeMY einen Auftrag annähme."""
        while True:
            if why := self.robot.blocked:
                self.person.tell(f"        Er kann gerade nicht fahren: {why}")
                self._until(lambda why=why: self.robot.blocked != why)
            elif self._ask(f"{question} (ja)") == "ja":
                return

    # ---- fahren ----------------------------------------------------------------------------------------------------

    def _trip(self, order):
        """Ein Auftrag bis zu seinem Ende. Der Mensch hält ihn mit Enter an."""
        robot, person, trip, said = self.robot, self.person, Trip(), ""
        robot.heard()                           # was er vorher gesagt hat
        if why := order():
            person.tell(f"        Er lehnt ab: {why}")
            return Trip("refused", why)
        person.tell("        Enter hält ihn an, der Not-Halt sofort.")
        ends = math.inf
        while robot.now < ends:
            ends = ends if robot.running else min(ends, robot.now + LATE)
            for does in robot.heard():
                state, _, why = does.partition(": ")
                if found := WANTED.fullmatch(why):
                    trip.wanted = int(found[1]) / 100
                if state == "gave up":
                    trip.why = why_in_words(why)
                if state == "is away" and self.stood:
                    trip.back, self.stood = self._way_back(), None
                said = self._says(in_words(does), said)
            if robot.running:
                said = self._says(robot.hint or ("fährt zum Startplatz" if robot.phase == "driving" else ""), said)
            if person.typed() is not None and not trip.by_hand:
                trip.by_hand = True
                robot.stop()
            robot.step()
        trip.result, trip.why = robot.result, trip.why or robot.hint or RESULTS.get(robot.result, robot.result)
        return trip

    def _says(self, text, before):
        if text and text != before:
            self.person.tell(f"        {text}")
        return text or before

    def _way_back(self):
        (x, y, yaw), now = self.stood, self.robot.wheels
        c, s = math.cos(yaw), math.sin(yaw)
        return c * (x - now[0]) + s * (y - now[1]), c * (now[1] - y) - s * (now[0] - x), turned(now[2] - yaw)

    def _asks_whether_it_touched(self):
        if self._ask("Hat er etwas berührt? (ja, sonst Enter)") == "ja":
            raise Touched

    def _tape(self, seen):
        """(m, rad) nach dem Maßband. seen: dasselbe nach dem L2, dazu die Höhe der Kante."""
        (distance, askew, height), (front, half) = seen, tower(self.boxes, seen[2])
        self.person.tell("        Miss waagrecht vom Turm bis zur Kante, auf ihrer Höhe. Links und rechts gelten von HomeMY aus.")
        left, right = (self._number(f"Von seiner {side} vorderen Ecke: Wie viele cm?", *TAPE,
                                    distance - front * math.cos(askew) + sign * half * math.sin(askew))
                       for side, sign in (("linken", 1), ("rechten", -1)))
        askew = math.asin(max(-1.0, min(1.0, (left - right) / (2 * half))))
        return (left + right) / 2 + front * math.cos(askew), askew

    # ---- eine Reihe ------------------------------------------------------------------------------------------------

    def _set_up(self, visit):
        """Der Mensch stellt alles hin und misst einmal."""
        new = visit.at != self.at
        if new:
            self.at, self.front = "", None
            self.person.call(SURFACES[visit.at])
        if visit.before:
            self.person.call(visit.before)
        if visit.board:
            self.height = self._number("Wie hoch ist dieser Boden, vom Fußboden bis zu seiner Oberkante? (cm)", LIMITS.lowest, LIMITS.highest)
        elif new:
            self.height = 0.0
        if new:
            low, high = (f"{100 * gap:.0f}" for gap in GAPS)
            self.person.call(f"Stell HomeMY gerade davor, vom Sockel bis zur Kante {low} bis {high} cm. Bei gedrücktem Not-Halt lässt er sich schieben.")
            self.gap = self._number("Wie viele cm sind es vom Sockel gerade nach vorn bis unter die Kante?", *GAPS)
            self.at = visit.at

    def _aim(self, visit, start):
        """Wohin: (Platz, Startplatz, Höhe, Arm). Beim ersten Mal zählt, was der Mensch gemessen hat, danach die Kante, die er selbst maß."""
        self.front = self.front or Front.told(self.robot.on_map(self.robot.wheels), self.gap)
        aside, askew = start
        return self.front.place(SIDES[self.arm], visit.depth), self.front.start(aside, math.radians(askew)), self.height, self.arm

    def _one(self, visit, start, before):
        """Eine Anfahrt: ein Run, sonst der Grund, warum er nicht ankam. None: zählt nicht. before: der Run davor, dessen Rückweg jetzt kommt."""
        self._released("Geh zur Seite. Darf er zurück und noch einmal hin?" if before else "Ist der Weg frei, und darf HomeMY fahren?")
        trip = self._trip(lambda: self.robot.go(*self._aim(visit, start)))
        if before and trip.back:
            before.back = trip.back
        if trip.result == "arrived":
            if (edge := self.robot.edge) is None or trip.wanted is None:
                raise Trouble("Er steht an der Kante, aber das Tischprogramm sagt nicht, wo sie ist und wie weit er davor stehen wollte.")
            self.stood = self.robot.wheels
            distance, _, askew = edge.seen_from(self.stood)
            seen = distance, askew, edge.height
            self.front = self.front.measured(Edge(*self.robot.on_map((edge.x, edge.y, edge.into)), edge.height))
            return Run(trip.wanted, self._tape(seen), seen)
        if trip.result == "refused":
            return None
        self.person.tell(f"        {'Angehalten.' if trip.by_hand else 'Nicht angekommen: ' + trip.why}")
        self._asks_whether_it_touched()
        if trip.by_hand or self._ask("Lag es am Aufbau, und soll er es noch einmal versuchen? (ja, sonst Enter)") == "ja":
            self.person.tell("        zählt nicht")
            return None
        return trip.why

    def _refused(self, visit):
        """Der Platz liegt zu weit hinten: Das muss er vor der Kante merken. (gut, was geschah)"""
        while True:
            self._released("Ist der Weg frei, und darf HomeMY fahren?")
            trip = self._trip(lambda: self.robot.go(*self._aim(visit, visit.starts[0])))
            if trip.result not in ("refused", "arrived") and not trip.by_hand:
                distance, *_ = self.front.edge.seen_from(self.robot.on_map(self.robot.wheels))
                return trip.result == "table_out_of_reach" and distance > LIMITS.stop - 0.05, f"lehnt etwa {100 * distance:.0f} cm vor der Kante ab: {trip.why}"
            if trip.result == "arrived":
                self.stood = self.robot.wheels
                return False, "ist trotzdem herangefahren"
            if trip.by_hand:
                self._asks_whether_it_touched()

    def run(self, visit):
        """Alle Anfahrten einer Reihe. None: übersprungen."""
        person, runs, missed = self.person, [], []
        person.tell(f"\n=== {visit.name}" + (f", {visit.times}-mal ===" if visit.times > 1 else " ==="))
        try:
            self._set_up(visit)
            if visit.refuses:
                return Result("tisch", visit.name, None, [self._refused(visit)])
            while (done := len(runs) + len(missed)) < visit.times:
                found = self._one(visit, visit.starts[done % len(visit.starts)], runs[-1] if runs and self.stood else None)
                if isinstance(found, Run):
                    runs.append(found)
                    person.tell(f"  {done + 1} von {visit.times}: {told(found)}")
                elif found:
                    missed.append(found)
            while self.stood:
                self._released("Geh zur Seite. Darf er jetzt gerade zurück?")
                trip = self._trip(self.robot.leave)
                runs[-1].back = trip.back
                if not trip.back:
                    person.tell(f"        Er kam nicht weg: {trip.why}")
        except Skipped:
            if len(runs) + len(missed) < visit.times:
                person.tell("        übersprungen")
                return None
        except Touched:
            return Result("tisch", visit.name, None, [(False, "er hat etwas berührt")], values(runs))
        return verdict(visit.name, runs, missed, self.height if visit.board else None)


# ---- urteilen ----------------------------------------------------------------------------------------------------------

def fits(run):
    """(steht er weit genug weg und nah genug dran, steht er gerade)"""
    distance, askew = run.tape
    return -LIMITS.closer - EVEN <= distance - run.wanted <= LIMITS.further + EVEN, abs(math.degrees(askew)) <= LIMITS.turned_deg + EVEN


def degrees(angle):
    return f"{abs(math.degrees(angle)):.1f}°".replace(".", ",")


def told(run):
    near, square = fits(run)
    return (f"von der Schulter bis zur Kante {cm(run.tape[0])} cm, gewollt {100 * run.wanted:.0f} cm{'' if near else ' (FEHLER)'}, "
            f"{degrees(run.tape[1])} schief{'' if square else ' (FEHLER)'}. Der L2 meint {cm(run.l2[0])} cm und {degrees(run.l2[1])}.")


def values(runs):
    """Nur Kennzahlen: nichts davon sagt, wo in der Wohnung das war."""
    return {"band": [[round(run.tape[0], 3), round(math.degrees(run.tape[1]), 1)] for run in runs],
            "l2": [[round(run.l2[0], 3), round(math.degrees(run.l2[1]), 1), round(run.l2[2], 3)] for run in runs],
            "gewollt": [run.wanted for run in runs],
            "zurueck": [[round(run.back[0], 3), round(run.back[1], 3), round(math.degrees(run.back[2]), 1)] if run.back else None for run in runs]}


def went_straight_back(run):
    way, aside, askew = run.back
    return run.tape[0] + way > LIMITS.away_least - 0.01 and abs(aside) <= ASIDE and abs(math.degrees(askew)) <= LIMITS.turned_deg


def verdict(name, runs, missed, height=None):
    """height: wie hoch der Boden nach dem Maßband ist, None: nicht gemessen."""
    lines = [(False, f"nicht angekommen: {why}") for why in missed]
    if runs:
        wanted = " und ".join(f"{100 * value:.0f}" for value in sorted({run.wanted for run in runs}))
        lines += [(all(fits(run)[0] for run in runs), f"Schulter bis Kante {span([100 * run.tape[0] for run in runs], ' cm')}, gewollt {wanted} cm"),
                  (all(fits(run)[1] for run in runs), f"höchstens {max(degrees(run.tape[1]) for run in runs)} schief")]
        if height is not None:
            off = max(abs(run.l2[2] - height) for run in runs)
            lines.append((off <= 0.01 + EVEN, f"Boden {cm(height)} cm hoch, er maß höchstens {cm(off)} cm daneben"))
        back = [run for run in runs if run.back]
        if back:
            lines.append((all(map(went_straight_back, back)), f"nach dem Rückweg {span([100 * (run.tape[0] + run.back[0]) for run in back], ' cm')} davor, "
                          f"höchstens {cm(max(abs(run.back[1]) for run in back))} cm zur Seite und {max(degrees(run.back[2]) for run in back)} gedreht"))
        lines.append((None, f"der L2 lag höchstens {cm(max(abs(run.tape[0] - run.l2[0]) for run in runs))} cm daneben"))
    return Result("tisch", name, None, lines, values(runs))


def missing(entries):
    """Was davon noch nicht bestanden ist."""
    passed = {entry["name"] for entry in entries if entry["was"] == "tisch" and entry["ok"]}
    return [visit for visit in VISITS if visit.name not in passed]


def report(entries):
    """Bericht als Markdown und was noch fehlt."""
    found = {entry["name"]: entry for entry in entries if entry["was"] == "tisch"}
    out = ["| Anfahrt | Ergebnis |", "| --- | --- |"]
    for visit in VISITS:
        entry = found.get(visit.name)
        out.append(f"| {visit.name} | " + ("fehlt noch" if entry is None else ("" if entry["ok"] else "**NICHT ok:** ") + "; ".join(entry["text"])) + " |")
    left = len(missing(entries))
    return "\n".join([*out, "", f"Es fehlen noch {left} von {len(VISITS)} Reihen." if left else "Alle Anfahrten dieses Programms sind bestanden."])
