"""HomeMy in a virtual home with real physics (MuJoCo). Simulation only.

Takes the place of world.FloorPlanWorld in the test stand (sim_base_node): same methods, but the robot
has weight, two driven wheels, two swivelling casters and a body, and the rays of the LiDARs hit walls and
furniture at their real height. What the wheels do comes from the simulated motors (ess23_sim), whose ramps
follow the model measured on Amadeus.

Frames: ``pose`` is base_link, the floor below the middle of the drive axle, as everywhere in the drive
software. The body in MuJoCo has its origin in base_footprint, the floor below the centre of the robot,
0.0906 m behind the axle.
"""

from __future__ import annotations

import math
from typing import Container, Dict, List, Mapping, Optional, Sequence, Tuple

import mujoco
import numpy as np
import yaml

from homemy_simulation import carried
from homemy_simulation.arms import Reaching
from homemy_simulation.home import Home
from homemy_simulation.people import PARTS, bodies_xml

HOME, WEBS, HULL, SHOWN = 1, 2, 3, 4      # geom groups: home; ring webs and struts; outer shape; wheels
CASTER_X, CASTER_Y = -0.150, 0.170        # the axis on which a caster swivels, homemy.step; size in mass_model.yaml
TYRE_HALF_WIDTH = 0.0118                  # tread 23.6 mm
MOTOR_TORQUE = 18.0                       # Nm at the wheel: ESS23-20 with 2 Nm, gear 10:1, 90 %
# MuJoCo contact: time constant and damping. A printed TPU tyre gives way about 2 mm under 11 kg; a stiff
# wheel would bounce off the floor at every quick start. Assumed, not measured.
TYRE_SOFTNESS, TYRE_GRIP = "0.02 0.7", 0.8
# A carpet with a pile of 10 mm: under the casters it gives way by 3.6 mm, under the wide drive wheels by 0.7. Assumed.
CARPET = 'priority="2" solref="0.02 1" solimp="0.8 0.8 0.001"'
SERVO_KP, SERVO_KV = 1500.0, 30.0        # Nm/rad and Nm s/rad: a closed-loop stepper follows its position
MOST_BEHIND = 0.05                        # rad the wheel may lag behind its target, then the motor loses steps
REACH = 0.33                              # m from the middle of the robot to its farthest corner

# The outer shape in level slices: (z0, z1, half length, half width, corner radius, x of the middle).
# Base and bell from homemy.step and hardware/bell, arms hanging as in robot-geometry.md.
SLICES = (
    (0.038, 0.240, 0.200, 0.2500, 0.100, 0.0),
    (0.240, 0.320, 0.197, 0.2415, 0.100, 0.0),
    (0.320, 0.400, 0.180, 0.2080, 0.085, 0.0),
    (0.400, 0.517, 0.150, 0.1825, 0.065, 0.0),
    (0.517, 1.147, 0.138, 0.1750, 0.065, 0.0),
    (1.147, 1.291, 0.065, 0.0650, 0.000, 0.015),
)
ARMS = ((0.349, 1.119, -0.049, 0.049, 0.178, 0.310),)       # z0, z1, x0, x1, y0, y1; both sides


def arm_parts(carries: Mapping[str, str], without: Container[str] = ()) -> Dict[str, List[carried.Part]]:
    """name -> level slices of each arm, and of what its hand carries: (z0, z1, x0, x1, y0, y1, corner radius)."""

    found = {}
    for side in (side for side in carried.SIDES if side not in without):
        parts = (*carried.ARM, carried.thing_part(carried.THINGS[carries[side]])) if side in carries else [(*arm, 0.0) for arm in ARMS]
        found[side] = [carried.on(side, part) for part in parts]
    return found


def mass_properties(model: dict, carries: Mapping[str, str] = {}, reaching: Mapping[str, Reaching] = {}) -> Tuple[float, np.ndarray, np.ndarray]:
    """Mass, centre of mass and principal-axes-free inertia (3 x 3) of the mass table, and of what the hands carry."""

    kg = np.array([float(p["kg"]) for p in model["parts"]])
    at = np.array([p["at"] for p in model["parts"]], dtype=float)
    scale = float(model["total_kg"]) / kg.sum()
    kg = kg * scale
    for side, more in zip(carries, carried.masses(dict(carries))):
        arm = [p["name"] for p in model["parts"]].index("Arm " + carried.ARM_OF[side])
        at[arm, 0] += carried.ARM_AHEAD
        kg, at = np.append(kg, more["kg"]), np.vstack([at, more["at"]])
    for side, arm in reaching.items():
        where = [p["name"] for p in model["parts"]].index("Arm " + carried.ARM_OF[side])
        at[where] += arm.ahead / kg[where]
        for more in arm.holds:
            kg, at = np.append(kg, more["kg"]), np.vstack([at, more["at"]])
    centre = (kg[:, None] * at).sum(axis=0) / kg.sum()
    r = at - centre
    inertia = np.zeros((3, 3))
    for m, d in zip(kg, r):
        inertia += m * ((d @ d + 0.08 ** 2) * np.eye(3) - np.outer(d, d))      # every part about 10 cm large
    return float(kg.sum()), centre, inertia


def _box(name: str, box, group: int, extra: str = "") -> str:
    x0, x1, y0, y1, z0, z1 = box
    return (f'<geom name="{name}" type="box" group="{group}" pos="{(x0 + x1) / 2:.5f} {(y0 + y1) / 2:.5f} {(z0 + z1) / 2:.5f}" '
            f'size="{(x1 - x0) / 2:.5f} {(y1 - y0) / 2:.5f} {(z1 - z0) / 2:.5f}" {extra}/>')


def _outline(name: str, z0, z1, a, b, radius, middle, aside=0.0) -> List[str]:
    """A slice with rounded corners: two boxes and four upright cylinders; one cylinder if nothing else is left of it."""

    upright = lambda which, x, y: (f'<geom name="{name}_c{which}" type="cylinder" class="hull" pos="{x:.5f} {y:.5f} {(z0 + z1) / 2:.5f}" '
                                   f'size="{radius:.5f} {(z1 - z0) / 2:.5f}"/>')            # noqa: E731
    if radius <= 0.0:
        return [_box(name, (middle - a, middle + a, aside - b, aside + b, z0, z1), HULL, 'class="hull"')]
    if min(a, b) - radius < 1e-6:
        return [upright(0, middle, aside)]
    return [_box(name + "_a", (middle - a, middle + a, aside - b + radius, aside + b - radius, z0, z1), HULL, 'class="hull"'),
            _box(name + "_b", (middle - a + radius, middle + a - radius, aside - b, aside + b, z0, z1), HULL, 'class="hull"'),
            *(upright(i, middle + sx * (a - radius), aside + sy * (b - radius)) for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))))]


def _any(name: str, shape, solid: bool) -> str:
    """A box or cylinder of an arm, turned as it is (homemy_l2.shapes.Shape)."""

    turn, size = np.zeros(4), shape.size / 2 if shape.kind == "box" else (shape.size[0], shape.size[1] / 2)
    mujoco.mju_mat2Quat(turn, np.ascontiguousarray(shape.rotation, dtype=float).ravel())
    said = lambda values: " ".join(f"{v:.5f}" for v in values)                              # noqa: E731
    return (f'<geom name="{name}" class="hull" type="{shape.kind}" pos="{said(shape.centre)}" quat="{said(turn)}" size="{said(size)}"'
            + ("/>" if solid else ' contype="0" conaffinity="0"/>'))


def build_xml(home: Home, geometry: dict, mass_model: dict, wheel_radius: float, wheel_separation: float,
              carries: Mapping[str, str] = {}, reaching: Mapping[str, Reaching] = {}) -> str:
    shift = float(geometry["design_to_base_link_x"])
    kg, centre, inertia = mass_properties(mass_model, carries, reaching)
    wheel_kg, caster_kg = 0.39, 0.05
    own = kg - 2 * wheel_kg - 2 * caster_kg
    caster_radius, trail = float(mass_model["casters_mm"][0]) / 2000, float(mass_model["casters_mm"][1]) / 1000
    homes = [_box(f"home_{i}_{k}", box, HOME, ('class="floor" ' + CARPET * part.soft) if part.kind == "floor" else 'class="home"')
             for i, part in enumerate(home.parts) for k, box in enumerate(part.boxes)]
    hull = [g for i, s in enumerate(SLICES) for g in _outline(f"hull_{i}", *s)]
    hull += [g for side, parts in arm_parts(carries, reaching).items() for i, (z0, z1, x0, x1, y0, y1, r) in enumerate(parts)
             for g in _outline(f"arm_{i}_{side[0]}", z0, z1, (x1 - x0) / 2, (y1 - y0) / 2, r, (x0 + x1) / 2, (y0 + y1) / 2)]
    hull += [_any(f"arm_{i}_{side[0]}", shape, arm.solid) for side, arm in reaching.items() for i, shape in enumerate(arm.shapes)]
    webs, struts = [], geometry["struts"]
    for name, sign in (("left", 1), ("right", -1)):
        y = sorted((sign * struts["y_inner"], sign * struts["y_outer"]))
        webs.append(_box("strut_" + name, (struts["x_min"] + shift, struts["x_max"] + shift, *y, 0.042, struts["z_top"]), WEBS, 'class="web"'))
    for name, (x0, x1, y0, y1) in geometry["slot_webs"].items():
        t = 0.003
        x = (x0 + shift - t / 2, x1 + shift + t / 2) if x0 == x1 else (x0 + shift, x1 + shift)
        y = (y0 - t / 2, y1 + t / 2) if y0 == y1 else (y0, y1)
        webs.append(_box("web_" + name, (*x, *y, 0.144, 0.184), WEBS, 'class="web"'))
    wheels, half = [], wheel_separation / 2
    for name, y in (("left", half), ("right", -half)):
        wheels.append(f'''<body name="wheel_{name}" pos="{shift} {y:.5f} {wheel_radius:.5f}">
        <joint name="wheel_{name}" type="hinge" axis="0 1 0" armature="0.004"/>
        <geom name="wheel_{name}" class="tyre" type="ellipsoid" size="{wheel_radius:.5f} {TYRE_HALF_WIDTH} {wheel_radius:.5f}" mass="{wheel_kg}"/></body>''')
    for name, y in (("left", CASTER_Y), ("right", -CASTER_Y)):
        wheels.append(f'''<body name="caster_{name}" pos="{CASTER_X} {y} {caster_radius + 0.012}">
        <joint name="swivel_{name}" type="hinge" axis="0 0 1" damping="0.002" armature="0.00002"/>
        <inertial pos="0 0 0" mass="{caster_kg / 2}" diaginertia="0.00001 0.00001 0.00001"/>
        <body pos="{-trail} 0 -0.012"><joint name="roll_{name}" type="hinge" axis="0 1 0" damping="0.0004" armature="0.00001"/>
        <geom name="caster_{name}" class="caster" type="ellipsoid" size="{caster_radius} 0.007 {caster_radius}" mass="{caster_kg / 2}"/></body></body>''')
    ixx, iyy, izz = inertia[0, 0], inertia[1, 1], inertia[2, 2]
    ixy, ixz, iyz = inertia[0, 1], inertia[0, 2], inertia[1, 2]
    lidar, imu = geometry["lidar"], geometry["imu"]
    return f'''<mujoco model="homemy">
  <compiler angle="degree"/>
  <option timestep="0.001" integrator="implicitfast" cone="elliptic" impratio="5"/>
  <default>
    <default class="home"><geom contype="2" conaffinity="1" friction="0.5"/></default>
    <default class="floor"><geom contype="2" conaffinity="1" friction="0.8"/></default>
    <default class="hull"><geom type="box" group="{HULL}" contype="1" conaffinity="2" mass="0" friction="0.3"/></default>
    <default class="web"><geom contype="0" conaffinity="0" mass="0"/></default>
    <default class="tyre"><geom group="{SHOWN}" contype="1" conaffinity="2" condim="4" friction="{TYRE_GRIP} 0.004 0.0001" solref="{TYRE_SOFTNESS}" priority="1"/></default>
    <default class="caster"><geom group="{SHOWN}" contype="1" conaffinity="2" condim="4" friction="0.5 0.002 0.0001" solref="0.01 1" priority="1"/></default>
  </default>
  <worldbody>
    <geom name="ground" type="plane" size="40 40 0.1" group="{HOME}" contype="2" conaffinity="1" friction="0.8"/>
    {"".join(homes)}{"".join(bodies_xml(i, p, HOME) for i, p in enumerate(home.people))}
    <body name="homemy" pos="0 0 0">
      <freejoint name="free"/>
      <inertial pos="{centre[0]:.5f} {centre[1]:.5f} {centre[2]:.5f}" mass="{own:.4f}" fullinertia="{ixx:.5f} {iyy:.5f} {izz:.5f} {ixy:.5f} {ixz:.5f} {iyz:.5f}"/>
      <site name="lidar" pos="{lidar['x'] + shift:.5f} {lidar['y']} {lidar['z']}"/>
      <site name="imu" pos="{imu['x'] + shift:.5f} {imu['y']} {imu['z']}"/>
      {"".join(hull)}{"".join(webs)}{"".join(wheels)}
    </body>
  </worldbody>
  <actuator>
    <position name="left" joint="wheel_left" kp="{SERVO_KP}" kv="{SERVO_KV}" forcerange="-{MOTOR_TORQUE} {MOTOR_TORQUE}"/>
    <position name="right" joint="wheel_right" kp="{SERVO_KP}" kv="{SERVO_KV}" forcerange="-{MOTOR_TORQUE} {MOTOR_TORQUE}"/>
  </actuator>
  <sensor><gyro site="imu"/><accelerometer site="imu"/></sensor>
</mujoco>'''


class HomeWorld3D:
    """The robot in the home. Not thread-safe by itself, except ``ray_view``."""

    def __init__(self, home: Home, geometry: dict, mass_model: dict, wheel_radius: Optional[float] = None,
                 wheel_separation: Optional[float] = None, start: Optional[Sequence[float]] = None, carries: str = "") -> None:
        """carries: what the hands hold, as in carried.py."""

        self.home, self.shift = home, float(geometry["design_to_base_link_x"])
        self.wheel_radius = float(wheel_radius or geometry["drive_wheels"]["radius"])
        self.wheel_separation = float(wheel_separation or geometry["drive_wheels"]["separation"])
        self.geometry, self.mass_model, self.people = geometry, mass_model, home.people
        self._build(carries)
        solid = [(b, p.name) for p in home.parts if p.kind != "floor" for b in p.boxes]
        self.solid, self.solid_names = np.array([b for b, _ in solid]), [n for _, n in solid]
        self.start = np.asarray(start if start is not None else home.start, dtype=float)
        self.travel, self.minimum_clearance, self.collision, self.touched = 0.0, math.inf, False, ""
        self.nearest_to_a_person = math.inf         # m, while the robot moved and the person stood
        self.leftover, self.since_check = 0.0, 1.0
        self.place(self.start)

    def _build(self, carries: str, reaching: Mapping[str, Reaching] = {}) -> None:
        self.carries, self.reaching = carried.parse(carries), dict(reaching)
        self.xml = build_xml(self.home, self.geometry, self.mass_model, self.wheel_radius, self.wheel_separation, self.carries, self.reaching)
        self.model = mujoco.MjModel.from_xml_string(self.xml)
        self.data = mujoco.MjData(self.model)
        self.dt = self.model.opt.timestep
        named = lambda kind, name: mujoco.mj_name2id(self.model, kind, name)            # noqa: E731
        self.body = named(mujoco.mjtObj.mjOBJ_BODY, "homemy")
        self.sites = {n: named(mujoco.mjtObj.mjOBJ_SITE, n) for n in ("lidar", "imu")}
        joint = lambda n: self.model.jnt_qposadr[named(mujoco.mjtObj.mjOBJ_JOINT, n)]    # noqa: E731
        speed = lambda n: self.model.jnt_dofadr[named(mujoco.mjtObj.mjOBJ_JOINT, n)]     # noqa: E731
        self.wheel_q = [joint("wheel_left"), joint("wheel_right")]
        self.wheel_v = [speed("wheel_left"), speed("wheel_right")]
        self.swivel_q = [joint("swivel_left"), joint("swivel_right")]
        self.hull = {i for i in range(self.model.ngeom) if self.model.geom_group[i] == HULL}
        self.people_at = [self.model.body_mocapid[named(mujoco.mjtObj.mjOBJ_BODY, f"person_{i}_{k}")]
                          for i in range(len(self.people)) for k in range(PARTS)]

    def carry(self, carries: str, reaching: Mapping[str, Reaching] = {}) -> None:
        """From now on the hands hold this (carried.py), "" for nothing, and these arms are in some other pose (arms.py).

        The robot goes on standing or rolling as it did. An arm that reaches out counts for touching, but not in ``clearance``,
        for over a table nothing there is meant to be far away. Takes 3 ms."""

        before = self.data
        self._build(carries, reaching)
        for name in ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat"):
            getattr(self.data, name)[:] = getattr(before, name)
        self.data.time = before.time
        mujoco.mj_forward(self.model, self.data)

    # --- the interface of world.FloorPlanWorld -----------------------------------------------------

    def place(self, pose: Sequence[float], in_a_door: bool = False) -> None:
        x, y, yaw = (float(v) for v in pose)
        if not in_a_door and self.room_of((x, y)) is None:
            raise ValueError("the pose lies in no room")
        mujoco.mj_resetData(self.model, self.data)
        self.show_people()
        q = self.data.qpos
        q[:3] = x - self.shift * math.cos(yaw), y - self.shift * math.sin(yaw), 0.0
        q[3:7] = math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)
        for a in self.swivel_q:
            q[a] = 0.0
        mujoco.mj_forward(self.model, self.data)
        if self.clearance()[0] <= 0.0:
            raise ValueError("the robot touches an obstacle at that pose")
        for _ in range(400):                    # settle on the wheels
            self.data.ctrl[:] = self.data.qpos[self.wheel_q]
            mujoco.mj_step(self.model, self.data)
        self.target = self.data.qpos[self.wheel_q].copy()
        self.wheel_zero = np.array([self.data.qpos[a] for a in self.wheel_q])
        self.minimum_clearance = self.clearance()[0]

    def show_people(self) -> None:
        """Puts the bodies of the people where they are now; seen from the next step or ``mj_kinematics`` on."""

        for at, (x, y, yaw) in zip(self.people_at, (place for person in self.people for place in person.places())):
            self.data.mocap_pos[at] = x, y, 0.0
            self.data.mocap_quat[at] = math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)

    def room_of(self, point: Sequence[float]) -> Optional[str]:
        return self.home.room_of(float(point[0]), float(point[1]))

    @property
    def rotation(self) -> np.ndarray:
        return self.data.xmat[self.body].reshape(3, 3)

    @property
    def centre(self) -> np.ndarray:
        """Position of base_footprint in the world, with its height above the floor."""

        return self.data.xpos[self.body]

    @property
    def pose(self) -> np.ndarray:
        r = self.rotation
        axle = self.centre + r @ [self.shift, 0.0, 0.0]
        return np.array([axle[0], axle[1], math.atan2(r[1, 0], r[0, 0])])

    @property
    def tilt(self) -> Tuple[float, float]:
        """Pitch (positive: nose down) and roll in rad."""

        r = self.rotation
        return math.asin(max(-1.0, min(1.0, -r[2, 0]))), math.atan2(r[2, 1], r[2, 2])

    @property
    def wheel_angles(self) -> np.ndarray:
        """Way of each wheel in metres, as the encoders count it."""

        return (np.array([self.data.qpos[a] for a in self.wheel_q]) - self.wheel_zero) * self.wheel_radius

    @property
    def velocity(self) -> np.ndarray:
        """(v, w) from the turning wheels; what the body really does is in ``body_velocity``."""

        left, right = (self.data.qvel[a] * self.wheel_radius for a in self.wheel_v)
        return np.array([(left + right) / 2, (right - left) / self.wheel_separation])

    @property
    def body_velocity(self) -> Tuple[float, float]:
        """True speed of the axle along the robot and its true turning rate."""

        turn = float(self.rotation[:, 2] @ self.rotation @ self.data.qvel[3:6])
        axle = self.data.qvel[:3] + np.cross(self.rotation @ self.data.qvel[3:6], self.rotation @ [self.shift, 0.0, 0.0])
        return float(self.rotation[:, 0] @ axle), turn

    def integrate_span(self, command: Sequence[float], span: float) -> None:
        """Turn the wheels as commanded (v, w at the wheels) for ``span`` seconds."""

        v, w = float(command[0]), float(command[1])
        if not (math.isfinite(v) and math.isfinite(w)):
            raise ValueError("non-finite command")
        half = self.wheel_separation / 2
        speeds = np.array([v - w * half, v + w * half]) / self.wheel_radius
        lag = speeds * SERVO_KV / SERVO_KP          # the servo holds the wheel this far behind while it turns
        self.leftover += max(0.0, span)
        steps = int(self.leftover / self.dt)
        self.leftover -= steps * self.dt
        before = self.pose
        if self.people:
            for person in self.people:
                person.advance(steps * self.dt, (*self.centre[:2], REACH))
            self.show_people()
        while steps > 0:
            n = min(steps, 5)
            steps -= n
            self.target += speeds * n * self.dt
            wheels = self.data.qpos[self.wheel_q]
            self.target = np.clip(self.target, wheels - MOST_BEHIND, wheels + MOST_BEHIND)
            self.data.ctrl[:] = self.target + lag
            mujoco.mj_step(self.model, self.data, n)
        after = self.pose
        self.travel += math.hypot(after[0] - before[0], after[1] - before[1])
        for i in range(self.data.ncon):
            pair = self.data.contact.geom[i]
            for own, other in (pair, pair[::-1]):
                if own in self.hull and other not in self.hull:
                    name = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_GEOM, other)       # home_<part>_<box>
                    self.collision, self.touched = True, self._called(name)
        self.since_check += span
        if self.since_check >= 0.05:
            self.since_check = 0.0
            self.minimum_clearance = min(self.minimum_clearance, self.clearance()[0])
            if self.people and math.hypot(after[0] - before[0], after[1] - before[1]) > 0.01 * span:
                self.nearest_to_a_person = min(self.nearest_to_a_person, self.clearance_to_people(standing=True)[0])

    def _called(self, geom: str) -> str:
        """home_<part>_<box> or person_<number>_<part>"""

        kind, *number = geom.split("_")
        return {"home": self.home.parts, "person": self.people}[kind][int(number[0])].name if kind in ("home", "person") else geom

    def clearance_to_people(self, standing: bool = False) -> Tuple[float, str]:
        """``standing``: only to those who stand. Who walks past the robot comes as near as he likes."""

        boxes = [(box, person.name) for person in self.people if not (standing and person.walking) for box in person.boxes()]
        return self._clearance(np.array([b for b, _ in boxes]), [name for _, name in boxes]) if boxes else (math.inf, "")

    def clearance(self) -> Tuple[float, str]:
        """Smallest level distance of the outer shape to walls and furniture, height by height, and to what."""

        return self._clearance(self.solid, self.solid_names)

    def _clearance(self, solid: np.ndarray, names: List[str]) -> Tuple[float, str]:

        x, y, _ = self.centre
        yaw = self.pose[2]
        best, what = math.inf, ""
        parts = [(z0, z1, m - a + r, m + a - r, -b + r, b - r, r) for z0, z1, a, b, r, m in SLICES]
        parts += [(z0, z1, x0 + r, x1 - r, y0 + r, y1 - r, r) for both in arm_parts(self.carries, self.reaching).values() for z0, z1, x0, x1, y0, y1, r in both]
        # From the middle of the robot to every box. A part of the shape reaches only so far from the middle: no box is nearer
        # to it than that less the reach, and the nearest at most that plus the reach. Of 1400 boxes a few dozen are left.
        away = np.hypot(np.maximum(np.maximum(solid[:, 0] - x, x - solid[:, 1]), 0.0),
                        np.maximum(np.maximum(solid[:, 2] - y, y - solid[:, 3]), 0.0))
        for z0, z1, x0, x1, y0, y1, r in parts:
            level = np.flatnonzero((solid[:, 4] < z1) & (solid[:, 5] > z0))
            if not len(level):
                continue
            reach = math.hypot(max(abs(x0), abs(x1)), max(abs(y0), abs(y1))) + r
            near = level[away[level] <= away[level].min() + 2.0 * reach]
            d = _rectangles(solid[near], (x0, x1, y0, y1), x, y, yaw) - r
            i = int(d.argmin())
            if d[i] < best:
                best, what = float(d[i]), names[int(near[i])]
        return max(0.0, best), what

    # --- sensors -----------------------------------------------------------------------------------

    def imu(self) -> Tuple[np.ndarray, np.ndarray]:
        """Specific force (m/s^2) and turning rate (rad/s) at the IMU, robot axes."""

        s = self.data.sensordata
        return s[3:6].copy(), s[:3].copy()

    def laser(self, beams: int = 720, maximum: float = 25.0, noise_m: float = 0.0,
              rng: Optional[np.random.Generator] = None, angles: Optional[np.ndarray] = None):
        """One scan in the LiDAR frame, with the robot's own ring webs and struts. See FloorPlanWorld.laser."""

        if angles is None:
            angles = -math.pi + np.arange(beams) * 2 * math.pi / beams
        angles = np.asarray(angles, dtype=float)
        site = self.sites["lidar"]
        rotation = self.data.site_xmat[site].reshape(3, 3)
        directions = np.stack((np.cos(angles), np.sin(angles), np.zeros(len(angles))), axis=1) @ rotation.T
        ranges = cast(self.model, self.data, self.data.site_xpos[site], directions, (HOME, WEBS), maximum)
        if noise_m > 0.0:
            rng = rng or np.random.default_rng(0)
            hit = ranges < maximum
            ranges = np.where(hit, ranges + rng.normal(0.0, noise_m, len(ranges)), ranges)
        return angles, ranges


def _rectangles(boxes: np.ndarray, own, x: float, y: float, yaw: float) -> np.ndarray:
    """Distance of the turned rectangle ``own`` (x0, x1, y0, y1 in the robot) to level boxes; 0 on contact."""

    c, s = math.cos(yaw), math.sin(yaw)
    x0, x1, y0, y1 = own
    shape = np.array([(x + c * a - s * b, y + s * a + c * b) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    objects = np.stack([boxes[:, [0, 2]], boxes[:, [1, 2]], boxes[:, [1, 3]], boxes[:, [0, 3]]], axis=1)
    axes = np.array([(1.0, 0.0), (0.0, 1.0), (c, s), (-s, c)])
    a, b = shape @ axes.T, objects @ axes.T
    apart = ((b.max(axis=1) < a.min(axis=0)) | (a.max(axis=0) < b.min(axis=1))).any(axis=1)
    found = np.full(len(objects), math.inf)
    for points, edges in ((np.broadcast_to(shape, objects.shape), objects), (objects, np.broadcast_to(shape, objects.shape))):
        along = np.roll(edges, -1, axis=1) - edges
        delta = points[:, None, :, :] - edges[:, :, None, :]
        part = np.clip((delta * along[:, :, None, :]).sum(-1) / np.maximum((along * along).sum(-1), 1e-12)[:, :, None], 0.0, 1.0)
        found = np.minimum(found, np.linalg.norm(delta - part[..., None] * along[:, :, None, :], axis=-1).min(axis=(1, 2)))
    return np.where(apart, found, 0.0)


def cast(model, data, origin, directions: np.ndarray, groups: Sequence[int], maximum: float) -> np.ndarray:
    """First hit along each unit direction (world axes) from one origin; ``maximum`` where nothing is hit."""

    allowed = np.zeros(6, dtype=np.uint8)
    allowed[list(groups)] = 1
    n = len(directions)
    which, distance = np.zeros(n, dtype=np.int32), np.zeros(n)
    mujoco.mj_multiRay(model, data, np.asarray(origin, dtype=float), np.ascontiguousarray(directions, dtype=float).ravel(), allowed, True, -1,
                       which, distance, None, n, maximum)
    return np.where(distance < 0.0, maximum, np.minimum(distance, maximum))


def load(home_file: str, geometry_file: str, mass_file: str, **more) -> HomeWorld3D:
    with open(geometry_file, encoding="utf-8") as g, open(mass_file, encoding="utf-8") as m:
        return HomeWorld3D(Home.from_file(home_file), yaml.safe_load(g), yaml.safe_load(m), **more)
