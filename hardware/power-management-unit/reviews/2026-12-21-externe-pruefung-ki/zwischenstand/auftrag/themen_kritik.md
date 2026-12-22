# Auftrag: Themengruppen kritisch prüfen

Lies `A/auftrag/ENDREDAKTION.md` und `A/auftrag/themen_bilden.md`, dann `A/stand/themen.json`, `A/stand/eintraege.md` und zu jedem Thema mit mehr als einem Mitglied sowie zu jedem Einzelthema ab Schwere M die vollen Texte in `A/stand/eintraege.json`.

Suche: (1) Themen, die noch dasselbe beschreiben und zusammengehören; (2) Einträge, die fälschlich zusammengelegt wurden (andere Ursache, andere Abhilfe) oder deren ernster Teil in einem Sammelthema untergeht; (3) Teile eines Eintrags, die in keinem Thema mehr vorkommen; (4) verworfene Einträge, die nicht widerlegt sind; (5) falscher Bereich. Schreibe deine Änderungsvorschläge nach `A/stand/themen_kritik_<Nummer>.json`: `{"aenderungen": [{"art": "zusammenlegen|trennen|verschieben|aufnehmen|bereich", "themen": ["TH001"], "eintraege": ["B05-01"], "grund": "…", "vorschlag": "…"}]}`. Ändere `themen.json` nicht.
