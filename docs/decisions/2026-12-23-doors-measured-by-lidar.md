# Doors are measured with the LiDAR while driving

Status: proposed; works in the 3D simulation, never run on the robot.

## Context

HomeMy with hanging arms is 0.62 m wide. A 0.80 m door leaves 9 cm on each side, and the motion gate keeps 3 of them. In the simulation HomeMy got stuck in such doors in about one of ten missions, always a few centimetres beside the middle.

Two causes, both measured:

- The saved map lies 2 to 5 cm beside the real door, although the position is good to 1 to 2 cm on average (5 cm at worst).
- NavFn puts its path on the corner of the map cells instead of the centre: another 2.5 cm, always to the same side.

No planner that knows only the map can pass such a door reliably. Amadeus found the same in practice: kitchen door 0 of 3 without, 6 of 6 with measuring the door by laser.

## Decision

A node `door_path` sits between planner and controller. Once a second it takes the planner's path and

1. finds the narrow places below 1.00 m that the saved map has on this path;
2. measures the two posts and the wall in the current LiDAR scan;
3. replaces the path there by a straight line through the measured middle, square to the wall, from up to 0.80 m before to 0.50 m behind it.

Without a door, a map, a position, a fresh scan or a believable measurement (at most 12 cm and 12 degrees from the map), and when something stands in the door, the planner's path stays. Between the posts the path never changes for lack of a measurement.

It commands no motion. Controller, costmaps, velocity limits and motion gate check the new path as before; no margin was reduced.

Theta* plans first (path on the centre of the cells), NavFn only if Theta* finds nothing.

The planner no longer has to find the middle itself, so its circle shrinks from 0.32 to 0.29 m. With 0.32 m only 2 or 3 cells of a 0.80 m door were open in the global costmap. While the robot turned on the spot, scan points far away landed beside their walls and closed a door for good (end-to-end test, twice). The global costmap now marks obstacles up to 3 m instead of 5 m away.

Not selected: parking in front of the door as Amadeus does it (stop, turn, drive through). HomeMy's widest part, the arms, follows behind the axle, so the robot is already centred when they reach the door. Doors of 0.70 m and less will need it, and a decision about the margin: 3 cm on each side is all that is left at 0.68 m.

## Evidence

| | without | with door_path |
| --- | --- | --- |
| Calculated drives, 0.80 m doors: least gap to the post | 5.1 cm on average, 0 at worst; 38 % below 4 cm | 8.0 cm on average, 6.4 cm at worst |
| Calculated drives, all doors: beside the middle | 2.9 cm on average, 12 cm at worst | 0.7 cm on average, 2.2 cm at worst |

Calculated: paths of the real planners on the map that slam_toolbox built, simulated LiDAR with 1 cm of noise, position error 2 cm and 0.4 degrees, a model of the controller; 96 and 374 door passages.

Real software in the 3D simulation, a round of four rooms each with 30, 35 and 40 kg:

| | without | with door_path |
| --- | --- | --- |
| Missions at the first or a later attempt | 17 of 19 | 12 of 12, all at the first attempt |
| Beside the middle of the door | 1.7 cm on average, 5.5 cm at worst | 0.5 cm on average, 1.5 cm at worst (24 doors) |
| Closest to anything | 4 to 6 cm | 8 cm |

Repeated with the smaller planner circle, 30 and 40 kg: 8 of 8 missions, 16 of 16 doors at the first attempt. One mission needed a second attempt at the goal, not at a door (`stateful`, see `2026-12-23-drive-like-amadeus.md`).

The measurement alone: middle of the door within 0.7 cm, from 0.15 m behind to 1.5 m in front; 3 cm in the rare case that a blind sector hides an edge. Then the opening looks wider than before, and the measurement is not used.

## Impact

`homemy_navigation`: node `door_path`, behavior tree, planner list. New topics `/homemy/door_path/path` and `/homemy/door_path/status_json`. If the node is missing from the start, the behavior tree does not start and no mission drives. If it dies on the way, the robot goes on with the planner's path (tried: killed during a drive, goal reached).

## Validation

`test_door_path.py`, `test_door_path_node.py`, `test_nav2_profile.py`; the end-to-end test; `tools/fahrsimulation/tueren.py` names the offset for every door of a recorded drive.

On the robot: compare `beside_map_cm` in the status with a tape measure at two doors, with motors off, before the first drive through a door.

## Risks and Rollback

An open door leaf, a curtain or a cupboard beside the door is not in the simulation yet. A door leaf that narrows the opening by more than 12 cm makes the measurement unbelievable, and the planner's path stays. Rollback: in `navigate_to_pose_no_recovery.xml` give `FollowPath` the planner's `{path}` again.
