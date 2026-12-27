"""The real drive driver against simulated ESS23-RS motors, on its own.

Commissioning step H5 in simulation (contracts/hardware/drivebase-commissioning.md):
the delivered configuration moves nothing; unlocked against the simulated
motors the driver drives, stops when commands stop, refuses invalid
commands, and survives a cut bus and a jump of the encoder counters.

It can command speeds, as delivered, or short steps to a position. Both are
tested: with speeds nothing stops the wheels when nobody can reach the motors
any more, with steps they stop by themselves.

Everything is simulated: no hardware.
"""

from __future__ import annotations

import json
import math
import os
import random
import signal
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.executors import SingleThreadedExecutor
from std_msgs.msg import String

from e2e_support import crash, launched_plain, set_parameter


class Bench:
    def __init__(self, stack) -> None:
        self.stack = stack
        self.node = stack["node"]
        self.executor = SingleThreadedExecutor(context=stack["context"])
        self.executor.add_node(self.node)
        self.drive_state = None
        self.sim = None
        self.truth = []  # (time, x, y, yaw)
        self.commanded = None  # time of the last command
        self.braked = -math.inf  # last time that the driver said it had to stop, because no command or no answer of a motor had come
        self.odom = None
        self.node.create_subscription(String, "/homemy/drivebase/state_json", self._on_drive_state, 10)
        self.node.create_subscription(String, "/homemy/sim/status_json", self._setter("sim"), 10)
        self.node.create_subscription(PoseStamped, "/homemy/sim/ground_truth", self._on_truth, 10)
        self.node.create_subscription(Odometry, "/odom", self._on_odom, 10)
        self.commands = self.node.create_publisher(Twist, "/cmd_vel", 1)

    def _setter(self, name):
        def callback(message):
            setattr(self, name, json.loads(message.data))
        return callback

    def _on_drive_state(self, message):
        state = self.drive_state = json.loads(message.data)
        if state["timed_out"] or state["encoder_stale"] or not state["encoder_feedback_ok"] or not state["rs485_ready"]:
            self.braked = self.node.get_clock().now().nanoseconds * 1e-9

    def _on_truth(self, message):
        q = message.pose.orientation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        # The time of the pose, not of its arrival: a machine that stands still for a moment delivers in bursts.
        at = message.header.stamp.sec + message.header.stamp.nanosec * 1e-9
        self.truth.append((at, message.pose.position.x, message.pose.position.y, yaw))
        del self.truth[:-3000]

    def _on_odom(self, message):
        self.odom = (message.pose.pose.position.x, message.pose.pose.position.y, message.twist.twist.linear.x)

    def spin(self, seconds, command=None):
        """Spin; with a command, publish it at 20 Hz like the motion gate."""

        end = time.monotonic() + seconds
        next_publish = 0.0
        while time.monotonic() < end:
            if command is not None and time.monotonic() >= next_publish:
                twist = Twist()
                twist.linear.x, twist.angular.z = command
                self.commands.publish(twist)
                self.commanded = self.node.get_clock().now().nanoseconds * 1e-9
                next_publish = time.monotonic() + 0.05
            self.executor.spin_once(timeout_sec=0.01)

    def steadily(self, seconds, command, patience=60.0):
        """Command for so long without a gap, and wait until the ground truth up to the last command has arrived.

        A busy machine stands still for a moment now and then. Then no command arrives, or no answer of a motor, and the driver
        brakes, as it must, and says so: the time begins anew. One that brakes again and again never gets through.
        """

        began, last, give_up = None, None, time.monotonic() + patience
        while began is None or self.braked >= began:                        # a stop at the very end shows only afterwards
            began = None
            while began is None or last - began < seconds:
                assert time.monotonic() < give_up, f"no {seconds:.1f} s without a stop; drive state: {self.drive_state}"
                self.spin(0.05, command)
                if began is None or self.commanded - last > 0.15 or self.braked >= began:       # the driver waits 0.25 s
                    began = self.commanded
                last = self.commanded
            self.spin_until(lambda: self.truth and self.truth[-1][0] >= last, 5, "ground truth up to the last command")

    def meanwhile(self, command, work):
        """Go on commanding while ``work`` runs. A parameter takes longer to set than the 0.25 s that the driver waits for a command."""

        with ThreadPoolExecutor(1) as pool:
            done = pool.submit(work)
            while not done.done():
                self.spin(0.05, command)
            done.result()

    def spin_until(self, predicate, timeout, what, command=None):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            self.spin(0.1, command)
            if predicate():
                return
        raise AssertionError(f"not reached in {timeout:.0f} s: {what}; drive state: {self.drive_state}")

    def moved(self, seconds, until=None):
        """Distance and yaw change over the last ``seconds``, or over those before ``until``."""

        until = self.truth[-1][0] if until is None else until
        points = [p for p in self.truth if until - seconds <= p[0] <= until]
        assert len(points) >= 2, "no ground truth"
        distance = math.hypot(points[-1][1] - points[0][1], points[-1][2] - points[0][2])
        yaw = math.atan2(math.sin(points[-1][3] - points[0][3]), math.cos(points[-1][3] - points[0][3]))
        return distance, yaw

    def close(self):
        self.executor.remove_node(self.node)
        self.executor.shutdown()


def launch_arguments(unlocked: bool, mode: str = "steps"):
    return [f"unlocked:={'true' if unlocked else 'false'}", f"sim_id:=test_{random.randint(0, 10**9)}", f"motion_mode:={mode}"]


both_ways_to_drive = pytest.mark.parametrize("mode", ["speed", "steps"])


@both_ways_to_drive
def test_delivered_configuration_sends_nothing_to_the_motors(mode):
    with launched_plain("drivebase_sim.launch.py", launch_arguments(False, mode)) as stack:
        bench = Bench(stack)
        try:
            bench.spin_until(lambda: bench.drive_state is not None and bench.sim is not None, 30, "driver and test stand up")
            assert bench.drive_state["dry_run"] is True
            assert bench.drive_state["allow_rs485"] is False
            assert bench.drive_state["ready"] is True       # it only calculates, and nothing keeps it from that
            bench.spin(3.0, command=(0.2, 0.3))
            bench.spin(1.0)
            assert bench.sim["travel_m"] == 0.0
            assert bench.sim["bus_requests"] == 0  # not a single byte on the bus
            assert bench.drive_state["rs485_ready"] is False
        finally:
            bench.close()


@both_ways_to_drive
def test_unlocked_driver_drives_stops_and_survives_faults(mode):
    with launched_plain("drivebase_sim.launch.py", launch_arguments(True, mode)) as stack:
        bench = Bench(stack)
        try:
            bench.spin_until(
                lambda: bench.drive_state is not None and bench.drive_state["rs485_ready"]
                and bench.drive_state["encoder_feedback_ok"], 40, "driver connected to the simulated motors")

            # The motors were just switched on, so the driver waits for a zero command first. The motion gate sends it until it opens.
            bench.spin(0.3, command=(0.0, 0.0))
            # Straight ahead: the commanded speed arrives at the wheels.
            bench.steadily(3.0, command=(0.20, 0.0))
            distance, yaw = bench.moved(1.0, until=bench.commanded)
            assert 0.17 <= distance <= 0.22, distance
            assert abs(yaw) < 0.03
            assert bench.odom[2] == pytest.approx(0.20, abs=0.02)

            # No more commands: the driver's watchdog stops the motors.
            bench.spin(1.0)
            bench.spin(1.0)
            assert bench.moved(1.0)[0] < 0.005

            # Turning left on the spot: signs and geometry.
            bench.steadily(3.0, command=(0.0, 0.5))
            distance, yaw = bench.moved(1.0, until=bench.commanded)
            assert 0.40 <= yaw <= 0.55, yaw  # counter-clockwise, positive
            assert distance < 0.02
            bench.spin(1.5)

            # A command that is not a number is refused and stops the robot.
            bench.spin(1.0, command=(0.15, 0.0))
            bench.spin(1.5, command=(math.nan, 0.0))
            assert bench.moved(0.5)[0] < 0.005
            assert bench.drive_state["invalid_cmd_count"] >= 1

            # The bus is cut while driving. The driver notices and reports it.
            # It cannot reach the motors any more: told a speed they keep
            # turning, which is the known gap that the hardware emergency stop
            # covers. On the way to a position they stop there.
            connected = lambda: bench.drive_state["rs485_ready"] and bench.drive_state["encoder_feedback_ok"]        # noqa: E731
            for _ in range(4):
                bench.steadily(1.5, command=(0.15, 0.0))
                bench.meanwhile((0.15, 0.0), lambda: set_parameter(stack, "homemy_sim_base", "bus_silent", True))
                cut = bench.truth[-1]
                bench.spin_until(lambda: not connected(), 5, "driver notices the cut bus", command=(0.15, 0.0))
                bench.spin(1.0)
                rolls, whole = bench.moved(0.5)[0], math.dist(cut[1:3], bench.truth[-1][1:3])
                assert bench.drive_state["cannot_stop"] in ((None,) if mode == "steps" else (None, "both"))
                # The bus returns: the driver reconnects, and its first act is a stop.
                set_parameter(stack, "homemy_sim_base", "bus_silent", False)
                bench.spin_until(connected, 15, "driver reconnects")
                if mode == "steps" or rolls > 0.03:
                    break                               # else the driver had stopped it in the very moment of the cut: once more
            print(f"RESULT cut bus, {mode}: {100 * rolls:.1f} cm in the last 0.5 s, {100 * whole:.1f} cm in all")
            if mode == "steps":
                assert rolls < 0.002 and whole < 0.10   # 0.15 m/s: 5 cm to the last target, and the time until the parameter was set
            else:
                assert rolls > 0.03                     # nothing can stop it by software
            bench.spin(1.5)
            assert bench.moved(1.0)[0] < 0.005

            # The encoder counters jump, as after a reset of a motor controller.
            # The odometry must not jump with them.
            before = bench.odom[:2]
            set_parameter(stack, "homemy_sim_base", "encoder_jump_counts", 500000)
            bench.spin(3.0)
            after = bench.odom[:2]
            assert math.hypot(after[0] - before[0], after[1] - before[1]) < 0.02
            assert bench.drive_state["encoder_rejected_updates"] + bench.drive_state["encoder_rebases"] >= 1
            # And driving works again afterwards.
            bench.spin_until(lambda: bench.drive_state["encoder_feedback_ok"], 10, "encoder feedback healthy again")
            bench.steadily(3.0, command=(0.20, 0.0))
            assert bench.moved(1.0, until=bench.commanded)[0] >= 0.15
            assert bench.sim["bus_crc_errors"] == 0
        finally:
            bench.close()


@both_ways_to_drive
def test_when_one_motor_fails_the_other_does_not_turn_the_robot_for_long(mode):
    """A motor in alarm answers as if all were well, one with a broken wire says nothing (homemy_simulation, ess23_sim.py)."""

    with launched_plain("drivebase_sim.launch.py", launch_arguments(True, mode)) as stack:
        bench, ahead = Bench(stack), (0.2, 0.0)

        def fault(side, what):
            set_parameter(stack, "homemy_sim_base", f"{side}_motor_fault", what)

        def turned_since(pose):
            return abs(math.degrees(math.remainder(bench.truth[-1][3] - pose[3], 2.0 * math.pi)))

        try:
            bench.spin_until(lambda: bench.drive_state is not None and bench.drive_state["rs485_ready"] and bench.sim is not None,
                             30, "driver ready", (0.0, 0.0))
            bench.steadily(1.5, ahead)
            assert (bench.drive_state["motor_fault"], bench.drive_state["cannot_stop"]) == (None, None)

            # One switches itself off. Without a watch the other one turned the robot by 137 degrees within 5 s.
            before = bench.truth[-1]
            bench.meanwhile(ahead, lambda: fault("left", "alarm"))
            bench.spin_until(lambda: bench.drive_state["motor_fault"] is not None, 5, "the driver notices it", ahead)
            bench.spin(1.0, ahead)                      # the order goes on, the robot does not
            assert bench.drive_state["motor_fault"] == "left" and bench.moved(0.5)[0] < 0.002 and turned_since(before) < 25.0

            # The next order may try again, and ends the same way.
            since = bench.drive_state["motor_fault_since"]
            bench.spin(0.3, (0.0, 0.0))
            bench.spin_until(lambda: bench.drive_state["motor_fault_since"] > since, 5, "it is noticed again", ahead)

            # Switched off and on, the alarm is gone.
            for power in (False, True):
                set_parameter(stack, "homemy_sim_base", "motor_power", power)
                bench.spin_until(lambda: bench.drive_state["rs485_ready"] is power, 15, f"motor power {power}", (0.0, 0.0))
            bench.steadily(1.5, ahead)
            assert bench.drive_state["motor_fault"] is None and bench.moved(1.0, until=bench.commanded)[0] > 0.15

            # The wire of the other one breaks. It cannot be stopped any more, and the driver says so, until it stands by itself.
            before = bench.truth[-1]
            bench.meanwhile(ahead, lambda: fault("right", "cut"))
            bench.spin_until(lambda: not bench.drive_state["ready"], 5, "the driver notices it", ahead)
            if mode == "speed":
                bench.spin_until(lambda: bench.drive_state["cannot_stop"] == "right", 2, "and that it cannot be stopped", ahead)
            bench.spin(1.0, (0.0, 0.0))
            print(f"RESULT cut wire, {mode}: turned by {turned_since(before):.1f} degrees")
            if mode == "speed":
                assert abs(math.degrees(bench.moved(0.5)[1])) > 5.0         # that is why the power has to go
            else:
                assert bench.drive_state["cannot_stop"] is None and bench.moved(0.5)[0] < 0.002 and turned_since(before) < 25.0
            fault("right", "")
            bench.spin_until(lambda: bench.drive_state["ready"], 15, "the driver reaches it again and stops it", (0.0, 0.0))
            bench.spin(0.5, (0.0, 0.0))
            assert bench.drive_state["cannot_stop"] is None and bench.moved(0.2)[0] < 0.002
        finally:
            bench.close()


@both_ways_to_drive
def test_after_a_very_short_stop_both_wheels_turn_as_told(mode):
    """Driving back, 50 ms of zero, then turning in small steps, as Nav2 commands it behind a table. The motors count each ramp from
    the previous speed that they were told, not from their real one: one wheel had a quarter of its speed after 1.2 s, and the driver
    called its motor defective (GitHub, "geschoben", 2026-12-25)."""

    steps = (0.013, 0.015, 0.031, 0.058, 0.058, 0.089, 0.089, 0.106, 0.116, 0.120, 0.159, 0.159, 0.186, 0.190)
    with launched_plain("drivebase_sim.launch.py", launch_arguments(True, mode)) as stack:
        bench = Bench(stack)
        try:
            bench.spin_until(lambda: bench.drive_state is not None and bench.drive_state["ready"] and bench.sim is not None,
                             30, "driver ready", (0.0, 0.0))
            for _ in range(4):
                bench.steadily(1.2, (-0.049, -0.107))
                for w in (0.0, *steps):
                    bench.spin(0.05, (0.0, w))
                bench.steadily(0.6, (0.0, 0.194))
                path = [p for p in bench.truth if bench.commanded - 0.3 <= p[0] <= bench.commanded]
                rate = math.remainder(path[-1][3] - path[0][3], 2.0 * math.pi) / (path[-1][0] - path[0][0])
                assert bench.drive_state["motor_fault"] is None
                assert rate > 0.95 * 0.194 * 0.99 / 1.02, rate              # the robot is built a little otherwise than the driver thinks
        finally:
            bench.close()


@both_ways_to_drive
def test_after_a_short_cut_of_the_bus_the_robot_soon_stops_and_knows_how_far_it_came(mode):
    """Told a speed the motors go on until somebody tells them to stop. The next try came only after 2 s: 27 cm further. And the
    counters began anew with every connection, so that the wheels told 2 cm of them (2026-12-25)."""

    with launched_plain("drivebase_sim.launch.py", launch_arguments(True, mode)) as stack:
        bench = Bench(stack)
        try:
            bench.spin_until(lambda: bench.drive_state is not None and bench.drive_state["encoder_feedback_ok"] and bench.odom is not None, 30,
                             "the driver reads the counters")
            bench.spin(0.3, (0.0, 0.0))                 # after switching on, the driver waits for a zero command
            bench.steadily(1.5, (0.10, 0.0))
            began, before = bench.truth[-1], bench.odom
            bench.meanwhile((0.10, 0.0), lambda: set_parameter(stack, "homemy_sim_base", "bus_silent", True))
            bench.spin(1.0, (0.10, 0.0))
            back = bench.truth[-1]
            set_parameter(stack, "homemy_sim_base", "bus_silent", False)
            bench.spin_until(lambda: bench.drive_state["rs485_ready"] and bench.drive_state["encoder_feedback_ok"], 15, "driver reconnects")
            bench.spin(1.0)
            after, whole = math.dist(back[1:3], bench.truth[-1][1:3]), math.dist(began[1:3], bench.truth[-1][1:3])
            told = math.dist(before[:2], bench.odom[:2])
            print(f"RESULT cut bus, {mode}: {100 * whole:.1f} cm, {100 * after:.1f} of them after the bus was back; the wheels told {100 * told:.1f} cm")
            assert (whole > 0.08 and after < 0.12) if mode == "speed" else (whole < 0.08 and after < 0.002)
            assert abs(told - whole) < 0.02, (told, whole)
        finally:
            bench.close()


@pytest.mark.parametrize("mode, how, at_most_m", [("speed", signal.SIGKILL, 0.05), ("speed", signal.SIGSTOP, 0.15), ("steps", signal.SIGKILL, 0.05),
                                                  ("steps", signal.SIGSTOP, 0.07)])
def test_a_driver_that_crashes_or_hangs_leaves_no_robot_rolling_and_the_next_one_knows_the_way(mode, how, at_most_m):
    """Without a driver the motors keep their last speed: the robot drove 1.6 m on into a cabinet, and the odometry of a driver started
    by hand began at zero again (whole software, simulation, 2026-12-26). Its guard stops them, at once after a crash and after 0.7 s
    without a sign of life."""

    with launched_plain("drivebase_sim.launch.py", launch_arguments(True, mode)) as stack:
        bench = Bench(stack)
        try:
            bench.spin_until(lambda: bench.drive_state is not None and bench.drive_state["encoder_feedback_ok"] and bench.odom is not None, 30,
                             "the driver reads the counters")
            bench.spin(0.3, (0.0, 0.0))
            bench.steadily(1.5, (0.10, 0.0))
            began, before = bench.truth[-1], bench.odom
            crash(stack, "drivebase", how)
            bench.spin(0.3)                                                 # what the old one had already said still arrives
            bench.drive_state = None
            bench.spin_until(lambda: bench.drive_state is not None and bench.drive_state["encoder_feedback_ok"], 20, "a new driver")
            bench.spin(0.5)
            stood = bench.truth[-1]
            bench.spin(0.5)
            whole, told = math.dist(began[1:3], bench.truth[-1][1:3]), math.dist(before[:2], bench.odom[:2])
            print(f"RESULT driver gone by {how.name}, {mode}: {100 * whole:.1f} cm; the wheels told {100 * told:.1f} cm")
            assert whole < at_most_m
            assert math.dist(stood[1:3], bench.truth[-1][1:3]) < 0.002      # it stands, although nobody has told it to
            assert abs(told - whole) < 0.02, (told, whole)
            assert bench.drive_state["turning"] is None and bench.drive_state["cannot_stop"] is None
            bench.steadily(1.0, (0.10, 0.0))                                # and goes on when it is told to
            assert bench.moved(0.8)[0] > 0.06
            print(f"RESULT longest time without a sign of life: {1000 * bench.drive_state['longest_gap_s']:.0f} ms")
            assert 0.0 < bench.drive_state["longest_gap_s"] < 0.4
        finally:
            bench.close()


@both_ways_to_drive
def test_when_the_whole_computer_stands_still_only_steps_stop_the_wheels(mode):
    """The driver and its guard both hang for 3 s, as if the computer had died. Nobody sends a stop."""

    with launched_plain("drivebase_sim.launch.py", launch_arguments(True, mode)) as stack:
        bench = Bench(stack)
        try:
            bench.spin_until(lambda: bench.drive_state is not None and bench.drive_state["ready"], 30, "driver ready")
            bench.spin(0.3, (0.0, 0.0))
            bench.steadily(1.5, (0.12, 0.0))
            driver = bench.drive_state["pid"]
            guard = next(int(p.name) for p in Path("/proc").iterdir() if p.name.isdigit() and
                         f"motor_guard.py\0{driver}\0" in _command_line(p))
            began = bench.truth[-1]
            try:
                for program in (guard, driver):
                    os.kill(program, signal.SIGSTOP)
                bench.spin(3.0)
                whole, rolls = math.dist(began[1:3], bench.truth[-1][1:3]), bench.moved(1.0)[0]
            finally:
                for program in (guard, driver):
                    os.kill(program, signal.SIGCONT)
            print(f"RESULT computer dead for 3 s, {mode}: {100 * whole:.1f} cm")
            assert (whole > 0.30 and rolls > 0.10) if mode == "speed" else (whole < 0.06 and rolls < 0.002)
        finally:
            bench.close()


def _command_line(program: Path) -> str:
    try:
        return (program / "cmdline").read_bytes().decode(errors="replace")
    except OSError:                                                         # it has just ended
        return ""


def test_after_a_loss_of_motor_power_the_robot_waits_for_a_zero_command_but_not_after_a_cut_bus():
    """The emergency stop of the prototype only cuts the power of the motors (docs/decisions/2026-12-24-after-an-emergency-stop.md)."""

    held = (0.15, 0.0)          # the direction pad stays pressed all the time
    with launched_plain("drivebase_sim.launch.py", launch_arguments(True)) as stack:
        bench = Bench(stack)
        ready = lambda: bench.drive_state is not None and bench.drive_state["ready"]                 # noqa: E731
        try:
            bench.spin_until(ready, 40, "driver connected to the simulated motors")
            switched_on = bench.drive_state["motors_on_since"]
            assert switched_on is not None      # freshly switched on, with the values of the factory
            bench.spin(0.3, command=(0.0, 0.0))
            bench.steadily(1.5, command=held)
            assert bench.moved(1.0, until=bench.commanded)[0] > 0.10

            # The USB cable is pulled and plugged in again: it goes on by itself.
            set_parameter(stack, "homemy_sim_base", "bus_silent", True)
            bench.spin_until(lambda: not ready(), 5, "driver notices the cut bus", command=held)
            set_parameter(stack, "homemy_sim_base", "bus_silent", False)
            bench.spin_until(ready, 15, "driver reconnects", command=held)
            bench.steadily(1.5, command=held)
            assert bench.moved(1.0, until=bench.commanded)[0] > 0.10
            assert bench.drive_state["motors_on_since"] == switched_on

            # The switch takes the power from the motors and gives it back.
            set_parameter(stack, "homemy_sim_base", "motor_power", False)
            bench.spin_until(lambda: not ready(), 5, "driver notices the motors without power", command=held)
            set_parameter(stack, "homemy_sim_base", "motor_power", True)
            bench.spin_until(ready, 15, "driver reconnects", command=held)
            bench.steadily(2.0, command=held)
            assert bench.moved(2.0, until=bench.commanded)[0] < 0.002, "drove on by itself"
            assert bench.drive_state["motors_on_since"] > switched_on

            # Let go once, press again.
            bench.spin(0.3, command=(0.0, 0.0))
            bench.steadily(1.5, command=held)
            assert bench.moved(1.0, until=bench.commanded)[0] > 0.10
        finally:
            bench.close()
