#!/usr/bin/env python3
"""Nachrechnung Bremschopper PMU A3 (nur Rechnung, keine Repository-Zugriffe).
Aufruf: python3 rechnung_chopper.py  -> schreibt rechnung_chopper.json und druckt die Werte."""
import json, math, itertools, os
HIER = os.path.dirname(os.path.abspath(__file__))
out = {}
# ---------- 1. Schwellen U32A (ein/aus) und U32B (46 V) ----------
dT = 45.0                               # 25 -> 70 degC Platinengrenze laut CHOPPER_MECHANICS.md
tolR = 0.001 + 25e-6 * dT               # TNPW 0,1 %, 25 ppm/K
tolRef = 0.0005 + 3e-6 * dT + 300e-6    # REF5025I: 0,05 %, 3 ppm/K (ref50 Tab. 6.5) + 300 ppm Alterung/Hysterese
VOS = 5.5e-3                            # LM339B Tab. 6.7, -40..85 degC
IB = 50e-9                              # LM339B: max. 50 nA, fliesst aus dem Eingang
RT, RB, RF, ROV = 161.4e3, 10e3, 2.69e6, 174e3
VFB = (1.161, 1.173, 1.185)             # TPS7A4001 VREF 25 degC; ueber alles +-2,5 %
V10 = [v * (1 + 75 / 10) for v in VFB]
V10_lim = (V10[1] * 0.975 * (1 - 2 * 0.001), V10[1] * 1.025 * (1 + 2 * 0.001))
def trip(vref, vos, rt, rb, rf, vg, ib):
    return (vref + vos) * (1 + rt / rb + rt / rf) - vg * rt / rf - ib * rt
def corners(vg_lo, vg_hi):
    pts = [trip(2.5 * (1 + a * tolRef), b * VOS, RT * (1 + c * tolR), RB * (1 + d * tolR), RF * (1 + e * tolR), vg, ib)
           for a, b, c, d, e in itertools.product((-1, 1), repeat=5) for vg in (vg_lo, vg_hi) for ib in (0, IB)]
    return min(pts), max(pts)
def rss(vg, dvg):
    nom = trip(2.5, 0, RT, RB, RF, vg, IB / 2)
    d = [trip(2.5 * (1 + tolRef), 0, RT, RB, RF, vg, IB / 2) - nom, trip(2.5, VOS, RT, RB, RF, vg, IB / 2) - nom,
         trip(2.5, 0, RT * (1 + tolR), RB, RF, vg, IB / 2) - nom, trip(2.5, 0, RT, RB * (1 + tolR), RF, vg, IB / 2) - nom,
         trip(2.5, 0, RT, RB, RF * (1 + tolR), vg, IB / 2) - nom, trip(2.5, 0, RT, RB, RF, vg + dvg, IB / 2) - nom,
         IB / 2 * RT]
    s = math.sqrt(sum(x * x for x in d))
    return nom - s, nom + s
on_nom, off_nom = trip(2.5, 0, RT, RB, RF, 0, 0), trip(2.5, 0, RT, RB, RF, V10[1], 0)
on_wc, off_wc = corners(0, 0.05), corners(*V10_lim)
ov_pts = [(2.5 * (1 + a * tolRef) + b * VOS) * (1 + ROV * (1 + c * tolR) / (RB * (1 + d * tolR))) - ib * ROV
          for a, b, c, d in itertools.product((-1, 1), repeat=4) for ib in (0, IB)]
out["schwellen_V"] = {
    "ein_nominal": round(on_nom, 3), "ein_worst_case": [round(x, 3) for x in on_wc], "ein_rss": [round(x, 3) for x in rss(0, 0.05)],
    "aus_nominal": round(off_nom, 3), "aus_worst_case": [round(x, 3) for x in off_wc],
    "aus_rss": [round(x, 3) for x in rss(V10[1], V10[1] * 0.025)],
    "hysterese_min_max": [round(RT / RF * (1 - 2 * tolR) * V10_lim[0], 3), round(RT / RF * (1 + 2 * tolR) * V10_lim[1], 3)],
    "motion_stopp_46V_nominal": round(2.5 * (1 + ROV / RB), 3), "motion_stopp_worst_case": [round(min(ov_pts), 3), round(max(ov_pts), 3)],
    "chop_10V_nominal": round(V10[1], 4), "chop_10V_grenzen": [round(x, 3) for x in V10_lim],
    "abstand_aus_min_zu_42V0": round(off_wc[0] - 42.0, 3), "abstand_ein_min_zu_42V0": round(on_wc[0] - 42.0, 3),
    "abstand_ein_min_zu_42V42_Lader_plus1pct": round(on_wc[0] - 42.42, 3),
    "abstand_motion_stopp_min_zu_ein_max": round(min(ov_pts) - on_wc[1], 3),
    "SMCJ43A_VBR_min_25C": 47.8, "abstand_VBR_min_zu_motion_stopp_max": round(47.8 - max(ov_pts), 3),
    "eFuse_OV_A3_01_min": 48.3}
# Dauer-Ein: Quelle muss unter 8,4 A ueber der Aus-Schwelle bleiben
out["dauer_ein_bedingung"] = {f"Rquelle_{int(r*1000)}mOhm_Leerlauf_noetig_V": [round(off_wc[0] + off_wc[0] / 5 * r, 2), round(off_wc[1] + off_wc[1] / 5 * r, 2)]
                              for r in (0.0, 0.06, 0.10)}
# ---------- 2. Bank / 8,6-A-Vorgabe ----------
rb = {"nominal": 5.0, "min_-1%": 4.95, "max_+1%_+Kabel35mOhm_+TK1%": 5.0 * 1.01 * 1.01 + 0.035}
out["bank"] = {k: {"I_bei_43V0_A": round(43 / r, 2), "U_Bus_bei_8A6_V": round(8.6 * r, 2), "I_bis_SW_Stopp_45V0_A": round(45 / r, 2),
                   "I_bis_HW_Stopp_min_45V66_A": round(min(ov_pts) / r, 2), "P_bei_46V_W": round(46 ** 2 / r, 0)} for k, r in rb.items()}
out["bank"]["t_500J_bei_43V_s"] = round(500 / (43 ** 2 / 5), 2)
out["bank"]["je_Widerstand_bei_Dauer_ein_42V_W"] = round(42 ** 2 / 10, 0)
out["bank"]["RH100_Kurzzeit_5x5s_J_je_Widerstand"] = 2500
# Rueckspeisung > Bank: Gleichgewicht mit TVS D60 (SMCJ43A: VBR 47,8..52,8 V; 69,4 V bei 21,7 A)
def tvs(i_regen, vbr):
    rd = (69.4 - vbr) / 21.7
    v = (i_regen + vbr / rd) / (1 / 5 + 1 / rd)
    return {"U_Bus_V": round(v, 1), "I_TVS_A": round((v - vbr) / rd, 2), "P_TVS_W": round(v * (v - vbr) / rd, 0)}
out["rueckspeisung_12A_nach_Motion_Stopp"] = {"VBR_47V8": tvs(12, 47.8), "VBR_50V3": tvs(12, 50.3), "VBR_52V8": tvs(12, 52.8),
                                              "ohne_TVS_U_Bus_V": 60.0, "t_43_auf_46V_ms_bei_4861uF": round(4861e-6 * 3 / (12 - 44.5 / 5) * 1e3, 1)}
# ---------- 3. U30 Last und Verlustleistung ----------
iref = 2.5 / 20e3 + 2.5 / 100.9e3 + 2.5 / 101e3 + 2.5 / 141.9e3 + (2.5 - 0.65) / 11e3
last = {"R300_R301": V10[1] / 85e3, "U31_IQ_typ": 0.8e-3, "U31_Last": iref, "U32_IQ_typ": 0.9e-3, "R307_Komparator_low": V10[1] / 10e3,
        "R316_R317": V10[1] / 110e3, "R318_ueber_Q41_Q44": V10[1] / 10e3, "R330": V10[1] / 100e3, "U33_Ruhe": 0.15e-3}
i_a2 = sum(last.values()); i_led = (V10[1] - 1.05) / 4.7e3
i_a3 = i_a2 + i_led
i_max = i_a3 + 0.2e-3 + 0.4e-3 + i_led + (V10[1] - 1.9) / 4.7e3 + 2 * V10[1] / 10e3 + 211e-9 * 5400  # IQ max, aktiv-LED, Fehler-LED, R310/R316, Gate
out["U30"] = {"Last_A2_Ruhe_mA": round(i_a2 * 1e3, 2), "Last_A3_Ruhe_mA": round(i_a3 * 1e3, 2), "Last_A3_max_mA": round(i_max * 1e3, 2),
              "LED_Bereit_mA": round(i_led * 1e3, 2), "P_A3_Ruhe_42V_W": round((42 - V10[1]) * i_a3, 3),
              "P_A3_max_46V_W": round((46 - V10_lim[0]) * i_max, 3), "dT_max_K_bei_66K7_W": round((46 - V10_lim[0]) * i_max * 66.7, 1),
              "Stromgrenze_min_mA": 51, "Cout_min_gefordert_uF": 4.7, "Cout_bestueckt_nominal_uF": 11.4,
              "Entladung_Bus_4861uF_dV_dt_V_s": round((i_a3 + 42 / 22e3) / 4861e-6, 2)}
# ---------- 4. Optokoppler ----------
def ic_need(v33=3.465, rpu=10e3, vce=0.4): return (v33 - vce) / (rpu * 0.99)
if_ready = [(V10_lim[0] - 0.05 - 1.2) / (4.7e3 * 1.002), i_led, (V10_lim[1] - 1.0) / 4.7e3]
if_fault = [(V10_lim[0] - 0.05 - 1.2 - 0.72 - 0.55) / 4.7e3, (V10[1] - 1.05 - 0.6 - 0.15) / 4.7e3]
def ic_avail(i_f, sat25, ftemp, aging): return i_f * sat25 * ftemp * aging
opt = {"IF_Bereit_min_nom_max_mA": [round(x * 1e3, 2) for x in if_ready], "IF_Fehler_min_nom_mA": [round(x * 1e3, 2) for x in if_fault],
       "IC_noetig_10k_mA": round(ic_need() * 1e3, 3)}
for name, i_f in (("Bereit", if_ready[0]), ("Fehler_U34", if_fault[0])):
    for lab, sat25, ft, ag in (("typ_Kurve_25C", 1.0, 1.0, 1.0), ("typ_Kurve_70C", 1.0, 0.70, 1.0), ("typ_Kurve_70C_Alterung50", 1.0, 0.70, 0.5),
                               ("garantiert_skaliert_25C", 0.5, 1.0, 1.0), ("garantiert_skaliert_70C", 0.5, 0.65, 1.0),
                               ("garantiert_skaliert_70C_Alterung50", 0.5, 0.65, 0.5)):
        opt[f"{name}_{lab}_Reserve"] = round(ic_avail(i_f, sat25, ft, ag) / ic_need(), 2)
opt["Bereit_22k_Pullup_garantiert_skaliert_70C_Alterung50_Reserve"] = round(ic_avail(if_ready[0], 0.5, 0.65, 0.5) / ic_need(rpu=22e3), 2)
# Pegel am ESP32 mit 10 k in Reihe, falls interner Pull-up (typ. 45 k) eingeschaltet waere
opt["Low_Pegel_am_Pin_mit_internem_Pullup_45k_V"] = [round(v + (3.3 - v) * 10 / 55, 2) for v in (0.12, 0.4)]
opt["VIL_max_ESP32_S3_0V25xVDD_V"] = 0.825
out["optokoppler"] = opt
# ---------- 5. NTC-Fenster ----------
def r_ntc(t): return 10e3 * math.exp(3977 * (1 / (t + 273.15) - 1 / 298.15))
def t_ntc(r): return 1 / (1 / 298.15 + math.log(r / 10e3) / 3977) - 273.15
vth_hot = 2.5 * 10 / 100.9; r_trip = 10e3 * 10 / 90.9
def r_at(v): return 10e3 * v / (2.5 - v)
r_lo, r_hi = r_at(vth_hot - VOS) * 0.997, r_at(vth_hot + VOS) * 1.003
tol_ntc = 0.02 + 3977 * 0.0075 * abs(1 / 357.3 - 1 / 298.15)
vth_open = 2.5 * 100 / 101
out["ntc"] = {"U_heiss_V": round(vth_hot, 4), "R_Abschalt_Ohm": round(r_trip, 1), "T_Abschalt_nominal_C": round(t_ntc(r_trip), 1),
              "T_Abschalt_Bereich_C": [round(t_ntc(r_hi * (1 + tol_ntc)), 1), round(t_ntc(r_lo * (1 - tol_ntc)), 1)],
              "U_offen_V": round(vth_open, 4), "R_offen_erkannt_MOhm": [round(r_at(vth_open - VOS) / 1e6, 2), round(r_at(vth_open + VOS) / 1e6, 2)],
              "R_bei_minus40C_kOhm": round(r_ntc(-40) / 1e3, 0), "U_bei_minus40C_V": round(2.5 * r_ntc(-40) / (r_ntc(-40) + 10e3), 4),
              "Reserve_offen_bei_Bruch_mV": round((2.5 + 2 * IB * 10e3 - vth_open - VOS) * 1e3, 1), "Kurzschluss": "0 V < 0,248 V -> Fehler",
              "ESD_Diode_Leckstrom_100nA_Fehler_mV_kalt_heiss": [round(100e-9 * 10e3 * 1e3, 2), round(100e-9 * 991 * 1e3, 3)]}
# ---------- 6. U36 ----------
k = 1 + 117 / 24.9
out["U36"] = {"REF_Schwelle_fallend_V": [round(0.405 * 0.98 * k * 0.998, 3), round(0.405 * k, 3), round(0.405 * 1.02 * k * 1.002, 3)],
              "REF_Schwelle_steigend_max_V": round(0.405 * 1.02 * 1.03 * k * 1.002, 3), "Verzoegerung_ms": [12, 20, 28],
              "prueft_CHOP_10V_ab_etwa_V": 2.7, "U33_UVLO_ein_V": [3.70, 4.65], "Q40_RDSon_spezifiziert_ab_VGS_V": 6}
# ---------- 7. Frequenz, Rippel, Q40 ----------
def f_chop(i, c, hys=0.598, ib=8.6): return i * (1 - i / ib) / (c * hys)
out["frequenz_Hz"] = {f"{c}uF_{i}A": round(f_chop(i, c * 1e-6)) for c in (940, 3921) for i in (2, 4.3, 5, 8)}
out["rippel"] = {"gesamt_max_Aeff": round(9.29 / 2, 2), "je_Elko_nur_940uF_Aeff": round(9.29 / 4, 2),
                 "je_Elko_mit_3921uF_kapazitiv_geteilt_Aeff": round(9.29 / 4 * 940 / 3921, 2), "zulaessig_1kHz_Aeff": 2.805, "zulaessig_120Hz_Aeff": 1.65}
out["Q40"] = {"P_leit_9A29_1m5_x1k8_W": round(9.29 ** 2 * 1.5e-3 * 1.8, 3), "P_gate_5k4Hz_W": round(211e-9 * 10 * 5400, 4),
              "I_gate_ein_A": round(10 / (10 + 5 + 1.4), 2), "I_gate_aus_A": round(10 / (2.2 + 0.4 + 1.4), 2),
              "E_Schleife_30nH_8A6_uJ": round(0.5 * 30e-9 * 8.6 ** 2 * 1e6, 2), "dU_Schleife_30nH_gegen_2n3_V": round(8.6 * math.sqrt(30e-9 / 2.3e-9), 0)}
# D64: Entladung CHOP_10V bei Buskurzschluss
out["D64"] = {"OUT_minus_IN_abs_max_V": 0.3, "1N4148WS_UF_bei_10mA_100mA_V": [0.72, 1.0], "Ladung_Cout_uC": round(11.4 * V10[1], 0)}
json.dump(out, open(os.path.join(HIER, "rechnung_chopper.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
