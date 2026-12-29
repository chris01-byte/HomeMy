# Decision: A direction pad in the app

Date: 2026-12-28
Status: decided by the owner, implemented, tested in simulation only
Related: [driving by hand keeps the map](2026-12-28-driving-by-hand-keeps-the-map.md), [no collision protection by hand](2026-12-23-no-collision-protection-by-hand.md), [stop when the controller is lost](2026-12-25-stop-when-the-controller-is-lost.md), [after an emergency stop](2026-12-24-after-an-emergency-stop.md)

## Why

Driving by hand needed the wireless controller. If it is in another room or its battery is flat, nobody can move the robot, although the phone is in the hand. The owner asked for a direction pad in the app.

## Decision

While mapping mode or driving by hand is on, the app shows a direction pad. The owner agreed to these rules on 2026-12-28:

- The robot moves only while the finger lies on it.
- Not heard any more, it stops within half a second. Until then it rolls about 6 cm.
- Only the normal speed, 0.12 m/s. The faster one stays with the controller.
- What the controller presses goes first.
- Also in mapping mode, so that a home can be mapped without the controller.
- No collision protection, as decided on 2026-12-23 for the controller and the app. The app says to drive only while looking at the robot.
- No password in the laboratory. Before customer use the connection needs one: with the pad, whoever is in the wireless network can drive the robot.

## How

The app never sends a speed. It says what lies under the finger, and a small program on the robot, `app_pad`, makes the slow speed of the controller of it. The motion gate stays the only one that lets a command reach the drive, and the bridge still refuses every velocity topic.

**A wireless network is not a Bluetooth link.** It has gaps, and after one everything arrives at once that was pressed long ago. If the robot simply took each message as fresh, it would drive for a moment on what somebody pressed seconds before, after the finger had been lifted. So the app says when it sent each message, by its own clock, and the robot compares how long the messages take: a press counts for 0.25 s from when it was sent, not from when it came. The two clocks need not agree.

**A gap is not letting go.** After an emergency stop the robot waits until whoever drove has let go once. A zero command in every gap would have counted as that, and the robot would have driven on after an emergency stop as soon as the network was back. So in a gap `app_pad` sends no zero. It says on a topic of its own that it does not hear the phone, as the watchdog of the controller does, and the motion gate stops the robot in its next cycle.

**Each is waited for separately.** The gate used to know one direction pad. Had it waited for both, a controller whose battery went flat while somebody pressed would have locked the app out for good after an emergency stop.

**After a gap of more than 2 s the finger has to be lifted first.** Nothing starts to move by itself when somebody has walked on and the network is back.

**The app says why nothing moves.** Whoever holds the phone looks there. The status of mapping mode now carries a hint, for example that the emergency stop is pressed, or that the finger has to be lifted once after it.

## Rejected

- **Sending speeds from the app:** then the robot would have to trust what comes over an open network.
- **The app's messages straight to the motion gate:** simpler by one program, but whatever comes from the network would then be read inside the program that must never fail.
- **A shorter limit than 0.25 s:** the robot would halt at every small gap. How long the gaps of the real network are, is measured in step M1 of `contracts/hardware/manual-drive.md`.

## Evidence

Simulation only. A phone at the real bridge drives the robot in the test stand at 0.12 m/s; when it falls silent while somebody presses, the robot stands 4 to 5 cm further on (4.4, 4.1, 4.3 cm in three runs); back with the finger still on the pad it moves nothing until the finger is lifted; after an emergency stop the app says why.

In the whole software (`fahrt.py raum --l2 --zuhause zuhause_2 --ziel kueche,app:flur,bad --funkabriss 3`) somebody drives it with the app from the kitchen through the 68 cm door into the hall, and the wireless network fails three times on the way, for 1.5, 3, and 1.5 s, while the finger stays on the pad. It stands after 5, 6, and 6 cm each time, goes on by itself after the short gaps, and after the long one only when the finger was lifted. 3.5 m in 57 s, no contact, 2 cm at the nearest, position off by 6 cm at most, and right afterwards it takes the next order.

Tests: `src/homemy_manual_drive`, `src/homemy_motion_gate`, `src/homemy_mapping_mode`, `src/homemy_bringup/test/test_app_pad_e2e.py`, `ios/HomeMy/HomeMyTests/DrivePadTests.swift`.

Not tested: a real iPhone in a real wireless network, and the real robot.

## Rollback

`app_pad_topic: ""` in `motion_gate.yaml` and in `homemy_mapping_mode.yaml`: the pad then moves nothing. The app shows it as long as somebody may drive by hand.
