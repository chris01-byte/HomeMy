"""Local interface for the robot software on the same computer (contracts/ros/pmu-linux.md).

Unix socket, one JSON object per line in both directions. The socket file has mode 0660 in a directory that only the
service account and its group can open; there is no further login. Requests:

  {"op": "lifecycle", "state": "READY", "flags": ["MOTION_IDLE", "ARMS_PARKED"]}   at least every 0.2 s
  {"op": "arms_free", "free": true}    from the arms at least every 0.5 s (contracts/hardware/pmu-arms-hold.md)
  {"op": "motors_had_no_power"}        only with the dummy: the drive has noticed the emergency-stop switch
  {"op": "command", "id": 7, "command": "MOTION_STOP_NOW", "source": "ros"}      -> {"op": "reply", "id": 7, ...}
  {"op": "subscribe"}                                    -> {"op": "status", ...} every 0.2 s and when hold or drive_power changes, {"op": "event", ...}
  {"op": "shutdown_takeover"}       the robot software handles the PMU shutdown request itself; repeat every 2 s

The first connection that reports a lifecycle state keeps this role until it closes. Commands of one connection are
carried out in order by a thread of their own, so that a command waiting for its reply does not hold up the lifecycle
messages that follow it.
"""
import json
import logging
import os
import queue
import socket
import socketserver
import stat
import threading
import time


log = logging.getLogger("pmu-service")
# Commands the robot software may send. Calibration, restart, update confirmation and POWEROFF_READY stay with the
# service page, the update procedure and the poweroff unit.
API_COMMANDS = ("MOTION_ENABLE", "MOTION_STOP_PLANNED", "MOTION_STOP_NOW", "DRIVE_STOP_NOW", "FAULT_ACKNOWLEDGE",
                "SHUTDOWN_REQUEST", "LED_TEST")
MAX_LINE = 4096


def answers(path):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        s.connect(path)
        return True
    except OSError:
        return False
    finally:
        s.close()


class ApiServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path, bridge):
        if os.path.exists(path) and stat.S_ISSOCK(os.stat(path).st_mode):
            if answers(path):
                raise RuntimeError(f"An {path} antwortet schon ein Dienst")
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
            seen, news = max((e["n"] for e in b.snapshot()["events"]), default=0), None
            try:
                while not stop.is_set():
                    news = b.wait_news(news, 0.2)
                    snap = b.snapshot()
                    for e in sorted((e for e in snap.pop("events") if e["n"] > seen), key=lambda e: e["n"]):
                        send(dict(e, op="event"))
                        seen = e["n"]
                    send(dict(snap, op="status"))
            except OSError:
                stop.set()

        commands = queue.Queue(maxsize=20)

        def run_commands():
            """In order: a stop sent after an enable must not overtake it, nor the other way round."""
            while True:
                item = commands.get()
                if item is None:
                    return
                rid, name, args, source = item
                try:
                    r = {"op": "reply", "id": rid, "ok": True, "result": b.command(name, args, source=source)}
                except (TimeoutError, RuntimeError) as e:
                    r = {"op": "reply", "id": rid, "ok": False, "error": str(e)}
                try:
                    send(r)
                except (OSError, ValueError):
                    return

        threading.Thread(target=run_commands, daemon=True).start()
        pusher = None
        try:
            while not stop.is_set():
                raw = self.rfile.readline(MAX_LINE)
                if not raw:
                    break
                msg = None
                try:
                    msg = json.loads(raw)
                    if not isinstance(msg, dict):
                        raise ValueError("eine Zeile ist ein JSON-Objekt")
                    op, rid = msg.get("op"), msg.get("id")
                    if op == "lifecycle":
                        b.claim_reporter(self)
                        b.api_lifecycle(str(msg["state"]), [str(f) for f in msg.get("flags", [])])
                    elif op == "arms_free":
                        b.claim_reporter(self)
                        b.api_arms_free(msg["free"])
                    elif op == "motors_had_no_power":
                        b.api_motors_had_no_power()
                    elif op == "command":
                        name = str(msg["command"])
                        if name not in API_COMMANDS:
                            raise ValueError(f"Befehl {name} ist über diese Schnittstelle nicht erlaubt")
                        args = bytes(int(a) & 255 for a in msg.get("args", [])[:6])
                        try:
                            commands.put_nowait((rid, name, args, str(msg.get("source", "lokal"))[:40]))
                        except queue.Full:
                            raise ValueError("zu viele Befehle warten") from None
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
            b.release_reporter(self)
            commands.put(None)
