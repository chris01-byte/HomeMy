# PMU Rev A4 – 280 × 260 mm (Arbeitsstand)

**Gezeichnet und in KiCad geprüft – Entwurf – nicht bestellbar.** Maßgeblicher Status: [release-status.json](release-status.json); alle Freigaben sind `false`.

A4 ist eine Überarbeitung von [Rev A3](../rev-a3-layout-280x260/README.md) (PCB-SHA-256 `3082e9aa…b952`). A3 bleibt unverändert als Vergleichsstand liegen.

- Was sich gegenüber A3 ändert und warum: [AENDERUNGSLISTE_A4.md](AENDERUNGSLISTE_A4.md) (Kennungen A4-01 bis A4-26).
- Stand der Arbeit und Prüfergebnisse je Schritt: [A4_ARBEITSPROTOKOLL.md](A4_ARBEITSPROTOKOLL.md).
- Fertigungsdaten, Stücklisten, Bestelltexte und Bestückungszeichnung (Entwurf): [manufacturing/README.md](manufacturing/README.md).
- Stromlaufplan als PDF: [stromlaufplan/README.md](stromlaufplan/README.md).
- **Einstieg:** [GESAMTUEBERSICHT.md](GESAMTUEBERSICHT.md) – was die PMU tut, wer wann schaltet, was nachgewiesen ist, was offen ist. Stand der Rechnungen vor der Bestellung: [nachweise/V0_RECHNUNGEN.md](nachweise/V0_RECHNUNGEN.md).
- **Inbetriebnahme:** Prüfstand-Anleitung [Teil 1](PRUEFSTAND_ANLEITUNG.md) (Stufen 0 bis 5) und [Teil 2](PRUEFSTAND_ANLEITUNG_TEIL2.md) (Stufen 6 bis 10) mit [MESSLISTE.md](MESSLISTE.md); wiederkehrende Prüfungen: [WARTUNG.md](WARTUNG.md).
- **Aufbau:** [MONTAGE.md](MONTAGE.md) (Löten, Einpressen, Kabelplan, Stecker, Einbau); Bedienung und Einsatzgrenzen: [BEDIENUNG.md](BEDIENUNG.md). Alles Entwurf, nichts davon ist an einer gebauten Platine erprobt.
- KiCad-Projekt (KiCad 10): `kicad/HomeMy_PMU_RevA.kicad_pro`. Projekt- und Dateinamen sind absichtlich wie in A3; die Revision steht im Schriftfeld.
- Schaltungsauslegung, Berechnungen und Datenblätter: [`../rev-a/`](../rev-a/README.md).

## Werkzeuge

Die Skripte nutzen die Bibliotheken unter `../rev-a3-layout-280x260/werkzeuge/`. Skripte für die Leiterplatte laufen mit `/usr/bin/python3` (dort liegt `pcbnew`).

| Datei | Zweck |
|---|---|
| `werkzeuge/a4_schritt1_schaltplan.py` | Schritt 1: alle Änderungen am Schaltplan; die Listen darin sind die maßgebliche Aufstellung |
| `werkzeuge/a4_netzvergleich.py` | vergleicht die Netzlisten von A3 und A4 und meldet jeden nicht beabsichtigten Unterschied |
| `werkzeuge/a4_schritt2_leistung.py` | Schritt 2: Leistungsteil der Leiterplatte in einzelnen Teilen |
| `werkzeuge/a4_schritt3_steuerung.py` | Schritt 3: Steuerteil, Stopp- und Weckkette, ESP32, Stecker |
| `werkzeuge/a4_schritt4_abschluss.py` | Schritt 4: Messpunkte, Ringe um die Befestigungslöcher, Vias neben Lötflächen, zweite Vias der Sicherheitskette, schmale Anbindungen |
| `werkzeuge/a4_schritt5_aufdruck.py` | Schritt 5: Bestückungsdruck |
| `werkzeuge/a4_hv_regel.py` | eigene Entwurfsregeln von A4 (42-V-Abstände, Bezugsmasse, schmale Lötflächen), Flächen neu füllen |
| `werkzeuge/a4_bauen.sh` | baut Schaltplan und Leiterplatte mit den Schritten 1 bis 5 vollständig aus dem Stand A3 auf (rund 3 Minuten) |
| `werkzeuge/a4_pruefen.py` | ERC, DRC mit und ohne Neufüllen und Schaltplanabgleich gleichzeitig (rund 1 Minute) |
| `werkzeuge/a4_masse.py` | Bezugsmasse, Kühlflächen und alle Kupferinseln der Leistungsnetze |
| `werkzeuge/a4_fertigung.py` | Gerber, Bohrdaten, IPC-Netzliste, Stückliste, Bestückungsdaten und Bestelltexte; bricht ab, wenn die letzte Prüfung nicht zur Platine gehört |
| `werkzeuge/a4_zeichnung.py` | Bestückungs- und Montagezeichnung als PDF, Maßstab 1:1 auf A3 |
| `werkzeuge/a4_messliste.py` | rechnet MESSLISTE.md aus Schaltplan und Platine; `--pruefen` vergleicht auch jeden Messkontakt in den Anleitungen (5 Sekunden) |
| `werkzeuge/a4_lochbild.py` | Lochbild für den Träger: `mechanik/lochbild.csv` und `.svg` |
| `werkzeuge/a4_zweignetze.py` | Widerstand, Stromdichte und Erwärmung der kleinen Abgänge (rund eine Minute, mit `/usr/bin/python3.12`) |
| `werkzeuge/a4_wandlerfehler.py` | Fehlerfall durchlegierter Wandler mit Schutzdiode am Ausgang (ngspice, wenige Sekunden) |
| `werkzeuge/a4_bauteil_hilfen.py`, `a4_geometrie.py`, `a4_schaltplan_lib.py`, `a4_wege.json` | Hilfsfunktionen, schnelle Abstandsprüfung, gespeicherte Leitungswege |

Stromverteilung, Engstellen und Erwärmung rechnen die Skripte von A3 (`a3_stromverteilung.py`, `a3_engstellen.py`, `a3_erwaermung.py`); sie nehmen den KiCad-Ordner von A4 als Argument. Die Fertigungsdaten prüft `a3_gerber_gegenpruefung.py` mit dem Programm gerbv gegen die Platine.

## Regeln

- Nur ein Agent schreibt die KiCad-Dateien.
- ERC-/DRC-Regeln werden nicht abgeschwächt. Jede neue Ausnahme steht mit Begründung im Arbeitsprotokoll.
- Berichte unter `reports/` sind Momentaufnahmen und werden nicht nachträglich bearbeitet.
- Rückfallweg: Rev A3 liegt unverändert daneben; jeder Arbeitsschritt ist ein eigener Commit.
