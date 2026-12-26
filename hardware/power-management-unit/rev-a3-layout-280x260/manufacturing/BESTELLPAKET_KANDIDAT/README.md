# Bestellpaket-Kandidat PMU Rev A3 – NICHT FREIGEGEBEN

**Nicht bestellen, solange `../../release-status.json` keine Fertigungs- und Bestückungsfreigabe nennt.** Dieses Paket enthält, was ein Fertiger für Angebot und Auftrag braucht. Es ist über SHA-256 an die Platine gebunden (PCB-SHA-256 `3082e9aa…b952`) und wird erzeugt mit:

```bash
python3 ../../werkzeuge/a3_bestellpaket.py
```

Das Skript bricht ab, wenn Platine, Entwurfssatz, letzte Prüfung und die Gegenprüfung mit gerbv nicht zusammenpassen.

## Inhalt

| Datei | Wofür |
|---|---|
| `HomeMy_PMU_A3_Gerber_Bohrdaten.zip` | elf Gerber-Lagen, Jobdatei, zwei Bohrdateien. Liegt nicht im Repository (aus `../DRAFT_NOT_RELEASED/` abgeleitet); das Skript erzeugt sie wiederholbar, SHA-256 `ea9ccdef97bb…` |
| `HomeMy_PMU_A3_PCB_fabrication_notes_EN.txt` | Angaben für den Leiterplattenfertiger (englisch) |
| `HomeMy_PMU_A3_BOM_Werksbestueckung.csv` | 378 SMD-Bauteile in 143 Zeilen, die das Werk beschafft und bestückt |
| `HomeMy_PMU_A3_Positionen_Werksbestueckung.csv` | Lage und Drehung dieser 378 Bauteile (mm, Ursprung wie die Gerber-Daten) |
| `HomeMy_PMU_A3_assembly_notes_EN.txt` | Angaben für den Bestücker (englisch): Umfang, nicht zu bestückende Plätze, Pastenschablone |
| `HomeMy_PMU_A3_Teile_nicht_vom_Werk.csv` | 19 bedrahtete Teile zum Selbstlöten, 6 Klemmen zum Einpressen, 5 leere Plätze |
| `MANIFEST.json` | Prüfsummen, Zahlen, Grundlagen und die Liste dessen, was vor einer Bestellung offen ist |

## Vor einer Bestellung offen

1. **Basismaterial: entschieden am 2026-12-18 (Tg 130).** Offen bleibt nur, welches Laminat der Fertiger dafür nennt. Die Press-fit-Unterlage des Projekts (`../../../rev-a/manufacturing/PCB_STACKUP_PRESSFIT.md`) verlangt FR-4 mit Tg 125–135 °C; nur dort hat der Klemmenhersteller das Einpressen qualifiziert. Die Angaben für den Fertiger nennen Tg 125–135 °C. Nennt der Fertiger ein Laminat knapp außerhalb (etwa Tg 140 °C), ist das vor der Bestellung zu klären.
2. **Freigaben.** Fertigung und Bestückung gibt nur der Projektinhaber frei.
3. **Rückmeldung des Fertigers.** Lagenaufbau mit gepressten Dicken, Durchsicht der Daten, Vorschau der Bestückung. Polarität und Drehlage aller ICs, Dioden und der MOSFETs dort bestätigen; die Drehwinkel stammen unverändert aus KiCad.
4. **Lieferbarkeit** der 143 Teilenummern ist nicht geprüft.
5. **Selbst zu beschaffen:** die Teile aus `HomeMy_PMU_A3_Teile_nicht_vom_Werk.csv` und die externen Teile aus `../A3_EXTERNE_STUECKLISTE.csv` (dort sind noch Posten offen).
6. **Einpressen der Klemmen J1–J6:** Presse, Stützmatrix und Ablauf nach der Press-fit-Unterlage; oder beim Fertiger anfragen.

## Reihenfolge nach der Lieferung

1. Sichtprüfung der bestückten Platinen, vor allem MOSFETs, Messwiderstände und die ICs mit 0,5-mm-Raster.
2. Die 19 bedrahteten Teile von Hand löten.
3. Erst nach allen Lötarbeiten die Klemmen J1–J6 einpressen: jeden Anschluss in einem Hub, Platine auf einer Stützmatrix.
4. Hohe Bauteile (C312, C313, D63) auf den vorgesehenen Flächen verkleben, D63 isolieren, Isolierkappen auf die Akkuklemmen.
5. Prüfungen nach `../../../verification-plan.md`. Kein Strom auf die Platine ohne Bestromungsfreigabe.
