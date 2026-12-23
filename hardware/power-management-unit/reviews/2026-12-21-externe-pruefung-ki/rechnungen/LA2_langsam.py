#!/usr/bin/python3.12
"""LA2: langsame Vorgänge (Mikro- bis Millisekunden) mit Sperrschichttemperatur und SOA. Rechenkern LA2_langsam.c.
Hauptschalter Q1..Q3 lädt den Systembus oder schaltet auf einen Kurzschluss; Motion-Gate Q7/Q8 lädt den Motion-Bus, schaltet auf Kurzschluss oder Widerstand, mit und ohne Abbruch durch die Firmware.
Kennlinien 25 und 175 °C, Kapazitäten, Zth und SOA aus den Nexperia-Datenblättern (LA2_work/kurven.json)."""
import ctypes, json, math, sys, numpy as np; sys.dont_write_bytecode = True
from LA2_netz import KU, WK, GR, FT, ceff, PD
VG = np.arange(0, 12.0025, .005); TG = np.array([-25., 25., 175., 325.])
def _tr(c, vth):
    """Strom über V_GS; unter 3 A mit quadratischem Ansatz bis zur Schwelle fortgesetzt, darüber Datenblattkurve, oberhalb 400 A linear"""
    c = c[c[:, 1] > 3.]; o = np.argsort(c[:, 0]); v, i = c[o, 0], np.maximum.accumulate(c[o, 1]); I = np.interp(VG, v, i); m = VG < v[0]; I[m] = i[0] * np.clip((VG[m] - vth) / (v[0] - vth), 0, None) ** 2; s = (i[-1] - np.interp(v[-1] - .3, v, i)) / .3; m = VG > v[-1]; I[m] = i[-1] + s * (VG[m] - v[-1]); return I
def foster(z):
    from scipy.optimize import nnls
    t = np.geomspace(1e-6, 1, 60); y = np.exp(np.interp(np.log(t), np.log(z[:, 0]), np.log(z[:, 1]))); tau = np.geomspace(3e-7, .1, 18); G = np.array([[1 - math.exp(-a / b) for b in tau] for a in t]); w = 1 / y; r, _ = nnls(G * w[:, None], y * w); return r, tau, float(np.max(np.abs(G @ r / y - 1)))
def _typ(t, n25, n175, vth, sig):
    a, b = _tr(KU['%s_transfer_%d' % (t, n25)], vth), _tr(KU['%s_transfer_%d' % (t, n175)], vth - sig * 150)
    li = np.concatenate([np.linspace(0, 3, 301), np.geomspace(3.01, 1500, 1200)]); va, vb = np.interp(li, a + 1e-9 * VG, VG), np.interp(li, b + 1e-9 * VG, VG); T_ = []
    for T in TG: v = np.maximum.accumulate(va + (vb - va) * (T - 25) / 150); T_.append(np.interp(VG, v + 1e-9 * np.arange(len(v)), li))
    z = KU[t + '_Zth'].copy(); z[:, 1] /= 10. if t == 'ASF10' else 1.; lv = np.linspace(math.log(.7), math.log(100), 80); so = []; lt = []
    for k, d in (('10us', 1e-5), ('100us', 1e-4), ('1ms', 1e-3), ('10ms', 1e-2), ('100ms', .1), ('DC', 1.)): q = KU[t + '_SOA_' + k]; q = q[np.argsort(q[:, 0])]; so.append(np.interp(lv, np.log(q[:, 0]), np.log(q[:, 1]))); lt.append(math.log(d))
    g = lambda nm: np.array([(x, y * 1e-12) for x, y in KU[t + '_' + nm]]); cr = g('Crss'); f = foster(z)
    cv = np.exp(np.interp(np.log(np.maximum(np.arange(0, 80, .1), .1)), np.log(cr[:, 0]), np.log(cr[:, 1]))); return dict(I=np.array(T_), z=z, soa=np.array(so), lt=np.array(lt), lv=lv, crss=cv, ciss=float(np.interp(20., *g('Ciss').T)), FG=np.interp(VG, GR, FT[t]['FG']), fo=f)
TY = {'ASF10': _typ('ASF10', 320, 321, 3.0, 6e-3), 'ASE14': _typ('ASE14', 326, 327, 2.64, 6e-3), 'ASE10': _typ('ASE10', 329, 330, 2.6, 6.6e-3)}
CMT = np.array([ceff('X7S475', v) for v in range(0, 61)])
class _T(ctypes.Structure): _fields_ = [('nfo', ctypes.c_int), ('nsoa', ctypes.c_int), ('nlv', ctypes.c_int)] + [(k, PD) for k in ('I', 'G', 'Crss', 'r', 'tau', 'soa', 'lt', 'Cm')] + [('TG', ctypes.c_double * 4), ('lv0', ctypes.c_double), ('dlv', ctypes.c_double), ('Ciss', ctypes.c_double)]
LS = ctypes.CDLL(WK + 'la2langsam.so'); LS.la2_slow.argtypes = [ctypes.POINTER(_T), ctypes.c_int, ctypes.c_int, PD, PD, ctypes.c_int, PD]
NA = 'modus U0 Rq Iv R34 C400 R400 CK RK Rl Ib Vlast dv1 dv2 dv3 Tc kiss kgd Iscp tscp Iab takt phase tau_imon verzug off tend dt Cm Vg0 tgr Vgr gleak nfet kron Vab x'.split()
D0 = dict(modus=0, U0=42., Rq=.041, Iv=55e-6, R34=180e3, C400=0., R400=0., CK=0., RK=.2, Rl=1e9, Ib=0., Vlast=18., dv1=0., dv2=0., dv3=0., Tc=60., kiss=1., kgd=1., Iscp=120., tscp=6.3e-6, Iab=0., takt=.2e-3, phase=0., tau_imon=.1e-3, verzug=20e-6, off=0., tend=12e-3, dt=.5e-6, Cm=3 * .92, Vg0=2.0, tgr=0., Vgr=0., gleak=0., nfet=3, kron=1.1, Vab=1e9, x=0.)
D1 = dict(D0, modus=1, Iv=12., C400=47e-9, R400=1000., CK=4331e-6, Iscp=100., tscp=6.7e-6, tend=.25, dt=2e-6, nfet=2, Vg0=0.)
def lauf(typ, D, N=1, spur=0, **kw):
    p = dict(D); assert not set(kw) - set(p), set(kw) - set(p); p.update(kw); N = max([N] + [np.size(v) for v in p.values()]); M = np.array([np.broadcast_to(np.asarray(p[k], float), (N,)) for k in NA]).T.copy(order='C'); q = TY[typ]; a = lambda x: np.ascontiguousarray(x, float); h = [a(q['I']), a(q['FG']), a(q['crss']), a(q['fo'][0]), a(q['fo'][1]), a(q['soa']), a(q['lt']), a(CMT)]; t = _T(len(q['fo'][1]), 6, 80, *[x.ctypes.data_as(PD) for x in h]); t.TG[:] = list(TG); t.lv0 = q['lv'][0]; t.dlv = q['lv'][1] - q['lv'][0]; t.Ciss = q['ciss']; O = np.zeros((N, 12)); tr = np.zeros((N, max(spur, 1), 6)); LS.la2_slow(ctypes.byref(t), N, len(NA), M.ctypes.data_as(PD), O.ctypes.data_as(PD), spur, tr.ctypes.data_as(PD))
    o = {k: O[:, i] for i, k in enumerate('I P E T soa fenster taus grund Vs Iaus tend nk'.split())}; o['spur'] = tr if spur else None; return o
haupt = lambda typ='ASF10', **k: lauf(typ, D0, **k)
motion = lambda typ='ASE14', **k: lauf(typ, D1, **k)
def zeig(o, i=None): return 'I max %s A | E %s J | T %s °C | SOA %s (%s ms) | aus %s ms bei %s A Grund %s' % tuple(np.array2string(np.asarray(x), precision=2, suppress_small=True) for x in (o['I'], o['E'], o['T'], o['soa'], o['fenster'] * 1e3, o['taus'] * 1e3, o['Iaus'], o['grund']))
if __name__ == '__main__':
    np.set_printoptions(precision=2, suppress=True, linewidth=220); C = np.array([0, 68, 100, 150, 220, 330, 470]) * 1e-6
    for nm, k in (('typisch, 3 FET gleich, 55 µA, 60 °C', dict()), ('Schwellen 0/+0,3/+0,3 V', dict(dv2=.3, dv3=.3)), ('ein FET, 75 µA, Ciss 0,6', dict(dv2=9., dv3=9., Iv=75e-6, kiss=.6, kgd=.35)), ('ein FET, 39 µA, 97 °C', dict(dv2=9., dv3=9., Iv=39e-6, Tc=97., kiss=1.4, kgd=2.2))):
        for R in (.03, .2): o = haupt(CK=C, RK=R, **k); print(nm, 'R %.2f' % R, '\n  ', zeig(o), 'nicht konvergiert', o['nk'])
    print('auf Buskurzschluss 5 mOhm'); o = haupt(Rl=.005, dv2=np.array([0, .3, 9.]), dv3=np.array([0, .3, 9.])); print(zeig(o))
    print('Motion-Hochlauf 2508/4331/6670 µF'); print(zeig(motion(CK=np.array([2508, 4331, 6670]) * 1e-6)))
    print('Freigabe auf Kurzschluss 15 mOhm: gleich / 0,4 V / ein FET'); print(zeig(motion(Rl=.015, dv2=np.array([0, .4, 9.])))); print('   mit Abbruch 15 A, 0,2 ms'); print(zeig(motion(Rl=.015, dv2=np.array([0, .4, 9.]), Iab=15.)))
