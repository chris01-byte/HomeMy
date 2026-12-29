#!/usr/bin/env python3
"""The arms of the simulated robot as far as driving is concerned: they stand still and say how. Simulation only.

Says the same as the arm software (contracts/gelenke.md and contracts/zustaende.md in its repository): the joints of each arm, the
lift at the top, and whether a gripper holds something. ``carries`` as in carried.py.

``arm_programs`` names the arms that a program of the arm repository moves, as in arms.py: "left:mug". It says itself how such an
arm stands; here only its gripper speaks, by what that program says (contracts/auftrag.md there).
"""

from __future__ import annotations

import json
from functools import partial

import rclpy
import yaml
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import JointState
from std_msgs.msg import String

from homemy_simulation.carried import ARM_OF, SIDES, angles, parse

LATCHED = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL)


class SimArms(Node):
    def __init__(self, **node_options) -> None:
        super().__init__("homemy_sim_arms", **node_options)
        self.declare_parameter("geometry_file", "")
        self.declare_parameter("carries", "")
        self.declare_parameter("arm_programs", "")
        self.carries = parse(str(self.get_parameter("carries").value))
        programs = parse(str(self.get_parameter("arm_programs").value))
        self.holds = {side: side in self.carries and side not in programs for side in SIDES}
        with open(str(self.get_parameter("geometry_file").value), encoding="utf-8") as handle:
            self.angles = angles(yaml.safe_load(handle), self.carries)
        self.joints = {side: self.create_publisher(JointState, f"arm_{ARM_OF[side]}/joint_states", 10) for side in SIDES if side not in programs}
        for side in programs:
            self.create_subscription(String, f"arm_{ARM_OF[side]}/arm/auftrag", partial(self._on_order, side), LATCHED)
        self.gripper = {side: self.create_publisher(String, f"arm_{ARM_OF[side]}/greifer/status", 10) for side in SIDES}
        self.lift = self.create_publisher(JointState, "lift/joint_states", 10)
        self.create_timer(0.02, self._joints)
        self.create_timer(0.2, self._grippers)
        self.get_logger().warning("SIMULATION: " + (", ".join(f"the {side} hand carries a {thing}" for side, thing in self.carries.items())
                                                    or "both arms hang") + ".")

    def _joints(self) -> None:
        stamp = self.get_clock().now().to_msg()
        for side in self.joints:
            message = JointState(name=[f"arm_j{i}" for i in range(1, 7)], position=self.angles[side], velocity=[0.0] * 6)
            message.header.stamp = stamp
            self.joints[side].publish(message)
        lift = JointState(name=["lift"], position=[0.0])
        lift.header.stamp = stamp
        self.lift.publish(lift)

    def _on_order(self, side: str, message: String) -> None:
        self.holds[side] = json.loads(message.data).get("in_der_hand") is True

    def _grippers(self) -> None:
        for side in SIDES:
            holds = self.holds[side]
            self.gripper[side].publish(String(data=json.dumps(
                {"verbunden": True, "freigegeben": holds, "zustand": "grasped" if holds else "idle", "gegriffen": holds, "haelt": holds or None})))


def main(args=None) -> None:
    rclpy.init(args=args)
    node = SimArms()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
