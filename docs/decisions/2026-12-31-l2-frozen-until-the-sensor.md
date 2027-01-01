# The Software for the L2 Stays as It Is Until the Sensor Is Here

Status: accepted (owner, 2026-12-31: "L2 einfrieren").

## Context

The L2 is ordered and has not arrived. The reader has decoded a public recording of a real one ([2026-12-22](2026-12-22-own-l2-driver.md)), everything behind it has only ever seen a synthetic one. How much the real one scatters, how many points in the air it makes beside an edge, and how late its clouds come is assumed.

The day before, the owner had stopped [rules for single cases](2026-12-30-general-rules-then-the-real-robot.md) in the driving software: first something that holds in general, then the real robot, and fine-tuning there. The next rule for the L2 would have been one of those. In a round through strange homes an arm seemed to pass the seat of a chair at 0.7 cm. Calculated with the true shape of the arm it was 3.8 cm to the seat and 2.8 to the backrest.

## Decision

1. **The state of 987f6ff stays**, with everything in `src/homemy_l2`, until steps D1 and D2 of the [plan](../../hardware/l2-mount/INBETRIEBNAHME.md) have measured the real sensor.
2. **It changes for three reasons only**, the same as the driving software: something was touched or could be, a plain fault, or a decision of the owner.
3. **What the others build on stays, too:** the topics and actions of the [README](../../src/homemy_l2/README.md) and the contract for [table approaches](../../contracts/ros/table-approach.md).
4. **With the sensor the plan goes on.** If D2 finds more than 1 cm of noise, the test drives are repeated with the measured value (`--rauschen`) before anything else changes.

Put off until it is in the way on the real robot:

| what | what the robot does today | where to look |
| --- | --- | --- |
| Something that stands out by less than 3 cm right beside a leg or a post, such as a backrest, while the robot manoeuvres between furniture | The L2 leaves it out there, for the small LiDAR guards the leg. A rule is drafted: then everything counts that the arm would pass at less than 2 cm. At the 27 tightest passes of round 11 it held the robot in 1 of 1836 clouds more going ahead and in 18 more turning | first supervised orders between furniture |
| Turning on the spot after more than 5 min beside something at the height of the elbow that only the L2 sees, such as a bag on a hook or an overhanging board | What an arm hides it has [forgotten by then](2026-12-29-edges-beside-the-arms.md), and only what is ahead of the arm still counts. In set B it came to 1.7 cm instead of 4 beside a gym bag, after 9 min in a hall where it did not get on. A hanging arm swings out by 2.8 cm at most, and 3 cm is the least it stands beside anything: by calculation it does not touch | wherever the robot waits for long, for example beside a worktop |
| Somebody who stood within 6 cm of a hanging arm and left while the robot stood there | What an arm hides is remembered for [up to 5 min](2026-12-29-edges-beside-the-arms.md). Calculated, with that person on the left: the robot turned left at once and drove straight on after 3 s, but to the right it turned only 9 to 12 degrees and stood there until the calculation ended, 42 to 75 s. After less than 20 cm back it turned on. A way out comes from the driving session, whose own memory did the same: what stood on legs that the small LiDAR has seen, too, is forgotten as soon as that one looks through there | when people walk past closely: does it stand there for minutes? |
| Clouds that come late again and again while it creeps to a table | After 3 s without getting on it stays where it stands if the arm reaches the object from there. On an overloaded computer that was 35 and 39.6 cm from the edge instead of 28 (driving session, 2026-12-31). One late cloud does no harm: it waited 3 s and stood at 28 cm in 5 of 5 calculated approaches | first approaches to a table, and the age of the data in D2 |
| Taking something from a table with less than about 1.40 m free in front of it | The arm wants to know 0.5 m behind its shoulder; with 42 cm it found no way in four of six tries ([driving session](2027-01-01-where-a-table-approach-begins.md)). The L2 sees that only on the way there. With 1.40 m free the robot can just turn 1.05 m before the edge, and from there it knows 52 cm (whole software). Where it had to begin at 0.91 m it knew 32 to 37, and the arm refused. A way is calculated: it looks around at its start, 45 degrees to the left and to the right, before it drives on. That gives 51 cm even with 1.20 m free and takes some 15 s, one more state in `approach.py` | "Blick zur Seite" in D2. If the real sensor sees only 70 degrees to the side instead of 77, 1.05 m may not be enough either (calculated: 36 cm) |
| Arm angles that are no numbers, as the arm sends them from power-on until its first release | The robot stands, as it should: a wrong number in any of the 12 joints is noticed. But the filter says "cannot convert float NaN to integer" instead of "no present position", and at an infinite one it ends and starts again. One line in `JointHistory.add` of `filter_node.py` would do. The arm session lets the arm be silent then, or tell what it measures (`claude/stellung-melden` in its repository, 2027-01-01) | what the filter says after switching on |
| Standing askew at a table | The strip in front of the edge where doors and handles may stand is 9 cm deep along the robot, not square to the edge. At 3 degrees it is up to 4 cm wrong at its outer end | first approaches to a table |

The drafted rule, so that it need not be found again: while the filter is told that the robot manoeuvres (`hidden_too` in `ObstacleFilter.process`), `arms_free` is calculated a second time, with every confirmed place and 2 cm instead of 3, 4, and 5, and the smaller value counts. The stop zones and `l2/standing_out` stay as they are.

Not selected: to go on with the drafts because there is time until the delivery. They would fit the simulation better, not the sensor.

## Evidence

- **The whole software through 24 homes of others**, rounds 11 and 12: 121 recorded drives, 35.9 hours, 4.4 km, nothing touched. The arm itself came no nearer than 2.3 cm to furniture.
- **Twelve sealed homes (set B)**, driven by the driving session on 2026-12-31 with bee4bc98, the state before the last fix: nothing touched. One place nearer than 2.5 cm was the L2's, the gym bag above.
- **Calculated drives with the frozen state:** no touch in 320 random drives, 94 drives close past an edge, and 242 table approaches. One in 320 random drives with a bottle carried in front, of a thing that the L2 cannot see behind the hand; there the motion gate holds.
- **Tests:** all of `src/homemy_l2`, without and with ROS, and all checks on GitHub.

## Impact

- `src/homemy_l2` and `tools/lidar_study`. No contract changes.
- Other branches are still merged into this one and tested with it.
- Still open for the owner, before the first real drive: whether the programs of the L2 are shielded from the home network. It was put off in December 2026 and is written down in step D4.
