# Auftrag: Einträge zu Themen zusammenführen

> Bei rund 500 Einträgen läuft dieser Schritt in drei Stufen: `themen_felder.md`, `themen_feld.md`, `themen_zusammen.md`. Diese Datei enthält die gemeinsamen Regeln.

Lies `A/auftrag/ENDREDAKTION.md`. Ausgangspunkt: `A/stand/eintraege.md` (Übersicht) und `A/stand/eintraege.json` (alle Texte mit den Urteilen der Gegenprüfung). Viele Einträge beschreiben dasselbe aus verschiedener Sicht.

Schreibe `A/stand/themen.json`:
```json
{"themen": [{"id": "TH001", "titel": "Arbeitstitel, konkret", "bereich": "B05", "mitglieder": ["B05-01", "B06-01"], "leit": "B05-01", "kern": "ein bis drei Sätze: Ursache, Wirkung, gemeinsame Abhilfe", "verwandt": ["TH014"]}],
 "verworfen": [{"id": "B99-01", "grund": "widerlegt: …"}]}
```
Regeln:
1. **Ein Thema = eine Ursache oder eine zusammengehörige Maßnahme.** Gleiche Ursache und gleiche Abhilfe gehören zusammen. Gleiche Wirkung bei verschiedener Ursache und verschiedener Abhilfe bleibt getrennt (`verwandt`).
2. Kein Sammelthema mit mehr als etwa acht verschiedenen Aspekten. Ein ernster Punkt darf nicht in einem Sammelthema mit Kleinigkeiten verschwinden: Dann eigenes Thema.
3. Ein Eintrag mit mehreren unabhängigen Teilen kommt zum Thema seines wichtigsten Teils; nenne in `kern` des anderen Themas, dass dort ein Teil aus diesem Eintrag mitzunehmen ist.
4. Jeder Eintrag genau einmal, entweder in einem Thema oder in `verworfen`. Verworfen wird nur, was die Gegenprüfung widerlegt hat oder was nachweislich kein Mangel ist.
5. Reihenfolge der Themen: nach Bereich B01 bis B20.
6. Lies zu jedem Thema mit mehr als einem Mitglied die Beschreibungen und Berichtigungen wirklich, nicht nur die Titel.

Prüfen: `python3 A/werkzeuge/endredaktion.py themen A/stand/themen.json`, bis GÜLTIG.
