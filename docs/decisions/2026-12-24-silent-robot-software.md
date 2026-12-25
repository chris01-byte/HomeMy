# When the Robot Software Falls Silent, the Arms Go Down First

Status: accepted, owner decision of 2026-12-24. Built and tested with the simulated power board only. Since 2026-12-25 the PMU gives the arms 20 s instead of 10 s ([decision](2026-12-25-arms-go-down-first.md)); the 10 s and 12 s below are the state before.

## Context

The power board (PMU) allows motion only while the computer reports that the robot is ready. When the lifecycle manager or `pmu_bridge` said nothing for 0.5 s, the PMU service reported FAULT, and the PMU locked at once: raised arms dropped, although everything needed to lay them down was still running. A crash of one program is enough for that, and systemd starts it again within a second or two.

## Decision

**A silent robot software means: stop, lay down the arms, then lock.** Only a computer that gives no sign of life at all still locks after 0.5 s.

| What is silent, with motion enabled | What happens | At most |
| --- | --- | --- |
| lifecycle manager | planned stop: base and lift stop, the arms go down, then motion locks | 10 s, the limit of the PMU itself; the service ends it after 12 s in any case |
| `pmu_bridge`, so nobody hears "lay down the arms" | the same as soon as it is back | 4 s without it |
| PMU service or the whole computer | motion locks at once | 0.5 s |

A fault that the lifecycle manager reports itself still locks at once; it waits for the arms on its own.

Not selected: locking at once in every case (as before), and waiting 10 s without `pmu_bridge` as well: the wheels could turn that long without anybody able to stop them.

## Risks and Rollback

- The drives keep their power up to 10 s, or 4 s, longer than before while part of the software has failed. The wheels then depend on the drive program and the motion gate, which stop them by themselves when commands or states stay away.
- Laying down the arms needs the motion controller, which does not exist yet (`contracts/ros/motion-control.md`). Until then the PMU locks after its own 10 s.
- Not tested on hardware.
- Rollback: revert the commit; then silence locks at once again.

Details: `contracts/ros/pmu-linux.md`, section "Liveness Chain".
