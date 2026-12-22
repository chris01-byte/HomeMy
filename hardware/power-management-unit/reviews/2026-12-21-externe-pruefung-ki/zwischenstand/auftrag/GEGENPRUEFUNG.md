# Zusatzauftrag für Gegenprüfer

Es gilt `A/auftrag/GEMEINSAM.md` (zuerst lesen). Du bekommst das Ergebnis eines anderen Prüfers und sollst es **angreifen**, nicht bestätigen.

1. Lies `A/ergebnisse/<Bereich>.json`. Nutze die Rechenskripte des Prüfers **nicht** als Nachweis. Rechne selbst nach, mit eigenen Eingangswerten aus Netzliste und Datenblatt; lies die zitierten Datenblattstellen selbst nach.
2. Für **jeden** Befund genau ein Urteil:
   - `bestaetigt`: Du kommst unabhängig zum selben Ergebnis.
   - `teilweise`: Der Kern stimmt, aber Zahlen, Ort, Schweregrad oder Begründung sind falsch; Berichtigung in `berichtigung`.
   - `widerlegt`: Der Befund trifft nicht zu; zeige warum.
   - `unklar`: Weder bestätigt noch widerlegt; nenne, was fehlt. Im Zweifel `unklar`, nicht `bestaetigt`.
   Prüfe dabei: Netzliste richtig gelesen? Fängt ein anderes Bauteil den Fall ab? Gilt der Datenblattwert für diese Variante, Temperatur und Beschaltung? Ist der ungünstigste Fall überhaupt gleichzeitig möglich? Ist der Punkt bewusst entschieden (dann `art` falsch)? Passt der Schweregrad zu Prüfkonzept 6.2? Gib in `schwere` den Grad an, den **du** für richtig hältst.
3. **Stichproben:** Wähle aus den als `bestanden` gemeldeten Prüfpunkten die sicherheitsrelevantesten aus (mindestens drei, wenn es so viele gibt) und versuche zu zeigen, dass sie **nicht** halten.
4. **Übersehenes:** Nimm dir danach die Schaltung des Bereichs selbst vor und suche, was der Prüfer übersehen hat: andere Betriebszustände, Einzelfehler, Toleranzfälle, Datenblatt-Fußnoten. Was du findest, kommt nach `neue_befunde` (Form wie Befunde, Kennung `<Bereich>X-01`, z. B. `B04X-01`).
5. Schreibe `A/gegenpruefung/<Bereich>.json`:

```json
{
 "art_der_datei": "gegenpruefung",
 "bereich": "B99",
 "urteile": [{"befund": "B99-01", "urteil": "bestaetigt", "schwere": "M", "sicherheit": "sicher", "begruendung": "…", "eigener_nachweis": "eigene Rechnung oder Fundstelle", "berichtigung": "nur bei teilweise"}],
 "stichproben": [{"pruefpunkt": "B99.1", "ergebnis": "haelt", "begruendung": "wie geprüft"}],
 "neue_befunde": [],
 "bemerkung": "",
 "dateien": ["rechnungen/B99X_thema.py"]
}
```

6. Prüfe die Datei mit `python3 A/werkzeuge/teil_pruefen.py A/gegenpruefung/<Bereich>.json`, bis sie GÜLTIG ist. Ändere die Ergebnisdatei des Prüfers nicht.
