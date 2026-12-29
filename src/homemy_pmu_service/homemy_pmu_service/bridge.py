"""Connection to the PMU: transports, heartbeat, state model, commands and parameter access.

On Linux only this process sends the Linux -> PMU messages (contracts/hardware/pmu-can-interface.md, "Security").
"""
import collections
import contextlib
import hashlib
import logging
import os
import queue
import socket
import struct
import threading
import time

from . import protocol as P

log = logging.getLogger("pmu-service")
API_STALE_S = 0.5            # lifecycle state from the robot software older than this counts as missing
SIM_PARK_S = 4.0             # simulation: laying down the arms takes this long
REPORTER_GAP_S = 1.0         # after the reporting program has gone: silent at least this long before another may report
# The robot software falls silent while motion is enabled: the arms are laid down before the heartbeat says FAULT, which locks
# at once (owner decision 2026-12-24, contracts/ros/pmu-linux.md).
SILENT = "SILENT"            # reported by pmu_bridge: it lives, but the lifecycle manager has said nothing for 0.5 s
ARMS_FIRST_S = 32.0          # the PMU itself ends the stop after arms_park_max_ms (20 s, at most 30 s); this only if it does not
BRIDGE_BACK_S = 4.0          # without pmu_bridge nobody hears "lay down the arms": time for systemd to start it again
PMU_GAP_S = 1.0              # a status after a longer silence: the PMU may have started again or logged something unheard
LOOP_OPEN_S = 1.0            # dummy: so long the emergency-stop loop counts as open after an emergency stop nobody has told it
ARMS_FREE_S = 0.5            # "arms free" (contracts/hardware/pmu-arms-hold.md) older than this counts as "not free"
PERMIT_LOOP, PARAM_SET_INVALID = 5, 11         # inhibit bits and motion states (contracts/hardware/pmu-can-interface.md)
LOCKED, ENABLED, STOPPING_PLANNED, ARMS_ONLY = 0, 3, 4, 6
READY_STATES = [P.LIFECYCLE.index(s) for s in ("READY", "READY_LIMITED", "OPERATING")]
START_STATES = [P.LIFECYCLE.index(s) for s in ("BOOTING", "SELF_TEST")]


class SenderLock:
    """Only one program may send to the PMU. An abstract Unix socket per CAN interface: the kernel gives the name to
    one process and frees it when that process ends, however it ends."""

    def __init__(self, interface):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        try:
            self.s.bind(f"\0homemy-pmu-sender-{interface}")
        except OSError:
            self.s.close()
            raise RuntimeError(f"An {interface} sendet schon ein anderes Programm an die PMU "
                               "(zum Beispiel der Dienst homemy-pmu); erst beenden") from None

    def close(self):
        self.s.close()


class UdpTransport:
    """CAN frames as UDP datagrams to the simulated PMU (firmware/pmu-esp32/sim)."""

    def __init__(self, pmu_port=47010, local_port=47011, host="127.0.0.1"):
        self.rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.rx.bind((host, local_port))
        self.rx.settimeout(0.05)
        self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.target = (host, pmu_port)
        self.sim_control_target = (host, pmu_port + 2)

    def send(self, can_id, data):
        self.tx.sendto(struct.pack("<HB", can_id, 8) + bytes(data), self.target)

    def recv(self):
        try:
            m = self.rx.recv(64)
        except socket.timeout:
            return None
        if len(m) != 11 or m[2] != 8:
            return None
        return m[0] | m[1] << 8, m[3:11]

    def sim_control(self, command, timeout=0.5):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        try:
            s.sendto(command.encode(), self.sim_control_target)
            return s.recv(512).decode()
        finally:
            s.close()

    def close(self):
        self.rx.close()
        self.tx.close()


class SocketCanTransport:
    """Linux SocketCAN (isolated USB-CAN adapter). Receives only standard frames 0x300-0x33F."""

    FRAME = struct.Struct("=IB3x8s")

    def __init__(self, interface="can0"):
        self.s = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        flt = struct.pack("=II", 0x300, 0x7C0 | socket.CAN_EFF_FLAG | socket.CAN_RTR_FLAG)
        self.s.setsockopt(socket.SOL_CAN_RAW, socket.CAN_RAW_FILTER, flt)
        self.s.bind((interface,))
        self.s.settimeout(0.05)
        self.sim_control_target = None

    def send(self, can_id, data):
        self.s.send(self.FRAME.pack(can_id, 8, bytes(data)))

    def recv(self):
        try:
            can_id, dlc, data = self.FRAME.unpack(self.s.recv(16))
        except socket.timeout:
            return None
        return (can_id, data) if dlc == 8 else None

    def sim_control(self, command, timeout=0.5):
        raise RuntimeError("no simulation on a real bus")

    def close(self):
        self.s.close()


class PmuBridge:
    def __init__(self, transport, linux_state="READY", send_heartbeat=True, linux_source="fixed", dummy=False):
        """linux_source "fixed": the heartbeat carries linux_state (bench, simulation) and, on a real bus, no flags:
        only the robot software knows whether the arms are parked. "api": it carries the state the robot software
        reports over the local interface; before the first report SELF_TEST, after a report older than API_STALE_S
        FAULT, with motion enabled only once the arms are down (contracts/ros/pmu-linux.md).
        dummy: the simulated PMU stands in for the board on a real robot (docs/runbooks/pmu-dummy.md)."""
        self.t, self.dummy = transport, dummy
        self.linux_source = linux_source
        self.api_state, self.api_flags, self.api_time, self.api_seen = P.LIFECYCLE.index("SELF_TEST"), 0, 0.0, False
        self.api_reporter, self.api_free_from = None, 0.0
        self.api_closed = False                            # the connection of the reporting program has ended
        self.bridge_back_s = BRIDGE_BACK_S
        self.ready_state, self.arms_since, self.stop_sent = READY_STATES[0], None, float("-inf")
        self.arms_free, self.arms_free_at = False, float("-inf")       # contracts/hardware/pmu-arms-hold.md
        self.hold, self.hold_at = None, float("-inf")      # last HOLD_STATUS: do the arms keep their power, have the wheels any?
        self.news = 0                                      # counts its changes
        self.hb_now = threading.Event()                    # send the next heartbeat at once
        self.link_error, self.dead = None, None
        self.last_enable = None
        self.event_counter = 0
        self.params, self.events_table, self.table_crc = P.load_tables()
        self.lock = threading.Lock()
        self.cv = threading.Condition(self.lock)
        self.linux_state = P.LIFECYCLE.index(linux_state)
        simulated = transport.sim_control_target is not None
        self.hb_flags = P.HB_FLAGS["MOTION_IDLE"] | P.HB_FLAGS["ARMS_PARKED"] if simulated else 0
        self.sim_park_s = SIM_PARK_S if simulated else None      # None: nobody lays down the arms
        self.sim_park_since = None
        self.send_heartbeat = send_heartbeat
        self.status = None
        self.estop_seq = None                  # see follow_emergency_stops
        self.estop_unread = threading.Event()
        self.estop_read_to = 0
        self.status_at = 0.0
        self.meas = {}
        self.io = None
        self.last_rx = {}
        self.events = collections.deque(maxlen=300)
        self.replies = {}
        self.hb_counter = 0
        self.cmd_seq = 0
        self.param_seq = 0
        self.rx_frames = 0
        self.running = False
        self.req_lock = threading.RLock()      # one request at a time; sequence numbers stay unique
        self.bulk_lock = threading.Lock()      # one ISO-TP request at a time (contract)
        self.tp_frames = queue.Queue()
        self.update_state = {"state": "idle", "step": "", "progress": 0.0, "message": ""}

    # ---- threads -----------------------------------------------------------------------------------------
    def start(self):
        self.running = True
        for target in (self._rx_loop, self._tx_loop):
            threading.Thread(target=self._guard, args=(target,), daemon=True).start()
        return self

    def _guard(self, target):
        """Without these threads there is no heartbeat: if one ends by an error, the process has to end as well, so
        that systemd starts it again (watched by __main__)."""
        try:
            target()
        except Exception as e:
            log.exception("Faden %s beendet", target.__name__)
            self.dead = e

    def _send(self, can_id, data):
        """Sends one frame. A disturbed bus (cable off, bus-off, full queue) must not end the heartbeat: the frame is
        dropped, shown and never sent later."""
        try:
            self.t.send(can_id, data)
        except OSError as e:
            self._link(f"Senden gestört: {e.strerror or e}")
            return False
        self._link(None)
        return True

    def _link(self, error):
        if error != self.link_error:
            self.link_error = error
            log.warning("CAN: %s", error) if error else log.info("CAN: Senden geht wieder")

    def stop(self):
        self.running = False
        time.sleep(0.15)
        self.t.close()

    def _tx_loop(self):
        next_time = 0.0
        while self.running:
            if self.send_heartbeat:
                self._send(P.ID_HEARTBEAT, self._next_heartbeat())
            if time.monotonic() >= next_time:
                self._send(P.ID_TIME_SYNC, P.encode_time(int(time.time() * 1000)))
                next_time = time.monotonic() + 1.0
            self.hb_now.wait(0.1)
            self.hb_now.clear()

    def _rx_loop(self):
        decoders = {P.ID_MEAS_BATTERY: P.decode_meas_battery, P.ID_MEAS_BUSES: P.decode_meas_buses,
                    P.ID_MEAS_TEMPERATURES: P.decode_meas_temperatures, P.ID_MEAS_ENERGY: P.decode_meas_energy}
        while self.running:
            try:
                frame = self.t.recv()
            except OSError as e:                           # interface down: wait for it to come back
                if not self.running:
                    return
                self._link(f"Empfang gestört: {e.strerror or e}")
                time.sleep(0.2)
                continue
            if frame is None:
                continue
            can_id, d = frame
            now = time.time()
            with self.cv:
                self.rx_frames += 1
                self.last_rx[can_id] = now
                if can_id == P.ID_STATUS:
                    before, self.status = self.status, P.decode_status(d)
                    if (before is None or time.monotonic() - self.status_at > PMU_GAP_S
                            or PERMIT_LOOP in self.status["inhibit_bits"] and PERMIT_LOOP not in before["inhibit_bits"]
                            or self.status["motion_state"] == LOCKED != before["motion_state"]):
                        self._estop_unknown()
                    self.status_at = time.monotonic()
                elif can_id == P.ID_HOLD_STATUS:
                    self._hold_status(P.decode_hold_status(d))
                elif can_id in decoders:
                    self.meas.update(decoders[can_id](d))
                elif can_id == P.ID_MEAS_IO:
                    self.io = P.decode_meas_io(d)
                elif can_id == P.ID_EVENT:
                    e = P.decode_event(d)
                    meta = self.events_table.get(e["code"], {})
                    if meta.get("name") == "BUTTON_FORCED_OFF":      # the supply ends within seconds: write out files
                        threading.Thread(target=os.sync, daemon=True).start()
                    if meta.get("name") in ("PERMIT_LOOP_OPEN", "POWER_ON"):
                        self._estop_unknown()
                    self.event_counter += 1
                    self.events.appendleft(dict(e, time=now, n=self.event_counter, name=meta.get("name", hex(e["code"])),
                                                text=meta.get("bezeichnung", ""),
                                                severity_text=P.SEVERITY_DE[min(e["severity"], 4)]))
                elif can_id == P.ID_ISOTP_RESPONSE:
                    self.tp_frames.put(bytes(d))
                elif can_id in (P.ID_COMMAND_REPLY, P.ID_PARAM_REPLY):
                    self.replies[can_id] = bytes(d)
                    self.cv.notify_all()

    # ---- power without the computer (contracts/hardware/pmu-arms-hold.md) -----------------------------------------
    def _hold_status(self, status):
        """Caller holds self.lock."""
        now = time.monotonic()
        before = self._power(now)
        self.hold, self.hold_at = status, now
        self.meas["drive_v"] = status["drive_v"]
        after = self._power(now)
        if after != before:
            if "holding" in (after[0], before[0]):
                log.warning("Rechner war stumm oder nicht bereit: Räder und Lift sind aus, die PMU hält die Arme"
                            if after[0] == "holding" else "PMU hält die Arme nicht mehr")
            self.news += 1
            self.cv.notify_all()

    def _power(self, now):
        """(hold, drive_power) of /pmu/status, both empty if not known. Caller holds self.lock."""
        if self.hold is None or now - self.hold_at > PMU_GAP_S:
            return "", ""
        return P.HOLD_STATE[self.hold["hold"]], self.hold["drive_power"]

    def api_arms_free(self, free):
        """The arms report whether each of them stands in a planned pose with clearance or is on its way there."""
        if type(free) is not bool:
            raise ValueError("arms_free braucht free (true oder false)")
        with self.lock:
            before = self._arms_are_free()
            self.arms_free, self.arms_free_at = free, time.monotonic()
            if self._arms_are_free() != before:
                self.hb_now.set()

    def _arms_are_free(self):
        """A report counts for 0.5 s. Its age ends with the last word of pmu_bridge: if everything falls silent at once, the arms
        are where they were, and the PMU has to know that when it hears of the silence."""
        return self.arms_free and min(time.monotonic(), self.api_time) - self.arms_free_at <= ARMS_FREE_S

    def wait_news(self, seen, timeout):
        """Waits until the power has changed that somebody acts on; returns the number of the change."""
        with self.cv:
            self.cv.wait_for(lambda: self.news != seen, timeout)
            return self.news

    # ---- the dummy on a real robot (docs/runbooks/pmu-dummy.md) ------------------------------------------------
    def commission(self):
        """A new PMU stays locked until a person has looked at its settings and saved them. The dummy protects nothing, so there is
        nothing to look at."""
        threading.Thread(target=self._guard, args=(self._commission_loop,), daemon=True).start()

    def _commission_loop(self):
        while self.running:
            time.sleep(0.5)
            if self.status is None or PARAM_SET_INVALID not in self.status["inhibit_bits"]:
                continue
            try:
                self.param("SAVE_ALL")
                self.command("FAULT_ACKNOWLEDGE", source="dummy, Startwerte gespeichert")
            except (TimeoutError, RuntimeError) as e:
                log.info("Dummy noch nicht eingerichtet: %s", e)

    def api_motors_had_no_power(self):
        """Without the board the emergency-stop switch takes the power from the motors and tells nobody. The drive program notices it
        when they have power again. To the dummy it is what the board would have seen: the loop was open. Motion is locked."""
        if not self.dummy:
            raise ValueError("nur mit dem PMU-Dummy: die echte PMU sieht den Not-Halt selbst")

        def open_the_loop():
            try:
                self.t.sim_control("permit 0")
                time.sleep(LOOP_OPEN_S)
            except OSError as e:
                log.error("Der Dummy hat vom Not-Halt nichts gehört: %s", e)
            finally:
                with contextlib.suppress(OSError):
                    self.t.sim_control("permit 1")
        log.warning("Die Motoren waren ohne Strom: zählt als Not-Halt, die Antriebe sind gesperrt")
        threading.Thread(target=open_the_loop, daemon=True).start()

    # ---- requests ----------------------------------------------------------------------------------------
    def _request(self, req_id, reply_id, frame, match, timeout, retries):
        with self.req_lock:
            for _ in range(retries + 1):
                with self.cv:
                    self.replies.pop(reply_id, None)
                self._send(req_id, frame)
                deadline = time.monotonic() + timeout
                with self.cv:
                    while time.monotonic() < deadline:
                        r = self.replies.get(reply_id)
                        if r is not None and match(r):
                            return r
                        self.cv.wait(max(0.0, deadline - time.monotonic()))
            raise TimeoutError(f"PMU antwortet nicht ({self.link_error})" if self.link_error else "PMU antwortet nicht")

    def _next_heartbeat(self):
        with self.lock:
            state, flags = self._heartbeat_content()
            frame = P.encode_heartbeat(self.hb_counter, state, flags)
            self.hb_counter = (self.hb_counter + 1) & 255
        return frame

    def _heartbeat_content(self):
        """(lifecycle state index, flags) for the next heartbeat. Caller holds self.lock."""
        state, flags = self._robot_software()
        return state, flags | (P.HB_FLAGS["ARMS_FREE"] if self._arms_are_free() else 0)

    def _robot_software(self):
        if self.linux_source == "fixed":
            self._simulated_arms()
            return self.linux_state, self.hb_flags
        if not self.api_seen:
            return P.LIFECYCLE.index("SELF_TEST"), 0
        now = time.monotonic()
        gone = now - self.api_time                         # since the last word of pmu_bridge
        state, flags = (self.api_state, self.api_flags) if gone <= API_STALE_S and not self.api_closed else (None, 0)
        if state in READY_STATES:
            self.ready_state = state
        if state is None or state in START_STATES:         # silent, or just started again
            if self._motion_open(now) and self._power(now)[0] not in ("covered", "holding"):    # otherwise the PMU holds the arms itself
                self.arms_since = self.arms_since or now
                if now - self.arms_since < ARMS_FIRST_S and gone < self.bridge_back_s:
                    self._arms_first(now)
                    return self.ready_state, flags
            else:
                self.arms_since = None
            return P.LIFECYCLE.index("FAULT") if state is None else state, flags
        self.arms_since = None
        return state, flags

    def _motion_open(self, now):
        return self.status is not None and now - self.status_at <= PMU_GAP_S and \
            self.status["motion_state"] in (ENABLED, STOPPING_PLANNED, ARMS_ONLY)

    def _arms_first(self, now):
        """Asks the PMU for a planned stop, which asks for parked arms. Caller holds self.lock: so in a thread of its own."""
        if self.status["motion_state"] == STOPPING_PLANNED or now - self.stop_sent < 1.0:
            return
        self.stop_sent = now
        log.warning("Robotersoftware schweigt: erst die Arme ablegen, dann sperren")

        def stop():
            try:
                self.command("MOTION_STOP_PLANNED", source="dienst, Robotersoftware schweigt")
            except TimeoutError as e:
                log.warning("Geordneter Stopp nicht bestätigt: %s", e)
        threading.Thread(target=stop, daemon=True).start()

    def _simulated_arms(self):
        """Simulation only: stands in for the motion controller (contracts/ros/motion-control.md). On PARK_ARMS it
        withdraws "arms parked", takes its time and reports the arms parked and all drives at standstill."""
        if self.sim_park_s is None or not self.status or "PARK_ARMS" not in self.status["request_codes"]:
            self.sim_park_since = None
        elif self.sim_park_since is None:
            self.sim_park_since = time.monotonic()
            self.hb_flags &= ~P.HB_FLAGS["ARMS_PARKED"]
        elif time.monotonic() - self.sim_park_since >= self.sim_park_s:
            self.hb_flags |= P.HB_FLAGS["ARMS_PARKED"] | P.HB_FLAGS["MOTION_IDLE"]

    def api_lifecycle(self, state, flags=()):
        """Lifecycle state and flags from the robot software (local interface), or SILENT."""
        if state not in P.LIFECYCLE + [SILENT] or state == "UNKNOWN":
            raise ValueError(f"unbekannter Zustand {state}")
        bits = 0
        for f in flags:
            if f not in P.HB_FLAGS or f == "ARMS_FREE":          # only from the arms, and with an age of its own
                raise ValueError(f"unbekanntes Kennzeichen {f}")
            bits |= P.HB_FLAGS[f]
        with self.lock:
            self.api_state, self.api_flags = None if state == SILENT else P.LIFECYCLE.index(state), bits
            self.api_time, self.api_seen, self.api_closed = time.monotonic(), True, False

    def claim_reporter(self, who):
        """The lifecycle state comes from one connection only; two programs would overwrite each other."""
        with self.lock:
            if self.api_reporter is who:
                return
            if self.api_reporter is not None:
                raise ValueError("Der Zustand wird schon von einer anderen Verbindung gemeldet")
            if time.monotonic() < self.api_free_from:
                raise ValueError("Der vorige Melder ist gerade ausgefallen; in einer Sekunde neu versuchen")
            self.api_reporter = who

    def release_reporter(self, who):
        with self.lock:
            if self.api_reporter is who:                    # silent at once, and for a while
                self.api_reporter, self.api_closed = None, True         # api_time stays: bridge_back_s counts from the last word
                self.api_free_from = time.monotonic() + REPORTER_GAP_S

    def command(self, name, args=b"", timeout=0.3, retries=2, source="dienst"):
        if name in self.CHANGING:
            self.check_table()
        rep = self._command(name, args, timeout, retries)
        log.info("Befehl %s von %s -> %s%s", name, source, rep["result_text"],
                 f" ({rep['reason_text']})" if rep.get("reason_text") else "")
        if name == "MOTION_ENABLE" and rep["result"] in (0, 1):
            self.last_enable = {"source": source, "time": time.time()}   # both sources may enable (2026-12-19)
        return rep

    CHANGING = ("MOTION_ENABLE", "CALIBRATE_BUS_ADC", "CALIBRATE_HALL_ZERO", "SERVICE_CLEAR", "FAULT_ACKNOWLEDGE")

    def check_table(self):
        """With different tables the numbers of parameters and events do not mean the same on both sides."""
        if self.pmu_table_crc() != self.table_crc:
            raise RuntimeError("Parametertabelle der PMU passt nicht zum Vertrag: nur Lesen und Stoppen ist möglich")

    def _command(self, name, args=b"", timeout=0.3, retries=2):
        code = P.COMMANDS[name]
        with self.req_lock:
            self.cmd_seq = (self.cmd_seq + 1) & 255
            seq = self.cmd_seq
            r = self._request(P.ID_COMMAND, P.ID_COMMAND_REPLY, P.encode_command(code, seq, args),
                              lambda d: d[0] == code and d[1] == seq, timeout, retries)
        rep = P.decode_command_reply(r)
        rep["result_text"] = P.COMMAND_RESULT_DE[rep["result"]] if rep["result"] < 5 else "?"
        if rep["result"] == 2 and 1 <= rep["reason"] <= len(P.INHIBIT_DE):
            rep["reason_text"] = P.INHIBIT_DE[rep["reason"] - 1]
        elif rep["reason"] == 0x40:
            rep["reason_text"] = "Antriebe nicht gesperrt"
        elif rep["reason"] == 0x41:
            rep["reason_text"] = "im jetzigen Zustand nicht möglich"
        return rep

    def param(self, op, pid=0, value=0, timeout=None, retries=2):
        timeout = timeout or (1.0 if op == "SAVE_ALL" else 0.3)          # saving erases flash (contract)
        for _ in range(15):
            with self.req_lock:
                self.param_seq = (self.param_seq + 1) & 15
                frame = P.encode_param_request(P.PARAM_OPS[op], self.param_seq, pid, value)
                r = self._request(P.ID_PARAM_REQUEST, P.ID_PARAM_REPLY, frame, lambda d: d[0] == frame[0], timeout,
                                  retries)
            rep = P.decode_param_reply(r, self.params)
            if rep["status"] != P.PS_BUSY:
                break
            time.sleep(0.1)                                               # one write per 100 ms, one save per second
        rep["status_text"] = P.PARAM_STATUS_DE[rep["status"]] if rep["status"] < len(P.PARAM_STATUS_DE) else "?"
        return rep

    def pmu_table_crc(self):
        return self.param("READ", 0x0002)["value"]

    def read_all_params(self):
        out = []
        for pid, meta in sorted(self.params.items()):
            active = self.param("READ", pid)
            stored = self.param("READ_STORED", pid) if meta["zugriff"] == "rw" else active
            out.append({"id": pid, "name": meta["name"], "bezeichnung": meta["bezeichnung"], "einheit": meta["einheit"],
                        "klasse": meta["klasse"], "zugriff": meta["zugriff"], "typ": meta["typ"], "min": meta["min"],
                        "max": meta["max"], "start": meta["start"], "active": active["value"],
                        "stored": stored["value"], "quelle": str(meta.get("quelle", ""))})
        return out

    def stored_params(self):
        """Stored values by id; the set that applies after a restart of the PMU."""
        return {pid: self.param("READ_STORED", pid)["value"] for pid, meta in self.params.items() if meta["zugriff"] == "rw"}

    def write_param(self, pid, value):
        self.check_table()
        return self.param("WRITE", pid, value)

    # ---- ISO-TP (contracts/hardware/pmu-can-interface.md, "Bulk Transfer") -----------------------------------
    def _tp_frame(self, timeout):
        try:
            return self.tp_frames.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError("PMU antwortet nicht (ISO-TP)") from None

    def _tp_wait_fc(self):
        while True:
            f = self._tp_frame(1.0)
            if f[0] >> 4 != 3:
                continue
            if f[0] & 15 == 1:                                   # wait
                continue
            if f[0] & 15 != 0:
                raise RuntimeError("PMU kann die Anfrage nicht annehmen (Überlauf)")
            st = f[2]
            return f[1], (st / 1000 if st <= 0x7F else 0.001)

    def bulk(self, request, timeout=2.0):
        """Sends one request (up to 4095 bytes) and returns the response bytes."""
        request = bytes(request)
        pad = lambda b: b + b"\xcc" * (8 - len(b))
        with self.bulk_lock:
            while not self.tp_frames.empty():
                self.tp_frames.get_nowait()
            if len(request) <= 7:
                self._send(P.ID_ISOTP_REQUEST, pad(bytes([len(request)]) + request))
            else:
                self._send(P.ID_ISOTP_REQUEST, bytes([0x10 | len(request) >> 8, len(request) & 255]) + request[:6])
                bs, stmin = self._tp_wait_fc()
                sent, sn, in_block = 6, 1, 0
                while sent < len(request):
                    time.sleep(max(stmin, 0.001))
                    self._send(P.ID_ISOTP_REQUEST, pad(bytes([0x20 | sn]) + request[sent:sent + 7]))
                    sent, sn, in_block = sent + 7, (sn + 1) & 15, in_block + 1
                    if bs and in_block == bs and sent < len(request):
                        bs, stmin = self._tp_wait_fc()
                        in_block = 0
            deadline = time.monotonic() + timeout
            while True:
                f = self._tp_frame(max(0.05, deadline - time.monotonic()))
                if f[0] >> 4 == 0:
                    return f[1:1 + (f[0] & 15)]
                if f[0] >> 4 == 1:
                    break
            want = (f[0] & 15) << 8 | f[1]
            data = bytearray(f[2:8])
            self._send(P.ID_ISOTP_REQUEST, pad(bytes([0x30, 0, 1])))      # STmin 1 ms (contract)
            sn = 1
            while len(data) < want:
                f = self._tp_frame(1.0)
                if f[0] >> 4 != 2 or f[0] & 15 != sn:
                    raise RuntimeError("ISO-TP: Rahmen fehlt")
                data += f[1:1 + min(7, want - len(data))]
                sn = (sn + 1) & 15
            return bytes(data)

    def read_log(self, count=200):
        """The newest entries of the PMU event log (flash), oldest first."""
        info = self.bulk(b"\x02")
        oldest, newest, capacity = struct.unpack_from("<IIH", info, 2)
        if newest == 0:
            return []
        first = max(oldest, newest - count + 1)
        out = []
        while first <= newest:
            r = self.bulk(bytes([0x03]) + struct.pack("<IB", first, min(120, newest - first + 1)), timeout=5.0)
            if r[1] != 0 or r[2] == 0:
                break
            out += [P.decode_log_entry(r[3 + 32 * i:3 + 32 * (i + 1)], self.events_table) for i in range(r[2])]
            first = out[-1]["seq"] + 1                     # numbers lost in a power failure are missing
        return out

    # ---- number of the last emergency stop (contracts/ros/pmu-linux.md) -------------------------------------------
    def follow_emergency_stops(self):
        """Keeps estop_seq: the number in the PMU log of the last opening of the emergency-stop loop, 0 if the log holds none,
        None while nobody knows. Read from the log, because that outlives a restart of this service and of the PMU, and again
        after every lock, so that a message lost on the bus does not matter."""
        self.estop_unread.set()
        threading.Thread(target=self._guard, args=(self._estop_loop,), daemon=True).start()

    def _estop_unknown(self):
        """Caller holds self.lock. At once: whoever asks from now on must not get the old number."""
        self.estop_seq = None
        self.estop_unread.set()

    def _estop_loop(self):
        last = 0
        while self.running:
            if not self.estop_unread.wait(0.5):
                continue
            self.estop_unread.clear()
            try:
                last = self._last_emergency_stop(last)
            except (TimeoutError, RuntimeError, struct.error, IndexError) as e:
                log.info("Nummer des letzten Not-Halts noch nicht lesbar: %s", e)
                self.estop_unread.set()
                time.sleep(0.5)
                continue
            with self.lock:
                if not self.estop_unread.is_set():
                    self.estop_seq = last

    def _last_emergency_stop(self, last):
        """Reads backwards what the log has gained since the last time, at the start all of it."""
        oldest, newest, _ = struct.unpack_from("<IIH", self.bulk(b"\x02"), 2)
        if newest < self.estop_read_to:                    # the flash of the PMU was erased over USB
            self.estop_read_to = last = 0
        end = newest
        while end > self.estop_read_to and end >= oldest > 0:
            first = max(oldest, self.estop_read_to + 1, end - 119)
            r = self.bulk(bytes([0x03]) + struct.pack("<IB", first, end - first + 1), timeout=5.0)
            if r[1] != 0:
                raise RuntimeError("Das Protokoll hat sich beim Lesen verschoben")          # a sector was erased: once more
            entries = [P.decode_log_entry(r[3 + 32 * i:3 + 32 * (i + 1)], self.events_table) for i in range(r[2])]
            found = [e["seq"] for e in entries if e["name"] == "PERMIT_LOOP_OPEN"]
            if found:
                last = max(found)
                break
            end = first - 1
        self.estop_read_to = newest
        return last

    # ---- data recorder (contracts/hardware/pmu-recorder.md) ------------------------------------------------------
    def list_recordings(self):
        return P.decode_rec_list(self.bulk(b"\x04"), self.events_table)

    def read_recording_image(self, slot):
        """Raw image of one recording (header and data), read in blocks of 4000 bytes; kept in memory per slot."""
        head = self.bulk(bytes([0x05, slot]) + struct.pack("<IH", 0, P.REC_HEADER), timeout=3.0)
        if len(head) < 2 or head[1] != 0:
            raise RuntimeError("Aufzeichnung nicht vorhanden")
        size = struct.unpack_from("<I", head, 2 + 44)[0]
        key = (slot, bytes(head[2:2 + P.REC_HEADER]))
        cached = getattr(self, "_rec_cache", {}).get(key)
        if cached:
            return cached
        img = bytearray(head[2:])
        while len(img) < size:
            n = min(4000, size - len(img))
            r = self.bulk(bytes([0x05, slot]) + struct.pack("<IH", len(img), n), timeout=5.0)
            if len(r) != 2 + n or r[1] != 0:
                raise RuntimeError("Aufzeichnung wurde beim Lesen überschrieben oder ist unlesbar")
            img += r[2:]
        self._rec_cache = {key: bytes(img)}
        return bytes(img)

    def read_recording(self, slot):
        return P.decode_recording(self.read_recording_image(slot), self.events_table)

    def read_trend(self, count=500):
        """The newest trend entries (one per rec_trend_period_s), oldest first."""
        info = self.bulk(b"\x06")
        oldest, newest, capacity, period = struct.unpack_from("<IIIH", info, 2)
        out = {"period_s": period, "capacity": capacity, "entries": []}
        if newest == 0:
            return out
        first = max(oldest, newest - count + 1)
        while first <= newest:
            r = self.bulk(bytes([0x07]) + struct.pack("<IB", first, min(120, newest - first + 1)), timeout=5.0)
            if r[1] != 0 or r[2] == 0:
                break
            out["entries"] += [P.decode_trend_entry(r, 3 + 32 * i) for i in range(r[2])]
            first = out["entries"][-1]["seq"] + 1
        return out

    # ---- firmware update over CAN (FW-82, FW-83) ------------------------------------------------------------------
    def _up(self, step, progress=None, state="running", message=""):
        self.update_state = {"state": state, "step": step, "message": message,
                             "progress": self.update_state["progress"] if progress is None else progress,
                             "version": self.update_state.get("version")}

    def _up_status(self, r, service):
        if len(r) < 2 or r[0] != service | 0x80:
            raise RuntimeError("unerwartete Antwort der PMU")
        if r[1] != 0:
            text = P.UPDATE_STATUS_DE[r[1]] if r[1] < len(P.UPDATE_STATUS_DE) else f"Status {r[1]}"
            raise RuntimeError(text)

    def update_firmware(self, image, version=None, confirm=True, restart_timeout=30.0):
        """Transfers, installs, restarts and confirms a new PMU firmware. Raises on any failure; the PMU then keeps
        or returns to the previous firmware."""
        image = bytes(image)
        version = version if version is not None else P.image_version(image)
        if version is None:
            raise ValueError("Version nicht im Programm gefunden; bitte angeben")
        self.update_state = {"state": "running", "step": "Vorbereitung", "progress": 0.0, "message": "",
                             "version": P.version_text(version)}
        try:
            st = self.status
            if not st or st["motion_state"] != 0:
                raise RuntimeError("Antriebe sind nicht gesperrt")
            self._up("Einstellungen werden gemerkt")
            before = self.stored_params()
            self._up("Programmbereich wird gelöscht")
            r = self.bulk(bytes([0x10]) + struct.pack("<I", len(image)) + hashlib.sha256(image).digest()
                          + struct.pack("<I", version), timeout=30.0)
            self._up_status(r, 0x10)
            offset = 0
            while offset < len(image):
                chunk = image[offset:offset + 4088]
                for attempt in range(3):
                    try:
                        r = self.bulk(bytes([0x11]) + struct.pack("<I", offset) + chunk, timeout=5.0)
                        break
                    except TimeoutError:
                        if attempt == 2:
                            raise
                nxt = struct.unpack_from("<I", r, 2)[0] if len(r) >= 6 else offset
                if r[1] == 7 and nxt != offset:                      # block arrived before: continue there
                    offset = nxt
                    continue
                self._up_status(r, 0x11)
                offset = nxt
                self._up("Übertragung", offset / len(image))
            self._up("Prüfung", 1.0)
            self._up_status(self.bulk(b"\x12", timeout=10.0), 0x12)
            self._up("Neustart der PMU")
            rep = self.command("PMU_RESTART")
            if rep["result"] > 1:
                raise RuntimeError("Neustart abgelehnt")
            time.sleep(1.0)
            deadline, running = time.monotonic() + restart_timeout, None
            while time.monotonic() < deadline:                      # until the new image answers
                try:
                    running = self.param("READ", 0x0001)["value"]
                    if running == version:
                        break
                except TimeoutError:
                    pass
                time.sleep(0.5)
            if running != version:
                raise RuntimeError(f"PMU meldet Version {P.version_text(running or 0)} statt {P.version_text(version)}; "
                                   "ohne Bestätigung kehrt sie zur vorherigen Version zurück")
            if not confirm:
                self._up("installiert, nicht bestätigt", state="done",
                         message="Ohne Bestätigung kehrt die PMU nach der Frist zur vorherigen Version zurück.")
                return
            self._up("Bestätigung")
            for _ in range(20):                                     # self-test needs a fresh heartbeat
                rep = self.command("UPDATE_CONFIRM")
                if rep["result"] in (0, 1):
                    break
                time.sleep(0.5)
            else:
                raise RuntimeError("PMU nimmt die Bestätigung nicht an (Selbsttest)")
            self._up("fertig", 1.0, state="done", message=f"Version {P.version_text(version)} läuft und ist bestätigt. "
                     + self.settings_message(before, self.stored_params()))
        except (RuntimeError, TimeoutError, ValueError) as e:
            self._up("abgebrochen", state="failed", message=str(e))
            raise

    def settings_message(self, before, after):
        """What the update did to the stored settings; a new table may replace values that no longer fit."""
        diff = [f"{self.params[p]['bezeichnung']}: {before[p]} → {after[p]} {self.params[p]['einheit']}"
                for p in sorted(before) if p in after and before[p] != after[p]]
        return "Alle Einstellungen sind unverändert." if not diff else \
            "Geänderte Einstellungen, bitte prüfen: " + "; ".join(diff) + "."

    def set_linux(self, state=None, flags=None, park=None):
        """Simulated Linux; park: lays down the arms when the PMU asks for it."""
        with self.lock:
            if park is not None:
                self.sim_park_s = SIM_PARK_S if park else None
            if state is not None:
                self.linux_state = P.LIFECYCLE.index(state)
            if flags is not None:
                self.hb_flags = sum(P.HB_FLAGS[f] for f in flags)

    # ---- snapshot ----------------------------------------------------------------------------------------
    def snapshot(self):
        now = time.time()
        with self.lock:
            st = dict(self.status) if self.status else None
            hb_state, hb_flags = self._heartbeat_content()
            age = now - self.last_rx.get(P.ID_STATUS, 0)
            if st:
                st["pmu_state_text"] = P.PMU_STATE_DE[st["pmu_state"]] if st["pmu_state"] < len(P.PMU_STATE) else "?"
                st["led_text"] = P.LED_STATE_DE[st["led_state"]] if st["led_state"] < len(P.LED_STATE) else "?"
                st["led_name"] = P.LED_STATE[st["led_state"]] if st["led_state"] < len(P.LED_STATE) else "?"
                st["motion_text"] = P.MOTION_STATE_DE[st["motion_state"]] if st["motion_state"] < len(P.MOTION_STATE) else "?"
                st["pmu_state_name"] = P.PMU_STATE[st["pmu_state"]] if st["pmu_state"] < len(P.PMU_STATE) else "?"
                st["motion_name"] = P.MOTION_STATE[st["motion_state"]] if st["motion_state"] < len(P.MOTION_STATE) else "?"
            return {"connected": st is not None and age < 1.0, "status_age_s": round(age, 2), "status": st,
                    "meas": dict(self.meas), "io": self.io, "events": list(self.events)[:100],
                    "linux": {"state": P.LIFECYCLE[hb_state],
                              "flags": [k for k, v in P.HB_FLAGS.items() if hb_flags & v],
                              "heartbeat": self.send_heartbeat, "source": self.linux_source,
                              "note": "schweigt, die Arme werden abgelegt" if self.arms_since else "",
                              "api_age_s": round(min(time.monotonic() - self.api_time, 9999), 2) if self.api_seen else None},
                    "hold": self._power(time.monotonic())[0], "drive_power": self._power(time.monotonic())[1],
                    "hold_left_s": self.hold and self.hold["left_s"],
                    "link_error": self.link_error,
                    "last_motion_enable": self.last_enable, "estop_seq": self.estop_seq,
                    "simulation": self.t.sim_control_target is not None, "dummy": self.dummy, "rx_frames": self.rx_frames,
                    "time": now}
