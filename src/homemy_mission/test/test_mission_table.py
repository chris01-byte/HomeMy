"""Away from a table before anything else, and on to a table (contracts/ros/table-approach.md). Needs a sourced ROS 2 environment."""

import json
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

from action_msgs.msg import GoalStatus                               # noqa: E402
from std_msgs.msg import String                                      # noqa: E402

from homemy_mission.mission_node import MissionManager               # noqa: E402

DONE, FAILED = GoalStatus.STATUS_SUCCEEDED, GoalStatus.STATUS_ABORTED
TABLE = {"command": "go_to_table", "room_id": "bad", "table": {"x": 1.5, "y": -2}, "arm": "links", "request_id": "r"}
ROOM = {"command": "go_to_room", "room_id": "bad", "request_id": "r"}


class Action:
    """An action server that answers when the test says so."""

    def __init__(self, ready):
        self.ready, self.goals, self.canceled = ready, [], 0

    def server_is_ready(self):
        return self.ready

    def send_goal_async(self, goal, feedback_callback=None):
        self.goals.append(goal)
        return SimpleNamespace(add_done_callback=lambda f: setattr(self, "answered", f))

    def _cancel(self):
        self.canceled += 1

    def accept(self):
        handle = SimpleNamespace(accepted=True, cancel_goal_async=self._cancel, get_result_async=lambda: SimpleNamespace(
            add_done_callback=lambda f: setattr(self, "finished", f)))
        self.answered(SimpleNamespace(result=lambda: handle))

    def finish(self, status, code=0):
        result = SimpleNamespace(status=status, result=SimpleNamespace(error_code=code, error_msg="why"))
        self.finished(SimpleNamespace(result=lambda: result))


@pytest.fixture()
def robot(monkeypatch):
    rclpy.init()
    node, r = MissionManager(), SimpleNamespace(now=1000.0, said=[], active=[])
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
            node.lifecycle, node.lifecycle_at, node.ready, node.ready_at = "READY", r.now, True, r.now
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
    assert (goal.dock_pose.pose.position.x, goal.dock_pose.pose.position.y, goal.dock_type) == (1.5, -2.0, "links")
    assert goal.dock_pose.header.frame_id == "map" and not goal.use_dock_id and not goal.navigate_to_staging_pose
    node.approach.accept()
    r.later(30.0)
    assert node.mission.as_dict()["phase"] == "approaching_table" and r.active[-1] is True
    node.approach.finish(DONE)
    r.later(0.1)
    assert r.said[-1]["mission"]["result"] == "arrived" and r.active[-1] is False


@pytest.mark.parametrize("code, result", [(902, "table_invalid"), (904, "table_no_edge"), (905, "table_not_reached")])
def test_an_approach_that_failed_is_not_tried_again_here(robot, code, result):
    """It has tried three times by itself, and where there is no edge there will be none in three seconds."""

    r, node = robot, robot.node
    r.order(TABLE)
    r.later(0.4)
    for action in (node.leave, node.nav):
        action.accept()
        action.finish(DONE)
        r.later(0.1)
    node.approach.accept()
    node.approach.finish(FAILED, code)
    r.later(10.0)
    assert r.sent() == (1, 1, 1) and r.said[-1]["mission"]["state"] == "failed" and r.said[-1]["mission"]["result"] == result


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
