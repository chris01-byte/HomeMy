# homemy_mission

Auftragssteuerung von HomeMy. Version 1 kennt drei Aufträge: **zu einem Raum fahren**, **an einen Tisch fahren** und **etwas von einem Tisch zum anderen bringen**. Dazu kommt **Abbrechen**. Die Schnittstelle zur App steht in [`contracts/api/app-bridge.md`](../../contracts/api/app-bridge.md), Abschnitt Missions.

**Stand:** in der Simulation getestet. Am Roboter nie gelaufen.

## Ablauf

1. Die App sendet `go_to_room` mit der Raum-ID.
2. Der Knoten prüft: kein Auftrag läuft, niemand fährt von Hand (Kartiermodus oder ohne neue Karte), Roboter bereit, Standort sicher, Räume gehören zur geladenen Karte, Navigation bereit. Fehlt etwas, lehnt er ab und nennt den Grund.
3. Er löst das Fahrziel des Raums auf. Der Code dafür ist aus Amadeus übernommen (`semantic_room_goal.py`, Commit `05439c7`), samt Tests.
4. Er schickt das Ziel an Nav2 (`navigate_to_pose`) mit dem Verhaltensbaum ohne Recovery aus `homemy_navigation`.
5. Er meldet `/homemy/mission/drive_active`. Nur damit öffnet die Bewegungsfreigabe die Navigation.

## Holen und bringen

`bring` reiht aneinander: weg vom Tisch, fahren, an den ersten Tisch, **greifen**, gerade zurück, Arm in die Fahrhaltung, zum zweiten Tisch fahren, heranfahren, **abstellen**, gerade zurück. Greifen, Abstellen und die Haltung macht der Arm (`arm/holen`, `arm/abstellen`, `arm/haltung`, [Vertrag im Arm-Repo](https://github.com/chris01-byte/roboterarm-robstride), `contracts/auftrag.md`). Ohne das Paket `roboterarm_interfaces` lehnt der Knoten `bring` ab, alles andere geht wie immer.

- **Der Roboter fährt nur, wie der Arm es erlaubt.** Hält er gerade etwas über der Fläche, geht es nur gerade zurück. Überallhin fährt HomeMY erst, wenn der Arm die Fahrhaltung gemeldet hat.
- **Was der Arm verlangt, geschieht:** dasselbe noch einmal, oder wegfahren und neu heran, dorthin, wo er den Gegenstand gesehen hat. Beides höchstens zweimal je Tisch. Danach endet der Auftrag, und die App zeigt den Satz des Arms.
- **Ist auf dem zweiten Tisch kein Platz,** behält er den Gegenstand in der Hand.
- **Stürzt das Programm des Arms ab,** fragt HomeMY es nach dem Neustart noch einmal. Hält der Arm den Gegenstand dann schon, geht es gleich weiter.
- **Verlässt der Arm unterwegs seine Fahrhaltung,** hält HomeMY an und bittet ihn, sie wieder einzunehmen. So ist es, wenn er sich ablegt, weil der Akku fast leer oder ein Motor zu heiß ist, wenn ihn jemand abschaltet oder wenn er angestoßen wurde. Kann er es nicht, endet der Auftrag mit dem Satz des Arms, und was er in der Hand hat, behält er. Kann er es, geht die Fahrt weiter. Meldet der Wächter des Arms, dass er sich ablegt, steht HomeMY sofort (Bewegungsfreigabe, `arm_goes_down`), und der Auftrag fragt gleich. Sonst zählt erst, was der Arm 3 s lang meldet, denn nach einem Absturz muss sein Programm selbst erst nachsehen (1.1.2027).
- **Bricht jemand ab, während der Arm über dem Tisch steht,** nimmt ihn der nächste Auftrag zuerst in die Fahrhaltung, auch wenn es nur in einen Raum gehen soll.

## Am Tisch

Jeder Auftrag hat bis zu drei Schritte ([Vertrag](../../contracts/ros/table-approach.md)):

1. **Weg vom Tisch** (`/table_leave`), falls der Roboter an einem steht. Dort zu drehen, würde ihn berühren. Steht er an keinem, dauert das nichts. Das Programm dafür gehört zum L2. War es schon einmal da und fehlt gerade, wartet der Auftrag bis zu 30 s darauf, denn nur dieses Programm weiß, ob der Roboter an einem Tisch steht. Die Meldung sagt dann „Ein Programm antwortet gerade nicht, HomeMY wartet darauf.“
2. **Fahren** mit Nav2 zum Fahrziel des Raums.
3. **An den Tisch** (`/table_approach`), nur bei `go_to_table`. Danach endet der Auftrag, der Roboter steht, und der Arm kann arbeiten.

**Hin und zurück braucht er dort keine Lage auf der Karte,** denn die Tischanfahrt lenkt nach der Kante und nach den Rädern (`/table_approach/steers`). Vor einem offenen Schrank passt das Laserbild manchmal so wenig zur Karte, dass niemand der Lage traut. Deshalb nimmt der Knoten nach einem Tisch-Auftrag auch dann einen neuen an und fährt erst einmal weg. Überall sonst nimmt er ihn bis 5 s nach der letzten sicheren Lage noch an, denn oft stellt sich die Ortung nur gerade richtig. Bevor Nav2 weiterplant, wartet er bis zu 30 s auf die Lage.

**Bricht die Anfahrt ab, setzt der Auftrag noch einmal ganz neu an:** weg vom Tisch, zum Anfang, wieder hin. Das gilt, wenn etwas im Weg blieb oder jemand den Roboter bewegt hat (905) und wenn das Programm abgestürzt ist, einmal je Auftrag. Schwieg währenddessen der L2, etwa weil er sich neu gestartet hat, zählt es nicht, und der Auftrag wartet zuerst auf ihn. Gibt es dort keine Kante (904), liegt die Stelle außer Reichweite des Arms (906) oder ist das Ziel ungültig (902), endet der Auftrag sofort. Vorher endete er bei allem sofort (gefunden bei der Prüfung des L2-Codes, 26.12.2026): Schwieg der L2, während das Programm die Kante suchte, hieß es nach 11 s „keine Kante“. Jetzt stand der Roboter nach 40 s Schweigen 61 s nach dem Auftrag richtig am Tisch (ganze Software, Simulation).

In der App gibt es `go_to_table` noch nicht, nur für Werkzeuge.

## Nach einem Not-Halt

**Der Roboter steht, bis ein Mensch ihm einen neuen Auftrag gibt** ([Entscheidung](../../docs/decisions/2026-12-24-after-an-emergency-stop.md), 24.12.2026). Meldet die Bewegungsfreigabe einen Not-Halt, endet der laufende Auftrag mit allen Anläufen als „abgebrochen“, Ergebnis `emergency_stop`. Waren die Motoren stromlos, wie beim Schalter am Prototyp, heißt es `motor_power_lost`, und wenn ein Fahrmotor nicht mitdreht, `motor_fault`. Das Lösen bringt nichts zurück. Solange der Knopf gedrückt ist, lehnt der Knoten neue Aufträge ab, danach nimmt er sie sofort wieder an. Ohne Motorstrom kann jemand den Roboter geschoben haben, und die Räder melden davon nichts. Das prüft der Ortungsverwalter von selbst, sobald die Motoren wieder Strom haben (`src/homemy_navigation/README.md`).

Ohne Lebenszeichen der Bewegungsfreigabe beginnt kein Auftrag, denn ohne sie fährt nichts.

## Selbstheilung

- Antwortet der Antrieb nicht, zum Beispiel weil sein USB-Kabel gezogen ist, wartet der Auftrag bis zu 180 s und fährt dann von selbst weiter. Ein Anlauf, der daran scheitert, zählt nicht. Vorher gab der Auftrag nach 11 s auf (Simulation, 24.12.2026). Dauert es zu lange, endet er mit `drive_lost`. Neue Aufträge lehnt der Knoten so lange ab (`drive_not_ready`).
- Scheitert eine Fahrt, wartet der Knoten 3 s und versucht es erneut, höchstens dreimal an derselben Stelle und neunmal im ganzen Auftrag. Erst dann endet der Auftrag als „nicht erfüllt“, und der Roboter ist wieder bereit. Eine andere Stelle ist es, wenn mindestens 1 m weniger zu fahren bleibt. Vorher galten drei Anläufe für den ganzen Weg: Zwei harmlose Fehlschläge, 5 m auseinander, ließen für den Rest nur noch einen übrig (ganze Software, 25.12.2026).
- Findet der Planer keinen freien Weg oder steht etwas im Weg, sieht der Roboter vor dem nächsten Versuch noch einmal genau hin (`/homemy/localization/look_again`): Der Ortungsverwalter gleicht den Laserblick im Stand mit der Karte ab und räumt beide Hinderniskarten. Schon 6 cm falsche Lage schließen auf ihr eine enge Tür, und im Stand berichtigt sich das nicht von selbst.
- **Steht jemand im Weg, wartet er bis zu 120 s** (`shut_grace_s`) und sieht alle paar Sekunden nach, ohne dass es einen Anlauf kostet: Wer in der Tür steht, geht meistens wieder. Das gilt, wenn der Planer keinen Weg findet, wenn der Regler etwas vor sich sieht (`FollowPath` 104 oder 106) und wenn er nicht vorankommt (105), während der Riegel des L2 auf freien Weg wartet oder die Bewegungsfreigabe wegen eines Hindernisses sperrt. Die Meldung sagt so lange „Dorthin ist gerade kein freier Weg zu finden. HomeMY wartet, vielleicht steht nur jemand im Weg.“ oder „Etwas steht im Weg oder zu dicht neben HomeMY. HomeMY wartet, bis der Weg frei ist.“ Bleibt es dabei, endet der Auftrag mit dem Rat, es wegzuräumen oder HomeMY ein Stück davon wegzuschieben: Steht er näher als 3 cm an etwas, etwa weil ihn jemand schief zwischen zwei Türpfosten geschoben hat, kommt er meistens nicht allein heraus. Kommt er zwischendurch voran und wird später wieder aufgehalten, beginnt die Zeit von vorn, höchstens zehnmal je Auftrag. Vorher gab der Auftrag nach 14 s auf, während ein Mensch 25 s lang in der Küchentür stand (ganze Software, Simulation, 25.12.2026).
- **Findet er keinen Weg zu einem nahen Ziel und schaut gerade woanders hin, dreht er sich erst dorthin** (`look_there`, 31.12.2026). Solange er steht, merkt sich der Filter des L2 bis zu 5 Minuten, was neben ihm war und wo er nicht hinschauen kann. Ein Mensch stand am Ziel und ging, während HomeMY 107° daran vorbeischaute. Danach stand er zwei Minuten lang 60 cm vor seinem Ziel in einem leeren Zimmer und gab auf. Mit derselben Begegnung noch einmal: Er drehte sich hin, nach 7 s war die Stelle für ihn frei, 28 s nach dem Weggehen war er am Ziel. Steht dort wirklich jemand, behält er ihn so im Blick. Höchstens zweimal je Wartezeit, nicht zwischen Türpfosten, und nur mit L2. Ist das Ziel weiter als 1,3 m weg, versperrt etwas anderes den Weg, vielleicht die Tür, auf die er gerade schaut: Dann bleibt er so stehen. Als Anlauf zählt es nicht.
- **Am Ziel, aber verdreht:** Bricht Nav2 die Fahrt weniger als 18 cm vor dem Ziel ab, meldet es trotzdem „erreicht“, nur mit einem Fehlercode. So stand der Roboter bis zu 73° falsch herum: Genau 15 cm neben dem Ziel drehte er sich hin und her, bis die Zeit um war. Das verhindert jetzt `door_path` (`src/homemy_navigation/README.md`), aber auch ein Hindernis kann ihn dort aufhalten. Deshalb versucht er es noch einmal. Klappt auch der letzte Versuch nicht ganz, ist er angekommen, und die Meldung sagt dazu, dass er sich nicht drehen konnte. Vor einem Tisch ist das gleichgültig, dort dreht ihn die Tischanfahrt.
- **Stürzt das Programm ab, das gerade fährt,** kommt es ohne seinen Auftrag wieder und kann das niemandem sagen. Der Knoten wartete dann für immer auf das Ergebnis, auch nach 30 Minuten noch, und lehnte jeden neuen Auftrag als `busy` ab. Jetzt fragt er nach 5 s ohne ein Wort noch einmal nach dem Ergebnis. Ein neues Programm antwortet sofort, dass es den Auftrag nicht kennt, und der Knoten schickt ihn noch einmal: ein Fehlversuch wie jeder andere. Antwortet 120 s lang niemand, gilt der Auftrag ebenfalls als verloren. Nimmt danach 30 s lang niemand das Ziel an, endet er als `goal_rejected`, am Tisch als `table_not_reached` oder `table_leave_failed`. Das gilt für Nav2 genauso wie für die beiden Programme am Tisch. Mit der ganzen Software, das Tischprogramm mitten in der Anfahrt mit `kill -9` beendet: vorher nach 200 s noch nicht am Ziel, jetzt nach 60 s am Tisch (Simulation, 26.12.2026).
- Ein neuer Versuch beginnt erst, wenn der Standort sicher ist.
- Ist der Standort nicht mehr sicher, hält die Bewegungsfreigabe den Roboter an. Der Auftrag wartet bis zu 30 s, dass der Roboter sich wiederfindet; so lange braucht höchstens eine Suche über die ganze Karte.
- Fehlen dem Kollisionsschutz Daten, zum Beispiel weil der L2 sich nach einer Störung neu startet, hält sein Riegel den Roboter an. Der Auftrag wartet bis zu 180 s darauf (120 s braucht der L2 höchstens zum Warmlaufen) und fährt dann von selbst weiter. Ein Anlauf, der daran scheitert, zählt nicht, höchstens zehnmal je Auftrag. Ohne das gab der Auftrag nach 11 s endgültig auf, obwohl der L2 nach 15 s wieder da war (Simulation, 24.12.2026). Dauert es zu lange, endet der Auftrag mit `protection_lost`. Abschalten lässt sich das Warten, indem `stop_latch_state_topic` auf ein Topic zeigt, auf dem niemand sendet. Braucht der Riegel eine Freigabe, steht das in der Meldung.
- Beginnt jemand, von Hand zu fahren, mit oder ohne neue Karte, wird der Auftrag abgebrochen. Danach nimmt der Roboter sofort wieder Aufträge an, außer es liegt eine neue Karte ungespeichert da. Ein Fehler oder das Ausschalten beenden ihn.
- Nach einem Neustart läuft kein Auftrag von selbst weiter.

## Schnittstellen

| Richtung | Topic | Typ |
| --- | --- | --- |
| Eingang | `/homemy/mission/command_json` | `std_msgs/String` |
| Eingang | `/homemy/room_manager/status_json`, `/homemy/localization/status_json`, `/homemy/localization/ready`, `/table_approach/steers`, `/homemy/mapping_mode/active`, `/homemy/lifecycle/state` | |
| Eingang | `/homemy/motion_gate/status_json` | `std_msgs/String`, latched |
| Eingang | `/homemy/door_path/status_json`, `/stop_latch/state` (nur mit L2) | `std_msgs/String`, latched |
| Ausgang | `/homemy/mission/status_json` | `std_msgs/String`, latched |
| Ausgang | `/homemy/mission/drive_active` | `std_msgs/Bool`, latched |
| Ausgang | `/homemy/mission/to_a_table` | `std_msgs/Bool`, latched: ob diese Fahrt da endet, wo die Anfahrt an einen Tisch beginnt |
| Ausgang | `/homemy/localization/look_again` | `std_msgs/String`: `no way` oder `ahead`, nur für das Protokoll |
| Aktion | `/navigate_to_pose` | `nav2_msgs/action/NavigateToPose` |
| Aktion | `/table_leave`, `/table_approach` (nur mit L2) | `nav2_msgs/action/UndockRobot`, `DockRobot` |
