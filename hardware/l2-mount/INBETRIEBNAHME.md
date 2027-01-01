# Unitree L2 in Betrieb nehmen

Der feste Plan von der Bestellung bis zur Abnahme. Die Stufen D0 bis D5 stehen im [Schutzvertrag](../../contracts/hardware/obstacle-protection.md). Eine Stufe beginnt erst, wenn die davor abgenommen ist.

- **Bis einschließlich D3 bewegt sich nichts am Roboter.** Fahr- und Armmotoren sind stromlos.
- Punktwolken, Karten und Fotos aus der Wohnung kommen nie ins Repo. Ins Repo kommen nur Messwerte wie in den Tabellen unten.
- Grenzwerte mit * sind Annahmen und werden in D2 bestätigt oder geändert.
- **Vorher ist der Rechner eingerichtet** wie in Abschnitt 1 der [Anleitung für den ersten Start](../../docs/runbooks/first-bring-up.md). Jeder Befehl läuft dann in einem neuen Terminal, der Ordner ist egal. Prüfen: `python3 -m homemy_l2 --help` zeigt eine Liste.
- Am 26. und 27.12.2026 ist jeder Befehl von D1a bis D3 einmal ausgeführt worden, mit dem nachgebildeten L2 an seiner echten Netzwerkadresse. Was dabei nicht ging, ist hier berichtigt. Auf dem echten Rechner und mit dem echten L2 ist noch nichts gelaufen.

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
- **Kein eigener Wandler:** Der L2 läuft am 12-V-Wandler des PCs, einem Victron Orion-Tr 48/12 (gekauft, [ANSCHLUSS.md](ANSCHLUSS.md)).
- Selbstrückstellender Schutz Littelfuse RUEF250 für die Plusader zum L2, ein paar Stück als Reserve. Keine Schmelzsicherung. Nicht RGEF250 oder RXEF250, die vertragen zu wenig Spannung oder Strom.
- Netzwerkkabel, Kabel mit Hohlstecker 3,5 × 1,35 mm, Leitung 0,75 mm².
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

Alle Motoren stromlos, beide Arme hängen. Der L2 läuft am 12-V-Wandler des PCs, der vorher ohne L2 geprüft und auf 12,0 V gestellt ist, über das Kabel mit dem geprüften Schutz ([ANSCHLUSS.md](ANSCHLUSS.md)). Ist er noch nicht eingebaut, genügt hier das mitgelieferte Netzteil, denn der Roboter steht.

1. Roboter gerade vor eine freie, glatte Wand stellen, 0,80 m zwischen Sockelvorderkante und Wand. Links und rechts messen, höchstens 1 mm Unterschied. Auf 50 cm Breite sind 2 mm schon 0,2°.
2. `python3 -m homemy_l2 einmessen --wand 0.80` ausführen, den Roboter nicht berühren.
3. Stimmt alles, mit `--speichern` wiederholen. Die Werte bleiben auf dem PC und kommen nicht ins Repo.
4. Frontteil abnehmen, wieder ansetzen und noch einmal messen.
5. Ansehen: `ros2 launch homemy_l2 l2.launch.py arms:=false`, solange noch kein Arm montiert ist. Im Protokoll muss „L2 mount: measured“ stehen. In einem zweiten Terminal `rviz2 -f base_footprint`, dort „Add“, „By topic“, unter `/l2/obstacles` „PointCloud2“. Im freien Raum darf vor dem Roboter nichts übrig bleiben.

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
| Punkte in der Luft: möbliertes Zimmer, HomeMY mittendrin, 20 s bewegt sich nichts | `luft --name "Zimmer mit Stühlen"` | höchstens 20 falsche Hindernisse je Messung |
| Tischkante in 0,1, 0,3 und 0,8 m | `kante --abstand 0.3 --hoehe 0.75`, Höhe mit dem Maßband | höchstens 1,5 cm* und 3°* daneben, Höhe höchstens 1 cm |
| Küchenzeile in 0,3 und 0,8 m, so wie sie im Alltag steht, mit allem darauf | `kante --abstand 0.3 --hoehe 0.92` | dasselbe; in 0,3 m sieht der L2 die Oberseite in mindestens 40 % der Messungen*. Dort entscheidet HomeMY später, ob er heranfährt |
| 1 Stunde Betrieb, Front geschlossen, Fühler am Halter neben dem L2 | `dauer` | ohne Fehler; unter 60 °C am Halter*, Unitree erlaubt 85 °C an der Unterseite |

**Sieht er die Oberseite der Küchenzeile zu selten,** rauscht der L2 stärker als angenommen, oder sie ist höher als 0,92 m. Dann vor der ersten Fahrt an die Zeile mit dem gemessenen Rauschen nachrechnen (`tischanfahrt.py hoch <arm.urdf> --rauschen …`) und notfalls in der örtlichen Datei bei `table_approach` `highest: 0.79` eintragen. HomeMY lehnt hohe Flächen dann ab, Tische gehen weiter.

**Bleiben bei `luft` zu viele falsche Hindernisse,** misst der L2 an Kanten unsauberer als in der Simulation. Dann mit `luft --lonely 8` noch einmal messen, notfalls mit 12, und erst wenn das nicht reicht auch mit `--apart 0.04`. Was genügt, kommt in die örtliche Datei: `lonely` bei `l2_filter`, `apart` bei `l2_driver`. Danach `erkennen` mit dem dünnen Stuhlbein wiederholen, es darf nicht verschwinden. Ein Punkt in der Luft neben dem eigenen Turm hielte HomeMY sonst in einer engen Tür an ([Entscheidung](../../docs/decisions/2026-12-28-points-in-the-air-l2.md)).

Hinter dem Gegenstand muss bei `erkennen` 1 m frei sein. Zum Schluss zeigt `messen bericht` alles als Tabelle und nennt, was noch fehlt. **Diese Tabelle gehört ins Repo**, aber ohne Angaben zu deiner Wohnung in den Namen.

Von Hand, mit laufendem Treiber und Filter, also `ros2 launch homemy_l2 l2.launch.py arms:=false` in einem anderen Terminal:

| Messung | So geht es | Soll |
| --- | --- | --- |
| Gegenstand im Greifer, erst wenn die Arme montiert sind (dann ohne `arms:=false`) | Flasche, Tasse und Dose in „Tragen“, „Tragen am Tisch“ und in der Haltung zum Fahren, eine Flasche auch schräg von oben gegriffen. Danach den Greifer leer melden | gehalten: kein Hindernis; leer gemeldet: Hindernis |
| Punkte in der Luft neben der Hand, auch erst mit montierten Armen | Tasse in der Haltung zum Fahren, die Hand 5 bis 10 cm neben einem offenen Türblatt, in RViz `/l2/obstacles_near` ansehen und aufschreiben, wie weit von der Hand entfernt Punkte in der Luft stehen | An einer engen Tür zählen sie nicht ([warum](../../src/homemy_l2/PROTECTION.md#with-full-hands)). Hält HomeMY dort später doch grundlos an, `beside_arms` von 0.02 auf 0.03 |
| Blick zur Seite | HomeMY gerade neben eine glatte Wand stellen, 60 cm von seiner Mitte entfernt. In RViz `/l2/surroundings` ansehen: Wie weit vor der Vorderkante des Sockels beginnen die Punkte an der Wand? | 6 bis 12 cm*. Ab 17 cm sieht er nur 70° statt 77° weit zur Seite. Dann kennt er am Tisch auch nach 1,05 m Anlauf zu wenig Platz hinter der Schulter (gerechnet 36 statt 46 cm), und schon mit 42 cm fand der Arm meist keinen Weg. Aufschreiben |
| Anlaufzeit | `pruefen` starten, dann den kalten L2 einschalten, dreimal | aufschreiben, für den Start des Roboters |
| Alter der Daten | `ros2 topic delay /l2/obstacles_near`, nach einigen Sekunden steht da „average delay“, Ende mit Strg+C | unter 0,2 s |
| Rechenlast | `top` mit allen Knoten | aufschreiben. Mit dem jetzigen Wandler (110 W) ist der Prozessor auf 45 W begrenzt; PC und L2 zusammen höchstens 85 W an 12 V |

## D3: Fehler erzwingen

Motoren stromlos. Die Software des Roboters ist beendet: Es laufen nur die Programme des L2, und die startet das Prüfprogramm selbst. Der Fahrbefehl ist nur eine Nachricht, sie endet in diesem Programm. Vor dem Roboter sind 2 m frei.

```bash
python3 -m homemy_l2 fehler
```

Es sagt dir Schritt für Schritt, was zu tun ist, und piept dabei. Ob der Schutz anhält, wie schnell und mit welcher Meldung, sieht es selbst. Jeder Fall kommt dreimal dran:

| Fall | Wer |
| --- | --- |
| Netzwerkkabel ab · 12 V ab · Kopf sanft mit einem Tuch angehalten (laut Handbuch läuft er danach von selbst wieder an) · Fenster abgedeckt | du, jeweils 5 s |
| Hand, Karton und Brett 5 cm vor dem Sockel | du, jeweils 5 s |
| Kopf 15 s angehalten, nur einmal | du |
| Lage der Räder fehlt · Programme abgestürzt: Filter, Kollisionswächter, Treiber, Tempobegrenzer, Halteriegel, Verwalter | das Prüfprogramm |

- **Erste Hälfte: Nur ein Mensch gibt frei.** Nach jedem Halt muss der Roboter stehen bleiben, auch wenn der Fehler behoben ist. Freigeben übernimmt das Prüfprogramm für dich, das geht nur hier, weil sich nichts bewegt.
- **Zweite Hälfte: Der Roboter hilft sich selbst.** Ist der Fehler behoben, muss er von selbst weiterfahren.
- **Pause machen** geht jederzeit mit Strg+C. Derselbe Befehl macht beim nächsten Mal bei dem weiter, was noch fehlt. „s“ und Enter überspringt einen Fall, `--nur Kabel` macht nur diesen, `--neu` auch die bestandenen.
- **Den PC einmal neu starten,** dann `python3 -m homemy_l2 fehler --nur Einschalten`: Auch danach fährt er erst nach einer Freigabe.

| Abnahme D3 | Soll |
| --- | --- |
| `python3 -m homemy_l2 fehler --bericht` | „Alle Fälle dieses Programms sind bestanden.“ **Diese Tabelle gehört ins Repo** |

Zwei Dinge prüft das Programm noch nicht:

- **Erst mit montierten Armen:** Armstellung weg, Greifermeldung mit einer Flasche in der Hand weg, Karton vor der gehaltenen Flasche. Er muss jedes Mal halten.
- **Der Blick nach hinten:** Einen Karton 15 und dann 30 cm hinter den Sockel stellen. Die ganze Software gesperrt starten, wie in Abschnitt 4 der [Anleitung für den ersten Start](../../docs/runbooks/first-bring-up.md), mit `use_l2:=true l2_arms:=false` dahinter. In `ros2 topic echo --once /l2/arms_free` ist `back` der letzte Wert vor den vieren mit `only_l2`: etwa 0,15 und 0,30. Ist der Stecker des kleinen LiDAR gezogen, `.nan`.

## D4: Erste Fahrt mit Halt

**Nur mit deiner ausdrücklichen Freigabe, und jemand hat die Hand am Not-Halt.** Voraussetzung sind der abgenommene Antrieb, der unabhängige Not-Halt und die bestandene Stufe D3. Eine Karte braucht es noch nicht.

**HomeMY fährt in dieser Stufe nie von selbst.** Du hältst das Steuerkreuz gedrückt, und der Schutz muss ihn trotzdem anhalten. Lässt du los, steht er sofort.

**Fällt der Rechner aus, hilft Loslassen nicht, und der L2 hält nichts mehr an.** Die Räder drehen dann mit der letzten Geschwindigkeit weiter ([bekannte Lücke](../../contracts/hardware/drivebase-commissioning.md#known-gap-no-watchdog-in-the-motors)). Das gilt für jede Fahrt, auch später für Aufträge. Dann sofort am Handtaster „Räder aus“ drücken oder den Not-Halt. Ein möglicher Grund ist ein leerer Akku: Bei rund 28 V geht der Rechner zuerst aus. Vor jeder Fahrt nachsehen, dass der Akku im Stand mehr als 35 V hat ([Testzeit ohne PMU](../power-management-unit/testzeit-ohne-pmu/README.md)).

Vorher entscheiden, ob die Programme des L2 gegen Zugriffe aus dem Heimnetz abgeschottet werden. Du hast das im Dezember 2026 erst einmal vertagt.

Für beide Teile läuft das Startprofil **ohne** `use_l2:=true`, und in der App ist „Von Hand fahren“ an. Den Kartiermodus nicht: Er beginnt jedes Mal eine neue Karte.

1. **Bremse messen.** 3 m sind frei. Du fährst geradeaus und lässt los, fünfmal. Das Programm hört nur zu:

   ```bash
   python3 -m homemy_l2 fahrt bremse
   ```

   Es vergleicht den Halteweg mit dem, womit die Schutzzonen rechnen. Dann rechnet es mit der Reaktion aus D3 aus, wie viel bei 0,12 m/s vor etwas bleibt, das plötzlich auftaucht. Schneller fahren Aufträge nicht. Steht dort FEHLER: nicht weitermachen und melden, dann werden die Zonen neu gerechnet.
2. **Auf Hindernisse zufahren.** Bereit liegen ein weicher Karton, Schaumstoff für die Kanten und ein Zollstock.

   ```bash
   python3 -m homemy_l2 fahrt hindernisse
   ```

   Das Programm startet den L2 dazu und setzt ihn zwischen Steuerkreuz und Motoren. Es sagt dir, was zu tun ist, und piept dabei. Einmal je Reihe misst du mit dem Zollstock nach. Karton, Tischkante, Regalbrett, offene Schublade und Stuhl kommen jeweils so dran:

   | Tempo | Wie oft | Was geprüft wird |
   | --- | --- | --- |
   | 0,05 m/s | fünfmal | der Halt beim Herankriechen, etwa an einen Tisch |
   | 0,12 m/s | fünfmal | nur der harte Halt (deine Entscheidung vom 27.12.2026). Der sanfte Tempobegrenzer davor ist umgangen, sonst käme der harte Halt nie an die Reihe |
   | 0,12 m/s wie im Alltag | einmal | der Tempobegrenzer hält schon vorher sanft an |

   - Vorwärts bremst der Schutz. **Rückwärts und beim Drehen schützt nichts,** wie sonst auch von Hand.
   - Solange diese Prüfung läuft, nur den Controller benutzen. Das Steuerkreuz in der iPhone-App fährt immer ohne Schutz, auch hier. Das ist so gewollt: Wer von Hand fährt, passt selbst auf ([Entscheidung](../../docs/decisions/2026-12-23-no-collision-protection-by-hand.md), von dir am 29.12.2026 bestätigt).
   - **Für die Person am Not-Halt:** Stürzt das normale Controller-Programm genau dann ab, wenn du drückst, bremst der Schutz bei dieser einen Fahrt nicht. Dann helfen nur Loslassen oder der Not-Halt.
   - Nach einem harten Halt öffnet erst dein nächster Druck aufs Steuerkreuz wieder.
   - Strg+C, „s“, `--nur Stuhl` und `--neu` wie in D3.
   - Solange das Programm läuft, macht nur das Steuerkreuz etwas, R1 für schnelleres Fahren nicht. Stürzt es ab, steht HomeMY, und das Steuerkreuz bleibt stumm. `robot_check` sagt dann nur „niemand drückt das Steuerkreuz“. Abhilfe: das Startprofil neu starten.

| Abnahme D4 | Soll | In der Simulation (27.12.2026) |
| --- | --- | --- |
| Bremse | „ok“ in beiden Zeilen | Halteweg 1,8 cm bei 0,12 m/s |
| Restabstand, ohne Berührung | mindestens 2 cm | 3,4 bis 4,6 cm bei 0,05 m/s, 7,9 bis 9,0 cm beim harten Halt, 10,4 bis 12,4 cm wie im Alltag |
| `python3 -m homemy_l2 fahrt bericht` | „Alle Fahrten dieses Programms sind bestanden.“ **Diese Tabelle gehört ins Repo** | |

Fahren Aufträge später schneller, gehören dieselben Prüfungen mit dem neuen Tempo dazu.

**Mit montierten Armen:** Neben Möbeln dreht er sich langsam weiter, bis 4 cm übrig sind, um eine tragende Hand 5 cm (deine Entscheidung vom 30.12.2026). Das letzte Stück dreht er mit 3° je Sekunde. Bei den ersten beaufsichtigten Aufträgen dort nachmessen, wo er neben etwas stehen bleibt: mindestens 3,5 cm. Ruckelt er so langsam oder dreht gar nicht, melden, dann wird das kleinste Tempo erhöht (`SLOWEST_TURN` in `governor.py`). In „Tragen“ dreht der Roboter höchstens mit etwa 0,55 rad/s zur Seite des Arms, in „Tragen am Tisch“ gar nicht. Er dreht um die Radachse: Beim Wegdrehen von einer Wand das Heck beobachten, es schwenkt bis 9 cm über die Sockelseite hinaus.

## D5: Abnahme

Aufschreiben und als Entscheidung ins Repo: erlaubtes Höchsttempo, bekannte Lücken, geänderte Grenzwerte, wann neu eingemessen wird. Danach läuft der L2 im Alltag mit: das Startprofil mit `use_l2:=true` starten. Nach Halten und Störungen gibt sich der Roboter dann selbst frei. Wie es gerade steht, sagt die Zeile „L2“ von `ros2 run homemy_bringup robot_check`.

**Hält ihn der Tempobegrenzer sanft an, 10 bis 17 cm vor einem Hindernis, fährt er ohne Freigabe weiter, sobald der Weg frei ist.** Das ist so gewollt.

## Danach: erste Anfahrt an Tisch, Küchenzeile und Regal

Vorschlag vom 26.12.2026, das Regal kam am 27.12. dazu, vorher zu besprechen. **Nur mit deiner ausdrücklichen Freigabe, und du stehst mit dem Not-Halt daneben.** Voraussetzung ist D5. Beide Arme hängen und bewegen sich nicht. Am Tisch bleiben vor dem L2-Gehäuse nur 5 cm, deshalb Schaumstoff an die Kante, oben bündig mit ihr. Seine Vorderseite ist dann die Kante, für den L2 und für das Maßband.

Das Startprofil läuft mit `use_l2:=true`, Karte und mindestens ein Raum mit Fahrziel sind gespeichert. Durch alles führt ein Programm:

```bash
python3 -m homemy_l2 fahrt tisch                    # was noch fehlt, der Reihe nach
python3 -m homemy_l2 fahrt tisch --nur attrappe     # nur diese Reihe
python3 -m homemy_l2 fahrt bericht                  # alle Ergebnisse und was noch fehlt
```

1. **Hinstellen.** Es sagt, was gebraucht wird. Die Attrappe stellst du vor HomeMY. Vor alles andere fährt er selbst: Leg in der App ein Fahrziel an, am besten 1 m vom Sockel bis zur Kante, mindestens 65 cm, mit Blick zu ihr. Oder schalte dort „Von Hand fahren“ ein, fahr ihn mit dem Controller hin und schalte es wieder aus; von Hand schützt ihn nichts vor Zusammenstößen. **Nicht schieben:** Die Getriebe halten die Räder auch ohne Strom fest, und er kippt leicht. Dann tippst du ein, wie viele cm es vom Sockel bis unter die Kante sind, und siehst nach, ob die Stelle für den Arm auf der Fläche liegt: 31 cm links von seiner Mitte, mit `--arm rechts` rechts davon. Nach der ersten Anfahrt kennt er die Kante selbst.
2. **Freigeben.** Er fährt jedes Mal erst nach deinem „ja“, und nur eines, das du nach der Frage tippst, zählt. Enter hält ihn an, der Not-Halt sofort. Auch Strg+C, Strg+Z und ein geschlossenes Fenster beenden den Auftrag. Das Programm gibt nur dieselben Aufträge wie die App; Schutz und Bewegungsfreigabe entscheiden wie immer.
3. **Nachmessen.** Kleb vorher zwei Marken auf die Vorderseite des Turms, 10 cm links und 10 cm rechts von seiner Mitte. Weiter außen ist sie rund. Am Ziel misst du von jeder Marke waagrecht bis zur Kante. Daraus werden Abstand und Schieflage, und was der L2 dazu meint, steht daneben. Dass die Vorderseite 14 cm vor den Schultern liegt, weiß das Programm aus dem Körpermodell (`hardware/arm-body-model/homemy.yaml`); am gebauten Roboter einmal nachmessen. **Am runden Tisch** hältst du stattdessen eine gerade Latte waagrecht vorn an die Platte: Sie berührt den Tisch und ist von beiden Marken gleich weit weg. Dann misst du einmal bis zur Latte.
4. **Zurück.** Nach dem nächsten „ja“ fährt er gerade zurück und noch einmal hin. Ein Klebestreifen neben dem Rad zeigt dir, ob er wirklich gerade fuhr.

| Reihe | Was geschieht |
| --- | --- |
| Attrappe, 5-mal | ein glattes Brett auf Kartons, 75 cm hoch, mindestens 80 cm breit und 50 cm tief |
| Tisch, 5-mal | ein echter Tisch, gerade davor |
| Start daneben und schief, 2-mal | 20 cm neben der Linie und 15° verdreht, erst links, dann rechts; dorthin fährt er selbst |
| Platz zu weit hinten | 45 cm hinter der Kante: Er muss einen halben Meter davor ablehnen |
| Karton im Weg, Netzwerkkabel ab | wartet und fährt von selbst weiter |
| Not-Halt | steht, bis ein neuer Auftrag kommt |
| Jemand daneben | 3 Minuten lang niemand in der Nähe, dann misst du den Platz neben ihm nach und trittst links, rechts und schräg hinter ihn |
| Küchenzeile, leer und wie im Alltag, je 5-mal | dafür muss das Paket des Arms installiert sein. Steht beim Start „no roboterarm_planning here“ im Protokoll, fehlt es, und er lehnt die Zeile ab |
| Regal, zwei Böden, je 5-mal | ohne Türen, zwischen 55 und 92 cm hoch. Du misst jeden Boden vorher auf den Zentimeter |
| Schrank, 5-mal | eine Tür neben dem Roboter offen, die andere zu, und jedes Mal von selbst weiter in ein anderes Zimmer. Die Karte kennt den Schrank nur geschlossen, die Ortung muss das aushalten ([Entscheidung](../../docs/decisions/2026-12-27-position-at-an-open-cupboard.md)). HomeMY vorher einschalten, nicht erst dort: Einen Meter vor dem offenen Schrank eingeschaltet fand er in der Simulation seinen Platz auf der Karte nicht |
| Runder Tisch, 5-mal, nur wenn es einen gibt | 60 bis 150 cm breit, dazu eine gerade Latte. HomeMY steht so davor, dass die Tischmitte etwa 31 cm links von seiner Mitte liegt, mit `--arm rechts` rechts davon. Wer keinen hat, tippt „s“, im Bericht fehlt dann nichts |

| Abnahme | Soll | In der Simulation (28.12.2026) |
| --- | --- | --- |
| Abstand Schulter bis Kante mit dem Maßband, je Fläche fünfmal | höchstens 3 cm näher und 2 cm weiter als gewollt: 28 cm am Tisch, 37 bis 43 cm an der Zeile | Tisch: 26,9 bis 27,6 cm |
| Schief zur Kante | höchstens 3° | höchstens 0,3° |
| Höhe des Bodens im Regal mit dem Maßband | höchstens 1 cm daneben, und immer der genannte Boden | |
| Platz neben dem Roboter mit dem Maßband | 0 bis 3 cm mehr als gemeldet, nie weniger | 0,8 bis 1,3 cm mehr |
| Niemand in der Nähe | 3 Minuten lang nur „ok“. Meldet er trotzdem jemanden, misst der kleine LiDAR an Kanten mehr Punkte in der Luft als angenommen: `RAYS` in `scan.py` erhöhen, bis es ruhig ist, höchstens auf 12 | ruhig |
| Jemand tritt daneben | binnen einer Sekunde bemerkt, der Platz endet vor ihm; geht er weg, ist wieder alles frei, manchmal erst nach einer Minute | an allen vier Plätzen bemerkt, danach wieder frei |
| Weg vom offenen Schrank | fünfmal, ohne dass jemand hilft | viermal von vieren, und weiter bis in die Küche |
| Rückweg | gerade bis 68 cm vor der Kante, höchstens 2 cm zur Seite | 67,3 bis 67,8 cm, höchstens 0,5 cm zur Seite |
| Störungen | wartet und fährt von selbst weiter; nach dem Not-Halt steht er bis zum neuen Auftrag | Kabel und Not-Halt bestanden, der Karton nur im Einzeltest |
| Berührungen | keine | keine |
| `python3 -m homemy_l2 fahrt bericht` | „Alle Anfahrten dieses Programms sind bestanden.“ **Diese Tabelle gehört ins Repo**, sie enthält nur Maße, keine Orte | |

Wer genauer zusehen will: `ros2 topic echo --full-length /table_approach/state std_msgs/msg/String` sagt, was er gerade tut, `/l2/table_space` und `/l2/table_space/state`, wie viel Platz er neben sich sieht.

## Bewusst offen

Seit dem 31.12.2026 bleibt die Software des L2, wie sie ist, bis der echte Sensor gemessen ist ([Entscheidung](../../docs/decisions/2026-12-31-l2-frozen-until-the-sensor.md)). Fünf Punkte sind deshalb offen. Sieh sie dir bei den ersten beaufsichtigten Aufträgen an und melde sie nur, wenn sie stören:

- **Lehnen, die über die Stuhlbeine hinausragen:** Fährt HomeMY zwischen Möbeln eng an so einem Stuhl vorbei, miss nach, wie viel Luft zwischen Lehne und Ellbogen bleibt (knapp 1 m hoch). Unter 2 cm: melden.
- **Langes Warten dicht neben etwas:** Steht HomeMY länger als 5 Minuten neben einer Arbeitsplatte oder etwas, das auf Ellbogenhöhe hängt, vergisst er, was sein Arm verdeckt. Dreht er sich danach auf der Stelle, kommt der Ellbogen näher heran als 4 cm, gerechnet aber ohne Berührung. Schau dort beim ersten Mal hin.
- **Jemand geht dicht am Arm vorbei:** Stand jemand höchstens etwa 6 cm neben einem Arm und geht weg, während HomeMY steht, dann dreht er sich womöglich bis zu 5 Minuten lang nicht zur anderen Seite. Fährt er ein Stück zurück, geht es wieder. Melde es, wenn er minutenlang so stehen bleibt.
- **Wenig Platz vor dem Tisch:** Sind zwischen Tischkante und den Möbeln dahinter weniger als etwa 1,40 m frei, kennt HomeMY zu wenig Platz hinter seiner Schulter. Schon mit 42 cm fand der Arm in vier von sechs Versuchen keinen Weg (Simulation). Dann holt er nichts und meldet „zu kurz angefahren“ oder „zugestellt“. Zum Abstellen reicht ihm ein kürzerer Anlauf, 0,85 m. Eine Lösung ist gerechnet, aber nicht gebaut: Er schaut sich vor dem Heranfahren kurz nach beiden Seiten um.
- **Schief am Tisch:** Steht HomeMY nicht ganz gerade vor der Kante, kann der Platz, den er neben sich meldet, um bis zu 4 cm falsch sein.

## Pflege und Rückweg

- Fenster einmal im Monat* mit einem weichen Tuch wischen, bei Bedarf mit etwas Alkohol.
- Neu einmessen, wenn Sensor, Halter oder Frontteil bewegt wurden oder nach einem Stoß.
- **Zurück:** L2 aus den Hindernisquellen nehmen. Ohne ihn darf der Roboter nur in dem Bereich fahren, der für den STL-27L allein nachgewiesen ist.
