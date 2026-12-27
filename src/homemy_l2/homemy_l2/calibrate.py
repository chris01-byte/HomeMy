"""Misst, wie der L2 wirklich am Roboter sitzt: am Boden und an einer Wand geradeaus. Ohne ROS.

Boden: Neigung, Drehung um die eigene Achse und Höhe. Wand: Drehung zur Seite und Abstand nach vorn.
Seitlich gilt der Sensor als mittig, das zeigt diese Messung nicht.
"""

import math
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from .frames import SCAN_HEIGHT, Pose, rpy
from .obstacles import FilterLimits, _least_squares, fit_floor, level, outside
from .stream import Stream
from .zones import FRONT

LOCAL = Path.home() / ".config" / "homemy" / "l2_einbau.yaml"

# So weit darf der Einbau vom Plan abweichen, bevor man die Mechanik prüfen soll
TOLERANCE = {"nach vorn": (0.010, "mm"), "Höhe": (0.015, "mm"), "Neigung": (2.0, "°"), "zur Seite gedreht": (2.0, "°"),
             "um die Achse gedreht": (2.0, "°")}
REPEAT = {"nach vorn": 0.003, "Höhe": 0.003, "Neigung": 0.2, "zur Seite gedreht": 0.3, "um die Achse gedreht": 0.2}


class CalibrationError(ValueError):
    pass


@dataclass
class Mount:
    scan_point: tuple           # m, in base_footprint
    tilt_deg: float
    yaw_deg: float
    roll_deg: float

    def pose(self):
        return Pose.mounted(self.scan_point, self.tilt_deg, yaw_deg=self.yaw_deg, roll_deg=self.roll_deg)

    def values(self):
        return dict(zip(TOLERANCE, (self.scan_point[0], self.scan_point[2], self.tilt_deg, self.yaw_deg, self.roll_deg)))

    @classmethod
    def of(cls, rotation, position):
        axis = rotation[:, 2]
        tilt, yaw = -math.asin(axis[2]), math.atan2(axis[1], axis[0])
        straight = Pose.mounted(tilt_deg=math.degrees(tilt), yaw_deg=math.degrees(yaw)).rotation
        roll = straight.T @ rotation
        scan = position + SCAN_HEIGHT * axis
        return cls((float(scan[0]), 0.0, float(scan[2])), math.degrees(tilt), math.degrees(yaw),
                   math.degrees(math.atan2(roll[1, 0], roll[0, 0])))


PLAN = Mount((0.155, 0.0, 0.95), 20.0, 0.0, 0.0)


def measure(points, wall, body, plan=PLAN):
    """points: (n, 3) in the L2 frame of a standing robot; wall: m from the base's front edge to the wall."""
    pose = plan.pose()
    p = pose.to_base(points)
    p = p[outside(p, body, 0.03)]
    limits, rng = FilterLimits(), np.random.default_rng(0)
    few = p[rng.permutation(len(p))[:20000]]
    plane = fit_floor(few, limits, rng)
    no_floor = CalibrationError("Zu wenig freier Boden vor dem Roboter, oder der Sensor sitzt mehr als 6° schief.")
    if plane is None:
        raise no_floor
    r = np.hypot(p[:, 0], p[:, 1])
    for _ in range(3):
        floor = p[(r < 1.5) & (p[:, 0] < FRONT + wall - 0.10)]
        floor = floor[np.abs(floor[:, 2] - floor[:, :2] @ plane[:2] - plane[2]) < 0.025]
        if len(floor) < 300:
            raise no_floor
        plane = _least_squares(floor)
    turn = level(np.eye(3) + [0, 0, plane[2]], plane).T         # rotation that makes the floor level
    rotation, position = turn @ pose.rotation, turn @ (pose.position - [0, 0, plane[2]])
    p = level(p, plane)

    distance = FRONT + wall
    front = p[(p[:, 2] > 0.35) & (p[:, 2] < 1.8) & (np.abs(p[:, 1]) < 0.5) & (np.abs(p[:, 0] - distance) < 0.12)]
    if len(front) < 500:
        raise CalibrationError(f"Bei {wall:.2f} m vor dem Sockel ist keine Wand zu sehen. Abstand nachmessen.")
    a = np.array([distance, 0.0, 0.0])
    rows = np.column_stack([np.ones(len(front)), front[:, 1], front[:, 2] - 1.0])
    for allowed in (0.10, 0.04, 0.025, 0.025):
        near = np.abs(front[:, 0] - rows @ a) < allowed
        a = np.linalg.lstsq(rows[near], front[near, 0], rcond=None)[0]
    if near.mean() < 0.7:
        raise CalibrationError("Vor dem Roboter ist keine ebene Wand. Bilder, Möbel oder Leisten stören.")
    if abs(math.degrees(math.atan(a[2]))) > 1.5:
        raise CalibrationError("Die Wand steht nicht senkrecht zum Boden. Eine andere Wand nehmen.")
    side = math.atan(a[1])
    turn = rpy(0, 0, side)
    rotation, position = turn @ rotation, turn @ position
    position = np.array([position[0] + distance - a[0] * math.cos(side), 0.0, position[2]])
    return Mount.of(rotation, position)


def collect(link, seconds, wait):
    """Points of a standing robot in the L2 frame, in two halves."""
    stream, clouds, start = Stream(), [], None
    end = time.monotonic() + wait
    while time.monotonic() < end:
        got = link.receive(0.1)
        if not got:
            continue
        for cloud in stream.feed(*got)[0]:
            if stream.status(got[1]).usable:
                if start is None:
                    start, end = time.monotonic(), time.monotonic() + seconds
                clouds.append(cloud.points)
    if len(clouds) < 4:
        raise CalibrationError("Keine brauchbaren Daten vom L2. Zuerst 'python3 -m homemy_l2 pruefen' ausführen.")
    half = len(clouds) // 2
    return np.vstack(clouds[:half]), np.vstack(clouds[half:])


def report(first, second, plan=PLAN):
    """(mount, lines of text, good): mean of two measurements compared with each other and with the plan."""
    one, two, planned = first.values(), second.values(), plan.values()
    mean = {name: (one[name] + two[name]) / 2 for name in one}
    lines, good = [], True
    for name, (allowed, unit) in TOLERANCE.items():
        scale = 1000 if unit == "mm" else 1
        repeat, off = abs(one[name] - two[name]), mean[name] - planned[name]
        text = (f"{name}: {mean[name] * scale:.{0 if unit == 'mm' else 2}f} {unit}, "
                f"Plan {planned[name] * scale:.0f} {unit}, Abweichung {off * scale:+.{1 if unit == 'mm' else 2}f} {unit}")
        if repeat > REPEAT[name]:
            text, good = text + "  FEHLER: zwei Messungen weichen voneinander ab, der Roboter muss still stehen", False
        elif abs(off) > allowed:
            text, good = text + "  FEHLER: zu weit vom Plan, Halter und Sitz des Frontteils prüfen", False
        lines.append(text)
    return (Mount((mean["nach vorn"], 0.0, mean["Höhe"]), mean["Neigung"], mean["zur Seite gedreht"],
                  mean["um die Achse gedreht"]), lines, good)


def load(path=LOCAL):
    """The measured mount from the file of 'einmessen', or None."""
    path = Path(path)
    if not path.is_file():
        return None
    found = yaml.safe_load(path.read_text(encoding="utf-8"))["l2_filter"]["ros__parameters"]["mount"]
    return Mount(tuple(found["scan_point"]), found["tilt_deg"], found["yaw_deg"], found["roll_deg"])


def as_yaml(mount):
    x, y, z = mount.scan_point
    return ("# Eingemessen mit 'python3 -m homemy_l2 einmessen'. Gilt, bis Sensor, Halter oder Frontteil bewegt werden.\n"
            "l2_filter:\n  ros__parameters:\n    mount:\n"
            f"      scan_point: [{x:.4f}, {y:.4f}, {z:.4f}]\n      tilt_deg: {mount.tilt_deg:.3f}\n"
            f"      yaw_deg: {mount.yaw_deg:.3f}\n      roll_deg: {mount.roll_deg:.3f}\n")
