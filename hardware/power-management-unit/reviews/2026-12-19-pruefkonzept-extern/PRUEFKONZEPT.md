# Prüfkonzept: externe Prüfung der PMU-Platine Rev A3

Stand 2026-12-19. Prüfgegenstand: PMU Rev A3, 280 × 260 mm, PCB-SHA-256 `3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952`, KiCad 10.0.9.

Dieses Konzept regelt, wie die Platine **zweimal unabhängig** geprüft wird: einmal von einer Fachperson (Prüfweg **M**, Mensch) und einmal von einem KI-Agenten (Prüfweg **K**). Beide arbeiten nach denselben Prüfbereichen und liefern ihre Ergebnisse im selben Format. Erst wenn beide Berichte vorliegen, werden sie abgeglichen.

Einstieg in die Technik: [GESAMTUEBERSICHT.md](GESAMTUEBERSICHT.md). Vorlage für den Bericht: [BERICHT_VORLAGE.md](BERICHT_VORLAGE.md). Auftrag für den KI-Agenten: [PROMPT_PRUEFAGENT.md](PROMPT_PRUEFAGENT.md).

## 0. Kurzfassung

- **Ziel:** eine belastbare, unabhängige Aussage, ob A3 als Engineering-Prototyp bestellt werden kann und was vorher zu ändern ist (Prüftor V0 bzw. D0–D7 in `DESIGN_REVIEW_AND_BRINGUP.md`).
- **Zwei Wege, ein Maßstab:** 20 Prüfbereiche (B01–B20) mit nummerierten Prüfpunkten, vier Schweregrade, ein gemeinsames Befundformat (`befunde.schema.json`).
- **Unabhängigkeit:** Phase 1 ohne Einsicht in frühere Prüfungen und ohne Einsicht in den anderen Prüfweg; Phase 2 ist der Abgleich.
- **Nicht geprüft = nicht bestanden.** Ein Prüfpunkt ohne Nachweis gilt als offen.
- **Keine Freigabe durch die Prüfung.** Prüfer empfehlen; über Bestellung und Freigaben entscheidet allein der Projektinhaber. `release-status.json` bleibt bis dahin unverändert.

## 1. Zweck, Ergebnis, Abgrenzung

### 1.1 Zweck

Die bisherigen Prüfungen (Gegenprüfung A2 vom 2026-11-16, Vorprüfung A3 vom 2026-12-07) und der größte Teil der Entwurfsarbeit stammen von KI-Agenten. Werkzeugprüfungen (ERC, DRC, Parität, Gerber-Gegenprüfung) sind fehlerfrei. Sie zeigen aber nur, dass Zeichnung, Regeln und Daten zueinander passen, nicht, dass die Schaltung richtig ausgelegt, sicher und fertigbar ist. Diese Lücke schließt die externe Prüfung:

- **Prüfweg M** bringt Erfahrung, Urteilsvermögen und Kenntnis realer Bauteile, Fertigungsprozesse und Fehlerbilder ein. Er ist die Prüfung durch eine Fachperson, die `../../README.md` vor jeder Bestellung verlangt.
- **Prüfweg K** prüft vollständig und mechanisch: jedes Netz, jeden Pin, jede Schwelle mit Toleranzen, jede Querverbindung zwischen Unterlagen, Netzliste, Platine, Stückliste und Firmware. Er ersetzt Prüfweg M **nicht**.

### 1.2 Ergebnis je Prüfweg

1. Bericht nach [BERICHT_VORLAGE.md](BERICHT_VORLAGE.md) mit Gesamturteil, Abdeckung je Prüfbereich, Befunden, Fragen und Grenzen der Prüfung.
2. Befunde maschinenlesbar als `befunde.json` nach [befunde.schema.json](befunde.schema.json), geprüft mit `werkzeuge/befunde_pruefen.py pruefen`.
3. Nachweise: Rechnungen (nachvollziehbar, möglichst als Skript oder Tabelle), Datenblattquellen mit Revision und Seite, Werkzeugausgaben.

Gesamturteil (eines von vier):

| Urteil | Bedeutung |
|---|---|
| `bestellfaehig` | Alle Pflichtbereiche geprüft; kein offener Befund der Schwere K oder H. |
| `bestellfaehig_nach_behebung` | Alle Pflichtbereiche geprüft; Befunde der Schwere H (oder M mit Platinenänderung) müssen vorher behoben oder vom Projektinhaber ausdrücklich angenommen werden. |
| `nicht_bestellfaehig` | Mindestens ein Befund der Schwere K, oder so viele H-Befunde, dass eine neue Layoutrunde mit erneuter Prüfung nötig ist. |
| `kein_urteil` | Mindestens ein Pflichtbereich wurde nicht vollständig geprüft. |

### 1.3 Nicht Gegenstand

- Physische Prüfungen, Bestromung, Messungen (folgen nach `verification-plan.md` V1–V6 und `../../rev-a3-layout-280x260/PRUEFSTAND_ANLEITUNG.md`).
- Produktionsfreigabe Rev B, Gehäuse, Kabelbaum, endgültige Not-Halt-Architektur (`REV_B_VALIDATION.md`).
- Codeprüfung der Firmware und der Linux-Dienste im Ganzen. Geprüft wird nur ihre Schnittstelle zur Hardware (B20).

## 2. Rollen

| Rolle | Aufgabe |
|---|---|
| Projektinhaber | erzeugt das Prüfpaket, benennt Prüfer, beantwortet Fragen, entscheidet über jeden Befund und über Freigaben |
| Prüfer M | Elektroingenieurin oder Elektroingenieur mit Erfahrung in Leistungselektronik bei 12–60 V und > 50 A, Batteriesystemen und Hochstrom-Leiterplatten; idealerweise mit Hot-Swap-, eFuse- und Ideal-Diode-Controllern. War am Entwurf nicht beteiligt. |
| Prüfagent K | KI-Agent in einer **neuen** Sitzung ohne den Verlauf der Entwurfsarbeit, mit Werkzeugen (Shell, Python, KiCad-CLI). Bevorzugt ein anderes Modell oder eine andere Modellfamilie als die Entwurfssitzungen. Arbeitet nur lesend auf dem Prüfpaket. |
| Abgleich | Projektinhaber, möglichst zusammen mit Prüfer M; der Abgleich kann von einem weiteren KI-Agenten vorbereitet werden (`befunde_pruefen.py vergleich`). |

## 3. Unabhängigkeit

1. **Gleicher, eingefrorener Stand.** Beide Wege prüfen dasselbe Prüfpaket (Commit und SHA-256 jeder Datei im `MANIFEST.json`). Ändert sich die Platine während der Prüfung, beginnen die betroffenen Bereiche neu.
2. **Phase 1 ohne frühere Prüfungen.** Die Gegenprüfung A2 (`reviews/2026-11-16-rev-a2-gegenpruefung/`), die Vorprüfung A3 (`reviews/2026-12-07-vorpruefung-a3/`) und die Kostenprüfungen sind nicht Teil des Phase-1-Pakets. Sie kommen erst in Phase 2.
3. **Kein Austausch zwischen M und K** vor Abgabe beider Berichte. Der Projektinhaber gibt keinen Zwischenstand weiter.
4. **Fragen** an den Projektinhaber werden in einer gemeinsamen Fragenliste geführt. Die Antworten gehen an beide Wege, auch wenn nur einer gefragt hat. Antworten sind Auskünfte, keine Bewertungen.
5. **Entwurfsunterlagen sind Behauptungen, keine Nachweise.** Aussagen wie „geprüft“, „erledigt“ oder „0 Fehler“ in Arbeitsprotokoll, Änderungsliste oder Berichten sind gegen Primärdaten (Netzliste, Platinendatei, Datenblatt) nachzuprüfen.
6. **Bewusste Entscheidungen** (Abschnitt 7 und `GESAMTUEBERSICHT.md`, Abschnitt 8) sind bekannt zu geben, nicht zu verschweigen. Prüfer bewerten sie trotzdem und kennzeichnen einen Widerspruch mit der Art `widerspruch_entscheidung`.

## 4. Prüfgegenstand und Unterlagen

### 4.1 Prüfpaket

Das Paket erzeugt der Projektinhaber mit:

```bash
python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/pruefpaket.py --ausgabe <ordner-ausserhalb-des-repositorys>
```

Ergebnis: zwei Zip-Dateien mit unveränderten Repository-Pfaden und je einem `MANIFEST.json` (Commit, Datum, SHA-256 und Größe jeder Datei, PCB-Hash, erwartete KiCad-Version). Nur von Git verfolgte Dateien werden aufgenommen; Caches, lokale Einstellungen und Benutzerpfade nicht. Das Skript bricht ab, wenn der PCB-Hash nicht dem Stand in `release-status.json` entspricht oder aufgenommene Dateien ungespeicherte Änderungen haben.

- **Phase 1** (`…_Phase1_…zip`): alles, was zur Prüfung gebraucht wird (Liste 4.2).
- **Phase 2** (`…_Phase2_Abgleich_…zip`): frühere Prüfungen (Liste 4.3). Erst nach Abgabe des eigenen Berichts übergeben bzw. öffnen.

Prüfer ohne Git-Zugang arbeiten nur mit den Zip-Dateien. Der KI-Agent arbeitet ebenfalls auf dem entpackten Phase-1-Paket in einem leeren Ordner, nicht im vollständigen Repository.

### 4.2 Unterlagen in Phase 1

| Unterlage | Pfad (ab Repository-Wurzel) | Rolle |
|---|---|---|
| Prüfkonzept, Vorlage, Schema, Werkzeuge | `hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/` | Auftrag |
| Gesamtübersicht | dito, `GESAMTUEBERSICHT.md` | Einstieg |
| Anforderungen | `hardware/power-management-unit/requirements.yaml` | Soll-Werte, Statusklassen |
| Ursprünglicher Auftrag, Topologie | `…/ASTRA_PCB_HANDOFF.md`, `…/interfaces-and-layout.md` | Soll-Verhalten |
| Zuordnung, Annahmen, Rev-B-Liste | `…/REQUIREMENTS_TRACEABILITY.md`, `…/REV_A_ASSUMPTIONS.md`, `…/REV_B_VALIDATION.md` | Soll und Lücken |
| Prüf- und Inbetriebnahmestrategie | `…/verification-plan.md`, `…/DESIGN_REVIEW_AND_BRINGUP.md` | Prüftore |
| Firmware-Anforderungen | `…/FIRMWARE_ANFORDERUNGEN.md` | Pins, Zeiten, Software-Schwellen |
| Schaltungsauslegung, Rechnungen, Datenblätter | `…/rev-a/` (`design/`, `evidence/`, `manufacturing/`, `scripts/`), ohne die drei älteren Prüfdokumente aus Abschnitt 4.3 | Entwurfsnachweise |
| KiCad-Projekt A3 | `…/rev-a3-layout-280x260/kicad/` | **Primärdaten** |
| Stromlaufplan (lesbar, 13 Seiten; KiCad-Export, 17 Blätter) | `…/rev-a3-layout-280x260/stromlaufplan/` | Lesehilfe |
| Fertigungsdaten (Entwurf), Stücklisten, Positionen, Fertigerangaben | `…/rev-a3-layout-280x260/manufacturing/` | Primärdaten Fertigung |
| Mechanik, Rechennachweise, Prüfberichte | `…/rev-a3-layout-280x260/mechanik/`, `nachweise/`, `reports/` | Entwurfsnachweise |
| Werkzeuge des Entwurfs | `…/rev-a3-layout-280x260/werkzeuge/` | Wiederholung (Abschnitt 9) |
| Arbeitsprotokoll, Status, Prüfstand-Anleitung | `…/rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md`, `release-status.json`, `PRUEFSTAND_ANLEITUNG.md` | Entwurfsgeschichte |
| Entscheidungen, Änderungsauftrag, Wertvorschläge, Simulation | `…/reviews/2026-12-06-stand-simulation-kosten/` (`ENTSCHEIDUNGEN.md`, `AENDERUNGSLISTE_A3.md`, `WERTVORSCHLAEGE.md`, `SIMULATION.md`, `daten/`, `werkzeuge/`) | Entscheidungen und deren Begründung |
| Architekturentscheidungen | `docs/decisions/2026-09-10-battery-monitor-and-power-architecture.md`, `2026-12-06-pmu-software-first-protection.md`, `2026-12-19-pmu-linux-integration.md` | Grundsätze |
| Firmware und Verträge (nur für B20) | `firmware/pmu-esp32/`, `contracts/hardware/pmu-*.md`, `contracts/hardware/pmu-parameters.yaml`, `contracts/hardware/pmu-events.yaml`, `contracts/hardware/customer-power-on.md`, `contracts/ros/`, `src/homemy_pmu_service/`, `tools/contracts/` | Schnittstelle |

Datenblätter: Ein Teil liegt unter `rev-a/evidence/`. Prüfer beschaffen jedes für ihre Aussage nötige Datenblatt selbst beim Hersteller in der aktuellen Fassung und nennen Dokumentnummer, Revision und Seite. Weicht die Fassung von der im Paket ab, ist das ein Hinweis wert.

### 4.3 Unterlagen in Phase 2

- `hardware/power-management-unit/reviews/2026-11-16-rev-a2-gegenpruefung/` (Befunde GP-01 bis GP-25, `findings.json`)
- `hardware/power-management-unit/reviews/2026-12-07-vorpruefung-a3/` (acht Teilprüfungen)
- drei ältere Prüfdokumente zu Rev A (2026-09-10): `hardware/power-management-unit/rev-a/evidence/power/INDEPENDENT_REVIEW.md`, `rev-a/design/CIRCUIT_CROSS_REVIEW.md`, `rev-a/design/CRITICAL_ROUTING_REVIEW.md`
- `hardware/power-management-unit/reviews/2026-12-06-stand-simulation-kosten/README.md`, `KOSTEN_PCBWAY.md`; `reviews/2026-12-11-kosten-a3/`, `reviews/2026-12-16-angaben-a1-a2-a4/`
- der Bericht des jeweils anderen Prüfwegs

### 4.4 Werkzeuge

| Werkzeug | Zweck | Pflicht |
|---|---|---|
| KiCad 10.0.9 mit `kicad-cli` (Python-Modul `pcbnew` für einige Skripte) | Schaltplan, Platine, ERC/DRC, Netzliste | ja (K), empfohlen (M) |
| Python 3.12 mit numpy und scipy | Skripte unter `werkzeuge/`, eigene Rechnungen | ja (K) |
| gerbv oder anderer Gerber-Betrachter | Fertigungsdaten | empfohlen |
| SPICE (ngspice, LTspice, TINA o. Ä.) | Einschalt-, Abschalt- und Zeitglied-Fälle | empfohlen |
| PDF-Betrachter | lesbarer Stromlaufplan | ja (M) |

Andere KiCad-Versionen können Dateien umschreiben oder abweichende DRC-Ergebnisse liefern. Abweichende Version im Bericht nennen.

## 5. Ablauf

| Phase | Inhalt | Wer | Ergebnis |
|---|---|---|---|
| P0 Vorbereitung | Paket erzeugen, Hashes notieren, Prüfer benennen, Fragenliste anlegen, Termine | Projektinhaber | Phase-1-Paket, Fragenliste |
| P1 Einarbeitung | Gesamtübersicht, Anforderungen, Stromlaufplan lesen; Werkzeuge einrichten; Hash prüfen | M und K getrennt | eigener Prüfplan (Reihenfolge, Tiefe je Bereich) |
| P2 Prüfung | Prüfbereiche B01–B20 nach Abschnitt 6, Pflichtbereiche nach Abschnitt 8 | M und K getrennt | Befunde, Nachweise |
| P3 Bericht | Bericht nach Vorlage, `befunde.json` validieren, abgeben | M und K getrennt | zwei Berichte |
| P4 Abgleich | Phase-2-Unterlagen öffnen; M ↔ K vergleichen; Status der früheren Befunde an A3 bestimmen (Abschnitt 10) | Projektinhaber mit Prüfer M | gemeinsame Befundliste |
| P5 Entscheidung | jeder Befund: beheben, annehmen, auf Rev B schieben oder begründet ablehnen | Projektinhaber | Entscheidungsliste |
| P6 Nachprüfung | Änderungen prüfen (Delta-Prüfung der betroffenen Bereiche), Werkzeugprüfungen wiederholen | Prüfer M oder K | Nachprüfbericht |

Danach kann der Projektinhaber das Bestellprotokoll (D7) führen. Die Freigaben setzt nur er.

Richtwerte für den Aufwand:

- Prüfweg M: Einarbeitung 0,5–1 Tag, Pflichtbereiche 3–5 Tage, Bericht 0,5–1 Tag; zusammen etwa 4–7 Personentage.
- Prüfweg K: eine bis drei lange Sitzungen. Hinzu kommt die Zeit des Projektinhabers, Fragen zu beantworten und den Bericht zu lesen.
- Abgleich und Entscheidung: etwa 1 Tag.

## 6. Bewertung

### 6.1 Ergebnis je Prüfpunkt

| Ergebnis | Bedeutung |
|---|---|
| `bestanden` | geprüft, kein Befund; der Nachweis ist genannt (Rechnung, Fundstelle, Werkzeugausgabe) |
| `befund` | geprüft, mindestens ein Befund |
| `nicht_pruefbar` | Unterlage oder Angabe fehlt (z. B. kein Datenblatt, Wandler ohne Daten); die fehlende Unterlage wird genannt |
| `nicht_geprueft` | aus Zeit-, Werkzeug- oder Budgetgründen nicht geprüft; der Grund wird genannt |

`nicht_pruefbar` und `nicht_geprueft` gelten **nicht** als bestanden.

### 6.2 Schweregrade

| Grad | Kriterium | Folge |
|---|---|---|
| **K** kritisch | Gefahr für Personen, Brand, Zerstörung von Akku oder Platine im bestimmungsgemäßen Prototypbetrieb; oder die Platine kann grundsätzlich nicht funktionieren (z. B. falsche Pinbelegung eines Leistungsbauteils, Schutzfunktion wirkungslos) | nicht bestellen |
| **H** hoch | Schutzfunktion unzuverlässig oder nur in Toleranzfällen wirksam; gesperrte Anforderung (LOCKED) verletzt; Fertigung wahrscheinlich fehlerhaft; Nacharbeit an der fertigen Platine nötig | vor der Bestellung beheben oder vom Projektinhaber ausdrücklich annehmen |
| **M** mittel | Reserve zu knapp; Toleranz- oder Fehlerfall nicht abgedeckt; Prüfbarkeit eingeschränkt; lösbar durch Bestückung, Firmware, Messung oder Montage | vor der Bestromung klären |
| **N** niedrig | Verbesserung, Rev B | aufnehmen |
| **I** Hinweis | Unklarheit, Widerspruch in Unterlagen, Frage | beantworten |

### 6.3 Weitere Angaben je Befund

- **Sicherheit:** `sicher` (nachgerechnet oder in Primärdaten belegt), `wahrscheinlich` (starke Indizien), `verdacht` (zu klären; mit der Prüfung, die es klären würde).
- **Art:** `neu`, `widerspruch_entscheidung` (der Punkt ist bewusst entschieden, der Prüfer hält die Entscheidung für falsch), `bekannt_offen` (in den Unterlagen als offen genannt, der Prüfer bewertet ihn).
- **Ort:** Referenzbezeichner und Pin, Netzname, Lage und Koordinate in mm (KiCad-Koordinaten), Datei und Abschnitt. Ein Befund ohne Ort ist nur als Hinweis zulässig.
- **Nachweis:** wie der Prüfer zu dem Befund kommt, so dass ein Dritter es nachvollziehen kann.
- **Empfehlung:** was zu tun ist; ohne Zwang zu einer bestimmten Lösung.

## 7. Bekannte und bewusst entschiedene Punkte

Diese Punkte sind dem Projektinhaber bekannt und entschieden. Sie stehen hier, damit sie nicht als „übersehen“ gemeldet werden, und damit Prüfer sie gezielt bewerten. Ausführlich: `GESAMTUEBERSICHT.md`, Abschnitt 8, und `reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`.

- Keine Kupferschienen (E1); Erwärmung an RSH1 geschätzt 110 °C bei 50 A dauernd, eingebaut, 40 °C Umgebung; Basismaterial Tg 130.
- Keine Sicherung je Abgang (E3, gesperrte Anforderungen TOP-005, MOT-005, LIFT-002); 20-A-Lift-Wandler schützt J8 und 1,0 mm² nicht.
- Keine Vorladeschaltung (TOP-004, LOCKED).
- Not-Halt einkanalig an J22 auf das Freigabe-Latch (E4c); Arme ohne Bremsen (E4a); defekter Motion-Schalter nur von der Firmware erkannt (E4b).
- 5-V-Rückführung J11 ohne Überspannungsschutz, galvanisch getrennter Wandler Pflicht (E5).
- Akkuanschluss nicht verpolungsfest (E6).
- Kein Schutzlack (E8).
- Messleitung Q11 unverändert (A3-36), Klemmdiode D415 unverändert.
- Chopper-Steuerung nur aus dem Motion-Bus versorgt (Nachtrag 2026-12-19 zu FW-74).
- Firmware-Grenzen im Betrieb änderbar; Antriebsfreigabe durch Robotersoftware und Service-Seite jederzeit.

## 8. Prüfbereiche und Prüfpunkte

Jeder Prüfpunkt hat eine feste Kennung (`B04.3`). Berichte nennen zu jedem Prüfpunkt eines geprüften Bereichs das Ergebnis nach 6.1. Der **Mindestnachweis** je Bereich ist das, was im Bericht mindestens stehen muss, damit der Bereich als geprüft gilt.

Hinweise zur Methode stehen je Bereich unter „M“ (Mensch) und „K“ (KI-Agent). Beide dürfen die Methode des anderen nutzen.

### Prüfmatrix

`P` = Pflicht, `E` = empfohlen, `O` = optional.

| Bereich | Thema | M | K |
|---|---|---|---|
| B01 | Unterlagen und Konsistenz | E | P |
| B02 | Topologie und gesperrte Anforderungen | P | P |
| B03 | Bauteile, Footprints, Pinbelegung | P | P |
| B04 | Hauptschalter und Leistungspfad | P | P |
| B05 | Motion-Gate | P | P |
| B06 | Schutzkoordination | P | P |
| B07 | Always-on, Start, Selbsthaltung, Latches, Watchdog | P | P |
| B08 | Motion-Freigabe und Not-Halt-Schleife | P | P |
| B09 | eFuses PC und 5 V, 5-V-Rückführung | P | P |
| B10 | Bremschopper | P | P |
| B11 | Messkette | E | P |
| B12 | ESP32, CAN, LED, Service-Zugang | E | P |
| B13 | Masse, Sternpunkt, Rückströme | P | P |
| B14 | Strombelastbarkeit und Wärme im Layout | P | P |
| B15 | Abstände und Isolation | P | P |
| B16 | Transienten, EMV, ESD | P | E |
| B17 | Fertigung und Bestückung | P | P |
| B18 | Mechanik | E | E |
| B19 | Prüfbarkeit und Inbetriebnahme | E | P |
| B20 | Firmware-Hardware-Schnittstelle | O | P |

### B01 Unterlagen und Konsistenz (D0)

Ziel: Alle Unterlagen beschreiben denselben Stand, und die Werte in den Unterlagen sind die Werte auf der Platine.

- **B01.1** Alle Schaltplanblätter, Kupfer- und Druckbeschriftung der Platine, Fertigungsdaten und Stücklisten tragen Rev A3; der PCB-Hash im Paket entspricht `release-status.json`.
- **B01.2** Jede Anforderung in `requirements.yaml` mit Status `LOCKED`, `REV_A_DESIGN` oder `PROVISIONAL` ist einer Stelle im Schaltplan, einem Bauteil, einer Rechnung, einer dokumentierten Annahme oder einer Rev-B-Messung zugeordnet (`REQUIREMENTS_TRACEABILITY.md`). M: Stichprobe der LOCKED-Punkte; K: vollständig.
- **B01.3** Stückliste ↔ Schaltplan ↔ Platine: Wert, Footprint, Teilenummer und Bestückkennzeichen stimmen bei jedem Bauteil; als unbestückt markierte Teile sind beabsichtigt und in den Fertigungsdaten richtig ausgewiesen.
- **B01.4** Die Werte der Änderungsliste A3 (A3-01 bis A3-22) und der Auslegungsunterlagen (`rev-a/design/POWER_STAGE.md`, `WAKE_IO.md`) entsprechen Schaltplan und Stückliste (z. B. R22, R64, C6, C10, R43/R53, R46/R56, R259, C400/R400).
- **B01.5** Die Pinbelegung in `FIRMWARE_ANFORDERUNGEN.md` entspricht der Netzliste (Pin, Netz, Richtung, aktiver Pegel).
- **B01.6** Widersprüche zwischen Unterlagen (z. B. Rev-A- oder A2-Texte, die nicht mehr gelten) sind aufgelistet.

Mindestnachweis: Tabelle der geprüften Werte mit Fundstelle in beiden Quellen; Liste der Widersprüche.

M: Stichproben an den sicherheitsrelevanten Werten. K: Netzliste und Stückliste mit `kicad-cli` exportieren und maschinell abgleichen.

### B02 Topologie und gesperrte Anforderungen (D1)

Ziel: Der Energiepfad entspricht der gesperrten Topologie, und der Grundzustand ist sicher.

- **B02.1** Positivpfad J1 → RSH1 → Q1–Q6 → `SYS_BUS_P` in der Netzliste nachverfolgt; keine Umgehung über Bauteile, Netzbrücken, Messpunkte oder Vias.
- **B02.2** Abzweige vom Systembus: genau PC-eFuse U3, 5-V-eFuse U4 und Motion-Gate; dazu alle Kleinverbraucher vor und hinter dem Hauptschalter mit ihrem Strom (Ruhestrom im Aus-Zustand).
- **B02.3** Abzweige vom Motion-Bus: J3/J5 (Arme, passiv), J7 (Fahrantrieb), J8 (Lift-Wandler), Bremschopper; keine eFuse und kein Shunt je Arm (MOT-005).
- **B02.4** Rückleiter: J2 → Sternpunkt; Arm-Rückleiter J4/J6; `LOGIC_GND`, `CHOP_GND` und CAN-Masse nur an den vorgesehenen Stellen mit `BATT_N` verbunden (NT9, NT10, D411–D414, R419).
- **B02.5** Grundzustand ohne Firmware: Motion-Gate aus; J22 offen, kurzgeschlossen oder stromlos ⇒ Motion aus (CTRL-005).
- **B02.6** Bremschopper liegt hinter dem Motion-Gate auf der Motorseite, arbeitet ohne Firmware und hat eine eigene Versorgung (CHOP-001).
- **B02.7** Keine Vorladeschaltung, einzige Schmelzsicherung extern (TOP-004, TOP-005): Folgen für Einschaltstrom und Kabelschutz sind in B04/B14 bewertet.

Mindestnachweis: Pfadliste je Zweig mit Netznamen und Referenzbezeichnern.

### B03 Bauteile, Footprints, Pinbelegung (D2)

Ziel: Jedes Bauteil passt elektrisch und mechanisch genau zu seinem Footprint und seiner Belastung.

- **B03.1** Pinbelegung Symbol ↔ Footprint ↔ Herstellerzeichnung (mit Gehäuse-Suffix der Teilenummer) für alle ICs, MOSFETs, Shunts, TVS- und Schottky-Dioden, Optokoppler und Stecker. Vorrang: U1 LM74930QRGERQ1, U2 TPS48110AQDGXRQ1, U3/U4 TPS26631RGER, U11 INA228AIDGSR, U13 TCAN1042HGVDRQ1, U15 LT3014BIS5, U16 LTC2954ITS8-1, U21 LTC6993IS6-1, U30 TPS7A4001DGNR, U31 REF5025IDR, U32 LM339BIPWR, U33 UCC27511DBVR, U34/U35/U400 VOS618A-3T, U36 TPS3808G01DBVR, U51 TPS3431SDRBR, U401 TPS22943DCKR, Q1–Q6 PSMN1R0-100ASFJ, Q7–Q10 PSMN1R4-100ASEJ, Q40 IPT015N10N5, RSH1/RSH2 CSS4J-4026R-L500F, D1/D2 PTVS1-043C-H, J1–J6 Würth 7461103.
- **B03.2** Freiliegende Pads und Kühlfahnen: richtig angeschlossen oder bewusst frei (laut Datenblatt), Vias darin verschlossen oder gefüllt, wo nötig.
- **B03.3** Absolute Grenzwerte jedes Bauteils gegen die höchste Spannung seines Netzes im Fehlerfall (42,0 V voll, Ladegerät-Toleranz, Überschwinger beim Anstecken, Chopper-Bereich bis 46 V und darüber, TVS-Klemmspannung).
- **B03.4** Kondensatoren: Nennspannung und Gleichspannungs-Kapazitätsverlust (X5R/X7R), Leckstrom wo zeitbestimmend (z. B. C6 47 µF/6,3 V an `MAIN_UVLO`, C10, C400), Elkos C312/C313 (Spannung, Rippelstrom, Polarität).
- **B03.5** Widerstände: Verlustleistung und Spannungsfestigkeit (Teiler an 42 V, Gate- und Pulswiderstände), Toleranz und Temperaturkoeffizient wo schwellenbestimmend.
- **B03.6** Polarität und Pin-1-Kennzeichnung im Bestückungsdruck, in der Positionsdatei und im Footprint stimmen überein.
- **B03.7** Teilenummern eindeutig (Temperaturklasse, Gehäuse, Verpackung); keine Verwechslungsgefahr ähnlicher Typen (z. B. TPS3839K33/G33, LTC2954-1/-2).

Mindestnachweis: Tabelle Bauteil | Dokument (Hersteller, Nummer, Revision, Seite) | geprüft was | Ergebnis.

M: Herstellerzeichnungen gegen die Footprints im KiCad-Footprint-Editor. K: Pad-Anzahl, Pad-Nummern und Netz je Pad aus der Platinendatei gegen die im Datenblatt gelesene Pinbelegung; Spannungsliste je Netz aus der Topologie ableiten und gegen die Grenzwerte halten.

### B04 Hauptschalter und Leistungspfad

Ziel: Der Hauptschalter schaltet sicher ein und aus, trägt den Dauerstrom und schützt in allen Toleranzfällen.

- **B04.1** Einschalten ohne Vorladung: Einschaltstrom in die direkt geschaltete Kapazität am Systembus (eigene Kapazität plus Wandlereingänge, soweit sie nicht hinter eFuse-Rampen liegen); Energie und SOA von Q1–Q6 bei der vom LM74930 erzeugten Rampe, bei 25 °C und heiß.
- **B04.2** Abschalten bei Kurzschluss (120 A und darüber, bis zur Grenze der Quelle): Reaktionszeit, Stromanstieg mit Kabelinduktivität, Überspannung an Drain und Source, Klemmung durch D1/D2, Avalanche-Belastung.
- **B04.3** Dauerbetrieb 50 A und Spitze 150 A für 1–3 s: RDS(on) heiß (Ziel ≤ 2,5 mΩ je Bank, MAIN-002), Verlust, Temperatur, transiente Wärmeimpedanz; Stromaufteilung auf drei parallele FETs je Bank (Layout-Symmetrie, Gate-Widerstände).
- **B04.4** Überstromschwelle 80 A nach 0,5 s und Kurzschluss 120 A (MAIN-003) mit allen Toleranzen (R22 14,7 kΩ, R64 301 Ω, Shunt, Komparator-Offset, Temperatur).
- **B04.5** Unterspannung 29,0 V (28,0–30,4 V) mit Filter C6 (rund 0,5 s) und Überspannung 44–45 V: Toleranzen, Einfluss von Leckströmen (hochohmiger Teiler, 47-µF-X5R), Abstand zu 42,0 V Vollladung und zum Ladeschluss.
- **B04.6** Rückstromsperre (BAT-003): Verhalten bei Rückspeisung aus dem Motion-Bus, bei angeschlossenem Ladegerät, beim Abklemmen des Akkus im Betrieb.
- **B04.7** Anstecken des Akkus (Hot-Plug): Überschwinger durch Kabelinduktivität und Eingangskapazität, Belastung von D1/D2, Funkenbildung, Verhalten der Always-on-Versorgung.
- **B04.8** Fehlerlatch: nach Abschaltung durch Fehler kein Wiederanlauf ohne neuen Tastendruck (MAIN-001); kein Wiederanlauf nach Akkuwechsel.
- **B04.9** Gate-Ansteuerung: Ladungspumpe und Gate-Treiber des LM74930 für sechs FETs (Gate-Ladung, Einschaltzeit, Leckströme heiß), Gate-Source-Schutz.
- **B04.10** Gemeinsame Nutzung von RSH1 durch LM74930 und INA228 (MON-004): Gleichtaktbereich, Filter, Polarität, gegenseitige Beeinflussung, Unabhängigkeit der Schutzfunktion bei einem Fehler im Messkreis.

Mindestnachweis: Rechnungen mit Formeln, Eingangswerten und Datenblattquellen zu B04.1–B04.5; SOA-Punkte in die Kurven eingetragen oder tabelliert.

M: Bewertung der SOA- und Abschaltfälle mit Erfahrung zu realen Kabelinduktivitäten. K: Rechnung je Fall mit Minimum/Typisch/Maximum; wo eine Simulation nötig wäre und nicht möglich ist, `nicht_geprueft` mit Begründung.

### B05 Motion-Gate

Ziel: Das Motion-Gate schaltet die Antriebe sicher zu und ab und löst vor dem Hauptschalter aus.

- **B05.1** Einschaltrampe (C400/R400 und die A3-Ergänzungen an U2) und Energie in Q7–Q10 beim Laden der Kapazität am Motion-Bus, einschließlich angenommener Eingangskapazität der Antriebe; SOA im Linearbetrieb (PSMN1R4-100ASEJ) bei 25 °C und heiß.
- **B05.2** Überstrom 60 A mit Verzögerung 0,12–0,23 s (C10 10 µF ±5 %, Timerstrom und Schwellen von U2 mit Toleranz) und Kurzschluss 100 A (MOT-004); Selektivität zum Hauptschalter in allen Toleranzfällen.
- **B05.3** Abschalten unter Last mit induktiver Last (Motorleitungen): Spannung am Motion-Bus, negative Spannung am Source, Gate-Source-Klemmung D415, Avalanche.
- **B05.4** Rückspeisung bei offenem Gate (Antriebe drehen von außen oder bremsen): Wohin fließt die Energie, was begrenzt die Spannung, sperren Q9/Q10 zum Systembus?
- **B05.5** Übertemperatur über Q11 (Diode an U2): Lage, Kopplung an Q7–Q10, Schwelle; A3-36 ist entschieden.
- **B05.6** IMON-Ausgang: Skalierung am ADC (11,25 mV/A ohne Last, 10,465 mV/A mit R258), Bereich, Filterung, Genauigkeit.
- **B05.7** Entladung des Motion-Busses nach dem Abschalten (Entladewiderstand R415 unbestückt): Restspannung über der Zeit und Folgen für die Erkennung eines defekten Schalters (E4b) und für Arbeiten an den Antrieben.
- **B05.8** Fehlerfall Q7/Q8 durchlegiert, Q9/Q10 offen oder kurz: Wirkung auf alle Stopppfade.

Mindestnachweis: Rechnungen zu B05.1–B05.3 mit Quellen; Zeitvergleich Motion ↔ Hauptschalter mit Toleranzen.

### B06 Schutzkoordination

Ziel: Alle Schutzstufen greifen in der beabsichtigten Reihenfolge, auch an den Toleranzgrenzen.

- **B06.1** Tabelle aller Hardware-Schwellen mit Minimum, typisch und Maximum, jeweils aus Teiler, Referenz, Komparator-Offset, Hysterese und Temperatur berechnet: Haupt-Unterspannung, Motion-Latch-Unterspannung (U5, 29,3 V), Haupt-Überspannung, Haupt-Überstrom und -Kurzschluss, Motion-Überstrom und -Kurzschluss, Chopper ein/aus, Chopper-Motion-Abschaltung 46 V, eFuse-Überspannung 49,44 V und eFuse-Freigabe 31,4 V.
- **B06.2** Reihenfolge Strom: Firmware (45 A Warnung, 50 A Stopp nach 2 s) → Motion-Gate → Hauptschalter → 60-A-Sicherung → BMS (150 A für 1–3 s). Zeit-Strom-Darstellung; fehlende Kennlinien (Sicherung, BMS) als Annahme kennzeichnen.
- **B06.3** Spannungsfenster oben: 42,0 V Vollladung (plus Ladegerät-Toleranz) < Chopper aus 42,4 V < Chopper ein 43,0 V < Firmware-Stopp 45 V < Motion aus 46 V; Abstand zur Haupt-Überspannung 44–45 V und zur eFuse-Überspannung. Überlappen Toleranzbänder?
- **B06.4** Spannungsfenster unten: Firmware-Stufen 33,5/33,0/31,5 V, schneller Einbruch 31,0 V in 20 ms → Motion-Latch 29,3 V → Hauptschalter 29,0 V → BMS 27,5 V, auch bei Spannungseinbruch unter Spitzenstrom (Innenwiderstand der Quelle als Annahme).
- **B06.5** Gleichzeitige Fehler: Kurzschluss am Motion-Bus, am Lift-Wandler, am PC-Abgang; welche Stufe löst zuerst aus; gibt es Fälle, in denen der Hauptschalter vor dem Motion-Gate abschaltet (Rechner hart aus)?
- **B06.6** Schutz bei Firmware-Fehler: Hängt die Firmware oder sind Parameter falsch gesetzt (die Grenzen sind im Betrieb änderbar), bleibt die Hardware vollständig wirksam? Erlauben die Parametergrenzen in `contracts/hardware/pmu-parameters.yaml` Werte, bei denen die Hardware vor der Software auslöst, und ist das akzeptabel?

Mindestnachweis: Schwellentabelle mit Rechenweg; Koordinationsdarstellung Strom und Spannung.

### B07 Always-on, Start, Selbsthaltung, Latches, Watchdog (D3)

Ziel: Die Steuerlogik hat in jedem Zustand einen definierten, sicheren Ausgang und startet nie von selbst.

- **B07.1** Always-on-Versorgung (U15) und Ruhestrom im Aus-Zustand; Zeit bis zur BMS-Abschaltung des vollen und des fast leeren Akkus.
- **B07.2** Startablauf: Entprellung (rund 174 ms), Startfenster 4,80–5,27 s, Selbsthaltung spätestens 4,7 s; reicht das Fenster für Boot des ESP32 einschließlich Bootloader-Prüfung des Abbilds?
- **B07.3** Taster beim Anstecken des Akkus gedrückt: kein Start bis zum Loslassen und erneuten Drücken.
- **B07.4** Kurzer Druck im Betrieb = Bitte an die Firmware; langer Druck 4,1–9,5 s = Abschaltung ohne Firmware, auch wenn `ESP_MAIN_HOLD` hängt.
- **B07.5** Hauptfehler-Latch: Startmaske (rund 1–5,5 ms), Setzen, Rücksetzen nur durch neuen Tastendruck.
- **B07.6** Einbruch der 3,3-V-Versorgung nach dem Start (`SW_RESET_N`) setzt das Hauptlatch; kein Neustart aus dem verbliebenen Startfenster.
- **B07.7** Watchdog TPS3431 (1,36–1,84 s): Startverhalten, Verhalten bei hängendem Ausgang (dauernd high oder low), Löschen des Motion-Latch.
- **B07.8** Zustand jedes Steuer- und Freigabesignals, wenn 3,3 V fehlt, der ESP32 im Reset ist, bootet (Pins im Grundzustand, Strapping, kurze Pegel beim Start an IO11–IO14) oder keine Firmware hat.
- **B07.9** Keine Rückspeisung zwischen Domänen: Always-on ↔ 3,3 V, ESP32 stromlos ↔ Service-UART J21 (über U65), I²C J23, CAN-Baustein, LED-Treiber; Eingangsschutz- und Ioff-Eigenschaften der Logikbausteine.
- **B07.10** Flipflops U18, U23, U27, U55 und die Zeitglieder: langsame Flanken an RC-Gliedern, Schmitt-Trigger, Setz-/Rücksetz-Vorrang, Verhalten beim Hochlaufen der Versorgung (Einschalt-Grundzustand).

Mindestnachweis: Zustandstabelle je Latch (setzt, löscht, Grundzustand beim Hochlauf) und Zeitrechnungen mit Toleranz; Abgleich mit der Tabelle „Button and fault acceptance“ in `DESIGN_REVIEW_AND_BRINGUP.md`.

### B08 Motion-Freigabe und Not-Halt-Schleife J22

Ziel: Die Antriebe laufen nur bei geschlossener Schleife, bedientem Watchdog und ausdrücklicher Freigabe.

- **B08.1** J22 offen, Kabel gerissen, Kurzschluss nach Masse, Kurzschluss nach 3,3 V, Fremdspannung: Antriebe aus, kein Schaden, 3,3 V bricht nicht ein (Schutzwiderstand, Kontaktstrom einige mA, ESD-Dioden; A3-12).
- **B08.2** Nach Schließen von J22 keine Freigabe ohne neue Reset-Flanke und Anforderung (IO11/IO12).
- **B08.3** Rücklesen `MOTION_PERMIT_SENSE` (IO47, 1 kΩ) und `MOTION_ARMED_SENSE` (IO42): Pegel, Polarität, Schutz.
- **B08.4** Alle Löschpfade des Freigabe-Latch U27 in der Netzliste nachverfolgt: ESP-Reset (`ESP_CHIP_EN`), Watchdog (`ESP_WDO_N`), J22, Unterspannung U5, Chopper-Fehler, Motion-Fehler.
- **B08.5** Einkanaligkeit (E4c) und Eignung für beaufsichtigte Aktortests (Prüftor E2) bewerten.
- **B08.6** Die Freigabe durch Software ist jederzeit erlaubt (Entscheidung 2026-12-19): Kann Software die Hardware-Kette umgehen (z. B. Latch setzen, während J22 offen ist)?

Mindestnachweis: Signalpfad J22 → U27 → U2 mit allen Bauteilen; Fehlerfalltabelle zu B08.1.

### B09 eFuses PC und 5 V, 5-V-Rückführung

- **B09.1** Strombegrenzung von U3/U4 gegen PC-Bedarf (rund 3 A bei schwachem Akku, PC-003), 5-V-Wandler-Eingang und Leitungen (0,75 mm²).
- **B09.2** Überspannung 49,44 V (R43/R53 402 kΩ) und Freigabe 31,4 V (R46/R56 82 kΩ) mit Toleranzen; Wechselwirkung mit Motion-Abschaltung und Chopper.
- **B09.3** Latch-off-Verhalten und Fehlermeldung (PC: IO15). Was geschieht, wenn die 5-V-eFuse abschaltet (Logik stromlos, Selbsthaltung fällt)? Ist das beabsichtigt und sicher?
- **B09.4** Einschaltrampe (dV/dt) gegen die unbekannte Eingangskapazität der Wandler; Verhalten bei sehr großer Kapazität.
- **B09.5** Negative Spannungen an den Ausgängen (D405/D406) und am Systembus (D404) bei Kabelinduktivität.
- **B09.6** 5-V-Rückführung J11 ohne Überspannungsschutz (E5): Folgen von Fremdspannung, Verpolung, Steckerverwechslung; Kodierung J11 gegen J7–J10, J12, J14, J15.
- **B09.7** LED-Leiste bis 5 A über J11 → J18: Kupfer, Pufferkondensator (mindestens 1000 µF, mindestens 10 V; LOGIC-003), Einschaltstrom, Masseführung.

### B10 Bremschopper

- **B10.1** Schwellen 42,4/43,0 V (REF5025 U31, LM339B U32, Teiler, Hysterese) mit Toleranzen gegen 42,0 V Vollladung; Motion-Abschaltung 46 V.
- **B10.2** Qualifikation der Referenz (TPS3808 U36, 12–28 ms) nach Zuschalten des Motion-Busses: Ist der Chopper in diesem Fenster wirkungslos, und kann in diesem Fenster Rückspeisung auftreten?
- **B10.3** Leistungsteil Q40 IPT015N10N5 mit Treiber UCC27511 U33: Schaltfrequenz im hysteretischen Betrieb (abhängig von Kapazität und ESR am Motion-Bus), SOA, Avalanche, Freilauf über D63 bei Leitungsinduktivität zur Widerstandsbank, Gate-Schleife.
- **B10.4** Energie und Leistung: Bremsfall 8,6 A, Bank 2 × 8,2 Ω = 4,1 Ω (10,5 A und 451 W bei 43 V), Pulsenergie ≥ 500 J (CHOP-002); Stecker J12 und Leitung 1,5 mm² mit externer 15-A-Sicherung (offen) gegen Pulslast.
- **B10.5** Versorgung U30 (TPS7A4001) nur aus dem Motion-Bus: Verhalten bei offenem Gate und gleichzeitiger Rückspeisung; Anlauf der Steuerung aus der Rückspeisung allein.
- **B10.6** Fehlerfälle: Bank nicht angeschlossen, Q40 dauerhaft leitend (Dauerlast an der Bank), Q40 offen, NTC an J14 offen oder kurz, Versorgung U30 fehlt. Was erkennt die Hardware, was die Firmware?
- **B10.7** Meldungen über Optokoppler (U34, U35, U400): Stromübertragungsverhältnis über Temperatur und Alterung, Pull-ups, Ruhestromprinzip der Bereitmeldung (FW-74).
- **B10.8** Bezug `CHOP_GND` und Pfad des Chopper-Stroms: kein Chopper-Strom über `LOGIC_GND`.

Mindestnachweis: Schwellenrechnung, Leistungs- und Energierechnung, Fehlerfalltabelle.

### B11 Messkette

- **B11.1** INA228: Adresse 0x40, Messbereich (ADCRANGE, 163,84 mV bzw. 40,96 mV), Auflösung bei kleinen Strömen (Ruhestromprüfung), Gleichtakt, Eingangsfilter laut Datenblatt, Polarität (Entladen positiv), VBUS-Anschluss vor dem Hauptschalter.
- **B11.2** Kelvin-Führung von RSH1 und RSH2 bis zum Messbaustein: getrennte Messleitungen, kein Laststrom in den Messleitungen, symmetrisch, kurz.
- **B11.3** ESP32-ADC-Eingänge (`SYS_BUS_ADC`, `MOTION_BUS_ADC`, Temperaturen, IMON, Hall): Teiler, Bereich bis zur höchsten möglichen Busspannung, Klemmung, Quellimpedanz gegen ADC-Abtastung, Filter.
- **B11.4** NTC TH20/TH21: Lage, thermische Kopplung, Abstand zur wärmsten Stelle (geschätzt 24 K unter RSH1 und 13 K unter Q7/Q8), Erkennung von Bruch und Kurzschluss.
- **B11.5** Hall-Eingang J24: Versorgung über U401 (40 mA Begrenzung), Signalbereich, ESD, Verhalten bei fehlendem Sensor.
- **B11.6** Genauigkeit für die Ladezustandsschätzung: Offset und Verstärkungsfehler über Temperatur, Wirkung auf die Ah-Zählung.

### B12 ESP32, CAN, LED, Service-Zugang

- **B12.1** Strapping-Pins des ESP32-S3 (IO0, IO3, IO45, IO46) und ihre Beschaltung; Boot-Modus über J21 (BOOT, EN).
- **B12.2** Fehlerleitungen mit 10-kΩ-Serienwiderständen (A3-17): Pegel mit Pull-ups, Leckströme, Schutz der ESP32-Eingänge.
- **B12.3** CAN: TCAN1042HGV (Versorgung, VIO, STB-Grundzustand bei stromlosem ESP32), geteilte Terminierung als Bestückoption (R243/R244 je 60,4 Ω, C244; laut Stückliste unbestückt) gegen die Lage der PMU im Bus mit J16 und J17 (COM-002: zwei Abschlüsse an den Enden) und wie sie bei Bedarf bestückt wird, ESD-Schutz, CAN-Masse über R419, Schirm.
- **B12.4** LED-Leiste: SN74AHCT1G125 an 5 V, Serienwiderstand 220–330 Ω, ESD am Datenausgang, Grundzustand beim Start (keine ungewollten Farben).
- **B12.5** Service-UART J21: Trennung über TMUX1511 (U65) bei stromloser Logik, keine ungewollte Rücksetzung beim Anstecken eines Adapters; Ablauf des ersten Aufspielens (`PRUEFSTAND_ANLEITUNG.md`).
- **B12.6** 3,3-V-Regler U12 TLV1117LV33: Strombedarf (ESP32 ohne Funk, Logik), Verlust bei 5 V Eingang, Kühlfläche.
- **B12.7** Antennenbereich des Moduls: Sperrfläche frei von Kupfer und Bauteilen (Funk ist aus; trotzdem Herstellerregel).

### B13 Masse, Sternpunkt, Rückströme

- **B13.1** Netze `BATT_N`, `LOGIC_GND`, `CHOP_GND`, CAN-Masse: Verbindungsstellen in der Netzliste und auf der Platine; kein Hochstrom über die Logikmasse (TOP-006).
- **B13.2** Fehlerfall unterbrochener Sternpunkt (NT9/NT10): Begrenzung durch D411–D414, Wirkung auf Fehlerleitungen und Freigaben (lesen Schalter dann „ein“?).
- **B13.3** Masseversatz zwischen INA228, U1, U2, ESP32-ADC und Chopper-Steuerung bei 50 A und 150 A.
- **B13.4** Rückstrompfade der eFuse-Abgänge, des Lift-Wandlers und des Choppers.
- **B13.5** Masseflächen unter empfindlicher Logik ohne Schlitze, durch die Leistungsströme gezwungen werden.

### B14 Strombelastbarkeit und Wärme im Layout

- **B14.1** Querschnitt jedes Leistungsabschnitts (J1 → RSH1 → Q1–Q6 → Systembus → Q7–Q10 → RSH2 → Arme und Abgänge; alle Rückleiter) auf allen Lagen; engste Stelle; Bewertung nach IPC-2152 mit fertigen 70/35 µm.
- **B14.2** Vias an Lagenwechseln der Leistungspfade, besonders an RSH1/RSH2 und an den FET-Fahnen: Anzahl, Strom je Via, Verteilung.
- **B14.3** Verlust- und Wärmerechnung nachvollziehen (`nachweise/stromverteilung_a3.json`, `nachweise/erwaermung_a3.json`): Annahmen (Wärmeübergang 5–10 W/(m²·K), Umgebung), Ergebnis 110 °C an RSH1 eingebaut gegen Tg 130 und Bauteilgrenzen (Belastbarkeit des Shunts bei Klemmentemperatur).
- **B14.4** Einpressklemmen 7461103: Strom, Anbindung an die Lagen, Erwärmung (J1 rund 88 °C eingebaut geschätzt).
- **B14.5** Kleine Abgänge J7–J12 (Phoenix MSTB 2,5): Bahnbreiten, Stecker-Nennstrom mit Temperatur-Derating, Leitungsquerschnitte.
- **B14.6** Spitzenstrom 150 A für 1–3 s: adiabatische Erwärmung der Engstellen und Vias, Pulsenergie der Shunts (MON-002: ≥ 34 J).
- **B14.7** Wärmefallen an bedrahteten Pins: von Hand lötbar und trotzdem ausreichend für den Strom.

Mindestnachweis: Tabelle Abschnitt | Strom | engste Stelle (Breite × Lagen) | Bewertung; Bewertung der Wärmeabschätzung.

K: `a3_engstellen.py`, `a3_stromverteilung.py`, `a3_erwaermung.py` wiederholen (Abschnitt 9) und eine **eigene**, davon unabhängige Plausibilitätsrechnung je Hauptabschnitt aufstellen.

### B15 Abstände und Isolation

- **B15.1** 42-V-Abstandsregel in `HomeMy_PMU_RevA.kicad_dru`: Inhalt, Geltungsbereich, benannte Ausnahmen (Feinraster-ICs) einzeln begründet; Vergleich mit IPC-2221B für unbeschichtete Außenlagen.
- **B15.2** Innenlagen, Abstand zum Platinenrand (`MOTION_BUS_P` mindestens 2 mm, A3-35), kupferfreier Ring 1,5 mm an den zehn Befestigungslöchern.
- **B15.3** Hochohmige Teiler an 42 V ohne Schutzlack (E8): Empfindlichkeit für Kriechströme durch Feuchte und Flussmittelreste; Wirkung auf Schutzschwellen.
- **B15.4** Chopper-Bereich: Abstand zwischen `CHOP_GND`/Motion-Bus und Logik; Optokoppler nur zur Funktionstrennung.
- **B15.5** Akkuanschluss J1/J2: Abstand, Abrutschen des Werkzeugs, Kennzeichnung (E6).

### B16 Transienten, EMV, ESD

- **B16.1** Anstecken des Akkus und Abschalten großer Ströme mit Kabelinduktivität (Annahme je Meter angeben): Spitzen am Eingang, Energie in D1/D2.
- **B16.2** Motorseitige Transienten an J3–J8 (Abschalten unter Last, Rückspeisung): Kapazitäten, Klemmdioden, Chopper.
- **B16.3** ESD an allen externen Kleinsignal-Anschlüssen (J14, J15, J16/J17, J18, J20, J21, J22, J23, J24): Schutzbaustein vorhanden, Ableitweg kurz.
- **B16.4** Schaltschleifen von Chopper (Q40, D63, Bankleitung) und Gate-Treibern: Fläche, Abstand zu INA228, ADC-Leitungen, Taster und CAN.
- **B16.5** CAN-Gleichtakt bei Masseversatz zwischen PMU und Gelenken (lange Leitungen, hohe Rückströme im Roboter).

### B17 Fertigung und Bestückung (D6)

- **B17.1** Lagenaufbau in den Fertigerangaben: fertig 70/35/35/70 µm, 1,6–1,7 mm, FR-4 Tg 125–135 °C; eindeutig formuliert, ohne stillschweigenden Ersatz.
- **B17.2** 48 Einpresslöcher: Fertigmaß 1,475 ± 0,050 mm (chemische Oberfläche), Rohbohrung 1,600 +0,000/−0,030 mm, Hülse 25–60 µm, eigene Bohrklasse, kein Lot in den Löchern; in den Bohrdaten so ausgegeben (`rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md`).
- **B17.3** Gerber- und Bohrdaten: Lagen vollständig, Polarität, Ursprung, Einheiten, Lötstopp- und Pastenlagen; eigene Sichtprüfung im Betrachter unabhängig vom Skript des Entwurfs.
- **B17.4** Stückliste und Positionsdatei für die Werksbestückung: Teilenummern eindeutig und erhältlich, Drehlagen und Nullpunkt nach Konvention des Bestückers, unbestückte Teile ausgenommen; Teile von Hand (17) und Einpressteile (5) gekennzeichnet.
- **B17.5** Pastenfenster an großen Pads (MOSFETs, Shunts, freiliegende Pads), verschlossene Vias unter U3/U4, Lötbarkeit an 70-µm-Kupfer.
- **B17.6** Mindestmaße bei 70 µm Außenkupfer: Bahn und Abstand, Padabstand 0,20 mm an Feinraster-ICs, Restring, Vias 0,6/0,3 und 0,8/0,4 mm.
- **B17.7** Passermarken, Bestückungsdruck, Kennzeichnung Rev A3, Polaritätsdruck J1/J2.
- **B17.8** Reihenfolge Werksbestückung → Handlöten → Einpressen: Stützwerkzeug beim Einpressen, Durchbiegung, Gefahr für SMD-Bauteile nahe den Klemmen.

### B18 Mechanik

- **B18.1** Zehn M3-Löcher (`mechanik/lochbild.csv`): Lage, Abstand zu Kupfer und Bauteilen, Platz für Schraubenkopf und Scheibe.
- **B18.2** Durchbiegung (höchstens 0,34 mm bei 10 N gerechnet) und Kräfte beim Anziehen der M5-Klemmen; Gegenhalten, Kabelzug, Zugentlastung.
- **B18.3** Hohe und schwere Bauteile (C312/C313 rund 35 mm, D63): Kleber oder Halter, Schwingungen im Roboter, Isolierung der D63-Fahne.
- **B18.4** Steckerrichtungen und Zugang zu J21, J22 und den Messpunkten im eingebauten Zustand.

### B19 Prüfbarkeit und Inbetriebnahme

- **B19.1** Die 40 Messpunkte decken die Messungen der Stufen T0–T8 und der `PRUEFSTAND_ANLEITUNG.md` ab (Gate-Spannungen, Busse, Latch-Zustände, Watchdog, Referenzen).
- **B19.2** Jede Stufe ist mit strombegrenztem Netzteil und ohne Motoren sicher durchführbar; fehlen Trennstellen, um Zweige getrennt in Betrieb zu nehmen?
- **B19.3** Abbruchkriterien, Messmittel (Differenztastkopf, Strommessung) und Energiegrenzen sind angemessen.
- **B19.4** Erstes Aufspielen der Firmware über J21 ohne bestromte Leistungsstufe ist möglich und beschrieben.

### B20 Firmware-Hardware-Schnittstelle (D5)

- **B20.1** Pinbelegung in `firmware/pmu-esp32/main/board.c` = Netzliste (Richtung, Pull, aktiver Pegel).
- **B20.2** Zeiten: Selbsthaltung vor 4,7 s (Bootzeit einschließlich Bootloader-Prüfung abschätzen), Watchdog-Bedienung aus der überwachten Schleife im Fenster 1,36–1,84 s, Ablauf der Motion-Freigabe (Reset-Flanke, Anforderung, Rückmeldung).
- **B20.3** Software-Schwellen liegen über den ganzen erlaubten Parameterbereich vor den Hardware-Schwellen, oder die Ausnahmen sind benannt.
- **B20.4** Umrechnungen in der Firmware (Teiler, IMON 10,465 mV/A, NTC-Kennlinien, INA228-Register) = Schaltung.
- **B20.5** Reaktion auf jede Fehlerleitung (IO15, IO35–IO40, IO47, IO48) entspricht dem Vertrag; Grundzustand der Ausgänge vor der Initialisierung.
- **B20.6** Erkennung des defekten Motion-Schalters (E4b) über `MOTION_BUS_ADC` ist mit den realen Toleranzen und Entladezeiten möglich.

## 9. Werkzeugprüfungen wiederholen

Diese Läufe bestätigen die Werkzeugergebnisse des Entwurfs. Sie sind ein Baustein, kein Ersatz für die Prüfbereiche. Alle Ausgaben in einen **eigenen Arbeitsordner** schreiben (`$ARBEIT`), nie in das Paket. Aufruf jeweils im Ordner `hardware/power-management-unit/rev-a3-layout-280x260/` des entpackten Pakets.

| Lauf | Befehl | Erwartung laut Entwurf |
|---|---|---|
| Hash | `sha256sum kicad/HomeMy_PMU_RevA.kicad_pcb` | `3082e9aa…b952` |
| ERC, DRC (neu gefüllt und gespeichert), offene Verbindungen, Parität | `python3 werkzeuge/a3_pruefen.py --roh "$ARBEIT/roh"` (ohne `--bericht`, das schreibt ins Paket) | Rückgabewert 0; alle Zähler 0 |
| Fertigungsdaten gegen Platine | `python3 werkzeuge/a3_gerber_gegenpruefung.py . "$ARBEIT/gerber.json"` (braucht gerbv) | 0 Abweichungen |
| Engstellen im Kupfer | `/usr/bin/python3.12 werkzeuge/a3_engstellen.py kicad "$ARBEIT/engstellen.json"` | vergleichen mit `nachweise/engstellen_a3.json` |
| Stromverteilung | `/usr/bin/python3.12 werkzeuge/a3_stromverteilung.py kicad "$ARBEIT/strom.json"` | 4,69 W bei 50 A (20 °C) |
| Erwärmung | `/usr/bin/python3.12 werkzeuge/a3_erwaermung.py kicad - --selbsttest`, danach `… kicad "$ARBEIT/waerme.json"` | Selbsttest bestanden; Werte wie `nachweise/erwaermung_a3.json` |
| Netzliste | `kicad-cli sch export netlist --format kicadsexpr -o "$ARBEIT/netz.net" kicad/HomeMy_PMU_RevA.kicad_sch` | Grundlage für eigene Auswertungen |

Ein abgebrochener, unvollständiger oder zeitüberschrittener Lauf gilt als nicht bestanden. Abweichungen vom erwarteten Ergebnis sind ein Befund (mindestens Hinweis), auch wenn die Ursache die Werkzeugversion ist.

## 10. Abgleich (Phase 2)

1. Beide Berichte liegen vor; beide `befunde.json` sind gültig (`werkzeuge/befunde_pruefen.py pruefen`).
2. `werkzeuge/befunde_pruefen.py vergleich M/befunde.json K/befunde.json --ausgabe abgleich.md` ordnet Befunde mit gleichem Bereich und gemeinsamem Bauteil oder Netz einander zu und listet die übrigen getrennt. Die Zuordnung ist ein Vorschlag; sie wird von Hand bestätigt.
3. Je Befund, den nur ein Weg gefunden hat: Der andere Weg (oder Prüfer M) nimmt Stellung: bestätigt, abgelehnt mit Begründung, oder offen.
4. Unterschiedliche Schweregrade für denselben Befund: Es gilt der höhere, bis der Projektinhaber anders entscheidet.
5. Frühere Befunde: Für jeden Befund der Gegenprüfung (GP-01 bis GP-25) und der Vorprüfung A3 wird festgestellt, ob er an A3 behoben, entschieden oder noch offen ist, und ob einer der beiden Wege ihn wiedergefunden hat. Ein früherer Befund, den keiner wiedergefunden hat, obwohl er noch besteht, zeigt eine Lücke in der Prüfung; sie wird benannt.
6. Ergebnis: gemeinsame Befundliste mit Spalte „Entscheidung“ (beheben, annehmen, Rev B, abgelehnt) für P5.

Die Berichte selbst werden als Momentaufnahme abgelegt und danach nicht mehr bearbeitet (`reviews/<datum>-externe-pruefung-mensch/`, `reviews/<datum>-externe-pruefung-ki/`, Abgleich in `reviews/<datum>-abgleich-externe-pruefung/`).

## 11. Sicherheitsregeln während der Prüfung

- Keine Bestromung, keine Bestellung, keine Bestückung im Rahmen dieser Prüfung.
- KiCad-Dateien im Paket nicht verändern; eigene Versuche nur an Kopien in einem eigenen Ordner.
- Keine Freigabe in `release-status.json` setzen; keine Aussage im Bericht als Freigabe formulieren.
- Keine Projektdateien an fremde Dienste hochladen (z. B. Online-Viewer, Online-Rechner), außer der Projektinhaber erlaubt es ausdrücklich.
- Ein Sicherheits- oder Topologiekompromiss wird nicht vom Prüfer gelöst, sondern als Befund beschrieben; die Entscheidung liegt beim Projektinhaber.

## 12. Grenzen dieses Konzepts

- Es prüft Unterlagen und Daten, nicht die reale Platine. Bestandene Prüfbereiche sagen nichts über Fertigungsqualität, Bauteilstreuung im Einzelstück oder Verhalten im Roboter.
- Eingangsdaten fehlen teilweise (Wandler ohne Typenschild, Sicherungskennlinie, Innenwiderstand der Akkuquelle, Kapazität der Antriebe). Prüfpunkte, die davon abhängen, werden mit Annahmen bewertet oder als `nicht_pruefbar` gekennzeichnet.
- Zwei Prüfwege verringern das Risiko übersehener Fehler, schließen es aber nicht aus. Gemeinsame Blindstellen entstehen besonders dann, wenn beide denselben Entwurfsunterlagen vertrauen. Darum gilt Regel 5 in Abschnitt 3.
