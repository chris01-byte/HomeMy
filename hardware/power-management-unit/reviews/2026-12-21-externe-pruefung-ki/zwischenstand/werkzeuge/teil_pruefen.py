#!/usr/bin/env python3
"""Formprüfung der Teilergebnisse.  teil_pruefen.py <datei.json> [...]   Rückgabe 0 = gültig.

Erkennt die Art am Feld "art_der_datei": "bereich" (Ergebnis eines Prüfbereichs) "gegenpruefung" (Urteile dazu) oder "zusatz" (Ergebnis einer Zusatzprüfung).
"""
import copy
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
A = Path(__file__).resolve().parent.parent
PK = A.parent / 'paket/hardware/power-management-unit/reviews/2026-12-19-pruefkonzept-extern'
sys.path.insert(0, str(PK / 'werkzeuge'))
import befunde_pruefen as bp  # noqa: E402

SCHEMA = bp.lade_schema()
PUNKTE = bp.lade_pruefpunkte()
BEFUND = copy.deepcopy(SCHEMA['properties']['befunde']['items'])
BEFUND['properties']['id']['pattern'] = r'^[A-Z][0-9]{2}[A-Z]?-[0-9]{2}$'
PUNKT = copy.deepcopy(SCHEMA['properties']['pruefpunkte']['items'])
TEXT = {'type': 'string', 'minLength': 5}
BEREICH = {'type': 'object', 'additionalProperties': False,
           'required': ['art_der_datei', 'bereich', 'status', 'pruefpunkte', 'befunde', 'fragen', 'annahmen', 'dateien'],
           'properties': {'art_der_datei': {'const': 'bereich'}, 'bereich': {'type': 'string'}, 'teil': {'type': 'string'},
                          'status': SCHEMA['properties']['abdeckung']['items']['properties']['status'], 'bemerkung': {'type': 'string'},
                          'pruefpunkte': {'type': 'array', 'items': PUNKT}, 'befunde': {'type': 'array', 'items': BEFUND},
                          'fragen': {'type': 'array', 'items': {'type': 'object', 'required': ['frage', 'annahme'], 'properties': {'frage': TEXT, 'annahme': TEXT, 'bereich': {'type': 'string'}}}},
                          'hinweise_andere_bereiche': {'type': 'array', 'items': {'type': 'object', 'required': ['bereich', 'hinweis'], 'properties': {'bereich': {'type': 'string'}, 'hinweis': TEXT}}},
                          'annahmen': {'type': 'array', 'items': {'type': 'string'}}, 'dateien': {'type': 'array', 'items': {'type': 'string'}}}}
GEGEN = {'type': 'object', 'additionalProperties': False, 'required': ['art_der_datei', 'bereich', 'urteile', 'stichproben', 'neue_befunde'],
         'properties': {'art_der_datei': {'const': 'gegenpruefung'}, 'bereich': {'type': 'string'}, 'runde': {'type': 'string'},
                        'urteile': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['befund', 'urteil', 'schwere', 'sicherheit', 'begruendung', 'eigener_nachweis'],
                                    'properties': {'befund': {'type': 'string'}, 'urteil': {'enum': ['bestaetigt', 'teilweise', 'widerlegt', 'unklar']}, 'schwere': {'enum': ['K', 'H', 'M', 'N', 'I']},
                                                   'sicherheit': {'enum': ['sicher', 'wahrscheinlich', 'verdacht']}, 'begruendung': TEXT, 'eigener_nachweis': TEXT, 'berichtigung': {'type': 'string'}}}},
                        'stichproben': {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['pruefpunkt', 'ergebnis', 'begruendung'],
                                        'properties': {'pruefpunkt': {'type': 'string'}, 'ergebnis': {'enum': ['haelt', 'haelt_nicht', 'unklar']}, 'begruendung': TEXT}}},
                        'neue_befunde': {'type': 'array', 'items': BEFUND}, 'bemerkung': {'type': 'string'}, 'dateien': {'type': 'array', 'items': {'type': 'string'}}}}

ZUSATZ = {'type': 'object', 'additionalProperties': False, 'required': ['art_der_datei', 'kennung', 'umfang', 'vorgehen', 'befunde', 'bekannte_bestaetigt', 'annahmen', 'dateien'],
          'properties': {'art_der_datei': {'const': 'zusatz'}, 'kennung': {'type': 'string'}, 'umfang': TEXT, 'vorgehen': TEXT, 'bemerkung': {'type': 'string'},
                         'befunde': {'type': 'array', 'items': BEFUND}, 'bekannte_bestaetigt': {'type': 'array', 'items': {'type': 'string'}},
                         'bekannte_widersprochen': {'type': 'array', 'items': {'type': 'object', 'required': ['befund', 'grund'], 'properties': {'befund': {'type': 'string'}, 'grund': TEXT}}},
                         'unauffaellig': {'type': 'array', 'items': {'type': 'string'}}, 'nicht_geprueft': {'type': 'array', 'items': {'type': 'string'}},
                         'fragen': {'type': 'array', 'items': {'type': 'object', 'required': ['frage', 'annahme'], 'properties': {'frage': TEXT, 'annahme': TEXT}}},
                         'annahmen': {'type': 'array', 'items': {'type': 'string'}}, 'dateien': {'type': 'array', 'items': {'type': 'string'}}}}


def befunde_regeln(liste, fehler):
    ids = [b['id'] for b in liste]
    for i in sorted({x for x in ids if ids.count(x) > 1}):
        fehler.append('Befund %s doppelt' % i)
    for b in liste:
        o = b['ort']
        if b['schwere'] != 'I' and not (o.get('refdes') or o.get('netze') or o.get('datei')):
            fehler.append('%s: ohne Ort nur als Hinweis (I) zulässig' % b['id'])
        if b['sicherheit'] == 'verdacht' and not b.get('klaerung'):
            fehler.append('%s: Verdacht ohne klaerung' % b['id'])
        if b.get('pruefpunkt') and b['pruefpunkt'] not in PUNKTE.get(b['bereich'], []):
            fehler.append('%s: Prüfpunkt %s passt nicht zu %s' % (b['id'], b['pruefpunkt'], b['bereich']))


rc = 0
for pfad in sys.argv[1:]:
    f = []
    try:
        d = json.loads(Path(pfad).read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        print(pfad, 'NICHT LESBAR', e)
        rc = 1
        continue
    art = d.get('art_der_datei')
    bp.schema_pruefen(d, {'bereich': BEREICH, 'zusatz': ZUSATZ}.get(art, GEGEN), '$', f)
    if not f and art == 'bereich':
        befunde_regeln(d['befunde'], f)
        ids = {b['id'] for b in d['befunde']}
        pp = {}
        for e in d['pruefpunkte']:
            if e['id'] in pp:
                f.append('Prüfpunkt %s doppelt' % e['id'])
            pp[e['id']] = e
            if e['id'] not in PUNKTE.get(e['id'].split('.')[0], []):
                f.append('Prüfpunkt %s gibt es nicht' % e['id'])
            if len(e.get('nachweis', '')) < 20:
                f.append('Prüfpunkt %s: Nachweis oder Grund fehlt oder ist zu kurz' % e['id'])
            if e['ergebnis'] == 'befund' and not e.get('befunde'):
                f.append('Prüfpunkt %s: Ergebnis befund ohne Verweis' % e['id'])
            for x in e.get('befunde', []):
                if x not in ids:
                    f.append('Prüfpunkt %s verweist auf unbekannten Befund %s' % (e['id'], x))
            if d['status'] == 'geprueft' and e['ergebnis'] == 'nicht_geprueft':
                f.append('Prüfpunkt %s nicht geprüft, Bereich steht auf geprueft' % e['id'])
        for x in d.get('teil', '').split(',') if d.get('teil') else PUNKTE[d['bereich']]:
            if x.strip() not in pp:
                f.append('Prüfpunkt %s fehlt' % x.strip())
        if d['status'] != 'geprueft' and not d.get('bemerkung'):
            f.append('Status %s ohne Bemerkung' % d['status'])
    if not f and art == 'gegenpruefung':
        befunde_regeln(d['neue_befunde'], f)
    if not f and art == 'zusatz':
        befunde_regeln(d['befunde'], f)
    for datei in d.get('dateien', []):
        if not (A / datei).exists():
            f.append('Datei fehlt: %s (Pfad relativ zum Arbeitsordner angeben)' % datei)
    print(pfad, 'GÜLTIG' if not f else 'FEHLER (%d)' % len(f))
    for x in f[:40]:
        print('   ', x)
    rc = rc or (1 if f else 0)
sys.exit(rc)
