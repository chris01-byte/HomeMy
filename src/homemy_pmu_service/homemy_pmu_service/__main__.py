"""Start the PMU service.

  python3 -m homemy_pmu_service set-password --password-file FILE
  python3 -m homemy_pmu_service --sim [--http 127.0.0.1:8080] --password-file FILE
  python3 -m homemy_pmu_service --dummy --password-file FILE
  python3 -m homemy_pmu_service --can can0 --http 192.168.x.y:8080 --password-file FILE [--linux-state SELF_TEST]
  python3 -m homemy_pmu_service update --can can0 --file pmu_esp32.bin [--version 1.2.3] [--no-confirm]
  python3 -m homemy_pmu_service poweroff-ready --can can0

With --sim the service talks to firmware/pmu-esp32/sim/pmu_sim over UDP and allows setting the Linux state and
simulation inputs from the page. On a real bus (--can) the Linux state defaults to SELF_TEST, so motion stays
inhibited until the robot software reports a ready state.

--dummy is for the real robot as long as the board does not exist (docs/runbooks/pmu-dummy.md): the simulated PMU as with
--sim, but the lifecycle state comes from the robot software, a new PMU gets its start values by itself, and page and ROS
say that nothing is switched or measured.

Robot software connects over the local interface (--api-socket, contracts/ros/pmu-linux.md). On a real bus the
heartbeat then carries the lifecycle state the robot software reports (--linux-source api, the default with --can):
SELF_TEST until the first report, FAULT if the reports stop. --linux-state fixes the state instead (bench, sim).
--poweroff-on-request runs "systemctl poweroff" when the PMU asks Linux to shut down and no robot software has taken
the shutdown over (until the lifecycle manager exists).

"poweroff-ready" is run by the poweroff unit at the very end of a Linux poweroff: SHUTDOWN_REQUEST and POWEROFF_READY,
so the PMU switches off poweroff_after_ready_ms later. Not on reboot.

"update" transfers a firmware image over CAN, restarts the PMU, checks the version and confirms it. Only one program
may talk to the PMU: stop the service first. --no-confirm leaves the new firmware unconfirmed, so that the PMU returns
to the previous one after update_confirm_s (bench test of the rollback, FW-83).
"""
import argparse
import getpass
import logging
import os
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import local_api, web
from . import protocol as P
from .bridge import BRIDGE_BACK_S, PmuBridge, SenderLock, SocketCanTransport, UdpTransport

TAKEOVER_S = 10.0            # the robot software repeats shutdown_takeover every 2 s while it handles the shutdown
DEFAULT_PASSWORD_FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "homemy" / "pmu-service.pw"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="homemy_pmu_service")
    ap.add_argument("action", nargs="?", default="run", choices=["run", "set-password", "update", "poweroff-ready"])
    ap.add_argument("--file", type=Path, help="firmware image for update (build/esp32/pmu_esp32.bin)")
    ap.add_argument("--version", default=None, help="version a.b.c, if not taken from the image")
    ap.add_argument("--no-confirm", action="store_true", help="update: do not confirm (rollback test)")
    ap.add_argument("--sim", action="store_true", help="simulated PMU over UDP")
    ap.add_argument("--dummy", action="store_true", help="simulated PMU in place of the board on a real robot")
    ap.add_argument("--sim-port", type=int, default=47010)
    ap.add_argument("--local-port", type=int, default=47011)
    ap.add_argument("--can", default=None, help="SocketCAN interface, e.g. can0")
    ap.add_argument("--http", default="127.0.0.1:8080", help="address:port of the service page")
    ap.add_argument("--password-file", type=Path, default=DEFAULT_PASSWORD_FILE)
    ap.add_argument("--linux-state", default=None, help="fixed lifecycle state sent in the heartbeat")
    ap.add_argument("--linux-source", choices=["fixed", "api"], default=None,
                    help="heartbeat state: fixed or from the robot software (default: api with --can, fixed with --sim)")
    ap.add_argument("--api-socket", default=None, help="local interface for the robot software ('' = off)")
    ap.add_argument("--bridge-back-s", type=float, default=BRIDGE_BACK_S,
                    help="motion enabled and pmu_bridge gone: wait so long for it before motion locks; for tests on a slow computer")
    ap.add_argument("--poweroff-on-request", action="store_true", help="systemctl poweroff on a PMU shutdown request")
    ap.add_argument("--poweroff-command", default="systemctl poweroff")
    ap.add_argument("--poweroff-delay", type=float, default=10.0, help="s between request and poweroff")
    a = ap.parse_args(argv)
    a.sim = a.sim or a.dummy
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
    if a.action == "poweroff-ready":
        return poweroff_ready(a)

    if not a.password_file.is_file():
        sys.exit(f"Kein Passwort gesetzt. Zuerst: python3 -m homemy_pmu_service set-password --password-file {a.password_file}")
    if bool(a.sim) == bool(a.can):
        sys.exit("Genau eines von --sim oder --can angeben")
    lock = sender_lock(a)
    transport = UdpTransport(a.sim_port, a.local_port) if a.sim else SocketCanTransport(a.can)
    sock = default_socket() if a.api_socket is None else a.api_socket
    source = a.linux_source or ("fixed" if (a.sim and not a.dummy) or a.linux_state or not sock else "api")
    if source == "api" and not sock:
        sys.exit("--linux-source api braucht --api-socket")
    state = a.linux_state or ("READY" if a.sim and not a.dummy else "SELF_TEST")
    bridge = PmuBridge(transport, linux_state=state, linux_source=source, dummy=a.dummy)
    bridge.bridge_back_s = a.bridge_back_s
    bridge.start()
    bridge.follow_emergency_stops()
    if a.dummy:
        bridge.commission()
        logging.warning("PMU-Dummy: schaltet und misst nichts. Die Motoren haben Strom, solange der Not-Halt am Roboter nicht gedrückt ist.")
    api = None
    if sock:
        api = local_api.ApiServer(sock, bridge)
        threading.Thread(target=api.serve_forever, daemon=True).start()
        logging.info("Lokale Schnittstelle: %s (Linux-Zustand: %s)", sock, "von der Robotersoftware" if source == "api"
                     else P.LIFECYCLE[bridge.linux_state])
    if a.poweroff_on_request:
        threading.Thread(target=poweroff_watch, args=(bridge, api, a), daemon=True).start()
    host, port = a.http.rsplit(":", 1)
    server = web.ServiceServer((host, int(port)), bridge, a.password_file.read_text().strip())
    threading.Thread(target=end_with_bridge, args=(bridge, server), daemon=True).start()
    server.allow_linux_override = a.sim and source == "fixed"
    logging.info("Service-Seite: http://%s:%s/  (%s)", host, port, "Dummy" if a.dummy else "Simulation" if a.sim else f"CAN {a.can}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if api:
            api.close()
        bridge.stop()
        lock and lock.close()
    if bridge.dead:
        sys.exit(f"Verbindung zur PMU beendet: {bridge.dead}")          # systemd starts the service again


def sender_lock(a):
    if not a.can:
        return None                                    # simulation: the UDP port allows only one program anyway
    try:
        return SenderLock(a.can)
    except RuntimeError as e:
        sys.exit(str(e))


def end_with_bridge(bridge, server):
    while bridge.running and not bridge.dead:
        time.sleep(0.5)
    server.shutdown()


def default_socket():
    """/run/homemy/pmu.sock under systemd (RuntimeDirectory=homemy), else the user's runtime directory."""
    if os.path.isdir("/run/homemy") and os.access("/run/homemy", os.W_OK):
        return "/run/homemy/pmu.sock"
    run = os.environ.get("XDG_RUNTIME_DIR")
    return os.path.join(run, "homemy-pmu.sock") if run and os.path.isdir(run) else ""


def poweroff_watch(bridge, api, a):
    """Shut Linux down when the PMU asks for it, unless the robot software took the shutdown over."""
    seen = None
    while True:
        time.sleep(0.5)
        st = bridge.status
        pending = bool(st) and "Herunterfahren angefordert" in st["requests"]
        if not pending:
            seen = None
            continue
        seen = seen or time.monotonic()
        taken = api is not None and api.takeover_time and time.monotonic() - api.takeover_time < TAKEOVER_S
        if time.monotonic() - seen >= a.poweroff_delay and not taken:
            logging.warning("PMU bittet um Herunterfahren: %s", a.poweroff_command)
            subprocess.run(shlex.split(a.poweroff_command), check=False)
            return


def poweroff_ready(a):
    """Last step of a Linux poweroff: tell the PMU that Linux is down (it switches off a few seconds later)."""
    if bool(a.sim) == bool(a.can):
        sys.exit("poweroff-ready braucht genau eines von --sim oder --can")
    transport = UdpTransport(a.sim_port, a.local_port) if a.sim else SocketCanTransport(a.can)
    bridge = PmuBridge(transport, send_heartbeat=False).start()
    try:
        ok = True
        for name in ("SHUTDOWN_REQUEST", "POWEROFF_READY"):
            try:
                r = bridge.command(name, source="poweroff")
                ok = ok and r["result"] in (0, 1)
                print(f"{name}: {r['result_text']}")
            except TimeoutError as e:
                print(f"{name}: {e}")
                ok = False
        if not ok:
            sys.exit(1)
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
    lock = sender_lock(a)
    transport = UdpTransport(a.sim_port, a.local_port) if a.sim else SocketCanTransport(a.can)
    bridge = PmuBridge(transport, linux_state=a.linux_state or ("READY" if a.sim else "SELF_TEST")).start()
    try:
        end = time.monotonic() + 5
        while bridge.status is None and time.monotonic() < end:
            time.sleep(0.1)
        if bridge.status is None:
            sys.exit("PMU antwortet nicht")
        while bridge.status["motion_state"] != 0 and time.monotonic() < end:
            time.sleep(0.1)
        if bridge.status["motion_state"] != 0:
            sys.exit("Antriebe sind nicht gesperrt: erst geordnet stoppen")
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
        lock and lock.close()


if __name__ == "__main__":
    main()
