"""Client of the PMU service's local interface (src/homemy_pmu_service/homemy_pmu_service/local_api.py).

Plain Python, no ROS: one connection, a reader thread, request/reply by id, reconnect after a lost connection. Begins with
``start``: from then on ``on_message`` is called from the reader thread.
"""
import itertools
import json
import socket
import threading
import time
import traceback


class ApiClient:
    def __init__(self, path, on_message=None):
        self.path = path
        self.on_message = on_message
        self.sock = None
        self.lock = threading.Lock()
        self.replies = {}
        self.cv = threading.Condition()
        self.ids = itertools.count(1)
        self.running = True

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        return self

    @property
    def connected(self):
        return self.sock is not None

    def _run(self):
        while self.running:
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(self.path)
            except OSError:
                time.sleep(0.5)
                continue
            with self.lock:
                self.sock = s
            self._send_raw({"op": "subscribe"})
            try:
                for raw in s.makefile("rb"):
                    msg = json.loads(raw)
                    if msg.get("op") in ("reply", "error") and msg.get("id") is not None:
                        with self.cv:
                            self.replies[msg["id"]] = msg
                            self.cv.notify_all()
                    elif self.on_message:
                        self.on_message(msg)
            except (OSError, ValueError):
                pass
            except Exception:                                  # in on_message: show it and connect again, never fall silent for good
                traceback.print_exc()
                time.sleep(0.5)
            with self.lock:
                self.sock = None
            s.close()

    def _send_raw(self, msg):
        data = (json.dumps(msg) + "\n").encode()
        with self.lock:
            if self.sock is None:
                return False
            try:
                self.sock.sendall(data)
                return True
            except OSError:
                return False

    def lifecycle(self, state, flags):
        return self._send_raw({"op": "lifecycle", "state": state, "flags": list(flags)})

    def arms_free(self, free):
        return self._send_raw({"op": "arms_free", "free": free})

    def motors_had_no_power(self):
        return self._send_raw({"op": "motors_had_no_power"})

    def shutdown_takeover(self):
        return self._send_raw({"op": "shutdown_takeover"})

    def command(self, name, source="ros", timeout=2.0):
        """Returns the reply dict ({"ok": ..., "result": ...} or {"op": "error", ...}); raises TimeoutError."""
        rid = next(self.ids)
        if not self._send_raw({"op": "command", "id": rid, "command": name, "source": source}):
            raise TimeoutError("PMU-Dienst nicht verbunden")
        end = time.monotonic() + timeout
        with self.cv:
            while rid not in self.replies:
                left = end - time.monotonic()
                if left <= 0:
                    raise TimeoutError("PMU-Dienst antwortet nicht")
                self.cv.wait(left)
            return self.replies.pop(rid)

    def close(self):
        self.running = False
        with self.lock:
            if self.sock:
                try:
                    self.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
