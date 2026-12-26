#!/usr/bin/python3.12
"""LA2: Netz der PMU Rev A3 (Leistungsteil) für den eigenen Zeitschrittlöser: Platinenzweige aus der Anschlussmatrix, Bauteile, Quelle, Kabel, Lasten, Schutzlogik, Messreihen.
Vorzeichen: Zweig a -> b, Muster = in das Kupfer eintretender Strom je Anschluss. Knotenspannungen gegen J2 (Akku-Minus an der Platine)."""
import numpy as np, pickle, json, math, functools
from LA2_netz import *
RB = {g['id']: g for g in json.load(open(A + 'stand/randbedingungen.json'))['groessen']}; SATZ = json.load(open(A + 'stand/randbedingungen.json'))['rechensaetze']
FC = 210e3; WC = 2 * math.pi * FC
@functools.lru_cache(1)
def platine():
    a, b = np.load(R + 'U02_L_1mm_2MHz.npz'), np.load(R + 'U02_L_1mm_50kHz.npz'); f2, f5 = np.load(WK + 'feld_2MHz.npz'), np.load(WK + 'feld_50kHz.npz')
    n = [str(x[2]) for x in a['namen']] + [str(x) for x in f2['neu']]
    def voll(g, f): Z = np.block([[g['Z'], f['Za'].T], [f['Za'], f['Zn']]]); return (Z + Z.T) / 2
    Z2, Z5 = voll(a, f2), voll(b, f5); w2, w5 = 2 * math.pi * 2e6, 2 * math.pi * 5e4
    return n, Z2.imag / w2, Z5.imag / w5, Z2.real, Z5.real
NAM, L2, L5, R2, R5 = platine(); IX = {k: i for i, k in enumerate(NAM)}
def _psd(M):
    w, v = np.linalg.eigh((M + M.T) / 2); return (v * np.maximum(w, 0)) @ v.T
DLB = _psd((L5 - L2) * 1.069); RBB = _psd(R5 - 0.0537 * WC * DLB)
# ---- Eingangsteil aus der feineren Feldrechnung ZT1s: Pins von U1, C1 und Messstrecke A-C
@functools.lru_cache(1)
def zt1s():
    d = pickle.load(open(R + 'ZT1s/matrix_best.pkl', 'rb')); q = ['D1', 'C1', 'CS', 'D2', 'EF', 'M']; fs = [0., 1e4, 6e4, 3e5, 2e6]; rds = .78e-3 / 3; kap = 1.04
    pins = {}; sch = lambda r, p, m: (r['J1'] - r[p]) + (r[m] - r['J2'])
    # Pinspannungen von U1 gegen seinen Masseanschluss, bezogen auf ein Bauteil im selben Feldbild: VS und CS- auf D1 (vor dem Schalter), A und C auf C409/C410 (hinter dem Schalter);
    # so heben sich die Bezugsunterschiede der beiden Feldrechnungen (U02, ZT1s) heraus. rf: Anteil der Transistorwiderstände, der im Netz als Bauteil gerechnet wird
    zcs = lambda r: (sch(r, 'C409p', 'C409n') + sch(r, 'C410p', 'C410n')) / 2; zd1 = lambda r: sch(r, 'D1p', 'D1n'); vor = ('CS', 'D2', 'EF', 'M')
    for nm, fz, rf in (('VS', lambda r: zd1(r) - sch(r, 'VS', 'GND'), 0.), ('CSN', lambda r: zd1(r) - ((r['J1'] - (r['R4'] + r['emkCSm'])) + (r['GND'] - r['J2'])), 0.), ('A', lambda r: zcs(r) - sch(r, 'A', 'GND'), 1.), ('C', lambda r: zcs(r) - sch(r, 'C', 'GND'), 0.)):
        pins[nm] = {}
        for k in q:
            z2, z6 = fz(d[(k, 2e6)]), fz(d[(k, 6e4)]); l2, l6 = z2.imag / 2 / math.pi / 2e6, z6.imag / 2 / math.pi / 6e4; pins[nm][k] = (l2, (l6 - l2) * 1.08, z6.real - (rf * kap * rds if k in vor else 0.) - .075 * WC * (l6 - l2))
    pol = 2 * math.pi * np.array([2e3, 1.5e4, 8e4, 4e5, 3e6]); ac = {}
    from scipy.optimize import nnls
    for k in q:
        a0 = d[(k, 0.)]['VAC_F'].real - (kap * rds if k not in ('C1', 'D1') else 0); z = np.array([d[(k, f)]['VAC_F'] - (kap * rds if k not in ('C1', 'D1') else 0) - a0 for f in fs[1:]]); s = 2j * math.pi * np.array(fs[1:]); sg = -1. if z[-1].imag < 0 else 1.
        G = np.array([[x * 1e-9] + [1e-3 * x / (x + p) for p in pol] for x in s]); w = 1 / np.abs(z); W = np.vstack([G.real * w[:, None], G.imag * w[:, None]]); y = np.concatenate([z.real * w, z.imag * w]) * sg; c, rest = nnls(W, y); ac[k] = (a0, sg * c[0] * 1e-9, sg * c[1:] * 1e-3, rest)
    # Schleifen des C1-Zweigs
    pot = lambda r, n: {'D1': (r['D1p'], r['D1n']), 'C1': (r['C1p'], r['C1n'])}[n]
    lo = {}
    for k in q:
        r1, r2 = d[(k, 2e6)], d[(k, 6e4)]; p, m = pot(r1, 'C1'); a = (r1['J1'] - p) + (m - r1['J2']); p, m = pot(r2, 'C1'); b = (r2['J1'] - p) + (m - r2['J2']); l2, l6 = a.imag / 2 / math.pi / 2e6, b.imag / 2 / math.pi / 6e4; lo[k] = (l2, max(0, l6 - l2) * 1.08, b.real - .075 * WC * max(0, l6 - l2) if k == 'C1' else 0.)
    return pins, ac, pol, lo, kap
PINS, AC, POLE, C1L, KAPPA = zt1s()
PFAD = {}                                                        # Zuordnung Zweig -> Strompfad der Feldrechnung ZT1s
STD = dict(
 U0=42.0, Rq=SATZ['TYP']['R_quelle_mOhm'] * 1e-3, Lq=SATZ['TYP']['L_quelle_uH'] * 1e-6, kMLCC=.92, kC1=1.0, Vbr1=51.5, Vbr2=51.5, RdT=5.5e-3, V404=.55, R404=.027, RD2=78e-3, LD2=18e-9,
 Lsh1=1.0e-9, Lsh2=1.0e-9, Rsh=.5e-3, T1=1.1, T2=1.1, dvt1=0., dvt4=0., dvt7=0., dvt8=0., kgs=1.0, kgd=1.04, kds=1., kgm=1.0, kgs1=1., kgd1=1.04, Rgi1=1.28, Rgi7=1.01, R13=10., R46=10., R710=10., Rc400=1000., C400=47e-9, R34=180e3, VBST=12.0, VDC415=15.0,
 Vscp1=60e-3, tscp1=2.6e-6, Ihg=.28, Rhg=28., Vrev=-10.5e-3, trev=.63e-6, rcb=1., Vg46=11.5, Vreg=10.4e-3, Vpor=2.45, tauac=50e-9, Cc_en=4e-12, Cg_en=24e-12, C29=0.,
 Vscp2=50e-3, tscp2=3.7e-6, Ipd=3.0, Rpd=1.0, tpd=25e-9, entpr2=1.,
 Ron3=.033, Isat3=200., IOL3=2.98, IOL4=1.98, tft=3.2e-6, Iscp3=45., tscp3=.20e-6, tfall3=.25e-6, trcb=.28e-6, Vovr=49.44, Vovf=46.2, tov=11e-6, tovein=129e-6, tpause=700e-6, C44=0., Cin3='X7R104', nCin3=1, kCin3=1.0, RCin3=0., Lpin3=4e-9, Lc21=5e-9, Rc21=20e-3,
 LkPC=RB['KABEL_J9_L']['typ'] * 1e-6, RkPC=RB['KABEL_J9_R']['typ'] * 1e-3 + 4e-3, C_PC=470e-6, ESR_PC=50e-3, L_PC=.05e-6, P3=35., Lk5=RB['KABEL_J10_L']['typ'] * 1e-6, Rk5=RB['KABEL_J10_R']['typ'] * 1e-3 + 4e-3, C_5V=680e-6, ESR_5V=90e-3, L_5V=2e-6, P4=12.,
 LA=RB['KABEL_J3_L']['typ'] * 1e-6, RA=RB['KABEL_J3_R']['typ'] * 1e-3 + 1e-3, CA=(4 * 286 + 2 * 72) * 1e-6, ESRA=10e-3, LJ7=RB['KABEL_J7_L']['typ'] * 1e-6, RJ7=RB['KABEL_J7_R']['typ'] * 1e-3 + 36e-3, CJ7=404.8e-6, LJ8=RB['KABEL_J8_L']['typ'] * 1e-6, RJ8=RB['KABEL_J8_R']['typ'] * 1e-3 + 66e-3, CJ8=410e-6,
 CE=470e-6, ESR_CE=20e-3, ESL_CE=12e-9, IA3=0., IA5=0., IJ7=0., IJ8=0., wandler=1, antriebe=1, motion=1, haupt=1, Vbus0=None,
 # Fehler: Zeitpunkt, Widerstand, Induktivität
 fehler=None, tF=1e-6, RF=2e-3, LF=30e-9, toff2=-1., toff1=-1., tunterbr=None, tkontakt=None, Varc=25., LE=0.,
 # Abhilfen
 EK=None, MK=0, MKtyp='X7S475', MKL=3e-9, C1typ='X7R104', C1n=1, C1R=0., RCin=None, DNin=None, DNsys=None, D2breit=0, DR415=None, TVSin3=None, VSr=None, C4x=1e-9, C11x=1e-9, R21=49.9, PI1=None, dRC408=0., dLC408=0., Q1typ='ASF10', Q7typ='ASE14', Cj1=0., EKkC=1., EKkR=1., INort='D1', DOut=(.55, .040, 3e-9), RC22=0., C22=1.0, C5x=1e-9, DJ9=None, tau2=2.74e-6)
def vg_regel(I, P):
    """Gate-Spannung von Q4..Q6 im Regelbetrieb (V(AC_REG)); 11,5 V, wenn der Spannungsabfall größer ist"""
    a0 = AC['CS'][0]; f = lambda v: KAPPA * I * P['T1'] / (3 * np.interp(v - P['dvt4'], GR, FT['ASF10']['FG'])) + a0 * I
    if I < .05: I = .05
    if f(P['Vg46']) >= P['Vreg']: return P['Vg46']
    lo, hi = 2.5, P['Vg46']
    for _ in range(50):
        m = (lo + hi) / 2
        if f(m) > P['Vreg']: lo = m
        else: hi = m
    return hi
def pmu(**kw):
    P = dict(STD); unb = set(kw) - set(P); assert not unb, unb; P.update(kw); n = Netz(); n.par = P; n.wc = WC; g = P.get
    # Quelle: Leerlaufspannung, Widerstand und Induktivität von Akku, BMS, Sicherung, Kabel; wahlweise Kontakt
    n.quelle('Q0', 0, P['U0'], 1e-5)
    if P['tunterbr'] is not None: n.schalter('Q0', 'Q1', 1e-6, 1e4, P['tunterbr'], tau=20e-9); n.tvs('Bogen', 'Q0', 'Q1', P['Varc'], 10e-3, .3); n.c('Q1', 0, 1e-9); q1 = 'Q1'
    elif P['tkontakt'] is not None: n.schalter('Q0', 'Q1', 2e3, 1e-12 if not P['haupt'] else 1e-6, P['tkontakt'], tau=20e-9); q1 = 'Q1'
    else: q1 = 'Q0'
    if P['fehler'] == 'AKK':                                       # Kurzschluss mitten im Akkukabel: LF = Kabelstück zwischen Fehlerstelle und Platine
        n.l('Lq', q1, 'KF', L=max(P['Lq'] - P['LF'], .15e-6), R=P['Rq'] * .8); n.l('LK', 'KF', 'J1', L=P['LF'], R=P['LF'] / .75e-6 * 6e-3 + 1e-3)
    else: n.l('Lq', q1, 'J1', L=P['Lq'], R=P['Rq'])
    if not P['haupt']: n.r('J1', 0, 20e3)                      # Eigenverbrauch der Hilfsversorgung und Teiler am Eingang
    # Eingang
    n.l('Rin', 'J1', 'BS', L=P['Lsh1'], R=P['Rsh'], muster=dict(RSH1_1=-1)); n.l('Q1D', 'BS', 'D123', L=.3e-9, muster=dict(Q123D=-1)); n.l('D1', 'J1', 'D1n', L=.8e-9, muster=dict(D1_1=-1, D1_2=1)); n.tvs('D1', 'D1n', 0, P['Vbr1'], P['RdT']); n.c('D1n', 0, 1e-9 + P['Cj1'])
    n.l('C1', 'BS', 'C1n', L=20.8e-9, dL=12e-9, R=58e-3, muster=dict(Q123D=-1, C4910_2=.7, D1_2=.3))   # Differenzschleifen C1-D1 30,6 nH, C1-CS 26 nH bei 2 MHz, 43 nH bei 60 kHz, 61 mOhm wie ZT1s
    if P['C1R'] > 0: n.r('C1n', 'C1m', P['C1R']); n.nk('C1m', 0, P['C1typ'], P['C1n'] * P['kC1'])
    else: n.nk('C1n', 0, P['C1typ'], P['C1n'] * P['kC1'])
    PF = {'D1': 'D1', 'C1': 'C1'}
    # Hauptschalter
    n.fet('Q13', 'D123', 'g1', 'MC', P['Q1typ'], m=3, dvt=P['dvt1'], kron=P['T1'], kgs=P['kgs1'], kgd=P['kgd1'], kds=P['kds']); n.r('HG', 'g1', (P['R13'] + P['Rgi1']) / 3)
    n.l('MC', 'MC', 'S456', L=.3e-9, muster=dict(Q456S=-1)); n.fet('Q46', 'SYS', 'g4', 'S456', 'ASF10', m=3, dvt=P['dvt4'], kron=P['T1'], kgs=P['kgs1'], kgd=P['kgd1'], kds=P['kds']); n.r('DG', 'g4', (P['R46'] + P['Rgi1']) / 3)
    # Systembus
    def bus(name, knoten, muster, L=0., RR=0., pf='CS'): n.l(name, 'SYS', knoten, L=L, R=RR, muster=muster); PF[name] = pf
    bus('C408', 'C408n', dict(C408_1=-1, C408_2=1), .9e-9 + P['dLC408'], 4e-3 + P['dRC408']); n.nk('C408n', 0, 'X7S475', P['kMLCC']); bus('C491', 'C491n', dict(C4910_1=-1, C4910_2=1), .45e-9 + P['dLC408'] / 2, 2e-3 + P['dRC408'] / 2); n.nk('C491n', 0, 'X7S475', 2 * P['kMLCC'])
    if P['D2breit']: bus('D2', 'D2n', dict(D2_1=-1, D2_2=1), .8e-9 + 1e-9, .5e-3, 'D2')
    else: bus('D2', 'D2n', dict(D2_1=-1, D2_2=1), .8e-9 + P['LD2'], P['RD2'], 'D2')
    n.tvs('D2', 'D2n', 0, P['Vbr2'], P['RdT']); n.c('D2n', 0, 1e-9); bus('D404', 'D404n', dict(D404_1=-1, D404_2=1), 2e-9); n.diode('D404', 0, 'D404n', P['V404'], P['R404'], vbr=115, rbr=.5); n.c('D404n', 0, .25e-9)
    if P['EK']:                                                 # gedämpfter Kondensator: C, R, L Zuleitung, Lage
        C, Rr, Lz, ort = P['EK']; mu = dict(EKA=dict(EKA_1=-1, EKA_2=1), EKB=dict(EKB_1=-1, EKB_2=1), TP=dict(C4910_1=-1, EKA_2=1), C409=dict(C4910_1=-1, C4910_2=1))[ort]; bus('EK', 'EKn', mu, Lz, Rr * P['EKkR']); n.c('EKn', 0, C * P['EKkC'])
    if P['MK']: bus('MK', 'MKn', dict(MKR_1=-1, MKR_2=1), P['MKL'] / P['MK'], 3e-3 / P['MK']); n.nk('MKn', 0, P['MKtyp'], P['MK'] * P['kMLCC'])
    if P['DNsys']: V0, Rs, Ls = P['DNsys']; bus('DNs', 'DNsn', dict(D404_1=-1, D404_2=1), Ls); n.diode('DNs', 0, 'DNsn', V0, Rs, vbr=110, rbr=.1); n.c('DNsn', 0, 2e-9)
    if P['INort'] == 'EIN' and (P['RCin'] or P['DNin']): n.l('EIN', 'BS', 'EINp', muster=dict(EIN_1=-1, EIN_2=1)); n.c('EINp', 0, 2e-10); ik, im1, im2 = 'EINp', None, None      # RC-Glied und Klemmdiode hinter RSH1 neben D1
    else: ik, im1 = 'J1', dict(D1_1=-1, D1_2=1)
    if P['RCin']:
        C, typ, Rr, Lz = P['RCin']; n.l('RCin', ik, 'RCn', L=Lz, R=Rr, muster=im1); n.nk('RCn', 0, typ, C * P['kMLCC']) if typ in KTN else n.c('RCn', 0, C)
        if im1: PF['RCin'] = 'D1'
    if P['DNin']:
        V0, Rs, Ls, vb = P['DNin']; n.l('DNi', ik, 'DNn', L=Ls, muster=im1); n.diode('DNin', 0, 'DNn', V0, Rs, vbr=vb, rbr=8e-3); n.c('DNn', 0, 2e-9)
        if im1: PF['DNi'] = 'D1'
    # eFuses mit Wandlern
    for k, iol, Lk, Rk, C, P0 in ((3, P['IOL3'], P['LkPC'] + P['L_PC'], P['RkPC'] + P['ESR_PC'], P['C_PC'], P['P3']), (4, P['IOL4'], P['Lk5'] + P['L_5V'], P['Rk5'] + P['ESR_5V'], P['C_5V'], P['P4'])):
        s = str(k); bus('U' + s, 'IN' + s, {'U%sIN' % s: -1, 'U%sGND' % s: 1}, P['Lpin3'], 0., 'EF'); n.l('C2' + s, 'IN' + s, 'c2' + s, L=P['Lc21'], R=P['Rc21'] + P['RCin3']); n.nk('c2' + s, 0, P['Cin3'], P['nCin3'] * P['kCin3'])
        if P['TVSin3']: n.l('TV' + s, 'IN' + s, 'tv' + s, L=P['TVSin3'][2]); n.tvs('TV' + s, 'tv' + s, 0, P['TVSin3'][0], P['TVSin3'][1]); n.c('tv' + s, 0, 1e-9)
        n.efuse('E' + s, 'IN' + s, 'O' + s, Ron=P['Ron3'], Isat=P['Isat3'], Vd=.65, Rd=9e-3, I3=3 * iol, tft=P['tft'], Iscp=P['Iscp3'], tscp=P['tscp3'], tfall=P['tfall3'], Vrev=-15e-3, trcb=P['trcb'], Ovr=P['Vovr'], Ovf=P['Vovf'], tov=P['tov'], tauov=9.76e3 * P['C44'], IOL=iol, tpause=P['tpause'], tovein=P['tovein'])
        V0d, Rd_, Ld_ = P['DOut']; n.nk('O' + s if P['RC22'] <= 0 else 'cc' + s, 0, 'X7R105', P['C22']); n.l('Do' + s, 'od' + s, 'O' + s, L=Ld_); n.diode('D40' + str(k + 2), 0, 'od' + s, V0d, Rd_, vbr=115, rbr=1)
        if P['RC22'] > 0: n.r('O' + s, 'cc' + s, P['RC22']); n.c('O' + s, 0, 3e-10)
        n.l('J' + ('9' if k == 3 else '10'), 'O' + s, 'J' + ('9n' if k == 3 else '10n'), L=11e-9 if k == 3 else 25e-9, R=6e-3); j = 'J9n' if k == 3 else 'J10n'
        if P['wandler'] and P['DJ9']: n.diode('DJ' + s, j, 'jd' + s, P['DJ9'][0], P['DJ9'][1], vbr=115, rbr=1.); n.c('jd' + s, 0, 3e-10); n.start_dj = 1; j = 'jd' + s      # äußere Schottkydiode in der Leitung zum Wandler
        if P['wandler']: n.l('K' + s, j, 'W' + s, L=Lk, R=Rk); n.c('W' + s, 0, C); n.last('W' + s, 0, P=P0)
        else: n.r(j, 0, 1e4)
    # Motion-Gate
    n.l('RS2', 'SYS', 'R24', L=P['Lsh2'], R=P['Rsh'], muster=dict(RSH2_1=-1)); PF['RS2'] = 'M'; n.l('Q7D', 'R24', 'D7', L=.45e-9, muster=dict(Q7D=-1)); n.l('Q8D', 'R24', 'D8', L=.45e-9, muster=dict(Q8D=-1)); n.l('Q8S', 'S8', 'COM', muster=dict(Q8S=1)); n.l('Q9S', 'COM', 'S9', L=.45e-9, muster=dict(Q9S=-1)); n.l('Q10S', 'COM', 'S10', L=.45e-9, muster=dict(Q10S=-1)); n.l('Q10D', 'D10', 'BUS', muster=dict(Q10D=1))
    for q, d, s, dv in (('Q7', 'D7', 'COM', P['dvt7']), ('Q8', 'D8', 'S8', P['dvt8']), ('Q9', 'BUS', 'S9', 0.), ('Q10', 'D10', 'S10', 0.)): n.fet(q, d, 'g' + q, s, P['Q7typ'], kgm=P['kgm'], dvt=dv, kron=P['T2'], kgs=P['kgs'], kgd=P['kgd'], kds=P['kds']); n.r('PD', 'g' + q, P['R710'] + P['Rgi7'])
    n.diode('D415', 'S10', 'PD', .7, 1., vbr=P['VDC415'], rbr=25.); n.c('PD', 'R4n', P['C400']); n.r('R4n', 0, P['Rc400'])
    if P['motion']: n.quelle('PD', 'S10', P['VBST'], P['R34'])
    else: n.r('PD', 'S10', 1.0)
    # Motion-Bus
    def ab(name, knoten, muster, L=0., RR=0.): n.l(name, 'BUS', knoten, L=L, R=RR, muster=muster)
    for c in ('C312', 'C313'): ab(c, c + 'n', {c + '_1': -1, c + '_2': 1}, P['ESL_CE'], P['ESR_CE']); n.c(c + 'n', 0, P['CE'])
    ab('D60', 'D60n', dict(D60_1=-1, D60_2=1), 2e-9); n.diode('D60', 0, 'D60n', .8, .012, vbr=50.3, rbr=.25); n.c('D60n', 0, 1.5e-9)
    if P['DR415']: V0, Rs, Ls = P['DR415']; ab('R415', 'R415n', dict(R415_1=-1, R415_2=1), Ls); n.diode('DR415', 0, 'R415n', V0, Rs, vbr=115, rbr=.2); n.c('R415n', 0, 1e-9)
    if P['antriebe']:
        ab('A3', 'A3n', dict(J3=-1, J4=1), P['LA'], P['RA'] + P['ESRA']); n.c('A3n', 0, P['CA']); ab('A5', 'A5n', dict(J5=-1, J6=1), P['LA'], P['RA'] + P['ESRA']); n.c('A5n', 0, P['CA']); ab('J7', 'J7n', dict(J7_1=-1, J7_2=1), P['LJ7'], P['RJ7']); n.c('J7n', 0, P['CJ7']); ab('J8', 'J8n', dict(J8_1=-1, J8_2=1), P['LJ8'], P['RJ8']); n.c('J8n', 0, P['CJ8'])
        for k, i in (('A3n', P['IA3']), ('A5n', P['IA5']), ('J7n', P['IJ7']), ('J8n', P['IJ8'])): n.last(k, 0, I=i)
    elif P['IA3'] or P['IA5']: ab('A3', 'A3n', dict(J3=-1, J4=1), .9e-6, .012); n.r('A3n', 0, P['U0'] / (P['IA3'] + P['IA5']))   # Lastwiderstand am Prüfstand
    if not P['motion']: n.r('BUS', 0, 22e3)
    # Fehlerstellen
    fe = P['fehler']
    if fe:
        gg = 1 / P['RF']; t = P['tF']; schl = (lambda: n.schalter('Fn', 0, gg, 1e-6, t)) if t >= 0 else (lambda: n.r('Fn', 0, P['RF']))
        if fe == 'J3': ab('F3', 'Fn', dict(J3=-1, J4=1), P['LF']); schl()
        elif fe == 'J8': ab('F8', 'Fn', dict(J8_1=-1, J8_2=1), P['LF']); schl()
        elif fe == 'SYS': bus('FS', 'Fn', dict(C4910_1=-1, C4910_2=1), P['LF']); schl()
        elif fe in ('J9', 'J10'): n.l('F9', fe + 'n', 'Fn', L=P['LF']); schl()
        elif fe == 'BATT': n.l('FB', 'J1', 'Fn', L=P['LF']); schl()
        elif fe == 'AKK': n.l('FK', 'KF', 'Fn', L=20e-9); schl()
        else: raise ValueError(fe)
    # Steuerung U1
    vg4 = P['Vg46']; I0 = (P['IA3'] + P['IA5'] + P['IJ7'] + P['IJ8']) * (P['motion'] > 0) + ((P['P3'] + P['P4']) / P['U0'] if P['wandler'] else 0.)
    if P['Vreg'] > 0: vg4 = vg_regel(max(I0, .05), P)
    n.vg4 = vg4; n.c('HG', 'MC', 2e-10); n.c('DG', 'MC', 2e-10); n.c('PD', 'S10', 2e-10); n.quelle('HG', 'MC', 11.1 if P['haupt'] else 0., 2e5 if P['haupt'] else 10.); n.quelle('DG', 'MC', vg4 if P['haupt'] else 0., 1e5)
    n.u1.update(Vscp1=P['Vscp1'], tscp1=P['tscp1'], tau1=3.65e3 * P['C5x'], Rsh1=P['Rsh'], Lsh1=P['Lsh1'], Ihg=P['Ihg'], Rhg=P['Rhg'], Vrev=P['Vrev'], trev=P['trev'], rcb=P['rcb'], kappa=KAPPA, Idg=2.67, Rdg=1.5, Vfwd=.177, tfwd=1.94e-6, Isrc=18.5e-3, Vg46=11.5, Vpor=P['Vpor'], tauac=P['tauac'], toff1=P['toff1'])
    n.u2.update(Vscp2=P['Vscp2'] if P['motion'] else 1e9, tscp2=P['tscp2'], tau2=P['tau2'], Rsh2=P['Rsh'], Lsh2=P['Lsh2'], Ipd=P['Ipd'], Rpd=P['Rpd'], tpd=P['tpd'], toff2=P['toff2'], entpr2=P['entpr2'])
    n.quelle('EN', 0, 1.65, 50e3); n.c('SYS', 'EN', P['Cc_en']); n.c('EN', 0, P['Cg_en'] + P['C29'])
    # Vorschlag Schutzbeschaltung der Pins von U1 (Abhilfe): Rv, Cv, Diode MAIN_COMMON -> VS, Klemme an Masse
    if P['PI1']: Rv, Cv, dio = P['PI1']; n.k('VSp')
    m = len(n.Lz); nz = [z['name'] for z in n.Lz]
    # Fühlzeilen
    def pin(nm, f=1.):
        a = np.zeros((3, m))
        for i, k in enumerate(nz):
            if k in PF: a[:, i] = [f * x for x in PINS[nm][PF[k]]]
        return a
    S = np.zeros((len(NAM), m))
    for i, z in enumerate(n.Lz):
        for k, x in z['muster'].items(): S[IX[k], i] = x
    n.U['VS'] = pin('VS'); n.U['CSN1'] = pin('CSN'); n.U['A1'] = pin('A'); n.U['C1p'] = pin('C'); iD, iC = nz.index('D1'), nz.index('C491'); n.U['VS'][0, iD] += .8e-9; n.U['CSN1'][0, iD] += .8e-9
    for k in ('A1', 'C1p'): n.U[k][0, iC] += .45e-9 + P['dLC408'] / 2; n.U[k][2, iC] += 2e-3 + P['dRC408'] / 2
    sz = np.zeros((3, m)); sz[0, iC] = .45e-9 + P['dLC408'] / 2; sz[2, iC] = 2e-3 + P['dRC408'] / 2; n.U['SYSz'] = sz        # Spannung unmittelbar am Kupfer bei C409/C410 (nicht hinter dem Reihenwiderstand)
    if 'EIN' in nz:                                               # Anschlüsse von U1 bei Strom über das neue Klemmglied: Spannung an dessen Lötflächen, bezogen auf D1
        iE, iR = nz.index('EIN'), nz.index('Rin'); pE = S[:, iE] + S[:, iR]; pD = S[:, iD]; z = [-(pE @ L2 @ pE + P['Lsh1'] - pD @ L2 @ pE), -(pE @ DLB @ pE - pD @ DLB @ pE), -(pE @ RBB @ pE + P['Rsh'] - pD @ RBB @ pE)]
        for k in ('VS', 'CSN1'): n.U[k][:, iE] = z
    n.U['OUTVS'] = n.U['A1'] - n.U['VS']
    ug = IX['U2GND']; gnd2 = np.array([L2[ug] @ S, DLB[ug] @ S, RBB[ug] @ S]); M2 = np.load(R + 'U02_M_leitungen_2MHz.npz'); M5 = np.load(R + 'U02_M_leitungen_50kHz.npz')
    def leit(k): a = np.zeros(len(NAM)); b = np.zeros(len(NAM)); a[:49] = M2[k].real; b[:49] = (M5[k].real - M2[k].real) * 1.069; return np.array([a @ S, b @ S, np.zeros(m)])
    n.U['GND2'] = gnd2; n.U['CSN2'] = -leit('CSN') - gnd2; n.U['SRC2'] = -leit('SRC') - gnd2; d = leit('CSN') - leit('CSP'); i2 = nz.index('RS2'); d[0, i2] += P['Lsh2']; d[2, i2] += P['Rsh']; n.U['SH2'] = d
    i1 = nz.index('Rin'); e = np.zeros((3, m)); e[0, i1] = P['Lsh1']; e[2, i1] = P['Rsh']; n.U['SH1'] = e
    # Messreihen
    n.mess('U1.VS', [('D1n', 1)], [('VS', 1)], lo=-1, hi=70); n.mess('U1.CS-', [('D1n', 1)], [('CSN1', 1)], lo=-1, hi=70); n.mess('U1.CSD', [], [('SH1', 1)], tau=P['R21'] * P['C4x'], lo=-.3, hi=.3); n.mess('U1.A', [('C491n', 1), ('S456', 1), ('SYS', -1)], [('A1', 1)], lo=-65, hi=70); n.mess('U1.C', [('C491n', 1)], [('C1p', 1)], lo=-1, hi=70)
    n.mess('U1.OUT-VS', [('C491n', 1), ('S456', 1), ('SYS', -1), ('D1n', -1)], [('OUTVS', 1)], lo=-65, hi=16.5); n.mess('U1.CAP-OUT', [('D1n', 1), ('C491n', -1), ('S456', -1), ('SYS', 1)], [('OUTVS', -1)], konst=13.2, lo=-.3, hi=85); n.mess('U1.C-A', [('SYS', 1), ('S456', -1)], lo=-5, hi=85); n.mess('U1.HG-OUT', [('HG', 1), ('MC', -1)], lo=-.3, hi=15); n.mess('U1.DG-A', [('DG', 1), ('MC', -1)], lo=-.3, hi=15); n.mess('U1.EN', [('EN', 1)], lo=.7, hi=1e9)
    n.mess('U2.SRC', [('S10', 1)], [('SRC2', 1)], lo=-30, hi=100); n.mess('U2.CS-', [('R24', 1)], [('CSN2', 1)], lo=-1, hi=100); n.mess('U2.CS-SRC', [('R24', 1), ('S10', -1)], [('CSN2', 1), ('SRC2', -1)], lo=-60, hi=100); n.mess('U2.CSD', [], [('SH2', 1)], tau=100. * P['C11x'], lo=-.3, hi=.3); n.mess('U2.PD-SRC', [('PD', 1), ('S10', -1)], lo=-.3, hi=16)
    for s in '34': n.mess('U%s.IN' % s, [('IN' + s, 1)], lo=-.3, hi=67); n.mess('U%s.OUT' % s, [('O' + s, 1)], lo=-.3, hi=67)
    n.mess('SYS', [('C491n', 1)], [('SYSz', 1)], lo=0, hi=60); n.mess('BUS', [('BUS', 1)], lo=0, hi=100); n.mess('J1', [('J1', 1)], lo=-.3, hi=85); n.mess('U30.IN', [('D60n', 1)], lo=-.3, hi=105); n.mess('C312', [('C312n', 1)], lo=0, hi=100)
    if P['wandler']: n.mess('PC', [('W3', 1)], lo=22.6)
    else: n.mess('PC', [('J9n', 1)])
    n.mess('EKV', [('EKn', 1)] if P['EK'] else [('SYS', 1)], lo=0, hi=63)
    n.u1k = [n.k('HG'), n.k('MC'), n.k('DG'), n.k('S456'), n.k('SYS'), i1, 0, -1, n.k('MC')]; n.u2k = [n.k('PD'), n.k('S10'), i2, list(n.U).index('SH2') if 0 else -1]
    n.mess('SH1', [], [('SH1', 1)]); n.mess('SH2', [], [('SH2', 1)])
    # A-C
    A0, AL, AR = np.zeros(m), np.zeros(m), np.zeros((m, len(POLE)))
    for i, k in enumerate(nz):
        if k in PF: a = AC[PF[k]]; A0[i], AL[i], AR[i] = a[0], a[1], a[2]
    n.ac = (A0, AL, AR, POLE)
    def koppel(s):
        return S.T @ L2 @ S, _psd(S.T @ DLB @ S), _psd(S.T @ RBB @ S)
    n.koppel = koppel
    # Startwerte
    n.start = {k: 0. for k in ('RCn',) if 0}; U = P['U0']; n.start.update({k: 0. for k in ('od3', 'od4')}); n.start.update(EN=1.65, HG=U + 11, g1=U + 11, DG=U + vg4, g4=U + vg4, PD=U + (12 if P['motion'] else 0))
    if not P['motion']: n.start.update({k: 0. for k in ('BUS', 'D10', 'A3n', 'A5n', 'J7n', 'J8n', 'C312n', 'C313n', 'D60n', 'R415n')}); n.start.update({'gQ%d' % k: U for k in (7, 8, 9, 10)})
    if not P['haupt']: n.start = {k: 0. for k in n.kn if k != 'Q0'}; n.start['EN'] = 1.65
    if P['fehler'] == 'J3' and P['tF'] < 0:                        # Kurzschluss besteht schon: Bus und Antriebe nahe 0 V, Gates im Regelbereich
        n.start.update({k: 1. for k in ('BUS', 'D10', 'A3n', 'A5n', 'J7n', 'J8n', 'C312n', 'C313n', 'D60n', 'R415n', 'Fn', 'COM', 'S8', 'S9', 'S10', 'R4n')}); n.start.update({'gQ%d' % k: 1. + P['VBST'] for k in (7, 8, 9, 10)}); n.start["PD"] = 1. + P["VBST"]; n.start.update({k: P['U0'] - 3. for k in ('SYS', 'J1', 'BS', 'MC', 'R24', 'D7', 'D8')})
    return n
if __name__ == '__main__':
    import time
    print('A-C-Strecke (R0, L unendlich, Restfehler der Anpassung):'); [print('  %-3s R0 %.3f mOhm, L %.3f nH, Glieder %s mOhm, Rest %.3f' % (k, a[0] * 1e3, a[1] * 1e9, np.round(a[2] * 1e3, 3), a[3])) for k, a in AC.items()]
    n = pmu(IA3=22.5, IA5=22.5, toff2=1e-6); L, dL, Rr = n.matrizen(); ev = np.linalg.eigvalsh(L); print('Zweige %d, Knoten %d, kleinster/größter Eigenwert L %.3g / %.3g nH' % (len(n.Lz), len(n.kn), ev[0] * 1e9, ev[-1] * 1e9))
    t = time.time(); e = n.lauf(30e-6); print('Laufzeit %.2f s, %d Schritte, %d Newton, %d verworfen, Fehler %d' % (time.time() - t, e['schritte'], e['newton'], e['verworfen'], e['fehler']))
    for k in ('U1.VS', 'U1.CS-', 'U1.CSD', 'U1.A', 'U1.C', 'U1.C-A', 'U1.OUT-VS', 'U1.EN', 'U2.SRC', 'U2.CS-', 'U2.CSD', 'U2.PD-SRC', 'U3.IN', 'U3.OUT', 'U4.IN', 'SYS', 'BUS', 'J1'): x = e[k]; print('  %-10s %8.2f .. %8.2f  (%.2f / %.2f µs)  33 ns %+.0f/%+.0f 100 ns %+.0f/%+.0f V/µs' % (k, x['min'], x['max'], x['tmin'] * 1e6, x['tmax'] * 1e6, x['s33p'], x['s33n'], x['s100p'], x['s100n']))
    print(e['U1'], e['U2'], e['E_E3'], e['E_E4']); print({k: tuple(round(q, 1) for q in v) for k, v in e['iL'].items()})
