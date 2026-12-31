"""A virtual robot that drives towards obstacles and is stopped by the L2 protection. No ROS, virtual time.

Real code: driver stream, obstacle filter, stop zones and stop latch. Stand-ins: the synthetic L2, the
drivetrain, and Monitor for Nav2's collision monitor (test_nav2.py compares it with the real one).
The gap to the obstacles is computed from the shapes, not from what the filter found.
"""

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from . import protocol as p
from .footing import LATE, Footing
from .frames import SCAN_HEIGHT, Pose, rpy
from .governor import Governor
from .latch import Latch, close_by, in_the_way
from .obstacles import ObstacleFilter
from .robot_model import leaning
from .scan import PlaneMemory, Scan
from .shapes import Shape, Solids
from .sim import CALIBRATION, SimulatedL2
from .stream import Stream
from .zones import AXLE, BRAKING, DRIVE, FRONT, MIN_POINTS, TURN_BRAKING, stopping_distance, zones

STEP = 0.005                    # s
COMMAND = 0.05                  # s between two commands
LATENCY = 0.035                 # s from the end of a cloud to its obstacles (measured, 2.1 GHz core)
SOURCE_TIMEOUT = 0.5            # s, as in config/nav2_l2.yaml
ODOMETRY = 0.06                 # s between two messages of the drive: it sends one after every reading of both encoders
# STL-27L in the base: place (CAD), beams, time of a turn and from its middle to the filter. The blind sectors behind struts
# and webs are those of homemy_lidar_bringup/config/scan_mask.yaml, which includes 1.5 degrees of margin.
SCANNER, BEAMS, SCAN_TIME, SCAN_LATENCY = (0.160, 0.0, 0.1638), 2160, 0.1, LATE + 0.01
BLIND = ((72.9, 76.1), (126.9, 137.9), (157.2, 160.1))


@dataclass
class Drivetrain:
    """Follows commands after a delay and with limited acceleration."""
    delay: float = DRIVE
    braking: float = BRAKING            # m/s^2
    turn_braking: float = TURN_BRAKING  # rad/s^2
    acceleration: float = 0.5           # m/s^2
    turn_acceleration: float = 1.0      # rad/s^2

    def __post_init__(self):
        self.linear = self.turning = 0.0
        self.target, self.waiting = (0.0, 0.0), deque()

    def command(self, linear, turning, now):
        self.waiting.append((now + self.delay, (linear, turning)))

    def step(self, now, dt):
        while self.waiting and self.waiting[0][0] <= now:
            self.target = self.waiting.popleft()[1]
        self.linear = _towards(self.linear, self.target[0], self.acceleration * dt, self.braking * dt)
        self.turning = _towards(self.turning, self.target[1], self.turn_acceleration * dt, self.turn_braking * dt)
        return self.linear, self.turning


def _towards(value, target, up, down):
    allowed = up if abs(target) > abs(value) and value * target >= 0 else down
    return value + min(max(target - value, -allowed), allowed)


class Monitor:
    """What Nav2's collision monitor does with one velocity polygon and one point cloud.

    It does one thing after the other. For every command it waits until the wheels have reported where the robot is by then
    (base_shift_correction). A cloud that comes meanwhile waits too, and a newer command goes first. So the stop comes up to
    three messages of the wheels after the cloud, if these are rarer than the commands (measured, 2026-12-27).
    """

    def __init__(self):
        self.zones = zones()
        self.command = self.cloud = None            # newest ones that wait: (m/s, rad/s) and (stamp, points)
        self.seen = self.task = None                # cloud in use; (command, since when, whether a cloud waited then)

    def work(self, now, wheels_at, moved):
        """(m/s, rad/s, zone or None) once it has finished with a command, else None.

        wheels_at: time of their last message. moved: turns a cloud and a time into its points as seen from the robot then.
        """
        said = None
        if self.task:
            command, since, cloud_waited = self.task
            if self.seen is None or since - self.seen[0] > SOURCE_TIMEOUT:
                said = (*command, "invalid source")
            elif wheels_at < since:
                return None
            else:
                said = (*command, self.stops(*command, moved(self.seen, since)))
            self.task = None
            if cloud_waited:
                self.seen, self.cloud = self.cloud, None
        if self.command:
            self.task, self.command = (self.command, now, self.cloud is not None), None
        elif self.cloud:
            self.seen, self.cloud = self.cloud, None
        return said

    def stops(self, linear, turning, points):
        """Name of the zone that stops this command, or None."""
        for zone in self.zones:
            if zone.linear[0] <= linear <= zone.linear[1] and zone.turning[0] <= turning <= zone.turning[1]:
                found = zone.holds(points[:, 0], points[:, 1]).sum()
                return zone.name if found >= MIN_POINTS else None
        return None


def bottle(radius=0.042, height=0.30, below=0.06):
    """Upright in the frame of the grasp point, whose x points up. below: grasp point above the bottom."""
    return Shape("cylinder", rpy(0, math.pi / 2, 0), np.array([height / 2 - below, 0.0, 0.0]), np.array([radius, height]))


class Scanner:
    """The masked scan of the STL-27L, as the topic scan_masked delivers it: near beams averaged over five. Taken in one moment."""

    def __init__(self, noise=0.01, seed=0, edges=0.0, lost=0.0):
        """noise: m, of a single ray. edges: how often each of the two rays on both sides of an edge ends in the air, between the edge and what
        stands behind it.

        lost: how often a ray brings nothing back.
        """
        self.noise, self.edges, self.lost, self.rng = noise, edges, lost, np.random.default_rng(seed)
        self.angles = -math.pi + np.arange(BEAMS) * 2 * math.pi / BEAMS
        away = np.abs(np.degrees(self.angles))
        self.blind = np.any([(away > lo - 1.5) & (away < hi + 1.5) for lo, hi in BLIND], axis=0)
        self.rays = np.column_stack([np.cos(self.angles), np.sin(self.angles), np.zeros(BEAMS)])

    def scan(self, scene, stamp):
        """scene: something with cast(origins, directions) in base_footprint."""
        ranges = scene.cast(np.broadcast_to(np.array(SCANNER), self.rays.shape), self.rays)
        if self.edges:
            true = np.where(np.isfinite(ranges), ranges, np.nan)
            near = np.array([np.roll(true, beside) for beside in (-2, -1, 1, 2)])
            most = np.nan_to_num(np.abs(near - true)).argmax(axis=0)            # what lies furthest before or behind it is across the edge
            other = near[most, np.arange(BEAMS)]
            hit = np.isfinite(true) & np.isfinite(other) & (self.rng.random(BEAMS) < self.edges)
            ranges[hit] += self.rng.random(hit.sum()) * (other[hit] - true[hit])
        ranges = ranges + self.rng.normal(0, self.noise, BEAMS)
        if self.lost:
            ranges[self.rng.random(BEAMS) < self.lost] = np.nan
        around = np.stack([np.roll(ranges, beside) for beside in range(-2, 3)])         # as homemy_lidar_bringup/scan_grid.py smooth_near
        with np.errstate(invalid="ignore"):
            same = np.abs(around - ranges) < 0.04
        ranges = np.where(ranges < 1.5, np.where(same, around, 0.0).sum(axis=0) / np.maximum(same.sum(axis=0), 1), ranges)
        ranges[self.blind] = np.nan
        return Scan(stamp, ranges, self.angles[0], self.angles[1] - self.angles[0], SCANNER)


def surface(boxes, spacing=0.01):
    """Points on the surfaces of axis-aligned boxes (low corner, high corner) and of upright cylinders (x, y, radius, bottom, top)."""
    def steps(a, b):
        return np.linspace(a, b, max(2, int(math.ceil((b - a) / spacing)) + 1))

    found = []
    for x, y, radius, bottom, top in (thing for thing in boxes if len(thing) == 5):
        for r, heights in [(radius, steps(bottom, top))] + [(r, (bottom, top)) for r in steps(0.0, radius)]:
            around, up = (m.ravel() for m in np.meshgrid(np.arange(0.0, math.tau, spacing / max(r, spacing)), heights))
            found.append(np.column_stack([x + r * np.cos(around), y + r * np.sin(around), up]))
    for lo, hi in (thing for thing in boxes if len(thing) == 2):
        lo, hi = np.array(lo, float), np.array(hi, float)
        axes = [steps(a, b) for a, b in zip(lo, hi)]
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            u, v = (m.ravel() for m in np.meshgrid(axes[j], axes[k]))
            for side in (lo[i], hi[i]):
                face = np.empty((len(u), 3))
                face[:, i], face[:, j], face[:, k] = side, u, v
                found.append(face)
    return np.vstack(found)


_seen_before = {}


def _visible(shapes, pose):
    """The shapes the L2 can hit first; the others, hidden behind them, only cost time."""
    key = b"".join(a.tobytes() for s in shapes for a in (s.rotation, s.centre, s.size))
    if key not in _seen_before:
        sweep = np.zeros((), p.POINT_DATA)
        sweep["count"], sweep["angle_min"], sweep["angle_step"] = 300, math.radians(-5.84), math.radians(0.64)
        for name, value in CALIBRATION.items():
            sweep[name] = value
        hit = set()
        for head in np.arange(0, 2 * math.pi, math.radians(2)):
            sweep["head_angle"] = head
            origins, directions = p.beams(sweep)
            origins, directions = pose.to_base(origins), directions @ pose.rotation.T
            distances = np.array([s.cast(origins, directions) for s in shapes])
            first = distances.argmin(axis=0)
            hit.update(first[np.isfinite(distances.min(axis=0))].tolist())
        _seen_before[key] = sorted(hit)
    return [shapes[i] for i in _seen_before[key]]


@dataclass
class Outcome:
    stopped: bool               # the robot stands, held by the governor or the latch
    reason: str
    gap: float                  # m, smallest distance to an obstacle during the drive; 0 or less: contact
    ahead: float                # m from the base's front to x = 0 in the end
    turned: float               # rad
    fastest: float              # m/s
    seconds: float
    person: bool                # the latch waits for a person


def _rolled(where, way, turn):
    """Position (x, y, yaw) of the robot's centre after the wheels have rolled this far. It turns around their axle."""
    x, y, yaw = where
    x, y = x + (AXLE + way) * math.cos(yaw), y + (AXLE + way) * math.sin(yaw)
    yaw += turn
    return x - AXLE * math.cos(yaw), y - AXLE * math.sin(yaw), yaw


class VirtualRobot:
    """boxes: obstacles in the world; the robot starts at (x, 0) looking along +x.

    governor: slow down in front of obstacles; without it only the hard stop is tried.
    scanner: with the STL-27L in the base; without it nobody sees the rear.
    drift: errors of the odometry, share of the way and share of every turn.
    sills: ((from, to, rad per m, share), ...): on the way forward between these x something on the floor turns the robot by so much
    more than its wheels count, and it gets only that share of their way.
    door: (from, to) in m; between these x door_path would say that the robot is on the measured line of a narrow door.
    hands: the motion gate would say that its outline has a hand ahead of each arm.
    mute: {"clouds", "arms", "monitor", "door", "scan" or "odometry" (for the filter): ((from, to), ...)} in seconds, for
    faults inside the computer.
    """

    def __init__(self, robot, boxes, scene, angles, x=0.0, lowered=0.0, holding=(), held=None, drivetrain=None,
                 latency=LATENCY, limits=None, governor=True, mute=None, scanner=True, door=None, hands=False,
                 drift=(0.0, 0.0), sills=(), **sensor):
        self.robot, self.scene, self.angles = robot, scene, angles
        self.lowered, self.holding, self.latency = lowered, holding, latency
        self.x, self.y, self.yaw, self.now = x, 0.0, 0.0, 0.0
        self.drift, self.sills, self.believed = drift, sills, (x, 0.0, 0.0)
        mounted = Pose.mounted()
        self.standing = {}
        self.move_arms(angles, holding, held)
        self.sensor = SimulatedL2(self, mounted, **sensor)
        self.stream, self.filter = Stream(), ObstacleFilter(robot)
        self.scanner, self.scans = Scanner(seed=sensor.get("seed", 0)) if scanner else None, deque()
        self.next_scan, self.plane, self.door, self.hands = SCAN_TIME, PlaneMemory(), door, hands
        self.footing = Footing()
        self.monitor, self.latch, self.mute = Monitor(), Latch(limits), mute or {}
        self.governor = Governor() if governor else None
        self.drivetrain = drivetrain or Drivetrain()
        self.place(boxes, scene)
        self.track, self.waiting = [(0.0, x, 0.0, 0.0)], deque()
        self.next_command = self.next_wheels = self.wheels_at = 0.0
        self.on_surroundings = None                 # called with (time, points, position by the wheels) of every cloud
        self.on_scan = None                         # called with (scan, position by the wheels) of every scan

    def move_arms(self, angles, holding=(), held=None):
        """Other arm poses from now on. The robot has to stand: they are there at once, and the cloud of that moment is lost.

        What an arm holds stands upright when it appears in the gripper, and leans with it from then on.
        """
        robot, mounted, self.angles, self.holding, self.arms_since = self.robot, Pose.mounted(), angles, holding, self.now
        self.standing = {name: self.standing[name] if name in self.standing else robot.up_in_the_gripper(angles[name]) for name in holding}
        self.shapes = robot.moving(angles, self.lowered)
        for name in holding:
            mount = robot.body.arms[name]
            foot = mount.foot - np.array([0, 0, self.lowered])
            upright = {robot.held.link: leaning(held or bottle(), self.standing[name])}
            self.shapes.append(robot.arm.at(angles[name], foot, mount.mirrored, upright)[-1])
        scan_point = mounted.position + SCAN_HEIGHT * mounted.rotation[:, 2]
        # The body model has a generous box around the L2. It would blind the L2 and touch things too early.
        fixed = [s for s in robot.fixed() if not s.inside(scan_point[None])[0]]
        self.own = Solids(_visible([Shape(s.kind, s.rotation, s.centre, s.size - 0.01) for s in fixed + self.shapes], mounted))
        self.shapes += robot.outline() + [s for s in fixed if s.size[1] <= 0.3]             # touches things
        self.shapes.append(Shape("cylinder", mounted.rotation, mounted.position + 0.0325 * mounted.rotation[:, 2],
                                 np.array([0.0375, 0.065])))                        # the real L2, manual v1.1

    def place(self, boxes, scene):
        """Other obstacles from now on, such as somebody who steps in or leaves."""
        self.scene = scene
        self.obstacles, self.coarse = (surface(boxes), surface(boxes, 0.05)) if boxes else (np.empty((0, 3)),) * 2

    def _silent(self, part):
        return any(start <= self.now < end for start, end in self.mute.get(part, ()))

    def cast(self, origins, directions):
        """The scene of the synthetic L2: the robot itself and the world around it."""
        return np.minimum(self.own.cast(origins, directions), self._world().cast(origins, directions))

    def _world(self):
        """What is around the robot, without the robot, as seen from it."""
        turn, at, scene = rpy(0, 0, self.yaw), [self.x, self.y, 0], self.scene

        class World:
            @staticmethod
            def cast(origins, directions):
                return scene.cast(origins @ turn.T + at, directions @ turn.T)
        return World

    def gap(self, at=None, coarse=False):
        """Smallest distance between the robot and the obstacles, exact up to 1 m. at: (x, y, yaw), else now."""
        x, y, yaw = at or (self.x, self.y, self.yaw)
        local = ((self.coarse if coarse else self.obstacles) - [x, y, 0]) @ rpy(0, 0, yaw)
        local = local[np.hypot(local[:, 0], local[:, 1]) < 1.3]
        return min([1.0] + [float(s.distance(local).min()) for s in self.shapes]) if len(local) else 1.0

    def _known(self, stamp):
        """What the wheels say about the position at that moment, or None."""
        return None if self._silent("odometry") else self._where(stamp)

    def _where(self, stamp):
        """What the odometry says about that moment."""
        return self.track[min(len(self.track) - 1, max(0, round(stamp / STEP)))][1:]

    def _moved(self, cloud, now):
        """Its points as seen from the robot at another time (base_shift_correction)."""
        stamp, points = cloud
        (x, y, yaw), (at_x, at_y, turned) = self._where(stamp), self._where(now)
        world = points @ rpy(0, 0, yaw).T + [x, y, 0]
        return (world - [at_x, at_y, 0]) @ rpy(0, 0, turned)

    def _look_around(self):
        if self.scanner and self.now >= self.next_scan:
            self.next_scan += SCAN_TIME
            if not self._silent("scan"):
                self.scans.append((self.now + SCAN_LATENCY, self.scanner.scan(self._world(), self.now + LATE)))
        while self.scans and self.scans[0][0] <= self.now:
            _, scan = self.scans.popleft()
            where = self.footing.update(scan, self._known(scan.stamp))
            for view in (self.filter.scan, self.plane):
                view.update(scan, where)
            if self.on_scan:
                self.on_scan(scan, self._known(scan.stamp))

    def _sense(self):
        self._look_around()
        for arrival, datagram in self.sensor.advance(self.now):
            clouds, imus = self.stream.feed(datagram, arrival)
            for imu in imus:
                self.filter.on_gravity(self.sensor.pose.up(*imu["quaternion"].astype(float)))
            for cloud in clouds:
                if self.stream.status(arrival).usable and cloud.stamp >= self.arms_since:
                    points = self.sensor.pose.to_base(cloud.points)
                    where = self.footing.where(cloud.stamp, self._known(cloud.stamp))
                    in_a_door = self.door is not None and self.door[0] < self.x < self.door[1] and not self._silent("door")
                    result = self.filter.process(points, self.angles, self.lowered, self.holding, cloud.stamp, where,
                                                 self.plane.around(where, cloud.stamp), in_a_door, False, self.hands)
                    if self.on_surroundings:
                        self.on_surroundings(cloud.stamp, result.surroundings, self._known(cloud.stamp))
                    if result.floor_sure:
                        self.waiting.append((arrival + self.latency, cloud.stamp, result))
        while self.waiting and self.waiting[0][0] <= self.now:
            _, stamp, result = self.waiting.popleft()
            if self._silent("clouds"):
                continue
            self.monitor.cloud = stamp, result.near
            self.latch.on_obstacles(stamp, *in_the_way(result.near), close_by(result.near), result.near)
            if self.governor:
                self.governor.on_obstacles(stamp, result.near)
            if not self._silent("arms"):
                self.latch.on_arms(stamp, *result.arms_free, *result.turns_seen, result.back, result.may_vanish)
                if self.governor:
                    self.governor.on_arms(stamp, *result.arms_free, *result.turns_seen, result.back)

    def _control(self, linear, turning):
        """A command on its way: governor, monitor, latch, drive. The latch also sends 20 times a second on its own."""
        tells = self.now >= self.next_command
        if tells:
            self.next_command += COMMAND
            if self.governor:
                linear, turning = self.governor.limit(linear, turning, self.now)
            self.latch.on_request(linear, turning, self.now)
            self.monitor.command = linear, turning
        if said := self.monitor.work(self.now, self.wheels_at, self._moved):
            linear, turning, zone = said
            if zone:
                self.latch.on_stop(zone, self.now)
            if not self._silent("monitor"):
                self.latch.on_command(*((0.0, 0.0) if zone else (linear, turning)), self.now)
                tells = True
        if tells:
            self.drivetrain.command(*self.latch.output(self.now), self.now)

    def step(self, linear, turning):
        self.now += STEP
        v, w = self.drivetrain.step(self.now, STEP)
        turned, share = next((sill[2:] for sill in self.sills if v > 0.0 and sill[0] < self.x < sill[1]), (0.0, 1.0))
        self.x, self.y, self.yaw = _rolled((self.x, self.y, self.yaw), v * STEP * share, w * STEP + v * STEP * share * turned)
        self.believed = _rolled(self.believed, v * STEP * (1 + self.drift[0]), w * STEP * (1 + self.drift[1]))
        self.track.append((self.now, *self.believed))
        self.sensor.turning = np.array([0.0, 0.0, w])
        if self.now >= self.next_wheels:
            self.next_wheels, self.wheels_at = self.next_wheels + ODOMETRY, self.now
            self.latch.on_wheels(v * (1 + self.drift[0]), w * (1 + self.drift[1]), self.now)
        self._sense()
        self._control(linear, turning)

    def wait(self, seconds):
        for _ in range(round(seconds / STEP)):
            self.step(0.0, 0.0)

    def drive(self, linear, turning=0.0, limit=20.0, insist=0.0):
        """Release the latch, ask for this speed and wait until the robot is stopped, touches or time is up.

        insist: s to go on asking after the stop. A robot that then moves again must not touch anything.
        """
        self.wait(0.9)                      # the stream needs 0.5 s until it is usable
        done, why = self.latch.release(self.now)
        if not done:
            return Outcome(False, why, self.gap(), -self.x - FRONT, self.yaw, 0.0, 0.0, True)
        start, closest, fastest, still = self.now, (self.gap(coarse=True), None), 0.0, 0
        while self.now - start < limit and still < 5 and closest[0] > 0:
            for _ in range(10):
                self.step(linear, turning)
            v, w = self.drivetrain.linear, self.drivetrain.turning
            fastest = max(fastest, abs(v))
            if (gap := self.gap(coarse=True)) < closest[0]:
                closest = gap, (self.x, self.y, self.yaw)
            still = still + 1 if v == 0 and w == 0 and self.now - start > 0.5 else 0
        stopped, end = still >= 5, self.now + insist
        while stopped and self.now < end and closest[0] > 0:
            for _ in range(10):
                self.step(linear, turning)
            if (gap := self.gap(coarse=True)) < closest[0]:
                closest = gap, (self.x, self.y, self.yaw)
        gap = min(self.gap(closest[1]), self.gap())
        reason = self.latch.reason or ("governor" if stopped else "")
        return Outcome(stopped, reason, gap, -self.x - FRONT, self.yaw, fastest, self.now - start,
                       self.latch.needs_person)


def start_gap(speed, acceleration=0.5):
    """Room before the first stop zone to reach the speed and to be seen."""
    return stopping_distance(speed) + speed ** 2 / (2 * acceleration) + 0.3 * speed + 0.12
