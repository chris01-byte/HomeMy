# Three Centimetres Are Three Centimetres

Status: accepted (owner, 2026-12-30: average several measurements). Built on the same day, tested in simulation only.

## Context

The arms keep 3 cm from everything. But one measurement of the L2 is off by 1 cm (assumed), and the protection stopped the robot for what became of its measurements, not for what was there. The filter takes the mean of all points in a cell of 5 cm. A wall that lies on the border of two cells was cut in two, and the nearer half held only what had been measured too near. One such border runs 35 cm from the middle of the robot, 4 cm beside its arms, just where a wall is when the robot passes it with the least room.

So an arm was let past a wall from 3.8 cm on only; at 3.6 cm in 15 of 100 clouds, at 3.4 in none. The counter-check calls an order possible that leaves 3 cm everywhere, and the robot stood there.

## Decision

1. **Two halves of one surface get one mean** (`halves_together` in [`obstacles.py`](../../src/homemy_l2/homemy_l2/obstacles.py)): two neighbouring cells whose means lie less than half a cell apart across their border. Where a surface goes on through a cell, its mean lies in the middle of it, so table tops, edges, and corners stay where they are. Both still count as a point each, for one point alone does not hold the robot. What are only stray points of a surface beside them has to be found out before, and goes. In the first version it stayed: the top of a table lies on the border at 75 cm, its two halves became one below it, and nothing at the height of the stray points in front of its edge told that they were none. The robot stopped hard up to 4 cm too early, in 10 of 18 approaches with the real stop monitor (corrected on the same day, found by a ROS test).
2. **Where an edge ends, the place that an arm hides stays known to its end** (`_ends`). The mean of a cell lies up to 2.5 cm from the end of an edge, and in every view somewhere else. Until now one mean of all views was kept. It went away from the corner of a plate the more of it an arm hid, and without the noise of the halves nothing made up for that: on the first try the arm came as close as 6 mm. Now the view with the most points stays, and where the surface does not go on into the next cell, the one that lies furthest out. Across the edge all of them lie where their mean does, so a wall does not come nearer by that.

Not selected:

- **To average neighbouring rays of the small LiDAR once more.** It arrives averaged over five (`near_smoothing_m`). Nine more let an arm past at 3.4 cm in 93 instead of 92 % of the scans.
- **To average neighbouring rays of the L2** in the driver. The filter takes the mean of all rays that met a cell within 2.5 s, mostly 25 to 80 of them. Averaging some of them before gives the same mean.
- **Smaller cells.** Fewer points in each make every mean noisier, and the filter slower.
- **The views furthest out to every side.** They kept the corner as well, but of a wall they kept what had been measured nearest to the robot, and it was held for nothing more often than before.
- **Both ends of every piece of a surface.** In a crowded room the filter remembered 4000 points instead of 1700. It took 118 ms per cloud while the whole software was running, more than there is until the next one, and the robot stood for 50 of 160 s because its data came too late.
- **A smaller margin.** 3 cm is the owner's limit. The robot in fact kept 4, and nobody had asked for that.

## Evidence

- **Beside a wall an arm is let past from 3.2 cm on**, before from 3.8; at 3.0 cm in no cloud, before and now ([table](../../tools/lidar_study/results/testfahrten.md#3-cm-sind-3-cm), series `vorbei`). A door handle or a thin post fills only one or two cells, and little changed there.
- **In front of a table** the real stop monitor had to stop the robot hard in none of 18 approaches at 0.3 m/s, with the filter of the day before in 2. Standing 6 to 9.5 cm in front of the edge it sees something nearer than 5 cm in 34 % of the clouds, before in 38: while the robot drives, the points of a cloud are up to 3 cm too near, and they are remembered for 2.5 s.
- **94 drives close past an edge or a door handle, then turning to and fro** (`kanten`): no touch, 2.9 cm at the closest, before 2.0. It turned by 65 degrees on average, before by 69.
- **24 tight places in 16 homes of others**, the same recorded tracks for every state: one of the five rules called a way blocked that was free in 230 cases. Before this change it was 278, and before the [positions were put right](2026-12-30-remembered-where-it-is.md) 697. 139 of the 230 belong to one door whose posts stand 3.1 cm beside the arms. Something too close behind went unnoticed in 11 of 237 clouds, before in 22.
- **The hard door of home w6_3**, whole software together with the present state of the driving session, which had changed as well: from the hall into the bedroom at the first attempt, 213 s, 4 cm at the closest. Before it got in 2 of 8 times.
- **A crowded child's room with a pram, both hands full** (home w2_4, 1000 clouds against the true surfaces). Where an arm had less than 6 cm ahead of it, the filter noticed it in 72 instead of 27 of 100 clouds, and where it could turn by less than 9 degrees in 86 instead of 71. It held for nothing in 20 clouds instead of 1.
- **The other series**, such as 320 random drives and doors with full hands, were driven together with [the third change of the day](2026-12-30-back-on-the-way-it-came.md).
- **Computing time:** in that room 37 ms per cloud, before 34, and 38 before the positions were put right. With the whole software running it took 82 to 97, the filter of the day before 85 to 102.

## Limits, Risks, and Rollback

- The noise of the real L2 is assumed. The filter measures it while it runs (`noise_mm`), and step D2 of the [plan](../../hardware/l2-mount/INBETRIEBNAHME.md) writes it down. **What is written here holds for 1 cm.** With 1.5 cm an arm is let past a wall in half of the clouds at most, even at 4.4 cm, with 2 cm in none, as before this change. That is safe, but too strict for narrow homes. The plan already says: above 1 cm the test drives have to be done again with the measured value.
- The robot now passes nearer to things than before, down to the 3 cm. What was a hidden reserve is gone.
- The free end of a thin thing that the L2 sees now, such as the tip of a door handle, still lies up to 2.5 cm further out than the filter knows.
- Way back, each on its own: `halves_together` returning its input; in `_ends` only the view with the most points.
