# Vorprüfung A3: Bremschopper (Blätter 04_brake_chopper_p1/p2)

Stand 2026-12-07. Geprüft wurde der Zielzustand A3 = A2-Netzliste + A3-15, A3-17, A3-20, A3-42. Im Repository wurde nichts geändert.
Bestückt ist als Komparator U32 der **LM339BIPWR** (Netzliste und Stückliste), nicht der TLV1704.

Abkürzungen der Belege: NL = `reviews/2026-11-16-rev-a2-gegenpruefung/daten/netzliste/04_brake_chopper_p1.txt` / `_p2.txt` / `nets.txt`;
DB = Datenblatt in `rev-a/evidence/chopper/` (IPT015N10N5 Rev. 2.4 fehlt dort und liegt als Abruf vom Hersteller in `dl_ipt/`); R = eigene Rechnung `rechnung_chopper.py` → `rechnung_chopper.json`;
S = eigene Simulation `sim/simulationen.py` → `sim/simulation_ergebnisse.json`.

## Befunde

| Nr. | Schwere | Bauteil/Netz | Was ist falsch | Beleg | Vorschlag mit konkretem Wert | Sicherheit |
|---|---|---|---|---|---|---|
| CH-01 | hoch | Vorgabe 8,6 A, Bank 5 Ω, D60 | Bei genau 8,6 A regelt der Chopper nicht mehr: er ist dauernd ein (Tastgrad 100 %), der Bus liegt bei I × R = 42,6–44,2 V (Bank ±1 %, Erwärmung +1 %, Kabel/Stecker 35 mΩ). Der Software-Stopp 45,0 V wird schon bei 8,76–9,09 A erreicht, der Hardware-Stopp (45,66 V min.) bei 8,89–9,22 A. Reserve also nur +2 % bis +6 %. Darüber beendet der Motion-Stopp die Rückspeisung nicht (der Bus ist dann nur vom Akku getrennt): bei 12 A läuft der Bus in die TVS D60, 50,0–51,9 V, D60 nimmt 1,8–2,2 A = 95–110 W auf (SMCJ43A ist ein Impulsbauteil), die Bank 487–514 W. | R (`bank`, `rueckspeisung_12A…`); S: 8,6 A → Tastgrad 100 %, Bus 42,96 V; 9,5 A → 45 V nach 13 ms, 46 V nach 23 ms; 12 A → 45 V nach 3,1 ms, 46 V nach 4,5 ms, Endwert 50,0/51,9 V. DB SMCJ43A-Werte aus `CHOPPER_MECHANICS.md` (47,8–52,8 V, 69,4 V bei 21,7 A) | Rückspeisegrenze in der Bewegungssteuerung auf höchstens 7,7 A festlegen (90 % von 8,6 A; Tastgrad dann ≤ 93 %). Alternativ ohne Platinenänderung Bank 2 × 8,2 Ω = 4,1 Ω (10,5 A bei 43 V, 451 W; J12 12 A, D63 10 A, Q40 reichen). Zusätzlich festlegen, wie die Antriebe selbst bei Überspannung reagieren; das ist der einzige Schutz oberhalb der Bank. | hoch (Rechnung), mittel (Verhalten der Antriebe unbekannt) |
| CH-02 | mittel | A3-15 / FW-74, Änderungsliste Abschnitt 3 | „Motion nur freigeben, wenn der Chopper bereit meldet“ ist so nicht erfüllbar. Der Chopper wird aus `MOTION_BUS_P` versorgt (U30 Pin 5/8). Vor der Freigabe ist der Bus spannungslos, IO48 steht auf „nicht bereit“. „Bereit“ kommt erst nach Gate-Rampe (A3-10: 47 ms) plus U36-Verzögerung 12–28 ms. Wörtlich umgesetzt gibt die Firmware Motion nie frei. Umgekehrt bleibt „bereit“ nach dem Sperren rund 20 s stehen, bis der Bus unter etwa 10 V entladen ist (1,7 V/s bei 4861 µF, sofern die Antriebe ihn nicht schneller entladen). | NL: U30 `5:EN,8:IN = MOTION_BUS_P`; `FIRMWARE_ANFORDERUNGEN.md` FW-74; `AENDERUNGSLISTE_A3.md` Abschnitt 3 und 4.4; DB tps3808 Tab. 6.6 (12/20/28 ms); R (`U30.Entladung…`) | FW-74 neu fassen: (1) vor der Freigabe muss IO48 **high** sein, sofern `MOTION_BUS_ADC` < 4 V (erkennt einen auf low hängenden Eingang); (2) nach `ESP_MOTION_REQUEST` muss IO48 innerhalb 150 ms **low** werden, sonst sofort sperren; (3) erst danach „bereit“ an Linux. Abschnitt 3 der Änderungsliste entsprechend ändern. | hoch |
| CH-03 | mittel | Q40, U35/`CHOP_ACTIVE_N`, FW-65 | Kurzschluss Drain–Source von Q40 legt die Bank dauernd an den Bus: 353 W bei 42 V, 176 W je 100-W-Widerstand. Elektrisch wird das nicht gemeldet: `CHOP_ACTIVE_N` folgt dem Gate (Q42), nicht dem Strom. Erst der NTC an der Bank schaltet bei 84 °C (82–86 °C) über U34 das Motion-Latch ab. Die Prüfung FW-65 besteht sogar besser (Bus fällt schneller). Nach erneuter Freigabe heizt die Bank wieder. | NL: Q42 `1=CHOP_GATE`; D66/U34/U28; R (`ntc`, `bank`); FW-65 | Firmware-Prüfungen ergänzen: Entladezeit des Motion-Busses nach dem Sperren kürzer als 0,2 s (5 Ω × 4,86 mF = 24 ms) = „Q40 leitet dauernd“, Freigabe sperren; im Betrieb `CHOP_TEMP_ADC` steigt ohne `CHOP_ACTIVE_N` = Fehler. Keine Hardwareänderung nötig. | hoch |
| CH-04 | mittel | J12, Q40, D63, C312/C313 | Kein Schutz gegen Kurzschluss der Bankleitung (J12.1–J12.2 oder im Kabel). Beim nächsten Bremsen schaltet Q40 auf den Kurzschluss; nur die Leitungsinduktivität begrenzt. Simulation mit 30 mΩ + 1 µH und 5 A Rückspeisung: Spitzen 110 A, Mittelwert im Kabel 65 A, davon rund 61 A über D63 (10-A-Diode), Rippelstrom in C312/C313 17 A eff (zulässig 2 × 3,3 A). D63, Elkos und Leitung werden in Sekunden überlastet. | S (`kabelkurzschluss_J12`); DB mbr10100 (10 A), kyc (3,3 A) | Träge Sicherung 15 A im Bankkabel nahe J12 (externe Stückliste, zusammen mit A3-42). Löst sie aus, steigt der Bus beim Bremsen bis zum 46-V-Stopp; die Firmware erkennt „Chopper aktiv, Bus steigt weiter“. | mittel (Schaltermodell, Größenordnung) |
| CH-05 | niedrig | A3-15, U36, R325/R326 | Das Bereit-Signal prüft nur, ob `CHOP_REF2V5` über 2,31 V liegt. Das ist ab etwa 2,7 V an `CHOP_10V` erfüllt. Eine eingebrochene 10-V-Versorgung (z. B. 5 V) meldet weiter „bereit“ (LED-Strom noch 0,84 mA), obwohl U33 erst ab 3,7–4,65 V arbeitet, Q40 erst ab 6 V Gate-Spannung spezifiziert ist und die Hysterese von 0,60 V auf 0,30 V schrumpft. Die Aussage in Abschnitt 4.4 „wenn die Chopper-Versorgung läuft“ stimmt also nur grob. | NL: U36 `SENSE` an R325/R326 von `CHOP_REF2V5`; DB tps3808 (0,405 V), ref50 (VIN ≥ 2,7 V), ucc27511 (UVLO), ipt015n10n5 Tab. 4; R (`U36`) | Mindestens die Aussage in Abschnitt 4.4 berichtigen („prüft die Referenz, nicht die Höhe der 10 V“). Besser: U36 die 10 V überwachen lassen, R325 = 205 kΩ von `CHOP_10V` (statt 117 kΩ von `CHOP_REF2V5`), R326 = 10,0 kΩ. Schwelle fallend 8,71 V, steigend höchstens 9,15 V; `CHOP_10V` liegt mit mindestens 9,70 V darüber. Preis: Die Referenz wird dann nur noch über die Versorgung von U36 erfasst (Ausfall ja, falscher Wert über 1,7 V nein). | hoch |
| CH-06 | niedrig | A3-15, neuer Optokoppler, 10 kΩ Pull-up | Reserve des Bereit-Kopplers am Lebensende ist knapp. Seine LED leuchtet dauernd (1,9 mA, 1,79–1,97 mA). Nötig sind 0,31 mA Kollektorstrom. Mit dem garantierten Sättigungspunkt des Datenblatts (auf die Gruppe -3 umgerechnet), 70 °C und angenommenen 50 % LED-Alterung ist die Reserve 0,94; mit den typischen Kurven 2,0. Ein Ausfall liest „nicht bereit“ (sichere Richtung, aber Stillstand). U34 (Fehler) hat ohne Alterung Reserve 1,6 und altert kaum, weil die LED nur im Fehlerfall leuchtet. | DB vos618a S. 3 (VCEsat ≤ 0,4 V bei IF 1 mA, IC 0,25 mA; CTR 100–200 %), Fig. 10, 12; R (`optokoppler`) | Pull-up des neuen Kopplers 22 kΩ statt 10 kΩ (Reserve 2,1 unter denselben Annahmen). Der Serienwiderstand 10 kΩ zu IO48 bleibt. | mittel (Alterung ist Annahme) |
| CH-07 | niedrig | A3-15/A3-17, IO38, IO48 | Mit 10 kΩ in Reihe darf der interne Pull-up des ESP32 nicht eingeschaltet sein. Mit typisch 45 kΩ läge der Low-Pegel am Pin bei 0,70–0,93 V, die Grenze ist 0,25 × VDD = 0,825 V. | R (`optokoppler.Low_Pegel…`); Werte des ESP32-S3 aus dem Herstellerdatenblatt, nicht im Repository | In `FIRMWARE_ANFORDERUNGEN.md` festhalten: an IO35–IO38, IO48 (und IO15) keine internen Pull-ups/-downs. | mittel |
| CH-08 | niedrig | D64 (1N4148WS), U30 | Zulässig ist OUT höchstens 0,3 V über IN. Bricht der Motion-Bus schnell zusammen (Kurzschluss am Bus), entlädt D64 die 11,4 µF (114 µC) mit 0,7–1,0 V Durchlassspannung, die Grenze wird überschritten. | DB tps7a4001 Abschnitt 6.1 („OUT pin to IN pin −105…0,3 V“); NL: D64 `1=MOTION_BUS_P 2=CHOP_10V` | Schottky-Diode mit mindestens 80 V im gleichen Gehäuse SOD-323, z. B. BAT46WS. Sie verkleinert die Überschreitung, hält 0,3 V bei hohem Strom aber auch nicht sicher ein. | mittel |
| CH-09 | niedrig | J14/`CHOP_NTC`, U32, A3-20 | Der NTC sitzt an der Bank neben Klemmen mit Buspotenzial, seine Lackschicht ist laut Beschreibung keine Isolierung. Berührt die NTC-Ader 43 V, liegen sie ohne Strombegrenzung an U32 Pin 9/10 (Grenzwert 38 V) und an C307 (50 V). U32 trägt Chopper, 46-V-Stopp und NTC-Fenster zugleich. Die ESD-Diode aus A3-20 (5,5 V, Impulsbauteil) schützt gegen diesen Dauerfehler nicht. | DB lm339b Abschnitt 6.1; NL: `CHOP_NTC: C307 J14 R311 U32.9 U32.10`; `CHOPPER_MECHANICS.md` (NTC-Absatz) | Je 10 kΩ zwischen `CHOP_NTC` und U32 Pin 9 bzw. Pin 10 (Fehler durch 50 nA: 0,5 mV), dazu eine Doppeldiode BAT54S von den Eingängen nach `CHOP_10V`/`CHOP_GND`. | mittel |
| CH-10 | niedrig | `requirements.yaml`, `CHOPPER_MECHANICS.md`, `SIMULATION.md` | Unstimmigkeiten: (a) PCB-006 nennt als Chopper-Stecker Molex Micro-Fit, bestückt ist Phoenix 1776508 (J12). (b) CHOP-003 führt die Bauteile noch als `null`. (c) Die Beschreibung nennt für U33 eine Low-Schwelle 0,8 V, das Datenblatt garantiert mindestens 1,0 V. (d) Entladezeit „53 s“ ist mit 1128 µF gerechnet; mit 3921 µF dauert es bis etwa 10 V rund 20 s, darunter deutlich länger. (e) Die Vorlage `chopper_regelschleife.cir` rechnet nur mit 940 µF: mit 3921 µF oder begrenzter Schrittweite bricht ngspice ab („timestep too small“). | `requirements.yaml` PCB-006, CHOP-003; Stückliste J12; DB ucc27511 Tab. 8.5; R; S (Abschnitt Simulationen) | Mit A3-53 berichtigen. Für (e) die Datei `sim/chopper_schleife_3921.cir` als Vorlage nehmen. | hoch |
| CH-11 | Hinweis | C303, C311 an U31 | Ausgangskapazität der Referenz 1,1 µF nominal liegt an der Untergrenze der Datenblattangabe (1 µF bis 50 µF); mit −10 % Toleranz und Temperatur sind es etwa 0,9 µF. | DB ref50 Abschnitt 8.4.1; Stückliste C303 GRM21BR71E105KA99L | C303 = 2,2 µF X7R 0805, 16 V oder 25 V (gleicher Footprint). | mittel |
| CH-12 | Hinweis | U35/`CHOP_ACTIVE_N`, FW-73 | Der gesättigte Koppler schaltet mit 10 kΩ erst nach etwa 70–100 µs aus. Bei 1,3 kHz (3921 µF) misst die Firmware jeden Impuls um bis zu 0,1 ms zu lang; bei 4,4 kHz (nur 940 µF) verschmiert das Signal. | DB vos618a Fig. 16; S (Frequenzen) | Für FW-73 als Messfehler berücksichtigen oder das Signal nur als „aktiv ja/nein“ über 10 ms werten. | mittel |

Zu GP-17/E2f (bekannt, nicht neu gemeldet): Die Ausschaltschwelle liegt im ungünstigsten Fall nur 72 mV über 42,0 V. Bei einer Quelle mit genau 42,0 V schaltet der Chopper also sicher wieder aus, bei 42,08 V nicht mehr sicher. Die Entscheidung E2f (Motion beim Laden gesperrt) bleibt die tragende Maßnahme; der Rückfallweg R304 = 9,76 kΩ ist weiter gültig.

## Nachgerechnet und in Ordnung

Formel Chopper: U_Bus = (Uref + Uos) · (1 + Rt/Rb + Rt/Rf) − Ugate · Rt/Rf − Ib · Rt mit Rt = 161,4 kΩ, Rb = 10 kΩ, Rf = 2,69 MΩ.
Toleranzen: Widerstände 0,1 % + 25 ppm/K × 45 K, REF5025I 0,05 % + 3 ppm/K + 300 ppm, LM339B Offset ±5,5 mV und Eingangsstrom bis 50 nA (Tab. 6.7), `CHOP_10V` 9,70–10,24 V.

| Größe | nominal | min | max | Bemerkung |
|---|---|---|---|---|
| Chopper ein | 43,00 V | 42,68 V | 43,31 V | quadratisch addiert 42,84–43,16 V; stimmt mit der Unterlage |
| Chopper aus | 42,40 V | 42,07 V | 42,73 V | Hysterese 0,58–0,62 V |
| Motion-Stopp (U32B, 174 kΩ/10 kΩ) | 46,00 V | 45,66 V | 46,33 V | Abstand zur Ein-Schwelle mindestens 2,35 V |
| `CHOP_10V` (1,173 V × 8,5) | 9,97 V | 9,70 V | 10,24 V | Gesamtgenauigkeit ±2,5 % |
| Referenzüberwachung U36 fallend | 2,308 V | 2,257 V | 2,359 V | steigend höchstens 2,43 V, Verzögerung 12–28 ms |
| NTC-Abschaltung (1100 Ω) | 84,1 °C | 82,1 °C | 86,2 °C | NTC 2 %, B 0,75 %, Offset 5,5 mV |
| NTC-Bruch erkannt ab | 1,0 MΩ | 0,82 MΩ | 1,29 MΩ | bei Bruch 20 mV Reserve; bei −40 °C (332 kΩ laut Tabelle) 43 mV Abstand |
| Last an U30, Ruhe | 6,4 mA (A2: 4,5 mA) | — | 13,8 mA | mit A3-15; Stromgrenze mindestens 51 mA |
| Verlust in U30 | 0,21 W bei 42 V | — | 0,50 W bei 46 V | Erwärmung höchstens 33 K bei 66,7 K/W |

- Abstand zu 42,0 V: Ein-Schwelle mindestens 0,68 V darüber; der Chopper schaltet bei vollem Akku nicht von selbst ein, auch nicht bei 42,42 V (+1 %, Reserve 0,26 V).
- Dauerhaftes Einschalten setzt eine Quelle voraus, die unter 8,4 A über der Aus-Schwelle bleibt. Akku allein mit 60 mΩ bräuchte dafür 42,58–43,24 V Leerlauf, mit 100 mΩ 42,91–43,58 V.
- Reihenfolge nach oben: Chopper 43,3 V max. → Software 45,0 V → Hardware-Stopp 45,66–46,33 V → D60 ab 47,8 V (1,47 V über dem Stopp) → eFuse 48,3 V min. (A3-01). Die TVS liegt unter der eFuse-Schwelle; das stört nicht, weil der Motion-Bus nach dem Stopp vom Systembus getrennt ist.
- U30: Eingang 7–100 V (Grenzwert 105 V) gegen höchstens 69,4 V an der TVS; Ausgangskondensator 11,4 µF nominal gegen geforderte 4,7 µF; Teilerstrom 117 µA gegen geforderte 10 µA. Die zusätzlichen 1,9 mA aus A3-15 sind unkritisch.
- U31: REF5025IDR ist die genaue Ausführung (0,05 %); Eingang 9,97 V gegen Grenzwert 18 V.
- U32: LM339B, Gleichtaktbereich bis V+ − 2 V = 7,7 V gegen 2,5 V an den Eingängen; Ausgang low höchstens 0,55 V bei 2,8 mA gegen Low-Schwelle U33 mindestens 1,0 V. Pinbelegung und Wirkrichtung aller vier Kanäle stimmen.
- U33: Pinbelegung stimmt. Gate-Strom ein 0,61 A, aus 2,5 A (zulässig 4 A / 8 A); Treiberleistung 11 mW bei 5,4 kHz.
- Freigabelogik U36/Q41–Q44: Ohne Referenz bleibt Q44 aus, Q43 nimmt der Fehler-LED die Versorgung, Q41 bekommt keinen Massebezug, `CHOP_DISABLE` bleibt high, Gate bleibt aus. Pinbelegungen Q41–Q44, D60–D66 stimmen.
- Ausfall U30 oder U31: Gate aus, Fehlerkoppler aus (kein Fehler gemeldet), Bereit-Koppler aus → IO48 high. Die Hardware stoppt Motion dabei nicht; das ist die entschiedene Lösung zu GP-18.
- NTC-Kurzschluss: 0 V < 0,248 V → Fehler. NTC-Bruch: 2,5 V > 2,475 V → Fehler. Beides sperrt den Treiber und löscht das Motion-Latch.
- A3-20 (ESD-Diode an J14): Leckstrom höchstens 100 nA verschiebt die Schwellen um 0,1 mV (heiß) bis 1 mV (kalt); 12 pF neben 100 nF sind bedeutungslos.
- A3-17 (10 kΩ vor IO38): ohne Einfluss auf den Pegel an U28 (Abgriff vor dem Widerstand); Low-Pegel höchstens 0,4 V gegen 0,8 V (Eingangsschwelle von U28 bei 3,3 V; dessen Datenblatt habe ich nicht nachgeschlagen).
- Massen: `CHOP_GND` ist über NT10 → `CHOPPER_N` → NT7 → `BATT_N` → NT9 mit `LOGIC_GND` verbunden. Die Massen sind nicht getrennt; zwischen ihnen liegen nur Spannungsabfälle der Leiterbahnen. Die Optokoppler dienen als Pegelwandler, ihre Isolationsspannung (3750 V) wird nicht beansprucht.
- Q40: Leitverlust 0,23 W bei 9,3 A und 2,7 mΩ heiß; Schaltverlust 13 µJ je Schaltspiel = 0,07 W bei 5,4 kHz (Simulation). Die Unterlage rechnet vorsichtiger mit 0,77 W.
- D63: Sperrspannung 100 V gegen höchstens 69 V; führt nur während des Abkommutierens Strom. A3-42: Die Fahne von D63 liegt auf `MOTION_BUS_P`, die Isolierung ist nötig.
- Bank: 370 W bei 43 V, 500 J in 1,35 s; 250 J je Widerstand gegen 2500 J aus der Kurzzeitprüfung (5-fache Nennleistung, 5 s). Dauer-Ein bei 42 V: 176 W je Widerstand, begrenzt durch die NTC-Abschaltung.
- C312/C313: nur 940 µF: 4,25 A eff gesamt = 2,1 A je Elko (zulässig 2,8 A bei 1 kHz). Mit 3921 µF: 1,96 A gesamt = 1,0 A je Elko.

## Simulationen

Alle Dateien in `sim/`. Aufruf: `cd sim && python3 simulationen.py` (ngspice 42, `.spiceinit`, Herstellermodelle in `sim/modelle/`; Dauer rund 3 min). Teile einzeln: `python3 simulationen.py schleife` oder `flanke`. Die Rechnung: `python3 rechnung_chopper.py`.

**1. Regelschleife (`chopper_schleife_3921.cir`).** Aufgebaut auf der Kopie `chopper_regelschleife_original.cir`. 940 µF auf der Platine (12,5 mΩ), 2981 µF der Antriebe hinter 10 mΩ + 1 µH mit 30 mΩ ESR (Annahmen), Rückspeisung als Stromsprung auf der Antriebsseite, TVS D60/D61, Bank 5 Ω + 2 µH, Auswertung 12–40 ms.

| Rückspeisung | Bus min–max | Frequenz | Tastgrad | Bank | Rippel C312+C313 | Bewertung |
|---|---|---|---|---|---|---|
| 2 A | 42,39–43,00 V | 0,95 kHz | 23 % | 84 W | 1,68 A eff | geregelt |
| 5 A | 42,39–43,00 V | 1,29 kHz | 59 % | 213 W | 1,96 A eff | geregelt |
| 8 A | 42,39–43,01 V | — | 94 % | 342 W | 0,92 A eff | geregelt, fast dauernd ein |
| 8,6 A | 42,83–42,96 V | keine | 100 % | 368 W | 0 | dauernd ein, keine Reserve |
| 9,5 A | steigt: 45 V nach 13 ms, 46 V nach 23 ms | — | 100 % | 412 W | — | Stopp-Schwellen erreicht |
| 12 A | steigt: 45 V nach 3,1 ms, 46 V nach 4,5 ms, Endwert 51,9 V (TVS 50,3 V) bzw. 50,0 V (TVS 47,8 V) | — | 100 % | 514 / 487 W | — | TVS trägt 1,8 / 2,2 A = 95 / 110 W |
| 5 A, nur 940 µF | 42,39–43,01 V | 4,34 kHz | 59 % | 213 W | 4,18 A eff | geregelt |
| 4,3 A, nur 940 µF | 42,39–43,01 V | 4,43 kHz | 50 % | 183 W | 4,25 A eff | höchster Rippel |

Die Frequenz mit 3921 µF liegt über der Formel (0,89 kHz), weil der ESR-Sprung von rund 80 mV je Flanke die wirksame Hysterese verkleinert.

Vereinfachungen: Treiber U33 und Q40 als Schalter (5 Ω / 0,4 Ω, 1,5 mΩ, Schwelle 3,3 V, 12 nF), Komparator als Verhaltensmodell mit 1 µs Verzögerung, Referenz ideal, U36/Q41–Q44, Optokoppler und NTC fehlen, nur typische Werte. Der 46-V-Komparator wirkt nicht zurück. Grund für die Schalter: Die Vorlage mit Herstellermodellen bricht mit 3921 µF und mit begrenzter Schrittweite ab. Gegenprobe mit dem Herstellermodell LM2901 bei 5 A: 42,39–43,00 V, 1,29 kHz, danach Abbruch bei etwa 19 ms.

**2. Kurzschluss der Bankleitung** (gleiche Datei, Bank 30 mΩ + 1 µH, 5 A): Spitzen 110 A, Mittelwert 65 A, Rippel in C312/C313 17 A eff, Bus 42,0–43,0 V. Frequenz und Spitzenwert hängen von den vereinfachten Verzögerungen ab; die Größenordnung trägt Befund CH-04.

**3. Schaltflanken (`chopper_schaltflanke.cir`).** Herstellermodelle UCC27511 und IPT015N10N5 Stufe L1, 43 V, 8,6 A, R319 10 Ω, R320 2,2 Ω. Kommutierungsschleife Elko–D63–Q40 30 nH (angenommen), D63 und D61 als Dioden mit angenommenen Kapazitäten.

| Leitung zur Bank | Schleife | R320 | U_DS max | Ein | Aus | Anstieg 10–90 % |
|---|---|---|---|---|---|---|
| 1 µH | 30 nH | 2,2 Ω | 54,4 V | 4,6 µJ | 8,1 µJ | 44 ns |
| 2 µH | 30 nH | 2,2 Ω | 54,7 V | 4,4 µJ | 8,3 µJ | 44 ns |
| 20 µH | 30 nH | 2,2 Ω | 55,1 V | 3,8 µJ | 8,5 µJ | 44 ns |
| 2 µH | 60 nH | 2,2 Ω | 55,4 V | 4,4 µJ | 8,4 µJ | 44 ns |
| 2 µH | 30 nH | 10 Ω | 54,2 V | 4,4 µJ | 17,1 µJ | 96 ns |

- Die Leitungsinduktivität zur Bank erzeugt keine Überspannung: D63 führt den Strom zum Bus zurück. Die Spitze von rund 55 V kommt aus der Schleife auf der Platine und wird von D61 begrenzt. Abstand zu den 100 V von Q40 und D63 ist groß; ein Snubber ist nicht nötig.
- Gate: höchstens 11,0 V, mindestens −0,83 V; kein Wiedereinschalten nach dem Abschalten (unter 1 mV). OUTL kurzzeitig −0,79 V (zulässig −2 V für weniger als 200 ns; die Dauer wurde nicht ausgewertet).
- Verlust je Schaltspiel 13 µJ: 0,07 W bei 5,4 kHz, 0,02 W bei 1,3 kHz.

## Nicht geprüft

- Layout: Breite von NT10, Kupferfläche an `CHOP_DRAIN`, tatsächliche Schleifeninduktivität Elko–D63–Q40, Lage der Abblockkondensatoren. Die 30 nH sind eine Annahme.
- Verhalten der Antriebe bei Überspannung und ihr tatsächlicher Bremsstrom (bestimmt CH-01).
- Induktivität der Drahtwiderstände RH100 (steht nicht im Datenblatt), Länge und Art des Bankkabels.
- Dauer- und Wiederholbelastung der Bank über die Kurzzeitprüfung hinaus, Erwärmung von Platte und Widerstand, Verzögerung des NTC.
- Alterung der Optokoppler-LED (keine Datenblattangabe, 50 % angenommen); Sättigungswerte der Gruppe -3 sind aus dem garantierten Punkt der Familie umgerechnet.
- Werte des ESP32-S3 (Low-Schwelle, interner Pull-up) und die Spannungsdomäne von IO48: Datenblatt liegt nicht im Repository.
- SMCJ43A: Datenblatt liegt nicht im Repository; Werte aus `CHOPPER_MECHANICS.md`. Wie lange D60 95–110 W aushält, ist nicht belegt.
- NTC bei −40 °C: Tabellenwert 332 kΩ aus der Unterlage übernommen (die B-Formel ergibt 412 kΩ).
- Toleranzgrenzen in der Simulation (nur typische Modelle); Anlauf mit U36/Q41–Q44; Verhalten bei hartem Zuschalten des Busses (dU/dt am Drain bei unversorgtem Treiber).
- Lieferbarkeit und Existenz von R331 (690 kΩ, E192) bei Vishay.
