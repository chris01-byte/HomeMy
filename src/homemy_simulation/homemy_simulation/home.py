"""A virtual home in three dimensions, read from worlds/*.json of format 2. Simulation only.

One description for everything: the physics (mujoco_world.py), the rays of both LiDARs, the flat floor
plan that judges a finished map (world.FloorPlanWorld), and the picture in the app. All homes are
invented; no real home belongs into this repository.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Tuple

from homemy_simulation.people import Person
from homemy_simulation.world import subtract_box

Box3 = Tuple[float, float, float, float, float, float]  # x0, x1, y0, y1, z0, z1

CHAIR = 0.42        # m, seat width and depth
LEG = 0.03


@dataclass(frozen=True)
class Part:
    name: str
    kind: str           # wall, lintel, furniture, floor
    colour: str
    boxes: Tuple[Box3, ...]
    soft: bool = False  # a carpet: gives way under wheels and casters


def chair(x: float, y: float, back: str) -> List[Box3]:
    """Seat, back rest and four legs; (x, y) is the corner with the smallest x and y, back: n, s, e or w."""

    x1, y1 = x + CHAIR, y + CHAIR
    rest = {"n": (x, x1, y1 - LEG, y1), "s": (x, x1, y, y + LEG), "e": (x1 - LEG, x1, y, y1), "w": (x, x + LEG, y, y1)}
    legs = [(a, a + LEG, b, b + LEG, 0.0, 0.43) for a in (x, x1 - LEG) for b in (y, y1 - LEG)]
    return [(x, x1, y, y1, 0.43, 0.46), (*rest[back], 0.46, 0.90), *legs]


def clear_opening(door, boxes) -> Tuple[float, float, float, float]:
    """The opening (x0, x1, y0, y1) without what stands in it: an open door leaf takes a few centimetres. Beside a wing that is shut the wider
    side is left, behind a shut door nothing."""

    x0, x1, y0, y1 = door
    along_y = x1 - x0 < y1 - y0                         # the wall runs along y
    for b in boxes:
        if b[0] > x1 + 0.1 or b[1] < x0 - 0.1 or b[2] > y1 + 0.1 or b[3] < y0 - 0.1:
            continue
        if along_y and b[3] > y0 and b[2] < y1:
            y0, y1 = (y0, b[2]) if b[2] - y0 > max(0.0, y1 - b[3]) else (min(b[3], y1), y1)
        elif not along_y and b[1] > x0 and b[0] < x1:
            x0, x1 = (x0, b[0]) if b[0] - x0 > max(0.0, x1 - b[1]) else (min(b[1], x1), x1)
    return x0, x1, y0, y1


class Home:
    def __init__(self, data: dict) -> None:
        if data.get("format") != 2:
            raise ValueError("a home needs format 2")
        self.data = data
        self.name = str(data["name"])
        self.start = tuple(float(v) for v in data["start"])
        self.rooms: Dict[str, Tuple[float, ...]] = {
            name: tuple(float(v) for v in room["box"]) for name, room in data["rooms"].items()}
        self.doors = [(str(d["name"]), tuple(float(v) for v in d["box"]), float(d["height"])) for d in data["doors"]]
        self.wall_height = float(data["walls"]["height"])
        self.wall_thickness = float(data["walls"]["thickness"])
        self.parts = self._walls() + self._furniture()
        self.people = [Person(str(p["name"]), *(float(v) for v in p["at"])) for p in data.get("people", ())]

    @staticmethod
    def from_file(path: str) -> "Home":
        with open(path, encoding="utf-8") as source:
            return Home(json.load(source))

    def _walls(self) -> List[Part]:
        t, height = self.wall_thickness, self.wall_height
        strips = []
        for x0, x1, y0, y1 in self.rooms.values():
            strips += [(x0 - t, x0, y0 - t, y1 + t), (x1, x1 + t, y0 - t, y1 + t),
                       (x0, x1, y0 - t, y0), (x0, x1, y1, y1 + t)]
        openings = list(self.rooms.values()) + [box for _, box, _ in self.doors]
        for opening in openings:
            strips = [piece for wall in strips for piece in subtract_box(wall, opening)]
        done: List[tuple] = []
        for strip in strips:                    # neighbouring rooms share a wall: keep each piece once
            pieces = [strip]
            for other in done:
                pieces = [p for piece in pieces for p in subtract_box(piece, other)]
            done += pieces
        walls = [Part("Wand", "wall", "#efe9df", tuple((*p, 0.0, height) for p in done))]
        lintels = tuple((*box, top, height) for _, box, top in self.doors if top < height)      # an opening may reach the ceiling
        return walls + [Part("Türsturz", "lintel", "#efe9df", lintels)]

    def _furniture(self) -> List[Part]:
        found = [Part(p["name"], "floor", p["farbe"], ((*p["box"], 0.0, float(p["height"])),), bool(p.get("weich")))
                 for p in self.data.get("floor_patches", ())]
        for body in self.data["bodies"]:
            boxes = chair(*body["stuhl"]) if "stuhl" in body else [tuple(b) for b in body["boxes"]]
            for box in boxes:
                if not (box[0] < box[1] and box[2] < box[3] and 0.0 <= box[4] < box[5]):
                    raise ValueError(f"{body['name']}: empty box {box}")
            found.append(Part(body["name"], "furniture", body["farbe"], tuple(tuple(map(float, b)) for b in boxes)))
        return found

    def slice(self, height: float) -> List[Tuple[float, float, float, float]]:
        """Outlines (x0, x1, y0, y1) of everything at this height, as a level LiDAR sees it."""

        return [b[:4] for p in self.parts for b in p.boxes if b[4] <= height <= b[5]]

    def clear_doors(self, height: float) -> list:
        """(name, box) of every door at this height, without what an open leaf takes away from the opening."""

        boxes = [b for p in self.parts if p.kind == "furniture" for b in p.boxes if b[4] <= height <= b[5]]
        return [(name, clear_opening(box, boxes)) for name, box, _ in self.doors]

    def floor_plan(self, height: float) -> dict:
        """The home as a flat world for world.FloorPlanWorld: walls from the rooms, the rest cut at this height."""

        return {"rooms": self.rooms, "doors": [box for _, box, _ in self.doors],
                "furniture": [b[:4] for p in self.parts if p.kind == "furniture" for b in p.boxes if b[4] <= height <= b[5]]}

    def room_of(self, x: float, y: float):
        for name, (x0, x1, y0, y1) in self.rooms.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return name
        return None
