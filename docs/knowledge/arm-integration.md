# Arm integration

HomeMy and Amadeus carry the same six-joint arm. It has its own repository, [`chris01-byte/roboterarm-robstride`](https://github.com/chris01-byte/roboterarm-robstride), which each robot pins at a fixed version. Its `CURRENT_STATE.md` and `docs/masterplan.md` are the authority on the arm. This file lists what matters on the HomeMy side.

Source: the arm repository at `main` `58f0805` (its `CURRENT_STATE.md`, `docs/masterplan.md` and arm CAD). Current and force values are datasheet values or estimates (Assumed). The results under "What is simulated" are Simulation.

## Top rule: the arm never falls because of a dropout

Owner's decision of 2026-12-24: the arm holds its pose or goes down slowly; it may fall only in a real emergency, when the power is gone. The arm repository does its part, in its `main` since 2026-12-25 (Simulation, and one real RS02 on a table). HomeMy's power board would still drop both arms when the computer is silent for 0.5 s; that changes only after two bench tests (owner decision of 2026-12-25, PMU work). State and the rules until then: [`docs/decisions/2026-12-24-arm-never-falls.md`](../decisions/2026-12-24-arm-never-falls.md).

## Hardware

| Part | Fact |
| --- | --- |
| Joints | J1 to J4 RobStride RS02, J5 and J6 RS00, J2 with 5:1 gearbox |
| Bus | CAN at 1 Mbit/s, driver `robstride_ros2` 0.3.0 with ros2_control |
| Gripper | 85 mm parallel gripper with DYNAMIXEL XL330-M077-T on TTL (Waveshare Bus Servo Adapter (A), one per arm, owner's decision of 2026-12-22; it passes its supply on to the servo, so 5 V only), self-locking spindle, current limit 1.0 A in the servo, at most 28 N per finger requested |
| Wrist camera | Orbbec Gemini 305; it faces the robot in rest so the robot can pass corners |
| Mounting | shoulders 0.26 m beside the centre, J1 base 1.057 m with the lift at the top |

## What is simulated, not yet run on hardware

| Capability | Result |
| --- | --- |
| Driver and states | release only by a person, through the watchdog node `arm_waechter` (service `arm/freigeben`). It blocks the driver's automatic re-enable: a short bus or power interruption, or a set point beyond the limit, ends in a stop, and only a person releases again (A4). Before each release it writes and checks every motor's torque limit (J1 3, J2 4 (20 at the joint), J3 and J4 6, J5 and J6 3 Nm at the motor; the factory value is the peak torque), and after a release the set points carry no torque until the trajectory controller runs. Without the node no frame reaches the bus |
| Path planning (MoveIt) | every path planned, checked by an independent collision check, then driven exactly |
| Calibration at a wall board | ChArUco board 0.60 m in front of the shoulder, board centre 1.00 m high, 24 poses; fingertip within 1.4 mm after calibration and one correction step |
| Re-measuring with the Gemini | position within 1 mm at 8 of 8 places |
| Gripper driver | `homemy_gripper`, bound into the arm's node `greifer`: reference run, opening within 1 mm, grasped, empty, lost and jammed, force estimate, bus watchdog, torque off at 65 °C. A pulled cable or power cut drops nothing, and it keeps its reference (2026-12-25). |
| Grasp from any measured surface | asks for edge, turn and height (arm `contracts/flaeche.md`, `flaeche/kante` is `l2/table_edge`), without them it stays. 99 of 100 simulated arrivals planned, 0.55 to 0.94 m high. Shoulder to edge: 0.28 m up to 0.75 m, 0.31 at 0.80, 0.40 at 0.85, 0.43 from 0.91 |
| Obstacles on the surface (2026-12-26) | nobody tells the arm what else stands there. Behind the edge everything is blocked until the wrist camera has seen free space, usually after two looks. On 50 crowded surfaces, planned five times, it came no nearer than 11 mm to anything and made 34 to 35 of the 38 possible grasps. Otherwise it stays and reports `zugestellt`. Not covered: glass |
| Out of a cupboard or shelf (2026-12-27) | as at a table and from the same distance, so HomeMy need not know which it is. The board 0.55 to 1.05 m high, the compartment at least 33 cm wide and 26 cm high inside, the object at most 20 cm behind the edge. In 40 simulated compartments it made all 38 possible grasps, no path nearer than 7 mm to walls, boards or things; three driven with contact physics without a bump. The surface HomeMy measures has to be the board the object stands on. Not covered: closed doors beside the compartment, see the next row |
| Beside an open door, a wall or a fridge (2026-12-27) | while it still hangs, the arm asks how much room is beside the robot (`flaeche/platz` is `l2/table_space`), back to 0.5 m behind the shoulder, and plans with a wall there. **Without this message it grasps nowhere.** The L2 sends it on the branch `claude/l2-integration`, not yet in `main`. In 44 simulated cases no path touched anything. Where the robot had seen far enough back, it made 22 of 23 possible grasps, beside open doors all 15; three of the narrowest driven with contact physics without a bump. It mostly needs 30 cm beside the shoulder, below 25 cm it stays. Not covered: closed doors beside the compartment and handles below the board. They stand up to 9 cm in front of the edge, nobody tells the arm, and it would hit them in 13 (door 3 cm in front) to 27 (with its handle) of 32 grasps. So on the real robot no grasps between closed doors yet (arm milestone D2d) |
| Leaving the surface (2026-12-26) | the arm often holds the object still, 4 to 8 cm above the surface, instead of going to "carry at the table". It has checked only the straight way back of the robot, at most 5 mm aside. When the robot stands again, the arm measures the edge anew and plans its way to "carry" with what it has seen; checked 0.68 and 0.60 m from the edge |
| Weighing while lifting (2026-12-25) | the arm lifts every object 3 cm first and weighs it from its joint torques, within 0.03 kg in simulation. Allowed are 0.85 kg; from 0.95 kg measured it puts the object down again |
| Contact physics (MuJoCo) | optional since 2026-12-22 (`physik:=mujoco`): 90 of 90 grasps with real contact; 20 N per finger hold can, cup and box with at least 2.7 times the force needed. If the power fails at the table, hand or object hits it after 0.12 to 0.16 s |
| Simulation clock | lockstep: the arm's motor fake drives the clock and waits in each 10 ms cycle for the set points; all nodes follow it except the watchdog, the gripper driver and its fake |

On hardware so far: one RS02 and one RS00 on a bench.

## Body model used by the arm planning

HomeMy's body model for the arm planning is [`hardware/arm-body-model/homemy.yaml`](../../hardware/arm-body-model/homemy.yaml), in format 1 of the arm repository (its `contracts/koerpermodell.md`). It holds the base, the narrowed bell in 1 cm bands, the tower, the top deck, the OAK, the L2 on its 20° wedge and both arms hanging in rest. The arm planning reads it through the parameter `koerpermodell` of its node `pruefszene` or the variable `ROBOTERARM_KOERPER` (arm milestone A9, in the arm's `main` since `888c735`). Sources and checks: [`hardware/arm-body-model/README.md`](../../hardware/arm-body-model/README.md).

Checked on 2026-12-21 with the arm's `koerper_pruefen` (Simulation), lift at the top: no contact in 5 fixed poses and 24 calibration poses for either arm, and in 258 work poses at the table for the right arm (the body is symmetric), neither on the exact surface nor in the shapes MoveIt plans with the gripper open. Closest is the hand in rest, 10 mm from the bell.

Rules for HomeMy:

- **Lift:** in rest at most 0.05 m down, in "camera front" at most 0.15 m; "carry", "ready" and "carry at the table" are free over the whole travel. The lift control and the movement gate must enforce this; both are still open.
- **Hand near the bell:** while the arm hangs, J5 never turns, because MoveIt's shapes of the open fingers touch the bell. From rest, J4 lifts to 50° first, then J5 turns to "camera front" (in the arm's `main` since `62e6405`).
- **Power loss in "camera front":** the hand falls back with the fingers across, 5 mm from the bell when fully open and 18 mm when half open (Simulation). Open: a rule that the gripper opens at most halfway away from the table.
- **Motion bus:** the PMU switches both arms, drive and lift together (`TOP-003`, `MOT-005`; confirmed by the owner on 2026-12-23); no arm and no motor can be switched alone. Lift and drive hold without power, their gears are self-locking. Both arms fall into the hanging pose and both need a new release, so before switching off on purpose, the other arm puts down what it holds. Never switch it off for a reason other than an emergency before the arms are down (top rule above). The motors count from where they stand when the bus comes back: switch it on only while both arms hang freely. Otherwise J2 can read 72° off, and the release is refused until the bus has been switched off and on once more.
- **Setting the CAN ids:** only one motor may be plugged into the bus at a time. They all ship with the same id, and the PMU cannot power them one by one. The arm repository's `tools/einrichten` sets id, counting range and zero and releases no motor (branch `claude/motor-einrichten`, tried on the motor fake only).
- **CAN ids, proposed on 2026-12-23, not confirmed by the owner:** right arm 1 to 6, left arm 11 to 16. HomeMy plans all twelve motors on one CAN bus ([decision of 2026-09-10](../decisions/2026-09-10-battery-monitor-and-power-architecture.md)), while the arm repository had numbered every arm 1 to 6. Different ids also fit two separate buses: with the cables swapped, no motor answers instead of the wrong arm moving. `motoren.yaml` describes only the right arm so far; the left one needs its own file.

## Open points that touch HomeMy

- Power: current per arm and the lift bus are open in the PMU work. The torque limits in the motors (above) also cap their current.
- Release after a power loss: without power the arm motors forget their turns, and J2 (5:1) can then read 72° off, inside its allowed range. `arm/freigeben` therefore refuses unless the reported angles are plausible, and after a power loss the arm must hang freely (Simulation, 2026-12-23; arm repository, `docs/treiber.md`). The `message` of a refusal names joint, reason and remedy; HomeMy shows it to the person. An arm lying on a table has to be taken off first, see the rule for the motion bus.
- Release and computing time: HomeMy releases the arm through `arm/freigeben`, not through the controller_manager, and gives `ros2_control_node` and `arm_waechter` real-time priority (SCHED_FIFO 50). In the simulation the set points reach the watchdog at most 45 ms old. Without set points the arm stands still and goes on by itself when they return.
- Why an object was not moved: the arm reports how each grasp ended on `arm/griff`, with a sentence for the person (`contracts/griff.md` in the arm repository). HomeMy's launch of the arm maps it to `/homemy/arm/grasp_json`, and the app shows it (owner's request of 2026-12-25). With `nicht_erreichbar` and `zugestellt` it also names in `ort` where the object really stands, in `base_footprint`, so that the robot can drive up anew.
- Gripper adapters: HomeMy has two; each arm's `greifer.yaml` needs the fixed name under `/dev/serial/by-id`; else the wrong one could answer after replugging.
- ROS network: the arm's programs listen only on the robot computer itself (127.0.0.1, a Fast DDS profile in the arm repository, `docs/netzwerk.md`). Before that, any computer on the home network with ROS 2 in the same domain could release and drive the arm without a person at the robot (Simulation, 2026-12-23). `arm/freigeben` now refuses while a program of the arm can be reached from the network, and names it. RViz has to run on the robot computer.
- ROS network after a crash: every program announces itself once a second, so a restarted one hears the others again after 1.2 s at most instead of 3.1 s (Simulation, 2026-12-26; wish of the PMU session).
- ROS network, HomeMy's part: HomeMy's programs can talk to the arm without any setting, but are then reachable from the home network themselves and share memory with each other, which a crash can block. So every ROS program on the robot computer gets the arm's environment, `eval "$(python3 -m roboterarm_robstride.netz)"`; it replaces the earlier `FASTDDS_BUILTIN_TRANSPORTS` rule and overrides `LOCALHOST`, which would undo it. Open: the L2 programs still listen on every network card, including the service that releases driving. A program that takes commands from the network and can reach a release (app, AI server) must itself make sure that a person is present.
- Camera time stamps: the driver of the Gemini must stamp each image with the time it was taken, in the robot computer's clock. The arm uses only images taken after it has stopped; with device time it would refuse to measure.
- Emergency stop: the stop that cuts motor power is part of the open emergency-stop and movement-gate topology (`CURRENT_STATE.md`, open decisions). For the arm it acts like a power loss, which the simulation covers: motors off, the arm falls into its hanging pose, and only a person releases again. The arm has no brake and no damping. Therefore only a real emergency may cut the power at once (top rule above).
- Gripper driver: `homemy_gripper` in the arm repository (owner, 2026-12-20). HomeMy pins that repository in [`integration/arm`](../../integration/arm/README.md) since 2026-12-26 and has no copy any more. Open on hardware: whether the XL330 reports the current at the supply and without sign (G1, G2), and the force (G4).
- The arm repository's masterplan, sections C and D: section D needs HomeMy's navigation, the OAK and the lift.
