# homemy_manual_drive

Fahren mit dem Funk-Controller DualShock 4 (CUH-ZCT2E) beim Kartieren. Der Vertrag steht in [`contracts/hardware/manual-drive.md`](../../contracts/hardware/manual-drive.md).

**Stand:** in der Simulation getestet. An HomeMy nie gelaufen; bei Amadeus fuhr der Projektinhaber mit demselben Controller und derselben Belegung.

## Gedrückt fährt, losgelassen steht, und ohne Funk steht er auch

Steuerkreuz drücken fährt, loslassen hält an. Hört HomeMY den Controller nicht mehr, hält er ebenfalls an, auch wenn die Richtung noch gedrückt ist (Entscheidung des Projektinhabers vom 25.12.2026, [Begründung](../../docs/decisions/2026-12-25-stop-when-the-controller-is-lost.md)).

**Warum es dafür einen eigenen Wächter braucht:** Reißt der Funk still ab, etwa weil jemand zu weit weg geht oder der Akku leer ist, wiederholt der Joystick-Treiber die letzte Richtung, bis Linux den Controller abmeldet. Das dauert bis zu 20 s, also 2,4 m, mit R1 4 m, und einen Kollisionsschutz gibt es beim Fahren von Hand nicht (Entscheidung vom 23.12.2026, [Begründung](../../docs/decisions/2026-12-23-no-collision-protection-by-hand.md)). Wer steuert, passt auf.

**Wie er es merkt:** Der DualShock 4 meldet sich alle 4 ms, auch wenn niemand etwas drückt. Jede Meldung erscheint am Bewegungssensor des Controllers, einem eigenen Eingabegerät. Dort hört der Knoten `controller_link` zu und sagt auf `/homemy/controller/link`, ob in den letzten 0,15 s etwas kam. Nur dann lässt die Bewegungsfreigabe Befehle vom Controller durch. In der Simulation steht der Roboter 4 bis 6 cm nach dem Abriss, mit R1 6 bis 7 cm; ohne den Wächter fuhr er 130 cm weiter an einen Schrank. Der Kartiermodus bleibt an: Ist der Controller 0,1 s lang wieder zu hören, fährt der Roboter, was dann gedrückt ist.

Sind zwei Controller verbunden, weiß niemand, welcher steuert: Dann fährt keiner. Dasselbe gilt für einen Controller ohne Bewegungssensor. Der Grund steht im Protokoll.

## Am HomeMy-Rechner prüfen (Schritt M1)

Das Prüfprogramm bewegt nichts. Es hört dem Controller zu, während man mit ihm durch die Wohnung geht, hier fünf Minuten lang:

```bash
ros2 run homemy_manual_drive controller_link_check 300
```

Am Ende steht die längste Pause und ob die Grenze von 0,15 s passt. Ist sie zu knapp, schlägt es eine andere vor; sie gehört als `link_timeout_s` in `config/manual_drive.yaml`. Abschalten lässt sich der Wächter mit `controller_link_topic: ""` in `motion_gate.yaml` und `homemy_mapping_mode.yaml`.

## Controller-Profil

`launch/manual_drive.launch.py` startet `joy_node`, `teleop_twist_joy` und den Wächter `controller_link`. Die Befehle gehen an `/homemy/cmd_vel/teleop`, also an die Bewegungsfreigabe, nie direkt an den Antrieb.

| Taste | Wirkung |
| --- | --- |
| Steuerkreuz hoch/runter | vorwärts/rückwärts, 0,12 m/s |
| Steuerkreuz links/rechts | drehen, 0,40 rad/s |
| R1 gehalten | schneller: 0,20 m/s und 0,70 rad/s |

Übernommen aus Amadeus (`src/robot_bringup/config/teleop_joy.yaml`, Commit `05439c7`): Steuerkreuz statt Stick, Totzone 0,20, kein Totmann-Knopf (Entscheidung des Projektinhabers). Achsen- und Tastennummern werden in Schritt M1 am HomeMy-Rechner bestätigt.
