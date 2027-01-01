# The Power Board Lays Down the Arms Before It Cuts the Power

Status: accepted, owner decision of 2026-12-25 ("ja" to two steps). Step 1 built and tested with the simulated power board only. Step 2 since 2026-12-27 with an own switch for wheels and lift on board A5 (owner: "Platine A5 zeichnen"): without the computer these lose their power and free arms keep theirs, also in motion. [Contract](../../contracts/hardware/pmu-arms-hold.md); board drawn, PMU side built and tested in simulation, off as delivered.

## Context

The arm must not drop because of a dropout; it holds or goes down slowly, and falls only when the power is gone ([owner decision of 2026-12-24](2026-12-24-arm-never-falls.md)). The power board (PMU) cuts both arms, base and lift together. It did so at once for causes that leave time, and gave the arms 10 s, just what the arm needs to go down.

Simply leaving the power on is no answer for a dead computer: the wheel motors keep their last speed until somebody stops them (`contracts/hardware/drivebase-commissioning.md`, "Known Gap"). The robot would roll on, and only the emergency stop could end it.

## Decision

**Step 1, now, software only.** Wherever the time allows, the arms go down first, and they get 20 s instead of 10 s.

| Cause | Before | Now |
| --- | --- | --- |
| Battery current above 50 A for 2 s | locked at once | arms first; still above 50 A for 1 s during the stop: locked at once |
| Current at a standstill above 12 A for 2 s | locked at once | arms first; above 24.5 A at once, because the thinnest cable does not bear more for that long |
| Main switch warmer than expected | locked at once | arms first |
| Foreign voltage on the charge current sensor | locked at once | arms first |
| Emergency stop, short circuit, dangerous voltage, defect of a power switch | locked at once | unchanged |
| Computer silent for 0.5 s | locked at once | unchanged until step 2 |

Time limit for a shutdown 100 s instead of 90 s. The flashing of the held button ends after 5 s, the moment to let go: whoever goes on holding lets the hardware cut the power after 9 to 23 s, and arms still on their way drop.

**Step 2, only after these have been shown on real parts:**

1. The arm motors hold their position without computer and bus (`tools/haltetest` in the arm repository). **Shown on a table on 2026-12-31** by the owner: one RS02 (J1 to J4) and one RS00 (J5, J6), each alone and with 1 Nm at most, held with the program silent, for 10 min with the USB cable pulled and through ten interruptions, at most 0.13° off, and kept to their torque limit (at most 3 % above it by their own reading, [numbers](../../contracts/hardware/pmu-arms-hold.md#evidence)). Open: load, warm motors, several motors on one bus (bench guide, 17.3).
2. Wheels and lift stop by themselves when their program, their bus or the computer dies. **With speed commands they do not, with short position steps they do, but those were not selected (below).** Measured by the owner on 2026-12-26 with a real ESS23-RS on a table, without gearbox and load (`tools/radmotortest`):

   | Motor | Speed commands, then no signal | A new target every 0.1 s, 0.3 s ahead, then no signal |
   |---|---|---|
   | 60 rpm | turned on for all 10 s, with the program silent and with it killed; seen also with the USB plug and with A and B pulled | even (slowest part 95 % of the speed), ended by itself after 0.20 revolutions |
   | 150 rpm, 0.12 m/s | turned on for all 10 s with the program silent | even (95 %), ended by itself after 0.51 revolutions |

   So the manual is right: in speed mode the motor "runs at a constant speed" (StepperOnline, Modbus Series Bus Driver Function Manual V1.0, PDF p. 17). When the owner once saw a motor stop, it probably had no power: power and data share one plug (hardware manual ESS23-RS, PDF p. 9). In steps it stands about 0.35 s after the last target, 4 cm at 0.12 m/s, calculated from the distance; 0.5 s are allowed.
   **Not selected on 2026-12-27: driving in short steps.** The owner left it to the two sessions that are responsible for driving, the HomeMY driving simulation and Amadeus. They agreed on speed commands, as Amadeus drives. The owner had measured the steps before, with the same motor and changing speeds (`tools/radmotortest`, results of 2026-12-27): it takes the steepness of its ramp from the last change of the commanded speed. After 60 to 61 rpm it brakes with only 10 rpm per second, falls far behind, and obeys a stop up to 0.73 s late; a drive of 60 s ended 1.05 m off. A detour over half the speed before every small change brought that down to 15 mm, but it rests on behaviour that no manual describes, and nothing was driven with gearbox and load.
   **Ways that are left for step 2:**
   - *While base and lift are locked, for example during work at a table.* **Selected: the owner said yes on 2026-12-27** ("Beides machen", in the chat of the driving session). A motor that has carried out its stop does not start again by itself. If the computer falls silent then, the power stays on and the arms hold; in motion it goes at once, as now. This needs no new board: nothing in the enable chain of A4 comes from the computer, only the firmware ties the watchdog `ESP_WDI` to the heartbeat. Built on both sides the same day and replaced by the own switch below before it was ever switched on.
   - *An input X0 to X3 of the motors as emergency stop* with inverted level (PDF p. 28, 73, 86), for which board A4 has no output.

Then a silent computer no longer cuts the power. The arms hold, and after a waiting time the PMU lowers them itself over the CAN bus it shares with the joints: one fixed frame per motor, damping only. That ends the rule that the PMU sends only 11-bit identifiers, so it needs its own review.

Not selected: leaving the power on for a silent computer right away, because of the wheels. Separate switches for the arms and for base and lift: the strongest solution, but a new board; to be decided with the second motion switch that is planned before use at a customer. **Taken up again on 2026-12-27:** the owner asked for it before any board is ordered ("Schalter ausarbeiten"). The [draft](../../hardware/power-management-unit/reviews/2026-12-27-eigener-schalter-raeder-lift/README.md) puts a small switch for base and lift behind the motion switch. **Selected the same day** ("Platine A5 zeichnen"): [board A5](../../hardware/power-management-unit/rev-a5-layout-280x260/README.md).

## Evidence

- Firmware core: every cause of the table with parked and with missing arms, both limits for the current, letting go of the button. Nine planted faults were all noticed.
- Whole chain with the simulated PMU, 2026-12-25: during a planned stop **the motion gate stayed open and the robot drove on** at 0.1 m/s until motion locked. This was so before with 10 s. Repaired the same day (`contracts/ros/motion-gate.md`, rule 8): the gate now closes within 0.5 s of the stop, while the drives still have their power (`src/homemy_boot_manager/test/test_chain.py`; without the rule the test fails).
- Do 20 s last? The arm work measured in simulation: at most 11.0 s from twelve poses, the highest among them, empty and with 0.85 kg. Only one arm at a time; both together are not measured.
- The current limit: 13 200 A²s for 1.0 mm² copper from 70 to 160 °C without any cooling. The firmware computes it with the times that are set.

## Risks and Rollback

- The drives keep their power up to 20 s after such a cause. Base and lift have to stop within 1 s by software: the base does (motion gate), the lift has no program yet (`contracts/ros/motion-control.md`).
- Until step 2, raised arms still drop when the computer dies. Cutting the power is right until then: the wheels would turn on (measured 2026-12-26).
- **While the robot carries something, its arms are up during the drive** (owner, 2026-12-25). If a wheel cannot be stopped or the drive program dies, the PMU cuts the power, and arm and object drop. That is safe for the drive but against the rule for the arm. It must become the last resort: something else has to stop the wheels first.
- **A guard process stops the wheels, and the power only goes if one of them turns on** ([decision](2026-12-26-every-program-comes-back.md)). Measured on 2026-12-26 with the real drive program, its guard, the real motion gate and the PMU in simulation, at 0.1 m/s:

  | The drive program | the power at first | since the guard notes which motor did not stop |
  |---|---|---|
  | crashes | cut in 5 of 8 cases, after 1.1 to 1.3 s; the arms would have dropped for nothing | stays on |
  | crashes, and the wire of one motor is broken | cut in 4 of 6 cases; in the other two nobody did it, and the wheel turned on | goes at once |
  | hangs | cut in 3 of 3 cases, after 1.2 s, before the guard acted | stays on, the guard acts after 0.7 s |

  Measured again by the PMU session, 26 of 26 runs as wanted: 6 for each row; also 4 with the USB port gone (power off after 0.2 to 0.5 s) and 4 with the guard dead as well (after 1.6 to 1.9 s). Test: `test_the_drive_program_is_gone_while_the_wheels_turn` in `src/homemy_boot_manager/test/test_chain.py`. If the whole computer dies, no guard helps: that stays with step 2.
- After step 2 they still drop at an emergency stop, a short circuit, dangerous voltage, a defect of a power switch, and when the PMU itself fails: its restart clears the enable in hardware, which only a new board could change.
- On hardware only single motors have run, each alone on a table. Passing that test switches nothing on: the other points of the [contract](../../contracts/hardware/pmu-arms-hold.md#before-it-is-switched-on-at-the-robot) come first.
- Rollback: `stopp: sofort` for the event in `contracts/hardware/pmu-events.yaml`, or `arms_park_max_ms` back to 10 s.

Details: `contracts/hardware/pmu-behavior.md`, section "Planned stop".
