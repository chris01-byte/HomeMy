# homemy_bringup

Startprofile für HomeMy.

| Profil | Startet | Wofür |
| --- | --- | --- |
| `robot.launch.py` | alles für den echten Roboter: App-Seite, Robotermodell, Antriebstreiber, LiDAR-Kette, IMU, Bewegungsfreigabe, Controller-Fahrt, Kartierung, Standort, Wegplanung, Aufträge | **der Start am Roboter.** Ausgeliefert gesperrt, siehe unten |
| `robot_sim.launch.py` | `robot.launch.py` unverändert, dazu simulierte Motoren, simulierter LiDAR und simulierter IMU an nachgebildeten seriellen Leitungen | das Roboterprofil ohne Hardware prüfen |
| `app_backend.launch.py` | Kartenspeicher, Raumverwaltung, Kartiermodus, App-Brücke | die Roboterseite der App |
| `app_sim.launch.py` | dasselbe plus Ersatz für SLAM und Controller aus `homemy_simulation` und die Überbrückung des Roboterzustands | die App ohne Hardware ausprobieren und testen (Stufe S1) |
| `drivebase_sim.launch.py` | nur der Antriebstreiber an den simulierten Motoren | Verhalten des Treibers allein prüfen, auch Fehlerfälle |
| `lidar_sim.launch.py` | nur die LiDAR-Kette, mit dem unveränderten Herstellertreiber an einem simulierten LiDAR | Treiber, Vereinheitlichung, Maske und Prüfwerkzeug ohne Hardware ausprobieren |
| `imu_sim.launch.py` | IMU-Leser und Drehraten-Aufbereitung an einem simulierten Sensor, dazu der Antriebstreiber an simulierten Motoren | Vergleich Gyro gegen Räder; mit `use_imu_fusion:=true` die Odometrie mit Gyro |
| `drive_sim.launch.py` | die Roboterseite der App plus Robotermodell, Antriebstreiber an simulierten Motoren, LiDAR-Vereinheitlichung und -Maske, Bewegungsfreigabe, Controller-Profil, slam_toolbox, Lokalisierungs-Manager mit AMCL, Nav2, Auftragssteuerung, und den Prüfstand mit simuliertem Bediener | Fahren, Kartieren und „Fahre zu Raum“ in der Simulation (Stufe S2) |

**Jedes Programm des Roboters startet nach einem Absturz von selbst neu** ([Entscheidung](../../docs/decisions/2026-12-26-every-program-comes-back.md)). `test/test_launch_arguments.py` sieht nach, dass keines vergessen wird. Damit es die anderen binnen 1 s wieder hört, melden sich alle einmal je Sekunde (`config/fastdds.xml`). `robot.launch.py` nennt diese Einstellung selbst, wenn sonst niemand eine nennt; die Dienste des Roboters nennen dieselbe (`deployment/systemd/ros.env`).

Keines der Simulationsprofile startet einen echten Treiber. Nur in `drive_sim` gibt es einen Fahrbefehl, und der geht an den simulierten Antrieb.

## Fahren und Kartieren in der Simulation

```bash
ros2 launch homemy_bringup drive_sim.launch.py operator_route:=true
```

Dann in der App den Kartiermodus einschalten. Der simulierte Bediener fährt die Kartierroute durch alle vier Räume der Testwohnung; slam_toolbox baut dabei die Karte, die die App live zeigt. Nach dem Ausschalten des Kartiermodus lässt sie sich speichern. Ohne `operator_route` ist der simulierte Controller verbunden, drückt aber nichts.

Nach dem Speichern schaltet der Roboter auf die gespeicherte Karte um. In der App lassen sich dann Räume mit Fahrziel anlegen und mit „Hinfahren“ anfahren.

Weitere Argumente: `world_file`, `start_pose` (Startlage `[x, y, yaw]` in der Welt, für Neustarts), `bridge_address`, `bridge_port`, `storage_root`, `auto_end_timeout_s`.

## Die App gegen die Simulation laufen lassen

```bash
colcon build --base-paths src
source install/setup.bash
ros2 launch homemy_bringup app_sim.launch.py
```

Danach in der App im iOS-Simulator `ws://127.0.0.1:9090/` eintragen. Karten und Räume landen dabei in `~/.local/share/homemy-sim`, getrennt von echten Karten.

Für ein iPhone im selben Labornetz muss die Brücke ausdrücklich geöffnet werden:

```bash
ros2 launch homemy_bringup app_sim.launch.py bridge_address:=0.0.0.0
```

Weitere Argumente: `bridge_port`, `storage_root`, `auto_end_timeout_s`, `controller_driving`, `initial_map`.

## Die App-Brücke

- Sie lauscht standardmäßig nur auf `127.0.0.1`.
- Sie hat keine Anmeldung und keine Verschlüsselung. Nur in einem vertrauenswürdigen Labornetz öffnen.
- Sie lässt nur die Topics des App-Vertrags zu. Senden darf die App nur auf die drei Befehls-Topics, lesen nur die drei Status-Topics und `/map`. Dienste und Aktionen sind gesperrt. Ein Fahrbefehl über die Brücke ist damit nicht möglich.

## Ende-zu-Ende-Tests

`test/test_drive_sim_e2e.py` startet `drive_sim.launch.py` dreimal und fährt die ganze Kartierroute und mehrere Aufträge durch den echten Code (etwa sechs Minuten). Geprüft werden:

1. Bei ausgeschaltetem Kartiermodus bewegt der gedrückte Controller nichts.
2. Lässt die Person das Steuerkreuz los, steht der Roboter; drückt sie wieder, fährt er weiter. Wird der Controller ausgeschaltet, oder reißt sein Funk ab, während „vorwärts“ gedrückt ist, hält der Roboter innerhalb einer Sekunde und nach weniger als 15 cm; der Kartiermodus bleibt aktiv.
3. Not-Halt gedrückt: Stillstand; gelöst: weiter.
4. Die Route endet ohne Berührung im Schlafzimmer.
5. Die Karte von slam_toolbox stimmt mit der Welt überein: nach starrer Ausrichtung liegen 95 % der Wandzellen innerhalb von 5 cm und keine weiter als 15 cm entfernt, die ganze Karte ist um höchstens 2° verdreht, mindestens 85 % der freien Fläche sind bekannt.
6. Die Karte wird mit der Nachricht der App gespeichert, mit dem Fingerabdruck der Live-Karte.
7. Über die Brücke kommt kein Fahrbefehl herein; die Bewegungsfreigabe bleibt der einzige Sender auf `/cmd_vel`.
8. Nach dem Speichern schaltet die Lokalisierung auf die gespeicherte Karte mit AMCL um und meldet „Standort sicher“; Startlage ist die letzte SLAM-Lage.
9. Drei Räume werden mit den Nachrichten der App angelegt; „Fahre zu Wohnzimmer“ führt vom Schlafzimmer durch Flur und zwei Türen ins Wohnzimmer, ohne Berührung, höchstens 35 cm neben dem Fahrziel.
10. Eine abgebrochene Fahrt hält den Roboter an; während des Kartiermodus wird eine Fahrt abgelehnt. Von Hand ein Stück weitergefahren, ohne neue Karte, behält er Karte und Lage und nimmt den nächsten Auftrag sofort an.
11. Neustart dort, wo der Roboter stand: Er übernimmt die gesicherte Lage und fährt ins Schlafzimmer.
12. Neustart, nachdem der Roboter heimlich in die Küche getragen wurde: Er traut der gesicherten Lage nicht und lehnt eine Fahrt zunächst ab („nicht lokalisiert“). Dann findet er sich im Stand über die Suche in der ganzen Karte wieder, auf höchstens 30 cm genau, und fährt ins Wohnzimmer.

## Das Roboterprofil

```bash
ros2 launch homemy_bringup robot.launch.py
```

So gestartet kann der Roboter nichts bewegen und nutzt keinen echten Messwert: Der Antriebstreiber rechnet nur, der LiDAR-Scan erreicht keinen Verbraucher, der IMU wird nur gelesen.

Was sich öffnet, steht in einer Datei, die nur auf dem Roboter liegt und bei der Inbetriebnahme Schritt für Schritt gefüllt wird:

```bash
ros2 launch homemy_bringup robot.launch.py robot_params_file:=$HOME/.config/homemy/robot_local.yaml
```

Die Vorlage dafür ist `config/robot_local.example.yaml`. Sie enthält nur Kommentare; wer sie kopiert, schaltet nichts frei. Der ganze Ablauf steht in `docs/runbooks/first-bring-up.md`.

Wie es um den Roboter steht, zeigt in einem zweiten Terminal eine Tabelle: Antrieb, LiDAR, Lagesensor, Controller, Freigabe mit Grund, Aufträge, dazu die Zahlen zum Eichen. Läuft der L2 mit, zeigt eine Zeile auch seinen Riegel, seinen Treiber und seinen Filter. Das Programm hört nur zu. Mit `--watch` läuft es weiter, bis Strg-C.

```bash
ros2 run homemy_bringup robot_check
```

`test/test_robot_profile_sim.py` prüft dieses Profil an simulierten Geräten (etwa 35 Sekunden; braucht den gebauten Herstellertreiber des LiDAR):

1. Mit der unveränderten Vorlage: Kartiermodus an, Steuerkreuz gedrückt. Es bewegt sich nichts, kein Byte geht an die Motoren, kein Scan erreicht Kartierung oder Freigabe. Die Freigabe selbst ist von Hand offen; gesperrt ist der Antrieb.
2. Mit den Werten eines „in Betrieb genommenen“ simulierten Roboters: Der Roboter fährt über den echten Antriebstreiber, kartiert mit dem Scan aus dem echten Herstellertreiber, hält beim Loslassen an, und der IMU-Leser liefert.
3. Eingeschaltet mit gedrücktem Not-Halt: Der Antrieb ist bereit, sobald der Schalter gelöst ist. Dann sind die USB-Stecker von Antrieb, LiDAR und Lagesensor kurz draußen, und die Geräte kommen unter neuem Namen wieder: Alle drei sind von selbst wieder da.

## Tests der einzelnen Ketten

`test/test_lidar_sim.py` prüft die LiDAR-Kette mit dem unveränderten Herstellertreiber (etwa 25 Sekunden). Der Test braucht den gebauten Herstellertreiber (`homemy_lidar_bringup/vendor/build_vendor_driver.sh`); ohne ihn wird er übersprungen. Auf GitHub wird der Treiber dafür gebaut.

1. Ausgeliefert, also gesperrt: Der Scan kommt nur zum Prüfen an, kein Verbraucher sieht ihn.
2. Freigeschaltet gegen den simulierten LiDAR: wechselnde Strahlenzahl am Treiber, festes Raster danach, Richtung und Drehsinn stimmen an den Wänden der Testwohnung, die eigenen Streben liegen genau in der Maske.
3. Kabel gezogen: Es kommen keine Scans mehr. Kabel wieder dran: Die Scans kommen von selbst zurück.

`test/test_imu_sim.py` prüft den IMU-Leser an einem simulierten Sensor (etwa eine Minute):

1. Ohne Fusion: Der Leser liest nur. Vor dem Lernen des Nullpunkts kommt keine Drehrate. Bei einer vollen Drehung liegt der Gyro bei der Wahrheit, die Räder liegen 11° daneben. Eine Verdrehung des Fahrgestells um 5° ohne Raddrehung sieht nur der Gyro. Kabel gezogen oder Daten gestört: Es kommt keine Drehrate mehr; danach erholt sich alles von selbst.
2. Mit Fusion: Die Odometrie folgt dem Gyro. Fällt der Gyro aus, dreht sie mit den Rädern weiter.

`test/test_drivebase_sim.py` prüft den Antriebstreiber allein an den simulierten Motoren (etwa 30 Sekunden):

1. Mit der ausgelieferten Konfiguration geht kein einziges Byte auf den Bus, und nichts bewegt sich.
2. Freigeschaltet gegen die simulierten Motoren: Sollgeschwindigkeit kommt an, Drehsinn stimmt, Stopp 0,25 s nach dem letzten Befehl, Befehle mit NaN werden verworfen.
3. Bus getrennt: Der Treiber meldet es. Die Motoren drehen weiter, weil sie keine eigene Überwachung haben; das deckt am Prototyp der Not-Halt-Schalter ab. Kommt der Bus zurück, verbindet sich der Treiber neu und stoppt zuerst.
4. Encoderzähler springen wie nach einem Reset der Motorsteuerung: Die Odometrie springt nicht mit.

`test/test_app_bridge_e2e.py` startet `app_sim.launch.py` in einem eigenen Prozess und spricht über einen WebSocket mit genau den Nachrichten, die die App sendet. Geprüft werden:

1. Kartierfahrt: einschalten, Karte wächst, beenden.
2. Karte speichern, Räume werden bearbeitbar, Raum mit Fahrziel anlegen.
3. Stopp, auch doppelt.
4. Die Brücke verweigert `/cmd_vel`, `/rosout` und Dienstaufrufe.
5. Automatisches Ende ohne Controller-Eingabe.
6. Getrennter Controller wird gemeldet.
7. Ein Fehler im Lebenszyklus beendet den Kartiermodus und sperrt das Einschalten.

`test/test_app_pad_e2e.py` fährt den Roboter in `drive_sim.launch.py` mit einem nachgebildeten Handy: Ein WebSocket sendet zwanzigmal je Sekunde, was auf dem Steuerkreuz der App gedrückt ist. Geprüft werden:

1. Ohne „Von Hand fahren“ bewegt das Steuerkreuz nichts.
2. Gedrückt fährt er 0,12 m/s, losgelassen steht er.
3. Verstummt das Handy, während jemand drückt, steht er nach 4 bis 5 cm. Kommt es mit dem Finger auf dem Steuerkreuz zurück, bewegt sich nichts, bis der Finger einmal weg war.
4. Nach einem Not-Halt sagt die App, warum er steht, und gedrückt bleiben ist kein neuer Auftrag.
5. Eine Geschwindigkeit lässt sich nicht mitschicken.
6. Auch beim Kartieren fährt er ohne Stocken, während die wachsende Karte über dieselbe Brücke geht.

```bash
colcon test --base-paths src --packages-select homemy_bringup
```

Mit `HOMEMY_RECORD_FIXTURES=<Ordner>` schreiben diese Tests die empfangenen Nachrichten in diesen Ordner. So entstanden die Dateien in `ios/HomeMy/HomeMyTests/Fixtures/backend/`, mit denen die Swift-Tests der App prüfen, dass sie die echten Antworten des Roboters versteht. Die Auftragsnachrichten (`mission_*.json`) stammen aus dem Fahrtest:

```bash
HOMEMY_RECORD_FIXTURES=$PWD/ios/HomeMy/HomeMyTests/Fixtures/backend \
  python3 -m pytest src/homemy_bringup/test/test_app_bridge_e2e.py src/homemy_bringup/test/test_app_pad_e2e.py src/homemy_bringup/test/test_drive_sim_e2e.py
```
