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

## Practised with an arm that fails (2026-12-30)

The whole software with the L2 in the home `zuhause_2`, a mug from the kitchen table to the desk, the arm played by its stand-in (`a882237`) five times as fast as the real one. What it answers is given beforehand (`arm_outcomes`).

| What the arm says | What HomeMY does |
| --- | --- |
| something is in the way of the mug (`zugestellt`) | goes back, comes again, takes it |
| its fingers have closed on nothing (`leer`) | asks once more without moving |
| no free place on the desk (`kein_platz`) | takes the mug back into the driving pose, goes away, comes again, puts it down |
| the mug is not there (`nicht_gefunden`) | ends the order, the app says so in the words of the arm; the next order to the hall runs as ever |
| the mug has slipped out of the gripper over the desk (`verloren`) | ends the order and asks somebody to look; the next order first takes the arm in from over the table, then drives |

The first three in one order: 13.8 m in 502 s. The last two with a drive to the hall after each: 24.5 m in 635 s. Nothing touched, 27 to 28 cm before the edge to take, 41 to put down.

One mistake came to light. The stand-in gave back a place on the map as one that it had measured from the robot, and HomeMY looked for the mug 3.6 m behind the edge of the table. The arm session has put that right on its side. HomeMY now goes by the old place if the new one lies further than 1.5 m from its middle, for there the camera in the hand sees nothing.

## Rejected

- **A program of its own above the mission manager** that gives orders to it and to the arm. Two programs would have to agree on who may drive, and a stop from the app would have to reach both.
- **An action of the behaviour tree.** The tree drives; pauses, crashes, and orders over minutes are the business of the mission manager, which has rules for all of them.

## Open

- An order lasts minutes: with the real arm about three for taking and three for putting down, besides the way.
- The stand-in moves the arm but sees and touches nothing. Whether the real arm finds and holds a thing is for the arm repository to show.
- Nobody tells the robot yet where an object stands. For now the order says so; later the camera does.
- Everything on the real robot.
