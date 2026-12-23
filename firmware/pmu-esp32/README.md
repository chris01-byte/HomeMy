# PMU-Firmware (ESP32-S3, Platine Rev A4)

**Nur für die Platine Rev A4.** Teiler, Fühlerwiderstände und Stromfaktor von A3 sind anders; für A3 gilt der Firmwarestand vor dem 2026-12-23 (Commit `03ace43`). Die Firmware meldet ihre Platine als Parameter `hardware_revision`.

Stand 2026-12-23: **Kern am PC und mit der nachgebildeten PMU getestet; ESP32-Anbindung gebaut (ESP-IDF v5.5.7, ohne Warnungen) und im Emulator geprüft, aber noch nie auf der Platine gelaufen.** Vor dem ersten Aufspielen: Abschnitt „Auf die Platine“. Grundlagen: `../../contracts/hardware/pmu-can-interface.md` (Vertrag), `../../contracts/hardware/pmu-parameters.yaml` und `pmu-events.yaml` (Tabellen), `../../hardware/power-management-unit/FIRMWARE_ANFORDERUNGEN.md` (FW-nn).

## Aufbau

| Pfad | Inhalt |
|---|---|
| `components/pmu_core/` | plattformunabhängiger Kern in C11, ohne ESP-IDF: Einstellungen mit Grenzen und Regeln (`params`), Parameterzugriff über CAN (`param_service`), Byte-Belegung der Nachrichten und Lebenszeichen (`proto`), Ereignisse und Fehlerprotokoll (`events`), Umrechnung der Messwerte (`measure`), Schwellen in Stufen (`monitor`), Selbsthaltung, Herunterfahren und LED-Zustand (`lifecycle`), Freigabe und Stopp der Antriebe (`motion`), Datenschreiber mit Aufzeichnungen und Verlauf (`recorder`), Laden und Ladezustand (`battery`), Übertragung großer Nachrichten (`isotp`), Firmware-Update über CAN mit Prüfsumme (`update`, `sha256`), Zusammenspiel in einem Takt mit CAN-Empfang und -Versand (`app`) |
| `main/` | Anbindung an den ESP32-S3 (ESP-IDF): Pins, ADC und INA228 (`board`), CAN über TWAI (`can`), LED-Streifen über RMT (`led`), Flash-Bereiche und Update über CAN (`storage`), Aufgaben und Takt (`main`); `qemu_check.c` nur für den Emulator |
| `CMakeLists.txt`, `sdkconfig.defaults`, `partitions.csv` | ESP-IDF-Projekt: Version (`PROJECT_VER`), Einstellungen (Rücknahme durch den Bootloader, 1-ms-Takt, Funk aus, USB-JTAG aus), Flash-Aufteilung |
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

`test_app` prüft ganze Abläufe gegen eine nachgebildete Platine (Akku, Motion-Bus mit Hochlauf und Entladung, Freigabe-Speicherstufe U27, Chopper, Fühler) und einen nachgebildeten Linux-PC auf CAN.

Nachgebildete PMU (Linux oder macOS):

```bash
cmake -S sim -B build/sim
cmake --build build/sim
build/sim/pmu_sim
```

Sie empfängt CAN auf UDP 47010, sendet an 47011 und nimmt Steuerbefehle auf 47012 an (`battery 38.5`, `current 12`, `temp 65`, `permit 0`, `chopper 0`, `stuck 1`, `charger 2`, `hall 0`, `fault motion_flt 1`, `button`, `status`). Ein Update über CAN landet in `ota.bin`; nach dem Neustart läuft die Simulation mit der neuen Version, bis sie bestätigt oder zurückgenommen wird (`contracts/hardware/pmu-update.md`). Der Flash liegt als Dateien in `~/.local/state/homemy-pmu-sim` (`--state DIR` für einen anderen Ort). Gibt die PMU die Selbsthaltung frei, ist sie „aus“; `button` schaltet wieder ein.

Hinweis zur Inbetriebnahme: Eine neue PMU hat noch keinen gespeicherten Einstellungssatz. Nach FW-04 bleiben die Antriebe gesperrt und die LED zeigt FAULT, bis der Satz einmal gespeichert wurde (Service-Seite: „Speichern“).

## ESP32 bauen

Braucht ESP-IDF v5.5 (getestet mit v5.5.7) mit den Werkzeugen für den ESP32-S3.

```bash
. $IDF_PATH/export.sh
idf.py -B build/esp32 build
```

Ergebnis: `build/esp32/pmu_esp32.bin` (etwa 340 KB, 83 % des Programmbereichs frei), RAM 141 von 342 KB. Die Tabellen entstehen beim Konfigurieren aus den Vertragstabellen. `sdkconfig` liegt im Build-Verzeichnis und wird nicht eingecheckt.

Aufgaben auf dem ESP32: `pmu_ctl` (Kern 1) jede Millisekunde CAN-Rahmen in den Kern und ISO-TP-Takt, alle 10 ms Eingänge, Messung, `pmu_app_step`, Ausgänge; nur diese Aufgabe ruft den Kern auf, außer den beiden Flash-Aufträgen in `pmu_flash` (Kern 0: Update, Aufzeichnungen). `pmu_can_rx` empfängt, `pmu_led` zeichnet die Muster aus `contracts/ros/system-lifecycle.md`. Der Task-Watchdog (2 s) überwacht `pmu_ctl`; der Hardware-Watchdog TPS3431 wird nur aus `pmu_ctl` bedient (FW-20).

Emulator (Espressif QEMU, ohne ADC, CAN und LED): `idf.py -B build/qemu -DPMU_QEMU=1 build`, dann `idf.py -B build/qemu merge-bin -o flash.bin --fill-flash-size 8MB` und mit `qemu-system-xtensa -machine esp32s3` starten. Stand: `QEMU CHECK PASS` – Parameterkopien (auch mit beschädigter neuester Kopie), Ringspeicher über den Umlauf, Aufzeichnungsplatz, ungültiges Programm abgelehnt, Takt läuft, Neustart mit Selbsthaltung, Einstellungen und Protokoll danach erhalten. Nicht im Emulator prüfbar: Abschluss eines Updates, Neustart hinein und Rücknahme (der Emulator stürzt beim Prüfen eines Programms ab).

## Auf die Platine

Noch nicht geschehen. Schritt für Schritt: `../../hardware/power-management-unit/rev-a3-layout-280x260/PRUEFSTAND_ANLEITUNG.md`. Kurz: erstes Aufspielen nur in der Werkstatt über J21 (UART0, IO43/IO44, Boot über `ESP_BOOT_N`), Roboter aus, ESP32 über externe 5 V an J11 versorgt (FW-81). Danach nach `../../hardware/power-management-unit/verification-plan.md` zuerst ohne Akku und ohne Motoren: Pegel der Ausgänge, INA228 und ADC gegen Messgerät, CAN mit dem Linux-PC, LED-Muster, Selbsthaltung über `PMU_RESTART`. Antriebe erst mit Freigabe einer anwesenden Person (AGENTS.md).

Annahmen, die am Prüfstand zu bestätigen sind: LED-Streifen WS2812B oder SK6812 mit drei Farben (GRB); Pegel und Zeiten der Eingänge wie im Stromlaufplan; Startzeit (der Kern durchsucht beim Start Ereignisprotokoll und Verlauf, im Emulator rund 5 s, auf der Platine deutlich weniger, `ESP_MAIN_HOLD` ist vorher schon gesetzt); Flash-Löschungen halten den Takt kurz an (Sektor rund 45 ms), Aufzeichnungen und Updates werden deshalb Sektor für Sektor gelöscht.

## Speicher des ESP32-S3-WROOM-1-N8

8 MiB Flash, kein PSRAM. Aufteilung des Flash (`partitions.csv`):

| Bereich | Größe | Inhalt |
|---|---|---|
| Bootloader, Partitionstabelle, nvs, otadata, phy_init | 64 KiB | ESP-IDF |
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
4. Firmware-Update über CAN: ISO-TP, Übertragung mit Prüfsumme, Neustart, Bestätigung und Rücknahme; dazu Lesen von Parametertabelle und Ereignisprotokoll (erledigt, nur am PC geprüft). Auslesen der Aufzeichnungen und des Verlaufs (0x04–0x07) ergänzt.
5. Anbindung an ESP-IDF und die Platine: gebaut und im Emulator geprüft (2026-12-19); Prüfstand offen.

Nachgebildete PMU, Linux-Dienst und Service-Seite sind vorgezogen (2026-12-19), damit Einstellungen und Abläufe ohne Platine ausprobiert werden können.

Jeder Schritt wird zuerst am PC gegen den Vertrag getestet. Auf echter Hardware läuft nichts ohne Freigabe durch eine anwesende Person (AGENTS.md).
