# Drive ramps and planner values

| Field | Content |
| --- | --- |
| Capability | HomeMy follows drive commands as fast as they come, and the simulation shows when it does not |
| Source | chris01-byte/roboter_ws, branch `claude/blissful-pasteur-s1eivj`, commit `1dcf96f`: `tools/kartierung/antriebsmodell.py`, `tools/simulation/raumfahrt_sim.py` (class `Ess23Antrieb`), `src/robot_navigation/config/nav2_params_real.yaml`, `src/robot_bringup/config/nav2_raumfahrt.yaml` |
| Destination | `homemy_simulation/ess23_sim.py` (model), `homemy_drivebase/config`, `homemy_navigation/config`, `homemy_motion_gate/config` (values) |
| Contract | `contracts/hardware/drivebase-commissioning.md` step H3, `contracts/ros/motion-gate.md` |
| Dependencies | same ESS23-RS motors and 10:1 gears as Amadeus; other wheels (152.4 mm), track and weight |
| Validation | unit tests of the ramp model against the numbers measured on Amadeus; mapping drive in the 3D simulation. No hardware |
| Risks | the model takes 0.09 s from the register to the motion and 12 % brake share from Amadeus; HomeMy is heavier |
| Rollback | `motor_ramps:=false` for the model, revert the commit for the values |
| Status | adapting |

Written anew for HomeMy after the source's rules, not copied: the source works on speed commands, HomeMy's simulated motor on the registers the real driver writes.

Doors: the idea of measuring a door by laser and driving straight through its middle comes from `src/robot_navigation/robot_navigation/einparken.py` and `tuerweg.py` (commit `189faf15`). `homemy_navigation/door_path.py` is written anew: other geometry, no parking, no code copied. See `docs/decisions/2026-12-23-doors-measured-by-lidar.md`.
