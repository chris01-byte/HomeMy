#!/usr/bin/env python3
"""Haelt die Fahrmotoren an, wenn ihr Treiber stirbt oder haengen bleibt.

WARUM: Ein ESS23-RS dreht mit der letzten Drehzahl weiter, bis er einen Stopp bekommt. Nach einem Absturz startet der Treiber neu und
schickt ihn als Erstes. Bis ROS und pymodbus geladen sind, vergeht aber eine Sekunde, und so lange rollte der Roboter ungebremst, 7,5 cm
weit bei 0,10 m/s (Simulation, 26.12.2026). Dieses kleine Programm wartet daneben und braucht nur die Standardbibliothek. Es haengt an
einer Leitung vom Treiber: Reisst sie ab, gibt es ihn nicht mehr. Kommt zu lange nichts, haengt er, und es beendet ihn, damit ein neuer
startet. In beiden Faellen bekommen beide Motoren sofort den Stopp, auch nach einem ordentlichen Ende; einer zu viel schadet nicht.

Danach schreibt es auf, welcher Motor sich gedreht hat und den Stopp nicht bestaetigt. Nur dann darf die Bewegungsfreigabe den Strom
trennen lassen, denn erhobene Arme fallen dabei. Ohne diese Notiz trennte sie ihn auch, wenn laengst beide Raeder standen, und liess ein
Rad weiterdrehen, wenn der neue Treiber schneller da war (gemessen von der PMU-Sitzung, 26.12.2026).
"""

import fcntl
import json
import os
import select
import signal
import subprocess
import sys
import termios
import time
import tty
from pathlib import Path

GRACE_S = 0.3           # stand der ganze Rechner still, meldet sich ein gesunder Treiber gleich danach wieder
STANDING_S = 2.0        # so lange darf er schweigen, wenn sich kein Motor dreht, etwa beim Start auf einem belasteten Rechner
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


def write_note(note, driver, still_open):
    """Welchem Treiber die Motoren zuletzt gehoerten, und welche danach den Stopp nicht bestaetigt haben. None: Sein Waechter hat es noch
    nicht aufgeschrieben. Die Nummer des Starts, falls die Datei doch einmal auf der SSD liegt."""
    new = f'{note}.{os.getpid()}'
    Path(new).write_text(json.dumps({'boot': boot(), 'driver': driver, 'open': still_open}))
    os.replace(new, note)


def read_note(note):
    """{}, wenn es seit dem Einschalten des Rechners keinen Treiber gab."""
    try:
        known = json.loads(Path(note).read_text())
        return known if known['boot'] == boot() and 'driver' in known and 'open' in known else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def boot():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def runs(driver):
    try:
        return b'drivebase' in Path(f'/proc/{driver}/cmdline').read_bytes()         # leer, wenn er schon tot ist
    except OSError:
        return False


def left_turning(note, motors, patience_s=1.0):
    """Die Motoren, die der vorige Treiber womoeglich drehend hinterlassen hat."""
    until = time.monotonic() + patience_s
    while True:
        known = read_note(note)
        if not known or runs(known['driver']):              # es gab keinen, oder es sind noch seine
            return set()
        if known['open'] is not None:
            return set(motors).intersection(known['open'])
        if time.monotonic() > until:
            return set(motors)                              # auch sein Waechter ist tot: Niemand weiss es
        time.sleep(0.02)


def no_core_dump():
    """Kein Speicherabzug bei einem Absturz: Linux schriebe erst ihn und schloesse danach die Leitung.

    Auf GitHub kam der Stopp so 0,4 s nach dem Absturz statt nach 10 ms, und auf einem Ubuntu-Desktop liest den Abzug erst noch ein
    eigenes Programm. Ein Limit von 1 Byte verhindert beides: Fuer eine Datei ist es zu klein, und an ein Programm gibt der Kernel den
    Abzug bei genau diesem Wert nicht weiter (fs/coredump.c); bei 0 taete er es. Mit PR_SET_DUMPABLE = 0 ginge es auch, aber dann kann
    kein anderes Programm mehr in /proc nachsehen, wem der Treiber gehoert: Die Pruefungen auf GitHub fanden ihn nicht (26.12.2026).
    """
    import resource                                         # nur der Treiber braucht es, der Waechter selbst nicht
    _, highest = resource.getrlimit(resource.RLIMIT_CORE)
    if highest != 0:                                        # sonst laesst sich nichts mehr einstellen; meist gibt es dann keinen Abzug
        resource.setrlimit(resource.RLIMIT_CORE, (1, highest))


class MotorGuard:
    """Die Seite des Treibers: :meth:`alive` in jedem Durchgang und vor jeder Anfrage an die Motoren, mit denen, die sich womoeglich
    drehen. So vergehen zwischen zwei Lebenszeichen auch an einem stummen Bus nur eine Antwortfrist und ein wenig Rechenzeit."""

    def __init__(self, port, baudrate, frames, note, silent_s=0.4):
        self.command = [sys.executable, '-I', '-S', os.path.abspath(__file__), str(os.getpid()), str(silent_s), port, str(baudrate),
                        str(note), *(frame.hex() for frame in frames)]
        self.motors = [frame[0] for frame in frames]
        self.longest_gap_s, self.alive_at, self.turned = 0.0, time.monotonic(), False      # die laengste, waehrend sich einer drehte
        try:
            write_note(note, os.getpid(), None)
        except OSError:                                     # Speicher voll: Dann trennt die Freigabe nach einem Absturz den Strom
            pass
        no_core_dump()
        self._start()

    def _start(self):
        self.started_at = time.monotonic()
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, start_new_session=True)
        os.set_blocking(self.process.stdin.fileno(), False)

    def alive(self, turning=()):
        now = time.monotonic()
        if self.turned:
            self.longest_gap_s = max(self.longest_gap_s, now - self.alive_at)
        self.alive_at, self.turned = now, bool(turning)
        try:
            if self.process.poll() is not None and now - self.started_at > 2.0:
                self._start()                               # auch der Waechter kann sterben
            os.write(self.process.stdin.fileno(), bytes((sum(1 << i for i, motor in enumerate(self.motors) if motor in turning),)))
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
    """Wer bestaetigt, verschwindet aus ``frames``."""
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


def main(driver, silent_s, port, baudrate, note, *frames):
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):   # auch beim Herunterfahren zuletzt gehen, nach dem Treiber
        signal.signal(number, signal.SIG_IGN)
    silent, news, frames = False, [], [bytes.fromhex(frame) for frame in frames]
    turning = {frame[0] for frame in frames}                        # bis er es anders sagt
    while True:
        patience_s = float(silent_s) if turning else max(STANDING_S, float(silent_s))
        if select.select([0], [], [], GRACE_S if silent else patience_s)[0]:
            told = os.read(0, 4096)
            if not told:
                break
            silent, turning = False, {frame[0] for i, frame in enumerate(frames) if told[-1] >> i & 1}
        elif silent:
            os.kill(int(driver), signal.SIGKILL)
            news.append(f'Der Motortreiber hing seit {patience_s + GRACE_S:.1f} s und wurde beendet.')
            break
        else:
            silent = True
    signal.alarm(3)                                                 # in jedem Fall ist danach Schluss
    try:
        stop_motors(port, int(baudrate), frames)
    except (OSError, termios.error) as error:
        news.append(f'Kein Stopp fuer die Motoren, der Anschluss fehlt: {error}')
    if read_note(note).get('driver') == int(driver):                # sonst gehoeren sie schon dem naechsten
        write_note(note, int(driver), [frame[0] for frame in frames if frame[0] in turning])
    # Erst jetzt: Liest niemand mehr, was der Treiber schreibt, haengt er genau daran, und hier ginge es ebenso.
    for line in news:
        print(line, file=sys.stderr, flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
