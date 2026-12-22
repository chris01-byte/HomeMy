# Schiedsspruch ZT1 (T04-01, T04-02)

Drei Prüfer haben T04-01 und T04-02 unabhängig voneinander nachgerechnet: `A/gegenpruefung_einzeln/ZT1a.json`, `ZT1b.json`, `ZT1c.json`, mit Notizen und Skripten unter `A/notizen/ZT1*` und `A/rechnungen/ZT1*`. Der Finder ist T04 (`A/zusatz/T04.json`).

1. Stelle in `A/notizen/ZT1_schied.md` eine Tabelle auf: Annahmen, Eingangswerte und Ergebnisse aller vier nebeneinander (Akkuschleife, Kapazität am Bus, Verzugszeiten, Abschaltgeschwindigkeit der Gates, Stromwert beim Abreißen, tiefste Spannung an U1 und U11, betroffene Ströme).
2. Finde für jede Abweichung den Grund. Prüfe die strittigen Eingangswerte selbst in Netzliste, Platinendatei und Datenblatt und rechne die strittigen Teile selbst neu. Keine Mehrheitsentscheidung ohne Grund.
3. Entscheide: tritt der Fall ein, ab welchem Strom, mit welcher Sicherheit, welche Schwere nach Prüfkonzept 6.2, und welche Abhilfe wirkt (mit Werten, Bauform und Ort)? Was lässt sich nur messen, und wie misst man es gefahrlos?
4. Schreibe das Ergebnis nach `A/gegenpruefung/ZT1.json` (Form der Gegenprüfung, `bereich: "ZT1"`), je ein Urteil für T04-01 und T04-02 mit den endgültigen Zahlen. In `berichtigung` stehen die berichtigten Zahlen und am Schluss „EMPFEHLUNG:“. Neue Befunde der drei Prüfer, die standhalten, übernimmst du nach `neue_befunde` mit neuer Kennung N31-01 fortlaufend (Dubletten weglassen, mit Grund in `bemerkung`).
