# Arm integration

HomeMy and Amadeus carry the same six-joint arm. It has its own repository, [`chris01-byte/roboterarm-robstride`](https://github.com/chris01-byte/roboterarm-robstride), which each robot pins at a fixed version. Its `CURRENT_STATE.md` and `docs/masterplan.md` are the authority on the arm. This file lists what matters on the HomeMy side.

Source: the arm repository at `main` `d214efd` (its `CURRENT_STATE.md`, `docs/masterplan.md` and arm CAD). Current and force values are datasheet values or estimates (Assumed). The results under "What is simulated" are Simulation.

## Hardware

| Part | Fact |
| --- | --- |
| Joints | J1 to J4 RobStride RS02, J5 and J6 RS00, J2 with 5:1 gearbox |
| Bus | CAN at 1 Mbit/s, driver `robstride_ros2` 0.3.0 with ros2_control |
| Gripper | 85 mm parallel gripper with DYNAMIXEL XL330-M077-T on TTL (U2D2 or OpenRB-150), self-locking spindle, current limit 1.0 A gives 27 to 30 N per finger |
| Wrist camera | Orbbec Gemini 305; it faces the robot in rest so the robot can pass corners |
| Mounting | shoulders 0.26 m beside the centre, J1 base 1.057 m with the lift at the top |

## What is simulated, not yet run on hardware

| Capability | Result |
| --- | --- |
| Driver and states | release only by a person. Open (A4): under heavy CPU load the driver re-enabled the motors by itself after a watchdog trip |
| Path planning (MoveIt) | every path planned, checked by an independent collision check, then driven exactly |
| Calibration at a wall board | ChArUco board 0.60 m in front of the shoulder, board centre 1.00 m high, 24 poses; fingertip within 1.4 mm after calibration and one correction step |
| Re-measuring with the Gemini | position within 1 mm at 8 of 8 places |
| Gripper driver | reference run, opening within 1 mm, force limit, "nothing grasped" and "lost" detection, bus watchdog |
| First grasp (C5) | 10 of 10 grasps at one place |

No motor, servo or camera has been read on hardware yet.

## Body model used by the arm planning

The arm repository plans against a test scene modelled on HomeMy: base, the narrowed bell in six steps, the tower, the table and the floor. Since 2026-12-20 it also contains the L2 housing as an attachment (`anbauten` in `src/roboterarm_planning/config/pruefszene.yaml`, arm `main` at `d214efd`). No checked pose comes closer than 3 cm to it. The real HomeMy body model belongs in this repository and will replace that scene.

## Open points that touch HomeMy

- Power: current per arm and the lift bus are open in the PMU work.
- Carrying at the table: see [table-approach.md](table-approach.md).
- Gripper driver: HomeMy has `src/homemy_gripper` (`contracts/hardware/gripper-force-feedback.md`), the arm repository has `roboterarm_greifer`. Both drive the same XL330 gripper, with different settings (hold current 0.15 A here, 0.3 A there). Which one drives the gripper is open.
- The arm repository's masterplan, sections C and D: section D needs HomeMy's navigation, the OAK and the lift.
