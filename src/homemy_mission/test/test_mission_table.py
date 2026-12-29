"""Away from a table before anything else, and on to a table (contracts/ros/table-approach.md). Needs a sourced ROS 2 environment."""

import json
import os
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

from action_msgs.msg import GoalStatus                               # noqa: E402
from rclpy.parameter import Parameter                                # noqa: E402
from std_msgs.msg import Bool, String                                # noqa: E402

from homemy_mission.mission_core import PROGRAM_HINT, REJECTED_HINT                 # noqa: E402
from homemy_mission.mission_node import LEAVE_S, MissionManager      # noqa: E402

DONE, FAILED, UNKNOWN = GoalStatus.STATUS_SUCCEEDED, GoalStatus.STATUS_ABORTED, GoalStatus.STATUS_UNKNOWN
TABLE = {"command": "go_to_table", "room_id": "bad", "table": {"x": 1.5, "y": -2, "z": 0.62}, "arm": "links", "request_id": "r"}
ROOM = {"command": "go_to_room", "room_id": "bad", "request_id": "r"}


class Action:
    """An action server that answers when the test says so."""

    def __init__(self, ready):
        self.ready, self.goals, self.canceled, self.asked = ready, [], 0, []

    def server_is_ready(self):
        return self.ready

    def send_goal_async(self, goal, feedback_callback=None):
        self.goals.append(goal)
        self.asked, self.says = [], feedback_callback
        return SimpleNamespace(add_done_callback=lambda f: setattr(self, "answered", f))

    def _cancel(self):
        self.canceled += 1

    def accept(self):
        handle = SimpleNamespace(accepted=True, cancel_goal_async=self._cancel, get_result_async=lambda: SimpleNamespace(
            add_done_callback=self.asked.append))
        self.answered(SimpleNamespace(result=lambda: handle))

    def finish(self, status, code=0):
        """Whoever has asked gets the answer, as often as it has asked."""

        result = SimpleNamespace(status=status, result=SimpleNamespace(error_code=code, error_msg="why"))
        for finished in list(self.asked):
            finished(SimpleNamespace(result=lambda: result))


@pytest.fixture()
def robot(monkeypatch):
    rclpy.init()
    node, r = MissionManager(), SimpleNamespace(now=1000.0, said=[], active=[], sure=True)
    monkeypatch.setattr("homemy_mission.mission_node.time.monotonic", lambda: r.now)
    room = SimpleNamespace(room_id="bad", room_name="Bad", x=3.0, y=4.0, yaw=0.0)
    monkeypatch.setattr("homemy_mission.mission_node.resolve_room_goal", lambda *_a, **_k: (room, None))
    node._snapshot = lambda: (SimpleNamespace(fingerprint="f"), None)
    node.nav, node.leave, node.approach = Action(True), Action(True), Action(True)
    node.status_pub.publish = lambda message: r.said.append(json.loads(message.data))
    node.active_pub.publish = lambda message: r.active.append(message.data)

    def later(seconds):
        for _ in range(round(10 * seconds)):
            r.now += 0.1
            node.mapping_active, node.mapping_at, node.gate_at = False, r.now, r.now
            node.lifecycle, node.lifecycle_at, node.ready, node.ready_at = "READY", r.now, r.sure, r.now
            node.localization_fp, node.localization_at = "f", r.now
            node._tick()

    def order(command):
        node._on_command(String(data=json.dumps(command)))
        return r.said[-1]

    def sent():
        return len(node.leave.goals), len(node.nav.goals), len(node.approach.goals)

    r.node, r.later, r.order, r.sent = node, later, order, sent
    later(0.1)
    yield r
    node.destroy_node()
    rclpy.shutdown()


def test_every_order_goes_away_from_the_table_first_and_only_then_turns(robot):
    r, node = robot, robot.node
    assert r.order(ROOM)["ok"] and r.active[-1] is True
    r.later(0.2)
    assert r.sent() == (0, 0, 0)            # the table program may not have heard of the order yet and would refuse
    r.later(0.2)
    assert r.sent() == (1, 0, 0) and node.leave.goals[0].max_undocking_time >= 60
    node.leave.accept()
    r.later(20.0)
    assert r.sent() == (1, 0, 0) and node.mission.as_dict()["phase"] == "leaving_table"
    node.leave.finish(DONE)
    r.later(0.1)
    node.nav.accept()
    r.later(0.1)
    assert r.sent() == (1, 1, 0) and node.mission.as_dict()["phase"] == "driving"
    node.nav.finish(DONE)
    r.later(0.1)
    assert r.sent() == (1, 1, 0) and r.said[-1]["mission"]["state"] == "succeeded" and r.active[-1] is False


def test_without_the_table_program_it_drives_at_once(robot):
    r = robot
    r.node.leave.ready, r.node.with_tables = False, False
    r.order(ROOM)
    r.later(0.1)
    assert r.sent() == (0, 1, 0)


def test_the_order_to_a_table_ends_when_the_robot_stands_there_and_the_arm_can_work(robot):
    r, node = robot, robot.node
    said = r.order(dict(TABLE, start={"x": 0.5, "y": -2.0, "yaw": 0.0}))
    assert said["event"] == "go_to_table_result" and said["ok"] and said["mission"]["command"] == "go_to_table"
    r.later(0.4)
    for action in (node.leave, node.nav):
        action.accept()
        action.finish(DONE, 105 * (action is node.nav))         # there, but turned wrongly: the approach turns it by itself
        r.later(0.1)
    assert (node.nav.goals[0].pose.pose.position.x, node.nav.goals[0].pose.pose.position.y) == (0.5, -2.0)
    [goal] = node.approach.goals
    place = goal.dock_pose.pose.position
    assert (place.x, place.y, place.z, goal.dock_type) == (1.5, -2.0, 0.62, "links")
    assert goal.dock_pose.header.frame_id == "map" and not goal.use_dock_id and not goal.navigate_to_staging_pose
    node.approach.accept()
    r.later(30.0)
    assert node.mission.as_dict()["phase"] == "approaching_table" and r.active[-1] is True
    node.approach.finish(DONE)
    r.later(0.1)
    assert r.said[-1]["mission"]["result"] == "arrived" and r.active[-1] is False


def at_the_table(r):
    """Away from the last table and to the next one; the approach there has begun."""

    for action in (r.node.leave, r.node.nav):
        action.accept()
        action.finish(DONE)
        r.later(0.1)
    r.node.approach.accept()


@pytest.mark.parametrize("code, result", [(902, "table_invalid"), (904, "table_no_edge"), (906, "table_out_of_reach")])
def test_an_approach_that_failed_is_not_tried_again_here(robot, code, result):
    """It has tried three times by itself, and where there is no edge there will be none in three seconds."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    at_the_table(r)
    node.approach.finish(FAILED, code)
    r.later(10.0)
    assert r.sent() == (1, 1, 1) and r.said[-1]["mission"]["state"] == "failed" and r.said[-1]["mission"]["result"] == result


@pytest.mark.parametrize("status, code", [(FAILED, 905), (UNKNOWN, 0)])
def test_an_approach_that_broke_off_or_got_lost_starts_over_once(robot, status, code):
    """Somebody has moved the robot, or the program of the tables has crashed. It goes away from the table first: turning there would
    touch it."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    for number in (1, 2):
        assert r.sent() == (number, number - 1, number - 1)
        at_the_table(r)
        assert r.sent() == (number, number, number)
        node.approach.finish(status, code)
        r.later(2.8)
        assert r.sent() == (number, number, number)
        r.later(0.4)
    assert r.sent() == (2, 2, 2) and r.said[-1]["mission"]["result"] == "table_not_reached"


def test_an_approach_that_starts_over_can_arrive_like_any_other(robot):
    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    at_the_table(r)
    node.approach.finish(FAILED, 905)
    r.later(3.2)
    assert r.said[-1]["mission"]["state"] == "running"
    at_the_table(r)
    node.approach.finish(DONE)
    r.later(0.1)
    assert r.said[-1]["mission"]["result"] == "arrived"


@pytest.mark.parametrize("step", ["leave", "nav", "approach"])
def test_a_program_that_crashes_on_the_way_does_not_leave_the_order_running_for_ever(robot, step):
    """It came back after a second, without the goal, and nobody said so: after 30 minutes the order still ran, and every other one
    was refused as busy (found by the L2 session, 2026-12-26). Now it is asked again when it says nothing."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    for action in (node.leave, node.nav, node.approach):
        action.accept()
        if action is getattr(node, step):
            break
        action.finish(DONE)
        r.later(0.1)
    for _ in range(20):
        action.says(SimpleNamespace(feedback=SimpleNamespace()))
        r.later(1.0)
    assert len(action.asked) == 1               # while it is heard nobody needs to ask
    r.later(10.5)
    assert len(action.asked) == 3 and node.mission.running
    sent = len(action.goals)
    action.finish(UNKNOWN)                      # the new program does not know the goal; it says so once for each question
    r.later(3.2)
    assert node.mission.running and node.mission.attempt == (1 if step == "approach" else 2)
    assert len(node.leave.goals) == 1 + (step != "nav") and len(action.goals) == sent + (step != "approach")


def test_when_nobody_answers_any_more_the_order_ends(robot):
    r, node = robot, robot.node
    r.order(ROOM)
    r.later(0.4)
    node.leave.accept()
    node.leave.finish(DONE)
    r.later(0.1)
    node.nav.accept()
    r.later(119.0)
    assert node.nav.canceled == 0 and node.mission.running
    r.later(5.0)                                # lost, and the next goal finds nobody either
    assert node.nav.canceled == 1 and len(node.nav.goals) == 2 and node.mission.running
    r.later(5.0)
    node._publish(force=True)
    assert r.said[-1]["message"] == "Auftrag läuft. " + PROGRAM_HINT
    r.later(30.0)
    assert r.said[-1]["mission"]["result"] == "goal_rejected" and r.active[-1] is False
    assert r.said[-1]["message"] == "Auftrag nicht erfüllt. " + REJECTED_HINT


@pytest.mark.parametrize("pause", [1.0, 6.0, 300.0])
def test_a_canceled_order_does_not_take_the_next_one_with_it(robot, pause):
    """Asked for the result of the old goal, Nav2 said "canceled", and that counted for the new order: after every cancel and every
    emergency stop an order that came more than 5 s later ended at once (found by the L2 session, 2026-12-26)."""

    r, node = robot, robot.node
    r.order(ROOM)
    r.later(0.4)
    node.leave.accept()
    node.leave.finish(DONE)
    r.later(0.1)
    node.nav.accept()
    r.later(1.0)
    node._cancel("emergency_stop")
    assert node.nav.canceled == 1 and r.said[-1] is not None
    node.nav.finish(GoalStatus.STATUS_CANCELED)
    r.later(pause)
    assert node.mission.result == "emergency_stop"
    node.nav.asked.clear()
    r.order(ROOM)
    for _ in range(4):
        r.later(0.1)
        node.nav.finish(GoalStatus.STATUS_CANCELED)             # whoever asks for the old goal hears this
    assert node.nav.asked == [] and node.mission.running and r.sent() == (2, 1, 0)


def test_a_new_one_of_this_program_ends_what_the_crashed_one_has_left_behind(robot):
    """The goals of the crashed one still ran. Nav2 steered on while the next order went away from the table, and that ended."""

    r, node, asked = robot, robot.node, []

    def client(name, ready, running=()):
        def call_async(request):
            asked.append((name, bytes(request.goal_info.goal_id.uuid)))
            answer = SimpleNamespace(result=lambda: SimpleNamespace(goals_canceling=list(running)))
            return SimpleNamespace(add_done_callback=lambda callback: callback(answer))
        return SimpleNamespace(service_is_ready=lambda: ready, call_async=call_async)

    node.leftovers = [client("table", True), client("leave", False)]
    r.later(1.0)
    assert asked == [("table", bytes(16))]      # once, and without an id: all of them
    assert r.said[-1]["mission"]["state"] == "idle" and r.said[-1]["hint"] is None and r.said[-1]["message"] == "Kein Auftrag."
    node.leftovers.append(client("nav", True, ["the goal of the crashed one"]))
    r.later(1.5)
    assert r.said[-1]["mission"]["state"] == "idle" and "noch einmal" in r.said[-1]["hint"]
    r.order(ROOM)
    r.later(0.4)
    assert node.goal_epoch == 1 and r.said[-1]["hint"] is None
    r.later(0.1)
    assert node.leftovers == []                 # from now on the goals are its own


def test_nothing_is_lost_while_the_way_from_the_table_waits_for_somebody_behind_the_robot(robot):
    r, node = robot, robot.node
    r.order(ROOM)
    r.later(0.4)
    node.leave.accept()
    r.later(LEAVE_S + 5.0)
    assert r.sent() == (1, 0, 0) and node.leave.canceled == 0
    node.leave.finish(DONE)
    r.later(0.1)
    assert r.sent() == (1, 1, 0)


@pytest.mark.parametrize("code", [904, 905])
def test_while_the_l2_is_silent_the_approach_only_pauses(robot, code):
    """With a jammed head the L2 starts itself anew after 10 s and warms up for up to 120 s. The order had failed at once (found by
    the L2 session, 2026-12-26)."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    at_the_table(r)
    node._on_stop_latch(String(data="closed: no clouds; waits for: clouds"))
    r.later(12.0)
    node.approach.finish(FAILED, code)
    r.later(100.0)
    assert r.sent() == (1, 1, 1) and node.mission.running
    node._on_stop_latch(String(data="open"))
    r.later(0.2)
    assert r.sent() == (2, 1, 1) and not node.mission.started_over          # that was no attempt
    at_the_table(r)
    node.approach.finish(DONE)
    r.later(0.1)
    assert r.said[-1]["mission"]["result"] == "arrived"


def test_an_invalid_goal_stays_invalid_even_while_the_l2_is_silent(robot):
    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    at_the_table(r)
    node._on_stop_latch(String(data="closed: no clouds; waits for: clouds"))
    r.later(1.0)
    node.approach.finish(FAILED, 902)
    r.later(0.1)
    assert r.said[-1]["mission"]["result"] == "table_invalid"


@pytest.mark.parametrize("comes_back", [True, False])
def test_from_a_cupboard_it_comes_away_even_if_nobody_trusts_its_position_there(robot, comes_back):
    """In front of an open door the scan fits the map so little that the order was refused, and the robot stood there for good (found by
    the L2 session, simulation, 2026-12-27)."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    at_the_table(r)
    r.sure = False
    for _ in range(40):                                         # the approach steers on by the edge
        node._on_steers(Bool(data=True))
        r.later(1.0)
    assert node.mission.running and node.approach.canceled == 0
    node.approach.finish(DONE)
    r.later(5.0)
    assert r.said[-1]["mission"]["result"] == "arrived" and r.said[-1]["start_block_reason"] is None
    assert r.order(ROOM)["ok"]
    r.later(0.4)
    assert r.sent() == (2, 1, 1)
    node.leave.accept()
    for _ in range(40):
        node._on_steers(Bool(data=True))
        r.later(1.0)
    node.leave.finish(DONE)
    r.later(25.0)
    assert r.sent() == (2, 1, 1) and node.mission.running       # to plan the way there it has to know where it is
    r.sure = comes_back
    r.later(0.2)
    assert r.sent() == (2, 1 + comes_back, 1)
    if comes_back:
        node.nav.accept()
    r.later(8.0)
    assert node.mission.running is comes_back and node.mission.result == (None if comes_back else "localization_lost")
    if not comes_back:
        assert not r.order(ROOM)["ok"] and r.said[-1]["start_block_reason"] == "not_localized"  # it is away from the cupboard now


def test_an_order_that_comes_while_the_position_is_put_right_waits_instead_of_being_refused(robot):
    r, node = robot, robot.node
    r.later(1.0)
    r.sure = False
    r.later(4.0)
    assert r.said[-1]["start_block_reason"] is None and r.order(ROOM)["ok"]
    r.later(0.4)
    node.leave.accept()
    node.leave.finish(DONE)
    r.later(5.0)
    assert r.sent() == (1, 0, 0)
    r.sure = True
    r.later(0.2)
    assert r.sent() == (1, 1, 0)
    r.order({"command": "cancel", "request_id": "r"})
    r.sure = False
    r.later(5.2)
    assert not r.order(ROOM)["ok"] and r.said[-1]["start_block_reason"] == "not_localized"


def test_it_never_turns_beside_a_table_that_it_could_not_leave(robot):
    r, node = robot, robot.node
    r.order(ROOM)
    r.later(0.4)
    for number in range(1, 4):
        assert r.sent() == (number, 0, 0)
        node.leave.accept()
        node.leave.finish(FAILED, 905)
        r.later(3.2)
    r.later(10.0)
    assert r.sent() == (3, 0, 0) and r.said[-1]["mission"]["result"] == "table_leave_failed"


def test_it_waits_for_a_table_program_that_has_crashed_because_only_that_knows_where_the_robot_stands(robot):
    r, node = robot, robot.node
    node.leave.ready = False
    r.order(ROOM)
    r.later(10.0)
    assert r.sent() == (0, 0, 0) and node.mission.running
    node.leave.ready = True
    r.later(0.1)
    assert r.sent() == (1, 0, 0)
    node._cancel("app_cancel")
    node.leave.ready = False
    r.order(ROOM)
    r.later(31.0)
    assert r.sent() == (1, 0, 0) and r.said[-1]["mission"]["result"] == "table_leave_failed"


def test_cancel_ends_whatever_is_going_on(robot):
    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    node.leave.accept()
    r.order({"command": "cancel", "request_id": "c"})
    r.later(5.0)
    assert node.leave.canceled == 1 and r.sent() == (1, 0, 0) and r.said[-1]["mission"]["state"] == "canceled"


def test_no_order_to_a_table_without_the_table_program(robot):
    robot.node.approach.ready = False
    said = robot.order(TABLE)
    assert not said["ok"] and said["start_block_reason"] == "table_unavailable" and robot.node.mission is None


PROGRAM = """
import sys, time, rclpy
from nav2_msgs.action import DockRobot, NavigateToPose, UndockRobot
from rclpy.action import ActionServer
name, step, how = sys.argv[1:]
rclpy.init()
node = rclpy.create_node("does_all_steps")
def does(kind):
    def run(goal):
        while how == "for ever" and kind.__name__ == step:
            goal.publish_feedback(kind.Feedback())
            time.sleep(0.1)
        goal.succeed()
        return kind.Result()
    return run
servers = [ActionServer(node, kind, f"{name}/{kind.__name__}", does(kind)) for kind in (UndockRobot, NavigateToPose, DockRobot)]
rclpy.spin(node)
"""


@pytest.mark.parametrize("step, phase", [("UndockRobot", "leaving_table"), ("NavigateToPose", "driving"), ("DockRobot", "approaching_table")])
def test_a_real_program_is_killed_on_the_way_and_the_order_arrives(monkeypatch, step, phase):
    """With kill -9, as after a crash: nobody says goodbye, and the new program has never heard of the goal."""

    monkeypatch.setattr("homemy_mission.mission_node.ASK_AGAIN_S", 0.5)
    room = SimpleNamespace(room_id="bad", room_name="Bad", x=3.0, y=4.0, yaw=0.0)
    monkeypatch.setattr("homemy_mission.mission_node.resolve_room_goal", lambda *_a, **_k: (room, None))
    name, programs = f"/killed_{os.getpid()}", []

    def start(how):
        programs.append(subprocess.Popen([sys.executable, "-c", PROGRAM, name, step, how]))

    rclpy.init()
    actions = {"table_leave_action": "UndockRobot", "navigate_action": "NavigateToPose", "table_approach_action": "DockRobot"}
    node = MissionManager(parameter_overrides=[Parameter(key, value=f"{name}/{kind}") for key, kind in actions.items()]
                          + [Parameter("retry_wait_s", value=0.3)])
    node._snapshot = lambda: (SimpleNamespace(fingerprint="f"), None)

    def until(what, seconds=20.0):
        end = time.monotonic() + seconds
        while not what() and time.monotonic() < end:
            now = time.monotonic()
            node.mapping_active, node.mapping_at, node.gate_at, node.gate_reasons = False, now, now, []
            node.lifecycle, node.lifecycle_at, node.ready, node.ready_at = "READY", now, True, now
            node.localization_fp, node.localization_at = "f", now
            rclpy.spin_once(node, timeout_sec=0.02)
        return what()

    try:
        start("for ever")
        assert until(lambda: all(client.server_is_ready() for client in (node.leave, node.nav, node.approach)))
        node._on_command(String(data=json.dumps(TABLE)))
        assert until(lambda: node.mission.phase == phase)
        programs[0].kill()
        programs[0].wait()
        start("once")
        assert until(lambda: not node.mission.running), node.mission.history
        assert node.mission.result == "arrived", node.mission.history
        assert any("does not know the goal any more" in event for _, event in node.mission.history)
    finally:
        for program in programs:
            program.kill()
            program.wait()
        node.destroy_node()
        rclpy.shutdown()


def test_something_in_front_of_the_table_is_waited_for_once_and_then_somebody_is_asked_to_move_it(robot):
    """A chair may stand there for good, but somebody may also just have passed by."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    for number in (1, 2):
        at_the_table(r)
        assert r.sent() == (number, number, number)
        node.approach.finish(FAILED, 907)
        r.later(5.0)
    assert r.said[-1]["mission"]["state"] == "failed" and r.said[-1]["mission"]["result"] == "table_blocked"
    assert r.said[-1]["message"] == "Auftrag nicht erfüllt. Vor dem Tisch steht etwas im Weg, zum Beispiel ein Stuhl. Rück es bitte weg."
