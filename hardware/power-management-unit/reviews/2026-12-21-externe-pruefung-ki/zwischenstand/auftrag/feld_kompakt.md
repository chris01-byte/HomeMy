# Auftrag: Feld in einem Durchgang entscheiden und zu Themen ordnen (sparsame Fassung)

Der Auftraggeber möchte die Prüfung ab jetzt **sparsam** zu Ende bringen. Genauigkeit bleibt wichtig, aber keine neuen Simulationen, keine Wiederholung schon entschiedener Rechnungen, keine langen Zwischentexte. Lies nur, was du brauchst.

Lies `A/auftrag/ENDREDAKTION.md`, dann die Formate in `A/auftrag/einwaende_feld.md` und `A/auftrag/themen_feld.md`. Dein Feld steht in `A/stand/felder.json`. Gib dir die Einträge mit einem kurzen Skript in Portionen unter 25 000 Zeichen aus (je Eintrag: Titel, Beschreibung, Empfehlung, Urteile mit `berichtigung`, Einwände; `nachweis` nur bei Streit).

1. Schreibe `A/stand/einwaende_<Feld>.json` wie dort beschrieben. Unter `entscheidungen` nur wirklich strittige Punkte; einen Widerspruch entscheidest du durch Nachlesen an der Quelle oder eine kurze Rechnung. Liegen mehrere Gegenprüfungen vor, gilt die jüngste mit der besseren Quelle, sofern du keinen Fehler darin findest.
2. Schreibe danach `A/stand/themen_<Feld>.json` wie in themen_feld.md. Im `kern` genau diese Gliederung, damit ein Skript ihn zerlegen kann: „Ursache: … Wirkung: … Abhilfe: … Eintritt: … Schwere …, … . Art: … .“
3. Einträge ohne Urteil einer Gegenprüfung prüfst du als unabhängiger Zweiter und schreibst dein Urteil zusätzlich nach `A/gegenpruefung/E<Feld>.json` (Form GEGENPRUEFUNG.md, `bereich`: "E<Feld>", `stichproben`: [], `neue_befunde`: []), geprüft mit `teil_pruefen.py`.
4. Zum Schluss mit einem Skript: jeder Eintrag des Feldes genau einmal in beiden Dateien.
