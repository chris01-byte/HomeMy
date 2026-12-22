# Auftrag: Feldthemen zusammenlegen (sparsame Fassung)

Lies `A/auftrag/ENDREDAKTION.md` (Regeln 1 bis 4) und dann nur `A/stand/themen_kompakt.md`: alle Themen aller Felder mit Titel, vorläufiger Schwere, Mitgliedern und Querverweisen, am Ende die Nachzügler. Volle Texte stehen in `A/stand/themen_<Feld>.json` und `A/stand/eintraege.json`; öffne dort nur, was du zum Entscheiden brauchst.

1. **Zusammenlegen**, wenn zwei Themen dieselbe Ursache und dieselbe Abhilfe haben oder ein Thema nur ein Teil des anderen ist. Nicht zusammenlegen, wenn nur die Wirkung gleich ist. Ein ernster Punkt darf nicht in einem Sammelthema verschwinden; kein Thema mit mehr als etwa acht verschiedenen Aspekten.
2. **Kleinigkeiten bündeln:** Mehrere Themen der Stufe I zum selben Dokument oder zur selben Tabelle dürfen zu einem Thema werden, ebenso N-Themen mit derselben Maßnahme.
3. **Querverweise:** Prüfe jeden, der auf eine Dublette hindeutet. Reine Abstimmungshinweise brauchen nichts; sie stehen schon in den Texten.
4. **Nachzügler:** jeden einem Thema zuordnen (`nach`) oder als eigenes Thema führen (`nach` weglassen).

Schreibe `A/stand/zusammenlegungen.json`:
```json
{"zusammen": [{"in": "L3-10", "dazu": ["F1-07"], "titel": "nur wenn der alte Titel nicht mehr passt", "ergaenzen": "ein bis drei Sätze, die im Zielthema fehlen, sonst leer", "grund": "…"}],
 "verschieben": [{"eintrag": "B99-01", "von": "L1-03", "nach": "P1-04", "grund": "…"}],
 "nachzuegler": [{"eintrag": "Y01-01", "nach": "S2-09", "ergaenzen": "was im Zielthema zu ergänzen ist"}, {"eintrag": "Y01-02"}],
 "verworfen": []}
```
Danach `python3 A/werkzeuge/kompakt.py zusammen` und `python3 A/werkzeuge/endredaktion.py themen A/stand/themen.json` ausführen, bis beide ohne Fehler sind.
