# PMU Charging and State of Charge Contract

Status: proposed (2026-12-19). Part of `pmu-can-interface.md`; implemented in `firmware/pmu-esp32/components/pmu_core/src/battery.c` (host tests and simulated PMU only).

Owner: project owner. Sources: FW-45 and FW-90 to FW-94 (`hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md`), decisions E10 (charging station, Hall sensor on the charge side, station stops at about 95 %) and E11 (undervoltage stages). Parameters and events: `pmu-parameters.yaml` (0x0008, 0x010A to 0x010D, 0x0501 to 0x0508), `pmu-events.yaml` (0x0105, 0x0601 to 0x0607).

## Charging

- The Hall sensor (Pololu 5240, 132 mV/A, zero 1.65 V) measures the charge current. On board Rev A4 a 47 kΩ resistor sits in the signal wire next to the sensor: with R403 (100 kΩ) the ESP32 pin sees 1.12 V at zero current and 89.8 mV/A. The resistor is required, because the pin must stay below 1.4 V while the ESP32 starts. The 6 dB range ends at 1.6 V (5.3 A). The INA228 does not see it: the BMS has separate charge and discharge ports (BAT-003).
- Charging starts when the charge current stays above `charge_threshold_ma` for `charge_detect_ms` (CHARGING_START, value: current in mA). It ends when the current stays below the threshold for `charge_release_ms` (CHARGING_END, value: mAh charged in the session).
- While charging: request bit CHARGING, motion inhibit bit 3, planned stop of a running motion (arms parked first, FW-64). The PMU neither sets the latch nor `ESP_MOTION_REQUEST`. The end of charging removes only the inhibit; driving off needs a new MOTION_ENABLE (FW-92).
- Hall signal below `hall_valid_min_mv` for 200 ms (an open cable reads 0 V over the pull-down): HALL_NO_SIGNAL. Charging could no longer be seen, so motion stops as planned and inhibit bit 3 refuses a new enable; both end with the cause. Above `hall_valid_max_mv` a foreign voltage may be on the sensor cable: HALL_SIGNAL_INVALID, planned stop as well, because 47 kΩ keep it off the input and locking the drives would not remove it. Meanwhile only the discharge is counted.
- `charge_sensor_present` = 0 is the fallback without a sensor (E10): no charging detection, no fault, but the warning CHARGE_SENSOR_OFF after every start. The robot may then be charged only while it is switched off. It can be changed only with motion locked.
- CALIBRATE_HALL_ZERO stores the Hall voltage averaged over about 1 s as `hall_zero_mv`. Without argument it is refused while charging or while the current is above the threshold. With byte 2 = 1 a person confirms that the charging plug is out; then only the limits of `hall_zero_mv` decide, because sensor and converter together may be off by more than the threshold. Like every calibration it applies until SAVE_ALL makes it permanent.

## State of Charge

- Counting: charge current (Hall) in, battery current (INA228) out, every cycle. The count is kept relative to the last "full" point.
- Full point: not charging and the voltage without load drop (FW-43) at or above `soc_full_mv` for 10 s. Set once per rising edge; the state of charge is then `soc_full_permille` (95 %, the station's stop point). SOC_SET_FULL logs the estimate before the correction (65535 = unknown); its spread shows the counting error.
- Empty point: undervoltage stage 3 (FW-40) is 0 %.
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
| 6 | flags: bit 0 full point known |
| 7 | 0 |
| 8–11 | count relative to the full point, s32 mAh |
| 12–15 | measured capacity, u32 mAh |
| 16–19 | number of full points, u32 |
| 20–27 | 0 |
| 28–31 | CRC-32 of bytes 0–27 |

Written at the start and end of charging, at a full or empty point, after every 100 mAh of change and before the self-hold is released. About 100 records per day of operation; each of the two 4 KiB sectors is erased about every 2.5 days.

## Limits

- Charge or discharge while the PMU is off is not counted. A robot charged while switched off reads too low until the next full point; the voltage check after start corrects this when the battery is nearly full.
- `soc_full_mv` (40.8 V) and `soc_full_permille` (95 %) are start values. They must be set from a measured charge and discharge curve of the real battery with the robot switched on (FIRMWARE_ANFORDERUNGEN.md, open points).
- No LED pattern for charging yet.

## Tests

Host tests `firmware/pmu-esp32/test_host/test_battery.c` (detection and release times, Hall check, counting, full point once per edge, GO_TO_DOCK hysteresis, capacity measurement, record restore and damaged record, write rate) and `test_app.c` (planned stop and inhibit while charging, no enable during and after charging without a command, calibration, Hall fault). End to end against the simulated PMU: `src/homemy_pmu_service/test`.
