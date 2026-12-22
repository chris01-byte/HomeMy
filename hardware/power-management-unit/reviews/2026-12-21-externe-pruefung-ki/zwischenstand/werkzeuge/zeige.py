#!/usr/bin/env python3
"""Nachschlagen im neutralen Datenmodell (../modell/*.json). Nur lesend, ohne Bewertung.

  zeige.py bauteil U2 [R59 ...]     Wert, Teilenummer, Blatt, jeder Pin mit Netz und den übrigen Anschlüssen am Netz
  zeige.py netz MOTION_TMR [...]    alle Anschlüsse am Netz mit Wert/Teilenummer (Platzhalter * erlaubt)
  zeige.py suche TPS2663            Bauteile und Netze, deren Name, Wert, Teilenummer oder Footprint den Text enthält
  zeige.py pads U2                  Pads mit Netz, Lage, Größe, Bohrung, Kupfer- und Pastenlagen
  zeige.py kupfer BATT_N [...]      Bahnen je Lage und Breite, Vias je Größe, Flächen je Lage
  zeige.py nachbarn J1 [radius_mm]  Bauteile im Umkreis (Abstand der Umrisse)
  zeige.py blatt 02_main            alle Bauteile eines Schaltplanblatts mit Wert und Teilenummer
"""
import fnmatch
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

M = Path(__file__).resolve().parent.parent / 'modell'
lade = lambda n: json.loads((M / n).read_text(encoding='utf-8'))
B = lade('bauteile.json')
N = lade('netze.json')


def nat(s):
    return (s.rstrip('0123456789'), int(''.join(c for c in s if c.isdigit()) or 0))


def kurz(ref):
    c = B[ref]
    return '%s (%s%s%s)' % (ref, c['wert'], ', ' + c['mpn'] if c['mpn'] and c['mpn'] != c['wert'] else '', ', UNBESTÜCKT' if c['dnp'] else '')


def bauteil(refs):
    for r in refs:
        c = B[r]
        print('%s  Wert=%s  MPN=%s  Footprint=%s  Blatt=%s%s' % (r, c['wert'], c['mpn'], c['footprint'], c['blatt'], '  UNBESTÜCKT' if c['dnp'] else ''))
        for pin in sorted(c['pins'], key=lambda p: (len(p), p)):
            i = c['pins'][pin]
            andere = [k for k in N[i['netz']]['knoten'] if not (k['ref'] == r and k['pin'] == pin)]
            text = ', '.join('%s.%s[%s]' % (k['ref'], k['pin'], B[k['ref']]['wert'][:14]) for k in sorted(andere, key=lambda k: nat(k['ref']))[:14])
            print('   %-4s %-16s %-34s -> %s%s' % (pin, i['name'][:16], i['netz'], text, ' … (%d weitere)' % (len(andere) - 14) if len(andere) > 14 else ''))


def netz(namen):
    for muster in namen:
        for n in sorted(x for x in N if fnmatch.fnmatch(x, muster)):
            print('%s  (Klasse %s, %d Anschlüsse)' % (n, N[n]['klasse'], len(N[n]['knoten'])))
            for k in sorted(N[n]['knoten'], key=lambda k: nat(k['ref'])):
                print('   %-8s %-16s %-14s %s' % (k['ref'] + '.' + k['pin'], k['name'][:16], k['typ'], kurz(k['ref'])))


def suche(texte):
    for t in texte:
        t = t.lower()
        for r in sorted(B, key=nat):
            c = B[r]
            if any(t in str(x).lower() for x in (r, c['wert'], c['mpn'], c['footprint'], c['blatt'])):
                print('Bauteil', kurz(r), c['footprint'], c['blatt'])
        for n in sorted(N):
            if t in n.lower():
                print('Netz   ', n, len(N[n]['knoten']))


def pads(refs):
    P = lade('platine_bauteile.json')
    for r in refs:
        f = P[r]
        print('%s  %s  Lage (%.3f | %.3f)  Drehung %s  Seite %s  Umriss %s (%s)' % (r, f['footprint'], f['x'], f['y'], f['drehung'], f['seite'], f['umriss'], f['umriss_aus']))
        for p in f['pads']:
            print('   Pad %-4s %-30s (%8.3f | %8.3f)  %6.3f×%6.3f  %-12s Bohrung %-14s %s %s' % (p['nr'] or '-', p['netz'], p['x'], p['y'], p['dx'], p['dy'], p['form'], p['bohrung'], '/'.join(p['kupfer']), '/'.join(p['technisch'])))


def kupfer(namen):
    T, V, Z = lade('platine_bahnen.json'), lade('platine_vias.json'), lade('platine_zonen.json')
    for n in namen:
        print(n)
        s = defaultdict(lambda: [0, 0.0])
        for t in T:
            if t['netz'] == n:
                s[(t['lage'], t['breite'])][0] += 1
                s[(t['lage'], t['breite'])][1] += t['laenge']
        for k in sorted(s):
            print('   Bahn %-7s %6.3f mm  %4d Stücke  %8.1f mm' % (k[0], k[1], s[k][0], s[k][1]))
        v = defaultdict(int)
        for x in V:
            if x['netz'] == n:
                v[(x['durchmesser'], x['bohrung'])] += 1
        for k in sorted(v):
            print('   Via  %.2f/%.2f mm  %d' % (k[0], k[1], v[k]))
        for z in Z:
            if z['netz'] == n:
                print('   Fläche %-7s %9.1f mm²  Umriss %s  Priorität %s  Name %s' % (z['lage'], z['fuellung_mm2'], z['umriss'], z['prioritaet'], z['name']))


def nachbarn(args):
    P = lade('platine_bauteile.json')
    r = args[0]
    radius = float(args[1]) if len(args) > 1 else 10.0
    a = P[r]['umriss']
    treffer = []
    for o, f in P.items():
        if o == r:
            continue
        b = f['umriss']
        d = math.hypot(max(b[0] - a[2], a[0] - b[2], 0), max(b[1] - a[3], a[1] - b[3], 0))
        if d <= radius:
            treffer.append((round(d, 2), o, f['wert'], f['x'], f['y'], f['seite']))
    for t in sorted(treffer):
        print('   %5.2f mm  %-6s %-26s (%.1f | %.1f) %s' % t)


def blatt(muster):
    for r in sorted(B, key=nat):
        if any(m.lower() in B[r]['blatt'].lower() for m in muster):
            print('%-30s %s' % (B[r]['blatt'], kurz(r)))


F = {'bauteil': bauteil, 'netz': netz, 'suche': suche, 'pads': pads, 'kupfer': kupfer, 'nachbarn': nachbarn, 'blatt': blatt}
if len(sys.argv) < 3 or sys.argv[1] not in F:
    sys.exit(__doc__)
try:
    F[sys.argv[1]](sys.argv[2:])
except KeyError as e:
    sys.exit('nicht gefunden: %s' % e)
