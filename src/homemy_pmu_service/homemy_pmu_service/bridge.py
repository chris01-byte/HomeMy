"""Connection to the PMU: transports, heartbeat, state model, commands and parameter access.

On Linux only this process sends the Linux -> PMU messages (contracts/hardware/pmu-can-interface.md, "Security").
"""
import collections
import socket
import struct
import threading
import time

from . import protocol as P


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
    def __init__(self, transport, linux_state="READY", send_heartbeat=True):
        self.t = transport
        self.params, self.events_table, self.table_crc = P.load_tables()
        self.lock = threading.Lock()
        self.cv = threading.Condition(self.lock)
        self.linux_state = P.LIFECYCLE.index(linux_state)
        self.hb_flags = P.HB_FLAGS["MOTION_IDLE"] | P.HB_FLAGS["ARMS_PARKED"]
        self.send_heartbeat = send_heartbeat
        self.status = None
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

    # ---- threads -----------------------------------------------------------------------------------------
    def start(self):
        self.running = True
        for target in (self._rx_loop, self._tx_loop):
            threading.Thread(target=target, daemon=True).start()
        return self

    def stop(self):
        self.running = False
        time.sleep(0.15)
        self.t.close()

    def _tx_loop(self):
        next_time = 0.0
        while self.running:
            if self.send_heartbeat:
                with self.lock:
                    frame = P.encode_heartbeat(self.hb_counter, self.linux_state, self.hb_flags)
                    self.hb_counter = (self.hb_counter + 1) & 255
                self.t.send(P.ID_HEARTBEAT, frame)
            if time.monotonic() >= next_time:
                self.t.send(P.ID_TIME_SYNC, P.encode_time(int(time.time() * 1000)))
                next_time = time.monotonic() + 1.0
            time.sleep(0.1)

    def _rx_loop(self):
        decoders = {P.ID_MEAS_BATTERY: P.decode_meas_battery, P.ID_MEAS_BUSES: P.decode_meas_buses,
                    P.ID_MEAS_TEMPERATURES: P.decode_meas_temperatures, P.ID_MEAS_ENERGY: P.decode_meas_energy}
        while self.running:
            frame = self.t.recv()
            if frame is None:
                continue
            can_id, d = frame
            now = time.time()
            with self.cv:
                self.rx_frames += 1
                self.last_rx[can_id] = now
                if can_id == P.ID_STATUS:
                    self.status = P.decode_status(d)
                elif can_id in decoders:
                    self.meas.update(decoders[can_id](d))
                elif can_id == P.ID_MEAS_IO:
                    self.io = P.decode_meas_io(d)
                elif can_id == P.ID_EVENT:
                    e = P.decode_event(d)
                    meta = self.events_table.get(e["code"], {})
                    self.events.appendleft(dict(e, time=now, name=meta.get("name", hex(e["code"])),
                                                text=meta.get("bezeichnung", ""),
                                                severity_text=P.SEVERITY_DE[min(e["severity"], 4)]))
                elif can_id in (P.ID_COMMAND_REPLY, P.ID_PARAM_REPLY):
                    self.replies[can_id] = bytes(d)
                    self.cv.notify_all()

    # ---- requests ----------------------------------------------------------------------------------------
    def _request(self, req_id, reply_id, frame, match, timeout, retries):
        with self.req_lock:
            for _ in range(retries + 1):
                with self.cv:
                    self.replies.pop(reply_id, None)
                self.t.send(req_id, frame)
                deadline = time.monotonic() + timeout
                with self.cv:
                    while time.monotonic() < deadline:
                        r = self.replies.get(reply_id)
                        if r is not None and match(r):
                            return r
                        self.cv.wait(max(0.0, deadline - time.monotonic()))
            raise TimeoutError("PMU antwortet nicht")

    def command(self, name, args=b"", timeout=0.3, retries=2):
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

    def param(self, op, pid=0, value=0, timeout=0.3, retries=2):
        with self.req_lock:
            self.param_seq = (self.param_seq + 1) & 15
            frame = P.encode_param_request(P.PARAM_OPS[op], self.param_seq, pid, value)
            r = self._request(P.ID_PARAM_REQUEST, P.ID_PARAM_REPLY, frame, lambda d: d[0] == frame[0], timeout,
                              retries)
        rep = P.decode_param_reply(r, self.params)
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

    def write_param(self, pid, value):
        if self.pmu_table_crc() != self.table_crc:
            raise RuntimeError("Parametertabelle der PMU passt nicht zum Vertrag; Schreiben gesperrt")
        return self.param("WRITE", pid, value)

    def set_linux(self, state=None, flags=None):
        with self.lock:
            if state is not None:
                self.linux_state = P.LIFECYCLE.index(state)
            if flags is not None:
                self.hb_flags = sum(P.HB_FLAGS[f] for f in flags)

    # ---- snapshot ----------------------------------------------------------------------------------------
    def snapshot(self):
        now = time.time()
        with self.lock:
            st = dict(self.status) if self.status else None
            age = now - self.last_rx.get(P.ID_STATUS, 0)
            if st:
                st["pmu_state_text"] = P.PMU_STATE_DE[st["pmu_state"]] if st["pmu_state"] < 6 else "?"
                st["led_text"] = P.LIFECYCLE_DE[st["led_state"]] if st["led_state"] < 8 else "?"
                st["led_name"] = P.LIFECYCLE[st["led_state"]] if st["led_state"] < 8 else "?"
                st["motion_text"] = P.MOTION_STATE_DE[st["motion_state"]] if st["motion_state"] < 5 else "?"
            return {"connected": st is not None and age < 1.0, "status_age_s": round(age, 2), "status": st,
                    "meas": dict(self.meas), "io": self.io, "events": list(self.events)[:100],
                    "linux": {"state": P.LIFECYCLE[self.linux_state],
                              "flags": [k for k, v in P.HB_FLAGS.items() if self.hb_flags & v],
                              "heartbeat": self.send_heartbeat},
                    "simulation": self.t.sim_control_target is not None, "rx_frames": self.rx_frames,
                    "time": now}
