"""CAN frames of contracts/hardware/pmu-can-interface.md, Linux side. Pure functions, no I/O.

All frames have 8 data bytes, little endian. Parameter and event tables come from the contract YAML files, the
table checksum from the same function the firmware generator uses (tools/contracts/check_pmu_parameters.py).
"""
import importlib.util
import struct
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CONTRACTS = REPO / "contracts" / "hardware"

ID_EVENT, ID_HEARTBEAT, ID_STATUS, ID_COMMAND, ID_COMMAND_REPLY = 0x300, 0x301, 0x302, 0x303, 0x304
ID_TIME_SYNC = 0x308
ID_MEAS_BATTERY, ID_MEAS_BUSES, ID_MEAS_TEMPERATURES, ID_MEAS_ENERGY, ID_MEAS_IO = 0x310, 0x311, 0x312, 0x313, 0x314
ID_PARAM_REQUEST, ID_PARAM_REPLY = 0x320, 0x321
ID_ISOTP_REQUEST, ID_ISOTP_RESPONSE = 0x330, 0x331
PMU_RANGE = range(0x300, 0x340)

INVALID_U16, INVALID_S16 = 0xFFFF, 0x7FFF

LIFECYCLE = ["UNKNOWN", "BOOTING", "SELF_TEST", "READY", "READY_LIMITED", "OPERATING", "FAULT", "SHUTTING_DOWN"]
LIFECYCLE_DE = ["unbekannt", "startet", "Selbsttest", "bereit", "eingeschränkt bereit", "in Betrieb", "Fehler",
                "fährt herunter"]
PMU_STATE_DE = ["startet", "wartet auf Linux", "läuft", "fährt herunter", "Fehler", "Update"]
MOTION_STATE_DE = ["gesperrt", "prüft Schalter", "gibt frei", "freigegeben", "stoppt geordnet"]
HB_FLAGS = {"MOTION_IDLE": 1, "ARMS_PARKED": 2, "DRIVES_OFF": 4, "SERVICE_SESSION": 8}
REQUESTS_DE = ["Arme ablegen", "Antriebe abschalten", "zur Ladestation", "Herunterfahren angefordert",
               "Last verringern", "Laden"]
INHIBIT_DE = ["kein Lebenszeichen von Linux", "Linux nicht bereit", "Fehler wartet auf Quittung", "Laden",
              "Chopper nicht bereit", "Not-Halt-Schleife offen", "Unterspannung", "Überspannung", "Temperatur",
              "Motion-Schalter defekt", "Startverzögerung", "Einstellungssatz ungültig", "Update läuft",
              "Herunterfahren", "Fehler aktiv"]
SEVERITY_DE = ["Info", "Warnung", "Stopp", "Fehler", "Abschalten"]
INPUTS = ["MAIN_FAULT_ESP_N", "MOTION_FLT_ESP_N", "MOTION_TEMP_FLT_ESP_N", "CHOP_FAULT_ESP_N", "CHOP_ACTIVE_N",
          "INA_ALERT_N", "MOTION_ARMED_SENSE", "MOTION_PERMIT_SENSE", "CHOP_READY_GPIO_N", "PC_EFUSE_FAULT_GPIO_N",
          "BUTTON_INT_N"]
OUTPUTS = ["ESP_MAIN_HOLD", "ESP_MOTION_REQUEST", "ESP_MOTION_RESET", "ESP_WDI"]

COMMANDS = {"MOTION_ENABLE": 0x01, "MOTION_STOP_PLANNED": 0x02, "MOTION_STOP_NOW": 0x03, "SHUTDOWN_REQUEST": 0x10,
            "POWEROFF_READY": 0x11, "FAULT_ACKNOWLEDGE": 0x20, "CALIBRATE_BUS_ADC": 0x30,
            "CALIBRATE_HALL_ZERO": 0x31, "PMU_RESTART": 0x40, "LED_TEST": 0x41, "UPDATE_CONFIRM": 0x50}
COMMAND_RESULT_DE = ["angenommen", "erledigt", "abgelehnt", "unbekannter Befehl", "falsches Argument"]
PARAM_OPS = {"READ": 1, "WRITE": 2, "READ_STORED": 3, "READ_START": 4, "SAVE_ALL": 7, "REVERT_ALL": 8,
             "RESTORE_START": 9}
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
    events = chk.yaml.safe_load((CONTRACTS / "pmu-events.yaml").read_text(encoding="utf-8"))["ereignisse"]
    params = {p["id"]: dict(p, typ=p.get("typ", "s32"), zugriff=p.get("zugriff", "rw")) for p in data["parameter"]}
    return params, {e["code"]: e for e in events}, chk.table_crc32(data["parameter"])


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
            "requests": _bits(d[3], REQUESTS_DE), "inhibit_bits": [b for b in range(16) if inhibit & (1 << b)],
            "inhibit": _bits(inhibit, INHIBIT_DE), "uv_stage": d[6] & 3, "temp_stage": (d[6] >> 2) & 3,
            "current_stage": (d[6] >> 4) & 3, "ov_warning": bool(d[6] & 0x40), "unsaved": bool(d[6] & 0x80),
            "active_events": d[7]}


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
    return bytes([counter & 255, linux_state, flags, mode, 0, 0, 0, 0])


def encode_time(unix_ms):
    return struct.pack("<Q", unix_ms)


def encode_command(command, sequence, args=b""):
    a = bytes(args)[:6]
    return bytes([command, sequence & 255]) + a + bytes(6 - len(a))


def encode_param_request(op, seq, pid=0, value=0):
    return bytes([(op << 4) | (seq & 15), 0]) + struct.pack("<HI", pid, value & 0xFFFFFFFF)


# ---- bulk services (ISO-TP) ------------------------------------------------------------------------------------
UPDATE_STATUS_DE = ["in Ordnung", "Antriebe nicht gesperrt oder Arme nicht abgelegt", "Programm zu groß", "beschäftigt",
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
