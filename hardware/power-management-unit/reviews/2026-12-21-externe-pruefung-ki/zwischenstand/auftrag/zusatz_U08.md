# Zusatzprüfung U08: Zweite unabhängige Pin-für-Pin-Prüfung aller ICs, Transistoren und Module

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **vierte** Suchrunde; vor dir haben rund 65 Agenten gesucht und fast 400 Einträge geliefert). Ergebnis: `A/zusatz/U08.json`, Befunde `U08-01` … Arbeite nur unter `A`; `REPO`, `~/.claude` und `phase2_gesperrt` sind tabu, auch für Suchbefehle. Setze in jedem Shell-Aufruf den Arbeitsordner mit absolutem Pfad und `|| exit 1`. Lies `A/stand/bekannt.md` erst, wenn deine eigene Tabelle fertig ist.

**Warum diese Runde:** Die freie Suche hat zuletzt noch einen möglichen schweren Fehler gefunden (Spannungsspitze bei einem ganz normalen Schaltvorgang), an dem alle Listenprüfungen vorbeigegangen sind. Deshalb jetzt vollständige Tabellen: jede Zeile, jede Spalte, jede Zelle mit Zahl oder begründetem „nicht möglich“. Eine leere Zelle ist ein Mangel deiner Arbeit und gehört nach `nicht_geprueft`.

**Gebiet:** alle U-, Q- und Modulbauteile. Ein vertauschter Pin macht die Platine unbrauchbar; deshalb zweimal unabhängig. Die erste Prüfung (B03) war nicht fehlerfrei: Zwei ihrer Aussagen hielten der Gegenprüfung nicht stand.

1. Erstelle **ohne** Blick in Symbol oder Netzliste für jede bestellte Teilenummer aus dem Datenblatt der genauen Gehäusevariante eine Tabelle Pinnummer → Name → Art → Pflichtbeschaltung (auch EP, NC, „muss an Masse“, „offen lassen“, interne Pull-ups). Prüfe die Bestellbezeichnung Zeichen für Zeichen (Gehäuse, Ausgangsspannung, Schwelle, Zeitvariante, Polarität, Temperaturbereich, Automotive).
2. Vergleiche maschinell mit Symbol, Netzliste und Platinen-Pad (Pinnummer, Netz, Lage des Pads, Pin-1-Markierung, Drehsinn, Ansicht von oben oder unten im Datenblatt).
3. Prüfe je Pin, ob das Netz fachlich richtig ist: Eingang an Ausgang, Polarität, Versorgung, nicht benutzte Eingänge, Pflicht-Kondensatoren mit Wert, Abstand und Spannungsfestigkeit, Pull-up an jedem Open-Drain-Ausgang.
4. Footprint: Padmaße und Raster gegen das Landmuster des Herstellers oder die Gehäusezeichnung (min/max), EP-Größe, Lotpaste, Wärmevias, Abstand zwischen Pads, Lötstoppmaske.
5. Vollständige Tabelle `A/rechnungen/U08_pins.csv` (eine Zeile je Pin, Bewertung, Seite im Datenblatt). Jede Abweichung bis zum Ende klären.
