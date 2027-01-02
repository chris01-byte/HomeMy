# Elektronik der Ladestation

**Stand 2027-01-01: gerechnet und gezeichnet, nichts gebaut, nichts bestellt.** Maße, Spannungen und Abläufe stehen im [Vertrag](../../../contracts/hardware/charging-station.md).

Drei kleine Platinen, fast nur mit bedrahteten Bauteilen zum Löten von Hand. Zwei Bauteile auf dem Ladebaustein sind flach (SO-8 und SOT-23-6), die lötet man zuerst.

| Platine | Wo | Aufgabe |
| --- | --- | --- |
| [Stationsplatine](plaene/homemy_stationsplatine.svg) | in der Station | schaltet Netzteil und Ladegerät nur ein, wenn sie HomeMY erkennt |
| [Ladebaustein](plaene/homemy_ladebaustein.svg) | höchstens 5 cm vom Ladeanschluss des Akkus | sperrt Strom aus dem Akku, trennt bei 42,6 V, misst den Ladestrom |
| [Weiche](plaene/homemy_weiche.svg) | vor dem 12-V- und dem 5-V-Wandler | lässt Station oder Akku liefern, je nachdem, wer die höhere Spannung hat |

Die Schaltung steht nur an einer Stelle: [`schaltung.py`](schaltung.py). Daraus entstehen die [Stückliste](stueckliste.csv) und mit [`kicad_plan.py`](kicad_plan.py) die Schaltpläne für KiCad 10. Das Skript vergleicht jeden Anschluss des fertigen Plans mit der Vorlage. [`kicad_platine.py`](kicad_platine.py) legt danach die Bauteile und verlegt die Leiterbahnen.

## Stationsplatine

- **Zwei Schalter** (`Q1` für Netz +, `Q3` für Akku +) legen die Spannung in rund 5 ms weich an. Abgeschaltet ist in 2 bis 12 ms.
- **Dahinter ein Relais** (`K1`) als zweite Sperre. Transistoren gehen meist so kaputt, dass sie dauernd leiten. Dann hält das Relais die Kontakte trotzdem spannungslos. Es schaltet ohne Strom: zuerst ein, zuletzt aus. Bei jedem Andocken prüft die Station beide einzeln.
- **Die Erkennung wirkt doppelt.** Der Vergleicher `U1` gibt Schalter und Relais über `Q5` nur frei, solange ein Fühler mit Kennspannung zwischen R und Minus hängt. Hängt das Programm, trennt er trotzdem, rund 22 ms nach dem Abziehen.
- **Der Raspberry Pi Pico** `U3` führt den Ablauf ([Programm](../firmware/README.md)) und prüft vor jedem Einschalten mit schwacher Speisung, ob es wirklich HomeMY ist.
- **Messmodul INA228** misst Strom und Spannung von Akku + auf weniger als 0,1 % genau.
- `R28` und `D8` bleiben leer. Sie kommen nur hinein, wenn das Ladegerät ohne Akku keine Spannung ausgibt.

![Ein- und Ausschalten, gerechnet mit ngspice](schalten.png)

## Ladebaustein

Der Ladestrom läuft durch Relais `K1`, Diode `D1` und Stromsensor `U1` in den Akku.

- **Zwei unabhängige Sperren gegen Strom aus dem Akku:** `K1` ist offen, solange die Station kein Netz + liefert, und `D1` lässt Strom nur in den Akku. Die Station prüft bei jedem Andocken beide einzeln.
- **Zweite Abschaltung** ohne Programm: `U2` misst direkt am Akku und öffnet `K1` bei 42,6 V (42,2 bis 43,0 V mit allen Toleranzen).
- **Drei Optokoppler** verbinden ihn mit einem zweiten Pico am USB des Rechners: Laden beenden (`STOP`), Relais offen halten (`HOLD`) und „die Station liefert“ (ab rund 13,5 V an Netz +). Ohne Rechner bleibt alles auf „laden erlaubt“.
- **Drei getrennte Gruppen:** Ladekreis, PMU (`J1`) und Rechner. Zwischen ihnen liegen nur `U1` und die Optokoppler.

## Weiche

Zwei Doppeldioden. Die Station liefert 43,0 V, der Akku höchstens 42 V. Schaltet die PMU `J9` ab, sperrt `U1` den Wandler der Station, und HomeMY geht ganz aus. Unterwegs kostet `D1` bei 60 W rund 1,1 W Wärme, bei voller Last 3,1 W; sie braucht einen Kühlkörper. Ihre Kühlfahne ist isoliert, sonst läge dort Akkuspannung.

Das Minus von `J9` und `J10` bleibt getrennt, wie auf der PMU. Das Minus des 24/48 hängt nur an `J9`.

## Platinen

![Stationsplatine](plaene/homemy_stationsplatine_platine.png)

| Platine | Maße | Dateien zum Bestellen | Was wohin gelötet wird |
| --- | --- | --- | --- |
| Stationsplatine | 150 × 100 mm | [zip](fertigung/homemy_stationsplatine.zip) | [Plan](plaene/homemy_stationsplatine_bestueckung.svg) |
| Ladebaustein | 126 × 108 mm | [zip](fertigung/homemy_ladebaustein.zip), [Bild](plaene/homemy_ladebaustein_platine.png) | [Plan](plaene/homemy_ladebaustein_bestueckung.svg) |
| Weiche | 100 × 70 mm | [zip](fertigung/homemy_weiche.zip), [Bild](plaene/homemy_weiche_platine.png) | [Plan](plaene/homemy_weiche_bestueckung.svg) |

Zwei Lagen, 1,6 mm dick, 35 µm Kupfer, das ist bei allen Herstellern das Übliche. Die Prüfung von KiCad findet keinen Fehler, und jeder Anschluss stimmt mit dem Schaltplan überein. Zwischen den getrennten Gruppen bleiben überall mindestens 3 mm frei, auch das prüft KiCad. Die Wege für 5,5 A werden rund 10 bis 20 K warm (gerechnet nach IPC-2221).

**Der Akku auf dem Ladebaustein.** Seine Bahnen hängen ohne Sicherung an ihm, ein Kurzschluss dort risse mehrere hundert Ampere. Deshalb (Durchsicht der PMU-Sitzung):

- mindestens 2 mm Abstand zu allem anderen, als Regel in KiCad und noch einmal nachgemessen; enger ist es nur an den Beinen von `D1`,
- ein eigener Stecker `X2` (XT30), damit niemand den Akku an die Klemme des Wandlers schraubt. Am Akkukabel sitzt die Buchse,
- `F1` ist ein Platz für eine fest eingelötete Sicherung, vorerst mit Drahtbrücke. Passend wäre Schurter SPT 5x20 Pigtail, 8 A träge: Sie trennt 1500 A bei 150 V Gleichspannung.

**Alle Platinen auf Abstandshalter aus Kunststoff schrauben.** Metall könnte das Lademinus mit dem Gestell verbinden. Um jedes Schraubloch sind 4 mm frei von Kupfer.

**Noch kein Mensch mit Erfahrung im Platinenbau hat sie angesehen.** Vor dem Bestellen sollte das geschehen, zusammen mit den Messungen unten.

## Gerechnet

[`rechnung/auslegung.txt`](rechnung/auslegung.txt) mit allen Toleranzen, [`rechnung/schalten.txt`](rechnung/schalten.txt) für das Schalten. Das Wichtigste:

| Frage | Ergebnis |
| --- | --- |
| Erkennt die Station HomeMY sicher? | von 0 bis 45 °C jedes von 200.000 gerechneten Exemplaren |
| Kann ein nasser Finger oder Draht ihn vortäuschen? | nein: höchstens 1,17 V, HomeMY mindestens 1,31 V, Schwelle 1,20 V |
| Zieht das Relais immer an? | ja, mindestens 22,4 V an der Spule, nötig sind bei 50 °C 19,5 V |
| Erreicht der Akku 95 %? | ja. Am Ende fließen je nach Ladegerät (41,8 bis 42,2 V) noch 0,7 bis 1,5 A |
| Was wird warm? | `Q3` mit 2 A rund 22 K, `D1` im Ladebaustein 26 K, `D1` der Weiche 15 bis 40 K, je mit Kühlkörper nach Stückliste |
| Geht die Versorgung durch die Station auch bei leerem Akku an? | ja, mit 33 V an `J9` fließen mindestens 5,7 mA durch den Fernschalter, nötig sind 3,0 mA |

## Vor dem Löten messen

1. **Ladegerät:** Spannung ohne Akku, Belegung des XLR-Steckers.
2. **Akku:** Belegung der Ladebuchse.
3. **`D6` (LM385B):** Blick auf die flache Seite, Beine nach unten: frei, Kathode, Anode. Falsch herum zeigt sie 0,6 statt 1,235 V.
4. **Leuchtdiode an `J2`:** Die Reihenfolge der Beine ist je nach Hersteller verschieden.

## Quellen

Datenblätter, abgerufen 2027-01-01: Infineon [IRF4905](https://www.infineon.com/dgdl/irf4905pbf.pdf?fileId=5546d462533600a4015355e329b1197e), [IRF5210](https://www.infineon.com/dgdl/irf5210pbf.pdf?fileId=5546d462533600a4015355e35c8c1a2b); ST [STPS20H100C](https://www.st.com/resource/en/datasheet/stps20h100c.pdf) DS1216; TI [TMCS1108](https://www.ti.com/lit/ds/symlink/tmcs1108.pdf), [TPS3701](https://www.ti.com/lit/ds/symlink/tps3701.pdf), [LM385-1.2](https://www.ti.com/lit/ds/symlink/lm385-1.2.pdf), [LM393](https://www.ti.com/lit/ds/symlink/lm393.pdf), [INA228](https://www.ti.com/lit/ds/symlink/ina228.pdf); [Finder Serie 40](https://cdn.findernet.com/app/uploads/S40EN.pdf); [Traco TSR 1](https://www.tracopower.com/sites/default/files/products/datasheets/tsr1_datasheet.pdf); [Raspberry Pi Pico](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf); Panasonic [AQY212EH](https://www.farnell.com/datasheets/1795425.pdf) ASCTB126E; Schurter [SPT 5x20 Pigtail](https://www.farnell.com/datasheets/1832502.pdf). Noch nicht gelesen, nur aus Listen: Vishay NTCLE100E3472JB0, PC817, PTR 1060.

Preise in der Stückliste sind grob, belegt sind nur Netzteil, Wandler, Stromsensor (1,76 € ohne Steuer, DigiKey), Messmodul (12,71 bis 22,50 €) und Federkontakt (rund 8 €, Bürklin).
