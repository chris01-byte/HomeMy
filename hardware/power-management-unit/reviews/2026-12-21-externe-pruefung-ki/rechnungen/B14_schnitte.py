#!/usr/bin/python3.12
"""B14: Querschnittstabelle des 50-A-Pfads. Zwei unabhängige Maße je Netz:
 a) gerade Schnitte quer zum Strom: Kupferbreite je Lage (Bohrungen abgezogen), Stromanteil je Lage aus dem Feld,
 b) Querschnitt entlang der Äquipotentiallinien (Ko-Flächenformel): kleinster Gesamtquerschnitt A_eq zwischen den Anschlüssen.
Bewertung: IPC-2221 (außen k=0,048), IPC-2152 als öffentlich verbreitete Kurvenanpassung an das Universaldiagramm (Normtext lag nicht vor) A=(117,555*dT^-0,913+1,15)*I^(0,84*dT^-0,108+1,159) mil²."""
import pickle, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from B14_mehrnetz import *
from B14_waerme import pad
from scipy.optimize import brentq
G = lade()
I0 = 50.0
MIL2 = 6.4516e-4                       # mm² je mil²
def dT_2221(I, A, k): return (I / (k * (A / MIL2) ** 0.725)) ** (1 / 0.44)
def A_2152(I, dT): return (117.555 * dT ** -0.913 + 1.15) * I ** (0.84 * dT ** -0.108 + 1.159) * MIL2
def dT_2152(I, A):
    f = lambda d: A_2152(I, d) - A
    return float('nan') if f(1) < 0 else (brentq(f, 1, 2000) if f(2000) < 0 else 2000.)
D = [str(i) for i in range(7, 14)]; S = [str(i) for i in range(2, 7)]
k = pickle.load(open(A / 'notizen/B14_daten/kette_0.25_beide.pkl', 'rb'))['erg']
BB = {'BATT_FUSED_P': (11.5, 38.5, 38.5, 68.5), 'BATT_SENSED_P': (37.5, 18.5, 64.5, 92.5), 'MAIN_COMMON': (63.5, 18.5, 86.5, 92.5),
      'SYS_BUS_P': (85.5, 18.5, 123.5, 92.5), 'MOTION_SENSED_P': (126.5, 23.5, 159.5, 84.5), 'MOTION_COMMON': (158.5, 23.5, 181.5, 84.5), 'MOTION_BUS_P': (180.5, 6.5, 262.5, 92.5)}
def teile(a):
    if a[0] == 'J': return [('huelse', a, None)]
    if a[0] == 'R': return [('F', pad(G, 'RSH' + a[1], ['1'] if a[2] == 'a' else ['4']))]
    return [('F', pad(G, 'Q' + a[1:], D if a[0] == 'D' else S))]
SCHN = {'BATT_FUSED_P': [('x', 25.5), ('x', 27.5), ('x', 28.5), ('x', 29.5)], 'BATT_SENSED_P': [('x', 40.5), ('x', 41.5), ('x', 43), ('x', 45), ('x', 47), ('x', 52), ('x', 53.5)],
        'MAIN_COMMON': [('x', 66.5), ('x', 68), ('x', 72), ('x', 77), ('x', 82), ('x', 83)], 'SYS_BUS_P': [('x', 96), ('x', 101), ('x', 109), ('x', 113), ('x', 117), ('x', 118.5), ('x', 119.5)],
        'MOTION_SENSED_P': [('x', 130.5), ('x', 131.5), ('x', 133), ('x', 137), ('x', 145), ('x', 147), ('x', 148.5)], 'MOTION_COMMON': [('x', 161.5), ('x', 163), ('x', 169), ('x', 175), ('x', 178)],
        'MOTION_BUS_P': [('x', 192), ('x', 200), ('x', 205), ('x', 212), ('y', 41), ('x', 215), ('x', 230)]}
print('%-16s %-8s %28s %28s %10s %8s %9s %9s' % ('Netz', 'Schnitt', 'F Strom/Breite/J', 'B Strom/Breite/J', 'A mm²', 'J mittel', 'dT 2221', 'dT 2152'))
aus = {}
for net, e in k.items():
    n = Mehrnetz(G, [net], *BB[net], 0.25)
    an = list(e['strom'])
    for a in an: n.kontakt(a, [x if x[0] == 'huelse' else (net, x[0], x[1]) for x in teile(a)])
    n.loese({a: e['strom'][a] for a in an[:-1]}, an[-1])
    for ax, w in SCHN[net]:
        z = {l: n.schnitt(net, l, ax, w) for l in ('F', 'B')}
        Q = sum(z[l][1] * T_CU[l] * 1e3 for l in z); I = sum(abs(z[l][0]) for l in z)
        print('%-16s %s=%-6g %s %s %8.2f %8.1f %8.0f %8.0f' % (net, ax, w, *['%7.1f A %6.1f mm %5.1f' % (abs(z[l][0]), z[l][1], abs(z[l][0]) / max(z[l][1] * T_CU[l] * 1e3, 1e-9)) for l in ('F', 'B')], Q, I / Q, dT_2221(I, Q, 0.048), dT_2152(I, Q)))
    # Äquipotentialquerschnitt: A(phi) = d/dphi  Summe t |grad phi| dA
    V = n.V; g = {}
    vals, gew = [], []
    for (nn, l), c in n.c.items():
        i = n.idx[nn, l]; U = np.where(i >= 0, V[np.maximum(i, 0)], np.nan)
        J = n.dichte(nn, l)                 # A/mm²
        E = J * 1e6 * RHO20                 # V/m
        dA = c * (n.h * 1e-3) ** 2
        m = np.isfinite(U) & np.isfinite(E)
        vals.append(U[m]); gew.append((n.t[l] * E * dA)[m])       # t·|grad|·dA  [m · V/m · m² = V·m²]
    vals = np.concatenate(vals); gew = np.concatenate(gew)
    lo, hi = np.nanmin(vals), np.nanmax(vals)
    nb = 40; H, kanten = np.histogram(vals, nb, (lo, hi), weights=gew)
    Aeq = H / (kanten[1] - kanten[0]) * 1e6      # mm²
    kk = np.argsort(Aeq[1:-1])[:3] + 1
    print('   Äquipotentialquerschnitt (mm²): kleinste Werte %s bei %s %% des Spannungsabfalls; Mittel %.2f' % (np.round(Aeq[kk], 2), np.round((kanten[kk] - lo) / (hi - lo) * 100), Aeq[1:-1].mean()))
    pi = {}
    for q in n.huelsen:
        if q['art'] == 'pad' and q['ref'][0] == 'J' and q['ref'] in ('J1', 'J3', 'J5'):
            # Strom in F und B aus dem Stift: Summe der Ringströme je Lage
            pi[q['ref'] + '.' + q['nr']] = q
    if pi:
        Ir, Jr, st = n.Ir, n.Jr, n.strom
        for nm, q in sorted(pi.items()):
            s = {}
            for l in ('F', 'B'):
                kn = q['knoten'][l]
                m = (Ir == kn) & (Jr < n.n_zell); s[l] = float(st[m].sum())
            print('      Stift %s: F %.2f A, B %.2f A, zusammen %.2f A' % (nm, s['F'], s['B'], s['F'] + s['B']))
