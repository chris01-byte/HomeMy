# PMU-Firmware (ESP32-S3, Platine Rev A3)

Stand 2026-12-18: **erster Baustein, nur am PC getestet.** Es gibt noch kein ESP-IDF-Projekt, keine Hardware-Ansteuerung und nichts, was Antriebe schaltet. Grundlagen: `../../contracts/hardware/pmu-can-interface.md` (Vertrag), `../../contracts/hardware/pmu-parameters.yaml` und `pmu-events.yaml` (Tabellen), `../../hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn).

## Aufbau

| Pfad | Inhalt |
|---|---|
| `components/pmu_core/` | plattformunabhängiger Kern in C11, ohne ESP-IDF: Einstellungen mit Grenzen und Regeln (`params`), Parameterzugriff über CAN (`param_service`), Byte-Belegung der Nachrichten und Lebenszeichen (`proto`), Ereignisse und Fehlerprotokoll (`events`), Umrechnung der Messwerte (`measure`), Schwellen in Stufen (`monitor`), Selbsthaltung, Herunterfahren und LED-Zustand (`lifecycle`), Freigabe und Stopp der Antriebe (`motion`), Zusammenspiel in einem Takt mit CAN-Empfang und -Versand (`app`) |
| `tools/gen_params.py` | erzeugt beim Bauen die C-Tabellen aus den Vertragstabellen; bricht ab, wenn die Vertragsprüfung einen Fehler findet |
| `test_host/` | Tests des Kerns am PC (mit Address- und Undefined-Behavior-Sanitizer, Warnungen als Fehler) |

Die Tabellen werden nicht von Hand in C übertragen. Die Prüfsumme der Tabelle (Parameter 0x0002) berechnen Generator und Vertragsprüfung mit derselben Funktion.

## Bauen und testen

Braucht CMake, einen C-Compiler und Python 3 mit PyYAML.

```bash
cmake -S test_host -B build/host
cmake --build build/host
ctest --test-dir build/host --output-on-failure
```

Stand: drei Testprogramme, 264 Prüfungen, 0 Fehler. `test_app` prüft ganze Abläufe gegen eine nachgebildete Platine (Akku, Motion-Bus mit Hochlauf und Entladung, Freigabe-Speicherstufe U27, Chopper, Fühler) und einen nachgebildeten Linux-PC auf CAN.

Hinweis zur Inbetriebnahme: Eine neue PMU hat noch keinen gespeicherten Einstellungssatz. Nach FW-04 bleiben die Antriebe gesperrt und die LED zeigt FAULT, bis der Satz einmal gespeichert wurde (Service-Seite: „Speichern“).

## Reihenfolge

1. Kern ohne Antriebe: Einstellungen und Parameterzugriff, Nachrichten, Lebenszeichen, Ereignisse und Protokoll, Messwerte, Schwellen in Stufen, Selbsthaltung, Herunterfahren, LED-Zustand (erledigt, nur am PC geprüft).
2. Freigabe der Antriebe: Ablauf nach FW-61 bis FW-66, Sperrgründe, geplanter und sofortiger Stopp, Ruhestromprüfung, Chopper-Bereitmeldung, Not-Halt-Schleife, Zusammenspiel in einem Takt (erledigt, nur am PC geprüft).
3. Laden und Ladezustand.
4. Firmware-Update über CAN.
5. Anbindung an ESP-IDF und die Platine; danach Linux-Dienst, simulierte PMU und Service-Seite.

Jeder Schritt wird zuerst am PC gegen den Vertrag getestet. Auf echter Hardware läuft nichts ohne Freigabe durch eine anwesende Person (AGENTS.md).
