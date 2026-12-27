# Short Steps: Wheels That Stop by Themselves

Status: the owner agreed on 2026-12-26 to build this in the simulation. On the robot the driver commands speeds as before, until the owner has tried the steps with both wheels raised ([runbook](../runbooks/first-bring-up.md), 7.2, step 11).

## Context

An ESS23-RS keeps the speed that it was told until it is told to stop; its manual knows no stop on a lost connection. When the drive program crashes, its guard stops the wheels ([every program comes back](2026-12-26-every-program-comes-back.md)). But when the computer dies, the USB plug comes off or the bus breaks, nobody can tell them anything any more. Only the emergency stop helps, and on a robot with a PMU the loss of the motor power, with which raised arms drop ([arms go down first](2026-12-25-arms-go-down-first.md), step 2).

A motor that is told to go to a position stops there. The owner measured it with a real one on a table: with a new position every 0.1 s, 0.3 s ahead, it turned evenly, and it stopped by itself when they no longer came (`tools/radmotortest`).

## Decision

`motion_mode: steps` in the drive driver. Every 0.10 to 0.12 s each motor gets its speed and a position that lies a little ahead, and then the order to go there at once, whatever it is doing (0x0027 = 0x000D). The speed comes from the register, exactly as before. The position only says how far the motor may go without hearing from anybody:

- 0.35 s at the told speed. Without the next one it brakes after 0.30 s and stands after 0.40 s; 0.5 s are allowed ([motion-control.md](../../contracts/ros/motion-control.md)). At 0.12 m/s that is 4 cm.
- When a wheel shall get slower, the way that it needs for that comes on top, counted from the fastest speed of the last 0.2 s. Otherwise the position lies closer than the motor can brake: it ran past it and came back.
- A wheel that shall turn the other way stops first and begins anew when the encoder shows that it stands, 0.15 to 0.2 s later. What the motor makes of a position behind it, the manual does not say. In ten hours of recorded drives a wheel turned round every 11 s, but only every 40 s from more than 8 mm/s.
- The other wheel waits with it when it would turn the robot more wrongly alone than if both stood: from turning on the spot to driving ahead it swung on by 6 to 9 degrees about the standing wheel, and the simulated person at the direction pad no longer got anywhere (found by the mapping test of 2026-12-27). From driving ahead to turning it helps and goes on. Below 57 mm/s (70 rpm of the motor) nobody waits: the swing is hardly larger than with speeds there, and the robot stood still for a moment 35 times in 200 s instead of 4 times.
- That common stop waits for the end of the last ramp, unlike every other. Right after a tiny set point the wheel would brake only at its pace, and for nearly 1 s the robot did not turn at all.

Both motors get their position before one of them starts, and the position of the wheel is read right before. A stop goes out at once, with the same command as before. A motor that does not hear the stop counts as turning only until it must have reached its position (`cannot_stop` then goes away by itself).

`motion_mode: speed` stays in the driver, unchanged, and is the way back.

Not selected:

- **The position in the lead, computed as a smooth path.** Then both wheels would follow it more exactly than their speeds, but every late answer of the computer would show in the motion, and more of it would rest on what the manual does not say.
- **Position 0x0023 to 0x0027 in one telegram.** It would halve the time on the bus, but there is no register 0x0026, and the motor refuses a block over a register that it does not have (manual V1.0, PDF p. 11 and 70).
- **Leaving out the guard.** It stops the wheels 10 to 15 ms after a crash, the steps after 0.4 s.

## Evidence

The real driver against simulated motors on a simulated bus (`src/homemy_bringup/test/test_drivebase_sim.py`):

| What fails | Speeds | Steps |
|---|---|---|
| The whole computer stands still for 3 s at 0.12 m/s, nobody sends a stop | 35.5 cm, and it rolls on | 2.8 cm, then it stands |
| The bus is cut for 1 s at 0.10 m/s | 12.8 cm | 2.7 cm |
| The driver hangs, 0.10 m/s | 8.5 cm (the guard) | 2.5 cm |
| The driver crashes, 0.10 m/s | 1.8 cm (the guard) | 2.0 cm (the guard) |

The way from a zero command to standstill is the same with both, so the zones of the L2 stay as they are: 2.3 cm on average and 2.6 cm at most at 0.15 m/s, 30 stops each. For that the stop goes out with the zero command itself. When it waited for the next round of the driver, which takes longer with two telegrams per motor, the way was up to 3.1 cm. The wheels report their way as often as before, 16.8 times a second.

Only a change of direction takes longer, by about 0.1 s of motion, because the wheel that turns round stands in between. How much the robot turns more (+) or less (-) than told until 1.2 s after the change, 5 times each:

| Change | Speeds | Steps |
|---|---|---|
| Turning at 0.2 rad/s, then ahead at 0.05 m/s | +1.8 degrees | +2.0 degrees |
| Ahead at 0.05 m/s, then turning at 0.2 rad/s | -2.2 degrees | -3.5 degrees |
| Turning at 0.4 rad/s, then ahead at 0.2 m/s | +3.8 degrees | +3.3 degrees, both wheels stand for 0.13 s |
| Ahead at 0.1 m/s, then turning at 0.3 rad/s | -3.2 degrees | -5.3 degrees |

The whole software, second home, with the computer standing still for 3 s in the middle of an order: at 0.10 m/s the robot rolled 30 cm with speeds and 4 cm with steps, at 0.05 m/s 15 cm and 2 cm. Then it went on by itself and arrived (`tools/fahrsimulation`, `--absturz rechner@3.2`).

All thirteen long drives are to be compared with those of 4e456d4, which still drove with speeds.

## Open

- **A real motor with changing speeds.** Measured are one speed and one direction. What it does when the speed changes on the way, when it turns very slowly, and when the positions stay away for a moment, the trial on the table shows (`tools/radmotortest/schritttest.py`). If it computes its ramp from the new small speed instead of the change, it brakes much too slowly, and the driver has to give it a shorter one.
- Both wheels with gearboxes and load: the runbook, 7.2, step 11, wheels raised.
- The PMU still cuts the motor power when the computer falls silent. That changes only after the trials on the robot ([arms go down first](2026-12-25-arms-go-down-first.md), step 2).
- The lift has motors of the same series and is to get the same steps. It is not part of this driver.

## Way back

Set `motion_mode: speed` in the local file, or revert the commits.
