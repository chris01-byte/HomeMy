# A Support in Front Keeps the Robot From Falling on Its Face

Status: proposed on 2026-12-27, before the chassis is built. The rule for the arms goes to the arm session, the support is for the owner to decide. Simulation only, with estimated weights.

## Context

The PMU session asked what happens when the wheels stop at once while the robot drives: at an emergency stop, or when the motors lose their power. The gear locks itself, so the wheels stand within milliseconds.

The drive wheels sit in front, 9 cm ahead of the middle of the robot, the casters behind. Nothing supports it ahead of the wheels. With hanging arms the centre of mass lies 8.5 cm behind their axle. What counts is how hard both arms with their load pull forward: weight times way forward from the middle of the robot, in kg·m.

`python3 tools/fahrsimulation/kippen.py` works it out for the weights in `mass_model.yaml` (35 kg estimated by the owner, 2.5 kg per arm weighed) and lets the robot stop in the simulation:

| Both arms pull forward with | falls from (calculated, cautious) | stop from 0.12 m/s | 0.20 m/s | 0.30 m/s |
|---|---|---|---|---|
| hanging | 0.49 m/s | nods 1° | 2° | 2° |
| 1.0 kg·m | 0.31 m/s | 1° | 2° | 3° |
| 1.5 kg·m, both bent with 0.85 kg each | 0.24 m/s | 2° | 3° | **falls** |
| 2.0 kg·m | 0.17 m/s | 2° | 5° | **falls** |
| 2.6 kg·m, more than both arms can do (2.4) | 0.09 m/s | **falls** | **falls** | **falls** |

Starting backwards pushes it forward just as a stop does: away from a table that is 0.05 m/s. Orders drive at 0.12 m/s at most, by hand it is 0.20 m/s. Standing, it falls from about 3.2 kg·m on, a robot of 30 kg from 2.8.

## Proposal

1. **A rule for the arms.** While the robot drives, both arms with their load pull forward with 1.5 kg·m at most, while it stands with 2.2. Then it only nods at every speed that is allowed today. The arm session agrees: one arm alone stays below 1.2 wherever it reaches, and today only one works at a time. It takes the rule up for the day when both do. To be worked out again once the robot has been weighed.
2. **A support in front**, two rounded gliders or small ball casters under the base plate, 18 cm ahead of the middle, 10 cm to the left and to the right. They end 12 mm above the floor, so they are 26 mm tall. In normal driving they touch nothing. If the rule fails, the robot leans on them instead of falling: up to 2.0 kg·m even from 0.30 m/s, with stretched arms from 0.12 m/s.
3. **More room around the drive wheels.** In `Roboter_HomeMY.step` (2026-11-20) a wheel of 152.4 x 25.4 mm turns in a slot of 30 x 140 mm in the base plate and has 2 mm around it, and as little to the front corner of the tub, at the height of the axle. The left wheel is drawn 2 mm further forward than the right one: there it touches the plate, and 0.3 mm are left to the tub. A real tyre will rub. Draw both wheels in one line and leave 5 mm all around, in the plate a slot of 36 x 146 mm.

## What Was Tried and Not Chosen

| Idea | What it does | Why not |
|---|---|---|
| Wheels 3 cm further forward | most of all: stretched arms fall only from 0.25 m/s | the casters carry more, the drive wheels less: thresholds of 6 mm 0 of 20 instead of 20 of 20, of 5 mm 18 of 20, firm carpets 17 of 20; the tub needs new cut-outs |
| Battery and computer 10 cm further back | 1.5 kg·m falls from 0.31 instead of 0.24 m/s | the same: thresholds of 6 mm 0 of 20, firm carpets 16 of 20 |
| Both 5 cm further back | half of that | thresholds of 6 mm 16 of 20 |

The doors are not what speaks against the wheels in front. With the whole software in the second home, turning with 36.7 instead of 34.3 cm of tail, the robot drove into the kitchen, to the kitchen table and back, and into the bath and back, and touched nothing. But once its casters stood at the edge of the 5 mm threshold of the kitchen and the wheels spun. It went back 24 cm, tried again, and needed 142 instead of 114 s.

With the support and the weights as planned, thresholds of 5 and 6 mm (20 of 20 each, 0 to 8 degrees askew, 30 to 40 kg) and carpets of 10 mm (40 of 40) are as before, and the support touches none of them. The whole software also drove to the living room and to the table with it.

## Risks and Rollback

- All weights but those of the arm are estimates. Weigh the robot, and measure where its centre of mass lies, before it carries anything.
- Things between 12 and 38 mm high that used to pass under the front of the base plate now meet the support.
- The simulation does not know how far a load in the gripper slips at such a stop.
- Rollback: take the support off; the software knows nothing of it.
