# The Arm Never Falls Because of a Dropout

Status: accepted, owner decision of 2026-12-24. The arm's part is built and tested in simulation only; the power board's part below is open.

## Context

Until now the arm was meant to fall into its hanging pose at every loss of bus or power (decision of 2026-12-21). The arm is expensive and heavy: in the simulation the hand lands at 3 to 6 m/s after a fall. Lowered slowly it is 0.33 m/s at most.

## Decision

**A dropout of bus, adapter, program or computer never drops the arm. It holds its pose or goes down slowly. It may fall only in a real emergency, when the power is gone.**

Not selected: falling as the safe state (as before), and a brake at J2 that closes without power. Only the brake would also cover a loss of power; it needs a mechanical change of the arm.

Arm repository, branch `claude/halten-statt-fallen` (its `docs/fallsicherheit.md`):

- The motors' own watchdog is off. Without the bus each motor keeps its last set point.
- The node `arm_waechter` lets no command through that takes the force from a motor that holds. After a fault it holds until a person releases again or has the arm lowered; the arm stays up meanwhile.
- `arm/freigeben` with false lowers a raised arm in about 10 s, without driver or path planning, and only then switches the motors off.

## Evidence

- Simulation with the real driver, 2026-12-25: 18 causes triggered with a raised arm, among them bus and USB cable out for 0.5 to 8 s, a bus cable loose inside the arm, driver, watchdog and bridge frozen or killed, one motor failed, motors too hot. The arm held (0.0°, one motor failed: 0.1°) or went down slowly. The version before fell.
- Manual of the motors: `canTimeout` 0 switches the watchdog off, the factory setting. That the motor then keeps its last set point is stated by another free driver for these motors, and not measured yet.

## Impact

### What Would Still Drop the Arms in HomeMy

The power board cuts both arms, base and lift together (`TOP-003`). Its contracts are maintained on the branch of the PMU work; the changes are decided there with the owner.

| Where | Today | Needed |
| --- | --- | --- |
| `pmu-behavior.md`, HEARTBEAT_LOST | the motion bus is cut when the computer is silent for 0.5 s | keep it on, the arms hold by themselves. Base and lift stop on their own: the base through its short position steps (`motion-control.md`), never by speed commands |
| the same, the computer stays silent | – | after a waiting time the PMU lowers the arms itself: it shares the CAN bus with the joints, and one fixed frame per motor (type 1, position gain 0, damping only) lets them sink slowly. Then cut the bus. This changes the rule that the PMU sends only 11-bit identifiers |
| `pmu-events.yaml`, `stopp: sofort` | also for causes that leave time: IDLE_CURRENT, I_STOP, MAIN_SWITCH_HOT, CHOP_READY_STUCK, HALL_SIGNAL_INVALID, PARAM_SET_INVALID, PARAM_COPY_DAMAGED | `geplant` (arms down first) wherever the hardware can bear 10 s more. At once only: emergency stop, short circuit, overcurrent found by the hardware, dangerous voltage |
| restart or crash of the PMU firmware | the gate closes | check whether it can stay open through a restart |
| `motion-control.md`, `CAN_TIMEOUT` 4000 to 10000 | the joints let go 0.2 to 0.5 s after the bus fails | 0 (off). Only `arm_waechter` sets it |
| the same, PARK_ARMS | the motion controller lays down the arms | if it cannot plan, it calls `arm/freigeben` with false |

Until then: work with raised arms only where they may fall.

## Validation

`python3 tools/context/brief.py --check` passes. In the arm repository: unit tests, the flows `ablauf_halten.py`, `ablauf_sim.py` and `ablauf_planung.py`, and planted faults (results in its `docs/fallsicherheit.md`). Nothing has run on hardware.

## Risks and Rollback

- The arm does not let go when it is stuck somewhere either. It then presses with at most its torque limits, about 20 to 30 N at the hand. `arm/freigeben` with false makes it yield, otherwise the emergency stop.
- A motor switches itself off when the voltage sags (undervoltage fault); then its joint falls. The supply needs reserve for both arms, base and lift at once.
- The motors keep holding after all programs have ended. Lower the arms before stopping the software or switching off the power.
- **A real motor has not shown yet that it holds without the bus.** The supervised test for it is `tools/haltetest` in the arm repository (one motor on a table, 1 Nm at most). No arm moves before that.
- Rollback: the arm repository's commit `80cf87f`; then the motors let go 0.2 s after the last set point.
