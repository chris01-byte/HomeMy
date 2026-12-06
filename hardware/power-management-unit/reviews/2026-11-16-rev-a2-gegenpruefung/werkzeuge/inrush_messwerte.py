#!/usr/bin/env python3
"""Einschaltstrom des Motion-Gates mit den gemessenen Eingangskapazitäten (Stand 2026-12-06).

Gemessen (daten/messungen/): RobStride 00 72 µF, RobStride 02 286 µF, ESS23 202 µF (120 Hz).
Der 24-V-Lift-Wandler ist noch nicht ausgewählt; seine Eingangskapazität wird als Spanne gerechnet.
Modell und Vereinfachungen: inrush_sim.py (ein FET trägt den gesamten Strom).
Aufruf: python3 inrush_messwerte.py  (schreibt daten/inrush_sim_2026-12-06_ess23.json)
"""
import json, os
import _common as C
from inrush_sim import run, soa_asf, soa_ase

PLATINE = 940e-6
RS00, RS02, ESS23 = 72e-6, 286e-6, 202.4e-6
BASIS = PLATINE + 4 * RS00 + 8 * RS02 + 2 * ESS23
LIFT = (0.0, 470e-6, 1000e-6, 2200e-6, 4700e-6)
R_QUELLE = (0.060, 0.100)          # Akku-Innenwiderstand + Zuleitung, Annahme wie bei RS02
UV_LATCH = (27.89, 30.73)          # U5, GP-15

VARIANTEN = {
    "heute: ASF, kein Gate-C, 25 °C": dict(soa=soa_asf),
    "ASE, kein Gate-C, 25 °C": dict(soa=soa_ase),
    "ASE, kein Gate-C, 125 °C (0,7x)": dict(soa=soa_ase, derate=0.7),
    "ASE, Gate-C 47 nF, 125 °C (0,7x)": dict(soa=soa_ase, derate=0.7, C1=47e-9),
    "ASE, Gate-C 47 nF, 125 °C (0,7x), 5 A Last während Rampe": dict(soa=soa_ase, derate=0.7, C1=47e-9, Iload=5.0),
    "ASE, Gate-C 100 nF, 125 °C (0,7x)": dict(soa=soa_ase, derate=0.7, C1=100e-9),
}

if __name__ == "__main__":
    out = {"basis": f"{PLATINE*1e6:.0f} µF Platine + 4 × 72 µF RobStride 00 + 8 × 286 µF RobStride 02 "
                    f"+ 2 × 202,4 µF ESS23 = {BASIS*1e6:.0f} µF (gemessen 2026-12-06); dazu Lift-Wandler als Spanne",
           "annahmen": {"R_quelle_ohm": R_QUELLE, "uv_latch_V": UV_LATCH,
                        "soa_125C": "0,7 × 25-°C-Kurve (grob)", "modell": "inrush_sim.py, ein FET trägt alles"},
           "ergebnisse": {}}
    for lift in LIFT:
        cl = BASIS + lift
        for name, kw in VARIANTEN.items():
            r = run(cl, **kw)
            r["einbruch_V"] = [round(r["Ipk_A"] * x, 1) for x in R_QUELLE]
            # Leerlaufspannung, ab der der Einbruch die UV-Latch (obere Toleranz) erreichen kann
            r["uv_ausloesung_ab_leerlauf_V"] = [round(UV_LATCH[1] + d, 1) for d in r["einbruch_V"]]
            key = f"{cl*1e6:.0f}uF (Lift {lift*1e6:.0f} uF) | {name}"
            out["ergebnisse"][key] = r
            print(key, r["Ipk_A"], "A", r["ramp_ms"], "ms", "SOA", r["worst_ratio_vs_SOA_singleFET"],
                  "Einbruch", r["einbruch_V"])
    json.dump(out, open(os.path.join(C.OUT, "inrush_sim_2026-12-06_ess23.json"), "w", encoding="utf-8"),
              indent=1, ensure_ascii=False)
