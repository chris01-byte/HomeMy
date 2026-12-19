# PMU Linux-Side Contract

Status: proposed (2026-12-19). Owner: HomeMy platform. Part of `system-lifecycle.md` (heartbeat, shutdown, diagnostics) and `../hardware/pmu-can-interface.md` (CAN messages). Decisions: `docs/decisions/2026-12-19-pmu-linux-integration.md`.

Implemented in `src/homemy_pmu_service` (service, local interface, poweroff step) and `src/homemy_pmu_bridge` (ROS 2 node); tested against the simulated PMU only. The systemd units in `deployment/systemd` are templates, not installed.

## Processes

| Process | Role |
|---|---|
| `homemy-pmu.service` (`homemy_pmu_service`) | The only Linux program that sends to the PMU. Heartbeat, time, commands, parameters, update; service page; local interface for the robot software. Runs without ROS. |
| `pmu_bridge` (`homemy_pmu_bridge`, ROS 2 Jazzy) | Forwards the lifecycle state and motion flags to the service; publishes battery state, PMU status, diagnostics and events; offers motion and shutdown services. |
| lifecycle manager (`homemy_boot_manager`) | Decides the lifecycle state and runs the controlled shutdown (`lifecycle-manager.md`). |
| `homemy-pmu-poweroff.service` | Last step of a Linux poweroff: SHUTDOWN_REQUEST and POWEROFF_READY. Not on reboot. |

## Liveness Chain

The heartbeat to the PMU carries the state of the whole chain, not only of the service:

| Situation | Lifecycle state in the heartbeat | Effect at the PMU |
|---|---|---|
| No robot software connected since the service started | SELF_TEST | motion inhibited, LED "Selbsttest" |
| Lifecycle state from the bridge younger than 0.5 s | that state | as reported |
| Bridge reports stopped (> 0.5 s) | FAULT | motion locked, LED red |
| Bridge receives no lifecycle state for `lifecycle_timeout_s` (0.5 s) | bridge sends FAULT | as above |
| Bridge started, no lifecycle state received yet | BOOTING (or `fixed_lifecycle_state` while no lifecycle manager exists) | motion inhibited |
| Service stopped or Linux down | no heartbeat | HEARTBEAT_LOST, motion locked; after `linux_lost_poweroff_min` (10 min) the PMU switches off |

Bench and simulation use a fixed state instead (`--linux-state`, `--linux-source fixed`).

## Local Interface

Unix socket `/run/homemy/pmu.sock` (mode 0660, directory of the service account; outside systemd `$XDG_RUNTIME_DIR/homemy-pmu.sock`). One JSON object per line.

| Request | Answer |
|---|---|
| `{"op": "lifecycle", "state": "READY", "flags": ["MOTION_IDLE", "ARMS_PARKED", "DRIVES_OFF"]}` at least every 0.2 s | none |
| `{"op": "command", "id": n, "command": C, "source": "ros"}` | `{"op": "reply", "id": n, "ok": true, "result": {...}}` |
| `{"op": "subscribe"}` | `{"op": "status", ...}` every 0.2 s (same content as the service page), `{"op": "event", ...}` per PMU event |
| `{"op": "shutdown_takeover"}` | none; the robot software handles a PMU shutdown request itself for 60 s |
| anything invalid | `{"op": "error", "id": n, "error": text}` |

Commands allowed here: MOTION_ENABLE, MOTION_STOP_PLANNED, MOTION_STOP_NOW, FAULT_ACKNOWLEDGE, SHUTDOWN_REQUEST, LED_TEST. Calibration, PMU restart, update confirmation and POWEROFF_READY stay with the service page, the update procedure and the poweroff unit.

**Command sources (owner decision 2026-12-19):** the robot software and the service page may both enable motion at any time; stopping is always allowed from both. Every command is logged with its source (service journal; `last_motion_enable` in the status, shown on the page and in `/pmu/status`). Residual risk: one source can enable while the other does not expect it.

## ROS 2 Interface

| Name | Type | Content |
|---|---|---|
| `/homemy/lifecycle_state` (in) | `std_msgs/String` | BOOTING, SELF_TEST, READY, READY_LIMITED, OPERATING, FAULT, SHUTTING_DOWN; at least 5 Hz |
| `/homemy/motion_flags` (in) | `std_msgs/UInt8` | bit 0 no motion requested, bit 1 arms parked, bit 2 drives off |
| `/pmu/battery` | `sensor_msgs/BatteryState`, 5 Hz | voltage, current (ROS sign: negative while discharging; charge minus discharge), percentage (NaN while the capacity is not learned), charging status, design capacity 17.5 Ah |
| `/pmu/status` | `diagnostic_msgs/DiagnosticStatus`, 5 Hz | level (OK, WARN with an inhibit or a warning stage, ERROR with FAULT, STALE without PMU), PMU and motion state, inhibit reasons, requests to Linux and stages as German text, last enable source; machine-readable keys `pmu_state`, `motion_state`, `pmu_fault_active`, `request_codes` (PARK_ARMS, DRIVES_OFF, GO_TO_DOCK, SHUTDOWN_PENDING, REDUCE_LOAD, CHARGING), `inhibit_bits` |
| `/diagnostics` | `diagnostic_msgs/DiagnosticArray`, 1 Hz | the same as "homemy: PMU" |
| `/pmu/events` | `diagnostic_msgs/DiagnosticStatus` | one per PMU event: name "PMU 0xCODE NAME", German text, value |
| `/pmu/motion_enable`, `/pmu/motion_stop_planned`, `/pmu/motion_stop_now`, `/pmu/fault_acknowledge`, `/pmu/shutdown` | `std_srvs/Trigger` | success and the PMU's answer as text, e.g. "abgelehnt: Einstellungssatz ungültig" |

Standard message types for now; dedicated `homemy_interfaces` messages replace them once that package exists.

## Shutdown and Restart

- **PMU asks** (button, undervoltage stage 3, temperature, idle, motion switch defect): status request SHUTDOWN_PENDING. The lifecycle manager enters SHUTTING_DOWN, stops motion as planned, waits for LOCKED and powers Linux off (`lifecycle-manager.md`); `pmu_bridge` sends `shutdown_takeover`. Without the manager the service can do the poweroff itself (`--poweroff-on-request`, 10 s after the request).
- **Linux powers off** (any reason): `homemy-pmu-poweroff.service` runs after the file systems are unmounted and sends SHUTDOWN_REQUEST and POWEROFF_READY; the PMU switches off `poweroff_after_ready_ms` (10 s) later.
- **Linux reboots:** nothing is sent. The PMU sees the heartbeat missing (LED red, motion locked) and stays on; Linux returns well within `linux_lost_poweroff_min`.
- **Linux hangs or crashed:** no heartbeat; after `linux_lost_poweroff_min` (start 10 min, 3–120) the PMU switches off by itself (LINUX_LOST_POWEROFF).

## Validation

`src/homemy_pmu_service/test/test_local_api.py` (lifecycle state, commands and sources, refused commands, invalid input, FAULT within 1.5 s after the reports stop, poweroff on request and takeover, POWEROFF_READY switches the PMU off), `src/homemy_pmu_bridge/test` (conversions; chain simulated PMU → service → ROS node → ROS participant: battery state, refused and accepted enable via ROS, stop, FAULT when the lifecycle state stops), firmware `test_app.c` (switch-off after 10 min without heartbeat, a one-minute gap is tolerated). Not tested: systemd units, real CAN, ROS on the robot computer.

## Rollback

Start the service without the local interface (`--api-socket ''`) and with a fixed state; stop `pmu_bridge`. Without any heartbeat the PMU keeps motion locked and switches off after `linux_lost_poweroff_min`.
