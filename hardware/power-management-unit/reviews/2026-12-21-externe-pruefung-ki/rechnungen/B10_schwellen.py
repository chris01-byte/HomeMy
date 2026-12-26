#!/usr/bin/env python3
"""B10: Schwellen des Bremschoppers, min/typ/max, aus der Netzliste A3 nachgerechnet.

Eingangswerte und Quellen
- Widerstände (Netzliste): R302 160k + R303 1,40k / R304 10,0k; Rückkopplung R305+R306+R331 = 1M+1M+690k vom Gate;
  R308 174k / R309 10,0k; R312 90,9k / R313 10,0k; R314 1,00k / R315 100k; R311 10,0k; R421 10k 1 % (RC0805FR);
  R300 75,0k / R301 10,0k; R325 117k / R326 24,9k.
  TNPW0805...BEEA: Toleranz 0,1 %, TK 25 ppm/K (Vishay TNPW e3, Dok. 28758, Tab. Technical Specifications);
  Drift |dR/R| Lastlebensdauer 1000 h: 0,05 % angesetzt (Standard Operation Mode, gleiches Dokument).
- U31 REF5025IDR: +-0,05 %, 3 ppm/K (TI SBOS410O, S. 7), Lastregelung 50 ppm/mA x 0,65 mA (S. 7),
  thermische Hysterese + Langzeitdrift 70 + 40 ppm (S. 7).
- U32 LM339BIPWR: VIO +-5,5 mV (-40...85 °C), typ. +-0,37 mV; IB 0...-50 nA (aus dem Pin), typ. -3,5 nA (TI SLCS006Z, S. 7).
- U30 TPS7A4001: VREF 1,173 V, Gesamtgenauigkeit +-2,5 % (TI SBVS162B, S. 5).
- U33 UCC27511: Ausgang schaltet bis nahe VDD bzw. GND (TI SLUSAW9F, S. 8), Abfall am unbelasteten Gate vernachlässigbar.
- U36 TPS3808G01: VIT 0,405 V +-2 %, Hysterese typ. 1,5 %, max. 3 %, ISENSE +-25 nA (TI SBVS050N, S. 6).
- D416 BAT54S: IR(VR,T) typisch aus Fig. 2 (Nexperia BAT54S, 1 July 2022, S. 3), Maximum 25 °C: 2 µA bei 25 V.
- NTCLE100E3103GB0: R(T) aus Tabelle (Vishay 29049, S. 10), R25 +-2 %, B +-0,75 %.
"""
import itertools
import math

import numpy as np

T_MIN, T_MAX, T0 = 0.0, 70.0, 25.0          # Platinentemperatur im Chopper-Bereich, °C (Annahme: 0 °C kalt, 70 °C Betriebsgrenze)
dT = max(T_MAX - T0, T0 - T_MIN)
TOL, TK, DRIFT = 1e-3, 25e-6, 5e-4
eR = TOL + TK * dT + DRIFT                   # je Widerstand, Vorzeichen unabhängig (härtester Fall)
eRef = 5e-4 + 3e-6 * dT + 50e-6 * 0.65 + 110e-6
VREF = 2.5
VOS = 5.5e-3
IB = 50e-9                                   # fließt aus dem Eingang heraus -> hebt den Knoten an
print(f'Widerstandsfehler je Teil +-{eR*100:.3f} %  Referenz +-{eRef*1e6:.0f} ppm  (dT {dT:.0f} K)')

V10 = [1.173 * (1 + 75 / 10) * k for k in (0.975, 1.0, 1.025)]
print('CHOP_10V min/typ/max: %.3f / %.3f / %.3f V' % tuple(V10))


def k1(vg, rt, rb, rf, vr, vos, ib):
    # Knoten CHOP_SENSE = vr+vos (Umschaltpunkt): (Vb-Vs)/rt + (vg-Vs)/rf + ib = Vs/rb
    vs = vr + vos
    return vs + rt * (vs / rb - (vg - vs) / rf - ib)


def ecken(f, **bereich):
    namen = list(bereich)
    w = [f(**dict(zip(namen, p))) for p in itertools.product(*[bereich[n] for n in namen])]
    return min(w), max(w)


rt0, rb0, rf0 = 161.4e3, 10e3, 2.69e6
R = lambda r: (r * (1 - eR), r * (1 + eR))                    # noqa: E731
vr = (VREF * (1 - eRef), VREF * (1 + eRef))
an_typ = k1(0, rt0, rb0, rf0, VREF, 0, 3.5e-9)
aus_typ = k1(V10[1], rt0, rb0, rf0, VREF, 0, 3.5e-9)
an = ecken(k1, vg=(0.0, 0.05), rt=R(rt0), rb=R(rb0), rf=R(rf0), vr=vr, vos=(-VOS, VOS), ib=(0, IB))
aus = ecken(k1, vg=(V10[0] - 0.05, V10[2]), rt=R(rt0), rb=R(rb0), rf=R(rf0), vr=vr, vos=(-VOS, VOS), ib=(0, IB))
hyst = ((V10[0] - 0.1) * rt0 / rf0 * (1 - 2 * eR), V10[1] * rt0 / rf0, V10[2] * rt0 / rf0 * (1 + 2 * eR))
print('\nK1 Chopper EIN  min/typ/max: %.3f / %.3f / %.3f V' % (an[0], an_typ, an[1]))
print('K1 Chopper AUS  min/typ/max: %.3f / %.3f / %.3f V' % (aus[0], aus_typ, aus[1]))
print('K1 Hysterese    min/typ/max: %.3f / %.3f / %.3f V' % hyst)

ov = lambda rt, rb, vr, vos, ib: (vr + vos) + rt * ((vr + vos) / rb - ib)      # noqa: E731
ov_typ = ov(174e3, 10e3, VREF, 0, 3.5e-9)
o = ecken(ov, rt=R(174e3), rb=R(10e3), vr=vr, vos=(-VOS, VOS), ib=(0, IB))
print('K2 Motion aus   min/typ/max: %.3f / %.3f / %.3f V (keine Hysterese)' % (o[0], ov_typ, o[1]))

# Monte-Carlo: Toleranzen gleichverteilt, zeigt, wie wahrscheinlich die Ecken sind
rng = np.random.default_rng(1)
n = 200000
u = lambda a: rng.uniform(-a, a, n)                           # noqa: E731
# R302 und R303 getrennt, Rückkopplung drei Teile
rt = 160e3 * (1 + u(eR)) + 1.4e3 * (1 + u(eR))
rb = 10e3 * (1 + u(eR))
rf = 1e6 * (1 + u(eR)) + 1e6 * (1 + u(eR)) + 690e3 * (1 + u(eR))
vrm = VREF * (1 + u(eRef))
vos = np.clip(rng.normal(0, 1.2e-3, n), -VOS, VOS)
ib = rng.uniform(0, 25e-9, n)
vg = V10[1] * (1 + u(0.025))
von = k1(0, rt, rb, rf, vrm, vos, ib)
voff = k1(vg, rt, rb, rf, vrm, vos, ib)
print('\nMonte-Carlo (Gleichverteilung R/Ref, Offset sigma 1,2 mV), 0,1 % / 50 % / 99,9 %:')
print('  EIN  %.3f / %.3f / %.3f V' % tuple(np.percentile(von, [0.1, 50, 99.9])))
print('  AUS  %.3f / %.3f / %.3f V' % tuple(np.percentile(voff, [0.1, 50, 99.9])))
for g in (42.0, 42.21, 42.42):
    print('  Anteil der Geräte mit AUS-Schwelle unter %.2f V: %.2f %%' % (g, 100 * np.mean(voff < g)))

# Einfluss der einzelnen Beiträge auf EIN
print('\nBeiträge zur EIN-Schwelle:')
print('  Widerstände (R302/303 gegen R304) +-%.0f mV' % (1e3 * 2 * eR * rt0 * VREF / rb0))
print('  Referenz                          +-%.0f mV' % (1e3 * eRef * an_typ))
print('  Offset 5,5 mV                     +-%.0f mV' % (1e3 * VOS * (1 + rt0 / rb0 + rt0 / rf0)))
print('  Eingangsstrom 50 nA                -%.0f mV' % (1e3 * IB * rt0))

# --- U36: Freigabe der Referenz
for name, vit in (('min', 0.405 * 0.98), ('typ', 0.405), ('max', 0.405 * 1.02)):
    k = 1 + 117 / 24.9
    print(f'\nU36 {name}: fallend {vit*k:.3f} V, steigend (Hyst. 1,5/3 %) {vit*1.015*k:.3f}/{vit*1.03*k:.3f} V', end='')
print('\n  -> größte Einschaltschwelle %.3f V + 25 nA x 20,5k x 5,7 = %.3f V gegen Referenz min %.4f V'
      % (0.405 * 1.02 * 1.03 * 5.6988, 0.405 * 1.02 * 1.03 * 5.6988 + 25e-9 * 20530 * 5.6988, VREF * (1 - eRef)))

# --- Bleibt der Chopper am vollen Akku eingeschaltet? Bus = Leerlaufspannung - Ri x (Bank + Systemlast)
print('\nEinrasten nach einem Bremsvorgang: nötige Leerlaufspannung der Quelle (Akku/Ladegerät), damit der Bus über AUS bleibt')
for name, voff in (('AUS min', aus[0]), ('AUS typ', aus_typ)):
    for ri in (0.03, 0.05, 0.10):
        print('  %s %.2f V, Ri %3.0f mOhm, Bank %.1f A + Systemlast 3 A: %.2f V' % (name, voff, ri * 1e3, voff / 4.1, voff + ri * (voff / 4.1 + 3)))
print('  Vollgeladener Akku 42,0 V ohne Ladegerät: Bus unter Last %.2f...%.2f V -> Chopper schaltet ab' % (42 - 0.1 * 13.3, 42 - 0.03 * 13.3))
