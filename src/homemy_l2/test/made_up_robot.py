"""A made-up robot for stage D4, in a process of its own: drive, motion gate, the program for the controller, the person's thumb, and
the synthetic L2 that moves with it.

    made_up_robot.py <port of the L2> [dry] [off] [l2]      on stdin: 1 pad ahead, -1 pad back, 0 let go, ? how is it

dry: the drive only calculates. off: the mapping mode is off. l2: a program of the L2 runs already.
"""

import json
import os
import select
import sys
import threading
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rclpy
from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import Joy
from std_msgs.msg import String
from tf2_ros import TransformBroadcaster

from homemy_l2.drive import ODOMETRY
from homemy_l2.scene import Boxes, Pose
from homemy_l2.server import serve
from homemy_l2.sim import SimulatedL2
from homemy_l2.zones import FRONT

CARTON = FRONT + 0.47           # x of its front, m; the robot starts at 0
DELAY, BRAKE = 0.08, 0.8        # s, m/s^2


class Seen:
    """The carton and a wall behind it, from where the robot is now."""
    x, boxes = 0.0, Boxes([((CARTON, -0.2, 0.0), (CARTON + 0.3, 0.2, 0.5)), ((3.0, -3.0, 0.0), (3.1, 3.0, 2.5))])

    def cast(self, origins, directions):
        return self.boxes.cast(origins + [self.x, 0.0, 0.0], directions)


def main(port, *how):
    rclpy.init()
    seen, stop = Seen(), threading.Event()
    threading.Thread(target=serve, args=(SimulatedL2(seen, Pose.mounted(), noise=0.005), ("127.0.0.1", port), ("127.0.0.1", port + 1)),
                     kwargs={"stop": stop.is_set}, daemon=True).start()
    robot, controller = rclpy.create_node("drivebase"), rclpy.create_node("teleop_twist_joy_node")
    nodes = [robot, controller] + [rclpy.create_node("stop_latch")] * ("l2" in how)
    for name, value in (("axis_linear.x", 7), ("axis_angular.yaw", 6), ("scale_linear.x", 0.12), ("scale_angular.yaw", 0.4), ("require_enable_button", False)):
        controller.declare_parameter(name, value)
    executor = SingleThreadedExecutor()
    for node in nodes:
        executor.add_node(node)
    pub, latched = robot.create_publisher, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    odom, state, gate, joy = pub(Odometry, "/odom", 10), pub(String, "/homemy/drivebase/state_json", 10), pub(String, "/homemy/motion_gate/status_json", latched), pub(Joy, "/joy", 10)
    teleop, tf = controller.create_publisher(Twist, "/homemy/cmd_vel/teleop", 10), TransformBroadcaster(robot)
    commands, pad, v, began, tick = deque([(0.0, 0.0)]), 0.0, 0.0, time.monotonic(), 0
    robot.create_subscription(Twist, "/homemy/cmd_vel/teleop", lambda m: commands.append((time.monotonic() - began, m.linear.x)), 10)
    while rclpy.ok():
        now, tick = tick * 0.01, tick + 1
        while time.monotonic() - began < now:
            executor.spin_once(timeout_sec=0.001)
        if select.select([0], [], [], 0)[0]:
            if not (said := os.read(0, 1000).decode()):
                break                                   # the test is over
            for word in said.split():
                if word == "?":
                    print(json.dumps({"x": seen.x, "v": v, "quiet": controller.get_parameter("require_enable_button").value}), flush=True)
                else:
                    pad = float(word)
        while len(commands) > 1 and commands[1][0] <= now - DELAY:
            commands.popleft()
        wanted = commands[0][1] if now - commands[-1][0] < 0.25 else 0.0    # the gate lets nothing older pass
        v += max(-BRAKE * 0.01, min(BRAKE * 0.01, wanted - v))
        seen.x += v * 0.01
        if tick % 5 == 0:
            joy.publish(Joy(axes=[0.0] * 7 + [pad], buttons=[0] * 13))
            if not controller.get_parameter("require_enable_button").value:
                m = Twist()
                m.linear.x = 0.12 * pad
                teleop.publish(m)
            state.publish(String(data=json.dumps({"dry_run": "dry" in how})))
            if tick % 50 == 0:
                gate.publish(String(data=json.dumps({"mode": "off" if "off" in how else "mapping"})))
        if tick % round(ODOMETRY / 0.01) == 0:
            stamp = robot.get_clock().now().to_msg()
            m, t = Odometry(), TransformStamped(child_frame_id="base_footprint")
            m.header.stamp = t.header.stamp = stamp
            m.header.frame_id = t.header.frame_id = "odom"
            m.pose.pose.position.x = t.transform.translation.x = seen.x
            m.pose.pose.orientation.w = t.transform.rotation.w = 1.0
            m.twist.twist.linear.x = v
            odom.publish(m)
            tf.sendTransform(t)
    stop.set()


if __name__ == "__main__":
    main(int(sys.argv[1]), *sys.argv[2:])
