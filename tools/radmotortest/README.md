# Radmotortest: Was macht ein ESS-Motor ohne Signal?

Dreht **einen** ESS23-RS (Räder) oder ESS17-RS (Lift) am Tisch langsam, lässt die Verbindung auf vier Arten abreißen und misst mit dem Encoder des Motors, ob und wie schnell er von selbst stehen bleibt. Dazu ein Versuch mit kurzen Positionsschritten und einer, wie lange er nach einem Stopp nachdreht.

**Warum:** Davon hängt ab, ob die Stromplatine bei einem Rechnerausfall den Strom für die Arme anlassen darf ([Entscheidung](../../docs/decisions/2026-12-25-arms-go-down-first.md), Schritt 2). Beantwortet am 2026-12-26 und 27, siehe [Ergebnis](#ergebnis-am-echten-motor-2026-12-26) und [Positionsschritte](#positionsschritte-am-echten-motor-2026-12-27). **HomeMY fährt weiter mit Drehzahlbefehlen.**

## Vorher

- Eine Person ist dabei und gibt jeden Versuch einzeln frei. Der Schalter oder Stecker der Stromversorgung ist sofort erreichbar: **Der Motor kann weiterlaufen, ohne dass das Programm ihn anhalten kann.**
- Motor festgeklemmt, am besten ohne Rad und ohne Getriebe. Ein Streifen Klebeband an der Welle macht die Drehung sichtbar.
- Nur dieser eine Motor hängt am USB-RS485-Adapter. Kabel und Schalter nur ohne Strom ändern. Sechspolige Klemme am ESS23-RS (Motorhandbuch PDF S. 9): 1 = B-, 2 = A+, 3 = RGND, 5 = GND, 6 = +24 bis 36 V.
- **Den Stecker am Motor nie abziehen, solange Strom da ist.** Darin sind Strom und Daten zusammen: Ohne Strom steht jeder Motor, und das beantwortet die Frage nicht. Das Programm erkennt es und zählt den Versuch dann nicht.
- Kleine Schalter am Motor (PDF S. 11): **SW2 auf ON, SW3 bis SW5 auf OFF ist Adresse 1.** SW1 ist der Abschlusswiderstand; ON passt bei einem einzelnen Motor. Das allgemeine Modbus-Handbuch (PDF S. 18) nennt stattdessen SW1 für Adresse 1. Das Programm findet 1 bis 31 und damit beides. **Nie SW2 bis SW5 alle auf ON:** Das setzt den Motor auf Werkseinstellungen zurück.
- Kein anderes Programm benutzt den Adapter.
- Am Roboter statt am Tisch: **nur mit abgelegten Armen und aufgebockten Rädern.** Das Programm kennt die Fahrsperre der Robotersoftware nicht ([Vertrag](../../contracts/hardware/pmu-arms-hold.md)).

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

## Zweites Programm: schritttest.py

Fährt den Motor in kurzen Positionsschritten, wie es für `homemy_drivebase` geplant war: alle 0,11 s Tempo und Ziel in einem Telegramm (FC16 ab 0x0023), dann 0x0027 = 0x000D. Vorgabe der Fahr-Sitzung vom 2026-12-26. Es braucht `radmotortest.py` und `fahrt.json` im selben Ordner, denselben Aufbau und dieselbe Vorsicht. Nach einem einzigen `JA` laufen alle Versuche hintereinander, zusammen zwei bis drei Minuten:

```bash
cd ~/radmotortest && ./motortest/bin/python schritttest.py
```

| Versuch | Frage |
| --- | --- |
| `anlauf` | Wie lange nach dem Startbefehl beginnt er zu drehen? |
| `tempo` | Wie lange dauert jeder Wechsel zwischen 60, 150, 30, 10 und 150 U/min? |
| `langsam` | Läuft er bei 5 und 2 U/min gleichmäßig? |
| `umkehr` | Kehrt er durch ein Ziel hinter der Welle ruhig um? Läuft er mehr als eine halbe Umdrehung falsch, hält das Programm an |
| `nah` | Was tut er, wenn das Ziel näher liegt als sein Bremsweg? |
| `halt` | Wie schnell steht er aus Schritten heraus? |
| `luecke` | Läuft er normal weiter, wenn die Ziele 0,2 bis 0,6 s ausbleiben? |
| `fahrt` | Wie weit weicht er bei einer echten Fahrt aus der Simulation ab? Die Werte stehen in `fahrt.json`: 60 s des linken Rads auf einer Fahrt durch eine 68-cm-Tür und zurück, 44,2 Umdrehungen, elf Halte |

Lehnt der Motor das Sammeltelegramm ab, sendet das Programm Tempo und Ziel einzeln und vermerkt es. Der nachgebildete Motor der Tests rechnet mit einer festen Rampe. Den Fehler, den der echte Motor zeigte (unten), sehen die Tests deshalb nicht. Bei einer 0 im Plan wartet `fahrt` nicht, bis der Motor steht.

## Ergebnis am echten Motor, 2026-12-26

Gemessen vom Projektinhaber: ein ESS23-RS am Tisch, ohne Getriebe und Last, Adresse 1, 115200 Baud, Modell 0x4EEA, Version 0x0029, 1000 Schritte je Umdrehung eingestellt, 995 bis 998 gemessen.

| Versuch | 60 U/min | 150 U/min (0,12 m/s) |
| --- | --- | --- |
| `stille` | **läuft weiter**, 10,07 s ohne Signal | **läuft weiter**, 10,07 s |
| `absturz` | **läuft weiter**, 10,06 s | nicht gemacht |
| `kabel`, `usb` | nicht gemessen; gesehen: dreht weiter | nicht gemacht |
| `schritte` | **läuft rund**, langsamstes Stück 95 %; endet von selbst nach 0,201 Umdrehungen | **läuft rund**, 95 %; nach 0,510 Umdrehungen |
| `nachlauf`, normaler Stopp | steht nach 0,09 s, 0,058 Umdrehungen | 0,10 s, 0,145 |
| Stopp 21 bis 23 ms nach Drehzahl 2 | 0,08 s, 0,046 | 0,09 s, 0,119 |
| Stopp 43 bis 44 ms danach | 0,08 s, 0,034 | 0,09 s, 0,086 |
| Stopp 64 bis 66 ms danach | 0,07 s, 0,023 | 0,08 s, 0,050 |

Mit Drehzahlbefehlen bleibt der Motor ohne Signal also nicht stehen, in kurzen Positionsschritten schon: gerechnet rund 0,35 s nach dem letzten Ziel. Eine zweite Messung von `nachlauf` bei 60 U/min passt dazu: 0,058, 0,044, 0,032 und 0,021 Umdrehungen bei normalem Stopp und 25, 50 und 65 ms nach Drehzahl 2.

**Ohne Strom vergisst der Motor seine Einstellungen.** Rampen und Startdrehzahl (0x001E bis 0x0020) standen nach einem Lauf auf 99, 99 und 5, nach rund 10 s ohne Strom auf 100, 100 und 30. Sie müssen nach jedem Einschalten neu geschrieben werden. Andere Register sind nicht geprüft.

Offen: `kabel` und `usb` als Messung, alles mit Getriebe, Last und zwei Motoren.

## Positionsschritte am echten Motor, 2026-12-27

Gemessen vom Projektinhaber mit demselben Motor: `schritttest.py`, danach ein eigenes Zusatzprogramm zur Rampe (nicht im Repository). Nachgerechnet aus den Rohdaten.

**Der Motor nimmt die Steilheit seiner Rampe aus dem letzten Wechsel des befohlenen Tempos: Betrag des Wechsels geteilt durch die Rampenzeit.** Das steht in keinem Handbuch.

| Fall | Gemessen |
| --- | --- |
| Große Wechsel (60, 150, 30, 10, 150 U/min) | gut, 89 bis 98 ms |
| Langsam, 5 und 2 U/min | gleichmäßig |
| 60 auf 61 U/min | bremst nur noch mit 10 U/min je Sekunde auf sein Ziel zu und sackt ab |
| Stopp oder Umkehr in diesem Zustand | wirkt erst am alten Ziel, bis 0,73 s später |
| Umkehr von 61 auf -60 | zählt nur als Wechsel um 1, also mit flacher Rampe |
| `fahrt`, 60 s | bis **1052 mm** neben dem Weg, im Mittel halb so schnell wie befohlen |
| Not-Halt-Befehl 0x0200 | steht nach 0,02 bis 0,03 s, kein Fehlercode |

Zwei Abhilfen, beide mit Halt vor jeder Umkehr:

- Vor kleinen Wechseln kurz das halbe Tempo zum selben Ziel starten, rund 14 ms später das richtige: höchstens **15 mm** daneben. Vergleicht man 0,12 s später, bleiben 5 mm.
- Die Rampenzeit mit dem Wechsel verkürzen: 19 mm, aber bei 118 U/min nur 108 bis 110. Rampenzeiten unter 5 ms wirken wie 5 ms.

**Im Drehzahlbetrieb gibt es den späten Stopp nicht:** Dort bremst er vom augenblicklichen Tempo in der Rampenzeit auf null. Diese Regel trifft alle zwölf Werte von `nachlauf` auf im Mittel 0,0013 Umdrehungen (Amadeus-Sitzung, unabhängig nachgerechnet). Nach 60 auf 61 stünde er danach in rund 0,11 s; dieser Fall ist nicht gemessen.

Am 2026-12-27 entschieden die Sitzungen, die für das Fahren zuständig sind: HomeMY bleibt bei Drehzahlbefehlen wie Amadeus ([Entscheidung](../../docs/decisions/2026-12-25-arms-go-down-first.md)).

## Grenzen

- Ein Motor ohne Last. Am Roboter zählt der Versuch mit Rädern und Lift aus der [Prüfstand-Anleitung](../../hardware/power-management-unit/rev-a4-layout-280x260/PRUEFSTAND_ANLEITUNG_TEIL2.md), Abschnitt 17.
- Benutzt werden die Befehle und Rampen von `src/homemy_drivebase` (0x001D bis 0x0020, 0x0027), beim Versuch `schritte` dazu 0x0021 bis 0x0025. Im Motor wird nichts gespeichert: Nach dem Aus- und Einschalten ist alles wie vorher.
- Die Adapter geben jede Antwort erst nach bis zu 16 ms weiter. Die Zeiten zählen darum ab dem Senden, und zwischen zwei Messpunkten liegen etwa 20 ms.
- Die Tests laufen mit einem nachgebildeten Motor an einer echten seriellen Schnittstelle, mit dieser Verzögerung: `python3 -m unittest discover -s tools/radmotortest` (28 Tests, Linux oder Mac, braucht pyserial).
