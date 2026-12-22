# Halter für den Unitree L2 im Turm

Frontsegment des Turms mit Öffnung und ein Halter, der den L2 innen trägt. Lage und Begründung: [Entscheidung vom 22.12.2026](../../docs/decisions/2026-12-22-l2-in-tower-front.md). Nur gerechnet, noch nichts gedruckt.

![Ansichten](ansicht.png)

## Dateien

| Datei | Inhalt |
| --- | --- |
| `L2_Turm_Baugruppe.step` | Segment, Halter und ein L2-Modell nach dem Handbuch, an ihrem Platz im Roboter |
| `Druckteile_STEP/01_Turmsegment_vorn_L2_1x.step` | ersetzt `Shell_mid_straight_column_FRONT_posY_service_segment` in [`homemy.step`](../cad/README.md) |
| `Druckteile_STEP/02_L2_Halter_1x.step` | Halter |
| `Druckteile_STL/` | dieselben Teile, zum Drucken gedreht, dazu `00_Probestueck_Oeffnung.stl` |

Die STEP-Dateien haben die Koordinaten von `homemy.step`: am Ursprung einfügen, dann sitzen sie richtig.

## Maße

| Maß | Wert |
| --- | --- |
| Öffnung | Ø 86 mm, Mitte 956 mm über dem Boden (CAD z = 914), Kante außen 1 mm gebrochen |
| Halter an den L2 | 4 × Ø 3,3 auf Lochkreis Ø 51 mm, erstes Loch 22,5° neben dem Kabel, alle 90° |
| Halter an das Segment | 4 × M3 bei x = ±52,5 mm, CAD z = 890 und 950 |
| Verstärkungsrahmen innen | 6 mm dick, Taschen Ø 4,0 × 7 mm für M3-Einschmelzgewinde; davor bleiben 2,2 mm Wand |
| Luft um den L2 | mindestens 3,1 mm eingebaut, 2,5 mm beim Einschieben in jeder Kopfstellung |
| Nächstes Turmteil hinter dem Halter | 13,9 mm (Deckel) |

## Schrauben

8 × M3×10 Zylinderkopf und 4 × M3-Einschmelzgewinde. **Am L2 keine längeren Schrauben:** Seine Gewinde sind 6 mm tief, mit M3×10 greifen 5 mm.

## Drucken

- **Material:** kein PLA. Der L2 gibt etwa 10 W ab, seine Unterseite darf laut Handbuch bis 85 °C warm werden. ASA ist die sichere Wahl, PETG nur, wenn die Temperaturmessung in Stufe D2 passt.
- **Halter:** Rückseite auf dem Bett, 124 × 84 × 36 mm, ohne Stützmaterial. Schwarz drucken, er ist durch den Spalt der Öffnung zu sehen.
- **Segment:** stehend, 350 × 123 × 210 mm wie bisher. Stützmaterial nur in der Öffnung.
- **Blende:** Die Front ist glatt. Folie, Lack oder ein Farbwechsel im Druck bleiben bündig. Aufgesetzt werden darf sie nicht, das nähme Reserve bei der Sicht.
- **Probestück:** zuerst drucken, 136 × 122 mm. Es zeigt Öffnung, Gewindetaschen und Sitz des Halters.

## Zusammenbau

1. Vier Gewindeeinsätze von innen in den Rahmen einschmelzen.
2. L2 mit 4 × M3×10 auf den Halter schrauben. Das Kabel zeigt nach unten und liegt in der Kerbe, ein Kabelbinder passt durch die zwei Schlitze.
3. Halter mit L2 von innen gerade durch die Öffnung schieben.
4. Halter mit 4 × M3×10 an den Rahmen schrauben.

Netzwerk und Strom: [ANSCHLUSS.md](ANSCHLUSS.md). Schritt für Schritt vom Auspacken bis zur Abnahme: [INBETRIEBNAHME.md](INBETRIEBNAHME.md).

## Offen

- Lochbild, Kabelabgang und Gehäusemaße stammen aus dem Handbuch v1.1. Vor dem Druck des ganzen Segments am echten Gerät prüfen, mit Halter und Probestück.
- Die Befestigung des Segments am Roboter plant der Eigentümer, sie gehört nicht zu diesen Teilen. Für den L2 zählt: Es muss fest und immer gleich sitzen. Nach jedem Abnehmen die Lage neu prüfen.
- PC, Akku und Kabel sind im CAD nicht gezeichnet. Hinter der Front 75 mm frei halten.

## Neu erzeugen

```bash
python3 tools/l2_mount/l2_halter.py hardware/cad/homemy.step hardware/l2-mount
```

Dauert unter einer Minute. Getestet mit Python 3.13 und cadquery-ocp; das CAD kommt aus Git LFS (`git lfs pull`). Das Skript liest die geschriebenen Dateien wieder ein und prüft Abstände, Einschieben, Schraubentiefen und Außenmaße. Zurück: das Segment aus `homemy.step`, dort ist nichts geändert.
