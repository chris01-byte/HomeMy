#!/usr/bin/python3.12
"""Kleine Abgänge der Platine: Widerstand, Stromdichte und Erwärmung der Zweignetze.

Aufruf:  /usr/bin/python3.12 werkzeuge/a4_zweignetze.py   (braucht pcbnew, numpy, scipy; rechnet die Wege gleichzeitig, rund eine Minute)

Die Mindestbreiten in KiCad gelten nur für die Netze der Klassen PWR_*. Dieses Skript rechnet deshalb die übrigen
Leistungswege mit ihrem Planstrom nach. Es benutzt dieselben Modelle wie die Hauptpfade: Stromverteilung mit
0,2-mm-Zellen (a3_stromverteilung.py) und Wärmebild mit 1-mm-Zellen (a3_erwaermung.py, ungünstige Querleitung,
5 W/(m² K), 40 °C, alle Abgänge zugleich, ohne die Wärme der Hauptpfade).
Kriterium: höchstens 20 K Übertemperatur allein durch die Abgänge. Rückgabewert 1, wenn es verletzt ist.
"""
import json
import math
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
A4 = HIER.parent
sys.path.insert(0, str(A4.parent / 'rev-a3-layout-280x260' / 'werkzeuge'))
AUS = A4 / 'reports' / '2026-12-24-a4-zweignetze.json'
sys.argv = [sys.argv[0], str(A4 / 'kicad'), str(AUS)]
import a3_stromverteilung as S                                   # noqa: E402  lädt die Platine aus sys.argv[1]
import a3_erwaermung as W                                        # noqa: E402
import pcbnew                                                    # noqa: E402

GRENZE_K = 20.0
ALLE = ('F', 'I1', 'I2', 'B')


def st(ref, i):
    return ref, S.stifte(ref), ALLE, i


def pad(ref, net, i):
    return ref, S.pad_zellen(ref, net=net), ('F',), i


def nt(ref, seite, i):
    return ref, S.nt_streifen(ref, seite), ALLE, i


def abgaenge():
    """(Name, Netz, Quellen, Senken); Planströme: Fahrantrieb 8 A, Lift 12 A (Stecker), Bremsbank 11,2 A,
    PC 3,6 A und 5-V-Wandler 2,1 A (Auslöseströme der eFuses), LED 5 A, Logik 1 A."""
    q = lambda refs, net, i: [pad(r, net, i / len(refs)) for r in refs]              # noqa: E731
    return [
        ('Motion-Bus -> J7', 'MOTION_BUS_P', q(['Q9', 'Q10'], 'MOTION_BUS_P', 8.0), [st('J7', -8.0)]),
        ('J7 -> NT3', 'DRIVE_N', [st('J7', 8.0)], [nt('NT3', '1', -8.0)]),
        ('Motion-Bus -> J8', 'MOTION_BUS_P', q(['Q9', 'Q10'], 'MOTION_BUS_P', 12.0), [st('J8', -12.0)]),
        ('J8 -> NT4', 'LIFT_N', [st('J8', 12.0)], [nt('NT4', '1', -12.0)]),
        ('J3 -> J12 (Bremsen)', 'MOTION_BUS_P', [st('J3', 11.2)], [st('J12', -11.2)]),
        ('J12 -> Q40', 'CHOP_DRAIN', [st('J12', 11.2)], [pad('Q40', 'CHOP_DRAIN', -11.2)]),
        ('Q40 -> NT7', 'CHOPPER_N', [pad('Q40', 'CHOPPER_N', 11.2)], [nt('NT7', '1', -11.2)]),
        ('Systembus -> U3, U4', 'SYS_BUS_P', q(['Q4', 'Q5', 'Q6'], 'SYS_BUS_P', 5.7),
         [pad('U3', 'SYS_BUS_P', -3.6), pad('U4', 'SYS_BUS_P', -2.1)]),
        ('U3 -> J9', 'PC_BUCK_IN_P', [pad('U3', 'PC_BUCK_IN_P', 3.6)], [st('J9', -3.6)]),
        ('J9 -> NT5', 'PC_N', [st('J9', 3.6)], [nt('NT5', '1', -3.6)]),
        ('U4 -> J10', 'LOGIC_BUCK_IN_P', [pad('U4', 'LOGIC_BUCK_IN_P', 2.1)], [st('J10', -2.1)]),
        ('J10 -> NT6', 'LOGIC_BUCK_N', [st('J10', 2.1)], [nt('NT6', '1', -2.1)]),
        ('J11 -> J18, U12', 'V5V', [st('J11', 6.0)], [st('J18', -5.0), pad('U12', 'V5V', -1.0)]),
        ('J18, NT8 -> J11', 'LOGIC_5V_N', [st('J18', 5.0), nt('NT8', '1', 1.0)], [st('J11', -6.0)]),
    ]


def rechne(n):
    """Einen Weg lösen: Kennwerte, Verlust je 1-mm-Zelle und Lage, Fehler."""
    name, netz, quellen, senken = abgaenge()[n]
    m, strom, fehler = S.Modell([netz]), {}, []
    for tn, zellen, lg, i in quellen + senken:
        if m.anschluss(tn, zellen, lg) == 0:
            fehler.append(f'{name}: {tn} ohne Kupfer')
        strom[tn] = i
    V, P, getrennt = m.loese(strom, senken[0][0])
    if getrennt:
        fehler.append(f'{name}: {getrennt} nicht verbunden')
    iin = sum(i for _, _, _, i in quellen)
    dichte = {}
    for ln in m.layers:
        J = m.stromdichte(ln)
        y, x = np.unravel_index(np.argmax(J), J.shape)
        dichte[ln] = {'max_a_mm2': round(float(J.max()), 1), 'ort_mm': [round((x + .5) * S.CELL, 1), round((y + .5) * S.CELL, 1)]}
    karte = {ln: k.reshape(260, S.NY // 260, 280, S.NX // 280).sum(axis=(1, 3)) for ln, k in m.verlustkarte().items()}
    abfall = max(float(V[m.term[t]]) for t in strom) * 1e3
    return {'weg': name, 'netz': netz, 'strom_a': iin, 'widerstand_mohm': round(P / iin ** 2 * 1e3, 3),
            'spannungsabfall_mv': round(abfall, 2), 'verlust_w': round(P, 4), 'stromdichte': dichte}, karte, fehler


def main():
    ny, nx, B = 260, 280, int(round(W.ZELLE * 1e3 / S.FEIN))
    lagen = [ln for ln, _, _ in S.LAYERS]
    p_cu, je, fehler, erg = np.zeros((4, ny, nx)), {}, [], []
    with mp.get_context('fork').Pool(min(6, mp.cpu_count())) as pool:
        for e, karte, f in pool.map(rechne, range(len(abgaenge())), chunksize=1):
            erg.append(e)
            je[e['weg']] = karte
            fehler += f
            for ln, k in karte.items():
                p_cu[lagen.index(ln)] += k
    gx, gy = [], []
    for (ln, lid, _), t in zip(S.LAYERS, W.T_LAGE):
        r = 1.0 / (S.kupfer_fein(lid) * np.float32(W.K_CU * t) + np.float32(W.K_FR4 * W.FR4_ANTEIL)).reshape(ny, B, nx, B)
        gx.append((1.0 / r.sum(axis=3)).sum(axis=1).astype(float))
        gy.append((1.0 / r.sum(axis=1)).sum(axis=2).astype(float))
    gv = np.stack([np.full((ny, nx), W.K_FR4 * W.ZELLE ** 2 / d) for d in W.DZ])
    loecher = [(v.GetPosition(), S.mm(v.GetDrill())) for v in S.b.GetTracks() if v.GetClass() == 'PCB_VIA']
    loecher += [(p.GetPosition(), S.mm(p.GetDrillSize().x)) for f in S.b.GetFootprints() for p in f.Pads()
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > 0]
    for pos, dr in loecher:
        y, x = int(S.mm(pos.y)), int(S.mm(pos.x))
        if 0 <= y < ny and 0 <= x < nx:
            for i, d in enumerate(W.DZ):
                gv[i, y, x] += W.K_CU * math.pi * (dr * 1e-3 - W.HUELSE) * W.HUELSE / d
    dT, ein, aus = W.loese(np.stack(gx), np.stack(gy), gv, 5.0, np.zeros_like(p_cu), p_cu, 40.0)
    for e in erg:
        karte = je[e['weg']]
        warm = [float(dT[lagen.index(ln)][k > 0].max()) for ln, k in karte.items() if (k > 0).any()]
        e['uebertemperatur_k'] = round(max(warm), 1)
        print(f"{e['weg']:22s} {e['strom_a']:5.1f} A  {e['widerstand_mohm']:7.3f} mΩ  {e['spannungsabfall_mv']:6.1f} mV  "
              f"{e['verlust_w']:.3f} W  {e['uebertemperatur_k']:4.1f} K  höchstens "
              f"{max(v['max_a_mm2'] for v in e['stromdichte'].values()):.0f} A/mm²")
    hoch = float(dT.max())
    ok = not fehler and hoch <= GRENZE_K
    AUS.write_text(json.dumps({'pcb_sha256': __import__('hashlib').sha256((A4 / 'kicad/HomeMy_PMU_RevA.kicad_pcb').read_bytes()).hexdigest(),
                               'kriterium_k': GRENZE_K, 'bestanden': ok, 'fehler': fehler, 'uebertemperatur_max_k': round(hoch, 1),
                               'waermebilanz_w': [round(ein, 3), round(aus, 3)], 'abgaenge': erg},
                              ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f"Verlust zusammen {sum(e['verlust_w'] for e in erg):.2f} W, höchste Übertemperatur {hoch:.1f} K (Grenze {GRENZE_K:.0f} K), Fehler: {fehler or 'keine'}")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
