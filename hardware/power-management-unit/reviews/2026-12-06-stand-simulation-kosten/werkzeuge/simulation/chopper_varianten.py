#!/usr/bin/env python3
"""Bremschopper-Regelschleife in ngspice für mehrere Varianten rechnen (Stand 2026-12-06).

Voraussetzung: ngspice 42 und die vier Herstellermodelle in modelle/ (siehe ../../SIMULATION.md).
Aufruf in diesem Verzeichnis: python3 chopper_varianten.py
Schreibt ../../daten/chopper_regelschleife_2026-12-06.json
"""
import json, os, re, subprocess, tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
DECK = os.path.join(HIER, "chopper_regelschleife.cir")
ZIEL = os.path.join(HIER, "..", "..", "daten", "chopper_regelschleife_2026-12-06.json")
T_ENDE_MS = 9.0

VARIANTEN = [  # (Name, R304, Rückspeisestrom in A)
    ("heutige Werte, 2 A", "10k", 2),
    ("heutige Werte, 5 A", "10k", 5),
    ("heutige Werte, 8 A", "10k", 8),
    ("heutige Werte, 10 A", "10k", 10),
    ("Vorschlag GP-17 (R304 = 9,76 kOhm), 5 A", "9.76k", 5),
]


def rechne(r304, i_regen):
    text = open(DECK, encoding="utf-8").read()
    text = text.replace(".param R304=10k", f".param R304={r304}").replace(".param IREGEN=5", f".param IREGEN={i_regen}")
    with tempfile.NamedTemporaryFile("w", suffix=".cir", dir=HIER, delete=False, encoding="utf-8") as f:
        f.write(text)
    try:
        aus = subprocess.run(["ngspice", "-b", os.path.basename(f.name)], cwd=HIER, capture_output=True,
                             text=True, timeout=900).stdout
    finally:
        os.remove(f.name)

    def wert(name, mit_zeit=False):
        m = re.search(rf"^{name}\s*=\s*([-+0-9.eE]+)(?:\s+at=\s*([-+0-9.eE]+))?", aus, re.M)
        if not m:
            return (None, None) if mit_zeit else None
        return (float(m.group(1)), float(m.group(2))) if mit_zeit else float(m.group(1))

    bus_max, t_max = wert("bus_max", True)
    f_hz = wert("f_chopper_hz")
    erg = {"u10_V": round(wert("u10"), 3), "bus_min_V": round(wert("bus_min"), 2), "bus_max_V": round(bus_max, 2),
           "bus_max_bei_ms": round(t_max * 1e3, 2), "f_chopper_kHz": round(f_hz / 1e3, 2) if f_hz else None,
           "i_bank_max_A": round(wert("i_bank_max"), 2)}
    if erg["bus_max_bei_ms"] >= T_ENDE_MS - 0.01:
        erg["hinweis"] = "Bus steigt am Ende des Zeitfensters noch: Chopper dauernd ein, Bank nimmt den Strom nicht auf"
    elif f_hz is None:
        erg["hinweis"] = "weniger als 13 Schaltspiele im Zeitfenster: Chopper fast dauernd ein"
    return erg


if __name__ == "__main__":
    version = subprocess.run(["ngspice", "--version"], capture_output=True, text=True).stdout
    out = {"werkzeug": re.search(r"ngspice-\d+", version).group(0) + ", set ngbehavior=psa",
           "schaltung": "chopper_regelschleife.cir: TPS7A4001, LM2901 (für LM339B), UCC27511, IPT015N10N5 Stufe L0, "
                        "940 µF mit 12,5 mΩ, Bank 5 Ω + 2 µH, Sprung des Rückspeisestroms bei 3 ms, Auswertung 4–9 ms",
           "vereinfachungen": ["Referenz als ideale 2,5-V-Quelle", "Freilaufdiode allgemein",
                               "Rückspeisung als ideale Stromquelle", "Motion-Gate, TPS3808-Freigabe, Optokoppler, "
                               "NTC-Fenster und 46-V-Komparator nicht enthalten", "nur typische Modellwerte"],
           "ergebnisse": {}}
    for name, r304, i in VARIANTEN:
        out["ergebnisse"][name] = rechne(r304, i)
        print(name, out["ergebnisse"][name])
    json.dump(out, open(ZIEL, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
