# Runbook: HomeMy zum ersten Mal am Roboter starten

## Zweck

Vom frisch aufgesetzten Roboterrechner bis zur ersten Kartierfahrt mit dem Controller. Die Reihenfolge ist fest: Rechner, Geräte, gesperrter Start, LiDAR, IMU, Antrieb, erste Fahrt.

Stand: Am 26.12.2026 ist jeder Befehl dieser Anleitung einmal ausgeführt worden, auf einem frisch installierten Ubuntu 24.04 mit deutscher Sprache und mit nachgebildeten Motoren, LiDAR, Lagesensor und Controller, deren Einbau niemand vorher verraten hatte. Am echten Roboter ist noch nichts gelaufen. Was nur dort zu prüfen ist, steht dabei. Abweichungen bitte festhalten.

## Grenzen

- **Motoren drehen erst ab Abschnitt 7.** Dafür muss eine Person am Roboter stehen, die Hand am Not-Halt-Schalter. Zuerst sind die Räder aufgebockt.
- Diese Anleitung ist keine Freigabe. Die Freigabe gibt jedes Mal die Person am Roboter.
- Besteht ein Schritt nicht: nicht weitergehen und keinen Wert raten.
- Die Werte dieses Roboters stehen nur in `~/.config/homemy/robot_local.yaml`. Diese Datei gehört nicht ins Repository.
- Die App-Verbindung hat keinen Zugriffsschutz (Entscheidung für den Labor-Prototyp). `bridge_address:=0.0.0.0` nur im Labornetz verwenden.

## Sichere Voreinstellung

Ohne die örtliche Datei kann der Roboter nichts bewegen und nutzt keinen echten Messwert:

| Gerät | ausgeliefert | öffnet sich durch |
| --- | --- | --- |
| Antrieb | Der Treiber rechnet nur. Er öffnet den Bus nicht und sendet nichts. | `dry_run: false` und `allow_rs485: true`, dazu die Encoderwerte |
| LiDAR | Der Scan geht nur auf `/scan_unconfirmed`. Kartierung, Standort und Aufträge bekommen keinen. Von Hand fährt der Roboter auch ohne ihn, sobald der Antrieb offen ist. | `alignment_confirmed: true` |
| IMU | Wird nur gelesen und mit den Rädern verglichen. | `use_imu_fusion:=true` beim Start |

Zurück in diesen Zustand kommt man jederzeit: die Zeile in der örtlichen Datei auskommentieren und neu starten.

## Voraussetzungen

- Roboterrechner mit Ubuntu 24.04 und ROS 2 Jazzy, installiert nach der [offiziellen Anleitung](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html): beide Pakete daraus, `ros-dev-tools` und `ros-jazzy-desktop`.
- Drei USB-Adapter: RS485 für den Antrieb, der Adapter des LiDAR, ein eigener RS485-Adapter für den IMU.
- Der Roboter steht frei, mindestens 1,5 m Platz nach vorn.
- Der Not-Halt-Schalter ist eingebaut und geprüft: Er nimmt den Motoren den Strom, auch wenn der Rechner läuft. Plan dafür: [Verdrahtung für die Testzeit](../../hardware/power-management-unit/testzeit-ohne-pmu/README.md).
- Die HomeMy-App ist auf dem iPhone (`docs/runbooks/install-app-on-iphone.md`).
- Ein Karton, ein Maßband, zwei Böcke für die Räder.

## 1. Rechner einrichten (einmal)

```bash
git clone https://github.com/chris01-byte/HomeMy.git ~/HomeMy
```

Zwei Dinge, die ein frisches Ubuntu mit ROS noch nicht hat. Meldet der zweite Befehl, dass die Datei schon da ist, ist es gut:

```bash
sudo apt install -y python3-pip
```

```bash
sudo rosdep init
```

```bash
cd ~/HomeMy && source /opt/ros/jazzy/setup.bash && rosdep update --rosdistro jazzy
```

```bash
rosdep install --from-paths src --ignore-src -y --rosdistro jazzy
```

Die Modbus-Bibliothek für den Antrieb. Ubuntu 24.04 verlangt dafür den Schalter in der Mitte:

```bash
python3 -m pip install --break-system-packages -r src/homemy_drivebase/requirements-modbus.txt
```

Der LiDAR-Treiber des Herstellers, unverändert, in einem eigenen Ordner:

```bash
src/homemy_lidar_bringup/vendor/build_vendor_driver.sh
```

HomeMy bauen. Am Ende steht „16 packages finished“ oder mehr:

```bash
colcon build --base-paths src
```

Zugriff auf die seriellen Geräte:

```bash
sudo usermod -aG dialout,input $USER
```

Drei Zeilen, die in jedem Terminal gelten müssen. So stehen sie in jedem neuen von selbst:

```bash
cat >> ~/.bashrc <<'EOF'
source /opt/ros/jazzy/setup.bash
source ~/homemy_lidar_ws/install/setup.bash
source ~/HomeMy/install/setup.bash
EOF
```

Der Rechner darf nie einschlafen: Die Motoren drehen ohne ihn mit der letzten Drehzahl weiter.

```bash
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

Die örtliche Datei anlegen. Die Vorlage enthält nur Kommentare und schaltet nichts frei:

```bash
mkdir -p ~/.config/homemy && cp ~/HomeMy/src/homemy_bringup/config/robot_local.example.yaml ~/.config/homemy/robot_local.yaml
```

Sie wird in den nächsten Abschnitten Zeile für Zeile ausgefüllt. „Eintragen“ heißt: das `#` vor der Zeile entfernen, die Einrückung stehen lassen, den Wert ändern, speichern, die Software neu starten.

```bash
nano ~/.config/homemy/robot_local.yaml
```

Jetzt einmal ab- und wieder anmelden, sonst gelten die neuen Rechte nicht.

## 2. Den drei Adaptern feste Namen geben (einmal)

Alle drei Adapter melden sich als `/dev/ttyUSB…`, in der Reihenfolge des Einsteckens. Ohne feste Namen könnte ein Programm am falschen Gerät sprechen. Deshalb: **immer nur einen Adapter einstecken** und nachsehen, wer er ist:

```bash
udevadm info -q property -n /dev/ttyUSB0 | grep -E '^ID_(VENDOR_ID|MODEL_ID|SERIAL_SHORT|PATH)='
```

Die Vorlage des Geräts kopieren, dessen Adapter gerade steckt:

```bash
sudo cp ~/HomeMy/src/homemy_drivebase/config/99-homemy-drive.rules.example /etc/udev/rules.d/99-homemy-drive.rules
```

```bash
sudo cp ~/HomeMy/src/homemy_lidar_bringup/config/99-homemy-lidar.rules.example /etc/udev/rules.d/99-homemy-lidar.rules
```

```bash
sudo cp ~/HomeMy/src/homemy_state_estimation/config/99-homemy-imu.rules.example /etc/udev/rules.d/99-homemy-imu.rules
```

In der kopierten Datei die letzte Zeile ausfüllen (`sudo nano <Datei>`): `idVendor` ist `ID_VENDOR_ID`, `idProduct` ist `ID_MODEL_ID`, `serial` ist `ID_SERIAL_SHORT`.

**Manche Adapter haben keine Seriennummer, oder zwei haben dieselbe** (oft `0001`). Dann die ganze Bedingung `ATTRS{serial}=="…"` durch `ENV{ID_PATH}=="<Wert von ID_PATH>"` ersetzen. Das ist die Buchse: Dieser Adapter muss danach immer in derselben stecken.

Nach jeder Änderung:

```bash
sudo udevadm control --reload-rules && sudo udevadm trigger
```

Erwartet, wenn alle drei stecken:

```bash
ls -l /dev/homemy_drive /dev/homemy_lidar /dev/homemy_imu
```

Drei Zeilen, jede zeigt auf ein anderes `ttyUSB`. Sonst nicht weitergehen.

## 3. Controller koppeln (einmal)

Am Controller SHARE und PS gedrückt halten, bis die Leuchte schnell blinkt. Dann:

```bash
bluetoothctl
```

Darin nacheinander `scan on`, warten bis „Wireless Controller“ erscheint, dann `pair <Adresse>`, `trust <Adresse>`, `connect <Adresse>`, `quit`.

Erwartet:

```bash
ls /dev/input/js0
```

HomeMy fährt von Hand nur, solange er den Controller hört. Nach dem Bauen der Software einmal mit dem Controller durch die Wohnung gehen, während dieses Programm zuhört; es bewegt nichts:

```bash
ros2 run homemy_manual_drive controller_link_check 300
```

Am Ende steht, ob die Grenze von 0,15 s passt. Wenn nicht, den vorgeschlagenen Wert als `link_timeout_s` in die örtliche Datei eintragen (Vertrag `contracts/hardware/manual-drive.md`, Schritt M1).

## 4. Gesperrt starten

Dieser Befehl gilt für alle weiteren Abschnitte:

```bash
ros2 launch homemy_bringup robot.launch.py bridge_address:=0.0.0.0 robot_params_file:=$HOME/.config/homemy/robot_local.yaml
```

In einem zweiten Terminal zeigt dieses Programm, wie es um den Roboter steht. Es hört nur zu und bewegt nichts:

```bash
ros2 run homemy_bringup robot_check
```

Erwartet:

| Zeile | Ergebnis |
| --- | --- |
| Antrieb | GESPERRT, der Treiber rechnet nur |
| LiDAR | etwa 10 Hz, GESPERRT |
| Lagesensor | bereit, mit einem kleinen Nullpunkt (nach etwa zehn Sekunden Stillstand) |
| Controller | wird gehört |
| Freigabe | zu |

In der App die Adresse `ws://<IP des Roboterrechners>:9090/` eintragen. „Von Hand fahren“ lässt sich einschalten. Das Steuerkreuz bewegt nichts. So muss es sein: Der Antrieb ist gesperrt. Die Freigabe selbst geht beim Drücken auf (`OFFEN`), denn von Hand braucht sie keinen Scan (Entscheidung vom 23.12.2026). Ab Abschnitt 7 hält also nur noch der Not-Halt und das Loslassen den Roboter an.

Mit dem Steuerkreuz in der App ist es genauso. Jetzt gleich prüfen, wie gut das WLAN dafür ist, solange sich noch nichts bewegt: das Steuerkreuz in der App gedrückt halten und damit durch die Wohnung gehen. Für jede Lücke steht im Start-Terminal „The phone is not heard any more“ und danach, wie lange sie war („After 0.6 s the phone is heard again“). Kommt das oft, würde er später ruckeln: die Zahlen notieren und melden (Vertrag `contracts/hardware/manual-drive.md`, Schritt M1).

## 5. LiDAR prüfen (ohne Motoren)

Einzelheiten: `src/homemy_lidar_bringup/README.md`. Der Roboter steht still. Näher als 0,6 m steht nichts, auch kein Mensch.

```bash
ros2 run homemy_lidar_bringup lidar_check stats --topic /scan_raw
```

Erwartet: etwa 10 Hz, wechselnde Strahlenzahl um 2160. Am Ende zählt es, wie oft der Sensor danebenmisst: „verlorene Strahlen“ und „Punkte in der Luft“ neben Kanten. In der Simulation zeigt es etwa 8,5 % und 50 %; ihr Laser verliert dort 5 % der Strahlen, den Rest lässt der Herstellertreiber aus. Beides ist angenommen. Bitte die echten Zahlen notieren: Liegen sie deutlich höher, war die Simulation zu gnädig (`EDGES` und `LOST` in `src/homemy_simulation/homemy_simulation/lidar_faults.py`).

**Wie er eingebaut ist, verraten die eigenen Streben:**

```bash
ros2 run homemy_lidar_bringup lidar_check sectors
```

Beim ersten Mal nennt das Programm meist einen Wert für `yaw_offset_deg`. Eintragen, neu starten, den Befehl wiederholen. Erwartet: „Jeder feste Reflex liegt in der Maske, und jeder Maskensektor ist bestätigt.“

**Dann die Richtung:** einen Karton 0,5 bis 1 m genau vor den Roboter stellen, nach einigen Sekunden nach links tragen.

```bash
ros2 run homemy_lidar_bringup lidar_check target
```

Erwartet: vorn etwa 0°, beim Tragen nach links steigt der Winkel. Sinkt er, zählt der Sensor andersherum: `laser_scan_dir: false` eintragen, neu starten und mit `lidar_check sectors` noch einmal beginnen, denn der Winkel ändert sich dadurch auch. Zeigt der Karton vorn etwas ganz anderes als 0°: nicht weitermachen und melden.

Erst wenn beides stimmt: `alignment_confirmed: true` eintragen und neu starten. Danach meldet `robot_check` beim LiDAR „freigegeben“, und in der App erscheint im Kartiermodus die Karte der Umgebung, während der Roboter steht.

Das Steuerkreuz dabei nicht drücken. Solange der Antrieb gesperrt ist, meldet er die *befohlene* Bewegung als gefahren, obwohl der Roboter steht. Die Karte würde dadurch verschmieren.

## 6. Lagesensor prüfen (ohne Motoren)

Einzelheiten: `src/homemy_state_estimation/README.md`. Dieses Mal zeigt das Programm die Werte laufend, bis Strg-C:

```bash
ros2 run homemy_bringup robot_check --watch
```

Den Roboter von Hand etwa eine Vierteldrehung nach links drehen. Die Getriebe halten die Räder fest, sie rutschen dabei; am besten zu zweit. Geht es zu schwer, diesen Schritt beim Drehen mit dem Controller in 7.3 nachholen.

Erwartet: In der Zeile „Drehung“ steigt der Wert des Lagesensors um etwa 90°, der Wert der Räder bleibt stehen. Sinkt er, `yaw_sign: -1.0` eintragen. Bleibt er bei null, steht eine andere Achse senkrecht: `yaw_axis` anpassen.

## 7. Antrieb in Betrieb nehmen

Einzelheiten und alle Schritte H0 bis H5: `contracts/hardware/drivebase-commissioning.md`, `src/homemy_drivebase/README.md`.

**Vorher: die Adressen der Motoren einstellen,** ohne Strom, mit den kleinen Schaltern am Motor. Zwei neue Motoren können dieselbe Adresse haben und antworten dann durcheinander.

| Motor | SW2 bis SW5 | Adresse |
| --- | --- | --- |
| links | nur SW2 auf ON | 1 |
| rechts | nur SW3 auf ON | 2 |

SW1 ist der Abschlusswiderstand, ON nur an dem Motor am Ende der Leitung. Nie SW2 bis SW5 alle zugleich auf ON: Das setzt den Motor auf Werkseinstellungen zurück. So steht es im Handbuch des ESS23-RS, Seite 11; das allgemeine Modbus-Handbuch des Herstellers nennt für Adresse 1 dagegen SW1. Ob es stimmt, zeigt gleich das Lese-Werkzeug.

**7.1 Nur lesen (H1).** Das Startprofil mit Strg-C beenden: Das Lese-Werkzeug braucht den Bus allein. Es sendet ausschließlich Leseabfragen.

```bash
ros2 run homemy_drivebase ess23_readonly_check --confirm-stack-stopped --samples 20
```

Erwartet: Beide Motoren antworten, Motor 1 und Motor 2. Antwortet nur einer oder kommen Lesefehler, stimmen die Adressen nicht. Am Anfang steht für beide `0x0011=1000` und `0x0101=4000`, und die Zähler (`raw`) ändern sich im Stand nicht. Steht dort etwas anderes: nicht weitermachen und melden. In die örtliche Datei eintragen:

- `encoder_expected_segment: 1000` und `encoder_expected_resolution: 4000`, so wie gelesen,
- `encoder_counts_per_motor_revolution: 1000.0`. Das ist der Wert, der an Amadeus mit denselben Motoren gemessen wurde, hier vorerst eine Annahme. In 7.2, Schritt 5, wird er nachgemessen. Von Hand geht das nicht: Die Getriebe halten die Räder fest, und ohne Strom antworten die Motoren nicht.

**7.2 Erste Drehung, Räder aufgebockt (H3).** Ab hier steht eine Person am Not-Halt.

1. Räder aufbocken. Beide Räder drehen frei.
2. In der örtlichen Datei `dry_run: false` und `allow_rs485: true` eintragen.
3. Startprofil starten, in der App „Von Hand fahren“ einschalten. Eine Karte entsteht dabei nicht, die kommt in Abschnitt 8.
4. **Drehrichtung.** Das Steuerkreuz kurz nach oben drücken, dann kurz nach links, und sich für beide Räder merken, wie herum sie jeweils drehen.
   - Zuerst die Seiten: Bei „links“ muss das linke Rad andersherum drehen als bei „oben“, das rechte genauso herum. Ist es umgekehrt, sitzt Motor 1 rechts: `left_motor_id: 2` und `right_motor_id: 1` eintragen.
   - Dann die Richtung: Dreht bei „oben“ das linke Rad rückwärts, `invert_left: true` eintragen, dreht das rechte rückwärts, `invert_right: true`. Eines von beiden ist normal, denn die Motoren sitzen spiegelbildlich.

   Neu starten und nachsehen: Bei „oben“ drehen beide vorwärts, bei „links“ das linke rückwärts und das rechte vorwärts.
5. **Zählwert nachmessen (H2).** An beiden Rädern oben eine Marke ankleben. In `robot_check` die Zeile „Encoder“ aufschreiben. Das Steuerkreuz nach oben halten, bis die Räder genau 5 Umdrehungen gemacht haben (etwa 20 s), und noch einmal ablesen. Der Unterschied muss links und rechts 50 000 betragen, höchstens 500 mehr oder weniger; das Vorzeichen ist egal. Sonst nicht weitermachen und melden.
6. Loslassen: Die Räder stehen innerhalb einer halben Sekunde. Dann nachsehen, ob der Treiber den USB-Adapter schnell gestellt hat:

   ```bash
   cat /sys/class/tty/$(basename $(readlink -f /dev/homemy_drive))/device/latency_timer
   ```

   Erwartet: `1`. Steht dort `16`, wartet der Adapter bei jeder Antwort bis zu 16 ms. Er fährt auch so, meldet den Weg der Räder aber seltener; den Wert melden. Gibt es die Datei nicht, hat der Adapter keinen FTDI-Chip, und es ist nichts zu tun.
7. Steuerkreuz halten und den Controller ausschalten, danach noch einmal halten und außer Reichweite gehen: Die Räder müssen jedes Mal nach etwa einer halben Sekunde stehen. Zeit notieren. Dauert es länger als eine Sekunde: nicht weitermachen. Dasselbe mit der App: ihr Steuerkreuz halten und am iPhone das WLAN ausschalten.
8. Not-Halt-Schalter drücken, während die Räder drehen: Sie müssen spätestens nach einer halben Sekunde stehen. Dann, nur aufgebockt, **das Steuerkreuz gedrückt halten, den Schalter lösen und den Motoren wieder Strom geben: Die Räder müssen stehen bleiben**, bis das Steuerkreuz einmal losgelassen wurde. Mit der [Verdrahtung für die Testzeit](../../hardware/power-management-unit/testzeit-ohne-pmu/README.md) kommt der Strom nicht beim Lösen zurück: sobald beide Lampen dunkel sind, gleich „Motoren ein“ und „Räder ein“ drücken. Im Start-Terminal erscheint dabei eine **neue** Zeile „Die Motoren waren ohne Strom“; eine steht dort schon vom Start. Dasselbe noch einmal mit „Räder aus“ statt Not-Halt. Der Treiber merkt das nur daran, dass die Motoren ohne Strom vergessen, was er in sie geschrieben hat. Das ist bisher eine Annahme (`contracts/hardware/drivebase-commissioning.md`). Drehen die Räder von selbst weiter: nicht weitermachen und das Ergebnis im Vertrag festhalten.
9. Nur aufgebockt: Steuerkreuz halten und in einem zweiten Terminal den Treiber abstürzen lassen:

   ```bash
   pkill -9 -f lib/homemy_drivebase/drivebase
   ```

   Die Räder müssen sofort stehen: Ein Wächter neben dem Treiber hält sie an. Nach 2 bis 4 s ist der Treiber wieder da, und die Räder drehen weiter, solange das Steuerkreuz gedrückt ist. Stehen sie nicht sofort: Not-Halt, nicht weitermachen.

   Dasselbe noch einmal, aber diesmal bleibt der Treiber hängen:

   ```bash
   pkill -STOP -f lib/homemy_drivebase/drivebase
   ```

   Die Räder müssen nach höchstens 1 s stehen, danach geht es genauso weiter. Auf einem Roboter mit PMU darf der Motorstrom beide Male nicht ausgehen.

   Zuletzt in `robot_check` die Zeile „Längste Pause“ ablesen, am besten nach einer Weile mit laufender Navigation. So lange hat der Treiber von sich aus höchstens geschwiegen; nach 0,7 s hält ihn der Wächter für hängen geblieben. Erwartet: unter 0,2 s. Bei mehr als 0,4 s den Wert melden, dann ist der Rechner überlastet.

   Darunter steht die „Lagemeldung“: So oft sagt der Antrieb, wo der Roboter gerade ist. Erwartet: rund 17-mal je Sekunde, mit eingerechnetem Lagesensor 30-mal. Den Wert aufschreiben und bei weniger als 15 melden: Der L2 wartet vor jedem Halt auf die nächste Meldung und hielte dann später an.
10. Nur aufgebockt (Schritt H5): Steuerkreuz halten und den USB-Stecker des Antriebs-Adapters ziehen. Erwartet: Beide Räder drehen mit der letzten Drehzahl weiter, denn die Motoren haben keine eigene Überwachung (an einem einzelnen Motor am Tisch gemessen, 26.12.2026). Mit dem Not-Halt-Schalter anhalten und das Ergebnis im Vertrag festhalten.

    Dann den Stecker wieder stecken und den Not-Halt lösen: In `robot_check` steht nach einigen Sekunden von selbst wieder „bereit“. Dasselbe im Stand mit dem Stecker des LiDAR und dem des Lagesensors, jeder ist nach etwa zehn Sekunden wieder da.

**7.3 Auf dem Boden (H4).** Freie Fläche, niedrige Geschwindigkeit, Person am Not-Halt.

**Zuerst eichen, sonst findet er später schmale Türen nicht.** Beim Drehen zählten die Räder in der Simulation 3,2 % zu viel, an Amadeus waren es 1,7 %. Nach einer halben Drehung sind das 3 bis 6°, und in einem Raum, den die Karte kaum kennt, ist die Tür damit für den Planer zu (26.12.2026). Erst die Strecke, dann die Drehung, denn der Radius steckt in beidem.

Die Werte der Räder zeigt `robot_check`.

1. **Strecke:** Die Software neu starten, denn `x` zählt in die Richtung, in die der Roboter beim Start schaute. Einmal 0,3 m und einmal 2,5 m geradeaus fahren, beide mit dem Maßband oder einem Lasermessgerät von einem festen Punkt aus messen und dazu die Meter der Räder ablesen (Zeile „Weg der Räder“, Unterschied von `x` vorher und nachher).

   Neuer `wheel_radius_m` = alter × (gemessen lang − gemessen kurz) ÷ (Räder lang − Räder kurz). Mit nur einer Strecke steckt ein fester Versatz beim Anfahren im Ergebnis (Erfahrung mit Amadeus).
2. **Drehung,** mit dem neuen Radius und neu gestartet: Richtung auf dem Boden anzeichnen, fünf volle Drehungen nach links, bis er wieder genau so steht. In der Zeile „Drehung“ den Wert der Räder vorher und nachher ablesen.

   Neue `wheel_separation_m` = alte × (Grad der Räder) ÷ 1800. Zählen die Räder zu viel, wird sie also **größer**. Dasselbe nach rechts; beide Ergebnisse müssen auf 0,5 % zusammenpassen, den Mittelwert eintragen. Der Wert des Lagesensors sollte dabei um etwa 1800° steigen.
3. **Nachprüfen:** Mit den neuen Werten eine volle Drehung in jede Richtung. Die Räder müssen auf 2° stimmen.
- **Nicht auf ein Hindernis zufahren.** Von Hand gibt es keinen Kollisionsschutz, der Roboter fährt dagegen (`docs/decisions/2026-12-23-no-collision-protection-by-hand.md`). Ob er vor Hindernissen anhält, zeigt erst ein Auftrag, Abschnitt 8.

## 8. Erste Kartierfahrt

Alle Geräte freigeschaltet, Person am Not-Halt. In der App den Kartiermodus einschalten, mit dem Steuerkreuz langsam durch die Räume fahren, Kartiermodus beenden, „Karte speichern“. Danach je Raum „Raum hinzufügen“, und im dritten Schritt „Mit Fahrziel speichern“: Ohne Fahrziel kann er nicht hinfahren.

**Gerade über Türschwellen fahren** und erst wieder lenken, wenn die beiden Rollen hinten darüber sind. Wer auf der Schwelle auf der Stelle dreht, stellt sie quer: In der Simulation drehte dann ein Rad eine halbe Minute durch, und zweimal streifte ein Arm das offene Türblatt (2 von 168 Kartierfahrten).

**Glas und Spiegel bis zum Boden zuerst abkleben:** ein heller Streifen Klebeband in 16 cm Höhe, so hoch misst der kleine LiDAR. Ohne ihn sieht er die Scheibe höchstens von vorn. HomeMY kann sie dann für offen halten und bis davor fahren.

**In jeden Raum ganz hineinfahren und bis etwa 1 m vor jeden Tisch**, an dem HomeMY später arbeiten soll, nicht nur durch die Tür hineinschauen. Was der Laser beim Kartieren nicht sah, kennt die Karte nicht. In der Simulation verlor der Roboter dann schon in der Tür zu so einem Raum das Vertrauen in seine Lage und blieb stehen, und nach einem Neustart am Tisch fand er sich nicht wieder. Von Hand gibt es keinen Kollisionsschutz: Durch enge Türen (unter 75 cm) in kurzen Tippern fahren, links und rechts bleiben bei 68 cm nur 3 cm.

**Solange der L2 nicht schützt, „Hinfahren“ nur dort, wo nichts über dem Boden in den Weg ragt:** keine Tischplatte, kein Stuhl, kein Regalbrett, keine offene Schublade. Der kleine LiDAR sieht nur, was in 16 cm Höhe steht, von einem Tisch also die Beine. In der Simulation fuhr der Roboter ohne den L2 in eine offene Schublade ([Entscheidung](../decisions/2026-12-23-l2-in-navigation.md)). Besser vorher den L2 in Betrieb nehmen: Er hat einen [eigenen Plan](../../hardware/l2-mount/INBETRIEBNAHME.md), und dessen Stufen D1 bis D3 gehen schon nach Abschnitt 1, ohne Motoren.

„Hinfahren“ erst, wenn Fahren und Anhalten in Abschnitt 7 sauber waren. Beim ersten Auftrag einen großen Karton mitten im Zimmer auf den Weg stellen, mit mindestens 80 cm Platz daneben, Person am Not-Halt: Der Roboter muss um ihn herumfahren (in der Simulation mit 12 cm Abstand) oder davor anhalten. Steht der Karton dicht vor einer Tür, kommt er nicht vorbei: Er setzt zurück, versucht es noch einmal und fährt weiter, sobald der Karton weg ist.

**Nach einem Not-Halt steht der Roboter, bis er einen neuen Auftrag bekommt** (`docs/decisions/2026-12-24-after-an-emergency-stop.md`). Am Prototyp gilt das nur, wenn in Abschnitt 7.2 Schritt 8 bestanden ist. Beim ersten Mal trotzdem erst den Auftrag in der App abbrechen, dann den Schalter lösen.

**Später nur umstellen, zum Beispiel weg von einer Wand:** in der App „Von Hand fahren“ einschalten, mit dem Steuerkreuz der App oder des Controllers fahren, „Fahren von Hand beenden“. HomeMY behält seine Karte und nimmt sofort wieder Aufträge an. Der Kartiermodus dagegen beginnt jedes Mal eine neue Karte. Einen Kollisionsschutz gibt es in beiden nicht.

## Wenn etwas nicht stimmt

| Beobachtung | Ursache | Abhilfe |
| --- | --- | --- |
| `robot_check`: Antrieb „nicht bereit“ | Not-Halt gedrückt, Motoren ohne Strom, Stecker gezogen oder `/dev/homemy_drive` fehlt | Strom und Stecker prüfen, dann Abschnitt 2. Er kommt von selbst wieder, die Software muss nicht neu gestartet werden |
| LiDAR-Treiber startet alle paar Sekunden neu, `robot_check`: „kein Scan“ | `/dev/homemy_lidar` fehlt, oder der LiDAR sendet nichts | Stecker prüfen, dann Abschnitt 2 |
| LiDAR „GESPERRT“ | Sperre ist zu | gewollt bis Abschnitt 5 |
| Lagesensor „nicht bereit: getrennt“ | `/dev/homemy_imu` fehlt oder gehört einem anderen Gerät | Abschnitt 2 |
| Lagesensor „wartet auf Stillstand“ | Roboter wurde bewegt, oder der Antrieb meldet sich noch nicht | zehn Sekunden ruhig stehen lassen, Antrieb prüfen |
| Ein Adapter erscheint und verschwindet gleich wieder (`sudo dmesg \| tail`) | Ubuntu hält einen CH340-Adapter an manchen USB-Hubs für eine Braillezeile | `sudo apt remove brltty` |
| Kartiermodus oder „Von Hand fahren“ an, Steuerkreuz bewegt nichts | Freigabe zu | Der Grund steht in der App neben dem Steuerkreuz und in `robot_check` hinter „Freigabe“ |
| Roboter fährt weiter, obwohl niemand drückt | Not-Halt-Schalter drücken | danach nicht weiterfahren, Ursache klären |

## Software erneuern

Startprofil mit Strg-C beenden, dann:

```bash
cd ~/HomeMy && git pull
```

```bash
rosdep install --from-paths src --ignore-src -y --rosdistro jazzy
```

```bash
colcon build --base-paths src
```

Die örtliche Datei bleibt, wie sie ist. Neue Zeilen der Vorlage stehen in `src/homemy_bringup/config/robot_local.example.yaml`.

## Rückweg und Aufräumen

- Startprofil mit Strg-C beenden.
- Um den Roboter wieder ganz zu sperren: `dry_run: false`, `allow_rs485: true` und `alignment_confirmed: true` in der örtlichen Datei auskommentieren.
- Die gemessenen Werte in die Verträge unter `contracts/hardware/` übertragen (Datum, wer gemessen hat). Die örtliche Datei selbst bleibt auf dem Roboter.
