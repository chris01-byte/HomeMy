# Runbook: HomeMY ohne PMU testen, mit dem PMU-Dummy

## Zweck

HomeMY wird gebaut und ausführlich getestet, bevor die PMU bestellt ist ([Entscheidung](../decisions/2026-12-29-pmu-dummy.md)). Bis dahin läuft auf dem Roboterrechner der Dummy: die echte Firmware der PMU als Programm, mit einer nachgebildeten Platine. Dienst, Bedienseite, Freigabe, Zustände und Meldungen sind dieselben wie später. So zeigt die Testzeit auch, was an der PMU noch zu ändern ist.

Stand: Am 29.12.2026 mit dem unveränderten Roboterprofil und nachgebildeten Motoren geprüft. Am echten Roboter ist noch nichts gelaufen.

## Was der Dummy nicht kann

**Er schaltet nichts und misst nichts.** „Gesperrt“ heißt nur, dass die Software nichts bewegt. Den Strom der Motoren schalten die Taster am Roboter ([Verdrahtung für die Testzeit](../../hardware/power-management-unit/testzeit-ohne-pmu/README.md)): der Not-Halt für alle Motoren und „Räder aus“ nur für Räder und Lift. Ob sie Strom haben, zeigen die beiden Lampen am Kasten.

| Fall | mit der echten PMU | mit dem Dummy |
| --- | --- | --- |
| Not-Halt gedrückt | alle Motoren stromlos, die Software weiß es sofort | der Schalter am Roboter nimmt den Motoren den Strom. Die Software merkt es erst, wenn sie wieder Strom haben. Dann gilt dasselbe wie mit der PMU: neu freigeben und neuer Auftrag |
| Rechner stürzt ab, Kabel der Fahrmotoren ab | Räder und Lift nach 0,55 s stromlos | **niemand hält sie an. Die Räder drehen mit der letzten Drehzahl weiter,** bis jemand „Räder aus“ oder den Not-Halt drückt. Bei „Räder aus“ halten die Arme weiter |
| ein Rad lässt sich nicht anhalten | die PMU nimmt ihm den Strom | die App sagt: Not-Halt drücken. „Räder aus“ genügt auch. Der Dummy kann nicht helfen |
| Akku wird leer | Warnung, Arme ablegen, Rechner ausschalten | der Dummy warnt nicht. Nur die Arme schützen sich selbst, solange ihre Software läuft: Unter 35 V holen sie nichts Neues mehr, unter 33 V legen sie sich ab (bisher nur in der Simulation gezeigt). Bei rund 28 V geht der Rechner aus, und die Räder drehen weiter: sofort „Räder aus“. Bei 27,5 V trennt der Akku alles, und ein gehobener Arm fällt |
| Kurzschluss, Überstrom, Hitze | elektronisch abgeschaltet | nur die Automaten. Man schaltet sie wieder ein |
| Rechner heruntergefahren | 10 s später ist alles stromlos | die Motoren behalten ihren Strom, bis jemand ausschaltet. Gehobene Arme fallen dann: vorher ablegen |
| In der [Ladestation](../../hardware/charging-station/README.md) | misst Spannung und Ladestrom. Die Räder bleiben gesperrt, solange die Station HomeMY versorgt | der Dummy meldet fest rund 40 V und „lädt nicht“. Das Andockprogramm sagt deshalb nach 20 s fälschlich, es fließe kein Strom in den Akku, und setzt alle 5 min neu an. Die Räder sperrt nur die Software. Die Station bis zu einer Lösung nicht mit dem Dummy benutzen |

## Voraussetzungen

- Abschnitt 1 bis 7 aus [first-bring-up.md](first-bring-up.md) sind bestanden, noch ohne den Dummy.
- **Der Roboter ist nach der [Verdrahtung für die Testzeit](../../hardware/power-management-unit/testzeit-ohne-pmu/README.md) gebaut, und deren Prüfungen A bis D sind bestanden.** Damit nimmt der Not-Halt allen Motoren den Strom, das Einschalten ist vorgeladen, und jedes Kabel hat einen Automaten.
- Vor jeder Versuchsreihe die tägliche Probe von dort, Abschnitt 7.
- **Eine Person hat den Handtaster in der Hand, solange die Motoren Strom haben.** Das gilt auch, wenn HomeMY allein einen Auftrag fährt.
- Ein Spannungsmesser am Akku, am besten mit Warnton. Bei 35 V im Stand aufhören und laden, nie unter 33 V. Geladen wird nur bei ausgeschaltetem Roboter.

Stand 2027-01-01: Die Verdrahtung ist geplant, aber noch nicht gebaut. Bis ihre Prüfungen bestanden sind, gehört der Dummy nur an einen Roboter, dessen Motoren keinen Strom haben.

## 1. Einrichten (einmal)

Der Dummy wird mit HomeMY zusammen gebaut. Nach `colcon build` ist er da. Für die Bedienseite ein Passwort mit mindestens zehn Zeichen setzen:

```bash
cd ~/HomeMy/src/homemy_pmu_service && python3 -m homemy_pmu_service set-password
```

## 2. Starten

In einem eigenen Terminal die PMU-Seite. Sie bleibt an, auch wenn die übrige Software neu startet:

```bash
ros2 launch homemy_pmu_dummy pmu_dummy.launch.py
```

Erwartet: Nach etwa fünf Sekunden steht dort „Zustand READY: alle Prüfungen bestanden“.

In einem zweiten Terminal HomeMY, wie gewohnt, aber mit einer Angabe mehr am Ende:

```bash
ros2 launch homemy_bringup robot.launch.py bridge_address:=0.0.0.0 robot_params_file:=$HOME/.config/homemy/robot_local.yaml use_lifecycle_bridge:=false
```

Erwartet: `ros2 run homemy_bringup robot_check` nennt bei der Freigabe „die PMU hat die Motoren nicht freigegeben“. HomeMY bewegt sich nicht.

**Die Bedienseite** öffnet der Mac über einen Tunnel, dann im Browser `http://127.0.0.1:8080/`:

```bash
ssh -L 8080:127.0.0.1:8080 <Benutzer>@<IP des Roboterrechners>
```

Vom iPhone aus geht es nur ohne Tunnel: die PMU-Seite mit `http:=0.0.0.0:8080` starten und `http://<IP des Roboterrechners>:8080/` öffnen. Das Passwort geht dann unverschlüsselt durch das Netz, also nur im Labornetz.

## 3. Freigeben

Einmal nach jedem Start und nach jedem Not-Halt, auf der Bedienseite mit „Antriebe freigeben“ oder im Terminal:

```bash
ros2 service call /pmu/motion_enable std_srvs/srv/Trigger
```

Erwartet: `success=True`, nach gut zwei Sekunden „freigegeben“. Erst den Not-Halt lösen, dann freigeben: Umgekehrt sperrt der Dummy gleich wieder.

## 4. Not-Halt einmal prüfen (Räder aufgebockt)

1. Freigeben, das Steuerkreuz halten, bis die Räder drehen.
2. Not-Halt drücken. Die Räder stehen spätestens nach einer halben Sekunde.
3. **Das Steuerkreuz weiter halten und den Not-Halt lösen. Sobald beide Lampen am Kasten dunkel sind, „Motoren ein“ und „Räder ein“ drücken. Die Räder müssen stehen bleiben,** auch nach zehn Sekunden. Auf der Bedienseite steht „gesperrt“, unter „Ereignisse“ „Not-Halt-Schleife offen“. Ohne die beiden grünen Taster haben die Motoren keinen Strom, und der Versuch sagt nichts aus.
4. Neu freigeben, das Steuerkreuz noch immer halten. Die Räder stehen weiter.
5. Loslassen und neu drücken: Jetzt drehen sie.

Dreht bei 3 oder 4 ein Rad: Not-Halt, nicht weitermachen und melden.

Danach dasselbe mit „Räder aus“ statt Not-Halt. Die Räder stehen, die Arme halten. Loslassen, warten, bis Lampe 2 dunkel ist, „Räder ein“ drücken, dann weiter wie ab 3.

## 5. Situationen nachstellen

Auf der Bedienseite unter „Simulation“. Die Werte gelten nur im Dummy, HomeMY reagiert aber wirklich darauf.

| Eingabe | Was HomeMY tun soll |
| --- | --- |
| „Not-Halt-Schleife offen“ an, dann wieder aus | steht sofort, der Auftrag ist beendet. Weiter erst mit Freigabe und neuem Auftrag |
| Akkuspannung 34 V | die PMU bittet „zur Ladestation“. HomeMY fährt weiter, denn von selbst zur Station fahren kann er noch nicht |
| Akkuspannung 32 V | steht, soll die Arme ablegen und fährt herunter |
| „Taster drücken“ | dasselbe |
| Platinentemperatur 75 °C | steht, soll die Arme ablegen, danach gesperrt |

Die Spannung wirkt nach fünf Sekunden. Weil noch kein Programm die Arme ablegt, wartet der Dummy danach 20 s, bis er sperrt. HomeMY steht aber gleich.

Der Rechner bleibt dabei an. Mit `poweroff:=true` beim Start der PMU-Seite ginge er wirklich aus, die Motoren behielten dann aber ihren Strom. Nach einem nachgestellten Herunterfahren die PMU-Seite mit Strg+C beenden und neu starten.

## 6. Was die Testzeit für die Platine klären soll

Vor der Bestellung mit einer Stromzange für Gleichstrom messen, die den Höchstwert festhält. Sie wird um ein isoliertes Kabel gelegt, nichts wird aufgetrennt. Höchster Wert, Datum und was HomeMY gerade tat, genügen.

| Was | Wo und wann | Dafür ist die Platine gebaut |
| --- | --- | --- |
| Räder und Lift zusammen | ihr gemeinsames Pluskabel, beide Räder fahren an, beide Lifte heben | unter 14 A. Von 14,6 A an schaltet sie beide nach 10 ms ab |
| jeder Arm | sein Pluskabel, mit 0,85 kg, schnellste Bewegung | höchstens 25 A |
| Arme im Stillstand | beide erhoben und beladen, Räder stehen | zusammen unter 12 A, sonst stoppt die Firmware nach 2 s. Einstellbar |
| ganzer Roboter | Pluskabel am Akku, alles zugleich | dauernd höchstens 35 A, kurz 45 A |
| Rechner mit L2 und den übrigen Sensoren | Eingang des 12-V-Wandlers, volle Rechenlast, Akku fast leer; mit dem vorhandenen 110-W-Wandler die Prozessorgrenze auf 45 W stellen | unter 3 A |
| Rückspeisung | Pluskabel eines Arms beim schnellen Senken und Bremsen, Strom rückwärts | alle zusammen höchstens 8,6 A |
| Platz und Wärme | wo die Platine sitzen soll | 280 × 260 mm, dort höchstens 40 °C |
| Anschlüsse | zählen, was wirklich Strom braucht | 2 Arme, Räder, Lift, Rechner, 5 V. Fehlt ein Abgang, ist jetzt die Zeit |

Liegt ein Wert darüber, lässt sich die Platine noch ändern. Bitte auch aufschreiben, was im Alltag gefehlt oder gestört hat.

## Wenn etwas nicht stimmt

| Beobachtung | Ursache | Abhilfe |
| --- | --- | --- |
| „Der PMU-Dummy läuft schon“ | er läuft in einem anderen Fenster | dort mit Strg+C beenden |
| „Kein Passwort gesetzt“ | Abschnitt 1 fehlt | Passwort setzen, er startet von selbst neu |
| HomeMY fährt ohne Freigabe | `use_lifecycle_bridge:=false` fehlt | die Software von HomeMY damit neu starten. Den Dummy beachtet sie sonst nicht |
| nach dem Freigeben gleich wieder „gesperrt“ | der Not-Halt wurde erst danach gelöst | noch einmal freigeben |
| „PMU-Dienst nicht gefunden“ | der Ordner von HomeMY wurde verschoben | dort neu bauen |

## Zurück und später

- **Ohne Dummy weiterfahren:** seine Seite mit Strg+C beenden und HomeMY ohne `use_lifecycle_bridge:=false` starten.
- **Einstellungen und Protokoll** des Dummys liegen in `~/.local/state/homemy-pmu-dummy`. Den Ordner löschen heißt: alles auf Startwerte.
- **Mit der echten PMU** kommen die Dienste aus `deployment/systemd` an die Stelle von Abschnitt 2, der übrige Startbefehl bleibt. Einstellungen gehen nicht von selbst mit, sie gehören in die Bedienseite der echten PMU.
