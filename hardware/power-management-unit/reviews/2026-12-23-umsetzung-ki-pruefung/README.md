# Umsetzung der KI-Prüfung der PMU Rev A3

Begonnen am 2026-12-23. Grundlage ist der Prüfbericht unter [`../2026-12-21-externe-pruefung-ki/`](../2026-12-21-externe-pruefung-ki/README.md). Der Bericht ist eine Momentaufnahme und wird nicht mehr geändert; hier steht, was mit den Befunden geschieht.

**Für die prüfende Fachperson (Prüfweg M):** Bitte erst öffnen, wenn der eigene Bericht abgegeben ist.

## Vorgehen (mit dem Projektinhaber vereinbart am 2026-12-23)

1. Die neun hohen Befunde und die zwölf Entscheidungen aus der Maßnahmenliste einzeln besprechen.
2. Danach Platine, Stückliste und Bestelltext in einem Durchgang ändern (Pakete P1 bis P4) und gezielt nachprüfen. An der Platine ändert sich nichts ohne ausdrückliche Zusage.
3. Firmware und Schnittstellen (P5, P6), Prüfstand-Anleitung (P7), Einkaufs- und Montageliste (P8), Unterlagen (P9).
4. Paket P10 sammeln bis zur nächsten Fassung.

Jeder der 326 Befunde steht in [`status.csv`](status.csv) mit einem Stand: offen, entschieden (Entscheidung liegt vor, Umsetzung folgt), umgesetzt (in Platine, Stückliste, Bestelltext, Firmware, Dienst oder Vertrag erledigt und am Rechner geprüft, Nachweis am Prototyp folgt), behoben, angenommen, verschoben oder abgelehnt. Die Spalten „Platine A4“, „Kennung A4“ und „Rest an der Platine“ sagen zusätzlich, was die Platine A4 löst; „umgesetzt“ steht nur, wo die Platine oder der Bestelltext der Hauptteil des Befundes ist. Alle Freigaben bleiben `false`.

Was an Platine, Stückliste und Bestelltext beschlossen ist, steht Zeile für Zeile in [`AENDERUNGEN_PLATINE.md`](AENDERUNGEN_PLATINE.md).

**Zeitplan:** Die Platine wird erst in einigen Monaten bestellt (Angabe des Projektinhabers vom 2026-12-23). Firmware, Unterlagen, Herstellerfragen und die Prüfung durch eine Fachperson können vorher fertig werden.

## Stand 2026-12-23 (Platine A4)

- Schritt 2 ist abgeschlossen: [`rev-a4-layout-280x260/`](../../rev-a4-layout-280x260/README.md) mit Schaltplan, Leiterplatte, Stücklisten und Bestelltexten; alle KiCad-Prüfungen ohne Meldung.
- Vier unabhängige KI-Prüfläufe haben die geänderten Bereiche nachgelesen und jeden der 326 Befunde mit der Platine abgeglichen. Ihre Punkte sind eingearbeitet; die Nacharbeit selbst ist mit Prüfskripten geprüft, nicht noch einmal von neuen Prüfern gelesen.
- 75 Befunde sind umgesetzt, 86 an der Platine ganz und 24 teilweise gelöst (die übrige Arbeit daran steckt in Firmware, Prüfanleitung oder Unterlagen). 33 brauchen für einen Rest die nächste Fassung.

## Stand 2026-12-23 (Firmware und Schnittstellen, P5 und P6)

- 66 der 77 Befunde aus P5 und P6 sind umgesetzt, 7 mit ihrem Restrisiko angenommen: Firmware für A4, Linux-Dienst mit Service-Seite, Ablaufmanager und der neue Vertrag `contracts/ros/motion-control.md`. Geprüft mit 1636 Prüfungen des Kerns, Tests gegen die nachgebildete PMU, ROS-Tests, ESP32-Bau und Emulator. **Auf der Platine ist nichts gelaufen.**
- Entscheidung 10 ist eingebaut: Arme vor dem Sperren ablegen (K-141, K-152, K-129, K-130), Mittelwert des Akkustroms (K-100), fehlendes Signal des Ladestromsensors (K-224).
- Entscheidung 11: höhere Akkustufen (K-094) und Einschaltsperre (K-095) sind eingebaut. Die Bereiche der Einstellungen bleiben; K-155, K-156, K-215 und K-234 sind mit diesem Restrisiko angenommen.
- Entscheidung 12, Teil 1: Die Software darf nach jedem Stopp weiter freigeben; K-104 und K-106 sind mit diesem Restrisiko angenommen. Teil 2 ist eingebaut: Warnblinken vor jeder Freigabe und Sperre nach Stillstand (K-157), gehaltener Taster (K-103); K-102 ist angenommen.
- Alle zwölf Entscheidungen der Maßnahmenliste sind getroffen. Am 2026-12-24 kam C204 = 2,2 µF dazu (A4-26): Bei gehaltenem Taster trennt die Hardware erst nach 8,8 bis 23,3 s, dann liegen die Arme. K-121 folgt nach dem Nachweis des Stopps über J15, K-146 braucht eigene ROS-Nachrichten, K-308 (Sicherheitsvertrag) schreibt der Projektinhaber. K-128 braucht den Abgleich am Prüfstand.
- Dabei geänderte Werte, die der Projektinhaber früher bestätigt hatte: Freigabe frühestens 3 s nach dem Start (vorher 0,5 s; Grund: Versorgung von U2), Hochlauffrist mindestens 0,25 s, Warnung am Bremswiderstand höchstens 70 °C (vorher bis 200 °C, falscher Fühlerkennwert), Frist „Antriebe aus“ 1 s statt 2 s, Speichern der Einstellungen nur bei gesperrten Antrieben. Grenzen des Ladestromsensors folgen dem 47-kΩ-Widerstand in seiner Signalleitung. Alle übrigen Grenzen sind unverändert.
- Am Prüfstand nachzuweisen (P7): Absturz mit offenem Gate, hängende Regelaufgabe, Kurzschlussabbruch, Hochlaufstrom, Stopp über J15, überbrückter Schalter, Öffnen des Hauptschalters.

## Stand 2026-12-24 (Anleitungen, Montage, Unterlagen: P7, P8, P9)

- **Von 326 Befunden sind 267 umgesetzt, 35 auf die nächste Fassung verschoben, 16 mit ihrem Restrisiko angenommen und 8 offen.** Alle neun hohen Befunde sind umgesetzt. „Umgesetzt“ heißt: in Platine, Firmware oder Unterlagen erledigt und am Rechner geprüft. **Der Nachweis an einer gebauten Platine fehlt bei allen.**
- P7: Prüfstand-Anleitung in zwei Teilen mit Messliste und Wartung. Die Abläufe sind mit dem Firmware-Kern am PC durchgespielt. Ein unabhängiger KI-Leser hat sie danach gegen Netzliste, Rechnung und Firmware geprüft und 20 Punkte gefunden, alle eingearbeitet; darunter die Polungsprobe am Akkustecker vor dem ersten Anstecken und das Ablegen der Arme vor jeder Stopp-Probe.
- Beim Durchspielen fielen zwei falsche Meldungen der Firmware nach dem Ausschalten auf; beide sind berichtigt und mit einem Test belegt.
- P8: Montageanleitung mit Kabelplan, Steckerkodierung und Prüfungen nach dem Einbau; externe Stückliste erweitert.
- P9: Gesamtübersicht, Nachtrag zum Prüfkonzept, Anforderungen, Matrix, Annahmen und ältere Unterlagen auf A4 nachgeführt. Die kleinen Abgänge der Platine sind jetzt gerechnet (höchstens 18,2 K, Grenze 20 K).

| Offen | Was fehlt | Fällig |
|---|---|---|
| K-065 | Entscheidung: Strombegrenzung im Kabel des LED-Streifens | vor dem ersten Einschalten |
| K-066 | Entscheidung: Überspannungsschutz hinter den Wandlern für Rechner und Lift | vor dem ersten Einschalten |
| K-013 | `C3`, `C312`, `C313` zuerst beschaffen, sie haben keinen gleichwertigen Ersatz | vor der Bestellung |
| K-178 | drei Fragen an die Hersteller von `U1`, `U2`, `D1` oder Versuche am Muster | vor der Bestellung |
| K-180 | Machbarkeit bei mindestens zwei Fertigern anfragen | vor der Bestellung |
| K-121 | Umbau an `Q41`, erst wenn der Stopp über `J15` am Prüfstand nachgewiesen ist | vor Versuchen mit Antrieben |
| K-146 | Laufnummern der Kennzeichen, brauchen eigene ROS-Nachrichten | vor Versuchen mit Antrieben |
| K-308 | Sicherheitsvertrag der Bewegungssteuerung durch den Projektinhaber | vor Versuchen mit Antrieben |

## Entscheidungen des Projektinhabers

Nummern wie in [`MASSNAHMEN.md`](../2026-12-21-externe-pruefung-ki/MASSNAHMEN.md).

| Nr. | Frage | Entscheidung | Datum | Befunde | Was daraus folgt |
|---|---|---|---|---|---|
| 3 | Darf kurz Strom in den Akku zurückfließen? | **Ja, höchstens 3 Amperesekunden je Bremsvorgang.** | 2026-12-23 | K-001, K-087, K-209 | BAT-003 um diese Ausnahme ergänzen (P9). Firmware meldet Rückstrom ab 0,3 s und stoppt bei Wiederholung geplant (P6). Rückstromsperre vor dem ersten Versuch mit Akku und Antrieben am Prüfstand prüfen und die Rückladung messen (P7). Keine Änderung an der Platine. |
| 2 | Darf der Hauptschalter nach einem Fehler von selbst wieder einschalten? | **Nein. U17 wird TPS3839G18DBZR statt TPS3839K33DBZR.** | 2026-12-23 | K-002, K-172 | Gleiches Gehäuse und gleiche Anschlüsse, kein neues Kupfer. Stückliste, Schaltplan und Bestückungsdaten ändern, Aufdruck PZAI prüfen (P3). Firmware tastet den Fehlereingang IO35 zweimal ab (P3/P5). Am Prototyp Unterbrechungen von 2 bis 50 ms und Überlast prüfen, auch mit gedrücktem Taster (P7). Lieferbarkeit am Bestelltag abfragen. |
| 6 | Welche Mindestdicke und welche Oberfläche bekommt die Platine? | **Dicke 1,60 bis 1,86 mm, Oberfläche chemisch Zinn statt Gold (ENIG).** | 2026-12-23 | K-006, K-037, K-038, K-182 | Bestelltext, Lagenaufbau, Jobdatei und alle Unterlagen gleich ändern (P4). 18 Bohrungen von 0,20 auf 0,30 mm vergrößern (P2). Dicke, Oberfläche und Hülsenkupfer 38 bis 50 µm vom Fertiger schriftlich zusagen lassen. Vor der ersten bestückten Platine an einer unbestückten desselben Loses einpressen (P7/P8). Platine nach Lieferung zügig verarbeiten. |
| 7 | Bleibt die 15-A-Sicherung im Kabel der Bremswiderstände? | **Nein, sie entfällt.** TOP-005 und CHOP-001 bleiben unverändert. | 2026-12-23 | K-007, K-127 | Zeile EXT_RBANK_SICHERUNG aus der externen Stückliste streichen, dafür Bankleitung 2,5 mm², höchstens rund 0,6 m, verdrillt, hitzefest und geschützt, mit Kabelschuhen M6 aufnehmen (P8). Angenommenes Restrisiko: Einen Teilkurzschluss im Bankkabel zwischen rund 17 und 57 A trennt nichts sofort. Keine Änderung an der Platine. |
| 4 | Darf bestellt werden, bevor die Firmware zwei hohe Befunde beherrscht? | **Nicht nötig: Bestellt wird erst in einigen Monaten, die Firmware wird bis dahin nachgezogen.** | 2026-12-23 | K-008, K-009 | Firmware: Abbruch beim Einschalten über 15 A (K-008), Stromprobe und Stopp ab 75 °C für die Bremswiderstände (K-009), beides mit Tests am Rechner vor der Bestellung (P6). C251 wird 33 nF und geht in die Platinenänderung ein. Unabhängig davon kommen Antriebe und Bremswiderstände erst an den Akku, wenn beide Lösungen am Prüfstand an der echten Platine nachgewiesen sind. |
| 1 | Wie viel wird vor der Bestellung an der Platine geändert? | **Gründlich überarbeiten.** Zu den Änderungen aus 1a kommen die vier kleinen Kupfer- und Druckänderungen, die größere Lösung für den Leistungsteil (Stufe 2) und die Verbesserungen am Not-Halt-Kreis. | 2026-12-23 | K-012, K-014, K-017, K-018, K-019, K-022, K-023, K-031, K-034, K-035, K-036, K-040, K-046, K-163, K-166 | Ersetzt die Einschränkung in 1a: Stufe 2 kommt schon in diese Bestellung, weil bis dahin einige Monate bleiben. Neue Layoutrunde als Fassung A4 (Kopie von A3; A3 bleibt als geprüfter Stand unverändert). Teile der Stufe 2 so vorsehen, dass sie zuerst neutral bestückt werden können. Geänderte Bereiche danach erneut prüfen; die Fachperson bekommt die neue Fassung. Punkte aus P10, die ohne Risiko mitgehen, beim Entwurf vorschlagen. |
| 5 | Welche Restrisiken werden für den Prototyp angenommen? | **Angenommen, mit Regeln:** Kurzschluss der Akkuleitung, Kurzschluss direkt auf der Platine, Einschalten auf einen Kurzschluss, Rechner geht bei starkem Kurzschluss mit aus. | 2026-12-23 | K-010, K-015, K-016, K-097 | Regeln in Anleitung und Montageunterlagen (P7, P8): Akkuleitung mechanisch schützen, Plus und Minus getrennt, Klemmen vor jedem Einschalten abdecken; nach einem Kurzschluss auf der Platine nicht wieder anschließen; nach jeder Kurzschlussabschaltung erst messen; Schwellen je Platine messen; Dateisystem des Rechners auf hartes Ausschalten auslegen. Q1 bis Q3 vor der Bestellung noch einmal als PSMN1R0-100ASE abfragen. Angenommen ist auch, dass 77 mittlere Befunde erst vor den Antrieben oder im Betrieb fällig sind. |
| 9 | Bekommen Ladeleitung und Abgänge eigene Sicherungen? | **Nein. „Der Schutz beim Akkuladen wird dann in der Akkuladestation eingebunden. Dazu wird es ein extra Auftrag und Projekt.“** | 2026-12-23 | K-048, K-134, K-289 | Bis dahin keine Ladeleitung am Roboter, Laden am Akku bei ausgeschaltetem Roboter, `charge_sensor_present` = 0. Vorgabe an das Projekt: Sperrdiode und Sicherung am Ladeanschluss des Akkus. TOP-005 und E3 bleiben. |
| 8 | Wie wird der Akku angeschlossen und im Notfall getrennt? | **Kein Trennschalter, kein zusätzlicher Stecker. „Die Akkukabel sind schon verpolungssicher durch ihre Anschlussklemmen. Und im Akku ist ja selbst auch eine Schmelzsicherung, das reicht.“** | 2026-12-23 | K-112, K-113, K-072, K-057, K-198 | Als Trennung gilt der Anschluss am Akku, in Reichweite. J1 und J2 nur einmal montieren, Polung messen. Sicherung im Akku ablesen (BAT-004). Die Messungen am Akku aus K-198 brauchen noch die Zustimmung (P7). |
| 12, Teil 2 | Welche Ergänzungen an LED und Taster? | **Freigabe sichtbar machen, nach 5 Minuten sperren, Taster: Warnung nach 3 s, aus nach 5 s mit geordnet abgelegten Armen.** „Zweiter Druck hält an“ nicht gewählt. | 2026-12-23 | K-157, K-103, K-102, K-060 | Eingebaut als FW-15 und FW-69. C204 = 2,2 µF statt 1 µF (entschieden 2026-12-24, A4-26): Die Hardware trennt erst nach 8,8 bis 23,3 s. |
| 12, Teil 1 | Darf nach dem Stopp durch eine Person nur eine Person wieder freigeben? | **Nein, die Software darf weiter freigeben und quittieren.** | 2026-12-23 | K-104, K-106, K-105 | Beschluss vom 2026-12-19 bestätigt. Restrisiko in ENTSCHEIDUNGEN.md (Nachtrag 2026-12-23). Arbeitsregel „Not-Halt verriegelt lassen oder Akku trennen“ in Anleitung und Service-Seite. |
| 11, Teil 2 | Die einstellbaren Bereiche der Schutz- und Abgleichwerte verengen? | **Nein, die Bereiche bleiben wie am 2026-12-18 bestätigt.** | 2026-12-23 | K-155, K-156, K-215, K-234 (K-128, K-252) | Keine Änderung an Grenzen, Mindestabständen und Abgleichbereichen. Restrisiko in ENTSCHEIDUNGEN.md (Nachtrag 2026-12-23). Gegenprüfung von Hand nach jedem Abgleich in die Prüfstand-Anleitung (P7). |
| 11, Teil 1 | Akkustufen anheben und das Einschalten mit schwachem Akku sperren? | **Ja: 35,0 / 34,5 / 33,0 V, Einschalten erst ab 33,5 V.** Gilt bis zur Messung am echten Akku. | 2026-12-23 | K-094, K-095, K-241 | Eingebaut als Startwerte und FW-16; ergänzt E11 (Nachtrag 2026-12-23), SW-002 und MAIN-003 geändert. Preis: frühere Rückfahrt zur Station, kürzere Laufzeit je Ladung. Entladekurve und Quellwiderstand am echten Akku messen (P7). |
| 10 | Bei leerem Akku, Hitze oder Messausfall sofort sperren oder zuerst die Arme ablegen? | **Zuerst die Arme ablegen, höchstens 10 s.** Kurzschluss, Überstrom, Überspannung, Einbruch, Not-Halt und fehlendes Lebenszeichen sperren weiter sofort. | 2026-12-23 | K-141, K-152, K-129, K-130, K-224, K-100 | Eingebaut in Firmware, Dienst, Ablaufmanager und Verträge; ergänzt E4a (Nachtrag 2026-12-23). Wirkt am Roboter erst, wenn die Bewegungssteuerung die Arme auf Bitte ablegt; bei leerem Akku voll erst mit den höheren Akkustufen (Entscheidung 11). Nachweis ohne Arme am Prüfstand (P7). |
| 1a | Wie werden die Spannungsspitzen beim Abschalten hoher Ströme behoben (Befunde K-003 bis K-005)? | **Gemeinsam mit Stufe 1 des Leistungsteils.** Die größere Lösung (Stufe 2) kommt frühestens in der nächsten Fassung. | 2026-12-23 | K-003, K-004, K-005 | Neu: Elko 220 µF/100 V mit 0,15 Ω in Reihe am Systembus. Werte: R7 bis R10 = 100 Ω, R400 = 4,7 kΩ, C21 und C26 = 1 µF. Kupfer: D2 Pin 2 breit an BATT_N, dünne Bahn entfernen. Nur zusammen umsetzen (P1), danach gezielt nachprüfen. Klemmen J3 bis J6 mit Isolierkappen abdecken. Über die übrigen Platinenänderungen (Rest von Entscheidung 1) wird noch entschieden. |
