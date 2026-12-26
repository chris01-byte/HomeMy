#!/usr/bin/python3.12
"""LA2: Tabelle aus erg_<Name>_*.json: je Ereignis und Grenzwert typisch, ungünstigster Fall, Anteil außerhalb. Aufruf: LA2_tabelle.py Name [kurz|alles]"""
import sys, json, glob; sys.dont_write_bytecode = True
from LA2_ereignisse import GR_, WK, ER, tab
import numpy as np
def lade(name):
    D = {}
    for f in sorted(glob.glob(WK + 'erg_%s_[0-9]*.json' % name)): D.update(json.load(open(f))['erg'])
    return {k: D[k] for k in ER if k in D}
if __name__ == '__main__':
    D = lade(sys.argv[1]); kurz = len(sys.argv) < 3 or sys.argv[2] == 'kurz'
    for n, d in D.items():
        W = [w for w in d['W'] if not w['fehler']]; T = [t for t, w in zip(d['T'], d['W']) if not w['fehler']]
        if len(W) < len(d['W']): print('   (%d Fälle ohne Lösung: %s)' % (len(d['W']) - len(W), [t for t, w in zip(d['T'], d['W']) if w['fehler']][:8]))
        tab(n, T, W, kurz=kurz)
