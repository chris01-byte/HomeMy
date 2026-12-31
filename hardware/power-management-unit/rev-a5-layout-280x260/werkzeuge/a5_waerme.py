#!/usr/bin/python3.12
"""Kleine Abgänge und Erwärmung von A5: Widerstand, Stromdichte, Übertemperatur.

Aufruf:  /usr/bin/python3.12 a5_waerme.py <kicad-ordner> <ausgabe.json> [--nur-abgaenge]      (pcbnew, numpy, scipy; rund eine Minute)

Dieselben Modelle wie bei A3 und A4 (a3_stromverteilung.py, a3_erwaermung.py: 0,2-mm-Zellen für den Strom, 1-mm-Zellen für die Wärme).
1. Abgänge allein, nur ihr Kupfer, alle zugleich, 5 W/(m² K), 40 °C, ungünstige Querleitung: höchstens 20 K, wie bei A4.
   Räder und Lift hängen am eigenen Schalter; er lässt dauernd höchstens 16,5 A durch (obere Abschaltgrenze mit Filter). Ungünstigste
   Aufteilung: 12 A zum Lift (Stecker) und der Rest zu den Rädern.
2. Alles zugleich: Hauptpfad mit 50 A, alle Abgänge und die Bauteile des neuen Schalters. Zum Vergleich steht der Hauptpfad allein daneben.
Rückgabewert 1, wenn 1. verletzt ist, ein Weg nicht verbunden ist oder in 2. eine Stelle über 125 °C liegt.
"""
import hashlib
import json
import math
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parents[1] / 'rev-a3-layout-280x260' / 'werkzeuge'))
import a3_erwaermung as W                                        # noqa: E402
import a3_stromverteilung as S                                   # noqa: E402  lädt die Platine aus sys.argv[1]
import pcbnew                                                    # noqa: E402

GRENZE_K, GRENZE_C, I_HAUPT, I_ZWEIG, I_LIFT = 20.0, 125.0, 50.0, 16.5, 12.0
I_PC, I_PC_DAUER = 6.25, 4.8      # A: U3 trennt spätestens hier (18 kΩ / 3,09 kΩ, +7 %); 130 W am 12-V-Wandler (87 %) bei 31 V am Eingang
ALLE = ('F', 'I1', 'I2', 'B')
NY, NX, B = 260, 280, int(round(W.ZELLE * 1e3 / S.FEIN))
LAGEN = [ln for ln, _, _ in S.LAYERS]


def st(ref, i):
    return ref, S.stifte(ref), ALLE, i


def pad(ref, net, i):
    return ref, S.pad_zellen(ref, net=net), ('F',), i


def nt(ref, seite, i):
    return ref, S.nt_streifen(ref, seite), ALLE, i


def kraft(ref, nummer, i):
    return ref, S.pad_zellen(ref, [nummer]), ('F',), i


def abgaenge():
    """(Name, Netz, Quellen, Senken). Ströme wie bei A4, neu nur der Zweig für Räder und Lift."""
    q = lambda refs, net, i: [pad(r, net, i / len(refs)) for r in refs]              # noqa: E731
    return [
        ('Motion-Bus -> RSH3', 'MOTION_BUS_P', q(['Q9', 'Q10'], 'MOTION_BUS_P', I_ZWEIG), [kraft('RSH3', '1', -I_ZWEIG)]),
        ('RSH3 -> Q601', 'DRIVE_SENSED_P', [kraft('RSH3', '4', I_ZWEIG)], [pad('Q601', 'DRIVE_SENSED_P', -I_ZWEIG)]),
        ('Q601 -> J7, J8', 'DRIVE_BUS_P', [pad('Q601', 'DRIVE_BUS_P', I_ZWEIG)], [st('J8', -I_LIFT), st('J7', I_LIFT - I_ZWEIG)]),
        ('J7 -> NT3', 'DRIVE_N', [st('J7', 8.0)], [nt('NT3', '1', -8.0)]),
        ('J8 -> NT4', 'LIFT_N', [st('J8', 12.0)], [nt('NT4', '1', -12.0)]),
        ('J3 -> J12 (Bremsen)', 'MOTION_BUS_P', [st('J3', 11.2)], [st('J12', -11.2)]),
        ('J12 -> Q40', 'CHOP_DRAIN', [st('J12', 11.2)], [pad('Q40', 'CHOP_DRAIN', -11.2)]),
        ('Q40 -> NT7', 'CHOPPER_N', [pad('Q40', 'CHOPPER_N', 11.2)], [nt('NT7', '1', -11.2)]),
        ('Systembus -> U3, U4', 'SYS_BUS_P', q(['Q4', 'Q5', 'Q6'], 'SYS_BUS_P', I_PC + 2.1), [pad('U3', 'SYS_BUS_P', -I_PC), pad('U4', 'SYS_BUS_P', -2.1)]),
        ('U3 -> J9', 'PC_BUCK_IN_P', [pad('U3', 'PC_BUCK_IN_P', I_PC)], [st('J9', -I_PC)]),
        ('J9 -> NT5', 'PC_N', [st('J9', I_PC)], [nt('NT5', '1', -I_PC)]),
        ('U4 -> J10', 'LOGIC_BUCK_IN_P', [pad('U4', 'LOGIC_BUCK_IN_P', 2.1)], [st('J10', -2.1)]),
        ('J10 -> NT6', 'LOGIC_BUCK_N', [st('J10', 2.1)], [nt('NT6', '1', -2.1)]),
        ('J11 -> J18, U12', 'V5V', [st('J11', 6.0)], [st('J18', -5.0), pad('U12', 'V5V', -1.0)]),
        ('J18, NT8 -> J11', 'LOGIC_5V_N', [st('J18', 5.0), nt('NT8', '1', 1.0)], [st('J11', -6.0)]),
    ]


def rechne(auftrag):
    """Einen Weg lösen: Kennwerte, Verlust je 1-mm-Zelle und Lage, Fehler. ('H', n) Hauptpfad, ('A', n) Abgang."""
    art, n = auftrag
    if art == 'H':
        name, netze, quellen, senken = S.abschnitte(I_HAUPT)[n]
    else:
        name, netz, quellen, senken = abgaenge()[n]
        netze = [netz]
    m, strom, fehler = S.Modell(netze), {}, []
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
    karte = {ln: k.reshape(NY, S.NY // NY, NX, S.NX // NX).sum(axis=(1, 3)) for ln, k in m.verlustkarte().items()}
    abfall = max(float(V[m.term[t]]) for t in strom) * 1e3
    return {'weg': name, 'netz': netze[0], 'strom_a': round(iin, 2), 'widerstand_mohm': round(P / iin ** 2 * 1e3, 3),
            'spannungsabfall_mv': round(abfall, 2), 'verlust_w': round(P, 4), 'stromdichte': dichte}, karte, fehler


def zellen(ref, pads=None):
    z = {(y // (S.NY // NY), x // (S.NX // NX)) for y, x in (S.pad_zellen(ref, pads) or S.stifte(ref))}
    return [(y, x) for y, x in z if 0 <= y < NY and 0 <= x < NX]


def main():
    kurz = '--nur-abgaenge' in sys.argv                  # nur Teil 1, zum Probieren; gilt nicht als bestanden
    n_h = 0 if kurz else len(S.abschnitte(I_HAUPT))
    auftraege = [('A', i) for i in range(len(abgaenge()))] + [('H', i) for i in range(n_h)]
    p_abg, p_haupt = np.zeros((4, NY, NX)), np.zeros((4, NY, NX))
    je, erg, haupt, fehler = {}, [], [], []
    with mp.get_context('fork').Pool(min(4, mp.cpu_count())) as pool:
        for (art, _), (e, karte, f) in zip(auftraege, pool.map(rechne, auftraege, chunksize=1)):
            (erg if art == 'A' else haupt).append(e)
            je[e['weg']] = karte
            fehler += f
            for ln, k in karte.items():
                (p_abg if art == 'A' else p_haupt)[LAGEN.index(ln)] += k
    # --- Bauteile: Hauptpfad wie in a3_erwaermung.py, dazu der neue Schalter
    p_bt, p_neu, watt = np.zeros((4, NY, NX)), np.zeros((4, NY, NX)), {}

    def quelle(ziel, ref, pads, w):
        z = zellen(ref, pads)
        for y, x in z:
            ziel[0, y, x] += w / len(z)
        watt[ref] = round(watt.get(ref, 0.0) + w, 3)

    for ref in ('RSH1', 'RSH2'):
        for p in ('1', '4'):
            quelle(p_bt, ref, [p], I_HAUPT ** 2 * 0.5e-3 / 2)
    for i in range(1, 7):
        quelle(p_bt, f'Q{i}', ['13'], (I_HAUPT / 3) ** 2 * 1.7e-3)
    for i in range(7, 11):
        quelle(p_bt, f'Q{i}', ['13'], (I_HAUPT / 2) ** 2 * 2.2e-3)
    for p in ('1', '4'):
        quelle(p_neu, 'RSH3', [p], I_ZWEIG ** 2 * 2e-3 / 2)
    quelle(p_neu, 'Q601', ['13'], I_ZWEIG ** 2 * 2.2e-3)             # derselbe Typ wie Q7 bis Q10, bei 100 °C
    for ref, i in (('U3', I_PC_DAUER), ('U4', 2.1)):
        quelle(p_neu, ref, ['25'], i ** 2 * 52e-3)                   # 45 mΩ höchstens bei 85 °C (Datenblatt), hochgerechnet auf 125 °C
    # --- Leitwerte: ungünstige Querleitung, Hülsen aller Vias und Bohrungen
    gx, gy = [], []
    for (ln, lid, _), t in zip(S.LAYERS, W.T_LAGE):
        r = 1.0 / (S.kupfer_fein(lid) * np.float32(W.K_CU * t) + np.float32(W.K_FR4 * W.FR4_ANTEIL)).reshape(NY, B, NX, B)
        gx.append((1.0 / r.sum(axis=3)).sum(axis=1).astype(float))
        gy.append((1.0 / r.sum(axis=1)).sum(axis=2).astype(float))
    gx, gy = np.stack(gx), np.stack(gy)
    gv = np.stack([np.full((NY, NX), W.K_FR4 * W.ZELLE ** 2 / d) for d in W.DZ])
    loecher = [(v.GetPosition(), S.mm(v.GetDrill())) for v in S.b.GetTracks() if v.GetClass() == 'PCB_VIA']
    loecher += [(p.GetPosition(), S.mm(p.GetDrillSize().x)) for f in S.b.GetFootprints() for p in f.Pads()
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetDrillSize().x > 0]
    for pos, dr in loecher:
        y, x = int(S.mm(pos.y)), int(S.mm(pos.x))
        if 0 <= y < NY and 0 <= x < NX:
            for i, d in enumerate(W.DZ):
                gv[i, y, x] += W.K_CU * math.pi * (dr * 1e-3 - W.HUELSE) * W.HUELSE / d
    null = np.zeros((4, NY, NX))
    faelle = {'abgaenge_allein': (null, p_abg), 'hauptpfad_allein': (p_bt, p_haupt), 'alles_zugleich': (p_bt + p_neu, p_haupt + p_abg)}
    if kurz:
        faelle = {'abgaenge_allein': faelle['abgaenge_allein']}
    with mp.get_context('fork').Pool(3) as pool:
        lsg = dict(zip(faelle, pool.starmap(W.loese, [(gx, gy, gv, 5.0, a, c, 40.0) for a, c in faelle.values()])))
    dT = lsg['abgaenge_allein'][0]
    for e in erg:
        warm = [float(dT[LAGEN.index(ln)][k > 0].max()) for ln, k in je[e['weg']].items() if (k > 0).any()]
        e['uebertemperatur_k'] = round(max(warm), 1)
        print(f"{e['weg']:22s} {e['strom_a']:5.1f} A  {e['widerstand_mohm']:7.3f} mΩ  {e['spannungsabfall_mv']:6.1f} mV  {e['verlust_w']:.3f} W  "
              f"{e['uebertemperatur_k']:4.1f} K  höchstens {max(v['max_a_mm2'] for v in e['stromdichte'].values()):.0f} A/mm²")
    hoch = float(dT.max())
    lo, yo, xo = np.unravel_index(np.argmax(dT), dT.shape)
    print(f'heißeste Stelle der Abgänge: Lage {LAGEN[lo]} bei ({xo + 0.5}, {yo + 0.5})')
    if kurz:
        print(f'höchste Übertemperatur {hoch:.1f} K (Grenze {GRENZE_K:.0f} K); nur Teil 1 gerechnet')
        return 1
    refs = ['RSH1', 'RSH2', 'RSH3', 'Q601', 'U601', 'D601', 'U3', 'U4', 'J9', *(f'Q{i}' for i in range(1, 11)), 'C601', 'C602', 'C603', 'C604', *(f'J{i}' for i in (1, 2, 3, 4, 5, 6, 7, 8, 12)), 'U2', 'Q11', 'TH20', 'TH21']
    waerme = {}
    for name in ('hauptpfad_allein', 'alles_zugleich'):
        t, ein, aus = lsg[name]
        waerme[name] = {'verlust_w': round(ein, 2), 'abgabe_w': round(aus, 2), 'temperatur_max_c': round(40 + float(t.max()), 1), 'mittel_k': round(float(t[0].mean()), 1),
                        'uebertemperatur_k': {r: round(float(max(t[0, y, x] for y, x in zellen(r))), 1) for r in refs}}
        print(f"{name}: {ein:.1f} W, höchstens {waerme[name]['temperatur_max_c']} °C; " + '  '.join(f'{k} {v}' for k, v in waerme[name]['uebertemperatur_k'].items()))
    ok = not fehler and hoch <= GRENZE_K and waerme['alles_zugleich']['temperatur_max_c'] <= GRENZE_C
    Path(sys.argv[2]).write_text(json.dumps({'pcb_sha256': hashlib.sha256(Path(sys.argv[1], 'HomeMy_PMU_RevA.kicad_pcb').read_bytes()).hexdigest(), 'kriterium_k': GRENZE_K,
                                             'grenze_c': GRENZE_C, 'bestanden': ok, 'fehler': fehler, 'uebertemperatur_abgaenge_max_k': round(hoch, 1), 'bauteilverluste_w': watt, 'abgaenge': erg,
                                             'hauptpfad': haupt, 'waerme': waerme}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f"Abgänge zusammen {sum(e['verlust_w'] for e in erg):.2f} W, höchste Übertemperatur {hoch:.1f} K (Grenze {GRENZE_K:.0f} K), Hauptpfad "
          f"{sum(e['verlust_w'] for e in haupt):.2f} W; Fehler: {fehler or 'keine'}; {'bestanden' if ok else 'NICHT bestanden'}")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
