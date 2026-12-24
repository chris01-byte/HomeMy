#!/usr/bin/env python3
"""Alle Chopper-Simulationen der A3-Vorpruefung rechnen. Aufruf in diesem Ordner: python3 simulationen.py [schleife|flanke]
Voraussetzung: ngspice 42, .spiceinit (set ngbehavior=psa), vier Herstellermodelle in modelle/.
Schreibt simulation_ergebnisse.json."""
import json, os, re, subprocess, tempfile
HIER = os.path.dirname(os.path.abspath(__file__))
def lauf(deck, params, tvs=None, lm2901=False):
    text = open(os.path.join(HIER, deck), encoding="utf-8").read()
    for k, v in params.items():
        text, n = re.subn(rf"^\.param {k}=.*$", f".param {k}={v}", text, flags=re.M)
        assert n == 1, k
    if lm2901:  # Gegenprobe: Herstellermodell des Komparators, ohne Schrittweitenbegrenzung
        text = re.sub(r"^BCMP .*\nRCMP .*\nCCMP .*\nSOC .*\n\.model SWOC .*$", "XU32A sense ref v10 0 req LM2901", text, flags=re.M)
        text = text.replace(".tran 1u 40m 0 5u", ".tran 1u 40m")
        assert "XU32A sense" in text and "BCMP" not in text
    if tvs:
        text = text.replace("BV=50.3 IBV=1m RS=0.88", f"BV={tvs[0]} IBV=1m RS={tvs[1]}")
    with tempfile.NamedTemporaryFile("w", suffix=".cir", dir=HIER, delete=False, encoding="utf-8") as f:
        f.write(text)
    try:
        aus = subprocess.run(["ngspice", "-b", os.path.basename(f.name)], cwd=HIER, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=1500).stdout
    finally:
        os.remove(f.name)
    erg = {}
    for m in re.finditer(r"^(\w+)\s*=\s*([-+0-9.eE]+)", aus, re.M):
        erg[m.group(1)] = float(m.group(2))
    if "tg1" in erg and "tg2" in erg:
        erg["f_chopper_Hz"] = round(10 / (erg["tg2"] - erg["tg1"]), 1)
    if "timestep too small" in aus.lower() or "aborted" in aus.lower():
        erg["fehler"] = "ngspice meldet Konvergenzproblem"
    return erg
if __name__ == "__main__":
    import sys
    ziel = os.path.join(HIER, "simulation_ergebnisse.json")
    out = json.load(open(ziel, encoding="utf-8")) if os.path.exists(ziel) else {}
    teil = sys.argv[1] if len(sys.argv) > 1 else "alles"
    if teil in ("alles", "schleife"):
        S = "chopper_schleife_3921.cir"
        out["regelschleife_3921uF"] = {f"{i} A": lauf(S, {"IREGEN": i}) for i in (2, 5, 8, 8.6)}
        out["regelschleife_940uF"] = {f"{i} A (nur Platine, CEXT 1 nF)": lauf(S, {"IREGEN": i, "CEXT": "1n"}) for i in (4.3, 5)}
        out["gegenprobe_LM2901_Herstellermodell"] = {"5 A, 3921 uF": lauf(S, {"IREGEN": 5}, lm2901=True)}
        out["ueber_8A6"] = {"9.5 A": lauf(S, {"IREGEN": 9.5}), "12 A, VBR 50.3 V": lauf(S, {"IREGEN": 12}),
                            "12 A, VBR 47.8 V": lauf(S, {"IREGEN": 12}, tvs=(47.8, 0.995))}
        out["kabelkurzschluss_J12"] = {"5 A, Bank 30 mOhm + 1 uH": lauf(S, {"IREGEN": 5, "RBANK": "30m", "LBANK": "1u"})}
        for k in ("regelschleife_3921uF", "regelschleife_940uF", "gegenprobe_LM2901_Herstellermodell", "ueber_8A6", "kabelkurzschluss_J12"):
            for n, e in out[k].items():
                print(k, n, e, flush=True)
    if teil in ("alles", "flanke"):
        out["schaltflanke"] = {}
        for lb, ll, rg in (("1u", "30n", 2.2), ("2u", "30n", 2.2), ("20u", "30n", 2.2), ("2u", "60n", 2.2), ("2u", "30n", 10)):
            k = f"LBANK {lb}, LLOOP {ll}, R320 {rg}"
            out["schaltflanke"][k] = lauf("chopper_schaltflanke.cir", {"LBANK": lb, "LLOOP": ll, "RGOFF": rg})
            print(k, out["schaltflanke"][k], flush=True)
    json.dump(out, open(ziel, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
