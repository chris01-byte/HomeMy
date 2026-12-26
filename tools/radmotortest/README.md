# Radmotortest: Was macht ein ESS-Motor ohne Signal?

Dreht **einen** ESS23-RS (Räder) oder ESS17-RS (Lift) am Tisch langsam, lässt die Verbindung auf vier Arten abreißen und misst mit dem Encoder des Motors, ob und wie schnell er von selbst stehen bleibt. Dazu ein Versuch mit kurzen Positionsschritten und einer, wie lange er nach einem Stopp nachdreht.

**Warum:** Davon hängt ab, ob die Stromplatine bei einem Rechnerausfall den Strom für die Arme anlassen darf ([Entscheidung](../../docs/decisions/2026-12-25-arms-go-down-first.md), Schritt 2). Das Handbuch sagt, der Motor läuft weiter; der Projektinhaber hat ihn stehen bleiben sehen.

## Vorher

- Eine Person ist dabei und gibt jeden Versuch einzeln frei. Der Schalter oder Stecker der Stromversorgung ist sofort erreichbar: **Der Motor kann weiterlaufen, ohne dass das Programm ihn anhalten kann.**
- Motor festgeklemmt, am besten ohne Rad und ohne Getriebe. Ein Streifen Klebeband an der Welle macht die Drehung sichtbar.
- Nur dieser eine Motor hängt am USB-RS485-Adapter. Kabel und Schalter nur ohne Strom ändern. Sechspolige Klemme am ESS23-RS (Motorhandbuch PDF S. 9): 1 = B-, 2 = A+, 3 = RGND, 5 = GND, 6 = +24 bis 36 V.
- **Den Stecker am Motor nie abziehen, solange Strom da ist.** Darin sind Strom und Daten zusammen: Ohne Strom steht jeder Motor, und das beantwortet die Frage nicht. Das Programm erkennt es und zählt den Versuch dann nicht.
- Kleine Schalter am Motor (PDF S. 11): **SW2 auf ON, SW3 bis SW5 auf OFF ist Adresse 1.** SW1 ist der Abschlusswiderstand; ON passt bei einem einzelnen Motor. Das allgemeine Modbus-Handbuch (PDF S. 18) nennt stattdessen SW1 für Adresse 1. Das Programm findet 1 bis 31 und damit beides. **Nie SW2 bis SW5 alle auf ON:** Das setzt den Motor auf Werkseinstellungen zurück.
- Kein anderes Programm benutzt den Adapter.

## Starten

Es genügt die eine Datei `radmotortest.py`, der Rechner darf sonst leer sein.

**Mac.** Terminal öffnen (Cmd + Leertaste, „Terminal“, Enter). Ordner anlegen und das Programm holen:

```bash
mkdir -p ~/radmotortest && cd ~/radmotortest && curl -fLO https://raw.githubusercontent.com/chris01-byte/HomeMy/main/tools/radmotortest/radmotortest.py
```

Einmalig `pyserial` in denselben Ordner legen. Fragt der Mac dabei, ob er Entwicklerwerkzeuge installieren soll: zustimmen, einige Minuten warten, den Befehl noch einmal eingeben:

```bash
cd ~/radmotortest && python3 -m venv motortest && ./motortest/bin/pip install pyserial
```

Starten, auch jedes weitere Mal:

```bash
cd ~/radmotortest && ./motortest/bin/python radmotortest.py
```

Den Treiber für die Adapter von HomeMY (FTDI-Chip) [bringt der Mac mit](https://developer.apple.com/library/content/technotes/tn2315/_index.html).

**Linux.** Dieselben drei Befehle. Fehlt `venv`: `sudo apt install python3-venv`. Meldet das Programm „Permission denied“: `sudo usermod -aG dialout $USER`, dann ab- und wieder anmelden.

**Windows.** Python von python.org installieren und die Datei herunterladen. In ihrem Ordner `py -m pip install pyserial`, dann `py radmotortest.py`.

Das Programm sucht zuerst Adapter und Motor; mit `--suchen` macht es nur das. Es bewegt sich nichts, bevor jemand am Motor `JA` eingetippt hat. Strg-C oder das Schließen des Fensters hält den Motor an, solange die Verbindung steht. Danach fragt es vor jedem Versuch: Enter = los, `s` = auslassen, `q` = Schluss. Einzelne Versuche: `--nur stille,kabel`. Langsamer oder schneller: `--rpm 30` bis `--rpm 150`, Vorgabe 60.

| Versuch | Was passiert | Steht für |
| --- | --- | --- |
| `stille` | Das Programm sendet 10 s nichts | Fahrprogramm hängt |
| `absturz` | Ein zweites Programm wird mitten in der Fahrt abgeschossen | Fahrprogramm stürzt ab |
| `kabel` | Sie trennen A und B am Adapter. Der Strom am Motor bleibt an, das grüne Licht leuchtet weiter | Kabelbruch |
| `usb` | Sie ziehen den USB-Stecker am Rechner ab | Adapter oder Rechner fällt aus |
| `schritte` | Alle 0,1 s ein neues Ziel 0,3 s vor der Welle, dann nichts mehr. Danach fragt das Programm, ob die Welle für Sie gleichmäßig lief | Ersatz, falls der Motor sonst weiterläuft |
| `nachlauf` | Viermal anlaufen und anhalten, dreimal davon 20, 40 und 60 ms nach einer winzigen Drehzahl | Offener Punkt in [`drivebase-commissioning.md`](../../contracts/hardware/drivebase-commissioning.md): Bremst er dann nur langsam? |

## Ergebnis

Am Ende steht eine Zusammenfassung, zum Beispiel „BLEIBT STEHEN, 0.5 s nach dem letzten Signal“ oder „LÄUFT WEITER“. Alle Messwerte liegen in `radmotortest_ergebnis.json`, beim nächsten Lauf in `radmotortest_ergebnis_2.json` und so weiter; darin steht nichts Persönliches.

## Grenzen

- Ein Motor ohne Last. Am Roboter zählt der Versuch mit Rädern und Lift aus der [Prüfstand-Anleitung](../../hardware/power-management-unit/rev-a4-layout-280x260/PRUEFSTAND_ANLEITUNG_TEIL2.md), Abschnitt 17.
- Benutzt werden die Befehle und Rampen von `src/homemy_drivebase` (0x001D bis 0x0020, 0x0027), beim Versuch `schritte` dazu 0x0021 bis 0x0025. Im Motor wird nichts gespeichert: Nach dem Aus- und Einschalten ist alles wie vorher.
- Die Adapter geben jede Antwort erst nach bis zu 16 ms weiter. Die Zeiten zählen darum ab dem Senden, und zwischen zwei Messpunkten liegen etwa 20 ms.
- Geprüft bisher nur mit einem nachgebildeten Motor an einer echten seriellen Schnittstelle, mit dieser Verzögerung: `python3 -m unittest discover -s tools/radmotortest` (17 Tests, Linux oder Mac, braucht pyserial).
