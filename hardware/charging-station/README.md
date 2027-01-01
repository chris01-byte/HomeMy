# Ladestation für HomeMY

**Stand: Konzept vom 2027-01-01. Nichts gebaut, nichts gekauft, nichts gemessen.** Weiter geht es erst nach den Antworten des Eigentümers (unten).

Entschieden ist schon: HomeMY fährt selbst in die Station, lädt über Kontakte, die Station hört bei rund 95 % auf ([Entscheidung](../../docs/decisions/2026-12-06-autonomous-charging-and-charge-detection.md)).

## Empfehlung

**Variante A:** eine flache Station an der Wand. HomeMY fährt vorwärts heran. Vorn an seiner Wanne sitzen drei waagerechte Metallstreifen, in der Station drücken Federstifte dagegen. Dazu ein fertiges Ladegerät mit **5 A statt 2 A**, sofern der Akkuhersteller zustimmt. Kosten grob **210 bis 330 €**. Trifft HomeMY in der Simulation und später im Versuch zuverlässig auf 15 mm genau, ist Variante B die bessere Kontaktstelle; Schaltung und Anfahrt bleiben dieselben.

![Skizze der drei Varianten und der Schaltung](skizze.svg)

## Die drei Varianten

| | A Streifen an der Wand | B fertiger Ladestecker | C Bodenplatte |
| --- | --- | --- | --- |
| Kontakte | drei breite Streifen am Roboter, Federstifte in der Station | Stecksystem von TE Connectivity für kleine Roboter, schwimmend gelagert | Platte am Boden, Abnehmer unter dem Roboter |
| Erlaubter Versatz zur Seite | rund ±40 mm (gerechnet) | mindestens ±15 mm [1] | je nach Platte |
| Erlaubte Schräge | rund 3° mit gefedertem Träger (Ziel) | rund 5° [1] | groß |
| Belastbarkeit | Stifte mit 30 A Nennstrom erhältlich [2]; die ganze Kontaktstelle müssen wir selbst prüfen | bis 50 A, mindestens 12.000 Steckvorgänge [1] | RoboPad: 100 A, über 100.000 Vorgänge [3] |
| Kinder, Haustiere, Schmutz | Kontakte senkrecht, in der Station zurückgesetzt | berührgeschützt laut Anbieter [1]; am besten | liegt offen am Boden: Wasser, Krümel, Münzen, Pfoten |
| Schwachpunkt | Eigenbau, Abnutzung unbekannt | Genauigkeit; Steckkraft nicht angegeben | Rampe: Die Stützrollen haben nur 30 mm Durchmesser |
| Kosten grob | **210–330 €** | **370–450 €** | **rund 600 € oder mehr** |
| Urteil | **empfohlen** | zweite Wahl, guter Rückfallweg | nicht empfohlen |

Laden ohne Kontakte (induktiv) habe ich nicht weiter verfolgt, weil Kontakte entschieden sind.

**Woraus sich die Kosten ergeben.** Nur die Preise mit Quelle sind belegt, der Rest ist geschätzt:

| Teil | A | B | C |
| --- | --- | --- | --- |
| Ladegerät 42 V, 5 A, vom Akkuhändler [4] | 69 € | 69 € | 69 € |
| Kontakte beider Seiten | 40–80 € geschätzt | 203 € [1] | über 400 €: allein der Abnehmer stand mit 326 £ im Handel [5] |
| Elektronik der Station | 40–70 € geschätzt | gleich | gleich |
| Schutz und Stromsensor am Akku | 40–80 € geschätzt | gleich | gleich |
| Gehäuse (gedruckt), Kabel | 20–30 € geschätzt | gleich | gleich |

## Warum vorwärts und warum Streifen

- Der kleine LiDAR sitzt vorn und schaut in 15 bis 16 cm Höhe hinaus. Die Station zeigt ihm dort eine Kerbe mit fester Form, an der er Ort und Winkel abliest. Hinten sähe auch der L2 nichts.
- Die Räder sitzen vorn. 2° Schräge verschieben die Nase nur um 4 mm, das Heck um 10 mm (gerechnet aus der [Geometrie](../../docs/knowledge/robot-geometry.md)).
- Waagerechte Streifen verzeihen seitlichen Versatz von selbst. Nötig ist nur die richtige Höhe, und die ist auf ebenem Boden fest. Alle Streifen liegen unter 13 cm, das Sichtfeld von 14 bis 25 cm bleibt am Roboter frei.
- Nav2 bringt HomeMY nur auf 15 cm genau vor die Station. Den letzten Meter fährt ein eigenes Programm nach der Kerbe, aufgebaut wie die [Tischanfahrt](../../contracts/ros/table-approach.md), deren Ablauf erprobt ist (in der Simulation).

Nach dem Laden fährt er gerade zurück, bevor er dreht. Vor der Station muss deshalb dauernd eine Fläche von rund **1,5 m Tiefe und 0,9 m Breite** frei sein (geschätzt, wird in der Simulation geprüft).

## Warum 5 A

Der Roboter braucht an der Station selbst Strom. Beim Laden geht das vom Ladegerät ab. Gerechnet von 20 auf 95 % (473 Wh, im Mittel 38,5 V, ohne Verluste und ohne das langsamere Ende):

| Roboter verbraucht | mit 2 A | mit 5 A |
| --- | --- | --- |
| ausgeschaltet | 6 h | 2,5 h |
| 25 W, Rechner im Leerlauf | 9 h | 2,8 h |
| 65 W | 39 h | 3,7 h |
| 95 W, Rechner und L2 voll belastet | **wird leerer** | 4,8 h |

Ob der Akku 5 A verträgt, ist **nicht belegt**. Der Händler bietet das Gerät „für 36V Lithium-Ionen Akkus“ an und zeigt es auf der Seite des Akkus unter „Kunden kauften dazu“. Dort steht aber auch: „Laden Sie den Akku immer mit dem mitgelieferten Ladegerät“ [4]. Die Händlerseite nennt für das 5-A-Gerät weder Prüfzeichen noch Schutzklasse; beides wird vor einem Kauf geklärt. Ohne ein klares Ja bleibt es bei 2 A, und HomeMY muss beim Laden schlafen oder aus sein.

## Schutz

**In der Station**
1. Die Kontakte sind spannungslos. Erst wenn die Erkennung den Roboter sicher meldet, schaltet ein Relais ein. Beim Abfahren trennt die Erkennung zuerst, dann erst lösen sich die Ladekontakte; so entsteht kein Funke.
2. Zur Erkennung dient ein Temperaturfühler mit Diode am Akku, angeschlossen über den dritten Streifen mit höchstens 5 V. Die Station merkt damit auch, ob der Akku zwischen 0 und 45 °C hat. Münze, Draht und Wasser sollen an der Diode auffallen, weil sie in beide Richtungen leiten. Das ist zu prüfen.
3. Ende bei rund 95 %, mit einer Schwelle, die erst am echten Akku gemessen wird. Dazu eine Höchstzeit.
4. Zweite, unabhängige Abschaltung bei rund 42,6 V mit eigenem Schalter.
5. An 230 V nur das fertige Netzteil.

**Am Roboter, unmittelbar am Ladeanschluss des Akkus**
1. Elektronische Sicherung mit Rückstromsperre, zum Beispiel Texas Instruments TPS26630: bis 60 V, einstellbar 0,6 bis 6 A, sperrt mit einem zusätzlichen MOSFET auch rückwärts [6]. Sie schaltet von selbst wieder ein oder nach dem Abdocken, niemand tauscht etwas.
2. Dahinter eine Sperrdiode als zweites, unabhängiges Teil. Fällt eines der beiden aus, sperrt das andere noch.
3. Stromsensor TMCS1108A2U statt des Pololu 5240: 100 mV/A, Nullpunkt 0,33 V, 3 bis 5,5 V, 100 V zulässige Spannung zwischen Messleitung und Signal [7]. Ladeleitung und Signal bleiben auf seiner Platine deutlich getrennt.
4. Lademinus bleibt überall getrennt von Minus und Gestell des Roboters.

**Widerspruch zu den Unterlagen.** Diese verlangen am Akku eine Schmelzsicherung. Der Eigentümer will keine, die Kunden tauschen müssen. Mein Vorschlag ersetzt sie durch die zwei Sperren oben. **Restrisiko:** Auf den wenigen Zentimetern zwischen Akku und Schutz wirkt bei einem Kurzschluss nur der Akku selbst, und ob sein Ladeanschluss innen abgesichert ist, ist unbekannt. Das Stück wird deshalb höchstens 5 cm lang und doppelt isoliert. Sagt der Hersteller „nicht abgesichert“, lege ich dem Eigentümer eine fest eingelötete Sicherung vor: Sie löst nur bei einem Defekt aus, der ohnehin in die Werkstatt gehört.

## Was noch offen ist

| Frage | Wer | Folge |
| --- | --- | --- |
| Erlaubter Ladestrom; Laden und Entladen zugleich; Ladeanschluss innen abgesichert; Spannung am Ladeanschluss ohne Ladegerät | Akkuhersteller, Anfrage unten | **Ohne Antwort steht das Konzept nicht fest.** Geht beides nicht zugleich, muss HomeMY beim Laden aus sein und kann die Station nicht selbst verlassen |
| Lademinus und Entlademinus im Akku verbunden? | Hersteller, sonst Messung | Der Aufbau hält sie so oder so getrennt |
| Standort, Platz davor | Eigentümer | Breite, Anfahrt |
| Reichen 20 % Restladung? Ein Hol-Auftrag dauerte in der Simulation bis 1042 s (Fahr-Sitzung), und der laufende wird noch beendet. 20 % sind 126 Wh; bei im Mittel 4 bis 19 A braucht er gerechnet rund 40 bis 200 Wh, dazu kommt der Weg | Messung des Verbrauchs, dann Eigentümer und PMU | Sonst greift vorher die Notbremse bei 33,0 V |
| Fährt HomeMY auch zur Station, wenn er nach einem gescheiterten Auftrag noch etwas in der Hand hält? | Eigentümer, vor dem Bau der Fahrt | Ablauf |
| Schwelle für 95 % | Messung am echten Akku mit laufendem Rechner | Abschaltung |

## Wünsche an die anderen Sitzungen

- **PMU** (am 2027-01-01 mit der PMU-Sitzung abgestimmt): Die Platine bleibt, wie sie ist. Der TMCS1108A2U passt ohne den bisherigen 47-kΩ-Widerstand an `J24`: bei 5 A liegen 0,83 V am ESP32, erlaubt sind beim Start höchstens 1,4 V, der Messbereich reicht bis rund 12,7 A (gerechnet von der PMU-Sitzung). Die Schwester A2B wäre ab 4,1 A im verbotenen Bereich, falls der ESP32 beim Laden neu startet. 100 nF direkt an den Sensor, Kabel bis rund 2 m. Die Grenzen in der Firmware ändert die PMU-Sitzung, sobald der Sensor feststeht.
- **Fahren** (Aufteilung am 2027-01-01 mit der Fahr-Sitzung abgestimmt): Sie reagiert auf „zur Ladestation“, fährt rund 1 m vor die Station und ruft dann `/dock_approach` auf, vor jeder anderen Fahrt `/dock_leave` (`DockRobot` und `UndockRobot` aus `src/homemy_docking`, Regeln wie bei der Tischanfahrt). Auch die Fahrfreigabe hält mit dem kleinen LiDAR Abstand. Die Ausnahme baut die Fahr-Sitzung: nur mit frischem Signal auf `/dock_approach/steers`, geradeaus, höchstens 0,05 m/s, nur auf der Breite der Station. Sie braucht von hier die Maße der Station als Kästen.
- **L2** (Antwort der L2-Sitzung vom 2027-01-01, gerechnet mit nachgebildetem L2, wenige Fahrten; Kasten 13 cm hoch, 10 cm tief, 40 cm breit): Ohne Ausnahme hält HomeMY 4,4 bis 4,7 cm vor der Station an. Die Wand 10 cm dahinter stört nicht.
  - **Vorschlag für die Ausnahme:** Das Andockprogramm meldet mindestens 5-mal je Sekunde, wo die Station steht. Der Filter des L2 lässt dann nur deren eigene Punkte weg (unter 15 cm Höhe, Breite plus 2 cm, ab 2 cm vor der Front). Nur beim An- und Abdocken und beim Stehen in der Station, geradeaus, höchstens 5 cm/s. Ohne Meldung gilt nach 0,5 s wieder der volle Schutz.
  - **Restrisiko:** Dünnes und Flaches direkt an den Kontakten, etwa Kabel oder **Finger**, sieht der L2 dann nicht. Deshalb begrenzt `homemy_docking` den Weg: Halt nach gemessener Strecke mit höchstens wenigen Millimetern Zugabe, sofort bei Kontakt und sobald die Räder nicht vorankommen. Die Federn der Kontakte müssen weich genug bleiben, um nichts einzuklemmen.
  - **Abdocken nach einem Neustart:** Der Riegel lässt dann nur gerade zurück, höchstens 45 cm, und braucht eine Meldung „vorn steht etwas“ wie `/table_approach/right_ahead`.
  - **Voraussetzung:** ein Ja des Eigentümers in der L2-Sitzung, am besten erst nach deren Schritt D2 mit dem echten Sensor. Bis dahin endet die Anfahrt in der Simulation 5 cm vor der Station.
- **Arme:** vor dem letzten Meter in Ruhelage hängen; vor dem Laden abgelegt melden.

## Nächste Schritte nach der Antwort

1. Anfahrt in der Simulation: wie genau trifft er, aus welchen Startlagen? Das entscheidet zwischen A und B.
2. Vertrag `contracts/hardware/charging-station.md`, Schaltplan, Stückliste mit Datenblättern.
3. Kontaktprobe auf dem Tisch mit Labornetzteil, ohne Akku und ohne Roboter.
4. Erst danach, mit Freigabe einer anwesenden Person, der Akku und zuletzt die Anfahrt.

**Rückfallweg:** Laden wie bisher, mit dem mitgelieferten Gerät am Akku, Roboter ausgeschaltet.

## Anfrage an den Akkuhersteller

Zum Kopieren; abschicken kann sie nur der Eigentümer.

> Guten Tag, wir laden Ihren Akku Art. 36175 (36 V, 17,5 Ah, 10S7P) in einem Gerät und bitten um Auskunft:
>
> 1. Mit welchem Strom darf er höchstens geladen werden? Ist Ihr Ladegerät 42 V / 5 A (Art. 425AXLR) dafür freigegeben?
> 2. Darf er geladen werden, während am Entladeanschluss ein Gerät mit bis zu 100 W läuft?
> 3. Ist der Ladeanschluss innen abgesichert, und liegt dort ohne Ladegerät Spannung an?
> 4. Sind Lademinus und Entlademinus innen verbunden?
> 5. Bei welcher Spannung und welcher Temperatur beendet das BMS das Laden?
> 6. Welche Prüfzeichen hat das 5-A-Ladegerät, und ist sein Ausgang vom Schutzleiter getrennt?
>
> Bitte senden Sie auch die Datenblätter von Akku und Ladegerät. Vielen Dank.

## Quellen (abgerufen 2027-01-01)

1. TE Connectivity, Blind-Mating Mobile Charging Connectors, [DigiKey](https://www.digikey.be/en/product-highlight/t/te-connectivity-amp/blind-mating-mobile-charging-connectors): Versatz mindestens ±15 mm seitlich und ±10 mm in der Höhe; Sätze 2400405-1 (Roboter) 102,60 € und 2400406-1 (Station) 99,94 €. Aus einer Zusammenfassung der Seite, das Datenblatt ist noch zu lesen; Mengenstaffel und Steuer sind unklar.
2. INGUN HSS-120, zum Beispiel [HSS-120 306 230 A 3005](https://ingun.com/media/f0/df/d5/1752271719/INGUN_HSS-120_306_230_A_3005_HSS-120-0117_EN_Datasheet.pdf): 30 A, 5,3 mm größter Federweg. Aus dem Suchergebnis, Preis nur auf Anfrage.
3. [RoboPad Datasheet](https://www.bipom.com/documents/roboteq/robopads_datasheet.pdf), Version 1.0, S. 1.
4. Akkushop-24: [Akku](https://www.akkushop-24.de/Lithium-Ionen-Akkupack-36V-175Ah-50A-inkl-50A-BMS-fuer-Scooter-Pedelec-Roller) und [Ladegerät 42 V 5 A](https://www.akkushop-24.de/Akku-Ladegeraet-42V-5A-XLR-3Pin-fuer-36V-Li-Ionen-Akkus-E-Bike-Pedelec-E-Roller-E-Scooter), 69,00 € mit Steuer.
5. RobotShop UK, RoboPad Collector, 326,41 £; nur aus dem Suchergebnis, die Seite war nicht mehr erreichbar.
6. Texas Instruments, [TPS2663](https://www.ti.com/lit/ds/symlink/tps2663.pdf), SLVSE94G, S. 1 und Abschnitt 6.
7. Texas Instruments, [TMCS1108](https://www.ti.com/lit/ds/symlink/tmcs1108.pdf), SBOSA36A, Tabelle der Empfindlichkeiten und Abschnitt 9.
