#!/usr/bin/env python3
"""B07 - Zeiten, Pegel und Ruhestrom der Always-on-Logik mit Minimum / typisch / Maximum.

Quellen: LT3014B 3014bfb S. 4; LTC2954 2954fb S. 3, 9; LTC6993 Rev. F S. 4-5, 12-13; TPS3839 SBVS193D S. 7-8;
TPS3431 SNVSB66A S. 5-6; LM74930-Q1 SNOSDF6 S. 6-9, 15; SN74LVC1G14 SCES218AA S. 7; SN74LVC1G17 SCES351Y S. 6;
TLV1117LV SBVS160C S. 5; INA228 SLYS021A S. 5; TPS2663 SLVSE94G S. 7-9; DDR-30L-5 (Mean Well DDR-30-SPEC 2026-03-31 S. 2, Prüfbericht DDR-30L-5-rpt.pdf S. 2, 3, 5);
PSMN1R0-100ASF S. 7; PTVS1-xxxC-H S. 2; Kapazitäten: X7R +-10 % (16 V, 0805), X7R/X5R-Temperaturgang +-15 %, C0G +-5 %.
Bauteilwerte aus modell/bauteile.json.
"""
import math

T = lambda name, a, b, c, e='': print('  %-58s %10.4g  %10.4g  %10.4g  %s' % (name, a, b, c, e))
K = lambda s: print('\n%s\n  %-58s %10s  %10s  %10s' % (s, '', 'min', 'typ', 'max'))
print(__doc__)

K('1 AON_3V3 (U15, R202 174k 1 %, R203 100k 1 %, ADJ 1,18/1,22/1,26 V)')
vmin = 1.18 * (1 + 174 * .99 / (100 * 1.01))
vtyp = 1.22 * 2.74 + 4e-9 * 174e3
vmax = 1.26 * (1 + 174 * 1.01 / (100 * .99)) + 10e-9 * 174e3
T('AON_3V3', vmin, vtyp, vmax, 'V')
T('U17 TPS3839K33 Schwelle fallend', 2.857, 2.93, 2.974, 'V  (Freigabe +29 mV typ.)')
T('Reserve AON min. gegen Freigabe', vmin - 2.974 - .029, vtyp - 2.959, vmax - 2.886, 'V')
T('U16 LTC2954 Unterspannung fallend', 2.2, 2.3, 2.5, 'V')
T('U16 steigend (fallend + Hysterese 50/400/700 mV)', 2.25, 2.7, 3.2, 'V  -> Eckwert 3,2 V liegt knapp über AON min., nur als Ecke von Ecken')
T('Lücke U17 bis U16 (AON dazwischen: Logik zurückgesetzt, U16 nicht)', 2.857 - 2.5, 2.93 - 2.3, 2.974 - 2.2, 'V')
for ub in (27.5, 42.0):
    print('  Speisung über R200+R201 = 9,98 k bei %.1f V: höchstens %.2f mA' % (ub, (ub - vtyp - .36) / 9.98e3 * 1e3))

K('2 Pegel')
f = lambda v: (v - 3.0) / 1.5
T('MAIN_EN bei AON_WAKE_EN = high (R417/R29 je 100k 1 %)', vmin * 99 / 200 - .36e-6 * 50e3, vtyp / 2, vmax * 101 / 200, 'V  (LM74930 EN: ein <= 1,05 V, aus >= 0,41 V)')
T('WAKE_KILL high (R213 10k, R214 100k)', vmin * 99 / 109.1 - .1e-6 * 9.1e3, vtyp * 100 / 110, vmax * 101 / 110.9, 'V  (KILL 0,57..0,63 V + 50 mV)')
T('WAKE_EN_OD high (R206 47k, R207 1M, 6 uA Leck)', vmin * 990 / 1037.47 - 6e-6 * 45.3e3, vtyp * 1000 / 1047, vmax * 1010 / 1056.5, 'V')
T('  VT+ von U64 bei diesem AON', 1.48 + f(vmin) * .71, (1.7 + f(vtyp) * .77), 1.92 + f(vmax) * .82, 'V')
T('PB_RAW_N bei gedrücktem Taster (0 Ohm Kontakt)', vmin / 11, vtyp / 11, vmax * 1.01 / 10.91, 'V  (VT- von U20 mindestens %.2f V)' % (.84 + f(vmin) * .57))
rs = lambda v, vt: (vt * 11e3 - v * 1e3) / (v - vt)
print('  Größter Kontaktwiderstand, der noch als Druck gilt: %.1f kOhm; kleinster Nebenschluss, der noch als offen gilt: %.1f kOhm' % (
    rs(vmax, .84 + f(vmax) * .57) / 1e3, rs(vmin, 1.87 + f(vmin) * .87) / 1e3))
T('ESP_MAIN_HOLD_AON high (V3V3 3,21..3,35 V, 10k/100k)', 3.21 * .9075, 3.3 * .909, 3.35 * .911, 'V  (VIH 2,0 V)')
T('MAIN_FAULT_N high bei geschlossenem U60 (47k gegen 330k)', vmin * .873, vtyp * 330 / 377, vmax * .878, 'V  (VT+ U53 max. %.2f V, IO35 VIH 2,48 V)' % (1.87 + f(vmin) * .87))

K('3 Zeitglieder')
kmin, kmax = 9 / 11.5, 13.5 / 11.5                                   # Streuung aus der Tabelle S. 3 (tONT, tPDT bei 1500 pF)
ont = lambda c, k: k * (c / 1.56e-4 + 1)
T('Entprellung Ein: tDB,ON + tONT (C203 22 nF C0G 5 %)', 26 + ont(.022 * .95, kmin), 32 + ont(.022, 1), 41 + ont(.022 * 1.05, kmax), 'ms')
T('Zwangs-Aus: tPD,min + tPDT, C204 0,8/1,0/1,1 uF (Entwurf)', .052 + ont(.8, kmin) / 1e3, .064 + ont(1, 1) / 1e3, .082 + ont(1.1, kmax) / 1e3, 's')
T('  dto. mit X7R +-10 %, Temperatur +-15 %, Alterung -5 %', .052 + ont(.9 * .85 * .95, kmin) / 1e3, .064 + ont(1, 1) / 1e3, .082 + ont(1.1 * 1.15, kmax) / 1e3, 's')
T('KILL-Ausblendung nach EN', 400, 512, 650, 'ms')
T('Sperrzeit nach Aus (tEN,Lockout)', 200, 256, 325, 'ms')
r = 887 / 1887.
print('  U21 DIV-Verhältnis %.4f (%.4f..%.4f), Fenster DIVCODE 7: 0,4538..0,4838 -> N = 2^21, POL = 0 (Impuls high)' % (r, 887 * .99 / (887 * .99 + 1010), 887 * 1.01 / (887 * 1.01 + 990)))
t0 = 2 ** 21 * 120e3 / 50e3 * 1e-6
gmin, gmax = t0 * .97 * .99 * (1 - .0065), t0 * 1.03 * 1.01 * (1 + .0065)
T('Startfenster U21 (+-3 %, R208 1 % + 0,65 % TK)', gmin, t0, gmax, 's')
T('Rücksetzverzögerung U17/U26', 120, 200, 350, 'ms')
T('Watchdog U51 (CWD offen, SET1 = 1)', 1.36, 1.6, 1.84, 's')
T('  WDO-Impuls', 170, 200, 230, 'ms')
vtp = lambda v: (1.48 + f(v) * .71, 1.92 + f(v) * .82)
m_min = 4.7e3 * .99 * 1e-6 * .9 * .85 * .97 * math.log(vmax / (vmax - vtp(vmax)[0]))
m_typ = 4.7e-3 * math.log(vtyp / (vtyp - 1.86))
m_max = 4.7e3 * 1.01 * 1e-6 * 1.1 * 1.15 * math.log(vmin / (vmin - vtp(vmin)[1]))
T('Startmaske Hauptfehler (R262 4,7k, C254 1 uF, VT+ U62)', m_min * 1e3, m_typ * 1e3, m_max * 1e3, 'ms')
T('  LM74930 bis Gate-Treiber frei (0,175 ms + C2*V/I)', .175 + .9 * .97 * 5.4 / 2.7, .175 + .97 * 6.6 / 2.7, .27 + 1.1 * 7.9 / 1.3, 'ms')

K('4 Startkette von EN bis ESP_MAIN_HOLD (ESP32-Startzeit und Streuung des 5-V-Wandlers: Annahme)')
kette = [('LM74930 Ladungspumpe', 1.9, 2.5, 7.0), ('Gate-Rampe bis Bus oben (3 FET, 39..75 uA)', 5, 10, 47), ('eFuse U4: Verzögerung 0,742 ms + 49,5 us/nF', 1.8, 1.8, 2.5),
         ('eFuse U4: Rampe C25 22 nF (25 V/V, 2 uA) auf 36 V', 13, 15.8, 20), ('DDR-30L-5 Muster 27+7 ms / Grenzwert 120+85 ms / x2 angenommen', 34, 205, 410),
         ('U26 Rücksetzverzögerung', 120, 200, 350), ('ESP32: ROM, Bootloader mit Abbildprüfung 340 KB, IDF-Start (Annahme)', 300, 600, 1500)]
for n, a, b, c in kette:
    T(n, a, b, c, 'ms')
s = [sum(x[i] for x in kette) for i in (1, 2, 3)]
T('Summe', *s, 'ms')
print('  Reserve gegen das kürzeste Startfenster: %.2f s (typ. %.2f s)' % (gmin - s[2] / 1e3, t0 - s[1] / 1e3))
print('  Zweiter Start innerhalb desselben Fensters braucht mindestens diese Kette als Rest: Druck später als %.2f..%.2f s nach dem ersten EN scheitert (typ. Entprellung 0,174 s)' % (
    t0 - .174 - s[2] / 1e3, t0 - .174 - s[0] / 1e3))

K('5 Unterspannungsfilter C6 an MAIN_UVLO: Einschalten nach dem Anstecken')
k = 10.1 / 533.1
T('Zeitkonstante (523k||10,1k)*47 uF, +-20 %, X5R +-15 %', 9.909 * 47 * .8 * .85 / 1e3, 9.909 * 47 / 1e3, 9.909 * 47 * 1.2 * 1.15 / 1e3, 's')
T('Einschaltschwelle Akku (UVLO steigend 0,585/0,600/0,630 V)', .585 / k, .6 / k, .63 / k, 'V')
T('Ausschaltschwelle Akku (0,533/0,550/0,573 V)', .533 / k, .55 / k, .573 / k, 'V')
print('  C6 C2012X5R0J476M125AC: 47 uF bei 0 V, 39 uF bei 1 V (typische Kennlinie, TDK-Produktseite); min und typ damit integriert, max ohne diesen Abschlag')


def warten(ub, faktor, vr, abfall):
    """Ladezeit von 0 V bis vr über 9,909 kOhm mit spannungsabhängigem C6 (Sekunden)."""
    vi, n = k * ub, 4000
    if vi <= vr:
        return float('inf')
    return sum(47e-6 * faktor * (1 - abfall * (i + .5) * vr / n) * 9909 / (vi - (i + .5) * vr / n) * vr / n for i in range(n))


for ub in (42, 40, 38, 36, 34, 33):
    T('Wartezeit ab Anstecken bei %d V, bis UVLO freigibt' % ub, warten(ub, .8 * .85, .585, 8 / 47), warten(ub, 1, .6, 8 / 47), warten(ub, 1.2 * 1.15, .63, 0), 's')
print('  Frühestes EN nach dem Anstecken: 3 ms + 120..350 ms + 0,13..0,22 s = 0,26..0,57 s -> liegt davor, der Start wird als Unterspannung verriegelt')

K('6 Ruhestrom im Aus-Zustand (uA)')


def aus(ub, ecke):
    i = {'min': 0, 'typ': 1, 'max': 2}[ecke]
    v = (vmin, vtyp, vmax)[i]
    # LTC6993 Leerlauf: Tabelle S. 4, N>=512, zwischen RSET 50k und 800k linear in ISET, zwischen 2,25 und 5,5 V linear in V+
    iset = 1 / 120e3 * 1e6
    def leer(a50, a800, b50, b800):
        lo = b800 + (iset - 1.25) / 18.75 * (b50 - b800)
        hi = a800 + (iset - 1.25) / 18.75 * (a50 - a800)
        return lo + (v - 2.25) / 3.25 * (hi - lo)
    aon = {
        'U16 LTC2954': (4, 6, 12)[i],
        'R206 47k (WAKE_EN_OD von U16 auf low)': v / 47e3 * 1e6,
        'U21 LTC6993-1 Leerlauf': (leer(135, 65, 105, 55) * .8, leer(135, 65, 105, 55), leer(175, 100, 140, 90))[i],
        'Teiler R202/R203': v / 274e3 * 1e6,
        'Teiler R209/R210': v / 1887e3 * 1e6,
        'U17 TPS3839': (.1, .15, .5)[i],
        '16 Logikbausteine SN74LVC (typ. 0,1, max. 10 je Stück)': (0, 1.6, 160)[i],
        'MAIN_FAULT_N: R215 über U1.FLT und U60 (Leck; max. FLT low)': (0, 1, v / 47e3 * 1e6)[i]}
    s = sum(aon.values())
    aon['U15 Eigenstrom bei dieser Last'] = (7, 7 + s * .033, 20 + s * .08)[i]
    bat = {'AON über R200/R201 (Summe)': sum(aon.values()),
           'Teiler R25/R26 533,1k': ub / 533.1e3 * 1e6, 'Teiler R27/R28 742k': ub / 742e3 * 1e6,
           'U1 LM74930 Abschaltstrom': (2, 2.5, 5)[i],
           'U11 INA228 VBUS stromlos (Datenblatt nur: Shutdown 10 nA, aktiv 0,8..1,2 MOhm)': (0, .01, ub / .8)[i],
           'D1 PTVS1-043C-H (max. 10 bei 43 V)': (0, 1, 10)[i], 'Q1-Q3 Sperrstrom (0,14 typ., 2 max. je FET bei 25 °C)': (0, .42, 6)[i]}
    return aon, bat


for ub in (42.0, 36.0, 30.0):
    a = {e: aus(ub, e) for e in ('min', 'typ', 'max')}
    print('  Akku %.0f V' % ub)
    if ub == 42.0:
        for n in a['typ'][0]:
            T('    AON: ' + n[:51], a['min'][0][n], a['typ'][0][n], a['max'][0][n])
    for n in a['typ'][1]:
        T('    ' + n[:55], a['min'][1][n], a['typ'][1][n], a['max'][1][n])
    T('    SUMME', *[sum(a[e][1].values()) for e in ('min', 'typ', 'max')], 'uA')

print('\n7 Zeit bis zur BMS-Abschaltung (17,5 Ah; Eigenverbrauch des BMS und Selbstentladung unbekannt, hier 0 / 100 uA angesetzt)')
for name, q in (('voll 17,5 Ah', 17.5), ('5 % Rest', .875), ('2 % Rest (nach Unterspannungsabschaltung)', .35), ('1 % Rest', .175)):
    ityp = sum(aus(36.0 if q > 1 else 30.0, 'typ')[1].values()) * 1e-6
    imax = sum(aus(36.0 if q > 1 else 30.0, 'max')[1].values()) * 1e-6
    print('  %-44s typ. %7.0f Tage | max. Ruhestrom %7.0f Tage | max. + 100 uA BMS %7.0f Tage' % (name, q / ityp / 24, q / imax / 24, q / (imax + 1e-4) / 24))

K('8 3,3-V-Überwachung U26 (TPS3839G33) gegen U12 (TLV1117LV33)')
T('V3V3 (+-1,5 %, Lastregelung bis 35 mV, Netzregelung 5 mV)', 3.3 * .985 - .040, 3.3, 3.3 * 1.015, 'V')
T('U26 fallend', 3.003, 3.08, 3.126, 'V')
T('Reserve bis zur Abschaltung des ganzen Roboters', 3.3 * .985 - .040 - 3.126, .22, 3.3 * 1.015 - 3.003, 'V')

print('\n9 EN an J21 gegen Masse gezogen (Service-Reset): SW_RESET_N bleibt high?')
for rout, n in ((100, 'typ. 25 °C, Bild 6'), (170, '85 °C, Bild 6')):
    v = 3.3 / (1 + rout * (1 / 1e3 + 1 / 10e3))
    print('  Ausgangswiderstand U26 rund %d Ohm (%s): SW_RESET_N = %.2f V (VT- von U56 höchstens 1,3 V)' % (rout, n, v))

print('\n10 Flanken an Eingängen ohne Schmitt-Trigger (SN74LVC1G11/1G32: empfohlen höchstens 10 ns/V bei 3,3 V, SCES487J/SCES219W Abschn. 5.3)')
for n, r, c, u in (('U22.B ESP_MAIN_HOLD_AON: 9,1k, 6 pF', 9.1e3, 6e-12, 3.0), ('U28.A MOTION_FLT_N steigend: 10k, 280 mm Leitung, 42 pF', 1e4, 42e-12, 3.3),
                   ('U28.B MOTION_TEMP_FLT_N steigend: 10k, 293 mm, 43 pF', 1e4, 43e-12, 3.3), ('U29.B ESP_WDO_N steigend: 10k, 49 mm, 14 pF', 1e4, 14e-12, 3.3),
                   ('U29.A ESP_CHIP_EN: 1k, 285 mm, 34 pF ohne Kabel an J21', 1e3, 34e-12, 3.3)):
    print('  %-62s Zeitkonstante %6.0f ns -> rund %5.0f ns/V in Schwellennähe' % (n, r * c * 1e9, r * c / (u / 2) * 1e9))
print('  %-62s Anstieg/Abfall 5..14 us     -> rund 1900..5300 ns/V' % 'U28.C CHOP_FAULT_N (Optokoppler U34, 83465 Rev. 1.6 S. 3)')

print('\n11 DIV-Pin von U21 (470 kOhm Quellwiderstand, kein Schutzlack)')
v = 1.22 * 2.74
for ziel, txt in ((.5, 'DIVCODE 8: Ausgang invertiert'), (.4375, 'DIVCODE 6: Startfenster nur 0,63 s'), (.48375, 'Rand des zugesicherten Fensters')):
    du = abs(ziel - 887 / 1887) * v
    i = du / (1e6 * 887e3 / 1887e3)
    gegen = (v - 887 / 1887 * v) if ziel > .47 else 887 / 1887 * v
    print('  %-40s Verschiebung %5.1f mV = Leckstrom %.3f uA = Nebenschluss %.0f MOhm' % (txt, du * 1e3, i * 1e6, gegen / i / 1e6))

print('\n12 R202 offen (oder ADJ nach Masse): U15 regelt voll auf, AON_3V3 nur durch R200/R201 begrenzt')
for vk in (6.5, 9.0):
    print('  AON geklemmt auf %.1f V: Strom höchstens %.1f mA bei 42 V (SN74LVC absoluter Grenzwert 6,5 V, LTC6993 6 V, TPS3839 7 V)' % (vk, (42 - vk - .35) / 9.98))
print('  Eine Klemmung bei 5,1..5,6 V müsste höchstens %.1f mA und %.0f mW aufnehmen' % ((42 - 5.1) / 9.98, (42 - 5.1) / 9.98 * 5.6))

print('\n13 Neustart des ESP32 nach Absturz: Dauer bis board_init() (Schätzung) gegen Watchdog U51')
print('  Registerausgabe rund 2 KB + ROM/Bootloader/IDF-Meldungen rund 3 KB bei 115200 Bd: %.2f s; Abbildprüfung und Start 0,1..0,3 s' % (5000 * 10 / 115200))
print('  -> rund 0,5..0,8 s, in denen IO11 (Anforderung) und IO14 (HOLD) auf ihrem letzten Pegel bleiben; Obergrenze ohne Neustart: U51 1,36..1,84 s')

print('\n14 Haltezeit der 3,3 V nach dem Ausschalten bei abgeschaltetem PC (Wiedereinschalten, U55)')
print('  Frühestes neues EN nach dem Aus: Sperrzeit 200/256/325 ms + Entprellung 132/174/216 ms = 332/430/541 ms')
for ub in (30, 36, 42):
    z = []
    for c5, ipc, pw in ((544, 100, 2.1), (680, 220, 1.75), (816, 540, 1.2)):
        z.append(.5 * (c5 + ipc + 14.3) * 1e-6 * (ub * ub - 17 * 17) / pw + 2000e-6 * 1.6 / .2)
    print('  Akku %d V: %4.0f / %4.0f / %4.0f ms (Elko 544/680/816 uF, PC-Wandler 100/220/540 uF angenommen, Last am Bus 2,1/1,75/1,2 W)' % (ub, *[x * 1e3 for x in z]))

print('\n15 Rückstromsperre des LM74930 nach einer Unterbrechung (Regelschleife an DGATE, SNOSDF6 S. 8, 17)')
print('  MODE liegt an MAIN_EN (1,56..1,77 V, Schwelle höchstens 1,05 V): Sperre ist eingeschaltet')
for q, i, t in ((85e-9 * .15, 13.5e-6, 'PC aus, typisch'), (85e-9 * .35, 13.5e-6, 'PC 25 W, typisch'), (110e-9 * .25, 5e-6, 'PC aus, ungünstig'), (110e-9 * .4, 5e-6, 'PC 25 W, ungünstig')):
    print('  %-22s Gateladung %4.0f nC / %4.1f uA = %.1f ms, solange speist der Bus den Akkuknoten zurück' % (t, q * 1e9, i * 1e6, q / i * 1e3))

print('\n16 PC-Leistung, unter der die 3,3 V eine kurze Akku-Unterbrechung übersteht (B07-01), aus der Energie im Bus')
for name, c, td in (('nominal: 680 + 220 uF, U17 200 ms', 914e-6, .200), ('nominal, U17 120 ms', 914e-6, .120), ('ungünstig: 816 + 540 uF, U17 120 ms', 1370e-6, .120)):
    p = [.5 * c * (u * u - 17 * 17) / (td + .009 - 2000e-6 * 1.6 / .2) - 1.75 for u in (36, 42)]
    print('  %-38s Grenze %.1f W bei 36 V, %.1f W bei 42 V' % (name, *p))
