"""Rotations and the pose of the L2 on the robot."""

import math

import numpy as np

IMU_IN_L2 = (-0.007698, -0.014655, 0.00667)     # m, same axes; README of unilidar_sdk2


def rpy(roll, pitch, yaw):
    cr, sr, cp, sp, cy, sy = (f(v) for v in (roll, pitch, yaw) for f in (np.cos, np.sin))
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                     [-sp, cp * sr, cp * cr]])


def about(axis, angle):
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k


def quaternion_wxyz(m):
    """Unit quaternion of a rotation matrix, w first and not negative."""
    k = np.array([[m[0, 0] + m[1, 1] + m[2, 2], 0, 0, 0],
                  [m[2, 1] - m[1, 2], m[0, 0] - m[1, 1] - m[2, 2], 0, 0],
                  [m[0, 2] - m[2, 0], m[1, 0] + m[0, 1], m[1, 1] - m[0, 0] - m[2, 2], 0],
                  [m[1, 0] - m[0, 1], m[2, 0] + m[0, 2], m[2, 1] + m[1, 2],
                   m[2, 2] - m[0, 0] - m[1, 1]]]) / 3.0
    q = np.linalg.eigh(k)[1][:, -1]             # eigh reads the lower triangle
    return q if q[0] >= 0 else -q


def rotation_of(w, x, y, z):
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


SCAN_HEIGHT = 0.0445            # m from the mounting face to the optical centre


class Pose:
    """Pose of the L2 frame in base_footprint."""

    def __init__(self, rotation, position):
        self.rotation, self.position = np.asarray(rotation, float), np.asarray(position, float)

    def to_base(self, points):
        return np.asarray(points) @ self.rotation.T + self.position

    def up(self, w, x, y, z):
        """Direction away from the earth in base_footprint, from the attitude of the L2's IMU."""
        return self.rotation @ rotation_of(w, x, y, z)[2]

    @classmethod
    def mounted(cls, scan_point=(0.155, 0.0, 0.95), tilt_deg=20.0, scan_height=SCAN_HEIGHT, yaw_deg=0.0, roll_deg=0.0):
        """L2 in the opening of the tower front, cable outlet downwards.

        scan_point is the optical centre; it sits scan_height above the mounting face. tilt_deg: axis
        below the horizon. The last two correct the mount: yaw_deg turns the L2 to the robot's left,
        roll_deg turns it around its own axis.
        """
        c, s = math.cos(math.radians(tilt_deg)), math.sin(math.radians(tilt_deg))
        axis, away_from_cable = np.array([c, 0, -s]), np.array([s, 0, c])
        rotation = np.column_stack([away_from_cable, np.cross(axis, away_from_cable), axis])
        rotation = rpy(0, 0, math.radians(yaw_deg)) @ rotation @ rpy(0, 0, math.radians(roll_deg))
        return cls(rotation, np.asarray(scan_point, float) - scan_height * rotation[:, 2])
