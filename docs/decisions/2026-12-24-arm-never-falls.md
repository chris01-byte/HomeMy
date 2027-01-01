# The Arm Never Falls Because of a Dropout

Status: accepted, owner decision of 2026-12-24. The arm's part is built and tested in simulation only. The power board's part was decided on 2026-12-25 and is kept by the PMU work, see below.

## Context

Until now the arm was meant to fall into its hanging pose at every loss of bus or power (decision of 2026-12-21). The arm is expensive and heavy: in the simulation the hand lands at 3 to 6 m/s after a fall. Lowered slowly it is 0.33 m/s at most.

## Decision

**A dropout of bus, adapter, program or computer never drops the arm. It holds its pose or goes down slowly. It may fall only in a real emergency, when the power is gone.**

Not selected: falling as the safe state (as before), and a brake at J2 that closes without power. Only the brake would also cover a loss of power; it needs a mechanical change of the arm.

Arm repository, in its `main` since 2026-12-25 (its `docs/fallsicherheit.md`):

- The motors' own watchdog is off. Without the bus each motor keeps its last set point.
- The node `arm_waechter` lets no command through that takes the force from a motor that holds. After a fault it holds until a person releases again or has the arm lowered; the arm stays up meanwhile.
- `arm/freigeben` with false lowers a raised arm in about 10 s, without driver or path planning, and only then switches the motors off.

## Evidence

- Simulation with the real driver, 2026-12-25: 18 causes triggered with a raised arm, among them bus and USB cable out for 0.5 to 8 s, a bus cable loose inside the arm, driver, watchdog and bridge frozen or killed, one motor failed, motors too hot. The arm held (0.0°, one motor failed: 0.1°) or went down slowly. The version before fell.
- Simulation, 2027-01-01: a battery that loses 12 V per minute and then cuts. The arm was down 2.8 V before, at 0.44 rad/s at most; without the limits it fell at 11 rad/s. A dip to 30 V for 3 s changed nothing.
- Manual of the motors: `canTimeout` 0 switches the watchdog off, the factory setting. That the motor then keeps its last set point is stated by another free driver for these motors, and not measured yet.

## Impact

### The Power Board

It cuts both arms, base and lift together (`TOP-003`). The owner decided its part on 2026-12-25 in two steps. The authority is `docs/decisions/2026-12-25-arms-go-down-first.md` on the branch of the PMU work (`claude/elegant-galileo-ymh7qq`); in short:

| Case | State |
| --- | --- |
| Causes that leave time: high battery current, high current at a standstill, warm main switch, foreign voltage on the charge sensor | step 1, built and tested with the simulated power board: the arms go down first and get 20 s |
| Battery runs empty | the arm lies down by itself below 33.0 V at its motors (arm repository since `a187039`, Simulation, 2027-01-01), and at 33.0 V the PMU has the arms parked before it shuts down. The battery cuts at 27.5 V |
| Joint parameter `CAN_TIMEOUT` | 0 (off), set only by `arm_waechter` |
| Computer silent for 0.5 s | **still cuts the power, raised arms drop.** Step 2 keeps it on, once two things are shown on real parts: the arm motors hold without the bus (`tools/haltetest`; an RS00 and an RS02 do, for 10 min and through ten interruptions, each alone on a table and without load, 2026-12-31), and wheels and lift stop on their own. All conditions: [contract](../../contracts/hardware/pmu-arms-hold.md) |
| Emergency stop, short circuit, dangerous voltage, defect of a power switch, restart of the power board | cut at once, the arms drop |

Wheels and lift do **not** stop on their own today: `homemy_drivebase` commands speeds, a wheel motor keeps its last speed until it gets a stop, and the lift has no program yet (`contracts/hardware/drivebase-commissioning.md`, "Known Gap"). An earlier version of this file called that solved; it is an open precondition. Leaving the power on would let the robot roll on.

20 s are enough for the arm: from the highest poses, empty and with 0.85 kg, lowering takes 11.0 s at most (Simulation, one arm, 2026-12-25). If the arm comes to rest on something first, the motors stay on as a brake and `arm/freigeben` reports a failure.

Until step 2: work with raised arms only where they may fall.

## Validation

`python3 tools/context/brief.py --check` passes. In the arm repository: unit tests, the flows `ablauf_halten.py`, `ablauf_sim.py` and `ablauf_planung.py`, and planted faults (results in its `docs/fallsicherheit.md`). Nothing has run on hardware.

## Risks and Rollback

- The arm does not let go when it is stuck somewhere either. It then presses with at most its torque limits, about 20 to 30 N at the hand. `arm/freigeben` with false makes it yield, otherwise the emergency stop.
- A motor switches itself off when the voltage sags (undervoltage fault); then its joint falls. The supply needs reserve for both arms, base and lift at once.
- The motors keep holding after all programs have ended. Lower the arms before stopping the software or switching off the power.
- **Real motors of both kinds hold without the bus (owner, 2026-12-31):** an RS02 and an RS00, each alone on a table, 1 Nm at most, no load. After 10 min with the USB cable pulled they stood at most 0.11° off their pose, after ten interruptions at most 0.13°, still in operation, and both kept to their torque limit (`tools/haltetest --lang` in the arm repository). This was the condition before any arm moves. Not shown: under load, warm, several motors on one bus. When the arm moves for the first time is the owner's decision.
- **Without power an RS02 does not brake,** not even turned fast by hand (2026-12-31); J1 to J4 are RS02, so at a loss of power the arm falls without damping.
- Rollback: the arm repository's commit `80cf87f`; then the motors let go 0.2 s after the last set point.
