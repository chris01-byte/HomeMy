# HomeMy Stays Switched On While It Charges

Status: accepted (owner, 2027-01-01: "Ja, er soll eingeschaltet bleiben, damit er danach wieder selbst losfahren kann. Das soll aber per App umgeschaltet werden können, sodass man bestimmen kann, ob er aus- oder anbleiben soll.").

## Context

The robot charges at a contact station by itself ([2026-12-06](2026-12-06-autonomous-charging-and-charge-detection.md)). Open was whether it stays switched on there. A robot that is off cannot leave by itself, and the app cannot wake it: the power board switches on only when somebody presses the button (`contracts/hardware/customer-power-on.md`).

## Decision

1. HomeMy stays switched on while it charges, so that it can leave by itself afterwards.
2. The app has a setting for it: on (default) or off while charging. With "off" the robot docks, shuts down as usual, the station finishes charging alone, and it stays off until somebody presses the button.
3. The station stands at a wall with about 1.5 m of depth and 0.9 m of width kept free in front of it.

Not selected: always off while charging. Not decided: to switch on again by itself after charging; that would need a decision of its own, because no power recovery causes an automatic restart today.

## Evidence

Calculated, not measured (`hardware/charging-station/rechnung/laden.py`): a computer that runs from the battery at the station uses it up again and again, 0.6 to 1.6 full cycles per day just from waiting. The proposed station therefore supplies the computer from a power supply of its own, and the battery is only charged.

## Impact

- `hardware/charging-station`: concept with a second power supply, proposed to the owner on 2027-01-01.
- Setting in the app: `contracts/api` and `ios/HomeMy`. Order during charging: `src/homemy_mission` with `src/homemy_docking`.
- The power board needs no change for it. "Off" is the normal controlled shutdown (`/pmu/shutdown`).
- About 270 to 540 kWh of electricity per year if it is always on with 25 to 50 W (calculated).

## Validation

None. Nothing is built.

## Risks and Rollback

- Charging with the robot switched on needs the station's own supply or the supplier's word that the battery may be charged and discharged at once. Until then it is charged as before: at the battery, robot switched off.
- Rollback: default of the setting to "off".
