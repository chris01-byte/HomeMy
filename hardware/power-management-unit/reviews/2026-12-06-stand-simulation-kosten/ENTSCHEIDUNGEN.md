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
