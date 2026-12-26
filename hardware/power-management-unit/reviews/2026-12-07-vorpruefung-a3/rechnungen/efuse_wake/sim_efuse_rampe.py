#!/usr/bin/env python3
"""Einschaltrampe der eFuses U3/U4 (TPS26631) in eine Wandler-Eingangskapazitaet.

Aufruf:  python3 sim_efuse_rampe.py     -> druckt Tabelle, schreibt ergebnisse_efuse_rampe.json

Modell (Vereinfachungen):
- Ausgang folgt der dVdT-Rampe (Steilheit = GAIN*I(dVdT)/C(dVdT)), solange der FET-Strom unter I(OL) bleibt.
  Waehrend des Hochlaufs gilt 1 x I(OL) (PGOOD low, Datenblatt 8.3.7.1.2).
- Thermik: Foster-Netz, angepasst an Fig. 6-18 "Thermal Shutdown Time vs Power Dissipation" (EVM, abgelesen,
  Ablesefehler etwa +-20 %). Zth(t) = (165 degC - TA) / P fuer die abgelesene Zeit t.
- Thermische Regelung: ab T(J_REG) wird der Strom zurueckgenommen (einfacher P-Regler), Zeitgrenze t(Treg_timeout).
  Laeuft sie ab, schaltet der Baustein ab (MODE offen = bleibt aus).
- Last: reiner Kondensator, wahlweise zusaetzlich Wandler als Konstantleistungslast, der ab U_ein startet
  (kein Sanftanlauf des Wandlers modelliert = unguenstigste Annahme).
- Zuleitung, ESR und Busspannungseinbruch sind nicht modelliert. Eingang fest 42 V.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

# Fig. 6-18, abgelesen: (P in W, Zeit bis Abschaltung in ms)
FIG_25 = [(10, 450), (12, 130), (20, 55), (30, 28), (40, 15), (50, 10), (70, 5.5), (100, 3.0), (200, 1.2), (350, 0.6)]
FIG_85 = [(10, 95), (20, 22), (30, 9.5), (50, 4.0), (70, 2.7), (100, 1.9), (200, 0.75), (350, 0.33)]
TAUS = [0.3e-3, 3e-3, 30e-3, 0.3, 20.0]          # s
RTH_JA = 31.4                                      # K/W, Tab. 6.4 (RGE)


def fit_foster():
    pts = [(t * 1e-3, (165 - 25) / p) for p, t in FIG_25] + [(t * 1e-3, (165 - 85) / p) for p, t in FIG_85]
    r = [0.5, 1.5, 4.0, 8.0, 17.4]
    for _ in range(4000):                           # Koordinatenabstieg, R >= 0, Summe = RthJA
        for k in range(len(r) - 1):
            num = den = 0.0
            for t, z in pts:
                a = [1 - math.exp(-t / tau) for tau in TAUS]
                rest = sum(r[j] * a[j] for j in range(len(r)) if j != k)
                num += a[k] * (z - rest) / z ** 2   # relative Fehler gewichten
                den += a[k] ** 2 / z ** 2
            r[k] = max(0.0, num / den)
        r[-1] = max(0.0, RTH_JA - sum(r[:-1]))
    err = max(abs(sum(r[j] * (1 - math.exp(-t / TAUS[j])) for j in range(len(r))) / z - 1) for t, z in pts)
    return r, err


R_FOSTER, FIT_ERR = fit_foster()


def simulate(c_uf, iol, slew, ta, treg=145.0, t_timeout=2.54, vin=42.0,
             p_load=0.0, v_on=8.0, v_off=7.5, t_delay=0.0, dt=10e-6, t_end=3.2):
    c = c_uf * 1e-6
    v = 0.0
    temps = [0.0] * len(TAUS)
    t = 0.0
    i_peak = tj_peak = e_fet = 0.0
    t_lim = t_reg = 0.0
    reg_start = None
    conv_on = False
    conv_t0 = None
    t_done = None
    status = "ok"
    while t < t_end:
        if not conv_on and v >= v_on and p_load > 0:
            if conv_t0 is None:
                conv_t0 = t
            if t - conv_t0 >= t_delay:
                conv_on = True
        if conv_on and v < v_off:
            conv_on = False
            conv_t0 = None
        i_load = p_load / max(v, 1.0) if conv_on else 0.0
        v_target = min(vin, slew * t)
        i_want = c * slew + i_load if v < v_target - 1e-3 else i_load
        if v >= vin - 0.2:
            i_want = i_load
        tj = ta + sum(temps)
        i_therm = iol * max(0.0, min(1.0, (treg + 1.0 - tj) / 2.0))
        i_fet = min(i_want, iol, i_therm) if v < vin - 0.2 else i_load
        if i_want > iol and i_fet >= iol - 1e-9:
            t_lim += dt
        if i_therm < min(i_want, iol):
            t_reg += dt
            if reg_start is None:
                reg_start = t
        if reg_start is not None and t - reg_start > t_timeout and v < vin - 0.2:
            status = "Abschaltung nach Zeitgrenze der thermischen Regelung (bleibt aus)"
            break
        p = (vin - v) * i_fet
        for k, tau in enumerate(TAUS):
            temps[k] += dt * (p * R_FOSTER[k] - temps[k]) / tau
        v = min(vin, max(0.0, v + dt * (i_fet - i_load) / c))
        e_fet += p * dt
        i_peak = max(i_peak, i_fet)
        tj_peak = max(tj_peak, ta + sum(temps))
        t += dt
        if t_done is None and v >= 0.95 * vin:
            t_done = t
        if t_done is not None and t > t_done + 5e-3:
            break
    if t_done is None and status == "ok":
        status = "nicht hochgelaufen"
    return {"C_uF": c_uf, "I_spitze_A": round(i_peak, 2), "t_95pct_ms": None if t_done is None else round(t_done * 1e3, 1),
            "Tj_spitze_C": round(tj_peak, 0), "t_strombegrenzt_ms": round(t_lim * 1e3, 1),
            "t_therm_regelung_ms": round(t_reg * 1e3, 1), "E_FET_J": round(e_fet, 2), "ergebnis": status}


SLEW = {"min": 23.5 * 1.775e-6 / (22e-9 * 1.05), "typ": 25 * 2e-6 / 22e-9, "max": 26 * 2.225e-6 / (22e-9 * 0.95)}
DEV = {"U3_PC": {"min": 18 / 6.04 * 0.925, "typ": 18 / 6.04, "max": 18 / 6.04 * 1.075},
       "U4_5V": {"min": 18 / 9.09 * 0.92, "typ": 18 / 9.09, "max": 18 / 9.09 * 1.08}}
CAPS = (100, 220, 470, 1000, 2200, 4700, 10000)

res = {"foster_R_K_pro_W": [round(x, 3) for x in R_FOSTER], "foster_tau_s": TAUS,
       "anpassfehler_max_relativ": round(FIT_ERR, 2), "faelle": {}}

for dev, lim in DEV.items():
    # typisch: 25 degC, typische Steilheit und Begrenzung
    res["faelle"][f"{dev}_typ_25C"] = [simulate(c, lim["typ"], SLEW["typ"], 25.0) for c in CAPS]
    # unguenstig heiss: 60 degC, steilste Rampe, hoechste Begrenzung, T(J_REG) min 136, Zeitgrenze min 2,3 s
    res["faelle"][f"{dev}_heiss_60C_steil"] = [simulate(c, lim["max"], SLEW["max"], 60.0, treg=136.0, t_timeout=2.3)
                                               for c in CAPS]

# PC-Wandler als Konstantleistungslast: startet t_delay nach Erreichen von 8 V, ohne Sanftanlauf.
# Matrix: Eingangskapazitaet x Leistung x Startverzoegerung (typische Bauteilwerte, 25 degC).
matrix = {}
for c in (220, 470, 1000, 2200):
    for p in (2, 5, 15, 40, 65):
        for td in (0.0, 0.030, 0.150, 0.500):
            r = simulate(c, DEV["U3_PC"]["typ"], SLEW["typ"], 25.0, p_load=p, v_on=8.0, v_off=7.5, t_delay=td)
            matrix[f"C{c}uF_P{p}W_Verzoegerung{int(td * 1e3)}ms"] = {
                "ok": r["ergebnis"] == "ok", "t_95pct_ms": r["t_95pct_ms"], "Tj_spitze_C": r["Tj_spitze_C"]}
res["PC_wandler_matrix_U3_typ_25C"] = matrix
# Dauerhaft tragbare FET-Verlustleistung in der thermischen Regelung (145 degC) und daraus die kleinste
# Ausgangsspannung, bei der eine Konstantleistungslast P noch versorgt werden kann: (42/V - 1) x P <= P_FET
zth_1s = sum(R_FOSTER[k] * (1 - math.exp(-1.0 / TAUS[k])) for k in range(len(TAUS)))
res["P_FET_tragbar_1s_W"] = {"25C": round((145 - 25) / zth_1s, 1), "60C": round((145 - 60) / zth_1s, 1)}
res["Vout_min_fuer_Last_in_therm_Regelung_V"] = {
    f"{p}W": round(42 / (1 + (145 - 25) / zth_1s / p), 1) for p in (5, 15, 40, 65)}
# 5-V-Wandler DDR-30L-5: Start >= 18 V, Anlaufverzoegerung 120 ms (Datenblatt), Eingangskapazitaet aus Haltezeit geschaetzt ~625 uF
res["faelle"]["U4_5V_DDR30L5_625uF_35W_ab_18V_nach_120ms"] = [
    simulate(625, DEV["U4_5V"][k], SLEW[s], ta, p_load=34.9, v_on=18.0, v_off=17.0, t_delay=0.120)
    for k, s, ta in (("typ", "typ", 25.0), ("min", "max", 60.0))]
res["grenzleistung_stillstand_W"] = {"U3_IOLmin_x_8V": round(DEV["U3_PC"]["min"] * 8, 1),
                                     "U3_IOLmin_x_20V": round(DEV["U3_PC"]["min"] * 20, 1)}

with open(os.path.join(HERE, "ergebnisse_efuse_rampe.json"), "w") as f:
    json.dump(res, f, indent=1, ensure_ascii=False)

print("Foster R [K/W]:", res["foster_R_K_pro_W"], "tau [s]:", TAUS, "max. rel. Anpassfehler:", res["anpassfehler_max_relativ"])
for name, rows in res["faelle"].items():
    print("\n" + name)
    for r in rows:
        print("  C=%6d uF  Ipk=%5.2f A  t95=%8s ms  Tj=%4.0f C  Ilim=%7.1f ms  Treg=%7.1f ms  E=%5.2f J  %s" % (
            r["C_uF"], r["I_spitze_A"], r["t_95pct_ms"], r["Tj_spitze_C"], r["t_strombegrenzt_ms"],
            r["t_therm_regelung_ms"], r["E_FET_J"], r["ergebnis"]))
print("\nPC-Wandler als Konstantleistungslast an U3 (typ, 25 degC): ok = laeuft hoch, AUS = Abschaltung nach Zeitgrenze")
print("  Spalten: Startverzoegerung des Wandlers nach Erreichen von 8 V = 0 / 30 / 150 / 500 ms")
for c in (220, 470, 1000, 2200):
    for p in (2, 5, 15, 40, 65):
        cells = []
        for td in (0, 30, 150, 500):
            m = matrix[f"C{c}uF_P{p}W_Verzoegerung{td}ms"]
            cells.append(("ok %6.1f ms" % m["t_95pct_ms"]) if m["ok"] else "AUS         ")
        print("  C=%5d uF  P=%2d W : %s" % (c, p, " | ".join(cells)))
print("Tragbare FET-Verlustleistung in der thermischen Regelung (1 s):", res["P_FET_tragbar_1s_W"])
print("Kleinste Ausgangsspannung, bei der eine Last P in der Regelung noch versorgt wird:",
      res["Vout_min_fuer_Last_in_therm_Regelung_V"])
print("Grenzleistung, ab der die Strombegrenzung allein die Rampe anhaelt:", res["grenzleistung_stillstand_W"])
