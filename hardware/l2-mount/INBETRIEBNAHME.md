# Unitree L2 in Betrieb nehmen

Der feste Plan von der Bestellung bis zur Abnahme. Die Stufen D0 bis D5 stehen im [Schutzvertrag](../../contracts/hardware/obstacle-protection.md). Eine Stufe beginnt erst, wenn die davor abgenommen ist.

- **Bis einschließlich D3 bewegt sich nichts am Roboter.** Fahr- und Armmotoren sind stromlos.
- Punktwolken, Karten und Fotos aus der Wohnung kommen nie ins Repo. Ins Repo kommen nur Messwerte wie in den Tabellen unten.
- Grenzwerte mit * sind Annahmen und werden in D2 bestätigt oder geändert.

## D0: Ohne Gerät

Erledigt, wenn alle Tests laufen (`src/homemy_l2`, mit Nav2 rund sieben Minuten):

| Fall aus dem Vertrag | Geprüft in |
| --- | --- |
| Hindernis in der Schutzzone, Halt | `test_nav2.py`, `test_zones.py`, `test_drive.py`, [virtuelle Testfahrten](../../tools/lidar_study/results/testfahrten.md) |
| Eigener Körper und bewegte Arme | `test_obstacles.py`, `tools/lidar_study/filterpruefung.py` |
| Alte oder fehlende Wolken, abgezogenes Kabel, verlorene Pakete | `test_stream.py`, `test_driver_node.py`, `test_nav2.py` |
| Fehlende Armstellung | `test_filter_node.py`, `test_nav2.py` |
| Gegenstand im Greifer, auch wenn der Greifer nichts mehr meldet | `test_obstacles.py`, `test_filter_node.py`, `test_nav2.py` |
| Neustart, Anlaufzeit, stehender Kopf, falsche Betriebsart | `test_stream.py`, `test_check.py` |
| Freigabe nach einem Halt, Selbstheilung nach Störungen und Abstürzen | `test_latch.py`, `test_nav2.py`, `test_healing.py` |
| Fehlermeldungen | `test_check.py`, `test_driver_node.py`, `test_filter_node.py` |

Offen in D0: nichts.

## Einkaufen

- Unitree L2: bestellt (Stand 22.12.2026). Beim Auspacken prüfen, was dabei ist: Netzteil, Adapter, Datenkabel, Gummimatte.
- Fester Wandler auf 12 V, mindestens 2 A, Eingang mindestens 27 bis 46 V ([ANSCHLUSS.md](ANSCHLUSS.md)).
- Netzwerkkabel, Kabel mit Hohlstecker 3,5 × 1,35 mm, Leitung 0,5 mm².
- 8 × M3×10 Zylinderkopf, 4 × M3-Einschmelzgewinde (Bohrung Ø 4,0 × 7), Kabelbinder.
- ASA für Halter und Probestück, später für das Frontteil.

## D1a: Am Tisch

Mit dem mitgelieferten Netzteil, der L2 liegt auf der Gummimatte. Den PC nach [ANSCHLUSS.md](ANSCHLUSS.md) einrichten.

1. Polung und Spannung am mitgelieferten Netzteil messen und aufschreiben.
2. `python3 -m homemy_l2 pruefen` ausführen. Es zählt die Sekunden bis zu den ersten Punkten.
3. Zeigt es 180 Grad: `python3 -m homemy_l2 modus --weitwinkel`. Danach den L2 aus- und einschalten und noch einmal prüfen. Die Einstellung muss bleiben.
4. Unsere Punkte mit denen von Unitrees Beispielprogramm vergleichen: gleiche Wand, gleicher Abstand.
5. Halter und Probestück anlegen: Lochbild, Kabelkerbe, Luft in der Öffnung, Kopf dreht frei.

| Abnahme D1a | Soll |
| --- | --- |
| `pruefen` | „Alles in Ordnung.“ dreimal nacheinander, je nach Aus- und Einschalten |
| Paketverlust in 10 Minuten (`--dauer 600`) | unter 1 % |
| Kopfdrehung | notieren; unter 4 pro Sekunde die Tischkante neu bewerten, über 6 die Testfahrten wiederholen (`testfahrten.py --kopf`) |
| Abstand zu Unitrees Programm | unter 1 cm |
| Halter und Probestück | passen ohne Nacharbeit, sonst Maße in `tools/l2_mount/l2_halter.py` ändern |

Erst danach das ganze Frontteil drucken.

## D1b: Am Roboter, einmessen

Alle Motoren stromlos, beide Arme hängen. Der L2 läuft am eigenen Wandler, dessen Spannung vorher ohne L2 gemessen ist.

1. Roboter gerade vor eine freie, glatte Wand stellen, 0,80 m zwischen Sockelvorderkante und Wand. Links und rechts messen, höchstens 1 mm Unterschied. Auf 50 cm Breite sind 2 mm schon 0,2°.
2. `python3 -m homemy_l2 einmessen --wand 0.80` ausführen, den Roboter nicht berühren.
3. Stimmt alles, mit `--speichern` wiederholen. Die Werte bleiben auf dem PC und kommen nicht ins Repo.
4. Frontteil abnehmen, wieder ansetzen und noch einmal messen.
5. Ansehen: `ros2 launch homemy_l2 l2.launch.py arms:=false`, solange noch kein Arm montiert ist, und `/l2/obstacles` in RViz zeigen. Im freien Raum darf vor dem Roboter nichts übrig bleiben.

| Abnahme D1b | Soll |
| --- | --- |
| Neigung, Drehung zur Seite, Drehung um die Achse | höchstens 2° neben dem Plan |
| Abstand nach vorn, Höhe | höchstens 10 und 15 mm neben dem Plan |
| Zweimal messen | gleich auf 3 mm und 0,3° |
| Nach dem Abnehmen des Frontteils | gleich auf 3 mm und 0,3°, sonst braucht es feste Anschläge |
| Freier Raum, 5 Minuten | keine Hindernisse aus dem Nichts |

Misst der Sensor alle Abstände um 1 cm zu lang, erscheint er 9 mm weiter hinten und 8 mm höher. Die Winkel stimmen trotzdem.

## D2: Messen, was der Sensor wirklich kann

Weiter ohne Bewegung, Treiber aus, beide Arme hängen. Vorher einmessen (D1b). Das Programm vergleicht jede Messung mit dem Soll und speichert nur Kennzahlen auf dem PC, keine Punktwolken. Alle Abstände gelten ab der Vorderkante des Sockels.

| Messung | Befehl `python3 -m homemy_l2 messen …` | Soll |
| --- | --- | --- |
| Rauschen: freie, glatte Wand in 0,5, 1, 2 und 4 m | `rauschen --abstand 0.5` | höchstens 2 cm, so weit ist der Schutz geprüft; über 1 cm die Testfahrten mit dem Messwert wiederholen |
| Glas, Spiegel, schwarze Fläche, je in 0,3, 0,5 und 1 m, gerade und schräg | `erkennen --name "Glastür schräg" --abstand 0.5` | aufschreiben, ab wann sie nicht erkannt werden |
| Dünnes Stuhlbein in 0,1, 0,2 und 0,4 m | `erkennen --name Stuhlbein --abstand 0.2 --dauer 60` | nie länger als 0,5 s verschwunden |
| Haushalt: Stuhl, Regalbrett, offene Schublade, Schuh, Kabel in 0,3 und 1 m | `erkennen --name Schuh --abstand 0.3` | alles bis auf das Kabel erkannt |
| Freier Boden, 2 m leer, bei Tageslicht und mit Lampe | `boden --name "Parkett Lampe"` | kein Hindernis aus dem Nichts |
| Tischkante in 0,1, 0,3 und 0,8 m | `kante --abstand 0.3 --hoehe 0.75`, Höhe mit dem Maßband | höchstens 1,5 cm* und 3°* daneben, Höhe höchstens 1 cm |
| Küchenzeile in 0,3 und 0,8 m, so wie sie im Alltag steht, mit allem darauf | `kante --abstand 0.3 --hoehe 0.92` | dasselbe; in 0,3 m sieht der L2 die Oberseite in mindestens 40 % der Messungen*. Dort entscheidet HomeMY später, ob er heranfährt |
| 1 Stunde Betrieb, Front geschlossen, Fühler am Halter neben dem L2 | `dauer` | ohne Fehler; unter 60 °C am Halter*, Unitree erlaubt 85 °C an der Unterseite |

**Sieht er die Oberseite der Küchenzeile zu selten,** rauscht der L2 stärker als angenommen, oder sie ist höher als 0,92 m. Dann vor der ersten Fahrt an die Zeile mit dem gemessenen Rauschen nachrechnen (`tischanfahrt.py hoch <arm.urdf> --rauschen …`) und notfalls `highest` in `src/homemy_l2/config/l2.yaml` auf 0.79 setzen. HomeMY lehnt hohe Flächen dann ab, Tische gehen weiter.

Hinter dem Gegenstand muss bei `erkennen` 1 m frei sein. Zum Schluss zeigt `messen bericht` alles als Tabelle und nennt, was noch fehlt. **Diese Tabelle gehört ins Repo**, aber ohne Angaben zu deiner Wohnung in den Namen.

Von Hand, mit laufendem Treiber und Filter:

| Messung | So geht es | Soll |
| --- | --- | --- |
| Gegenstand im Greifer | Flasche, Tasse und Dose in „Tragen“ und „Tragen am Tisch“, danach den Greifer leer melden | gehalten: kein Hindernis; leer gemeldet: Hindernis |
| Anlaufzeit | `pruefen` starten, dann den kalten L2 einschalten, dreimal | aufschreiben, für den Start des Roboters |
| Alter der Daten | `ros2 topic delay /l2/obstacles_near` | unter 0,2 s |
| Rechenlast | `top` mit allen Knoten | aufschreiben, PC im Budget von 65 W |

## D3: Fehler erzwingen

Motoren stromlos, Start mit `protection:=true`, in `config/nav2_l2.yaml` `self_release_after: 0.0`. Der Fahrbefehl ist nur eine Nachricht. Bei jedem Fall muss `cmd_vel_protected` innerhalb von 1 s auf null gehen und null bleiben, bis du freigibst.

Netzwerkkabel ziehen · 12 V abschalten · Kopf mit einem Tuch sanft anhalten · Fenster abdecken · Filter beenden · Kollisionswächter beenden · Armstellung wegnehmen · Greifermeldung mit Flasche in der Hand wegnehmen · Karton vor die gehaltene Flasche stellen · PC neu starten · Hand, Karton und Brett in die Schutzzone halten

| Abnahme D3 | Soll |
| --- | --- |
| Jeder Fall, dreimal | Halt, passende Meldung, kein Weiterfahren von selbst |

Danach dieselben Fälle mit `self_release_after: 2.5`, weiter motorlos. Jetzt soll sich der Roboter selbst helfen:

| Abnahme Selbstheilung | Soll |
| --- | --- |
| Jede Störung, dreimal | Null während der Störung, danach von selbst wieder ein Fahrbefehl |
| Jedes Programm einmal hart beenden (`kill -9`) | dasselbe innerhalb von 30 s |
| Kopf 15 s anhalten | der L2 startet neu und meldet sich zurück |
| Karton 15 und 30 cm hinter dem Sockel, dann Scan aus | `back` in `l2/arms_free` 0,15 und 0,30, dann `rear_unseen` |

## D4: Erste Fahrt mit Halt

**Nur mit deiner ausdrücklichen Freigabe, und du stehst mit dem Not-Halt daneben.** Voraussetzung sind der abgenommene Antrieb, der unabhängige Not-Halt und die Stufen N0 bis N3 im [Navigationsvertrag](../../contracts/hardware/navigation-commissioning.md). Freigeben darf in dieser Stufe nur eine Person.

Vorher entscheiden, ob die Programme des L2 gegen Zugriffe aus dem Heimnetz abgeschottet werden. Du hast das im Dezember 2026 erst einmal vertagt.

1. Zuerst Bremsweg und Reaktionszeit messen und in `homemy_l2/zones.py` eintragen. Heute stehen dort Annahmen: 0,5 m/s² und 0,1 s. Nach den virtuellen Testfahrten gilt, bis neu gerechnet ist:

   | Gemessene Bremse | Reaktion | Höchstens |
   | --- | --- | --- |
   | ab 0,5 m/s² | bis 0,25 s | 0,50 m/s |
   | ab 0,35 m/s² | bis 0,1 s | 0,30 m/s |
   | ab 0,25 m/s² | bis 0,1 s | 0,15 m/s |
   | ab 0,15 m/s² | bis 0,25 s | 0,05 m/s, auch wenn sonst keine Zeile passt |

   In „Tragen“ dreht der Roboter höchstens mit etwa 0,55 rad/s zur Seite des Arms, in „Tragen am Tisch“ gar nicht. Er dreht um die Radachse: Beim Wegdrehen von einer Wand das Heck beobachten, es schwenkt bis 9 cm über die Sockelseite hinaus.
2. Mit 0,05 m/s gegen einen weichen Karton fahren, dann mit 0,15 und 0,30 m/s.
3. Dasselbe mit Tischplatte, Regalbrett, offener Schublade und Stuhl. Schaumstoff an die Kante.

| Abnahme D4 | Soll |
| --- | --- |
| Je Hindernis und Tempo, fünfmal | Halt ohne Berührung |
| Restabstand | mindestens 2 cm |

## D5: Abnahme

Aufschreiben und als Entscheidung ins Repo: erlaubtes Höchsttempo, bekannte Lücken, geänderte Grenzwerte, wann neu eingemessen wird. Danach darf sich der Roboter nach Halten und Störungen selbst freigeben (`self_release_after: 2.5`).

## Danach: erste Anfahrt an Tisch und Küchenzeile

Vorschlag vom 26.12.2026, vorher zu besprechen. **Nur mit deiner ausdrücklichen Freigabe, und du stehst mit dem Not-Halt daneben.** Voraussetzung ist D5. Beide Arme hängen und bewegen sich nicht. Am Tisch bleiben vor dem L2-Gehäuse nur 5 cm, deshalb Schaumstoff an die Kante.

Befehle ohne Auftragssteuerung stehen in der [Beschreibung](../../src/homemy_l2/README.md#table-approach). Welchen Abstand er wählen will und was er gerade tut, sagt `/table_approach/state`.

1. An eine Attrappe: ein glatter Karton oder ein Brett auf Kartons, 75 cm hoch, mindestens 80 cm breit und 50 cm tief. Gerade davor, 1,2 m Abstand.
2. An einen echten Tisch, erst gerade, dann 20 cm daneben und 15° schief.
3. Am Tisch stören: Karton in den Weg stellen und wegnehmen, Netzwerkkabel 2 s ziehen, Not-Halt drücken und lösen.
4. An die Küchenzeile, erst leer, dann so wie im Alltag. Dafür muss das Paket des Arms installiert sein. Steht beim Start „no roboterarm_planning here“ im Protokoll, fehlt es, und er lehnt die Zeile ab.
5. Einen Platz 45 cm hinter der Kante nennen: Er muss einen halben Meter davor absagen.

| Abnahme | Soll |
| --- | --- |
| Abstand Schulter bis Kante mit dem Maßband, je Fläche fünfmal | höchstens 3 cm näher und 2 cm weiter als gewollt: 28 cm am Tisch, 37 bis 43 cm an der Zeile |
| Schief zur Kante, links und rechts messen | höchstens 3° |
| Rückweg | gerade bis 68 cm, ohne Drehung; ein Klebestreifen neben dem Rad zeigt es |
| Störungen | wartet und fährt von selbst weiter; nach dem Not-Halt steht er bis zum neuen Auftrag |
| Berührungen | keine |

## Pflege und Rückweg

- Fenster einmal im Monat* mit einem weichen Tuch wischen, bei Bedarf mit etwas Alkohol.
- Neu einmessen, wenn Sensor, Halter oder Frontteil bewegt wurden oder nach einem Stoß.
- **Zurück:** L2 aus den Hindernisquellen nehmen. Ohne ihn darf der Roboter nur in dem Bereich fahren, der für den STL-27L allein nachgewiesen ist.
