"""Synthetic L2, scanner and filter of the test robot in a process of their own, as on the real robot.

In one process with the ROS nodes they starved latch and governor on a slow computer: no present clouds, and
red tests that said nothing about the code.
"""

import contextlib
import math
import multiprocessing
import queue
import time

import numpy as np

from homemy_l2.frames import Pose, rpy
from homemy_l2.obstacles import ObstacleFilter
from homemy_l2.robot_model import RobotModel, load_body
from homemy_l2.sim import SimulatedL2
from homemy_l2.stream import Stream
from homemy_l2.zones import AXLE


def place(at, t):
    """(x, y, yaw) of the robot's centre at a time. at: (time, x and m/s, yaw at a time and rad/s)."""
    then, x, speed, yaw, since, rate = at
    yaw += rate * (t - since)
    return x + speed * (t - then) + AXLE * (1 - math.cos(yaw)), -AXLE * math.sin(yaw), yaw


class Robot:
    """What the L2 and the scanner look at: the scene, from where the robot is."""

    def __init__(self):
        self.scene, self.at, self.time = None, (0.0,) * 6, 0.0

    def cast(self, o, d):
        x, y, yaw = place(self.at, self.time)
        turn = rpy(0, 0, yaw)
        return self.scene.cast(o @ turn.T + [x, y, 0], d @ turn.T)


def offer(found, item):
    """Only the newest counts, as in the queue of a ROS node. Nobody waits for a slow reader."""
    while True:
        try:
            return found.put_nowait(item)
        except queue.Full:
            with contextlib.suppress(queue.Empty):
                found.get_nowait()


def sense(pipe, clouds, start):
    """The L2 and its driver."""
    robot, stream, wanted = Robot(), Stream(), True
    sensor = SimulatedL2(robot, Pose.mounted())
    while True:
        while pipe.poll():
            what, value = pipe.recv()
            if what == "scene":
                robot.scene = value
            elif what == "at":
                robot.at, sensor.turning = value, np.array([0, 0, value[-1]])
            elif what == "clouds":
                wanted = value
        if robot.scene is not None:
            robot.time = time.time() - start
            for t, datagram in sensor.advance(robot.time):
                for cloud in stream.feed(datagram, start + t)[0]:
                    if wanted:
                        offer(clouds, (cloud.stamp, cloud.points, place(robot.at, cloud.stamp - start)))
        time.sleep(0.001)


def understand(pipe, clouds, found, start, body):
    """The filter, and the scanner in the base that it also hears."""
    robot, scanner, next_scan, pose = Robot(), None, 0.0, Pose.mounted()
    f = ObstacleFilter(RobotModel(load_body(body), None))
    while True:
        while pipe.poll():
            what, value = pipe.recv()
            if what == "scene":
                robot.scene = value
            elif what == "at":
                robot.at = value
            elif what == "scanner":
                scanner = value
            elif what == "forget":
                f = ObstacleFilter(f.robot)
        now = time.time() - start
        if scanner and now >= next_scan:
            next_scan, robot.time = now + 0.1, now
            f.scan.update(scanner.scan(robot, start + now), place(robot.at, now))
        with contextlib.suppress(queue.Empty):
            stamp, points, where = clouds.get(timeout=0.01)
            r = f.process(pose.to_base(points), {}, 0.0, (), stamp, where)
            offer(found, (stamp, r.obstacles, r.near, r.clearing, r.back))


class Eyes:
    def __init__(self, start, body):
        context = multiprocessing.get_context("spawn")
        self.clouds, self.found = context.Queue(1), context.Queue(2)
        self.pipes, self.ends = zip(context.Pipe(), context.Pipe())
        self.processes = [
            context.Process(target=sense, args=(self.ends[0], self.clouds, start), daemon=True),
            context.Process(target=understand, args=(self.ends[1], self.clouds, self.found, start, body), daemon=True)]
        for process in self.processes:
            process.start()

    def tell(self, what, value=None):
        for pipe in self.pipes:
            pipe.send((what, value))

    def seen(self):
        with contextlib.suppress(queue.Empty):
            while True:
                yield self.found.get_nowait()

    def close(self):
        for process in self.processes:
            process.kill()
