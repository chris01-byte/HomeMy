# Rules for narrow doors

| Field | Content |
| --- | --- |
| Capability | HomeMy drives through doors that are only a few centimetres wider than its arms |
| Source | chris01-byte/roboter_ws, commit `f02ad3b4`: `src/robot_navigation/robot_navigation/einparken.py`, `tuerweg.py`, `tuerweg_planer.py`, `src/robot_navigation/config/nav2_annaeherung.yaml`; lessons in `docs/handkartierung/KONZEPT.md` 2.49, 2.50, 10.32 to 10.44 |
| Destination | `homemy_navigation/door_path.py`, `door_path_node.py`, controller `Door` in `config/nav2.yaml`, `config/navigate_to_pose_no_recovery.xml` |
| Contract | `docs/decisions/2026-12-23-doors-measured-by-lidar.md` |
| Dependencies | the same STL-27L, in another place and behind a slotted ring; the same wheels and motors do not matter here |
| Validation | unit tests; `tools/fahrsimulation/wegprobe.py`; drives with the real software in the 3D simulation. No hardware |
| Risks | HomeMy has 3 cm on each side at 0.68 m where Amadeus has 11: what was a nuisance there (a slip on the threshold by 2 to 5 cm) stops HomeMy |
| Rollback | revert the commit; the doors of the saved map are then measured as before |
| Status | adapting |

Written anew after the source's rules, no code copied: HomeMy's outline is a cross (short, wide arms behind the axle), Amadeus' a rectangle in front of it.

| Lesson of Amadeus | HomeMy |
| --- | --- |
| The saved map's line misses the door: 0 of 2, the measured one 6 of 6 | taken over: never through a narrow door unmeasured |
| Straight and slow: 0.05 m/s, look ahead 0.20 m, no collision check of the controller | taken over, controller `Door` |
| Measure while standing; a turning robot smears the scan | taken over: a view while turning counts only until there is a better one |
| After a slip the laser is right and the position is not | taken over: a jump of the measured line counts at once |
| Wait for people in the door | taken over |
| Park in front of the door, turn, go through | not needed: the arms follow behind the axle |
| Reverse out of a clamp by 8 to 24 cm and enter again, offset | open: HomeMy does not reverse on its own today; the owner decides |
| Steer against a slip at double amount while 1 cm of air remains | open: with 3 cm of air there is little to steer with |
