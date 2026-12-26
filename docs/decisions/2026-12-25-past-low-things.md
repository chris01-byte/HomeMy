# Past Low Things in the Middle

Status: proposed, tested in simulation only. Nothing new is allowed: margins, stop zones and speed limits stay as they are.

## Context

A shoe rack 10 cm high stands in the hall. The small LiDAR looks over it, only the L2 sees it. HomeMy is 62 cm wide with hanging arms, and it passed such a rack without a stop only where 86 cm were free. With 80 cm the L2 stopped it three times, with 77 cm it came through in one direction, with 74 cm not at all (whole software, second home, 2026-12-25). Through a door of 68 cm it goes.

The difference is the way there. The path of the planner reached the middle only 10 cm behind the front edge of the rack, at a slant of 17 degrees, and the robot lagged behind it by another 3 to 5 cm. So it arrived 7 to 9 cm beside the middle and askew, and the edge of the rack was in the stop zone of the L2, which reaches 2 cm beyond the arms at creeping speed.

## Decision

**A narrow place that only the L2 shows is approached like a door** (`beside_low_things.py`, `through_the_gap` in `door_path.py`):

- Once a second the path ahead is searched for the next place less than 0.95 m wide that is narrow only because of something the L2 alone sees. Its middle line runs along the walls beside it, half-way between the nearest points on both sides. Two views must agree; the median of the last five counts.
- The robot comes onto that line up to 0.80 m before the thing and goes straight on until its arms are 6 cm past it. Below 0.78 m it creeps (0.05 m/s).
- From close by the L2 looks over low things. The line stays until the robot is past it. From further away a place that the L2 has not shown for five looks is forgotten.
- At a door that one decides alone: in its straight run, and for whatever stands in its direction from 0.5 m before it to 1.0 m behind it. Something at an open leaf, taken for a low thing, had moved the line through a door 1.5 cm aside, and the robot stood fast at the handle behind it (1 of 32 calculated drives). The run past a low thing ends where that of the next door begins.
- The planner is not asked for another path because it comes near such a thing: the line does not.

**Tried and left out:** on the bend onto that line the robot stops about every 5 cm to turn by 5 degrees, because the exact controller (`Door`) turns on the spot as soon as its point 0.20 m ahead is 6 degrees aside. Driven by the controller without such turns (`Through`), the way back took 123 s instead of 130 s, with four short stops instead of seven (whole software, one drive). But over 24 calculated drives from the same starts the motion gate closed 17 times instead of 6: the robot came out less square. In front of doors the same change saved few stops, and once it led through 2.6 cm beside the middle.

**Nobody counts as a low thing.** Of a person the small LiDAR sees the legs. What only the L2 sees within 0.35 m of something that the small LiDAR sees and the map does not know narrows no way in this sense: beside a person the robot waits or goes round as before.

## Evidence

Whole software in real time, second home, shoe rack 10 cm high and 80 cm long in the hall, once there and back:

| Free beside the rack | before | now |
| --- | --- | --- |
| 86 cm | no stop | not repeated |
| 80 cm | there no stop; back three stops and one step back | no stop, there in 86 s, back in 122 s |
| 77 cm | there one stop; back six stops, three steps back, not past it after 130 s | not repeated |
| 74 cm | five stops, three steps back, not past it after 150 s | no stop, there in 98 s, back in 130 s; never more than 1 cm beside the middle |
| 72 cm | not tried | there in 133 s, back in 166 s with three steps back; the motion gate closed 77 times, the L2 never stopped it |
| 70 cm | not tried | not past it after 170 s; the motion gate closed 134 times, the L2 never stopped it |

"No stop" means neither the L2 nor the motion gate, and no step back. The drive `regal` in `tools/fahrsimulation/reihe.json` repeats the one with 74 cm on GitHub.

Calculated drives (`wegprobe.py`, now with the speed governor of the L2), six each:

| Free beside the rack | before | now |
| --- | --- | --- |
| 74 cm there | 6 arrived, L2 4 stops, gate 16 | 6 arrived, L2 none, gate 4 |
| 74 cm back, out of a door right beside it | 3 arrived, L2 17 stops, 142 s | 6 arrived, no stop |
| 72 cm there | not tried | 6 arrived, but the gate stops it 94 times beside the wall opposite |
| 72 cm back | not tried | 6 arrived, gate 12 stops |
| Third home, seven more low things at random places, any room to any other | 32 of 32, L2 one stop of 9 s | 24 of 24 at the first try, no stop at all |
| Second home, the same | 32 of 32, L2 3 stops, 25 s | 32 of 32 at the first try, L2 3 stops, 28 s |
| First home, the same; second home as it is; third with closed doors in the hall | | 24 of 24 each at the first try, no stop at all |

No contact in any of them.

## Impact

`homemy_navigation` only: `beside_low_things.py` (new), `door_path.py`. No contract, no message, no limit and no parameter changes. The search takes 2 ms a second. Without the L2 nothing changes.

`tools/fahrsimulation/wegprobe.py` now has the speed governor of `homemy_l2` as well. Without it the L2 stopped the calculated robot beside walls where the real software goes on slowly.

## Risks and Rollback

- The gap between a wall and a thing that the small LiDAR sees but the map does not know, such as a suitcase, is not treated this way: it could be somebody's legs.
- Below 74 cm the L2 is no longer the limit. It is the motion gate, which wants 3 cm beside the wall opposite that the small LiDAR sees: 62 cm of robot, twice 3 cm, and what is left for steering and noise.
- Not tested: the real robot, and the real noise of the L2 at low things.
- Rollback: revert the commit.
