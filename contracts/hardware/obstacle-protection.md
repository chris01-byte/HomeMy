# Obstacle Protection Contract

Status: proposed for HomeMy. On 2026-12-20 the 3D role moved from a future OAK 4D to a Unitree L2 ([decision](../../docs/decisions/2026-12-20-4d-lidar-on-tower.md)). The L2 driver, the obstacle filter and the Nav2 parts with a stop latch exist in `src/homemy_l2`. In the simulation they protect the complete robot (`use_l2:=true`, [decision](../../docs/decisions/2026-12-23-l2-in-navigation.md)); on the robot they are switched off and have run only against a synthetic L2.

Owner: HomeMy navigation and safety integration.

## Purpose

This contract defines the HomeMy obstacle-protection boundary after removal of the source VL53 assumptions. It assigns local sensing roles before real navigation or motion is accepted.

The STL-27L is the primary local 2D protection input for the floor plane at about 0.15 m, all around the robot including the rear. A Unitree L2 4D LiDAR at the tower front is the local 3D protection input for larger or higher obstacles above the STL scan plane in front of the robot. Both roles rest on measured geometry, not object classification. OAK cameras are not protection inputs.

This is an operational protection contract, not a claim that a camera or LiDAR is a certified functional-safety device. The independent emergency-stop and any required hardware safety controller remain separate from the ROS perception path.

## Scope and Non-Goals

In scope:

- local STL-27L scan health and protected floor/near-field geometry;
- local Unitree L2 point-cloud health and protected 3D geometry above the STL scan plane;
- HomeMy movement-gate inputs, conservative stop behavior, degraded operation, and test evidence.

Out of scope:

- external AI server, network transport, remote image relay, off-board inference, LLM planning, and semantic object classification;
- source VL53 layers, collision-monitor configuration, calibration and mounting values of the source robot's OAK-D-S2, chassis geometry, or live navigation tuning;
- automatic motion authorization, and automatic resume after switching on or an emergency stop. A healthy sensor or a clear volume only lets an already active mission or operating mode continue.

## Local Protection Model

A HomeMy motion command must pass through the local movement gate. The gate accepts only fresh, commissioned inputs. After boot, restart, or a configuration change it stays closed until a mission or operating mode is active. During an active mission or mode a protection event closes it only for as long as the cause lasts.

**It protects the robot where it steers itself: in missions.** While a person drives by hand, with the controller or later with the app, there is no collision protection (owner decision 2026-12-23, `docs/decisions/2026-12-23-no-collision-protection-by-hand.md`).

The intended local inputs are:

| Input | Intended role | Required condition |
| --- | --- | --- |
| STL-27L scan | Primary 2D floor and near-field obstacle protection | Commissioned frame, masks, direction, timestamp, diagnostics, and known blind zones |
| Unitree L2 point cloud | 3D protection in front of the robot, from the floor to above robot height | Commissioned mount, L2-to-base_link transform, self filter for body and arms, point age and density, and protected volume |
| Independent emergency stop | Independent final hardware boundary | Available without ROS, camera, LiDAR, external AI, or network |

The monitor evaluates local obstacle geometry inside measured HomeMy protection volumes. It must not require a model to identify an object before reacting. Unknown but valid occupied geometry inside an active protection volume is treated conservatively.

**Measured narrow doors are the one place where the sensors share the work** (owner decision 2026-12-23): on the line that the STL-27L has just measured, at up to 0.05 m/s, it guards posts and door leaf through the motion gate (`contracts/ros/motion-gate.md`), and the L2 guards what stands out from them by more than 3 cm. The L2 returns to guarding everything as soon as the permission, the scan, or the odometry is missing.

Protection volumes, response distance, speed limits, and braking allowance must be derived from HomeMy measurements, verified stop behavior, end-to-end input age, and the intended operating environment. No source dimensions, costmaps, or timing values are portable defaults.

## Coverage Boundary

Simulated with the HomeMy STEP, the narrowed bell and both arms for the [mount in the tower front](../../docs/decisions/2026-12-22-l2-in-tower-front.md); D1 confirms it on hardware.

| Region | Covered by | Known limit |
| --- | --- | --- |
| Floor plane at 0.16 m, all around | STL-27L | about 90 % of directions; six blind sectors behind struts and webs, where the filter remembers what it saw last; the slot between base and bell must stay open |
| Front, from 3 cm ahead of the base to above robot height | L2 | full up to ±70° from the driving direction, 91 % at ±75°, almost nothing from ±80° |
| Beside and behind the robot above and below the STL plane | nothing live | only obstacles remembered from earlier views; shoes, bags or animals lower than 0.16 m behind the robot are not seen |
| Flat objects below about 3 cm, cables | nothing | not separable from the floor at 2 cm accuracy |
| Within 3 cm of the body and 5 cm of an arm | nothing | hidden by the self filter |
| Around an object in the gripper, 19 cm wide, 13 cm below to 30 cm above the grasp point | nothing | hidden only while the gripper reports that it holds something |
| Missing floor, stairs going down | nothing | not reported; HomeMy runs on level floors only (owner, 2026-12-22) |
| Glass, mirrors, black surfaces | uncertain | may return no points |

Reverse motion is allowed only back the way the robot came: up to 60 cm while the scan shows it free, else up to 30 cm within 60 s ([decision](../../docs/decisions/2026-12-23-rear-protection.md)); on a way measured in a door or at the edge of a carpet 30 cm always ([decision](../../docs/decisions/2026-12-23-door-handles-and-backing-up.md)). One more way back is allowed: 25 to 35 cm into the charging station, after it has looked at the place from in front ([decision](../../docs/decisions/2027-01-02-into-the-station-backwards.md)). Both that and in-place rotation only at reduced speed. With an arm in front, turning towards it is limited to about 0.55 rad/s, because tower and arm hide the space beside it. The robot turns around its wheel axle, 9 cm ahead of its centre: the rear swings out up to 9 cm beyond the side of the base, where the L2 does not see.

## Required Behavior

- A detected obstacle in an active protected volume requests a zero-motion response and closes the movement gate according to the verified stop path.
- A protection event is a pause, not the end of the mission (`docs/decisions/2026-11-17-self-healing-and-latching.md`).
- After a stop for an obstacle the robot may continue by itself once its inputs are healthy and the way for the present command has been clear for 2.5 s without a break; the same holds after a sensor, monitor or program fault ([decision](../../docs/decisions/2026-12-22-self-healing.md)). After switching on or a configuration change, only a person releases it; after an emergency stop the robot waits for [a new order by a person](../../docs/decisions/2026-12-24-after-an-emergency-stop.md).
- L2 and STL processing runs locally on the on-board Linux computer. Remote AI availability cannot delay, permit, or veto an immediate protection response.
- External AI remains optional under the existing AI-health contract. Its outage is not an obstacle-protection input.
- The STL and L2 roles keep the documented boundary above. A new gap or a changed mount requires a new boundary analysis.

## Data Validity and Fail-Closed Rules

The following conditions keep movement closed in any operating region that depends on the affected sensor:

| Condition | Required response |
| --- | --- |
| STL scan absent, stale, ambiguous, uncommissioned, or diagnostically unhealthy | Fault or closed gate; no assumed floor/near-field coverage |
| L2 point cloud absent, stale, too sparse, uncalibrated, missing L2-to-base_link transform, self filter inactive, or diagnostically unhealthy | Fault or closed gate for any 3D-dependent operating region |
| Protection-volume configuration missing, incompatible with the measured chassis, or changed without review | Closed gate |
| Conflicting or implausible protection input | Conservative stop and fault investigation |
| L2 unavailable after a separately proven STL-only operating envelope is selected | READY_LIMITED only within that documented envelope; no operation requiring L2 3D coverage |

The system may not silently continue using cached scans, cached point clouds, permissive defaults, or source calibration. An STL-only degraded mode is valid only after its geometry, speed, blind zones, obstacle cases, and stop behavior have been separately demonstrated for HomeMy.

## Unitree L2 Commissioning Evidence

1. D0: use synthetic point clouds and a closed movement gate to test volume occupancy, the self filter with moving arms, stop requests, point-age bounds, and fault reporting.
2. D1: measure the L2 mount, L2-to-base_link transform, self-occlusion by tower and arms, and the boundary with the STL-proven envelope.
3. D2: validate point density and noise over range, glass, mirror and black-surface limits, dust, the rotating head's health signals, Ethernet behavior, and end-to-end latency without motion.
4. D3: inject stale clouds, device disconnects, invalid transforms, dropped packets, self-filter loss, and restart sequences while movement remains disabled.
5. D4: after explicit human approval, test bounded low-speed physical stops against overhangs at several heights and distances (table top, shelf board, open drawer, chair seat) under supervision.
6. D5: record the accepted operating envelope, remaining blind zones, maximum permitted speed, recovery behavior, and rollback path before enabling customer navigation.

## Navigation Integration

Nav2 and robot_navigation may consume validated obstacle geometry only after this contract and the navigation commissioning contract have passed their applicable evidence. Planning success, a valid point cloud, or a valid LiDAR scan never grants motion by itself.

Navigation is hybrid: L2 points in a height band from 0.03 m to robot height enter the local obstacle layers and the collision monitor, while maps and localization stay 2D. The immediate protection behavior must remain local, bounded, and independently testable from remote AI services.

## Rollback

Remove the L2 input from customer service composition and keep the movement gate closed unless a documented STL-only operating envelope has already been validated. Returning the 3D role to an OAK camera needs a new decision. Do not restore VL53 layers, source collision settings, source camera calibration, or source navigation parameters as a shortcut.
