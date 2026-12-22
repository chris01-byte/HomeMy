"""Prüft Anschluss und Datenstrom des L2 ohne ROS und nennt bei Fehlern die Abhilfe. Ändert nichts."""

import fcntl
import ipaddress
import socket
import struct
import time
from dataclasses import dataclass
from pathlib import Path

from . import protocol as p
from .link import Link
from .stream import Limits, Stream

SIOCGIFADDR, SIOCGIFNETMASK = 0x8915, 0x891B


@dataclass
class Port:
    name: str
    address: str                # "" ohne IPv4-Adresse
    netmask: str
    plugged: bool

    def network(self):
        return ipaddress.ip_network(f"{self.address}/{self.netmask}", strict=False) if self.address else None


def ports():
    """Netzwerkanschlüsse dieses Rechners. Linux nennt so nur die erste Adresse je Anschluss."""
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        def ask(request, name):
            try:
                answer = fcntl.ioctl(sock, request, struct.pack("256s", name.encode()[:15]))
                return socket.inet_ntoa(answer[20:24])
            except OSError:
                return ""
        for _, name in socket.if_nameindex():
            try:
                plugged = Path("/sys/class/net", name, "carrier").read_text().strip() == "1"
            except OSError:                     # abgeschalteter Anschluss
                plugged = False
            found.append(Port(name, ask(SIOCGIFADDR, name), ask(SIOCGIFNETMASK, name), plugged))
    return found


def check_ports(found, host, lidar):
    """[(in Ordnung, Text)] zu Adresse, Kabel und Heimnetz."""
    own = next((port for port in found if port.address == host), None)
    if own is None:
        return [(False, f"Kein Anschluss hat die Adresse {host}. Abhilfe: Adresse einrichten, siehe "
                        "hardware/l2-mount/ANSCHLUSS.md.")]
    lines = [(True, f"Anschluss {own.name} hat die Adresse {host}.")]
    lines.append((True, "Netzwerkkabel ist verbunden.") if own.plugged else
                 (False, f"An {own.name} ist kein Gerät zu sehen. Abhilfe: Kabel und 12-V-Versorgung des L2 prüfen."))
    if ipaddress.ip_address(lidar) not in own.network():
        lines.append((False, f"{lidar} liegt nicht im Netz {own.network()} von {own.name}. Abhilfe: Netzmaske prüfen."))
    others = [q.name for q in found if q is not own and q.address and q.network().overlaps(own.network())]
    lines.append((True, "Kein anderes Netz benutzt diese Adressen.") if not others else
                 (False, f"{', '.join(others)} benutzt dasselbe Netz {own.network()}, vermutlich dein Heimnetz. "
                         "Abhilfe: dem L2 andere Adressen geben, siehe hardware/l2-mount/ANSCHLUSS.md."))
    return lines


def check_stream(link, wait, seconds):
    """[(in Ordnung, Text)] zum Datenstrom. Wartet höchstens wait Sekunden auf die ersten Punkte."""
    stream, start = Stream(Limits(cloud_turn=1.0)), time.monotonic()
    first, clouds = {}, []

    def listen(duration, done=lambda: False):
        end = time.monotonic() + duration
        while time.monotonic() < end and not done():
            got = link.receive(0.1)
            if got:
                before = stream.last_points
                found, imus = stream.feed(*got)
                clouds.extend(found)
                now = time.monotonic() - start
                first.setdefault("packet", now)
                if imus:
                    first.setdefault("imu", now)
                if stream.last_points != before:
                    first.setdefault("points", now)

    listen(wait, lambda: "points" in first)
    if "packet" not in first:
        return [(False, f"In {wait:.0f} s kam nichts an. Abhilfe: 12 V am L2 messen, Kabel prüfen; läuft eine "
                        "Firewall, Anschluss 6201 (UDP) freigeben.")]
    if "points" not in first:
        return [(False, f"Der L2 sendet, aber in {wait:.0f} s keine Punkte. Abhilfe: Dreht sich der Kopf? Ist er kalt, "
                        "länger warten (--warten).")]
    lines = [(True, f"Erste Punkte nach {first['points']:.0f} s.")]
    clouds.clear()
    listen(seconds)
    status = stream.status(time.time())
    v = status.values
    if not v:
        return lines + [(False, f"Der Datenstrom ist abgerissen: {status.text}.")]
    lines += [
        (v["loss"] < 0.01 and not v["damaged_total"],
         f"Pakete: {v['packets_per_s']:.0f}/s, Verlust {100 * v['loss']:.1f} %, beschädigt {v['damaged_total']}."),
        (v["head_hz"] >= 3.0, f"Kopf: {v['head_hz']:.2f} Umdrehungen/s (Datenblatt 5,55; aufgezeichnetes Gerät 4,36)."),
        (v["sweep_deg"] >= 190, f"Blickwinkel: {v['sweep_deg']:.0f} Grad."
                                + ("" if v["sweep_deg"] >= 190 else " Abhilfe: homemy_l2 modus --weitwinkel")),
        (v["echo_share"] >= 0.2, f"Messungen mit Echo: {100 * v['echo_share']:.0f} %, Schmutzwert {v['dirty_index']:.0f}."),
        (v["imu_per_s"] > 100, f"IMU: {v['imu_per_s']:.0f}/s."),
        (True, f"Temperaturen: Empfänger {v['apd_temperature']:.0f} °C, IMU {v['imu_temperature']:.0f} °C."),
        (bool(clouds), f"Punkte je ganzer Umdrehung: {sum(len(c.points) for c in clouds) // max(1, len(clouds))}."),
    ]
    return lines


def run(lidar, host, wait, seconds, found=None):
    """Alle Prüfungen der Reihe nach. True, wenn alles in Ordnung ist."""
    lines = check_ports(ports() if found is None else found, host[0], lidar[0])
    if lines[0][0]:
        try:
            link = Link(lidar, host)
        except OSError as error:
            lines.append((False, f"Kann auf {host[0]}:{host[1]} nicht empfangen: {error.strerror}. "
                                 "Abhilfe: Treiber beenden, er benutzt denselben Anschluss."))
        else:
            try:
                lines += check_stream(link, wait, seconds)
            finally:
                link.close()
    for good, text in lines:
        print(("ok      " if good else "FEHLER  ") + text, flush=True)
    good = all(line[0] for line in lines)
    print("Alles in Ordnung." if good else "Es gibt noch etwas zu tun.")
    return good
