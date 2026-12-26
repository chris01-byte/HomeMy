# Vorprüfung A3: eFuses U3/U4 und Always-on-/Wake-Domäne

Stand 2026-12-07. Geprüft wurde der Zielzustand A3 (A2-Netzliste plus Änderungsliste) für die Blätter `05_pc_and_5v_efuses`, `06a_aon_wake_p1/p2` und die angrenzenden Teile von `06c` (U12, U26, U60, R259). Im Repository wurde nichts geändert. Alle Zahlen sind gerechnet oder simuliert, nichts ist gemessen.

Quellen:
- Netzliste: `reviews/2026-11-16-rev-a2-gegenpruefung/daten/netzliste/`.
- TPS2663 (SLVSE94G, Juni 2024): Die Kopie im Repository ist bytegleich mit der heutigen Fassung von ti.com (gleicher SHA-256).
- Heute von ti.com geladen: TPS3839, TLV1117LV, TMUX1511, SN74LVC1G14/1G74/1G17/2G00/1G32/1G11. Dazu ESP32-S3-WROOM-1 (Espressif) und Mean Well DDR-30-SPEC (2026-03-31). Ablage: `datenblaetter/`.
- **Nicht abrufbar:** analog.com (LTC2954, LT3014B, LTC6993) und nexperia.com (BSS138BK, PMEG10020ELR). Werte dieser Bausteine stammen aus den Zitaten in `rev-a/design/WAKE_IO.md` und der Änderungsliste und sind unten so gekennzeichnet.

## Befunde

| Nr. | Schwere | Bauteil/Netz | Was ist falsch | Beleg | Vorschlag mit Wert | Sicherheit |
|---|---|---|---|---|---|---|
| EW-01 | hoch | U55, U56, U57 → U58 → U24 → U23; `SW_RESET_N` | Wettlauf beim ersten Freigeben von `SW_RESET_N`. U55 (Takt) und U56 (Schmitt-Inverter) hängen an derselben Flanke. U55 schaltet in der Regel früher als U56. U57 sieht dann kurz `SW_POWER_SEEN` = 1 und `SW_RESET_ASSERTED` = 1 gleichzeitig; der Impuls setzt die Hauptfehler-Latch U23. Folge: Abschalten 0,4–1,1 s nach dem Tastendruck, bei jedem oder bei manchem Start. Die Erfassung ist zu diesem Zeitpunkt längst freigegeben (Maske 2,1–5,3 ms). | Netzliste 06a: U55.1 und U56.2 an `SW_RESET_N`. SN74LVC1G14: V_T+ 1,5–1,87 V bei 3 V. SN74LVC1G74: Takteingang ohne Schmitt (V_IL 0,8 V, V_IH 2,0 V), Flanke höchstens 10 ns/V, Mindestpuls an PRE 2,7 ns. TPS3839: V_OH = VDD − 0,4 V bei 0,5 mA, also bis 800 Ω Quellwiderstand. Rechnung (`rechnung_schwellen.py`, Last 100 pF angenommen): Überlappung 2–17 ns typisch, bis 55 ns; Flanke bis 44 ns/V. | Freies NAND-Gatter von U24 als Inverter nutzen: U24 Pin 5 und 6 von `LOGIC_GND` an `SW_RESET_ASSERTED` (U56 Pin 4), U24 Pin 3 an U55 Pin 1; U55 Pin 1 von `SW_RESET_N` trennen. Die Funktion bleibt gleich, `SW_POWER_SEEN` kommt dann immer zwei Gatterlaufzeiten nach dem Wegfall von `SW_RESET_ASSERTED`. Kein neues Bauteil. | Wettlauf in der Schaltung: hoch. Dass er auslöst: mittel (hängt von Flanke und Exemplar ab, nicht gemessen). |
| EW-02 | mittel | A3-19, D an J9/J10; U3/U4 OUT | Die Schottky-Dioden sind „5 mm neben dem Stecker" vorgesehen. Von dort sind es 34 mm bis U3 und 80 mm bis U4 (Luftlinie). TI verlangt die Diode direkt an OUT und GND des eFuse. Bei einer Abschaltung schwingt der Ausgangspin über die Bahninduktivität und C22/C27 (1 µF) unter die Diodenspannung: zusätzlich etwa 0,6–1,0 V bei 2 × I_OL und 4,5–11 V bei 45 A. Grenze des Pins: −0,3 V. | PCB A2: U3 (40/176), J9 (11/159), U4 (90/176), J10 (11/185), C22 (46/171), C27 (96/171). TPS2663 Abschnitt 9.6.1 und Tab. 6.1. Rechnung: ΔV = I·√(L/C), Bahn 0,3–0,8 nH/mm angenommen. | Dioden an C22 bzw. C27 setzen (höchstens 5 mm von Pin 17/18), Anode an `BATT_N` am Massepad des eFuse. Richtung, 100 V Sperrspannung und Typ bleiben. Eine zweite Diode am Stecker ist nicht nötig. | mittel (Induktivität geschätzt) |
| EW-03 | mittel | U3, J9, PC-Wandler; `PC_EFUSE_PGOOD` nur auf TP38 | Der PC-Wandler (Eingang ab 8 V) kann schon während der 18-ms-Rampe Leistung ziehen. Im FET fällt dann zusätzlich (42 V/U_aus − 1) × P an. Geht der Baustein in die thermische Regelung, trägt er nur noch etwa 7 W (25 °C) bzw. 5 W (60 °C); die Ausgangsspannung bricht ein, und nach 2,3–2,9 s schaltet U3 bleibend ab (MODE offen). TI sieht dafür PGOOD als Freigabe des Wandlers vor; hier ist es nicht verdrahtet. | TPS2663 8.3.1.1, 8.3.7.1.2 (im Hochlauf nur 1 × I_OL), 8.3.2, Fig. 6-18. Simulation `sim_efuse_rampe.py`: bei Start ohne Verzögerung Abschaltung ab 15 W mit 470 µF und ab 40 W mit 220 µF; mit 30 ms Verzögerung in Ordnung bis 1000 µF, mit 150 ms bis 2200 µF. | Kaufkriterium für den PC-Wandler ergänzen: Last erst mindestens 30 ms nach Anlegen der Eingangsspannung (bei höchstens 1000 µF Eingangskapazität), sonst mindestens 150 ms, oder Einschaltschwelle über 30 V. Am Prototyp Spannung, Strom und `PC_EFUSE_FAULT_N` beim Start aufzeichnen. Der Kandidat DDR-30L-5 am 5-V-Zweig ist unkritisch (Anlauf 120 ms). | mittel (Modell vereinfacht, Wandler unbekannt) |
| EW-04 | mittel | U12, J11, DDR-30L-5 (E5, GP-07) | E5 empfiehlt einen Wandler mit eigenem Überspannungsschutz. Der Kandidat schaltet erst zwischen 5,75 V und 7 V ab. U12 verträgt höchstens 6 V, empfohlen sind 5,5 V. Zusätzlich lässt sich der Ausgang von 4,5 bis 5,5 V verstellen, also bis an die empfohlene Grenze von U12. Der Schutz des Wandlers deckt U12 damit nicht ab. | Mean Well DDR-30-SPEC (OVER VOLTAGE 5,75–7 V; VOLTAGE ADJ. RANGE 4,5–5,5 V). TLV1117LV Tab. 6.1 und 6.3. | Einsteller des Wandlers auf 5,0 V lassen und sichern; in E5 vermerken, dass der Schutz des Kandidaten U12 nicht abdeckt. Wenn gewünscht: U12 durch einen pinkompatiblen Regler mit mindestens 7 V Eingangsfestigkeit ersetzen (Typ noch zu prüfen). | hoch (Datenblattwerte) |
| EW-05 | niedrig bis mittel | U60, `MAIN_FAULT_N`, U53 | Schließt U60 beim Freigeben von `SW_RESET_N`, gleicht sich die Ladung zwischen `MAIN_FAULT_N` (hoch, nur 47 kΩ Pull-up) und der entladenen Leitung `MAIN_FAULT_GPIO_N` aus. Der Pegel an U53 fällt kurz auf geschätzt 1,4–2,4 V; die untere Schwelle von U53 liegt bei höchstens 1,3 V. Wird sie unterschritten, setzt U23 und der Roboter schaltet ab. | Netzliste 06a/06c. SN74LVC1G14 V_T− 0,84–1,16 V bei 3 V. Leitungslängen aus den Bauteillagen: U1 → U53/U60 mindestens 140 mm, U60 → U10 mindestens 165 mm. Kapazitäten geschätzt. | 1 nF C0G von `MAIN_FAULT_N` nach `LOGIC_GND` bei U53. Der Einbruch bleibt dann unter 0,15 V; die Fehlermeldung verzögert sich um 47 µs. Ein Serienwiderstand (A3-17) hilft hier nicht. | niedrig (Kapazitäten geschätzt) |
| EW-06 | niedrig | U17 (TPS3839G33), `AON_3V3` | Die Always-on-Schiene liegt im ungünstigsten Fall bei 3,193 V. U17 gibt spätestens bei 3,126 V plus 31 mV Hysterese (typisch) frei, also bei 3,157 V. Reserve nur 36 mV; ein Höchstwert der Hysterese ist nicht angegeben. Reicht sie nicht, bleibt `AON_RESET_N` low und der Roboter startet nie. | TPS3839 Tab. Electrical Characteristics (G33: 3,003/3,08/3,126 V; V_hys 31 mV). `AON_3V3` 3,193–3,498 V (`wake-io-calculations-and-checks.json`, nachgerechnet). | U17 als TPS3839K33DBZR bestücken (2,857/2,93/2,974 V, gleiches Gehäuse). Reserve dann 0,19 V. U26 bleibt G33. | hoch (Rechnung); Eintreten unwahrscheinlich |
| EW-07 | niedrig | J20, R204 | Der Kundentaster führt nur 33 µA bei 3,3 V. Für J22 hat A3-12 genau das als unzuverlässig eingestuft und auf 1,7 mA erhöht; der Taster blieb unverändert. | Netzliste 06a: R204 100 kΩ, R205 1 kΩ. Änderungsliste Abschnitt 4.2. | R204 auf 10 kΩ: 0,30 mA, Low-Pegel 0,32 V (Schwelle von U20 mindestens 0,84 V), kein Mehrverbrauch im Ruhezustand. Zusätzlich Taster mit Goldkontakten vorgeben. | mittel |
| EW-08 | Hinweis | A3-16, `PC_EFUSE_FAULT_N`, IO15 | Elektrisch in Ordnung. Aber: FLT meldet nicht nur „abgeschaltet". Der Ausgang ist auch bei Unterspannung (unter 22,6 V), Überspannung, Rückstrom (Bus bricht ein, Ausgang liegt höher; nach 0,5–0,8 ms) und Übertemperatur low. `FIRMWARE_ANFORDERUNGEN.md` Zeile 158 beschreibt ihn als „PC-eFuse hat abgeschaltet". | TPS2663 8.3.10, Tab. 6.6 (t_RCB(flt_dly) 500–800 µs). | Firmware: mindestens 50 ms entprellen und mit `SYS_BUS_ADC` abgleichen; Text der Anforderung anpassen. | mittel |
| EW-09 | Hinweis | A3-01, R43/R53, D2 | Die neue Schwelle 49,44 V (48,06–50,83 V) liegt im Durchbruchbereich von D2 (48–53 V laut `POWER_STAGE.md`). Bei langsam steigender Spannung kann D2 leiten, bevor die eFuses trennen. Gegenüber E2e (48,3–50,6 V) ist die Spanne mit Temperaturdrift und Eingangsstrom etwas breiter; der Abstand zum Kriterium 51 V beträgt nur 0,17 V. | TPS2663 Tab. 6.5 (1,176/1,2/1,224 V, ±150 nA); `rechnung_schwellen.py`. | Kaufkriterium „mindestens 55 V" beibehalten; kein Wandler mit nur 51 V. | hoch |
| EW-10 | niedrig | A3-53, Unterlagen | Die Liste zu A3-53 nennt für `POWER_STAGE.md` nur zwei Textstellen. Es fehlen: Schwellentabelle (Wandler-Überspannung 374 kΩ / 46,08 V), SHDN-Teiler 68 kΩ, `power_calculations.py` und `calculated.json`, `power-parts.json`, `wake-io-parts.json` (R259 und neue Bauteile). | `POWER_STAGE.md` Abschnitte „Thresholds" und „Shunt energy and converter branches"; Änderungsliste A3-53. | Diese Dateien in die Liste zu A3-53 aufnehmen. | hoch |

Zu EW-01, einfachere Variante: U55 Pin 1 direkt an `SW_RESET_ASSERTED`. Das ist ebenfalls frei von Wettläufen, ändert aber das Verhalten: Wird sehr schnell neu eingeschaltet, solange die 3,3 V vom letzten Betrieb noch stehen, löst deren Abfall die Latch aus. Deshalb die Variante mit dem freien Gatter.

## Nachgerechnet und in Ordnung

Werte als nominal (min–max). Rechenweg: `rechnung_schwellen.py`, Ergebnis `ergebnisse_schwellen.json`.

**eFuses U3/U4 (TPS26631)**
- Unterspannung: ein 24,12 V (23,45–24,80), aus 22,55 V (21,74–23,30). Formel: U = V_ref·(1 + 191k/10k) ± 150 nA·191 kΩ, V_ref 1,176/1,2/1,224 V bzw. 1,09/1,122/1,15 V.
- **A3-01**, Überspannung mit 402 kΩ: aus 49,44 V (48,06–50,83), wieder ein 46,23 V (44,54–47,77). A2 mit 374 kΩ: 46,08 V (44,80–47,38). Siehe EW-09.
- PGOOD-Schwelle am Ausgang: 24,12 V (23,45–24,80). PGOOD und FLT von U4 liegen nur auf Testpunkten ohne Pull-up; zum Messen ist ein externer Pull-up nötig.
- **A3-07**, SHDN mit 1 MΩ / 82 kΩ (1 %):

  | Busspannung | SHDN min | nominal | max |
  |---|---|---|---|
  | 25,0 V | 1,86 V | 1,90 V | 1,93 V |
  | 27,97 V (untere Grenze Haupt-Unterspannung) | 2,08 V | 2,12 V | 2,16 V |
  | 42 V | 3,13 V | 3,18 V | 3,24 V |
  | 52,8 V | 3,93 V | 4,00 V | 4,08 V |
  | 70 V | 5,21 V | 5,31 V | 5,40 V |

  - 2 V (garantiert „ein") werden ab 26,39 V erreicht, ungünstigst ab 26,88 V; A2: 31,41 V.
  - Im Dauerbetrieb (Bus über 27,97 V) reicht das mit 4 % Reserve. Bei 25 V ist „ein" nach Datenblatt nicht garantiert. Das betrifft nur Einbrüche während der neuen 0,5-s-Verzögerung (A3-04). Laut Blockbild (Fig. 8-1) schaltet der Vergleicher bei 0,8 V; praktisch bleibt der Baustein also ein.
  - Empfohlene 5 V werden erst bei 66 V überschritten, die Grenze 5,5 V erst bei 71,2 V (ungünstigst). Der Pin hat intern 1 MΩ nach 2,7 V; das verschiebt die Werte um weniger als 0,2 V.
- Strombegrenzung, I_OL = 18/R_ILIM[kΩ]: U3 2,98 A (2,76–3,20), U4 1,98 A (1,82–2,14).
  - Kurzzeitig doppelt: 5,96 A bzw. 3,96 A für 25,5 ms (20–31). Danach Begrenzung bis 162 ms (129–202), dann bleibend aus (MODE offen, Tab. 8-1).
  - Lasten: PC 65 W zieht 2,32 A bei 27,97 V. DDR-30L-5 bei Volllast 1,25 A; erst bei 150 % Überlast 1,87 A, das liegt an der unteren Grenze von U4.
- Rampe mit 22 nF: 2273 V/s (1806–2768), 42 V in 18,5 ms (15,2–23,3); nach Gl. 2 des Datenblatts 19,2 ms. Einschaltverzögerung 1,83 ms.
  - Einschaltstrom: 100 µF 0,23 A; 470 µF 1,07 A (0,85–1,30); 1000 µF 2,27 A (1,81–2,77); 2200 µF rechnerisch 5,0 A, wird begrenzt.
  - Ohne Strombegrenzung bis 1311 µF (ungünstigst 996 µF) an U3 und 871 µF (658 µF) an U4.
- MODE offen (bleibend aus), IMON offen, B_GATE/DRV offen, IN mit IN_SYS verbunden: entspricht Datenblatt 8.3.11 und Tab. 5-1. Ohne externen FET gibt es keine Rückstromsperre; das ist in `POWER_STAGE.md` dokumentiert.
- Abblockung: je 100 nF/100 V am Eingang, 1 µF/100 V am Ausgang (Mindestwert 0,1 µF).
- **A3-16**: FLT ist ein Open-Drain-Ausgang gegen Masse, belastbar bis 67 V unabhängig von der Versorgung (Tab. 6.1, Fig. 8-1). 10 kΩ nach 3,3 V: Low-Pegel höchstens 42 mV, Strom 0,33 mA (zulässig 10 mA), High-Pegel 2 mV unter 3,3 V. Fehlt `V3V3`, liegen 0 V an; es gibt keinen Pfad vom eFuse in die 3,3-V-Schiene.
- **A3-19**: Richtung richtig (Anode `BATT_N`, Kathode Wandlereingang), 100 V reichen gegenüber 50,8 V und der Klemmspannung von D2. Stoßstrom bei hartem Kurzschluss: mindestens 45 A, klingt mit 1 µH Zuleitung in etwa 50 µs ab; das ist weit weniger als der Nennstoß 50 A (Angabe der Änderungsliste, Datenblatt nicht abrufbar). Zum Ort siehe EW-02.

**Always-on-Domäne**
- `AON_3V3`: 3,343 V (3,193–3,498). Abfall an R200/R201: 2 V im Aus-Zustand, 6 V im Betrieb. Eingang von U15 bis 80 V (laut `WAKE_IO.md`), am Bus höchstens die Klemmspannung von D1.
- Startfenster U21: 5,033 s (4,80–5,27). Teilerverhältnis an DIV 0,4701 (0,4651–0,4750), Fenster für Code 7: 0,4375–0,5.
- U16: Einschalten 174 ms (139–212) nach Tastendruck; Zwangsabschaltung 6,5 s (4,1–9,5); Formeln wie in `WAKE_IO.md`.
- Erfassungsmaske U62: 3,3 ms (2,1–5,3).
- KILL-Pegel 3,04 V; `ESP_MAIN_HOLD` an U22 mindestens 2,36 V (Schwelle 2,0 V).
- U17/U26: 3,08 V (3,003–3,126), Verzögerung 200 ms (120–350). Siehe EW-06.
- Ruhestrom im Aus-Zustand bei 42 V, geschätzt 0,34 mA: Always-on etwa 0,20 mA (davon 71 µA durch R206, weil EN im Aus-Zustand low ist), Teiler des Hauptschalters 0,135 mA, U1 2,5 µA. Das sind rund 0,24 Ah in 30 Tagen, 1,4 % von 17,5 Ah. Die Ströme von U15 und U21 sind Annahmen.
- Kein Selbstanlauf nach BMS-Abschaltung oder Akkuwechsel: U17 hält `AON_RESET_N` 120–350 ms low, U25 sperrt, U18 verlangt erst ein Loslassen des Tasters. Erholt sich der Akku nach einer Unterspannungsabschaltung, bleibt U23 gesetzt und U16 aus.
- **A3-20** am Taster: Diode auf der Steckerseite von R205, 12 pF gegenüber 10 nF, Pegel unverändert.

**3,3-V-Regler und Pegel**
- U12: 0,2 A im Mittel ergeben 0,34 W (21 K bei 62,9 K/W), 0,5 A ergeben 0,85 W (53 K). Die Spitze des ESP32 beträgt 355 mA. Spannungsabfall höchstens 0,8 V bei 1 A, vorhanden sind mindestens 1,3 V. Kondensatoren: 10 µF am Eingang, 2 × 10 µF am Ausgang. Die Kühlfläche kommt mit A3-34.
- **A3-02**, R259 330 kΩ: Pegel an IO35 und an U53 2,93 V (2,58–3,07, untere Grenze mit 5 µA Leckstrom). Der ESP32 braucht höchstens 2,51 V, U53 höchstens 2,16 V. Der alte Wert 2,27 V war auch für U53 knapp.
- U60/U65 trennen im stromlosen Zustand bis 3,6 V; `AON_3V3` erreicht höchstens 3,498 V. Die 74LVC-Eingänge vertragen 5,5 V auch ohne Versorgung (I_off). `BUTTON_INT_N` ist Open-Drain an `V3V3`. Eine Rückspeisung über Signalleitungen habe ich nicht gefunden.
- DDR-30L-5: Eingang 18–75 V, schaltet ab höchstens 17 V ab (unter der eFuse-Schwelle), Isolation 4 kV, zulässige Lastkapazität 3300 µF (auf der Platine 1000 µF).

## Simulationen

Alle Skripte brauchen nur Python 3 und laufen in wenigen Sekunden. ngspice wurde nicht verwendet.

**(a) Zeitablauf** – `python3 sim_zeitablauf.py`, Ergebnis `ergebnisse_zeitablauf.json`, Ausgabe `lauf_zeitablauf.txt`.
- Jede Stufe mit min/typ/max; Grenzfälle und 20 000 Zufallsziehungen.
- Annahmen ohne Beleg: Hauptschalter 5/50/150 ms, Anlauf des 5-V-Wandlers 0,5- bis 2-fach des typischen Werts (120 + 85 ms), ESP32 bis zum Setzen der Selbsthaltung 0,15/0,4/1,0 s.

| Ereignis | min | typ | max |
|---|---|---|---|
| LTC2954 gibt frei, Startfenster beginnt | 0,14 s | 0,17 s | 0,21 s |
| `SW_RESET_N` high (3,3 V gut) | 0,37 s | 0,64 s | 1,14 s |
| ESP32 setzt `ESP_MAIN_HOLD` | 0,52 s | 1,04 s | 2,14 s |
| Abschalten ohne Selbsthaltung | 4,94 s | 5,21 s | 5,48 s |
| Zwangsabschaltung durch langes Drücken | 4,1 s | 6,5 s | 9,5 s |

- Reserve bis FW-10 (4,7 s nach Tastendruck): 2,56 s im ungünstigsten Fall. Der ESP32 darf bis zu 3,9 s zum Starten brauchen.
- Hängt der ESP32 mit gesetzter Selbsthaltung, bleibt der Roboter an, bis der Taster 4,1–9,5 s gehalten wird. Der Watchdog U51 sperrt nur Motion.
- Fällt die 3,3-V-Versorgung nach dem Start, schaltet die Latch sofort ab; ein Wiederanlauf braucht einen neuen Tastendruck.
- Mit dem Störimpuls aus EW-01 fällt der Hauptschalter 0,37–1,14 s nach dem Tastendruck wieder ab.

**(b) eFuse-Rampe** – `python3 sim_efuse_rampe.py`, Ergebnis `ergebnisse_efuse_rampe.json`, Ausgabe `lauf_efuse_rampe.txt`.
- Modell: Rampe mit Steilheit aus dem Datenblatt, Begrenzung auf 1 × I_OL, Wärmemodell aus Fig. 6-18 abgelesen und angepasst (Abweichung bis 18 %), thermische Regelung bei 145 °C mit Zeitgrenze 2,54 s.
- Nicht modelliert: Zuleitung, Einbruch der Busspannung, Sanftanlauf des Wandlers. Eingang fest 42 V.

| Eingangskapazität | 25 °C, typisch: Spitze / Dauer / T_J | 60 °C, steilste Rampe: Spitze / Dauer / T_J |
|---|---|---|
| 100 µF | 0,23 A / 17,6 ms / 42 °C | 0,28 A / 14,4 ms / 79 °C |
| 470 µF | 1,07 A / 17,6 ms / 107 °C | 1,30 A / 17,2 ms / 136 °C, Regelung greift |
| 1000 µF | 2,27 A (U4: 1,98 A) / 30 ms / 145 °C, Regelung | 2,77 A (U4: 2,14 A) / 68 ms |
| 2200 µF | begrenzt / 119 ms | begrenzt / 241 ms |
| 10 000 µF | begrenzt / 1,06 s | begrenzt / 1,81 s (Zeitgrenze mindestens 2,3 s) |

- Reine Kapazitäten bis 10 mF laden ohne Abschaltung. Die Energie im FET ist ½·C·U²: 0,88 J bei 1000 µF, 1,94 J bei 2200 µF.
- DDR-30L-5 (Eingangskapazität aus der Haltezeit auf rund 625 µF geschätzt, Start nach 120 ms): 1,42–1,73 A, 18–24 ms, in Ordnung.
- PC-Wandler als Konstantleistungslast ab 8 V: siehe EW-03.

## Nicht geprüft

- **LTC2954, LT3014B, LTC6993:** Datenblätter nicht abrufbar. Nicht selbst nachgelesen sind: Entprell- und Sperrzeiten, Verhalten von KILL und EN beim langen Drücken, Wiedereinschaltsperre, Grenzwerte (80 V an U15), Ruheströme. Die Zeitablaufsimulation steht insoweit auf den Angaben in `WAKE_IO.md`.
- **PMEG10020ELR, BSS138BK, TPD1E10B06:** Stoßstrom, Sperrstrom bei Wärme und Leckstrom nicht aus dem Datenblatt belegt.
- **LM74930 FLT bei EN low** und die Zeit bis zur Freigabe nach dem Einschalten gegenüber der Maske 2,1–5,3 ms: gehört zum Hauptschalter, hier nicht geprüft.
- **TPS26631 ohne externen Sperr-FET:** Ob der interne FET bei Rückstrom abschaltet und welchen Strom die Body-Diode bei einem Buskurzschluss verträgt, geht aus dem Datenblatt nicht hervor.
- **PC-Wandler:** Typ, Eingangskapazität, Einschaltschwelle und Anlauf unbekannt.
- **Layout:** Nur Bauteillagen aus der A2-Platine gelesen; Bahnlängen, Kapazitäten und Induktivitäten in EW-02 und EW-05 sind Schätzungen.
- **Stückliste:** nicht gegen die Netzliste abgeglichen.
- **Ruhestrom:** Eingang des INA228 und Leckstrom von D1 nicht eingerechnet.
- **Startzeit des ESP32:** Annahme, keine Firmware vorhanden.
