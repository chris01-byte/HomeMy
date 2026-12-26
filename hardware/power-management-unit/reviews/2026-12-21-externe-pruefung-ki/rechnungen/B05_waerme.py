#!/usr/bin/python3.12
"""B05: Wärmekopplung von Q7-Q10 zu den Fühlern Q11 (Übertemperatur an U2) und TH21 (NTC, Firmware).

Nutzt das Wärmemodell des Entwurfswerkzeugs a3_erwaermung.py (vier Kupferlagen, 1-mm-Zellen, ungünstige Querleitung, 'eingebaut': 5 W/(m2 K), 40 degC)
und rechnet Einheitsquellen: Übertemperatur an Q7, Q8, Q9, Q10, Q11, TH21, RSH2 je Watt in jedem einzelnen Bauteil (Kupferverluste als eigener Fall).
Damit lassen sich ungleiche Aufteilung und Ausfall eines MOSFET überlagern. Fehler des Modells: Übergangswert an Luft geschätzt, Kabel nicht enthalten.
Kontrolle: Die Summe für 50 A muss die Werte aus A/laeufe/erwaermung.log ergeben (Q7 65,4 K; Q11 48,8 K; TH21 50,4 K).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

A = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(A / 'kopie/a3/werkzeuge'))
sys.argv = [sys.argv[0], str(A / 'kopie/kicad_modell'), '-']
import pcbnew  # noqa: E402
import scipy.sparse as sp  # noqa: E402
import scipy.sparse.linalg as spl  # noqa: E402
import a3_erwaermung as W  # noqa: E402
import a3_stromverteilung as S  # noqa: E402

NY, NX = 260, 280
Bf = int(round(W.ZELLE * 1e3 / S.FEIN))
H = 5.0
gx, gy = [], []
for (ln, lid, _), t in zip(S.LAYERS, W.T_LAGE):
    cu = S.kupfer_fein(lid)
    s = (cu * np.float32(W.K_CU * t) + np.float32(W.K_FR4 * W.FR4_ANTEIL)).reshape(NY, Bf, NX, Bf)
    r = 1.0 / s
    gx.append((1.0 / r.sum(axis=3)).sum(axis=1).astype(float))
    gy.append((1.0 / r.sum(axis=1)).sum(axis=2).astype(float))
gx, gy = np.stack(gx), np.stack(gy)
gv = np.stack([np.full((NY, NX), W.K_FR4 * W.ZELLE**2 / d) for d in W.DZ])
loecher = [(v.GetPosition(), S.mm(v.GetDrill())) for v in S.b.GetTracks() if v.GetClass() == 'PCB_VIA']
loecher += [(p.GetPosition(), S.mm(p.GetDrillSize().x)) for f in S.b.GetFootprints() for p in f.Pads()
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > 0]
for pos, dr in loecher:
    y, x = int(S.mm(pos.y)), int(S.mm(pos.x))
    if 0 <= y < NY and 0 <= x < NX:
        fl = math.pi * (dr * 1e-3 - W.HUELSE) * W.HUELSE
        for i, d in enumerate(W.DZ):
            gv[i, y, x] += W.K_CU * fl / d
idx = np.arange(4 * NY * NX).reshape(4, NY, NX)
r_, c_, v_ = [], [], []


def kante(a, b, g):
    a, b, g = a.ravel(), b.ravel(), g.ravel()
    r_.extend([a, b, a, b])
    c_.extend([a, b, b, a])
    v_.extend([g, g, -g, -g])


reihe = lambda g1, g2: 2 * g1 * g2 / (g1 + g2)  # noqa: E731
kante(idx[:, :, :-1], idx[:, :, 1:], reihe(gx[:, :, :-1], gx[:, :, 1:]))
kante(idx[:, :-1, :], idx[:, 1:, :], reihe(gy[:, :-1, :], gy[:, 1:, :]))
kante(idx[:-1], idx[1:], gv)
diag = np.zeros((4, NY, NX))
diag[0] += H * W.ZELLE**2
diag[-1] += H * W.ZELLE**2
n = idx.size
G = (sp.coo_matrix((np.concatenate(v_), (np.concatenate(r_), np.concatenate(c_))), shape=(n, n)).tocsr() + sp.diags(diag.ravel())).tocsc()
lu = spl.splu(G, permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True))


def zellen(ref, pads=None):
    z = {(y // (S.NY // NY), x // (S.NX // NX)) for y, x in S.pad_zellen(ref, pads)}
    return [(y, x) for y, x in z if 0 <= y < NY and 0 <= x < NX]


orte = {r: zellen(r, ['13']) for r in ('Q7', 'Q8', 'Q9', 'Q10')}
orte.update({'Q11': zellen('Q11'), 'TH21': zellen('TH21'), 'RSH2': zellen('RSH2', ['1', '4'])})
quellen = ['Q7', 'Q8', 'Q9', 'Q10', 'RSH2']
R = {}
for q in quellen:
    p = np.zeros((4, NY, NX))
    for y, x in orte[q]:
        p[0, y, x] += 1.0 / len(orte[q])
    dT = lu.solve(p.ravel()).reshape(4, NY, NX)
    R[q] = {o: float(max(dT[0, y, x] for y, x in z)) for o, z in orte.items()}
json.dump(R, open(Path(__file__).with_suffix('.json'), 'w'), indent=1)
print('Übertemperatur in K je W (eingebaut, 5 W/m2K):')
print('  Quelle   ' + ''.join('%8s' % o for o in orte))
for q in quellen:
    print('  %-8s ' % q + ''.join('%8.2f' % R[q][o] for o in orte))
