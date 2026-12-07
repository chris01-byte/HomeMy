# Arbeitsprotokoll Rev A3

Auftrag: [`AENDERUNGSLISTE_A3.md`](../reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md). Freigabe zum Zeichnen: Eigentümer, 2026-12-07.

Jeder Schritt nennt: was geändert wurde, das Prüfergebnis und was offen bleibt. Eine fehlende oder abgebrochene Prüfung gilt als nicht bestanden.

## Schritt 0 – Arbeitsordner (2026-12-07)

- `kicad/` ist eine unveränderte Kopie von `../rev-a2-layout-280x260/kicad/`.
- Prüfung mit `werkzeuge/a3_pruefen.py`: ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `2742638d03b884b8b6ac7bf7064ef98b2bd6c5a95377b7617b72999eb2e83bc2` (gleich A2).
- Laden und Speichern der Leiterplatte mit `pcbnew` ändert die Datei nicht (byte-gleich).
