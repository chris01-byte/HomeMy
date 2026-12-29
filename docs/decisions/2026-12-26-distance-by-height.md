# Surfaces up to 0.92 m, and the Distance by Their Height

Status: accepted, owner decision of 2026-12-26 ("Standplatz nach Höhe"). Built on the same day, tested in simulation only.

## Context

Until then the robot stood 0.28 m before every table and refused everything above 0.79 m, so also every kitchen worktop. On 2026-12-26 the owner wished that the arm grasps from any table, worktop or chest without knowing its height before. The arm session calculated where it can grasp: the higher the surface, the further away the robot has to stand. The question was whether HomeMY shall drive to such surfaces and choose the distance by the height.

## Decision

- HomeMY works at surfaces with a straight edge from 0.55 to 0.92 m. Since 2026-12-29 also at [round tables](2026-12-29-round-tables.md).
- The distance is the arm's own rule for the measured height and depth: 0.28 m at a table, up to 0.43 m at a worktop. It is bound in with the arm (`roboterarm_planning/standplatz.py`, [`integration/arm`](../../integration/arm/README.md)), not copied. It is asked at the first stop, 0.50 m before the edge.
- If the object lies clearly out of the arm's reach, the robot says so at that stop and does not creep to the edge first.

Not selected: one distance for all heights, for from 0.28 m the arm grasps nothing at a worktop. And no surfaces above 0.92 m: the L2 sits 0.95 m above the floor and sees hardly anything of such a top.

## Evidence

- Where the arm grasps: arm repository, `src/roboterarm_planning/config/standplatz.yaml`, 3a83348, calculated on 2026-12-26 with HomeMY's body model.
- The place of an object is known to about 5 cm before the arm looks. With the arm's exact check (`erreichbar.py`) the robot stands right the first time in 99 of 100 cases at a worktop of 0.92 m, and in 94 at a chest of 0.85 m, for objects 5 to 22 cm behind the edge. The table alone says less, for between two of its rows only that counts which works in both.
- From 1 m away the synthetic L2 finds the top of a 0.92 m worktop in no case, from 0.70 m or closer always, with 1 cm noise. Its front, which ends at 0.92 m, it finds in every case from 0.55 to 1.30 m, and the edge of the worktop to 3 mm. So the robot drives up by the front, and at the first stop it must see the top.

## Impact

| Where | Change |
| --- | --- |
| `src/homemy_l2` | `edge.py`, `approach.py`, `table_node.py`, `config/l2.yaml` |
| [`contracts/ros/table-approach.md`](../../contracts/ros/table-approach.md) | heights, distance, error code 906, pose of the arm on the way back above 0.79 m |
| `src/homemy_mission`, app | 906 shall get a text of its own; until then it counts as "not reached" |
| Protection | unchanged: governor, monitor and latch do not know what the robot drives to |

## Validation

Simulation, 2026-12-26. Nothing has been checked on the robot.

| Check | Result |
| --- | --- |
| 80 calculated approaches with random starts to worktops and chests of 0.80, 0.85, 0.88, 0.91 and 0.92 m, half full of things ([series](../../tools/lidar_study/results/tischanfahrt.md#küchenzeile-und-kommode)) | 79 did the whole task: there, stand, back, turn, drive off. At most 1.0 cm off the distance and 0.7° askew. The last one stood where the arm reaches only one single depth; such places no longer count, and the 40 approaches after that all succeeded |
| 33 tight starts and faults at tables and worktops, twice each: people in between, cable off, chair, open drawer, round table, object too far away ([same page](../../tools/lidar_study/results/tischanfahrt.md#knappe-starts-und-störfälle)) | 66 of 66 as wanted; no touch, nobody called |
| The whole software in the kitchen of `zuhause_2`, worktop 0.92 m high, with the real mission manager ([drives](../../src/homemy_l2/README.md#table-approach)) | 42 cm for an object 13 cm behind the edge, 36 to 37 cm for 19 cm, and by the arm's exact check it grasps both from there; 27.5 cm at the table as before; refuses an object 45 cm behind the edge; leaves a worktop that it does not know after switching on |
| `test_edge.py`, `test_approach.py`, `test_table_node.py` | pass |

It also showed a fault that had nothing to do with the height: the stop latch drove its way back as slowly as the robot had come to a stand, 5 mm/s, and hardly got away from the edge. Fixed on the same day.

## Risks and Rollback

- The noise of the real L2 is not known yet; 1 cm is assumed. With 1.5 and with 2 cm 15 of 15 calculated approaches succeeded as well, at most 1.8 cm off the distance. But with 2 cm the first stop took up to 9 s at a worktop, because only every fifth cloud shows its top, and after 10 s the robot gives up. Stage D2 measures the noise.
- Without the arm's package the robot behaves as before: 0.28 m, up to 0.79 m, no question about the reach. The same comes back with `highest: 0.79` in `config/l2.yaml`; then only the distance still follows the arm's rule, which is 0.28 to 0.31 m up to that height.
