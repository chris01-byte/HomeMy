# Durchsicht der drei Platinen

**Stand 2027-01-02.** Der Eigentümer hat die Platinen von unabhängigen Prüfern nachrechnen lassen, ehe etwas bestellt wird. Vier Prüfer, KI-Agenten ohne Vorwissen aus der Entwicklung, bekamen die Dateien, die Anforderungen und die Datenblätter, aber keine Ergebnisse. Jeder rechnete zuerst selbst. Alles hier ist gerechnet oder am Bildschirm gemessen, nichts an echten Platinen.

| Prüfer | Aufgabe | Urteil über die erste Fassung |
| --- | --- | --- |
| A | Schaltung der Stationsplatine, passt das Programm dazu? | erst ändern |
| B | Schaltung von Ladebaustein und Weiche | Ladebaustein erst ändern, Weiche bestellen |
| C | Layout, Gehäuse, Abstände, Fertigungsdaten aller drei | Ladebaustein nicht bestellen, die anderen erst ändern |
| D | Zusammenspiel, jeder Einzelfehler, Kinder, Wasser | Station erst ändern, am Ladebaustein die Sicherung, Weiche bestellen |

**Ergebnis: Weder die erste noch die zweite Fassung wird bestellt.** Was die vier fanden, ist nachgerechnet und in der zweiten behoben, außer wo unten etwas anderes steht. An der zweiten fand dann eine neue Runde wieder zwei schwere Fehler ([unten](#zweite-runde)); behoben sind sie in der dritten.

## Schwer

| | Befund | Nachgerechnet | Jetzt |
| --- | --- | --- | --- |
| 1 | **Das Relais der Station reißt den Transistor mit auf** (A und D, unabhängig). Bei der Selbstprüfung blieben hinter `Q1` 24 V stehen. Schloss `K1` damit auf den leeren Wandler, leitete `Q1` voll | stimmt: 55 bis 240 A, erlaubt sind 15 A. Danach „Station: Q1“ bei jedem Andocken: Die Station wäre nie in Betrieb gegangen | `R31` und `R32` leeren die Knoten, `Q7` meldet es, 0,1 s Pause. Ohne diese Meldung schließt `K1` nicht. Gerechnet 0 A |
| 2 | **Unter der Sicherung am Akku lag Akku-Minus, nur Lack dazwischen** (C). Ein Kratzer, und der Akku ist kurzgeschlossen | stimmt, 24 mm lang | Dort liegt oben kein Kupfer mehr, als Sperre in KiCad und nachgemessen |
| 3 | **Am Akku fehlte der Überstromschutz** (B, D). Vorgesehen war eine Drahtbrücke | stimmt. Meine Begründung, die zwei Sperren ersetzten ihn, war falsch: Sie liegen dahinter | `F1` ist eine fest eingelötete Sicherung, 8 A träge. Sie löst nur aus, wenn die Platine selbst defekt ist, ein Kunde tauscht sie nie |
| 4 | **Legiert `Q3` durch, während HomeMY steht, lud die Station ungebremst weiter** (D). Ebenso bei defekter Diode im Roboter | stimmt, mit dem echten Programm nachgestellt | Führt Akku + etwas, obwohl er aus sein soll, öffnet nach 0,5 s auch das Relais. Alle Prüfungen laufen beim Laden alle 30 min noch einmal |
| 5 | **Die Station maß den Akku zu kalt** (A, C, D): Der Strom im gemeinsamen Minus verfälschte die Messung | stimmt, aber halb so viel wie C angab: 130 mV machen 6 °C, nicht 13. Dazu 2 °C von der Referenz des Pico | Gemessen wird der Unterschied zwischen starker und schwacher Speisung, darin hebt sich der Fehler auf. Laden von 3 bis 42 °C Anzeige, im ungünstigsten Fall sind das 0,7 bis 44,6 °C |
| 6 | **Wasser und nasse Haut galten als HomeMY** (A, D): Metall in Flüssigkeit hat selbst eine Spannung | stimmt im Modell. Auch zwei Hände, die zittern, genügten | Dreimal abwechselnd stark und schwach gemessen, daraus die Kennspannung: 1,235 V ±0,07 V. Und 0,3 ms nach dem Umschalten muss schon derselbe Wert da sein wie später, so schnell ist nasses Metall nicht. Von 4500 gerechneten Fällen wird keiner mehr erkannt. Zu messen in Stufe 2 des Prüfplans |

## Wichtig

| | Befund | Jetzt |
| --- | --- | --- |
| 7 | Der Kondensator im Wandler hielt Streifen und Relais nach dem Abschalten sekundenlang unter Spannung. Nach jedem kurzen STOP „Hardware-Sperre“ (A, B, D) | Diode `D8` davor. Außerdem wartet die Station, bis die Kontakte leer sind |
| 8 | Die Temperaturfühler hatten keine zugesicherte Isolierung. Beide kleben am Akku und hätten Lademinus und Rechner verbinden können (B) | Vishay NTCALUG02A472FA, bis 1500 V isoliert |
| 9 | Der Kühlkörper von `D1` überbrückte die Trennung zur PMU bis auf 0,5 mm, andere stießen an Nachbarn (C) | Ein fester Typ für alle (Fischer SK 104), mit Lötstiften, eigenem Platz und ohne Kupfer darunter |
| 10 | Die Stifte der Relais stehen unten 3,6 mm heraus, die Abstandshalter waren 5 mm hoch, Lademinus reichte bis an den Rand (C) | Abstandshalter 10 mm, 3 mm Rand ohne Kupfer, Hinweis auf der Platine |
| 11 | 24 V und 42 V sowie zwei Ausgänge der Weiche ließen sich vertauschen (C) | Netzteil an XT30, Fernschalter an einem kleinen weißen Stecker |
| 12 | Die obere Hälfte des Vergleichers arbeitete außerhalb seines zugesicherten Bereichs, und niemand prüfte sie (A, D) | Er läuft an 23 V. Das Programm liest sein Ergebnis mit, ohne HomeMY muss er sperren |
| 13 | Ein Kurzschluss an S+ fiel erst nach 0,35 s auf, `Q1` wäre bis 220 °C heiß geworden, und der Pico hätte die Versuche vergessen (A, D) | 50 ms, und `D10` mit `C6` versorgt den Pico weiter |
| 14 | Beim Einstecken des Ladegeräts schwang sein Eingang auf 84 V, das Messmodul verträgt 85 V (A) | Kondensator `C10` |
| 15 | Ein Kurzschluss oder Nebenschluss an B+ galt als Laden, ein heißer Kontakt fiel nicht auf (A, D) | Unter 28 V aus; die Prüfung alle 30 min findet Nebenschlüsse; zwei Thermoschalter (70 °C) an den Kontakten schalten ohne Programm ab |
| 16 | Niemand prüfte, ob HOLD und der 42,6-V-Wächter noch wirken (B, D) | HomeMY prüft HOLD bei jedem Ladeende. Bricht der Teiler des Wächters, schaltet er jetzt ab statt nie mehr |
| 17 | Ein schlechter Kontakt im Minus hätte das Relais 69-mal je Minute schalten lassen (D) | Höchstens fünf Anläufe in zwei Minuten, dann zehn Minuten Pause |
| 18 | Kam nach einem Netzausfall das Ladegerät später, lud ein ausgeschalteter Roboter nie wieder (D) | Die Station prüft es neu, sobald es da ist |
| 19 | Der Prüfplan hätte die gefährlichsten Fehler nicht gefunden (D) | ergänzt, der Strom durch das Relais ist jetzt der erste Versuch |

## Klein

Alles übernommen: Optokoppler Rang C; `R1` der Weiche 1,5 kΩ mit stärkerer Zenerdiode; Fenster im Prüfplan auf 42,1 bis 43,2 V; richtige Bestellnummern, BC546B von Diotec; Fühler 2 auf 2 und 43 °C; Schutzdiode `D9` an R; Lesefehler des Messmoduls dürfen 0,1 s dauern; Fenster der Hardware weiter als das des Programms; Warnung vor der Brücke `VBUS`; Bohrungen 1,3 und 1,9 mm; 3,85 mm Lücke und naher Kondensator am Stromsensor; Aufdruck und Bestückungsplan ohne Überdeckung; Löcher ohne Kupfer in eigener Datei; ein Griff an die Fahrtasten der App beendet das Laden nicht mehr auf Dauer.

## Was ich anders sehe

- **Strommessung an S+** (A und D schlagen ein zweites Messmodul vor): nicht eingebaut. Zusätzlich fände sie nur Ströme zwischen 8 und 12,5 A, darüber begrenzt das Netzteil. Zwischen S+ und Minus liegen 150 mm, und gegen heiße Kontakte helfen die Thermoschalter besser. **Folge:** Im Fehlerfall können bis 12,5 A fließen, ohne dass jemand abschaltet; `K1` ist für 8 A ausgelegt.
- **Relais mit anderen Kontakten** (D): nicht nötig, seit es nie mehr auf eine Spannung schließt.
- **Eigener Messkontakt für Minus** (C): nicht nötig, der Fehler hebt sich in der neuen Messung auf.
- **Ohne zweiten Fühler nicht laden** (D): HomeMY meldet ihn nur. Die Station misst jetzt selbst genau genug, und sonst stünde er mit leerem Akku da.

## Zweite Runde

Zwei neue Prüfer, wieder ohne Vorwissen, haben die zweite Fassung angesehen: E Schaltung und Programm, F Layout und Aufbau.

E ließ das echte Programm im Nachbau des Pico gegen ein eigenes Modell der Schaltung laufen. Urteil: Station und Ladebaustein erst ändern, Weiche bestellen. Alle Befunde sind nachgerechnet, sie stimmen:

| | Befund von E | Jetzt |
| --- | --- | --- |
| 1 | **Die Station hätte HomeMY nie erkannt.** Der Filter des Vergleichers hing am Messpunkt und speiste nach dem Umschalten so viel Strom zurück wie die schwache Speisung selbst: 126 mV Unterschied, erlaubt waren 15. Den Fehler hatte ich in der zweiten Fassung selbst eingebaut, und meine Tests kannten dieses Bauteil nicht | Der Filter sitzt hinter dem Vergleicher (`R9`, `C11`, `R37`). Am Messpunkt bleibt nichts, was nachhängt: nach 0,3 ms höchstens 2 mV von 0 bis 60 °C. Die Tests rechnen den Messpunkt jetzt aus der Netzliste |
| 2 | **Die Uhr der Station blieb nach rund 64 Stunden stehen**, die des Ladebausteins nach 30: Der Pico rechnet Kommazahlen zu grob. Danach wirkte keine Grenze mehr, die eine Zeit braucht, auch nicht 42,6 V im Programm | Zeiten sind ganze Millisekunden. Alle Tests laufen mit einer Uhr von drei Tagen, dazu der Nachbau des Pico |
| 3 | Urin oder Salzwasser zwischen R und Minus, und jemand schiebt HomeMY weg: 24 V bis zu 6 Stunden an offenen Kontakten | Zehnmal je Sekunde prüft die Station, ob die Kennspannung noch da ist. Fehlt sie, ist nach 0,3 s alles aus |
| 4 | „Kontakt wackelt“ endete nie, wenn HomeMY danach ruhig stand | nach zehn Minuten ein neuer Anlauf |
| 5 | Ein Kurzschluss an S+ lässt das Netzteil aussetzen, der Pico geht aus und vergisst seine Versuche: endlos | Der Zähler steht im Flash. Nach drei Versuchen zehn Minuten Ruhe |
| 6 | Schmutz am Kontakt R lässt den Akku kälter aussehen: Mit 500 Ω endete das Laden erst bei 48 statt 42 °C | Ein Thermoschalter am Akku (`J4`, 45 °C) öffnet das Relais ohne Programm und ohne diesen Kontakt |
| 7 | Bräche `R5`, wäre die Abschaltung bei 42,6 V unbemerkt weg | zwei Widerstände parallel, dann gilt noch 42,9 V |
| 8 | Nach langer Pause endete das nächste Laden sofort; fiel nur das Ladegerät aus, hieß es „Kurzschluss“; ein einzelner Stromstoß beendete das Laden; falsche untere Schwelle im Prüfplan; Werte ließen sich über USB nicht mehr ändern | alles behoben |

Behoben heißt auch hier: gerechnet und im Nachbau gelaufen, nicht gebaut. Das Programm der dritten Fassung erkennt HomeMY im Nachbau bei 0, 25 und 36 °C auf 0,4 °C genau.


F hat aus den Fertigungsdaten die Netze selbst gebildet: kein Kurzschluss, keine Unterbrechung, alle Abstände zum Akku und zwischen den Gruppen wie angegeben. Sein Urteil: Leiterplatten bestellen, aber vorher die Stückliste ändern. Alles hier ist nachgeprüft und geändert. Danach sind alle drei Platinen neu verlegt, mit den Änderungen aus dem Bericht von E, und neu gemessen:

| | Befund von F | Jetzt |
| --- | --- | --- |
| 1 | **Falscher Kühlkörper in der Stückliste:** „STC“ ist für Federklammern und hat statt des Schraublochs eine Erhebung (Fischer, Seite A 106). Ohne Anpressung würden zwei Dioden zu heiß, und an `Q1` könnte sie die Isolierscheibe durchdrücken | „STS“, gleiches Profil, gleiche Lötstifte, zum Anschrauben |
| 2 | Sein Loch sitzt rund 2 mm höher als das der Bauteile | erst schrauben, dann beides zusammen einlöten; Schrauben und Wärmeleitpaste stehen in der Stückliste |
| 3 | Die blanken Kappen von `F1` lagen von oben gesehen 1,5 mm neben dem Minus statt 2 mm | 2,0 mm, nachgemessen |
| 4 | Zwischen den Lötstiften der Kühlkörper und dem Minus waren 0,4 mm | 1,5 mm |
| 5 | Zwei Kondensatoren mit 22 µF sahen im Bestückungsplan gleich aus, einer verträgt nur 25 V und läge vertauscht an 42 V | Spannung steht dabei |
| 6 | Die Bestückungspläne zeigten Schrift nur im Browser | auch in LibreOffice |
| 7 | Für einen Kühlkörper dieser Größe an `Q3` ist kein Platz, anders als behauptet | berichtigt; mit dem 2-A-Ladegerät braucht er keinen |
| 8 | Der Stecker des Netzteils säße je nach Einbaulage hinter der Führung eines Schlittens | Kante „unten“ auf der Platine beschriftet, im Modell geprüft |
| 9 | Die Ausgänge der Weiche für 12 V und 5 V waren gleich und damit vertauschbar | 5 V mit eigenem Stecker (JST VH) |
| 10 | Das USB-Kabel des Pico hing nur an seiner Buchse | zwei Löcher für einen Kabelbinder |

**Was ich daraus lerne:** Beide schweren Fehler der zweiten Fassung steckten in dem, was ich nach der ersten Runde neu gemacht hatte. Jede Änderung an Schaltung oder Programm braucht deshalb wieder fremde Augen, ehe etwas bestellt wird.

## Dritte Runde

Prüfer E hat danach die Änderungen der dritten Fassung nachgeprüft, wieder mit dem echten Programm im Nachbau des Pico. **Urteil: alle drei Platinen bestellen, das Programm der Station erst ändern.** Auch das ist geschehen:

| | Befund | Jetzt |
| --- | --- | --- |
| 1 | Das Programm schrieb seinen Zähler in den Flash, während alles eingeschaltet war, und war dabei bis zu 0,5 s blind. Setzte die Erkennung gerade dann aus, schloss das Relais wieder auf 24 V (54 bis 117 A, erlaubt 15) | Geschrieben wird nur, wenn alles aus ist. Und setzt die Erkennung länger als 3 ms aus, schaltet eine Unterbrechung sofort ab, was das Programm auch gerade tut. Im Nachbau mit Aussetzern von 9 bis 25 ms schloss das Relais nur noch ohne Spannung |
| 2 | Salzwasser an Metall hat selbst eine Spannung. In jedem fünften gerechneten Fall sah es nach dem Wegschieben weiter aus wie HomeMY | Springt die Temperatur um mehr als 3 °C, prüft die Station alles neu, ebenso wenn beim Laden kein Strom mehr fließt. Von 4000 gerechneten Fällen bleiben 55, und nur wenn gerade nicht geladen wird. Die findet die nächste Prüfung, jetzt nach höchstens 2 statt 6 Stunden |
| 3 | War nur das Ladegerät 2 bis 5 s weg, blieb „Kurzschluss“ für immer | nach zehn Minuten ein neuer Versuch |
| 4 | Nach „Netz + bleibt aus“ stand der Zähler weiter auf 3 | er beginnt mit der Pause neu |
| 5 | `J4` hat denselben Stecker wie `J2` und `J3`. Mit `J3` vertauscht fehlt die Abschaltung bei 45 °C | nicht geändert: Der Prüfplan verlangt beschriftete Kabel und prüft genau diese Abschaltung; außerdem meldet HomeMY dann den fehlenden zweiten Fühler |

Danach sah er sich die geänderten Zeilen noch einmal an: **„erst ändern (zwei kleine Stellen), dann einsetzen“**. Nach einem Aussetzer von 8 bis 12 ms hätte das Relais am Rand der Toleranzen noch auf 21 V schließen können (43 A); jetzt öffnet die Unterbrechung auch das Relais. Und zitterte die Erkennung mit 30 kHz, kam das Programm nicht mehr dran; jetzt setzt die Unterbrechung nach 20 Malen bis zum nächsten Durchlauf aus. Beides ist im Nachbau geprüft, mit Aussetzern von 8 und 10 ms und 2,6 s Zittern.

## Was am Bildschirm niemand prüfen kann

Kondensator und Anlauf des Wandlers 24/48, das mitgelieferte Ladegerät, das BMS des Akkus (Absicherung und Temperaturgrenze am Ladeanschluss), Spannung nasser Kontakte, Alterung, Erwärmung im Gehäuse. Dafür ist der [Prüfplan](../PRUEFPLAN.md) da. **Ein Mensch mit Erfahrung im Platinenbau hat die Platinen noch nicht gesehen, das bleibt vor dem Bestellen nötig.**
