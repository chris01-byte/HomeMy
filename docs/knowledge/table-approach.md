# Table approach

Source: simulation in `chris01-byte/roboterarm-robstride` and in `tools/lidar_study/`, with the lift at the top. "Table" stands for every surface with a straight edge, also a worktop, a chest, or a board in a shelf, and for [round tables](#at-a-round-table).

## Where the robot must stand

The higher the surface, the further away: beside a worktop the shoulder is only 15 cm above it, and what lies close would be at the elbow. The arm's rule `roboterarm_planning/standplatz.py` gives the distance for every height and depth (arm repository, b21ab3f, 2026-12-26). It is bound in with [`integration/arm`](../../integration/arm/README.md) and not copied; this is only an extract:

| Height of the surface | Shoulder (J1 axis) to edge | graspable behind the edge |
| --- | --- | --- |
| 0.55 m | 0.28 m | up to 16 cm |
| 0.60 and 0.65 m | 0.28 m | up to 20 and 24 cm |
| 0.70 and 0.75 m | 0.28 m | up to 28 cm |
| 0.80 m | 0.31 m | up to 28 cm |
| 0.85 m | 0.40 m, for what lies further behind 0.37 and 0.28 m | up to 28 cm |
| 0.88 and 0.91 m | 0.43 m, for what lies further behind 0.40 and 0.31 m | up to 24 cm |
| 0.92 m | 0.43 m, for what lies further behind 0.40 m | up to 20 cm |

The robot may stand 3 cm closer or 2 cm further away than that. The arm reaches 10 cm to each side of the middle of its grasp region, 15 cm outward to 5 cm inward of its shoulder.

At a table of 0.75 m:

| Fact | Value |
| --- | --- |
| Shoulder (J1 axis) to table edge | 0.25 to 0.30 m |
| At 0.20 m | the "bereit" pose already hits the edge |
| Tower front to table edge | then 0.11 to 0.16 m |
| Tested grasp region, one arm, from 0.28 m | 5 to 25 cm behind the edge, 0.25 m outward to 0.15 m inward of that arm's shoulder; within 10 cm of the middle of that up to 29 cm |
| The same at lower tables | up to 21 cm behind the edge at 0.65 m height, 19 cm at 0.60 m, 15 cm at 0.55 m; near the middle 4 cm more. From 0.30 m 2 cm less |
| Grasps from where the robot stopped | 40 calculated arrivals: the object was always in view, 120 of 120 grasps planned, three driven with contact physics (arm repository, 11951b8, 2026-12-25) |
| Grasp map at the test table | 21 to 22 of 30 places graspable with a side grasp |

The base and the lower bell may pass under the table top. The tower decides the distance.

**To put something down** it is always 0.42 m, at surfaces from 0.60 to 0.92 m, and 0.39 to 0.44 m will do (arm repository, `standplatz.abstellen`, 2026-12-29). What the arm carries from room to room stands ahead of the robot, its front 0.30 m from the robot's middle, and the arm has to lift it in front of the edge. From there it puts it down 5 to 14 cm behind the edge of a table of 0.75 m, from 20 cm outward to 10 cm inward of its shoulder. It needs 40 cm of room outward of the shoulder, more than for a grasp, because it has to look past what it holds, but only 10 cm behind it; 35 cm will do if the L2 has seen 30 cm behind the shoulder (arm repository, `contracts/auftrag.md`, 2026-12-30). So the robot moves away from a wall or an open door for that already when 42 cm beside the shoulder are not free, by 15 cm at most.

## Measuring the edge

The OAK alone cannot measure it at the standing position (see [sensors.md](sensors.md)). The Unitree L2 sees the edge on the whole way in:

1. Find the horizontal plane of the table top in front.
2. In 5 cm strips across, take the front-most points of the top and its edge face.
3. Fit a line through them.

The 95 % error from 1.5 m down to the standing position, in a 0.1 s scan, is ≤ 9.2 mm in distance, ≤ 1.9° in direction and ≤ 1.1 mm in height. Points on the robot itself must be filtered out first, or the tower front looks like an edge. What stands beside or behind the table must not count either: a fridge whose front is in line with the edge, or the wall. Only the longest connected piece of the edge and 0.40 m of top behind it are the table. With free-standing tables this never showed; in the first simulated kitchen the robot gave up in front of the table.

The node `table_edge` in [`src/homemy_l2`](../../src/homemy_l2/README.md) does this with a full head turn. With the real surfaces and the slower head it stays within 3.1 mm, 0.2° and 0.3 mm at the standing position, where six clouds count together (Simulation, 2026-12-27).

## Driving there and back

The program `table_approach` in `src/homemy_l2` steers by the measured edge, through governor, monitor and latch like any other command. How to call it: [contract](../../contracts/ros/table-approach.md). Simulation, 2026-12-24, whole task from the arrival to driving off ([series](../../tools/lidar_study/results/tischanfahrt.md)).

1. Look for the edge towards the reported object, not only straight ahead. If the robot is turned away from it by more than 35°, it turns to it first.
2. Get onto the line through the standing place at up to 0.12 m/s and turn square 0.72 m before the edge. The place puts the object in the middle of the grasp region, 5 cm outward of the shoulder.
3. Go straight on, stop 0.50 m before the edge and measure anew. With this height and depth the arm's rule says how close to go. If the object lies clearly out of its reach, the robot says so here and goes no further.
4. Creep there at 0.05 m/s and measure again.
5. After the grasp straight back to 0.68 m, the arm still in "carry at the table", or as it lifted the object. Then "carry", then turn.

| Rule | Why |
| --- | --- |
| The arm hangs, or stands in "camera front", until the robot stands at the table. | In "ready" the hand would come too close to the table top and to what stands there: the protection holds the robot at 0.33 to 0.41 m. |
| Square at 0.72 m, and no turn after that. | The robot goes back exactly the way that it has come, and the arm may hold the object still over the surface until 0.68 m. When the robot turned square only at 0.50 m, by up to 24°, the object moved up to 17 cm aside on the way back, in 5 of 20 calculated approaches more than 12 cm. Now it is less than 1 cm (2026-12-26). The arm makes sure of a straight way back before it grasps. So if the robot is not square at 0.50 m, because the edge looked askew from afar, it goes back and comes again with the direction that it has measured close by; it never turns there. |
| Back to at least 0.60 m before turning, better 0.68 m. | From 0.58 m on it can turn to both sides with an object in "carry". At 0.50 m, the 0.22 m of the arm's rule, only 16° to the other side. |
| Surfaces 0.55 to 0.92 m high. | Owner decision of 2026-12-26, before that up to 0.79 m. Higher the L2, 0.95 m above the floor, sees hardly anything of the top. |
| Far away the front of a worktop is enough, at 0.50 m the top must be seen. | From 1 m the L2 looks along a top of 0.92 m at less than 2 degrees. But it sees how far up the front goes, and the edge of the worktop, some centimetres before the doors. |
| Say no at the first stop if the object lies more than 9 cm beyond the reach. | The camera knows its place to about 5 cm. Before, the robot crept to the edge and only the arm noticed. |
| Start at least 0.75 m before the edge if it is up to 20 cm off, 0.65 m if up to 10 cm. | Closer it has no room to get onto its line. |

If something is in the way or the L2 is missing, it waits up to 60 s and goes on. A chair in front of the place, a wall or a wrong height ends it with a reason; choosing another place is the planner's task.

**Before every order the robot leaves the table at which it stands.** If it knows none, it looks for one. In two homes of others it took what stood beside it for a table right ahead: a chest of nappy boxes 29 cm beside its middle, and the corner of a kitchen table. It measured how far away it was by an edge without end, and its own way back led along that. So it waited three times for a minute, the order failed, and the next one as well, for it remembered that edge (2026-12-29). Now an edge has to come within 25 cm of its middle, it looks again when it gets no further away, and it only remembers tables to which it has driven itself.

## At a round table

Owner decision of 2026-12-29; until then round tables were refused. The arm does not need a straight edge, only a straight line behind which the whole table lies (arm session: 120 of 120 grasps at 40 calculated arrivals, tables 80, 100 and 120 cm wide). So the edge of a round table is the line that touches it square in front of the robot, and everything else stays as at any table.

| Question | Answer |
| --- | --- |
| Is it round? | The circle that holds most of the 5 cm strips against the straight line that does. At round tables the circle holds 1.4 to 3.3 times as many, at straight ones 1.3 times at most. The robot decides while it stands, with six clouds together, and changes its mind on the way only if 24 of 26 clouds say so. |
| How exactly is the line known? | At the standing position, six clouds together: 0.2 cm too far away on average, 0.9 cm at most, even if the nearest point lies 0.65 m beside the robot. That point itself is known to 5 cm sideways, the radius comes out 1 to 3 cm too small. Neither matters to the line. |
| From which side? | From where the robot stands already: it turns and goes straight on. Every direction has such a line, so it need not go sideways, and beside its place chairs may stand. |
| And if the arm does not reach the object from there? | Then it goes around the table, no further than needed. If it is too close to get around, it goes back first. |
| And if the arm cannot see where its hand has to pass? | The same. On its outer side the edge may go back less than on its inner side, for the hand comes from inside: the middle of the table lies at most 25 degrees outward of the object and 40 degrees inward (arm session: beyond 30 degrees outward only 18 of 29 grasps worked). |
| And if the grasp still fails? | The same order again brings it to where the middle of the table lies behind the object. There 119 of 120 grasps worked. |
| And if a chair stands there? | It looks for another direction, up to 48 degrees further to both sides, 0.7 s for each. After 10 s it says that something stands in front of the edge. |
| Why do chairs not confuse it? | The back of a chair is as high as the table, and the table shows behind it. Two of them beside the place looked like a straight edge. But they rise above the table right at their front, and an edge does not. And a table that was once seen round is followed: what little shows of it between chairs has to fit the circle that is known. |

What stands in the middle of a large round table stays out of reach, as at any table: at 0.75 m the arm reaches 26 cm behind the line. An oval table counts as round where its edge looks like a circle of up to 2.5 m.

## In front of a shelf or cupboard

Owner decision of 2026-12-27, [why and what not](../decisions/2026-12-27-shelves-and-cupboards.md). The robot stands as at a table of the same height. What is different:

| Difficulty | What the robot does |
| --- | --- |
| Several boards, one above the other | The order names the height, right to 5 cm. Boards are at least 26 cm apart. |
| Just below the L2 a board shows no top from 1 m away | From afar an open front is enough: rays must go in above the board. A closed door lets none in. |
| Closed doors stand 2 to 4 cm in front of the boards | Strips with a door and strips with a board are told apart. The doors only help with the direction. |
| Right in front its own side hides the board but for 2 to 5 cm | The height comes from the first stop, 0.50 m away. From there on the edge is the front that ends at this height. |
| A door stands open beside the arm | The robot stands up to 15 cm further away from it, the object then lies up to 20 cm outward of the shoulder. It tells the arm how much room there is. |
| The handle of a closed door, or a shoe on the floor, holds it some centimetres too early | It stays there if the arm's rule says that the arm reaches from there as well. |

At the table the L2 sees nothing beside the shoulders and behind them. But it has come straight, and from half a metre further back all of that lay ahead of it. So the room beside the robot comes from the clouds of the way there. Whoever steps beside it after that is seen by the small LiDAR in the base, by his legs: on the way there nothing stood in that place. Then the arm hears of less room, until he goes away again.

## Finding and grasping the object

| Step | Who | Result in simulation |
| --- | --- | --- |
| Report | OAK | position to about 5 cm |
| Search view and closer view | Gemini on the arm | position within 1 mm, width within 2 mm |
| Pre-grasp, open, approach | arm planning | gripper point within 1.25 mm across the jaws |
| Close | gripper, force limit | 20 N per finger, the jaws centre the object by about 0.7 mm |
| Lift 30 mm, carry, put down, release, retreat | arm planning and gripper | 10 of 10 grasps; "nothing grasped" and "lost" detected |

## Carrying at the table

The owner decided on 2026-12-20: after lifting, the arm goes to its own fixed pose "carry at the table" (`tragen_am_tisch`, (−55, 88, 134, 107, 161, 41)°). The rules are in the arm repository's `contracts/gelenke.md`; the pose was computed there in commit `c59fff3`.

| Fact | Value | Source |
| --- | --- | --- |
| Object | upright, grasp point 14 cm above the table top, 0.32 m in front of the J1 axis, 3 cm towards the robot centre | Simulation |
| Clearance | at least 8 cm to the table top with can, cup or box; 3.7 cm to the body and the L2 housing | Simulation |
| Valid while | the table top lies at least 0.26 m below `arm_base_link`: tables up to 0.79 m with the lift at the top | Simulation |
| Switch to "tragen" | after at least 0.22 m straight back; the J1 axis then stands 0.47 m in front of the table edge. HomeMy goes back to 0.60 m or more first, see above | Simulation |

The fixed pose "tragen" (0, 0, 0, 90, 90, 0)° would put the gripper 1 cm below the table top at the standing distance. The arm moves only while the robot stands, so leaving a table starts with going straight back, the object held in front.

Above 0.79 m the gripper would be inside the worktop in "carry at the table". There the arm lifts the object by 8 cm and keeps still until the robot stands 0.68 m from the edge (arm repository, `griffablauf.traegt_am_tisch`). Its next version often does the same at lower tables, 8 or at least 4 cm above them, whenever it has not seen free room for that pose (arm session, 2026-12-26).
