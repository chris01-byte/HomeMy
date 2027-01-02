# homemy_docking

Bringt HomeMY auf dem letzten Meter in die Ladestation und wieder heraus, und entscheidet, wann das Laden endet. Der Vertrag mit allen Zahlen, Themen und Fehlernummern steht in [`contracts/hardware/charging-station.md`](../../contracts/hardware/charging-station.md).

**Stand:** in der Rechnung und mit nachgebildeter Station geprüft, nie an einem Roboter. Ohne `module_port` ist das Programm wirkungslos: Es hält sich nie für angedockt und gibt nur auf einen Auftrag hin Geschwindigkeiten aus.

| Datei | Aufgabe |
| --- | --- |
| `station.py` | Form der Station und Rechnen mit Lagen |
| `notch.py` | findet die Kerbe der Station im Bild des kleinen LiDAR (STL-27L) und misst, wo die Station steht |
| `docking.py` | der Ablauf der Anfahrt (`Approach`) und des Abdockens (`Leave`), ohne ROS |
| `charging.py` | Ladeende, neu beginnen, Temperatur, „beim Laden aus“ |
| `module_link.py` | USB-Leitung zum Ladebaustein am Akku |
| `docking_node.py` | verbindet alles mit ROS |

## Ablauf der Anfahrt

1. Es sucht die Kerbe dort, wo der Auftrag oder die Karte sie nennt, sonst geradeaus. Erst wenn fünf Messungen auf 2 cm und 2° übereinstimmen, bewegt es sich.
2. Es fährt vor die Mitte, dreht sich zur Station und kommt mit 0,10, dann 0,05 und zuletzt 0,02 m/s gerade heran. Wo die Station steht, misst es dabei weiter.
3. An den Kontakten wartet es auf die Versorgung durch die Station.

Zwischen dem Befehl und dem Stillstand der Räder vergehen rund 0,35 s (gemessen in der Simulation der ganzen Kette). Das Programm rechnet den Weg, den HomeMY dabei noch rollt, überall mit ein (`lag_s`).

Der LiDAR misst laut Datenblatt bis zu 15 mm falsch, und zwar gleich bleibend. Beim ersten Andocken tastet sich HomeMY deshalb in Schritten von 4 mm an die Kontakte. Antwortet die Station, schaltet sie noch einmal kurz ab, er drückt die Federn ganz an, und erst dann wird geladen. Danach kennt er die Abweichung und fährt in einem Zug an. Die Lage auf der Karte und diese Abweichung stehen in `~/.local/state/homemy/charging_station.json`. Die Datei gehört zur Wohnung und nicht ins Repository.

## Starten

```bash
ros2 launch homemy_docking docking.launch.py
```

`module_port` (zum Beispiel `/dev/serial/by-id/...`) gehört in die eigenen Werte des Roboters (`~/.config/homemy/robot_local.yaml`, Abschnitt `docking`). Eine andere Datei nennt man mit `docking_params_file:=...`; startet `robot.launch.py` alles zusammen, gilt dessen `robot_params_file`. `stop_before_m` ist 0,05: HomeMY bleibt 5 cm vor den Kontakten stehen, bis der Hindernisschutz die Station als Ausnahme kennt.

## Tests

```bash
python3 -m pytest -q test
```

Ohne ROS laufen alle bis auf `test_docking_node.py`. Die Zahlen daraus sind gerechnet: je 12 Anfahrten aus 0,85 bis 1,15 m, bis 15 cm seitlich, bis 20° schräg, mit 5 mm Rauschen und bis 15 mm gleich bleibendem Fehler des LiDAR, 1 % falschem Radumfang und 0,33 s Verzögerung des Antriebs. Alle kommen an, höchstens 5 mm neben der Mitte, die Kontakte 14 bis 18 mm gedrückt. Mit 0,1 bis 0,45 s Verzögerung sind es 10 bis 22 mm, der Anschlag liegt bei 28 mm.

## Grenzen

- Die Bewegung eines echten Antriebs, Teppichkanten und der echte LiDAR auf 5 bis 30 cm sind nicht geprüft. Dafür ist der beaufsichtigte Versuch mit `stop_before_m: 0.05` da.
- Eine Sockelleiste oder ein Kabel vor der Station sieht der kleine LiDAR nicht, er misst 16 cm über dem Boden.
- Wird die Station verstellt, findet HomeMY sie nur im Umkreis von 50 cm um den gemerkten Platz. Danach hilft „Platz merken“ in der App (`/homemy/charging/remember_station`).

**Rückfallweg:** `docking.launch.py` nicht starten oder `module_port` leer lassen. Kein anderes Programm hängt von diesem ab.
