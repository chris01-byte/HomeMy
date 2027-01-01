# Where a Table Approach Begins, the Robot Arrives Closer and Straight

Status: in software, tried in simulation only.

## Context

An order to a table names where the approach begins, 105 cm before the edge ([contract](../../contracts/api/app-bridge.md), `start`). From there the L2 sees what stands beside and behind the place where the robot will work. The arm asks for that before it reaches back, and refuses otherwise (`zu_kurz_angefahren`).

Nav2 calls a goal reached 15 cm and 17 degrees before it. For a room that is right. Before a table it is too early. In 17 of 17 approaches in the whole software the robot stood 11 to 16 degrees askew, up to 10 cm too near to the edge. So the L2 saw too little behind one of the shoulders, and two of eight orders to fetch a mug failed.

## Decision

1. **Nav2 gets a second goal checker, `at_a_table`: 8 cm and 3 degrees** (`nav2.yaml`). The controllers take the distance from which on they only turn from the goal checker as well.
2. **`door_path` says which one holds** (`/homemy/door_path/goal_checker`, `DoorPathNode._checker_for`), and the tree reads it with every answer, like the controller. The tighter one holds on the last half metre of a drive to where the approach to a table begins. In front of a door a path ends as well, and on the way back `door_path` counts on the 15 cm: there the usual one stays.
3. **Where the robot gets no nearer, the usual one holds again.** If it has stood within 15 cm and 17 degrees for 8 s, it has arrived, and the approach begins from there as before.
4. **The mission manager says with every drive whether it leads to a table** (`/homemy/mission/to_a_table`, `std_msgs/Bool`, latched). Without that word, or with an older program on either side, all stays as it was.

## Evidence

Calculated with the programs of the L2 itself (packets, filter, table approach) on its simulated device, in the kitchen of zuhause_2. How often had it seen at least 46 cm behind the shoulders, out of how many approaches, from up to 9 cm aside?

| The approach begins | 97 cm before the edge | 100 cm | 103 cm |
| --- | --- | --- | --- |
| 0 to 4 degrees askew | 18 of 18 | 18 of 18 | 18 of 18 |
| 9 degrees | 5 of 12 | 12 of 12 | 12 of 12 |
| 14 degrees | 7 of 12 | 7 of 12 | 10 of 12 |

The same calculation from where six real approaches in the whole software had begun, 11 to 15 degrees askew: 36 to 46 cm in 34 of 36 tries. In the whole software it was 42 cm five times and 48 once.

Driven with the whole software (zuhause_2, test rig and GitHub, 2027-01-01), where the approach began:

| | Kitchen table | Desk |
| --- | --- | --- |
| Before | 95 to 103 cm, 11 to 15 degrees askew (10 approaches) | 98 to 119 cm, 12 to 16 degrees askew (7) |
| Now | 104 to 105 cm, 1 to 2 degrees (4) | 113 to 115 cm, 1 to 3 degrees (4) |

The whole fetch order, kitchen table to desk, with the real arm software (arm repository 992cbab): three of three succeeded, in 804, 811 and 825 s. At the kitchen table the L2 had seen 52 cm behind the shoulders each time, and the arm took the cup at the first attempt, after about three and a half minutes. Before, six of eight such orders succeeded, in 598 to 1793 s.

With 42 cm the arm may still find a way, but it searches for minutes: in four of six tries it found none.

## Rejected

- **Only a path that leads closer.** Built first, and without effect. `door_path` kept the path until 8 cm before the goal and told a heading further on. But it is the goal checker that ends the drive, and the controller begins to turn where that one says. The first order with it succeeded by luck, the second needed two approaches.
- **A goal further away from the table.** In the kitchen of zuhause_2 there are 1.40 m between table and worktop. At 105 cm the corners of the robot pass the worktop at 2 cm when it turns round. Further back it cannot turn at all.
- **8 cm and 3 degrees at every goal.** In a room nobody needs that. Close to furniture a few degrees more may not fit, and then an order would fail that is as good as done.

## Risks and Rollback

- Where something stands close to the place where the approach begins, the robot may need up to 8 s more to arrive.
- Way back: `to_a_table_topic` of the mission manager on a topic that nobody reads, or `at_a_table` with the tolerances of `goal_checker`.
