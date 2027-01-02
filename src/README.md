# ROS 2 Source Packages

HomeMy-owned ROS 2 packages for ROS 2 Jazzy. Package names and boundaries follow accepted contracts, not a bulk import.

## Existing Packages

| Package | Purpose | Origin |
| --- | --- | --- |
| `homemy_map_manager` | versioned map store for the app | ported from Amadeus `robot_map_manager` at `05439c7` |
| `homemy_room_manager` | rooms drawn in the app, bound to one map version | ported from Amadeus `semantic_map_manager` at `05439c7` |
| `homemy_mapping_mode` | mapping mode switched from the app | new |
| `homemy_description` | robot model (URDF) with CAD dimensions | new |
| `homemy_manual_drive` | driving by hand, with the controller or the direction pad in the app: pressed drives, released stops | ported from Amadeus `robot_bringup` at `05439c7` |
| `homemy_motion_gate` | the one place that lets drive commands through, with reactive obstacle protection | rewritten after Amadeus `cmd_vel_mission_gate` at `05439c7` |
| `homemy_lidar_bringup` | STL-27L: pinned vendor driver and its configuration, scan normalisation, blind-sector mask, check tool; the real scan is locked away from consumers by default | normalisation and vendor pin ported from Amadeus `amadeus_lidar_bringup` at `05439c7`; mask and check tool new |
| `homemy_navigation` | slam_toolbox profile for the mapping run | settings from Amadeus at `05439c7` and `940a748` |
| `homemy_way_search` | the slow loops of the search for a way through tight places, compiled; without ROS | new |
| `homemy_drivebase` | driver of the two ESS23-RS drive motors over RS485; non-moving by default | ported from Amadeus `base_hardware` at `05439c7` |
| `homemy_state_estimation` | HWT601 IMU: read-only reader and yaw-rate aid for the odometry; fusing it into the odometry is opt-in | reader ported from Amadeus `robot_state_estimation` at `08a4b9a`; yaw-rate aid new |
| `homemy_boot_manager` | lifecycle manager (`boot_manager`, needs the PMU or the simulated one); without a PMU a bridge that reports a fixed lifecycle state and a fixed emergency-stop signal (`lifecycle_bridge`) | new |
| `homemy_docking` | docking at the charging station by its notch in the scan, leaving it, and the end of charging; harmless without a charge module; never run on a robot | new |
| `homemy_pmu_service` | Linux service of the PMU: CAN, service page in the browser, command line; plain Python without ROS | new |
| `homemy_pmu_bridge` | the PMU service on ROS 2: state, faults, emergency-stop loop, services | new |
| `homemy_pmu_dummy` | stands in for the PMU on a robot that has none yet: its own firmware as a program on the robot computer, with a model of the board. Switches and measures nothing (`docs/runbooks/pmu-dummy.md`) | new |
| `homemy_simulation` | test stand (simulated drive, LiDAR, odometry, IMU), simulated controller and operator, synthetic map; simulation only | test stand ported from the Amadeus test stand at `940a748`; rest new |
| `homemy_bringup` | launch profiles `app_backend`, `app_sim`, `drive_sim`; end-to-end tests | new |

The robot is started with `homemy_bringup/launch/robot.launch.py` (`docs/runbooks/first-bring-up.md`). Three packages talk to hardware: `homemy_drivebase` (as delivered it sends nothing to the motors), `homemy_lidar_bringup` (as delivered the scan reaches no consumer), and `homemy_state_estimation` (read-only; as delivered the IMU influences nothing). The only velocity publisher is the motion gate; in the `drive_sim` profile its commands reach the drive driver, which is unlocked there only against simulated motors. Contracts: `contracts/api/app-bridge.md`, `contracts/hardware/manual-drive.md`, `contracts/ros/motion-gate.md`.

```bash
colcon build --base-paths src
colcon test --base-paths src
```

Target platform: Ubuntu 24.04 with ROS 2 Jazzy ([decision](../docs/decisions/2026-12-22-ros-2-jazzy.md)).

## Intended Roles

- homemy_interfaces: stable messages, services, and actions.
- homemy_bringup: launch composition, profiles, and safe defaults.
- homemy_core: hardware-independent mission and state logic.
- homemy_capability_name: one bounded sensor, actuator, perception, or integration capability per package.

## Present Packages

- homemy_pmu_service: Linux-side PMU service and browser service page (plain Python, not a ROS 2 package; simulation path `firmware/pmu-esp32/sim`).
- homemy_boot_manager: lifecycle manager, ROS 2 (`contracts/ros/lifecycle-manager.md`); real-hardware impact: reports READY/OPERATING to the PMU and powers the computer off.
- homemy_pmu_bridge: ROS 2 (Jazzy) node between the robot software and homemy_pmu_service (`contracts/ros/pmu-linux.md`); real-hardware impact: may request motion enable through the PMU.
- homemy_pmu_dummy: starts the firmware of the PMU as a program, with service, bridge and lifecycle manager (`contracts/ros/pmu-linux.md`, "The Dummy on a Robot Without a PMU"); real-hardware impact: none of its own, but the motors have power although it may say "locked". Only the emergency-stop switch takes it away.

## Appliance Roles Planned

- homemy_boot_manager: lifecycle state machine, bounded health checks, and customer-mode readiness decision. It publishes the lifecycle state that the ESP32 shows on the LED strip. Implemented; tested with the simulated PMU only.
- homemy_power_link: heartbeat and lifecycle state to the ESP32 in the power management unit, which drives the LED strip. Done by homemy_pmu_service and homemy_pmu_bridge. Error code, message, and next action reach the app, not a display.
- homemy_bringup: local stack composition for developer and customer profiles; it must begin in a safe state.

ROS packages expose explicit startup, readiness, failure, and shutdown behavior. They must not require a desktop session, shell startup file, open terminal, or interactive input.

## Deployment Boundary

systemd unit and target templates belong in deployment/systemd. Package code remains independently testable in simulation; it must not use a desktop autologin or an interactive terminal as its production supervisor.

## Package Admission

A new package needs an owner, a contract, unit tests, a simulation or motorless path, and an explicit statement of real-hardware impact. A transferred package must first appear in the transfer manifest.

## Boundary Rule

Hardware access stays behind narrow adapters. Mission and application code consume contracts rather than device-specific topics or parameters.
