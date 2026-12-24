# Driving by Hand Has No Collision Protection

Status: accepted, owner decision of 2026-12-23. Tested in simulation, never run on the robot.

## Context

The motion gate also watched the small LiDAR while a person drove with the controller. Asked whether the Unitree L2 should brake there as well, the owner decided the opposite: when HomeMy is driven with the controller or with the app, all collision protection is off.

## Decision

- **By hand** means mapping mode. It is the only mode in which a person steers. Steering from the app does not exist yet; once it does, the same rule holds.
- **Off:** the reactive protection of the motion gate, and with it the need for a fresh LiDAR scan. The L2 has never been in this path.
- **Stays:** the emergency stop, the lifecycle state, mapping mode must be switched on, letting go or missing controller messages stop the robot within 0.25 s, and at most 0.20 m/s and 0.70 rad/s.
- **A mission keeps all its protection**, also when it was started in the app ("drive to the kitchen"): there the robot steers itself.

Switch: `protect_manual_driving: false` in `src/homemy_motion_gate/config/motion_gate.yaml`. Without the file the protection is on. The gate reports `protected` in its status.

## Evidence

`test_gate_core.py` and `test_motion_gate_node.py`: by hand the robot drives at a wall and without a scan; emergency stop, lifecycle, speed limit, and a silent controller still stop it; a mission stops at the same wall.

## Impact

Safety: relaxes `contracts/ros/motion-gate.md`, `contracts/hardware/manual-drive.md`, and `contracts/hardware/obstacle-protection.md`. HomeMy weighs 30 to 40 kg, and its arms stand out 31 cm to each side. By hand it pushes against furniture and people if it is driven there. The app says so where it explains mapping.

Commissioning: as delivered the LiDAR is locked (`alignment_confirmed: false`), and the gate stayed shut for lack of a scan. By hand it opens now, so only the locks of the drive (`dry_run`, `allow_rs485`) keep the wheels still. The bring-up runbook had asked to drive at an obstacle by hand and watch the robot stop; it would not have stopped. That check is now made with the first mission.

## Risks and Rollback

- **A silent loss of the radio link weighs more now.** On 2026-11-19 the owner accepted that the robot keeps driving when the link breaks while a direction is held, until Linux removes the controller. One reason was that the obstacle protection remains. It does not any more. How long that lasts is measured in step M2 with raised wheels. A watchdog that closes this gap was built and is in the history (commit `b372d69`); whether to bring it back is open.
- Rollback: `protect_manual_driving: true`.
