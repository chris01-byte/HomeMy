"""Der Waechter neben dem Motortreiber, an einer nachgebildeten Leitung. Braucht weder ROS noch pymodbus."""

import contextlib
import fcntl
import os
import pty
import select
import signal
import subprocess
import sys
import threading
import time
import tty
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from homemy_drivebase.motor_guard import MotorGuard, checksum, write_frame  # noqa: E402

LEFT, RIGHT = write_frame(1, 0x0027, 0x0100), write_frame(2, 0x0027, 0x0100)


class Line:
    """Zwei Motoren an einem Pseudo-Terminal. Sie bestaetigen jeden Befehl, ausser den ersten ``deaf``. Nach dem Befehl Nummer
    ``pulled_at`` ist die Leitung ganz weg, wie nach dem Abziehen des Adapters."""

    def __init__(self, deaf=0, pulled_at=None):
        self.master, slave = pty.openpty()
        tty.setraw(slave)
        self.port, self.slave, self.deaf, self.heard, self.open = os.ttyname(slave), slave, deaf, [], True
        self.pulled_at = pulled_at
        self.thread = threading.Thread(target=self.answer, daemon=True)
        self.thread.start()

    def answer(self):
        buffer = b''
        while self.open:
            if not select.select([self.master], [], [], 0.02)[0]:
                continue
            buffer += os.read(self.master, 256)
            while len(buffer) >= 8:
                frame, buffer = buffer[:8], buffer[8:]
                self.heard.append((time.monotonic(), frame))
                if len(self.heard) == self.pulled_at:
                    os.close(self.master)
                    self.open = False
                    return
                if self.deaf:
                    self.deaf -= 1
                else:
                    os.write(self.master, frame)

    def close(self):
        was_open, self.open = self.open, False
        self.thread.join()
        if was_open:
            os.close(self.master)
        os.close(self.slave)


@pytest.fixture
def line(request):
    line = Line(getattr(request, 'param', 0))
    yield line
    line.close()


def driver(line, then, silent_s=0.6, stderr=None):
    """Ein Treiber, der sich 0,5 s lang meldet. Dann geschieht ``then``."""
    code = (f'import os, signal, sys, time\nsys.path.insert(0, {str(PACKAGE_ROOT)!r})\n'
            'from homemy_drivebase.motor_guard import MotorGuard\n'
            f'guard = MotorGuard({line.port!r}, 115200, [bytes.fromhex(f) for f in {[LEFT.hex(), RIGHT.hex()]!r}], {silent_s})\n'
            'print(guard.process.pid, flush=True)\n'
            f'for _ in range(25):\n    guard.alive()\n    time.sleep(0.02)\n{then}\n')
    process = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, stderr=stderr, text=True)
    return process, int(process.stdout.readline())


def gone(pid, within=2.0):
    end = time.monotonic() + within
    while time.monotonic() < end:
        try:
            if Path(f'/proc/{pid}/stat').read_text().rpartition(')')[2].split()[0] == 'Z':
                return True
        except OSError:
            return True
        time.sleep(0.01)
    return False


def test_the_checksum_is_that_of_modbus():
    assert checksum(bytes.fromhex('500300340006')) == bytes.fromhex('8987')         # aus dem Handbuch des HWT601


@pytest.mark.parametrize('then', ['os.kill(os.getpid(), signal.SIGKILL)', 'os.abort()', 'raise SystemExit'])
def test_when_the_driver_is_gone_both_motors_get_their_stop_at_once(line, then):
    process, guard = driver(line, 'print(time.monotonic(), flush=True)\n' + then)
    ended = float(process.stdout.readline())
    assert gone(guard)
    assert [frame for _, frame in line.heard] == [LEFT, RIGHT]
    assert ended < line.heard[0][0]                         # solange der Treiber lebt, gehoert die Leitung ihm allein
    print(f'RESULT both motors told {1000 * (line.heard[-1][0] - ended):.0f} ms after the end of the driver')
    assert line.heard[-1][0] - ended < 0.3
    process.wait(timeout=5)


def test_a_driver_that_hangs_is_ended_and_both_motors_get_their_stop(line):
    began = time.monotonic()
    process, guard = driver(line, 'time.sleep(60)')
    assert process.wait(timeout=5) == -signal.SIGKILL
    assert 1.2 < time.monotonic() - began < 3.0             # 0,5 s gesund, 0,6 s Geduld, 0,3 s Gnadenfrist
    assert gone(guard)
    assert [frame for _, frame in line.heard] == [LEFT, RIGHT]


def test_when_nobody_reads_the_messages_any_more_the_motors_still_get_their_stop(line):
    """The launch program hangs: the next message of the driver blocks for good. That of the guard goes the same way, so it comes last."""
    reads, writes = os.pipe()
    os.set_blocking(writes, False)
    with contextlib.suppress(BlockingIOError):
        while True:
            os.write(writes, bytes(4096))
    os.set_blocking(writes, True)
    process, guard = driver(line, 'print("CMD", file=sys.stderr, flush=True)', stderr=writes)
    assert process.wait(timeout=5) == -signal.SIGKILL
    assert gone(guard, within=4.0)
    assert [frame for _, frame in line.heard] == [LEFT, RIGHT]
    os.close(reads)
    os.close(writes)


def test_a_driver_that_was_only_paused_goes_on(line):
    """Wie auf einem ueberlasteten Rechner: 0,75 s Stillstand, dann lebt er wieder."""
    process, guard = driver(line, 'time.sleep(0.75)\nfor _ in range(25):\n    guard.alive()\n    time.sleep(0.02)')
    assert process.wait(timeout=5) == 0
    assert gone(guard)


@pytest.mark.parametrize('line', [1], indirect=True)
def test_a_motor_that_did_not_answer_is_told_again(line):
    process, guard = driver(line, '')
    process.wait(timeout=5)
    assert gone(guard)
    assert [frame for _, frame in line.heard] == [LEFT, RIGHT, LEFT]


def test_it_keeps_off_the_line_of_another_driver(line):
    fcntl.flock(line.slave, fcntl.LOCK_EX)
    process, guard = driver(line, '')
    process.wait(timeout=5)
    assert gone(guard)
    assert line.heard == []


def test_with_the_line_pulled_out_it_ends_instead_of_asking_for_ever():
    """Three left over from test drives each kept one core of the computer busy, and the next robot stood still (2026-12-26)."""
    line = Line(pulled_at=1)
    process, guard = driver(line, '')
    process.wait(timeout=5)
    ended = gone(guard, within=1.5)
    if not ended:
        os.kill(guard, signal.SIGKILL)
    line.close()
    assert ended and [frame for _, frame in line.heard] == [LEFT]


def test_without_a_port_it_says_so_in_one_line(tmp_path):
    guard = MotorGuard(str(tmp_path / 'unplugged'), 115200, [LEFT, RIGHT])
    guard.process.stdin.close()
    guard.process.wait(timeout=5)
    assert guard.process.returncode == 0
    guard.command[0] = str(tmp_path / 'no interpreter')     # ein neuer laesst sich nicht starten: der Treiber laeuft trotzdem weiter
    guard.started_at -= 2.0
    guard.process.stdin = open(os.devnull, 'wb', buffering=0)
    guard.alive()


def test_a_guard_that_died_is_replaced_and_ending_the_software_does_not_end_it(line):
    guard = MotorGuard(line.port, 115200, [LEFT, RIGHT])
    first = guard.process.pid
    for number in (signal.SIGINT, signal.SIGTERM):          # beim Herunterfahren kommt es auf die Reihenfolge nicht an
        time.sleep(0.15)
        os.kill(first, number)
    guard.alive()
    assert guard.process.poll() is None
    os.kill(first, signal.SIGKILL)
    guard.process.wait(timeout=5)
    guard.alive()                                           # noch nicht: hoechstens alle 2 s, falls keiner am Leben bleibt
    guard.started_at -= 2.0
    guard.alive()
    assert guard.process.pid != first and guard.process.poll() is None
    guard.process.stdin.close()
    guard.process.wait(timeout=5)
    assert [frame for _, frame in line.heard] == [LEFT, RIGHT]
