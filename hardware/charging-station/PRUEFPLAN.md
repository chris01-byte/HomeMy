# Prüfplan der Ladestation

**Stand 2027-01-02, dritte Fassung nach der [Durchsicht](elektronik/PRUEFBERICHT.md): noch nichts davon gemacht.** Die Stufen bauen aufeinander auf: Der Akku kommt erst in Stufe 6 dazu, der fahrende Roboter zuletzt. Eine Stufe beginnt erst, wenn die vorige ganz bestanden ist.

**Immer:** Eine Person ist dabei und gibt jede Stufe frei. Netzstecker ziehen vor jedem Handgriff. Messwerte mit Datum hier eintragen.

**Nie:** das Lademinus mit dem Minus oder dem Gestell des Roboters verbinden, auch nicht über Oszilloskop, Notebook am Netzteil oder USB-Kabel. Alle Messgeräte im Akkubetrieb.

Gebraucht werden ein Multimeter, ein Labornetzteil bis 45 V mit Strombegrenzung, ein Widerstand 18 Ω mit mindestens 100 W, ein Oszilloskop mit Akku und ein Prüfstecker: LM385-1.2 und Temperaturfühler in Reihe zwischen R und Minus, so erkennt die Station „HomeMY“.

**Ersatz für den Akku:** das Labornetzteil mit 36 V, dazu parallel der Widerstand. Das Netzteil hält die Spannung, der Widerstand nimmt den Ladestrom auf. Der Widerstand allein genügt nicht, denn unter rund 25,8 V lädt der Ladebaustein nicht.

## 0. Vor dem Bestellen messen

| Was | Soll | Ist |
| --- | --- | --- |
| Ladegerät ohne Akku: Spannung am Stecker | 41,0 bis 42,5 V. Sonst `R28` und `D8` bestücken und `anlaufhilfe` in `ablauf.py` einschalten | |
| Stecker des Ladegeräts: welcher Stift ist Plus? | aufschreiben | |
| Ladebuchse am Akku: welcher Stift ist Plus, liegt dort Spannung an? | aufschreiben. **Ohne Spannung dort schließt das Relais im Ladebaustein nie**, dann erst neu überlegen | |
| Maße des Ladegeräts | höchstens 190 × 74 × 75 mm | |
| Wandler 24/48 am Labornetzteil (24 V): Ausgang einstellen | 43,0 V ± 0,1 V | |
| Kondensator am Eingang des Wandlers: über 1 kΩ auf 24 V laden, Zeit bis 15 V messen | 1 s je Millifarad. Höchstens 1 mF, sonst neu rechnen (`schalten.py`) | |
| Messmodul: Brücke `VBUS` | offen, wie geliefert. Geschlossen umginge sie das Relais an Akku + | |
| Fertiges Akkukabel: Plus am eckigen Ende der Buchse XT30? | messen, **bevor** es zum ersten Mal in `X2` steckt | |
| [Papierprobe](elektronik/plaene/papierprobe.pdf) in Originalgröße: die gekauften Bauteile auf die Löcher legen | jedes Bein trifft sein Loch, Klemmen und USB sind vom Rand aus erreichbar. Erst danach die leeren Platinen bestellen | |

## 1. Platinen ohne Spannung und mit 24 V

Labornetzteil 24 V, zuerst auf 0,1 A begrenzt. Kein Ladegerät, kein Akku.

1. Ohne Strom: kein Kurzschluss zwischen Plus und Minus, auf jeder Platine. Auf dem Ladebaustein zwischen den drei Gruppen über 1 MΩ. Nach dem Löten die Akkubahnen (`X2`, `F1`, `U1`, `D1`) mit der Lupe nach Spritzern absuchen.
2. Stationsplatine ohne Pico an 24 V: 5,0 V an `D4`, rund 23 V an `C6`, kein Kontakt führt Spannung, Relais aus.
3. Pico einsetzen: Licht schwach weiß, Kontakte weiter ohne Spannung. Unter 0,5 V an `R36` (FREI), 0 V am mittleren Bein von `Q1`.

## 2. Station allein: erkennt sie nur HomeMY?

Strombegrenzung 0,5 A. An X3 messen.

| An R und Minus | Soll an S+ und B+ | Ist |
| --- | --- | --- |
| nichts, Draht, nasser Finger, nasses Tuch | immer 0 V | |
| **zwei Federkontakte in einem Glas Salzwasser**, 5 und 35 mm auseinander; danach ein Tuch mit Salzwasser, das jemand bewegt; je eine Minute | immer 0 V. Auch mit Kontakten, die einen Tag nass lagen | |
| zwei nasse Hände, die zittern und loslassen, eine Minute | immer 0 V | |
| Widerstände 1, 4,7, 10, 22 und 47 kΩ | immer 0 V | |
| Prüfstecker, zuerst nur die Meldung über USB lesen | Kennspannung 1,235 V ±0,05 V, wandert höchstens 8 mV (erlaubt sind 15). Auch mit dem Fühler im Kühlschrank | |
| derselbe | 24 V an S+ nach höchstens 1,5 s, Licht rot „kein Ladegerät“ | |
| Prüfstecker abziehen | 0 V nach höchstens 50 ms | |
| Prüfstecker steckt, dazu **zwei Federkontakte in Salzwasser** zwischen R und Minus, dann nur den Prüfstecker abziehen. Zehnmal mit anderem Abstand; einmal statt dessen mit 10 kΩ | 0 V nach höchstens 0,5 s und danach immer. Bleibt einmal Spannung, Abstand und Meldung aufschreiben: Dann endet es erst bei der nächsten Prüfung | |
| Prüfstecker zwanzigmal schnell antippen, Oszilloskop an S+ und am Relais | das Relais klickt nie, während hinter `Q1` Spannung steht | |
| Prüfstecker im Kühlschrank und in der Hand | Temperatur über USB auf 2 °C genau | |
| Prüfstecker über 0,1 Ω am Minus, durch die das Labornetzteil 1 A schickt | dieselbe Temperatur auf 1 °C, „Minus 100 mV“ | |
| Pico im Betrieb herausziehen | 0 V | |
| **Vier Tage eingeschaltet lassen**, danach Prüfstecker stecken und abziehen | wie am ersten Tag | |

## 3. Ladebaustein allein

| Versuch | Soll | Ist |
| --- | --- | --- |
| Labornetzteil an „Akku“ (`X2`), 42 V, auf 0,1 A begrenzt, Station ab | 0 V an B+ und S+ | |
| dazu 24 V an S+ | Relais zieht an, trotzdem unter 1 V an B+ (`D1` sperrt) | |
| dann langsam auf 43,5 V | Relais fällt zwischen 42,1 und 43,2 V ab. **Jedes Jahr wiederholen** | |
| dann langsam auf 24 V | Relais fällt zwischen 25,4 und 26,3 V ab | |
| wieder 36 V, dann den Thermoschalter an `J4` abziehen, danach mit dem Föhn erwärmen | Relais fällt ab, beim Erwärmen bei 40 bis 50 °C. `J2`, `J3` und `J4` haben gleiche Stecker: jedes Kabel beschriften. Vertauscht man `J4` mit `J3`, fehlt diese Abschaltung | |
| Wandler 24/48 an `X3`, 24 V an S+ ausschalten | unter 2 V an S+ nach höchstens 0,1 s, Relais fällt sofort ab | |
| 42 V an B+, 24 V an S+, Ersatz für den Akku an „Akku“ | rund 2 A, Sensor zeigt 0,33 V und 0,1 V je Ampere dazu, Laden positiv | |
| Programm am Notebook: `want stop=1 hold=0` und `hold=1` | R unter 1,5 V; Relais fällt ab. 2 s ohne neue Zeile: beides weg | |

## 4. Station und Ladebaustein zusammen, ohne Akku

Mit beiden Netzteilen der Station und dem Wandler 24/48. An „Akku“ hängt der Ersatz für den Akku.

1. **Zuerst:** Strom durch das Relais der Station beim Andocken (Oszilloskop, 10 mΩ in der Leitung S+): beim Schließen unter 1 A, danach weich höchstens 8 A. In der ersten Fassung wären es über 50 A gewesen.
2. Andocken: nach 1,5 s versorgt, dann laden mit 2 A, Licht pulst gelb.
3. 20-mal abziehen, STOP und HOLD: immer sofort aus, kein Funke an den Kontakten, nie ein Fehler. Nach kurzem STOP (0,7 s) geht es von selbst weiter.
4. Fehler einbauen, einen nach dem anderen. Jedes Mal rotes Licht, der Grund steht in der USB-Meldung, und bei einem Fehler in der Station bleiben die Kontakte ohne Spannung:

   | Fehler | Soll |
   | --- | --- |
   | Im Ladebaustein `K1` überbrückt, dann `D1` überbrückt | beim nächsten Andocken gefunden |
   | `Q1` der Station überbrückt (Netzteil auf 1 A begrenzen) | „Station: Q1“, das Relais darf nicht klicken |
   | `Q3` überbrückt, und zwar **während** HomeMY voll angedockt steht | nach höchstens 1 s alles aus |
   | Relais der Station überbrückt; Messmodul abgezogen; kein Ladegerät | gefunden; mit Ladegerät geht es nach 10 s von selbst weiter |
   | 100 Ω mit 50 W zwischen B+ und Minus, während es lädt | nach höchstens 30 min aus, oder gleich nach einem STOP |
   | S+ kurzgeschlossen | höchstens drei kurze Versuche, dann rot und zehn Minuten Ruhe, auch wenn das Netzteil dabei aussetzt und der Pico neu startet. `Q1` bleibt unter 80 °C |
   | Nur das Ladegerät aus, während es lädt, nach 1 min wieder ein | „kein Ladegerät“, danach lädt es von selbst weiter |
   | `hold=1`, während `K1` im Ladebaustein überbrückt ist | HomeMY meldet „lässt sich nicht abschalten“ |
   | Fühler 2 abgezogen | HomeMY meldet es, geladen wird weiter |
   | Beide Netzteile aus, das Ladegerät kommt 30 s später wieder | lädt von selbst weiter |
   | Ein Thermoschalter mit dem Föhn erwärmt | bei rund 70 °C alles aus |

5. Eine Stunde mit 2 A an B+ und 5 A an S+ (elektronische Last am Ausgang des Wandlers): nichts wird wärmer als 80 °C, Kontakte höchstens 30 K über Raumtemperatur. Die Temperatur von Fühler 1 ändert sich beim Ein- und Ausschalten der Last um höchstens 1 °C.

## 5. Weiche und PMU

1. Weiche mit Labornetzteil (38 V) an `J9` und `J10`, Wandler 24/48 an der Station, 12-V-Wandler mit Last: Station 50-mal ab- und anstecken. Die 12 V bleiben immer über 11,4 V.
2. `J9` abschalten: Der Wandler 24/48 geht nach höchstens 5 s aus. Das Kabel des Fernschalters gehört an `X6`, den weißen Stecker. Bei 33 V an `J9` geht er sicher an.
3. Lademinus gegen Minus und Gestell des Roboters über 1 MΩ, alles eingebaut und zusammengesteckt, Akku ab.
4. Die sechs Messungen der PMU aus [`pmu-battery.md`](../../contracts/hardware/pmu-battery.md), „Checks on Hardware“.

## 6. Der Akku, zum ersten Mal

Auf Stein oder Fliesen, nichts Brennbares daneben, Roboter aus, Räder frei. Jemand bleibt dabei.

1. Mit rund 50 % beginnen. Alle 10 Minuten Spannung, Strom und Temperatur aufschreiben, bis die Station aufhört.
2. Soll: 2 A, Akku unter 40 °C, Ende bei rund 95 %. **Abbrechen** über 42,6 V, über 45 °C, bei Geruch oder Geräusch.
3. Danach das Ladegerät des Händlers direkt anschließen: Wie viel nimmt der Akku noch auf? Daraus die echten Werte für `ende_v`, `ende_a` (Station), `full_v` (`homemy_docking`) und `soc_full_mv` (PMU).
4. Ein zweites Mal mit eingeschaltetem Rechner, erst nach der Antwort des Händlers oder dem Ja des Eigentümers.

## 7. Mechanik

1. Erst einen Schlitten mit Führung drucken: Er gleitet ohne Haken 23 mm und kommt von selbst zurück.
2. Kraft aller Kontakte mit einer Küchenwaage: 12 bis 30 N.
3. Station vor den stehenden Roboter schieben, von 1 m bis 0,4 m, dann hinter ihn, von 40 cm bis an die Kontakte: `homemy_docking` sieht die Kerbe bei jeder Stellung und irrt höchstens 15 mm in der Entfernung und 10 mm zur Seite. Der Spalt zwischen Wanne und Glocke ist hinten frei, auch von Kabeln.

## 8. Anfahren

Nur mit Freigabe, jemand steht mit dem Not-Halt daneben. Station zuerst ohne Strom.

1. Auf freier Fläche: vorwärts fahren, auf der Stelle umdrehen, 30 cm zurück, zehnmal. Die Lenkrollen schwenken dabei um: Es versetzt ihn höchstens 1 cm und dreht ihn höchstens 2°.
2. Mit dem L2: einen Schuh vor die Station legen, ehe er kommt. Er bleibt davor stehen und dreht sich nicht um. Ohne L2 bemerkt er ihn nicht, dann muss die Stelle frei sein.
3. `stop_before_m: 0.05`: zehnmal aus verschiedenen Winkeln. Er hält immer 4 bis 6 cm davor. Weicht er immer gleich ab, stimmt der Nachlauf nicht: Mit 5 cm/s sind 1 cm zu nah 0,2 s mehr für `lag_s` in `docking.yaml`.
4. Erst wenn Fahrfreigabe und L2 die Station kennen: bis an die Kontakte, zehnmal, höchstens 5 mm neben der Mitte.
5. Jemand stellt ihm einen Karton in den Weg, auch hinter ihn beim Zurücksetzen, zieht das LiDAR-Kabel, drückt den Not-Halt: Er bleibt stehen und meldet es.
6. Mit Strom: zehnmal laden und vorwärts wegfahren. Keine Spuren an den Kontakten.
7. Eine Woche im Alltag, abends ein Blick auf Kontakte und Meldungen.
