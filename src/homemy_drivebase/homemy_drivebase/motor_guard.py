#!/usr/bin/env python3
"""Haelt die Fahrmotoren an, wenn ihr Treiber stirbt oder haengen bleibt.

WARUM: Ein ESS23-RS dreht mit der letzten Drehzahl weiter, bis er einen Stopp bekommt. Nach einem Absturz startet der Treiber neu und
schickt ihn als Erstes. Bis ROS und pymodbus geladen sind, vergeht aber eine Sekunde, und so lange rollte der Roboter ungebremst, 7,5 cm
weit bei 0,10 m/s (Simulation, 26.12.2026). Dieses kleine Programm wartet daneben und braucht nur die Standardbibliothek. Es haengt an
einer Leitung vom Treiber: Reisst sie ab, gibt es ihn nicht mehr. Kommt zu lange nichts, haengt er, und es beendet ihn, damit ein neuer
startet. In beiden Faellen bekommen beide Motoren sofort den Stopp, auch nach einem ordentlichen Ende; einer zu viel schadet nicht.
"""

import fcntl
import os
import select
import signal
import subprocess
import sys
import termios
import time
import tty

GRACE_S = 0.3           # stand der ganze Rechner still, meldet sich ein gesunder Treiber gleich danach wieder
ANSWER_S = 0.05
TRIES = 4


def write_frame(motor_id, register, value):
    """Modbus RTU, ein Register schreiben (FC06). Der Motor antwortet mit genau denselben acht Bytes."""
    frame = bytes((motor_id, 6, register >> 8, register & 255, value >> 8, value & 255))
    return frame + checksum(frame)


def checksum(frame):
    crc = 0xFFFF
    for byte in frame:
        crc ^= byte
        for _ in range(8):
            crc = crc >> 1 ^ (0xA001 if crc & 1 else 0)
    return bytes((crc & 255, crc >> 8))


class MotorGuard:
    """Die Seite des Treibers: :meth:`alive` bei jedem Durchgang."""

    def __init__(self, port, baudrate, frames, silent_s=2.0):
        self.command = [sys.executable, '-I', '-S', os.path.abspath(__file__), str(os.getpid()), str(silent_s), port, str(baudrate),
                        *(frame.hex() for frame in frames)]
        self._start()

    def _start(self):
        self.started_at = time.monotonic()
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, start_new_session=True)
        os.set_blocking(self.process.stdin.fileno(), False)

    def alive(self):
        try:
            if self.process.poll() is not None and time.monotonic() - self.started_at > 2.0:
                self._start()                               # auch der Waechter kann sterben
            os.write(self.process.stdin.fileno(), b'.')
        except OSError:                                     # Leitung voll oder gerade gerissen, oder kein neues Programm moeglich
            pass


def heard(line, within_s):
    """Was in dieser Zeit kommt, b'' fuer nichts."""
    if not select.select([line], [], [], max(0.0, within_s))[0]:
        return b''
    data = os.read(line, 256)
    if not data:                            # die Leitung ist ganz weg, etwa abgezogen: das sagt sie von nun an sofort und immer wieder
        raise OSError('abgezogen')
    return data


def stop_motors(port, baudrate, frames):
    line = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    for _ in range(100):
        try:
            fcntl.flock(line, fcntl.LOCK_EX | fcntl.LOCK_NB)        # dieselbe Sperre wie die von pyserial
            break
        except BlockingIOError:
            time.sleep(0.003)
    else:
        return                                                      # ein anderer Treiber hat den Anschluss, es sind seine Motoren
    tty.setraw(line, termios.TCSANOW)
    settings = termios.tcgetattr(line)
    settings[2] |= termios.CLOCAL | termios.CREAD
    settings[4] = settings[5] = getattr(termios, f'B{baudrate}')
    termios.tcsetattr(line, termios.TCSANOW, settings)
    for _ in range(TRIES):
        for frame in list(frames):
            quiet_by = time.monotonic() + 0.02                      # erst die Antwort auslaufen lassen, auf die niemand mehr wartet
            while time.monotonic() < quiet_by and heard(line, 0.004):
                pass
            os.write(line, frame)
            answer, until = b'', time.monotonic() + ANSWER_S
            while len(answer) < len(frame) and time.monotonic() < until:
                answer += heard(line, until - time.monotonic())
            if answer == frame:
                frames.remove(frame)


def main(driver, silent_s, port, baudrate, *frames):
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):   # auch beim Herunterfahren zuletzt gehen, nach dem Treiber
        signal.signal(number, signal.SIG_IGN)
    silent, news = False, []
    while True:
        if select.select([0], [], [], GRACE_S if silent else float(silent_s))[0]:
            if not os.read(0, 4096):
                break
            silent = False
        elif silent:
            os.kill(int(driver), signal.SIGKILL)
            news.append(f'Der Motortreiber hing seit {float(silent_s) + GRACE_S:.1f} s und wurde beendet.')
            break
        else:
            silent = True
    signal.alarm(3)                                                 # in jedem Fall ist danach Schluss
    try:
        stop_motors(port, int(baudrate), [bytes.fromhex(frame) for frame in frames])
    except (OSError, termios.error) as error:
        news.append(f'Kein Stopp fuer die Motoren, der Anschluss fehlt: {error}')
    # Erst jetzt: Liest niemand mehr, was der Treiber schreibt, haengt er genau daran, und hier ginge es ebenso.
    for line in news:
        print(line, file=sys.stderr, flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
