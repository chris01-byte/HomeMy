#!/usr/bin/env python3
"""B02: Leistungspfade und Umgehungen aus der Netzliste (modell/netze.json, modell/bauteile.json).

Graph: Knoten = Netze, Kanten = leitende Verbindungen durch Bauteile.
  NT   0 Ohm                R    Widerstandswert (unbestückt = entfällt)
  RSH  0,5 mOhm FORCE-FORCE, SENSE = Kelvin-Abgriff am zugehörigen FORCE-Pad
  FET  Kanal D-S (nur wenn als EIN angenommen), Körperdiode S->D (N-Kanal)
  D    Anode->Kathode (TVS-Dioden: nur Durchbruch, hier als offen gezählt und getrennt gelistet)
  BJT  hier nicht als Leistungspfad möglich, B-E/B-C-Dioden enthalten
  IC   innere Verbindung nur, wo das Datenblatt sie nennt (U3/U4 IN->OUT, U12 IN->OUT, U15 IN->OUT, U30 IN->OUT, U401)
  C    kein Gleichstrompfad, getrennt gelistet
Ausgabe: Teil 1 Sollpfad, Teil 2 alle Wege um den Hauptschalter bei gesperrten FETs, Teil 3 Motion-Gate ebenso,
Teil 4 Abzweige je Schiene, Teil 5 alle Bauteile zwischen zwei Massen.
"""
import heapq
import json
import re
from collections import defaultdict
from pathlib import Path

M = Path(__file__).resolve().parent.parent / 'modell'
B = json.loads((M / 'bauteile.json').read_text(encoding='utf-8'))
N = json.loads((M / 'netze.json').read_text(encoding='utf-8'))
nat = lambda s: (re.match(r'[A-Z]+', s).group(), int(re.search(r'\d+', s).group()))


def ohm(w):
    """'226K 0.1% 25ppm/K' -> 226e3, '14K7' -> 14,7e3, '49R9' -> 49,9, '1.00M' -> 1e6, '4.99k' -> 4990"""
    t = w.split()[0].replace('1%', '')
    m = re.fullmatch(r'(\d+)([RKkM])(\d+)', t)
    f = {'R': 1, 'K': 1e3, 'k': 1e3, 'M': 1e6}
    if m:
        return float(m.group(1) + '.' + m.group(3)) * f[m.group(2)]
    m = re.fullmatch(r'([\d.]+)([RKkM]?)', t)
    if m:
        return float(m.group(1)) * f.get(m.group(2) or 'R', 1)
    raise ValueError(w)


pin = lambda r, p: B[r]['pins'][p]['netz']
kanten = defaultdict(list)      # netz -> [(nachbarnetz, art, ref, wert)]
offen, kap = [], []


def beid(a, b, art, ref, wert):
    kanten[a].append((b, art, ref, wert))
    kanten[b].append((a, art, ref, wert))


for r in sorted(B, key=nat):
    c, p = B[r], B[r]['pins']
    t = nat(r)[0]
    if c['dnp']:
        offen.append(r)
        continue
    if t == 'NT':
        beid(pin(r, '1'), pin(r, '2'), 'NT', r, 0.0)
    elif t == 'R':
        beid(pin(r, '1'), pin(r, '2'), 'R', r, ohm(c['wert']))
    elif t == 'TH':
        beid(pin(r, '1'), pin(r, '2'), 'R', r, 10e3)
    elif t == 'RSH':
        beid(pin(r, '1'), pin(r, '4'), 'RSH', r, 0.5e-3)
        beid(pin(r, '1'), pin(r, '2'), 'KELVIN', r, 0.0)
        beid(pin(r, '4'), pin(r, '3'), 'KELVIN', r, 0.0)
    elif t == 'C':
        kap.append((r, pin(r, '1'), pin(r, '2'), c['wert']))
    elif t == 'D':
        namen = {v['name'].split('_')[0]: v['netz'] for v in p.values()}
        if 'TVS' in namen or 'TVS' in c['wert'] or c['wert'].startswith(('43V', 'SMCJ', 'TPD', 'ESD')):
            offen.append((r, c['wert'], [v['netz'] for v in p.values()]))
            if 'K' in namen:                       # unidirektionale TVS leitet in Flussrichtung
                kanten[namen['A']].append((namen['K'], 'DIODE', r, 0.6))
        elif r == 'D416':                           # BAT54S: A1->(K1A2)->K2
            kanten[pin(r, '1')].append((pin(r, '3'), 'DIODE', r, 0.3))
            kanten[pin(r, '3')].append((pin(r, '2'), 'DIODE', r, 0.3))
        else:
            kanten[namen['A']].append((namen['K'], 'DIODE', r, 0.6))
    elif t == 'Q':
        namen = defaultdict(set)
        for v in p.values():
            namen[v['name'].split('_')[0]].add(v['netz'])
        if 'B' in namen:                            # NPN
            b, e, k = (next(iter(namen[x])) for x in 'BEC')
            kanten[b].append((e, 'DIODE', r, 0.6))
            kanten[b].append((k, 'DIODE', r, 0.6))
            kanten[k].append((e, 'BJT', r, 0.2))
        else:
            d, s = next(iter(namen['D'])), next(iter(namen['S']))
            if 'BSS84' in c['mpn']:                 # P-Kanal: Körperdiode D->S
                kanten[d].append((s, 'KDIODE', r, 0.8))
            else:
                kanten[s].append((d, 'KDIODE', r, 0.8))
            beid(d, s, 'KANAL', r, 1e-3)
    elif t == 'U':
        for a, e in {'U3': ('1', '17'), 'U4': ('1', '17'), 'U12': ('3', '2'), 'U15': ('1', '5'), 'U30': ('8', '1'), 'U401': ('5', '1')}.get(r, None) and [{'U3': ('1', '17'), 'U4': ('1', '17'), 'U12': ('3', '2'), 'U15': ('1', '5'), 'U30': ('8', '1'), 'U401': ('5', '1')}[r]] or []:
            kanten[pin(r, a)].append((pin(r, e), 'IC', r, 0.0))


def weg(start, ziel, sperr_ref=(), sperr_art=(), max_ohm=1e9, sperr_netz=()):
    """kürzester Weg nach Widerstand; Dioden zählen 1 Ohm (nur Reihenfolge)"""
    q, best = [(0.0, start, [])], {}
    while q:
        w, n, pf = heapq.heappop(q)
        if n in best:
            continue
        best[n] = (w, pf)
        if n == ziel:
            return w, pf
        for m, art, ref, wert in kanten[n]:
            if ref in sperr_ref or art in sperr_art or m in best or m in sperr_netz:
                continue
            z = wert if art in ('R', 'NT', 'RSH', 'KELVIN', 'KANAL') else 1.0
            if w + z <= max_ohm:
                heapq.heappush(q, (w + z, m, pf + [(n, art, ref, wert, m)]))
    return None


def zeig(pf):
    return ' '.join('%s =[%s %s%s]=>' % (a, art, ref, ' %g Ohm' % w if art == 'R' else '') for a, art, ref, w, b in pf) + ' ' + pf[-1][4]


print('=== 1 Sollpfad (alle Leistungs-FETs leitend, parallele FETs zusammengefasst) ===')
LEIST = ['BATT_FUSED_P', 'BATT_SENSED_P', 'MAIN_COMMON', 'SYS_BUS_P', 'MOTION_SENSED_P', 'MOTION_COMMON', 'MOTION_BUS_P']
for a, b in zip(LEIST, LEIST[1:]):
    v = [(art, ref) for m, art, ref, w in kanten[a] if m == b and art in ('KANAL', 'RSH', 'NT')]
    print('  %-16s -> %-16s über %s' % (a, b, ', '.join('%s(%s)' % (r, x) for x, r in v)))
print('  J1:', sorted({pin('J1', p) for p in B['J1']['pins']}), ' J2:', sorted({pin('J2', p) for p in B['J2']['pins']}))
print('  Sicherungen in der Netzliste (Referenz F*):', [r for r in B if nat(r)[0] == 'F'] or 'keine')

HAUPT = ['Q%d' % i for i in range(1, 7)]
MOT = ['Q%d' % i for i in range(7, 11)]
MASSEN = ['BATT_N', 'LOGIC_GND', 'CHOP_GND', 'CHOPPER_N', 'ARM_L_N', 'ARM_R_N', 'DRIVE_N', 'LIFT_N', 'PC_N', 'LOGIC_BUCK_N', 'LOGIC_5V_N', 'CAN_GND', 'CHASSIS']


def alle_ziele(start, sperr_ref, sperr_netz):
    """alle erreichbaren Netze mit kleinstem Gleichstromwiderstand, ohne über Massen zu gehen"""
    q, best = [(0.0, start, [])], {}
    while q:
        w, n, pf = heapq.heappop(q)
        if n in best:
            continue
        best[n] = (w, pf)
        if n in sperr_netz:
            continue
        for m, art, ref, wert in kanten[n]:
            if ref in sperr_ref or m in best or art == 'KANAL':
                continue
            z = wert if art in ('R', 'NT', 'RSH', 'KELVIN') else 1.0
            heapq.heappush(q, (w + z, m, pf + [(n, art, ref, wert, m)]))
    return best


print('\n=== 2 Wege von der Akkuseite bei gesperrten Kanälen (Körperdioden leiten in Flussrichtung), ohne Weg über eine Masse ===')
for s in ('BATT_FUSED_P',):
    e = alle_ziele(s, (), MASSEN)
    for n, (w, pf) in sorted(e.items(), key=lambda x: x[1][0]):
        if n in MASSEN or not pf:
            continue
        print('  %-24s %12.4g Ohm  %s' % (n, w, zeig(pf)))
    for z in ('MAIN_COMMON', 'SYS_BUS_P', 'MOTION_SENSED_P', 'MOTION_COMMON', 'MOTION_BUS_P', 'V5V', 'V3V3', 'PC_BUCK_IN_P', 'LOGIC_BUCK_IN_P'):
        print('  Ziel %-16s %s' % (z, 'ERREICHBAR: ' + zeig(e[z][1]) if z in e else 'nicht erreichbar über R, D, NT, RSH, Körperdioden, IC-Durchgänge'))

print('\n=== 3 Wege vom Systembus bei gesperrtem Motion-Gate und gesperrtem Hauptschalter ===')
e = alle_ziele('SYS_BUS_P', (), MASSEN)
for z in ('BATT_SENSED_P', 'MAIN_COMMON', 'MOTION_COMMON', 'MOTION_BUS_P'):
    print('  Ziel %-16s %s' % (z, 'ERREICHBAR: ' + zeig(e[z][1]) if z in e else 'nicht erreichbar'))
print('--- vom Motion-Bus rückwärts')
e = alle_ziele('MOTION_BUS_P', (), MASSEN)
for z in ('MOTION_COMMON', 'MOTION_SENSED_P', 'SYS_BUS_P', 'MAIN_COMMON', 'BATT_SENSED_P'):
    print('  Ziel %-16s %s' % (z, 'ERREICHBAR: ' + zeig(e[z][1]) if z in e else 'nicht erreichbar'))
print('--- vom Systembus rückwärts zum Akku')
e = alle_ziele('SYS_BUS_P', (), MASSEN)
print('  Ziel BATT_SENSED_P ', 'ERREICHBAR' if 'BATT_SENSED_P' in e else 'nicht erreichbar')

print('\n=== 4 Alle Anschlüsse je Schiene (parallele Pins zusammengefasst) ===')
for n in ('BATT_FUSED_P', 'BATT_SENSED_P', 'MAIN_KELVIN_P', 'MAIN_KELVIN_N', 'MAIN_COMMON', 'SYS_BUS_P', 'MOTION_KELVIN_P', 'MOTION_KELVIN_N', 'MOTION_SENSED_P', 'MOTION_COMMON', 'MOTION_BUS_P', 'PC_BUCK_IN_P', 'LOGIC_BUCK_IN_P', 'V5V', 'V3V3', 'AON_3V3', 'CHOP_10V'):
    g = defaultdict(list)
    for k in N[n]['knoten']:
        g[k['ref']].append(k['pin'])
    print(' ', n)
    for r in sorted(g, key=nat):
        c = B[r]
        rest = sorted({v['netz'] for v in c['pins'].values()} - {n}) if len(c['pins']) <= 13 else []
        rest = [x for x in rest if not x.startswith('unconnected')]
        print('      %-6s Pin %-22s %-42s %s%s' % (r, ','.join(sorted(g[r], key=lambda x: (len(x), x))), c['wert'][:42], '-> ' + ', '.join(rest) if rest else '', '  UNBESTÜCKT' if c['dnp'] else ''))

print('\n=== 5 Bauteile, die zwei oder mehr Massenetze berühren ===')
for r in sorted(B, key=nat):
    m = sorted({v['netz'] for v in B[r]['pins'].values()} & set(MASSEN))
    if len(m) > 1:
        print('  %-6s %-46s %s%s' % (r, B[r]['wert'][:46], ' / '.join(m), '  UNBESTÜCKT' if B[r]['dnp'] else ''))
print('\n=== 6 Bausteine und ihre Bezugsmasse; Signale, die zwischen Bezugsmassen wechseln ===')
bezug = {}
for r in sorted((r for r in B if nat(r)[0] == 'U'), key=nat):
    m = sorted({v['netz'] for k, v in B[r]['pins'].items() if v['netz'] in MASSEN})
    bezug[r] = m
gruppen = defaultdict(list)
for r, m in bezug.items():
    gruppen['/'.join(m) or 'keine'].append(r)
for g, l in gruppen.items():
    print('  Bezug %-24s %s' % (g, ' '.join(l)))
einfach = lambda n: n not in MASSEN and not n.startswith('unconnected')
masse_netz = defaultdict(lambda: defaultdict(set))
for r, c in B.items():
    if c['dnp']:
        continue
    ms = {v['netz'] for v in c['pins'].values()} & set(MASSEN)
    for v in c['pins'].values():
        if einfach(v['netz']):
            for m in ms:
                masse_netz[v['netz']][m].add(r)
for n in sorted(masse_netz):
    if len(masse_netz[n]) > 1 and n not in LEIST:
        print('  Netz %-26s %s' % (n, ' | '.join('%s: %s' % (m, ' '.join(sorted(s, key=nat))) for m, s in sorted(masse_netz[n].items()))))
print('\n=== 7 Kondensatoren zwischen verschiedenen Domänen (Wechselstrompfade) ===')
for r, a, b, w in kap:
    s = {a, b}
    if (s & set(MASSEN) and s & {'MOTION_GATE_RC'}) or len(s & set(MASSEN)) == 2:
        print('  %-6s %-24s %s -- %s' % (r, w, a, b))
print('\nUnbestückt:', [x for x in offen if isinstance(x, str)])
