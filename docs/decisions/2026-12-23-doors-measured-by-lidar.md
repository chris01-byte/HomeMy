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
2. measures the opening and its direction in the current LiDAR scan;
3. replaces the path there by a straight line through the measured middle, square to the wall, from up to 0.80 m before to 0.62 m behind it, where the casters are off the threshold. Beside an open door leaf the straight line is longer: until the arms can turn without touching the leaf.

The direction comes from everything that is square to the wall: walls, posts, and the leaf. An open leaf hides the wall on its side; a line through "the wall on both sides" then runs through the leaf.

The path is worked out from where the robot stands. What lies behind it is done: a door left round the corner counts as passed, and no path may leave the planner's path behind the robot.

The path only changes for a reason: a door has moved in the measurement by more than 0.7 cm, or something came close. Worked out afresh every second it jumped between two ways that were about equally good, and at every jump the controller stops and turns on the spot.

Without a door, a map, a position, a fresh scan or a believable measurement (at most 12 cm and 12 degrees from the map), and when something stands in the door, the planner's path stays. Between the posts the path never changes for lack of a measurement.

It commands no motion. Controller, costmaps, velocity limits and motion gate check the new path as before; no margin was reduced.

Theta* plans first (path on the centre of the cells), NavFn only if Theta* finds nothing.

The planner no longer has to find the middle itself, so its circle shrinks from 0.32 to 0.27 m (0.26 m since 2026-12-24, see below). With 0.32 m only 2 or 3 cells of a 0.80 m door were open in the global costmap. While the robot turned on the spot, scan points far away landed beside their walls and closed a door for good (end-to-end test, twice). The global costmap now marks obstacles up to 3 m instead of 5 m away.

The saved map has cells of 3 cm instead of 5, as on Amadeus. With 5 cm a single cell stayed open in a door of 0.68 m, and the planner found no way through it after a few scan points beside the wall; with 3 cm three cells do.

### Narrow doors, below 0.75 m

Bathroom and kitchen doors often have only 0.68 m clear width with the leaf mounted. HomeMy has 3 cm on each side there; Amadeus, 0.46 m wide, has 11 cm and needed months for them. Its rules for such doors apply (`docs/transfers/roboter_ws/2026-12-23-narrow-door-rules.md`):

- never on the map alone: until the LiDAR has measured the door, the path ends in front of it;
- if somebody stands in it, the robot waits in front and asks again every second, for at most 40 seconds;
- through the door a second controller drives, `Door`: 0.05 m/s, 0.20 m look ahead, no collision check of its own (cells of 2.5 cm see obstacles that are not there). `door_path` names it on `/homemy/door_path/controller`;
- a jump of the measured line by more than 1 cm counts at once: the robot slipped on the threshold. Back to the line it goes over 0.50 m, because between the posts there is no room to turn;
- behind the posts, where blind sectors hide them, it measures on along the open leaf, compared with a picture of it taken from in front. The position alone drifts there by 1 to 2 cm, and an earlier version got stuck beside the leaf;
- behind the posts and before them it keeps up to 5 cm away from the leaf, in a gentle bend.

### When the position on the map leaps (2026-12-24)

The localization corrects the position every few centimetres. At narrow doors it moved the robot against the door by more than 2 cm in 141 of 4611 seconds and by more than 6 cm in 2 (68 recorded drives), always in front of the door. Then it moved it by 6.4 cm between the posts of the bathroom door. The door was looked for where it had been on the map, at most 6 cm around it, and never found again. So the usual margins held, the L2 stopped the robot for the posts and remembered them for 60 s, nothing led back without a fresh measurement, and a new mission from there counted as blocked.

A correction moves the robot on the map, not in the door. Therefore:

- what has been measured goes along with the robot, up to 12 cm and 12 degrees at once. After more than that it was somewhere else than it thought;
- not while the wheels have spun: then they told a way that it never went, and the correction puts that right;
- between two answers only the wheels say how far it has come. The margin for the motion gate stays, and near a narrow door the controller gets its path in the frame of the odometry (`odom`). `/homemy/door_path/path` shows it on the map as before;
- the way beyond the door is that of the map: it is worked out anew as soon as the path has moved by more than 0.7 cm.

Two more things ended missions after such a leap, both in the planner. It only knows the map, where a 0.68 m door is 0.63 m wide and its circle needs 0.54 m:

- **between the posts** the robot may stand on the map where the circle does not fit. The planner took its own place for occupied, and the mission stopped in the door. While `Through`, `Over` or `Back` drives, the path is not planned again;
- **in the room behind** the posts were on the costmap twice, 6 cm apart, or the position itself was still off. Both close the door, and a robot at rest never puts either right. When the planner finds no way, the mission manager asks the localization to look again before the next attempt: it matches the scan with the map at rest, then empties the costmap (`/homemy/localization/look_again`).

The circle itself was at the edge: 0.27 m are exactly 9 cells of 3 cm, and the ninth still counts as too near. On a second map of the same home the door is only 0.60 m wide; there 3 cm closed it. With 0.26 m every one of 13 recorded failures has a way. The planner then also lets gaps of 0.51 m on the map through, too narrow for the robot; `door_path` now knows those as doors as well (`map_error` 0.13 instead of 0.08 m), measures them and stops in front.

With 3 cm all round HomeMy does not fit through 0.68 m; it stopped in front of the posts. **Owner decision, 2026-12-23:** at the sides it may come within 1 cm, in the narrowest doors within 0.5 cm. This holds only on the measured line, at 0.05 m/s, and for the sides; ahead and behind 3 cm stay (`contracts/ros/motion-gate.md`).

Not selected: stopping at a point in front of the door as Amadeus does it. HomeMy's widest part, the arms, follows behind the axle, so the robot is already centred when they reach the door.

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

Real software in the second home, two doors of 0.68 m and three of 0.78 m, every leaf open, thresholds of 4 mm. **The motion gate kept 1 cm instead of 3, only for this trial in the simulation:**

| | |
| --- | --- |
| Rooms | 7 of 7, 32 m; two needed a second attempt: once the motion gate stopped him beside a leaf, once the planner saw a door closed for a moment |
| Doors on the way | 12 of 12, 8 of them 0.68 m |
| Beside the middle of the opening | 0.5 cm on average; at worst 0.6 cm at 0.68 m, 2.2 cm at 0.78 m |
| Closest to anything | 2 cm |

With 3 cm all round the same mission ends in front of the first of these doors: exactly in the middle, stopped by the motion gate.

Calculated for the two narrow doors (`tools/fahrsimulation/wegprobe.py`, position drifting by about 1 cm in 10 s):

| Margin of the motion gate | Clear width | Drives that arrived |
| --- | --- | --- |
| 3 cm all round | 0.68 m | 0 of 9 |
| 3 cm all round | 0.71 m | 11 of 12, half of them at the first attempt |
| 3 cm all round | 0.73 and 0.75 m | 12 of 12 |
| 1 cm to the sides, 3 cm ahead | 0.68 m | 14 of 14 |
| the same, slipping by about 1 cm and 1 degree on every threshold | 0.68 m | 23 of 32 |

No drive touched anything; those that did not arrive were stopped by the motion gate.

The measurement alone, 2700 views of doors with and without an open leaf from up to 1 m in front:

| 95 % of the errors stay below | wall on both sides (before) | everything square to the wall (now) |
| --- | --- | --- |
| Direction, 0.68 m door with leaf | 8.3 degrees (worst 13) | 0.6 degrees (worst 0.9) |
| Direction, wider doors | 6.4 degrees (worst 10) | 0.6 degrees (worst 2.2) |
| Middle, 0.68 m door with leaf | 1.2 cm | 0.4 cm |

Behind the posts a blind sector can hide an edge. Then the opening looks wider than before, and the measurement is not used.

## Impact

`homemy_navigation`: node `door_path`, behavior tree, planner list. New topics `/homemy/door_path/path` and `/homemy/door_path/status_json`. If the node is missing from the start, the behavior tree does not start and no mission drives. If it dies on the way, the robot goes on with the planner's path (tried: killed during a drive, goal reached).

## Validation

`test_door_path.py`, `test_door_path_node.py`, `test_nav2_profile.py`; the end-to-end test; `tools/fahrsimulation/tueren.py` names the offset for every door of a recorded drive.

On the robot: compare `beside_map_cm` in the status with a tape measure at two doors, with motors off, before the first drive through a door.

## Risks and Rollback

**Thresholds stop the casters.** In the simulation HomeMy stood exactly in the middle of a 0.68 m door with spinning wheels: at 0.05 m/s its casters (30 mm, 8 mm trail in the CAD) climb 5 mm in 14 of 16 cases, at 6 mm they turn sideways at the edge. With 16 mm of trail the same wheels climb both, and carpets of 10 mm (`2026-12-23-casters-need-more-trail.md`). While the wheels spin, the position runs away by 20 cm; since the evening of 2026-12-23 the robot notices it and goes back (`2026-12-23-door-handles-and-backing-up.md`). Measure the thresholds before the first drive through a door.

The LiDAR sees a door 0.16 m above the floor. The arms pass it at 0.35 to 1.12 m: a leaf or a frame that is not vertical, or a robot that tilts on a threshold, costs up to 1 cm there. The second LiDAR (Unitree L2) sees that height.

The door leaves in the simulation stand open at 90 degrees. A curtain or a cupboard beside the door is not tried. A door leaf that narrows the opening by more than 12 cm makes the measurement unbelievable, and the planner's path stays. Rollback: in `navigate_to_pose_no_recovery.xml` give `FollowPath` the planner's `{path}` again.
