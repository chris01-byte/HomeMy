# Motion Gate Contract

Status: proposed. Implemented in `src/homemy_motion_gate` and tested in simulation; never run on the robot. The second, electrical motion gate in the PMU does not exist yet.
Owner: HomeMy platform and safety integration.

## Purpose

The motion gate is the one place in the HomeMy software that lets drive commands reach the drive (software concept, section 5.4). It decides afresh at every cycle whether the robot may move now. It never decides where to go.

It is a software function. It does not replace the emergency stop, the PMU motion gate, or any other hardware protection.

## Interfaces

Inputs:

| Topic | Type | Meaning | Freshness |
| --- | --- | --- | --- |
| `/homemy/mapping_mode/active` | `std_msgs/Bool`, latched | somebody may drive by hand, with or without a new map | 1.5 s |
| `/homemy/mission/drive_active` | `std_msgs/Bool`, latched | a drive mission is active | 1.5 s |
| `/homemy/lifecycle/state` | `std_msgs/String`, latched | lifecycle state | 3.0 s |
| `/homemy/safety/estop` | `std_msgs/Bool` | emergency stop pressed | 1.0 s |
| `/homemy/drivebase/state_json` | `std_msgs/String` | `ready`: the drive can move now; `motors_on_since`: when the drive found motors that had no power before, null if it noticed nothing since its start; `motor_fault_since`: when a motor last did not turn as told, null if never; `turning`: the motors that were started and have not confirmed a stop since (`left`, `right`, `both`, null); `cannot_stop`: those of them that do not answer the stop; `stop_note` and `pid`: the file in memory in which the guard of this drive program writes, once that is gone, which motors turned and did not confirm the stop, and the program it belongs to | `ready` 1.0 s; the others none, see rules 6 and 8 |
| `/pmu/status` | `diagnostic_msgs/DiagnosticStatus` | only on a robot with a PMU (`pmu_status_topic`): `motion_state` and `estop_seq`, see rule 8 | 1.0 s |
| `/homemy/localization/ready` | `std_msgs/Bool` | position on the map is trusted | 1.0 s |
| `/table_approach/steers` | `std_msgs/Bool` | the table approach steers by the edge of a table and by the wheels, and needs no position on the map ([`table-approach.md`](table-approach.md)) | 0.3 s |
| `/homemy/cmd_vel/teleop` | `geometry_msgs/Twist` | commands from the controller | 0.25 s |
| `/homemy/controller/link` | `std_msgs/Bool` | the controller itself is heard ([`manual-drive.md`](../hardware/manual-drive.md)) | 0.2 s |
| `/homemy/cmd_vel/app_pad` | `geometry_msgs/Twist` | commands from the direction pad in the app (`app_pad_topic`, "" switches it off) | 0.2 s |
| `/homemy/app_pad/link` | `std_msgs/Bool` | the phone is heard ([`manual-drive.md`](../hardware/manual-drive.md)) | 0.2 s |
| `/homemy/cmd_vel/nav` | `geometry_msgs/Twist` | commands from navigation | 0.25 s |
| `arm_rechts/joint_states`, `arm_links/joint_states` | `sensor_msgs/JointState` | only on a robot with arms (`arm_joint_topics`): `arm_j1` to `arm_j6` in rad, see rule 9 | 0.5 s |
| `arm_rechts/arm/waechter`, `arm_links/arm/waechter` | `std_msgs/String`, latched | beside each of these: what the guard of the arm says (arm repository, `contracts/zustaende.md`). While `zustand` is `senkt`, see rule 9 | none: what it said last counts |
| `/scan_masked` | `sensor_msgs/LaserScan` | LiDAR scan with blind sectors as NaN | 0.3 s |
| `/odom` | `nav_msgs/Odometry` | where the wheels were when the scan was taken, only for what has got into a blind sector since; silence closes nothing | 0.3 s from the scan |
| `/homemy/localization/moved` | `std_msgs/Header` | somebody has moved the robot, or nobody can say that nobody has: forgets what is in the blind sectors ([`localization.md`](localization.md)) | event |
| `/homemy/localization/real_way` | `geometry_msgs/PoseStamped` | how far the robot has really come although its wheels slip, only for what has got into a blind sector; silent: the wheels count alone | none |
| `/homemy/door_path/side_margin` | `std_msgs/Float32` | so little room is enough beside the robot, in metres; silent except in a measured narrow door, and 0.03 while the robot manoeuvres; while it goes back on its own way, as little as it was told at the same place when it came beside a wall or furniture at 0.05 m/s at most. For this gate 0.03 changes nothing; the L2 then leaves to it what the small LiDAR sees (`src/homemy_l2/PROTECTION.md`). Told five times a second, also while `door_path` works out its next answer | 0.5 s |
| `/homemy/door_path/leans` | `std_msgs/Bool` | told with each `side_margin`, true where the robot is askew in a narrow door and one of its drive wheels may leave a threshold before the other: driving on, it will lean to the side by as much as `side_margin` says | 0.5 s |
| `/homemy/door_path/leads` | `std_msgs/Bool` | true while the robot follows a way through a narrow door that `door_path` has measured, false otherwise, five times a second. Before its first answer `door_path` says nothing, nor while an answer takes longer than 2.5 s | 1.0 s after true; after false none |

Outputs:

| Topic | Type | Meaning |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/Twist` | command to the drive, 20 Hz: the gated command, or zero |
| `/homemy/motion_gate/status_json` | `std_msgs/String`, latched | mode, open or closed, reasons, command, `steered_by` (by hand: `controller`, `app`, or null), and `protected`: whether the collision protection watches over this mode; with arms also `arms`: the pose of each, and `hands_ahead` |
| `/homemy/motion_gate/hands_ahead` | `std_msgs/Bool`, latched | true: whoever looks for room counts a hand ahead of each hanging arm, see rule 9 |

The gate is the only publisher of `/cmd_vel`. The app bridge refuses `/cmd_vel`, and no HomeMy profile may publish to it.

## Rules

1. **Exactly one mode drives.**

   | Mode | Condition | Commands from | Additionally required |
   | --- | --- | --- | --- |
   | mapping (driving by hand, with or without a new map) | `/homemy/mapping_mode/active` | `/homemy/cmd_vel/teleop`; if nobody presses there, `/homemy/cmd_vel/app_pad` (owner decision 2026-12-28) | one of the two is heard: the controller (owner decision 2026-12-25) or the pad in the app, otherwise `controller_link_lost` or `command_stale`; released gives zero |
   | mission | drive mission active | `/homemy/cmd_vel/nav` | localization ready or the table approach steers, fresh scan, and `door_path` heard while it leads the robot through a narrow door |

   Neither mode active means `mode_off`; both active means `mode_conflict`. Both keep the gate closed.
2. **The robot must be ready.** The lifecycle state must be READY, READY_LIMITED, or OPERATING, and the emergency stop must be reported released. A drive that says it cannot move, or that has fallen silent, closes the gate as `drive_not_ready`. It stops by itself anyway; the reason is for the mission manager and for people. A setup without the drive program, such as a simple simulation, never says anything, and then nothing is missing.
3. **Everything must be fresh.** A missing, stale, malformed, or non-finite input closes the gate. Nothing ever opens it by default.
4. **Speed limits.** Mapping: 0.20 m/s and 0.70 rad/s. Mission: 0.12 m/s and 0.25 rad/s, as on Amadeus (owner decision 2026-12-23). Commands are clamped, never scaled up.
5. **Reactive protection** in a mission, see below. **By hand there is none**, and no scan is needed (owner decision 2026-12-23, `docs/decisions/2026-12-23-no-collision-protection-by-hand.md`; `protect_manual_driving: true` brings both back).
6. **After an emergency stop the robot waits for a new order** (owner decision 2026-12-24, `docs/decisions/2026-12-24-after-an-emergency-stop.md`). Whoever asked for motion is not listened to until that has ended once: the mission (`drive_active` false), the direction pad of the controller, the one in the app (a zero command from it). Each waits for itself: a controller whose battery is flat does not lock out the app, nor the other way round. So the new order is the reset, and nothing has to be confirmed.
   - Reasons in the status: `estop_pressed` while the button is pressed, then `after_estop`. The mission manager ends a running mission at either.
   - A new `motors_on_since` from the drive counts as an emergency stop, because the switch of the prototype only cuts the power of the motors. Reason: `after_motor_power_loss`. The first value after a start of the gate does not count unless the drive had reported null before.
   - The same holds when a drive motor does not turn as told (a new `motor_fault_since`): a hardware fault, which latches (`docs/decisions/2026-11-17-self-healing-and-latching.md`). Reason: `after_motor_fault`. The new order may try again; if the motor still stands, it ends the same way.
   - What was heard last counts, however long ago. A mission manager, a controller, or a phone that falls silent has let go of nothing. **So whoever sends commands by hand must send zero when the person lets go; falling silent is not enough.**
   - An emergency stop counts even if it is over before the next cycle.
   **Who leads through a narrow door must be heard**, `door_path_silent` otherwise (2026-12-26). When `door_path` crashed there, the robot followed its last path for up to six seconds, cut off the bend round the handle, and stuck. Now it stands after 1 s and at most 5 cm until `door_path` is back and has measured the door from where the robot is. It is a pause, and the end of the mission ends it as well. A `door_path` that has never said true is not missed.
7. **Nothing else latches here.** When any other cause is gone, the gate opens again at the next cycle. Hardware faults latch in hardware and in the lifecycle state (`docs/decisions/2026-11-17-self-healing-and-latching.md`).

8. **On a robot with a PMU the PMU has the say over the motors** ([`pmu-linux.md`](pmu-linux.md), [`motion-control.md`](motion-control.md)). `robot.launch.py` sets `pmu_status_topic` together with `use_lifecycle_bridge:=false`; without it nothing of this applies.
   - The gate is open only while `/pmu/status` says `motion_state` = `ENABLED` and is not older than 1 s. Otherwise the reason is `pmu_not_enabled`. So the wheels stand while the PMU has the arms laid down for up to 20 s before it cuts the power; the lifecycle state stays READY in that time on purpose. It is a pause: a running mission waits as for a drive that does not answer. The same holds in `ARMS_ONLY` and `HOLDING`, where wheels and lift have no power.
   - Another `estop_seq` than the one heard before counts as an emergency stop (rule 6), also if nobody here saw the button. Empty means not known and changes nothing.
   - `motors_on_since` counts for nothing there: every enable gives the motors their power back, and that would end the order that asked for it.
   - **A wheel that nobody can stop loses its power at once** ([`motion-control.md`](motion-control.md), "Supervision"). When the drive reports `cannot_stop`, or falls silent after it reported `turning` and its guard has not stopped every motor, the gate calls `/pmu/drive_stop_now`: the PMU takes the power from wheels and lift alone, and raised arms keep theirs ([own switch on board A5](../hardware/pmu-arms-hold.md), since 2026-12-27). If the PMU refuses that, if motion is still `ENABLED` 0.5 s later, or if the service is not there, the gate calls `/pmu/motion_stop_now`, every 0.3 s until the PMU has locked motion or the drive has stopped the motor. Raised arms drop then, and what they hold with them: while the robot carries something its arms are up during the drive (owner, 2026-12-25). In a planned stop the motion state does not say whether the wheels are off, and their voltage may be gone only later; there the answer of the PMU counts, so that the arms do not drop on their way down. All this is the last resort: first the guard of the drive program stops the wheels itself, 15 ms after a crash and 0.7 s after the last sign of life of a program that hangs, and notes which motor did not confirm it (`stop_note`). With an empty list the power stays on; with a motor in it, it goes at once; without a note for this program, for the guard may be dead too, after 1.5 s of silence (`power_cut_after_s`) ([decision](../../docs/decisions/2026-12-26-every-program-comes-back.md)). Only what begins while the motors have power counts, so the gate does not cut it again right after somebody has enabled motion. Without a PMU only the emergency-stop switch helps; the reason `wheel_cannot_be_stopped` lets the mission manager say so.
9. **The outline of the robot follows its arms** (`docs/decisions/2026-12-29-carrying-pose.md`), once `arm_joint_topics` names them. Driving knows two poses, `arm_poses` in `homemy_description/config/geometry.yaml`: an arm hangs, or it carries something with the hand bent forward.
   - While a hand carries, or as long as nobody knows that both arms hang, the outline has a hand ahead of each arm. The gate says so on `/homemy/motion_gate/hands_ahead`, and `door_path` and the local costmap of Nav2 take the same outline from there. It counts for both sides, whichever hand carries.
   - An arm in any other pose holds a mission, reason `arm_reaches_out`: it would reach where nobody looks. The table approach may drive with it while `/table_approach/steers` is true; which poses it allows says [`table-approach.md`](table-approach.md).
   - An arm that is not heard holds every mission, reason `arms_silent`.
   - **An arm that lays itself down holds every mission until it is down,** reason `arm_goes_down`, also at a table: nobody has checked what is below it. It does so before the battery is empty, when a motor gets too hot, or when a person switches it off. Its angles alone closed the gate only 5.5 s later (simulation, 2027-01-01).
   - Driving by hand is not held by any of it.

When closed, the gate publishes an explicit zero at 20 Hz, so the drive's own watchdog is always fed with a known command.

## Reactive Protection

In a mission the gate checks every command against the latest masked scan:

- It moves the robot outline (the rounded 400 × 500 mm base and the hanging arms, 620 mm wide, from `homemy_description`; with a hand that carries, see rule 9) along the commanded motion for 1.0 s, or at least 5 cm.
- If at least two scan points would come closer to the outline than 3 cm **and** closer than they are now, the command is blocked. 3 cm is also the side margin of the L2 zones at this speed; one point alone may be noise. Every beam counts as the mean of the last three scans (0.2 s) where they measured almost the same (2 cm), and of up to six beams on each side (1 cm), so that noise does not make 4 cm of the 3. What comes new counts at once ([decision](../../docs/decisions/2026-12-29-steady-scan-in-the-gate.md)). Motion away from an obstacle stays allowed, so the robot can back out of a stop.
- **In a narrow door that has just been measured, less is enough beside the robot:** 1 cm, and 0.5 cm in doors below 0.70 m (owner decision 2026-12-23). A door is a narrow place that joins two rooms, as they are drawn on the map (`/homemy/room_manager/status_json`); where none is drawn, the map has to show a thin wall that goes on beside it. In a gap between furniture the 3 cm stay ([decision](../../docs/decisions/2026-12-30-only-doors-are-doors.md)). `door_path` asks for it only on the line it has measured (not older than 2.5 s), while the robot stands on that line and less than 10 degrees askew, or up to 26 degrees where it moves over from the middle of the door to the line round a handle, or up to 45 degrees while it goes back on the way it has just come and `door_path` has measured. The gate grants it only in a mission, only to commands of up to 0.05 m/s, and never less than 0.5 cm, whatever it is told. Ahead and behind the 3 cm stay. Silence or a faster command bring them back at the sides too. Where the robot will lean when it drives on (`leans`), as much as it is told has to be free before, whether it comes closer on the way or not ([decision](../../docs/decisions/2027-01-02-a-look-counts-only-from-in-front.md)).
- After a block, a command passes only when the protection has been clear for 0.5 s (clear time).
- Points in the blind sectors are NaN. What the robot has taken into one by its own motion counts there as it was seen last, moved as the wheels tell, until the scan can look there again, for 5 minutes at most (`docs/decisions/2026-12-30-behind-the-struts.md`).

The values are simulation proposals. Margin, horizon, and clear time are commissioning results (`contracts/hardware/obstacle-protection.md`).

Known gaps:

- What gets into a blind sector by itself, while the robot stands, is not known, and neither is what has been there since the start.
- Obstacles below the scan plane (164 mm) and at arm height are not seen by this check. The owner accepted this for the laboratory and the prototype. The Unitree L2 covers them once it is in use (`docs/decisions/2026-12-23-l2-in-navigation.md`).
- OAK depth is not an input yet.
- 0.5 cm is less than a LiDAR of this kind usually guarantees. It is where the robot stops, not where it drives: that is the measured middle. The range error of the real STL-27L at 0.3 m must be known before the first narrow door (`contracts/hardware/lidar-commissioning.md`).

## Validation So Far

Simulation only. 2026-12-25: a motor that does not turn ends the order (ROS test, and in the whole software); a wheel that cannot be stopped, a drive program that dies while the wheels turn or stand, a lost answer, and a PMU that is enabled again before the motors answer (3 ROS tests). With the firmware of the PMU in simulation the power was gone 0.3 s after the drive had reported the wheel, and 1.3 s after the drive program had died. Rule 8 with 3 ROS tests (each motion state, no status any more, another `estop_seq`, new power for the motors, no PMU). 2026-12-24: the wait for a new order with 8 unit tests (mission, by hand, ended while pressed, between two cycles, silent mission manager or controller, idle robot) and 3 ROS tests (press and release within one cycle, motors without power, what the drive says first), and the drive that cannot move with 1 unit test. The ROS tests fail without rule 6. In the whole software both kinds of emergency stop end the running order, and the robot stands until a new one comes (`src/homemy_bringup/test/test_drive_sim_e2e.py`). 2026-12-23: driving by hand without protection (unit and ROS test: at a wall, without a scan, with emergency stop, lifecycle, silent controller, speed limit; a mission stops at the same wall); the smaller side margin with unit tests of the check (0.68 m door, offsets, ahead, behind, askew), a ROS test (only slowly, only in a mission, only while it is told, never below 0.5 cm), and the first drive through a 0.68 m door at the first attempt.

2026-11-19:

- 32 unit tests of the decision logic: each mode, each missing or stale input, lifecycle states, emergency stop, released and silent controller, clamping, non-finite commands, block and clear time, no latching;
- 17 unit tests of the protection: outline distances, rounded corners, wall ahead with and without reverse, rotation near a rear obstacle, moving away from a touching point, creeping speed, invalid configuration;
- a ROS test of the node (with `protect_manual_driving: true`): command passes; a released direction pad and missing controller messages stop; returning messages heal; a wall stops forward and allows reverse; zero at a fixed rate without inputs; the outline file is required;
- the S2 end-to-end test (`src/homemy_bringup/test/test_drive_sim_e2e.py`), see the manual-drive contract.

## Open Points

- Arm side of the gate (drive or arms, measured standstill), software concept section 5.4.
- The PMU motion gate and its link to this node.
- With a PMU nobody asks for `MOTION_ENABLE` yet. An order would have to: until then the drive is not ready, and orders are refused.
- Measured margins, speeds, and clear time.

## Rollback

Stop the motion gate. Nothing publishes `/cmd_vel` any more, and the drive's watchdog stops the robot. No other node may take over its role.
