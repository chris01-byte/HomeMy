# HomeMy Power Management Unit (PMU)

Die PMU ist die zentrale Energieverteilungs-, Schutz-, Mess- und Zustandssteuerung des HomeMy-Roboters.

## Aktueller Stand

**Der Arbeitsstand ist Revision A5, 280 × 260 mm**, unter [`rev-a5-layout-280x260/`](rev-a5-layout-280x260/README.md): Revision A4 mit einem eigenen Schalter für Räder und Lift, damit die Arme Strom behalten, wenn der Rechner ausfällt (Auftrag vom 2026-12-27). Schaltplan und Leiterplatte sind gezeichnet und in KiCad geprüft; **Firmware, Fertigungsdaten und Anleitungen gelten noch für A4** ([`rev-a4-layout-280x260/`](rev-a4-layout-280x260/README.md)) und folgen. A4 ist eine Überarbeitung von Revision A3 ([`rev-a3-layout-280x260/`](rev-a3-layout-280x260/README.md)); A3 und Revision A2 ([`rev-a2-layout-280x260/`](rev-a2-layout-280x260/README.md)) bleiben unverändert als Vergleichsstände.

- A4: Schaltplan und Leiterplatte seit 2026-12-23 fertig gezeichnet, Entwurf, **nicht bestellbar**. Alle Fertigungs-, Bestückungs-, Bestromungs- und Produktionsfreigaben sind `false`; maßgeblich ist `rev-a4-layout-280x260/release-status.json`. Was geändert ist: [`AENDERUNGSLISTE_A4.md`](rev-a4-layout-280x260/AENDERUNGSLISTE_A4.md); was geprüft ist: [`A4_ARBEITSPROTOKOLL.md`](rev-a4-layout-280x260/A4_ARBEITSPROTOKOLL.md).
- Firmware, Linux-Dienst, Prüfstand-Anleitung, Montageanleitung und Bedienung sind auf A4 nachgeführt (2026-12-24). **Auf einer Platine ist noch nichts gelaufen.** Einstieg für Leser: [`GESAMTUEBERSICHT.md`](rev-a4-layout-280x260/GESAMTUEBERSICHT.md).
- Externe Prüfung: Prüfkonzept für eine Fachperson und einen KI-Agenten vom 2026-12-19, mit Nachtrag für A4: [`reviews/2026-12-19-pruefkonzept-extern/`](reviews/2026-12-19-pruefkonzept-extern/README.md).
  - Prüfung durch den KI-Agenten: abgeschlossen am 2026-12-23, Ergebnis unter [`reviews/2026-12-21-externe-pruefung-ki/`](reviews/2026-12-21-externe-pruefung-ki/README.md). Wer selbst prüft (Prüfweg M), öffnet diesen Ordner erst nach Abgabe des eigenen Berichts; deshalb steht das Ergebnis hier nicht.
  - Prüfung durch eine Fachperson: noch nicht durchgeführt.
- Entwurf, Rechnung und Fehlerfälle des eigenen Schalters für Räder und Lift (A5) vom 2026-12-27: [`reviews/2026-12-27-eigener-schalter-raeder-lift/`](reviews/2026-12-27-eigener-schalter-raeder-lift/README.md).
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
| `rev-a5-layout-280x260/` | Arbeitsstand A5: KiCad-Projekt, Änderungsliste, Arbeitsprotokoll, Werkzeuge, Prüfberichte |
| `rev-a4-layout-280x260/` | Stand A4, Grundlage von A5: KiCad-Projekt, Fertigungsdaten, Gesamtübersicht, Montage, Prüfstand, Wartung, Bedienung, Werkzeuge, Prüfberichte |
| `rev-a3-layout-280x260/` | Vergleichsstand A3 (unverändert); seine Werkzeuge nutzt auch A4 |
| `rev-a2-layout-280x260/` | Vergleichsstand A2 (unverändert): KiCad-Projekt, Stückliste, Fertigungsentwurf, CAD-Nachweise |
| `rev-a/` | Schaltungsauslegung Rev A, mit Hinweisen auf die Unterschiede zu A3 und A4 (Werte von A4 stehen im Schaltplan): Schaltungsbeschreibungen, Berechnungen, Datenblätter, Prozessunterlagen, Prüferquellen. Enthält keine Leiterplatte mehr |
| `reviews/` | Prüfberichte mit Befunden, Rechenwegen, Skripten und Ergebnisdaten |
| `FIRMWARE_ANFORDERUNGEN.md` | Arbeitsdokument: was die ESP32-Firmware können muss |
| `FIRMWARE_PLATINENDATEN.md` | was die Firmware über die Platine wissen muss: Hardware-Grenzen, Anschlüsse, Messbereiche |

## Quellen der Wahrheit

In dieser Reihenfolge lesen:

1. `requirements.yaml` – verbindliche elektrische Werte und Statusklassen.
2. `reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md` – datierte Entscheidungen des Projektinhabers; sie ersetzen ältere Angaben in allen folgenden Unterlagen.
3. `ASTRA_PCB_HANDOFF.md` und `interfaces-and-layout.md` – ursprünglicher Auftrag vom 2026-09-10, in Teilen überholt.
4. `rev-a/README.md` und `rev-a/design/` – ausgearbeitete Schaltung, Bauteilwahl, Berechnungen.
5. `rev-a5-layout-280x260/README.md` – Arbeitsstand A5 und sein Status; `rev-a4-layout-280x260/README.md` – alles, was A5 nicht ändert; `rev-a3-layout-280x260/README.md` und `rev-a2-layout-280x260/README.md` – Vergleichsstände.
6. `reviews/2026-11-16-rev-a2-gegenpruefung/README.md` – offene Befunde.
7. `reviews/2026-12-06-stand-simulation-kosten/README.md` – Stand, offene Entscheidungen und Arbeitspakete für Revision A3.
8. `verification-plan.md` und `DESIGN_REVIEW_AND_BRINGUP.md` – Prüf- und Inbetriebnahmestrategie.

`REQUIREMENTS_TRACEABILITY.md`, `REV_A_ASSUMPTIONS.md` und `REV_B_VALIDATION.md` ordnen Anforderungen, Annahmen und spätere Messungen zu.

## Nächster Schritt

Die Platine A5 liegt als Entwurf vor, Firmware und Unterlagen für A4; sie werden auf A5 nachgeführt. Topologie, Netze, Schutzfunktionen und Bauteilwerte nur anhand dokumentierter Entscheidungen ändern. Vor einer Bestellung fehlen noch die Prüfung durch eine Fachperson (Ablauf und Unterlagen: `reviews/2026-12-19-pruefkonzept-extern/`), die Messungen an den Wandlern ohne Typenschild (`verification-plan.md`) die Zusagen von Fertiger und Bestücker, die erneute Abfrage aller Teile (`rev-a4-layout-280x260/manufacturing/README.md`, „Vor einer Bestellung“) und die ausdrückliche Bestellfreigabe.

## Freigabestatus

- Engineering-Prototyp: erst nach behobenen Befunden, Prüfung durch eine Fachperson und ausdrücklicher Bestellfreigabe.
- Bestromung: erst nach Schließen der Energization Gates.
- Produktion/Rev B: nicht freigegeben.
- Aktorbewegung: nicht freigegeben.
