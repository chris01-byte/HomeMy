# Prüfbericht PMU Rev A3 – Prüfweg K

## Kurzfassung

**Urteil: Die Platine ist bestellfähig, aber erst nach einer begrenzten Änderung und deren Nachprüfung.**

**Was das heißt.** Bestellen Sie den heutigen Stand nicht. Setzen Sie zuerst das kleinste Paket aus [MASSNAHMEN.md](MASSNAHMEN.md) um, und lassen Sie die Änderung nachprüfen. Antriebe und Bremswiderstände kommen auch danach erst an den Akku, wenn die Firmware zwei schwere Fehlerfälle beherrscht. Kein Befund ist kritisch, neun sind schwer.

**Die neun schweren Befunde** („Motion-Gate“ heißt der elektronische Schalter, der alle Antriebe vom Akku trennt.)

| Befund | Was passiert | Was hilft |
|---|---|---|
| [K-003] | Ein Stopp aus hohem Strom erzeugt am Akkueingang kurz eine negative Spannung. Sie kann den Schutzbaustein des Hauptschalters beschädigen. | Ein Kondensator mit Vorwiderstand auf der Platine |
| [K-004] | Eine Schutzdiode gegen Spannungsspitzen hängt nur an einer sehr dünnen Leiterbahn und wirkt kaum. | Die Diode breit an Minus anschließen |
| [K-005] | Trennt das Motion-Gate einen Kurzschluss, wird sein Treiber überlastet. Fällt er aus, trennt womöglich kein Stopp mehr die Antriebe. | Fünf andere Widerstandswerte |
| [K-002] | Nach einem kurzen Aussetzer der Versorgung kann der Hauptschalter ohne Tastendruck wieder einschalten. Die Antriebe bleiben gesperrt. | Ein anderer Baustein gleicher Bauform |
| [K-006] | Die Platine darf laut Bestelltext dünner sein, als die Stromklemmen verlangen. | Mindestdicke in den Bestelltext schreiben |
| [K-001] | Nach hoher Last fließt für Sekundenbruchteile Strom in den Akku zurück. Das schadet ihm nicht, verletzt aber Ihre Vorgabe. | Kurze Rückladung ausdrücklich zulassen |
| [K-007] | Die Teileliste sieht eine Sicherung im Kabel der Bremswiderstände vor. Ihre Vorgabe verbietet das. Löst sie aus, fehlt die Bremse unbemerkt. | Sicherung streichen, Kabel kurz und hitzefest bauen |
| [K-008] | Wird das Motion-Gate auf einen bestehenden Kurzschluss eingeschaltet, kann es durchbrennen und dauernd leiten. | Firmware bricht das Einschalten sofort ab |
| [K-009] | Bleibt der Bremswiderstand durch einen Defekt eingeschaltet, überhitzt er. Der Schutz greift erst nach Minuten oder gar nicht. | Firmware misst den Strom und stoppt früher |

**Was gut ist.** Schaltplan, Platine und Fertigungsdaten passen zusammen. Bei 599 geprüften Anschlüssen von Halbleitern und Messwiderständen ist keiner vertauscht. Bei offener Not-Halt-Schleife kann Software die Antriebe nach der Prüfung der Logik nicht einschalten.

**Was Sie jetzt entscheiden müssen.** Vor der Bestellung stehen sieben Entscheidungen an (Nummer 1 bis 7 in [MASSNAHMEN.md](MASSNAHMEN.md)). Am wichtigsten sind: Umfang der Änderung, Ersatz des Bausteins aus [K-002], kurze Rückladung und die Auflage „keine Antriebe vor der Firmware“.

**Wie sicher das ist.** Nichts wurde gemessen; alle Werte sind gerechnet oder gelesen. Geprüft hat eine KI, keine Fachperson. Nach eigener Schätzung fehlen noch rund 4 bis 29 mittlere oder schwere Punkte, eher mehr. Die meisten betreffen vermutlich Rechner, Antriebe und Kabel.

*Lesehilfe:* Kennungen wie [K-003] sind laufende Nummern. Das „K“ darin steht für den Prüfweg, nicht für „kritisch“.

## 1. Angaben

| Feld | Inhalt |
|---|---|
| Prüfweg | K (KI-Agent) |
| Prüfer | KI-Agent des Herstellers Anthropic, viele unabhängige Läufe; Modellbezeichnung im Gespräch mit dem Projektinhaber genannt |
| Unabhängigkeit | Eingeschränkt. Die einzelnen Bearbeiter kannten den Entwurfsverlauf nicht. Gestartet wurde die Prüfung aber aus der Entwurfssitzung, und von dort stammen auch Prüfkonzept und Aufträge. Entwurf und Prüfung kommen von Modellen desselben Herstellers. Einzelheiten: [LAUFPROTOKOLL.md](LAUFPROTOKOLL.md), Abschnitt 5 |
| Zeitraum | 21. Dezember 2026, 21:40 Uhr (UTC) bis 23. Dezember 2026; 219 Läufe, Arbeitsstunden nicht erfasst |
| Commit | `32620f5e7dea3dd7962cda9395031ee8202908bc` |
| PCB-SHA-256 | `3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952`; stimmt mit `release-status.json` überein: ja |
| Paket | `HomeMy_PMU_A3_Pruefpaket_Phase1_32620f5.zip`, SHA-256 `e5cfa22add10c27650ff9f496592186ea2d230ee16536da0d312cd629d9d3733`; alle 447 Dateien gegen `MANIFEST.json` geprüft: ja |
| Werkzeuge | KiCad 10.0.9, Python 3.12.3 (numpy, scipy), gerbv 2.10.0, ngspice 42, gcc 13.3.0, pdftotext 24.02.0, ESP-IDF v5.5.7 |
| Phase-2-Unterlagen vor Abgabe geöffnet | nein. Zwei Bearbeiter lasen `CURRENT_STATE.md` und damit die Zahl früherer Befunde, nicht deren Inhalt |
| Fragen an den Projektinhaber | 22, siehe Abschnitt 9; dazu 17 an Hersteller und 6 an Fertiger |

## 2. Gesamturteil

**bestellfaehig_nach_behebung**

Kein Befund hat die Schwere K (kritisch), neun haben die Schwere H (hoch). Nur [K-003] und [K-004] verlangen neues Kupfer. Beide liegen in einem Feld von rund 26 × 41 mm. Diese Änderung ist an einer Kopie der Platine ohne Fehler der Entwurfsregelprüfung (DRC) erprobt. Die übrigen H-Befunde lösen Stückliste ([K-002], [K-005]), Bestelltext und Bohrmaß ([K-006]), Firmware ([K-008], [K-009]) oder eine Festlegung ([K-007], [K-001]). Messleitungen, Schwellen des Hauptschalters und die übrigen Hochstromwege bleiben unverändert. Eine begrenzte Änderung mit gezielter Nachprüfung genügt deshalb.

**Bedingung nach Abschnitt 1.2 des Prüfkonzepts:** Alle H-Befunde sind behoben oder vom Projektinhaber ausdrücklich angenommen. Dasselbe gilt für mittlere Befunde, die eine Platinenänderung brauchen. Abschnitt 6.2 verlangt außerdem, mittlere Befunde vor der Bestromung zu klären. Hier sind 72 davon erst vor den Antrieben und 5 erst im Betrieb fällig; auch das muss der Projektinhaber annehmen (Entscheidung 5).

**Warum kein Befund die Stufe K hat.** Stufe K gilt für Gefahr, Brand oder Zerstörung im bestimmungsgemäßen Betrieb und für eine Platine, die grundsätzlich nicht funktionieren kann. Alle drei Bewerter haben K unabhängig voneinander verneint: Brand oder Zerstörung setzen hier einen Fehler, eine Fehlbedienung oder ungünstige Toleranzen voraus. Am nächsten kommen K zwei Befunde. [K-009] braucht einen Bauteilfehler, und die Firmware kann den Fall vor den Antrieben beherrschbar machen. Bei [K-004] wirkt die Diode noch zu einem Teil, und ein Schaden droht erst, wenn ein Kurzschluss getrennt wird. Die Schlusskontrolle empfiehlt, dass eine Fachperson diese Einstufung bestätigt.

**Was für `nicht_bestellfaehig` spricht**

- Neun H-Befunde sind viele.
- Sechs Änderungen an der Platine und rund 50 geänderte Bestückungsplätze sind zusammen fast eine neue Runde.
- Das Filter an der Stoppkette ([K-036]) ist noch an keiner Kopie erprobt.
- Die Wirkung der Änderungen im Leistungsteil ist gerechnet, nicht gemessen.
- Ein Kurzschluss auf der Platine selbst bleibt unbeherrscht.
- Startet der Hauptschalter danach wirklich von selbst neu, steigt auch [K-017] auf H.

**Was dagegen spricht:** Die geänderten Felder berühren sich nicht. Jede Änderung lässt sich einzeln zurücknehmen. Der Prototyp läuft zuerst an einem begrenzten Netzteil.

**Grenze des Urteils:** Wählt der Projektinhaber die größere Änderung (Stufe 2 des Leistungsteils), gilt die Begründung nicht mehr. Das Urteil lautet dann `nicht_bestellfaehig` bis zur erneuten Prüfung. Dasselbe gilt für die geänderte Platine, wenn sich Kupfer außerhalb der genannten Felder ändert oder die Nachprüfung scheitert.

**Vor der Bestellung**

1. Entscheidungen 1 bis 7 in [MASSNAHMEN.md](MASSNAHMEN.md) treffen.
2. Das kleinste Paket umsetzen. Kondensator, Widerstandswerte und Anschluss der Schutzdiode gehören zusammen; einzeln können sie schaden.
3. Die zehn Punkte der Nachprüfung abarbeiten. Eine zweite Person ohne Anteil an der Änderung prüft.

**Vor der Bestromung**

1. Die Platine stromlos durchmessen und zuerst am strombegrenzten Netzteil betreiben (Paket P7).
2. Die Firmware für den sicheren Start aufspielen (Paket P5).
3. Vor dem ersten Akkubetrieb Trennschalter, Stecker und passende Sicherung festlegen (Entscheidungen 8 und 9).
4. Bremswiderstände erst am Akku betreiben, wenn [K-007] entschieden und [K-009] in der Firmware gelöst ist.

Antriebe folgen erst nach Paket P6 und den Entscheidungen 10 bis 12. Jede Stufe gibt eine anwesende Person frei. Das Urteil ist eine Empfehlung, keine Freigabe.

**Wichtigste Befunde** (1 bis 9 Schwere H, danach die wichtigsten mittleren)

1. [K-003] – Ein Stopp aus hohem Strom zieht den Akkueingang unter Masse und kann den Schutzbaustein U1 beschädigen.
2. [K-004] – Die Schutzdiode D2 am Systembus, der gemeinsamen Leitung hinter dem Hauptschalter, hat keine brauchbare Verbindung nach Minus.
3. [K-005] – Beim Trennen eines Kurzschlusses gerät der Treiber U2 des Motion-Gates weit außerhalb seines Grenzwerts.
4. [K-002] – Der Hauptschalter kann nach einem Versorgungsfehler ohne Taster wieder einschalten.
5. [K-006] – Der Bestelltext lässt eine Platine zu, die für die Klemmen J1 bis J6 zu dünn ist.
6. [K-001] – Kurze Rückladung des Akkus widerspricht dem Wortlaut der Vorgabe BAT-003.
7. [K-007] – Die Sicherung im Kabel der Bremswiderstände widerspricht der Vorgabe TOP-005.
8. [K-008] – Das Einschalten auf einen Kurzschluss überlastet die Transistoren des Motion-Gates.
9. [K-009] – Ein dauernd eingeschalteter Bremswiderstand (bis 430 W) ist nicht sicher beherrscht.
10. [K-031] – Fällt die Schutzdiode D1 am Akkueingang mit Kurzschluss aus, können ihre Durchkontaktierungen ab rund 450 A schmelzen, bevor die Akkusicherung öffnet (Verdacht).
11. [K-017] – Ein Kurzschluss am Systembus setzt U1 wahrscheinlich zurück; Verriegelung und Fehlermeldung können verloren gehen.
12. [K-036] – Eine elektrostatische Entladung an Taster oder Kabel kann die Arme fallen lassen oder alles abschalten.
13. [K-112] – Der Not-Halt hat nur einen Weg; 13 bis 14 einzelne Fehler heben ihn unbemerkt auf oder machen ihn unsicher.
14. [K-104] – Software darf den Stopp einer Person sofort wieder aufheben.
15. [K-057] – Akkusicherung und Schutzelektronik des Akkus (BMS) sind nicht festgelegt; übliche 60-A-Sicherungen sind nur bis 32 V zugelassen.

## 3. Abdeckung

Alle 132 Prüfpunkte haben ein Ergebnis, und alle Pflichtbereiche des Prüfwegs K sind geprüft; B16 und B18 sind für ihn nur empfohlen und gelten als teilweise geprüft, weil einzelne Fragen offen blieben.

| Bereich | Thema | Status | Bemerkung |
|---|---|---|---|
| B01 | Unterlagen und Konsistenz | geprueft | Mindestnachweis liegt vor: 210 Aussagen aus 27 Unterlagen verglichen. 15 von 184 Einzelvorgaben sind erst am Gerät messbar, 12 nicht prüfbar. |
| B02 | Topologie und gesperrte Anforderungen | geprueft | Mindestnachweis liegt vor. Ströme bei Kurzschluss der Ladeleitung mit angenommenem Akkuwiderstand und angenommener Leitungslänge gerechnet. |
| B03 | Bauteile, Footprints, Pinbelegung | geprueft | Mindestnachweis liegt vor: 154 Teilenummern. Zwei Nummern sind nicht nachweisbar, Bremswiderstand und Ladestromsensor im Entwurf nicht festgelegt. |
| B04 | Hauptschalter und Leistungspfad | geprueft | Mindestnachweis liegt vor. Alles gerechnet; Akku und Leitungen angenommen. Der Fehler der Strommessung im Betriebspunkt ist vom Hersteller nicht zugesichert. |
| B05 | Motion-Gate | geprueft | Mindestnachweis liegt vor. Alles gerechnet; Kapazität der Antriebe, Akku und Leitungen angenommen. |
| B06 | Schutzkoordination | geprueft | Mindestnachweis liegt vor. Sicherung und Kennlinie des BMS sind unbekannt und angenommen; damit ist die Reihenfolge zu ihnen nicht gesichert. |
| B07 | Always-on, Start, Selbsthaltung, Latches, Watchdog | geprueft | Mindestnachweis liegt vor. Startzeit des ESP32 (0,25 bis 1,5 s) und Eigenverbrauch des BMS angenommen. |
| B08 | Motion-Freigabe und Not-Halt-Schleife | geprueft | Mindestnachweis liegt vor. Logik mit Modellen aus der Netzliste geprüft, nicht an Hardware. Taster und Kabelweg sind nicht festgelegt. |
| B09 | eFuses PC und 5 V, 5-V-Rückführung | geprueft | Gerechnet. Der PC-Wandler ist unbekannt, seine Eingangskapazität angenommen; ob er kurze Pausen überbrückt, ist nicht belegt. |
| B10 | Bremschopper | geprueft | Mindestnachweis liegt vor. Bremsleistung mit angenommenen Massen abgeschätzt, Temperaturen der Widerstände gerechnet. |
| B11 | Messkette | geprueft | Gerechnet, kein Abgleich an Hardware. Der Fehler des Analogwandlers über 25 °C hinaus und der Ladestromsensor sind angenommen. |
| B12 | ESP32, CAN, LED, Service-Zugang | geprueft | Aus Unterlagen und Rechnung; ein Start an Hardware ist nicht erprobt. Der Leckstrom des ESP32 bei Wärme ist angenommen. |
| B13 | Masse, Sternpunkt, Rückströme | geprueft | Gerechnet mit zwei unabhängigen Modellen. Ströme von ESP32 und CAN-Baustein angenommen. |
| B14 | Strombelastbarkeit und Wärme im Layout | geprueft | Mindestnachweis liegt vor. Temperaturen gerechnet; Luft (25 bis 60 °C) und Kühlung im Gehäuse angenommen. |
| B15 | Abstände und Isolation | geprueft | Gerechnet. Ob am Einsatzort ein leitfähiger Belag entsteht, ist eine Annahme. |
| B16 | Transienten, EMV, ESD | teilweise | Alle Spitzen und Einkopplungen gerechnet; Akku und Leitungen angenommen. Offen: Die Störaussendung wurde nicht untersucht, und die Führung von CAN-Masse und Schirm ist ohne Kabelplan nicht prüfbar. |
| B17 | Fertigung und Bestückung | geprueft | Fertigungsdaten vollständig ausgewertet. Zusagen der Fertiger fehlen; Lieferstand vom 22. Dezember 2026. |
| B18 | Mechanik | teilweise | Durchbiegung und Eigenfrequenz gerechnet. Offen: Für Schwingungen gibt es keine Vorgabe, und Einbaulage und Gehäuse stehen nicht fest; beides ist deshalb nicht prüfbar. |
| B19 | Prüfbarkeit und Inbetriebnahme | geprueft | Messpunkte und Stufen an Unterlagen und Platinendatei geprüft; kein Schritt wurde praktisch ausgeführt. |
| B20 | Firmware-Hardware-Schnittstelle | geprueft | Mit der unveränderten Firmware am Rechner geprüft, nicht auf der PMU. Anlauf von 5-V-Wandler und ESP32 sowie Ruhestrom der Antriebe angenommen. |

## 4. Befunde – Übersicht

Die Prüfung ergab 326 Befunde: 0 kritische (K), 9 hohe (H), 153 mittlere (M), 141 niedrige (N) und 23 Hinweise (I).

| Zu erledigen | H | M | N | I | zusammen |
|---|---|---|---|---|---|
| vor der Bestellung | 6 | 38 | 27 | 4 | 75 |
| vor der Bestromung | 1 | 38 | 21 | 0 | 60 |
| vor den Antrieben | 2 | 72 | 29 | 2 | 105 |
| im Betrieb | 0 | 5 | 33 | 1 | 39 |
| nächste Fassung (Rev B) | 0 | 0 | 21 | 0 | 21 |
| nur Unterlagen | 0 | 0 | 10 | 16 | 26 |
| **zusammen** | **9** | **153** | **141** | **23** | **326** |

246 Befunde gelten als sicher, 68 als wahrscheinlich und 12 als Verdacht. „Sicher“ heißt: nachgerechnet oder in den Unterlagen belegt, nicht gemessen. Die Tabelle zeigt die Stufen H und M.

| Kennung | Bereich / Prüfpunkt | Schwere | Art | Sicherheit | Titel |
|---|---|---|---|---|---|
| [K-001] | B04.6 | H | neu | wahrscheinlich | Rückstromsperre spricht spät und je nach Stromverlauf verschieden an; kurze Rückladung widerspricht dem Wortlaut von BAT-003 |
| [K-002] | B07.10 | H | neu | wahrscheinlich | U17 sperrt früher, als U16 den Zustand verliert: Nach Aussetzer am Akku oder Überlast am Labornetzteil schaltet der Hauptschalter ohne Taster wieder ein |
| [K-003] | B16.1 | H | neu | wahrscheinlich | Stopp der Antriebe aus hohem Strom zieht den Akkueingang unter Masse und kann U1 und den INA228 beschädigen |
| [K-004] | B16.1 | H | neu | sicher | Schutzdiode D2 am Systembus hängt mit der Masse nur an einer 0,2 mm breiten, 33 mm langen Innenbahn; A3-30 gilt als umgesetzt und ist es für D2 nicht |
| [K-005] | B16.2 | H | neu | wahrscheinlich | Beim Trennen eines Kurzschlusses am Motion-Bus fällt SRC von U2 weit unter −30 V; die empfohlenen Abhilfen müssen aufeinander abgestimmt werden |
| [K-006] | B17.1 | H | neu | sicher | Bestelltext nennt keine Mindestdicke: Die Platine darf dünner als die 1,60 mm geliefert werden, die das Datenblatt der Einpressklemmen J1 bis J6 verlangt |
| [K-007] | B02.7 | H | neu | sicher | Geplante 15-A-Schmelzsicherung im Bankkabel widerspricht der gesperrten Anforderung TOP-005; löst sie aus, ist der Bremschopper ohne Meldung wirkungslos |
| [K-008] | B05.1 | H | neu | wahrscheinlich | Freigabe auf einen bestehenden Kurzschluss überlastet Q7 und Q8, bevor die Kurzschlussabschaltung anspricht |
| [K-009] | B10.6 | H | neu | sicher | Dauernd eingeschalteter Bremschopper (bis 430 W) ist nicht sicher beherrscht: J14 schaltet erst nach Minuten ab und hängt an U32, die Firmware greift nicht ein |
| [K-010] | B03.3 | M | neu | sicher | Akkueingang ist gegen negative Spannung ungeschützt: Ein Kurzschluss der Akkuleitung im Betrieb zerstört voraussichtlich U1 und den INA228 |
| [K-011] | B03.4 | M | neu | sicher | Gerissene Keramikkondensatoren an Akku, Systembus und 5 V heizen weiter, ohne dass etwas abschaltet; C242 auch bei ausgeschaltetem Roboter |
| [K-012] | B03.3 | M | neu | wahrscheinlich | Kurzschluss am Armkabel überschreitet Grenzwerte des 10-V-Reglers U30 und der Chopper-Steuerung, weil U30 und D64 ungeschützt am Motion-Bus liegen |
| [K-013] | B03.4 | M | neu | wahrscheinlich | C3 sowie C312 und C313: am Lager kein gleichwertiger Ersatz, obwohl die Abschaltzeit des Hauptschalters und der Bremschopper daran hängen |
| [K-014] | B03.1 | M | bekannt_offen | sicher | Stopp-Schleife J22 und Taster J20 haben unverriegelte, verwechselbare Stecker: Ein Aussetzer lässt die Arme fallen, ein fremdes Kabel hebt den Not-Halt auf |
| [K-015] | B04.1 | M | neu | wahrscheinlich | Hauptschalter kann beim Einschalten auf einen Kurzschluss oder mit durchlegiertem Q7 oder Q8 selbst zerstört werden |
| [K-016] | B04.2 | M | neu | wahrscheinlich | Harter Kurzschluss am Systembus bringt U1 und die Nachbarbausteine außerhalb ihrer Grenzwerte, gerade beim Abschalten |
| [K-017] | B04.8 | M | neu | verdacht | Kurzschluss am Systembus setzt U1 wahrscheinlich zurück; Verriegelung und Fehlermeldung können dabei verloren gehen |
| [K-018] | B05.3 | M | widerspruch_entscheidung | wahrscheinlich | Kurzschluss an J3: C400 hebt das Motion-Gate trotz D415 über 16 V; der festgehaltene Rückfallweg (D415 entfernen, R400 = 0 Ω) ergäbe typisch 24 bis 27 V |
| [K-019] | B08.3 | M | widerspruch_entscheidung | sicher | Das Rücklesen des Not-Halts (IO47) greift erst hinter U61 ab: Sechs Einzelfehler täuschen Hardware und Firmware zugleich eine geschlossene Schleife vor |
| [K-020] | B08.3 | M | neu | sicher | Eine Lötbrücke am handgelöteten Stift J22 Pin 2 zur 0,28 mm entfernten Rückleseleitung hält die Freigabe über R402 selbst fest; der Not-Halt wirkt dann nicht |
| [K-021] | B08.1 | M | neu | sicher | Die Stopp-Schleife wertet schon 0,07 ms Kontaktöffnung als Not-Halt; zugelassene Stopp-Taster öffnen bei Erschütterung bis 1 ms, und die Arme fallen ungewollt |
| [K-022] | B09.5 | M | neu | wahrscheinlich | Eingänge der eFuses U3 und U4 nur mit je 67 nF gestützt: Beim Trennen eines Kurzschlusses an J9 oder J10 entstehen typisch 80 bis 92 V statt höchstens 67 V |
| [K-023] | B09.2 | M | neu | wahrscheinlich | Systembus ohne gedämpften Kondensator: Ein Kurzschluss unmittelbar an J3/J4 treibt Ein- und Ausgänge der eFuses U3 und U4 an ihren Grenzwert von 67 V |
| [K-024] | B09.2 | M | neu | wahrscheinlich | eFuses U3 und U4 sind erst über 27,1 V sicher ein und trennen unter 21,8 bis 23,2 V in 9 bis 16 µs; kurze Einbrüche schalten Rechner und Steuerung ab |
| [K-025] | B09.1 | M | bekannt_offen | sicher | PC-eFuse U3 sichert nur 2,77 A statt 3,0 A zu; nach einer Überlast bleibt der Rechner aus, bis der ganze Roboter aus- und eingeschaltet wird |
| [K-026] | B10.6 | M | neu | wahrscheinlich | Klemmdiode D416 verschiebt die Temperaturabschaltung der Bremsbank bei warmer Platine von 84 °C auf typisch 90 bis 92 °C, weil ihr Sperrstrom stört |
| [K-027] | B10.3 | M | neu | wahrscheinlich | Hysterese des Chopper-Vergleichers wirkt rund 3 µs zu spät: Q40 schaltet an jeder Ausschaltflanke mehrmals, mit gealterten oder kalten Elkos dauernd |
| [K-028] | B11.3 | M | neu | sicher | Fünf Analogeingänge des ESP32-S3 liegen beim Kaltstart im ausgeschlossenen Bereich 1,4 bis 2,0 V; der Start des Roboters kann dadurch misslingen |
| [K-029] | B11.3 | M | neu | sicher | Busspannung am ESP32 ohne Abgleich um bis zu ±2 V falsch (mit Drift ±2,9 V): Der 45-V-Stopp kann im Regelbereich des Choppers auslösen |
| [K-030] | B12.3 | M | bekannt_offen | sicher | CAN-Schutzdiode D40 hält 42 V nicht aus und hebt die Festigkeit des Transceivers auf |
| [K-031] | B14.2 | M | neu | verdacht | Legiert die Schutzdiode D1 am Akkueingang durch, schmelzen ab rund 450 A ihre vier Masse-Vias vor der 60-A-Akkusicherung; auch die Plusseite ist zu schmal |
| [K-032] | B15.3 | M | neu | sicher | Reinigung nach dem Löten ist nicht vorgeschrieben, obwohl E8 sie statt Schutzlack empfiehlt; 42 V liegen dauernd an blanken Lücken von 0,20 mm |
| [K-033] | B15.3 | M | widerspruch_entscheidung | sicher | E8 ohne Schutzlack: 0,4 mm Abstand schützt die hochohmigen Knoten nicht; ein leitfähiger Belag verschiebt Schutzschwellen und kann das Ausschalten verhindern |
| [K-034] | B15.5 | M | neu | sicher | Schraubseite der M5-Klemmen J1 bis J6 ist nirgends festgelegt: Die beschlossene Drehung von J2 wirkt nicht, und der Kabelpfeil an J2 steht auf der Seite von J1 |
| [K-035] | B16.2 | M | neu | wahrscheinlich | Grenzwert 60 V/µs an CS+, CS− und ISCP von U2 (Datenblatt Rev. E) ist nicht berücksichtigt und wird schon bei Stopps aus höherem Strom erreicht |
| [K-036] | B16.4 | M | neu | wahrscheinlich | Alle Lösch- und Fehlerwege enden ungefiltert an U27 Pin 6 und U23 Pin 7: Eine Entladung an Taster oder Kabel kann die Arme fallen lassen oder alles abschalten |
| [K-037] | B17.2 | M | neu | sicher | Bestellt ist die Oberfläche ENIG; der Hersteller der Einpressklemmen J1 bis J6 empfiehlt chemisch Zinn und rät für Einpresstechnik von ENIG ab |
| [K-038] | B17.2 | M | neu | sicher | Einpresslöcher J1 bis J6: Bestelltext ohne Zielwert für das Hülsenkupfer, ohne Muster, Messprotokoll, Schliff und Kennzeichnung der 48 Löcher |
| [K-039] | B17.6 | M | neu | sicher | Bestelltext verlangt 70 und 35 µm als fertige Mindestdicke, nennt aber Kupfergewichte, die das nicht sicher liefern; Startfolie und Bohrmaß der Vias fehlen |
| [K-040] | B17.5 | M | neu | sicher | 13 offene Vias ragen in Lötflächen bestückter SMD-Bauteile, sechs davon weit (D415, R408, U10.24, U56.4, J16.3); verschlossen werden nur zwei andere |
| [K-041] | B17.5 | M | neu | sicher | Einheitliche Pastenschablone von 0,15 mm gibt an U1 (LM74930), U3 und U4 zu wenig Paste frei; TI legt 0,10 und 0,125 mm zugrunde |
| [K-042] | B17.8 | M | neu | sicher | Bestückerangaben ohne Lotlegierung, Flussmitteltyp, Lötprofil, Abnahmeklasse, optische Prüfung und Röntgen; auch die Grenzen des ESP32-Moduls fehlen |
| [K-043] | B17.4 | M | neu | sicher | Zwei Teilenummern der Werksstückliste gibt es nicht: C245 (GRM31A5C3A102JW01D) und D64 (BAT46WS-E3-08) |
| [K-044] | B17.4 | M | neu | sicher | Stücklisten nennen weder Hersteller noch Ersatz: Unter sieben Nummern gibt es fremde Teile, an U30 mit 6,8 statt 10 V, am Not-Halt mit ungeprüfter Schwelle |
| [K-045] | B17.4 | M | bekannt_offen | sicher | Platine mit den festgelegten Nummern nicht vollständig bestellbar: 14 weitere Teilenummern am 22.12.2026 ohne ausreichenden Bestand, kein Ersatz freigegeben |
| [K-046] | B17.7 | M | neu | sicher | An J3 bis J24 und an den Messpunkten stehen weder Funktion noch Spannung noch Polung, und eine Bestückungszeichnung fehlt |
| [K-047] | B19.1 | M | neu | sicher | Fünfzehn Teile lassen sich um 180 Grad verdreht bestücken, ohne dass ein Prüfschritt es zeigt; bei U51 bleibt der Hardware-Watchdog unbemerkt wirkungslos |
| [K-048] | B02.7 | M | neu | wahrscheinlich | Ladeleitung liegt außerhalb der Akkusicherung und steht voraussichtlich auch bei ausgeschaltetem Roboter unter Spannung |
| [K-049] | B03.3 | M | neu | wahrscheinlich | Die Taster-Ader an J20 verträgt keine Akkuspannung: 42 V zerstören die Schutzdiode D407 und die Wecklogik, ein Tastendruck schließt dann den Akku kurz |
| [K-050] | B03.3 | M | neu | sicher | Berührt die Sensorversorgung an J24 die Ladeleitung, gelangt die Akkuspannung rückwärts über U401 in die 3,3-V-Schiene und zerstört die Logik |
| [K-051] | B03.4 | M | neu | sicher | T3 und T5 nennen keine Sollfenster; eine durch Teilschluss oder falschen Widerstand halb ausgefallene Schutzstufe besteht die Prüfung |
| [K-052] | B04.7 | M | neu | wahrscheinlich | Offene Schutzdiode D1 bleibt unbemerkt; schon das nächste Anstecken des Akkus bringt rund 110 V an U1 |
| [K-053] | B04.4 | M | neu | sicher | Schutzstufen von U1 können stumm ausfallen; für den Nachweis an der fertigen Platine fehlt ein Verfahren |
| [K-054] | B05.8 | M | neu | wahrscheinlich | Source-Anschlüsse der Gate-Treiber U2 und U1 hängen an Ketten einzelner Vias: Reißt eine, kann der Treiber sein Gate nicht mehr abschalten |
| [K-055] | B05.2 | M | neu | sicher | Viele einzelne Bauteil- oder Lötfehler schalten Schutzstufen des Motion-Gates unbemerkt ab; eine wiederkehrende Prüfung fehlt |
| [K-056] | B05.7 | M | neu | sicher | Ausgeschaltet heißt nicht spannungsfrei: Akkuseite dauernd an bis zu 42 V, Motion-Bus bis rund 4 Minuten geladen, ohne Aufdruck und Arbeitsregel |
| [K-057] | B06.2 | M | bekannt_offen | sicher | Akkusicherung und BMS sind nicht festgelegt; übliche 60-A-Sicherungen sind nur bis 32 V zugelassen |
| [K-058] | B06.2 | M | neu | verdacht | Keine Unterlage verbietet, das Minus der Ladeleitung mit dem Roboter-Minus zu verbinden; je nach BMS wäre damit der Überladeschutz überbrückt |
| [K-059] | B06.3 | M | neu | wahrscheinlich | Der XLR-Ladestecker passt auch zu Ladegeräten mit 54,6 V |
| [K-060] | B07.3 | M | neu | sicher | Schluss an der Tasterleitung J20 oder offene Lötstelle an U16 schaltet den Roboter von selbst ein; im Betrieb schaltet ein Schluss ihn nach 4–10,6 s hart aus |
| [K-061] | B08.5 | M | neu | sicher | Kein Kabelplan mit Trennregel: Berührt Akku- oder Ladeplus eine andere Plusleitung, sind Not-Halt oder Ausschalten wirkungslos |
| [K-062] | B08.1 | M | neu | sicher | Fünf Handlötstellen, an denen eine Lötbrücke unbemerkt eine Schutzfunktion ausschaltet oder den Roboter einschaltet; keine Unterlage verlangt dort eine Messung |
| [K-063] | B09.4 | M | bekannt_offen | wahrscheinlich | Anlauf von U3 in den unbekannten PC-Wandler nicht nachgewiesen: Nimmt der Wandler schon in der Rampe Leistung auf, verriegelt U3 nach 2,3 bis 2,9 s |
| [K-064] | B09.4 | M | neu | wahrscheinlich | Stecken unter Spannung ist nirgends verboten: Ein leerer PC-Wandler an J9 zieht 35 bis 130 A, ein leerer Arm oder Lift am freigegebenen Bus 230 bis 510 A |
| [K-065] | B09.7 | M | neu | sicher | LED-Leiste hängt ohne Strombegrenzung an den 5 V der Logik: Ein Kurzschluss schaltet den ganzen Roboter ab, ein Teilkurzschluss heizt unbemerkt mit bis zu 36 W |
| [K-066] | B09.1 | M | neu | wahrscheinlich | Wandler für PC und Lift ohne Vorgabe zu Trennung und Überspannungsschutz: Legiert ihr Schalter durch, liegen bis 42 V am 12-V-PC oder an den 24-V-Hubantrieben |
| [K-067] | B09.6 | M | neu | sicher | Baugleiche, unkodierte Stecker J7 bis J15: Vier Verwechslungen bleiben beim Einschalten ohne Meldung, darunter ein Bremschopper ohne Widerstandsbank |
| [K-068] | B09.6 | M | neu | sicher | 5-V-Eingang J11 ohne Verpol- und Überspannungsschutz: Die dafür verlangte Kodierung fehlt, und eine Verpolung würde sie ohnehin nicht verhindern |
| [K-069] | B10.6 | M | neu | sicher | Kurzschluss von D63 oder der Bankleitung bleibt verborgen, bis der Chopper erstmals schaltet und Q40, D61 und D63 zerstört; in T0 fehlt eine Messung dagegen |
| [K-070] | B11.5 | M | bekannt_offen | sicher | Vorgeschlagener Ladestromsensor Pololu 5240 ist laut Hersteller nur für Anwendungen unter 30 V bestimmt, die Ladeleitung führt bis 42 V |
| [K-071] | B13.2 | M | neu | sicher | Fehlt die Netzbrücke NT10 zwischen Chopper-Masse und Bremsrückleiter, schaltet Q40 dauerhaft ein und verliert seinen Gate-Schutz; einen Ersatzweg gibt es nicht |
| [K-072] | B15.5 | M | widerspruch_entscheidung | sicher | Verzicht auf Verpolschutz (E6) beruht auf einmaliger Montage; J1 und J2 werden aber mehrfach gelöst |
| [K-073] | B15.4 | M | neu | sicher | Elkos C312 und C313 stehen auf 42-V-Kupfer, das der Hersteller unter der Dichtungsseite verbietet; nur Schlauch und Lötstopplack trennen den Becher davon |
| [K-074] | B15.2 | M | neu | sicher | T0 und V1 verlangen Kurzschlussfreiheit, nennen aber keine Messstellen und Sollwerte; Lötbrücken, die eine Schutzfunktion aufheben, bleiben unbemerkt |
| [K-075] | B18.2 | M | bekannt_offen | sicher | Für A3 fehlt eine Montageanleitung: Ohne Gegenhalten überlastet das Anziehen der M5-Schrauben die Einpressstifte, und J2 ist gerade nicht erreichbar |
| [K-076] | B18.2 | M | neu | wahrscheinlich | M5-Klemmen J1 bis J6: Schrauben fehlen in allen Stücklisten, und mit der vorgeschriebenen glatten Scheibe geht die Vorspannung großenteils verloren |
| [K-077] | B18.2 | M | neu | sicher | Ecke unten rechts ohne Stütze und Abstandshalter ohne Längenangabe: Beim Stecken an J24 kann ein Stift des Motion-Busses den Träger berühren |
| [K-078] | B18.1 | M | widerspruch_entscheidung | sicher | Kupferfreier Ring der Befestigungslöcher ist kleiner als eine M3-Scheibe: An H9 kann eine Metallschraube CHOP_DRAIN mit der Logikmasse verbinden |
| [K-079] | B19.3 | M | neu | sicher | Prüfstand-Anleitung ohne Prüfung von Spannung und Polarität am Kabelende, ohne Überspannungsgrenze und ohne Sollströme vor dem ersten Einschalten |
| [K-080] | B19.2 | M | neu | sicher | Erster Einschaltvorgang des Hauptpfads läuft unbeobachtet: T2 ist im Ablauf nicht eingeordnet, T1 braucht den Hauptpfad schon vorher, eine Trennstelle fehlt |
| [K-081] | B19.1 | M | neu | sicher | Signale, die T1 bis T3 und die Annahmenliste zu messen verlangen, haben keinen Messpunkt; drei vorhandene Messpunkte zeigen ohne Pull-up nichts an |
| [K-082] | B19.1 | M | neu | sicher | Messpunkte liegen 1,0 bis 2,6 mm neben fremden Anschlüssen; ein Abrutscher legt 42 V an die Motion-Steuerung oder 5 V an den ESP32 oder schaltet den Roboter ab |
| [K-083] | B19.1 | M | neu | wahrscheinlich | Shunt-Messleitungen enden ungeschützt an TP3, TP4, TP7 und TP8: Ein Masseschluss dort nimmt Motion-Gate oder Hauptschalter unbemerkt den Überstromschutz |
| [K-084] | B19.1 | M | neu | sicher | Bootstrap-Spannung ohne Messpunkt: Ein Abrutscher am naheliegenden C9 speist den Motion-Bus am Schalter vorbei, und der Not-Halt wirkt auf diesen Weg nicht |
| [K-085] | B19.3 | M | neu | sicher | T2 und V3 verlangen Messungen mit Bezug auf 42 V; die Masseklemme des vorgesehenen Oszilloskops schließt den Akku dabei über Schutzleiter und USB kurz |
| [K-086] | B04.4 | M | neu | sicher | Teilkurzschluss zwischen Hauptschalter und Abgängen wird nicht abgeschaltet: Hardware löst erst ab 59 bis 105 A aus, die Firmware stoppt nur die Antriebe |
| [K-087] | B04.6 | M | neu | sicher | Defekte Rückstromsperre bleibt unbemerkt: Die Firmware wertet negativen Akkustrom nicht aus, obwohl BAT-003 Rückspeisung verbietet |
| [K-088] | B04.9 | M | neu | sicher | Fehlende Gate-Spannung am Hauptschalter bleibt unbemerkt; ein MOSFET erreicht bei 50 A nach 11 bis 16 s 175 °C |
| [K-089] | B04.8 | M | neu | sicher | Hauptschalter öffnet nicht und niemand meldet es, obwohl er der zweite Abschaltweg der Antriebe ist |
| [K-090] | B05.2 | M | neu | sicher | Überstrom am Motion-Gate wird nur 0,26 ms lang gemeldet: Die Firmware fragt alle 10 ms ab, verpasst die Ursache und nennt eine Unterspannung „Überstrom“ |
| [K-091] | B05.7 | M | neu | sicher | Nachlauf: Nach dem Öffnen des Motion-Gates laufen die Antriebe aus den Kondensatoren weiter |
| [K-092] | B05.8 | M | neu | sicher | Motion-Bus wird nach der Freigabe nicht überwacht: Kontaktfehler an R34 oder U2 überlasten Q7/Q8, kurze Aussetzer schalten die Antriebe von selbst wieder ein |
| [K-093] | B05.1 | M | neu | sicher | Ausfall von C400, R400 oder R416 am Motion-Gate bleibt unbemerkt: Einschaltrampe oder Unterspannungsabschaltung fehlen |
| [K-094] | B06.4 | M | widerspruch_entscheidung | sicher | Einbruch-Stopp kommt unter Last vor der Stufe „Herunterfahren“: Schon ab 6,25 A Akkustrom fallen bei schwachem Akku die Arme, statt abgelegt zu werden |
| [K-095] | B06.4 | M | neu | sicher | Einschalten mit schwachem Akku: Die Firmware prüft die Spannung nicht und trennt den Rechner nach 15 s hart; bei noch weniger Spannung bleibt alles stumm |
| [K-096] | B06.2 | M | neu | sicher | Niemand begrenzt Akkustrom und Gelenkmoment: weder die Robotersoftware noch eine Grenze im Gelenk |
| [K-097] | B06.2 | M | bekannt_offen | sicher | Überstrom- und Kurzschlussstufen von Motion-Gate und Hauptschalter überlappen; der Rechner kann mit ausgehen |
| [K-098] | B06.3 | M | widerspruch_entscheidung | sicher | Ein einziger Fehler nimmt Bremschopper und 46-V-Abschaltung zugleich weg; der als Restschutz genannte Überspannungsschutz des Hauptschalters hilft dann nicht |
| [K-099] | B06.2 | M | neu | wahrscheinlich | Das Gelenk RS00 hält sein Nennmoment im Stillstand nicht dauernd: Bei 5 Nm schaltet es nach 110 s ab, dauernd sind nur 3,6 Nm mit Kühlplatte erlaubt |
| [K-100] | B06.2 | M | neu | sicher | Strom-Stopp der Firmware (50 A, 2 s) greift nur bei gleichmäßigem Strom: Ein einziger Messwert unter der Schwelle startet die Zeit neu |
| [K-101] | B07.8 | M | neu | wahrscheinlich | Nach Absturz oder Software-Neustart behält der ESP32 seine Ausgänge: Das Motion-Gate bleibt 0,4 bis 1,3 s unüberwacht offen, die Unterlagen sagen das Gegenteil |
| [K-102] | B07.4 | M | widerspruch_entscheidung | sicher | Der einzige Bedienknopf hält den Roboter nicht an: Nach kurzem Druck fahren die Arme noch bis zu 10 s weiter, auch wenn eine Person eingeklemmt ist |
| [K-103] | B07.4 | M | neu | sicher | Wer den Taster zum Ausschalten festhält, trennt nach 4 bis 10,6 s die ganze Versorgung, während die Arme noch in die Ablage fahren; eine Warnung fehlt |
| [K-104] | B08.2 | M | neu | sicher | Der Stopp einer Person hält nicht: Nach Not-Halt, Funk-Not-Halt oder Stopp auf der Service-Seite darf Software sofort wieder freigeben |
| [K-105] | B08.6 | M | widerspruch_entscheidung | wahrscheinlich | Nach einem Stopp kann ein alter Auftrag anlaufen, sobald jemand auf der Service-Seite freigibt |
| [K-106] | B08.6 | M | neu | sicher | Software darf Fehler selbst quittieren und beliebig oft neu freigeben; die Ruhestromprüfung schützt dann nicht |
| [K-107] | B08.6 | M | neu | sicher | Service-Seite lehnt „Sofort stoppen“ nach acht Stunden ohne Anfrage ab, zeigt aber weiter Live-Werte |
| [K-108] | B08.6 | M | neu | sicher | Service-Seite zeigt im Funkloch alte Werte als aktuell, und der Stopp geht unbemerkt verloren |
| [K-109] | B08.5 | M | neu | wahrscheinlich | RS485-Bruch: Fahrantrieb und Lift laufen mit der letzten Drehzahl weiter |
| [K-110] | B08.5 | M | neu | wahrscheinlich | Not-Halt befreit niemanden: Lift und Fahrwerk halten stromlos fest, eine Handlösung ist nicht vorgesehen |
| [K-111] | B08.5 | M | neu | sicher | Erkannter Defekt des Motion-Schalters ist nach einem Neustart vergessen, und im gesperrten Zustand prüft nichts den Motion-Bus |
| [K-112] | B08.5 | M | widerspruch_entscheidung | sicher | Der Not-Halt an J22 ist einkanalig: 13 bis 14 Einzelfehler heben ihn unbemerkt auf oder machen ihn unsicher; das festgehaltene Restrisiko nennt nur zwei |
| [K-113] | B08.5 | M | neu | sicher | Die verlangte unabhängige Trennung des Akkus vor Versuchen mit Antrieben ist nicht umgesetzt: Der Prüfplan lässt J22 allein genügen, und ein Bauteil fehlt |
| [K-114] | B08.1 | M | widerspruch_entscheidung | sicher | Schluss oder Nässe zwischen den Adern der Stopp-Schleife hält die Freigabe trotz gedrücktem Not-Halt; für beide Taster ist keine Schutzart festgelegt |
| [K-115] | B08.1 | M | neu | wahrscheinlich | J22 verträgt keine Fremdspannung: 42 V auf einer Ader zerstören die Schutzdioden und U61 und können den Not-Halt überbrücken |
| [K-116] | B08.3 | M | neu | sicher | Fällt die Hardware-Löschkette der Freigabe aus, merkt es niemand: Die Firmware vergleicht Schleife und Latch nicht, das Latch bleibt beim Software-Stopp gesetzt |
| [K-117] | B08.5 | M | neu | wahrscheinlich | Geht ein einzelner Fahrantrieb in Alarm, treibt der andere weiter und dreht den Roboter um das blockierte Rad; kein Vertrag verlangt, beide anzuhalten |
| [K-118] | B09.2 | M | neu | wahrscheinlich | Nach einem Stopp aus hohem Strom oder einem Armkurzschluss bleiben PC- und 5-V-Abgang 0,7 bis 9 ms stromlos; der Rechner kann entgegen E4c hart ausgehen |
| [K-119] | B09.5 | M | neu | verdacht | Kein Schutz gegen Rückstrom: Ein Kurzschluss an einer Armklemme treibt 53 bis 200 A aus dem PC-Wandler rückwärts durch die für 6 A gebaute eFuse U3 |
| [K-120] | B10.6 | M | neu | sicher | Wirkungsloser Bremschopper bleibt unbemerkt: „Bereit“ prüft Bank und Transistor nicht, die zugesagte Firmware-Prüfung fehlt, T5 lässt den 46-V-Nachweis offen |
| [K-121] | B10.6 | M | neu | sicher | Ein Wackelkontakt am Bankfühler J14 schaltet den Bremschopper genau dann ab, wenn das Motion-Gate öffnet: Bremsenergie findet keinen Abnehmer mehr |
| [K-122] | B10.6 | M | neu | sicher | Berührt die Fühler-Rückleitung (J14 Ader 2) die geschaltete Bankklemme, ist die Bremsbank dauernd ein und ihre Temperaturabschaltung zugleich wirkungslos |
| [K-123] | B10.6 | M | neu | wahrscheinlich | Die 10-V-Schiene der Chopper-Steuerung ist weder nach oben begrenzt noch überwacht: „Bereit“ steht bei voller Busspannung ebenso wie bei nur 2,4 V |
| [K-124] | B10.6 | M | neu | wahrscheinlich | Taktet die überlastete 10-V-Versorgung, fehlt der Chopper immer wieder für 30 bis 100 ms; die Firmware meldet es nie, weil sie 300 ms am Stück verlangt |
| [K-125] | B10.6 | M | neu | sicher | Rückfallebenen des Choppers (46 V, Temperatur, Meldekette, Bereitmeldung) können unbemerkt ausfallen: Eine wiederkehrende Prüfung fehlt, auch in der Firmware |
| [K-126] | B10.6 | M | neu | sicher | Löst sich der Bankfühler an J14 oder hat sein Kontakt mehr als rund 1 kΩ, ist die einzige Temperaturabschaltung der Bremsbank ohne Meldung weg |
| [K-127] | B10.4 | M | neu | sicher | Montagevorgaben der Bremsbank fehlen dort, wo eingekauft und gebaut wird: hitzefeste Leitung, passende Kabelschuhe, Abstand zu gedrucktem Kunststoff |
| [K-128] | B11.3 | M | neu | sicher | Motion-Strom am ESP32 nur auf ±5,5 A genau: Die Ruhestromprüfung mit 12 A, einziger Schutz gegen schleichende Leitungsfehler, löst bei 6,6 bis 17,6 A aus |
| [K-129] | B11.4 | M | neu | sicher | Abgerissener Temperaturfühler TH20 oder TH21 gilt meist als gültige Messung von −17 bis −50 °C; der Fühler an J15 wird gar nicht geprüft |
| [K-130] | B11.3 | M | neu | sicher | Messwerte werden nur auf Lesbarkeit geprüft: Fällt ein Kanal auf 0 oder bleibt er stehen, versagen 50-A-Stopp und Unterspannungsstufen ohne Meldung |
| [K-131] | B12.3 | M | neu | wahrscheinlich | CAN-Bruch auf der Armseite stoppt die Gelenke nicht |
| [K-132] | B12.3 | M | neu | sicher | CAN-Abschluss ist keinem Teil zugeordnet; die Prüfstand-Anleitung behauptet, die PMU schließe den Bus ab, dort ist der Abschluss aber unbestückt |
| [K-133] | B13.1 | M | neu | wahrscheinlich | CAN-Masse verbindet beide Arme direkt: Bei gelöstem Arm-Minus fließt der Armstrom über dünne Adern |
| [K-134] | B14.5 | M | widerspruch_entscheidung | sicher | Abgänge J3, J5, J7 und J8 ohne Leitungsschutz: Fehlerströme zwischen rund 13 und 50 A schaltet während einer Bewegung keine Stufe ab |
| [K-135] | B14.3 | M | neu | wahrscheinlich | Zwischen 50 und 64 A schützt bei engem Einbau oder warmer Luft nur die Firmware die Platine vor Überhitzung; die Hardware-Abschaltung über Q11 kommt zu spät |
| [K-136] | B14.3 | M | neu | wahrscheinlich | Eine gerissene oder schlechte Lötstelle an RSH1 oder RSH2 überhitzt unbemerkt: 1 mΩ ergibt bei 50 A rund 160 bis 175 °C, und kein Messwert zeigt es an |
| [K-137] | B18.4 | M | neu | sicher | Armkabel J3 bis J6: Richtung und Form der Kabelschuhe fehlen; gerade Schuhe außen sind an J6 versperrt und liegen an J5 nur 3 mm über der Schraube in H2 |
| [K-138] | B19.2 | M | neu | sicher | Anleitung zum Einlernen der Akkukapazität führt planmäßig zu fallenden Armen: Der vorgeschriebene Lauf endet erst mit dem Herunterfahren bei leerem Akku |
| [K-139] | B19.1 | M | neu | sicher | Kein Prüfschritt der Inbetriebnahme zeigt, dass Not-Halt und Watchdog in der Hardware wirken; die Firmware sperrt im selben Moment und verdeckt einen Ausfall |
| [K-140] | B19.2 | M | neu | sicher | Abschluss von Stufe B setzt Prüfeinstellungen und Prüfhilfen nicht zurück; ein vergessener Widerstand an J14 macht die Temperaturabschaltung der Bremsbank blind |
| [K-141] | B20.5 | M | neu | sicher | Bei leerem Akku (Stufe 3) und bei 80 °C sperrt die Firmware die Antriebe sofort, statt erst die Arme abzulegen; die Arme fallen |
| [K-142] | B20.2 | M | neu | sicher | Ein Freigabebefehl während des Starts der PMU wird ohne Prüfung der Sperrgründe angenommen und ausgeführt, obwohl Linux ihn schon als gescheitert meldet |
| [K-143] | B20.2 | M | neu | sicher | Eine hängende Regelaufgabe startet nicht neu: Der Task-Watchdog meldet nur seriell, Akku- und Temperaturüberwachung fallen still aus, der Streifen bleibt grün |
| [K-144] | B20.2 | M | neu | wahrscheinlich | Linux-Dienst: Ein Sendefehler am CAN beendet das Lebenszeichen endgültig |
| [K-145] | B20.2 | M | neu | sicher | Linux-Dienst: Nichts verhindert zwei Melder oder zwei sendende Programme zugleich |
| [K-146] | B20.2 | M | neu | sicher | Ausfall der Bewegungssteuerung oder der Auftragsebene bleibt unbemerkt, die Antriebe bleiben freigegeben |
| [K-147] | B20.6 | M | neu | wahrscheinlich | Fahrantrieb und Lift kommen in keinem Vertrag vor; „Antriebe aus“ gilt nur für CAN |
| [K-148] | B20.5 | M | neu | sicher | Fünf der sechs Bitten der PMU an Linux haben keinen Empfänger |
| [K-149] | B20.2 | M | neu | wahrscheinlich | Jeder Stopp ist für die Antriebe ein Stromausfall: Grenzen, Überwachung und Nullbezug sind danach weg |
| [K-150] | B20.2 | M | neu | verdacht | Armgelenke 2 und 3 können mit zusätzlicher Untersetzung nach einem Stopp ihre eindeutige Stellung verlieren |
| [K-151] | B20.5 | M | neu | sicher | Harmlose Ereignisse am Rechner enden als Sofort-Stopp, und die Arme fallen |
| [K-152] | B20.2 | M | neu | sicher | Geordneter Stopp glaubt dem Kennzeichen „Arme abgelegt“ ungeprüft und wartet nicht auf den Stillstand |
| [K-153] | B20.6 | M | neu | sicher | Prüfung des Motion-Schalters übersieht teilweise durchlegierte MOSFETs, geht durch eine neue Freigabe verloren und trennt erst nach 7 s |
| [K-154] | B20.6 | M | neu | sicher | Ausfall des INA228 wird als defekter Motion-Schalter gewertet und schaltet den Roboter ab |
| [K-155] | B20.3 | M | widerspruch_entscheidung | sicher | Erlaubte Abgleichwerte heben Ruhestromprüfung, Schalterprüfung, Überspannungsstopp, Temperaturstufen und Ladesperre auf, ohne Rückfrage oder Warnung |
| [K-156] | B20.3 | M | widerspruch_entscheidung | sicher | Feste Grenzen der Schutzwerte ohne Zuschlag für den Messfehler: ov_stop_mv, idle_current_ma, Schalterprüfung, Quellwiderstand und t_shutdown_dc |
| [K-157] | B20.2 | M | neu | sicher | Eine Freigabe der Antriebe endet nie von selbst und ist am Roboter nicht zu erkennen: READY leuchtet mit gesperrten und mit scharfen Antrieben gleich grün |
| [K-158] | B09.3 | M | neu | sicher | Verlieren die eFuses U3 oder U4 ihre Schutzwirkung, bemerkt es niemand; Kontrolle nach einem Kurzschluss und wiederkehrende Prüfung fehlen |
| [K-159] | B11.5 | M | neu | sicher | Laden mit Kabel: Die Fahrsperre erkennt nur Strom durch den Sensor, nicht das gesteckte Kabel |
| [K-160] | B11.4 | M | neu | wahrscheinlich | Die Akkutemperatur misst niemand: Nach einer Fahrt in warmer Luft ist der Akku wärmer als die 45 °C, bis zu denen er geladen werden darf |
| [K-161] | B11.5 | M | neu | sicher | Das Laden überwacht im Roboter niemand: keine Grenze für Zeit, Spannung oder Temperatur, unter 43,5 V keine Meldung; Daten zum Überladeschutz des BMS fehlen |
| [K-162] | B14.3 | M | bekannt_offen | wahrscheinlich | Keine Vorgabe für die Wärmeabfuhr: Im geschlossenen Gehäuse wird die Luft an der Platine beim zügigen Arbeiten 34 bis 67 °C warm, gerechnet ist mit 40 °C |

Die 141 Befunde der Stufe N und die 23 Hinweise stehen in [BEFUNDE.md](BEFUNDE.md) und in [befunde.json](befunde.json).

## 5. Befunde – Einzelheiten

Hier stehen die neun Befunde der Schwere H im Volltext; alle übrigen erreichen Sie über [BEFUNDE.md](BEFUNDE.md).

### K-001 Rückstromsperre spricht spät und je nach Stromverlauf verschieden an; kurze Rückladung widerspricht dem Wortlaut von BAT-003

**Bereich/Prüfpunkt:** B04.6 · **Schwere:** H (hoch) · **Sicherheit:** wahrscheinlich · **Art:** neu · **Tritt ein:** im normalen Betrieb · **Beheben:** vor der Bestellung, über Entscheidung, Unterlage, Messung, Layout

**Ort:** Q4, Q5, Q6, U1.1, U1.2, U1.24, Q3; Netz `MAIN_DGATE`, `MAIN_COMMON`, `SYS_BUS_P`; Lage F.Cu; bei (90 | 55) mm; `hardware/power-management-unit/rev-a3-layout-280x260/kicad/02_main_switch_lm74930.kicad_sch`

**Was ist falsch?** U1 braucht 5 bis 16 mV zwischen A und C, um schnell zu sperren. Q4 bis Q6 mit Kupfer ergeben nur rund 0,39 mΩ, bei schnellen Änderungen 0,66 mΩ und rund 0,7 nH, weil die Messpunkte rund 20 mm von den MOSFETs entfernt sitzen.

**Folge, wenn nichts geschieht:** Eine Rückspeisung von 8,6 A fließt nach hoher Last typisch 44 ms, ungünstig 186 ms in den Akku. Für den Akku ist das unbedeutend (höchstens rund 1,6 As), die gesperrte Anforderung ist aber wörtlich verletzt.

**Nachweis:** U1 sperrt schnell erst bei −5, −10,5 oder −16 mV zwischen A und C. Eine Feldrechnung aus der Platinendatei ergibt zwischen den Messpunkten 0,39 mΩ bei langsamen und 0,66 mΩ bei schnellen Änderungen (70 kHz), dazu 0,63 bis 0,77 nH. Damit spricht die schnelle Sperre bei −10,5 mV langsam erst bei rund 27 A an; 8,6 A reichen nicht. Dann entlädt nur der kleine Regelstrom von typisch 13,5 µA die Gates, was 44 bis 186 ms dauert. Aus 8,6 A und 186 ms folgen rund 1,6 As.

**Empfehlung:** Der Projektinhaber ergänzt BAT-003 um eine zulässige kurze Rückladung, Vorschlag 3 As je Vorgang. Die Rückladung am Prototyp mit dem INA228 messen. Rev B: A und C dicht an Source und Drain von Q4 bis Q6 anschließen, A und OUT getrennt führen. Das ersetzt die Abhilfe zu [K-003] nicht.

**Quellen:** Texas Instruments, LM74930-Q1, SNOSDF6 (10/2023), S. 8, 17 und 28; requirements.yaml, BAT-003 und CHOP-002; HomeMy_PMU_RevA.kicad_pcb, Netze MAIN_COMMON und SYS_BUS_P

**Nachweisdateien:** `rechnungen/B04X_rueckstrom_teilkurzschluss.txt`, `rechnungen/B04_schwellen.txt`, `rechnungen/ZT1s/feld_konv.txt`

### K-002 U17 sperrt früher, als U16 den Zustand verliert: Nach Aussetzer am Akku oder Überlast am Labornetzteil schaltet der Hauptschalter ohne Taster wieder ein

**Bereich/Prüfpunkt:** B07.10 · **Schwere:** H (hoch) · **Sicherheit:** wahrscheinlich · **Art:** neu · **Tritt ein:** nach einem einzelnen Fehler · **Beheben:** vor der Bestellung, über Bestückung, Firmware, Messung, Unterlage

**Ort:** U17.3, U16.1, U16.6, U16.8, U25.6, U22, U17, U16, U25, U23, U1.4, C6, R200, R201; Netz `AON_3V3`, `AON_RESET_N`, `WAKE_RAW_EN`, `WAKE_KILL`, `AON_WAKE_EN`; Lage F.Cu; bei (71 | 219) mm; `hardware/power-management-unit/rev-a3-layout-280x260/kicad/06a_aon_wake_p1.kicad_sch`

**Was ist falsch?** U17 sperrt die Wecklogik schon, wenn die Always-on-Spannung unter 2,86 bis 2,97 V fällt. U16 behält seinen Einschaltzustand aber bis 2,2 bis 2,5 V, und die Sperre durch U17 wird nirgends gespeichert. Erholt sich die Spannung in dieser Lücke, gibt U17 nach 0,12 bis 0,35 s wieder frei.

**Folge, wenn nichts geschieht:** (1) Fällt der Akku für rund 10 bis 25 ms aus (über alle Toleranzen 5 bis 48 ms), schaltet der Hauptschalter ohne Tastendruck wieder ein. Das geschieht, wenn der Rechner aus ist und hinter U3 und U4 nur wenige Watt gezogen werden (typisch unter 2 bis 4 W), im Startfenster und am Prüfstand mit 5 V an J11. Bei laufendem Rechner bleibt der Roboter wie vorgesehen aus. (2) In Stufe B der Inbetriebnahme (Netzteil 36 V/1 A, 5 V dauernd an J11) genügt ein Fehler am Systembus von 0,3 bis rund 7 Ω: Der Hauptschalter schaltet drei- bis achtmal je Sekunde erneut auf den Fehler, bis U1 nach 0,2 bis 2,8 s verriegelt, oder ohne Ende. Das Netzteil zeigt dabei im Mittel nur 20 bis 310 mA. Am Akku selbst tritt das nur bei einem stark gealterten, kalten Akku auf (364 mΩ). Die gesperrte Vorgabe MAIN-001 (neuer Versuch nur mit dem Taster) ist in diesem Aufbau nicht erfüllt. Die Antriebe bleiben in beiden Fällen gesperrt.

**Nachweis:** U17 sperrt bei 2,86 bis 2,97 V und gibt nach 120 bis 350 ms wieder frei (SBVS193D, S. 7 und 8); U16 verliert seinen Zustand erst bei 2,2 bis 2,5 V (2954fb, S. 3). Aus dem Zerfall der Always-on-Spannung folgt ein Fenster von typisch 12 bis 24 ms, über alle 512 Toleranzecken 6 bis 48 ms. Zwei getrennte Modelle zeigen das Wiedereinschalten auch bei 0,3 bis rund 7 Ω am Systembus mit 36 V/1 A. Im Vergleich über je 48 Toleranzecken ergab der heutige Typ K33 in 34 Fällen einen Selbststart, der Typ G18 in keinem.

**Empfehlung:** (1) Vor der Bestellung der Werksbestückung U17 von TPS3839K33DBZR auf TPS3839G18DBZR ändern (1,63 bis 1,70 V, gleiches Gehäuse, gleiche Pins). U16 verliert seinen Zustand dann zuerst, und der Roboter bleibt bis zum nächsten Tastendruck aus, auch im Startfenster und ohne Firmware; nur bei Fehlern unter rund 2 Ω schaltet U1 noch bis 0,6 s nach. Die Wecklogik überbrückt Aussetzer dann typisch bis 16 statt 12 ms (8 bis 30 statt 6 bis 24 ms), und so lange bleibt auch die Freigabe der Antriebe gesetzt; bei 100 W sinkt der Motion-Bus dabei auf rund 20 V. (2) Zwingend dazu die zwei Abtastungen an IO35 [K-172]: Sonst meldet die Firmware beim Überbrücken in bis zu 62 % der gerechneten Fälle einen falschen Hauptfehler und sperrt bis zum Neustart. (3) Aufdruck prüfen: PZAI an U17, PYZI an U26. Beide haben dasselbe Gehäuse; ein G18 an U26 würde einen 3,3-V-Einbruch nicht mehr erkennen. (4) Prüfstand-Anleitung vor Schritt B2: stromlos TP6 gegen TP15 messen (Soll rund 30 kΩ mit den neuen Teilern der eFuses, 33,5 kΩ mit den alten, nicht einige Ohm), das erste Einschalten ohne 5 V an J11 ausführen (jeder Fehlversuch endet dann spätestens nach 5,3 s), TP6 mit dem Oszilloskop beobachten und bei pulsierender Spannung abschalten; die Anzeige des Netzteils genügt nicht. (5) In T1 und Stufe B Unterbrechungen von 2, 5, 10, 20, 30 und 50 ms und eine Überlast von 3 bis 6 Ω am Systembus prüfen, mit und ohne 5 V an J11 und auch mit gedrücktem Taster: Nach einem Ausschalten darf der Hauptschalter nie von selbst wieder einschalten. (6) Nur wenn U17 unverändert bleibt, die Firmwareregel: ESP_MAIN_HOLD lösen, wenn der Systembus nach dem Hochlauf zweimal nacheinander unter 15 V liegt und der Akkustrom am INA228 zugleich unter rund 20 mA, und zusätzlich, wenn der Systembus zweimal binnen 3 s von unter 1,5 V auf über 3 V steigt; jede Prüfung des Hauptschalters frühestens 6,1 s nach dem letzten Anstieg des Systembusses. Den ersten Teil dieser Regel braucht [K-195] in jedem Fall. Die Regel ist nur zweite Wahl: Besteht der Fehler schon beim ersten Einschalten, steht der Systembus je Versuch nur 0,1 bis 5 ms über 15 V, und der erste Teil greift bei 10 ms Abtastung erst nach bis zu 38 s oder gar nicht; im Startfenster wirkt das Lösen erst nach 4,8 bis 5,3 s. Eine Schwelle von 2,5 V unter der Akkuspannung ist wegen des Messfehlers von bis zu ±2,3 V zu knapp. (7) Die Aussage zum Wiederanlauf in WAKE_IO.md (Z. 68) berichtigen. Rev B: AON_RESET_N bei eingeschaltetem U16 das Hauptfehler-Latch setzen lassen; U63 darf dafür nicht mehr von AON_RESET_N gesperrt werden.

**Nachgerechnete Abhilfe:** der ursprüngliche Vorschlag reichte nicht; oben steht die berichtigte Fassung. Netzliste nachgerechnet: Systembus gegen Minus heute 33,5 kΩ, mit den neuen Teilern der eFuses und R252 = 6,98 kΩ 29,8 kΩ. Mit 234 bis 280 µF fällt der Bus ohne Wandler in 7 bis 9 s von 42 auf 15 V und in 26 bis 31 s auf 1 V.

**Klärung:** (1) TP6, TP18 und TP19 bei 5 Ω Überlast aufnehmen: Zieht U1 beim Aufwachen kurz FLT, verhindert das den Selbststart womöglich schon heute. (2) Mit TPS3839G18 den Versuch mit gedrücktem Taster ausführen: Bei Unterbrechungen von rund 10 bis 55 ms könnte U16 den gedrückten Taster als neuen Start werten; das Datenblatt sagt dazu nichts. (3) Die Schwelle von 20 mA am INA228 und die Lieferbarkeit des TPS3839G18DBZR prüfen.

**Quellen:** Texas Instruments, TPS3839, SBVS193D, S. 7 und 8; Analog Devices (Linear), LTC2954, 2954fb, S. 3, 6 und 9; Analog Devices (Linear), LT3014B, 3014bfb, S. 4; Texas Instruments, LM74930-Q1, SNOSDF6, S. 6, 8 und 17

**Nachweisdateien:** `rechnungen/B07X_akku_unterbrechung.py`, `rechnungen/U03_ueberlast.txt`, `rechnungen/T09_einbruch.txt`

### K-003 Stopp der Antriebe aus hohem Strom zieht den Akkueingang unter Masse und kann U1 und den INA228 beschädigen

**Bereich/Prüfpunkt:** B16.1 · **Schwere:** H (hoch) · **Sicherheit:** wahrscheinlich · **Art:** neu · **Tritt ein:** bei Fehlbedienung oder beim Messen · **Beheben:** vor der Bestellung, über Layout, Bestückung, Messung, Unterlage

**Ort:** U1, U11, C1, D1, C408, C409, C410, Q4, Q5, Q6, U3, U4, U1.18, U1.19; Netz `BATT_SENSED_P`, `BATT_FUSED_P`, `SYS_BUS_P`; Lage F.Cu; bei (77 | 97) mm; `hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb`

**Was ist falsch?** Öffnet das Motion-Gate unter Last, lädt der Strom der Akkuleitung den Systembus auf, an dem nur rund 5 µF liegen. Der Strom kehrt um, U1 sperrt die Rückstromsperre bei typisch 8 bis 23 A, und für diesen Strom fehlt am Akkueingang ein Weg. C1 hat bei 42 V nur 67 nF. Den Kondensator, den TI am gemeinsamen Source-Knoten MAIN_COMMON zeichnet, gibt es nicht.

**Folge, wenn nichts geschieht:** Der Akkueingang schwingt für rund 0,5 µs auf typisch −7 bis −18 V, im Einzelfall bis rund −50 V. U1 verträgt −1 V, U11 −0,3 V. Der Fall beginnt bei Stopps aus rund 25 bis 30 A. Zwischen 45 und 80 A tritt er je nach Rechenmodell in rund 6 bis 40 % der gerechneten Toleranzfälle auf. Im ruhigen Betrieb mit 4 bis 5 A kommt er nicht vor, wohl aber beim Überstrom des Motion-Gates, beim Einbruch-Stopp mit schwachem Akku und beim Not-Halt gegen einen blockierten Arm. Auch ein Kurzschluss an der Motion-Klemme (18 % der Toleranzfälle), am Armkabel (2 %) oder ein Wackelkontakt am Akku (2 %) löst ihn aus. Ein beschädigter U1 fällt nicht sofort auf; er trägt aber Überstrom-, Kurzschluss- und Unterspannungsschutz des ganzen Roboters.

**Nachweis:** Nach der Netzliste liegt an MAIN_COMMON kein Kondensator; TI zeichnet dort 1 µF (Bild 8-1). Eine Handrechnung mit 38 V, 0,975 µH und 23 A Abrissstrom ergibt am Eingang −32 V mit den heutigen 91 nF, +9 V mit zusätzlich 1 µF und +24 V mit 4,7 µF. Heute genügen rechnerisch schon 12,8 A Abrissstrom für −1 V. Streuungsrechnungen mit verschiedenen Annahmen zum Verzug von U1 ergeben zwischen 45 und 80 A Anteile von rund 6 bis 40 % der gerechneten Toleranzfälle. In den schädlichen Fällen dauert die Unterschreitung im Median 0,4 bis 0,5 µs.

**Empfehlung:** Vor der Bestellung am Systembus einen Elko 220 µF/100 V mit 0,15 Ω in Reihe vorsehen [K-023]. Er behebt diesen Befund: U1 sperrt beim Stopp nicht mehr, und der Akkueingang bleibt positiv. Er gehört zur Stufe 1 des gemeinsamen Bauteilsatzes (Maßnahmenliste, Paket P1) und darf nur zusammen mit R7 bis R10 = 100 Ω, R400 = 4,7 kΩ [K-005] und 1 µF an C21 und C26 [K-022] kommen. Elko und Widerstand zusammen nie unter rund 0,12 Ω, sonst reißt der Strom in einem Teil der Fälle weiter ab und U2 trennt mehr Strom. Ein Kondensator an MAIN_COMMON, wie TI ihn in Bild 8-1 zeichnet, ist daneben nicht nötig; allein genügt er nicht sicher. C1 nie ohne Reihenwiderstand auf 1 µF vergrößern [K-017]. Gegen das Trennen einer Rückspeisung ab rund 9 A hilft der Elko nicht; dafür kommt in Stufe 2 ein Kondensator 1 µF an die Drains von Q1 bis Q3, ohne Layoutänderung 0,47 µF auf den Platz C1. Eine Diode am Eingang, kleinere R4 bis R6 oder ein RC-Glied nur an VS genügen allein nicht. Die Inbetriebnahmestufe T2 anpassen: zuerst ohne den Elko, dann den Elko von Hand einlöten und mit 1 A wiederholen; die Grenze von 100 µF ist nur eine Vorgabe für den ersten Versuch und darf auf 300 µF steigen. Fertige Platinen: Elko mit Widerstand an die Lötflächen von C409 löten. Nachweis ohne Antriebe mit Lastwiderständen an J3 oder J5: Strom in 5-A-Stufen erhöhen, auch ohne Wandler und bei 34 bis 36 V, dabei VS und SYS_BUS_P messen.

**Nachgerechnete Abhilfe:** der ursprüngliche Vorschlag reichte nicht; oben steht die berichtigte Fassung. Stopps aus 45, 80 und 110 A in zwei unabhängigen Rechnungen mit je 40 bis 100 Toleranzfällen: Der Akkueingang bleibt mit dem Elko bei mindestens +21 V, heute fällt er bis −56 V. Der Elko allein genügt dafür. Nur 1 µF an MAIN_COMMON lässt noch 2 bis 5 % der Toleranzfälle knapp unter −1 V (tiefst −3,6 V), und U1 sperrt weiter in 55 bis 95 %. Bei 15 A Rückspeisung bleiben mit dem Elko allein bis −26 V, mit 1 µF mindestens +11 V. Nebenwirkungen: Einschalten: typisch 8 bis 10 A, ein MOSFET allein 22 A und 0,23 J; die SOA von Q1 bis Q3 ist zu höchstens 0,23 ausgenutzt. An 1 A dauert das Laden 10 ms. Der Systembus bleibt nach dem Ausschalten ohne Wandler einige Sekunden geladen; vor Arbeiten messen.

**Klärung:** Den Verzug der Rückstromsperre von U1 am Prototyp messen; er ist nicht zugesichert und bestimmt die Häufigkeit. Genügt eine reine Bestückungsänderung ohne neues Kupfer, wäre Schwere M angemessen.

**Quellen:** Texas Instruments, LM74930-Q1, SNOSDF6 (10/2023), S. 5, 8, 17, 24 und 32; Texas Instruments, LM74930Q1EVM, SLUUCW6 (11/2023), S. 11; Texas Instruments, INA228, SLYS021A, S. 3; Texas Instruments, TPS4811-Q1, SLUSEE5E, S. 7; DESIGN_REVIEW_AND_BRINGUP.md, Zeile 40

**Nachweisdateien:** `rechnungen/ZV1_ccs.txt`, `rechnungen/U01_haeufigkeit.txt`, `rechnungen/ZT1s/feld_konv.txt`

### K-004 Schutzdiode D2 am Systembus hängt mit der Masse nur an einer 0,2 mm breiten, 33 mm langen Innenbahn; A3-30 gilt als umgesetzt und ist es für D2 nicht

**Bereich/Prüfpunkt:** B16.1 · **Schwere:** H (hoch) · **Sicherheit:** sicher · **Art:** neu · **Tritt ein:** nach einem einzelnen Fehler · **Beheben:** vor der Bestellung, über Layout, Fertigungsangaben, Unterlage

**Ort:** D2.2; Netz `BATT_N`, `SYS_BUS_P`; Lage In1.Cu (Bahn), In2.Cu (Kupferinsel); bei (111,27 | 83,66) mm; hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb, Zone A2/BATTERY_CONTROL_REFERENCE; hardware/power-management-unit/rev-a3-layout-280x260/A3_ARBEITSPROTOKOLL.md, Schritt 3a und Vergleichstabelle vom 2026-12-18

**Was ist falsch?** D2 soll Spannungsspitzen am Systembus ableiten. Ihr Masseanschluss endet auf In2 in einer Kupferinsel von 82 mm² ohne Verbindung zur Akkumasse. Der einzige Weg dorthin führt über eine 0,2 mm breite und 33,2 mm lange Bahn auf In1 (82 mΩ). Die Insel entsteht, weil die Massefläche auf In2 eine Mindestbreite von 1,2 mm hat; die 0,6 mm breiten Stege zwischen den Vias von SYS_BUS_P lässt KiCad deshalb ohne Meldung weg. Genau diesen Zustand sollte der Änderungsauftrag A3-30 beseitigen. Die Änderungsliste führt ihn als umgesetzt, und die DRC erkennt den Fehler nicht [K-175].

**Folge, wenn nichts geschieht:** D2 klemmt nur zu einem Bruchteil. Trennt das Motion-Gate einen Kurzschluss unmittelbar an den Armklemmen J3 oder J4, liegt der Eingang der eFuses U3 oder U4 rechnerisch in einem Drittel bis drei Vierteln der gerechneten Toleranzfälle über dem Grenzwert von 67 V; mit breit angeschlossener D2 sind es 3 bis 18 %. Reagiert U2 nur auf ein ununterbrochen anstehendes Signal, sind es 80 bis 100 % und 38 %. Bei einem Kurzschluss am Ende eines Armkabels sind es höchstens 3 %. Werden die eFuses beschädigt, fällt die Steuerung aus, oder der Rechner verliert Versorgung oder Schutz [K-023]. Reißt die Bahn oder eines ihrer beiden Vias, ist D2 ohne jede Anzeige wirkungslos, und der Systembus steigt beim Abschalten eines Kurzschlusses auf bis zu 80 bis 90 V.

**Nachweis:** Im Kupfermodell der Platine ist D2 Pin 2 ohne die 33,2 mm lange Bahn als einziger von 77 BATT_N-Anschlüssen von J2 getrennt; die Gerberdatei von In2 zeigt dieselbe Insel von 82,3 mm². Der Widerstand folgt aus 33,2 mm Länge, 0,2 mm Breite und 35 µm Kupfer: 82 mΩ bei 20 °C. Drei getrennte Rechnungen für den Kurzschluss an J3 oder J4 ergeben am Eingang von U3 oder U4 über 67 V in 33 bis 73 % der gerechneten Toleranzfälle. Muss das Signal an U2 ununterbrochen anstehen, sind es 80 bis 100 %. Der Systembus erreicht ohne wirksame D2 im Schaltungsmodell 57 bis 80 V, in einer zweiten Rechnung bis 90 V; zulässig sind 67 V an U3 und U4 und 70 V an U1.

**Empfehlung:** Vor der Bestellung D2 Pin 2 breit an die Akkumasse anbinden; Bestückung, Firmware oder Montage beheben den Fehler nicht. Auf In2 rund um D2 (x 100 bis 116 mm, y 76 bis 92 mm) eine eigene BATT_N-Fläche mit höherer Priorität anlegen: Abstand 0,3 mm wie bisher, Mindestbreite 0,5 statt 1,2 mm. Dann bleiben die Stege stehen, und weder ein Via noch ein Bauteil muss weichen. D2 nicht drehen, denn um 180 Grad verdreht schließt sie den Systembus kurz [K-179]. Danach die dünne Bahn mit ihren Vias bei (111,27 | 83,66) und (110,58 | 116,36) löschen und nach dem Füllen prüfen, dass D2 Pin 2 auch ohne sie mit J2 verbunden ist (Ziel höchstens 3 mΩ). Nur zusammen mit dem gedämpften Elko umsetzen (gemeinsamer Bauteilsatz, Maßnahmenliste, Paket P1, Stufe 1), denn die breite Masse allein verschlechtert den Stopp aus hohem Strom für den Akkueingang [K-003], [K-023]. Mit dem Elko und den Schutzdioden an U3 und U4 [K-022] ist D2 für die Grenzwerte nicht mehr nötig; die Änderung bleibt sinnvoll, weil sie kein Teil kostet, 2 bis 7 V Reserve am Systembus bringt und wirkt, falls der Elko ausfällt. Die Angaben zu A3-30 in Änderungsliste und Arbeitsprotokoll berichtigen und die Lochzahl im Bestelltext nachführen [K-186]. Schon gefertigte Platinen: isolierter Draht ab 1 mm² von D2 Pin 2 nach C409 Pin 2 oder D404 Pin 2 (rund 10 mm); er ist nur Reserve, wichtiger ist dort der Elko.

**Nachgerechnete Abhilfe:** der ursprüngliche Vorschlag reichte nicht; oben steht die berichtigte Fassung. In einer Kopie der Platine umgesetzt: Die Fläche füllt sich in einem Stück mit 205 mm², D2 Pin 2 ist ohne die dünne Bahn mit J2 verbunden. Allein über In2 sind es rund 2,5 mΩ statt 82 mΩ. Die DRC bleibt ohne Fehler. Kurzschluss an J3 mit Stufe 1: IN von U3 und U4 mit breiter D2 64 und 62 V typisch, 83 und 91 V ungünstig; mit dünner Bahn 64 V typisch, 86 und 99 V ungünstig.

**Klärung:** Sicher ist die fehlende Anbindung. Die Höhe der Spitzen an U3 und U4 ist gerechnet und lässt sich nur beim Abschalten eines energiebegrenzten Kurzschlusses an J3 oder J4 messen. TI kann sagen, ob U2 ein ununterbrochen anstehendes Kurzschlusssignal verlangt; davon hängt ab, wie oft 67 V überschritten werden.

**Quellen:** Bourns, PTVS1-xxxC-H, REV. 06/25, S. 1 und 2; Texas Instruments, TPS2663x, SLVSE94G (06/2024), S. 5; Texas Instruments, LM74930-Q1, SNOSDF6 (10/2023), S. 5; AENDERUNGSLISTE_A3.md, A3-30, Zeilen 69 und 336; A3_ARBEITSPROTOKOLL.md, Zeilen 65 und 610

**Nachweisdateien:** `rechnungen/L01_inseln.txt`, `rechnungen/W07_dioden2.txt`

### K-005 Beim Trennen eines Kurzschlusses am Motion-Bus fällt SRC von U2 weit unter −30 V; die empfohlenen Abhilfen müssen aufeinander abgestimmt werden

**Bereich/Prüfpunkt:** B16.2 · **Schwere:** H (hoch) · **Sicherheit:** wahrscheinlich · **Art:** neu · **Tritt ein:** nach einem einzelnen Fehler · **Beheben:** vor der Bestellung, über Bestückung, Messung, Layout

**Ort:** U2.13, U2.12, U2.14, U2.15, Q7, Q8, Q9, Q10, C312, C313, D60, R7, R8, R9; Netz `MOTION_COMMON`, `MOTION_BUS_P`, `CHOPPER_N`; Lage F.Cu; bei (276,5 | 120) mm; `hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb`

**Was ist falsch?** Zwischen Q9/Q10 und den Armklemmen fehlen Kondensator und Freilaufdiode; die Schleife hat 46 bis 57 nH. Mit 10 Ω an R7 bis R10 schaltet U2 so schnell ab, dass diese Induktivität MOTION_COMMON ins Negative zieht.

**Folge, wenn nichts geschieht:** SRC fällt beim Kurzschluss an J3 oder J4 bei einem Anteil von 88 % der gerechneten Toleranzfälle unter den Grenzwert von −30 V, im Median auf −50 V (5 bis 95 %: −74 bis −20 V). Am Ende eines Armkabels sind es im Median −23 V und 32 % der gerechneten Toleranzfälle. Q7 erreicht in 21 % der gerechneten Toleranzfälle über 100 V. U2 kann beschädigt werden, und dann trennt kein Stopppfad die Antriebe mehr.

**Nachweis:** Zwei Feldrechnungen aus der Platinendatei ergeben für die Schleife zwischen SRC und GND 46 bis 57 nH. Mit 10 Ω ändert sich der Strom beim Abschalten um 990 bis 1340 A/µs; das sind 45 bis 61 V an der Schleife. Die Streuungsrechnung ist an der TI-Messkurve Bild 9-5 geeicht und liefert den Median von −50 V. TI erlaubt an SRC höchstens −30 V gegen GND (S. 7). Dass 100 statt 47 Ω nötig sind, zeigen zwei verschiedene Rechenverfahren mit derselben Rangfolge der Abhilfen.

**Empfehlung:** R7 bis R10 von 10 auf 100 Ω (mindestens 82 Ω) und im selben Schritt R400 auf 4,7 kΩ; beides sind Bestückungsänderungen. Sie beheben diesen Befund (gemeinsamer Bauteilsatz, Maßnahmenliste, Paket P1, Stufe 1). 47 Ω reichen nicht: Beim Kurzschluss an J3 bleiben mit steifer Quelle −44 bis −61 V. In der äußersten Ecke der Toleranzen fällt SRC auch mit 100 Ω auf −35 bis −48 V. Deutlich mehr als 100 Ω erwärmt die MOSFETs zu stark. Der Elko am Systembus nach [K-023] erhöht den Abschaltstrom; er darf deshalb nur zusammen mit den 100 Ω kommen und braucht 0,15 Ω in Reihe. C400 bleibt bei 47 nF, D415 bleibt bestückt [K-018]. Der Platz R415 bleibt frei; eine Diode dort hilft nur zusätzlich und macht die Flanke an CS− steiler; auch ein Entladewiderstand kommt dort nicht hin ([K-056]). Im Kurzschlussversuch mit begrenzter Energie TP9 gegen Pin 6 von U2 messen, im Betrieb und bei der Freigabe auf einen Kurzschluss. Rev B: Kondensator und Freilaufdiode unmittelbar an Q9 und Q10 und an J3 und J5.

**Nachgerechnete Abhilfe:** wirkt wie vorgeschlagen. Zwei unabhängige Rechnungen zum Kurzschluss an J3 mit dem ganzen Satz: SRC typisch −4 und −5 V statt −47 und −70 V, in 40 Toleranzfällen höchstens −10 V, in der äußersten Ecke −45 V. Freigabe auf einen Kurzschluss: höchstens −9 und −14 V statt −51 und −72 V. Mit 47 Ω bleiben beim Kurzschluss an J3 −52 V, mit 82 Ω −25 V. Nebenwirkungen: Das Abschalten dauert rund 1,3 µs länger. Die Abschaltenergie je MOSFET steigt auf 2,6 mJ typisch und 5,6 mJ ungünstig; die SOA reicht dafür.

**Klärung:** Die Spannung von SRC gegen GND ist nur gerechnet. Ein Kurzschlussversuch mit begrenzter Energie, gemessen an TP9 gegen Pin 6 von U2, zeigt, ob die 100 Ω genügen.

**Quellen:** Texas Instruments, TPS4811-Q1, SLUSEE5E (April 2026), S. 7 (SRC gegen GND −30 V), S. 10, S. 38 und 39; Nexperia, PSMN1R4-100ASE, 20.10.2025, S. 3 bis 8; Texas Instruments, TPS48110Q1EVM, SLUUCO3A (Dezember 2022), S. 3 und 12; hardware/power-management-unit/rev-a3-layout-280x260/kicad/HomeMy_PMU_RevA.kicad_pcb

**Nachweisdateien:** `rechnungen/W02_src_widerspruch.txt`, `rechnungen/U02_reihe_frei47.txt`, `rechnungen/EF_L2_n52.txt`

### K-006 Bestelltext nennt keine Mindestdicke: Die Platine darf dünner als die 1,60 mm geliefert werden, die das Datenblatt der Einpressklemmen J1 bis J6 verlangt

**Bereich/Prüfpunkt:** B17.1 · **Schwere:** H (hoch) · **Sicherheit:** sicher · **Art:** neu · **Tritt ein:** bei Fertigung oder Bestückung · **Beheben:** vor der Bestellung, über Fertigungsangaben, Unterlage, Messung, Layout

**Ort:** J1, J2, J3, J4, J5, J6; hardware/power-management-unit/rev-a3-layout-280x260/manufacturing/BESTELLPAKET_KANDIDAT/HomeMy_PMU_A3_PCB_fabrication_notes_EN.txt, Abschnitt Board

**Was ist falsch?** Bestelltext und Jobdatei nennen nur „finished thickness 1.6 mm“ und einen Nennaufbau von genau 1,60 mm; die eigene Grenze von 1,60 bis 1,70 mm (Prüftor D6) steht dort nicht. Vertragsgemäß wären damit 1,44 bis 1,76 mm (±10 %), bei PCBWay in der engeren Klasse 1,47 bis 1,73 mm. Würth verlangt für die Klemme mindestens 1,6 mm, und die eigene Einpressunterlage erklärt ±10 % deshalb für unzulässig.

**Folge, wenn nichts geschieht:** Ist die Platine dünner, sind die Klemmen des Hauptstroms (50 A dauernd, 150 A kurz) außerhalb der Herstellerangabe eingesetzt, und das lässt sich nicht nacharbeiten. Dass die Verbindung dann versagt, ist nicht belegt.

**Nachweis:** Die Fertigerangaben und die Gerber-Jobdatei („BoardThickness“ 1.6) enthalten keine Toleranz. Der Nennaufbau ist 70 + 150 + 35 + 1090 + 35 + 150 + 70 = 1600 µm, also ohne Reserve. JLCPCB und PCBWay nennen als Standard ±10 % (1,44 bis 1,76 mm). PCBWay bietet für 1,0 bis 1,6 mm auch ±0,13 mm oder einseitig den doppelten Wert an, also 1,60 bis 1,86 mm. Würth nennt mindestens 1,6 und höchstens 3,2 mm, beschreibt aber kein Versagen darunter.

**Empfehlung:** In den Bestelltext „Dicke zwischen den äußeren Kupferflächen, ohne Lötstopplack, an keiner Stelle unter 1,60 mm und höchstens 1,86 mm“ aufnehmen (Nennmaß 1,6 mm mit einseitiger Toleranz +0,26/−0 mm, so bietet es PCBWay an). Messwerte an den vier Ecken und neben J1 bis J6 mitliefern lassen und vor dem Einpressen nachmessen. Die interne Obergrenze von 1,70 auf 1,86 mm anheben, denn ein Band von 0,10 mm sagt kein Fertiger zu; die Klemme ist bis 3,2 mm zugelassen, ihr Stiftüberstand bleibt mindestens 1,34 mm. Gleichzeitig die 18 Bohrungen 0,20 mm auf 0,30 mm vergrößern [K-182], sonst liegt jede dickere Platine bei PCBWay außerhalb der Grenze für 0,20-mm-Löcher. Die Angabe überall gleich ändern: Vorlage in a3_bestellpaket.py (Z. 47), manufacturing/README.md, Entwurfsmanifest, PCB_STACKUP_PRESSFIT.md, REQUIREMENTS_TRACEABILITY.md (PCB-001), REV_A_ASSUMPTIONS.md (A12) und DESIGN_REVIEW_AND_BRINGUP.md (D6). Ein Nennmaß von 2,0 mm ist nur ein Ausweichweg, er verlangt einen neuen Lagenaufbau.

**Klärung:** Bei Würth anfragen, ob mit 1,6 mm das Nennmaß oder das Istmaß gemeint ist. Gilt das Nennmaß, sinkt die Schwere deutlich. Dazu die Toleranzzusage des gewählten Fertigers schriftlich einholen.

**Quellen:** Würth Elektronik, 7461103, Rev. 001.005 (2025-09-11), S. 1; PCBWay, PCB Capabilities, abgerufen 2026-12-21, Nr. 5 und 28; JLCPCB, PCB Capabilities, abgerufen 2026-12-21, Zeile „Thickness Tolerance“; PCB_STACKUP_PRESSFIT.md, Z. 7; HomeMy_PMU_A3_PCB_fabrication_notes_EN.txt, Z. 6, 11 und 12

**Nachweisdateien:** `rechnungen/B17X_dicke.txt`, `rechnungen/B01X_kernzahlen.txt`

### K-007 Geplante 15-A-Schmelzsicherung im Bankkabel widerspricht der gesperrten Anforderung TOP-005; löst sie aus, ist der Bremschopper ohne Meldung wirkungslos

**Bereich/Prüfpunkt:** B02.7 · **Schwere:** H (hoch) · **Sicherheit:** sicher · **Art:** neu · **Tritt ein:** nur Unterlagen · **Beheben:** vor dem ersten Einschalten, über Kabel/externe Teile, Unterlage, Entscheidung, Messung

**Ort:** J12, Q40, U35, U400; Netz `MOTION_BUS_P`, `CHOP_DRAIN`; hardware/power-management-unit/rev-a3-layout-280x260/manufacturing/A3_EXTERNE_STUECKLISTE.csv, Zeile EXT_RBANK_SICHERUNG

**Was ist falsch?** Die externe Stückliste sieht im Kabel der Bremswiderstände (J12) eine träge 15-A-Schmelzsicherung vor (EXT_RBANK_SICHERUNG, Grundlage „CH-04“, Stand offen). Die gesperrte Anforderung TOP-005 lässt nur die 60-A-Akkusicherung zu. CHOP-001 und der Architekturbeschluss vom 2026-09-10 schließen eine Sicherung im Chopperzweig aus. Eine Entscheidung zu dieser Abweichung steht in keiner Unterlage; „CH-04“ kommt sonst nur im Arbeitsprotokoll vor.

**Folge, wenn nichts geschieht:** Ist die Sicherung ausgelöst, locker oder vergessen, nehmen die Bremswiderstände keine Energie mehr auf. Weder Hardware noch Firmware melden das, und beim gewöhnlichen Arbeiten fällt es nie auf [K-120]. Der Nutzen der Sicherung ist klein: Bei dauernd leitendem Chopper fließen 10,2 A (42 V), dabei löst sie nicht aus. Ab 57 bis 64,5 A trennt das Motion-Gate nach 0,11 bis 0,21 s. Sie hilft also nur bei einem Fehlerstrom zwischen rund 17 und 57 A. Außerdem fehlen Angaben zu Gleichspannung, Einbauort und Erkennung des Auslösens. Der Motion-Bus liegt im Betrieb bei bis zu 43,3 V und bis zur Abschaltung bei 46,3 V; übliche Kfz-Sicherungen sind nur bis 32 V ausgelegt. Der Bankstrom beträgt 10,5 A bei 43 V und höchstens 11,4 A bei 46,3 V; der Stecker J12 trägt 12 A bis mindestens 66 °C.

**Nachweis:** requirements.yaml sperrt mit TOP-005 Schmelzsicherungen in den Abgängen (branch_melting_fuses: false, only_melting_fuse: external_battery_60a) und mit CHOP-001 eine Sicherung im Chopperzweig. Zeile 3 der externen Stückliste sieht sie trotzdem vor. Der Bankstrom folgt aus 4,1 Ω: 10,2 A bei 42 V, 10,5 A bei 43 V und 11,2 A bei 46 V, also höchstens 75 % von 15 A. Laut Netzliste misst kein Bauteil diesen Strom, und die Firmware wertet die Einschaltdauer nicht aus (app.c Z. 415 bis 423, chop_warn_duty_permille = 0). Der Stecker J12 trägt nach der Herstellerkurve für MSTB-Stecker mit stehender Leiste 12 A bis 66 °C; für die genaue Paarung gibt es keine Kurve.

**Empfehlung:** Vor dem Bau des Bankkabels entscheiden und die Entscheidung mit Grund in ENTSCHEIDUNGEN.md festhalten. Empfohlen ist, die Sicherung aus der Stückliste zu streichen; TOP-005 und CHOP-001 bleiben dann unverändert. Das Bankkabel dafür kurz (höchstens rund 0,6 m), verdrillt, mechanisch geschützt und an den Widerständen hitzefest ausführen, mit 2,5 mm². Mehr nimmt der Stecker nicht auf; ein Querschnitt für 57 A Dauerstrom ist also nicht möglich. Bleibt die Sicherung, dann TOP-005 und CHOP-001 ausdrücklich ändern, einen trägen 15-A-Typ mit Halter für mindestens 60 V Gleichspannung wählen, ihn in die Leitung von J12.1 setzen und vor jeder Versuchsreihe am abgezogenen Stecker J12 rund 4,1 Ω nachmessen. In beiden Fällen die zwei Widerstände 8,2 Ω mit 1 % Toleranz bestellen; die Bank nimmt dann auch ungünstig 10,1 A auf. Für die Abgänge J3, J5, J7 und J8 bleibt es bei [K-134], für die Art der Leitung bei [K-127].

**Klärung:** Der Projektinhaber entscheidet, ob die Sicherung entfällt oder TOP-005 und CHOP-001 geändert werden. Davon hängen Querschnitt und Kabelschuh ab.

**Quellen:** hardware/power-management-unit/requirements.yaml, TOP-005 und CHOP-001; A3_EXTERNE_STUECKLISTE.csv, Zeile 3 (EXT_RBANK_SICHERUNG); docs/decisions/2026-09-10-battery-monitor-and-power-architecture.md, Abschnitt Regeneration and Bus Overvoltage; Phoenix Contact, 1776508, S. 9; firmware/pmu-esp32/components/pmu_core/src/app.c, Zeilen 415 bis 423

**Nachweisdateien:** `rechnungen/W10_zwillinge.txt`, `rechnungen/B01X_vertrag_firmware.txt`

### K-008 Freigabe auf einen bestehenden Kurzschluss überlastet Q7 und Q8, bevor die Kurzschlussabschaltung anspricht

**Bereich/Prüfpunkt:** B05.1 · **Schwere:** H (hoch) · **Sicherheit:** wahrscheinlich · **Art:** neu · **Tritt ein:** nach einem einzelnen Fehler · **Beheben:** vor dem ersten Versuch mit Antrieben, über Firmware, Bestückung, Messung, Layout

**Ort:** Q7, Q8, R34, C400, R32, U2, U2.15, U2.19, RSH2, U2.7, R59, R60, R61, C251; Netz `MOTION_GATE_DRIVE`, `MOTION_COMMON`, `MOTION_BUS_P`; Lage F.Cu; bei (155 | 35) mm; `hardware/power-management-unit/rev-a3-layout-280x260/kicad/03_motion_gate_tps48110.kicad_sch`

**Was ist falsch?** Das Gate der Motion-MOSFETs steigt wegen R34 (180 kΩ) und C400 (47 nF) nur mit rund 0,33 V/ms. Keine Stufe prüft während der Einschaltrampe, ob Strom fließt, ohne dass der Bus wie erwartet steigt.

**Folge, wenn nichts geschieht:** Liegt am Motion-Bus schon ein Kurzschluss, tragen Q7 und Q8 3 bis 9 ms lang fast die ganze Akkuspannung, bis U2 bei 86 bis 115 A abschaltet. Die SOA-Grenze des Datenblatts wird erreicht oder überschritten: kalt 0,97 bis 1,15-fach bei gleicher Aufteilung und rund 2-fach, wenn ein MOSFET alles trägt; bei 125 °C 1,29 bis 1,54-fach und rund 2,7-fach. Ein durchlegierter Q7 oder Q8 nimmt allen Stopppfaden der Antriebe die Wirkung. Dass er durchlegiert, ist wahrscheinlich, nicht sicher.

**Nachweis:** Gerechnet ist ein Kurzschluss mit 10 mΩ an 42 V und 60 mΩ Quellenwiderstand, mit den Kennlinien des MOSFET-Datenblatts. Bei zwei gleichen MOSFETs trägt jeder 50 A bei 34,2 V, also 1,72 kW und 4,9 J. Das ist das 1,05-Fache der SOA-Grenze bei 25 °C und das 1,40-Fache bei 125 °C. Die Sperrschicht erreicht dabei 173, 207 oder 247 °C bei 25, 60 oder 100 °C Gehäuse; zulässig sind 175 °C. Mit der Abschaltung bei 15 A, 0,2 ms Takt und 97 °C warmer Fahne ergibt die Rechnung 165 °C.

**Empfehlung:** Ab der Freigabe bis zum Ende der Rampe (Motion-Bus höchstens 3 V unter dem Systembus) den abgeglichenen Motion-Strom mindestens alle 0,2 ms abtasten und das Gate sofort sperren, sobald er 15 A übersteigt. Diese Schwelle darf nicht an eine niedrige Busspannung gebunden sein, sonst bleiben Teilkurzschlüsse ab 0,2 Ω unerkannt. Mit 97 °C warmer Fahne bleiben es dann 165 °C bei höchstens 24 A. Voraussetzung sind der kleinere Messbereich und der Zweipunktabgleich nach [K-128]. Vorher den Hochlaufstrom mit allen Antrieben messen; gerechnet sind bis 10,5 A. Nach einem Kurzschluss-Abwurf keine Wiederfreigabe ohne Quittung. Rev B: MOSFET mit größerer SOA (PSMN1R0-100ASE, am 22.12.2026 nicht lieferbar, siehe [K-045]) oder eigener Vorladezweig, wie TI ihn empfiehlt. R34 (180 kΩ), C400 (47 nF) und R17 bis R20 bleiben nach dem gemeinsamen Bauteilsatz (Maßnahmenliste, Paket P1) unverändert. C251 von 100 auf 33 nF ändern (gleicher Bauteilsatz) und den Filter mit dem Umbau nach [K-128] abstimmen. Bis dahin den Motion-Bus vor jeder ersten Freigabe auf Kurzschluss messen und Kurzschlussversuche nur mit begrenzter Energie fahren.

**Nachgerechnete Abhilfe:** der ursprüngliche Vorschlag reichte nicht; oben steht die berichtigte Fassung. Abbruch bei 15 A im Takt von 0,2 ms: höchstens 142 °C bei zwei MOSFET und 167 °C, wenn einer alles trägt (97 °C Fahne, Nullfehler ±2 A, C251 = 33 nF). Mit 100 nF wären es 177 °C. Eine zweite Rechnung nennt 156 °C bei zwei MOSFET. Der normale Hochlauf mit 7,7 mF und 5 A Last erreicht 12,5 A; 12 A als Schwelle wäre zu knapp. Nebenwirkungen: Der Nullfehler der Strommessung darf höchstens ±2 A betragen, sonst löst der normale Hochlauf aus oder die Reserve fehlt.

**Klärung:** Hochlaufstrom mit allen Antrieben und dem Lift-Wandler messen. Er ist bisher nur gerechnet. Liegt er nahe an 15 A, muss die Abschaltschwelle neu bestimmt werden.

**Quellen:** Nexperia, PSMN1R4-100ASE, 20.10.2025, S. 4 Bild 3, S. 5 Bild 5, S. 6, S. 7 Bild 10; Texas Instruments, TPS4811-Q1, SLUSEE5E (April 2026), S. 9, 10, 20 und 26; Texas Instruments, SLVA673A, Robust Hot Swap Design, S. 8 bis 10 und 14

**Nachweisdateien:** `rechnungen/B05X_kurzschluss_ein.py`, `rechnungen/W06_kurzschluss_ladung.txt`, `rechnungen/ZP2_abbruch.txt`

### K-009 Dauernd eingeschalteter Bremschopper (bis 430 W) ist nicht sicher beherrscht: J14 schaltet erst nach Minuten ab und hängt an U32, die Firmware greift nicht ein

**Bereich/Prüfpunkt:** B10.6 · **Schwere:** H (hoch) · **Sicherheit:** sicher · **Art:** neu · **Tritt ein:** nach einem einzelnen Fehler · **Beheben:** vor dem ersten Versuch mit Antrieben, über Firmware, Montage, Messung, Unterlage, Entscheidung, Layout

**Ort:** Q40, D61, U32, U33, R304, J12, J14, J15, U34, U31, R311; Netz `CHOP_DRAIN`, `CHOP_REQUEST`, `CHOP_THERMAL_OK`, `CHOP_ACTIVE_N`, `CHOP_TEMP_ADC`; Lage F.Cu; bei (175,5 | 177) mm; firmware/pmu-esp32/components/pmu_core/src/monitor.c, Zeilen 86-89; contracts/hardware/pmu-parameters.yaml, 0x0205, 0x0306, 0x0307

**Was ist falsch?** Leitet der Chopper dauernd (Q40 oder D61 durchlegiert, R304 offen, U32 oder U33 hängt), liegt die Bank am Akku. Schutz bietet allein der Fühler an J14, und seine Auswertung sitzt im selben LM339B (U32) wie der Chopper-Vergleicher. Die Firmware hätte mit dem Fühler J15, mit CHOP_ACTIVE_N und mit dem Akkustrom drei unabhängige Anzeigen. J15 löst aber nur eine Warnung aus, CHOP_ACTIVE_N wird nur gezählt, und die Ruhestromprüfung (12 A) liegt über dem Bankstrom. Der Architekturbeschluss vom 2026-09-10 verlangt für diesen Fall eine Abschaltung und einen unabhängigen Temperaturschutz.

**Folge, wenn nichts geschieht:** In der Bank werden 430 W bei 42 V (10,2 A) oder 316 W bei 36 V (8,8 A) umgesetzt; ihre Nennleistung ist 200 W. J14 schaltet erst nach 1,4 bis 7,4 Minuten (42 V) oder 1,8 bis 12 Minuten (36 V) ab. Das Widerstandselement ist dann 260 bis 410 °C heiß, zulässig sind 250 °C. Verliert U32 seine Versorgung (Pin 3) oder seine Masse (Pin 12), fällt auch diese Abschaltung aus: Ohne Versorgung sind die Ausgänge hochohmig, ohne Masse sinken sie nur auf 3,0 bis 3,4 V. In beiden Fällen bleibt der Treiber eingeschaltet, und „bereit“ steht weiter. Ob CHOP_FAULT_N den Fehler bei fehlender Masse meldet, ist nicht zugesichert. Das Element erreicht dann rechnerisch 370 °C bis weit über 500 °C, das Gehäuse je nach Einbau 130 bis über 400 °C. Hat Q40 einen Schluss vom Gate zum Drain, setzt er selbst 24 bis 34 W auf der Platine um und überhitzt lange vor dem Fühler an der Bank.

**Nachweis:** Die Bankleistung folgt aus 4,1 Ω: 430 W bei 42 V und 316 W bei 36 V gegen 200 W Nennleistung. Die Abschaltzeiten kommen aus einem Wärmemodell der Widerstände RH100 mit 25 bis 60 °C Luft und 4 bis 12 W/(m²·K). Ohne Versorgung sind die Ausgänge des LM339B laut Hersteller hochohmig; R307, R310 und R316 ziehen dann alle Freigaben hoch. Ohne Masse liegt der Low-Pegel bei 3,0 bis 3,4 V, das ist mehr als die Einschaltschwelle des Treibers U33 von höchstens 2,4 V; er bleibt also eingeschaltet. monitor.c Z. 86 bis 89 macht aus J15 nur eine Warnung. Der Messfehler von IMON beträgt ±4,8 bis ±6 A, der INA228 misst denselben Strom mit wenigen Prozent Fehler.

**Empfehlung:** Vor der ersten Bestromung mit angeschlossener Bank in der Firmware: (1) Stromprobe vor der Freigabemeldung: den Akkustrom am INA228 vor dem Einschalten des Motion-Gates und rund 100 ms nach „Chopper bereit“ messen, solange die Antriebe stehen. Mehr als 5 A Unterschied heißt Bank dauernd ein; dann nicht freigeben und den Fehler mit Quittung speichern. Die Bank zieht 7,3 A bei 30 V bis 10,2 A bei 42 V; der Motion-Strom über IMON taugt dafür mit ±5,5 A Fehler (über Temperatur bis ±8 A) nicht. (2) CHOP_ACTIVE_N länger als 1 s low, während der INA228 mehr als 5 A Entladestrom misst, führt zum geplanten Stopp mit Quittung. (3) Den Fühler J15 mit eigenem B-Wert 3977 K auswerten; der gemeinsame Parameter ntc_beta_k (3380 K) bleibt für TH20 und TH21. Ab angezeigten 75 °C geplanter Stopp mit Quittung (Fehler rund ±4 K, also noch unter der Hardware-Schwelle von 82 bis 86 °C); ein ungültiger oder unplausibel heißer Wert sperrt die Freigabe. Für diese Sperre den Satz in pmu-can-interface.md Z. 176 ändern, dass ein fehlender Fühler J15 kein Fehler ist. Fällt der Fühler erst im Betrieb aus, darf daraus kein Sofort-Stopp werden, sonst fallen die Arme. Montage: J14 und J15 an verschiedene Widerstände setzen, nah am Gehäuse, elektrisch isoliert. In T5 den Dauerlastfall mit begrenzter Quelle nachweisen. Rev B: Temperaturschutz der Bank unabhängig von U32, zum Beispiel mit einem Thermoschalter am Widerstand. Die Prüfungen (1) und (3) erkennen auch zwei Wege an Q40 vorbei: eine Schraube an H9 [K-078] und die Bank an J7 oder J8 [K-067]. Prüfung (2) erkennt auch einen um rund 2 % falschen Teilerwiderstand R302 oder R304 [K-051], mit dem der Chopper bei vollem Akku nach der ersten Bremsung nicht mehr abschaltet.

**Klärung:** Ein fehlender oder unplausibler Fühler J15 sperrt nur vor der Freigabe; im Betrieb folgt ein geplanter Stopp [K-067]. Zu messen sind der Wärmeweg der Bank im wirklichen Aufbau und der Ruhestrom der Antriebe als Abstand zur 5-A-Grenze.

**Quellen:** Vishay, RH/NH, Dok. 30201 (02-Sep-2026), S. 1, 3, 4 und 5; TI, LM339B, SLCS006Z, S. 4 und 7; TI, SNOAA35F, S. 25; TI, UCC27511, SLUSAW9F, S. 9; firmware/pmu-esp32/components/pmu_core/src/monitor.c, Zeilen 86 bis 89

**Nachweisdateien:** `rechnungen/B10X_bank_ntc.txt`, `rechnungen/ZV5_u32_masse.txt`, `rechnungen/W21_f03_masse_offen.txt`

## 6. Prüfpunkte

Von 132 Prüfpunkten sind 10 bestanden und 122 haben mindestens einen Befund. Die Zahl wirkt schlechter, als sie ist: Schon ein einziger niedriger Befund oder Hinweis macht einen Prüfpunkt zu „befund“. Ergebnis und Nachweis je Prüfpunkt stehen in [PRUEFPUNKTE.md](PRUEFPUNKTE.md).

## 7. Wiederholte Werkzeugprüfungen

Alle Läufe fanden an einer Kopie statt. Die Ausgaben liegen in `nachweise/laeufe/`.

| Lauf | Ergebnis | Erwartung | Übereinstimmung |
|---|---|---|---|
| PCB-Hash | `3082e9aa…b952` | `3082e9aa…b952` | ja |
| `a3_pruefen.py` | ERC 0, DRC 0, offen 0, Parität 0, Rückgabewert 0 | alle 0 | ja |
| `a3_gerber_gegenpruefung.py` | 0 Abweichungen auf allen Lagen | 0 Abweichungen | ja |
| `a3_engstellen.py` | 182 Stellen, 0 Brücken zwischen großen Flächen, 68 Pads an schmalem Kupfer | wie `engstellen_a3.json` | ja, Dateien gleich |
| `a3_stromverteilung.py` | 4,693 W bei 50 A | 4,69 W bei 50 A | ja |
| `a3_erwaermung.py` | Selbsttest bestanden, Ergebnis gleich | wie `erwaermung_a3.json` | ja, Dateien gleich |
| eigener Abgleich Netzliste gegen Platine | 0 Abweichungen bei 458 Teilen | – | – |

ERC und DRC sind die automatischen Regelprüfungen für Schaltplan und Platine. Sie finden nicht alles: Keines dieser Werkzeuge meldet die fehlende Masseanbindung der Schutzdiode D2 [K-004].

## 8. Eigene Rechnungen und Nachweise

| Ort | Inhalt |
|---|---|
| [nachweise/nachweise.md](nachweise/nachweise.md) | Mindestnachweise für die zehn Bereiche, für die das Prüfkonzept sie verlangt (B01 bis B08, B10, B14) |
| [nachweise/leistungsteil.md](nachweise/leistungsteil.md) | Vergleich zweier unabhängiger Rechnungen zur Abhilfe im Leistungsteil, Probe an einer Kopie der Platine |
| [nachweise/gesperrte_anforderungen.md](nachweise/gesperrte_anforderungen.md) | Abgleich mit den 27 gesperrten Anforderungen |
| [nachweise/annahmen.md](nachweise/annahmen.md) | alle angenommenen Werte mit Quelle und Rechenweg |
| [rechnungen/](rechnungen/README.md) | Skripte und Ausgaben |
| [quellen.md](quellen.md) | benutzte Datenblätter und Unterlagen mit Fassung |

Weicht `leistungsteil.md` von der Maßnahmenliste ab, gilt [MASSNAHMEN.md](MASSNAHMEN.md).

## 9. Fragen an den Projektinhaber

Die Fragen betreffen Tatsachen, die der Prüfung fehlen. Bis zur Antwort gilt die Annahme in [FRAGEN.md](FRAGEN.md); dort stehen auch die Fragen an Hersteller und Fertiger. Messungen und fertige Anfragetexte enthält [KLAERUNGSPLAN.md](KLAERUNGSPLAN.md).

| Kennung | Bereich | Frage | Antwort | Folge für die Prüfung |
|---|---|---|---|---|
| FK-01 | B06 | Was steht auf dem mitgelieferten Akkukabel und seiner Sicherung (Hersteller, Typ, Strom, zulässige Gleichspannung, Schaltvermögen)? Hat das Kabel schon einen verpolsicheren Stecker? | offen | Bei passender Spannung und ausreichendem Schaltvermögen kann die Sicherung bleiben, sonst ist sie zu ersetzen. Mit verpolsicherem Stecker entfällt der zusätzliche Stecker. Die Kennlinie entscheidet mit, ob Kupfer und Vias an D1 vor der Sicherung schmelzen. |
| FK-02 | B08 | Wie verlaufen Akku- und Ladeleitung im Roboter, und wo sitzen Ladebuchse und Ladestromsensor? Bitte Längen, Querschnitte und Leitungen im selben Strang angeben. | offen | Getrennte Führung macht einen Schluss zwischen Akku- oder Ladeplus und einer geschalteten Plusleitung unwahrscheinlich. Die Lage des Sensors entscheidet, ob die Fahrsperre auch während des Ladens fehlen kann. |
| FK-03 | B10 | Wie lang ist die Leitung zur Bremswiderstandsbank, welchen Querschnitt und welche Isolierung hat sie, und wo sind die Fühler an J14 und J15 befestigt? Verlaufen Fühler- und Bankleitung getrennt? | offen | Länge und Querschnitt bestimmen, ob die Leitung ohne Sicherung geschützt ist. Die Lage der Fühler bestimmt, wie spät die Temperaturabschaltung kommt. |
| FK-04 | B09 | Welcher Wandler versorgt den Rechner (Typ, Datenblatt)? Bekannt sein müssen Eingangskapazität, Eingangsdrossel, Einschaltschwelle, größte Eingangsspannung, galvanische Trennung und Überspannungsschutz am Ausgang. | offen | Die Werte entscheiden über Anlauf von U3, Stoßstrom beim Stecken, Rückstrom bei einem Kurzschluss an einer Armklemme und darüber, ob der Rechner kurze Pausen übersteht. |
| FK-05 | B09 | Welcher Wandler versorgt den Lift (Typ, Datenblatt, Eingangsstrom, Trennung, Überspannungsschutz)? | offen | Davon hängen der Leitungsschutz an J8, der Hochlaufstrom am Motion-Bus und das Risiko ab, dass 42 V an den 24-V-Hubantrieben liegen. |
| FK-06 | B10 | Welche Massen, Geschwindigkeiten und Hubhöhen haben Arme, Fahrwerk und Lift, und welche Ströme sind schon gemessen (Mittel, Spitze, Halten, Bremsen)? Gibt es einen Vertrag, der die Rückspeisung auf 8,6 A begrenzt? | offen | Bremsen alle zwölf Gelenke zugleich, sind 17,6 bis 20,6 A möglich; dafür reicht die Bremsbank nicht sicher. Die Haltewerte bestimmen die Grenze der Ruhestromprüfung. |
| FK-07 | B20 | Welche Untersetzung und welchen Arbeitsbereich haben die Armgelenke 2 und 3? In welchem Protokoll und mit welchen Kennungen laufen die Gelenke, und welche Grenzen sind in ihnen gespeichert? | offen | Ohne zusätzliche Untersetzung oder mit kleinem Arbeitsbereich entfällt der Verdacht der mehrdeutigen Stellung. Andere Protokolle treffen die Kennungen der PMU. |
| FK-08 | B20 | Gibt es Bewegungssteuerung, Gelenksteuerung, Ablaufverwaltung und die genannten Verträge über Sicherheit und Aufträge schon? Wenn ja: Verwerfen die Programme Aufträge nach einem Stopp, richten sie die Antriebe neu ein, begrenzen sie den Akkustrom und werten sie CAN_TIMEOUT aus? | offen | Ist ein Schutz schon eingebaut, entfallen Teile dieser Befunde. Fehlt er, ist er vor den ersten Versuchen mit Antrieben nötig. |
| FK-09 | B08 | Welche Taster sind für J22 (Stopp) und J20 (Einschalten) vorgesehen, mit welcher Leitung, Länge, Schutzart und Verlegung? Ist ein Funk-Not-Halt gewählt, und gibt es dazu ein Datenblatt? | offen | Prellzeit, Leitungsführung und Nässe entscheiden, ob die Arme ungewollt fallen oder der Stopp unbemerkt überbrückt wird. |
| FK-10 | B12 | Wie ist der CAN-Bus verlegt: Länge, Leitungstyp, Lage der PMU im Strang, Ende der Ader CAN_GND an den Armen, Auflage des Schirms? | offen | Endet CAN_GND an den Armen offen, tritt der gefährliche Ausgleichsstrom nicht ein. Die Lage der PMU bestimmt, wo die zwei Abschlüsse sitzen müssen. |
| FK-11 | B18 | Wie lang sind die Kabel an J3 bis J6 und J8, wie verlaufen sie über Gelenke und Lift, und in welche Richtung gehen die Kabel an J1 bis J6 von der Platine ab? | offen | Länge und Führung bestimmen die Spannungsspitzen beim Abschalten. Die Richtung bestimmt Schraubseite, Form der Kabelschuhe und die Lage des Pfeils an J2. |
| FK-12 | B14 | Wie sieht der Einbauraum aus: Innenmaße, Lage von Rechner, Wandlern, Bremsbank und Akku, Öffnungen, Lüfter, Feuchte? | offen | Der Einbau entscheidet, ob 45 A normal und 50 A dauernd möglich sind, wie warm der Akku wird und ob eine Abdeckung die Kühlung verhindert. |
| FK-13 | B18 | Welche Träger, Schrauben, Scheiben und Abstandshalter sind vorhanden oder ausgewählt (Werkstoff, Maße)? Wie sind Rechner und Wandler am Metallgestell befestigt, und hat ihr Minus Verbindung zum Gestell? | offen | Bei isolierendem Träger und passenden Scheiben entfallen mehrere Kurzschlusswege. Ist das Gestell mit Minus verbunden, wird ein Schluss über den Träger sofort zum Kurzschluss. |
| FK-14 | B11 | Welches Ladegerät liegt bei (Ausgangsspannung, Strom, Stecker, Belegung), welches ist für die Station vorhanden, und welcher Ladestromsensor ist beschafft (Typ, Plus- oder Minusleitung)? | offen | Der XLR-Stecker passt auch zu Geräten mit 54,6 V. Der Sensortyp bestimmt Nullpunkt, Messbereich und Ersatzbeschaltung am Prüfstand. |
| FK-15 | B09 | Welche LED-Leiste ist vorgesehen (Typ, Zahl der LED, Strom je LED, eingebaute Kondensatoren, Kabellänge)? | offen | Danach richten sich der Strombegrenzer, der sichere Anlauf von U4 und das Bild bei offener Datenleitung. |
| FK-16 | B07 | Welche Leistung zieht der Rechner beim Hochlauf und unter Last, wie lange dauert das Herunterfahren, und was ist im BIOS für Spannungswiederkehr und Ruhezustand eingestellt? Bitte die drei systemd-Vorlagen beilegen. | offen | Bleibt die Spitze deutlich unter 65 W, genügt die heutige Grenze von U3. Die Dauer bestimmt die Fristen beim Ausschalten. |
| FK-17 | B12 | Welche USB-Adapter für CAN und RS485 werden benutzt, und haben die beiden RS485-Adapter eigene Seriennummern? | offen | Ohne Seriennummer können Fahrantrieb und Lift vertauscht werden. Das Verhalten des CAN-Adapters bestimmt, wie schnell das Lebenszeichen ausfällt. |
| FK-18 | B08 | Haben Lift und Fahrwerk eine Handlösung, welches Gewinde hat der Lift, und wie schwer sind Lift, Arme und Fahrwerk? | offen | Mit einer erreichbaren Handlösung lässt sich eine eingeklemmte Person auch nach dem Not-Halt befreien. |
| FK-19 | B19 | Welche Prüfmittel stehen bereit: Oszilloskop ab 200 MHz mit Differenztastkopf, Stromsonde ab 20 MHz, erdfreie Netzteile, elektronische Last, Wärmebildkamera? | offen | Fehlen Differenztastkopf und Stromsonde, bleiben die Versuche an den Bausteinen offen. Dann zählen nur die Antworten der Hersteller. |
| FK-20 | B15 | Wer presst die Klemmen ein und mit welchem Werkzeug, wer montiert, und wie oft werden J1 und J2 gelöst? Sind J21 und J23 im fertigen Roboter von außen erreichbar oder dauernd belegt? | offen | Häufiges Lösen spricht für einen Verpolschutz. Dauernd belegte Service-Stecker brauchen einen Schutz gegen Entladung und kürzere Leitungen. |
| FK-21 | B17 | Welche Bestände zeigen DigiKey, Mouser, Farnell und Arrow heute für C3, C312, C313, U51, PSMN1R0-100ASE, TPS3839G18DBZR, LTC6993IS6-2 und C202 mit weicher Anschlussmetallisierung? Die Abfrage geht nur von Hand. | offen | Vorhandener Bestand löst den Engpass. Sonst sind Ersatzteile zu prüfen, und einzelne Abhilfen sind so nicht umsetzbar. |
| FK-22 | B20 | Meinte Ihre Bestätigung der Parametergrenzen vom 2026-12-18 auch die weiten Bereiche der Abgleichwerte? | offen | Waren die Abgleichwerte nicht gemeint, ist die Verengung nur eine Berichtigung. Sonst ändert sie eine Entscheidung. |

## 10. Grenzen dieser Prüfung

**Nichts ist gemessen.** Es gab weder eine Platine noch andere Hardware. Alle Aussagen beruhen auf Unterlagen, Rechnungen und Simulationen.

**Annahmen an Stelle fehlender Daten.** Drei Werte bedeuten kleinster / typischer / größter Wert.

| Größe | Angenommen |
|---|---|
| Akkuspannung ohne Last | 27,5 / 37 / 42 V |
| Innenwiderstand von Akku, BMS, Sicherung und Kabel, Mikrosekunden | 23,9 / 40,8 / 147,9 mΩ |
| dasselbe, Millisekunden | 25,4 / 45,6 / 363,9 mΩ |
| Induktivität dieser Strecke | 0,56 / 0,955 / 2,221 µH |
| BMS | Widerstand 1,5 / 4 / 10 mΩ; Abschaltkennlinie unbekannt |
| Akkusicherung | 60 A, Typ unbekannt; Widerstand mit Halter 0,75 / 1 / 1,6 mΩ |
| Akkukabel | 2 × 0,6 m, 6 mm² |
| PC-Wandler, Eingangskapazität | 100 / 470 / 1000 µF, Typ unbekannt |
| 5-V-Wandler, Eingangskapazität | 544 / 680 / 816 µF |
| Lift-Wandler, Eingangskapazität | 404 / 410 / 416 µF |
| Antriebe, gesamte Kapazität am Motion-Bus | 2508 / 4330,8 / 6670 µF |
| Luft im Gehäuse nahe der Platine | 25 / 40 / 60 °C |

Bei welchem Wert ein Befund anders ausfiele, steht in `daten/kippwerte.csv`.

**Datenblätter.** Einige Fassungen stammen von Distributoren (Händlern) und nicht vom Hersteller selbst. Dazu gehört das Datenblatt der Transistoren Q7 bis Q10. Die Herkunft steht in [quellen.md](quellen.md). An mehreren Stellen widersprechen sich Datenblätter oder lassen Zeiten offen; dort ist mit beiden Lesarten gerechnet, oder die gewählte Annahme ist genannt.

**Was auf Wunsch des Auftraggebers entfiel.** Am 22. Dezember bat er, sparsam fertigzustellen. Deshalb entfielen:

- der größte Teil der sechsten Suchrunde,
- das zweite Gegenlesen jedes einzelnen Befundtextes; dafür gibt es eine [Schlusskontrolle](nachweise/schlusskontrolle.md),
- die Erprobung der Firmware-Änderungen an einer Kopie der Firmware.

**Firmware-Vorschläge sind nicht erprobt.** Das betrifft auch die Lösungen für [K-008] und [K-009]. Sie brauchen Tests am Rechner und danach am Prüfstand.

**Unabhängigkeit.** Die Prüfung ist kein Ersatz für eine Fachperson außerhalb des Projekts. Entwurf und Prüfung können dieselben blinden Flecken haben. Die Abweichungen von den Zugriffsregeln nennt das [LAUFPROTOKOLL.md](LAUFPROTOKOLL.md), Abschnitt 5.

**Geschätzte Lücken.** In einem Kontrollversuch mit 20 eingebauten Fehlern trafen vier Prüfer in 78 von 80 Einzelversuchen. Das ist eine obere Grenze, denn die Prüfer kannten die Zahl der Fehler. Von den echten mittleren und hohen Mängeln, die zu seinem Auftrag passten, fand ein einzelner Prüfer dagegen nur rund jeden zehnten. Deshalb liefen viele verschiedene Prüfgänge. Rechnerisch sind noch rund 4 bis 29 Punkte ab Stufe M offen. Diese Schätzung ist eher zu niedrig. Einzelheiten: [nachweise/wirksamkeit.md](nachweise/wirksamkeit.md).

**„In Ordnung“ ist weniger verlässlich als ein Befund.** 530 solche Aussagen wurden noch einmal angegriffen. 416 hielten, 91 gelten nur mit Einschränkung, 15 hielten nicht, 8 ließen sich nicht nachprüfen. Rund 190 weitere wurden nicht noch einmal angegriffen. Stützt sich eine Freigabe auf „in Ordnung“, sollte diese Aussage vorher ein zweites Mal geprüft werden.

## 11. Bestätigung

Prüfweg K: Modellbezeichnung im Gespräch mit dem Projektinhaber genannt. Lauf vom 21. Dezember 2026 bis 23. Dezember 2026. Werkzeugversionen siehe Abschnitt 1. Keine Datei im Prüfpaket verändert (Hashes nach dem Lauf erneut gegen `MANIFEST.json` geprüft: ja). `befunde_pruefen.py pruefen` ohne Fehler: ja. Dieser Bericht ist keine Freigabe.

[K-001]: befunde/B04.md#k-001
[K-002]: befunde/B07.md#k-002
[K-003]: befunde/B16.md#k-003
[K-004]: befunde/B16.md#k-004
[K-005]: befunde/B16.md#k-005
[K-006]: befunde/B17.md#k-006
[K-007]: befunde/B02.md#k-007
[K-008]: befunde/B05.md#k-008
[K-009]: befunde/B10.md#k-009
[K-010]: befunde/B03.md#k-010
[K-011]: befunde/B03.md#k-011
[K-012]: befunde/B03.md#k-012
[K-013]: befunde/B03.md#k-013
[K-014]: befunde/B03.md#k-014
[K-015]: befunde/B04.md#k-015
[K-016]: befunde/B04.md#k-016
[K-017]: befunde/B04.md#k-017
[K-018]: befunde/B05.md#k-018
[K-019]: befunde/B08.md#k-019
[K-020]: befunde/B08.md#k-020
[K-021]: befunde/B08.md#k-021
[K-022]: befunde/B09.md#k-022
[K-023]: befunde/B09.md#k-023
[K-024]: befunde/B09.md#k-024
[K-025]: befunde/B09.md#k-025
[K-026]: befunde/B10.md#k-026
[K-027]: befunde/B10.md#k-027
[K-028]: befunde/B11.md#k-028
[K-029]: befunde/B11.md#k-029
[K-030]: befunde/B12.md#k-030
[K-031]: befunde/B14.md#k-031
[K-032]: befunde/B15.md#k-032
[K-033]: befunde/B15.md#k-033
[K-034]: befunde/B15.md#k-034
[K-035]: befunde/B16.md#k-035
[K-036]: befunde/B16.md#k-036
[K-037]: befunde/B17.md#k-037
[K-038]: befunde/B17.md#k-038
[K-039]: befunde/B17.md#k-039
[K-040]: befunde/B17.md#k-040
[K-041]: befunde/B17.md#k-041
[K-042]: befunde/B17.md#k-042
[K-043]: befunde/B17.md#k-043
[K-044]: befunde/B17.md#k-044
[K-045]: befunde/B17.md#k-045
[K-046]: befunde/B17.md#k-046
[K-047]: befunde/B19.md#k-047
[K-048]: befunde/B02.md#k-048
[K-049]: befunde/B03.md#k-049
[K-050]: befunde/B03.md#k-050
[K-051]: befunde/B03.md#k-051
[K-052]: befunde/B04.md#k-052
[K-053]: befunde/B04.md#k-053
[K-054]: befunde/B05.md#k-054
[K-055]: befunde/B05.md#k-055
[K-056]: befunde/B05.md#k-056
[K-057]: befunde/B06.md#k-057
[K-058]: befunde/B06.md#k-058
[K-059]: befunde/B06.md#k-059
[K-060]: befunde/B07.md#k-060
[K-061]: befunde/B08.md#k-061
[K-062]: befunde/B08.md#k-062
[K-063]: befunde/B09.md#k-063
[K-064]: befunde/B09.md#k-064
[K-065]: befunde/B09.md#k-065
[K-066]: befunde/B09.md#k-066
[K-067]: befunde/B09.md#k-067
[K-068]: befunde/B09.md#k-068
[K-069]: befunde/B10.md#k-069
[K-070]: befunde/B11.md#k-070
[K-071]: befunde/B13.md#k-071
[K-072]: befunde/B15.md#k-072
[K-073]: befunde/B15.md#k-073
[K-074]: befunde/B15.md#k-074
[K-075]: befunde/B18.md#k-075
[K-076]: befunde/B18.md#k-076
[K-077]: befunde/B18.md#k-077
[K-078]: befunde/B18.md#k-078
[K-079]: befunde/B19.md#k-079
[K-080]: befunde/B19.md#k-080
[K-081]: befunde/B19.md#k-081
[K-082]: befunde/B19.md#k-082
[K-083]: befunde/B19.md#k-083
[K-084]: befunde/B19.md#k-084
[K-085]: befunde/B19.md#k-085
[K-086]: befunde/B04.md#k-086
[K-087]: befunde/B04.md#k-087
[K-088]: befunde/B04.md#k-088
[K-089]: befunde/B04.md#k-089
[K-090]: befunde/B05.md#k-090
[K-091]: befunde/B05.md#k-091
[K-092]: befunde/B05.md#k-092
[K-093]: befunde/B05.md#k-093
[K-094]: befunde/B06.md#k-094
[K-095]: befunde/B06.md#k-095
[K-096]: befunde/B06.md#k-096
[K-097]: befunde/B06.md#k-097
[K-098]: befunde/B06.md#k-098
[K-099]: befunde/B06.md#k-099
[K-100]: befunde/B06.md#k-100
[K-101]: befunde/B07.md#k-101
[K-102]: befunde/B07.md#k-102
[K-103]: befunde/B07.md#k-103
[K-104]: befunde/B08.md#k-104
[K-105]: befunde/B08.md#k-105
[K-106]: befunde/B08.md#k-106
[K-107]: befunde/B08.md#k-107
[K-108]: befunde/B08.md#k-108
[K-109]: befunde/B08.md#k-109
[K-110]: befunde/B08.md#k-110
[K-111]: befunde/B08.md#k-111
[K-112]: befunde/B08.md#k-112
[K-113]: befunde/B08.md#k-113
[K-114]: befunde/B08.md#k-114
[K-115]: befunde/B08.md#k-115
[K-116]: befunde/B08.md#k-116
[K-117]: befunde/B08.md#k-117
[K-118]: befunde/B09.md#k-118
[K-119]: befunde/B09.md#k-119
[K-120]: befunde/B10.md#k-120
[K-121]: befunde/B10.md#k-121
[K-122]: befunde/B10.md#k-122
[K-123]: befunde/B10.md#k-123
[K-124]: befunde/B10.md#k-124
[K-125]: befunde/B10.md#k-125
[K-126]: befunde/B10.md#k-126
[K-127]: befunde/B10.md#k-127
[K-128]: befunde/B11.md#k-128
[K-129]: befunde/B11.md#k-129
[K-130]: befunde/B11.md#k-130
[K-131]: befunde/B12.md#k-131
[K-132]: befunde/B12.md#k-132
[K-133]: befunde/B13.md#k-133
[K-134]: befunde/B14.md#k-134
[K-135]: befunde/B14.md#k-135
[K-136]: befunde/B14.md#k-136
[K-137]: befunde/B18.md#k-137
[K-138]: befunde/B19.md#k-138
[K-139]: befunde/B19.md#k-139
[K-140]: befunde/B19.md#k-140
[K-141]: befunde/B20.md#k-141
[K-142]: befunde/B20.md#k-142
[K-143]: befunde/B20.md#k-143
[K-144]: befunde/B20.md#k-144
[K-145]: befunde/B20.md#k-145
[K-146]: befunde/B20.md#k-146
[K-147]: befunde/B20.md#k-147
[K-148]: befunde/B20.md#k-148
[K-149]: befunde/B20.md#k-149
[K-150]: befunde/B20.md#k-150
[K-151]: befunde/B20.md#k-151
[K-152]: befunde/B20.md#k-152
[K-153]: befunde/B20.md#k-153
[K-154]: befunde/B20.md#k-154
[K-155]: befunde/B20.md#k-155
[K-156]: befunde/B20.md#k-156
[K-157]: befunde/B20.md#k-157
[K-158]: befunde/B09.md#k-158
[K-159]: befunde/B11.md#k-159
[K-160]: befunde/B11.md#k-160
[K-161]: befunde/B11.md#k-161
[K-162]: befunde/B14.md#k-162
[K-172]: befunde/B12.md#k-172
[K-175]: befunde/B13.md#k-175
[K-179]: befunde/B17.md#k-179
[K-182]: befunde/B17.md#k-182
[K-186]: befunde/B17.md#k-186
[K-195]: befunde/B07.md#k-195
