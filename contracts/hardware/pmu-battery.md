# PMU Charging and State of Charge Contract

Status: proposed (2026-12-19, charging station 2027-01-01). Part of `pmu-can-interface.md`; implemented in `firmware/pmu-esp32/components/pmu_core/src/battery.c` (host tests and simulated PMU only).

Owner: project owner. Sources: FW-45 and FW-90 to FW-97 (`hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md`), decisions E10 (charging station, Hall sensor on the charge side, station stops at about 95 %) and E11 (undervoltage stages), [supply of its own at the station](../../docs/decisions/2027-01-01-charging-station-with-a-supply-of-its-own.md). Parameters and events: `pmu-parameters.yaml` (0x0008, 0x010A to 0x010D, 0x0114 to 0x0116, 0x0501 to 0x0508), `pmu-events.yaml` (0x0105, 0x0601 to 0x060A).

## Charging

- The Hall sensor TMCS1108A2U (100 mV/A, zero at a tenth of its supply, 100 V between conductor and signal) sits in the charge lead at the battery, on the charge module of the station equipment ([`charging-station.md`](charging-station.md)). It is read at J24 without a resistor in the signal wire: 0.33 V at zero, 0.53 V at 2 A, 0.83 V at 5 A. The pin has to stay below 1.4 V while the ESP32 starts, also while the battery is being charged; a sensor with its zero in the middle of the supply does not fit. Above `hall_valid_max_mv` (1.1 V, 7.7 A) it cannot be the 2 A charger. The INA228 does not see the charge current: the BMS has separate charge and discharge ports (BAT-003).
- Charging starts when the charge current stays above `charge_threshold_ma` for `charge_detect_ms` (CHARGING_START, value: current in mA). It ends when the current stays below the threshold for `charge_release_ms` (CHARGING_END, value: mAh charged in the session).
- While charging: request bit CHARGING, motion inhibit bit 3, planned stop of a running motion (arms parked first, FW-64). The PMU neither sets the latch nor `ESP_MOTION_REQUEST`. The end of charging removes only the inhibit; driving off needs a new MOTION_ENABLE (FW-92).
- Hall signal below `hall_valid_min_mv` for 200 ms (an open cable reads 0 V over the pull-down): HALL_NO_SIGNAL. Charging could no longer be seen, so motion stops as planned and inhibit bit 3 refuses a new enable; both end with the cause. Above `hall_valid_max_mv` a foreign voltage may be on the sensor cable: HALL_SIGNAL_INVALID, planned stop as well, because R404 (47 kΩ) on the board keeps it off the input and locking the drives would not remove it. Meanwhile only the discharge is counted.
- `charge_sensor_present` = 0 is the fallback without a sensor (E10): no charging detection, no fault, but the warning CHARGE_SENSOR_OFF after every start. The robot may then be charged only while it is switched off. It can be changed only with motion locked.
- CALIBRATE_HALL_ZERO stores the Hall voltage averaged over about 1 s as `hall_zero_mv`. Without argument it is refused while charging or while the current is above the threshold. With byte 2 = 1 a person confirms that the charging plug is out; then only the limits of `hall_zero_mv` decide, because sensor and converter together may be off by more than the threshold. Like every calibration it applies until SAVE_ALL makes it permanent.

## At the Charging Station

The station has a supply of its own for the computer. It feeds the converters at J9 and J10 behind diodes with 43.0 V, more than the battery ever has: the battery then only carries the PMU itself, about 15 mA.

- **Locked without charging, too** (FW-95). The contacts are live as long as the station supplies the robot, also with a full battery. The PMU sees it: the heartbeat is valid, and the battery delivers less than 100 mA for 3 s, while a running computer takes 0.6 A or more from it. Then event and request bit STATION_SUPPLY, motion inhibit bit 15, planned stop, no idle power-off.
- It ends when the battery has delivered more than 300 mA for `charge_release_ms`. Less than that is what a busy computer takes beyond the power of the station. A restart of the computer at the station ends nothing.
- **Enabled drives hide it**, because they take more than 100 mA themselves. After docking the robot software therefore locks motion itself (or the charge current does); from then on the PMU keeps it locked.
- It needs `charge_sensor_present` = 1, the setting of a robot with station equipment. On the bench a computer with a supply of its own would look the same.
- **Shorted diode** (FW-97). It lets the 43 V back through the output switch into the system bus, and only the main switch still keeps them off the battery. With motion locked nothing else lifts the bus: more than 1.0 V above the battery for 5 s raise CONVERTER_DIODE (fehler, to be acknowledged away from the station). Above about 41 V of battery the difference is too small; every charge passes the range below. Until it is repaired the robot cannot be switched off at the station, because J9 stays live and with it the supply from the station.

## State of Charge

- Counting: charge current (Hall) in, battery current (INA228) out, every cycle. The count is kept relative to the last "full" point.
- Full point: not charging and the voltage without load drop (FW-43) at or above `soc_full_mv` for 10 s. Set once per rising edge; the state of charge is then `soc_full_permille` (95 %, the station's stop point). SOC_SET_FULL logs the estimate before the correction (65535 = unknown); its spread shows the counting error.
- Empty point: undervoltage stage 3 (FW-40) is 0 %.
- After switching on (FW-96): with the PMU off nothing is counted, and with the setting of the app the robot is regularly charged switched off. So the count is compared once with the voltage without load drop: the mean of the first 20 readings, less the rise from a charge current. The voltage curve runs through `uv_shutdown_mv` (0 %), `soc_20_mv`, `soc_50_mv`, `soc_80_mv` and `soc_full_mv`. If it shows more than 10 % above the count, the count is raised to 10 % below the curve (SOC_RAISED, value: the count before). It is never lowered: the voltage stages guard that side. No capacity is measured until the next full point.
- State of charge = (`battery_capacity_mah` · `soc_full_permille` / 1000 + count) / `battery_capacity_mah`, limited to 0 to 100 %. MEAS_BATTERY bytes 6–7 in 0.1 %; 0xFFFF while `battery_capacity_mah` is 0 or no full point is known. Then only the voltage stages apply (FW-45).
- Below `soc_dock_permille`: SOC_DOCK (warning) and request GO_TO_DOCK; it clears 1 % above the threshold. Together with undervoltage stage 2 the more careful one wins (either sets GO_TO_DOCK).
- Battery current missing for more than 1 s: no full point known until the next one.

## Learning the Capacity

A complete cycle is one full point followed by undervoltage stage 3 without a missing battery current. At stage 3 the PMU computes capacity = discharged charge · 1000 / `soc_full_permille`, stores it as `battery_capacity_measured_mah` (0x0008, read only) and logs BATTERY_CAPACITY_MEASURED. Values below 1000 mAh are not reported.

The measurement is not adopted automatically: the owner checks it on the service page and writes it to `battery_capacity_mah` with SAVE_ALL. Reason: the PMU never saves the parameter set on its own, and stage 3 ends in a shutdown. Do not learn with raised arms: at stage 3 they would drop. Learning run: charge at the station until it stops, work until the request GO_TO_DOCK, then stop as planned with the arms laid down and discharge further with the computer only until stage 3, under supervision; charge soon afterwards. Until a capacity has been learned, 14 000 mAh (80 % of the nominal 17.5 Ah) is a cautious value for `battery_capacity_mah`; with it GO_TO_DOCK comes well before the voltage stages.

## Battery Record

Flash area "battery", 8 KiB, ring of 256 records of 32 bytes; the newest valid record is restored at start.

| Bytes | Content |
|---|---|
| 0–3 | sequence (u32, continues across restarts) |
| 4–5 | version (1) |
| 6 | flags: bit 0 full point known, bit 1 count raised since then (FW-96) |
| 7 | 0 |
| 8–11 | count relative to the full point, s32 mAh |
| 12–15 | measured capacity, u32 mAh |
| 16–19 | number of full points, u32 |
| 20–27 | 0 |
| 28–31 | CRC-32 of bytes 0–27 |

Written at the start and end of charging, at a full or empty point, after every 100 mAh of change and before the self-hold is released. About 100 records per day of operation; each of the two 4 KiB sectors is erased about every 2.5 days.

## Limits

- Charge or discharge while the PMU is off is not counted. After switching on, the voltage lifts a count that is more than 10 % too low; the full point corrects it when the battery is nearly full.
- `soc_full_mv` (40.8 V), `soc_full_permille` (95 %) and the three points of the voltage curve are start values, the curve from a typical cell. They must be set from a measured charge and discharge curve of the real battery with the robot switched on (FIRMWARE_ANFORDERUNGEN.md, open points).
- No LED pattern for charging yet.

## Checks on Hardware

With the station equipment, once its own checks are passed. Arms down, wheels off the ground.

1. Nothing charges, CALIBRATE_HALL_ZERO: 0.0 A ± 0.1 A, also after an hour. Charging with 2 A: shown as 2.0 A ± 0.1 A.
2. Docked, computer on, drives locked, battery contact open: STATION_SUPPLY after 3 to 4 s, battery current below 0.03 A, MOTION_ENABLE refused. With the computer under full load it stays.
3. The station switches off: the computer runs on, STATION_SUPPLY ends 5 s later.
4. Switched off at the station with the button: the computer's supply from the station ends within 5 s after the PMU has opened the main switch. No MAIN_SWITCH_STUCK after the next start.
5. Diode at J9 bridged, battery below 40 V, drives locked: CONVERTER_DIODE after 5 s, no current into the battery. Remove the bridge. The same at J10.
6. Charged by about 5 Ah while switched off, then switched on: SOC_RAISED, unless the count was within 10 %.

## Tests

Host tests `firmware/pmu-esp32/test_host/test_battery.c` (detection and release times, station supply, rise after switching on, Hall check, counting, full point once per edge, GO_TO_DOCK hysteresis, capacity measurement, record restore and damaged record, write rate) and `test_app.c` (planned stop and inhibit while charging, no enable during and after charging without a command, calibration, Hall fault, station supply, shorted diode, charged while off; the random runs dock as well). End to end against the simulated PMU: `src/homemy_pmu_service/test`.
