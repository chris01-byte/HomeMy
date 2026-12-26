# PMU Rev A3 – 280 × 260 mm (Arbeitsstand)

**In Arbeit – Entwurf – nicht bestellbar.** Maßgeblicher Status: [release-status.json](release-status.json); alle Freigaben sind `false`.

A3 ist eine Kopie von [Rev A2](../rev-a2-layout-280x260/README.md) (PCB-SHA-256 `2742638d…e83bc2`), in die die beschlossenen Änderungen eingearbeitet werden. A2 bleibt unverändert als Vergleichsstand liegen.

- Auftrag: [`AENDERUNGSLISTE_A3.md`](../reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md) mit den Entscheidungen E1 bis E13 in [`ENTSCHEIDUNGEN.md`](../reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md).
- Freigabe zum Zeichnen durch den Eigentümer: 2026-12-07.
- Was schon geändert ist, was offen ist und was nicht gelungen ist, steht im [A3_ARBEITSPROTOKOLL.md](A3_ARBEITSPROTOKOLL.md). Dort stehen auch die Prüfergebnisse je Arbeitsschritt.
- KiCad-Projekt (KiCad 10): `kicad/HomeMy_PMU_RevA.kicad_pro`. Projekt- und Dateinamen sind absichtlich wie in A2, damit die Verweise zwischen Schaltplan und Leiterplatte gültig bleiben. Die Revision steht im Schriftfeld.
- Schaltungsauslegung, Berechnungen und Datenblätter: [`../rev-a/`](../rev-a/README.md).
- Firmware aufspielen und ohne Motoren prüfen: [`PRUEFSTAND_ANLEITUNG.md`](PRUEFSTAND_ANLEITUNG.md) (Entwurf, noch nicht durchgeführt; nur für A3, ersetzt durch die [Fassung für A4](../rev-a4-layout-280x260/PRUEFSTAND_ANLEITUNG.md)).

## Werkzeuge

| Datei | Zweck |
|---|---|
| `werkzeuge/a3_pruefen.py` | ERC, DRC mit neu gefüllten Zonen und Schaltplan-Parität auf einer temporären Kopie; schreibt auf Wunsch einen Bericht nach `reports/` |
| `werkzeuge/a3_schaltplan_lib.py` | Schaltplan gezielt ändern: Werte, Netze, neue Bauteile auf einem neuen Unterblatt |
| `werkzeuge/a3_ansicht.py` | Bildausschnitt der Leiterplatte als PNG zur Sichtkontrolle |
| `werkzeuge/a3_schritt1_schaltplan.py` | Schritt 1: Änderungen am Schaltplan (Werte, neue Bauteile, umgehängte Pins) |
| `werkzeuge/a3_layout_lib.py`, `werkzeuge/a3_bauteil_hilfen.py` | Hilfsfunktionen für die Leiterplatte: Abstandsprüfung, Bahnen, Vias, Flächen, Bauteile setzen |
| `werkzeuge/a3_schritt2_bauteile.py` | Schritt 2: neue Bauteile setzen und anschließen, Netze auftrennen, Befestigungslöcher |
| `werkzeuge/a3_schritt3_layout.py` | Schritt 3 in Teilen (`tvs`, `masse`, `mechanik`, `schienen`, `bestueckung`, `waermefallen`); jeder Teil ist genau einmal auf den Stand davor angewandt |
| `werkzeuge/a3_schritt4_layout.py` | Schritt 4 in Teilen (`paste`, `efuse`, `u12`, `paste_lage`, `ccpak_land`, `kabelrichtung`, `leistungsvias`): Pastenfenster und Lötflächen der MOSFETs nach Hersteller, verschlossene Vias unter U3/U4, Kühlfläche U12, Kabelrichtung, Leistungsvias |
| `werkzeuge/a3_hv_regel.py` | 42-V-Abstandsregel: Netzliste, Regeltext mit Ausnahmen, Probelauf auf einer Kopie; `fuellen` füllt die Flächen mit KiCad neu und speichert |
| `werkzeuge/a3_schritt5_hv.py` | Schritt 5 in Teilen (`bahnen`, `vias`, `hand`, `naht`, `regel`): Stellen der 42-V-Regel bereinigen, geteilte Bahnen zusammenlegen, die Regel in die `.kicad_dru` schreiben |
| `werkzeuge/a3_lochbild.py` | Lochzeichnung nach `mechanik/` (nur lesend) |
| `werkzeuge/a3_durchbiegung.py` | Durchsenkung unter einer Einzelkraft mit vier und zehn Befestigungspunkten |
| `werkzeuge/a3_stromverteilung.py` | Stromverteilung und Verluste der Leistungspfade nach `nachweise/`; Aufruf mit `/usr/bin/python3.12` (braucht scipy) |
| `werkzeuge/a3_bestellpaket.py` | Bestellpaket-Kandidat nach `manufacturing/BESTELLPAKET_KANDIDAT/`; prüft vorher Platine, Entwurfssatz und Prüfberichte gegeneinander; setzt keine Freigabe |
| `werkzeuge/a3_gerber_gegenpruefung.py` | Fertigungsdaten mit gerbv gegen die Platinendatei prüfen (braucht das Paket `gerbv`); Bericht nach `reports/` |
| `werkzeuge/a3_engstellen.py` | schmale Stellen im Kupfer der Leistungsnetze suchen, unabhängig von der KiCad-Prüfung; Aufruf mit `/usr/bin/python3.12` |
| `werkzeuge/a3_erwaermung.py` | Abschätzung der Erwärmung im Dauerbetrieb nach `nachweise/`; Aufruf mit `/usr/bin/python3.12`, Selbsttest mit `--selbsttest` |
| `werkzeuge/a3_fertigungsdaten.py` | Entwurf der Fertigungsdaten nach `manufacturing/` (Gerber, Bohrdateien, Positionen, Stückliste, Manifest); exportiert aus einer Kopie |

Prüfungen wiederholen:

```bash
/usr/bin/python3 werkzeuge/a3_pruefen.py
```

Rückgabewert 0 heißt: ERC 0, DRC 0, keine offenen Verbindungen, Parität 0, und zwar mit neu gefüllten Flächen und mit der gespeicherten Füllung. Rückgabewert 2 heißt: Prüfung unvollständig, gilt als nicht bestanden. Nach jeder Änderung an Kupfer oder Regeln die Flächen mit `python3 werkzeuge/a3_hv_regel.py fuellen kicad` neu füllen und speichern.

## Regeln

- Nur ein Agent schreibt die KiCad-Dateien.
- ERC-/DRC-Regeln werden nicht abgeschwächt. Jede neue Ausnahme steht mit Begründung im Arbeitsprotokoll.
- Berichte unter `reports/` sind Momentaufnahmen mit PCB-Hash und werden nicht nachträglich bearbeitet.
- Rückfallweg: Rev A2 liegt unverändert daneben; jeder Arbeitsschritt ist ein eigener Commit.
