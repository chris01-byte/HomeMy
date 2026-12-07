#!/usr/bin/env python3
"""Einschalten des Motion-Gates mit Gate-Kondensator: PSMN1R0-100ASF gegen -ASE (F10, 2026-12-07).

Frage: Reicht die lieferbare ASF-Ausführung, wenn der Gate-Kondensator aus E2a das Einschalten verlangsamt?
Modell, SOA-Kurven und Vereinfachungen aus ../../2026-11-16-rev-a2-gegenpruefung/werkzeuge/inrush_sim.py:
Sourcefolger, ein FET trägt den gesamten Strom, SOA bei 125 °C grob als 0,7 × 25-°C-Kurve.
Buskapazität wie in inrush_messwerte.py (gemessen 2026-12-06), Lift-Wandler als Spanne.
Kein Ersatz für eine Messung.

Aufruf: python3 a3_einschalten_asf_ase.py  (schreibt ../daten/a3_einschalten_asf_ase.json)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "2026-11-16-rev-a2-gegenpruefung", "werkzeuge"))
from inrush_sim import run, soa_asf, soa_ase  # noqa: E402

BASIS = 940e-6 + 4 * 72e-6 + 8 * 286e-6 + 2 * 202.4e-6  # 3921 µF
LIFT = {"ohne Lift-Wandler": 0.0, "Lift 470 µF": 470e-6, "Lift 4,7 mF": 4700e-6}
FETS = {"ASF": soa_asf, "ASE": soa_ase}
GATE_C = {"47 nF": 47e-9, "100 nF": 100e-9}
TEMP = {"25 °C": 1.0, "125 °C (0,7x)": 0.7}
LAST = {"keine Last": 0.0, "5 A Last": 5.0}


def main():
    out = {"basis_uF": round(BASIS * 1e6), "modell": "inrush_sim.py, ein FET trägt alles", "ergebnisse": {}}
    for ln, lc in LIFT.items():
        for fn, soa in FETS.items():
            for gn, cg in GATE_C.items():
                for tn, der in TEMP.items():
                    for an, il in LAST.items():
                        r = run(BASIS + lc, soa=soa, C1=cg, derate=der, Iload=il)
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
