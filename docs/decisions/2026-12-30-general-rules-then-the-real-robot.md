# General Rules, Then the Real Robot

Status: accepted (owner, 2026-12-30).

## Context

Since 2026-12-29 the whole software drives through homes that others have designed ([counter-check](../../tools/fahrsimulation/gegenprobe/README.md)). After every round the orders that had failed were looked at one by one, and most of them led to another rule. The next one was to let the arms pass over low things, because of one toy car in front of one bathroom door.

The owner stopped that: "Bitte overfitte jetzt die Software nicht so, indem du jetzt für kleine Autos oder jeden erdenklichen Fall extra die Software anpasst. Das würde ja ins Endlose laufen. Wir brauchen was Allgemeingültiges und müssen, wenn die Software auf einem guten Stand ist, dann mal in der Praxis austesten und dann feintunen." (Do not fit the software to every conceivable case, that would never end. We need something that holds in general. Once the software is good, try it in practice, and fine-tune there.)

The rounds agree. Since the sixth one more rules have hardly helped any more:

| | round 6 (6a885e9e) | round 11 (75653640) |
| --- | --- | --- |
| possible orders that arrived, in the 22 homes that count in both | 266 of 304 (88 %) | 269 of 303 (89 %) |
| the same without orders in which the test computer lost data of the L2 ten times or more | 266 of 300 (89 %) | 268 of 287 (93 %) |
| stuck at the end of an order, all 24 homes | 32 times | 38 times |
| touches | none | none |
| lines of `homemy_navigation` (6891 before the counter-check, 10254 on 2026-12-30) | 8922 | 9808 |

## Decision

1. **No new rule for one thing, one place or one home.** An order that fails in a simulated home is no reason for a change by itself.
2. **The driving software still changes for three reasons:** something was touched or could be, a plain fault that has nothing to do with one home (a crash, a deadlock, a contract that is not kept), or a decision of the owner.
3. **The state of 03b41c03 stays as it is.** Round 12 drives it, the last one through set A. If nothing is touched, set B is opened, the twelve homes that nobody has looked at, and driven once with the software from before the counter-check and with this one. Only that difference tells whether the rules of these days help anywhere else.
4. **Then `main`, with the owner's yes, and the real robot.** Fine-tuning happens there. The noise of the real LiDAR, the weight, the floor: no simulated home shows them.
5. **What is put off is written down below** and is taken up again only if it is in the way there.

## What Set B Said (2026-12-31)

Twelve homes that nobody had looked at, each driven once with the software from before the counter-check (6c8a1f89) and once with this one (867fb86b), read only when both were done. Nothing was touched in either.

| possible orders that arrived | before | now |
| --- | --- | --- |
| medium homes | 42 of 67 | 64 of 71 |
| hard homes | 17 of 43 | 19 of 44 |
| extreme homes | 8 of 16 | 11 of 17 |
| all | 67 of 126 | 94 of 132 |

- **The rules hold in general, between 4.5 and 6.5 cm of room on each side:** 39 of 51 orders arrived there instead of 17 of 52. With more room it nearly always arrived before as well. With less, neither does: 3 of 27 and 2 of 23. That is the 3 cm of protection, about which the owner decides on the real robot.
- **In medium homes it is 90 of 100, not the 97 of set A.** All seven failures are in one home (w3_2), at one place between a pram in the hall and the wall, with 5.7 cm on each side. The software from before brought 8 of 15 there as well, and got stuck at the same place six times. In the other four medium homes 56 of 56 arrived, before it was 34 of 52.
- No rule goes: the drives do not tell which of them earned what, and none did harm.

## Put off

| what | where it showed | what the robot does today |
| --- | --- | --- |
| arms pass over things lower than about 30 cm | a toy car in front of a bathroom door (w3_4) | takes it for as high as a cupboard and gives up. Below 0.88 m the arm that hangs straight is 2 to 3 cm narrower than the upright column that motion gate and way search count with (0.289 instead of 0.310 m, L2 session, checked in the CAD). At the limits that `arm_poses.hanging` allows it reaches 0.306 m, so the column stays |
| less than 3 cm between furniture | gaps with less than 3.5 cm on each side; with 1 cm 123 of 152 possible orders arrived instead of 109 of 151 in the 14 hardest homes (b554856f) | gives up |
| flat things on the floor, below 3 cm | a fallen walking stick (w4_4) | its wheels spin, it tries three times and gives up |
| half-open doors with a threshold, where it has to pass at a slant | w1_4, w6_3 | often gives up |
| handles beside a leaf that stands askew | w2_2 | gets through, with several stops |
| the noise of the LiDAR beside door leaves and walls | short stops of the motion gate | measure the real STL-27L first, then set the margins |

## Consequences

- The yardstick of the counter-check stays as it was written on 2026-12-29, and is reported as it is. It is not reached: 60 of 90 possible orders arrived in the hard homes of round 11, 8 of 17 in the extreme ones. In the easy and medium ones it was 203 of 206.
- **Good enough to begin with the real robot** is the driving software when nothing is touched and at least 95 of 100 possible orders arrive in the easy and medium homes. The owner agreed to that on 2026-12-31, if round 12 shows it as well. In the hard and extreme homes the robot may give up.
- Rules of the last days that show no use in set B may go again. Those that keep the robot from touching anything stay.
