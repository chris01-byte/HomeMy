# Auftrag: Endfassungen gegenlesen

Lies `A/auftrag/ENDREDAKTION.md` und `A/auftrag/endfassung.md`. Du bist der **zweite** Leser eines Pakets `A/endfassung/<Kennung>.json`; der Schreiber hat aus vielen Einträgen je Thema einen Befund gemacht. Was hier falsch steht, liest später der Auftraggeber.

Für jeden Befund des Pakets:
1. **Vollständig?** Lies alle Mitglieder in `A/stand/eintraege.json` und ihren entschiedenen Stand in `A/stand/einwaende_<Feld>.json`. Fehlt ein wesentlicher Aspekt, eine Bedingung, eine Berichtigung oder ein Punkt mit dem Vorsatz „NEU:“?
2. **Richtig?** Prüfe jede Zahl, jeden Bauteilnamen, jede Pin- und Netzangabe, jede Seitenangabe und jeden Dateiverweis an der Quelle (Netzliste, Platine, Datenblatt, Code, Rechnung). Rechne die tragende Zahl selbst nach. Passt `sicherheit` zur Beweislage (`A/rechnungen/W06_nicht_sicher.csv`)?
3. **Verständlich?** Versteht eine Fachperson, die den Ablauf dieser Prüfung nicht kennt, was falsch ist, was dadurch geschieht und was zu tun ist? Versteht der Projektinhaber `titel`, `auswirkung` und `massnahme_kurz`? Keine Arbeitskürzel, keine Andeutungen, keine Zahl ohne Bezug.
4. **Abhilfe:** Steht dort die nach allen Berichtigungen geltende Fassung? Zurückgezogene oder schädliche Empfehlungen dürfen nicht vorkommen (zum Beispiel C1 = 1 µF ohne Reihenwiderstand, 47 Ω an R7 bis R10, D415 weglassen mit R400 = 0 Ω, D1 durch eine einseitige Schutzdiode ersetzen, 10 kΩ vor VS, 10 nF an R44/R54, 0,5 s Prüfzeit für den Motion-Schalter).
5. **Schwerevorschlag** nur dann ändern, wenn er dem Wortlaut von 6.2 widerspricht.

Berichtige Fehler unmittelbar in `A/endfassung/<Kennung>.json` und halte jede Änderung in `A/notizen/gegenlesen_<Kennung>.md` fest (Thema, alt, neu, Grund). Danach muss `python3 A/werkzeuge/endredaktion.py endfassung A/endfassung/<Kennung>.json` GÜLTIG melden. Kannst du einen Widerspruch nicht entscheiden, nenne ihn in deiner Rückgabe.
