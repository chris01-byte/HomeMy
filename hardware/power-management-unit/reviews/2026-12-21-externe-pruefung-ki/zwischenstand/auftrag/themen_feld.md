# Auftrag: Einträge eines Feldes zu Themen zusammenführen

Lies `A/auftrag/ENDREDAKTION.md` und die Regeln in `A/auftrag/themen_bilden.md` (Form, was ein Thema ist). Dein Feld und seine Einträge stehen in `A/stand/felder.json`. Was nach allen Berichtigungen und Einwänden gilt, steht je Eintrag in `A/stand/einwaende_<Feld>.json` (Pflichteingang; `gilt_jetzt`, `abhilfe`, `eintritt` und `schwere_vorschlag` gehen in `kern` ein). Lies **alle** Einträge deines Feldes vollständig in `A/stand/eintraege.json` (Beschreibung, Nachweis, Empfehlung, Urteile mit Berichtigung, Einwände), nicht nur die Titel. Ein Skript, das dir die Einträge deines Feldes in Portionen unter 25 000 Zeichen ausgibt, hilft.

Schreibe `A/stand/themen_<Feld>.json`: `{"feld": "L1", "themen": [{"id": "L1-01", "titel": "…", "bereich": "B04", "mitglieder": ["…"], "leit": "…", "kern": "…", "verwandt": ["L1-04"], "offen": "was der Schreiber an den Primärdaten noch klären muss, oder leer"}], "verworfen": [{"id": "…", "grund": "…"}], "querverweise": [{"eintrag": "B05-01", "gehoert_auch_zu": "Feld F1: Sperre beim Einschalten", "grund": "…"}]}`.

Zusätzlich zu den Regeln in themen_bilden.md:
1. In `kern` stehen Ursache, Wirkung und Abhilfe so, wie sie **nach allen Berichtigungen und Einwänden** gelten.
2. In `offen` steht jeder noch unentschiedene Widerspruch mit beiden Zahlen und den Fundstellen.
3. `querverweise`: jeder Eintrag, von dem du glaubst, dass sein Kern (oder ein selbständiger Teil) in ein anderes Feld gehört oder dort eine Dublette hat. Sieh dazu in `A/stand/eintraege.md` nach.
4. Prüfe zum Schluss mit einem Skript, dass jeder Eintrag deines Feldes genau einmal vorkommt.
