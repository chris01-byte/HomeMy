# Points in the air beside edges, seen by the L2

Status: accepted (owner, "L2 absichern", 2026-12-28).

## Context

A beam that hits an edge with one part and what stands behind it with the other can measure something in between: a point in the air. LiDARs do that more or less. The manual of the L2 says nothing about it: it measures the time of flight of pulses of some nanoseconds, and neither the width of the beam nor edges are mentioned (checked on 2026-12-27). Ours has not arrived yet. The simulated L2 knew noise, lost packets, and a blocked head, but its edges were clean, and so was every number that came from it.

With every second ray beside an edge in the air, 21 of 51 virtual drives failed, and 5 if only edges with no more than 0.5 m behind them do that. The robot stopped in a narrow door: beams that graze its own tower and hit the post 9 cm beside it end in between, and two such points are enough for the stop latch. Even with every tenth ray, 16 of 347 tests failed. In two simulated homes 398 false obstacles lay in free space on average, where they can close a door for the path planning. The driving session found the same for the small LiDAR in the base ([decision](2026-12-28-points-in-the-air.md)).

## Decision

1. **A point counts only if a ray beside it confirms it** (driver, `apart: 0.06`): that one ends no more than 6 cm nearer or further, or the next two are in a straight line with it, as on a worktop that the rays graze.
2. **A ray that passes the robot itself too closely does not count** (filter): by less than 1 degree at the fixed body (`beside_body`), by less than 1.3 degrees at arms and held object (`beside_arms`). Those are the two rays that an edge can spoil. A place counts as seen only if its whole cell of 5 cm is; else what stood there is remembered.
3. **An obstacle needs 5 points** of the last 2.5 s in its cell and those around it (filter, `lonely`). A pole of 2 cm gets 8 from 3 m away.
4. **Every test, every virtual drive, and the whole simulation have the rough L2 from now on:** each of the two rays beside every edge ends in the air half of the time. That is as bad as it can be with a beam as wide as two rays are apart.
5. **`python3 -m homemy_l2 messen luft` counts them on the real one** in commissioning stage D2.

Not selected: a margin of some centimetres around the fixed body (the tower front is 1.5 cm behind the L2, it would have hidden the edge of a table right beside the robot) or around the arms. For half a day the arms had one of 2.5 cm. The hanging arm is only 25 cm from the L2, so that was 6 degrees. A post 40 cm beside the robot disappeared behind it, and when the robot turned with a bottle in the other hand, the bottle touched the post in 3 of 8 drives. Also not: two confirming rays instead of one (a door handle or the edge of a table top would be lost from 1.5 m on), and more points for the stop zones (every stop would come later).

## Evidence

With every second ray beside an edge in the air, before and after:

| | before | after |
| --- | --- | --- |
| Whole software, "Zuhause 2" | does not even set off: "an obstacle is right in front of the robot" | five rooms and all doors on the way, without help |
| To the kitchen | never | 81 s; 79 s before and 81 s after with clean edges |
| Virtual drives of the test suite | 21 of 51 fail | all pass |
| Tests without ROS | 60 of 347 fail | all pass, with clean edges as well |
| False obstacles in free space, two simulated homes, 16 places | 398 on average, 666 at most | 3.3 on average, 29 at most |
| Points in the air in a cloud, one box in a room | 14 of 6890 | 0.8 |
| Turning beside that post, a bottle in the hand, 8 starts | keeps 7 cm (clean edges) | keeps 7 cm, with clean edges as well |
| A round table, 16 starts | declines (clean edges) | declines after 2 s. Before a rule for it, single clouds showed it straight, and it set off 8 times |
| Real surfaces of robot and arms, 68 arm poses | | no point of the robot left over; edge of a table still right to 3 mm when standing |

The virtual drives at obstacles, doors, tables, and worktops are repeated with it as well ([drives](../../tools/lidar_study/results/testfahrten.md), [tables](../../tools/lidar_study/results/tischanfahrt.md)).

## Impact

No interface changes. `/l2/points` lacks the points that no ray confirms. The filter takes 33 ms for a cloud on one 2.1 GHz core, before the three rules it took 37, and one comes every 115 ms. At first the rules had made it slower, 47 ms and up to 120 at a table. Now it computes what it needs several times only once, with the same results to the last digit, and asks once for every cell instead of every point whether the L2 can see it. When it starts it needs half a second for a map of its own outline.

## Risks and Rollback

- How rough the real L2 is, nobody knows. If more false obstacles are left than in the simulation, `messen luft` says so before the first drive.
- Right beside its own outline the robot sees less. What comes there was seen a little further out before, and is remembered.
- With twice the noise (2 cm, what Unitree allows) and points in the air, 27 of 28 virtual drives pass and no more false obstacles are left. Only a door handle half a metre ahead is not seen reliably any more, and that was so before.
- With brakes half as strong as they have to be and without the speed governor it now tries a second time in front of a hidden post, comes as close as the first time, and then calls for a person. With normal brakes it keeps 10 cm, as before.
- Way back, each on its own in `l2.yaml`: `apart: 100.0`, and `0` for `beside_body`, `beside_arms`, and `lonely`.

## Validation

`test_protocol.py`, `test_obstacles.py`, `test_measure.py`, `test_drive.py`, and everything else with the rough L2 as its default.
