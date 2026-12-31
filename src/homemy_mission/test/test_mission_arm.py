"""The mission manager and the programs of the arms (arm repository, contracts/auftrag.md). Needs a sourced ROS 2 environment, but no arm."""

import json
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

from geometry_msgs.msg import PointStamped                           # noqa: E402
from std_msgs.msg import String                                      # noqa: E402
from test_mission_table import DONE, FAILED, UNKNOWN, Action, robot  # noqa: E402, F401

from homemy_mission import mission_node                              # noqa: E402
from homemy_mission.mission_core import EVERYWHERE, GO_ON, ONCE_MORE, PERSON, POSE, PUT, STAND, STAND_ELSEWHERE, STRAIGHT_BACK, TAKE   # noqa: E402

ORDER = {"command": "bring", "request_id": "r", "arm": "links", "object": {"name": "Tasse", "form": "becher"},
         "from": {"room_id": "bad", "table": {"x": 1.5, "y": -2, "z": 0.62}}, "to": {"room_id": "bad", "table": {"x": 6.0, "y": 1.0}}}
WORDS = {STAND: "stehen", STRAIGHT_BACK: "zurueck", EVERYWHERE: "ueberall"}


class ArmAction(Action):
    def finish(self, status, reason="", what_next=GO_ON, drives=EVERYWHERE, ort=None):
        said = SimpleNamespace(gelungen=status == DONE, grund=reason, text=f"Satz zu {reason}.", weiter=what_next, fahren=drives, ort=ort or PointStamped())
        result = SimpleNamespace(status=status, result=SimpleNamespace(ergebnis=said))
        for finished in list(self.asked):
            finished(SimpleNamespace(result=lambda: result))


@pytest.fixture()
def home(robot, monkeypatch):                                        # noqa: F811
    r, node = robot, robot.node
    for name, fields in (("Holen", ("gegenstand", "form")), ("Abstellen", ()), ("Haltung", ("haltung",))):
        monkeypatch.setattr(mission_node, name, SimpleNamespace(Goal=lambda name=name, **given: SimpleNamespace(kind=name, ort=PointStamped(), **given)))
    r.arm, r.takes, r.puts, r.poses = node.arms["links"], ArmAction(True), ArmAction(True), ArmAction(True)
    r.arm.clients = {TAKE: r.takes, PUT: r.puts, POSE: r.poses}
    r.holds, r.drives, taken = False, EVERYWHERE, {}

    def later(seconds, alive=True):
        for _ in range(round(seconds)):
            if alive:
                r.arm.on_state(String(data=json.dumps({"fahren": WORDS[r.drives], "in_der_hand": r.holds})))
            robot.later(1.0)

    def accepts(action):
        """As soon as the next goal comes."""

        for _ in range(20):
            if len(action.goals) > taken.get(id(action), 0):
                break
            later(1)
        assert len(action.goals) == taken.get(id(action), 0) + 1
        taken[id(action)] = len(action.goals)
        action.accept()

    def done(action, status=DONE, **how):
        accepts(action)
        later(1)
        r.holds, r.drives = how.pop("holds", r.holds), how.get("drives", r.drives)
        action.finish(status, **how)

    def goes_there():
        for action in (node.leave, node.nav, node.approach):
            accepts(action)
            action.finish(DONE)

    r.wait, r.done, r.goes_there, r.accepts = later, done, goes_there, accepts
    later(1)
    return r


def test_the_whole_way_from_one_table_to_the_other(home):
    r, node = home, home.node
    said = r.order(ORDER)
    assert said["ok"] and said["message"] == "HomeMY holt Tasse aus Bad und bringt es nach Bad."
    r.goes_there()
    assert node.approach.goals[-1].dock_type == "links"
    r.done(r.takes, reason="gegriffen", drives=STRAIGHT_BACK, holds=True)
    goal = r.takes.goals[-1]
    assert (goal.gegenstand, goal.form, goal.ort.header.frame_id, goal.ort.point.x, goal.ort.point.z) == ("Tasse", "becher", "map", 1.5, 0.62)
    r.accepts(node.leave)
    assert not r.poses.goals                                            # straight back at once, the arm keeps still
    node.leave.finish(DONE)
    r.done(r.poses, reason="eingenommen", drives=EVERYWHERE)
    assert r.poses.goals[-1].haltung == "fahren" and len(node.nav.goals) == 1
    for action in (node.nav, node.approach):
        r.accepts(action)
        action.finish(DONE)
    assert node.approach.goals[-1].dock_type == "links abstellen" and node.approach.goals[-1].dock_pose.pose.position.x == 6.0
    r.done(r.puts, reason="abgestellt", holds=False)
    assert r.puts.goals[-1].ort.header.frame_id == ""                   # nobody said how high that table is: the best free place
    r.accepts(node.leave)
    node.leave.finish(DONE)
    r.wait(1)
    assert (r.said[-1]["mission"]["result"], r.said[-1]["message"]) == ("brought", "Abgestellt.")


def test_what_the_arm_says_reaches_the_app(home):
    r = home
    r.order(ORDER)
    r.goes_there()
    r.accepts(r.takes)
    r.takes.says(SimpleNamespace(feedback=SimpleNamespace(schritt="umsehen", text="Ich sehe mich um.")))
    r.wait(1)
    assert r.said[-1]["mission"]["phase"] == "taking" and r.said[-1]["hint"] == "Ich sehe mich um."
    r.takes.finish(FAILED, reason="zu_schwer", what_next=PERSON)
    r.wait(1)
    assert r.said[-1]["mission"]["result"] == "arm_zu_schwer" and r.said[-1]["message"] == "Auftrag nicht erfüllt. Satz zu zu_schwer."


def test_without_the_arm_or_with_a_full_hand_it_does_not_begin(home):
    r = home
    r.holds = True
    r.wait(1)
    assert r.order(ORDER)["start_block_reason"] == "hand_full"
    r.holds = False
    r.wait(20, alive=False)
    assert r.order(ORDER)["start_block_reason"] == "arm_unavailable"
    r.wait(1)
    r.arm.on_state(String(data="[1]"))
    assert not r.arm.present


def test_it_comes_again_where_the_arm_has_seen_the_thing(home):
    r, node = home, home.node
    r.order(ORDER)
    r.goes_there()
    node.pose = (2.0, 1.0, 1.5707963)
    place = PointStamped()
    place.header.frame_id, place.point.x, place.point.y, place.point.z = "base_footprint", 0.5, -0.2, 0.61
    r.done(r.takes, FAILED, reason="nicht_erreichbar", what_next=STAND_ELSEWHERE, ort=place)
    assert node.mission.table[:3] == pytest.approx((2.2, 1.5, 0.61), abs=1e-6) and node.mission.table[3] == "links"
    r.goes_there()
    assert node.approach.goals[-1].dock_pose.pose.position.x == pytest.approx(2.2, abs=1e-6)


@pytest.mark.parametrize("frame", ["base_footprint", "map"])
def test_where_the_arm_cannot_have_seen_the_thing_it_does_not_look_for_it(home, frame):
    """The place as it was ordered came back with the wrong frame, and the robot would have looked 4 m away from the table."""

    r, node = home, home.node
    r.order(ORDER)
    r.goes_there()
    node.pose = (2.0, 1.0, 1.5707963)
    place = PointStamped()
    place.header.frame_id, place.point.x, place.point.y, place.point.z = frame, 4.0, -1.3, 0.62
    r.done(r.takes, FAILED, reason="zugestellt", what_next=STAND_ELSEWHERE, ort=place)
    assert node.mission.table[:3] == pytest.approx((1.5, -2.0, 0.62)) and node.mission.running
    r.goes_there()
    assert node.approach.goals[-1].dock_pose.pose.position.x == pytest.approx(1.5)


@pytest.mark.parametrize("holds, asked", [(True, 1), (False, 2)])
def test_when_its_program_crashes_the_arm_says_itself_what_it_holds(home, holds, asked):
    """Back after 10 s it knows whether the thing is in its hand. Then it need not be taken once more."""

    r, node = home, home.node
    r.order(ORDER)
    r.goes_there()
    r.accepts(r.takes)
    r.takes.ready = False
    r.wait(12, alive=False)
    assert node.mission.running and node.mission.once_more == 1
    r.takes.ready, r.holds, r.drives = True, holds, EVERYWHERE
    before = len(r.takes.goals)
    r.wait(8)
    assert node.mission.running and (node.mission.step != TAKE) is holds
    assert len(r.takes.goals) >= before and node.mission.once_more == (0 if holds else 1)


def test_an_answer_unknown_after_a_restart_counts_as_a_crash(home):
    r, node = home, home.node
    r.order(ORDER)
    r.goes_there()
    r.accepts(r.takes)
    r.takes.finish(UNKNOWN)
    assert node.mission.running and node.mission.once_more == 1


def test_an_arm_that_stands_in_the_way_is_no_missing_input_while_it_works(home):
    r, node = home, home.node
    r.order(ORDER)
    r.goes_there()
    r.accepts(r.takes)
    node.gate_reasons, r.drives = ["arm_reaches_out"], STAND
    for _ in range(40):                                                 # it takes minutes, and says something every second
        r.takes.says(SimpleNamespace(feedback=SimpleNamespace(text="Ich greife.")))
        r.wait(5)
    assert node.mission.running and node.mission.protection_lost_at is None
    r.takes.finish(DONE, reason="gegriffen", drives=STRAIGHT_BACK)
    r.accepts(node.leave)                                               # and it goes back with the arm as it is


def test_a_cancelled_order_leaves_the_arm_in_the_way_and_the_next_one_takes_it_in(home):
    r, node = home, home.node
    r.order(ORDER)
    r.goes_there()
    r.accepts(r.takes)
    r.order({"command": "cancel", "request_id": "c"})
    assert r.takes.canceled == 1 and r.said[-1]["mission"]["state"] == "canceled"
    r.drives = STAND
    r.wait(1)
    r.order({"command": "go_to_room", "room_id": "bad", "request_id": "n"})
    r.done(r.poses, reason="eingenommen", drives=EVERYWHERE)
    r.accepts(node.leave)
    assert node.mission.step == "leaving_table"


def test_the_same_once_more_after_a_pause(home):
    r = home
    r.order(ORDER)
    r.goes_there()
    r.done(r.takes, FAILED, reason="leer", what_next=ONCE_MORE)
    r.wait(2)
    assert len(r.takes.goals) == 1
    r.accepts(r.takes)
