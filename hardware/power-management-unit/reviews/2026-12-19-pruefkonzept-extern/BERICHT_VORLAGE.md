# Prüfbericht PMU Rev A3 – Prüfweg <M oder K>

Vorlage für beide Prüfwege nach [PRUEFKONZEPT.md](PRUEFKONZEPT.md). Spitze Klammern `<…>` ersetzen, Hinweise in *kursiv* löschen. Die Befunde stehen zusätzlich maschinenlesbar in `befunde.json` ([befunde.schema.json](befunde.schema.json)); beide Fassungen müssen übereinstimmen. Prüfen mit:

```bash
python3 hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern/werkzeuge/befunde_pruefen.py pruefen <pfad>/befunde.json
```

## 1. Angaben

| Feld | Inhalt |
|---|---|
| Prüfweg | M (Mensch) / K (KI-Agent) |
| Prüfer | *M: Name, Qualifikation, Erfahrung mit vergleichbaren Schaltungen. K: Modell, Anbieter, Umgebung* |
| Unabhängigkeit | *M: am Entwurf nicht beteiligt? Verbindung zum Projekt? K: neue Sitzung ohne Entwurfsverlauf? anderes Modell als der Entwurf?* |
| Zeitraum | <Beginn> bis <Ende>, Aufwand <Stunden> |
| Commit | <40 Zeichen> |
| PCB-SHA-256 | <64 Zeichen>; stimmt mit `release-status.json` überein: ja/nein |
| Paket | <Dateiname>, SHA-256 <…>; alle Dateien gegen `MANIFEST.json` geprüft: ja/nein |
| Werkzeuge | KiCad <Version>, Python <Version> (numpy, scipy), gerbv <Version>, SPICE <Programm, Version>, sonstige |
| Phase-2-Unterlagen vor Abgabe geöffnet | nein / ja (welche, warum) |
| Fragen an den Projektinhaber | <Anzahl>, siehe Abschnitt 9 |

## 2. Gesamturteil

**<bestellfaehig | bestellfaehig_nach_behebung | nicht_bestellfaehig | kein_urteil>**

*Drei bis acht Sätze: Warum dieses Urteil? Welche Befunde tragen es? Was muss vor der Bestellung, was vor der Bestromung geschehen? Regeln: PRUEFKONZEPT.md, Abschnitt 1.2. Das Urteil ist eine Empfehlung, keine Freigabe.*

Wichtigste Befunde:

1. <Kennung> – <ein Satz>
2. …

## 3. Abdeckung

| Bereich | Thema | Pflicht für diesen Weg | Status | Bemerkung (bei Status ≠ geprüft: Grund) |
|---|---|---|---|---|
| B01 | Unterlagen und Konsistenz | | | |
| B02 | Topologie und gesperrte Anforderungen | | | |
| B03 | Bauteile, Footprints, Pinbelegung | | | |
| B04 | Hauptschalter und Leistungspfad | | | |
| B05 | Motion-Gate | | | |
| B06 | Schutzkoordination | | | |
| B07 | Always-on, Start, Selbsthaltung, Latches, Watchdog | | | |
| B08 | Motion-Freigabe und Not-Halt-Schleife | | | |
| B09 | eFuses PC und 5 V, 5-V-Rückführung | | | |
| B10 | Bremschopper | | | |
| B11 | Messkette | | | |
| B12 | ESP32, CAN, LED, Service-Zugang | | | |
| B13 | Masse, Sternpunkt, Rückströme | | | |
| B14 | Strombelastbarkeit und Wärme im Layout | | | |
| B15 | Abstände und Isolation | | | |
| B16 | Transienten, EMV, ESD | | | |
| B17 | Fertigung und Bestückung | | | |
| B18 | Mechanik | | | |
| B19 | Prüfbarkeit und Inbetriebnahme | | | |
| B20 | Firmware-Hardware-Schnittstelle | | | |

Status: `geprueft`, `teilweise`, `nicht_geprueft`, `nicht_pruefbar`.

## 4. Befunde – Übersicht

Sortiert nach Schwere (K, H, M, N, I).

| Kennung | Bereich / Prüfpunkt | Schwere | Art | Sicherheit | Titel |
|---|---|---|---|---|---|
| <M-001> | <B04 / B04.2> | <K/H/M/N/I> | <neu / widerspruch_entscheidung / bekannt_offen> | <sicher / wahrscheinlich / verdacht> | <kurz> |

## 5. Befunde – Einzelheiten

*Ein Block je Befund, in derselben Reihenfolge.*

### <Kennung> <Titel>

- **Bereich / Prüfpunkt:** <B05 / B05.2>
- **Schwere / Art / Sicherheit:** <H / neu / sicher>
- **Ort:** <Referenzbezeichner und Pin, Netz, Lage, Koordinate in mm, Datei und Abschnitt>
- **Beschreibung:** <Was ist falsch oder unsicher?>
- **Nachweis:** <Rechnung mit Formel und Werten, Fundstelle in Netzliste/Platine, Werkzeugausgabe; so, dass ein Dritter es nachvollziehen kann>
- **Quellen:** <Hersteller, Dokumentnummer, Revision, Seite/Tabelle; Norm mit Abschnitt>
- **Auswirkung, wenn nicht behoben:** <…>
- **Empfehlung:** <was zu tun ist; ohne Zwang zu einer bestimmten Lösung>
- **Klärung (nur bei Verdacht):** <welche Rechnung, Simulation oder Messung den Verdacht bestätigt oder ausräumt>

## 6. Prüfpunkte

*Prüfweg K: für jeden Prüfpunkt jedes geprüften Bereichs ein Eintrag (Pflicht). Prüfweg M: empfohlen, mindestens für die Pflichtbereiche. Kann als Tabelle hier oder nur in `befunde.json` (Feld `pruefpunkte`) stehen.*

| Prüfpunkt | Ergebnis | Nachweis oder Grund | Befunde |
|---|---|---|---|
| B02.1 | <bestanden / befund / nicht_pruefbar / nicht_geprueft> | <…> | <…> |

## 7. Wiederholte Werkzeugprüfungen

| Lauf (PRUEFKONZEPT.md, Abschnitt 9) | Ergebnis | Erwartung | Übereinstimmung |
|---|---|---|---|
| PCB-Hash | | `3082e9aa…b952` | |
| `a3_pruefen.py` (ERC, DRC, offen, Parität) | | alle 0, Rückgabewert 0 | |
| `a3_gerber_gegenpruefung.py` | | 0 Abweichungen | |
| `a3_engstellen.py` | | wie `nachweise/engstellen_a3.json` | |
| `a3_stromverteilung.py` | | 4,69 W bei 50 A | |
| `a3_erwaermung.py` (Selbsttest, Lauf) | | wie `nachweise/erwaermung_a3.json` | |
| eigene Läufe | | | |

## 8. Eigene Rechnungen und Nachweise

| Datei | Inhalt | Prüfpunkte |
|---|---|---|
| <rechnungen/B04_einschalten.py> | <…> | <B04.1> |

## 9. Fragen an den Projektinhaber

| Kennung | Bereich | Frage | Antwort | Folge für die Prüfung |
|---|---|---|---|---|
| <FM-01> | | | | |

## 10. Grenzen dieser Prüfung

*Was nicht geprüft wurde und warum; welche Annahmen an Stelle fehlender Daten getroffen wurden (Wandler, Sicherungskennlinie, Innenwiderstand, Kapazität der Antriebe, Kabellängen); welche Datenblattfassungen benutzt wurden; wo das Werkzeug die Aussage begrenzt.*

## 11. Bestätigung

*Prüfweg M:* Ich habe die Prüfung nach dem Prüfkonzept vom 2026-12-19 unabhängig durchgeführt. Die Aussagen beruhen auf den genannten Unterlagen und Nachweisen. Dieser Bericht ist keine Freigabe.

Ort, Datum, Name, Unterschrift: <…>

*Prüfweg K:* Modell <…>, Lauf vom <…> bis <…>, Werkzeugversionen siehe Abschnitt 1. Keine Datei im Prüfpaket verändert (Hashes nach dem Lauf erneut gegen `MANIFEST.json` geprüft: ja/nein). `befunde_pruefen.py pruefen` ohne Fehler: ja/nein. Dieser Bericht ist keine Freigabe.
