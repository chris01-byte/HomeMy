"""Simulated ESS23-RS drive motors on a simulated RS485 bus. Simulation only.

The real drive driver (homemy_drivebase) talks Modbus RTU through pymodbus and
a serial port. For the test stand that serial port is a pseudo-terminal: the
driver opens it like the USB adapter, and this module answers on the other
end as two motors would. So the driver's real code path runs unchanged, down
to the bytes on the bus.

Modelled, following the registers the Amadeus driver was proven with:

- FC03 (read holding registers) and FC06 (write single register), CRC-16;
- speed setpoint 0x001D (signed rpm), start impulse and stop on 0x0027,
  ramp registers 0x001E/0x001F/0x0020 (stored; what they do is simulated by
  ``Ess23Motor.advance``, used when the test stand has ``motor_ramps`` on);
- absolute position 0x000A/0x000B (32 bit, word order from 0x0019) and
  actual speed 0x000C, read as one block;
- segment 0x0011, word order 0x0019, encoder resolution 0x0101;
- a loss of the motor power, see ``Ess23Bus.set_power``;
- the failure of one motor, see ``Ess23Bus.set_fault``.

Like a real motor, a simulated one has no watchdog: it keeps its last setpoint
until it is told to stop, and without power it forgets its ramps (both measured
on a real one on a table, 2026-12-26, tools/radmotortest).
"""

from __future__ import annotations

import os
import select
import threading
import time
import tty
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional

REG_POSITION = 0x000A
REG_SPEED = 0x000C
REG_SEGMENT = 0x0011
REG_WORD_ORDER = 0x0019
REG_SETPOINT = 0x001D
REG_ACCEL = 0x001E
REG_DECEL = 0x001F
REG_START_SPEED = 0x0020
REG_COMMAND = 0x0027
REG_RESOLUTION = 0x0101
# How the real motor follows its setpoint, measured on Amadeus (roboter_ws, tools/kartierung/antriebsmodell.py
# and tools/simulation/raumfahrt_sim.py, class Ess23Antrieb).
RAMP_DEFAULT_MS = 100
# What the registers hold after the motors were switched on. Read from the motors of Amadeus (roboter_ws, docs/PROJECT_MEMORY.md,
# 2026-07-28 and 2026-08-13); an 800 written before was gone.
FACTORY = {REG_ACCEL: RAMP_DEFAULT_MS, REG_DECEL: RAMP_DEFAULT_MS, REG_START_SPEED: 30}
MOTOR_LATENCY_S = 0.09          # Amadeus: 0.13 s from command to motion, of which about 0.04 s are the driver
ALARM, CUT = "alarm", "cut"
FAULTS = ("", ALARM, CUT)
BRAKE_SHARE = 0.12              # share of the distance to the real speed that counts when braking (assumed there)
COMMAND_START = 0x0002
COMMAND_STOP = 0x0100

EXCEPTION_ILLEGAL_FUNCTION = 0x01
EXCEPTION_ILLEGAL_ADDRESS = 0x02


def crc16(data: bytes) -> int:
    """Modbus RTU CRC-16 (polynomial 0xA001, initial value 0xFFFF)."""

    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def with_crc(frame: bytes) -> bytes:
    crc = crc16(frame)
    return frame + bytes((crc & 0xFF, crc >> 8))


def signed16(word: int) -> int:
    return word - 0x10000 if word & 0x8000 else word


@dataclass
class Ess23Motor:
    """Registers and state of one simulated motor."""

    motor_id: int
    segment: int = 1000
    resolution: int = 4000
    high_word_first: bool = True
    setpoint_rpm: int = 0
    running: bool = False
    position_counts: int = 0  # signed, wraps as uint32 on the bus
    offset_counts: int = 0    # between the turns of the wheel and what the motor counts
    speed_rpm: float = 0.0
    counts_per_s: float = 0.0       # and since when: see ``counts``
    fed_at: Optional[float] = None
    stored: Dict[int, int] = field(default_factory=lambda: dict(FACTORY))
    writes: int = 0
    latency_s: float = MOTOR_LATENCY_S
    turning_rpm: float = 0.0        # speed the motor really has, see ``advance``
    fault: str = ""                 # one of FAULTS, see ``Ess23Bus.set_fault``
    _goal: float = 0.0
    _rate: float = 0.0
    _time: Optional[float] = None
    _stopping: bool = False
    _pending: deque = field(default_factory=deque)

    def target_rpm(self) -> float:
        return float(self.setpoint_rpm) if self.running and self.fault != ALARM else 0.0

    def advance(self, now: float) -> float:
        """Speed of the motor at ``now`` (time.monotonic), following its ramps.

        The motor spreads every change of its setpoint over the ramp time, counted from the PREVIOUS
        SETPOINT, not from its real speed. With a long ramp and a planner that raises the speed in small
        steps, the last small step therefore decides how slowly the motor gets there: with 2000 ms Amadeus
        crept at 0.011 m/s. Do not smooth this away in the model.

        Only the stop does not follow that rule: it takes one ramp time from the speed that the motor has at that moment. That fits all
        eleven values of the owner at 60 and 150 rpm without load, also those 20 to 65 ms after the motor was told 2 rpm (2026-12-26,
        tools/radmotortest, trial "nachlauf"; worked out by the Amadeus session).
        """

        if self._time is None:
            self._time = now
        if self.fault == ALARM:
            self._pending.clear()
            self._time, self._goal, self._rate, self.turning_rpm, self._stopping = now, 0.0, 0.0, 0.0, False
            return 0.0
        while self._pending and self._pending[0][0] + self.latency_s <= now:
            at, goal, stops = self._pending.popleft()
            self._run(max(self._time, at + self.latency_s))
            if stops:
                if not self._stopping:          # told once more, it goes on as it was
                    self._rate, self._goal, self._stopping = abs(self.turning_rpm) / max(1, self.stored[REG_DECEL]) * 1000.0, 0.0, True
                continue
            self._stopping = self._stopping and goal == 0.0
            if goal == self._goal:
                continue
            step = abs(goal - self._goal)
            if abs(goal) > abs(self._goal):
                ramp = self.stored[REG_ACCEL]
            else:
                ramp = self.stored[REG_DECEL]
                step = max(step, BRAKE_SHARE * abs(goal - self.turning_rpm))
            self._rate, self._goal = step / max(1, ramp) * 1000.0, goal
        self._run(now)
        return self.turning_rpm

    def _run(self, until: float) -> None:
        change = self._rate * max(0.0, until - self._time)
        self._time = max(self._time, until)
        gap = self._goal - self.turning_rpm
        self.turning_rpm = self._goal if abs(gap) <= change else self.turning_rpm + (change if gap > 0 else -change)

    def lose_power(self) -> None:
        """Stand still, count from zero, and forget everything that was written."""

        self.setpoint_rpm, self.running, self.stored = 0, False, dict(FACTORY)
        self.fault = CUT if self.fault == CUT else ""       # switching off and on ends an alarm, it mends no wire
        self._pending.clear()
        self._goal = self._rate = self.turning_rpm = 0.0
        self._stopping = False
        self.offset_counts -= self.position_counts

    def counts(self) -> int:
        """What its counter shows now.

        The way of the wheels is worked out every few hundredths of a second, and on a busy computer later. The counter of a real motor
        waits for nobody: one that stood for a moment and leapt then was taken for a motor in alarm (GitHub, 2026-12-26).
        """

        if self.fed_at is None:
            return self.position_counts
        return self.position_counts + int(round(self.counts_per_s * min(0.5, max(0.0, time.monotonic() - self.fed_at))))

    def read(self, address: int, counts: Optional[int] = None) -> Optional[int]:
        """counts: for a block that is read at once, so that both halves of the position fit together."""

        position = (self.counts() if counts is None else counts) & 0xFFFFFFFF
        high, low = position >> 16, position & 0xFFFF
        if address == REG_POSITION:
            return high if self.high_word_first else low
        if address == REG_POSITION + 1:
            return low if self.high_word_first else high
        if address == REG_SPEED:
            return int(round(self.speed_rpm)) & 0xFFFF
        if address == REG_SEGMENT:
            return self.segment
        if address == REG_WORD_ORDER:
            return 0 if self.high_word_first else 1
        if address == REG_RESOLUTION:
            return self.resolution
        if address == REG_SETPOINT:
            return self.setpoint_rpm & 0xFFFF
        if address in (REG_ACCEL, REG_DECEL, REG_START_SPEED, REG_COMMAND):
            return self.stored.get(address, 0)
        return None

    def write(self, address: int, value: int) -> bool:
        self.writes += 1
        if address == REG_SETPOINT:
            self.setpoint_rpm = signed16(value)
            self._pending.append((time.monotonic(), self.target_rpm(), False))
            return True
        if address == REG_COMMAND:
            self.stored[address] = value
            if value == COMMAND_START:
                self.running = self.fault != ALARM
            elif value == COMMAND_STOP:
                self.running = False
            self._pending.append((time.monotonic(), self.target_rpm(), value == COMMAND_STOP))
            return True
        if address in (REG_ACCEL, REG_DECEL, REG_START_SPEED):
            self.stored[address] = value
            return True
        return False


class Ess23Bus:
    """Answers Modbus RTU requests for a set of motors. No I/O in this class."""

    def __init__(self, motors: List[Ess23Motor]) -> None:
        self.motors = {motor.motor_id: motor for motor in motors}
        self.lock = threading.Lock()
        self._buffer = b""
        self.requests = 0
        self.crc_errors = 0
        self.silent = False  # fault injection: the bus is cut, nothing answers
        self.power = True

    def set_power(self, on: bool) -> None:
        """The emergency stop of the prototype, a switch that cuts the power of the motors and tells nobody.

        Without power they do not answer. The wheels stand still here; the real ones can then be pushed.
        """

        with self.lock:
            if on != self.power:
                self.power = on
                for motor in self.motors.values():
                    motor.lose_power()

    def set_fault(self, motor_id: int, fault: str) -> None:
        """One motor fails, the other goes on.

        alarm: It has switched itself off, for example because of too much current. It still answers and takes every
               command, but it stands still, and the gear holds the wheel. Only switching the power off and on ends that
               (ESS23-RS user manual V1.0, page 12), or "" here.
        cut:   Its wire to the bus is broken. It hears and answers nothing, and keeps its last speed.
        """

        if fault not in FAULTS:
            raise ValueError(f"{fault!r} is none of {FAULTS}")
        with self.lock:
            motor = self.motors[motor_id]
            motor.fault = fault
            if fault == ALARM:
                motor.running = False

    def feed(self, data: bytes) -> bytes:
        """Add received bytes; return the bytes to send back."""

        if self.silent or not self.power:
            self._buffer = b""
            return b""
        self._buffer += data
        out = b""
        while len(self._buffer) >= 8:
            frame = self._buffer[:8]
            if crc16(frame[:6]) != (frame[6] | frame[7] << 8):
                self.crc_errors += 1
                self._buffer = self._buffer[1:]  # resynchronise
                continue
            self._buffer = self._buffer[8:]
            out += self._handle(frame)
        return out

    def _handle(self, frame: bytes) -> bytes:
        motor_id, function = frame[0], frame[1]
        address = frame[2] << 8 | frame[3]
        value = frame[4] << 8 | frame[5]
        motor = self.motors.get(motor_id)
        if motor is None or motor.fault == CUT:
            return b""  # another device's address: stay silent, as on a real bus
        self.requests += 1
        with self.lock:
            if function == 0x03:
                if not 1 <= value <= 125:
                    return with_crc(bytes((motor_id, 0x83, EXCEPTION_ILLEGAL_ADDRESS)))
                counts = motor.counts()
                words = [motor.read(address + offset, counts) for offset in range(value)]
                if any(word is None for word in words):
                    return with_crc(bytes((motor_id, 0x83, EXCEPTION_ILLEGAL_ADDRESS)))
                payload = b"".join(bytes((word >> 8, word & 0xFF)) for word in words)
                return with_crc(bytes((motor_id, 0x03, len(payload))) + payload)
            if function == 0x06:
                if not motor.write(address, value):
                    return with_crc(bytes((motor_id, 0x86, EXCEPTION_ILLEGAL_ADDRESS)))
                return with_crc(frame[:6])
        return with_crc(bytes((motor_id, function | 0x80, EXCEPTION_ILLEGAL_FUNCTION)))


class PtyBusServer:
    """Serves an Ess23Bus on a pseudo-terminal and links it to a fixed path. ``answer_s``: so long every answer takes."""

    def __init__(self, bus: Ess23Bus, link_path: str, answer_s: float = 0.0) -> None:
        self.bus = bus
        self.answer_s = answer_s
        self.link_path = link_path
        self.master_fd, self.slave_fd = os.openpty()
        tty.setraw(self.slave_fd)  # no echo, no line handling, like a serial adapter
        self.device = os.ttyname(self.slave_fd)
        if os.path.islink(link_path) or os.path.exists(link_path):
            os.unlink(link_path)
        os.symlink(self.device, link_path)
        self.closed = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stop.is_set():
            ready, _, _ = select.select([self.master_fd], [], [], 0.05)
            if not ready:
                continue
            try:
                data = os.read(self.master_fd, 256)
            except OSError:
                continue
            reply = self.bus.feed(data)
            if reply:
                time.sleep(self.answer_s)
                os.write(self.master_fd, reply)

    def again(self) -> "PtyBusServer":
        """Plugged in again: the same bus under a new device name, as Linux gives it."""

        return PtyBusServer(self.bus, self.link_path, self.answer_s)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self._stop.set()
        self._thread.join(timeout=1.0)
        for descriptor in (self.master_fd, self.slave_fd):
            try:
                os.close(descriptor)
            except OSError:
                pass
        try:
            if os.path.islink(self.link_path):
                os.unlink(self.link_path)
        except OSError:
            pass
