# Localization Contract

Status: proposed. Simulation only, never run on the robot.
Owner: `src/homemy_navigation`, node `localization_manager`.

## Purpose

Says whether the position on the map can be trusted, and whether the robot stands somewhere else than its wheels say. How it finds the position: `src/homemy_navigation/README.md`.

## Interface

| Topic | Type | Meaning |
| --- | --- | --- |
| `/homemy/localization/ready` | `std_msgs/Bool`, 5 Hz | the position is trusted. Silent for 1 s: it is not |
| `/homemy/localization/moved` | `std_msgs/Header`, once, not latched | the robot may stand somewhere else than its wheels say. `frame_id`: `moved`, or `unknown` if nobody can exclude it |
| `/homemy/localization/real_way` | `geometry_msgs/PoseStamped`, once a second and at once when the wheels have slipped, only while `/l2/footing` comes | where `base_link` stands in the frame of its wheels (`odom`) as if they had not slipped since this program began. For whoever remembers places in that frame (`homemy_motion_gate/real_way.py`) |
| `/homemy/localization/map_lost` | `std_msgs/Empty`, once, not latched | slam_toolbox has crashed, and its map is gone. Mapping mode ends (`map_lost`), so that the person knows; the map manager still has the last picture of the map, which can be saved |
| `/homemy/localization/look_again` | `std_msgs/String`, to the manager | the robot does not get on: compare the scan with the map again |
| `/map_updates` | `map_msgs/OccupancyGridUpdate`, with every change and every 5 s | what the saved map still shows and is not there any more, as free floor, and the narrow places that `door_path` leaves alone, as walls. For whoever plans a way; `/map` stays as it is |
| `/homemy/door_path/shut` | `geometry_msgs/PolygonStamped`, latched, to the manager | lines across narrow places, in pairs of points on the map: in this drive another way leads there (`docs/decisions/2026-12-29-another-way-round.md`). Empty: all are open again |
| `/homemy/localization/status_json` | `std_msgs/String`, latched | mode, reason, position, for the app and the log |

## Trusted

AMCL is sure, and the scan fits: 80 % of its points lie within 15 cm of a wall of the map, or as much as fitted where a search has just found the robot. Afterwards 60 % are enough. Where the robot was known to be, the same is enough on known ground alone, if at least half of the points lie there: 75 % to trust it again, 65 % to go on. So the robot knows where it is in front of a cupboard that was closed during the mapping run. If it stands and less than 75 % fit even there, it compares the scan with the one from the beginning of the halt: if all around looks different, somebody may have carried it away, and it looks for itself. Numbers: `src/homemy_navigation/README.md`.

**The wheels keep watch over AMCL.** From the last place where 80 % fitted, and no worse than where the wheels said, the manager counts on with the wheels. If AMCL differs from that by more than 10 cm or 5 degrees (and 3 cm, 1.5 degrees per metre, 3 % of what the robot has turned), it compares the scan with the map at both poses, only on ground that is known at both. If it fits clearly better where the wheels say, AMCL is put back there (`initial_pose_source`: `its wheels`), which takes 1 to 2 s. If it fits no worse where AMCL says, the wheels have slipped, and the manager counts on from there. In between it waits until it is clear. Without this AMCL took the back of an open cupboard for its closed front: 34 cm wrong within 70 cm of way, and trusted.

**They also vouch for a position that the scan no longer proves.** In a home that has been rearranged suitcases and open doors hide the walls, and less than 60 % of the scan fits although the robot is where it thinks. The position stays trusted while the scan fitted well at most 6 m of way ago and AMCL has followed the wheels within the limits above, whatever its covariance says. On a longer way the manager searches 60 cm and 60 degrees around the robot, beside its other work: the position holds if the scan fits best within 10 cm and 4 degrees of it. After the wheels have spun and with too much around it that is new, the robot stands where they began to spin ([decision](../../docs/decisions/2026-12-29-homes-of-others.md)).

**But the scan may overrule them.** While less than 80 % of the scan fits, the same search runs once a second, whether the wheels vouch or not. If it finds the robot three times in a row at the same place, more than 10 cm or 4 degrees from where it takes itself to be, and at least 10 % more of the scan fit there (and 60 % at all), AMCL is put there (`initial_pose_source`: `where the scan fits … cm away`). The wheels had slipped at a threshold, and the position had run 25 cm ahead ([decision](../../docs/decisions/2026-12-30-a-straight-run-into-tight-gaps.md)). Not while the next paragraph holds and the wheels vouch: then something stands otherwise than on the map.

**When the wheels slip, the scans tell how far the robot has come.** The program of the L2 lays every scan on an earlier one (`/l2/footing`). From 3 cm or 4 degrees on, counted from where the robot came to this place, at most 50 cm and 40 degrees away, the manager checks that by comparing the scan from there with the present one. If they do not contradict, AMCL is put right as soon as it is 4 cm off (`initial_pose_source`: `its scans: …`). The position stays trusted, and the robot does not stop ([decision](../../docs/decisions/2026-12-30-wheels-that-slip.md)).

`status_json` names both: `agreement`, and `on_known_ground` as [agreement there, share of the points there].

## What Is Not There Any More

A box that stood in the hall while the map was made, a chair that has moved, a door leaf that is shut now: the map shows them for good. The manager has the scan, the map, and a position that it trusts, so it notices when the LiDAR sees right through such a place: ten looks from two places 0.4 m apart, or fifteen from one, not further away than 2.5 m, only while the robot hardly turns and at least 80 % of the scan fits, or, in a home that has been rearranged, the search around the robot finds it within 5 cm and 2 degrees of where it takes itself to be. A place counts as still there if a point of the scan lies within 12 cm and nothing else on the map lies nearer to that point.

- **Who takes it over:** the static layer of the global costmap (`subscribe_to_updates`) and `door_path`, which then no longer waits in front of a narrow place that does not exist.
- **Who does not:** AMCL and the manager itself. What is gone does not mislead them, and a mistake here must not reach the position.
- **It comes back** as soon as the LiDAR sees it there again three times. After that it takes four times as many looks. Glass shows itself only from right in front.
- **Nothing is saved.** After a restart the map is as it was, until the robot has looked again.

The robot still stops for everything that its sensors see. What the map alone knew, a pane of glass seen from the side, may cost it a way up to there.

## No Way

The mission manager says `no way` on `/homemy/localization/look_again` when the planner finds none. The robot then compares the scan with the map, and forgets what it can see anew from where it stands. How much, depends on how often there was no way around here (within 1 m, and not more than 60 s apart):

1. **First:** the local costmap, and the global one within 2.5 m to each side. What it does not see from here it keeps. When it forgot everything, it also forgot what barred the shorter way, turned back to that, saw it, and so to and fro for a whole order.
2. **Second:** the same, and small things of the saved map count as gone for whoever plans a way: what stands free on it, is at most 0.8 m from corner to corner, and has not been seen for ten minutes. The robot goes there and looks. What it sees there is back at once.
3. **Third:** everything. Somebody may have stood where it does not see now.

The costmaps are also emptied everywhere when the position turns out to be more than 10 cm or 3 degrees off, or has been found anew: what they show lies in the wrong place then.

## Moved While Nobody Counted

Without power the motors neither hold the wheels nor count their turns. A motor that cannot be stopped goes on turning, and nobody counts that either. As soon as the drive is ready again (`/homemy/drivebase/state_json`: a new `motors_on_since`, or `cannot_stop` before), the manager compares the last scan from before with the first one after, about 1 to 5 s later.

1. **`moved`** if the two scans differ. The position is put right as well, or the whole map is searched.
2. **`unknown`** in every other case in which it cannot say that the robot stands where it stood: no scan from before or after, not in navigation mode, no position, the manager itself has just started, or the wheels spin before it has looked.
3. **Nothing** only if the two scans show the same picture. What anybody remembers of the way stays true.

Whoever remembers anything relative to the wheels forgets it with `moved` and with `unknown` alike: a way back, what stood in a blind sector, the edge of a table. Navigation orders do not run meanwhile, because after a loss of motor power the robot waits for a new order of a person (`motion-gate.md`, rule 6).

`door_path` forgets the way on which the robot has come, and leaves the doors where it has measured them: this time it was the robot that moved, not its position on the map.

## Failure Behavior

If the manager is not there, `/homemy/localization/ready` falls silent and the motion gate stays shut for navigation. When it is back it says `unknown` once.

## Validation

`src/homemy_navigation/test/test_localization_manager_node.py` (pushed by 11 cm and 20 degrees, pushed too far, not pushed, no scan, mapping, wheels that spin, a motor that could not be stopped, a restart) and `test_door_path_node.py` (no way back afterwards). In the whole software: GitHub drives "geschoben" and "nothalt".

Limit: a push of 5 cm or 5 degrees differs clearly, one below 3 cm does not (`scan_pair.py`). After less the robot goes back beside its own way by as much, and the motion gate guards it as always.

## Rollback

What is gone stays on the map for planning if `subscribe_to_updates` is false in `nav2.yaml` and nobody publishes `/map_updates`.

Nobody has to listen to `moved`; without it everybody keeps what they remember, as before 2026-12-25.
