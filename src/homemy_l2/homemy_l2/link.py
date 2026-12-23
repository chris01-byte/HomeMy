"""UDP connection to the L2, or to the synthetic one."""

import socket
import struct
import time

from . import protocol as p

SO_TIMESTAMPNS = 35             # Linux; the socket module does not name it


class Link:
    """Receives datagrams of one L2 with the kernel's arrival time."""

    def __init__(self, lidar=(p.LIDAR_IP, p.LIDAR_PORT), host=(p.HOST_IP, p.HOST_PORT)):
        self.lidar = tuple(lidar)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
            self.sock.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
            self.sock.bind(tuple(host))
        except OSError:
            self.sock.close()
            raise

    def close(self):
        self.sock.close()

    def send(self, datagram):
        self.sock.sendto(datagram, self.lidar)

    def receive(self, timeout):
        """(datagram, arrival time) or None. Datagrams from other senders are ignored."""
        self.sock.settimeout(timeout)
        try:
            datagram, extra, _, sender = self.sock.recvmsg(p.MAX_DATAGRAM, socket.CMSG_SPACE(16))
        except (TimeoutError, ConnectionError):
            return None
        if sender[0] != self.lidar[0]:
            return None
        for level, kind, data in extra:
            if level == socket.SOL_SOCKET and kind == SO_TIMESTAMPNS:
                seconds, nanoseconds = struct.unpack("qq", data)
                return datagram, seconds + nanoseconds * 1e-9
        return datagram, time.time()

    def read_mode(self, timeout=2.0):
        """The work mode stored in the L2, or None without an answer."""
        self.send(p.command(p.CMD_CONFIG_GET, 0))
        end = time.monotonic() + timeout
        while (left := end - time.monotonic()) > 0:
            got = self.receive(left)
            for kind, data in p.unpack(got[0])[0] if got else ():
                if kind == p.WORK_MODE_REPORT:
                    return int(data["mode"])
        return None
