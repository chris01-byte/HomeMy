# Table Approach Contract

Status: proposed; interface agreed on 2026-12-24 between the sessions for the L2 and for navigation. Simulation only, never run on the robot.
Owner: `src/homemy_l2` offers it, `src/homemy_mission` uses it (`go_to_table`, `../api/app-bridge.md`).

## Purpose

Navigation brings the robot near a table. From there it is brought to the place where an arm can work, and away again, by the edge of the table that the Unitree L2 measures. The map plays no part in it. How it drives and why: [table approach](../../docs/knowledge/table-approach.md).

"Table" is every surface from 0.55 to 0.92 m high with a straight edge, also a worktop, a chest, a desk, a board in a shelf or in an open cupboard, and every round or oval table (owner decision of 2026-12-29).

**The edge of a round table** is, here and in all that follows, the straight line that touches it square in front of the robot. The whole table lies behind that line, which is all the arm needs, and the robot stands and goes back as at any other edge.

## Interface

| Name | Type | Meaning |
| --- | --- | --- |
| `/table_approach` | `nav2_msgs/action/DockRobot` | drive to the table and stand square, as far from its edge as the arm needs for this height and this place: 0.28 m at a table, up to 0.43 m at a worktop, and always 0.42 m to put something down; 3 cm closer or 2 cm further at most |
| `/table_leave` | `nav2_msgs/action/UndockRobot` | go back until the robot can turn: 0.68 m, at least 0.60 m. If it knows no table, as after a restart, it first looks for 0.4 to 0.7 s whether an edge is right ahead and closer than 0.50 m, for 3 s at most if no clouds come. Succeeds if there is none; what comes no nearer than 0.25 m to its centre line, or begins behind its own front, only stands beside it. An edge that it finds so may still be no table, and never holds up an order for good, see [below](#a-table-that-it-does-not-know). Once it has succeeded the table is forgotten |
| `/table_approach/state` | `std_msgs/String`, latched | what it is doing, in words; from the first stop on also how far from the edge it wants to stand: `creeps to the table: shall stand 28 cm from it` |
| `/table_approach/surface` | `geometry_msgs/PoseStamped` in `odom`, latched | the surface at which the robot stands or that it has left last: a point of its edge, z its measured height. Empty frame: none. `l2/table_edge` then measures only this one, so that in a shelf the arm gets the same board |
| `/l2/table_edge` | `geometry_msgs/PoseWithCovarianceStamped` in `base_footprint`, while somebody listens | the edge ahead, for the arm (`flaeche/kante`): x points into the table. The position is the point of the edge that is known best, in the middle of what is seen of it, so it may lie up to 0.8 m beside the robot's centre line (y), and the covariance holds for this point. At a round table it is always turned by 0, and the position is the point where the table comes nearest. At the table to which the robot has driven only that edge counts |
| `/l2/table_space` | `geometry_msgs/PolygonStamped` in `base_footprint`, while the robot stands there and somebody listens | how much room the arms have beside the robot, see below; the arm's `flaeche/platz` |
| `/l2/table_space/state` | `std_msgs/String`, the same | `ok`, `ok, but somebody has stepped beside the robot`, or why nothing is said about the room |
| `/table_approach/steers` | `std_msgs/Bool`, 20 Hz with every command, silent otherwise | for the motion gate: always true. It steers by the edge and the wheels, the place was converted at the start, so on its way there and back it needs no trusted position on the map. Older than 0.3 s it says nothing |
| `/table_approach/right_ahead` | `std_msgs/Bool`, 20 Hz while it goes back | for the stop latch: a table stands right ahead, so the robot has come straight |

Goal of `/table_approach`:

| Field | Value |
| --- | --- |
| `dock_pose` | the place on the table, in any frame that TF knows, converted once, at the start. x and y: where the object is. z: how high the **surface** is on which it stands, above the floor, right to 5 cm, not the height of the object. In a shelf or cupboard this says which board, and it has to be there. 0: nobody knows it, then the surface that shows best counts |
| `dock_type` | the arm that shall reach it, `rechts` or `links`, as the arms are called everywhere else; empty: the place shall lie straight ahead of the robot. `rechts abstellen` or `links abstellen`: that arm holds something and shall put it down there |
| `use_dock_id`, `navigate_to_staging_pose` | `false`, the default of both is `true` |

Goal of `/table_leave`: `max_undocking_time` is kept. While somebody stands behind the robot it waits, so give it 60 s or more; the default is 30 s.

**Where it stands along the edge:** so that the object lies 5 cm outward of the arm's shoulder. If something stands less than 63 cm beside the robot's centre on that side, or 68 cm to put something down, in front of the edge, such as an open cupboard door, a wall, or a fridge that stands out, the robot stands up to 15 cm further away from it, as far as there are 36 cm beside its centre on the other side. The object then lies up to 20 cm outward.

**To put something down** the robot stands 0.42 m from every edge, 0.39 to 0.44 m, before surfaces from 0.60 to 0.92 m (agreed with the arm session on 2026-12-29, its `standplatz.abstellen`): what the arm carries reaches 0.30 m ahead of the robot's middle, and the arm has to lift it in front of the edge. The place is a wish. However deep behind the edge it lies, the robot stands in front of it, and the arm decides whether a free place near it will do (`umkreis` in its order). It has to be the arm's own rule: without the arm's package, or with one that is too old for this, such a goal is refused with 902.

**From which side at a round table:** where it only has to turn and then goes straight on, for whoever has sent it to its start knows that there is room. The arm asks for two things there. The object must not lie further behind the edge than it reaches. And seen in the direction in which the robot stands, the middle of the table may lie at most 25 degrees outward of the object, to the right with the right arm, and 40 degrees inward: further out the edge goes back just where the hand has to pass, and the arm sees nothing there and does not move. If one of the two fails, the robot goes around the table until both hold. It keeps 0.65 m from the edge meanwhile, and goes back first by up to 0.60 m if it needs more room. With the other arm outward is the other side, so where one arm sees badly the other sees well.

If something stands in front of the edge in the best direction, such as a chair, it looks up to 48 degrees further to both sides for one in which nothing does, first among those that suit the arm.

To put something down there the place may lie 5 cm deeper than the arm reaches before the robot goes around for it.

**The same order again at a round table** means that the arm did not get the object. If it comes within 10 minutes of the last arrival, for a place at most 0.30 m from that one, the robot goes to where the middle of the table lies behind the object, to within 5 degrees. It may have driven elsewhere meanwhile, but after a push by hand it has forgotten the last one.

**How far from the edge:** as the arm's rule says. If something holds it a little too early, such as a shoe on the floor or the handle of a closed door beside the board, and by the same rule the arm reaches the place from there as well, it stays there. Without the arm's package there is no such rule: more than 2 cm too early it gives up after 60 s.

Both results have `success`, `error_code`, and the reason in `error_msg`:

| `error_code` | Meaning |
| --- | --- |
| 902 | the goal is not valid, for example an unknown arm or frame, or the arm's package cannot put anything down |
| 904 | no edge to work at: none, none at the height that was named, lower than 0.55 m, or higher than 0.92 m. If the height in the goal already lies outside, it says so at once |
| 905 | not arrived: something stays in the way, the L2 or the position stays away, somebody else steers, the order has ended |
| 906 | the arm cannot reach the place: it lies more than 9 cm beyond what the arm reaches behind this edge (never the reason when it shall put something down), or more than 20 cm in front of it, or the arm cannot work at the height that was measured. The robot then stands at its first stop, 0.50 m before the edge. Another place, or another side of the table, may do; the same order again will not |
| 907 | something stands in front of the edge, such as a chair: at a straight edge more than 12 cm, at a round table more than 5 cm, and there in every direction from which the arm would reach the object. The number is not one of `DockRobot`. As soon as it is gone the same order works |

Feedback of `/table_approach`, once per second and on every change: `state` 2 looks and measures, 3 drives, 5 goes back to try again.

A goal is refused while another one is running, and while no order is active.

## Rules for the Caller

1. **Start** 0.85 to 1.30 m before the edge, measured from the middle of the robot (`base_footprint`) as all distances here, better from 1.05 m on, so that the arm learns how much room is behind its shoulders (below), and up to 25 cm beside the line, turned in any direction: it turns to the place by itself. 0.65 m is enough if it stands less than 10 cm beside the line. To put something down 0.85 m will do for all. In the simulation Nav2 reported its arrival up to 73 degrees askew. Before a round table every place at that distance will do from which the object lies in front of the table's middle, up to about 50 degrees to the side; best is right in front of the object.
2. **`/homemy/mission/drive_active` stays true** while one of the actions runs, and becomes false while the arm works. When it becomes false, or nobody says anything for 1.5 s, the action ends and does not come back: the order has ended, for example by an [emergency stop](../../docs/decisions/2026-12-24-after-an-emergency-stop.md).
3. **No Nav2 goal runs meanwhile.** If somebody else steers at the same time, the action ends.
4. **Before every other drive, and before another approach, call `/table_leave`**, also after an approach that failed or was canceled. Turning at the table would touch it.
5. **The arm** hangs or stands in "camera front" on the way in. On the way back it hangs, stands in "carry at the table", or keeps still as it has lifted the object, at least 4 cm above the surface; above 0.79 m only that, for in the other pose the gripper would be inside the worktop. It keeps still until `/table_leave` has succeeded. **Success of `/table_approach` means that the way back is straight, up to at least 0.60 m before the edge:** the object moves aside by less than 1 cm (calculated). Where the way turns, `/table_leave` has succeeded. If there is no more room behind the robot, `/table_leave` succeeds from 0.60 m on; what the arm holds may then still be above the surface, so before it moves to "carry" it checks the distance in `l2/table_edge`. Whoever calls makes sure of all this.
6. **If the arm then sees the object somewhere else than reported** and cannot reach it from there (`nicht_erreichbar` or `zugestellt` in its `arm/griff`): `/table_leave`, and `/table_approach` once more with the place that it has measured. The arm names it in the field `ort`, in `base_footprint`; its `z` is the height of the surface, as here. That is right only while the robot stands there, so convert it before `/table_leave`, for example to `odom`. The robot chooses its distance anew, and at a round table its direction (above). This should be rare: calculated for a place that is known to 5 cm, the first distance fits in 94 to 99 of 100 cases. **`zu_kurz_angefahren` is another matter** (the arm since 992cbab, 2027-01-01): it has touched nothing and nothing is in its way, but nobody has looked 0.5 m behind its shoulder. Another place to stand does not help, a longer way does: `/table_leave`, back to a start 1.05 m before the edge, 1.15 to 1.20 m before a worktop, [at most 4 degrees askew](../../docs/decisions/2027-01-01-where-a-table-approach-begins.md), and from there once more. The arm names `ort` then as well. `homemy_mission` drives to the start of its order again by itself, at most twice.
7. **Ask again if nothing is heard.** After a crash the program comes back without the goal and cannot say so. Asked for the result once more, it answers with `STATUS_UNKNOWN`. `homemy_mission` asks after 5 s without a word, then calls `/table_leave` and starts over, once per order.

## Room Beside the Robot

In front of a table the arm swings up to 45 cm outwards, and it has no eyes for what stands there. `/l2/table_space` tells it (agreed with the arm session on 2026-12-27, arm repository, `contracts/flaeche.md`):

- **Four corners of a rectangle.** Up to there it is free, from 0.40 to 1.45 m above the floor: to the left, to the right, ahead to the edge, and back to 0.5 m behind the shoulders, for the robot draws the elbow of the grasping arm through there when it drives back. 0.80 m beside the robot's centre is as far as it looks and means "at least so much".
- **Free is only what the L2 has looked through.** What lies beside the shoulders and behind them it has seen on the way there. For all 0.5 m the approach has to begin about 0.77 m further away than the robot will stand: 1.05 m before a table, 1.15 to 1.20 m before a worktop. From closer the rear corners are nearer by as much, 0.22 m from a start at 0.75 m. The next try after `/table_leave` begins 0.68 m before the edge; it still knows what the last one has shown, if it begins within 2 minutes and the robot has not been anywhere else. If too little was seen, nothing is sent, never a guess. `/l2/table_space/state` says why. **It comes again by itself:** if nothing would be sent, or less than 10 cm behind the shoulders, `/table_approach` goes back once by 0.45 m, as far as it can, and comes from there, before it says that it has arrived. That takes some 20 s.
- **What the hand carries is no obstacle,** as long as the arm says that it holds something (`arm/griff`), and rays that graze it do not count. It hides little: with a 30 cm bottle in the hand the L2 has seen 20 cm behind the shoulders on a way from 0.85 m, and 40 cm on one from 1.05 m.
- **The stamp** is that of the last cloud. Ahead of the shoulders it goes on looking, and the rectangle shrinks when something comes. Ask while the arms hang; an arm in front hides what stands beside it.
- **Whoever steps beside or behind the robot after it has come is seen by the small LiDAR in the base:** his legs, 16 cm above the floor, where nothing stood on the way there. Beside the robot the rectangle then ends 20 cm before them. If he stands behind the shoulders, and too near for the arm, it reaches back less far instead. As soon as he goes away it is whole again. This goes on as long as somebody listens, also while an arm works, so an arm that keeps listening hears of him within half a second. Without a present scan nothing is sent. The state then begins with `ok, but`, and that stays so: the arm waits and asks again instead of giving up the grasp (agreed with the arm session, 2026-12-28).
- **What the L2 saw more than 5 minutes ago counts no more,** for somebody may have come since then. If too little is left, nothing is sent any more, and the robot has to leave and come again.
- **Nothing is sent** at a table to which a person has driven the robot, after this program or everything was started again, after `/table_leave`, and when somebody has moved the robot.

It does not see glass, nor what hangs only above 1.45 m. Of what comes after the robot beside or behind its shoulders it sees only what stands on the floor: legs, but not a hand that reaches in from further away. A strut of the base hides a strip 14 degrees wide obliquely behind each shoulder; whoever goes in there is remembered for a minute, but not whoever comes exactly along it from afar. Closed doors beside the board and their handles stand up to 9 cm in front of the edge and are not in it.

## Commands

20 Hz on `cmd_vel_nav_raw`, the input of the velocity smoother that the Nav2 controller uses as well, and only while an action runs. Everything behind it stays as it is: smoother, speed governor, collision monitor, stop latch, and motion gate. The approach only asks for speeds. It opens nothing and has no protection of its own.

It asks for at most 0.12 m/s ahead, 0.05 m/s back, and 0.25 rad/s, the limits of that chain.

## Failure Behavior

| Trouble | What happens |
| --- | --- |
| Something is in the way, or the position is missing | the robot stands, waits up to 60 s, and goes on |
| The L2 is missing | the same for up to 180 s: with a blocked head it restarts itself and may need 120 s to warm up. That time counts as nothing else, and the 10 s for looking go on afterwards |
| The place is missed by too much, or the robot is not square 0.50 m before the edge | goes back and tries again, three attempts, each with the direction of the edge that it has measured close by. Closer than 0.60 m it never turns. Without room behind it, it waits up to 60 s |
| Canceled, order ended, somebody else steers | asks for zero speed and ends |
| The program crashes | it is started again and still knows the table for `/table_leave`; the running goal is lost, and the robot stands |
| Somebody may have moved the robot while its wheels did not count (`localization.md`) | it forgets the table and looks for an edge ahead, as after a restart. An approach goes on: it begins anew, and if it stands at a table it goes back first |
| The whole software is started again at a table | `/table_leave` finds the table by its edge. The stop latch has forgotten the way back and lets the robot go straight back by up to 45 cm (owner decision 2026-12-25), while the small LiDAR sees that it is free |

## A table that it does not know

After a restart of the computer, or when somebody has driven the robot by hand, `/table_leave` goes back from whatever edge it finds
right ahead. Sometimes that is no table at which it stands, only the corner of one, or a chest beside which it had turned. The stop
latch goes back the way that the robot has come, and that may lead along such an edge, no further away from it. So:

- If it gets no further away for 3 s, it looks again from where it stands then. Mostly nothing is right ahead any more, and it succeeds.
- If something behind the robot leaves no more room, the table counts as left from 0.47 m on, enough to turn with hanging arms.
- Closer than that it waits up to 20 s for whoever stands behind the robot. Then it succeeds as well: "can go back no further from what
  may be a table". Navigation looks for another way, and the stop latch still keeps the arms 3 cm away from the edge.
- It does not remember such an edge. The next `/table_leave` looks anew.

A table to which `/table_approach` has driven it stays known, and there nothing of this holds: the arm may still have something over the
surface. If the way back is blocked for 60 s, `/table_leave` fails.

After a restart of the computer it found all of 108 calculated tables, worktops, and round tables at which it stood, but only 23 of 36
shelves and 5 of 36 cupboards with an open door: it does not know then how high the board is. There it succeeds at once although the
robot stands right before the shelf, and only the stop latch keeps the arms away from it.

## Known Limits

- Surfaces above 0.92 m and a chair in front of the place are refused with a reason; choosing another place is the caller's task.
- **Round tables** from 0.6 m wide on, in every calculated case up to 1.5 m. How far away the line is, is known to 1 cm, and where it touches the table to 5 cm. At 0.75 m the arm reaches 26 cm behind the edge, so what stands in the middle of a large round table stays out of reach (906). Chairs beside the place may stay, but not where the robot has to stand itself: it needs 0.40 m to both sides of its centre.
- **To put something down before an open cupboard door** the hand may hide the whole board from where the robot stands. The robot then stands there by its wheels, but `/l2/table_edge` says nothing or is not exact enough, and the arm does not move: so in 5 of 30 calculated cupboards, and in 1 of 30 shelves without a door. At tables, worktops, and round tables that never happened.
- The distance comes from the arm's own rule, `roboterarm_planning/standplatz.py`, bound in at a fixed version with [`integration/arm`](../../integration/arm/README.md). Without that package it is always 0.28 m, nothing above 0.79 m is accepted, and nobody checks whether the arm reaches the place.
- From 1 m away the L2 sees only the front of a worktop, not its top. So it drives up to 0.50 m before anything whose front ends at a table's height, such as the back of a chair or a sofa, and refuses it only there. If the height is named, an open front is enough from afar: above that height nothing may close it.
- **In a shelf** the board needs at least 20 cm of its front that are not hidden by things flush with it, and the next board at least 26 cm away. A height that is wrong by more than 7 cm finds nothing, or another board.
- Closed doors beside the board stand 2 to 4 cm in front of its edge, their handles up to 7 cm. They are no obstacle here, and nobody tells the arm about them: it takes the last 9 cm before the edge for occupied until its wrist camera has seen them free (arm repository 15714af, `contracts/flaeche.md`, rule 4). `/l2/table_space` leaves out just as much (`STANDS_OUT` in `space.py`).
- The approach and the way back need no position on the map: the motion gate stays open without one while they steer (`/table_approach/steers`). The way before and after that needs one. In front of an open cupboard, which the map knows only closed, it stays trusted ([`localization.md`](localization.md#trusted)).
- On the way back the stop latch follows the way that the robot has come. `/table_approach` ends with 0.7 m straight ahead, so `/table_leave` goes straight back. If a person has driven the robot there by hand along a curve, it goes back along that curve.
- After a restart, or when a person has driven the robot to a table by hand, it leaves only while the small LiDAR sees the rear. That sees one height, 0.16 m: lower things and an open drawer behind the robot are touched at 5 cm/s.

## Validation

See `src/homemy_l2/README.md`, "Table approach". Nothing has been checked on the robot.

## Rollback

`table_approach:=false` in `l2.launch.py`. Nobody else depends on it.
