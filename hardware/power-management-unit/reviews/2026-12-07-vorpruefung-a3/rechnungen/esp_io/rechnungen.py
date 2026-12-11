#!/usr/bin/env python3
"""Nachrechnung ESP32-Ein-/Ausgaenge PMU A3 (Teiler, Pegel, RC-Zeiten). Aufruf: python3 -I skripte/rechnungen.py"""
import math
par = lambda *r: 1 / sum(1 / x for x in r)
VDD = 3.3; VIH = 0.75 * VDD; VIL = 0.25 * VDD; RPU = 45e3
print("== 1 Busteiler SYS/MOTION (R250+R251=200k, R252=10k, R253=100k, C247 1n, C248 100n) ==")
for tol, name in ((0, "nominal"), (0.01, "1 % unguenstig")):
    top = 200e3 * (1 - tol); lo_on = par(10e3 * (1 + tol), 100e3 * (1 + tol)); lo_off = 10e3 * (1 + tol)
    k_on = lo_on / (top + lo_on); k_off = lo_off / (top + lo_off)
    print(f" {name}: Faktor U60 ein 1/{1/k_on:.2f}, U60 aus (S-Seite) 1/{1/k_off:.2f}")
    for v in (30.7, 31.0, 36.8, 42, 45, 46, 52.8, 65, 69.4):
        print(f"   {v:5.1f} V -> ADC-Pin {v*k_on:.3f} V | S-Pin bei U60 aus {v*k_off:.3f} V")
    print(f"   3,3 V am Pin bei {3.3/k_on:.1f} V Bus, 3,6 V bei {3.6/k_on:.1f} V; S-Pin 3,6 V (U60 aus) bei {3.6/k_off:.1f} V")
rth = par(200e3, 10e3, 100e3); tau = rth * 101e-9
print(f" Quellimpedanz am ADC-Pin {rth/1e3:.2f} kOhm, tau = {tau*1e3:.2f} ms, fg = {1/(2*math.pi*tau):.0f} Hz, 1 % eingeschwungen nach {4.6*tau*1e3:.1f} ms")
print(" ADC-Fehler laut Datenblatt Tab. 5-6 umgerechnet auf den Bus (x23): ATTEN2 +-10 mV = +-%.2f V (nur bis 1,6 V = %.1f V Bus); ATTEN3 +-50 mV = +-%.2f V" % (0.010*23, 1.6*23, 0.050*23))
print(" FW-34 Ziel +-0,2 V bei 45 V entspricht +-%.1f mV am Pin (45 V -> %.3f V, nur ATTEN3)" % (0.2/23*1e3, 45/23))
for r in (6.81e3, 6.65e3):
    lo = par(r, 100e3); k = lo / (200e3 + lo)
    print(f" Vorschlag R252/R256 = {r/1e3:.2f}k: 1/{1/k:.2f}; 46 V -> {46*k:.3f} V, 49 V -> {49*k:.3f} V, 52,8 V -> {52.8*k:.3f} V, 65 V -> {65*k:.3f} V; +-10 mV = +-{0.010/k:.2f} V Bus")
print("== 2 MOTION_IMON (R59 10k, R60 20k, R61 10k, R258 100k; TPS4811: I_IMON = 0,9*Vsns/RSET, RSET=R30=100, Rsns 0,5 mOhm) ==")
lo = par(10e3, 100e3); rraw = par(10e3, 20e3 + lo); k = lo / (20e3 + lo); g = 0.9 * 0.5e-3 / 100 * rraw * k
print(f" {g*1e3:.3f} mV/A am ADC; 50 A {50*g:.3f} V, 64 A {64*g:.3f} V, 115 A {115*g:.3f} V; V(IMON)max 5,5 V (DS 8.3.4) -> ADC max {5.5*k:.2f} V; ATTEN0 (0..0,85 V) reicht bis {0.85/g:.0f} A, +-5 mV = +-{0.005/g:.2f} A")
print("== 3 NTC 10k B3380 an 10k Pull-up (TEMP_MAIN/MOTION, Beta-Naeherung) ==")
for T in (-20, 0, 25, 70, 85, 95, 110):
    R = 10e3 * math.exp(3380 * (1 / (T + 273.15) - 1 / 298.15)); V = VDD * R / (R + 10e3)
    dVdT = V * (1 - V / VDD) * 3380 / (T + 273.15) ** 2
    print(f" {T:4d} degC: R = {R/1e3:6.2f}k, U = {V:.3f} V, {dVdT*1e3:5.1f} mV/K -> +-50 mV = +-{0.05/dVdT:.1f} K, +-10 mV = +-{0.01/dVdT:.1f} K, +-5 mV = +-{0.005/dVdT:.1f} K")
print("== 4 A3-17 Serienwiderstand Rs an Fehlerleitungen mit 10k-Pull-up (IO36/37/38), ebenso IO15, IO48 ==")
print(f" ESP32-S3: VIH >= {VIH:.3f} V, VIL <= {VIL:.3f} V, Leckstrom 50 nA; SN74LVC1G11 (U28): VIH 2,0 V, VIL 0,8 V")
for Rs in (0, 10e3, 22e3, 47e3, 100e3):
    for Ron, nm in ((90, "TPS48110 FLT 90 Ohm"),):
        v_fault_gpio_hi = VDD * Ron / (Ron + (par(10e3, Rs) if Rs else 1e-9)) if Rs else float('nan')
    v_line_gpio_lo = VDD * Rs / (Rs + 10e3)
    v_pin_low_wpu = VDD * (Rs + 90) / (RPU + Rs + 90)
    v_pin_high_wpd = VDD * RPU / (RPU + Rs + 10e3)
    i_fault = VDD / 10e3 + (VDD / Rs if Rs else float('inf'))
    print(f" Rs={Rs/1e3:5.0f}k: Fehler aktiv + GPIO faelschlich HIGH: Leitung {v_fault_gpio_hi*1e3 if Rs else float('nan'):6.0f} mV, Senkenstrom {i_fault*1e3:5.2f} mA | kein Fehler + GPIO faelschlich LOW: Leitung {v_line_gpio_lo:.2f} V | Pin-Low mit int. Pull-up 45k: {v_pin_low_wpu:.2f} V | Pin-High mit int. Pull-down 45k: {v_pin_high_wpd:.2f} V | Leckfehler {50e-9*Rs*1e3:.1f} mV, tau(20 pF) {Rs*20e-12*1e6:.2f} us")
print(" Optokoppler U34 (VOS618A-3, CTR min 100 %% bei IF 1 mA/VCE 5 V; VCEsat-Test IF 1 mA, IC 0,25 mA): IF = (10-1,2-0,6-0,3)/4,7k = %.2f mA" % ((10 - 1.2 - 0.6 - 0.3) / 4.7))
for Rs in (10e3, 47e3):
    ic = VDD / 10e3 + VDD / Rs; print(f"   Rs={Rs/1e3:.0f}k: noetiger IC bei GPIO HIGH {ic*1e3:.2f} mA -> CTR(sat) >= {ic/1.68e-3*100:.0f} % (ohne Fehlansteuerung 0,33 mA -> {0.33/1.68*100:.0f} %)")
print("== 5 MAIN_FAULT_N (R215 47k an AON_3V3 3,193..3,499 V, U60, R259 330k, Rs an IO35; LM74930 R(FLT) <= 60 Ohm; U53 LVC1G14: VT+ <= 1,87 V, VT- 0,84..1,16 V bei 3 V) ==")
for aon in (3.193, 3.343, 3.499):
    print(f" AON {aon:.3f} V: High am IO35 = {aon*330/377:.3f} V (VIH {VIH:.3f} V bei VDD 3,3; {0.75*3.35:.3f} V bei 3,35)")
for Rs in (10e3, 47e3, 100e3, 220e3):
    lo = par(Rs, 330e3); v = 3.343 * lo / (47e3 + lo); vhi = 60 * (3.343 / 47e3 + 3.3 / Rs)
    print(f" Rs={Rs/1e3:.0f}k: GPIO faelschlich LOW -> MAIN_FAULT_N = {v:.2f} V ({'unter VT- -> Hauptfehler-Latch' if v < 0.84 else ('im Hysteresefenster' if v < 1.16 else 'bleibt HIGH')}); GPIO HIGH + FLT aktiv -> {vhi*1e3:.0f} mV; Leckfehler {50e-9*Rs*1e3:.1f} mV")
print("== 6 Hall-Eingang IO8 (ACS71240-010B3: 1,65 V, 132 mV/A, VSAT 0,3 / VCC-0,3 V, RL >= 10k, CL <= 4,7 nF) ==")
for rs, rpd, c in ((1e3, 100e3, 100e-9), (10e3, 20e3, 100e-9)):
    k = rpd / (rs + rpd); rth = par(rs, rpd); tau = rth * c
    print(f" Rs={rs/1e3:.0f}k, Pull-down {rpd/1e3:.0f}k, C={c*1e9:.0f}n: Faktor {k:.4f}; 0 A -> {1.65*k:.3f} V; +10 A -> {2.97*k:.3f} V; -10 A -> {0.33*k:.3f} V; Saettigung 3,0 V -> {3.0*k:.3f} V; Kurzschluss nach 3,3 V -> {3.3*k:.3f} V; Kabel ab -> 0 V")
    print(f"    Last am Sensor {((rs+rpd)/1e3):.0f} kOhm; tau = {tau*1e6:.0f} us, fg = {1/(2*math.pi*tau):.0f} Hz; Rauschen 150 uA/rtHz -> {150e-6*math.sqrt(1.57/(2*math.pi*tau))*1e3:.1f} mA eff; Ladeschwelle 0,3 A = {0.3*0.132*k*1e3:.1f} mV; Sensor-Offsetdrift +-15 mV = +-{0.015/0.132:.2f} A, mit Lebensdauer +-28 mV = +-{0.028/0.132:.2f} A")
print(" Versorgung: PTC 1206L005 (Werte aus Aenderungsliste 4.3: Rmin 3,6 Ohm, nach Ausloesung bis 20 Ohm): Kurzschlussstrom vor dem Ausloesen 3,3/3,6 = %.2f A; Abfall bei 12 mA: %.0f..%.0f mV" % (3.3/3.6, 3.6*12, 20*12))
print("   mit ESP32-Spitze 0,355 A: %.2f A > Strombegrenzung U12 min. 1,1 A -> V3V3 nicht garantiert" % (3.3/3.6 + 0.355))
print("   TPS22943 (ILIM 40/65/80 mA, rON typ 0,5 Ohm bei 3,3 V): Abfall bei 12 mA %.0f mV; Kurzschluss <= 80 mA; Verlust im Schalter <= %.2f W" % (0.5*12, 3.3*0.08))
print("== 7 UART0-RX (R263 100k nach Masse gegen internen Pull-up 45k typ, kein Programmer) ==")
for rpu in (30e3, 45e3, 60e3): print(f" RPU {rpu/1e3:.0f}k: U0RXD = {VDD*100e3/(100e3+rpu):.2f} V (VIH {VIH:.3f} V, VIL {VIL:.3f} V)")
print("== 8 EN-Kontakt J21.5 nach Masse: Last an U26 = 3,3/1k + 3,3/10k = %.2f mA (VOH-Angabe TPS3839: VDD-0,4 V bei 2 mA)" % (3.3 + 0.33))
print("== 9 ESD an J15 (C310 100 nF direkt an IO4, kein Serienwiderstand): 150 pF/8 kV = %.1f uC -> %.0f V an 100 nF ohne Ableitung; TPD1E10B06 leitet erst ab 6 V, IO4-Schutzdiode ab ca. VDD+0,6 = 3,9 V" % (150e-12*8e3*1e6, 150e-12*8e3/100e-9))
print("   mit 1 kOhm zwischen Stecker/Diode und IO4: Strom in den Pin <= (10 V-3,9 V)/1k = %.1f mA" % ((10-3.9)))
print("== 10 LED-Daten: Diode an LED_DATA_OUT hinter R248 330 Ohm: Reststrom in U14 <= (10-5,5)/330 = %.0f mA; tau 330 Ohm x 12 pF = %.1f ns" % ((10-5.5)/330*1e3, 330*12e-12*1e9))
print("== 11 Taster J20: Druck tau = 1k x 10n = 10 us; Loslassen 100k x 10n = 1 ms; Kontaktstrom 33 uA")
print("== 12 Watchdog TPS3431S, CWD offen, SET1 high: tWD 1,36/1,60/1,84 s; tRST 170/200/230 ms; WDI: fallende Flanke")
