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
Whoever asks for 0.05 m/s or less wants to get close, such as to a table, and is not held. It is
comfort, not protection: the monitor and the latch do not rely on it.

## Stop zones

The monitor stops for two points inside a zone that grows with speed ([`zones.py`](homemy_l2/zones.py)).

| Speed | Ahead of the base | Beside the hanging arms |
| --- | --- | --- |
| up to 0.05 m/s | 5 cm: the robot can creep to a table | 2 cm |
| up to 0.15 m/s | 10 cm | 3 cm: fits through narrow doors |
| up to 0.30 m/s | 21 cm | 5 cm |
| up to 0.50 m/s | 43 cm | 5 cm |

Creeping back at up to 0.05 m/s, only what is behind the arms counts: 5 cm behind the base, 2 cm beside the arms' way.
What is beside or in front of an arm is where the arm has just been. The latch allows backwards only on the way the
robot has just come, 30 cm at most.

It knows that way from its own commands and drives them backwards, whatever the command steers. Wheels that have spun make
that wrong: some of these commands never moved the robot. Therefore, while `door_path` has measured the way with the small
LiDAR and says that it steers back along it (`/homemy/door_path/steers_back`, not older than 0.5 s), the command steers, at
0.1 m/s and 0.2 rad/s at most. `steered_back_topic: ""` in [`config/nav2_l2.yaml`](config/nav2_l2.yaml) switches this off.

How far it has gone back, the odometry counts in both cases: the motion gate behind the latch may be shut, and then the
robot has not moved. Without the odometry the commands count.

Behind the arms the forward zones are as narrow as the base: what is beside the rear is out of the way. Up to 0.05 m/s
the same holds ahead of the arms: the zone is as wide as they are only as far as they come before the robot stands,
4 cm in front of them, and beyond that as wide as the base. A door handle therefore stops the robot in front of an arm,
no longer 20 cm before, when it is about to go round it.

**In a narrow door that has just been measured** HomeMy has 3 cm on each side, and the L2, which measures to 1 or 2 cm,
would stop it there again and again. While `door_path` says that the robot is on the measured line, posts and leaf are
the business of the motion gate, which guards them to half a centimetre with the small LiDAR (owner decision
2026-12-23, `contracts/ros/motion-gate.md`). The zones and `l2/arms_free` then look only at what stands out by more than
3 cm from everything the small LiDAR has seen within the last 3 s, such as a door handle, and one well measured cell
is enough. Without the message (0.5 s), a fresh scan (0.5 s), or the odometry the L2 guards everything again.
`door_side_margin_topic: ""` in [`config/l2.yaml`](config/l2.yaml) switches the rule off.

Up to 0.9 m from the robot's centre every point is judged there on its own, before cells of 5 cm are averaged. The mean of a
cell that a handle fills lies only 3 cm in front of the leaf: with averages alone, a handle right in front of an arm counted as
leaf in at least 93 of 100 clouds, and in one drive the arm touched it (simulation, 2026-12-24). A cloud has only 2 to 7 points
of a handle, so those of the last 2.5 s count together; 25 of them must lie within 7.5 cm along the way and 4 cm in height. Of a
handle an arm would pass by less than 2 cm, every cloud shows something, and at more than 2.5 cm none does. What lies where the
L2 cannot look, beside the arms where its view ends or behind an arm, stays for up to 60 s. A handle does not walk away.

Arms and a held object reach beyond the base, so the latch also stops when `l2/arms_free` is shorter
than the stopping distance or angle at the present age of the data. Heights count: the arm may pass
above a table.

**The robot turns around its wheel axle, 9 cm ahead of its centre.** Its rear swings out up to 9 cm
beyond the side of the base, away from the direction of the turn. `left` and `right` in `l2/arms_free`
cover that too. Turning on the spot is free from about 15 cm beside the base; closer, it stops in time. The
L2 itself does not see the rear: it only counts what was seen while driving past.

- **Unseen is not free.** With an arm in front, tower and arm hide most of what is beside the robot.
  Turning towards that arm is limited to about 0.55 rad/s in "carry"; in "carry at the table" it is
  refused.
- Reverse is allowed only back the way the robot has just come: up to 30 cm, 0.1 m/s, not older than
  60 s. `allow_reverse: true` needs a commissioned sensor to the rear.

## How the robot helps itself

| Trouble | What it does |
| --- | --- |
| Obstacle, somebody in the way | slows down, waits, goes on once the way is clear |
| Hard stop | releases itself after 2.5 s of healthy inputs and a clear way (`self_release_after`) |
| Clouds, arm position or monitor missing | stands, then the same |
| Stopped again within 10 s | doubles the wait, up to 30 s |
| Something was within 5 cm of an arm or 3 cm of the body and is out of sight | goes back up to 12 cm the way it came and looks again; so does `door_path` on the way it has measured |
| L2 in the wrong mode, head blocked, endless warm-up | the driver restarts the L2 |
| A program crashes | the launch file starts it again; the latch remembers that it was released |

A person is needed after switching on, and if something is still too close after going back or there
is no way back, neither its own nor a measured one: service `stop_latch/release`. After a start by the Power button the
lifecycle manager shall call it ([decision](../../docs/decisions/2026-12-22-power-button-releases.md), not built yet).
`stop_latch/state` says what the robot is doing.
`self_release_after: 0` (stages D3 and D4) switches all of this off in the latch.

**All ROS programs on the robot need `FASTDDS_BUILTIN_TRANSPORTS=UDPv4?sockets_size=4MB`.** With the
shared memory of Fast DDS, killing one program left others without data for good (found on 2026-12-22).
The launch file sets it for its own programs, like those of the arm, and `robot.launch.py` for all others.
`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` silently cancels it: do not set that. With it programs also find
only the first 32 others on the computer, and the robot with the L2 has more (found on 2026-12-23).

## Assumed so far

Footprint from the CAD with hanging arms, 0.1 s reaction and 0.5 m/s² braking of the drive. The
STL-27L is not a source yet: nothing sees the rear.
