# Boards in Shelves and Open Cupboards

Status: accepted, owner decision of 2026-12-27 ("Regalfächer bauen"). Built on the same day, tested in simulation only.

## Context

The arm can grasp out of a shelf or cupboard since 2026-12-27 (arm repository, 37931a4), and beside an open door if somebody tells it how much room there is (`claude/schranktuer`). HomeMY could do neither: in front of a shelf it stopped at any board, in 34 of 420 calculated cases at the wrong one, and it did not look beside itself. The owner was asked whether HomeMY shall stop in the right place there, too.

## Decision

- **The order names the height of the surface,** right to 5 cm: `dock_pose.position.z` of `/table_approach`. In a shelf it says which board. Without it everything stays as it was.
- **The robot measures the room beside it** and tells the arm: `/l2/table_space`. What lies beside and behind its shoulders it has seen on the way there. Only what the L2 has looked through is free, and where nobody has looked, nothing is said.
- **Beside an open door the robot stands up to 15 cm further away,** so that the object lies up to 20 cm outward of the shoulder instead of 5. It decides that itself while it drives up. The owner was asked about 10 cm; the arm session then calculated that 5 cm more are better.
- **Whoever steps beside the robot before the arm grasps** makes that room smaller until he goes away again (owner decision of the same evening, "Prüfung bauen"). The small LiDAR in the base sees his legs where nothing stood on the way there.
- If something on the floor or the handle of a closed door holds it a little too early, it stays there when the arm's rule says that the arm reaches from there as well.

Not selected: a mark in the order that it is a shelf, for the arm sees walls and boards itself and grasps as at a table. And cupboards with two open doors: at 80 cm width HomeMY, 62 cm wide, does not fit in between. The inner door has to be closed or folded back.

## Evidence

- Why the height is needed, and why 35 cm beside the shoulder: arm repository, `contracts/flaeche.md` and `src/roboterarm_planning/README.md` at 6b161e0. Why 20 cm outward: in 60 compartments beside an open door all of 57 possible grasps worked, with 15 cm 52 of 58, and with 25 cm the arm often does not reach (d613528).
- Right before a cupboard its side hides the board but for 2 to 5 cm. So the robot measures the height at the first stop, half a metre away, and from there on the edge is the front that ends at that height.
- When the robot drives back it draws the elbow of the grasping arm through what lies beside and behind the place of its shoulders. If that is known up to 0.5 m behind them, there is a grasp for all of 60 surfaces and 40 compartments, up to 0.4 m for 48 and 39, up to 0.21 m for 25 of 40 and 26 of 40 (arm session, 2026-12-27).
- From a start 1.05 m before a table, and 1.15 to 1.20 m before a worktop, the L2 has seen all of that before the robot stands there. From closer it reaches back less far by as much. A next try from 0.68 m still knows what the last one has shown.

## Impact

| Where | Change |
| --- | --- |
| `src/homemy_l2` | `edge.py`, `approach.py`, `table_node.py`, `edge_node.py`, new `space.py` |
| [`contracts/ros/table-approach.md`](../../contracts/ros/table-approach.md) | height in the goal, `/table_approach/surface`, `/l2/table_space`, `/table_approach/steers`, where the robot stands |
| `src/homemy_mission`, `contracts/api/app-bridge.md` | `go_to_table` takes a `z` and passes it on; built by the session for the driving simulation, comes with its next pull request |
| Arm repository | takes `/l2/table_space` as `flaeche/platz` |
| Protection | unchanged by this. The motion gate shall listen to `/table_approach/steers`, see below |

## Validation

Simulation, 2026-12-27. Nothing has been checked on the robot.

- 40 of 40 calculated drives to shelves and 40 of 40 to cupboards with an open door: the right board, the right place, at most 1.6 degrees askew, straight back ([series](../../tools/lidar_study/results/tischanfahrt.md#regale-und-schränke)). Tables, worktops, and 35 kinds of trouble go as before.
- With the 15 cm the arm has at least 35 cm beside its shoulder at 30 of these 40 cupboards instead of 7, and at none less than 25 cm, where it would stay, instead of 19.
- 3000 calculated visits by somebody who steps beside the robot: no false alarm, and nobody nearer than 0.60 m to its middle in the room that the arm hears of ([numbers](../../tools/lidar_study/results/tischanfahrt.md#jemand-tritt-neben-ihn)).
- In the whole software, with the arm's own reader, edge and room are right at a cupboard with either arm and at the kitchen table ([README](../../src/homemy_l2/README.md#table-approach)).

## Risks and Rollback

- **Open: with an open door beside it the robot may lose its place on the map.** The map was made with shut doors, and right before the cupboard nearly half of what the small LiDAR sees is different. The scan then fits by 0.59 to 0.61, below 0.60 the position is trusted no longer, and it needs 0.80 to come back. The motion gate lets the robot neither on nor away: 4 of 5 drives in the whole software, though its position was right to 4 cm. The session for the driving simulation has taken it over on 2026-12-27: localization shall hold on to its position while the wheels have counted every turn since the scan last fitted, and the gate shall stay open while the table approach steers (`/table_approach/steers`). It has built that on the same day and reports 5 drives to a cupboard with both doors open and away again by itself; it is not on this branch yet. `tools/lidar_study/tischfahrt.py schrank` shows when it is solved here. Until then a cupboard with an open door is nothing for the real robot. Tables, worktops, and shelves without doors look as on the map.
- The noise of the real L2 is not known yet, 1 cm is assumed. With 2 cm the direction of the edge in a full cupboard scatters by 3 degrees at the first stop.
- What the arm is not told: glass, what hangs only above 1.45 m, a hand that somebody reaches in after the robot has come, somebody who walks in exactly along the strip that a strut of the base hides, and closed doors and handles that stand up to 9 cm in front of the edge. The last it will take into account itself; until then it does not grasp between shut doors on the real robot (arm session, 2026-12-27).
- Way back: orders without a height behave as before. `/l2/table_space` harms nobody who does not listen. `FURTHER_OUT = 0` in `approach.py` takes back the 15 cm.
