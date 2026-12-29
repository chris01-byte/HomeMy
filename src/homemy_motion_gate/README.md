# homemy_motion_gate

Die eine Stelle auf HomeMy, die Fahrbefehle zum Antrieb durchlässt. Der Vertrag steht in [`contracts/ros/motion-gate.md`](../../contracts/ros/motion-gate.md).

**Stand:** in der Simulation getestet. Am Roboter nie gelaufen. Das zweite, elektrische Bewegungs-Gate der PMU gibt es noch nicht.

## Was der Knoten tut

Er entscheidet 20-mal je Sekunde neu und sendet auf `/cmd_vel` immer einen Befehl: den freigegebenen oder null.

| Betriebsart | Befehle kommen von | zusätzlich nötig |
| --- | --- | --- |
| Fahren von Hand, mit oder ohne neue Karte (`/homemy/mapping_mode/active`) | Controller, `/homemy/cmd_vel/teleop` | der Controller ist zu hören (`/homemy/controller/link`): Reißt der Funk ab, steht der Roboter. Losgelassen steht er auch. **Kein Kollisionsschutz** |
| dasselbe | Steuerkreuz in der App, `/homemy/cmd_vel/app_pad` | auf dem Controller drückt niemand, denn der geht vor; das Handy ist zu hören. Sonst wie oben |
| Fahr-Auftrag (`/homemy/mission/drive_active`) | Navigation, `/homemy/cmd_vel/nav` | Standort sicher (`/homemy/localization/ready`) oder die Tischanfahrt lenkt gerade nach der Kante (`/table_approach/steers`), frischer Scan. In einer engen Tür muss `door_path` zu hören sein (`/homemy/door_path/leads`): Stürzt es dort ab, steht der Roboter nach 1 s, bis es wieder da ist |

Immer nötig: genau eine Betriebsart aktiv, Lebenszyklus READY, READY_LIMITED oder OPERATING, Not-Halt frisch als gelöst gemeldet, frischer Befehl. Fehlt etwas oder ist es veraltet, bleibt das Gate zu. Nichts davon rastet ein: Sobald die Bedingungen wieder erfüllt sind, geht es weiter.

**Ausnahmen sind der Not-Halt und ein Fahrmotor, der nicht mitdreht. Danach steht der Roboter, bis ein Mensch ihm einen neuen Auftrag gibt** ([Entscheidung](../../docs/decisions/2026-12-24-after-an-emergency-stop.md), 24.12.2026). Das Gate öffnet sich erst wieder, wenn der laufende Auftrag einmal zu Ende war. Von Hand heißt das: wenn das Steuerkreuz einmal losgelassen wurde. Controller und App warten jeder für sich, und eine Lücke im WLAN zählt nicht als Loslassen. Dasselbe gilt, wenn der Antrieb meldet, dass die Motoren stromlos waren, denn so wirkt der Schalter am Prototyp.

**Ein Rad, das sich nicht mehr anhalten lässt,** verliert auf einem Roboter mit PMU sofort den Strom: Meldet der Treiber `cannot_stop`, oder verstummt er, während sich die Räder drehen, und sein Wächter hat nicht beide angehalten, ruft das Gate `/pmu/drive_stop_now` auf ([Vertrag](../../contracts/ros/motion-gate.md), Regel 8). Nur Räder und Lift verlieren dann den Strom, erhobene Arme behalten ihren. Nimmt die PMU das nicht an, folgt nach 0,5 s `/pmu/motion_stop_now`: Dann fallen auch die Arme. Was der Wächter erreicht hat, steht in einer Datei im Arbeitsspeicher (`stop_note`); fehlt sie, entscheidet die Zeit: 1,5 s. Stehen beide Räder, bleibt der Strom an. Ohne PMU hilft nur der Not-Halt-Schalter, und die App sagt das.

Die Geschwindigkeit wird auf die Grenzen der Betriebsart begrenzt, von Hand 0,20 m/s und 0,70 rad/s, im Auftrag 0,12 m/s und 0,25 rad/s.

## Hindernisschutz

**Er gilt für Fahr-Aufträge, auch wenn die App sie startet. Wer von Hand fährt, fährt ohne** (Entscheidung des Projektinhabers, 23.12.2026: [Begründung](../../docs/decisions/2026-12-23-no-collision-protection-by-hand.md); zurück mit `protect_manual_driving: true`).

Der Knoten fährt den Umriss des Roboters (aus `homemy_description/config/geometry.yaml`) eine Sekunde entlang des Befehls voraus. Käme dabei ein Scanpunkt näher als 3 cm an den Umriss und näher als jetzt, wird der Befehl gesperrt. Wegfahren von einem Hindernis bleibt deshalb erlaubt, auch Zurücksetzen nach einem Halt. Nach einer Sperre geht es erst weiter, wenn der Schutz 0,5 s lang frei war.

Bekannte Lücken: In den blinden Sektoren des LiDAR merkt sich der Schutz nichts. Hindernisse unter der Scanebene von 164 mm und auf Armhöhe sieht er nicht. Die Tiefe der OAK ist noch kein Eingang.

## Ausgaben

| Topic | Typ | Inhalt |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/Twist` | Befehl an den Antrieb, 20 Hz |
| `/homemy/motion_gate/status_json` | `std_msgs/String`, latched | Betriebsart, offen oder zu, Gründe |
