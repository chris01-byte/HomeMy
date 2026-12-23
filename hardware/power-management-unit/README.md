# HomeMy Power Management Unit (PMU)

Die PMU ist die zentrale Energieverteilungs-, Schutz-, Mess- und Zustandssteuerung des HomeMy-Roboters.

## Aktueller Stand

**Der Arbeitsstand ist Revision A3, 280 × 260 mm**, unter [`rev-a3-layout-280x260/`](rev-a3-layout-280x260/README.md). A3 ist eine Kopie von Revision A2 ([`rev-a2-layout-280x260/`](rev-a2-layout-280x260/README.md)), in die die beschlossenen Änderungen eingearbeitet werden; A2 bleibt unverändert als Vergleichsstand.

- A3: in Arbeit seit 2026-12-07, Entwurf, **nicht bestellbar**. Alle Fertigungs-, Bestückungs-, Bestromungs- und Produktionsfreigaben sind `false`; maßgeblich ist `rev-a3-layout-280x260/release-status.json`. Was geändert und geprüft ist, steht in [`rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md`](rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md).
- Externe Prüfung von A3: Prüfkonzept für eine Fachperson und einen KI-Agenten (unabhängig, danach Abgleich), Auftrag für den Prüfagenten und Gesamtübersicht der PMU vom 2026-12-19: [`reviews/2026-12-19-pruefkonzept-extern/`](reviews/2026-12-19-pruefkonzept-extern/README.md).
  - Prüfung durch den KI-Agenten: abgeschlossen am 2026-12-23, Ergebnis unter [`reviews/2026-12-21-externe-pruefung-ki/`](reviews/2026-12-21-externe-pruefung-ki/README.md). Wer selbst prüft (Prüfweg M), öffnet diesen Ordner erst nach Abgabe des eigenen Berichts; deshalb steht das Ergebnis hier nicht.
  - Prüfung durch eine Fachperson: noch nicht durchgeführt.
- Auftrag für A3: [`reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md`](reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md) mit den Entscheidungen E1 bis E13.
- Die Gegenprüfung vom 2026-11-16 hat 25 Befunde (GP-01 bis GP-25) ergeben und empfiehlt, A2 nicht zu bestellen: [`reviews/2026-11-16-rev-a2-gegenpruefung/`](reviews/2026-11-16-rev-a2-gegenpruefung/README.md).
- Bestandsaufnahme vom 2026-12-06 mit offenen Entscheidungen, Wertvorschlägen, Simulation und Kostenschätzung: [`reviews/2026-12-06-stand-simulation-kosten/`](reviews/2026-12-06-stand-simulation-kosten/README.md).
- Kostenschätzung für A3 mit Teilbestückung vom 2026-12-11 (PCBWay, JLCPCB): [`reviews/2026-12-11-kosten-a3/`](reviews/2026-12-11-kosten-a3/README.md).
- Herstellerabfrage für A3 vom 2026-12-19 (PCBWay, JLCPCB, Multi Circuit Boards, NextPCB, Eurocircuits; nur öffentliche Angaben und Preisrechner) mit Vergleich, Empfehlung und Anfragetexten: [`reviews/2026-12-19-herstelleranfrage-a3/`](reviews/2026-12-19-herstelleranfrage-a3/README.md).
- Angaben des Projektinhabers zu Lift-, PC- und 5-V-Wandler und zur Akkuleitung vom 2026-12-16, mit Bewertung: [`reviews/2026-12-16-angaben-a1-a2-a4/`](reviews/2026-12-16-angaben-a1-a2-a4/README.md).
- Lesbarer Stromlaufplan von A2 (13 Seiten, gegen die Netzliste geprüft): [`rev-a2-layout-280x260/stromlaufplan/`](rev-a2-layout-280x260/stromlaufplan/README.md).
- Frühere Platinen (360 × 300 mm Rev A, 300 × 280 mm A1) und das alte Bestellpaket Rev A-P1 wurden am 2026-11-16 entfernt. Sie sind in der Git-Historie bis Commit `d37c7f7` abrufbar. Entscheidung: `docs/decisions/2026-11-16-pmu-rev-a2-canonical.md`.

## Verzeichnisse

| Pfad | Inhalt |
|---|---|
| `rev-a3-layout-280x260/` | Arbeitsstand A3: KiCad-Projekt (Schaltplan und Leiterplatte), Werkzeuge, Arbeitsprotokoll, Prüfberichte |
| `rev-a2-layout-280x260/` | Vergleichsstand A2 (unverändert): KiCad-Projekt, Stückliste, Fertigungsentwurf, CAD-Nachweise |
| `rev-a/` | Schaltungsauslegung Rev A, die für A2 unverändert gilt und für A3 nachgeführt wird: Schaltungsbeschreibungen, Berechnungen, Datenblätter, Prozessunterlagen, Prüferquellen. Enthält keine Leiterplatte mehr |
| `reviews/` | Prüfberichte mit Befunden, Rechenwegen, Skripten und Ergebnisdaten |
| `FIRMWARE_ANFORDERUNGEN.md` | Arbeitsdokument: was die ESP32-Firmware können und über die Platine wissen muss |

## Quellen der Wahrheit

In dieser Reihenfolge lesen:

1. `requirements.yaml` – verbindliche elektrische Werte und Statusklassen.
2. `ASTRA_PCB_HANDOFF.md` – Topologie, Schutzkonzept und Systemverhalten (ursprünglicher Auftrag).
3. `interfaces-and-layout.md` – Anschlüsse, Schnittstellen und Layoutregeln.
4. `rev-a/README.md` und `rev-a/design/` – ausgearbeitete Schaltung, Bauteilwahl, Berechnungen.
5. `rev-a3-layout-280x260/README.md` – Arbeitsstand A3 und sein Status; `rev-a2-layout-280x260/README.md` – Vergleichsstand.
6. `reviews/2026-11-16-rev-a2-gegenpruefung/README.md` – offene Befunde.
7. `reviews/2026-12-06-stand-simulation-kosten/README.md` – Stand, offene Entscheidungen und Arbeitspakete für Revision A3.
8. `verification-plan.md` und `DESIGN_REVIEW_AND_BRINGUP.md` – Prüf- und Inbetriebnahmestrategie.

`REQUIREMENTS_TRACEABILITY.md`, `REV_A_ASSUMPTIONS.md` und `REV_B_VALIDATION.md` ordnen Anforderungen, Annahmen und spätere Messungen zu.

## Nächster Schritt

Die Änderungsliste ist in `rev-a3-layout-280x260/` bis auf A3-36 umgesetzt (Stand im Arbeitsprotokoll); Fertigungsdaten liegen als Entwurf vor. Topologie, Netze, Schutzfunktionen und Bauteilwerte nur anhand dokumentierter Entscheidungen ändern. Vor einer Bestellung fehlen noch die Auswertung der KI-Prüfung durch den Projektinhaber (`reviews/2026-12-21-externe-pruefung-ki/`), die Prüfung durch eine Fachperson (Ablauf und Unterlagen: `reviews/2026-12-19-pruefkonzept-extern/`), die Messungen an den Wandlern ohne Typenschild (`verification-plan.md`) und die ausdrückliche Bestellfreigabe.

## Freigabestatus

- Engineering-Prototyp: erst nach behobenen Befunden, Prüfung durch eine Fachperson und ausdrücklicher Bestellfreigabe.
- Bestromung: erst nach Schließen der Energization Gates.
- Produktion/Rev B: nicht freigegeben.
- Aktorbewegung: nicht freigegeben.
