# Verdrahtung für die Testzeit ohne PMU

Stand 2027-01-01: geplant, gerechnet und von einem zweiten KI-Prüfer durchgesehen; seine [15 Punkte](berichte/2027-01-01-durchsicht.md) sind eingearbeitet. Eine Fachperson hat noch nicht darauf gesehen. **Nichts davon ist gebaut oder gemessen.**

HomeMY wird lange getestet, bevor die PMU bestellt ist ([Entscheidung](../../../docs/decisions/2026-12-29-pmu-dummy.md)). Bis dahin verteilt ein Kasten mit gewöhnlichen Schützen und Automaten den Strom. Vorgaben des Projektinhabers: zwei Schalter, einer nur für Räder und Lift und der Not-Halt für alles; keine Schmelzsicherungen zum Tauschen.

Der Kasten ist kein geprüftes Sicherheitssystem. Er ist nur für Versuche gedacht, bei denen eine Person mit dem Handtaster danebensteht.

![So schaltet die Verdrahtung](bilder/uebersicht.svg)

## 1. Bedienung

| Taster | Wirkung |
|---|---|
| Hauptschalter `F0` am Akku | Der Rechner startet. Arme, Räder und Lift bleiben ohne Strom |
| „Motoren ein“, grün, am Kasten | eine Sekunde drücken: Die Arme haben Strom, Lampe 1 leuchtet |
| „Räder ein“, grün, am Kasten | danach eine Sekunde drücken: Räder und Lift haben Strom, Lampe 2 leuchtet |
| **„Räder aus“, schwarz, in der Hand** | Räder und Lift verlieren den Strom. Die Arme halten weiter |
| **Not-Halt, rot, am Kasten und in der Hand** | Arme, Räder und Lift verlieren den Strom. Der Rechner läuft weiter |
| Ausschalten | Arme ablegen, Rechner herunterfahren, Not-Halt drücken, dann den Hauptschalter aus. Vor dem nächsten Einschalten fünf Sekunden warten |

Nach „Räder aus“ und nach einem Not-Halt startet nichts von selbst, auch nicht beim Lösen des Tasters. **Erst warten, bis die Lampe ganz dunkel ist, etwa zwei Sekunden.** Dann die grünen Taster drücken und in der Bedienseite neu freigeben. Das Warten ist wichtig: Die Software erkennt den Halt nur daran, dass die Motoren wirklich ohne Strom waren.

**„Räder aus“ ist kein Not-Halt.** Der Taster rastet nicht ein. Drückt jemand „Räder ein“, während Sie ihn halten, bekommen die Räder trotzdem Strom. Bei Gefahr und bei jeder Arbeit an Rädern oder Lift den Not-Halt drücken und gedrückt lassen.

**Automaten im Kasten nur schalten, wenn beide Lampen dunkel sind.** Sonst bekommt das Gerät seinen Strom sofort und ohne Vorladung.

**Welchen Taster drücken?**

- **„Räder aus“**, wenn nur das Fahren oder der Lift falsch ist oder der Rechner abgestürzt ist.
- **Not-Halt**, wenn ein Arm etwas Falsches tut, wenn jemand eingeklemmt ist, wenn es raucht oder wenn Sie unsicher sind. **Gehobene Arme fallen dann.** Niemand hält sich unter einem gehobenen Arm auf.
- Ist jemand eingeklemmt: Not-Halt gedrückt lassen, Arme von Hand wegheben, Lift zurückdrehen. Nie zum Befreien wieder einschalten.

## 2. Was der Kasten nicht kann

| Fall | Was passiert | Was zu tun ist |
|---|---|---|
| Rechner stürzt ab | Die Räder drehen mit der letzten Drehzahl weiter. Die Arme halten (an einzelnen Motoren gemessen, am ganzen Arm noch nicht) | „Räder aus“. Dann die Arme abstützen und den Not-Halt drücken |
| Akku wird leer | Nur die Arme schützen sich selbst, solange ihre Software läuft: Unter 35 V holen sie nichts Neues mehr, unter 33 V [legen sie sich ab](../../../docs/knowledge/arm-integration.md), bisher nur in der Simulation gezeigt. Sonst warnt niemand. Bei rund 28 V geht der Rechner aus, und die Räder drehen weiter. Bei 27,5 V trennt der Akku alles, und ein gehobener Arm fällt | Anzeige im Blick behalten: bei 35 V im Stand aufhören, nie unter 33 V. Legen sich die Arme von selbst ab: aufhören und laden. Geht der Rechner aus, sofort „Räder aus“ |
| Halt während der Fahrt | Die Räder laufen kurz nach, gerechnet höchstens 0,4 Sekunden. Bei 0,2 m/s sind das bis zu 10 cm | Abstand halten |
| Das Schütz der Arme verschweißt | Der Not-Halt nimmt den Armen den Strom nicht. Räder und Lift gehen trotzdem aus | Hauptschalter aus. Die tägliche Probe (Abschnitt 7) findet diesen Fehler |
| Akku ganz voll (über 41 V) | Beim schnellen Absenken und Bremsen fließt Strom in den Akku zurück. Der Bremswiderstand der PMU fehlt | dann keine schweren Lasten schnell absenken |
| Akku wird heiß | Niemand misst mit | höchstens 10 A Dauerstrom; von Hand prüfen, über 50 °C weniger Last, über 60 °C aufhören |
| 5 V und LED-Streifen | gibt es erst mit der PMU | – |

## 3. Einkaufsliste

**Zuerst messen, dann kaufen:** die Kondensatoren am Eingang der beiden Victron-Wandler, mit dem Messgerät, mit dem am 2026-12-06 die Motoren gemessen wurden. Der Wandler ist ausgebaut und seit fünf Minuten ohne Strom; Plus an Plus. Bis 1 mF je Wandler passt alles wie beschrieben. Mehr: melden und noch nichts kaufen. Dann laufen die Räder länger nach, und beim Einschalten kann ein Automat auslösen.

Preise mit Mehrwertsteuer, gesehen am 2027-01-01; „etwa“ heißt geschätzt. Zusammen rund 720 €.

| Nr. | Teil | Typ | Stück | Preis |
|---|---|---|---|---|
| 1 | Schütze `K1`, `K2` | [Albright SW60B, Spule **36 V**](https://www.strom-linie.eu/schalten-im-elektroauto/dc-sch%C3%BCtze-bis-120v/schlie%C3%9Fer-sp-st-no/), dazu Halter für Hutschiene „Variante C“ | 2 | 82 € |
| 2 | Hilfsrelais `KA1`, `KA2` | [Finder 40.52.9.036.0000](https://www.buerklin.com/en/p/finder/industrial-relays/40-52-9-036-0000/34G1839), Spule **36 V DC**, mit Fassung 95.05 | 2 | etwa 30 € |
| 3 | Hauptschalter `F0` | [ABB S201-B40](https://at.rs-online.com/web/p/leitungsschutzschalter/2319666), 2CDS251001R0405 | 1 | 24 € |
| 4 | Automaten `F2`, `F5`, `F8` | Siemens 5SL6106-6 (B6, einpolig) | 3 | etwa 18 € |
| 5 | Automaten `F1`, `F6`, `F7` | Siemens 5SL6110-6 (B10, einpolig) | 3 | etwa 18 € |
| 6 | Automaten `F3`, `F4` | Siemens 5SL6125-6 (B25, einpolig) | 2 | etwa 12 € |
| 7 | Gehäuse für `F0` | [Feuchtraum-Verteiler, 4 Plätze, IP65, mit Klappe](https://www.elektrikshop.de/feuchtraum-verteiler-1-reihig-1x4-te-ip65-ide.html) | 1 | 27 € |
| 8 | Not-Halt `S0` und `S3` | [Eaton M22-PV/KC02/IY](https://www.reichelt.de/de/de/shop/produkt/not-halt_aus-taster_2_nc-152955), 216524. Gebraucht werden daraus die beiden roten Köpfe und drei der vier Kontakte M22-KC01 | 2 | 65 € |
| 9 | Kontakte für `S0` | Eaton M22-K01 (216378) zweimal, [M22-K01SMC10](https://www.eaton.com/sg/en-us/skuPage.121472.html) (121472, selbstüberwachend) einmal, Halter M22-A (216374) einmal | | etwa 40 € |
| 10 | Taster `S1`, `S2` | Eaton M22-D-G zweimal, M22-A zweimal, [M22-K10](https://www.buerklin.com/en/p/eaton/switching-elements/216376/82P0400/) (216376) sechsmal | | etwa 55 € |
| 11 | Handtaster | [Gehäuse Eaton M22-I2](https://www.elektromax24.de/eaton-m22-i2-aufbaugehaeuse-2-einbaustellen), schwarzer Taster M22-D-S, Kontakt [M22-KC01SMC10](https://www.eaton.com/ua/en-gb/skuPage.121473.html) (121473, selbstüberwachend) | je 1 | etwa 45 € |
| 12 | Lampen `H1`, `H2` | LED-Meldeleuchte 22 mm, 24 V AC/DC, weiß | 2 | etwa 8 € |
| 13 | `R1`, `R2`, `R7`, `R8` | [Arcol HS50 4R7 J](https://www.digikey.de/en/products/detail/ohmite/HS50-4R7-J/5307879), 4,7 Ω, 50 W, zweimal; Arcol HS25 220R J, 220 Ω, 25 W, zweimal | 4 | etwa 23 € |
| 14 | Kleinteile | `R5`, `R6`: 1 kΩ, 3 W. `D1`, `D2`: 1N5408. `V1`, `V2`: [5KP43A](https://buerklin.com/en/p/littelfuse/tvs-diodes/5kp43a/74P2720). `V3`, `V4`: P6KE68CA. Dazu einmal 5KP13A für den 12-V-Wandler und das RUEF250 für das Kabel zum L2, falls noch nicht da | je 1 bis 2 | etwa 10 € |
| 15 | Kasten | [Boxexpert 300 × 400 × 170 mm](https://www.voelkner.de/products/3510714/Boxexpert-BXPPABSG300400170-F01-Schaltschrank-300-x-400-x-170-ABS-Lichtgrau-1St..html), Kunststoff, mit Tür und Montageplatte | 1 | etwa 33 € |
| 16 | Minusschiene | [Victron Busbar 150 A, 2 Bolzen und 10 Schrauben, mit Abdeckung](https://www.offgridtec.com/en/victron-busbar-150a-2p-with-10-screws-cover.html) | 1 | etwa 30 € |
| 17 | Klemmen | [WAGO 2002-1401](https://www.zaehlerschrank24.de/wago-durchgangsklemme-2002-1401-4-leiter-2-5mm-grau.html), eine zweipolige Steckbrücke, Abschlussplatten, Endklammern, Hutschiene 35 mm | 20 | etwa 40 € |
| 18 | Anzeige für den Akku | [Victron SmartShunt 300 A IP65](https://www.offgridtec.com/en/victron-smartshunt-ip65-300a-50mv-battery-monitor.html): Spannung, Strom und Ladung auf dem Handy | 1 | 77 € |
| 19 | Kabel und Kleinmaterial | siehe Abschnitt 5. Ringkabelschuhe: M6 für die Schütze, M10 zweimal für den SmartShunt, M4 zehnmal für die Minusschiene. **Isolierkappen für die Bolzen der Schütze**, vollisolierte Flachstecker 6,3 mm, Aderendhülsen, Schutzschlauch, Kabelverschraubungen | | etwa 80 € |

Worauf es beim Kauf ankommt:

- **Automaten nur aus dieser Liste oder mit demselben Nachweis.** Sie sind auch für Gleichspannung zugelassen (Siemens einpolig bis 62,5 V, ABB S201 bis 72 V), und die Stromrichtung ist egal. Gewöhnliche Automaten nur für 230 V Wechselstrom löschen den Lichtbogen bei Gleichstrom nicht sicher. Ausgelöste Automaten schaltet man wieder ein, es gibt nichts zu tauschen.
- **Spulen mit 36 V.** 24 V werden zu heiß, 48 V ziehen bei leerem Akku nicht an.
- **Selbstüberwachende Kontakte (SMC10).** Löst sich der Halter vom roten Kopf, bleiben gewöhnliche Kontakte geschlossen: Der Taster lässt sich drücken, hält aber nichts mehr an. Der selbstüberwachende Kontakt soll dann öffnen. Vor dem Kauf im Datenblatt bestätigen lassen; Prüfung B, Schritt 6, probiert es aus.
- **Vor dem Kauf des Handtasters fragen**, ob hinter einen Taster im Gehäuse M22-I2 drei Kontakte M22-KC01 nebeneinander passen. Das ist nicht bestätigt. Passen nur zwei: melden, keinen Kontakt weglassen.
- Günstiger geht es bei `S1`, `S2`, den Lampen und dem Kasten. Bei den Not-Halten und den Schützen nicht.
- Statt des SmartShunt genügt ein Spannungsmesser bis 60 V für rund 10 €. Dann fehlen aber Strom und Verlauf, die für die Auslegung der PMU interessant sind.

## 4. Schaltplan

![Leistung](bilder/leistung.svg)

![Steuerung](bilder/steuerung.svg)

**So läuft das Einschalten:** „Motoren ein“ lädt die Kondensatoren in den Motoren zuerst über den Widerstand `R1`. Ohne ihn würden sie das Schütz mit einigen Hundert Ampere belasten, und seine Kontakte könnten verschweißen. Erst wenn die Spannung an den Motoren hoch genug ist, zieht `K1` an, nach etwa einer Zehntelsekunde. Bei einem Kurzschluss steigt sie nicht, und das Schütz bleibt offen. Das Relais `KA1` hält das Schütz danach fest. Für Räder und Lift machen `R2`, `K2` und `KA2` dasselbe.

**So läuft der Not-Halt:** Jeder Not-Halt-Taster öffnet drei Kontakte, zwei im Weg zu `K1` und einen im Weg zu `K2`. Räder und Lift sitzen hinter beiden Schützen. Danach leeren `R7` und `R8` die Kondensatoren in rund zwei Sekunden. Ohne sie blieben die Fahrmotoren bis zu 20 Sekunden unter Spannung. Wer vorher wieder einschaltet, hätte Motoren, die ihren letzten Befehl noch kennen, und die Software hätte den Halt nicht bemerkt.

## 5. Bauen

![Kasten, Tür und Handtaster](bilder/aufbau.svg)

### Regeln

1. **Im Kasten nur arbeiten, wenn der Akkustecker gezogen ist.** Das Pluskabel des SmartShunt führt auch bei ausgeschaltetem Hauptschalter 42 V.
2. **Die Drähte 1, 2, 8 und 9 liegen je in einem eigenen Schlauch**, im Kasten und in der Tür. Berührt einer von ihnen einen anderen Draht, kann ein Not-Halt wirkungslos werden. Bei allen anderen Steuerdrähten bleiben beide wirksam.
3. **Keine blanken Stellen an den Schützen.** Isolierkappen auf alle vier Bolzen, vollisolierte Flachstecker an den Spulen, jeden Draht daneben befestigen. Dort liegen B+, M+ und Draht 9 dicht beieinander.
4. **B+, M+ und D+ nicht bündeln.** Jede dicke Leitung bekommt einen eigenen Schlauch.
5. `K1` und `K2` haben eine Polung: Der mit „+“ bezeichnete Bolzen zeigt zum Akku, bei `K1` also zu B+, bei `K2` zu M+. Die beiden Bolzen zeigen nach oben oder zur Seite, nie nach unten.
6. Ring der Diode: `D1` an Klemme 7, `D2` an Klemme 13, `V1` an M+, `V2` an D+. Bei `V3` und `V4` ist die Richtung egal; sie sitzen direkt an den Spulenanschlüssen von `K1` und `K2`.
7. `R1`, `R5` und `R7` mit kurzen Drähten (bis 15 cm) direkt an den Bolzen M+, `R2`, `R6` und `R8` an den Bolzen D+. `R1`, `R2`, `R7` und `R8` auf das Blech der Montageplatte schrauben. `V1` und `V2` mit kurzen Drähten an die Minusschiene.
8. Die Klemmen 0a und 0b bekommen je einen eigenen Draht zur Minusschiene, keine Brücke. An der Fassung von `KA1` die Anschlüsse A2 und 21 verbinden und mit einem Draht an 0a legen, bei `KA2` ebenso an 0b.
9. Minus wird nirgends geschaltet und nirgends mit dem Gestell, der Montageplatte oder einem Schirm verbunden. Die Ausgänge beider Wandler bleiben von der Minusschiene getrennt.
10. Jeder Draht trägt an beiden Enden die Nummer seiner Klemme.
11. Der Kasten sitzt so, dass sein Not-Halt von außen frei erreichbar ist. Das Gehäuse mit `F0` sitzt direkt am Akku, ebenfalls erreichbar.
12. Das Handkabel fest anschließen, ohne Stecker, mit Zugentlastung an beiden Enden. Reißt es ab, gehen Arme, Räder und Lift aus. Die mittlere Ader kommt an die Minusschiene, die sechs äußeren so wie im Bild: 2 und 8 liegen sich gegenüber. Welche Ader in der Mitte liegt, zeigt das abgeschnittene Kabelende.
13. **Ist das Handkabel gequetscht oder eingerissen:** Not-Halt am Kasten, Hauptschalter aus, Kabel ersetzen.

### Kabel

Alle Kabel zu den Geräten bleiben später an der PMU. Deshalb gelten die Querschnitte aus dem [Kabelplan der PMU](../rev-a5-layout-280x260/MONTAGE.md), und jedes Kabel behält 10 cm Reserve.

| Kabel | von | nach | Ausführung | später an der PMU |
|---|---|---|---|---|
| Akku Plus | Akkustecker | `F0`, dann Bolzen B+ an `K1` | 6 mm² Silikon, rot, bis `F0` höchstens 30 cm | `J1` |
| Akku Minus | Akkustecker | SmartShunt, Seite für den Akku; von der anderen Seite zur Minusschiene | 6 mm² Silikon, schwarz | `J2` |
| SmartShunt, Pluskabel | SmartShunt | Eingang von `F0`, damit er den Ladezustand beim Ausschalten behält | das beiliegende Kabel | entfällt |
| im Kasten | B+ zu `F1` und `F2`; M+ zu `F3` bis `F5` und zu `K2`; D+ zu `F6` bis `F8` | | 6 mm², auch die Brücken von Automat zu Automat | entfällt |
| linker Arm | `F3`, Minusschiene | Arm | 2 × 4 mm², verdrillt | `J3`, `J4` |
| rechter Arm | `F4`, Minusschiene | Arm | 2 × 4 mm², verdrillt | `J5`, `J6` |
| Räder | `F6`, Minusschiene | beide ESS23 | 2 × 1,5 mm², verdrillt | `J7` |
| Lift-Wandler | `F7`, Minusschiene | Orion 48/24-5, Eingang | 2 × 1 mm², verdrillt | `J8` |
| 12-V-Wandler | `F1`, Minusschiene | Orion 48/12-9, Eingang | 2 × 1,5 mm² | `J9` |
| hinter den Wandlern | | Rechner, L2, Liftmotoren | wie im Kabelplan der PMU, Abschnitt 7 und 10, mit 5KP13A und RUEF250 | bleibt |
| Steuerung | Klemmen 1 bis 18, 0a, 0b | Tür, Schütze, Relais | 1 mm², nicht rot oder schwarz | entfällt |
| Handkabel | Klemmen 2, 3, 7, 8, 13, 14 und Minusschiene | Handtaster | 7 × 0,75 mm², 5 m, Mantel aus PUR oder Gummi, zum Beispiel Ölflex Classic 400 P | entfällt |

An den CAN- und RS485-Leitungen ändert sich nichts.

### Klemmenplan

Diese Tabelle kommt aus derselben Datei wie die Rechnung.

<!-- klemmenplan: von werkzeuge/zeichnen.py -->
| Klemme | Was dort angeschlossen ist | Hinweis |
|---|---|---|
| **1** | F2, S0.1 | eigener Schlauch |
| **2** | S0.1, S3.1 (Handkabel) | eigener Schlauch |
| **3** | S3.1 (Handkabel), S1.1, KA1:11 |  |
| **4** | S1.3, R1 |  |
| **5** | F5, S1.2, S2.1, KA2:11 |  |
| **6** | S1.2, D1 ohne Ring |  |
| **7** | D1 mit Ring, KA1:14, S3.2 (Handkabel) |  |
| **8** | S3.2 (Handkabel), S0.2 | eigener Schlauch |
| **9** | S0.2, Spule K1, KA1:A1, V3 | eigener Schlauch |
| **10** | S2.3, R2 |  |
| **11** | F8, S2.2 |  |
| **12** | S2.2, D2 ohne Ring |  |
| **13** | D2 mit Ring, KA2:14, S3.3 (Handkabel) |  |
| **14** | S4.1 (Handkabel), S0.3 |  |
| **15** | S0.3, Brücke | Steckbrücke zu 16; Platz für ein späteres Relais |
| **16** | Brücke, Spule K2, KA2:A1, V4 |  |
| **17** | R5, H1 |  |
| **18** | R6, H2 |  |
| **19** | R7, KA1:22 | Draht ohne Klemme, direkt zur Fassung |
| **20** | R8, KA2:22 | Draht ohne Klemme, direkt zur Fassung |
| **0a** | Spule K1, KA1:A2, H1, KA1:21, Minusschiene, V3 | eigener Draht zur Minusschiene |
| **0b** | Spule K2, KA2:A2, H2, KA2:21, Minusschiene, V4 | eigener Draht zur Minusschiene |
<!-- klemmenplan: Ende -->

In den Tastern verbindet je ein kurzer Draht `S1.1` mit `S1.3`, `S2.1` mit `S2.3` und im Handtaster `S3.3` mit `S4.1`. Die Nummer hinter dem Punkt zählt die Kontakte eines Tasters.

### Reihenfolge

1. Löcher in die Tür bohren (22,3 mm), Taster und Lampen einsetzen. An jedem Halter mit Kontakten kräftig ziehen: Er darf sich nicht vom roten Kopf lösen.
2. Hutschiene, Schütze, Widerstände, Minusschiene und SmartShunt auf die Montageplatte.
3. Dicke Leitungen mit Ringkabelschuhen. Am Akku noch nichts anschließen.
4. Steuerdrähte nach dem Klemmenplan, zuerst 1, 2, 8 und 9 mit ihrem Schlauch.
5. Handtaster und Handkabel.
6. Beschriften: „NOT-HALT. Arme können fallen. Rechner und Akku bleiben an.“, „RÄDER AUS“, „MOTOREN EIN“, „RÄDER EIN“, „Arme haben Strom“, „Räder und Lift haben Strom“, am Akkustecker „Hier trennen“.

## 6. Prüfen

Die Reihenfolge ist fest. Erst wenn ein Teil ganz stimmt, kommt der nächste.

### A. Ohne Strom, mit dem Multimeter

Kein Akku, keine Geräte angeschlossen, alle Automaten aus. Durchgang heißt unter 1 Ω.

<!-- messliste: von werkzeuge/zeichnen.py -->
| Nr. | zwischen | und | gedrückt | richtig ist |
|---|---|---|---|---|
| 1 | B+ | M+ | nichts | kein Durchgang |
| 2 | M+ | D+ | nichts | 400 bis 480 Ω |
| 3 | B+ | Minusschiene | nichts | kein Durchgang |
| 4 | 0a | Minusschiene | nichts | Durchgang |
| 5 | 0b | Minusschiene | nichts | Durchgang |
| 6 | 1 | 2 | nichts | Durchgang |
| 7 | 1 | 2 | Not-Halt am Kasten | kein Durchgang |
| 8 | 2 | 3 | nichts | Durchgang |
| 9 | 2 | 3 | Not-Halt in der Hand | kein Durchgang |
| 10 | 7 | 8 | nichts | Durchgang |
| 11 | 7 | 8 | Not-Halt in der Hand | kein Durchgang |
| 12 | 8 | 9 | nichts | Durchgang |
| 13 | 8 | 9 | Not-Halt am Kasten | kein Durchgang |
| 14 | 13 | 14 | nichts | Durchgang |
| 15 | 13 | 14 | Not-Halt in der Hand | kein Durchgang |
| 16 | 13 | 14 | „Räder aus“ | kein Durchgang |
| 17 | 14 | 15 | nichts | Durchgang |
| 18 | 14 | 15 | Not-Halt am Kasten | kein Durchgang |
| 19 | 15 | 16 | nichts | Durchgang |
| 20 | 3 | 4 | nichts | kein Durchgang |
| 21 | 3 | 4 | „Motoren ein“ | Durchgang |
| 22 | 5 | 6 | nichts | kein Durchgang |
| 23 | 5 | 6 | „Motoren ein“ | Durchgang |
| 24 | 5 | 10 | nichts | kein Durchgang |
| 25 | 5 | 10 | „Räder ein“ | Durchgang |
| 26 | 11 | 12 | nichts | kein Durchgang |
| 27 | 11 | 12 | „Räder ein“ | Durchgang |
| 28 | 3 | Draht im Taster „Motoren ein“ | nichts | kein Durchgang |
| 29 | Draht im Taster „Motoren ein“ | 4 | nichts | kein Durchgang |
| 30 | 5 | Draht im Taster „Räder ein“ | nichts | kein Durchgang |
| 31 | Draht im Taster „Räder ein“ | 10 | nichts | kein Durchgang |
| 32 | 4 | M+ | nichts | 4 bis 6 Ω |
| 33 | 10 | D+ | nichts | 4 bis 6 Ω |
| 34 | 9 | 0a | nichts | 170 bis 230 Ω |
| 35 | 16 | 0b | nichts | 170 bis 230 Ω |
| 36 | 17 | M+ | nichts | 0,9 bis 1,1 kΩ |
| 37 | 18 | D+ | nichts | 0,9 bis 1,1 kΩ |
| 38 | M+ | 0a | nichts | 200 bis 240 Ω |
| 39 | D+ | 0b | nichts | 200 bis 240 Ω |
<!-- messliste: Ende -->

Dazu die Dioden im Diodentest, `KA1` und `KA2` vorher aus der Fassung ziehen. Rotes Kabel zuerst genannt. Etwa 0,5 V zeigen: 6 nach 7, 12 nach 13, Minusschiene nach M+, Minusschiene nach D+. Umgekehrt darf keine davon 0,5 V zeigen. **Danach `KA1` und `KA2` wieder einstecken.**

### B. Am Labornetzteil, ohne Geräte

Netzteil auf 30 V und 1 A, angeschlossen an Stelle des Akkus. `F1`, `F3`, `F4`, `F6`, `F7` bleiben aus.

1. `F0`, `F2`, `F5`, `F8` ein: Nichts klackt, beide Lampen bleiben dunkel. Zieht das Netzteil mehr als 0,1 A, stimmt etwas nicht.
2. Die tägliche Probe (Abschnitt 7) einmal ganz. Alle Ergebnisse müssen stimmen.
3. Beide Lampen an. `F2` aus: beide gehen aus. `F2` wieder ein: beide bleiben dunkel. Dann beide wieder einschalten und `F5` aus: Nur Lampe 2 geht aus.
4. **Kurzschlussprobe:** Netzteil auf 3 A stellen. Beide Lampen sind dunkel. Einen Draht vom Ausgang von `F3` an die Minusschiene, `F3` ein. „Motoren ein“ eine Sekunde drücken: `K1` darf nicht klacken. `F3` aus, den Draht an den Ausgang von `F6` setzen, `F6` ein. „Motoren ein“: Lampe 1 leuchtet. „Räder ein“ eine Sekunde drücken: `K2` darf nicht klacken. Not-Halt drücken, `F6` aus, Draht weg.
5. Beide Lampen an, dann das Handkabel an beiden Enden biegen und daran ziehen: Keine Lampe flackert.
6. **Löst sich ein Taster, muss alles ausgehen.** Beide Lampen an. In der Tür den Halter mit den Kontakten vom roten Kopf abnehmen: Beide Lampen gehen aus. Halter wieder einrasten und daran ziehen. Dasselbe am Handtaster: Deckel abschrauben und abheben. Bleibt eine Lampe an: melden, so nicht verwenden.

### C. Am Akku, mit den Wandlern

1. Sicherung im Akku ablesen: 60 A und mindestens 58 V Gleichspannung, sonst ersetzen ([Montage, Abschnitt 11](../rev-a5-layout-280x260/MONTAGE.md)).
2. `F0` aus. Am Akkustecker 33 bis 42 V messen und die Pole prüfen. Erst dann stecken.
3. Die tägliche Probe, noch ohne Geräte.
4. Typenschilder lesen: Beide Wandler müssen mit „48/“ beginnen. 12-V-Wandler anschließen, Ausgang leer, `F1` ein, auf 12,0 V stellen. Alles aus, dann den Rechner anschließen. Den L2 erst nach Schritt 6.13 der [Prüfstand-Anleitung](../rev-a5-layout-280x260/PRUEFSTAND_ANLEITUNG_TEIL2.md).
5. Lift-Wandler anschließen, Ausgang leer. `F3`, `F4`, `F6` bleiben aus, `F7` ein, „Motoren ein“, „Räder ein“, auf 23,5 V stellen. Alles aus, dann die Liftmotoren anschließen.

### D. Arme

Ab hier braucht es eine anwesende Person, die es ausdrücklich freigibt. Arme unten und abgestützt, niemand in Reichweite.

1. Nur den linken Arm anschließen. `F3` ein, `F4`, `F6`, `F7` aus. „Motoren ein“: `K1` klackt, Lampe 1 leuchtet. Strom am SmartShunt aufschreiben.
2. Not-Halt am Kasten: Der Arm gibt nach, Lampe 1 wird dunkel. Lösen: Er bleibt ohne Strom. Dasselbe mit dem Not-Halt in der Hand.
3. Dasselbe mit dem rechten Arm, dann mit beiden.
4. Mit beiden Armen zehnmal einschalten und jedes Mal mit dem Not-Halt ausschalten. Lampe 1 muss jedes Mal dunkel werden.
5. **Bevor die Arme am Akku arbeiten, ihre Spannung vergleichen.** Nach ihr entscheiden sie, wann sie sich ablegen. Die Arm-Software meldet sie als `arm/spannung`; läuft sie noch nicht, diesen Punkt später nachholen. Mit dem Multimeter zwischen M+ und Minusschiene messen, zuerst im Stand, danach einmal, während die Arme unter Aufsicht arbeiten. Beide Wertepaare aufschreiben und melden.
   - Melden die Motoren über 0,5 V **mehr** als das Multimeter: Arme noch nicht benutzen. Sie würden sich zu spät ablegen.
   - Melden sie weniger, ist das ungefährlich, stört aber. Am Tisch waren es rund 1 V bei eingestellten 26 V. Bleibt das so, holen die Arme gerechnet schon bei 35 bis 45 % Ladung nichts Neues mehr. Dann bekommen sie einen Korrekturwert.
6. Auch „Räder ein“ drücken, `F6` und `F7` bleiben aus. Nach 30 Minuten die Spulen von `K1` und `K2` messen: unter 80 °C. Am vollen Akku haben sie rund 8 W statt 6 W, und das Datenblatt nennt dafür keine Grenze.

### E. Räder und Lift

Vorher muss feststehen, wie eine eingeklemmte Person befreit wird ([Montage, Abschnitt 12](../rev-a5-layout-280x260/MONTAGE.md)): Ohne Strom halten Lift und Räder fest.

1. Räder aufgebockt. `F6` und `F7` ein. Die tägliche Probe ganz.
2. Die erste Drehung nach [first-bring-up.md](../../../docs/runbooks/first-bring-up.md), Abschnitt 7. **Schritt 8 in 7.2 zeigt, ob die Software einen Halt überhaupt bemerkt.** Ist er nicht bestanden, kommt HomeMY nicht auf den Boden.
3. Dann der [PMU-Dummy](../../../docs/runbooks/pmu-dummy.md), Abschnitt 4. Dort werden Not-Halt und „Räder aus“ mit drehenden Rädern geprüft.

## 7. Tägliche Probe, etwa zwei Minuten

Vor jeder Versuchsreihe. Arme unten, niemand in Reichweite. „Dunkel“ heißt: nach höchstens drei Sekunden ganz dunkel. So lange sind die Kondensatoren in den Geräten noch geladen; erst danach hineingreifen.

| Schritt | Tun | Lampe 1 (Arme) | Lampe 2 (Räder, Lift) |
|---|---|---|---|
| 1 | Hauptschalter ein | dunkel | dunkel |
| 2 | „Räder ein“ drücken | dunkel | dunkel |
| 3 | „Motoren ein“, eine Sekunde, es klackt | **an** | dunkel |
| 4 | „Räder ein“, eine Sekunde, es klackt | **an** | **an** |
| 5 | „Räder aus“ drücken, dann loslassen | **an** | dunkel, bleibt dunkel |
| 6 | „Räder ein“ | **an** | **an** |
| 7 | **Not-Halt am Kasten** drücken | dunkel | dunkel |
| 8 | dabei „Motoren ein“, dann „Räder ein“ drücken | dunkel | dunkel |
| 9 | Not-Halt am Kasten lösen | dunkel | dunkel |
| 10 | „Motoren ein“, „Räder ein“ | **an** | **an** |
| 11 | **Not-Halt in der Hand** drücken, dabei „Motoren ein“ | dunkel | dunkel |
| 12 | Not-Halt in der Hand lösen | dunkel | dunkel |
| 13 | „Motoren ein“, „Räder ein“: bereit | **an** | **an** |

**Stimmt eine Zeile nicht: Hauptschalter aus und nicht weiterarbeiten.**

Grüne Taster nie länger als drei Sekunden halten: Bei einem Kurzschluss wird sonst der Vorladewiderstand sehr heiß.

## 8. Einmal im Monat

Akku ab, dann die Messungen 6 bis 31 und den Diodentest aus Teil A wiederholen. Sie finden einen klebenden Kontakt oder eine defekte Diode, die die tägliche Probe nicht zeigen kann, weil ein zweites Teil die Arbeit mitmacht. Dazu Schrauben nachziehen und das Handkabel auf Druckstellen ansehen.

## 9. Wenn etwas nicht stimmt

| Beobachtung | Bedeutung | Abhilfe |
|---|---|---|
| eine Lampe leuchtet gleich nach dem Hauptschalter | Zwei Adern berühren sich, oder ein Schütz oder Relais klebt | Hauptschalter aus. Messliste, zuerst das Handkabel |
| Not-Halt gedrückt, Lampe 1 bleibt an | `K1` klebt | Hauptschalter aus. `K1` ersetzen |
| „Räder aus“ gedrückt, Lampe 2 bleibt an | `K2` klebt, oder das Handkabel ist beschädigt | Hauptschalter aus. `K2` und Handkabel prüfen |
| es klackt, aber die Lampe bleibt dunkel | Lampe oder Draht 17 oder 18 defekt. **Die Motoren haben Strom** | Not-Halt, dann reparieren |
| „Motoren ein“, es klackt nicht | Ein Not-Halt ist noch eingerastet, `F2` oder `F5` ist aus, der Akku hat unter etwa 34 V, oder ein Arm hat einen Kurzschluss | höchstens drei Sekunden drücken. Zuletzt `F3` und `F4` aus und einzeln probieren |
| es klackt, aber beim Loslassen ist alles wieder aus | zu kurz gedrückt, oder `KA1` oder `KA2` hält nicht | eine volle Sekunde drücken, sonst das Relais prüfen |
| eine Lampe wird erst nach mehr als drei Sekunden dunkel | `R7` oder `R8` entlädt nicht: Draht 19 oder 20, oder der Ruhekontakt von `KA1` oder `KA2` | reparieren. Bis dahin nach jedem Halt 30 Sekunden warten |
| ein Gerät ist ohne Strom, obwohl seine Lampe leuchtet | sein Automat hat ausgelöst: Kurzschluss oder zu viel Strom | Not-Halt, Ursache suchen. Den Automaten erst bei dunklen Lampen einschalten, dann die grünen Taster |
| `F0` löst mit aus | bei einem harten Kurzschluss möglich | wie oben. Der Rechner ist dann auch aus |
| Lampe 1 glimmt, wenn jemand einen Arm bewegt | normal: Der Motor arbeitet als Dynamo | nichts |

## 10. Grundlagen

**Gerechnet** mit [werkzeuge/schaltung_pruefen.py](werkzeuge/schaltung_pruefen.py), Ergebnis in [berichte/2027-01-01-schaltung.json](berichte/2027-01-01-schaltung.json). Nichts davon ist gemessen.

- Der Ablauf der täglichen Probe stimmt bei 33, 38 und 42 V, am Labornetzteil mit 28 und 30 V.
- 462 einzelne Fehler, jeder an den Grenzen der Datenblätter gerechnet: Ein Kontakt klebt oder schließt nicht, ein Draht ist ab, zwei Steuerdrähte berühren sich. Ein einzelnes Bauteil setzt den Not-Halt nur für die Arme außer Kraft: `K1`, wenn es verschweißt. Von den Berührungen stören 16 den Not-Halt am Kasten und 30 den in der Hand; an jeder ist Draht 1, 2, 8, 9 oder B+ beteiligt, daher die Schläuche und Kappen. **Jeder dieser Fehler fällt bei der täglichen Probe auf.**
- Klebt der erste Kontakt eines Not-Halts (`S0.1` oder `S3.1`), gibt „Motoren ein“ den Armen trotz gedrücktem Not-Halt Strom, aber nur, solange jemand drückt. Auch das zeigt die tägliche Probe.
- Löst sich ein Halter mit gewöhnlichen Kontakten, ist dieser Not-Halt ganz wirkungslos. Mit dem selbstüberwachenden Kontakt geht alles aus.
- Zwei Fehler zugleich: Zehn Kontakte können kleben, ohne dass es die tägliche Probe zeigt. Für sich ist das harmlos, zusammen mit einem bestimmten zweiten Fehler nicht. Die monatliche Messung (Abschnitt 8) findet alle zehn.
- Handkabel: Der Not-Halt am Kasten wirkt auch bei gequetschtem Kabel immer. Der in der Hand versagt nur, wenn sich 2 und 8 berühren oder mindestens vier benachbarte Adern zugleich, ohne die mittlere.
- Vorladen: Ab 35 V ziehen beide Schütze in allen 360 Fällen an, auch warm und mit Eigenlast der Motoren. Auf einen Kurzschluss schalten sie in keinem von 40 Fällen. Der Stoß auf die Kontakte ist höchstens rund 180 A und kürzer als eine Tausendstelsekunde. Das Datenblatt nennt dafür keine Grenze, lässt kapazitive Lasten aber ausdrücklich zu. Deshalb das zehnmalige Einschalten in Teil D.
- Zeitverlauf: 136 Abläufe mit sehr kurzem Druck, prellenden Kontakten und zwei Tasten zugleich. Ab 6 Tausendstelsekunden Druck ist alles aus und bleibt aus.
- Jeder Automat passt zum Querschnitt seines Kabels. `F1` bis `F8` lösen bei einem Kurzschluss am Kabelende auch bei leerem Akku sofort aus. Bei `F0` ist das nicht sicher (395 A, nötig sind bis zu 400 A); sein Kabel hält diesen Strom drei Sekunden aus.

**Annahmen, die erst die Messung bestätigt:** Innenwiderstand von Akku und Kabeln 0,06 bis 0,10 Ω; Eingang des Lift-Wandlers höchstens 5,6 mF; Eigenlast der Motoren höchstens 18 W. Gemessen sind die Kondensatoren von RS00, RS02 und ESS23.

**Datenblätter:** [Siemens Technik-Fibel](https://assets.new.siemens.com/siemens/assets/api/uuid:8945bfb055a4afda921dcdc4d5f8cc02860812ae/version:1764665506/sic_00023267.pdf), Tabelle 5 (Gleichspannung, Polung); Siemens Projektierungshandbuch L1V30917375-02, Seite 94 (Auslösung bei Gleichstrom); Albright SW60; Finder Serie 40; Eaton M22-K01 (bei 42 V Gleichspannung 1,7 A); [Victron Orion-Tr](https://www.victronenergy.com/upload/documents/Datasheet-Orion-Tr-DC-DC-converters-isolated-100-250-400W-FR.pdf) (aus bei 28 V, wieder ein bei 30 V).

**Nicht gewählt:**

- Den Motorstrom direkt über den Not-Halt-Taster führen: Dafür sind die Taster nicht gebaut, und die Vorladung fehlt.
- Ein zweites Schütz vor den Armen: Verschweißt eines davon, merkt es niemand, außer mit zusätzlichen Rückmeldekontakten. Die tägliche Probe und der Hauptschalter genügen für beaufsichtigte Versuche.
- Den Rechner beim Not-Halt mit abschalten: Dann wären auch Aufzeichnung und Anzeige weg.

**Entladung:** unter 8 V nach höchstens 2,0 Sekunden, mit dem größten angenommenen Lift-Wandler. Dann sollten die Fahrmotoren ihren letzten Befehl vergessen haben. Ab welcher Spannung sie das tun, ist nicht gemessen; Prüfung E zeigt es.

**Ohne Relais für den Rechnerabsturz** (Entscheidung des Projektinhabers, 2027-01-01): Stürzt der Rechner ab, hält eine Person die Räder mit „Räder aus“ an. Deshalb bleibt der Handtaster in der Hand, solange die Räder Strom haben. Zwischen den Klemmen 15 und 16 steckt eine Brücke; dort ließe sich ein solches Relais später einsetzen, ohne den Kasten umzubauen.

**Rückfallweg:** Ohne den Kasten bleiben die Motoren von HomeMY ohne Strom, der Dummy läuft dann nur mit nachgebildeten Motoren. Mit der PMU fällt der Kasten weg; seine Schütze und Automaten werden nicht weiter gebraucht.

Bilder und die beiden Tabellen nach einer Änderung an der Schaltung neu erzeugen, aus dem Ordner `werkzeuge`:

```bash
python3 schaltung_pruefen.py --bericht ../berichte/$(date +%F)-schaltung.json && python3 zeichnen.py
```
