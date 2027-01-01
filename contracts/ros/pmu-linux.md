# PMU Linux-Side Contract

Status: proposed (2026-12-23). Owner: HomeMy platform. Part of `system-lifecycle.md` (heartbeat, shutdown, diagnostics) and `../hardware/pmu-can-interface.md` (CAN messages). Decisions: `docs/decisions/2026-12-19-pmu-linux-integration.md`.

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
| Bridge silent (> 0.5 s) or its connection closed, for at least 1 s; motion locked or still starting | FAULT | motion stays or gets locked, LED red |
| The same with motion enabled | arms first, see below, for at most 4 s without the bridge | planned stop, then locked, LED red |
| Bridge receives no lifecycle state for `lifecycle_timeout_s` (0.5 s) and sends SILENT instead of a state | as above, with motion enabled until the PMU has locked | as above |
| Bridge started, no lifecycle state received yet | BOOTING (or `fixed_lifecycle_state` while no lifecycle manager exists) | motion inhibited |
| `motion_flags` older than 0.5 s, running number going back, or new start identifier (open: needs the `homemy_interfaces` message) | bridge sends FAULT, then SELF_TEST; a new enable is needed | motion locked |
| CAN disturbed | frames are dropped, shown as `link_error` and never sent later; the heartbeat goes on as soon as the bus allows | HEARTBEAT_LOST while it lasts |
| Fixed state for the bench (`--linux-state`) | that state, no flags: only the robot software knows where the arms are | a planned stop ends after `arms_park_max_ms` |
| Service stopped or Linux down | no heartbeat | HEARTBEAT_LOST, motion locked, or free arms hold ([`pmu-arms-hold.md`](../hardware/pmu-arms-hold.md)); after `linux_lost_poweroff_min` (10 min) the PMU switches off |

Bench and simulation use a fixed state instead (`--linux-state`, `--linux-source fixed`).

**Arms first (owner decision 2026-12-24, `docs/decisions/2026-12-24-silent-robot-software.md`).** FAULT locks motion at once, and raised arms drop. When the robot software falls silent while motion is enabled, or reports BOOTING or SELF_TEST because it has just started again, the service sends MOTION_STOP_PLANNED and keeps the last ready state in the heartbeat until motion is LOCKED; only then FAULT or the reported state follows. The time is limited:

- as long as the PMU itself waits for the arms (`arms_park_max_ms`, 20 s; the service ends it after 32 s in any case, `ARMS_FIRST_S`) while `pmu_bridge` is there, because it carries PARK_ARMS to the motion controller and its flags back;
- 4 s (`BRIDGE_BACK_S`) after its last word, because without it nobody hears PARK_ARMS and the wheels may still turn. If it comes back later, motion has locked at once and raised arms have dropped. So everything is made for its return: systemd starts it again after 0.5 s and with priority (`Nice=-10`), then it needs 0.3 s even on a busy computer instead of 1.4 s, the service takes a new bridge after 1 s, and the other programs hear it within 1 s more (`deployment/systemd/fastdds.xml`). Until 2026-12-26 only 3.5 s counted, and without priority it once took 3.9 s (GitHub).

A FAULT that the lifecycle manager reports itself still locks at once: it does so only when the arms are down or nobody can lay them down. Without any heartbeat (service or computer dead) the PMU locks after 0.5 s as before.

**While the arms are free** ([`pmu-arms-hold.md`](../hardware/pmu-arms-hold.md), off as delivered) none of these time limits is needed: the service reports at once what it knows, the PMU takes the power from wheels and lift, and the arms keep theirs until they are down, at most `arms_hold_max_min`.

## Local Interface

Only one program may send to the PMU: the service and the update command take the name `homemy-pmu-sender-<interface>` (abstract Unix socket) before the first frame and refuse to start if it is taken; only `poweroff-ready` does without. If the service loses one of its two threads, the process ends and systemd starts it again. Without the PMU for 5 min Linux shuts down by itself (lifecycle manager, open).

Unix socket `/run/homemy/pmu.sock` (mode 0660, directory of the service account; outside systemd `$XDG_RUNTIME_DIR/homemy-pmu.sock`). One JSON object per line. The first connection that reports a lifecycle state keeps that role until it closes. Commands of one connection are carried out in order and do not hold up its lifecycle messages.

| Request | Answer |
|---|---|
| `{"op": "lifecycle", "state": "READY", "flags": ["MOTION_IDLE", "ARMS_PARKED", "DRIVES_OFF"]}` at least every 0.2 s | none |
| `{"op": "arms_free", "free": true}` from the arms, forwarded by `pmu_bridge` ([`pmu-arms-hold.md`](../hardware/pmu-arms-hold.md)) at least every 0.5 s | none; `hold` in the status |
| `{"op": "command", "id": n, "command": C, "source": "ros"}` | `{"op": "reply", "id": n, "ok": true, "result": {...}}` |
| `{"op": "subscribe"}` | `{"op": "status", ...}` every 0.2 s and when `hold` or `drive_power` changes (same content as the service page), `{"op": "event", ...}` per PMU event |
| `{"op": "motors_had_no_power"}` from `pmu_bridge`, only with the dummy (below) | none; an error from a real PMU |
| `{"op": "shutdown_takeover"}` | none; the robot software handles a PMU shutdown request itself. Valid for 10 s, repeated every 2 s, sent only while the lifecycle manager is alive |
| anything invalid | `{"op": "error", "id": n, "error": text}` |

Commands allowed here: MOTION_ENABLE, MOTION_STOP_PLANNED, MOTION_STOP_NOW, DRIVE_STOP_NOW, FAULT_ACKNOWLEDGE, SHUTDOWN_REQUEST, LED_TEST. Calibration, SERVICE_CLEAR (stored defects), PMU restart, update confirmation and POWEROFF_READY stay with the service page, the update procedure and the poweroff unit.

**Command sources (owner decision 2026-12-19, confirmed on 2026-12-23 for the time after a stop by a person):** the robot software and the service page may both enable motion at any time; stopping is always allowed from both. A stop by a person therefore does not hold: whoever works on the robot keeps the emergency stop latched or disconnects the battery. Stopping also works with an expired login of the service page. If the parameter table of the PMU differs from the contract, only reading and stopping is possible. Every command is logged with its source (service journal; `last_motion_enable` in the status, shown on the page and in `/pmu/status`). Residual risk: one source can enable while the other does not expect it. **After an emergency stop** the robot software asks for the enable only for a new order by a person, never in the middle of the interrupted one (owner decision 2026-12-24, `docs/decisions/2026-12-24-after-an-emergency-stop.md`). The PMU does not check this, and the robot software does not do it yet.

**Was there an emergency stop? (`estop_seq`, owner decision 2026-12-24)** Once the button is released, nothing in `/pmu/status` shows it any more, and the reason of the last lock would mislead: a heartbeat lost during the stop is logged after it. `/pmu/status` therefore carries `estop_seq`, the number in the PMU log of the last opening of the emergency-stop loop. Whoever carries out an order notes the number at its beginning and compares it before every further MOTION_ENABLE within the same order:

| `estop_seq` | Meaning | The order |
|---|---|---|
| the same number, also 0 (the log holds none) | no emergency stop since | may enable again by itself |
| another number | an emergency stop came in between | has ended; the next enable belongs to a new order by a person |
| empty, or `/pmu/status` without values | not known: for a moment after every lock, after a start of the PMU service or the PMU, and without the PMU | waits, enables nothing |

Compare for equality only. The service reads the number from the log of the PMU, whose numbers never run backwards (`../hardware/pmu-can-interface.md`), so it outlives a restart of `pmu_bridge`, the service, the computer and the PMU. The PMU itself does not check any of this.

## ROS 2 Interface

| Name | Type | Content |
|---|---|---|
| `/homemy/lifecycle/state` (in) | `std_msgs/String` | BOOTING, SELF_TEST, READY, READY_LIMITED, OPERATING, FAULT, SHUTTING_DOWN; at least 5 Hz |
| `/homemy/motion_flags` (in) | `std_msgs/UInt8` | bit 0 no motion requested, bit 1 arms parked, bit 2 drives off |
| `/arm/frei` (in); with a second arm one topic each: parameter `arms_free_topics` | `std_msgs/Bool`, 10 Hz | every arm has clearance ([`pmu-arms-hold.md`](../hardware/pmu-arms-hold.md)) |
| `/pmu/battery` | `sensor_msgs/BatteryState`, 5 Hz | voltage, current (ROS sign: negative while discharging; charge minus discharge), percentage (NaN while the capacity is not learned), charging status, design capacity 17.5 Ah |
| `/pmu/status` | `diagnostic_msgs/DiagnosticStatus`, 5 Hz | level (OK, WARN with an inhibit or a warning stage, ERROR with FAULT, STALE without PMU), PMU and motion state, inhibit reasons, requests to Linux and stages as German text, last enable source; machine-readable keys `pmu_state`, `motion_state`, `pmu_fault_active`, `request_codes` (PARK_ARMS, DRIVES_OFF, GO_TO_DOCK, SHUTDOWN_PENDING, REDUCE_LOAD, CHARGING, STATION_SUPPLY), `inhibit_bits`, `uv_stage`, `temp_stage`, `current_stage`, `motion_bus_v`, `estop_seq` (above), `drive_power` and `hold` ([`pmu-arms-hold.md`](../hardware/pmu-arms-hold.md)), `dummy` (`true`: see below). Who carries out which request: `motion-control.md` |
| `/diagnostics` | `diagnostic_msgs/DiagnosticArray`, 1 Hz | the same as "homemy: PMU" |
| `/homemy/safety/estop` | `std_msgs/Bool`, 5 Hz | true while the emergency-stop loop at J22 is open, that is pressed or broken (inhibit bit 5). Sent only while the PMU answers and its service delivers a status younger than 1 s; otherwise nothing is sent and the motion gate closes (`motion-gate.md`). Information only: the loop itself locks motion in hardware |
| `/pmu/events` | `diagnostic_msgs/DiagnosticStatus` | one per PMU event: name "PMU 0xCODE NAME", German text, value |
| `/pmu/motion_enable`, `/pmu/motion_stop_planned`, `/pmu/motion_stop_now`, `/pmu/drive_stop_now` (only wheels and lift), `/pmu/fault_acknowledge`, `/pmu/shutdown` | `std_srvs/Trigger` | success and the PMU's answer as text, e.g. "abgelehnt: Einstellungssatz ungültig" |

Standard message types for now; dedicated `homemy_interfaces` messages replace them once that package exists.

## The Dummy on a Robot Without a PMU

Owner request of 2026-12-29 ([decision](../../docs/decisions/2026-12-29-pmu-dummy.md), [runbook](../../docs/runbooks/pmu-dummy.md)). The PMU service runs with `--dummy` against the simulated PMU on the same computer; `pmu_dummy.launch.py` of `homemy_pmu_dummy` starts both with `pmu_bridge` and the lifecycle manager. Everything in this contract holds, except:

- **Nothing is switched or measured.** `motion_state`, `drive_power`, `hold`, voltages and currents describe the simulated board. LOCKED does not mean that the motors have no power. `/pmu/status` carries `dummy` = `true`, `/pmu/battery` the location "dummy, not measured", and the page a red notice. Whoever acts on the power of the motors has to look at `dummy`.
- **Emergency stop:** only the switch of the robot takes the power from the motors, and it tells nobody. `pmu_bridge` hears from the drive (`motors_on_since` in `/homemy/drivebase/state_json`, first value ignored as in `motion-gate.md`, rule 6) that they were without power, and the dummy then opens its emergency-stop loop for 1 s: motion LOCKED, `/homemy/safety/estop` true, another `estop_seq`. Until the motors are back the software knows only that the drive does not answer.
- **Setting up:** a new dummy saves its start values and acknowledges the missing parameter set by itself. The real PMU leaves that to a person.
- **A dead computer** takes the dummy with it: no motion lock, no switch-off after `linux_lost_poweroff_min`. A person stands at the emergency stop.
- **Shutdown:** the launch file leaves the computer on unless it is started with `poweroff:=true`.

## Shutdown and Restart

- **PMU asks** (button, undervoltage stage 3, temperature, idle, motion switch defect): status request SHUTDOWN_PENDING. The lifecycle manager enters SHUTTING_DOWN, stops motion as planned, waits for LOCKED and powers Linux off (`lifecycle-manager.md`); `pmu_bridge` sends `shutdown_takeover`. Without the manager the service can do the poweroff itself (`--poweroff-on-request`, 10 s after the request).
- **Linux powers off** (any reason): `homemy-pmu-poweroff.service` runs after the file systems are unmounted and sends SHUTDOWN_REQUEST and POWEROFF_READY; the PMU switches off `poweroff_after_ready_ms` (10 s) later.
- **Linux reboots:** nothing is sent. The PMU sees the heartbeat missing (LED red, motion locked, or only wheels and lift off while the arms hold) and stays on; Linux returns well within `linux_lost_poweroff_min`.
- **Work on the computer without Linux** (BIOS, USB stick): switch the robot off and on first and do not let Linux start; the 10 min below only count after a first heartbeat. See `deployment/systemd/README.md`.
- **Linux hangs or crashed:** no heartbeat; after `linux_lost_poweroff_min` (start 10 min, 3–120) the PMU switches off by itself (LINUX_LOST_POWEROFF).

## Validation

`src/homemy_pmu_service/test/test_local_api.py` (lifecycle state, commands and sources, refused commands, invalid input, FAULT within 1.5 s after the reports stop, poweroff on request and takeover, POWEROFF_READY switches the PMU off), `src/homemy_pmu_bridge/test` (conversions; chain simulated PMU → service → ROS node → ROS participant: battery state, refused and accepted enable via ROS, stop, FAULT when the lifecycle state stops), firmware `test_app.c` (switch-off after 10 min without heartbeat, a one-minute gap is tolerated). Not tested: systemd units, real CAN, ROS on the robot computer.

The dummy: `test_local_api.py` (setting up, the word of the drive, refused by a real PMU) and `src/homemy_pmu_dummy/test` (real drive driver and motion gate, simulated motors).

## Rollback

Start the service without the local interface (`--api-socket ''`) and with a fixed state; stop `pmu_bridge`. Without any heartbeat the PMU keeps motion locked and switches off after `linux_lost_poweroff_min`.
