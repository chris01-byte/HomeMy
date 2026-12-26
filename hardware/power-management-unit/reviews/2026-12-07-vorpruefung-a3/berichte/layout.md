# Vorprüfung A3 – Layout, Geometrie, Fertigung (Zwischenstand)

Stand 2026-12-07. Geprüft auf einer Kopie von `rev-a2-layout-280x260/kicad` (KiCad 10.0.8, pcbnew). Im Repository wurde nichts geändert.
Koordinaten in mm, KiCad-Platinenkoordinaten (Ursprung links oben, y nach unten). Skripte unter `scripts/`, Ergebnisse unter `out/`.

**Dieser Bericht ist ein Zwischenstand und wird ergänzt.** Abschnitte mit „(folgt)“ sind noch nicht fertig.

## Befunde

| Nr. | Schwere | Bauteil/Netz | Was ist falsch | Beleg | Vorschlag | Sicherheit |
|---|---|---|---|---|---|---|
| L-01 | mittel | ganze Platine | Keine Passermarken. 327 SMD-Bauteile, darunter QFN-24 und VSSOP-19 mit 0,5 mm Raster, auf 280 × 260 mm. Außer vier Kanten und einem Text gibt es keine Platinengrafik. | `out/geom_checks.json` → `fiducials: []`, `board_graphics` | Drei globale Marken (Kupfer Ø 1 mm, Maske Ø 2 mm, 3 mm frei) unsymmetrisch in drei Ecken; lokale Marken an U1, U2, U3, U4. | hoch |
| L-02 | mittel | alle bedrahteten Lötstellen | Alle 77 Flächen sind massiv angebunden, kein Pad hat eine eigene Einstellung. Bedrahtete Lötpins sitzen deshalb ohne Wärmefalle in 70-µm-Flächen, teils auf drei Lagen: J7.1 und J12.1 (F, In2, B), J8.1 (F, B), C3.2 (F, B), D63.1 (F, In2), J20.2/J21.1/J22.3/J23.3 `LOGIC_GND` (In1, B). | `out/zone_pads.json` | Für Signal- und Massepins Wärmefallen (Zoneneinstellung „nur THT“, Stege 0,5 mm). Für Leistungspins J7/J8/J12, C312/C313, D63 vier Stege 1,0 mm je Lage oder Vorwärmen in der Lötvorschrift festlegen. | hoch (Geometrie), mittel (Lötfolge) |
| L-03 | mittel | `BATT_N` F.Cu | `BATT_N` ist auf F.Cu auch bei x 112,3–117,6 unterbrochen: Die Zuleitung `SYS_BUS_P` (`A2/SYS_EFUSE_FEED_0`, F.Cu, x 112,8–117,2, y 87–152) kreuzt den ganzen Rückleiterstreifen. A3-31 nennt nur x 206–220. | `out/zone_pieces.json` (vier F.Cu-Stücke) | Zahlen und Vorschlag folgen im Abschnitt A3-31. | hoch (Geometrie) |
| L-04 | niedrig | `.kicad_dru` | Von 47 Regeln „Reviewed fine-pitch land pattern“ wirken nur 9 (U11, U16, U18, U19, U23, U24, U27, U30, U55; 50 Stellen mit 0,15 mm). Von 49 Regeln „Bias/reference pad neck“ wirken nur 10 (R26, R27, R33, R35, R42, R44, R52, R58, C6). Die übrigen 77 Regeln lockern auf Vorrat und würden künftige Fehler verdecken. | `out/drc_variants_summary.json` (`no_finepitch`, `no_neck`) | In A3 die unwirksamen Regeln löschen; nach A3-34 alle 47 Feinraster-Regeln. | hoch |
| L-05 | niedrig | `I2C_SDA`, `I2C_SCL` | Beide Leitungen laufen auf Innenlagen am Platinenrand entlang, außerhalb der Bezugsflächen: SCL 116,7 mm auf In2 mit 0,505 mm Abstand zur Unterkante, SDA 82 mm auf In1 mit 0,905 mm zur linken Kante, Vias mit 0,6–0,7 mm. Gesamtlänge SDA 493 mm, SCL 482 mm. | `out/variants/edge1/drc.json`, `out/via_pad_checks.json` | Mit A3-35 mindestens 2 mm vom Rand und über die Massefläche legen. | hoch (Geometrie) |
| L-06 | Hinweis | `MOTION_BUS_P`, `SYS_BUS_P`, `LOGIC_5V_N` | Mehrere Flächen desselben Netzes stoßen nur Kante an Kante aneinander (höhere Priorität schneidet die niedrigere aus). Stücke von `A2/CHOPPER_POSITIVE_0` (72, 68, 52 mm²) und `A2/SYS_EFUSE_FEED_3` haben weder Pad noch Via noch Bahn. | `out/zone_pieces.json` | Beim Neuzeichnen (A3-35) je Netz und Lage ein Polygon oder überlappende Flächen. | mittel |

Weitere Befunde folgen.

## Nachgerechnet und in Ordnung

- DRC mit neu gefüllten Zonen, alle Schweregrade, mit Parität: 0 Verstöße, 0 offene Verbindungen, 0 Paritätsfehler. ERC: 0 auf 16 Blättern. Keine Ausschlüsse in `.kicad_pro`.
- Courtyards: keine Überschneidung (425 Footprints, alle auf der Oberseite). Engste Abstände 0,10 mm (C208/U13, C236/U13).
- Keine Bohrung in fremdem Courtyard. Um H1–H4 liegt bis Radius 5 mm kein Bauteil, kein Pad und keine Bahn auf den Außenlagen.
- Durchkontaktierungen: 683 × 0,6/0,3 mm (Restring 0,15, Aspekt 5,3) und 1124 × 0,8/0,4 mm (Restring 0,20, Aspekt 4,0). Alle beidseitig abgedeckt.
- Bestückungsdruck: mit 0,15 mm Abstand zu Maskenöffnungen nur zwei Stellen (Referenz TP35 an R205, Referenz U27 an R330).
- Lötstopp mit 0,05 mm Aufweitung und 0,1 mm Mindeststeg: nur die neun aus GP-12 bekannten ICs.

## Simulationen

(folgt)

## Nicht geprüft

(folgt)
