#!/usr/bin/env python3
"""B19X (Gegenprüfung B19): Sollwerte für die Prüfstufen, unabhängig aus Netzliste und Datenblättern.
Quellen: LM74930-Q1 SNOSDF6 S. 6-7 (UVLO steigend 0,585/0,6/0,63 V, fallend 0,533/0,55/0,573 V, OV gleich, ISHDN 2,5/5 µA, IQ 665/780 µA); TPS2663 SLVSE94G S. 6 (IQ 1,38/1,7 mA);
TPS4811-Q1 SLUSEE5E S. 8 (IQ 613/700 µA); INA228 (ZVBUS 0,8/1/1,2 MOhm); LTC2954 2954fb S. 3 (IIN 6/12 µA); LT3014B, LTC6993 Rev. F (Schätzung im AON-Zweig siehe unten)."""
import itertools, math
def eck(fr, r1, r2, t=0.001 + 25e-6 * 60):
    v = [f * (1 + (r1 * (1 + a)) / (r2 * (1 + b))) for f in fr for a in (-t, 0, t) for b in (-t, 0, t)]
    return min(v), fr[1] * (1 + r1 / r2), max(v)
print('U1 ein   %.1f / %.1f / %.1f V' % eck((0.585, 0.6, 0.63), 523e3, 10.1e3))
print('U1 aus   %.1f / %.1f / %.1f V' % eck((0.533, 0.55, 0.573), 523e3, 10.1e3))
print('U1 OV    %.1f / %.1f / %.1f V (D1/D2 Durchbruch mindestens 48 V, Bourns PTVS1-043C-H)' % eck((0.585, 0.6, 0.63), 732e3, 10e3))
print('EN an U1 ueber R417/R29: %.2f V bei AON 3,193 V (Freigabe spätestens 1,05 V); Kurzschluss an R29: %.0f µA' % (3.193 * 0.5, 3.499 / 100e3 * 1e6))
rc = 523e3 * 10.1e3 / 533.1e3
for U in (33.5, 36.0, 42.0):
    z = []
    for vth, c in ((0.585, 0.8 * 47e-6), (0.6, 47e-6), (0.63, 1.2 * 47e-6)):
        ve = U * 10.1 / 533.1
        z.append(rc * c * math.log(ve / (ve - vth)) if ve > vth else float('inf'))
    print('Wartezeit nach dem Anlegen von %.1f V bis UVLO frei: %.2f / %.2f / %.2f s' % (U, *z))
P = lambda *r: 1 / sum(1 / x for x in r)
sys_r = {'R35+R36': 236e3, 'R62+R63': 236e3, 'R41+R42': 201e3, 'R43+R44': 412e3, 'R45+R46': 1082e3, 'R51+R52': 201e3, 'R53+R54': 412e3, 'R55+R56': 1082e3, 'R250..R252': 210e3}
bat_r = {'R25+R26': 533.1e3, 'R27+R28': 742e3}
mot_r = {'R332': 22e3, 'R254..R256': 210e3, 'R302..R304': 171.4e3, 'R308+R309': 184e3}
print('Sollwiderstände stromlos (Teiler): J1-J2 %.0f kOhm (AON-Zweig R200/R201 9,98 kOhm + Halbleiter liegt parallel), Systembus-BATT_N %.1f kOhm, Motion-Bus-Masse %.1f kOhm' % (P(*bat_r.values()) / 1e3, P(*sys_r.values()) / 1e3, P(*mot_r.values()) / 1e3))
U = 36.0
aon_typ = 80 + 6 + 12.2 + 1.8 + 3.34 / 47e3 * 1e6 * 1 + 10   # LTC6993 ~80, LTC2954 6, R202/203, R209/210, R206 (EN low), LT3014B Eigenbedarf ~10 µA
aon_max = 125 + 12 + 12.8 + 1.9 + 2 * 3.5 / 46.5e3 * 1e6 + 160 + 40   # dazu R215 (FLT low), LVC-Gatter 16 x 10 µA
aus = [U / P(*bat_r.values()) * 1e6 + 30 + 0 + 0.7 * aon_typ, U / P(*bat_r.values()) * 1e6 + U / 1e6 * 1e6 + 2.5 + aon_typ, U / P(*bat_r.values()) * 1e6 * 1.002 + U / 0.8e6 * 1e6 + 5 + aon_max]
print('Strom am Akkueingang, Hauptpfad aus: %.2f / %.2f / %.2f mA' % tuple(x / 1e3 for x in aus))
pg = 2 * U / 201e3 * 1e6
teiler = U / P(*sys_r.values()) * 1e6 + pg
ein = [aus[0] + 0.8 * (2 * 1380 + 613 + 665) + teiler, aus[1] + 2 * 1380 + 613 + 665 + teiler, aus[2] + 2 * 1700 + 700 + 780 + teiler * 1.002]
print('Strom am Akkueingang, Hauptpfad ein, Logik aus J11: %.1f / %.1f / %.1f mA  -> 1,0 A ist das %.0f-fache' % (*[x / 1e3 for x in ein], 1e6 / ein[1]))
for cq in (100e-6, 470e-6, 1000e-6, 22e-6):
    cs = 14.1e-6 + 0.2e-6 + 2.0e-6
    u1 = U * cq / (cq + cs)
    print('Einschalten mit Netzteil-Ausgang %4.0f µF, Grenze 0,1 A: Einbruch auf %.1f V, zurück nach %.0f ms (UVLO-Filter 0,47 s)' % (cq * 1e6, u1, (U - u1) * (cq + cs) / 0.094 * 1e3))
print()
print('Einbruchspeicher U55/U57/U58/U23 (Logik nach Netzliste)')
def latch(ablauf):
    """ablauf: Liste (t, 'taster'|'v5_ein'|'v5_aus'); 5-V-Zustand am Anfang mit 'v5' in t=-1"""
    t, dt = 0.0, 0.001
    v5 = any(a == 'v5' for x, a in ablauf)
    seen = latched = False; raw = False; t_raw = None; hold = False; sw_prev = v5; t5 = -10 if v5 else None; main = False; log = []
    ev = sorted((x, a) for x, a in ablauf if a != 'v5')
    while t < 9:
        for x, a in ev:
            if abs(x - t) < dt / 2:
                if a == 'taster': raw, t_raw, latched, seen = True, t, False, False
                if a == 'v5_ein': v5, t5 = True, t
                if a == 'v5_aus': v5 = False
        sw = v5 and t - t5 > 0.2                       # U26 gibt nach rund 0,2 s frei
        if raw and sw and not sw_prev: seen = True      # U55: steigende Flanke von SW_RESET_N, CLR_N = WAKE_RAW_EN
        if not raw: seen = latched = False
        hold = sw and t - (t5 if t5 > 0 else -10) > 0.5   # Firmware setzt ESP_MAIN_HOLD
        capture = raw and t - t_raw > 0.003
        if capture and seen and not sw: latched = True   # U57, U58, U24, U23
        grant = raw and t - t_raw < 5.03
        kill_ok = (grant or hold) and not latched
        if raw and t - t_raw > 0.512 and not kill_ok: raw = False
        m = raw and not latched
        if m != main: log.append('%.2f s Hauptpfad %s%s' % (t, 'ein' if m else 'aus', ' (Latch U23 gesetzt)' if latched else ''))
        main, sw_prev = m, sw
        t += dt
    return '; '.join(log)
print('   5 V dauernd, bei 3 s abgeschaltet:                 ', latch([(-1, 'v5'), (0.5, 'taster'), (3.0, 'v5_aus')]))
print('   5 V dauernd, bei 7 s abgeschaltet:                 ', latch([(-1, 'v5'), (0.5, 'taster'), (7.0, 'v5_aus')]))
print('   5 V erst 1 s nach dem Taster, bei 3 s abgeschaltet:', latch([(0.5, 'taster'), (1.5, 'v5_ein'), (3.0, 'v5_aus')]))
print()
print('J14 offen bei eingeschaltetem Motion-Bus: Fensterkomparator U32')
ref = 2.5
lo, hi = ref * 10 / 100.9, ref * 100 / 101
for n, r in (('offen', None), ('10 kOhm (25 °C)', 10e3), ('Kurzschluss', 0.0)):
    u = ref if r is None else ref * r / (r + 10e3)
    print('   J14 %-16s CHOP_NTC %.3f V, Fenster %.3f..%.3f V -> %s' % (n, u, lo, hi, 'in Ordnung' if lo < u < hi else 'CHOP_THERMAL_OK low -> D66 -> U34 -> CHOP_FAULT_N low -> U28/U50 löschen U27'))
print('   LED-Strom U34 = %.2f mA (10 V, R322 4,7 kOhm); CHOP_FAULT_N braucht %.2f mA (R231)' % ((10 - 1.2 - 0.7 - 0.2) / 4.7, 3.3 / 10))
