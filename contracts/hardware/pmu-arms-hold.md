# Arms Hold While the Base Is Locked

Status: built on both sides, in the PMU (firmware, service, bridge, lifecycle manager) and as a lock in the drive driver, and tested with the simulated PMU and simulated motors, 2026-12-27. **Off as delivered, nothing has run on hardware.** Owner of the robot: yes on 2026-12-27 to keep the power on when the computer fails while the wheels are locked; in motion nothing changes ([decision](../../docs/decisions/2026-12-25-arms-go-down-first.md), step 2). Agreed with the driving session; the arm session has answered what its arms do ("What the Arms Do"). If the owner agrees to an own switch for base and lift on board A5 ([draft](../../hardware/power-management-unit/reviews/2026-12-27-eigener-schalter-raeder-lift/README.md)), the lock with its flag, number and release goes away, and HOLDING stays.

## What It Is For

Today the PMU cuts the power of all drives 0.5 s after the last sign of life of the computer. Wheels keep their last speed without a signal, so that is right in motion. But raised arms drop, also when the robot only stands at a table.

A wheel motor that has carried out its stop does not start again by itself. So while the base is locked, and the PMU knows it, the power may stay on: the joints keep their last set point, and the arms stay up until the computer is back and lays them down.

## Words

| Word | Meaning |
|---|---|
| base | both wheels and the lift |
| locked | every wheel motor has confirmed its stop, the encoders have shown standstill since, no command can start one any more, and nobody can command the lift. As long as no program can move the lift, it counts as locked |
| covered | the PMU knows that the base is locked. If the computer fails now, the power stays on |
| HOLDING | the computer has failed while covered: power on, base locked, arms hold |
| ready | Linux state READY, READY_LIMITED, OPERATING or SHUTTING_DOWN |

**The promise of the computer:** after it has reported "locked", nothing moves the base until the PMU has confirmed the release. Everything else follows from this. Missing or unclear information always means "may move", and then the power goes at once, as today.

## Messages on the CAN Bus

**LINUX_HEARTBEAT (0x301), byte 2, bit 4: BASE_LOCKED; bytes 4–5: number, u16.** It begins at random with every start of the PMU service and grows by 1 per heartbeat. On a change of the flag the heartbeat goes out at once, not with the next 100 ms.

**PMU_STATUS (0x302), byte 2, motion state 5: HOLDING.** Whoever waits for ENABLED finds the drives not enabled, whoever waits for LOCKED finds them with power. Both are right.

**HOLD_STATUS (0x305), PMU → Linux, every 100 ms and on change:**

| Byte | Field |
|---|---|
| 0 | 0 FREE, 1 COVERED, 2 HOLDING |
| 1 | flags of the last valid heartbeat that the PMU has worked through |
| 2–3 | its number |
| 4–5 | HOLDING: seconds until the power goes, u16; otherwise 0xFFFF |
| 6–7 | 0 |

The number is what makes the release safe. "FREE" alone could be an old frame that was still on its way. The counter in byte 0 of the heartbeat is too small for that: after some crashes of the service in a row an old frame could carry a number that is valid again (found by a random test on 2026-12-27).

## PMU

**FREE → COVERED:** motion is ENABLED or STOPPING_PLANNED, `arms_hold_max_min` is above 0, and three heartbeats in a row, valid and in a ready state, carried BASE_LOCKED.

**COVERED → FREE:** at once with the first valid heartbeat in a ready state without BASE_LOCKED, and whenever motion is LOCKED. A heartbeat in another state (BOOTING, SELF_TEST, FAULT, UNKNOWN) neither covers nor frees: a program that has just started again knows nothing about the base.

**ENABLED and COVERED → HOLDING:** no valid heartbeat for `heartbeat_stale_ms` (0.5 s), or one that is not in a ready state. Exception: the last heartbeat in a ready state reported ARMS_PARKED and MOTION_IDLE. Then there is nothing to hold, and motion locks at once as today.

So a part of the software that fails is treated like the whole computer. Otherwise the arms would drop 4 s after a crash of `pmu_bridge` alone (`../ros/pmu-linux.md`, "Arms first"), but stay up when the whole computer dies.

**While HOLDING:**

- The drives keep their power, and `ESP_WDI` is served. It still proves that the control loop runs: if the firmware hangs, the hardware cuts the power after 1.36 to 1.84 s.
- PARK_ARMS is requested. Whoever can lay down the arms does it.
- Event ARMS_HELD (0x050C, severity warnung) instead of HEARTBEAT_LOST. The LED strip shows FAULT while the computer is silent, then what the computer reports; its ends blink because the drives have power.
- **A heartbeat that comes back ends nothing,** whatever its state and flags are. After HOLDING the arms always go down first, then a person or an order enables motion again.
- MOTION_ENABLE is refused.
- The idle current check (FW-52) goes on; from 3 s after the beginning the drives count as standing. The lock after standstill (FW-69) and `linux_lost_poweroff_min` do not count.

**HOLDING ends:**

| Cause | What happens |
|---|---|
| ARMS_PARKED newly reported, with MOTION_IDLE | LOCKED |
| emergency stop, MOTION_STOP_NOW, short circuit, every other event with `stopp: sofort` | LOCKED at once, raised arms drop, as today |
| button, MOTION_STOP_PLANNED, SHUTDOWN_REQUEST (also from the last step of a Linux poweroff by hand), empty battery, heat, every other event with `stopp: geplant` | STOPPING_PLANNED: LOCKED once the arms are parked, after 20 s at the latest. Without a computer raised arms drop then |
| `arms_hold_max_min` is over | the same, the strip shows MOTION_WARNING during the 20 s |

**STOPPING_PLANNED while COVERED, or begun in HOLDING:** a missing heartbeat or a state that is not ready does not lock at once. The 20 s of the planned stop go on. After POWEROFF_READY the main switch opens after `poweroff_after_ready_ms` as today, but not before motion is LOCKED.

**Parameter `arms_hold_max_min` (0x0413):** 0 to 60 min, class schutz. **Start value 0: the function is off, everything is as today,** until the bench test of the joints has passed (guide part 2, 17.1). Then 10 min; a restart of the computer takes one to two.

Later, with its own review: the PMU lowers the arms itself over the CAN bus after a waiting time (step 2 of the decision). Then they do not drop at the end of the 10 min either.

## PMU Service, Bridge and the Lock

The PMU service speaks with the PMU, because it sends the heartbeat. **The lock is the drive driver** (`homemy_drivebase`; decided by the driving session on 2026-12-27). Only it starts a wheel motor, so no command can overtake its lock, and it knows itself whether both motors have confirmed their stop and stand. Commands wait in it until the release. The motion gate would sit too far in front: a command that has left it may still be on its way when it locks, and then a wheel turns on with power if the computer dies (found by the search below).

| Name | Type | Direction |
|---|---|---|
| `/homemy/base_lock` | `std_msgs/String`, JSON `{"locked": true, "seq": 17}`, 10 Hz and on change | lock → `pmu_bridge` → service |
| `/pmu/status`, values `base_lock` and `base_lock_seq` | as today, additionally on change | service → `pmu_bridge` → lock |

`seq` is a new number after every change of `locked` and after every start of the lock: a whole number that begins at random and grows by 1 with every change, below 2^53. `base_lock` is one of:

| Value | Meaning |
|---|---|
| `free` | the PMU has confirmed the release of request `base_lock_seq`: the base may move |
| `locked` | requested, not yet covered |
| `covered`, `holding` | as above |
| empty | not known: the release is not confirmed yet, the PMU is silent, the service has just started, or the PMU does not know HOLD_STATUS |

**The lock:**

1. It reports `locked: true` only when all of "locked" above holds, and starts no motor from then on. It does so after 3 s without a command, everywhere, and knows nothing about tables. With lowered arms the exception above applies.
2. Before the next motion it reports `locked: false` with a new `seq`, and starts nothing until `/pmu/status` says `base_lock` = `free` with this `seq`, `motion_state` = ENABLED, and is not older than 1 s.
3. Not after 1 s: it goes on waiting and says so (`base_lock_not_released`).
4. **After its start it stops both motors and reports nothing** until both have confirmed the stop and stand. Then it reports `locked: true` with a new `seq`. Until then the flag stays as it was, so a crash of the driver alone does not end the protection at the table.
5. Its state stays `ready` while it is locked. Otherwise the motion gate would close, and no command would ever ask for the release.
6. **Switched off** (as delivered), or without a PMU that knows HOLD_STATUS: it reports `locked: false` from its start on and starts no motor during the first second. Otherwise the flag of an earlier run could still stand while it already drives.

**Motion gate:** HOLDING counts as a state in which the motors have power (rule 8 of `../ros/motion-gate.md`). It opens only while ENABLED, as today.

**PMU service:**

1. It sends BASE_LOCKED from the request on until a request withdraws it. If the lock or `pmu_bridge` falls silent meanwhile, the flag stays: without a confirmed release nothing can move.
2. `free` for a request needs a HOLD_STATUS that says FREE and echoes the number of a heartbeat that the service has sent without the flag since that request.
3. After its own start it reports what HOLD_STATUS says, and sends SELF_TEST as today. That frees nothing.
4. While COVERED it reports a silent or restarted robot software at once as what it is. The PMU then holds the arms, and the time limits of "Arms first" (4 s and 20 s) are not needed.

**Lifecycle manager:** after a start it does not become READY while the PMU is HOLDING; the reason says that the arms have to go down first, and the time limit of the self-test does not count meanwhile. One that has kept running keeps its state, as during a planned stop. It asks for no planned stop in HOLDING: PARK_ARMS is requested already, and a planned stop would give the arms only 20 s instead of 10 min.

**Times:** covered at most 0.5 s after the request; `free` normally within 0.1 s, at most 0.3 s after it is withdrawn.

## If Something Goes Wrong

| What | Result |
|---|---|
| The computer dies while the base moves, or after the release and before the first turn of a wheel | FREE: locked after 0.5 s as today, arms drop |
| It dies right after the lock has reported "locked", before COVERED | the same |
| The CAN cable breaks while covered, the computer lives | HOLDING. The lock hears no fresh status and releases nothing, the gate closes. The joints hear nobody on this bus and hold |
| The lock or `pmu_bridge` crashes while covered | the flag stays, the base stands. The new lock stops both motors and locks again |
| The USB plug of the wheel motors comes off while locked | the flag stays: nobody can start a motor. When it is back, the lock stops both first |
| The computer stands still for more than 0.5 s and goes on, more frequent than a dead one | HOLDING, the arms go down, then a new enable. Today the arms would drop |
| Somebody restarts Linux by hand with raised arms | HOLDING during the restart, then the arms go down |
| Somebody switches Linux off by hand with raised arms | HOLDING, then SHUTDOWN_REQUEST: warning on the strip, after 20 s the power goes and the arms drop. Lay them down first |
| A program that speaks with the wheel motors itself (`tools/radmotortest`) runs on the robot | it knows nothing of the lock, and in HOLDING the wheels have power. **Only with lowered arms and raised wheels** |
| The PMU service crashes while covered | HOLDING after 0.5 s; back after about 1 s, then the arms go down |
| The ESP32 restarts | its hardware takes the enable away, raised arms drop, as today |
| An arm presses against something when the computer dies | it goes on pressing, with about 20 to 30 N at the gripper and more near the shoulder, until somebody pushes the emergency stop. Today this ends after 0.5 s. **So the power is to stay on only while the arms are free** ("What the Arms Do"); that flag is not built yet |

## What the Arms Do

Answers of the arm session on 2026-12-27, from simulation unless it says otherwise:

- **The computer falls silent in the middle of a motion:** the joint stops at its last set point. The driver sends a new one every 10 ms, at most 0.3° further and never more than 7° away from the measured angle; no mode with a distant target or a speed is used. Only while the guard is lowering an arm do the motors just brake: then it sinks on slowly. On a real RS02 tested at rest only, with 1 Nm for 70 s; RS00 open.
- **Force:** the motors limit it themselves (`limit_torque`: J1 3, J2 20, J3 6, J4 6, J5 3, J6 3 Nm). That is about 20 to 30 N at the gripper, 67 N at 0.3 m from J2, more between two links. That a real motor keeps to it is not measured. Much lower does not work: holding 0.85 kg takes up to 13 Nm at J2.
- **After a restart:** the guard finds motors that still hold and goes on holding without a jump; not tested for a restart of the whole computer. `arm/freigeben` with false lowers the arm in 10 s, at most 40 s. No program connects PARK_ARMS with it yet.
- **Over a table or in a shelf** the arm comes to rest there (`liegt_auf`), almost without force on the surface, and ARMS_PARKED does not come. HOLDING then lasts until somebody helps or the time is over.
- **Whether it presses, an arm cannot tell yet:** masses are estimated, friction is not measured.

Therefore, not built yet:

1. **The arms report "free"**, continuously: every arm stands in a planned pose with at least 1 cm of clearance or is on its way there, also while HomeMY drives. During approach, grasp, lift and setting down they are not free. No report or one older than 0.5 s means not free.
2. Without "free" the PMU does not get to COVERED: the power goes after 0.5 s, as today. This only narrows what the owner has allowed. It leaves the case that somebody pushes against an arm from outside at that very moment.
3. On board A5 this flag takes the place of BASE_LOCKED. It needs no release and no number: the clearance covers the time until the PMU knows.
4. In HOLDING an arm that rests on a surface counts as parked, once a test on the real arm has shown that it stays there without power.

## Before It Is Switched On at the Robot

1. RS00 and RS02 hold their load without bus and computer for 10 min, warm motors included (guide part 2, 17.1).
2. A real joint whose bus falls silent in the middle of a motion stops, as in simulation.
3. After a restart of the whole computer the arms are taken over without a jump and laid down. The program that connects PARK_ARMS with `arm/freigeben` does not exist yet (`../ros/motion-control.md`).
4. The flag "free" is built and tested on both sides. Without it the owner would have to accept the forces above.
5. Whoever writes the lift program takes part in the lock before the lift moves for the first time.
6. Then a supervised trial: robot on blocks, arms supported, computer switched off hard ten times.

## Evidence

`python3 tools/contracts/check_arms_hold.py` plays through every order of messages, losses, delays, crashes and restarts of the lock, the PMU service, the computer and the PMU: 306,265 states, and in none a wheel turns while the PMU says COVERED or HOLDING. From each state with a living computer the robot can drive again. It finds seven planted faults: a release without the echoed number, without `seq`, a lock while a wheel still turns, one that may move right after its start, one that reports "locked" too early after its start, one that is switched off and does not wait, and the motion gate as the lock. The driving session has repeated it with a model of its own. It checks the rules, not a program. The programs:

- **Firmware core** (`test_app.c`, four scenarios): every row of the tables above, parameter 0 as before. 22 planted faults, all noticed.
- **Service** (`test_base_lock.py`): the real service with its real numbers against lost frames, frames up to 2 s late and frequent crashes; 360 random runs without a violation. With the counter of byte 0 alone 45 of them failed. `test_local_api.py` with the simulated PMU: covered, released, held, back, and a crash of `pmu_bridge` that lasts longer than 4 s.
- **Whole chain with ROS** (`test_chain.py`, `test_the_whole_computer_dies`): service, bridge and manager are killed at once, and the test listens on the bus in their place. Locked: HOLDING for as long as nobody comes back, then the arms go down, then LOCKED. Released: the power goes at once. A stand-in plays the lock; it waited less than 0.6 s for each release on a busy computer.
- **Lock** (`src/homemy_drivebase/test/test_base_lock.py`): each rule on its own, then the real lock in a made-up world with lost and late messages, stops that do not get through, and crashes. In 20 times 200 s no wheel turns while covered or held, and three wrong locks are found. The PMU session read it against the rules 1 to 6 above on 2026-12-27: no deviation. The real driver with simulated motors (`test_drivebase_sim.py`): no wheel turns without the answer of the PMU, and it stays locked through a crash and a pulled USB plug.
- **The whole computer dies** (`src/homemy_bringup/test/test_arms_hold_chain.py`): driver, guard of the motors, motion gate, manager, bridge and service end at once, and the simulated motors live on the bus of the simulated PMU. Locked: the power stays on, no wheel moves. On the way at 0.1 m/s: cut after 0.50 s. At 18 moments between 0.02 and 0.3 s after the first command: either the power stays on and no wheel has moved, or it is cut after 0.48 to 0.56 s, also when only one of the two motors had started.
- **A drive to the table and back** with the whole software and answers after 0.1 s: 248 s as without the lock, the same distance to the edge, three releases.

## Still to Be Tested

- Everything on hardware: "Before It Is Switched On at the Robot", guide part 2, section 17.
- How far the robot rolls once the power is cut, as today (guide part 2, 17.4): 17 to 18 cm at 0.1 m/s in simulation. There the bus falls by only 20 V per second, and the motors run until it is down to 12 V. Motors at work empty its capacitors faster.

## Way Back

`arms_hold_max_min` = 0, or the switch of the lock off: then no heartbeat carries the flag, and everything is as before.
