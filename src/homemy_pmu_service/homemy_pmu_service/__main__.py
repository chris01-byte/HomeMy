"""Start the PMU service.

  python3 -m homemy_pmu_service set-password --password-file FILE
  python3 -m homemy_pmu_service --sim [--http 127.0.0.1:8080] --password-file FILE
  python3 -m homemy_pmu_service --can can0 --http 192.168.x.y:8080 --password-file FILE [--linux-state SELF_TEST]

With --sim the service talks to firmware/pmu-esp32/sim/pmu_sim over UDP and allows setting the Linux state and
simulation inputs from the page. On a real bus (--can) the Linux state defaults to SELF_TEST, so motion stays
inhibited until the robot software reports a ready state.
"""
import argparse
import getpass
import logging
import os
import sys
from pathlib import Path

from . import web
from .bridge import PmuBridge, SocketCanTransport, UdpTransport

DEFAULT_PASSWORD_FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "homemy" / "pmu-service.pw"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="homemy_pmu_service")
    ap.add_argument("action", nargs="?", default="run", choices=["run", "set-password"])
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


if __name__ == "__main__":
    main()
