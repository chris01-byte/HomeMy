# After an Emergency Stop the Robot Waits for a New Order

Status: accepted, owner decision of 2026-12-24. Built for driving on the same day (points 1, 2, and 4 below, and the signal of the power board in point 3), tested in simulation only. Open: enabling the drives through the power board for an order, arms, lift, grippers.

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

1. **Mission manager:** an emergency stop ends the running mission with a reason of its own and a text for the app. While the button is pressed it refuses new orders. It hears of the stop from the motion gate, so there is one place that decides.
2. **Motion gate:** it remembers the emergency stop and stays closed until the order that was running has ended once. By hand this means: until the direction pad has been let go. So it also holds if the mission manager misses the stop.
3. **Power board:** it reports the open emergency-stop loop as `/homemy/safety/estop`, and the number of the last stop in its log as `estop_seq`, for a program that missed the signal. Open: the software asks it to enable the drives only when an order begins, never in the middle of one that an emergency stop has interrupted. That gives the motors power; it must not count as an emergency stop then (point 4).
4. **Prototype without the power board:** its switch cuts the motor power, and no program is told. The drive program can notice it: motor controllers that had no power have forgotten the ramps that it wrote into them. If that happens during an order, it counts as an emergency stop. A pulled USB cable does not: the controllers keep their values, and the drive heals as before. The ramps are 99 ms instead of 100 ms, a mark that no motor has from the factory. The drive itself also waits for a zero command, so the wheels do not twitch before the gate has heard of it.
5. **L2 stop latch:** unchanged. Without an order there is no command that it could let through.

## Evidence

Before it was built. Simulation, 2026-12-24, joined state b62437d and, for the first of the two runs, 2289442. The real software drives to the kitchen and is stopped on the way for 8 s:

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
| `docs/runbooks/first-bring-up.md` | the check of the switch with the wheels off the floor | done |
| Arms, lift, grippers | the same rule in their own contracts | open |

## Validation

Simulation, 2026-12-24. The three rows of the table above are tests now:

| Emergency stop | What happens now | Test |
| --- | --- | --- |
| The software is told, order running | the order ends as `emergency_stop`; 8 s after the release the robot has moved less than 5 mm; a new order drives | `src/homemy_bringup/test/test_drive_sim_e2e.py` |
| The switch cuts the motor power for 17 s, order running | the order waits, and ends as `motor_power_lost` when the power is back; the same standstill; a new order drives | the same |
| Driven by hand, the direction pad still held | the robot stays until the pad has been let go once, with the button (whole software) and with the switch (drive program: less than 2 mm in 2 s) | the same and `test_drivebase_sim.py` |
| No stop: the USB cable of the drive is pulled | drives on by itself, as before | `test_drivebase_sim.py` |
| Button, and on the next order the switch, in the middle of a door of 68 cm | 0.0 cm and 0.0 degrees in the 12 s after the release; the new order drives on out of the door | drive `nothalt` of `tools/fahrsimulation` |
| The switch in the middle of such a door, and somebody rolls the robot 40 cm back and turns it by 12 degrees | it finds itself again within 12 s, 3 cm beside the truth; the new order arrives | the same |
| The button at the simulated power board, the direction pad still held | after the release the motion gate stays shut until the pad has been let go once | `src/homemy_boot_manager/test/test_chain.py` |

Also new: while the drive does not answer, an order waits for up to 180 s instead of failing after 11 s, and the app says why. After every emergency stop the robot looks where it stands, because it may have been pushed.

**However long it lasts (2026-12-31).** The drive `nothalt` failed once on `main`: after the switch, in the middle of the kitchen door, the robot said that nobody knows whether it was moved, forgot the way it had come, and its stop latch asked for a person. In an earlier run of the same files it had driven on. The cause is the length of the stop. tf2 remembers 10 s, and the wheels report again a moment before the localization does. After a longer stop no time has both, the position was missing for that moment, and the robot gave up instead of looking. These stops had lasted 10.0 and 10.2 s until the wheels reported again; whoever releases a real switch later than that would have met it nearly every time. Now it takes its last known position and compares the scans as before. The switch stays pressed for 20 s in that drive since then.

In the whole software the robot was also pushed 25 cm back and turned by 25 degrees while its motors had no power: it found itself again and drove the new order.

Not tested: anything on the robot.

## Risks and Rollback

- That the ESS23-RS controllers lose their ramps without power is an assumption, supported by two readings from the source robot (`contracts/hardware/drivebase-commissioning.md`). It is checked in the first bring-up, before the wheels touch the floor. If it is wrong, the switch of the prototype goes unnoticed, and the robot drives on by itself as before.
- A loose plug in the motor supply ends the order as well. That is a hardware fault, and those latch too.
- Somebody can push the robot while its motors have no power. Its wheels then report nothing: it must find itself on the map again before the next order. So as soon as the motors have their power back the robot compares its laser scan with the last one from before, and works out how far it was moved, up to 60 cm and 60 degrees, even in a room that the map hardly knows. Beyond that its position counts as not trusted, and the whole map is searched. Calculated for 1916 pushes at 180 places in three homes, up to 1.6 m: it never set a wrong position (2026-12-25, `src/homemy_navigation/README.md`).
- Rollback: revert this decision. The robot then drives on by itself after the release, as measured above.
