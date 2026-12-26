#!/usr/bin/python3.12
"""LA2: Erwärmung und SOA von Q7/Q8 (und Q1-Q3) beim Abschalten eines harten Kurzschlusses, heute und mit Satz K; dazu Nebenrechnungen zum Elko (Entladezeit, Ladevorgang an der 1-A-Quelle, Wechselstromanteil)"""
from LA2_voll import *; from LA2_saetze import *; from LA2_langsam import TY, KU
def dT(typ, t, P):
    r, tau, _ = TY[typ]['fo']; x = np.zeros(len(r)); m = 0.
    for i in range(1, len(t)):
        h = t[i] - t[i - 1]; a = np.exp(-h / tau); x = x * a + r * (1 - a) * .5 * (P[i] + P[i - 1]); m = max(m, x.sum())
    return m
def soa(typ, v, i, k='10us'):
    q = KU[typ + '_SOA_' + k]; q = np.array(q); q = q[np.argsort(q[:, 0])]; g = np.exp(np.interp(np.log(np.maximum(v, 1.)), np.log(q[:, 0]), np.log(q[:, 1]))); m = v > 5; return float((i[m] / g[m]).max()) if m.any() else 0.
print('SOA-Linie 10 µs bei 42/50/60/100 V [A]:', {t: [round(1 / soa(t, np.array([v, v]), np.array([1., 1.]))) for v in (42., 50., 60., 99.)] for t in ('ASE14', 'ASF10', 'ASE10')})
for ev in ('Kurzschluss J3/J4 Klemme', 'Kurzschluss J3 aus 45 A', 'Kurzschluss Armkabel 0.3 m', 'Kurzschluss J8'):
    for nm, s in (('heute', {}), ('K', K)):
        Z = []
        f, d, z = ER[ev]; rng = np.random.default_rng(7); F = [('typ', {})] + [(k, ECKEN[k]) for k in ('KS_HART/typ', 'KS_HART/schnell', 'KS_HART/langsam')]
        for i in range(30):
            p = ziehung(rng); [p.update(g[0](math.exp(dreieck(rng.random(), math.log(g[1]), math.log(g[2]), math.log(g[3]))))) for g in z.values()]; F.append(('z', p))
        for k, p in F:
            q = dict(f); q.update(p); e = rechne(q, s, d, ndump=6000); w = e['spur']; v = np.maximum(w['U2.CS-SRC'], 0); i = np.maximum(np.maximum(w['i_Q7D'], w['i_Q8D']), 0); Z.append((i.max(), v.max(), 1e3 * np.trapz(v * i, w['t']), soa('ASE14', v, i), dT('ASE14', w['t'], v * i)))
        a = np.array(Z); print('%-28s %-6s Q7/Q8 je FET: I typ %.0f max %.0f A | E typ %.1f max %.1f mJ | SOA (10-µs-Linie) typ %.2f, Ziehungen max %.2f, Ecke max %.2f | Erwärmung typ %.0f, max %.0f K' % (ev, nm, a[0, 0], a[:, 0].max(), a[0, 2], a[:, 2].max(), a[0, 3], a[4:, 3].max(), a[1:4, 3].max(), a[0, 4], a[:, 4].max()))
for nm, s in (('heute', {}), ('K', K)):
    for ev in ('Kurzschluss Systembus, Motion ein', 'Kurzschluss Systembus, Motion aus'):
        Z = []
        for k in (None, 'KS_HART/typ', 'KS_HART/schnell', 'KS_HART/langsam'):
            q = dict(ER[ev][0]); q.update(ECKEN[k] if k else {}); e = rechne(q, s, 40e-6, ndump=6000); w = e['spur']; ty = 'ASE10' if s else 'ASF10'; i = np.maximum(w['i_Q1D'], 0) / 3; v = np.maximum(w['J1'] - w['U1.A'], 0); Z.append((i.max(), 1e3 * np.trapz(v * i, w['t']), soa(ty, v, i), dT(ty, w['t'], v * i)))
        a = np.array(Z); print('%-34s %-6s Q1-Q3 je FET (gleich verteilt): I typ %.0f max %.0f A | E typ %.0f max %.0f mJ | SOA typ %.2f max %.2f | Erwärmung typ %.0f max %.0f K' % (ev, nm, a[0, 0], a[:, 0].max(), a[0, 1], a[:, 1].max(), a[0, 2], a[:, 2].max(), a[0, 3], a[:, 3].max()))
print('Elko-Nebenrechnungen')
C = 232e-6; Rt = 1 / (2 / 412e3 + 1 / 207.04e3 + 1 / 210.09e3 + 1 / 100e3 + 1 / 1e6 + 1 / 236e3); print('  Ableitwiderstand am Systembus rund %.0f kOhm, Zeitkonstante heute (14 µF) %.1f s, mit Elko %.1f s; von 22,6 V auf 5 V %.0f s' % (Rt / 1e3, 14e-6 * Rt, C * Rt, C * Rt * math.log(22.6 / 5)))
print('  Prüfschritt T2 mit 1-A-Quelle: Ladezeit %.1f ms, Energie im Schalter höchstens %.2f J (SOA-Stützpunkt 42 V/1 A/100 ms = 4,2 J)' % (1e3 * C * 42, .5 * C * 42 ** 2))
f = 20e3; Zc = 40e-3 + 1 / (2j * math.pi * f * 220e-6) + 2j * math.pi * f * 80e-9; Zm = 1 / (2 / (20e-3 + 1 / (2j * math.pi * f * 470e-6) + 2j * math.pi * f * 12e-9)); print('  Anteil des Elkos am Wechselstrom des Motion-Busses bei 20 kHz: %.0f %%' % (100 * abs(Zm / (Zm + Zc))))
