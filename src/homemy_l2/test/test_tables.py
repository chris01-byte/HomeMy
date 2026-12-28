"""The guide for the first approaches to tables, with a robot that drives in its head and a person who does as told."""

import json
import math
from dataclasses import replace

import pytest
from conftest import BODY_MODEL
from test_approach import World
from test_approach import arm_rule as rule

from homemy_l2.approach import ApproachLimits, TableApproach
from homemy_l2.faults import Person
from homemy_l2.measure import load, save
from homemy_l2.robot_model import load_body
from homemy_l2.tables import SIDES, VISITS, Edge, Front, Guide, Orders, Run, beside, in_words, missing, report, tower, turned, values, verdict

BOXES = load_body(BODY_MODEL).boxes
TABLE = Edge(2.0, 1.0, 0.7, 0.75)           # on the map
ORIGIN = 5.0, -3.0, 1.1                     # of the wheels' count, on the map
VISIT = {visit.name: visit for visit in VISITS}


class Toy(Orders):
    """stands: m further away than it wanted, and degrees askew; sees: m that the L2 is wrong; back: m aside and degrees on the way back.
    goes: what comes of the orders, one after the other, None: all is well."""

    def __init__(self, edge=TABLE, stands=(0.0, 0.0), sees=0.0, back=(0.0, 0.0), goes=(), wants=0.28, reach=0.25):
        self.true, self.stands, self.sees, self.crooked, self.goes, self.wants, self.reach = edge, stands, sees, back, list(goes), wants, reach
        self.at, self.at_table, self.script, self.words, self.orders = (0.0, 0.0, 0.0), False, [], [], []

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

    def _off(self):
        if self.at_table:
            away, aside, askew = self.true.seen_from(self.at)
            self.script += [(0.2, "goes back", None), (8.0, "is away", self.before(0.68, aside + self.crooked[0], math.degrees(askew) + self.crooked[1]))]
        self.at_table = False

    def go(self, place, start, height, arm):
        self.orders.append((place, start, height, arm))
        if self.blocked:
            return self.blocked
        self.running, self.edge, self.hint = True, None, ""
        self._off()
        depth, aside = (-value for value in self.true.seen_from((*place, 0.0))[:2])
        goes, (further, askew) = self.goes.pop(0) if self.goes else None, self.stands
        self.script += [(1.0, "phase driving", None), (9.0, "phase approaching_table", start), (0.1, "looks for the edge", None),
                        (1.0, "goes straight on", None)]
        if goes == "blind":
            return self.script.append((9.0, "gave up: no straight edge", None))
        self.script.append((3.0, "checks the place", self.before(0.50, -aside - 0.31 * SIDES[arm])))
        if depth > self.reach + 0.09:
            said = f"the place lies {100 * depth:.0f} cm behind the edge, the arm reaches {100 * self.reach:.0f} cm there"
            return self.script.append((0.5, "gave up: " + said, None))
        self.script += [(0.5, f"creeps to the table: shall stand {100 * self.wants:.0f} cm from it", None),
                        (4.0, "stands at the table: 28.0 cm, 0.0 deg, 75 cm high", self.before(self.wants + further, -aside - 0.31 * SIDES[arm], askew))]
        if goes == "waits":                                 # until a person stops it
            self.script[-1] = (1e9, "", None)

    def leave(self):
        self.running = True
        self._off()

    def stop(self):
        self.running, self.result, self.script = False, "app_cancel", []
        self.words.append("stopped: canceled")

    def step(self):
        self.now = round(self.now + 0.05, 6)
        assert self.now < 3600, "waits for ever"
        if self.script and self.running:
            left, words, at = self.script[0]
            self.script[0] = left - 0.05, words, at
            if left <= 0.05:
                self.script.pop(0)
                self.at = at or self.at
                if words.startswith("phase "):
                    self.phase = words[6:]
                else:
                    self.words.append(words)
                if words.startswith("stands"):
                    x, y, _ = self.wheels
                    c, s = math.cos(self.true.into - ORIGIN[2]), math.sin(self.true.into - ORIGIN[2])
                    away = self.true.seen_from(self.at)[0] + self.sees
                    self.at_table, self.edge = True, Edge(x + away * c, y + away * s, self.true.into - ORIGIN[2], self.true.height)
                if not self.script:
                    self.running = False
                    self.result = {"gave up: no straight edge": "table_no_edge", "is away": "app_cancel"}.get(
                        words, "arrived" if self.at_table else "table_out_of_reach")


class Helper(Person):
    """Puts the robot in front of the edge, measures as well as people do, and says yes. answers: others to questions with these words."""

    def __init__(self, toy, gap=0.03, **answers):
        self.toy, self.off, self.answers, self.told, self.asked, self.line = toy, gap, answers, [], [], None
        self.presses = []                                   # Enter as soon as these words are told

    def tell(self, text):
        self.told.append(text)
        if self.presses and self.presses[0] in text:
            self.presses.pop(0)
            self.line = ""

    def call(self, text):
        self.told.append(text)
        if "Stell HomeMY gerade davor" in text:
            self.toy.at, self.toy.at_table = self.toy.before(1.20, 0.1, 2.0), False

    def ask(self, text):
        self.asked.append(text)
        for words, answers in self.answers.items():
            if words in text and answers:
                self.line = answers.pop(0)
                return
        front, half = tower(BOXES, 0.75)
        away, _, askew = self.toy.true.seen_from(self.toy.at)
        corner = {"linken": 1, "rechten": -1}.get(next((side for side in ("linken", "rechten") if side in text), ""), 0)
        self.line = (f"{100 * (away - 0.20 + self.off):.0f}" if "gerade nach vorn" in text
                     else f"{100 * (away - front * math.cos(askew) + corner * half * math.sin(askew)):.1f}".replace(".", ",") if corner
                     else "ja" if "(ja)" in text else "")

    def typed(self):
        line, self.line = self.line, None
        return line


def lead(name, toy=None, arm="links", presses=(), **answers):
    toy = toy or Toy()
    helper = Helper(toy, **answers)
    helper.presses = list(presses)
    guide = Guide(toy, helper, BOXES, arm)
    return guide.run(VISIT[name]), helper, toy


def test_measures_from_the_corners_of_the_tower():
    for height in (0.55, 0.75, 0.92, 0.93):                 # above 0.915 m the housing of the L2 stands out, but only in the middle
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
    assert len(toy.orders) == 5 and not toy.at_table and all(order[2:] == (0.0, arm) for order in toy.orders)
    assert sum("(ja)" in text for text in helper.asked) == 6                    # before every way, the last one back as well
    assert [run[0] for run in result.values["band"]] == pytest.approx([0.284] * 5, abs=0.001)
    assert [run[1] for run in result.values["band"]] == pytest.approx([0.6] * 5, abs=0.2)
    assert [run[0] for run in result.values["l2"]] == pytest.approx([0.287] * 5, abs=0.001) and result.values["gewollt"] == [0.28] * 5
    assert [run[0] for run in result.values["zurueck"]] == pytest.approx([0.396] * 5, abs=0.001)
    text = "; ".join(text for _, text in result.lines)
    assert "Schulter bis Kante 28,4 cm, gewollt 28 cm" in text and "68,0 cm davor" in text and "der L2 lag höchstens 0,3 cm daneben" in text
    # At first the person was 3 cm wrong, and the robot stood 2 degrees askew. From then on what the L2 had measured counted.
    first, *others = (-TABLE.seen_from((*place, 0.0))[0] for place, *_ in toy.orders)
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
    result, helper, _ = lead("Tisch, Start daneben und schief", Toy(stands=(0.0, 0.0)),
                             **{"gerade nach vorn": ["einen Meter", "1,05"], "nur die Zahl": ["120"], "85 bis 110": ["1", "100 cm"], "linken": ["41"],
                                "Der L2 meint": ["14,0"]})
    assert result.good and "Der L2 meint 14,0 cm. Stimmt deine Zahl? (ja, sonst die richtige)" in helper.asked
    assert sum("85 bis 110" in text for text in helper.asked) == 2


def test_starts_beside_and_askew():
    result, _, toy = lead("Tisch, Start daneben und schief")
    assert result.good and len(toy.orders) == 2
    first, second = (TABLE.seen_from(start) for _, start, *_ in toy.orders)
    assert math.degrees(first[2]) == pytest.approx(17, abs=0.1) and math.degrees(second[2]) == pytest.approx(-15, abs=0.1)
    assert first[1] - second[1] == pytest.approx(0.4, abs=0.05) and second[0] == pytest.approx(1.2, abs=0.03)


def test_nothing_moves_without_a_yes():
    result, helper, toy = lead("Attrappe", **{"darf HomeMY fahren": ["", "nein", "j", "jaa", "s"]})
    assert result is None and not toy.orders and helper.told[-1] == "        übersprungen"


def test_waits_until_an_order_can_be_given():
    toy = Toy()
    toy.blocked = "der Kartiermodus ist an"
    step = toy.step
    toy.step = lambda: (step(), setattr(toy, "blocked", "" if toy.now > 30 else toy.blocked))
    result, helper, _ = lead("Tisch", toy)
    assert result.good and helper.told.count("        Er kann gerade nicht fahren: der Kartiermodus ist an") == 1


def test_enter_stops_it_and_that_drive_does_not_count():
    result, helper, toy = lead("Attrappe", Toy(goes=[None, "waits"]), presses=["1 von 5", "kriecht"])
    assert result.good and len(toy.orders) == 6
    assert helper.told.count("        zählt nicht") == 1


def test_who_was_touched_ends_it():
    result, helper, toy = lead("Attrappe", Toy(goes=["waits"]), presses=["kriecht"], **{"berührt": ["ja"]})
    assert result.lines == [(False, "er hat etwas berührt")] and len(toy.orders) == 1


def test_not_to_arrive_is_a_fault_unless_it_was_the_set_up():
    result, helper, toy = lead("Attrappe", Toy(goes=["blind", None, "blind"]), **{"am Aufbau": ["ja", ""]})
    assert not result.good and result.lines[0] == (False, "nicht angekommen: keine brauchbare Kante zu sehen")
    assert len(toy.orders) == 6 and len(result.values["band"]) == 4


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


def test_names_the_board_of_a_shelf():
    toy = Toy(replace(TABLE, height=0.62))
    result, helper, _ = lead("Regal, unterer Boden", toy, **{"Wie hoch": ["62,5"]})
    assert result.good and {order[2] for order in toy.orders} == {0.625} and "er maß höchstens 0,5 cm daneben" in str(result.lines)
    result, *_ = lead("Regal, unterer Boden", toy, **{"Wie hoch": ["64"]})
    assert not result.good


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
    assert "creeps to the table: shall stand 43 cm from it" in said
    said |= {"gave up: " + why for why in (
        "no edge", "no straight edge", "the edge is not straight", "the edge is turned too far", "no table top behind the edge", "the edge has no place",
        "the height is not clear", "too few points at table height", "it is closed above that height", "waiting for clouds and odometry", "the edge is round",
        "the L2 is missing", "no position", "cannot turn", "cannot turn to the table", "-9 cm beside the line", "stands 0.33 m from it",
        "something is in the way", "the way back is blocked", "too close to turn here", "not square to the edge", "the order has ended")}
    said |= {"stopped: canceled", "is away: stands at no table", "is away: its way turns here", "goes back: a table that it did not know",
             "is away: can go back no further, but turn with hanging arms"}
    for words in said:
        german = in_words(words)
        assert not set(german.replace("(", " ").replace(")", " ").split()) & {"the", "edge", "table", "it", "place", "is", "no", "from", "back", "back,", "cannot"}, german
        assert "?" not in german
    assert in_words("creeps to the table: shall stand 43 cm from it") == "kriecht das letzte Stück (gewollt: 43 cm von der Schulter bis zur Kante)"
    assert in_words("stands at the table: 28.3 cm, -0.4 deg, 75 cm high") == "steht"


def test_the_verdict_keeps_to_the_plan():
    limits = ApproachLimits()
    assert (limits.closer, limits.further, limits.turned_deg, limits.away_least) == (0.03, 0.02, 3.0, 0.60)
    run = Run(0.28, (0.25, math.radians(3.0)), (0.25, 0.0, 0.75), (0.35, 0.0, 0.0))
    assert verdict("Tisch", [run, replace(run, tape=(0.30, math.radians(-3.0)))], []).good
    assert not verdict("Tisch", [replace(run, tape=(0.249, 0.0))], []).good and not verdict("Tisch", [replace(run, tape=(0.301, 0.0))], []).good
    assert not verdict("Tisch", [], ["etwas steht im Weg"]).good and values([]) == {"band": [], "l2": [], "gewollt": [], "zurueck": []}


def test_the_report_names_what_is_left():
    assert report([]).count("fehlt noch") == len(VISITS) and f"Es fehlen noch {len(VISITS)} von {len(VISITS)} Reihen." in report([])
    entries = [dict(was="tisch", name=visit.name, ok=visit.name != "Tisch", text=["steht"], werte={}) for visit in VISITS]
    assert "| Tisch | **NICHT ok:** steht |" in report(entries) and "Es fehlen noch 1 von" in report(entries)
    assert "Alle Anfahrten dieses Programms sind bestanden." in report([dict(entry, ok=True) for entry in entries])
