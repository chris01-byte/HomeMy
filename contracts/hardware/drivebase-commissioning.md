# ESS23-RS Drivebase Commissioning Contract

Status: proposed for HomeMy. The driver is ported as `src/homemy_drivebase` with a non-moving default and tested in simulation against simulated motors (2026-11-20). No real-motion profile exists; nothing has run on the HomeMy motors.
Owner: HomeMy drivebase integration.
Source reference: chris01-byte/Roboter_ws src/base_hardware/ at commit 05439c7a13d7a92e69b9eb4663e3a2a1b44626a1.

## Scope

HomeMy uses the same ESS23-RS NEMA23 closed-loop drive family as the source robot. The controller protocol and fail-closed software behavior are candidates for staged adaptation. The HomeMy chassis is different, so no source geometry, calibration, wiring assumption, or real-motion setting is accepted as a HomeMy value.

## Safe Default

The initial HomeMy drivebase profile is non-moving. It must keep dry-run enabled and RS485 writes disabled until the commissioning record is complete and a person explicitly authorizes a limited test. A reboot, service restart, or valid controller reply never enables motion by itself.

## Portable Behavior Candidates

- Modbus RTU handling and explicit validation of controller writes.
- Absolute encoder-position odometry instead of commanded-velocity fallback.
- Input validation, stale-feedback handling, watchdog stop, and controlled reconnect behavior.
- Low-depth command queueing, finite-value validation, and synthetic regression tests.

- Loss of motor power (HomeMy, owner decision 2026-12-24): at every connection, and after every gap in the answers, the driver reads the ramp and start-speed registers before it writes them. Values that are not its own mean that the motors had no power, on the prototype through the emergency-stop switch. It then reports a new `motors_on_since` and moves only after a zero command; the motion gate ends the order (`../ros/motion-gate.md`, rule 6). Unreadable registers are never overwritten: that would destroy the evidence.
- A motor that does not turn as told (HomeMy, 2026-12-25, `src/homemy_drivebase/homemy_drivebase/follow_watch.py`): an ESS23-RS in alarm has switched itself off but still answers and takes every command, and the self-locking gear holds its wheel. The other motor would turn the robot about it. The driver compares the encoder positions with the speeds that both motors have confirmed. If one turns less than half of what it must, or the wrong way, it stops both within about 0.2 s, reports `motor_fault` with a new `motor_fault_since`, and moves only after a zero command; the motion gate ends the order. Overcurrent and position-error alarms end only by switching the power off and on (manual V1.0, page 12, quoted in review finding K-117), on the prototype with the emergency-stop switch.
- The next speed goes out only when both motors have reached the last one or have stopped (HomeMy, 2026-12-25). The motors count each ramp from the previous speed that they were told, not from their real one (measured on the source robot). A speed that comes too early leaves a rest that they close only at the pace of the new, often tiny step. The driver kept 100 ms between two speeds but not after a stop, nor when the computer stalled. A stop never waits. If it follows right after a tiny speed, the motor rolls out only at the pace of that one, up to 0.7 s in the model; so after a stop the driver waits until the encoders have seen both wheels stand, 1 s at most. Otherwise a wheel lagged behind by 30 of 50 rpm after a change of direction, and the driver took the motor for dead. To check with the real motors: how long they turn on after a stop that comes 20 to 60 ms after a very low speed.
- A motor that does not answer the stop: the driver asks twice, then reports it as `cannot_stop`. For 10 s it tries again every 0.3 s, over a newly opened port and with the stop as its first word, later every 2 s. After 1 s without a bus at 0.10 m/s the robot stands after 12 cm; with 2 s from the start it was 27 cm (simulation, 2026-12-25). See the known gap below.
- The way of a gap (HomeMy, 2026-12-25): if the motors had power all the time, their counters went on, and the first pair after a new connection tells the way, however long the gap was. Before, every connection began the counting anew, and of those 27 cm the odometry knew 2. After a loss of power the counting begins anew as before, because the counters do.

The source uses FC03 for reads and FC06 for writes. Exact register mapping and response behavior must be verified on each HomeMy controller before use.

## Required Measurements and Confirmation

Record these values only after the HomeMy chassis is complete:

| Area | Required HomeMy evidence |
| --- | --- |
| Chassis geometry | measured wheel radius, wheel centers, wheel separation, wheel positions, physical footprint, and sensor mounting relation |
| Drive train | confirmed gear ratio, wheel direction, safe speed range, and observed acceleration and braking behavior |
| Controller identity | RS485 device path, motor IDs, left/right inversion, baud and serial settings |
| Encoder protocol | absolute-position word order, counts per motor revolution, segment and resolution values, sign behavior, and reset behavior |
| Odometry | independent straight-line and turn references over short and long distances; uncertainty derived from repeated measurements |
| Safety | independent emergency stop, motion-gate topology, safe stop behavior, and no-motion state after start, error, and shutdown |

Do not reuse source values for wheel radius, effective track width, gear ratio, motor inversion, motor ID, device path, encoder enable values, speed limit, acceleration, braking, start RPM, or covariance. Matching motors do not prove matching vehicle behavior.

## Commissioning Sequence

1. H0: verify the robot is stationary, motion is hardware-gated, and no uncontrolled drive process owns the serial port.
2. H1: first set the address of each motor with its switches, without power: only SW2 on is 1 (left), only SW3 on is 2 (right), SW1 is the terminating resistor, and SW2 to SW5 all on resets it to the factory settings (manual, page 11, looked up by the PMU session on 2026-12-26). Then perform read-only controller identification and encoder-register checks with no motor command.
3. H2: verify encoder units, word order, signs, and controller configuration using the approved read-only or lifted-wheel procedure. On this drive only the lifted wheels remain: the gear holds them, and a motor without power does not answer, so nobody can turn a wheel by hand (source robot, 2026-08-13). The driver refuses to run without a value. So the one that was measured on the source robot with the same motors (1000 counts per motor revolution, segment 1000, resolution 4000) is entered as an assumption if the registers read the same, and checked at once with the wheels raised, before the robot ever stands on the floor: five turns of a wheel are 50 000 counts, within 1 %.
4. H3: after explicit approval, perform a bounded, low-speed raised-wheel direction and watchdog check. First which motor is on which side: told to turn left, the left wheel must turn the other way than when told to go ahead. Exchanged motors look right as long as it goes straight on (first-start rehearsal, 2026-12-26). Then verify that the controllers forget what was written once they have no power: switch their power off and on, and read them with `ess23_readonly_check`. It must not show the ramps of the driver (99 ms). Otherwise the driver cannot notice the emergency-stop switch. Last, with both wheels turning slowly, disconnect the data wires A and B of one motor: the driver must stop the other one and report the right side as `cannot_stop`. Not its plug: that one carries the power as well (manual of the ESS23-RS, page 9), and a motor without power stands still, which proves nothing. Then press the emergency stop.
5. H4: calibrate straight travel and turning against independent external references, the radius first; use both short and long distances to separate fixed offsets from scale error. In the simulation the wheels count 3.2 % too much of every turn (54 turns, 0.25 degrees of scatter), on Amadeus it was 1.7 %; uncorrected, a narrow door is lost after turning round in a room that the map hardly knows (2026-12-26). Steps and formulas: `../../docs/runbooks/first-bring-up.md`, 7.3.
6. H5: verify stale feedback, transport fault, controller reset, reconnect, emergency stop, start, and shutdown behavior all close the motion gate.

Any failed stage keeps real motion disabled. A failed or ambiguous measurement is a result, not a parameter-change invitation.

## Implementation Status (2026-11-20)

- `src/homemy_drivebase` is the source driver with unchanged logic. Names, defaults, and texts are HomeMy's.
- The delivered configuration is non-moving three times over: `dry_run: true`, `allow_rs485: false`, and encoder values of 0, which lock the real encoder path until H2.
- Geometry in the configuration is from the CAD model. Registers and ramps are the source values of the same motor family, kept as candidates for H1 to H3. Wheel radius, track width, inversion, motor IDs, device path, and encoder values of the source are not taken over.
- `ess23_readonly_check` is the read-only tool for H1 and H2. It sends only Modbus read requests.
- The Modbus library is pymodbus 3.14.0 and pyserial 3.5, installed with pip (`requirements-modbus.txt`), the versions the source driver ran with.

Validated in simulation only:

- the 74 source tests of the node's safety wiring, the encoder odometry, and the read-only tool pass unchanged apart from names and HomeMy's locked configuration;
- the driver runs against two simulated ESS23-RS motors on a simulated RS485 bus: a pseudo-terminal carries real Modbus RTU frames between pymodbus and the simulated motors (`src/homemy_simulation/homemy_simulation/ess23_sim.py`);
- `src/homemy_bringup/test/test_drivebase_sim.py`: with the delivered configuration not one byte reaches the bus; unlocked against the simulated motors the driver drives at the commanded speed, turns in the right sense, stops 0.25 s after the last command, refuses non-finite commands, reports a cut bus and reconnects with a stop first, and rejects a jump of the encoder counters without a jump in the odometry;
- in `test_drive_sim_e2e.py` the same driver carries the whole mapping run, the drives to rooms, and the restarts.

- 2026-12-24, same file: the motors lose their power while the direction pad stays held. After the power is back the robot moves less than 2 mm until a zero command came once; with a cut bus instead it goes on by itself.

- 2026-12-25, same file: one motor goes into alarm at 0.2 m/s. Before, the robot turned by 137 degrees within 5 s and the driver reported no fault; now it turns by 5 to 6 degrees and stands. Less than 50 % of what it must turn counts as a fault, unless it is still getting faster.
- The first version of this watch stopped a healthy robot in one of 19 long drives (GitHub, "geschoben", 2026-12-25): driving back, 50 ms of zero, then turning in small steps; the right wheel still had 23 % of its speed after 0.6 s. Its test had not included such stops. Repaired in two ways that each suffice alone: the driver waits as described above, and the watch does not blame a motor that turns faster and faster towards its speed. With the model of the motors, random hard commands and a computer that stalls: 10 false alarms in 75 minutes before, none since, lowest share 90 %. 300 of 300 motors that really died were found, each on the correct side, as fast as before.
- The bus wire of one motor breaks at 0.2 m/s: the driver stops the other one, and the robot turns on by 27 degrees per second, also without any command, until the power is cut.

The simulated motors follow the registers the source driver was proven with. They are no evidence about the HomeMy motors.

### Assumption: Without Power the Motors Forget What Was Written

Read from the motors of the source robot (chris01-byte/Roboter_ws, `docs/PROJECT_MEMORY.md`): on 2026-07-28 ramps of 100 and 100 ms and a start speed of 30 rpm; on 2026-08-13 an acceleration of 100 ms again, although 800 ms had been written since July. That fits values that are lost without power. It is not proof, and the source took the 30 rpm for a remainder of a test with the manufacturer's program. H3 checks it.

The driver can tell the difference only if its values are not those after switching on. Therefore the ramps are 99 ms, not 100 ms: the same driving behavior, but a mark that no motor has from the factory. If a motor rounds the value, the driver sees a loss of power too often, never too seldom.

### Known Gap: No Watchdog in the Motors

An ESS23-RS keeps its last commanded speed until it receives a stop (measured by the owner on one motor on a table, 2026-12-26, `tools/radmotortest`). If the USB adapter or the computer fails while the robot moves, software can no longer stop it. If only the driver process dies or hangs, its guard process stops both motors, 10 to 15 ms after the crash or 0.7 s after the last sign of life, and the driver starts again (2026-12-26, `../../docs/decisions/2026-12-26-every-program-comes-back.md`). Without that the robot drove on by 1.6 m into a cabinet, in the simulation. The simulation reproduces this: with the bus cut, the simulated motors keep turning. On the prototype the external hardware emergency-stop switch covers this case (owner decision 2026-11-20). On a robot with a PMU the motion gate has the power cut (2026-12-25, `../ros/motion-gate.md`, rule 8). The manual knows no stop on communication loss.

In short steps to a position the motor stops by itself (`motion_mode: steps`, `../../docs/decisions/2026-12-26-short-steps.md`). With the whole computer standing still at 0.12 m/s the simulated robot rolled 2.8 cm instead of 35.5 cm in 3 s. One real motor on a table did so too at a constant speed. The delivered configuration commands speeds until the last step of H3 has shown the steps with both wheels raised: they turn as evenly as before, and with the USB plug of the drive adapter pulled they stand within 0.5 s.

## Validation

Before hardware use, ported behavior must pass synthetic unit tests for normal commands, non-finite input, quantization, stale feedback, transport error, semantic encoder error, controller reset, and restart. These pass in simulation as listed above. Hardware results must be logged in a HomeMy-specific commissioning record; source test results are regression evidence, not HomeMy acceptance.

## Rollback

Keep the non-moving profile active, remove the HomeMy drivebase service from customer composition, and preserve the independent motion gate. No rollback may re-enable a previous vehicle's calibration or bypass the hardware safety chain.
