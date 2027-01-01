# Montage und Kabelplan PMU Rev A5

Stand 2026-12-27, **Entwurf, noch nichts gebaut.** Diese Unterlage gilt für A5 und geht der älteren `../rev-a/manufacturing/CONNECTOR_ASSEMBLY.md` vor. Teile und Mengen: [manufacturing/A5_EXTERNE_STUECKLISTE.csv](manufacturing/A5_EXTERNE_STUECKLISTE.csv). Prüfungen: [PRUEFSTAND_ANLEITUNG.md](PRUEFSTAND_ANLEITUNG.md), [MESSLISTE.md](MESSLISTE.md).

## 1. Reihenfolge

1. Unbestückte Platine desselben Loses: eine Klemme zur Probe einpressen (Abschnitt 3).
2. Handteile löten, Drähte kürzen, reinigen (Abschnitt 2). `C501` noch nicht.
3. `J1` bis `J6` einpressen (Abschnitt 3).
4. Messliste und Diodentests, Kapazität von `C3` und `C10`. **Erst messen, dann kleben.**
5. Kleben und isolieren (Abschnitt 4).
6. Prüfstand Stufe 0 bis 3, dabei `C501` einlöten, kleben.
7. Abstandshalter, Träger, Kabel, Kappen (Abschnitte 5 bis 9).
8. Prüfungen nach dem Einbau (Abschnitt 13). Akku zuletzt (Abschnitt 11).

## 2. Handlöten: 19 Teile, 44 Lötstellen

- **Vorher:** isolierende, gelochte Scheiben von 0,5 bis 1 mm unter `C312` und `C313`; sie stehen auf Kupfer, das Spannung führt. Die Rippen der Gummidichtung dürfen nicht verschlossen werden.
- `J20` und `J22` zuerst mit je zwei Blechschrauben von der Lötseite festschrauben, dann löten.
- Zuerst `C3` Pin 1 und `C10` Pin 1 (dünne Bahnen): ohne Vorwärmen, kleine Spitze unter 360 °C, höchstens 3 s.
- Dann die Platine auf 80 bis 100 °C vorwärmen und mit breiter Meißelspitze alle Stifte in großen Flächen löten: `J7` bis `J12`, `J18` (Leistungsstifte), `C3` Pin 2, `J20` Pin 2, `J21` Pin 1, `D63`, Elkos. Kondensatorkörper unter 120 °C.
- Gut ist eine Stelle, wenn das Lot auf der Bestückseite sichtbar durchgestiegen ist (Loch mindestens zu 75 % gefüllt).
- `C3` (33 µF) und `C10` (10 µF) sehen gleich aus: nicht vertauschen.
- `D63`: Beschriftung und Kühlfahne nach Bestückungszeichnung; die Fahne liegt am Motion-Bus und führt Spannung.
- Alle Drähte unter der Platine auf höchstens 2,5 mm kürzen. Flussmittel restlos entfernen, besonders um `U2`, `Q7` bis `Q10`, `U601`, `Q601` und `U51`. Kein Ultraschall.

## 3. Einpressen von `J1` bis `J6`

- Stempel und Stützmatrix; in **einem Zug** pressen, Höhenanschlag auf gemessene Klemmenhöhe plus 0,1 mm.
- Üblich sind 0,8 bis 1,2 kN je Klemme, zulässig 0,32 bis 2,0 kN. **Bei 2,0 kN abbrechen.** Unter 0,8 kN Lochmaß und Kraftverlauf prüfen.
- Mindestens 3 mm Abstand des Werkzeugs zu Bauteilen und Rand. Klemmen nie löten.
- Die Platine darf sich nicht durchbiegen: Rechts neben `J3` sitzen die Keramikkondensatoren `C601` bis `C604` am Motion-Bus, ein Riss darin schließt ihn kurz. Stützmatrix deshalb rund um die Klemme auflegen, danach W3 der Messliste.
- Danach die Schritte 0.3 und 2.1 der Prüfstand-Anleitung (Widerstand, dann Isolation unter Spannung).

## 4. Kleben und isolieren

Mit halogenfreiem Kleber, nur seitlich, nie über die Ventile: `C312`, `C313`, `C501`, `C3` (an beiden Längsseiten) und `D63`. Die Kühlfahne von `D63` isolieren.

## 5. Platine auf den Träger

- Zehn runde Abstandshalter **M3 × 15 mm aus Kunststoff**, zuerst an der Platine festschrauben. Köpfe und Scheiben höchstens 7 mm Durchmesser, am besten auch die Schrauben aus Kunststoff.
- Im Träger Durchgangslöcher von 3,4 bis 3,6 mm, keine festen Gewinde. Lochbild: `mechanik/lochbild.csv`; `mechanik/lochbild.svg` nur zur Kontrolle, vorher die 100-mm-Strecke nachmessen. Nie durch die bestückte Platine bohren.
- Träger aus isolierendem Material. Unter 8 mm Abstand ist unzulässig.
- Ecke unten rechts: nichtmetallische Stütze, 15 mm hoch, bei x = 262 bis 274 mm, y ≈ 252 mm (kein Loch nötig).
- Einbau so, dass mindestens eine Seite der Platine frei zur Gehäuseluft liegt, Abstand ab den höchsten Teilen (rund 37 mm) mindestens 25 mm. Luft neben `TH21` höchstens 40 °C bei 30 °C im Raum, dafür Öffnungen oder Lüfter mit rund 35 m³/h. **Bis zur Erwärmungsmessung offen betreiben.** Der Akku bekommt einen eigenen Luftraum.

## 6. Klemmen `J1` bis `J6` anschließen

- Schraube ISO 4762 M5, 8.8, mit **Spannscheibe DIN 6796** unter dem Kopf (keine glatte Scheibe, kein Federring): M5 × 12 für Rohrkabelschuhe, M5 × 10 für dünne Quetschkabelschuhe. Der Schuh liegt direkt auf der Klemme.
- **2,2 N·m, an den 9-mm-Flanken der Klemme mit einem Schlüssel gegenhalten.** Ohne Gegenhalten geht das Drehmoment in die Einpressstifte.
- Schraubenköpfe und Schuhe immer außen. `J1` und `J2`: Kabel zum linken Rand. `J3` bis `J6`: abgewinkelte Rohrkabelschuhe 90°, 4 mm², M5; Lasche an `J3` und `J5` nach links, an `J4` und `J6` zum oberen Rand. Hülsen ganz mit Schrumpfschlauch überziehen.
- `J2`: Schraubweg über die Platine, 75 mm oder länger. Kugelkopf-Bit 4 mm, 11 bis 16° geneigt, dabei 2,1 N·m einstellen. **Vor** dem Stecken von `J9` bis `J11`.
- Nach 24 Stunden und nach dem ersten warmen Lauf stromlos nachziehen, dann Schraube markieren. `J1` und `J2` danach nicht mehr lösen.
- Bei 10 A höchstens 2 mV zwischen Kabelschuh und Kupferfläche.
- Isolierkappen über die ganze Klemme samt Schraubenkopf an `J1` bis `J6`; an `J1` Außenkante höchstens bei x = 27 mm, damit `TP1` erreichbar bleibt. Kappen, Schrumpfschlauch und Adern an `J1`, `J2` für 125 °C, kein Weich-PVC. **Vor jedem Einschalten müssen alle Kappen sitzen.**
- Abdeckung über der Platine nur durchbrochen (innen mindestens 43 mm hoch) oder geschlossen mit mindestens 62 mm. Kein Kabel über den Ventilen von `C312`, `C313`, `C501`.

## 7. Kabelplan

**Trennregeln.** Berühren sich Leitungen verschiedener Gruppen, wirken Stopp oder Ausschalten nicht mehr. Jede Gruppe hat eine eigene Hülle und keine gemeinsame Schelle mit einer anderen; an Kanten und am Träger doppelt isoliert.

| Gruppe | Leitungen | Ausführung |
|---|---|---|
| 1 Akku | `J1`, `J2` | 2 × 6 mm² Silikon, eng nebeneinander, mechanisch geschützt, Plus und Minus einzeln isoliert, möglichst kurz |
| 2 Motion-Bus | `J3`/`J4`, `J5`/`J6` | 2 × 4 mm² je Arm, spätestens 10 cm hinter den Klemmen verdrillt, Schutzschlauch |
| 2 Räder und Lift | `J7` Fahrantrieb | 2 × 1,5 mm² verdrillt; möglichst 0,5 m oder länger, dann behalten die Arme bei einem Schluss am Kabelende ihren Strom |
| 2 Räder und Lift | `J8` Lift-Wandler | 2 × 1,0 mm² verdrillt; Länge wie bei `J7` |
| 3 Bremsbank | `J12` | 2 × 2,5 mm², verdrillt, hitzefest, höchstens 0,6 m, Kabelschuhe M6 |
| 4 Wandler | `J9` zum 12-V-Wandler | 2 × 1,5 mm² (bis 5 A dauernd, `U3` trennt spätestens bei 6,2 A) |
| 4 Wandler | 12-V-Wandler zum Rechner | 2 × 4 mm² **Silikonleitung** (bis 180 °C), kurz. Im Kurzschluss liefert der vorhandene Wandler dauernd 27 A, ein größerer oder ein zweiter dazu 50 bis 60 A, und `U3` bemerkt es nicht (am Eingang nur rund 2 bis 3 A). Gerechnet wird dieses Kabel dann 100 bis 130 °C heiß; 2,5 mm² mit PVC kämen auf 150 bis 200 °C und halten das nicht aus. Abstand zu Kunststoff und anderen Leitungen |
| 4 Wandler | 12-V-Wandler zum L2 | **keine Schmelzsicherung** (Projektinhaber 2026-12-31: Kunden sollen nichts tauschen müssen). Stattdessen das selbstrückstellende RUEF250 in der Plusleitung, höchstens 5 cm hinter der Ausgangsklemme (Abschnitt 10); damit genügen 2 × 0,75 mm² auf ganzer Länge. Ohne RUEF250 den L2 nicht anschließen: Dickeres Kabel allein schützt nicht |
| 4 Wandler | `J10` 5-V-Wandler ein, `J11` 5 V zurück | 2 × 1,0 mm² |
| 5 LED | `J18` | 2 × 1,0 mm² und Datenader, auf nicht brennbarem Träger |
| 6 Taster | `J20` | 2 Adern, eigene Hülle, nie bei 42 V oder 24 V |
| 7 Stopp | `J22` | 3 einzeln isolierte Adern, keine Flachleitung, eigene Hülle, nie bei 42 V oder 24 V |
| 8 Fühler | `J14`, `J15` | je 2 × 0,25 mm², bis zum Fühlerkopf einzeln isoliert, getrennt von `J12` |
| 9 CAN | `J16`, `J17` | AWG 26, Isolierung höchstens 1,0 mm, CAN_H und CAN_L verdrillt |
| 10 Lift 24 V | Lift-Wandler zu beiden Liftmotoren | 2 × 2,5 mm² bis kurz vor die Motoren, dünner nur das letzte Stück zum Motorstecker, kurz, zugentlastet und nicht im bewegten Teil des Kabels: Im Kurzschluss liefert der Wandler laut Datenblatt bis 25 A, und es gibt dort keine Sicherung (Entscheidung 2026-12-26) |

- Alle Leitungen innerhalb von 50 mm am Träger abfangen, nicht nach oben ziehen: Die Stecker `J7` bis `J18` hängen nur an ihren Lötstiften.
- Leitungen über Lift und Gelenke: schleppkettentauglich, kleinsten Biegeradius einhalten, an beiden Enden zugentlastet; zweimal im Jahr Durchgang unter Bewegung prüfen.
- Klemm- und Flanschschrauben der Stecker `J7` bis `J22` nach dem Datenblatt des Steckers anziehen und nach dem ersten warmen Lauf prüfen, `J14` zuerst: Ein loser Kontakt nimmt der Bremsbank die Temperaturabschaltung.
- Berührt eine Ader von `J20`, `J22`, `J24` oder CAN je 24 V oder 42 V, gilt die ganze Logik als beschädigt.

## 8. Stecker

| Stecker | Pin 1 | Pin 2 | Pin 3 | Pin 4 |
|---|---|---|---|---|
| `J7`, `J8` | Räder und Lift + (`DRIVE_BUS_P`) | Minus | | |
| `J9`, `J10` | Eingang des Wandlers + | Minus | | |
| `J11` | +5 V vom Wandler | Minus | | |
| `J12` | Motion-Bus + | geschalteter Anschluss, **nicht Masse** | | |
| `J14`, `J15` | Fühler | Rückleiter, nicht untereinander verbinden | | |
| `J16`, `J17` | CAN_H | CAN_L | CAN-Masse | Schirm |
| `J18` | +5 V | Daten | Minus | |
| `J20` | Taster | Masse | | |
| `J22` | Speisung 3,3 V | Masse | Rückleitung | |

**Kodieren** (gleiche Bauform, verschiedene Spannungen): Reiter CR-MSTB in die Leiste, Profil CP-MSTB in den Stecker.

| | Leiste | Stecker |
|---|---|---|
| `J7`, `J8` | Platz 1 | Platz 2 |
| `J9`, `J12` | Platz 2 | Platz 1 |
| `J10` | beide Plätze | keiner |
| `J11`, `J14`, `J15` | keiner | beide Plätze |

`J11` nimmt trotzdem jeden 42-V-Stecker auf: bei Arbeiten **zuletzt lösen, zuerst stecken**. Vor dem ersten Stecken des 5-V-Wandlers Polung und Leerlaufspannung am abgezogenen Stecker messen (4,75 bis 5,25 V). `J13` bleibt leer. `J24` bleibt leer, bis die Ladestation gebaut ist. Dann kommt dort der Stromsensor TMCS1108A2U vom Lademodul an ([Vertrag](../../../contracts/hardware/charging-station.md)), ohne Widerstand in der Signalleitung; bis dahin „Ladestromsensor vorhanden“ auf 0.

## 9. Datenbusse

- **CAN:** genau zwei Abschlüsse von 120 Ω, an den beiden Enden. Endet der Bus an der PMU, steckt am freien Stecker (`J16` oder `J17`) ein Abschluss 120 Ω zwischen Pin 1 und 2; liegt sie in der Mitte, sitzen beide an den Enden der Armketten. Auf der Platine ist keiner bestückt. Stromlos messen: 60 Ω; 120 Ω heißt einer fehlt, 40 Ω einer zu viel.
- **CAN-Masse (Pin 3) an den Armen offen lassen** und vorher messen, dass sie nicht mit dem Motorminus verbunden ist. Sonst fließt bei gelöstem `J4` oder `J6` der Armstrom über diese dünne Ader.
- **RS485** (Fahrantrieb, Lift): Abschluss im Adapter und im letzten Motor, dritte Ader als Bezug, Schirm einseitig. Stromlos 60 Ω zwischen A und B.
- **Kennungen:** Plan aufstellen, dann jeden Antrieb **einzeln** anschließen, Kennung und `CAN_TIMEOUT` setzen, speichern, beschriften, zurücklesen. Erst danach zusammenschalten (`contracts/ros/motion-control.md`).

## 10. Geräte am Kabel

| Gerät | Vorgabe |
|---|---|
| Stopp-Taster | Öffner mit Zwangsöffnung, rastend, vergoldete Kontakte (1,6 bis 2 mA bei 3,3 V), mindestens IP65 auch hinten, Kabel von unten. Öffner zwischen `J22` Pin 1 und 3; Pin 2 (Masse) an eine freie Klemme direkt neben der Rückleitung. Kontakt und Kabel zusammen höchstens 240 Ω. Abnahme: gedrückt mit Wasser übergossen bleibt `TP42` low |
| Einschalttaster | Schließer, mindestens IP65, Kabel von unten |
| Bremsbank | zwei Widerstände 8,2 Ω / 100 W ±1 %, je auf eigener Aluminiumplatte, Anschlüsse abgedeckt. Platten auf Metall, nie an gedruckten Teilen; mindestens 20 mm Abstand zu Kunststoff, der unter 100 °C weich wird. Kabelschuhe M6 blank, mit Federscheibe gegen Losdrehen; Fühlerleitungen aus PTFE oder Silikon. Fühler `J14` und `J15` an **verschiedenen** Widerständen, geklemmt, zugentlastet, elektrisch isoliert. Schleife am Stecker mit überbrücktem Fühlerkopf höchstens 5 Ω |
| 12-V-Wandler für Rechner und L2 | Victron Orion-Tr 48/12, galvanisch getrennt (seit 2026-12-31). **Vor allem anderen das Typenschild lesen:** Es muss mit „48/“ beginnen, ein 24/12 verträgt höchstens 35 V. Vorhanden ist die Größe 9 A mit 110 W, bei 40 °C 85 W: Das genügt vorerst, Prozessorgrenze 45 W. Die Platine liefert mindestens 130 W, später geht also ein 48/12-20 oder ein zweiter parallel. **Vor dem ersten Anstecken auf 12,0 V stellen** (ab Werk 12,2 V, verstellbar 10 bis 15 V; am Stecker des L2 sollen 11,8 bis 12,2 V ankommen). Einbau, Fernschalter und Minus am Ausgang wie beim Lift-Wandler. An `J9` erst nach den Schritten 6.4 bis 6.6 ([Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md)). Zusammen mit seiner eigenen Kapazität 220 bis 470 µF am Eingang (Zusatz-Elko auf der Wandlerseite, mindestens 63 V). Fließen bei der Entladeprobe (6.5) 8 A oder mehr: Schottky-Diode 100 V, mindestens 5 A, mit Kühlfläche in die Plusleitung |
| 5-V-Wandler DDR-30L-5 | Einsteller auf 5,0 V, mit Lack gesichert. Einbaulage, Freiraum und höchstens 60 °C nach Einbauanleitung. Beim Hersteller fragen, ob die gemeinsame Masse von Ein- und Ausgang zulässig ist |
| Weiche für die Ladestation, vor beiden Wandlern | erst mit der [Ladestation](../../charging-station/README.md): je eine doppelte Schottky-Diode in die Plusleitungen von `J9` und `J10`, direkt am Wandler. Der eine Eingang kommt von der PMU, der andere aus der Station, der gemeinsame Ausgang geht zum Wandler. Mit ihr entfällt die einzelne Diode aus der Zeile oben; die Entladeprobe (6.5) mit eingebauter Weiche machen |
| Schutz im Kabel zum L2 | Littelfuse RUEF250 in die Plusader, Richtung egal: kurzes Drahtstück an Plus des Wandlers, höchstens 5 cm, dahinter das Bauteil, dann die Ader zum L2. Lötstellen einzeln mit Schrumpfschlauch; das Plättchen bleibt frei, wird nicht vergossen und nicht eingeklemmt, sonst sperrt es nicht richtig. Beim Sperren wird es heiß: 1 cm Abstand zu Kunststoff und anderen Leitungen. Die Beinchen sind dünn (0,205 mm²), deshalb das Kabel auf beiden Seiten abfangen. Hat es gesperrt: Fehler beheben, Strom aus, 5 min abkühlen lassen. Anschließen erst nach Schritt 6.13 ([Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md)) |
| LED-Streifen | `J18` selbst hat keine Strombegrenzung: Begrenzer ins Kabel, höchstens 10 cm hinter dem Stecker (Schaltung unten). Rund 60 LEDs bei 40 % Helligkeit, mehr dimmt die Firmware. Kondensator am Streifen höchstens 470 µF |
| Schutzdiode 12-V-Wandler | bleibt, obwohl er jetzt getrennt ist: Sie schützt Rechner und L2 bei einem Fehler seiner Regelung. 5KP13A unmittelbar an den Ausgangsklemmen, **Ring an Plus**, Drähte zusammen höchstens 4 cm, nicht an Kunststoff |
| Lift-Wandler | Victron Orion-Tr 48/24-5A, galvanisch getrennt (seit 2026-12-26). **Vor dem ersten Anstecken der Liftmotoren am Labornetzteil auf 23,5 V stellen:** Ab Werk sind es 24,2 V, die Motoren vertragen laut Handbuch höchstens 24 V. Klemmen nach unten, 10 cm Luft darüber und darunter, möglichst unter 40 °C (darüber 3 % weniger Strom je Grad). Die Drahtbrücke am Fernschalter bleibt stecken. Minus am Ausgang nirgends mit der Masse des Roboters verbinden. Es gilt die beiliegende Anleitung. Der alte Wandler ohne Typenschild kommt nicht in den Roboter |
| beide Victron-Wandler | vor dem ersten Anschluss stromlos messen: Minus am Eingang gegen Minus am Ausgang über 1 MΩ, sonst nicht einbauen. Typ und eingestellte Spannung aufschreiben. Die alten Wandler ohne Typenschild kommen nicht in den Roboter |

**Strombegrenzer im LED-Kabel:** TPS2553DBVR-1 auf einer Adapterplatine SOT-23-6, fertig in Schrumpfschlauch. Die Endung „-1“ ist Pflicht; ohne sie schaltet der Baustein im Kurzschluss immer wieder ein. Vor dem Einbau prüfen (Schritt 6.11).

| Pin | geht an |
|---|---|
| 1 IN | +5 V von `J18` Pin 1; direkt daneben 10 µF und 100 nF nach Minus |
| 2 GND | Minus. Der Rückleiter des Streifens läuft ungeschnitten zu `J18` Pin 3 |
| 3 EN | Pin 1 |
| 4 FAULT | rote LED mit 1 kΩ nach Pin 1; sie leuchtet, solange der Begrenzer ausgelöst hat |
| 5 ILIM | 20,0 kΩ ±1 % nach Minus, so kurz wie möglich |
| 6 OUT | +5 V des Streifens, 10 µF nach Minus |

Die Datenader geht am Begrenzer vorbei.

## 11. Akku und Laden

- Sicherung im Akku ablesen: 60 A, mindestens 58 V Gleichspannung. Unbekannt oder nur 32 V: ersetzen, zum Beispiel durch Littelfuse BF1 58 V / 60 A. Diese schaltet höchstens 2000 A ab: Sie passt, wenn von den Zellen bis zur Sicherung mindestens 21 mΩ liegen, sonst einen Typ ab 2500 A nehmen.
- Einbauplatz: höchstens 30 °C Luft, nicht neben Bremsbank, Wandlern oder Rechner. Einen Temperaturfühler außen am Akku an den **Rechner** anschließen. Bis er ausgewertet wird, höchstens 10 A Dauerstrom und von Hand messen: über 50 °C Last verringern, über 60 °C aufhören, nur zwischen 0 und 45 °C laden.
- Laden nur mit dem mitgelieferten Gerät, am Akku, Roboter ausgeschaltet, beaufsichtigt; Kabel vor dem Einschalten abziehen. Buchse und Gerät beschriften: „Nur dieses Gerät, 42 V, 2 A“. Der Stecker passt auch zu Geräten mit 54,6 V.
- **Vorgaben an das Projekt Ladestation:** Sperrdiode und Sicherung unmittelbar am Ladeanschluss des Akkus; Lademinus nie mit dem Minus oder dem Gestell des Roboters verbinden, auch nicht über Sensor, Schirm oder ein geerdetes Gerät; Kontakte ohne Roboter spannungslos; zweite, unabhängige Abschaltung bei rund 42,6 V; Stromsensor am Ladeanschluss des Akkus, zugelassen für mindestens 60 V; im Haushalt unübliche Steckform.

## 12. Gestell und Befreien von Personen

- **Das Metallgestell bleibt schwimmend:** nirgends mit Minus, Lademinus oder Schirm verbunden.
- Der Stopp-Taster befreit niemanden: Lift und Fahrwerk halten ohne Strom fest. Vor dem ersten Versuch mit Lift oder Fahrantrieb braucht es:
  1. je Liftspindel eine ohne Werkzeug erreichbare Handlösung mit Drehrichtung (gerechnet 0,05 bis 0,34 N·m und das Armgewicht),
  2. ein entkuppelbares Fahrwerk oder festgelegte Griffstellen und Personenzahl zum Wegheben,
  3. die Anweisung am Gerät: „Stopp gedrückt lassen. Arme von Hand wegheben, Lift zurückdrehen. Nie zum Befreien entriegeln.“
  4. einen Versuch mit Schaumstoffblock und Kraftmesser.

## 13. Prüfen nach dem Einbau und vor jeder Versuchsreihe

Akku getrennt, alles entladen.

| Messung | Soll |
|---|---|
| Träger gegen `TP16`, `TP15` und `J12` Pin 2 (Plus an `J12`) | offen |
| Gestell gegen `J2`, dann gegen `J1`, `J3`, `J5`, `J7` bis `J10`, `J12` | über 0,5 MΩ |
| `J1` gegen `J3`, `J9` Pin 1 und `J10` Pin 1; `J9` und `J10` Pin 1 gegen `J3` | über 5 kΩ |
| Abgezogene Stecker: Bank, Fühler `J14`, `J15` | 4,1 Ω; je rund 10 kΩ |
| Jede Fühlerader gegen beide Bankklemmen und das Gehäuse der Widerstände | über 1 MΩ |
| CAN, RS485 | 60 Ω |
| Klemmenschrauben, Kappen, Zugentlastung, Kabelhüllen | fest, unbeschädigt |

## 14. Aufkleber

| Ort | Text |
|---|---|
| Taster | Text aus Abschnitt 16 der [Prüfstand-Anleitung, Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md) |
| Stopp-Taster | „STOPP. Hält sofort an, Arme können fallen. Trennt nicht den Akku.“ |
| Neben `J9` bis `J11` | „Nur spannungsfrei stecken“ |
| Kabel zu `J22` | „STOPP 3,3 V, nur potentialfreier Kontakt“ |
| Akkustecker | „Hier trennen“ |
| Ladebuchse, Ladegerät | „Nur dieses Gerät, 42 V, 2 A“ |
