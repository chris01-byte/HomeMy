# Vorprüfung A3 – Bauteilwerte und Stückliste (ZWISCHENSTAND, wird ergänzt)

Stand 2026-12-07. Geprüft: A2-Netzliste (421 Bauteile, 257 Netze, frisch aus einer Kopie des Schaltplans exportiert),
`REV_A_BOM.json` (356 Positionen, 124 Zeilen), Leiterplatte (425 Footprints, per pcbnew auf einer Kopie gelesen),
Änderungsliste A3. Nichts im Repository wurde verändert.

## Befunde (vorläufig, Einzelheiten folgen)

| Nr. | Schwere | Bauteil/Netz | Was ist falsch | Beleg | Vorschlag | Sicherheit |
|---|---|---|---|---|---|---|
| ST-01 | mittel | C1, C8, C21, C26, C30, C200, C241 (7 ×) | Bestellnummer `GRM21BR72A104KA01L` ist bei keinem Händler auffindbar; es gibt `GRM21BR72A104KAC4L` (NRND) und `GCM21BR72A104KA37L` (aktiv). Die Stückliste hat für diese Zeile keinen Datenblattbeleg (`evidence: []`). | Händlersuche „No results were found for GRM21BR72A104KA01L“, `web/mpn_existenz.json` | `GCM21BR72A104KA37L` (0805, X7R, 100 V, 100 nF) | mittel |

(weitere Befunde folgen)

## Nachgerechnet und in Ordnung (vorläufig)

- Stückliste ↔ Netzliste: 356 von 356 Positionen stimmen in Referenz, Bauteilnummer, Footprint, Wert und DNP überein.
- Schaltplan ↔ Leiterplatte: 421 von 421 Footprints, Werte, DNP-Merker und alle Pad-Netze stimmen überein; zusätzlich nur H1–H4.
- Shunts RSH1/RSH2 (CSS4J-4026R-L500F, 10 W bei 70 °C Anschlusstemperatur): 50 A → 1,25 W (12,5 %), 60 A → 1,8 W (18 %), 80 A → 3,2 W (32 %).

## Simulationen

(keine Schaltungssimulation in diesem Teilauftrag; Skripte siehe unten)

## Nicht geprüft

(folgt)
