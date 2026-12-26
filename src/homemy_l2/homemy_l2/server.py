"""Runs the synthetic L2 in real time on a UDP port, like the device on the network."""

import select
import socket
import time

from . import protocol as p


def serve(sensor, address=("127.0.0.1", p.LIDAR_PORT), host=("127.0.0.1", p.HOST_PORT),
          duration=None, stop=lambda: False):
    """Send the sensor's packets to host until duration (s) is over or stop() is true."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(address)
        started = time.monotonic()
        while not stop():
            now = time.monotonic() - started
            if duration is not None and now > duration:
                return
            for _, datagram in sensor.advance(now):
                _send(sock, datagram, host)
            pause = min(sensor.next_imu, sensor.next_sweep) - (time.monotonic() - started)
            pause = 0.05 if sensor.standby else min(max(pause, 0.0), 0.05)
            if select.select([sock], [], [], pause)[0]:
                try:
                    command, sender = sock.recvfrom(p.MAX_DATAGRAM)
                except ConnectionError:         # nobody listened to an earlier packet
                    continue
                for answer in sensor.receive(command):
                    _send(sock, answer, sender)


def _send(sock, datagram, to):
    try:
        sock.sendto(datagram, to)
    except ConnectionError:                     # Linux reports an earlier refused packet here
        pass
