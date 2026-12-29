# Full Hands in Front of the L2

Status: accepted (owner, "Ja, passe den L2-Schutz dafür an", 2026-12-29). Built on the same day, tested in simulation only.

## Context

HomeMY shall carry things from room to room. The arm hangs then, and only the hand stands forward ([pose](2026-12-29-carrying-pose.md)): 30 cm ahead, on the side of the L2's view. The driving session found that the protection of the L2 holds the robot at a narrow door. Repeated at the bathroom door of 68 cm in "Zuhause 2", with the whole software: 48 and 49 s with empty hands, and 56, 75, 120, and 246 s with a mug or a bottle. The stop latch closed 1, 2, 6, and 6 times, with empty hands never.

Three things were wrong:

1. **Points in the air beside the hand.** A beam that hits the hand with one part and the leaf of the door behind it with the other ends in between. Such points lay 5 to 8 cm in front of the leaf, right in the stop zone. Every one of them came by a ray that passes hand or mug by less than 1 cm.
2. **The L2 did not know that the motion gate guards the hand.** In a narrow door the small LiDAR guards posts and leaf, and the L2 only what stands out from them. With a hand ahead the L2 went back to look again whenever posts came and went.
3. **What was gripped from above leaned in the gripper.** The filter thought that every object stands along the gripper. Gripped from 20 or 40 degrees above and carried upright again, the top of a bottle was an obstacle right in front of the robot: in an empty room it did not even set off.

## Decision

- **In a narrow door, what only grazing rays have seen does not count** (`beside_arms`, 2 cm beside hand and object). One single point of a ray that passes them at some distance is enough, and then all of them count. What really stands there was seen before the hand came so close, and is remembered. Everywhere else every point counts as before.
- **The L2 knows the hand of the motion gate.** While `/homemy/motion_gate/hands_ahead` says so, its outline has a hand ahead of each arm. An arm that reaches further than that outline is guarded by nobody else: then the L2 guards everything, in a narrow door as well. That was not so before.
- **The filter remembers how an object stands in the gripper.** When the gripper closes, the object still stands on its surface, upright. After a restart it counts as upright at that moment, for the arm carries upright.

Not selected: the same margin everywhere. It hid the edge of a board and a post beside a raised arm ([2026-12-28](2026-12-28-points-in-the-air-l2.md)). In a narrow door the small LiDAR sees posts and leaf, elsewhere nobody else sees the edge of a table. Also not selected: only points of clear rays, instead of all as soon as one of them is clear. Then a thing 2 cm in the way of the hand was touched.

## Evidence

Simulation and calculation only. Every second ray beside an edge measures a point in the air, the worst case that is assumed for the L2.

**The whole software through the bathroom door of 68 cm:**

| In the hands | before | now |
| --- | --- | --- |
| nothing | 48 and 49 s, latch never closed | 46 and 46 s, latch never closed |
| mug or bottle, in one hand or in both | 56, 75, 120, and 246 s, latch closed 1, 2, 6, and 6 times | 15 drives: 46 to 53 s, and once 72 s. Latch closed once for 2.6 s, and twice because the computer was late |

- **Calculated drives through the same door** with nothing, a bottle, a mug, and two cans: 16 of 16 in 35 s, latch never closed, never closer than 2 cm. Without the rule it closed 7 times in 6 drives, with any margin from 0.5 to 3 cm never.
- **Does it still see what stands there?** 64 random things on the leaf beside the full hand, 34 of them in its way, and the robot drives on stubbornly: 5 were touched, without the rule 4, each by 1 cm at most. In front of a handle that is 0.5, 2.5, or 3.5 cm in the way of an arm the robot stops at the same place with full hands as with empty ones (24 of 24 drives). With a raised arm a table 2 cm away keeps 24 points in a single cloud instead of 31, shelf, cabinet, drawer, chair, and shoe keep all.
- **Gripped from 20 and 40 degrees above:** no point left over, and the robot sets off.
- **With hanging arms nothing changes:** the same result to the last bit in 324 clouds.
- **It is not stricter in the open:** with a hand ahead 7 of 149 turns and 24 of 171 drives in 320 random situations did not begin, with other poses 10 of 155 and 23 of 165. Twice the hand grazed the edge of a thin post by less than 1 cm, where on the robot the motion gate stops as well.
- **Cost:** 20 ms instead of 14 per cloud with a full hand in a door, of 115 there are.

## Risks and Rollback

- How many such points the real L2 makes nobody knows. The commissioning counts them beside the hand as well (stage D2).
- Something that appears between hand and leaf while the robot stands in the door, and only there, is not seen by the L2. The small LiDAR sees it 16 cm above the floor.
- What reaches less than about 1 cm into the way of hand or arm may be touched, as before.
- **It holds in narrow doors only.** Where `door_path` says nothing, all points count. Through a door of 81 cm the robot needed 70, 72, 93, 130, and 131 s with something in its hands and 69 s without (whole software). In 2 of 24 calculated drives it stood in front of such points until the end. Tried in a copy: with the same rule everywhere, as long as the arms are in the pose for driving, it needed 68, 70, and 70 s, all 24 calculated drives got through, and 320 random situations ended as before. The owner decides whether that is built.
- An object that slips in the gripper or tilts leans out of its room and stops the robot. That is right.
- Way back: `beside_arms: 0.0` and `hands_ahead_topic: ""` in `config/l2.yaml`. Then the robot guards everything in a narrow door as soon as a hand is ahead, and mostly stays in front of it.
