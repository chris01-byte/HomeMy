# Arms Hold While the Base Is Locked

Status: proposed (2026-12-27), **not built**. Owner of the robot: yes on 2026-12-27 to keep the power on when the computer fails while the wheels are locked; in motion nothing changes ([decision](../../docs/decisions/2026-12-25-arms-go-down-first.md), step 2). Waits for the review by the driving session and the arm session. Once built, its parts move into `pmu-can-interface.md`, `pmu-behavior.md` and `../ros/pmu-linux.md`.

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

**LINUX_HEARTBEAT (0x301), byte 2, bit 4: BASE_LOCKED.** On a change the heartbeat goes out at once, not with the next 100 ms.

**PMU_STATUS (0x302), byte 2, motion state 5: HOLDING.** Whoever waits for ENABLED finds the drives not enabled, whoever waits for LOCKED finds them with power. Both are right.

**HOLD_STATUS (0x305), new, PMU → Linux, every 100 ms and on change:**

| Byte | Field |
|---|---|
| 0 | 0 FREE, 1 COVERED, 2 HOLDING |
| 1 | counter of the last valid heartbeat that the PMU has worked through |
| 2 | flags of that heartbeat |
| 3 | its Linux state |
| 4–5 | HOLDING: seconds until the power goes, u16; otherwise 0xFFFF |
| 6–7 | 0 |

Byte 1 is what makes the release safe. "FREE" alone could be an old frame that was still on its way.

## PMU

**FREE → COVERED:** motion is ENABLED or STOPPING_PLANNED, `arms_hold_max_min` is above 0, and three heartbeats in a row, valid and in a ready state, carried BASE_LOCKED.

**COVERED → FREE:** at once with the first valid heartbeat in a ready state without BASE_LOCKED, and whenever motion is LOCKED. A heartbeat in another state (BOOTING, SELF_TEST, FAULT, UNKNOWN) neither covers nor frees: a program that has just started again knows nothing about the base.

**ENABLED and COVERED → HOLDING:** no valid heartbeat for `heartbeat_stale_ms` (0.5 s), or one that is not in a ready state. Exception: the last heartbeat in a ready state reported ARMS_PARKED and MOTION_IDLE. Then there is nothing to hold, and motion locks at once as today.

So a part of the software that fails is treated like the whole computer. Otherwise the arms would drop 4 s after a crash of `pmu_bridge` alone (`../ros/pmu-linux.md`, "Arms first"), but stay up when the whole computer dies.

**While HOLDING:**

- The drives keep their power, and `ESP_WDI` is served. It still proves that the control loop runs: if the firmware hangs, the hardware cuts the power after 1.36 to 1.84 s.
- PARK_ARMS is requested. Whoever can lay down the arms does it.
- Event ARMS_HELD (new, severity fehler, no stop) instead of HEARTBEAT_LOST. The LED strip shows FAULT, and its ends blink because the drives have power.
- **A heartbeat that comes back ends nothing,** whatever its state and flags are. After HOLDING the arms always go down first, then a person or an order enables motion again.
- MOTION_ENABLE is refused.
- The idle current check (FW-52) goes on; from 3 s after the beginning the drives count as standing. The lock after standstill (FW-69) and `linux_lost_poweroff_min` do not count.

**HOLDING ends:**

| Cause | What happens |
|---|---|
| ARMS_PARKED newly reported, with MOTION_IDLE | LOCKED |
| emergency stop, MOTION_STOP_NOW, short circuit, every other event with `stopp: sofort` | LOCKED at once, raised arms drop, as today |
| button, MOTION_STOP_PLANNED, empty battery, heat, every other event with `stopp: geplant` | STOPPING_PLANNED: LOCKED once the arms are parked, after 20 s at the latest. Without a computer raised arms drop then |
| `arms_hold_max_min` is over | the same, the strip shows MOTION_WARNING during the 20 s |

**STOPPING_PLANNED while COVERED, or begun in HOLDING:** a missing heartbeat or a state that is not ready does not lock at once. The 20 s of the planned stop go on.

**New parameter `arms_hold_max_min`:** 0 to 60 min, class schutz. **Start value 0: the function is off, everything is as today,** until the bench test of the joints has passed (guide part 2, 17.1). Then 10 min; a restart of the computer takes one to two.

Later, with its own review: the PMU lowers the arms itself over the CAN bus after a waiting time (step 2 of the decision). Then they do not drop at the end of the 10 min either.

## PMU Service, Bridge and the Lock

The PMU service speaks with the PMU, because it sends the heartbeat. **The lock** is the program that reports "locked", lets nothing move the base from then on, and asks for the release. Which one it is, the driving session decides:

- **The drive driver (recommended).** Only it starts a wheel motor, so no command can overtake its lock, and it knows itself whether both motors have confirmed their stop. Commands wait in it until the release.
- *The motion gate.* Every command passes it as well. But a command that has left it may still be on its way to the driver when it locks. It would have to wait for a drive state that proves that its last command other than zero is over; "the wheels stand" alone is not enough. Otherwise a wheel can start after the lock, and turns on with power if the computer dies then (found by the search below).

| Name | Type | Direction |
|---|---|---|
| `/homemy/base_lock` | `std_msgs/String`, JSON `{"locked": true, "seq": 17}`, 10 Hz and on change | lock → `pmu_bridge` → service |
| `/pmu/status`, values `base_lock` and `base_lock_seq` | as today, additionally on change | service → `pmu_bridge` → lock |

`seq` is a new number after every change of `locked` and after every start of the lock, never one that was used before. `base_lock` is one of:

| Value | Meaning |
|---|---|
| `free` | the PMU has confirmed the release of request `base_lock_seq`: the base may move |
| `locked` | requested, not yet covered |
| `covered`, `holding` | as above |
| empty | unknown: PMU silent, service just started, or a PMU without HOLD_STATUS |

**The lock:**

1. It reports `locked: true` only when all of "locked" above holds, and starts no motor from then on. When it locks is up to it, for example always after some seconds without a command; it need not know about a table.
2. Before the next motion it reports `locked: false` with a new `seq`, and starts nothing until `/pmu/status` says `base_lock` = `free` with this `seq`, `motion_state` = ENABLED, and is not older than 1 s.
3. Not after 1 s: it goes on waiting and says so (`base_lock_not_released`).
4. After its start the base counts as locked for it: it stops both motors as today and asks for the release like in 2.

With a PMU that does not know HOLD_STATUS, or without a PMU, none of this applies. The lock has a switch for it, off by default.

**Motion gate:** HOLDING counts as a state in which the motors have power (rule 8 of `../ros/motion-gate.md`). It opens only while ENABLED, as today.

**PMU service:**

1. It sends BASE_LOCKED from the request on until a request withdraws it. If the lock or `pmu_bridge` falls silent meanwhile, the flag stays: without a confirmed release nothing can move.
2. `free` for a request needs a HOLD_STATUS that says FREE and echoes the counter of a heartbeat that was sent without the flag after that request, or of a later one that it has sent itself. After its own start it counts on from 100 above the last echo, so that no number means two things.
3. After its own start it reports what HOLD_STATUS says, and sends SELF_TEST as today. That frees nothing.
4. While COVERED it reports a silent or restarted robot software at once as what it is. The PMU then holds the arms, and the time limits of "Arms first" (4 s and 20 s) are not needed.

**Lifecycle manager:** not READY while the PMU is HOLDING; the reason says that the arms have to go down first. The time limit of the self-test does not count meanwhile.

**Times:** covered at most 0.5 s after the request; `free` normally within 0.1 s, at most 0.3 s after it is withdrawn.

## If Something Goes Wrong

| What | Result |
|---|---|
| The computer dies while the base moves, or after the release and before the first turn of a wheel | FREE: locked after 0.5 s as today, arms drop |
| It dies right after the lock has reported "locked", before COVERED | the same |
| The CAN cable breaks while covered, the computer lives | HOLDING. The lock hears no fresh status and releases nothing, the gate closes. The joints hear nobody on this bus and hold |
| The lock or `pmu_bridge` crashes while covered | the flag stays, the base stands. The new lock asks for the release |
| The PMU service crashes while covered | HOLDING after 0.5 s; back after about 1 s, then the arms go down |
| The ESP32 restarts | its hardware takes the enable away, raised arms drop, as today |
| An arm presses against something when the computer dies | it goes on pressing with the force of its last set point, until somebody pushes the emergency stop. Today this ends after 0.5 s. **Open, for the arm session** |

## Before It Is Switched On at the Robot

1. RS00 and RS02 hold their load without bus and computer for 10 min, warm motors included (guide part 2, 17.1).
2. The arm session confirms what a joint does whose last command came in the middle of a motion. A mode that travels on to a distant target, or a speed, does not fit this contract.
3. The arm session confirms that the arms can be taken over without a jump and laid down after a restart of the computer. The program for that does not exist yet (`../ros/motion-control.md`).
4. Whoever writes the lift program takes part in the lock before the lift moves for the first time.
5. Then a supervised trial: robot on blocks, arms supported, computer switched off hard ten times.

## Evidence

`python3 tools/contracts/check_arms_hold.py` plays through every order of messages, losses, delays, crashes and restarts of the lock, the PMU service, the computer and the PMU: 174,634 states, and in none a wheel turns while the PMU says COVERED or HOLDING. From each state with a living computer the robot can drive again. It finds five planted faults: a release without the echoed counter, without `seq`, a lock while a wheel still turns, a lock that starts released, and the motion gate that locks on an old standstill. It checks the rules, not a program.

## Tests to Be Built

- Firmware core: every row of the tables above; each way into and out of HOLDING; an old heartbeat counter; parameter 0 behaves exactly as today.
- Service: `free` only with the right counter, also with delayed and lost frames; restart of the service in each state.
- Lock: no motor starts before `free` with its own `seq`; a restart of the lock in each state.
- Whole chain with the simulated PMU: the computer dies while locked, while moving, and at every step of the release.

## Way Back

`arms_hold_max_min` = 0, or the switch of the lock off: then no heartbeat carries the flag, and everything is as before.
