# Schlusskontrolle des Berichts

Stand 23. Dezember 2026. Der Prüfer dieser Kontrolle hat den Bericht nicht geschrieben. Auch er ist ein Lauf desselben KI-Agenten. Schweregrade und Urteil wurden nicht geändert.

## Ergebnis

Das Urteil „bestellfähig nach Behebung“ ist nach Abschnitt 1.2 des Prüfkonzepts begründet. Gefunden wurden mehrere Fehler, die beim Umsetzen oder Messen geschadet hätten. Sie sind berichtigt. Offen bleiben die Bedenken am Ende.

## Was geprüft wurde

| Teil | Umfang |
|---|---|
| Vollständig gelesen | Bericht ohne die lange Befundtabelle, Maßnahmenliste bis zu den aufgelösten Widersprüchen, README, Laufprotokoll, Wirksamkeit, Leistungsteil, Messplan mit allen 40 Messungen und allen Anfragen |
| Befunde der Stufe H | alle neun im Volltext gegen Kurzfassung, Abschnitt 2 und Maßnahmenliste |
| Primärdaten zu H | siehe nächste Tabelle |
| Kleinstes Paket | alle 17 Zeilen gegen die genannten Befunde; dazu per Skript, ob jeder Befund ab Stufe M mit Zeitpunkt „vor der Bestellung“ im Paket oder in den Entscheidungen 1 bis 7 steht |
| Mittlere Befunde | jeder zehnte, 16 Stück: [K-010], [K-020], [K-030], [K-040], [K-050], [K-060] und zehn weitere bis zur Kennung 160. Titel, Kurzmaßnahme, Zeitpunkt und Empfehlung passen zusammen, bis auf die unten genannten Stellen |
| Messplan | jeder genannte Messpunkt gegen die Netzliste (Testpunkte, C6, C406, C29, C251, C243, R29); Spannung und Strom gegen die Grenzwerte, soweit sie in Befund oder Stückliste stehen |
| Anzahlen | 326 Befunde, Schwere, Sicherheit, 132 Prüfpunkte, 45 Fragen: stimmen mit den Datendateien überein |
| Form | Verweise, Links, Tabellenspalten, Pfade, Platzhalter und Modellbezeichnungen per Skript; `befunde_pruefen.py` ohne Fehler |

**An Primärdaten nachgesehen oder nachgerechnet**

| Befund | Zahl | Ergebnis |
|---|---|---|
| [K-001] | Rückstromschwelle von U1 −5 / −10,5 / −16 mV; 10,5 mV geteilt durch 0,39 mΩ | Datenblatt stimmt; rund 27 A stimmt |
| [K-002] | U17 sperrt bei 2,857 bis 2,974 V, Freigabe nach 120 bis 350 ms; U16 verliert den Zustand bei 2,2 bis 2,5 V; Ersatztyp 1,628 bis 1,695 V | Datenblätter stimmen |
| [K-003] | U1 verträgt −1 V, U11 −0,3 V; kein Kondensator an MAIN_COMMON | Datenblätter und Netzliste stimmen |
| [K-004] | Bahn auf In1 33,2 mm lang, 0,2 mm breit | Platinendatei: 33,22 mm; 82 mΩ nachgerechnet |
| [K-005] | SRC von U2 höchstens −30 V; R7 = 10 Ω, R400 = 1 kΩ | Datenblatt und Netzliste stimmen |
| [K-006] | Klemme mindestens 1,6 mm; Bestelltext nur „1.6 mm“ | Datenblatt und Bestelltext stimmen |
| [K-007] | 15-A-Sicherung in der externen Stückliste; TOP-005 gesperrt | beide Dateien stimmen; CHOP-001 ist dort nur vorläufig, nicht gesperrt |
| [K-008] | R34 = 180 kΩ, C400 = 47 nF, C251 = 100 nF | Netzliste stimmt; die Temperaturen sind nicht neu gerechnet |
| [K-009] | 430 W bei 42 V, 316 W bei 36 V an 4,1 Ω | nachgerechnet, stimmt |

Die Simulationen und die Häufigkeiten in Prozent wurden nicht wiederholt.

## Was berichtigt wurde

| Stelle | vorher | nachher |
|---|---|---|
| Maßnahmenliste, P1, Elko am Systembus | Die Koordinaten enthielten Tabellentrenner. Dadurch verrutschten Wert, Befund und Nachweis, und die Zeile las sich wie zwei Elkos | Plus bei (99,5 / 103,95), Minus bei (94,5 / 103,95), Widerstand bei (100,15 / 93,45) |
| Maßnahmenliste, P8, Träger und Gestell | gleicher Fehler bei der Stütze | (268 / 252) |
| Maßnahmenliste, P1, C251 | im kleinsten Paket unter P1 genannt, in der Tabelle P1 aber nicht enthalten | dort ergänzt: 33 nF statt 100 nF |
| Maßnahmenliste, kleinstes Paket, Zeile 12 | Beschriftung der Stecker [K-046] fehlte, obwohl sie vor die Bestellung gehört und Entscheidung 1 den Aufdruck nennt | aufgenommen; der Hinweis auf die Lücke im Bericht ist entfallen |
| Maßnahmenliste, R219 | „R219 = 100 nF“ | „auf den Platz R219 ein Kondensator 100 nF statt 100 kΩ“ |
| Maßnahmenliste, P3, weiche Anschlüsse | C202 fehlte, obwohl [K-060] ihn vor der Bestellung verlangt | ergänzt |
| Messplan, Messung 18 | C3 und C10 „je rund 10 µF“; ein richtiger C3 wäre als falsch erschienen | C3 an TP20 rund 33 µF, C10 an TP24 rund 10 µF |
| Messplan, Messung 17 | R29.1 rund 52 kΩ, gilt nur für die alte Bestückung | rund 13 kΩ mit R29 und R417 = 22 kΩ |
| Messplan, Messung 28 | C406 als Messpunkt der Bootstrap-Spannung | C406 trägt die Freigabespannung von U2 (höchstens rund 1,8 V, Teil für 6,3 V); Bootstrap nur an C29.1 gegen TP9 |
| Messplan, Messung 12 | Haltespannung der Schutzdiode PTVS1 fehlte, obwohl die Maßnahmenliste sie vor der Bestellung verlangt | ergänzt, mit höchstens 55 V und 10 mA an losen Teilen |
| Messplan, Messung 6 | zusätzliche Probe mit 53 V für Kondensatoren an R44 und R54, die nicht kommen | gestrichen, es bleibt bei 51 V |
| Klärungsplan, „Zuerst klären“ | Akkuschleife und PC-Wandler „vor der Bestellung“; die Maßnahmenliste verlangt das nicht | Zeitpunkt berichtigt, Vorbemerkung ergänzt |
| Anfrage an den Leiterplattenfertiger | 35 µm fertiges Innenkupfer; Oberfläche nicht gefragt; Messort der Dicke fehlte | 1 oz innen, fertig mindestens 25 µm; Frage nach chemisch Zinn; Dicke zwischen den äußeren Kupferflächen |
| Frage FK-40 | ohne Oberfläche | chemisch Zinn ab 1 µm ergänzt |
| [K-080], Empfehlung | 52 kΩ und 33 µA, gilt nur für die alte Bestückung | 13 kΩ und 150 µA, alter Wert in Klammern |
| Prüfpunkt B10.6 und Mindestnachweis B10 | Abschaltung über J14 nach 2,6 bis 8,5 min | wie in [K-009]: 1,4 bis 7,4 min bei 42 V, 1,8 bis 12 min bei 36 V. Die alte Spanne galt nur für 25 und 40 °C Luft |
| Bericht, Abschnitt 2, [K-031] | Durchkontaktierungen „schmelzen“ | „können ab rund 450 A schmelzen“, Verdacht |
| Laufprotokoll und Bericht, Zeitraum und Läufe | Ende 22. Dezember; 217 gegen 219 Läufe | Ende 23. Dezember; der Unterschied ist erklärt |

## Trägt das Urteil?

**Dafür:** Kein Befund hat die Schwere K. Alle Pflichtbereiche sind geprüft. Alle neun H-Befunde haben eine Lösung im kleinsten Paket oder verlangen dort eine ausdrückliche Annahme. Jeder mittlere Befund mit Zeitpunkt „vor der Bestellung“ steht jetzt im kleinsten Paket oder in Entscheidung 5.

**Dagegen:** Sechs Änderungen an der Platine und rund 50 Bestückungsplätze liegen nahe an einer neuen Layoutrunde. Bei dieser verlangt das Prüfkonzept „nicht bestellfähig“. Das Urteil hängt deshalb daran, dass die Nachprüfung wirklich stattfindet.

## Bedenken, die bleiben

1. **Abstand zur Schwere K ist nicht begründet.** Abschnitt 6.2 nennt „Brand“ und „Schutzfunktion wirkungslos“ als Merkmale von K. [K-009] (überhitzte Bremswiderstände) und [K-004] (Schutzdiode fast ohne Wirkung) kommen dem nahe. Für H spricht, dass beides einen Einzelfehler oder Kurzschluss voraussetzt und nicht im bestimmungsgemäßen Betrieb entsteht. Der Bericht sagt das nicht. Eine Fachperson sollte es bestätigen.
2. **Mittlere Befunde nach der Bestromung.** Abschnitt 6.2 verlangt, mittlere Befunde vor der Bestromung zu klären. Der Bericht setzt 72 davon erst vor die Antriebe und 5 in den Betrieb. Das ist fachlich vertretbar, weicht aber vom Prüfkonzept ab. Der Projektinhaber sollte es ausdrücklich annehmen.
3. **Filter an der Stoppkette [K-036].** Es ist an keiner Kopie der Platine erprobt und greift in den Not-Halt ein. Es braucht bei der Nachprüfung die größte Sorgfalt.
4. **Haltespannung der Schutzdiode PTVS1 [K-178].** Mit 10 mA zeigt sich ein Rücksprung vielleicht nicht. Der Versuch mit einem Stromimpuls ist nur grob beschrieben; Höhe und Dauer muss eine Fachperson festlegen.
5. **Erklärung zu 217 und 219 Läufen.** Sie folgt aus der Summe der Tabelle, nicht aus einer zweiten Zählung.
6. **Nicht geprüft** wurden die übrigen Befunde der Stufen M, N und I im Volltext, die Rechenskripte selbst und die Lieferbarkeit der Teile.

## Nachträge nach der Schlusskontrolle

Diese Punkte hat die Steuerung der Prüfung danach ergänzt. Schweregrade und Urteil blieben unverändert.

| Bedenken | Was ergänzt wurde |
|---|---|
| 1 | Bericht, Abschnitt 2: Die Gründe der drei Bewerter gegen die Stufe K stehen jetzt dort, auch für [K-009] und [K-004] |
| 2 | Maßnahmenliste, Entscheidung 5, und Bericht, Abschnitt 2: Der Projektinhaber nimmt ausdrücklich an, dass 72 mittlere Befunde erst vor den Antrieben und 5 erst im Betrieb fällig sind |
| 5 | Neu gezählt: 219 Läufe einschließlich Berichtstext und Schlusskontrolle |

[K-001]: ../befunde/B04.md#k-001
[K-002]: ../befunde/B07.md#k-002
[K-003]: ../befunde/B16.md#k-003
[K-004]: ../befunde/B16.md#k-004
[K-005]: ../befunde/B16.md#k-005
[K-006]: ../befunde/B17.md#k-006
[K-007]: ../befunde/B02.md#k-007
[K-008]: ../befunde/B05.md#k-008
[K-009]: ../befunde/B10.md#k-009
[K-010]: ../befunde/B03.md#k-010
[K-020]: ../befunde/B08.md#k-020
[K-030]: ../befunde/B12.md#k-030
[K-031]: ../befunde/B14.md#k-031
[K-036]: ../befunde/B16.md#k-036
[K-040]: ../befunde/B17.md#k-040
[K-046]: ../befunde/B17.md#k-046
[K-050]: ../befunde/B03.md#k-050
[K-060]: ../befunde/B07.md#k-060
[K-080]: ../befunde/B19.md#k-080
[K-178]: ../befunde/B16.md#k-178
