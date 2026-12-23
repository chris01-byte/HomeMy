#!/usr/bin/env python3
"""Schreibt bericht/LAUFPROTOKOLL.md und bericht/wirksamkeit.md. Zahlen kommen aus den Datendateien und (für den Verbrauch) aus stand/verbrauch.json."""
import json, re, sys
from collections import Counter
from pathlib import Path
sys.dont_write_bytecode = True
A = Path(__file__).resolve().parent.parent
E = json.loads((A / 'stand/eintraege.json').read_text())
T = json.loads((A / 'stand/themen.json').read_text())
W = json.loads((A / 'stand/schweren.json').read_text())
V = json.loads((A / 'stand/verbrauch.json').read_text())
g = Counter(x['schwere'] for x in W.values())
u = Counter((x['urteile'][-1]['urteil'] if x['urteile'] else 'ohne') for x in E)
gruppe = lambda p: sum(1 for x in E if re.match(p, x['id']))
m = lambda x: ('%.1f' % (x / 1e6)).replace('.', ',')

SCHRITTE = [
    ('21.12. abends', 'Vorbereitung', 5, 'Prüfpaket ausgepackt, Prüfsummen geprüft, Werkzeugläufe wiederholt, Datenmodell aus Netzliste und Platine erstellt, Datenblätter beschafft'),
    ('21.12. abends', 'Erste Prüfung der 20 Bereiche', 20, 'alle 132 Prüfpunkte, je Bereich ein frischer Bearbeiter (B03 geteilt auf drei): %d Einträge' % gruppe(r'B')),
    ('21./22.12.', 'Erste Gegenprüfung', 25, 'jeder Eintrag von einem zweiten Bearbeiter an den Primärdaten nachgeprüft, dazu zwei freie Suchgänge'),
    ('22.12.', 'Zweite Suchrunde', 17, 'besondere Verfahren: Firmware, Layout, Störungen, Fehlersimulation (%d Einträge)' % (gruppe(r'F') + gruppe(r'L') + gruppe(r'S'))),
    ('22.12.', 'Dritte und vierte Suchrunde', 18, 'vollständige Tabellen: Grenzwerte, Pins, Toleranzen, Alterung, Bedienung (%d Einträge)' % (gruppe(r'T') + gruppe(r'U'))),
    ('22.12.', 'Gegenprüfung der Runden 2 bis 5', 40, 'wie oben; %d weitere Einträge fielen dabei auf' % gruppe(r'N')),
    ('22.12.', 'Kritik der Vollständigkeit', 2, 'zwei Bearbeiter suchten nur nach Lücken der Prüfung; daraus entstand die fünfte Runde'),
    ('22.12.', 'Fünfte Suchrunde', 19, 'Verträge, Antriebe, Akku, Mechanik, Angriffe auf frühere Aussagen „in Ordnung“ (%d Einträge)' % gruppe(r'W')),
    ('22.12.', 'Kontrollversuch', 8, 'Kopie mit 20 eingebauten Fehlern, siehe [nachweise/wirksamkeit.md](nachweise/wirksamkeit.md)'),
    ('22.12.', 'Sechste Suchrunde', 9, 'neue Verfahren; auf Wunsch des Auftraggebers vorzeitig beendet, ein Gang fertig, sechs kurz ausgewertet (%d Einträge)' % (gruppe(r'X') + gruppe(r'Y'))),
    ('22.12.', 'Abgleich und Zusammenführung', 29, 'Einwände je Sachfeld entschieden, Prüfpunkte berichtigt, Bauteiltabelle, %d Einträge zu %d Befunden zusammengeführt' % (len(E), len(T['themen']))),
    ('22.12.', 'Fertigstellen und Bewerten', 19, 'Texte ergänzt; drei Bewerter ohne Kenntnis voneinander, ein Schiedsprüfer für %d strittige Fälle' % sum(x['weg'] == 'Schiedsspruch' for x in W.values())),
    ('22./23.12.', 'Gemeinsame Abhilfe für den Leistungsteil', 3, 'zwei unabhängige Rechnungen, ein Schiedsspruch mit Probe in einer Kopie der Platine'),
    ('22./23.12.', 'Bericht', V.get('agenten_bericht', 5), 'Fragen, Mindestnachweise, Änderungspaket, Berichtstext, Schlusskontrolle'),
]
z = ['# Laufprotokoll – Prüfung K, PMU Rev A3', '',
     'Dieses Protokoll beschreibt, wie die Prüfung ablief und wo ihre Unabhängigkeit Grenzen hat. Das Ergebnis steht in [BERICHT.md](BERICHT.md).', '',
     '## 1. Rahmen', '', '| Feld | Inhalt |', '|---|---|',
     '| Zeitraum | 21. Dezember 2026, 21:40 Uhr bis %s Uhr (UTC) |' % V['ende'],
     '| Umgebung | abgeschlossener Rechner in der Cloud, Ubuntu 24.04, 4 Kerne, 15 GB Speicher; keine Hardware angeschlossen, nichts gemessen |',
     '| Prüfgegenstand | Commit `32620f5e7dea3dd7962cda9395031ee8202908bc`, Prüfpaket Phase 1 mit 447 Dateien |',
     '| Bearbeiter | %d Läufe eines KI-Agenten desselben Herstellers, jeder ohne Kenntnis der Entwurfsgespräche; die Modellbezeichnung wurde dem Projektinhaber im Gespräch genannt |' % V['agenten'],
     '| Werkzeuge | KiCad 10.0.9, Python 3.12.3 mit numpy und scipy, ngspice 42, gerbv 2.10.0, gcc 13.3.0, pdftotext 24.02.0, ESP-IDF v5.5.7 |', '',
     '## 2. Ablauf', '', '| Zeit | Schritt | Bearbeiter | Inhalt |', '|---|---|---|---|']
z += ['| %s | %s | %d | %s |' % x for x in SCHRITTE]
z += ['', 'Von %d Einträgen bestätigte die Gegenprüfung %d ganz und %d teilweise (Schwere, Zahlen oder Umfang berichtigt); %d blieb unklar, %d (Hinweis) wurde nicht gegengeprüft. Widerlegt wurde keiner. '
      '%d Einträge betrafen nur die Prüfung selbst und wurden kein Befund. Bei der Bewertung waren sich die drei Bewerter in %d Fällen einig, in %d entschied die Mehrheit, in %d der Schiedsprüfer.'
      % (len(E), u['bestaetigt'], u['teilweise'], u['unklar'], u['ohne'], len(T['verworfen']), sum(x['weg'] == 'einstimmig' for x in W.values()), sum(x['weg'] == 'Mehrheit' for x in W.values()), sum(x['weg'] == 'Schiedsspruch' for x in W.values())), '',
     '## 3. Wiederholte Werkzeugprüfungen', '', 'Alle Läufe an einer Kopie; die Originaldateien blieben unverändert. Ausgaben: `nachweise/laeufe/`.', '',
     '| Lauf | Ergebnis | Erwartung | Übereinstimmung |', '|---|---|---|---|',
     '| PCB-Hash | `3082e9aa…b952` | `3082e9aa…b952` | ja |',
     '| `a3_pruefen.py` | ERC 0, DRC 0, offen 0, Parität 0, Rückgabewert 0 | alle 0 | ja |',
     '| `a3_gerber_gegenpruefung.py` | 0 Abweichungen auf allen Lagen | 0 Abweichungen | ja |',
     '| `a3_engstellen.py` | 182 Stellen, 0 Brücken zwischen großen Flächen, 68 Pads an schmalem Kupfer | wie `engstellen_a3.json` | ja, Dateien gleich |',
     '| `a3_stromverteilung.py` | 4,693 W bei 50 A | 4,69 W bei 50 A | ja |',
     '| `a3_erwaermung.py` | Selbsttest bestanden, Ergebnis gleich | wie `erwaermung_a3.json` | ja, Dateien gleich |',
     '| eigener Abgleich Netzliste gegen Platine | 0 Abweichungen bei 458 Teilen | – | – |', '',
     'Diese Werkzeuge finden nicht alles: Die fehlende Masseanbindung der Schutzdiode D2 meldet keine von ihnen.', '',
     '## 4. Prüfsummen', '',
     'Alle 447 Dateien des Pakets stimmten vor der Prüfung und stimmen nach der Prüfung mit `MANIFEST.json` überein. SHA-256 der ZIP-Datei: `e5cfa22add10c27650ff9f496592186ea2d230ee16536da0d312cd629d9d3733`.', '',
     '## 5. Unabhängigkeit', '',
     '**Was die Unabhängigkeit einschränkt**', '',
     '- Die Prüfung wurde aus derselben Sitzung gestartet, in der auch entworfen wurde. Die Bearbeiter kannten den Entwurfsverlauf nicht; die Sitzung hat Aufträge verteilt und Ergebnisse gesammelt, aber keinen Befund bewertet.',
     '- Entwurf und Prüfung stammen von Modellen desselben Herstellers. Gleiche blinde Flecken sind möglich.',
     '- Das Prüfkonzept und die Aufträge stammen aus der Entwurfssitzung.', '',
     '**Was die Bearbeiter nicht sehen durften:** die früheren Befundlisten zur Fassung A2, die Prüfprotokolle des Entwurfs und die Arbeitskopie des Repositorys. Alle Mitschriften wurden danach in vier Suchläufen auf Zugriffe geprüft. Keiner hat eine frühere Befundliste gelesen. Diese Abweichungen gab es:', '',
     '- Zwei Bearbeiter der zweiten Suchrunde haben am Anfang `CURRENT_STATE.md` gelesen, einer davon auch die Dateiliste des Hauptordners. Dort steht nur, dass eine Gegenprüfung vom 16. November 25 Befunde hatte, nicht welche.',
     '- Ein Gegenprüfer hat versehentlich in der Arbeitskopie gesucht und rund 50 Zeilen Quelltext der Linux-Programme gesehen.',
     '- Acht Bearbeiter haben dort `git status` aufgerufen; die Ausgabe war leer. Mehrere Suchen über den ganzen Rechner zeigten nur Datei- und Ordnernamen.',
     '- Drei Bearbeiter haben die eigene Mitschrift gelesen, um ihre Reihenfolge zu belegen.',
     '- Ein Bearbeiter hat zwei Zwischenkopien außerhalb des Arbeitsordners angelegt und wieder gelöscht.',
     '- Ein Bearbeiter hat gegen 20:13 Uhr (UTC) alle laufenden ngspice-Rechnungen beendet, nicht nur die eigene. Betroffen sein konnte nur die Rechnung zur gemeinsamen Abhilfe; deren Ausgaben wurden darauf durchgesehen.',
     '- Den Prüfern des Kontrollversuchs zeigte eine automatische Einblendung die Zahl der eingebauten Fehler (20). Ihre Trefferquote ist deshalb eine Obergrenze.', '',
     'Fehlende Unterlagen des Pakets (vier Schnittstellenverträge und der Quelltext des PMU-Dienstes) wurden während der Prüfung nachgereicht. Datenblätter, die sich nicht abrufen ließen, hat der Projektinhaber geliefert.', '',
     '## 6. Was auf Wunsch des Auftraggebers entfiel', '',
     'Am 22. Dezember gegen 21 Uhr (UTC) hat der Auftraggeber gebeten, sparsam fertigzustellen. Entfallen sind:', '',
     '- der größte Teil der sechsten Suchrunde (sechs von sieben Gängen wurden abgebrochen und nur kurz ausgewertet),',
     '- das zweite Gegenlesen jedes einzelnen Befundtextes; stattdessen gab es eine Schlusskontrolle des Berichts,',
     '- eine Erprobung der Firmware-Änderungen an einer Kopie der Firmware.', '',
     'Geblieben sind die drei unabhängigen Bewertungen, der Schiedsspruch zur Abhilfe im Leistungsteil und die Schlusskontrolle.', '',
     '## 7. Verbrauch', '', '| Abschnitt | Läufe | geschrieben | neu gelesen | aus dem Zwischenspeicher gelesen |', '|---|---|---|---|---|']
for n, a, o, i, c in V['zeilen']:
    z.append('| %s | %d | %s Mio. | %s Mio. | %s Mio. |' % (n, a, m(o), m(i), m(c)))
z += ['', 'Angaben in Tokens (Wortteilen).', '']
(A / 'bericht/LAUFPROTOKOLL.md').write_text('\n'.join(z), encoding='utf-8')

t = (A / 'stand/W11_wirksamkeit.md').read_text(encoding='utf-8')
def ersetze(alt, neu):
    global t
    assert t.count(alt) == 1, alt
    t = t.replace(alt, neu)
ersetze('Anlage zum Abschnitt „Grenzen dieser Prüfung“. Stand 22. Dezember 2026, 518 Einträge.',
        'Anlage zu Abschnitt 10 des Berichts. Die Auswertung stammt vom 22. Dezember 2026, 20 Uhr (UTC), bei 518 Einträgen; Nachträge aus der Zeit danach sind gekennzeichnet.')
ersetze('Vermutlich fehlen noch 12 bis 37, die meisten im Zusammenspiel mit Linux, Antrieben und Kabeln.',
        'Vermutlich fehlten da noch 12 bis 37, die meisten im Zusammenspiel mit Linux, Antrieben und Kabeln. *Nachtrag:* Acht davon wurden danach gefunden, fast alle in diesen Gebieten; rechnerisch sind also noch rund 4 bis 29 offen.')
ersetze('Von 511 gegengeprüften Einträgen wurde keiner widerlegt; bei 259 wurden Schwere, Zahlen oder Umfang berichtigt.',
        'Von %d gegengeprüften Einträgen wurde keiner widerlegt; bei %d wurden Schwere, Zahlen oder Umfang berichtigt.' % (len(E) - u['ohne'], u['teilweise']))
ersetze('180 solche Aussagen wurden nachgeprüft: 20 hielten nicht (11 %), acht davon verdeckten einen Punkt ab Stufe M. Alle acht sind inzwischen erfasst. Weitere 560 Aussagen hat niemand nachgeprüft.',
        '530 solche Aussagen wurden in drei Durchgängen noch einmal angegriffen: 416 halten, 91 gelten nur mit einer Einschränkung, 15 halten nicht, 8 ließen sich nicht nachprüfen. Die Punkte, die dabei zum Vorschein kamen, sind erfasst. Rund 190 Aussagen aus der fünften Suchrunde wurden nicht noch einmal angegriffen.')
ersetze('Die 140 Punkte sind von Hand gebildet; der Bericht kann anders zählen.', 'Die 140 Punkte sind von Hand gebildet; der Bericht grenzt sie anders ab und zählt %d Befunde ab Stufe M.' % (g['K'] + g['H'] + g['M']))
ersetze('Die vier bekannten Punkte der Stufe H (hoch) wurden', 'Die vier Punkte, die damals als hoch (H) galten, wurden')
ersetze('Rechenwege: `rechnungen/W11_*`. Befunde: `zusatz/W11.json`.', '')
t = t.replace(' (W11-01, Stufe N, niedrig)', ' (Stufe N, niedrig)').replace(' (W11-02, Stufe I, Hinweis)', ' (Stufe I, Hinweis)')
(A / 'bericht/wirksamkeit.md').write_text(t.rstrip() + '\n', encoding='utf-8')
print('LAUFPROTOKOLL', len('\n'.join(z)), '| wirksamkeit', len(t), '|', dict(u), dict(g))
