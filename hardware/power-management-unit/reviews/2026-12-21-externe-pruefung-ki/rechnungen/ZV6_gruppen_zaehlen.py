#!/usr/bin/env python3
"""ZV6 zu W17-01: Mitglieder der drei Ausnahmegruppen nach Netz, Art, Breite und Lage. Nur aus der Platinendatei."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
import ZV6_pcb as z
m = z.lade()
b = {x['uuid']: x for x in m['bahnen']}
v = {x['uuid']: x for x in m['vias']}
ges = Counter()
for g, d in m['gruppen'].items():
    print('==', g, len(d['mitglieder']), 'Mitglieder, davon eindeutig', len(set(d['mitglieder'])))
    fehlt = [u for u in d['mitglieder'] if u not in b and u not in v]
    print('   nicht Bahn/Via:', len(fehlt))
    nb = Counter(b[u]['netz'] for u in d['mitglieder'] if u in b)
    nv = Counter(v[u]['netz'] for u in d['mitglieder'] if u in v)
    print('   Bahnen je Netz', dict(nb), 'Summe', sum(nb.values()))
    print('   Vias je Netz  ', dict(nv), 'Summe', sum(nv.values()))
    print('   Breiten       ', dict(Counter(b[u]['breite'] for u in d['mitglieder'] if u in b)))
    print('   Lagen         ', dict(Counter(b[u]['lage'] for u in d['mitglieder'] if u in b)))
    print('   Via-Maße      ', dict(Counter((v[u]['d'], v[u]['bohr']) for u in d['mitglieder'] if u in v)))
    for u in d['mitglieder']:
        ges[(b.get(u) or v.get(u))['netz']] += 1
print('gesamt', sum(ges.values()), dict(ges))
