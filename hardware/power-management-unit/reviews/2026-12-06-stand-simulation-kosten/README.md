# PMU Rev A2: Stand, offene Punkte, Simulation und Kosten (2026-12-06)

Bestandsaufnahme drei Wochen nach der Gegenprüfung. KI-gestützt, ersetzt keine Prüfung durch eine Fachperson. Am KiCad-Projekt wurde nichts geändert; alle Freigaben bleiben `false`.

## Kurzfassung

- **Platine:** Rev A2 (280 × 260 mm) ist im CAD vollständig, aber **nicht bestellbar**. Von 25 Befunden sind 22 offen, 2 teilweise und 1 erledigt. Seit der Gegenprüfung ist keine Zeile im KiCad-Projekt geändert.
- **Geklärt seitdem:** Eingangskapazitäten der Antriebe gemessen, damit ist GP-04 technisch entschieden. Für fünf weitere Befunde liegen nachgerechnete Wertvorschläge vor. Es gibt einen lesbaren, gegen die Netzliste geprüften Stromlaufplan.
- **Entscheidungen:** E1 bis E8 und E10 bis E12 sind getroffen (2026-12-06/07, [ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md)); E9 ist zurückgestellt, bis das Repository wieder öffentlich werden soll. Es fehlen noch Angaben des Projektinhabers (Abschnitt 2.2). Die Änderungsliste für Revision A3 liegt als Entwurf vor ([AENDERUNGSLISTE_A3.md](AENDERUNGSLISTE_A3.md), 2026-12-07). Alle Fragen F1–F11 sind entschieden (E13); Q7–Q10 werden wegen der Lieferzeit PSMN1R4-100ASEJ.
- **Simulation:** Der Bremschopper lässt sich jetzt in ngspice simulieren; ein erster Lauf bestätigt die Schwellen und zeigt die Grenze der Widerstandsbank bei 8,6 A. Das Motion-Gate geht nicht (Herstellermodell verschlüsselt), ist aber rechnerisch entschieden. Für die Wake-Logik ist eine Simulation auf Logikebene der richtige Weg. Details: [SIMULATION.md](SIMULATION.md).
- **Kosten:** 5 Leerplatinen bei PCBWay rund 620 € einschließlich Einfuhrumsatzsteuer; mit zwei SMD-bestückten Platinen rund 1 480 €. Details: [KOSTEN_PCBWAY.md](KOSTEN_PCBWAY.md).

## 1. Was erreicht ist

| Datum | Ergebnis | Ablage |
|---|---|---|
| 2026-11-16 | Gegenprüfung des gesamten Konzepts, 25 Befunde, Rechenwege, Prüfskripte | `../2026-11-16-rev-a2-gegenpruefung/` |
| 2026-11-16 | Alte Platinen (360 × 300, 300 × 280) und altes Bestellpaket entfernt; A2 ist die einzige Platine | `docs/decisions/2026-11-16-pmu-rev-a2-canonical.md` |
| 2026-12-06 | Armantriebe festgelegt: RobStride 02 für J1–J4, RobStride 00 für J5–J6 | `CURRENT_STATE.md` |
| 2026-12-06 | Eingangskapazitäten gemessen: RobStride 00 72 µF, RobStride 02 286 µF, ESS23 202 µF. Motion-Bus 3921 µF ohne Lift-Wandler | `../2026-11-16-rev-a2-gegenpruefung/daten/messungen/` |
| 2026-12-06 | GP-04 technisch geklärt: Q7–Q10 als PSMN1R0-100ASE, dazu Gate-Kondensator 47 nF mit 10 Ω (Layoutänderung). Noch nicht umgesetzt | `../2026-11-16-rev-a2-gegenpruefung/BEFUNDE.md`, GP-04 |
| 2026-12-06 | Lesbarer Stromlaufplan, 13 Seiten, alle 421 Bauteile gegen die Netzliste geprüft | `../../rev-a2-layout-280x260/stromlaufplan/` |
| 2026-12-06 | Wertvorschläge zu GP-05 und GP-14 bis GP-17 nachgerechnet | [WERTVORSCHLAEGE.md](WERTVORSCHLAEGE.md) |
| 2026-12-06 | Preisabfrage PCBWay und Bauteilkostenschätzung | [KOSTEN_PCBWAY.md](KOSTEN_PCBWAY.md) |
| 2026-12-06 | Geprüft, welche Simulationen mit ngspice möglich sind; Chopper-Regelschleife als erster Lauf | [SIMULATION.md](SIMULATION.md) |

## 2. Was vom Projektinhaber gebraucht wird

### 2.1 Entscheidungen

| Nr. | Frage | Befund | Warum sie Arbeit blockiert |
|---|---|---|---|
| E1 | Kupferschienen streichen oder behalten? **Entschieden 2026-12-06: alle Schienen und Brücken entfallen, `BATT_N` wird im Layout verbreitert** ([ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md)) | GP-03 | bestimmt, wie die Rückleiter in A3 geführt werden (GP-11) |
| E2 | Wertvorschläge annehmen (eFuse-Schwelle, Unterspannungsfilter, 80 A Haupt-Überstrom, Chopper-Schwellen, R259)? **Entschieden 2026-12-06: alle Werte festgelegt (ASE-FETs mit Gate-Kondensator, R259, 80 A Haupt-Überstrom, Unterspannung Software zuerst mit 0,5 s in der Hardware, eFuse-Schwelle 49,4 V, Chopper-Schwellen unverändert)** | GP-04, GP-05, GP-14 bis GP-17 | ändert Stückliste, Schaltplanwerte und `requirements.yaml` |
| E3 | Abzweigschutz: Sicherungen oder eFuse-Kanäle je Abgang, oder dickere Leitungen? **Entschieden 2026-12-06: keine Änderung; Restrisiko bei schleichenden Leitungsfehlern getragen, Ruhestromprüfung in der Firmware** | GP-19 | TOP-005, MOT-005, LIFT-002 bleiben gesperrt; vor Kundeneinsatz neu bewerten |
| E4 | Motion-Stopp: bleibt er einkanalig? Was hält die Arme bei Abschaltung? **Entschieden 2026-12-06/07: Arme vor geplantem Abschalten ablegen, Sofort-Stopps bleiben; defekter Motion-Schalter wird von der Firmware erkannt, Hauptschalter als zweiter Abschaltweg; Not-Halt an J22 bleibt einkanalig und wird in A3 robust gemacht. Zweikanaligkeit vor Kundeneinsatz** | GP-20 | Sicherheitsarchitektur; vor jedem Aktortest nötig |
| E5 | Überspannungsschutz am 5-V-Eingang: ja oder nein, welche Art? **Entschieden 2026-12-07: keine Platinenänderung; galvanisch getrennter 5-V-Wandler und kodierte Stecker** | GP-07 | Kaufkriterium 5-V-Wandler, Kabelbaum |
| E6 | Kodierung der Batterieklemmen (verschiedene Bolzen oder kodierter Stecker) **Entschieden 2026-12-07: keine Kodierung; J2 drehen, Polarität aufdrucken, Isolierkappen, Gegenhalten bei der Montage (Montage nur durch Fachpersonal)** | GP-10 | Bestückungsdruck, Drehung J2 |
| E7 | Zusätzliche Befestigungspunkte und Abstützung der Klemmen **Entschieden 2026-12-07: höchstens sechs zusätzliche M3-Löcher, Lage nach Layout, kupferfreier Ring um alle Löcher, hohe Bauteile und D63 gehaltert; Halterung und Zugentlastung durch den Projektinhaber** | GP-13 | Platinenlayout |
| E8 | Schutzlack für die bestückte Platine: ja oder nein? **Entschieden 2026-12-07: kein Lack; 27 Stellen mit 42 V auf den Außenlagen auf mindestens 0,4 mm aufweiten** | GP-08 | Layout P2; Lack für die Serie vor Kundeneinsatz neu entscheiden |
| E9 | Git-Historie von lokalen Kontonamen bereinigen (schreibt die Historie um)? **Zurückgestellt 2026-12-07; am 2026-12-24 entschieden: Das Repository bleibt öffentlich, die Historie wird vorerst nicht bereinigt (Prüfschritte und Lizenz vor Open Source in [ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md))** | GP-25 | nur vor einer Veröffentlichung |
| E10 | Laden im eingeschalteten Zustand. **Entschieden 2026-12-06: Ladestation mit Kontakten, Hall-Stromsensor an der Ladeseite meldet dem ESP32 das Laden, Motion bleibt dann gesperrt** | neu 2026-12-06 | neuer Sensoreingang auf der Platine, Firmware |
| E11 | Stufen bei schwachem Akku (SW-002). **Entschieden 2026-12-07: Warnung 33,5 V, zur Ladestation 33,0 V oder unter 20 % Ladezustand, Herunterfahren 31,5 V, Einbruch 31,0 V / 20 ms**; Stufen am 2026-12-23 auf 35,0 / 34,5 / 33,0 V angehoben | neu 2026-12-07 | nur Firmware |
| E12 | Firmware-Update des ESP32 ohne Abschaltung. **Entschieden 2026-12-07: Update im Betrieb über Linux mit gehaltener Selbsthaltung und Rückfall auf das alte Programm; Werkstatt-Flashen als Rückfallweg** | GP-21 | nur Firmware, Werkstatt-Anleitung |

### 2.2 Angaben und Messungen

| Nr. | Angabe | wofür |
|---|---|---|
| A1 | 24-V-Lift-Wandler auswählen: Typ, Eingangskapazität (möglichst ≤ 2200 µF), Anlaufverhalten. **Eingegangen 2026-12-16**, bewertet in [`../2026-12-16-angaben-a1-a2-a4/`](../2026-12-16-angaben-a1-a2-a4/README.md). Kein Typenschild vorhanden; Anlaufverhalten wird am Labornetzteil gemessen (`verification-plan.md`, V3). | GP-04, Simulation |
| A2 | PC-Wandler: gekauft (verstellbarer Abwärtswandler 8–55 V, laut Projektinhaber 55 V dauernd, 60 V Spitze); Typ und Eingangskapazität eintragen. 5-V-Wandler: noch nicht gekauft, Kaufkriterien unten. **Eingegangen 2026-12-16**, bewertet in [`../2026-12-16-angaben-a1-a2-a4/`](../2026-12-16-angaben-a1-a2-a4/README.md). Der PC-Wandler hat kein Typenschild; Messung am Labornetzteil wie bei A1. | GP-05, eFuse-Rampe |
| A3 | Ladeschlussspannung des Ladegeräts. Für GP-17 nicht mehr nötig (E2f); bleibt nützlich für die Ladestation | Ladestation |
| A4 | Länge und Querschnitt der Leitung vom Akku zur Platine. BMS-Daten sind nicht zu bekommen; **festgelegt 2026-12-06: Referenz 150 A für 1–3 s** ([ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md)). **Eingegangen 2026-12-16**, bewertet in [`../2026-12-16-angaben-a1-a2-a4/`](../2026-12-16-angaben-a1-a2-a4/README.md). | GP-15, GP-16, Simulation |
| A5 | Ungünstigster Bremsfall. **Festgelegt 2026-12-07: höchstens 8,6 A Rückspeisung**, die Bewegungssteuerung begrenzt die Bremsrampen ([ENTSCHEIDUNGEN.md](ENTSCHEIDUNGEN.md)) | GP-17, GP-18, Chopper-Simulation |

**Kaufkriterien für den 5-V-Wandler** (aus LOGIC-001, Annahme A15 und Entscheidung E2e):
- Eingang: Betrieb von 25 bis 43 V; verträgt mindestens 55 V, weil die eFuse erst bei bis zu 50,6 V trennt. Weitbereich 18–75 V ist ideal.
- Ausgang: 5,0 V, im Betrieb 4,75–5,25 V, auch beim Einschalten nie über 5,5 V (Grenze des 3,3-V-Reglers U12 und des LED-Streifens).
- Strom: mindestens 5 A dauernd, nicht nur als Spitze.
- Eigener Kurzschluss- und Übertemperaturschutz; die Software begrenzt den Strom nicht.
- Startet in deutlich unter 0,5 s, weil der ESP32 die Selbsthaltung nach spätestens 4,7 s übernehmen muss.
- **Galvanisch getrennt, Pflicht (Entscheidung E5):** Die Platine hat keinen eigenen Überspannungsschutz am 5-V-Eingang. Ausgangsminus und Akkuminus verbindet die Platine am Sternpunkt.
- Empfohlen: eigener Überspannungsschutz am Ausgang des Wandlers.
- Eingangsstrom bei 27,5 V und Volllast rund 1,1–1,3 A, unter der Grenze der eFuse U4 (rund 2 A).
- Kandidat (Datenblattwerte, nicht geprüft): Mean Well DDR-30L-5, 18–75 V Eingang, 5 V / 6 A ab 24 V Eingang, Hutschiene, Schraubklemmen.

Der Akku ist laut `CURRENT_STATE.md` nicht für Rückspeisung freigegeben. Die Bremswiderstände brauchen vor einer Freigabe einen Nachweis über 500 J Impulsbelastbarkeit.

## 3. Arbeitspakete für Revision A3

Alle Änderungen kommen in eine einzige KiCad-Revision, weil jede Änderung einen neuen Platinen-Hash und neue Nachweise erzeugt. Nur ein Bearbeiter schreibt die KiCad-Dateien.

| Paket | Inhalt | Befunde | hängt ab von |
|---|---|---|---|
| P1 Werte | R43/R53, C6, R22/R64, R259; Q7–Q10 auf ASE | GP-04, GP-05, GP-14 bis GP-16 | E2 (entschieden) |
| P2 Layout ohne neue Bauteile | Schutzdioden breit anbinden, Kupfer vom Gehäuserand zurück; Masseverbindung NT9 breit und mehrfach; Abstände 42 V auf den Außenlagen an 27 Stellen auf mindestens 0,4 mm (ohne Lack, E8); alle Abstände bei 70 µm auf mindestens 0,2 mm; Hersteller-Landmuster, Pin-1-Marken, Paste; Rückleiter verbreitern; Fremdnetz-Vias unter den Schienen entfernen | GP-01, GP-02, GP-03, GP-08, GP-11, GP-12 | E1, E8 (entschieden) |
| P3 Neue Bauteile | Gate-Kondensator 47 nF + 10 Ω; Filterplatz an der Unterspannungs-Latch U5; Schottky-Dioden zwischen den Massen; Serienwiderstände an den Fehlerleitungen; Schottky-Dioden gegen negative Spitzen; ESD-Dioden; Bereit-Signal des Choppers; Schutzbeschaltung J22 (Not-Halt); Eingang für den Hall-Stromsensor der Ladeerkennung | GP-02, GP-04, GP-06, GP-09, GP-14, GP-15, GP-18, GP-20 | E4c (entschieden) |
| P4 Mechanik | Drehung von J2, Polaritäts- und Ausrichtungsdruck der Batterieklemmen; bis zu sechs zusätzliche Befestigungslöcher, kupferfreie Ringe um alle Löcher; Halterung von C312/C313 und D63 | GP-10, GP-13 | E6, E7 (entschieden) |
| P5 Nachweise | ERC, DRC, Parität, Prüfskripte der Gegenprüfung, Engstellen- und Querschnittsprüfung, neue Fertigungsdaten, Stromlaufplan neu erzeugen | GP-22 | P1–P4 |

## 4. Sofort möglich, ohne die Platine anzufassen

| Aufgabe | Befund |
|---|---|
| Werkstatt-Anleitung für das erste Aufspielen der ESP32-Firmware schreiben (Rückfallweg zu E12) – Entwurf 2026-12-19: `rev-a3-layout-280x260/PRUEFSTAND_ANLEITUNG.md`, noch nicht durchgeführt | GP-21 |
| Engstellen- und Querschnittsprüfung für A2 als Skript ergänzen | GP-22 |
| Press-fit-Bohrtabelle, Ausrichtung der M5-Klemmen und Bohrklassen für A2 erzeugen | GP-24 |
| Chopper-Simulation ausbauen (braucht Angabe A5) | [SIMULATION.md](SIMULATION.md) |
| Zustandsautomat des ESP32 festlegen und zusammen mit der Wake-Logik auf Logikebene simulieren (Tastenzeiten, Watchdog, Latches, LED) | `CURRENT_STATE.md`, Schritt 6 |

## 5. Was außerhalb der Platine fehlt

- **Firmware:** Für den ESP32 gibt es im Repository noch keinen Code. Die Anforderungen werden in `../../FIRMWARE_ANFORDERUNGEN.md` gesammelt. Ohne Firmware hält die Platine nach dem Startfenster von 5 s nicht selbst, und Motion lässt sich nicht freigeben.
- **Externe Teile** (`REV_A_EXTERNAL_BOM.csv`): Neun Positionen sind noch nicht ausgewählt: Wandler für PC, 5 V und Lift; Sicherung 60 A mit Halter; Kabelschuhe für Akku und Arme; Kabelsatz; Taster; Freigabekontakt für Motion; Abdeckungen der spannungsführenden Teile; Aluminium-Kühlplatten. Ausgewählt sind Bremswiderstände, NTC-Fühler, Gegenstecker und Schrauben.
- **Mechanik:** Zeichnungen für A2, Gehäuse, Abstützung (GP-13, GP-24).
- **Prüfung durch eine Fachperson** für Schaltplan, Layout und Stückliste.
- **Zusage des Fertigers** zu 70 µm Kupfer, Abständen und Press-fit-Bohrungen (GP-12). Die PCBWay-Abfrage zeigt: Press-fit mit ±0,05 mm ist bestellbar, Abstände unter 0,165 mm bei 70 µm nicht.
- **Inbetriebnahme:** Plan liegt vor (`verification-plan.md`). Nötig sind ein strombegrenztes Labornetzteil, Oszilloskop und Stromzange; für den ersten Einschalttest ist eine Kondensatorbank als Ersatzlast sinnvoll.

## 6. Empfohlene Reihenfolge

1. Entscheidungen E1 bis E8 und E10 sind getroffen (2026-12-06/07). Offene Angaben aus Abschnitt 2.2 nachreichen.
2. Parallel: die Aufgaben aus Abschnitt 4.
3. Pakete P1 bis P4 festlegen: [AENDERUNGSLISTE_A3.md](AENDERUNGSLISTE_A3.md), alle Fragen entschieden (E13).
4. Revision A3 zeichnen, Paket P5.
5. Prüfung durch eine Fachperson, geprüftes Angebot des Fertigers, ausdrückliche Bestellfreigabe.
6. Prototyp motorlos mit strombegrenzter Quelle in Betrieb nehmen.

## Inhalt dieses Verzeichnisses

| Datei | Inhalt |
|---|---|
| `README.md` | diese Bestandsaufnahme |
| `ENTSCHEIDUNGEN.md` | Protokoll der getroffenen Entscheidungen |
| `WERTVORSCHLAEGE.md` | vorgeschlagene Bauteilwerte mit Rechenweg |
| `AENDERUNGSLISTE_A3.md` | Entwurf der Änderungen für Revision A3 mit Platzanalyse, Lieferbarkeit und offenen Fragen |
| `SIMULATION.md` | was simuliert werden kann, womit, und was dafür fehlt |
| `KOSTEN_PCBWAY.md` | Preisabfrage und Kostenschätzung |
| `daten/` | Preisdaten, Bauteilkostentabelle, Modellübersicht, Ergebnisse der Chopper-Simulation; `a3_platzanalyse.json`, `a3_lochvorschlag.png`, `a3_hv_regeltest.json` |
| `werkzeuge/` | `bauteilkosten.py`; `simulation/` mit Schaltungsdatei und Variantenrechnung für ngspice; `a3_platzanalyse.py` und `a3_hv_regeltest.py` (lesen nur eine Kopie der Platine) |
