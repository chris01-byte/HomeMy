"""Local interface for the robot software on the same computer (contracts/ros/pmu-linux.md).

Unix socket, one JSON object per line in both directions. The socket file has mode 0660 in a directory that only the
service account and its group can open; there is no further login. Requests:

  {"op": "lifecycle", "state": "READY", "flags": ["MOTION_IDLE", "ARMS_PARKED"]}   at least every 0.2 s
  {"op": "command", "id": 7, "command": "MOTION_STOP_NOW", "source": "ros"}      -> {"op": "reply", "id": 7, ...}
  {"op": "subscribe"}                                    -> {"op": "status", ...} every 0.2 s, {"op": "event", ...}
  {"op": "shutdown_takeover"}       the robot software handles the PMU shutdown request itself (no automatic poweroff)
"""
import json
import logging
import os
import socketserver
import stat
import threading
import time

from . import protocol as P

log = logging.getLogger("pmu-service")
# Commands the robot software may send. Calibration, restart, update confirmation and POWEROFF_READY stay with the
# service page, the update procedure and the poweroff unit.
API_COMMANDS = ("MOTION_ENABLE", "MOTION_STOP_PLANNED", "MOTION_STOP_NOW", "FAULT_ACKNOWLEDGE", "SHUTDOWN_REQUEST",
                "LED_TEST")
MAX_LINE = 4096


class ApiServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path, bridge):
        if os.path.exists(path) and stat.S_ISSOCK(os.stat(path).st_mode):
            os.unlink(path)                                   # left over from an earlier run
        super().__init__(path, Handler)
        os.chmod(path, 0o660)
        self.path = path
        self.bridge = bridge
        self.takeover_time = 0.0

    def close(self):
        self.shutdown()
        self.server_close()
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        b = self.server.bridge
        lock = threading.Lock()
        stop = threading.Event()

        def send(obj):
            data = (json.dumps(obj, ensure_ascii=False) + "\n").encode()
            with lock:
                self.wfile.write(data)
                self.wfile.flush()

        def push():
            seen = max((e["n"] for e in b.snapshot()["events"]), default=0)
            try:
                while not stop.wait(0.2):
                    snap = b.snapshot()
                    for e in sorted((e for e in snap.pop("events") if e["n"] > seen), key=lambda e: e["n"]):
                        send(dict(e, op="event"))
                        seen = e["n"]
                    send(dict(snap, op="status"))
            except OSError:
                stop.set()

        pusher = None
        try:
            while not stop.is_set():
                raw = self.rfile.readline(MAX_LINE)
                if not raw:
                    break
                msg = None
                try:
                    msg = json.loads(raw)
                    op, rid = msg.get("op"), msg.get("id")
                    if op == "lifecycle":
                        b.api_lifecycle(str(msg["state"]), [str(f) for f in msg.get("flags", [])])
                    elif op == "command":
                        name = str(msg["command"])
                        if name not in API_COMMANDS:
                            raise ValueError(f"Befehl {name} ist über diese Schnittstelle nicht erlaubt")
                        args = bytes(int(a) & 255 for a in msg.get("args", [])[:6])
                        try:
                            r = b.command(name, args, source=str(msg.get("source", "lokal"))[:40])
                            send({"op": "reply", "id": rid, "ok": True, "result": r})
                        except TimeoutError as e:
                            send({"op": "reply", "id": rid, "ok": False, "error": str(e)})
                    elif op == "subscribe":
                        if pusher is None:
                            pusher = threading.Thread(target=push, daemon=True)
                            pusher.start()
                    elif op == "shutdown_takeover":
                        self.server.takeover_time = time.monotonic()
                    else:
                        raise ValueError(f"unbekannte Operation {op}")
                except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
                    send({"op": "error", "id": msg.get("id") if isinstance(msg, dict) else None, "error": str(e)})
        except OSError:
            pass
        finally:
            stop.set()
