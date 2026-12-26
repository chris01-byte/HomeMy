"""Is the controller still there? The parts of the radio-link watchdog that need no ROS.

The Linux gamepad interface reports only changes, and the joystick driver
repeats the last known state while the input device exists. If the radio link
breaks silently (out of range, a flat battery, interference), Linux keeps the
device until the Bluetooth supervision timeout has passed, 20 s unless
somebody has set another one. So long a held direction goes on: 2.4 m at
0.12 m/s, 4 m with R1, and by hand there is no collision protection.

While its radio link is up, a DualShock 4 sends a report every few
milliseconds, also when nothing is pressed. The kernel driver hid-playstation
shows its gyroscope and accelerometer as an input device of its own,
"... Wireless Controller Motion Sensors", and writes one event there for each
report that it receives, because the time stamp in it always changes (checked
in the source of Linux 6.8 and 6.14). In the same report the buttons come
first. So the time since the last motion event is the time since the
controller was last heard.

First built on 2026-11-19 (commit b372d69), removed the same day by owner
decision, back since 2026-12-25 by owner decision
(docs/decisions/2026-12-25-stop-when-the-controller-is-lost.md).
"""

from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List, Optional

# struct input_event on 64-bit Linux: struct timeval (two longs), u16 type, u16 code, s32 value.
EVENT_FORMAT = "llHHi"
EVENT_SIZE = struct.calcsize(EVENT_FORMAT)
EV_SYN = 0x00
SYN_REPORT = 0x00

MOTION_SENSORS = r"Wireless Controller Motion Sensors$"


@dataclass(frozen=True)
class InputDevice:
    event_path: str
    name: str


def list_input_devices(sys_class_input: str = "/sys/class/input", dev_input: str = "/dev/input") -> List[InputDevice]:
    """The event devices with their names, sorted by path."""

    devices = []
    root = Path(sys_class_input)
    if not root.is_dir():
        return devices
    for entry in sorted(root.glob("event*")):
        try:
            name = (entry / "device" / "name").read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        devices.append(InputDevice(event_path=f"{dev_input}/{entry.name}", name=name))
    return devices


def motion_sensors(devices: Iterable[InputDevice], pattern: str = MOTION_SENSORS) -> List[InputDevice]:
    """The motion sensors among them. More than one: nobody can tell which of the controllers steers."""

    regex = re.compile(pattern)
    return [device for device in devices if regex.search(device.name)]


class EventDecoder:
    """Counts the finished reports in the raw bytes of an event device."""

    def __init__(self) -> None:
        self._buffer = b""

    def feed(self, data: bytes) -> int:
        self._buffer += data
        reports = 0
        while len(self._buffer) >= EVENT_SIZE:
            chunk, self._buffer = self._buffer[:EVENT_SIZE], self._buffer[EVENT_SIZE:]
            _sec, _usec, ev_type, code, _value = struct.unpack(EVENT_FORMAT, chunk)
            if ev_type == EV_SYN and code == SYN_REPORT:
                reports += 1
        return reports


def encode_event(ev_type: int, code: int, value: int, sec: int = 0, usec: int = 0) -> bytes:
    """One input_event as the kernel writes it, for tests."""

    return struct.pack(EVENT_FORMAT, sec, usec, ev_type, code, value)


class LinkMonitor:
    """The link is up while reports come at least every ``timeout_s`` seconds, and have done so for ``steady_s``.

    A single report after a gap is not yet a link: at the edge of the range the robot would jerk. Before the first report,
    without the device, and if the clock went backwards, the link is down. Times are monotonic seconds.
    """

    def __init__(self, timeout_s: float, steady_s: float = 0.0) -> None:
        if not 0.0 < timeout_s < float("inf"):
            raise ValueError("timeout_s must be a positive finite number")
        if not 0.0 <= steady_s < float("inf"):
            raise ValueError("steady_s must be a finite number, not below 0")
        self.timeout_s, self.steady_s = timeout_s, steady_s
        self.last_at: Optional[float] = None
        self.since: Optional[float] = None          # they have come without a gap since then

    def note_reports(self, count: int, now: float) -> None:
        if count <= 0:
            return
        if self.last_at is None or not 0.0 <= now - self.last_at <= self.timeout_s:
            self.since = now
        self.last_at = now

    def device_lost(self) -> None:
        self.last_at = self.since = None

    def link_up(self, now: float) -> bool:
        return self.last_at is not None and 0.0 <= now - self.last_at <= self.timeout_s and self.last_at - self.since >= self.steady_s


class GapMeter:
    """How often the controller is heard, and the longest time that it was not (commissioning step M1)."""

    def __init__(self) -> None:
        self.reports, self.longest_s = 0, 0.0
        self.first_at: Optional[float] = None
        self.last_at: Optional[float] = None

    def note_reports(self, count: int, now: float) -> None:
        if count <= 0:
            return
        if self.last_at is None:
            self.first_at = now
        else:
            self.longest_s = max(self.longest_s, now - self.last_at)
        self.reports += count
        self.last_at = now

    def rate_hz(self) -> float:
        return 0.0 if self.first_at in (None, self.last_at) else (self.reports - 1) / (self.last_at - self.first_at)


def read_available(fd: int, max_bytes: int = EVENT_SIZE * 64) -> Iterator[bytes]:
    """What an O_NONBLOCK descriptor holds now; stops when it would block, raises OSError when the device is gone."""

    while True:
        try:
            data = os.read(fd, max_bytes)
        except BlockingIOError:
            return
        if not data:
            raise OSError("event device closed")
        yield data
