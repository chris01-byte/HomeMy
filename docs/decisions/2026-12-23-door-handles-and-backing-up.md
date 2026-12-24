# Door Handles, Slipping on Thresholds, and Going Back in a Door

Status: owner decisions of 2026-12-23; works in the 3D simulation, never run on the robot. Needs the Unitree L2 (`use_l2:=true`).

## Context

The doors of a home open to 90 degrees and no further. Their handle sits near the free edge of the leaf, so it comes 0.6 m behind the wall (or 0.6 m in front of it, depending on the side), stands 5 to 6 cm out into the way, and is 1.05 m high: exactly where the hanging arms are widest, 0.31 m from the middle. In a 0.68 m door HomeMy has 3 cm on each side. Driving straight on, an arm hits the handle.

The small LiDAR looks past below it. The Unitree L2 sees it with 2 to 7 points per cloud.

A second trouble showed up on the way: when HomeMy rolls over a threshold at an angle, its casters reach the edge one after the other. The first one lifts the rigid chassis, and the robot ends up straight again. Its wheels say that it has turned by 10 degrees, and the position believes them. Now and then a caster turns sideways at the edge, and the robot stands with spinning wheels. Why, and what helps: `2026-12-23-casters-need-more-trail.md`.

This happens at the worst place. The casters come to the threshold when the axle is 0.24 m behind the front of a 0.10 m thick wall, and just there the arms leave the posts. If only one wheel stands on a 5 mm threshold, the robot leans by up to 0.7 degrees; at the top of the arms, 1.12 m high, that is 1.4 cm to the side, half of the room there is.

## Owner Decisions

- The doors are 0.68 m wide, the robot may evade the handle to the side.
- Stuck in a door, HomeMy may go back up to 30 cm on the way it has just come. Later on the same day: also at the edge of a carpet, when its wheels spin.
- In a measured door it may come within 1 cm at the sides, in the narrowest within 0.5 cm (`2026-12-23-doors-measured-by-lidar.md`).

## Decision

**Seeing the handle.** The L2 filter publishes `l2/standing_out`: of its obstacles only what stands more than 3 cm out from everything the small LiDAR has seen in the last 3 s. Walls, posts, and leaves come from the small LiDAR, which is more exact. `door_path` counts a handle when it has seen it twice, not within 1 s after turning, and remembers it for the way back through the same door. In front of a door narrower than 0.83 m, where a handle can be in the way, the robot therefore waits until the L2 has looked through it twice, usually for 2 to 3 s ("not looked beside"). Coming along the hall it stops in front of the middle of the door, where it has the most room to turn, faces the door, and stands still; from there it drives straight in. Without that rule it once met the handle of a 0.78 m door unprepared: it stopped 4 cm before it, and the mission was over.

**Driving round it** (`door_path.py`, `Jut`, `Lane`). Between the posts HomeMy stays in the middle. From 5 cm behind the wall it moves over in two arcs, 7.5 cm on 0.60 m in a 0.68 m door and 2.5 cm in one of 0.78 m, as far as there is room on the other side. The arms then pass the handle 5 cm away. In front of a door it is the same backwards: the robot must be on that line 0.50 m before the handle. Without room beside the handle it does not try: "blocked".

**After slipping.** The leaf is measured again every second, now also when the position has turned by up to 12 degrees (5 before). The way back to the line begins in the direction in which the robot already drives; before, a path worked out anew every second never got there. Between the posts and beside the leaf the controller `Through` drives, which is `Door` without turning on the spot, because there the motion gate allows none, and with a shorter look ahead (0.14 m): straight again behind the threshold, the robot has 0.25 m left to move aside before the handle. From where it stands then, the path leads over in one gentle S, never steeper than 18 degrees and only as far as that allows (`to_the_side`). For that the released side margin holds everywhere between the middle of the door and the line round the handle, and there up to 20 degrees askew instead of 10. Behind the door the robot goes on for 0.62 m instead of 0.50 before it turns, until its casters are off the threshold.

**Letting go over the threshold.** While the casters may be on a threshold, from 0.19 m behind the front of the wall to 0.27 m behind its back, the robot does not steer (controller `Over`, a path straight ahead). Whoever steers against the first caster jams the second one. Both faces of the wall are measured, because the depth on the map was wrong by up to 6 cm; that also tells how deep the robot really is when its wheels have slipped.

**Going back** (`WayBack`). When the robot has not moved for 8 s on the line through a door although it should drive, or when its wheels spin there, it goes back on the way it has just come: at 0.05 m/s, up to 30 cm, at most three times for each door, and never further back than 30 cm from where it was stuck first. That way is where the LiDAR has seen the robot between the posts, not what the wheels remember, and it must not be older than 60 s. Stuck at the threshold, the arms are still beside the posts, and it goes back all the way. Once they have left the posts, it goes back only so far that they do not come in between them again, and once the casters are over the threshold, only so far that they do not come onto it again. It starts only from a fresh measurement. The controller `Back` is the only one that may drive backwards, and `min_velocity` of the smoother is -0.05 m/s instead of 0.

**Spinning wheels** (`spin_watch.py`). Every 6 cm of odometry the present scan is compared with the one before: does it fit better to a robot that has moved, or to one that has stood still? Twice in a row "stood still" means that the wheels spin, or once, if the localization has just lost its trust.

**At the edge of a carpet**, or anywhere else away from doors, the robot goes back only when its wheels spin. When it merely stands, somebody may be in front of it, and it waits. Where it came from is then what the localization says. That needs one step more: with spinning wheels the position runs on without the robot, is trusted no longer, and the motion gate closes, so in the first try it went back 0 cm. But the robot still stands where it was when they began. `door_path` tells since when (`/homemy/door_path/wheels_spin_since`); `localization_manager` takes the last trusted pose from before, waits until the robot is at rest, and matches the scan to the map around that place (12 cm, 14 degrees, 0.1 s). About 3 s later the gate is open again, with the right position. The search of the whole map, which did that before, takes 13 to 20 s.

### Protection

Every command still passes the governor, the collision monitor, and the stop latch of the L2, and the motion gate.

- The latch allows backwards only on the way the robot has just come, 30 cm at most. It drove its own last commands backwards for that, whatever the controller steered. While `door_path` goes back on the way it has measured, and says so five times a second (`/homemy/door_path/steers_back`), the command steers, and the wheels count how far it has gone (`src/homemy_l2/PROTECTION.md`). Without that word everything is as before.
- `door_path` ends the way back when the robot is more than 3 cm beside its own way or 10 degrees more askew than when it began. In doors it was 1.6 cm at most, and mostly below 6 degrees. Behind and beside the arms no sensor sees everything, so the robot must not leave the way it came.
- The collision monitor gets one more zone, `creep_back`, for up to 0.05 m/s backwards: only what is behind the arms counts, 5 cm behind the base. The old zone for backwards held the robot as soon as a handle was within 5 cm beside an arm, which is where it stops.
- Its slowest zone forwards, `creep` (up to 0.05 m/s), has the shape of the robot now: as wide as the arms only as far ahead as the arms can come, in front of that as wide as the base. Before, a handle stopped the robot while its arms were still 20 cm away from it.
- The motion gate keeps 3 cm behind the robot with the small LiDAR.
- In a measured narrow door the L2 guards what stands out, the small LiDAR guards posts and leaf (`src/homemy_l2/PROTECTION.md`).

**When going back does not help**, three times at the same place, the robot stops and the mission ends with the result `wheels_spin`, which the app shows.

## Evidence

Complete robot software in the 3D simulation, second home, both LiDARs, 35 kg, thresholds of 5 mm, a soft carpet of 10 mm in the living room, every leaf open at 90 degrees with its handle, margins as released, casters with 16 mm of trail. One round through all six rooms:

| | |
| --- | --- |
| Missions | 6 of 6 at the first attempt, 26.7 m in 11 minutes, no stop of a protection, no going back |
| Doors | 10 passages, 4 of them 0.68 m wide: 0.3 cm beside the middle on average, 0.5 cm at worst |
| Closest to anything, handles included | 1.9 cm |

The four rounds before it, with the last details still missing, also reached 6 of 6 each. The first of them came within 0.45 cm of a post and once needed to go back 24 cm, after which it went on; the second lost 25 s turning beside the wall of the hall; the last two were like this one. An earlier round with thresholds of 4 mm and the casters of the CAD: 6 of 6.

Before this change the robot stopped at the first handle and gave up; without the L2 an arm would have hit it.

Calculated door drives with the tyres, casters, and thresholds of the 3D simulation (`wegprobe.py --physik`), into and out of kitchen and bathroom through doors of 0.68 m:

| Threshold | Casters | before | now |
| --- | --- | --- | --- |
| 5 mm | as in the CAD | 19 of 33 | 79 of 81 |
| 5 mm | 30 mm with 16 mm trail | not tried | 97 of 98 |

Nothing was touched in the drives of the last column, not even by a leaning arm. "Before" is the software of 17:00 on this day. The one failure with the longer trail: the robot started in the bathroom 10 cm beside its line and 0.2 m in front of the handle. That is too close to move aside; it stopped 2 cm in front of the handle, went back 10 cm three times, which was all the way it had come, and gave up.

**Correction.** An earlier version of this document named 22 of 22 and 8 of 8 drives. In that calculation the physical robot stood 9 cm behind the one whose sensors were calculated, and it did not count what a leaning arm touches. Both are repaired; the drives with the complete robot software were never affected.

What did not work on the way there, and why it is built like this:

- A path that starts parallel to the line, worked out anew each second: the robot stayed 4 cm behind the bend.
- Turning on the spot between the posts: the motion gate stops it, rightly.
- A handle taken from the average of the views: up to 3 cm too short. The outermost point counts now.
- Turning in the hall while the casters are still on the threshold: they hold the robot, and the wheels slip.
- Driving the last commands backwards, as the stop latch of the L2 did: at the edge of a carpet the wheels had spun, and some of these commands had never moved the robot. On the way back it turned by 31 degrees and touched an open door with one arm. Two smaller faults added to that: the remembered way was turned along when the localization put the heading right by 9 degrees, and near its end the path pointed from the robot to the end instead of along the way. Only the complete software showed it, with casters that catch.
- Counting the way back in commands: the latch comes before the motion gate, which was still shut, so half of the 30 cm were used up before the robot moved. Beside the leaf of a narrow door it even used up its whole way while it wanted to look again, and then asked for a person. Now the wheels count, and the way back that `door_path` has measured serves for looking again as well.
- Giving up when it had not moved for 3 s since it wanted to go back: the gate opens only after 3 to 4 s, and it gave up after 4 cm.
- Going back on the way that the wheels remember: they had reported 15 to 21 degrees that never happened. The robot went back up to 25 degrees askew, with an arm against the post.
- Going back 26 cm when it stands in front of the handle with 1 cm too little room: the casters rolled back onto the threshold, it turned the robot by up to 20 degrees, and the next try ended at the same place. Going back only to behind the threshold, the second try gets further to the side than the first, because it begins on the way over. It gave up there in 3 of 126 drives before, in none of 179 since.
- Passing the door on one slanting line instead of two arcs: no better over the threshold, and nearer to the posts.
- Back to the line behind the threshold as everywhere else: the robot turned by 28 degrees within 3 s, lost the released margin, and stood fast between leaf and handle. The calculation had not shown it, the complete software did.
- Waiting for the L2 at a place in front of the door: it turned to and fro on the spot, and while it turns, the L2 does not count. Now it stands where it is and faces the door.
- A detour to a new start when the robot stands close to the door and beside the line: it kept changing its mind. The right shape of the zone `creep` made it unnecessary.

Tests: `test_door_path.py`, `test_door_path_node.py`, `test_spin_watch.py`, `test_nav2_profile.py`, `test_mission_node.py`; in `homemy_l2` `test_obstacles.py`, `test_filter_node.py`, `test_zones.py`.

## Limits

- Nothing of this has run on the robot. The range noise of the L2 (1 cm) is assumed, and a real handle is round and shiny: whether the L2 sees it at 1.5 m has to be tried first, with the motors off.
- The leaf must stand open at about 90 degrees and there must be about 8 cm of free space on the other side of the way, 0.6 m behind the wall.
- The arms send no joint states in this simulation (`l2_arms:=false`). With them the latch looks 3 cm around the arms, which is less than the 5 cm that are planned here.
- Nobody stands behind the robot when it goes back: the small LiDAR sees that at 0.16 m, the L2 does not see the rear.
- 0.5 cm at the sides is where the motion gate stops the robot. The real STL-27L must be measured at 0.3 m before the first narrow door.

## Rollback

- Handle: parameter `evade_handles: false` of `door_path`. The L2 then stops the robot in front of it.
- Going back away from doors: parameter `go_back_on_floor: false` of `door_path`.
- Going back in doors: parameter `go_back: false` of `door_path`. The robot then stands until the mission gives up, as before. To be safe against any other source, set `min_velocity` of the velocity smoother to `[0.0, 0.0, -0.25]` as well.
- Zone `creep_back`: remove it from `velocity_polygons` in `homemy_l2/config/nav2_l2.yaml`; the old zone `back` takes over.
