# What is gone from the map

Status: accepted (driving session, within the owner's demand of 2026-12-22 that the robot heals itself). Simulation only.

## Context

The saved map shows what stood there while it was made. "andere_wohnung" on GitHub (28a7c0d, 2026-12-27) failed because its own map was bent: round the corner of the children's room the hall was drawn too narrow, the door rule took that for a door that has to be measured, the LiDAR saw the full width, and the robot waited until the mission gave up. In a real home the same follows from a box, a chair or a laundry basket that stood in the hall during the mapping run. Calculated with one box: 0 of 4 orders led past that place, in both directions.

## Decision

The localization manager notices what the LiDAR sees through (`gone.py`) and tells it as free floor to those who plan a way: the global costmap and the door rule. The saved map stays as it is, and so does what the localization compares with. Rules and limits: `contracts/ros/localization.md`.

Not selected:

- **Only the door rule believes its eyes.** Tried first: 5 of 5 calculated drives arrived. With the whole software the robot drove into the free hall, beside the box that the costmap still had, and stood there for good: the planner finds no way that begins inside an obstacle. That is worse than waiting in front of it.
- **Change the saved map.** A mistake would stay, and the localization would lean on it.
- **Forget all that the scan does not confirm.** Then every wall behind a person or an open door would go.

## Evidence

Calculated drives (`wegprobe.py`, real planner and door rule, the same starts):

| | before | now |
| --- | --- | --- |
| 5 or 6 boxes at random places, only on the map, "Zuhause 2" and "Zuhause 3" | 30 of 41 arrived | 54 of 54, all at the first try |
| maps that the robot made itself, nothing gone | 53 of 53 | 50 of 50 |

One round through all rooms, map bent by up to 4 cm, position off by 2 cm and half a degree: 80 to 95 of 100 cells of the boxes went, and at most 43 of 4000 to 5000 cells that are still there. A LiDAR that measures points in the air beside edges and loses 5 of 100 beams, as the L2 session assumes for a real STL-27L, gives the same.

Whole software, "Zuhause 3" with a box that only the map has (`andere_wohnung` with a changed map): from the children's room to the bedroom in 155 s and back in 176 s, without going back or trying again. With a right map the way there takes 156 s. Before, it waited at that place until the mission gave up.

## Changed on 2026-12-30: it also doubts what it does not see

In home w1_6 of an independent agent a globe stood behind a double door while the map was made. That day it was gone, and a pile of boxes stood beside its place. On the planner's map there was no way between both. From where the robot was it could not see through the globe, and nobody sent it nearer: "living room" failed in every round of the counter-check, although there are 5 cm of room on each side.

The costmaps made it worse. Without a way the manager had them emptied, everywhere. So the boxes were gone as well, the planner took the double door again, the robot turned round, saw the boxes, found no way, and turned to the other door: to and fro for 420 s.

- It now forgets only what it can see anew, 2.5 m to each side. Everything goes only if there is no way three times in a row at one place, or if the position was wrong.
- The second time, small things that stand free on the map and that it has not seen for ten minutes do not count for whoever plans a way (`Gone.doubt_small`). It drives there and looks. If the thing is still there, the LiDAR shows it within one look, and it is back on the planner's map.

Whole software, the same order from the same place: before, not arrived in 420 s, in three of three rounds; now arrived in 247 s after 10.4 m, never closer than 4.0 cm to anything. For about 100 s of them it went to and fro between both doors once more. Why, and what helps: [out of there by itself](2026-12-30-out-of-there-by-itself.md).

Not selected: doubting everything that has not been seen today. Walls would go, and the robot would look for its way through them.

## Risks and Rollback

- A pane of glass that the map had caught from right in front may go while the robot sees it only from the side. Then a way may lead up to it. From right in front the LiDAR mostly sees it, it comes back, and the robot stops as for everything else. Nobody has tried that on glass yet, so the runbook asks for a strip of tape at the height of the LiDAR on every pane that reaches the floor.
- One look per second and 3 ms each. No new program.
- Way back: `subscribe_to_updates: false` in `nav2.yaml`; the door rule then has to stop listening to `/map_updates` as well.
