"""What the mission manager makes of a robot that cannot go on. Needs a sourced ROS 2 environment."""

import json
import time
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

from action_msgs.msg import GoalStatus                               # noqa: E402
from std_msgs.msg import String                                      # noqa: E402

from homemy_mission.mission_core import Mission, MissionPolicy       # noqa: E402
from homemy_mission.mission_node import MissionManager               # noqa: E402


@pytest.fixture()
def node():
    rclpy.init()
    node = MissionManager()
    node.said = []
    node.status_pub.publish = lambda message: node.said.append(json.loads(message.data))
    node.mission = Mission("kueche", "Küche", (1.0, 2.0, 0.0), MissionPolicy(3, 3.0, 30.0), time.monotonic())
    node.mission.driving(time.monotonic())
    yield node
    node.destroy_node()
    rclpy.shutdown()


def door_path(node, waiting):
    node._on_door_path(String(data=json.dumps({"doors": [], "waiting": waiting})))
    node._publish(force=True)
    return node.said[-1]


def test_while_it_waits_in_front_of_a_door_the_status_says_why(node):
    said = door_path(node, "blocked")
    assert said["message"] == "Auftrag läuft. In einer Tür steht etwas im Weg." and said["mission"]["state"] == "running"
    assert door_path(node, "")["message"] == "Auftrag läuft."
    assert door_path(node, "something new")["message"] == "Auftrag läuft."


def test_spinning_wheels_end_the_mission_with_that_reason(node):
    said = door_path(node, "wheels spin")
    assert said["mission"]["state"] == "failed" and said["mission"]["result"] == "wheels_spin"
    assert said["message"].startswith("Auftrag nicht erfüllt. Die Räder drehen durch")
    assert node.cancel_pending or node.goal_handle is None


def test_a_broken_message_changes_nothing(node):
    for data in ("{", "[]", json.dumps({"waiting": 3})):
        node._on_door_path(String(data=data))
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft."


def gives_up(node, code):
    """Nav2 ends the present attempt with this error."""

    node.goal_epoch += 1
    result = SimpleNamespace(status=GoalStatus.STATUS_ABORTED, result=SimpleNamespace(error_code=code))
    node._on_result(node.goal_epoch, SimpleNamespace(result=lambda: result))
    return node.said[-1]


def test_without_a_way_it_looks_again_where_it_is_before_the_next_attempt(node):
    """Not when something else went wrong, and not after the last attempt: then nobody plans any more."""

    asked = []
    node.look_again_pub.publish = asked.append
    node.waits_for = "not looked beside"                                # it stood in front of a door before
    assert gives_up(node, 105)["message"].endswith("ob an einer Tür etwas vorsteht.") and not asked
    said = gives_up(node, 208)
    assert len(asked) == 1 and said["mission"]["phase"] == "waiting_retry"
    assert said["message"] == "Auftrag läuft. Dorthin ist gerade kein freier Weg zu finden."
    said = gives_up(node, 205)
    assert len(asked) == 1 and said["mission"]["state"] == "failed"
    assert said["message"] == "Auftrag nicht erfüllt. Dorthin ist gerade kein freier Weg zu finden."


def test_while_the_l2_is_missing_the_mission_waits_and_then_goes_on_by_itself(node, monkeypatch):
    """Missing for 15 s, it had cost all three attempts after 11, and a person had to order the drive again (simulation,
    2026-12-24)."""

    sent, clock = [], [1000.0]
    monkeypatch.setattr("homemy_mission.mission_node.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(node, "_send_goal", lambda: sent.append(clock[0]))

    def later(seconds):
        for _ in range(round(10 * seconds)):
            clock[0] += 0.1
            node.ready, node.ready_at = True, clock[0]
            node._tick()

    later(1.0)
    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for: no present obstacle cloud"))
    later(0.6)
    said = gives_up(node, 207)
    assert said["mission"]["attempt"] == 1 and said["mission"]["phase"] == "waiting_retry"
    assert said["message"] == "Auftrag läuft. Dem Kollisionsschutz fehlen Daten vom L2, HomeMY wartet darauf."
    later(15.0)
    assert not sent and node.mission.running
    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for a clear way"))
    later(2.0)
    assert len(sent) == 1                                               # not ten times a second until Nav2 answers
    later(2.0)
    assert len(sent) == 2                                               # it never did: perhaps it has only just come back

    node._on_stop_latch(String(data="closed: stopped: invalid source; waits for: no present obstacle cloud"))
    later(179.0)
    assert node.mission.running
    later(2.0)
    node._publish(force=True)
    assert node.said[-1]["mission"]["result"] == "protection_lost"
    assert node.said[-1]["message"] == "Auftrag nicht erfüllt. Dem Kollisionsschutz fehlten zu lange Daten vom L2."


def test_when_the_stop_latch_needs_a_person_the_status_says_so(node):
    node._on_stop_latch(String(data="closed: start; needs a person"))
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft. Der Kollisionsschutz braucht eine Freigabe."
    node._on_stop_latch(String(data="open"))
    node._publish(force=True)
    assert node.said[-1]["message"] == "Auftrag läuft."


def test_without_the_l2_a_failed_drive_counts_as_ever(node):
    """Nobody publishes /stop_latch/state then."""

    for attempt in (2, 3):
        assert gives_up(node, 207)["mission"]["attempt"] == attempt
    assert gives_up(node, 207)["mission"]["state"] == "failed"
