#!/usr/bin/env python3
"""Schreibt stand/bekannt.md neu: alle bisherigen Befunde mit Schwere nach der Gegenprüfung (sonst des Finders)."""
import json, glob, os
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def lade(f): return json.load(open(f, encoding='utf-8'))
urteil = {}
for f in sorted(glob.glob(A + '/gegenpruefung/*.json')):
    for x in lade(f)['urteile']: urteil[x['befund']] = x
zeilen = []
def zeile(b):
    u = urteil.get(b['id'])
    if u and u['urteil'] == 'widerlegt': s = 'widerlegt'
    else: s = u['schwere'] if u else b['schwere'] + '*'
    o = b['ort']
    ref = ', '.join((o.get('refdes') or [])[:7] + (o.get('netze') or [])[:4])
    zeilen.append('| %s | %s | %s | %s |' % (b['id'], s, b['titel'].replace('|', '/'), ref))
for f in sorted(glob.glob(A + '/ergebnisse/*.json')): [zeile(b) for b in lade(f)['befunde']]
for f in sorted(glob.glob(A + '/gegenpruefung/*.json')): [zeile(b) for b in lade(f)['neue_befunde']]
for f in sorted(glob.glob(A + '/zusatz/*.json')): [zeile(b) for b in lade(f)['befunde']]
kopf = '''# Bekannte Befunde (Zwischenstand; viele sind doppelt, sie werden erst später zusammengeführt)

Schwere nach der Gegenprüfung; mit * noch ohne Gegenprüfung. **Erst selbst suchen, dann hier abgleichen.** Einzelheiten: `A/ergebnisse/*.json`, `A/gegenpruefung/*.json`, `A/zusatz/*.json`.

| Kennung | Schwere | Titel | Bauteile / Netze |
|---|---|---|---|
'''
open(A + '/stand/bekannt.md', 'w', encoding='utf-8').write(kopf + '\n'.join(zeilen) + '\n')
print(len(zeilen), 'Befunde')
