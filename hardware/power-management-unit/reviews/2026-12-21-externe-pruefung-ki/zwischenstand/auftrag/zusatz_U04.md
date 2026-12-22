# Zusatzprüfung U04: Systematische Gefährdungsanalyse (STPA und Leitwortverfahren)

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **vierte** Suchrunde; vor dir haben rund 65 Agenten gesucht und fast 400 Einträge geliefert). Ergebnis: `A/zusatz/U04.json`, Befunde `U04-01` … Arbeite nur unter `A`; `REPO`, `~/.claude` und `phase2_gesperrt` sind tabu, auch für Suchbefehle. Setze in jedem Shell-Aufruf den Arbeitsordner mit absolutem Pfad und `|| exit 1`. Lies `A/stand/bekannt.md` erst, wenn deine eigene Tabelle fertig ist.

**Warum diese Runde:** Die freie Suche hat zuletzt noch einen möglichen schweren Fehler gefunden (Spannungsspitze bei einem ganz normalen Schaltvorgang), an dem alle Listenprüfungen vorbeigegangen sind. Deshalb jetzt vollständige Tabellen: jede Zeile, jede Spalte, jede Zelle mit Zahl oder begründetem „nicht möglich“. Eine leere Zelle ist ein Mangel deiner Arbeit und gehört nach `nicht_geprueft`.

**Methode:** nicht vom Bauteil her, sondern vom Schaden her.

1. **Schäden und Gefährdungen** festlegen: Person wird eingeklemmt, getroffen, von fallendem Arm verletzt; Brand, Verbrennung; Akku geschädigt; Platine zerstört; Roboter bleibt unerwartet stehen oder lässt sich nicht ausschalten; Schutz fällt unbemerkt aus.
2. **Regelstruktur** aus Netzliste, Firmware und Verträgen zeichnen (Text oder Mermaid): Bediener, Not-Halt, Taster, Linux-Dienst, Lebenszyklusverwalter, PMU-Firmware, fest verdrahtete Logik, Gate-Treiber, Antriebe, Bremschopper, Akku mit BMS, Ladegerät. Für jede Verbindung: Befehl, Rückmeldung, Verzug, was bei Ausfall gilt.
3. **Unsichere Steueraktionen:** für jede Aktion (Hauptschalter ein und aus, Motion-Freigabe, Stopp geplant, Stopp sofort, Not-Halt, Chopper ein, Ladesperre, Arme ablegen, Quittung, Parameter ändern, Update, Neustart, Service-Zugriff, Herunterfahren) alle vier Fragen: nicht gegeben, obwohl nötig; gegeben, obwohl gefährlich; zu früh, zu spät, falsche Reihenfolge; zu kurz oder zu lang.
4. **Leitwortverfahren** über die Größen Spannung, Strom, Temperatur, Energie, Information, Zeit: kein, mehr, weniger, umgekehrt, zusätzlich, teilweise, anders als. Auch Bedienung durch Haushaltsangehörige, Kinder, Haustiere, Reinigung, Umstellen, Transport, Lagerung.
5. Für jede unsichere Aktion prüfen, was sie in dieser Platine und dieser Firmware wirklich verhindert, und ob der Ausfall der Verhinderung bemerkt würde. Nachweis immer an Netzliste oder Code.
6. **Kombinationen:** Welche Paare aus einem **unbemerkten** bekannten Fehler (nimm dazu nach deiner eigenen Suche `A/stand/bekannt.md`) und einem alltäglichen Ereignis führen zu Verletzung oder Brand? Ordne sie nach Dauer der Unbemerktheit.

Tabelle `A/rechnungen/U04_stpa.csv` (Aktion, Art, Szenario, Verhinderung, Nachweis, bekannt als, Bewertung). Befunde nur, was die bekannten Befunde nicht schon abdecken; die Zuordnung der bekannten Befunde zu den Gefährdungen gehört nach `A/rechnungen/U04_zuordnung.csv`.
