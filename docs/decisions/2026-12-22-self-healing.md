# The robot helps itself after stops and faults

Status: the owner's requirement of 2026-12-22; the details below are proposed. Replaces the [self-release decision](2026-12-22-self-release-after-stop.md) of the same day. Tested in simulation only.

## Context

The owner's requirement: the robot drives as autonomously as possible and needs a person only in exceptional cases. The protection must not be too strict, and healing itself is mandatory. Until then a person had to release the robot after every sensor or software fault, and after two of three stops at 5 cm/s.

## Decision

- **Slow down first.** A speed governor in front of the collision monitor reduces the speed to what the free way allows. Close to an obstacle the robot waits and goes on as soon as the way is clear. The hard stop behind it stays and does not rely on the governor.
- **Release itself after every stop and fault** once all inputs are healthy and the monitor has let its command through for 2.5 s without a break. If that did not help, the wait doubles, up to 30 s.
- **Go back and look again.** If something may be too close to be seen, the robot goes back up to 12 cm at 5 cm/s, only on the way it has just come, not older than 60 s, and only while somebody asks for motion.
- **Repair the sensor and the programs.** The driver restarts the L2 after a wrong work mode, a blocked head or a warm-up without end. Every program that crashes is started again.
- **Do not give up meanwhile.** While the protection lacks an input the mission waits, up to 180 s, and an attempt that ends because of it is not counted (`homemy_mission`, 2026-12-24).
- **A person is still needed**
  - after switching on, until [the Power button counts as the release](2026-12-22-power-button-releases.md), and after an emergency stop;
  - if something is still too close after the robot has gone back, or there is no way back. That ends by itself since 2026-12-26, once a way back is open or somebody has moved the robot, by hand or by driving it;
  - in the commissioning stages D3 and D4 (`self_release_after: 0`).
- Not selected: a person after faults (safest, but no autonomy), and going back without a limit.

## Evidence

[Virtual test drives](../../tools/lidar_study/results/testfahrten.md) and `test_healing.py`, which kills every program of the running chain once.

2026-12-23: after a crash the collision monitor sometimes did not come back at all (one of two identical CI runs). Nav2's lifecycle manager notices the crash after 4 s, tells the monitor to stop, and waits for the answer without a limit (Nav2 1.3.14, no parameter for it). If the new monitor is not up by then, on a busy computer, it waits for the dead one for good. Now `l2.launch.py` starts the manager anew together with the monitor. With a monitor that needs 5 s to start, the old launch file fails every time, and the new one watches again after 8 s (`test_the_monitor_comes_back_even_if_it_starts_slowly`). The robot stood still in the meantime, also before. Until 2026-12-26 the manager was asked to end (SIGTERM). If the monitor crashed while it was being set up, the manager waited for its answer, did not hear that, and the robot stood still for good (`test_the_monitor_may_crash_while_it_is_being_set_up`). Now it is ended at once (SIGKILL); it has nothing to lose.

2026-12-24, whole software in the driving simulation, in the kitchen door of 71 cm at 5 cm/s: 16 programs paused for 0.6 s each, as on a busy computer. The robot arrived every time; eight of the pauses did not matter, the others cost at most 3 s each. Repeated soon, they used to cost 9 and 18 s, because "did not help" was measured by time only (10 s, which is 50 cm in a door). Now 10 cm or 10 degrees of progress count as well: 94 instead of 122 s for the same drive, 81 s without any pause. On a computer that was too slow by one core, late clouds added up to a wait of 30 s without any trouble, which never came: the latch stayed closed in the door until the mission failed. Late or missing data no longer lengthen the wait, only an obstacle that is still there. Open, in the mission manager: it gives up for good after 11 s without the L2, although the L2 heals itself.

2026-12-26: an independent review of the L2 programs, ordered by the owner. "Needs a person" for want of a way back was a dead end: one missing scan was enough to get there, and nothing but a service call led out, not even driving the robot into the open. In narrow doors every gap in the word of `door_path` made the latch go 12 cm back. An order was over when somebody stood behind the robot for a minute, because the mission did not know the word for it. All three are reproduced and fixed, with tests in `test_latch.py` and `test_drive.py`.

## Impact

- Safety: relaxes the obstacle-protection contract. While an input is missing or the way is blocked the robot still stands.
- `src/homemy_l2` (`governor.py`, `latch.py`, `driver_node.py`, launch and configuration), `contracts/hardware/obstacle-protection.md`, `CURRENT_STATE.md`.

## Risks and Rollback

- **The L2 does not see the rear.** Since 2026-12-23 the scanner in the base [watches it](2026-12-23-rear-protection.md). Without it, whoever steps right behind the robot within 60 s can be touched at 5 cm/s, when a planner asks for reverse at up to 10 cm/s. The STL-27L must work before real drives.
- After a fault the robot starts moving without a new order. A light or a sound before it moves is open.
- The latch does not know an emergency stop and does not need to: one [ends the order](2026-12-24-after-an-emergency-stop.md), and without an order nothing moves. Not built yet.
- The 2.5 s, 12 cm and 60 s are assumptions.
- Rollback: `self_release_after: 0` switches all self-help of the latch off, `self_repair: false` that of the driver.
