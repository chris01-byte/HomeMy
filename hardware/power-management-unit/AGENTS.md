# PMU agent instructions

Diese Regeln gelten für `hardware/power-management-unit/`.

## Pflichtkontext

Vor PMU-Arbeiten lesen:

- `README.md`
- `requirements.yaml`
- `ASTRA_PCB_HANDOFF.md`
- `interfaces-and-layout.md`
- `rev-a5-layout-280x260/README.md`, `rev-a5-layout-280x260/A5_ARBEITSPROTOKOLL.md` und `rev-a5-layout-280x260/AENDERUNGSLISTE_A5.md`
- `rev-a4-layout-280x260/A4_ARBEITSPROTOKOLL.md` und `rev-a4-layout-280x260/AENDERUNGSLISTE_A4.md`
- `reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md`
- `reviews/2026-11-16-rev-a2-gegenpruefung/README.md`

Je nach Aufgabe zusätzlich: `rev-a/design/POWER_STAGE.md`, `rev-a/design/WAKE_IO.md`, `rev-a/design/CHOPPER_MECHANICS.md`, `rev-a/design/HIGH_CURRENT_RULES.md`, `rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md`, `verification-plan.md`, sowie `BEFUNDE.md` und `BERECHNUNGEN.md` der Gegenprüfung.

## Arbeitsregeln

- Der Arbeitsstand ist Revision A5, 280 × 260 mm, unter `rev-a5-layout-280x260/` (aus A4 mit den Änderungen aus der Änderungsliste, Freigabe zum Zeichnen 2026-12-27). Die Revisionen A4 (`rev-a4-layout-280x260/`), A3 (`rev-a3-layout-280x260/`) und A2 (`rev-a2-layout-280x260/`) bleiben unverändert als Vergleichsstände. Die Platine A5 entsteht mit `rev-a5-layout-280x260/werkzeuge/a5_bauen.sh` aus A4; Änderungen gehören in die Schrittskripte, nicht von Hand in die KiCad-Dateien. Keine anderen Platinengrößen anlegen und keine entfernten Stände wiederherstellen, außer der Nutzer verlangt es ausdrücklich.
- Die Befunde GP-01 bis GP-25 sind offen, bis sie in `reviews/2026-11-16-rev-a2-gegenpruefung/findings.json` mit Beleg geschlossen sind.
- Nur ein Agent schreibt KiCad-Dateien; weitere Agenten dürfen parallel ausschließlich lesend prüfen.
- Topologie, Netze, Bauteile, Footprints und Schutzfunktionen nicht stillschweigend ändern.
- ERC-/DRC-Regeln nicht abschwächen, unterdrücken oder pauschal ausnehmen. Neue Mitglieder der Ausnahmegruppen (`PWR_TAP_CONTROL` usw.) einzeln begründen; Schutzdioden und Masseverbindungen gehören nicht hinein.
- Keine unbeschränkten Routing-, Reparatur- oder Optimierungsschleifen.
- Fehlende, abgebrochene oder zeitüberschrittene Prüfungen gelten nicht als bestanden. Verbindungszähler (z. B. „247/247") sind kein Nachweis der Stromtragfähigkeit.
- Keine temporären Routerdateien, Caches, Binärduplikate, lokalen Einstellungsdateien oder absoluten Benutzerpfade committen.
- Berichte unter `rev-a*-layout-280x260/reports/` sind Momentaufnahmen und werden nicht nachträglich bearbeitet. Nach einer PCB-Änderung entstehen neue Berichte mit neuem Hash.
- Fertigungs-, Bestückungs-, Bestromungs- und Produktionsfreigaben bleiben `false`, solange der Nutzer sie nicht ausdrücklich erteilt.
- Bei einem notwendigen Sicherheits- oder Topologiekompromiss stoppen, Blocker präzise dokumentieren und den Nutzer entscheiden lassen.
