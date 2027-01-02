"""Pure conversions from the PMU service status to ROS message contents. No ROS imports, tested without ROS."""
import math

NAN = float("nan")
# sensor_msgs/BatteryState constants
STATUS_CHARGING, STATUS_DISCHARGING, STATUS_NOT_CHARGING = 1, 2, 3
TECHNOLOGY_LION = 2
HEALTH_UNKNOWN = 0
DESIGN_CAPACITY_AH = 17.5          # BAT-001, 10S7P
# diagnostic_msgs/DiagnosticStatus levels
OK, WARN, ERROR, STALE = 0, 1, 2, 3
SEVERITY_LEVEL = [OK, WARN, ERROR, ERROR, ERROR]   # info, warnung, stopp, fehler, abschalten
ARMS_FREE_S = 0.5                 # an arm that has been silent for longer is not free
PERMIT_LOOP_OPEN = 5               # inhibit bit PERMIT_LOOP (contracts/hardware/pmu-can-interface.md)


def _num(x):
    return NAN if x is None else float(x)


def battery(snapshot):
    """Field values of sensor_msgs/BatteryState. ROS convention: current negative while discharging."""
    m = snapshot.get("meas") or {}
    st = snapshot.get("status") or {}
    out_a, in_a = m.get("batt_a"), m.get("charge_a")
    current = NAN if out_a is None else (in_a or 0.0) - out_a
    charging = "Laden" in st.get("requests", [])
    supplied = "STATION_SUPPLY" in st.get("request_codes", [])      # the battery rests, only the PMU itself draws on it
    soc = m.get("soc_pct")
    return {"voltage": _num(m.get("batt_v")), "current": current, "charge": NAN, "capacity": NAN,
            "design_capacity": DESIGN_CAPACITY_AH, "percentage": NAN if soc is None else soc / 100.0,
            "temperature": NAN,
            "power_supply_status": STATUS_CHARGING if charging else
            (STATUS_DISCHARGING if not math.isnan(current) and current < 0 and not supplied else STATUS_NOT_CHARGING),
            "power_supply_health": HEALTH_UNKNOWN, "power_supply_technology": TECHNOLOGY_LION,
            "present": bool(snapshot.get("connected")), "location": "dummy, not measured" if snapshot.get("dummy") else "main"}


def arms_free(arms, now):
    """Every arm has said so within the last 0.5 s; arms: (free, when) of each (contracts/hardware/pmu-arms-hold.md)."""
    return all(free and now - at <= ARMS_FREE_S for free, at in arms)


def emergency_stop(snapshot):
    """True while the emergency-stop loop at J22 is open (pressed or broken), None if nobody knows."""
    bits = (snapshot.get("status") or {}).get("inhibit_bits")
    return None if not snapshot.get("connected") or bits is None else PERMIT_LOOP_OPEN in bits


def diagnostic(snapshot):
    """(level, message, [(key, value), ...]) for one diagnostic_msgs/DiagnosticStatus named "PMU"."""
    st = snapshot.get("status")
    if not snapshot.get("connected") or not st:
        return STALE, "PMU antwortet nicht", []
    level = OK
    if st["led_name"] == "FAULT" or st["pmu_state_text"] == "Fehler":
        level = ERROR
    elif st["inhibit"] or st["uv_stage"] or st["temp_stage"] or st["current_stage"] or st["ov_warning"]:
        level = WARN
    m = snapshot.get("meas") or {}
    last = snapshot.get("last_motion_enable") or {}
    values = [("PMU", st["pmu_state_text"]), ("LED", st["led_text"]), ("Antriebe", st["motion_text"]),
              ("Sperrgründe", ", ".join(st["inhibit"]) or "keine"), ("Bitten an Linux", ", ".join(st["requests"]) or "keine"),
              ("Unterspannungsstufe", str(st["uv_stage"])), ("Temperaturstufe", str(st["temp_stage"])),
              ("Stromstufe", str(st["current_stage"])), ("Ungespeicherte Einstellungen", "ja" if st["unsaved"] else "nein"),
              ("Akku (V)", "" if m.get("batt_v") is None else f"{m['batt_v']:.2f}"),
              ("Ladezustand (%)", "" if m.get("soc_pct") is None else f"{m['soc_pct']:.1f}"),
              ("Linux-Zustand an die PMU", snapshot.get("linux", {}).get("state", "")),
              ("Zuletzt freigegeben von", last.get("source", "")),
              # machine-readable, for the lifecycle manager (contracts/ros/pmu-linux.md)
              ("pmu_state", st.get("pmu_state_name", "")), ("motion_state", st.get("motion_name", "")),
              ("pmu_fault_active", "true" if 14 in st.get("inhibit_bits", []) else "false"),
              ("request_codes", ",".join(st.get("request_codes", []))),
              ("uv_stage", str(st["uv_stage"])), ("temp_stage", str(st["temp_stage"])),
              ("current_stage", str(st["current_stage"])),
              ("motion_bus_v", "" if m.get("motion_v") is None else f"{m['motion_v']:.2f}"),
              ("inhibit_bits", ",".join(str(b) for b in st.get("inhibit_bits", []))),
              ("estop_seq", "" if snapshot.get("estop_seq") is None else str(snapshot["estop_seq"])),
              # contracts/hardware/pmu-arms-hold.md: have wheels and lift power; do the arms keep theirs if the computer fails
              ("drive_power", snapshot.get("drive_power") or ""), ("hold", snapshot.get("hold") or ""),
              ("dummy", "true" if snapshot.get("dummy") else "false")]           # true: switches and measures nothing (docs/runbooks/pmu-dummy.md)
    return level, f"{'PMU-Dummy, schaltet nichts: ' if snapshot.get('dummy') else ''}{st['pmu_state_text']}, Antriebe {st['motion_text']}", values


def event(e):
    """(level, name, message, [(key, value)]) for one PMU event as diagnostic_msgs/DiagnosticStatus."""
    return (SEVERITY_LEVEL[min(e.get("severity", 0), 4)], f"PMU 0x{e['code']:04X} {e.get('name', '')}",
            e.get("text") or e.get("name", ""), [("Wert", str(e.get("value", ""))), ("Schwere", e.get("severity_text", ""))])
