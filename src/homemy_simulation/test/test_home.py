"""The virtual home: one description for physics, rays, floor plan and picture."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
import yaml

from homemy_simulation.home import Home, chair, clear_opening

FOLDER = Path(__file__).resolve().parents[1] / "worlds"
WORLDS = sorted(FOLDER.glob("zuhause_*.json"))
GEOMETRY = yaml.safe_load((FOLDER.parents[1] / "homemy_description" / "config" / "geometry.yaml").read_text())


@pytest.fixture(params=WORLDS, ids=lambda p: p.stem)
def home(request):
    return Home.from_file(str(request.param))


def inside(box, x, y, z=None):
    return box[0] < x < box[1] and box[2] < y < box[3] and (z is None or box[4] < z < box[5])


def test_walls_leave_rooms_and_doors_free(home):
    walls = home.parts[0].boxes
    for x0, x1, y0, y1 in list(home.rooms.values()) + [box for _, box, _ in home.doors]:
        assert not any(inside(w, (x0 + x1) / 2, (y0 + y1) / 2) for w in walls)
    for i, a in enumerate(walls):               # no two wall pieces cover the same spot
        for b in walls[i + 1:]:
            overlap = min(a[1], b[1]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[2], b[2])
            assert min(overlap) < 1e-9


def test_rooms_are_closed(home):
    """Every room is surrounded by wall or door, looked at in steps of 5 cm."""

    boxes = [w[:4] for w in home.parts[0].boxes] + [box for _, box, _ in home.doors] + list(home.rooms.values())
    for x0, x1, y0, y1 in home.rooms.values():
        edge = [(x0 + 0.05 * i, y) for i in range(int((x1 - x0) / 0.05)) for y in (y0 - 0.02, y1 + 0.02)]
        edge += [(x, y0 + 0.05 * i) for i in range(int((y1 - y0) / 0.05)) for x in (x0 - 0.02, x1 + 0.02)]
        for x, y in edge:
            assert any(b[0] - 1e-9 <= x <= b[1] + 1e-9 and b[2] - 1e-9 <= y <= b[3] + 1e-9 for b in boxes), (x, y)


def test_furniture_stands_in_rooms(home):
    for part in home.parts:
        if part.kind == "furniture":
            for b in part.boxes:
                assert home.room_of((b[0] + b[1]) / 2, (b[2] + b[3]) / 2), part.name


def test_goals_and_route_have_room_to_turn(home):
    """0.344 m around the axle is what HomeMy needs to turn on the spot; the goals keep 5 cm more."""

    solid = [b for p in home.parts if p.kind != "floor" for b in p.boxes if b[4] < 1.3]
    places = [r["ziel"][:2] for r in home.data["rooms"].values()] + [home.start[:2]] + home.data["mapping_route"]["waypoints"]
    for x, y in places:
        gap = min(math.hypot(max(b[0] - x, 0, x - b[1]), max(b[2] - y, 0, y - b[3])) for b in solid)
        assert gap > 0.394, (x, y, gap)


def test_the_arms_have_room_beside_the_mapping_route(home):
    """The person drives without collision protection and steers to a few centimetres. With 1.5 cm to a door handle one mapping
    drive in twelve touched it (build server, 2026-12-24)."""

    arms = GEOMETRY["hanging_arms"]
    solid = np.array([b for p in home.parts if p.kind != "floor" for b in p.boxes if b[4] < arms["z_top"] and b[5] > arms["z_bottom"]])
    route = np.array([home.start[:2], *home.data["mapping_route"]["waypoints"]])
    for a, b in zip(route, route[1:]):
        way = float(np.hypot(*(b - a)))
        if way < 0.10:
            continue
        ahead = (b - a) / way
        for at in np.arange(0.0, way, 0.02):
            for behind in (arms["x_min"], arms["x_max"]):
                for side in (-1, 1):
                    x, y = a + (at + behind) * ahead + side * arms["y_outer"] * np.array([-ahead[1], ahead[0]])
                    gap = np.hypot(np.maximum(np.maximum(solid[:, 0] - x, x - solid[:, 1]), 0.0),
                                   np.maximum(np.maximum(solid[:, 2] - y, y - solid[:, 3]), 0.0)).min()
                    assert gap > 0.05, (a, b, x, y, gap)


def test_floor_plan_is_the_cut_at_the_scan_plane(home):
    low = home.floor_plan(0.1638)["furniture"]
    assert len(low) < len(home.floor_plan(0.45)["furniture"]) + len(low)
    assert all(b in home.slice(0.1638) for b in low)


def test_an_opening_may_reach_the_ceiling():
    """Rooms that run into each other. A lintel without height stopped the 3D world in a third of the homes from others (2026-12-29)."""

    import mujoco

    from homemy_simulation import mujoco_world

    data = json.loads((FOLDER / "zuhause_1.json").read_text(encoding="utf-8"))
    data["doors"][0]["height"] = data["walls"]["height"]
    home = Home(data)
    assert len(home.parts[1].boxes) == len(data["doors"]) - 1
    masses = yaml.safe_load((FOLDER.parent / "config" / "mass_model.yaml").read_text())
    xml = mujoco_world.build_xml(home, GEOMETRY, masses, GEOMETRY["drive_wheels"]["radius"], GEOMETRY["drive_wheels"]["separation"])
    assert mujoco.MjModel.from_xml_string(xml).ngeom > 0


def test_an_open_leaf_narrows_the_opening():
    frame, leaf = (4.75, 4.85, 1.0, 1.71), (4.85, 5.585, 1.68, 1.72, 0.0, 2.0)
    assert clear_opening(frame, [leaf]) == (4.75, 4.85, 1.0, 1.68)
    assert clear_opening(frame, []) == frame and clear_opening(frame, [(5.2, 5.6, 1.1, 1.5, 0.0, 1.0)]) == frame
    turned, leaf = (1.0, 1.71, 4.75, 4.85), (0.98, 1.03, 4.0, 4.75, 0.0, 2.0)
    assert clear_opening(turned, [leaf]) == (1.03, 1.71, 4.75, 4.85)


def test_a_shut_wing_leaves_the_other_side_and_a_shut_door_nothing():
    frame, shut, open_ = (7.6, 7.72, 2.15, 3.65), (7.72, 7.76, 2.14, 2.90, 0.0, 2.0), (7.72, 8.47, 3.62, 3.66, 0.0, 2.0)
    assert clear_opening(frame, [shut, open_]) == clear_opening(frame, [open_, shut]) == (7.6, 7.72, 2.90, 3.62)
    assert clear_opening(frame, [(7.72, 7.76, 2.14, 3.66, 0.0, 2.0)]) == (7.6, 7.72, 3.65, 3.65)


@pytest.mark.parametrize("file, narrow", [("zuhause_2.json", {"Küchentür", "Badtür"}), ("zuhause_3.json", {"Badtür", "Schlafzimmertür"})])
def test_two_doors_of_these_homes_are_narrow_and_have_an_open_leaf(file, narrow):
    doors = dict(Home.from_file(str(FOLDER / file)).clear_doors(0.164))
    width = {name: round(max(box[1] - box[0], box[3] - box[2]), 3) for name, box in doors.items()}
    assert {name for name, w in width.items() if w == 0.68} == narrow and min(width.values()) == 0.68


def test_chair_has_legs_and_a_back_on_the_named_side():
    seat, back, *legs = chair(1.0, 2.0, "n")
    assert len(legs) == 4 and seat[5] == 0.46 and back[2] > 2.3
    assert chair(1.0, 2.0, "w")[1][1] < 1.05


def test_wrong_format_is_refused():
    with pytest.raises(ValueError):
        Home({"format": 1})
