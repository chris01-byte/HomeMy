# Arbeitsprotokoll Rev A3

Auftrag: [`AENDERUNGSLISTE_A3.md`](../reviews/2026-12-06-stand-simulation-kosten/AENDERUNGSLISTE_A3.md). Freigabe zum Zeichnen: Eigentümer, 2026-12-07.

Jeder Schritt nennt: was geändert wurde, das Prüfergebnis und was offen bleibt. Eine fehlende oder abgebrochene Prüfung gilt als nicht bestanden.

## Schritt 0 – Arbeitsordner (2026-12-07)

- `kicad/` ist eine unveränderte Kopie von `../rev-a2-layout-280x260/kicad/`.
- Prüfung mit `werkzeuge/a3_pruefen.py`: ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `2742638d03b884b8b6ac7bf7064ef98b2bd6c5a95377b7617b72999eb2e83bc2` (gleich A2).
- Laden und Speichern der Leiterplatte mit `pcbnew` ändert die Datei nicht (byte-gleich).

## Schritt 1 – Schaltplan (Pakete P1 und P3, ergänzt um die Vorprüfung)

Werkzeug: `werkzeuge/a3_schritt1_schaltplan.py` (Listen `WERTE`, `NUR_MPN`, `NEU`, `UMHAENGEN`, `ANSCHLIESSEN` sind die maßgebliche Aufstellung).

- 24 Werte und 13 Bestellnummern an vorhandenen Bauteilen geändert, 52 neue Bauteile auf dem neuen Blatt `10_a3_ergaenzungen` (Seite 17), 21 Pins umgehängt, 5 bisher freie Pins angeschlossen, Footprint von C10 getauscht.
- Stand im Schriftfeld aller Blätter: Rev. A3, 2026-12-07.
- Neue ERC-Quelle `#PWR010` am Netz `MOTION_VS`: Der Versorgungspin von U2 hängt jetzt hinter 100 Ω (R418). Das ist dieselbe Kennzeichnung, die A2 für neun andere Netze verwendet; keine Regel wurde abgeschwächt.
- Eigene Footprints: `PMU_RevA:C_Rect_L31.5mm_W13mm_P27.5mm_P15mm` (C10, zwei Raster) und `PMU_RevA:D_SOD-123FL_onsemi` (D411–D414, Lötflächen nach onsemi). Standard-Footprints der neuen Bauteile liegen als Kopie in `kicad/libraries/`.
- Prüfung: ERC 0 Meldungen (alle Schweregrade). Netzlistenvergleich gegen A2: 421 → 473 Bauteile, 257 → 274 Netze, nur die beabsichtigten Unterschiede.
- Die Leiterplatte ist in diesem Schritt noch unverändert und passt bis zum Abschluss von Schritt 2 nicht zum Schaltplan.

## Schritt 2 – Leiterplatte auf den Stand des Schaltplans gebracht (2026-12-11)

Werkzeuge: `werkzeuge/a3_schritt2_bauteile.py` (Ablauf und alle Lagen stehen im Skript; es wird auf den A2-Stand der Leiterplatte angewandt, Laufzeit etwa 3 Minuten) und `werkzeuge/a3_layout_lib.py` (Platzsuche, Bahnsuche mit exakter Abstandsprüfung, Netztrennung).

Was geändert wurde:

- 23 Werte an vorhandenen Bauteilen nachgezogen (u. a. C10, Q7–Q10, R22, R43/R53, R46/R56, R64, U17); kein vorhandenes Bauteil wurde verschoben.
- 52 neue Bauteile aus Schritt 1 gesetzt und angeschlossen, dazu sechs Befestigungslöcher H5–H10. 425 → 483 Footprints, 3711 → 4631 Bahnstücke, 1807 → 1917 Vias, 77 → 92 Flächen. 94 alte Bahnstücke/Vias entfielen (umgehängte Pins, aufgetrennte Netze).
- Sieben Netze an der im Schaltplan vorgesehenen Stelle aufgetrennt und der abgetrennte Teil umbenannt: `MAIN_FAULT_ESP_N`, `MOTION_FLT_ESP_N`, `MOTION_TEMP_FLT_ESP_N`, `CHOP_FAULT_ESP_N` (Schutzwiderstände R410–R413 vor dem ESP32), `MOTION_LATCH_UV_IN` (R416), `MAIN_EN` (R417), `CHOP_NTC_CMP` (R421). Zusätzlich `CHOP_TEMP_CONNECTOR` (R414) und `MOTION_VS` (R418, durchgeschleifte Leitung an U2.20/C8.1 auf In2 neu gelegt).
- Lochlagen: H5 (22 | 81), H6 (140 | 12), H7 (252 | 66), H8 (140 | 100,8), H9 (217,8 | 186), H10 (21 | 178). H10 weicht von der vorgesehenen Lage N6 (26,8 | 205,8) ab: Dort hätte das Loch das Bauteil R201 getroffen und den 8 mm breiten 5-V-Kanal auf In1 durchtrennt. H9 engt die 3,3-V-Fläche auf In2 örtlich auf 1,8 bis 4,2 mm ein (hingenommen). Die neuen Löcher haben 1,5 mm kupferfreien Rand; an H1–H4 fehlt er noch (Schritt 3, an H3 liegt eine CAN-Leitung 0,93 mm neben dem Loch).
- 15 neue kleine Kupferflächen auf F (Namen `A3/<Bauteil>_<Pad>_<Netz>`), jeweils mit Vias 0,8/0,4 mm in die zugehörige Lage: Masse- und Kathodenanschlüsse von D404–D406, C406, C408–C410, R415, die Massedioden D411–D414 am Sternpunkt und D415. Leistungs- und Schutzanschlüsse hängen damit nicht an dünnen Bahnen. *Berichtigt am 2026-12-18: Für D415 trifft das nicht zu, siehe Abschnitt „Engstellen-Regeln durchgesehen“.*
- Ausnahmegruppe `PWR_TAP_CONTROL`: 435 → 449 Mitglieder. Entfallen sind sechs Bahnstücke der bisherigen 0,2-mm-Steuerleitung von `SYS_BUS_P` zu U2.20/C8.1. Neu sind 19 Stücke (0,2 mm, ein Via 0,6/0,3 mm) im Bereich (169,9…172,7 | 89,8…95,5): dieselbe Steuerleitung, jetzt bis R418.1 geführt und um U2 herumgelegt. Begründung: Sie führt nur den Versorgungsstrom des Gate-Treibers U2 (Milliampere) und ist hinter R418 mit 100 Ω begrenzt; eine Leistungsbreite ist hier weder nötig noch zwischen den Pads möglich. Schutzdioden und Masseverbindungen sind nicht in der Gruppe.

Zwischenergebnisse, die nicht bestanden haben (und was daraus folgte):

- Erster vollständiger Lauf: DRC 34, offen 11, Parität 1. Ursachen einzeln behoben (Via-Abstände durch Rasterrundung → exakte Prüfung; falsch geteilte Netze → Trennstelle mit Gegenprobe; Bahnen in der Sperrfläche der ESP32-Antenne → Sperrflächen der Footprints werden beachtet; überlappende Flächen → eigene Priorität je Fläche; H10 → verlegt).
- Zweiter Lauf: DRC 14, offen 3. Ursachen: Stege unter 1 mm zwischen Via-Freistellungen und an Flächenecken → Regeln für Via-Lagen (Mittenabstand 1,3–1,4 mm oder mindestens 2,6 mm, Abstand zu fremdem Kupfer auf B 1,75 mm).
- Dritter Lauf auf dem echten Projekt: DRC 2 (`connection_width` neben C22.2). Ursache: Die Kathode der Klemmdiode D405 hing an einer 14 mm langen, 0,6 mm breiten Bahn zu einem Widerstandspad. Jetzt haben D405 und D406 an beiden Anschlüssen eine kleine Fläche mit je zwei Vias 0,8/0,4 mm direkt in die Zuleitung des eFuse-Ausgangs (PC: In1, Logik: B) und in die `BATT_N`-Lage. Der Masseanschluss von C406 wurde gleich mit von einer Stichbahn auf Fläche und Via 0,8/0,4 mm umgestellt.

Eigenheit der KiCad-Prüfung, die man kennen muss: Bei `connection_width` hängt es von der Reihenfolge der Elemente in der Datei ab, welchem Element ein Engpass zugeschrieben wird. Derselbe Kupferstand (D405 an der dünnen Bahn) ergab deshalb in einer Kopie 0 und im Projekt 2 Meldungen. Eine einzelne Null ist bei dieser Regel also kein sicherer Beleg. Gegenprobe für den jetzigen Stand: zwei unabhängig erzeugte Fassungen (verschiedene Elementreihenfolge) ergeben beide 0; neue Bahnknicke auf den Außenlagen im Umkreis von 1 mm um nicht ausgenommene Leistungsnetz-Elemente gibt es noch an 6 Stellen (0,2-mm-Signalbahnen `MAIN_EN`, `PC_EFUSE_FAULT_N`, Zuleitung R418), A2 hat 183 gleichartige Stellen bei DRC 0.

Bekannte Eigenheit von `pcbnew` (Python): Wird eine entfernte Bahn vom Speicher freigegeben, liefert `board.Tracks()` danach kein durchlaufbares Objekt mehr. Die Bibliothek hält entfernte Objekte deshalb bis zum Speichern fest (`Platine.rm`).

Prüfung (`werkzeuge/a3_pruefen.py --bericht 2026-12-11-schritt2-bauteile`, KiCad 10.0.8, Flächen neu gefüllt): ERC 0, DRC 0 (alle Schweregrade), offene Verbindungen 0, Parität Schaltplan/Leiterplatte 0. PCB-SHA-256 `0164bc706d2b82ef72620b437c177861835c817bbc0bb137e0c25b80b31d9468`. Bericht: `reports/2026-12-11-schritt2-bauteile.json`.

Was diese Prüfung nicht belegt: Stromtragfähigkeit, Erwärmung, Fertigbarkeit beim Bestücker und die elektrische Funktion. Sichtprüfung nur stichprobenweise (Umgebung D405, D406).

Offen nach Schritt 2 (Schritt 3): A3-30 bis A3-36 und A3-40 bis A3-42 der Änderungsliste (TVS-Anschlüsse aus der Ausnahmegruppe, Stromschienen/Brücken, Sternpunkt NT9/NT10, 42-V-Abstandsregel, Lötflächen, Randabstände, J2, Rand an H1–H4), Passermarken, Beschriftung „A.2“ → „A.3“.

Hinweise zum Stand: Zwei Anschlüsse fanden keinen direkten Weg in ihre Fläche und hängen über eine Bahn am nächsten Pad desselben Netzes (U400.2 `CHOP_GND`, R408.1 `V3V3`); D400.2 `LOGIC_GND` brauchte eine Nachbesserung über 6 mm, weil das erste Via auf einer abgeschnittenen Flächeninsel landete.

## Schritt 3a – Schutzdioden und Massebrücken (A3-30, A3-32; 2026-12-11)

Werkzeug: `werkzeuge/a3_schritt3_layout.py <kicad-ordner> tvs masse` (feste Lagen und Begründungen stehen im Skript). Die gemeinsamen Hilfsfunktionen liegen jetzt in `werkzeuge/a3_bauteil_hilfen.py`; Gegenprobe: Schritt 2 erzeugt damit aus dem A2-Stand dieselben Bahnen, Bauteillagen und Flächen wie der committete Stand.

A3-30 (GP-01), Überspannungsdioden:

- D1 (Eingang) um 180° gedreht, damit Pad 1 zur Eingangsfläche zeigt. Pad 1 (`BATT_FUSED_P`): Kupferfläche 7,1 mm breit, 6 mm lang, direkt in die Eingangsfläche. Vorher: 0,2 mm auf F, Via 0,6, 14 mm mit 0,2 mm auf In1, Via 0,6. Pad 2 (`BATT_N`): Fläche mit vier Vias 0,8/0,4 mm in die `BATT_N`-Lage.
- D2 (Systembus): Pad 2 (`BATT_N`) mit Fläche und vier Vias 0,8/0,4 mm; Pad 1 lag schon in der `SYS_BUS_P`-Fläche.
- D60, D61 (Chopper): Pad 2 (`CHOPPER_N`) mit Fläche und je vier Vias 0,8/0,4 mm in die Rückleiterfläche auf B.
- Die `BATT_N`-Flächen von D1 und D2 reichen 0,3 mm über den Gehäuseumriss hinaus. Dadurch hält die +42-V-Fläche daneben jetzt 0,5 mm Abstand zum Gehäuse (vorher 0,01 bis 0,03 mm; laut Herstellerzeichnung liegen dort Stege des Masseanschlusses frei).
- 13 Stichbahnen und Vias dieser Dioden sind entfernt und damit aus `PWR_TAP_CONTROL` heraus: 449 → 436 Mitglieder. Vier Vias 0,6 mm bleiben, weil an ihnen dünne Bezugsleitungen auf Innenlagen hängen (kein Diodenstrom mehr).

A3-32 (GP-02), Netzbrücken:

- Neuer Footprint `PMU_RevA:NetTie_Logic_2_W2`: zwei Flächen 2 × 2 mm, durchgehende Brücke 4 × 2 mm (vorher 2 × 1 mm). Schaltplan und Symbolbibliothek nennen den neuen Footprint.
- NT9 (`LOGIC_GND`–`BATT_N`): 0,5 mm nach rechts gesetzt. Logikseite über eine Fläche mit vier Vias 0,8/0,4 mm nach In1 (drei neue, dazu das Via der Massediode D411 in derselben Fläche); vorher 1,3 mm Bahn 0,2 mm und ein Via 0,6. `BATT_N`-Seite über eine Fläche nach oben und rechts in die `BATT_N`-Fläche.
- NT10 (`CHOP_GND`–`CHOPPER_N`): gedreht und 1,2 mm nach unten gesetzt. Referenzseite mit vier Vias 0,8/0,4 mm nach In1; `CHOPPER_N`-Seite liegt in der Fläche mit ihren zwölf vorhandenen Vias.

Erkenntnis für weitere Arbeiten: Die `BATT_N`-Fläche auf B stellt Vias mit 0,5 mm frei (nicht 0,2 mm). Vias anderer Netze brauchen dort entweder 1,35 mm Mittenabstand (Freistellungen verschmelzen) oder mindestens 2,8 mm; die Suchregel aus Schritt 2 (2,6 mm) reicht an dieser Stelle nicht, deshalb sind die Lagen an NT9 fest gewählt.

Prüfung (`a3_pruefen.py --bericht 2026-12-11-schritt3a-schutzdioden-massebruecken`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `544ddd7b3cd0857bef759f0677c9069e2c10b2bb2eba2921409ed8b49ada61a1`. Zwischenstand der Probe davor: ERC 2 (Symbolbibliothek nannte noch den alten Footprint), DRC 3, offen 2 (D61 ohne Via-Lage, Flächen an NT9 von einem fremden Via zerschnitten) – behoben wie oben.

Nicht belegt: Stoßstromfestigkeit der Anschlüsse rechnerisch (nur Geometrie: Breite und Via-Zahl), Lötbarkeit der gedrehten D1.

## Schritt 3b – Mechanik und Kennzeichnung (A3-35, A3-40, A3-41, Teile von A3-34; 2026-12-11)

Werkzeug: `werkzeuge/a3_schritt3_layout.py <kicad-ordner> mechanik`.

- A3-40 (GP-10): J2 um 180° gedreht. Das Lochbild der Klemme ist punktsymmetrisch und alle acht Stifte liegen an `BATT_N`; Kupfer und Bohrungen bleiben deckungsgleich (im Skript geprüft). Im Bestückungsdruck stehen links neben J1 ein 5 mm großes Plus mit „BATT +“ und neben J2 ein Minus mit „BATT -“. Nicht umgesetzt: ein Aufdruck der Kabelschuh-Richtung (die gewünschte Richtung ist nicht festgelegt) und eine mechanische Kodierung; das bleibt Sache der externen Stückliste (unterschiedliche Bolzen, Kappen).
- A3-41 (GP-13): Auch H1–H4 haben jetzt 1,5 mm kupferfreien Rand auf allen Lagen. Dafür wurde `CAN_RX` auf In2 an H3 auf 9,7 mm Länge um 0,67 mm versetzt (vorher 0,93 mm neben der Lochwand). Die Lochzeichnung für die Halterung fehlt noch.
- A3-35 (GP-13): Alle `MOTION_BUS_P`-Flächen enden jetzt bei x = 278 (2 mm vom rechten Rand, vorher 1 mm): 14 Ecken an sieben Flächen auf F, B und In2. Jenseits von x = 278 liegt kein Kupfer mehr.
- D63: eigener Footprint `PMU_RevA:TO-220-2_Vertical_D1.3` mit Bohrung 1,3 mm (vorher 1,1 mm) und Lötauge 2,2 mm; Schaltplan und Symbolbibliothek nachgezogen.
- Bestückungsdruck „PMU A.3 280x260 DRAFT - NOT RELEASED“; Schriftfeld der Leiterplatte: Rev A.3, 2026-12-11, weiterhin „WIP / NOT RELEASED“.
- Drei Passermarken FID1–FID3 (1 mm, Lötstoppöffnung 2 mm, 0,6 mm Kupfer frei) bei (6 | 22), (274 | 22), (6 | 251,9); nur auf der Leiterplatte, nicht im Schaltplan und nicht in der Stückliste.

Prüfung (`a3_pruefen.py --bericht 2026-12-11-schritt3b-mechanik`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `53bf4b81322033d7d2ef2c48f79cfcb243a8f6a49cd1aafbf06ad6803b33778e`. Bericht: `reports/2026-12-11-schritt3b-mechanik.json`.

## Schritt 3c – Schienen-Schraubstellen und Rückleiter (A3-31; 2026-12-11)

Werkzeug: `werkzeuge/a3_schritt3_layout.py <kicad-ordner> schienen`.

- BC1–BC15 (Schraubkontakte der Schienen BB1–BB7, je eine durchkontaktierte Bohrung 3,2 mm) sind aus Schaltplan und Leiterplatte entfernt. Die Symbolbibliothek behält die Symbole (Rückfallweg Variante B aus E1).
- Sternbrücken NT1–NT8: neuer Footprint `PMU_RevA:NetTie_Power_2_Via`. Flächen 10 × 10 mm auf allen vier Lagen und die Brücke 20 × 10 mm auf F bleiben. Statt der Schraubbohrung 3,2 mm hat jede Fläche neun Bohrungen 0,4 mm als Lagenverbindung (Hülsenquerschnitt zusammen etwa 0,28 mm², vorher 0,25 mm²). Die Flächen sind jetzt mit Lötstopplack bedeckt; es wird nichts mehr verschraubt.
- NT1 und NT2 (Arm-Sternpunkte) sitzen jetzt am oberen Rand des Rückleiterbands: NT1 bei (214 | 114), NT2 bei (252,8 | 114), Arm-Anschluss oben, `BATT_N` unten. Vorher lagen beide bei y = 138, und die Arm-Korridore zerschnitten `BATT_N` auf F und B von y = 104 bis 143 (GP-11). Die Flächen `A2/ARM_LEFT` und `A2/ARM_RIGHT` enden jetzt bei y = 114.
- `ARM_R_N`: Streifen von 6,0 auf 10,6 mm verbreitert (x 247,5…258,1). Die geforderten 12 mm passen nicht zwischen `ARM_L_N` (bis x = 247) und `DRIVE_N` (ab x = 258,6); dafür ist der Streifen nur noch 15 mm lang statt 32 mm.
- 33 neue `BATT_N`-Vias 0,8/0,4 mm im frei gewordenen Band (Raster 4 mm). `BATT_N`-Vias mit Bohrung ab 0,4 mm: 154 → 187.

Gemessene Kupferbreiten von `BATT_N` (Schnitt in y-Richtung, y = 100…156, Flächen und Pads):

| Schnitt | Lage | vorher | jetzt |
|---|---|---|---|
| x = 208 (alter Korridor `ARM_L_N`) | F / B / In2 | 0 / 10,5 / 32,7 mm | 28,5 / 39,5 / 43,5 mm |
| x = 245 (alter Bereich `ARM_R_N`) | F / B / In2 | 6,0 / 16,5 / 32,7 mm | 29,5 / 40,5 / 43,5 mm |

Nachrechnung nur für die geänderten Abschnitte (ρ = 1,72 · 10⁻⁸ Ωm, 20 °C, 70 µm außen, 35 µm innen):

- `BATT_N` bei x = 207–219, 12 mm lang: vorher 0,110 mΩ (0,27 W bei 50 A, im Mittel 27 A/mm²), jetzt 0,035 mΩ (0,09 W, 8 A/mm²).
- `ARM_R_N`-Streifen: vorher 6,0 mm × 2 Lagen × 32 mm = 0,66 mΩ (0,41 W bei 25 A, 30 A/mm², IPC-2221 etwa 7 K je Lage). Jetzt 10,6 mm × 2 Lagen × 15 mm = 0,17 mΩ (0,11 W, 17 A/mm², etwa 3 K je Lage).
- `ARM_L_N`: Korridor 24 mm kürzer, etwa 0,25 mΩ weniger (0,15 W bei 25 A).
- Die Gesamtzahl „6,3 W bei 50 A“ aus der Gegenprüfung ist nicht neu berechnet (Flächenstrom-Rechnung der ganzen Platine steht aus, A3-51).

Bewusst nicht geändert:

- L-03 (`BATT_N` auf F bei x 112,3–117,6 durch die eFuse-Zuleitung unterbrochen): An dieser Stelle hat `BATT_N` 50,0 mm auf B und 42,1 mm auf In2. Das ist kein Engpass (bei x = 125 sind es F 34,7 / B 27,5 / In2 31,9 mm).
- Vias an den Shunts und FET-Fahnen (zweiter Teil von A3-31) sind noch nicht ergänzt.
- Die Unterlagen zu den Schienen (`busbar-pcb-interface.json`, `MECHANICAL_BUILD.md`, externe Stückliste) sind noch nicht nachgezogen.

Prüfung (`a3_pruefen.py --bericht 2026-12-11-schritt3c-schienen-rueckleiter`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `cb8b3a19dd0aeda85dbdeedb1d72a0366bde318e65d6711c4200245af46b8c7c`. Gegenprobe wegen der reihenfolgeabhängigen Engstellenprüfung: Eine zweite, unabhängig erzeugte Kopie ergab dieselben Nullen. Sichtprüfung des Bereichs (196…262 | 84…146) auf F und B. 486 → 471 Footprints (15 Kontakte weg), 1936 → 1959 Vias.

Nicht belegt: Erwärmung im Betrieb, Stromaufteilung zwischen den Lagen, Verhalten bei Stoßstrom.

## Schritt 3d – Bestückmerkmale, I²C-Randabstand, Regeldatei (A3-34 in Teilen, L-04 in Teilen, L-05; 2026-12-11)

Werkzeug: `werkzeuge/a3_schritt3_layout.py <kicad-ordner> bestueckung`.

- Padabstand 0,15 → 0,20 mm (GP-12): Die schmale Seite der Anschlusspads ist 0,05 mm kleiner, auf der Leiterplatte und in den Footprint-Dateien unter `kicad/libraries/`. U11 (MSOP-10, 1,5 × 0,30 mm), U18, U19, U23, U24, U27, U55 (VSSOP-8, 1,25 × 0,30 mm), U16 (TSOT-23-8, 1,325 × 0,45 mm), U30 (VSSOP-8 mit Kühlfläche, 1,45 × 0,45 mm). Nachgemessen: kleinster Padabstand in jedem dieser Bauteile 0,20 mm. Die Footprints tragen weiter die Namen der KiCad-Standardbibliothek, weichen jetzt aber von ihr ab; sie werden nur von diesen Bauteilen benutzt.
- U3/U4 (eFuse an 42 V): Anschlusspads von 0,825 auf 0,75 mm gekürzt, Außenkante unverändert. Abstand Pad zur Massefläche in der Mitte 0,20 → 0,275 mm.
- Regeldatei (L-04): Alle 47 Ausnahmeregeln „Reviewed fine-pitch land pattern“ (Padabstand 0,15 mm innerhalb eines Bauteils) sind gelöscht; 111 → 64 Regeln. Die Prüfung läuft ohne sie mit 0 Meldungen. Die 49 Regeln „Bias/reference pad neck“ sind unverändert: Ihre Wirkung hängt an der reihenfolgeabhängigen Engstellenprüfung und lässt sich nicht mit einem einzelnen Lauf sicher beurteilen.
- `V3V3` an U51: Die Verbindung von Pad 3 nach Pad 5 lief bei y = 240,43 unter der Gehäusekante. Sie läuft jetzt bei y = 240,9 außen herum (0,4 mm unter der Kante).
- L-05, `I2C_SCL`: 116,7 mm auf In2 lagen 0,6 mm vor der Unterkante und außerhalb der Bezugsfläche. Jetzt bei y = 257,6 (2,4 mm vom Rand), das Via von (132,55 | 259,1) nach (134,18 | 257,6).
- L-05, `I2C_SDA`: 64,6 mm auf In1 lagen 1,0 mm vor der linken Kante, eingeklemmt zwischen Rand und der 4 mm breiten `BATT_SENSED_P`-Leitung. Auf In1 gibt es weiter innen keinen Weg. Die Leitung läuft jetzt auf In2 bei x = 7,6 bis zum vorhandenen Via bei (13,49 | 231,77); das Via am Rand ist entfallen. Kleinster Randabstand beider Leitungen (Mittellinie) 2,4 mm.
- Pin-1-Marken im Bestückungsdruck (Punkt neben Anschluss 1, außerhalb des Bauteilumrisses): D1, D2, RSH1, RSH2, Q1–Q10 (Ø 1,0 mm), U1, U2, U51 (Ø 0,5 mm). D1 hat zusätzlich ein „K“; bei D2 war dafür kein Platz. Die Referenztexte von C4 und U51 sind dafür versetzt. J1–J6 erhalten keine Marke: Alle acht Stifte einer Klemme liegen am selben Netz.

Offen aus A3-34: Pastenöffnungen (CCPAK mit sechs Fenstern, Massefläche von U1, verschlossene Vias unter U3/U4) und die Kühlfläche an U12.

Prüfung (`a3_pruefen.py --bericht 2026-12-11-schritt3d-bestueckmerkmale`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `de1714dcf3afa6d15add7ae93ac9b27a230e0d724a8ea9e24ea2b427f412fc94`. Zwischenstände der Probe: erster Lauf mit drei offenen Punkten (Marken an U1/U51 zu weit vom Anschluss 1, `I2C_SDA` ohne freien Weg auf In1), zweiter Lauf DRC 1 (neues Via deckungsgleich mit einem vorhandenen), dritter Lauf sauber; das echte Projekt ist der vierte, unabhängig erzeugte Stand.

Nicht belegt: Lage und Lesbarkeit der Marken sind nur rechnerisch geprüft (Abstand zu Pads, Vias, Umrissen und vorhandenem Druck), nicht am Bild. Die Landmuster sind nicht einzeln mit den Herstellerzeichnungen verglichen; Grundlage ist die Aussage aus GP-12, dass die Bibliothekspads 0,05 mm breiter sind als die Herstellerangaben.

## Schritt 3e – Wärmefallen an bedrahteten Lötpins (L-02; 2026-12-11)

Werkzeug: `werkzeuge/a3_schritt3_layout.py <kicad-ordner> waermefallen`.

Anlass: Stecker, Elkos, Folienkondensatoren und D63 sollen von Hand gelötet werden. Bisher saßen alle bedrahteten Pins massiv in 70-µm-Flächen, teils auf drei Lagen.

- 18 Pads haben jetzt eine Wärmefalle mit Stegen im 45°-Kreuz (Einstellung am Pad, die Flächen selbst bleiben unverändert):
  - Signal, Stege 0,5 mm, Spalt 0,3 mm: J15.2, J20.2, J21.1, J23.3.
  - Versorgung und Rückleiter, Stege 1,0 mm, Spalt 0,4 mm: C246.1, C246.2, J9.2, J10.2, J11.1, J11.2, J18.3, J8.2, C312.2, C313.2, D63.2.
  - Netze der Leistungsklassen, Stege 1,2 mm, Spalt 0,4 mm: D63.1, C3.2, C10.2.
- Gezählte Stege je Lage: J8.2 In1 4 / In2 4; J9.2 B 4; J10.2 In2 3; J11.1 In1 3; J11.2 B 4; J18.3 B 3; C246.1 In1 4; C246.2 B 4; C312.2 und C313.2 B 4; D63.1 F 3 / In2 2; D63.2 F 4; C3.2 F 4 / B 4; C10.2 B 4; J15.2 In1 4; J20.2 In1 4 / B 4; J21.1 In1 3 / B 3; J23.3 In1 2 / B 2.
- Bewusst massiv geblieben (zehn Pads): J7.1, J8.1, J12.1, C312.1, C313.1 (`MOTION_BUS_P`, liegen am Rand schmaler Flächen), J12.2, J18.1, J14.2, J22.3 (mit Wärmefalle bliebe nur ein Steg oder eine Insel; die Probe meldete dafür 13-mal `starved_thermal`) und J7.2 (`DRIVE_N`, nur zwei Stege möglich). Diese Pins brauchen beim Löten Vorwärmen der Platine und eine kräftige Lötspitze; das gehört in die Lötvorschrift.
- J1–J6 sind Einpressklemmen und werden nicht gelötet; sie bleiben massiv.
- Rechnung für den ungünstigsten Fall mit Wärmefalle (J11.1, 3 Stege 1,0 mm × 35 µm, 0,4 mm lang): 0,066 mΩ; bei 5 A sind das 1,6 mW. Die Stege sind kein thermischer Engpass, weil sie sehr kurz sind.

Prüfung (`a3_pruefen.py --bericht 2026-12-11-schritt3e-waermefallen`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `205f469b5d5fd9030a98841ba0277c95c22688b450b50f8b842f0151f9a1f3a3`. Probe davor: DRC 13 (`starved_thermal`), daraus die Liste der massiv bleibenden Pads. Die Stege sind an fünf Pads im Füllbild nachgezählt.

Nicht belegt: Lötbarkeit in der Praxis. Bei C3.2 und C10.2 zeigt das Füllbild auf In2 keine Stege mehr (C10.2 auch nicht auf F); beide Pins führen nur Wechselstromanteile und sind auf B (C3.2 auch auf F) mit vier Stegen angeschlossen.

## Stand des Layouts nach Schritt 3 und offene Punkte (2026-12-11)

Erledigt: A3-30, A3-32, A3-35, A3-40, A3-41 (ohne Lochzeichnung), A3-31 (ohne zusätzliche Vias an Shunts und FET-Fahnen), A3-34 (Padabstände, Pin-1-Marken, D63-Bohrung, `V3V3` an U51), L-01, L-02 (18 von 28 Pads), L-04 (Feinraster-Regeln), L-05.

Offen, nicht begonnen:

| Punkt | Inhalt | Warum offen |
|---|---|---|
| A3-33 | Abstandsregel 42 V mit benannten Ausnahmen; rund 22 Pads und 23 IC-Anschlüsse aufweiten | Jede Stelle braucht eine eigene Umverlegung; ohne diese Arbeit würde die neue Regel nur Meldungen erzeugen |
| A3-31 Rest | Vias an den Shunt-Kraftpads und FET-Fahnen | nicht begonnen |
| A3-34 Rest | Pastenöffnungen CCPAK (sechs Fenster), Massefläche U1, Vias unter U3/U4 verschließen, Kühlfläche U12 | Herstellerzeichnungen je Bauteil nötig |
| A3-36 | Fernfühl-Leitungen Q11 als Paar | nicht begonnen |
| A3-41 Rest | Lochzeichnung für die Halterung | nicht begonnen |
| A3-42 | Platz für Halter/Kleber an C312, C313, D63 | nicht begonnen |
| A3-43, A3-51, A3-52 | Durchbiegung, Breiten-/Stromnachweis der ganzen Platine, Fertigungsdaten und Stückliste | Nachweise, siehe Änderungsliste |
| L-04 Rest | 49 Regeln „Bias/reference pad neck“ einzeln prüfen | hängt an der reihenfolgeabhängigen Engstellenprüfung |
| Druck J1/J2 | Kabelschuh-Richtung | gewünschte Richtung ist nicht festgelegt |

Freigaben: unverändert keine (`release-status.json`).

## Nachträge ohne Änderung der Platine (2026-12-11)

- **Sichtprüfung des Bestückungsdrucks** (Bild aus dem SVG-Export, Ausschnitte um D1, RSH1, Q2, U1, U51, NT1, NT2): Die neuen Pin-1-Punkte liegen eindeutig an Pad 1, das „K" steht über der Kathode von D1, die Bezeichner sind lesbar. Kein Befund. Nicht angesehen: die übrigen Marken (D2, RSH2, Q1, Q3–Q10, U2); sie sind nur rechnerisch geprüft.
- **Kleinster Kupferabstand für die Wahl der Fertigungsklasse:** DRC auf einer Arbeitskopie mit auf 0,20 mm angehobenem Mindestabstand der Platine: 0 Meldungen. Kontrolllauf mit 0,21 mm: 232 Meldungen (`clearance`, kleinster gemeldeter Wert 0,2068 mm), die Prüfung ist also wirksam. Die Projektdateien blieben unverändert; ohne Schaltplanvergleich gelaufen.
- **Kostenschätzung** für diesen Stand mit Teilbestückung: [`../reviews/2026-12-11-kosten-a3/`](../reviews/2026-12-11-kosten-a3/README.md).
- **Bestückumfang (Entscheidung des Projektinhabers, 2026-12-11):** Das Werk bestückt alle SMD-Teile, auch MOSFETs, Messwiderstände und TVS-Dioden. Folge für das Layout: Der Rest von A3-34 (Pastenöffnungen der CCPAK-Gehäuse, Massefläche U1) ist damit Voraussetzung für eine Bestellung, weil das Werk nach der Pastenlage arbeitet.
- **Ersatzkondensatoren:** C0805C103K5RACTU (C202, C244) passt laut KEMET-Katalog. Bei C3225X7R1E106K250AC (C301) ist die Restkapazität bei 10 V nicht belegt; Bericht: [`../reviews/2026-12-07-vorpruefung-a3/berichte/ersatzkondensatoren.md`](../reviews/2026-12-07-vorpruefung-a3/berichte/ersatzkondensatoren.md).
- **C301 belegt (2026-12-16):** Kennlinie des TDK-Typs vom Projektinhaber abgelesen: 8,4 µF bei 10 V; ungünstig gerechnet 6,4 µF gegen geforderte 4,7 µF. Beide Ersatzkondensatoren passen damit.

## Schritt 4a – Pastenfenster, Vias unter U3/U4, Kühlfläche U12 (Rest von A3-34; 2026-12-16)

Arbeitsumgebung: Der Container wurde neu aufgesetzt; installiert ist jetzt KiCad 10.0.9 statt 10.0.8. Gegenprobe vor der ersten Änderung: Die unveränderte Platine liefert mit 10.0.9 dasselbe Ergebnis wie zuvor (ERC 0, DRC 0, offene Verbindungen 0, Parität 0, gleicher Hash `205f469b…`).

Skript: `werkzeuge/a3_schritt4_layout.py`, Teile `paste`, `efuse`, `u12`. Platine und Projektbibliothek sind gleich geändert.

- **Q1–Q10 (CCPAK1212):** Die Kühlfläche hatte ein einziges Pastenfenster über die ganze Fläche. Jetzt sechs Fenster 3,16 × 3,10 mm (75 % der Fläche) und an den zwölf Anschlüssen Fenster 1,15 × 1,5 mm statt 1,2 × 1,9 mm. Die Maße stammen aus Nexperia PSMN1R0-100ASF, Fig. 19, wie sie die Footprint-Prüfung vom 2026-11-16 festgehalten hat (Schablone 0,15 mm). Kupfer und Lötstopp sind unverändert; die dort notierte Abweichung der Anschlussflächen (1,20 × 1,90 statt 1,30 × 1,65 mm) bleibt.
- **U1 (LM74930, RGE0024T):** Mittelfläche vier Fenster 0,94 × 0,94 mm mit Mitten bei ±0,57 mm nach dem Schablonenbeispiel von TI (dort 77 % bei 0,1 mm Schablone) statt eines Fensters über 100 %. Die Mittelfläche bleibt ohne Netz, wie TI es verlangt.
- **U3/U4 (TPS26631):** Das Via in der Massefläche ist jetzt als von der Rückseite verschlossen gekennzeichnet (IPC-4761 Typ III-a). Größe und Lage bleiben: 0,8/0,4 mm an U3 nach der Regel für Leistungsvias, 0,6/0,3 mm an U4 als bestehendes Mitglied von `PWR_TAP_CONTROL`. Kleinere Vias nach dem TI-Beispiel (0,2 mm) verstoßen gegen diese Regel (Probe: DRC 14); eine neue Ausnahme für eine Masseverbindung habe ich nicht angelegt. Grund für den Verschluss: Eine offene Bohrung von 0,4 mm fasst 0,20 mm³ und kann damit den größten Teil des Lots der Massefläche (rund 0,26 mm³) abziehen. **Die Kennzeichnung steht nur in der Platinendatei; sie muss als Fertigungsvorgabe in die Bestellunterlagen (A3-52).** Die vier Pastenfenster dieses Footprints sind unverändert; sie sparen die Bohrung um 0,09 mm aus.
- **U12:** Kühlfläche `V3V3` auf F unter der Ausgangsfahne, (82,2 | 149,2) bis (90,6 | 153,5), rund 36 mm², mit sechs Vias 0,6/0,3 mm in die 3,3-V-Fläche auf In2.
- Hilfsbibliothek: `via_clear` wertet reine Pastenfenster nicht mehr als fremdes Kupfer.

Prüfung (`a3_pruefen.py --bericht 2026-12-16-schritt4a-paste-vias-kuehlflaeche`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `9f7268a93175c0076b75535180111bff815b51eb281a73434095ed3b5a0e1dae`. Probe auf einer Kopie mit demselben Ergebnis (Hash `eeb0fc3a…`). Pastenfenster und Kühlfläche im Bild kontrolliert (Q1, Q7, U1, U3, U12).

Nicht belegt:
- **Lage der sechs Fenster.** Die Nexperia-Zeichnung war nicht erneut abrufbar (Server weist automatische Abrufe ab). Die Fenster sind gleichmäßig verteilt (Mitten bei x 0 und ±3,49 mm, y ±1,725 mm). Vor einer Bestellung gegen Fig. 19 prüfen.
- Lötergebnis, Lunkeranteil und Verkippen in der Praxis.
- Wärmewiderstand von U12 mit der neuen Fläche ist nicht gerechnet.

## Schritt 5a – Abstandsregel 42 V, automatischer Teil (A3-33; 2026-12-17)

Werkzeuge: `werkzeuge/a3_hv_regel.py` (Netzliste, Regeltext, Probelauf auf einer Kopie) und `werkzeuge/a3_schritt5_hv.py` (Teile `bahnen`, `vias`, `regel`). **Die Regel steht noch nicht in der `.kicad_dru`**; sie würde heute 18 Meldungen erzeugen (siehe unten).

Regel nach E8 und E13/F8: Auf den Außenlagen halten offene Pads an 42-V-Netzen mindestens 0,4 mm zu jedem anderen Netz und 42-V-Kupfer mindestens 0,4 mm zu fremden Pads.

- **Netzliste für A3 überprüft:** 40 Netze. Gegenüber der Liste der Gegenprüfung entfallen `SYS_DIV_MID` und `MOT_DIV_MID` (Teilermitte, 52 % der Busspannung, höchstens 26,5 V) sowie `CHOP_SENSE_TOP` (rund 3 V). Neu ist `MOTION_VS` (über 100 Ω an `SYS_BUS_P`).
- **Benannte Ausnahmen:** je eine für U1, U2, U3, U4, U11, U15 und U30 mit 0,2 mm. Sie gilt für die eigenen Pads des Bausteins untereinander (so entschieden) **und für Bahnen und Vias, die in seinen Gehäuseumriss hineinreichen**. Die zweite Hälfte ist eine Erweiterung von mir: Die Anschlussbahn eines Nachbarpins beginnt auf dessen Pad und kann nicht weiter weg liegen als das Pad selbst. Ohne sie blieben 54 Meldungen an den ICs, die sich geometrisch nicht beheben lassen.

| Stand | Meldungen | Pads |
|---|---|---|
| Regel wörtlich, alte Netzliste, ohne Ausnahmen | 160 | 86 |
| überprüfte Netzliste, Ausnahmen, Flächen neu gefüllt | 48 | 28 |
| nach diesem Schritt | 18 | 7 |

Die fünf Meldungen gegen Flächen (D63, J12, U3.16, U4.16) verschwinden von selbst, sobald die Regel gilt: Die Flächen weichen beim Füllen auf 0,4 mm zurück.

Geändert:
- **11 Stellen neu verlegt** (je ein Versuch; das Netz wird auf der Lage in einem Fenster von 2,5 mm um die Meldung entfernt und mit 0,45 mm Abstand zu den betroffenen Pads neu verbunden): `MOTION_GATE_RC`, `LOGIC_PGTH`, `PC_SHDN`, `LOGIC_OVP`, `SYS_DIV_MID`, `AON_FEED_MID`, `MOTION_LATCH_UV_SENSE`, `PC_PGTH`, `MAIN_OV` und zwei Stichleitungen von `SYS_BUS_P` (1,25 mm an TP11, 0,8 mm an TP40). Die beiden Stichleitungen waren Mitglieder der Gruppe `PWR_SYS_BRANCH_SPINE`; ihre Ersatzbahnen gleicher Breite sind es wieder. Neue Mitglieder im eigentlichen Sinn gibt es nicht.
- **10 Vias um höchstens 0,6 mm gerückt**, die Bahnenden wandern mit: `MOTION_KELVIN_P` an C9, `AON_WAKE_EN` an R250, `MOTION_BUS_P` an R254 und C309, `BATT_SENSED_P` an C4, `MAIN_COMMON` an C6, `MAIN_DGATE` an Q6, `BATT_N` an C4 und C8, `LOGIC_GND` an R225. Gruppenzugehörigkeit unverändert.
- Hilfsbibliothek: Der Wegsucher kann jetzt je Pad einen Zuschlag zum Abstand bekommen (`pad_zuschlag`).

Prüfung (`a3_pruefen.py --bericht 2026-12-17-schritt5a-abstand-42v-teil`, bestehende Regeln): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `949084a161cf84a1f5c5660fbe1c45aadf57056e1f77310f6a43804202a11e5e`. Probelauf mit der neuen Regel danach: 18 Meldungen, sonst keine, keine offenen Verbindungen. Zwei Probeläufe davor auf Kopien: Der erste verlor Gruppenzugehörigkeiten und hinterließ offene Enden (26 fremde Meldungen, 7 offen) und wurde verworfen; der zweite war sauber.

Noch offen (sieben Pads, Handarbeit):

| Pad | Meldungen | Lage |
|---|---|---|
| R43.1 `SYS_BUS_P` | 4 | `PC_UVLO` läuft durch die Lücke zwischen den Pads von R43 und um Pad 1 herum; links daneben liegt `PC_OVP`, das mit verschoben werden muss |
| R21.2 `MAIN_CS_P` | 5 | `MAIN_CAP` läuft zwischen zwei 42-V-Pads durch; die Lücke von 0,83 mm reicht dafür nicht, die Bahn muss außen herum |
| C206.1 `V3V3` | 3 | `INA_VBUS` neben dem Stützkondensator von U11 |
| C27.1 `LOGIC_BUCK_IN_P` | 3 | `LOGIC_EFUSE_PGOOD` neben C27 |
| R46.1 `PC_SHDN` | 1 | Stichleitung `SYS_BUS_P` |
| C11.2 `MOTION_KELVIN_N` | 1 | `MOTION_GATE_DRIVE` |
| C4.1 `MAIN_CS_P` | 1 | Via `BATT_SENSED_P`, keine freie Lage im Umkreis von 0,6 mm |

Bekannte Schwächen dieses Schritts:
- Die neu verlegten Bahnen folgen einem Raster von 0,1 mm und haben deshalb kleine Stufen; an zwei Stellen (R45/R46, TP11) liegen Teilstücke doppelt. Elektrisch ist das ohne Belang, schön ist es nicht.
- Die gespeicherte Flächenfüllung kennt die neue Regel noch nicht.

## Lochzeichnung für die Halterung (Rest von A3-41; 2026-12-17)

`werkzeuge/a3_lochbild.py` liest die Platine und schreibt `mechanik/lochbild.csv` und `mechanik/lochbild.svg`: zehn Löcher H1–H10, Ø 3,2 mm, nicht durchkontaktiert, Maße ab linker und oberer Kante. Die Zeichnung ist im Bild kontrolliert. Die Platine wurde dabei nicht verändert.

## Stand des Layouts nach Schritt 5a und offene Punkte (2026-12-17)

Seit dem Stand vom 2026-12-11 erledigt: Rest von A3-34 (Pastenfenster, Vias U3/U4, Kühlfläche U12), Lochzeichnung zu A3-41, A3-33 zum Teil.

| Punkt | Was fehlt |
|---|---|
| A3-33 Rest | erledigt mit Schritt 5b (2026-12-18); die Regel ist aktiv |
| A3-34 | erledigt mit Schritt 4b (2026-12-18) |
| A3-31 Rest | Vias erledigt mit Schritt 4c (2026-12-18); Verluste (4,69 W bei 50 A) und Erwärmung (Abschätzung) gerechnet |
| A3-36 | entschieden am 2026-12-18: bleibt in A3 unverändert; eigenes Messnetz für Rev B vorgemerkt |
| A3-42 | erledigt mit Schritt 4d (2026-12-18) |
| A3-43 | erledigt (2026-12-18, Abschnitt „Durchbiegung") |
| A3-51 | Hauptpfade nachgerechnet (2026-12-18, 4,69 W bei 50 A), Erwärmung abgeschätzt; die kleinen Abgänge fehlen |
| A3-52 | als Entwurf erzeugt und mit gerbv gegengeprüft; lesbarer Stromlaufplan vorhanden und geprüft (2026-12-18) |
| A3-53 | erledigt am 2026-12-18 (Abschnitt „Unterlagen angepasst") |
| L-04 Rest | erledigt am 2026-12-18: 19 Regeln gelöscht, 30 begründet (Abschnitt „Engstellen-Regeln durchgesehen") |
| Druck J1/J2 | erledigt mit Schritt 4b (2026-12-18) |

Freigaben: unverändert keine (`release-status.json`).

## Schritt 4b – MOSFET-Footprint nach Nexperia Fig. 19, Kabelrichtung (A3-34, A3-40; 2026-12-18)

Der Projektinhaber hat die Zeichnung „Fig. 19, Reflow soldering footprint for CCPAK1212 (SOT8000A)", Ausgabe 24-08-26, als Bild übermittelt (liegt nicht im Repository). Damit ist der offene Punkt aus Schritt 4a geschlossen. Skript: `werkzeuge/a3_schritt4_layout.py`, Teile `paste_lage`, `ccpak_land`, `kabelrichtung`. Platine und Projektbibliothek sind gleich geändert.

| Maß aus Fig. 19 | Zeichnung | Platine vorher | Platine jetzt |
|---|---|---|---|
| Pastenfenster Kühlfläche | 6 × 3,16 × 3,10 mm, Abstand 0,26 mm, Rand 0,40 mm | Abstand 0,33/0,35 mm (von mir gleichmäßig verteilt) | wie Zeichnung: Mitten x 0 und ±3,42 mm, y ±1,68 mm |
| Pastenfenster Anschlüsse | 1,15 × 1,5 mm | wie Zeichnung (seit Schritt 4a) | unverändert |
| Lötfläche Anschlüsse | 1,30 × 1,65 mm, Raster 2,0 mm | 1,20 × 1,90 mm, Mitte ±5,65 mm | 1,30 × 1,65 mm, Mitte ±5,675 mm |
| Abstand Anschlussfläche zur Kühlfläche | 1,22 mm | 1,075 mm | 1,22 mm |
| Lötfläche Kühlfläche | 10,8 × 7,26 mm | 10,8 × 7,25 mm | 10,8 × 7,26 mm |
| Schablone | 0,15 mm | – | Vorgabe für die Bestellunterlagen (A3-52) |

- Die Anschlussflächen waren nicht Teil der Änderungsliste; ich habe sie mit angeglichen, weil die Zeichnung jetzt vorliegt und das Werk die MOSFETs bestückt. Rückfallweg: Commit dieses Schritts zurücknehmen. Die Abweichung aus der Footprint-Prüfung vom 2026-11-16 (F4) ist damit behoben.
- Nicht angeglichen: Die Zeichnung öffnet den Lötstopp um 0,075 mm je Seite; die Platine arbeitet durchgehend mit 0 mm, der Fertiger setzt sein eigenes Maß.
- Das Via `MAIN_DGATE` am Gate von Q6 stand nach dem Verbreitern der Fläche wieder unter 0,4 mm und wurde um 0,15 mm nachgerückt (`a3_schritt5_hv.py vias`).
- **Kabelrichtung:** An J1 und J2 steht je ein Pfeil nach links mit dem Schriftzug „KABEL" (y 44 und y 106), über dem Plus- und dem Minuszeichen. Entscheidung des Projektinhabers: Die Akkukabel führen nach außen zum linken Platinenrand. Im Bild kontrolliert.

Prüfung (`a3_pruefen.py --bericht 2026-12-18-schritt4b-ccpak-nach-nexperia-kabelrichtung`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `f4222cf30b53975b6bd40ac66d4eb5e377f3945b6d990f1065a4ffcef84a7177`. Zwischenstand vor dem Aufdruck mit demselben Ergebnis (Hash `c1d6cb40…`), Probe auf einer Kopie ebenso (Hash `1f72b2d1…`). Probelauf der 42-V-Regel: weiter 18 Meldungen an den bekannten Stellen.

Entscheidungen des Projektinhabers vom 2026-12-18 (eingetragen in `../reviews/2026-12-06-stand-simulation-kosten/ENTSCHEIDUNGEN.md`):
- Die Ausnahme der 42-V-Regel gilt je Feinraster-IC auch für Anschlussbahnen und Vias im Gehäuseumriss (Nachtrag zu F8).
- Akkukabel nach außen zum linken Platinenrand (Nachtrag zu E6).
- Widerstandsbank 2 × 8,2 Ω (CH-01; `requirements.yaml`, CHOP-002 angepasst).

Nicht belegt: Lötergebnis in der Praxis.

## Schritt 5b – Abstandsregel 42 V vollständig, Regel aktiv (A3-33, A3-50; 2026-12-18)

Der Projektinhaber hat die erweiterte Ausnahme bestätigt (eigene Pads eines Feinraster-ICs untereinander und Anschlussbahnen im Gehäuseumriss, 0,2 mm). Skript: `werkzeuge/a3_schritt5_hv.py`, Teile `hand` und `regel`; danach `werkzeuge/a3_hv_regel.py fuellen`.

Die sieben Stellen, an denen der Wegsucher keinen Weg fand, sind einzeln ausgemessen und mit festen Koordinaten neu geführt:

| Stelle | Was geändert ist |
|---|---|
| R45/R46 | `PC_SHDN` neu in zwei geraden Zügen (ersetzt 32 gestufte Stücke aus Schritt 5a); Stichleitung `SYS_BUS_P` 0,21 mm tiefer, jetzt 0,43 mm unter dem Pad R46.1. Die drei Ersatzstücke bleiben in der Gruppe `PWR_TAP_CONTROL`. |
| R43/R41 | `PC_UVLO` in der Padlücke auf y 170,9 und mit 0,45 mm um Pad R43.1; ihre Schräge 0,3 mm versetzt; `PC_OVP` dafür 0,29 mm weiter links |
| C27 | `LOGIC_EFUSE_PGOOD` 0,21 mm weiter rechts um C27.1 |
| R21 | `MAIN_CAP` lief zwischen den beiden 42-V-Pads von R21 durch (Lücke 0,8 mm, nötig wären 1,0 mm); jetzt oben und links um R21 herum |
| C4 | Via `BATT_SENSED_P` 0,065 mm nach unten, 0,41 mm zu C4.1 |
| U11/C206 | `INA_VBUS` läuft zwischen U11 und C206.1 nach unten; die Lücke von 0,7 mm reichte nicht. **C206 und das Massevia an C206.2 sind um 0,4 mm nach rechts gerückt**; `INA_VBUS` liegt jetzt auf x 33,4 mit je 0,45 mm Abstand. |
| C11 | Schrägen von `MOTION_GATE_DRIVE` und `MOTION_BST` um 0,22 und 0,07 mm versetzt |

- **Regel aktiv:** Die Regel „HV42 pad clearance outer layers" und sieben benannte Ausnahmen stehen jetzt mit Begründung in der `.kicad_dru` (64 → 72 Regeln). Netzliste und Begründung: `werkzeuge/a3_hv_regel.py`.
- **Flächenfüllung:** Der Füller der Python-Anbindung kennt die Regeldatei nicht; ohne Neufüllen blieben drei Meldungen an D63 und J12. Die Flächen sind deshalb mit `kicad-cli --refill-zones --save-board` neu gefüllt und gespeichert. Gegenprobe ohne Neufüllen: 0 Meldungen.
- **Prüfung verschärft:** KiCad meldet in der Grundeinstellung je Bahn nur den ersten Fehler. `a3_pruefen.py` und der Probelauf laufen jetzt mit `--all-track-errors`. Dabei kam eine verdeckte Meldung zum Vorschein (`INA_VBUS` gegen zwei Pads von U11); sie ist mit der Stelle U11/C206 behoben. Die übrigen Regeln zeigen auch so keine Meldung.

Prüfung (`a3_pruefen.py --bericht 2026-12-18-schritt5b-abstand-42v-regel-aktiv`, jetzt einschließlich der 42-V-Regel): ERC 0, DRC 0, offene Verbindungen 0, Parität 0. PCB-SHA-256 `9657828c017f2bd27338fac659c89dda416b9108c41a0cef52f3eab72d04afa5`. Proben auf Kopien davor: erster Handversuch 3 Meldungen der neuen Regel (4 mit allen Fehlern je Bahn) an R43 und U11, daraufhin nachgebessert; zweiter Versuch 0. Drei Stellen (R43, R21, U11) im Bild kontrolliert.

Damit ist A3-33 erledigt und A3-50 erfüllt.

Grenzen:
- In der Padlücke von R43/R41 hat `PC_UVLO` genau 0,40 mm zu den 42-V-Pads und genau 0,20 mm zum Pad `PC_OVP`. Mehr gibt die Lücke von 0,8 mm nicht her; Reserve ist dort keine.
- Die in Schritt 5a automatisch verlegten Bahnen haben weiterhin kleine Stufen (außer an R45/R46).
- Nicht belegt: Messverhalten der neu geführten Leitungen `INA_VBUS` und `MAIN_CAP`; die Verbindungen sind dieselben, die Längen leicht anders.

## Schritt 4c – Vias an Messwiderständen und MOSFETs, Bahnnähte, schärfere Prüfung (A3-31 Rest, GP-11; 2026-12-18)

Ausgangslage: An den Kraftpads von RSH1/RSH2 und an den MOSFETs Q1–Q10 liegt das Leistungsnetz auf F und B, im Umkreis von 3 mm saß aber fast kein Via (0 an 34 von 40 Stellen).

- **85 Vias 0,8/0,4 mm gesetzt** (`a3_schritt4_layout.py leistungsvias`, Platzierung mit dem vorhandenen `via_sites`): je 6 an den vier Kraftpads der Messwiderstände, je 4 an den Source-Anschlüssen von Q1–Q10 und 2 bis 3 an jeder Fahne (dort ist weniger Platz). Jedes Via landet in einer großen Fläche des eigenen Netzes auf einer anderen Lage, hält mindestens 0,25 mm zu jeder Lötfläche (nachgemessen: kleinster Wert 0,25 mm) und 0,45 mm nach der 42-V-Regel. Vias gesamt: 1964 → 2049.
- **22 Bahnnähte zusammengelegt** (`a3_schritt5_hv.py naht`): Schritt 5a hatte Bahnen am Fensterrand geteilt. Zwei Stücke gleicher Breite und Gruppe in einer Flucht sind wieder ein Stück; das Kupfer ändert sich nicht.
- **Anlass für die Nähte:** Nach dem Setzen der Vias meldete die Prüfung mit der gespeicherten Füllung eine Engstelle (0,8 mm statt 1,0 mm) an der 0,8-mm-Stichleitung von `SYS_BUS_P` neben U4, die Prüfung mit neu gefüllten Flächen aber nicht. Die Stichleitung ist als Mitglied von `PWR_SYS_BRANCH_SPINE` mit 0,8 mm zugelassen; die Meldung entstand an einer Naht aus Schritt 5a und wurde dem Pad U4.1 zugeordnet, das keiner Gruppe angehört. Nach dem Zusammenlegen ist die Meldung in beiden Varianten weg.
- **Prüfung verschärft:** `a3_pruefen.py` prüft jetzt zweimal, mit neu gefüllten Flächen und mit der gespeicherten Füllung, und besteht nur, wenn beide Läufe sauber sind.

Prüfung (`a3_pruefen.py --bericht 2026-12-18-schritt4c-leistungsvias-naehte`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0; DRC ohne Neufüllen 0. PCB-SHA-256 `fe4b16795e61434207d873e664b7b9b72fba8b038a5b6324c032eaff3ac11850`. Zwischenstand nach den Vias, vor den Nähten (Hash `4f7c903b…`): mit Neufüllen 0, ohne Neufüllen 1 Meldung `connection_width`; dieser Stand ist nicht bestanden und wurde nicht committet. Proben auf Kopien: Vias allein 0 (mit Neufüllen), Nähte in allen drei Varianten 0.

Nicht belegt: Stromaufteilung zwischen den Lagen und Erwärmung; die Verluste der ganzen Platine sind nicht neu gerechnet (A3-51).

## Schritt 4d – Klebeflächen an den hohen Bauteilen (A3-42; 2026-12-18)

Entscheidung E7: C312, C313 und D63 werden festgeklebt oder gehaltert. Neben den drei Bauteilen sind vier Streifen als Sperrfläche für Bauteile angelegt (`a3_schritt4_layout.py kleber`; Bahnen, Vias und Kupferflächen bleiben dort erlaubt):

| Fläche | Lage | Größe | Aufdruck „KLEBER" |
|---|---|---|---|
| zwischen C312 und C313 | (250,0 \| 182,4) bis (260,0 \| 185,6) | 32 mm² | nein, dort liegt schon Bestückungsdruck |
| rechts neben C312 | (261,9 \| 171,0) bis (265,9 \| 180,0) | 36 mm² | nein, dort liegt schon Bestückungsdruck |
| links neben C313 | (244,1 \| 188,0) bis (248,1 \| 197,0) | 36 mm² | ja |
| rechts neben D63 | (231,9 \| 199,0) bis (235,9 \| 207,0) | 32 mm² | ja |

Alle vier Streifen waren schon frei von Bauteilen; verschoben wurde nichts. Die Isolierung der Fahne von D63 und der Kleber gehören in die externe Stückliste (A3-52).

Prüfung (`a3_pruefen.py --bericht 2026-12-18-schritt4d-klebeflaechen`): ERC 0, DRC 0, offene Verbindungen 0, Parität 0; DRC ohne Neufüllen 0. PCB-SHA-256 `1490bca06d01317354a6b44fdcbbf8238abc536469d302f605bdac6fb83276a1`. Probe auf einer Kopie mit demselben Ergebnis.

Nicht belegt: ob die Flächen für den gewählten Kleber oder Halter reichen; ein Haltertyp ist nicht festgelegt.

## A3-36 Fernfühl-Leitung Q11: nicht umgesetzt, Entscheidung nötig (2026-12-18)

Lage heute: `MOTION_TEMP_DIODE` läuft 16,6 mm auf F und 28,3 mm auf In1 von Q11 zu U2.10. Der Emitter Q11.2 hängt über ein Via bei (174,0 | 77,9) an der `BATT_N`-Fläche auf In2. Unter dem In1-Abschnitt liegt diese Fläche direkt daneben; nur der F-Abschnitt hat keinen geführten Rückleiter.

Warum ich nicht gezeichnet habe: Ein eigener Rückleiter wäre eine 0,2 mm breite Bahn im Netz `BATT_N`. Dieses Netz gehört zur Klasse `PWR_BATTERY` (Mindestbreite 4 mm); die Bahn müsste also neues Mitglied der Ausnahmegruppe `PWR_TAP_CONTROL` werden. Nach den Projektregeln gehören Masseverbindungen dort nicht hinein. Außerdem wäre der Rückleiter über jedes Via wieder mit der `BATT_N`-Fläche verbunden; eine saubere getrennte Messmasse braucht ein eigenes Netz mit Netzbrücke am Massepin von U2, also eine Schaltplanänderung.

Möglichkeiten:
- A: so lassen. Abschätzung: Der Bereich liegt abseits des Hauptrückstroms; ein Masseversatz von 1 bis 2 mV entspräche unter 1 K Messfehler. Störungen filtert C13 am Pin.
- B: eigenes Netz für die Messmasse mit Netzbrücke an U2 (Schaltplan und Layout).
- C: dünne Rückleiterbahn im Netz `BATT_N` als neues Gruppenmitglied (widerspricht der Projektregel).

Empfehlung: A für diese Revision, B für Rev B vormerken.

**Entschieden am 2026-12-18:** Der Projektinhaber wählt A. Die Messleitung bleibt in A3 unverändert; ein eigenes Messnetz ist für Rev B vorgemerkt.

## Fertigungsdaten als Entwurf (A3-52; 2026-12-18)

- **Schriftfeld:** Datum der Platine auf 2026-12-18 gesetzt (Titel „HomeMy PMU Rev A.3 — WIP / NOT RELEASED", Revision „A.3-280x260" unverändert). Danach Flächen neu gefüllt und geprüft: `a3_pruefen.py --bericht 2026-12-18-stand-fuer-fertigungsdaten-entwurf`: ERC 0, DRC 0 in beiden Läufen, offene Verbindungen 0, Parität 0. PCB-SHA-256 `3082e9aa4ce4a93a652d83b3fbe6c230f83f38a0e68d489a1941943b575db952`.
- **Fertigungssatz:** `werkzeuge/a3_fertigungsdaten.py` exportiert aus einer Kopie nach `manufacturing/`: elf Gerber-Lagen mit Jobdatei, Bohrdateien, 381 SMD-Positionen, Stückliste der Platine (408 Bauteile, 169 Zeilen) und ein Manifest mit SHA-256 aller Dateien. Abgleich des Skripts: bestanden (Bohrungen je Durchmesser 2306 + 10 wie auf der Platine, Positionsdatei gleich den SMD-Bauteilen, keine absoluten Pfade). Stichprobe in der Pastenlage: 60 Fenster 3,10 × 3,16 mm und 120 Fenster 1,5 × 1,15 mm, wie gezeichnet.
- **Externe Stückliste:** `manufacturing/A3_EXTERNE_STUECKLISTE.csv`, von Hand aus der A2-Liste und den Entscheidungen E1, E3, E5, E6, E7, E10, CH-01 und CH-04 erstellt.
- **Stromlaufplan:** `stromlaufplan/HomeMy_PMU_RevA3_Stromlaufplan.pdf`, unveränderte Ausgabe von KiCad (17 Seiten). Ein von Hand geordneter, lesbarer Plan wie für A2 fehlt.

Alles ist als ENTWURF gekennzeichnet; die Freigaben bleiben `false`.

Nicht belegt und nicht geprüft: Gerber-Daten mit einem unabhängigen Betrachter, Annahme durch einen Fertiger, Lieferbarkeit der Stückliste.

## Durchbiegung mit zehn Befestigungspunkten (A3-43; 2026-12-18)

`werkzeuge/a3_durchbiegung.py`, Ergebnis `mechanik/durchbiegung.json`. Modell wie in der Gegenprüfung (dünne Platte, Biegesteifigkeit 14 N·m, Löcher halten nur die Durchsenkung fest); die Elementformeln sind aus deren Skript übernommen. Kontrolle: Mit vier Löchern liefert das Skript 1,66 mm an J2, 1,32 mm an J6 und 0,61 mm an J1; die Gegenprüfung nannte 1,65, 1,3 und 0,6 mm.

Durchsenkung bei 10 N am jeweiligen Punkt:

| Punkt | 4 Löcher | 10 Löcher | 10 Löcher, pessimistisch (7,7 N·m) |
|---|---|---|---|
| J1 | 0,61 mm | 0,07 mm | 0,13 mm |
| J2 | 1,66 mm | 0,09 mm | 0,17 mm |
| J3 | 0,81 mm | 0,27 mm | 0,48 mm |
| J4 | 0,63 mm | 0,04 mm | 0,08 mm |
| J5 | 0,21 mm | 0,09 mm | 0,16 mm |
| J6 | 1,32 mm | 0,08 mm | 0,14 mm |
| Mitte | 1,26 mm | 0,08 mm | 0,15 mm |
| C312 | 1,62 mm | 0,28 mm | 0,52 mm |
| C313 | 1,45 mm | 0,34 mm | 0,62 mm |

Die größten Werte bleiben an C313, C312 und J3; dort liegt das nächste Loch am weitesten weg. Ein Grenzwert ist nicht festgelegt.

Nicht belegt: gemessene Steifigkeit der bestückten Platine; Schwingung und Stoß sind nicht gerechnet.

## Stromverteilung und Verluste (A3-51): nicht nachgezogen (2026-12-18)

*Überholt am selben Tag: siehe Abschnitt „Stromverteilung und Verluste nachgerechnet" weiter unten.*

Die Rechnung der Gegenprüfung (Stromverteilung auf dem gerasterten Kupfer, 6,3 W bei 50 A) ist für A3 nicht wiederholt. Ihr Skript hängt an Hilfsdateien der damaligen Sitzung und an einem Löser (`scipy.sparse`), der in der jetzigen Arbeitsumgebung nicht lauffähig ist. Seit A2 geändert, mit Einfluss auf das Ergebnis: Kupferschienen entfallen, Rückleiter verbreitert (Schritt 3c), 85 zusätzliche Vias an Messwiderständen und MOSFETs (Schritt 4c). Belegt sind bisher nur einzelne Querschnitte aus Schritt 3c.

## Stromverteilung und Verluste nachgerechnet (A3-51, Rest von A3-31; 2026-12-18)

Ersetzt den Abschnitt „nicht nachgezogen" weiter oben. `werkzeuge/a3_stromverteilung.py` (läuft mit `/usr/bin/python3.12`, das pcbnew und scipy hat), Ergebnis `nachweise/stromverteilung_a3.json`. Das Modell ist das der Gegenprüfung, neu geschrieben: Kupfer je Netz und Lage in 0,2-mm-Zellen, Vias und metallisierte Bohrungen als Verbindung der Lagen, 20 °C.

**Kontrolle des neuen Skripts an der A2-Platine** (Schalter `--wie-gegenpruefung`): 6,322 W gegen 6,317 W der Gegenprüfung; neun von zehn Abschnitten stimmen auf 0,1 µΩ, der zehnte auf 1,3 µΩ.

Verluste bei 50 A Gesamtstrom (je Arm 25 A), in Watt:

| Abschnitt | A2 ohne Schienen | A2 mit Schienen | A3 |
|---|---|---|---|
| A `BATT_FUSED_P` J1 → RSH1 | 0,296 | 0,296 | 0,240 |
| B `BATT_SENSED_P` RSH1 → Q1–3 | 0,431 | 0,430 | 0,367 |
| C `MAIN_COMMON` Q1–3 → Q4–6 | 0,240 | 0,235 | 0,193 |
| D `SYS_BUS_P` Q4–6 → RSH2 | 0,487 | 0,486 | 0,393 |
| E `MOTION_SENSED_P` RSH2 → Q7,8 | 0,471 | 0,470 | 0,384 |
| F `MOTION_COMMON` Q7,8 → Q9,10 | 0,334 | 0,332 | 0,278 |
| G `MOTION_BUS_P` Q9,10 → J3, J5 | 0,439 | 0,316 | 0,420 |
| H1 `ARM_L_N` J4 → NT1 | 0,747 | 0,747 | 0,576 |
| H2 `ARM_R_N` J6 → NT2 | 0,644 | 0,644 | 0,217 |
| I `BATT_N` NT1, NT2 → J2 | 2,228 | 0,557 | 1,625 |
| **Summe** | **6,32** | **4,51** | **4,69** |

„A2 mit Schienen" ist die damalige Rechnung mit Kupferschienen und 100 µΩ je Kontakt. A3 hat nach Entscheidung E1 keine Schienen und liegt mit 4,69 W knapp darüber; ohne Schienen hätte A2 6,32 W gehabt. Den größten Einzelposten trägt weiter der Rückleiter `BATT_N` (1,6 W), der in A2 über die Schiene BB7 lief.

Stromdichte auf den Außenlagen (70 µm):
- Abschnitte ohne Messwiderstand (C, F, G, H1, H2, I): 99,9 % der Zellen liegen unter 43 A/mm², der höchste Einzelwert ist 60 A/mm².
- Abschnitte, die an RSH1 oder RSH2 enden (A, B, D, E): 99,9 % der Zellen liegen unter 68 bis 105 A/mm². Der höchste Wert ist 124 bis 151 A/mm² an der Kante der Kraftpads, wo der ganze Strom über 5,6 mm Padlänge in die Folie tritt. In A2 waren es an derselben Stelle 148 und 152 A/mm² (Abschnitte D und B).
- Innenlagen (35 µm): höchstens 28 A/mm², mit einer Ausnahme: 94 A/mm² auf In2.Cu im Rückleiter `BATT_N` am Netzübergang NT1. 99,9 % der Zellen dieser Lage liegen unter 20 A/mm².

Die Spitzen sind jeweils wenige Zellen (0,2 mm) breit. Ein Grenzwert für die Stromdichte ist nicht festgelegt; das Breitenkriterium aus A3-51 prüft die DRC (Leistungsnetze außen mindestens 1,0 mm Verbindungsbreite, 0 Meldungen).

Grenzen:
- Kupfer bei 20 °C. Bei 60 °C sind es rund 16 % mehr, also etwa 5,4 W.
- Nur die zehn Abschnitte der Gegenprüfung. Fahrantrieb, Lift, PC und Logik sind nicht gerechnet; Messwiderstände, MOSFETs, Klemmen und Lötstellen sind nicht enthalten.
- Keine Erwärmungsrechnung. Die Verlustleistung je Abschnitt sagt noch nicht, wie warm die Platine wird.
- Das Raster von 0,2 mm glättet Engstellen unter etwa 0,5 mm.

## Erwärmung im Dauerbetrieb, Abschätzung (Rest von A3-31, Entscheidung E1; 2026-12-18)

`werkzeuge/a3_erwaermung.py` (mit `/usr/bin/python3.12`), Ergebnis `nachweise/erwaermung_a3.json`. Die Platine ist dafür nicht geändert worden.

Wärmequellen bei 50 A dauernd durch den ganzen Hauptpfad (je Arm 25 A):

| Quelle | Verlust |
|---|---|
| Kupfer der zehn Abschnitte, auf die örtliche Temperatur umgerechnet (bei 20 °C: 4,69 W) | 5,1 W |
| RSH1, RSH2 (0,5 mΩ) | 2 × 1,25 W |
| Q1–Q6 (je 16,7 A, 1,7 mΩ bei 100 °C) | 6 × 0,47 W |
| Q7–Q10 (je 25 A, 2,2 mΩ bei 100 °C) | 4 × 1,38 W |
| **Summe** | **15,9 W** |

Modell: vier Kupferlagen mit 1-mm-Zellen. Die Querleitung stammt aus dem 0,05-mm-Raster allen Kupfers (F 46 %, In1 90 %, In2 83 %, B 70 % bedeckt), zwischen den Lagen leiten das Basismaterial (0,3 W/(m·K)) und die Hülsen der 2306 metallisierten Bohrungen. Ober- und Unterseite geben Wärme mit einem festen Wert an ruhende Luft ab.

Übertemperatur über der Umgebung und daraus die Temperatur:

| Stelle | frei, 10 W/(m²·K), 25 °C | eingebaut, 5 W/(m²·K), 40 °C |
|---|---|---|
| RSH1, Kraftpads (wärmste Stelle) | 49 K → 74 °C | 70 K → 110 °C |
| RSH2, Kraftpads | 44 K → 69 °C | 67 K → 107 °C |
| Q7, Q8 | 43 K → 68 °C | 65 K → 105 °C |
| Q9, Q10 | 38 K → 63 °C | 58 K → 98 °C |
| Q1–Q6 | 28–31 K → 53–56 °C | 47–52 K → 87–92 °C |
| Klemme J1 | 28 K → 53 °C | 48 K → 88 °C |
| Klemmen J2–J6 | 9–19 K → 34–44 °C | 22–37 K → 62–77 °C |
| NTC TH20 am Hauptschalter (`TEMP_MAIN_ADC`) | 25 K → 50 °C | 46 K → 86 °C |
| NTC TH21 am Motion-Schalter (`TEMP_MOTION_ADC`) | 30 K → 55 °C | 50 K → 90 °C |
| Temperaturdiode Q11 (Abschaltung in U2, typisch 150 °C) | 28 K → 53 °C | 49 K → 89 °C |
| Mittel der Platine | 11 K | 23 K |

Kontrollen:
- Selbsttest des Wärmelösers (`--selbsttest`) gegen drei Fälle mit bekannter Lösung: Schichtfolge, Kühlrippe, temperaturabhängiger Kupferverlust. Abweichung höchstens 4 · 10⁻⁶.
- Wärmebilanz: zugeführte und abgegebene Leistung stimmen in allen Fällen auf 10⁻¹¹ W überein. Das Mittel passt zur Handrechnung P / (2 · h · Fläche) = 11 K und 23 K.
- Die Kupferverluste je Abschnitt sind dieselben wie in `nachweise/stromverteilung_a3.json` (der Rechner wurde für die Verlustkarte umgebaut).
- Die Art, das feine Raster zu 1-mm-Zellen zusammenzufassen, ändert wenig: ungünstig 49,3 K, günstig 47,9 K an RSH1.

Was daraus folgt:
- Die Übertemperatur wächst etwa mit dem Quadrat des Stroms: bei 35 A die Hälfte, bei 25 A ein Viertel.
- Frei an der Luft bleibt die Platine bei 50 A Dauerstrom unter 75 °C. Eingebaut bei 40 °C sind es 110 °C an RSH1; das Basismaterial ist nicht entschieden (siehe Abschnitt „Bestellpaket-Kandidat“; die frühere Angabe „mit TG 150 bestellt“ an dieser Stelle war falsch), der Messwiderstand trägt 1,25 von 10 W Nennlast. Viel Reserve bleibt in diesem Fall nicht.
- Die Firmware liest die NTC TH20 und TH21. TH20 zeigt rund 24 K weniger als die wärmste Stelle RSH1, TH21 rund 13 K weniger als Q7/Q8. Die Temperaturstufen der Firmware müssen diesen Abstand einrechnen.
- Die Diode Q11 gehört zur Abschaltung im Treiber U2 (typisch 150 °C, in Hardware). Sie wird in keinem der gerechneten Fälle erreicht und ist nur die letzte Sicherung.
- Messpunkte für die Erprobung (V3): RSH1, Q7/Q8, J1, TH20 und TH21, bei gestuftem Strom.

*Berichtigt am 2026-12-18:* Die erste Fassung dieses Abschnitts nannte Q11 als Fühler der Firmware. Das war falsch; die Firmware liest TH20 und TH21.

Grenzen:
- Abschätzung, keine Messung. Der Wärmeübergang an die Luft ist angenommen; Einbaulage, Gehäuse und Luftstrom sind nicht bekannt.
- Kabel und Klemmen sind nicht enthalten. Dicke Kabel führen Wärme ab, bringen bei 50 A aber auch eigene mit.
- Die Bauteile geben ihre ganze Wärme über die Pads ab. Das Widerstandselement und die Sperrschichten sind wärmer als ihre Pads.
- Nur der Hauptpfad. PC-, Lift- und 5-V-Zweig, Chopper und Logik fehlen; fließt ein Teil der 50 A dorthin, sinkt der Verlust in Q7–Q10 und RSH2.
- Dauerzustand. Kurze Spitzen (150 A) sind nicht gerechnet.

## Entscheidung zur Erwärmung an RSH1 (2026-12-18)

Der Projektinhaber entscheidet: Die Platine bleibt an RSH1, wie sie ist. Es kommt kein zusätzliches Kupfer dazu; die Erwärmung wird in der Erprobung gemessen. Die Platine ist damit unverändert (PCB-SHA-256 `3082e9aa…b952`), die Fertigungsdaten im Entwurf gelten weiter.

## Unterlagen angepasst (A3-53; 2026-12-18)

Die Unterlagen unter `../rev-a/` beschreiben weiter Revision A und A2. Sie haben jetzt je einen Abschnitt oder Hinweis zu A3; der alte Text ist nur an den zwei Stellen geändert, die für A3 falsch waren.

| Unterlage | Änderung |
|---|---|
| `../rev-a/design/POWER_STAGE.md` | Abschnitt „Revision A3 differences" mit 15 Zeilen (Werte, neue Bauteile, keine Schienen, Verluste, Akkuklemmen, Abstandsregel); Sätze zur Verpolsicherheit der Verkabelung und zum Filter an U5 berichtigt |
| `../rev-a/design/WAKE_IO.md` | Abschnitt „Revision A3 differences": IO8, IO15, IO47, IO48 mit den Netznamen der A3-Platine, Filter an U5, Widerstände in den Fehlerleitungen, J22, ESD-Dioden |
| `../rev-a/manufacturing/MECHANICAL_BUILD.md` | Hinweis am Anfang: Abschnitte zu Schienen gelten für A3 nicht, Verweis auf `mechanik/` und `manufacturing/` |
| `../requirements.yaml` | neuer Eintrag CTRL-006 zur Ladeerkennung (E10); MOT-004 war schon angepasst |
| `../REQUIREMENTS_TRACEABILITY.md` | Zeile CTRL-006; MOT-004 war schon angepasst |
| `../FIRMWARE_ANFORDERUNGEN.md` | GPIO-Tabelle mit den Netznamen der A3-Platine (`HALL_ADC`, `PC_EFUSE_FAULT_GPIO_N`, `MOTION_PERMIT_SENSE`, `CHOP_READY_GPIO_N`); Hinweis zum Abstand der NTC von der wärmsten Stelle |
| `../REV_A_ASSUMPTIONS.md` | A09 um die Angaben des Projektinhabers zu den drei Wandlern ergänzt |

Nicht geändert:
- `busbar-pcb-interface.json` und `REV_A_BOM.*` liegen im A2-Ordner und beschreiben A2. Für A3 gibt es keine Schienendatei; die Stückliste ist `manufacturing/A3_STUECKLISTE_PLATINE.csv`.
- `../rev-a/design/power-parts.json`, `wake-io-parts.json` und die daraus erzeugten Rechnungen sind auf dem Stand A2. Für A3 gilt der Schaltplan im Ordner `kicad/`.
- `../rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md` nennt keine Schienen und gilt unverändert.

Die Netznamen und Bauteile in den neuen Abschnitten sind aus der A3-Platinendatei gelesen. Dabei fiel auf: Die Schutzwiderstände vor IO35–IO38 sind 330 kΩ (R410) und 100 kΩ (R411–R413), nicht 10 kΩ wie in der Änderungsliste (A3-17); der Wert stammt aus der Vorprüfung (Schritt 1).

## Gegenprüfung der Fertigungsdaten mit einem zweiten Programm (A3-52; 2026-12-18)

`werkzeuge/a3_gerber_gegenpruefung.py`, Bericht `reports/2026-12-18-gerber-gegenpruefung-gerbv.json`. Geprüft ist der Entwurfssatz unter `manufacturing/DRAFT_NOT_RELEASED/` gegen die Platine mit PCB-SHA-256 `3082e9aa…b952`. Lesendes Programm ist gerbv 2.10.0, das mit KiCad nichts gemein hat.

| Prüfung | Ergebnis |
|---|---|
| Elf Gerber-Lagen, von gerbv gezeichnet (0,025 mm je Bildpunkt), gegen die Form der Lage aus der Platinendatei; Toleranz 0,05 mm | nichts fehlt, nichts zu viel, auf allen Lagen |
| Bohrdateien, unabhängig gelesen, Loch für Loch nach Ort und Durchmesser | 2306 metallisierte und 10 nicht metallisierte Löcher stimmen; größter Lageunterschied 0,001 mm (Rundung der Datei) |
| Positionsdatei, Bauteil für Bauteil nach Ort, Drehung und Seite | 381 Zeilen stimmen; die vier unbestückten SMD-Plätze (C244, R243, R244, R415) fehlen wie vorgesehen |
| Jedes metallisierte Loch sitzt auf Kupfer von Ober- und Unterseite | 0 ohne Kupfer |
| Kein Kupfer im Umkreis von 0,2 mm um die nicht metallisierten Löcher, keines außerhalb des Umrisses | 0 |
| Jede Pastenöffnung liegt in einer Öffnung der Lötstoppmaske | 0 Bildpunkte außerhalb |
| Umriss | 280,05 × 260,05 mm Außenkante der Randlinie, also 280 × 260 mm auf der Mittellinie |

Gegenproben, ob die Prüfung Fehler findet: eine Pastenöffnung aus der Datei entfernt → 2293 fehlende Bildpunkte an der richtigen Stelle; Lage um 0,1 mm verschoben → über 150 000 abweichende Bildpunkte; ein Loch entfernt → 1 Abweichung; ein Loch um 0,05 mm versetzt → 1 Abweichung.

Beobachtungen:
- gerbv meldet in jeder Datei „Unknown RS-274X extension" für `%TF`, `%TA`, `%TO`, `%TD`. Das sind die Zusatzangaben des Formats Gerber X2 (Netz- und Bauteilnamen), die gerbv 2.10 nicht kennt; die Zeichnung ist davon nicht betroffen. Ein Fertiger mit altem Leseprogramm sieht dieselbe Meldung.
- `B_Paste` und `B_Silkscreen` sind leer, weil die Rückseite weder SMD-Bauteile noch Aufdruck hat. gerbv hält leere Dateien für das alte Format RS-274D. Das steht jetzt in `manufacturing/README.md`.
- Die von gerbv gezeichneten Flächen sind kleiner als die Sollflächen: Kupfer 0,1 bis 0,6 %, Maske und Paste bis 3,5 %, Bestückungsdruck 4,7 % (viele schmale Striche). Das ist die Rasterung (ein halber Bildpunkt am Rand) und liegt innerhalb der Toleranz.

Grenzen: Der Vergleich zeigt, dass die Dateien die Platinendatei richtig wiedergeben und von einem zweiten Programm gelesen werden. Er sagt nichts darüber, ob die Platine selbst richtig entworfen ist, und ersetzt nicht die Durchsicht durch den Fertiger oder eine Fachperson. Abweichungen unter 0,05 mm fallen nicht auf.

## Engstellen-Regeln durchgesehen (L-04 Rest, Beitrag zu A3-51; 2026-12-18)

Die Platine ist nicht geändert (PCB-SHA-256 `3082e9aa…b952`). Geändert ist die Regeldatei: 72 → 53 Regeln.

**Wie KiCad eine Engstelle meldet.** KiCad findet Stellen unter 1,0 mm im Kupfer eines Leistungsnetzes, nimmt dann aber die ersten zwei Elemente in der Nähe und wendet deren Regel an. In den Meldungen stehen deshalb auch Bahnen und Pads fremder Netze (beobachtet). Welche zwei Elemente zuerst kommen, hängt von der inneren Reihenfolge ab. Ob eine der 49 Regeln greift, ist damit teils Zufall. Nach meinem Verständnis des Verfahrens kann eine Engstelle auch ganz ohne Meldung bleiben, wenn zuerst zwei fremde Elemente gefunden werden; durch einen Versuch belegt habe ich das nicht. Die Engstellenprüfung allein ist kein Nachweis (vgl. GP-22).

**Unabhängige Suche.** `werkzeuge/a3_engstellen.py` (mit `/usr/bin/python3.12`), Ergebnis `nachweise/engstellen_a3.json`. Das Kupfer der zehn Leistungsnetze wird auf beiden Außenlagen mit 0,05 mm gerastert; was eine Kreisscheibe von 1,0 mm Durchmesser nicht erreicht, ist schmal.

| Ergebnis | Anzahl |
|---|---|
| schmale Stellen | 182 |
| davon nur ein Via-Ring oder eine Stichbahn zu einem Via, ohne Pad | 118 |
| Brücken zwischen zwei großen Flächen (je über 20 mm²) | 0 |
| Pads, die nur über schmales Kupfer an ihrem Leistungsnetz hängen | 68, an 51 Bauteilen |

Im Hauptstrompfad gibt es auf den Außenlagen also keine schmale Verbindung zwischen großen Flächen. Die Schutzdioden D1, D2, D60, D61 und D404–D406 stehen nicht in der Liste; sie hängen an breitem Kupfer.

Die 51 Bauteile an schmalem Kupfer:

| Gruppe | Bauteile | Strom über die schmale Stelle |
|---|---|---|
| Teiler- und Vorwiderstände 4,99 kΩ bis 1 MΩ | 30 Stück (die mit Regel, siehe unten) | höchstens 10 mA (50 V an 4,99 kΩ) |
| R418, 100 Ω | Versorgung des Treibers U2 | einige mA |
| Abblock- und Stützkondensatoren 100 nF bis 4,7 µF | C1, C7, C8, C9, C21, C22, C26, C27, C29, C300 | nur Wechselanteile |
| Messpunkte | TP6, TP10 | keiner |
| Mess- und Versorgungsanschlüsse | U1 (6 Pins), U2 (3 Pins), U30 (2 Pins), Q11, Masseanschlüsse von U3 und U4 | Milliampere |
| Eingänge der eFuses, 0,85 mm breit | U3 und U4, Pins 1, 2, 5 | bis 3,3 A (PC) und 2,2 A (Logik), durch die Strombegrenzung festgelegt; 55 A/mm² auf wenigen Millimetern. Seit A2 geprüfte Ausnahme `PWR_SYS_BRANCH_SPINE` |
| D64 (BAT46WS) | Kleinsignaldiode | höchstens ihr Nennstrom 150 mA |
| D415 (Klemmdiode 15 V) | am Bezugspunkt des Treibers, mit C9, C29, U2 Pin 13 | siehe unten |

**Die 49 Regeln „Bias/reference pad neck“.**
- 30 betreffen Widerstände, die tatsächlich an einer schmalen Stichbahn hängen: R25, R26, R27, R31, R35, R36, R39–R46, R48, R50, R52–R56, R58, R59, R61, R62, R200, R250, R254, R302, R308. Sie bleiben und sind in der Regeldatei begründet. Heute nötig für 0 Meldungen sind davon acht (R31, R35, R36, R42, R53, R62, R200, R250); die übrigen 22 greifen nur, wenn KiCad die Stelle dem Pad zuordnet.
- 19 betreffen Bauteile ohne schmale Stelle: C6, R11–R20, R24, R28, R29, R33, R51, R64, R225, R332. Sie sind gelöscht.

Probeläufe auf Kopien: ohne alle 49 Regeln 12 Meldungen an den acht genannten Widerständen; ohne die 19 gelöschten 0 Meldungen, neu gefüllt und mit gespeicherter Füllung. Prüfung nach der Änderung: `reports/2026-12-18-regeldatei-engstellen.json`, ERC 0, DRC 0 in beiden Varianten, offen 0, Parität 0.

**D415.** Schritt 2 sagt, D415 hänge über ein eigenes Via 0,8/0,4 mm an `MOTION_COMMON`. Das stimmt nicht. Die Fläche `A3/D415_A_MOTION_COMMON` verbindet D415 mit dem Pad von C9 und hat kein Via. Beide hängen über die Messleitung des Treibers an den Source-Anschlüssen der MOSFETs (0,2 mm auf In1, 0,5 mm auf B, Vias 0,6/0,3; seit A2 Mitglieder von `PWR_TAP_CONTROL`). Die anderen kleinen Flächen aus Schritt 2 haben ihre Vias 0,8/0,4 mm; das ist nachgezählt.

Bewertung: D415 begrenzt die Spannung zwischen der Gate-Leitung und dem Bezugspunkt des Treibers (Befund M-03). Der Strom kommt aus C400 über R400 (1 kΩ), also höchstens rund 40 mA, dazu kurze Umladeströme der MOSFETs. Dafür reicht die Leitung, und der Bezugspunkt des Treibers ist der fachlich richtige Anschluss. D415 selbst ist kein Mitglied einer Ausnahmegruppe.

**Entschieden am 2026-12-18:** Der Projektinhaber lässt den Anschluss von D415, wie er ist.

Grenzen: Nur die Außenlagen und nur die zehn Netze der Leistungsklassen. Die Grenze von 20 mm² zwischen „Pad“ und „großer Fläche“ ist gewählt. Stellen kürzer als 0,3 mm (Ecken) zählen nicht. Die Ströme sind aus den Bauteilwerten abgeschätzt, nicht gemessen.

## Prüfskripte der Gegenprüfung an A3 wiederholt (2026-12-18)

Vier Skripte aus `../reviews/2026-11-16-rev-a2-gegenpruefung/werkzeuge/` sind unverändert an der A3-Platine gelaufen (`PMU_PCB`, `PMU_OUT`), mit KiCad 10.0.9 statt 10.0.8. Ergebnisse: `nachweise/gegenpruefung_skripte/`; Vergleichswerte der A2-Platine: `../reviews/2026-11-16-rev-a2-gegenpruefung/daten/`.

| Prüfung | A2 | A3 |
|---|---|---|
| ERC, DRC gespeichert, DRC neu gefüllt | 0 / 0 / 0 | 0 / 0 / 0 |
| Schutzdioden D1, D2 | je Pad eine Bahn 0,2 mm | in Flächen, keine dünne Bahn; an D1 sechs Vias 0,8/0,4 mm |
| Massebrücke NT9 | Pads 1 × 1 mm, Bahn 0,2 mm | Pads 2 × 2 mm, Vias 0,8/0,4 mm |
| `ARM_R_N` an der engsten Stelle | 6,0 mm | 10,6 mm |
| kleinster Padabstand an U11, U16 und den übrigen Feinraster-ICs | 0,15 mm | 0,20 mm |
| Pads mit weniger als 0,4 mm zu einem fremden Netz an 42 V (Außenlagen) | 27 | 8, alle an den benannten IC-Ausnahmen (U1, U2, U3, U4, U11) |
| Bauteile, die ohne dünne Bahnen und kleine Vias getrennt wären | 58 | 57; D1 und D2 sind nicht mehr dabei |
| Mitglieder der Ausnahmegruppen (Stichleitungen / eFuse-Zuleitung / eFuse-Auffächerung) | 435 / 6 / 6 | 436 / 16 / 6 |
| Vias 0,6/0,3 mm und 0,8/0,4 mm | 683 / 1124 | 766 / 1283 |
| Bauteile und Pads | 425 / 1377 | 471 / 1797 |

Einordnung:
- Der alte Abstandsversuch endet in beiden Läufen bei genau 499 Meldungen. Das spricht für eine Obergrenze von KiCad je Meldungsart; seine Zahlen sind deshalb Mindestzahlen. Maßgeblich für A3-33 ist die aktive Regel in der Regeldatei, die mit 0 Meldungen läuft. Sie betrifft Stellen mit Pad auf den Außenlagen (Abschnitt 4.6 der Änderungsliste); Abstände von 0,2 bis 0,4 mm zwischen Bahnen unter dem Lötstopplack gibt es weiter.
- Die Liste „nur über dünnes Kupfer versorgt“ des alten Skripts nennt auch den nächsten Nachbarn eines getrennten Bauteils. So erscheint in A3 die Schutzdiode D404. Nachgerechnet: D404 ist über mindestens 4 mm breites Kupfer mit der Fläche von RSH2 verbunden. Umgekehrt fehlen dort C9 und D415. Vollständiger ist `nachweise/engstellen_a3.json`.
- Ausnahmegruppen: Die zusätzlichen Mitglieder sind zerteilte Stücke bestehender Bahnen. Weiter als 1 mm von einem A2-Mitglied entfernt liegen nur vier Stücke der Stichleitung zu R418; sie ist in Schritt 2 begründet.
- Zwei Ausgaben des alten Skripts haben für A3 keine Aussage: die Vias unter den Schienen (A3 hat keine) und ein Padabstand von 0,0 mm an U1 (das Skript zählt die Pastenfenster über der Massefläche als Pads).

Nicht wiederholt: `netlist_tools.py` (Netzliste je Blatt; den Abgleich von Schaltplan und Platine prüft die DRC) und die Einschaltrechnungen (sie hängen nicht an der Platinendatei).

## Lesbarer Stromlaufplan für A3 (Rest von A3-52; 2026-12-18)

Auf Anweisung des Projektinhabers („aktualisiere und prüfe den Stromlaufplan“). Die KiCad-Dateien sind nicht geändert.

Der lesbare Stromlaufplan der A2-Platine (13 Seiten, Seitenskripte mit automatischem Abgleich gegen die Netzliste) ist nach `stromlaufplan/quelle/` kopiert und auf A3 gebracht; der A2-Ordner ist unverändert. Ergebnis: `stromlaufplan/HomeMy_PMU_RevA3_Stromlaufplan_lesbar.pdf`, Prüfbericht `stromlaufplan/pruefbericht.json`.

Unterschied der Netzlisten A2 → A3, den die Seiten jetzt abbilden: 15 Schienenkontakte entfallen, 52 Bauteile neu, 23 Werte und 26 Anschlüsse geändert. Wo auf einer Seite Platz war, sitzen die neuen Teile an ihrer Leitung; sonst stehen sie in einem Rahmen „A3: …“ auf der Seite ihrer Baugruppe und sind über Netzfahnen angeschlossen. Dafür ist ein Symbol für zweiseitige Schutzdioden dazugekommen.

Prüfung:
- Abgleich der lesbaren Fassung gegen die frisch exportierte KiCad-Netzliste: 458 Bauteile, jedes genau einmal, alle Anschlüsse gezeichnet, 0 Fehler, 0 Warnungen. Der Abgleich hat beim Zeichnen drei Fehler von mir aufgedeckt (ein Widerstand verkehrt herum, zwei fehlende Netzfahnen); sie sind behoben.
- Schaltplan gegen Stückliste: Wert, Footprint, Teilenummer und Bestückung stimmen bei allen 408 Teilen. Die übrigen 50 Bauteile des Schaltplans sind 40 Messpunkte und 10 Netzbrücken.
- Alle 17 KiCad-Blätter tragen im Schriftfeld Rev A3.
- Acht der zwölf Schaltungsseiten habe ich als Bild durchgesehen (2, 3, 5, 6, 8, 9, 10, 11) und nach den Änderungen neu gebaut, dazu 12 und 13 im Gesamtlauf. Die Seiten 4 und 7 mit je einem neuen Bauteil und die Übersicht habe ich nach der Änderung nicht mehr angesehen.

Dabei aufgefallen (nicht geändert): Seite 3 nennt für den Stromausgang IMON rund 11,25 mV/A, `FIRMWARE_ANFORDERUNGEN.md` (FW-31) rund 10,465 mV/A. Welche Zahl stimmt, ist vor der Firmware zu klären.

Grenzen: Der Abgleich prüft Verbindungen und Vollständigkeit, nicht die Funktion der Schaltung. Die erklärenden Texte auf den Seiten sind von Hand geschrieben und werden nicht geprüft.

## Bestellpaket-Kandidat und Berichtigung der Materialangabe (2026-12-18)

Auf Anweisung des Projektinhabers („alles fertig für die Produktion machen“). Es ist keine Freigabe gesetzt; die Platine ist unverändert.

`werkzeuge/a3_bestellpaket.py` stellt aus dem geprüften Entwurfssatz `manufacturing/BESTELLPAKET_KANDIDAT/` zusammen: Gerber- und Bohrdaten als Zip (14 Dateien, wiederholbar erzeugt, nicht im Repository), Stückliste und Positionsdatei nur für die Werksbestückung (378 Bauteile, 143 Zeilen, alle auf der Oberseite, ohne die drei Passermarken), englische Angaben für Fertiger und Bestücker, die Liste der Teile, die nicht das Werk setzt, und ein Manifest. Das Skript prüft vorher: Platinendatei gegen Entwurfssatz, jede Datei gegen ihr Manifest, letzte Prüfung (0 Meldungen) und Gegenprüfung mit gerbv (keine Abweichung) für genau diese Platine, Zip-Inhalt gegen die geprüften Dateien, Stückzahlen und Positionsdatei gegen die Stückliste.

**Berichtigung.** Die Fertigungsangaben vom 2026-12-18 nannten „FR-4 mit TG 150 oder höher“. Das stammte aus der Preisabfrage (dort war S1000H TG150 gewählt) und war nicht mit `../rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md` abgeglichen. Diese verbindliche Unterlage verlangt:
- FR-4 mit Tg 125–135 °C als Ausgangsmaterial, weil der Klemmenhersteller dort das Einpressen qualifiziert hat; höheres Tg nur mit eigener Vorprüfung, kein stillschweigender Ersatz;
- für die 48 Einpresslöcher gleichzeitig: Fertigmaß 1,475 ± 0,050 mm bei chemischer Oberfläche, Rohbohrung 1,600 +0,000/−0,030 mm, 25–60 µm Kupfer in der Hülse; eigene Bohrklasse, kein Lot in den Löchern;
- fertige Mindestdicken des Kupfers und einen vom Fertiger bestätigten Lagenaufbau.

Die Angaben für den Fertiger im Bestellpaket folgen jetzt dieser Unterlage. `manufacturing/README.md` und `a3_fertigungsdaten.py` sind berichtigt; das Manifest des Entwurfssatzes trägt den alten Satz noch und wird beim nächsten Erzeugen ersetzt. Betroffen war auch die Aussage zur Erwärmung weiter oben (dort berichtigt).

**Entschieden am 2026-12-18:** Der Projektinhaber wählt Tg 130, also das Material nach der Press-fit-Unterlage (Tg 125–135 °C). Die Wärmegrenze ist damit über die Temperaturstufen der Firmware einzuhalten.

**Abwägung, die der Entscheidung zugrunde lag:** Tg 125–135 °C entspricht der Qualifikation der Klemmen; die Abschätzung der Erwärmung ergibt im ungünstigen Fall 110 °C an RSH1, das liegt dann nahe an der Materialgrenze. Ein Material mit TG 150 oder mehr hat mehr Wärmereserve, das Einpressen wäre aber vom Hersteller nicht abgedeckt und vorab an Probestücken zu prüfen.

Nicht geprüft: Lieferbarkeit der Teilenummern, Annahme der Daten durch einen Fertiger, Drehlagen in der Vorschau eines Bestückers.

## Faktor des Motion-Stroms geklärt (2026-12-18)

Zum Abschnitt „Lesbarer Stromlaufplan“: Beide Zahlen stimmen. Der IMON-Strom fließt in R59 (10 kΩ) und den Teiler R60/R61 (20 kΩ/10 kΩ); das ergibt 2,5 kΩ, also 11,25 mV/A ohne Last. Am ADC liegt zusätzlich R258 (100 kΩ, Seite 11) parallel zu R61; dann sind es 2,326 kΩ, also 10,465 mV/A (Werte aus der Netzliste nachgerechnet). Für die Firmware gilt 10,465 mV/A (Parameter `imon_uv_per_a`). Der Text auf Seite 3 ist berichtigt, der Plan neu gebaut und geprüft (0 Fehler).
