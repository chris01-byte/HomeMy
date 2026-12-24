#!/usr/bin/python3.12
"""Erwärmung der Platine im Dauerbetrieb, Abschätzung (Rest von A3-31, Entscheidung E1).

Aufruf:  /usr/bin/python3.12 a3_erwaermung.py <kicad-ordner> <ausgabe.json>
         /usr/bin/python3.12 a3_erwaermung.py <kicad-ordner> - --selbsttest

Wärmequellen bei 50 A durch den ganzen Hauptpfad (je Arm 25 A):
- Kupferverluste je Zelle aus a3_stromverteilung.py (bei 20 °C, hier mit 0,393 %/K auf die örtliche Temperatur
  umgerechnet),
- Messwiderstände RSH1/RSH2 (0,5 mOhm), je zur Hälfte auf die beiden Kraftpads,
- MOSFETs Q1–Q10 mit dem Durchlasswiderstand bei 100 °C, auf die Kühlfahne (Pad 13).

Wärmemodell: vier Kupferlagen mit 1-mm-Zellen. Die Querleitung je Zelle stammt aus dem 0,05-mm-Raster allen
Kupfers der Lage und wird auf zwei Arten zusammengefasst: ungünstig (Reihen aus hintereinanderliegenden
Pixeln, eine Lücke sperrt die ganze Reihe) und günstig (Spalten als Ganzes hintereinander). Die Wahrheit
liegt dazwischen. Zwischen den Lagen leiten das Basismaterial und die Hülsen der Vias und Bohrungen. Ober- und
Unterseite geben Wärme mit einem festen Übergangswert an die Luft ab; Kabel, Klemmen, Bauteilkörper und das
Gehäuse sind nicht enthalten.
"""
import json
import math
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

K_CU, K_FR4 = 390.0, 0.3                      # W/(m K)
ALPHA = 0.00393                               # 1/K, Kupfer
T_LAGE = (70e-6, 35e-6, 35e-6, 70e-6)
DZ = (0.2025e-3, 1.125e-3, 0.2025e-3)         # Abstand der Lagen F–In1, In1–In2, In2–B
FR4_ANTEIL = 0.4e-3                           # Basismaterial, das je Lage quer mitleitet
ZELLE = 1e-3                                  # m
HUELSE = 25e-6


def loese(gx, gy, gv, h, p_fest, p_cu20, t_umg):
    """Stationäre Übertemperatur je Lage und Zelle.

    gx, gy  (4, ny, nx)  Querleitwert der Zelle in W/K (je Quadrat)
    gv      (3, ny, nx)  Leitwert zur nächsten Lage in W/K
    h       W/(m² K) an Ober- und Unterseite
    p_fest  (4, ny, nx)  temperaturunabhängige Quellen in W
    p_cu20  (4, ny, nx)  Kupferverlust bei 20 °C in W; wächst mit ALPHA je Kelvin
    """
    nl, ny, nx = gx.shape
    idx = np.arange(nl * ny * nx).reshape(nl, ny, nx)
    r, c, v = [], [], []

    def kante(a, b, g):
        a, b, g = a.ravel(), b.ravel(), g.ravel()
        r.extend([a, b, a, b])
        c.extend([a, b, b, a])
        v.extend([g, g, -g, -g])

    reihe = lambda g1, g2: 2 * g1 * g2 / (g1 + g2)                # noqa: E731  zwei halbe Zellen hintereinander
    kante(idx[:, :, :-1], idx[:, :, 1:], reihe(gx[:, :, :-1], gx[:, :, 1:]))
    kante(idx[:, :-1, :], idx[:, 1:, :], reihe(gy[:, :-1, :], gy[:, 1:, :]))
    kante(idx[:-1], idx[1:], gv)
    diag = np.zeros((nl, ny, nx))
    diag[0] += h * ZELLE**2
    diag[-1] += h * ZELLE**2
    diag -= ALPHA * p_cu20
    n = idx.size
    G = sp.coo_matrix((np.concatenate(v), (np.concatenate(r), np.concatenate(c))), shape=(n, n)).tocsr() + sp.diags(diag.ravel())
    rhs = p_fest + p_cu20 * (1 + ALPHA * (t_umg - 20.0))
    dT = spl.spsolve(G.tocsc(), rhs.ravel()).reshape(nl, ny, nx)
    p_ein = float((p_fest + p_cu20 * (1 + ALPHA * (t_umg + dT - 20.0))).sum())
    p_aus = float(h * ZELLE**2 * (dT[0].sum() + dT[-1].sum()))
    return dT, p_ein, p_aus


def selbsttest():
    ok = True
    # 1) gleichmäßige Platte, gleichmäßige Quelle oben: quer fließt nichts, Lösung ist die Viererkette durch die Dicke
    ny, nx, h, q = 12, 9, 10.0, 2e-5
    gx = np.full((4, ny, nx), 0.02)
    gv = np.stack([np.full((ny, nx), g) for g in (1.5e-3, 2.7e-4, 1.5e-3)])
    p = np.zeros((4, ny, nx))
    p[0] = q
    dT, pe, pa = loese(gx, gx, gv, h, p, np.zeros_like(p), 25.0)
    A = np.zeros((4, 4))
    for i, g in enumerate((1.5e-3, 2.7e-4, 1.5e-3)):
        A[i, i] += g
        A[i + 1, i + 1] += g
        A[i, i + 1] -= g
        A[i + 1, i] -= g
    A[0, 0] += h * ZELLE**2
    A[3, 3] += h * ZELLE**2
    soll = np.linalg.solve(A, [q, 0, 0, 0])
    f1 = float(np.abs(dT - soll[:, None, None]).max() / soll.max())
    print(f'Selbsttest 1 (Schichtfolge):  größte Abweichung {f1:.1e}, Bilanz {pe:.6f} W ein / {pa:.6f} W aus')
    ok &= f1 < 1e-9 and abs(pe - pa) < 1e-9 * pe
    # 2) Kühlrippe: Wärme an der linken Kante, Lagen fest gekoppelt; T(x) = P/(b*sqrt(2hS)) * cosh((L-x)/l)/sinh(L/l)
    ny, nx, h, P = 6, 200, 10.0, 0.5
    S = sum(K_CU * t for t in T_LAGE)
    gx = np.stack([np.full((ny, nx), K_CU * t) for t in T_LAGE])
    gv = np.full((3, ny, nx), 50.0)
    p = np.zeros((4, ny, nx))
    p[:, :, 0] = P / (4 * ny)
    dT, pe, pa = loese(gx, gx, gv, h, p, np.zeros_like(p), 25.0)
    lam, L, b = math.sqrt(S / (2 * h)), nx * ZELLE, ny * ZELLE
    x = (np.arange(nx) + 0.5) * ZELLE
    soll = P / (b * math.sqrt(2 * h * S)) * np.cosh((L - x) / lam) / math.sinh(L / lam)
    f2 = float(np.abs(dT[0, 0] - soll).max() / soll.max())
    print(f'Selbsttest 2 (Kühlrippe):     größte Abweichung {f2:.1e}, Eindringtiefe {lam * 1e3:.1f} mm, Bilanz {pe:.6f} / {pa:.6f} W')
    ok &= f2 < 0.01 and abs(pe - pa) < 1e-9 * pe
    # 3) Kupferverlust wächst mit der Temperatur: gleichmäßige Platte, Lösung dT = q(1+a(Tu-20)) / (2h A - a q) je Säule
    ny, nx, h, q = 5, 5, 10.0, 4e-6
    gx = np.full((4, ny, nx), 0.02)
    gv = np.full((3, ny, nx), 50.0)
    pc = np.full((4, ny, nx), q)
    dT, pe, pa = loese(gx, gx, gv, h, np.zeros_like(pc), pc, 40.0)
    soll = 4 * q * (1 + ALPHA * 20.0) / (2 * h * ZELLE**2 - ALPHA * 4 * q)
    f3 = float(np.abs(dT - soll).max() / soll)
    print(f'Selbsttest 3 (Kupfer wärmer): größte Abweichung {f3:.1e}, Bilanz {pe:.6f} / {pa:.6f} W')
    ok &= f3 < 1e-4 and abs(pe - pa) < 1e-9 * pe
    print('Selbsttest', 'bestanden' if ok else 'NICHT bestanden')
    return ok


def main():
    import pcbnew
    import a3_stromverteilung as S                                 # lädt die Platine aus sys.argv[1]

    NY, NX, B = 260, 280, int(round(ZELLE * 1e3 / S.FEIN))
    I0 = 50.0
    # --- Kupferverluste bei 20 °C -------------------------------------------------------------------------------
    p_cu = np.zeros((4, NY, NX))
    lagen = [ln for ln, _, _ in S.LAYERS]
    grob = lambda m: m.reshape(NY, S.NY // NY, NX, S.NX // NX).sum(axis=(1, 3))      # noqa: E731
    verlust = {}
    for name, netze, quellen, senken in S.abschnitte(I0):
        m = S.Modell(netze)
        strom = {}
        for tn, zellen, lg, i in quellen + senken:
            m.anschluss(tn, zellen, lg)
            strom[tn] = i
        _, P, getrennt = m.loese(strom, senken[0][0])
        assert not getrennt, (name, getrennt)
        karte = m.verlustkarte()
        for ln, k in karte.items():
            p_cu[lagen.index(ln)] += grob(k)
        verlust[name.split()[0]] = round(P, 3)
        print(f'{name:34s} {P:.3f} W', flush=True)
    print(f'Kupfer bei 20 °C: {sum(verlust.values()):.3f} W, davon in Zellen {p_cu.sum():.3f} W', flush=True)
    # --- Bauteile -----------------------------------------------------------------------------------------------
    p_bt = np.zeros((4, NY, NX))
    bauteile = {}

    def quelle(ref, pads, watt):
        z = {(y // (S.NY // NY), x // (S.NX // NX)) for y, x in S.pad_zellen(ref, pads)}
        z = [(y, x) for y, x in z if 0 <= y < NY and 0 <= x < NX]
        assert z, ref
        for y, x in z:
            p_bt[0, y, x] += watt / len(z)
        bauteile.setdefault(ref, {'verlust_w': 0.0, 'zellen': []})
        bauteile[ref]['verlust_w'] = round(bauteile[ref]['verlust_w'] + watt, 3)
        bauteile[ref]['zellen'] += z

    for ref in ('RSH1', 'RSH2'):
        for pad in ('1', '4'):
            quelle(ref, [pad], I0**2 * 0.5e-3 / 2)
    for ref in ('Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6'):
        quelle(ref, ['13'], (I0 / 3)**2 * 1.7e-3)                 # PSMN1R0-100ASF bei 100 °C
    for ref in ('Q7', 'Q8', 'Q9', 'Q10'):
        quelle(ref, ['13'], (I0 / 2)**2 * 2.2e-3)                 # PSMN1R4-100ASE bei 100 °C
    print(f'Bauteile: {p_bt.sum():.3f} W', flush=True)
    # --- Querleitung aus dem feinen Raster ------------------------------------------------------------------------
    g_ung, g_gue, anteil = [], [], []
    for (ln, lid, _), t in zip(S.LAYERS, T_LAGE):
        cu = S.kupfer_fein(lid)
        s = (cu * np.float32(K_CU * t) + np.float32(K_FR4 * FR4_ANTEIL)).reshape(NY, B, NX, B)
        r = 1.0 / s
        gx_u = (1.0 / r.sum(axis=3)).sum(axis=1)                  # Reihen hintereinander, dann nebeneinander
        gy_u = (1.0 / r.sum(axis=1)).sum(axis=2)
        gx_g = 1.0 / (1.0 / s.sum(axis=1)).sum(axis=2)            # Spalten als Ganzes hintereinander
        gy_g = 1.0 / (1.0 / s.sum(axis=3)).sum(axis=1)
        g_ung.append((gx_u.astype(float), gy_u.astype(float)))
        g_gue.append((gx_g.astype(float), gy_g.astype(float)))
        anteil.append(round(float(cu.mean()), 3))
        print(f'Lage {ln}: {anteil[-1] * 100:.0f} % Kupfer', flush=True)
    # --- Leitung zwischen den Lagen -------------------------------------------------------------------------------
    gv = np.stack([np.full((NY, NX), K_FR4 * ZELLE**2 / d) for d in DZ])
    nh = 0
    loecher = [(v.GetPosition(), S.mm(v.GetDrill())) for v in S.b.GetTracks() if v.GetClass() == 'PCB_VIA']
    loecher += [(p.GetPosition(), S.mm(p.GetDrillSize().x)) for f in S.b.GetFootprints() for p in f.Pads()
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > 0]
    for pos, dr in loecher:
        y, x = int(S.mm(pos.y) / (ZELLE * 1e3)), int(S.mm(pos.x) / (ZELLE * 1e3))
        if 0 <= y < NY and 0 <= x < NX:
            fl = math.pi * (dr * 1e-3 - HUELSE) * HUELSE
            for i, d in enumerate(DZ):
                gv[i, y, x] += K_CU * fl / d
            nh += 1
    print(f'{nh} metallisierte Bohrungen', flush=True)
    # --- Fälle ----------------------------------------------------------------------------------------------------
    orte = dict(bauteile)
    fuehler = ('Q11', 'TH20', 'TH21')           # Diode an U2 (Abschaltung in Hardware), NTC Haupt- und Motion-Schalter
    for ref in ('J1', 'J2', 'J3', 'J4', 'J5', 'J6') + fuehler:
        z = {(y // (S.NY // NY), x // (S.NX // NX)) for y, x in (S.pad_zellen(ref) if ref in fuehler else S.stifte(ref))}
        orte[ref] = {'zellen': [(y, x) for y, x in z if 0 <= y < NY and 0 <= x < NX]}
    faelle = [('üblich, ungünstige Querleitung', 10.0, 25.0, g_ung), ('üblich, günstige Querleitung', 10.0, 25.0, g_gue),
              ('eingebaut und warm, ungünstige Querleitung', 5.0, 40.0, g_ung)]
    erg = []
    for name, h, tu, g in faelle:
        gx, gy = np.stack([a for a, _ in g]), np.stack([c for _, c in g])
        dT, pe, pa = loese(gx, gy, gv, h, p_bt, p_cu, tu)
        l, y, x = np.unravel_index(np.argmax(dT), dT.shape)
        e = {'fall': name, 'h_w_m2k': h, 'umgebung_c': tu, 'verlust_w': round(pe, 2), 'abgabe_w': round(pa, 2),
             'kupferverlust_w': round(float((p_cu * (1 + ALPHA * (tu + dT - 20.0))).sum()), 2),
             'uebertemperatur_max_k': round(float(dT.max()), 1), 'temperatur_max_c': round(tu + float(dT.max()), 1),
             'ort_max_mm': [float(x) + 0.5, float(y) + 0.5], 'lage_max': lagen[l],
             'uebertemperatur_mittel_k': round(float(dT[0].mean()), 1),
             'uebertemperatur_min_k': round(float(dT.min()), 1),
             'bauteile_uebertemperatur_k': {ref: round(float(max(dT[0, yy, xx] for yy, xx in o['zellen'])), 1) for ref, o in orte.items()}}
        erg.append(e)
        print(f"{name}: {pe:.2f} W, höchste Übertemperatur {e['uebertemperatur_max_k']} K bei {e['ort_max_mm']} ({lagen[l]}), "
              f"Mittel {e['uebertemperatur_mittel_k']} K, Bilanz {pe - pa:+.1e} W", flush=True)
        print('   ' + '  '.join(f'{k} {v}' for k, v in e['bauteile_uebertemperatur_k'].items()), flush=True)
    json.dump({'gesamtstrom_a': I0, 'zelle_mm': ZELLE * 1e3, 'kupfer_w_mk': K_CU, 'basismaterial_w_mk': K_FR4,
               'kupferverlust_20c_w': verlust, 'kupferanteil_je_lage': dict(zip(lagen, anteil)),
               'bauteilverluste_w': {k: v['verlust_w'] for k, v in bauteile.items()}, 'metallisierte_bohrungen': nh,
               'faelle': erg}, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    if '--selbsttest' in sys.argv:
        sys.exit(0 if selbsttest() else 1)
    main()
