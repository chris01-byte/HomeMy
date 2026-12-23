"""What the mission manager makes of a robot that cannot go on. Needs a sourced ROS 2 environment."""

import json
import time

import pytest

rclpy = pytest.importorskip("rclpy")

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
