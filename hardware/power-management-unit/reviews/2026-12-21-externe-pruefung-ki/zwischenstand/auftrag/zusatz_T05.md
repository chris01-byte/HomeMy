# Zusatzprüfung T05: Freie Suche Steuerung und Sicherheit

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **dritte** Suchrunde; vor dir haben rund 45 Agenten gesucht und 346 Einträge geliefert). Ergebnis: `A/zusatz/T05.json`, Befunde `T05-01` …

**Methode:** freie Suche. Du bekommst bewusst keine Prüfliste. Stell dir vor, du bist die erfahrenste Person im Haus und sollst vor der Unterschrift unter die Bestellung noch einmal darüber sehen. Die bisherigen Prüfer haben Listen abgearbeitet; solche Prüfer übersehen, was in keiner Liste steht. Gehe davon aus, dass **mindestens ein ernster Fehler** noch von niemandem bemerkt wurde, und suche ihn. Folge jeder Auffälligkeit bis zum Ende, statt überall die Oberfläche zu streifen. Vertraue keiner Aussage des Entwurfs und keiner Standardschaltung: Prüfe, ob sie **hier**, mit diesen Werten, dieser Last und diesem Aufbau gilt.

**Gebiet:** alles, was entscheidet, ob sich etwas bewegt oder abschaltet: Always-on, Taster, Latches, Watchdog, Not-Halt, ESP32, Fehlerleitungen, Messwerte, CAN, dazu die Firmware, soweit sie Hardware ersetzt. Anregungen, keine Liste: Pegel und Zeiten während des Hoch- und Herunterfahrens der Versorgungen, Zustände, die niemand vorgesehen hat, Wiederholungen in ungünstigem Takt, zwei Ereignisse im selben Moment, Fehler, die eine Prüfung vortäuschen, Meldungen, die den Benutzer zum Falschen verleiten, der Unterschied zwischen dem, was die Schaltung tut, und dem, was der Benutzer glaubt.

Halte in `A/notizen/T05.md` fest, welche Fragen du dir gestellt hast und wie du sie beantwortet hast (mindestens 40 Fragen, davon jede mit Zahl oder Fundstelle). Lies `A/stand/bekannt.md` erst, wenn deine eigene Suche beendet ist.
