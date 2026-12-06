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
