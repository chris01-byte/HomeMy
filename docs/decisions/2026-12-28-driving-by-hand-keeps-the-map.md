# Driving by Hand Keeps the Map

Status: accepted, owner decision of 2026-12-28. Tested in simulation, never run on the robot.

## Context

A person could drive HomeMy with the controller only in mapping mode, and mapping mode begins a new map every time. Whoever only wanted to move the robot, for example away from a wall, had an unsaved map afterwards. The robot then took no orders until that map was saved in place of the old one, whose rooms no longer fit it, or until a restart. Two hints of the robot sent people exactly there: "Fahr ihn bitte von Hand ein Stück davon weg".

The L2 session noticed it on 2026-12-28 while it wrote the guide for the first drives to a table. Pushing the robot is no way out: its gears hold the wheels even without power.

## Decision

- **A second switch in the app, „Von Hand fahren“.** The command `drive` beside `enable`, the state `driving` beside `active` (`contracts/api/app-bridge.md`). The robot keeps its map and follows its position on it, and takes orders again as soon as that has ended.
- **The same rules as in mapping mode.** It has to be switched on, ends by itself after 300 s without input, at a fault, and at a shutdown; letting go, a lost controller, and the emergency stop hold the robot; at most 0.20 m/s and 0.70 rad/s. **There is no collision protection** ([owner decision of 2026-12-23](2026-12-23-no-collision-protection-by-hand.md)), and the app says so while it is on.
- **From one to the other only through "off".** Otherwise one wrong button throws away a map that somebody has just driven.
- **Two topics instead of one.** `/homemy/mapping_mode/active` still says that somebody may drive by hand, for the motion gate and the missions. Only the localization listens to the new `/homemy/mapping_mode/new_map`. Neither the gate nor the missions changed, so nothing that keeps the robot from driving was touched.
- **Hints name the button.** The robot and the app say „Von Hand fahren“ where they ask for it, and no longer ask anybody to push the robot.

## Evidence

Simulation, 2026-12-28:

- **Whole software** (`fahrt.py raum --l2 --zuhause zuhause_2 --ziel kueche,hand:flur,bad`): an order to the kitchen; then a simulated person drives 3.5 m with the controller, through the 68 cm door into the hall, in 52 s; the next order starts 1.5 s later and arrives in the bathroom. No contact, position at most 5 cm off, no second try. The same drive runs on GitHub as "von_hand".
- **The chain from the app to the drive** (`test_drive_sim_e2e.py`): driven on by hand for 0.5 m the robot stays in navigation mode on the same map, trusts its position the whole time, refuses an order meanwhile, and takes the next one afterwards.
- **Parts:** `test_mapping_mode_core.py`, `test_mapping_mode_node.py`, `test_localization_manager_node.py`, the Swift tests of the app, and its mock.

## Impact

Safety: a second way into driving without collision protection, for the same person, with the same controller and the same limits. It is not easier to switch on by mistake than mapping mode.

First start: the checks of the wheels in `docs/runbooks/first-bring-up.md`, section 7, use it, so that no map of a robot on blocks is left behind.

## Risks and Rollback

- Who drives by hand for a long time without a map of that place, for example into a room that was never mapped, may leave a robot that does not know where it is. It then searches the whole map and says so; no order is accepted meanwhile.
- Rollback: `git revert`. An older robot refuses `drive` as an unknown command, and an older app shows an unknown state and offers only the stop.
