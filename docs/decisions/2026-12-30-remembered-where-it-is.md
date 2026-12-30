# What the L2 Remembers Stays Where It Is

Status: accepted (owner, 2026-12-30: secure the way back). Built on the same day, tested in simulation only.

## Context

In the independent test (24 homes, 435 orders, 2.3 km) one touch was left. The robot went back 30 cm out of a door, and the back of a hanging arm caught the corner of a console ([homes from others](2026-12-29-homes-of-others.md)). The filter does look behind the arms, with what the L2 has seen before. It said that 80 cm were free.

The recording of that drive shows why. A threshold of 5 mm had turned the robot by 26 degrees, while its wheels counted 6 the other way and 11 cm too much. What the L2 has seen is remembered in the odometry frame, so the plate lay beside the way back instead of in it. With the true track the same filter finds 18 cm, then 9, then 3, and the robot stops in time.

It was no single case. How far off lay what had been seen beside an arm 30 s before, along the 77 recordings of that test (19 h):

| | half of the time less than | 99 % less than | at most | more than 3 cm |
| --- | --- | --- | --- | --- |
| by the wheels alone | 2.6 cm | 24.1 cm | 95 cm | 46 % |
| with the gyro | 0.6 cm | 7.4 cm | 46 cm | 1.9 % |
| put right by the small LiDAR | 0.5 cm | 1.9 cm | 3 cm | 0.03 % |

A margin of 3 cm means little then. The gyro (`use_imu_fusion`) notices the turn, but not that the wheels slip: with it alone the filter would still have said 80 cm at the console.

A second cause came to light in the other tight ways back. What was hidden from the L2 was remembered only within 25 cm of the robot, but it goes back up to 60 cm. A door handle was 35 cm behind an arm for some seconds, was forgotten, and then was behind that arm again, 15 cm away (home w3_6). The runner of a rocking chair, 7 cm high and so below the small LiDAR, went the same way (w1_6).

## Decision

1. **The small LiDAR puts the wheels right for everything that the L2 remembers** ([`footing.py`](../../src/homemy_l2/homemy_l2/footing.py)). Each scan is laid on an earlier one until its rays end on the surfaces that this one has seen. Where these hold nothing, as along a smooth hall, the wheels count alone. While they stand, so does the robot. No new part and no new package, 1 ms per scan.
2. **What the L2 cannot see now is remembered within 90 cm of the robot's centre**, for as long as before: 60 s of driving, 5 min of standing. That is simpler, and the filter became faster by a tenth.
3. **On the way back that `door_path` measures no arm swings against what only the L2 sees.** The robot turned by more than 10 degrees on 124 of 396 such ways. Without room it steers by 4 degrees on 10 cm at most, enough for a narrow door, and an arm swings out by 1 cm then. It does not stand still for that.
4. **The filter says so when the wheels were wrong** by more than 3 cm or 5 degrees (log, and `slipped_mm`, `slipped_deg` in `/diagnostics`).

Not selected:

- A wider margin behind the arms. The governor already stops the robot when less than 8.6 cm are left there.
- To forget everything after a slip. Then nobody would know what is behind the robot, just when it has to go back.
- To let it find the age of a scan by itself. The middle of a scan is older than its stamp by half a turn of the scanner and the way to the computer. 0.06 s is assumed (`scan_late`); being wrong by 0.05 s costs 6 mm at 0.12 m/s.

The rest of the robot goes on with its own position. For the localization and the door rule the driving session decides.

## Evidence

- **The console once more:** the recorded track, seen by the calculated L2. With the wheels alone 80 and 72 cm just before the touch, with the scan 18, 14, 9, and 4 cm. The robot would have stopped 7 cm before it.
- **48 drives past something at arm height, turned there by a threshold, then back** ([results](../../tools/lidar_study/results/testfahrten.md#von-einer-schwelle-verdreht-dann-zurück)): with the wheels alone 4 touches and 8 that came closer than 1 cm, with the scan no touch and one at 9 mm, which had been that close before it went back. Where 30 cm were free behind it, it went back 21 cm on average instead of 25.
- **Is it stricter? No, it stops the robot for nothing less than half as often.** The old and the new filter saw the same 24 tight places of 16 homes, chosen at random from the recordings: in 278 instead of 697 cases one of them called a way blocked that was free (creeping, arms ahead, turning to each side, back; 5184 clouds). In 237 clouds something was so close behind that it had to stop. In 22 of them (before: 21) it took 9 to 10 cm for free, and it would have touched after 6.4 at least.
- **Whole software, home w6_3,** 30 m in 10 minutes, seven times over that threshold: in the end the wheels were 2.6 m and 77 degrees off, put right 2.5 cm and less than a degree, never more than 3.3 cm. No touch.
- **The bedroom behind that threshold stays hard.** The door leaf stands half open there and leaves 71 cm. From the hall or the kitchen the robot got in 2 of 5 times with the old filter, and in none of 3 with the new one: chance, as far as the recordings show. Where it was held it really stood 3 to 4 cm from the leaf or a post, and on the same tracks the new filter holds it no more often than the old one.
- **What might confuse it:** people walking around the robot, points in the air at every edge, and a tenth of the rays missing make less than 1 cm (calculated). Carried away to somewhere else it began anew in 262 of 269 cases; the other 7 looked the same, and for that there is `/homemy/localization/moved`.
- **The other series**, such as 320 random drives and doors with full hands, were driven together with the averaging that came right after (`2026-12-30-three-centimetres.md`): no touch.
- **Computing time:** 33 ms per cloud instead of 37 beside a rack in a narrow hall, 34 instead of 38 in a crowded room with both hands full.

## Limits, Risks, and Rollback

- What the L2 has never seen, such as something behind the robot when it was switched on, stays unknown.
- Along a smooth hall whose ends are out of reach slipping wheels go unnoticed in the direction of the hall, as before.
- Whoever stood beside the robot and went out of sight there may count for up to a minute of driving, now within 90 cm instead of 25, until the L2 looks there again.
- The scan of the real STL-27L is spread over a turn, and its noise and stamp are assumed. Step L3 of the [LiDAR commissioning](../../contracts/hardware/lidar-commissioning.md) measures them. `slipped_mm` has to stay below 20 while the robot turns on the spot; more means that `scan_late` is wrong.
- Way back, each on its own: `wheels_alone: true` in [`config/l2.yaml`](../../src/homemy_l2/config/l2.yaml), `OUT_REACH` in `obstacles.py`, `SLIGHT = 1e9` in `latch.py`.
