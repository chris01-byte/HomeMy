# Motion Control Contract

Status: proposed (2026-12-23). Owner: project owner. Implementer: the motion controller of the robot software (joints, base, lift), which does not exist yet. Counterparts: PMU (`../hardware/pmu-behavior.md`), PMU service and bridge (`pmu-linux.md`), lifecycle manager (`lifecycle-manager.md`). No drive is connected before the points marked **gate** have been shown on the bench without load.

The numbers are limits of the board, the battery and the drives. They do not protect people: a separate safety contract with force, speed, workspace and the behavior when a person comes close must exist before a drive moves under software control (open, project owner).

## Drives

Sixteen: twelve arm joints (RobStride RS00, RS02) on CAN, two base drives and two lift drives (ESS23) on RS485. "All drives" always means these sixteen.

## When Motion Is Allowed

- Move only while the PMU reports ENABLED. In STOPPING_PLANNED only what PARK_ARMS asks for: stop base and lift, lay down the arms. In every other state, and without a PMU status younger than 0.5 s, stop base and lift and discard task and setpoints.
- For the base the motion gate does this (`motion-gate.md`, rule 8; there a status may be 1 s old). Before 2026-12-25 it did not, and the robot drove on during a planned stop until motion locked.
- Move only after an enable that the motion controller has requested itself, never because the PMU became ENABLED for another reason: otherwise an old task would start when somebody enables on the service page.
- The robot software may enable again and acknowledge faults by itself after every stop (owner decisions 2026-12-19 and 2026-12-23). After an emergency stop (`/homemy/safety/estop`) the running order has ended: enable only for a new order by a person, not for one that the software gives itself; whether one came in between tells `estop_seq` in `/pmu/status` (`pmu-linux.md`; owner decision 2026-12-24, `docs/decisions/2026-12-24-after-an-emergency-stop.md`).
- ENABLED comes about 2.4 s after the request: the PMU first warns on the LED strip. After 5 min without movement (MOTION_IDLE all the time) it asks for parked arms and locks; for the next task the motion controller enables again.
- Never re-send a stop command that lets a raised arm drop (RobStride type 4) as long as an arm is not in its rest position and the PMU has not locked motion.

## After Every Stop

Every loss of the motion bus is a power failure for the drives: limits, supervision and reference are gone. After each enable, before the first movement (**gate**):

1. Read back identifier and type of each drive. Joints use the private RobStride protocol with 29-bit identifiers only; no node may send an 11-bit identifier in 0x300–0x33F.
2. Joints: stop command with fault reset (type 4), read position, mode and limits, set and read back mode, torque, speed and current limit with the volatile write (type 18), take the present position as setpoint, then enable (type 3).
3. `CAN_TIMEOUT` of every joint 0 (off): without the bus a joint keeps its last set point instead of letting go (owner decision 2026-12-24, the arm never falls because of a dropout). Only the program `arm_waechter` of the arm sets it. **Gate:** one real motor of each type on a table has shown that it holds without the bus (`tools/haltetest` in the arm repository). Passed on 2026-12-31 by one RS00 and one RS02, 10 min each ([numbers](../hardware/pmu-arms-hold.md#evidence)).
4. Lift: reference run. Base: distance counters start at the present position. ESS motors: write ramps and start speed again. Without power for 10 s one had forgotten them: 100 ms, 100 ms and 30 rpm instead of 99, 99 and 5 (0x001E to 0x0020, measured 2026-12-26).
5. A joint whose working range times its additional reduction exceeds 360° has lost its absolute position; it needs an absolute encoder on the joint side or a mechanical stop within one turn.

Scaling of torque and speed comes from the type data (RS00 ±33 rad/s, ±14 Nm; RS02 ±44 rad/s, ±17 Nm). The example in the RS00 manual has `V_MIN` = `V_MAX` = 33 and would command −33 rad/s for every value; a calculation test for −33, 0 and +33 rad/s runs before a joint is supplied (**gate**).

## Limits

| Quantity | Limit |
|---|---|
| Battery current, peak | smallest of 45 A, (voltage without load − 31.5 V) / source resistance, and the temperature limit of the PMU |
| Battery current, continuous | 35 A until measured in the robot; 10 A on average until the battery has a temperature sensor |
| Current per arm | 25 A |
| Output J7 / J8, continuous | 12 A / 10 A |
| Energy fed back by arms and base together | 8.6 A (370 W); proposal 60 J per braking; above 6 rad/s staggered or flatter ramps |
| Joint torque limit | 1.3 times the measured holding torque, at most 60 % of the factory limit; 40 % from undervoltage stage 2 on |
| Continuous holding torque | RS00 3.6 Nm, RS02 6 Nm with an equivalent cooling surface; without one the measured, smaller value |

Source resistance: the same value as `source_resistance_mohm` in the PMU. Starts of several drives are staggered by 0.1 s. Winding temperature and overload flag of the joints are evaluated; an arm is laid down before its drive switches off.

## Supervision

| Failure | Reaction |
|---|---|
| One base drive reports an alarm or does not answer (both polled every 50 to 100 ms) | stop the other one at once; if that fails, DRIVE_STOP_NOW, and MOTION_STOP_NOW if the PMU does not take that. Built for the base on 2026-12-25 (`motion-gate.md`, rules 6 and 8) with the stop command proven on the source robot, 0x0027 = 0x0100; open for the lift |
| No answer of any RS485 drive for 0.3 s | DRIVE_STOP_NOW, the arms keep their power; if the PMU does not take that, MOTION_STOP_NOW, although raised arms drop: wheels keep their last speed (measured 2026-12-26), and nothing else stops them (`../hardware/drivebase-commissioning.md`, "Known Gap"). Built for the base: also when the drive program falls silent while a wheel turns, but only if its guard process has not stopped every wheel (2026-12-26, `motion-gate.md`, rule 8). So wheels and lift keep their power when that program only crashes or hangs |
| No answer of a joint for 0.3 s | hold the other joints, planned stop; the joint itself keeps its last set point |
| Motion controller hangs or restarts | the bridge notices it by the running number of `motion_flags` (`pmu-linux.md`) and reports FAULT |

The base is moved with speed commands, as on Amadeus. Without a signal its motors keep their last speed (measured 2026-12-26), so a silent computer has to take their power at once. On board A5 wheels and lift have a switch of their own, and free arms keep theirs (`../hardware/pmu-arms-hold.md`, off as delivered). Short position steps, with which a motor stops by itself, were measured and not selected on 2026-12-27 (`docs/decisions/2026-12-25-arms-go-down-first.md`, step 2). Whoever moves an ESS motor to positions, the lift for example, has to know its ramp: the steepness follows from the last change of the commanded speed, and after a small change a stop comes late (`tools/radmotortest/README.md`). Joints move only with a position gain above 0. RS485 adapters are assigned by serial number or USB port, and the four Modbus addresses are checked for being different at start.

## Requests of the PMU

| Request | Who | Within | Answer |
|---|---|---|---|
| PARK_ARMS | motion controller, also without a lifecycle state: the manager may be the program that has failed | stop base and lift within 1 s, then lay down the arms with limited force and speed, 15 s at most; if something is in the way, move back instead of standing still; if it cannot plan, `arm/freigeben` with false lowers them in about 10 s | ARMS_PARKED: cleared when the request arrives, for at least 0.5 s, then set from the measured positions of all twelve joints; MOTION_IDLE from the measured standstill of all sixteen drives. The PMU locks motion when both are set. Gaps of a joint's answer below 0.3 s do not change the flags. |
| REDUCE_LOAD | motion controller | 0.5 s | current down to the smallest limit above; with a hot resistor bank flatter braking ramps |
| CHARGING | motion controller | base stands within 1 s | MOTION_IDLE |
| STATION_SUPPLY | – | no request: the charging station supplies the robot. MOTION_ENABLE is refused until 5 s after it has switched off; end it with `/dock_leave` ([`charging-station.md`](../hardware/charging-station.md)) | – |
| DRIVES_OFF | motion controller | 1 s | DRIVES_OFF: all sixteen disabled and read back, or motion bus below 12 V |
| GO_TO_DOCK | mission layer | no new tasks, finish the running one | – |
| SHUTDOWN_PENDING | lifecycle manager | `lifecycle-manager.md` | – |

Without a chopper (CHOP_NOT_READY) flat braking ramps apply from the first loss of the ready signal on, until the arms are laid down.

## Restart and Update of the Computer

A planned stop comes before every restart, poweroff and software update. The first systemd unit to be stopped triggers it (`ExecStop` calls `/pmu/motion_stop_planned` and waits for LOCKED, time limit above 25 s); in the signal handler of a service it would come too late.

## Acceptance (**gate**, on blocks, a person present)

Pull the RS485 cable and the USB plug during operation; pull J17 with one unloaded joint; one arm against a stop, at most 25 A; stop and kill the motion controller (`kill -STOP`, `kill -9`); record the bus for 10 min and find no foreign identifier in 0x300–0x33F; switch the robot off twenty times.
