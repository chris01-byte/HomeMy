# Alle Befunde – Prüfung K, PMU Rev A3

Übersicht der 326 Befunde, sortiert nach Schwere und Zeitpunkt. Der Link führt zum Volltext im Ordner `befunde/`, dort nach Prüfbereich geordnet. Dieselben Angaben stehen maschinenlesbar in [befunde.json](befunde.json).

## Hoch (9)

| Befund | Prüfpunkt | Sicherheit | Titel |
|---|---|---|---|
| [K-001] | B04.6 | wahrscheinlich | Rückstromsperre spricht spät und je nach Stromverlauf verschieden an; kurze Rückladung widerspricht dem Wortlaut von BAT-003 |
| [K-002] | B07.10 | wahrscheinlich | U17 sperrt früher, als U16 den Zustand verliert: Nach Aussetzer am Akku oder Überlast am Labornetzteil schaltet der Hauptschalter ohne Taster wieder ein |
| [K-003] | B16.1 | wahrscheinlich | Stopp der Antriebe aus hohem Strom zieht den Akkueingang unter Masse und kann U1 und den INA228 beschädigen |
| [K-004] | B16.1 | sicher | Schutzdiode D2 am Systembus hängt mit der Masse nur an einer 0,2 mm breiten, 33 mm langen Innenbahn; A3-30 gilt als umgesetzt und ist es für D2 nicht |
| [K-005] | B16.2 | wahrscheinlich | Beim Trennen eines Kurzschlusses am Motion-Bus fällt SRC von U2 weit unter −30 V; die empfohlenen Abhilfen müssen aufeinander abgestimmt werden |
| [K-006] | B17.1 | sicher | Bestelltext nennt keine Mindestdicke: Die Platine darf dünner als die 1,60 mm geliefert werden, die das Datenblatt der Einpressklemmen J1 bis J6 verlangt |
| [K-007] | B02.7 | sicher | Geplante 15-A-Schmelzsicherung im Bankkabel widerspricht der gesperrten Anforderung TOP-005; löst sie aus, ist der Bremschopper ohne Meldung wirkungslos |
| [K-008] | B05.1 | wahrscheinlich | Freigabe auf einen bestehenden Kurzschluss überlastet Q7 und Q8, bevor die Kurzschlussabschaltung anspricht |
| [K-009] | B10.6 | sicher | Dauernd eingeschalteter Bremschopper (bis 430 W) ist nicht sicher beherrscht: J14 schaltet erst nach Minuten ab und hängt an U32, die Firmware greift nicht ein |

## Mittel (153)

| Befund | Prüfpunkt | Sicherheit | Titel |
|---|---|---|---|
| [K-010] | B03.3 | sicher | Akkueingang ist gegen negative Spannung ungeschützt: Ein Kurzschluss der Akkuleitung im Betrieb zerstört voraussichtlich U1 und den INA228 |
| [K-011] | B03.4 | sicher | Gerissene Keramikkondensatoren an Akku, Systembus und 5 V heizen weiter, ohne dass etwas abschaltet; C242 auch bei ausgeschaltetem Roboter |
| [K-012] | B03.3 | wahrscheinlich | Kurzschluss am Armkabel überschreitet Grenzwerte des 10-V-Reglers U30 und der Chopper-Steuerung, weil U30 und D64 ungeschützt am Motion-Bus liegen |
| [K-013] | B03.4 | wahrscheinlich | C3 sowie C312 und C313: am Lager kein gleichwertiger Ersatz, obwohl die Abschaltzeit des Hauptschalters und der Bremschopper daran hängen |
| [K-014] | B03.1 | sicher | Stopp-Schleife J22 und Taster J20 haben unverriegelte, verwechselbare Stecker: Ein Aussetzer lässt die Arme fallen, ein fremdes Kabel hebt den Not-Halt auf |
| [K-015] | B04.1 | wahrscheinlich | Hauptschalter kann beim Einschalten auf einen Kurzschluss oder mit durchlegiertem Q7 oder Q8 selbst zerstört werden |
| [K-016] | B04.2 | wahrscheinlich | Harter Kurzschluss am Systembus bringt U1 und die Nachbarbausteine außerhalb ihrer Grenzwerte, gerade beim Abschalten |
| [K-017] | B04.8 | verdacht | Kurzschluss am Systembus setzt U1 wahrscheinlich zurück; Verriegelung und Fehlermeldung können dabei verloren gehen |
| [K-018] | B05.3 | wahrscheinlich | Kurzschluss an J3: C400 hebt das Motion-Gate trotz D415 über 16 V; der festgehaltene Rückfallweg (D415 entfernen, R400 = 0 Ω) ergäbe typisch 24 bis 27 V |
| [K-019] | B08.3 | sicher | Das Rücklesen des Not-Halts (IO47) greift erst hinter U61 ab: Sechs Einzelfehler täuschen Hardware und Firmware zugleich eine geschlossene Schleife vor |
| [K-020] | B08.3 | sicher | Eine Lötbrücke am handgelöteten Stift J22 Pin 2 zur 0,28 mm entfernten Rückleseleitung hält die Freigabe über R402 selbst fest; der Not-Halt wirkt dann nicht |
| [K-021] | B08.1 | sicher | Die Stopp-Schleife wertet schon 0,07 ms Kontaktöffnung als Not-Halt; zugelassene Stopp-Taster öffnen bei Erschütterung bis 1 ms, und die Arme fallen ungewollt |
| [K-022] | B09.5 | wahrscheinlich | Eingänge der eFuses U3 und U4 nur mit je 67 nF gestützt: Beim Trennen eines Kurzschlusses an J9 oder J10 entstehen typisch 80 bis 92 V statt höchstens 67 V |
| [K-023] | B09.2 | wahrscheinlich | Systembus ohne gedämpften Kondensator: Ein Kurzschluss unmittelbar an J3/J4 treibt Ein- und Ausgänge der eFuses U3 und U4 an ihren Grenzwert von 67 V |
| [K-024] | B09.2 | wahrscheinlich | eFuses U3 und U4 sind erst über 27,1 V sicher ein und trennen unter 21,8 bis 23,2 V in 9 bis 16 µs; kurze Einbrüche schalten Rechner und Steuerung ab |
| [K-025] | B09.1 | sicher | PC-eFuse U3 sichert nur 2,77 A statt 3,0 A zu; nach einer Überlast bleibt der Rechner aus, bis der ganze Roboter aus- und eingeschaltet wird |
| [K-026] | B10.6 | wahrscheinlich | Klemmdiode D416 verschiebt die Temperaturabschaltung der Bremsbank bei warmer Platine von 84 °C auf typisch 90 bis 92 °C, weil ihr Sperrstrom stört |
| [K-027] | B10.3 | wahrscheinlich | Hysterese des Chopper-Vergleichers wirkt rund 3 µs zu spät: Q40 schaltet an jeder Ausschaltflanke mehrmals, mit gealterten oder kalten Elkos dauernd |
| [K-028] | B11.3 | sicher | Fünf Analogeingänge des ESP32-S3 liegen beim Kaltstart im ausgeschlossenen Bereich 1,4 bis 2,0 V; der Start des Roboters kann dadurch misslingen |
| [K-029] | B11.3 | sicher | Busspannung am ESP32 ohne Abgleich um bis zu ±2 V falsch (mit Drift ±2,9 V): Der 45-V-Stopp kann im Regelbereich des Choppers auslösen |
| [K-030] | B12.3 | sicher | CAN-Schutzdiode D40 hält 42 V nicht aus und hebt die Festigkeit des Transceivers auf |
| [K-031] | B14.2 | verdacht | Legiert die Schutzdiode D1 am Akkueingang durch, schmelzen ab rund 450 A ihre vier Masse-Vias vor der 60-A-Akkusicherung; auch die Plusseite ist zu schmal |
| [K-032] | B15.3 | sicher | Reinigung nach dem Löten ist nicht vorgeschrieben, obwohl E8 sie statt Schutzlack empfiehlt; 42 V liegen dauernd an blanken Lücken von 0,20 mm |
| [K-033] | B15.3 | sicher | E8 ohne Schutzlack: 0,4 mm Abstand schützt die hochohmigen Knoten nicht; ein leitfähiger Belag verschiebt Schutzschwellen und kann das Ausschalten verhindern |
| [K-034] | B15.5 | sicher | Schraubseite der M5-Klemmen J1 bis J6 ist nirgends festgelegt: Die beschlossene Drehung von J2 wirkt nicht, und der Kabelpfeil an J2 steht auf der Seite von J1 |
| [K-035] | B16.2 | wahrscheinlich | Grenzwert 60 V/µs an CS+, CS− und ISCP von U2 (Datenblatt Rev. E) ist nicht berücksichtigt und wird schon bei Stopps aus höherem Strom erreicht |
| [K-036] | B16.4 | wahrscheinlich | Alle Lösch- und Fehlerwege enden ungefiltert an U27 Pin 6 und U23 Pin 7: Eine Entladung an Taster oder Kabel kann die Arme fallen lassen oder alles abschalten |
| [K-037] | B17.2 | sicher | Bestellt ist die Oberfläche ENIG; der Hersteller der Einpressklemmen J1 bis J6 empfiehlt chemisch Zinn und rät für Einpresstechnik von ENIG ab |
| [K-038] | B17.2 | sicher | Einpresslöcher J1 bis J6: Bestelltext ohne Zielwert für das Hülsenkupfer, ohne Muster, Messprotokoll, Schliff und Kennzeichnung der 48 Löcher |
| [K-039] | B17.6 | sicher | Bestelltext verlangt 70 und 35 µm als fertige Mindestdicke, nennt aber Kupfergewichte, die das nicht sicher liefern; Startfolie und Bohrmaß der Vias fehlen |
| [K-040] | B17.5 | sicher | 13 offene Vias ragen in Lötflächen bestückter SMD-Bauteile, sechs davon weit (D415, R408, U10.24, U56.4, J16.3); verschlossen werden nur zwei andere |
| [K-041] | B17.5 | sicher | Einheitliche Pastenschablone von 0,15 mm gibt an U1 (LM74930), U3 und U4 zu wenig Paste frei; TI legt 0,10 und 0,125 mm zugrunde |
| [K-042] | B17.8 | sicher | Bestückerangaben ohne Lotlegierung, Flussmitteltyp, Lötprofil, Abnahmeklasse, optische Prüfung und Röntgen; auch die Grenzen des ESP32-Moduls fehlen |
| [K-043] | B17.4 | sicher | Zwei Teilenummern der Werksstückliste gibt es nicht: C245 (GRM31A5C3A102JW01D) und D64 (BAT46WS-E3-08) |
| [K-044] | B17.4 | sicher | Stücklisten nennen weder Hersteller noch Ersatz: Unter sieben Nummern gibt es fremde Teile, an U30 mit 6,8 statt 10 V, am Not-Halt mit ungeprüfter Schwelle |
| [K-045] | B17.4 | sicher | Platine mit den festgelegten Nummern nicht vollständig bestellbar: 14 weitere Teilenummern am 22.12.2026 ohne ausreichenden Bestand, kein Ersatz freigegeben |
| [K-046] | B17.7 | sicher | An J3 bis J24 und an den Messpunkten stehen weder Funktion noch Spannung noch Polung, und eine Bestückungszeichnung fehlt |
| [K-047] | B19.1 | sicher | Fünfzehn Teile lassen sich um 180 Grad verdreht bestücken, ohne dass ein Prüfschritt es zeigt; bei U51 bleibt der Hardware-Watchdog unbemerkt wirkungslos |
| [K-048] | B02.7 | wahrscheinlich | Ladeleitung liegt außerhalb der Akkusicherung und steht voraussichtlich auch bei ausgeschaltetem Roboter unter Spannung |
| [K-049] | B03.3 | wahrscheinlich | Die Taster-Ader an J20 verträgt keine Akkuspannung: 42 V zerstören die Schutzdiode D407 und die Wecklogik, ein Tastendruck schließt dann den Akku kurz |
| [K-050] | B03.3 | sicher | Berührt die Sensorversorgung an J24 die Ladeleitung, gelangt die Akkuspannung rückwärts über U401 in die 3,3-V-Schiene und zerstört die Logik |
| [K-051] | B03.4 | sicher | T3 und T5 nennen keine Sollfenster; eine durch Teilschluss oder falschen Widerstand halb ausgefallene Schutzstufe besteht die Prüfung |
| [K-052] | B04.7 | wahrscheinlich | Offene Schutzdiode D1 bleibt unbemerkt; schon das nächste Anstecken des Akkus bringt rund 110 V an U1 |
| [K-053] | B04.4 | sicher | Schutzstufen von U1 können stumm ausfallen; für den Nachweis an der fertigen Platine fehlt ein Verfahren |
| [K-054] | B05.8 | wahrscheinlich | Source-Anschlüsse der Gate-Treiber U2 und U1 hängen an Ketten einzelner Vias: Reißt eine, kann der Treiber sein Gate nicht mehr abschalten |
| [K-055] | B05.2 | sicher | Viele einzelne Bauteil- oder Lötfehler schalten Schutzstufen des Motion-Gates unbemerkt ab; eine wiederkehrende Prüfung fehlt |
| [K-056] | B05.7 | sicher | Ausgeschaltet heißt nicht spannungsfrei: Akkuseite dauernd an bis zu 42 V, Motion-Bus bis rund 4 Minuten geladen, ohne Aufdruck und Arbeitsregel |
| [K-057] | B06.2 | sicher | Akkusicherung und BMS sind nicht festgelegt; übliche 60-A-Sicherungen sind nur bis 32 V zugelassen |
| [K-058] | B06.2 | verdacht | Keine Unterlage verbietet, das Minus der Ladeleitung mit dem Roboter-Minus zu verbinden; je nach BMS wäre damit der Überladeschutz überbrückt |
| [K-059] | B06.3 | wahrscheinlich | Der XLR-Ladestecker passt auch zu Ladegeräten mit 54,6 V |
| [K-060] | B07.3 | sicher | Schluss an der Tasterleitung J20 oder offene Lötstelle an U16 schaltet den Roboter von selbst ein; im Betrieb schaltet ein Schluss ihn nach 4–10,6 s hart aus |
| [K-061] | B08.5 | sicher | Kein Kabelplan mit Trennregel: Berührt Akku- oder Ladeplus eine andere Plusleitung, sind Not-Halt oder Ausschalten wirkungslos |
| [K-062] | B08.1 | sicher | Fünf Handlötstellen, an denen eine Lötbrücke unbemerkt eine Schutzfunktion ausschaltet oder den Roboter einschaltet; keine Unterlage verlangt dort eine Messung |
| [K-063] | B09.4 | wahrscheinlich | Anlauf von U3 in den unbekannten PC-Wandler nicht nachgewiesen: Nimmt der Wandler schon in der Rampe Leistung auf, verriegelt U3 nach 2,3 bis 2,9 s |
| [K-064] | B09.4 | wahrscheinlich | Stecken unter Spannung ist nirgends verboten: Ein leerer PC-Wandler an J9 zieht 35 bis 130 A, ein leerer Arm oder Lift am freigegebenen Bus 230 bis 510 A |
| [K-065] | B09.7 | sicher | LED-Leiste hängt ohne Strombegrenzung an den 5 V der Logik: Ein Kurzschluss schaltet den ganzen Roboter ab, ein Teilkurzschluss heizt unbemerkt mit bis zu 36 W |
| [K-066] | B09.1 | wahrscheinlich | Wandler für PC und Lift ohne Vorgabe zu Trennung und Überspannungsschutz: Legiert ihr Schalter durch, liegen bis 42 V am 12-V-PC oder an den 24-V-Hubantrieben |
| [K-067] | B09.6 | sicher | Baugleiche, unkodierte Stecker J7 bis J15: Vier Verwechslungen bleiben beim Einschalten ohne Meldung, darunter ein Bremschopper ohne Widerstandsbank |
| [K-068] | B09.6 | sicher | 5-V-Eingang J11 ohne Verpol- und Überspannungsschutz: Die dafür verlangte Kodierung fehlt, und eine Verpolung würde sie ohnehin nicht verhindern |
| [K-069] | B10.6 | sicher | Kurzschluss von D63 oder der Bankleitung bleibt verborgen, bis der Chopper erstmals schaltet und Q40, D61 und D63 zerstört; in T0 fehlt eine Messung dagegen |
| [K-070] | B11.5 | sicher | Vorgeschlagener Ladestromsensor Pololu 5240 ist laut Hersteller nur für Anwendungen unter 30 V bestimmt, die Ladeleitung führt bis 42 V |
| [K-071] | B13.2 | sicher | Fehlt die Netzbrücke NT10 zwischen Chopper-Masse und Bremsrückleiter, schaltet Q40 dauerhaft ein und verliert seinen Gate-Schutz; einen Ersatzweg gibt es nicht |
| [K-072] | B15.5 | sicher | Verzicht auf Verpolschutz (E6) beruht auf einmaliger Montage; J1 und J2 werden aber mehrfach gelöst |
| [K-073] | B15.4 | sicher | Elkos C312 und C313 stehen auf 42-V-Kupfer, das der Hersteller unter der Dichtungsseite verbietet; nur Schlauch und Lötstopplack trennen den Becher davon |
| [K-074] | B15.2 | sicher | T0 und V1 verlangen Kurzschlussfreiheit, nennen aber keine Messstellen und Sollwerte; Lötbrücken, die eine Schutzfunktion aufheben, bleiben unbemerkt |
| [K-075] | B18.2 | sicher | Für A3 fehlt eine Montageanleitung: Ohne Gegenhalten überlastet das Anziehen der M5-Schrauben die Einpressstifte, und J2 ist gerade nicht erreichbar |
| [K-076] | B18.2 | wahrscheinlich | M5-Klemmen J1 bis J6: Schrauben fehlen in allen Stücklisten, und mit der vorgeschriebenen glatten Scheibe geht die Vorspannung großenteils verloren |
| [K-077] | B18.2 | sicher | Ecke unten rechts ohne Stütze und Abstandshalter ohne Längenangabe: Beim Stecken an J24 kann ein Stift des Motion-Busses den Träger berühren |
| [K-078] | B18.1 | sicher | Kupferfreier Ring der Befestigungslöcher ist kleiner als eine M3-Scheibe: An H9 kann eine Metallschraube CHOP_DRAIN mit der Logikmasse verbinden |
| [K-079] | B19.3 | sicher | Prüfstand-Anleitung ohne Prüfung von Spannung und Polarität am Kabelende, ohne Überspannungsgrenze und ohne Sollströme vor dem ersten Einschalten |
| [K-080] | B19.2 | sicher | Erster Einschaltvorgang des Hauptpfads läuft unbeobachtet: T2 ist im Ablauf nicht eingeordnet, T1 braucht den Hauptpfad schon vorher, eine Trennstelle fehlt |
| [K-081] | B19.1 | sicher | Signale, die T1 bis T3 und die Annahmenliste zu messen verlangen, haben keinen Messpunkt; drei vorhandene Messpunkte zeigen ohne Pull-up nichts an |
| [K-082] | B19.1 | sicher | Messpunkte liegen 1,0 bis 2,6 mm neben fremden Anschlüssen; ein Abrutscher legt 42 V an die Motion-Steuerung oder 5 V an den ESP32 oder schaltet den Roboter ab |
| [K-083] | B19.1 | wahrscheinlich | Shunt-Messleitungen enden ungeschützt an TP3, TP4, TP7 und TP8: Ein Masseschluss dort nimmt Motion-Gate oder Hauptschalter unbemerkt den Überstromschutz |
| [K-084] | B19.1 | sicher | Bootstrap-Spannung ohne Messpunkt: Ein Abrutscher am naheliegenden C9 speist den Motion-Bus am Schalter vorbei, und der Not-Halt wirkt auf diesen Weg nicht |
| [K-085] | B19.3 | sicher | T2 und V3 verlangen Messungen mit Bezug auf 42 V; die Masseklemme des vorgesehenen Oszilloskops schließt den Akku dabei über Schutzleiter und USB kurz |
| [K-086] | B04.4 | sicher | Teilkurzschluss zwischen Hauptschalter und Abgängen wird nicht abgeschaltet: Hardware löst erst ab 59 bis 105 A aus, die Firmware stoppt nur die Antriebe |
| [K-087] | B04.6 | sicher | Defekte Rückstromsperre bleibt unbemerkt: Die Firmware wertet negativen Akkustrom nicht aus, obwohl BAT-003 Rückspeisung verbietet |
| [K-088] | B04.9 | sicher | Fehlende Gate-Spannung am Hauptschalter bleibt unbemerkt; ein MOSFET erreicht bei 50 A nach 11 bis 16 s 175 °C |
| [K-089] | B04.8 | sicher | Hauptschalter öffnet nicht und niemand meldet es, obwohl er der zweite Abschaltweg der Antriebe ist |
| [K-090] | B05.2 | sicher | Überstrom am Motion-Gate wird nur 0,26 ms lang gemeldet: Die Firmware fragt alle 10 ms ab, verpasst die Ursache und nennt eine Unterspannung „Überstrom“ |
| [K-091] | B05.7 | sicher | Nachlauf: Nach dem Öffnen des Motion-Gates laufen die Antriebe aus den Kondensatoren weiter |
| [K-092] | B05.8 | sicher | Motion-Bus wird nach der Freigabe nicht überwacht: Kontaktfehler an R34 oder U2 überlasten Q7/Q8, kurze Aussetzer schalten die Antriebe von selbst wieder ein |
| [K-093] | B05.1 | sicher | Ausfall von C400, R400 oder R416 am Motion-Gate bleibt unbemerkt: Einschaltrampe oder Unterspannungsabschaltung fehlen |
| [K-094] | B06.4 | sicher | Einbruch-Stopp kommt unter Last vor der Stufe „Herunterfahren“: Schon ab 6,25 A Akkustrom fallen bei schwachem Akku die Arme, statt abgelegt zu werden |
| [K-095] | B06.4 | sicher | Einschalten mit schwachem Akku: Die Firmware prüft die Spannung nicht und trennt den Rechner nach 15 s hart; bei noch weniger Spannung bleibt alles stumm |
| [K-096] | B06.2 | sicher | Niemand begrenzt Akkustrom und Gelenkmoment: weder die Robotersoftware noch eine Grenze im Gelenk |
| [K-097] | B06.2 | sicher | Überstrom- und Kurzschlussstufen von Motion-Gate und Hauptschalter überlappen; der Rechner kann mit ausgehen |
| [K-098] | B06.3 | sicher | Ein einziger Fehler nimmt Bremschopper und 46-V-Abschaltung zugleich weg; der als Restschutz genannte Überspannungsschutz des Hauptschalters hilft dann nicht |
| [K-099] | B06.2 | wahrscheinlich | Das Gelenk RS00 hält sein Nennmoment im Stillstand nicht dauernd: Bei 5 Nm schaltet es nach 110 s ab, dauernd sind nur 3,6 Nm mit Kühlplatte erlaubt |
| [K-100] | B06.2 | sicher | Strom-Stopp der Firmware (50 A, 2 s) greift nur bei gleichmäßigem Strom: Ein einziger Messwert unter der Schwelle startet die Zeit neu |
| [K-101] | B07.8 | wahrscheinlich | Nach Absturz oder Software-Neustart behält der ESP32 seine Ausgänge: Das Motion-Gate bleibt 0,4 bis 1,3 s unüberwacht offen, die Unterlagen sagen das Gegenteil |
| [K-102] | B07.4 | sicher | Der einzige Bedienknopf hält den Roboter nicht an: Nach kurzem Druck fahren die Arme noch bis zu 10 s weiter, auch wenn eine Person eingeklemmt ist |
| [K-103] | B07.4 | sicher | Wer den Taster zum Ausschalten festhält, trennt nach 4 bis 10,6 s die ganze Versorgung, während die Arme noch in die Ablage fahren; eine Warnung fehlt |
| [K-104] | B08.2 | sicher | Der Stopp einer Person hält nicht: Nach Not-Halt, Funk-Not-Halt oder Stopp auf der Service-Seite darf Software sofort wieder freigeben |
| [K-105] | B08.6 | wahrscheinlich | Nach einem Stopp kann ein alter Auftrag anlaufen, sobald jemand auf der Service-Seite freigibt |
| [K-106] | B08.6 | sicher | Software darf Fehler selbst quittieren und beliebig oft neu freigeben; die Ruhestromprüfung schützt dann nicht |
| [K-107] | B08.6 | sicher | Service-Seite lehnt „Sofort stoppen“ nach acht Stunden ohne Anfrage ab, zeigt aber weiter Live-Werte |
| [K-108] | B08.6 | sicher | Service-Seite zeigt im Funkloch alte Werte als aktuell, und der Stopp geht unbemerkt verloren |
| [K-109] | B08.5 | wahrscheinlich | RS485-Bruch: Fahrantrieb und Lift laufen mit der letzten Drehzahl weiter |
| [K-110] | B08.5 | wahrscheinlich | Not-Halt befreit niemanden: Lift und Fahrwerk halten stromlos fest, eine Handlösung ist nicht vorgesehen |
| [K-111] | B08.5 | sicher | Erkannter Defekt des Motion-Schalters ist nach einem Neustart vergessen, und im gesperrten Zustand prüft nichts den Motion-Bus |
| [K-112] | B08.5 | sicher | Der Not-Halt an J22 ist einkanalig: 13 bis 14 Einzelfehler heben ihn unbemerkt auf oder machen ihn unsicher; das festgehaltene Restrisiko nennt nur zwei |
| [K-113] | B08.5 | sicher | Die verlangte unabhängige Trennung des Akkus vor Versuchen mit Antrieben ist nicht umgesetzt: Der Prüfplan lässt J22 allein genügen, und ein Bauteil fehlt |
| [K-114] | B08.1 | sicher | Schluss oder Nässe zwischen den Adern der Stopp-Schleife hält die Freigabe trotz gedrücktem Not-Halt; für beide Taster ist keine Schutzart festgelegt |
| [K-115] | B08.1 | wahrscheinlich | J22 verträgt keine Fremdspannung: 42 V auf einer Ader zerstören die Schutzdioden und U61 und können den Not-Halt überbrücken |
| [K-116] | B08.3 | sicher | Fällt die Hardware-Löschkette der Freigabe aus, merkt es niemand: Die Firmware vergleicht Schleife und Latch nicht, das Latch bleibt beim Software-Stopp gesetzt |
| [K-117] | B08.5 | wahrscheinlich | Geht ein einzelner Fahrantrieb in Alarm, treibt der andere weiter und dreht den Roboter um das blockierte Rad; kein Vertrag verlangt, beide anzuhalten |
| [K-118] | B09.2 | wahrscheinlich | Nach einem Stopp aus hohem Strom oder einem Armkurzschluss bleiben PC- und 5-V-Abgang 0,7 bis 9 ms stromlos; der Rechner kann entgegen E4c hart ausgehen |
| [K-119] | B09.5 | verdacht | Kein Schutz gegen Rückstrom: Ein Kurzschluss an einer Armklemme treibt 53 bis 200 A aus dem PC-Wandler rückwärts durch die für 6 A gebaute eFuse U3 |
| [K-120] | B10.6 | sicher | Wirkungsloser Bremschopper bleibt unbemerkt: „Bereit“ prüft Bank und Transistor nicht, die zugesagte Firmware-Prüfung fehlt, T5 lässt den 46-V-Nachweis offen |
| [K-121] | B10.6 | sicher | Ein Wackelkontakt am Bankfühler J14 schaltet den Bremschopper genau dann ab, wenn das Motion-Gate öffnet: Bremsenergie findet keinen Abnehmer mehr |
| [K-122] | B10.6 | sicher | Berührt die Fühler-Rückleitung (J14 Ader 2) die geschaltete Bankklemme, ist die Bremsbank dauernd ein und ihre Temperaturabschaltung zugleich wirkungslos |
| [K-123] | B10.6 | wahrscheinlich | Die 10-V-Schiene der Chopper-Steuerung ist weder nach oben begrenzt noch überwacht: „Bereit“ steht bei voller Busspannung ebenso wie bei nur 2,4 V |
| [K-124] | B10.6 | wahrscheinlich | Taktet die überlastete 10-V-Versorgung, fehlt der Chopper immer wieder für 30 bis 100 ms; die Firmware meldet es nie, weil sie 300 ms am Stück verlangt |
| [K-125] | B10.6 | sicher | Rückfallebenen des Choppers (46 V, Temperatur, Meldekette, Bereitmeldung) können unbemerkt ausfallen: Eine wiederkehrende Prüfung fehlt, auch in der Firmware |
| [K-126] | B10.6 | sicher | Löst sich der Bankfühler an J14 oder hat sein Kontakt mehr als rund 1 kΩ, ist die einzige Temperaturabschaltung der Bremsbank ohne Meldung weg |
| [K-127] | B10.4 | sicher | Montagevorgaben der Bremsbank fehlen dort, wo eingekauft und gebaut wird: hitzefeste Leitung, passende Kabelschuhe, Abstand zu gedrucktem Kunststoff |
| [K-128] | B11.3 | sicher | Motion-Strom am ESP32 nur auf ±5,5 A genau: Die Ruhestromprüfung mit 12 A, einziger Schutz gegen schleichende Leitungsfehler, löst bei 6,6 bis 17,6 A aus |
| [K-129] | B11.4 | sicher | Abgerissener Temperaturfühler TH20 oder TH21 gilt meist als gültige Messung von −17 bis −50 °C; der Fühler an J15 wird gar nicht geprüft |
| [K-130] | B11.3 | sicher | Messwerte werden nur auf Lesbarkeit geprüft: Fällt ein Kanal auf 0 oder bleibt er stehen, versagen 50-A-Stopp und Unterspannungsstufen ohne Meldung |
| [K-131] | B12.3 | wahrscheinlich | CAN-Bruch auf der Armseite stoppt die Gelenke nicht |
| [K-132] | B12.3 | sicher | CAN-Abschluss ist keinem Teil zugeordnet; die Prüfstand-Anleitung behauptet, die PMU schließe den Bus ab, dort ist der Abschluss aber unbestückt |
| [K-133] | B13.1 | wahrscheinlich | CAN-Masse verbindet beide Arme direkt: Bei gelöstem Arm-Minus fließt der Armstrom über dünne Adern |
| [K-134] | B14.5 | sicher | Abgänge J3, J5, J7 und J8 ohne Leitungsschutz: Fehlerströme zwischen rund 13 und 50 A schaltet während einer Bewegung keine Stufe ab |
| [K-135] | B14.3 | wahrscheinlich | Zwischen 50 und 64 A schützt bei engem Einbau oder warmer Luft nur die Firmware die Platine vor Überhitzung; die Hardware-Abschaltung über Q11 kommt zu spät |
| [K-136] | B14.3 | wahrscheinlich | Eine gerissene oder schlechte Lötstelle an RSH1 oder RSH2 überhitzt unbemerkt: 1 mΩ ergibt bei 50 A rund 160 bis 175 °C, und kein Messwert zeigt es an |
| [K-137] | B18.4 | sicher | Armkabel J3 bis J6: Richtung und Form der Kabelschuhe fehlen; gerade Schuhe außen sind an J6 versperrt und liegen an J5 nur 3 mm über der Schraube in H2 |
| [K-138] | B19.2 | sicher | Anleitung zum Einlernen der Akkukapazität führt planmäßig zu fallenden Armen: Der vorgeschriebene Lauf endet erst mit dem Herunterfahren bei leerem Akku |
| [K-139] | B19.1 | sicher | Kein Prüfschritt der Inbetriebnahme zeigt, dass Not-Halt und Watchdog in der Hardware wirken; die Firmware sperrt im selben Moment und verdeckt einen Ausfall |
| [K-140] | B19.2 | sicher | Abschluss von Stufe B setzt Prüfeinstellungen und Prüfhilfen nicht zurück; ein vergessener Widerstand an J14 macht die Temperaturabschaltung der Bremsbank blind |
| [K-141] | B20.5 | sicher | Bei leerem Akku (Stufe 3) und bei 80 °C sperrt die Firmware die Antriebe sofort, statt erst die Arme abzulegen; die Arme fallen |
| [K-142] | B20.2 | sicher | Ein Freigabebefehl während des Starts der PMU wird ohne Prüfung der Sperrgründe angenommen und ausgeführt, obwohl Linux ihn schon als gescheitert meldet |
| [K-143] | B20.2 | sicher | Eine hängende Regelaufgabe startet nicht neu: Der Task-Watchdog meldet nur seriell, Akku- und Temperaturüberwachung fallen still aus, der Streifen bleibt grün |
| [K-144] | B20.2 | wahrscheinlich | Linux-Dienst: Ein Sendefehler am CAN beendet das Lebenszeichen endgültig |
| [K-145] | B20.2 | sicher | Linux-Dienst: Nichts verhindert zwei Melder oder zwei sendende Programme zugleich |
| [K-146] | B20.2 | sicher | Ausfall der Bewegungssteuerung oder der Auftragsebene bleibt unbemerkt, die Antriebe bleiben freigegeben |
| [K-147] | B20.6 | wahrscheinlich | Fahrantrieb und Lift kommen in keinem Vertrag vor; „Antriebe aus“ gilt nur für CAN |
| [K-148] | B20.5 | sicher | Fünf der sechs Bitten der PMU an Linux haben keinen Empfänger |
| [K-149] | B20.2 | wahrscheinlich | Jeder Stopp ist für die Antriebe ein Stromausfall: Grenzen, Überwachung und Nullbezug sind danach weg |
| [K-150] | B20.2 | verdacht | Armgelenke 2 und 3 können mit zusätzlicher Untersetzung nach einem Stopp ihre eindeutige Stellung verlieren |
| [K-151] | B20.5 | sicher | Harmlose Ereignisse am Rechner enden als Sofort-Stopp, und die Arme fallen |
| [K-152] | B20.2 | sicher | Geordneter Stopp glaubt dem Kennzeichen „Arme abgelegt“ ungeprüft und wartet nicht auf den Stillstand |
| [K-153] | B20.6 | sicher | Prüfung des Motion-Schalters übersieht teilweise durchlegierte MOSFETs, geht durch eine neue Freigabe verloren und trennt erst nach 7 s |
| [K-154] | B20.6 | sicher | Ausfall des INA228 wird als defekter Motion-Schalter gewertet und schaltet den Roboter ab |
| [K-155] | B20.3 | sicher | Erlaubte Abgleichwerte heben Ruhestromprüfung, Schalterprüfung, Überspannungsstopp, Temperaturstufen und Ladesperre auf, ohne Rückfrage oder Warnung |
| [K-156] | B20.3 | sicher | Feste Grenzen der Schutzwerte ohne Zuschlag für den Messfehler: ov_stop_mv, idle_current_ma, Schalterprüfung, Quellwiderstand und t_shutdown_dc |
| [K-157] | B20.2 | sicher | Eine Freigabe der Antriebe endet nie von selbst und ist am Roboter nicht zu erkennen: READY leuchtet mit gesperrten und mit scharfen Antrieben gleich grün |
| [K-158] | B09.3 | sicher | Verlieren die eFuses U3 oder U4 ihre Schutzwirkung, bemerkt es niemand; Kontrolle nach einem Kurzschluss und wiederkehrende Prüfung fehlen |
| [K-159] | B11.5 | sicher | Laden mit Kabel: Die Fahrsperre erkennt nur Strom durch den Sensor, nicht das gesteckte Kabel |
| [K-160] | B11.4 | wahrscheinlich | Die Akkutemperatur misst niemand: Nach einer Fahrt in warmer Luft ist der Akku wärmer als die 45 °C, bis zu denen er geladen werden darf |
| [K-161] | B11.5 | sicher | Das Laden überwacht im Roboter niemand: keine Grenze für Zeit, Spannung oder Temperatur, unter 43,5 V keine Meldung; Daten zum Überladeschutz des BMS fehlen |
| [K-162] | B14.3 | wahrscheinlich | Keine Vorgabe für die Wärmeabfuhr: Im geschlossenen Gehäuse wird die Luft an der Platine beim zügigen Arbeiten 34 bis 67 °C warm, gerechnet ist mit 40 °C |

## Niedrig (141)

| Befund | Prüfpunkt | Sicherheit | Titel |
|---|---|---|---|
| [K-163] | B03.4 | sicher | Stützkondensatoren an U1, U3 und U4 und der Ladungspumpenkondensator C2 liegen unter der TI-Empfehlung |
| [K-164] | B03.7 | sicher | Vertauschte Teile gleicher Bauform bleiben unbemerkt: Keine Unterlage nennt die Aufdrucke von Q1 bis Q10; R26, R31, C5 und C12 tragen gar keinen |
| [K-165] | B03.7 | sicher | Neun Teilenummern laufen aus oder sind nicht für neue Entwürfe empfohlen (acht Murata-Typen und Q43); freigegebene Zweitnummern fehlen |
| [K-166] | B05.3 | wahrscheinlich | U2: Spannung zwischen CS+ und CS− liegt bei Stopps ab rund 15 bis 25 A kurz außerhalb von ±0,3 V |
| [K-167] | B07.2 | sicher | Ein zweiter Startversuch innerhalb von 5 s bekommt nur den Rest des Startfensters und scheitert oft |
| [K-168] | B09.6 | sicher | Überspannung auf der 5-V-Schiene: U12 verträgt 6 V, der Wandler schaltet erst bei 5,75 bis 7 V ab; ob die Antriebe dann gesperrt bleiben (E5), ist nicht belegt |
| [K-169] | B10.6 | sicher | Einzelne Vias und 0,2-mm-Bahnen tragen je zwei Schutzfunktionen: Reißt eine, fallen Chopper und 46-V-Stufe oder die Meldungen des Motion-Gates gemeinsam aus |
| [K-170] | B10.2 | verdacht | Beim Hochlauf des Motion-Busses kann ein Fehlimpuls der Chopper-Steuerung die Freigabe löschen, weil U36 seinen Ausgang erst ab 0,8 V sicher hält |
| [K-171] | B11.4 | sicher | TH20 und TH21 haben silberhaltige Anschlüsse: Murata schließt Dauerbetrieb unter Spannung bei Wärme aus und verlangt eine Absicherung gegen Fühlerfehler |
| [K-172] | B12.2 | sicher | Die Firmware stoppt oder fährt herunter, sobald ein einziger Abtastwert Hauptfehler oder Tastendruck meldet; der Eingang IO35 hat dazu keine Pegelreserve |
| [K-173] | B12.5 | wahrscheinlich | I²C-Bus zum INA228 läuft mit 400 kHz ohne zugesicherte Zeitreserve (48 cm Leitung, 4,7 kΩ); ein Kabel an J23 überschreitet die Grenzen deutlich |
| [K-174] | B13.2 | wahrscheinlich | Nur 0,15 mm unter den ungeschalteten Akkuflächen liegt LOGIC_GND: Ein Isolationsfehler dort zerstört die Steuerung, bevor die Akkusicherung öffnet |
| [K-175] | B13.1 | sicher | Falsch angebundene Masse und abgetrennte Kupferinseln bemerkt keine Prüfung: Massestücke stehen in der Ausnahmegruppe, Vias werden ohne Inselprüfung gesetzt |
| [K-176] | B15.1 | sicher | Abstände stützen sich auf die abgelöste IPC-2221B; die geltende Ausgabe C verlangt unter Lötstopplack 0,30 mm, 16 Stellen an 42 V haben 0,20 bis 0,30 mm |
| [K-177] | B16.3 | wahrscheinlich | Ableitung des CAN-Schirms: Werte zu schwach, Bauteile zu weit weg, Auflage am Rahmen nicht festgelegt |
| [K-178] | B16.1 | sicher | Fünf nicht zugesicherte Eigenschaften von U1 bis U4, D1 und D2 entscheiden über Layoutänderungen, werden aber erst an der fertigen Platine gemessen |
| [K-179] | B17.4 | sicher | Drehlagen sind für den Bestücker nicht festgelegt; D1 und D2 heißen „bidirectional“, schließen um 180 Grad gedreht aber Akku oder Systembus kurz |
| [K-180] | B17.1 | sicher | Bestelltext nicht auf Machbarkeit abgefragt: Laminat mit Tg 125 bis 135 °C ist bei PCBWay vierlagig kein Standard, die Preisabfrage rechnet mit anderen Werten |
| [K-181] | B17.1 | sicher | Bestelltext ohne Abnahmeklasse, elektrische Prüfung, Verzugsgrenze und Mindestabstand am fertigen Stück; Netzbrücken NT1 bis NT10 sind nicht erwähnt |
| [K-182] | B17.6 | sicher | 18 Bohrungen mit 0,20 mm in den Masseflächen von U10 und U30 passen nicht sicher zur Mindestdicke von 1,60 mm für die Einpressklemmen |
| [K-183] | B17.6 | sicher | Lötstoppöffnungen sind ohne Überstand gezeichnet (1:1 zum Pad); der Bestelltext sagt nicht, ob und wie weit der Fertiger sie aufweiten darf |
| [K-184] | B17.5 | wahrscheinlich | 17 kleine SMD-Bauteile liegen mit einer Seite ohne Wärmefalle in großen 70-µm-Flächen, darunter R24, R29, R33 und R64 |
| [K-185] | B17.6 | sicher | Vier Layoutstellen, die ein Fertiger voraussichtlich beanstandet: Via an J22.1, zu enge Spalte, ungeteilte Paste an D1 und D2, Vias in fünf Messpunkten |
| [K-186] | B17.3 | sicher | Skripte für das Bestellpaket lassen falsche Angaben durch: feste Zahlen im Bestelltext, Bohrköpfe und Jobdatei ungeprüft, Bericht nicht an Dateien gebunden |
| [K-187] | B17.7 | sicher | Transportrand und größtes Bestückungsmaß sind nicht geklärt: Kupfer reicht bis 1,0 mm an die Kante, und PCBWay nennt an zwei Stellen 250 × 500 mm als Grenze |
| [K-188] | B17.7 | sicher | Bestückungsdruck führt an der Freigabe des Hauptschalters in die Irre: „C6“ steht neben R29, „R29“ unter C7; knapp 50 Bezeichner sitzen ähnlich falsch |
| [K-189] | B17.7 | sicher | Platine trüge dauerhaft den Aufdruck „DRAFT - NOT RELEASED“; 71 Bezeichner und alle Umrisslinien sind mit 0,12 mm dünner, als die Fertiger verlangen |
| [K-190] | B03.3 | sicher | Für die CAN- und Hall-Stecker ist Leitung vorgesehen, die für den Crimpkontakt zu dick ist |
| [K-191] | B04.9 | verdacht | Die Freigabeleitung MAIN_EN des Hauptschalters ist 130 mm lang, hochohmig und ungefiltert: Ein Kurzschluss zieht sie kurz unter die Abschaltschwelle |
| [K-192] | B05.8 | sicher | Gate-Ansteuerung des Motion-Schalters ist so hochohmig, dass ein Leckpfad von 1,3 bis 1,6 MΩ nach Masse Q7 bis Q10 in den Linearbetrieb bringt |
| [K-193] | B07.1 | wahrscheinlich | Weck-Logik an AON_3V3 ohne Überspannungsbegrenzung: Bricht R202 oder legiert der Regler U15 durch, liegen 16 Logikbausteine über ihrem Grenzwert von 6,5 V |
| [K-194] | B07.5 | sicher | Vier Schutzfunktionen der Wecklogik können unbemerkt ausfallen; die Prüfstand-Anleitung prüft davon nur den langen Tastendruck |
| [K-195] | B07.6 | sicher | Steht die 3,3 V schon vor dem Tastendruck an, ist der Speicher für 3,3-V-Einbrüche nicht scharf: Der Abnahmetest prüft nichts, ein schneller Neustart bricht ab |
| [K-196] | B09.4 | wahrscheinlich | 5-V-Zweig: Bei vollem Akku und warmer Platine läuft U4 nur mit kleiner Startlast sicher hoch, weil der Wandler schon mitten in der Einschaltrampe startet |
| [K-197] | B09.5 | sicher | Trennt U3 oder U4 einen Kabelkurzschluss, fällt der Ausgang auf −1,9 bis −3,4 V, anfangs kurz auf −4 bis −8 V; zulässig sind −0,3 V |
| [K-198] | B09.4 | sicher | Vier unbekannte Werte an Akkuschleife und Wandlereingängen bestimmen die Abhilfen von neun Befunden; vor der Bestellung verlangt sie keine Messliste |
| [K-199] | B09.6 | sicher | 5-V-Wandler DDR-30L-5: Laut Einbauanleitung dürfen Primär- und Sekundärseite nicht verbunden sein, die Platine verbindet beide Minusleiter |
| [K-200] | B11.5 | sicher | Der Nullabgleich des Ladestromsensors wird ab ±40 mV abgelehnt, gerade wenn er nötig ist; Schritt B6 der Prüfstand-Anleitung scheitert auch an gesunder Platine |
| [K-201] | B12.6 | wahrscheinlich | Reißt der einzige Masseanschluss des 3,3-V-Reglers U12 oder legiert U12 durch, liegen rund 4,9 V am ESP32 (höchstens 3,6 V), und nichts erkennt es |
| [K-202] | B12.5 | sicher | Service-Stecker J21 und I²C-Stecker J23 führen ohne Schutzdioden und Vorwiderstände auf ESP32 und INA228, und für J23 fehlt eine Nutzungsregel |
| [K-203] | B13.2 | sicher | Bricht die Netzbrücke NT9, erscheint der Motion-Strom ohne Meldung um 17 bis 45 A zu klein; die Ersatzdioden D411 bis D414 sitzen anders als entschieden |
| [K-204] | B14.7 | sicher | Lötvorschrift für die 19 Handlötteile fehlt: An C3.2 und 16 weiteren Stiften in schweren Kupferflächen drohen kalte Lötstellen |
| [K-205] | B17.8 | sicher | Einpressvorschrift ohne Höchstkraft, Luftspalt und Hubgeschwindigkeit, obwohl Würth diese Werte veröffentlicht |
| [K-206] | B18.4 | sicher | Berührschutz an Klemmen und Platine: Für Isolierkappen und Abdeckung fehlen Maße und Temperatur, und die Klemmen J3 bis J6 sind nicht vorgesehen |
| [K-207] | B18.1 | sicher | Die zehn Befestigungslöcher lassen M3-Schrauben nur rund 0,1 mm Spiel: Mit festen Gewinden im Träger passen sie selten alle |
| [K-208] | B18.3 | sicher | C3 am Überstrom-Zeitglied des Hauptschalters hält nur an seinen zwei Drähten; Kleber oder Halter sind nur für C312, C313 und D63 vorgesehen |
| [K-209] | B19.2 | sicher | Die gesperrte Anforderung „keine Rückspeisung in den Akku“ (BAT-003) stützt sich auf einen Prüfschritt, den es nicht gibt |
| [K-210] | B19.3 | sicher | Prüfstand-Anleitung kündigt erwartbare Schutzmeldungen nicht an, verschweigt den nötigen Fühler an J14 und erkennt einen stummen INA228 nicht |
| [K-211] | B01.6 | sicher | Nachweise zum Bremswiderstand rechnen noch mit 2 × 10 Ω statt 2 × 8,2 Ω: Die Zeittafel für den ersten Chopper-Versuch erlaubt 22 % zu viel Energie |
| [K-212] | B03.3 | sicher | Schutzdioden D2, D60 und D61 haben 43 V Stehspannung, genau die Einschaltschwelle des Choppers: Beim kräftigen Bremsen arbeiten sie darüber |
| [K-213] | B04.5 | wahrscheinlich | Unterspannung am Hauptschalter: Der Leckstrom von C6 hebt die Schwelle an, und ein Einbruch auf 25 V wird typisch nur 0,35 s statt 0,5 s überbrückt |
| [K-214] | B05.8 | verdacht | Kurzschluss von C9, C29 oder zwischen U2.12 und U2.13 im Betrieb: Ob U2 das Motion-Gate dann noch abschaltet, ist nicht belegt |
| [K-215] | B06.6 | sicher | Parametergrenzen lassen zu späte Software-Stopps zu: Strom-Stopp bis 56 A und 10 s, Quellwiderstand bis 300 mΩ, falsche Filterzeit im Vertrag |
| [K-216] | B06.4 | sicher | Abschaltschwellen von Motion-Gate (28,35 bis 30,14 V) und Hauptschalter (28,03 bis 30,46 V) überlappen; hängt die Firmware, kann der Rechner zuerst ausgehen |
| [K-217] | B06.1 | sicher | Bremswiderstände an J15: Die Warnung bei 100 °C kommt meist erst nach der Abschaltung bei rund 84 °C und bewirkt nichts; wahre 80 °C erscheinen als 92 °C |
| [K-218] | B07.4 | sicher | Herunterfahren: Fristen passen nicht zusammen, und der Halt der Antriebe wird nicht nachgewiesen |
| [K-219] | B07.2 | wahrscheinlich | Einrichtung des Rechners: Start bei Spannungswiederkehr, Recht zum Ausschalten und Ruhezustand sind nicht festgelegt |
| [K-220] | B08.5 | sicher | Das Beispielprogramm im RS00-Handbuch hat V_MIN = V_MAX = 33: Wörtlich übernommen befiehlt es auf üblichen Prozessoren immer −33 rad/s |
| [K-221] | B10.3 | wahrscheinlich | D61 leitet voraussichtlich bei jedem Abschalten von Q40; das Abnahmekriterium „im normalen Chopperbetrieb leitet keine Schutzdiode“ ist so nicht erfüllbar |
| [K-222] | B10.4 | sicher | Die Grenze „höchstens 8,6 A Rückspeisung“ steht in keiner Anforderung und keinem Vertrag; beim größtmöglichen gemeinsamen Bremsen reicht die Bremsbank nicht |
| [K-223] | B10.7 | verdacht | Beim Auslaufen der Chopper-Versorgung kann U32 für Millisekunden „Fühler offen“ melden; die Firmware verlangt dann eine Quittung für einen Scheinfehler |
| [K-224] | B11.5 | sicher | Fehlt das Signal des Ladestromsensors (J24), sperrt die Firmware die Antriebe: beim Kabelbruch sofort mit fallenden Armen, beim Betrieb ohne Sensor dauernd |
| [K-225] | B12.3 | sicher | Gelenke im MIT- oder CANopen-Betrieb treffen die CAN-Kennungen der PMU; das private Protokoll ist nicht vorgeschrieben |
| [K-226] | B12.3 | sicher | RS485-Leitungen zu Fahrantrieb und Lift ohne Vorgabe zu Abschluss, Bezugsleiter und Schirm |
| [K-227] | B12.3 | sicher | Vergabe der Kennungen für zwölf CAN-Gelenke und vier RS485-Motoren vor dem Zusammenschalten ist nirgends beschrieben |
| [K-228] | B13.1 | wahrscheinlich | Bezug des Metallgestells ist nicht festgelegt, und keine Prüfung sucht am eingebauten Kabelbaum nach Schlüssen gegen das Gestell |
| [K-229] | B14.3 | wahrscheinlich | Temperaturstufen der Firmware begrenzen den Dauerstrom eingebaut auf typisch 46 A (22 bis 57 A); 45 A normal und 50 A dauernd sind damit nicht gesichert |
| [K-230] | B16.2 | sicher | Für die Armkabel verlangt keine Unterlage, Plus- und Minusleiter eines Arms gemeinsam zu führen |
| [K-231] | B18.2 | sicher | Phoenix-Leistungsstecker J7 bis J12, J14, J15 und J18: Die vom Hersteller vorgesehenen Schraublöcher fehlen, Kabelzug geht allein in die Lötstifte |
| [K-232] | B18.2 | sicher | Für die Leitungen über Lift und Gelenke fehlen Angaben zu biegefester Ausführung, Biegeradius und Führung |
| [K-233] | B20.2 | sicher | Kurze Störungen am INA228 sperren die Antriebe oder verzögern Strom-Stopp und Unterspannungsstufen: Der Treiber wartet 1 s, und niemand meldet die Fehler |
| [K-234] | B20.3 | sicher | Parameterregeln verlangen keine Mindestabstände: Erlaubte Werte machen aus dem geordneten Stopp einen Sofort-Stopp, sperren dauernd oder füllen das Protokoll |
| [K-235] | B20.3 | sicher | „Startwerte laden“ und „Zurück zum Gespeicherten“ ändern Schutzgrenzen trotz Sperrschalter bei laufenden Antrieben; „Startwerte laden“ löscht auch den Abgleich |
| [K-236] | B20.2 | sicher | Motion-Gate ist erst 0,4 bis 1,8 s nach dem Systembus bereit, die Freigabe schon nach 0,5 s erlaubt: Am Prüfstand folgt der falsche Fehler „läuft nicht hoch“ |
| [K-237] | B20.2 | wahrscheinlich | Löschen im Flash hält die Regelung an: Beim Speichern einer Aufzeichnung liegen bis zu 150 statt 10 ms zwischen zwei Schritten, der Watchdog kann auslösen |
| [K-238] | B20.2 | sicher | Zu viele Speicher- oder Parameterbefehle über CAN halten die Regelung ganz an: Kein Software-Stopp wirkt mehr, bis der Hardware-Watchdog sperrt |
| [K-239] | B20.5 | verdacht | Linux-Dienst: Ein wartender Befehl hält Zustandsmeldungen auf und kann einen Sofort-Stopp auslösen |
| [K-240] | B06.4 | sicher | Bitte „zur Ladestation“ verschwindet wieder, sobald der Roboter anhält: Die Spannungsstufe 2 hat weder Rückschaltabstand noch Speicher |
| [K-241] | B06.4 | wahrscheinlich | Akkualterung erfasst niemand: Innenwiderstand und Kapazität stehen fest, ungleiche Zellgruppen bleiben unsichtbar; das BMS kann vor dem Herunterfahren trennen |
| [K-242] | B07.4 | sicher | Neustart der PMU beim Herunterfahren vergisst den Ausschaltwunsch: Der Roboter bleibt an; bei Übertemperatur oder leerem Akku beginnt die Frist neu |
| [K-243] | B07.4 | sicher | Offener Anschluss am Einschaltbaustein U16 lässt den Hauptschalter ein; weder Firmware noch Taster schalten ab |
| [K-244] | B07.4 | sicher | Ein Tastendruck, bevor sich Linux gemeldet hat, trennt den hochfahrenden Rechner nach 10 s hart; die bis rund 6,5 s dunkle LED verleitet dazu |
| [K-245] | B07.1 | sicher | Lagerung, Transport und Akkutausch sind nirgends beschrieben: Nach leerem Akku droht Tiefentladung, nach einem Tausch gilt der alte Ladezustand weiter |
| [K-246] | B11.2 | verdacht | Messleitungen von RSH1 laufen unter der Schutzdiode D1 hindurch: Brennt D1 durch, können danach Strommessung und Überstromschutz unbemerkt fehlen |
| [K-247] | B11.5 | sicher | Verdreht eingebauter Ladestromsensor bleibt unbemerkt, die Ladesperre fehlt; ein Schluss des Signals nach 3,3 V erscheint oft als 9 bis 10 A Laden |
| [K-248] | B11.6 | sicher | Ladungszählung addiert jeden positiven Wert des Ladestromsensors auch ohne Laden: 10 mV Nullpunktfehler täuschen 1,8 Ah am Tag vor |
| [K-249] | B12.3 | wahrscheinlich | Bis Linux am CAN lauscht, gehen Meldungen der PMU verloren, und der Fehlerzähler läuft hoch |
| [K-250] | B20.2 | sicher | Nach 24,9 Tagen Dauerbetrieb ist der Streifen 25 Tage dunkel oder zeigt altes Grün, und der erste I²C-Fehler sperrt die Antriebe mit falscher Diagnose |
| [K-251] | B20.5 | wahrscheinlich | Öffnet der Hauptschalter, steht die falsche Ursache im Protokoll: Beim Ausschalten „PC-Sicherung hat abgeschaltet“, nach einer Schutzabschaltung fehlt der Grund |
| [K-252] | B20.3 | sicher | Drei erlaubte Einstellungen brechen Abläufe ab: Leerlauf-Abschaltung zählt auch beim Laden und Update, Stufe 3 bis 38 V sperrt aus, Fristen widersprechen sich |
| [K-253] | B20.3 | sicher | Parameterspeicher: Ein Bitfehler holt still den alten Satz zurück, neue Startwerte kommen nie an, und eine verletzte neue Regel verwirft alles samt Abgleich |
| [K-254] | B20.3 | sicher | Prüfsumme der Parametertabelle erfasst die Regeln nicht: PMU und Linux-Dienst gelten als passend, obwohl die PMU andere Regeln prüft |
| [K-255] | B20.5 | sicher | Protokoll nennt die Ursache eines Stopps nicht: Sofort-Stopps durch Linux fehlen ganz, andere Stopp-Einträge tragen einen Wert ohne Aussage |
| [K-256] | B20.5 | sicher | Flash-Protokoll speichert den Ereigniswert nicht: Fehlergrund und Version eines gescheiterten Updates gehen verloren, Schreibfehler bleiben ungemeldet |
| [K-257] | B20.2 | wahrscheinlich | Ereignisprotokoll und Verlauf ohne Prüfwert: Nach abgebrochenem Löschen sind rund 1900 ältere Einträge verloren, und eine Abfrage kann die Antriebe stoppen |
| [K-258] | B20.5 | sicher | Protokoll ohne Wiederholsperre: Ein Wackelkontakt überschreibt die Aufzeichnung des eigentlichen Fehlers nach rund 1,5 min, seinen Eintrag nach 41 s bis 51 min |
| [K-259] | B20.5 | sicher | Jedes normale Ausschalten speichert eine falsche Aufzeichnung „Lebenszeichen fehlt“: Nach 16-mal ist die Aufzeichnung eines echten Fehlers überschrieben |
| [K-260] | B20.2 | sicher | Abbruch eines fertig übertragenen Updates löscht die Bestätigung des laufenden Programms: Antriebe zweimal 2 min gesperrt, danach läuft womöglich das verworfene |
| [K-261] | B20.2 | sicher | Gescheitertes Firmware-Update bleibt unerkannt: Bei gleicher Versionsnummer meldet der Dienst Erfolg, beim zweiten Versuch fehlt auch die Meldung der Rücknahme |
| [K-262] | B20.2 | wahrscheinlich | Wiederholter Neustartbefehl verwirft ein fehlerfreies Update: Fehlt die Antwort 0,3 s lang, startet das neue Programm noch einmal und wird zurückgenommen |
| [K-263] | B20.5 | sicher | LED-Streifen, die einzige Kundenanzeige, zeigt oft ein falsches Bild: „in Betrieb“ nach Not-Halt, Grün bei schwachem Akku; drei Bildpaare trennt nur die Farbe |
| [K-264] | B20.5 | sicher | Linux-Dienst: Folgenummer beginnt nach jedem Start bei 1, Protokollversion wird nicht geprüft |
| [K-265] | B20.5 | sicher | Beginnt die Software das Herunterfahren, erfährt die PMU es erst am Ende |
| [K-266] | B20.5 | sicher | Abschalten bei Nichtgebrauch greift im Selbsttest, in FAULT und bei gedrücktem Not-Halt nicht |
| [K-267] | B20.5 | sicher | Meldungen der PMU nennen weder betroffenes Teil noch Handlung; Leistung, Ladung und Restzeit fehlen |
| [K-268] | B20.5 | sicher | Aktive Störungen sind nicht vollständig erkennbar, und „Fehler quittieren“ meldet auch ohne Wirkung „erledigt“ |
| [K-269] | B20.6 | sicher | Nach einem gemeldeten Schalterdefekt vergisst die PMU die Bestätigung „Antriebe aus“ und trennt den Rechner mitten im Herunterfahren |
| [K-270] | B20.2 | sicher | Eine Freigabe in den ersten 0,23 s nach Rückkehr des Lebenszeichens scheitert in 8,5 bis 14,5 % der Fälle und verlangt eine Quittung |
| [K-271] | B20.4 | wahrscheinlich | Falscher Vollpunkt unter Last: Noch bei wirklich 87 bis 91 % Ladung setzt die Firmware 95 %, die Rückfahrt zur Station beginnt einige Prozent zu spät |
| [K-272] | B20.5 | sicher | Der Linux-Dienst misst das Alter des PMU-Zustands mit der stellbaren Rechneruhr: Ein Uhrsprung meldet die PMU fälschlich als weg oder verdeckt einen Ausfall |
| [K-273] | B02.2 | sicher | Zuleitung der Dauerversorgung läuft 238 mm als nicht abschaltbare Akkuleitung am Platinenrand; die strombegrenzenden Widerstände sitzen erst am Ende |
| [K-274] | B03.2 | sicher | Kühlflächen der eFuses U3 und U4 hängen nur an je einem Via: doppelter Wärmewiderstand, und an U4 läuft auch die ganze Masse des Bausteins darüber |
| [K-275] | B03.1 | sicher | RSH1 und RSH2: Lötflächen der vier Messanschlüsse sind 0,80 statt 0,90 mm hoch, weil Höhe und Abstand vertauscht gezeichnet sind |
| [K-276] | B03.3 | sicher | Offener Fußpunktwiderstand R36 oder R63 legt Eingänge von U2 und U5 über ihren Grenzwert und nimmt die Unterspannungsstufe weg |
| [K-277] | B04.1 | sicher | Umbaupunkte für eine spätere Vorladung am Hauptschalter fehlen, die Anforderungsmatrix behauptet das Gegenteil |
| [K-278] | B05.8 | sicher | Schutzwiderstände an INP, FLT_I und FLT_T von U2 fehlen: Ein Schaden in U2 kann Stoppkette und 3,3-V-Versorgung mit treffen |
| [K-279] | B07.10 | sicher | Neun Logikeingänge der Stopp- und Weckkette sehen zu langsame Flanken, vier weitere Herstellervorgaben sind formal verletzt; gefährlich ist das nicht |
| [K-280] | B08.5 | sicher | Neun Freigabe- und Wecknetze haben keinen Ableitwiderstand: Öffnet die Lötstelle des treibenden Bausteins, schwebt der Eingang, statt sicher „aus“ zu bedeuten |
| [K-281] | B08.5 | sicher | Not-Halt-, Watchdog- und Weckkette laufen über 44 einzelne Durchkontaktierungen ohne Ersatzweg; reißt eine davon, kann der Schutz unbemerkt ausfallen |
| [K-282] | B08.5 | sicher | Für den Not-Halt des Produkts ist kein Sicherheitsniveau festgelegt; die einkanalige Kette an J22 erreicht das Mindestniveau der Norm nicht |
| [K-283] | B10.3 | sicher | Freilaufdiode D63 der Bremsbank und Entladewiderstand R332 hängen am Motion-Bus nur über die Lochhülse von C313 Pin 1; ein Riss dort bleibt unbemerkt |
| [K-284] | B10.3 | sicher | Layout des Bremschoppers: 1,4 mm schmaler Hals im Rückleiter, Drainfläche über der Logikmasse, C304 über 23 mm Bahn angebunden, lange Stichleitung am Gate |
| [K-285] | B11.3 | sicher | Filterkondensatoren von fünf Analogeingängen sitzen 123 bis 238 mm vom ESP32 entfernt; TH20 und TH21 ohne Vorwiderstand dicht neben 42 V |
| [K-286] | B12.1 | verdacht | CAN_RX ohne Serienwiderstand: IO16 treibt beim Einschalten kurz gegen U13 |
| [K-287] | B12.1 | sicher | Umfeld des ESP32-Moduls U10: schmale 3,3-V-Zuleitung, Stützkondensator C405 nicht am Pin, Strapping-Pin IO3 offen; bei ausgeschaltetem Funk ohne Folge |
| [K-288] | B13.3 | sicher | Umfeld des Gate-Treibers U2 weicht von den Layoutregeln von TI ab: 114 mm lange Messleitungen zu RSH2, Hilfsmassen an der Rückstromfläche |
| [K-289] | B14.1 | wahrscheinlich | Schiene MOTION_BUS_P für Fahrantrieb, Lift und Bremschopper am Platinenrand ist nur 3 mm breit, nicht nachgerechnet und 108 mm vom nächsten Fühler entfernt |
| [K-290] | B15.1 | sicher | 42-V-Abstandsregel: Seit ihrer Einführung liegen 35 Pads 0,40 statt 0,50 mm neben Flächen; für Gate-Netze und Messpunkte zu klein, Rand und Innenlagen fehlen |
| [K-291] | B15.2 | sicher | 3,3-V-Schiene und Fühlerleitung TEMP_MAIN_ADC laufen 0,20 bis 0,29 mm neben 42-V-Kupfer: Ein einziger Isolationsfehler legt 42 V auf die ganze Logik |
| [K-292] | B15.2 | sicher | Einschaltsignal AON_WAKE_EN liegt auf allen vier Lagen 0,335 mm neben SYS_BUS_P: Ein Schluss dort hält den Hauptschalter ein, der Taster wirkt nicht mehr |
| [K-293] | B16.3 | sicher | Schutzdioden D40, D407 und D402 liegen nicht im Leitungsweg vom Stecker |
| [K-294] | B01.6 | sicher | Firmware-Vorgabe nennt für das Motion-Gate noch 0,35 bis 0,68 s statt 0,11 bis 0,21 s; „die Software stoppt zuerst“ (FW-51) ist über 57 A unerfüllbar |
| [K-295] | B03.7 | sicher | Gleiche Werttexte „100n“ und „10n“ für Kondensatoren mit 16 oder 50 V und mit 100 V in derselben Bauform |
| [K-296] | B07.2 | wahrscheinlich | Tastendruck in den ersten 1 bis 3 s nach dem Anstecken des Akkus: Der Start bricht ohne Anzeige ab; die Entscheidung E2d behauptet das Gegenteil |
| [K-297] | B07.4 | sicher | Ein langer Tastendruck, der in den ersten 0,7 s nach dem Einschalten beginnt, schaltet den Roboter nie ab; Anleitung und Prüfschritt nennen falsche Zeiten |
| [K-298] | B10.7 | sicher | CHOP_ACTIVE_N taugt nicht zur Messung von Einschaltdauer und Häufigkeit des Choppers, wie FW-73 sie verlangt |
| [K-299] | B14.1 | sicher | Mindestbreiten für Leistungskupfer gelten nur für zehn Netze, und die Null der KiCad-Prüfung (DRC) ist bei Engstellen nicht wiederholbar |
| [K-300] | B19.3 | sicher | Update über CAN (Schritt B16) gelingt mit dem beschriebenen Aufruf nicht, und die Anleitung behauptet das Gegenteil |
| [K-301] | B20.2 | sicher | CAN-Vertrag erlaubt Bewegung nur in ENABLED, das Ablegen läuft aber in STOPPING_PLANNED |
| [K-302] | B20.5 | sicher | Arbeiten am Rechner ohne laufendes Linux beendet die PMU nach zehn Minuten hart |
| [K-303] | B20.4 | sicher | Vertrag bietet Einstellungen und Meldungen an, die die Firmware nicht kennt: Shuntabgleich, Chopper-Einschaltdauer, INA_ALERT_N, CAN_BUS_OFF, SELF_TEST_FAILED |

## Hinweise (23)

| Befund | Prüfpunkt | Sicherheit | Titel |
|---|---|---|---|
| [K-304] | B01.6 | sicher | A3-Bestellpaket ist unvollständiger als das der Fassung A: gemeinsame Ursache für zwölf Lücken in den Bestellunterlagen |
| [K-305] | B01.2 | sicher | Rechnungen, die der Prüfplan vor der Bestellung verlangt (Stufe V0), fehlen für A3 zum Teil, und keine Unterlage führt ihren Stand |
| [K-306] | B03.1 | sicher | Lötflächen der 0805-Kondensatoren sind 29 bis 34 % größer als von Murata und TDK empfohlen; von Bedeutung nur an C1, C21 und C26 |
| [K-307] | B17.1 | sicher | Entwurfsmanifest und Einpressunterlage nennen anderes Laminat, andere Bohrvorgaben und alte Lochzahlen; Nachweise sind keinem Platinenstand zugeordnet |
| [K-308] | B01.6 | sicher | Vertrag über Sicherheit und Aufträge fehlt; weitere Widersprüche in den Verträgen der Linux-Seite |
| [K-309] | B05.2 | sicher | Kurzschlusszeit von U2 ist durch kein Oszillogramm belegt; das Bild im Datenblatt stammt vom schnelleren TPS48111 |
| [K-310] | B01.6 | sicher | Laden an der Station (E10) steht gegen drei geltende Vorgaben: nur mitgeliefertes Ladegerät, kein unbeaufsichtigter Betrieb, Versuche nur unter Aufsicht |
| [K-311] | B01.2 | sicher | Kenndaten und Einsatzgrenzen für eine Betriebsanleitung fehlen |
| [K-312] | B01.6 | sicher | Festgelegte Rangfolge der Quellen stellt überholte Unterlagen über die Entscheidungen; bei einem Widerspruch gewinnt der alte Wert |
| [K-313] | B01.2 | sicher | Rückverfolgungsmatrix und Annahmenliste beschreiben an 15 Stellen noch A2 oder geplante Teile, obwohl die Anpassung als umgesetzt gemeldet ist |
| [K-314] | B01.2 | sicher | Gesperrte Anforderung PCB-002 verlangt weiter eine Kupferschiene, obwohl Entscheidung E1 alle Schienen gestrichen hat |
| [K-315] | B01.4 | sicher | Änderungsliste, Entscheidungen und Arbeitsprotokoll nennen 20 Stellen anders, als die Platine sie zeigt; gefährlich ist die Angabe 10 Ω für R400 |
| [K-316] | B01.4 | sicher | A3-Abschnitte in POWER_STAGE.md und WAKE_IO.md geben sich als vollständig, lassen aber Bauteile und Schwellen weg; für U17 steht dort der falsche Typ |
| [K-317] | B01.6 | sicher | Lesbarer Stromlaufplan enthält falsche Werte, obwohl er als geprüft gilt: eFuse-Abschaltung 46,1 statt 49,4 V, Bank 2 × 10 Ω, Kondensatoren mit 3 V |
| [K-318] | B01.6 | sicher | Mehrere Unterlagen versprechen bei 45,0 V und 50 A einen geordneten Stopp; Entscheidung und Firmware stoppen sofort, und die Arme fallen |
| [K-319] | B03.1 | sicher | Steckertabellen, Symbolpins und Pintabelle nennen andere Netze als die A3: CAN_GND heißt dort LOGIC_GND, J20 bis J24 fehlen |
| [K-320] | B06.1 | sicher | Prüfkonzept, Gesamtübersicht und Firmware-Anforderungen nennen falsche Sollwerte für Schutzschwellen, und die verlangte gemeinsame Schutzdarstellung fehlt |
| [K-321] | B12.3 | sicher | CAN-Vertrag: Rangfolge der Rahmen und höchster Regeltakt stimmen nicht |
| [K-322] | B13.3 | sicher | Begründung für die fehlende Rückleitung der Temperaturdiode Q11 (A3-36) stimmt nicht: Der Masseversatz ist größer, und U2 misst anders als angenommen |
| [K-323] | B14.3 | sicher | Entwurfswert von 110 °C an RSH1 ist rund 10 K zu hoch (Rasterfehler zur sicheren Seite); die wärmste Stelle liegt 8 bis 17 K statt 24 K über den Fühlern |
| [K-324] | B18.1 | sicher | Lochzeichnung für den Träger (lochbild.svg) hat keine Längeneinheit und wird je nach Programm mit 79 oder 106 % ausgegeben |
| [K-325] | B18.4 | sicher | Der Geltungsbereich von PCB-003 (kein XT-Stecker im Endprodukt) ist unklar, und die XT30(2+2)-Gegenstecker der RobStride-Gelenke fehlen in der Stückliste |
| [K-326] | B19.3 | sicher | Einzelne Prüfschritte sind nicht ausführbar oder veraltet: 27,5-V-Versuch, dreifach belegter Massestift, kein Schritt für J22 und PC-eFuse, falsche Lochzahl |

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
[K-163]: befunde/B03.md#k-163
[K-164]: befunde/B03.md#k-164
[K-165]: befunde/B03.md#k-165
[K-166]: befunde/B05.md#k-166
[K-167]: befunde/B07.md#k-167
[K-168]: befunde/B09.md#k-168
[K-169]: befunde/B10.md#k-169
[K-170]: befunde/B10.md#k-170
[K-171]: befunde/B11.md#k-171
[K-172]: befunde/B12.md#k-172
[K-173]: befunde/B12.md#k-173
[K-174]: befunde/B13.md#k-174
[K-175]: befunde/B13.md#k-175
[K-176]: befunde/B15.md#k-176
[K-177]: befunde/B16.md#k-177
[K-178]: befunde/B16.md#k-178
[K-179]: befunde/B17.md#k-179
[K-180]: befunde/B17.md#k-180
[K-181]: befunde/B17.md#k-181
[K-182]: befunde/B17.md#k-182
[K-183]: befunde/B17.md#k-183
[K-184]: befunde/B17.md#k-184
[K-185]: befunde/B17.md#k-185
[K-186]: befunde/B17.md#k-186
[K-187]: befunde/B17.md#k-187
[K-188]: befunde/B17.md#k-188
[K-189]: befunde/B17.md#k-189
[K-190]: befunde/B03.md#k-190
[K-191]: befunde/B04.md#k-191
[K-192]: befunde/B05.md#k-192
[K-193]: befunde/B07.md#k-193
[K-194]: befunde/B07.md#k-194
[K-195]: befunde/B07.md#k-195
[K-196]: befunde/B09.md#k-196
[K-197]: befunde/B09.md#k-197
[K-198]: befunde/B09.md#k-198
[K-199]: befunde/B09.md#k-199
[K-200]: befunde/B11.md#k-200
[K-201]: befunde/B12.md#k-201
[K-202]: befunde/B12.md#k-202
[K-203]: befunde/B13.md#k-203
[K-204]: befunde/B14.md#k-204
[K-205]: befunde/B17.md#k-205
[K-206]: befunde/B18.md#k-206
[K-207]: befunde/B18.md#k-207
[K-208]: befunde/B18.md#k-208
[K-209]: befunde/B19.md#k-209
[K-210]: befunde/B19.md#k-210
[K-211]: befunde/B01.md#k-211
[K-212]: befunde/B03.md#k-212
[K-213]: befunde/B04.md#k-213
[K-214]: befunde/B05.md#k-214
[K-215]: befunde/B06.md#k-215
[K-216]: befunde/B06.md#k-216
[K-217]: befunde/B06.md#k-217
[K-218]: befunde/B07.md#k-218
[K-219]: befunde/B07.md#k-219
[K-220]: befunde/B08.md#k-220
[K-221]: befunde/B10.md#k-221
[K-222]: befunde/B10.md#k-222
[K-223]: befunde/B10.md#k-223
[K-224]: befunde/B11.md#k-224
[K-225]: befunde/B12.md#k-225
[K-226]: befunde/B12.md#k-226
[K-227]: befunde/B12.md#k-227
[K-228]: befunde/B13.md#k-228
[K-229]: befunde/B14.md#k-229
[K-230]: befunde/B16.md#k-230
[K-231]: befunde/B18.md#k-231
[K-232]: befunde/B18.md#k-232
[K-233]: befunde/B20.md#k-233
[K-234]: befunde/B20.md#k-234
[K-235]: befunde/B20.md#k-235
[K-236]: befunde/B20.md#k-236
[K-237]: befunde/B20.md#k-237
[K-238]: befunde/B20.md#k-238
[K-239]: befunde/B20.md#k-239
[K-240]: befunde/B06.md#k-240
[K-241]: befunde/B06.md#k-241
[K-242]: befunde/B07.md#k-242
[K-243]: befunde/B07.md#k-243
[K-244]: befunde/B07.md#k-244
[K-245]: befunde/B07.md#k-245
[K-246]: befunde/B11.md#k-246
[K-247]: befunde/B11.md#k-247
[K-248]: befunde/B11.md#k-248
[K-249]: befunde/B12.md#k-249
[K-250]: befunde/B20.md#k-250
[K-251]: befunde/B20.md#k-251
[K-252]: befunde/B20.md#k-252
[K-253]: befunde/B20.md#k-253
[K-254]: befunde/B20.md#k-254
[K-255]: befunde/B20.md#k-255
[K-256]: befunde/B20.md#k-256
[K-257]: befunde/B20.md#k-257
[K-258]: befunde/B20.md#k-258
[K-259]: befunde/B20.md#k-259
[K-260]: befunde/B20.md#k-260
[K-261]: befunde/B20.md#k-261
[K-262]: befunde/B20.md#k-262
[K-263]: befunde/B20.md#k-263
[K-264]: befunde/B20.md#k-264
[K-265]: befunde/B20.md#k-265
[K-266]: befunde/B20.md#k-266
[K-267]: befunde/B20.md#k-267
[K-268]: befunde/B20.md#k-268
[K-269]: befunde/B20.md#k-269
[K-270]: befunde/B20.md#k-270
[K-271]: befunde/B20.md#k-271
[K-272]: befunde/B20.md#k-272
[K-273]: befunde/B02.md#k-273
[K-274]: befunde/B03.md#k-274
[K-275]: befunde/B03.md#k-275
[K-276]: befunde/B03.md#k-276
[K-277]: befunde/B04.md#k-277
[K-278]: befunde/B05.md#k-278
[K-279]: befunde/B07.md#k-279
[K-280]: befunde/B08.md#k-280
[K-281]: befunde/B08.md#k-281
[K-282]: befunde/B08.md#k-282
[K-283]: befunde/B10.md#k-283
[K-284]: befunde/B10.md#k-284
[K-285]: befunde/B11.md#k-285
[K-286]: befunde/B12.md#k-286
[K-287]: befunde/B12.md#k-287
[K-288]: befunde/B13.md#k-288
[K-289]: befunde/B14.md#k-289
[K-290]: befunde/B15.md#k-290
[K-291]: befunde/B15.md#k-291
[K-292]: befunde/B15.md#k-292
[K-293]: befunde/B16.md#k-293
[K-294]: befunde/B01.md#k-294
[K-295]: befunde/B03.md#k-295
[K-296]: befunde/B07.md#k-296
[K-297]: befunde/B07.md#k-297
[K-298]: befunde/B10.md#k-298
[K-299]: befunde/B14.md#k-299
[K-300]: befunde/B19.md#k-300
[K-301]: befunde/B20.md#k-301
[K-302]: befunde/B20.md#k-302
[K-303]: befunde/B20.md#k-303
[K-304]: befunde/B01.md#k-304
[K-305]: befunde/B01.md#k-305
[K-306]: befunde/B03.md#k-306
[K-307]: befunde/B17.md#k-307
[K-308]: befunde/B01.md#k-308
[K-309]: befunde/B05.md#k-309
[K-310]: befunde/B01.md#k-310
[K-311]: befunde/B01.md#k-311
[K-312]: befunde/B01.md#k-312
[K-313]: befunde/B01.md#k-313
[K-314]: befunde/B01.md#k-314
[K-315]: befunde/B01.md#k-315
[K-316]: befunde/B01.md#k-316
[K-317]: befunde/B01.md#k-317
[K-318]: befunde/B01.md#k-318
[K-319]: befunde/B03.md#k-319
[K-320]: befunde/B06.md#k-320
[K-321]: befunde/B12.md#k-321
[K-322]: befunde/B13.md#k-322
[K-323]: befunde/B14.md#k-323
[K-324]: befunde/B18.md#k-324
[K-325]: befunde/B18.md#k-325
[K-326]: befunde/B19.md#k-326
