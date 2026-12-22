# Zusatzprüfung T01: Einzelstellen im Kupfer und Stromfestigkeit jedes Leistungswegs

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **dritte** Suchrunde; vor dir haben rund 45 Agenten gesucht und 346 Einträge geliefert). Ergebnis: `A/zusatz/T01.json`, Befunde `T01-01` …

**Methode:** Kupfergraph aus der Platinendatei, vollständig für alle Netze. Sichtprüfungen haben einzelne solche Stellen gefunden (Schutzdioden an einer dünnen Bahn, zwei Schutzfunktionen an einem Via). Du suchst sie jetzt **lückenlos**.

1. Baue mit `pcbnew` für jedes Netz den Verbindungsgraphen: Pads, Bahnstücke, Vias und Flächen (gefüllte Zonen je Lage in zusammenhängende Teilflächen zerlegt; Verbindungen Fläche–Pad mit Wärmestegen einzeln). Prüfe den Graphen an bekannten Beispielen.
2. Bestimme für jedes Netz alle **Brücken** (Bahn, Via, Wärmesteg, Engstelle einer Fläche), deren Ausfall mindestens einen Bauteilanschluss abtrennt, und welche Anschlüsse das sind. Bewerte jede Brücke, die zwei oder mehr Anschlüsse oder zwei Funktionen zugleich abtrennt, und jede in einem Schutz-, Stopp-, Mess- oder Versorgungspfad: Was fällt aus, wird es bemerkt, ist es gefährlich (Klassen S/E/V/G wie in den Aufträgen F01–F07)?
3. Bestimme für **jedes Bauteil, das im Betrieb oder im Fehlerfall mehr als 0,5 A führt** (Leistungspfad, Schutz- und Freilaufdioden, Elkos, Stützkondensatoren an Schaltern, Bankleitung, Netzbrücken, eFuse-Ausgänge, 5-V-Netz, Gate-Treiber, Rückleitungen) den ganzen Kupferweg beider Anschlüsse bis zur Quelle oder zum großen Kupfer: engster Querschnitt, Zahl und Bohrung der Vias, Widerstand, Induktivität überschlägig, Dauerstrom und Schmelzintegral gegen den wirklichen Strom (Dauer, Spitze, Fehlerfall bis zum Ansprechen der Schutzstufe). Ein gutes Bauteil an einer zu dünnen Leitung ist wirkungslos.
4. Tabellen `A/rechnungen/T01_bruecken.csv` und `A/rechnungen/T01_strompfade.csv`.
