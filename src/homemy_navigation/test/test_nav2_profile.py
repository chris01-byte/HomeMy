"""Static checks of the Nav2 profile against the robot model and the motion gate."""

import ast
import math
import pathlib
import re
import time
import xml.etree.ElementTree as ET

import yaml

from homemy_navigation.door_path import AIMS_AT, AIMS_FROM, GATE_SEES, TURNS_FROM, Limits
from homemy_navigation.door_path_node import ASKS_EVERY

PACKAGE = pathlib.Path(__file__).resolve().parents[1]
SRC = PACKAGE.parent
NAV2 = yaml.safe_load((PACKAGE / "config" / "nav2.yaml").read_text())
GEOMETRY = yaml.safe_load((SRC / "homemy_description" / "config" / "geometry.yaml").read_text())
GATE = yaml.safe_load((SRC / "homemy_motion_gate" / "config" / "motion_gate.yaml").read_text())[
    "motion_gate"]["ros__parameters"]
LAUNCH = (PACKAGE / "launch" / "navigation.launch.py").read_text()
DOOR_NODE = (PACKAGE / "homemy_navigation" / "door_path_node.py").read_text()


def footprints():
    """The local costmap, where the controller checks every move, knows the real outline."""

    params = NAV2["local_costmap"]["local_costmap"]["ros__parameters"]
    yield "local_costmap", ast.literal_eval(params["footprint"]), params["footprint_padding"]


def test_the_planners_circle_leaves_doors_open_but_no_gap_that_is_much_too_narrow():
    """A cell is closed up to the radius from a wall cell. Both walls may be drawn a whole cell too far inside.

    On two maps of the same home a door of 0.68 m was 0.60 and 0.63 m wide. The position is up to 6 cm off, and then the scan
    draws one post so much further inside. With 0.27 m, exactly 9 cells, no way was left (simulation, 2026-12-24)."""

    params = NAV2["global_costmap"]["global_costmap"]["ros__parameters"]
    assert "footprint" not in params
    radius, cell = params["robot_radius"], params["resolution"]
    closed = 2 * math.floor(radius / cell + 1e-9)                                # cells beside both walls of a gap
    for door in (0.68, 0.80):
        assert math.floor(door / cell) - 2 - closed >= 2, door
    assert round((0.60 - 0.06) / cell) - closed >= 1                            # drawn narrow, and the position 6 cm off
    assert (closed + 1) * cell > Limits().narrowest - Limits().map_error        # door_path knows every gap it lets through
    assert 0.0 < GEOMETRY["hanging_arms"]["y_outer"] - radius <= 0.05
    scan = params["obstacle_layer"]["scan"]
    assert scan["obstacle_max_range"] <= 3.0 < scan["raytrace_max_range"]


def rounded_outline_distance(x, y):
    o = GEOMETRY["base_outline"]
    r = o["corner_radius"]
    cx = (o["x_max"] + o["x_min"]) / 2
    hx = (o["x_max"] - o["x_min"]) / 2 - r
    hy = o["y_half"] - r
    qx, qy = abs(x - cx) - hx, abs(y) - hy
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - r


def test_footprint_vertices_lie_on_the_base_or_on_the_hanging_arms():
    arms = GEOMETRY["hanging_arms"]
    corners = {(x, s * arms["y_outer"]) for x in (arms["x_min"], arms["x_max"]) for s in (1, -1)}
    for name, polygon, _ in footprints():
        assert len(polygon) >= 8, name
        assert corners <= {tuple(p) for p in polygon}, name
        for x, y in polygon:
            assert (x, y) in corners or abs(rounded_outline_distance(x, y)) < 1e-3, (name, x, y)


def test_footprint_covers_the_rounded_corners():
    """The chords cut into the corners; together with the padding at most 2 mm of the base may stick out."""

    o = GEOMETRY["base_outline"]
    r, cx = o["corner_radius"], (o["x_max"] + o["x_min"]) / 2
    hx, hy = (o["x_max"] - o["x_min"]) / 2 - r, o["y_half"] - r
    base = [(cx + sx * (hx + r * math.cos(a)), sy * (hy + r * math.sin(a)))
            for sx in (1, -1) for sy in (1, -1) for a in (math.radians(k) for k in range(91))]
    for name, polygon, padding in footprints():
        edges = list(zip(polygon, polygon[1:] + polygon[:1]))           # counter-clockwise
        outside = max(((x - a[0]) * (b[1] - a[1]) - (y - a[1]) * (b[0] - a[0])) / math.dist(a, b)
                      for x, y in base for a, b in edges)
        assert outside <= padding + 0.002, (name, outside)


def test_footprint_spans_the_whole_base():
    o = GEOMETRY["base_outline"]
    for name, polygon, _ in footprints():
        xs = [p[0] for p in polygon]
        ys = [p[1] for p in polygon]
        assert math.isclose(min(xs), o["x_min"], abs_tol=1e-4), name
        assert math.isclose(max(xs), o["x_max"], abs_tol=1e-4), name
        assert math.isclose(max(ys), GEOMETRY["hanging_arms"]["y_outer"], abs_tol=1e-4), name


def test_footprint_is_convex_and_goes_round_once():
    """Nav2 fills the footprint as a convex polygon, so it is the hull of base and hanging arms."""

    for name, polygon, _ in footprints():
        turns = [(b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
                 for a, b, c in zip(polygon, polygon[1:] + polygon[:1], polygon[2:] + polygon[:2])]
        assert min(turns) > 0, name


def test_drives_like_amadeus():
    """Owner decision 2026-12-23: the top speed of Amadeus. The other values are its lessons K-6d to K-6j."""

    smoother = NAV2["velocity_smoother"]["ros__parameters"]
    assert smoother["max_velocity"] == [0.12, 0.0, 0.25]
    controller = NAV2["controller_server"]["ros__parameters"]["FollowPath"]
    assert controller["desired_linear_vel"] == 0.10 and controller["max_angular_accel"] == 20.0
    assert NAV2["local_costmap"]["local_costmap"]["ros__parameters"]["resolution"] == 0.025
    drive = yaml.safe_load((SRC / "homemy_drivebase" / "config" / "homemy_drivebase.yaml").read_text())["drivebase"]["ros__parameters"]
    assert drive["accel_ms"] == drive["decel_ms"] == 99       # not 100, which the motors have after switching on (homemy_drivebase)
    assert drive["modbus_write_period_s"] * 1000 >= max(drive["accel_ms"], drive["decel_ms"])      # else the motor lags behind


def test_the_controller_drives_the_door_path_or_the_planners_path():
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [smooth], [_, copy], [follow] = (list(tree.iter(tag)) for tag in ("SmoothPath", "SetBlackboard", "FollowPath"))
    assert smooth.get("server_name") == "door_path" and 'executable="door_path"' in LAUNCH
    assert smooth.get("unsmoothed_path") == copy.get("value") == "{path}"
    assert smooth.get("smoothed_path") == "{" + copy.get("output_key") + "}" == follow.get("path")
    [either] = [e for e in tree.iter("Fallback") if copy in list(e)]
    asked, instead = list(either)
    assert [e.tag for e in asked.iter()] == ["RetryUntilSuccessful", "Timeout", "SmoothPath"] and instead is copy
    assert int(asked.get("num_attempts")) > 1                   # the copy only when the door path fails, asked more than once
    first, *planning = [e.get("path") for e in tree.iter("ComputePathToPose")]
    assert first == "{another}" and {*planning, *(e.get("path") for e in tree.iter("IsPathValid"))} == {"{path}"}


def test_no_question_to_door_path_is_waited_for_without_an_end():
    """server_timeout only counts until it has taken the question. It crashed while it worked on the answer, and the robot followed its old
    path, past the goal, until the L2 stopped it (whole software, 2026-12-26). The programs of Nav2 are killed together with the tree."""

    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    questions = [e for e in tree.iter() if e.get("server_name")]
    assert sorted(e.get("server_name") for e in questions) == ["door_path", "plan_from_behind"]
    for question in questions:
        [limit] = [e for e in tree.iter("Timeout") if question in list(e)]
        assert int(question.get("server_timeout")) < int(limit.get("msec")) <= 10000


def test_when_the_path_is_tight_the_planner_is_asked_for_another_one():
    """And if it finds none, the old one still holds: a planner that finds nothing would empty it, and the drive would break off
    (whole software, Zuhause 3, 2026-12-25). What it says then is no reason to call the drive a failure either."""

    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [wide] = [e for e in tree.iter("Sequence") if e.get("name") == "ValidAndWideEnough"]
    valid, word, over, either = list(wide)
    assert (valid.tag, word.tag, over.tag, either.tag) == ("IsPathValid", "PlannerSelector", "ScriptCondition", "Fallback")
    assert over.get("code") == f"{word.get('selected_planner')[1:-1]} != 'over'" and 'self.plan = "over"' in DOOR_NODE
    assert f'"{word.get("topic_name")}"' in DOOR_NODE and 'self.plan = "anew"' in DOOR_NODE and word.get("default_planner") == "keep"
    enough, another, still = list(either)
    assert enough.get("code").split(" && ")[0] == f"{word.get('selected_planner')[1:-1]} != 'anew'" and still.tag == "AlwaysSuccess"
    plan, copy, _ = list(another)
    assert plan.get("path") == copy.get("value") == "{another}" and copy.get("output_key") == "path" and plan.get("goal") == "{goal}"
    assert plan.get("error_code_id")[1:-1] not in NAV2["bt_navigator"]["ros__parameters"]["error_code_names"]


def test_only_a_path_to_the_goal_itself_is_kept_without_asking_again():
    """The planner that knows a tolerance may lead to a place beside the goal, because something lay on the goal for a moment. The robot
    stood at the end of such a path for 20 s (whole software, Zuhause 2, 2026-12-28). So the tree remembers whose path it follows."""

    planners = NAV2["planner_server"]["ros__parameters"]
    [beside] = [name for name in planners["planner_plugins"] if "tolerance" in planners[name]]
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [either] = [e for e in tree.iter("Fallback") if e.get("name") == "WideEnoughOrAnother"]
    assert list(either)[0].get("code").split(" && ")[1:] == [f"planner != '{beside}'"]
    above, plans = {child: e for e in tree.iter() for child in e}, list(tree.iter("ComputePathToPose"))
    assert {plan.get("planner_id") for plan in plans} == set(planners["planner_plugins"]) and len(plans) == 4
    for plan in plans:
        steps = above[plan] if above[plan].tag == "Sequence" else above[above[plan]]        # one of them has a time limit around it
        assert steps.tag == "Sequence" and list(steps)[-1].get("code") == f"planner := '{plan.get('planner_id')}'"


def test_door_path_chooses_the_controller():
    """Near a narrow door the exact one, else the usual one; before the node has said anything, the usual one.

    It is read once with every answer, and once in every tick of the tree: behind a threshold a second counts."""

    [names] = re.findall(r"^FOLLOW, EXACT, THROUGH, OVER, BACK = ((?:\"\w+\", ){4}\"\w+\")", DOOR_NODE, re.MULTILINE)
    usual, *others = ast.literal_eval(names)
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [selector, again], [follow] = (list(tree.iter(tag)) for tag in ("ControllerSelector", "FollowPath"))
    assert selector.attrib == again.attrib and [child.tag for child in tree.find(".//PipelineSequence")] == ["RateController", "ControllerSelector", "FollowPath"]
    assert selector.get("selected_controller") == follow.get("controller_id") == "{controller}"
    assert selector.get("default_controller") == usual and f'"{selector.get("topic_name")}"' in DOOR_NODE
    [selector] = tree.iter("GoalCheckerSelector")
    assert selector.get("selected_goal_checker") == follow.get("goal_checker_id") == "{goal_checker}" and f'"{selector.get("topic_name")}"' in DOOR_NODE
    [names] = re.findall(r"^ARRIVED, AT_A_TABLE = (\"\w+\", \"\w+\")", DOOR_NODE, re.MULTILINE)
    assert NAV2["controller_server"]["ros__parameters"]["goal_checker_plugins"] == [selector.get("default_goal_checker"), ast.literal_eval(names)[1]]
    [(slowly, last)] = re.findall(r"^TURN, AIM = \"(\w+)\", \"(\w+)\"", DOOR_NODE, re.MULTILINE)
    assert NAV2["controller_server"]["ros__parameters"]["controller_plugins"] == [usual, *others, slowly, last]


def test_between_the_posts_of_a_narrow_door_the_planner_is_not_asked():
    """On the map the robot was 6 cm beside the middle of a door of 63 cm. The planner took its place for occupied, and the
    mission ended in the door, although the measured line led on (simulation, 2026-12-24). A new goal is always planned."""

    [names] = re.findall(r"^FOLLOW, EXACT, THROUGH, OVER, BACK = ((?:\"\w+\", ){4}\"\w+\")", DOOR_NODE, re.MULTILINE)
    usual, _, *between = ast.literal_eval(names)
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [condition, *_], [valid], [new_goal] = (list(tree.iter(tag)) for tag in ("ScriptCondition", "IsPathValid", "GlobalUpdatedGoal"))
    assert condition.get("code").split(" || ") == [f"controller == '{name}'" for name in (*between, "Aim")]
    [either] = [e for e in tree.iter("Fallback") if condition in list(e)]
    [keep], [wide] = list(tree.iter("ReactiveSequence")), [e for e in tree.iter("Sequence") if valid in list(e)]
    assert list(either) == [condition, wide] and [list(keep)[0].tag, list(keep)[1]] == ["Inverter", either] and new_goal in list(keep.iter())
    first = tree.find(".//Sequence[@name='StageByStage']")[0]
    planner = NAV2["planner_server"]["ros__parameters"]["planner_plugins"][0]
    assert first.tag == "Script" and first.get("code") == (                                     # else the first tick reads nothing
        f"controller := '{usual}'; planner := '{planner}'; goal_checker := 'goal_checker'")


def test_the_door_controller_is_slow_and_as_the_door_path_expects():
    server = NAV2["controller_server"]["ros__parameters"]
    door, usual = server["Door"], server["FollowPath"]
    assert door["desired_linear_vel"] <= 0.05 and door["allow_reversing"] is False
    assert door["lookahead_dist"] == door["min_lookahead_dist"] == door["max_lookahead_dist"] == Limits().lookahead
    assert door["max_angular_accel"] == usual["max_angular_accel"]                # K-6e: the smoother makes the ramps
    # Between the posts the same, but no turning on the spot: the motion gate would hold the robot there. And quicker to
    # the side: there is little way left before a handle.
    differs = ("use_rotate_to_heading", "rotate_to_heading", "lookahead_dist", "min_lookahead_dist", "max_lookahead_dist")
    through, over = ({k: v for k, v in server[name].items() if not k.startswith(differs)} for name in ("Through", "Over"))
    assert through == {k: v for k, v in door.items() if not k.startswith(differs)}
    assert door["use_rotate_to_heading"] is True and server["Through"]["use_rotate_to_heading"] is server["Over"]["use_rotate_to_heading"] is False
    assert 0.10 <= server["Through"]["lookahead_dist"] < door["lookahead_dist"]
    # While the casters may be on a threshold it hardly steers: 8 degrees beside the path turn it by less than 0.03 rad/s.
    ahead = server["Over"]["lookahead_dist"]
    assert over["desired_linear_vel"] == door["desired_linear_vel"] and over["use_regulated_linear_velocity_scaling"] is False
    assert over["desired_linear_vel"] * 2 * math.sin(math.radians(8.0)) / ahead < 0.03


def test_where_it_is_tight_it_turns_so_slowly_that_the_motion_gate_sees_no_further_than_it_turns():
    """RPP turns until 0.1 rad are left and then drives on. The gate looks a second ahead (home w3_4, 2026-12-29)."""

    door, turn = (NAV2["controller_server"]["ros__parameters"][name] for name in ("Door", "Turn"))
    assert {k: v for k, v in turn.items() if v != door[k]} == {"rotate_to_heading_angular_vel": 0.10} and turn.keys() == door.keys()
    assert turn["rotate_to_heading_angular_vel"] * 1.0 <= turn["rotate_to_heading_min_angle"] == TURNS_FROM
    assert door["rotate_to_heading_angular_vel"] * (1.0 + ASKS_EVERY + 0.5) <= GATE_SEES + 0.01


def test_the_last_degrees_it_turns_on_the_spot_only_where_door_path_says_so():
    """Beside a post there was no room for the bend (home w1_4, 2026-12-30). What the wheels still turn after the word to stop is less than it may be askew."""

    door, aim = (NAV2["controller_server"]["ros__parameters"][name] for name in ("Door", "Aim"))
    assert {k: v for k, v in aim.items() if v != door[k]} == {"rotate_to_heading_angular_vel": AIMS_AT, "rotate_to_heading_min_angle": 0.035}
    assert aim.keys() == door.keys() and AIMS_AT * 0.5 < aim["rotate_to_heading_min_angle"] < AIMS_FROM < TURNS_FROM


def test_only_the_controller_back_drives_backwards_and_slowly():
    """Owner decision 2026-12-23: stuck in a door, at most 30 cm on the way it has just come."""

    server = NAV2["controller_server"]["ros__parameters"]
    assert [name for name in server["controller_plugins"] if server[name]["allow_reversing"]] == ["Back"]
    back, smoother = server["Back"], NAV2["velocity_smoother"]["ros__parameters"]
    assert back["use_rotate_to_heading"] is False                               # RPP refuses both together
    assert back["desired_linear_vel"] == 0.05 == -smoother["min_velocity"][0] <= GATE["mission_max_linear_mps"]
    assert Limits().back == 0.30 and Limits().back_enough < 1.0
    # The goal checker ends the way back so far before the end of the path: door_path adds exactly that.
    [tolerance] = re.findall(r'declare\("goal_tolerance_m", ([\d.]+)\)', DOOR_NODE)
    assert float(tolerance) == server["goal_checker"]["xy_goal_tolerance"]
    # It is over before the progress checker gives up.
    assert Limits().stuck_after + Limits().back / 0.05 < server["progress_checker"]["movement_time_allowance"]


def test_turning_round_is_progress_but_turning_to_and_fro_is_not():
    """25 of 35 drives that were broken off for lack of progress were in the middle of turning round (recordings of GitHub, 2026-12-31)."""

    controller = NAV2["controller_server"]["ros__parameters"]
    checker = controller["progress_checker"]
    assert checker["plugin"] == "nav2_controller::PoseProgressChecker" and checker["required_movement_radius"] <= 0.10
    # On the spot it turns by more than that in the time it gets, but where it only looks round for a way to both sides it does not.
    slowest = min(controller[name]["rotate_to_heading_angular_vel"] for name in ("FollowPath", "Door"))
    assert math.radians(80.0) < checker["required_movement_angle"] < 0.5 * slowest * checker["movement_time_allowance"]


def test_in_front_of_a_door_the_robot_waits_but_not_for_ever():
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [repeat], [sleep], reached = (list(tree.iter(tag)) for tag in ("Repeat", "Sleep", "GoalReached"))
    assert 20 <= int(repeat.get("num_cycles")) * int(sleep.get("msec")) / 1000 <= 60
    [stages] = [e for e in tree.iter("Sequence") if e.get("name") == "StageByStage"]
    assert list(stages)[-1] in reached                          # the end of a stage alone is no success
    tolerance = NAV2["bt_navigator_navigate_to_pose_rclcpp_node"]["ros__parameters"]["goal_reached_tol"]
    arrived = NAV2["controller_server"]["ros__parameters"]["goal_checker"]["xy_goal_tolerance"]
    assert arrived < tolerance <= arrived + 0.05                # stuck 20 cm beside the goal is not arrived
    # The planner's path ends in the middle of a cell, not at the goal, and door_path and the controller count from there. Whatever they call
    # arrived has to be arrived for the tree as well, or the robot stands there until the mission gives up.
    beside = math.sqrt(0.5) * 0.05                              # the largest cells of a saved map so far
    stays = float(re.search(r'declare\("goal_left_m", ([\d.]+)\)', DOOR_NODE)[1])
    assert arrived + 0.01 < stays and stays + beside < tolerance and arrived + beside < tolerance


def test_controller_and_goal_checker_agree_on_what_arrived_means():
    """Neither remembers it: a corrected position must not count as arrived, and the robot must drive the rest."""

    server = NAV2["controller_server"]["ros__parameters"]
    assert all(server[name]["stateful"] is False for name in server["goal_checker_plugins"])
    assert all(server[name]["stateful"] is False for name in server["controller_plugins"])
    [(near, straight)] = re.findall(r'declare\("goal_tolerance_m", ([\d.]+)\).*?declare\("goal_tolerance_rad", ([\d.]+)\)', DOOR_NODE, re.DOTALL)
    assert (float(near), float(straight)) == tuple(server["goal_checker"][name] for name in ("xy_goal_tolerance", "yaw_goal_tolerance"))


def test_in_front_of_a_table_it_stands_straight_but_comes_no_nearer_than_in_a_room():
    """With 8 instead of 15 cm the robot went on to where it could not turn round any more, between table and worktop. Nav2 said that it had arrived, up to
    120 degrees askew, and both orders to that table failed (GitHub, 2027-01-01). Calculated there: 3 of 22 arrivals failed with 8 cm, none of 33 with 15."""

    room, table = (NAV2["controller_server"]["ros__parameters"][name] for name in ("goal_checker", "at_a_table"))
    assert table["xy_goal_tolerance"] == room["xy_goal_tolerance"]
    assert math.radians(2.0) < table["yaw_goal_tolerance"] < math.radians(4.0) < room["yaw_goal_tolerance"]         # the L2 sees enough with up to 4 degrees


def test_unknown_space_is_never_free():
    server = NAV2["planner_server"]["ros__parameters"]
    for name in server["planner_plugins"]:
        assert server[name]["allow_unknown"] is False, name
    assert NAV2["global_costmap"]["global_costmap"]["ros__parameters"]["track_unknown_space"] is True


def test_obstacles_come_from_the_masked_scan():
    for costmap in ("local_costmap", "global_costmap"):
        scan = NAV2[costmap][costmap]["ros__parameters"]["obstacle_layer"]["scan"]
        assert scan["topic"] == "/scan_masked"
        assert scan["inf_is_valid"] is False
    assert NAV2["amcl"]["ros__parameters"]["scan_topic"] == "/scan_masked"


def test_navigation_waits_for_a_map_and_for_the_wheels_as_long_as_it_takes():
    """After 60 s, Nav2's default, it gave up for good: no order was accepted any more until somebody started the software anew."""

    for costmap in ("local_costmap", "global_costmap"):
        seconds = NAV2[costmap][costmap]["ros__parameters"]["initial_transform_timeout"]
        assert isinstance(seconds, float), costmap              # as text Nav2 would refuse it
        assert seconds > 60 * 365 * 86400, costmap              # the clock may jump from 1970 to today
        assert time.time() + seconds < 2 ** 63 / 1e9, costmap   # and it counts in nanoseconds


def test_the_tree_has_no_recovery_behaviours():
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    tags = {element.tag for element in tree.iter()}
    for forbidden in ("Spin", "BackUp", "Wait", "DriveOnHeading", "ClearEntireCostmap", "RecoveryNode"):
        assert forbidden not in tags
    assert {"ComputePathToPose", "FollowPath"} <= tags


def test_the_centred_planner_comes_first_and_every_planner_exists():
    server = NAV2["planner_server"]["ros__parameters"]
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    another, *order, behind = [e.get("planner_id") for e in tree.iter("ComputePathToPose")]
    assert order == server["planner_plugins"] and another == order[0]
    # Only when neither finds a way from here, door_path is asked for one from further back.
    assert [e.get("server_name") for e in tree.iter("ComputePathToPose")] == [None] * (1 + len(order)) + ["plan_from_behind"] and behind == order[0]
    assert "theta_star" in server[order[0]]["plugin"] and server[order[-1]]["tolerance"] > 0.0
    depends = {e.text for e in ET.parse(PACKAGE / "package.xml").iter("exec_depend")}
    assert {server[name]["plugin"].split("::")[0] for name in order} <= depends


def test_speeds_stay_inside_the_gate_mission_limits():
    smoother = NAV2["velocity_smoother"]["ros__parameters"]
    assert smoother["max_velocity"][0] <= GATE["mission_max_linear_mps"]
    assert smoother["max_velocity"][2] <= GATE["mission_max_angular_rps"]
    controller = NAV2["controller_server"]["ros__parameters"]["FollowPath"]
    assert controller["desired_linear_vel"] <= GATE["mission_max_linear_mps"]
    assert controller["allow_reversing"] is False


def test_navigation_commands_go_to_the_motion_gate_only():
    """Directly, or with the L2 through its protection, whose last program hands them to the motion gate."""

    assert """smoothed = PythonExpression(["'/cmd_vel_smoothed' if '", use_l2, "'.lower() == 'true' else '/homemy/cmd_vel/nav'"])""" in LAUNCH
    assert '("cmd_vel_smoothed", smoothed)' in LAUNCH
    assert '("cmd_vel", "cmd_vel_nav_raw")' in LAUNCH
    robot = (SRC / "homemy_bringup" / "launch" / "robot.launch.py").read_text()
    assert 'SetRemap("cmd_vel_protected", "/homemy/cmd_vel/nav")' in robot
    for launch in (LAUNCH, robot):
        assert '"/cmd_vel"' not in launch


def test_with_the_l2_both_costmaps_get_the_layer_that_homemy_l2_tests():
    tested = yaml.safe_load((SRC / "homemy_l2" / "config" / "nav2_l2.yaml").read_text())["local_costmap"][
        "local_costmap"]["ros__parameters"]["l2_layer"]
    with_l2 = yaml.safe_load((PACKAGE / "config" / "nav2_with_l2.yaml").read_text())
    for name in ("local_costmap", "global_costmap"):
        params = with_l2[name][name]["ros__parameters"]
        assert params["l2_layer"]["mark"].pop("topic") == "/l2/standing_out"
        assert params["l2_layer"] == {**tested, "mark": {k: v for k, v in tested["mark"].items() if k != "topic"}}
        before = NAV2[name][name]["ros__parameters"]["plugins"]
        # Everything as without the L2, and its layer before the inflation, which must be last. The planner's map leaves out single cells in between.
        denoise = ["denoise_layer"] * (name == "global_costmap")
        assert params["plugins"] == [*before[:-1], "l2_layer", *denoise, "inflation_layer"] and before[-1] == "inflation_layer"
        assert set(params) == {"plugins", "l2_layer", *denoise}
    assert params["denoise_layer"] == dict(plugin="nav2_costmap_2d::DenoiseLayer", enabled=True, minimal_group_size=2, group_connectivity_type=8)


def test_server_timeout_follows_the_amadeus_lesson():
    assert NAV2["bt_navigator"]["ros__parameters"]["default_server_timeout"] >= 1000


def test_the_outline_that_door_path_tells_nav2_is_the_same_and_grows_with_a_hand():
    from homemy_navigation.door_path_node import OUTLINES
    from homemy_navigation.way_off import HAND

    corners = {hands: {*half, *((x, -y) for x, y in half)} for hands, half in OUTLINES.items()}
    assert corners[False] == {tuple(p) for _, polygon, _ in footprints() for p in polygon}
    hand = [tuple(p) for p in GEOMETRY["carrying_hands"]["outline"]]
    assert corners[True] >= {p for p in hand if p[0] > 0.1 and p[1] > 0.22} and max(HAND)[0] == max(hand)[0]
    from scipy.spatial import ConvexHull
    everything = sorted(corners[True] | corners[False] | set(hand))
    assert {everything[i] for i in ConvexHull(everything).vertices} <= corners[True] | {p for p in hand if p[0] < 0.0}
