# Further back than 30 cm, to where it can turn round

Status: tried on 2026-12-31, not taken over (driving session). The robot stays with 30 cm (`go_back_to_turn_m: 0.30`), as the owner allowed.

## Context

On 2026-12-23 the owner allowed the robot to go back 30 cm on the way it has just come, when it is stuck. That is enough in front of a door. It is not enough where the robot has got further into a narrow place and cannot turn round there: a doorway with a half-open leaf, a gap between a chest and a wall, a hall of 70 cm.

Counted in the recordings of the counter-check, rounds 6 to 8, on computers that kept up. An order counts as wedged in if the robot had not arrived at its end and stood where it could not turn round, by the true furniture. How far back on its own way lies the next place where it can?

| round | wedged in | up to 30 cm | 30 cm to 1 m | further, or none |
| --- | --- | --- | --- | --- |
| 6 (6a885e9e) | 54 | 23 | 15 | 16 |
| 7 (f762024a) | 76 | 36 | 21 | 19 |
| 8 (a1293d5b) | 35 | 15 | 11 | 9 |

So in 91 of 165 cases the 30 cm cannot get it out, whatever else it does. And one such place costs more than one order: in round 8, 32 of the 49 possible orders that failed came after another one that had failed, 22 of them after one that was not possible at all.

## Proposal

If the robot is wedged in, and the next place on its own way where it can turn all the way round, with 4.5 cm to spare, lies further behind it than 30 cm, it goes back to there: at 0.05 m/s, 1.5 m at most, and only while the small LiDAR sees the way behind it (`Limits.back_to_turn`, `DoorPath.turns_round_in`). Everywhere else 30 cm stay the limit. Without such a place it does not use more than 30 cm either.

The motion gate, the stop zones and the stop latch of the L2 stay as they are. The latch has a limit of 30 cm of its own; the L2 session is asked to make that a parameter as well.

## What speaks against it

- Above 16 cm nobody sees what has come behind the robot since it drove there. Somebody's legs the small LiDAR sees, a hand or a child leaning over it does not.
- The further back, the more the way by its wheels is off. Beside it the motion gate keeps its 3 cm by the LiDAR in any case.

## Tried, and it hardly helps (2026-12-31)

The software of round 12 drove with 1.5 m through the 14 hardest homes of set A (f9dedf9e). 113 of 151 possible orders arrived, with 30 cm in round 11 it had been 109 of 151. At the end of an order it was stuck for good 13 times instead of 14. Nothing was touched.

On the test rig it had got out of a hall of 70 cm twice that way, where with 30 cm it stood until the end. Over many drives that is lost among the rest: some places need more than 1.5 m, and it gets stuck again at the next one. For so little the owner is not asked to allow what nobody can see behind the robot. The switch stays for trials.

## Way back

`go_back_to_turn_m: 0.30`, which is what is delivered.
