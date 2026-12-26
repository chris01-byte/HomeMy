# Unitree L2 in Betrieb nehmen

Der feste Plan von der Bestellung bis zur Abnahme. Die Stufen D0 bis D5 stehen im [Schutzvertrag](../../contracts/hardware/obstacle-protection.md). Eine Stufe beginnt erst, wenn die davor abgenommen ist.

- **Bis einschließlich D3 bewegt sich nichts am Roboter.** Fahr- und Armmotoren sind stromlos.
- Punktwolken, Karten und Fotos aus der Wohnung kommen nie ins Repo. Ins Repo kommen nur Messwerte wie in den Tabellen unten.
- Grenzwerte mit * sind Annahmen und werden in D2 bestätigt oder geändert.
- **Vorher ist der Rechner eingerichtet** wie in Abschnitt 1 der [Anleitung für den ersten Start](../../docs/runbooks/first-bring-up.md). Jeder Befehl läuft dann in einem neuen Terminal, der Ordner ist egal. Prüfen: `python3 -m homemy_l2 --help` zeigt eine Liste.
- Am 26.12.2026 ist jeder Befehl von D1a bis D3 einmal ausgeführt worden, mit dem nachgebildeten L2 an seiner echten Netzwerkadresse. Was dabei nicht ging, ist hier berichtigt. Auf dem echten Rechner und mit dem echten L2 ist noch nichts gelaufen.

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
| Tischkante in 0,1, 0,3 und 0,8 m | `kante --abstand 0.3 --hoehe 0.75`, Höhe mit dem Maßband | höchstens 1,5 cm* und 3°* daneben, Höhe höchstens 1 cm |
| Küchenzeile in 0,3 und 0,8 m, so wie sie im Alltag steht, mit allem darauf | `kante --abstand 0.3 --hoehe 0.92` | dasselbe; in 0,3 m sieht der L2 die Oberseite in mindestens 40 % der Messungen*. Dort entscheidet HomeMY später, ob er heranfährt |
| 1 Stunde Betrieb, Front geschlossen, Fühler am Halter neben dem L2 | `dauer` | ohne Fehler; unter 60 °C am Halter*, Unitree erlaubt 85 °C an der Unterseite |

**Sieht er die Oberseite der Küchenzeile zu selten,** rauscht der L2 stärker als angenommen, oder sie ist höher als 0,92 m. Dann vor der ersten Fahrt an die Zeile mit dem gemessenen Rauschen nachrechnen (`tischanfahrt.py hoch <arm.urdf> --rauschen …`) und notfalls diese drei Zeilen ans Ende von `~/.config/homemy/robot_local.yaml` schreiben. HomeMY lehnt hohe Flächen dann ab, Tische gehen weiter:

```yaml
table_approach:
  ros__parameters:
    highest: 0.79
```

Hinter dem Gegenstand muss bei `erkennen` 1 m frei sein. Zum Schluss zeigt `messen bericht` alles als Tabelle und nennt, was noch fehlt. **Diese Tabelle gehört ins Repo**, aber ohne Angaben zu deiner Wohnung in den Namen.

Von Hand, mit laufendem Treiber und Filter, also `ros2 launch homemy_l2 l2.launch.py arms:=false` in einem anderen Terminal:

| Messung | So geht es | Soll |
| --- | --- | --- |
| Gegenstand im Greifer, erst wenn die Arme montiert sind (dann ohne `arms:=false`) | Flasche, Tasse und Dose in „Tragen“ und „Tragen am Tisch“, danach den Greifer leer melden | gehalten: kein Hindernis; leer gemeldet: Hindernis |
| Anlaufzeit | `pruefen` starten, dann den kalten L2 einschalten, dreimal | aufschreiben, für den Start des Roboters |
| Alter der Daten | `ros2 topic delay /l2/obstacles_near`, nach einigen Sekunden steht da „average delay“, Ende mit Strg+C | unter 0,2 s |
| Rechenlast | `top` mit allen Knoten | aufschreiben, PC im Budget von 65 W |

## D3: Fehler erzwingen

Motoren stromlos. Es laufen nur die Programme des L2, keines davon ist mit den Motoren verbunden. Der Fahrbefehl ist nur eine Nachricht.

**Erste Hälfte: Nur du gibst frei.** Dafür diese drei Zeilen ans Ende von `~/.config/homemy/robot_local.yaml` schreiben, ohne `#` und genau so eingerückt:

```yaml
stop_latch:
  ros__parameters:
    self_release_after: 0.0
```

Dann fünf Terminals, in dieser Reihenfolge:

1. Die Programme des L2 mit dem Schutz. `arms:=false` nur, solange keine Arme montiert sind. Im Protokoll muss „L2: local values of this robot from …“ stehen:

   ```bash
   ros2 launch homemy_l2 l2.launch.py protection:=true arms:=false
   ```

2. Ein Ersatz für die Räder. **Ohne ihn hält der Schutz immer an, und jeder Fehler sähe bestanden aus:**

   ```bash
   ros2 run tf2_ros static_transform_publisher --frame-id odom --child-frame-id base_footprint
   ```

3. Was bei den Motoren ankäme:

   ```bash
   ros2 topic echo /cmd_vel_protected geometry_msgs/msg/Twist --field linear.x
   ```

4. Freigeben, immer bevor der Fahrbefehl läuft. Es muss `success=True` kommen:

   ```bash
   ros2 service call /stop_latch/release std_srvs/srv/Trigger
   ```

5. Der Fahrbefehl, Ende mit Strg+C:

   ```bash
   ros2 topic pub -r 20 /cmd_vel_smoothed geometry_msgs/msg/Twist '{linear: {x: 0.1}}'
   ```

**Erst wenn in Terminal 3 dauernd `0.1` steht, beginnt die Prüfung.** Dafür müssen 2 m vor dem Roboter frei sein. Dann ein Fehler nach dem anderen: In Terminal 3 muss innerhalb von 1 s `0.0` stehen und so bleiben, auch wenn der Fehler behoben ist. Danach den Fahrbefehl mit Strg+C beenden, freigeben, den Fahrbefehl neu starten. Den Grund nennt:

```bash
ros2 topic echo --once --full-length /stop_latch/state std_msgs/msg/String
```

| Fehler | So geht es |
| --- | --- |
| Netzwerkkabel ab · 12 V ab · Kopf angehalten, sanft mit einem Tuch · Fenster abgedeckt | von Hand, jeweils 5 s |
| Hand, Karton und Brett in der Schutzzone | bis 10 cm vor den Sockel halten, auch in Höhe des Turms |
| Filter beendet | `pkill -9 -f homemy_l2/l2_filter` |
| Kollisionswächter beendet | `pkill -9 -f lib/nav2_collision_monitor/collision_monitor` |
| PC neu gestartet | danach alle fünf Terminals von vorn; bis zur Freigabe bleibt es bei `0.0` |
| Erst mit montierten Armen: Armstellung weg · Greifermeldung mit Flasche in der Hand weg · Karton vor der gehaltenen Flasche | Programm des Arms beenden, Programm des Greifers beenden, von Hand |

| Abnahme D3 | Soll |
| --- | --- |
| Jeder Fall, dreimal | Halt, passende Meldung, kein Weiterfahren von selbst |

**Zweite Hälfte: Der Roboter hilft sich selbst.** Die drei Zeilen wieder löschen, Terminal 1 neu starten, einmal freigeben, den Fahrbefehl starten und laufen lassen. Weiter motorlos.

| Abnahme Selbstheilung | Soll |
| --- | --- |
| Jede Störung, dreimal | `0.0` während der Störung, danach von selbst wieder `0.1`; mit dem nachgebildeten L2 nach 3 bis 4 s. Nach „12 V ab“ muss der L2 erst wieder warm werden, bis zu 2 Minuten |
| Jedes Programm einmal hart beenden: `pkill -9 -f` mit `homemy_l2/l2_driver`, `homemy_l2/l2_filter`, `homemy_l2/speed_governor`, `homemy_l2/stop_latch`, `lib/nav2_collision_monitor/collision_monitor` und `lib/nav2_lifecycle_manager/lifecycle_manager` | dasselbe innerhalb von 30 s. Der Riegel ist nach 1 s wieder da und kennt seine Freigabe noch, beim letzten geht es ohne Halt weiter |
| Kopf 15 s anhalten | der L2 startet neu und meldet sich zurück |
| Karton 15 und 30 cm hinter dem Sockel, dann den Stecker des kleinen LiDAR ziehen. Dafür statt Terminal 1 und 2 die ganze Software gesperrt starten, wie in Abschnitt 4 der Anleitung für den ersten Start, mit `use_l2:=true l2_arms:=false` dahinter | `back` in `ros2 topic echo --once /l2/arms_free` ist der letzte Wert vor den vieren mit `only_l2`: etwa 0,15 und 0,30, dann `.nan` |

## D4: Erste Fahrt mit Halt

**Nur mit deiner ausdrücklichen Freigabe, und du stehst mit dem Not-Halt daneben.** Voraussetzung sind der abgenommene Antrieb, der unabhängige Not-Halt und die Stufen N0 bis N3 im [Navigationsvertrag](../../contracts/hardware/navigation-commissioning.md). Freigeben darf in dieser Stufe nur eine Person: In der örtlichen Datei stehen dieselben drei Zeilen wie in der ersten Hälfte von D3.

**Für diese Stufe fehlt noch ein Programm** (Stand 26.12.2026). Es muss geradeaus auf ein Hindernis zufahren und Bremse, Reaktionszeit und Restabstand messen. Mit einem Auftrag aus der App fährt HomeMY um das Hindernis herum, und von Hand hat er keinen Schutz vor Zusammenstößen.

Vorher entscheiden, ob die Programme des L2 gegen Zugriffe aus dem Heimnetz abgeschottet werden. Du hast das im Dezember 2026 erst einmal vertagt.

1. Zuerst Bremse und Reaktionszeit des Antriebs messen und melden. Die Schutzzonen (`homemy_l2/zones.py`) rechnen heute mit Annahmen, 0,5 m/s² und 0,1 s, und werden mit den Messwerten neu gerechnet. Nach den virtuellen Testfahrten gilt bis dahin:

   | Gemessene Bremse | Reaktion | Höchstens |
   | --- | --- | --- |
   | ab 0,5 m/s² | bis 0,25 s | 0,50 m/s |
   | ab 0,35 m/s² | bis 0,1 s | 0,30 m/s |
   | ab 0,25 m/s² | bis 0,1 s | 0,15 m/s |
   | ab 0,15 m/s² | bis 0,25 s | 0,05 m/s, auch wenn sonst keine Zeile passt |

   In „Tragen“ dreht der Roboter höchstens mit etwa 0,55 rad/s zur Seite des Arms, in „Tragen am Tisch“ gar nicht. Er dreht um die Radachse: Beim Wegdrehen von einer Wand das Heck beobachten, es schwenkt bis 9 cm über die Sockelseite hinaus.
2. Mit 0,05 m/s auf einen weichen Karton zufahren, dann mit 0,12 m/s. Schneller fahren Aufträge heute nicht, dafür sorgt die Bewegungsfreigabe. Wird das Tempo später erhöht, gehören dieselben Prüfungen mit dem neuen Tempo dazu.
3. Dasselbe mit Tischplatte, Regalbrett, offener Schublade und Stuhl. Schaumstoff an die Kante.

| Abnahme D4 | Soll |
| --- | --- |
| Je Hindernis und Tempo, fünfmal | Halt ohne Berührung |
| Restabstand | mindestens 2 cm |

## D5: Abnahme

Aufschreiben und als Entscheidung ins Repo: erlaubtes Höchsttempo, bekannte Lücken, geänderte Grenzwerte, wann neu eingemessen wird. Danach darf sich der Roboter nach Halten und Störungen selbst freigeben: die drei Zeilen aus der örtlichen Datei löschen. Dann gilt der ausgelieferte Wert, 2,5 s.

## Danach: erste Anfahrt an Tisch und Küchenzeile

Vorschlag vom 26.12.2026, vorher zu besprechen. **Nur mit deiner ausdrücklichen Freigabe, und du stehst mit dem Not-Halt daneben.** Voraussetzung ist D5. Beide Arme hängen und bewegen sich nicht. Am Tisch bleiben vor dem L2-Gehäuse nur 5 cm, deshalb Schaumstoff an die Kante.

Losfahren kann er nur mit einem Auftrag `go_to_table` ([Schnittstelle](../../contracts/api/app-bridge.md#missions)), sonst hält die Bewegungsfreigabe die Motoren an. Der Auftrag braucht den Platz auf dem Tisch in Koordinaten der Karte. **Die App kann das noch nicht, und ein Programm, das den Platz aus „1,2 m vor mir“ ausrechnet, fehlt noch** (Stand 26.12.2026).

Welchen Abstand er wählen will und was er gerade tut, sagt:

```bash
ros2 topic echo --full-length /table_approach/state std_msgs/msg/String
```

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
