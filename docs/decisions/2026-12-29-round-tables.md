# Round Tables

Status: accepted, owner decision of 2026-12-29 ("Runde Tische bauen"). Built on the same day, tested in simulation only.

## Context

Until then the robot drove only to straight edges. A round table it recognised and refused. The arm session found that the arm does not need a straight edge: a straight line behind which the whole table lies is enough. With that line, 120 of 120 grasps worked at 40 calculated arrivals and tables 80, 100 and 120 cm wide (2026-12-28).

## Decision

- **The edge of a round table is the straight line that touches it square in front of the robot.** Distance, way in, way back, and what the arm hears stay as at any other table: `/l2/table_edge` is turned by 0, and its position is the point where the table comes nearest, also beside the robot's centre line.
- **The robot chooses the direction.** It takes the one in which it only has to turn and then goes straight on. Whoever has sent it to its start knows that there is room, and beside that place chairs may stand. If the arm does not reach the object from there, the robot goes around the table, no further than needed, and 0.65 m from its edge. If something stands in front of the edge, such as a chair, it looks for a free direction up to 48 degrees further to both sides, before it says no.
- **The arm has to see where its hand passes** (asked for by the arm session later on the same day). Seen in the direction in which the robot stands, the middle of the table lies at most 25 degrees outward of the object and 40 degrees inward. Otherwise the robot goes around as well, and goes back first if it is too close for that.
- **If the arm still did not get the object,** the next order brings the robot to where the middle of the table lies behind the object. Nobody has to say so: it is the same order again within 10 minutes.
- The same holds for oval tables, where their edge looks like a circle of up to 2.5 m.

Not selected: always going to the point of the edge that is nearest to the object, as the arm session had proposed. Its depth behind the edge is least there, but the robot would often have to drive sideways along the table, where the chairs are, for a few centimetres that the arm does not need. So it goes there only at the second try.

## Evidence

- **Round or straight** is told by the 5 cm strips in which the edge is found: the circle that holds most of them against the straight line that does. In 720 calculated views the circle held 1.4 to 3.3 times as many at round tables of 0.6 to 1.5 m, and 1.3 times at most at straight ones. The rule asks for 1.4 times.
- **How far away the line is** the L2 knows from the standing place to 0.2 cm on average and 0.9 cm at most, even if the table comes nearest 0.65 m beside the robot. That point itself is known to 5 cm sideways.
- Middle and radius are wrong by some centimetres, but always together, so the line does not notice.
- **Where the arm sees** the arm session calculated with 160 arrivals at tables of 0.6 to 1.5 m, most of them with high chairs. With the middle of the table up to 40 degrees inward of the object 70 of 70 grasps worked, with up to 25 degrees outward 42 of 43, and with 30 to 50 degrees outward 18 of 29. There the edge goes back on the side from which the hand comes, and behind that piece of air the wrist camera sees only the far floor. The arm stands still then and says that it finds no way. In the direction of the middle 119 of 120 worked. Within these limits 40 of 40 worked with full planning, too, never nearer than 21 mm to table or chair. Before this rule 13 of 96 of the robot's arrivals lay more than 25 degrees outward.
- **Chairs** around the table were the hard part. Their backs are as high as the table, and between two of them only a small piece of its edge shows. At first the robot took the two backs for a straight edge, then the table for a round one again, and wandered about for minutes in one of 32 calculated drives. Now nothing counts as an edge that rises above the table right at its front, a table that was once seen round is followed by the circle that is known, and on the way the robot changes its mind only if 24 of 26 clouds say so.

## Impact

| Where | Change |
| --- | --- |
| `src/homemy_l2` | `edge.py`, `approach.py`, `edge_node.py`; the guide `fahrt tisch` has a series for a round table, for whoever has one |
| [`contracts/ros/table-approach.md`](../../contracts/ros/table-approach.md) | what a table is, `/l2/table_edge`, where the robot stands, 904 no longer for round tables, and a code of its own, 907, if something such as a chair stands in front of the edge |
| Arm repository | the same rule in `contracts/flaeche.md`; it checks the grasps from the places where the robot stands |
| Protection | unchanged: governor, monitor and latch do not know what the robot drives to |

## Validation

Simulation, 2026-12-29. Nothing has been checked on the robot.

- **Without chairs** 32 of 32 calculated drives did the whole task, to tables 0.6 to 1.5 m wide with the object up to 50 degrees beside the front: there, stand, back, turn, drive off. With the object up to 100 degrees aside and starts from 0.70 m on it was 31 of 32, and once the robot said at the first stop that the arm does not reach the place ([series](../../tools/lidar_study/results/tischanfahrt.md#runde-tische)).
- **Between two to four chairs** 33 of 36. The other three it refused after 10 s, and calculated from the true places of the chairs there was no free direction at any of them. At all of the 33 there was one.
- **The same order again** 24 of 24, with up to two chairs. In 20 of them the middle of the table then lay at most 7 degrees beside the object.
- The middle of the table lay further outward or inward than the arm wants it at 9 of 96 arrivals instead of 19, and by 6 degrees at most, but for one object that lay almost in the middle.
- 0.7 cm from the measured distance at most, no touch. With twice the assumed noise 12 of 12 and 15 of 16, and at the last one there was no free direction either.
- **The whole software** with Nav2 at a round kitchen table with a chair on either side, the wall behind it, and the fridge beside: 27.8 cm, straight back, on with Nav2. The guide led a played person through the series for round tables, twice there and back, 26.7 and 27.2 cm by the lath (`tischfahrt.py rund` and `hilfe_rund`). With the same order twice and Nav2 in between, the middle lay 28 degrees beside the object at first and then 5 (`rund_noch`).
- **Straight tables, worktops, shelves, and cupboards** go as before: 40 of 40 calculated drives to each of the four, at the first try, and 82 of 82 tight starts and faults, two times seven of them at round tables. In the whole software the robot came to the straight kitchen table and to the wardrobe with an open door as before.

## Risks and Rollback

- What stands in the middle of a large round table stays out of reach, as at any table: at 0.75 m the arm reaches 26 cm behind the edge. The robot says so at the first stop (906).
- A chair that stands where the robot has to stand itself is in the way, and after 10 s the order is refused. With the other arm it stands on the other side of the object, and at two of the three refused tables that would do. Which arm shall grasp is up to the caller.
- The noise of the real L2 is not known yet, and nobody has tried a real round table. The guide has the person measure to a lath held against the table.
- Way back: `git revert`. Then round tables are refused as before.
