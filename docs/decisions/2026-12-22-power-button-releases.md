# Switching on with the Power button releases the robot

Status: the owner decided on 2026-12-22 that switching on is enough as the release. The exceptions and the changes to the power-on, lifecycle and PMU rules below are proposed and not made; nothing is implemented.

## Context

The robot shall drive as autonomously as possible ([self-healing](2026-12-22-self-healing.md)). Until now a person had to release it separately after every start. Whoever presses the Power button stands beside the robot anyway.

By the PMU design the robot is only ever powered by a deliberate button press: no automatic restart after a fault, a brownout or a returning battery (`CTRL-003`, `SW-003`).

## Decision

- **Pressing the Power button is the person's release.** After SELF_TEST has ended in READY or READY_LIMITED, the robot may drive without another action.
- It counts once, for this start only.
- After an empty battery or a power failure nothing extra is needed: the robot only starts by the button again.
- **It does not count** (proposed) when Linux or the HomeMy services restart while the main power stays on, after a latched PMU fault, or in developer mode. Then a person releases the robot. A crash of a single program is healed as decided before. After an emergency stop it counts: the robot [waits for a new order](2026-12-24-after-an-emergency-stop.md) anyway.
- Not selected: a second release after every start (safest, but not autonomous), and driving after any start of the computer.

## How it works together

1. The ESP32 reports why the robot started: `button`, or `linux_restart` if the main power was on all the time.
2. The lifecycle manager waits for SELF_TEST to pass, moves nothing, and checks the reason.
3. Only for `button` it calls the service `stop_latch/release` of `src/homemy_l2`, again every second until it succeeds. The latch refuses while clouds are missing, something is right in front, or a command to move is already active.
4. The independent motion gate follows the same reason through its own contract. The arms do not: only a person releases them (arm repository, `contracts/zustaende.md`).

## Changes this needs elsewhere

| Where | Today | Proposed |
| --- | --- | --- |
| `contracts/hardware/customer-power-on.md`, startup path 7 | Power-on and ready state do not grant motion authority | A start by the button grants it once after SELF_TEST; every other start does not |
| the same, validation | no startup path enables motion automatically | only the start by the button does |
| `contracts/ros/system-lifecycle.md`, states | READY and READY_LIMITED never imply automatic actuator activation | except once after a start by the button |
| `hardware/power-management-unit/requirements.yaml`, `SW-003` (LOCKED) | `automatic_motion_after_restart: false` | stays; a start by the button is no automatic restart. New: the ESP32 reports the reason of the start |
| `docs/decisions/2026-08-28-appliance-startup.md` | ready state alone never authorizes motion | reference to this decision |
| `CURRENT_STATE.md` | Power-on never authorizes motion | after the changes above |

## Risks and Rollback

- The button can be pressed by accident or by a child. The robot must show or sound that it is about to drive; how and how long is open.
- The robot can stand anywhere when it is switched on, such as right at a table or with somebody close behind it. The L2 does not see the rear.
- The arms fall under their own release rules in `chris01-byte/roboterarm-robstride`: there only a person enables them. This decision does not change that.
- Rollback: the lifecycle manager does not call the release; a person does.
