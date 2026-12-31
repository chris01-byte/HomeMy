# A straight run into tight gaps, and a search that is quick enough

Status: proposed, tested in simulation only. Uses what the owner has already allowed: back on its own way, up to 30 cm. Continues the [homes of others](2026-12-29-homes-of-others.md).

## Why

The fourth run through the 24 homes of others brought no gain: 249 of 296 orders that a body can do, and one touch. In the test rig the same software had passed the same places. Counted in the recordings:

- **The search for a way took seconds.** 0.6 to 1.5 s here, and on the computers of the test runs up to 6 s, because other programs wait for the same processor. In the tightest home 57 of 100 answers came later than 2.5 s. So long the robot drives on with what it was told before.
- **A threshold turned the robot, and nobody noticed.** One caster catches when it rolls over 5 mm at a slant. In home w6_3 that turned the robot by 26 degrees while its wheels counted 6 degrees the other way. Its position was 12 cm off afterwards. It went back on a way that was no longer behind it, and an arm touched a console. 43 such turns of more than 8 degrees in 435 orders.
- **From close by nothing led into a gap.** A robot that only drives forwards and turns on the spot needs a run of 30 cm to move over by 6 cm. Too close to the gap it turned all the way round instead, got as far as the wall, and stood there for good (home w5_4, full hands).
- **It took gaps for tighter than they are.** The L2 knows the edge of a clothes horse to 3 mm. `door_path` counted the middle of a cell of 3 cm instead of the points in it, up to 19 mm too far out. And the nearest of a hundred points of a wall is 1 cm too near, even in the mean of eight scans. Of 4 cm beside each arm 3.0 to 3.3 were left, and no way led through.
- **Its position ran ahead of it.** At a threshold the wheels slipped for some seconds, and the position went on by 25 cm. The search around the robot found it where it really was 14 times in a row, but the wheels still vouched for the wrong place. It turned 25 cm too early, right on the threshold, jammed there three times, and gave up (home w6_3).
- **It planned turns that the L2 does not allow.** Beside a door handle, 5 cm from its arm, it was to turn by 21 degrees. The governor of the L2 wants 18 degrees more than that to be free, and let it do nothing, without a word (home w4_3, a door of 94 cm).

## Decision

1. **`homemy_way_search`**, a small library in C++, does the two slow loops of `true_shape.py`. Same rules, no worse ways, a third to a fifth of the time. Without it, or with one built from another state, numpy does them as before.
2. **A way may begin on the robot's own track**, up to 30 cm behind it (`WayBack.behind`, `DoorPath.run_up`). If nothing leads on forwards, or if that saves 60 degrees of turning, the robot first goes back that far and then drives straight in. At most twice at one place; the third time stays for when it is stuck. It does the same instead of turning by more than 100 degrees to get out of somewhere forwards.
3. **It searches with 3 mm less than it needs and then measures the way it has found.** The lattice of the search is off by up to 3 mm. In 85 instead of 68 of 110 recorded situations in front of a gap it now finds a way, and none of them has less than 3.2 cm.
4. **It keeps to a way that it has begun** as long as 2.3 cm are left beside it. The motion gate still wants its 3 cm.
5. **The middle of the points, not of the cell,** counts for what only the L2 sees, and beams within one degree of each other are averaged, as the motion gate does it. Doors are still measured without that: it rounds their posts by 2 mm.
6. **It comes back to its way as fast as there is room.** Always taking half a metre for it began anew with every answer, and the robot stayed 8 mm beside its way.
7. **It turns only where the L2 lets it.** Beside what only the L2 sees, such as handles, the arms need 3.2 cm for 21 degrees further round, wherever a way turns or bends.
8. **The scan may overrule the wheels.** Found three times in a row at the same place, more than 10 cm or 4 degrees from where it takes itself to be, and with 10 % more of the scan fitting there, the robot is there (`Around.put_right`). Measured with 2124 scans in nine rearranged homes: from the right place a single search says so wrongly in 0.1 %; from 15 to 40 cm beside it 63 % say so, and 94 of 100 of them are right to 8 cm. Since the same day only where nobody would notice that the wheels slip ([wheels that slip](2026-12-30-wheels-that-slip.md)).
9. **The test runs drive with the gyro** (`use_imu_fusion:=true`, step I5 of the [commissioning](../../contracts/hardware/imu-commissioning.md)). It sees what the wheels do not. As delivered it stays off until it has been checked on the robot.

Not selected: a lattice laid through the narrowest place, and exact distances in it. Together they found 2 ways more in 110, for a third more time. Backwards anywhere else than on its own track: that is not allowed.

## Checks

- `test_compiled_search.py`: both versions find the same room everywhere, and ways that cost the same or less in C++.
- `test_localization_core.py`, `test_localization_manager_node.py`: found three times elsewhere it goes there although the wheels vouch, twice or at changing places it does not.
- `test_true_shape.py`, `test_way_off.py`: from 20 cm in front of a gap it goes back, from 35 cm it does not; twice at one place at most; not where something stands behind it.
- Whole software in the test rig: home w5_4 with full hands ended for good 3.6 cm beside a wall. It now goes back, and where nothing leads through it says so. Home w6_3: with the gyro it came through the door at which it had given up without. Home w4_3, children's room: 75 s, before it stood there for good.
