# Charging Station Contract

Status: proposed (2027-01-02, electronics in their second version after [four independent checks](../../hardware/charging-station/elektronik/PRUEFBERICHT.md)). Nothing is built, all numbers are calculated or from data sheets.
Owner: session for the charging station (`claude/ladestation`). Concept and reasons: [`hardware/charging-station/README.md`](../../hardware/charging-station/README.md). Decisions: [supply of its own](../../docs/decisions/2027-01-01-charging-station-with-a-supply-of-its-own.md), [on while charging](../../docs/decisions/2027-01-01-on-while-charging.md), [home is the station](../../docs/decisions/2027-01-01-home-is-the-charging-station.md), [backwards](../../docs/decisions/2027-01-02-into-the-station-backwards.md).

## Names

| Name | Meaning |
| --- | --- |
| contact plane | back of the robot's base, x = −0.200 m in `base_footprint` |
| B+ | battery plus, from the supplied 42 V charger to the charge port of the battery |
| S+ | supply plus, 24 V for computer, sensors, power board logic and light strip |
| M | common minus of both. It is the **charge minus** of the battery and never touches minus or frame of the robot |
| R | recognition: says that the robot is there and how warm its battery is |
| charge module | the board at the charge port of the battery (`hardware/charging-station/elektronik`), with a small controller on USB |

## Contacts

Robot side, seen in `base_footprint` (x ahead, y left, z up), flush with the contact plane to 1 mm:

| Strip | Centre y | Centre z | Size |
| --- | --- | --- | --- |
| B+ | −0.075 m | 0.105 m | 116 × 18 mm |
| M | −0.075 m | 0.070 m | 116 × 18 mm |
| R | +0.075 m | 0.105 m | 116 × 18 mm |
| S+ | +0.075 m | 0.070 m | 116 × 18 mm |

- Station side: two spring contacts per strip, 8 mm left and right of its centre. Those of R are 2 mm shorter: they close last and open first.
- Allowed when docked: 40 mm to the side, 7 mm up or down, 10 mm in the direction of travel, 5 degrees askew. That far askew the back of the robot touches the box 1 mm in front of the contact plane, with every contact still pressed by 3 mm or more.
- Force when docked: 12 to 30 N in all.
- B+ and S+ lie crosswise, 35 mm apart in height and at least 30 mm sideways.

## Shape of the Station

In the frame of the station: origin on the floor below the middle of the contacts, in the contact plane of a docked robot, x out into the room, y to the left as seen from the wall, which is also the left of a docked robot, z up. Metres. Seen like this B+ and M lie at y = −0.075, R and S+ at y = +0.075.

| Part | x | y | z |
| --- | --- | --- | --- |
| box | −0.100 to −0.012 | ±0.200 | 0 to 0.130 |
| spring contacts, relaxed | up to +0.016 | as the strips | 0.061 to 0.114 |
| notch for the STL-27L: two flat cheeks | −0.012 | ±0.100 to ±0.200 | 0.130 to 0.220 |
| its two slanted faces | from −0.012 at y = ±0.100 to −0.100 at y = 0 | | 0.130 to 0.220 |
| wall | −0.100 | | |

Nothing of the station comes closer than 12 mm to a docked robot, except the spring contacts and their carriers. Free space in front: 1.5 m deep, 0.9 m wide; the robot turns round in it, 35 cm around its axle. Above and beside the station nothing stands out from the wall by more than 7 cm, up to 1.35 m high and 0.35 m to both sides of the middle: pressed as far as it goes, the robot comes within 8 cm of the wall with its bell, 15 cm with its tower, and 23 cm with its hanging arms (body model). Its hands are on the side of the room, so there is space for what they hold. Whether it shall come with something in them is not decided: while it charges, its arms have no power and hang. The gap between base and bell stays open at the back as well, also for cables: through it the small LiDAR sees the notch. Parts, pictures and files for printing: [`hardware/charging-station/mechanik`](../../hardware/charging-station/mechanik/README.md).

## Electrical Limits

| | Without a robot | Docked |
| --- | --- | --- |
| B+ to M | 0 V | 33 to 42.3 V, at most 2 A with the supplied charger; parts are laid out for 5 A |
| S+ to M | 0 V | 24 V ±5 %, at most 6 A |
| R to M | at most 3.4 V behind at least 6.5 kOhm, 0.5 mA | the same |

On the robot B+ and S+ carry no voltage while it is not docked: B+ behind an open relay and a diode, S+ leads over a diode into an isolated converter. The diode keeps the capacitor of that converter away from the strip, and the relay opens at once.

## Recognition

R carries a voltage reference of 1.235 V (LM385B-1.2) in series with an NTC of 4.7 kOhm (3984 K, insulated for 1500 V) on the battery.

1. The station feeds R with 3.3 V over 6.67 kOhm (4.7 and 82 kOhm in parallel, and 2.2 kOhm in series). Valid are 1.99 to 3.08 V at its measuring point, that is the reference with the battery at about −10 to +75 °C. A comparator checks it in hardware and opens both transistors and the relay outside, whatever the program does (calculated 5 to 18 ms later, for the program feeds R weakly for 0.5 ms now and then). Nothing on R may take longer than 0.1 ms to settle, neither on the robot nor in the station: the program measures 0.2 ms after the change.
2. Before it switches anything on, the station feeds R three times by turns over 6.67 and over 84 kOhm. Two values give both unknowns, the reference and what is in series with it. The reference has to be 1.235 V ±0.07 V each time, and 0.3 ms after the change to weak the value must already be what it is 60 ms later, to 15 mV. A resistor, such as two wet fingers or a coin, gives 0 V. Metal in salt water or on a tongue does give a voltage, but it depends on the current and follows it only after milliseconds (0 of 4500 calculated cases pass; to be measured in step 2 of the [test plan](../../hardware/charging-station/PRUEFPLAN.md)).
3. Charging only from 0 to 45 °C, measured by the station. Ten times per second it feeds R weakly for 0.5 ms, and the difference of both values gives the sensor alone: what the current drops in the common minus M lifts both alike. Measured with one feed only, 130 mV in M would make the battery look 6 °C colder. Charging ends at 3 and 42 °C already, because the measurement may err by 2.6 °C at worst, and begins again 3 °C further inside. A resistance in the contact R adds to the sensor and makes the battery look colder (500 Ohm: 6 °C). Therefore a thermal switch on the battery (45 °C, tolerance 5 °C) opens the relay of the charge module as well, without any program.
4. The same ten measurements tell whether it is still HomeMy. If the reference is more than 0.15 V too low or the temperature jumps by more than 3 °C, three times in a row, something conducts between R and M while the robot has gone: everything off within 0.4 s, and all tests again. Metal in salt water has a voltage of its own; of 4000 calculated cells that the hardware takes for valid, 55 pass this as well, until the next tests.
5. If R is out of its range for more than 3 ms, the program switches off at once, whatever it does. Otherwise the hardware would open the relay and close it again on 24 V.

The robot has two signals of its own, both only while its computer runs:

| Signal | How | Effect |
| --- | --- | --- |
| STOP | shorts R to M | the station switches off both within 50 ms |
| HOLD | opens the relay in B+ on the charge module | no charging, S+ stays |

Without a computer neither is active, so a robot that is switched off is charged.

## What the Station Does

| State | Entered when | B+ | S+ | Light |
| --- | --- | --- | --- | --- |
| `empty` | R not valid | off | off | white, dim |
| `check` | R valid for 0.2 s, and both contacts empty | tests, see below | off | yellow |
| `supply` | tests passed, battery too cold or too warm, or nothing flows into the battery | off | on | green |
| `charging` | tests passed, 0 to 45 °C | on | on | yellow, slowly pulsing |
| `full` | end of charging, see below | off | on | green |
| `fault` | see "Failure Behavior" | off | off, or on if only the charging is at fault | red |

- **Two blocks in front of every contact of the station:** a transistor and a relay in S+ and in B+. One that has failed short never makes a contact live.
- **Tests at every docking**, about 1.3 s, so that the robot has its supply 1.5 s after contact at the latest. First who is there (above). Then the station itself: the hardware blocks the transistor while R is fed weakly; with the transistors alone, and with the relay alone, no voltage reaches the contacts. The relay only closes after a transistor has told that nothing is left between Q1 and the relay: closing on 24 V would pull Q1 open and weld the relay. Then the robot: the charger alone gives 41.0 to 42.5 V. With S+ off nothing may flow into B+ (the relay on the robot is open, and nothing conducts between the contacts). With S+ on and B+ off, B+ stays below 5 V (the diode on the robot blocks). So every block is proven by itself.
- **The same tests again** every 30 min while it charges, when the current stops, and every 2 h otherwise. S+ is off for about 1.2 s then, and the computer of the robot runs from its battery. `/homemy/charging/state_json` may say `supplied: false` once meanwhile.
- **End of charging by the station:** the charger holds its voltage (B+ at 41.5 V or more) and at most 1.2 A flow, for 60 s. Or 10 h. Near the end the current says more than the voltage, because the charger already holds 42 V (calculated: 95 % at 1.0 to 1.5 A). Both values are set on the finished station with a measured battery.
- **Again:** every 30 min it looks for 5 s. If 1.9 A or more flow, the battery is below about 93 % and it charges again.

## What the Robot Does

- **End of charging by the robot**, the normal case while it is on: the PMU measures at least 41.3 V for 60 s while it charges (`voltage` of `/pmu/battery`). Then HOLD. Not by the percentage, which is only counted.
- **Again:** below 85 %, or below 40.0 V at rest if there is no percentage: HOLD ends, and a short STOP makes the station begin anew.
- **Locked at the station:** enabled drives hide the station from the PMU, because they take current from the battery themselves. After docking `homemy_docking` therefore asks the PMU for a planned stop (`/pmu/motion_stop_planned`) if motion is still enabled. From then on the PMU keeps it locked as long as the station supplies the robot (STATION_SUPPLY, [`pmu-battery.md`](pmu-battery.md)).
- **Leaving:** STOP together with HOLD, wait until the charge module reports that S+ is gone and the PMU gives free (about 8 s), then straight ahead into the room. The contacts part without current. `/dock_leave` asks for MOTION_ENABLE itself, for it runs only within an order, and not if the emergency stop was pressed since it began.
- **The first time it feels its way:** the small LiDAR measures up to 15 mm wrong, always by the same (data sheet). Until the robot has docked once it comes to the contacts in steps of 4 mm and waits 2 s after each. When the station answers, the contacts only just touch. The robot lets it switch off once more (STOP), presses them 12 mm further, and lets it begin anew: half a second after the charge current begins the PMU locks the wheels (`charge_detect_ms`). Then it knows the error and keeps it with the place of the station. If the station ever does not answer where it should be, it feels its way again the next time.
- **Too warm or too cold:** HOLD outside 2 to 43 °C of its own second sensor. If that one says nothing for a minute, it reports it and goes on: the station measures by itself.
- **HOLD has to work:** if a charge current still flows 15 s after HOLD, the relay in the charge module sticks. The robot gives STOP for good and reports it.
- **Off while charging** (setting of the app): after docking and after the station has begun to charge, the normal controlled shutdown over `/pmu/shutdown`. Only if there is really something to charge, below 85 %. Otherwise it would be off after every order and had to be switched on with the button (proposal of the session for driving, to be confirmed by the owner).

## ROS Interface

Offered by `src/homemy_docking`. The rules of [`table-approach.md`](../ros/table-approach.md), "Rules for the Caller", 2, 3, 4 and 7 hold here as well: `drive_active` stays true while an action runs, no Nav2 goal meanwhile, leave before every other drive, ask again if nothing is heard.

| Name | Type | Meaning |
| --- | --- | --- |
| `/dock_approach` | `nav2_msgs/action/DockRobot` | from 0.85 to 1.15 m in front of the station, with its face to it, up to 15 cm beside its middle and turned up to 20 degrees, to the contacts, with its back to them. Succeeds when the station supplies the robot. About 30 s, the first time 40 s |
| `/dock_leave` | `nav2_msgs/action/UndockRobot` | ends charging, waits for the wheels to be given free, goes straight ahead 0.60 m. Succeeds at once if the robot is not docked. `max_undocking_time` at least 60 s |
| `/homemy/charging/station_goal` | `geometry_msgs/PoseStamped` in `map`, latched | where Nav2 shall bring the robot: 1.00 m from the contact plane to its middle, facing the station. Empty frame: no station is known |
| `/homemy/charging/state_json` | `std_msgs/String`, latched, at least every 2 s | see below |
| `/homemy/charging/settings_json` | `std_msgs/String`, latched, input | `{"stay_on": true, "home_when_idle": true}`; missing or unreadable: both true. Whoever keeps the settings of the app sends it |
| `/homemy/charging/remember_station` | `std_srvs/Trigger` | the robot stands in front of the station or in it: keep its place on the map. Needs a loaded map and a trusted position (`/homemy/localization/status_json`). `message` is a German sentence for people |
| `/dock_approach/steers` | `std_msgs/Bool`, 20 Hz with every command, silent otherwise | for the motion gate, as `/table_approach/steers` |
| `/dock_approach/station` | `geometry_msgs/PoseStamped` in `odom`, 20 Hz while an action runs, 5 Hz while docked | where the station stands (its frame, above), measured by the small LiDAR or kept by the wheels for the last 5 cm. For the exceptions of the motion gate and of the filter of the L2. Older than 0.5 s it says nothing |
| `/dock_approach/right_behind` | `std_msgs/Bool`, 20 Hz while it goes back to the contacts | for the stop latch: the station is right behind the robot, its LiDAR sees it there, and it has looked at the place from in front at most 40 s ago. 35 cm at most |
| `/dock_approach/state` | `std_msgs/String`, latched | what it is doing, in words |

Goal of `/dock_approach`: `use_dock_id` and `navigate_to_staging_pose` are `false`. `dock_pose`: where the station should be, in any frame that TF knows; empty frame: where it is remembered, or right ahead.

| `error_code` of `/dock_approach` | Meaning |
| --- | --- |
| 902 | the goal is not valid |
| 904 | no station seen from there, or not behind itself after it has turned round |
| 905 | not arrived: something lies in front of the station, stays in the way, or the protection holds it, also right in front of the contacts, the scan or the wheels stay away, somebody else steers, the order has ended |
| 906 | it stands at the contacts, but the station does not supply: no mains, a fault, or dirty contacts. The reason is in `error_msg` |

| `error_code` of `/dock_leave` | Meaning |
| --- | --- |
| 905 | the order has ended, somebody else steers, or the charge module or the wheels are not heard |
| 908 | the PMU does not give the wheels free |
| 909 | something stands in front of the robot |
| 910 | the wheels do not turn as told |

908 to 910 are numbers of its own, like 907 of the table approach.

**Somebody drives the robot by hand** while it is docked: nobody calls `/dock_leave` then, and no protection holds it. As soon as a command by hand arrives (`/homemy/cmd_vel/teleop`, `/homemy/cmd_vel/app_pad`) or the wheels turn by 2 cm without `/dock_leave`, it gives STOP until the robot is 10 cm away, so that the contacts part without current. If it has not moved 30 s after the last command, somebody has only touched the pad, and it charges again.

`state_json`: `{"docked": true, "supplied": true, "charging": true, "held": false, "percentage": 63.0, "voltage": 38.9, "battery_c": 24.5, "minutes_left": 160, "problem": null}`. `null` where nothing is known. `problem` is a German sentence for people. `docked` comes from the charge module, never from the charge current. It stays true when the station loses its mains, until the robot has left.

**The way in:** forwards, at most 0.10 m/s, until its axle is 0.59 m in front of the contact plane. On this way the L2 sees the place. If three or more points of `/l2/standing_out` lie between 0.06 and 0.95 m in front of the station and up to 0.38 m beside its middle, the robot waits there with its face to it, and after a minute it ends with 905. Without an L2 nobody looks. Then it turns round on the spot (0.25 rad/s), looks for the station behind itself, and goes back 0.25 to 0.35 m, at most 0.05 m/s and 0.10 rad/s, 0.02 m/s for the last 3 cm. If more than 40 s have passed since it has looked and it is still 10 cm away, it goes away, looks again, and begins anew, at most twice. The way out: 0.05 m/s for 5 cm, then 0.10 m/s.

**What the protection has to let through:** the motion gate the last 15 cm to the station behind the robot (session for driving), the stop latch of the L2 this way back, which the robot has not come itself, and the filter of the L2 the station right behind it (its own session). The owner has allowed the way back on 2027-01-02. Until all of it exists, `stop_before_m` is 0.05 and the robot stops in front of the contacts; with `use_l2` it already stays where it has turned round.

## Failure Behavior

| Trouble | What happens |
| --- | --- |
| Contact lost, robot pushed away | R opens first, hardware switches off |
| Program of the station hangs | its watchdog restarts it after 2 s, both switches off meanwhile; out of the valid range of R the hardware switches off at once |
| Battery above 42.6 V | the charge module opens its relay in hardware, without any program; the station sees no current and ends |
| Battery below about 25.8 V, or the divider of that guard is broken | the same: no charging, S+ stays. Such a battery is charged once at its own charger, with somebody beside it |
| B+ should be off and carries current or voltage | after 0.5 s everything off, the relay as well, `fault`: a transistor of the station or the diode on the robot has failed short while docked |
| Less than 28 V at B+ while it charges | after 1 s no charging, `fault`, S+ stays |
| Something conducts between B+ and M, a liquid for example | found by the tests within 30 min: no charging, `fault`, S+ stays |
| A contact gets hot | a thermal switch (70 °C) at the contacts S+ and M opens R: the hardware switches everything off |
| The battery gets hot and the contact R is dirty | the thermal switch on the battery opens the relay of the charge module |
| More than 0.25 V drop in M | after 1 s everything off, `fault`: a contact is dirty |
| R comes and goes | at most five attempts in 2 min, then a pause of 10 min, then it begins anew by itself |
| A wet film between R and M, and the robot is pushed away | off within 0.4 s, and never recognized as HomeMy. One calculated film of 70 is only found by the next tests, if it was not charging |
| One of the two blocks on the robot has failed | `fault`, no charging. With the relay S+ stays, with the diode it goes as well, so that the relay opens. HomeMy reports it |
| Wrong charger, for example 54.6 V | never switched on, `fault`, S+ stays. Measured roughly before switching on (38 to 46 V), then exactly without a load (41.0 to 42.5 V) |
| No charger, or the current measurement is silent | no charging, `fault`, S+ stays. It charges as soon as both are there again, after mains have failed for example, also if only the charger fails while it charges |
| A short at S+ | off within 60 ms, three tries 5 s apart, then `fault` for 10 min. It keeps count in its flash, for the supply may stop and take the program with it |
| The battery never gets full | after 10 h and again 10 h: no charging, `fault`, S+ stays |
| One block of the station itself has failed | found by the next tests: everything off, `fault`. The other one keeps the contacts dead. The upper half of the comparator is tested while nobody is there |
| Metal joins B+ and S+ | S+ above 27 V: everything off, `fault` |
| More than 42.6 V at B+ for 1 s | no charging, `fault`, S+ stays |
| Mains fail | the battery takes over without a gap. Below 33.0 V at rest the PMU switches off as usual |
| No current although it should flow | `supply`, HomeMy reports dirty contacts or a battery that refuses |
| Computer crashes | STOP and HOLD are gone, the station goes on by itself |
| Robot docked, station without power | `/dock_approach` ends with 906, the robot drives out and reports it |

## Limits

- The last centimetres in front of the contacts, and what is thinner than about 1.5 cm there, no sensor sees once the exceptions exist. The robot therefore ends the way after the measured distance, at contact, and when the wheels do not turn as told.
- One station per home. Somebody who moves it has to let the robot remember it again, if it stands more than 0.5 m or 30 degrees from its old place.

## Validation

None on hardware. Calculations: `hardware/charging-station/rechnung`. Tests of the programs: `src/homemy_docking/test` and `hardware/charging-station/firmware/test`.

## Rollback

Do not start `docking.launch.py`: no docking, and the battery is charged as before, at the battery with the robot switched off. Nobody else depends on it.
