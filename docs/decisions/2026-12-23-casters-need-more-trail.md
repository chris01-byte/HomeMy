# The Casters Need More Trail for Thresholds and Carpets

Status: accepted, owner decision of 2026-12-23: casters with 16 mm of trail, which the owner already has. Calculated in the 3D simulation, nothing was tried on the robot.

## Context

The owner's home has thresholds of about 5 mm and carpets of about 10 mm. The two rear casters in `homemy.step` have wheels of 30 mm and a trail of 8 mm. The trail is the level distance between the upright axis on which the caster swivels and the axle of its wheel.

## What Was Found

The trail decides, not the size of the wheel. Rolling at 0.05 m/s over a sharp edge, 0 to 8 degrees askew, 30 to 40 kg; and at 0.12 m/s onto a carpet of 10 mm that gives way by 1.7 mm under the casters:

| Trail (wheel 30 mm) | threshold 4 mm | 5 mm | 6 mm | firm carpet 10 mm |
| --- | --- | --- | --- | --- |
| 6 mm | 7 of 16 | 4 of 16 | 1 of 16 | 0 of 12 |
| **8 mm (CAD)** | 16 of 16 | 14 of 16 | 2 of 16 | 0 of 12 |
| 10 mm | 16 of 16 | 16 of 16 | 3 of 16 | 0 of 12 |
| 12 mm | 16 of 16 | 16 of 16 | 8 of 16 | 2 of 12 |
| 14 mm | 16 of 16 | 16 of 16 | 15 of 16 | 11 of 12 |
| **16 mm** | 16 of 16 | 16 of 16 | 16 of 16 | 12 of 12 |
| 20 mm | 16 of 16 | 16 of 16 | 16 of 16 | 12 of 12 |

The reason is simple. A wheel of radius *r* meets an edge of height *h* at √(2·r·h − h²) in front of its axle: 11 mm for 5 mm, 14 mm for 10 mm. If the swivel axis lies further ahead than that, the edge pushes the caster straight. If it lies behind that point, as with 8 mm, the edge turns the caster across, it jams, and the drive wheels spin.

Larger wheels with a long trail (35/15, 40/20, 50/25 mm) do it as well, but they do not fit under the base plate, which is 36 to 40 mm above the floor.

Whole drives through the 0.68 m doors of the second home, over 5 mm thresholds and past the handles (`wegprobe.py --physik`, final software of this day):

| Casters | arrived | wheels spun |
| --- | --- | --- |
| 30 mm, trail 8 mm (CAD) | 79 of 81 | 22 times |
| 30 mm, trail 16 mm | 97 of 98 | never |

So the software copes with the casters of the CAD on 5 mm, with a try more now and then: both failures were casters that jammed again and again. It does not get them onto a firm carpet.

## Decision

The casters of the robot are furniture casters of Dörner + Helmer: 30 mm wheel, 38 mm high, 16 mm of trail ("Ausladung" in the shop), 20 kg each. The owner has them; those in `homemy.step` are not drawn to scale. In the model each of them carries about 7 kg, and 38 mm is the height of the base plate above the floor.

The values come from the shop and are not measured yet. 16 mm is just enough: with 14 mm one of 16 thresholds of 6 mm and one of 12 firm carpets failed. So measure the real ones once, from the middle of the swivel axis level to the axle of the wheel.

By hand, without the robot: press a caster to the floor with about 5 kg and push it over the threshold and the edge of the carpet. If it turns across, its trail is too short.

## Limits

- The edges in the simulation are sharp. A bevelled strip is easier.
- How far a carpet gives way is assumed: 1.7 mm, 3.6 mm, or 7.6 mm under the casters. With the casters of the CAD: 0, 2 to 4, and 6 of 6.
- Grip (0.8 for the tyres, 0.5 for the casters) and the distribution of the weight are assumed.
- In `homemy.step` the casters do not touch the floor yet: the left one ends 3 mm above it, the right one 1 mm.

## In the Simulation

`casters_mm` in `homemy_simulation/config/mass_model.yaml` holds the values of the casters the owner has. Other casters for one drive, for example those drawn in the CAD: `casters_mm:=30,8` (`home_sim.launch.py`), `--rollen 30,8` (`fahrt.py`, `wegprobe.py`). Both homes now have thresholds of 5 mm and soft carpets of 10 mm.
