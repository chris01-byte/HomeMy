# Prüfauftrag B14

Lies zuerst `A/auftrag/GEMEINSAM.md` vollständig (P und A sind dort erklärt) und halte dich genau daran.

Bereich **B14** Strombelastbarkeit und Wärme im Layout. Ergebnisdatei `A/ergebnisse/B14.json`, Befunde `B14-01` …

- Stelle eine **eigene**, vom Entwurf unabhängige Rechnung auf: Querschnitte jedes Leistungsabschnitts auf allen Lagen aus den gefüllten Flächen (mit `pcbnew`, Schnittbreiten quer zum Strom), Engstellen, Vias und ihre Stromverteilung, Anbindung der Klemmen, Shunts und MOSFETs. Bewertung nach IPC-2221/IPC-2152-Näherung und Energiebetrachtung für 150 A über 1–3 s.
- Vergleiche danach mit `A/laeufe/stromverteilung.json`, `engstellen.json`, `erwaermung.json` und den Skripten des Entwurfs; prüfe deren Annahmen (Leitfähigkeit, Lagendicke, Wärmeübergang, fehlende Quellen, Randbedingungen) und ob die Folgerungen halten.
- Bauteiltemperaturen: Sperrschicht der MOSFETs, Widerstandselement und Klemmen der Shunts (Lastminderungskurve), Klemmen J1–J6, kleine Abgänge J7–J12 mit Stecker und Leitung. Sieh dir die kritischen Stellen als Bild an.

Bearbeite alle Prüfpunkte deines Bereichs aus Abschnitt 8 des Prüfkonzepts; die Hinweise oben ergänzen sie, sie ersetzen sie nicht. Suche ausdrücklich auch nach Problemen, an die weder das Prüfkonzept noch dieser Auftrag gedacht haben.
