"""The charging station as the small LiDAR sees it, and where it meets the robot. Pure Python; no ROS.

Numbers: contracts/hardware/charging-station.md. A pose is (x, y, turn) in metres and radians. The frame of the station has its origin on
the floor below the middle of the contacts, in the contact plane of a docked robot, x out into the room.
"""

import math

import numpy as np

AXLE = 0.0906                   # m, the drive axle ahead of the middle of the robot (base_footprint); around it the robot turns
BACK = -0.200                   # m, the contact plane of the robot: its back
TAIL = AXLE - BACK              # m, the contacts behind the axle
SCANNER = 0.160                 # m, the small LiDAR ahead of the middle. Straight back it sees between base and bell, 20 degrees to each side
# What the scan plane, 16 cm above the floor, cuts of the station: a cheek, the two slanted faces of the notch, a cheek
CORNERS = np.array([(-0.012, -0.200), (-0.012, -0.100), (-0.100, 0.0), (-0.012, 0.100), (-0.012, 0.200)])
A, B = CORNERS[:-1], CORNERS[1:]
LENGTHS = np.linalg.norm(B - A, axis=1)
ALONG = (B - A) / LENGTHS[:, None]
NORMALS = np.stack([-ALONG[:, 1], ALONG[:, 0]], axis=1)
DOCKED = (-BACK, 0.0, 0.0)      # the robot in the frame of the station when it touches the contacts: it looks into the room


def turn(angle):
    """The same angle between -pi and pi."""
    return math.remainder(angle, 2 * math.pi)


def then(first, second):
    """The pose that comes of `second`, given in the frame `first`."""
    c, s = math.cos(first[2]), math.sin(first[2])
    return first[0] + c * second[0] - s * second[1], first[1] + s * second[0] + c * second[1], turn(first[2] + second[2])


def back(pose):
    """The frame around `pose` seen from `pose`."""
    c, s = math.cos(pose[2]), math.sin(pose[2])
    return -c * pose[0] - s * pose[1], s * pose[0] - c * pose[1], turn(-pose[2])


def seen_from(pose, other):
    """`other` in the frame of `pose`, both given in the same frame."""
    return then(back(pose), other)


def ahead(pose, distance):
    return then(pose, (distance, 0.0, 0.0))
