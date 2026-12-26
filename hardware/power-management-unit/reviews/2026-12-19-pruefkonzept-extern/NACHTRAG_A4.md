# Nachtrag zum Prüfkonzept: Prüfgegenstand ist Rev A4

Stand 2026-12-26. Das [Prüfkonzept](PRUEFKONZEPT.md) vom 2026-12-19 gilt mit allen Regeln, Prüfbereichen, Schweregraden und Formaten weiter. Dieser Nachtrag nennt, was für die überarbeitete Platine anders ist.

**Prüfgegenstand:** PMU Rev A4, 280 × 260 mm, PCB-SHA-256 `5f4d1eb54e787b1653cd3b9bd025a91125cf90acd358fdd211131f77b0ab93df`, KiCad 10.0.9. Alle Freigaben stehen auf `false`.

## 1. Welche Unterlage ersetzt welche

| Im Prüfkonzept genannt | Für A4 |
|---|---|
| `GESAMTUEBERSICHT.md` in diesem Ordner | [`../../rev-a4-layout-280x260/GESAMTUEBERSICHT.md`](../../rev-a4-layout-280x260/GESAMTUEBERSICHT.md) |
| `rev-a3-layout-280x260/kicad/`, `manufacturing/`, `reports/`, `release-status.json` | dieselben Ordner und Dateien unter `rev-a4-layout-280x260/` |
| `A3_ARBEITSPROTOKOLL.md`, `AENDERUNGSLISTE_A3.md` | zusätzlich `A4_ARBEITSPROTOKOLL.md` und `AENDERUNGSLISTE_A4.md` (Unterschiede A3 zu A4) |
| lesbarer Stromlaufplan A3 (13 Seiten) | bleibt Lesehilfe; für A4 gilt der KiCad-Export (19 Seiten) unter `rev-a4-layout-280x260/stromlaufplan/` |
| `PRUEFSTAND_ANLEITUNG.md` von A3 | `PRUEFSTAND_ANLEITUNG.md`, `MESSLISTE.md`, `WARTUNG.md` von A4 |
| `CONNECTOR_ASSEMBLY.md`, mechanische Unterlagen | `MONTAGE.md`, `mechanik/lochbild.csv`, `manufacturing/A4_EXTERNE_STUECKLISTE.csv` |
| Pins und Messbereiche in `FIRMWARE_ANFORDERUNGEN.md` | `FIRMWARE_PLATINENDATEN.md` |

## 2. Sollwerte

Zahlen im Prüfkonzept (zum Beispiel in B04 bis B10) beschreiben den Stand vom 2026-12-19. **Vergleichsmaßstab für A4 sind die Fenster in `MESSLISTE.md`, Abschnitt 4,** die aus den Bauteilwerten gerechnet sind. Sie sind wie alle Entwurfsangaben Behauptungen: Bitte unabhängig nachrechnen. Die wichtigsten Unterschiede:

| Größe | Prüfkonzept | A4 |
|---|---|---|
| Hauptschalter Überstrom | 80 A | typisch 81 A, 59 bis 105 A |
| Motion-Gate Überstrom | 60 A, 0,12–0,23 s | 58 bis 66 A, 0,11–0,21 s (Filter an den Messeingängen) |
| Hauptschalter Überspannung | 44–45 V | 43,2 bis 47,1 V |
| Sicherungen `U3`, `U4`: sicher ein | 31,4 V | ab 22,4 V, aus bei 15,9 bis 17,0 V |
| Taster gehalten, Hardware trennt | 4,1–9,5 s | 8,8 bis 23,3 s |
| Leitung zur Bremsbank | 1,5 mm² mit 15-A-Sicherung | 2 × 2,5 mm² ohne Sicherung |
| Lift-Wandler an `J8` | 20-A-Modul ohne Typenschild | Victron Orion-Tr 48/24-5A, galvanisch getrennt, auf 23,5 V gestellt (2026-12-26) |
| Akkustufen der Firmware | 33,5 / 33,0 / 31,5 V | 35,0 / 34,5 / 33,0 V, Einschalten ab 33,5 V |

## 3. Zusätzlich zu prüfen

Alle Prüfpunkte B01 bis B20 gelten für A4 vollständig. Besonders lohnt der Blick auf das, was neu gezeichnet ist:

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

Zusätzlich zu Abschnitt 7 des Prüfkonzepts: Gesamtübersicht A4, Abschnitt 8, und die Nachträge vom 2026-12-23 bis 2026-12-26 in `ENTSCHEIDUNGEN.md`. Prüfer dürfen und sollen widersprechen, wenn sie das Risiko anders bewerten.
