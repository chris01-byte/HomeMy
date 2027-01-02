# Elektronik der Ladestation

**Stand 2027-01-02, dritte Fassung: gerechnet und gezeichnet, nichts gebaut, nichts bestellt.** Sechs unabhängige Prüfer haben in zwei Runden nachgerechnet und in beiden Fassungen davor schwere Fehler gefunden. Was sie fanden und was daraus wurde, steht im [Prüfbericht](PRUEFBERICHT.md).

 Maße, Spannungen und Abläufe stehen im [Vertrag](../../../contracts/hardware/charging-station.md).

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
- **Zwischen Schalter und Relais bleibt nichts stehen:** `R31` und `R32` leeren die Knoten, `Q7` meldet dem Programm, ob es so ist. Sonst risse das Relais beim Schließen `Q1` mit auf, und über 50 A flössen hindurch.
- **Die Erkennung wirkt doppelt.** Der Vergleicher `U1` gibt Schalter und Relais über `Q5` nur frei, solange ein Fühler mit Kennspannung zwischen R und Minus hängt. Hängt das Programm, trennt er trotzdem, rund 30 ms nach dem Abziehen. Das Programm liest sein Ergebnis mit (`R36`). Während es misst, hält `C11` die Freigabe; er sitzt hinter dem Vergleicher, denn am Messpunkt verfälschte er die Messung.
- **Der Raspberry Pi Pico** `U3` führt den Ablauf ([Programm](../firmware/README.md)). Aus starker und schwacher Speisung rechnet er Kennspannung und Widerstand aus. So erkennt er HomeMY sicher und misst die Temperatur am Akku auf 2,6 °C genau, auch wenn viel Strom durch das Minus fließt.
- **Messmodul INA228** misst Strom und Spannung von Akku + auf weniger als 0,1 % genau. **Die Brücke `VBUS` auf dem Modul bleibt offen**, wie geliefert. Adafruits Anleitung schlägt vor, sie zu schließen; hier umginge sie das Relais.
- **Bei einem Kurzschluss** am Kontakt bricht das Netzteil ein. `D10` und `C6` versorgen den Pico trotzdem noch rund 0,3 s, er schaltet nach 50 ms ab. Bleibt das Netzteil länger aus, geht auch er aus. Die Versuche zählt er deshalb in seinem Flash: nach dreien zehn Minuten Ruhe.
- **Zwei Thermoschalter** (70 °C) sitzen an den Kontakten S+ und Minus, in Reihe in der Leitung R. Wird ein Kontakt heiß, trennt die Hardware.
- `R28` und `D8` bleiben leer. Sie kommen nur hinein, wenn das Ladegerät ohne Akku keine Spannung ausgibt.
- `Q3` braucht mit dem 2-A-Ladegerät keinen Kühlkörper. Mit einem für 5 A bräuchte er einen kleinen zum Aufstecken, höchstens 25 K/W; dafür sind 23 × 11 mm frei.

![Ein- und Ausschalten, gerechnet mit ngspice](schalten.png)

## Ladebaustein

Der Ladestrom läuft durch Relais `K1`, Diode `D1`, Stromsensor `U1` und Sicherung `F1` in den Akku.

- **Zwei unabhängige Sperren gegen Strom aus dem Akku:** `K1` ist offen, solange die Station kein Netz + liefert, und `D1` lässt Strom nur in den Akku. Die Station prüft beide einzeln.
- **Sicherung `F1`**, 8 A träge, fest eingelötet. Sie trennt 1500 A bei 150 V Gleichspannung und löst nur aus, wenn auf der Platine etwas durchgebrannt ist.
- **Zweite Abschaltung** ohne Programm: `U2` misst am Akku und öffnet `K1` über 42,6 V (42,1 bis 43,1 V mit allen Toleranzen). Er öffnet es auch unter 25,8 V, und dadurch auch, wenn `R3` oder `R4` bricht. `R5` und `R12` liegen doppelt: Bricht einer, verschiebt sich die Grenze nur auf 42,9 V. Einen so leeren Akku lädt man einmal direkt am Ladegerät, mit Aufsicht.
- **Ein Thermoschalter am Akku** (`J4`, 45 °C) öffnet `K1` ebenfalls ohne Programm. Die Station misst die Temperatur über den Kontakt R, und Schmutz dort lässt den Akku kälter aussehen.
- **`D8` vor dem Wandler:** Dessen Kondensator hielte sonst Streifen und Relais nach dem Abschalten noch Sekunden unter Spannung.
- **Drei Optokoppler** verbinden ihn mit einem zweiten Pico am USB des Rechners: Laden beenden (`STOP`), Relais offen halten (`HOLD`) und „die Station liefert“ (ab rund 13,5 V an Netz +). Ohne Rechner bleibt alles auf „laden erlaubt“.
- **Drei getrennte Gruppen:** Ladekreis, PMU (`J1`) und Rechner. Zwischen ihnen liegen nur `U1` und die Optokoppler. Auch die zwei Fühler am Akku gehören zu verschiedenen Gruppen, deshalb sind sie bis 1500 V isoliert. Der Thermoschalter hat ein isoliertes Gehäuse.

## Weiche

Zwei Doppeldioden. Die Station liefert 43,0 V, der Akku höchstens 42 V. Schaltet die PMU `J9` ab, sperrt `U1` den Wandler der Station, und HomeMY geht ganz aus. Unterwegs kostet `D1` bei 60 W rund 1,1 W Wärme, bei voller Last 3,1 W; sie braucht einen Kühlkörper. Ihre Kühlfahne ist isoliert, sonst läge dort Akkuspannung. Rechts sitzt nur der 12-V-Wandler an einer Schraubklemme. Der 5-V-Wandler (`X5`) und der Fernschalter (`X6`) haben zwei verschiedene Stecker, damit niemand etwas vertauscht: `D2` hat keinen Kühlkörper und würde am 12-V-Wandler zu heiß.

Das Minus von `J9` und `J10` bleibt getrennt, wie auf der PMU. Das Minus des 24/48 hängt nur an `J9`.

## Platinen

![Stationsplatine](plaene/homemy_stationsplatine_platine.png)

| Platine | Maße | Dateien zum Bestellen | Was wohin gelötet wird |
| --- | --- | --- | --- |
| Stationsplatine | 150 × 100 mm | [zip](fertigung/homemy_stationsplatine.zip) | [Plan](plaene/homemy_stationsplatine_bestueckung.svg) |
| Ladebaustein | 126 × 120 mm | [zip](fertigung/homemy_ladebaustein.zip), [Bild](plaene/homemy_ladebaustein_platine.png) | [Plan](plaene/homemy_ladebaustein_bestueckung.svg) |
| Weiche | 100 × 70 mm | [zip](fertigung/homemy_weiche.zip), [Bild](plaene/homemy_weiche_platine.png) | [Plan](plaene/homemy_weiche_bestueckung.svg) |

Auf Station und Ladebaustein steht „3“, auf der Weiche „2“: An ihr änderte die letzte Runde nur einen Stecker. Zwei Lagen, 1,6 mm dick, 35 µm Kupfer, das ist bei allen Herstellern das Übliche. Die Prüfung von KiCad findet keinen Fehler, und jeder Anschluss stimmt mit dem Schaltplan überein. Zwischen den getrennten Gruppen bleiben überall mindestens 3 mm frei, auch das prüft KiCad. Die Wege für 5,5 A werden rund 10 bis 20 K warm (gerechnet nach IPC-2221). Dieselben Werkzeuge, mit denen ein Prüfer die erste Fassung gemessen hat, finden in den Fertigungsdaten der dritten keinen Kurzschluss, kein offenes Netz und keine Abweichung vom Schaltplan.

**Der Akku auf dem Ladebaustein.** Ein Kurzschluss vor der Sicherung risse mehrere hundert Ampere. Deshalb:

- mindestens 2 mm Abstand zu allem anderen, als Regel in KiCad und noch einmal nachgemessen; enger ist es nur an den Beinen von `D1`,
- oben kein fremdes Kupfer unter Sicherung und Kühlkörpern, denn Lack allein trennt nicht sicher,
- ein eigener Stecker `X2` (XT30), damit niemand den Akku an die Klemme des Wandlers schraubt oder verpolt. Am Akkukabel sitzt die Buchse; ihre Polung messen, **bevor** sie zum ersten Mal steckt.

**Kühlkörper:** Fischer SK 104 25,4 **STS** mit zwei Lötstiften (`KK1`, `KK2`). Nicht STC, der ist für Federklammern und hat kein Loch zum Schrauben. Zuerst das Bauteil im oberen Loch mit M3 anschrauben, dann beides zusammen einlöten und die Beine kürzen: Ihre breiten Schultern stehen danach rund 2 mm über der Platine. `Q1` der Station bekommt Isolierscheibe und Isolierbuchse. Die Dioden haben isolierte Gehäuse und brauchen nur etwas Wärmeleitpaste.

**Befestigen nur mit Kunststoff.** Metall könnte das Lademinus mit dem Gestell verbinden. Um jedes Schraubloch sind 4 mm, am Rand der zwei Platinen im Roboter 3 mm frei von Kupfer. Unten stehen die Stifte des Relais rund 4 mm heraus, deshalb 10 mm hohe Abstandshalter und eine isolierende Zwischenlage.

**Beim Löten** liegende Teile 1 mm über die Platine setzen: Ihre blanken Beine laufen über die Minusfläche.

**Beim Einbauen** das USB-Kabel jedes Pico mit einem Kabelbinder durch die zwei Löcher daneben festhalten, sonst hängt es nur an seiner kleinen Buchse. Beim Stecken eines XT30 die Platine von unten stützen, er braucht bis zu 3,5 kg Druck.

**Noch kein Mensch mit Erfahrung im Platinenbau hat sie angesehen.** Vor dem Bestellen sollte das geschehen, zusammen mit den Messungen unten.

**Papierprobe:** [`plaene/papierprobe.pdf`](plaene/papierprobe.pdf) zeigt alle drei Platinen in Originalgröße. Zuerst die Bauteile kaufen, mit „100 %“ drucken, die zwei Linien nachmessen und die echten Teile auf die Löcher legen, vor allem Relais, Klemmen, XT30, Sicherung, Kühlkörper und die Buchsenleisten des Pico. Erst wenn alles passt, die leeren Platinen bestellen. Neu erzeugt wird der Ausdruck mit [`papierprobe.py`](papierprobe.py).

**Fertigen lassen und selbst löten.** Ohne metallisierte Löcher ginge es nicht: Relais, Klemmen und Buchsenleisten verdecken ihre oberen Lötstellen. Zuerst die zwei flachen Teile des Ladebausteins (`U1`, `U2`) mit Heißluft auf die noch leere Platine; `U1` braucht mehr Wärme, seine Akku-Anschlüsse hängen an breitem Kupfer. Danach von niedrig nach hoch.

## Gerechnet

[`rechnung/auslegung.txt`](rechnung/auslegung.txt) mit allen Toleranzen, [`rechnung/schalten.txt`](rechnung/schalten.txt) für das Schalten. Das Wichtigste:

| Frage | Ergebnis |
| --- | --- |
| Erkennt die Station HomeMY sicher? | von 0 bis 50 °C jedes von 200.000 gerechneten Exemplaren |
| Kann ein nasser Finger, ein Draht oder Metall in Wasser ihn vortäuschen? | nein. Finger und Draht haben keine Kennspannung, nasses Metall braucht Millisekunden, um dem Strom zu folgen |
| Ist der Messpunkt nach dem Umschalten schnell genug? | ja, nach 0,3 ms fehlen bei 0 °C höchstens 1,6 mV, erlaubt sind 15. In der zweiten Fassung waren es 295 mV |
| Wie genau ist die Temperatur am Akku? | auf 2,6 °C, auch wenn der Strom im Minus 250 mV abfallen lässt. Ein Übergangswiderstand am Kontakt R käme dazu: 500 Ω machen 6 °C |
| Schließt das Relais ohne Strom? | ja, 0 A. Ohne `R31` wären es über 100 A |
| Zieht das Relais immer an? | ja, mindestens 22,4 V an der Spule, nötig sind bei 60 °C 20,2 V |
| Was passiert bei einem Kurzschluss am Kontakt? | 12,5 A für höchstens 60 ms, in `Q1` 8 J; der Pico behält über 20 V |
| Erreicht der Akku 95 %? | ja. Am Ende fließen je nach Ladegerät (41,8 bis 42,2 V) noch 0,7 bis 1,5 A |
| Was wird warm? | bei voller Last und 60 °C im Gehäuse höchstens 117 °C im Kristall (`D8`), erlaubt sind 175 °C |
| Geht die Versorgung durch die Station auch bei leerem Akku an? | ja, mit 33 V an `J9` fließen mindestens 6,9 mA durch den Fernschalter, nötig sind bei 60 °C höchstens 5,5 mA |

## Vor dem Löten messen

1. **Ladegerät:** Spannung ohne Akku, Belegung des XLR-Steckers.
2. **Akku:** Belegung der Ladebuchse, und die Polung am fertigen Kabel mit der XT30-Buchse.
3. **`D6` (LM385B):** Blick auf die flache Seite, Beine nach unten: frei, Kathode, Anode. Falsch herum zeigt sie 0,6 statt 1,235 V.
4. **Leuchtdiode an `J2`:** Die Reihenfolge der Beine ist je nach Hersteller verschieden.

## Quellen

Fischer Elektronik, Katalogseite A 106 ([SK 104](https://asset.conrad.com/media10/add/160267/c1/-/de/000187976DS01/datasheet-187976-fischer-elektronik-sk-104-381-sts-pin-heat-sink-11-kw-l-x-w-x-h-381-x-349-x-127-mm-to-220-sot-32.pdf)), AMASS [XT30UPB](https://atta.szlcsc.com/upload/public/pdf/source/20230412/7B5DFEF57C9EA5273853390C734B3AC5.pdf) und JST [VH](https://docs.rs-online.com/422a/0900766b8082f571.pdf) (10 A, 250 V), abgerufen 2027-01-02.

Datenblätter, abgerufen 2027-01-01: Infineon [IRF4905](https://www.infineon.com/dgdl/irf4905pbf.pdf?fileId=5546d462533600a4015355e329b1197e), [IRF5210](https://www.infineon.com/dgdl/irf5210pbf.pdf?fileId=5546d462533600a4015355e35c8c1a2b); ST [STPS20H100C](https://www.st.com/resource/en/datasheet/stps20h100c.pdf) DS1216; TI [TMCS1108](https://www.ti.com/lit/ds/symlink/tmcs1108.pdf), [TPS3701](https://www.ti.com/lit/ds/symlink/tps3701.pdf), [LM385-1.2](https://www.ti.com/lit/ds/symlink/lm385-1.2.pdf), [LM393](https://www.ti.com/lit/ds/symlink/lm393.pdf), [INA228](https://www.ti.com/lit/ds/symlink/ina228.pdf); [Finder Serie 40](https://cdn.findernet.com/app/uploads/S40EN.pdf); [Traco TSR 1](https://www.tracopower.com/sites/default/files/products/datasheets/tsr1_datasheet.pdf); [Raspberry Pi Pico](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf); Panasonic [AQY212EH](https://www.farnell.com/datasheets/1795425.pdf) ASCTB126E; Schurter [SPT 5x20 Pigtail](https://www.farnell.com/datasheets/1832502.pdf). Abgerufen 2027-01-02: Vishay [NTCALUG02A](https://www.farnell.com/datasheets/3176027.pdf) 29094 (4,7 kΩ, 1 %, 3984 K, 1500 V~ gegen die Öse), Sharp PC817XxNSZ1B OP18002EN (Rang C: 200 bis 400 %), Diotec BC546 vom 2026-03-30 (65 V, Beine Kollektor, Basis, Emitter), Vishay P6KE und 1N4728A bis 1N4761A. Kühlkörper Fischer SK 104 25,4: 14 K/W nach [RS](https://uk.rs-online.com/web/p/heatsinks/0577596), das Blatt des Herstellers fehlt noch.

Preise in der Stückliste sind grob, belegt sind nur Netzteil, Wandler, Stromsensor (1,76 € ohne Steuer, DigiKey), Messmodul (12,71 bis 22,50 €) und Federkontakt (rund 8 €, Bürklin).
