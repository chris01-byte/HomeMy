# Eigener Schalter für Räder und Lift (Entwurf A5)

Stand 2026-12-27. Aufträge des Projektinhabers: „Schalter ausarbeiten“, danach „Platine A5 zeichnen“. **Gezeichnet ist er in [Rev A5](../../rev-a5-layout-280x260/README.md); gemessen ist nichts, eine Freigabe ist es nicht.** A4 bleibt unverändert.

![Bisher ein Schalter für alles, im Entwurf ein eigener für Räder und Lift](bilder/schalter.svg)

## Was sich ändert

| Fall | A4 | A5 |
|---|---|---|
| Rechner fällt aus, Arme oben | alles aus, die Arme fallen; mit der Radsperre bleiben sie oben, aber nur im Stand | Räder und Lift aus, **die Arme behalten Strom, auch in der Fahrt** |
| Ein Rad lässt sich nicht anhalten | alles aus | nur Räder und Lift aus |
| Kurzschluss im Kabel der Räder oder des Lifts | alles aus | nur dieser Zweig aus; näher als etwa 50 cm am Stecker kann wie bisher alles ausgehen |
| Schleichender Fehler in diesen Kabeln | während einer Bewegung unter 50 A unbemerkt (E3) | ab 15 A aus |
| Not-Halt | alles aus; bei defektem Motion-Schalter nur über Firmware und Hauptschalter (E4b) | alles aus; Räder und Lift auch bei defektem Motion-Schalter, ohne Firmware |

Unverändert: Beim Not-Halt, bei einem Fehler an den Armen und beim Watchdog fallen die Arme. `J22` bleibt einkanalig.

## Schaltung

Der neue Schalter sitzt **hinter** dem Motion-Schalter. `MOTION_BUS_P` versorgt weiter die Arme (`J3`, `J5`) und den Bremschopper mit `J12`. `J7` Platz 1 (Räder) und `J8` Platz 1 (Lift-Wandler) wechseln auf das neue Netz `DRIVE_BUS_P`. Speisen die Räder bei offenem Schalter zurück, führt die Diode des Transistors den Strom zum Chopper.

**Freigabe:** Das UND-Gatter `U602` gibt nur frei, wenn alle drei gelten: `ESP_DRIVE_REQUEST`, `MOTION_ARMED` (Freigabespeicher) und `MOTION_PERMIT` (Not-Halt direkt). Der Not-Halt erreicht den neuen Schalter damit an Speicher und `U2` vorbei. 10 kΩ vor den beiden letzten Eingängen: Ein defektes `U602` kann den bisherigen Weg nicht festhalten. 100 kΩ dahinter: Eine unterbrochene Leitung bedeutet „aus“.

**Anschlüsse am ESP32,** alle drei heute frei:

| Pin | Netz | Warum dieser |
|---|---|---|
| IO46 | `ESP_DRIVE_REQUEST`, Ausgang | intern und außen nach Low gezogen, beim Start also aus |
| IO3 | `DRIVE_BUS_ADC`, Spannung am Zweig | ADC1; Teiler wie beim Motion-Bus, über den freien Kanal 3 von `U65` |
| IO20 | `DRIVE_FLT_N`, Fehler vom Treiber | über 10 kΩ; beim Start zieht der Baustein diesen Pin nach High, hinter 100 kΩ bliebe ein Fehler ungelesen |

IO45 bleibt frei: High beim Start würde die Spannung des Flash umstellen.

**Teile,** 55 auf der Oberseite, dazu drei Messpunkte. Neu in der Stückliste sind nur die zwei fett gedruckten:

| Teil | Typ | Aufgabe |
|---|---|---|
| `Q601` | PSMN1R4-100ASEJ, wie `Q7` bis `Q10` | Transistor, 0,4 W bei 14 A |
| `RSH3` | **CSS4J-4026K-2L00F**, 2 mΩ, 6 W | Messwiderstand, Umriss wie `RSH2` |
| `U601` | **TPS48111LQDGXRQ1**, Gehäuse wie `U2` | Treiber mit Überstrom und Kurzschluss |
| `U602` | SN74LVC1G11 | Freigabe |
| `C601`–`C604` | 4,7 µF, 100 V | fangen die Spannungsspitze beim Abschalten ab |
| `D601` | SMCJ43A | Freilauf für die Kabel |
| `R603`, `C609`, `R604`, `R605` | 100 kΩ, 47 nF, 4,7 kΩ, 33 Ω | schließt weich in 28 ms, öffnet schnell |
| `R610`, `R611`, `R612` mit `C614` | 2,74 kΩ, 39,7 kΩ, 100 kΩ mit 1 µF | Kurzschluss, Überstrom, Zeit; bleibt nach dem Auslösen aus |
| übrige 38 | Werte wie an `U2` und in der Logik der A4 | Filter, Versorgung, Teiler, Pull-ups |

Warum nicht der Treiber von `U2`: Hinter dem neuen Schalter liegen die geladenen Kondensatoren des ganzen Busses, der Strom steigt bei einem Kurzschluss viel schneller. Der TPS48110 braucht bis 5 µs, der TPS48111 höchstens 1,6 µs.

## Rechnung

[`werkzeuge/zweigschalter_rechnung.py`](werkzeuge/zweigschalter_rechnung.py) prüft den Entwurf gegen die Grenzen der Datenblätter; alles liegt darin. Leitungen und Leiterbahnen sind angenommen, die Kapazitäten der Antriebe gemessen (2026-12-06). **Für den Kurzschluss gilt die Rechnung mit der gezeichneten Platine** (`a5_kurzschluss.py`, [Arbeitsprotokoll](../../rev-a5-layout-280x260/A5_ARBEITSPROTOKOLL.md), Schritt 4): Dort ist die Schleife zehnmal so groß wie hier angenommen, deshalb `R605` mit 33 statt 10 Ω.

| Frage | Ergebnis | Grenze |
|---|---|---|
| Kurzschluss direkt am Stecker, gezeichnete Platine | höchstens 780 A, 60 V am Transistor, −25 V am Treiber | 1300 A, 100 V, −30 V |
| Kurzschluss nach 20 cm / 50 cm Kabel | der Motion-Schalter sieht 2,6 / 1,7 µs lang mehr als 88 A | er löst nach 2,7 bis 5 µs aus, zugesichert ist die untere Zahl nicht |
| Gegenprobe mit dem TPS48110 | 839 A, 110 V | fällt durch |
| Arme springen auf 80 A, speisen 20 A zurück, Chopper taktet | höchstens 11 A im Zweig | löst ab 22 A aus |
| Einschalten auf den geladenen Bus | 6 bis 14 A, Transistor zu höchstens 56 % ausgenutzt | Lift-Wandler bis 4,7 mF |
| Einschalten auf einen Kurzschluss | höchstens 77 % ausgenutzt, bei 125 °C | 100 % |
| Schwellen | Kurzschluss 22 bis 29 A; Überstrom 14,6 bis 16,3 A nach 10 bis 23 ms | Bedarf höchstens 14 A |
| Räder laufen nach dem Abschalten weiter | 0,02 bis 0,08 s statt 0,1 bis 0,4 s | – |

## Einzelne Fehler

| Fehler | Folge | bemerkt durch |
|---|---|---|
| `Q601` leitet immer, Gatter oder Anforderung hängt auf „ein“ | wie A4: Der Motion-Schalter schaltet alles aus | Prüfung bei jeder Freigabe; vor dem Halten der Arme |
| `Q601` leitet nie, Treiber oder Leitung defekt | Räder und Lift ohne Strom, keine Freigabe | Spannung kommt nicht |
| Spannungsmessung zeigt 0 V oder bleibt oben | keine Freigabe | dieselbe Prüfung |
| ESP32 hängt oder startet neu | alles aus | Watchdog; IO46 fällt auf Low |
| Motion-Schalter leitet immer, dann Not-Halt | Räder und Lift aus, Arme erst über den Hauptschalter | FW-65, FW-66 |
| Transistor nur halb geöffnet | Zweig aus | Spannung unter der des Busses |
| Stützkondensator `C601`–`C604` schließt kurz | alles aus, keine neue Freigabe | Motion-Schalter löst aus |

Nur der letzte Fall ist neu gegenüber A4. Er wiegt so viel wie ein Schluss in den Schutzdioden `D60` und `D61`, die schon auf der A4 an demselben Bus liegen, und ist selten: Die Kondensatoren haben weiche Anschlüsse.

## Firmware und Rechner

1. **Freigabe:** zuerst der Motion-Schalter. Folgt der Zweig dem Bus schon ohne Anforderung, keine Freigabe. Danach die Anforderung; erst wenn die Spannung am Zweig da ist (höchstens 1 s), gelten die Antriebe als freigegeben.
2. **Rechner still für 0,5 s, Arme oben:** Zweig aus. Liegt er in der Fahrt nach 0,3 s nicht mindestens 3 V unter dem Bus oder fällt er nicht alle 2 s um mindestens 0,4 V, geht alles aus wie heute. Sonst halten die Arme nach den Regeln aus [`pmu-arms-hold.md`](../../../../contracts/hardware/pmu-arms-hold.md), mit derselben Zeitgrenze.
3. **Neuer Befehl** „nur Räder und Lift aus“ (`/pmu/drive_stop_now`), zum Beispiel für ein Rad, das sich nicht anhalten lässt. Die Arme arbeiten weiter; Strom für die Räder gibt es erst mit einer neuen Freigabe.
4. **Neues Feld** `drive_power` in `/pmu/status`: `on`, `off` oder leer für „nicht bekannt“, aus der gemessenen Spannung am Zweig. Niemand auf der Rechnerseite muss die Platine kennen.
5. **Hat der Zweig ausgelöst:** Meldung, Arme ablegen, neue Freigabe nur mit Quittung.
6. **Die Radsperre entfällt** auf beiden Seiten mit Kennzeichen, Nummer und Rückfrage (ausgebaut am 2026-12-27).

Punkt 3 und 4 sind Wünsche der Fahr-Sitzung, mit ihr abgestimmt am 2026-12-27.

## Platine

Die A5 bleibt 280 × 260 mm mit denselben Steckern an denselben Stellen. Direkt neben `J7` ist kein Platz, dort liegen die Rückleitungen der Arme. Der Schalter liegt im freien Streifen zwischen Motion-Schalter und Rückleitung des linken Arms, der Spannungsteiler neben `J7`, Gatter und Pull-ups beim ESP32. ([`werkzeuge/platzprobe.py`](werkzeuge/platzprobe.py) hatte den Platz vor dem Zeichnen geprüft.)

`DRIVE_BUS_P` quert die Rückleitung auf beiden Innenlagen und läuft dann am rechten Rand auf Oberseite, In1 und In2 zu `J7` und `J8`. `J12` hat dort nur noch die Unterseite. Erwärmung und Engstellen sind neu gerechnet: [Arbeitsprotokoll](../../rev-a5-layout-280x260/A5_ARBEITSPROTOKOLL.md).

## Was offen bleibt

- Haltetest der Armmotoren ohne Rechner (Anleitung Teil 2, Abschnitt 17), wie bei A4.
- Drückender Arm: Die Arme melden laufend „frei“, nur dann bleibt der Strom an. Auf der Seite der PMU ist das gebaut, bei den Armen noch nicht ([Vertrag](../../../../contracts/hardware/pmu-arms-hold.md), „What the Arms Do“).
- **Kippen beim plötzlichen Halt in der Fahrt.** Das gilt für jeden Not-Halt, auch mit der A4. Die Fahr-Sitzung hat es mit geschätzten Gewichten gerechnet, Räder schlagartig blockiert: hängende Arme kippen ab 0,46 m/s, beide Arme angewinkelt mit je 0,85 kg ab 0,24 m/s, beide gestreckt mit je 0,85 kg schon ab rund 0,1 m/s. Aufträge fahren höchstens 0,12 m/s, von Hand 0,20 m/s. Ihr Vorschlag: in der Fahrt höchstens 1,5 kg·m nach vorn. Versuch 17.4.
- Leitungen und Eingangskapazität des Lift-Wandlers sind angenommen; die gezeichneten Leiterbahnen liegen im gerechneten Bereich. Spannung am Treiber beim ersten Kurzschlussversuch mit begrenzter Energie messen (`C608`.2).

## Aufwand

Teile rund 20 bis 25 Dollar je Platine (Schätzung aus Einzelpreisen). Die zwei neuen Teile sind am 2026-12-27 im Handel lieferbar ([Treiber](https://www.digikey.com/en/products/detail/texas-instruments/TPS48111LQDGXRQ1/17748329), [Messwiderstand](https://www.digikey.nl/en/products/detail/bourns-inc/CSS4J-4026K-2L00F/6023736)). Zu ändern sind Schaltplan, Leiterbahnen, Stückliste, Fertigungsdaten, Messliste, Firmware mit Tests, Vertrag, Montage- und Prüfstand-Anleitung; danach alle Prüfungen der A4 noch einmal und ein frischer Blick auf den geänderten Teil. Eine A4 wird dann nicht bestellt.

## Nicht gewählt

- **Zwei gleich große Schalter nebeneinander:** mehr Platz und Kosten; der Chopper hinge nur noch an einer Seite.
- **Je ein Schalter für Räder und Lift:** kein Fall braucht das.
- **Sicherung TPS26631 wie `U3`, `U4`:** höchstens 6 A.
- **Abschalten über die Eingänge der Radmotoren:** Nach jedem Einschalten sind sie ohne Funktion, bis der Rechner sie einstellt.
- **Schütz im Kabel:** Die A4 hat dafür keinen Ausgang.

**Rückfallweg:** A4 und ihre Software im Stand `80bd2f6`; ohne Rechner fallen dann erhobene Arme.
