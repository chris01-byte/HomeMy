# Zusatzprüfung T08: Vergleichsentwurf Steuerung und Hilfsversorgung

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **dritte** Suchrunde; vor dir haben rund 45 Agenten gesucht und 346 Einträge geliefert). Ergebnis: `A/zusatz/T08.json`, Befunde `T08-01` …

**Methode:** Vergleichsentwurf ohne Blick auf die Lösung. Prüfer, die eine vorhandene Schaltung nachrechnen, übernehmen leicht ihre Denkweise. Du gehst umgekehrt vor:

1. Lies nur die Anforderungen (`P/…/requirements.yaml`, `P/…/A3_EXTERNE_STUECKLISTE.csv`, die Verträge unter `P/contracts/hardware/`) und die Datenblätter der Hauptbausteine, **nicht** den Stromlaufplan, die Netzliste, die Auslegungsunterlagen oder Befunde.
2. Lege für jeden Block fest, wie du ihn auslegen würdest: Beschaltung jedes Pins, Werte mit Toleranz, Zeiten, Schutzbauteile, Entkopplung, Layoutregeln, Selbstprüfung, Verhalten bei Einzelfehlern. Schreibe das nach `A/notizen/T08_eigener_entwurf.md`, bevor du weiterliest.
3. Vergleiche danach Pin für Pin und Wert für Wert mit der Netzliste und der Platine. Jeder Unterschied braucht eine Erklärung: Entwurf besser, gleichwertig, anders wegen einer Entscheidung, oder schlechter. Tabelle `A/rechnungen/T08_vergleich.csv` (Block; Punkt; eigener Entwurf; Platine; Bewertung; bekannter Befund oder neu).
4. Rechne jeden Unterschied nach, den du für schlechter hältst.

**Blöcke:** Always-on-Versorgung, Tasterlogik, Startfenster und Selbsthaltung, Hauptfehler-Speicher, Motion-Freigabe mit Not-Halt, Watchdog und Fehlerspeicher, 3,3-V-Erzeugung und Überwachung, ESP32-S3-Modul mit Beschaltung, sämtliche Messeingänge (INA228, IMON, Spannungen, NTC, Hall-Sensor), CAN, LED-Ausgang, Programmier- und Service-Anschluss, Masseführung.
