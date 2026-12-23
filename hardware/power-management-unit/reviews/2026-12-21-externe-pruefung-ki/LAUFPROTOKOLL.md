# Laufprotokoll – Prüfung K, PMU Rev A3

Dieses Protokoll beschreibt, wie die Prüfung ablief und wo ihre Unabhängigkeit Grenzen hat. Das Ergebnis steht in [BERICHT.md](BERICHT.md).

## 1. Rahmen

| Feld | Inhalt |
|---|---|
| Zeitraum | 21. Dezember 2026, 21:40 Uhr bis 23. Dezember 2026, 00:57 Uhr (UTC) |
| Umgebung | abgeschlossener Rechner in der Cloud, Ubuntu 24.04, 4 Kerne, 15 GB Speicher; keine Hardware angeschlossen, nichts gemessen |
| Prüfgegenstand | Commit `32620f5e7dea3dd7962cda9395031ee8202908bc`, Prüfpaket Phase 1 mit 447 Dateien |
| Bearbeiter | 219 Läufe eines KI-Agenten desselben Herstellers, jeder ohne Kenntnis der Entwurfsgespräche; die Modellbezeichnung wurde dem Projektinhaber im Gespräch genannt |
| Werkzeuge | KiCad 10.0.9, Python 3.12.3 mit numpy und scipy, ngspice 42, gerbv 2.10.0, gcc 13.3.0, pdftotext 24.02.0, ESP-IDF v5.5.7 |

## 2. Ablauf

| Zeit | Schritt | Bearbeiter | Inhalt |
|---|---|---|---|
| 21.12. abends | Vorbereitung | 5 | Prüfpaket ausgepackt, Prüfsummen geprüft, Werkzeugläufe wiederholt, Datenmodell aus Netzliste und Platine erstellt, Datenblätter beschafft |
| 21.12. abends | Erste Prüfung der 20 Bereiche | 20 | alle 132 Prüfpunkte, je Bereich ein frischer Bearbeiter (B03 geteilt auf drei): 268 Einträge |
| 21./22.12. | Erste Gegenprüfung | 25 | jeder Eintrag von einem zweiten Bearbeiter an den Primärdaten nachgeprüft, dazu zwei freie Suchgänge |
| 22.12. | Zweite Suchrunde | 17 | besondere Verfahren: Firmware, Layout, Störungen, Fehlersimulation (78 Einträge) |
| 22.12. | Dritte und vierte Suchrunde | 18 | vollständige Tabellen: Grenzwerte, Pins, Toleranzen, Alterung, Bedienung (60 Einträge) |
| 22.12. | Gegenprüfung der Runden 2 bis 5 | 40 | wie oben; 59 weitere Einträge fielen dabei auf |
| 22.12. | Kritik der Vollständigkeit | 2 | zwei Bearbeiter suchten nur nach Lücken der Prüfung; daraus entstand die fünfte Runde |
| 22.12. | Fünfte Suchrunde | 19 | Verträge, Antriebe, Akku, Mechanik, Angriffe auf frühere Aussagen „in Ordnung“ (55 Einträge) |
| 22.12. | Kontrollversuch | 8 | Kopie mit 20 eingebauten Fehlern, siehe [nachweise/wirksamkeit.md](nachweise/wirksamkeit.md) |
| 22.12. | Sechste Suchrunde | 9 | neue Verfahren; auf Wunsch des Auftraggebers vorzeitig beendet, ein Gang fertig, sechs kurz ausgewertet (29 Einträge) |
| 22.12. | Abgleich und Zusammenführung | 29 | Einwände je Sachfeld entschieden, Prüfpunkte berichtigt, Bauteiltabelle, 549 Einträge zu 326 Befunden zusammengeführt |
| 22.12. | Fertigstellen und Bewerten | 19 | Texte ergänzt; drei Bewerter ohne Kenntnis voneinander, ein Schiedsprüfer für 27 strittige Fälle |
| 22./23.12. | Gemeinsame Abhilfe für den Leistungsteil | 3 | zwei unabhängige Rechnungen, ein Schiedsspruch mit Probe in einer Kopie der Platine |
| 22./23.12. | Bericht | 5 | Fragen, Mindestnachweise, Änderungspaket, Berichtstext, Schlusskontrolle |

Von 549 Einträgen bestätigte die Gegenprüfung 276 ganz und 271 teilweise (Schwere, Zahlen oder Umfang berichtigt); 1 blieb unklar, 1 (Hinweis) wurde nicht gegengeprüft. Widerlegt wurde keiner. 4 Einträge betrafen nur die Prüfung selbst und wurden kein Befund. Bei der Bewertung waren sich die drei Bewerter in 237 Fällen einig, in 62 entschied die Mehrheit, in 27 der Schiedsprüfer.

## 3. Wiederholte Werkzeugprüfungen

Alle Läufe an einer Kopie; die Originaldateien blieben unverändert. Ausgaben: `nachweise/laeufe/`.

| Lauf | Ergebnis | Erwartung | Übereinstimmung |
|---|---|---|---|
| PCB-Hash | `3082e9aa…b952` | `3082e9aa…b952` | ja |
| `a3_pruefen.py` | ERC 0, DRC 0, offen 0, Parität 0, Rückgabewert 0 | alle 0 | ja |
| `a3_gerber_gegenpruefung.py` | 0 Abweichungen auf allen Lagen | 0 Abweichungen | ja |
| `a3_engstellen.py` | 182 Stellen, 0 Brücken zwischen großen Flächen, 68 Pads an schmalem Kupfer | wie `engstellen_a3.json` | ja, Dateien gleich |
| `a3_stromverteilung.py` | 4,693 W bei 50 A | 4,69 W bei 50 A | ja |
| `a3_erwaermung.py` | Selbsttest bestanden, Ergebnis gleich | wie `erwaermung_a3.json` | ja, Dateien gleich |
| eigener Abgleich Netzliste gegen Platine | 0 Abweichungen bei 458 Teilen | – | – |

Diese Werkzeuge finden nicht alles: Die fehlende Masseanbindung der Schutzdiode D2 meldet keine von ihnen.

## 4. Prüfsummen

Alle 447 Dateien des Pakets stimmten vor der Prüfung und stimmen nach der Prüfung mit `MANIFEST.json` überein. SHA-256 der ZIP-Datei: `e5cfa22add10c27650ff9f496592186ea2d230ee16536da0d312cd629d9d3733`.

## 5. Unabhängigkeit

**Was die Unabhängigkeit einschränkt**

- Die Prüfung wurde aus derselben Sitzung gestartet, in der auch entworfen wurde. Die Bearbeiter kannten den Entwurfsverlauf nicht; die Sitzung hat Aufträge verteilt und Ergebnisse gesammelt, aber keinen Befund bewertet.
- Entwurf und Prüfung stammen von Modellen desselben Herstellers. Gleiche blinde Flecken sind möglich.
- Das Prüfkonzept und die Aufträge stammen aus der Entwurfssitzung.

**Was die Bearbeiter nicht sehen durften:** die früheren Befundlisten zur Fassung A2, die Prüfprotokolle des Entwurfs und die Arbeitskopie des Repositorys. Alle Mitschriften wurden danach in vier Suchläufen auf Zugriffe geprüft. Keiner hat eine frühere Befundliste gelesen. Diese Abweichungen gab es:

- Zwei Bearbeiter der zweiten Suchrunde haben am Anfang `CURRENT_STATE.md` gelesen, einer davon auch die Dateiliste des Hauptordners. Dort steht nur, dass eine Gegenprüfung vom 16. November 25 Befunde hatte, nicht welche.
- Ein Gegenprüfer hat versehentlich in der Arbeitskopie gesucht und rund 50 Zeilen Quelltext der Linux-Programme gesehen.
- Acht Bearbeiter haben dort `git status` aufgerufen; die Ausgabe war leer. Mehrere Suchen über den ganzen Rechner zeigten nur Datei- und Ordnernamen.
- Drei Bearbeiter haben die eigene Mitschrift gelesen, um ihre Reihenfolge zu belegen.
- Ein Bearbeiter hat zwei Zwischenkopien außerhalb des Arbeitsordners angelegt und wieder gelöscht.
- Ein Bearbeiter hat gegen 20:13 Uhr (UTC) alle laufenden ngspice-Rechnungen beendet, nicht nur die eigene. Betroffen sein konnte nur die Rechnung zur gemeinsamen Abhilfe; deren Ausgaben wurden darauf durchgesehen.
- Den Prüfern des Kontrollversuchs zeigte eine automatische Einblendung die Zahl der eingebauten Fehler (20). Ihre Trefferquote ist deshalb eine Obergrenze.

Fehlende Unterlagen des Pakets (vier Schnittstellenverträge und der Quelltext des PMU-Dienstes) wurden während der Prüfung nachgereicht. Datenblätter, die sich nicht abrufen ließen, hat der Projektinhaber geliefert.

## 6. Was auf Wunsch des Auftraggebers entfiel

Am 22. Dezember gegen 21 Uhr (UTC) hat der Auftraggeber gebeten, sparsam fertigzustellen. Entfallen sind:

- der größte Teil der sechsten Suchrunde (sechs von sieben Gängen wurden abgebrochen und nur kurz ausgewertet),
- das zweite Gegenlesen jedes einzelnen Befundtextes; stattdessen gab es eine Schlusskontrolle des Berichts,
- eine Erprobung der Firmware-Änderungen an einer Kopie der Firmware.

Eine der beiden Rechnungen zur gemeinsamen Abhilfe wurde nach ihrem Bericht beendet, während sie einen Rechenfehler beim Kupferwiderstand berichtigte. Ihre berichtigte Ergebnistabelle hat dasselbe Skript unverändert zu Ende gerechnet; der Schiedsspruch stützt sich auf diese Zahlen.

Geblieben sind die drei unabhängigen Bewertungen, der Schiedsspruch zur Abhilfe im Leistungsteil und die Schlusskontrolle.

## 7. Verbrauch

| Abschnitt | Läufe | geschrieben | neu gelesen | aus dem Zwischenspeicher gelesen |
|---|---|---|---|---|
| Prüfung bis 21 Uhr | 187 | 52,1 Mio. | 247,7 Mio. | 10099,2 Mio. |
| sparsame Fertigstellung ab 21 Uhr | 32 | 2,7 Mio. | 18,8 Mio. | 318,6 Mio. |
| Steuerung bis 21 Uhr | 1 | 0,4 Mio. | 2,3 Mio. | 92,2 Mio. |
| Steuerung ab 21 Uhr | 1 | 0,2 Mio. | 1,0 Mio. | 55,5 Mio. |

Angaben in Tokens (Wortteilen).
