#!/usr/bin/env python3
"""B08 – elektrische Rechnung der Schleife J22, jeweils Minimum / typisch / Maximum.

Quellen
  Netzliste A3: V3V3 -R401 220R- J22.1; J22.2 -R239 220R- RAW; RAW: R238 1k5 nach LOGIC_GND, C243 100 nF, U61.2
  TLV1117LV33 SBVS160C S. 5: Vout +-1,5 %, Netzausregelung 5 mV, Lastausregelung 35 mV (max)
  TPS3839G33 SBVS193D S. 7: VIT- 3,003-3,126 V; darunter Reset und Löschen über ESP_CHIP_EN
  SN74LVC1G17 SCES351Y S. 6: VT+ / VT- bei 3,0 V und 4,5 V (linear interpoliert), II +-5 uA, VI höchstens 5,5 V (abs. 6,5 V)
  TPD1E10B06 SLLSEB1G S. 5: VRWM 5,5 V, VBR min 6 V bei 1 mA, 10 V bei 1 A, 14 V bei 5 A (8/20 us), 100 nA
  Yageo RC0805FR +-1 %, 1/8 W; C243 GRM21BR71C104KA01L 100 nF +-10 %, X7R +-15 % (Alterung 5 % angenommen)
  SN74LVC1G11 S. 6 tpd 6,2 ns, 1G17 S. 7 6,5 ns, 1G74 S. 7 CLR->Q 7,9 ns (alle max, -40..125 Grad)
  TPS4811-Q1 SLUSEE5E S. 9/10: INP->PD höchstens 1 us, RPD 0,69 / 1,34 Ohm
  PSMN1R4-100ASE Datenblatt 2025-10-20: QG 122/244/366 nC, QGD 11/36,5/84 nC, RG 0,5/1,01/2,01 Ohm, VGS(pl) 4,5 V
"""
import itertools
import math

def titel(t): print('\n' + t + '\n' + '-' * len(t))

# --- Versorgung ------------------------------------------------------------------------------------------------------
VCC = (3.3 * 0.985 - 0.040, 3.3, 3.3 * 1.015 + 0.005)
print('V3V3 (U12): %.3f / %.3f / %.3f V; unter 3,003-3,126 V löst U26 aus' % VCC)

def vt(vcc, a, b):                      # Schwelle interpoliert zwischen 3,0 und 4,5 V
    return a + (b - a) * (vcc - 3.0) / 1.5
VTP = lambda v: (vt(v, 1.48, 2.19), vt(v, 1.92, 2.74))
VTM = lambda v: (vt(v, 0.89, 1.51), vt(v, 1.20, 1.97))
R = lambda nom: (nom * 0.99, nom, nom * 1.01)
R401, R239, R238 = R(220.0), R(220.0), R(1500.0)

titel('1  Schleife geschlossen: Kontaktstrom und Pegel an U61')
fall = []
for v, a, b, c in itertools.product(VCC, R401, R239, R238):
    i = v / (a + b + c)
    fall.append((i * 1e3, i * c, v))
nenn = 3.3 / 1940
print('Kontaktstrom %.2f / %.2f / %.2f mA (die Unterlagen nennen "einige mA")' % (min(f[0] for f in fall), nenn * 1e3, max(f[0] for f in fall)))
print('Spannung am offenen Kontakt: V3V3 = 3,3 V')
print('Pegel MOTION_PERMIT_RAW %.3f / %.3f / %.3f V' % (min(f[1] for f in fall), nenn * 1500, max(f[1] for f in fall)))
res = min(f[1] - VTP(f[2])[1] for f in fall)
print('kleinster Abstand zur oberen Schwelle VT+ (max): %.2f V' % res)
rmax = min(v * c / VTP(v)[1] - a - b - c for v, a, b, c in itertools.product(VCC, R401, R239, R238))
print('zulässiger Zusatzwiderstand von Kontakt und Kabel: höchstens %.0f Ohm im ungünstigsten Fall (nominal %.0f Ohm)' % (rmax, 3.3 * 1500 / VTP(3.3)[1] - 1940))
print('Leitung: 0,14 mm² (AWG26) rund 0,14 Ohm/m; 10 m hin und zurück 2,8 Ohm = unkritisch')

titel('2  Schleife offen: Restpegel')
print('Leckstrom U61 5 uA + D401 0,1 uA über R238 max: %.1f mV (untere Schwelle VT- mindestens %.2f V)' % (5.1e-6 * R238[2] * 1e3, VTM(3.0)[0]))
i_h = VTP(3.21)[0] / R238[0]
print('eingekoppelter Strom, der ein falsches "geschlossen" erzeugt: über %.2f mA Gleichanteil bzw. bei 20 kHz über %.0f mA durch C243' % (i_h * 1e3, VTP(3.21)[0] * 2 * math.pi * 20e3 * 100e-9 * 1e3))

titel('3  Reaktionszeit der Hardware: Kontakt öffnet -> Gate aus')
C = (100e-9 * 0.90 * 0.85 * 0.95, 100e-9, 100e-9 * 1.10 * 1.15)
def tab(v, a, b, c, cap, th): return c * cap * math.log(v * c / (a + b + c) / th)
tmin = min(tab(v, a, b, c, C[0], VTM(v)[1]) for v, a, b, c in itertools.product((3.003,) + VCC, R401, R239, R238))
ttyp = tab(3.3, 220, 220, 1500, C[1], sum(VTM(3.3)) / 2)
tmax = max(tab(v, a, b, c, C[2], VTM(v)[0]) for v, a, b, c in itertools.product((3.003,) + VCC, R401, R239, R238))
print('Entladen von C243 (%.0f / %.0f / %.0f nF) über R238 bis VT-: %.0f / %.0f / %.0f us' % (C[0] * 1e9, C[1] * 1e9, C[2] * 1e9, tmin * 1e6, ttyp * 1e6, tmax * 1e6))
tlog = (6.5 + 6.2 + 6.2 + 7.9 + 6.2) * 1e-9
print('Logik U61, U29, U50, U27 (CLR->Q), U54: höchstens %.0f ns' % (tlog * 1e9))
def taus(qg, qgd, rg, rpd, u0=12.3, upl=4.5):
    r = 10.0 * 1.01 + rg + 4 * rpd           # R_PD führt den Strom aller vier Gates
    ciss = qg / 10.0
    return r * ciss * math.log(u0 / upl) + qgd * r / upl
t_g = (taus(122e-9, 11e-9, 0.5, 0.69), taus(244e-9, 36.5e-9, 1.01, 0.69), taus(366e-9, 84e-9, 2.01, 1.34, 13.0, 4.0))
print('U2: INP->PD höchstens 1 us; Gate-Entladung Q7-Q10 bis zum Ende des Plateaus %.2f / %.2f / %.2f us' % tuple(t * 1e6 for t in t_g))
ges = (tmin + t_g[0], ttyp + 0.5e-6 + t_g[1] + tlog / 2, tmax + 1e-6 + t_g[2] + tlog)
print('=> Quelle vom Motion-Bus getrennt nach %.0f / %.0f / %.0f us' % tuple(1e6 * t for t in ges))
print('=> kürzeste Kontaktunterbrechung, die das Latch löscht (und damit alle Antriebe stromlos macht): ab %.0f us im empfindlichsten Fall' % (tmin * 1e6))
print('=> Unterbrechungen bis %.0f us werden sicher überbrückt; Vibrationsprellen von Kontakten liegt im Bereich ms' % (tmin * 1e6))
print('Firmware-Pfad (IO47 im 10-ms-Takt, dann REQUEST = 0): höchstens rund 10-20 ms')

titel('4  R238 offen (Einzelfehler): wie lange hält C243 den Pegel?')
for name, i in (('II max 5 uA', 5e-6), ('D401 100 nA max', 1e-7), ('typisch 1 nA (Annahme)', 1e-9)):
    print('   Entladestrom %-24s -> VT- (%.2f V) erst nach %.3g s' % (name, sum(VTM(3.3)) / 2, 100e-9 * (3.3 - sum(VTM(3.3)) / 2) / i))
print('   Fließt der Leckstrom von V3V3 her in den Knoten (Vorzeichen von II ist nicht festgelegt), bleibt der Eingang dauernd high.')

titel('5  Kurzschlüsse und Fremdspannung an J22')
def zeile(n, t): print('   %-34s %s' % (n, t))
isc = VCC[2] / R401[0]
zeile('J22.1 gegen Masse', 'Strom aus V3V3 %.1f / %.1f / %.1f mA, Verlust R401 %.0f mW (0805: 125 mW); RAW = 0 V -> Antriebe aus; V3V3 bleibt (U12: 1 A)' % (VCC[0] / R401[2] * 1e3, 15.0, isc * 1e3, VCC[2] ** 2 / R401[0] * 1e3))
zeile('J22.2 gegen Masse', 'Kontakt zu: ebenfalls %.1f mA; RAW = 0 V -> aus' % (isc * 1e3))
zeile('J22.1 mit J22.2 (Kabel, Brücke)', 'RAW = 2,55 V wie bei geschlossenem Kontakt -> Not-Halt unwirksam, nicht erkennbar')
v2 = 3.3 * 1500 / 1720
zeile('J22.2 gegen 3,3 V', 'RAW = %.2f V > VT+ -> Not-Halt unwirksam, nicht erkennbar' % v2)
v5 = [5.25 * R238[2] / (R238[2] + R239[0]), 5.0 * 1500 / 1720]
zeile('J22.2 gegen 5 V', 'RAW = %.2f V (max %.2f V) <= 5,5 V: kein Schaden; Not-Halt unwirksam' % (v5[1], v5[0]))
zeile('J22.1 gegen 5 V', 'Strom in V3V3 %.1f mA (max %.1f mA); unschädlich, solange die 3,3-V-Last größer ist (ESP32 aktiv > 20 mA)' % ((5 - 3.3) / 220 * 1e3, (5.25 - VCC[0]) / R401[0] * 1e3))
print()
print('   42 V an J22 (Berührung mit einer Akku-/Motion-Leitung; Quelle niederohmig):')
for rq in (0.05, 1.0, 10.0):
    # Schnittpunkt Quelle - Diode: V = 6..14 V, aus Datenblattpunkten 10 V/1 A, 14 V/5 A linear fortgesetzt
    i = (42 - 9.0) / (rq + 1.0)              # Uclamp = 9 V + 1 Ohm * I
    zeile('Quelle + Leitung %5.2f Ohm' % rq, 'Diodenstrom %.1f A, Klemmspannung %.0f V, Leistung %.0f W dauernd (Nennwert 90 W für 8/20 us) -> D400/D401 zerstört' % (i, 9 + i, i * (9 + i)))
for uk in (10.0, 14.0):
    zeile('J22.2, Diode klemmt auf %.0f V' % uk, 'U61-Eingang %.1f V (abs. Grenzwert 6,5 V), Strom durch R239 %.0f mA' % (uk * 1500 / 1720, (uk - uk * 1500 / 1720) / 220 * 1e3))
zeile('J22.2, Diode offen gebrannt', 'U61-Eingang bis %.1f V über R239; Verlust R239 bis %.1f W' % (42 * 1500 / 1720, (42 / 1720) ** 2 * 220))
ii = (42 - 3.3) / 220
zeile('J22.1, Diode offen gebrannt', 'Strom über R401 in V3V3 %.0f mA, Verlust %.1f W (0805: 0,125 W); U12 kann nicht senken -> V3V3 steigt bis zur Diode in U12 (V5V + 0,6 V); ESP32 abs. 3,6 V' % (ii * 1e3, ii * ii * 220))
print('   Ergebnis: Bei 42 V ist der Not-Halt während der Berührung überbrückt (RAW high) und danach nicht mehr verlässlich.')

titel('6  Spannung am Motion-Bus nach dem Trennen (Not-Halt)')
CB = (752e-6, 940e-6, 1128e-6)                     # C312/C313 470 uF +-20 %
CA = 2981e-6                                       # Antriebe: 3921 uF gemessen abzüglich 940 uF (Entwurfsangabe, nicht nachprüfbar)
CL = 416e-6                                        # Lift-Wandler, gemessen (Entwurfsangabe)
R_l = 1 / (1 / 22e3 + 1 / (100e3 + 10e3 * 100e3 / 110e3) + 1 / (160e3 + 1.4e3 + 10e3) + 1 / (174e3 + 10e3))
I_ch = 6e-3                                        # Chopper-Eigenverbrauch aus dem Bus (Annahme, U30 speist bis rund 11 V)
print('Dauerlast auf der Platine: %.1f kOhm (R332, R254-R257, R302-R304, R308/R309) und rund %.0f mA Chopper-Steuerung (Annahme)' % (R_l / 1e3, I_ch * 1e3))
def zeit(c, u0, u1, p=0.0, dt=2e-4):
    u, t = u0, 0.0
    while u > u1 and t < 600:
        i = u / R_l + (I_ch if u > 11 else 0.0) + (p / u if p else 0.0)
        h = max(dt, 0.0005 * c * u / i)
        u -= i / c * h
        t += h
    return t
print('%-58s %10s %10s %10s' % ('Zeit ab 42 V', 'auf 24 V', 'auf 12 V', 'auf 5 V'))
for name, c, p in (('nur Platine (752 / 940 / 1128 uF), typ', CB[1], 0), ('nur Platine, max', CB[2], 0),
                   ('mit Antrieben und Lift (4337 uF), 19 W Bereitschaft', CB[1] + CA + CL, 19.0),
                   ('mit Antrieben und Lift (4337 uF), 100 W', CB[1] + CA + CL, 100.0),
                   ('mit Antrieben und Lift (4337 uF), 1000 W', CB[1] + CA + CL, 1000.0)):
    # unter 24 V schalten die Antriebe ab (RobStride RS03/RS04 Betriebsbereich 24-60 V): Leistung nur bis 24 V
    a = zeit(c, 42, 24, p)
    b = a + zeit(c, 24, 12)
    d = b + zeit(c, 12, 5)
    print('%-58s %8.3f s %8.2f s %8.1f s' % (name, a, b, d))
e = 0.5 * (CB[1] + CA + CL) * (42 ** 2 - 24 ** 2)
print('In den Kapazitäten gespeicherte, für die Antriebe noch nutzbare Energie (42 V -> 24 V): %.1f J' % e)
print('Bereitschaft: 12 Gelenke x 40 mA (RS03/RS04 Handbuch, "Standby power <= 40 mA") x 40 V = %.0f W' % (12 * 0.04 * 40))
