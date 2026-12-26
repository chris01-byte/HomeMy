# Navigation Geometry and Safety Commissioning Contract

Status: proposed for HomeMy; no source navigation configuration or real-motion profile copied.

Owner: HomeMy navigation and safety integration.

Source reference: chris01-byte/Roboter_ws src/robot_navigation/ at commit 05439c7a13d7a92e69b9eb4663e3a2a1b44626a1.

## Scope

HomeMy may assess hardware-independent Nav2, localization, and dry-run behavior from the source navigation package. The source vehicle geometry, LiDAR mounting, obstacle layers, costmaps, map data, command chain, and live parameters are not HomeMy defaults.

HomeMy has no autonomous exploration. A person maps the home once by manual driving, and rooms are defined in the app on the saved map; see `docs/decisions/2026-11-16-manual-mapping-and-app-room-management.md`. Source exploration behavior is not portable.

HomeMy does not use VL53 near-field hardware. Therefore the source VL53 obstacle layers and VL53-driven collision-monitor configuration are not portable. Removing those files is not a replacement for a HomeMy obstacle-detection and safe-stop design.

The separate [Obstacle protection contract](obstacle-protection.md) assigns the local protection roles: the STL-27L covers the floor plane at about 0.15 m all around, and a Unitree L2 at the tower front covers 3D geometry above that plane in front of the robot. Both use local geometry, not remote AI or semantic classification.

Navigation is hybrid ([decision](../../docs/decisions/2026-12-20-4d-lidar-on-tower.md)): maps and localization stay 2D, and the algorithms may come from the source package. L2 points in a height band from 0.03 m to robot height enter the local obstacle layers and the collision monitor. Because the L2 does not see beside and behind the robot, obstacles seen earlier stay in the costmap until a live sensor clears them.

## Safe Default

Navigation starts in simulation or a non-moving drivebase profile. A successful plan, valid map, ready LiDAR, valid depth image, or localization result never authorizes movement. Any missing, stale, ambiguous, or uncommissioned safety dependency keeps the movement path closed. During an active mission this is a pause: motion continues by itself when the dependency is healthy again, as decided in `docs/decisions/2026-11-17-self-healing-and-latching.md`.

## Required HomeMy Evidence

| Area | Required evidence before real navigation |
| --- | --- |
| Footprint | measured base_link origin, chassis outline, wheels, bumpers, cables, sensor housings including the L2 housing (38 mm from the tower front at 0.92 to 1.00 m, behind the front edge of the base), fixed protrusions, and every permitted operating configuration |
| Padding | documented safety margin derived from measurements and the intended environment; no source robot radius or footprint is reused |
| LiDAR installation | commissioned STL-27L pose, direction, masks, normalized scan, timestamp limits, and known blind zones; commissioned L2 pose, self filter for body and moving arms, height band, point-age limits, and coverage boundary |
| Drivebase | commissioned ESS23-RS odometry, acceleration, braking, speed limits, and verified stop behavior |
| Obstacle protection | separate HomeMy obstacle-protection contract with STL-27L floor-plane coverage, the L2 3D protection volume and coverage boundary, stale-data behavior, response path, degraded envelope, and safe-stop evidence; source VL53 assumptions are absent |
| Safety path | independent emergency stop, movement gate, command ownership, zero-command behavior, restart behavior, and fault behavior |
| Navigation configuration | HomeMy costmaps with an L2 obstacle layer, a collision monitor fed by both sources, planner/controller settings, map policy, 2D localization criteria, reverse and in-place rotation rules, and synthetic plus physical tests |

The footprint must represent the widest and longest permitted configuration, including all relevant fixed equipment. Any later arm, payload, bumper, or sensor-envelope change requires a new measurement and navigation review.

## Staged Acceptance

1. N0: use synthetic maps and the non-moving drivebase profile to test planning, cancellation, terminal status, and failure behavior.
2. N1: verify the HomeMy LiDAR installation, frame, masks, scan normalization, and stale-data response with no motion.
3. N2: publish and inspect the measured HomeMy footprint in the local costmap with no motion; test narrow-passage rejection on synthetic maps.
4. N3: test the complete HomeMy movement gate and obstacle-protection design by fault injection while motion remains disabled, including absent and stale STL input and, in every L2-required region, stale or sparse point clouds, missing L2-to-base_link transform, self-filter loss, and device loss.
5. N4: after N0-N3 and the applicable D0-D3 evidence pass, perform a bounded low-speed physical drive test with the completed safety chain only after explicit human approval.
6. N5: only after N0-N4 pass, validate localization, route planning, cancellation, and safe stop in the intended operating environment.

A source robot_navigation test or a valid Nav2 plan is not HomeMy hardware acceptance. A safety chain with no validated obstacle source must fail closed.

## Source Parts Not Accepted as Defaults

- VL53-specific costmap layers and collision-monitor configuration.
- Amadeus chassis footprint, robot radius, clearance, padding, and door assumptions.
- Source map files, map fingerprints, static map transforms, semantic targets, and environmental data.
- Source velocity-smoother values, progress thresholds, timeouts, costmaps, planner/controller tuning, and real-navigation launch profiles.
- Calibration, camera mounting, depth thresholds, device aliases, and protection assumptions of the source robot's OAK-D-S2. HomeMy uses the same model, but these values belong to the source unit and its mount.
- Any source mission or behavior-tree integration whose HomeMy safety and customer-workflow contract is not yet selected.

## Validation

Before real hardware tests, HomeMy navigation must pass synthetic tests for footprint collision, narrow passages, map and transform freshness, localization rejection, planning failure, cancellation, stale obstacle input, missing obstacle input, lost command ownership, and restart. L2-required regions must additionally validate point-cloud age and density, L2-to-base_link transform freshness, the self filter with moving arms, device loss, and conservative stop behavior.

Results must distinguish simulation, motorless tests, and approved physical tests.

## Rollback

Keep navigation in simulation or non-moving mode, remove it from customer service composition, and retain the independent movement gate. An STL-only degraded profile is permitted only inside an already documented HomeMy operating envelope. Do not restore source geometry, source VL53 configuration, source OAK calibration, or old live settings as a shortcut.
