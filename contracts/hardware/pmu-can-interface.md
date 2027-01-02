# PMU CAN Interface Contract

Status: proposed (2026-12-18). The parameter limits in `pmu-parameters.yaml` were confirmed by the project owner on 2026-12-18 and again on 2026-12-23. Implementation started: `firmware/pmu-esp32/` (parameter store, parameter access, frame layouts, heartbeat monitor; host tests only).

Owner: project owner. Implementers: PMU firmware (ESP32-S3, board Rev A5) and the Linux PMU service.

## Scope

All data exchanged between the onboard Linux computer and the power management unit (PMU): heartbeat, lifecycle state, measured values, events, commands, parameter access, event log and firmware update. Basis: decision `docs/decisions/2026-12-18-pmu-service-access-and-can-update.md`, firmware requirements `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn), lifecycle contract `contracts/ros/system-lifecycle.md` and power-on contract `contracts/hardware/customer-power-on.md`.

Machine-readable parts of this contract:
- `pmu-parameters.yaml`: every parameter with id, unit, start value, limits and cross-parameter rules.
- `pmu-events.yaml`: every event code with severity, how it is cleared, and whether it stops motion at once (`sofort`) or after laying down the arms (`geplant`).
- `tools/contracts/check_pmu_parameters.py` checks both files and computes the table checksum over parameters, rules and events.

The browser service page and the Mac reach the PMU only through the Linux PMU service. Settings of the Linux robot software (for example speeds) are not part of this contract.

## Bus and Frames

- Classical CAN, 1 Mbit/s, shared with the twelve joint drives (COM-001, COM-002). Linux uses SocketCAN through the external isolated USB-CAN adapter.
- The PMU sends and accepts only 11-bit identifiers in the range 0x300–0x33F, data frames, no remote frames.
- Every frame has DLC 8. Unused bytes are 0. Frames with another DLC are ignored and counted (`can_error_count`).
- Multi-byte values are little endian. Invalid or unavailable values: u16 0xFFFF, s16 0x7FFF.
- Units: voltage mV, current 10 mA unless stated, temperature 0.1 °C (dC), time ms.

Assumption to verify (B11): the RobStride joints use 29-bit identifiers in their own protocol, so they cannot collide with the PMU range. If the joints are configured for a protocol with 11-bit identifiers, their identifiers must be checked against 0x300–0x33F before both run on one bus.

## Identifier Allocation

Within the PMU range the lower identifier wins arbitration; events and heartbeat come first. The extended frames of the RobStride joints (upper 11 bits 0x040 to 0x100) win against the whole PMU range. The control rate of the joints is therefore 100 Hz, at most 125 Hz: with all twelve joints 100 Hz gives about 40 % bus load, 200 Hz about 77 % (COM-001: 50 %).

| ID | Direction | Message | Period |
|---|---|---|---|
| 0x300 | PMU → Linux | PMU_EVENT | on event |
| 0x301 | Linux → PMU | LINUX_HEARTBEAT | 100 ms |
| 0x302 | PMU → Linux | PMU_STATUS | `status_period_ms` (100) and on change, at most every 10 ms |
| 0x303 | Linux → PMU | COMMAND | on demand |
| 0x304 | PMU → Linux | COMMAND_REPLY | one per command |
| 0x305 | PMU → Linux | HOLD_STATUS ([layout](pmu-arms-hold.md)) | `status_period_ms` (100) and on change |
| 0x308 | Linux → PMU | TIME_SYNC | 1 s |
| 0x310 | PMU → Linux | MEAS_BATTERY | `meas_period_ms` (100) |
| 0x311 | PMU → Linux | MEAS_BUSES | `meas_period_ms` (100) |
| 0x312 | PMU → Linux | MEAS_TEMPERATURES | 500 ms |
| 0x313 | PMU → Linux | MEAS_ENERGY | 1 s |
| 0x314 | PMU → Linux | MEAS_IO | 500 ms and on change |
| 0x320 | Linux → PMU | PARAM_REQUEST | on demand |
| 0x321 | PMU → Linux | PARAM_REPLY | one per request |
| 0x330 | Linux → PMU | ISO-TP bulk, request | on demand |
| 0x331 | PMU → Linux | ISO-TP bulk, response | on demand |

All other identifiers in 0x300–0x33F are reserved.

## Cyclic Messages

### LINUX_HEARTBEAT (0x301)

| Byte | Field |
|---|---|
| 0 | counter, u8, +1 per frame |
| 1 | Linux lifecycle state: 0 UNKNOWN, 1 BOOTING, 2 SELF_TEST, 3 READY, 4 READY_LIMITED, 5 OPERATING, 6 FAULT, 7 SHUTTING_DOWN |
| 2 | flags: bit0 MOTION_IDLE (no movement commanded, all drives measured at standstill; FW-52, FW-64), bit1 ARMS_PARKED (measured, withdrawn on PARK_ARMS until the arms are down again; FW-64), bit2 DRIVES_OFF (all drives disabled over CAN; FW-66), bit3 SERVICE_SESSION (reserved, set by nobody and without effect), bit4 ARMS_FREE (every arm has clearance and may keep its power without the computer; [`pmu-arms-hold.md`](pmu-arms-hold.md)) |
| 3 | mode: 0 customer, 1 developer |
| 4–7 | reserved |

A heartbeat is valid if it arrived within `heartbeat_stale_ms`, its counter differs from the previous one and its state is one of the eight above. Only while the heartbeat is valid, or while the PMU holds the arms ([`pmu-arms-hold.md`](pmu-arms-hold.md)), does it serve the hardware watchdog `ESP_WDI` (FW-20).

### TIME_SYNC (0x308)

Bytes 0–7: Unix time in ms, u64. Used only for log time stamps. Without it the log carries time 0 and the uptime.

### PMU_STATUS (0x302)

| Byte | Field |
|---|---|
| 0 | counter, u8 |
| 1 | bits 0–3 PMU state: 0 STARTING, 1 WAIT_LINUX, 2 RUN, 3 SHUTTING_DOWN, 4 FAULT, 5 UPDATING, 6 OFF (switched off, only the ESP32 still supplied); bits 4–7 displayed LED state (codes of the Linux lifecycle state, and of the PMU alone: 8 BATTERY_EMPTY, switching on refused; 9 MOTION_WARNING, something is about to move; 10 BUTTON_HELD) |
| 2 | motion state: 0 LOCKED, 1 CHECKING (warning time, then switch test; FW-69, FW-65), 2 ARMING, 3 ENABLED, 4 STOPPING_PLANNED, 5 HOLDING (the computer is gone, wheels and lift are off, the arms hold), 6 ARMS_ONLY (only wheels and lift are off; both: [`pmu-arms-hold.md`](pmu-arms-hold.md)) |
| 3 | requests to Linux: bit0 PARK_ARMS, bit1 DRIVES_OFF, bit2 GO_TO_DOCK (no new tasks, drive to the station), bit3 SHUTDOWN_PENDING, bit4 REDUCE_LOAD, bit5 CHARGING, bit6 STATION_SUPPLY (the charging station supplies the robot; no request) |
| 4–5 | motion inhibit, u16, bit set = enabling is refused: 0 no valid heartbeat, 1 Linux state not READY, READY_LIMITED or OPERATING, 2 fault waiting for acknowledgement, 3 charging, or the charge current sensor gives no signal, 4 chopper not ready, bank sensor J15 invalid or bank too hot (FW-74, FW-88), 5 permit loop J22 open, 6 undervoltage stage 3 or voltage dip, 7 overvoltage, 8 temperature stage 2 or 3, 9 motion switch defect, 10 waiting time after a start or a stop (list in `pmu-behavior.md`, "Enabling Motion"), 11 parameter set invalid (FW-04), 12 update in progress, 13 shutdown pending, 14 an event of severity fehler or higher is active (set only once motion is locked if the event stops as planned, see `pmu-behavior.md`), 15 supplied by the charging station (FW-95, `pmu-battery.md`) |
| 6 | bits 0–1 undervoltage stage 0–3, bits 2–3 temperature stage 0–3, bits 4–5 current stage 0–2, bit6 overvoltage warning, bit7 unsaved parameter changes |
| 7 | number of active events with severity stopp or higher, u8 |

### Measurements

| ID | Bytes 0–1 | Bytes 2–3 | Bytes 4–5 | Bytes 6–7 |
|---|---|---|---|---|
| 0x310 MEAS_BATTERY | battery voltage (INA228), u16 mV | battery current, s16, positive = out of the battery | charge current (Hall sensor), s16, positive = into the battery | state of charge, u16, 0.1 % |
| 0x311 MEAS_BUSES | SYS bus, u16 mV | MOTION bus, u16 mV | motion current (IMON), s16 | voltage without load drop (FW-43), u16 mV |
| 0x312 MEAS_TEMPERATURES | TH20 main switch, s16 dC | TH21 motion switch, s16 dC | resistor bank J15, s16 dC | INA228 die, s16 dC |
| 0x313 MEAS_ENERGY | charge since start, s32 mAh (bytes 0–3) | | energy since start, s32 0.01 Wh (bytes 4–7) | |
| 0x314 MEAS_IO | input levels, u16 (see below) | output levels, u8; byte 3 reserved | chopper on-time in the last second, u16 ms | chopper switch-ons since start, u16 |

MEAS_IO inputs (raw pin level, 1 = high): bit0 MAIN_FAULT_ESP_N, 1 MOTION_FLT_ESP_N, 2 MOTION_TEMP_FLT_ESP_N, 3 CHOP_FAULT_ESP_N, 4 CHOP_ACTIVE_N, 5 INA_ALERT_N, 6 MOTION_ARMED_SENSE, 7 MOTION_PERMIT_SENSE, 8 CHOP_READY_GPIO_N, 9 PC_EFUSE_FAULT_GPIO_N, 10 BUTTON_INT_N, 11 DRIVE_FLT_ESP_N. The logic of the PMU uses bits 0, 7 and 10 only after two equal samples 10 ms apart, because a short dip of the supplies pulls these lines low without a fault; an open permit loop that has already cleared the latch counts at once. Outputs: bit0 ESP_MAIN_HOLD, 1 ESP_MOTION_REQUEST, 2 ESP_MOTION_RESET, 3 ESP_WDI being served, 4 ESP_DRIVE_REQUEST.

## Events (0x300)

| Byte | Field |
|---|---|
| 0–1 | event code, u16 (`pmu-events.yaml`) |
| 2 | severity: 0 info, 1 warning, 2 stop, 3 fault, 4 shutdown |
| 3 | log sequence number, low byte |
| 4–7 | value, s32, meaning per event code |

PMU_EVENT is a notification. The complete record, including measured values, is in the event log. Linux maps the code to `E-PWR-<code>`.

## Commands (0x303, reply 0x304)

Request: byte 0 command, byte 1 sequence number (chosen by Linux), bytes 2–7 arguments. Reply within 50 ms: byte 0 command, byte 1 sequence, byte 2 result (0 ACCEPTED, 1 DONE, 2 REJECTED, 3 UNKNOWN_COMMAND, 4 BAD_ARGUMENT), byte 3 reason (for REJECTED: number of the first motion-inhibit bit + 1, where bit 10 (waiting time) is named only if nothing else inhibits, or 0x40 motion not locked, 0x41 not allowed in this state), bytes 4–7 detail. Linux uses a new sequence number for every new request. A request identical in all 8 bytes to the previous one is answered with the previous reply and not executed again.

| Code | Command | Effect |
|---|---|---|
| 0x01 | MOTION_ENABLE | Only with motion inhibit = 0. Warning on the strip for `motion_warn_ms` (FW-69), switch test (FW-65), pulse `ESP_MOTION_RESET`, check `MOTION_ARMED_SENSE`, set `ESP_MOTION_REQUEST`, wait for the bus ramp (FW-63) and for the chopper ready signal (FW-74), then the same for the own switch of wheels and lift (FW-23); only then ENABLED. In ARMS_ONLY: warning, then power for wheels and lift. Linux moves drives only while the state is ENABLED; in STOPPING_PLANNED it moves only what PARK_ARMS asks for (stop base and lift, lay down the arms). Progress in PMU_STATUS. Never issued by the PMU itself (SW-003). |
| 0x02 | MOTION_STOP_PLANNED | Request PARK_ARMS, lock motion when ARMS_PARKED is newly reported together with MOTION_IDLE, or after `arms_park_max_ms` (FW-64, `pmu-behavior.md`). |
| 0x03 | MOTION_STOP_NOW | Lock motion immediately. |
| 0x04 | DRIVE_STOP_NOW | Only wheels and lift lose their power, the arms work on ([`pmu-arms-hold.md`](pmu-arms-hold.md)). |
| 0x10 | SHUTDOWN_REQUEST | Start the controlled shutdown (below). Byte 2: reason given by Linux. |
| 0x11 | POWEROFF_READY | Linux has stopped its services and powers off now. |
| 0x20 | FAULT_ACKNOWLEDGE | Bytes 2–3: event code, 0 = all events with clearing "quittung" whose cause is gone. |
| 0x21 | SERVICE_CLEAR | Bytes 2–3: event code of class "service" (stored defect). Only with motion locked and after a passed test; sent only from the service page after a person has repaired or checked the part. |
| 0x30 | CALIBRATE_BUS_ADC | Adjust SYS and MOTION bus readings to the INA228, both or none (FW-34). Only with motion enabled, 0.5 to 10 A of battery current, no braking in the last second, and both readings within 2.5 V of the battery: a larger deviation is a fault, not an offset. |
| 0x31 | CALIBRATE_HALL_ZERO | Set the Hall-sensor zero; only while not charging (FW-93). Byte 2 = 1: a person has confirmed that the charging plug is out (`pmu-battery.md`). |
| 0x40 | PMU_RESTART | Only with motion locked, not while shutting down and not after a detected motion switch defect. Keeps `ESP_MAIN_HOLD` through the restart (FW-83). |
| 0x41 | LED_TEST | Byte 2: LED state to show, byte 3: duration in s, at most 10. Refused, and ended, while the LED shows FAULT, during a shutdown and without a heartbeat. |
| 0x50 | UPDATE_CONFIRM | Accept the running firmware after an update. |

Calibration commands change parameters of class `kalibrierung` like a parameter write; they are not stored until SAVE_ALL.

## Parameter Access (0x320, reply 0x321)

Request: byte 0 bits 4–7 operation, bits 0–3 sequence; byte 1 reserved; bytes 2–3 parameter id; bytes 4–7 value (32 bit; s32, u32 or bool per table). Reply within 20 ms, for SAVE_ALL within 1 s: byte 0 as request, byte 1 status, bytes 2–3 id, bytes 4–7 result: the value read; after WRITE the active value (unchanged if refused); after SAVE_ALL the new revision; after REVERT_ALL and RESTORE_START the number of changed values. Linux uses a new sequence number (modulo 16) for every new request; a request identical in all 8 bytes to the previous one is answered with the previous reply and not executed again.

| Op | Operation |
|---|---|
| 1 | READ active value |
| 2 | WRITE: becomes active at once, in RAM only ("try") |
| 3 | READ_STORED value in flash |
| 4 | READ_START value of the table |
| 7 | SAVE_ALL active values to flash; id 0, reply value = new `param_set_revision` |
| 8 | REVERT_ALL active values to the stored set |
| 9 | RESTORE_START active values to the start values, except the calibration (class `kalibrierung`) and `protection_change_motion_off`; stored only after SAVE_ALL |

Status: 0 OK, 1 UNKNOWN_ID, 2 READ_ONLY, 3 BELOW_MIN, 4 ABOVE_MAX, 5 RULE_VIOLATION, 6 MOTION_ACTIVE, 7 STORAGE_ERROR, 8 BUSY, 9 BAD_OPERATION.

Rules for the PMU, independent of the sender:
- A write outside min/max or one that breaks a rule of `pmu-parameters.yaml` is refused; nothing changes. The rules are checked against the active values, so moving several thresholds together needs the right order.
- Parameters of class `schutz` may be written while motion is enabled (owner decision 2026-12-18). If `protection_change_motion_off` = 1, such writes, REVERT_ALL, RESTORE_START and switching the parameter off return MOTION_ACTIVE while motion is not LOCKED.
- `charge_sensor_present` may change only with motion LOCKED, also through REVERT_ALL and RESTORE_START (MOTION_ACTIVE otherwise).
- SAVE_ALL erases flash and stops the control task for up to 0.5 s: it returns MOTION_ACTIVE while motion is not LOCKED and BUSY within 1 s after the previous one. WRITE returns BUSY after 100 writes at once and then allows 10 per second. After BUSY the same request may be repeated.
- RESTORE_START and SAVE_ALL return RULE_VIOLATION if the resulting set would break a rule; nothing changes then.
- After a restart the stored set applies; unsaved changes are lost.
- Every accepted WRITE, SAVE_ALL, REVERT_ALL and RESTORE_START is logged with id, old and new value; changes by REVERT_ALL and RESTORE_START are not announced one by one on the bus (PARAM_CHANGED, PARAM_SAVED, PARAM_DEFAULTS_RESTORED).
- The PMU reports the checksum of its compiled table as parameter 0x0002. The Linux service refuses parameter writes if it differs from the checksum of its own copy of `pmu-parameters.yaml`.
- An invalid or missing stored set at start: start values apply, PARAM_SET_INVALID, motion inhibited until a valid SAVE_ALL (FW-04). After a firmware update with a changed table, a stored value that was never changed by hand follows the new start value; other stored values are kept if they fit the new limits and rules, otherwise only the parameters concerned take their start values and are logged (PARAM_DEFAULTS_RESTORED with the id). If one of them is a calibration, the set counts as invalid until a new SAVE_ALL.
- The set is stored in two copies with checksums. If one is damaged, the other one is used, PARAM_COPY_DAMAGED is raised and motion stays inhibited until it is acknowledged.

## Bulk Transfer (ISO-TP, 0x330 / 0x331)

ISO 15765-2 with normal addressing, frames padded with 0xCC to 8 bytes, messages up to 4095 bytes. The PMU as receiver sends flow control with block size 0 and STmin = `isotp_stmin_ms`; Linux as receiver uses STmin of at least 1 ms. One request at a time; every request gets exactly one response. Byte 0 of a request is the service, byte 0 of the response is service | 0x80, byte 1 is the status (0 OK, otherwise per service; 0x7F unknown service).

| Service | Request | Response |
|---|---|---|
| 0x01 PARAM_TABLE | – | u16 count, then per parameter: u16 id, s32 active, s32 stored, u8 flags (bit0 differs from start, bit1 unsaved) |
| 0x02 LOG_INFO | – | u32 oldest sequence, u32 newest sequence, u16 capacity |
| 0x03 LOG_READ | u32 first sequence, u8 count (1–120) | u8 count, entries of 32 bytes; numbers lost in a power failure are skipped, each entry carries its own |
| 0x04–0x07 | recordings and trend, see `pmu-recorder.md` | |
| 0x10 UPDATE_BEGIN | u32 image size, 32 bytes SHA-256, u32 version | status: 1 motion not locked, or arms not reported as parked (`pmu-update.md`), 2 too large, 3 busy, 4 flash error. The PMU prepares the target slot before it replies (Linux waits up to 30 s); the ESP32 erases it block by block as the data arrives. |
| 0x11 UPDATE_DATA | u32 offset, 1–4088 bytes | u32 next expected offset. Offsets must follow each other without gaps. |
| 0x12 UPDATE_END | – | status: 5 SHA-256 mismatch, 6 image invalid. On OK the new image is selected for the next start. |
| 0x13 UPDATE_ABORT | – | – |

### Event Log Entry (32 bytes)

The data recorder (fault recordings and trend) is described in `pmu-recorder.md`, charging and state of charge in `pmu-battery.md`, the firmware update in `pmu-update.md`.

Bytes 0–3 sequence (u32, never runs backwards: it continues across restarts, updates and a power failure while an entry is being written, which costs that number; only erasing the whole flash over USB starts again at 1), 4–7 Unix time in s (0 = unknown), 8–11 uptime in ms, 12–13 event code, 14 severity, 15 PMU state | LED state << 4. Bytes 16–31: for parameter events u16 id, s32 old value, s32 new value, u8 source (0 parameter access, 1 calibration command, 2 restore), 5 bytes 0; for all other events u16 battery mV, s16 battery current, u16 SYS mV, u16 MOTION mV, s16 motion current, s16 TH20, s16 TH21, s16 J15. The log keeps 2048 entries in its own flash area (64 KiB) and overwrites the oldest.

## Behavior

Sequences, threshold checks, stops, the conditions for enabling motion, the displayed LED state and the failure behavior are in `pmu-behavior.md`.

## Bus Load

PMU cyclic traffic: about 35 frames/s; Linux cyclic traffic: about 11 frames/s. At a worst-case length of 135 bits per frame this is about 6 kbit/s, under 1 % of the bus. A firmware update with STmin 1 ms sends up to about 1000 frames/s (about 13 %) and runs only with motion locked; 1 MiB takes about 2.5 min.

## Security and Access

- CAN has no sender authentication. Any device on the bus can send commands, parameter writes or an update image. This is accepted for the prototype, consistent with decision E13 (update protected by checksum only, no signature). Physical access to the robot means full control.
- On Linux only the PMU service sends the Linux → PMU messages. Other programs, including the service page, go through that service.
- The service page is reachable only from the local network of the robot and requires a login; every change is recorded with the user on the Linux side. Details belong to the Linux-side contract.
- The PMU enforces limits and rules whatever the sender.

## Compatibility

`protocol_version` (parameter 0x0004) is major · 256 + minor, now 2.0 (board A5: ARMS_FREE and HOLD_STATUS, 2026-12-27). A new message, parameter, event or use of a reserved bit raises the minor version; a changed layout or meaning of an existing field raises the major version. Linux sends commands only if the major version matches. Reserved fields are sent as 0 and ignored on receipt. Parameter ids and event codes are never reused.

## Validation

- `tools/contracts/check_pmu_parameters.py` passes (done for this draft).
- Simulated PMU against the Linux service on a virtual CAN interface: every command, every parameter operation with refusals, log read, update including interrupted transfer and rollback, heartbeat loss, bus-off.
- Motorless hardware tests: time from heartbeat loss to locked motion, self-hold across PMU_RESTART, update with idle joints, bus load and largest gap between two heartbeats with all twelve joints (B11).

No test has been run on hardware or in simulation.

## Rollback

The contract is proposed; `firmware/pmu-esp32` and `src/homemy_pmu_service` implement it, tested only on a PC, against the simulated PMU and in the ESP32 emulator. If ISO-TP proves unsuitable for the update, the same bulk services can run over the service UART J21 (decision 2026-12-18). Without any PMU traffic the PMU remains in its safe state: motion locked.

## Open Items

- Joint protocol and identifiers: confirm that no joint uses 11-bit identifiers in 0x300–0x33F.
- LED pattern for charging.
- Measured values for `idle_current_ma`, battery capacity, chopper limits (FW-52, FW-45, FW-73).
- Linux-side contract: proposed in `../ros/pmu-linux.md` (2026-12-19).
- Firmware image size limit from the flash partition table.
