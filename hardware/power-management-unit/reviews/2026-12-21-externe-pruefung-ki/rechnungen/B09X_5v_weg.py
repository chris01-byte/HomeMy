#!/usr/bin/env python3
"""B09X: 5-V-Weg mit den gemessenen Werten des Wandlerherstellers (Mean Well, Test Report DDR-30L-5, nachgeladen/MeanWell_DDR-30L-5-rpt.pdf):
Konstantstrom 127,5 % = 7,65 A (S. 4, Datenblatt 110..150 %), Lastsprung Voll-/Leerlast 261 mVss bei 120 Hz (S. 3), OVP 6,76 V (S. 4), C5 680 uF (S. 5).
LED-Zustände aus firmware/pmu-esp32/main/led.c, Grenzen aus contracts/hardware/pmu-parameters.yaml (led_count 1..300, led_brightness_pct 5..100)."""
C5, VOFF = 680e-6, 17.365
print('Haltezeit bei 48 V und 30 W: %.1f ms gerechnet, 21,8 ms gemessen' % (.5 * C5 * (48 ** 2 - VOFF ** 2) / (30 / .8805) * 1e3))
print('\nFehler an J18: V5V und Wärme im Fehler bei Konstantstrom 6,6 / 7,65 / 9 A (0,4 A für die Logik abgezogen)')
for R in (0.1, 0.3, 0.5, 0.7, 0.8, 1.0, 1.5, 2.0, 3.0):
    r = [min(5.0, (i - .4) * R) for i in (6.6, 7.65, 9.0)]
    print('  %.1f Ohm: V5V %.2f / %.2f / %.2f V, Wärme %4.1f / %4.1f / %4.1f W%s' % (R, *r, *(v * v / R for v in r), '   alles läuft weiter, keine Meldung' if min(r) >= 4.75 else ('   Logik läuft weiter (V3V3 fällt erst unter rund 3,4 V aus)' if r[1] > 3.4 else '   Logik fällt aus, Hauptschalter öffnet')))
print('  Was der Fehler am Akkustrom ausmacht: 35 W -> %.1f A bei 36 V; U4 trennt garantiert erst ab 1,82 A = %.0f W am Wandlereingang bei 36 V' % (35 / .88 / 36, 1.82 * 36))
print('\nLED-Strom nach led.c')
for n, b in ((300, 1.0), (60, 0.4)):
    for m in (12, 20): print('  %d LED, %d %%, %d mA je Kanal: Herunterfahren Spitze %.1f A, READY_LIMITED dauernd %.1f A, READY %.1f A' % (n, b * 100, m, n * b * m / 1e3 * 415 / 255, n * b * m / 1e3 * 375 / 255, n * b * m / 1e3))
print('\nEinbruch beim Lastsprung: %.2f V Spitze-Spitze zwischen Voll- und Leerlast ohne äußere Kapazität; ungünstigste V5V an U13:' % .261)
v = 5.0 * (1 - .02) - .5 * .261 - 5.5 * (2 * .0172 + .0097 + .0037)
print('  5,0 V - 2 %% - 0,13 V - 5,5 A x (1 m Kabel hin und zurück 34 mOhm + Platine 13 mOhm) = %.2f V; Unterspannungserkennung TCAN1042 fallend höchstens 4,25 V' % v)
