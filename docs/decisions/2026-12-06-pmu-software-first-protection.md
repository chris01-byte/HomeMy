# PMU protection: software acts first, hardware is the fixed backstop

Status: accepted.

## Context

The PMU switches off on undervoltage, overvoltage and overcurrent through fixed analog thresholds. The cross-review of 2026-11-16 (GP-15) showed that the main switch reacts to undervoltage within about 10 µs, so a short load step on a half-empty battery removes all power before Linux can shut down. The project owner wants thresholds that can be changed in operation; only software can provide that.

## Decision

The project owner decided on 2026-12-06:

- Shutdowns whose thresholds should be adjustable are performed first by the ESP32 firmware, with parameters for every threshold and delay.
- Hardware protection stays as a fixed backstop behind the software. It is set low enough and slow enough that it does not act before the software in normal operation.
- First application: undervoltage. The main-switch filter becomes about 0.5 s (C6 = 47 µF), the motion-gate undervoltage latch gets a filter of 0.1 to 0.2 s, and all software undervoltage thresholds stay above 30.4 V.

Not selected: hardware as the acting undervoltage layer, and removing the hardware undervoltage shutdown.

Explicitly not moved to software: short-circuit shutdown, the analog brake chopper, the watchdog, the startup window and the motion-enable latch.

## Evidence

- Calculations and tolerances: `hardware/power-management-unit/reviews/2026-11-16-rev-a2-gegenpruefung/BERECHNUNGEN.md`, section 8, and finding GP-15 in `BEFUNDE.md`.
- Decision log with values and known limits: `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`.

## Impact

- Firmware requirements are collected in `hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md`. No firmware exists yet.
- Board changes are scheduled for revision A3; the A2 KiCad project is unchanged and all release flags stay false.
- `contracts/hardware/customer-power-on.md` remains valid: hardware protection may still remove power without waiting for Linux, now only as the backstop.
- Safety: until the firmware is written and tested, only the hardware protects. The current A2 hardware still has the fast undervoltage reaction.

## Validation

No test was run. The decision is a design rule; values were checked by calculation only.

## Risks and Rollback

- A firmware fault leaves the slower hardware backstop as the only layer; its thresholds must be measured on the prototype (`REV_B_VALIDATION.md`, B07).
- Rollback: fit the previous C6 value and leave the new motion filter unpopulated; software thresholds are parameters.
