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


def on_the_way_with_the_mug(r):
    """It has the mug in its hand and drives to the second table."""

    node = r.node
    r.order(ORDER)
    r.goes_there()
    r.done(r.takes, reason="gegriffen", drives=STRAIGHT_BACK, holds=True)
    r.accepts(node.leave)
    node.leave.finish(DONE)
    r.done(r.poses, reason="eingenommen", drives=EVERYWHERE)
    r.accepts(node.nav)
    r.wait(5)
    assert node.mission.phase == "driving" and not node.nav.canceled and len(r.poses.goals) == 1


def test_an_arm_that_lays_itself_down_on_the_way_ends_the_order_with_its_words(home):
    """The battery was nearly empty, and the arm laid itself down with the mug in its hand (arm repository, 2027-01-01). The robot stood while it was
    outside, drove on as soon as it hung, 100 s with the mug sideways in the hand, and only at the table it heard that there was nothing to be done."""

    r, node = home, home.node
    on_the_way_with_the_mug(r)
    node.gate_reasons, r.drives = ["arm_reaches_out"], STAND            # so the motion gate stands at once
    r.wait(5)
    assert node.nav.canceled == 1 and len(r.poses.goals) == 2 and node.mission.step == POSE     # no missing input that it would wait for
    r.done(r.poses, FAILED, reason="akku_leer", what_next=PERSON, drives=STAND)
    r.wait(3)
    assert (r.said[-1]["mission"]["state"], r.said[-1]["mission"]["result"]) == ("failed", "arm_akku_leer")
    assert r.said[-1]["message"] == "Auftrag nicht erfüllt. Satz zu akku_leer." and len(node.nav.goals) == 2


def test_an_arm_that_says_it_lays_itself_down_is_asked_at_once(home):
    """Its program said only 9 s later that the robot may not drive any more (whole software with the arm's own, simulation, 2027-01-01)."""

    r, node = home, home.node
    on_the_way_with_the_mug(r)
    r.arm.on_guard(String(data=json.dumps({"zustand": "senkt"})))
    r.wait(1)
    assert node.nav.canceled == 1 and node.mission.step == POSE and len(r.poses.goals) == 2


def test_an_empty_arm_that_hangs_may_lay_itself_down_while_the_robot_drives(home):
    """It is down in a moment, and the robot may be on its way to the charging station just then."""

    r, node = home, home.node
    r.order({"command": "go_to_room", "room_id": "bad", "request_id": "n"})
    r.accepts(node.leave)
    node.leave.finish(DONE)
    r.accepts(node.nav)
    r.arm.on_guard(String(data=json.dumps({"zustand": "senkt"})))
    node.gate_reasons = ["arm_goes_down"]
    r.wait(2)
    assert r.said[-1]["hint"].startswith("Ein Arm legt sich gerade ab.")
    r.arm.on_guard(String(data=json.dumps({"zustand": "aus"})))
    r.arm.on_guard(String(data="{"))
    node.gate_reasons = []
    r.wait(5)
    assert not node.nav.canceled and node.mission.phase == "driving" and not r.poses.goals


def test_an_arm_that_was_pushed_on_the_way_takes_its_pose_again_and_the_drive_goes_on(home):
    r, node = home, home.node
    on_the_way_with_the_mug(r)
    r.drives = STRAIGHT_BACK                                            # enough to go back from a table, not for the way
    r.wait(5)
    r.done(r.poses, reason="eingenommen", drives=EVERYWHERE)
    for action in (node.nav, node.approach):
        r.accepts(action)
        action.finish(DONE)
    assert node.nav.canceled == 1 and node.approach.goals[-1].dock_type == "links abstellen"
    r.accepts(r.puts)


def test_what_an_arm_says_for_a_moment_does_not_stop_the_robot(home):
    """After a crash its program first has to look what it holds and how it stands."""

    r, node = home, home.node
    on_the_way_with_the_mug(r)
    for _ in range(3):
        r.drives = STAND
        r.wait(2)
        r.drives = EVERYWHERE
        r.wait(2)
    r.wait(6, alive=False)
    r.drives = STAND
    r.wait(2)
    assert not node.nav.canceled and len(r.poses.goals) == 1 and node.mission.phase == "driving"


def test_in_front_of_the_table_it_goes_away_from_it_before_it_comes_again(home):
    r, node = home, home.node
    on_the_way_with_the_mug(r)
    node.nav.finish(DONE)
    r.accepts(node.approach)
    r.drives = STAND
    r.wait(5)
    assert node.approach.canceled == 1
    r.done(r.poses, reason="eingenommen", drives=EVERYWHERE)
    for action in (node.leave, node.nav, node.approach):
        r.accepts(action)
        action.finish(DONE)
    r.accepts(r.puts)


def test_on_a_drive_without_an_order_for_it_the_arm_counts_as_well(home):
    """It still carried something from an order that was cancelled."""

    r, node = home, home.node
    r.holds = True
    r.wait(1)
    r.order({"command": "go_to_room", "room_id": "bad", "request_id": "n"})
    r.accepts(node.leave)
    node.leave.finish(DONE)
    r.accepts(node.nav)
    r.drives = STAND
    r.wait(5)
    assert node.nav.canceled == 1
    r.done(r.poses, FAILED, reason="nicht_freigegeben", what_next=PERSON, drives=STAND)
    r.wait(1)
    assert r.said[-1]["mission"]["result"] == "arm_nicht_freigegeben"
