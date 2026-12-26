#!/usr/bin/python3.12
"""LA2: vollständige Auswertung eines Satzes: Leistungskreis (LA2_pmu) und Anschlussnetze (LA2_pins) für alle Ereignisse; Kennwerte gegen Grenzwerte.
Satz = (Parameter Leistungskreis, Parameter Anschlussnetz). Aufruf: LA2_voll.py Name N Teil/Teile [Ereignis ...]; Sätze in LA2_saetze.py"""
from LA2_ereignisse import *
from LA2_pins import *
# Kennwert: Grenze; 'min' = Wert darf nicht darunter, 'max' = nicht darüber
GRENZ = {'U1.VS|min': -1., 'U1.VS|max': 70., 'U1.CS-|min': -1., 'U1.CS-|max': 70., 'U1.CS+|min': -1., 'U1.CS+|max': 70., 'U1.ISCP|min': -1., 'U1.ISCP|max': 70., 'U1.C|min': -1., 'U1.C|max': 70., 'U1.CSD|max': .3, 'U1.ISCPD|max': .3, 'U1.OUT-VS|min': -65., 'U1.OUT-VS|max': 16.5, 'U1.CAP-OUT|min': -.3, 'U1.CAP-OUT|max': 85., 'U1.C-A|min': -5., 'U1.C-A|max': 85.,
 'U11.IN|min': -.3, 'U11.IN|max': 85., 'U2.SRC|min': -30., 'U2.CS-|min': -1., 'U2.CS+|min': -1., 'U2.ISCP|min': -1., 'U2.CS-SRC|min': -60., 'U2.CS-SRC|max': 100., 'U2.PD-SRC|max': 16., 'U2.I CS+|max': .1, 'U2.CS-|s33|max': 60., 'U2.CS-|s100|max': 60.,
 'U3.IN|min': -.3, 'U3.IN|max': 67., 'U4.IN|min': -.3, 'U4.IN|max': 67., 'U3.OUT|min': -.3, 'U4.OUT|min': -.3, 'U30.IN|min': -.3, 'VDS Q1-3|max': 100., 'VDS Q4-6|max': 100., 'VDS Q7-10|max': 100., 'EKV|max': 63.}
def fall(q, var, pk, dauer, ndump=9000):
    e = rechne(q, var, dauer, ndump=ndump); w = werte(e); a = pins(e['spur'], **pk) if e['fehler'] == 0 else {}
    o = {}
    for k in GRENZ:
        b = k.rsplit('|', 1)[0]
        if k in a: o[k] = a[k]
        elif k in w: o[k] = w[k]
    if a:
        o.update({'U1.CSD|max': a['U1.CSD|abs'], 'U1.ISCPD|max': a['U1.ISCPD|abs'], 'U2.I CS+|max': a['U2.I CS+'], 'U2.CS-|s33|max': max(a['U2.CSN|s33'], a['U2.CSP|s33'], a['U2.ISCP|s33']), 'U2.CS-|s100|max': max(a['U2.CSN|s100'], a['U2.CSP|s100'], a['U2.ISCP|s100']), 'tpor': a['tpor'], 'U2.Fehl': a['U2.Fehlansprechen'], 'U11.I': a['U11.I'], 'U2.ISCPD': a['U2.ISCPD|max'], 'U2.CSD': a['U2.CSD|abs'], 'I CS- Klemme': a['I CS- Klemme']})
    o.update({'VDS Q1-3|max': w['VDS Q1-3'], 'VDS Q4-6|max': w['VDS Q4-6'], 'VDS Q7-10|max': max(w['VDS Q7'], w['VDS Q8'], w['VDS Q9'])})
    for k in ('J1|min', 'SYS|max', 'SYS|min', 'U1 toff', 'U1 trev', 'U1 Imin', 'OVP3', 'OVP4', 'taus3', 'taus4', 'I D1', 'E D1', 'I D2', 'E D2', 'I D404', 'I(U3) rück', 'U2 Ioff', 'U2 toff', 'Iav Q7/8', 'Eav Q7/8', 'E Q7/8', 'E Q1-3', 'Iek', 'PCmin', 'fehler', 'U1.EN|min', 'tEN', 'SYSende'): o[k] = w[k]
    for k_ in ('U1.HG-OUT', 'U1.DG-A'): o[k_ + '|min'] = e[k_]['min']; o[k_ + '|max'] = e[k_]['max']
    o['I DN'] = e['Z_DNin']['Imax'] if 'Z_DNin' in e else 0.; o['E DN'] = e['Z_DNin']['E'] if 'Z_DNin' in e else 0.; o['I RC'] = max(abs(x) for x in e['iL'].get('RCin', (0, 0))); o['I D405'] = e['Z_D405']['Imax']; o['I DR415'] = e['Z_DR415']['Imax'] if 'Z_DR415' in e else 0.; return o
def reihe2(name, satz, N=60, seed=11, ecken=True):
    fix, dauer, zus = ER[name]; rng = np.random.default_rng(seed); W = []; T = []; faelle = [('typ', {})]
    if ecken:
        for k, q in ECKEN.items(): faelle.append((k, q))
        for k in ('KS_HART/schnell', 'KS_HART/langsam', 'KS_WEICH/schnell'):
            for g in (1, 3):
                z = {}
                for f in zus.values(): z.update(f[0](f[g]))
                if zus: faelle.append((k + ('/klein' if g == 1 else '/gross'), dict(ECKEN[k], **z)))
    for i in range(N):
        p = ziehung(rng)
        for k, f in zus.items(): u = rng.random(); p.update(f[0](math.exp(dreieck(u, math.log(f[1]), math.log(f[2]), math.log(f[3]))) if f[4] else dreieck(u, f[1], f[2], f[3])))
        faelle.append(('z%d' % i, p))
    for t, p in faelle:
        q = dict(fix); q.update(p)
        try: w = fall(q, satz[0], satz[1], dauer)
        except Exception as x: print('Ausnahme', name, t, x); continue
        T.append(t); W.append(w)
    return T, W
def stat(D, k):
    """Kennwert über Ereignisse: typ, 95 %, ungünstigste Ziehung, ungünstigster Eckfall (Wert, Ereignis)"""
    lo = k.endswith('|min'); best = {}
    for n, (T, W) in D.items():
        zt = [w[k] for t, w in zip(T, W) if t[0] == 'z' and not w['fehler'] and k in w]; ec = [w[k] for t, w in zip(T, W) if t[0] != 'z' and t != 'typ' and not w['fehler'] and k in w]; ty = [w[k] for t, w in zip(T, W) if t == 'typ' and not w['fehler'] and k in w]; c = {}
        if ty: c['typ'] = ty[0]
        if zt: c['p95'] = float(np.percentile(zt, 5 if lo else 95)); c['zieh'] = min(zt) if lo else max(zt)
        if ec: c['eck'] = min(ec) if lo else max(ec)
        for q, v in c.items():
            if q not in best or (v < best[q][0] if lo else v > best[q][0]): best[q] = (v, n)
    return best
def kn(e): return e.replace('Kurzschluss ', 'KS ').replace('Systembus, Motion ', 'SYS ').replace('Rückspeisung', 'Rück').replace('Wackelkontakt, Bus 8 V tiefer', 'Wackel').replace('Akkuzuleitung', 'Akku').replace('Unterbrechung Akkuleitung 50 A', 'Unterbr').replace('ohne Wandler', 'oW').replace('ohne Antriebe', 'oA').replace('Armkabel', 'Arm').replace('J3/J4 Klemme', 'J3').replace('J3 aus 45 A', 'J3-45')
def mark(k, v):
    g = GRENZ[k]; lo = k.endswith('|min'); return '!!' if (v < g if lo else v > g) else (' !' if (v < .9 * g if lo else v > .9 * g) else 'ok')
def zeige(R_, keys=None, aus=sys.stdout, nur=False):
    for k in keys or GRENZ:
        Z = []
        for nm, D in R_.items():
            b = stat(D, k); m = ''.join(mark(k, b[q][0]) if q in b else '--' for q in ('typ', 'zieh', 'eck')); Z.append((nm, b, m))
        if nur and all('!' not in m for _, _, m in Z): continue
        print('%-16s Grenze %6.1f' % (k, GRENZ[k]), file=aus)
        for nm, b, m in Z: print('    %-30s %s  %s' % (nm[:30], ' | '.join('%s %7.2f (%s)' % (q, b[q][0], kn(b[q][1])[:15]) for q in ('typ', 'p95', 'zieh', 'eck') if q in b), m), file=aus)
if __name__ == '__main__':
    from LA2_saetze import SAETZE
    name, N, teil = sys.argv[1], int(sys.argv[2]), sys.argv[3]; a, b = map(int, teil.split('/')); nm = (sys.argv[4:] or list(ER))[a::b]; D = {}; t0 = time.time()
    for n_ in nm: T, W = reihe2(n_, SAETZE[name], N); D[n_] = dict(T=T, W=[{k: float('%.5g' % v) for k, v in w.items()} for w in W]); json.dump(dict(satz=str(SAETZE[name]), N=N, erg=D), open(WK + 'voll_%s_%d.json' % (name, a), 'w'))
    print(name, teil, '%.0f s' % (time.time() - t0), 'ohne Lösung', sum(w['fehler'] > 0 for d in D.values() for w in d['W']))
