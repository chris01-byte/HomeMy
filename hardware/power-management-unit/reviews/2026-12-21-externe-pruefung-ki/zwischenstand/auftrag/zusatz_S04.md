# Zusatzprüfung S04: Empfohlene Betriebsbedingungen, Pegel und Layoutvorgaben aller ICs

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md`. Ergebnis: `A/zusatz/S04.json`, Befunde `S04-01` …

Vom Datenblatt nach außen, für **jeden** aktiven Baustein (alle U, Q20, Q21, Q41–Q44):
1. Empfohlene Betriebsbedingungen Zeile für Zeile (Versorgung, Eingangsbereiche, Flanken, Ausgangsströme, Kondensatoren mit wirksamem Wert, Temperatur, Lastkapazität, Mindestlast) gegen die wirkliche Beschaltung mit min/typ/max.
2. **Pegelmatrix:** für jede Digitalverbindung zwischen zwei Bausteinen VOH/VOL des Treibers bei wirklichem Strom und kleinster/größter Versorgung gegen VIH/VIL des Empfängers bei seiner Versorgung, auch zwischen den Bereichen Always-on, geschaltete 3,3 V, 5 V und Chopper; dazu Pull-ups, Open-Drain-Lasten, Teiler und Zustände, in denen eine Seite stromlos ist. Programmatisch aus der Netzliste aufstellen, Kennwerte aus den Datenblättern; Tabelle nach `A/rechnungen/S04_pegel.csv`.
3. Layoutvorgaben und Anwendungshinweise des Herstellers (Abschnitte Layout Guidelines, Application, Detailed Description, Fußnoten) gegen die wirkliche Platine (Abstände messen).
4. Anlauf- und Abschaltverhalten der Versorgungen: monotoner Anstieg, Reihenfolge, Rückwärtsspeisung, Reset-Schwellen gegen Mindestspannung der Bausteine.
