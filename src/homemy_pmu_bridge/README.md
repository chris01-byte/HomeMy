# homemy_pmu_bridge – PMU in ROS 2

Stand 2026-12-19: **Entwurf, nur gegen die nachgebildete PMU getestet.** ROS 2 Jazzy (Ubuntu 24.04).

Verbindet die Robotersoftware mit dem PMU-Dienst `../homemy_pmu_service` über dessen lokale Schnittstelle. Der Knoten spricht nie selbst mit der PMU.

| | |
|---|---|
| Verantwortlich | Projektinhaber |
| Vertrag | `contracts/ros/pmu-linux.md` (Themen, Dienste, Lebenszeichen-Kette, Herunterfahren) |
| Simulation | nachgebildete PMU `firmware/pmu-esp32/sim` mit dem Dienst im Simulationsbetrieb |
| Wirkung auf echte Hardware | kann über `/pmu/motion_enable` die Antriebe freigeben lassen; die PMU prüft alle Bedingungen selbst. Am Roboter nur mit einer anwesenden Person (AGENTS.md). |

**Ein:** `/homemy/lifecycle/state` (Zustand des Roboters, mindestens 5-mal je Sekunde), `/homemy/motion_flags` (keine Bewegung, Arme abgelegt, Antriebe aus). Bleibt der Zustand 0,5 s aus, meldet der Knoten das weiter (`SILENT`): Bei freigegebenen Antrieben werden erst die Arme abgelegt, dann sperrt die PMU. Den Zustand liefert der Lebenszyklus-Manager `../homemy_boot_manager`; mit ihm läuft der Knoten mit `take_over_shutdown:=true`. Ohne Manager: Parameter `fixed_lifecycle_state:=SELF_TEST` (Antriebe bleiben gesperrt).

Meldet der Dienst, dass die PMU nur der Dummy ist, hört der Knoten außerdem auf `/homemy/drivebase/state_json`: Waren die Motoren ohne Strom, zählt das als Not-Halt ([Anleitung](../../docs/runbooks/pmu-dummy.md)). `/pmu/status` trägt dann `dummy` = `true`.

**Aus:** `/pmu/battery` (Spannung, Strom, Ladezustand), `/pmu/status` und `/diagnostics` (Zustand, Sperrgründe, Bitten an Linux wie „zur Ladestation“), `/pmu/events` (jede Meldung der PMU), `/homemy/safety/estop` (Not-Halt-Schleife an J22 offen, also gedrückt oder unterbrochen). Schweigt die PMU oder hängt ihr Dienst, schweigt auch diese Meldung nach 1 s, und die Bewegungsfreigabe schließt. `/pmu/status` enthält außerdem `estop_seq`, die Protokollnummer des letzten Not-Halts: Daran erkennt die Fahr-Software auch hinterher und nach Neustarts, ob einer dazwischenkam (`contracts/ros/pmu-linux.md`). Dienste: `/pmu/motion_enable`, `/pmu/motion_stop_planned`, `/pmu/motion_stop_now`, `/pmu/fault_acknowledge`, `/pmu/shutdown`; die Antwort enthält die Begründung der PMU, z. B. „abgelehnt: Einstellungssatz ungültig“.

## Bauen und starten

```bash
source /opt/ros/jazzy/setup.bash
```

```bash
colcon build --base-paths src/homemy_pmu_bridge
```

```bash
ros2 run homemy_pmu_bridge pmu_bridge --ros-args -p socket_path:=/run/homemy/pmu.sock -p fixed_lifecycle_state:=SELF_TEST
```

## Tests

```bash
cd src/homemy_pmu_bridge && python3 -m pytest -q test
```

Stand: 6 Tests, 0 Fehler (mit ROS 2 Jazzy und Python 3.12). `test_convert.py` prüft die Umrechnung ohne ROS; `test_bridge_with_sim.py` startet nachgebildete PMU, Dienst und Knoten und prüft über ROS: Akkuwerte, abgelehnte und angenommene Freigabe, Stopp, „Fehler“ beim Ausbleiben des Zustands. Ohne ROS oder Simulator werden die Kettentests übersprungen.

## Grenzen

- Eigene Nachrichtentypen (`homemy_interfaces`) fehlen noch; bis dahin Standardtypen.
- Bitten der PMU außer dem Herunterfahren (Arme ablegen, zur Ladestation, Last verringern) verarbeitet noch niemand.
- systemd-Vorlagen in `deployment/systemd` sind nicht installiert und nicht auf einem Roboter-Rechner geprüft.
