# Full Hands in Front of the L2

Status: accepted (owner, "Ja, passe den L2-Schutz dafür an", for narrow doors, and after the first measurements "Regel überall einbauen", both 2026-12-29). Built on the same day, tested in simulation only.

## Context

HomeMY shall carry things from room to room. The arm hangs then, and only the hand stands forward ([pose](2026-12-29-carrying-pose.md)): 30 cm ahead, on the side of the L2's view. The driving session found that the protection of the L2 holds the robot at a narrow door. Repeated at the bathroom door of 68 cm in "Zuhause 2", with the whole software: 48 and 49 s with empty hands, and 56, 75, 120, and 246 s with a mug or a bottle. The stop latch closed 1, 2, 6, and 6 times, with empty hands never.

Three things were wrong:

1. **Points in the air beside the hand.** A beam that hits the hand with one part and the leaf of the door behind it with the other ends in between. Such points lay 5 to 8 cm in front of the leaf, right in the stop zone. Every one of them came by a ray that passes hand or mug by less than 1 cm. In a door of 81 cm, which nobody calls narrow, they held the robot as well.
2. **The L2 did not know that the motion gate guards the hand.** In a narrow door the small LiDAR guards posts and leaf, and the L2 only what stands out from them. With a hand ahead the L2 went back to look again whenever posts came and went.
3. **What was gripped from above leaned in the gripper.** The filter thought that every object stands along the gripper. Gripped from 20 or 40 degrees above and carried upright again, the top of a bottle was an obstacle right in front of the robot: in an empty room it did not even set off.

## Decision

- **What only grazing rays have seen does not count** (`beside_arms`, 2 cm beside hand and object), as long as arms and object stay within the outline that the motion gate guards. One single point of a ray that passes them at some distance is enough, and then all of them count. What really stands there was seen before the hand came so close. It goes on counting for up to 60 s, also while the robot stands and only grazing rays still meet it.
- **The L2 knows the hand of the motion gate.** While `/homemy/motion_gate/hands_ahead` says so, its outline has a hand ahead of each arm. An arm that reaches further than that outline is guarded by nobody else: then the L2 guards everything, in a narrow door as well. That was not so before.
- **The filter remembers how an object stands in the gripper.** When the gripper closes, the object still stands on its surface, upright. After a restart it counts as upright at that moment, for the arm carries upright.

Not selected: the same rule beside raised arms. There nobody but the L2 guards arm and object, and with the rule the gripper grazed the edge of a table by half a millimetre (1 of 320 random drives, without the rule none; a similar rule had hidden the edge of a board before, [2026-12-28](2026-12-28-points-in-the-air-l2.md)). Also not selected: only points of clear rays, instead of all as soon as one of them is clear. Then a thing 2 cm in the way of the hand was touched.

**Added on 2026-12-30: beside raised arms such points are not remembered.** There they count, but only while rays meet them, which is 2.5 s after the last one. The filter keeps what an arm hides [since 2026-12-29](2026-12-29-edges-beside-the-arms.md), and it kept these points as well. No ray could show any more that nothing was there, and the robot stood. Now it keeps only what at least one ray has seen that passes hand and object by 2 cm.

## Evidence

Simulation and calculation only. Every second ray beside an edge measures a point in the air, the worst case that is assumed for the L2.

**The whole software through two doors:**

| Door, in the hands | before | now |
| --- | --- | --- |
| 68 cm, nothing | 48 and 49 s | 46 and 46 s |
| 68 cm, mug or bottle, in one hand or in both | 56, 75, 120, and 246 s, latch closed 1, 2, 6, and 6 times | 46 and 46 s. With the rule in narrow doors only, 15 drives: 46 to 53 s, and once 72 s |
| 81 cm, nothing | 69 s | 71 s |
| 81 cm, mug or bottle, in one hand or in both | 68, 70, 70, 70, 72, 93, 130, and 131 s; in the last three the latch closed 1, 2, and 3 times | 59, 64, 66, 69, and 74 s |
| Living room, kitchen, and bedroom one after the other, 15 m | 437 s with a mug, 364 s with empty hands | 364 s with a mug |

"Before" for 81 cm is the rule in narrow doors only, which changes nothing there. With nothing in the hands the simulation did not tell the L2 of the arms ([found later that day](2026-12-29-edges-beside-the-arms.md)): those rows show the robot without its arm protection. With the rule everywhere the latch never closed because of points beside a hand, only because the computer was late with its data (in 2 of 8 drives).

- **Calculated drives through the same doors** with nothing, a bottle, a mug, and two cans: 32 of 32 in 35 s, latch never closed, never closer than 2 cm in the narrow one. Without the rule it closed 7 times in 6 drives through the narrow door, and in 2 of 24 drives through the wide one the robot stood in front of such points until the end.
- **Does it still see what stands there?** Random things on the leaf beside the full hand, and the robot drives on stubbornly. Wide door: none of 21 in its way was touched. Narrow door: 34 of 64 were in its way, 5 were touched, without the rule 4, each by 1 cm at most. In front of a handle that is 0.5, 2.5, or 3.5 cm in the way of an arm the robot stops at the same place with full hands as with empty ones (24 of 24 drives).
- **640 random situations with a hand ahead:** with the rule and without it 13 of 308 turns and 40 of 332 drives did not begin, and 10 times a person was needed. The robot grazed the edge of a thin post 5 times with the rule and 4 times without it, by 1 cm at most, the additional one by 2 mm. On the robot the motion gate stops there as well: all these posts stood on the floor.
- **While it stands:** something real that only grazing rays still meet was forgotten after 2.5 s in the first version. Now it counts for up to 60 s (test).
- **Gripped from 20 and 40 degrees above:** no point left over, and the robot sets off.
- **With hanging arms nothing changes:** the same result to the last bit in 324 clouds.
- **Cost:** about 20 ms instead of 14 per cloud with a full hand in a door, of 115 there are.
- **Points beside raised arms no longer remembered (2026-12-30):** with a bottle in the right hand the robot turns away from a post or a wall 36 to 42 cm beside its centre in 18 of 18 cases, before in 15. The cupboard with an open door that such points had cost is back: 39 of 40. No touch in 320 random drives with raised or hanging arms and in 94 drives close past an edge, one in 320 with a bottle carried in front, the same one as without the change. Doors of 68 and 81 cm with full hands: 32 of 32, as before. The other table approaches are as before: 82 of 82, 39 of 40 with something to put down, 40 of 40 with scattered values, 37 of 40 at round tables with chairs.

## Risks and Rollback

- What stands right behind a raised hand from the start, and only grazing rays have ever met it, is forgotten 2.5 s after the last of them. It counted for up to 5 min on 2026-12-29 and 30, and never before.
- How many such points the real L2 makes nobody knows. The commissioning counts them beside the hand as well (stage D2).
- Something thin that has always stood right behind the hand, seen from the L2, does not count. In one of the random drives such a post was grazed by 2 mm, 5 cm in front of the hand from the start. The small LiDAR sees it 16 cm above the floor. Without the rule such rays would show it sometimes.
- What reaches less than about 1 cm into the way of hand or arm may be touched, as before.
- An object that slips in the gripper or tilts leans out of its room and stops the robot. That is right.
- Way back: `beside_arms: 0.0` in `config/l2.yaml`: every point counts again. `hands_ahead_topic: ""`: the L2 counts on hanging arms, and with a hand ahead it guards everything, in a narrow door as well. Then the robot mostly stays in front of it.
