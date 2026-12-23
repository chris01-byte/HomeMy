"""Static checks of the Nav2 profile against the robot model and the motion gate."""

import ast
import math
import pathlib
import xml.etree.ElementTree as ET

import yaml

PACKAGE = pathlib.Path(__file__).resolve().parents[1]
SRC = PACKAGE.parent
NAV2 = yaml.safe_load((PACKAGE / "config" / "nav2.yaml").read_text())
GEOMETRY = yaml.safe_load((SRC / "homemy_description" / "config" / "geometry.yaml").read_text())
GATE = yaml.safe_load((SRC / "homemy_motion_gate" / "config" / "motion_gate.yaml").read_text())[
    "motion_gate"]["ros__parameters"]
LAUNCH = (PACKAGE / "launch" / "navigation.launch.py").read_text()


def footprints():
    """The local costmap, where the controller checks every move, knows the real outline."""

    params = NAV2["local_costmap"]["local_costmap"]["ros__parameters"]
    yield "local_costmap", ast.literal_eval(params["footprint"]), params["footprint_padding"]


def test_the_planners_circle_leaves_doors_open_but_no_gap_that_is_much_too_narrow():
    """An 0.80 m door is 15 cells wide on the map. A cell is closed up to the radius from a wall cell."""

    params = NAV2["global_costmap"]["global_costmap"]["ros__parameters"]
    assert "footprint" not in params
    radius, cell = params["robot_radius"], params["resolution"]
    assert 15 - 2 * math.floor(radius / cell + 1e-9) >= 5
    assert 0.0 < GEOMETRY["hanging_arms"]["y_outer"] - radius <= 0.025           # door_path and the motion gate do the rest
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
    assert smoother["max_velocity"] == [0.12, 0.0, 0.25] and smoother["min_velocity"][0] == 0.0
    controller = NAV2["controller_server"]["ros__parameters"]["FollowPath"]
    assert controller["desired_linear_vel"] == 0.10 and controller["max_angular_accel"] == 20.0
    assert NAV2["local_costmap"]["local_costmap"]["ros__parameters"]["resolution"] == 0.025
    drive = yaml.safe_load((SRC / "homemy_drivebase" / "config" / "homemy_drivebase.yaml").read_text())["drivebase"]["ros__parameters"]
    assert drive["accel_ms"] == drive["decel_ms"] == 100
    assert drive["modbus_write_period_s"] * 1000 >= max(drive["accel_ms"], drive["decel_ms"])      # else the motor lags behind


def test_the_controller_drives_the_door_path_or_the_planners_path():
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    [smooth], [copy], [follow] = (list(tree.iter(tag)) for tag in ("SmoothPath", "SetBlackboard", "FollowPath"))
    assert smooth.get("server_name") == "door_path" and 'executable="door_path"' in LAUNCH
    assert smooth.get("unsmoothed_path") == copy.get("value") == "{path}"
    assert smooth.get("smoothed_path") == "{" + copy.get("output_key") + "}" == follow.get("path")
    [either] = [e for e in tree.iter("Fallback") if smooth in list(e)]
    assert list(either) == [smooth, copy]                       # the copy only when the door path fails
    planning = {e.get("path") for e in tree.iter("ComputePathToPose")} | {e.get("path") for e in tree.iter("IsPathValid")}
    assert planning == {"{path}"}


def test_controller_and_goal_checker_agree_on_what_arrived_means():
    """Neither remembers it: a corrected position must not count as arrived, and the robot must drive the rest."""

    server = NAV2["controller_server"]["ros__parameters"]
    assert server["goal_checker"]["stateful"] is False and server["FollowPath"]["stateful"] is False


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


def test_the_tree_has_no_recovery_behaviours():
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    tags = {element.tag for element in tree.iter()}
    for forbidden in ("Spin", "BackUp", "Wait", "DriveOnHeading", "ClearEntireCostmap", "RecoveryNode"):
        assert forbidden not in tags
    assert {"ComputePathToPose", "FollowPath"} <= tags


def test_the_centred_planner_comes_first_and_every_planner_exists():
    server = NAV2["planner_server"]["ros__parameters"]
    tree = ET.parse(PACKAGE / "config" / "navigate_to_pose_no_recovery.xml")
    order = [e.get("planner_id") for e in tree.iter("ComputePathToPose")]
    assert order == server["planner_plugins"]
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
    assert '("cmd_vel_smoothed", "/homemy/cmd_vel/nav")' in LAUNCH
    assert '("cmd_vel", "cmd_vel_nav_raw")' in LAUNCH
    assert '"/cmd_vel"' not in LAUNCH


def test_server_timeout_follows_the_amadeus_lesson():
    assert NAV2["bt_navigator"]["ros__parameters"]["default_server_timeout"] >= 1000
