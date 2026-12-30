# Held, it goes back

Status: accepted (driving session, within the owner's demand of 2026-12-22 that the robot heals itself). Simulation only.

## Context

The seventh round of the counter-check drove with [out of there by itself](2026-12-30-out-of-there-by-itself.md) (f762024a). It did not get better. In the 24 homes 261 of all 435 orders arrived, 287 in the round before, still without a touch. In the first 16 homes, of the orders that are possible with 3 cm, on computers that kept up, 22 of 163 failed. Read one by one:

| what stopped them | orders |
| --- | --- |
| it had given a narrow place up and stood right in front of its own line across it: "too close to something" with 5 to 10 cm of room all round, or no way from there | 10 |
| the stop latch of the L2 was closed for 100 to 340 s, and the door rule told the robot to drive on | 8 |
| other | 4 |

The first is a fault of the change of that night. The line that closes a place for whoever plans came back to the door rule with the map, as a wall. It went by 0 to 25 cm from the axle, so no way began there, and the robot itself took it for a thing beside it. For the next order as well.

The second is older. Three things can keep the robot from going back. They were found by playing recorded drives back to the rules:

- Behind a passage the edge of a table had passed for a door handle, 28 to 98 cm behind the wall. So the passage seemed to last until 1.4 m behind the wall, and before going back the robot waited for it to be measured afresh. It lay behind it.
- After going back 3 cm the motion gate held it for a moment. Then it had forgotten the other 27 cm.
- By its own reckoning it had room, so nothing told it that it was stuck. Closer than 3 cm to something the L2 lets it neither drive on nor turn, only go back.

The way back was free, with 4 cm and more.

And one thing that had been taken for given: "points in the air". In home w4_3 the planner found no way for over a minute through a passage of 80 cm. In its map stood 25 single cells, 9 of them more than 6 cm from anything real, four in the middle of that passage. The L2 shows one to three such points per cloud, each marks a cell, and one is enough to close the passage for a circle of 26 cm. When they went, the way was open again, for some seconds. That also is what makes ways jump by metres: 36 of 80 orders with such a jump had failed in round 5.

## Decision

1. **Held by the L2 for 4 s although it is told to drive, it goes back** (`DoorPathNode._barred`). A clear way opens the stop latch after 2.5 s. If data had been late, 12 s. Not when something is behind it.
2. **It keeps the rest of its way back** (`WayBack._still_behind`, `_driven_there`). What it has gone back counts: never more than 30 cm from where it was stuck first.
3. **A door that lies behind it need not be measured afresh.** After 5 s the localization is good enough. Between the posts it is not.
4. **After going back twice in vain it looks for another way out** before it tries that again. And when it stands for good it says why, every 10 s.
5. **Its own lines are no things** (`DoorPath._without_lines`). After it has given a place up, a way begins at least 32 cm from the line, and on this side of it. "Too close to something" needs a wall of the map, or four points of a sensor, within 26 cm: a single point in the air was enough before. A new order gets its full 20 s.
6. **The planner leaves out single cells** (`denoise_layer` in `nav2_with_l2.yaml`, Nav2's own filter). A cell of the global costmap without any occupied neighbour does not count. Groups of two stay: 18 of 18 belonged to real things in w4_3, 55 of 63 in w1_6. Only for whoever plans a way. The motion gate, the stop zones of the L2 and the door rule work with the sensors themselves, as before.
7. **It leaves a narrow place alone only for an easy way** (`another_way.EASY`). [Until now](2026-12-29-another-way-round.md) any way round that was at most 3 m longer would do, also one through the next narrow place. Now the way round needs 72 cm on the map everywhere. If the place is narrower than 66 cm, or the robot was stuck in it twice, any way will do, as before.
8. **In front of a door it goes on facing it while it finds no line** (`DoorPath._stands_before`). Whether one fits is often a matter of 2 mm, and the next look may find it. It had been sent back to the path along the hall each time, turned away from the door and back again, and while it turns no look counts. After eight looks from the same place in vain it goes back for another run at it (`DoorPath.faced`, `FACES_FOR`): 8 cm beside the line and askew no further look helps.
9. **"Too late, only back leads on" does not count once the true outline has found a way on** (`DoorPath.result`). The robot followed that way for two seconds, went back 20 cm, and began again.

10. **A door leaf hangs at the post, on a wall of the map, and ends at its opening** (`where_handles_are`, `on_a_wall`). On an open leaf the robot supposes a handle until the L2 has shown it, for its own arms may hide it. But the wall of a hall passed for such a leaf, because it ended at the door of the next room, and so did the side of a laundry basket that is new since the map was made. Now a surface that goes on through the opening, in the scan or on the map, is a wall. And without a wall of the map at its hinge, or with more than 7 cm to the post, nothing is a leaf.
11. **No pirouettes** (`true_shape.ROUND_FOR_IT`, `ROUND`). Between the posts of a door the path met the threshold 11 degrees askew. The search left it for a way that turned by 399 degrees to meet it square. After the first 140 the robot stood askew beside the leaf, for good. A way that turns by more than 120 degrees is taken only if the path does not even fit with 3.6 cm, and none that turns by more than 360. Nor is one taken that has no more room than the path.
12. **Going back and on again does not make it forget the way behind** (`WayBack._driven_there`). Only the last piece that it had driven forwards counted. After three tries at a door that was 4 cm: "no way back". What it has gone back and driven once more, within 4 cm, belongs to the same way now.
13. **Without room to turn onto its way back it first goes straight back** (`WayBack._straight`), as it looks at that moment, 15 cm at most, and only where it has just come: within 3 cm and 8 degrees of its own way. It stood 2 cm from the footrest of a wheelchair and looked 4 degrees past its way. Turning onto that would have brought its hand nearer, so it did not go back at all.
14. **A scan is only compared with what the wheels said at that moment** (`DoorPathNode._wheels_at`). While an answer was worked out, only the last tenth of a second of the wheels was kept. A scan from before that was compared with where they were by now, up to 6 degrees further. That looks like wheels that spin. Now two seconds of the wheels wait for it, and a scan for which nothing is left is not compared.

The limits of the owner stay: 3 cm between furniture, 30 cm back at most on its own way.

## Evidence

- Home w3_3: the real robot stood beside the table for 290 s, for two orders. Its way back was free: 3.1 cm where it stood, at least 4.2 cm behind it. Played back, the passage behind it counts until 1.43 m behind the wall, it stands at 0.79 m, and cannot measure it. What the door rule really decided there is not in the recording. From now on it is: the robot says why it stands.
- Whole software with a stop zone 1.5 cm wider than it is, so that it is held beside that table: arrived in 70 s after three times back.
- Home w4_3, from the hall to the nursery, whole software: before, "no free way" from 60 to 142 s and the order failed after 305 s on GitHub; on the test rig the same. With the filter the passage stays open, and it arrived in 138 s after 6.9 m.
- Orders that are possible with 3 cm, rounds 5 and 6: 7 of 36 arrived in which the robot had left a narrow place alone, 505 of 551 of the others. Many of the first are hard in any case. But the logs show the same door left alone up to 9 times in one order, to and fro.
- The two last points come from an invented home (home 40, calculated): a bathroom behind a door of 68 cm, with a handle 55 cm behind the wall. Before, it turned to and fro in front of it for 70 s, went back four times between the posts, and had not arrived after 300 s. Now it arrives at the first attempt in 203 s, with a mug in 191 s. In the counter-check it had gone back like that in the middle of a drive 9 times in round 6 and 6 times in round 7.
- Point 10 comes from home w3_4, a hall 71 cm wide beside a laundry basket. In rounds 6 and 7 all six orders to the bathroom behind it failed. The small LiDAR measured 70 cm, 4 cm on each side, and yet the search found no way: 5 cm in front of the wall stood the supposed handle. Three times in vain, and the robot closed the place for whoever plans, although no other way leads there. Played back without that handle the search finds the way at once. In the recording of that drive 167 handles were supposed on that wall, now 7, and on the basket none. Whole software: through the hall in 45 s, before not at all. It did not reach the bathroom yet: 2 m further on a toy car leaves the base of the robot 3 cm.
- Point 11 comes from the 100 invented homes, calculated (GitHub, a1293d5b): 593 of 598 drives arrived, no touch, and four of the five that did not ended between the posts of a door of 68 cm. The last complete round before (77fa00e6) had 586 of 596.
- The calculated drives now feel a threshold as the robot does with its gyro. Before, they drove as if it had none.
- Point 12 comes from the eighth round itself. In home w4_2 the robot stood 2 cm beside a post for three orders, in w5_4 between a chest and a wall for two. Played back, it knew 4 cm of its way there, or none. Now it knows 29 cm in the one and 22 to 32 cm in the other.
- Calculated drives through seven invented homes with points 1 to 10: 31 of 31 arrive, 2.1 cm and more. Their doors have real handles.
- Point 13 comes from the eighth round, home w4_3: two minutes in front of that wheelchair, order failed. In the first 16 homes the robot said 16 times "there it would come closer to something"; in 10 of them the way straight back was free for 6 cm and more, by the true furniture.
- Point 14: in rounds 6 to 8 the robot reported 60 times that its wheels spin. 38 of those times it had in truth just turned by more than 4 degrees or driven more than 3 cm. Of the 38 orders of round 6 that failed although they were possible, 6 had such a false alarm. Calculated on a recorded track (home w1_4), with scans that come 0.3 s late and answers of 0.3 to 1.5 s: before, a false alarm in 29 of 30 tries, now in none. Real spinning is still noticed, in the test within four seconds.
- Seven invented homes, calculated with point 13: 33 of 33 arrive, 2.1 cm and more.
- Each case is held by a test.
- How much of this helps in whole homes only the eighth round can tell. The change of the night before looked good on the test rig as well.

## Rejected

- **"What is longer than 45 cm is no handle."** In home w3_3 the edge of a table counted as one. A line past a handle keeps 4 cm, so the robot left a way with 8 cm for one close to the table, with half a metre free on the other side. Left out of the handles, nobody looked at the edge any more: for the line through a door the true outline trusts the door rule. In an invented home a hand with a mug touched a coffee table (calculated drive, home 1). It was in daf4fc9f for a quarter of an hour, and no result of that commit counts.

## Risks and Rollback

- Somebody who stands in front of the robot for more than 4 s, within 5 cm, makes it go back up to 30 cm. It does that slowly, on the way that it has just come, and not when the L2 sees something there.
- Something so thin that it marks one cell only, seen from far away, does not turn a way aside at first. From nearer it marks more, and the door rule sees its points in any case.
- Way back, each on its own: without `denoise_layer` in the list of plugins; `BARRED_FOR = 1e9` and `IN_VAIN = 1e9` in `door_path_node.py`; `SEES_IT_BY = 1e9` in `door_path.py`; `EASY = ROOM` in `another_way.py`; `_stands_before` returning False, and the line for `too_late` in `DoorPath.result`; `FACES_FOR = 10**9` in `door_path_node.py`; no `walls` for `where_handles_are`, and `beyond` empty there; `ROUND_FOR_IT = ROUND = math.inf` in `true_shape.py`; without `beside < 0.04` in `_driven_there`; `STRAIGHT_BACK = 0.0` in `door_path.py`; `self.at` instead of None in `_wheels_at`.
