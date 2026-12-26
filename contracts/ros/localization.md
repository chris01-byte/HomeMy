# Localization Contract

Status: proposed. Simulation only, never run on the robot.
Owner: `src/homemy_navigation`, node `localization_manager`.

## Purpose

Says whether the position on the map can be trusted, and whether the robot stands somewhere else than its wheels say. How it finds the position: `src/homemy_navigation/README.md`.

## Interface

| Topic | Type | Meaning |
| --- | --- | --- |
| `/homemy/localization/ready` | `std_msgs/Bool`, 5 Hz | the position is trusted. Silent for 1 s: it is not |
| `/homemy/localization/moved` | `std_msgs/Header`, once, not latched | the robot may stand somewhere else than its wheels say. `frame_id`: `moved`, or `unknown` if nobody can exclude it |
| `/homemy/localization/map_lost` | `std_msgs/Empty`, once, not latched | slam_toolbox has crashed, and its map is gone. Mapping mode ends (`map_lost`), so that the person knows; the map manager still has the last picture of the map, which can be saved |
| `/homemy/localization/look_again` | `std_msgs/String`, to the manager | the robot does not get on: compare the scan with the map again |
| `/homemy/localization/status_json` | `std_msgs/String`, latched | mode, reason, position, for the app and the log |

## Moved While Nobody Counted

Without power the motors neither hold the wheels nor count their turns. A motor that cannot be stopped goes on turning, and nobody counts that either. As soon as the drive is ready again (`/homemy/drivebase/state_json`: a new `motors_on_since`, or `cannot_stop` before), the manager compares the last scan from before with the first one after, about 1 to 5 s later.

1. **`moved`** if the two scans differ. The position is put right as well, or the whole map is searched.
2. **`unknown`** in every other case in which it cannot say that the robot stands where it stood: no scan from before or after, not in navigation mode, no position, the manager itself has just started, or the wheels spin before it has looked.
3. **Nothing** only if the two scans show the same picture. What anybody remembers of the way stays true.

Whoever remembers anything relative to the wheels forgets it with `moved` and with `unknown` alike: a way back, what stood in a blind sector, the edge of a table. Navigation orders do not run meanwhile, because after a loss of motor power the robot waits for a new order of a person (`motion-gate.md`, rule 6).

`door_path` forgets the way on which the robot has come, and leaves the doors where it has measured them: this time it was the robot that moved, not its position on the map.

## Failure Behavior

If the manager is not there, `/homemy/localization/ready` falls silent and the motion gate stays shut for navigation. When it is back it says `unknown` once.

## Validation

`src/homemy_navigation/test/test_localization_manager_node.py` (pushed by 11 cm and 20 degrees, pushed too far, not pushed, no scan, mapping, wheels that spin, a motor that could not be stopped, a restart) and `test_door_path_node.py` (no way back afterwards). In the whole software: GitHub drives "geschoben" and "nothalt".

Limit: a push of 5 cm or 5 degrees differs clearly, one below 3 cm does not (`scan_pair.py`). After less the robot goes back beside its own way by as much, and the motion gate guards it as always.

## Rollback

Nobody has to listen to `moved`; without it everybody keeps what they remember, as before 2026-12-25.
