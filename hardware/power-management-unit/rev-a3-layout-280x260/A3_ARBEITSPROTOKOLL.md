# Arbeitsprotokoll Rev A3

Auftrag: [`AENDERUNGSLISTE_A3.md`](../reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md). Freigabe zum Zeichnen: Eigentümer, 2026-12-07.

Jeder Schritt nennt: was geändert wurde, das Prüfergebnis und was offen bleibt. Eine fehlende oder abgebrochene Prüfung gilt als nicht bestanden.

## Schritt 0 – Arbeitsordner (2026-12-07)

- `kicad/` ist eine unveränderte Kopie von `../rev-a2-layout-280x260/kicad/`.
- Prüfung mit `werkzeuge/a3_pruefen.py`: ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `2742638d03b884b8b6ac7bf7064ef98b2bd6c5a95377b7617b72999eb2e83bc2` (gleich A2).
- Laden und Speichern der Leiterplatte mit `pcbnew` ändert die Datei nicht (byte-gleich).

## Schritt 1 – Schaltplan (Pakete P1 und P3, ergänzt um die Vorprüfung)

Werkzeug: `werkzeuge/a3_schritt1_schaltplan.py` (Listen `WERTE`, `NUR_MPN`, `NEU`, `UMHAENGEN`, `ANSCHLIESSEN` sind die maßgebliche Aufstellung).

- 24 Werte und 13 Bestellnummern an vorhandenen Bauteilen geändert, 52 neue Bauteile auf dem neuen Blatt `10_a3_ergaenzungen` (Seite 17), 21 Pins umgehängt, 5 bisher freie Pins angeschlossen, Footprint von C10 getauscht.
- Stand im Schriftfeld aller Blätter: Rev. A3, 2026-12-07.
- Neue ERC-Quelle `#PWR010` am Netz `MOTION_VS`: Der Versorgungspin von U2 hängt jetzt hinter 100 Ω (R418). Das ist dieselbe Kennzeichnung, die A2 für neun andere Netze verwendet; keine Regel wurde abgeschwächt.
- Eigene Footprints: `PMU_RevA:C_Rect_L31.5mm_W13mm_P27.5mm_P15mm` (C10, zwei Raster) und `PMU_RevA:D_SOD-123FL_onsemi` (D411–D414, Lötflächen nach onsemi). Standard-Footprints der neuen Bauteile liegen als Kopie in `kicad/libraries/`.
- Prüfung: ERC 0 Meldungen (alle Schweregrade). Netzlistenvergleich gegen A2: 421 → 473 Bauteile, 257 → 274 Netze, nur die beabsichtigten Unterschiede.
- Die Leiterplatte ist in diesem Schritt noch unverändert und passt bis zum Abschluss von Schritt 2 nicht zum Schaltplan.
