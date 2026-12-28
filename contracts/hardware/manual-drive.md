# Manual-Drive Contract

Status: proposed. Implemented and tested in simulation (`src/homemy_manual_drive`, `src/homemy_motion_gate`, the S2 test stand); nothing has run with the real controller on HomeMy. The owner drove Amadeus with the same controller and the same profile.
Owner: HomeMy platform.

## Scope

Driving HomeMy with the wireless controller: in mapping mode, so that a technician or the customer can map the home once (`docs/decisions/2026-11-16-manual-mapping-and-app-room-management.md`), and since 2026-12-28 also without a new map, to move the robot to another place (`docs/decisions/2026-12-28-driving-by-hand-keeps-the-map.md`). Everything below holds for both; where it says mapping mode, driving by hand without a new map is meant as well. The app switches either on and off (`contracts/api/app-bridge.md`); the motion gate decides whether a command reaches the drive (`contracts/ros/motion-gate.md`).

Out of scope: driving while neither is switched on, driving from the app, and driving the arms.

## Controller

- Sony DualShock 4, model CUH-ZCT2E, over Bluetooth, the same model as on Amadeus. It is delivered paired with the robot.
- Assignment kept from Amadeus by owner decision: direction pad up/down drives, left/right turns, R1 held selects the faster speed. There is no dead-man button (owner decision 2026-11-16).
- The direction pad is digital, so there is no creeping from stick drift. Each press asks for the full speed of its level; the drive ramps smooth it.

| Level | Linear | Turning |
| --- | --- | --- |
| normal | 0.12 m/s | 0.40 rad/s |
| faster (R1) | 0.20 m/s | 0.70 rad/s |

These are the Amadeus values and proposals for HomeMy. The motion gate additionally clamps every mapping command to 0.20 m/s and 0.70 rad/s.

## Command Path

```
DualShock 4 --Bluetooth--> joy_node --/joy--> teleop_twist_joy --/homemy/cmd_vel/teleop-->
    motion gate --/cmd_vel--> drive
```

- `joy_node`: dead zone 0.20, repeats the last state at 20 Hz (`autorepeat_rate`), so a held direction keeps driving.
- `teleop_twist_joy` publishes only to `/homemy/cmd_vel/teleop`. No HomeMy profile may send controller commands to `/cmd_vel` or to the drive directly. The Amadeus paths around the gate (`cmd_topic:=/cmd_vel`, the "befreien" profile) are not ported.
- The configuration is `src/homemy_manual_drive/config/manual_drive.yaml`.

## The Controller Must Be Heard

Owner decision of 2026-12-25 ([reasons and evidence](../../docs/decisions/2026-12-25-stop-when-the-controller-is-lost.md)). It replaces the one of 2026-11-19 not to supervise the radio link.

What stops the robot:

- **Released direction pad:** the teleop command is zero.
- **The controller is not heard any more** (out of range, a flat battery, interference, switched off): `/homemy/controller/link` says false after 0.15 s, and the motion gate sends zero (reason `controller_link_lost`). The joystick driver would repeat a held direction until Linux removes the controller, up to 20 s.
- **No controller messages** (joystick driver stopped): the last command is older than 0.25 s, and the motion gate sends zero.
- **Emergency stop, mapping mode off, app stop:** as below. **An obstacle does not stop it** (owner decision 2026-12-23, `docs/decisions/2026-12-23-no-collision-protection-by-hand.md`).

How it is heard: the DualShock 4 sends a report every 4 ms, also when nothing is pressed, and the kernel driver writes an event for each to its motion sensors, the input device "… Wireless Controller Motion Sensors". The node `controller_link` listens to that device.

| Topic | Type | Content |
| --- | --- | --- |
| `/homemy/controller/link` | `std_msgs/Bool`, every 0.05 s and at once when it changes | a report came in the last 0.15 s, and they have come without a gap for 0.1 s |

With two controllers connected, or without motion sensors, it says false, and the log says why. The interval of 4 ms is the default of the kernel driver, checked in its source and not on the controller: step M1.

## Required Behavior

- **Mapping mode off:** controller input moves nothing.
- **Direction pad released, controller not heard, or its messages missing:** the robot stands still. Mapping mode stays active (owner decision). When it is heard again, the robot does what is pressed then, without any other action.
- **App disconnected:** no effect on driving or on mapping mode.
- **Emergency stop pressed, lifecycle not ready:** the robot stands still. A lifecycle state heals; after an emergency stop the direction pad must be let go once before the robot moves again (owner decision 2026-12-24, `docs/decisions/2026-12-24-after-an-emergency-stop.md`). A missing scan does not stop it, but then nothing is mapped.
- **Obstacle:** no reaction. Whoever drives looks out. Missions, also those started in the app, keep their protection.
- **No input for 300 s:** mapping mode ends by itself (`contracts/api/app-bridge.md`). What the driver merely repeats is no input.

## Commissioning

| Step | Content | Motors |
| --- | --- | --- |
| M0 | Simulation: the S2 end-to-end test drives the mapping route through the real teleop profile and motion gate; release, controller off, and emergency stop. Done 2026-11-19 in simulation, then still with obstacle protection. | none |
| M1 | On the HomeMy computer: axis and button numbers of the direction pad and R1, `joy_node` repeat, permissions (`input` group). `ros2 run homemy_manual_drive controller_link_check 300` while walking through the home with the controller: does it find the motion sensors, how many reports per second, and the longest pause. It proposes a limit if 0.15 s is too short. | none |
| M2 | Wheels raised, a person present: press drives, release stops; faster level with R1. Hold forward and switch the controller off, then once walk out of range: note how long the wheels keep turning. Expected: about 0.4 s (0.40 to 0.47 s in the simulation). | raised wheels |
| M3 | On the floor at low speed, supervised: stopping distance on release at both speed levels, 0.12 and 0.20 m/s (R1). Whether R1 stays is decided here (owner, 2026-12-23): in the simulation the casters lift for a moment when it stops hard from 0.20 m/s. | floor, supervised |
| M4 | Record the accepted values: speeds, stopping distances, and the time from M2. | none |

Every step needs the explicit approval of a person present at the robot once motors are involved (`AGENTS.md`). A failed step keeps manual driving disabled.

## Validation So Far

Simulation only, 2026-11-19 unless another day is named:

- static tests of the profile: commands only to the gate, direction pad, no dead-man button, speeds inside the gate limits, the joystick repeat faster than the gate's command timeout;
- unit and ROS tests of the motion gate: a released direction pad and missing controller messages both give a zero command, and driving continues when input returns;
- the radio-link watchdog, 2026-12-25: its parts without ROS, the node at a FIFO that stands in for the input device (up, silent, back, removed, two controllers), the gate and mapping mode with it, and in the bench with all three real drivers a held direction while the radio is lost (`test_robot_profile_sim.py`). In the whole software, three losses of 6 s during a mapping drive: standing after 4 to 6 cm each time, then on through all rooms; without the watchdog it drove 130 cm further and hit a cabinet. With R1 6 to 7 cm;
- the S2 end-to-end test (`src/homemy_bringup/test/test_drive_sim_e2e.py`): nothing moves with mapping mode off; letting go stops the robot and pressing again drives on; a controller that is switched off stops the robot within 1 s and less than 0.15 m while mapping mode stays active; the emergency-stop signal stops and releases; the full mapping route ends without contact.

Simulation results are not robot acceptance.

## Open Points

- Report rate and longest pause of the real controller in the owner's home (M1), and the way after a real radio loss (M2).
- Re-pairing procedure for the customer, if the delivered pairing is lost.
- Speeds and drive ramps for HomeMy (M3).

## Rollback

Remove `manual_drive.launch.py` from the robot composition. Without teleop commands the motion gate stays closed in mapping mode; mapping is then impossible, but nothing can move. Without the watchdog, as before 2026-12-25: `controller_link_topic: ""` in `motion_gate.yaml` and in `homemy_mapping_mode.yaml`.
