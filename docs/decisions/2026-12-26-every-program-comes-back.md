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
| Drive driver | A small guard process next to it holds a line to it. If the line breaks, the guard tells both motors to stop. If the driver is silent for 2.3 s, the guard ends it first. The new driver goes on with the way where the old one stopped, including what the motors did meanwhile: it keeps the counters of the encoders in a file in memory. |
| Planner, controller, smoother, `bt_navigator`, their lifecycle manager | One crashes, all five start anew together. The lifecycle manager is killed at once, for asked to end it sometimes waited for the dead program and heard nothing any more; whoever else does not end within 4 s is killed too. The mission asks for its goal once more (`homemy_mission`, 2026-12-26). |
| AMCL, map server, slam_toolbox | The localization manager looks every second whether they still run as it has set them up, and sets them up again. AMCL gets the last known position plus the way of the wheels since then. |
| slam_toolbox while a person maps | Its map is gone. Mapping mode ends and the app says why (`map_lost`). The map manager still has the last picture of the map, and the person can save that. |
| Localization manager | It takes the position from AMCL, which has gone on, and not the stored one. |
| Mission manager | It cancels the goals that the crashed one left behind. **The order itself is gone:** the robot stands, and a person gives it again. |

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
| Drive driver that hangs instead (SIGSTOP), with its guard | after 2.3 s and 24 cm | 2 to 3 s later |
| `bt_navigator`, planner, controller, smoother, both lifecycle managers | after 0.8 to 0.9 s and 3 to 7 cm | 11 to 15 s |
| Motion gate | after 0.6 s and 4 cm | 3 s |
| AMCL, map server | goes on by its wheels for 6 to 7 s, then waits for its position | 12 s |
| Localization manager | after 1.2 s and 6 cm | 9 s |
| `lifecycle_bridge` | after 1.2 s and 10 cm | 5 s |
| `robot_state_publisher`, map, room and mapping managers, `yaw_rate`, IMU reader | does not notice | |

All 14 orders with a crash of these programs arrived. A fifteenth failed before its crash, for another reason (the position was 3 degrees askew, `src/homemy_navigation/README.md`).

- slam_toolbox killed after 2 m of a mapping run: mapping mode ends with `map_lost`, 16 m² can still be saved, and the robot finds itself on that map to 2 cm (`test_crash_sim.py`).
- The guard told both motors to stop 9 to 14 ms after the end of the driver (`test_motor_guard.py`).

## Impact

- Safety: closes the largest part of the known gap "no watchdog in the motors" (`../../contracts/hardware/drivebase-commissioning.md`). It stays open if the USB adapter or the computer fails.
- After a crash the robot goes on without a new order, as after every other fault (owner's requirement of 2026-12-22). After an emergency stop it does not: that ends the order.
- `src/homemy_drivebase` (`motor_guard.py` new), `src/homemy_navigation`, `src/homemy_mission`, all launch files of the robot, `tools/fahrsimulation` (`--absturz`), and a twelfth test drive on GitHub.

## Risks and Rollback

- **Never tried with the real motors and the real adapter.** Step H3 of the commissioning kills the driver on purpose, with the wheels off the ground (`../runbooks/first-bring-up.md`, 7.2).
- A program that crashes again and again is started again and again. The robot stands meanwhile; the log tells.
- Rollback: `respawn=False` in the launch file, and in `drivebase_node.py` no `MotorGuard`.
