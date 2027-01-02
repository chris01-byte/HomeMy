"""ROS-level test of the motion gate node with simulated inputs."""

import json
import math
import os
import pathlib
import time

import pytest
import rclpy
import yaml
from diagnostic_msgs.msg import DiagnosticStatus, KeyValue
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import JointState, LaserScan
from std_msgs.msg import Bool, Float32, Header, String
from std_srvs.srv import Trigger
from tf2_ros import StaticTransformBroadcaster

from homemy_motion_gate.motion_gate_node import MotionGateNode

GEOMETRY = (
    pathlib.Path(__file__).resolve().parents[2] / "homemy_description" / "config" / "geometry.yaml"
)
CONFIG = pathlib.Path(__file__).resolve().parents[1] / "config" / "motion_gate.yaml"
LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)


@pytest.fixture
def harness(request):
    context = rclpy.Context()
    rclpy.init(context=context, domain_id=int(os.environ.get("ROS_DOMAIN_ID", "77")) % 10 * 10 + 6)
    gate = MotionGateNode(
        context=context,
        parameter_overrides=[
            Parameter("geometry_file", value=str(GEOMETRY)),
            Parameter("clear_time_s", value=0.3),
            Parameter("protection_margin_m", value=0.03),
            Parameter("door_side_margin_min_m", value=0.005),
            *getattr(request, "param", []),
        ],
    )
    driver = rclpy.create_node("gate_test_driver", context=context)
    executor = SingleThreadedExecutor(context=context)
    executor.add_node(gate)
    executor.add_node(driver)

    broadcaster = StaticTransformBroadcaster(driver)
    transform = TransformStamped()
    transform.header.frame_id = "base_link"
    transform.child_frame_id = "lidar_link"
    transform.transform.translation.x = 0.0694
    transform.transform.translation.z = 0.1638
    transform.transform.rotation.w = 1.0
    broadcaster.sendTransform(transform)

    h = type("Harness", (), {})()
    h.driver = driver
    h.out = []
    h.status = []
    driver.create_subscription(Twist, "/cmd_vel", lambda m: h.out.append((m.linear.x, m.angular.z)), 10)
    driver.create_subscription(String, "/homemy/motion_gate/status_json", lambda m: h.status.append(json.loads(m.data)), LATCHED)
    pubs = {
        "mapping": driver.create_publisher(Bool, "/homemy/mapping_mode/active", LATCHED),
        "mission": driver.create_publisher(Bool, "/homemy/mission/drive_active", LATCHED),
        "lifecycle": driver.create_publisher(String, "/homemy/lifecycle/state", LATCHED),
        "estop": driver.create_publisher(Bool, "/homemy/safety/estop", 10),
        "teleop": driver.create_publisher(Twist, "/homemy/cmd_vel/teleop", 10),
        "scan": driver.create_publisher(LaserScan, "/scan_masked", qos_profile_sensor_data),
        "odom": driver.create_publisher(Odometry, "/odom", 10),
        "moved": driver.create_publisher(Header, "/homemy/localization/moved", 10),
        "nav": driver.create_publisher(Twist, "/homemy/cmd_vel/nav", 10),
        "ready": driver.create_publisher(Bool, "/homemy/localization/ready", 10),
        "door": driver.create_publisher(Float32, "/homemy/door_path/side_margin", 10),
        "leans": driver.create_publisher(Bool, "/homemy/door_path/leans", 10),
        "leads": driver.create_publisher(Bool, "/homemy/door_path/leads", 10),
        "steers": driver.create_publisher(Bool, "/table_approach/steers", 5),
        "drive": driver.create_publisher(String, "/homemy/drivebase/state_json", 10),
        "pmu": driver.create_publisher(DiagnosticStatus, "/pmu/status", 10),
        "link": driver.create_publisher(Bool, "/homemy/controller/link", 10),
        "app": driver.create_publisher(Twist, "/homemy/cmd_vel/app_pad", 10),
        "app_link": driver.create_publisher(Bool, "/homemy/app_pad/link", 10),
    }
    h.pmu, h.cuts, h.wheel_cuts = None, 0, 0            # (motion_state, estop_seq); how often everything, or only the wheels, should lose the power

    def cut(_request, response):
        h.cuts += 1
        h.pmu = ("LOCKED", h.pmu[1]) if h.pmu and h.obeys else h.pmu
        response.success = True
        return response

    def cut_the_wheels(_request, response):
        h.wheel_cuts += 1
        h.pmu = ("ARMS_ONLY", h.pmu[1]) if h.pmu and h.obeys and h.pmu[0] == "ENABLED" else h.pmu
        response.success, response.message = h.takes, "" if h.takes else "abgelehnt"
        return response

    h.obeys, h.takes = True, True
    driver.create_service(Trigger, "/pmu/motion_stop_now", cut)
    h.for_the_wheels = driver.create_service(Trigger, "/pmu/drive_stop_now", cut_the_wheels)
    h.pubs = pubs
    h.mission, h.posts, h.door, h.leads, h.leans = False, [], None, None, None             # posts: (x, y) in base_link
    h.wall_at = None
    h.wheels, h.strut = None, []                        # m that they have rolled ahead, None: nobody says; beams that a strut hides, degrees
    h.silent, h.sees, h.link, h.sure, h.steers = False, True, None, True, False
    h.command, h.app = (0.15, 0.0), None                # what the controller and the app press, h.app None: nobody has the app open

    def publish_inputs():
        pubs["mapping"].publish(Bool(data=not h.mission))
        pubs["mission"].publish(Bool(data=h.mission))
        pubs["ready"].publish(Bool(data=h.sure))
        if h.steers:
            pubs["steers"].publish(Bool(data=True))
        if h.door is not None:
            pubs["door"].publish(Float32(data=h.door))
        if h.leans is not None:
            pubs["leans"].publish(Bool(data=h.leans))
        if h.leads is not None:
            pubs["leads"].publish(Bool(data=h.leads))
        pubs["lifecycle"].publish(String(data="READY"))
        pubs["estop"].publish(Bool(data=False))
        if h.pmu is not None:
            pubs["pmu"].publish(DiagnosticStatus(values=[KeyValue(key=k, value=v) for k, v in zip(("motion_state", "estop_seq"), h.pmu)]))
        if h.link is not None:
            pubs["link"].publish(Bool(data=h.link))
        if not h.silent:
            twist = Twist()
            twist.linear.x, twist.angular.z = h.command
            pubs["nav" if h.mission else "teleop"].publish(twist)
        pubs["app_link"].publish(Bool(data=h.app is not None))
        if h.app is not None:
            twist = Twist()
            twist.linear.x, twist.angular.z = h.app
            pubs["app"].publish(twist)
        now = driver.get_clock().now().to_msg()
        if h.wheels is not None:
            odom = Odometry()
            odom.header.stamp, odom.pose.pose.position.x, odom.pose.pose.orientation.w = now, h.wheels, 1.0
            pubs["odom"].publish(odom)
        scan = LaserScan()
        scan.header.frame_id, scan.header.stamp = "lidar_link", now
        scan.angle_min = -math.pi
        scan.angle_increment = 2 * math.pi / 360
        scan.angle_max = math.pi - scan.angle_increment
        scan.range_min = 0.05
        scan.range_max = 10.0
        ranges = [5.0] * 360
        if h.wall_at is not None:
            for i in range(170, 191):  # straight ahead, +-10 degrees
                ranges[i] = h.wall_at
        for x, y in h.posts:
            ranges[round(math.degrees(math.atan2(y, x - 0.0694)) + 180)] = math.hypot(x - 0.0694, y)
        for i in h.strut:
            ranges[i + 180] = math.nan
        scan.ranges = ranges
        if h.sees:
            pubs["scan"].publish(scan)

    def run(seconds):
        end = time.monotonic() + seconds
        next_inputs = 0.0
        while time.monotonic() < end:
            if time.monotonic() >= next_inputs:
                publish_inputs()
                next_inputs = time.monotonic() + 0.05
            executor.spin_once(timeout_sec=0.01)

    h.run = run
    yield h
    executor.shutdown()
    gate.destroy_node()
    driver.destroy_node()
    rclpy.shutdown(context=context)


def test_mapping_command_passes_and_stops_on_release_silence_and_obstacle(harness):
    harness.run(1.5)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))
    assert harness.status[-1]["open"] is True
    assert harness.status[-1]["mode"] == "mapping"

    # Released direction pad: teleop sends zero, the robot stops.
    harness.command = (0.0, 0.0)
    harness.run(0.4)
    assert harness.out[-1] == (0.0, 0.0)

    # No controller messages at all: the last command goes stale, the gate closes.
    harness.command = (0.15, 0.0)
    harness.run(0.4)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))
    harness.silent = True
    harness.run(0.6)
    assert harness.out[-1] == (0.0, 0.0)
    assert "command_stale" in harness.status[-1]["reasons"]

    # Messages return: driving continues by itself.
    harness.silent = False
    harness.run(0.6)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))

    # A wall 20 cm ahead of the LiDAR: forward is blocked, reverse is allowed.
    harness.wall_at = 0.20
    harness.run(0.6)
    assert harness.out[-1] == (0.0, 0.0)
    assert harness.status[-1]["reasons"] in (["obstacle"], ["obstacle_clear_wait"])
    harness.command = (-0.1, 0.0)
    harness.run(0.8)
    assert harness.out[-1] == pytest.approx((-0.1, 0.0))


def test_it_listens_to_the_frames_only_until_it_knows_where_the_lidar_sits(harness):
    """Whatever turned or moved woke it, 40 times a second for nothing (2026-12-27)."""

    harness.run(1.5)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))            # it uses the scan, so it knows
    assert harness.driver.count_subscribers("/tf") == 0
    harness.wall_at = 0.20
    harness.run(0.6)
    assert harness.out[-1] == (0.0, 0.0)                            # and goes on using it


@pytest.mark.parametrize("harness", [[Parameter("controller_link_topic", value="/homemy/controller/link"),
                                      Parameter("protect_manual_driving", value=False)]], indirect=True)
def test_the_controller_must_be_heard(harness):
    """The driver of the joystick repeats the held direction all the time."""

    harness.run(1.0)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["controller_link_lost"]
    harness.link = True
    harness.run(0.6)
    assert harness.out[-1] == pytest.approx((0.15, 0.0)) and harness.status[-1]["open"] is True
    harness.link = False
    harness.run(0.3)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["controller_link_lost"]
    harness.link = True
    harness.run(0.3)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))
    harness.link = None                                 # the watchdog itself is gone
    harness.run(0.5)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["controller_link_lost"]


@pytest.mark.parametrize("harness", [[Parameter("controller_link_topic", value="/homemy/controller/link"),
                                      Parameter("app_pad_topic", value="/homemy/cmd_vel/app_pad"),
                                      Parameter("protect_manual_driving", value=False)]], indirect=True)
def test_without_a_controller_the_pad_of_the_app_drives_and_a_controller_that_presses_goes_first(harness):
    harness.app, harness.link = (0.0, 0.40), False
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.0, 0.40))
    assert (harness.status[-1]["open"], harness.status[-1]["steered_by"]) == (True, "app")
    harness.link = True
    harness.run(0.6)
    assert harness.out[-1] == pytest.approx((0.15, 0.0)) and harness.status[-1]["steered_by"] == "controller"
    harness.command = (0.0, 0.0)                        # the controller lies on the table
    harness.run(0.3)
    assert harness.out[-1] == pytest.approx((0.0, 0.40))
    harness.app, harness.link, silent = None, False, len(harness.out)           # the phone falls silent
    harness.run(0.4)
    assert sum(told != (0.0, 0.0) for told in harness.out[silent:]) <= 2, "at once"
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["steered_by"] is None


@pytest.mark.parametrize("harness", [[Parameter("protect_manual_driving", value=False)]], indirect=True)
def test_without_its_topic_the_pad_of_the_app_drives_nothing(harness):
    harness.app, harness.silent = (0.12, 0.0), True
    harness.run(1.0)
    assert set(harness.out) == {(0.0, 0.0)} and harness.status[-1]["reasons"] == ["command_stale"]


def test_the_owner_drives_by_hand_without_collision_protection():
    """Owner decision 2026-12-23; the values of the robot."""

    values = yaml.safe_load(CONFIG.read_text())["motion_gate"]["ros__parameters"]
    assert values["protect_manual_driving"] is False and values["mapping_max_linear_mps"] == 0.20
    assert values["controller_link_topic"] == "/homemy/controller/link"     # and stops when the controller is lost (2026-12-25)
    assert values["app_pad_topic"] == "/homemy/cmd_vel/app_pad"             # and may drive with the app (2026-12-28)


@pytest.mark.parametrize("harness", [[Parameter("protect_manual_driving", value=False)]], indirect=True)
def test_without_protection_the_controller_drives_at_a_wall_and_without_a_scan_but_a_mission_does_not(harness):
    harness.wall_at = 0.20
    harness.run(1.5)
    assert harness.out[-1] == pytest.approx((0.15, 0.0)) and harness.status[-1]["protected"] is False
    harness.sees = False
    harness.run(0.6)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))
    harness.silent = True                               # letting go or losing the controller stops as before
    harness.run(0.6)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["command_stale"]
    harness.silent, harness.sees, harness.mission = False, True, True
    harness.run(0.8)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["protected"] is True
    assert harness.status[-1]["reasons"] in (["obstacle"], ["obstacle_clear_wait"])


def test_the_smaller_margin_beside_a_door_counts_only_slowly_only_in_a_mission_and_only_while_it_is_told(harness):
    harness.posts = [(x, s * 0.33) for x in (-0.03, -0.02, -0.01, 0.0) for s in (1, -1)]      # 2 cm beside the arms, just ahead
    harness.mission, harness.command = True, (0.05, 0.0)
    harness.run(1.5)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["obstacle"]
    assert harness.status[-1]["side_margin_m"] == pytest.approx(0.03)

    harness.door = 0.01
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.05, 0.0)) and harness.status[-1]["side_margin_m"] == pytest.approx(0.01)
    harness.door = 0.0001                               # however little is asked for, 0.5 cm stay
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.05, 0.0)) and harness.status[-1]["side_margin_m"] == pytest.approx(0.005)

    harness.command = (0.08, 0.0)
    harness.run(0.5)
    assert harness.out[-1] == (0.0, 0.0)
    harness.command = (0.05, 0.0)
    for nonsense in (math.nan, -1.0, 0.0):
        harness.door = nonsense
        harness.run(0.8)
        assert harness.out[-1] == (0.0, 0.0), nonsense

    harness.door = 0.01
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.05, 0.0))
    harness.door = None                                 # door_path has gone silent
    harness.run(1.0)
    assert harness.out[-1] == (0.0, 0.0)

    harness.door, harness.mission = 0.01, False         # with the controller the usual margin counts
    harness.run(1.0)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["mode"] == "mapping"


def test_where_door_path_says_that_it_leans_the_side_margin_holds_although_nothing_comes_closer(harness):
    harness.posts = [(x, -0.322) for x in (-0.05, -0.045, -0.04)]           # 12 mm beside the right arm, and so it stays straight on
    harness.mission, harness.command, harness.door = True, (0.05, 0.0), 0.0135
    for leans, goes in ((None, True), (True, False), (False, True)):
        harness.leans = leans
        harness.run(1.2)
        assert (harness.out[-1] == pytest.approx((0.05, 0.0))) is goes, leans
    harness.leans, harness.command = True, (-0.05, 0.0)
    harness.run(1.2)
    assert harness.out[-1] == pytest.approx((-0.05, 0.0))


@pytest.mark.parametrize("wheels", [True, False])
def test_what_got_behind_a_strut_of_the_lidar_on_the_way_back_still_holds_it(harness, wheels):
    """The arm came against the corner of a wall that had been in view until 8 cm before (home w1_4, whole software, GitHub, 2026-12-30)."""

    corner = [(-0.33, 0.295), (-0.33, 0.300), (-0.33, 0.305)]           # 19 cm behind the left arm, just inside its outer edge
    harness.mission, harness.command, harness.strut = True, (-0.05, 0.0), range(126, 139)
    harness.posts, harness.wheels = corner, 0.0 if wheels else None
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((-0.05, 0.0))               # still far enough
    for i in range(1, 13):
        harness.wheels, harness.posts = -0.01 * i if wheels else None, [(x + 0.01 * i, y) for x, y in corner]
        harness.run(0.2)
    assert harness.out[-1] == ((0.0, 0.0) if wheels else pytest.approx((-0.05, 0.0)))
    harness.command = (0.05, 0.0)                                       # away from it is always possible
    harness.run(0.8)
    assert harness.out[-1] == pytest.approx((0.05, 0.0))
    harness.command, harness.posts = (-0.05, 0.0), []
    harness.pubs["moved"].publish(Header(frame_id="moved"))             # somebody has put it elsewhere
    harness.run(0.8)
    assert harness.out[-1] == pytest.approx((-0.05, 0.0))


def test_when_door_path_falls_silent_while_it_leads_through_a_door_the_robot_stands_until_it_is_back(harness):
    harness.mission, harness.command, harness.leads = True, (0.05, 0.0), True
    harness.run(1.5)
    assert harness.out[-1] == pytest.approx((0.05, 0.0))
    harness.leads = None                                # it has crashed
    harness.run(1.5)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["door_path_silent"]
    harness.leads = True
    harness.run(0.5)
    assert harness.out[-1] == pytest.approx((0.05, 0.0))
    harness.leads = False                               # out of the door: from now on it may be silent
    harness.run(0.3)
    harness.leads = None
    harness.run(1.5)
    assert harness.out[-1] == pytest.approx((0.05, 0.0))


def test_only_while_the_table_approach_steers_it_drives_without_a_trusted_position(harness):
    harness.mission, harness.command, harness.sure = True, (-0.05, 0.0), False
    harness.run(1.5)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["localization_not_ready"]
    harness.steers = True
    harness.run(0.5)
    assert harness.out[-1] == pytest.approx((-0.05, 0.0))
    harness.steers = False
    harness.run(0.8)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["localization_not_ready"]


def test_a_stop_that_is_over_within_one_cycle_holds_until_the_pad_is_let_go(harness):
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))
    for pressed in (True, False):           # both wait in the queue when the gate looks
        harness.pubs["estop"].publish(Bool(data=pressed))
    harness.run(1.0)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["after_estop"]
    harness.command = (0.0, 0.0)
    harness.run(0.3)
    harness.command = (0.15, 0.0)
    harness.run(0.3)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))


def test_motors_that_had_no_power_end_the_order_but_what_the_drive_says_first_does_not(harness):
    def drive_says(since):
        harness.pubs["drive"].publish(String(data=json.dumps({"motors_on_since": since})))
        harness.run(0.4)
        return harness.out[-1][0] > 0.1

    harness.mission = True
    harness.run(1.0)
    # The first word may be old: the gate has just been restarted. After that the drive restarts and has noticed nothing.
    assert drive_says(100.0) and drive_says(100.0) and drive_says(None) and drive_says(100.0)
    assert not drive_says(200.0) and harness.status[-1]["reasons"] == ["after_motor_power_loss"]
    assert not drive_says(200.0)
    harness.mission = False                 # the mission manager has ended the order
    harness.run(0.3)
    harness.mission = True                  # a new one
    assert drive_says(200.0)
    harness.pubs["drive"].publish(String(data="no JSON"))
    assert drive_says(200.0)


def test_the_first_loss_of_motor_power_after_the_start_counts(harness):
    harness.mission = True
    for since in (None, 100.0):             # an order was given while the switch was off; now somebody turns it on
        harness.pubs["drive"].publish(String(data=json.dumps({"motors_on_since": since})))
        harness.run(1.0)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["after_motor_power_loss"]


def test_a_motor_that_does_not_turn_as_told_ends_the_order(harness):
    def drive_says(since):
        harness.pubs["drive"].publish(String(data=json.dumps({"ready": True, "motor_fault_since": since})))
        harness.run(0.4)
        return harness.out[-1][0] > 0.1

    harness.mission = True
    harness.run(1.0)
    assert drive_says(100.0) and drive_says(None)       # an old one, and the drive has been restarted
    assert not drive_says(200.0) and harness.status[-1]["reasons"] == ["after_motor_fault"]
    assert not drive_says(200.0)
    harness.mission = False                             # the mission manager has ended the order
    harness.run(0.3)
    harness.mission = True                              # a new one may try again
    assert drive_says(200.0) and not drive_says(300.0)


WITH_PMU = pytest.mark.parametrize("harness", [[Parameter("pmu_status_topic", value="/pmu/status")]], indirect=True)


@WITH_PMU
def test_with_a_pmu_nothing_moves_unless_it_has_enabled_motion_and_that_is_only_a_pause(harness):
    """It lays the arms down for up to 20 s before it cuts the power. The robot drove on all that time (chain test, 2026-12-25)."""

    harness.mission = True
    for pmu, drives in ((None, False), (("LOCKED", "4"), False), (("ENABLED", "4"), True), (("STOPPING_PLANNED", "4"), False),
                        (("LOCKED", ""), False), (("ENABLED", ""), True), (("ENABLED", "4"), True), (("", ""), False)):
        harness.pmu = pmu
        harness.run(0.6)
        assert (harness.out[-1][0] > 0.1) is drives, pmu
        assert harness.status[-1]["reasons"] == ([] if drives else ["pmu_not_enabled"]), pmu
    harness.pmu = ("ENABLED", "4")
    harness.run(0.6)
    harness.pmu = None                                  # its status stops coming
    harness.run(1.5)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["pmu_not_enabled"]


@WITH_PMU
def test_with_a_pmu_its_count_tells_of_an_emergency_stop_and_the_power_of_the_motors_does_not(harness):
    harness.mission, harness.pmu = True, ("ENABLED", "4")
    for since in (100.0, 200.0):                        # every enable gives the motors their power back
        harness.pubs["drive"].publish(String(data=json.dumps({"motors_on_since": since})))
        harness.run(0.6)
        assert harness.out[-1][0] > 0.1
    harness.pmu = ("ENABLED", "9")                      # pressed and released while its service was away
    harness.run(0.6)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["after_estop"]
    harness.mission = False                             # the mission manager has ended the order
    harness.run(0.3)
    harness.mission = True                              # a new one
    harness.run(0.6)
    assert harness.out[-1][0] > 0.1


def drive_says(harness, ready=True, **what):
    for _ in range(2):
        harness.pubs["drive"].publish(String(data=json.dumps({"ready": ready, **what})))
        harness.run(0.3)


@WITH_PMU
def test_a_wheel_that_nobody_can_stop_loses_its_power_and_raised_arms_keep_theirs(harness):
    harness.mission, harness.pmu = True, ("ENABLED", "4")
    drive_says(harness, turning="both")
    assert harness.wheel_cuts == 0
    drive_says(harness, ready=False, turning="left", cannot_stop="left")
    assert harness.wheel_cuts == 1 and harness.pmu[0] == "ARMS_ONLY" and "pmu_not_enabled" in harness.status[-1]["reasons"]
    # Somebody enables motion again. The motors do not answer at once, and that is no reason to cut the power again.
    harness.pmu = ("ENABLED", "4")
    drive_says(harness, ready=False, turning="left", cannot_stop="left")
    assert harness.wheel_cuts == 1
    drive_says(harness, turning=None, cannot_stop=None)
    drive_says(harness, turning="both")
    harness.run(1.1)                                    # the drive program dies while the wheels turn
    assert harness.wheel_cuts == 1
    harness.run(0.8)
    assert harness.wheel_cuts == 2 and harness.pmu[0] == "ARMS_ONLY"
    harness.run(0.7)
    assert harness.wheel_cuts == 2 and harness.cuts == 0


@WITH_PMU
@pytest.mark.parametrize("trouble", ["refuses", "does nothing", "has no such service"])
def test_if_the_pmu_does_not_stop_the_wheels_alone_everything_loses_its_power(harness, trouble):
    harness.mission, harness.pmu = True, ("ENABLED", "4")
    harness.takes = trouble != "refuses"
    if trouble == "has no such service":
        harness.driver.destroy_service(harness.for_the_wheels)
    harness.obeys = False
    drive_says(harness, turning="both")
    drive_says(harness, ready=False, turning="left", cannot_stop="left")
    drive_says(harness, ready=False, turning="left", cannot_stop="left")
    assert harness.wheel_cuts == (trouble != "has no such service") and harness.cuts >= 2       # asked again as long as nothing happens
    harness.obeys = True
    harness.run(0.7)
    assert harness.pmu[0] == "LOCKED"
    asked = harness.cuts
    harness.run(0.7)
    assert harness.cuts == asked


@WITH_PMU
def test_in_a_planned_stop_the_wheels_lose_their_power_and_the_arms_go_on_going_down(harness):
    """The motion state does not say then that the wheels are off. If everything went after all, the arms would drop halfway."""

    harness.mission, harness.pmu = True, ("STOPPING_PLANNED", "4")
    drive_says(harness, ready=False, turning="left", cannot_stop="left")
    harness.run(1.0)
    assert (harness.wheel_cuts, harness.cuts) == (1, 0)


@WITH_PMU
@pytest.mark.parametrize("program, still_open, cut_after_s", [(42, [], None), (42, [1], 0.0), (42, None, 1.5), (41, [], 1.5)])
def test_when_the_drive_program_dies_its_guard_decides_about_the_power(harness, tmp_path, program, still_open, cut_after_s):
    """The power went although both wheels stood (measured by the PMU session, 2026-12-26; then raised arms dropped with it). The guard
    writes down which wheel did not confirm its stop. As long as it has not, or for another program, only the time counts."""

    note = tmp_path / "note"
    harness.mission, harness.pmu = True, ("ENABLED", "4")
    for _ in range(2):
        harness.pubs["drive"].publish(String(data=json.dumps({"ready": True, "turning": "both", "stop_note": str(note), "pid": 42})))
        harness.run(0.2)
    note.write_text(json.dumps({"boot": "", "driver": program, "open": still_open}))
    harness.run(0.7)
    assert (harness.pmu[0] == "ARMS_ONLY") == (cut_after_s == 0.0)
    harness.run(1.2)
    assert (harness.pmu[0] == "ARMS_ONLY") == (cut_after_s is not None) and harness.cuts == 0


@WITH_PMU
def test_a_drive_program_that_ends_while_the_wheels_stand_costs_no_power(harness):
    harness.mission, harness.pmu = True, ("ENABLED", "4")
    harness.pubs["drive"].publish(String(data=json.dumps({"ready": True, "turning": None, "cannot_stop": None})))
    harness.run(2.0)
    assert harness.wheel_cuts == harness.cuts == 0 and harness.status[-1]["reasons"] == ["drive_not_ready"]


def test_without_a_pmu_nobody_is_asked_to_cut_the_power(harness):
    harness.mission, harness.pmu = True, ("ENABLED", "4")
    harness.pubs["drive"].publish(String(data=json.dumps({"ready": False, "turning": "left", "cannot_stop": "left"})))
    harness.run(0.7)
    assert harness.wheel_cuts == harness.cuts == 0 and harness.out[-1] == (0.0, 0.0)
    assert harness.status[-1]["reasons"] == ["drive_not_ready", "wheel_cannot_be_stopped"]


def test_without_a_pmu_nobody_waits_for_one(harness):
    harness.pmu = ("LOCKED", "4")
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.15, 0.0))


def test_output_is_zero_at_a_fixed_rate_without_inputs():
    context = rclpy.Context()
    rclpy.init(context=context, domain_id=int(os.environ.get("ROS_DOMAIN_ID", "77")) % 10 * 10 + 7)
    gate = MotionGateNode(context=context, parameter_overrides=[Parameter("geometry_file", value=str(GEOMETRY))])
    listener = rclpy.create_node("zero_listener", context=context)
    received = []
    listener.create_subscription(Twist, "/cmd_vel", lambda m: received.append((m.linear.x, m.angular.z)), 10)
    executor = SingleThreadedExecutor(context=context)
    executor.add_node(gate)
    executor.add_node(listener)
    try:
        end = time.monotonic() + 1.2
        while time.monotonic() < end:
            executor.spin_once(timeout_sec=0.01)
        assert len(received) >= 10
        assert set(received) == {(0.0, 0.0)}
    finally:
        executor.shutdown()
        gate.destroy_node()
        listener.destroy_node()
        rclpy.shutdown(context=context)


def test_missing_geometry_is_refused():
    context = rclpy.Context()
    rclpy.init(context=context, domain_id=int(os.environ.get("ROS_DOMAIN_ID", "77")) % 10 * 10 + 8)
    try:
        with pytest.raises(ValueError):
            MotionGateNode(context=context)
    finally:
        rclpy.shutdown(context=context)


@pytest.mark.parametrize("harness", [[Parameter("arm_joint_topics", value=["/arm_rechts/joint_states", "/arm_links/joint_states"])]], indirect=True)
def test_a_hand_that_carries_makes_the_robot_longer_and_an_arm_in_the_way_holds_it(harness):
    said, arms, angles = [], {}, {"rechts": (0, 0, 0, 0, 0, 0), "links": (0, 0, 0, 0, 0, 0)}
    harness.driver.create_subscription(Bool, "/homemy/motion_gate/hands_ahead", lambda m: said.append(m.data), LATCHED)
    for arm in angles:
        arms[arm] = harness.driver.create_publisher(JointState, f"/arm_{arm}/joint_states", qos_profile_sensor_data)

    def report():
        for arm, degrees in angles.items():
            if degrees is not None:
                arms[arm].publish(JointState(name=[f"arm_j{i}" for i in range(1, 7)], position=[math.radians(v) for v in degrees]))

    harness.driver.create_timer(0.05, report)
    harness.mission, harness.command, harness.posts = True, (0.10, 0.0), [(0.33, 0.24), (0.33, 0.255), (0.33, 0.225)]       # a post 12 cm before the hand
    harness.run(1.5)
    assert harness.out[-1] == pytest.approx((0.10, 0.0)) and harness.status[-1]["hands_ahead"] is False and said[-1] is False

    angles["rechts"] = (0, 0, 5, 25, 90, 65)
    harness.run(0.8)
    assert harness.out[-1] == (0.0, 0.0) and harness.status[-1]["reasons"] == ["obstacle"] and said[-1] is True
    harness.posts = []
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.10, 0.0))
    assert harness.status[-1]["arms"] == {"/arm_rechts/joint_states": "carrying", "/arm_links/joint_states": "hanging"}

    angles["links"] = (0, 35, 0, 90, 90, -20)
    harness.run(0.8)
    assert harness.out[-1] == (0.0, 0.0) and "arm_reaches_out" in harness.status[-1]["reasons"]
    angles["links"] = None
    harness.run(1.0)
    assert "arms_silent" in harness.status[-1]["reasons"]
    angles.update(rechts=(0, 0, 0, 0, 0, 0), links=(0, 0, 0, 0, 0, 0))
    harness.run(1.0)
    assert harness.out[-1] == pytest.approx((0.10, 0.0)) and said[-1] is False

    # Before the battery is empty an arm lays itself down. Its angles alone would tell of it seconds later.
    guard = harness.driver.create_publisher(String, "/arm_links/arm/waechter", QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    for state, stands in (("geregelt", False), ("senkt", True), ("senkt, aber kaputt", True), ("aus", False)):
        guard.publish(String(data=json.dumps({"zustand": state}) if "kaputt" not in state else "{"))
        harness.run(0.8)
        assert (harness.out[-1] == (0.0, 0.0)) is stands and ("arm_goes_down" in harness.status[-1]["reasons"]) is stands
