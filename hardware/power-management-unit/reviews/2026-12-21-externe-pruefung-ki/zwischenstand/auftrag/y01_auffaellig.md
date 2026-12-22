# Auftrag: Neue Abweichungen aus der Bauteiltabelle prüfen und als Einträge fassen

Lies `A/auftrag/GEMEINSAM.md`, `A/auftrag/ZUSATZRUNDE.md`, `A/auftrag/GEGENPRUEFUNG.md` und `A/stand/nachweis_bauteile_auffaellig.md`. Der Ersteller der Bauteiltabelle hat dort sieben Abweichungen und drei Berichtigungen notiert, die noch niemand gegengeprüft hat.

1. Prüfe jede Angabe selbst an Datenblatt (Seite), Netzliste, Platine und Unterlagen; rechne Zahlen nach. Suche in `A/stand/bekannt.md`, ob der Punkt schon steht.
2. Was standhält und neu ist, wird ein Eintrag in `A/zusatz/Y01.json` (Form ZUSATZRUNDE.md, Kennungen Y01-01 fortlaufend, `kennung`: "Y01"; Gleichartiges zusammenfassen). Berichtigungen bekannter Einträge gehören nach `bekannte_widersprochen` mit Zahl und Grund. Was nicht standhält, nach `unauffaellig` mit Grund.
3. Weil du die Angaben eines anderen unabhängig geprüft hast, schreibst du zu jedem neuen Eintrag zugleich das Urteil nach `A/gegenpruefung/Y01.json` (Form GEGENPRUEFUNG.md, `bereich`: "Y01", `stichproben`: [], `neue_befunde`: []).
4. Berichtige `A/rechnungen/S03_teile.csv` **nicht**; nenne den richtigen Wert in `bemerkung`.
Beide Dateien mit `python3 A/werkzeuge/teil_pruefen.py` prüfen, bis GÜLTIG. Notizen `A/notizen/Y01.md`.
