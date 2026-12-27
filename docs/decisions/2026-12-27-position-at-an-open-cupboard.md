# The position on the map in front of an open cupboard

Status: accepted (driving session, asked for by the L2 session; within the owner's demand of 2026-12-22 that the robot heals itself).

## Context

The map knows a cupboard as it was during the mapping run: closed. In front of the open one only half of the scan fits. In 4 of 5 drives of the L2 session the robot then trusted its right position no longer, the motion gate closed (`localization_not_ready`), and it could not even go back. In a harder case, both doors open, the opposite happened: AMCL took the back of the cupboard for its closed front, lay 34 cm wrong after 70 cm of way, and was trusted, before this change as well.

## Decision

1. **What lies behind the edge of the map does not count.** If at least half of the scan lies on known ground, 65 % of that are enough to go on trusting the position and 75 % to trust it again. That is asked only where the robot was known to be, never after a search of the whole map.
2. **The wheels keep watch over AMCL.** From the last place where 80 % of the whole scan fitted, and no worse than where the wheels said, the manager counts on with the wheels. If AMCL leaves that way by more than 10 cm or 5 degrees, the scan decides between the two, only on ground that is known at both. If the wheels win, AMCL is put back.
3. **Two scans tell whether somebody has carried the robot away** while its wheels stood, if even on known ground too little fits.
4. **While the table approach steers, no position on the map is needed.** It goes by the edge and by the wheels and says so (`/table_approach/steers`, 20 Hz). The motion gate believes that for 0.3 s and stays open; the scan, the obstacle check, the stop latch, and the emergency stop count as always. After an order to a table the next order is accepted without a trusted position, for its first step is the way back. Nav2 waits for the position as before, for 30 s at most.

Not selected: a lower limit for the whole scan (with a person beside the cupboard it would have to be 44 %, and that much fits at 11 to 34 of 100 wrong positions), other settings of AMCL (they would change every drive), a map that is changed by what stands open.

## Evidence

Calculated with the real functions in three homes (2026-12-27): `src/homemy_navigation/README.md`. Two poses at least 10 cm or 5 degrees apart: the right one fitted better in all of 1080 comparisons, although up to four new things stood around.

Whole software, "Zuhause 2", cupboard open on both sides (`fahrt.py --dazu schrank_offen --ziel schrank,flur`):

| | position wrong by | afterwards |
| --- | --- | --- |
| 1. alone | 34 cm | no way found in 40 attempts, the order failed |
| 1. and 2., but every place counted as sure where 80 % fitted | 24 cm | no way found: AMCL had drifted in steps of 2 cm that all looked good |
| as decided, four approaches | 15 cm at most beside the cupboard, 8 cm after it | came away every time and arrived |

It stood 26.9 to 27.6 cm before the edge of the board and 0.8 degrees askew at most.

## Impact

`localization_manager` (`ReadinessGuard`, `Anchor`, `MapScorer.better_by`), motion gate, `homemy_mission`; contracts `localization.md`, `motion-gate.md`, `app-bridge.md`. No setting of Nav2, no change for the L2 or the PMU.

## Validation

Unit tests of the packages above. GitHub drive "regal" goes to the open cupboard as well.

## Risks and Rollback

- A wrong position passes more easily where the map knows little. Points 2 and 3 are the guard against that; both need wheels that count.
- If the robot is started in front of an open cupboard, it has no last place and asks for 80 % as before. Then somebody has to close the doors or drive it a step away.
- While AMCL is put back the robot stands for 1 to 2 s, except beside the table, where the approach steers.
- Rollback: `ReadinessConfig(least_known=1.0)` switches 1. off, `Anchor(room_m=9.0, room_deg=360.0)` 2., the parameter `steers_by_edge_topic` on a topic that nobody uses switches 4. off.
