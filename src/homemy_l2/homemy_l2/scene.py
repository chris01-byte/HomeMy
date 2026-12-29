"""Simple surroundings for the synthetic L2: boxes and round things on a floor.

Everything is in base_footprint: x forward, y left, z up, origin on the floor, metres.
A scene is any object with cast(origins, directions) -> distances (inf: nothing hit), so the
ray caster of tools/lidar_study fits as well.
"""

import numpy as np

from .frames import Pose  # noqa: F401  the scenes are used together with the pose


class Boxes:
    """Axis-aligned boxes (low corner, high corner), upright cylinders (x, y, radius, bottom, top), and an optional floor at z = 0."""

    def __init__(self, boxes=(), floor=True):
        self.boxes = [(np.array(thing[0], float), np.array(thing[1], float)) for thing in boxes if len(thing) == 2]
        self.round = [thing for thing in boxes if len(thing) == 5]
        self.floor = floor

    def cast(self, origins, directions):
        o, d = np.asarray(origins, float), np.asarray(directions, float)
        with np.errstate(divide="ignore", invalid="ignore"):
            inverse = 1.0 / d
            best = np.full(len(d), np.inf)
            if self.floor:
                t = -o[:, 2] * inverse[:, 2]
                best = np.where((d[:, 2] < 0) & (t > 0), t, best)
            for lo, hi in self.boxes:
                a, b = (lo - o) * inverse, (hi - o) * inverse
                near, far = np.fmin(a, b).max(axis=1), np.fmax(a, b).min(axis=1)
                t = np.where(near > 0, near, far)
                best = np.where((far >= near) & (t > 0) & (t < best), t, best)
            for x, y, radius, bottom, top in self.round:
                beside = o[:, :2] - [x, y]
                a, b = (d[:, :2] ** 2).sum(axis=1), (beside * d[:, :2]).sum(axis=1)
                root = np.sqrt(b * b - a * ((beside ** 2).sum(axis=1) - radius ** 2))           # nan: passes beside it
                low, high = (bottom - o[:, 2]) * inverse[:, 2], (top - o[:, 2]) * inverse[:, 2]
                near, far = np.maximum((-b - root) / a, np.fmin(low, high)), np.minimum((root - b) / a, np.fmax(low, high))
                t = np.where(near > 0, near, far)
                best = np.where((far >= near) & (t > 0) & (t < best), t, best)
        return best


def table(edge_x, height=0.75, thickness=0.03, width=1.2, depth=0.8):
    """Table top whose front edge stands edge_x in front of the robot centre, with four legs."""
    half, under = width / 2, height - thickness
    legs = [((x, y, 0.0), (x + 0.04, y + 0.04, under))
            for x in (edge_x + 0.10, edge_x + depth - 0.14) for y in (0.1 - half, half - 0.14)]
    return [((edge_x, -half, under), (edge_x + depth, half, height))] + legs


def round_table(edge_x, radius=0.5, height=0.75, aside=0.0, thickness=0.03):
    """Round table top whose nearest point stands edge_x in front of the robot centre and so far to its left, on one leg with a foot."""
    x, under = edge_x + radius, height - thickness
    return [(x, aside, radius, under, height), (x, aside, 0.04, 0.03, under), (x, aside, 0.6 * radius, 0.0, 0.03)]


BOARD, LEAF = 0.018, (0.020, 0.002)     # m: thickness of a board, and a closed door stands from here to there in front of the sides


def shelf(edge_x, height=0.75, right=-0.4, left=0.4, gap=0.34, depth=0.30, recessed=0.0, door=0.0, side=-1, shut=(), handles=False):
    """A shelf or cupboard in front of a wall, one of its boards at this height, the others gap above and below it.

    right, left: y of its inner sides. recessed: m from the front of the sides back to the edge of the boards.
    door: width of one that stands open by 90 degrees on that side (-1: right, 1: left).
    shut: (y, y) of closed doors in the same plane, before a part of this opening or beside it. Their handles stand out by another
    3.5 cm, at the side towards the opening.
    """
    front, top = edge_x - recessed, 2.0
    boards = [h for h in (height + n * (gap + BOARD) for n in range(-8, 9)) if 0.11 < h < top - 0.1] + [top]
    boxes = [((edge_x, right, h - BOARD), (edge_x + depth, left, h)) for h in boards]
    boxes += [((front, right - BOARD, 0.0), (edge_x + depth, right, top)), ((front, left, 0.0), (edge_x + depth, left + BOARD, top)),
              ((edge_x + depth, right, 0.0), (edge_x + depth + 0.01, left, top)),
              ((edge_x + depth + 0.02, -2.0, 0.0), (edge_x + depth + 0.12, 2.0, 2.5)), ((edge_x + 0.03, right, 0.0), (edge_x + 0.05, left, 0.10))]
    if door:
        y = (right - BOARD, right) if side < 0 else (left, left + BOARD)
        boxes.append(((front - door, y[0], 0.10), (front, y[1], top)))
    for y0, y1 in shut:
        inside = right < (y0 + y1) / 2 < left
        boxes.append(((front - LEAF[0], y0, 0.10), (front - LEAF[1] if inside else edge_x + depth, y1, top)))
        if handles:
            y = y1 - 0.05 if (y0 + y1) < right + left else y0 + 0.04
            boxes.append(((front - LEAF[0] - 0.035, y, 0.85), (front - LEAF[0] - 0.023, y + 0.012, 1.05)))
    return boxes


def narrow_door(ahead=0.35, width=0.68, handle=True):
    """A door whose leaf stands open by 90 degrees beside the way, to the left, with a handle 5.5 cm in front of it.

    The robot stands in the middle, square to the wall. The last box is the handle on the side of the way.
    """
    half, wall = width / 2, 0.10
    boxes = [((ahead, half, 0), (ahead + wall, 1.5, 2.5)), ((ahead, -1.5, 0), (ahead + wall, -half, 2.5)),
             ((ahead, -half, 2.0), (ahead + wall, half, 2.5)), ((ahead + wall, half, 0.01), (ahead + wall + 0.73, half + 0.04, 1.99))]
    end = ahead + wall + 0.73
    return boxes + ([((end - 0.18, half - 0.055, 1.04), (end - 0.05, half, 1.06))] if handle else [])


def outline_at(boxes, height, step=0.01):
    """(n, 2) points on the sides of all boxes at this height, as a level LiDAR sees them from everywhere."""
    found = []
    for (x0, y0, z0), (x1, y1, z1) in boxes:
        if z0 <= height <= z1:
            x, y = np.arange(x0, x1 + step / 2, step), np.arange(y0, y1 + step / 2, step)
            found += [np.column_stack([x, np.full(len(x), y0)]), np.column_stack([x, np.full(len(x), y1)]),
                      np.column_stack([np.full(len(y), x0), y]), np.column_stack([np.full(len(y), x1), y])]
    return np.vstack(found) if found else np.empty((0, 2))


def room(front=2.5, side=2.0, back=2.0, height=2.5, ceiling=False):
    """Four walls around the robot. Without a ceiling the rays upwards never return, and nobody knows what they have passed."""
    return [((front, -side, 0), (front + 0.1, side, height)),
            ((-back - 0.1, -side, 0), (-back, side, height)),
            ((-back, side, 0), (front, side + 0.1, height)),
            ((-back, -side - 0.1, 0), (front, -side, height))] + [((-back, -side, height), (front, side, height + 0.1))] * ceiling
