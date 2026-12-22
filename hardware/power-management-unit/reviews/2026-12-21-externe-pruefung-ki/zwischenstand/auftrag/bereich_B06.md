# Prüfauftrag B06

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B06** Schutzkoordination. Ergebnisdatei `A/ergebnisse/B06.json`, Befunde `B06-01` …

- Rechne **alle** Hardware-Schwellen und Zeiten selbst aus Netzliste und Datenblatt (U1, U2, U3, U4, U5, Chopper-Komparatoren, eFuses) als min/typ/max in einem Skript mit einer Tabelle als Ausgabe. Benutze keine Ergebnisse anderer Bereiche und keine Zahlen des Entwurfs, vergleiche aber am Ende mit ihnen.
- Stelle die Firmware-Schwellen dazu (Startwerte **und** erlaubte Bereiche aus `contracts/hardware/pmu-parameters.yaml`, Regeln zwischen Parametern).
- Untersuche die Reihenfolge Strom über der Zeit (mit einer benannten 60-A-Sicherungskennlinie aus `A/datenblaetter/`, falls vorhanden) und die Spannungsfenster oben und unten, jeweils mit überlappenden Toleranzbändern, unter Last und mit Quellinnenwiderstand. Spiele Fehler durch: Kurzschluss an jedem Abgang, Überlast, Bremsen bei vollem Akku, schwacher Akku mit Lastspitze, hängende Firmware.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
