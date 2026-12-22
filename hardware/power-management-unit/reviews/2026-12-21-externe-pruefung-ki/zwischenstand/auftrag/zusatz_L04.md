# Zusatzprüfung L04: Sichtprüfung des Layouts, Viertel rechts unten

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md`. Ergebnis: `A/zusatz/L04.json`, Befunde `L04-01` …

**Umfang:** Platinenbereich x 140–280, y 130–260 mm (KiCad-Koordinaten), plus 5 mm Überlappung. **Du sollst wirklich hinsehen**, nicht nur Daten auswerten.

1. Teile den Bereich in Fenster von höchstens 30 × 28 mm. Erzeuge je Fenster ein zusammengesetztes Bild mit den vier Kupferlagen nebeneinander (F, In1, In2, B; je Lage rund 25 Bildpunkte je mm; Werkzeug `a3_ansicht.py`, mit PIL zusammensetzen) und sieh dir **jedes** Fenster mit dem Read-Werkzeug an. Zusätzlich je Fenster Bestückungsdruck, Lötstopp und Paste aus den Gerber-Dateien (`P/…/manufacturing/DRAFT_NOT_RELEASED/gerbers`, mit gerbv oder kicad-cli als Bild).
2. Halte in `A/notizen/L04.md` für jedes Fenster fest, was dort liegt und ob etwas auffällt. Achte auf: Einschnürungen und dünne Stege in Leistungsflächen, Kupferinseln ohne Anschluss, fehlende oder zu wenige Vias bei Lagenwechseln, Pads nur über Wärmestege oder dünne Bahnen angebunden, Vias in oder dicht neben Lötflächen, Stützkondensatoren weit vom Baustein, Mess- und Regelleitungen neben oder unter Schalt- und Leistungsflächen, unterbrochene Masse unter Signalen, lange ungefilterte Steuerleitungen, Bahnen dicht am Rand oder an Befestigungslöchern, Bauteile zu dicht beieinander zum Löten oder Einpressen, hohe Bauteile neben Messpunkten und Steckern, fehlende oder irreführende Beschriftung, Druck auf Lötflächen, Polarität und Pin 1.
3. Prüfe jede Auffälligkeit mit den Daten nach (Netz, Strom, Abstand, Breite; `zeige.py`, `pcbnew`) und schätze die Folge ab, bevor du sie meldest.
