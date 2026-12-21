# Arm integration

HomeMy and Amadeus carry the same six-joint arm. It has its own repository, [`chris01-byte/roboterarm-robstride`](https://github.com/chris01-byte/roboterarm-robstride), which each robot pins at a fixed version. Its `CURRENT_STATE.md` and `docs/masterplan.md` are the authority on the arm. This file lists what matters on the HomeMy side.

Source: the arm repository at `main` `2446c72` (its `CURRENT_STATE.md`, `docs/masterplan.md` and arm CAD). Current and force values are datasheet values or estimates (Assumed). The results under "What is simulated" are Simulation.

## Hardware

| Part | Fact |
| --- | --- |
| Joints | J1 to J4 RobStride RS02, J5 and J6 RS00, J2 with 5:1 gearbox |
| Bus | CAN at 1 Mbit/s, driver `robstride_ros2` 0.3.0 with ros2_control |
| Gripper | 85 mm parallel gripper with DYNAMIXEL XL330-M077-T on TTL (U2D2 or OpenRB-150), self-locking spindle, current limit 1.0 A in the servo, at most 28 N per finger requested |
| Wrist camera | Orbbec Gemini 305; it faces the robot in rest so the robot can pass corners |
| Mounting | shoulders 0.26 m beside the centre, J1 base 1.057 m with the lift at the top |

## What is simulated, not yet run on hardware

| Capability | Result |
| --- | --- |
| Driver and states | release only by a person, through the watchdog node `arm_waechter` (service `arm/freigeben`). It blocks the driver's automatic re-enable: a short bus or power interruption, or a set point beyond the limit, ends in a stop, and only a person releases again (A4). Before each release it writes and checks every motor's torque limit (J1 3, J2 4 (20 at the joint), J3 and J4 6, J5 and J6 3 Nm at the motor; the factory value is the peak torque), and after a release the set points carry no torque until the trajectory controller runs. Without the node no frame reaches the bus |
| Path planning (MoveIt) | every path planned, checked by an independent collision check, then driven exactly |
| Calibration at a wall board | ChArUco board 0.60 m in front of the shoulder, board centre 1.00 m high, 24 poses; fingertip within 1.4 mm after calibration and one correction step |
| Re-measuring with the Gemini | position within 1 mm at 8 of 8 places |
| Gripper driver | `homemy_gripper`, bound into the arm's node `greifer`: reference run, opening within 1 mm, grasped, empty, lost and jammed, force estimate, bus watchdog, torque off at 65 °C. The fake gives 13 % more force than the estimate until the G4 calibration |
| First grasp (C5) | 10 of 10 grasps at one place with `homemy_gripper`, carried in "carry at the table"; empty grasp and loss detected |

No motor, servo or camera has been read on hardware yet.

## Body model used by the arm planning

The arm repository plans against a test scene modelled on HomeMy: base, the narrowed bell in six steps, the tower, the table and the floor. Since 2026-12-20 it also contains the L2 housing as an attachment (`anbauten` in `src/roboterarm_planning/config/pruefszene.yaml`, since arm commit `d214efd`). No checked pose comes closer than 3 cm to it. The real HomeMy body model belongs in this repository and will replace that scene.

## Open points that touch HomeMy

- Power: current per arm and the lift bus are open in the PMU work. The torque limits in the motors (above) also cap their current.
- Release and computing time: HomeMy releases the arm through `arm/freigeben`, not through the controller_manager, and gives `ros2_control_node` and `arm_waechter` real-time priority (SCHED_FIFO 50). In the simulation the set points reach the watchdog at most 45 ms old; the motors stop after 200 ms without set points.
- Emergency stop: the stop that cuts motor power is part of the open emergency-stop and movement-gate topology (`CURRENT_STATE.md`, open decisions). For the arm it acts like a power loss, which the simulation covers: motors off, the arm falls into its hanging pose, and only a person releases again. Decided on 2026-12-21: the arm has no brake and no damping, so falling into the hanging pose is intended; in the simulation it fell at up to 10 rad/s after a stop in the middle of a move.
- Gripper driver: decided on 2026-12-20, `homemy_gripper` drives the gripper. Its maintained copy now lives in the arm repository (`src/homemy_gripper`, see its `HERKUNFT.md`). This repository's copy goes once HomeMy pins the arm repository; the owner decides when. Open on hardware: whether the XL330 reports the current at the supply and without sign (G1, G2), and the force (G4).
- The arm repository's masterplan, sections C and D: section D needs HomeMy's navigation, the OAK and the lift.
