# What gets behind a strut of the small LiDAR stays known

Status: accepted (driving session). Simulation only.

## Context

In the ninth round of the counter-check the robot touched something for the first time since round 4 (191d9543, home w1_4, arms hanging, 2026-12-30). It stood in a doorway, 9 degrees askew, and went back. Its left arm came against the corner of the wall, at 0.05 m/s. The motion gate closed at 1 cm, and the arm stopped 0.3 cm from it, which the simulation counts as a touch.

Four things came together:

1. **The small LiDAR is blind there.** It looks through a ring in the base, and two struts of that hide 14 degrees on each side, 125 to 139 degrees from straight ahead. Right behind them hang the arms. The corner had been in view until the arm was 11 cm away from it, and then lay behind the strut. The motion gate remembered nothing. Its contract had named that gap since November.
2. **The door allowed 1 cm beside the arms** (owner decision 2026-12-23). So the corner did not count while only its visible side was seen, beside the arm. With the usual 3 cm the robot would have stopped 1 to 2 cm away.
3. **The robot was not on its way.** Two minutes earlier it had been steered straight back several times, a rule of that morning. By that the stop latch of the L2 lost a turn of 14 degrees out of what it remembers of its own commands. When nobody steered any more, it drove those commands backwards, 14 degrees askew.
4. **`door_path` did not know the corner any more either**, and found the way back free.

## Decision

1. Whatever the robot takes into a blind sector by its own motion stays known there, as its wheels tell, until the scan can look there again. Then the scan counts. After 5 minutes it is forgotten (`homemy_motion_gate/behind_the_struts.py`). Single beams without an echo are no blind sector; that takes 3 degrees.
2. The motion gate counts these points like all others. So does `door_path` wherever it asks for room (`DoorPath.steady`), but it measures no door with them.
3. Without `door_path` steering, the robot goes back only as far as the L2 is sure to remember its way rightly: what it has driven since it was last steered back askew, by more than 3 degrees (`WayBack.told_right`).

The L2 session has been asked to compare turns in its latch, and to guard those sectors itself instead of leaving them to the small LiDAR.

What gets into a blind sector by itself, while the robot stands, is still not known: nobody has seen it stay there. Above 16 cm the L2 looks.

## Evidence

- The scene, calculated with the outline, the mask, and the noise of the scan, and 0.3 s until the wheels stand: without the memory the arm stops after 18.5 cm, 0.4 cm from the corner (recorded: 18.5 cm, 0.3 cm). With it after 12 cm, 3.4 cm away (`test_behind_the_struts.py`).
- Corners 0.5 to 4 cm inside the outer edge of the arm, robot straight or 9.5 degrees askew, side margin 1 cm: without the memory between a touch and 0.6 cm in 9 of 10 cases, with it 2.2 to 5.6 cm in all of them.
- The latch alone: 30 cm in, a turn of 14 degrees, 7.5 cm on, twice 10 cm straight back and on again. Then its own way back lies 3.2 cm beside the robot's track after 20 cm, 14 degrees askew. Without the steps back: 0.1 cm.

## Consequences

- The motion gate listens to `/odom`. Without it, or if that is older than the scan by more than 0.3 s, it remembers nothing, as before.
- While the wheels spin on the spot, the memory moves although the robot does not. `door_path` notices that and forgets; the gate may stop for something that is further away than it thinks, or the other way round.
- For the chassis: 28 of 360 degrees behind the arms are hidden by two struts. Thinner ones there would be better, but nothing has to be rebuilt for it.

## Way back

`self.struts.look` in `motion_gate_node._on_scan` and in `door_path_node._on_scan`, and `told_right` in `WayBack.ask`, each on its own.
