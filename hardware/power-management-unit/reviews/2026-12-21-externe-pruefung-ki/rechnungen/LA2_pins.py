#!/usr/bin/python3.12
"""LA2: Spannungen unmittelbar an den Anschlüssen von U1, U2 und U11 hinter Vorwiderständen, Kondensatoren und Klemmdioden; gespeist mit den Verläufen aus LA2_pmu (Rückwirkung auf den Leistungskreis vernachlässigt: höchstens einige Ampere gegen hundert)."""
import ctypes, numpy as np
from LA2_netz import LIB, PD, PI, c_d, c_i, ceff
def pinnetz(t, W, namen, R, C, D, J=(), unter=2, start=None):
    """W: dict Name -> Verlauf; R: (a, b, Ohm); C: (a, b, F); D: (a, b, V0, Rs) leitet von a nach b; J: (Knoten, A) fließt aus dem Knoten in den Baustein"""
    q = list(W); ix = {k: i for i, k in enumerate(namen)}; ix.update({k: 1000 + i for i, k in enumerate(q)}); ix['0'] = -1; n = len(namen)
    w = np.ascontiguousarray(np.array([W[k] for k in q]).T, float); X = np.zeros((len(t), n)); X[0] = [start.get(k, 0.) if start else 0. for k in namen]
    f = lambda x, z: np.ascontiguousarray(np.array(x if len(x) else [0] * z)); i_ = lambda L: np.ascontiguousarray(np.array([[ix[a[0]], ix[a[1]]] for a in L] or [[0, 0]], dtype=np.int32)); p = lambda a, T: a.ctypes.data_as(T)
    Ri, Ci, Di = i_(R), i_(C), i_(D); g = np.array([1 / x[2] for x in R] or [0.]); c = np.array([x[2] for x in C] or [0.]); d = np.array([x[2:4] for x in D] or [[0., 1.]], dtype=float); jk = np.array([ix[x[0]] for x in J] or [0], dtype=np.int32); jw = np.array([x[1] for x in J] or [0.]); tt = np.ascontiguousarray(t, float)
    e = LIB.la2_pin(n, len(t), len(q), len(R), len(C), len(D), len(J), p(Ri, PI), p(g, PD), p(Ci, PI), p(c, PD), p(Di, PI), p(d, PD), p(jk, PI), p(jw, PD), p(tt, PD), p(w, PD), unter, p(X, PD))
    if e: raise RuntimeError('Anschlussnetz Fehler %d' % e)
    return {k: X[:, i] for i, k in enumerate(namen)}
KLEIN = (.42, 1.1)     # BAT46W: 0,42 V + 1,1 Ohm (0,45 V bei 10 mA, 1,0 V bei 250 bis 500 mA)
KRAFT = (.50, .045)    # PMEG10020ELR
# Netz an U1: CS- über Rn (Klemme Dn); CS+ über R21 (Klemme Dp unmittelbar am Anschluss); ISCP über R23a (Klemme Di1 am Mittelpunkt) und R23b. CS+ und ISCP haben getrennte Vorwiderstände, weil der
# Strommessverstärker durch R21 einen Strom U(RSH)/R21 zieht, der sonst die Kurzschlussschwelle verschöbe. Netz an U2: CS- über Rn2 mit Cn2 nach Masse; ISCP-Zweig über eigenes Rk2/Ck2, danach R32; CS+ über eigenes Rs2/Cs2, danach R30, C11 an CS-.
STDP = dict(Rvs=.02, Cvs=0., Dvs=None, Dvsk=None, Rn=.05, Dn=None, Cn=0., Dp=None, R21=49.9, C4=1e-9, R23a=.05, R23b=3650., Di1=None, C5=1e-9, Rc=.05, Dc=None, Cc=0., Rn2=.05, Dn2=None, Cn2=0., Rk2=.05, Ck2=0., Rs2=.05, Cs2=0., Dp2=None, R30=100., C11=1e-9, R32=2740., C12=1e-9, Ri=10., Civ=10e-9, Cid=100e-9, Cic=0., Di=None, Iq=.8e-3, R30U=0., C300=0., Rt2=1e-3, Rt1=1e-3)
def pins(s, **kw):
    """s: Spur aus Netz.lauf(ndump=...); Rückgabe: Kennwerte der Anschlüsse"""
    P = dict(STDP); assert not set(kw) - set(P), set(kw) - set(P); P.update(kw); t = s['t']; csp = s['U1.CS-'] + s['SH1']; W = dict(vs=s['U1.VS'], out=s['U1.A'], csn=s['U1.CS-'], csp=csp, c=s['U1.C']); st = dict(VS=s['U1.VS'][0], CSN=s['U1.CS-'][0], CSP=csp[0], ISCP=csp[0], C=s['U1.C'][0], KI=csp[0])
    R = [('vs', 'VS', P['Rvs']), ('csn', 'CSN', P['Rn']), ('csp', 'CSP', P['R21']), ('csp', 'KI', P['R23a']), ('KI', 'ISCP', P['R23b']), ('c', 'C', P['Rc'])]; C = [('VS', '0', P['Cvs'] + 1e-11), ('CSN', '0', P['Cn'] + 1e-11), ('CSP', 'CSN', P['C4']), ('ISCP', 'CSN', P['C5']), ('C', '0', P['Cc'] + 1e-11), ('KI', '0', 1e-11)]; D = []
    if P['Dvs']: D.append(('out', 'VS') + P['Dvs'])
    for k, n in (('Dvsk', 'VS'), ('Dn', 'CSN'), ('Dp', 'CSP'), ('Di1', 'KI'), ('Dc', 'C')):
        if P[k]: D.append(('0', n) + P[k])
    x = pinnetz(t, W, ['VS', 'CSN', 'CSP', 'ISCP', 'C', 'KI'], R, C, D, [('VS', P['Iq'])], start=st); e = {}
    def mm(k, v): e[k + '|min'] = float(v.min()); e[k + '|max'] = float(v.max())
    mm('U1.VS', x['VS']); mm('U1.CS-', x['CSN']); mm('U1.CS+', x['CSP']); mm('U1.ISCP', x['ISCP']); mm('U1.C', x['C']); e['U1.C-A|max'] = float((x['C'] - W['out']).max()); d = x['CSP'] - x['CSN']; e['U1.CSD|abs'] = float(abs(d).max()); d = x['ISCP'] - x['CSN']; e['U1.ISCPD|abs'] = float(abs(d).max())
    mm('U1.OUT-VS', W['out'] - x['VS']); mm('U1.CAP-OUT', x['VS'] + 13.2 - W['out']); dt = np.diff(t, prepend=t[0]); e['tpor'] = float(dt[x['VS'] < 2.45].sum()); e['I CS+'] = float(abs((csp - x['CSP']) / P['R21']).max()); e['I CS- Klemme'] = float(max(0, ((x['CSN'] - W['csn']) / P['Rn']).max()))
    # U2
    c2 = s['U2.CS-']; p2 = c2 + s['SH2']; W2 = dict(csn=c2, csp=p2); D2 = [('0', n) + P[k] for k, n in (('Dn2', 'CSN'), ('Dp2', 'CSP')) if P[k]]
    y = pinnetz(t, W2, ['CSN', 'CSP', 'ISCP', 'KI', 'KS', 'TN', 'TP'], [('csn', 'TN', P['Rt2']), ('csp', 'TP', P['Rt2']), ('TN', 'CSN', P['Rn2']), ('TP', 'KI', P['Rk2']), ('TP', 'KS', P['Rs2']), ('KS', 'CSP', P['R30']), ('KI', 'ISCP', P['R32'])], [('CSN', '0', P['Cn2'] + 1e-11), ('KI', '0', P['Ck2'] + 1e-11), ('KS', '0', P['Cs2'] + 1e-11), ('CSP', 'CSN', P['C11']), ('ISCP', 'CSN', P['C12'])], D2, start=dict(CSN=c2[0], CSP=p2[0], ISCP=p2[0], KI=p2[0], KS=p2[0], TN=c2[0], TP=p2[0]))
    mm('U2.CS-', y['CSN']); mm('U2.CS+', y['CSP']); mm('U2.ISCP', y['ISCP']); e['U2.CSD|abs'] = float(abs(y['CSP'] - y['CSN']).max()); e['U2.I CS+'] = float(((np.abs(y['KS'] - y['CSN']) - .3).clip(0) / P['R30']).max()); d = y['ISCP'] - y['CSN']; e['U2.ISCPD|max'] = float(d.max()); mm('U2.CS-SRC', y['CSN'] - s['U2.SRC'])
    for z in (33e-9, 100e-9):
        for n in ('CSN', 'CSP', 'ISCP'): v = y[n]; e['U2.%s|s%d' % (n, z * 1e9)] = float(np.abs(v - np.interp(t - z, t, v)).max() / z * 1e-6)
    # Dauer, in der die Kurzschlussschwelle von U2 (43 mV) am Anschluss überschritten ist, ohne dass im Nebenwiderstand der Ansprechstrom fließt
    e['U2.Fehlansprechen'] = float(dt[(d > .043) & (s['i_RS2'] * .5e-3 < .040)].sum()) if 'i_RS2' in s else 0.
    if P['R30U'] > 0: z = pinnetz(t, dict(b=s['U30.IN']), ['X'], [('b', 'X', P['R30U'])], [('X', '0', P['C300'])], [], start=dict(X=s['U30.IN'][0])); mm('U30.IN', z['X'])
    # U11: IN+ über R223 an RSH1.2, IN- über R224 an RSH1.3, VBUS über R225 am Eingang; Masse wie U1 angenommen
    D3 = [('0', n) + P['Di'] for n in ('INP', 'INN', 'VB')] if P['Di'] else []
    z = pinnetz(t, dict(csn=W['csn'], csp=csp, vb=s['U1.VS']), ['INP', 'INN', 'VB'], [('csp', 'INP', P['Ri']), ('csn', 'INN', P['Ri']), ('vb', 'VB', P['Ri'])], [('INP', 'INN', P['Cid']), ('VB', '0', P['Civ']), ('INP', '0', P['Cic'] + 1e-11), ('INN', '0', P['Cic'] + 1e-11)], D3, start=dict(INP=csp[0], INN=W['csn'][0], VB=s['U1.VS'][0]))
    v = np.minimum(np.minimum(z['INP'], z['INN']), z['VB']); e['U11.IN|min'] = float(v.min()); e['U11.IN|max'] = float(max(q.max() for q in z.values()))
    # Strom in den Eingang von U11, wenn dessen innere Diode bei 0,6 V leitet
    e['U11.I'] = float(max(0., (-.6 - np.minimum(s['U1.CS-'], s['U1.VS']).min()) / P['Ri'])); return e
