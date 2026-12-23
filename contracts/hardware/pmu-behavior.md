# PMU Behavior Contract

Status: proposed (2026-12-23). Part of `pmu-can-interface.md`, which defines the messages; parameters and events are named as in `pmu-parameters.yaml` and `pmu-events.yaml`. Requirements: `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn).

Owner: project owner. Implementers: PMU firmware (`firmware/pmu-esp32`, board Rev A4) and the Linux PMU service. Tested only on a PC, against the simulated PMU and in the ESP32 emulator; nothing has run on hardware.

## Start and Restart

The outputs of the ESP32-S3 keep their level through a software restart and a crash. Therefore the crash path itself and the first instructions after every start set `ESP_MOTION_REQUEST`, `ESP_MOTION_RESET` and `ESP_WDI` low; `ESP_MAIN_HOLD` stays high, so the computer keeps running. The latch may still be set after a crash; it falls within 1.84 s because the watchdog is not served until then. A control task that hangs for 2 s restarts the ESP32. POWER_ON carries the restart reason. After three crashes without 10 min of running in between the PMU shuts the robot down as in a normal shutdown (FIRMWARE_CRASHES); after eight it no longer takes over the self-hold.

## Watchdog Service

`ESP_WDI` is served only while the heartbeat is valid, and after a start or a stop only once `MOTION_ARMED_SENSE` has been low. Every stop thereby proves the clearing chain of watchdog, gates and latch. If the latch is still set 2.0 s after the stop, or stays set for two samples although the permit loop is open, SELF_TEST_FAILED blocks motion until the next start.

## Enabling Motion

MOTION_ENABLE is accepted only if no inhibit bit is set. Bit 10 collects the waiting times; all of these must be fulfilled:

- two heartbeats in different cycles since the first control step,
- `motion_start_delay_ms` since the first control step and since the system bus first exceeded 25 V, whichever is later (the supplies of the motion gate need up to 1.8 s),
- 250 ms of watchdog service since the last pause,
- the recording of the last stop is written (typically 7 s after the stop): erasing flash holds up the control task for up to 0.5 s per sector.

While motion is being enabled nothing else touches the flash.

## Sequences

**Firmware update over CAN** (FW-82, FW-83). Linux stops motion with MOTION_STOP_PLANNED and waits for LOCKED. Then UPDATE_BEGIN, UPDATE_DATA until complete, UPDATE_END. Linux sends PMU_RESTART; the PMU holds `ESP_MAIN_HOLD` with the pin hold function and starts the new image in "pending verify" state. The new image runs its self-test and reports `firmware_version`. Linux compares the version and sends UPDATE_CONFIRM within `update_confirm_s`. Without confirmation, or if the self-test fails, the PMU restarts into the previous image (UPDATE_ROLLED_BACK). While an update runs, motion inhibit bit 12 is set. An interrupted transfer never selects the partial image. A blank module and a failed recovery are programmed over J21.

**Controlled shutdown** (FW-11, FW-12). Triggers: short button press, SHUTDOWN_REQUEST, undervoltage stage 3, temperature stage 3, idle power-off. The PMU sets SHUTDOWN_PENDING and state SHUTTING_DOWN, stops motion as planned, waits for POWEROFF_READY and then `poweroff_after_ready_ms`, logs POWER_OFF and releases `ESP_MAIN_HOLD`. After `shutdown_timeout_s` from the trigger it releases the hold regardless (SHUTDOWN_TIMEOUT). A silent computer may still be booting: only after `linux_start_timeout_s` without a heartbeat does the PMU stop waiting and release the hold after `poweroff_after_ready_ms`; undervoltage stage 3 and temperature stage 3 do not leave that time. If the first heartbeat arrives during the shutdown, the time limit starts once more. PMU_RESTART is refused and a due rollback is postponed while the PMU shuts down. Idle power-off: Linux READY or READY_LIMITED with a valid heartbeat, motion LOCKED, neither charging nor updating, continuously for `idle_poweroff_min` (0 = never).

**After switching off.** The main switch is also the second way to switch the drives off, so its opening is checked. If the ESP32 still runs 0.1 s after releasing the hold with more than 20 mA of battery current, MAIN_OFF_LATE is logged. After 2 s the decision falls: more than 20 mA, or a system bus above 15 V that falls by less than 1 V per second, raises MAIN_SWITCH_STUCK (LED FAULT: disconnect the battery). The defect is stored and blocks motion after every start until SERVICE_CLEAR. While the hardware start window still holds the switch closed (6.1 s after the bus rose) the decision waits. If the switch has opened and the ESP32 is still supplied (bench supply at J11), it restarts into the state OFF with the hold released and starts normally when the button closes the main switch. If the hardware opens the main switch by itself (bus below 15 V and below 20 mA twice in a row after the bus was up), the PMU releases the hold as well, so that the switch stays open (MAIN_SWITCH_OPENED).

**Threshold checks.** Every check has a delay filter with the delay of its parameter in both directions; temperature stages clear only below threshold minus `t_hysteresis_dc`. A filter may trip up to one sample period early. Undervoltage uses the voltage without load drop, the dip check the measured voltage, overvoltage the highest of battery, SYS bus and MOTION bus. A missing value neither trips nor clears a check; its running delay goes on. The last good INA228 value stands in for up to 50 ms. MEAS_INVALID is raised when an INA228, SYS or MOTION reading is missing for 1 s, when the SYS bus lies more than 3 V below the battery for 1 s although the main switch is closed (a dead channel reads 0 V), when the INA228 reports a damaged calibration memory, or when 10 % of its readings failed in the last 10 s; from 1 % on MEAS_DISTURBED warns. An invalid TH20 or TH21, or one more than 35 K below the INA228 chip temperature, raises T_SENSOR_INVALID; an unplugged J15 sensor is not a fault.

**Planned stops by the PMU.** Undervoltage stage 2 or SoC below `soc_dock_permille` set GO_TO_DOCK. Temperature stage 2, charging (FW-91) and a missing chopper-ready signal below `ov_no_chopper_stop_mv` use the planned stop. The chopper control is supplied from the motion bus, so it can report ready only after the gate is open. During enabling the PMU waits up to `chop_ready_wait_ms` after the bus ramp for the ready signal; without it the gate closes at once (CHOP_NOT_READY) before anything has moved. If the signal is lost while ENABLED (filtered by `chop_ready_wait_ms`), motion stops as planned, and immediately above `ov_no_chopper_stop_mv` (E13). Which event stops how is the field `stopp` of `pmu-events.yaml`; events with `sofort`, a missing heartbeat and Linux leaving its ready states lock motion immediately, and the arms may drop (FW-64).

**Displayed LED state**, in this order: SHUTTING_DOWN during the shutdown sequence; FAULT if an event of severity fehler or abschalten is active (this includes LINUX_START_TIMEOUT) or the heartbeat was lost after it had been valid; otherwise the Linux lifecycle state while the heartbeat is valid, else BOOTING. Green (READY) is never shown without a valid heartbeat.

## Failure Behavior

| Failure | PMU behavior |
|---|---|
| Heartbeat missing, late or with a frozen counter | HEARTBEAT_LOST, motion locked immediately, `ESP_WDI` no longer served (hardware locks motion after 1.36–1.84 s as backstop); after `linux_lost_poweroff_min` the PMU switches off (LINUX_LOST_POWEROFF) |
| Linux never reports after power-on | LED BOOTING, after `linux_start_timeout_s` LINUX_START_TIMEOUT and FAULT; power stays on, the button still shuts down |
| CAN bus-off | CAN_BUS_OFF, automatic recovery; no heartbeat meanwhile, so motion is locked |
| Malformed frame in the PMU range | ignored, counted |
| Flash write fails | STORAGE_ERROR, active values unchanged, event |
| Update interrupted or power lost | previous image stays active |
| New firmware not confirmed | rollback to the previous image |

Loss of the PMU messages is always fail-safe on the PMU side: without a heartbeat, motion stays locked.
