# Decision: How HomeMy carries something while it drives

Date: 2026-12-29
Status: proposed, tested in simulation only
Related: [motion gate, rule 9](../../contracts/ros/motion-gate.md), [table approach](../../contracts/ros/table-approach.md), [the arm is a repository of its own](2026-12-26-one-repository-per-robot.md)

## Why

Until now HomeMy drove with hanging arms, and every part of the driving software counted on that. The owner asked on 2026-12-29 for the next step: the robot fetches something from one room and brings it to another. The owner wanted to know first, and before the robot is built, which pose of the arms holds an object safely and does not disturb driving.

What a pose has to do:

- hold the object upright, at most 0.85 kg, for as long as a drive takes;
- keep the robot as narrow as with hanging arms: at 0.68 m a door leaves 3 cm on each side;
- let it turn where it can turn today;
- hide little from the L2, which sits between the arms;
- keep clear of the robot's own body, and let go of nothing when the power fails.

## Decision

The arm hangs, and only the hand is bent forward: **J1 to J6 = 0, 0, 5, 25, 90, 65 degrees**, for both arms alike. The object stands beside and just ahead of the base, its bottom 51 cm above the floor. If the gripper pointed down by some angle when it gripped, J4 is larger by a quarter of it, and J6 = 90 − angle − J4: the object stays upright, and the hand 3 cm away from the bell. For 40 degrees that is 0, 0, 5, 35, 90, 15.

| Pose | outside | ahead | turning circle | to the body | highest torque | pulls forward | hidden from the L2 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hanging | 31.0 cm | 6.9 cm | 33.3 cm | | | | |
| "tragen" of the arm repository | 32.9 cm | 39.1 cm | 41.3 cm | 4.3 cm | 76 % | 0.93 kg·m | 31 % |
| hand straight ahead | 32.9 cm | 22.9 cm | 33.4 cm | 1.6 cm | 52 % | 0.38 kg·m | 11 % |
| **this one** | **31.0 cm** | **29.7 cm** | **34.2 cm** | **4.0 cm** | **52 %** | **0.61 kg·m** | **28 %** |

Outside and ahead count from the middle of the robot, the turning circle from its drive axle. The torque is the share of what the motor holds for good, with 0.85 kg. Two arms forward may pull 1.5 kg·m before HomeMy tips at a hard stop. Hidden is the share of the floor and the air beside the way ahead, on the side of a hand with a 30 cm bottle. `tools/fahrsimulation/tragehaltung.py` works all of it out from the model of the arm, and searches.

So HomeMy is no wider than with hanging arms, and turns in the same circle. **Nothing asks for a change of the chassis.**

**The outline follows the arms.** `carrying_hands` in `homemy_description/config/geometry.yaml` describes the hand and the object, `arm_poses` the two poses that driving knows, with 1.5 to 3 degrees to spare in most joints. The motion gate hears the joints and says on one topic whether a hand is ahead; the door rule and Nav2 take the outline from there. An arm in any other pose holds a mission, and the order says so and goes on by itself. Always both sides count, whichever hand carries: the way does not depend on which hand gripped.

**A handle of a door is higher than the hand.** It sits at 1.05 m, the top of a 30 cm bottle at 0.81 m. So beside handles only the hanging part of the arm counts, as before.

## What it was tested with

Simulation and calculation only, no real arm and no real object.

- **Drives in 100 invented homes, by calculation, a hand ahead on both sides:** 294 of 300 arrived, with hanging arms 293. The six that did not, and the only touch, had other reasons ([another way round](2026-12-29-another-way-round.md)); since then they arrive.
- **100 random narrow doors of 68 and 70 cm:** 99 driven through without a touch, one waits in front; with hanging arms 100.
- **Shocks at the object:** 2.3 m/s² at a hard stop of the motion gate and on the edge of a carpet, 8 m/s² at an emergency stop. The arm's own simulation holds the object with the usual 20 N up to six times that, and does not hold it when the friction is 0.2 instead of the assumed 0.6: a wet or greasy glass can slip.
- **Power failure:** the hand sinks by 19 cm, touches neither the robot nor the floor, and the gripper keeps the object.
- **A full mug:** the water rises by 3 mm in a gentle drive and by 11 to 26 mm at thresholds, carpets, and hard stops (estimated). So at least 3 cm have to stay free below the rim.

## Rejected

- **The pose "tragen" of the arm repository.** 9 cm more ahead and a turning circle of 41 cm: in the calculated drives only 4 of 9 orders ended, with five touches. It stays the pose in which an arm waits in front of a table.
- **The hand straight ahead.** Shorter, but 1.9 cm wider on each side. That is what a door of 68 cm has left.
- **An outline that follows the joints in every pose.** Every pose would then have a way of its own through every door, and a robot that reaches out into the room could still not see everything that is there. Two poses are enough for driving.

## Open

- The L2 counts posts and walls that the small LiDAR sees as well as soon as an arm reaches beyond the outline that it knows. It has to learn the new outline, otherwise it holds the robot in front of narrow doors (the L2 session).
- The way of the arm from the table into this pose, and the order as a whole: grip, drive, put down.
- Boxes: up to 6.5 cm square they stay inside the outline.
- Everything on the real robot, first of all friction and the sinking arm.

## Way Back

`arm_joint_topics: [""]` in `homemy_motion_gate/config/motion_gate.yaml`, or `arms_report:=false`: the driving software counts on hanging arms as before. That holds only as long as they do hang.
