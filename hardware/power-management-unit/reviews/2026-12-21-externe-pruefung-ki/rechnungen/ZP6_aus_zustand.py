#!/usr/bin/env python3
"""ZP6 zu S02-04: Welche Netze und Bauteile führen bei AUS Akkuspannung? Wie lange bleibt der Motion-Bus geladen?
Nur aus Netzliste (modell/bauteile.json, netze.json) und Platinendatei (platine_bauteile.json); Datenblattwerte benannt."""
import json, math, re
from pathlib import Path
A = Path(__file__).resolve().parent.parent
B = json.loads((A / 'modell/bauteile.json').read_text())
N = json.loads((A / 'modell/netze.json').read_text())
P = json.loads((A / 'modell/platine_bauteile.json').read_text())


def ohm(w):
    w = w.replace(',', '.').replace(' ', '')
    m = re.match(r'^([0-9.]+)\s*(m|k|K|M|R)?R?([0-9]*)', w)
    if not m:
        return None
    x, e, n = m.groups()
    if n and '.' not in x:
        x = x + '.' + n
    return float(x) * {'m': 1e-3, 'k': 1e3, 'K': 1e3, 'M': 1e6, 'R': 1, None: 1}[e]


# 1) Ausbreitung der Akkuspannung bei AUS: Start BATT_FUSED_P; weiter durch Shunt, Widerstände und Netzbrücken.
#    Q1-Q3 sperren (Drain an BATT_SENSED_P, Source an MAIN_COMMON), D1 sperrt.
netz_r = {'BATT_FUSED_P': 0.0}
offen = ['BATT_FUSED_P']
while offen:
    n = offen.pop()
    for k in N[n]['knoten']:
        c = B[k['ref']]
        if c['dnp'] or not (k['ref'].startswith('R')):
            continue
        r = 0.0005 if k['ref'].startswith('RSH') else ohm(c['wert'])
        for p, i in c['pins'].items():
            z = i['netz']
            if z == n or z in ('BATT_N', 'LOGIC_GND') or z.startswith('unconnected'):
                continue
            g = netz_r[n] + (r or 0)
            if g < 20e3 and g < netz_r.get(z, 1e99):          # bis 20 kOhm: praktisch Akkuspannung bei Leerlauf
                netz_r[z] = g
                offen.append(z)
print('Netze mit Akkuspannung bei AUS (Weg vom Akku in Ohm):')
for n, r in sorted(netz_r.items(), key=lambda x: x[1]):
    print('   %-16s %10.4g' % (n, r))
teile = sorted({k['ref'] for n in netz_r for k in N[n]['knoten'] if not B[k['ref']]['dnp']}, key=lambda s: (re.sub(r'\d', '', s), int(re.sub(r'\D', '', s) or 0)))
print('Bauteile an diesen Netzen: %d: %s' % (len(teile), ', '.join(teile)))
fl = 0
for r in teile:
    for p in P[r]['pads']:
        if p['netz'] in netz_r and 'F.Cu' in '/'.join(p['kupfer']) and 'F.Mask' in '/'.join(p['technisch']):
            f = p['dx'] * p['dy']
            if p['form'].lower().startswith(('circle', 'oval', 'kreis')):
                f *= math.pi / 4
            fl += f
print('Lötflächen dieser Netze auf der Oberseite (Rechteck- bzw. Kreismaß der Pads): %.0f mm²' % fl)

# 2) Feste Entlader am Motion-Bus
ent = {}
for k in N['MOTION_BUS_P']['knoten']:
    if not k['ref'].startswith('R') or k['ref'].startswith('RSH'):
        continue
    ent[k['ref']] = B[k['ref']]
print('Widerstände an MOTION_BUS_P:', {r: (c['wert'], c['dnp']) for r, c in ent.items()})


def weg_nach_masse(start, erst):
    """Reihenkette ab Bauteil erst bis Masse (einfacher Teiler)"""
    r = ohm(B[erst]['wert'])
    n = [i['netz'] for i in B[erst]['pins'].values() if i['netz'] != start][0]
    kette = [erst]
    while n not in ('BATT_N', 'LOGIC_GND', 'CHOP_GND', 'CHOPPER_N'):
        kand = [(ohm(B[k['ref']]['wert']), k['ref']) for k in N[n]['knoten'] if k['ref'].startswith('R') and k['ref'] not in kette and not B[k['ref']]['dnp']]
        zu_masse = [(w, ref) for w, ref in kand if any(i['netz'] in ('BATT_N', 'LOGIC_GND', 'CHOP_GND', 'CHOPPER_N') for i in B[ref]['pins'].values())]
        wahl = min(zu_masse) if zu_masse else min(kand)
        r += wahl[0]
        kette.append(wahl[1])
        n = [i['netz'] for i in B[wahl[1]]['pins'].values() if i['netz'] != n][0]
    return r, kette


g = 0
for r, c in ent.items():
    if c['dnp']:
        continue
    w, k = weg_nach_masse('MOTION_BUS_P', r)
    g += 1 / w
    print('   %-24s %.1f kOhm' % (' + '.join(k), w / 1e3))
R = 1 / g
print('Ersatzwiderstand %.2f kOhm; mit R415 (4,7 kOhm) %.2f kOhm' % (R / 1e3, 1 / (g + 1 / 4700) / 1e3))

# 3) Zeiten bis 5 V, Energie
print('Kapazität                              E(42 V)   bis 5 V ohne Steuerung (nom / +20 %)   mit R415 (+20 %)   100 Ohm von Hand')
for t, c in (('nur Platine 2 x 470 µF', 940e-6), ('mit Fahrantrieben 2981 µF', 3921e-6), ('dazu Lift-Wandler 416 µF', 4337e-6), ('dazu Arme 12 x 220 µF (Annahme)', 6977e-6)):
    f = math.log(42 / 5)
    r2 = 1 / (g + 1 / 4700)
    print('   %-34s %5.2f J   %4.0f s / %4.0f s                          %4.0f s             %.1f s' % (t, 0.5 * c * 42 ** 2, R * c * f, 1.2 * R * c * f, 1.2 * r2 * c * f, 1.2 * 100 * c * f))
print('R415 an 42 V: %.2f W, an 46 V: %.2f W (2512, Nennlast 1 W)' % (42 ** 2 / 4700, 46 ** 2 / 4700))
print('Spannung nach 53 s (Zahl aus Annahme A08), C +20 %%: nur Platine %.1f V, mit Fahrantrieben und Lift %.1f V, mit Armen %.1f V' % tuple(42 * math.exp(-53 / (1.2 * R * c)) for c in (940e-6, 4337e-6, 6977e-6)))
print('Spannung nach 300 s, C +20 %%: mit Fahrantrieben und Lift %.2f V, mit Armen %.2f V' % tuple(42 * math.exp(-300 / (1.2 * R * c)) for c in (4337e-6, 6977e-6)))
