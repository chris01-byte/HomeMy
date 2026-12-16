# Robotergreifer – Zwei-Finger-Parallelgreifer mit zentraler Spindel

**Hauptdatei für Fusion:** `Greifer_Baugruppe_halb_offen.step` (Varianten: `_geschlossen`, `_offen_115mm`).
Ursprung = Mitte der oberen Montageplatte, +Z nach oben, Greifer hängt nach −Z, X = Öffnungsrichtung.
Jedes Teil ist eine eigene Komponente (47 Körper inkl. Kaufteile).

![Schnitt halb offen](Bilder/schnitt_halb.png)

## Eckdaten
| | |
|---|---|
| Öffnung zwischen den Pads | 0 – 115 mm, Finger bleiben parallel (Parallelogramm) |
| Finger | ca. 65 mm unter dem unteren Gelenk, Pad 48 × 22 mm (TPU) |
| Antrieb | NEMA17-Pancake → Kupplung 5/8 → Tr8x2 (Festlager 608ZZ + 2 Stellringe) → Mutternschlitten → Koppeln → Winkelhebel am inneren Lenker |
| Mutterhub | 17,2 mm = 8,58 Umdrehungen (zu → 115 mm auf) |
| Zeit 5 / 6,5 / 8 s | 103 / 79 / 64 U/min (343 / 264 / 215 Vollschritte/s) |
| Greifkraft je Finger | ca. 15 N bei Fahrt, ca. 20–28 N beim Zufahren bis Stillstand (0,14 Nm); über die ganze Öffnung fast konstant |
| Selbsthemmung | ja (Steigungswinkel 5,2° < Reibwinkel 5,9–8,8°) → hält ohne Strom |
| Maße | 108 × 52 mm, Höhe ca. 275 mm (geschlossen), Masse ca. 0,6 kg |

## Funktionsprüfung (durchgeführt)
- **Kinematik:** Übersetzung Mutterweg/Fingerweg 0,29–0,32, Übertragungswinkel Koppel–Hebel ≥ 57°, Koppel max. 13° schräg → kein Totpunkt, gleichmäßige Geschwindigkeit. Diagramme: `Bilder/auslegung_diagramme.png`.
- **Kollision 3D:** 20 Stellungen von −3 mm (Pads verpresst) bis 61 mm je Finger, alle Teilepaare geprüft → keine Überschneidung. Bei 61 mm je Finger liegt der Außenlenker flächig am Gehäuse an (**Endanschlag AUF**). Bis dorthin trägt die Spindelmutter voll. Bericht: `Bilder/pruefbericht_kollision.json`.
- **Spiele:** Führungen 0,2–0,25 mm, Schlitten ↔ Lenker ≥ 2,3 mm, Mutterflansch ↔ Stellring ≥ 2,3 mm, Hebel ↔ Spindel ≥ 3 mm.
- **Festigkeit (Handrechnung):** Lochleibung in den Lenkern ≤ 2,6 MPa (Griff an der Fingerspitze), Lenker-Knicklast > 8 kN, Lager 608 statisch 1,37 kN ≫ 0,2 kN Axialkraft.
- **Druckbarkeit:** Alle Teile ohne Stützmaterial druckbar (nur kurze Brücken, max. ca. 22 mm).

## Kaufteile
| Anz. | Teil |
|---|---|
| 1 | NEMA17 Pancake 42×42×20–25 mm, Welle Ø5 ≥ 20 mm (z. B. 17HS08-1004S) |
| 1 | Kupplung flexibel 5 → 8 mm, Ø19 × 25 |
| 1 | Trapezspindel **Tr8x2** (Steigung 2 mm, eingängig), Länge 72–75 mm (**nicht länger**, sonst stößt der Hebel in Endlage zu an) |
| 1 | T8-Messing-Flanschmutter, passend zu Steigung 2 mm |
| 1 | Kugellager 608ZZ (8×22×7) |
| 2 | Stellring 8 mm (Ø16 × 8, DIN 705) |
| 8 | M4×45 ISO 4762 (4 Gestellgelenke + 4 Zuganker) |
| 4 | M4×30 ISO 4762 (Fingergelenke) |
| 8 + 16 | M4-Stoppmutter DIN 985 + Scheibe M4 |
| 4 | Gewindeeinsatz M4 (Einschmelz, Bohrung Ø5,6) im Grundkörper |
| 4 | Zylinderstift Ø4 × 24 (ISO 8734) – Koppelgelenke |
| 4 + 4 | M3×6 (Motor), M3×10 (Flanschmutter, in Ø2,6 eingedreht) |
| opt. | 4 × Gewindeeinsatz M5 (Deckplatte, Platzhalter 30×30), Kabelverschraubung M12 |

## Druckteile (`Druckteile_STL/` und `_STEP/`, bereits druckfertig orientiert)
01 Grundkörper 1× · 02 Motorplatte 1× · 03 Motorhaube 1× · 04 Mutternschlitten 1× · 05 Lenker innen (Winkelhebel) 2× · 06 Lenker außen 2× · 07 Koppel-Lasche 4× · 08 Finger 2× (gleiches Teil links/rechts) · 09 Greifpad 2× in **TPU 95A**

PETG (oder PLA+/ASA), 0,2 mm Schichthöhe, 4 Wände, 5 Boden-/Deckschichten. Infill: Lenker/Koppeln 60–100 %, Finger/Schlitten 40 %, Gehäuse 25 %. Finger mit Brim drucken.
Toleranzen: M4-Bohrungen Ø4,3 · Stift-Presssitz Ø3,9 · Lagersitz Ø22,15 · Mutternbund Ø10,4. Bohrungen bei Bedarf aufbohren. Vorher einen Probedruck des Lagersitzes machen.

## Montage (Kurzfassung)
1. M4-Einsätze in den Grundkörper (oben) einschmelzen. Pads von oben in die Schwalbenschwanznut der Finger schieben.
2. 608 von oben in den Sitz drücken, Spindel von oben durchstecken, unteren Stellring **von unten** aufsetzen (Madenschraube durch die Ø6-Öffnung vorn), oberen Stellring von oben (durch das Langloch vorn).
3. Antriebsgruppe auf dem Tisch: Flanschmutter auf den Schlitten (Flansch oben, 4 × M3). Die Stifte in die Koppeln einpressen: Koppel – Schlitten-Lasche – Koppel und Koppel – Hebelende – Koppel.
4. Gruppe von unten einführen (Rippen in die Nuten), Spindel von oben drehen, bis die Mutter greift. Innere Lenker mit M4×45 an A_innen verschrauben, dann die äußeren Lenker an A_aussen.
5. Finger mit M4×30 an die Lenker. **Stoppmuttern nur so weit anziehen, dass das Gelenk spielfrei, aber leichtgängig ist.**
6. Kupplung auf die Motorwelle, Motor mit 4 × M3×6 an die Motorplatte. Die Platte aufsetzen, dabei gleitet die Kupplung über die Spindel. Untere Kupplungsschrauben durch das Langloch anziehen. Haube aufsetzen, 4 Zuganker M4×45. Spindel fetten.

## Ansteuerung
TMC2209 (24 V, 1/16, ca. 0,7–0,9 A bei 17HS08). Referenzfahrt gegen den **Anschlag AUF** (StallGuard oder niedriger Strom). Von dort 0,56 U Richtung zu = 115 mm offen. Weitere 8,58 U = ganz zu. Die Greifkraft stellst du über den Motorstrom ein.

## Hinweise
- Die Fingerspitze hebt sich beim Öffnen um 14 mm (Kreisbogen des Parallelogramms), typisch für diese Bauart.
- Mehr Kraft: Pancake 25 mm (~0,2 Nm, ca. +40 %) oder Spindel Tr8x1 (doppelte Kraft, ~170 U/min nötig).
- `Skripte/greifer_modell.py` ist das parametrische CadQuery-Modell (Lenkerlänge, Drehpunkte, Hebel …). `export.py` erzeugt alle Dateien neu, `check.py` wiederholt die Kollisionsprüfung.
