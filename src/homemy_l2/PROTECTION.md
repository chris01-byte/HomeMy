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

The forward zones end behind the arms: with its back to a wall the robot can still leave. The zone for reverse
begins there and reaches 11 cm behind the base.

Arms and a held object reach beyond the base, so the latch also stops when `l2/arms_free` is shorter
than the stopping distance or angle at the present age of the data. Heights count: the arm may pass
above a table.

**The robot turns around its wheel axle, 9 cm ahead of its centre.** Its rear swings out up to 9 cm
beyond the side of the base, away from the direction of the turn. `left` and `right` in `l2/arms_free`
cover that too. Turning on the spot is free from about 15 cm beside the base; closer, it stops in time.

- **Unseen is not free.** With an arm in front, tower and arm hide most of what is beside the robot.
  Turning towards that arm is limited to about 0.55 rad/s in "carry"; in "carry at the table" it is
  refused.
- Reverse is allowed only back the way the robot has come, at up to 0.1 m/s: 60 cm without a time limit
  while the scanner in the base sees the rear, else 30 cm and not longer than 60 s after it came.
  It remembers up to 200° of its turns; turning to and fro on the spot counts only as the net angle.

## The scanner in the base

The L2 does not see the rear. The filter therefore adds the masked scan of the STL-27L (`scan_masked`, from
`homemy_lidar_bringup`) to `l2/obstacles_near` and `l2/arms_free`
([decision](../../docs/decisions/2026-12-23-rear-protection.md)).

- It sees one height only, 0.16 m, all around. **Lower things behind the robot, such as shoes, are seen by nobody.**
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
| Clouds, arm position or monitor missing | stands, then the same |
| Stopped again within 10 s | doubles the wait, up to 30 s |
| Something was within 5 cm of an arm or 3 cm of the body and is out of sight | goes back up to 12 cm the way it came and looks again |
| Somebody stands behind it then | waits until they have left |
| No scan from the base | drives on, goes back less far |
| L2 in the wrong mode, head blocked, endless warm-up | the driver restarts the L2 |
| A program crashes | the launch file starts it again; the latch remembers that it was released |

A person is needed after switching on, and if something is still too close after going back or there
is no way back: service `stop_latch/release`. After a start by the Power button the lifecycle manager
shall call it ([decision](../../docs/decisions/2026-12-22-power-button-releases.md), not built yet). `stop_latch/state` says what the robot is doing.
`self_release_after: 0` (stages D3 and D4) switches all of this off in the latch.

**All ROS programs on the robot need `FASTDDS_BUILTIN_TRANSPORTS=UDPv4?sockets_size=4MB`.** With the
shared memory of Fast DDS, killing one program left others without data for good (found on 2026-12-22).
The launch file sets it for its own programs, like those of the arm. `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`
silently cancels it: do not set that.

## Assumed so far

Footprint from the CAD with hanging arms, 0.1 s reaction and 0.5 m/s² braking of the drive;
mask and place of the STL-27L are CAD values until the steps L3 and L4 of its contract.
