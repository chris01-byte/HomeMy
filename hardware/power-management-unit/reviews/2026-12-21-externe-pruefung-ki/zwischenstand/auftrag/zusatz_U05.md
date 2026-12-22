# Zusatzprüfung U05: Alterung, Umgebung, Verschleiß und Lebensdauer

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **vierte** Suchrunde; vor dir haben rund 65 Agenten gesucht und fast 400 Einträge geliefert). Ergebnis: `A/zusatz/U05.json`, Befunde `U05-01` … Arbeite nur unter `A`; `REPO`, `~/.claude` und `phase2_gesperrt` sind tabu, auch für Suchbefehle. Setze in jedem Shell-Aufruf den Arbeitsordner mit absolutem Pfad und `|| exit 1`. Lies `A/stand/bekannt.md` erst, wenn deine eigene Tabelle fertig ist.

**Warum diese Runde:** Die freie Suche hat zuletzt noch einen möglichen schweren Fehler gefunden (Spannungsspitze bei einem ganz normalen Schaltvorgang), an dem alle Listenprüfungen vorbeigegangen sind. Deshalb jetzt vollständige Tabellen: jede Zeile, jede Spalte, jede Zelle mit Zahl oder begründetem „nicht möglich“. Eine leere Zelle ist ein Mangel deiner Arbeit und gehört nach `nicht_geprueft`.

**Gebiet:** Was ist am ersten Tag in Ordnung, nach einem oder fünf Jahren im Haushalt aber nicht mehr? Annahme, wenn nichts anderes festgelegt ist: 10 h Betrieb am Tag, 24 h am Akku, 40 °C eingebaut, 1 bis 3 Ein- und Ausschaltungen und 20 bis 200 Motion-Freigaben und Stopps am Tag, Transport und Lagerung −20 bis 60 °C, Küche und Bad mit Feuchte, Fett und Staub, Fahrstöße.

1. **Elkos** C312, C313 und alle anderen: Rippelstrom, Eigenerwärmung, Lebensdauer nach Herstellerformel, Verhalten bei −20 °C und nach langer Lagerung.
2. **MLCC, Folien, Widerstände, NTC, Shunts, TVS:** Alterung, Drift, Gleichspannungsverlust, Feuchte (hochohmige Teiler), Wirkung auf **jede** Schwelle und Zeit, die einen Schutz bestimmt; Risse durch Temperaturwechsel und Verformung (Lage der Bauteile zu Klemmen, Schrauben und Rand).
3. **Lötstellen und Kupfer:** Temperaturhub im Betrieb je Leistungshalbleiter, Ermüdung nach einem gängigen Modell mit Angabe der Unsicherheit, Vias bei Tg 130, Einpressverbindungen unter Vibration, Setzen der M5-Verschraubung, Kriechen unter Druck.
4. **Halbleiter:** wiederholte Beanspruchung beim Einschalten und Stoppen (Temperaturhub im Linearbetrieb, Zahl der Vorgänge), Schwellenspannungsdrift, Leckstrom heiß, wiederholte Avalanche.
5. **Stecker und Taster:** Steckzyklen, Kontaktkorrosion bei kleinen Strömen, Lockern, Vibration.
6. **Flash und Zähler:** Schreiblast aus Protokoll, Verlauf, Akkudaten, Parametern je Tag aus dem Code gerechnet, gegen Löschzyklen; was passiert beim Verschleiß; Überläufe von Zählern und Zeitstempeln.
7. **Akku:** steigender Innenwiderstand und sinkende Kapazität: Wann lösen die Unterspannungsstufen im normalen Betrieb aus, was macht das mit Stopp und Herunterfahren?
8. **Umgebung:** Betauung, Kriechströme, Staub auf Kühlflächen, Insekten; Folgen des fehlenden Schutzlacks (Entscheidung E8) über die Zeit.

Tabelle `A/rechnungen/U05_alterung.csv` (Teil, Mechanismus, Wert neu, Wert nach 1 und 5 Jahren, Grenze, Folge, wird bemerkt?). Unterscheide klar, was für den Prototyp gilt und was erst für Rev B oder das Produkt.
