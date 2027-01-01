# Straight Between the Posts, Time for the Stop Latch, and One View Alone Closes No Door

Status: in software, tried in simulation only. Three faults of narrow doors, all found on 2027-01-01. None depends on a home, a door or an order.

## Context

**An arm brushed a wall.** On the way out of the bathroom of zuhause_3 (`andere_wohnung`, pull request 22) the robot was 7 degrees askew between the posts. That door is 68 cm wide, so 3 cm are left on each side when it stands straight, and it has a threshold of 5 mm. The small LiDAR looks at 16 cm and saw 12.5 mm beside the arm. Then the right drive wheel left the threshold while the left one still stood on it. That leans the robot by 0.7 degrees, and at its shoulders, 1.12 m high, this is 13 mm.

It was no exception. In 22 drives through the same door (seven long drives on GitHub and two on the test rig) I worked out from the recordings how near the arms came, with the lean: 0.4 mm where it brushed the wall, then 3.9, 6.8, 7.3 and 10.5 mm. The median is 19 mm.

Why it was askew: it goes round the handle of the open leaf and has 30 to 40 cm left to come back to the middle. Everything comes a little late, so part of that was still to do between the posts. There it went on steering back to the line, and that turned it further askew.

**An order failed in front of a clear way.** Twice in about 160 long drives (`ausfall` and `andere_wohnung`, branch of the arm session) the stop latch of the L2 closed beside a door handle and stayed closed until the order failed. The latch opens by itself in front of a clear way: after 2.5 s, and after twice as long each time that this has not helped, up to 30 s. But it must be asked for the same direction all that time. `door_path` knew only the first 2.5 s. After 4 s it wanted to go back again, the latch began to wait anew, and both did so for 100 s.

**A door was too narrow after a single view.** In the calculated drives through invented homes 4 of 251 orders to a door of 68 cm did not arrive, and in three of them the robot stood in front of the door and called it too narrow. Once, seen from 1 m beside it, that door had been 62 cm wide instead of 69 or 71. A narrower view counted at once, for until then an edge might have been hidden. A wider one did not count, for an edge might be hidden now. So that one view held for the rest of the drive. This is an old fault. Until then it had not shown, for the calculated drives on GitHub always had the same random numbers, and what looked like many runs was one sample.

## Decision

1. **Between the posts the robot only turns straight** (`turn_straight`). From 10 cm before its arms come between the posts on, the path no longer leads back to the line. It bends into the direction of the door, just where it meets the line if that is near enough, and at the latest 7 cm behind the front of the wall. What is left beside the line stays until the arms are out again. The path is not worked out anew for this, only put straight.
2. **Before that it comes back to the line in time:** in front of a narrow door it is there when the arms come between the posts, not 20 cm later (`ease_in`, `narrow`).
3. **Askew where a drive wheel leaves a threshold, the motion gate keeps as far from the posts as that leans the robot:** up to 13.5 mm from 2.5 degrees on, instead of 5 (`Limits.leans`, `Margin.in_a_door`). It stops before it can touch, goes back and comes again. Straight it may still come as near as the owner has allowed. This is stricter than before, never less.
4. **`door_path` waits for the stop latch as long as that takes** (`DoorPathNode._barred_for`). It counts as the latch does, and until then it asks for the same way on. Nothing in the program of the L2 changes, that is frozen.

5. **One view alone makes no door more than 2 cm narrower** (`DoorPath._believes`). The next one has to say the same, unless the robot is right in front of the door. And a door that seems too narrow for the robot is wider after all if three views in a row say so, seen from in front of it.

## Numbers

The bathroom door of zuhause_3 in the whole software. How much room was left at the arms, with the lean, worked out from the recordings:

| | Least | Next | Median | Askew 5 cm behind the front of the wall, on average and at most |
| --- | --- | --- | --- | --- |
| before, 22 drives (14 on GitHub, 8 on the test rig) | 0.4 mm, it brushed the wall | 3.9 mm | 18.8 mm | 3.0 and 11.4 degrees |
| now, 16 drives on the test rig | 12.7 mm | 14.9 mm | 21.6 mm | 0.8 and 2.9 degrees |

The 16 long drives on GitHub, with the rule of `main` and with this one, 50 drives through narrow doors each: at least 17.2 mm now and 9.2 before, median 21.9 and 20.8, and all drives together as long as before (8008 and 7896 s).

The three lengths of point 1 come from a small model of the last 30 cm, with the delays of the whole software. It starts where the robot had really been in 15 of those drives. How much room is left at the arms, with the lean:

| | Least | A tenth has less than | Median |
| --- | --- | --- | --- |
| before | -1.5 mm, it touches | 4.3 mm | 13.9 mm |
| straight from 18 cm on | 8.7 mm | 15.5 mm | 20.8 mm |
| straight from 10 cm on (now) | 17.2 mm | 20.7 mm | 22.9 mm |

From 6 to 12 cm the result is the same, so nothing depends on the exact value. Earlier is worse: then more is left beside the line.

Calculated, four doors of 68 cm with a threshold in two homes, with the real planner, door rule, protection and stop latch:

| | Before | Now |
| --- | --- | --- |
| Arrived | 27 of 27 | 35 of 35 |
| Time of a drive, median | 54 s | 55 s |
| Nearest in one of the doors, with the lean | 11.6 mm | 17.4 mm |
| The nearest twentieth came closer than | 14.5 mm | 18.1 mm |
| Askew 5 cm behind the front of the wall, on average and at most | 1.2 and 3.7 degrees | 1.0 and 2.0 degrees |

The calculation is kinder than the whole software: there the robot comes back from the handle later. So the test rig counts for more.

## Limits

- The lean counts for a threshold of 5 mm, as the owner has measured them, and for a robot that stands on two rigid drive wheels 40 cm apart. A higher one leans it further.
- The robot does not know beforehand whether a door has a threshold, so the margin holds in every measured narrow door.
- A way of its own through a door (`true_shape.py`) does not plan for the lean. There only the motion gate knows of it.

## Back

Revert the merge. Each of the five points also works without the others.
