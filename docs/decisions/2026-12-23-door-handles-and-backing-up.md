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

**Seeing the handle.** The L2 filter publishes `l2/standing_out`: of its obstacles only what stands more than 3 cm out from everything the small LiDAR has seen in the last 3 s. Walls, posts, and leaves come from the small LiDAR, which is more exact. `door_path` counts a handle when it has seen it twice, not within 1 s after turning, and remembers it for the way back through the same door, where it counts at once. It stays known as long as the small LiDAR sees the leaf behind it, however often the L2 does not show it. In front of a door narrower than 0.83 m, where a handle can be in the way, the robot therefore waits until the L2 has seen a handle there twice or has looked through it three times without seeing one, usually for 2 to 4 s ("not looked beside"). Coming along the hall it stops in front of the middle of the door, where it has the most room to turn, faces the door, and stands still; from there it drives straight in. Without that rule it once met the handle of a 0.78 m door unprepared: it stopped 4 cm before it, and the mission was over.

**Driving round it** (`door_path.py`, `Jut`, `Lane`). Between the posts HomeMy stays in the middle. From 5 cm behind the wall it moves over in two arcs, 7.5 cm on 0.60 m in a 0.68 m door and 2.5 cm in one of 0.78 m, as far as there is room on the other side. The arms then pass the handle 5 cm away. In front of a door it is the same backwards: the robot must be on that line 0.50 m before the handle. Without room beside the handle it does not try: "blocked".

**What it need not go past (2026-12-25).** Up to 1 m behind the wall everything that only the L2 sees counted as a handle, for an open leaf may be that long. Shoes at the other side of a hall, 0.93 m behind a door, as well: the way had to go straight on past them, and there is the wall. So a door below 0.75 m counted as blocked, for as long as the shoes stood there. Now HomeMy looks first whether it can turn on the spot before it comes to them, with 3 cm to spare (`not_reached`). Then they are an obstacle like any other. Beside a leaf it cannot turn, so a real handle is passed as before. And it turns where the planner's route goes along the hall, half-way between the shoes and the wall behind the robot, and no longer always 0.60 m behind the door (`turns_there`).

**Leaves that stand wide open (2026-12-25).** On a leaf that is open by more than 90 degrees the handle is up to 0.5 m beside the axis of the door. Straight on nothing meets it, so it did not count, and `seen_by_the_l2_alone` leaves out what is less than 8 cm in front of a surface. When HomeMy turned off behind the door, the arm on that side swung back towards it, the L2 held the robot 7 cm away, and nothing told it why: it stood there for good. Now handles up to 0.75 m beside the axis are remembered as well (`juts(..., wide=True)`), if the small LiDAR sees a leaf right behind them. They do not bend the way through the door. Behind it, and wherever the robot turns near them, they are obstacles like any other, also after the route has been planned anew (`_handles_near`). They count as long as the small LiDAR sees the leaf there: somebody may have moved it. The doors behind the robot are still watched. One handle the L2 showed only when the robot had come through; there it turned on the spot, its arm swung towards the handle, and it stood fast for good (1 of 32 calculated drives in the second home, on the way to the rule for [low things](2026-12-25-past-low-things.md)). Where the line through a door is not in use, its handles are obstacles for every turn beside them.

**The wall itself is no handle (2026-12-26).** What stands out counts only from 15 cm beyond either face of the wall. Behind the door that had been counted from the front of the wall, which left 5 cm behind its back. While the position was off by 4 cm on purpose, two looks of the L2 showed the far edge of the kitchen door there. On the way back this "handle" stood 5 cm in front of the wall, the wall counted as the leaf behind it, and so it was never forgotten. The way past it led 2 cm beside the middle of a 68 cm door, the motion gate stopped the robot there, and it tried the same six times in five minutes (GitHub drive "nachbarn" at 350dda2). Two more things changed with it: stuck in the same door for the second time, the robot forgets the handles that it remembers there and lets the L2 look again; and what it knows about a door that it was stuck in now survives the next plan, a second later.

**In front of the door it turns where an arm has the most room (2026-12-26).** On its line the robot stands straight in front of a door, so nobody looked there whether it may turn. After an emergency stop in the bathroom door somebody rolled it back by 40 cm and turned it by 12 degrees (test drive "nothalt"). An arm then stood 1.5 cm beside the handle of the open leaf, and turning on the spot towards its line it passed the handle at 3 mm, in 4 of 12 drives on GitHub at less than 5 mm. Now it compares: turning here, or some centimetres further straight on. There, 5 cm on, it never comes nearer than it stood. It compares and has no fixed limit, because the L2 shows the end of a handle only to a centimetre: with a limit of 1 cm it turned on the spot in one drive all the same. Where a person has pushed an arm in between handle and leaf there is no way out forwards with more than some millimetres (calculated: 15 of 80 random places). There the motion gate and the L2 decide.

**The place of a handle counts as taken even if the L2 has shown none (2026-12-26).** The same place again: 5.1 mm on GitHub (test drive "nothalt"), then 2.7 and 3.5 mm with the whole software from that pose. The L2 cannot show a handle there: its filter leaves out what is within 5 cm of an arm, and the arm hides the rest. It had shown the handle once, or never, or only its first 3 cm. But the small LiDAR sees the leaf. Near the free end of every leaf that stands open beside the robot, 6 cm in front of it, now counts as taken, only for the question where to turn, and only as long as the L2 has not shown the whole handle there. In 350 random places beside a leaf with a hidden handle an arm came nearer than 5 mm in 30 instead of 47, nearer than 10 mm in 44 instead of 72. With a handle that the L2 shows it is 26 and 39, before and now: there an arm stood right beside it, and motion gate and stop latch have to hold the robot. With the whole software from the pose on GitHub: never nearer than it stood, 16 mm, twice.

**The same push once more, and why the comparison missed the handle (2026-12-28).** 3.4 and 5.4 mm in two of three runs on GitHub, again turning on the spot, although 4 to 6 cm further on the turn would have kept 17 mm. Five things made the comparison too kind to turning:

- A strut of the robot hides the free end of the leaf from the small LiDAR. The leaf seemed to end where the shadow of the strut began, and the handle was supposed up to 13 cm too near to the wall. Now a leaf ends where beams pass it and reach what is behind. With no beam past it, it is 6 cm longer than the door is wide.
- The L2 had shown 4 of the 13 cm of the handle, and that counted as the whole. Now a jut shorter than 11 cm is only a piece of one, and a whole one counts as 1 cm longer at both ends.
- The handle was a row of points 2 cm apart and the turn was looked at every 2 degrees, so a corner of an arm passed in between. Now it is 5 mm and half a degree.
- Beside a handle straight on counted as too narrow, so the robot turned. Now a way ahead that is no narrower than the place where it stands is good, and so is a turn that leaves it three quarters of the room that it has there.
- The base plate counted, too. But the handle is 1 m above it, and there are only the arms and the housing.

And the turn itself: the controller ends it 6 degrees too early and takes the rest while it drives. When it turned away from the leaf, that led the robot out of the middle towards the leaf, and with an arm closer to it the noise of the small LiDAR keeps the motion gate shut: 0 s with 1 mm out of the middle, 4 s with 9 mm, 70 s with 13 mm (five drives with the whole software). There `door_path` now gives a path on which the robot turns all the way. When it turns towards the leaf, 6 degrees too few are just right.

Calculated, 132 pushes out of the bathroom and the kitchen door, 30 to 45 cm back and 8 or 12 degrees askew to both sides: before, the robot touched the handle in 2 of them and did not get away in 17. Now it touches nothing and never comes more than 5 mm nearer than it stood. It gets away by itself in 120. In the other 12 it was left 7 mm beside the handle: there the L2 holds it, and a person has to help.

**After slipping.** The leaf is measured again every second, now also when the position has turned by up to 12 degrees (5 before). The way back to the line begins in the direction in which the robot already drives; before, a path worked out anew every second never got there. Between the posts and beside the leaf the controller `Through` drives, which is `Door` without turning on the spot, because there the motion gate allows none, and with a shorter look ahead (0.14 m). Behind the door the robot goes on for 0.62 m instead of 0.50 before it turns, until its casters are off the threshold.

**Over to the line beside the handle** (`to_the_side`). Behind the threshold the robot is straight again, near the middle of the door, and after 0.27 m its arm is at the handle. From where it is then the path is the quickest way over: turn in on a radius of 0.30 m, go on at 22 degrees at most, turn back onto the line, and never so far that the rear of the arm swings into the leaf. What is left of the quickest way is the quickest way from there on. So every answer carries on with the last one, wherever the robot is by then and however late it comes. For that the released side margin holds everywhere between the middle of the door and the line round the handle, and there up to 26 degrees askew instead of 10.

**Letting go over the threshold.** While the casters may be on a threshold, from 0.19 m behind the front of the wall to 0.23 m behind its back, the robot does not steer (controller `Over`, which looks 0.7 m ahead and so hardly turns). Whoever steers against the first caster jams the second one. The casters leave the threshold 4 cm later; about so long it takes until a command shows at the wheels. Both faces of the wall are measured, because the depth on the map was wrong by up to 6 cm; that also tells how deep the robot really is when its wheels have slipped.

**When the computer answers late.** `door_path` answers once a second, and of the 0.27 m in front of the handle every second takes 5 cm. Four things therefore no longer wait for the next answer:

- The path over the threshold already contains the way over behind it.
- `door_path` hands over from `Over` to `Through` by itself as soon as the odometry says that the robot may steer, and the behaviour tree reads the controller in every tick, not only with every answer.
- If `door_path` does not take a question at once, the robot drives on along its last path for up to 2 s. After 0.5 s the planner's path took over before, also in the middle of a door.
- If it is too late nevertheless, so that an arm would pass the handle by less than 1 cm, the robot stops in front of it and goes back at once.

Whenever its path is blocked while the arms are between the posts or beside the leaf, the robot stands and goes back. The planner's path, which it followed there before, knows neither leaf nor handle. And the last guard, the L2, now sees a handle right in front of an arm in every cloud (`src/homemy_l2/PROTECTION.md`); before, it took it for the leaf.

**Going back** (`WayBack`). When the robot has not moved for 8 s on the line through a door although it should drive, or when its wheels spin there, it goes back on the way it has just come: at 0.05 m/s, up to 30 cm, at most three times for each door, and never further back than 30 cm from where it was stuck first. That way is where the LiDAR has seen the robot between the posts, not what the wheels remember, and it must not be older than 60 s. Stuck at the threshold, the arms are still beside the posts, and it goes back all the way. Once they have left the posts, it goes back only so far that they do not come in between them again, and once the casters are over the threshold, only so far that they do not come onto it again. It starts only from a fresh measurement. While the stop latch of the L2 waits for data the 8 s do not run: nothing is in the way then. The controller `Back` is the only one that may drive backwards, and `min_velocity` of the smoother is -0.05 m/s instead of 0.

**Sent back between the posts** (`_on_through`, added on 2026-12-26). Somebody stops the robot in a narrow door and sends it back to where it came from. It cannot turn round there. When going back 30 cm is enough, it does that, as before. From 6 cm behind the front of the wall on it is not: the planner's path in the other direction knew no door, the motion gate held the robot, and it stood between the posts until the mission gave up. Now it goes on through the door on the measured line to where it can turn, asks the planner for a new path there, and comes back through. The app says so. Calculated, stopped anywhere from 25 cm in front of two narrow doors to 95 cm behind: 23 of 30 before, 29 of 29 now, 1.9 cm at the least from anything. Whole software, 23 cm deep in the kitchen door: before, still there after 260 s and 25 tries to go back; now in the hall after 95 s.

**Spinning wheels** (`spin_watch.py`). Every 6 cm of odometry the present scan is compared with the one before: does it fit better to a robot that has moved, or to one that has stood still? Twice in a row "stood still" means that the wheels spin, or once, if the localization has just lost its trust.

**At the edge of a carpet**, or anywhere else away from doors, the robot goes back only when its wheels spin. When it merely stands, somebody may be in front of it, and it waits. Where it came from is then what the localization says. That needs one step more: with spinning wheels the position runs on without the robot, is trusted no longer, and the motion gate closes, so in the first try it went back 0 cm. But the robot still stands where it was when they began. `door_path` tells since when (`/homemy/door_path/wheels_spin_since`); `localization_manager` takes the last trusted pose from before, waits until the robot is at rest, and matches the scan to the map around that place (12 cm, 14 degrees, 0.1 s). About 3 s later the gate is open again, with the right position. The search of the whole map, which did that before, takes 13 to 20 s.

### Protection

Every command still passes the governor, the collision monitor, and the stop latch of the L2, and the motion gate.

- The latch allows backwards only on the way the robot has just come: 30 cm at most on a measured way, and it waits while something stands right behind the base ([rear protection](2026-12-23-rear-protection.md); 60 cm only on its own way, for example away from a table). It drove its own last commands backwards for that, whatever the controller steered. While `door_path` goes back on the way it has measured, and says so five times a second (`/homemy/door_path/steers_back`), the command steers, and the wheels count how far it has gone (`src/homemy_l2/PROTECTION.md`). Without that word everything is as before.
- `door_path` ends the way back when the robot is more than 3 cm beside its own way or 10 degrees more askew than when it began. If it begins further beside its way or more askew than that, for example after a turn on the spot, it may go back as long as it comes nearer to its way (2026-12-29). Before, it gave up after 2 cm, forgot the way, and stood beside a table for good. Between posts the old limits hold from the beginning.
- If it has turned round at the end of its way, so that the last 10 cm of it no longer lie behind it, it first takes that turn back on the spot (2026-12-29). The turn leads through the same places as before, the motion gate and the L2 guard it like any other, and after 6 s without getting on it gives up and the try counts. Before, it could go neither on nor back: beside a sofa it stood for good, its way ahead of it. Going straight back without a known way stays [rejected](2026-12-23-rear-protection.md).
- In doors it was 1.6 cm at most, and mostly below 6 degrees. Behind and beside the arms no sensor sees everything, so the robot must not leave the way it came.
- The collision monitor gets one more zone, `creep_back`, for up to 0.05 m/s backwards: only what is behind the arms counts, 5 cm behind the base. The old zone for backwards held the robot as soon as a handle was within 5 cm beside an arm, which is where it stops.
- Its slowest zone forwards, `creep` (up to 0.05 m/s), has the shape of the robot now: as wide as the arms only as far ahead as the arms can come, in front of that as wide as the base. Before, a handle stopped the robot while its arms were still 20 cm away from it.
- The motion gate keeps 3 cm behind the robot with the small LiDAR.
- In a measured narrow door the L2 guards what stands out, the small LiDAR guards posts and leaf (`src/homemy_l2/PROTECTION.md`).

**When going back does not help**, three times at the same place, the robot stops and the mission ends with the result `wheels_spin`, which the app shows.

## Evidence

Complete robot software in the 3D simulation, second home, both LiDARs, 35 kg, thresholds of 5 mm, a soft carpet of 10 mm in the living room, every leaf open at 90 degrees with its handle, margins as released, casters with 16 mm of trail. One round through all six rooms (2026-12-24):

| | |
| --- | --- |
| Missions | 6 of 6 at the first attempt, 26.8 m in 11 minutes, no stop of the L2, no going back |
| Doors | 10 passages, 4 of them 0.68 m wide: 0.3 cm beside the middle on average, 0.7 cm at worst |
| Closest to anything, handles included | 1.7 cm |

Seven missions in a row between hall, kitchen, and bathroom: 7 of 7 at the first attempt, and no arm came closer than 4.5 cm to a handle. In the round it was 2.5 cm once, when the robot left the door exactly in its middle and turned 2 degrees the wrong way; as a rule it is 1 cm beside it by then. An answer of `door_path` held back on purpose behind the threshold, by 1.8 s and by 3.0 s: at the first attempt, 4.7 and 3.4 cm from the handle.

The six rounds before that, with details still missing, also reached 6 of 6 each. The first of them came within 0.45 cm of a post and once needed to go back 24 cm; the second lost 25 s turning beside the wall of the hall; in the last the L2 stopped the robot four times in front of handles, and it went back twice. One more was broken off: other programs on the computer slowed the robot down, and it stood fast in the kitchen door.

Before 2026-12-23 the robot stopped at the first handle and gave up; without the L2 an arm would have hit it.

At the edge of a carpet of 10 mm, with the casters of the CAD, which catch there: in the first home the wheels spun, the robot went back 25 to 29 cm and arrived at the next try. In the second it went back three times by 26 to 30 cm, turned by 5 degrees at most, came no closer than 7.4 cm to anything, and ended with `wheels_spin`. The casters with 16 mm of trail roll onto it.

Calculated door drives with the tyres, casters, and thresholds of the 3D simulation (`wegprobe.py --physik`), into and out of kitchen and bathroom through doors of 0.68 m:

| Threshold | Casters | 2026-12-23, 17:00 | that night | 2026-12-24 |
| --- | --- | --- | --- | --- |
| 5 mm | as in the CAD | 19 of 33 | 79 of 81 | 42 of 43 |
| 5 mm | 30 mm with 16 mm trail | not tried | 97 of 98 | 177 of 177 |

Nothing was touched in the drives of the last two columns, not even by a leaning arm. With the longer trail the L2 stopped none of the last 177, none had to go back, and the arms passed the handle behind the door 4.5 cm away on average, 2.8 cm at least. Only 1 of 105 passed it closer than 3 cm; that night it was 19 of 41. Since 2026-12-24 the calculation includes how long an answer and a command take.

**Correction.** An earlier version of this document named 22 of 22 and 8 of 8 drives. In that calculation the physical robot stood 9 cm behind the one whose sensors were calculated, and it did not count what a leaning arm touches. Both are repaired; the drives with the complete robot software were never affected.

What did not work on the way there, and why it is built like this:

- A path that starts parallel to the line, worked out anew each second: the robot stayed 4 cm behind the bend.
- Turning on the spot between the posts: the motion gate stops it, rightly.
- A handle taken from the average of the views: up to 3 cm too short. The outermost point counts now.
- Turning in the hall while the casters are still on the threshold: they hold the robot, and the wheels slip.
- Driving the last commands backwards, as the stop latch of the L2 did: at the edge of a carpet the wheels had spun, and some of these commands had never moved the robot. On the way back it turned by 31 degrees and touched an open door with one arm. Two smaller faults added to that: the remembered way was turned along when the localization put the heading right by 9 degrees, and near its end the path pointed from the robot to the end instead of along the way. Only the complete software showed it, with casters that catch.
- Counting the way back in commands: the latch comes before the motion gate, which was still shut, so half of the 30 cm were used up before the robot moved. Beside the leaf of a narrow door it even used up its whole way while it wanted to look again, and then asked for a person. Now the wheels count, and the way back that `door_path` has measured serves for looking again as well.
- Giving up when it had not moved for 3 s since it wanted to go back: the gate opens only after 3 to 4 s, and it gave up after 4 cm.
- Trusting that an answer comes every second. A round was disturbed by other programs on the same computer, and the robot stood fast 24 degrees askew beside the leaf of the kitchen door. An answer held back on purpose by 1.8 s then ended with an arm at the handle: the way aside began too late, and the L2 did not see it, because it guarded averages. Only then did both faults show.
- One S from the robot to the line. Worked out afresh every second it began flat every time and never got to its steep part. Held fast where it had begun, nothing made up for what the controller cuts off: in one round the arms came to 2.0 and 2.2 cm from both handles, the L2 stopped the robot four times, and it went back twice. The calculated drives had not shown it, because they knew no delays and did not count short stops. Now they do both.
- Taking everything behind the wall for behind the door. From the bedroom to the kitchen, both behind the same wall, the route itself begins there: over the threshold the path leapt back to its beginning, and the robot turned by 10 degrees towards the leaf and stood fast, without touching anything. From the kitchen to the bathroom the way through the second door was bent while the robot was still in the kitchen, 2.4 m beside it, and it turned to and fro there. The calculated drives had always started in the hall or in the room itself. A mixed series between all rooms showed both within 14 drives; without `--von` and `--nach` `wegprobe.py` does that by itself, and it belongs to every change of `door_path`.
- Falling silent about the margin beside the robot when no way led on between the posts. The L2 then guarded the posts, its latch stayed closed, and the robot could not go back to look again. On a computer that was too slow for a while the filter remembered a point of a post 10 cm too far on, and that was enough: the robot stood in the door until the mission gave up. Between freshly measured posts, straight and in the middle, the small margin now holds in any case. What lies behind the arms no longer bars the way on, and a try to go back in which the robot could not move is none of the three.
- Forgetting a handle after looks that did not show it. The way out of a room begins at its goal, with the back to the door: that one look wiped out what the robot knew from the way in. And from one place, 0.5 m in front of it, the L2 did not show a handle for 10 s. The robot drove out of the kitchen on the axis of the door, learned of the handle 8 cm before the arm was there, stopped, went on, and the arm grazed the handle (whole software with deliberate leaps of the localization, found by the session working on the L2, which also made the stop hold). One look in four does not show a handle that is there. The calculated drives had shown it in every look; now they hide it as often, and at times for 5 to 12 s. So the old rule brought 35 of 36 drives to their goal, with 17 stops of the L2 and 10 ways back; the new one 45 of 45, with 3 and 2, both ways back from a handle that the L2 had never shown before.
- Believing the L2 when it reports the whole leaf as standing out. Its filter does so while it lacks the odometry or a fresh scan: then it cannot tell the leaf from what the leaf carries. In a drive of the whole software on a slow computer the handle grew that way from 13 to 44 cm, nearly to the wall, while the robot went back. On the next try forward the door counted as blocked, because no line round it was left. A mission on the build server ended with the same message after 225 s and six ways back. There the filter had lacked the odometry 30 times within a minute, which fits, but the drive has left no measurements of the door. Now the points of the leaf, which the small LiDAR sees as well, are taken out first (`off_the_leaf`).
- Beginning the line round a handle anew after a way back that had ended beside it. The planner's route keeps away from the leaf, so the robot did not count as already in front of the door, and its way led 40 cm further back first. For that it turned on the spot beside the handle, and the L2 held it there for good (1 of 11 calculated drives with a hold at every narrow door). Within 6 cm of the line it now goes on from where it stands.
- Taking the place as measured while the robot turns on the spot for the way it has come. It varies by 3 cm then, with directions from the turn. The robot stopped going back after 12 of 26 cm, 11 degrees askew to its own way as it seemed, and had no room to move over in front of a handle that nobody knew. Now only what the wheels have rolled counts.
- Answering with a single point. Planned anew while the robot already stood nearer to a door than the place where it waits, only the end of the way was left, and the conversion made a path without poses of it. The controller said "Path is empty", and the attempt was over: in four earlier drives, and in two of 2026-12-24 on a computer that was too slow. Now there are always two points, facing the door, and in any doubt the robot stands where it is.
- Taking the robot for stuck when it was in the same place 8 s earlier. After going back it was: on its way there. So it went back a second time although it was already driving forward, and after ways of 3 cm it did so four times in a row, with one second forward in between, while the stop latch needs 2.5 s of that to open. The session working on the L2 saw it. Now the 8 s begin anew after each way back. The calculated drives can hold the robot at every narrow door on purpose (`wegprobe.py --anhalten 1`).
- A shorter look ahead than 0.14 m: with 0.12 m the arms come 0.2 cm further away from the handle, but the motion gate closes more often, and with 0.10 m the robot weaves.
- Going back on the way that the wheels remember: they had reported 15 to 21 degrees that never happened. The robot went back up to 25 degrees askew, with an arm against the post.
- Going back 26 cm when it stands in front of the handle with 1 cm too little room: the casters rolled back onto the threshold, it turned the robot by up to 20 degrees, and the next try ended at the same place. Going back only to behind the threshold, the second try gets further to the side than the first, because it begins on the way over. It gave up there in 3 of 126 drives before, in none of 179 since.
- Passing the door on one slanting line instead of two arcs: no better over the threshold, and nearer to the posts.
- Back to the line behind the threshold as everywhere else: the robot turned by 28 degrees within 3 s, lost the released margin, and stood fast between leaf and handle. The calculation had not shown it, the complete software did.
- Waiting for the L2 at a place in front of the door: it turned to and fro on the spot, and while it turns, the L2 does not count. Now it stands where it is and faces the door.
- A detour to a new start when the robot stands close to the door and beside the line: it kept changing its mind. The right shape of the zone `creep` made it unnecessary.

- Knowing no low things in the calculated drives. The complete software met shoes in one home and got past them as long as it did not take the door there, 78 cm wide, for one below 75 cm. In one green drive it had stood there for 49 s, and in the next one it gave up in front of the open door after three minutes (GitHub, ac8832d, 2026-12-25). `wegprobe.py` now shows the L2 everything that is not in the plane of the small LiDAR, and `--schuhe` puts low things at other places of the walls in every series.

**Low things in the hall**, calculated drives that show the L2 everything beside the plane of the small LiDAR, before and with the rule of 2026-12-25:

| Drives | before | now |
| --- | --- | --- |
| Third home, from and to the kitchen, whose hall has shoes opposite the door | 8 of 11 arrived, 7 times "blocked" | 12 of 12, all at the first try |
| Second home with its 68 cm doors, without and with seven more low things | 23 of 23, 21 of 21 | 24 of 24, 21 of 21, the same distances |
| First home, seven more low things | 32 of 32 | 32 of 32, the same drives |

No contact in any of them. Whole software, the kitchen door 4 cm narrower so that it always counts as narrow: before "blocked" for 150 s until the time was up, now in the bathroom after 116 s and at the other end of the hall after 130 s.

**A leaf that stands wide open**, calculated drives from the hall to the bathroom of the owner's lab apartment: 10 of 11 before, the eleventh stood fast behind the door. Now 14 of 14 at the first try, the same eleven among them. The second home with the leaf of its bathroom 10 cm further open: 32 of 32 before and now, so an invented home did not show this fault; unmodified and with seven more low things 24 of 24 and 21 of 21, the third home with low things 24 of 24. No contact in any of them.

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
