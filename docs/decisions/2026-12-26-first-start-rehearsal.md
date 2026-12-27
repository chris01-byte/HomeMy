# The First Start Was Rehearsed, Word by Word

Status: the rehearsal was ordered by the owner (2026-12-26). The changes below are proposed. Simulation only; nothing has run on the robot.

## Context

`docs/runbooks/first-bring-up.md` leads from a fresh computer to the first mapping drive. Nobody had ever followed it. Every mistake in it would have met a person who stands beside a robot with live motors.

## How It Was Done

- **The computer:** a fresh Ubuntu 24.04.5 in a container, in German, with an ordinary user. ROS 2 Jazzy came from the official instructions, everything else from the runbook. The commands were taken out of the text and typed into a terminal as they stand there, Ctrl-C included.
- **The devices:** the simulated motors, STL-27L, HWT601 and DualShock 4 behind the real device names. `robot.launch.py`, all drivers and the app bridge ran unchanged. A pulled USB plug made the device vanish, and it came back under a new name, as with Linux.
- **The mounting was secret.** Which motor is on which side, how the LiDAR is turned and whether it is mirrored, the axis of the IMU, the true wheels. The runbook had to find it.
- **Two passes:** the first with `main` at d09cd54, the second with the changes below, a new user and another secret.

## What Was Wrong

| Step | First pass | Now |
| --- | --- | --- |
| 1, computer | `rosdep update` and `pip install` fail: on a fresh computer rosdep is not set up, and there is no pip | both commands are there; the three lines for each terminal go into `~/.bashrc` once |
| 2, USB names | nothing was said about an adapter without a serial number, or two with the same | the socket it is plugged into identifies it (`ID_PATH`) |
| 3, controller | the limit that the check proposes had no effect in the local file | `controller_link` reads the local file, and a test follows every section of it to its program |
| 4, 6, 7, reading values | in a new terminal the first question gets no answer; `ros2 topic echo` cuts every message after 128 characters, so `gyro_yaw_deg`, `wheel_yaw_deg` and `longest_gap_s` could never be seen | `ros2 run homemy_bringup robot_check` shows everything in one table |
| 5, LiDAR | mounted by 92 degrees, the check showed the robot's own struts 0.14 m away and never the box | the struts tell how it is mounted: `lidar_check sectors` names the value; the box only shows whether the scan is mirrored |
| 7.1, encoder | "turn a wheel by hand": impossible, the gear holds it, and a motor without power does not answer (source robot, 2026-08-13) | the value of the source robot is entered as an assumption and measured with the wheels raised, five turns |
| 7.2, direction | exchanged motors look right as long as it goes straight on; told to turn left, the robot turned right | one rule finds sides and directions at once, for all eight ways to wire them |

Two faults of the software came to light, and both would have cost a restart by hand every time:

- **Navigation gave up for good after 60 s without a map or without wheels.** Switched on with the emergency stop pressed for a little over a minute, the robot refused every order afterwards ("Auftrag nicht erfüllt." after 6 s), until somebody started its software anew. It is a limit of Nav2 (`initial_transform_timeout`). Now it waits as long as it takes: after 80 s with the switch pressed, everything was active 3.4 s after the release.
- **The LiDAR never came back after its USB plug had been out for a moment.** The vendor's driver goes on asking the device that is gone. Now its start file ends it after 2 s of silence, and it starts anew; 6.4 s after the plug is in, all three devices are back.

## What the Second Pass Found Out

| Secret | True | Found with the runbook |
| --- | --- | --- |
| LiDAR | mirrored, turned by -88.5 degrees | `laser_scan_dir: false`, `yaw_offset_deg: -88.6` |
| motors | right one mirrored | `invert_right: true` |
| counts of five turns | 50 000 for exactly five | 49 870 for 4.987 turns |
| IMU | axis up | +90.1 degrees for a quarter turn to the left |

The formulas of step 7.3 were tried in the first pass: radius 0.98516 of the nominal one (true 0.985), track width 1.0254 and 1.0261 (true 1.025).

Then the first map (four rooms by hand), rooms drawn as the app does, and orders. Through two doors to the living room; round a box in the middle of the room, 12 cm beside it; in front of a box that stood half a metre before a door it stopped, never nearer than 4 cm, tried again, and drove on as soon as the box was gone. With the emergency stop in the middle of an order, canceled and released, it stood until the next order.

## Decision

- **The encoder value of the source robot (1000 counts per motor revolution) may be entered before it is measured,** only with the wheels raised and only if both registers read as there (1000 and 4000). The driver refuses to run without a value, and there is no other way to measure it. The contract said that no such value may be taken over; this is the one exception.
- **The runbook asks people to read `robot_check`, not raw messages.**

## Not Rehearsed

Only the robot can show: the names of real USB adapters, pairing the controller and its axes, the latency timer of the FTDI adapter, whether the real motors forget their ramps without power, what they do when the bus is silent, the force it takes to turn the robot by hand. The Unitree L2 has its own steps and was left out.

## Rollback

Each part is a commit of its own. The limits of Nav2: remove `initial_transform_timeout` from `nav2.yaml`.
