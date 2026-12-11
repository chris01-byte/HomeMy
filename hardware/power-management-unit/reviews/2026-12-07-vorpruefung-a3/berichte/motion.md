# Vorprüfung A3: Motion-Gate, Motion-Verriegelung, Not-Halt

Stand 2026-12-07. Geprüft wurde der Zielzustand A3 = A2-Netzliste (`03_motion_gate_tps48110`, `06b_motion_latches`,
J22/U61 aus `06c_esp32_p1`) plus Änderungsliste A3. Alles ist gerechnet oder simuliert, nichts gemessen.
Im Repository wurde nichts geändert. Alle Dateien dieser Prüfung liegen in diesem Ordner.

Zur Quelle: Das Datenblatt TPS4811-Q1 (SLUSEE5E, April 2026, gilt für TPS48110-Q1) liegt doch im Repository
(`rev-a/evidence/power/tps4811-q1.pdf/.txt`). Es wurde verwendet, ein Abruf von ti.com war nicht nötig.
Weitere Quellen: PSMN1R4-100ASE (vorläufig, 2024-10-08), TLV3011B (SBOS300C), SN74LVC1G17 (Tabelle 5-1).

## Befunde

| Nr. | Schwere | Bauteil / Netz | Was ist falsch | Beleg | Vorschlag mit Wert | Sicherheit |
|---|---|---|---|---|---|---|
| M-01 | kritisch | U5-Filter (A3-11) zusammen mit U2 EN/UVLO (R35/R36, `MOTION_UVLO`) und Gate-RC (A3-10) | Der neue 15-µF-Filter nimmt dem Latch die schnelle Unterspannungserfassung. Die eigene UVLO von U2 bleibt ungefiltert (fallend 25,96–26,67 V, 3,5–6 µs) und schaltet ohne Fehlermeldung selbst wieder ein (27,4–28,3 V). **(a)** Jeder Einbruch von `SYS_BUS_P` unter rund 26 V, der kürzer ist als die U5-Verzögerung, schaltet das Gate aus und von selbst wieder ein, ohne Latch (z. B. 36→24 V bis 80–161 ms, 33→20 V bis 33–66 ms). In A2 hat U5 das in Mikrosekunden verriegelt. **(b)** Harter Kurzschluss am Motion-Ausgang: `SYS_BUS_P` bricht ein, die UVLO schaltet nach 6,6 µs bei 64 A ab, bevor die Kurzschlusserkennung (100 A + 2,7 µs Filter + 4 µs) anspricht. Kein `FLT_I`, kein Latch. Das Gate startet über die 47-ms-Rampe neu auf den Kurzschluss: Q7/Q8 im Linearbetrieb bis 100 A bei 34 V, 9,0 J, 3,4 kW Spitze, Abschaltung erst nach 13,5 ms. SOA bei 40 V: 57,8 A für 1 ms, 27,2 A für 10 ms (25 °C). | TPS4811-Q1 Tab. 6.5/6.6 (UVLO, tPD(UVLO_OFF), tSC), Abschnitt 8.3.3.3; `POWER_STAGE.md` („U5 closes the native motion UV recovery path“); Simulation `sim/u5_ergebnisse.txt`, `sim/gate_ergebnisse.json` → `kurzschluss_Klemme_mit_C1_native_UVLO`; SW-003, FW-60 | Kondensator 47 µF X5R 0805 (wie C6, TDK C2012X5R0J476M125AC) von `MOTION_UVLO` nach `BATT_N` (neuer Bestückplatz an U2 Pin 1). Dann ist die UVLO von U2 immer langsamer als U5 (Faktor ≥ 1,8 über alle Toleranzen), Kurzschlüsse laufen über `FLT_I`. Folge: U2 gibt erst 0,5–1,4 s nach dem Einschalten frei. Ohne Layout, mit Restlücke: R36 10 kΩ → 20 kΩ (UVLO 13,7 / 14,5 V). | (a) hoch, (b) mittel (hängt von der Impedanz des Kurzschlusses ab; Kabelkurzschluss 20 mΩ/2 µH verriegelt in der Simulation noch) |
| M-02 | hoch | Gate-RC C1/R2 (A3-10), Q7/Q8 | Die 47-ms-Rampe ist nur für kapazitive Last plus 5 A nachgewiesen. Beim Einschalten auf einen bestehenden Fehler gibt es während der Rampe keinen Schutz: Zeitglied 0,11–0,21 s, Kurzschluss erst ab 86–115 A. Fehler 0,45 Ω: 27 J in 44 ms, Spitze 856 W bei 21 V / 40,5 A. Fehler 0,1 Ω: 25 J, Abschaltung erst bei 100 A (2,5 kW). Grenze eines FET bei 21 V und etwa 40 ms: rund 38 A (25 °C), also Ausnutzung 1,1 (125 °C: 1,5); bei 0,1 Ω etwa 3. | `sim/gate_ergebnisse.json` → `ein_auf_Fehler_0.45Ohm`, `ein_auf_Fehler_0.1Ohm`; PSMN1R4-100ASE Fig. 3; `a3_einschalten_asf_ase.py` (nur Kapazität + ≤ 5 A); FW-63 wartet nur | Firmware-Anforderung ergänzen: während der Rampe `MOTION_IMON_ADC` und `MOTION_BUS_ADC` überwachen, bei mehr als etwa 15 A oder fehlendem Spannungsanstieg `ESP_MOTION_REQUEST` binnen 5 ms zurücknehmen (begrenzt auf etwa 3–5 J). Zulässige Last während der Rampe festschreiben. Hardware-Alternative: C1 22–33 nF (Rampe 22–33 ms, Einschaltstrom 5,5–8 A bei 3921 µF). | mittel bis hoch |
| M-03 | hoch | C1 47 nF gegen `BATT_N` (A3-10), U2 Pin 14/13, Q7–Q10 Gate | C1 hält das Gate gegen Masse fest. Fällt `MOTION_COMMON` schnell, steigt U_GS. Kurzschluss an der Klemme: 23,8 V (21,6–27,5 V über die Ciss-Streuung) für 16,5 µs; Kurzschluss am Kabelende: 17,3 V. Hauptschalter öffnet unter Last (Bus fällt von 42 V bis zur UVLO 26 V): rechnerisch 16,5 V (15,6–19,1 V) für Millisekunden. Grenzwerte: FET ±20 V, U2 PU/PD gegen SRC 16 V. Eine Klemmdiode gibt es nicht; eine interne Klemmung nennt das Datenblatt nicht. | TPS4811-Q1 Tab. 6.1, Abschnitt 9.2.2.6 („maximum VGS … 13 V“); PSMN1R4-100ASE Tab. 5; `sim/gate_ergebnisse.json` → `kurzschluss_*`; Rechnung ΔU_GS = ΔU · C1 / (C1 + C_Gate) | Z-Diode 15 V (z. B. BZT52C15) von `MOTION_GATE_DRIVE` (Kathode) nach `MOTION_COMMON`, direkt an U2 Pin 14/13 (Simulation: 15,3 V). Dazu R2 von 10 Ω auf 470 Ω–2,2 kΩ (gleicher Bauplatz): begrenzt den Diodenstrom, Rampe und Abschaltzeit bleiben gleich; 2,2 kΩ allein hält die schnellen Fälle bei 13 V, nicht die langsamen. Bei TI nachfragen, ob U2 intern klemmt. | mittel (Modell; IC-Innenleben unbekannt) |
| M-04 | mittel | U2 VS, CS+, CS−, ISCP an `SYS_BUS_P` / Shunt | Neuer Grenzwert im Datenblatt Rev. E: Spannungsanstieg an diesen Pins höchstens 60 V/µs. `SYS_BUS_P` hat nur 3 × 100 nF (C8, C21, C26) und D2. Beim Abschalten von 54 A entstehen 133–154 V/µs, beim Kurzschluss (130–187 A) 280–510 V/µs. Der von TI empfohlene Filter RVS/CVS an VS fehlt. In den Projektunterlagen wird der Grenzwert nicht erwähnt. | TPS4811-Q1 Tab. 6.1 und Revisionsliste („Added voltage slew rate …“), Tab. 9-3; Netz `SYS_BUS_P` in `nets.txt`; `sim/gate_ergebnisse.json` (dvdtmax); Rechnung I/C | Mindestens rund 5 µF wirksam an `SYS_BUS_P` nahe RSH2 (z. B. 3 × 4,7 µF / 100 V X7S 1210; 180 A / 5 µF = 36 V/µs) und 100 Ω in Reihe zu U2 Pin 20 mit C8 dahinter. Bei TI klären, ob der Grenzwert für Abschaltflanken gilt. | mittel |
| M-05 | mittel | U5 Pin 3, neuer 15-µF-Kondensator (A3-11) | Der Kondensator liegt ohne Serienwiderstand am Komparatoreingang. Fällt `V3V3` schneller als 0,67 V/ms, entlädt er sich über die Eingangsschutzdiode in `V3V3`: über 10 mA (Grenzwert), bei 4 V/ms rund 60 mA. Bei `SYS` ein und `V3V3` aus fließen dauernd bis 184 µA über R62 (schon in A2). | TLV3011 Tab. 6.1 (Eingang (V+) + 0,5 V, ±10 mA); `sim/u5_ergebnisse.txt` | 10 kΩ zwischen Filterknoten und U5 Pin 3 (Eingangsstrom ±10 pA, kein Schwellenfehler). | hoch |
| M-06 | niedrig | C10 (A3-06), Texte | Abgeschaltet wird über `FLT_I` und das externe Latch bei 1,1 V am TMR-Pin: 0,144 s (0,106–0,205 s). Die Liste nennt die Gate-Abschaltung bei 1,2 V: 0,158 s (0,115–0,223 s). „Rund 0,12 s geduldet“ ist also 0,106 s. FW-51 nennt noch 0,35–0,68 s. `FLT_I` ist nach dem Löschen des Latch nur kurz aktiv (INP low setzt den Zähler zurück). | `rechnungen.txt` Abschnitt 1; TPS4811-Q1 Tab. 6.5, Abschnitt 8.3.3.2; `FIRMWARE_ANFORDERUNGEN.md` FW-51 | Texte in A3-53 anpassen; FW-51 auf 0,11–0,21 s. Firmware: Ursache über Flanke an IO36 erfassen (FW-72). | hoch (Zeiten), mittel (Pulsdauer) |
| M-07 | niedrig | Serienwiderstände IO36/IO37 (A3-17) | 10 kΩ ist gleich groß wie der Pull-up. Ein fälschlich auf low gesetzter Ausgang legt 1,65 V an U28, das liegt zwischen den garantierten Pegeln. Fälschlich high stört nicht (58 mV bei aktivem Fehler). | `rechnungen.txt` Abschnitt 3; Netze `MOTION_FLT_N`, `MOTION_TEMP_FLT_N` | 47 kΩ statt 10 kΩ (ergibt 2,72 V, gültig high). | hoch |
| M-08 | niedrig | Entladewiderstand (A3-22), Abschnitt 5 der Liste | Die 0,56 s gelten für 752 µF. Mit den gemessenen 3921 µF braucht 10 kΩ allein 2,9 s für 3 V, mit 4,7 mF Lift-Wandler 6,4 s (Prüfzeit FW-65: 5 s). Der vorhandene R332 (22 kΩ nach `CHOPPER_N`) fehlt in der Betrachtung; mit ihm 2,0 s bzw. 4,4 s. | `rechnungen.txt` Abschnitt 4; `04_brake_chopper_p2.txt` R332 | Rechnung auf 3921–8621 µF umstellen; falls nötig 4,7 kΩ 2512 (0,38 W bei 42 V, 0,45 W bei 46 V). | hoch |
| M-09 | Hinweis | J22, U61 | Nicht fest gegen 42 V (laut `WAKE_IO.md` kein 24-V-Eingang). Pin 1 an 42 V: 176 mA in `V3V3`, 6,8 W im 220-Ω-Widerstand. Pin 2 an 42 V: ESD-Diode überlastet, sonst 36,6 V an U61 (Grenzwert 6,5 V); U61 kann dann dauerhaft „frei“ melden. | `rechnungen.txt` Abschnitt 3; SN74LVC1G17 Grenzwerte | Kabel getrennt von 42-V-Leitungen führen und das festschreiben. | hoch |
| M-10 | Hinweis | Unterlagen (A3-53), U5-Start | `POWER_STAGE.md` rechnet Q7–Q10 mit 2,3 mΩ bei 175 °C; PSMN1R4-100ASE hat 3,1 mΩ (45 A: 6,3 W, 60 A: 11,2 W). MOT-002 (2,0–2,5 mΩ) gilt nur bis etwa 125 °C. Diese Abschnitte fehlen in der Liste zu A3-53. U5 meldet nach dem Einschalten bei 31 V bis 0,43 s Unterspannung (mit Toleranz 0,58 s), nicht 0,25 s; die 0,5 s Wartezeit reichen dann nicht. | `rechnungen.txt` Abschnitte 2 und 5; `sim/u5_ergebnisse.txt` | Unterlagen ergänzen; Firmware prüft `MOTION_FLT_N` high statt einer festen Zeit. | hoch |

## Antworten auf die Prüffragen zu A3-10

- **Laden:** PU schaltet auf BST, der Strom kommt über R34: (12 V − U_GS) / 180 kΩ = 42–50 µA, unter den 80 µA der Ladungspumpe. Rampe simuliert 0,96 V/ms, 10–90 % in 35 ms, Einschaltstrom 3,8 A bei 3921 µF (Liste: 3,9 A, 47 ms). Bestätigt.
- **Entladen:** PD zieht direkt auf SRC, 0,69 Ω typisch, 1,34 Ω höchstens, 4 A Spitze. C1 entlädt sich über R2.
- **Verlängerung der Abschaltzeit durch C1:** Überstrom (54 A) 0,45 µs statt 0,41 µs; mit PD-Höchstwert 0,56 µs. Kurzschluss 0,71 µs statt 0,41 µs; mit PD-Höchstwert 0,91 µs. Energie in Q7/Q8 je Kurzschlussabschaltung 0,44 mJ statt 0,35 mJ (höchstens 0,64 mJ), Strom 181–187 A. Das halten Q7/Q8 aus (Avalanche-Angabe 1130 mJ, Spitzenstrom 2186 A je FET). Die Abschaltzeit ist kein Problem.
- **Bezug gegen `BATT_N`:** Entspricht TI Fig. 8-6 und ist für die Rampe nötig. Nebenwirkung ist die U_GS-Überhöhung (M-03). Positive Nebenwirkung: weniger Aufsteuern durch dU/dt am Drain.
- **Spannungsfestigkeit:** 54 V im Betrieb, 59 V bei 46 V Bus, rund 69 V bei TVS-Klemmung. 100 V C0G reicht.
- **Vorhandene Einschaltrechnung:** Gleichungen und Werte (R34, 2,5 MΩ, Vbst 12 V) stimmen. Lücken: nur Konstantstromlast bis 5 A (M-02), keine UVLO (M-01), SOA bei 125 °C pauschal als 0,7 × 25 °C statt aus den gestrichelten Kurven des Datenblatts.

## Nachgerechnet und in Ordnung

- Überstrom: 59,95 A nominal; 57,8–63,7 A aus der Tabelle 29,2–31,5 mV (Projekt 57,1–64,4 A).
- Kurzschluss: 100,0 A nominal; 87,8–112,8 A über den ISCP-Strom (Projekt 85,7–114,9 A). Filter R32 · C12 = 2,74 µs.
- Zeitglied 10 µF mit 100 kΩ: Gate aus 0,158 s (0,115–0,223 s). Latch statt Wiederholung bestätigt: 2,1–3,3 µA an 100 kΩ ergeben 0,21–0,33 V, unter 1,03 V.
- UVLO U2: steigend 27,85 V (27,38–28,32 V), fallend 26,20 V (25,96–26,67 V). OV-Pin an Masse ist zulässig.
- Gate-Spannung: 10,26–12,13 V (R34 gegen 4 × 10 MΩ), typisch 10,9–11,5 V.
- INP: U54 liefert rund 3,3 V, verlangt sind 2 V. Low mit 0,55 V Masseversatz (A3-21): 0,25 V Reserve zur 0,8-V-Grenze.
- Bootstrap: verlangt 1,93 µF (4 × 366 nC + 10 × C1), vorhanden rund 3,9 µF wirksam.
- U5: Schwelle 29,31 V; Filter 144 ms nominal (98–198 ms). Zeiten der Liste bestätigt: 36→27/25/20 V in 195/135/78 ms. Isolationswiderstand 3 MΩ verschiebt um 0,32 %.
- Latch-Logik aus der Netzliste: `MOTION_CLEAR_N` = `MOTION_FLT_N` · `MOTION_TEMP_FLT_N` · `CHOP_FAULT_N` · `ESP_CHIP_EN` · `ESP_WDO_N` · `MOTION_PERMIT` · `AON_WAKE_EN`. U27: D und PRE fest high, Takt `ESP_MOTION_RESET`. `MOTION_GATE_EN` = `ESP_MOTION_REQUEST` · `MOTION_ARMED` · `AON_WAKE_EN`.
- Start: gesperrt, weil `ESP_CHIP_EN` während des Resets low ist und R234, R235, R237, R39 nach Masse ziehen. Fehlende `V3V3`, ESP32 im Reset oder mit hochohmigen Pins geben nicht frei. Ein offener CLR-Pin an U27 oder ein hängender Ausgang von U54 hebt die Verriegelung auf (einkanalig, bekannt aus GP-20).
- J22: 2,54 V bei 3,3 V (0,770 · VCC mit 1 %-Widerständen). U61 schaltet spätestens bei 0,640 · VCC (1,92 V bei 3 V). Reserve 0,13 · VCC, also 0,39 V bei 3 V; bis 320 Ω Kabel- und Kontaktwiderstand zulässig. Offen 0 V. Filter 34 µs, Öffnen bis 158 µs. Kurzschluss Pin 1 nach Masse 15 mA, 49 mW.
- IO47 über 1 kΩ: rückwirkungsfrei. U61 treibt 3,3 mA mühelos. U61 und ESP32 hängen an derselben `V3V3`, eine Rückspeisung in einen stromlosen ESP32 gibt es nicht.
- Entladewiderstand 10 kΩ: 176 mW bei 42 V, 212 mW bei 46 V, 279 mW bei 52,8 V. Für 2512 (1 W) unkritisch.
- Verluste PSMN1R4-100ASE: 45 A bei 100 °C 1,11 W je FET, 4,46 W gesamt (Liste: 1,1 / 4,5 W). 60 A bei 100 °C 1,98 W je FET, 7,92 W gesamt. Beharrung bei 45 A: 67–91 °C mit 29 K/W, 107–138 °C mit 58 K/W (40–60 °C Umgebung). 60 A dauerhaft nur mit 29 K/W tragbar; die Hardware lässt 60 A nur 0,2 s zu.
- Q11: Pinbelegung stimmt (Basis 1 und Kollektor 3 an DIODE, Emitter 2 an `BATT_N`), 1 nF vorhanden. Schwelle 150 °C (140–160 °C).

## Simulationen

Aufruf im Ordner `sim/`:
- `python3 run_gate_sims.py` → `gate_ergebnisse.json`, Netzlisten `gate_*.cir` (ngspice 42).
- `python3 u5_sim.py` → `u5_ergebnisse.json`, Ausgabe in `u5_ergebnisse.txt`.
- `python3 ../rechnungen.py` → `rechnungen.txt`.

Annahmen der Gate-Simulation: FET als VDMOS-Modell, auf typische Datenblattwerte abgeglichen (1,1 mΩ, 25 A bei 4,5 V, Ciss 18,6 nF); je Bank ein Ersatz-FET, also ideale Stromaufteilung. Treiber: 12 V fest, PU 3,2 Ω, PD als Widerstand ohne 4-A-Grenze. Quelle 42 V, 70 mΩ, 2 µH. `SYS_BUS_P` 0,3 µF und TVS. Bus 940 µF mit 12,5 mΩ, Antriebe als 2981 µF hinter 10 mΩ / 1 µH. Keine Temperatur, kein Layout.

| Fall | Ergebnis |
|---|---|
| Einschalten 3921 µF, ohne Last | 3,8 A, 10–90 % in 35 ms, 3,4 J |
| Einschalten 8621 µF + 5 A | 12,0 A am Ende, 322 W Spitze, 8,8 J |
| Einschalten 3921 µF + 20 A ohmsch | 281 W Spitze, 9,4 J |
| Einschalten ohne C1 | 68 A Spitze, Rampe 2,5 ms |
| Abschalten 54 A | 0,45 µs mit C1, 0,41 µs ohne; `SYS_BUS_P` bis 51,2 V |
| Kurzschluss Klemme (5 mΩ, 100 nH) | Auslösung nach 16,5 µs bei 181 A; U_GS 23,8 V mit C1, 11,2 V ohne, 15,3 V mit Z-Diode |
| Kurzschluss Kabel (20 mΩ, 2 µH) | Auslösung nach 41,5 µs bei 130 A; U_GS 17,3 V |
| Kurzschluss Klemme mit UVLO von U2 | UVLO aus nach 6,6 µs, Neustart, 9,0 J, Abschaltung nach 13,5 ms |
| U5: 36→24 V für 50 ms | U5 meldet nicht, UVLO aus und wieder ein, Gate am Ende ein |
| U5: 36→24 V für 200 ms | U5 meldet nach 119 ms, verriegelt |
| U5: Start bei 42 V / 31 V | Freigabe nach 173 ms / 425 ms |

## Nicht geprüft

- Layout (Lage von C1/R2, Führung Q11 nach A3-36, Kühlflächen der FETs).
- Abgleich mit der Stückliste: `REV_A_BOM.json` ließ sich mit meinem Skript nicht auswerten.
- ESD-Diode TPD1E10B06 und der 2512-Widerstand: kein Datenblatt im Repository, Spannungsfestigkeit der Bauform nicht belegt.
- SOA von PSMN1R4-100ASE bei 125 °C aus den gestrichelten Kurven; hier nur die 25-°C-Werte aus dem Projekt und der Faktor 0,7.
- Ob U2 Gate gegen Source intern klemmt und ob der 60-V/µs-Grenzwert für Abschaltflanken gilt.
- Verhalten von `FLT_I`, wenn die UVLO vor der Kurzschlusserkennung abschaltet (Datenblatt beschreibt es nicht).
- ESR der Buskondensatoren (12,5 mΩ aus `kyc.txt` gelesen, Zuordnung der Spalte unsicher), Batterieimpedanz (Projektannahme).
- Datenblätter von U27/U28/U50/U54 und Einschaltverhalten der ESP32-Pins: nur Standardwerte der LVC-Familie angesetzt.
- WIMA MKS4 10 µF / 100 V: Maße und Isolationswiderstand nicht nachgelesen.
