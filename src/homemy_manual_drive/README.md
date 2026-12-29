# homemy_manual_drive

Fahren von Hand, mit dem Funk-Controller DualShock 4 (CUH-ZCT2E) oder mit dem Steuerkreuz in der App. Der Vertrag steht in [`contracts/hardware/manual-drive.md`](../../contracts/hardware/manual-drive.md).

**Stand:** in der Simulation getestet. An HomeMy nie gelaufen; bei Amadeus fuhr der Projektinhaber mit demselben Controller und derselben Belegung.

## Gedrückt fährt, losgelassen steht, und ohne Funk steht er auch

Steuerkreuz drücken fährt, loslassen hält an. Hört HomeMY den Controller nicht mehr, hält er ebenfalls an, auch wenn die Richtung noch gedrückt ist (Entscheidung des Projektinhabers vom 25.12.2026, [Begründung](../../docs/decisions/2026-12-25-stop-when-the-controller-is-lost.md)).

**Warum es dafür einen eigenen Wächter braucht:** Reißt der Funk still ab, etwa weil jemand zu weit weg geht oder der Akku leer ist, wiederholt der Joystick-Treiber die letzte Richtung, bis Linux den Controller abmeldet. Das dauert bis zu 20 s, also 2,4 m, mit R1 4 m, und einen Kollisionsschutz gibt es beim Fahren von Hand nicht (Entscheidung vom 23.12.2026, [Begründung](../../docs/decisions/2026-12-23-no-collision-protection-by-hand.md)). Wer steuert, passt auf.

**Wie er es merkt:** Der DualShock 4 meldet sich alle 4 ms, auch wenn niemand etwas drückt. Jede Meldung erscheint am Bewegungssensor des Controllers, einem eigenen Eingabegerät. Dort hört der Knoten `controller_link` zu und sagt auf `/homemy/controller/link`, ob in den letzten 0,15 s etwas kam. Nur dann lässt die Bewegungsfreigabe Befehle vom Controller durch. In der Simulation steht der Roboter 4 bis 6 cm nach dem Abriss, mit R1 6 bis 7 cm; ohne den Wächter fuhr er 130 cm weiter an einen Schrank. Der Kartiermodus bleibt an: Ist der Controller 0,1 s lang wieder zu hören, fährt der Roboter, was dann gedrückt ist.

Sind zwei Controller verbunden, weiß niemand, welcher steuert: Dann fährt keiner. Dasselbe gilt für einen Controller ohne Bewegungssensor. Der Grund steht im Protokoll.

## Das Steuerkreuz in der App

Ist der Kartiermodus oder „Von Hand fahren“ an, zeigt die App ein Steuerkreuz ([Entscheidung](../../docs/decisions/2026-12-28-direction-pad-in-the-app.md), 28.12.2026). Es fährt nur langsam, 0,12 m/s, und der Controller geht vor.

Die App sagt nur, wohin. Der Knoten `app_pad` macht daraus einen Fahrbefehl für die Bewegungsfreigabe. Er kennt die Tücken eines WLAN: Es hat Lücken, und danach kommt alles auf einmal an, was längst vorbei ist.

- Ein Druck gilt 0,25 s, gerechnet ab dem Absenden. Danach meldet der Knoten auf `/homemy/app_pad/link`, dass er das Handy nicht hört, und spätestens 0,32 s nach dessen letztem Wort sagt die Freigabe dem Antrieb Halt. In der Simulation rollt der Roboter noch 4 bis 6 cm.
- Nach einer Lücke bis 2 s fährt er weiter, was noch gedrückt ist. Nach einer längeren muss der Finger erst einmal weg.
- Was er nicht von Anfang an gehört hat, zählt nicht. Bei zwei Handys fährt also das erste, bis es loslässt.

## Am HomeMy-Rechner prüfen (Schritt M1)

Das Prüfprogramm bewegt nichts. Es hört dem Controller zu, während man mit ihm durch die Wohnung geht, hier fünf Minuten lang:

```bash
ros2 run homemy_manual_drive controller_link_check 300
```

Am Ende steht die längste Pause und ob die Grenze von 0,15 s passt. Ist sie zu knapp, schlägt es eine andere vor; sie gehört als `link_timeout_s` in `config/manual_drive.yaml`. Abschalten lässt sich der Wächter mit `controller_link_topic: ""` in `motion_gate.yaml` und `homemy_mapping_mode.yaml`.

Für die App: bei gesperrtem Antrieb das Steuerkreuz gedrückt halten und durch die Wohnung gehen. Jede Lücke im WLAN steht mit ihrer Länge im Protokoll von `app_pad`. Hält er oft kurz an, gehört ein größeres `timeout_s` unter `app_pad` in die örtliche Datei. Abschalten: `app_pad_topic: ""` in denselben zwei Dateien.

## Controller-Profil

`launch/manual_drive.launch.py` startet `joy_node`, `teleop_twist_joy`, den Wächter `controller_link` und `app_pad`. Die Befehle gehen an `/homemy/cmd_vel/teleop` und `/homemy/cmd_vel/app_pad`, also an die Bewegungsfreigabe, nie direkt an den Antrieb.

| Taste | Wirkung |
| --- | --- |
| Steuerkreuz hoch/runter | vorwärts/rückwärts, 0,12 m/s |
| Steuerkreuz links/rechts | drehen, 0,40 rad/s |
| R1 gehalten | schneller: 0,20 m/s und 0,70 rad/s |

Übernommen aus Amadeus (`src/robot_bringup/config/teleop_joy.yaml`, Commit `05439c7`): Steuerkreuz statt Stick, Totzone 0,20, kein Totmann-Knopf (Entscheidung des Projektinhabers). Achsen- und Tastennummern werden in Schritt M1 am HomeMy-Rechner bestätigt.
