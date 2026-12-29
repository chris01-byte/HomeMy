# homemy_simulation

Ersatzteile für die Simulation. **Nie auf dem Roboter starten.** Jeder Knoten meldet beim Start eine Warnung, dass er simuliert.

| Knoten | Ersetzt | Verhalten |
| --- | --- | --- |
| `synthetic_map` | SLAM | Veröffentlicht `/map` erst nach dem ersten Einschalten des Kartiermodus. Jede neue Kartierfahrt beginnt klein und mit neuem Fingerabdruck. Solange der Controller „fährt“, wird jede Sekunde mehr von der Testwohnung sichtbar. Nach der Fahrt bleibt die letzte Karte veröffentlicht. |
| `sim_base` | Fahrantrieb, LiDAR, Odometrie, IMU: der **Prüfstand** | siehe unten |
| `sim_controller` | Funk-Controller, `joy_node`, Funkwächter und die Person am Controller | Sendet `/joy` und `/homemy/controller/link` mit 20 Hz. Mit `follow_route` fährt eine sorgfältige Person die Kartierroute der Welt mit dem Steuerkreuz ab: erst auf der Stelle zum nächsten Wegpunkt drehen, dann geradeaus. Ohne Route meldet das Steuerkreuz „vorwärts“ (Achse 7). Wer sich an die Linie hält (`"line": true` in der Weltdatei), sieht auch den Abstand: Kommt er irgendwo näher als 1 cm, fährt er gerade 40 cm zurück und setzt neu an. Mit weniger als 4 cm neben sich lenkt er im Bogen statt auf der Stelle, und solange eine Stützrolle an einer Schwelle ist, fährt er nur geradeaus. Mit `driving` false lässt die Person los; mit `connected` false ist der Controller aus und sendet nichts. Mit `radio_lost` true ist er außer Reichweite: `/joy` wiederholt die letzte Taste, der Wächter meldet ihn nach 0,15 s als weg, und nach 20 s meldet Linux ihn ab. Mit `with_app` true hat die Person das Handy in der Hand: Was sie drückt, geht wie aus der App an `/homemy/app_pad/pressed_json`; mit `radio_lost` kommt nichts an und danach alles auf einmal. |
| `sim_arms` | beide Arme, soweit sie das Fahren angehen (nur mit `carries` oder `arms_report:=true`) | Meldet die Gelenke beider Arme, den Hub ganz oben und ob ein Greifer etwas hält, wie die Arm-Software. Die Arme bewegen sich nicht |

Die Testwohnung von `synthetic_map` ist dieselbe wie im Mock der App: 48 × 36 Zellen zu 10 cm. Sie ist erfunden und keine echte Wohnung, und sie ist zu klein zum Fahren.

## Der Prüfstand `sim_base`

Er ersetzt nur die Geräte; alles dahinter ist der echte HomeMy-Code. Übernommen aus dem Prüfstand von Amadeus (roboter_ws, Branch `claude/blissful-pasteur-s1eivj`, Commit `940a748`: `ap06_world.py`, `sh_robustheit_welt.py`), umgestellt auf HomeMy:

- Maße aus `homemy_description/config/geometry.yaml`;
- der LiDAR sitzt im Sockel auf 164 mm und sieht die eigenen Streben und Stege (kurze Rückmeldungen in den sechs blinden Sektoren);
- keine VL53 und keine niedrigen Hindernisse.

| Topic | Inhalt |
| --- | --- |
| Antrieb, Form `cmd_vel` | `/cmd_vel` fährt den Roboter direkt; ohne frischen Befehl bremst er nach 0,25 s. Der Prüfstand liefert `/odom` und TF selbst. |
| Antrieb, Form `modbus` | Zwei simulierte ESS23-RS-Motoren an einem simulierten RS485-Bus (`ess23_sim.py`). Ein Pseudo-Terminal steht für den USB-Adapter; darüber laufen echte Modbus-RTU-Telegramme. So fährt der **echte Antriebstreiber** die simulierten Motoren und rechnet `/odom` und TF aus deren Encoderzählern. Die Motoren haben wie die echten keine eigene Überwachung. |
| LiDAR, Form `scan` | `/scan`: 720 Strahlen, 10 Hz, `lidar_link`, ab −π gegen den Uhrzeiger, 1 cm Rauschen, kein Treffer als +inf |
| LiDAR, Form `raw` | `/scan_raw`, wie der Herstellertreiber des STL-27L ihn sendet: je Scan 2146 bis 2176 Strahlen, 0 bis 360°, Frame `lidar_raw`, Sensor schief eingebaut, NaN ohne Messung. Die **echte Vereinheitlichung** macht daraus `/scan`. |
| LiDAR, Form `serial` | Ein simulierter STL-27L an einer nachgebildeten seriellen Leitung (`stl27l_sim.py`): Er sendet die Datenpakete des Geräts, 21 600 Messpunkte je Sekunde, mit leicht schwankender Drehzahl. So liest der **unveränderte Herstellertreiber** sie und sendet `/scan_raw` selbst. |
| Messfehler des LiDAR, Formen `raw` und `serial` | Neben einer Kante misst ein echter LiDAR oft beides zugleich, die Kante und das, was dahinter steht, und meldet einen Punkt dazwischen in der Luft. Andere Strahlen kommen nicht zurück. `lidar_edges` (0,5): so oft endet ein Strahl neben einer Kante in der Luft. `lidar_lost` (0,05): so viele gehen verloren. Beide Anteile sind angenommen, nicht gemessen (`lidar_faults.py`); mit 0 misst er so sauber wie bis zum 27.12.2026. Die Form `scan` ist das, was nach der Aufbereitung übrig bleibt, und hat keine. |
| `/odom`, TF `odom → base_link` | nur in der Form `cmd_vel`: 50 Hz, mit Maßstabsfehlern von 2 % beim Drehen und −1 % bei der Strecke. In der Form `modbus` weicht stattdessen der simulierte Roboter leicht von den Nennmaßen ab (Radradius −1 %, Spurweite +2 %), sodass die Odometrie des Treibers ähnlich danebenliegt. |
| IMU, Form `topic` | `/imu/data`: Drehrate mit Nullpunktfehler und Rauschen, ohne Lage |
| IMU, Form `modbus` | Ein simulierter HWT601 an einer eigenen simulierten RS485-Leitung (`hwt601_sim.py`), kopfüber eingebaut. So liest das **echte Leseprogramm** ihn aus, und die Aufbereitung muss das Vorzeichen der Einbaulage anwenden. Der simulierte Sensor zählt jede Anfrage, die kein reines Lesen ist. |
| `/joint_states` | die beiden Radgelenke |
| `/homemy/sim/ground_truth`, `/homemy/sim/status_json` | nur für Tests: wahre Lage, Berührung, Abstand, Fahrstrecke, Raum |

Mit dem Parameter `start_pose` (`[x, y, yaw]` in der Welt) beginnt der Roboter woanders als in der Weltdatei, zum Beispiel dort, wo er vor einem Neustart stand.

Die Fahrphysik läuft in einem eigenen Thread mit 100 Hz. Jeder Antrieb ist eine Verzögerung erster Ordnung wie bei Amadeus gemessen. Eine Berührung zählt, sobald der rechteckige Umriss plus 2 cm ein Hindernis berührt.

## Die Testwohnung `worlds/testwohnung.json`

Vier Räume (Wohnzimmer, Flur, Küche, Schlafzimmer) auf 9,4 × 5,4 m, Türen 85 cm breit, Möbel als Quader. Der Couchtisch besteht aus vier Beinen, weil der LiDAR unter der Platte hindurch misst. Die Wohnung ist absichtlich unsymmetrisch, denn bei Amadeus führten symmetrische Welten zu falschen Schleifenschlüssen. Sie ist erfunden und keine echte Wohnung.

Die Kartierroute führt durch alle Räume. Ein Test prüft, dass jede Strecke 5 cm Abstand hält und an jedem Wendepunkt Platz zum Drehen ist.

`world.py` bewertet außerdem eine fertige Karte gegen die Welt: Abstand der Wandzellen zur nächsten Wand, einmal direkt und einmal nach einer starren Ausrichtung, dazu der Anteil der bekannten freien Fläche.

## Wohnungen in 3D

Eine Weltdatei mit `"format": 2` (`worlds/zuhause_1.json`) startet denselben Prüfstand mit echter Physik (MuJoCo, `mujoco_world.py`). Alles hinter den Geräten bleibt gleich. Neu ist, was die Geräte messen und tun:

Es gibt drei erfundene Wohnungen: `zuhause_1` mit Türen von 80 bis 90 cm, `zuhause_2` mit einem 1,15 m breiten Flur und zwei 68-cm-Türen und `zuhause_3` mit einem nur 1,05 m breiten Flur um die Ecke, engen Türen in Längs- und Querwänden, Kochinsel, Stehlampe und Schuhen am Boden. Neue Regeln müssen in allen drei bestehen.

- **Möbel in ihrer Höhe** (`home.py`): Der STL-27L sieht auf 0,164 m Tischbeine, keine Platten. Eine Datei beschreibt die Wohnung für Physik, Laser, Grundriss und App.
- **Gewicht und Rollen:** Tabelle in `config/mass_model.yaml`, Parameter `total_kg` und `casters_mm` (Durchmesser und Nachlauf der beiden Schwenkrollen hinten). Zwei Antriebsräder, hängende Arme.
- **Schwellen und Teppiche:** `floor_patches` der Weltdatei; mit `"weich": true` gibt die Fläche nach wie ein Teppich.
- **Ungeeichter Antrieb:** In der Physik dreht sich der Roboter 3,2 % weniger, als die Räder zählen (54 Drehungen, Streuung 0,25°): wirksame Spurweite 0,412 statt der 0,399 m aus dem CAD. An Amadeus waren es 1,7 %. Die Prüffahrten lassen das absichtlich so, denn ankommen soll er auch vor der Eichung (`docs/runbooks/first-bring-up.md`, 7.3).
- **Motorrampen** (`motor_ramps: true`): Die simulierten ESS23-RS folgen ihren Registern 0x001E und 0x001F so, wie es an Amadeus gemessen wurde.
- **IMU:** Drehraten und Beschleunigung aus der Physik, am Einbauort in der Mitte der Bodenplatte.
- **Unitree L2** (`use_l2:=true`, eigenes Programm `sim_l2`): 65.000 Strahlen je Sekunde in dieselbe Wohnung, von der wahren Lage des Roboters aus, samt Neigung. Er schickt die Pakete des Geräts über UDP an den unveränderten Treiber aus `homemy_l2`. Ist der Rechner zu beschäftigt, dreht sein Kopf langsamer; er verstummt nicht und holt nichts nach.
- **Etwas in der Hand** (`carries:=right:mug`, auch `left`, `both`, `can`, `bottle`, `box`; `carried.py`): Der Arm hängt, die Hand steht nach vorn und hält den Gegenstand (`docs/decisions/2026-12-29-carrying-pose.md`). Beides steht im Weg, wiegt etwas und verdeckt dem L2 die Sicht. Mit `use_l2:=true` braucht der L2 dazu `l2_arms:=true` und das Paket `roboterarm_description` (`integration/arm`). Der Gegenstand sitzt fest: Ob der Griff hält, prüft die Simulation des Arms.
- **Ein Arm, den ein Programm bewegt** (`arm_programs:=left:mug`; `arms.py`): Die Attrappe aus dem Arm-Repo (`roboterarm_auftrag`) nimmt `arm/holen`, `arm/abstellen` und `arm/haltung` an und fährt die Gelenke mit, `arm_tempo` mal so schnell wie der wirkliche Arm. Laser, L2, Räder und Schwerpunkt sehen den Arm dabei in jeder Haltung, mit den Formen seiner eigenen Beschreibung. Was sie greift, ist die Angabe hinter dem Doppelpunkt; auf dem Tisch steht in der Wohnung nichts. Braucht gebaute Arm-Pakete ([`integration/arm`](../../integration/arm/README.md)).
- **Menschen** (`people.py`): `"people": [{"name": "Anna", "at": [x, y, Winkel]}]` in der Weltdatei. Zwei Beine, Rumpf und Kopf; der kleine LiDAR sieht zwei Schienbeine, der L2 auch den Rest. `/homemy/sim/people_json` schickt sie los: `{"name": "Anna", "way": [[x, y], ...], "speed": 0.8, "face": Winkel}`. Beim Gehen schwingen die Beine. Niemand läuft in den Roboter hinein: Wer auf ihn zugeht, bleibt 35 cm davor stehen. Fährt der Roboter in einen Menschen, zählt das als Berührung.
- `/homemy/sim/state_json`: wahre Lage, Neigung, Tempo, Abstand und Berührung mit 25 Hz, für Aufnahmen.

Start mit `homemy_bringup/launch/home_sim.launch.py`, ganze Fahrten mit `tools/fahrsimulation/`. Dort steht auch, was angenommen ist. Ohne MuJoCo überspringen sich die Prüfungen in `test_mujoco_world.py`.

## Zur Laufzeit umschalten

Den Roboterzustand und das Not-Halt-Signal liefert auch in der Simulation die Überbrückung aus `homemy_boot_manager`.

```bash
ros2 param set /homemy_sim_controller driving false
ros2 param set /homemy_sim_controller connected false
ros2 param set /homemy_sim_controller radio_lost true
ros2 param set /lifecycle_bridge state FAULT
ros2 param set /lifecycle_bridge estop_pressed true
ros2 param set /homemy_sim_base bus_silent true
ros2 param set /homemy_sim_base motor_power false
ros2 param set /homemy_sim_base push_m -0.3
ros2 param set /homemy_sim_base push_deg 25.0
ros2 param set /homemy_sim_base lidar_silent true
ros2 param set /homemy_sim_base imu_silent true
ros2 param set /homemy_sim_base yaw_kick_deg 5.0
ros2 param set /homemy_sim_base encoder_jump_counts 500000
```

`motor_power false` ist der Not-Halt-Schalter des Prototyps: Er nimmt den Motoren den Strom, und kein Programm erfährt davon. Danach haben die Motoren vergessen, was in ihnen stand, und lesen sich wie frisch eingeschaltet: Rampen 100 ms, Startdrehzahl 30 U/min (so an Amadeus gelesen). Ohne Strom lässt sich der Roboter schieben: `push_m` rollt ihn vor oder zurück, `push_deg` dreht ihn, und die Räder melden davon nichts.

Gestartet werden die Knoten über `homemy_bringup/launch/app_sim.launch.py` (Stufe S1) und `drive_sim.launch.py` (Stufe S2).
