# The Arm in HomeMy

The arm and its gripper have a repository of their own, [`roboterarm-robstride`](https://github.com/chris01-byte/roboterarm-robstride), because HomeMy and Amadeus carry the same one. HomeMy binds it in at one commit ([decision](../../docs/decisions/2026-12-26-one-repository-per-robot.md)). What the arm can do and what is still open: [arm integration](../../docs/knowledge/arm-integration.md).

| File | Content |
| --- | --- |
| `roboterarm-robstride.repos` | the pinned commit |
| `build_arm.sh` | fetches exactly this commit and builds it in its own workspace |
| `test_arm_binding.py` | the commit is a full one, and no package of the arm has a copy in here |

## Build

```bash
source /opt/ros/jazzy/setup.bash
```

```bash
integration/arm/build_arm.sh
```

```bash
source ~/homemy_arm_ws/install/setup.bash
```

Then build HomeMy as usual. Building starts nothing. The driver of the motors, `ros-jazzy-robstride-ros2-control`, comes from the ROS packages.

## What HomeMy and the Arm Tell Each Other

| What | How |
| --- | --- |
| Its body, for the path planning | `export ROBOTERARM_KOERPER=<HomeMy>/hardware/arm-body-model/homemy.yaml` |
| The network profile, for every ROS program on the robot computer | `eval "$(python3 -m roboterarm_robstride.netz)"` |
| The measured edge of the table or counter | remap the arm's `flaeche/kante` to `l2/table_edge` |
| How much room is beside the robot in front of it | remap the arm's `flaeche/platz` to `l2/table_space`; without it the arm stays still |
| The arm's report after each grasp | remap the arm's `arm/griff` to `/homemy/arm/grasp_json` |
| Whether the arm may keep its power when the computer fails | nothing to set for one arm: `pmu_bridge` listens to `/arm/frei` by itself. A second arm will need a namespace of its own, and `arms_free_topics` of `pmu_bridge` then names both. While the message is missing, no arm counts as free |
| Where the arm is | `joint_states`, for HomeMY as `arm_rechts/joint_states` and `arm_links/joint_states`: 100 Hz from the driver while the arm is released, otherwise 10 Hz from the arm's guard. Silence means that nobody knows, `ohne_stellung` in `arm/waechter` says why. The launch file only loads the `joint_state_broadcaster` (`--inactive`), the guard switches it |
| From which voltage the arm lies down | parameters of the arm's guard `arm_waechter`, in V at the motors: `akku_warnung_v` 35.0 and `akku_ablegen_v` 33.0, for the battery that cuts at 27.5 V (the same steps as the PMU). Without them it does not release the arm; at a bench supply both are 0 |
| How empty the battery is, for the app | `arm/waechter`: `akku` and `akku_text`, a German sentence; `arm/spannung` in V |
| The arm goes down by itself (battery, a motor too hot, a person) | `zustand` in `arm/waechter` is `senkt`: the robot stands still until it is `aus`, for nobody has checked what is below the arm. `ursache` names the reason for programs (`person`, `akku`, `hitze`, `strom`, `fehler`) and stays until a person releases the arm again |

One thing HomeMy takes from the arm: how far from a surface the robot stands. `table_approach` reads `roboterarm_planning/standplatz.py`, so HomeMy has to be built on top of the arm's workspace as above. Without the package it stands 0.28 m from every table, refuses what is higher than 0.79 m, and says so in its log when it starts.

A launch file that sets these does not exist yet. It comes with the first drive of the real arm on HomeMy.

## Taking a Newer Arm

1. Choose a commit of the arm's `main` and read what changed in its `CURRENT_STATE.md`.
2. Change `version` in `roboterarm-robstride.repos`, run `build_arm.sh`, and run HomeMy's checks.
3. Update [arm integration](../../docs/knowledge/arm-integration.md) if an interface changed.

Way back: put the former commit in again and build.

## No Copies

Changes to the arm are made in its own repository, never here. `src/homemy_gripper` lived here until 2026-12-26. All 18 files were identical to those in the arm repository when it was removed, and two packages of one name do not build together.
