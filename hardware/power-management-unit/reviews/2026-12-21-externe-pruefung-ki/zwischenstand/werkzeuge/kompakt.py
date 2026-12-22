#!/usr/bin/env python3
"""Sparsame Endredaktion: Skriptarbeit statt Schreibarbeit. Ändert keine fachlichen Aussagen.

kompakt.py liste                 alle Feldthemen als kurze Liste -> stand/themen_kompakt.md
kompakt.py zusammen              stand/zusammenlegungen.json anwenden -> stand/themen.json, stand/th_nummern.json, stand/verteilung.json
kompakt.py rohfassung            je Paket Vorlage für die Politur -> stand/roh/<P>.json
kompakt.py uebernehmen [Paket …]  Politur (stand/politur/<P>.json) + Vorlage -> endfassung/<P>.json
kompakt.py pruefpunkte           Texte der 132 Prüfpunkte mit Themen verbinden -> stand/pruefpunkte.json
kompakt.py bewertungsliste       kurze Liste für die Bewerter -> stand/bewertungsliste.md
"""
import glob
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
A = Path(__file__).resolve().parent.parent
GRADE = 'KHMNI'
lade = lambda p: json.loads(Path(p).read_text(encoding='utf-8'))


def schreibe(p, d):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(d if isinstance(d, str) else json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')


def felder():
    out = {}
    for f in sorted(glob.glob(str(A / 'stand/themen_*.json'))):
        d = lade(f)
        if 'feld' in d:
            out[d['feld']] = d
    return out


def stand():
    e = {}
    for f in sorted(glob.glob(str(A / 'stand/einwaende_*.json'))):
        for x in lade(f)['eintraege']:
            e[x['id']] = x
    return e


def eintr():
    return {x['id']: x for x in lade(A / 'stand/eintraege.json')}


def grad(m, st, en):
    g = []
    for i in m:
        s = (st.get(i) or {}).get('schwere_vorschlag')
        if not s:
            x = en[i]
            s = x['urteile'][-1]['schwere'] if x['urteile'] else x['schwere']
        if (st.get(i) or {}).get('stand') != 'hinfällig':
            g.append(s)
    return min(g or ['I'], key=GRADE.index)


def liste():
    F, st, en = felder(), stand(), eintr()
    z = ['# Themen aller Felder, kurz', '']
    da = set()
    for k, d in F.items():
        z += ['', '## Feld %s (%d Themen)' % (k, len(d['themen']))]
        for t in d['themen']:
            da |= set(t['mitglieder'])
            z.append('- %s [%s, %s] %s | Mitglieder: %s%s' % (t['id'], t['bereich'], grad(t['mitglieder'], st, en), t['titel'], ', '.join(t['mitglieder']),
                                                             ' | verwandt: ' + ', '.join(t.get('verwandt') or []) if t.get('verwandt') else ''))
        da |= {v['id'] for v in d.get('verworfen', [])}
        z.append('  Querverweise dieses Feldes:')
        for q in d.get('querverweise', []):
            z.append('  - %s -> %s (%s)' % (q['eintrag'], q['gehoert_auch_zu'][:170], q['grund'][:170]))
    fehl = sorted(set(en) - da)
    z += ['', '## Nachzügler ohne Feld (jeder Eintrag muss einem Thema zugeordnet oder ein eigenes Thema werden)']
    for i in fehl:
        x = en[i]; u = x['urteile'][-1] if x['urteile'] else {}
        z.append('- %s [%s, %s, %s] %s' % (i, x['bereich'], u.get('schwere') or x['schwere'], u.get('urteil', 'ohne Urteil'), x['titel']))
    schreibe(A / 'stand/themen_kompakt.md', '\n'.join(z) + '\n')
    print(sum(len(d['themen']) for d in F.values()), 'Themen,', len(fehl), 'Nachzügler,', len('\n'.join(z)), 'Zeichen')


def zusammen():
    F, st, en = felder(), stand(), eintr()
    T = {}
    for k, d in F.items():
        for t in d['themen']:
            T[t['id']] = dict(t, feld=k, zusatz=[], alte=[t['id']])
    verworfen = [v for d in F.values() for v in d.get('verworfen', [])]
    z = lade(A / 'stand/zusammenlegungen.json')
    f = []
    for x in z.get('verschieben', []):
        if x['von'] in T and x['eintrag'] in T[x['von']]['mitglieder'] and x['nach'] in T:
            T[x['von']]['mitglieder'].remove(x['eintrag']); T[x['nach']]['mitglieder'].append(x['eintrag'])
        else:
            f.append('verschieben unmöglich: %s' % x)
    for x in z.get('zusammen', []):
        if x['in'] not in T:
            f.append('Ziel fehlt: %s' % x['in']); continue
        for q in x['dazu']:
            if q not in T:
                f.append('Quelle fehlt: %s' % q); continue
            o = T.pop(q)
            n = T[x['in']]
            n['mitglieder'] += [m for m in o['mitglieder'] if m not in n['mitglieder']]
            n['verwandt'] = list(dict.fromkeys((n.get('verwandt') or []) + (o.get('verwandt') or [])))
            n['alte'] += o['alte']
            n['zusatz'].append({'aus': q, 'titel': o['titel'], 'kern': o['kern']})
        if x.get('titel'):
            T[x['in']]['titel'] = x['titel']
        if x.get('ergaenzen'):
            T[x['in']]['zusatz'].append({'aus': 'Zusammenführung', 'titel': '', 'kern': x['ergaenzen']})
    for x in z.get('nachzuegler', []):
        i = x['eintrag']
        if x.get('nach'):
            T[x['nach']]['mitglieder'].append(i)
            T[x['nach']]['zusatz'].append({'aus': i, 'titel': en[i]['titel'], 'kern': x.get('ergaenzen') or en[i]['beschreibung']})
        else:
            u = en[i]['urteile'][-1] if en[i]['urteile'] else {}
            kid = 'Z-' + i
            T[kid] = {'id': kid, 'titel': en[i]['titel'], 'bereich': en[i]['bereich'], 'mitglieder': [i], 'leit': i, 'verwandt': [], 'offen': en[i].get('klaerung', ''), 'feld': 'Z', 'zusatz': [], 'alte': [kid],
                      'kern': 'Ursache: %s Wirkung: %s Abhilfe: %s Eintritt: siehe Text.' % (en[i]['beschreibung'], en[i].get('auswirkung', ''), en[i]['empfehlung']) + ((' Berichtigung der Gegenprüfung: ' + u['berichtigung']) if u.get('berichtigung') else '')}
    verworfen += z.get('verworfen', [])
    for t in T.values():
        t['schwere_vorschlag'] = grad(t['mitglieder'], st, en)
    folge = sorted(T.values(), key=lambda t: (t['bereich'], GRADE.index(t['schwere_vorschlag']), t['id']))
    nr = {}
    for n, t in enumerate(folge, 1):
        for a in t['alte']:
            nr[a] = 'TH%03d' % n
        for m in t['mitglieder']:
            nr[m] = 'TH%03d' % n
    out = []
    for n, t in enumerate(folge, 1):
        out.append({'id': 'TH%03d' % n, 'titel': t['titel'], 'bereich': t['bereich'], 'mitglieder': t['mitglieder'], 'leit': t.get('leit') or t['mitglieder'][0], 'kern': t['kern'], 'offen': t.get('offen', ''),
                    'zusatz': t['zusatz'], 'verwandt': sorted({nr[v] for v in (t.get('verwandt') or []) if v in nr} - {'TH%03d' % n}), 'schwere_vorschlag': t['schwere_vorschlag'], 'feld': t['feld'], 'alte': t['alte']})
    schreibe(A / 'stand/themen.json', {'themen': out, 'verworfen': verworfen})
    schreibe(A / 'stand/th_nummern.json', nr)
    # Pakete: nach Feld, höchstens 26 Themen
    v, p = {}, []
    for t in sorted(out, key=lambda t: (t['feld'], t['id'])):
        if p and (len(p) >= 26 or (len(p) >= 18 and p[-1]['feld'] != t['feld'])):
            v['E%02d' % (len(v) + 1)] = [x['id'] for x in p]; p = []
        p.append(t)
    if p:
        v['E%02d' % (len(v) + 1)] = [x['id'] for x in p]
    schreibe(A / 'stand/verteilung.json', v)
    print(len(out), 'Themen', Counter(t['schwere_vorschlag'] for t in out), len(v), 'Pakete', {k: len(x) for k, x in v.items()})
    for x in f:
        print('FEHLER', x)


def verweise(x, nr):
    def g(m):
        k = m.group(1)
        return '[%s]' % nr[k] if k in nr else m.group(0)
    x = re.sub(r'\[((?:[A-Z]\d-\d\d)|(?:[A-Z]\d\d[A-CX]?-\d\d))\]', g, x or '')
    x = re.sub(r'(?<![\w\[])((?:[LSFP]\d-\d\d)|(?:[BFLNSTUWXY]\d\d[A-CX]?-\d\d))(?![\w\]])', lambda m: '[%s]' % nr[m.group(1)] if m.group(1) in nr else m.group(0), x)
    x = re.sub(r'\s*\(?,?\s*(?:im )?Feld [LSFP]\d\)?', '', x)
    x = re.sub(r'\[(TH\d{3})\](?:(?:,| und| bis) \[\1\])+', r'[\1]', x)
    return re.sub(r'\s{2,}', ' ', x).strip()


def teile(kern):
    k = kern.replace('\n', ' ')
    p = {}
    m = re.search(r'\bWirkung(?: und Folge)?:', k); a = re.search(r'\bAbhilfe:', k)
    e = None
    for e in re.finditer(r'\b(?:Eintritt|Vorschlag|Schwere)\b:? ', k):
        if a and e.start() > a.start():
            break
    else:
        e = None
    anf = re.match(r'\s*Ursache(?: und Wirkung)?:\s*', k)
    s = anf.end() if anf else 0
    if m and a and m.start() < a.start():
        p['beschreibung'], p['auswirkung'] = k[s:m.start()], k[m.end():a.start()]
    elif a:
        p['beschreibung'], p['auswirkung'] = k[s:a.start()], ''
    else:
        p['beschreibung'], p['auswirkung'] = k[s:], ''
    p['empfehlung'] = k[a.end():e.start() if e else len(k)] if a else ''
    p['schluss'] = k[e.start():] if e else ''
    return {x: y.strip() for x, y in p.items()}


def rohfassung():
    st, en, nr = stand(), eintr(), lade(A / 'stand/th_nummern.json')
    th = {t['id']: t for t in lade(A / 'stand/themen.json')['themen']}
    n = 0
    for p, ids in lade(A / 'stand/verteilung.json').items():
        L = []
        for i in ids:
            t = th[i]; l = en[t['leit']]; s = st.get(t['leit'], {})
            q = teile(t['kern'])
            nachw = []
            for m in [t['leit']] + [m for m in t['mitglieder'] if m != t['leit']][:3]:
                x = en[m]
                if x['urteile']:
                    nachw.append(x['urteile'][-1]['eigener_nachweis'][:1100 if m == t['leit'] else 450])
                elif m == t['leit']:
                    nachw.append(x['nachweis'][:1100])
                for e in (st.get(m, {}).get('entscheidungen') or [])[:5 if m == t['leit'] else 2]:
                    if e['gilt'] != 'nein':
                        nachw.append('entschieden: %s – %s' % (e['worum'][:160], e['nachweis'][:330]))
            quellen = list(dict.fromkeys(z for m in t['mitglieder'][:6] for z in (en[m].get('quellen') or [])))[:10]
            pps = list(dict.fromkeys(en[m].get('pruefpunkt') or '' for m in t['mitglieder']))
            haupt = l.get('pruefpunkt') if (l.get('pruefpunkt') or '').startswith(t['bereich'] + '.') else next((x for x in pps if x.startswith(t['bereich'] + '.')), l.get('pruefpunkt') or t['bereich'] + '.1')
            o = json.loads(json.dumps(l['ort']))
            ref = list(dict.fromkeys(r for m in [t['leit']] + t['mitglieder'] for r in (en[m]['ort'].get('refdes') or [])))[:14]
            if ref:
                o['refdes'] = ref
            L.append({'thema': i, 'mitglieder': t['mitglieder'], 'schwere': t['schwere_vorschlag'], 'eintritt': s.get('eintritt', ''), 'sicherheit': s.get('sicherheit') or (l['urteile'][-1].get('sicherheit') if l['urteile'] else l['sicherheit']),
                      'art': l['art'], 'pruefpunkt': haupt, 'weitere_pruefpunkte': [x for x in pps if x and x != haupt][:6], 'ort': o, 'titel': verweise(t['titel'], nr),
                      'beschreibung': verweise(q['beschreibung'], nr), 'auswirkung': verweise(q['auswirkung'], nr), 'empfehlung': verweise(q['empfehlung'], nr), 'schluss': q['schluss'],
                      'einarbeiten': [{'aus': z['titel'] or z['aus'], 'text': verweise(z['kern'], nr)} for z in t['zusatz']], 'offen': verweise(t['offen'], nr),
                      'nachweis_roh': [verweise(x, nr) for x in nachw], 'quellen_roh': quellen, 'dateien_roh': [d for m in t['mitglieder'][:4] for d in re.findall(r'rechnungen/[\w./-]+\.\w+', json.dumps(en[m], ensure_ascii=False))][:8]})
            n += 1
        schreibe(A / ('stand/roh/%s.json' % p), {'paket': p, 'themen': L})
        print(p, len(L), 'Themen', len(json.dumps(L, ensure_ascii=False)), 'Zeichen')
    print(n)


def uebernehmen():
    nur = sys.argv[2:]
    for f in sorted(glob.glob(str(A / 'stand/roh/*.json'))):
        r = lade(f); p = r['paket']
        if nur and p not in nur:
            continue
        pf = A / ('stand/politur/%s.json' % p)
        if not pf.exists():
            print(p, 'ohne Politur'); continue
        neu = {x['thema']: x for x in lade(pf)['themen']}
        out = []
        for t in r['themen']:
            x = neu.get(t['thema'])
            if not x:
                print(p, 'fehlt', t['thema']); continue
            b = {'thema': t['thema'], 'mitglieder': t['mitglieder'], 'bereich': t['pruefpunkt'].split('.')[0], 'pruefpunkt': t['pruefpunkt'], 'weitere_pruefpunkte': t['weitere_pruefpunkte'], 'schwere': t['schwere'],
                 'art': t['art'], 'sicherheit': t['sicherheit'], 'titel': t['titel'], 'ort': t['ort'], 'beschreibung': t['beschreibung'], 'auswirkung': t['auswirkung'], 'eintritt': t['eintritt'], 'nachweis': '',
                 'empfehlung': t['empfehlung'], 'massnahme_kurz': '', 'wege': [], 'abgleich': 'Zusammengeführt aus: ' + ', '.join(t['mitglieder']), 'quellen': [], 'nachweisdateien': []}
            for k, v in x.items():
                if k in b and k not in ('thema', 'mitglieder') and v not in ('', None):
                    b[k] = v
            if x.get('klaerung'):
                b['klaerung'] = x['klaerung']
            b['nachweisdateien'] = [d for d in b['nachweisdateien'] if (A / d).exists()][:5]
            if not b['quellen']:
                del b['quellen']
            out.append(b)
        schreibe(A / ('endfassung/%s.json' % p), {'art_der_datei': 'endfassung', 'kennung': p, 'befunde': out})
        print(p, len(out))


def bewertungsliste():
    z = ['# Alle Themen, kurz (für die Bewertung)', '', 'Ausführlich bei Vorschlag K, H, M; knapp bei N und I. Volltext bei Bedarf: `A/endfassung/<Paket>.json`.', '']
    B = [b for f in sorted(glob.glob(str(A / 'endfassung/*.json'))) for b in lade(f)['befunde']]
    for b in sorted(B, key=lambda b: (GRADE.index(b['schwere']), b['thema'])):
        k = '- **%s** [%s; Vorschlag %s; %s; %s; %s] %s' % (b['thema'], b['bereich'], b['schwere'], b['eintritt'], b['sicherheit'], '+'.join(b['wege']), b['titel'])
        if b['schwere'] in 'KHM':
            k += ' — ' + b['auswirkung'][:520]
        k += ' — Maßnahme: ' + b['massnahme_kurz']
        z.append(k)
    schreibe(A / 'stand/bewertungsliste.md', '\n'.join(z) + '\n')
    print(len(B), 'Themen,', len('\n'.join(z)), 'Zeichen')


def pruefpunkte():
    nr = lade(A / 'stand/th_nummern.json')
    B = {b['thema']: b for f in sorted(glob.glob(str(A / 'endfassung/E*.json'))) for b in lade(f)['befunde']}
    schwer = {t: x['schwere'] for t, x in lade(A / 'stand/schweren.json').items()} if (A / 'stand/schweren.json').exists() else {t: b['schwere'] for t, b in B.items()}
    zu = defaultdict(set)
    for t, b in B.items():
        for p in [b['pruefpunkt']] + b.get('weitere_pruefpunkte', []):
            zu[p].add(t)
    out, wechsel, rest = [], [], []
    alle = [x for k in 'abcd' for x in lade(A / ('stand/pruefpunkte_berichtigt_%s.json' % k))]
    for x in sorted(alle, key=lambda x: (x['id'].split('.')[0], int(x['id'].split('.')[1]))):
        t = {nr[e] for e in x['eintraege'] if e in nr} | zu[x['id']]
        ernst = {i for i in t if schwer.get(i, 'I') in 'KHMN'}
        # „bestanden“ bleibt nur, wenn der Prüfpunkt selbst Hauptort keines Themas ab N ist
        haupt = {i for i in ernst if B[i]['pruefpunkt'] == x['id']}
        e = x['ergebnis']
        if e == 'bestanden' and haupt:
            wechsel.append((x['id'], sorted(haupt))); e = 'befund'
        if e == 'befund' and not t:
            wechsel.append((x['id'], 'kein Thema')); e = 'bestanden'
        n = verweise(x['nachweis_neu'], nr).replace('in der Gegenprüfung', 'bei der zweiten Prüfung').replace('Gegenprüfung', 'zweite Prüfung')
        out.append({'id': x['id'], 'ergebnis': e, 'nachweis': n, 'themen': sorted(t if e == 'befund' else haupt)})
    da = {t for p in out for t in p['themen']}
    for t in sorted(set(B) - da):
        p = next(p for p in out if p['id'] == B[t]['pruefpunkt'])
        p['themen'] = sorted(set(p['themen']) | {t}); p['ergebnis'] = 'befund'; rest.append(t)
    schreibe(A / 'stand/pruefpunkte.json', out)
    print(len(out), Counter(p['ergebnis'] for p in out), '| gewechselt', wechsel, '| nachgetragen', len(rest))


if __name__ == '__main__':
    f = {'pruefpunkte': pruefpunkte, 'liste': liste, 'zusammen': zusammen, 'rohfassung': rohfassung, 'uebernehmen': uebernehmen, 'bewertungsliste': bewertungsliste}.get(sys.argv[1] if len(sys.argv) > 1 else '')
    sys.exit(f() if f else __doc__)
