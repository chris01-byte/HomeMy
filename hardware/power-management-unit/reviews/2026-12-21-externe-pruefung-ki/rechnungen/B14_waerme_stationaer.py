#!/usr/bin/python3.12
"""B14: stationäre Temperaturen bei 50 A mit dem eigenen Modell; mehrere Randbedingungen und Annahmen."""
import json
from B14_waerme import *

G = lade()
D = [str(i) for i in range(7, 14)]; S = [str(i) for i in range(2, 7)]
P0 = {f: np.load(A / ('notizen/B14_daten/verluste_%s.npz' % f)) for f in ('beide', 'links')}
# Stromteilung der MOSFETs aus B14_kette
KET = {f: pickle.load(open(A / ('notizen/B14_daten/kette_0.25_%s.pkl' % f), 'rb'))['V'] for f in ('beide', 'links')}


def h_natuerlich(dT, Ta, seite, eps=0.9, spalt=None):
    """freie Konvektion + Strahlung: waagerechte Platte, L=A/U=67 mm; oben 0,54 Ra^1/4, unten 0,27 Ra^1/4 (Lehrbuch);
    spalt in m: Unterseite nur Wärmeleitung durch ruhende Luft k/spalt."""
    Tf = Ta + dT / 2 + 273.15
    nu, al, k = 1.6e-5 * (Tf / 300) ** 1.75, 2.25e-5 * (Tf / 300) ** 1.75, 0.0263 * (Tf / 300) ** 0.8
    Ra = 9.81 / Tf * np.maximum(dT, 0.5) * 0.0674 ** 3 / (nu * al)
    hc = (0.54 if seite == 'o' else 0.27) * Ra ** 0.25 * k / 0.0674
    if spalt: hc = np.maximum(hc, k / spalt) if seite == 'o' else k / spalt
    Ts = Ta + dT + 273.15
    hr = eps * 5.67e-8 * (Ts ** 2 + (Ta + 273.15) ** 2) * (Ts + Ta + 273.15)
    return hc + hr


def rechne(name, fall='beide', Ta=40, h=(5, 5), grenze='max', rds_fest=None, I=50.0, t=None, kz=K_Z, kxy=K_XY, rk=0.0, kabel=False, pl=None, eps=0.9, spalt=None, zusatzlast=(), rsh=0.5e-3, laut=True):
    pl = pl or Platte(G, t=t, k_z=kz, k_xy=kxy)
    a = 1e-6
    T = np.full(pl.N, Ta + 15.0)
    skal = (I / 50.0) ** 2
    dick = {l: T_CU[l] / pl.t[l] for l in LAGEN}
    cu20 = np.concatenate([P0[fall][l].ravel() * skal * dick[l] for l in LAGEN])
    teile = {}
    for q in range(1, 11): teile['Q%d' % q] = pl.zellen(pad(G, 'Q%d' % q, ['13']))
    for q in (1, 2): teile['RSH%d' % q] = pl.zellen(pad(G, 'RSH%d' % q, ['1', '4']))
    for q in range(1, 7):
        z = [pl.zellen(pad(G, 'J%d' % q, [str(i) for i in range(1, 9)], l), l) for l in ('F', 'B')]
        teile['J%d' % q] = (np.concatenate([x[0] for x in z]), np.concatenate([x[1] for x in z]))
    ij = {'J1': I, 'J2': I, 'J3': I / 2 if fall == 'beide' else I, 'J4': I / 2 if fall == 'beide' else I, 'J5': I / 2 if fall == 'beide' else 0, 'J6': I / 2 if fall == 'beide' else 0}
    for it in range(12):
        dT = T - Ta
        if h == 'frei':
            ho = h_natuerlich(dT[pl.id['F']], Ta, 'o', eps); hu = h_natuerlich(dT[pl.id['B']], Ta, 'u', eps, spalt)
        else: ho, hu = h
        zus, b0 = [], np.zeros(pl.N)
        if kabel:   # Kabel als Rippe: Leitwert sqrt(h U k A), Fernfeldtemperatur aus I²R'/(h U)
            for q in range(1, 7):
                qmm, da_ = (6.0, 4.8e-3) if q <= 2 else (4.0, 4.2e-3)
                hk = 15.0; U = math.pi * da_
                Tk = Ta
                for _ in range(20): Tk = Ta + ij['J%d' % q] ** 2 * (0.0198 / qmm) * (1 + ALPHA * (Tk - 20)) / (hk * U)
                g = math.sqrt(hk * U * 390 * qmm * 1e-6)
                kn = teile['J%d' % q][0]; zus.append((kn, g)); np.add.at(b0, kn, g * Tk / len(kn))
        K = pl.matrix(ho, hu, zus)
        P = cu20 * (1 + ALPHA * (T - 20))
        bau = {}
        for q in range(1, 11):
            kn, w = teile['Q%d' % q]; Tmb = float((T[kn] * w).sum() / w.sum())
            i = abs(KET[fall]['D%d' % q] - KET[fall]['S%d' % q]) / (1.2e-3 if q < 7 else 1.8e-3) * I / 50
            r = rds_fest or rds('h' if q < 7 else 'm', Tmb + 1, grenze)
            bau['Q%d' % q] = i * i * r
        for q in (1, 2): bau['RSH%d' % q] = I * I * rsh
        for q in range(1, 7): bau['J%d' % q] = ij['J%d' % q] ** 2 * rk
        for k, p in bau.items():
            kn, w = teile[k]; np.add.at(P, kn, p * w / w.sum())
        for x0, y0, x1, y1, p in zusatzlast:
            kn, w = pl.zellen(box(x0, y0, x1, y1)); np.add.at(P, kn, p * w / w.sum())
        b = P + b0
        b[pl.id['F'].ravel()] += (a * np.broadcast_to(ho, (NY, NX)) * Ta).ravel(); b[pl.id['B'].ravel()] += (a * np.broadcast_to(hu, (NY, NX)) * Ta).ravel()
        Tn = cg(K, b, T, 1e-8)
        d = np.abs(Tn - T).max(); T = Tn
        if d < 0.05: break
    aus = {k: float((T[kn] * w).sum() / w.sum()) for k, (kn, w) in teile.items()}
    mx = {k: float(T[kn].max()) for k, (kn, w) in teile.items()}
    j = int(T.argmax()); jl = j // (NX * NY); jy, jx = divmod(j % (NX * NY), NX)
    if laut:
        print('%s: Fall %s, Ta=%g °C, h=%s, RDS %s, I=%g A' % (name, fall, Ta, h, rds_fest or grenze, I))
        print('   Verluste: Kupfer %.2f W, Bauteile %.2f W, Summe %.2f W; mittlere Übertemperatur %.1f K; h im Mittel oben %.1f unten %.1f' % ((cu20 * (1 + ALPHA * (T - 20))).sum(), sum(bau.values()), P.sum(), (T - Ta).mean(), np.mean(ho), np.mean(hu)))
        print('   heißeste Zelle %.1f °C bei (%.1f|%.1f) %s' % (T.max(), jx + .5, jy + .5, LAGEN[jl]))
        print('   ' + '  '.join('%s %.0f' % (k, mx[k]) for k in aus))
        tj = {q: aus[q] + bau[q] * (0.1 if int(q[1:]) < 7 else 0.16) for q in aus if q[0] == 'Q'}
        print('   höchste Sperrschicht %.0f °C (%s); RSH1 Klemme %.0f °C -> zulässig %.1f W, Last %.2f W; Element ≤ %.0f °C' % (max(tj.values()), max(tj, key=tj.get), mx['RSH1'], 10 * min(1, max(0, (170 - mx['RSH1']) / 100)), bau['RSH1'], mx['RSH1'] + 10 * bau['RSH1']))
    return pl, T, aus, mx, bau


if __name__ == '__main__':
    t0 = time.time()
    pl = Platte(G)
    print('Aufbau %.1f s' % (time.time() - t0))
    erg = {}
    def lauf(n, **k):
        r = rechne(n, pl=k.pop('pl', pl), **k); erg[n] = {'max': r[3], 'bau': r[4], 'Tmax': float(r[1].max()), 'mittel': float(r[1].mean())}; return r
    r = lauf('1 wie Entwurf eingebaut (h=5/5, RDS 2,0 mΩ)', h=(5, 5), rds_fest=2.0e-3)
    np.savez_compressed(A / 'notizen/B14_daten/T_fall1.npz', T=r[1])
    lauf('2 h=10/10, 40 °C', h=(10, 10), rds_fest=2.0e-3)
    lauf('3 h=5/5, RDS max(T)', h=(5, 5))
    lauf('4 h=5/5, RDS typ(T)', h=(5, 5), grenze='typ')
    lauf('5 frei konvektiv waagerecht, eps 0,9', h='frei')
    lauf('6 frei, eps 0,9, unten Luftspalt 8 mm', h='frei', spalt=8e-3)
    lauf('7 frei, eps 0,3 (blankes Gehäuse), Spalt 8 mm', h='frei', eps=0.3, spalt=8e-3)
    lauf('8 wie 3, Klemmen 0,1 mΩ, Kabel 6/4 mm²', h=(5, 5), rk=1e-4, kabel=True)
    lauf('9 wie 8, ein Arm 50 A', h=(5, 5), rk=1e-4, kabel=True, fall='links')
    lauf('10 wie 8, 45 A', h=(5, 5), rk=1e-4, kabel=True, I=45)
    lauf('11 wie 8, k_z 0,25 k_xy 0,5', h=(5, 5), rk=1e-4, kabel=True, pl=Platte(G, k_z=0.25, k_xy=0.5))
    lauf('12 wie 8, Kupfer innen 25 µm, außen 60 µm', h=(5, 5), rk=1e-4, kabel=True, pl=Platte(G, t={'F': 60e-6, 'B': 60e-6, 'I1': 25e-6, 'I2': 25e-6}))
    json.dump(erg, open(A / 'notizen/B14_daten/stationaer.json', 'w'), indent=1)
    print('Zeit %.0f s' % (time.time() - t0))
