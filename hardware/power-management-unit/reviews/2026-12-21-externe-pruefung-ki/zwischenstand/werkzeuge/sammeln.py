#!/usr/bin/env python3
"""Führt Ergebnisse und Gegenprüfung zusammen → stand/alle_befunde.json. Ändert keine Texte."""
import json, glob, os
from collections import Counter
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
alle, offen, neu = [], [], []
stich = Counter()
halten_nicht = []
neuurteile = {}
for f in sorted(glob.glob(A + '/gegenpruefung/NEU*.json')):
    for x in json.load(open(f, encoding='utf-8'))['urteile']: neuurteile[x['befund']] = x
for f in sorted(glob.glob(A + '/ergebnisse/*.json')):
    k = os.path.basename(f)[:-5]
    d = json.load(open(f, encoding='utf-8'))
    g = None
    p = A + '/gegenpruefung/' + k + '.json'
    if os.path.exists(p):
        g = json.load(open(p, encoding='utf-8'))
    u = {x['befund']: x for x in g['urteile']} if g else {}
    for b in d['befunde']:
        x = dict(b); x['datei'] = k; x['gegen'] = u.get(b['id'])
        alle.append(x)
        if b['id'] not in u: offen.append(b['id'])
    if g:
        for s in g['stichproben']:
            stich[s['ergebnis']] += 1
            if s['ergebnis'] != 'haelt': halten_nicht.append((s['pruefpunkt'], s['ergebnis'], s['begruendung'][:220]))
        for b in g['neue_befunde']:
            x = dict(b); x['datei'] = k; x['gegen'] = neuurteile.get(b['id']); x['aus_gegenpruefung'] = True
            neu.append(x)
json.dump({'befunde': alle, 'neue': neu}, open(A + '/stand/alle_befunde.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('Befunde', len(alle), '| ohne Urteil', len(offen), offen)
print('Urteile', dict(Counter(x['gegen']['urteil'] for x in alle if x['gegen'])))
print('Schwere vorher', dict(Counter(x['schwere'] for x in alle if x['gegen'])), '-> nachher', dict(Counter(x['gegen']['schwere'] for x in alle if x['gegen'])))
print('Änderungen:', [(x['id'], x['schwere'] + '->' + x['gegen']['schwere']) for x in alle if x['gegen'] and x['gegen']['schwere'] != x['schwere']])
print('Neue', len(neu), dict(Counter(x['schwere'] for x in neu)))
for x in neu: print('  ', x['id'], x['schwere'], x['sicherheit'], x['titel'][:190])
print('Stichproben', dict(stich))
for h in halten_nicht: print('  ', h)
