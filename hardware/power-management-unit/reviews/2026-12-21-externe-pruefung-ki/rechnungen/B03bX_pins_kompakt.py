#!/usr/bin/env python3
"""Gegenprüfung B03b: kompakte Pinliste aus dem Datenmodell (nur lesen). Versorgungsnetze werden gekürzt."""
import json, sys
from pathlib import Path
A = Path(__file__).resolve().parent.parent
B = json.loads((A/'modell/bauteile.json').read_text()); N = json.loads((A/'modell/netze.json').read_text())
PWR = {'LOGIC_GND','V3V3','AON_3V3','V5V','BATT_N','MOTION_BUS_P','SYS_BUS_P','CHOP_GND'}
def zeile(ref):
    c = B[ref]; print('%s | %s | %s | %s | %s%s' % (ref, c['wert'], c['mpn'], c['footprint'], c['blatt'], ' | DNP' if c['dnp'] else ''))
    for p in sorted(c['pins'], key=lambda p:(len(p),p)):
        i = c['pins'][p]; n = i['netz']
        if n in PWR: t = '(%d Anschl.)' % len(N[n]['knoten'])
        else: t = ', '.join('%s.%s[%s]' % (k['ref'],k['pin'],B[k['ref']]['wert'][:16]) for k in N[n]['knoten'] if not (k['ref']==ref and k['pin']==p))
        print('   %-3s %-18s %-26s %s' % (p, i['name'][:18], n[:26], t))
for r in sys.argv[1:]: zeile(r)
