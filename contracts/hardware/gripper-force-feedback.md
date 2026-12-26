# Gripper Force Feedback Contract

Status: proposed; simulation and motorless tests only. No real-hardware run is recorded.
Owner: HomeMy manipulation integration (gripper).
Hardware: [`hardware/gripper/85mm-xl330`](../../hardware/gripper/85mm-xl330/README.md), DYNAMIXEL XL330-M077-T driving a self-locking Tr8x2 lead screw.
Implementation: [`homemy_gripper`](https://github.com/chris01-byte/roboterarm-robstride/tree/main/src/homemy_gripper) in the arm repository, bound in at one commit ([`integration/arm`](../../integration/arm/README.md)). There the node `greifer` drives it.

## Scope

The robot needs to know whether the gripper holds something and roughly how hard it squeezes. Decided requirements (2026-12-19): grasp check plus force per finger within about ±25 %, software only (no added sensor), and force only while the servo actively closes. Torque-off force monitoring, fine force control and slip sensing are out of scope; a load cell under the spindle bearing is the documented upgrade path if they become necessary.

## Safe Default

- Creating the driver never moves the servo. `start()` enables torque and holds the present position.
- Every motion command of the command line requires a person at the gripper who types `ja`.
- The closing direction (`--richtung`) has no default. It is determined in G2 by a person.
- After referencing, a person confirms that the gripper stands wide open, because a wrong direction cannot be detected by software.
- Goal current is limited to 1000 mA by default and 1470 mA at most.
- Abort, error, overtemperature (65 °C) and program exit switch the torque off. The self-locking screw keeps fingers and grip in place.
- The multi-turn encoder position is lost at power-up. The driver alone requires a new reference run then. The arm's node `greifer` remembers the position (Simulation, 2026-12-25): the screw does not move without power, so it compares the angle within one turn and only asks for a reference run if that differs. A person releases the gripper in any case.

## Interface

Inputs: `reference()`, `grasp(force_n | current_ma)`, `open(opening_mm)`, `monitor()` at 5 Hz or faster while holding.

Output `GripStatus`:

| Field | Meaning |
| --- | --- |
| `state` | `unreferenced`, `idle`, `empty`, `grasped`, `lost`, `error` |
| `opening_mm` | pad opening from the encoder and linkage model |
| `force_n` | estimated force per finger at the moment of grasping; only in `grasped` |
| `force_calibrated` | whether a scale calibration was used |
| `stalled`, `reached_goal` | `grasped`, and `empty` or `idle` respectively |
| `goal_current_ma`, `current_ma`, `temperature_c`, `detail` | diagnostics |

A future ROS node maps this onto `control_msgs/action/GripperCommand`: `max_effort` to the force request, result `position` to the opening, `effort` to the force, `stalled` and `reached_goal` as above.

## Decision Logic

| Servo stopped | Current | State |
| --- | --- | --- |
| before the pads meet (opening above 1.5 mm) | at least 60 % of the goal current | `grasped` |
| pads touching (opening 1.5 mm or less) | any | `empty` |
| before the pads meet | below 60 % of the goal current | `error` (jammed) |
| closed further than 3 mm while holding | any | `lost` |
| no stop within the timeout, hardware error bit, or 65 °C | any | `error` |

Referencing drives towards open with 250 mA and accepts only a stall with the current at the limit as the end stop.

## Force Model and Accuracy

Force per finger = motor torque × 2π × screw efficiency ÷ lead × linkage ratio (0.29 to 0.31) ÷ 2 × 0.9. The XL330 reports its supply-side current; for a stalled motor the default model takes the phase current as √(I × V ÷ R). This and the screw efficiency (0.36 to 0.46 depending on friction) are assumptions. Uncalibrated values are indicative only. The ±25 % requirement is claimed only after the G4 calibration; in simulation the calibrated error is below 5 %.

The force is the value at the moment of grasping. While holding, the goal current drops to 150 mA and the self-locking screw keeps the force; changes caused by external loads after grasping are not observed.

## Commissioning Sequence

1. G0: unit tests and the simulation demo pass in the arm repository (`python -m pytest -q src/homemy_gripper/test`, `python -m homemy_gripper sim`).
2. G1: read-only `status`: servo ID, supply 4.8 to 5.2 V, temperature, no hardware error. No motion.
3. G2: `richtung` with a person present: a quarter turn at 150 mA; record the closing direction.
4. G3: `referenz` three times with an empty gripper; the gripper must stand wide open each time.
5. G4: `kalibrieren` with a kitchen scale between the pads at 200 to 1000 mA; record measured and model values.
6. G5: grasp tests: empty, three object widths, removing the object while holding (`lost`), and a blocked opening (`error`).

Record the results in a HomeMy commissioning record next to the gripper documents. A failed or ambiguous stage keeps the gripper out of robot composition.

## Validation

The unit tests cover the linkage against the design values (12.66 mm nut stroke, 25 921 pulses, 0.48 revolutions from the end stop to 85 mm), the force model and calibration, referencing with both directions, grasped, empty, lost, jammed, missing end stop, hardware error, overtemperature, force limiting, calibration accuracy, and the command line's direction and confirmation guards.

## Rollback

The gripper needs no runtime software to hold: switching the torque off keeps the grip. Remove the gripper capability from the robot composition and fall back to manual operation; no other subsystem depends on this package.
