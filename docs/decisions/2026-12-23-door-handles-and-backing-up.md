# Door Handles, Slipping on Thresholds, and Going Back in a Door

Status: owner decisions of 2026-12-23; works in the 3D simulation, never run on the robot. Needs the Unitree L2 (`use_l2:=true`).

## Context

The doors of a home open to 90 degrees and no further. Their handle sits near the free edge of the leaf, so it comes 0.6 m behind the wall (or 0.6 m in front of it, depending on the side), stands 5 to 6 cm out into the way, and is 1.05 m high: exactly where the hanging arms are widest, 0.31 m from the middle. In a 0.68 m door HomeMy has 3 cm on each side. Driving straight on, an arm hits the handle.

The small LiDAR looks past below it. The Unitree L2 sees it with 2 to 7 points per cloud.

A second trouble showed up on the way: when HomeMy rolls over a 4 mm threshold at an angle, its casters reach the edge one after the other. The first one lifts the rigid chassis, a drive wheel loses the floor, and the robot ends up straight again. Its wheels say that it has turned by 10 degrees, and the position believes them. In one of about ten crossings a caster turned sideways at the edge and the robot stood with spinning wheels.

## Owner Decisions

- The doors are 0.68 m wide, the robot may evade the handle to the side.
- Stuck in a door, HomeMy may go back up to 30 cm on the way it has just come.
- In a measured door it may come within 1 cm at the sides, in the narrowest within 0.5 cm (`2026-12-23-doors-measured-by-lidar.md`).

## Decision

**Seeing the handle.** The L2 filter publishes `l2/standing_out`: of its obstacles only what stands more than 3 cm out from everything the small LiDAR has seen in the last 3 s. Walls, posts, and leaves come from the small LiDAR, which is more exact. `door_path` counts a handle when it has seen it twice, not within 1 s after turning, and remembers it for the way back through the same door.

**Driving round it** (`door_path.py`, `Jut`, `Lane`). Between the posts HomeMy stays in the middle. From 5 cm behind the wall it moves over in two arcs, 7.5 cm on 0.60 m in a 0.68 m door and 2.5 cm in one of 0.78 m, as far as there is room on the other side. The arms then pass the handle 5 cm away. In front of a door it is the same backwards: the robot must be on that line 0.50 m before the handle. Without room beside the handle it does not try: "blocked".

**After slipping.** The leaf is measured again every second, now also when the position has turned by up to 12 degrees (5 before). The way back to the line begins in the direction in which the robot already drives; before, a path worked out anew every second never got there. Between the posts and beside the leaf the controller `Through` drives, which is `Door` without turning on the spot: there the motion gate allows none. Behind the door the robot goes on for 0.62 m instead of 0.50 before it turns, until its casters are off the threshold.

**Going back** (`WayBack`). When the robot has not moved for 8 s on the line through a door although it should drive, or when its wheels spin there, it goes back on the way it has just come: at 0.05 m/s, 24 to 30 cm, at most three times for each door, and never further back than 30 cm from where it was stuck first. The way comes from the odometry and must not be older than 60 s. The controller `Back` is the only one that may drive backwards, and `min_velocity` of the smoother is -0.05 m/s instead of 0.

**Spinning wheels** (`spin_watch.py`). Every 6 cm of odometry the present scan is compared with the one before: does it fit better to a robot that has moved, or to one that has stood still? Twice in a row "stood still" means that the wheels spin.

### Protection

Every command still passes the governor, the collision monitor, and the stop latch of the L2, and the motion gate.

- The latch allows backwards only on the way it has recorded itself, 30 cm at most.
- The collision monitor gets one more zone, `creep_back`, for up to 0.05 m/s backwards: only what is behind the arms counts, 5 cm behind the base. The old zone for backwards held the robot as soon as a handle was within 5 cm beside an arm, which is where it stops.
- The motion gate keeps 3 cm behind the robot with the small LiDAR.
- In a measured narrow door the L2 guards what stands out, the small LiDAR guards posts and leaf (`src/homemy_l2/PROTECTION.md`).

**When the wheels spin and going back does not help, or anywhere else** (the edge of a carpet), the robot stops and the mission ends with the result `wheels_spin`, which the app shows. Going back is allowed only in doors.

## Evidence

Complete robot software in the 3D simulation, second home, both LiDARs, 35 kg, thresholds of 4 mm, every leaf open at 90 degrees with its handle, margins as released. One round through all rooms:

| | |
| --- | --- |
| Missions | 6 of 6 at the first attempt, 26.5 m in 10 minutes, not one stop |
| Doors | 10 passages, 4 of them 0.68 m wide: 0.3 cm beside the middle on average, 0.6 cm at worst |
| Arm to handle | 2.8 to 4.9 cm at the five handles on its side |

Before this change the robot stopped at the first handle and gave up; without the L2 an arm would have hit it.

Calculated door drives with the tyres, casters, and thresholds of the 3D simulation (`wegprobe.py --physik`):

| | arrived | at the first attempt |
| --- | --- | --- |
| Into and out of kitchen and bathroom (0.68 m) | 22 of 22 | 22 |
| Any room to any other, second home | 3 of 3 | 3 |
| The same, first home (0.80 to 0.90 m, no leaves) | 8 of 8 | 8 |

Nothing was touched. Twice the wheels spun at the threshold, were noticed, and the robot freed itself. With wheels that never slip (the simple model) and a position twice as restless as measured, 20 of 20.

What did not work on the way there, and why it is built like this:

- A path that starts parallel to the line, worked out anew each second: the robot stayed 4 cm behind the bend.
- Turning on the spot between the posts: the motion gate stops it, rightly.
- A handle taken from the average of the views: up to 3 cm too short. The outermost point counts now.
- Turning in the hall while the casters are still on the threshold: they hold the robot, and the wheels slip.

Tests: `test_door_path.py`, `test_door_path_node.py`, `test_spin_watch.py`, `test_nav2_profile.py`, `test_mission_node.py`; in `homemy_l2` `test_obstacles.py`, `test_filter_node.py`, `test_zones.py`.

## Limits

- Nothing of this has run on the robot. The range noise of the L2 (1 cm) is assumed, and a real handle is round and shiny: whether the L2 sees it at 1.5 m has to be tried first, with the motors off.
- The leaf must stand open at about 90 degrees and there must be about 8 cm of free space on the other side of the way, 0.6 m behind the wall.
- The arms send no joint states in this simulation (`l2_arms:=false`). With them the latch looks 3 cm around the arms, which is less than the 5 cm that are planned here.
- Nobody stands behind the robot when it goes back: the small LiDAR sees that at 0.16 m, the L2 does not see the rear.
- 0.5 cm at the sides is where the motion gate stops the robot. The real STL-27L must be measured at 0.3 m before the first narrow door.

## Rollback

- Handle: parameter `evade_handles: false` of `door_path`. The L2 then stops the robot in front of it.
- Going back: parameter `go_back: false` of `door_path`. The robot then stands until the mission gives up, as before. To be safe against any other source, set `min_velocity` of the velocity smoother to `[0.0, 0.0, -0.25]` as well.
- Zone `creep_back`: remove it from `velocity_polygons` in `homemy_l2/config/nav2_l2.yaml`; the old zone `back` takes over.
