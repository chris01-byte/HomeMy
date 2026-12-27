# PMU Rev A5 – 280 × 260 mm (Arbeitsstand)

**Gezeichnet und in KiCad geprüft – Entwurf – nicht bestellbar.** Maßgeblicher Status: [release-status.json](release-status.json); alle Freigaben sind `false`.

A5 ist [Rev A4](../rev-a4-layout-280x260/README.md) mit einem eigenen Schalter für Räder und Lift: Fällt der Rechner aus, gehen nur Räder und Lift aus, und die Arme behalten Strom. Auftrag des Projektinhabers vom 2026-12-27, Entwurf mit Rechnung und Fehlerfällen: [Eigener Schalter für Räder und Lift](../reviews/2026-12-27-eigener-schalter-raeder-lift/README.md). A4 bleibt unverändert als Vergleichsstand liegen.

- Was sich gegenüber A4 ändert: [AENDERUNGSLISTE_A5.md](AENDERUNGSLISTE_A5.md) (A5-01 bis A5-06).
- Stand der Arbeit und Prüfergebnisse: [A5_ARBEITSPROTOKOLL.md](A5_ARBEITSPROTOKOLL.md).
- KiCad-Projekt (KiCad 10): `kicad/HomeMy_PMU_RevA.kicad_pro`. Projekt- und Dateinamen sind absichtlich wie in A4; die Revision steht im Schriftfeld.
- **Einstieg:** [GESAMTUEBERSICHT.md](GESAMTUEBERSICHT.md) – was die PMU tut, wer wann schaltet, was nachgewiesen und was offen ist. Rechnungen vor der Bestellung: [nachweise/V0_RECHNUNGEN.md](nachweise/V0_RECHNUNGEN.md).
- Fertigungsdaten, Stücklisten, Bestelltexte und Bestückungszeichnung (Entwurf): [manufacturing/README.md](manufacturing/README.md). Stromlaufplan als PDF: [stromlaufplan/README.md](stromlaufplan/README.md).
- **Aufbau:** [MONTAGE.md](MONTAGE.md); Bedienung und Einsatzgrenzen: [BEDIENUNG.md](BEDIENUNG.md).
- **Inbetriebnahme:** Prüfstand-Anleitung [Teil 1](PRUEFSTAND_ANLEITUNG.md) (Stufen 0 bis 5) und [Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md) (Stufen 6 bis 10) mit [MESSLISTE.md](MESSLISTE.md); wiederkehrende Prüfungen: [WARTUNG.md](WARTUNG.md). Alles Entwurf, nichts davon ist an einer gebauten Platine erprobt.
- Diese Unterlagen sind am 2026-12-27 von A4 hierher umgezogen. Was A5 nicht ändert, begründen weiter Änderungsliste und Arbeitsprotokoll von [A4](../rev-a4-layout-280x260/README.md).

## Werkzeuge

Die Skripte benutzen die von A4 und A3 mit den Listen von A5. Skripte für die Leiterplatte laufen mit `/usr/bin/python3` (dort liegt `pcbnew`).

| Datei | Zweck |
|---|---|
| `werkzeuge/a5_schritt1_schaltplan.py` | Schritt 1: alle Änderungen am Schaltplan; die Listen darin sind die maßgebliche Aufstellung |
| `werkzeuge/a5_schritt2_platine.py` | Schritt 2: der neue Schalter auf der Leiterplatte, in vier Teilen |
| `werkzeuge/a5_schritt3_abschluss.py` | Schritt 3: Vias neben Lötflächen, zweite Vias, Schriftfeld, Aufdruck |
| `werkzeuge/a5_hv_regel.py` | Entwurfsregeln von A4, ergänzt um die neuen Netze; Flächen neu füllen |
| `werkzeuge/a5_bauen.sh` | baut Schaltplan und Leiterplatte vollständig aus dem Stand A4 auf (rund 2 Minuten) |
| `werkzeuge/a5_pruefen.py` | ERC, DRC mit und ohne Neufüllen, Schaltplanabgleich, Schriftfeld (rund 1 Minute) |
| `werkzeuge/a5_netzvergleich.py` | vergleicht Netzliste und Bauteillagen mit A4 und meldet jeden nicht beabsichtigten Unterschied |
| `werkzeuge/a5_masse.py` | Bezugsmasse und Kupferinseln der Leistungsnetze |
| `werkzeuge/a5_waerme.py` | kleine Abgänge und Erwärmung mit dem neuen Zweig (rund 2 Minuten, mit `/usr/bin/python3.12`) |
| `werkzeuge/a5_schleife.py`, `a5_kurzschluss.py` | Stromschleifen aus dem gezeichneten Kupfer und damit der Kurzschluss hinter dem neuen Schalter (zusammen 40 Sekunden, mit `/usr/bin/python3.12`) |
| `werkzeuge/a5_unterlagen.py` | Fertigungsdaten, Bestückungszeichnung, Lochbild und Messliste; `messliste --pruefen` vergleicht jeden Messkontakt in den Anleitungen (5 Sekunden) |
| `werkzeuge/a5_bauteil_hilfen.py`, `a5_wege.json` | Hilfsfunktionen, gespeicherte Leitungswege |

Stromverteilung des Hauptpfads und Engstellen rechnen `a3_stromverteilung.py` und `a3_engstellen.py` mit dem KiCad-Ordner von A5 als Argument. Die Fertigungsdaten prüft `a3_gerber_gegenpruefung.py` mit dem Programm gerbv gegen die Platine.

## Regeln

Wie bei A4: Nur ein Agent schreibt die KiCad-Dateien. ERC-/DRC-Regeln werden nicht abgeschwächt; jede neue Ausnahme steht mit Begründung im Arbeitsprotokoll. Berichte unter `reports/` sind Momentaufnahmen. Rückfallweg: A4 liegt unverändert daneben.
