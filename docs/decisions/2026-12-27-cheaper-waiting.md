# Cheaper Waiting: a Fifth Less Computing for the Same Drive

Status: proposed. Tested in the simulation only.

## Context

On the slowest computers that GitHub hands out (AMD EPYC 7763, 4 virtual cores) long drives failed, although the same drive passed on faster ones without a single delay. The obstacle cloud of the L2 came more than 0.5 s late, 158 times in one drive and 384 times in the next (2026-12-27, `absturz` at b451b71). Each time the robot stops, as it should, and 300 s are not enough for a way of 9 m. The computer of the robot is not measured yet; it could happen there too.

The whole software with both simulated LiDARs needs 2.8 cores of a 2.1 GHz Xeon. Looked at closer (py-spy), most of our Python programs spend two thirds of their time on waiting. The usual executor of rclpy makes a new list of everything that it waits for after every single message, and there are many: 40 frames, 43 states of the drive, 92 reports of Nav2 about its progress a second.

## Decision

- **Fourteen programs wait with `rclpy.experimental.EventsExecutor`,** which is part of Jazzy, and so does the recorder of the drives. It is told when something comes instead of asking for it.
- **The motion gate, the drive driver and the program that tells the power board that the robot software lives (`lifecycle_bridge`) keep the usual executor.** They decide whether the wheels turn and have power, and the new one still calls itself experimental. The third would save nothing: it waits for one message a second.
- **The motion gate listens to the frames only until it knows where the LiDAR sits.** The LiDAR is fixed to the robot; everything else that moves woke the gate 40 times a second for nothing.

- **Whoever waits with the new executor has 10 s to end** (`signal.alarm(10)`, the first thing it does when it leaves). Then Linux ends it, whatever it hangs in, and it starts anew. In the log it then says exit code -14.

The programs of the L2 (`homemy_l2`) are not changed here.

Not selected: fewer state messages of the drive driver. By their silence the motion gate decides whether the power of the motors has to go ([every program comes back](2026-12-26-every-program-comes-back.md)).

## Evidence

The same order (living room to kitchen, second home, both LiDARs), cores on average while it drives. The driver still went in [short steps](2026-12-26-short-steps.md) then:

| | before | now |
|---|---|---|
| Everything together | 2.8 | 2.2 |
| Motion gate | 0.18 | 0.15 |
| Missions | 0.12 | 0.05 |
| Localization manager | 0.10 | 0.04 |
| Attitude sensor and its fusion | 0.18 | 0.10 |
| `door_path` | 0.15 | 0.12 |
| Simulated base | 0.33 | 0.25 |
| Recorder of the drive | 0.16 | 0.04 |
| L2 filter (unchanged) | 0.45 | 0.42 |

Once more with speed commands, as it drives now: 3.1 before (main at 6638b25), 2.3 now. The computer was slower during the first of the two, the unchanged L2 filter took 0.53 instead of 0.45. The robot arrived after 113 and 114 s, before after 116 to 123 s.

**One of 27 did not end** (2026-12-27, `nothalt` at 61a245d on GitHub): the recorder had written its last line, the drive was good, and an hour later the time limit ended it. A robot program that hangs there would not start again, hence the 10 s. The reason is not known. 190 programs that failed in a callback, 200 that were told to end and 278 that ended as the recorder did all ended by themselves here. The recorder now leaves without tidying up.

A program that fails in a callback still ends with an error and is started again, and one that is told to end still tidies up: both tried with both executors. Timers with their own clock go on when the computer sets its clock back (`test_timers_do_not_follow_the_clock.py`). All end-to-end tests run with it.

## Way back

`rclpy.spin(node)` instead of `rclpy.spin(node, EventsExecutor())` in the program concerned, or revert the commits.
