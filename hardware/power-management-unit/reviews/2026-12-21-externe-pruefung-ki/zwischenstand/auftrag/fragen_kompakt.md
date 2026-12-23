# Auftrag (sparsam): Fragen, Klärungsplan, gewünschte Unterlagen

`A` = A, `P` = P (nur lesen). Eigene Hilfsdateien mit dem Namensanfang `FK_` in `A/notizen/`.

**Eingaben** (jede einmal lesen, nichts weiter suchen):
1. `A/notizen/FK_klaerung.md` – je Thema Titel, Schwere, Zeitpunkt, Sicherheit und das Feld „Klärung“ (326 Themen, per Skript ausgezogen).
2. `A/stand/offen_felder.md` – offene Punkte aus den zwölf Sachfeldern.
3. `A/zusatz/W10.json` (Fragen FQ01–FQ30 und Annahmen), `A/zusatz/W05.json` (Fragen an Bausteinhersteller), `A/zusatz/W16.json` (Lieferant und Unterlagen).
4. `P/hardware/power-management-unit/PRUEFSTAND_ANLEITUNG.md` nur, um Prüfstufe und Messpunkt richtig zu nennen.
Wo eine ältere Angabe (3.) dem Klärungstext (1.) widerspricht, gilt der Klärungstext.

**Ausgaben**

1. `A/stand/fragen.json`: `{"fragen": [{"id": "FK-01", "bereich": "B04", "gruppe": "projektinhaber|hersteller|fertiger", "an": "…", "frage": "…", "annahme": "womit bisher gerechnet wurde", "folge": "was sich je nach Antwort ändert", "themen": ["TH001"]}]}`. Fortlaufend nach Wichtigkeit, zuerst Projektinhaber, dann Hersteller, dann Fertiger/Bestücker. Gleiche Fragen zusammenfassen; Ziel 25 bis 45 Fragen, nichts Entscheidendes weglassen. **Keine** Entscheidungsfragen („Soll Bauteil X geändert werden?“) – die stehen im Änderungspaket. Hier stehen nur Tatsachen, die dem Prüfer fehlen (Akku, BMS, Ladegerät, Wandler, Antriebe, Kabel, Einbauraum, Bausteinverhalten, Fertigerzusagen).
2. `A/bericht/klaerungsplan.md`:
   - **Zuerst klären**: die fünf bis acht Klärungen, von denen die meisten oder schwersten Befunde abhängen, mit Zeitpunkt (vor der Bestellung / vor dem Einschalten / vor den Antrieben).
   - **Messplan** als Tabelle, geordnet nach Prüfstufe: Zweck, Aufbau mit Messpunkt (TP-Nummer) und Messgerät, erwarteter Wert, Grenze „bestätigt / widerlegt“, Befunde, geht es ohne Gefahr für die Platine? Höchstens 40 Zeilen; gleiche Messungen zusammenlegen. Jede Messung mit Antrieben trägt den Hinweis „nur mit ausdrücklicher Freigabe und Aufsicht“.
   - **Fragen an Hersteller auf Englisch**, fertig zum Abschicken, ohne Projekt- oder Personendaten, je Hersteller ein Block; auf Deutsch an den Akkulieferanten.
   - **Gewünschte Unterlagen**: Tabelle Unterlage, von wem, welche Angabe daraus, welche Befunde.
3. Kontrolle per Skript: jede genannte TH-Nummer gibt es in `A/stand/th_nummern.json`; alle Themen der Schwere H und alle mit Sicherheit „verdacht“ kommen im Klärungsplan oder in den Fragen vor (sonst Begründung in deiner Rückgabe).

**Form:** einfaches, klares Deutsch, kurze Sätze, Zahlen mit Einheit und Dezimalkomma. Verweise auf Befunde immer als `[TH123]` (ein Skript ersetzt sie). Keine Arbeitskürzel (F01, ZP1, LA3, W10 …), keine absoluten Pfade, keine Namen von Personen. Der gemeinsame Bauteilsatz des Leistungsteils heißt „Maßnahmenliste, Paket P1“.
