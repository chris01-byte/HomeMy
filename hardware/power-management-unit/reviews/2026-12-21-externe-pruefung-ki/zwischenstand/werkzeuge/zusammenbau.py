#!/usr/bin/env python3
"""Setzt den Prüfbericht K aus geprüften Teilen zusammen. Ändert keine fachlichen Texte (nur Verweise [TH012] -> [K-012]).

zusammenbau.py auszaehlen              panel/P*.json (und panel/SCHIED.json) -> stand/schweren.json, Liste der strittigen Themen
zusammenbau.py bauen <zielordner>      befunde.json, BEFUNDE.md, MASSNAHMEN.md, daten/zuordnung.csv, daten/tabellen.md
Umgebungsvariable A_ORDNER setzt einen anderen Arbeitsordner (Test).
"""
import csv
import glob
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
A = Path(os.environ.get('A_ORDNER') or Path(__file__).resolve().parent.parent)
GRADE = 'KHMNI'
GRADNAME = {'K': 'kritisch', 'H': 'hoch', 'M': 'mittel', 'N': 'niedrig', 'I': 'Hinweis'}
WANN = [('vor_bestellung', 'Vor der Bestellung', 'Danach geht es nicht mehr, nur mit Nacharbeit an der fertigen Platine, oder die Bestellung selbst ist betroffen.'),
        ('vor_bestromung', 'Vor dem ersten Einschalten', 'Bestückung, Kontrolle, Messung, Firmware oder Anleitung, bevor der Akku angeschlossen wird.'),
        ('vor_antrieben', 'Vor dem ersten Versuch mit Antrieben', 'Betrifft Motoren, Stopp, Bremsen und Personen in der Nähe.'),
        ('im_betrieb', 'Im Betrieb', 'Regelmäßige Kontrolle oder Verhalten im Betrieb.'),
        ('rev_b', 'Nächste Fassung (Rev B)', 'Für den Prototyp nicht nötig.'),
        ('unterlagen', 'Nur Unterlagen', 'Texte, Tabellen und Verweise berichtigen.')]
WEG = {'layout': 'Layout', 'bestueckung': 'Bestückung', 'fertigungsangaben': 'Fertigungsangaben', 'firmware': 'Firmware', 'montage': 'Montage', 'messung': 'Messung',
       'kabel_extern': 'Kabel/externe Teile', 'unterlage': 'Unterlage', 'entscheidung': 'Entscheidung', 'keine': 'keine'}
EINTRITT = {'normalbetrieb': 'im normalen Betrieb', 'bedienung': 'bei Fehlbedienung oder beim Messen', 'einzelfehler': 'nach einem einzelnen Fehler', 'mehrfachfehler': 'erst nach mehreren Fehlern',
            'fertigung': 'bei Fertigung oder Bestückung', 'dokument': 'nur Unterlagen'}
ZEIT = {'vor_bestellung': 'vor der Bestellung', 'vor_bestromung': 'vor dem ersten Einschalten', 'vor_antrieben': 'vor dem ersten Versuch mit Antrieben', 'im_betrieb': 'im Betrieb', 'rev_b': 'in Rev B', 'unterlagen': 'in den Unterlagen'}
ARTNAME = {'neu': 'neu', 'widerspruch_entscheidung': 'Widerspruch zu einer Entscheidung', 'bekannt_offen': 'war als offen bekannt'}


def lade(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))


def schreibe(p, t):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding='utf-8')


def auszaehlen():
    stimmen = {}
    bewerter = []
    for f in sorted(glob.glob(str(A / 'panel/P*.json'))):
        d = lade(f)
        bewerter.append(d['bewerter'])
        for u in d['urteile']:
            stimmen.setdefault(u['thema'], {})[d['bewerter']] = u
    schied = {}
    if (A / 'panel/SCHIED.json').exists():
        schied = {u['thema']: u for u in lade(A / 'panel/SCHIED.json')['urteile']}
    themen = [t['id'] for t in lade(A / 'stand/themen.json')['themen']]
    out, strittig = {}, []
    for t in themen:
        s = stimmen.get(t, {})
        g = Counter(u['schwere'] for u in s.values())
        w = Counter(u['wann'] for u in s.values())
        if not g:
            strittig.append((t, 'keine Stimme'))
            continue
        spitze, n = g.most_common(1)[0]
        stufen = sorted(GRADE.index(x) for x in g)
        wann, wn = w.most_common(1)[0]
        grund = []
        if n * 2 <= len(s):
            grund.append('keine Mehrheit')
        if stufen[-1] - stufen[0] > 1:
            grund.append('mehr als eine Stufe Abstand')
        if set(g) & {'K', 'H'} and len(g) > 1:
            grund.append('K oder H umstritten')
        if wn * 2 <= len(s) or ('vor_bestellung' in w and len(w) > 1):
            grund.append('Zeitpunkt umstritten')
        e = {'schwere': spitze, 'wann': wann, 'stimmen': {k: '%s/%s' % (v['schwere'], v['wann']) for k, v in sorted(s.items())}, 'weg': 'einstimmig' if len(g) == 1 and len(w) == 1 else 'Mehrheit',
             'begruendung': next(v['begruendung'] for v in s.values() if v['schwere'] == spitze)}
        if t in schied:
            e.update(schwere=schied[t]['schwere'], wann=schied[t]['wann'], begruendung=schied[t]['begruendung'], weg='Schiedsspruch')
        elif grund:
            strittig.append((t, ', '.join(grund)))
            e['weg'] = 'offen'
        out[t] = e
    schreibe(A / 'stand/schweren.json', json.dumps(out, ensure_ascii=False, indent=1))
    print('Bewerter', bewerter, '| Themen', len(themen), '|', Counter(x['schwere'] for x in out.values()), '|', Counter(x['weg'] for x in out.values()))
    for t, g in strittig:
        print('strittig', t, g, out.get(t, {}).get('stimmen'))
    schreibe(A / 'stand/strittig.json', json.dumps([{'thema': t, 'grund': g, 'stimmen': out.get(t, {}).get('stimmen')} for t, g in strittig], ensure_ascii=False, indent=1))
    return 1 if strittig else 0


def zelle(t):
    return str(t).replace('|', '/').replace('\n', ' ').strip()


def ort_text(o):
    z = []
    if o.get('refdes'):
        z.append(', '.join(o['refdes']))
    if o.get('netze'):
        z.append('Netz ' + ', '.join('`%s`' % n for n in o['netze']))
    if o.get('lage'):
        z.append('Lage ' + o['lage'])
    if o.get('koordinate_mm'):
        z.append('bei (%s | %s) mm' % tuple(('%.2f' % x).rstrip('0').rstrip('.').replace('.', ',') for x in o['koordinate_mm']))
    if o.get('datei'):
        z.append('`%s`' % o['datei'] if ' ' not in o['datei'] else o['datei'])
    return '; '.join(z) or 'Unterlagen'


def bauen(ziel):
    ziel = Path(ziel)
    themen = {t['id']: t for t in lade(A / 'stand/themen.json')['themen']}
    schwer = lade(A / 'stand/schweren.json')
    bef = {}
    for f in sorted(glob.glob(str(A / 'endfassung/*.json'))):
        for b in lade(f)['befunde']:
            bef[b['thema']] = b
    abh = {}
    for f in sorted(glob.glob(str(A / 'abhilfe/*.json'))):
        d = lade(f)
        if not isinstance(d, dict) or d.get('art_der_datei') != 'abhilfe':
            continue
        for a in d['abhilfen']:
            abh[a['thema']] = a
    for t, a in abh.items():  # Zeitpunkt: letzte Festlegung im Änderungspaket
        if a.get('wann') and a['wann'] != schwer[t]['wann']:
            print('Zeitpunkt nach Änderungspaket:', t, schwer[t]['wann'], '->', a['wann'])
            schwer[t]['wann'] = a['wann']
    fehlt = [t for t in themen if t not in bef or t not in schwer]
    if fehlt:
        sys.exit('Endfassung oder Schwere fehlt: %s' % fehlt)
    folge = sorted(themen, key=lambda t: (GRADE.index(schwer[t]['schwere']), [w[0] for w in WANN].index(schwer[t]['wann']), bef[t]['bereich'], t))
    nr = {t: 'K-%03d' % (i + 1) for i, t in enumerate(folge)}

    def verweise(x):
        return re.sub(r'\[(TH\d{3})\]', lambda m: '[%s]' % nr[m.group(1)], x)

    liste = []
    for t in folge:
        b, s, a = bef[t], schwer[t], abh.get(t)
        e = {'id': nr[t], 'bereich': b['bereich'], 'pruefpunkt': b['pruefpunkt'], 'schwere': s['schwere'], 'art': b['art'], 'sicherheit': b['sicherheit'], 'titel': verweise(b['titel']), 'ort': b['ort'],
             'beschreibung': verweise(b['beschreibung']), 'nachweis': verweise(b['nachweis']), 'empfehlung': verweise((a or b)['empfehlung']), 'auswirkung': verweise(b['auswirkung'])}
        if b.get('klaerung'):
            e['klaerung'] = verweise(b['klaerung'])
        if b.get('quellen'):
            e['quellen'] = b['quellen']
        liste.append((t, e))
    kopf = lade(A / 'stand/angaben.json')
    punkte = lade(A / 'stand/pruefpunkte.json')
    pp = []
    for p in punkte:
        x = {'id': p['id'], 'ergebnis': p['ergebnis'], 'nachweis': verweise(p['nachweis'])}
        if p.get('themen'):
            x['befunde'] = sorted(nr[t] for t in p['themen'])
        pp.append(x)
    d = {'format': 'homemy-pmu-a3-befunde-v1', 'pruefung': kopf['pruefung'], 'abdeckung': kopf['abdeckung'], 'pruefpunkte': pp, 'befunde': [e for _, e in liste], 'fragen': kopf.get('fragen', [])}
    schreibe(ziel / 'befunde.json', json.dumps(d, ensure_ascii=False, indent=1) + '\n')

    # BEFUNDE.md
    z = ['# Befunde im Einzelnen – Prüfung K, PMU Rev A3', '',
         'Alle %d Befunde, sortiert nach Schwere. Dieselben Angaben stehen maschinenlesbar in [befunde.json](befunde.json). Zusammenfassung und Urteil: [BERICHT.md](BERICHT.md). Was wann zu tun ist: [MASSNAHMEN.md](MASSNAHMEN.md).' % len(liste), '']
    n = Counter(e['schwere'] for _, e in liste)
    for g in GRADE:
        if not n[g]:
            continue
        z += ['## %s: %d Befund%s' % (GRADNAME[g].capitalize() if g != 'I' else 'Hinweise', n[g], '' if n[g] == 1 else 'e'), '']
        for t, e in liste:
            if e['schwere'] != g:
                continue
            b, s, a = bef[t], schwer[t], abh.get(t)
            wege = (a or b)['wege']
            z += ['### %s %s' % (e['id'], e['titel']), '',
                  '**Bereich/Prüfpunkt:** %s · **Schwere:** %s (%s) · **Sicherheit:** %s · **Art:** %s · **Tritt ein:** %s · **Beheben:** %s, über %s'
                  % (e['pruefpunkt'], e['schwere'], GRADNAME[e['schwere']], e['sicherheit'], ARTNAME[e['art']], EINTRITT[b['eintritt']], ZEIT[s['wann']],
                     ', '.join(WEG[w] for w in wege)), '',
                  '**Ort:** ' + ort_text(e['ort']), '', '**Was ist falsch?** ' + e['beschreibung'], '', '**Folge, wenn nichts geschieht:** ' + e['auswirkung'], '', '**Nachweis:** ' + e['nachweis'], '',
                  '**Empfehlung:** ' + e['empfehlung'], '']
            if a:
                z += ['**Nachgerechnete Abhilfe:** ' + {'wirkt': 'wirkt wie vorgeschlagen. ', 'wirkt_mit_aenderung': 'der ursprüngliche Vorschlag reichte nicht; oben steht die berichtigte Fassung. ',
                                                       'wirkt_nicht': 'eine wirksame Abhilfe ist auf diesem Weg nicht gefunden. ', 'nicht_nachrechenbar': 'nur durch Messung oder Entscheidung zu klären. '}[a['ergebnis']]
                      + verweise(a['nachweis']) + ((' Nebenwirkungen: ' + verweise(a['nebenwirkungen'])) if a.get('nebenwirkungen') else ''), '']
            if e.get('klaerung'):
                z += ['**Klärung:** ' + e['klaerung'], '']
            if e.get('quellen'):
                z += ['**Quellen:** ' + '; '.join(e['quellen']), '']
            nd = b.get('nachweisdateien') or []
            if nd:
                z += ['**Nachweisdateien:** ' + ', '.join('`%s`' % x for x in nd), '']
    schreibe(ziel / 'BEFUNDE.md', '\n'.join(z).rstrip() + '\n')

    # MASSNAHMEN.md
    z = ['# Maßnahmen – was wann zu tun ist', '',
         'Eine Zeile je Befund, geordnet nach dem spätesten sinnvollen Zeitpunkt und der Schwere. Der volle Wortlaut mit Werten und Nachweis steht unter der Kennung in [BEFUNDE.md](BEFUNDE.md). '
         'Die Liste ist eine Empfehlung; entscheiden muss der Projektinhaber.', '']
    for w, name, text in WANN:
        tt = [(t, e) for t, e in liste if schwer[t]['wann'] == w]
        z += ['## %s (%d)' % (name, len(tt)), '', text, '']
        if not tt:
            continue
        z += ['| Befund | Schwere | Maßnahme | Weg |', '|---|---|---|---|']
        for t, e in tt:
            q = abh.get(t) or bef[t]
            z.append('| %s | %s | %s | %s |' % (e['id'], e['schwere'], zelle(verweise(q['massnahme_kurz'])), ', '.join(WEG[x] for x in q['wege'])))
        z.append('')
    schreibe(ziel / 'MASSNAHMEN.md', '\n'.join(z).rstrip() + '\n')

    # Tabellen für BERICHT.md
    z = ['<!-- Abschnitt 4 -->', '| Kennung | Bereich / Prüfpunkt | Schwere | Art | Sicherheit | Titel |', '|---|---|---|---|---|---|']
    for t, e in liste:
        z.append('| %s | %s | %s | %s | %s | %s |' % (e['id'], e['pruefpunkt'], e['schwere'], e['art'], e['sicherheit'], zelle(e['titel'])))
    z += ['', '<!-- Abschnitt 6 -->', '| Prüfpunkt | Ergebnis | Nachweis oder Grund | Befunde |', '|---|---|---|---|']
    for p in pp:
        z.append('| %s | %s | %s | %s |' % (p['id'], p['ergebnis'], zelle(p['nachweis']), ', '.join(p.get('befunde', [])) or '–'))
    schreibe(ziel / 'daten/tabellen.md', '\n'.join(z) + '\n')
    # Rückverfolgung
    eintr = {x['id']: x for x in lade(A / 'stand/eintraege.json')}
    p = ziel / 'daten/zuordnung.csv'
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, 'w', newline='', encoding='utf-8') as fh:
        c = csv.writer(fh, delimiter=';')
        c.writerow(['Befund', 'Thema', 'Einzeleintrag', 'Schwere des Finders', 'Urteil der Gegenprüfung', 'Schwere der Gegenprüfung', 'Titel des Einzeleintrags', 'Endschwere', 'Stimmen', 'Entscheid'])
        for t, e in liste:
            for m in themen[t]['mitglieder']:
                x = eintr[m]
                u = x['urteile'][-1] if x['urteile'] else {}
                c.writerow([e['id'], t, m, x['schwere'], u.get('urteil', 'nur als Dublette eines geprüften Eintrags geführt'), u.get('schwere', ''), x['titel'], e['schwere'],
                            ' '.join('%s:%s' % kv for kv in schwer[t]['stimmen'].items()), schwer[t]['weg']])
        for v in lade(A / 'stand/themen.json').get('verworfen', []):
            x = eintr[v['id']]
            c.writerow(['verworfen', '', v['id'], x['schwere'], (x['urteile'][-1]['urteil'] if x['urteile'] else ''), '', x['titel'], '', '', v['grund']])
    schreibe(A / 'stand/kennungen.json', json.dumps(nr, indent=1))
    print(len(liste), 'Befunde |', ', '.join('%s %d' % (g, n[g]) for g in GRADE), '|', Counter(schwer[t]['wann'] for t in folge))
    return 0


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == 'auszaehlen':
        sys.exit(auszaehlen())
    if len(sys.argv) == 3 and sys.argv[1] == 'bauen':
        sys.exit(bauen(sys.argv[2]))
    sys.exit(__doc__)
