# PMU Rev A4 – 280 × 260 mm (Arbeitsstand)

**In Arbeit – Entwurf – nicht bestellbar.** Maßgeblicher Status: [release-status.json](release-status.json); alle Freigaben sind `false`.

A4 ist eine Überarbeitung von [Rev A3](../rev-a3-layout-280x260/README.md) (PCB-SHA-256 `3082e9aa…b952`). A3 bleibt unverändert als Vergleichsstand liegen.

- Was sich gegenüber A3 ändert und warum: [AENDERUNGSLISTE_A4.md](AENDERUNGSLISTE_A4.md) (Kennungen A4-01 bis A4-25).
- Stand der Arbeit und Prüfergebnisse je Schritt: [A4_ARBEITSPROTOKOLL.md](A4_ARBEITSPROTOKOLL.md).
- KiCad-Projekt (KiCad 10): `kicad/HomeMy_PMU_RevA.kicad_pro`. Projekt- und Dateinamen sind absichtlich wie in A3; die Revision steht im Schriftfeld.
- Schaltungsauslegung, Berechnungen und Datenblätter: [`../rev-a/`](../rev-a/README.md).

## Werkzeuge

Die Skripte nutzen die Bibliotheken unter `../rev-a3-layout-280x260/werkzeuge/`. Skripte für die Leiterplatte laufen mit `/usr/bin/python3` (dort liegt `pcbnew`).

| Datei | Zweck |
|---|---|
| `werkzeuge/a4_schritt1_schaltplan.py` | Schritt 1: alle Änderungen am Schaltplan; die Listen darin sind die maßgebliche Aufstellung |
| `werkzeuge/a4_netzvergleich.py` | vergleicht die Netzlisten von A3 und A4 und meldet jeden nicht beabsichtigten Unterschied |
| `werkzeuge/a4_schritt2_leistung.py` | Schritt 2: Leistungsteil der Leiterplatte in einzelnen Teilen |
| `werkzeuge/a4_hv_regel.py` | eigene Entwurfsregeln von A4 (42-V-Abstände, Bezugsmasse, Kühlflächen), Flächen neu füllen |
| `werkzeuge/a4_bauteil_hilfen.py`, `werkzeuge/a4_schaltplan_lib.py` | Hilfsfunktionen |

## Regeln

- Nur ein Agent schreibt die KiCad-Dateien.
- ERC-/DRC-Regeln werden nicht abgeschwächt. Jede neue Ausnahme steht mit Begründung im Arbeitsprotokoll.
- Berichte unter `reports/` sind Momentaufnahmen und werden nicht nachträglich bearbeitet.
- Rückfallweg: Rev A3 liegt unverändert daneben; jeder Arbeitsschritt ist ein eigener Commit.
