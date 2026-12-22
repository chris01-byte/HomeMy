# Zusatzprüfung F05: Fehlerarten jedes einzelnen Bauteils (FMEA)

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md`. Ergebnis: `A/zusatz/F05.json`, Befunde `F05-01` …

**Umfang:** Blätter 06a_aon_wake_p1 und _p2 (Always-on, Taster, Startfenster, Selbsthaltung, Hauptfehler-Latch). Bauteile des Blatts: `python3 A/werkzeuge/zeige.py blatt <Blattname>`.

1. Erzeuge aus dem Datenmodell eine **vollständige** Liste: jedes Bauteil mit seinen Fehlerarten. Widerstand: offen, Wert stark daneben (kurz, wo bauartbedingt möglich). Kondensator: kurz, offen. Diode und Schutzdiode: kurz, offen, falsch herum bestückt. MOSFET/Transistor: Drain-Source kurz, Gate offen, Gate-Source kurz, Drain oder Source offen. IC: jeder Pin offen (kalte Lötstelle), benachbarte Pins kurz, jeder Ausgang hängt auf 0 und auf 1, Versorgungs- oder Massepin offen. Optokoppler: LED offen, Transistor kurz. Stecker und Kabel: Ader offen, Schluss zur Nachbarader, zur Masse und zu Leitungen, die am selben Ort liegen, vertauschter oder verdrehter Stecker. Nutze auch die Pin-FMA-Dokumente von TI (`A/datenblaetter/ti/`, SFFS950 für LM74930, SFFS364 für TPS4811).
2. Bestimme für jede Zeile die Wirkung in vier Zuständen: aus (nur Always-on), ein mit gesperrten Antrieben, ein mit freigegebenen Antrieben unter Last, Rückspeisung beim Bremsen. Arbeite blockweise, aber lass keine Zeile ohne Bewertung.
3. Klasse je Zeile: `S` sicher oder nur Ausfall einer Funktion; `E` gefährlich oder Schutzverlust, wird aber erkannt (wodurch, wie schnell); `V` unerkannter Verlust einer Schutzfunktion; `G` unmittelbar gefährlich (ungewollte Bewegung, Stopp wirkungslos, Überhitzung oder Brand, Überspannung an Verbrauchern, Zerstörung des Akkus, Selbststart). Für `V` und `G` auch den zweiten Fehler nennen, der dann zum Schaden führt.
4. Tabelle nach `A/rechnungen/F05_fmea.csv` (Spalten: Bauteil; Fehler; Zustand; Wirkung; Klasse; erkannt durch; bekannter Befund oder neu). In den Notizen: Zahl der Zeilen je Klasse.
5. Befunde nur für `V` und `G`, die noch nicht bekannt sind; gleichartige zusammenfassen. Prüfe die Wirkung durch Rechnung oder Simulation, wenn sie nicht offensichtlich ist.
