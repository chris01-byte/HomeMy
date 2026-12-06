# Autonomous charging at a contact station with Hall charge detection

Status: accepted.

## Context

The battery has separate charge and discharge ports. Its charge current does not pass the PMU, so the PMU cannot tell whether a charger is connected. Until now the robot was charged only while switched off. A customer could charge it while it is on, and the cross-review finding GP-17 showed that a charger holding more than about 42.7 V can keep the brake chopper switched on after braking while motion is enabled.

## Decision

The project owner decided on 2026-12-06:

- The robot drives into a charging station by itself and charges through contacts. There is no charging cable.
- The station switches its charger off at 95 % charge.
- A Hall current sensor on the battery charge side reports to the ESP32 whether charging is active. While charging, motion stays blocked.
- When charging has ended, the firmware removes the block. Leaving the station still needs the normal motion request from the mission software; the end of charging does not authorize motion by itself.
- The brake-chopper thresholds stay unchanged (43.0 V on, 42.4 V off).

Not selected: raising the chopper thresholds by 1 V, a voltage divider on the charge port, and charging only while switched off.

## Evidence

- Chopper thresholds, tolerances and the stuck-on condition: `hardware/power-management-unit/reviews/2026-11-16-rev-a2-gegenpruefung/BERECHNUNGEN.md`, section 9.
- Decision log with consequences and open points: `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`, E2f and E10.

## Impact

- PMU revision A3 needs a sensor connector with protected 3.3 V supply and an analog input on ESP32 IO8.
- Firmware requirements FW-90 to FW-94 in `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md`.
- The block covers all drives on the common motion gate: drive, arms and lift.
- The Hall sensor isolates the charge circuit from the PMU ground; whether the BMS charge and discharge negatives share a potential is unknown.
- This supersedes the earlier practice of charging only while switched off. The 2026-09-10 battery record says the charge port is used only with the supplied 42 V charger; the station's charger must meet the same limits.

## Validation

None yet. The sensor, station and firmware do not exist.

## Risks and Rollback

- The block is firmware only. If the firmware fails, the robot could leave the station while the charger is on; there is no cable to tear. A chopper stuck on after braking is limited by its hardware temperature shutdown.
- The station (in planning) ends charging at a voltage threshold. Because the robot draws 25 to 65 W while docked, the contact voltage depends on current; the 95 % threshold must be set by measurement, and a lower restart threshold is needed if the robot stays docked.
- Proposed sensor: Pololu 5240 carrier with Allegro ACS71240KEXBLT-010B3 (3.3 V, ±10 A, 132 mV/A, 1.65 V zero point); not yet tested.
- Rollback: charge only while switched off and fit R304 = 9.76 kΩ for 1 V higher chopper thresholds.
