# Entscheidungen des Projektinhabers zu den Befunden (ab 2026-12-06)

Fortlaufendes Protokoll. Die Entscheidungen sind in Revision A3 und A4 in KiCad umgesetzt, aber an keiner gebauten Platine nachgewiesen; alle Freigaben bleiben `false`. Bei Widersprüchen gilt diese Datei nach `requirements.yaml`, der jüngste Nachtrag zuerst. Die Befunde bleiben in `../2026-11-16-rev-a2-gegenpruefung/findings.json` offen, bis der Nachweis vorliegt.

## Grundsatz: Software schaltet zuerst, Hardware ist Rückfallebene — festgelegt 2026-12-06

**Vorgabe des Projektinhabers:** Abschaltungen, deren Schwellen im Betrieb anpassbar sein sollen, übernimmt die Software des ESP32. Die Hardware bleibt als feste Rückfallebene dahinter und ist so tief und so langsam ausgelegt, dass sie im normalen Betrieb nie vor der Software eingreift.

**Gilt nicht für:** Kurzschlussabschaltung (Mikrosekunden), Bremschopper (arbeitet ohne ESP32), Watchdog, Startfenster und Motion-Freigabe-Latch. Diese bleiben reine Hardware.

**Folgen:** Die Anforderungen an die Firmware werden in `../../FIRMWARE_ANFORDERUNGEN.md` fortgeschrieben. Dauerhafte Fassung des Grundsatzes: `docs/decisions/2026-12-06-pmu-software-first-protection.md`. Bis die Firmware geschrieben und geprüft ist, schützt nur die Hardware.

## E1 Kupferschienen (GP-03) — entschieden 2026-12-06

**Entscheidung:** Variante A. Alle Kupferschienen BB1–BB7 und alle Sternbrücken NB1–NB8 entfallen. Der Rückleiter `BATT_N` wird stattdessen im Layout verbreitert.

**Nicht gewählt:** B (nur BB7 behalten), C (alles behalten).

**Begründung:** BB1–BB6 sparen bei 50 A zusammen 0,13 W, NB1–NB8 sind elektrisch redundant. Unter den Schienen liegen Durchkontaktierungen fremder Netze, getrennt nur durch Lötstopplack und lose Folie; an BB1 (ungeschaltetes Batterieplus) wäre ein Folienfehler ein Kurzschluss vor jeder elektronischen Schutzstufe. Rechenweg: `../2026-11-16-rev-a2-gegenpruefung/BEFUNDE.md`, GP-03, und `BERECHNUNGEN.md`, Abschnitt 11.

**Folgen für Revision A3:**
- `BATT_N` bei x 206–220 auf F.Cu und B.Cu durchgängig führen, `ARM_R_N` auf 12 mm, Vias an Shunts und FET-Fahnen ergänzen (zugleich Abhilfe für GP-11).
- Leiterverluste und Erwärmung ohne Schienen neu rechnen (heute 6,3 W bei 50 A; BB7 hatte 1,7 W gespart) und im Nachweis ablegen.
- Schraubstellen der Schienen und Brücken aus dem Layout nehmen. Der Platz von BB7 bleibt frei von fremdem Kupfer, bis die Nachrechnung vorliegt.
- Externe Stückliste: BB1–BB7, NB1–NB8 und die zugehörigen Kontaktscheiben, Folie, Tellerfedern und Schrauben streichen; `busbar-pcb-interface.json`, `MECHANICAL_BUILD.md` und den Mechanikbericht anpassen.

**Rückfallweg:** Reicht der verbreiterte Rückleiter laut Nachrechnung nicht, wird Variante B gewählt (nur BB7, mit Sperrfläche darunter, aufgeklebter Folie und überstehender Kontaktscheibe).

## Vorgabe: BMS-Referenz 150 A für 1–3 s — festgelegt 2026-12-06

**Vorgabe des Projektinhabers:** Daten zum BMS des Akkus (Überstrom- und Kurzschlussschwelle, Verzögerung, Wiedereinschalten) sind vom Lieferanten nicht zu bekommen. Als Referenz gilt die Händlerangabe „max. Spitzenentladestrom 150 A (1–3 Sek.)“. Gerechnet wird mit der ungünstigen Seite: 150 A für mindestens 1 s. Das BMS gibt es nur mit 25, 30 oder 50 A Dauerstrom; verbaut ist die 50-A-Ausführung.

**Auslegungsregel daraus:** Jede Abschaltung der Platine liegt mit ihrer oberen Toleranzgrenze unter 150 A und wirkt schneller als 1 s. Die 50 A Dauerstrom hält die Software ein (SW-001: Warnung über 45 A, Stopp über 50 A nach 2 s).

**Prüfung der heutigen und der vorgeschlagenen Werte** (Zahlen aus `../2026-11-16-rev-a2-gegenpruefung/BERECHNUNGEN.md`):

| Abschaltung | obere Grenze | wirkt nach höchstens | unter 150 A / 1 s? |
|---|---|---|---|
| Motion-Überstrom | 64 A | 0,68 s | ja |
| Haupt-Überstrom heute (65 A) | 80 A | 0,77 s | ja |
| Haupt-Überstrom Vorschlag (80 A) | 97 A | 0,77 s | ja |
| Motion-Kurzschluss | 115 A | Mikrosekunden | ja |
| Haupt-Kurzschluss | 134 A | Mikrosekunden | ja, Abstand 16 A |

**Grenzen der Annahme:** Die Händlerangabe ist keine zugesicherte Abschaltschwelle. Liegt die wirkliche Schwelle des BMS tiefer, kann es vor der Platine abschalten. Zwischen der Haupt-Überstromschwelle und 150 A ist das BMS kein gesicherter Schutz; dort wirken Kurzschlussabschaltung, Sicherung und Software.

**Nachweis ohne Datenblatt:** Am Prototyp mit Akku und elektronischer Last die Abschaltungen gestuft auslösen und zeigen, dass die Platine trennt und das BMS eingeschaltet bleibt (`REV_B_VALIDATION.md`, B07). Für das Wiedereinschalten des BMS wird der ungünstige Fall angenommen: erst nach Trennen der Last oder am Ladegerät.

## Vorgabe: Bremsfall höchstens 8,6 A Rückspeisung — festgelegt 2026-12-07

**Vorgabe des Projektinhabers (A5):** Der ungünstigste Bremsfall speist zusammen höchstens 8,6 A in den Motion-Bus zurück. Das ist die Aufnahme der Widerstandsbank bei 43 V (CHOP-002: 5 Ω, 370 W). Chopper-Pfad, Widerstandsbank und deren Stecker (PCB-006) bleiben in A3 unverändert.

**Nachtrag 2026-12-18 (CH-01 der Vorprüfung):** Mit 8,6 A hat die 5-Ω-Bank keine Reserve. **Der Projektinhaber entscheidet: Widerstandsbank 2 × 8,2 Ω parallel** (4,1 Ω, 10,5 A und 451 W bei 43 V) statt 2 × 10 Ω. An der Platine ändert sich dadurch nichts; `requirements.yaml` (CHOP-002) ist angepasst, die externe Stückliste folgt mit A3-52. Rückfallweg: 2 × 10 Ω bestücken und die Rückspeisung in der Fahrregelung auf 7,7 A begrenzen.

**Auslegungsregel daraus:** Die Bewegungssteuerung (Parameter der Antriebe und Robotersoftware) begrenzt Bremsrampen und gleichzeitiges Bremsen so, dass die Summe der Rückspeisung aller Antriebe 8,6 A nicht übersteigt. Die Firmware des ESP32 begrenzt den Bremsstrom nicht; sie überwacht nur (FW-73, Warnung über 43,5 V).

**Grenzen:** Wird mehr zurückgespeist, steigt der Bus über 43 V; ab 46 V sperrt die Hardware Motion. Die Impulsbelastbarkeit der Bank (500 J) ist noch nicht nachgewiesen. Der Akku ist nicht für Rückspeisung freigegeben.

**Nachweis:** Am Prototyp Bremsstrom und Busspannung beim ungünstigsten Bremsmanöver messen, zuerst mit einer Ersatzquelle, dann je Antrieb (`../../verification-plan.md`, V5).

**Rückfallweg:** Zeigt die Messung mehr als 8,6 A, die Bremsrampen weiter begrenzen oder Bank und Chopper-Pfad in einer späteren Revision vergrößern.

## E2 Bauteilwerte — in Arbeit

Rechenwege und Toleranzen: [WERTVORSCHLAEGE.md](WERTVORSCHLAEGE.md).

### E2a Motion-Gate ohne Einschaltstromstoß (GP-04) — entschieden 2026-12-06

**Entscheidung:** Q7–Q10 werden PSMN1R0-100ASEJ (gleicher Footprint). Neu kommen ein Kondensator 47 nF / 100 V und ein Widerstand 10 Ω in Reihe von `MOTION_GATE_DRIVE` nach `BATT_N` (gebaut mit 1 kΩ, in A4 4,7 kΩ; nie unter 1 kΩ).

*Geändert am 2026-12-07 mit E13 (F10): Q7–Q10 werden PSMN1R4-100ASEJ, weil PSMN1R0-100ASEJ erst ab April 2027 lieferbar ist. Gate-Kondensator und Widerstand bleiben.*

**Begründung:** Gemessene Buskapazität 3921 µF ohne Lift-Wandler. Heute 60 A Spitze und 1,68-fache Überschreitung der SOA; mit der Änderung 3,9 A in 47 ms und höchstens 0,49-fache Ausnutzung, auch mit 4,7 mF Lift-Wandler und 5 A Last während der Rampe. Daten: `../2026-11-16-rev-a2-gegenpruefung/daten/messungen/2026-12-06-ess23-eingangskapazitaet.md`.

**Folgen für Revision A3:** zwei neue Bestückplätze (Layoutänderung), Stückliste, Schaltplan. Motion steht 47 ms nach der Freigabe bereit. Lieferbarkeit des ASE-Typs vor der Bestellung prüfen. Nachweis am Prototyp durch Messung (`verification-plan.md`, Stufe V3).

**Rückfallweg:** Bestückplatz für den Kondensator leer lassen und ASF bestücken ergibt den heutigen Zustand.

### E2b Pegel des Fehlersignals `MAIN_FAULT_GPIO_N` (GP-14, Teilpunkt) — entschieden 2026-12-06

**Entscheidung:** R259 wird 330 kΩ statt 100 kΩ.

**Begründung:** High-Pegel 2,93 V statt 2,27 V; der ESP32 garantiert „High" erst ab 2,475 V. Bei offenem Analogschalter U60 zieht R259 den Eingang weiterhin auf 0 V.

**Folgen für Revision A3:** Stückliste und Schaltplanwert, gleicher Footprint. Die übrigen Teilpunkte von GP-14 (ESD-Dioden, J22, eFuse-Statussignale) sind damit nicht entschieden.

**Rückfallweg:** 100 kΩ bestücken.

### E2c Überstrom des Hauptschalters (GP-16) — entschieden 2026-12-06

**Entscheidung:** Variante A. Der Hauptschalter löst bei 80 A statt 65 A aus: R22 = 14,7 kΩ und R64 = 301 Ω (zusammen 15,0 kΩ, rechnerisch 79,8 A). Das Zeitglied bleibt bei rund 0,5 s.

**Nicht gewählt:** B (Hauptschalter 65 A, Motion-Gate auf etwa 50 A), C (keine Änderung).

**Begründung:** Heute überlappen die Auslösebereiche (Motion 57–64 A, Hauptschalter 54–76 A, ungünstigster Fall 48–80 A). Eine Überlast der Antriebe kann den Hauptschalter zuerst auslösen und nimmt dann Rechner und Logik mit. Mit 80 A liegt der Bereich bei 66–93 A (ungünstigster Fall 58–97 A) und bleibt unter der Kurzschlussschwelle des Hauptschalters (102–134 A) und unter der BMS-Referenz von 150 A.

**Bekannte Grenzen:**
- Zwischen 65 und 80 A fehlt der Hauptschalter als zweite Stufe hinter dem Motion-Gate. Dort wirken Kurzschlussabschaltung, Sicherung und die Software (SW-001); das BMS ist in diesem Bereich kein gesicherter Schutz.
- Im ungünstigsten Toleranzfall (58 A) überlappt der Bereich weiterhin mit dem Motion-Gate (bis 64 A).
- Der Strommessverstärker des LM74930 ist nur für 6–30 mV Messspannung spezifiziert; 80 A entsprechen 40 mV (heute 32,5 mV). Die wirkliche Schwelle wird am Prototyp gemessen (`REV_B_VALIDATION.md`, B07).

**Folgen:**
- `requirements.yaml`, MAIN-003: `overcurrent_trip_a` 65 → 80 (am 2026-12-06 geändert; die Platine A2 führt bis Revision A3 noch 65 A aus).
- Revision A3: Stückliste und Schaltplanwerte R22 und R64, gleicher Footprint; `REQUIREMENTS_TRACEABILITY.md` und Annahme A04 anpassen.
- Für A3 zu prüfen: kürzeres Zeitglied des Motion-Gates (C10 kleiner als 33 µF auf demselben Bauplatz), damit es auch zeitlich vor dem Hauptschalter auslöst.

**Rückfallweg:** R22 = 18,2 kΩ und R64 = 200 Ω bestücken und `overcurrent_trip_a` auf 65 zurücksetzen.

### E2d Unterspannungsabschaltung (GP-15) — entschieden 2026-12-06

**Entscheidung:** Nach dem Grundsatz oben übernimmt die Software die Unterspannungsabschaltung mit einstellbaren Schwellen. Die Hardware wird Rückfallebene:
- Hauptschalter: C6 = 47 µF statt 1 nF, Verzögerung rund 0,5 s (τ = 9,909 kΩ × 47 µF = 0,47 s). Schwelle bleibt 29,03 V (27,97–30,41 V).
- Motion-Gate (U5): neuer Filter von 0,1–0,2 s statt ungefiltert. Schwelle bleibt 29,31 V (27,89–30,73 V).
- Software: alle Unterspannungsschwellen über 30,4 V; Startwert für das Herunterfahren 31,5 V statt 30,5 V.

**Nicht gewählt:** C6 = 10 µF (0,1 s), unveränderte Hardware, Hardware ganz ohne Unterspannungsabschaltung.

**Begründung:** Bei 60–100 mΩ Quell- und Leitungswiderstand sackt die Spannung bei 45 A um 2,7–4,5 V ab. Heute schaltet der Hauptschalter dann nach rund 10 µs alles ab. Mit 0,5 s bleibt der Software Zeit, zuerst Motion zu sperren. Die ursprüngliche Anforderung MAIN-003 (`hardware_uv_delay_s` 0,5) wird damit erfüllt und bleibt unverändert.

**Bekannte Grenzen:**
- 47 µF in Bauform 0805: Toleranz ±20 %; der Isolationswiderstand (mindestens rund 1 MΩ) hebt die Schwelle um bis zu 1 %. Bauteil in A3 auswählen und nachrechnen.
- Die Schwellen von Hauptschalter und Motion-Gate überlappen mit ihren Toleranzen (28,0–30,5 V und 28,3–30,2 V). Ergebnis der Prüfung: nicht verändert; die Reihenfolge stellen Firmware und Filterzeiten her. Hängt die Firmware, kann der Rechner zuerst ausgehen. Beide Schwellen werden bei der Inbetriebnahme gemessen.
- Der Leckstrom von C6 hebt die Schwelle um bis zu 0,3 V an, und C6 hat bei kleiner Spannung 27 bis 32 % weniger Kapazität: Ein Einbruch auf 25 V wird typisch nur 0,35 s überbrückt; die 0,5 s gelten für flache Einbrüche. Unter rund 33,7 V kann das Einschalten ausbleiben.
- Beim Anstecken des Akkus dauert es rund 0,7 s (bis 1,7 s, bei leerem Akku bis 2,9 s), bis der Hauptschalter freigibt. Ein früherer Tastendruck führt zu einem Fehlstart: 3 s warten, nach einem Fehlstart 6 s.

**Folgen:**
- Revision A3: C6 neuer Wert, gleicher Footprint; neuer Bestückplatz für den Filter an U5 (Layoutänderung).
- Firmware: FW-40 bis FW-43 in `../../FIRMWARE_ANFORDERUNGEN.md`.
- `requirements.yaml`, SW-002: angepasst am 2026-12-07 mit E11.

**Rückfallweg:** C6 lässt sich am Prototyp tauschen (10 µF für 0,1 s, 1 nF für den heutigen Zustand); der Filter an U5 kann unbestückt bleiben.

### E2e Überspannungsschwelle der eFuses (GP-05) — entschieden 2026-12-06

**Entscheidung:** Variante A. R43 und R53 werden 402 kΩ (0,1 %) statt 374 kΩ. Die eFuses vor PC- und 5-V-Wandler trennen dann bei 49,44 V (48,3–50,6 V) statt 46,08 V und schalten bei 46,23 V (45,0–47,4 V) wieder ein.

**Nicht gewählt:** unveränderte Schwelle.

**Begründung:** Heute überlappt die eFuse-Schwelle (45,0–47,2 V) mit dem Software-Stopp (45,0 V) und dem Hardware-Motion-Stopp (45,7–46,3 V). Die eFuses können Rechner und Logik trennen, bevor Motion gestoppt ist. Neue Reihenfolge bei steigender Spannung: Chopper, Software-Stopp, Hardware-Motion-Stopp, erst dann eFuses.

**Voraussetzung:** Die Wandler vertragen mindestens 51 V am Eingang. Kaufkriterium: mindestens 55 V. Angabe des Projektinhabers vom 2026-12-06: Ein Wandler ist bereits gekauft und verträgt 55 V dauernd und 60 V in der Spitze. Das passt zur oberen Toleranzgrenze von 50,6 V. Welcher Wandler das ist (PC oder 5 V) und sein Typ sind noch einzutragen; für den zweiten gilt das Kaufkriterium.

**Hinweis zum Grundsatz:** Bei Überspannung kann die Spannung innerhalb von Millisekunden um ein Volt steigen. Die Software ist dann nicht immer vor dem Hardware-Motion-Stopp bei 46 V. Beide tun dasselbe (Motion sperren, Rechner läuft weiter).

**Folgen für Revision A3:** Stückliste und Schaltplanwerte R43 und R53, gleicher Footprint. Firmware: FW-44.

**Rückfallweg:** 374 kΩ bestücken; der Wert lässt sich am Prototyp tauschen.

### E2f Schwellen des Bremschoppers (GP-17) — entschieden 2026-12-06

**Entscheidung:** Die Schwellen bleiben: ein 43,0 V (42,68–43,32 V), aus 42,4 V (42,07–42,73 V). R304 bleibt 10,0 kΩ; CHOP-004 bleibt unverändert.

**Nicht gewählt:** beide Schwellen um 1 V anheben (R304 = 9,76 kΩ).

**Begründung:** Das Risiko aus GP-17 entsteht nur, wenn ein Ladegerät angeschlossen und Motion zugleich eingeschaltet ist. Diesen Zustand verhindert künftig die Ladeerkennung (E10): Während des Ladens bleibt Motion gesperrt, der Chopper hängt dann am abgeschalteten Motion-Bus. Damit bleiben die Vorteile der heutigen Schwellen: 1,7 V Abstand zum Software-Stopp bei 45,0 V und 2,3 V zum Hardware-Motion-Stopp.

**Restrisiko:** Versagt die Firmware und liefert das Ladegerät mehr als etwa 42,7 V, kann ein Chopper nach einem Bremsvorgang eingeschaltet bleiben. Dann begrenzt die Temperaturabschaltung (rund 84 °C) die Erwärmung der Bremswiderstände.

**Rückfallweg:** R304 = 9,76 kΩ bestücken (ein 43,99 V, aus 43,39 V; Rechnung und Simulation in `WERTVORSCHLAEGE.md` und `SIMULATION.md`).

## E3 Absicherung der Abgänge (GP-19) — entschieden 2026-12-06

**Entscheidung:** Variante D, keine Änderung. In den Abgängen gibt es weiterhin weder Schmelzsicherungen noch eFuse-Kanäle. TOP-005, MOT-005 und LIFT-002 bleiben unverändert und gesperrt. Alle Abgänge hinter dem Motion-Gate sind nur gemeinsam geschützt.

**Nicht gewählt:** A (Flachsicherungen je Abgang: Arme 30 A, Fahrantrieb 15 A, Lift-Wandler 10 A, dazu je Gelenk im Armkabelbaum), B (elektronischer Schalter je Abgang), C (alle Leitungen für 64 A, also 10–16 mm²).

**Schutz, der bleibt:**
- Kurzschluss: Motion-Gate ab 86–115 A in Mikrosekunden.
- Überlast: Software-Stopp über 50 A nach 2 s (SW-001, FW-50); Motion-Gate ab 57–64 A nach 0,35–0,68 s (seit C10 = 10 µF nach 0,11–0,21 s, mit A4 ab 58–66 A).
- Fehlerstrom im Stillstand: neue Ruhestromprüfung der Firmware (FW-52).

**Restrisiko, vom Projektinhaber getragen:** Ein schleichender Fehler in einem Abgang, etwa durchgescheuerte Isolation, wird während einer Bewegung nicht begrenzt, solange sein Strom unter 50 A bleibt. Die Leitungen vertragen dauerhaft etwa (Richtwerte, warm verlegt): Lift-Wandler 1,0 mm² rund 13 A, Fahrantrieb 1,5 mm² rund 17 A, Gelenkzuleitungen 1–2,5 mm² 13–23 A, Arme 4 mm² rund 30 A. Im beaufsichtigten Prototyp ist das ein kleines Risiko, beim Kunden ein Brandrisiko. GP-19 bleibt deshalb in `findings.json` offen und ist vor einer Freigabe für den Kundeneinsatz neu zu bewerten.

**Teilpunkt Akkuleitung — entschieden 2026-12-06:** Die Akkuleitung 6 mm² wird als Silikonkabel ausgeführt; der Projektinhaber verbaut sie so. Grund: PVC-Kabel dieser Stärke verträgt warm verlegt nur rund 40 A, die Akkusicherung hat 60 A. In der externen Stückliste bei der Freigabe des Kabelbaums eintragen (`EXT_CABLES`). Silikonkabel hat feine Litzen und oft einen größeren Außendurchmesser; die Kabelschuhe (`EXT_LUG_BATT`) und das Crimpwerkzeug müssen dafür geeignet sein.

**Rückfallweg:** Variante A lässt sich jederzeit ohne Änderung der Platine nachrüsten: Sicherungshalter in den Kabelbaum der Abgänge, dazu TOP-005 und LIFT-002 ändern.

**Nachtrag 2026-12-16 — Lift-Wandler mit 20 A:** Der gekaufte Lift-Wandler liefert 24 V / 20 A statt der geplanten 10 A (LIFT-001). Seine Strombegrenzung schützt den Stecker J8 (12 A) und die Leitung 1,0 mm² (rund 13 A) damit nicht mehr: Bei leerem Akku kann er rund 19 A aus dem Abgang ziehen. Empfohlen war eine 10-A-Sicherung in der Zuleitung. **Der Projektinhaber verzichtet darauf und trägt das Restrisiko** („Wir können nicht alles 100 % absichern.“). Rückfallweg unverändert: Sicherungshalter im Kabelbaum nachrüsten, keine Änderung der Platine. PC- und Lift-Wandler haben kein Typenschild und kein Datenblatt; an dessen Stelle tritt die Messung am Labornetzteil (`verification-plan.md`, V3). Die Akkuleitung ist rund 60 cm je Ader lang; der Projektinhaber verlegt Plus und Minus eng nebeneinander (Zusage vom 2026-12-16). Bewertung: [`../2026-12-16-angaben-a1-a2-a4/`](../2026-12-16-angaben-a1-a2-a4/README.md).

## E4 Motion-Stopp (GP-20) — entschieden 2026-12-06/07

Drei Teilfragen: E4a Arme beim Abschalten, E4b defekter Motion-Schalter, E4c Not-Halt an J22.

### E4a Arme beim Abschalten — entschieden 2026-12-06

**Ausgangslage:** Jede Abschaltung von Motion nimmt allen Antrieben sofort den Strom. Die Armgelenke lassen sich ohne Strom von außen drehen und haben keine Bremsen; die Arme fallen. Der Lift hält ohne Strom, denn seine Spindel ist selbsthemmend, ebenso die Getriebe der beiden Fahrmotoren (Projektinhaber, 2026-12-25).

**Entscheidung:** Variante A. Vor jedem geplanten Abschalten von Motion legen Linux und Firmware die Arme in einer Ablageposition ab; erst dann trennt das Motion-Gate. Geplant sind: Herunterfahren, Laden und die Unterspannungsstufe „Motion sperren". Meldet Linux die Ablage nicht innerhalb einer Höchstzeit, sperrt die Firmware trotzdem.

**Ergänzt am 2026-12-23** (Nachtrag am Ende): Auch bei Übertemperatur und ausgefallenen Messwerten zuerst ablegen; „abgelegt“ muss Linux nach der Bitte neu melden.

**Bleibt ein Sofort-Stopp (die Arme fallen):** Kurzschluss, Überstrom und Überspannung in der Hardware, Watchdog, Not-Halt an J22, langer Tastendruck sowie die schnellen Software-Stopps (Strom FW-50, Überspannung FW-44, Spannungseinbruch FW-42, fehlendes Lebenszeichen FW-21, Ruhestrom FW-52).

**Nicht gewählt (jetzt):** B Haltebremsen in Schulter und Ellbogen, C Federn zur Gewichtsentlastung, D keine Änderung. B und C sind Änderungen an der Armmechanik und lassen sich mit der Konstruktion der Arme wieder aufgreifen.

**Restrisiko:** Bei jedem Sofort-Stopp fallen die Arme. Wie gefährlich das ist, hängt vom Armgewicht ab, das noch nicht bekannt ist. Vor dem Einsatz beim Kunden neu bewerten.

**Vorschlag für die ersten Tests mit Antrieben (nicht entschieden):** Arme mechanisch abstützen oder im Bewegungsbereich begrenzen. Tests mit Antrieben nur nach ausdrücklicher Freigabe und mit anwesender Person (`AGENTS.md`).

**Folgen:** Keine Änderung an der Platine. Firmware: FW-12, FW-64 und FW-91 in `../../FIRMWARE_ANFORDERUNGEN.md`. Linux/ROS: Ablageposition und Rückmeldung an die Firmware; die Schnittstelle ist offen.

**Rückfallweg:** Höchstzeit für die Ablage auf 0 s setzen ergibt den heutigen Sofort-Stopp.

### E4b Defekter Motion-Schalter — entschieden 2026-12-07

**Ausgangslage:** Leitet Q7 oder Q8 nach einem Defekt dauerhaft, versorgen die Dioden von Q9/Q10 den Motion-Bus weiter. Dann wirkt kein Stopp mehr, der über das Motion-Gate geht: Software-Stopp, Überstrom, Watchdog, Ladesperre und Not-Halt an J22. Heute erkennt das nichts.

**Entscheidung:** Variante A. Die Firmware prüft den Motion-Schalter vor jeder Freigabe und nach jedem Stopp über die Spannung hinter dem Gate (`MOTION_BUS_ADC`) im Vergleich zur Akkuspannung. Bleibt die Spannung bei gesperrtem Gate knapp unter der Akkuspannung, gilt der Schalter als defekt. Zweiter Abschaltweg ist der Hauptschalter: keine Freigabe mehr, Fehler melden, Linux schaltet die Antriebe über CAN ab, der Roboter fährt herunter; reagiert Linux nicht, schaltet die Firmware hart ab. Der Roboter bleibt bis zur Reparatur gesperrt.

**Nicht gewählt (jetzt):** B Überwachung in Hardware, die selbsttätig den Hauptschalter öffnet; C zweiter unabhängiger Schalter im Motion-Pfad; D keine Änderung. C wird mit der endgültigen Sicherheitsarchitektur vor dem Einsatz beim Kunden entschieden (Prüftor `final_emergency_stop_and_motion_safety_architecture` in `requirements.yaml`).

**Restrisiko:** Hängt zugleich der ESP32, wird der Defekt nicht erkannt (zwei Fehler gleichzeitig). Während der Prüfzeit nach einem Stopp bleiben die Antriebe versorgt.

**Folgen:** Keine Änderung an der Platine. Firmware: FW-65 und FW-66 in `../../FIRMWARE_ANFORDERUNGEN.md`. Am Prototyp messen, wie schnell die Spannung hinter dem Gate nach dem Sperren fällt; fällt sie zu langsam für eine sichere Unterscheidung, braucht A3 einen Entladewiderstand.

**Rückfallweg:** B oder C in einer späteren Revision.

### E4c Not-Halt an J22 — entschieden 2026-12-07

**Entscheidung:** Variante A. Der Not-Halt bleibt einkanalig an J22 und wirkt in der Hardware auf das Motion-Freigabe-Latch: Sofort-Stopp, der Rechner läuft weiter, ein abgezogenes oder gerissenes Kabel wirkt wie ein gedrückter Not-Halt. J22 wird in A3 robust gemacht:
- Schutzwiderstand an Pin 1, damit ein Kurzschluss im Kabel die 3,3-V-Versorgung nicht einbrechen lässt (heute: Neustart des ESP32 und harte Abschaltung des ganzen Roboters).
- Strom durch den Kontakt auf einige mA erhöhen (heute 0,033 mA), damit übliche Not-Halt-Kontakte zuverlässig schließen.
- ESD-Schutzdioden an Pin 1 und Pin 2.

Die Werte werden in A3 gerechnet. Am Roboter: Not-Halt-Taster mit Öffnerkontakt und Zwangsöffnung.

**Nicht gewählt:** B zweiter Kanal, der ohne Firmware direkt den Hauptschalter abschaltet; C Platine unverändert.

**Restrisiko:** Bei defektem Motion-Schalter wirkt der Not-Halt nur noch über die Firmware und den Hauptschalter (E4b); hängt zugleich der ESP32, wirkt er nicht. Die endgültige Not-Halt-Ausführung für das Produkt wird zusammen mit dem zweiten Motion-Schalter vor dem Einsatz beim Kunden entschieden.

**Hinweis für Fahrtests:** Ein Funk-Not-Halt, dessen Empfänger ein Relais an J22 öffnet, erlaubt das Stoppen aus der Entfernung. Nur ein Gerät verwenden, das als Not-Halt gebaut ist; ein Funk-Relaismodul aus dem Modellbau öffnet beim Ausfall nicht sicher.

**Folgen für Revision A3:** neue Bauteile an J22 (Paket P3); damit ist der J22-Teil von GP-14 entschieden. Zu prüfen: ein Leseeingang des ESP32 für den Zustand von J22, damit die Firmware den Not-Halt als Ursache anzeigen und protokollieren kann (FW-72).

**Rückfallweg:** die heutigen Werte bestücken (Pin 1 direkt, Pull-down 100 kΩ).

## E5 Überspannungsschutz am 5-V-Eingang (GP-07) — entschieden 2026-12-07

**Ausgangslage:** Der externe 5-V-Wandler wird über die eFuse U4 aus der Akkuspannung versorgt und speist die 5 V über J11 zurück. Daran hängen über U12 der ESP32 mit der Logik, der CAN-Baustein und der LED-Streifen (bis 5 A). Gelangt die Akkuspannung auf diese Leitung, begrenzt nur U4, und das erst nach bis zu 25 ms.

**Entscheidung:** Variante C, keine Änderung an der Platine. Stattdessen:
- **Galvanisch getrennter 5-V-Wandler ist Pflicht.** Ein Durchlegieren vom Eingang auf den Ausgang ist dann praktisch ausgeschlossen. Kandidat Mean Well DDR-30L-5: laut Händlerangabe verstärkte Isolation 4 kV; im Datenblatt des Herstellers vor dem Kauf bestätigen.
- **Kodierte Stecker.** J7–J12, J14 und J15 sind alle derselbe zweipolige Phoenix-Stecker (MSTB 2,5/2-GF-5,08, Gegenstecker 1777989). Der Stecker an J11 muss sich mechanisch von allen Steckern mit Akkuspannung unterscheiden, vor allem vom Eingang des 5-V-Wandlers. Phoenix bietet für die MSTB-Reihe Kodierprofile an; ob sie zu genau diesen Typen passen, vor der Bestellung prüfen. Dazu die Kabel beschriften.

**Nicht gewählt:** A Überspannungsschalter am 5-V-Eingang auf der Platine, B Kurzschließer (Crowbar), D keine Änderung.

**Restrisiko:** Ein Verdrahtungsfehler, der die Kodierung umgeht (falsch belegter oder falsch gecrimpter Stecker, Messleitungen bei der Fehlersuche), oder ein Regelfehler im Wandler selbst bringt eine Überspannung ungehindert auf die 5-V-Leitung. Folge: Logik zerstört, Brandrisiko am LED-Streifen. Motion bleibt dabei gesperrt (Watchdog, Selbsthaltung fällt weg). GP-07 bleibt in `findings.json` offen. Empfehlung für den Kauf: ein Wandler mit eigenem Überspannungsschutz am Ausgang.

**Folgen:** Kaufkriterium „galvanisch getrennt" in `README.md` und `requirements.yaml` (LOGIC-002). Kodierprofile und Beschriftung bei der Freigabe des Kabelbaums festlegen (`EXT_CABLES`).

**Rückfallweg:** Variante A in einer späteren Revision.

**Nachtrag 2026-12-16:** Als 5-V-Wandler ist der Mean Well DDR-30L-5 festgelegt. Er ist von 4,5 bis 5,5 V einstellbar und schaltet bei Überspannung erst zwischen 5,75 und 7 V ab; U12 verträgt höchstens 6 V. Der Schutz des Wandlers deckt die Logik also nicht ab. Das oben beschriebene Restrisiko „Regelfehler im Wandler“ gilt weiter; **der Projektinhaber hat am 2026-12-16 bestätigt, dass U12 nicht getauscht wird.** Maßnahme ohne Änderung der Platine: Einsteller auf 5,0 V lassen und mit Lack sichern (in die Montageanleitung).

## E6 Batterieanschluss (GP-10) — entschieden 2026-12-07

**Ausgangslage:** Plus (J1) und Minus (J2) sind gleiche M5-Einpressklemmen; Ringkabelschuhe lassen sich vertauschen. Die Schaltung ist nicht verpolungsfest: Bei vertauschtem Akku werden U1 (LM74930) und U11 (INA228) zerstört, zwei 10-Ω-Widerstände führen rund 4 A und verbrennen; die 60-A-Sicherung löst nicht aus. Die Schraubachse von J2 zeigt auf die blanke Klemme J1. Beim Anziehen mit 2,2 Nm ohne Gegenhalten wirken rund 289 N auf eine Stiftreihe (garantiert 4 × 30 N).

**Entscheidung:** Variante C, nur die Grundmaßnahmen:
- J2 um 180° drehen, damit ein abrutschender Schlüssel nicht auf J1 trifft.
- Plus und Minus sowie die Ausrichtung groß auf die Platine drucken.
- Rote und schwarze Isolierkappen auf die Klemmen.
- Beim Anziehen mit einem zweiten Schlüssel gegenhalten; in der Montageanleitung festlegen.

**Begründung des Projektinhabers:** Platine und Akku werden einmalig von Fachpersonal montiert; ein weiterer Schutz ist deshalb nicht nötig.

**Ergänzt am 2026-12-23** (Nachtrag am Ende): J1 und J2 werden nach der ersten Montage nicht mehr gelöst, getrennt wird am Akku.

**Nicht gewählt:** A verpolsicherer Batteriestecker im Akkukabel, B unterschiedliche Bolzengrößen.

**Restrisiko:** Ein Verpolen bei Montage oder Akkutausch zerstört U1 und U11 und verbrennt die Widerstände; die Sicherung schützt davor nicht. GP-10 bleibt in `findings.json` offen.

**Vorschlag für die Montageanleitung (nicht entschieden):** Polarität vor dem Anschließen mit einem Messgerät prüfen und die Akkusicherung erst danach einsetzen; dann wird an den Klemmen ohne Spannung geschraubt.

**Folgen für Revision A3:** Drehung von J2 und Bestückungsdruck (Paket P4). `rev-a/design/POWER_STAGE.md` setzt eine verpolsichere Verdrahtung voraus („keyed positive-polarity wiring“); diese Annahme entfällt und wird in A3 angepasst. Isolierkappen in die externe Stückliste.

**Rückfallweg:** Variante A lässt sich ohne Platinenänderung im Akkukabel nachrüsten (kein Stecker der XT-Serie, PCB-003).

**Nachtrag 2026-12-18:** Die Akkukabel führen von J1 und J2 nach außen zum linken Platinenrand (Entscheidung des Projektinhabers). Aufdruck auf der Platine: Pfeil nach links mit „KABEL“ über dem Plus- und dem Minuszeichen (Schritt 4b im Arbeitsprotokoll).

## E7 Befestigung und Abstützung (GP-13) — entschieden 2026-12-07

**Ausgangslage:** Die Platine (280 × 260 mm, bestückt rund 410 g) hängt an vier M3-Löchern H1–H4. J2 liegt 104 mm vom nächsten Loch; 10 N biegen die Platine dort um 1,65 mm durch. In den Innenlagen liegt Kupfer (`LOGIC_GND`, `BATT_N`, `V3V3`) 0,25 mm von der Lochwand. C312/C313 (35 mm hoch) und D63 (TO-220 mit spannungsführender Fahne) stehen ungestützt.

**Entscheidung:** Variante A, begrenzt durch den Projektinhaber:
- **Höchstens sechs zusätzliche M3-Befestigungslöcher** als Layoutänderung in A3, zusammen also höchstens zehn. Vorschlag für die Lage: zwei nahe J1/J2, zwei nahe den Armklemmen J3–J6, ein bis zwei in der Mitte.
- **Kupferfreier Ring** von etwa 1,5 mm auf allen Lagen um jedes Befestigungsloch, auch um H1–H4.
- C312/C313 und D63 werden festgeklebt oder gehaltert, die Fahne von D63 wird isoliert.
- Die Zugentlastung der Kabel baut der Projektinhaber am Träger direkt vor der Platine.

**Nicht gewählt:** mehr als sechs zusätzliche Löcher; B (nur Zugentlastung, keine neuen Löcher); C (keine Änderung).

**Ergänzung des Projektinhabers (2026-12-07):** Die Lage der neuen Löcher legt das Layout fest, dort, wo sie mechanisch am meisten bringen und am wenigsten stören. Der Projektinhaber passt die Halterung daran an. Die Durchbiegung mit den neuen Löchern wird in A3 nachgerechnet und die Lochlage für die Halterung als Zeichnung ausgegeben.

**Folgen für Revision A3:** Layout (Paket P4): neue Löcher, Sperrflächen um alle Löcher, Platz für die Halterung der hohen Bauteile. Externe Stückliste: Abstandshalter, Kleber oder Halter, Isolierung für D63.

**Rückfallweg:** Zusätzliche Löcher bleiben ungenutzt; die vier Ecklöcher genügen allein wie bisher.

## E8 Schutzlack (GP-08) — entschieden 2026-12-07

**Ausgangslage:** Alle Netzklassen haben 0,2 mm Abstand, eine Regel nach Spannung gibt es nicht. An 27 Stellen auf den Außenlagen liegt ein Lötanschluss mit 42 V nur 0,20–0,39 mm von einem anderen Netz entfernt. IPC-2221B verlangt für Bauteilanschlüsse bei 31–50 V 0,4 mm ohne Lack und 0,13 mm mit Lack. Die hochohmigen Teiler (bis 2,69 MΩ) reagieren auf Kriechströme: 10 MΩ parallel zu R27 senken die Überspannungsschwelle des Hauptschalters um 6,8 %, von 44,5 V auf rund 41,5 V.

**Entscheidung:** Variante B. Kein Schutzlack. In A3 werden die 27 Stellen auf mindestens 0,4 mm aufgeweitet (Paket P2).

**Nicht gewählt:** A Schutzlack auf der bestückten Platine, C keine Änderung.

**Restrisiko:** Gegen Feuchtigkeit, Kondenswasser und Schmutz schützt nur das Gehäuse. Kriechströme an den hochohmigen Teilern können Schutzschwellen verschieben; im ungünstigen Fall schaltet der Hauptschalter schon bei vollem Akku (42 V) ab. Ob die Serienplatine Lack bekommt, ist vor dem Einsatz beim Kunden neu zu entscheiden (Küche, Kondenswasser). GP-08 bleibt offen bis zum Nachweis in A3.

**Folgen für Revision A3:** In KiCad eine Regel anlegen, die 42-V-Netze auf den Außenlagen mit mindestens 0,4 mm gegen andere Netze prüft, damit die Abstände im DRC nachgewiesen sind. Die Regel verschärft die Prüfung und schwächt keine bestehende ab. Empfehlung: Flussmittelreste nach dem Bestücken entfernen lassen, weil sie Kriechströme begünstigen.

**Rückfallweg:** Schutzlack lässt sich jederzeit nachträglich auftragen; mit den aufgeweiteten Abständen braucht es dafür keine Layoutänderung.

## E9 Lokale Kontonamen im Repository (GP-25) — zurückgestellt 2026-12-07

**Ausgangslage:** Beim früheren Layoutstand wurden absolute Dateipfade mit einem lokalen Kontonamen gespeichert (`/Users/…`). Stand 2026-12-07 steht der Name noch in sieben Dateien des aktuellen Stands:
- fünf A2-Berichte unter `rev-a2-layout-280x260/reports/`: `electrical-parity.json`, `power-and-critical.json`, `retest-2026-11-16.json`, `retest-methods.json`, `verification-processes.json`;
- zwei Manifeste: `rev-a2-layout-280x260/manufacturing/REV_A_BOM_MANIFEST.json` und `rev-a2-layout-280x260/manufacturing/DRAFT_NOT_RELEASED/DRAFT_MANIFEST.json`.

Diese Dateien sind über Prüfsummen verkettet und werden nicht nachträglich bearbeitet. In der Git-Historie enthalten 14 Commits auf mehreren Zweigen solche Pfade. Den Kontonamen im Text von GP-25 in `findings.json` hat der Agent am 2026-12-07 durch einen Platzhalter ersetzt.

**Entscheidung des Projektinhabers:** zurückgestellt. Der Projektinhaber stellt das Repository auf privat; vorerst wird nichts geändert. E9 wird entschieden, bevor das Repository wieder öffentlich wird.

**Nachtrag 2026-12-24, Entscheidung des Projektinhabers: Das Repository bleibt öffentlich** und soll Open Source werden, wenn alles fertig ist. Dateien und Git-Historie werden vorerst nicht bereinigt. Vor der Veröffentlichung als Open Source noch offen: eine Lizenz für alle Teile (heute stehen in den Paketen teils MIT, teils „Proprietary“ oder „All rights reserved“) und die folgenden Prüfschritte.

**Prüfung vor einer erneuten Veröffentlichung** (im Wurzelverzeichnis des Repositorys):

```bash
git grep -nE '/Users/|C:\\Users'
git log --all --oneline -S'/Users/'
git log --all --oneline -S'C:\Users'
```

**Möglichkeiten für die spätere Entscheidung:**
- A: nichts weiter tun; der Name bleibt im aktuellen Stand und in der Historie.
- B: nach Revision A3 die überholten A2-Berichte und Manifeste löschen; der Name verschwindet aus dem aktuellen Stand, die Historie behält ihn. Empfehlung vom 2026-12-07.
- C: Historie aller Zweige umschreiben. Alle Commit-Kennungen ändern sich, die Prüfsummenkette der Berichte stimmt nicht mehr, jede Kopie muss neu geklont werden, alte Stände entfernt GitHub nur auf Anfrage an den Support, und frühere Kopien Dritter behalten den Namen. Nur durch den Projektinhaber, nicht durch einen Agenten.

**Hinweis:** Auch im privaten Repository sehen alle, die Zugriff haben, den Namen. Neue Berichte (ab A3) entstehen ohne absolute Pfade; diese Regel gilt bereits (`AGENTS.md` der PMU).

## E10 Laden im eingeschalteten Zustand — entschieden 2026-12-06

**Entscheidung des Projektinhabers:**
- Der Roboter fährt selbstständig in eine Ladestation und lädt über Kontakte, ohne Kabel.
- Ein Hall-Stromsensor an der Ladeseite des Akkus meldet dem ESP32, ob geladen wird. Solange geladen wird, fährt der Roboter nicht los.
- Bei 95 % Ladung schaltet die Ladestation das Ladegerät ab. Danach hebt die Firmware die Sperre auf, und der Roboter kann die Station selbstständig verlassen.

**Folgen für Revision A3:**
- Neuer Anschluss für den Sensor (3,3 V, Signal, Masse) mit Strombegrenzung der Versorgung, Serienwiderstand, ESD-Schutz und Filter am Signal. Ein Kurzschluss im Sensorkabel darf die 3,3-V-Versorgung nicht einbrechen lassen (vgl. GP-14, J22).
- Signal an IO8 des ESP32 (letzter freier Eingang des ADC1, kein Strapping-Pin).
- Empfohlen ist ein Sensor mit analogem Ausgang. Dann kann die Firmware Leitungsbruch und Kurzschluss erkennen und den Ladestrom für den Ladezustand mitzählen; der INA228 sieht den Ladestrom nicht, weil er über den getrennten Ladeanschluss fließt.
- Galvanische Trennung durch den Hall-Sensor ist erwünscht: Ob Lade- und Entlademinus des BMS gleiches Potenzial haben, ist unbekannt.
- `requirements.yaml`: neuer Eintrag zur Ladeerkennung bei der Umsetzung.
- Firmware: FW-90 bis FW-94 in `../../FIRMWARE_ANFORDERUNGEN.md`.

**Ergänzungen des Projektinhabers (2026-12-06):**
- Die Station ist in Planung. Sie misst die Spannung und beendet das Laden über eine Spannungsschwelle. Hinweis dazu: Der Roboter zieht beim Laden 25–65 W, die Spannung an den Kontakten hängt deshalb vom Strom ab. Die Schwelle für 95 % ist am echten Akku mit eingeschaltetem Roboter zu ermitteln. Bleibt der Roboter nach dem Laden angedockt, braucht die Station eine tiefere Schwelle zum Wiedereinschalten.
- Die Sperre betrifft gewollt alle Antriebe am gemeinsamen Motion-Gate: Fahrantrieb, Arme und Lift.

**Sensorvorschlag** (Datenblattwerte der Händlerseiten, nicht geprüft):

| | Pololu 5240 (Allegro ACS71240KEXBLT-010B3) | Modul mit ACS712, 5 A |
|---|---|---|
| Versorgung | 3,0–3,6 V, passt direkt zur Platine | 5 V |
| Messbereich, Empfindlichkeit | ±10 A, 132 mV/A | ±5 A, 185 mV/A |
| Nullpunkt | 1,65 V | 2,5 V, bei 5 A bis 3,4 V: braucht einen Teiler vor dem ESP32 |
| Preis | rund 5 $ | rund 2–6 € |
| Bewertung | **empfohlen** | billiger; Baustein vom Hersteller nicht mehr für neue Entwicklungen empfohlen, Qualität der Module schwankt |

Bei 2 A Ladestrom ändert sich der Ausgang des Pololu-Moduls um 0,26 V; das reicht für eine sichere Erkennung.

**Eingang auf der Platine (A3):** Stecker mit 3,3 V (über Widerstand oder PTC begrenzt), Signal und Masse. Am Signal Serienwiderstand, Filterkondensator, ESD-Diode und ein Pull-down von etwa 100 kΩ: Ein abgezogenes Kabel liest dann 0 V statt der 1,65 V im Ruhezustand und wird als Fehler erkannt.

**Rückfallweg:** Ohne Sensor bleibt das Laden nur im ausgeschalteten Zustand erlaubt; dann R304 = 9,76 kΩ nach E2f.

**Ergänzt am 2026-12-23** (Nachtrag am Ende): Die Ladestation wird ein eigenes Projekt. Bis dahin gilt dieser Rückfallweg.

## E11 Stufen bei schwachem Akku (SW-002) — entschieden 2026-12-07

**Ausgangslage:** Nach E2d lagen „Aufträge ablehnen" und „Herunterfahren" beide bei 31,5 V. Seit E10 fährt der Roboter selbstständig zur Ladestation; er muss sie erreichen, bevor Motion gesperrt wird. Akku: 10 Zellen in Reihe, voll 42 V, BMS-Abschaltung 27,5 V. Hardware: Unterspannung Hauptschalter 29,0 V (bis 30,4 V), Motion-Latch 29,3 V (bis 30,7 V). Unter Last sinkt die Spannung bei 45 A um 2,7–4,5 V.

**Geändert am 2026-12-23:** Stufen 35,0 / 34,5 / 33,0 V statt der Werte unten, dazu eine Einschaltsperre (Nachtrag am Ende).

**Entscheidung:** Variante B. Drei Spannungsstufen, ausgewertet ohne Lasteinbruch (Spannung plus Strom mal Quellwiderstand, FW-43), dazu eine schnelle Stufe und die Rückfahrt nach Ladezustand:

| Stufe | Startwert | Zeit | Wirkung |
|---|---|---|---|
| 1 Warnung | unter 33,5 V (3,35 V je Zelle) | 10 s | Meldung, LED |
| 2 Zur Ladestation | unter 33,0 V (3,30 V je Zelle) oder Ladezustand unter 20 % | 5 s | keine neuen Aufträge, laufenden Auftrag beenden, Station anfahren |
| 3 Herunterfahren | unter 31,5 V (3,15 V je Zelle) | 5 s | Arme ablegen, Motion sperren, Linux herunterfahren, aus |
| Spannungseinbruch | gemessene Spannung unter 31,0 V | 20 ms | Motion sofort sperren |

Den Ladezustand schätzt die Firmware aus Entladestrom (INA228) und Ladestrom (Hall-Sensor). Die Kapazität wird über einen vollständigen Lade- und Entladezyklus eingelernt; bis dahin gelten nur die Spannungsstufen. Bei Widerspruch gilt die vorsichtigere Stufe. Die frühere eigene Stufe „Motion sperren" entfällt; das geschieht beim Herunterfahren.

**Nicht gewählt:** A nur Spannungsstufen.

**Bekannte Grenzen:** Wie viel Fahrstrecke zwischen Stufe 2 und Stufe 3 bleibt, hängt von den Zellen ab; die Spannung fällt kurz vor leer schnell. Die Einbruchschwelle liegt 0,27 V über der oberen Toleranz der Motion-Latch (30,73 V); mit kalibrierter Messung (±0,2 V, FW-34) bleibt wenig Abstand. Bei hohem Strom und halbvollem Akku kann sie ansprechen.

**Folgen:** `requirements.yaml` SW-002 und `REQUIREMENTS_TRACEABILITY.md` geändert; Firmware FW-40, FW-41, FW-42, FW-45 und Startwerte in `../../FIRMWARE_ANFORDERUNGEN.md`. Am Prototyp Entladekurve, Kapazität und Quellwiderstand messen und die Werte abstimmen.

**Rückfallweg:** Alle Werte sind Parameter (FW-01); die bisherigen Werte stehen als Kommentar bei SW-002.

## E12 Firmware-Update des ESP32 ohne Abschaltung (GP-21) — entschieden 2026-12-07

**Ausgangslage:** Fällt `ESP_MAIN_HOLD` nach dem Startfenster weg, trennt der Hauptschalter sofort (gewollt, SW-003). Jeder Neustart des ESP32 schaltet deshalb den ganzen Roboter ab, auch mitten in einem Update. Flashen geht heute nur mit externer 5-V-Versorgung an J11 oder gehaltenem TP33; eine Anleitung fehlt.

**Entscheidung:** Variante B, mit A als Rückfallweg.
- B: Update im Betrieb, nur Software. Linux überträgt das neue Programm an den laufenden ESP32 (CAN oder Service-UART); der ESP32 schreibt es in den zweiten Programmbereich, prüft Prüfsumme und Signatur, friert `ESP_MAIN_HOLD` mit der Haltefunktion des ESP32-S3 ein und startet neu. Startet das neue Programm nicht sauber, kehrt er zum vorherigen zurück. Motion ist während des Updates gesperrt.
- A (Rückfallweg und erstes Aufspielen): in der Werkstatt bei ausgeschaltetem Roboter, ESP32 über externe 5 V an J11 versorgt, Flashen über J21. Eine Anleitung wird geschrieben.

**Nicht gewählt:** C eigene Halteleitung von Linux (Hardware-Änderung an der gesperrten Sicherheitslogik).

**SW-003 bleibt unberührt:** Die Haltefunktion überbrückt nur einen gewollten Software-Neustart. Bricht die 3,3-V-Versorgung ein, geht die Haltefunktion verloren und der Hauptfehler-Speicher schaltet wie bisher ab. Motion wird nach dem Neustart nicht selbsttätig freigegeben.

**Bekannte Grenzen:** Laut Hersteller übersteht die Haltefunktion einen Chip- und Systemreset; auf dieser Platine ist das am Prototyp zu messen. Hängt das neue Programm, bleibt der Roboter eingeschaltet, bis ein langer Tastendruck ihn abschaltet; dieser wirkt laut Konstruktion auch bei festgehaltener Selbsthaltung und ist im motorlosen Test zu prüfen (`rev-a/design/WAKE_IO.md`).

**Folgen:** Keine Änderung an der Platine. Firmware: FW-81 bis FW-83 in `../../FIRMWARE_ANFORDERUNGEN.md`. Werkstatt-Anleitung als eigene Aufgabe (Abschnitt 4 der Statusübersicht). Signaturschlüssel nicht im Repository ablegen (`AGENTS.md`). *Geändert am 2026-12-07 mit E13 (F11): nur Prüfsumme, keine Signatur.*

**Rückfallweg:** Variante A.

## E13 Änderungsliste für Revision A3 — entschieden 2026-12-07

**Ausgangslage:** Entwurf der Änderungsliste mit offenen Fragen F1–F11 in [AENDERUNGSLISTE_A3.md](AENDERUNGSLISTE_A3.md), Abschnitt 7.

**Entscheidung:** F1–F5, F7 und F8 wie empfohlen:
- F1: Revision A3 entsteht in einem neuen Ordner `rev-a3-layout-280x260/` als Kopie von A2. A2 bleibt unverändert als Referenz. Der Ordner wird zu Beginn der Zeichenarbeit angelegt; dann werden PMU-`AGENTS.md`, `README.md` und `context/index.json` umgestellt.
- F2: C10 wird 10 µF (WIMA MKS4D051006B00KSSD, 100 V, gleiches Raster 27,5 mm). Das Motion-Zeitglied beträgt dann 0,16 s (0,12–0,23 s) und endet sicher vor dem des Hauptschalters (0,33–0,77 s).
- F3: J22 mit 220 Ω an Pin 1, R239 220 Ω, R238 1,5 kΩ, C243 100 nF, ESD-Dioden an Pin 1 und Pin 2; `MOTION_PERMIT` über 1 kΩ an IO47 als Leseeingang.
- F4: Hall-Sensor Pololu 5240 (Allegro ACS71240KEXBLT-010B3), Stecker JST GH 3-polig stehend. Strombegrenzung der Sensorversorgung: in A3 einen Lastschalter mit fester Strombegrenzung prüfen, sonst rückstellbare Sicherung 50 mA.
- F5: `PC_EFUSE_FAULT_N` mit Pull-up und Serienwiderstand an IO15, sofern das Layout die Leitung ohne Umwege erlaubt.
- F7: Keine zweite feste Verbindung zwischen `LOGIC_GND` und `BATT_N`. NT9 wird robust ausgeführt; an zwei Stellen je ein Paar antiparalleler Schottky-Dioden (onsemi MBR140SFT1G).
- F8: Abstandsregel 42 V: offene Pads von 42-V-Netzen gegen alle anderen Netze auf den Außenlagen mindestens 0,4 mm. Eine benannte Ausnahme je Feinraster-IC (U1, U2, U3, U4, U11, U15, U30) erlaubt Pin gegen Pin im selben Gehäuse 0,2 mm. Aufzuweiten sind 22 Pads an Einzelbauteilen sowie die Fächerbahnen an 23 IC-Pins.

**Ergänzung 2026-12-07:** F6, F9 und F11 nach Besprechung:
- F6: Bereitsignal des Choppers nach dem Ruhestromprinzip. Ein dritter Optokoppler VOS618A-3T, gespeist aus `CHOP_FAULT_PWR` über 4,7 kΩ, meldet über IO48 „bereit“ (low), solange Chopper-Versorgung und Referenz laufen. Ohne Meldung gibt die Firmware Motion nicht frei (FW-74).
- F9: Die kleineren Punkte wie empfohlen:
  - A3-07: SHDN-Teiler 82 kΩ.
  - A3-17: Serienwiderstände 10 kΩ an IO35–IO38.
  - A3-18/19: Schottky-Dioden an `SYS_BUS_P`, J9 und J10.
  - A3-20: ESD-Dioden an J20, J14, J15 und der LED-Datenleitung.
  - A3-22: Bestückplatz für den Entladewiderstand, unbestückt.
  - A3-35: `MOTION_BUS_P` mindestens 2 mm vom Rand.
  - A3-36: Leitungen der Fernfühl-Diode Q11 als Paar.
- F11: Variante A. Beim Update im Betrieb (FW-82) prüft die Firmware nur die Prüfsumme, keine Signatur. Es gibt keinen Schlüssel zu verwalten.

**Ergänzung 2026-12-07, F10:** Q7–Q10 werden Nexperia PSMN1R4-100ASEJ: gleiches Gehäuse CCPAK1212, gleiche Pinbelegung, ebenfalls für Linearbetrieb ausgelegt, sofort lieferbar (DigiKey 3 066 Stück). Gate-Kondensator 47 nF mit 10 Ω bleibt wie in E2a. Nachrechnung: höchstens 0,59-fache Ausnutzung der SOA bei 125 °C, mit 4,7 mF Lift-Wandler und 5 A Last während der Rampe ([AENDERUNGSLISTE_A3.md](AENDERUNGSLISTE_A3.md), Abschnitt 6, Hinweis 1).

**Nicht gewählt (Ergänzung):**
- F6: nur Plausibilitätsprüfung der Firmware ohne Platinenänderung.
- F11: B Signaturprüfung in der Update-Routine; C sicherer Start im Chip.
- F10: auf PSMN1R0-100ASEJ warten (April 2027); PSMN1R0-100ASF mit 100 nF (nur mit Lastgrenzen während der Rampe); FETs in anderen Gehäusen (neuer Footprint).

**Restrisiko und Grenzen (Ergänzung):**
- F6: Das Bereitsignal prüft Versorgung und Referenz, nicht den Komparator U32. Diesen deckt die Plausibilitätsprüfung ab (Bus über 43,5 V, Chopper nicht aktiv). Damit sind alle freien GPIOs belegt.
- F11: Die Prüfsumme erkennt Übertragungsfehler, aber keine fremde oder manipulierte Firmware. Wer Linux kontrolliert, kann jede Firmware auf den ESP32 laden. Vor dem Einsatz beim Kunden neu entscheiden (Signatur oder sicherer Start).
- F10: Das Datenblatt von PSMN1R4-100ASE ist vorläufig (2024-10-08); vor der Bestellung mit dem aktuellen vergleichen. Höherer Durchlasswiderstand: bei 100 °C höchstens 2,2 statt 1,7 mΩ je FET, bei 45 A etwa 4,5 statt 3,4 W für alle vier FETs. Erwärmung am Prototyp messen.

**Nicht gewählt:**
- F2: 33 µF, 22 µF, 15 µF.
- F7: zweite feste Masseverbindung (Masseschleife).
- F8: Regel ohne Ausnahmen (Pin-Abstände im IC-Gehäuse lassen sich nicht aufweiten).

**Nachtrag 2026-12-18 zu F8:** Der Projektinhaber bestätigt die Erweiterung der benannten Ausnahme: Sie gilt je Feinraster-IC für die eigenen Pads untereinander und für Bahnen und Vias, die in den Gehäuseumriss desselben Bausteins hineinreichen, jeweils 0,2 mm. Grund: Die Anschlussbahn eines Nachbarpins beginnt auf dessen Pad und kann nicht weiter entfernt liegen als das Pad selbst. Regeltext und Netzliste: `rev-a3-layout-280x260/werkzeuge/a3_hv_regel.py`.

**Nachtrag 2026-12-18 zu F9 (A3-36, Fernfühl-Diode Q11):** Der Rückleiter wurde nicht gezeichnet. Eine dünne Bahn im Netz `BATT_N` müsste Mitglied einer Ausnahmegruppe werden, was die Projektregeln für Masseverbindungen ausschließen; eine getrennte Messmasse bräuchte ein eigenes Netz mit Netzbrücke, also eine Schaltplanänderung. **Der Projektinhaber entscheidet: Die Messleitung bleibt in A3, wie sie ist.** Geschätzter Messfehler unter 1 K. Für Rev B vorgemerkt: eigenes Messnetz mit Netzbrücke am Massepin von U2. **Berichtigung 2026-12-24:** Der Versatz ist größer als dort angenommen, 2,2 bis 3,7 mV bei 50 A. Ein ruhender Versatz hebt sich in der Messung von U2 auf; eine Änderung zwischen seinen beiden Teilmessungen zählt mit 4,2 K je Millivolt. Die Leitung bleibt so, bei pulsierendem Motorstrom ist die Meldung zu beobachten.

**Restrisiko und Grenzen:**
- F2: Stromstöße über 57 A werden nur noch rund 0,12 s geduldet. Am Prototyp die Stromspitzen der Antriebe messen (MOT-004, Rev B). Die 10-µF-Folie ist derzeit nicht auf Lager (28 Wochen).
- F3: Ein Kurzschluss zwischen Pin 1 und Pin 2 im Kabel überbrückt den Not-Halt (einkanalig, E4c). Am Roboter ein Kontaktelement für kleine Signale verwenden.
- F4: Mit Sicherung kann die Sensorspannung nach einer Auslösung knapp unter 3,0 V fallen.
- F7: Ob 0,55 V Versatz unter den Low-Schwellen von LM74930 EN und TPS48110 INP liegen, ist in A3 nachzurechnen.

**Folgen:**
- `requirements.yaml`, MOT-004: `requested_delay_s` 0,5 → 0,16 für A3.
- `REQUIREMENTS_TRACEABILITY.md`: MOT-004.
- Firmware: GPIO-Tabelle in `../../FIRMWARE_ANFORDERUNGEN.md` (IO8, IO15, IO47).
- Befunde GP-02, GP-04, GP-08, GP-14 und GP-16 in `findings.json`.

**Rückfallweg:** je Eintrag in der Änderungsliste. C10 kann am Prototyp wieder mit 33 µF bestückt werden; Q7–Q10 können später ohne Layoutänderung als PSMN1R0-100ASEJ bestückt werden; die neuen Bauteile an J22, am Hall-Eingang und die Schottky-Paare können unbestückt bleiben.

## Nachtrag 2026-12-18 zu E1 (Erwärmung ohne Kupferschienen)

**Ausgangslage:** Die Abschätzung in `../../rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md` ergibt bei 50 A Dauerstrom an RSH1 49 K über der Umgebung frei an der Luft und 70 K eingebaut bei wenig Luft (110 °C bei 40 °C Umgebung).

**Entscheidung des Projektinhabers:** Die Platine bleibt an RSH1 unverändert.

**Restrisiko:** Eng eingebaut und bei dauernd 50 A bleibt wenig Reserve. Die Rechnung ist keine Messung.

**Folgen:** Temperaturen an RSH1, Q7/Q8, J1, TH20 und TH21 in der Erprobung bei gestuftem Strom messen. Die Temperaturstufen der Firmware berücksichtigen, dass die NTC bis 24 K weniger zeigen als die wärmste Stelle.

**Rückfallweg:** Mehr Luft um die Platine oder ein geringerer Dauerstrom in der Firmware (SW-001); zusätzliches Kupfer erst in einer späteren Revision.

## Nachtrag 2026-12-18 zur Klemmdiode D415 (Vorprüfung M-03)

**Ausgangslage:** D415 (15 V, zwischen Gate-Leitung und Source der Motion-MOSFETs) hängt nicht an einem eigenen Via, sondern zusammen mit C9 an der Messleitung des Treibers U2 (0,2 mm auf In1, 0,5 mm auf B, Vias 0,6/0,3). Der Eintrag in Schritt 2 des Arbeitsprotokolls war falsch und ist berichtigt.

**Entscheidung des Projektinhabers:** Der Anschluss bleibt, wie er ist.

**Begründung aus der Durchsicht:** Der Strom durch D415 kommt aus C400 über R400 (1 kΩ), höchstens rund 40 mA, dazu kurze Umladeströme. Der Bezugspunkt des Treibers ist der fachlich richtige Anschluss.

**Restrisiko:** Die Ströme sind abgeschätzt, nicht gemessen. Bei einem Kurzschluss am Motion-Bus ist die Gate-Source-Spannung in der Erprobung zu messen (M-03).

**Rückfallweg:** D415 nicht bestücken und R400 mit 0 Ω (wie in der Vorprüfung genannt); eine breitere Anbindung erst mit einer späteren Layoutänderung.

## Nachtrag 2026-12-18: Basismaterial der Leiterplatte A3

**Ausgangslage:** `../../rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md` verlangt FR-4 mit Tg 125–135 °C, weil der Hersteller der Klemmen J1–J6 das Einpressen nur dort qualifiziert hat. Die Preisabfrage vom 2026-12-11 war mit TG 150 gerechnet; diese Angabe war ohne Abgleich in die Fertigungsangaben geraten und ist berichtigt.

**Entscheidung des Projektinhabers:** TG 130, also Material nach der Press-fit-Unterlage.

**Restrisiko:** Weniger Wärmereserve. Die Abschätzung ergibt bei dauernd 50 A und engem Einbau 110 °C am Messwiderstand RSH1.

**Folgen:** Temperaturstufen in der Firmware so legen, dass die Platine deutlich unter der Materialgrenze bleibt (die NTC zeigen bis 24 K weniger als die wärmste Stelle). Der Fertiger nennt sein Laminat mit Tg; die Preisabfrage ist für dieses Material nicht wiederholt.

**Rückfallweg:** Material mit höherem Tg nur nach eigener Vorprüfung des Einpressens an Probestücken.

## Nachtrag 2026-12-18: Firmware – Temperaturstufen, Ändern von Grenzwerten, Abschalten bei Nichtgebrauch, Funk

Die Architektur (Zugriff vom Mac über den Linux-PC, Service-Seite im Browser, Update über CAN) steht in `../../../../docs/decisions/2026-12-18-pmu-service-access-and-can-update.md`.

**Entscheidungen des Projektinhabers:**
- Temperaturstufen als Startwerte, gemessen an den NTC der Platine: Warnung 60 °C, Antriebe geordnet stoppen 70 °C, Herunterfahren 80 °C. Die Werte sind Parameter.
- Schutzgrenzen (Strom, Spannung, Temperatur) dürfen über die Service-Seite jederzeit geändert werden, auch im Betrieb. Empfohlen war: nur bei gesperrten Antrieben.
- Abschalten bei längerem Nichtgebrauch wird eingebaut und steht zunächst auf „nie“.
- WLAN und Bluetooth des ESP32 bleiben aus.

**Restrisiko:** Eine falsch eingegebene Grenze wirkt sofort auf einen fahrenden Roboter. Dahinter bleiben die festen Grenzen der Hardware.

**Folgen für die Firmware:**
- Jeder Parameter behält feste Grenzen; Werte hinter einer Hardware-Grenze werden abgelehnt (FW-03).
- Trennung von „ausprobieren“ und „dauerhaft speichern“, Mitschrift jeder Änderung, Rückkehr zu den Startwerten.
- Die Service-Seite verlangt bei Schutzgrenzen eine Bestätigung.
- Die Temperaturstufen sind nach der Messung der Erwärmung zu bestätigen (Abstand der NTC zur wärmsten Stelle bis 24 K bei 50 A).
- Neu aus A3 in die Anforderungen aufzunehmen: Eingänge IO15 (Fehler PC-eFuse), IO47 (Not-Halt-Schleife), IO48 (Chopper bereit); Freigabe der Antriebe frühestens 0,5 s nach dem Start; Faktor des Motion-Stroms klären (10,465 oder 11,25 mV/A).

**Rückfallweg:** Die Firmware erhält einen Schalter „Schutzgrenzen nur bei gesperrten Antrieben ändern“, der nach dieser Entscheidung aus ist und ohne Programmänderung eingeschaltet werden kann.

## Nachtrag 2026-12-18: Grenzen der Einstellungen bestätigt

Der Projektinhaber bestätigt die festen Grenzen aller Einstellungen in `../../../../contracts/hardware/pmu-parameters.yaml` (zum Beispiel Überspannungsstopp höchstens 45,5 V, Akkustrom-Stopp höchstens 56 A, Ruhestrom höchstens 13 A, Temperatur „Herunterfahren“ höchstens 86 °C, Unterspannungsstufen mindestens 31,0 V, Lebenszeichen veraltet nach höchstens 1,0 s). Über die Service-Seite lassen sich Werte nur innerhalb dieser Grenzen ändern; eine Änderung der Grenzen selbst ist eine Änderung des Vertrags.

## Nachtrag 2026-12-19: Chopper-Bereitmeldung (FW-74) und Versorgung der Chopper-Steuerung

**Ausgangslage:** Die Chopper-Steuerung (U30, 10 V) wird aus dem Motion-Bus versorgt. Bei gesperrten Antrieben ist sie stromlos und meldet „nicht bereit“. Die Anforderung „Motion nur freigeben, wenn der Chopper bereit meldet“ war deshalb so nicht erfüllbar. In der Hardware gibt es keinen Kreis: Die Freigabe-Speicherstufe prüft nur `CHOP_FAULT_N`, und diese Leitung steht bei stromloser Steuerung auf „kein Fehler“ (Netzliste A3). Die Versorgung aus dem Motion-Bus hat den Vorteil, dass der Chopper auch bei geschlossenem Gate arbeitet, sobald Motoren als Generator Spannung auf den Bus bringen.

**Entscheidung des Projektinhabers:** Die Platine A3 bleibt unverändert. FW-74 gilt in der Fassung vom 2026-12-19: Die PMU meldet die Antriebe erst als freigegeben, wenn die Bereitmeldung innerhalb `chop_ready_wait_ms` nach dem Hochlaufen des Busses da ist; sonst schließt sie das Gate sofort, bevor sich etwas bewegt. Wegfall im Betrieb wie E13.

**Für Rev B vorgemerkt:** Die Chopper-Steuerung zusätzlich über eine Diode aus dem Systembus versorgen, damit sie vor dem Öffnen des Gates geprüft werden kann.

**Restrisiko:** Während eines geplanten Stopps nach Wegfall der Meldung (bis `arms_park_max_ms`) arbeitet kein Chopper; Schutz bleibt der sofortige Stopp über `ov_no_chopper_stop_mv` und der Überspannungsschutz des Hauptschalters.

## Nachtrag 2026-12-23: Arme vor dem Sperren ablegen (ergänzt E4a)

**Ausgangslage:** Bei Unterspannungsstufe 3, Temperaturstufe 3 (80 °C), ungültigen Platinenfühlern, ausgefallenen Messwerten und einem abgezogenen Ladestromsensor sperrte die Firmware die Antriebe sofort, und erhobene Arme fielen. Außerdem genügte ein altes „Arme abgelegt“ aus der Zeit vor der Bitte, um das Gate zu schließen.

**Entscheidung des Projektinhabers:** In diesen Fällen legt der Roboter zuerst die Arme ab, höchstens `arms_park_max_ms` (10 s) lang. Kurzschluss, Überstrom, Überspannung, Spannungseinbruch, Not-Halt, fehlendes Lebenszeichen und Schalterdefekte sperren weiter sofort, auch während des Ablegens.

**Dazu gehört:** Der geordnete Stopp endet erst, wenn Linux die Arme neu als abgelegt und alle Antriebe als stehend meldet. Solange der PMU-Dienst ohne Robotersoftware läuft, meldet er keines von beiden. Neu überwacht wird der Mittelwert des Akkustroms über 5 s (über 50 A geordneter Stopp), weil die Prüfung auf 2 s ohne Unterbrechung bei schwankendem Strom nie auslöst. Zu hohe Spannung am Ladestromsensor sperrt weiter sofort. Der Betrieb ohne diesen Sensor (Rückfallweg aus E10) ist jetzt einstellbar.

**Restrisiko:** Der Roboter arbeitet nach dem Erkennen bis zu 10 s weiter, bei ausgefallener Akkumessung ohne die Strom- und Spannungsgrenzen der Firmware; dahinter bleiben die Schutzschaltungen der Hardware. Ohne Programm, das die Arme ablegt, fallen sie nach 10 s doch. Bei leerem Akku gehört der folgende Nachtrag dazu.

**Rückfallweg:** In `../../../../contracts/hardware/pmu-events.yaml` das Feld `stopp` des Ereignisses auf `sofort` setzen, Firmware und Dienst neu bauen.

## Nachtrag 2026-12-23: Akkustufen angehoben und Einschaltsperre (ändert E11)

**Ausgangslage:** Die drei Stufen rechnen mit der Spannung ohne Lasteinbruch, der schnelle Einbruch-Stopp (31,0 V, 20 ms) mit der gemessenen. Mit Stufe 3 bei 31,5 V und 80 mΩ kam der Einbruch-Stopp schon ab rund 6 A Akkustrom zuerst: Die Antriebe sperrten sofort, und die Arme fielen, statt abgelegt zu werden. Beim Einschalten prüfte die Firmware die Spannung nicht; unter Stufe 3 trennte sie den Rechner nach 15 s mitten im Start.

**Entscheidung des Projektinhabers:**

| Stufe | bisher | neu |
|---|---|---|
| 1 Warnung | 33,5 V | 35,0 V (3,50 V je Zelle) |
| 2 Zur Ladestation | 33,0 V | 34,5 V (3,45 V je Zelle) |
| 3 Arme ablegen, herunterfahren | 31,5 V | 33,0 V (3,30 V je Zelle) |
| Einschalten gesperrt unter | – | 33,5 V (Stufe 3 plus 0,5 V) |

Verzögerungen, Einbruch-Stopp und die Rückfahrt unter 20 % Ladezustand bleiben. Die Reihenfolge stimmt jetzt bis rund 25 A Akkustrom.

**Einschaltsperre:** Nach dem Tastendruck misst die Firmware die Akkuspannung. Ist sie zu niedrig, löst sie die Selbsthaltung wieder und zeigt „Akku leer“; die Hardware trennt rund 5 s nach dem Tastendruck, bevor das Betriebssystem schreibt. Nach einem Neustart des ESP32 im Betrieb (Update, Absturz) gilt die Sperre nicht.

**Restrisiko:** Bei schnellem Arbeiten mit schweren Armen kann der Einbruch-Stopp weiter zuerst kommen; dort muss die Bewegungssteuerung die Leistung begrenzen (`../../../../contracts/ros/motion-control.md`). Der Roboter fährt früher zur Ladestation und nutzt den Akku nicht mehr bis 31,5 V; wie viel Laufzeit das kostet, zeigt erst die Messung am echten Akku. Ohne Bestückungsänderung bleibt: Unter 30,8 bis 33,6 V, je nach Exemplar, schließt der Hauptschalter gar nicht, und der Taster scheint tot.

**Rückfallweg:** Alle drei Stufen sind Parameter; die Einschaltsperre folgt Stufe 3.

## Nachtrag 2026-12-23: Grenzen der Einstellungen bleiben

**Ausgangslage:** Die am 2026-12-18 bestätigten Bereiche rechnen Messfehler nicht ein. Mit erlaubten Werten kann ein Schutz der Firmware zu spät oder gar nicht wirken, auch über den Abgleich: Mit einem falschen Nullpunkt des Motion-Stroms sprach die Ruhestromprüfung im Versuch erst bei 31 A statt bei 12 A an. Vorgeschlagen waren engere Bereiche, Mindestabstände zwischen den Stufen und eine Rückfrage vor dem Ändern von Abgleichwerten.

**Entscheidung des Projektinhabers:** Die Bereiche bleiben, wie sie sind.

**Restrisiko:** Eine ungünstige, aber erlaubte Eingabe schwächt den Schutz der Firmware, ohne dass sie warnt. Dahinter bleiben die festen Grenzen der Hardware. Mit den Startwerten besteht das Risiko nicht.

**Folgen:** Nach jedem Abgleich von Hand gegenprüfen (Prüfstand-Anleitung): Busspannungen gegen den Akku, Motion-Strom bei gesperrten Antrieben gleich null, Temperaturen gegen die Raumtemperatur.

**Rückfallweg:** `protection_change_motion_off` = 1 erlaubt Schutzgrenzen nur bei gesperrten Antrieben; engere Bereiche sind eine Änderung von `../../../../contracts/hardware/pmu-parameters.yaml`.

## Nachtrag 2026-12-23: Freigabe nach dem Stopp durch eine Person

**Ausgangslage:** Nach einem Not-Halt oder einem Stopp auf der Service-Seite darf die Robotersoftware die Antriebe selbst wieder freigeben (Beschluss vom 2026-12-19, `../../../../docs/decisions/2026-12-19-pmu-linux-integration.md`) und Fehler selbst quittieren. Vorgeschlagen war ein Halt, den nur eine Person löst, und ab dem zweiten gleichen Fehler in 10 Minuten eine Quittung nur durch eine Person.

**Entscheidung des Projektinhabers:** Die Software darf weiter freigeben und quittieren.

**Restrisiko:** Sobald der Not-Halt entriegelt ist, kann der Roboter nach wenigen Sekunden von selbst wieder freigegeben werden und anlaufen, auch wenn noch jemand im Arbeitsraum ist. Ein bleibender Leitungsfehler unter 50 A kann wiederholt für einige Sekunden Strom bekommen.

**Folgen:** Wer am Roboter arbeitet, lässt den Not-Halt gedrückt und verriegelt oder trennt den Akku; das gehört in Anleitung und Service-Seite. Die Bewegungssteuerung verwirft nach jedem Stopp ihren Auftrag und bewegt erst nach einer Freigabe, die sie selbst angefordert hat (`../../../../contracts/ros/motion-control.md`).

**Rückfallweg:** Der Halt lässt sich später in Firmware und Dienst ergänzen; Sperrbit 15 ist frei. Vor dem Einsatz beim Kunden neu bewerten.

## Nachtrag 2026-12-23: LED, Stillstand und Taster

**Entscheidung des Projektinhabers:**
- Vor jeder Freigabe blinkt der LED-Streifen 2 Sekunden; solange die Antriebe freigegeben sind, ist das am Streifen zu sehen.
- Bewegt sich 5 Minuten nichts, legt der Roboter die Arme ab und sperrt. Die Zeit ist einstellbar.
- Taster halten, im Wortlaut: „Wenn man den Taster 3 Sekunden lang gedrückt hält, sieht man eine Warnung am Streifen und nach 5 Sekunden trennt die Hardware alles und die Arme fahren geordnet nach unten.“

**Umsetzung:** Firmware FW-15 und FW-69. Ohne Strom können die Arme nicht geordnet fahren. Deshalb gehen sie ab dem ersten Moment des Drucks in die Ablage, und die Firmware schaltet ab 5 s aus, sobald sie liegen, ohne auf den Rechner zu warten.

**Bauteil C204 (entschieden 2026-12-24):** Der Taster-Baustein U16 trennt bei gehaltenem Taster unabhängig von der Firmware, mit 1 µF schon nach 4,0 bis 10,6 s. C204 wird 2,2 µF: Dann sind es 8,8 bis 23,3 s, und die Arme liegen vorher (Vorgabe an die Bewegungssteuerung: höchstens 8 s). **Restrisiko:** Reagiert die Firmware nicht mehr, dauert das harte Ausschalten bis zu 23 s; die Antriebe sperrt der Hardware-Watchdog nach höchstens 1,84 s. **Rückfallweg:** C204 mit 1 µF bestücken.

**Nicht gewählt:** Ein zweiter kurzer Druck, der die Arme in ihrer Stellung hält. **Restrisiko:** Nach dem Ausschalten bewegen sich die Arme bis zu 10 s, auch wenn jemand eingeklemmt ist. Sofort anhalten kann nur der Stopp-Taster an J22; er muss von allen Seiten erreichbar sein.

**Rückfallweg:** `motion_warn_ms` und `idle_lock_min` auf 0.

## Nachtrag 2026-12-23: Akku trennen, Sicherungen, Laden

**Akku trennen,** im Wortlaut des Projektinhabers: „Die Akkukabel sind schon verpolungssicher durch ihre Anschlussklemmen. Und im Akku ist ja selbst auch eine Schmelzsicherung, das reicht.“ Ein eigener Trennschalter und ein zusätzlicher Stecker entfallen.
- Die in `../../requirements.yaml` verlangte Trennung vor Versuchen mit Antrieben ist damit der Anschluss am Akku selbst. Er muss beim Versuch in Reichweite sein. Unter Last getrennt wird er nur im Notfall, dabei kann ein Lichtbogen entstehen.
- J1 und J2 sind gleiche Klemmen und nicht verpolungssicher. Sie werden einmal montiert, dabei wird die Polung gemessen; danach wird nur noch am Akku getrennt.
- Vor dem ersten Akkubetrieb ist die Sicherung im Akku abzulesen (Strom und Spannung). Verlangt sind 60 A und mindestens 58 V Gleichspannung (BAT-004).

**Restrisiko:** Der Not-Halt an J22 hat nur einen Weg. Versagt er durch einen einzelnen Defekt, bleiben der gehaltene Taster und das Trennen am Akku.

**Sicherungen und Laden,** im Wortlaut: „Der Schutz beim Akkuladen wird dann in der Akkuladestation eingebunden. Dazu wird es ein extra Auftrag und Projekt.“ Im Kabelbaum des Roboters kommen keine weiteren Sicherungen hinzu; TOP-005 und E3 bleiben.
- Bis zu diesem Projekt bekommt der Roboter keine Ladeleitung und keine Ladekontakte. Geladen wird am Akku selbst, bei ausgeschaltetem Roboter. Ladestromsensor und Kabel für J24 gehören zu dem Projekt; bis dahin steht `charge_sensor_present` auf 0.
- Vorgabe für das Projekt: Eine Sicherung in der Station schützt nicht vor einem Kurzschluss an der Leitung oder den Kontakten des Roboters, denn dort speist der Akku. Sperrdiode und Sicherung gehören deshalb an den Ladeanschluss des Akkus.

**Restrisiko:** Ein Fehlerstrom zwischen rund 13 und 50 A in einem Abgang zu Armen, Fahrantrieb oder Lift wird während einer Bewegung nicht abgeschaltet; das Kabel hält dann 5 bis 33 s. Vor jedem Betrieb ohne ständige Aufsicht neu bewerten.

**Rückfallweg:** Trennschalter, Stecker und Sicherungen lassen sich ohne Änderung der Platine im Kabelbaum nachrüsten.

## Nachtrag 2026-12-24: Zusatzschutz in den Kabeln

**Entscheidung des Projektinhabers:** Das Kabel des LED-Streifens und die Wandler für Rechner und Lift bekommen einen Zusatzschutz. An der Platine ändert sich nichts.

| Ort | Teil | Wirkung |
|---|---|---|
| LED-Kabel, direkt hinter `J18` | Strombegrenzer TPS2553DBVR-1 mit 20,0 kΩ | begrenzt auf 1,20 bis 1,38 A, schaltet nach 3 bis 11 ms ab und bleibt aus, bis der Roboter neu eingeschaltet wird; die Steuerung läuft weiter |
| Ausgang des PC-Wandlers | Schutzdiode 5KP13A | legiert der Wandler durch, bleiben am Rechner höchstens 16,5 V (für 0,5 ms bis 20 V), bis `U3` nach spätestens 0,24 s trennt |
| Ausgang des Lift-Wandlers | Schutzdiode 15KPA24A | begrenzt auf 28 bis 34 V, bis der Motion-Schalter trennt |

Rechnung: `../../rev-a4-layout-280x260/reports/2026-12-24-a4-wandlerfehler.json`. Die Kennwerte der Wandler sind darin angenommen, gemessen ist nichts.

**Folgen:** Der 5-V-Wandler bleibt für 5 A ausgelegt (LOGIC-001), der Streifen bekommt davon höchstens 1,2 A; das reicht für rund 60 LEDs bei 40 % Helligkeit, mehr dimmt die Firmware. Schmelzsicherungen kommen nicht hinzu, TOP-005 bleibt.

**Restrisiko:**
- Nach dem Auslösen ist der Streifen dunkel und warnt nicht mehr vor freigegebenen Antrieben. Die PMU merkt das nicht. Regel: dunkler Streifen bei laufendem Roboter heißt Stopp drücken und ausschalten.
- Am Lift wird die Diode in diesem Fehler wahrscheinlich zerstört, und weil der Motion-Schalter trennt, fallen die Arme. Ob die Liftmotoren es überstehen, ist offen (Handbuch: höchstens 24 V). Ganz vermeiden lässt sich das nur mit einem galvanisch getrennten Wandler, zum Beispiel Victron Orion-Tr 48/24-5A (Eingang 32 bis 70 V, aus bei 28 V).
- Für den Lift überholt durch den Nachtrag vom 2026-12-26 am Ende: getrennter Wandler statt Diode.

**Rückfallweg:** Die Teile sitzen in den Kabeln und lassen sich ohne Eingriff an der Platine entfernen.

## Nachtrag 2026-12-24: Nach einem Not-Halt

**Entscheidung des Projektinhabers** (getroffen in der Sitzung für die Fahr-Software, `../../../../docs/decisions/2026-12-24-after-an-emergency-stop.md`): Nach einem Not-Halt steht der Roboter, bis ein Mensch ihm einen neuen Auftrag gibt. Der Not-Halt beendet den laufenden Auftrag. Ein Auftrag, den sich die Software selbst gibt, zählt nicht.

Das ergänzt den Nachtrag vom 2026-12-23 zur Freigabe nach einem Stopp: Die Software darf die Antriebe weiter selbst freigeben, nach einem Not-Halt aber nur für einen solchen neuen Auftrag. An Platine und PMU-Firmware ändert sich nichts; die PMU meldet den Not-Halt als `/homemy/safety/estop`.

**Stand:** Für das Fahren seit dem 2026-12-24 gebaut, nur in der Simulation geprüft; für Arme und Lift offen. Bis zur Prüfung am Roboter gilt weiter: Auftrag abbrechen oder Steuerknüppel loslassen, erst dann den Not-Halt entriegeln.

## Nachtrag 2026-12-24: Vier Änderungen auf der Rechnerseite

**Entscheidung des Projektinhabers:** „Alle vier einbauen“.

1. **Arme zuerst ablegen, wenn die Robotersoftware schweigt.** Bisher sperrte die PMU dann sofort, und gehobene Arme fielen. Jetzt lässt der PMU-Dienst erst geordnet stoppen. Grenzen: höchstens 10 s (Grenze der PMU, der Dienst beendet es spätestens nach 12 s); fehlt auch `pmu_bridge`, höchstens 4 s, weil dann niemand die Arme ablegen kann. Kommt vom Rechner gar kein Lebenszeichen mehr, sperrt die PMU weiter nach 0,5 s. Restrisiko: Die Antriebe bleiben in diesen Fällen entsprechend länger an (`../../../../docs/decisions/2026-12-24-silent-robot-software.md`).
2. **Nummer des letzten Not-Halts** (`estop_seq` in `/pmu/status`), damit die Fahr-Software auch hinterher erkennt, dass einer dazwischenkam.
3. **Protokoll gegen Stromausfall beim Schreiben gesichert.** Nur dafür ändert sich die Firmware des ESP32.
4. **Uhr des Roboter-PCs springt nur vor dem Start der Robotersoftware** (Vorlage, nicht eingerichtet; `../../../../docs/decisions/2026-12-24-clock-only-jumps-at-start.md`).

An der Platine ändert sich nichts. Geprüft nur mit der nachgebildeten PMU, nicht auf echter Hardware.

**Rückfallweg:** Jede Änderung ist ein eigener Commit und lässt sich einzeln zurücknehmen.

## Nachtrag 2026-12-25: Der Arm fällt nicht mehr wegen Aussetzern (ergänzt E4a)

**Ausgangslage:** Neue Regel des Projektinhabers vom 2026-12-24 (getroffen in der Sitzung für den Roboterarm): Der Arm fällt nicht wegen Aussetzern von Rechner, Programm oder Leitung. Er hält seine Stellung oder senkt sich langsam ab; fallen darf er nur, wenn der Strom weg ist. Die PMU trennte aber auch in Fällen sofort, die Zeit lassen, und gab den Armen nur 10 s.

**Entscheidung des Projektinhabers** (Antwort „ja“ auf den Vorschlag in zwei Schritten):

1. **Sofort, nur in der Software:** Die Arme bekommen 20 s. Zu hoher Akkustrom, zu hoher Strom im Stillstand, ein zu warmer Hauptschalter und fremde Spannung am Ladestromsensor stoppen geordnet. Zwei Grenzen bleiben sofort: Der Akkustrom liegt trotz stehender Räder noch 1 s über 50 A, oder die dünnste Leitung hielte den Strom nicht bis zum Ende aus (über 24,5 A). Die Frist für das Herunterfahren steigt auf 100 s, und das Blitzen beim gehaltenen Taster endet nach 5 s als Zeichen zum Loslassen.
2. **Erst nach zwei Versuchen am Prüfstand:** Bei einem Rechnerausfall bleibt der Strom an, und die PMU senkt die Arme selbst langsam ab. Vorher muss gezeigt sein, dass ein echter Armmotor ohne Rechner hält und dass Räder und Lift von selbst stehen bleiben.

**Warum nicht gleich alles:** Nach unseren Unterlagen behalten die Radmotoren ihre letzte Drehzahl, bis sie einen Stopp bekommen. Heute hält sie bei einem Rechnerausfall nur das Trennen des Stroms an.

**Restrisiko:** Bis Schritt 2 fallen erhobene Arme bei einem Rechnerausfall weiterhin, danach noch bei Not-Halt, Kurzschluss, gefährlicher Spannung, Schalterdefekt und Ausfall der PMU. Während des geordneten Stopps bleiben die Antriebe bis zu 20 s versorgt; Räder und Lift muss die Robotersoftware selbst anhalten. Für das Fahren tut sie das seit dem 2026-12-25 in unter 0,5 s; vorher fuhr der Roboter bis zum Trennen weiter (gemessen mit der nachgebildeten PMU). Für den Lift gibt es noch kein Programm.

**Hinweis des Projektinhabers vom 2026-12-25:** Trägt der Roboter etwas, sind die Arme auch während der Fahrt oben. Muss die PMU den Strom trennen, weil sich ein Rad nicht anhalten lässt oder das Fahrprogramm abgestürzt ist, fallen dann Arm und Gegenstand. Das Trennen darf deshalb nur das letzte Mittel sein; vorher muss ein anderer Weg die Räder anhalten. Offen.

**Folgen:** Keine Änderung an der Platine. Einzelheiten und Voraussetzungen: `../../../../docs/decisions/2026-12-25-arms-go-down-first.md`. Geprüft nur mit der nachgebildeten PMU.

**Rückfallweg:** `stopp: sofort` je Ereignis in `../../../../contracts/hardware/pmu-events.yaml`, `arms_park_max_ms` auf 10 s.

## Nachtrag 2026-12-26: Lift-Wandler wird getauscht

**Entscheidung des Projektinhabers:** Der Lift bekommt einen galvanisch getrennten Wandler, Victron Orion-Tr 48/24-5A. An der Platine ändert sich nichts.

**Anlass:** Der Projektinhaber hat den vorhandenen Wandler gemessen, er ist nicht getrennt. Legiert darin der Schalter durch, liegen bis 42 V an den Liftmotoren, die laut Handbuch höchstens 24 V vertragen.

**Warum dieser** (Angaben aus dem Datenblatt des Herstellers): Eingang 32 bis 70 V, aus bei 28 V; die PMU fährt den Roboter schon bei 33 V herunter. 5 A Dauerstrom, bei 40 °C 100 W, also rund 4,2 A; beide Liftmotoren brauchen zusammen höchstens 4 A. Trennung 200 V zwischen Eingang, Ausgang und Gehäuse.

**Folgen:**
- Die Schutzdiode 15KPA24A entfällt. Die Akkuspannung erreicht die Liftmotoren auch bei einem Defekt des Wandlers nicht mehr.
- Bei Überlast zieht er höchstens rund 6 A. Das Restrisiko aus dem Nachtrag zu E3 vom 2026-12-16 (19 A aus `J8`) entfällt; ohne Sicherung bleibt nur ein Kurzschluss in der Zuleitung.
- Vor dem Anschluss auf 23,5 V stellen, ab Werk sind es 24,2 V (Schritt 6.12).

**Restrisiko:** Schließt der Wandler innen kurz, trennt der Motion-Schalter, und erhobene Arme fallen wie bei jedem Kurzschluss; das 48-V-Modell hat laut Datenblatt keine Eingangssicherung. Im Kurzschluss liefert er am Ausgang laut Datenblatt bis 25 A. Die Leitung zum Lift ist deshalb 2,5 mm² stark; das dünne letzte Stück zum Motorstecker hält das nicht dauerhaft aus. Empfohlen war eine Flachsicherung mit 7,5 A direkt am Ausgang des Wandlers. **Der Projektinhaber verzichtet darauf** (2026-12-26) und trägt das Restrisiko; sie lässt sich jederzeit im Kabel nachrüsten. Energie, die ein Motor beim Bremsen zurückgibt, kann nicht mehr zum Bremschopper; die 24 V werden beim Absenken und Bremsen gemessen (`REV_B_VALIDATION.md`, B04).

**Rückfallweg:** Der alte Wandler mit Schutzdiode 15KPA24A, wie im Nachtrag vom 2026-12-24.

## Nachtrag 2026-12-27: Eigener Schalter für Räder und Lift, Platine A5

**Entscheidung des Projektinhabers:** Räder und Lift bekommen einen eigenen Schalter hinter dem Motion-Schalter („Schalter ausarbeiten“, danach „Platine A5 zeichnen“). Damit ersetzt A5 die A4 als Arbeitsstand. A4 bleibt unverändert als Vergleichsstand liegen.

**Warum:** Fällt der Rechner aus, drehen die Radmotoren weiter, bis ihnen der Strom fehlt (gemessen am 2026-12-26). Mit A4 nahm die PMU deshalb allen Antrieben den Strom, und erhobene Arme fielen. Mit A5 gehen nur Räder und Lift aus, und die Arme behalten ihren Strom, auch in der Fahrt.

**Was gilt:**
- Ohne Rechner verlieren Räder und Lift nach 0,5 s immer den Strom.
- Die Arme behalten ihren nur, wenn sie zuletzt gemeldet haben, dass sie frei stehen. Ein Arm, der gerade greift oder absetzt, wird stromlos wie bisher.
- Das Halten ist im Auslieferungszustand **ausgeschaltet** (`arms_hold_max_min` = 0), bis die Armmotoren den Haltetest ohne Rechner bestanden haben.
- Die Sperre der Räder im Stand, die am selben Tag für A4 gebaut worden war, entfällt.

**Folgen:** 58 neue Teile, drei neue Zeilen in der Stückliste, rund 20 bis 25 Dollar je Platine. Räder und Lift sind jetzt ab rund 15 A elektronisch geschützt, das Restrisiko aus E3 gilt nur noch für die Leitungen der Arme.

**Restrisiko:** Bei Not-Halt, einem Fehler an den Armen und dem Ausfall der PMU fallen erhobene Arme weiterhin. Ein Kurzschluss an Rädern oder Lift näher als etwa 0,5 m am Stecker kann weiter alles ausschalten. Schließt einer der neuen Keramikkondensatoren `C601` bis `C604` kurz, ebenso. Alles ist gerechnet und mit der nachgebildeten PMU geprüft, nichts gemessen.

**Einzelheiten:** `../2026-12-27-eigener-schalter-raeder-lift/README.md`, `../../rev-a5-layout-280x260/A5_ARBEITSPROTOKOLL.md`, `../../../../contracts/hardware/pmu-arms-hold.md`.

**Rückfallweg:** A4 mit Firmware, Dienst und Anleitungen aus Commit `80bd2f6`.

## Nachtrag 2026-12-31: Beide Wandler gekauft, der L2 kommt an die 12 V

**Mitteilung des Projektinhabers:** Für 12 V und für 24 V ist je ein getrennter Victron Orion gekauft („Orion Isolated DC-DC“). An den 12-V-Wandler kommt zum Rechner der L2 hinzu. An der Platine ändert sich nichts.

**Was sich ändert:**
- Das 12-V-Modul ohne Typenschild entfällt. Damit liegt auch am Rechner bei einem durchlegierten Schalter keine Akkuspannung mehr am Ausgang. Die Schutzdiode 5KP13A bleibt für einen Fehler der Regelung.
- Der eigene Wandler für den L2 (Entscheidung vom 2026-12-22, `../../../l2-mount/ANSCHLUSS.md`) entfällt. Sein Grund war das ungeprüfte, bis 36 V verstellbare Modul.
- Einstellen auf 12,0 V; der Orion lässt sich bis 15 V verstellen, und wie viel der L2 verträgt, nennt sein Handbuch nicht.

**Rechnung** (Wirkungsgrad 87 % laut Datenblatt; Rechner ohne Prozessor rund 17 W, aus den gemessenen 25 W am Akku geschätzt): `U3` trennt ab 3,1 A, bei 28 V Eingang sind das rund 75 W am Ausgang. Prozessor mit 65 W, Rechner und L2 (13 W beim Aufheizen) wären 95 W, bei 33 V also 3,3 A: Der Rechner könnte bei fast leerem Akku ausgehen. Mit 45 W sind es 2,6 A. Deshalb gilt bis zur Messung (Schritt 6.9) 45 W für beide Leistungsgrenzen des Prozessors. Das Budget von 65 W am Akku (PC-002) bleibt als Dauerwert stehen und ist zu messen.

**Offen:**
- **Typenschilder ablesen.** Beide müssen mit „48/“ beginnen. Die 24-V-Ausführungen vertragen am Eingang höchstens 35 V, der volle Akku hat 42 V.
- **Sicherung im Kabel zum L2.** Im Kurzschluss liefert der Wandler 27 A (Größe 9 A) bis 60 A (Größe 30 A). Für das dünne Kabel ist das zu viel, und `U3` bemerkt es am Kabelende nicht sicher. Empfohlen: 3 A direkt am Wandler. TOP-005 sieht keine weiteren Schmelzsicherungen vor, deshalb entscheidet der Projektinhaber.

**Rückfallweg:** eigener Wandler für den L2 wie in `ANSCHLUSS.md` beschrieben.

## Nachtrag 2026-12-31 (2): 130 W für Rechner und L2, keine Schmelzsicherung

**Entscheidungen des Projektinhabers:**
1. Keine Schmelzsicherung im Kabel zum L2 und auch sonst nicht. Zentrales Konzept: Kunden sollen keine Sicherungen tauschen müssen. Die Empfehlung aus dem vorigen Nachtrag ist damit erledigt.
2. Der 12-V-Zweig muss mindestens 120 bis 130 W liefern. 75 W sind zu wenig, weil Rechner und L2 zusammen mehr brauchen können.
3. Das Kabel zum L2 bekommt das selbstrückstellende RUEF250 direkt am 12-V-Wandler („RUEF250 eintragen“).

**Woher die 75 W kamen:** aus der alten Vorgabe von 65 W am Akku (PC-002), als nur der Rechner daran hing. Die Platine hätte mehr gekonnt; der Wert steckte in `R40`, der die elektronische Sicherung `U3` einstellt.

**Umgesetzt auf A5 (Kennung A5-07):** `R40` 3,09 kΩ statt 5,36 kΩ, 16 statt 6 Bohrungen unter `U3`. `U3` trennt jetzt bei 5,4 bis 6,2 A; am 12-V-Wandler kommen gerechnet bei jedem Akkustand mindestens 130 W an. Der Schutz bleibt derselbe, nur seine Schwelle liegt höher. Rechnung und Prüfungen: `../../rev-a5-layout-280x260/A5_ARBEITSPROTOKOLL.md`, Schritt 6.

**Folgen:**
- **Der vorhandene Wandler bleibt vorerst** (Projektinhaber, 2026-12-31): Orion-Tr 48/12 mit 110 W laut Typenschild, also Größe 9 A, bei 40 °C laut Datenblatt 85 W. Das genügt zunächst. Die Platine muss die höhere Leistung trotzdem von Anfang an können, weil sie sich später nicht mehr umbauen lässt.
- Solange er eingebaut ist, steht die Prozessorgrenze auf 45 W: Rechner und L2 brauchen dann gerechnet rund 75 W.
- Mehr Leistung später: 48/12-20 statt des vorhandenen, oder ein zweiter 48/12-9 parallel (vom Hersteller erlaubt). Beide hängen an `J9`; dauernd nachgerechnet sind an diesem Abgang 130 W, auch wenn der Wandler mehr könnte. Kapazität am Eingang vorher neu messen (6.4).
- Kabel an `J9`: 1,5 mm² statt 0,75 bis 1,0 mm².
- Mit einem größeren oder zweiten Wandler kann die Prozessorgrenze auf 65 W steigen; mit Rechner und L2 sind das rund 95 W an 12 V.
- Volle Last leert den Akku schneller, und an der Ladestation zieht der Roboter mehr als die bisher genannten 65 W. Die Abschaltschwelle der Station deshalb auch unter voller Rechenlast messen.

**Zum Schutz der Kabel am 12-V-Wandler:**
- Kabel zum L2. Im Kurzschluss liefert der vorhandene Wandler 27 A, ein größerer 50 bis 60 A, und `U3` bemerkt es nicht, weil am Eingang nur rund 2 bis 3 A fließen. **Berichtigt am selben Tag nach einem Hinweis der L2-Sitzung:** Dickes Kabel bis kurz vor den L2 schützt nicht, bei 50 bis 60 A würden 2 × 2,5 mm² rechnerisch 150 bis 200 °C heiß, und schon bei 27 A verschmort ein dünnes Endstück. Gewählt: ein selbstrückstellendes Element (PPTC) in der Plusleitung, direkt an der Ausgangsklemme des Wandlers, Littelfuse RUEF250. Herstellerkatalog Radial-Leaded vom Juni 2016: hält 2,5 A bei 20 °C, 2,08 A bei 40 °C, 1,70 A bei 60 °C; löst bei 5,0 A aus, 30 V, höchstens 100 A, 0,02 bis 0,07 Ω. Aus der Kurve R17 abgelesen: rund 0,9 s bei 27 A, rund 0,2 s bei 50 A; ein Kabel mit 0,75 mm² wird dabei gerechnet nur rund 6 K wärmer. Vorgezogen gegenüber RGEF250, weil 30 V statt 16 V auch beim Ansprechen der Schutzdiode genügen. Einbau: Beinchen nur 0,205 mm², deshalb zugentlasten; nicht vergießen und mit Abstand zu Kunststoff, weil es beim Sperren heiß wird. Der L2 zieht höchstens 1,1 A. Getauscht wird es nie. Der L2 kommt erst nach dem Prüfschritt 6.13 an den Wandler. Grenze: Bis das Element sperrt, bricht die 12-V-Spannung ein, der Rechner kann dabei ausgehen.
- Das Kabel zum Rechner hat dieselbe Lage und führt im Betrieb bis 11 A. Dort steht jetzt 2 × 4 mm² Silikonleitung statt 2,5 mm²: im Kurzschluss rechnerisch 100 bis 130 °C, erlaubt sind 180 °C.

**Rückfallweg:** `R40` wieder 5,36 kΩ, oder Commit `88e0525`.

## Nachtrag 2026-12-31 (3): Haltetest der Armmotoren bestanden, das Halten bleibt noch aus

**Ergebnis** (Versuch 17.1, vom Projektinhaber durchgeführt): Ein RS00 und ein RS02, einzeln am Tisch und ohne Last, hielten ihre Stellung 60 s bei schweigendem Programm, 10 min ohne USB-Kabel und bei je zehn Aussetzern, höchstens 0,13° daneben. Bericht: `../../../../docs/archive/2026-12-31-haltetest-rs00-rs02.txt`.

**Was daraus folgt:** Die Motoren können, was das Halten ohne Rechner braucht. `arms_hold_max_min` bleibt trotzdem auf 0. Der Nachtrag vom 2026-12-27 nannte nur den Haltetest als Bedingung; der Vertrag `../../../../contracts/hardware/pmu-arms-hold.md` nennt sechs, und offen sind noch:
- ein Gelenk, das mitten in der Bewegung kein Signal mehr bekommt,
- das Ablegen der Arme nach einem Neustart des Rechners (das Programm dafür fehlt),
- die Freimeldung des zweiten Arms,
- Räder und Lift verlieren ihre Spannung so schnell wie gerechnet,
- der beaufsichtigte Versuch am ganzen Roboter mit Last und warmen Motoren (17.3).

**Nebenbefund:** Ohne Strom bremst der RS02 (J1 bis J4) von Hand nicht spürbar. Bei Not-Halt oder Ausfall der PMU fallen gehobene Arme also ungebremst, wie bisher angenommen.

**Folgen für Platine und Firmware:** keine.

## Nachtrag 2027-01-01: Verdrahtung für die Testzeit ohne PMU

**Auftrag des Projektinhabers:** Die Verdrahtung planen, mit der HomeMY getestet wird, bevor die PMU bestellt ist. Zwei Schalter: einer nur für Räder und Lift, der Not-Halt für alles.

**Plan:** `../../testzeit-ohne-pmu/README.md`. Zwei Schütze hintereinander (erst alle Motoren, dahinter Räder und Lift), je mit Vorladung und Hilfsrelais. Not-Halt am Kasten und in der Hand, „Räder aus“ in der Hand. Automaten statt Schmelzsicherungen. Gerechnet, nicht gebaut.

**Was in dieser Zeit anders ist als mit der PMU:**
- Stürzt der Rechner ab, hält niemand die Räder an. Eine Person drückt „Räder aus“. **Der Projektinhaber entscheidet am selben Tag: ohne Relais bauen,** das die Räder dann selbst anhielte. Die PMU- und die Fahr-Sitzung hatten es empfohlen. Der Platz dafür bleibt (Klemmen 15 und 16).
- Der Bremswiderstand fehlt. Erlaubt bleiben höchstens 3 As Rückladung je Bremsvorgang (BAT-003); mit ganz vollem Akku deshalb keine schweren Lasten schnell absenken.
- Die Arme hängen für den Not-Halt an einem einzigen Schütz. Verschweißt es, hilft nur der Hauptschalter. Die tägliche Probe findet das.

**Folgen für Platine und Firmware:** keine.

## Nachtrag 2027-01-01 (2): Bei fast leerem Akku fährt HomeMY zur Ladestation

**Entscheidung des Projektinhabers:** Bei fast leerem Akku soll HomeMY selbstständig zur Ladestation fahren, statt mit den Rädern anzuhalten. Die Ladestation entwickelt eine eigene Sitzung (Zweig `claude/ladestation`).

**Einordnung:** Das ist Stufe 2 aus E11 (34,5 V oder unter 20 % Ladung). Die PMU und der PMU-Dummy senden die Bitte schon; was fehlt, sind die Station und eine Auftragsverwaltung, die hinfährt. Stufe 3 (33,0 V: Arme ablegen, herunterfahren) bleibt als Notbremse, falls er die Station nicht erreicht. Sonst ginge bei rund 28 V der Rechner aus, und bei 27,5 V trennte der Akku alles.

**Nicht gebaut:** der Vorschlag, den PMU-Dummy in der Testzeit mit der echten Spannung der Arme zu versorgen, nur damit HomeMY bei 33 V anhält. Sobald es eine Station gibt, braucht der Dummy diese Spannung für die Fahrt dorthin. Bis dahin hält in der Testzeit eine Person die Anzeige im Blick und hört bei 35 V auf.

**Folgen für Platine und Firmware:** keine. Wünsche der Ladestation an die Platine sind vor der Bestellung zu klären.

## Nachtrag 2027-01-01 (3): Ladestation mit eigenem Netzteil für den Rechner

**Entscheidung des Projektinhabers:** Das Konzept der Ladestation ist angenommen ([Entscheidung](../../../../docs/decisions/2027-01-01-charging-station-with-a-supply-of-its-own.md)). HomeMY bleibt beim Laden eingeschaltet. Ein eigenes Netzteil versorgt den Rechner über Dioden vor den Wandlern an `J9` und `J10`, das mitgelieferte Ladegerät lädt nur den Akku.

**Folgen für die Platine:** keine. Gerechnet und an Schaltplan und Datenblättern geprüft, nicht gemessen.

**Folgen für die Firmware** (gebaut am selben Tag, geprüft mit nachgebildeter Platine):
- Grenzen für den Stromsensor TMCS1108A2U an `J24`,
- Sperre der Antriebe, solange die Station den Rechner versorgt, auch ohne Ladestrom (FW-95),
- Abgleich des Ladezustands nach dem Einschalten, weil im ausgeschalteten Zustand nichts gezählt wird (FW-96),
- eigene Meldung für eine defekte Diode, damit Ausschalten in der Station nicht als defekter Hauptschalter gespeichert wird (FW-97).

**Restrisiken:**
- Legiert eine Diode durch, hält nur noch der Hauptschalter der PMU die 43 V vom Akku fern. Die Meldung kommt beim nächsten Laden; erst ein zweiter Fehler am Hauptschalter würde den Akku ungeregelt laden.
- Die neue Sperre wirkt erst, wenn die Antriebe einmal gesperrt sind. Zwischen Andocken und dieser Sperre schützt nur die Robotersoftware.

**Offen beim Projektinhaber** (die Ladestation legt es vor): Soll HomeMY unter 33,0 V eingeschaltet bleiben, solange ihn die Station versorgt? Bis dahin fährt er auch dort herunter.

## Nachtrag 2027-01-02: Akkumesser der Testzeit vorerst nicht am PMU-Dummy

**Vorschlag:** den SmartShunt aus der Verdrahtung der Testzeit mit dem USB-Kabel von Victron (VE.Direct, 27 bis 36 €) auslesen und dem PMU-Dummy die echte Akkuspannung geben. Die drei Stufen (35,0 / 34,5 / 33,0 V) gälten dann auch ohne PMU.

**Entscheidung des Projektinhabers:** erst mal nicht.

**Was deshalb in der Testzeit bleibt:**
- HomeMY kennt seinen Akkustand nicht. Er fährt bei fast leerem Akku nicht selbst zur Station, und niemand schaltet den Rechner bei 33 V geordnet aus. Eine Person behält die Anzeige im Blick und hört bei 35 V auf.
- Mit dem Dummy meldet das Andockprogramm in der Station fälschlich, es fließe kein Strom in den Akku, und setzt alle 5 min neu an (ausprobiert mit den festen Werten des Dummys). Das ist zu lösen, bevor die Station ohne PMU benutzt wird. Der SmartShunt allein genügt dafür nicht: Der Ladestrom fließt am eigenen Ladeanschluss an ihm vorbei.

**Folgen für Platine und Firmware:** keine.
