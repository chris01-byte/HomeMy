# Decision: One order brings something from one table to another

Date: 2026-12-29
Status: proposed, tested in simulation only
Related: [carrying pose](2026-12-29-carrying-pose.md), [table approach](../../contracts/ros/table-approach.md), [app bridge, missions](../../contracts/api/app-bridge.md), arm repository, `contracts/auftrag.md`

## Why

The owner asked on 2026-12-29 for a robot that fetches something in one room and brings it to another, and wants to see in simulation how it drives with something in the hand before he builds anything. Until then the mission manager knew two orders, to a room and to a table. The arm session has built the other half: a program of the arm that grips, puts down, and takes the pose for driving on request.

## Decision

**The mission manager leads, the arm answers.** A third order, `bring`, strings together what is there: away from a table, drive, to the first table, `arm/holen`, straight back, `arm/haltung`, drive, to the second table, `arm/abstellen`, straight back. It is one mission with one end, so that the app shows one line and one stop button ends all of it.

**The robot drives only as the arm allows.** After each order the arm says how: not at all, straight back, everywhere. If the pose does not allow the step that is due, the robot first asks the arm for its driving pose. That also covers what a cancelled order leaves behind: the next one, whatever it is, takes the arm in before it drives.

**What the arm asks for is done, but not for ever:** the same once more, or away from the table and to it again, to where the arm has seen the object. Each at most twice per table, as the contract of the arm says. Then a person is asked, in the words of the arm.

**A crash of the arm's program does not end the order.** It comes back within 10 s and knows what the gripper holds. If it holds the object, or has put it down, the robot goes on; otherwise it asks once more.

**Without the arm nothing changes.** The packages of the arm are bound in at a fixed version (`integration/arm`). Without `roboterarm_interfaces` the robot refuses `bring` with `arm_unavailable` and drives as before.

## Rejected

- **A program of its own above the mission manager** that gives orders to it and to the arm. Two programs would have to agree on who may drive, and a stop from the app would have to reach both.
- **An action of the behaviour tree.** The tree drives; pauses, crashes, and orders over minutes are the business of the mission manager, which has rules for all of them.

## Open

- `/table_approach` stops 42 cm before the edge for putting something down, instead of 28: `dock_type` `links abstellen` ([contract](../../contracts/ros/table-approach.md), built on 2026-12-29). It asks the arm's package from where, so it needs one that knows `standplatz.abstellen`.
- The arm repository's packages for this (`ca15dc7`) are not on its main yet; `integration/arm` still names an older version without them.
- Nobody tells the robot yet where an object stands. For now the order says so; later the camera does.
- Everything on the real robot.
