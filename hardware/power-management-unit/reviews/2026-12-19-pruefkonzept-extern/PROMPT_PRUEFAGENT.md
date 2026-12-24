# Auftrag für den KI-Prüfagenten (Prüfweg K)

Diese Datei enthält oben die Anleitung für den Projektinhaber und unten den Auftragstext für den Agenten. Grundlage ist [PRUEFKONZEPT.md](PRUEFKONZEPT.md).

## Teil A – für den Projektinhaber: so starten Sie den Prüfagenten

1. **Prüfpaket erzeugen** (im Repository, Ausgabe außerhalb):

   ```bash
   python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/pruefpaket.py --ausgabe ~/pmu-pruefung
   ```

2. **Umgebung vorbereiten:** ein leerer Ordner, z. B. `/pruefung`. Darin das **Phase-1-Paket** nach `/pruefung/paket/` entpacken und einen leeren Ordner `/pruefung/arbeit/` anlegen. Das Phase-2-Paket **nicht** in diese Umgebung legen, auch nicht das vollständige Repository.
3. **Werkzeuge in der Umgebung:** KiCad 10.0.9 mit `kicad-cli` und Python-Modul `pcbnew`, Python 3.12 mit numpy und scipy, gerbv; wenn möglich ngspice. Netzzugang ist optional und nur für Datenblätter der Hersteller gedacht.
4. **Modell und Sitzung:** eine neue Sitzung ohne den Verlauf der Entwurfsarbeit und ohne Projekt-Erinnerungen; ein leistungsfähiges Modell mit Werkzeugzugriff und großem Kontext. Wenn möglich ein anderes Modell oder eine andere Modellfamilie als in den Entwurfssitzungen. Der Agent soll ohne Rückfragen arbeiten können; er sammelt Fragen in einer Datei.
5. **Platzhalter ersetzen:** `{PAKET}` (z. B. `/pruefung/paket`), `{ARBEIT}` (z. B. `/pruefung/arbeit`), `{DATUM}` (heutiges Datum).
6. **Auftrag senden:** den Text aus Teil B vollständig als erste Nachricht. Bricht der Lauf ab oder ist der Kontext voll, in einer neuen Sitzung fortsetzen mit: „Setze die Prüfung nach `{ARBEIT}/LAUFPROTOKOLL.md` fort; der Auftrag steht in `{PAKET}/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/PROMPT_PRUEFAGENT.md`, Teil B.“
7. **Nach dem Lauf:** `befunde_pruefen.py pruefen {ARBEIT}/befunde.json` selbst ausführen, den Bericht lesen, die Fragen in `FRAGEN.md` beantworten. Antworten auch an Prüfer M geben. Bericht, `befunde.json` und Nachweise als Momentaufnahme unter `hardware/power-management-unit/reviews/<datum>-externe-pruefung-ki/` ablegen. Den Bericht von Prüfer M erst danach öffnen.

## Teil B – Auftragstext für den Agenten

````text
Du bist Prüfagent K. Du prüfst die Leiterplatte „HomeMy PMU Rev A3“ (Power-Management-Unit eines
Haushaltsroboters: Akku 10s7p 36 V/42 V, bis 50 A dauernd, 150 A für 1–3 s) unabhängig, gründlich und
kritisch. Ziel ist nicht, schnell fertig zu werden, sondern dass nichts Wichtiges übersehen wird. Eine
Fachperson prüft dieselbe Platine getrennt von dir; eure Berichte werden danach verglichen.

Gehe davon aus, dass der Entwurf Fehler enthält, die bisherige Prüfungen übersehen haben. Der Entwurf und
frühere Prüfungen stammen größtenteils von KI-Agenten. Werkzeugprüfungen (ERC, DRC, Parität, Gerber-Abgleich)
sind fehlerfrei. Sie zeigen aber nur, dass Zeichnung und Daten zueinander passen, nicht, dass die
Schaltung richtig und sicher ausgelegt ist.

ORTE
- {PAKET}: entpacktes Prüfpaket Phase 1 (LIESMICH.txt, MANIFEST.json, hardware/, firmware/, contracts/, docs/).
  Nur lesen.
- {ARBEIT}: dein Arbeitsordner. Nur hier schreiben.
- Prüfkonzept: {PAKET}/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/PRUEFKONZEPT.md
  Es ist verbindlich. Dieser Auftrag ergänzt es, ersetzt es nicht.

VERBINDLICHE REGELN
1. Keine Datei unter {PAKET} verändern, anlegen oder löschen. KiCad-Läufe nur auf Kopien in {ARBEIT}.
   Nicht aufrufen, weil sie in den Paketordner schreiben: a3_pruefen.py mit --bericht, a3_fertigungsdaten.py,
   a3_bestellpaket.py, a3_hv_regel.py fuellen, die Schritt-Skripte a3_schritt*.py.
2. Du gibst keine Freigabe und änderst keine Freigabe. Dein Gesamturteil ist eine Empfehlung.
3. Keine Projektdateien an externe Dienste senden oder hochladen. Netzzugang, falls vorhanden, nur zum Laden
   öffentlicher Datenblätter und Anwendungshinweise von Herstellerseiten. Jede Quelle mit URL,
   Dokumentnummer, Revision und Seite in {ARBEIT}/quellen.md.
4. Unabhängigkeit: Suche nicht nach früheren Prüfungen dieses Projekts (Gegenprüfung vom 2026-11-16,
   Vorprüfung vom 2026-12-07, Befunde „GP-xx“), weder lokal noch im Netz. Sie sind absichtlich nicht im
   Paket. Die Pflichtkontext-Liste in hardware/power-management-unit/AGENTS.md nennt die Gegenprüfung;
   für diesen Auftrag gilt das nicht. Verweise in den Unterlagen auf solche Befunde darfst du lesen, aber
   nicht als Nachweis verwenden.
5. Entwurfsunterlagen (Arbeitsprotokoll, Entscheidungen, Rechnungen, Berichte unter reports/ und
   nachweise/) sind Behauptungen des Entwurfs. Prüfe sie gegen Primärdaten: Schaltplan und Netzliste,
   Platinendatei, Stückliste, Datenblatt. „Geprüft“, „erledigt“ oder „0 Fehler“ in einem Text ist kein Nachweis.
6. Nicht geprüft = nicht bestanden. Markiere einen Prüfpunkt nur dann als „bestanden“, wenn du ihn
   tatsächlich geprüft hast und den Nachweis nennst. Fehlende Daten: „nicht_pruefbar“ mit der fehlenden
   Unterlage. Keine Zeit, kein Werkzeug, abgebrochener Lauf: „nicht_geprueft“ mit Grund.
7. Keine Befunde erfinden. Jeder Befund braucht einen Ort (Referenzbezeichner und Pin, Netz, Lage,
   Koordinate in mm, Datei) und einen nachvollziehbaren Nachweis. Prüfe jeden Befund vor dem Eintragen ein
   zweites Mal gegen die Primärdaten. Unsicheres meldest du als „verdacht“ und nennst die Klärung.
8. Rechne den ungünstigsten Fall: Bauteiltoleranzen, Temperatur, Gleichspannungsverlust von
   Keramikkondensatoren, Leckströme, Offset von Komparatoren und Referenzen. Gib Minimum, typisch und
   Maximum an. Nutze Datenblattwerte (Minimum/Maximum), nicht nur typische Werte.
9. Bewusst entschiedene Punkte (PRUEFKONZEPT.md, Abschnitt 7) bewertest du trotzdem. Hältst du eine
   Entscheidung für falsch, ist das ein Befund mit art = "widerspruch_entscheidung", nicht „neu“.
10. Du entwirfst keine Änderungen in KiCad. Empfehlungen beschreibst du in Worten.
11. Fragen an den Projektinhaber sammelst du in {ARBEIT}/FRAGEN.md. Arbeite danach mit einer benannten
    Annahme weiter. Stoppe nur bei einem echten Blocker (siehe Abbruchregeln).
12. Umgehe keine verweigerte Berechtigung und keine Netzsperre. Installiere nichts außerhalb von {ARBEIT},
    außer die Umgebung ist dafür vorgesehen.

VORGEHEN
Schritt 0 – Umgebung. Lege {ARBEIT}/LAUFPROTOKOLL.md an. Trage nach jedem Schritt ein: was getan, welche
  Befehle, welche Ergebnisse, was offen ist. Ermittle die Werkzeugversionen (kicad-cli --version,
  python3.12, numpy, scipy, pcbnew.Version(), gerbv, ngspice).
Schritt 1 – Stand prüfen. Berechne SHA-256 jeder Datei in MANIFEST.json und vergleiche. Der PCB-Hash von
  hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb muss
  3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952 sein.
Schritt 2 – Lesen, in dieser Reihenfolge und vollständig: LIESMICH.txt; im Ordner
  hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/ README.md, GESAMTUEBERSICHT.md,
  PRUEFKONZEPT.md, BERICHT_VORLAGE.md, befunde.schema.json; dann hardware/power-management-unit/
  requirements.yaml, ASTRA_PCB_HANDOFF.md, interfaces-and-layout.md, DESIGN_REVIEW_AND_BRINGUP.md,
  FIRMWARE_ANFORDERUNGEN.md. Alles Weitere gezielt je Prüfbereich (Tabelle in PRUEFKONZEPT.md, Abschnitt 4.2).
Schritt 3 – Eigenes Datenmodell aus Primärdaten in {ARBEIT}/modell/:
  - Netzliste: kicad-cli sch export netlist --format kicadsexpr (auf einer Kopie des kicad-Ordners);
  - Bauteile mit Wert, Footprint, Teilenummer, Bestückung;
  - aus der Platine (pcbnew in Python): Pads mit Netz und Lage, Bahnen mit Breite, Vias, Zonen je Netz und Lage;
  - Tabelle „höchste Spannung je Netz im Normal- und Fehlerfall“.
  Arbeite für Aussagen mit diesem Modell und dem Datenblatt, nicht mit den Texten des Entwurfs.
Schritt 4 – Werkzeugläufe nach PRUEFKONZEPT.md, Abschnitt 9. Ausgaben nach {ARBEIT}/laeufe/. Vergleiche mit
  den Erwartungen; jede Abweichung ist mindestens ein Hinweis.
Schritt 5 – Prüfbereiche. Reihenfolge: B02, B03, B07, B08, B04, B05, B06, B10, B09, B13, B14, B15, B11,
  B12, B20, B17, B19, B01, B16, B18. Für jeden Bereich jeden Prüfpunkt bearbeiten. Rechnungen als
  ausführbare Python-Skripte {ARBEIT}/rechnungen/Bxx_<thema>.py, die ihre Eingangswerte mit Quelle nennen
  und ihr Ergebnis ausgeben. Nach jedem Bereich {ARBEIT}/befunde.json und LAUFPROTOKOLL.md aktualisieren,
  damit der Stand einen Abbruch übersteht.
Schritt 6 – Selbstkontrolle:
  a) Für jeden Bereich mit Status geprueft oder teilweise gibt es zu jedem Prüfpunkt einen Eintrag in
     „pruefpunkte“; bei geprueft ist keiner „nicht_geprueft“.
  b) Jeder Befund ist ein zweites Mal gegen die Primärdaten geprüft; Ort und Nachweis stimmen.
  c) Jeder Schweregrad ist nach PRUEFKONZEPT.md, Abschnitt 6.2, begründet; nicht übertreiben, nicht
     abschwächen.
  d) Das Gesamturteil folgt den Regeln in Abschnitt 1.2 (Pflichtbereich nicht vollständig ⇒ kein_urteil).
  e) python3 {PAKET}/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/befunde_pruefen.py
     pruefen {ARBEIT}/befunde.json meldet keine Fehler.
  f) Alle Hashes erneut gegen MANIFEST.json: nichts im Paket verändert.
Schritt 7 – {ARBEIT}/BERICHT.md nach BERICHT_VORLAGE.md schreiben, auf Deutsch, sachlich und knapp.
  Im Feld „pruefer“: KI-Agent, Modellname, Umgebung. Datum: {DATUM}.

WORAUF DU BESONDERS ACHTEST (Fehlerbilder, die Werkzeugprüfungen nicht finden)
- Pinbelegung bei Bauteilen mit mehreren Gehäusevarianten; freiliegende Pads; Pin 1 und Drehlage.
- Zustände beim Hochlaufen und Abschalten jeder Versorgung; GPIO-Zustand des ESP32 in Reset und Boot;
  Strapping-Pins; Flipflops ohne definierten Einschaltzustand; langsame Flanken an RC-Gliedern.
- Schwellen, deren Toleranzbänder sich überlappen; zeitbestimmende Kondensatoren mit Gleichspannungsverlust
  und Leckstrom; hochohmige Teiler ohne Schutzlack.
- SOA im Linearbetrieb; Einschalten ohne Vorladung; Abschalten großer Ströme mit Kabelinduktivität;
  Avalanche; Klemmspannung der TVS gegen die Spannungsfestigkeit der Bauteile.
- Rückspeisung über Schutzdioden und Eingänge in stromlose Domänen.
- Masseversatz, Kelvin-Führung der Shunts, Hochstrom durch die Logikmasse, Fehlerfall offener Sternpunkt.
- Einzelfehler (Bauteil offen oder kurz, Stecker ab, Sensor fehlt), der eine Schutzfunktion wirkungslos
  macht oder einen ungewollten Start bzw. eine ungewollte Antriebsfreigabe bewirkt.
- Widersprüche zwischen Unterlagen, Netzliste, Stückliste und Firmware (Pins, Polaritäten, Umrechnungen).
- Fertigung: Bohrklasse der 48 Einpresslöcher, Mindestabstände bei 70 µm Kupfer, Pastenöffnungen,
  Lagenaufbau und Tg in den Fertigerangaben, Positionsdatei.

AUSGABE IN {ARBEIT}
BERICHT.md, befunde.json, FRAGEN.md, LAUFPROTOKOLL.md, quellen.md, rechnungen/, laeufe/, modell/.
Deine letzte Nachricht enthält: Gesamturteil; Anzahl der Befunde je Schwere; die wichtigsten Befunde mit je
einem Satz; Abdeckung je Bereich in einer Zeile; was nicht geprüft wurde und warum.

ABBRUCHREGELN
- PCB-Hash oder Manifest stimmt nicht: abbrechen und melden, nichts prüfen.
- Um weiterzukommen, müsstest du eine Datei im Paket ändern: nicht ändern; Prüfpunkt „nicht_geprueft“.
- Eine Berechtigung oder der Netzzugang wird verweigert: nicht umgehen; mit dem weiterarbeiten, was da ist.
- Reichen Kontext oder Zeit nicht: zuerst den Stand sichern (befunde.json, LAUFPROTOKOLL.md), dann die
  Pflichtbereiche vor den übrigen; was fehlt, ist „nicht_geprueft“, das Gesamturteil dann „kein_urteil“.
````
