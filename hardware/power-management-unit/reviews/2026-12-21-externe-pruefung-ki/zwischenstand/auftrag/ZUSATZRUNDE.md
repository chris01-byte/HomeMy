# Zusatzauftrag für die zweite Suchrunde

Es gilt `A/auftrag/GEMEINSAM.md` (zuerst lesen, mit Ausnahme der Abschnitte zur Ergebnisdatei) und `A/auftrag/NACHGEREICHT.md`. Die erste Runde hat die Platine nach den 20 Bereichen des Prüfkonzepts geprüft, jeder Befund wurde gegengeprüft. Du suchst jetzt mit einer **anderen Methode** nach dem, was dabei übersehen wurde. Der Projektinhaber will ausdrücklich größte Gründlichkeit und Genauigkeit.

1. Arbeite deinen Auftrag zuerst **vollständig selbst** ab, ohne die bekannten Befunde zu lesen.
2. Lies **danach** `A/stand/bekannt.md` (alle bisherigen Befunde als Liste; Einzelheiten bei Bedarf in `A/ergebnisse/*.json` und `A/gegenpruefung/*.json`) und gleiche ab:
   - schon bekannt und von dir unabhängig gefunden → Kennung in `bekannte_bestaetigt`;
   - du kommst zu einem anderen Ergebnis → `bekannte_widersprochen` mit Grund und Zahlen;
   - neu → `befunde`. Gleichartiges zu **einem** Befund zusammenfassen. Ein bekannter Befund mit einer wesentlichen neuen Folge oder Ursache ist neu, wenn sich dadurch Schwere oder Abhilfe ändern.
3. Bevor du etwas als neu meldest, versuche es zu widerlegen (GEMEINSAM, Abschnitt 4, Nummer 5). Lieber ein sicherer Befund als drei unsichere; aber lass nichts weg, was gefährlich sein könnte, sondern melde es als `verdacht` mit `klaerung`.
4. `unauffaellig`: was du geprüft und für gut befunden hast (kurze Stichpunkte, mit Zahlen). `nicht_geprueft`: was du nicht geschafft hast, mit Grund.
5. Ergebnis nach `A/zusatz/<Kennung>.json`:

```json
{
 "art_der_datei": "zusatz", "kennung": "F01", "umfang": "was untersucht wurde", "vorgehen": "wie, in wenigen Sätzen",
 "befunde": [ {"id": "F01-01", "bereich": "B04", "pruefpunkt": "B04.8", "schwere": "M", "art": "neu", "sicherheit": "sicher", "titel": "…", "ort": {"refdes": ["…"]}, "beschreibung": "…", "nachweis": "…", "empfehlung": "…", "auswirkung": "…", "klaerung": "bei verdacht", "quellen": ["…"]} ],
 "bekannte_bestaetigt": ["B05-01"], "bekannte_widersprochen": [ {"befund": "B99-01", "grund": "…"} ],
 "unauffaellig": ["…"], "nicht_geprueft": ["…"], "fragen": [], "annahmen": ["…"], "dateien": ["rechnungen/F01_fmea.csv"]
}
```
`bereich` und `pruefpunkt`: der am besten passende Prüfbereich bzw. Prüfpunkt des Prüfkonzepts. Eigene Skripte unter `A/rechnungen/`, Notizen unter `A/notizen/`, Dateinamen mit deiner Kennung beginnen. Prüfen mit `python3 A/werkzeuge/teil_pruefen.py A/zusatz/<Kennung>.json`, bis GÜLTIG.
