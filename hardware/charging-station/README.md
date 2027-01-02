# Ladestation für HomeMY

**Stand 2027-01-02: fertig ausgearbeitet und gerechnet, nichts gebaut, nichts gekauft, nichts gemessen.** Unabhängige Prüfer haben die Platinen in zwei Runden nachgerechnet und beide Male schwere Fehler gefunden ([Bericht](elektronik/PRUEFBERICHT.md)). Hier steht die dritte Fassung, in der sie behoben sind. Der Eigentümer hat das Konzept angenommen ([Entscheidung mit Begründung](../../docs/decisions/2027-01-01-charging-station-with-a-supply-of-its-own.md)).

![Die Station von vorn](mechanik/station.png)

## Wie es funktioniert

**In der Station läuft der Rechner vom Netzteil, und der Akku wird nur geladen**, wie beim Notebook. In der Station stecken zwei fertige Netzteile: das mitgelieferte Ladegerät nur für den Akku und ein zweites für Rechner, Sensoren und Licht.

| Was | Wie |
| --- | --- |
| Hinfahren | Hat HomeMY nichts zu tun oder ist der Akku schwach, fährt er selbst hin. Er kommt vorwärts, sieht sich die Stelle an, dreht sich um und setzt die letzten 25 bis 35 cm zurück ([Entscheidung](../../docs/decisions/2027-01-02-into-the-station-backwards.md)). Dabei richtet er sich an der Kerbe der Station aus |
| Laden | 42 V und 2 A. Von 20 auf 95 % in rund 7 Stunden, egal wie viel der Rechner arbeitet |
| Warten | Er kann tagelang dort stehen und nutzt den Akku dabei kaum ab: 0,02 statt 0,6 bis 1,6 Vollzyklen am Tag |
| Auftrag beim Laden | Er beendet das Laden selbst und fährt nach rund 8 Sekunden vorwärts los |
| Stromausfall | Der Akku übernimmt ohne Unterbrechung |
| App | zwei Schalter: „beim Laden eingeschaltet bleiben“ und „ohne Auftrag zur Station“ |

![Stromfluss, Andocken, Kontaktfeld](skizze.svg)

## Die Teile

| Teil | Wo | Stand |
| --- | --- | --- |
| [Vertrag](../../contracts/hardware/charging-station.md) | Maße, Spannungen, Abläufe, Fehler, ROS-Schnittstelle | fertig, mit den Sitzungen für PMU, Fahren und L2 abgestimmt |
| [Elektronik](elektronik/README.md) | drei Platinen, Schaltplan, Stückliste, Daten zum Bestellen | dritte Fassung nach zwei Runden [Durchsicht](elektronik/PRUEFBERICHT.md), KiCad ohne Fehler |
| [Programme](firmware/README.md) | Station und Ladebaustein, je ein Raspberry Pi Pico | dritte Fassung, 50 Tests mit nachgebildeter Station |
| [Mechanik](mechanik/README.md) | Gehäuse, federnde Kontakte, Kontaktfeld am Roboter | gezeichnet, Dateien zum Drucken liegen bei |
| [Andocken](../../src/homemy_docking/README.md) | Programm im Roboter | fertig, rückwärts neu geschrieben, 66 Tests mit nachgebildetem Roboter. Mit der ganzen Robotersoftware in der Simulation dockte er 4 von 4 Mal an, ohne etwas zu berühren (ohne L2, Fahr-Sitzung, 02.01.2027) |
| [Prüfplan](PRUEFPLAN.md) | vom Multimeter bis zur ersten Anfahrt | acht Stufen, keine begonnen |

**Noch nicht getan:** Der Auftrag „zur Station“, die Knöpfe in der App und die Ausnahme in der Fahrfreigabe sind fertig und kommen mit einem eigenen Pull Request der Fahr-Sitzung. Die Ausnahme im L2 (L2-Sitzung) fehlt noch, mit ihm gibt HomeMY nach dem Umdrehen auf. Bis dahin hält HomeMY 5 cm vor den Kontakten an.

## Sicherheit

| Gefahr | Schutz, von außen nach innen |
| --- | --- |
| Kinder, Haustiere, Münzen, Wasser | Ohne HomeMY sind die Kontakte spannungslos, auch wenn ein Bauteil der Station defekt ist: Transistor und Relais sperren unabhängig, und die Station prüft beide bei jedem Andocken und beim Laden alle 30 Minuten. Ein nasser Finger oder Metall in Wasser gilt nicht als HomeMY (gerechnet, zu messen). An der Erkennung liegen höchstens 3,4 V und 0,5 mA |
| Heiße oder nasse Kontakte beim Laden | zwei Thermoschalter (70 °C) an den Kontakten trennen ohne Programm; was zwischen den Kontakten leitet, findet die Prüfung alle 30 Minuten; schlechtes Minus meldet die Station |
| Überladen | Ladegerät regelt auf 42,0 V; HomeMY und Station beenden das Laden bei rund 95 %; Höchstzeit; eine Schaltung ohne Programm trennt am Akku bei 42,6 V (±0,5 V), auch wenn ein Widerstand ihres Messteilers bricht; BMS |
| Strom aus dem Akku an den Kontakten | zwei unabhängige Sperren direkt am Ladeanschluss, Relais und Diode. Auch sie werden bei jedem Andocken einzeln geprüft |
| Zu kalt, zu heiß | geladen wird nur zwischen 0 und 45 °C, geprüft von der Station und vom Rechner, jeder mit eigenem Fühler; dazu ein Thermoschalter am Akku, der ohne Programm trennt |
| Kurzschluss am Akku | eine fest eingelötete Sicherung auf dem Ladebaustein; kein fremdes Kupfer unter ihr und im Umkreis von 2 mm |
| Losfahren unter Strom | Die PMU sperrt die Räder, solange die Station HomeMY versorgt. Erst schaltet die Station ab, dann fährt er |
| Lademinus am Gestell | Alle Verbindungen zum Roboter sind getrennt: Wandler, Stromsensor, Optokoppler |
| 230 V | nur die zwei fertigen, geprüften Netzteile |

**Keine Schmelzsicherung, die Kunden tauschen müssten.** Die eine auf dem Ladebaustein löst nur aus, wenn die Platine selbst defekt ist, dann braucht es ohnehin eine neue. **Restrisiko:** Auf den höchstens 5 cm zwischen Akku und Ladebaustein schützt nur der Akku selbst. Ob sein Ladeanschluss innen abgesichert ist, weiß der Händler.

## Kosten

Rund **420 €** nach [Stückliste](elektronik/stueckliste.csv), davon 67 € für das Netzteil und 69 € für den Wandler (belegt), der Rest teils geschätzt. Das Ladegerät ist vorhanden. Dazu kommen Druckmaterial für rund 1 kg und der Versand.

Strom: 25 bis 50 W rund um die Uhr sind 270 bis 540 kWh im Jahr, bei 35 ct also 95 bis 190 €. Dafür lohnt sich der Schalter in der App.

## Was der Eigentümer noch entscheidet

| Frage | Ohne Antwort gilt |
| --- | --- |
| Gibt das Ladegerät ohne Akku rund 42 V aus, und wie sind Stecker und Ladebuchse belegt? (Multimeter, [Prüfplan](PRUEFPLAN.md) Stufe 0) | vorher nichts bestellen |
| Kommt HomeMY mit weniger als 33 V an: Soll er anbleiben, solange ihn die Station versorgt? | Die PMU schaltet ihn aus wie überall, geladen wird trotzdem |
| „Beim Laden aus“ und „ohne Auftrag zur Station“ zugleich: Soll er sich nur ausschalten, wenn es etwas zu laden gibt? | ja, unter 85 % |
| Wie lange wartet er ohne Auftrag, ehe er hinfährt? | 2 Minuten |
| Soll er hinfahren, wenn er noch etwas in der Hand hält? | nein, er meldet es. Platz wäre vorn da, seit er rückwärts andockt. Aber beim Laden haben die Arme keinen Strom und hängen: Ein voller Becher liefe aus |
| Testzeit ohne PMU: Beim Laden sperrt dann nur die Software die Räder | Station dort nur unter Aufsicht |

## Nächste Schritte

1. Stufe 0 des Prüfplans: messen, was nichts kostet.
2. Der Eigentümer sieht die drei Platinen selbst an, er hat schon Platinen gefertigt und repariert.
3. Bauteile kaufen, dann die [Papierprobe](elektronik/plaene/papierprobe.pdf) in Originalgröße: Passt jedes Teil auf seine Löcher?
4. Die leeren Platinen fertigen lassen; gelötet wird selbst. Dazu drucken, zuerst einen Schlitten zur Probe.
5. Prüfplan Stufe 1 bis 8, jede mit Freigabe einer anwesenden Person.

**Rückfallweg:** Laden wie bisher, mit dem mitgelieferten Gerät am Akku, Roboter ausgeschaltet.

## Warum nicht einfacher?

Ein einziges stärkeres Ladegerät für alles wäre rund 150 € günstiger. Aber der Rechner liefe dann beim Warten vom Akku: Der würde immer wieder leer und wieder voll, und für 289 € wäre er nach ein bis zwei Jahren verbraucht. Mit 2 A und voller Rechenlast würde er sogar in der Station leer. Außerdem erlaubt der Händler nur das mitgelieferte Ladegerät [1]. Gerechnet mit [`rechnung/laden.py`](rechnung/laden.py).

Der fertige Stecker von TE [2] ist 115 mm hoch, muss auf ±0,5 mm genau stehen und kostet mit Kontakten rund 280 €. Die eigenen Kontakte erlauben 40 mm Versatz. Von 5000 gerechneten Anfahrten ([`rechnung/anfahrt.py`](rechnung/anfahrt.py)) traf keine daneben.

## Anfrage an den Akkuhändler

Zum Kopieren; abschicken kann sie nur der Eigentümer. Sie hält nichts auf, klärt aber die Restrisiken.

> Guten Tag, wir laden Ihren Akku Art. 36175 (36 V, 17,5 Ah, 10S7P) mit dem mitgelieferten Ladegerät in einem Gerät und bitten um Auskunft:
>
> 1. Darf der Entladeanschluss eingeschaltet bleiben, während geladen wird? Es fließt dort weniger als 1 W. Wie wäre es bei 100 W?
> 2. Ist der Ladeanschluss innen abgesichert, und liegt dort ohne Ladegerät Spannung an?
> 3. Sind Lademinus und Entlademinus innen verbunden?
> 4. Bei welcher Spannung und welcher Temperatur beendet das BMS das Laden? Schützt es auch am Entladeanschluss vor zu hoher Spannung?
> 5. Mit welchem Strom darf der Akku höchstens geladen werden? Ist Ihr Ladegerät 42 V / 5 A (Art. 425AXLR) dafür freigegeben?
>
> Bitte senden Sie auch die Datenblätter von Akku und Ladegerät. Vielen Dank.

## Quellen (abgerufen 2027-01-01)

1. Akkushop-24: [Akku](https://www.akkushop-24.de/Lithium-Ionen-Akkupack-36V-175Ah-50A-inkl-50A-BMS-fuer-Scooter-Pedelec-Roller) („Laden Sie den Akku immer mit dem mitgelieferten Ladegerät“), [Ladegerät 42 V 5 A](https://www.akkushop-24.de/Akku-Ladegeraet-42V-5A-XLR-3Pin-fuer-36V-Li-Ionen-Akkus-E-Bike-Pedelec-E-Roller-E-Scooter).
2. TE Connectivity: Zeichnung C-2400405 Rev. A, Produktspezifikation 108-160493 Rev. B, Anwendungsspezifikation 114-160271. Preise: DigiKey.
3. Mean Well, [OWA-200E](https://www.meanwell.com/Upload/PDF/OWA-200E/OWA-200E-SPEC.PDF) vom 2024-10-16: 24 V, 199 W, Schutzklasse II, IP67, EN 60335-1, mit Netzstecker. Preise aus der Suche: 47,60 CHF ohne Steuer bis 71,90 CHF.
4. Victron, [Orion-Tr isolated](https://www.victronenergy.com/upload/documents/Datasheet-Orion-Tr-DC-DC-converters-isolated-100-250-400W-EN.pdf): Eingang 16 bis 35 V, Ausgang 40 bis 60 V, 2,5 A, 115 W bei 40 °C, 200 V Trennung. Preise aus der Suche: 59,50 bis 68,78 € mit Steuer.

Alle übrigen Datenblätter stehen bei [Elektronik](elektronik/README.md#quellen) und [Mechanik](mechanik/README.md#kleinteile).
