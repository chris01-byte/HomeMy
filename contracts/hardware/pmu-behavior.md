# PMU Behavior Contract

Status: proposed (2026-12-23). Part of `pmu-can-interface.md`, which defines the messages; parameters and events are named as in `pmu-parameters.yaml` and `pmu-events.yaml`. Requirements: `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn).

Owner: project owner. Implementers: PMU firmware (`firmware/pmu-esp32`, board Rev A5) and the Linux PMU service. Tested only on a PC, against the simulated PMU and in the ESP32 emulator; nothing has run on hardware.

## Start and Restart

The outputs of the ESP32-S3 keep their level through a software restart and a crash. Therefore the crash path itself and the first instructions after every start set `ESP_MOTION_REQUEST`, `ESP_DRIVE_REQUEST`, `ESP_MOTION_RESET` and `ESP_WDI` low; `ESP_MAIN_HOLD` stays high, so the computer keeps running. The latch may still be set after a crash; it falls within 1.84 s because the watchdog is not served until then. A control task that hangs for 2 s restarts the ESP32. POWER_ON carries the restart reason. After three crashes without 10 min of running in between the PMU shuts the robot down as in a normal shutdown (FIRMWARE_CRASHES); after eight it no longer takes over the self-hold.

**Switching on with a weak battery** (FW-16). After a cold start the PMU takes over the self-hold and averages the voltage without load drop over 0.2 s. Less than 0.5 V above `uv_shutdown_mv` it releases the hold again, logs START_REFUSED and shows BATTERY_EMPTY; the hardware switches off at the end of its start window, 4.8 to 5.3 s after the button press, before the operating system writes. Otherwise stage 3 would cut the supply 15 s into booting. No refusal after a restart of the ESP32 alone, because the computer is running then, and none without a valid reading or below 20 V (bench supply). Below 30.8 to 33.6 V, depending on the specimen, the main switch does not close at all and the strip stays dark.

## Watchdog Service

`ESP_WDI` is served only while the heartbeat is valid or the arms are held without the computer ([`pmu-arms-hold.md`](pmu-arms-hold.md)), and after a start or a stop only once `MOTION_ARMED_SENSE` has been low. Every stop thereby proves the clearing chain of watchdog, gates and latch. If the latch is still set 2.0 s after the stop, or stays set for two samples although the permit loop is open, SELF_TEST_FAILED blocks motion until the next start.

## Enabling Motion

MOTION_ENABLE is accepted only if no inhibit bit is set. Bit 10 collects the waiting times; all of these must be fulfilled:

- two heartbeats in different cycles since the first control step,
- `motion_start_delay_ms` since the first control step and since the system bus first exceeded 25 V, whichever is later (the supplies of the motion gate need up to 1.8 s),
- 250 ms of watchdog service since the last pause,
- the motion bus is discharged (below 12 V), or Linux reports DRIVES_OFF and the bus has fallen by at least 0.2 V in each of the last three seconds: until then the drives still run from the bus capacitors. With only wheels and lift off (ARMS_ONLY): these are below 15 V,
- the recording of the last stop is written (typically 7 s after the stop): erasing flash holds up the control task for up to 0.5 s per sector.

**Warning first** (FW-69). After MOTION_ENABLE the strip blinks amber for `motion_warn_ms` with the gate still closed (state CHECKING, displayed state MOTION_WARNING), because the robot software may enable at any time. An inhibit bit or a stop that comes up meanwhile cancels the enable; nothing starts again by itself. While the gate is open both ends of the strip blink amber on top of any other picture.

While motion is being enabled nothing else touches the flash. The steps after the warning (CHECKING, then ARMING, together about 0.5 to 0.8 s); a failure in any of them closes the gate at once, before anything has moved, and has to be acknowledged:

1. The latch reads as cleared. The battery current is averaged.
2. Pulse on `ESP_MOTION_RESET`; `MOTION_ARMED_SENSE` must rise (LATCH_CLEARED otherwise).
3. `ESP_MOTION_REQUEST` high. Until the motion bus is within 3 V of the system bus, a timer interrupt reads the motion current every 0.2 ms and closes the gate itself above `i_enable_max_ma` (ENABLE_OVERCURRENT). Reason: on a short circuit the motion MOSFETs overheat in the slow switch-on ramp before the hardware reacts. A bus that is up within 20 ms has no ramp (RAMP_TOO_FAST, normal about 47 ms). A bus that does not come up within `ramp_timeout_ms` is RAMP_TIMEOUT, or MAIN_SWITCH_DROP if more than 2 V drop across the main switch.
4. The chopper reports ready within `chop_ready_wait_ms` (CHOP_NOT_READY otherwise).
5. The battery current must not have risen by more than `i_chop_stuck_ma`: a resistor bank that is on all the time takes 7 to 10 A (CHOP_STUCK_ON).
6. Wheels and lift: their switch has not conducted so far (DRIVE_SWITCH_DEFECT otherwise). `ESP_DRIVE_REQUEST` high; within 1 s their voltage lies within 3 V of the motion bus (DRIVE_NO_POWER, or HW_DRIVE_OVERCURRENT if `DRIVE_FLT_N` goes low). Normal is up to 0.6 s until the driver is ready, then 30 ms.

Only then the state is ENABLED. Whether wheels and lift alone may have or lose their power, and how their switch is checked while they are on or off: [`pmu-arms-hold.md`](pmu-arms-hold.md).

**After standstill** (FW-69). If MOTION_IDLE has been reported without a break for `idle_lock_min`, the strip shows the same warning for `motion_warn_ms`, then the PMU stops motion as planned (IDLE_LOCK). For the next task the robot software enables again. If MOTION_IDLE never comes within 10 min of enabled motion, STANDSTILL_UNKNOWN warns: this check and the idle current check do not work without it.

## Motion Switch and Main Switch

- **Gate closed.** While the motion bus is above 12 V it has to reach a new low, `switch_fall_mv` deeper, within every `switch_check_time_ms`; also after a start. A shorted or partly shorted MOSFET holds it up. A discharge through the bleeder alone takes up to 7 min and passes. Drives that feed back for longer than about 3 s can cause a false alarm.
- **Defect** (MOTION_SWITCH_DEFECT): stored, no enabling until SERVICE_CLEAR after a passed test. The PMU requests DRIVES_OFF and starts the controlled shutdown. DRIVES_OFF means that all 16 drives are disabled and read back as disabled. If that is not confirmed within `drives_off_timeout_ms`, or if the emergency-stop loop opens, which has no effect on a defective switch, the PMU opens the main switch at once. A confirmation stays valid when Linux ends its heartbeat during the shutdown.
- **Gate open.** A motion bus more than `bus_drop_stop_mv` below the system bus for 20 ms closes the gate (MOTION_BUS_DROP): a bad contact at the gate driver would leave the MOSFETs half open, and short gaps would switch the drives off and on again unnoticed. After every loss of the motion bus Linux sets limits and references of the drives again before it moves them.
- **Main switch.** TH20 more than `t_main_excess_dc` above TH21: MAIN_SWITCH_HOT, planned stop, because without full gate voltage the current flows through one MOSFET or through body diodes. With base and lift at a standstill the current falls, so the arms have the time.

## Battery Current

- Above `i_stop_ma` without a break for `i_stop_delay_ms`: I_STOP, planned stop, to be acknowledged. Base and lift stop, and the current falls.
- During every planned stop: still above `i_stop_ma` for 1 s without a break is no work any more but a fault. Motion locks at once (MOTION_STOPPED_PLANNED, value 2).
- MOTION_IDLE reported, and the motion current above `idle_current_ma` for `idle_check_ms`: IDLE_CURRENT, planned stop, because arms that hold something heavy must not drop. The outgoing cables have no fuses. If the thinnest one (1.0 mm², 13 200 A²s from 70 to 160 °C) does not last for `idle_check_ms` and `arms_park_max_ms` together, motion locks at once: above 24.5 A with 20 s, above 20.3 A with 30 s.
- The mean over 5 s above `i_stop_ma`: I_MEAN_STOP, planned stop, to be acknowledged; it ends below `i_warn_ma`. The drives take their current in bursts, and a check that needs an unbroken excess starts anew with every short gap, so a mean of 60 A would never have stopped anything.
- Above `i_warn_ma` for `i_warn_delay_ms`, or in the mean: I_WARN with REDUCE_LOAD.

## Current Beside the Drives and into the Battery

- Gate open: battery current minus motion current above `i_other_max_ma`, or motion current more than 7 A above the battery current, for 1 s: CURRENT_MISMATCH, planned stop. Behind it is a partial short between main switch and outputs, or a broken connection in one of the current measurements.
- Gate closed: battery current above `i_locked_max_ma` for 1 s: LOCKED_CURRENT. The PMU opens the main switch at once, without waiting for the computer.
- Current into the battery above `i_reverse_ma` for 0.3 s: REVERSE_CURRENT, and REVERSE_CHARGE with the charge when it ends. More than `reverse_charge_max_mas` in one go, or a second time within 10 min, stops motion as planned (REVERSE_STOP). A healthy reverse blocking conducts for less than 0.2 s after a current peak.

## Brake Chopper

- While the gate is open, times without the ready signal add up and fade ten times slower; at `chop_ready_wait_ms`, or at five losses within 10 s, CHOP_NOT_READY stops motion as planned, above `ov_no_chopper_stop_mv` at once. While the signal is missing, a timer interrupt reads the motion bus every 0.2 ms and closes the gate itself above that limit, because braking then lifts the bus by volts per millisecond.
- `CHOP_ACTIVE_N` low for 1 s while the battery delivers more than `i_chop_stuck_ma`: CHOP_STUCK_ON, planned stop.
- Bank sensor J15: above `t_chop_warn_dc` the PMU warns and sets REDUCE_LOAD (flatter braking ramps), above `t_chop_stop_dc` it stops motion as planned. Without a valid value no new enable is accepted (inhibit bit 4), but a running motion goes on, because the arms would drop. A healthy sensor below about 7 °C can read as missing.
- "Ready" for 1 s with a discharged motion bus (below 2 V) proves that the signal is stuck: CHOP_READY_STUCK.
- With motion locked and the motion bus below 10 V, `CHOP_FAULT_N` counts only after 3 s, because the line may glitch while the chopper supply runs out.

## Sequences

**Firmware update over CAN** (FW-82, FW-83). Linux stops motion with MOTION_STOP_PLANNED and waits for LOCKED. Then UPDATE_BEGIN, UPDATE_DATA until complete, UPDATE_END. Linux sends PMU_RESTART; the PMU holds `ESP_MAIN_HOLD` with the pin hold function and starts the new image in "pending verify" state. The new image runs its self-test and reports `firmware_version`. Linux compares the version and sends UPDATE_CONFIRM within `update_confirm_s`. Without confirmation, or if the self-test fails, the PMU restarts into the previous image (UPDATE_ROLLED_BACK). While an update runs, motion inhibit bit 12 is set. An interrupted transfer never selects the partial image. A blank module and a failed recovery are programmed over J21.

**Controlled shutdown** (FW-11, FW-12). Triggers: short button press, SHUTDOWN_REQUEST, undervoltage stage 3, temperature stage 3, idle power-off. The PMU sets SHUTDOWN_PENDING and state SHUTTING_DOWN, stops motion as planned (below), waits for POWEROFF_READY and then `poweroff_after_ready_ms`, logs POWER_OFF and releases `ESP_MAIN_HOLD`. After `shutdown_timeout_s` from the trigger it releases the hold regardless (SHUTDOWN_TIMEOUT). A silent computer may still be booting: only after `linux_start_timeout_s` without a heartbeat does the PMU stop waiting and release the hold after `poweroff_after_ready_ms`; undervoltage stage 3 and temperature stage 3 do not leave that time. If the first heartbeat arrives during the shutdown, the time limit starts once more. PMU_RESTART is refused and a due rollback is postponed while the PMU shuts down. Idle power-off: Linux READY or READY_LIMITED with a valid heartbeat, motion LOCKED, neither charging nor supplied by the charging station nor updating, continuously for `idle_poweroff_min` (0 = never).

**Holding the button** (FW-15). The arms go down from the first moment of the press on. After 3 s the strip flashes violet quickly (BUTTON_HELD). After 5 s the flashing ends, which means "let go"; the PMU logs BUTTON_FORCED_OFF and switches off as soon as motion is locked, without waiting for Linux; the Linux service then writes out open files. Independent of the firmware the push-button controller cuts everything while the button is held, 8.8 to 23.3 s after the press (C204 = 2.2 µF, to be measured). Whoever goes on holding therefore drops arms that are still up.

**After switching off.** The main switch is also the second way to switch the drives off, so its opening is checked. If the ESP32 still runs 0.1 s after releasing the hold with more than 20 mA of battery current, MAIN_OFF_LATE is logged. After 2 s the decision falls: more than 20 mA, or a system bus above 15 V that falls by less than 1 V per second, raises MAIN_SWITCH_STUCK (LED FAULT: disconnect the battery). The defect is stored and blocks motion after every start until SERVICE_CLEAR. While the hardware start window still holds the switch closed (6.1 s after the bus rose) the decision waits. It also waits while the charging station holds the bus more than 1.0 V above the battery through a shorted diode (CONVERTER_DIODE, `pmu-battery.md`): the switch blocks then, and a stored defect would name the wrong part. If the switch has opened and the ESP32 is still supplied (bench supply at J11), it restarts into the state OFF with the hold released and starts normally when the button closes the main switch. If the hardware opens the main switch by itself (bus below 15 V and below 20 mA twice in a row after the bus was up), the PMU releases the hold as well, so that the switch stays open (MAIN_SWITCH_OPENED).

**Threshold checks.** Every check has a delay filter with the delay of its parameter in both directions; temperature stages clear only below threshold minus `t_hysteresis_dc`. A filter may trip up to one sample period early. Undervoltage uses the voltage without load drop, the dip check the measured voltage, overvoltage the highest of battery, SYS bus and MOTION bus. A missing value neither trips nor clears a check; its running delay goes on. The last good INA228 value stands in for up to 50 ms. MEAS_INVALID is raised when an INA228, SYS or MOTION reading is missing for 1 s, when the SYS bus lies more than 3 V below the battery for 1 s although the main switch is closed (a dead channel reads 0 V), when the INA228 reports a damaged calibration memory, or when 10 % of its readings failed in the last 10 s; from 1 % on MEAS_DISTURBED warns. An invalid TH20 or TH21, or one more than 35 K below the INA228 chip temperature, raises T_SENSOR_INVALID; the J15 sensor is described under "Brake Chopper".

**Cause of a hardware stop.** Some fault lines are low for less than a millisecond. Falling edges of `MAIN_FAULT_N`, `MOTION_FLT_N`, `MOTION_TEMP_FLT_N`, `CHOP_FAULT_N` and the permit read-back are therefore caught by an interrupt. An edge never stops motion; it names the cause if the latch has fallen in the same cycle. `MOTION_FLT_N` means undervoltage if the system bus was below 30.5 V in the last cycles, otherwise overcurrent or a short circuit; the event carries the motion current from before the stop. If nothing names the cause, LATCH_CLEARED does (value 4: the control task stood still for more than 1.3 s and the hardware watchdog has acted).

**Planned stop** (FW-64, E4a). The joints have no brakes: without power raised arms drop. The PMU sets PARK_ARMS and state STOPPING_PLANNED and keeps the gate open until Linux reports ARMS_PARKED and MOTION_IDLE together, at most `arms_park_max_ms` (20 s); once wheels and lift have lost their power, ARMS_PARKED is enough. MOTION_STOPPED_PLANNED tells whether it was the report, the time or the current. The drives keep their power meanwhile: the robot software has to stop base and lift within 1 s (`../ros/motion-control.md`). ARMS_PARKED counts only if it was clear at the request or has been clear since: a report left over from the last time says nothing about where the arms are now. Once begun, the stop runs to its end even if the cause disappears.

- Planned: controlled shutdown, charging, supply by the charging station, undervoltage stage 3, temperature stages 2 and 3, invalid board sensors, missing or implausible measurements, charge current sensor without signal or with too high a voltage, battery current too high at once or in the mean, idle current that the cables bear for so long, main switch too hot, wheels and lift tripped or without voltage, chopper not ready below `ov_no_chopper_stop_mv`, resistor bank too hot or stuck on, current mismatch, reverse current. The field `stopp` of `pmu-events.yaml` decides.
- Immediate, also during a planned stop: events with `stopp: sofort` (short circuit and overcurrent found by the hardware, overvoltage, voltage dip, emergency-stop loop, switch defects, also of the switch for wheels and lift), a battery or idle current beyond the limits above, a missing heartbeat, Linux leaving its ready states for anything but SHUTTING_DOWN, MOTION_STOP_NOW. The arms may drop.
- Inhibit bit 14 (fault active) stays clear while the gate is open for a planned stop. Linux reports FAULT on this bit, and FAULT locks at once. The LED and the PMU state show the fault from the beginning.
- After a voltage dip stop REDUCE_LOAD stays set for 10 min, because the same work would dip again.
- Undervoltage stage 2 or SoC below `soc_dock_permille` only set GO_TO_DOCK.
- Rollback: `stopp: sofort` for the event in `pmu-events.yaml`, then rebuild firmware and service (the checksum changes).

**Displayed LED state**, in this order: BATTERY_EMPTY after a refused start; BUTTON_HELD while the button is held, from 3 to 5 s; SHUTTING_DOWN during the shutdown sequence; FAULT if an event of severity fehler or abschalten is active (this includes LINUX_START_TIMEOUT) or the heartbeat was lost after it had been valid; MOTION_WARNING during the warning time; otherwise the Linux lifecycle state while the heartbeat is valid, else BOOTING. Green (READY) is never shown without a valid heartbeat. Long or bright strips are dimmed so that the strip takes about 1 A at most (`pmu/led.h`): the current limiter in the LED cable switches the strip off for good from 1.20 A on, and a dark strip warns of nothing.

## Failure Behavior

| Failure | PMU behavior |
|---|---|
| Heartbeat missing, late or with a frozen counter, or Linux no longer in a ready state, while the arms are free and up; only with `arms_hold_max_min` above 0 | HOLDING: wheels and lift lose their power, the arms hold and go down once the computer is back ([`pmu-arms-hold.md`](pmu-arms-hold.md)) |
| Heartbeat missing, late or with a frozen counter otherwise | HEARTBEAT_LOST, motion locked immediately, `ESP_WDI` no longer served (hardware locks motion after 1.36–1.84 s as backstop); after `linux_lost_poweroff_min` the PMU switches off (LINUX_LOST_POWEROFF) |
| Linux never reports after power-on | LED BOOTING, after `linux_start_timeout_s` LINUX_START_TIMEOUT and FAULT; power stays on, the button still shuts down |
| CAN bus-off | CAN_BUS_OFF, automatic recovery; no heartbeat meanwhile, so motion is locked |
| Malformed frame in the PMU range | ignored, counted |
| Flash write fails | STORAGE_ERROR, active values unchanged, event |
| Update interrupted or power lost | previous image stays active |
| New firmware not confirmed | rollback to the previous image |

Loss of the PMU messages is always fail-safe on the PMU side: without a heartbeat, motion stays locked, or free arms hold while wheels and lift have no power.
