# Fahrsimulation: HomeMY in einer virtuellen Wohnung

Die echte Roboter-Software (`robot.launch.py`) fährt unverändert gegen nachgebildete Geräte durch eine Wohnung in 3D. **Nur Simulation, nie am Roboter starten.**

| Teil | Wo |
| --- | --- |
| Wohnungen, erfunden | `src/homemy_simulation/worlds/zuhause_*.json` |
| Physik mit Gewicht, Rollen und Motorrampen (MuJoCo) | `src/homemy_simulation/homemy_simulation/mujoco_world.py` |
| Gewicht und Schwerpunkt | `src/homemy_simulation/config/mass_model.yaml` |
| Unitree L2 in der Wohnung | `src/homemy_simulation/homemy_simulation/sim_l2_node.py` |
| Startdatei | `ros2 launch homemy_bringup home_sim.launch.py` |
| Fahrten ausführen und aufnehmen | `fahrt.py`, `rekorder.py` in diesem Ordner |
| Etwas von einem Tisch zum anderen bringen, den Arm spielt die Attrappe aus dem Arm-Repo | `fahrt.py raum --ziel "kuechentisch>schreibtisch" --zuhause zuhause_2 --l2 --arm-programm left:mug …` |
| Dasselbe mit der echten Arm-Software in ihrer eigenen Simulation | dazu `--arm-echt`, siehe „Mit der echten Arm-Software“ |
| Wie mittig er durch die Türen fuhr | `tueren.py <Aufnahme>` |
| Viele Fahrten in einer Minute, als Rechnung | `wegprobe.py <Welt>` |
| Übungsfahrten rechnen und in der App ansehen | `training.py zuhause_2 --folge wohnzimmer,kueche,bad` |
| Zufällige erfundene Türen, die niemand vorher kannte | `tuerprobe.py --tueren 40 --breite 0.68` |
| Viele erfundene Wohnungen, die niemand vorher kannte, mit hängenden Armen und mit Gegenständen in den Händen | `viele.py --anzahl 40`, die Wohnungen macht `erfinden.py` |
| Wie hält der Arm etwas, während HomeMY fährt? Umriss, Momente, Sicht des L2 | `tragehaltung.py --arm <Arm-Repo>` |
| Fällt er nach vorn, wenn die Räder in der Fahrt auf einen Schlag stehen? | `kippen.py --kg 35` |
| Streift die nachgebildete Person etwas, wenn sie ihn mit dem Controller durch die engen Türen fährt? | `handprobe.py zuhause_2` |
| Wie weit dreht ihn eine Schwelle, die er schräg nimmt? Was brächten größere Lenkrollen? | `schwelle.py --rollen 50,25` |
| App zum Ansehen | `tools/fahrsimulation_app/` |

## Einrichten

Ubuntu 24.04 mit ROS 2 Jazzy, dazu MuJoCo 4.2.0 wie im Arm-Projekt, in einer eigenen Umgebung neben dem System-Python:

```bash
python3 -m venv --system-site-packages ~/fahrsim-venv
```

```bash
~/fahrsim-venv/bin/pip install -r src/homemy_simulation/requirements-mujoco.txt
```

Der Herstellertreiber des STL-27L wird mit `src/homemy_lidar_bringup/vendor/build_vendor_driver.sh` gebaut. Ohne MuJoCo überspringen sich die Prüfungen der 3D-Welt, alles andere läuft weiter.

## Fahren

```bash
python3 fahrt.py kartieren --lager ~/fahrsim/zuhause_1
```

```bash
python3 fahrt.py raum --ziel kueche,bad --lager ~/fahrsim/zuhause_1
```

`kartieren` spielt den Menschen am Controller, speichert Karte und Räume und merkt sich, wo der Roboter steht. `raum` startet dort neu und schickt „fahre in Raum ...“ wie die HomeMY-App. Mit `--kg` ändert sich das Gewicht, mit `--werte` die örtlichen Werte des Roboters. Jede Fahrt endet mit einer Datei für die App und einer Zeile Ergebnis.

**Mit dem Unitree L2:** `--l2` startet auch ihn, mit Treiber, Haltezonen, Riegel und Kostenkarten. Ohne `--l2` fährt HomeMY nur mit dem kleinen Laser.

```bash
export ROBOTERARM_KOERPER=$PWD/hardware/arm-body-model/homemy.yaml
```

```bash
python3 tools/fahrsimulation/fahrt.py raum --l2 --dazu schublade --ziel kueche --lager ~/fahrsim/zuhause_1
```

`--dazu` stellt Gegenstände aus `hindernisse.json` in die Wohnung, die in keiner Karte stehen, zum Beispiel eine offene Schublade im Flur von „Zuhause 1“. Dieselbe Fahrt ohne `--l2` endet an der Schublade. Heißt ein Gegenstand wie ein Möbel der Wohnung, steht er an dessen Stelle: `--dazu schrank_offen --ziel schrank,flur` öffnet in „Zuhause 2“ den Kleiderschrank, den die Karte nur geschlossen kennt, und schickt HomeMY an das Fach in 62 cm Höhe.

**Mit der echten Arm-Software:** `--arm-echt` startet statt der Attrappe die ganze Software des Arms in ihrer eigenen Simulation, und `arm_bruecke.py` verbindet beide. HomeMY fährt in seiner Welt an den Tisch, der Arm bekommt in seiner die Kante und den Platz, die der L2 wirklich misst, greift dort und sagt HomeMY, ob es fahren darf. Beide Programme sind die, die auch am Roboter laufen sollen, und reden nach dem Vertrag des Arm-Repos (`contracts/auftrag.md`). Dafür das Arm-Repo vorher ganz bauen, siehe `integration/arm/README.md`, und `ROBOTERARM_KOERPER` setzen wie oben.

```bash
python3 tools/fahrsimulation/fahrt.py raum --l2 --zuhause zuhause_2 --ziel "kuechentisch>schreibtisch" --arm-programm left:mug --arm-echt --lager ~/fahrsim/zuhause_2
```

Beide zusammen brauchen mehr als vier Prozessorkerne. Die Brücke teilt ihnen die Zeit deshalb zu: Fährt HomeMY, läuft der Arm in Zeitlupe, arbeitet der Arm, geht seine Bahnplanung vor (dafür braucht sie das Recht `SYS_NICE`). Trotzdem plant er neben der Fahrsimulation fünf- bis zehnmal so langsam wie allein, und nach 5 s der Wanduhr gibt jede Planung auf. Das reicht knapp: Am 31.12.2026 griff er so nach 251 s, die längste Planung dauerte 4,8 s (allein 162 s und 0,7 s). Greifen kann der Arm nur, wo HomeMY die Anfahrt mindestens 1,05 m vor der Tischkante beginnt (`start` in der Wohnung): Sonst hat der L2 zu wenig von dem gesehen, was hinter der Schulter ist, und der Arm meldet `zugestellt`. Vor dem Küchentisch von „Zuhause 2“ waren es bis zum 31.12.2026 nur 91 cm, dort scheiterte er auf GitHub fünfmal. Die Fahrt `holen` läuft mit der echten Arm-Software; ohne `"arm_echt": true` in `reihe.json` spielt die Attrappe den Arm. Was der gemeinsame Lauf nicht zeigt: Der Arm steht in seiner Simulation vor einer geraden Platte ohne Stühle, und was er in der Hand hält, sieht die Fahrsimulation als einfache Form.

„Zuhause 2“ hat an jeder Tür ein offenes Blatt mit Klinke. Die Klinken sieht nur der L2: Fahrten durch diese Türen brauchen `--l2`, sonst stößt ein Arm dagegen.

**Aufnahme von GitHub in die App:** Fahrten mit `"ausgeben": true` in `reihe.json` schreiben ihre Aufnahme verkleinert in die Ausgabe des Laufs (scheitert schon das Kartieren, dessen Aufnahme); `aufnahme.py lesen` holt sie dort heraus. Als Artefakt `fahrt-<Name>` liegen sie 14 Tage lang vollständig bereit.

**Rührt sich der Roboter beim Kartieren 5 s lang nicht,** obwohl die Person drückt, lässt sie los und drückt neu, wie jeder Mensch. Das ist nötig, wenn die Motoren erst Strom bekommen, während sie schon drückt (Regel 6 in `contracts/ros/motion-gate.md`).

**Funkabriss beim Kartieren:** `kartieren --funkabriss 6` lässt dreimal für 6 s den Funk zum Controller abreißen, während die Person vorwärts drückt. Der Joystick-Treiber wiederholt die Richtung weiter. HomeMY muss nach höchstens 15 cm stehen und danach von selbst weiterfahren.

**Ausfall des L2:** `--ausfall 15` hält in jedem Auftrag nach 1,5 m den Treiber des L2 für 15 s an. Der Roboter muss stehen bleiben und danach ohne neuen Befehl ankommen.

**Absturz eines Programms:** `--absturz drivebase@0.5,amcl,table_approach@approaching_table` beendet je Auftrag eines der Programme mitten in der Arbeit mit `kill -9`: nach so vielen Metern Fahrt (ohne Angabe 1,5), oder 3 s nach dem Beginn dieses Abschnitts. Mehrere in einem Auftrag stehen mit `+` dazwischen. Der Roboter muss ohne neuen Befehl ankommen. Nur wenn die Auftragsverwaltung selbst abstürzt, ist der Auftrag weg; dann gibt ihn das Fahrprogramm wie ein Mensch noch einmal. `usb_lidar@0.6` zieht stattdessen für 2 s den USB-Stecker des LiDAR; das Gerät kommt unter neuem Namen wieder (`usb_imu` ebenso).

**Not-Halt in der Tür:** `--nothalt knopf,schalter` drückt im ersten Auftrag den Not-Halt-Knopf und im zweiten den Schalter des Prototyps, jeweils mitten in der ersten engen Tür und 8 s lang. Beim Knopf erfährt es die Software, beim Schalter verlieren nur die Motoren den Strom. Danach muss der Roboter 12 s lang genau dort stehen bleiben, und der Auftrag muss mit dem richtigen Grund beendet sein. Dann gibt das Fahrprogramm denselben Auftrag noch einmal, und er muss aus der Tür heraus ankommen. Mit `schieben` rollt außerdem jemand den stromlosen Roboter so weit zurück, wie Platz ist (25 bis 45 cm), und dreht ihn etwas; er muss sich vor dem neuen Auftrag selbst wiederfinden. Steht er danach so dicht an etwas, dass der L2 einen Menschen verlangt, tut die Person, was HomeMY sagt: Sie fährt ihn von Hand 30 cm weiter und gibt den Auftrag noch einmal, einmal je Schieben. `ziel` macht dasselbe erst nach der Ankunft, 10 cm und 20°, und der nächste Auftrag beginnt von dort. Mit `motor` schaltet sich dort der linke Fahrmotor ab und antwortet weiter: Der Roboter muss es merken, sich höchstens noch 10° drehen und stehen bleiben, bis ein Mensch den Not-Halt gedrückt und gelöst und einen neuen Auftrag gegeben hat. Mit `abbruch` tippt dort nur jemand in der App auf „Abbrechen“, bei `abbruch@20` 20 cm weiter drin, und der nächste Auftrag beginnt mitten in der Tür.

**Gründlich kartieren:** `kartieren --gruendlich` nimmt die Route `mapping_route_thorough` der Wohnung. In Zuhause 2 fährt der nachgebildete Mensch dann auch durch die 68-cm-Tür in die Küche hinein, bis 1 m vor den Tisch. Die Reihe „tisch“ kartiert so, die anderen bleiben bei der kürzeren Route, damit sie vergleichbar bleiben. Von Hand schützt HomeMY nichts, und die Person hat dort 3 cm auf jeder Seite. Lenkt sie an der 5-mm-Schwelle noch, steigt ein Rad vor dem anderen auf, HomeMY neigt sich um 0,7°, und an den Schultern fehlen davon 1,5 cm. So streifte sie in 4 von 100 langen Fahrten auf GitHub etwas, und die Fahrt war rot (29. bis 31.12.2026). Seit dem 31.12.2026 lenkt sie in Zuhause 2 früher und sanfter: gerechnet streifte sie so in 0 von 580 Durchfahrten etwas, vorher in 6 von 200. `handprobe.py` rechnet das für jede Wohnung in wenigen Minuten nach.

**Von Hand fahren:** Mit `--ziel kueche,hand:flur,bad` gibt der Mensch erst einen Auftrag, schaltet dann „Von Hand fahren“ ein, fährt den Roboter mit dem Controller in den Flur und gibt danach sofort den nächsten Auftrag. Er fährt auf den Linien, auf denen die Wohnung kartiert wurde; in Räume, in die keine führt, geht es nicht. Karte und Ortung müssen bleiben, sonst ist die Fahrt gescheitert. Mit `app:flur` nimmt er statt des Controllers das Steuerkreuz der App. Dazu reißt mit `--funkabriss 3` unterwegs dreimal das WLAN ab, 1,5 s, 3 s und 1,5 s lang, während der Finger liegen bleibt: Der Roboter muss jedes Mal stehen und darf nach der langen Lücke erst weiterfahren, wenn der Finger einmal weg war. `kartieren --app` nimmt schon die Karte so auf.

**Menschen:** `--menschen kuechentuer,gegenverkehr` lässt dem Roboter je Auftrag einen Menschen begegnen. `begegnungen.json` sagt, wo er zuerst steht, wann er losgeht, wohin, und wie lange er bleibt. Beide Laserscanner sehen ihn. Er läuft nicht in den Roboter hinein: Wer auf ihn zugeht, bleibt 35 cm davor stehen. Und er zwängt sich nicht an ihm vorbei, wo kein Platz für seine Schultern ist, sondern wartet. In Zuhause 2 und 3 gibt es je vier Begegnungen.

**An den Tisch:** `--ziel kuechentisch,flur` gibt den Auftrag `go_to_table`. HomeMY fährt mit Nav2 vor den Tisch, misst seine Kante mit dem L2 und fährt an sie heran, bis der Arm die Stelle erreicht. Vor dem nächsten Auftrag muss er erst vom Tisch weg. Die Tische stehen unter `tische` in der Wohnungsdatei: Stelle auf dem Tisch, wie weit sie hinter der Kante liegt, Arm und Startplatz.

**Verdrehte Ortung:** `--verdreht 3` dreht die Ortung vor jedem Auftrag außer dem ersten um 3°, wie es am 26.12.2026 beim Umdrehen in der Küche von selbst geschah. In einem Raum, den die Karte kaum kennt, muss der Roboter das im Stand bemerken, sonst ist die enge Tür für den Planer zu.

**Ortungssprünge:** `--spruenge 3.6` setzt die Ortung in jeder engen Tür einmal auf die andere Seite, 3,6 cm neben die wahre Lage. So sprang sie am 24.12.2026 von selbst, und der Roboter blieb in der Tür stehen.

**Reicht der Rechner?** Die Roboter-Software, die nachgebildeten Geräte und der L2 brauchen zusammen etwa drei Kerne. Kommt der Rechner nicht mit, hält der L2 zu Recht an, weil seine Daten zu alt sind. Die Ausgabe nennt das unter `zu_spaet`; über 40 sagt die Fahrt nichts über die Fahrregeln. Dort steht auch, wie oft der Riegel des L2 fiel (einmal gehört zum Abschalten), wie oft er zurücksetzte und neu anlief und wie mittig er durch die Türen fuhr. Darüber stehen die Meldungen von Halteriegel, Türregel, Ortung und L2-Filter und alle Warnungen, mit der Zeit der Fahrt.

## Lange Fahrten auf GitHub

Ändert sich `reihe.json` oder eine Datei im Ordner `anlass`, nimmt GitHub für jede Zeile darin die Wohnung neu auf und fährt dann die Räume ab, mit beiden Lasern (`.github/workflows/simulation-drives.yml`, je Fahrt etwa eine halbe Stunde). Grün heißt: alle Räume erreicht. Seit dem 31.12.2026 laufen sie auf den ARM-Rechnern von GitHub (`ubuntu-24.04-arm`): Die sind alle gleich und kommen mit. Von den anderen sind drei Arten zu langsam, und auf main landeten drei von 16 Fahrten dreimal hintereinander auf so einem. Aufnahme, Protokoll und Karte liegen 14 Tage am Lauf unter „Artifacts“; die Datei aus `fahrten/` lässt sich in der App abspielen. `spruenge_cm: 0` fährt ohne Ortungssprünge. Nur erfundene Wohnungen: Das Repository ist öffentlich. Wer eine Probe braucht, schreibt den Grund in die Datei seines Zweigs, etwa `anlass/fahrsimulation.txt`, und nur dorthin: So ändern zwei Zweige nie dieselbe Zeile. Ohne neuen Grund fahren nur die Zeilen, die in `reihe.json` neu oder geändert sind. `dazu` stellt Dinge aus `hindernisse.json` in die Wohnung, die auf der Karte fehlen, etwa das flache Schuhregal, neben dem im Flur 74 cm frei bleiben. Kommt beim Zusammenführen die Datei eines anderen Zweigs mit, wird auch gefahren. Von Hand schützt HomeMY nichts, so hat es der Projektinhaber entschieden: `von_hand` steuert mit dem Controller durch die enge Küchentür, `handy` mit dem Steuerkreuz der App und abreißendem WLAN durch die Schlafzimmertür (81 cm), denn in der Küchentür bleiben neben dem offenen Blatt 3 cm je Seite, und dort streifte der nachgebildete Mensch am 31.12.2026 die Wand. Kam der Prüfrechner bei einer gescheiterten Fahrt öfter als 100-mal nicht mit, fährt sie ein anderer noch einmal (`fahrt.py` endet dann mit 75), höchstens zweimal (`<Fahrt>-again`, `<Fahrt>-last`). Scheitert sie auf einem Rechner, der mitkam, oder auf dem letzten, bleibt sie rot.

Ändert sich `erfinden.py`, `viele.py` oder eine Datei im Ordner `anlass_viele`, rechnet GitHub 100 erfundene Wohnungen durch, je drei Wege mit hängenden Armen und mit einem Gegenstand in jeder Hand (`.github/workflows/invented-homes.yml`, etwa eine Viertelstunde). Der Lauf nennt jede Fahrt, die etwas berührte oder nicht ankam. Rot wird er, wenn er etwas berührt oder weniger als neun von zehn Fahrten ankommen (`--streng`). Jeder Lauf fährt andere Wege mit anderen Messfehlern, seine Zahl steht in der Ausgabe („Zufall“). Mit derselben Zahl (`--zufall`, auf GitHub das Feld `chance`) fahren zwei Zweige dieselben Fahrten und lassen sich vergleichen.

## Schnell rechnen statt fahren

`wegprobe.py` lässt den echten Planer, die echte Türregel, die echte Schutzregel sowie Tempowächter, Haltezonen und Arm-Sperre des L2 gegen ein Rechenmodell von Regler und Roboter laufen, mit verzogener Karte, ungenauer Ortung und Laserrauschen. Das ersetzt keine Fahrt, zeigt aber in einer Minute, wo es klemmt:

```bash
python3 wegprobe.py ../../src/homemy_simulation/worlds/zuhause_2.json --nur kueche,bad
```

`--tuer 0.71` ändert die Breite der engen Türen, `--rutschen 1,1` versetzt den Roboter auf jeder Schwelle um etwa 1 cm und 1 Grad, `--wandern 2` macht die Ortung doppelt so unruhig. Schwellen und Teppichkanten spürt der gerechnete Roboter mit den Antriebsrädern wie der echte mit dem Lagesensor. `--anhalten 1` hält ihn an jeder engen Tür irgendwo 1 bis 20 s lang fest, wie es der Riegel des L2 tut, und jedes zweite Mal auch rückwärts. Der L2 ist hier so unzuverlässig wie sein echter Filter: Er übersieht manche Klinke (`UEBERSEHEN`) und meldet manchmal das ganze Türblatt als vorstehend (`GANZES_BLATT`). `--abstand` ändert den Schutzabstand **nur in dieser Rechnung**.

`--schuhe 7` stellt bei jeder Reihe sieben andere niedrige Dinge an die Wände, die nur der L2 sieht. Was in der Wohnung sonst über oder unter der Ebene des kleinen Lasers steht, etwa Tischplatten, Waschbecken und die Schuhe in „Zuhause 3“, zeigt er in jedem Fall.

`--nur-karte 5` stellt bei jeder Reihe fünf Kisten auf die Karte, die es nicht mehr gibt, `--alles-bleibt` lässt HomeMY sie nicht herausnehmen. `--sauberer-laser` lässt die Messfehler des kleinen Lasers weg: keine Punkte in der Luft neben Kanten, kein verlorener Strahl.

`--tische` rechnet aus jedem Raum dahin, wo die Anfahrt an einen Tisch beginnt, und zwar bis zum Schluss: Angekommen ist HomeMY erst, wenn er dort gerade steht. Ohne den Schalter endet jede Fahrt 15 cm vor dem Ziel. Mit `--streng` meldet das Programm einen Fehler, wenn er etwas berührt oder an einem der Tische in mehr als einer von 20 Fahrten kurz davor scheitert. So läuft es zusammen mit den langen Fahrten auf GitHub („in front of the tables“). Die eine lange Fahrt an den Tisch hatte nicht gezeigt, dass HomeMY sich dort manchmal festfuhr ([Nachweis](../../docs/decisions/2027-01-01-where-a-table-approach-begins.md)).

`--karte <Ordner>` rechnet auf der Karte, die der Roboter mit `fahrt.py kartieren --lager <Ordner>` selbst gemacht hat. Dort fehlen Wandstücke, die sein Laser nie sah, und genau daran scheiterte die Türregel einmal, obwohl auf der gerechneten Karte alles gelang.

`--physik` ersetzt das Rechenmodell des Roboters durch den aus der 3D-Simulation, mit Reifen, Stützrollen und Schwellen. Das dauert etwa zehnmal länger (rund 5 s je Türfahrt), zeigt aber, was dem Rechenmodell entgeht: Auf einer Schwelle rutscht ein Rad, und der Roboter dreht sich anders, als er glaubt. Steht nur ein Rad darauf, neigt er sich, und ein Arm kommt dem Pfosten bis zu 1,4 cm näher; eine Berührung zählt mit. `--rollen 30,8` nimmt andere Stützrollen (Durchmesser und Nachlauf in mm), auch bei `fahrt.py`.

## Was die Simulation kann und was nicht

- **Wie an Amadeus gemessen:** Motorrampen und Laufzeit der ESS23-RS.
- **Aus dem CAD:** Maße, Räder, Ort der Stützrollen, blinde Sektoren des STL-27L mit Schlitzring, hängende Arme.
- **Gerechnet, am Roboter zu prüfen:** Die Stützrollen des Projektinhabers (30 mm, 16 mm Nachlauf laut Händler) kommen über Schwellen von 6 mm und auf einen festen 10-mm-Teppich. Mit den 8 mm Nachlauf, die in der CAD gezeichnet sind, stellen sie sich an der Kante quer, und die Antriebsräder drehen durch (`docs/decisions/2026-12-23-casters-need-more-trail.md`).
- **Angenommen:** Gewichtsverteilung (35 kg, geschätzt sind 30 bis 40), Reifensteife, Haftung. Akku und PC sitzen mittig im ersten Drittel des Gehäuses; gelesen als unteres Drittel der Höhe.
- **Kleiner Laser (STL-27L):** Rauschen 1 cm. Neben einer Kante endet jeder zweite Strahl irgendwo zwischen ihr und dem, was dahinter steht, und jeder zwanzigste Strahl kommt nicht zurück. Beide Anteile sind angenommen; am echten Sensor hat sie noch niemand gezählt.
- **Unitree L2:** Rauschen 1 cm und Drehzahl des Kopfes sind angenommen, die Arme melden keine Gelenkstellung.
- **Teppiche** (`"weich": true` in der Weltdatei) geben unter den Stützrollen 3,6 mm nach; angenommen.
- **Menschen** gehen feste Wege und bleiben vor dem Roboter stehen, wenn sie auf ihn zugehen; sie weichen ihm nicht aus. Ihre Beine bewegen sich, ihre Arme nicht.
- **Fehlt noch:** Glas und Spiegel, abgeschrägte Schwellen, Haustiere.
