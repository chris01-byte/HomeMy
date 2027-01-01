"""Nav2's real bt_navigator with the tree of HomeMy; planner, doors, and controller are stand-ins. What counts as arrived?"""

import math
import os
import pathlib
import signal
import subprocess
import threading
import time

import pytest

rclpy = pytest.importorskip("rclpy")

from action_msgs.msg import GoalStatus                                          # noqa: E402
from ament_index_python.packages import PackageNotFoundError, get_package_prefix  # noqa: E402
from geometry_msgs.msg import PoseStamped, TransformStamped                     # noqa: E402
from lifecycle_msgs.msg import Transition                                       # noqa: E402
from lifecycle_msgs.srv import ChangeState                                      # noqa: E402
from nav2_msgs.action import ComputePathToPose, FollowPath, NavigateToPose, SmoothPath  # noqa: E402
from nav2_msgs.srv import IsPathValid                                           # noqa: E402
from nav_msgs.msg import Path                                                   # noqa: E402
from rclpy.action import ActionClient, ActionServer                             # noqa: E402
from rclpy.executors import MultiThreadedExecutor                               # noqa: E402
from rclpy.qos import DurabilityPolicy, QoSProfile                              # noqa: E402
from std_msgs.msg import String                                                 # noqa: E402
from tf2_ros import TransformBroadcaster                                        # noqa: E402

CONFIG = pathlib.Path(__file__).resolve().parents[1] / "config"
GOAL = 1.0


class Robot:
    """Everything around the tree. ``drives`` says how each FollowPath ends: ("aborted" or "succeeded", x and yaw of the robot then)."""

    def __init__(self) -> None:
        self.node = rclpy.create_node("around_the_tree")
        self.drives, self.asked, self.plans, self.takes, self.words, self.finds, self.driven = [], 0, 0, 0.6, [], 9, None
        self.behind = None                      # the way that door_path finds from further back
        self.covered, self.ends = 0, None       # so often something lies on the goal, and where the path ended that was followed last
        self.questions, self.dies_at, self.gone = 0, None, threading.Event()     # door_path crashes while it works on this question
        self.x, self.yaw = 0.0, 0.0
        node = self.node
        self.word = node.create_publisher(String, "/homemy/door_path/plan",
                                          QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.checker = node.create_publisher(String, "/homemy/door_path/goal_checker",
                                             QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
        self.checkers = []                      # the goal checker of each FollowPath
        self.tf = TransformBroadcaster(node)
        node.create_timer(0.02, self._tell)
        self.parts = [ActionServer(node, ComputePathToPose, "compute_path_to_pose", self._plan),
                      ActionServer(node, SmoothPath, "door_path", self._doors),
                      ActionServer(node, ComputePathToPose, "plan_from_behind", self._plan_from_behind),
                      ActionServer(node, FollowPath, "follow_path", self._follow),
                      node.create_service(IsPathValid, "is_path_valid", self._valid)]
        self.change = node.create_client(ChangeState, "/bt_navigator/change_state")
        self.client = ActionClient(node, NavigateToPose, "/navigate_to_pose")
        self.executor = MultiThreadedExecutor(4)
        self.executor.add_node(node)

    def _tell(self) -> None:
        t = TransformStamped()
        t.header.frame_id, t.child_frame_id, t.header.stamp = "map", "base_link", self.node.get_clock().now().to_msg()
        t.transform.translation.x = self.x
        t.transform.rotation.z, t.transform.rotation.w = math.sin(self.yaw / 2), math.cos(self.yaw / 2)
        self.tf.sendTransform(t)

    def _plan(self, handle):
        self.plans += 1
        exact = handle.request.planner_id == "Centred"
        self.covered -= exact
        if self.plans > self.finds or exact and self.covered >= 0:
            handle.abort()
            return ComputePathToPose.Result(error_code=ComputePathToPose.Result.NO_VALID_PATH)
        path = Path(header=handle.request.goal.header)
        for k in range(5):
            pose = PoseStamped(header=path.header)
            pose.pose.position.x, pose.pose.orientation.w = self.x + (GOAL - (0.0 if exact else 0.3) - self.x) * k / 4, 1.0
            pose.pose.position.y = 0.01 * self.plans                    # to tell them apart
            path.poses.append(pose)
        handle.succeed()
        return ComputePathToPose.Result(path=path)

    def _plan_from_behind(self, handle):
        if self.behind is None:
            handle.abort()
            return ComputePathToPose.Result(error_code=ComputePathToPose.Result.NO_VALID_PATH)
        self.plans, self.finds, finds = self.behind, 99, self.finds
        result = self._plan(handle)
        self.finds = finds
        return result

    def _doors(self, handle):
        self.questions += 1
        if self.questions == self.dies_at:
            self.gone.wait(30.0)
        self.word.publish(String(data=self.words.pop(0) if self.words else "keep"))
        self.driven = round(100 * handle.request.path.poses[0].pose.position.y)
        self.ends = handle.request.path.poses[-1].pose.position.x
        handle.succeed()
        return SmoothPath.Result(path=handle.request.path, was_completed=True)

    def _valid(self, _request, response):
        response.is_valid = True
        return response

    def _follow(self, handle):
        self.checkers.append(handle.request.goal_checker_id)
        time.sleep(self.takes - 0.2)
        how, self.x, self.yaw = self.drives[min(self.asked, len(self.drives) - 1)]
        self.asked += 1
        time.sleep(0.2)
        if how == "aborted":
            handle.abort()
            return FollowPath.Result(error_code=FollowPath.Result.FAILED_TO_MAKE_PROGRESS)
        handle.succeed()
        return FollowPath.Result()

    def wait(self, done, seconds: float, what: str):
        end = time.monotonic() + seconds
        while not done():
            assert time.monotonic() < end, what
            self.executor.spin_once(timeout_sec=0.05)

    def navigate(self, *drives):
        """(status, error code, number of times that the controller was asked)."""

        self.drives, self.asked, self.plans, self.x, self.yaw = list(drives), 0, 0, 0.0, 0.0
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id, goal.pose.pose.position.x, goal.pose.pose.orientation.w = "map", GOAL, 1.0
        goal.pose.header.stamp = self.node.get_clock().now().to_msg()       # else it is the same goal as before, and its path still holds
        sent = self.client.send_goal_async(goal)
        self.wait(sent.done, 10.0, "goal not answered")
        assert sent.result().accepted
        result = sent.result().get_result_async()
        self.wait(result.done, 30.0, "no result")
        return result.result().status, result.result().result.error_code, self.asked


@pytest.fixture(scope="module")
def robot():
    try:
        program = pathlib.Path(get_package_prefix("nav2_bt_navigator")) / "lib" / "nav2_bt_navigator" / "bt_navigator"
    except PackageNotFoundError:
        pytest.skip("needs Nav2")
    rclpy.init()
    robot = Robot()
    process = subprocess.Popen([str(program), "--ros-args", "--params-file", str(CONFIG / "nav2.yaml"), "-p",
                                f"default_nav_to_pose_bt_xml:={CONFIG / 'navigate_to_pose_no_recovery.xml'}"],
                               env=dict(os.environ), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        robot.wait(robot.change.service_is_ready, 30.0, "bt_navigator does not start")
        for step in (Transition.TRANSITION_CONFIGURE, Transition.TRANSITION_ACTIVATE):
            answer = robot.change.call_async(ChangeState.Request(transition=Transition(id=step)))
            robot.wait(answer.done, 30.0, f"transition {step}")
            assert answer.result().success
        robot.wait(robot.client.server_is_ready, 10.0, "no action server")
        yield robot
    finally:
        process.send_signal(signal.SIGINT)
        process.wait(10)
        robot.node.destroy_node()
        rclpy.shutdown()


def test_a_drive_that_reaches_the_goal_has_arrived(robot):
    assert robot.navigate(("succeeded", GOAL - 0.12, 0.1)) == (GoalStatus.STATUS_SUCCEEDED, 0, 1)


def test_it_plans_anew_only_when_door_path_asks_for_it(robot):
    """Something new stood 0.32 m beside the path. That is valid for the planner, and the robot drove on until it stood beside it
    (whole software, Zuhause 3, 2026-12-25)."""

    robot.takes = 3.6
    try:
        for words, finds, plans, driven in (([], 9, 1, 1), (["keep", "anew"], 9, 2, 2), (["keep", "anew"], 1, 2, 1)):
            robot.words, robot.finds = list(words), finds
            assert robot.navigate(("succeeded", GOAL - 0.12, 0.1))[:2] == (GoalStatus.STATUS_SUCCEEDED, 0)
            assert (robot.plans, robot.driven) == (plans, driven)       # where the planner finds no other, the old path still holds
    finally:
        robot.takes, robot.finds = 0.6, 9


def test_a_path_that_ends_beside_the_goal_is_kept_only_until_there_is_a_whole_one(robot):
    """A point in the air lay on the goal for a moment. The other planner led to 23 cm beside it, that path stayed valid, and the robot stood
    at its end for 20 s although the goal was free again (whole software, Zuhause 2, 2026-12-28)."""

    robot.takes = 3.6
    try:
        for covered, ends in ((1, GOAL), (2, GOAL), (99, GOAL - 0.3)):
            robot.covered = covered
            assert robot.navigate(("succeeded", GOAL - 0.12, 0.1))[:2] == (GoalStatus.STATUS_SUCCEEDED, 0)
            assert robot.ends == pytest.approx(ends)
    finally:
        robot.takes, robot.covered = 0.6, 0


def test_where_no_way_begins_door_path_is_asked_for_one_from_further_back(robot):
    """The robot stood with its nose at a wall, and every order failed (whole software, 2026-12-25)."""

    robot.finds = 0
    try:
        assert robot.navigate(("succeeded", GOAL - 0.12, 0.1)) == (GoalStatus.STATUS_ABORTED, ComputePathToPose.Result.NO_VALID_PATH, 0)
        robot.behind = 6
        assert robot.navigate(("succeeded", GOAL - 0.12, 0.1)) == (GoalStatus.STATUS_SUCCEEDED, 0, 1) and robot.driven == 7
    finally:
        robot.finds, robot.behind = 9, None


def test_a_path_that_only_led_out_of_a_narrow_place_does_not_hold_any_more_at_its_end(robot):
    """The robot stood at its end for 41 s, up to three times in a row: it had arrived there each time (round 8 of the counter-check, 2026-12-30)."""

    robot.words, robot.finds, began = ["keep", "over"], 1, time.monotonic()
    try:
        assert robot.navigate(("succeeded", 0.1, 0.0)) == (GoalStatus.STATUS_ABORTED, ComputePathToPose.Result.NO_VALID_PATH, 2)
        assert time.monotonic() - began < 8.0                               # nobody finds a way: then the drive has failed, and that at once
        robot.words, robot.finds = ["keep", "over"], 9
        assert robot.navigate(("succeeded", 0.1, 0.0), ("succeeded", 0.1, 0.0), ("succeeded", GOAL - 0.12, 0.1)) == (GoalStatus.STATUS_SUCCEEDED, 0, 3)
        assert robot.driven == 2
    finally:
        robot.words, robot.finds = [], 9


def test_door_path_says_which_goal_checker_holds(robot):
    """Where the approach to a table begins it has to come closer than in a room, and to stand straight."""

    assert robot.navigate(("succeeded", GOAL - 0.12, 0.1))[:2] == (GoalStatus.STATUS_SUCCEEDED, 0) and set(robot.checkers) == {"goal_checker"}
    robot.checker.publish(String(data="at_a_table"))
    robot.takes = 2.5                                                       # a new one counts at the next answer, a second later
    try:
        assert robot.navigate(("succeeded", GOAL - 0.06, 0.03))[:2] == (GoalStatus.STATUS_SUCCEEDED, 0) and robot.checkers[-1] == "at_a_table"
    finally:
        robot.takes = 0.6
        robot.checker.publish(String(data="goal_checker"))


def test_a_question_to_door_path_that_is_never_answered_is_asked_again(robot):
    """It crashed while it worked on an answer. The tree waited for that without an end, and the robot followed its old path, past the goal,
    until the L2 stopped it (whole software, 2026-12-26)."""

    robot.takes, robot.questions, robot.dies_at = 10.0, 0, 2
    try:
        assert robot.navigate(("succeeded", GOAL - 0.12, 0.1))[:2] == (GoalStatus.STATUS_SUCCEEDED, 0)
        assert robot.questions > 3
    finally:
        robot.gone.set()
        robot.takes, robot.dies_at = 0.6, None


def test_a_drive_that_breaks_off_beside_the_goal_says_so(robot):
    """The tree counts it as arrived all the same. Only the error code tells that the robot may still look anywhere; the mission manager
    then tries again (homemy_mission). The L2 session found it up to 73 degrees askew (simulation, 2026-12-24)."""

    result = robot.navigate(("aborted", GOAL - 0.12, math.radians(73.0)))
    assert result == (GoalStatus.STATUS_SUCCEEDED, FollowPath.Result.FAILED_TO_MAKE_PROGRESS, 1)


def test_a_drive_that_breaks_off_on_the_way_has_failed(robot):
    result = robot.navigate(("aborted", GOAL - 0.30, 0.0))
    assert result == (GoalStatus.STATUS_ABORTED, FollowPath.Result.FAILED_TO_MAKE_PROGRESS, 1)


def test_a_way_that_ends_in_front_of_a_door_goes_on_after_a_moment(robot):
    way = ("succeeded", 0.4, 0.0), ("succeeded", 0.4, 0.0), ("succeeded", GOAL - 0.05, 0.0)
    assert robot.navigate(*way) == (GoalStatus.STATUS_SUCCEEDED, 0, 3)
