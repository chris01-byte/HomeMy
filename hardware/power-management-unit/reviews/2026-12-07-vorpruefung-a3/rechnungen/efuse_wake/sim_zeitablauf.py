#!/usr/bin/env python3
"""Ereignissimulation: Tastendruck -> Hauptschalter -> 5 V / 3,3 V -> ESP32 uebernimmt Selbsthaltung -> Abschalten.

Aufruf:  python3 sim_zeitablauf.py      -> druckt Ablauf, schreibt ergebnisse_zeitablauf.json

Jede Stufe hat (min, typ, max). Ausgewertet werden die Grenzfaelle (alle min / alle typ / alle max) und
20 000 Zufallsziehungen (gleichverteilt zwischen min und max, fester Startwert).
Herkunft der Zahlen:
 D  = Datenblatt, in dieser Pruefung gelesen (TI TPS2663 SLVSE94G, TI TPS3839, Mean Well DDR-30-SPEC 2026-03-31)
 W  = wie in rev-a/design/WAKE_IO.md bzw. POWER_STAGE.md zitiert (LTC2954, LTC6993, LM74930: nicht selbst nachgelesen)
 A  = Annahme dieser Pruefung (kein Beleg)
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))

STUFEN = [
    # Name,                                   min,     typ,     max,    Herkunft
    ("LTC2954 Entprellen tDB,ON",             0.026,   0.032,   0.041,  "W"),
    ("LTC2954 Einschaltzeit tONT (22 nF)",    0.113,   0.142,   0.171,  "W (Formel), +-20 % A"),
    ("Hauptschalter U1: EN -> SYS_BUS",       0.005,   0.050,   0.150,  "W (47 ms Gate) / A"),
    ("eFuse U4: UVLO -> Einschalten",         0.0018,  0.0018,  0.0018, "D (742 us + 49,5 us/nF x 22 nF)"),
    ("eFuse U4: Rampe bis 18 V (Wandler ein)", 0.0065, 0.0079,  0.0100, "D (18 V / Steilheit)"),
    ("DDR-30L-5: Anlauf 120 ms + Anstieg 85 ms", 0.100, 0.205,  0.410,  "D typ; min/max A (x0,5 / x2)"),
    ("U12 3,3 V eingeschwungen",              0.0001,  0.0005,  0.002,  "A"),
    ("U26 TPS3839 Reset-Verzoegerung",        0.120,   0.200,   0.350,  "D"),
    ("ESP32 Start bis ESP_MAIN_HOLD = 1",     0.150,   0.400,   1.000,  "A (ROM + Bootloader + Programmstart)"),
]
GRANT = (4.80, 5.033, 5.27)          # LTC6993, 2^21 x 120k/50k x 1 us, W
KILL_BLANK = (0.400, 0.512, 0.650)   # LTC2954 tKILL,ON BLANK, W
PDT = (4.1, 6.48, 9.5)               # langes Druecken, W (1 uF, 0,8..1,1 uF wirksam)
INT_DEB = (0.026, 0.032, 0.041)      # W
AON_RESET = (0.120, 0.200, 0.350)    # U17 TPS3839, D
FW_HOLD_FRIST = 4.7                  # FW-10: nach dem Tastendruck


def ablauf(idx):
    t = 0.0
    ev = [("Taste gedrueckt", 0.0)]
    t += STUFEN[0][1 + idx] + STUFEN[1][1 + idx]
    t_en = t
    ev.append(("LTC2954 EN frei -> WAKE_RAW_EN, Startfenster U21 laeuft, AON_WAKE_EN = 1", t))
    for name, *v in STUFEN[2:]:
        t += v[idx]
        ev.append((name, t))
    return t_en, t, ev


out = {"stufen": [{"name": s[0], "min_s": s[1], "typ_s": s[2], "max_s": s[3], "herkunft": s[4]} for s in STUFEN]}
print("=== (A) Normaler Start ===")
for idx, lab in ((0, "min"), (1, "typ"), (2, "max")):
    t_en, t_hold, ev = ablauf(idx)
    out[f"start_{lab}"] = {"t_EN_s": round(t_en, 3), "t_HOLD_s": round(t_hold, 3),
                           "HOLD_nach_WAKE_RAW_EN_s": round(t_hold - t_en, 3)}
    print(f"-- {lab}")
    for name, tt in ev:
        print(f"   {tt * 1e3:8.1f} ms  {name}")
t_en_min, _, _ = ablauf(0)
t_en_max, t_hold_max, _ = ablauf(2)
reserve_hw = GRANT[0] - (t_hold_max - t_en_max)
out["reserve_bis_fensterende_unguenstig_s"] = round(reserve_hw, 2)
out["reserve_gegen_FW10_4s7_unguenstig_s"] = round(FW_HOLD_FRIST - t_hold_max, 2)
print(f"Reserve bis zum fruehesten Ende des Startfensters (4,80 s nach WAKE_RAW_EN): {reserve_hw:.2f} s")
print(f"Reserve gegen FW-10 (4,7 s nach Tastendruck): {FW_HOLD_FRIST - t_hold_max:.2f} s")

random.seed(1)
N = 20000
tl = []
for _ in range(N):
    t = sum(random.uniform(s[1], s[3]) for s in STUFEN)
    tl.append(t)
tl.sort()
out["monte_carlo_t_HOLD_s"] = {"p50": round(tl[N // 2], 3), "p99": round(tl[int(N * 0.99)], 3),
                               "max": round(tl[-1], 3), "anteil_ueber_4s7": sum(1 for x in tl if x > FW_HOLD_FRIST) / N}
print("Zufallsziehung t(HOLD) nach Tastendruck:", out["monte_carlo_t_HOLD_s"])
out["ESP32_startzeit_max_zulaessig_s"] = round(
    GRANT[0] - sum(s[3] for s in STUFEN[2:-1]), 2)
print("Zulaessige ESP32-Startzeit bis HOLD (alle anderen Stufen max):", out["ESP32_startzeit_max_zulaessig_s"], "s")

print("\n=== (B) ESP32 setzt HOLD nie (haengt / nicht programmiert) ===")
b = [round(ablauf(i)[0] + GRANT[i], 2) for i in range(3)]
out["aus_ohne_HOLD_nach_Tastendruck_s"] = b
print("   KILL faellt mit Ende des Startfensters; Hauptschalter aus nach", b, "s (min/typ/max)")
print("   KILL-Sperrzeit des LTC2954", KILL_BLANK, "s ist kuerzer als das Fenster -> ohne Einfluss")

print("\n=== (C) Normales Ausschalten (kurzer Druck) ===")
print("   INT nach", INT_DEB, "s -> Firmware: Motion sperren, Linux herunterfahren (Frist 90 s) -> HOLD = 0")
print("   -> KILL low -> EN low (Reaktion im us-Bereich, W) -> AON_WAKE_EN = 0 -> U1 aus")
out["kurzer_druck_INT_s"] = INT_DEB

print("\n=== (D) Zwangsabschaltung (langes Druecken, HOLD haengt auf 1) ===")
d = [round(INT_DEB[i] + PDT[i], 2) for i in range(3)]
out["zwangsabschaltung_s"] = d
print("   EN faellt unabhaengig von KILL nach", d, "s (min/typ/max; Kondensator C204 X7R bestimmt die Streuung)")

print("\n=== (E) 3,3-V-Einbruch / ESP32-Reset nach dem Start ===")
print("   SW_RESET_N low -> U56/U57/U58 -> U24 -> U23 gesetzt -> AON_WAKE_EN = 0 und Q20 zieht KILL low")
print("   Logiklaufzeit < 0,1 us; kein Wiederanlauf ohne neuen Tastendruck (U23 wird erst mit WAKE_RAW_EN = 0 geloescht)")

print("\n=== (F) Befund EW-01: Stoerimpuls beim ersten Freigeben von SW_RESET_N ===")
for idx, lab in ((0, "min"), (1, "typ"), (2, "max")):
    t_en, t_hold, ev = ablauf(idx)
    t_reset = t_hold - STUFEN[-1][1 + idx]
    t_off = max(t_reset, t_en + KILL_BLANK[idx])
    print(f"   {lab}: SW_RESET_N steigt {t_reset * 1e3:.0f} ms nach Tastendruck -> U23 gesetzt -> U1 sofort aus; "
          f"LTC2954 EN faellt spaetestens {t_off * 1e3:.0f} ms (Ende KILL-Sperrzeit)")
    out[f"EW01_abschaltung_{lab}_s"] = round(t_reset, 3)

print("\n=== (G) Akku anstecken mit gedrueckter Taste / nach BMS-Abschaltung ===")
print("   AON-Schiene steigt (R200+R201 9,98 k, ~4 uF: einige ms) -> U17 haelt AON_RESET_N", AON_RESET, "s low")
print("   U18 geloescht, U25 sperrt AON_WAKE_EN; U18 wird erst gesetzt, wenn Taste losgelassen UND AON_RESET_N = 1")
print("   -> kein Selbstanlauf; Start frueh. nach Loslassen + neuem Druck (0,14..0,21 s)")
out["frueheste_einschaltbereitschaft_nach_akku_s"] = AON_RESET

print("\n=== (H) Langsam sinkende Akkuspannung: Reihenfolge der Schwellen (V, min/typ/max) ===")
schwellen = [
    ("Software Herunterfahren (E11)", (31.5, 31.5, 31.5)),
    ("Hauptschalter UV fallend (POWER_STAGE)", (27.97, 29.03, 30.41)),
    ("SHDN-Pegel der eFuses garantiert high (A3-07)", (26.39, 26.39, 26.88)),
    ("BMS-Abschaltung", (27.5, 27.5, 27.5)),
    ("eFuse UVLO fallend", (21.81, 22.55, 23.19)),
    ("DDR-30L-5 Unterspannung aus", (17.0, 17.0, 17.0)),
]
for n, v in schwellen:
    print(f"   {n:48s} {v}")
out["schwellen_V"] = {n: v for n, v in schwellen}
print("   Hauptschalter-UV setzt U23 (ueber FLT) -> kein Wiederanlauf, wenn sich der Akku erholt.")

with open(os.path.join(HERE, "ergebnisse_zeitablauf.json"), "w") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
