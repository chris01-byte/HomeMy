# Stop When the Controller Is Lost

Status: accepted by the owner on 2026-12-25 ("Controller-Halt einbauen"). Tested in simulation only. Replaces the decision of 2026-11-19 not to supervise the radio link.

## Context

A held direction on the controller drives the robot. If the radio breaks silently (out of range, a flat battery, interference), the joystick driver of ROS repeats the last direction as long as Linux keeps the device, and Linux keeps it until the Bluetooth supervision timeout has passed: 20 s unless somebody has set another one. That is 2.4 m at 0.12 m/s and 4 m with R1.

A watchdog for this was built on 2026-11-19 and removed the same day: driving by hand was to stay as simple as on Amadeus, and the obstacle protection remained. Since 2026-12-23 there is no collision protection by hand any more (owner decision). So nothing stopped the robot in those 20 s but the wall.

## Decision

**Who drives by hand must be heard.** The DualShock 4 sends a report every 4 ms, also when nothing is pressed. The kernel driver writes one event for each to the motion sensors of the controller, an input device of its own. The node `controller_link` (`src/homemy_manual_drive`) listens there and says on `/homemy/controller/link` whether a report came in the last 0.15 s.

- The motion gate passes commands of the controller only while it says so (reason `controller_link_lost`).
- Mapping mode stays on. As soon as the controller has been heard again for 0.1 s without a gap, the robot does what is pressed, as the owner decided on 2026-11-16. Whoever still holds the pad drives on.
- The app shows the controller as connected only while it is heard. What the driver merely repeats no longer keeps mapping mode from ending by itself.
- Missions do not need the controller.
- If two controllers are connected, nobody can tell which one steers, and nobody drives. A second one is noticed within a second.
- If the watchdog itself fails, the gate shuts after 0.2 s, and the watchdog is started again.

Not selected: a shorter supervision timeout in Bluetooth. It depends on the adapter, needs root rights, and says nothing when the driver of the joystick hangs.

## Evidence

- `hid-playstation` of Linux 6.8 and 6.14 writes `MSC_TIMESTAMP` and `SYN_REPORT` to the motion sensors for every report, after the buttons (`dualshock4_parse_report`), and evdev passes a time stamp on always. The interval of 4 ms over Bluetooth is the driver's default.
- `joy_node` publishes the last state again every 50 ms until SDL says that the device has gone.

Whole software, a mapping drive through the second home, "forwards" held while the radio is lost:

| | without the watchdog | with it |
|---|---|---|
| Way after the loss, 0.12 m/s | 130 cm in 11 s, then it hit the shoe cabinet | 4 to 6 cm, standing after 0.6 s (three times) |
| Afterwards | | drives on when the radio is back, all rooms, map saved, no contact |

In the bench with the three real drivers: 6 to 7 cm with R1 at 0.20 m/s (four times, forwards and backwards), 12° when turning at 0.7 rad/s, 4 cm at 0.12 m/s.

## Impact

`src/homemy_manual_drive` (new node, new command `controller_link_check`), `src/homemy_motion_gate`, `src/homemy_mapping_mode`, `src/homemy_simulation`, contracts `../../contracts/hardware/manual-drive.md`, `../../contracts/ros/motion-gate.md`, and `../../contracts/api/app-bridge.md`. No message to the app changes.

## Validation

- `homemy_manual_drive` 26 tests (new: the parts without ROS, the check program, the node at a FIFO that stands in for the input device), `homemy_motion_gate` 97, `homemy_mapping_mode` 58, `homemy_simulation` 116: all passed.
- The bench with the three real drivers and a held direction while the radio is lost (`test_robot_profile_sim.py`), and the same in the end-to-end test of the mapping drive (`test_drive_sim_e2e.py`): passed.
- The mapping drive above, and the round of GitHub ("runde") maps with three such losses from now on.
- Not tested: the real controller, the real Bluetooth adapter, the robot.

## Risks and Rollback

- **Never tried with the real controller.** Name and rate of the motion sensors, and the longest pause in the owner's home, are steps M1 and M2. If the device does not exist, nobody can drive by hand, and the log says why.
- Bluetooth pauses longer than 0.15 s make the robot halt for a moment. `ros2 run homemy_manual_drive controller_link_check` measures them and proposes a limit.
- Rollback: `controller_link_topic: ""` in `motion_gate.yaml` and in `homemy_mapping_mode.yaml`. Then a held direction goes on for up to 20 s, as before.
