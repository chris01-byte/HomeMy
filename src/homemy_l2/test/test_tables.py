"""The guide for the first approaches to tables, with a robot that drives in its head and a person who does as told."""

import json
import math
from dataclasses import replace

import pytest
from conftest import BODY_MODEL
from test_approach import World, round_world
from test_approach import arm_rule as rule

from homemy_l2.approach import ApproachLimits, TableApproach
from homemy_l2.faults import Person
from homemy_l2.measure import load, save
from homemy_l2.robot_model import load_body
from homemy_l2.tables import MARKS, SIDES, VISITS, Edge, Front, Guide, Orders, Run, beside, in_words, missing, report, tower, turned, values, verdict

BOXES = load_body(BODY_MODEL).boxes
TABLE = Edge(2.0, 1.0, 0.7, 0.75)           # on the map
ORIGIN = 5.0, -3.0, 1.1                     # of the wheels' count, on the map
VISIT = {visit.name: visit for visit in VISITS}


class Toy(Orders):
    """stands: m further away than it wanted, and degrees askew; sees: m that the L2 is wrong; back: m aside and degrees on the way back.
    goes: what comes of the orders, one after the other, None: all is well. deaf: it does not stop for what is in the way, nor stay after the
    emergency stop. switch: that one only takes the power from the motors, as on the prototype."""

    def __init__(self, edge=TABLE, stands=(0.0, 0.0), sees=0.0, back=(0.0, 0.0), goes=(), wants=0.28, reach=0.25, deaf=False, switch=False):
        self.true, self.stands, self.sees, self.crooked, self.goes, self.wants, self.reach = edge, stands, sees, back, list(goes), wants, reach
        self.at, self.at_table, self.script, self.words, self.orders = (0.0, 0.0, 0.0), False, [], [], []
        self.deaf, self.switch, self.stuck, self.later, self.watching = deaf, switch, False, [], False

    @property
    def wheels(self):
        x, y, yaw = self.at
        c, s = math.cos(ORIGIN[2]), math.sin(ORIGIN[2])
        return c * (x - ORIGIN[0]) + s * (y - ORIGIN[1]), c * (y - ORIGIN[1]) - s * (x - ORIGIN[0]), yaw - ORIGIN[2]

    def on_map(self, pose):
        return *beside(ORIGIN, pose[0], pose[1]), turned(pose[2] + ORIGIN[2])

    def before(self, away, aside=0.0, askew=0.0):
        """The pose so far before the middle of the edge."""
        return *beside((self.true.x, self.true.y, self.true.into), -away, aside), self.true.into + math.radians(askew)

    def heard(self):
        words, self.words = self.words, []
        return words

    def rooms_to_go(self):
        return ["Küche", "Flur"]

    def watch(self, on):
        self.watching, self.space = on, ("ok", 0.80, 0.52)

    # An order is a list of (seconds, words at its end, where it is then), and what comes of it.
    def _order(self, order, ends, *script):
        if self.blocked:
            return self.blocked
        self.orders.append(order)
        back = [(0.4, "is away: stands at no table", None)]
        if self.at_table:
            _, aside, askew = self.true.seen_from(self.at)
            back = [(0.2, "goes back", None), (8.0, "is away", self.before(0.68, aside + self.crooked[0], math.degrees(askew) + self.crooked[1]))]
        self.running, self.edge, self.hint, self.at_table, self.script, self.ends = True, None, "", False, [*back, *script], ends

    def go(self, place, start, height, arm):
        depth, aside = (-value for value in self.true.seen_from((*place, 0.0))[:2])
        line, goes, (further, askew) = -aside - 0.31 * SIDES[arm], self.goes.pop(0) if self.goes else None, self.stands
        way = [(1.0, "phase driving", None), (9.0, "phase approaching_table", start), (0.1, "looks for the edge", None), (1.0, "goes straight on", None)]
        ends = "arrived"
        if goes == "blind":
            way, ends = [*way, (9.0, "gave up: no straight edge", None)], "table_no_edge"
        elif depth > self.reach + 0.09:
            said = f"the place lies {100 * depth:.0f} cm behind the edge, the arm reaches {100 * self.reach:.0f} cm there"
            way, ends = [*way, (3.0, "checks the place", self.before(0.50, line)), (0.5, "gave up: " + said, None)], "table_out_of_reach"
        else:
            way += [(3.0, "checks the place", self.before(0.50, line)), (0.5, f"creeps to the table: shall stand {100 * self.wants:.0f} cm from it", None),
                    (1e9 if goes == "waits" else 4.0, "stands at the table: 28.0 cm, 0.0 deg, 75 cm high", self.before(self.wants + further, line, askew))]
        return self._order((place, start, height, arm), ends, *way)

    def leave(self):
        return self._order("leave", "app_cancel")

    def visit(self, room):
        """The goal of the kitchen lies right before the edge."""
        return self._order(room, "navigation_failed:208" if self.goes and self.goes.pop(0) == "no way" else "arrived", (0.5, "phase driving", None),
                           (5.0, "phase arrived", self.before(1.20, 0.1, 2.0) if room == "Küche" else (9.0, 9.0, 0.0)))

    def stop(self, result="app_cancel"):
        self.running, self.result, self.script, self.stuck = False, result, [], False
        self.words.append("stopped: canceled")

    def step(self):
        self.now = round(self.now + 0.05, 6)
        assert self.now < 3600, "waits for ever"
        for at, do in [one for one in self.later if one[0] <= self.now]:
            self.later.remove((at, do))
            do()
        if not self.script or self.stuck:
            return
        left, words, to = self.script[0]
        if to:                                              # evenly, for the guide sees whether it stands
            (x, y, yaw), part = self.at, min(1.0, 0.05 / left)
            self.at = x + part * (to[0] - x), y + part * (to[1] - y), yaw + part * turned(to[2] - yaw)
        self.script[0] = left - 0.05, words, to
        if left > 0.051:
            return
        self.script.pop(0)
        if words.startswith("phase "):
            self.phase = words[6:]
        else:
            self.words.append(words)
        if words.startswith("stands"):
            x, y, _ = self.wheels
            into, away = self.true.into - ORIGIN[2], self.true.seen_from(self.at)[0] + self.sees
            self.at_table, self.edge = True, Edge(x + away * math.cos(into), y + away * math.sin(into), into, self.true.height)
        if not self.script:
            self.running, self.result = False, self.ends


class Helper(Person):
    """Puts the robot in front of the edge, measures as well as people do, and says yes. answers: others to questions with these words.
    slow: how long it needs to do what it is told, s."""

    def __init__(self, toy, gap=0.03, slow=1.0, **answers):
        self.toy, self.off, self.slow, self.answers, self.told, self.asked, self.line = toy, gap, slow, answers, [], [], None
        self.presses = []                                   # Enter as soon as these words are told

    def tell(self, text):
        self.told.append(text)
        if self.presses and self.presses[0] in text:
            self.presses.pop(0)
            self.line = ""

    def _then(self, seconds, **changes):
        self.toy.later.append((self.toy.now + seconds, lambda: vars(self.toy).update(changes)))

    def call(self, text):
        toy = self.toy
        self.told.append(text)
        if "gerade vor HomeMY" in text:
            toy.at, toy.at_table = toy.before(1.20, 0.1, 2.0), False
        elif "Schieb jetzt den Karton" in text or "Zieh jetzt das Netzwerkkabel" in text:
            order = len(toy.orders)
            toy.later.append((toy.now + self.slow, lambda: setattr(toy, "stuck", not toy.deaf and toy.running and len(toy.orders) == order)))
        elif "Nimm den Karton" in text or "Steck das Kabel" in text:
            self._then(3.0, stuck=False)
        elif "Drück jetzt den Not-Halt" in text:
            toy.later.append((toy.now + self.slow, self._press))
        elif "Lös den Not-Halt" in text:
            self._then(3.0, blocked="")
            if toy.switch:                                      # with the power comes the word that it was gone
                toy.later.append((toy.now + 4.0, lambda: None if toy.deaf else toy.stop("motor_power_lost")))
                self._then(4.0, stuck=False)
            elif toy.deaf:
                self._then(6.0, at=toy.before(0.30))
        elif "Stell dich" in text:
            self._then(4.0, space=("ok, but somebody has stepped beside the robot", 0.40, 0.52))
            if toy.deaf and "rechts neben" in text:             # it notices him only on his way there
                self._then(7.0, space=("ok", 0.80, 0.52))
        elif "Geh wieder" in text:
            self._then(4.0, space=("ok", 0.80, 0.52))

    def _press(self):
        """toy.switch: as on the prototype it only takes the power from the motors, and the order goes on."""
        toy = self.toy
        if toy.running and toy.switch:
            toy.stuck = True
        elif toy.running:
            toy.stop("emergency_stop")
            toy.blocked = "Not-Halt gedrückt"

    def ask(self, text):
        self.asked.append(text)
        assert len(self.asked) < 300, self.asked[-3:]
        for words, answers in self.answers.items():
            if words in text and answers:
                self.line = answers.pop(0)
                return
        front, _ = tower(BOXES, 0.75)
        away, _, askew = self.toy.true.seen_from(self.toy.at)
        mark = 0.10 if "10 cm links" in text else -0.10 if "10 cm rechts" in text else 0.0
        self.line = (f"{100 * (away - 0.20 + self.off):.0f}" if "gerade nach vorn" in text
                     else f"{100 * (away - front):.1f}" if "Latte" in text
                     else f"{100 * (away - front * math.cos(askew) + mark * math.sin(askew)):.1f}".replace(".", ",") if mark
                     else "36" if "Miss vom Turm waagrecht dorthin" in text                 # 53.5 cm beside its middle
                     else "62" if "Wie hoch" in text else "kü" if "Zu welchem Fahrziel" in text else "fl" if "Zimmer" in text or "Bitte eines davon" in text
                     else "ja" if "(ja)" in text or "Liegt die Stelle" in text or "binnen einer Sekunde" in text or "Stimmt deine Zahl" in text else "")

    def typed(self):
        line, self.line = self.line, None
        return line


def lead(name, toy=None, arm="links", presses=(), slow=1.0, **answers):
    toy = toy or Toy()
    helper = Helper(toy, slow=slow, **answers)
    helper.presses = list(presses)
    guide = Guide(toy, helper, BOXES, arm)
    return guide.run(VISIT[name]), helper, toy


def drives(toy):
    """The orders to the table."""
    return [order for order in toy.orders if not isinstance(order, str)]


ROOMS = "Küche", "Flur"         # orders to a room


def test_measures_from_the_flat_front_of_the_tower():
    """Its edges are rounded by 65 mm (L2_Turm_Baugruppe.step). From halfway round one of them 28 cm looked like 30 (review, 2026-12-28)."""
    assert MARKS < 0.175 - 0.065 and MARKS > 0.045          # nor is the housing of the L2 in the way
    for height in (0.55, 0.75, 0.92, 0.93):
        assert tower(BOXES, height) == pytest.approx((0.14, 0.175), abs=0.002)
    with pytest.raises(ValueError):
        tower(BOXES, 2.0)


@pytest.mark.parametrize("arm", ["links", "rechts"])
def test_the_place_lies_where_the_arm_reaches_it_from_straight_ahead(arm):
    pose = 1.0, 2.0, 0.5
    front = Front.told(pose, 1.0)
    (x, y), start = front.place(SIDES[arm], 0.12), front.start()
    assert start == pytest.approx(pose) and front.away == pytest.approx(1.20)
    ahead, aside, _ = Edge(x, y, 0.5).seen_from(pose)
    assert ahead == pytest.approx(1.32) and aside == pytest.approx(-0.31 * SIDES[arm])
    # The limits of the approach: with this place it neither moves aside nor finds it out of reach.
    approach = TableApproach((x, y), arm)
    approach.track.seen.append(type("Seen", (), dict(at=0, direction=0.5, on=beside(pose, 1.2), height=0.75, top=True))())
    assert approach.errors(pose)[1] == pytest.approx(0.0, abs=1e-9)


def test_after_the_first_time_its_own_measurement_counts():
    """The person was 3 cm wrong, and the robot stood 2 degrees askew and 10 cm beside the middle."""
    toy = Toy()
    pose = toy.before(1.20, 0.1, 2.0)
    told = Front.told(pose, 1.03)
    front = told.measured(replace(TABLE, x=beside((*TABLE.seen_from(pose)[:0], TABLE.x, TABLE.y, TABLE.into), 0, 0.4)[0],
                                  y=beside((TABLE.x, TABLE.y, TABLE.into), 0, 0.4)[1]))          # another point of the same edge
    assert front.away == pytest.approx(1.20) and front.start() == pytest.approx((*pose[:2], TABLE.into))
    depth, aside, _ = TABLE.seen_from((*front.place(1, 0.12), 0.0))
    assert -depth == pytest.approx(0.12) and aside == pytest.approx(0.1 + 0.31)
    away, aside, askew = TABLE.seen_from(front.start(0.2, math.radians(15)))
    assert away == pytest.approx(1.20) and aside == pytest.approx(0.3) and math.degrees(askew) == pytest.approx(15)


@pytest.mark.parametrize("arm", ["links", "rechts"])
def test_leads_five_times_to_the_table_and_back(arm, tmp_path):
    result, helper, toy = lead("Tisch", Toy(stands=(0.004, 0.6), sees=0.003), arm)
    assert result.good, result.lines
    assert len(drives(toy)) == 5 and toy.orders[-1] == "leave" and not toy.at_table and all(order[2:] == (0.0, arm) for order in drives(toy))
    assert sum("(ja)" in text for text in helper.asked) == 7        # to the goal in front of it, five times to the table, and the last way back
    assert [run[0] for run in result.values["band"]] == pytest.approx([0.284] * 5, abs=0.001)
    assert [run[1] for run in result.values["band"]] == pytest.approx([0.6] * 5, abs=0.35)          # the tape is right to 1 mm
    assert [run[0] for run in result.values["l2"]] == pytest.approx([0.287] * 5, abs=0.001) and result.values["gewollt"] == [0.28] * 5
    assert [run[0] for run in result.values["zurueck"]] == pytest.approx([0.396] * 5, abs=0.001)
    text = "; ".join(text for _, text in result.lines)
    assert "Schulter bis Kante 28,4 cm, gewollt 28 cm" in text and "68,0 cm davor" in text and "der L2 lag höchstens 0,3 cm daneben" in text
    # At first the person was 3 cm wrong, and the robot stood 2 degrees askew. From then on what the L2 had measured counted.
    first, *others = (-TABLE.seen_from((*place, 0.0))[0] for place, *_ in drives(toy))
    assert first == pytest.approx(0.15, abs=0.013) and others == pytest.approx([0.123] * 4, abs=0.001)
    save(result, tmp_path / "drives.jsonl")
    [entry] = load(tmp_path / "drives.jsonl")
    assert "Tisch" not in [visit.name for visit in missing([entry])] and "28,4 cm" in report([entry])
    numbers = json.loads(json.dumps(entry["werte"]))
    assert max(abs(number) for run in numbers["band"] + numbers["l2"] + numbers["zurueck"] for number in run) < 1.0      # no place on the map


@pytest.mark.parametrize("stands, wrong", [((-0.04, 0.0), 0), ((0.025, 0.0), 0), ((0.0, 3.5), 1), ((0.0, -3.5), 1)])
def test_the_tape_counts_and_not_what_the_l2_says(stands, wrong):
    result, helper, _ = lead("Attrappe", Toy(stands=stands, sees=-stands[0]))   # by its own eyes it stands right
    assert not result.good and [good for good, _ in result.lines][:2] == [wrong != 0, wrong != 1]
    assert sum("(FEHLER)" in text for text in helper.told) == 5


def test_a_number_that_cannot_be_is_asked_again():
    result, helper, toy = lead("Tisch, Start daneben und schief", Toy(stands=(0.0, 0.0)),
                             **{"gerade nach vorn": ["einen Meter", "100 cm"], "nur die Zahl": ["1,05"], "10 bis 500": ["120"], "10 cm links": ["41"],
                                "Der L2 meint": ["14,0"]})
    assert result.good and "Der L2 meint 14,0 cm. Stimmt deine Zahl? (ja, sonst die richtige)" in helper.asked
    assert sum("65 bis 110" in text for text in helper.told) == 1 and toy.orders.count("Küche") == 2          # it went there once more


def test_the_place_has_to_lie_on_the_surface():
    """For the arm on the side of the open door it lay beyond that door, and the robot found no edge (whole simulation, 2026-12-28)."""
    result, helper, toy = lead("Tisch", arm="rechts", **{"Liegt die Stelle": ["", "nein"]})
    assert result.good and toy.orders.count("Küche") == 3
    assert sum("31 cm rechts von seiner Mitte und 12 cm hinter der Kante" in text for text in helper.asked) == 3


def test_a_narrow_kitchen_is_wide_enough_to_drive_to_its_table():
    """Between table and worktop 1.40 m: with 85 cm before the edge his rear stood at the worktop, and he could not turn (whole software)."""
    result, helper, _ = lead("Tisch", **{"gerade nach vorn": ["80"]})
    assert result.good and sum("Erst ab 85 cm" in text for text in helper.told) == 1


def test_starts_beside_and_askew():
    result, _, toy = lead("Tisch, Start daneben und schief")
    assert result.good and len(drives(toy)) == 2
    first, second = (TABLE.seen_from(start) for _, start, *_ in drives(toy))
    assert math.degrees(first[2]) == pytest.approx(17, abs=0.1) and math.degrees(second[2]) == pytest.approx(-15, abs=0.1)
    assert first[1] - second[1] == pytest.approx(0.4, abs=0.05) and second[0] == pytest.approx(1.2, abs=0.03)


def test_nothing_moves_without_a_yes():
    result, helper, toy = lead("Attrappe", **{"darf HomeMY fahren": ["", "nein", "j", "jaa", "s"]})
    assert result is None and not toy.orders and helper.told[-1] == "        übersprungen"


def test_asks_again_when_something_came_up_while_the_yes_was_typed():
    says = iter(["", "erst das Fahren von Hand beenden", "erst das Fahren von Hand beenden"])
    helper = Helper(type("Late", (Toy,), {"blocked": property(lambda self: next(says, ""))})())
    Guide(helper.toy, helper, BOXES)._released("Darf er?")
    assert helper.asked == ["Darf er? (ja)"] * 2 and helper.told == ["        Er kann gerade nicht fahren: erst das Fahren von Hand beenden"]


def test_what_is_measured_counts_without_the_last_way_back():
    result, _, toy = lead("Tisch", **{"gerade zurück": ["s"]})
    assert result.good and toy.at_table and result.values["zurueck"][-1] is None and len(result.values["band"]) == 5


def test_what_was_typed_before_the_question_is_no_yes():
    toy = Toy()
    helper = Helper(toy, **{"darf HomeMY fahren": ["s"]})
    early = ["ja", "ja"]
    typed = helper.typed
    helper.typed = lambda: early.pop() if early and helper.asked and helper.asked[-1].startswith("Wie viele") and not helper.line else typed()
    assert Guide(toy, helper, BOXES).run(VISIT["Attrappe"]) is None and not early and not toy.orders


def test_waits_until_an_order_can_be_given():
    toy = Toy()
    toy.blocked = "erst das Fahren von Hand beenden"
    step = toy.step
    toy.step = lambda: (step(), setattr(toy, "blocked", "" if toy.now > 30 else toy.blocked))
    result, helper, _ = lead("Tisch", toy)
    assert result.good and helper.told.count("        Er kann gerade nicht fahren: erst das Fahren von Hand beenden") == 1


def test_enter_stops_it_and_that_drive_does_not_count():
    result, helper, toy = lead("Attrappe", Toy(goes=[None, "waits"]), presses=["1 von 5", "kriecht"])
    assert result.good and len(drives(toy)) == 6 and len(result.values["zurueck"]) == 5 and None not in result.values["zurueck"]
    assert helper.told.count("        zählt nicht") == 1


def test_who_was_touched_ends_it():
    result, helper, toy = lead("Attrappe", Toy(goes=["waits"]), presses=["kriecht"], **{"berührt": ["ja"]})
    assert result.lines == [(False, "er hat etwas berührt")] and len(toy.orders) == 1


def test_not_to_arrive_is_a_fault_unless_it_was_the_set_up():
    result, helper, toy = lead("Attrappe", Toy(goes=["blind", None, "blind"]), **{"am Aufbau": ["ja", ""]})
    assert not result.good and result.lines[0] == (False, "nicht angekommen: keine brauchbare Kante zu sehen")
    assert len(drives(toy)) == 6 and len(result.values["band"]) == 4


@pytest.mark.parametrize("crooked, good", [((0.005, 0.5), True), ((0.03, 0.0), False), ((0.0, 5.0), False)])
def test_the_way_back_has_to_be_straight(crooked, good):
    result, *_ = lead("Tisch", Toy(back=crooked))
    assert result.good == good, result.lines


def test_a_place_too_far_behind_the_edge_has_to_be_refused():
    result, _, toy = lead("Tisch, Platz zu weit hinten")
    [(good, text)] = result.lines
    assert good and text == "lehnt etwa 53 cm vor der Kante ab: der Platz liegt 47 cm hinter der Kante, der Arm reicht 25 cm weit"
    result, _, toy = lead("Tisch, Platz zu weit hinten", Toy(reach=0.60))
    assert result.lines == [(False, "ist trotzdem herangefahren")]


@pytest.mark.parametrize("name", ["Tisch, Karton im Weg", "Tisch, Netzwerkkabel ab"])
def test_goes_on_by_itself_after_a_disturbance(name):
    result, helper, toy = lead(name)
    assert result.lines == [(True, "hielt an und fuhr von selbst weiter, als es vorbei war")] and len(drives(toy)) == 1 and toy.at_table
    result, helper, toy = lead(name, Toy(deaf=True))
    assert result.lines == [(False, "hielt nicht an")]
    result, helper, toy = lead(name, slow=30.0, **{"zu spät dran": ["ja", ""]})             # the person was too late twice
    assert result.lines == [(False, "hielt nicht an")] and len(drives(toy)) == 2


def test_after_an_emergency_stop_it_waits_for_a_new_order():
    result, helper, toy = lead("Tisch, Not-Halt")
    assert result.good and len(result.lines) == 2 and len(drives(toy)) == 2 and toy.at_table
    assert helper.told.index("Lös den Not-Halt wieder.") < helper.told.index("        Gelöst. 10 Sekunden lang darf er sich nicht bewegen.")
    result, helper, toy = lead("Tisch, Not-Halt", Toy(deaf=True))
    assert result.lines == [(False, "fuhr nach dem Not-Halt ohne neuen Auftrag los")] and len(drives(toy)) == 1


def test_notices_who_steps_beside_it():
    result, helper, toy = lead("Tisch, jemand daneben")
    assert result.good and len(result.lines) == 7 and not toy.watching and toy.now > 200 and len(drives(toy)) == 2
    assert result.lines[1] == (True, "nach rechts sind 53,5 cm frei, er meldet 52,0 cm") and "        Nach links meldet er 80 cm oder mehr." in helper.told
    result, *_ = lead("Tisch, jemand daneben", Toy(deaf=True), **{"Miss vom Turm": ["33"]})
    assert [good for good, _ in result.lines] == [True, False, True, False, True, True, True] and "rechts neben ihn: nicht bemerkt" in str(result.lines)
    assert "links neben ihn: bemerkt, meldet dort noch 40,0 cm" in str(result.lines)


def test_a_false_alarm_is_a_fault():
    toy = Toy()
    watch = toy.watch
    toy.watch = lambda on: (watch(on), toy.later.append((toy.now + 60, lambda: vars(toy).update(space=("ok, but somebody has stepped beside the robot", 0.4, 0.52)))))
    result, *_ = lead("Tisch, jemand daneben", toy)
    assert result.lines[0][0] is False and "obwohl niemand da war" in result.lines[0][1]


def test_goes_on_from_the_open_cupboard_to_another_room():
    result, helper, toy = lead("Schrank, eine Tür offen", Toy(replace(TABLE, height=0.62)), **{"In welches": ["bad"]})
    assert result.lines == [(True, "5-mal heran und von selbst weiter in ein anderes Zimmer")] and toy.orders[2::2] == ["Flur"] * 5
    assert helper.told.count("        fährt los, Ziel Flur") == 5 and helper.told.count("        fährt zum Startplatz") == 5 and toy.orders[0] == "Küche"
    assert "Bitte eines davon: (Küche, Flur)" in helper.asked and "Flur" not in str(result)                      # rooms are private
    result, *_ = lead("Schrank, eine Tür offen", Toy(goes=[None, None, None, None, "no way"]))
    assert result.lines[0][0] is False and result.lines[0][1].startswith("beim 2. Mal nicht")


def test_somebody_else_took_it_away_from_the_table():
    """With the app, or by hand while the button was pressed. That was not its way back."""
    toy = Toy()
    helper = Helper(toy)
    ask = helper.ask

    def and_it_is_gone(text):
        if "noch einmal hin" in text and len(drives(toy)) == 2:
            toy.at, toy.at_table = toy.before(3.0, 1.0, 90), False
        ask(text)
    helper.ask = and_it_is_gone
    result = Guide(toy, helper, BOXES).run(VISIT["Tisch"])
    assert result.good and [way is None for way in result.values["zurueck"]] == [False, True, False, False, False]


def test_leaves_the_table_before_it_is_put_somewhere_else():
    toy = Toy()
    helper = Helper(toy)
    guide = Guide(toy, helper, BOXES)
    assert guide.run(VISIT["Tisch, Karton im Weg"]).good and toy.at_table
    assert guide.run(VISIT["Attrappe"]).good and toy.orders[2] == "leave"
    before = [text for text in helper.told if text.startswith("Stell eine Attrappe") or text == "        ist weg von der Kante"]
    assert before[0] == "        ist weg von der Kante"


def test_whoever_does_not_stop_needs_the_button():
    toy = Toy(goes=["waits"])
    stop, toy.stop = toy.stop, lambda: toy.later.append((toy.now + 5.0, stop))
    _, helper, _ = lead("Attrappe", toy, presses=["kriecht"])
    assert helper.told.count("Er hält nicht an. Drück den Not-Halt!") == 1


def test_names_the_board_of_a_shelf():
    toy = Toy(replace(TABLE, height=0.62))
    result, helper, _ = lead("Regal, unterer Boden", toy, **{"Wie hoch": ["62,5"]})
    assert result.good and {order[2] for order in drives(toy)} == {0.625} and "er maß höchstens 0,5 cm daneben" in str(result.lines)
    result, *_ = lead("Regal, unterer Boden", toy, **{"Wie hoch": ["64"]})
    assert not result.good


@pytest.mark.parametrize("arm", ["links", "rechts"])
def test_at_a_round_table_a_lath_stands_for_the_edge(arm):
    """Straight ahead of the marks its edge goes back, by up to 21 cm at a table of 1 m, and nobody can stand askew to it."""
    result, helper, toy = lead("Runder Tisch", Toy(stands=(0.004, 0.6)), arm)
    assert result.good and len(drives(toy)) == 5 and len(result.lines) == 3
    assert sum("bis zur Latte" in text for text in helper.asked) == 5 and not any("10 cm links von" in text for text in helper.asked)
    assert result.lines[0] == (True, "Schulter bis Latte vor der Kante 28,4 cm, gewollt 28 cm") and "schief" not in str(result.lines)
    assert any(f"Die Mitte des runden Tisches soll dabei etwa 31 cm {arm} neben seiner Mitte liegen." in text for text in helper.told)
    assert any(f"Wie viele cm sind es 31 cm {arm} neben der Mitte des Sockels gerade nach vorn" in text for text in helper.asked)
    assert "  1 von 5: von der Schulter bis zur Latte 28,4 cm, gewollt 28 cm. Der L2 meint 28,4 cm." in helper.told
    result, *_ = lead("Runder Tisch", Toy(stands=(0.03, 0.0)), arm)
    assert not result.good


def test_whoever_has_no_round_table_misses_nothing():
    result, helper, toy = lead("Runder Tisch", **{"Zu welchem Fahrziel": ["s"]})
    assert result is None and not toy.orders and "tipp bei der nächsten Frage „s“" in helper.told[1]


def test_the_same_surface_is_measured_only_once():
    toy = Toy()
    helper = Helper(toy)
    guide = Guide(toy, helper, BOXES)
    assert all(guide.run(VISIT[name]).good for name in ("Attrappe", "Tisch", "Tisch, Start daneben und schief", "Tisch, Platz zu weit hinten"))
    assert sum("gerade nach vorn" in text for text in helper.asked) == 2


def test_says_everything_in_german():
    """All that the real approach and its edge finder can say, and the distance that it wants."""
    said = set()
    for height, place in ((0.75, 0.12), (0.92, 0.12), (0.75, 0.45), (0.75, -0.25), (1.02, 0.12)):
        world = World(-1.2, 0.41, 15, height=height, object_at=(place, 0.0), rule=rule)
        world.run(90)
        if world.approach.track.seen:
            world.approach.leave(world.now)
            world.run(30)
        said |= {f"{state}: {why}" if why else state for _, state, why in world.approach.history}
    for x, beside in ((-1.2, 0), (-0.7, -75)):
        world = round_world(x, 0.0, 0, 0.5, beside)
        world.run(90)
        said |= {f"{state}: {why}" for _, state, why in world.approach.history if why}
    assert "creeps to the table: shall stand 43 cm from it" in said and any("round" in words for words in said)
    assert "goes back to try again: too close to go around the table" in said
    said |= {"gave up: " + why for why in (
        "no edge", "no straight edge", "the edge is not straight", "the edge is turned too far", "no table top behind the edge", "the edge has no place",
        "the height is not clear", "too few points at table height", "it is closed above that height", "waiting for clouds and odometry",
        "the L2 is missing", "no position", "cannot turn", "cannot turn to the table", "-9 cm beside the line", "stands 0.33 m from it",
        "something is in the way", "the way back is blocked", "too close to turn here", "not square to the edge", "the order has ended",
        "something stands in front of the edge")}
    said |= {"stopped: canceled", "is away: stands at no table", "is away: its way turns here", "goes back: a table that it did not know",
             "is away: can go back no further, but turn with hanging arms", "is away: can go back no further from what may be a table"}
    for words in said:
        german = in_words(words)
        assert not set(german.replace("(", " ").replace(")", " ").split()) & {"the", "edge", "table", "it", "place", "is", "no", "from", "back", "back,", "cannot"}, german
        assert "?" not in german
    assert in_words("creeps to the table: shall stand 43 cm from it") == "kriecht das letzte Stück (gewollt: 43 cm von der Schulter bis zur Kante)"
    assert in_words("stands at the table: 28.3 cm, -0.4 deg, 75 cm high") == "steht"
    assert in_words("drives to the table: it is round, 98 cm wide") == "fährt auf die Kante zu (sie ist rund, etwa 98 cm breit)"
    assert in_words("gave up: something stands in front of the edge") == "gibt auf (vor der Kante steht etwas, zum Beispiel ein Stuhl)"


def test_the_verdict_keeps_to_the_plan():
    limits = ApproachLimits()
    assert (limits.closer, limits.further, limits.turned_deg, limits.away_least) == (0.03, 0.02, 3.0, 0.60)
    run = Run(0.28, (0.25, math.radians(3.0)), (0.25, 0.0, 0.75), (0.35, 0.0, 0.0))

    def good(runs, missed=()):
        return all(good is not False for good, _ in verdict(runs, missed))
    assert good([run, replace(run, tape=(0.30, math.radians(-3.0)))])
    assert not good([replace(run, tape=(0.249, 0.0))]) and not good([replace(run, tape=(0.301, 0.0))]) and not good([run], ["etwas steht im Weg"])
    assert values([]) == {"band": [], "l2": [], "gewollt": [], "zurueck": []}


def test_the_report_names_what_is_left():
    assert report([]).count("fehlt noch") == 13 and "Es fehlen noch 13 von 13 Reihen." in report([])
    assert "| Runder Tisch | nicht geprüft, nur wer einen hat |" in report([]) and VISIT["Runder Tisch"] in missing([])
    everything = [dict(was="tisch", name=visit.name, ok=visit.name != "Tisch", text=["steht"], werte={"mal": visit.times}) for visit in VISITS]
    assert "Es fehlen noch 2 von 14 Reihen." in report([dict(entry, ok=entry["ok"] and entry["name"] != "Runder Tisch") for entry in everything])
    entries = everything[:-1]
    assert "| Tisch | **NICHT ok:** steht |" in report(entries) and "Es fehlen noch 1 von" in report(entries)
    assert "Alle Anfahrten dieses Programms sind bestanden." in report([dict(entry, ok=True) for entry in entries])
    few = report([dict(entry, ok=True, werte={"mal": 1}) for entry in entries])
    assert "| Attrappe | **erst 1 von 5 Anfahrten:** steht |" in few and "Es fehlen noch 8 von 13 Reihen." in few and "| Tisch, Not-Halt | steht |" in few


# ---- found by an independent review, 2026-12-28 ------------------------------------------------------------------------

def test_the_emergency_stop_of_the_prototype_ends_the_order_only_when_the_motors_have_power_again():
    """The guide waited for the end of the order before it asked for the release, for 180 s."""
    result, helper, toy = lead("Tisch, Not-Halt", Toy(switch=True))
    assert result.good and helper.told.count("Lös den Not-Halt wieder.") == 1 and len(drives(toy)) == 2 and toy.now < 90
    result, helper, toy = lead("Tisch, Not-Halt", Toy(switch=True, deaf=True), **{"Hattest du": ["ja"]})
    assert result.lines == [(False, "fuhr nach dem Not-Halt ohne neuen Auftrag weiter")]


def test_standing_to_measure_is_no_halt():
    toy = Toy(deaf=True)
    go = toy.go

    def and_looks_longer(*order):
        said = go(*order)
        toy.script = [(6.0, words, at) if words.startswith("creeps") else (left, words, at) for left, words, at in toy.script]
        return said
    toy.go = and_looks_longer
    result, *_ = lead("Tisch, Karton im Weg", toy)
    assert result.lines == [(False, "hielt nicht an")]


def test_where_a_new_table_is_only_a_trusted_position_says():
    """After a failed approach the mission manager takes orders without one, for the way back needs none."""
    toy = Toy()
    toy.trusted = False
    step = toy.step
    toy.step = lambda: (step(), setattr(toy, "trusted", 30 < toy.now < 60))
    result, helper, _ = lead("Attrappe", toy)
    assert result.good and helper.told.count("        Er kann gerade nicht fahren: er weiß noch nicht sicher, wo er ist") == 1


def test_a_refused_order_does_not_settle_where_the_table_is():
    toy = Toy()
    helper = Helper(toy)
    go, refused = toy.go, []

    def first_refused(*order):
        if not refused:
            refused.append(order)
            toy.at = toy.before(1.25, 0.5)                      # and then somebody drives it somewhere else
            return "gerade nicht"
        return go(*order)
    toy.go = first_refused
    assert Guide(toy, helper, BOXES).run(VISIT["Attrappe"]).good and "        Er lehnt ab: gerade nicht" in helper.told
    away, aside, _ = TABLE.seen_from(drives(toy)[0][1])
    assert (away, aside) == pytest.approx((1.25, 0.5))


def test_whoever_stopped_near_the_edge_first_goes_back():
    result, helper, toy = lead("Attrappe", Toy(goes=["waits"]), presses=["kriecht"], **{"noch einmal hin": ["s"]})
    assert result is None and helper.asked[-1].startswith("Geh zur Seite. Darf er zurück")
    guide = Guide(toy, Helper(toy), BOXES)
    guide.near = True
    guide.leave()
    assert toy.orders[-1] == "leave" and not guide.near


def test_the_result_names_the_drives_that_did_not_count():
    result, *_ = lead("Attrappe", Toy(goes=["waits", "waits", "blind"]), presses=["kriecht", "kriecht"], **{"am Aufbau": ["ja"]})
    assert result.good and result.lines[-1] == (None, "zählte nicht: 2-mal von Hand angehalten, 1-mal keine brauchbare Kante zu sehen")


def test_the_tape_from_the_marks():
    """10 cm beside the middle of the front, also when it stands askew."""
    for askew in (-3.0, 0.0, 2.0):
        result, *_ = lead("Tisch", Toy(stands=(0.0, askew)))
        assert result.values["band"][0] == pytest.approx([0.28, askew], abs=0.4) and result.values["band"][0][0] == pytest.approx(0.28, abs=0.002)
