# Arms Keep Their Power Without the Computer

Status: built in the PMU for board A5 (firmware, service, bridge, lifecycle manager) and tested with the simulated PMU, 2026-12-27. **Off as delivered.** On hardware only one RS00 and one RS02, each alone on a table: both held for 10 min without the bus (2026-12-31, [below](#evidence)). Owner of the robot, 2026-12-27: the arms shall keep their power when the computer fails, also in motion, with an own switch for wheels and lift ([decision](../../docs/decisions/2026-12-25-arms-go-down-first.md), step 2; [draft](../../hardware/power-management-unit/reviews/2026-12-27-eigener-schalter-raeder-lift/README.md); [board A5](../../hardware/power-management-unit/rev-a5-layout-280x260/README.md)).

It replaces the lock of the base that was built for board A4 on the same day (this file up to commit `e0e58d5`): flag, number and release are gone.

## What It Is For

Without a computer the wheels keep their last speed, so their power has to go at once. The arms are another matter: without power they drop. On board A4 both hang on one switch. On board A5 wheels and lift have a switch of their own behind it, and the joints can keep their last set point until the computer is back and lays the arms down.

## Words

| Word | Meaning |
|---|---|
| wheels and lift | J7 and J8 |
| free | every arm stands in a planned pose with at least 1 cm of clearance, or is on its way there, also while HomeMY drives; or hangs down with its motors off. During approach, grasp, lift and setting down an arm is not free |
| covered | the PMU knows that the arms are free: if the computer fails now, they keep their power |
| HOLDING | the computer has failed while covered: wheels and lift are off, the arms hold |
| ARMS_ONLY | the computer lives, only wheels and lift are off |
| ready | Linux state READY, READY_LIMITED, OPERATING or SHUTTING_DOWN |
| gone | wheels and lift have less than 15 V: they no longer work |

## Rules of the PMU

1. **No computer, no power for wheels and lift.** No valid heartbeat for `heartbeat_stale_ms` (0.5 s), or one that is not ready: their switch opens, whatever the arms do.
2. **The arms keep their power if they are covered and not down.** Otherwise the motion gate closes as well, as on board A4. Covered: `arms_hold_max_min` is above 0, motion is ENABLED, ARMS_ONLY or STOPPING_PLANNED, and three heartbeats in a row, ready, said ARMS_FREE. The first ready one without it ends that. A heartbeat that is not ready says nothing about the arms: a program that has just started knows nothing.
3. **Power for wheels and lift comes back only with MOTION_ENABLE**, after the warning, and only once they are gone.
4. **The switch proves itself, every time** (below). If it does not open, everything goes off at once, and raised arms drop.

**While HOLDING:**

- `ESP_WDI` is served. It still proves that the control loop runs: if the firmware hangs, the hardware cuts the power after 1.36 to 1.84 s.
- PARK_ARMS is requested. Whoever can lay down the arms does it.
- Event ARMS_HELD (0x050C, severity warnung) instead of HEARTBEAT_LOST. The LED strip shows FAULT while the computer is silent, then what the computer reports; its ends blink because the arms have power.
- **A heartbeat that comes back ends nothing,** whatever its state and flags are. The arms always go down first, then a person or an order enables motion again. MOTION_ENABLE is refused.
- The idle current check (FW-52) goes on; from 3 s after the beginning the arms count as standing. The lock after standstill (FW-69) and `linux_lost_poweroff_min` do not count.

| HOLDING ends with | What happens |
|---|---|
| ARMS_PARKED, newly reported. MOTION_IDLE is not needed once wheels and lift are gone: nobody can measure them without power | LOCKED |
| emergency stop, MOTION_STOP_NOW, short circuit, every other event with `stopp: sofort` | LOCKED at once, raised arms drop |
| button, MOTION_STOP_PLANNED, SHUTDOWN_REQUEST, empty battery, heat, every other event with `stopp: geplant` | STOPPING_PLANNED: LOCKED once the arms are parked, after 20 s at the latest. Without a computer raised arms drop then |
| `arms_hold_max_min` is over | the same, the strip shows MOTION_WARNING during the 20 s |

**STOPPING_PLANNED:** wheels and lift keep their power for a controlled stop as long as the computer lives. If it falls silent, they go off; covered arms get the rest of their 20 s.

**DRIVE_STOP_NOW** takes the power from wheels and lift alone, for example from a wheel that cannot be stopped. The arms work on (ARMS_ONLY). While motion is still being enabled it cancels that.

**Parameter `arms_hold_max_min` (0x0413):** 0 to 60 min, class schutz. **Start value 0: raised arms drop without the computer, as on board A4,** until all six points under [Before It Is Switched On at the Robot](#before-it-is-switched-on-at-the-robot) are shown. The joints on a table were only the first. Then 10 min; a restart of the computer takes one to two. Rules 1, 3 and 4 always apply.

### The Switch Proves Itself

| When | What the PMU demands | Otherwise |
|---|---|---|
| the motion gate opens, nobody has asked for wheels and lift yet | their voltage does not rise by more than 3 V | DRIVE_SWITCH_DEFECT, no enable |
| it asks for them, once the motion gate has passed its own checks | within 1 s they come to 3 V below the motion bus; only then ENABLED | DRIVE_NO_POWER, no enable |
| they are on | `DRIVE_FLT_N` is not low for 20 ms, and they lie no more than `bus_drop_stop_mv` (4 V) below the motion bus for 20 ms | HW_DRIVE_OVERCURRENT or DRIVE_NO_POWER: they go off, the arms go down as planned |
| they were switched off while the motion gate stays open | base moving (no MOTION_IDLE in the last ready heartbeat): after 0.3 s at least 3 V below the motion bus. Always: at least 0.4 V less every 2 s until gone, and no rise by 3 V afterwards | DRIVE_SWITCH_DEFECT, everything off at once |

All three events need an acknowledgement. The discharge resistors alone (11 kΩ) take 0.5 V in 2 s out of the largest lift converter assumed (4.7 mF, 20 % more by tolerance).

## Messages on the CAN Bus

- **LINUX_HEARTBEAT (0x301), byte 2, bit 4: ARMS_FREE.** On a change the heartbeat goes out at once, not with the next 100 ms.
- **PMU_STATUS (0x302), byte 2, motion state 5: HOLDING, 6: ARMS_ONLY.** ENABLED means that wheels and lift have power, LOCKED that nothing has.
- **COMMAND (0x303), 0x04: DRIVE_STOP_NOW.**
- **HOLD_STATUS (0x305), PMU → Linux, every 100 ms and when byte 0 or 1 changes:**

| Byte | Field |
|---|---|
| 0 | 0 none, 1 COVERED, 2 HOLDING |
| 1 | wheels and lift, as measured: 0 not known, 1 off (gone), 2 on |
| 2–3 | their voltage, u16 mV |
| 4–5 | HOLDING: seconds until the arms lose their power, u16; otherwise 0xFFFF |
| 6–7 | 0 |

"Off" comes only when the voltage is gone, not with the command: until then a wheel may still turn.

## PMU Service, Bridge and the Robot Software

| Name | Type | Direction |
|---|---|---|
| `/arm/frei` of the one arm so far; a second arm gets a namespace of its own, and the parameter `arms_free_topics` of `pmu_bridge` then lists both | `std_msgs/Bool`, 10 Hz and on change | arms → `pmu_bridge` → service |
| `/pmu/status`, value `drive_power`: `on`, `off` or empty (not known) | additionally on change | PMU → robot software |
| `/pmu/status`, value `hold`: `none`, `covered`, `holding` or empty | the same | PMU → robot software |
| `/pmu/drive_stop_now` | `std_srvs/Trigger` | robot software → PMU |

1. **Free only if every arm in the list says so.** With one arm mounted the list holds one topic.
2. No report of an arm for 0.5 s means "not free", for example when its program has crashed. If `pmu_bridge` falls silent with it, the last report stands: then the arms are where they were, and the PMU has to know that when it hears of the silence.
3. An arm reports `false` **before** it leaves its clearance. The PMU knows it at most 0.2 s later.
4. While covered the service reports a silent or restarted robot software at once as what it is. The PMU then stops wheels and lift and holds the arms, and the time limits of "Arms first" ([`pmu-linux.md`](../ros/pmu-linux.md)) are not needed. If the arms are not free, they apply as before.
5. **Lifecycle manager:** after a start it does not become READY while the PMU is HOLDING; the reason says that the arms have to go down first, and the time limit of the self-test does not count meanwhile. One that has kept running keeps its state. It asks for no planned stop in HOLDING: PARK_ARMS is requested already, and a planned stop would give the arms only 20 s.
6. **Motion gate and drive driver:** they move the base only while `motion_state` is ENABLED. In HOLDING and ARMS_ONLY the motors have no power and have to be set up again afterwards.

## If Something Goes Wrong

| What | Result |
|---|---|
| The computer dies on the way, the arms free | wheels and lift off after 0.5 s, HOLDING |
| It dies while an arm approaches, grasps or sets down | everything off after 0.5 s, the arm drops. **So the power stays on only while the arms are free:** an arm that presses would go on pressing with 20 to 30 N at the gripper and more near the shoulder |
| The CAN cable breaks, the computer lives | HOLDING, if covered. The joints hear nobody on this bus and hold |
| `pmu_bridge` or the lifecycle manager crashes | covered: HOLDING at once. Otherwise "Arms first" |
| Only the program of the arms crashes | after 0.5 s no longer covered. The joints hold |
| The computer stands still for more than 0.5 s and goes on, more frequent than a dead one | HOLDING, the arms go down, then a new enable |
| Somebody restarts Linux by hand with raised arms | HOLDING during the restart, then the arms go down |
| Somebody switches Linux off by hand with raised arms | wheels and lift off, warning on the strip, after 20 s the arms drop. Lay them down first |
| Short circuit in the cable of wheels or lift | their switch opens by itself, the arms go down as planned |
| Their switch does not open | found at the next enable. If the computer fails before that: everything off after 0.3 s in motion, 2 s at rest |
| Their voltage cannot be measured | no enable; in HOLDING everything off |
| The ESP32 restarts | its hardware takes the enable away, raised arms drop |

## What the Arms Do

Answers of the arm session on 2026-12-27, from simulation unless it says otherwise:

- **The computer falls silent in the middle of a motion:** the joint stops at its last set point. The driver sends a new one every 10 ms, at most 0.3° further and never more than 7° away from the measured angle; no mode with a distant target or a speed is used. The guard lowers an arm in the same way; only at the end of it do the motors just brake, and the arm sinks the last bit slowly. On real motors tested at rest only, without load and with 1 Nm at most: one RS00 and one RS02, 10 min each (2026-12-31).
- **Force:** the motors limit it themselves (`limit_torque`: J1 3, J2 20, J3 6, J4 6, J5 3, J6 3 Nm). That is about 20 to 30 N at the gripper, 67 N at 0.3 m from J2, more between two links. On a table, with the limit at 1 Nm, the RS00 reported 0.94 Nm and the RS02 1.03 Nm, where 3.4 and 3.6 Nm would have come without it. That is the motors' own reading over 0.2 s; the limits used on the arm and a reading with another instrument are open.
- **Without power the RS02 (J1 to J4) does not brake** that a hand could feel it, the RS00 (J5, J6) clearly does (2026-12-31). Wherever the PMU takes the power, a raised arm falls freely.
- **After a restart:** the guard finds motors that still hold and goes on holding without a jump; not tested for a restart of the whole computer. `arm/freigeben` with false lowers the arm in 10 s, at most 40 s. No program connects PARK_ARMS with it yet.
- **Over a table or in a shelf** the arm comes to rest there (`liegt_auf`): almost its whole weight lies on the surface, the motors only brake, and ARMS_PARKED does not come. HOLDING then lasts until somebody helps or the time is over. It should stay there without power as well, as long as neither the robot nor the surface moves; hanging half over an edge it can slip. Once a test on the real arm has shown both, `liegt_auf` counts as parked in HOLDING.
- **When an arm calls itself free** (`contracts/frei.md` in the arm repository, bound into HomeMy since 2026-12-28; simulation only): on a path it has announced and wherever it rests, with at least 1 cm of air around it, and while its motors are off. Never while it moves in on something, grasps, lifts, puts down, lowers itself or lies on something. In ten runs it never called itself free with less than 10 mm of air; 24 planted faults are noticed.
- **Until the PMU knows, at most 0.2 s, an arm that moves in goes 4 mm at most** (straight paths, 0.2 m/s² at most): less than the air it has.
- **Whether it presses, an arm notices only from 90 % of the force its motors may use,** then it is no longer free. If somebody leans against a resting arm with less than that when the computer fails, the arm holds against it.

**Tipping:** a robot whose wheels lose their power stands within milliseconds, because the gears lock themselves. How far the arms may reach out on the way: [rule for the arms](../../docs/decisions/2026-12-27-arms-rule-against-falling.md).

## Before It Is Switched On at the Robot

1. RS00 and RS02, one at a time on a table and with 1 Nm at most, hold for 10 min without the bus, through ten short interruptions and with a silent program (guide part 2, 17.1; `tools/haltetest --lang` of the arm repository). **Passed on 2026-12-31** ([numbers](#evidence)).
2. A real joint whose bus falls silent in the middle of a motion stops, as in simulation.
3. After a restart of the whole computer the arms are taken over without a jump and laid down. The program that connects PARK_ARMS with `arm/freigeben` does not exist yet (`../ros/motion-control.md`).
4. Each arm reports whether it is free, and it has been tested that it never does so while it works. **Done in simulation on 2026-12-28;** `pmu_bridge` listens to `/arm/frei` by itself. The second arm still needs its namespace.
5. Wheels and lift lose their voltage as assumed: measure it with the real lift converter, wheels at rest and turning.
6. Then a supervised trial: robot on blocks, arms supported, computer switched off hard ten times, once for 10 min. It is also the first time that warm motors hold a real load; their temperature is noted before and after.

## Evidence

- **Firmware core** (`test_app.c`): every row of the tables above, every fault of the switch at every point, parameter 0. 53 planted faults; 50 are noticed, the other three change nothing, because a second line catches the same. **Random runs** (`test_app 300`): 300 minutes of the real firmware with commands, crashes, restarts, emergency stops and faults of the switch in any order, 12.6 million checks from outside: never power for wheels and lift without a computer, never for arms that were not free, never without a new enable and its warning, and an open switch is open within 2.1 s.
- **Service** (`test_local_api.py` with the simulated PMU): covered, not free, stale report, computer silent and back, a crash of `pmu_bridge` for longer than 4 s, DRIVE_STOP_NOW and a new enable.
- **Whole chain with ROS** (`test_chain.py`, `test_the_whole_computer_dies`): service, bridge and manager are killed at once, and the test listens on the bus in their place. Free arms: HOLDING with wheels and lift off for as long as nobody comes back, then the arms go down, then LOCKED. Arms at work: everything off.
- **With the real guard of the arm** (`arm_waechter`, arm repository `cc23988`; a trial on 2026-12-28 with simulated motors and PMU, each side with its own network settings): `/pmu/status` follows each change of `/arm/frei` within 0.3 s. If only the guard crashes, the arms no longer count as free after 0.6 s, and motion goes on. If the whole computer dies, a free arm keeps its power, and one at work loses it.
- **Whole robot software with simulated motors** (drive session, `src/homemy_bringup/test/test_arms_hold_chain.py`), at 0.1 m/s. The computer dies, arms free: the wheels have no power after 0.55 s, HomeMY rolls 10 cm, the arms keep theirs. Arms at work: wheels after 0.55 s, arms after 0.58 s. The cable of one motor breaks: DRIVE_STOP_NOW, wheels without power after 0.4 s and 6 cm, the arms keep theirs; after the repair and a new enable HomeMY drives on.
- **Real motors, each alone on a table** (owner, 2026-12-31, [report](../../docs/archive/2026-12-31-haltetest-rs00-rs02.txt); `tools/haltetest --lang`, arm repository `e264063`; 26 V set, 1 Nm at most, no load). Both were still in operation after every gap and resisted the hand as before:

  | | RS00 | RS02 |
  |---|---|---|
  | program silent for 60 s | 0.07° off | 0.02° off |
  | USB cable pulled for 10 min | 0.11° off, 1 °C warmer | 0.00° off, 2 °C warmer |
  | ten interruptions of 6 to 19 s | at most 0.13° off | 0.00° off |
  | torque with the limit at 1 Nm | 0.94 Nm | 1.03 Nm, 3 % above the 1 Nm of the guide; the program lets up to 1.3 Nm pass |

  A first run of the RS00 ended at the eighth interruption: the computer did not see the USB board for 64 s, probably a poor contact. Until then the motor had held each time (at most 0.35° off); the eighth is not measured. Not shown by this test: load, warm motors, several motors on one bus, where a motor stood during the 10 min (read only afterwards).

## Way Back

`arms_hold_max_min` = 0: raised arms drop without the computer, as on board A4. Wheels and lift go off in any case.
