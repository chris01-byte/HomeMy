# App Bridge Contract

Status: proposed. Both sides are implemented and tested in simulation: the app in `ios/HomeMy/`, the robot side in `src/homemy_map_manager`, `src/homemy_room_manager`, `src/homemy_mapping_mode`, `src/homemy_mission`, and `src/homemy_bringup`. Nothing has run on robot hardware.
Owner: HomeMy platform and app.

## Scope

This contract defines what the HomeMy app and the robot exchange. It covers mapping mode and driving by hand, the stop request, the live map, the map store, the room overlay, and missions (drive to a room).

It does not define manual driving itself. Controller input, speed limits, and the stop on controller loss belong to `contracts/hardware/manual-drive.md`; whether a command reaches the drive is decided by the motion gate (`contracts/ros/motion-gate.md`). Both are proposed and tested in simulation only, so the mapping-mode part of this contract may only run in simulation or against the mock until the manual-drive commissioning steps have passed.

## Transport

- rosbridge v2 protocol over WebSocket, JSON text frames, default `ws://<robot>:9090/`.
- The app opens two connections: one for control (mapping mode, missions, and stop) and one for the map and rooms. Large map messages can then never delay a stop request.
- The app sends no motor commands and publishes to no velocity topic. On its direction pad it says which way, and the robot decides whether and how fast it moves (`contracts/hardware/manual-drive.md`).
- The bridge listens on the loopback interface by default. Opening it to the network is an explicit launch argument.
- The bridge accepts only the topics in the table below: the app may publish to the four command topics and to the direction pad, and subscribe to the four status topics, the grasp result and `/map`. Services and actions are refused. A velocity command cannot pass the bridge.
- This version has no authentication and no encryption. By owner decision of 2026-11-19 the laboratory prototype runs without access control, on a trusted laboratory network only. Authentication is required before customer use, because the mapping-mode switch travels over this bridge, and since 2026-12-28 the direction pad: whoever is in this network can drive the robot, without collision protection and without seeing it.

## Topics

| Topic | Type | Direction | Purpose |
| --- | --- | --- | --- |
| `/homemy/mapping_mode/command_json` | `std_msgs/String` | app to robot | switch mapping mode or driving by hand, request stop |
| `/homemy/mapping_mode/status_json` | `std_msgs/String` | robot to app | mapping-mode state |
| `/homemy/app_pad/pressed_json` | `std_msgs/String` | app to robot | what is pressed on the direction pad |
| `/map` | `nav_msgs/OccupancyGrid` | robot to app | live map |
| `/homemy/map_manager/command_json` | `std_msgs/String` | app to robot | save the map |
| `/homemy/map_manager/status_json` | `std_msgs/String` | robot to app | map store state |
| `/homemy/room_manager/command_json` | `std_msgs/String` | app to robot | create, change, delete rooms |
| `/homemy/room_manager/status_json` | `std_msgs/String` | robot to app | room overlay state |
| `/homemy/mission/command_json` | `std_msgs/String` | app to robot | drive to a room, cancel |
| `/homemy/mission/status_json` | `std_msgs/String` | robot to app | mission state |
| `/homemy/arm/grasp_json` | `std_msgs/String` | robot to app | how the last grasp ended, and why an object was not moved |

`/map` is latched: every publisher offers it as reliable and transient local, because the saved map is published only once. The app may connect at any time, also before a map exists. It therefore names the type and exactly this QoS (keep last, depth 1) in the `type` and `qos` fields of its subscription, and renews the subscription every 4 seconds until the first map arrives. Without the two fields the bridge takes both values from the publishers it knows at the first subscription. In the first seconds after a start there are none: the bridge then drops the subscription without telling the app, or opens one that never delivers the saved map to a second device while the first stays connected.

Robot-internal topics of the mapping-mode manager, not reachable over the bridge:

| Topic | Type | Direction | Purpose |
| --- | --- | --- | --- |
| `/homemy/mapping_mode/active` | `std_msgs/Bool` | output, latched | somebody may drive by hand, with or without a new map; for the movement gate and the missions |
| `/homemy/mapping_mode/new_map` | `std_msgs/Bool` | output, latched | and a new map is made of it; for the localization |
| `/homemy/lifecycle/state` | `std_msgs/String` | input, latched | lifecycle state name, republished at least every 3 s |
| `/joy` | `sensor_msgs/Joy` | input | controller activity |
| `/homemy/controller/link` | `std_msgs/Bool` | input | the controller is heard |
| `/homemy/cmd_vel/app_pad` | `geometry_msgs/Twist` | input | somebody presses the direction pad in the app |
| `/homemy/motion_gate/status_json` | `std_msgs/String` | input, latched | why the robot stands, for `hint` |

Every `std_msgs/String` carries exactly one JSON object in `data`.

A `request_id` is 1 to 64 characters, starts with a letter or digit, and otherwise contains only letters, digits, `_`, `.`, `:`, and `-`.

## Mapping Mode and Driving by Hand

Mapping mode is new for HomeMy. Amadeus started its mapping stack from a terminal. In it a person drives the robot with the controller or with the direction pad in the app, and a new map is made. Since 2026-12-28 a person can also drive by hand and keep the map ([why](../../docs/decisions/2026-12-28-driving-by-hand-keeps-the-map.md)): the same rules, only no new map.

### Commands

```json
{"command": "enable", "request_id": "ios-mode-1"}
{"command": "drive", "request_id": "ios-mode-4"}
{"command": "disable", "request_id": "ios-mode-2"}
{"command": "stop", "request_id": "ios-stop-3"}
```

- `enable` switches mapping mode on. It never moves the robot. Motion additionally needs somebody who presses, on the connected controller or in the app.
- `drive` switches driving by hand on, without a new map. The robot keeps its map and follows its position on it, and takes missions again as soon as this has ended.
- `disable` ends either of them in the normal way.
- `stop` ends either of them at once. It is always accepted, in every state, and is idempotent. The app repeats it until the status confirms `off`. The mode manager itself commands no motion; it publishes `off`, and the movement gate turns that into zero motion.

`stop` is a software request. It is not an emergency stop and does not replace any hardware stop path.

### Status

Published at least once per second and on every change, reliable and latched for late subscribers.

```json
{
  "schema_version": 1,
  "event": "status",
  "ok": true,
  "request_id": null,
  "message": "Mapping mode is off.",
  "mapping_mode": {
    "state": "off",
    "controller_connected": false,
    "auto_end_timeout_s": 300,
    "auto_end_remaining_s": null,
    "last_end_reason": null,
    "enable_block_reason": null,
    "hint": null
  },
  "time": 1731790000.0
}
```

| Field | Values |
| --- | --- |
| `event` | `status`, `enable_result`, `drive_result`, `disable_result`, `stop_result` |
| `ok` | false when a command was refused; `message` says why |
| `request_id` | the command's ID on a result event, otherwise null |
| `state` | `off`, `active` (mapping mode: a new map is made), or `driving` (by hand, the map stays) |
| `controller_connected` | whether the wireless controller is connected |
| `auto_end_timeout_s` | seconds after which it ends by itself if nobody presses anything, on the controller or in the app; greater than zero |
| `auto_end_remaining_s` | seconds left while `active` or `driving`; null while `off` |
| `last_end_reason` | null, `app_disable`, `app_stop`, `inactivity_timeout`, `fault`, `shutdown`, or `map_lost`: the program that draws the map has crashed. What was mapped until then can still be saved |
| `enable_block_reason` | null, or the reason why `enable` and `drive` would be refused now: `not_ready`, `fault`, or `shutting_down` |
| `hint` | why the robot stands although somebody may drive, as a German sentence, for example that the emergency stop is pressed; null if nothing is in the way, and while `off`. A robot from before 2026-12-28 leaves it out |
| `time` | robot time in seconds |

### Rules for the Robot

What is said of mapping mode here holds for driving by hand as well, except for the map.

- Mapping mode is `off` after every power-on and restart.
- From mapping mode to driving by hand and back only through `off`: `enable` while `driving` and `drive` while `active` are refused. So no button throws away a map that somebody has just driven.
- `enable` is accepted only in the lifecycle states READY and READY_LIMITED. A missing lifecycle state, or one older than 3 s, counts as not ready. While active, the lifecycle state is OPERATING.
- A fault or a shutdown ends mapping mode at once.
- Mapping mode ends by itself after `auto_end_timeout_s` in which nobody pressed anything. The proposed value is 300 seconds.
- A lost app connection does not end mapping mode. No stop depends on the app: who drives with its pad is stopped by its silence.
- A disconnected controller does not end mapping mode by itself, but the robot stands still while no controller messages arrive and nobody drives with the app; the motion gate enforces this. The controller counts as connected while `/joy` messages are at most 0.5 s old and the controller itself is heard (`/homemy/controller/link`, owner decision 2026-12-25, `contracts/hardware/manual-drive.md`): out of range the joystick driver alone would repeat the last input for up to 20 s.
- While mapping mode is active the growing map is published on `/map`. After it ends, the last map stays available on `/map` and in the map store status until it is saved or a new mapping run begins.

### Direction Pad

```json
{"session": "ios-pad-1", "at": 12.5, "drive": 1, "turn": 0}
```

| Field | Values |
| --- | --- |
| `session` | one connection of one app; the same characters as a `request_id` |
| `at` | seconds since that connection began, by a clock of the phone that nobody sets and that runs on while it sleeps |
| `drive` | 1 ahead, -1 back, 0 neither |
| `turn` | 1 left, -1 right, 0 neither |

- No other field, and no answer. Anything else is refused as a whole, so a speed cannot be asked for.
- The app sends it at least every 0.1 s while somebody presses, at once when the finger is lifted (0 and 0), and every 0.5 s while the pad is shown and nobody presses. A connection begins with 0 and 0.
- What the robot makes of it, above all when messages come late or not at all: `contracts/hardware/manual-drive.md`.
- The app shows the pad only while a fresh status says `active` or `driving`, and lets go when it disappears, when the app leaves the foreground, and when the finger leaves the pad.

### Rules for the App

- A status older than 2.5 seconds is unknown.
- `enable` is offered only when the control connection is up, the status is fresh, the state is `off`, and `enable_block_reason` is null.
- `drive` is offered under the same conditions as `enable`. The app says what becomes of the map.
- The stop button is offered whenever the control connection is up and the state is not `off`, or unknown.
- Saving the map is offered only while a fresh status confirms `off`.

## Map Store and Room Overlay

The JSON payloads are unchanged from the source robot at roboter_ws commit `05439c7` (schema version 1). Only the topic names are HomeMy names:

| Source topic | HomeMy topic |
| --- | --- |
| `/robot_map_manager/command_json` | `/homemy/map_manager/command_json` |
| `/robot_map_manager/status_json` | `/homemy/map_manager/status_json` |
| `/semantic_map/command_json` | `/homemy/room_manager/command_json` |
| `/semantic_map/status_json` | `/homemy/room_manager/status_json` |

The payload key `semantic_map` in the room overlay status keeps its source name.

Commands the app sends:

- map store: `save` with the fixed map name `wohnung`. HomeMy keeps one map for the whole home.
- room overlay: `upsert_room` and `delete_room`, each with `request_id`, the current `map_fingerprint`, and `base_revision`.

The app binds rooms fail-closed: live map, map store, and room overlay must report the same map fingerprint, otherwise room editing stays locked.

Not yet covered: saving a second map after rooms exist, and moving rooms to a new map version. The owner accepted this limit for the prototype on 2026-11-19.

## Missions

V1 knows three missions. **Drive to a room:** the robot drives to the room's stored navigation goal. **Drive to a table:** from there on to a table, until an arm can reach a place on it (`contracts/ros/table-approach.md`). **Bring:** to a table, take something there, carry it to another table, and put it down (arm repository, `contracts/auftrag.md`). The app does not offer the last two yet; they are for tools. The motion gate decides whether navigation commands reach the drive (`contracts/ros/motion-gate.md`).

### Commands

```json
{"command": "go_to_room", "room_id": "kueche", "request_id": "ios-go-1"}
{"command": "go_to_table", "room_id": "kueche", "table": {"x": 1.5, "y": -2.0, "z": 0.75}, "start": {"x": 1.8, "y": -3.0, "yaw": 1.57}, "arm": "links", "request_id": "tool-1"}
{"command": "bring", "arm": "rechts", "object": {"name": "Tasse", "form": "becher"}, "from": {"room_id": "kueche", "table": {"x": 1.5, "y": -2.0, "z": 0.75}}, "to": {"room_id": "wohnzimmer", "table": {"x": 4.5, "y": 1.2}}, "request_id": "tool-2"}
{"command": "cancel", "request_id": "ios-cancel-2"}
```

- `go_to_room` names a room of the room overlay by `room_id` (or, for tools, by `room` name). The room must have a navigation goal.
- `go_to_table` also names a place on the table, in metres in the map frame. Its `z` is optional: how high the surface is on which the object stands, above the floor, right to 5 cm, not the height of the object. In a shelf or an open cupboard it says which board and has to be there; without it the surface that shows best counts, and in 34 of 420 calculated cases that was the wrong board (L2 session, 2026-12-27). Outside 0.50 to 0.98 m the mission ends as `table_no_edge`. It also names, optionally, the arm that shall reach the place, `rechts` or `links`. `start` says where the robot drives first: in front of the table, 0.85 to 1.30 m from its edge, **where the arm shall take something from it at least 1.05 m** (only then has the L2 seen the 0.5 m behind the shoulder that the arm needs, `../ros/table-approach.md`; from 0.91 m it found no way to the object in three of three tries, simulation, 2026-12-31), and at most 25 cm beside the line on which it will stand (an arm works 31 cm beside the middle of the robot). Its `x` and `y`, like those of a room, are the place of the point between the two drive wheels (`base_link`), 9 cm in front of the middle of the robot. Without `start` it is the navigation goal of the room.
- `bring` names the arm, the object (`form`: `dose`, round and closed, also a bottle; `becher`, round and open; `schachtel`, square; `name` is for people and optional), where it stands (`from`) and where to put it (`to`). Both take what `go_to_table` takes, without `arm`. `from.table` needs `z`. Without `to.table.z` the arm looks for the best free place in front of it, with it for one within 15 cm of the place named.
- `cancel` ends the running mission. It is always accepted and idempotent. The app repeats it until the status no longer reports `running`, for at most four seconds. The app's stop button sends `cancel` as well as the mapping-mode `stop`.

### Status

Published at least twice per second and on every change, reliable and latched.

```json
{
  "schema_version": 1,
  "event": "status",
  "ok": true,
  "request_id": null,
  "message": "Auftrag läuft.",
  "hint": null,
  "mission": {
    "state": "running",
    "command": "go_to_room",
    "room_id": "kueche",
    "room_name": "Küche",
    "phase": "driving",
    "attempt": 1,
    "max_attempts": 3,
    "distance_remaining_m": 2.4,
    "result": null
  },
  "start_block_reason": "busy",
  "time": 1731790000.0
}
```

| Field | Values |
| --- | --- |
| `event` | `status`, `go_to_room_result`, `go_to_table_result`, `bring_result`, `cancel_result`, `command_result` (a refused, malformed command) |
| `hint` | null, or a sentence or two for people: what the robot waits for, or why it did not get there. The app shows it. `message` ends with the same words (added 2026-12-26; until then the app showed neither) |
| `mission.state` | `idle`, `running`, `succeeded`, `failed`, `canceled` |
| `mission.command` | `go_to_room`, `go_to_table`, `bring` |
| `mission.object`, `mission.carries`, `mission.to_room_name` | only with `bring`: the name of the object, whether the robot has it now, and where it goes. `room_id` and `room_name` are those of the table to which it is driving |
| `mission.phase` | while running: `starting`, `leaving_table`, `driving`, `approaching_table`, `taking`, `putting_down`, `arm_to_driving_pose` (while an arm works, `hint` is what it says it is doing), `waiting_retry`; afterwards `arrived`, `failed`, `canceled` |
| `mission.result` | null, `arrived`, `brought`, `arm_<reason>` (what the arm gave up for, as in its contract; the hint has its words), `arm_silent`, `arm_unavailable`, `app_cancel`, `mapping_started` (somebody began to drive by hand, with or without a new map), `emergency_stop`, `motor_power_lost`, `motor_fault`, `drive_lost`, `localization_lost`, `protection_lost`, `arms_lost`, `wheels_spin`, `too_close`, `too_tight`, `table_leave_failed`, `table_no_edge`, `table_blocked` (something stands in front of the edge, for example a chair), `table_out_of_reach`, `table_not_reached`, `table_invalid`, `navigation_failed:<code>`, `goal_rejected`, `lifecycle_fault`, `lifecycle_shutting_down` |
| `start_block_reason` | null when `go_to_room` would be accepted now; otherwise `busy`, `mapping_active` (somebody drives by hand, with or without a new map), `emergency_stop` (pressed now), `drive_not_ready` (the drive does not answer, on the prototype also while its switch is pressed), `not_ready`, `no_map`, `rooms_not_bound`, `not_localized`, `navigation_unavailable`; on a refused `go_to_room_result` or `go_to_table_result` also `room_invalid` or `table_unavailable`, on a refused `bring_result` also `arm_unavailable` (its program does not run) or `hand_full` |

`arrived` means at the place. If the robot could not turn there as the goal says, not even in the last attempt, `message` says so.

In the idle state `command`, `room_id`, `room_name`, `phase`, and `result` are null, and `attempt` and `max_attempts` are 0. If the mission manager has crashed during an order, the order is gone, and `hint` asks for it once more.

### Rules for the Robot

- One mission at a time.
- `go_to_room` is accepted only while nobody drives by hand (with or without a new map; refused with `mapping_active`), the emergency stop released, the motion gate alive, a lifecycle state of READY or READY_LIMITED, a trusted position on the saved map (`/homemy/localization/ready`, now or within the last 5 s: while it is only put right, the order waits for it; not needed after an order to a table, for on its way back from there the robot steers by the edge), rooms bound to exactly the loaded map (same fingerprint), and navigation available.
- **Every mission first goes away from a table** if the robot stands at one, because turning there would touch it. At any other place this takes no time. If it cannot get away, for example because somebody stands behind it, the mission ends after three attempts as `failed` with `table_leave_failed`. That holds for a table to which `go_to_table` or `bring` has driven the robot. From an edge that it only happens to stand beside it goes away for at most 20 s, and then drives on ([table approach](../ros/table-approach.md), "A table that it does not know").
- `go_to_table` ends as `succeeded` when the robot stands at the table; it then stands still, and the arm can work. If it finds no edge, the mission ends at once as `failed`: the approach has tried three times by itself. If the approach breaks off for something that may pass, for example because somebody has moved the robot or a program has crashed, the robot goes away from the table and starts over, once. While the L2 is silent the order waits for it, as on every other way.
- **`bring` stands while the arm works, and drives only as the arm allows:** with something just lifted straight back from the table, anywhere only in the driving pose of the arm. The arm looks around and works for minutes. What it asks for is done: the same once more, or away from the table and to it again, each at most twice; then the mission ends as `failed`, and `hint` says in the words of the arm what a person can do. If there is no room on the second table, the robot keeps the object, and a drive to a room goes on with it in the hand. If the program of the arm crashes, it is asked once more when it is back, unless it says that the object is in its hand by then. `succeeded` with `brought` means: put down, and away from the table.
- **When an arm leaves its pose for driving on the way,** for example because it lays itself down before the battery is empty, the robot stops, and the arm shall take that pose again. If it cannot, the mission ends as `failed` with `arm_<reason>` and the words of the arm, and the gripper keeps what it holds. An empty arm that only hangs holds the robot for a moment, and the mission goes on.
- An arm that a canceled order has left over a table goes into its driving pose before the next order drives, if its program runs and a person has released the arm.
- A failed drive is a pause: the robot waits 3 s and tries again, up to three attempts. Only then the mission ends as `failed`, and the robot is ready for the next command.
- **While no way leads there or something stands in the way, the mission waits for up to 120 s** and looks every few seconds whether the way is free, because whoever stands in a door may go again. That costs no attempt. `phase` is `waiting_retry`, and `message` says what it waits for. Then it ends as `failed` with `navigation_failed:<code>`. If the robot gets on in between and is held up again later, the time starts anew, at most ten times in one mission.
- **After an emergency stop the robot stands until a person gives a new order** (owner decision 2026-12-24). The stop ends the running mission with all its attempts, as `canceled` with `emergency_stop`, or with `motor_power_lost` when the motors had no power, as with the switch of the prototype. Releasing the button brings nothing back. The next `go_to_room` is accepted as soon as the button is released; nothing has to be confirmed. Every `go_to_room` counts as given by a person. Before the software sends one by itself, such as a schedule or a plan of the AI, this contract needs a mark for it, because such an order must not move the robot after an emergency stop.
- **When a drive motor does not turn as told, both are stopped, and the mission ends as `canceled` with `motor_fault`.** Usually the motor has switched itself off; pressing and releasing the emergency stop once ends that. The next `go_to_room` is accepted at once and tries again.
- A lost position stops the robot through the motion gate. While it stands, the robot searches the whole map for its position. The mission waits up to 30 s for the position to come back, then ends as `failed` with `localization_lost`. On the way to a table and back from it (`/table_approach/steers`) nothing stops and no time counts.
- While the obstacle protection lacks data, for example because the L2 restarts itself after a fault, the robot stands. The mission waits up to 180 s and goes on by itself; an attempt that ends because of it is not counted, at most ten times. Then it ends as `failed` with `protection_lost`. `message` says what the robot waits for, and also when the protection needs a release by a person.
- The same while the drive does not answer, for example because its USB cable was pulled. A motor that was turning then may go on turning, and `message` asks for the emergency stop if it does. After 180 s the mission ends as `failed` with `drive_lost`. If the motors had no power meanwhile, it ends with `motor_power_lost` as soon as the drive answers again.
- The same on a robot with arms while one of them reaches out or is not heard ([`motion-gate.md`](../ros/motion-gate.md), rule 9). After 180 s the mission ends as `failed` with `arms_lost`.
- While the robot waits in front of a door, `message` says why, for example "Auftrag läuft. In einer Tür steht etwas im Weg." It also says when the robot goes on through a door first because it cannot turn round in it.
- When the wheels spin without moving the robot, such as at the edge of a carpet, the mission ends as `failed` with `wheels_spin`. In a door the robot first goes back up to 30 cm on its own way and tries again.
- When the robot stands so close to something that no way can begin there, for example with its nose at a wall, it first goes back up to 30 cm on the way on which it has come. If it does not know that way, for example right after switching on, the mission ends after about 20 s as `failed` with `too_close`, and `message` asks to drive it away from there by hand.
- When the robot has gone back at one narrow place again and again and no other way leads to the goal, the mission ends as `failed` with `too_tight`, and `message` asks to clear something out of the way there. Another order tries it again.
- Starting mapping mode or driving by hand cancels a running mission. A fault or shutdown ends it.
- After a restart no mission continues by itself.

### Rules for the App

- A mission status older than 2.5 seconds is unknown.
- "Drive there" is offered only for a room with a navigation goal, when the control connection is up, the mission status is fresh, no mission is running, and `start_block_reason` is null.
- Cancel is offered while a mission runs or its state is unknown, once the robot has reported any mission status.

## Grasp Result

When the arm leaves an object where it is, the app says why, so that nobody is left wondering (owner's request of 2026-12-25). The first case is an object that is too heavy: the arm lifts everything 3 cm first, weighs it, and puts down what weighs more than it may carry.

The report comes unchanged from the arm, which keeps the format in `contracts/griff.md` of its repository; its keys are German. HomeMy's launch of the arm maps its topic `arm/griff` to `/homemy/arm/grasp_json`.

```json
{
  "schema_version": 1,
  "id": "5f0c2f6a9b1d4c7e8a3b6d5e4f1c2b3a",
  "ergebnis": "zu_schwer",
  "gegenstand": "Dose",
  "text": "„Dose“ ist zu schwer: etwa 1,2 kg. Der Arm darf höchstens 0,85 kg heben. Der Gegenstand steht wieder an seinem Platz.",
  "gewicht_kg": 1.21,
  "gewicht_mindestens": false,
  "erlaubt_kg": 0.85,
  "ort": null,
  "zeit": 1798186000.0
}
```

| Field | Values |
| --- | --- |
| `id` | new for every grasp, at most 64 characters |
| `ergebnis` | `gegriffen` (grasped), `zu_schwer` (too heavy, put down again), `nicht_gefunden` (not found), `nicht_erreichbar` (out of reach), `zugestellt` (no way to it on which the arm surely touches nothing else; `text` asks to make room), `zu_kurz_angefahren` (HomeMY came too short a way straight up to the table, so nobody has looked 0.5 m behind the shoulder; it drives up once more), `leer` (gone when the gripper closed), `verloren` (slipped out), `abgebrochen` (stopped for another reason) |
| `gegenstand` | name of the object for a person, or null |
| `text` | one or two German sentences for the person |
| `gewicht_kg`, `erlaubt_kg` | measured and allowed weight, null if it was not weighed |
| `gewicht_mindestens` | true if it may weigh more than measured, or something holds it |
| `ort` | with `nicht_erreichbar`, `zugestellt` and `zu_kurz_angefahren`: where the object really stands, `{"rahmen": "base_footprint", "x": 0.812, "y": -0.3, "z": 0.75}`, `z` is the height of its surface; else null. For the robot, so that it can drive up anew; the app does not read it. It holds only as long as the robot stands as it did when the arm measured |
| `zeit` | robot time in seconds |

Rules:

- The robot reports every grasp, also a successful one, and repeats the last report every second. Before the first grasp it sends nothing.
- The app shows a notice for every result except `gegriffen`, above all tabs. It stays until a person confirms it or a later grasp succeeds. A confirmed `id` never comes back, not even after the app restarts.
- The app shows a result it does not know with its `text`.
- The notice is information only. No action in the app depends on it.

## Failure Behavior

- Missing, malformed, or stale status never enables an action in the app. It only disables.
- An unanswered command is reported to the user and is not repeated automatically, except `stop`.
- The robot must not depend on the app for any safety function.

## Validation

- `ios/HomeMy/Tools/mock_rosbridge.py` implements this contract without ROS, with synthetic data only.
- Swift tests cover frame encoding, status decoding, rejection of invalid payloads, and the app rules above, for mapping mode, missions and the grasp result. Python tests cover the mock, including missions and the grasp result.
- The grasp result is not published on HomeMy yet, because the arm is not bound in. A report recorded from the arm's own simulation is decoded by the app's Swift code.
- The robot side has unit and ROS-level tests per package, and two end-to-end tests that talk to the simulation over the real bridge with the app's frames. `test_app_bridge_e2e.py`: mapping run, saving, rooms, stop, the saved map for a device that connected before it was published and for one that connects later, the grasp result for both likewise, the bridge allowlist, the automatic end, a disconnected controller, and a lifecycle fault. `test_drive_sim_e2e.py`: a real mapping run in the test stand, saving, rooms, drive to a room, cancel, refusal while mapping, a restart where the robot stood, and a restart after the robot was carried elsewhere, where it finds itself by searching the map and then drives.
- Frames recorded from that test are decoded by the app's own Swift code (`ios/HomeMy/HomeMyTests/BackendFixtureTests.swift`); the app computes the same map fingerprint as the map store and unlocks room editing.
- Nothing has run on robot hardware. Simulation results are not robot acceptance.

## Rollback

Remove the bridge from robot composition. The app then shows no connection and offers no action. Removing the mapping-mode manager must leave the movement gate closed.
