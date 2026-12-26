# Every Program Comes Back, and the Motors Do Not Wait for It

Status: carries out the owner's requirement of 2026-12-22 ("Every program that crashes is started again", [self-healing](2026-12-22-self-healing.md)); the details below are proposed. Tested in simulation only.

## Context

Until now only the programs of the L2, the small LiDAR and the watchdog of the controller were started again. Everything else stayed away for good:

- **The drive driver.** An ESS23-RS keeps its last speed until somebody tells it to stop. Killed at 0.10 m/s, the driver left the robot rolling 1.6 m, unbraked, into the shoe cabinet.
- **Nav2, AMCL, the motion gate, the missions and the rest.** The robot stood still and needed a person at the computer.

Starting a program again is not enough either. A new driver counts its way from zero, and for the localization the robot jumps there. AMCL and the map server come back empty, and nobody sets them up. The manager of Nav2 waits without a limit for the answer of a program that is gone (2026-12-23, `l2.launch.py`).

## Decision

**Each launch file starts each of its programs again, after 1 s, the drive driver after 0.2 s.** What a program needs so that nothing is lost:

| Program | What happens besides |
|---|---|
| Drive driver | A small guard process next to it holds a line to it. If the line breaks, the guard tells both motors to stop. If the driver is silent for 0.7 s while a motor turns, the guard ends it first (after 2.3 s while the robot stands, for then there is no hurry). It gives a sign of life before every request to a motor, with the motors that turn. Then the guard writes down which of these did not confirm the stop (see below). The new driver goes on with the way where the old one stopped, including what the motors did meanwhile: it keeps the counters of the encoders in a file in memory. |
| Planner, controller, smoother, `bt_navigator`, their lifecycle manager | One crashes, all five start anew together. The others are killed at once, for they have nothing to lose. Asked to end, each took its own time, and the lifecycle manager sometimes waited without an end for one that was gone or just going. The mission asks for its goal once more (`homemy_mission`, 2026-12-26). |
| AMCL, map server, slam_toolbox | The localization manager looks every second whether they still run as it has set them up, and sets them up again. AMCL gets the last known position plus the way of the wheels since then. The map is loaded again for that; `door_path` compares it, and the same map once more does not make it forget the door that it has measured. |
| `door_path` | What it had measured is gone. If the robot is in a narrow door, it measures that from there: behind the wall the LiDAR sees the back of it, and the map tells where its middle is, and how wide the door can be where a strut of the robot hides a post (25 to 40 cm deep). A new path that begins between the posts is lengthened to in front of the door, or no door would be on it. That holds only where the LiDAR sees a door that the robot fits through, the robot looks along it, and a post or the leaf is at its side: with its back to the kitchen table it took the gap between the legs for a door, too narrow for it, and waited until the mission gave up. While it is gone, the motion gate stops the robot: `door_path` tells it five times a second whether it leads through a narrow door, and falls silent (`/homemy/door_path/leads`, reason `door_path_silent`). For up to 5 s after its start the robot stands until the first scan is there, and does not follow the planner's path, which knows neither posts nor handle. If it crashed while it worked on an answer, the navigation tree asks again after 4 s; before, it waited without an end. |
| slam_toolbox while a person maps | Its map is gone. Mapping mode ends and the app says why (`map_lost`). The map manager still has the last picture of the map, and the person can save that. |
| Localization manager | It takes the position from AMCL, which has gone on, and not the stored one. |
| Mission manager | It cancels the goals that the crashed one left behind. **The order itself is gone:** the robot stands, and a person gives it again. |

**The guard also decides about the power, on a robot with a PMU.** Raised arms drop with the power, so it may only go if a wheel turns on (owner, 2026-12-25, [arms go down first](2026-12-25-arms-go-down-first.md)). The guard leaves a note in memory: the driver it belonged to, and the motors that turned and did not confirm the stop. The state message of the driver says where that note lies. When the driver falls silent, the motion gate reads it: with an empty list the power stays on, otherwise it goes at once. Without a note, because the guard is dead too, it goes after 1.5 s. The next driver reads the same note and reports such a motor as `cannot_stop` until it has stopped it.

A test looks at all launch files of the robot, so that no program can be forgotten (`test_every_program_of_the_robot_comes_back_after_a_crash`).

Not selected:

- **Going on with an order after a crash of the mission manager.** If the order itself makes it crash, the robot would never get out of it, and nobody would have asked for the motion.
- **A program that hangs, other than the driver.** Its messages stop, and the obstacle protection or the motion gate stops the robot within 0.5 s, but nobody restarts it.

## Evidence

Whole software in the driving simulation, second home, `kill -9` in the middle of a drive between the hall and the kitchen at 5 to 10 cm/s. "Before" was measured for the driver only; of the others nothing came back.

| Killed | the robot stands | drives on after |
|---|---|---|
| Drive driver, before | never: 1.6 m further it hit the shoe cabinet | |
| Drive driver, only started again | after 1.0 s and 7.5 cm | 8 s |
| Drive driver with its guard | after 2 cm (bench with the real driver, 0.10 m/s); the wheels know the way to 5 mm | 2 to 3 s |
| Drive driver that hangs instead (SIGSTOP), with its guard | after 0.8 s and 9 cm (at first 2.3 s and 24 cm) | 2 to 3 s later |
| `scan_mask`, `scan_normalize` | after 0.6 s and 2 cm | 3.5 s |
| `door_path`, in the middle of a 68 cm door | after 1.2 s and 2 to 5 cm (at first after 3 to 31 cm) | 2 to 8 s |
| `table_approach`, on the way to the table | after 1.2 s and 11 cm | 12 s |
| `bt_navigator`, planner, controller, smoother, both lifecycle managers | after 0.7 to 0.9 s and 3 to 7 cm | 9 to 12 s (11 to 15 s before the others were killed at once) |
| Motion gate | after 0.6 s and 4 cm | 3 s |
| AMCL, map server | goes on by its wheels for 6 to 7 s, then waits for its position | 12 s |
| Localization manager | after 1.2 s and 6 cm | 9 s |
| `lifecycle_bridge` | after 1.2 s and 10 cm | 5 s |
| `robot_state_publisher`, map, room and mapping managers, `yaw_rate`, IMU reader | does not notice | |

One crash showed something only at the second look: when AMCL crashed while the robot was in the 68 cm door of the kitchen, `door_path` forgot the door along with the map. It took the back of the wall for its front, moved over for the handle 10 cm too late, and stood in front of it until the mission gave up (GitHub, one of three drives with that crash). Without a measured door it told no margin either, so the L2 stopped the robot there now and then. When `door_path` itself crashed 35 cm deep in that door, the robot stood for good, and once, when it had been working on an answer, the robot followed its old path for 50 s and 33 cm past the goal, until the L2 stopped it. 

The rule for `door_path` took three attempts. At first the robot went on along its last path until something came too near. The controller that leads over the threshold looks 0.7 m ahead and cut off the bend round the handle: after 6 s and 30 cm it stood in front of that, only the way back led on, and nobody knew that way any more after the restart (1 of 4 crashes there). Stopped at once by the motion gate, it stood 25 cm deep, where its own strut hides a post, and the door was not believed. Since both are solved, 7 of 7 crashes arrived with the whole software, 5 to 54 cm deep, nearest 2 cm, and 176 of 178 calculated restarts anywhere in two such doors, both ways, nearest 1.3 cm. In the other two the robot stands and asks for help.

31 of 33 orders with one to three crashes arrived before that, here and on GitHub. In the two others the robot stood still for good after a crash in Nav2, because the first versions asked the other programs of Nav2 to end instead of killing them. Provoked on purpose with the first version, that happened at the first attempt (`test_start_anew_together.py`). Since they are killed, 12 crashes of Nav2 in the middle of four orders did no harm. One more order failed before its crash, for another reason (the position was 3 degrees askew, `src/homemy_navigation/README.md`).

With the real drive program, its guard, the real motion gate and the PMU in simulation, at 0.10 m/s (`test_chain.py`, measured by the PMU session before and here after the note of the guard):

| The drive program | the power before | the power now |
|---|---|---|
| crashes | cut in 5 of 8 cases, although both wheels stood | stays on, 5 of 5 |
| hangs | cut in 3 of 3 cases | stays on, 5 of 5 |
| crashes, and the wire of one motor is broken | stayed on in 2 of 6 cases, and the wheel turned on | goes, 5 of 5 |

- slam_toolbox killed after 2 m of a mapping run: mapping mode ends with `map_lost`, 16 m² can still be saved, and the robot finds itself on that map to 2 cm (`test_crash_sim.py`).
- The guard told both motors to stop 9 to 14 ms after the end of the driver (`test_motor_guard.py`).
- Later that day it was 406 ms on a GitHub computer, after a crash in native code (SIGABRT). Linux first wrote a core dump and only then closed the line to the guard; here a dump of 99 MB took 46 to 58 ms. A desktop Ubuntu hands it to a program of its own. So the driver allows no core dump any more (a size limit of 1 byte, `RLIMIT_CORE`): 3 to 6 ms again. The price: no core dump for finding the cause of such a crash. The first way to do that, `PR_SET_DUMPABLE`, also hid the driver from every other program in a container, and the checks on GitHub that crash it on purpose no longer found it (found by the L2 session).

## Impact

- Safety: a motor that may turn on is no longer forgotten when a new driver takes over, and raised arms no longer drop because of a crash that the guard has under control. Closes the largest part of the known gap "no watchdog in the motors" (`../../contracts/hardware/drivebase-commissioning.md`). It stays open if the USB adapter or the computer fails.
- After a crash the robot goes on without a new order, as after every other fault (owner's requirement of 2026-12-22). After an emergency stop it does not: that ends the order.
- `src/homemy_drivebase` (`motor_guard.py` new), `src/homemy_motion_gate`, `src/homemy_navigation`, `src/homemy_mission`, all launch files of the robot, `tools/fahrsimulation` (`--absturz`), and a twelfth test drive on GitHub.

## Risks and Rollback

- **Never tried with the real motors and the real adapter.** Step H3 of the commissioning kills the driver on purpose, with the wheels off the ground (`../runbooks/first-bring-up.md`, 7.2).
- The guard ends a healthy driver if the computer keeps it waiting for more than 0.7 s during a drive. Measured with the whole software: 38 ms at most during a drive, and not more on a computer with a load of 23 on four cores, on which the L2 data come so late that the protection stops the robot anyway. Without a turning wheel, right after the start, it was 246 ms there. The state message has the longest pause so far (`longest_gap_s`); commissioning looks at it.
- A program that crashes again and again is started again and again. The robot stands meanwhile; the log tells.
- Rollback: `respawn=False` in the launch file, and in `drivebase_node.py` no `MotorGuard`.
