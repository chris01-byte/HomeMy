# Messliste Rev A5

Erzeugt von `werkzeuge/a5_unterlagen.py messliste` aus Schaltplan und Platine; nicht von Hand ändern. Gehört zu [PRUEFSTAND_ANLEITUNG.md](PRUEFSTAND_ANLEITUNG.md) und [WARTUNG.md](WARTUNG.md). Alle Werte sind gerechnet, noch keiner ist gemessen.

`R29.1` heißt Bauteil `R29`, Lötfläche 1. Die Lage steht in mm von der linken oberen Ecke (Oberseite, wie in der Bestückungszeichnung); bei kleinen Teilen steht dahinter, welche der beiden Lötflächen gemeint ist.

## 1. Stromlose Widerstände

Alles abgezogen, auch `J12`, `J14`, `J15`, `J20` und `J22`. Rote Spitze an den ersten Kontakt, schwarze an den zweiten. Liegt ein Wert zu niedrig, die Spitzen tauschen; der höhere Wert zählt, weil Halbleiter die Anzeige senken können. Ohne Angabe einer Toleranz ist alles zwischen der Hälfte und 105 % des Sollwerts gut. Bei Verbindungen den Widerstand der Messleitungen abziehen. Der erste Satz Messwerte ist der Vergleich für alle späteren Messungen.

### Kurzschlüsse der Versorgungen

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W1 | `J1.1` | `J2.1` | Akkueingang | über 100 kΩ (gerechnet 310 kΩ) | 16 \| 46 | |
| W2 | `TP6` | `TP15` | Systembus | über 10 kΩ (gerechnet 29,8 kΩ) | 118 \| 80 | |
| W3 | `TP10` | `TP15` | Motion-Bus, `J12` abgezogen | über 5 kΩ (gerechnet 15,2 kΩ) | 220 \| 155 | |
| W4 | `TP47` | `TP15` | Räder und Lift, `J7` und `J8` abgezogen | über 5 kΩ (gerechnet 10,4 kΩ) | 268 \| 62 | |
| W5 | `J9.1` | `J9.2` | Abgang PC | über 20 kΩ (gerechnet 147 kΩ) | 11 \| 159 | |
| W6 | `J10.1` | `J10.2` | Abgang 5-V-Wandler | über 20 kΩ (gerechnet 147 kΩ) | 11 \| 185 | |
| W7 | `TP13` | `TP16` | 5 V | über 1 kΩ | 107 \| 157 | |
| W8 | `TP14` | `TP16` | 3,3 V | über 1 kΩ (gerechnet 22,6 kΩ) | 196 \| 201 | |
| W9 | `TP17` | `TP16` | Dauerversorgung | über 10 kΩ (gerechnet 197 kΩ) | 91 \| 213 | |
| W10 | `TP27` | `TP46` | 10 V Chopper | über 5 kΩ (gerechnet 47,9 kΩ) | 188 \| 172 | |
| W11 | `TP28` | `TP46` | Referenz Chopper | über 3 kΩ (gerechnet 13,4 kΩ) | 198 \| 187 | |
| W12 | `C300.1` | `TP46` | Eingang des 10-V-Reglers | über 5 kΩ | 224 \| 167, unten | |
| W13 | `TP5` | `TP15` | Source Hauptschalter | über 100 kΩ | 84 \| 64 | |
| W14 | `TP9` | `TP15` | Source Motion-Schalter | über 100 kΩ | 163 \| 60 | |

### Massen und Shunts

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W15 | `TP16` | `TP15` | Logikmasse (`NT9`) | höchstens 0,1 Ω | 146 \| 185 | |
| W16 | `TP46` | `TP15` | Chopper-Masse (`NT10`) | höchstens 0,1 Ω | 209 \| 179 | |
| W17 | `J4.1` | `TP15` | Rückleiter linker Arm | höchstens 0,1 Ω | 259 \| 54 | |
| W18 | `J6.1` | `TP15` | Rückleiter rechter Arm | höchstens 0,1 Ω | 259 \| 86 | |
| W19 | `J7.2` | `TP15` | Rückleiter Antrieb | höchstens 0,1 Ω | 269 \| 103 | |
| W20 | `J8.2` | `TP15` | Rückleiter Lift | höchstens 0,1 Ω | 269 \| 129 | |
| W21 | `J9.2` | `TP15` | Rückleiter PC | höchstens 0,1 Ω | 11 \| 164 | |
| W22 | `J10.2` | `TP15` | Rückleiter 5-V-Wandler | höchstens 0,1 Ω | 11 \| 190 | |
| W23 | `J11.2` | `TP15` | Rückleiter 5 V | höchstens 0,1 Ω | 11 \| 216 | |
| W24 | `J16.3` | `TP16` | CAN-Masse | 100 Ω ±3 % | 36 \| 252 | |
| W25 | `J17.3` | `TP16` | CAN-Masse, zweiter Stecker | 100 Ω ±3 % | 51 \| 252 | |
| W26 | `J16.4` | `TP16` | Schirm | 1 MΩ | 37 \| 252 | |
| W27 | `TP1` | `TP2` | Shunt `RSH1` | höchstens 0,1 Ω | 29 \| 56 | |
| W28 | `TP3` | `TP2` | Messleitung `RSH1` | 10 kΩ ±3 % | 49 \| 101 | |
| W29 | `TP4` | `TP2` | Messleitung `RSH1` | 10 kΩ ±3 % | 40 \| 101 | |
| W30 | `TP7` | `TP6` | Messleitung `RSH2` | 10 kΩ ±3 % | 134 \| 100 | |
| W31 | `TP8` | `TP6` | Messleitung `RSH2` | 10 kΩ ±3 % | 143 \| 86 | |

### Hauptschalter `U1`

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W32 | `R22.1` | `TP15` | Überstromschwelle | 15 kΩ ±3 % | 61 \| 109, links | |
| W33 | `TP20` | `TP15` | Zeitglied; Anzeige steigt langsam, 20 s warten | 100 kΩ ±3 % | 64 \| 113 | |
| W34 | `R25.2` | `TP15` | Unterspannung; 5 s warten | 10 kΩ ±3 % | 59 \| 95, oben | |
| W35 | `R27.2` | `TP15` | Überspannung | 9,92 kΩ ±3 % | 53 \| 95, oben | |
| W36 | `R29.1` | `TP15` | Einschaltleitung | 13 kΩ ±3 % | 65 \| 107, unten | |
| W37 | `C4.1` | `TP2` | Messwiderstand Überstrom | 49,9 Ω ±3 % | 70 \| 99, links | |
| W38 | `C5.1` | `TP2` | Messwiderstand Kurzschluss | 3,65 kΩ ±3 % | 74 \| 101, unten | |
| W39 | `R504.2` | `TP2` | Versorgung `U1` | 100 Ω ±3 % | 61 \| 99, rechts | |
| W40 | `R1.2` | `TP5` | Gate `Q1`–`Q3` | 3,33 MΩ | 67 \| 38, oben | |
| W41 | `R4.2` | `TP5` | Gate `Q4`–`Q6` | 3,33 MΩ | 83 \| 21, oben | |

### Motion-Schalter `U2`, `U5`

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W42 | `R31.1` | `TP15` | Überstromschwelle | 39,7 kΩ ±3 % | 162 \| 104, unten | |
| W43 | `TP24` | `TP15` | Zeitglied; 10 s warten | 100 kΩ ±3 % | 166 \| 113 | |
| W44 | `R35.2` | `TP15` | Unterspannung `U2`; 5 s warten | 9,63 kΩ ±3 % | 155 \| 91, oben | |
| W45 | `R62.2` | `TP15` | Unterspannung `U5` | 9,63 kΩ ±3 % | 203 \| 95, oben | |
| W46 | `TP25` | `TP15` | Strommessung | 7,5 kΩ ±3 % | 183 \| 122 | |
| W47 | `R30.2` | `TP6` | Messwiderstand Überstrom | 105 Ω ±3 % | 179 \| 98, oben | |
| W48 | `R32.2` | `TP6` | Messwiderstand Kurzschluss | 2,74 kΩ ±3 % | 179 \| 92, oben | |
| W49 | `R502.2` | `TP6` | Filter | 4,7 Ω ±3 % | 177 \| 97, oben | |
| W50 | `R503.2` | `TP6` | Filter | 4,7 Ω ±3 % | 182 \| 99, links | |
| W51 | `R418.2` | `TP6` | Versorgung `U2` | 100 Ω ±3 % | 172 \| 90, rechts | |
| W52 | `R39.1` | `TP15` | Eingang von `U2` | 16,7 kΩ ±10 % | 161 \| 98, unten | |
| W53 | `R34.1` | `R34.2` | Rampenwiderstand | 180 kΩ | 176 \| 110, links | |
| W54 | `R400.1` | `TP15` | Rampenglied | 4,7 kΩ ±3 % | 189 \| 103, oben | |
| W55 | `R7.2` | `TP9` | Gate `Q7`–`Q10` | 2,5 MΩ | 162 \| 43, oben | |
| W56 | `R521.2` | `TP22` | Meldeleitung | 1 kΩ ±3 % | 173 \| 104, links | |
| W57 | `R520.2` | `TP23` | Meldeleitung | 1 kΩ ±3 % | 168 \| 106, oben | |

### Schalter für Räder und Lift `U601`, `U602`

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W58 | `C612.1` | `TP10` | Messwiderstand Überstrom | 105 Ω ±3 % | 224 \| 85, oben | |
| W59 | `C613.1` | `TP10` | Messwiderstand Kurzschluss | 2,74 kΩ ±3 % | 225 \| 82, links | |
| W60 | `R607.2` | `TP10` | Filter | 4,7 Ω ±3 % | 227 \| 84, oben | |
| W61 | `R608.2` | `TP10` | Filter | 4,7 Ω ±3 % | 233 \| 81, unten | |
| W62 | `R602.2` | `TP10` | Versorgung `U601` | 100 Ω ±3 % | 222 \| 79, rechts | |
| W63 | `R611.1` | `TP15` | Überstromschwelle | 39,7 kΩ ±3 % | 217 \| 95, links | |
| W64 | `R612.1` | `TP15` | Zeitglied; 2 s warten | 100 kΩ ±3 % | 217 \| 91, links | |
| W65 | `R613.1` | `TP15` | Strommonitor | 10 kΩ ±3 % | 217 \| 98, links | |
| W66 | `R615.1` | `TP15` | Unterspannung | 9,6 kΩ ±3 % | 217 \| 79, rechts | |
| W67 | `R604.1` | `TP15` | Rampenglied | 4,7 kΩ ±3 % | 226 \| 75, links | |
| W68 | `R603.1` | `R603.2` | Rampenwiderstand | 100 kΩ | 222 \| 91, oben | |
| W69 | `R605.2` | `TP47` | Gate `Q601` | 1 MΩ | 221 \| 66, oben | |
| W70 | `R618.2` | `TP49` | Meldeleitung | 1 kΩ ±3 % | 217 \| 100, links | |
| W71 | `R624.1` | `TP16` | Spannungsteiler | 6,76 kΩ ±3 % | 262 \| 97, rechts | |
| W72 | `TP48` | `TP16` | `DRIVE_GATE_EN` | 9,17 kΩ ±10 % | 231 \| 98 | |
| W73 | `R617.1` | `TP48` | Eingang von `U601` | 9,17 kΩ ±10 % | 223 \| 98, links | |
| W74 | `R619.1` | `TP16` | `ESP_DRIVE_REQUEST` | 100 kΩ ±10 % | 209 \| 200, rechts | |
| W75 | `R628.1` | `TP41` | Freigabespeicher zu `U602` | 9,3 kΩ ±10 % | 209 \| 202, rechts | |
| W76 | `R629.1` | `TP42` | Stopp-Schleife zu `U602` | 9,3 kΩ ±10 % | 216 \| 198, links | |
| W77 | `TP49` | `TP14` | Pull-up | 10 kΩ ±10 % | 233 \| 93 | |
| W78 | `R625.1` | `TP16` | `DRIVE_BUS_ADC` | 100 kΩ ±10 % | 261 \| 219, links | |

### Elektronische Sicherungen `U3`, `U4`

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W79 | `R40.1` | `TP15` | Stromgrenze PC | 3,09 kΩ ±3 % | 36 \| 184, unten | |
| W80 | `R50.1` | `TP15` | Stromgrenze 5 V | 9,09 kΩ ±3 % | 86 \| 184, unten | |
| W81 | `R41.2` | `TP15` | Unterspannung PC | 9,46 kΩ ±3 % | 27 \| 170, oben | |
| W82 | `R51.2` | `TP15` | Unterspannung 5 V | 9,46 kΩ ±3 % | 77 \| 170, oben | |
| W83 | `R43.2` | `TP15` | Überspannung PC | 9,77 kΩ ±3 % | 23 \| 170, oben | |
| W84 | `R53.2` | `TP15` | Überspannung 5 V | 9,77 kΩ ±3 % | 73 \| 170, oben | |
| W85 | `R45.2` | `TP15` | Freigabe PC | 91,2 kΩ | 24 \| 184, oben | |
| W86 | `R55.2` | `TP15` | Freigabe 5 V | 91,2 kΩ | 74 \| 184, oben | |
| W87 | `R47.2` | `TP15` | Meldung PC | 10 kΩ ±3 % | 50 \| 170, oben | |
| W88 | `R57.2` | `TP15` | Meldung 5 V | 10 kΩ ±3 % | 100 \| 170, oben | |

### Bremschopper

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W89 | `R300.2` | `TP46` | 10-V-Regler | 9,49 kΩ ±3 % | 214 \| 171, oben | |
| W90 | `R302.2` | `TP46` | Einschaltschwelle, oben | 10,7 kΩ ±3 % | 187 \| 167, rechts | |
| W91 | `R303.2` | `TP46` | Einschaltschwelle | 9,44 kΩ ±3 % | 182 \| 171, oben | |
| W92 | `R308.2` | `TP46` | 46-V-Abschaltung | 9,5 kΩ ±3 % | 166 \| 176, oben | |
| W93 | `R312.2` | `TP46` | Temperaturgrenze | 9,14 kΩ ±3 % | 184 \| 186, rechts | |
| W94 | `R314.2` | `TP46` | Fühlerbruch | 14,1 kΩ ±3 % | 190 \| 186, oben | |
| W95 | `J14.1` | `TP46` | Fühlereingang, Fühler abgezogen | 23,4 kΩ ±3 % | 269 \| 212 | |
| W96 | `R325.2` | `TP46` | Referenzüberwachung | 20,9 kΩ ±3 % | 214 \| 190, oben | |
| W97 | `R328.2` | `TP46` | Bereitschaft | 8,28 kΩ ±3 % | 207 \| 204, rechts | |
| W98 | `TP26` | `TP46` | Gate `Q40` | 46,2 kΩ ±3 % | 231 \| 166 | |
| W99 | `R307.2` | `TP46` | Chopper-Anforderung | 57,9 kΩ ±10 % | 170 \| 170, oben | |
| W100 | `R318.2` | `TP46` | Sperrleitung | 57,9 kΩ ±10 % | 236 \| 164, unten | |
| W101 | `R316.2` | `TP46` | Temperaturfreigabe | 48,7 kΩ ±10 % | 170 \| 187, oben | |
| W102 | `R330.2` | `TP46` | Bereitschaft | 148 kΩ ±10 % | 198 \| 206, rechts | |

### Stopp-Schleife und Freigabe

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W103 | `J22.1` | `TP14` | Speisung der Schleife | 120 Ω ±3 % | 165 \| 252 | |
| W104 | `J22.3` | `TP16` | Rückleitung der Schleife; 5 s warten | 1,61 kΩ ±3 % | 173 \| 252 | |
| W105 | `TP42` | `TP16` | `MOTION_PERMIT` | 25,4 kΩ ±10 % | 164 \| 238 | |
| W106 | `R402.2` | `TP16` | Rücklesung | 10,9 kΩ ±10 % | 200 \| 228, rechts | |
| W107 | `R511.1` | `TP16` | `MOTION_LOCAL_OK` | 33 kΩ ±10 % | 175 \| 207, rechts | |
| W108 | `R512.1` | `TP16` | `MOTION_FAULTS_OK` | 33 kΩ ±10 % | 173 \| 209, rechts | |
| W109 | `R507.1` | `TP16` | `MOTION_CLEAR_N` | 34 kΩ ±10 % | 189 \| 210, links | |
| W110 | `R507.2` | `TP16` | Löscheingang `U27` | 33 kΩ ±10 % | 191 \| 210, rechts | |
| W111 | `TP41` | `TP16` | `MOTION_ARMED` | 25,4 kΩ ±10 % | 179 \| 242 | |
| W112 | `TP21` | `TP16` | `MOTION_GATE_EN` | 9,17 kΩ ±10 % | 203 \| 111 | |
| W113 | `TP43` | `TP16` | Watchdog-Ausgang | 27,8 kΩ ±10 % | 170 \| 240 | |
| W114 | `TP34` | `TP16` | Setzimpuls | 100 kΩ ±10 % | 215 \| 211 | |
| W115 | `R234.1` | `TP16` | Anforderung | 100 kΩ ±10 % | 183 \| 228, unten | |
| W116 | `R236.1` | `TP16` | Watchdog-Puls | 100 kΩ ±10 % | 218 \| 242, unten | |
| W117 | `TP22` | `TP14` | Pull-up | 10 kΩ ±10 % | 180 \| 198 | |
| W118 | `TP23` | `TP14` | Pull-up | 47 kΩ ±10 % | 187 \| 201 | |
| W119 | `TP29` | `TP14` | Pull-up | 10 kΩ ±10 % | 194 \| 196 | |
| W120 | `TP30` | `TP14` | Pull-up | 10 kΩ ±10 % | 221 \| 220 | |

### Taster, Wecken, ESP32

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W121 | `J20.1` | `J20.2` | Tasterleitung | 208 kΩ | 83 \| 252 | |
| W122 | `TP18` | `TP16` | `AON_WAKE_EN` | 8,15 kΩ ±10 % | 126 \| 181 | |
| W123 | `R534.2` | `TP18` | Weckleitung zu `U50` | 1 kΩ ±3 % | 182 \| 207, links | |
| W124 | `R538.2` | `TP18` | Weckleitung zu `U54` | 1 kΩ ±3 % | 185 \| 236, oben | |
| W125 | `TP45` | `TP16` | `WAKE_RAW_EN` | 22 kΩ ±10 % | 130 \| 226 | |
| W126 | `R262.2` | `TP16` | Startmaske | 26,7 kΩ ±10 % | 88 \| 199, oben | |
| W127 | `R517.1` | `TP16` | Startfenster | 22 kΩ ±10 % | 107 \| 216, unten | |
| W128 | `R208.1` | `TP16` | Zeit des Startfensters | 120 kΩ ±10 % | 90 \| 235, rechts | |
| W129 | `R515.1` | `TP16` | `AON_RESET_N` | 22 kΩ ±10 % | 145 \| 226, rechts | |
| W130 | `R516.1` | `TP16` | `PB_PRESSED` | 22 kΩ ±10 % | 61 \| 211, oben | |
| W131 | `R509.1` | `TP16` | Setzleitung Hauptfehler | 34 kΩ ±10 % | 130 \| 214, links | |
| W132 | `R509.2` | `TP16` | Setzeingang `U23` | 33 kΩ ±10 % | 132 \| 214, rechts | |
| W133 | `R213.2` | `TP16` | `WAKE_KILL` | 100 kΩ ±10 % | 117 \| 222, rechts | |
| W134 | `TP33` | `TP16` | `ESP_MAIN_HOLD` | 52,4 kΩ ±10 % | 216 \| 256 | |
| W135 | `TP44` | `TP16` | `SW_RESET_N` | 9,1 kΩ ±10 % | 144 \| 196 | |
| W136 | `R218.2` | `TP16` | `ESP_CHIP_EN` | 9,91 kΩ ±10 % | 259 \| 234, links | |
| W137 | `TP19` | `TP17` | Pull-up `MAIN_FAULT_N` | 10 kΩ ±10 % | 143 \| 190 | |
| W138 | `R202.2` | `TP16` | Regler der Dauerversorgung | 89,5 kΩ ±3 % | 38 \| 200, rechts | |
| W139 | `R201.2` | `TP2` | Vorwiderstand der Dauerversorgung | 9,98 kΩ ±3 % | 22 \| 199, oben | |
| W140 | `R206.2` | `TP16` | Freigabe des Taster-Bausteins | 224 kΩ | 77 \| 223, oben | |
| W141 | `R526.2` | `R527.2` | Fühlerleitungen `TH20` gegen `TH21` | 36,5 kΩ ±10 % | 230 \| 237, rechts | |

### Kein Durchgang zwischen Nachbarn

| Nr. | rot | schwarz | was | Soll | Lage rot | Ist |
|---|---|---|---|---|---|---|
| W142 | `TP13` | `TP14` | 5 V gegen 3,3 V | über 10 kΩ | 107 \| 157 | |
| W143 | `TP24` | `C13.1` | Zeitglied gegen Temperaturdiode: Schluss nimmt den Überstromschutz | über 100 kΩ | 166 \| 113 | |
| W144 | `R4.1` | `TP6` | Gate der Rückstromsperre gegen Systembus | über 100 kΩ | 83 \| 22, unten | |
| W145 | `C2.1` | `C2.2` | Ladungspumpe `U1` | über 100 kΩ | 71 \| 95, links | |
| W146 | `C2.1` | `TP6` | Ladungspumpe `U1` gegen Systembus | über 100 kΩ | 71 \| 95, links | |
| W147 | `C9.1` | `TP9` | Bootstrap-Kondensatoren | über 100 kΩ | 178 \| 104, links | |
| W148 | `C29.1` | `R34.2` | Bootstrap gegen Gate | über 100 kΩ | 178 \| 107, links | |
| W149 | `J12.2` | `TP15` | Drain `Q40`, Plus an `J12.2` | über 100 kΩ | 269 \| 155 | |
| W150 | `J20.1` | `TP14` | Tasterleitung gegen 3,3 V | über 10 kΩ | 83 \| 252 | |
| W151 | `J16.1` | `J16.2` | CAN ohne Abschluss | über 10 kΩ | 33 \| 252 | |
| W152 | `C608.1` | `TP47` | Bootstrap-Kondensator `U601` | über 100 kΩ | 226 \| 90, links | |
| W153 | `C608.1` | `R603.2` | Bootstrap gegen Gate `Q601` | über 100 kΩ | 226 \| 90, links | |

## 2. Diodentests

Messgerät im Diodentest, stromlos, `J12` abgezogen.

| Nr. | rot (+) | schwarz (−) | Soll | was | Lage rot | Ist |
|---|---|---|---|---|---|---|
| DT1 | `TP5` | `TP2` | 0,3 bis 0,6 V | `Q1`–`Q3`: umgekehrt offen; nahe 0 V in beiden Richtungen heißt verdreht | 84 \| 64 | |
| DT2 | `TP5` | `TP6` | 0,3 bis 0,6 V | `Q4`–`Q6`, umgekehrt offen | 84 \| 64 | |
| DT3 | `TP9` | `TP6` | 0,3 bis 0,6 V | `Q7`, `Q8`, umgekehrt offen | 163 \| 60 | |
| DT4 | `TP9` | `TP10` | 0,3 bis 0,6 V | `Q9`, `Q10`, umgekehrt offen | 163 \| 60 | |
| DT5 | `J12.2` | `J12.1` | 0,2 bis 0,4 V | `D63`; 0 V heißt Kurzschluss, offen heißt verdreht oder nicht verbunden | 269 \| 155 | |
| DT6 | `C13.1` | `TP15` | 0,5 bis 0,8 V | `Q11`, Temperaturdiode; 0 V nimmt den Übertemperaturschutz von `U2` | 166 \| 109, unten | |
| DT7 | `TP15` | `TP10` | 0,3 bis 0,7 V | `D60` und Rückwege; umgekehrt kein Durchgang | 104 \| 124 | |
| DT8 | `R322.2` | `D65.2` | 1,0 bis 1,3 V | Optokoppler `U34` | 161 \| 207, rechts | |
| DT9 | `R323.2` | `Q42.3` | 1,0 bis 1,3 V | Optokoppler `U35` | 161 \| 187, rechts | |
| DT10 | `TP26` | `TP46` | über 1 V oder offen | `D62`; verdreht 0,6 bis 0,7 V | 231 \| 166 | |
| DT11 | `TP5` | `C2.2` | 0,2 bis 0,4 V | `D503`; umgekehrt höherer Wert. Verdreht stünde der Systembus auch ausgeschaltet unter Spannung | 84 \| 64 | |
| DT12 | `TP10` | `C300.1` | 0,5 bis 0,7 V | `D504`; umgekehrt höherer Wert | 220 \| 155 | |
| DT13 | `D65.2` | `D65.1` | 0,5 bis 0,7 V | `D65` | 162 \| 200, oben | |
| DT14 | `D66.2` | `D66.1` | 0,5 bis 0,7 V | `D66` | 166 \| 200, oben | |
| DT15 | `TP9` | `R7.1` | 0,6 bis 0,8 V | `D415`, Gate-Klemmung des Motion-Schalters | 163 \| 60 | |
| DT16 | `TP47` | `TP10` | 0,3 bis 0,6 V | `Q601`, umgekehrt offen; 0 V in beiden Richtungen heißt durchlegiert | 268 \| 62 | |
| DT17 | `TP15` | `TP47` | 0,3 bis 0,7 V | `D601`; umgekehrt kein Durchgang | 104 \| 124 | |

## 3. Messen am offenen Gerät

Wo „Draht mit 10 kΩ“ steht: vor dem ersten Einschalten spannungsfrei einen bedrahteten Widerstand 10 kΩ, 0,25 W unmittelbar an die Lötfläche löten und nur an seinem freien Ende messen. Ein Abrutscher bleibt dann ohne Folge. Ohne Hinweis darf der Messpunkt direkt berührt werden.

| Kontakt | Signal | Bedeutung | Hinweis | Lage |
|---|---|---|---|---|
| `TP1` | `BATT_FUSED_P` | Akku plus nach dem Kabelschuh |  | 29 \| 56 |
| `TP2` | `BATT_SENSED_P` | Akku plus hinter `RSH1` | Akkuspannung hier gegen `TP15` messen, nicht an `TP3` | 58 \| 90 |
| `TP3` | `MAIN_KELVIN_P_TP` | Messleitung `RSH1`, Akkuseite | 10 kΩ eingebaut | 49 \| 101 |
| `TP4` | `MAIN_KELVIN_N_TP` | Messleitung `RSH1`, Schalterseite | 10 kΩ eingebaut | 40 \| 101 |
| `TP5` | `MAIN_COMMON` | Source des Hauptschalters | an 42 V | 84 \| 64 |
| `TP6` | `SYS_BUS_P` | Systembus | an 42 V | 118 \| 80 |
| `TP7` | `MOTION_KELVIN_P_TP` | Messleitung `RSH2`, Systembus | 10 kΩ eingebaut | 134 \| 100 |
| `TP8` | `MOTION_KELVIN_N_TP` | Messleitung `RSH2`, Motion-Seite | 10 kΩ eingebaut | 143 \| 86 |
| `TP9` | `MOTION_COMMON` | Source des Motion-Schalters | an 42 V; Draht mit 10 kΩ | 163 \| 60 |
| `TP10` | `MOTION_BUS_P` | Motion-Bus | an 42 V | 220 \| 155 |
| `TP11` | `PC_BUCK_IN_P` | Abgang PC hinter `U3` | 2,6 mm neben dem Systembus: unter Spannung an `J9` messen | 40 \| 169 |
| `TP12` | `LOGIC_BUCK_IN_P` | Abgang 5-V-Wandler hinter `U4` |  | 91 \| 191 |
| `TP13` | `V5V` | 5 V |  | 107 \| 157 |
| `TP14` | `V3V3` | 3,3 V | Draht mit 10 kΩ | 196 \| 201 |
| `TP15` | `BATT_N` | Minus, Bezug für alles am Akku und an den Bussen | Drahtbügel für Masseklemmen | 104 \| 124 |
| `TP16` | `LOGIC_GND` | Logikmasse | Drahtbügel für Masseklemmen | 146 \| 185 |
| `TP17` | `AON_3V3` | Dauerversorgung |  | 91 \| 213 |
| `TP18` | `AON_WAKE_EN` | Weckfreigabe des Hauptschalters |  | 126 \| 181 |
| `TP19` | `MAIN_FAULT_N` | Fehlermeldung Hauptschalter (low = Fehler) | Leitung ist hochohmig: Tastkopf 10:1 | 143 \| 190 |
| `TP20` | `MAIN_TMR` | Zeitglied Überstrom Hauptschalter | 2,4 mm neben `R22` | 64 \| 113 |
| `TP21` | `MOTION_GATE_EN` | Freigabe Motion-Gate (high = offen) |  | 203 \| 111 |
| `TP22` | `MOTION_FLT_N` | Fehler Motion-Gate (low = Fehler) |  | 180 \| 198 |
| `TP23` | `MOTION_TEMP_FLT_N` | Übertemperatur Motion-Gate (low = Fehler) |  | 187 \| 201 |
| `TP24` | `MOTION_TMR` | Zeitglied Überstrom Motion-Gate | 2,6 mm neben `C13` | 166 \| 113 |
| `TP25` | `MOTION_IMON_INPUT` | Motion-Strom, rund 10 mV/A |  | 183 \| 122 |
| `TP26` | `CHOP_GATE` | Gate des Brems-MOSFET `Q40` | gegen `TP46` | 231 \| 166 |
| `TP27` | `CHOP_10V` | 10 V der Chopper-Steuerung | gegen `TP46` | 188 \| 172 |
| `TP28` | `CHOP_REF2V5` | Referenz 2,5 V | gegen `TP46`; nie zugleich mit `TP29` berühren | 198 \| 187 |
| `TP29` | `CHOP_FAULT_N` | Fehler Chopper (low = Fehler) |  | 194 \| 196 |
| `TP30` | `CHOP_ACTIVE_N` | Chopper schaltet (low) | Draht mit 10 kΩ | 221 \| 220 |
| `TP33` | `ESP_MAIN_HOLD` | Selbsthaltung (high = halten) |  | 216 \| 256 |
| `TP34` | `ESP_MOTION_RESET` | Setzimpuls der Freigabe | Draht mit 10 kΩ | 215 \| 211 |
| `TP37` | `PC_EFUSE_FAULT_N` | Fehler PC-Sicherung (low = Fehler) |  | 47 \| 187 |
| `TP38` | `PC_EFUSE_PGOOD` | PC-Abgang in Ordnung | nur mit 10 kΩ nach `TP14` ablesbar | 42 \| 182 |
| `TP39` | `LOGIC_EFUSE_FAULT_N` | Fehler 5-V-Abgang | nur mit 10 kΩ nach `TP14` ablesbar | 103 \| 181 |
| `TP40` | `LOGIC_EFUSE_PGOOD` | 5-V-Abgang in Ordnung | nur mit 10 kΩ nach `TP14` ablesbar | 90 \| 170 |
| `TP41` | `MOTION_ARMED` | Freigabespeicher gesetzt (high) |  | 179 \| 242 |
| `TP42` | `MOTION_PERMIT` | Stopp-Schleife geschlossen (high) |  | 164 \| 238 |
| `TP43` | `ESP_WDO_N` | Hardware-Watchdog (low = ausgelöst) |  | 170 \| 240 |
| `TP44` | `SW_RESET_N` | 3,3 V in Ordnung (high) |  | 144 \| 196 |
| `TP45` | `WAKE_RAW_EN` | Ausgang des Taster-Bausteins |  | 130 \| 226 |
| `TP46` | `CHOP_GND` | Masse der Chopper-Steuerung |  | 209 \| 179 |
| `TP47` | `DRIVE_BUS_P` | Spannung an Rädern und Lift | an 42 V | 268 \| 62 |
| `TP48` | `DRIVE_GATE_EN` | Freigabe des Schalters für Räder und Lift (high = ein) |  | 231 \| 98 |
| `TP49` | `DRIVE_FLT_N` | Fehler dieses Schalters (low = Fehler) |  | 233 \| 93 |
| `R1.1` | `MAIN_HGATE` | Gate `Q1`–`Q3` | gegen `TP5`; Draht mit 10 kΩ | 67 \| 39, unten |
| `R4.1` | `MAIN_DGATE` | Gate `Q4`–`Q6` (Rückstromsperre) | gegen `TP5`; Draht mit 10 kΩ | 83 \| 22, unten |
| `R7.1` | `MOTION_GATE_DRIVE` | Gate Motion-Schalter | gegen `TP9`; Draht mit 10 kΩ | 162 \| 44, unten |
| `C29.1` | `MOTION_BST` | Bootstrap-Spannung Motion-Schalter | gegen `TP9`; nur über angelöteten Draht mit 10 kΩ, daneben liegt das Gate | 178 \| 107, links |
| `R29.1` | `MAIN_EN` | Einschaltleitung Hauptschalter | Sperrdraht nach `TP15` in Stufe 2 | 65 \| 107, unten |
| `R517.1` | `STARTUP_GRANT` | Startfenster |  | 107 \| 216, unten |
| `R213.2` | `WAKE_KILL` | Abschalteingang des Taster-Bausteins |  | 117 \| 222, rechts |
| `R236.1` | `ESP_WDI` | Puls des ESP32 an den Watchdog |  | 218 \| 242, unten |
| `R234.1` | `ESP_MOTION_REQUEST` | Anforderung des ESP32 |  | 183 \| 228, unten |
| `C4.1` | `MAIN_CS_P` | Strommessung `U1`, Überstrom |  | 70 \| 99, links |
| `C4.2` | `MAIN_KELVIN_N` | Bezug dazu |  | 72 \| 99, rechts |
| `C5.1` | `MAIN_ISCP` | Strommessung `U1`, Kurzschluss |  | 74 \| 101, unten |
| `C5.2` | `MAIN_KELVIN_N` | Bezug dazu |  | 74 \| 99, oben |
| `C11.1` | `MOTION_CS_P` | Strommessung `U2`, Überstrom |  | 174 \| 98, oben |
| `C11.2` | `MOTION_CSN_F` | Bezug dazu |  | 174 \| 99, unten |
| `C12.1` | `MOTION_ISCP` | Strommessung `U2`, Kurzschluss |  | 174 \| 95, links |
| `C12.2` | `MOTION_CSN_F` | Bezug dazu |  | 176 \| 95, rechts |
| `C21.1` | `SYS_BUS_P` | Eingang der PC-Sicherung `U3` | an 42 V; nur über angelöteten Draht (Schritt 6.6) | 36 \| 169, rechts |
| `C21.2` | `BATT_N` | Minus dazu | nur über angelöteten Draht | 34 \| 169, links |
| `R31.1` | `MOTION_IWRN` | Überstromschwelle `U2` |  | 162 \| 104, unten |
| `R32.1` | `MOTION_CSP_F` | Kurzschlussschwelle `U2`, Busseite |  | 179 \| 94, unten |
| `R32.2` | `MOTION_ISCP` | Kurzschlussschwelle `U2`, Bausteinseite |  | 179 \| 92, oben |
| `C13.1` | `MOTION_TEMP_DIODE` | Temperaturdiode `Q11` |  | 166 \| 109, unten |
| `C406.1` | `MOTION_UVLO` | Unterspannungsteiler `U2` |  | 158 \| 95, oben |
| `C31.1` | `MOTION_UV_REF` | Referenz `U5` |  | 192 \| 101, unten |
| `R63.1` | `MOTION_LATCH_UV_SENSE` | Unterspannungsteiler `U5` |  | 203 \| 102, unten |
| `R63.2` | `LOGIC_GND` | Masse dazu |  | 203 \| 100, oben |
| `J12.2` | `CHOP_DRAIN` | Drain von `Q40` | schaltet mit bis zu 90 V: kurze Masse | 269 \| 155 |
| `R605.1` | `DRIVE_GATE_DRIVE` | Gate `Q601` | gegen `TP47`; Draht mit 10 kΩ | 221 \| 68, unten |
| `C608.2` | `DRIVE_BUS_P` | Bezug des Treibers `U601` | nur über angelöteten Draht; beim Kurzschlussversuch hier messen, nicht an `TP47` | 228 \| 90, rechts |
| `C612.1` | `DRIVE_CS_P` | Strommessung `U601`, Überstrom |  | 224 \| 85, oben |
| `C612.2` | `DRIVE_CSN_F` | Bezug dazu |  | 224 \| 86, unten |
| `C613.1` | `DRIVE_ISCP` | Strommessung `U601`, Kurzschluss |  | 225 \| 82, links |
| `C613.2` | `DRIVE_CSN_F` | Bezug dazu |  | 226 \| 82, rechts |

## 4. Sollfenster der Schutzstufen

Gerechnet mit den Bauteilwerten von A5 und den Grenzen der Datenblätter für 0 bis 60 °C. Ein Wert außerhalb heißt: Bauteil, Lötstelle oder Messung prüfen, nicht das Fenster ändern. Temperatur mit aufschreiben.

| Baugruppe | Größe | Sollfenster | Hinweis | Ist |
|---|---|---|---|---|
| Räder und Lift | Unterspannung aus (fallend) | 26,0 bis 27,0 V | Treiber `U601`; darunter ist der Zweig aus | |
| Räder und Lift | Überstrom | 14,6 bis 16,3 A | nach 10 bis 23 ms; bleibt aus, bis die Anforderung einmal weg war | |
| Räder und Lift | Kurzschluss | 22 bis 29 A | höchstens 1,6 µs | |
| Räder und Lift | bereit nach dem Motion-Bus | 0,3 bis 0,6 s | Bootstrap an `C608` | |
| Räder und Lift | Rampe des Zweigs auf 36 V | 20 bis 35 ms | nach der Anforderung; Lift-Wandler bis 4,7 mF | |
| Räder und Lift | Entladung des offenen Zweigs | Zeitkonstante 10,4 kΩ mal Kapazität | ohne Verbraucher; 1 mF: 9 s bis 15 V | |
| Hauptschalter | Unterspannung aus (fallend) | 28,0 bis 30,5 V | bei 27,5 V nach 0,3 bis 1,7 s | |
| Hauptschalter | schließt nach Tastendruck ab | 30,7 bis 33,5 V | bis 33,7 V gut, weil `C6` etwas Strom zieht | |
| Hauptschalter | Überspannung aus (steigend) | 43,2 bis 47,1 V | sofort | |
| Hauptschalter | Überstrom | 59 bis 105 A | nach 0,33 bis 0,77 s; am Prüfstand mit eingespeistem Messstrom | |
| Hauptschalter | Kurzschluss | 102 bis 134 A | Mikrosekunden | |
| Hauptschalter | bereit nach dem Anlegen der Spannung | 0,4 bis 1,7 s (36 V) | deshalb 3 s warten | |
| Motion-Gate | Unterspannung, Speicher `U5` | 28,3 bis 30,2 V | nach 0,1 bis 0,2 s; `TP22` low | |
| Motion-Gate | Überstrom | 58 bis 66 A | nach 0,11 bis 0,21 s | |
| Motion-Gate | Kurzschluss | 88 bis 118 A | 2,7 bis 5 µs | |
| Motion-Gate | Rampe des Motion-Busses auf 36 V | 27 bis 54 ms | typisch 36 bis 47 ms | |
| Bremschopper | ein / aus | 42,7 bis 43,3 V / 42,1 bis 42,7 V | Abstand 0,58 bis 0,62 V | |
| Bremschopper | Motion-Stopp bei Überspannung | 45,7 bis 46,3 V | `TP29` low | |
| Bremschopper | 10-V-Schiene (`TP27`) | 9,7 bis 10,3 V | ab 15 V am Motion-Bus | |
| Bremschopper | Referenz (`TP28`) | 2,49 bis 2,51 V |  | |
| Bremschopper | Bank zu heiß (`J14`) | 82 bis 86 °C | mit Festwiderstand: 1,3 kΩ gut, 1,0 kΩ löst aus, offen löst aus | |
| Sicherungen | Unterspannung aus | 15,9 bis 17,0 V | sicher ein ab 22,4 V | |
| Sicherungen | Überspannung aus | 48,2 bis 50,7 V |  | |
| Sicherungen | Strombegrenzung PC (`U3`) | 5,4 bis 6,2 A | trennt nach 0,15 bis 0,24 s und bleibt aus; kurze Spitzen bis rund 10,8 bis 12,5 A | |
| Sicherungen | Strombegrenzung 5 V (`U4`) | 1,8 bis 2,1 A | ebenso; Spitzen bis rund 3,6 bis 4,3 A | |
| Dauerversorgung und Wecken | Dauerversorgung (`TP17`) | 3,24 bis 3,55 V |  | |
| Dauerversorgung und Wecken | Taster bis zum Einschalten | 0,14 bis 0,24 s |  | |
| Dauerversorgung und Wecken | Startfenster ohne Selbsthaltung | 4,8 bis 5,3 s |  | |
| Dauerversorgung und Wecken | Startmaske (`TP18` bei anliegendem Fehler) | 2,4 bis 6,0 ms |  | |
| Dauerversorgung und Wecken | Taster gehalten, Hardware trennt | 8,8 bis 23,3 s | typisch 14 s | |
| Stopp und Watchdog | Watchdog ohne Puls | 1,36 bis 1,84 s | `TP43` danach 0,17 bis 0,23 s low | |
| Stopp und Watchdog | Stopp-Schleife öffnen bis `TP42` low | 1,5 bis 4,0 ms | `TP21` folgt in höchstens 10 µs | |

Abdeckung: 153 Messungen und die Diodentests finden 250 von 365 möglichen Lötbrücken zwischen Lötflächen, die weniger als 0,8 mm auseinanderliegen. Die übrigen 115 liegen in Logik- und Meldeleitungen und zeigen sich in den Funktionsprüfungen der Anleitung; Liste im Bericht `reports/2026-12-31-a5-130w-messliste.json`.
