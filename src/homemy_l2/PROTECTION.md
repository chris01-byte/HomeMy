# Protection with the L2

Contract: [`obstacle-protection.md`](../../contracts/hardware/obstacle-protection.md). Decision:
[self-healing](../../docs/decisions/2026-12-22-self-healing.md). Simulation only, no drive is
connected, and nothing here is a certified safety device.

```text
planner -> cmd_vel_smoothed -> speed governor -> cmd_vel_limited -> Nav2 collision monitor
        -> cmd_vel_monitored -> stop latch -> cmd_vel_protected -> drive
```

[`config/nav2_l2.yaml`](config/nav2_l2.yaml) holds the parts for Nav2 (Jazzy). Governor, monitor and
latch use `l2/obstacles_near`, governor and latch also `l2/arms_free`.

## Speed governor

Reduces speed and turning to what the free way allows, on the same curve, so that a hard stop is
rarely needed. Close to an obstacle it holds the robot and lets it go on once the way is clear.
Whoever asks for 0.05 m/s or less wants to get close, such as to a table, and is not held. Where an arm
must not turn any further, a slight curve of 2 m radius or more is driven as a straight line: with something
8 degrees beside an arm, a curve of 17 m held the robot for good though the way ahead was free. The closer something is, the slower the
robot turns towards it, at least 3 degrees per second, until 4 cm are left. Backwards it leaves the
turning alone: the latch drives its own way there, or `door_path` steers along a measured one. With data
older than 0.35 s it slows down, until the latch stops the robot at 0.5 s. It is comfort, not
protection: the monitor and the latch do not rely on it.

## Stop zones

The monitor stops for two points inside a zone that grows with speed ([`zones.py`](homemy_l2/zones.py)).

| Speed | Ahead of the base | Beside the hanging arms |
| --- | --- | --- |
| up to 0.05 m/s | 5 cm: the robot can creep to a table | 2 cm |
| up to 0.15 m/s | 10 cm | 3 cm: fits through narrow doors |
| up to 0.30 m/s | 21 cm | 5 cm |
| up to 0.50 m/s | 43 cm | 5 cm |

**The monitor waits for the wheels.** It moves every cloud to where the robot is now, and for that it needs their next report,
for one command after the other. The drive reports 17 times a second, after each reading of both encoders; with the gyro mixed
in (`use_imu_fusion`) it is 30. From the measurement to the zero command, of which the cloud needs 0.15 s, and what is left at
0.12 m/s, the speed of missions, in front of something that appears all at once at the edge of the zone:

| Reports per second | On average | At most | Left |
| --- | --- | --- | --- |
| 17 | 0.30 s | 0.33 s | 3.4 cm |
| 30 | 0.20 s | 0.24 s | 4.5 cm |
| 50 | 0.19 s | 0.23 s | 4.6 cm |

(synthetic L2 and the real monitor, 14 stops each, 2026-12-27; brake and reaction of the drive as assumed in `zones.py`.) The
zones count on 0.20 s, so with 17 reports they are too short for sudden things from 0.15 m/s on. What stands there is seen long
before, and the robot also stops from 0.50 m/s. **Before anything drives faster than 0.12 m/s:** measure the brake (stage D4),
then calculate again with `left_over`, and let the wheels report at least 25 times a second. With 17 the monitor sometimes checks an
older, faster command against a newer cloud than the governor had: 11 needless hard stops in 16 drives through doors at 0.3 m/s, 2 with
25 or 30 reports, none at 0.12 m/s ([drives](../../tools/lidar_study/results/testfahrten.md#türen)). In front of a table it was 2 in 16 at 0.3 m/s,
each time when the robot already stood, 6.9 cm from it, and none in 24 at 0.12 and 0.15 (2026-12-31, `test_nav2.py`). Stage D3 measures the reaction on
the robot's own computer.

The forward zones end behind the arms: with its back to a wall the robot can still leave. Up to 0.05 m/s the zone is as
wide as the arms only as far as they come before the robot stands, 5 cm ahead of them, and beyond that as wide as the
base. A door handle therefore stops the robot in front of an arm, not 20 cm before, when it is about to go round it.

Backwards the zones begin behind the arms. Up to 0.05 m/s (`creep_back`) 5 cm behind the base and 2 cm beside the arms
count: what is beside or in front of an arm is where the arm has just been. Faster, 11 cm behind the base count.

Arms and a held object reach beyond the base, so the latch also stops when `l2/arms_free` is shorter
than the stopping distance or angle at the present age of the data. Heights count: the arm may pass
above a table.

**The 3 cm beside an arm are 3 cm.** Until 2026-12-30 it was let past a wall from 3.8 cm on only: where a wall lies on the border of two cells
of the filter, the nearer half held only what had been measured too near. Now both halves have one mean, and an arm passes from 3.2 cm on, if
the real L2 has no more noise than the assumed 1 cm ([decision](../../docs/decisions/2026-12-30-three-centimetres.md), [measured](../../tools/lidar_study/results/testfahrten.md#3-cm-sind-3-cm)).

**The robot turns around its wheel axle, 9 cm ahead of its centre.** Its rear swings out up to 9 cm
beyond the side of the base, away from the direction of the turn. `left` and `right` in `l2/arms_free`
cover that too. Turning on the spot is free from about 15 cm beside the base; closer, it stops in time.

**While it turns, nothing comes nearer than 4 cm** (owner, 2026-12-30), 5 cm around a hand that carries, for that hides a part of what is
beside it. What is nearer already it may turn away from, but come no nearer to. What an arm hides counts only as long as it is remembered: after more than
5 min of standing an arm may swing nearer, by 2.8 cm at most (1.7 cm were left once, 2026-12-31). For that the filter keeps in each cell how far the points
scatter: the mean lies up to 2.5 cm from the end of an edge, and an arm came as close as that suggests. Until then a turn on the spot began
only where 17 degrees were free, now it begins at 2 ([decision](../../docs/decisions/2026-12-30-turning-until-four-centimetres.md),
[measured](../../tools/lidar_study/results/testfahrten.md#drehen-bis-4-cm-übrig-sind)).

- **What an arm hides is not forgotten.** Beside a hanging arm the L2 sees nothing. The edge of a board, a clothes horse, or a shelf that
  the robot has driven past is remembered there, and it does not turn against it: for a minute while it drives, for up to 5 min while
  it stands. Until 2026-12-29 it forgot such an edge bit by bit when it drove past slowly, and after a minute of standing, too
  ([decision](../../docs/decisions/2026-12-29-edges-beside-the-arms.md)). Where such an edge ends, it keeps the outermost view, so the
  corner of a plate stays known while the arm hides more and more of it: 94 drives close past edges, then turning, came no nearer than 2.9 cm.
- **What is remembered stays where it is, also when the wheels are wrong.** They count too much on a threshold and nothing when it turns the
  robot. Each scan of the small LiDAR is laid on an earlier one and puts them right ([`footing.py`](homemy_l2/footing.py),
  [decision](../../docs/decisions/2026-12-30-remembered-where-it-is.md)). What was seen beside an arm 15 s before used to lie more than 3 cm
  off in 21 % of the time, now never (77 recorded drives, 2.3 km, simulation). Along a smooth hall, and while there is no scan, the wheels
  count alone. `wheels_alone: true` in [`config/l2.yaml`](config/l2.yaml) switches it off.
- **Unseen is not free.** With an arm in front, tower and arm hide most of what is beside the robot. And of a thing ahead the L2 sees only the
  front: neither a hand that carries nor a raised arm swings behind it. One had touched the side of a thick post (2 of 320 random drives, 2026-12-30).
  Turning towards that arm is limited to about 0.55 rad/s in "carry"; in "carry at the table" it is
  refused.

## Going back

Backwards the latch lets the robot go only on the way it has just come, at up to 0.1 m/s and 0.2 rad/s:

| Way | How far | Who steers |
| --- | --- | --- |
| its own, for example away from a table, or the one on which somebody has driven it by hand (owner decision 2026-12-25) | 60 cm and 200°, without a time limit | the latch drives its last commands, or what the wheels told, backwards |
| the same while no scan shows the rear | 30 cm and 60°, within 60 s | the same |
| none known, but `table_approach` has found an edge closer than 0.50 m ahead, as after a restart (owner decision 2026-12-25) | 45 cm, only while the scan shows the rear | straight back: the robot cannot turn there, so it has come straight |
| measured by `door_path`: stuck in a door, wheels spinning at a carpet (owner decision 2026-12-23), or beside furniture where it cannot turn | 30 cm; within 60 s while no scan shows the rear | the command, while `/homemy/door_path/steers_back` is not older than 0.5 s |

- If something stands within 5 cm behind the base, it waits until it has left. The same if there is no room to turn, but only
  where the way back turns by 4 degrees or more within 5 cm: less the filter cannot tell from no room at all, and beside a
  wall one degree in 40 cm held the robot for good (simulation, 2026-12-25).
- **Behind the arms counts what the L2 has seen before**, higher than 35 cm and as wide as the hanging arms with 3 cm on each side, and lower
  things behind the base. **What counts lies on the curve on which it goes back**: the latch looks along the next 5 cm of its own way, or along
  the way on which `door_path` steers. The governor stops the robot 8.6 cm before that, unless the curve leads past what is straight behind it
  ([decision](../../docs/decisions/2026-12-30-back-on-the-way-it-came.md)). The stop zones do not bend: what is in them, up to 7 cm behind an
  arm, holds it all the same. Until 2026-12-30 what was more than 25 cm behind it for a
  moment was forgotten, though it goes back up to 60 cm.
- **On the way that `door_path` measures no arm swings against what only the L2 sees**, such as the edge of a table. Without room to turn
  it steers by 4 degrees on 10 cm at most (`SLIGHT`), and does not stop for it: straight back the arms leave behind what is beside them.
  Posts and walls the motion gate knows more exactly.
- `straight_back: 0` in [`config/nav2_l2.yaml`](config/nav2_l2.yaml) switches the way from a table off. After a restart at a
  table somebody then has to drive the robot away.
- **A command counts only once the wheels turn**, forwards and backwards. The motion gate behind the latch may be shut, and
  then the robot has not moved. The first 0.3 s of every try used to count, and 15 tries made half a metre that nobody had
  driven (2026-12-26). Without the odometry every command counts.
- **It has its own pace,** however slowly the robot came. Every drive ends with 5 mm/s, for the velocity smoother lets it run
  out. Driven back at that speed the wheels count as standing, and in 5 of 6 calculated approaches the robot did not get
  away from a worktop any more (2026-12-26).
- **It ends where it came from,** in curves as well. What it may go straight back from a table is no way it knows: once the
  table is out of the way nothing of it is left.
- **Driven by hand, it knows its way as well.** That does not pass the latch, but the wheels tell it: where the robot has
  just been there is room, whoever drove it there. By hand backwards, by more than 3 cm, it leaves that way and forgets it.
- **Moved while its wheels did not count, it forgets its way**, for example pushed with the emergency stop pressed. The
  localization tells it ([`/homemy/localization/moved`](../../contracts/ros/localization.md)). Without that word it went back
  39 cm on a way it had never come, and only the scan guarded the rear (simulation, 2026-12-25). If it had needed a person
  because there was no way back, being moved was the help. `moved_topic: ""` in the two files of `config` switches this off.
- Wheels that spin make its own way wrong: at the edge of a carpet the robot turned by 31 degrees on it. That is why the
  measured way goes first. `steered_back_topic: ""` in [`config/nav2_l2.yaml`](config/nav2_l2.yaml) switches it off.
- **Its own way counts only as long as it fits.** Once the robot has turned 3 degrees further on a measured way back than on the way here,
  the rest of its own way is forgotten. `door_path` had taken it back straight where it had turned on the spot, and then its own way led it
  3 cm beside its track, with an arm against the post of a door (whole software, home w1_4, 2026-12-30).
- `steered_back` in [`config/nav2_l2.yaml`](config/nav2_l2.yaml): the 30 cm of a measured way. More only for trials in the simulation, and only
  while the scan shows the rear; the argument `go_back_to_turn_m` of `homemy_navigation` sets it for both. What only the L2 has seen is
  remembered within 90 cm of the robot's centre; further back only the small LiDAR guards the rear.
- Turning to and fro on the spot counts only as the net angle.
- **To look again it goes back 12 cm** when something is so close that the L2 is about to lose sight of it: 4 cm ahead of an
  arm or 4.5 cm ahead of the body. What was 2 degrees beside an arm sends it back only once it has vanished: until then the filter knows it.
  Nor is anything out of sight if the robot has turned or gone away from it by about as much as it is further away now.
  Only what the small LiDAR does not see can get lost like that,
  such as the edge of a table (`only_l2_*` in `l2/arms_free`). Posts and walls it goes on seeing, and the motion gate guards
  them. They used to count too: in a narrow door each gap in the word of `door_path` sent the robot back, until it knew no
  way any more (GitHub, 2026-12-26). Whoever has gone back those 12 cm anyway, as `door_path` steered it, has looked again: until 2026-12-30
  it wanted to do it once more, found that way used up, and asked for a person. An arm or object that reaches beyond base and hanging arms is not guarded by the motion
  gate; then everything counts as before.

## In a narrow door

A door of 68 cm leaves 3 cm on each side. The L2 measures to 1 or 2 cm and would stop the robot there again and again.
While `door_path` says that the robot is on the line it has just measured, posts and leaf are the business of the motion
gate, which guards them to half a centimetre with the small LiDAR (owner decision 2026-12-23,
[motion gate](../../contracts/ros/motion-gate.md)). The zones and `l2/arms_free` then look only at

- what stands out by more than 3 cm from everything the small LiDAR has seen within the last 3 s, such as a door handle.
  What one of its struts hides counts as seen for up to 60 s, or the robot could not go back after standing there;
- what the small LiDAR sees right behind the base, 20 cm to each side.

**Beside a wall or furniture**, while the robot manoeuvres at up to 0.05 m/s, `door_path` may send the same message with the
full 3 cm of the motion gate. The same rule holds, but for one thing: the motion gate remembers nothing, so the L2 goes on
guarding what the small LiDAR has seen and cannot see at this moment, such as a chair leg behind one of its struts.

Whether something stands out is decided when it is measured. Later the odometry may be wrong: on the threshold of a door the
robot turned by 5 to 10 degrees and its wheels did not notice. The posts, remembered where the odometry put them, then stood
out from the real ones and held the robot for up to 60 s, in two of six passages through a 67 cm door (simulation,
2026-12-25). They no longer do.

Without the message (0.5 s), a fresh scan (0.5 s), or the odometry everything counts again. `door_side_margin_topic: ""` in
[`config/l2.yaml`](config/l2.yaml) switches the rule off.

Up to 0.9 m from the robot's centre every point is judged on its own, before cells of 5 cm are averaged (for
`l2/standing_out` before the door as well, so that `door_path` learns of a handle in time): with averages
alone a handle right in front of an arm counted as leaf in 93 of 100 clouds, and in one drive the arm touched it
(simulation, 2026-12-24). A cloud has only 2 to 7 points of a handle, so those of the last 2.5 s count together; 25 of them
must lie within 7.5 cm along the way and 4 cm in height. A handle that an arm would pass by less than 2 cm shows up in every
cloud, one at more than 2.5 cm in none. What lies where the L2 cannot look, beside the arms or behind one, stays for up
to 60 s of driving or 5 min of standing. Such a thing counts from where it begins, not from the middle of its cell: that lay up to 3 cm further away, and an
arm touched a handle that it only grazed (3 of 48 slanted approaches in the simulation, now none closer than 3.5 cm).

## With full hands

On its way from room to room the arm hangs, and only the hand stands 30 cm ahead ([pose](../../docs/decisions/2026-12-29-carrying-pose.md)).
The motion gate guards that hand, too, and says so on `/homemy/motion_gate/hands_ahead`. As long as arms and objects stay within its
outline, everything in this file holds as with hanging arms. If one reaches further, or the gate does not know the hand, nobody but the
L2 guards it: then every point counts, and in a narrow door posts and leaf as well.

**A beam that grazes a hand and hits the leaf of a door behind it measures something in between.** Those points lay 5 to 8 cm in front
of the leaf. The robot needed up to 246 s through a door of 68 cm instead of 48, and up to 131 s through one of 81 cm instead of 69. A
place therefore counts only if at least one ray has seen it that passes hand and object by more than 2 cm (`beside_arms`). What really
stands there was seen like that before the hand came so close. It goes on counting just as long, also while the robot stands and only
grazing rays still meet it ([decision](../../docs/decisions/2026-12-29-full-hands-l2.md), 2026-12-29).

Beside a raised arm such points count, too, for nobody else guards it, but only while rays meet them. Once the hand hides one that no free
ray has ever seen, the filter forgets it after 2.5 s. Until 2026-12-30 it kept them like everything that an arm hides, and nothing could show
any more that nothing was there: with a bottle in the hand 3 of 18 turns did not begin.

## The scanner in the base

The L2 does not see the rear. The filter therefore adds the masked scan of the STL-27L (`scan_masked`, from
`homemy_lidar_bringup`) to `l2/obstacles_near` and `l2/arms_free`
([decision](../../docs/decisions/2026-12-23-rear-protection.md)).

- It sees one height only, 0.16 m, all around. **Lower things behind the robot, such as shoes, are seen by nobody.**
- The motion gate behind the latch uses the same scan again and keeps 3 cm behind the robot.
- What enters one of its six blind sectors is remembered for up to 60 s, until it sees the place again.
- Its place comes from the frame of the scan. Without that frame, or without a scan for 0.5 s, the filter reports
  `rear_unseen` and the robot drives on with the shorter way back. `scan_sees_robot`: mask or direction is wrong.
- `allow_reverse: true` lets a planner drive back anywhere the scan is free, `step_back: 0.12` lets the robot step back
  without a known way to look again. Both are off: a table top behind the robot is invisible to the scan.

## How the robot helps itself

| Trouble | What it does |
| --- | --- |
| Obstacle, somebody in the way | slows down, waits, goes on once the way is clear |
| Hard stop | releases itself after 2.5 s of healthy inputs and a clear way (`self_release_after`) |
| Hard stop for something ahead | the same, but 3 cm more than the closest stop zone must be free before it goes on ahead; it may turn away |
| Clouds, arm position or monitor missing | stands, then the same |
| Stopped again for an obstacle within 10 s without 10 cm or 10° of progress | doubles the wait, up to 30 s |
| The planner pauses for up to 1 s meanwhile | the wait goes on where it was |
| Something that only the L2 sees was within 5 cm of an arm or 3 cm of the body and is out of sight | goes back up to 12 cm the way it came, or on the way `door_path` has measured, and looks again |
| Somebody stands behind it then | waits until they have left |
| No scan from the base | drives on, goes back less far |
| Somebody pushed it while its motors had no power, as after the emergency stop switch, or nobody can exclude it | the localization tells it, and everybody forgets: the filter what it remembered around the robot, which would hold it for up to 60 s in the wrong place, the latch its way back, the table program the edge |
| L2 in the wrong mode, head blocked, endless warm-up | the driver restarts the L2 |
| A program crashes | the launch file starts it again; the latch remembers that it was released |

A person is needed after switching on, and if something may be hidden and there is no way back to look again, neither its
own nor a measured one. The second ends by itself: as soon as a way back is open, when somebody drives the robot 25 cm away
or turns it by 25 degrees, by hand or by pushing it, or when it stands in front of a table. Until 2026-12-26 it did not, and
one missing scan of the base was enough to get there. After switching on it takes the service `stop_latch/release`. After a
start by the Power button the lifecycle manager shall call it
([decision](../../docs/decisions/2026-12-22-power-button-releases.md), not built yet).
An emergency stop needs nothing here: it [ends the order](../../docs/decisions/2026-12-24-after-an-emergency-stop.md) (not built yet).
`speed_governor/state` says when the governor lets nothing of a command through: `holds: turn left, 1 degrees free`, `holds: back,
0.04 m free`, `holds: ahead, 0.05 m free`, or `holds: old data`, and `free` when it lets something through again. Before 2026-12-30 it held
the robot in silence.

`stop_latch/state` says what the robot is doing: `open`, or `closed: <why>; ` and then
`needs a person`, `waits for: <input that is missing>`, `waits for a clear way`,
`something is behind it; waits for a clear way` or `goes back to look again`. With something behind it, it says so while it
is open, too. The mission reads the last part. While an input is missing no drive can
succeed, but the input comes back by itself, after a restart of the L2 within two minutes: whoever
gives the robot its orders should wait and not give up (`test_the_state_tells_a_missing_input_from_an_obstacle`).
`self_release_after: 0.0` in the robot's local file switches all of this off in the latch. The programs of the stages D3 and D4
do so by themselves, for as long as they run.

**All ROS programs on the robot need `FASTDDS_BUILTIN_TRANSPORTS=UDPv4?sockets_size=4MB`.** With the
shared memory of Fast DDS, killing one program left others without data for good (found on 2026-12-22).
The launch file sets it for its own programs, like those of the arm, and `robot.launch.py` for all others.
`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` silently cancels it: do not set that. With it programs also find
only the first 32 others on the computer, and the robot with the L2 has more (found on 2026-12-23).

## Assumed so far

Footprint from the CAD with hanging arms, 0.1 s reaction and 0.5 m/s² braking of the drive;
mask and place of the STL-27L are CAD values until the steps L3 and L4 of its contract.
