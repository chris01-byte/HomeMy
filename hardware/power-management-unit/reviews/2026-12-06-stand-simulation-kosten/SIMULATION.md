# Was sich jetzt simulieren lässt (2026-12-06)

Geprüft wurde, ob die drei gezielten Simulationen mit frei verfügbaren Mitteln machbar sind: ngspice 42 mit den Modellen der Bauteilhersteller. Die Modelle wurden geladen, einzeln getestet und, wo möglich, zusammengeschaltet. Am KiCad-Projekt wurde nichts geändert.

## Ergebnis

| Frage | jetzt in ngspice möglich? | Stand |
|---|---|---|
| Bremschopper: hält die Regelschleife den Bus? | **ja** | Regelschleife läuft, erste Ergebnisse unten. Für eine Auslegung fehlt der ungünstigste Bremsfall (Angabe A5). |
| Motion-Gate: Einschaltstrom, Belastung der FETs, Einbruch der Akkuspannung | **nein** | Das Modell des TPS48110 ist verschlüsselt. Die Frage ist mit dem vorhandenen Rechenmodell beantwortet; den Nachweis liefert die Messung am Prototyp. |
| Wake-Logik: Einschalten, Halten, Abschalten | **nein**, nicht mit Herstellermodellen | Für sechs Schlüsselbausteine gibt es kein lesbares Modell. Sinnvoll ist stattdessen eine Simulation auf Logikebene. |

## 1. Bremschopper

**Aufbau:** `werkzeuge/simulation/chopper_regelschleife.cir`. Enthalten sind der 10-V-Regler U30, der Komparator U32A mit Teiler und Rückkopplung, der Treiber U33, der Schalter Q40, die Widerstandsbank (5 Ω) und 940 µF Buskapazität. Bei 3 ms springt ein Rückspeisestrom auf den Bus.

**Ergebnisse** (`daten/chopper_regelschleife_2026-12-06.json`):

| Fall | Busspannung | Schaltfrequenz | Bewertung |
|---|---|---|---|
| heutige Werte, 2 A Rückspeisung | 42,38–43,00 V | 3,1 kHz | geregelt |
| heutige Werte, 5 A | 42,38–43,00 V | 4,2 kHz | geregelt |
| heutige Werte, 8 A | 42,39–43,01 V | — | Chopper fast dauernd ein |
| heutige Werte, 10 A | steigt, 47,9 V nach 6 ms | — | **nicht mehr gehalten** |
| Vorschlag GP-17 (R304 = 9,76 kΩ), 5 A | 43,37–44,00 V | 4,4 kHz | geregelt |

**Was das zeigt:**
- Die Schwellen aus der Handrechnung stimmen: heute 43,00 / 42,40 V, mit dem Vorschlag zu GP-17 43,99 / 43,39 V.
- Die Bank nimmt bei 43 V höchstens 8,6 A auf (370 W). Speisen die Antriebe mehr zurück, steigt der Bus weiter. Das Modell enthält weder den 46-V-Komparator noch die Schutzdioden; was dann geschieht, zeigt es nicht.
- Deshalb entscheidet die Angabe A5 (welche Antriebe bremsen gleichzeitig, mit welchem Strom) darüber, ob die Bank reicht.

**Vereinfachungen:** Referenz U31 als ideale 2,5-V-Quelle, Freilaufdiode allgemein, Rückspeisung als ideale Stromquelle, nur 940 µF (mit angeschlossenen Antrieben sind es 3921 µF, die Frequenz sinkt dann etwa auf ein Viertel), nur typische Modellwerte. Nicht enthalten: Freigabe über U36, Q41–Q44, Optokoppler, NTC-Fenster, 46-V-Komparator, Erwärmung der Widerstände.

**Nächste Schritte, wenn A5 vorliegt:** Bremsverlauf statt Stromsprung einsetzen, 3921 µF, Toleranzgrenzen der Schwellen, Verlustleistung in Q40 mit dem thermischen Modell (Stufe L3), Energie in der Bank gegen die Impulsbelastbarkeit der Widerstände.

## 2. Motion-Gate

**Warum es in ngspice nicht geht:**
- TPS48110-Q1 (U2): Texas Instruments veröffentlicht nur ein verschlüsseltes PSpice-Modell. ngspice kann es nicht lesen.
- PSMN1R0-100ASF/-ASE (Q7–Q10): Die Nexperia-Seite weist automatische Abrufe ab. Das Modell muss von Hand geladen werden.
- SN74LVC1G74 (Latch): nur als IBIS-Modell verfügbar, das die Funktion nicht beschreibt.
- Auch das Modell des Hauptschalters LM74930-Q1 (U1) lädt nicht.

**Was stattdessen vorliegt:** das Rechenmodell `../2026-11-16-rev-a2-gegenpruefung/werkzeuge/inrush_sim.py` mit den gemessenen Kapazitäten (`inrush_messwerte.py`). Es rechnet die Rampe aus Gate-Strom und Miller-Kapazität und vergleicht mit der SOA-Kurve des Datenblatts. Ergebnis: heute SOA-Ausnutzung 1,68; mit ASE-Variante und 47 nF Gate-Kondensator höchstens 0,49. Der Abstand ist so groß, dass ein genaueres Modell die Entscheidung nicht ändert.

**Wege zu einer genaueren Aussage:**

| Weg | Aufwand | liefert |
|---|---|---|
| Messung am Prototyp: Einschalten mit Stromzange und Oszilloskop. Vorschlag: zuerst auf eine Kondensatorbank (4 mF) statt auf die Antriebe | im Inbetriebnahmeplan vorgesehen (`verification-plan.md`, Stufe V3, „Inrush“) | den eigentlichen Nachweis |
| „PSpice for TI" (kostenloses Windows-Programm von Texas Instruments) | Installation, Schaltung neu eingeben | liest die verschlüsselten TI-Modelle (TPS48110, LM74930, TPS26631); das Nexperia-Modell muss zusätzlich eingebunden werden |
| ngspice mit Nexperia-Modell und nachgebildetem Gate-Treiber (Stromquelle nach Datenblatt) | Modell von Hand laden, etwa ein halber Tag | genaueres FET-Verhalten als das Rechenmodell, aber weiterhin kein Herstellermodell des Treibers |

**Empfehlung:** keine weitere Simulation vor Revision A3. Die Messung am Prototyp verlangt der Inbetriebnahmeplan ohnehin.

Nebenergebnis: Der Unterspannungs-Komparator U5 (TLV3011B) schaltet im Modell bei 29,23 V fallend und gibt bei 29,38 V frei. Das bestätigt den Rechenwert 29,31 V.

## 3. Wake-Logik

**Was fehlt:** LTC2954-1, LTC6993-1 und LT3014B (die Seite von Analog Devices weist automatische Abrufe ab; diese Bausteine sind üblicherweise in LTspice enthalten, nicht nachgeprüft), SN74LVC1G74 (nur IBIS), TPS3431 (kein Modell gefunden), TLV1117LV33 (verschlüsselt).

**Was läuft:** TPS3839G33 und die Gatter 1G11, 1G14, 1G17, 1G32 und 2G00. Latches aus Gattern rechnen nur mit definiertem Startzustand.

**Empfehlung:** Die Fragen an die Wake-Logik sind Fragen nach Reihenfolge und Zuständen (Tastendruck, Startfenster 5 s, Halten durch den ESP32, Watchdog, Abschalten, Verhalten bei Unterspannung). Dafür eignet sich eine Simulation auf Logikebene besser als SPICE: Bausteine als Zustände und Verzögerungen aus dem Datenblatt, Verschaltung aus der Netzliste, dazu der Zustandsautomat des ESP32. Das lässt sich ohne Herstellermodelle bauen und deckt zugleich Schritt 6 aus `CURRENT_STATE.md` ab. Noch nicht begonnen.

## 4. Weitere Bausteine

- eFuses TPS26631 (U3, U4): Modell verschlüsselt. Die Einschaltrampe der Wandlerabgänge lässt sich nur in PSpice for TI simulieren. Sinnvoll erst, wenn die Wandler ausgewählt sind (Angabe A2).
- Übersicht aller geprüften Modelle mit Quelle und Beobachtung: `daten/simulationsmodelle_2026-12-06.csv`.

## Nachrechnen

Herstellermodelle sind nicht im Repository, weil keine Datei eine Weitergabe erlaubt.

1. ngspice 42 installieren.
2. Vier Dateien laden und nach `werkzeuge/simulation/modelle/` kopieren (der Ordner ist von Git ausgenommen):

   | Datei | Quelle |
   |---|---|
   | `tps7a4001_trans.lib` | ti.com/lit/zip/SLVM135 |
   | `lm2901.lib` | ti.com/lit/zip/SLCJ010 |
   | `UCC27511_TRANS.LIB` | ti.com/lit/zip/SLUM488 |
   | `OptiMOS5_100V_Spice.lib` | Infineon, Produktseite IPT015N10N5, Paket „MOSFET OptiMOS 100 V N-Channel PSpice", Ordner `OptiMOS5` |

3. In `werkzeuge/simulation/` aufrufen:

   ```bash
   python3 chopper_varianten.py
   ```

   Ein einzelner Lauf: `ngspice -b chopper_regelschleife.cir`. Die Datei `.spiceinit` im selben Ordner schaltet die PSpice-Kompatibilität ein. Ein Lauf dauert rund 4 s.

## Grenzen

- Alle Ergebnisse sind Funktionstests mit typischen Modellwerten. Die Modelle wurden nicht gegen Datenblattkurven geprüft.
- „Kein Modell gefunden" stützt sich auf die abgerufenen Produktseiten vom 2026-12-06.
- Ob das Nexperia-Modell und die Modelle von Analog Devices in ngspice laufen, ist nicht geprüft.
