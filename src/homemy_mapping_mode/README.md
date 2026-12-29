# homemy_mapping_mode

Schaltet den Kartiermodus von HomeMy und das Fahren von Hand ohne neue Karte. Die App schaltet beides ein und aus, der Roboter beendet es bei Fehler, beim Ausschalten oder nach einer Zeit, in der niemand etwas drückt, von selbst. Die Regeln stehen in [`contracts/api/app-bridge.md`](../../contracts/api/app-bridge.md).

Der Knoten bewegt nichts. Er sendet keinen Fahrbefehl und öffnet keinen Antrieb. Er meldet nur, ob jemand von Hand fahren darf und ob dabei eine neue Karte entsteht. Dass „aus“ zu Stillstand führt, ist Aufgabe der Bewegungsfreigabe (`src/homemy_motion_gate`).

„Controller verbunden“ heißt: In den letzten 0,5 s kam eine `/joy`-Nachricht, und der Controller selbst ist zu hören (`/homemy/controller/link`, siehe `contracts/hardware/manual-drive.md`). Nach einem stillen Funkabriss wiederholt der Joystick-Treiber die letzte Taste noch bis zu 20 s lang; das zählt weder als Verbindung noch als Eingabe.

## slam_toolbox

Ob slam_toolbox misst, entscheidet der Lokalisierungs-Manager in `homemy_navigation` anhand von `/homemy/mapping_mode/new_map`: Jede Kartierfahrt beginnt eine neue Karte, außerhalb des Kartiermodus ist slam_toolbox angehalten oder abgeschaltet. Wer nur von Hand fährt, ändert an Karte und Ortung nichts, und HomeMY nimmt danach sofort wieder Aufträge an.

## Schnittstellen

| Richtung | Topic | Typ | Zweck |
| --- | --- | --- | --- |
| Eingang | `/homemy/mapping_mode/command_json` | `std_msgs/String` | `enable` (neue Karte), `drive` (Karte bleibt), `disable`, `stop` aus der App |
| Eingang | `/joy` | `sensor_msgs/Joy` | Controller: Eingabe |
| Eingang | `/homemy/controller/link` | `std_msgs/Bool` | Controller ist zu hören |
| Eingang | `/homemy/cmd_vel/app_pad` | `geometry_msgs/Twist` | jemand drückt das Steuerkreuz in der App |
| Eingang | `/homemy/motion_gate/status_json` | `std_msgs/String` | warum der Roboter steht; daraus wird der Hinweis in der App |
| Eingang | `/homemy/lifecycle/state` | `std_msgs/String` | Zustand des Roboters, z. B. `READY` |
| Ausgang | `/homemy/mapping_mode/status_json` | `std_msgs/String` | Status für die App, latched, alle 0,5 s und bei jeder Änderung |
| Ausgang | `/homemy/mapping_mode/active` | `std_msgs/Bool` | jemand darf von Hand fahren, mit oder ohne neue Karte; für Bewegungsfreigabe und Aufträge |
| Ausgang | `/homemy/mapping_mode/new_map` | `std_msgs/Bool` | dabei entsteht eine neue Karte; für die Ortung |

## Regeln

Sie gelten für den Kartiermodus und für das Fahren von Hand gleich.

- Nach jedem Start ist beides aus.
- Vom einen ins andere geht es nur über „aus“. So wirft kein Knopf eine begonnene Karte weg.
- Einschalten geht nur, wenn der Roboter `READY` oder `READY_LIMITED` meldet. Fehlt die Meldung oder ist sie älter als 3 s, gilt der Roboter als nicht bereit.
- `FAULT` oder `SHUTTING_DOWN` beenden einen aktiven Kartiermodus sofort.
- `stop` wird in jedem Zustand angenommen und darf beliebig oft wiederholt werden.
- Nach 300 s, in denen niemand etwas drückt, endet der Kartiermodus von selbst. Jede Eingabe am Steuerkreuz des Controllers oder der App, an einem Stick oder einer Taste setzt die Zeit zurück.
- Ein getrennter Controller beendet den Kartiermodus nicht, die Zeit läuft aber weiter.
- Ein Verbindungsabbruch der App beendet nichts. Wer mit ihrem Steuerkreuz fährt, bleibt stehen (`homemy_manual_drive`).

## Annahmen, die am Roboter zu prüfen sind

- **Controller-Erkennung:** Der Controller gilt als verbunden, solange `/joy` höchstens 0,5 s alt und er selbst zu hören ist. Das setzt voraus, dass `joy_node` den Zustand bei verbundenem Controller fortlaufend sendet (`autorepeat_rate`). Am HomeMy-Rechner mit dem DualShock prüfen.
- **Lebenszyklus:** Den Lebenszyklus-Manager gibt es noch nicht. Er muss seinen Zustand latched und mindestens alle 3 s senden. In der Simulation übernimmt das `homemy_simulation`.

## Parameter

Stehen in `config/homemy_mapping_mode.yaml`. Die wichtigsten: `auto_end_timeout_s` (300), `controller_timeout_s` (0,5), `controller_deadzone` (0,2), `lifecycle_timeout_s` (3).

## Tests

```bash
colcon test --base-paths src --packages-select homemy_mapping_mode
```

- `test/test_mapping_mode_core.py`: die reine Logik ohne ROS. Ein Hilfsprüfer bildet die Gültigkeitsprüfung der App nach.
- `test/test_mapping_mode_node.py`: der echte Knoten mit ROS 2 (Topics, QoS, Zeiten).
- Den Weg über die Brücke prüft der Ende-zu-Ende-Test in `homemy_bringup`.
