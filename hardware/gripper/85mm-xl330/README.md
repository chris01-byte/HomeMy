# Robotergreifer 85 mm – kleiner Zwei-Finger-Parallelgreifer mit DYNAMIXEL XL330-M077-T

**Hauptdatei für Fusion:** `Greifer85_Baugruppe_halb_offen.step` (Varianten: `_geschlossen`, `_offen_85mm`).
Ursprung = Greiferachse in der oberen Montagefläche, +Z nach oben, Greifer hängt nach −Z, X = Öffnungsrichtung.
Jedes Teil ist eine eigene Komponente (50 Körper inkl. Kaufteile). Das Servo-Modell stammt aus deiner STEP.

![Schnitt halb offen](Bilder/schnitt_halb.png)

## Eckdaten
| | 85-mm-Greifer | zum Vergleich: 115-mm-Greifer |
|---|---|---|
| Öffnung zwischen den Pads | 0 – 85 mm, Finger bleiben parallel | 0 – 115 mm |
| Gehäuse (Breite × Tiefe) | 82 × 30 mm | 108 × 52 mm |
| Höhe geschlossen / offen | 200 / 191 mm | 275 mm |
| Breite bei voller Öffnung | 139 mm | 186 mm |
| Masse (geschätzt) | ca. 0,27 kg | ca. 0,6 kg |
| Finger | 48 mm unter dem unteren Gelenk, Pad 36 × 17 mm (TPU) | 65 mm, Pad 48 × 22 mm |
| Gelenke | M3 + Stoppmutter, Stifte Ø3 | M4, Stifte Ø4 |
| Mutterhub | 12,7 mm = 6,33 Servo-Umdrehungen | 17,2 mm |
| Zeit 5 / 6,5 / 8 s | 76 / 58 / 48 U/min (Servo-Leerlauf: 383 U/min) | |
| Greifkraft je Finger | 27–30 N bei 1,0 A Strombegrenzung, 40–44 N bei vollem Strom | |
| Selbsthemmung | ja (Tr8x2) → hält ohne Strom | ja |

Antrieb: XL330 (Horn nach unten) → Mitnehmer → oberer Stellring → Tr8x2 → Mutternschlitten → Koppeln → Winkelhebel am inneren Lenker.

## Was ich aus deiner STEP übernommen und was ich geändert habe
- **Übernommen:** das Servo-Außenmodell (Gehäuse 34 × 20 × 23 mm, Horn Ø16 mit 4 Löchern auf Teilkreis 12 mm), der Servo direkt über der Spindel ohne Wellenkupplung, das Lager 608ZZ, Tr8x2 und die T8-Flanschmutter.
- **Servo gedreht:** In deiner STEP zeigt das Horn (Abtrieb) nach oben, also von der Spindel weg. Unten liegt nur die frei drehende Gegenlagerscheibe, die kein Drehmoment überträgt. Im neuen Modell zeigt das Horn zur Spindel.
- **Mitnehmer neu:** Ein Druckteil wird mit 4 × M2 am Horn verschraubt und greift mit einem Schlitz den Gewindestift des oberen Stellrings. In Längsrichtung ist die Verbindung frei, der Servo bekommt also keine Axialkraft.
- **Unterer Stellring wieder drin:** Du hattest ihn gelöscht. Ohne ihn würde die Spindel beim Auffahren gegen den Anschlag direkt in den Servo drücken. Er kostet 8,5 mm Bauhöhe.
- **Servo befestigt:** Servoplatte und Servohaube mit 4 Zugankern M3. In deiner STEP lag der Servo lose in einer runden Tasche.
- **Nicht übernommen:** das um 7 mm längere linke Greifpad (beide Pads sind gleich) und der 3 mm dünne obere Stellring (Normteil ist 8 mm).

## Funktionsprüfung (durchgeführt)
- **Kinematik:** Übersetzung Mutterweg/Fingerweg 0,29–0,31, Übertragungswinkel Koppel–Hebel ≥ 57°, Koppel max. 13° schräg → kein Totpunkt. Diagramme: `Bilder/auslegung_diagramme.png`, Werte: `Bilder/auslegung.json`.
- **Kollision 3D:** 18 Stellungen von −2,5 mm (Pads verpresst) bis 45,5 mm je Finger, alle Teilepaare geprüft → keine Überschneidung. Bei 45,5 mm je Finger liegt der Außenlenker am Gehäuse an (**Endanschlag AUF**, 0,48 Umdrehungen hinter 85 mm). Bericht: `Bilder/pruefbericht_kollision.json`.
- **Spiele:** Führungen 0,2–0,25 mm, Hebel ↔ Spindelende 1,5 mm, Mutterflansch ↔ unterer Stellring 1,7 mm, Schlitten ↔ Lenker 2,0 mm.
- **Servo:** Bei 5 s Fahrzeit stehen 0,168 Nm zur Verfügung, bei 8 s 0,186 Nm (Stillstand 0,215 Nm).
- **Festigkeit (Handrechnung):** Lochleibung in den Lenkern 5,2 MPa bei 1,0 A und Griff an der Fingerspitze, 7,6 MPa bei vollem Strom.
- **Druckbarkeit:** Alle Teile ohne Stützmaterial druckbar. Größte Brücke: der Steg unter dem Lager (22 mm, als gerade Brücken in drei Stufen ausgelegt) und die Steckerfenster der Haube (15 mm).

**Nicht geprüft:** Die Servomaße und Lochbilder stammen aus dem Modell in deiner STEP, nicht aus der ROBOTIS-Zeichnung. Miss Horn-Lochkreis (12 mm) und Gehäuse (34 × 20 × 23 mm) vor dem Druck am echten Servo nach.

## Kaufteile
| Anz. | Teil |
|---|---|
| 1 | DYNAMIXEL XL330-M077-T (Schrauben M2×6 und M2×8 liegen bei) |
| 1 | Trapezspindel **Tr8x2** (Steigung 2 mm, eingängig), Länge **56 mm** |
| 1 | T8-Messing-Flanschmutter, passend zu Steigung 2 mm |
| 1 | Kugellager 608ZZ (8×22×7) |
| 2 | Stellring 8 mm (Ø16 × 8, DIN 705) |
| 1 | Gewindestift **M4×6** für den oberen Stellring (steht 2 mm über und treibt den Mitnehmer) |
| 4 | M3×30 ISO 4762 (Gestellgelenke) |
| 4 | M3×20 ISO 4762 (Fingergelenke) |
| 4 | M3×35 ISO 4762 (Zuganker Haube) |
| 8 + 16 | M3-Stoppmutter DIN 985 + Scheibe M3 |
| 4 | Gewindeeinsatz M3 (Einschmelz, Bohrung Ø4,0 × 7) im Grundkörper |
| 4 | Zylinderstift Ø3 × 20 (ISO 8734) – Koppelgelenke |
| 4 | M3×10 (Flanschmutter, in Ø2,6 eingedreht) |

## Druckteile (`Druckteile_STL/` und `_STEP/`, bereits druckfertig orientiert)
01 Grundkörper 1× · 02 Servoplatte 1× · 03 Servohaube 1× · 04 Mutternschlitten 1× · 05 Lenker innen (Winkelhebel) 2× · 06 Lenker außen 2× · 07 Koppel-Lasche 4× · 08 Finger 2× (gleiches Teil links/rechts) · 09 Greifpad 2× in **TPU 95A** · 10 Mitnehmer 1×

PETG (oder PLA+/ASA), 0,2 mm Schichthöhe, 4 Wände, 5 Boden-/Deckschichten. Infill: Lenker/Koppeln/Mitnehmer 100 %, Finger/Schlitten 40 %, Gehäuse 25 %. Finger mit Brim drucken.
Toleranzen: M3-Bohrungen Ø3,3 · Stift-Presssitz Ø2,9 · Lagersitz Ø22,15 · Mutternbund Ø10,4 · Mitnehmer-Bohrung Ø16,3. Vorher einen Probedruck des Lagersitzes machen.

## Montage (Kurzfassung)
1. M3-Einsätze oben in den Grundkörper einschmelzen. Pads von oben in die Schwalbenschwanznut der Finger schieben.
2. 608 von oben in den Sitz drücken. Den oberen Stellring bündig auf das Spindelende setzen und mit dem **M4×6**-Gewindestift klemmen. Spindel von oben durch das Lager stecken.
3. Unteren Stellring **von unten** aufschieben, bis er mit etwa 0,2 mm Luft unter dem Steg sitzt, und durch die Ø5-Öffnung vorn klemmen.
4. Antriebsgruppe auf dem Tisch: Flanschmutter auf den Schlitten (Flansch oben, 4 × M3×10). Stifte in die Koppeln einpressen: Koppel – Schlitten-Lasche – Koppel und Koppel – Hebelende – Koppel.
5. Gruppe von unten einführen, Spindel drehen, bis die Mutter greift. Innere Lenker mit M3×30 an A_innen verschrauben, dann die äußeren Lenker an A_außen. Finger mit M3×20 an die Lenker. **Stoppmuttern nur so weit anziehen, dass das Gelenk spielfrei, aber leichtgängig ist.**
6. Mitnehmer mit 4 × M2×6 ans Servohorn schrauben. Servo mit 4 × M2×8 von unten auf die Servoplatte schrauben (Horn ragt durch die Mittelbohrung).
7. Servo mit Platte aufsetzen. Dabei muss der Gewindestift in den Schlitz des Mitnehmers rutschen (durch den Schlitz vorn im Gehäuse sichtbar). Haube aufsetzen, 4 Zuganker M3×35. Spindel fetten.

## Ansteuerung
5 V mit mindestens 2 A, TTL-Bus (U2D2 oder OpenRB-150). Betriebsart „Extended Position“ oder „Current-based Position“, Strombegrenzung 1,0 A.
Referenzfahrt: mit 200–300 mA auffahren, bis der Servo am **Anschlag AUF** stehen bleibt. Von dort 0,48 Umdrehungen Richtung zu = 85 mm offen, weitere 6,33 Umdrehungen = ganz zu (25 921 Encoder-Pulse). Nach dem Greifen kannst du das Drehmoment abschalten, die Spindel hält.

## Hinweise
- Die Fingerspitze hebt sich beim Öffnen um 10,5 mm (Kreisbogen des Parallelogramms).
- Der Servo liegt außermittig (Abtriebsachse 9,5 mm vom Gehäuseende), deshalb ragt das Kopfteil rechts weiter heraus (x = −17,5 … +32,5 mm).
- Die 4 Bohrungen Ø2,5 oben in der Haube (20 × 25,2 mm um die Greiferachse) sind Platzhalter für deinen Roboterflansch.
- Die Stecker des Servos sind durch die Fenster in der Haube vorn und hinten erreichbar.
- Für Innengreifen (Finger drücken nach außen) ist der Greifer nicht ausgelegt: Die Gegenrichtung läuft nur auf einer Gleitfläche.
- `Skripte/greifer_modell.py` ist das parametrische CadQuery-Modell. `export.py` erzeugt alle Dateien neu, `check.py` wiederholt die Kollisionsprüfung, `analyse.py` die Diagramme.

## Weitere Unterlagen (Fertigung der Spindel)
- `Fertigung_Spindel_Tr8x2_Weiler_LZ280S.pdf`: Fertigung der Tr8x2-Spindel auf der Weiler LZ 280 S mit Wendeplatte GARANT 16 ER 2.0 TR: Wechselräder, Hebel, Drehzahl, Ablauf mit Schlossmutter, Zustellung. Erzeugt mit `Skripte/fertigung_spindel_pdf.py`.
- `Bilder/weiler_hebel_spindelstock.jpg`, `Bilder/weiler_hebel_schlossplatte.jpg`: beschriftete Hebel an der Maschine (`Skripte/weiler_hebel_bilder.py`).
- `lager_blocker_beschriftet.png`: Lager 608ZZ und Stellringe an der Spindel.
- **Erfahrung aus dem ersten Versuch:** Ohne Abstützung ist die Spindel beim Gewindeschneiden am Freistich Ø5,2 abgeschert. Für die neue Spindel 20 mm Zugabe am freien Ende (Ø7,9 wie das Gewinde) stehen lassen, zentrieren (A1,6) und mit der mitlaufenden Spitze abstützen; Zugabe danach abstechen.
- `varianten/Tr10x2_verworfen/`: durchgerechnete Alternative mit Tr10x2 und seitlich eingeschobener Sechskantmutter. Nicht weiterverfolgt, der Greifer bleibt bei Tr8x2.

