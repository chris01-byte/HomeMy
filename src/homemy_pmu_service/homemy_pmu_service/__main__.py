"""Start the PMU service.

  python3 -m homemy_pmu_service set-password --password-file FILE
  python3 -m homemy_pmu_service --sim [--http 127.0.0.1:8080] --password-file FILE
  python3 -m homemy_pmu_service --can can0 --http 192.168.x.y:8080 --password-file FILE [--linux-state SELF_TEST]
  python3 -m homemy_pmu_service update --can can0 --file pmu_esp32.bin [--version 1.2.3] [--no-confirm]

With --sim the service talks to firmware/pmu-esp32/sim/pmu_sim over UDP and allows setting the Linux state and
simulation inputs from the page. On a real bus (--can) the Linux state defaults to SELF_TEST, so motion stays
inhibited until the robot software reports a ready state.

"update" transfers a firmware image over CAN, restarts the PMU, checks the version and confirms it. Only one program
may talk to the PMU: stop the service first. --no-confirm leaves the new firmware unconfirmed, so that the PMU returns
to the previous one after update_confirm_s (bench test of the rollback, FW-83).
"""
import argparse
import getpass
import logging
import os
import sys
import threading
import time
from pathlib import Path

from . import web
from .bridge import PmuBridge, SocketCanTransport, UdpTransport

DEFAULT_PASSWORD_FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "homemy" / "pmu-service.pw"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="homemy_pmu_service")
    ap.add_argument("action", nargs="?", default="run", choices=["run", "set-password", "update"])
    ap.add_argument("--file", type=Path, help="firmware image for update (build/esp32/pmu_esp32.bin)")
    ap.add_argument("--version", default=None, help="version a.b.c, if not taken from the image")
    ap.add_argument("--no-confirm", action="store_true", help="update: do not confirm (rollback test)")
    ap.add_argument("--sim", action="store_true", help="simulated PMU over UDP")
    ap.add_argument("--sim-port", type=int, default=47010)
    ap.add_argument("--local-port", type=int, default=47011)
    ap.add_argument("--can", default=None, help="SocketCAN interface, e.g. can0")
    ap.add_argument("--http", default="127.0.0.1:8080", help="address:port of the service page")
    ap.add_argument("--password-file", type=Path, default=DEFAULT_PASSWORD_FILE)
    ap.add_argument("--linux-state", default=None, help="lifecycle state sent in the heartbeat")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if a.action == "set-password":
        pw = getpass.getpass("Neues Passwort: ")
        if len(pw) < 10 or pw != getpass.getpass("Wiederholen: "):
            sys.exit("Passwort zu kurz (mindestens 10 Zeichen) oder nicht gleich")
        a.password_file.parent.mkdir(parents=True, exist_ok=True)
        a.password_file.write_text(web.hash_password(pw) + "\n")
        os.chmod(a.password_file, 0o600)
        print(f"gespeichert in {a.password_file}")
        return

    if a.action == "update":
        return update(a)

    if not a.password_file.is_file():
        sys.exit(f"Kein Passwort gesetzt. Zuerst: python3 -m homemy_pmu_service set-password --password-file {a.password_file}")
    if bool(a.sim) == bool(a.can):
        sys.exit("Genau eines von --sim oder --can angeben")
    transport = UdpTransport(a.sim_port, a.local_port) if a.sim else SocketCanTransport(a.can)
    state = a.linux_state or ("READY" if a.sim else "SELF_TEST")
    bridge = PmuBridge(transport, linux_state=state).start()
    host, port = a.http.rsplit(":", 1)
    server = web.ServiceServer((host, int(port)), bridge, a.password_file.read_text().strip())
    server.allow_linux_override = a.sim
    logging.info("Service-Seite: http://%s:%s/  (%s)", host, port, "Simulation" if a.sim else f"CAN {a.can}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.stop()


def update(a):
    from . import protocol as P
    if bool(a.sim) == bool(a.can) or not a.file:
        sys.exit("update braucht --file und genau eines von --sim oder --can")
    if not a.file.is_file():
        sys.exit(f"Datei fehlt: {a.file}")
    image = a.file.read_bytes()
    version = P.parse_version(a.version) if a.version else None
    transport = UdpTransport(a.sim_port, a.local_port) if a.sim else SocketCanTransport(a.can)
    bridge = PmuBridge(transport, linux_state=a.linux_state or ("READY" if a.sim else "SELF_TEST")).start()
    try:
        end = time.monotonic() + 5
        while bridge.status is None and time.monotonic() < end:
            time.sleep(0.1)
        if bridge.status is None:
            sys.exit("PMU antwortet nicht")
        done = threading.Event()

        def report():
            last = None
            while not done.wait(1.0):
                u = bridge.update_state
                text = f"{u['step']} {u['progress'] * 100:.0f} %"
                if text != last:
                    print(text, flush=True)
                    last = text
        threading.Thread(target=report, daemon=True).start()
        try:
            bridge.update_firmware(image, version, confirm=not a.no_confirm)
        except (RuntimeError, TimeoutError, ValueError) as e:
            done.set()
            sys.exit(f"Update fehlgeschlagen: {e}")
        done.set()
        u = bridge.update_state
        print(f"{u['step']}: {u['message']}")
    finally:
        bridge.stop()


if __name__ == "__main__":
    main()
