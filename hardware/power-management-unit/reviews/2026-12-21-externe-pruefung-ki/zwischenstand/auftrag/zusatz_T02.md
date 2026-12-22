# Zusatzprüfung T02: Alle Nachbarleiter und die Folgen eines Schlusses

Lies zuerst `A/auftrag/GEMEINSAM.md`, `A/auftrag/NACHGEREICHT.md` und `A/auftrag/ZUSATZRUNDE.md` (das hier ist inzwischen die **dritte** Suchrunde; vor dir haben rund 45 Agenten gesucht und 346 Einträge geliefert). Ergebnis: `A/zusatz/T02.json`, Befunde `T02-01` …

**Methode:** Schlussliste aus den Fertigungsdaten, vollständig für alle Netzpaare. Bisher wurden nur Schlüsse zwischen Nachbarpins, Bauteilanschlüssen und Kabeladern betrachtet; ein gefährlicher Fall (Not-Halt-Lötauge J22.2 neben seiner eigenen Rückleseleitung) fiel erst in der Sichtprüfung auf.

1. Bestimme aus Platine und Gerber-Dateien für **alle** Netzpaare und alle Lagen die Stellen mit den kleinsten Abständen, getrennt nach: (a) blankes Kupfer gegen blankes Kupfer (Lötstoppöffnungen aus den Gerbern: Pads, Messpunkte, Vias ohne Lack, Lötaugen, Netzbrücken); (b) blankes Kupfer gegen lackierte Bahn oder Fläche bis 0,6 mm Abstand (Lotbrücke oder Kratzer; besonders Handlötstellen, Einpressstellen, Messpunkte, Pads unter und neben Steckern, Kühlfahnen, Schraubenköpfen, Scheiben und Metallgehäusen); (c) lackiert gegen lackiert unter 0,25 mm; (d) Lagen übereinander bei Bohrungen und Vias (Bohrversatz, Restring, CAF).
2. Bewerte für jedes gefundene Netzpaar die Wirkung eines Schlusses in den vier Zuständen aus / gesperrt / freigegeben / Bremsen, mit den Klassen S/E/V/G. Besonders: Rückkopplungen in Logikketten, Schluss einer Stopp-, Reset- oder Fehlerleitung auf einen hohen Pegel, Kleinspannung gegen 42 V, Messleitung gegen Nachbar.
3. Gehe alle 40 Messpunkte durch: Was wird überbrückt, wenn die Messspitze abrutscht (alles blanke Kupfer im Umkreis von 3 mm)? Was, wenn eine Klemme auf zwei Punkten sitzt?
4. Ziehe die Werkzeuge der Montage ein: Pressstempel, Schraubendreher, Lötkolben, Metallspäne, Kabelschuh dreht sich mit.
5. Tabelle `A/rechnungen/T02_schluesse.csv` (Netzpaar; Lage; Ort; Abstand; Art a–d; Wirkung je Zustand; Klasse; bekannt oder neu).
