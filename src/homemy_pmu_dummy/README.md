# homemy_pmu_dummy – PMU-Dummy

Stand 2026-12-29: **in der Simulation geprüft, noch nie am Roboter.** ROS 2 Jazzy (Ubuntu 24.04).

Vertritt die PMU auf einem Roboter, der noch keine hat: die Firmware der PMU als Programm auf dem Roboterrechner, dazu mit einem Befehl alles, was mit ihr spricht. Er schaltet nichts und misst nichts. Bedienung, Grenzen und Voraussetzungen: [Anleitung](../../docs/runbooks/pmu-dummy.md).

```bash
ros2 launch homemy_pmu_dummy pmu_dummy.launch.py
```

| Angabe | Vorgabe | Wofür |
|---|---|---|
| `http` | `127.0.0.1:8080` | Adresse der Bedienseite |
| `poweroff` | `false` | `true`: Der Rechner geht wirklich aus, wenn der Dummy darum bittet. Die Motoren behalten dann ihren Strom |
| `state` | `~/.local/state/homemy-pmu-dummy` | Einstellungen, Protokoll, Fehler |
| `password_file` | `~/.config/homemy/pmu-service.pw` | Passwort der Bedienseite |
| `port` | `47010` | erster von drei UDP-Ports auf diesem Rechner |

| | |
|---|---|
| Verantwortlich | Projektinhaber |
| Vertrag | `contracts/ros/pmu-linux.md`, Abschnitt „The Dummy on a Robot Without a PMU“ |
| Quellen | `firmware/pmu-esp32/sim` (Firmware-Kern mit nachgebildeter Platine), hier nur gebaut |
| Rückfallweg | nicht starten, und HomeMY ohne `use_lifecycle_bridge:=false` |

## Tests

```bash
colcon test --packages-select homemy_pmu_dummy
```

Sechs Tests mit dem echten Fahrtreiber, der echten Bewegungsfreigabe und nachgebildeten Motoren: Not-Halt im Fahren und im Stand, Absturz jedes der vier Programme, leerer Akku.
