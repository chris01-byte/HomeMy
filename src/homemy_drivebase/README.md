# homemy_drivebase

Treiber für den Fahrantrieb von HomeMy: zwei ESS23-RS an einem RS485-Bus (Modbus RTU). Der Vertrag steht in [`contracts/hardware/drivebase-commissioning.md`](../../contracts/hardware/drivebase-commissioning.md).

> Übernommen aus `src/base_hardware` in chris01-byte/Roboter_ws, Commit `05439c7` (Amadeus). Die Logik ist unverändert. Geändert sind Namen, Vorgabewerte und Texte. Das Lese-Werkzeug stammt aus `tools/kartierung/encoder_position_pruefen.py`.

**Stand:** In der Simulation fährt der Treiber simulierte Motoren über einen simulierten RS485-Bus. An den HomeMy-Motoren ist er nie gelaufen.

## Sichere Voreinstellung: Der Treiber bewegt nichts

Mit der mitgelieferten Konfiguration rechnet der Treiber nur. Er öffnet den RS485-Adapter nicht und sendet nichts an die Motoren. Drei Sperren liegen hintereinander:

| Sperre | Parameter | Voreinstellung |
| --- | --- | --- |
| Trockenlauf | `dry_run` | `true` |
| RS485-Freigabe | `allow_rs485` | `false` |
| Encoderwerte bekannt | `encoder_counts_per_motor_revolution`, `encoder_expected_segment`, `encoder_expected_resolution` | alle `0`: gesperrt |

Ein Motorlauf braucht alle drei. Die Werte kommen aus den Inbetriebnahme-Schritten H1 bis H3 und aus einer ausdrücklichen Freigabe durch eine Person am Roboter.

Im Trockenlauf meldet der Treiber auf `/odom` die *befohlene* Bewegung, nicht eine gemessene. Der Roboter steht dabei.

## Was der Treiber tut

- Er nimmt `/cmd_vel` an. Dieses Topic kommt nur von der Bewegungsfreigabe.
- Er rechnet die Radgeschwindigkeiten und Motordrehzahlen aus (Getriebe 10:1).
- Bleibt `/cmd_vel` 0,25 s aus, stoppt er beide Motoren, auch wenn der Rechner in diesem Augenblick seine Uhr zurückstellt.
- NaN oder unendliche Werte verwirft er und stoppt.
- Die Odometrie kommt aus den absoluten Encoderzählern der Motoren, nicht aus den Sollwerten. Bremswege und kurze Buslücken gehen so nicht verloren.
- **Waren die Motoren stromlos, wartet er auf einen Nullbefehl.** Am Prototyp nimmt der Not-Halt-Schalter nur den Motoren den Strom, und kein Programm erfährt davon. Ohne Strom vergessen die Motoren aber die Rampen, die der Treiber hineingeschrieben hat. Deshalb liest er sie bei jedem Verbindungsaufbau und nach jeder Lücke in den Antworten zuerst zurück. Fehlt etwas, meldet er `motors_on_since` mit dem Zeitpunkt und fährt erst wieder, wenn einmal null befohlen wurde. Den laufenden Auftrag beendet daraufhin die Bewegungsfreigabe (`docs/decisions/2026-12-24-after-an-emergency-stop.md`). Ein gezogenes USB-Kabel ändert in den Motoren nichts und heilt wie bisher von selbst.
- **Dreht ein Motor nicht, wie befohlen, hält er beide an.** Ein ESS23 in Alarm, etwa nach Überstrom, schaltet sich ab, antwortet aber weiter, und das selbsthemmende Getriebe hält sein Rad fest. Der andere drehte den Roboter dann darum herum, in der Simulation um 137° in 5 s, und der Treiber meldete, alles sei in Ordnung (25.12.2026). Jetzt vergleicht er die Encoder mit den bestätigten Drehzahlen (`follow_watch.py`): Schafft ein Motor weniger als die Hälfte und wird auch nicht schneller, oder dreht er falsch herum, stehen nach etwa 0,2 s beide, der Roboter dreht sich noch um 5 bis 6°. Die beiden Zähler liest er nacheinander, darum zählt nur die Zeit, die sicher zwischen zwei Antworten liegt. Vorher galt auf einem überlasteten Rechner einmal ein gesunder Motor als blockiert (26.12.2026). Er meldet `motor_fault` und `motor_fault_since` und wartet auf einen Nullbefehl. Den Alarm löscht erst Aus- und Einschalten der Motoren, am Prototyp der Not-Halt-Schalter.
- **Den nächsten Sollwert schickt er erst, wenn beide Motoren den vorigen erreicht haben oder stehen.** Die Motoren rechnen jede Rampe vom vorigen Sollwert aus, nicht von ihrer wirklichen Drehzahl. Kam nach einem kurzen Halt sofort der nächste Befehl, schlich ein Rad noch nach 1,2 s mit einem Viertel seines Tempos (25.12.2026). Ein Halt geht immer sofort hinaus. Danach wartet er, bis die Encoder beide Räder stehen sehen, meist 0,2 bis 0,5 s, höchstens 1 s: Folgt der Halt kurz auf einen winzigen letzten Sollwert, bremst der Motor nur in dessen Tempo aus. Rückwärts vom Tisch und gleich in die andere Richtung hinkte ein Rad deshalb mit 30 von 50 U/min hinterher, und der Wächter hielt es für ausgefallen (nachgerechnet in 20 von 200 Umkehrungen, jetzt in keiner).
- Antwortet ein Motor auch auf den zweiten Stopp nicht, meldet er ihn als `cannot_stop`: Er dreht sich womöglich weiter. Dann öffnet er 10 s lang alle 0,3 s den Anschluss neu und schickt als Erstes wieder den Stopp, danach alle 2 s. War das Datenkabel 1 s lang ab, steht der Roboter bei 0,10 m/s nach 12 statt nach 27 cm.
- **Der Weg einer Lücke geht nicht verloren.** Hatten die Motoren immer Strom, zählten sie weiter, und die erste Antwort nach dem neuen Verbinden holt den Weg nach. Bis zum 25.12.2026 begann die Zählung bei jedem Verbinden neu: Von 27 cm kannte die Odometrie 2. Nach einem Stromausfall beginnt sie weiter von vorn, denn dann tun es auch die Zähler.
- **Er stellt den USB-Adapter auf sofortige Antwort.** Ein FTDI-Chip wartet sonst bis zu 16 ms, ob noch etwas kommt. Mit 20 statt 4 ms je Antwort meldete der Treiber den Weg der Räder 12,7- statt 16,7-mal je Sekunde (Simulation, 26.12.2026). An Amadeus setzte das eine udev-Regel, hier kann es niemand vergessen.
- Sagen die Encoder 0,3 s lang nichts, meldet er auf `/wheel/standstill` Tempo null. Das braucht nur die IMU-Fusion; ohne diese Meldung rechnete ihr Filter mit dem letzten Tempo weiter (`contracts/hardware/imu-commissioning.md`).
- Unplausible Zählersprünge, veraltete Rückmeldungen und Busfehler sperren die Fahrt und stoppen. Nach einem Busfehler baut er die Verbindung neu auf und beginnt mit einem Stopp.
- Er meldet seinen Zustand auf `/homemy/drivebase/state_json` und liefert `odom → base_link`, solange keine IMU-Fusion läuft.

## Bekannte Lücke: Die Motoren haben keine eigene Überwachung

Ein ESS23-RS dreht mit der zuletzt befohlenen Drehzahl weiter, bis er einen Stopp bekommt. Der Projektinhaber hat das am 26.12.2026 an einem echten Motor am Tisch gemessen (`tools/radmotortest`). Ein abgestürzter Treiber ließ den Roboter 1,6 m weit ungebremst gegen einen Schrank fahren (Simulation, 26.12.2026). Seitdem gilt:

- **Neben dem Treiber läuft ein kleiner Wächter** (`motor_guard.py`), der nur an einer Leitung zu ihm hängt. Reißt sie ab, schickt er beiden Motoren den Stopp, 10 bis 15 ms nach dem Absturz. Speicherabzüge (core dumps) macht der Treiber deshalb keine: Linux hielte die Leitung offen, bis der Abzug geschrieben ist, auf GitHub 0,4 s lang. Schweigt der Treiber 0,7 s lang, während sich ein Motor dreht, beendet er ihn vorher; im Stand hat er 2,3 s Zeit. Der Treiber meldet sich vor jeder Anfrage an einen Motor. Die längste Pause während der Fahrt steht als `longest_gap_s` in `/homemy/drivebase/state_json`.
- **Der Wächter schreibt auf, welcher Motor sich gedreht hat und den Stopp nicht bestätigt** (im Arbeitsspeicher, der Ort steht als `stop_note` in derselben Meldung). Mit PMU trennt die Bewegungsfreigabe den Motorstrom nur dann, denn erhobene Arme fallen dabei. Der nächste Treiber liest es auch und meldet so einen Motor als `cannot_stop`, bis er ihn angehalten hat.
- **Das Startprofil startet den Treiber nach 0,2 s neu.** Er weiß, wie weit der Roboter ohne ihn gerollt ist: Der Zählerstand steht in einer Datei im Arbeitsspeicher, und die Motoren zählen weiter.

Fällt der USB-Adapter oder der Rechner aus, während der Roboter mit Drehzahlen fährt, hält ihn die Software nicht an. Reißt nur die Busleitung eines Motors, hält der Treiber den anderen an, und der Roboter dreht sich weiter, auch ohne Fahrbefehl. Dann bleibt der Not-Halt-Schalter. Mit PMU lässt die Bewegungsfreigabe in beiden Fällen sofort den Motorstrom abschalten (`contracts/ros/motion-gate.md`, Regel 8). Eine Abschaltung bei Kommunikationsausfall kennt das Handbuch der Motoren nicht.

## Kurze Schritte: Räder, die von selbst stehen bleiben

Mit `motion_mode: steps` schließt sich diese Lücke ([Entscheidung](../../docs/decisions/2026-12-26-short-steps.md)). Die Simulation fährt so. **Ausgeliefert ist `speed`,** bis der Versuch mit aufgebockten Rädern bestanden ist ([Anleitung](../../docs/runbooks/first-bring-up.md), 7.2, Schritt 11).

- Alle 0,10 bis 0,12 s bekommt jeder Motor sein Tempo und ein Ziel 0,35 s voraus (FC16 ab 0x0023) und danach den Befehl, sofort dorthin zu fahren (0x0027 = 0x000D). Kommt das nächste rechtzeitig, dreht er gleichmäßig weiter. Bleibt es aus, bremst er nach 0,30 s und steht nach 0,40 s, bei 0,12 m/s nach 4 cm (`position_steps.py`).
- Soll ein Rad langsamer werden, kommt der Bremsweg dazu, gerechnet vom schnellsten Tempo der letzten 0,2 s. Sonst läge das Ziel zu nah, und der Motor führe darüber hinaus und zurück.
- Soll ein Rad andersherum drehen, hält es erst an und fährt neu los, sobald der Encoder zeigt, dass es steht: 0,15 bis 0,2 s später. Würde das andere allein den Roboter falsch drehen, etwa vom Drehen ins Geradeaus, wartet es mit. Bei kleinen Tempi (unter 57 mm/s) wartet niemand: Der Schwenk wäre kaum größer als mit Drehzahlen, und HomeMY ruckte nur.
- Antwortet ein Motor nicht auf den Halt, gilt er nur so lange als `cannot_stop`, bis er an seinem letzten Ziel stehen muss.
- Ein Nullbefehl geht sofort als Halt hinaus. Der Weg bis zum Stillstand ist derselbe wie mit Drehzahlen: bei 0,15 m/s im Mittel 2,3 cm, höchstens 2,6 cm.
- Kommt ein Ziel so spät, dass der Motor schon gebremst haben kann, zählt `late_steps` in `/homemy/drivebase/state_json` hoch. Der Vergleich mit den Encodern (`follow_watch.py`) erwartet von da an nichts mehr von ihm.

| Was ausfällt | Drehzahlen | Schritte |
| --- | --- | --- |
| Der ganze Rechner, 3 s lang bei 0,12 m/s | 35,5 cm und weiter | 2,8 cm |
| Das Datenkabel, 1 s lang bei 0,10 m/s | 12,8 cm | 2,7 cm |
| Der Treiber hängt, 0,10 m/s | 8,5 cm (Wächter) | 2,5 cm |
| Der Treiber stürzt ab, 0,10 m/s | 1,8 cm (Wächter) | 2,0 cm (Wächter) |

## Inbetriebnahme in Stufen

Die Stufen H0 bis H5 stehen im Vertrag. Kurz:

1. **H1, nur lesen:** Adapter und Motor-IDs finden, Register lesen. Kein Motorbefehl.

   ```bash
   ros2 run homemy_drivebase ess23_readonly_check --confirm-stack-stopped
   ```

   Das Werkzeug sendet ausschließlich Leseabfragen. Es zeigt auch die beiden Rampen. Nach dem Einschalten dürfen dort nicht die 99 ms aus der Konfiguration stehen, an Amadeus waren es 100 ms. Stehen sie nach Schritt H3 und einmal Aus und Ein noch da, behalten diese Motoren ihre Werte ohne Strom, und der Treiber kann den Not-Halt-Schalter nicht bemerken. Dann nicht weitermachen.
2. **H2, zusammen mit H3:** Zähler je Motorumdrehung nachmessen. Von Hand geht das nicht: Das Getriebe hält die Räder fest, und ohne Strom antworten die Motoren nicht (Amadeus, 13.08.2026). Deshalb wird zuerst der Wert eingetragen, der an Amadeus mit denselben Motoren gemessen wurde (1000), und mit aufgebockten Rädern gleich geprüft: fünf Umdrehungen des Rads sind 50 000 Zähler.
3. **H3, Räder aufgebockt, Person am Not-Halt:** erst jetzt `dry_run: false` und `allow_rs485: true`. Zuerst prüfen, welcher Motor links sitzt, dann die Drehrichtung (`invert_left`/`invert_right`). Die Reihenfolge und die Regel dazu stehen in `docs/runbooks/first-bring-up.md`, 7.2.
4. **H4:** Strecke und Drehung gegen ein Maßband kalibrieren (`wheel_radius_m`, `wheel_separation_m`).
5. **H5:** Fehlerfälle: Bus ziehen, Treiber abstürzen lassen, Not-Halt.

## Einrichtung am Roboterrechner

Die Modbus-Bibliothek kommt über pip, in genau der Version, mit der der Treiber an Amadeus lief:

```bash
python3 -m pip install -r src/homemy_drivebase/requirements-modbus.txt
```

Unter Ubuntu 24.04 verlangt pip dafür entweder eine virtuelle Umgebung oder den Schalter `--break-system-packages`. Welcher Weg am Roboterrechner gilt, wird bei dessen Einrichtung festgelegt.

Der RS485-Adapter bekommt über eine udev-Regel den festen Namen `/dev/homemy_drive`. Vorlage: `config/99-homemy-drive.rules.example`.

## Tests

- Tests ohne ROS und ohne Hardware, 74 davon von Amadeus übernommen: Sicherheitsverdrahtung des Knotens, Encoder-Odometrie mit Überlauf und Sprüngen, Lese-Werkzeug, Wächter an einer nachgebildeten Leitung.
- In `homemy_bringup` fährt der Treiber im Ende-zu-Ende-Test simulierte Motoren: Kartierfahrt, Fahrten zu Räumen, Neustarts.

```bash
colcon test --packages-select homemy_drivebase
```
