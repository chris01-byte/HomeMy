"""Where the robot itself is: the fixed body and the arms in their present pose.

Body and shoulders come from HomeMy's body model (hardware/arm-body-model/homemy.yaml, format 1 of
the arm repository), the arm links from the collision shapes in the arm's URDF. All results are in
base_footprint.
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from .frames import about, rpy
from .shapes import Shape

MIRROR = np.diag([1.0, -1.0, 1.0])
# (up to this height in m, radius of the vertical corners in m), the smallest one in HomeMy's CAD: base and
# bell, tower. The body model has sharp corners, which would swing out 4 cm too far.
CORNERS = ((0.301, 0.10), (0.361, 0.10), (0.441, 0.10), (9.0, 0.06))


def _vector(element, name, default="0 0 0"):
    return np.array([float(v) for v in (default if element is None else element.get(name, default)).split()])


class ArmModel:
    """The arm's chain and collision shapes from its expanded URDF."""

    def __init__(self, urdf):
        root = ET.fromstring(urdf)
        self.joints, children = [], set()
        for j in root.findall("joint"):
            origin, axis, mimic = j.find("origin"), j.find("axis"), j.find("mimic")
            kind = j.get("type")
            if kind not in ("revolute", "continuous", "prismatic", "fixed") or mimic is not None:
                raise ValueError(f"joint {j.get('name')}: {'mimic' if mimic is not None else kind} is not supported")
            self.joints.append((j.get("name"), kind, j.find("parent").get("link"), j.find("child").get("link"),
                                _vector(origin, "xyz"), rpy(*_vector(origin, "rpy")), _vector(axis, "xyz", "1 0 0")))
            children.add(j.find("child").get("link"))
        links = [link.get("name") for link in root.findall("link")]
        [self.root] = [name for name in links if name not in children]
        self.names = [j[0] for j in self.joints if j[1] != "fixed"]
        self.shapes = {}
        for link in root.findall("link"):
            for body in link.findall("collision"):
                box, cylinder = body.find("geometry/box"), body.find("geometry/cylinder")
                if box is not None:
                    kind, size = "box", _vector(box, "size")
                elif cylinder is not None:
                    kind, size = "cylinder", np.array([float(cylinder.get(k)) for k in ("radius", "length")])
                else:
                    raise ValueError(f"link {link.get('name')}: only boxes and cylinders are supported")
                origin = body.find("origin")
                self.shapes.setdefault(link.get("name"), []).append(
                    Shape(kind, rpy(*_vector(origin, "rpy")), _vector(origin, "xyz"), size))

    def frames(self, angles):
        """link -> (rotation, position) in the frame of the arm's root. angles: joint name -> rad."""
        frames, todo = {self.root: (np.eye(3), np.zeros(3))}, list(self.joints)
        while todo:
            waiting = []
            for name, kind, parent, child, xyz, turn, axis in todo:
                if parent not in frames:
                    waiting.append((name, kind, parent, child, xyz, turn, axis))
                    continue
                r, t = frames[parent]
                t, r = t + r @ xyz, r @ turn
                if kind == "prismatic":
                    t = t + r @ axis * angles[name]
                elif kind != "fixed":
                    r = r @ about(axis, angles[name])
                frames[child] = r, t
            if len(waiting) == len(todo):
                raise ValueError("the URDF is not one connected chain")
            todo = waiting
        return frames

    def at(self, angles, foot, mirrored=False, extra=None):
        """Shapes in base_footprint. angles: joint name -> rad, foot: position of the arm's root.

        extra: {link: shape in the frame of that link}, such as an object in the gripper.
        """
        frames, placed = self.frames(angles), []
        groups = list(self.shapes.items()) + [(link, [shape]) for link, shape in (extra or {}).items()]
        for link, shapes in groups:
            r, t = frames[link]
            for s in shapes:
                turn, centre = r @ s.rotation, t + r @ s.centre
                if mirrored:            # a mirrored box or cylinder is the same body, turned
                    turn, centre = MIRROR @ turn @ MIRROR, MIRROR @ centre
                placed.append(Shape(s.kind, turn, centre + foot, s.size))
        return placed


@dataclass
class ArmMount:
    foot: np.ndarray            # root of the arm with the lift at the top
    mirrored: bool


@dataclass
class BodyModel:
    boxes: list                 # fixed shapes
    lifted: list                # shapes that move with the lift
    arms: dict                  # name -> ArmMount
    lift_travel: float


BODY_MODEL = Path("hardware") / "arm-body-model" / "homemy.yaml"


def find_body():
    """The body model of the clone in which this was built, or None. On a new computer nobody has set ROBOTERARM_KOERPER yet, and the
    first command of the commissioning failed for that (rehearsed, 2026-12-26)."""
    return next((folder / BODY_MODEL for folder in Path(__file__).resolve().parents if (folder / BODY_MODEL).is_file()), None)


def load_body(path=""):
    """Read a body model of format 1. Boxes that stand for an arm at rest are left out. path: empty for the one of this clone."""
    path = path or find_body()
    if not path:
        raise ValueError(f"no body model found: set body_model or ROBOTERARM_KOERPER to {BODY_MODEL} of HomeMy")
    with open(path, encoding="utf-8") as source:
        data = yaml.safe_load(source)
    if data.get("format") != 1:
        raise ValueError(f"{path}: format 1 expected, got {data.get('format')}")
    boxes, lifted = [], []
    for part in data["koerper"]:
        if "gehoert_zu" in part:
            continue
        lo, hi = np.array(part["von"], float), np.array(part["bis"], float)
        if not (lo < hi).all():
            raise ValueError(f"{path}: box {part['name']} is empty")
        (lifted if part.get("mit_hub") else boxes).append(Shape("box", np.eye(3), (lo + hi) / 2, hi - lo))
    arms = {name: ArmMount(np.array(arm["fuss"], float), bool(arm.get("gespiegelt", False)))
            for name, arm in data["arme"].items()}
    return BodyModel(boxes, lifted, arms, float(data["hubweg"]))


def leaning(shape, up):
    """What stands along x of the grasp point, turned so that it stands along up: from its bottom to its top, a unit vector there."""
    x, y, z = up
    v = np.array([[0.0, -y, -z], [y, 0.0, 0.0], [z, 0.0, 0.0]])                 # the shortest turn from x to there
    turn = np.eye(3) + v + v @ v / max(1.0 + x, 1e-6)
    return Shape(shape.kind, turn @ shape.rotation, turn @ shape.centre, shape.size)


@dataclass
class HeldObject:
    """Room for an object in the gripper. If the gripper was level when it gripped, the object stands along x of the grasp point
    (arm repository, held_surface). If it pointed down, the object leans in the gripper, and the arm carries it upright again.

    The arm grips at most 6 cm above the bottom (arm repository, contracts/gelenke.md) and carries the
    grasp point 14 cm above a table. A deeper room would keep the robot from bringing an object to it.
    """
    link: str = "arm_grasp_point"
    below: float = 0.08         # m from the grasp point down
    above: float = 0.25         # m and up: a 30 cm bottle, gripped 5 to 6 cm above its bottom
    width: float = 0.09         # m; the gripper opens 85 mm

    def shape(self, up=(1.0, 0.0, 0.0)):
        size = np.array([self.below + self.above, self.width, self.width])
        return leaning(Shape("box", np.eye(3), np.array([(self.above - self.below) / 2, 0.0, 0.0]), size), up)


def rounded(low, high, corner):
    """An upright box from its low to its high corner with rounded vertical edges, as boxes and cylinders."""
    centre, size = (low + high) / 2, high - low
    shapes = [Shape("box", np.eye(3), centre, size - less) for less in ([2 * corner, 0, 0], [0, 2 * corner, 0])]
    for x in (low[0] + corner, high[0] - corner):
        for y in (low[1] + corner, high[1] - corner):
            shapes.append(Shape("cylinder", np.eye(3), np.array([x, y, centre[2]]), np.array([corner, size[2]])))
    return shapes


class RobotModel:
    """Shapes of the whole robot for given arm angles and a given lift position.

    arm=None stands for a robot without arms, as in the first commissioning stages.
    """

    def __init__(self, body, arm, held=None):
        self.body, self.arm, self.held = body, arm, held or HeldObject()
        self.arms = list(body.arms) if arm else []

    def fixed(self):
        return self.body.boxes

    def outline(self):
        """The fixed body as it swings around in a turn: few shapes, with the real corners."""
        shapes, below = [], -1.0
        for top, corner in CORNERS:
            boxes = [(b.centre - b.size / 2, b.centre + b.size / 2) for b in self.body.boxes if b.size[1] > 0.3]
            boxes = [(lo, hi) for lo, hi in boxes if below < hi[2] <= top]
            if boxes:
                shapes += rounded(np.min([lo for lo, _ in boxes], axis=0), np.max([hi for _, hi in boxes], axis=0), corner)
            below = top
        return shapes

    def up_in_the_gripper(self, angles):
        """The direction that is up at the grasp point of an arm in this pose. It is the same for the mirrored arm."""
        return tuple(self.arm.frames(angles)[self.held.link][0].T @ np.array([0.0, 0.0, 1.0]))

    def moving(self, angles, lowered, holding=()):
        """angles: arm name -> {joint: rad}; lowered: m the lift is below its top.

        holding: names of arms, or {name: how the object stands in its gripper, see leaning}.
        """
        if not -0.005 <= lowered <= self.body.lift_travel + 0.005:
            raise ValueError(f"lift position {lowered:.3f} m is outside 0 to {self.body.lift_travel} m")
        down = np.array([0, 0, lowered])
        shapes = [Shape(s.kind, s.rotation, s.centre - down, s.size) for s in self.body.lifted]
        for name in self.arms:
            mount = self.body.arms[name]
            up = (holding[name],) if name in holding and isinstance(holding, dict) else ()
            extra = {self.held.link: self.held.shape(*up)} if name in holding else None
            shapes += self.arm.at(angles[name], mount.foot - down, mount.mirrored, extra)
        return shapes
