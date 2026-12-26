#!/usr/bin/env python3
"""ZU7: eigene Kontrolle zu W14-03: unbestueckte Plaetze, Anschluesse an MAIN_HGATE, naechste Loetflaechen fuer einen nachgeruesteten
Kondensator HGATE-GND und fuer einen Vorladezweig BATT_SENSED_P/BATT_FUSED_P - SYS_BUS_P; Wirkung von CdVdT."""
import json, math
from pathlib import Path
M = Path(__file__).resolve().parent.parent / 'modell'
B = json.loads((M/'bauteile.json').read_text()); P = json.loads((M/'platine_bauteile.json').read_text()); N = json.loads((M/'netze.json').read_text())
print('unbestueckt:', sorted(r for r in B if B[r]['dnp']))
print('MAIN_HGATE:', [k['ref']+'.'+k['pin'] for k in N['MAIN_HGATE']['knoten']])
def pads(netz): return [(r, p) for r, f in P.items() for p in f['pads'] if p['netz'] == netz and any('Cu' in x for x in p['kupfer'])]
def spalt(a, b):  # lichter Abstand der umschreibenden Rechtecke
    return math.hypot(max(abs(a['x']-b['x'])-(a['dx']+b['dx'])/2, 0), max(abs(a['y']-b['y'])-(a['dy']+b['dy'])/2, 0))
def nahe(n1, n2, k=6):
    e = sorted((round(spalt(a, b), 2), ra+'.'+str(a['nr']), rb+'.'+str(b['nr']), (round(a['x'], 1), round(a['y'], 1)), (round(b['x'], 1), round(b['y'], 1))) for ra, a in pads(n1) for rb, b in pads(n2))
    print(n1, '-', n2); [print('   %5.2f mm  %-7s %-7s %s %s' % x) for x in e[:k]]
nahe('MAIN_HGATE', 'BATT_N'); nahe('BATT_SENSED_P', 'SYS_BUS_P'); nahe('BATT_FUSED_P', 'SYS_BUS_P')
print('gut loetbare Flaechen an SYS_BUS_P:', [(r+'.'+str(p['nr']), round(p['x'],1), round(p['y'],1), round(p['dx'],1), round(p['dy'],1)) for r, p in pads('SYS_BUS_P') if r in ('TP6','D2','D404','C408','C409','C410')])
print('gut loetbare Flaechen an BATT_SENSED_P:', [(r+'.'+str(p['nr']), round(p['x'],1), round(p['y'],1), round(p['dx'],1), round(p['dy'],1)) for r, p in pads('BATT_SENSED_P') if r in ('TP2','C1','R200','R25','R27')])
# Rampe: U1 liefert 39/55/75 uA; Last am Systembus 14,3 uF (Nennwert)
for c in (0, 10e-9, 22e-9, 47e-9, 100e-9):
    crss = 3*123e-12
    s = 55e-6/(crss+c); k = 55e-6/(3*24e-9+c)
    print('CdVdT %3.0f nF: Rampe %6.1f V/ms, Einschaltstrom in 14,3 uF %6.2f A, 42 V nach %6.2f ms; Start in Kurzschluss: VGS steigt mit %.2f V/ms (%.0f %% laenger im Linearbetrieb)'
          % (c*1e9, s/1e3, 14.3e-6*s, 42/s*1e3, k/1e3, 100*((3*24e-9+c)/(3*24e-9)-1)))
