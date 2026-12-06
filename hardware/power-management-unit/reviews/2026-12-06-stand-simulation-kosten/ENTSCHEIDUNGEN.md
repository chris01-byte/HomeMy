# Entscheidungen des Projektinhabers zu den Befunden (ab 2026-12-06)

Fortlaufendes Protokoll. Jede Entscheidung legt fest, was in Revision A3 umgesetzt wird. **Umgesetzt ist davon noch nichts**; das KiCad-Projekt ist unverändert, alle Freigaben bleiben `false`. Die Befunde bleiben in `../2026-11-16-rev-a2-gegenpruefung/findings.json` offen, bis die Änderung in A3 nachgewiesen ist.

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

## E2 Bauteilwerte — in Arbeit

Rechenwege und Toleranzen: [WERTVORSCHLAEGE.md](WERTVORSCHLAEGE.md).

### E2a Motion-Gate ohne Einschaltstromstoß (GP-04) — entschieden 2026-12-06

**Entscheidung:** Q7–Q10 werden PSMN1R0-100ASEJ (gleicher Footprint). Neu kommen ein Kondensator 47 nF / 100 V und ein Widerstand 10 Ω in Reihe von `MOTION_GATE_DRIVE` nach `BATT_N`.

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
