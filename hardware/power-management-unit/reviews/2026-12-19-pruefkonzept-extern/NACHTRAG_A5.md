# Nachtrag zum Prüfkonzept: Prüfgegenstand ist Rev A5

Stand 2026-12-31. Das [Prüfkonzept](PRUEFKONZEPT.md) vom 2026-12-19 gilt mit allen Regeln, Prüfbereichen, Schweregraden und Formaten weiter. Dieser Nachtrag nennt, was für die überarbeitete Platine anders ist.

**Prüfgegenstand:** PMU Rev A5, 280 × 260 mm, PCB-SHA-256 `ba19af5896c03cff4fdd8e0d45fdc7a1bdaf66b9b4c5467563e9b95038b64b6a`, KiCad 10.0.9. Alle Freigaben stehen auf `false`. A5 ist A4 mit einem eigenen Schalter für Räder und Lift; kein Bauteil der A4 ist entfallen oder verschoben, geändert ist nur der Wert von `R40` (A5-07: 130 W für Rechner und L2). Der Nachtrag beschreibt deshalb beides: was A4 gegenüber dem Prüfkonzept ändert und was mit A5 dazukommt (Abschnitt 5).

## 1. Welche Unterlage ersetzt welche

| Im Prüfkonzept genannt | Für A5 |
|---|---|
| `GESAMTUEBERSICHT.md` in diesem Ordner | [`../../rev-a5-layout-280x260/GESAMTUEBERSICHT.md`](../../rev-a5-layout-280x260/GESAMTUEBERSICHT.md) |
| `rev-a3-layout-280x260/kicad/`, `manufacturing/`, `reports/`, `release-status.json` | dieselben Ordner und Dateien unter `rev-a5-layout-280x260/` |
| `A3_ARBEITSPROTOKOLL.md`, `AENDERUNGSLISTE_A3.md` | zusätzlich `A4_ARBEITSPROTOKOLL.md` und `AENDERUNGSLISTE_A4.md` unter `rev-a4-layout-280x260/` (A3 zu A4) und `A5_ARBEITSPROTOKOLL.md` und `AENDERUNGSLISTE_A5.md` unter `rev-a5-layout-280x260/` (A4 zu A5) |
| lesbarer Stromlaufplan A3 (13 Seiten) | bleibt Lesehilfe; für A5 gilt der KiCad-Export (21 Seiten) unter `rev-a5-layout-280x260/stromlaufplan/` |
| `PRUEFSTAND_ANLEITUNG.md` von A3 | `PRUEFSTAND_ANLEITUNG.md` (zwei Teile), `MESSLISTE.md`, `WARTUNG.md` von A5 |
| `CONNECTOR_ASSEMBLY.md`, mechanische Unterlagen | `MONTAGE.md`, `mechanik/lochbild.csv`, `manufacturing/A5_EXTERNE_STUECKLISTE.csv` |
| Pins und Messbereiche in `FIRMWARE_ANFORDERUNGEN.md` | `FIRMWARE_PLATINENDATEN.md` |

## 2. Sollwerte

Zahlen im Prüfkonzept (zum Beispiel in B04 bis B10) beschreiben den Stand vom 2026-12-19. **Vergleichsmaßstab sind die Fenster in `MESSLISTE.md`, Abschnitt 4,** die aus den Bauteilwerten gerechnet sind. Sie sind wie alle Entwurfsangaben Behauptungen: Bitte unabhängig nachrechnen. Die wichtigsten Unterschiede:

| Größe | Prüfkonzept | A4 und A5 |
|---|---|---|
| Hauptschalter Überstrom | 80 A | typisch 81 A, 59 bis 105 A |
| Motion-Gate Überstrom | 60 A, 0,12–0,23 s | 58 bis 66 A, 0,11–0,21 s (Filter an den Messeingängen) |
| Hauptschalter Überspannung | 44–45 V | 43,2 bis 47,1 V |
| Sicherungen `U3`, `U4`: sicher ein | 31,4 V | ab 22,4 V, aus bei 15,9 bis 17,0 V |
| Taster gehalten, Hardware trennt | 4,1–9,5 s | 8,8 bis 23,3 s |
| Leitung zur Bremsbank | 1,5 mm² mit 15-A-Sicherung | 2 × 2,5 mm² ohne Sicherung |
| Lift-Wandler an `J8` | 20-A-Modul ohne Typenschild | Victron Orion-Tr 48/24-5A, galvanisch getrennt, auf 23,5 V gestellt (2026-12-26) |
| Wandler an `J9` | Modul ohne Typenschild, nur Rechner | Victron Orion-Tr 48/12, galvanisch getrennt, auf 12,0 V gestellt, für Rechner und L2 (2026-12-31) |
| Stromgrenze `U3` (Rechner) | rund 3 A | 5,4 bis 6,2 A, mindestens 130 W am 12-V-Wandler (2026-12-31) |
| Akkustufen der Firmware | 33,5 / 33,0 / 31,5 V | 35,0 / 34,5 / 33,0 V, Einschalten ab 33,5 V |

## 3. Zusätzlich zu prüfen

Alle Prüfpunkte B01 bis B20 gelten vollständig. Besonders lohnt der Blick auf das, was neu gezeichnet ist:

| Bereich | Neu in A4 (Kennung in `AENDERUNGSLISTE_A4.md`) |
|---|---|
| B04, B16 | gedämpfter Elko am Systembus, Versorgung von `U1` über `R504`/`D503`, Schutzdioden `D501`/`D502` (A4-01, A4-02, A4-04, A4-06) |
| B05, B11 | 100 Ω an den Motion-Gates, Filter an `U2` und seine Wirkung auf Schwelle und Strommessung (A4-03, A4-05, A4-09, A4-10) |
| B07, B08 | Löschwege mit RC-Gliedern, Ableitwiderstände am Empfänger, zweite Vias, neue Stopp-Schleife mit Masse in der Mitte, `C204` = 2,2 µF (A4-11 bis A4-14, A4-26) |
| B09 | neue Teiler und Stromgrenze der eFuses (A4-20) |
| B10 | Versorgung des Choppers über `D504`, engere Teiler (A4-08, A4-20) |
| B12 | Schutz am Dienststecker, CAN-Masse je Stecker, Schirmableitung (A4-15 bis A4-17) |
| B14, B15, B17 | Kupferänderungen, 0,5-mm-Abstände an 42 V, Bohrungen 0,30 mm, Oberfläche Zinn, Dicke 1,60 bis 1,86 mm (A4-21 bis A4-23) |
| B19 | Messliste und Prüfstand-Anleitung: Sind alle Schritte ausführbar, sicher und die Sollwerte richtig? |

## 4. Bewusst entschieden seit dem Prüfkonzept

Zusätzlich zu Abschnitt 7 des Prüfkonzepts: Gesamtübersicht A5, Abschnitt 8, und die Nachträge vom 2026-12-23 bis 2026-12-27 in `ENTSCHEIDUNGEN.md`. Prüfer dürfen und sollen widersprechen, wenn sie das Risiko anders bewerten.

## 5. Neu in A5: eigener Schalter für Räder und Lift

Zweck, Schaltung, Rechnung und Fehlerfälle: [`../2026-12-27-eigener-schalter-raeder-lift/`](../2026-12-27-eigener-schalter-raeder-lift/README.md). Teile und Netze: [`AENDERUNGSLISTE_A5.md`](../../rev-a5-layout-280x260/AENDERUNGSLISTE_A5.md), Blätter `13_a5_schalter` und `14_a5_freigabe`. Regeln der Firmware: [`pmu-arms-hold.md`](../../../../contracts/hardware/pmu-arms-hold.md).

| Bereich | Bitte prüfen |
|---|---|
| B05, B11 | `U601` (TPS48111LQDGXRQ1), `Q601`, `RSH3`: Schwellen, Zeitglied, Verhalten nach dem Auslösen, Einschalten auf Last und auf einen Schluss |
| B05, B14 | Kurzschluss an `J7` und in seinem Kabel: Spannung am Transistor und am SRC-Anschluss von `U601` (Grenze −30 V). Gerechnet mit `werkzeuge/a5_schleife.py` und `a5_kurzschluss.py`; bitte unabhängig nachrechnen |
| B07 | Freigabe `U602`: Kann ein einzelner Fehler dort den bisherigen Weg der Freigabe zu `U2` oder den Not-Halt stören? |
| B08, B11 | ESP32 IO46, IO3 und IO20 beim Start; Spannungsteiler `R630`, `R623`, `R624` über `U65` Kanal 3 |
| B14, B15 | neuer Leistungsweg auf In1 und In2 unter der Rückleitung des linken Arms, Randschiene zu `J12` nur noch auf der Unterseite |
| B19 | Schritte 7.1 bis 7.10 (Einspeisung jetzt an `J3`) und 8.17 bis 8.21 der Prüfstand-Anleitung |
