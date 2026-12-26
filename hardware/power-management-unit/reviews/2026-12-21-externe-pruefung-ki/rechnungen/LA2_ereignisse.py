#!/usr/bin/python3.12
"""LA2: schnelle Ereignisse (Mikrosekunden) mit dem eigenen Löser: Streuung, Eckfälle, Auswertung gegen die absoluten Grenzwerte.
Ziehung: äußere Größen nach stand/randbedingungen.json (dreieckig im Logarithmus), Bausteine nach Datenblattgrenzen und Eichung W03 (dreieckig).
Aufruf als Modul oder: LA2_ereignisse.py <Variante> <N> [Ereignis ...]"""
import sys, json, time, os; sys.dont_write_bytecode = True
os.environ.setdefault('OMP_NUM_THREADS', '1')
from LA2_pmu import *
r_ = lambda k: (RB[k]['min'], RB[k]['typ'], RB[k]['max'])
# Name: (Parameterfunktion, min, typ, max, logarithmisch)
AUSSEN = {
 'Rq': (lambda x: dict(Rq=x * 1e-3), 23.9, 40.8, 81.6, 1), 'Lq': (lambda x: dict(Lq=x * 1e-6), *r_('L_QUELLE'), 1), 'U0': (lambda x: dict(U0=x), 31.5, 38., 42., 0),
 'C_PC': (lambda x: dict(C_PC=x * 1e-6), *r_('C_PC'), 1), 'ESR_PC': (lambda x: dict(ESR_PC=x * 1e-3), *r_('ESR_PC'), 1), 'L_PC': (lambda x: dict(L_PC=x * 1e-6), *r_('L_PC'), 1), 'J9m': (lambda x: dict(LkPC=x * .75e-6, RkPC=x * 52e-3 + 4e-3), .2, .5, 1., 1),
 'C_5V': (lambda x: dict(C_5V=x * 1e-6), *r_('C_5V'), 1), 'ESR_5V': (lambda x: dict(ESR_5V=x * 1e-3), *r_('ESR_5V'), 1), 'L_5V': (lambda x: dict(L_5V=x * 1e-6), *r_('L_5V'), 1), 'J10m': (lambda x: dict(Lk5=x * .75e-6, Rk5=x * 52e-3 + 4e-3), .2, .5, 1., 1),
 'CAnt': (lambda x: dict(CA=x * 1288e-6, CJ7=x * 404.8e-6), .4, 1., 1.8, 1), 'Arm': (lambda x: dict(LA=x * .75e-6, RA=x * 9.9e-3 + 1e-3), .5, 1.2, 2.5, 1), 'P3': (lambda x: dict(P3=x), 25., 35., 65., 0)}
INNEN = {
 'Vscp2': (lambda x: dict(Vscp2=x), 42.9e-3, 50e-3, 57.3e-3, 0), 'tscp2': (lambda x: dict(tscp2=x), 2.7e-6, 3.7e-6, 5e-6, 0), 'Rpd': (lambda x: dict(Rpd=x), .69, 1., 1.4, 0), 'kgs': (lambda x: dict(kgs=x), .6, 1., 1.4, 0), 'kgd': (lambda x: dict(kgd=x), .35, 1.04, 2.2, 0),
 'Rgi7': (lambda x: dict(Rgi7=x), .5, 1.01, 2.01, 0), 'dvt': (lambda x: dict(dvt7=x), -.5, 0., .7, 0), 'dvt8': (lambda x: dict(dvt8=x), -.5, 0., .7, 0), 'VBST': (lambda x: dict(VBST=x), 11., 12., 13., 0), 'VDC415': (lambda x: dict(VDC415=x), 13.8, 15., 15.9, 0),
 'Vscp1': (lambda x: dict(Vscp1=x), 51.1e-3, 60e-3, 67e-3, 0), 'tscp1': (lambda x: dict(tscp1=x), 1.8e-6, 2.6e-6, 5.5e-6, 0), 'Rhg': (lambda x: dict(Rhg=x), 20., 28., 42., 0), 'Ihg': (lambda x: dict(Ihg=x), .2, .28, .45, 0), 'kgs1': (lambda x: dict(kgs1=x), .6, 1., 1.4, 0), 'kgd1': (lambda x: dict(kgd1=x), .35, 1.04, 2.2, 0), 'Rgi1': (lambda x: dict(Rgi1=x), .6, 1.28, 2.6, 0),
 'Vrev': (lambda x: dict(Vrev=x), -16e-3, -10.5e-3, -5e-3, 0), 'trev': (lambda x: dict(trev=x), .46e-6, .63e-6, .90e-6, 0), 'Vreg': (lambda x: dict(Vreg=x), 3.6e-3, 10.4e-3, 13.7e-3, 0), 'Vg46': (lambda x: dict(Vg46=x), 9.2, 11.5, 14., 0),
 'Vbr1': (lambda x: dict(Vbr1=x), 48.5, 51.5, 55., 0), 'Vbr2': (lambda x: dict(Vbr2=x), 48.5, 51.5, 55., 0), 'kMLCC': (lambda x: dict(kMLCC=x), .70, .92, 1.05, 0), 'kC1': (lambda x: dict(kC1=x, kCin3=x), .75, .95, 1.1, 0),
 'Vovr': (lambda x: dict(Vovr=x, Vovf=x * 46.2 / 49.44), 48.2, 49.44, 50.7, 0), 'tov': (lambda x: dict(tov=x), 8.5e-6, 11e-6, 14e-6, 0), 'tft': (lambda x: dict(tft=x), 2.2e-6, 3.2e-6, 4.5e-6, 0), 'tscp3': (lambda x: dict(tscp3=x), .05e-6, .2e-6, 1e-6, 0), 'tfall3': (lambda x: dict(tfall3=x), .13e-6, .25e-6, .45e-6, 0), 'trcb': (lambda x: dict(trcb=x), .15e-6, .28e-6, .4e-6, 0), 'Isat3': (lambda x: dict(Isat3=x), 100., 180., 300., 0),
 'T1': (lambda x: dict(T1=x), .95, 1.15, 1.6, 0), 'T2': (lambda x: dict(T2=x), .95, 1.15, 1.6, 0), 'Lsh1': (lambda x: dict(Lsh1=x), .3e-9, 1e-9, 2.5e-9, 0), 'Lsh2': (lambda x: dict(Lsh2=x), .3e-9, 1e-9, 2.5e-9, 0), 'ESR_CE': (lambda x: dict(ESR_CE=x), 6e-3, 20e-3, 40e-3, 0), 'Vpor': (lambda x: dict(Vpor=x), 2.1, 2.45, 2.7, 0), 'Rc400': (lambda x: {}, 0, 0, 0, 0), 'EKkC': (lambda x: dict(EKkC=x), .6, .95, 1.2, 0), 'EKkR': (lambda x: dict(EKkR=x), .5, 1., 3.2, 1)}
def dreieck(u, a, b, c):
    if c <= a: return a
    f = (b - a) / (c - a); return a + math.sqrt(u * (c - a) * (b - a)) if u < f else c - math.sqrt((1 - u) * (c - a) * (c - b))
def ziehung(rng, fest=()):
    p = {}
    for D in (AUSSEN, INNEN):
        for k, (f, a, b, c, lg) in D.items():
            u = rng.random()
            if k in fest: continue
            p.update(f(math.exp(dreieck(u, math.log(a), math.log(b), math.log(c))) if lg else dreieck(u, a, b, c)))
    p['rcb'] = 1. if rng.random() < .6 else 2.                          # Rückstromvergleicher: Entprellung oder Speicherung (offen, W03)
    return p
def _satz(s): return dict(U0=s['U0_V'], Rq=s['R_quelle_mOhm'] * 1e-3, Lq=s['L_quelle_uH'] * 1e-6, C_PC=s['C_PC_uF'] * 1e-6, ESR_PC=s['ESR_PC_mOhm'] * 1e-3, L_PC=s['L_PC_uH'] * 1e-6, C_5V=s['C_5V_uF'] * 1e-6, ESR_5V=s['ESR_5V_mOhm'] * 1e-3, L_5V=s['L_5V_uH'] * 1e-6)
SCHNELL = dict(kgs=.6, kgd=.35, Rgi7=.5, Rpd=.69, kgs1=.6, kgd1=.35, Rgi1=.6, Rhg=20., Ihg=.45, tfall3=.13e-6, tscp3=1e-6, Isat3=300., kMLCC=.70, kC1=.75, kCin3=.75, Lsh1=2.5e-9, Lsh2=2.5e-9, Vbr1=55., Vbr2=55., Vscp2=57.3e-3, tscp2=5e-6, Vscp1=67e-3, tscp1=5.5e-6, VDC415=15.9, VBST=13., trev=.46e-6, Vrev=-5e-3)
LANGSAM = dict(kgs=1.4, kgd=2.2, Rgi7=2.01, Rpd=1.4, kgs1=1.4, kgd1=2.2, Rgi1=2.6, Rhg=42., Ihg=.2, tfall3=.45e-6, tscp3=.05e-6, Isat3=100., kMLCC=.85, kC1=.9, kCin3=.9, Vbr1=50., Vbr2=50., Vscp2=57.3e-3, tscp2=5e-6, Vscp1=67e-3, tscp1=5.5e-6, trev=.90e-6, Vrev=-16e-3, VBST=11.)
ECKEN = {}
for sn in ('KS_HART', 'TYP', 'KS_WEICH'):
    for bn, b in (('typ', {}), ('schnell', SCHNELL), ('langsam', LANGSAM)): ECKEN[sn + '/' + bn] = dict(_satz(SATZ[sn]), **b)
for bn, b in (('typ', {}), ('schnell', SCHNELL), ('langsam', LANGSAM)): ECKEN['LEER/' + bn] = dict(_satz(SATZ['KS_WEICH' if bn != 'typ' else 'TYP']), U0=33.0, **b)
# ---------------------------------------------------------------- Ereignisse: Name -> (feste Parameter, Dauer, zusätzliche Ziehung)
def st(I, **k): return dict(IA3=.5 * I, IA5=.5 * I, toff2=1e-6, **k)
ER = {}
for I in (5, 25, 45, 60, 80, 110): ER['Stopp %d A' % I] = (st(I), 45e-6, {})
for I in (25, 45, 80): ER['Stopp %d A ohne Wandler' % I] = (st(I, wandler=0), 45e-6, {}); ER['Stopp %d A ohne Antriebe' % I] = (st(I, antriebe=0), 45e-6, {})
ER['Überstrom U1 90 A'] = (dict(IA3=30., IA5=30., IJ7=15., IJ8=12., toff1=1e-6, Vscp2=9.), 45e-6, {'IA3': (lambda x: dict(IA3=x, IA5=x), 18., 30., 36., 0)})
FK = {'LF': (lambda x: dict(LF=x * 1e-9), 5., 30., 100., 1), 'RF': (lambda x: dict(RF=x * 1e-3), .5, 2., 10., 1)}
ER['Kurzschluss J3/J4 Klemme'] = (dict(fehler='J3', LF=30e-9, RF=2e-3), 45e-6, FK); ER['Kurzschluss J3 aus 45 A'] = (dict(fehler='J3', LF=30e-9, RF=2e-3, IA3=22.5, IA5=22.5), 45e-6, FK)
for l in (.3, 1., 3.): ER['Kurzschluss Armkabel %g m' % l] = (dict(fehler='J3', LF=l * .75e-6 + 5e-9, RF=l * 9.9e-3 + 5e-3), 45e-6 + l * 12e-6, {'LF': (lambda x, l=l: dict(LF=l * x * 1e-6 + 5e-9), .55, .75, 1.5, 1), 'RF': (lambda x, l=l: dict(RF=l * 9.9e-3 + x * 1e-3), .5, 5., 50., 1)})
ER['Kurzschluss Armkabel 1 m ohne Antriebe und Wandler'] = (dict(fehler='J3', LF=.755e-6, RF=14.9e-3, antriebe=0, wandler=0), 60e-6, {})
FG = {'LF': (lambda x: dict(LF=x * .75e-6 + 5e-9, RF=x * 9.9e-3 + 5e-3), .05, 1., 3., 1)}
ER['Freigabe auf Kurzschluss, Trennen durch U2'] = (dict(fehler='J3', tF=-1., LF=.755e-6, RF=14.9e-3, VBfest=5.05, Vscp2=9., toff2=1e-6), 30e-6, FG)
ER['Freigabe auf Kurzschluss, Abbruch durch Firmware'] = (dict(fehler='J3', tF=-1., LF=.755e-6, RF=14.9e-3, VBfest=4.0, Vscp2=9., toff2=1e-6), 30e-6, FG)
ER['Kurzschluss J8'] = (dict(fehler='J8', LF=60e-9, RF=8e-3), 50e-6, {'LF': (lambda x: dict(LF=x * .75e-6 + 30e-9, RF=x * 39e-3 + 5e-3), .02, .15, 1.5, 1)})
ER['Kurzschluss J9'] = (dict(fehler='J9', LF=30e-9, RF=5e-3), 30e-6, {'LF': (lambda x: dict(LF=x * .75e-6 + 30e-9, RF=x * 52e-3 + 5e-3), .005, .03, 1., 1)}); ER['Kurzschluss J10'] = (dict(fehler='J10', LF=30e-9, RF=5e-3), 30e-6, {'LF': (lambda x: dict(LF=x * .75e-6 + 30e-9, RF=x * 52e-3 + 5e-3), .005, .03, 1., 1)})
FS = {'LF': (lambda x: dict(LF=x * 1e-9), 1., 10., 30., 1), 'RF': (lambda x: dict(RF=x * 1e-3), 1., 3., 15., 1)}
ER['Kurzschluss Systembus, Motion ein'] = (dict(fehler='SYS', LF=10e-9, RF=3e-3), 40e-6, FS); ER['Kurzschluss Systembus, Motion aus'] = (dict(fehler='SYS', LF=10e-9, RF=3e-3, motion=0), 40e-6, FS)
ER['Kurzschluss Akkuzuleitung'] = (dict(fehler='AKK', LF=.4e-6, RF=8e-3), 25e-6, {'LF': (lambda x: dict(LF=x * 1e-6), .15, .4, 1., 1)}); ER['Kurzschluss an J1/J2'] = (dict(fehler='BATT', LF=30e-9, RF=5e-3), 25e-6, {'LF': (lambda x: dict(LF=x * 1e-9), 10., 40., 300., 1)})
ER['Anstecken Akku'] = (dict(tkontakt=1e-6, haupt=0, motion=0), 25e-6, {})
ER['Unterbrechung Akkuleitung 50 A'] = (dict(IA3=25., IA5=25., tunterbr=1e-6), 60e-6, {'LE': (lambda x: dict(Varc=x), 15., 25., 60., 1)})
ER['Rückspeisung 8,6 A'] = (dict(rueck=8.6), 60e-6, {}); ER['Rückspeisung 15 A'] = (dict(rueck=15.), 60e-6, {})
ER['Wackelkontakt, Bus 8 V tiefer'] = (dict(kontakt=8.), 60e-6, {'dU': (lambda x: dict(kontakt=x), 2., 8., 18., 0)})
# Messgrößen: (Reihe, Richtung, Grenzwert)
GR_ = [('U1.VS', 'min', -1.), ('U1.VS', 'max', 70.), ('U1.CS-', 'min', -1.), ('U1.CS-', 'max', 70.), ('U1.CSD', 'abs', .3), ('U1.C', 'min', -1.), ('U1.C', 'max', 70.), ('U1.C-A', 'max', 85.), ('U1.C-A', 'min', -5.), ('U1.OUT-VS', 'min', -65.), ('U1.OUT-VS', 'max', 16.5), ('U1.CAP-OUT', 'max', 85.), ('U1.CAP-OUT', 'min', -.3), ('J1', 'min', -.3), ('U2.SRC', 'min', -30.), ('U2.CS-', 'min', -1.), ('U2.CS-SRC', 'max', 100.), ('U2.CS-SRC', 'min', -60.), ('U2.CSD', 'abs', .3), ('U2.PD-SRC', 'max', 16.), ('U2.CS-', 's33', 60.), ('U2.CS-', 's100', 60.), ('U2.CS-', 'n33', 60.), ('U2.CS-', 'n100', 60.),
       ('U3.IN', 'max', 67.), ('U4.IN', 'max', 67.), ('U3.IN', 'min', -.3), ('U4.IN', 'min', -.3), ('U3.OUT', 'min', -.3), ('U4.OUT', 'min', -.3), ('U30.IN', 'min', -.3), ('C312', 'min', 0.), ('SYS', 'max', 60.), ('SYS', 'min', 0.), ('EKV', 'max', 63.), ('U1.EN', 'min', .41)]
def rechne(p, var, dauer, ndump=0):
    q = dict(p); kon = q.pop('kontakt', None); rue = q.pop('rueck', None); vb = q.pop('VBfest', None); q.update(var)
    if vb is not None: q.update(VBST=vb, dvt7=0., dvt8=0.)           # Strom beim Trennen ist durch die Schwelle von U2 oder den Abbruch gegeben
    if kon is not None:
        # Wackelkontakt: Akku war getrennt, alle Knoten um kon Volt tiefer und stromlos; der Kontakt schließt bei 1 µs
        q.update(P3=0., P4=0., IA3=0., IA5=0.); U = q.get('U0', STD['U0']); n1 = pmu(**dict(q, U0=U - kon)); n1.lauf(0.); n2 = pmu(**dict(q, tkontakt=1e-6)); v = np.array([n1.v0[k] if k in n1.v0 else n1.v0['J1'] for k in n2.kn])
        v[n2.kn['Q0']] = U; v[n2.kn['Q1']] = n1.v0['J1']; z = np.zeros(len(n2.Lz)); return n2.lauf(dauer, v0=(v, z, z), ndump=ndump)
    if rue is not None:
        # Rückspeisung: stationär fließen rue Ampere rückwärts in den Akku; das Gate von Q4..Q6 ist durch die Regelung gerade so weit zurückgenommen, dass V(A)-V(C) die Schwelle erreicht (ungünstigster stationärer Fall)
        P = dict(STD); P.update(q); I = rue; ziel = abs(P['Vrev']) * 1.03; a0 = AC['CS'][0]; f = lambda v: KAPPA * I * P['T1'] / (3 * np.interp(v, GR, FT['ASF10']['FG'])) + a0 * I
        vg = 11.5
        if f(11.5) < ziel:
            lo, hi = 2.5, 11.5
            for _ in range(50):
                m_ = (lo + hi) / 2
                if f(m_) > ziel: lo = m_
                else: hi = m_
            vg = lo
        q.update(IA3=-(rue + (P['P3'] + P['P4']) / P['U0']) / 2, IA5=-(rue + (P['P3'] + P['P4']) / P['U0']) / 2, Vreg=0., Vg46=vg); return pmu(**q).lauf(dauer, ndump=ndump)
    return pmu(**q).lauf(dauer, ndump=ndump)
def werte(e):
    w = {}
    for r, art, g in GR_:
        x = e[r]; w[r + '|' + art] = max(abs(x['min']), abs(x['max'])) if art == 'abs' else x[art]
    w.update({'t(VS<-1)': e['U1.VS']['tlo'], 't(IN3>67)': e['U3.IN']['thi'], 'VDS Q1-3': e['F_Q13']['vds'], 'VDS Q4-6': e['F_Q46']['vds'], 'VDS Q7': e['F_Q7']['vds'], 'VDS Q8': e['F_Q8']['vds'], 'VDS Q9': e['F_Q9']['vds'], 'Iav Q7/8': max(e['F_Q7']['Iav'], e['F_Q8']['Iav']), 'Iav Q1-3': e['F_Q13']['Iav'] / 3, 'Eav Q7/8': max(e['F_Q7']['Eav'], e['F_Q8']['Eav']), 'E Q7/8': max(e['F_Q7']['E'], e['F_Q8']['E']), 'E Q1-3': e['F_Q13']['E'] / 3,
              'I D1': max(e['Z_D1']['Imax'], -e['Z_D1']['Imin']), 'E D1': e['Z_D1']['E'], 'I D2': e['Z_D2']['Imax'], 'E D2': e['Z_D2']['E'], 'I D404': e['Z_D404']['Imax'], 'I(U3) rück': -e['E_E3']['Imin'], 'I(U4) rück': -e['E_E4']['Imin'], 'U2 Ioff': e['U2']['Ioff'], 'U2 toff': e['U2']['toff'], 'U1 toff': e['U1']['toff'], 'U1 Ioff': e['U1']['Ioff'], 'U1 trev': e['U1']['trev'], 'U1 Imin': e['U1']['Imin'], 'tpor': e['U1']['tpor'], 'porvor': e['U1']['porvor'], 'OVP3': e['E_E3']['tovp'], 'OVP4': e['E_E4']['tovp'], 'taus3': e['E_E3']['taus'], 'taus4': e['E_E4']['taus'], 'tEN': e['U1.EN']['tlo'], 'fehler': e['fehler'], 'SYSende': e['vend']['SYS'], 'Iek': max(abs(x) for x in e['iL'].get('EK', (0, 0))), 'PCmin': e['PC']['min']}); return w
def reihe(name, var, N=100, seed=11, ecken=True):
    fix, dauer, zus = ER[name]; rng = np.random.default_rng(seed); W = []; T = []
    faelle = [('typ', {})]
    if ecken:
        for k, q in ECKEN.items(): faelle.append((k, q))
        for k in ('KS_HART/schnell', 'KS_HART/langsam', 'KS_WEICH/schnell'):
            for g in (1, 3):
                z = {}
                for f in zus.values(): z.update(f[0](f[g]))
                if zus: faelle.append((k + ('/klein' if g == 1 else '/gross'), dict(ECKEN[k], **z)))
    for i in range(N):
        p = ziehung(rng)
        for k, f in zus.items(): u = rng.random(); p.update(f[0](math.exp(dreieck(u, math.log(f[1]), math.log(f[2]), math.log(f[3]))) if f[4] else dreieck(u, f[1], f[2], f[3])))
        faelle.append(('z%d' % i, p))
    for t, p in faelle:
        q = dict(fix); q.update(p)
        try: w = werte(rechne(q, var, dauer))
        except Exception as x: print('Ausnahme', name, t, x); continue
        T.append(t); W.append(w)
    return T, W
def tab(name, T, W, keys=None, aus=sys.stdout, kurz=True):
    typ = W[0]; Z = [w for t, w in zip(T, W) if t[0] == 'z']; print('== %s: %d Fälle' % (name, len(W)), file=aus)
    for r, art, g in GR_:
        k = r + '|' + art; v = np.array([w[k] for w in W]); lo = art == 'min'; bad = v < g if lo else v > g; wi = v.argmin() if lo else v.argmax(); zb = np.array([(w[k] < g if lo else w[k] > g) for w in Z])
        aus10 = v[wi] < g * (.9 if g < 0 else 1.1) if lo else v[wi] > .9 * g
        if kurz and not aus10: continue
        print('   %-18s Grenze %7.1f | typ %8.2f | ungünstig %8.2f (%s) | Anteil der Ziehungen außerhalb %4.0f %%' % (k, g, typ[k], v[wi], T[wi], 100 * zb.mean() if len(Z) else 0), file=aus)
    for k in keys or (): v = np.array([w[k] for w in W]); print('   %-18s typ %10.4g | min %10.4g | max %10.4g' % (k, typ[k], v.min(), v.max()), file=aus)
VAR = {'A3': {}}
if __name__ == '__main__':
    var = VAR.get(sys.argv[1], None); var = eval(sys.argv[1]) if var is None else var; N = int(sys.argv[2]); nm = sys.argv[3:] or list(ER); t0 = time.time(); D = {}
    for n_ in nm: T, W = reihe(n_, var, N); tab(n_, T, W, keys=('U2 Ioff', 'I D1', 'I D2', 'I D404', 'I(U3) rück', 'VDS Q7', 'VDS Q1-3', 'fehler')); D[n_] = dict(T=T, W=W)
    print('%.0f s' % (time.time() - t0))
