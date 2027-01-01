# Ladestation für HomeMY

**Stand: Konzept am 2027-01-01 vom Eigentümer angenommen ([Entscheidung](../../docs/decisions/2027-01-01-charging-station-with-a-supply-of-its-own.md)), wird ausgearbeitet. Nichts gebaut, nichts gekauft, nichts gemessen.**

Vom Eigentümer entschieden:

- HomeMY fährt selbst in die Station und lädt über Kontakte, bei rund 95 % ist Schluss ([2026-12-06](../../docs/decisions/2026-12-06-autonomous-charging-and-charge-detection.md)).
- Beim Laden bleibt er eingeschaltet und kann danach selbst losfahren. In der App lässt sich das umschalten ([2027-01-01](../../docs/decisions/2027-01-01-on-while-charging.md)).
- Hat er nichts zu tun, fährt er von selbst in die Station. Auch das lässt sich in der App umschalten ([2027-01-01](../../docs/decisions/2027-01-01-home-is-the-charging-station.md)).
- Eine Wand mit rund 1,5 m Tiefe und 0,9 m Breite freiem Platz davor gibt es.

## Empfehlung: wie beim Notebook

**In der Station läuft der Rechner vom Netzteil, und der Akku wird nur geladen.** Zwei fertige Netzteile stehen in der Station: das mitgelieferte Ladegerät nur für den Akku und ein zweites nur für Rechner, Sensoren und Licht. Die Kosten liegen grob bei **340 bis 470 €**.

![Stromfluss, Andocken, Kontaktfeld](skizze.svg)

| Was | Wie |
| --- | --- |
| Laden | mit dem mitgelieferten Ladegerät, 42 V und 2 A, genau wie der Händler es verlangt. Von 20 auf 95 % in rund 7 Stunden, egal wie viel der Rechner arbeitet |
| Warten | HomeMY kann tagelang in der Station stehen und nutzt den Akku dabei kaum ab |
| Auftrag beim Laden | Er beendet das Laden selbst und fährt nach rund 8 Sekunden los |
| Stromausfall | Der Akku übernimmt ohne Unterbrechung, wie beim Notebook |
| App-Schalter „beim Laden aus“ | Er dockt an und schaltet sich ab. Die Station lädt allein zu Ende. Danach bleibt er aus, bis jemand den Taster drückt |

## Was am ersten Konzept falsch war

1. **Der Rechner lief beim Laden vom Akku.** Nach dem Abschalten bei 95 % hätte er ihn gleich wieder geleert, immer wieder (Tabelle unten).
2. **Es brauchte ein Ladegerät mit 5 A und Laden bei laufendem Rechner.** Für beides fehlt die Zusage des Händlers. Er schreibt: „Laden Sie den Akku immer mit dem mitgelieferten Ladegerät“ [1].
3. **HomeMY konnte das Laden nicht selbst beenden.** Solange Strom fließt, sperrt die PMU die Räder. Ein Auftrag hätte stundenlang gewartet.
4. **Der fertige Stecker (damals Variante B) passt schlechter und kostet mehr als angegeben**, siehe „Kontakte“.

Gerechnet mit [`rechnung/laden.py`](rechnung/laden.py), nicht gemessen:

| Roboter braucht | altes Konzept, 2 A | altes Konzept, 5 A | **neu, 2 A** |
| --- | --- | --- | --- |
| | Ladezeit 20 auf 95 % | | |
| 25 W (Rechner im Leerlauf) | 10 h | 3,0 h | **6,6 h** |
| 50 W | 20 h | 3,6 h | **6,6 h** |
| 75 W (Rechner und L2 belastet) | wird leer | 4,4 h | **6,6 h** |
| | Abnutzung durch bloßes Warten | | |
| 25 bis 75 W | 0,6 bis 0,7 Vollzyklen am Tag, mit 75 W wird er leer | 0,7 bis 1,6 Vollzyklen am Tag | **0,02 Vollzyklen am Tag** |

Übliche Zellen dieser Bauart halten 300 bis 1000 Vollzyklen [1]. Mit 500 gerechnet, wäre der Akku für 289 € im alten Konzept nach rund einem bis gut zwei Jahren nur durch Warten verbraucht.

## So ist es aufgebaut

**Station**

- Netzteil 24 V, 199 W: Mean Well OWA-200E-24, ohne Schutzleiter (Schutzklasse II), IP67, geprüft nach EN 61558 und der Norm für Haushaltsgeräte EN 60335-1, unter 0,15 W im Leerlauf [2].
- Das mitgelieferte Ladegerät, doppelt oder verstärkt isoliert (Typenschild, Eigentümer 2027-01-01). Sein Ausgang hängt also nicht am Schutzleiter.
- Eine kleine Steuerung. Sie schaltet beide Kontakte nur ein, wenn sie HomeMY sicher erkennt.

**Roboter**

- **Schutz und Stromsensor** unmittelbar am Ladeanschluss des Akkus.
- **Getrennter Wandler** Victron Orion-Tr 24/48-2,5 [3], auf 43,0 V eingestellt, davor eine elektronische Sicherung, die über 30 V trennt. Er trennt die Station galvanisch vom Roboter: Das Minus der Kontakte ist das Lademinus und berührt das Minus des Roboters nirgends. Er liefert rund 107 W. Das reicht mit der Prozessorgrenze von 45 W; was darüber liegt, steuert der Akku bei.
- **Weiche** aus vier idealen Dioden (TI LM74700-Q1 [4]) vor dem 12-V- und dem 5-V-Wandler. Es liefert immer die Seite mit der höheren Spannung. Die Station hat 43 V, der Akku höchstens 42 V: Steht HomeMY in der Station, liefert sie, sonst der Akku. Umgeschaltet wird ohne Steuerung und ohne Lücke.
- Der Fernschalter des Wandlers hängt an der PMU (`J9`). Schaltet sie aus, geht auch die Versorgung aus der Station aus.

24 V sind Absicht: Das ist weniger, als selbst der leere Akku hat. Berühren sich durch einen Fehler beide Plus-Kontakte, kann dieses Netzteil den Akku nicht laden. Im Kontaktfeld liegen sie über Kreuz, also am weitesten auseinander.

**Kontakte.** Vier Metallstreifen vorn an der Wanne, zwei links und zwei rechts der Mitte, je 110 × 18 mm. In der Station drücken je zwei Federstifte dagegen, auf einem gefederten Träger.

| | Kontaktfeld (empfohlen) | fertiger Stecker TE 2400405/2400406 [5] |
| --- | --- | --- |
| Versatz zur Seite | 40 mm erlaubt | 10 mm. Er ist 115 mm hoch, die Wanne 102 mm: Er passt nur quer, und quer hat er weniger Spiel |
| in Fahrtrichtung | rund 10 mm Federweg | auf ±0,5 mm genau, also mit eigenem Anschlag |
| 5000 gerechnete Anfahrten | 0 daneben | 11 daneben |
| Kraft | rund 12 bis 24 N | bis 60 N beim Stecken, bis 45 N beim Lösen |
| Preis | 75 bis 100 € | rund 200 €, dazu Kontakte für rund 80 € und eine Spezialzange |
| Schwachpunkt | Eigenbau, Abnutzung unbekannt | Hersteller: „has not completed validation testing“ |

Die Anfahrt ist mit [`rechnung/anfahrt.py`](rechnung/anfahrt.py) gerechnet: im Mittel 0 mm, in 999 von 1000 Fällen höchstens 11 mm daneben und 2° schräg. Mit doppelt so großen Fehlern sind es 21 mm und 4°. Der LiDAR ist dabei nach Datenblatt angenommen, der Fahrweg vereinfacht.

Eine Bodenplatte bleibt außen vor: Die Kontakte lägen offen am Boden, und die Stützrollen haben nur 30 mm Durchmesser.

## Ablauf

1. **Hinfahren:** Nav2 bringt ihn rund 1 m davor, den letzten Meter fährt `homemy_docking` nach der Kerbe. Die Arme hängen.
2. **Erkennen:** Ein Temperaturfühler mit Diode am Akku meldet der Station „HomeMY ist da“ und die Akkutemperatur. Erst dann schaltet sie ein.
3. **Laden** bis rund 95 %. HomeMY beendet es selbst, sobald die PMU beim Laden 60 s lang mindestens 41,3 V misst (gerechnet, später an der gemessenen Ladekurve einstellen).
   - Nicht nach dem Prozentwert der PMU: Der wird nur gezählt, und nur ein voller Akku berichtigt ihn (ab 40,8 V ohne Last, [Vertrag](../../contracts/hardware/pmu-battery.md)). Mit angenommenen Messfehlern läge er sonst nach jeder Ladung um bis zu 3,4 Punkte weiter daneben.
   - Ist HomeMY aus, entscheidet die Station nach ihrer eigenen Spannung, gerechnet rund 41,6 V, und nach einer Höchstzeit. Diese Schwelle wird am fertigen Aufbau eingemessen: Mit 0,3 statt 0,1 Ω in Leitung und Kontakten wäre schon bei 91 % Schluss.
4. **Warten:** Der Ladekontakt ist spannungslos, das Netzteil versorgt ihn weiter. Unter 85 % wird nachgeladen, ohne Prozentwert unter 40,0 V Ruhespannung. Die Räder bleiben auch jetzt gesperrt, bis die Station abgeschaltet hat. Das ist neu, denn bisher erkennt die PMU die Station nur am Ladestrom (siehe Wünsche).
5. **Losfahren:** Die Robotersoftware unterbricht die Erkennung, die Station schaltet beide Kontakte ab. Die PMU gibt nach 5 s frei und warnt 2 s mit dem Licht. Dann fährt er gerade zurück. So trennen sich die Kontakte immer ohne Strom.

## Schutz

| Gefahr | Schutz, von außen nach innen |
| --- | --- |
| Überladen | Ladegerät regelt auf 42,0 V; Ende bei 95 %; Höchstzeit; eigene Schaltung am Akku trennt bei 42,6 V (±0,4 V) ohne Software; BMS |
| Kurzschluss an den Kontakten | Station: spannungslos ohne Roboter, sonst Strombegrenzung. Roboter: zwei unabhängige Rückstromsperren am Akku, eine elektronische Sicherung (TI TPS26630 [6]) und dahinter eine ideale Diode. Fällt eine aus, sperrt die andere |
| Kinder, Haustiere, Münzen, Wasser | Ohne HomeMY liegen nur an der Erkennung höchstens 5 V. Metall und Wasser leiten in beide Richtungen, die Diode nicht; daran erkennt sie die Station. Höchstens 42 V, die Kontakte sitzen zurückgesetzt |
| Defekte Diode in der Weiche | Die PMU meldet es, und ihr Hauptschalter sperrt zum Akku. Erst ein zweiter Defekt dort würde den Akku ungeregelt laden, höchstens bis 43 V |
| Zu kalt, zu heiß | nur zwischen 0 und 45 °C, geprüft von der Station und vom Rechner |
| 230 V | nur die beiden fertigen Netzteile |

**Keine Schmelzsicherung.** Die Unterlagen verlangen am Akku eine, der Eigentümer will keine, die Kunden tauschen müssen. Die zwei Rückstromsperren ersetzen sie. **Restrisiko:** Auf den höchstens 5 cm zwischen Akku und Schutz wirkt nur der Akku selbst. Ob sein Ladeanschluss innen abgesichert ist, sagt der Händler. Wenn nicht, lege ich dem Eigentümer eine fest eingelötete Sicherung vor, die nur bei einem Defekt auslöst.

## Kosten

| Teil | Preis |
| --- | --- |
| Ladegerät 42 V, 2 A | vorhanden |
| Netzteil OWA-200E-24 | 60 bis 75 € [2] |
| Wandler Orion-Tr 24/48-2,5 | 60 bis 69 € [3] |
| Kontaktfeld: acht Federstifte zu rund 8 € [7], Streifen, Träger | 75 bis 100 €, teils geschätzt |
| Steuerung der Station | 50 bis 80 €, geschätzt |
| Schutz, Stromsensor und Weiche | 60 bis 100 €, geschätzt |
| Gehäuse, Kabel | 30 bis 40 €, geschätzt |
| **Summe** | **rund 340 bis 470 €** |

**Sparfassung, rund 220 bis 330 €:** nur ein Ladegerät mit 5 A (69 € [1]), ohne zweites Netzteil, Wandler und Weiche. Sie braucht die Zusage des Händlers für 5 A und für Laden bei laufendem Rechner, und der Akku nutzt sich beim Warten weiter ab. Nicht empfohlen.

Strom: 25 bis 50 W rund um die Uhr sind 270 bis 540 kWh im Jahr, bei 35 ct also 95 bis 190 €. Dafür lohnt sich der Schalter in der App.

## Was noch offen ist

| Frage | Wer | Wenn nicht |
| --- | --- | --- |
| Gibt das mitgelieferte Ladegerät ohne Akku 42 V aus? Hinter den Rückstromsperren sieht es den Akku nicht | Eigentümer, Multimeter | Die Station legt ihm zum Starten eine kleine Hilfsspannung an |
| Darf der Akku beim Laden eingeschaltet bleiben? Er gibt dann nur noch den Eigenverbrauch der PMU ab, unter 1 W | Händler, Anfrage unten | dann lädt HomeMY nur ausgeschaltet |
| Übernimmt der Akku wirklich ohne Lücke? | Versuch am Tisch mit beiden Wandlern | Kondensator am Eingang vergrößern |
| Kommt er mit weniger als 33 V an, schaltet ihn die PMU auch in der Station aus, und er bleibt aus. Soll er stattdessen anbleiben, solange die Station ihn versorgt? | Eigentümer, vor dem Bau | bleibt wie bisher |
| Testzeit ohne PMU: Beim Laden sperrt dann nur die Software die Antriebe | Eigentümer und PMU | Station dort nur unter Aufsicht |
| Reichen 20 % Restladung? Ein Hol-Auftrag dauerte in der Simulation bis 1042 s und braucht gerechnet 40 bis 200 Wh, 20 % sind 126 Wh | Messung, dann Eigentümer | vor jedem Auftrag prüfen, ob die Ladung reicht; wartet er zu Hause in der Station, ist er fast immer voll |
| Fährt er auch hin, wenn er noch etwas in der Hand hält? | Eigentümer, vor dem Bau der Fahrt | Ablauf |

Später möglich, nicht geplant: schneller laden durch ein stärkeres Ladegerät ohne weiteren Umbau; im Alltag nur bis 80 % laden, das schont den Akku; nach dem Laden von selbst wieder einschalten, das braucht eine eigene Entscheidung, weil die PMU nichts von selbst einschaltet.

## Wünsche an die anderen Sitzungen

- **PMU** (am 2027-01-01 von der PMU-Sitzung geprüft, gerechnet): **Die Platine bleibt, wie sie ist.** Zwei der Dioden kommen in die Plusleitungen von `J9` und `J10`; der Optokoppler für den Fernschalter sitzt davor, mit 24-V-Zenerdiode. Stromsensor TMCS1108A2U an `J24` ohne den 47-kΩ-Widerstand. Erst nach dem Ja des Eigentümers kommen in die Firmware:
  - die Grenzen dieses Sensors,
  - eine eigene Meldung „Diode an J9 oder J10 defekt“,
  - **eine Sperre der Räder, solange die Station ihn versorgt.** Die PMU erkennt das daran, dass der Rechner läuft, der Akku aber einige Sekunden weniger als 0,1 A liefert. Unterwegs sind es mindestens rund 0,6 A. Ohne diese Sperre hinge es beim Warten allein an der Software, dass er nicht unter Strom losfährt. Eine weitere Leitung braucht es nicht,
  - **ein Abgleich des Ladestands nach dem Einschalten.** Ausgeschaltet zählt die PMU den Ladestrom nicht mit. Ohne Abgleich hielte sie einen halb geladenen Akku noch für fast leer und schickte HomeMY gleich wieder zur Station. Damit schadet es auch nicht, wenn die Station bei gealterten Kontakten etwas zu früh aufhört (gerechnet bei 0,5 Ω schon bei 87 %).
- **Fahren** (Aufteilung am 2027-01-01 abgestimmt): auf „zur Ladestation“ reagieren, rund 1 m vor die Station fahren, `/dock_approach` rufen, vor jeder anderen Fahrt `/dock_leave` (`DockRobot`, `UndockRobot` aus `src/homemy_docking`, Regeln wie bei der Tischanfahrt). Neu: ein Auftrag während des Ladens, der Schalter in der App und vielleicht „zur Station, wenn nichts zu tun ist“. Die Ausnahme in der Fahrfreigabe baut die Fahr-Sitzung: nur mit frischem Signal auf `/dock_approach/steers`, geradeaus, höchstens 0,05 m/s, nur auf der Breite der Station. Die angedockte Lage ist genau bekannt und hilft der Ortung nach dem Einschalten.
- **L2** (Antwort vom 2027-01-01, gerechnet mit nachgebildetem L2, wenige Fahrten; Kasten 13 cm hoch, 10 cm tief, 40 cm breit): Ohne Ausnahme hält HomeMY 4,4 bis 4,7 cm vor der Station an.
  - **Vorschlag:** Das Andockprogramm meldet mindestens 5-mal je Sekunde, wo die Station steht. Der Filter lässt nur deren eigene Punkte weg (unter 15 cm Höhe, Breite plus 2 cm, ab 2 cm vor der Front), nur beim An- und Abdocken und beim Stehen in der Station, geradeaus, höchstens 5 cm/s. Ohne Meldung gilt nach 0,5 s wieder der volle Schutz.
  - **Restrisiko:** Dünnes und Flaches direkt an den Kontakten, etwa Kabel oder **Finger**, sieht der L2 dann nicht. Deshalb fährt HomeMY die letzten 3 cm mit 2 cm/s, hält bei Kontakt, nach gemessener Strecke und sobald die Räder nicht vorankommen. Die Federn bleiben weich.
  - **Nach einem Neustart** lässt der Riegel nur gerade zurück, höchstens 45 cm, und braucht eine Meldung „vorn steht etwas“ wie `/table_approach/right_ahead`.
  - **Voraussetzung:** ein Ja des Eigentümers in der L2-Sitzung, am besten nach deren Schritt D2. Bis dahin endet die Anfahrt in der Simulation 5 cm vor der Station.
- **Arme:** vor dem letzten Meter in Ruhelage hängen; vor dem Laden abgelegt melden.

## Nächste Schritte nach dem Ja des Eigentümers

1. Vertrag `contracts/hardware/charging-station.md`, Schaltplan, Stückliste mit Datenblättern, Zeichnung von Kontaktfeld und Station.
2. Anfahrt in der richtigen Simulation mit `src/homemy_docking`, bis 5 cm vor die Station.
3. Versuche am Tisch mit Labornetzteil, ohne Akku und ohne Roboter: Kontakte, Erkennung, Umschalten der Weiche, Abschalten bei 42,6 V.
4. Erst danach, mit Freigabe einer anwesenden Person, der Akku und zuletzt die Anfahrt.

**Rückfallweg:** Laden wie bisher, mit dem mitgelieferten Gerät am Akku, Roboter ausgeschaltet.

## Anfrage an den Akkuhändler

Zum Kopieren; abschicken kann sie nur der Eigentümer. Sie hält das Konzept nicht mehr auf, klärt aber den Rest.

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

1. Akkushop-24: [Akku](https://www.akkushop-24.de/Lithium-Ionen-Akkupack-36V-175Ah-50A-inkl-50A-BMS-fuer-Scooter-Pedelec-Roller), [Ladegerät 42 V 5 A](https://www.akkushop-24.de/Akku-Ladegeraet-42V-5A-XLR-3Pin-fuer-36V-Li-Ionen-Akkus-E-Bike-Pedelec-E-Roller-E-Scooter). Zellen zum Vergleich: [EVE ICR18650-26V](https://cdn.shopify.com/s/files/1/0556/5054/9871/files/EVE_ICR18650-26V.pdf) und andere aus der Suche, 300 bis 1000 Zyklen; welche Zellen im Akku stecken, ist unbekannt.
2. Mean Well, [OWA-200E](https://www.meanwell.com/Upload/PDF/OWA-200E/OWA-200E-SPEC.PDF) vom 2024-10-16. Preise aus der Suche: DigiKey Schweiz 47,60 CHF ohne Steuer, Digitec 71,90 CHF.
3. Victron, [Orion-Tr isolated](https://www.victronenergy.com/upload/documents/Datasheet-Orion-Tr-DC-DC-converters-isolated-100-250-400W-EN.pdf): Eingang 16 bis 35 V, Ausgang 40 bis 60 V, 2,5 A, 115 W bei 40 °C, 200 V Trennung. Preise aus der Suche: offgridtec 68,78 € mit Steuer, Europe-Solarstore 59,50 €.
4. Texas Instruments, [LM74700-Q1](https://www.ti.com/lit/ds/symlink/lm74700-q1.pdf), SNOSD17G: 3,2 bis 65 V, 20 mV, sperrt rückwärts in unter 0,75 µs.
5. TE Connectivity: Zeichnung C-2400405 Rev. A, Produktspezifikation 108-160493 Rev. B vom 2025-02-21 (Kräfte, 12.000 Steckvorgänge), Anwendungsspezifikation 114-160271 (Spiel, Abstand 28,0 ±0,5 mm, Kontakte einzeln zu kaufen). Preise: DigiKey.
6. Texas Instruments, [TPS2663](https://www.ti.com/lit/ds/symlink/tps2663.pdf), SLVSE94G; [TMCS1108](https://www.ti.com/lit/ds/symlink/tmcs1108.pdf), SBOSA36A, Ausführung A2U mit 100 mV/A als Stromsensor; [TPS3701](https://www.ti.com/lit/ds/symlink/tps3701.pdf), Schwelle auf 0,75 % genau, für die Abschaltung bei 42,6 V.
7. PTR 1060, Bürklin, rund 8 € je Stück, 5,5 mm Federweg; nur aus der Suche, das Datenblatt ist noch zu lesen.
