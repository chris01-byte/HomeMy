#!/usr/bin/python3.12
"""LA2: Netzaufbau und Aufruf des eigenen Zeitschrittlösers LA2_kern.c.
Eingangswerte:
 - Kennlinien der MOSFET aus den Vektordaten der Nexperia-Datenblätter vom 20.10.2025 (LA2_work/kurven.json, erzeugt mit kurven_auslesen.py)
 - Gleichspannungskurven: TDK C3225X7S2A475K200AB und C3216X7R2A105K160AA (Produktseiten), Murata GCM21BR72A104KA37 (murata_dc_bias.csv)
 - Platine: Anschlussmatrix U02 (1-mm-Raster, 2 MHz und 50 kHz), um neue Anschlüsse ergänzt mit LA2_feld.py; Messstrecke A-C, VS und CS- von U1: Feldrechnung ZT1s (matrix_best.pkl)
 - Quelle, Kabel, Wandler, Antriebe: stand/randbedingungen.json; geeichte Bausteinwerte: W03_eichung.csv
"""
import ctypes, json, os, pickle, csv, math, sys
import numpy as np
R = os.path.dirname(os.path.abspath(__file__)) + '/'; A = os.path.dirname(R[:-1]) + '/'; WK = R + 'LA2_work/'
NTB, VT0, DVT = 2601, -20.0, 0.05
GR = VT0 + DVT * np.arange(NTB)
KU = {k: np.array(v) for k, v in json.load(open(WK + 'kurven.json')).items()}
c_d, c_i = ctypes.c_double, ctypes.c_int
PD, PI = ctypes.POINTER(c_d), ctypes.POINTER(c_i)
# ---------------------------------------------------------------- Tabellen
def _integral(c):
    q = np.zeros(NTB); q[1:] = np.cumsum((c[1:] + c[:-1]) / 2) * DVT; return q - np.interp(0, GR, q)
def _loglog(q, v, vmin=.1):
    x = np.log(q[:, 0]); y = np.log(q[:, 1]); return np.exp(np.interp(np.log(np.maximum(v, vmin)), x, y))
def fet_tabelle(transfer, ron, ciss, coss, crss, vth, con, r_plateau=None):
    """transfer: Punkte (VGS, A) bei 8 V, 25 °C; ron: Punkte (VGS, Ohm); Kapazitäten: Punkte (VDS, F); con: Cgd bei leitendem Kanal (aus der Gate-Ladung)"""
    t = np.array(sorted((float(a), float(b)) for a, b in transfer)); t = t[t[:, 1] > 3.0]; t = t[np.concatenate([[True], np.diff(np.maximum.accumulate(t[:, 1])) > 0])]; v0, i0 = t[0]; I = np.zeros(NTB)
    s = (t[-1, 1] - np.interp(t[-1, 0] - .3, t[:, 0], t[:, 1])) / .3
    for k, v in enumerate(GR):
        if v <= vth - .6: I[k] = 0
        elif v < v0: I[k] = math.exp(math.log(1e-3) + (math.log(i0) - math.log(1e-3)) * (v - vth) / (v0 - vth)) if v > vth - .6 else 0
        elif v <= t[-1, 0]: I[k] = np.interp(v, t[:, 0], t[:, 1])
        else: I[k] = t[-1, 1] + s * (v - t[-1, 0])
    r = np.array(sorted((float(a), float(b)) for a, b in ron)); G = np.zeros(NTB)
    for k, v in enumerate(GR):
        if v >= r[0, 0]: G[k] = 1 / np.interp(v, r[:, 0], r[:, 1])
        elif v > vth: G[k] = 1 / r[0, 1] * (v - vth) / (r[0, 0] - vth)
        else: G[k] = 1e-6
    cr = np.where(GR > .1, _loglog(crss, GR), 0); c0 = float(_loglog(crss, np.array([.1]))[0]); m = GR <= .1; cr[m] = con + (c0 - con) * np.exp((GR[m] - .1) / 1.5)
    cs = np.where(GR > .1, _loglog(coss, GR) - _loglog(crss, GR), 0); cs[m] = float((_loglog(coss, np.array([.1])) - _loglog(crss, np.array([.1])))[0])
    return dict(FI=I, FG=G, FCd=cr, FQd=_integral(cr), FCs=cs, FQs=_integral(cs), Cgs=float(_loglog(ciss, np.array([50.]))[0] - _loglog(crss, np.array([50.]))[0]))
def _ron(datei, nr, ymax):
    sys.path.insert(0, WK); from svgpfade import lies
    p = lies(WK + 'svg/%s.svg' % datei)[nr]['p']; q = [((a - 341.0) / (500.8 - 341.0) * 20, (308.1 - b) / (308.1 - 148.3) * ymax * 1e-3) for a, b in p]
    q = sorted((a, b) for a, b in q if 0 < b <= ymax * 1.0e-3 and a <= 20); v = [q[0]]
    for a, b in q:
        if a > v[-1][0] + .05: v.append((a, b))
    return v
def _nx(typ, tr, svg, nr, ymax, vth, con):
    f = lambda n: [(a, b * 1e-12) for a, b in KU[typ + '_' + n]]
    return fet_tabelle(KU[typ + '_transfer_%d' % tr], _ron(svg, nr, ymax), np.array(f('Ciss')), np.array(f('Coss')), np.array(f('Crss')), vth, con)
FT = {'ASF10': _nx('ASF10', 320, 'asf10_7', 284, 3.0, 3.0, 8.9e-9), 'ASE14': _nx('ASE14', 326, 'ase14_7', 289, 6.0, 2.64, 4.2e-9), 'ASE10': _nx('ASE10', 329, 'ase10_7', 292, 3.0, 2.6, 3.0e-9)}
def _analog(d, vth):
    """Prüfplatinen-FET (Infineon IAUS300N08S5N012, IPB320N20N3 G; Taiwan Semi TQM050NB06CR) nach den Datenblattwerten, die W03_teile.py nennt"""
    v = np.linspace(d['vt'] + .15, d['vt'] + 6, 60); tr = [(a, d['k'] * (a - d['vt']) ** d['p']) for a in v]; ron = [(d['vt'] + 1.0, d['ron'] * 3), (d['vt'] + 2.0, d['ron'] * 1.35), (10., d['ron']), (20., d['ron'] * .93)]
    z = lambda x, y: np.array([(max(a, .1), b * 1e-12) for a, b in zip(x, y)])
    return fet_tabelle(tr, ron, z([.1, 50, 100], [d['ciss']] * 3), z(d['vo'], d['co']), z(d['vr'], d['cr']), vth, d['con'])
FT['IAUS300'] = _analog(dict(k=276., vt=4.05, p=1.57, ron=1.0e-3, ciss=12500., vr=[.1, 2.5, 5, 10, 15, 20, 25, 30, 40, 50, 80], cr=[3000, 1900, 1400, 1000, 680, 410, 200, 140, 86, 68, 60], vo=[.1, 2.5, 5, 10, 15, 20, 25, 30, 40, 60, 80], co=[14000, 9500, 8200, 6800, 6000, 4900, 3600, 2500, 2000, 1650, 1500], con=4.5e-9), 3.0)
FT['IPB320'] = _analog(dict(k=29.8, vt=3.70, p=1.572, ron=26e-3, ciss=1770., vr=[.1, 5, 10, 20, 30, 35, 40, 60, 100, 160], cr=[240, 90, 62, 32, 13, 7, 5, 4, 3.8, 3.8], vo=[.1, 5, 10, 20, 28, 35, 40, 60, 100, 160], co=[2700, 1850, 1500, 1050, 850, 320, 260, 170, 135, 118], con=.5e-9), 3.0)
FT['TQM050'] = _analog(dict(k=276 * .35, vt=3.65, p=1.57, ron=4.2e-3, ciss=6904., vr=[.1, 2.5, 5, 10, 15, 20, 25, 30, 40, 50, 80], cr=[x * 114 / 178. for x in [3000, 1900, 1400, 1000, 680, 410, 200, 140, 86, 68, 60]], vo=[.1, 2.5, 5, 10, 15, 20, 25, 30, 40, 60, 80], co=[x * .45 for x in [14000, 9500, 8200, 6800, 6000, 4900, 3600, 2500, 2000, 1650, 1500]], con=2.5e-9), 2.6)
FTN = list(FT)
_mur = np.array([(float(r[1]), 1 + float(r[2]) / 100) for r in csv.reader(open(A + 'datenblaetter/passiv/murata_dc_bias.csv')) if r[0] == 'GCM21BR72A104KA37'])
KT = {'X7S475': np.array([(0, 4.72), (2, 4.80), (5, 4.70), (10, 4.35), (20, 3.45), (25, 3.00), (30, 2.60), (40, 1.95), (50, 1.50), (65, 1.10), (80, .83), (100, .63)]) * [1, 1e-6],
      'X7R105': np.array([(0, 1.0), (2, 1.015), (5, 1.0), (10, .96), (16, .89), (20, .83), (30, .685), (40, .545), (50, .43), (65, .315), (80, .24), (100, .185)]) * [1, 1e-6],
      'X7R104': _mur * [1, 100e-9], 'EINS': np.array([(0, 1.), (100, 1.)])}
KTN = list(KT); _KC = np.array([np.interp(np.abs(GR), KT[k][:, 0], KT[k][:, 1]) for k in KTN]); _KQ = np.array([_integral(c) for c in _KC])
def ceff(typ, v): return float(np.interp(v, KT[typ][:, 0], KT[typ][:, 1]))
# ---------------------------------------------------------------- C-Schnittstelle
_IF = 'n m nR nC nK nF nZ nS nI nV nE nP nU np idc maxschritt ndump ncol'.split(); _DF = 'tend hmin hmax tolv tolg wc tstart'.split()
_PF = [('Ra', PI), ('Rb', PI), ('Rg', PD), ('Ca', PI), ('Cb', PI), ('Cc', PD), ('La', PI), ('Lb', PI), ('L', PD), ('dL', PD), ('LR', PD), ('Ka', PI), ('Kb', PI), ('Kt', PI), ('Ks', PD), ('KQ', PD), ('KC', PD), ('nKT', c_i), ('Fd', PI), ('Fg', PI), ('Fs', PI), ('Ft', PI), ('Fp', PD), ('FI', PD), ('FG', PD), ('FQd', PD), ('FCd', PD), ('FQs', PD), ('FCs', PD), ('FCg', PD), ('Za', PI), ('Zb', PI), ('Zt', PI), ('Zp', PD), ('Sa', PI), ('Sb', PI), ('Sp', PD), ('Ia', PI), ('Ib', PI), ('Ip', PD), ('Va', PI), ('Vb', PI), ('Vp', PD), ('Ea', PI), ('Eb', PI), ('Ep', PD), ('Pn', PI), ('Pc', PD), ('Pp', PD), ('UL', PD), ('Ud', PD), ('UR', PD), ('A0', PD), ('AL', PD), ('AR', PD), ('pol', PD), ('U1', PD), ('U2', PD), ('U1k', PI), ('U2k', PI)]
class CN(ctypes.Structure): _fields_ = [(k, c_i) for k in _IF] + [(k, c_d) for k in _DF] + _PF
class CA(ctypes.Structure): _fields_ = [(k, PD) for k in 'pmin pmax tmin tmax tlo thi s33p s33n s100p s100n nmin nmax n33 n100 zI zE zIm fV fE fIav fEav fI eo u1 u2 vend iend spur'.split()] + [(k, c_i) for k in 'nsp schritte verworfen newton fehler'.split()] + [('iLmax', c_d * 56), ('iLmin', c_d * 56)]
LIB = ctypes.CDLL(WK + 'la2kern.so'); LIB.la2_lauf.argtypes = [ctypes.POINTER(CN), PD, PD, PD, ctypes.POINTER(CA)]; LIB.la2_lauf.restype = c_i
_FA = {k: np.ascontiguousarray(np.array([FT[t][k] for t in FTN]), float) for k in ('FI', 'FG', 'FQd', 'FCd', 'FQs', 'FCs')}; _FCG = np.array([FT[t]['Cgs'] for t in FTN])
U1N = 'Vscp1 tscp1 tau1 Rsh1 Ihg Rhg Vrev trev rcb kappa Idg Rdg Vfwd tfwd Isrc Vg46 Vpor tauac toff1 Lsh1'.split(); U2N = 'Vscp2 tscp2 tau2 Rsh2 Lsh2 Ipd Rpd tpd toff2 entpr2'.split()
EPN = 'Ron Isat Vd Rd I3 tft Iscp tscp tfall Vrev trcb Ovr Ovf tov tauov IOL tpause tovein x y'.split()
class Netz:
    def __init__(s):
        s.kn = {}; s.R = []; s.C = []; s.Lz = []; s.K = []; s.F = []; s.Z = []; s.S = []; s.I = []; s.V = []; s.E = []; s.P = []; s.U = {}; s.start = {}; s.wc = 2 * math.pi * 210e3
        s.u1 = dict.fromkeys(U1N, 0.); s.u2 = dict.fromkeys(U2N, 0.); s.u1.update(toff1=-1.); s.u2.update(toff2=-1.); s.u1k = [-1] * 9; s.u2k = [-1] * 4; s.ac = None; s.koppel = None
    def k(s, n):
        if n in (0, None, '0'): return -1
        if n not in s.kn: s.kn[n] = len(s.kn)
        return s.kn[n]
    def r(s, a, b, R): s.R.append((s.k(a), s.k(b), 1 / R))
    def c(s, a, b, C): s.C.append((s.k(a), s.k(b), C))
    def nk(s, a, b, typ, f=1.0): s.K.append((s.k(a), s.k(b), KTN.index(typ), f))
    def l(s, name, a, b, L=0., R=0., dL=0., muster=None): s.Lz.append(dict(name=name, a=s.k(a), b=s.k(b), L=L, R=R, dL=dL, muster=muster or {}))
    def fet(s, name, d, g, q, typ, m=1, kgm=1., dvt=0., kron=1., kgs=1., kgd=1., kds=1., vav=112.): s.F.append((name, s.k(d), s.k(g), s.k(q), FTN.index(typ), (m, kgm, dvt, kron, kgs, kgd, kds, vav)))
    def tvs(s, name, a, b, vbr, rd, n=.12): s.Z.append((name, s.k(a), s.k(b), 0, (vbr, rd, n, 0, 0)))
    def diode(s, name, a, b, v0, rs, n=.03, vbr=0., rbr=1.): s.Z.append((name, s.k(a), s.k(b), 1, (v0, rs, n, vbr, rbr)))
    def schalter(s, a, b, gein, gaus, tein, taus=-1., tau=3e-9): s.S.append((s.k(a), s.k(b), (gein, gaus, tein, taus, tau)))
    def last(s, a, b, I=0., P=0., vmin=7., taus=1.): s.I.append((s.k(a), s.k(b), (I, P, vmin, taus)))
    def quelle(s, a, b, V, R): s.V.append((s.k(a), s.k(b), (V, 1 / R)))
    def efuse(s, name, a, b, **p): s.E.append((name, s.k(a), s.k(b), [p.get(q, 0.) for q in EPN]))
    def mess(s, name, kn, u=(), konst=0., tau=0., lo=-1e30, hi=1e30): s.P.append((name, [(s.k(a), f) for a, f in kn], list(u), konst, tau, lo, hi))
    def zw(s, n): return next(i for i, z in enumerate(s.Lz) if z['name'] == n)
    def lauf(s, tend, hmin=.25e-9, hmax=32e-9, tolv=.25, tolg=.12, ndump=0, tstart=0., maxschritt=400000, v0=None, guess=None):
        n, m = len(s.kn), len(s.Lz); L, dL, RR = s.matrizen(); t = CN(); halt = []
        def di(x): a = np.ascontiguousarray(np.array(x, dtype=np.int32).ravel()); a = a if a.size else np.zeros(1, np.int32); halt.append(a); return a.ctypes.data_as(PI)
        def dd(x): a = np.ascontiguousarray(np.array(x, dtype=float).ravel()); a = a if a.size else np.zeros(1); halt.append(a); return a.ctypes.data_as(PD)
        t.n, t.m = n, m; t.nR, t.nC, t.nK, t.nF, t.nZ, t.nS, t.nI, t.nV, t.nE, t.nP = map(len, (s.R, s.C, s.K, s.F, s.Z, s.S, s.I, s.V, s.E, s.P)); un = list(s.U); t.nU = len(un)
        t.Ra, t.Rb, t.Rg = di([x[0] for x in s.R]), di([x[1] for x in s.R]), dd([x[2] for x in s.R]); t.Ca, t.Cb, t.Cc = di([x[0] for x in s.C]), di([x[1] for x in s.C]), dd([x[2] for x in s.C])
        t.La, t.Lb = di([z['a'] for z in s.Lz]), di([z['b'] for z in s.Lz]); t.L, t.dL, t.LR = dd(L), dd(dL), dd(RR)
        t.Ka, t.Kb, t.Kt, t.Ks = di([x[0] for x in s.K]), di([x[1] for x in s.K]), di([x[2] for x in s.K]), dd([x[3] for x in s.K]); t.KQ, t.KC, t.nKT = dd(_KQ), dd(_KC), len(KTN)
        t.Fd, t.Fg, t.Fs, t.Ft, t.Fp = di([x[1] for x in s.F]), di([x[2] for x in s.F]), di([x[3] for x in s.F]), di([x[4] for x in s.F]), dd([x[5] for x in s.F])
        for k in ('FI', 'FG', 'FQd', 'FCd', 'FQs', 'FCs'): setattr(t, k, _FA[k].ctypes.data_as(PD))
        t.FCg = dd(_FCG); t.Za, t.Zb, t.Zt, t.Zp = di([x[1] for x in s.Z]), di([x[2] for x in s.Z]), di([x[3] for x in s.Z]), dd([x[4] for x in s.Z])
        t.Sa, t.Sb, t.Sp = di([x[0] for x in s.S]), di([x[1] for x in s.S]), dd([x[2] for x in s.S]); t.Ia, t.Ib, t.Ip = di([x[0] for x in s.I]), di([x[1] for x in s.I]), dd([x[2] for x in s.I])
        t.Va, t.Vb, t.Vp = di([x[0] for x in s.V]), di([x[1] for x in s.V]), dd([x[2] for x in s.V]); t.Ea, t.Eb, t.Ep = di([x[1] for x in s.E]), di([x[2] for x in s.E]), dd([x[3] for x in s.E])
        pn, pc, pp = [], [], []
        for nm, kn, u, konst, tau, lo, hi in s.P:
            kk = [a for a, f in kn] + [-1] * (4 - len(kn)); ff = [f for a, f in kn] + [0.] * (4 - len(kn)); uu = [(un.index(a), f) for a, f in u] + [(-1, 0.)] * (2 - len(u)); pn.append(kk); pc.append(ff); pp.append([uu[0][0], uu[0][1], uu[1][0], uu[1][1], konst, tau, lo, hi])
        t.Pn, t.Pc, t.Pp = di(pn), dd(pc), dd(pp); t.UL, t.Ud, t.UR = dd([s.U[k][0] for k in un]), dd([s.U[k][1] for k in un]), dd([s.U[k][2] for k in un])
        if s.ac is None: A0, AL, AR, po = np.zeros(m), np.zeros(m), np.zeros((m, 1)), np.zeros(1); t.np = 0
        else: A0, AL, AR, po = s.ac; t.np = len(po)
        t.A0, t.AL, t.AR, t.pol = dd(A0), dd(AL), dd(AR), dd(po); t.U1, t.U2 = dd([s.u1[k] for k in U1N]), dd([s.u2[k] for k in U2N]); t.U1k, t.U2k = di(s.u1k), di(s.u2k)
        guess = float(getattr(s, 'par', {}).get('U0', 42.) if guess is None else guess); v = np.full(n, guess); il = np.zeros(m); jl = np.zeros(m)
        for a, b in s.start.items():
            if a in s.kn: v[s.kn[a]] = b
        for f in s.F:                                             # Startwert der Gates: leitend, wenn nicht anders angegeben
            nm = [q for q, i in s.kn.items() if i == f[2]]
            if f[2] >= 0 and nm and nm[0] not in s.start: v[f[2]] = guess + 11
        nz, nf, np_, ne = len(s.Z), len(s.F), len(s.P), len(s.E); ncol = 1 + np_ + m; o = CA(); F = {}
        for k, z in dict(pmin=np_, pmax=np_, tmin=np_, tmax=np_, tlo=np_, thi=np_, s33p=np_, s33n=np_, s100p=np_, s100n=np_, nmin=np_, nmax=np_, n33=np_, n100=np_, zI=nz, zE=nz, zIm=nz, fV=nf, fE=nf, fIav=nf, fEav=nf, fI=nf, eo=8 * ne, u1=12, u2=12, vend=n, iend=m, spur=max(1, ndump * ncol)).items(): F[k] = np.zeros(max(z, 1)); setattr(o, k, F[k].ctypes.data_as(PD))
        t.tend, t.hmin, t.hmax, t.tolv, t.tolg, t.wc, t.tstart = tend, hmin, hmax, tolv, tolg, s.wc, tstart; t.maxschritt = maxschritt; t.ncol = ncol
        if v0 is None:
            t.idc = 1; t.ndump = 0; vs = v.copy()
            for vers in range(6):                                 # weitere Versuche mit leicht verschobenem Startwert
                e = LIB.la2_lauf(ctypes.byref(t), v.ctypes.data_as(PD), il.ctypes.data_as(PD), jl.ctypes.data_as(PD), ctypes.byref(o))
                if not e: break
                v[:] = vs + np.random.default_rng(vers).normal(0, .05 * (vers + 1), n); il[:] = 0; jl[:] = 0
            if e: raise RuntimeError('Gleichstromlösung Fehler %d' % e)
        else: v[:], il[:], jl[:] = v0
        s.v0 = {k: float(v[i]) for k, i in s.kn.items()}; s.i0 = {z['name']: float(il[i]) for i, z in enumerate(s.Lz)}
        if tend <= tstart: return dict(v0=s.v0, i0=s.i0)
        t.idc = 0; t.ndump = ndump; e = LIB.la2_lauf(ctypes.byref(t), v.ctypes.data_as(PD), il.ctypes.data_as(PD), jl.ctypes.data_as(PD), ctypes.byref(o))
        E = dict(fehler=e, schritte=o.schritte, verworfen=o.verworfen, newton=o.newton, v0=s.v0, i0=s.i0)
        for i, p in enumerate(s.P): E[p[0]] = dict(min=F['pmin'][i], max=F['pmax'][i], tmin=F['tmin'][i], tmax=F['tmax'][i], tlo=F['tlo'][i], thi=F['thi'][i], s33=max(F['s33p'][i], -F['s33n'][i]), s33p=F['s33p'][i], s33n=F['s33n'][i], s100=max(F['s100p'][i], -F['s100n'][i]), s100p=F['s100p'][i], s100n=F['s100n'][i], nmin=F['nmin'][i], nmax=F['nmax'][i], n33=F['n33'][i], n100=F['n100'][i])
        for i, z in enumerate(s.Z): E['Z_' + z[0]] = dict(Imax=F['zI'][i], Imin=F['zIm'][i], E=F['zE'][i])
        for i, f in enumerate(s.F): E['F_' + f[0]] = dict(vds=F['fV'][i], E=F['fE'][i], Iav=F['fIav'][i], Eav=F['fEav'][i], I=F['fI'][i])
        for i, f in enumerate(s.E): q = F['eo'][8 * i:8 * i + 8]; E['E_' + f[0]] = dict(taus=q[0], tovp=(-2 - q[1] if q[1] < -1.5 else q[1]), Imax=q[2], Imin=q[3], i2t=q[4], t45=q[5], ovpdauer=q[6])
        u = F['u1']; E['U1'] = dict(toff=u[0], tx=u[1], trev=u[2], Imax=u[3], tpor=u[5], Ioff=u[6], Irev=u[7], Imin=u[8], nrev=u[10], porvor=u[11]); u = F['u2']; E['U2'] = dict(toff=u[0], Ioff=u[2], Imax=u[3], Ix=u[5])
        E['iL'] = {z['name']: (o.iLmin[i], o.iLmax[i]) for i, z in enumerate(s.Lz)}; E['vend'] = {k: float(v[i]) for k, i in s.kn.items()}; s.ende = (v.copy(), il.copy(), jl.copy())
        if ndump: q = F['spur'][:o.nsp * ncol].reshape(-1, ncol); E['spur'] = dict(t=q[:, 0], **{p[0]: q[:, 1 + i] for i, p in enumerate(s.P)}, **{'i_' + z['name']: q[:, 1 + np_ + i] for i, z in enumerate(s.Lz)})
        return E
    def matrizen(s):
        m = len(s.Lz); L = np.diag([z['L'] for z in s.Lz]); dL = np.diag([z['dL'] for z in s.Lz]); RR = np.diag([z['R'] for z in s.Lz])
        if s.koppel: a, b, c = s.koppel(s); L = L + a; dL = dL + b; RR = RR + c
        return L, dL, RR
