# Zusatz zu GEGENPRUEFUNG.md für die Gruppen ZP1 bis ZP10

Die Befunde stammen aus der zweiten Suchrunde oder aus der ersten Gegenprüfung und sind noch von niemandem gegengeprüft. Fundort der Einzelheiten: `A/zusatz/<Kennung>.json`, `A/notizen/<Kennung>*.md`, `A/rechnungen/<Kennung>_*` (nur als Hinweis, nicht als Nachweis). Zusätzlich zu GEGENPRUEFUNG.md gilt:

1. **Zwei Wege für jeden Befund ab M:** eigene Rechnung oder eigene Simulation **und** eine selbst nachgelesene Primärquelle (Netzliste, Platinendatei, Datenblatt mit Seite, Code mit Zeile). Stimmen beide nicht überein, klären.
2. **Doppelt?** Prüfe in `A/stand/bekannt.md` und den Dateien dahinter, ob der Kern schon als anderer Befund besteht. Wenn ja: Urteil trotzdem fällen und in `berichtigung` mit „DOPPELT ZU <Kennung>“ beginnen; nenne, was neu daran ist.
3. **Schwere** streng nach Prüfkonzept 6.2, ohne Rücksicht auf die Einstufung des Finders, nach oben wie nach unten. Beachte die Kriterien wörtlich: Schutzfunktion unzuverlässig oder nur in Toleranzfällen wirksam, gesperrte Anforderung verletzt, Nacharbeit an der fertigen Platine nötig → H. Lösbar durch Bestückung, Firmware, Messung oder Montage → M. Begründe die Wahl in einem Satz.
4. **Empfehlung prüfen:** Wirkt sie rechnerisch, auch im ungünstigsten Fall? Schafft sie einen neuen Fehler oder widerspricht sie einer anderen Empfehlung? Das Ergebnis kommt an den Schluss von `berichtigung`, eingeleitet mit „EMPFEHLUNG:“ (wirkt / wirkt mit Änderung / wirkt nicht, warum).
5. Stichproben entfallen (`"stichproben": []`). Fällt dir beim Nachrechnen etwas Neues auf, gehört es nach `neue_befunde`, Kennung wie im Auftrag genannt.
