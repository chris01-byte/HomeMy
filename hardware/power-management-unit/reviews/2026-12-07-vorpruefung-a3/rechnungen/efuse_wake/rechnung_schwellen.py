#!/usr/bin/env python3
"""Nachrechnung der Schwellen und Pegel: eFuses U3/U4 und Always-on-Domaene (Zielzustand A3).

Aufruf:  python3 rechnung_schwellen.py        -> druckt Tabelle, schreibt ergebnisse_schwellen.json
Quellen der Zahlen stehen als Kommentar an jeder Konstante (Datenblatt, Tabelle).
Nur Standardbibliothek.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
out = {}


def div_bus(vref, rt, rb, ileak=0.0):
    """Busspannung, bei der der Teilerabgriff vref erreicht. ileak fliesst in den Pin."""
    return vref * (1 + rt / rb) + ileak * rt


def corners(vmin, vtyp, vmax, rt, rb, tol, ileak):
    lo = div_bus(vmin, rt * (1 - tol), rb * (1 + tol), -ileak)
    ty = div_bus(vtyp, rt, rb)
    hi = div_bus(vmax, rt * (1 + tol), rb * (1 - tol), +ileak)
    return [round(lo, 2), round(ty, 2), round(hi, 2)]


# --- TPS26631 (SLVSE94G, Tab. 6.5) -------------------------------------------------
UVLOR = (1.176, 1.2, 1.224)      # V(UVLOR) = V(OVPR) = V(PGTHR)
UVLOF = (1.09, 1.122, 1.15)      # V(UVLOF) = V(OVPF)
ILEAK = 150e-9                   # I(UVLO), I(OVP) +-150 nA
TOL01 = 0.001 + 25e-6 * 100      # 0,1 % + 25 ppm/K ueber 100 K (RT0805BRD)

out["efuse_uvlo_ein_V"] = corners(*UVLOR, 191e3, 10e3, TOL01, ILEAK)
out["efuse_uvlo_aus_V"] = corners(*UVLOF, 191e3, 10e3, TOL01, ILEAK)
out["efuse_ovp_A3_402k_aus_V"] = corners(*UVLOR, 402e3, 10e3, TOL01, ILEAK)
out["efuse_ovp_A3_402k_wieder_ein_V"] = corners(*UVLOF, 402e3, 10e3, TOL01, ILEAK)
out["efuse_ovp_A2_374k_aus_V"] = corners(*UVLOR, 374e3, 10e3, TOL01, ILEAK)
out["efuse_pgood_ein_V"] = corners(*UVLOR, 191e3, 10e3, TOL01, ILEAK)

# --- SHDN-Teiler (A3-07) -------------------------------------------------------------
# Tab. 6.5: V(SHUTR) <= 2 V, V(SHUTF) >= 0,8 V; Tab. 6.1 abs. max. 5,5 V; Tab. 6.3 empfohlen <= 5 V.
# Blockbild Fig. 8-1: intern 1 MOhm nach 2,7 V (typisch, nicht garantiert).
def shdn(vbus, rt=1e6, rb=82e3, tol=0.0, sign=0, intern=False):
    rt_ = rt * (1 - sign * tol)
    rb_ = rb * (1 + sign * tol)
    if not intern:
        return vbus * rb_ / (rt_ + rb_)
    g = 1 / rt_ + 1 / rb_ + 1 / 1e6
    return (vbus / rt_ + 2.7 / 1e6) / g


rows = []
for vb in (22.55, 25.0, 26.4, 27.97, 29.03, 30.71, 36.0, 42.0, 49.44, 50.8, 52.8, 60.0, 67.0, 70.0):
    rows.append({
        "Vbus": vb,
        "min_1pct": round(shdn(vb, tol=0.01, sign=-1), 3),
        "nom": round(shdn(vb), 3),
        "max_1pct": round(shdn(vb, tol=0.01, sign=+1), 3),
        "nom_mit_internem_1M": round(shdn(vb, intern=True), 3),
        "A2_68k_nom": round(shdn(vb, rb=68e3), 3),
    })
out["shdn_pegel"] = rows
out["shdn_2V_erreicht_bei_Vbus"] = {
    "A3_82k_nom": round(2.0 * (1e6 + 82e3) / 82e3, 2),
    "A3_82k_unguenstig_1pct": round(2.0 * (1.01e6 + 0.99 * 82e3) / (0.99 * 82e3), 2),
    "A2_68k_nom": round(2.0 * (1e6 + 68e3) / 68e3, 2),
}
out["shdn_5V_empfohlen_erreicht_bei_Vbus_nom"] = round(5.0 * 1082e3 / 82e3, 1)
out["shdn_5V5_absmax_erreicht_bei_Vbus_unguenstig"] = round(5.5 * (0.99e6 + 1.01 * 82e3) / (1.01 * 82e3), 1)

# --- Strombegrenzung: I(OL) = 18 / R(ILIM)[kOhm] (Gl. 5; Tab. 6.5: 9k -> 1,84/2/2,16; 4,02k -> 4,185/4,5/4,815)
def iol(rk, tol):
    n = 18.0 / rk
    return [round(n * (1 - tol), 3), round(n, 3), round(n * (1 + tol), 3)]


out["U3_IOL_A"] = iol(6.04, 0.075)     # zwischen +-8 % (9k) und +-7 % (4,02k) interpoliert
out["U4_IOL_A"] = iol(9.09, 0.08)
out["U3_puls_2x_A_fuer_ms"] = [round(2 * 18 / 6.04, 2), (20, 25.5, 31)]   # tCB(dly)
out["U4_puls_2x_A_fuer_ms"] = [round(2 * 18 / 9.09, 2), (20, 25.5, 31)]
out["begrenzung_max_dauer_ms"] = (129, 162, 202)                          # tCL_PLIM(dly), danach Latch (MODE offen)
out["last_PC_65W_A"] = {"bei_27.97V": round(65 / 27.97, 2), "bei_22.55V": round(65 / 22.55, 2)}
P_DDR = 30 / 0.86                                                           # DDR-30L-5: 30 W, 86 %
out["last_DDR30L5_A"] = {"voll_27.97V": round(P_DDR / 27.97, 2), "voll_22.55V": round(P_DDR / 22.55, 2),
                         "150pct_ueberlast_27.97V": round(1.5 * P_DDR / 27.97, 2)}

# --- dVdT: Steilheit = GAIN * I(dVdT) / C (Tab. 6.5: 1,775/2/2,225 uA; 23,5/25/26 V/V); C20/C25 22 nF 5 %
slew = [23.5 * 1.775e-6 / (22e-9 * 1.05), 25 * 2e-6 / 22e-9, 26 * 2.225e-6 / (22e-9 * 0.95)]
out["dvdt_steilheit_V_pro_s"] = [round(s) for s in slew]
out["rampe_42V_ms"] = [round(42 / slew[2] * 1e3, 2), round(42 / slew[1] * 1e3, 2), round(42 / slew[0] * 1e3, 2)]
out["rampe_42V_ms_nach_Gl2"] = round(20.8e3 * 42 * 22e-9 * 1e3, 2)
out["einschaltverzoegerung_us"] = 742 + 49.5 * 22
inr = {}
for c_uf in (100, 220, 470, 625, 1000, 2200):
    inr[str(c_uf)] = [round(c_uf * 1e-6 * s, 2) for s in slew]
out["einschaltstrom_A_je_C_uF_min_typ_max"] = inr
out["C_max_ohne_Begrenzung_uF"] = {
    "U3_typ": round(out["U3_IOL_A"][1] / slew[1] * 1e6), "U3_unguenstig": round(out["U3_IOL_A"][0] / slew[2] * 1e6),
    "U4_typ": round(out["U4_IOL_A"][1] / slew[1] * 1e6), "U4_unguenstig": round(out["U4_IOL_A"][0] / slew[2] * 1e6)}

# --- A3-16: FLT mit 10 k nach V3V3 (Tab. 6.5: R(FLT) 36/70/130 Ohm, I(FLT) +-150 nA; abs. max. 67 V)
out["A3_16_FLT"] = {"low_pegel_max_mV": round(3.3 * 130 / (10e3 + 130) * 1e3, 1),
                    "high_abfall_durch_leck_mV": round((150e-9 + 50e-9) * 10e3 * 1e3, 2),
                    "strom_low_mA": round(3.3 / 10e3 * 1e3, 2), "abs_max_FLT_V": 67, "sink_max_mA": 10}

# --- A3-19: Unterschwingen am eFuse-Ausgang, wenn die Diode am Stecker statt am eFuse sitzt
# Bahninduktivitaet ueber Massflaeche grob 0,3..0,8 nH/mm (Annahme), C22/C27 = 1 uF am eFuse.
ring = {}
for name, length, iol_typ in (("U3_J9_34mm", 34, 18 / 6.04), ("U4_J10_80mm", 80, 18 / 9.09)):
    for nh_mm in (0.3, 0.8):
        L = length * nh_mm * 1e-9
        z0 = math.sqrt(L / 1e-6)
        ring[f"{name}_{nh_mm}nH/mm"] = {"L_nH": round(L * 1e9, 1), "Z0_Ohm": round(z0, 3),
                                        "dV_bei_2xIOL_V": round(2 * iol_typ * z0, 2),
                                        "dV_bei_3xIOL_V": round(3 * iol_typ * z0, 2),
                                        "dV_bei_45A_V": round(45 * z0, 1)}
out["A3_19_unterschwingen_zusaetzlich_zur_Diodenspannung"] = ring
out["A3_19_abs_min_OUT_V"] = -0.3

# --- Always-on-Regler U15 (Werte ADJ 1,18/1,22/1,26 V aus WAKE_IO.md; Primaerquelle nicht abrufbar)
def aon(vadj, s):
    return vadj * (1 + 174e3 * (1 + s * 0.01) / (100e3 * (1 - s * 0.01)))


AON = [round(aon(1.18, -1), 3), round(aon(1.22, 0), 3), round(aon(1.26, +1) + 10e-9 * 174e3, 3)]
out["AON_3V3_V"] = AON
out["AON_abfall_an_R200_R201_V"] = {"aus_0.2mA": round(0.2e-3 * 9980, 2), "ein_0.6mA": round(0.6e-3 * 9980, 2)}

# --- R259 = 330 k (A3-02): Pegel an IO35 und an U53 bei geschlossenem U60
def fault_level(vaon, r215=47e3, r259=330e3, ileak=0.0):
    return (vaon / r215 - ileak) / (1 / r215 + 1 / r259)


out["A3_02_MAIN_FAULT_pegel_V"] = {
    "A3_nom": round(fault_level(AON[1]), 3),
    "A3_min_AONmin_1pct_5uA_leck": round(fault_level(AON[0], 47e3 * 1.01, 330e3 * 0.99, 5e-6), 3),
    "A3_max": round(fault_level(AON[2], 47e3 * 0.99, 330e3 * 1.01), 3),
    "A2_100k_nom": round(fault_level(AON[1], r259=100e3), 3),
    "ESP32_VIH_min_bei_3V35": round(0.75 * 3.35, 3),            # ESP32-S3-WROOM-1 Tab. DC: 0,75 x VDD
    "U53_VTplus_max_bei_AONmax_interpoliert": round(1.87 + (2.74 - 1.87) * (AON[2] - 3.0) / 1.5, 2),
}

# --- EW-03: Ladungsausgleich beim Schliessen von U60 (Annahme 0,12 pF/mm Bahn, Pins 5..20 pF)
cs = {}
for c_s, c_d in ((50, 20), (42, 30), (35, 35), (30, 40)):
    cs[f"CS{c_s}pF_CD{c_d}pF"] = round(AON[1] * c_s / (c_s + c_d), 2)
out["EW03_einbruch_MAIN_FAULT_N_V"] = cs
out["EW03_U53_VTminus_max_V"] = round(1.16 + (1.79 - 1.16) * (AON[1] - 3.0) / 1.5, 2)   # SN74LVC1G14: 3 V 1,16; 4,5 V 1,79
out["EW03_mit_1nF"] = round(AON[1] * 1000 / (1000 + 40), 2)

# --- EW-01: Wettlauf U55/U56 an SW_RESET_N
# TPS3839: VOH = VDD-0,4 V bei 0,5 mA -> Quellwiderstand <= 800 Ohm; Last ~100 pF (7 Eingaenge, Q21-Gate, Bahn; Annahme)
race = {}
for r_out in (100, 300, 800):
    tau = r_out * 100e-12
    def t_cross(v):
        return -tau * math.log(1 - v / 3.3)
    race[f"Rquelle_{r_out}Ohm"] = {
        "anstieg_10_90_ns": round(2.2 * tau * 1e9, 1),
        "steilheit_ns_pro_V_bei_1V5": round(tau / (3.3 - 1.5) * 1e9, 1),
        "fenster_typ_ns_(1,5V->1,85V)": round((t_cross(1.85) - t_cross(1.5)) * 1e9, 1),
        "fenster_max_ns_(0,8V->2,05V)": round((t_cross(2.05) - t_cross(0.8)) * 1e9, 1)}
out["EW01_wettlauf"] = race
out["EW01_grenzen"] = {"U23_PRE_mindestpuls_ns": 2.7, "U55_CLK_max_ns_pro_V": 10,
                       "U56_VTplus_3V": (1.5, 1.87), "U55_CLK_VIL_VIH": (0.8, 2.0)}

# --- Ruhestrom im AUS-Zustand (42 V)
ruhe = {
    "U15_LT3014B_IQ_uA (Annahme 7, nicht belegt)": 7.0,
    "R202+R203": round(AON[1] / 274e3 * 1e6, 1),
    "U16_LTC2954_uA (6 laut Herstellerseite)": 6.0,
    "U17_TPS3839 (0,15 typ / 0,5 max)": 0.15,
    "R206_47k (EN im AUS-Zustand low)": round(AON[1] / 47e3 * 1e6, 1),
    "R209+R210": round(AON[1] / 1.887e6 * 1e6, 1),
    "U21_LTC6993_uA (Annahme 100, nicht belegt)": 100.0,
    "16x_74LVC (typ. je ~0,1; max je 10)": 1.6,
    "R25+R26_Haupt-UV-Teiler": round(42 / 533.1e3 * 1e6, 1),
    "R27+R28_Haupt-OV-Teiler": round(42 / 742e3 * 1e6, 1),
    "U1_LM74930_I(SHDN) (2,5 typ / 5 max)": 2.5,
}
tot = sum(ruhe.values())
out["ruhestrom_aus_uA"] = ruhe
out["ruhestrom_aus_summe_uA"] = round(tot, 1)
out["ruhestrom_mAh_pro_30_Tage"] = round(tot * 1e-3 * 24 * 30, 0)
out["ruhestrom_anteil_von_17.5Ah_pro_30_Tage_pct"] = round(tot * 1e-6 * 24 * 30 / 17.5 * 100, 2)

# --- Taster J20: Kontaktstrom und Pegel
out["taster"] = {"strom_A2_uA": round(AON[1] / 101e3 * 1e6, 1),
                 "low_pegel_A2_V": round(AON[1] * 1 / 101, 3),
                 "strom_R204_10k_uA": round(AON[1] / 11e3 * 1e6, 0),
                 "low_pegel_R204_10k_V": round(AON[2] * 1 / 11, 3),
                 "U20_VTminus_min_V": 0.84, "loslass_tau_R204_10k_ms": 10e3 * 10e-9 * 1e3}

# --- U12 TLV1117LV33 (Tab. 6.1: VIN abs. max. 6 V; 6.3: 5,5 V; RthJA 62,9 K/W; VDO 570/800 mV bei 1 A)
u12 = {}
for name, i in (("mittel_0.2A", 0.2), ("WLAN_spitze_0.5A", 0.5)):
    for v5 in (5.0, 5.5):
        p = (v5 - 3.3) * i
        u12[f"{name}_V5V_{v5}"] = {"P_W": round(p, 2), "dT_K_bei_62.9K/W": round(p * 62.9, 0)}
out["U12_verlust"] = u12
out["U12_grenzen"] = {"VIN_abs_max_V": 6.0, "VIN_empfohlen_max_V": 5.5,
                      "DDR30L5_OVP_V": (5.75, 7.0), "DDR30L5_einstellbereich_V": (4.5, 5.5),
                      "ESP32_spitze_mA": 355}

# --- Zeitglieder (LTC2954/LTC6993: Formeln wie in WAKE_IO.md zitiert; Primaerquelle nicht abrufbar)
out["zeitglieder"] = {
    "LTC6993_tOUT_s": [4.80, round(2 ** 21 * 120e3 / 50e3 * 1e-6, 3), 5.27],
    "LTC6993_DIV_verhaeltnis_min_nom_max": [round(887 * .99 / (887 * .99 + 1000 * 1.01), 4), round(887 / 1887, 4),
                                            round(887 * 1.01 / (887 * 1.01 + 1000 * .99), 4)],
    "LTC6993_DIVCODE7_fenster": (0.4375, 0.5),
    "LTC2954_tONT_ms_22nF": round(1 + 0.022 / 1.56e-4, 0),
    "LTC2954_tPDT_s_1uF": round((1 + 1.0 / 1.56e-4) / 1e3, 2),
    "U62_maske_ms_min_nom_max": [round(-4.7e3 * 0.8e-6 * math.log(1 - 1.5 / AON[2]) * 1e3, 2),
                                 round(-4.7e3 * 1e-6 * math.log(1 - 1.7 / AON[1]) * 1e3, 2),
                                 round(-4.7e3 * 1.1e-6 * math.log(1 - 2.05 / AON[0]) * 1e3, 2)],
    "KILL_high_pegel_V": round(AON[1] * 100 / 110, 2),
    "HOLD_pegel_an_U22_min_V": round(0.8 * 3.25 * 100 / 110, 2),
}

with open(os.path.join(HERE, "ergebnisse_schwellen.json"), "w") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
