# After an Emergency Stop the Robot Waits for a New Order

Status: accepted, owner decision of 2026-12-24. **Not built yet:** today the robot drives on by itself, see Evidence.

## Context

Two owner decisions did not fit together:

- 2026-11-17: an emergency stop [latches](2026-11-17-self-healing-and-latching.md) until a person resets it deliberately.
- 2026-12-19, confirmed on 2026-12-23 for the power board (`2026-12-19-pmu-linux-integration.md` on its branch): the software may enable the drives itself at any time, also after an emergency stop.

Whoever presses the button stands beside the robot, perhaps with their hands on it.

## Decision

**After an emergency stop the robot stands until a person gives it a new order.**

- The stop ends the running order, with all its attempts. Releasing the button brings nothing back.
- The new order is the reset. Nothing has to be confirmed before it.
- An order that the software gives itself, such as a schedule or later a plan of the AI, does not count.
- The software may still enable the drives itself, but after an emergency stop only for such a new order. So both earlier decisions hold.
- It applies to everything that moves: drive, lift, arms, and grippers.
- Every other stop remains a pause that heals by itself.

Not selected: driving on by itself after the release, and an extra confirmation before the new order.

## How It Works Together

Proposed; the sessions that own these parts decide the details.

1. **Mission manager:** an emergency stop ends the running mission with a reason of its own and a text for the app. While the button is pressed it refuses new orders.
2. **Motion gate:** it remembers the emergency stop and stays closed until the order that was running has ended once. By hand this means: until the direction pad has been let go. So it also holds if the mission manager misses the stop.
3. **Power board:** it reports the open emergency-stop loop as `/homemy/safety/estop`. The software asks it to enable the drives only when an order begins, never in the middle of one that an emergency stop has interrupted.
4. **Prototype without the power board:** its switch cuts the motor power, and no program is told. The drive program can notice it: motor controllers that had no power have forgotten the ramps that it wrote into them. If that happens during an order, it counts as an emergency stop. A pulled USB cable does not: the controllers keep their values, and the drive heals as before.
5. **L2 stop latch:** unchanged. Without an order there is no command that it could let through.

## Evidence

Simulation, 2026-12-24, joined state b62437d and, for the first of the two runs, 2289442. The real software drives to the kitchen and is stopped on the way for 8 s:

| Emergency stop | What happens after the release |
| --- | --- |
| The software is told, as it will be with the power board | drives on by itself at once, 0.2 s after the release, and ends its order. Stopped in a door, it also went back 24 and 28 cm by itself in the two runs, because it took the stop for being stuck |
| The switch only cuts the motor power, as on the prototype | drives on by itself after 4.4 s and ends its order |
| Driven by hand, motor power cut, the direction pad still held | the wheels turn again after 0.7 s |

Without motor power for 40 s the three attempts of the order are used up after 11 s, and it has failed; without an order nothing drives on. So today the length of the stop decides.

ISO 13850 seems to demand the same: the reset must not start the machine, it only prepares for a new start. Source: the summary, in a web search, of [a page by Pilz](https://www.pilz.com/en-INT/support/faq/standards/articles/180045), a maker of safety devices. Neither that page nor the standard could be opened here.

## Impact

| Where | Change | Area |
| --- | --- | --- |
| `src/homemy_mission`, `src/homemy_motion_gate`, `src/homemy_drivebase`, `contracts/ros/motion-gate.md`, `contracts/ros/system-lifecycle.md` | points 1, 2, and 4 | `claude/fahrsimulation` |
| `src/homemy_pmu_bridge`, `contracts/ros/pmu-linux.md` | point 3 | power board |
| `docs/runbooks/first-bring-up.md` | until all this is built: let go or cancel first, then release the switch | done with this decision |
| Arms, lift, grippers | the same rule in their own contracts | open |

## Validation

None yet. Needed: the three rows of the table as tests in which the robot stays where it is until a new order comes and then drives; a pulled USB cable still heals by itself.

## Risks and Rollback

- That the ESS23-RS controllers lose their ramps without power is an assumption. It is checked in the first bring-up, before the wheels touch the floor.
- A loose plug in the motor supply ends the order as well. That is a hardware fault, and those latch too.
- Somebody can push the robot while its motors have no power. Its wheels then report nothing: it must find itself on the map again before the next order.
- Rollback: revert this decision. The robot then drives on by itself after the release, as measured above.
