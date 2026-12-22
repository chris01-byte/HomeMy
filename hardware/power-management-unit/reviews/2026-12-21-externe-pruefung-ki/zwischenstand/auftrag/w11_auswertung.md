# Kontrollversuch, Schritt 3: Auswertung

Lies `A/stand/W11_schluessel.json`, `A/stand/W11_schluessel_befunde.json`, `A/kopie/W11/ergebnis_A.json`, `ergebnis_B.json`, `ergebnis_C.json`.

1. Trefferquote je Fehlerklasse und Schwierigkeit für A, B und beide zusammen, mit 95-%-Vertrauensbereich (Clopper-Pearson). Ein Treffer zählt nur, wenn Ort **und** Art des Fehlers stimmen. Weil die Prüfer wussten, dass die Kopie verändert ist, sind die Quoten eine obere Grenze.
2. Anteil der falschen Befunde, die C widerlegt hat, und Anteil der echten, die C bestätigt hat.
3. Fang-Wiederfang-Schätzung: aus den Kontrollprüfungen und aus der echten Prüfung (welche Themen wurden unabhängig von mehreren Prüfern gefunden? Grundlage: `A/stand/eintraege.json`, Dubletten in den Feldern `berichtigung` mit „DOPPELT ZU“, `bekannte_bestaetigt` in `A/zusatz/*.json`). Schätze je Gebiet, wie viele Befunde ab M wahrscheinlich noch fehlen, mit ehrlicher Spanne und den Voraussetzungen der Methode.
4. Haben A oder B in der Kopie etwas gemeldet, das **kein** eingebauter Fehler ist und auch in keinem bekannten Befund steht? Prüfe an `P`, ob es ein echter, neuer Fehler ist. Wenn ja: als Befund nach `A/zusatz/W11.json` (Form ZUSATZRUNDE.md, Kennung W11-01 …). Wenn nein: `A/zusatz/W11.json` mit leerer Befundliste und der Zusammenfassung in `unauffaellig`.
5. Für jede Fehlerklasse unter 80 % Trefferquote: Welches Verfahren findet sie besser? Wende dieses Verfahren einmal vollständig auf die echte Platine `P` an und halte das Ergebnis fest (neue Befunde wie unter 4).
6. Schreibe `A/stand/W11_wirksamkeit.md`: ein bis zwei Seiten, verständlich für den Projektinhaber, als Anlage zum Abschnitt „Grenzen dieser Prüfung“.
