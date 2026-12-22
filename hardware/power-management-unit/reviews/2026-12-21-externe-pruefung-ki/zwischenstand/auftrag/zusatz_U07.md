# Zusatzprüfung U07: Zweite unabhängige Schwellen- und Zeitentabelle

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **vierte** Suchrunde; vor dir haben rund 65 Agenten gesucht und fast 400 Einträge geliefert). Ergebnis: `A/zusatz/U07.json`, Befunde `U07-01` … Arbeite nur unter `A`; `REPO`, `~/.claude` und `phase2_gesperrt` sind tabu, auch für Suchbefehle. Setze in jedem Shell-Aufruf den Arbeitsordner mit absolutem Pfad und `|| exit 1`. Lies `A/stand/bekannt.md` erst, wenn deine eigene Tabelle fertig ist.

**Warum diese Runde:** Die freie Suche hat zuletzt noch einen möglichen schweren Fehler gefunden (Spannungsspitze bei einem ganz normalen Schaltvorgang), an dem alle Listenprüfungen vorbeigegangen sind. Deshalb jetzt vollständige Tabellen: jede Zeile, jede Spalte, jede Zelle mit Zahl oder begründetem „nicht möglich“. Eine leere Zelle ist ein Mangel deiner Arbeit und gehört nach `nicht_geprueft`.

**Gebiet:** jede Schwelle, jede Verzögerung, jeder Messbereich der Platine und der Firmware. Zweck: Der Abschlussbericht braucht eine einzige, richtige Tabelle, und Widersprüche zwischen den bisherigen Befunden müssen auffallen.

1. Rechne **ohne** Blick in fremde Ergebnisse aus Netzliste, Stückliste und Datenblatt für jede Größe min/typ/max (Eckwerte und zusätzlich Streuungsrechnung mit 100 000 Ziehungen, 0,1-%- und 99,9-%-Wert): Hauptschalter (Unterspannung ein und aus, Überspannung, Überstrom, Kurzschluss, Rückstrom, alle Zeiten), Motion-Gate (Überstrom, Kurzschluss, Unterspannung, Rampe, Strommessung), eFuses (Strom, Überspannung, Unterspannung, Rampe, Wiedereinschalten), Chopper (ein, aus, Freigabe, Temperatur, Bankfühler), Motion-Überspannung über U35, Always-on, 5 V, 3,3 V, Reset- und Watchdogzeiten, Tasterzeiten, Startfenster, Not-Halt-Kette, Temperaturmessung, ADC-Kanäle mit und ohne Abgleich, INA228, dazu die Software-Schwellen mit Messfehler, Filter und Zeitraster. Getrennt nach 25 °C, 0 bis 60 °C und 85 °C.
2. Zeichne die Staffelung für Spannung, Strom, Temperatur und Zeit: Wer schaltet zuerst, wo überlappen sich die Streubänder, gegen welche Bauteilgrenze?
3. **Danach** lies alle Einträge in `A/ergebnisse`, `A/gegenpruefung` und `A/zusatz` und suche jede Zahl zu diesen Größen. Liste `A/rechnungen/U07_widersprueche.csv`: Größe, Zahl, Kennung, eigene Zahl, wer hat recht, warum. Prüfe strittige Stellen am Datenblatt.
4. Tabelle `A/rechnungen/U07_schwellen.csv` und eine lesbare Fassung `A/rechnungen/U07_schwellen.md` (für den Bericht, mit Rechenweg und Quellen in Fußnoten).

Befunde sind neue Überlappungen oder falsche Reihenfolgen; reine Zahlenfehler in vorhandenen Einträgen gehören nach `bekannte_widersprochen`.
