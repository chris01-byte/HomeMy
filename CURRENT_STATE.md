# Current State

## Phase

Architecture, hardware-transfer, navigation, local obstacle-protection, semantic-perception, appliance-lifecycle, and battery/power foundation. The PMU working board is Revision A5, 280 × 260 mm, under `hardware/power-management-unit/rev-a5-layout-280x260` (drawn 2026-12-27, draft, not orderable): Revision A4 with an own switch for wheels and lift. Firmware, Linux service, manufacturing data and guides describe A5; nothing has run on a board. Revisions A4, A3 and A2 stay unchanged as reference. Earlier boards and the old order package were removed on 2026-11-16. The circuit design records, calculations and datasheets remain under `hardware/power-management-unit/rev-a`. A cross-review of 2026-11-16 found 25 findings on A2 (GP-01 to GP-25) and recommends not ordering A2; see `hardware/power-management-unit/reviews/2026-11-16-rev-a2-gegenpruefung`. The owner decisions, A3 change list and cost estimate are under `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten`. Production, fabrication, assembly, energization and actuator authorization remain false. The robot side of the app runs in simulation under ROS 2 Jazzy (`src/`). Software stage S2 is done in simulation: in a test stand ported from Amadeus, HomeMy is driven with the simulated controller through the real teleop profile, motion gate, and blind-sector mask, maps a synthetic four-room apartment with slam_toolbox, switches to the saved map with AMCL, and drives to a room on command from the app. The drive driver is ported from Amadeus (`src/homemy_drivebase`) and runs in the test stand against simulated motors; as delivered it sends nothing to the motors. The LiDAR chain (pinned vendor driver, scan normalisation, mask) is in `src/homemy_lidar_bringup` and runs in the test stand, including the unchanged vendor driver against a simulated device; as delivered the real scan reaches no consumer. The HWT601 reader and a yaw-rate aid are in `src/homemy_state_estimation` and run in the test stand against a simulated sensor; as delivered the IMU influences nothing. The robot profile `robot.launch.py` composes all of it and is locked as delivered; it opens only through a local file on the robot that is filled during commissioning (`docs/runbooks/first-bring-up.md`; every command of it was rehearsed on 2026-12-26 on a fresh computer with simulated devices, `docs/decisions/2026-12-26-first-start-rehearsal.md`). Nothing has run on real hardware.

## Goal

Build HomeMy as a safe, modular ROS 2 platform for a household robot. It must support normal Ubuntu development while booting as a one-button customer appliance when customer mode is later enabled.

## Active Architecture

- One onboard computer with Ubuntu 24.04 and ROS 2 Jazzy is all that customer startup requires.
- Developer mode keeps normal Ubuntu login and HDMI desktop through `graphical.target`.
- Customer mode will use `homemy.target` without a customer Ubuntu login, GUI, terminal, or manual ROS command.
- systemd starts and supervises product services; it does not supply the customer interface.
- HomeMy has one customer-facing Power button and no customer-facing mechanical master switch.
- An ESP32-S3 independently controls startup/self-hold, shutdown coordination, watchdog behavior, battery telemetry, and the physical status LED.
- The planned electronic main path uses LM74930-Q1 with external back-to-back MOSFET banks. Fuse and battery BMS remain the final protection layers.
- An addressable 5 V LED strip shows OFF, BOOTING, SELF_TEST, READY, READY_LIMITED, OPERATING, FAULT, and SHUTTING_DOWN without depending on Linux.
- Detailed battery/performance diagnostics are stored by Linux and viewed through development/service interfaces; no permanent graphical display is installed.
- The selected battery is a 10S7P 36 V/17.5 Ah/630 Wh pack, 42 V full, 27.5 V BMS cut-off, 50 A continuous, with separate charge/discharge ports and supplied 60 A fuse. It is not approved for regeneration.
- Battery monitoring uses an INA228 and planned 0.5 mOhm four-terminal high-side shunt.
- PMU shutdown thresholds that should be adjustable are handled first by ESP32 firmware; fixed hardware protection is the slower backstop (`docs/decisions/2026-12-06-pmu-software-first-protection.md`).
- The robot charges autonomously at a contact station (no cable) that stops at 95 %; a Hall current sensor on the battery charge side tells the ESP32 when charging is active, and motion stays blocked meanwhile (`docs/decisions/2026-12-06-autonomous-charging-and-charge-detection.md`).
- Reverse battery current is blocked electronically. The provisional motor-bus chopper uses two external 8.2 ohm/100 W chassis resistors in parallel, with at least 500 J documented bank pulse capability required before release.
- The onboard compute/sensor branch delivers at least 130 W at 12 V for computer and L2 (owner, 2026-12-31; before: a budget of 65 W at the battery side). The discussed basic Ubuntu/sensor measurement was approximately 25 W before the DC/DC converter and without ROS workload.
- The processor is limited to 65 W in the BIOS; the branch has no dedicated current sensor. The INA228 continues to measure the complete robot.
- Two ESS23-RS20 drive motors use RS485 and a tested 10:1 self-locking reduction. Two ESS17-RS07 motors provide the self-locking vertical arm lifts through a planned 24 V converter.
- Each of two arms has six planned RobStride joints: RS02 for J1-J4 and RS00 for J5-J6, with additional reduction planned for J2/J3. Final joint hardware remains under test.
- The twelve RobStride joints and ESP32 power telemetry are planned on 1 Mbit/s CAN with 100 Hz joint updates. ESS motors remain on two separate isolated RS485 buses.
- The battery's external 60 A fuse is the only melting fuse. TPS26631 devices protect the PC and 5 V converter inputs; one TPS48110-Q1 motion gate protects passive arm, drive, and lift-converter outputs.
- The external 5 V converter is to provide at least 5 V/5 A continuous; no software current limit is credited as its protection.
- The external AI server remains remote and optional. Its failure maps to READY_LIMITED only after local mandatory checks pass.
- STL-27L stays the primary 2D source for the floor plane at about 0.15 m, rear included. An accepted Unitree L2 at the tower front (0.95 m, 20° down) adds 3D obstacles above that plane and measures table edges; an OAK-D-S2, the same model as on Amadeus, is the camera for perception and takes no part in driving (owner, 2026-12-23).
- At a table (also a round one), worktop, chest or shelf board from 0.55 to 0.92 m high the robot drives by the edge that the L2 measures, stands as far from it as the arm's own rule says, and tells the arm how much room is beside it, less while somebody stands there (`docs/decisions/2026-12-26-distance-by-height.md`, `docs/decisions/2026-12-27-shelves-and-cupboards.md`, `docs/decisions/2026-12-29-round-tables.md`; simulation only). In front of an open cupboard, which the map knows only closed, the robot keeps its position and comes away again (`docs/decisions/2026-12-27-position-at-an-open-cupboard.md`).
- While HomeMy carries something, the arm hangs and only the hand is bent forward: no wider than with hanging arms, and the same turning circle. The outline of motion gate, door rule, and Nav2 follows the arms, and with an arm anywhere else no mission drives (`docs/decisions/2026-12-29-carrying-pose.md`). The L2 knows that hand and does not count points in the air beside it (`docs/decisions/2026-12-29-full-hands-l2.md`; both simulation only, orders of the owner of 2026-12-29).
- Navigation is hybrid: maps, localization and `robot_navigation` stay 2D; L2 points feed the obstacle layers and the collision monitor. Evidence: `docs/decisions/2026-12-20-4d-lidar-on-tower.md`. What the saved map still shows and the LiDAR sees through no longer stands in the way of a plan (`docs/decisions/2026-12-27-what-is-gone-from-the-map.md`; simulation only).
- An HWT601-AGV-485 six-axis IMU is planned for yaw-rate-aided odometry on its own read-only RS485 port. It has no absolute heading and is never a movement authority. Its main purpose is heading on tile joints, where Amadeus measured chassis yaw that wheel encoders did not see.
- The STL-27L sits inside the base at the front and scans through an open slot in the structural acrylic ring, about 164 mm above the floor in the CAD model. Two struts and four slot webs give six predicted blind sectors, 34 degrees in total. A closed acrylic window failed the owner's test.
- HomeMy has no autonomous exploration. A technician or the customer drives it once through all rooms with the same DualShock gamepad as Amadeus, without a dead-man button by owner decision, to build one map of the home. The controller is wireless and mapping mode is switched on in the app; rooms are then managed in the app as named areas on that saved map, following the Amadeus app concept. A second switch in the app lets a person drive by hand and keep the map (`docs/decisions/2026-12-28-driving-by-hand-keeps-the-map.md`; simulation only). In both, the app has a direction pad for whoever has no controller at hand (`docs/decisions/2026-12-28-direction-pad-in-the-app.md`; simulation only; the open bridge needs a login before customer use).
- A future semantic perception and grasping path selects YOLO or Grounding DINO on demand, uses SAM2 plus local OAK depth, and treats every model output only as a candidate, never as movement authority.
- Until the PMU exists, the lifecycle manager is bridged: a node reports READY and "emergency stop not pressed" as fixed values and checks nothing (owner decision 2026-11-19, `contracts/ros/system-lifecycle.md`). An external emergency-stop switch built into the hardware secures the prototype (owner decision 2026-11-20); the software does not read it, but the drive notices afterwards that the motors had no power.
- Owner decisions of 2026-12-24 for the PMU, built and tested with the simulated PMU: when the robot software falls silent, the arms go down before motion locks (`docs/decisions/2026-12-24-silent-robot-software.md`); `estop_seq` in `/pmu/status` tells afterwards whether an emergency stop came in between (`contracts/ros/pmu-linux.md`); the clock of the robot computer jumps only before the robot software starts (template, `docs/decisions/2026-12-24-clock-only-jumps-at-start.md`).
- Owner decision 2026-12-25 for the PMU: the arms get 20 s and go down first wherever the time allows. Since 2026-12-27 with an own switch for wheels and lift on board A5 (owner: "Platine A5 zeichnen"): without the computer only these lose their power, and arms that are free keep theirs, also in motion (`contracts/hardware/pmu-arms-hold.md`). Firmware, service, bridge and contracts follow A5, tested in simulation, off as delivered; the lock of the wheels that was built for A4 is gone on both sides. A wheel that nobody can stop also costs only wheels and lift their power (`contracts/ros/motion-gate.md`, rule 8). The arm says on `/arm/frei` whether it is free (2026-12-28, simulation). Open: the holding test with RS00 and RS02, laying the arms down after a restart (`docs/decisions/2026-12-25-arms-go-down-first.md`).
- Power-on, restart, and ready state never start motion by themselves. A stop in a mission or mode is a pause that heals by itself within fixed limits (`docs/decisions/2026-12-22-self-healing.md`). Only a hardware fault latches. An emergency stop ends the order; the robot waits for a new one from a person (`docs/decisions/2026-12-24-after-an-emergency-stop.md`; built for driving, simulation only). Every program of the robot starts again after a crash, and a guard process stops the motors at once if the drive driver dies or hangs (`docs/decisions/2026-12-26-every-program-comes-back.md`; simulation only).

## Active Transfer Scope

- ESS23-RS drivebase behavior is adapted from roboter_ws through the non-moving HomeMy commissioning contract (`src/homemy_drivebase`). If one drive motor does not turn as told, for example because it is in alarm, both stop and the order ends (simulation, 2026-12-25). All HomeMy vehicle measurements remain open.
- STL-27L driver configuration, scan normalization, and a check tool are adapted (`src/homemy_lidar_bringup`); the scan stays locked away from every consumer until the LiDAR frame and mask are commissioned on HomeMy. Points in the air beside an edge are dropped before anybody gets the scan (`docs/decisions/2026-12-28-points-in-the-air.md`; how many the real sensor measures is open).
- robot_navigation may be adapted only as a hardware-independent Nav2 and simulation candidate. Its real profile awaits HomeMy footprint, LiDAR, obstacle protection, movement gate, and safety commissioning.
- The L2 protection role (`contracts/hardware/obstacle-protection.md`) is new to HomeMy, not a transfer. `src/homemy_l2`: driver, filter, Nav2 stop, edge. OAK depth stays a semantic-perception input.
- Semantic perception and grasping are architecture-only. No YOLO, Grounding DINO, SAM2, grasp model, local camera bring-up, or manipulation code is selected for transfer.
- HWT601 reading is adapted from roboter_ws development commit `08a4b9a` (not on main) under `contracts/hardware/imu-commissioning.md`; the yaw-rate aid is new and fusion is opt-in. Mount, axes, bias, noise, timing, and tuning are HomeMy measurements.
- Gamepad driving, the versioned map store, the room overlay, and the map and room parts of the Amadeus iOS app may be adapted from `05439c7`. Gamepad driving needs a HomeMy manual-drive contract first. Autonomous exploration is excluded.
- VL53 near-field hardware, `vl53_near_field`, CH341/DKMS support, and source VL53-driven collision configuration are excluded from HomeMy.
- `robot_interfaces` and `safety_monitor` are deferred until HomeMy has a separate need and contract for them.
- The external AI server, network transport, remote relay, inference backend, LLM planner, and deployment are explicitly deferred and must not be modified. Orders in words and finding objects are built once for Amadeus and HomeMY and get a shared repository, like the arm (`docs/decisions/2026-12-26-one-repository-per-robot.md`).

## Current Safe State

- The repository is public; it contains no secrets, home data, maps, camera data, or deployment configuration.
- The default execution mode is simulation or motorless validation.
- PMU CAD and engineering evidence are tracked. No systemd unit is installed (PMU templates only); no map, home data, or deployment configuration is tracked here.
- Ported or written code: the iPhone app (`ios/HomeMy/`) and twelve ROS 2 packages in `src/`. The PMU adds its firmware (`firmware/pmu-esp32`), the Linux service `src/homemy_pmu_service`, and the ROS bridge `src/homemy_pmu_bridge`; `src/homemy_boot_manager` holds the lifecycle manager and, for use without a PMU, the lifecycle bridge. Three talk to hardware, each locked as delivered: `homemy_drivebase` is non-moving (dry run, RS485 writes off, encoder path locked), `homemy_lidar_bringup` keeps the scan from every consumer until its alignment is confirmed, and `homemy_state_estimation` only reads the IMU and feeds nothing into the odometry unless fusion is switched on. The motion gate is the only velocity publisher; in the `drive_sim` profile its commands reach the drive driver, which is unlocked there only against simulated motors. The app bridge refuses every topic outside the app contract.
- HomeMY is to be tested in practice before the PMU is ordered (owner, 2026-12-29). Until then `homemy_pmu_dummy` runs the firmware of the PMU on the robot computer, with service, page and lifecycle manager as with the board; it switches and measures nothing ([runbook](docs/runbooks/pmu-dummy.md)). Tested in simulation. Open: the wiring without the PMU (emergency stop for all motors, precharge, fuses).
- Driving simulation (`tools/fahrsimulation/`): the robot profile drives unchanged through three invented homes in three dimensions, with weight, casters, motor ramps and the hanging arms, and past people who stand in its way. HomeMy drives like Amadeus: at most 0.12 m/s, 100 ms motor ramps (`docs/decisions/2026-12-23-drive-like-amadeus.md`) and measures doors with the LiDAR while driving (`docs/decisions/2026-12-23-doors-measured-by-lidar.md`). With `use_l2:=true` the Unitree L2 protects missions and fills both costmaps (`docs/decisions/2026-12-23-l2-in-navigation.md`); as delivered it is off. With the L2 it goes round the handles of open doors, also when the computer answers seconds late, and it backs up 30 cm at most on its own track when it is stuck in a door or its wheels spin (`docs/decisions/2026-12-23-door-handles-and-backing-up.md`). Casters with 16 mm of trail are needed for that (`docs/decisions/2026-12-23-casters-need-more-trail.md`). Low things in a hall, such as a shoe rack, it passes on the middle line where 74 cm are free (`docs/decisions/2026-12-25-past-low-things.md`). With somebody in the way a mission waits up to 120 s and then goes on by itself. Pushed nearer than 3 cm to a door post, the robot mostly does not get away without help.
- The arm and its gripper live in their own repository and are bound in at one commit (`integration/arm`, 2026-12-26). They run only in simulation and motorless tests; real use of the gripper follows the G0-G5 stages in `contracts/hardware/gripper-force-feedback.md`.
- The proposed transfer baseline is roboter_ws main commit `05439c7a13d7a92e69b9eb4663e3a2a1b44626a1`.
- Customer mode is not enabled as the default boot target.
- Battery/power values are architecture and initial commissioning thresholds only; no hardware protection validation has been performed.

## Next Safe Step

Software stages S1 (robot side of the app) and S2 (driving in simulation: mapping with the controller, localization on the saved map, drive to a room from the app) are done in simulation. The robot finds itself on the saved map after it was moved, by a search over the whole map ported from Amadeus. Open in S2: repeatability over several starts and rooms on a real map. By owner decision the drivers follow: the drive driver, the LiDAR chain, and the IMU reader are ported and tested against simulated devices (2026-11-20). The prototype is secured by an external hardware emergency-stop switch (owner decision 2026-11-20). Stages S3 (arm in simulation) and S4 (fetch mission in simulation) also need no hardware; the PMU steps below need the hardware.

1. Owner decisions on the cross-review findings are complete (2026-12-07; GP-25 deferred). A3 change list decided (E13): `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md`. Applied except A3-36.
2. AI review of A3 done 2026-12-23 (PMU `reviews/2026-12-21-externe-pruefung-ki`); its board fixes are drawn in A4. Since 2026-12-27 A5 with an own switch for wheels and lift; board, firmware, Linux service, manufacturing data and guides done as drafts (PC tests only). Open: expert review, bench tests.
3. Obtain an independent human schematic/layout/BOM review, the fabricator's confirmation for 70 µm copper, spacing and press-fit, and an explicit prototype-order decision. Do not infer energization or production approval from CAD completion.
4. Bring up the approved prototype with a current-limited source and no actuators; close every energization gate before connecting the battery.
5. Use the prototype to measure MOSFET paths, shunts, inrush, external converters, chopper energy, thermal behavior, arm currents and fuse/BMS coordination for a later production revision.
6. Define and simulate the ESP32 lifecycle state machine, button timing, heartbeat, hardware latches, event log and LED behavior before connecting actuators. Firmware core in `firmware/pmu-esp32`, service page with simulated PMU in `src/homemy_pmu_service` (ESP-IDF build OK; not yet run on the board).
7. Done in simulation 2026-11-20: the drive driver is ported and tested against simulated motors. Next on hardware: steps H1 and H2 of `contracts/hardware/drivebase-commissioning.md` (read-only identification and encoder check), with a person present.
8. Done in simulation 2026-11-20: LiDAR scan normalization with variable-beam inputs, also from the unchanged vendor driver. Next on hardware: steps L0 to L4 of `contracts/hardware/lidar-commissioning.md`, without motors.
9. L2 path is ready on the synthetic L2 (`src/homemy_l2`), also when half of the rays beside every edge end in the air. Ordered; until it is measured the software stays as it is (`docs/decisions/2026-12-31-l2-frozen-until-the-sensor.md`). Then D1 to D5 and the first drives to a table (`hardware/l2-mount/`), each step a guided command.
10. Assess the smallest hardware-independent `robot_navigation` slice with synthetic maps and a non-moving drivebase profile.
11. Measure the completed HomeMy chassis, drivebase, mounts, footprint, arm masses, joint speeds, power loads, and safety topology before accepting any real-motion configuration.
12. Commission obstacle protection and safe-stop behavior with synthetic geometry and fault injection before L2 or STL-27L data can affect movement.
13. Use synthetic RGB-D fixtures to evaluate semantic perception and grasping before selecting model implementations or enabling manipulation.

## Context Entry Points

1. `AGENTS.md` for safety and work rules.
2. `context/index.json` for task-specific files.
3. `hardware/power-management-unit/README.md` for the current PMU board, directory layout and review status.
4. `hardware/power-management-unit/ASTRA_PCB_HANDOFF.md` for the current PMU topology and two-stage release model.
5. `hardware/power-management-unit/interfaces-and-layout.md` for connectors, layout, component ownership, Astra outputs, and Revision-A/Revision-B gates.
6. `hardware/power-management-unit/requirements.yaml` for explicit locked, provisional, Revision-A design/assumption/energization, and Revision-B validation requirements.
7. `hardware/power-management-unit/verification-plan.md` for staged prototype bring-up and production evidence.
8. `docs/decisions/2026-09-10-battery-monitor-and-power-architecture.md` for the accepted battery, power, button, LED, and communication design memory.
9. `contracts/hardware/customer-power-on.md` for physical one-button startup and shutdown.
10. `contracts/ros/system-lifecycle.md` for appliance behavior.
11. `contracts/hardware/drivebase-commissioning.md` for ESS23-RS adaptation.
12. `contracts/hardware/lidar-commissioning.md` for STL-27L adaptation.
13. `contracts/hardware/obstacle-protection.md` for STL-27L/L2 protection roles, the coverage boundary and D0-D5 evidence.
14. `contracts/hardware/navigation-commissioning.md` for `robot_navigation` assessment.
15. `integration/roboter_ws/TRANSFER_MANIFEST.md` for incoming transfers.
16. `docs/decisions/2026-08-31-semantic-perception-and-grasping.md` for the proposed semantic perception and grasping pipeline.
17. `docs/transfers/roboter_ws/2026-11-16-hwt601-imu-state-estimation.md` for the HWT601 IMU candidate.
18. `docs/decisions/2026-11-16-lidar-slot-and-support-webs.md` for the LiDAR slot, web positions, and the sectors to mask.
19. `docs/decisions/2026-11-16-manual-mapping-and-app-room-management.md` for manual mapping and app room management.
20. `contracts/api/app-bridge.md`, `ios/HomeMy/README.md`, and `src/homemy_bringup/README.md` for the app, its interface, and the robot side in simulation.
21. `docs/architecture/softwarekonzept.md` for the draft software concept (German): drive to rooms, fetch and bring objects on command from the app.
22. `docs/decisions/2026-11-17-self-healing-and-latching.md` for what latches the robot and what heals by itself.
23. `docs/decisions/2026-11-17-oak-d-s2-camera.md` for the camera on top of the robot.
24. `contracts/hardware/manual-drive.md` and `contracts/ros/motion-gate.md` for driving with the controller and the one place that lets drive commands through.
25. `src/homemy_simulation/README.md` and `src/homemy_bringup/README.md` for the test stand and the `drive_sim` profile.
26. `src/homemy_description/README.md` for the robot model and its frames; `src/homemy_drivebase/README.md` for the drive driver, its three locks, and the steps to the first real drive; `src/homemy_lidar_bringup/README.md` and `src/homemy_state_estimation/README.md` for the LiDAR chain and the IMU; `docs/runbooks/first-bring-up.md` for the first start on the robot.
27. `src/homemy_mission/README.md` and `src/homemy_navigation/README.md` for driving to a room, localization on the saved map, and Nav2.
28. `docs/knowledge/README.md` for facts on body, sensors, L2, arm and table approach.

## Open Decisions

- PMU cross-review findings GP-01 to GP-25: all component values are decided (2026-12-06); GP-19 kept as is (no branch fuses, risk accepted, firmware idle-current check); GP-20 decided for the prototype (arm parking, firmware switch check, hardened single-channel J22); GP-07 via isolated 5 V converter and coded plug, GP-10 marking only (fitted once by trained staff); GP-13 up to six extra holes with copper keep-out; GP-08 no coating, 42 V outer spacing widened to 0.4 mm. GP-25: the repository stays public (2026-12-24) and becomes open source when finished; a licence for all parts is open. Log: `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten`.
- Both isolated converters are bought (owner, 2026-12-31): Victron Orion-Tr 48/12 for computer and L2, 48/24-5A for the lift. No melting fuse in the cable to the L2 (customers must not have to change fuses). Open: read the type labels (both must begin with 48/, the 12 V one must be size 20 or 30 A), a self-resetting protection for the L2 cable directly at the converter (until then the L2 stays unconnected) (`hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`, last addendum).
- PMU inputs still missing: battery source impedance. Regen max 8.6 A (2026-12-07).
- Revision-A circuit choices are implemented in the A2 board. Physical component behavior, thermal/current assumptions and external integration remain to be validated.
- Conservative Revision-A prototype assumptions to document: generous board outline and mounting, connector directions, external converter pinouts, busbar/heat-spreader provisions, and initial test limits.
- Revision-B measurements: main inrush/no-precharge proof, regenerative energy, 24 V lift-bus behavior, converter capability, per-arm current, connector/cable temperature, full-load thermal behavior, and fuse/BMS/electronic-trip selectivity.
- Final production mechanics: enclosure, component-height envelope, airflow, service access, busbar geometry, battery enclosure/venting, and chassis heat-spreader interface.
- Exact Power-button timing, heartbeat, non-volatile logging, and temperature thresholds start as configurable Revision-A choices and become production limits only after validation.
- Exact emergency-stop, movement-gate, command (PMU: both sources), and safe-stop topology; adopt `docs/decisions/2026-12-22-power-button-releases.md`.
- Final onboard computer hardware and measured ROS power budget.
- Exact HomeMy chassis, wheel, drive-train, LiDAR-frame, OAK-frame, sensor-mount, protection-volume, arm-mass, joint-speed, and footprint measurements.
- Final RobStride joint selection/reduction, USB-CAN adapter, joint CAN identifiers, PMU CAN contract review (draft in contracts/), and RS485 addressing/update rates.
- HWT601 mount location, supply, third serial adapter, axis mapping, and behavior on IMU loss.
- Manual driving (`contracts/hardware/manual-drive.md`, proposed): pressed drives, released stops, and a controller that is not heard any more stops within a few centimetres (owner decision 2026-12-25). Without collision protection (owner decision 2026-12-23; missions keep theirs). Open: axis numbers, report rate and longest pause of the real controller, mapping speeds, stopping distances, and re-pairing for the customer (steps M1 to M4).
- Global position search: the uniqueness margin (5 % instead of Amadeus' 15 %) and the other thresholds are simulation values, to be confirmed on a real map; rooms that look the same from everywhere stay ambiguous.
- Motion gate (`contracts/ros/motion-gate.md`, proposed): margins, horizon, and clear time of the reactive protection; an obstacle memory for the blind sectors; the arm side; the link to the PMU motion gate.
- Whether HomeMy needs a tilt-based scan gate on tile joints; to be measured on the built chassis.
- App bridge access control and customer network setup before customer use. The laboratory prototype runs without access control by owner decision (2026-11-19). It is built later, but must not be forgotten (owner, 2026-12-29): since the direction pad, whoever is in the same network can also drive the robot by hand. Proposed: a phone is paired once, and only paired phones give commands.
- Moving rooms to a new map version after remapping. The app cannot save a second map once rooms exist; the owner accepted this for the prototype (2026-11-19).
- Measured LiDAR mask sectors and margins for the slotted base ring (L4); the recorded values are CAD predictions.
- OAK-D-S2 tilt check: the tilt is set by hand (owner decision 2026-11-19), so the camera transform is a calibrated constant. The threshold of the proposed start-up floor-plane check is open.
- Gripper details: a two-jaw parallel gripper is decided; drive, sensors, and interface are open.
- Bounds of each healing step and the clear time before motion continues after a protection stop.
- Exact local model implementations, accelerator, ROS interfaces, and validation thresholds for semantic perception and grasping.
- External AI health endpoint, authentication storage, and capability protocol.
- Whether HomeMy includes `robot_interfaces`, `safety_monitor`, mission-gate and behavior-tree patterns, semantic maps, or app functions from roboter_ws.
- Disk encryption, TPM recovery path, update strategy, and service access model.
