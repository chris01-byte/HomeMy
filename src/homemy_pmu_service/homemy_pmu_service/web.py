"""Service page: HTTP server with login, JSON API and a live stream (Server-Sent Events). Standard library only.

The page is meant for the robot's local network. It requires a password (PBKDF2 hash in a local file that is never
committed). Every change is logged on the Linux side with the client address; the PMU logs it as well.
"""
import hashlib
import hmac
import json
import logging
import mimetypes
import secrets
import threading
import time
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import protocol as P

STATIC = Path(__file__).resolve().parent / "static"
MAX_IMAGE = 2 * 1024 * 1024                     # size of one program area of the PMU
STOP_COMMANDS = ("MOTION_STOP_NOW", "MOTION_STOP_PLANNED", "DRIVE_STOP_NOW")
log = logging.getLogger("pmu-service")


def hash_password(password, iterations=200000):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def check_password(password, stored):
    try:
        algo, iterations, salt, digest = stored.strip().split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    calc = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
    return hmac.compare_digest(calc.hex(), digest)


class ServiceServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, bridge, password_hash):
        super().__init__(address, Handler)
        self.bridge = bridge
        self.password_hash = password_hash
        self.sessions = {}
        self.known = {}                          # sessions that were valid once since the start: may still look and stop
        self.allow_linux_override = False


class Handler(BaseHTTPRequestHandler):
    server_version = "HomeMyPMU/0.1"

    def log_message(self, fmt, *args):
        log.debug("%s %s", self.client_address[0], fmt % args)

    # ---- helpers -------------------------------------------------------------------------------------------
    def _json(self, obj, status=HTTPStatus.OK, headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _file(self, data, ctype, name):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _recordings(self, path, b):
        """GET /api/recordings, /api/recordings/<slot>, /api/recordings/<slot>.csv, /api/recordings/<slot>.bin"""
        rest = path[len("/api/recordings"):].strip("/")
        try:
            if not rest:
                return self._json({"recordings": b.list_recordings()})
            slot_text, _, ext = rest.partition(".")
            slot = int(slot_text)
            if not 0 <= slot < 256 or ext not in ("", "csv", "bin"):
                raise ValueError
            if ext == "bin":
                return self._file(b.read_recording_image(slot), "application/octet-stream", f"pmu-aufzeichnung-{slot}.bin")
            rec = b.read_recording(slot)
            if ext == "csv":
                return self._file(P.recording_csv(rec).encode("utf-8-sig"), "text/csv; charset=utf-8",
                                  f"pmu-aufzeichnung-{rec['seq']}.csv")
            return self._json(rec)
        except ValueError:
            return self._json({"error": "ungültige Aufzeichnung"}, HTTPStatus.BAD_REQUEST)
        except (TimeoutError, RuntimeError) as e:
            return self._json({"error": str(e)}, HTTPStatus.GATEWAY_TIMEOUT)

    def _token(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c["pmu_session"].value if "pmu_session" in c else None

    def _was_logged_in(self):
        """An expired login still shows the state and stops: nobody types a password before a stop."""
        return self._token() in self.server.known

    def _session(self):
        token = self._token()
        expiry = self.server.sessions.get(token)
        if token and expiry and expiry > time.time():
            self.server.sessions[token] = time.time() + 8 * 3600
            return token
        return None

    def _body(self):
        n = int(self.headers.get("Content-Length", "0") or 0)
        if n > 10000:
            raise ValueError("zu groß")
        return json.loads(self.rfile.read(n) or b"{}")

    # ---- GET -------------------------------------------------------------------------------------------------
    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html") or path.startswith("/static/"):
            name = "index.html" if path in ("/", "/index.html") else path[len("/static/"):]
            f = (STATIC / name).resolve()
            if STATIC not in f.parents or not f.is_file():
                return self._json({"error": "nicht gefunden"}, HTTPStatus.NOT_FOUND)
            data = f.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", (mimetypes.guess_type(f.name)[0] or "text/plain") + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
            self.end_headers()
            self.wfile.write(data)
            return
        b = self.server.bridge
        valid = bool(self._session())
        if not valid and not (path in ("/api/state", "/api/stream") and self._was_logged_in()):
            return self._json({"error": "Anmeldung nötig"}, HTTPStatus.UNAUTHORIZED)
        if path == "/api/state":
            return self._json(dict(b.snapshot(), login=valid))
        if path == "/api/params":
            try:
                return self._json({"params": b.read_all_params(), "contract_crc": b.table_crc,
                                   "pmu_crc": b.pmu_table_crc()})
            except TimeoutError as e:
                return self._json({"error": str(e)}, HTTPStatus.GATEWAY_TIMEOUT)
        if path == "/api/log":
            try:
                count = min(2048, max(1, int(self.path.partition("count=")[2] or 200)))
                return self._json({"entries": b.read_log(count)})
            except (TimeoutError, RuntimeError) as e:
                return self._json({"error": str(e)}, HTTPStatus.GATEWAY_TIMEOUT)
        if path == "/api/recordings" or path.startswith("/api/recordings/"):
            return self._recordings(path, b)
        if path == "/api/trend":
            try:
                count = min(32768, max(1, int(self.path.partition("count=")[2] or 500)))
                return self._json(b.read_trend(count))
            except (TimeoutError, RuntimeError) as e:
                return self._json({"error": str(e)}, HTTPStatus.GATEWAY_TIMEOUT)
        if path == "/api/update":
            try:
                version = P.version_text(b.param("READ", 0x0001)["value"])
            except TimeoutError:
                version = None
            return self._json({"update": b.update_state, "firmware_version": version})
        if path == "/api/stream":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                while True:
                    data = json.dumps(dict(b.snapshot(), login=bool(self._session())), ensure_ascii=False)
                    self.wfile.write(f"data: {data}\n\n".encode())
                    self.wfile.flush()
                    time.sleep(0.25)
            except (BrokenPipeError, ConnectionResetError):
                return
        return self._json({"error": "nicht gefunden"}, HTTPStatus.NOT_FOUND)

    # ---- firmware update ---------------------------------------------------------------------------------------
    def _update(self):
        if not self._session():
            return self._json({"error": "Anmeldung nötig"}, HTTPStatus.UNAUTHORIZED)
        n = int(self.headers.get("Content-Length", "0") or 0)
        if n <= 0 or n > MAX_IMAGE:
            return self._json({"error": "Programmdatei fehlt oder ist zu groß"}, HTTPStatus.BAD_REQUEST)
        image = self.rfile.read(n)
        b = self.server.bridge
        try:
            text = self.headers.get("X-PMU-Version", "").strip()
            version = P.parse_version(text) if text else P.image_version(image)
        except ValueError:
            return self._json({"error": "Version im Format 1.2.3 angeben"}, HTTPStatus.BAD_REQUEST)
        if version is None:
            return self._json({"error": "Version nicht im Programm gefunden; bitte angeben"}, HTTPStatus.BAD_REQUEST)
        if b.update_state["state"] == "running":
            return self._json({"error": "Ein Update läuft bereits"}, HTTPStatus.CONFLICT)
        if image[:1] != b"\xe9":
            return self._json({"error": "Das ist kein ESP32-Programm"}, HTTPStatus.BAD_REQUEST)
        log.info("%s: Firmware-Update auf %s gestartet (%d Byte)", self.client_address[0], P.version_text(version), n)
        b.update_state = {"state": "running", "step": "Start", "progress": 0.0, "message": "",
                          "version": P.version_text(version)}

        def run():
            try:
                b.update_firmware(image, version)
                log.info("Firmware-Update auf %s bestätigt", P.version_text(version))
            except Exception as e:                            # reported on the page through update_state
                log.warning("Firmware-Update fehlgeschlagen: %s", e)
                if b.update_state["state"] == "running":
                    b.update_state = dict(b.update_state, state="failed", step="abgebrochen", message=str(e))
        threading.Thread(target=run, daemon=True).start()
        return self._json({"ok": True, "version": P.version_text(version)})

    # ---- POST ------------------------------------------------------------------------------------------------
    def do_POST(self):
        path = self.path.split("?")[0]
        if self.headers.get("X-PMU-Request") != "1":
            return self._json({"error": "Anfrage abgelehnt"}, HTTPStatus.FORBIDDEN)
        if path == "/api/update":
            return self._update()
        try:
            body = self._body()
        except (ValueError, json.JSONDecodeError):
            return self._json({"error": "ungültige Anfrage"}, HTTPStatus.BAD_REQUEST)
        if path == "/api/login":
            time.sleep(0.3)                              # slows down guessing
            if not check_password(str(body.get("password", "")), self.server.password_hash):
                log.warning("Anmeldung fehlgeschlagen von %s", self.client_address[0])
                return self._json({"error": "Passwort falsch"}, HTTPStatus.UNAUTHORIZED)
            token = secrets.token_urlsafe(32)
            now = time.time()
            for old in [k for k, v in self.server.sessions.items() if v < now]:
                self.server.sessions.pop(old, None)
            self.server.sessions[token] = now + 8 * 3600
            self.server.known[token] = now
            while len(self.server.known) > 200:
                self.server.known.pop(next(iter(self.server.known)))
            log.info("Anmeldung von %s", self.client_address[0])
            return self._json({"ok": True}, headers={
                "Set-Cookie": f"pmu_session={token}; HttpOnly; SameSite=Strict; Path=/"})
        stop = path == "/api/command" and isinstance(body, dict) and body.get("command") in STOP_COMMANDS
        if not self._session() and not (stop and self._was_logged_in()):
            return self._json({"error": "Anmeldung nötig"}, HTTPStatus.UNAUTHORIZED)
        b = self.server.bridge
        who = self.client_address[0]
        try:
            if path == "/api/param":
                pid, value = int(body["id"]), int(body["value"])
                r = b.write_param(pid, value)
                log.info("%s: Einstellung 0x%04X = %d -> %s", who, pid, value, r["status_text"])
                return self._json(r)
            if path in ("/api/params/save", "/api/params/revert", "/api/params/restore"):
                op = {"save": "SAVE_ALL", "revert": "REVERT_ALL", "restore": "RESTORE_START"}[path.rsplit("/", 1)[1]]
                b.check_table()
                r = b.param(op)
                log.info("%s: %s -> %s", who, op, r["status_text"])
                return self._json(r)
            if path == "/api/command":
                name = str(body["command"])
                if name not in P.COMMANDS:
                    return self._json({"error": "unbekannter Befehl"}, HTTPStatus.BAD_REQUEST)
                args = bytes(int(a) & 255 for a in body.get("args", [])[:6])
                r = b.command(name, args, source=f"Service-Seite {who}")
                log.info("%s: Befehl %s -> %s", who, name, r["result_text"])
                return self._json(r)
            if path == "/api/linux":
                if not self.server.allow_linux_override:
                    return self._json({"error": "nur in der Simulation"}, HTTPStatus.FORBIDDEN)
                b.set_linux(body.get("state"), body.get("flags"), body.get("park"))
                return self._json({"ok": True})
            if path == "/api/sim":
                if b.t.sim_control_target is None:
                    return self._json({"error": "keine Simulation"}, HTTPStatus.FORBIDDEN)
                return self._json({"reply": b.t.sim_control(str(body.get("cmd", ""))[:100])})
        except TimeoutError as e:
            return self._json({"error": str(e)}, HTTPStatus.GATEWAY_TIMEOUT)
        except (KeyError, ValueError) as e:
            return self._json({"error": f"ungültig: {e}"}, HTTPStatus.BAD_REQUEST)
        except RuntimeError as e:
            return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        return self._json({"error": "nicht gefunden"}, HTTPStatus.NOT_FOUND)
