# PMU-Firmware (ESP32-S3, Platine Rev A3)

Stand 2026-12-19: **erster Baustein, nur am PC getestet.** Es gibt noch kein ESP-IDF-Projekt, keine Hardware-Ansteuerung und nichts, was Antriebe schaltet. Grundlagen: `../../contracts/hardware/pmu-can-interface.md` (Vertrag), `../../contracts/hardware/pmu-parameters.yaml` und `pmu-events.yaml` (Tabellen), `../../hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn).

## Aufbau

| Pfad | Inhalt |
|---|---|
| `components/pmu_core/` | plattformunabhängiger Kern in C11, ohne ESP-IDF: Einstellungen mit Grenzen und Regeln (`params`), Parameterzugriff über CAN (`param_service`), Byte-Belegung der Nachrichten und Lebenszeichen (`proto`), Ereignisse und Fehlerprotokoll (`events`), Umrechnung der Messwerte (`measure`), Schwellen in Stufen (`monitor`), Selbsthaltung, Herunterfahren und LED-Zustand (`lifecycle`), Freigabe und Stopp der Antriebe (`motion`), Datenschreiber mit Aufzeichnungen und Verlauf (`recorder`), Laden und Ladezustand (`battery`), Übertragung großer Nachrichten (`isotp`), Firmware-Update über CAN mit Prüfsumme (`update`, `sha256`), Zusammenspiel in einem Takt mit CAN-Empfang und -Versand (`app`) |
| `tools/gen_params.py` | erzeugt beim Bauen die C-Tabellen aus den Vertragstabellen; bricht ab, wenn die Vertragsprüfung einen Fehler findet |
| `test_host/` | Tests des Kerns am PC (mit Address- und Undefined-Behavior-Sanitizer, Warnungen als Fehler) |
| `sim/` | nachgebildete PMU: derselbe Kern mit einer Platinennachbildung, CAN als UDP auf dem eigenen Rechner; Gegenstelle ist der Dienst `../../src/homemy_pmu_service` mit der Service-Seite |

Die Tabellen werden nicht von Hand in C übertragen. Die Prüfsumme der Tabelle (Parameter 0x0002) berechnen Generator und Vertragsprüfung mit derselben Funktion.

## Bauen und testen

Braucht CMake, einen C-Compiler und Python 3 mit PyYAML.

```bash
cmake -S test_host -B build/host
cmake --build build/host
ctest --test-dir build/host --output-on-failure
```

Stand: sechs Testprogramme, 466 Prüfungen, 0 Fehler. `test_app` prüft ganze Abläufe gegen eine nachgebildete Platine (Akku, Motion-Bus mit Hochlauf und Entladung, Freigabe-Speicherstufe U27, Chopper, Fühler) und einen nachgebildeten Linux-PC auf CAN.

Nachgebildete PMU (Linux oder macOS):

```bash
cmake -S sim -B build/sim
cmake --build build/sim
build/sim/pmu_sim
```

Sie empfängt CAN auf UDP 47010, sendet an 47011 und nimmt Steuerbefehle auf 47012 an (`battery 38.5`, `current 12`, `temp 65`, `permit 0`, `chopper 0`, `stuck 1`, `charger 2`, `hall 0`, `fault motion_flt 1`, `button`, `status`). Ein Update über CAN landet in `ota.bin`; nach dem Neustart läuft die Simulation mit der neuen Version, bis sie bestätigt oder zurückgenommen wird (`contracts/hardware/pmu-update.md`). Der Flash liegt als Dateien in `~/.local/state/homemy-pmu-sim` (`--state DIR` für einen anderen Ort). Gibt die PMU die Selbsthaltung frei, ist sie „aus“; `button` schaltet wieder ein.

Hinweis zur Inbetriebnahme: Eine neue PMU hat noch keinen gespeicherten Einstellungssatz. Nach FW-04 bleiben die Antriebe gesperrt und die LED zeigt FAULT, bis der Satz einmal gespeichert wurde (Service-Seite: „Speichern“).

## Speicher des ESP32-S3-WROOM-1-N8 (Plan)

8 MiB Flash, kein PSRAM. Geplante Aufteilung des Flash:

| Bereich | Größe | Inhalt |
|---|---|---|
| Bootloader, Partitionstabelle, nvs, otadata | etwa 100 KiB | ESP-IDF |
| ota_0, ota_1 | je 2 MiB | Firmware und Platz für das Update über CAN |
| params | 8 KiB | gespeicherter Einstellungssatz |
| eventlog | 64 KiB | Ereignisprotokoll, 2048 Einträge |
| recordings | 1 MiB | 16 Aufzeichnungen zu je 64 KiB |
| trend | 1 MiB | Verlauf, 32 768 Einträge |
| battery | 8 KiB | Zählerstand des Ladezustands, 256 Einträge (`contracts/hardware/pmu-battery.md`) |
| frei | etwa 1,8 MiB | Reserve |

RAM: Der Datenschreiber braucht 52,8 KB für seine beiden Ringpuffer; `pmu_app_t` wird deshalb statisch angelegt. Abnutzung: Der Verlauf beschreibt jeden Flash-Sektor bei 10 s Abstand etwa alle vier Tage Betrieb neu; bei 100 000 Löschzyklen je Sektor ist das kein Grenzwert.

## Reihenfolge

1. Kern ohne Antriebe: Einstellungen und Parameterzugriff, Nachrichten, Lebenszeichen, Ereignisse und Protokoll, Messwerte, Schwellen in Stufen, Selbsthaltung, Herunterfahren, LED-Zustand (erledigt, nur am PC geprüft).
2. Freigabe der Antriebe: Ablauf nach FW-61 bis FW-66, Sperrgründe, geplanter und sofortiger Stopp, Ruhestromprüfung, Chopper-Bereitmeldung, Not-Halt-Schleife, Zusammenspiel in einem Takt (erledigt, nur am PC geprüft).
3. Laden und Ladezustand: Ladeerkennung, Prüfung des Hall-Sensors, Ladezustand durch Mitzählen, Messung der Kapazität, Zählerstand im Flash (erledigt, nur am PC geprüft).
4. Firmware-Update über CAN: ISO-TP, Übertragung mit Prüfsumme, Neustart, Bestätigung und Rücknahme; dazu Lesen von Parametertabelle und Ereignisprotokoll (erledigt, nur am PC geprüft). Offen: Auslesen der Aufzeichnungen (0x04–0x07).
5. Anbindung an ESP-IDF und die Platine.

Nachgebildete PMU, Linux-Dienst und Service-Seite sind vorgezogen (2026-12-19), damit Einstellungen und Abläufe ohne Platine ausprobiert werden können.

Jeder Schritt wird zuerst am PC gegen den Vertrag getestet. Auf echter Hardware läuft nichts ohne Freigabe durch eine anwesende Person (AGENTS.md).
