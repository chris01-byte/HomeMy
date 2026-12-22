# Auftrag: Vollständigkeitskritik

Lies `A/auftrag/ENDREDAKTION.md`. Du prüfst nicht die Platine, sondern die **Prüfung**. Lies das Prüfkonzept (`P/…/PRUEFKONZEPT.md`, alle Abschnitte), `A/stand/bekannt.md`, die Ergebnisse je Bereich (`A/ergebnisse`, `A/gegenpruefung`, `A/zusatz`) und die Listen `nicht_geprueft`, `annahmen`, `fragen`.

Frage dich: Welche Aussage könnte im Abschlussbericht stehen, die nicht wirklich geprüft ist? Welche Fehlerart hätte keine der bisherigen Methoden gefunden? Welcher Prüfpunkt ist nur mit Annahmen oder nur auf dem Papier „bestanden“? Wo beruhen mehrere Befunde auf derselben ungeprüften Annahme? Wo stützt sich ein Urteil auf ein Datenblatt der falschen Fassung oder Variante? Welche Unterlage wurde von niemandem ganz gelesen (gleiche die Dateiliste des Pakets mit den Notizen und Quellen ab)?

Ergebnis nach `A/stand/luecken_<Nummer>.json`: `{"luecken": [{"nr": 1, "gewicht": "hoch|mittel|gering", "was": "…", "warum_wichtig": "…", "beleg": "…", "auftrag": "genau formulierter Prüfauftrag, mit dem ein frischer Prüfer die Lücke schließt"}], "gut_abgedeckt": ["…"], "unbewiesene_annahmen": [{"annahme": "…", "betrifft": ["…"], "wie_klaeren": "…"}]}`. Nur Lücken nennen, die du an den Dateien belegen kannst; höchstens 15, nach Gewicht geordnet.
