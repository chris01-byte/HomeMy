# Zusatzprüfung U09: Zweite unabhängige Prüfung aller Dioden, Stecker, Klemmen und passiven Teile

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **vierte** Suchrunde; vor dir haben rund 65 Agenten gesucht und fast 400 Einträge geliefert). Ergebnis: `A/zusatz/U09.json`, Befunde `U09-01` … Arbeite nur unter `A`; `REPO`, `~/.claude` und `phase2_gesperrt` sind tabu, auch für Suchbefehle. Setze in jedem Shell-Aufruf den Arbeitsordner mit absolutem Pfad und `|| exit 1`. Lies `A/stand/bekannt.md` erst, wenn deine eigene Tabelle fertig ist.

**Warum diese Runde:** Die freie Suche hat zuletzt noch einen möglichen schweren Fehler gefunden (Spannungsspitze bei einem ganz normalen Schaltvorgang), an dem alle Listenprüfungen vorbeigegangen sind. Deshalb jetzt vollständige Tabellen: jede Zeile, jede Spalte, jede Zelle mit Zahl oder begründetem „nicht möglich“. Eine leere Zelle ist ein Mangel deiner Arbeit und gehört nach `nicht_geprueft`.

**Gebiet:** alle D-, J-, R-, C-, L-, RSH-, TH-, TP-, NT-, H- und SW-Teile. Verpolte Dioden, falsch gezählte Stecker, zu kleine Spannungsfestigkeit und falsche Bauformen sind klassische Fehler; deshalb zweimal unabhängig.

1. **Dioden und LEDs:** Kathode laut Datenblatt, Pad-Nummer im Symbol, Pad-Nummer im Footprint, Markierung auf dem Bestückungsdruck, Netz an Anode und Kathode, gewollte Funktion; Sperrspannung, Dauer- und Pulsstrom, Leckstrom heiß, ein- oder zweiseitig bei TVS.
2. **Stecker und Klemmen:** Pinzählung laut Herstellerzeichnung (Ansicht Leiterplattenseite oder Steckseite!), Belegung gegen `PRUEFSTAND_ANLEITUNG.md`, Kabelliste, Aufdruck und Vertrag, Strom je Kontakt, Steckrichtung, Verwechslung, Zugänglichkeit; gepolte Gegenstücke in der externen Stückliste.
3. **Widerstände:** Wert in Schaltplan, Stückliste und Bestellnummer (Bestellnummer entschlüsseln!), Toleranz, Leistung bei der größten Spannung, Spannungsfestigkeit der Bauform, Impulslast; Shunts mit Kelvin-Anschluss.
4. **Kondensatoren:** Wert, Spannung, Dielektrikum, Bauform aus der Bestellnummer entschlüsselt, Gleichspannungsverlust, Polarität der Elkos samt Aufdruck, Mindest- und Höchstwerte der Regler (Stabilität von U12, U15, U30).
5. **Footprints** gegen Herstellerzeichnung: Lochdurchmesser gegen Stift mit Toleranz, Raster, Pads, Höhe, Körperabstände.
6. Vergleich Netzliste gegen Stückliste gegen Bestückungsdatei für **alle** 408 Bauteile (Wert, Teilenummer, Bauform, Lage, Drehung, Bestückungsart).
7. Vollständige Tabelle `A/rechnungen/U09_teile.csv` (eine Zeile je Bauteil, Bewertung, Quelle mit Seite).
