#!/usr/bin/python3.12
"""LA2: Vergleich von Varianten über ausgewählte Ereignisse. Je Grenzwert: typisch / 95-%-Wert der Ziehungen / ungünstigste Ziehung / ungünstigster Eckfall, jeweils mit Ereignis.
Aufruf als Modul: vergleich({'Name': dict(...)}, Ereignisliste, N)"""
from LA2_ereignisse import *
KE = ['U1.VS|min', 'U1.VS|max', 'U1.CS-|min', 'U1.CS-|max', 'U1.CSD|abs', 'U1.C|min', 'U1.C|max', 'U1.C-A|max', 'U1.OUT-VS|min', 'U1.OUT-VS|max', 'U1.CAP-OUT|max', 'U1.CAP-OUT|min', 'J1|min', 'U2.SRC|min', 'U2.CS-|min', 'U2.CS-SRC|max', 'U2.CSD|abs', 'U2.PD-SRC|max', 'U2.CS-|s33', 'U2.CS-|s100', 'U3.IN|max', 'U4.IN|max', 'U3.IN|min', 'U4.IN|min', 'U3.OUT|min', 'U4.OUT|min', 'U30.IN|min', 'SYS|max', 'SYS|min', 'EKV|max', 'U1.EN|min']
LIM = {r + '|' + a: g for r, a, g in GR_}
def kenn(D, k):
    """D: {Ereignis: (T, W)} -> je Kategorie (Wert, Ereignis)"""
    lo = k.endswith('min'); best = {}
    for n, (T, W) in D.items():
        zt = [w[k] for t, w in zip(T, W) if t[0] == 'z' and not w['fehler']]; ec = [w[k] for t, w in zip(T, W) if t[0] != 'z' and t != 'typ' and not w['fehler']]; ty = [w[k] for t, w in zip(T, W) if t == 'typ' and not w['fehler']]
        c = {}
        if ty: c['typ'] = ty[0]
        if zt: c['p95'] = np.percentile(zt, 5 if lo else 95); c['zieh'] = min(zt) if lo else max(zt)
        if ec: c['eck'] = min(ec) if lo else max(ec)
        for q, v in c.items():
            if q not in best or (v < best[q][0] if lo else v > best[q][0]): best[q] = (v, n)
    return best
def vergleich(var, ereignisse, N=30, keys=None, aus=sys.stdout, kurz=None):
    R_ = {}
    for nm, v in var.items(): R_[nm] = {e: reihe(e, v, N) for e in ereignisse}
    ausgabe(R_, keys, aus); return R_
KURZ = {}
def kn(e): return e.replace('Kurzschluss ', 'KS ').replace('Systembus, ', 'SYS ').replace('Rückspeisung', 'Rück').replace('Wackelkontakt, Bus 8 V tiefer', 'Wackel').replace('Akkuzuleitung', 'Akku').replace('Unterbrechung Akkuleitung 50 A', 'Unterbr').replace('ohne Wandler', 'oW').replace('ohne Antriebe', 'oA').replace('Armkabel', 'Arm').replace('J3/J4 Klemme', 'J3')
def ausgabe(R_, keys=None, aus=sys.stdout):
    for k in keys or KE:
        g = LIM[k]; print('%-14s Grenze %6.1f' % (k, g), file=aus)
        for nm, D in R_.items():
            b = kenn(D, k); lo = k.endswith('min'); mark = ''
            for q in ('zieh', 'eck'):
                if q in b: v = b[q][0]; bad = v < g if lo else v > g; knapp = v < .9 * g if lo else v > .9 * g; mark += '!!' if bad else ('! ' if knapp else 'ok')
            print('    %-34s %s  %s' % (nm[:34], ' | '.join('%s %7.1f (%s)' % (q, b[q][0], kn(b[q][1])[:16]) for q in ('typ', 'p95', 'zieh', 'eck') if q in b), mark), file=aus)
