#!/usr/bin/env python3
"""Einschalten des Motion-Gates mit Gate-Kondensator: PSMN1R0-100ASF, -ASE und PSMN1R4-100ASE (F10, 2026-12-07).

Frage: Reicht die lieferbare ASF-Ausführung oder die lieferbare PSMN1R4-100ASE (gleiches Gehäuse CCPAK1212),
wenn der Gate-Kondensator aus E2a das Einschalten verlangsamt?
Modell, SOA-Kurven und Vereinfachungen aus ../../2026-11-16-rev-a2-gegenpruefung/werkzeuge/inrush_sim.py:
Sourcefolger, ein FET trägt den gesamten Strom, SOA bei 125 °C grob als 0,7 × 25-°C-Kurve.
Buskapazität wie in inrush_messwerte.py (gemessen 2026-12-06), Lift-Wandler als Spanne.
SOA von PSMN1R4-100ASE: Vorläufiges Datenblatt 2024-10-08, Fig. 3, Tmb = 25 °C, abgelesen bei 40 V und 50 V,
als Potenzgesetz über VDS; „ASE Tabelle“ ist dieselbe Ablesung für PSMN1R0-100ASE (Datenblatt 2025-10-20)
zum Vergleich, das ältere Modell soa_ase ist vorsichtiger. Für PSMN1R4-100ASE ist die Gate-Kapazität
nach Ciss (18,6 statt 23,2 nF) und die Miller-Kapazität nach QGD (36,5 statt 62 nC) kleiner angesetzt:
Das macht das Einschalten schneller und ist damit die ungünstigere Annahme.
Kein Ersatz für eine Messung.

Aufruf: python3 a3_einschalten_asf_ase.py  (schreibt ../daten/a3_einschalten_asf_ase.json)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "2026-11-16-rev-a2-gegenpruefung", "werkzeuge"))
import math  # noqa: E402
from inrush_sim import run, soa_asf, soa_ase  # noqa: E402

# (Pulsdauer s, Strom bei 40 V in A, Exponent k aus der 40-V/50-V-Ablesung), I(V) = I40 * (40/V)^k
SOA_1R4 = [(1e-4, 150.0, 1.0), (1e-3, 57.8, 1.0), (1e-2, 27.2, 1.01), (1e-1, 13.9, 1.34), (1.0, 7.7, 1.35)]
SOA_ASE_TAB = [(1e-4, 262.0, 1.0), (1e-3, 106.0, 1.04), (1e-2, 45.1, 1.33), (1e-1, 16.0, 1.44), (1.0, 6.7, 1.22)]


def soa_table(table):
    def soa(vds, t):
        v = max(vds, 1.0)
        pts = [(tp, i40 * (40.0 / v) ** k) for tp, i40, k in table]
        if t <= pts[0][0]:
            return pts[0][1]
        for (t0, i0), (t1, i1) in zip(pts, pts[1:]):
            if t <= t1:
                f = (math.log10(t) - math.log10(t0)) / (math.log10(t1) - math.log10(t0))
                return 10 ** (math.log10(i0) + f * (math.log10(i1) - math.log10(i0)))
        return pts[-1][1]
    return soa

BASIS = 940e-6 + 4 * 72e-6 + 8 * 286e-6 + 2 * 202.4e-6  # 3921 µF
LIFT = {"ohne Lift-Wandler": 0.0, "Lift 470 µF": 470e-6, "Lift 4,7 mF": 4700e-6}
# Name: (SOA, Gate-Source-Kapazität gesamt, Crss bei 50 V für das Modell)
FETS = {"ASF": (soa_asf, None, 123e-12), "ASE": (soa_ase, None, 123e-12),
        "ASE Tabelle": (soa_table(SOA_ASE_TAB), None, 123e-12),
        "1R4-ASE": (soa_table(SOA_1R4), 4 * 24e-9 * 18.6 / 23.2 + 2 * 5e-9, 123e-12 * 36.5 / 62)}
GATE_C = {"47 nF": 47e-9, "100 nF": 100e-9}
TEMP = {"25 °C": 1.0, "125 °C (0,7x)": 0.7}
LAST = {"keine Last": 0.0, "2 A Last": 2.0, "5 A Last": 5.0}


def main():
    out = {"basis_uF": round(BASIS * 1e6), "modell": "inrush_sim.py, ein FET trägt alles", "ergebnisse": {}}
    for ln, lc in LIFT.items():
        for fn, (soa, cgs, c50) in FETS.items():
            for gn, cg in GATE_C.items():
                for tn, der in TEMP.items():
                    for an, il in LAST.items():
                        r = run(BASIS + lc, soa=soa, C1=cg, derate=der, Iload=il, Cgs=cgs, c50=c50)
                        key = f"{ln} | {fn} | Gate-C {gn} | {tn} | {an}"
                        out["ergebnisse"][key] = {k: r[k] for k in ("ramp_ms", "Ipk_A", "Ppk_W", "E_J",
                                                                   "worst_ratio_vs_SOA_singleFET")}
    path = os.path.join(HERE, "..", "daten", "a3_einschalten_asf_ase.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    for k, v in out["ergebnisse"].items():
        print(f"{k:70s} Ausnutzung {v['worst_ratio_vs_SOA_singleFET']:.2f}")


if __name__ == "__main__":
    main()
