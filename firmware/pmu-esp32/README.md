# PMU-Firmware (ESP32-S3, Platine Rev A5)

**Nur für die Platine Rev A5** (A4 mit einem eigenen Schalter für Räder und Lift). Auf einer A4 gibt sie nichts frei, weil dort die Spannung für Räder und Lift fehlt; für A4 gilt der Stand bis Commit `80bd2f6`, für A3 der vor dem 2026-12-23 (`03ace43`). Die Firmware meldet ihre Platine als Parameter `hardware_revision`.

Stand 2026-12-27: **Kern am PC und mit der nachgebildeten PMU getestet; ESP32-Anbindung gebaut (ESP-IDF v5.5.7, ohne Warnungen) und im Emulator geprüft, aber noch nie auf der Platine gelaufen.** Vor dem ersten Aufspielen: Abschnitt „Auf die Platine“. Grundlagen: `../../contracts/hardware/pmu-behavior.md` (Verhalten: Freigabe, Stopps, Schalterprüfungen, Ausfälle), `pmu-can-interface.md` (Nachrichten), `pmu-parameters.yaml` und `pmu-events.yaml` (Tabellen), `../../hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn) und `FIRMWARE_PLATINENDATEN.md`.

## Aufbau

| Pfad | Inhalt |
|---|---|
| `components/pmu_core/` | plattformunabhängiger Kern in C11, ohne ESP-IDF: Einstellungen mit Grenzen und Regeln (`params`), Parameterzugriff über CAN (`param_service`), Byte-Belegung der Nachrichten und Lebenszeichen (`proto`), Ereignisse und Fehlerprotokoll (`events`), Umrechnung der Messwerte (`measure`), Messtreiber des INA228 mit Fehlerbehandlung (`ina228`), Schwellen in Stufen und Gegenprüfung der Messwerte (`monitor`), Akkustrom gegen den Zustand der Antriebe (`currents`), Selbsthaltung, Herunterfahren, Prüfung des Hauptschalters und LED-Zustand (`lifecycle`), Freigabe und Stopp der Antriebe mit Prüfung des Motion-Schalters (`motion`), der eigene Schalter für Räder und Lift (`drive`), Datenschreiber mit Aufzeichnungen und Verlauf (`recorder`), Laden und Ladezustand (`battery`), Übertragung großer Nachrichten (`isotp`), Firmware-Update über CAN mit Prüfsumme (`update`, `sha256`), Zusammenspiel in einem Takt mit CAN-Empfang und -Versand (`app`) |
| `main/` | Anbindung an den ESP32-S3 (ESP-IDF): Pins, ADC, Buszugriff auf den INA228, Stromüberwachung alle 0,2 ms und Flanken der Fehlerleitungen (`board`), CAN über TWAI (`can`), LED-Streifen über RMT (`led`), Flash-Bereiche und Update über CAN (`storage`), Neustartgrund und Absturzpfad (`restart`), Aufgaben und Takt (`main`); `qemu_check.c` nur für den Emulator |
| `CMakeLists.txt`, `sdkconfig.defaults`, `partitions.csv` | ESP-IDF-Projekt: Version (`PROJECT_VER`), Einstellungen (Rücknahme durch den Bootloader, 1-ms-Takt, Funk aus, USB-JTAG aus), Flash-Aufteilung |
| `tools/alles_pruefen.sh` | führt alle Prüfungen ohne Platine aus, unabhängige Teile gleichzeitig; läuft nach jeder Änderung auch auf GitHub („PMU checks“) |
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

Alles auf einmal, unabhängige Teile gleichzeitig (Vertragstabellen, Kern, nachgebildete PMU mit Linux-Dienst; mit `esp` auch ESP32-Programm und Emulator):

```bash
tools/alles_pruefen.sh esp
```

Stand: sieben Testprogramme, 0 Fehler. `test_app` prüft ganze Abläufe gegen eine nachgebildete Platine (Akku, Haupt- und Motion-Schalter mit einstellbaren Defekten, Motion-Bus mit Hochlauf und Entladung, Freigabespeicher U27 mit Watchdog, Chopper, Fühler) und einen nachgebildeten Linux-PC auf CAN. `test_app 300` lässt dieselbe Firmware 300 Minuten lang mit zufälligen Befehlen, Abstürzen und Schalterfehlern laufen und prüft in jedem Takt von außen, was nie passieren darf; in `ctest` läuft das mit 100 Minuten.

Nachgebildete PMU (Linux oder macOS):

```bash
cmake -S sim -B build/sim
cmake --build build/sim
build/sim/pmu_sim
```

Sie empfängt CAN auf UDP 47010, sendet an 47011 und nimmt Steuerbefehle auf 47012 an (`battery 38.5`, `current 12`, `short 60`, `temp 65`, `permit 0`, `chopper 0`, `stuck 1`, `drive_stuck 1`, `drive_short 1`, `charger 2`, `hall 0`, `fault motion_flt 1`, `button`, `status`). Ein Update über CAN landet in `ota.bin`; nach dem Neustart läuft die Simulation mit der neuen Version, bis sie bestätigt oder zurückgenommen wird (`contracts/hardware/pmu-update.md`). Der Flash liegt als Dateien in `~/.local/state/homemy-pmu-sim` (`--state DIR` für einen anderen Ort). Gibt die PMU die Selbsthaltung frei, ist sie „aus“; `button` schaltet wieder ein.

Hinweis zur Inbetriebnahme: Eine neue PMU hat noch keinen gespeicherten Einstellungssatz. Nach FW-04 bleiben die Antriebe gesperrt und die LED zeigt FAULT, bis der Satz einmal gespeichert wurde (Service-Seite: „Speichern“).

## ESP32 bauen

Braucht ESP-IDF v5.5 (getestet mit v5.5.7) mit den Werkzeugen für den ESP32-S3.

```bash
. $IDF_PATH/export.sh
idf.py -B build/esp32 build
```

Ergebnis: `build/esp32/pmu_esp32.bin` (etwa 365 KB, 83 % des Programmbereichs frei). Die Tabellen entstehen beim Konfigurieren aus den Vertragstabellen. `sdkconfig` liegt im Build-Verzeichnis und wird nicht eingecheckt.

Aufgaben auf dem ESP32: `pmu_ctl` (Kern 1) nimmt jede Millisekunde höchstens acht CAN-Rahmen an (Lebenszeichen und Befehle zuerst) und führt alle 10 ms Eingänge, Messung, `pmu_app_step` und Ausgänge aus; nur diese Aufgabe ruft den Kern auf, außer den beiden Flash-Aufträgen in `pmu_flash` (Kern 0: Update, Aufzeichnungen, Protokolle im Hintergrund). `pmu_can_rx` empfängt, `pmu_led` zeichnet die Muster aus `contracts/ros/system-lifecycle.md` und zeigt „Fehler“, wenn `pmu_ctl` länger als 1 s nichts liefert. Zwei Interrupts laufen aus dem internen Speicher, auch während eines Flash-Zugriffs: Der eine misst in der Einschaltrampe den Motion-Strom und ohne Chopper den Motion-Bus alle 0,2 ms und schließt das Gate selbst, der andere hält kurze Fehlermeldungen fest. Der Task-Watchdog (2 s) startet den ESP32 neu, wenn `pmu_ctl` hängt; der Hardware-Watchdog TPS3431 wird nur aus `pmu_ctl` bedient (FW-20).

Emulator (Espressif QEMU, ohne ADC, CAN und LED): `idf.py -B build/qemu -DPMU_QEMU=1 build`, dann `idf.py -B build/qemu merge-bin -o flash.bin --fill-flash-size 8MB` und mit `qemu-system-xtensa -machine esp32s3` starten. Stand: `QEMU CHECK PASS` – Parameterkopien (auch mit beschädigter neuester Kopie), Ringspeicher über den Umlauf, Aufzeichnungsplatz, ungültiges Programm abgelehnt, Takt läuft, Neustart mit Selbsthaltung, Einstellungen und Protokoll danach erhalten, absichtlicher Absturz mit Neustartgrund und Zähler. Nicht im Emulator prüfbar: Pegel der Ausgänge nach einem Absturz, Task-Watchdog, Messung und Interrupts; Abschluss eines Updates, Neustart hinein und Rücknahme (der Emulator stürzt beim Prüfen eines Programms ab).

## Auf die Platine

Noch nicht geschehen. Schritt für Schritt: `../../hardware/power-management-unit/rev-a4-layout-280x260/PRUEFSTAND_ANLEITUNG.md`, für den Schalter von Rädern und Lift mit dem Zusatz unter `rev-a5-layout-280x260/`. Kurz: erstes Aufspielen nur in der Werkstatt über J21 (UART0, IO43/IO44, Boot über `ESP_BOOT_N`), Roboter aus, ESP32 über externe 5 V an J11 versorgt (FW-81). Danach nach `../../hardware/power-management-unit/verification-plan.md` zuerst ohne Akku und ohne Motoren: Pegel der Ausgänge, INA228 und ADC gegen Messgerät, CAN mit dem Linux-PC, LED-Muster, Selbsthaltung über `PMU_RESTART`. Antriebe erst mit Freigabe einer anwesenden Person (AGENTS.md).

Annahmen, die am Prüfstand zu bestätigen sind: LED-Streifen WS2812B oder SK6812 mit drei Farben (GRB), höchstens 20 mA je Farbe (danach dimmt `pmu/led.h` auf rund 1 A); Pegel und Zeiten der Eingänge wie im Stromlaufplan; Startzeit (der Kern durchsucht beim Start Ereignisprotokoll und Verlauf, im Emulator rund 1 s, `ESP_MAIN_HOLD` ist vorher schon gesetzt); Flash-Löschungen halten beide Prozessorkerne an (Sektor typisch 70 ms, höchstens 500 ms), deshalb 25 ms Pause nach jedem Sektor.

**Prüffassung** (`idf.py -B build/bench -DPMU_BENCH=1 -DPROJECT_VER=0.99.0 build`): dieselbe Firmware, zusätzlich lösen einzelne Tasten an J21 einen Absturz (`c`), einen Neustart (`r`) oder eine hängende Regelaufgabe (`h`) aus. Damit lässt sich messen, ob das Motion-Gate dann schließt. Im Emulator erprobt sind `c` und `r`. Nie auf dem Roboter lassen; die Version 0.99 macht sie auf der Service-Seite erkennbar.

Am Prüfstand zusätzlich nachzuweisen, zuerst ohne Antriebe: Absturz und `esp_restart()` mit offenem Gate (TP21 und TP34 mitschreiben), hängende Regelaufgabe, Abbruch der Freigabe auf einen Kurzschluss mit begrenzter Energie, Hochlaufstrom unter 12,5 A, Stopp der Bremswiderstände über J15, überbrückter Motion-Schalter, Öffnen des Hauptschalters mit Elko und 5 V an J11, Einschalten zwischen 30,5 und 33,7 V (Zeit bis zur Entscheidung unter 4 s, FW-16).

## Speicher des ESP32-S3-WROOM-1-N8

8 MiB Flash, kein PSRAM. Aufteilung des Flash (`partitions.csv`):

| Bereich | Größe | Inhalt |
|---|---|---|
| Bootloader, Partitionstabelle, nvs, otadata, phy_init | 64 KiB | ESP-IDF |
| ota_0, ota_1 | je 2 MiB | Firmware und Platz für das Update über CAN |
| params | 8 KiB | gespeicherter Einstellungssatz |
| eventlog | 64 KiB | Ereignisprotokoll, 2048 Einträge. Fällt der Strom beim Schreiben aus, fehlt höchstens dieser Eintrag; die Nummern laufen nie rückwärts |
| recordings | 1 MiB | 16 Aufzeichnungen zu je 64 KiB |
| trend | 1 MiB | Verlauf, 32 768 Einträge |
| battery | 8 KiB | Zählerstand des Ladezustands, 256 Einträge (`contracts/hardware/pmu-battery.md`) |
| frei | etwa 1,8 MiB | Reserve |

RAM: Der Datenschreiber braucht 57,2 KB für seine beiden Ringpuffer; `pmu_app_t` wird deshalb statisch angelegt. Abnutzung: Der Verlauf beschreibt jeden Flash-Sektor bei 10 s Abstand etwa alle vier Tage Betrieb neu; bei 100 000 Löschzyklen je Sektor ist das kein Grenzwert.

## Regeln

Jeder Schritt wird zuerst am PC gegen den Vertrag getestet. Auf echter Hardware läuft nichts ohne Freigabe durch eine anwesende Person (AGENTS.md). Rückfall: jede Änderung ist ein eigener Commit; die vorige Firmware lässt sich über CAN oder J21 zurückspielen, aber nur eine für dieselbe Platinenrevision.
