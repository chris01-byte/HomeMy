# Where a Table Approach Begins, the Robot Stands Straight

Status: in software, tried in simulation only. Corrected on the same day: in the first version the robot also came closer, and that was a mistake ([below](#no-nearer-than-in-a-room)).

## Context

An order to a table names where the approach begins, 105 cm before the edge ([contract](../../contracts/api/app-bridge.md), `start`). From there the L2 sees what stands beside and behind the place where the robot will work. The arm asks for that before it reaches back, and refuses otherwise (`zu_kurz_angefahren`).

Nav2 calls a goal reached 15 cm and 17 degrees before it. For a room that is right. Before a table the 17 degrees are not. In 17 of 17 approaches in the whole software the robot stood 11 to 16 degrees askew. So the L2 saw too little behind one of the shoulders, and two of eight orders to fetch a mug failed.

## Decision

1. **Nav2 gets a second goal checker, `at_a_table`: 15 cm like everywhere, but 3 degrees** (`nav2.yaml`).
2. **`door_path` says which one holds** (`/homemy/door_path/goal_checker`, `DoorPathNode._checker_for`), and the tree reads it with every answer, like the controller. The one for tables holds on the last half metre of a drive to where the approach to a table begins. In front of a door a path ends as well: there the usual one stays.
3. **Where the robot can turn no further, the usual one holds again.** If it has stood within 15 cm and 17 degrees for 8 s, it has arrived, and the approach begins from there as before.
4. **The mission manager says with every drive whether it leads to a table** (`/homemy/mission/to_a_table`, `std_msgs/Bool`, latched). Without that word, or with an older program on either side, all stays as it was.
5. **The arrival in front of the tables is calculated along with the long drives**, from every room to every table and several times each (`wegprobe.py --tische`, job "in front of the tables"). One drive is only one sample.

## No Nearer than in a Room

The first version (pull request 21) let the robot come within 8 instead of 15 cm of the goal. On its branch all long drives were green, and three of three orders with the arm had succeeded on the test rig. On `main`, with the same files, both drives to the kitchen table failed (`tisch`, `holen`, 8f28ab85). Nothing was touched.

- Between table and worktop of zuhause_2 there are 1.40 m. At the goal itself the arms pass the worktop at half a centimetre when the robot turns round, and for a turn the L2 wants 4 cm beside them. Where it stops with 15 cm, there are 7 cm and more. With 8 cm it went on into that corner, and whether it still got round was chance.
- Where something holds it, `door_path` lets it wait for a moment, with a path that ends where it stands. Nav2 calls such a path driven. So near to the goal the whole drive is over then, however the robot is turned: by 120 degrees in `tisch`. From there the table approach could not turn it either.

Calculated, from the kitchen door to the kitchen table, with the real planner, door rule and protection, and with the controller as it stops:

| Goal checker | Arrived, and turned to the table | Stuck or turned wrongly |
| --- | --- | --- |
| 15 cm, 17 degrees (before) | 35 | 0 |
| 8 cm, 3 degrees (pull request 21) | 19 | 3 |
| 15 cm, 3 degrees (now) | 33 | 0 |

The same as the new check counts it, from the hall to each of the three tables of zuhause_2. Arrived, out of how many:

| | Kitchen table | Desk | Wardrobe |
| --- | --- | --- | --- |
| 8 cm, 3 degrees | 16 of 22, the check fails | 22 of 22 | 22 of 22 |
| 15 cm, 3 degrees | 24 of 24 | 24 of 24 | 24 of 24 |

## Evidence

Calculated with the programs of the L2 itself (packets, filter, table approach) on its simulated device, in the kitchen of zuhause_2. How often had it seen at least 46 cm behind the shoulders, out of how many approaches, from up to 9 cm aside? Measured from the middle of the robot to the edge:

| The approach begins | 91 cm before the edge | 93 cm | 95 cm | 97 cm | 100 cm | 103 cm |
| --- | --- | --- | --- | --- | --- | --- |
| 0 to 4 degrees askew | 3 of 6 | 5 of 6 | 4 of 4 | 18 of 18 | 18 of 18 | 18 of 18 |
| 9 degrees | | | | 5 of 12 | 12 of 12 | 12 of 12 |
| 14 degrees | | | | 7 of 12 | 7 of 12 | 10 of 12 |

With 15 cm the robot has always begun 95 cm or more before the edge (17 approaches in the whole software). So it has to stand straight, but need not come nearer to its goal.

Driven with the whole software and the real arm software (arm repository 992cbab), zuhause_2, from the kitchen table to the desk, where the approach began:

| | Kitchen table | Desk | Orders |
| --- | --- | --- | --- |
| Before | 95 to 103 cm, 11 to 15 degrees askew (10 approaches) | 98 to 119 cm, 12 to 16 degrees askew (7) | 6 of 8, in 598 to 1793 s |
| 8 cm, 3 degrees, test rig | 104 to 105 cm, 1 to 2 degrees (4) | 113 to 115 cm, 1 to 3 degrees (4) | 3 of 3, in 804 to 825 s; `holen` failed on `main` |
| 15 cm, 3 degrees, test rig | 100 cm, 1 degree | 118 cm, 1 degree | 1 of 1, in 1009 s |

In all four orders on the test rig the L2 had seen 52 cm behind the shoulders at the kitchen table, and the arm took the cup at the first attempt. The last order took longer because the arm turned down nine ways to put the cup down.

With 42 cm the arm may still find a way, but it searches for minutes: in four of six tries it found none.

## Rejected

- **Closer as well** (8 cm): see above.
- **A goal further away from the table.** At 105 cm the robot can just turn round in that kitchen. Further back it cannot turn at all.
- **3 degrees at every goal.** In a room nobody needs that. Close to furniture a few degrees more may not fit, and then an order would fail that is as good as done.

## Risks and Rollback

- Where something stands close to the place where the approach begins, the robot may need up to 8 s more to arrive.
- Still open: a path that only says "wait here" counts as driven, in a room as well. With 15 cm that has not happened in any of the arrivals above.
- Way back: `to_a_table_topic` of the mission manager on a topic that nobody reads, or `at_a_table` with the tolerances of `goal_checker`.
