# Without an Order HomeMy Goes to Its Charging Station

Status: accepted (owner, 2027-01-01: "Ja, wenn er nichts zu tun hat, soll er an die Ladestation fahren. Das soll aber dann auch per App einstellbar sein.").

## Context

The power board asks for the station only when the battery is low: below 34.5 V or 20 %. A fetch order took up to 1042 s in the simulation and needs 40 to 200 Wh (calculated), 20 % are 126 Wh. A robot that waits somewhere in the home until then may not have enough left to finish the order that is running. It also uses 25 W or more while it waits.

## Decision

1. When it has nothing to do, HomeMy drives to its charging station by itself and waits there.
2. The app has a setting for it: on (default) or off. With "off" it stays where its last order ended, and only the request of the power board sends it to the station.
3. The request of the power board ("zur Ladestation") holds with either setting. Its stages do not change.

Not decided: how long it waits before it leaves (proposed: 2 min after the last order, for it often gets the next one right away), and whether it goes there with something in its hand.

## Evidence

Calculated only. At the station the computer runs from the power supply of the station, so waiting there costs the battery nothing (`hardware/charging-station/README.md`).

## Impact

- `src/homemy_mission`: the drive without an order. It carries no authority beyond that of any other drive: after an emergency stop it waits for an order by a person ([2026-12-24](2026-12-24-after-an-emergency-stop.md)).
- `contracts/api` and `ios/HomeMy`: the setting.
- `src/homemy_docking`: the last metre and the way back.

## Validation

None. Nothing is built.

## Risks and Rollback

- HomeMy moves without anybody having asked for it just then. Everything that protects people on every other drive protects them here; the power board blinks for 2 s before the wheels get power.
- Rollback: the setting "off".
