"""CAN frames of contracts/hardware/pmu-can-interface.md, Linux side. Pure functions, no I/O.

All frames have 8 data bytes, little endian. Parameter and event tables come from the contract YAML files, the
table checksum from the same function the firmware generator uses (tools/contracts/check_pmu_parameters.py).
"""
import importlib.util
import struct
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONTRACTS = REPO / "contracts" / "hardware"

ID_EVENT, ID_HEARTBEAT, ID_STATUS, ID_COMMAND, ID_COMMAND_REPLY = 0x300, 0x301, 0x302, 0x303, 0x304
ID_HOLD_STATUS, ID_TIME_SYNC = 0x305, 0x308
ID_MEAS_BATTERY, ID_MEAS_BUSES, ID_MEAS_TEMPERATURES, ID_MEAS_ENERGY, ID_MEAS_IO = 0x310, 0x311, 0x312, 0x313, 0x314
ID_PARAM_REQUEST, ID_PARAM_REPLY = 0x320, 0x321
ID_ISOTP_REQUEST, ID_ISOTP_RESPONSE = 0x330, 0x331
PMU_RANGE = range(0x300, 0x340)

INVALID_U16, INVALID_S16 = 0xFFFF, 0x7FFF

LIFECYCLE = ["UNKNOWN", "BOOTING", "SELF_TEST", "READY", "READY_LIMITED", "OPERATING", "FAULT", "SHUTTING_DOWN"]
LIFECYCLE_DE = ["unbekannt", "startet", "Selbsttest", "bereit", "eingeschränkt bereit", "in Betrieb", "Fehler",
                "fährt herunter"]
# The PMU alone shows the last three (FW-16, FW-69, FW-15).
LED_STATE = LIFECYCLE + ["BATTERY_EMPTY", "MOTION_WARNING", "BUTTON_HELD"]
LED_STATE_DE = LIFECYCLE_DE + ["Akku leer, zuerst laden", "Achtung, gleich bewegt sich etwas",
                               "Taster gehalten, schaltet gleich aus"]
PMU_STATE_DE = ["startet", "wartet auf Linux", "läuft", "fährt herunter", "Fehler", "Update", "aus"]
PMU_STATE = ["STARTING", "WAIT_LINUX", "RUN", "SHUTTING_DOWN", "FAULT", "UPDATING", "OFF"]
MOTION_STATE = ["LOCKED", "CHECKING", "ARMING", "ENABLED", "STOPPING_PLANNED", "HOLDING", "ARMS_ONLY"]
REQUEST_CODES = ["PARK_ARMS", "DRIVES_OFF", "GO_TO_DOCK", "SHUTDOWN_PENDING", "REDUCE_LOAD", "CHARGING",
                 "STATION_SUPPLY"]
MOTION_STATE_DE = ["gesperrt", "warnt und prüft", "gibt frei", "freigegeben", "stoppt geordnet", "hält die Arme ohne Rechner",
                   "nur Arme, Räder und Lift aus"]
# HOLD_STATUS (contracts/hardware/pmu-arms-hold.md)
HOLD_NONE, HOLD_COVERED, HOLD_HOLDING = range(3)
HOLD_STATE = ["none", "covered", "holding"]
DRIVE_POWER = ["", "off", "on"]            # wheels and lift, as measured; empty: not known
HB_FLAGS = {"MOTION_IDLE": 1, "ARMS_PARKED": 2, "DRIVES_OFF": 4, "SERVICE_SESSION": 8, "ARMS_FREE": 16}
REQUESTS_DE = ["Arme ablegen", "Antriebe abschalten", "zur Ladestation", "Herunterfahren angefordert",
               "Last verringern", "Laden", "Ladestation versorgt den Roboter"]
INHIBIT_DE = ["kein Lebenszeichen von Linux", "Linux nicht bereit", "Fehler wartet auf Quittung",
              "Laden oder Ladestromsensor ohne Signal",
              "Chopper nicht bereit", "Not-Halt-Schleife offen", "Unterspannung", "Überspannung", "Temperatur",
              "Motion-Schalter defekt", "Wartezeit nach Start oder Stopp", "Einstellungssatz ungültig", "Update läuft",
              "Herunterfahren", "Fehler aktiv", "Ladestation versorgt den Roboter"]
SEVERITY_DE = ["Info", "Warnung", "Stopp", "Fehler", "Abschalten"]
INPUTS = ["MAIN_FAULT_ESP_N", "MOTION_FLT_ESP_N", "MOTION_TEMP_FLT_ESP_N", "CHOP_FAULT_ESP_N", "CHOP_ACTIVE_N",
          "INA_ALERT_N", "MOTION_ARMED_SENSE", "MOTION_PERMIT_SENSE", "CHOP_READY_GPIO_N", "PC_EFUSE_FAULT_GPIO_N",
          "BUTTON_INT_N", "DRIVE_FLT_ESP_N"]
OUTPUTS = ["ESP_MAIN_HOLD", "ESP_MOTION_REQUEST", "ESP_MOTION_RESET", "ESP_WDI", "ESP_DRIVE_REQUEST"]

COMMANDS = {"MOTION_ENABLE": 0x01, "MOTION_STOP_PLANNED": 0x02, "MOTION_STOP_NOW": 0x03, "DRIVE_STOP_NOW": 0x04,
            "SHUTDOWN_REQUEST": 0x10,
            "POWEROFF_READY": 0x11, "FAULT_ACKNOWLEDGE": 0x20, "SERVICE_CLEAR": 0x21, "CALIBRATE_BUS_ADC": 0x30,
            "CALIBRATE_HALL_ZERO": 0x31, "PMU_RESTART": 0x40, "LED_TEST": 0x41, "UPDATE_CONFIRM": 0x50}
COMMAND_RESULT_DE = ["angenommen", "erledigt", "abgelehnt", "unbekannter Befehl", "falsches Argument"]
PARAM_OPS = {"READ": 1, "WRITE": 2, "READ_STORED": 3, "READ_START": 4, "SAVE_ALL": 7, "REVERT_ALL": 8,
             "RESTORE_START": 9}
PS_BUSY = 8
PARAM_STATUS_DE = ["in Ordnung", "unbekannte Einstellung", "nur lesbar", "unter dem Mindestwert",
                   "über dem Höchstwert", "verletzt eine Regel", "nur bei gesperrten Antrieben",
                   "Speicherfehler", "beschäftigt", "unbekannte Operation"]


def _checker():
    spec = importlib.util.spec_from_file_location("pmu_check", REPO / "tools" / "contracts" / "check_pmu_parameters.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_tables():
    """Returns (parameters by id, events by code, table CRC-32) from the contract tables."""
    chk = _checker()
    data = chk.load_table()
    events = chk.load_events()
    params = {p["id"]: dict(p, typ=p.get("typ", "s32"), zugriff=p.get("zugriff", "rw")) for p in data["parameter"]}
    return params, {e["code"]: e for e in events}, chk.table_crc32(data, events)


def _u16(d, i):
    return d[i] | d[i + 1] << 8


def _s16(d, i):
    return struct.unpack_from("<h", d, i)[0]


def _scaled_u16(d, i, scale):
    v = _u16(d, i)
    return None if v == INVALID_U16 else v * scale


def _scaled_s16(d, i, scale):
    v = _s16(d, i)
    return None if v == INVALID_S16 else v * scale


def _bits(value, names):
    return [names[b] for b in range(len(names)) if value & (1 << b)]


def decode_status(d):
    inhibit = _u16(d, 4)
    return {"counter": d[0], "pmu_state": d[1] & 15, "led_state": d[1] >> 4, "motion_state": d[2],
            "requests": _bits(d[3], REQUESTS_DE), "request_codes": _bits(d[3], REQUEST_CODES), "inhibit_bits": [b for b in range(16) if inhibit & (1 << b)],
            "inhibit": _bits(inhibit, INHIBIT_DE), "uv_stage": d[6] & 3, "temp_stage": (d[6] >> 2) & 3,
            "current_stage": (d[6] >> 4) & 3, "ov_warning": bool(d[6] & 0x40), "unsaved": bool(d[6] & 0x80),
            "active_events": d[7]}


def decode_hold_status(d):
    left = _u16(d, 4)
    return {"hold": min(d[0], HOLD_HOLDING), "drive_power": DRIVE_POWER[d[1]] if d[1] < len(DRIVE_POWER) else "",
            "drive_v": _scaled_u16(d, 2, 0.001), "left_s": None if left == INVALID_U16 else left}


def decode_meas_battery(d):
    soc = _u16(d, 6)
    return {"batt_v": _scaled_u16(d, 0, 0.001), "batt_a": _scaled_s16(d, 2, 0.01),
            "charge_a": _scaled_s16(d, 4, 0.01), "soc_pct": None if soc == INVALID_U16 else soc / 10}


def decode_meas_buses(d):
    return {"sys_v": _scaled_u16(d, 0, 0.001), "motion_v": _scaled_u16(d, 2, 0.001),
            "motion_a": _scaled_s16(d, 4, 0.01), "no_load_v": _scaled_u16(d, 6, 0.001)}   # FW-43, without load drop


def decode_meas_temperatures(d):
    return {"th20_c": _scaled_s16(d, 0, 0.1), "th21_c": _scaled_s16(d, 2, 0.1), "j15_c": _scaled_s16(d, 4, 0.1),
            "ina_c": _scaled_s16(d, 6, 0.1)}


def decode_meas_energy(d):
    charge, energy = struct.unpack_from("<ii", d, 0)
    return {"charge_mah": charge, "energy_wh": energy / 100}


def decode_meas_io(d):
    inputs = _u16(d, 0)
    return {"inputs": {n: bool(inputs & (1 << i)) for i, n in enumerate(INPUTS)},
            "outputs": {n: bool(d[2] & (1 << i)) for i, n in enumerate(OUTPUTS)},
            "chop_on_ms": _u16(d, 4), "chop_switch_ons": _u16(d, 6)}


def decode_event(d):
    return {"code": _u16(d, 0), "severity": d[2], "seq_low": d[3], "value": struct.unpack_from("<i", d, 4)[0]}


def decode_command_reply(d):
    return {"command": d[0], "sequence": d[1], "result": d[2], "reason": d[3],
            "detail": struct.unpack_from("<I", d, 4)[0]}


def decode_param_reply(d, params=None):
    pid = _u16(d, 2)
    raw = struct.unpack_from("<I", d, 4)[0]
    typ = params[pid]["typ"] if params and pid in params else "s32"
    value = raw if typ == "u32" else struct.unpack_from("<i", d, 4)[0]
    return {"op": d[0] >> 4, "seq": d[0] & 15, "status": d[1], "id": pid, "value": value}


def encode_heartbeat(counter, linux_state, flags=0, mode=0):
    return struct.pack("<BBBBI", counter & 255, linux_state, flags, mode, 0)


def encode_time(unix_ms):
    return struct.pack("<Q", unix_ms)


def encode_command(command, sequence, args=b""):
    a = bytes(args)[:6]
    return bytes([command, sequence & 255]) + a + bytes(6 - len(a))


def encode_param_request(op, seq, pid=0, value=0):
    return bytes([(op << 4) | (seq & 15), 0]) + struct.pack("<HI", pid, value & 0xFFFFFFFF)


# ---- bulk services (ISO-TP) ------------------------------------------------------------------------------------
UPDATE_STATUS_DE = ["in Ordnung", "Antriebe nicht gesperrt oder Arme nicht als abgelegt gemeldet", "Programm zu groß", "beschäftigt",
                    "Flash-Fehler", "Prüfsumme falsch", "kein gültiges Programm", "Reihenfolge oder Versatz falsch"]
APP_DESC_MAGIC = 0xABCD5432


def version_text(v):
    return f"{v >> 16}.{v >> 8 & 255}.{v & 255}"


def parse_version(text):
    a, b, c = (int(x) for x in str(text).strip().split("."))
    if not all(0 <= x <= 255 for x in (b, c)) or not 0 <= a <= 65535:
        raise ValueError("Version außerhalb des Bereichs")
    return a << 16 | b << 8 | c


def image_version(image):
    """Version from the ESP-IDF app description in the image (offset 32 magic, offset 48 version text), or None."""
    if len(image) < 80 or image[0] != 0xE9 or struct.unpack_from("<I", image, 32)[0] != APP_DESC_MAGIC:
        return None
    text = image[48:80].split(b"\0")[0].decode("ascii", "replace")
    try:
        return parse_version(text.split("-")[0].lstrip("v"))
    except ValueError:
        return None


def decode_log_entry(d, events=None):
    seq, unix_s, uptime_ms, code, sev, state = struct.unpack_from("<IIIHBB", d, 0)
    meta = (events or {}).get(code, {})
    e = {"seq": seq, "unix_s": unix_s, "uptime_ms": uptime_ms, "code": code, "severity": sev,
         "severity_text": SEVERITY_DE[min(sev, 4)], "name": meta.get("name", hex(code)),
         "text": meta.get("bezeichnung", ""), "pmu_state": state & 15, "led_state": state >> 4}
    if meta.get("name") == "PARAM_CHANGED":
        pid, old, new, source = struct.unpack_from("<HiiB", d, 16)
        e.update(param_id=pid, old=old, new=new, source=source)
    else:
        bmv, bma, smv, mmv, mma, t20, t21, j15 = struct.unpack_from("<HhHHhhhh", d, 16)
        e.update(batt_v=None if bmv == INVALID_U16 else bmv / 1000, batt_a=None if bma == INVALID_S16 else bma / 100,
                 motion_v=None if mmv == INVALID_U16 else mmv / 1000, th20_c=None if t20 == INVALID_S16 else t20 / 10)
    return e


# ---- data recorder (contracts/hardware/pmu-recorder.md) ---------------------------------------------------------
REC_MAGIC, REC_HEADER = 0x52554D50, 64
REC_SAMPLE = {1: 24, 2: 26}                # bytes per sample; format 2 adds the voltage of wheels and lift
SAMPLE = struct.Struct("<HhHHhhhhhHBBBB")
TREND = struct.Struct("<IIIHHhhHhhhhBB")
REC_FIELDS = [("batt_v", "Akku (V)"), ("batt_a", "Akkustrom (A)"), ("sys_v", "Systembus (V)"),
              ("motion_v", "Motion-Bus (V)"), ("drive_v", "Räder und Lift (V)"), ("motion_a", "Antriebsstrom (A)"), ("charge_a", "Ladestrom (A)"),
              ("th20_c", "Platine TH20 (°C)"), ("th21_c", "Platine TH21 (°C)"), ("j15_c", "Bremswiderstand (°C)")]
OUTPUT_BITS = ["ESP_MAIN_HOLD", "ESP_MOTION_REQUEST", "ESP_MOTION_RESET", "WDI", "ESP_DRIVE_REQUEST"]


def _u(v, scale):
    return None if v == INVALID_U16 else round(v * scale, 3)


def _s(v, scale):
    return None if v == INVALID_S16 else round(v * scale, 3)


def decode_rec_list(r, events=None):
    out = []
    for i in range(r[2]):
        slot, seq, code, unix_s, size = struct.unpack_from("<BIHII", r, 3 + 15 * i)
        meta = (events or {}).get(code, {})
        out.append({"slot": slot, "seq": seq, "code": code, "name": meta.get("name", hex(code)),
                    "text": meta.get("bezeichnung", ""), "unix_s": unix_s, "size": size})
    return out


def decode_sample(d, off=0, fmt=2):
    b, ba, sv, mv, ma, ca, t20, t21, j15, inputs, st, mo, rq, io = SAMPLE.unpack_from(d, off)
    return {"batt_v": _u(b, 0.001), "batt_a": _s(ba, 0.01), "sys_v": _u(sv, 0.001), "motion_v": _u(mv, 0.001),
            "drive_v": _u(_u16(d, off + 24), 0.001) if fmt >= 2 else None, "motion_a": _s(ma, 0.01), "charge_a": _s(ca, 0.01), "th20_c": _s(t20, 0.1), "th21_c": _s(t21, 0.1),
            "j15_c": _s(j15, 0.1), "inputs": inputs, "pmu_state": st & 15, "led_state": st >> 4,
            "motion_state": mo & 15, "uv_stage": mo >> 4 & 3, "temp_stage": mo >> 6, "requests": rq,
            "current_stage": io & 3, "outputs": io >> 2 & 31}


def decode_recording(img, events=None):
    """Header and both blocks of a fault recording; checks both CRCs. Times in s relative to the trigger."""
    h = img[:REC_HEADER]
    magic, fmt, ssize, seq, code, sev, _, unix_s, uptime_ms, nf, pf, ns, ps, tf, ts, fw, tcrc, size, dcrc = \
        struct.unpack_from("<IHHIHBBIIHHHHHHIIII", h, 0)
    if magic != REC_MAGIC or REC_SAMPLE.get(fmt) != ssize:
        raise ValueError("keine Aufzeichnung im erwarteten Format")
    header_ok = struct.unpack_from("<I", h, 60)[0] == zlib.crc32(h[:60]) & 0xFFFFFFFF
    data_ok = len(img) >= size and zlib.crc32(img[REC_HEADER:size]) & 0xFFFFFFFF == dcrc
    meta = (events or {}).get(code, {})

    def block(start, n, period_ms, trigger):
        rows = [decode_sample(img, start + ssize * i, fmt) for i in range(n)]
        cols = {k: [r[k] for r in rows] for k in rows[0]} if rows else {}
        cols["t"] = [round((i - trigger) * period_ms / 1000, 3) for i in range(n)]
        return {"period_ms": period_ms, "trigger_index": trigger, "samples": n, "columns": cols}

    return {"seq": seq, "code": code, "name": meta.get("name", hex(code)), "text": meta.get("bezeichnung", ""),
            "severity": sev, "unix_s": unix_s, "uptime_ms": uptime_ms, "firmware_version": version_text(fw),
            "table_crc": tcrc, "size": size, "header_ok": header_ok, "data_ok": data_ok,
            "fast": block(REC_HEADER, nf, pf, tf), "slow": block(REC_HEADER + ssize * nf, ns, ps, ts)}


def recording_csv(rec):
    """Both blocks as one table (semicolon, decimal comma) for a spreadsheet."""
    cols = ["block", "t"] + [k for k, _ in REC_FIELDS] + ["inputs", "pmu_state", "motion_state", "uv_stage",
                                                         "temp_stage", "current_stage", "requests", "outputs"]
    head = ["Block", "Zeit zum Auslöser (s)"] + [t for _, t in REC_FIELDS] + [
        "Eingänge", "PMU-Zustand", "Antriebe", "Unterspannung", "Temperatur", "Strom", "Bitten", "Ausgänge"]
    lines = [f"# Aufzeichnung {rec['seq']}: {rec['text'] or rec['name']} (0x{rec['code']:04X}), "
             f"Firmware {rec['firmware_version']}, Prüfsummen {'in Ordnung' if rec['header_ok'] and rec['data_ok'] else 'FEHLERHAFT'}",
             ";".join(head)]
    for name in ("fast", "slow"):
        c = rec[name]["columns"]
        for i in range(rec[name]["samples"]):
            row = []
            for k in cols:
                v = "fein" if k == "block" and name == "fast" else "grob" if k == "block" else c[k][i]
                row.append("" if v is None else str(v).replace(".", ","))
            lines.append(";".join(row))
    return "\n".join(lines) + "\n"


def decode_trend_entry(d, off=0):
    seq, unix_s, up_s, bmin, bmean, amax, amean, mv, mamax, tmax, jmax, cmean, st, mo = TREND.unpack_from(d, off)
    return {"seq": seq, "unix_s": unix_s, "uptime_s": up_s, "batt_min_v": _u(bmin, 0.001),
            "batt_mean_v": _u(bmean, 0.001), "batt_max_a": _s(amax, 0.01), "batt_mean_a": _s(amean, 0.01),
            "motion_mean_v": _u(mv, 0.001), "motion_max_a": _s(mamax, 0.01), "board_max_c": _s(tmax, 0.1),
            "j15_max_c": _s(jmax, 0.1), "charge_mean_a": _s(cmean, 0.01), "pmu_state": st & 15,
            "motion_state": mo & 15, "uv_stage": mo >> 4 & 3, "temp_stage": mo >> 6}
