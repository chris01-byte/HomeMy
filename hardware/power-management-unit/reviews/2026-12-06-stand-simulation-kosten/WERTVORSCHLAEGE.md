# Wertvorschläge zu den Befunden GP-04, GP-05, GP-14 bis GP-17

Stand 2026-12-06. **Vorschläge, nicht im KiCad-Projekt umgesetzt.** Vom Projektinhaber angenommen sind bisher GP-04, GP-05, GP-14 (R259) und GP-16 (80 A). Zu GP-15 wurde abweichend vom Vorschlag C6 = 47 µF (0,5 s) festgelegt. GP-17 wird nicht übernommen, die Chopper-Schwellen bleiben (Ladeerkennung statt höherer Schwellen); siehe [ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md). Formeln und Toleranzansätze wie in `../2026-11-16-rev-a2-gegenpruefung/BERECHNUNGEN.md`. Alle Bauteile behalten ihren Footprint, außer dem neuen Gate-Kondensator zu GP-04.

| Befund | Bauteil | heute | Vorschlag | Wirkung | Voraussetzung |
|---|---|---|---|---|---|
| GP-04 | Q7–Q10 | PSMN1R0-100ASFJ | PSMN1R0-100ASEJ | etwa vierfache Belastbarkeit im Linearbetrieb, 1,04 statt 0,99 mΩ | Lieferbarkeit vor der Bestellung prüfen (Suchergebnis vom 2026-12-06: bei Farnell DE und DigiKey gelistet). 2026-12-07 (E13, F10): wegen 26 Wochen Lieferzeit PSMN1R4-100ASEJ, siehe [AENDERUNGSLISTE_A3.md](AENDERUNGSLISTE_A3.md), Abschnitt 6 |
| GP-04 | neu: C1 + R2 von `MOTION_GATE_DRIVE` nach `BATT_N` | nicht vorhanden | 47 nF / 100 V + 10 Ω | Rampe 47 ms, Einschaltstrom 3,9 A statt 60 A | Layoutänderung (neuer Bestückplatz) |
| GP-05 | R43, R53 | 374 kΩ | 402 kΩ (0,1 %) | eFuse-Abschaltung 49,44 V (48,3–50,6 V) statt 46,08 V; Wiedereinschalten 46,23 V (45,0–47,4 V) | PC- und 5-V-Wandler vertragen mindestens 51 V am Eingang |
| GP-14 | R259 | 100 kΩ | 330 kΩ | High-Pegel `MAIN_FAULT_GPIO_N` 2,93 V statt 2,27 V (Schwelle ESP32 2,475 V) | keine |
| GP-15 | C6 | 1 nF | 10 µF (wie C237, GRM21BR61A106KE19L) | Filter am UVLO-Pin 99 ms statt 9,9 µs; Schwelle bleibt 29,03 V | 0,1 s statt der geforderten 0,5 s wird akzeptiert (MAIN-003) |
| GP-16 | R22 + R64 | 18,2 kΩ + 200 Ω | 14,7 kΩ + 301 Ω = 15,0 kΩ | Haupt-Überstrom 79,8 A statt 65,1 A | MAIN-003 (`overcurrent_trip_a`) wird angepasst |
| GP-17 | R304 | 10,0 kΩ | 9,76 kΩ (0,1 %) | Chopper ein 43,99 V (43,66–44,32 V), aus 43,39 V (43,05–43,73 V) | Ladegerät hält höchstens 42,7 V; CHOP-004 wird angepasst |

## Rechenwege

- **GP-05:** Schwelle = 1,2 V × (R43 + 10 kΩ) / 10 kΩ = 1,2 V × 41,2 = 49,44 V; fallend 1,122 V × 41,2 = 46,23 V. Toleranzband wie beim heutigen Wert (−2,3 % / +2,4 %). Abstand zur Motion-Abschaltung (bis 46,34 V): mindestens 1,9 V. Der Software-Stopp bei 45,0 V und die Motion-Latch greifen damit immer vor den eFuses.
- **GP-14:** U = 3,343 V × R259 / (R259 + 47 kΩ) = 3,343 V × 330 / 377 = 2,93 V.
- **GP-15:** τ = (523 kΩ ‖ 10,1 kΩ) × C6 = 9,909 kΩ × 10 µF = 99 ms. Verzögerung beim Anstecken des Akkus bis zur Freigabe: −τ × ln(1 − 0,60 V / 0,796 V) = 0,14 s. Spannung am Kondensator unter 0,8 V, also kein Kapazitätsverlust durch Gleichspannung. Isolationswiderstand des Kondensators (mindestens 5 MΩ) verschiebt die Schwelle um höchstens 0,2 %.
- **GP-16:** I = 12 × R21 / ((R22 + R64) × R_Shunt) = 12 × 49,9 Ω / (15 001 Ω × 0,5 mΩ) = 79,8 A. Toleranz linear addiert 58–97 A, quadratisch 66–93 A. Motion-Überstrom zum Vergleich 57,1–64,4 A. Obergrenze 97 A liegt unter der Haupt-Kurzschlussschwelle (102–134 A).
- **GP-17:** Knotengleichung am Komparator mit U_ref = 2,5 V, R302 + R303 = 161,4 kΩ, Rückkopplung 2,69 MΩ vom Gate (0 V bzw. 10 V):
  - ein: 2,5 V + 161,4 kΩ × (2,5 V / 9,76 kΩ + 2,5 V / 2,69 MΩ) = 43,99 V
  - aus: 2,5 V + 161,4 kΩ × (2,5 V / 9,76 kΩ − 7,5 V / 2,69 MΩ) = 43,39 V
  - Toleranzband wie heute (±0,75 %).

## Folgen für andere Unterlagen

- `requirements.yaml`: MAIN-003 (`overcurrent_trip_a` 65 → 80, `hardware_uv_delay_s` 0,5 → 0,1), CHOP-004 (`on_at_v` 43,0 → 44,0, `off_below_v` 42,4 → 43,4, `warning_at_v` 43,5 → 44,5). Beide Einträge sind PROVISIONAL. *Stand nach den Entscheidungen: nur `overcurrent_trip_a` 80 wurde übernommen; `hardware_uv_delay_s` bleibt 0,5 (C6 = 47 µF), CHOP-004 bleibt unverändert.*
- Software-Unterspannung (SW-002) um 1 V anheben (Abschaltung 31,5 V), damit sie sicher über der Hardware-Grenze von 30,4 V liegt.
- Stückliste `REV_A_BOM.csv` und Schaltplanwerte.

## Was die Wertänderungen nicht lösen

- GP-15: Die Unterspannungs-Latch des Motion-Gates (U5, R62/R63) bleibt ungefiltert. Dort fehlt ein Bestückplatz für einen Kondensator; das ist eine Layoutänderung.
- GP-16: Das kürzere Motion-Zeitglied (C10) ist nicht enthalten. Zu klären ist, ob ein kleinerer Folienkondensator auf den Bauplatz passt.
- GP-04: Ohne den neuen Gate-Kondensator hält die ASE-Variante allein zwar die SOA ein (0,79 ohne Lift-Wandler), der Einbruch der Akkuspannung von 3,6–6 V beim Einschalten bleibt aber.

## Offene Angaben dafür

| Angabe | wofür | wer |
|---|---|---|
| Maximale Eingangsspannung des PC-Wandlers und des 5-V-Wandlers (Datenblatt) | GP-05 | Projektinhaber |
| Ladeschlussspannung des Ladegeräts (Typenschild oder Messung) | GP-17 | Projektinhaber |
| Zustimmung zu 0,1 s Unterspannungsverzögerung und 80 A Haupt-Überstrom | GP-15, GP-16 | Projektinhaber |
