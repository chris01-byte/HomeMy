#!/usr/bin/python3.12
"""W17 Schritt 12: Jedes der 370 Bahnstücke und 88 Vias der drei Ausnahmegruppen einzeln: Welche Anschlüsse verlieren die Verbindung zum Hauptkupfer ihres
Netzes, wenn genau dieses Stück fehlt? Welche davon sind Leistungs- oder Schutzanschlüsse, welche Masseanschlüsse, welche nur Fühler- oder Steuerleitungen?
Ausgabe: W17_gruppen.csv (458 Zeilen) und Zusammenfassung."""
import csv, json, pickle, sys
from collections import Counter, defaultdict
sys.path.insert(0, 'A/rechnungen')
import W17_verbund as V
A = 'A/'
EL = V.EL; P = pickle.load(open('SCRATCH/W17/nb.pkl', 'rb')); NB, NETZ = P['NB'], P['netz']
BT = json.load(open(A + 'modell/bauteile.json')); LN = V.LN
# Leistungs- und Schutzanschlüsse nach Funktion (Strom des Zweigs oder Klemm-, Stoß- und Entladestrom fließt durch den Anschluss)
KRAFT = {'U3.1', 'U3.2', 'U3.17', 'U3.18', 'U4.1', 'U4.2', 'U4.17', 'U4.18', 'U30.8', 'U30.5', 'U30.1', 'U4.25', 'U3.25'}
SCHUTZ = lambda r, p: r[0] == 'D' and r[1:].isdigit() and r != 'D416'
KERAM = {'C21', 'C22', 'C26', 'C27', 'C300', 'C1', 'C2', 'C8', 'C9', 'C29'}
def klasse(p):
    r, q = p.split('.')
    if SCHUTZ(r, q): return 'Schutzdiode'
    if p in KRAFT or r[0] == 'J' or r.startswith('RSH') or r.startswith('NT') or (r[0] == 'Q' and BT[r]['mpn'].startswith(('PSMN', 'IPT'))): return 'Leistung'
    n = BT[r]['pins'].get(q, {}).get('netz', '')
    if r in KERAM: return 'Stützkondensator'
    if n == 'BATT_N': return 'Masseanschluss'
    if r.startswith('TP'): return 'Prüfpunkt'
    return 'Steuer/Fühler'
Z = []
for n, ids in sorted(NETZ.items()):
    g = [i for i in ids if EL[i]['gruppe']]
    if not g: continue
    nb = NB[n]
    alle = V.gruppen(ids, nb, set(g)); h = V.haupt(alle, n); hs = set(h)
    lose = {i for i in ids if i not in hs and i not in set(g)}
    for i in g:
        gr = V.gruppen(ids, nb, {i}); hh = set(V.haupt(gr, n)); e = EL[i]
        ab = sorted({'%s.%s' % (EL[j]['ref'], EL[j]['nr']) for j in ids if j != i and j not in hh and EL[j]['art'] == 'pad'})
        insel = round(sum(EL[j]['flaeche'] for j in ids if j != i and j not in hh and EL[j]['art'] == 'fuell'), 1)
        kl = Counter(klasse(p) for p in ab)
        Z.append(dict(gruppe=e['gruppe'], netz=n, art=e['art'], lage='/'.join(LN[l] for l in sorted(e['lag'])), breite_bohrung=e.get('w', e.get('boh')), laenge=round(((e['a'][0] - e['e'][0]) ** 2 + (e['a'][1] - e['e'][1]) ** 2) ** .5, 2) if e['art'] == 'bahn' else '',
                 x=round(e['pos'][0], 2), y=round(e['pos'][1], 2), allein='ja' if ab or insel else 'nein', anschluesse=' '.join(ab), klassen=', '.join('%s %d' % k for k in kl.most_common()), insel_mm2=insel or '',
                 urteil=('unzulässig: einziger Weg einer Schutzdiode' if kl['Schutzdiode'] and any(BT[p.split('.')[0]]['mpn'] not in ('BAT46WS-E3-08',) for p in ab if klasse(p) == 'Schutzdiode') and 'D2.2' in ab
                         else 'unzulässig nach der eigenen Regel: Masseverbindung' if n == 'BATT_N' and ab else 'Masseverbindung, Teil eines Mehrfachwegs oder Rest' if n == 'BATT_N'
                         else 'vertretbar: kurzer Kraftanschluss' if kl['Leistung'] else 'vertretbar: Fühler, Steuerung, Stützkondensator' if ab else 'Mehrfachweg oder Rest')))
with open(A + 'rechnungen/W17_gruppen.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, Z[0].keys(), delimiter=';'); w.writeheader(); w.writerows(Z)
print(len(Z), 'Mitglieder:', dict(Counter((z['gruppe'], z['art']) for z in Z)))
print('nach Netz:', dict(Counter(z['netz'] for z in Z)))
print('allein tragend für mindestens einen Anschluss oder eine Insel:', sum(z['allein'] == 'ja' for z in Z), dict(Counter((z['netz']) for z in Z if z['allein'] == 'ja')))
print('Urteil:', dict(Counter(z['urteil'] for z in Z)))
for k in ('Schutzdiode', 'Leistung', 'Stützkondensator'):
    print('\n%s nur über dieses Stück:' % k)
    for z in Z:
        s = [p for p in z['anschluesse'].split() if klasse(p) == k]
        if s: print('  %-15s %-5s %-6s b/d %.2f L %s (%.1f|%.1f) %s' % (z['netz'], z['art'], z['lage'], z['breite_bohrung'], z['laenge'], z['x'], z['y'], ' '.join(s)))
