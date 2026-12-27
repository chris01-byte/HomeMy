"""A made-up robot for stage D4, in a process of its own: drive, motion gate, the person's thumb, and the synthetic L2 that moves with it.
The program for the controller is the real one, with the robot's own settings.

    made_up_robot.py <port of the L2> [dry] [off] [l2]      on stdin: 1 pad ahead, -1 pad back, 0 let go, b5 button 5 as well,
                                                            hush: the controller is not heard for 0.6 s, crash: its program
                                                            comes back with its own settings, ? how is it

dry: the drive only calculates. off: the mapping mode is off. l2: a program of the L2 runs already.
"""

import json
import os
import select
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rclpy
from ament_index_python.packages import get_package_prefix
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

CONTROLLER = Path(__file__).resolve().parents[2] / "homemy_manual_drive" / "config" / "manual_drive.yaml"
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
    robot = rclpy.create_node("drivebase")
    executor = SingleThreadedExecutor()
    for node in [robot] + [rclpy.create_node("stop_latch")] * ("l2" in how):
        executor.add_node(node)
    pub, latched = robot.create_publisher, QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    odom, state, gate, joy = pub(Odometry, "/odom", 10), pub(String, "/homemy/drivebase/state_json", 10), pub(String, "/homemy/motion_gate/status_json", latched), pub(Joy, "/joy", 10)
    tf = TransformBroadcaster(robot)

    def start_controller():
        return subprocess.Popen([Path(get_package_prefix("teleop_twist_joy")) / "lib" / "teleop_twist_joy" / "teleop_node", "--ros-args", "-r",
                                 "__node:=teleop_twist_joy_node", "-r", "cmd_vel:=/homemy/cmd_vel/teleop", "--params-file", CONTROLLER], stdout=sys.stderr)
    controller = start_controller()
    commands, pad, v, began, tick = deque([(0.0, 0.0)]), 0.0, 0.0, time.monotonic(), 0
    buttons, heard_from = [0] * 13, 0.0
    fastest = [0.0]

    def told(msg):
        commands.append((time.monotonic() - began, msg.linear.x))
        fastest[0] = max(fastest[0], msg.linear.x)
    robot.create_subscription(Twist, "/homemy/cmd_vel/teleop", told, 50)
    while rclpy.ok():
        now, tick = tick * 0.01, tick + 1
        while time.monotonic() - began < now:
            executor.spin_once(timeout_sec=0.001)
        if select.select([0], [], [], 0)[0]:
            if not (said := os.read(0, 1000).decode()):
                break                                   # the test is over
            for word in said.split():
                if word == "?":
                    print(json.dumps({"x": seen.x, "v": v, "fastest": fastest[0]}), flush=True)
                    fastest[0] = 0.0
                elif word == "crash":
                    controller.kill()
                    controller = start_controller()
                elif word == "hush":
                    heard_from = now + 0.6
                elif word.startswith("b"):
                    buttons = [int(number == int(word[1:])) for number in range(13)]
                else:
                    pad = float(word)
        while len(commands) > 1 and commands[1][0] <= now - DELAY:
            commands.popleft()
        wanted = commands[0][1] if now - commands[-1][0] < 0.25 else 0.0    # the gate lets nothing older pass
        v += max(-BRAKE * 0.01, min(BRAKE * 0.01, wanted - v))
        seen.x += v * 0.01
        if tick % 5 == 0:
            if now >= heard_from:
                joy.publish(Joy(axes=[0.0] * 7 + [pad], buttons=buttons))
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
    controller.kill()


if __name__ == "__main__":
    main(int(sys.argv[1]), *sys.argv[2:])
