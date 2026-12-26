# homemy_boot_manager – Lebenszyklus-Manager

Stand 2026-12-24: **Entwurf, nur gegen die nachgebildete PMU getestet.** ROS 2 Jazzy.

Das Paket enthält zwei Programme. Es darf immer nur eines davon melden:

| Programm | Wann |
|---|---|
| `boot_manager` | mit PMU, echt oder nachgebildet |
| `lifecycle_bridge` | ohne PMU: in der Simulation und am Laborroboter |

## `boot_manager`

Entscheidet als einzige Stelle, in welchem Zustand der Roboter ist: startet, Selbsttest, bereit, eingeschränkt bereit, in Betrieb, Fehler, fährt herunter (`contracts/ros/system-lifecycle.md`). Die PMU zeigt den Zustand mit dem LED-Streifen und lässt Antriebe nur in „bereit“, „eingeschränkt bereit“ und „in Betrieb“ zu.

| | |
|---|---|
| Verantwortlich | Projektinhaber |
| Vertrag | `contracts/ros/lifecycle-manager.md`; Empfänger des Zustands: `contracts/ros/motion-gate.md` |
| Simulation | nachgebildete PMU mit Dienst und `pmu_bridge` (Kettentest) |
| Wirkung auf echte Hardware | meldet „bereit“ und „in Betrieb“ an die PMU und schaltet den Rechner beim Herunterfahren aus. Er gibt nie selbst Antriebe frei. |

**Wie er entscheidet:** Pflichtprüfungen sind die PMU (ihre eigene Fehlermeldung, nicht die LED-Farbe) und die Namen in `mandatory_diagnostics` aus `/diagnostics`. Erst wenn alle 2 s lang stimmen, wird der Roboter „bereit“; fehlt eine freiwillige Prüfung (`optional_diagnostics`, z. B. der Fernrechner), „eingeschränkt bereit“. Fällt eine Pflichtprüfung aus, „Fehler“; ein laufender Auftrag wird abgebrochen und nicht von selbst fortgesetzt. Nach dem Beheben geht es immer erst wieder durch den Selbsttest.

**Herunterfahren** (Taster, PMU-Bitte oder `/homemy/shutdown`): Zustand „fährt herunter“, keine neuen Aufträge, Antriebe geordnet stoppen, warten bis gesperrt (die PMU sperrt nach spätestens 20 s, sonst Fehler nach 32 s) und der Motion-Bus leer ist (höchstens 2 s), dann `systemctl poweroff`. Am Ende meldet der Rechner der PMU „Linux ist aus“.

**Fehlerprotokoll:** Jeder Fehler bekommt Code (E-SYS-001, E-SYS-002, E-SAFE-002, E-PWR-xxxx), Schwere, Teil, Text, empfohlene Handlung, Zeit und Version; auf `/homemy/faults` und in `/var/lib/homemy/faults.jsonl`.

**Lebenszeichen:** Bleibt der Zustand 0,5 s aus, bricht der Roboter ab, was er tut: Er legt die Arme ab, dann sperrt die PMU die Antriebe. Deshalb hängen die Zeitgeber nicht an der Uhrzeit, die ein Rechner nach dem Start auch zurückstellt, und das Fehlerprotokoll schreibt ein eigener Faden. Eine Protokolldatei von ROS gibt es für diese Knoten nicht: Ihr Schreiben hielte bei beschäftigter Platte das ganze Programm an. Die Meldungen stehen im Journal von systemd.

## Bauen und starten

```bash
source /opt/ros/jazzy/setup.bash
```

```bash
colcon build --base-paths src/homemy_boot_manager src/homemy_pmu_bridge
```

```bash
ros2 run homemy_boot_manager boot_manager --ros-args -p fault_log_path:=/var/lib/homemy/faults.jsonl
```

`pmu_bridge` dazu mit `take_over_shutdown:=true` und ohne `fixed_lifecycle_state` starten (Vorlagen: `deployment/systemd`).

## Tests

```bash
cd src/homemy_boot_manager && python3 -m pytest -q test
```

Stand: 24 Tests, 0 Fehler. `test_core.py` prüft alle Übergänge mit einer nachgebildeten Uhr, ohne ROS. `test_chain.py` startet nachgebildete PMU, PMU-Dienst, `pmu_bridge` und den Manager: neue PMU besteht den Selbsttest nicht, Inbetriebnahme, Rückkehr über den Selbsttest zu „bereit“ ohne freigegebene Antriebe, „in Betrieb“, Tastendruck → Herunterfahren; Arme liegen, bevor etwas sperrt; und die Bewegungsfreigabe (`homemy_motion_gate`) hört Zustand und Not-Halt dieser Kette und schließt, wenn die PMU oder ihr Dienst verstummt, auch wenn der Ersatz daneben läuft. Uhrzeit und Festplatte dürfen das Lebenszeichen nicht aufhalten: je ein Test mit stehender Uhr und mit hängender Platte. Ein Test beendet `pmu_bridge` und danach den Manager hart, während die Antriebe freigegeben sind. `test_lifecycle_bridge.py` prüft den Ersatz ohne PMU und dass er neben der echten Quelle schweigt.

## `lifecycle_bridge`: Ersatz ohne PMU

Entscheidung des Projektinhabers vom 19.11.2026. Der Knoten meldet zwei feste Werte, auf die der Rest der Software wartet:

| Topic | Wert | Wer wartet darauf |
| --- | --- | --- |
| `/homemy/lifecycle/state` | `READY` | Kartiermodus, Bewegungsfreigabe, Auftragssteuerung |
| `/homemy/safety/estop` | `false`, also „Not-Halt nicht gedrückt“ | Bewegungsfreigabe |

Er prüft nichts: kein Selbsttest, keine Batterie, keine Hardware. Ohne PMU bekommt die Software auch kein Not-Halt-Signal. **Den Prototyp sichert ein externer, hardwareseitig eingebauter Not-Halt-Schalter** (Entscheidung des Projektinhabers vom 20.11.2026). Er wirkt ohne Software; die Software liest ihn nicht.

Fällt die Überbrückung aus, schließt die Bewegungsfreigabe von selbst, weil beide Werte veralten.

Von Hand lässt sich alles sperren oder ein Fehler nachstellen:

```bash
ros2 param set /lifecycle_bridge state FAULT
```

```bash
ros2 param set /lifecycle_bridge estop_pressed true
```

Derselbe Knoten läuft in der Simulation und später am Laborroboter:

```bash
ros2 launch homemy_boot_manager lifecycle_bridge.launch.py
```

**Neben der echten Quelle schweigt er.** `robot.launch.py` startet ihn immer mit. Er hört deshalb nach dem Start erst 0,5 s hin. Sobald ein anderer Knoten einen der beiden Werte sendet, meldet er einen Fehler im Protokoll und schweigt, bis er neu gestartet wird. Er kommt auch dann nicht zurück, wenn die PMU-Kette ausfällt: Dann weiß niemand, ob der Not-Halt gedrückt ist, und die Bewegungsfreigabe muss schließen. Gemessen am 24.12.2026 ohne diese Regel: Bei gedrücktem Not-Halt meldeten 25 von 50 Nachrichten „nicht gedrückt“. Auch `ros2 topic pub` auf einem der beiden Topics bringt ihn zum Schweigen; zum Nachstellen dienen die zwei Befehle oben.

Sobald die PMU den Zustand und das Not-Halt-Signal liefert, entfällt die Überbrückung. Wird sie aus dem Start entfernt, ohne dass ein Ersatz läuft, bleibt die Bewegungsfreigabe geschlossen.

## Grenzen

- Außer der PMU gibt es noch keine Pflichtdienste; die Liste wird mit jedem neuen Teil (Fahrwerk, LiDAR, Hinderniserkennung) ergänzt.
- Eine Auftragssteuerung, die `/homemy/operation` nutzt und auf „zur Ladestation“ reagiert, fehlt noch.
- Nicht auf einem Roboter-Rechner und nicht mit systemd geprüft.
