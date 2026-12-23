#!/usr/bin/env python3
"""W06, zweiter Weg für B05-01/B06-01 (Q7/Q8) und B04-01 (Q1 bis Q3): Einschalten auf einen bestehenden Kurzschluss.

Weg: Ladungsbilanz am Gate und Energieerhaltung im Stromkreis. NICHT benutzt werden die Übertragungskennlinie (Fig. 10) und eine
Annahme zum Schwellenunterschied der parallelen Transistoren. Stromverlauf aus zwei anderen Angaben des Herstellers:
  L  Ladungsmessung: QGS(th-pl), VGS(pl) bei 25 A und 50 V, VGS(th); dazwischen Quadratgesetz
  K  Ausgangskennlinien Fig. 8 (Sättigungsstrom bei VDS = 4 V): Stützpunkte, dazwischen nur die Eigenschaft "konvex":
     Ko = Sehnen (größtmöglicher Strom zwischen den Punkten, größte Energie), Ku = Verlängerung der Nachbarsehnen (kleinste Energie)
Quellen:
  PSMN1R4-100ASE (Nexperia, 20.10.2025) S. 6 Tab. 7: QGS(th) 53 nC, QGS(th-pl) 29 nC, QGS 49/81,5/114 nC, VGS(pl) 4,5 V, VGS(th) 2,0/2,64/3,6 V,
    QG(VDS=0) 218 nC; S. 7 Fig. 8: 18,1 / 66,8 / 97,5 / 141 A bei 4 / 5 / 5,5 / 6 V (eigene Vektorablesung W06_kurven_werte)
  PSMN1R0-100ASF (20.10.2025) S. 6: 69,5 / 32,3 nC, 61/102/143 nC, 4,3 V, 2/3/4 V, 314 nC; Fig. 8: 12,5 / 114 / 344 A bei 4 / 4,5 / 5 V
  TPS4811-Q1 SLUSEE5E S. 8/9 und Gl. 11: V(BST-SRC) 11/12/13 V, I(ISCP) 13,7/15,6/17,6 uA -> 86/100/115 A an 0,5 mOhm mit R32 = 2,74k
  LM74930-Q1 SNOSDF6 S. 8: I(HGATE) 39/55/75 uA; Kurzschlussstufe U1 102/120/134 A
  Netzliste: R34 180k, C400 47 nF; Gates Q7-Q10 parallel, Q9/Q10 mit VDS rund 0 (218 nC/10 V)
  stand/randbedingungen.json: U0 42 V (37 typ), Quelle für Millisekunden 25/46/102 mOhm (neu), 364 mOhm (gealtert, 0 degC); Fehlerstelle 0,5 bis 50 mOhm
Wärme: (Z) Fig. 5 des Datenblatts (Höchstwertkurve, endet bei Rth max) und dieselbe Kurve mal Rth typ/max;
       (S) eigenes Schichtmodell, nur an Rth(j-mb) aus Tab. 6 geeicht (obere Grenze); (G) günstigster Aufbau: Chip so groß wie die
       Lötfahne erlaubt (9,4 x 7,25 mm, S. 10), 0,1 mm Silizium, 0,03 mm Lot, 1,2 mm Kupfer (untere Grenze).
"""
import sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, 'A/rechnungen')

# ---------------------------------------------------------------- Wärme
ZT = np.array([1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.]); ZASE = np.array([.00255, .00885, .0254, .0649, .138, .158, .1607])
def z_ase(t, f=1.): return f*np.exp(np.interp(np.log(np.maximum(t, 1e-7)), np.log(ZT), np.log(ZASE)))
def faltung(P, dt, z):
    """dT(t) = Summe dP * Z(t - tau)"""
    n = len(P); dP = np.diff(np.r_[0., P]); t = (np.arange(n)+1)*dt; Z = z(t)
    return np.convolve(dP, Z)[:n]
class Schicht:
    def __init__(s, rth=None, A=None, d_si=.12e-3, d_lot=.04e-3, d_cu=.6e-3, k_si=110., k_lot=40.):
        s.p = (d_si, d_lot, d_cu, k_si, k_lot)
        if A is None:
            lo, hi = 1e-6, 400e-6
            for _ in range(60):
                A = (lo*hi)**.5
                if s._netz(A) > rth: lo = A
                else: hi = A
        s.A = A; s.rth = s._netz(A)
    def _netz(s, A, n=(12, 5, 28)):
        d_si, d_lot, d_cu, k_si, k_lot = s.p; q = A**.5; R, C = [], []; tief = 0.
        for d, k, rc, m, auf in ((d_si, k_si, 1.75e6, n[0], 0), (d_lot, k_lot, 1.7e6, n[1], 0), (d_cu, 385., 3.45e6, n[2], 1)):
            h = d/m
            for i in range(m):
                a = (q + (2*(tief+h/2) if auf else 0))**2; R.append(h/(k*a)); C.append(h*a*rc)
                if auf: tief += h
        s.R, s.C = np.array(R), np.array(C); return s.R.sum()
    def antwort(s, P, dt):
        n = len(s.R); g = np.zeros(n+1); g[1:n] = 1/((s.R[:-1]+s.R[1:])/2); g[n] = 1/(s.R[-1]/2)
        M = np.zeros((n, n))
        for i in range(n):
            M[i, i] = s.C[i]/dt + g[i+1] + (g[i] if i else 0)
            if i: M[i, i-1] = -g[i]
            if i < n-1: M[i, i+1] = -g[i+1]
        Mi = np.linalg.inv(M); T = np.zeros(n); aus = []
        for p in P:
            b = s.C/dt*T; b[0] += p; T = Mi@b; aus.append(T[0]+p*s.R[0]/2)
        return np.array(aus)
    def z(s, t): return s.antwort(np.ones(300), t/300)[-1]

# ---------------------------------------------------------------- Stromverläufe
FET = {'ASE': dict(vth=2.64, vpl=4.5, qpl=29e-9, qgs=81.5e-9, q0=218e-9, p8=[(4., 18.1), (5., 66.8), (5.5, 97.5), (6., 141.2), (6.5, 226.8), (7., 365.5)]),
       'ASF': dict(vth=3.0, vpl=4.3, qpl=32.3e-9, qgs=102e-9, q0=314e-9, p8=[(4., 12.5), (4.5, 114.4), (5., 344.0)])}
def kennlinie(typ, art):
    f = FET[typ]; pts = [(f['vth'], .001)]+f['p8']; V = np.array([p[0] for p in pts]); I = np.array([p[1] for p in pts])
    if art == 'L': return lambda v: 25.*np.clip((v-f['vth'])/(f['vpl']-f['vth']), 0, None)**2
    ko = lambda v: np.interp(v, V, I, left=0.) + np.clip(v-V[-1], 0, None)*(I[-1]-I[-2])/(V[-1]-V[-2])
    if art == 'Ko': return ko
    m = np.diff(I)/np.diff(V)
    def ku(v):
        v = np.asarray(v, float); aus = np.zeros_like(v)
        for k in range(len(m)):                                   # Verlängerung jeder Sehne ist untere Schranke außerhalb ihres Abschnitts
            innen = (v >= V[k]) & (v <= V[k+1])
            aus = np.where(~innen, np.maximum(aus, I[k]+m[k]*(v-V[k])), aus)
        return np.minimum(np.maximum(aus, 0.), ko(v))
    return ku

_TAB = {}
def tab(typ, art):
    """Kennlinie als Tabelle in 0,5-mV-Schritten (schneller Zugriff)"""
    if (typ, art) not in _TAB: _TAB[typ, art] = kennlinie(typ, art)(np.arange(0, 14, .0005)).tolist()
    return _TAB[typ, art]
def lauf(typ, art, n, dvt, u0, rq, rk, it, gate, cfak=1., hub_c400=0., dt=5e-6, tmax=.08):
    """n Transistoren, Schwellen um dvt[k] verschoben; Gate-Netz: gate(vgs) liefert den Strom in A.
    Kapazität aus der Ladungsmessung; hub_c400: Kondensator nach Masse, der den Hub der Source mitmachen muss."""
    f = FET[typ]; g = tab(typ, art); c_leit = f['qpl']/(f['vpl']-f['vth'])*cfak; c_ohne = f['q0']/10*cfak
    C = 2*c_leit+2*c_ohne+hub_c400 if typ == 'ASE' else 3*c_leit
    v = f['vth']; T, I1, IG, VD = [], [], [], []; t = 0.; r = rq+rk; iv = 0.; grenz = .98*u0/r
    while t < tmax:
        i = [g[int((v-d)/.0005)] if 0 <= v-d < 13.99 else 0. for d in dvt]; s = sum(i); k = min(1., grenz/s) if s > 0 else 1.; s *= k
        T.append(t); I1.append(max(i)*k); IG.append(s); VD.append(u0-r*s)
        if s >= it: break
        gm = 0.                                                  # Steilheit: C400 muss den Hub der Source dv_S = rk*dI mitladen
        if hub_c400 and k == 1.: gm = sum((g[int((v-d)/.0005)+4]-g[int((v-d)/.0005)])/.002 for d in dvt if 0 <= v-d < 13.9)
        v += gate(v)*dt/(C+hub_c400*rk*gm); t += dt
        if v > 13.9: break
    I1, IG, VD = map(np.array, (I1, IG, VD)); P = I1*VD
    return dict(t=t, P=P, dt=dt, E=P.sum()*dt, Eges=(IG*VD).sum()*dt, pm=P.max(), i=I1[-1], ig=IG[-1], v=VD[int(P.argmax())], quelle=u0*IG.sum()*dt, leitung=r*(IG**2).sum()*dt, erreicht=IG[-1] >= it*.999, vende=v, IGt=IG)

SOA = {('ASE', 25): (55.0, 25.9), ('ASE', 125): (41.3, 19.4), ('ASF', 25): (20.4, 7.5)}          # A bei 42 V für 1 und 10 ms, eigene Ablesung
SOA01 = {('ASE', 25): 140.7, ('ASE', 125): 105.5, ('ASF', 25): 251.}                               # 0,1 ms
def ausnutzung(typ, temp, r):
    teq = r['E']/r['pm']; a = np.interp(np.log(teq), np.log([1e-4, 1e-3, 1e-2]), np.log([SOA01[typ, temp], *SOA[typ, temp]]))
    return r['pm']/42./np.exp(a), teq            # Leistung gegen die zulässige Leistung bei 42 V

if __name__ == '__main__':
    print(__doc__)
    s16, s12 = Schicht(.16), Schicht(.123); g = Schicht(A=9.4e-3*7.25e-3*.85, d_si=.1e-3, d_lot=.03e-3, d_cu=1.2e-3, k_lot=50.)
    print('Zth(j-mb) in K/W bei            0,1 ms   1 ms    3 ms    10 ms')
    print('Fig. 5 (Höchstwertkurve)       ', ' '.join('%7.4f' % z_ase(np.array([t]))[0] for t in (1e-4, 1e-3, 3e-3, 1e-2)))
    print('Schichtmodell, Rth 0,16  %4.0f mm2' % (s16.A*1e6), ' '.join('%7.4f' % s16.z(t) for t in (1e-4, 1e-3, 3e-3, 1e-2)))
    print('günstigster Aufbau       %4.0f mm2' % (g.A*1e6), ' '.join('%7.4f' % g.z(t) for t in (1e-4, 1e-3, 3e-3, 1e-2)), ' Rth %.3f' % g.rth)

    print('\n=== B05-01/B06-01: Freigabe von Q7/Q8 auf einen Kurzschluss am Motion-Bus ===')
    rc = lambda vb, r: (lambda v: (vb-v)/r)
    F = [('typisch: 42 V, 46 mOhm, Fehler 5 mOhm', 42, .046, .005, 12, 180e3, 1., 100),
         ('Betriebspunkt der Finder: 60 + 10 mOhm', 42, .060, .010, 12, 180e3, 1., 100),
         ('Akku 37 V', 37, .046, .005, 12, 180e3, 1., 100),
         ('schnell: 86 A, 13 V, Ladung 0,6-fach', 42, .046, .005, 13, 178e3, .6, 86),
         ('langsam: 115 A, 11 V, Ladung 1,4-fach', 42, .046, .005, 11, 182e3, 1.4, 115),
         ('Fehler am Kabelende, 50 mOhm', 42, .046, .050, 12, 180e3, 1., 100),
         ('neuer Akku, oberer Wert 102 mOhm', 42, .102, .005, 12, 180e3, 1., 100),
         ('gealtert, 0 degC: 364 mOhm', 42, .364, .005, 12, 180e3, 1., 100)]
    print('Energiebilanz je Lauf: Quelle = FETs + Leitung (Kontrolle, Rest unter 1 mJ). Aufteilung: g = gleich, D = 1,6 V Schwellenunterschied (Grenze des Datenblatts), e = einer trägt alles.')
    print('dT mit Fig. 5 (Höchstwert) / mal 0,77 (Rth typ.) / günstigster Aufbau; Ausnutzung der SOA bei 25 und 125 degC (Leistung gegen Fig. 3 bei 42 V)')
    print('%-40s %-3s %-2s %6s %6s %6s %6s %6s | %4s /%4s /%4s | %5s %5s' % ('Fall', 'Art', 'Au', 't/ms', 'I/A', 'P/W', 'E/J', 'teq/ms', 'max', 'typ', 'gün', 'S25', 'S125'))
    alle = {}
    for name, u0, rq, rk, vb, r, cf, it in F:
        for art in ('Ku', 'Ko', 'L'):
            for au, dvt in (('g', (0, 0)), ('D', (0, 1.6)), ('e', (0, 99))):
                a = lauf('ASE', art, 2, dvt, u0, rq, rk, it, rc(vb, r), cf, 47e-9)
                assert abs(a['quelle']-a['leitung']-a['Eges']) < 1e-3
                d1 = faltung(a['P'], a['dt'], z_ase).max(); dg = g.antwort(a['P'][::8], a['dt']*8).max()
                s1, teq = ausnutzung('ASE', 25, a); s2, _ = ausnutzung('ASE', 125, a)
                alle[name, art, au] = (a, d1, dg, s1, s2)
                print('%-40s %-3s %-2s %6.1f %6.0f %6.0f %6.1f %6.1f | %4.0f /%4.0f /%4.0f | %5.2f %5.2f%s' % (name, art, au, a['t']*1e3, a['i'], a['pm'], a['E'], teq*1e3, d1, d1*.123/.16, dg, s1, s2, '' if a['erreicht'] else '  Schwelle nicht erreicht'))
    print('\nSpanne ohne Annahme zum Schwellenunterschied (Fälle 1 bis 7, neuer Akku):')
    n7 = [f[0] for f in F[:7]]
    for au, t in (('g', 'gleiche Aufteilung'), ('D', '1,6 V Unterschied (Datenblattgrenze)'), ('e', 'einer trägt alles (TI SLVA673A)')):
        v = [alle[n, a, au] for n in n7 for a in ('Ku', 'Ko', 'L')]
        ty = [alle[n7[0], a, au] for a in ('Ku', 'Ko', 'L')]
        print('  %-38s E %.1f bis %.1f J (typisch %.1f bis %.1f); dT Fig. 5 %.0f bis %.0f K (typ. Fall %.0f bis %.0f); günstigster Aufbau %.0f bis %.0f K; SOA25 %.2f bis %.2f (typ. %.2f bis %.2f); SOA125 %.2f bis %.2f; über 1 bei 25 degC in %d von %d' % (
            t, min(x[0]['E'] for x in v), max(x[0]['E'] for x in v), min(x[0]['E'] for x in ty), max(x[0]['E'] for x in ty), min(x[1] for x in v), max(x[1] for x in v), min(x[1] for x in ty), max(x[1] for x in ty),
            min(x[2] for x in v), max(x[2] for x in v), min(x[3] for x in v), max(x[3] for x in v), min(x[3] for x in ty), max(x[3] for x in ty), min(x[4] for x in v), max(x[4] for x in v), sum(x[3] > 1 for x in v), len(v)))

    print('\nKippwert: Schwellenunterschied, ab dem Tj 175 degC erreicht (typischer Fall, Kennlinie K gemittelt aus Ku und Ko bzw. L); 0,00 = schon mit gleichen FETs')
    for art in ('Ku', 'Ko', 'L'):
        z = []
        for tmb in (25, 40, 65, 97):
            for f, nme in ((1., 'max'), (.77, 'typ')):
                res = None
                for d in np.arange(0, 1.65, .1):
                    a = lauf('ASE', art, 2, (0, d), 42, .046, .005, 100, rc(12, 180e3), 1., 47e-9, dt=2e-5)
                    if tmb + f*faltung(a['P'], a['dt'], z_ase).max() >= 175: res = d; break
                z.append('Tmb %d, Zth %s: %s' % (tmb, nme, 'nie' if res is None else '%.1f V' % res))
        print('  %-3s %s' % (art, '; '.join(z)))

    print('\n=== B04-01: Einschalten des Hauptschalters Q1 bis Q3 auf einen Kurzschluss am Systembus ===')
    print('%-34s %-3s %-2s %6s %6s %6s %6s %6s | %5s | dT günstigster Aufbau' % ('Fall', 'Art', 'Au', 't/ms', 'I/A', 'P/W', 'E/J', 'teq/ms', 'S25'))
    H = [('typisch 55 uA, 120 A', 42, .046, .005, 55e-6, 1., 120), ('schnell 75 uA, 0,6-fach, 102 A', 42, .046, .005, 75e-6, .6, 102), ('langsam 39 uA, 1,4-fach, 134 A', 42, .025, .005, 39e-6, 1.4, 134), ('Akku 37 V', 37, .046, .005, 55e-6, 1., 120), ('neuer Akku 102 mOhm', 42, .102, .005, 55e-6, 1., 120)]
    fz = {}
    for name, u0, rq, rk, ig, cf, it in H:
        for art in ('Ku', 'Ko', 'L'):
            for au, dvt in (('g', (0, 0, 0)), ('2', (-.0, .2, .2)), ('e', (0, 99, 99))):
                a = lauf('ASF', art, 3, dvt, u0, rq, rk, it, lambda v, ig=ig: ig, cf, 0.)
                s1, teq = ausnutzung('ASF', 25, a); fz[name, art, au] = (a, s1)
                print('%-34s %-3s %-2s %6.2f %6.0f %6.0f %6.2f %6.2f | %5.2f | %3.0f' % (name, art, au, a['t']*1e3, a['i'], a['pm'], a['E'], teq*1e3, s1, g.antwort(a['P'][::2], a['dt']*2).max()))
    for au, t in (('g', 'gleiche Aufteilung'), ('2', '0,2 V Unterschied'), ('e', 'einer trägt alles')):
        v = [x for k, x in fz.items() if k[2] == au]
        print('  %-20s E %.2f bis %.2f J, Ausnutzung der 25-Grad-SOA %.2f bis %.2f' % (t, min(x[0]['E'] for x in v), max(x[0]['E'] for x in v), min(x[1] for x in v), max(x[1] for x in v)))

    print('\nKippwert B04-01: Schwellenunterschied (einer tiefer als die beiden anderen), ab dem die SOA von Q1 bis Q3 überschritten ist, SOA linear auf Tmb gemindert, typischer Fall')
    for art in ('Ku', 'Ko'):
        z = []
        for tmb in (25, 60, 90):
            r = None
            for d in np.arange(0, 1.0, .02):
                if ausnutzung('ASF', 25, lauf('ASF', art, 3, (0, d, d), 42, .046, .005, 120, lambda v: 55e-6, 1., 0.))[0] >= (175-tmb)/150: r = d; break
            z.append('%d degC ab %s V' % (tmb, '%.2f' % r if r is not None else '>1'))
        print('  %-3s %s' % (art, '; '.join(z)))
    print('\nMit dem Schwellenunterschied, den Nexperia für aufeinanderfolgende Transistoren nennt (AN50005 nach W05, nur Suchauszug, anderer Typ: 0,25 V über zwei Lose, 0,42 V über zehn Lose; 6 Sigma):')
    for d in (0, .25, .42):
        r = []
        for art in ('Ku', 'Ko', 'L'):
            a = lauf('ASE', art, 2, (0, d), 42, .046, .005, 100, rc(12, 180e3), 1., 47e-9); r.append((a['E'], a['i'], faltung(a['P'], a['dt'], z_ase).max(), ausnutzung('ASE', 25, a)[0], ausnutzung('ASE', 125, a)[0]))
        lo, hi = np.min(r, 0), np.max(r, 0)
        print('  Q7/Q8, %.2f V: E %.1f bis %.1f J, %.0f bis %.0f A im stärkeren, dT %.0f bis %.0f K (Zth max.) / %.0f bis %.0f K (typ.), SOA 25 degC %.2f bis %.2f, 125 degC %.2f bis %.2f; Tj bei 65 degC Fahne %.0f bis %.0f degC' % (d, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], lo[2]*.77, hi[2]*.77, lo[3], hi[3], lo[4], hi[4], 65+lo[2]*.77, 65+hi[2]))
    for d in (0, .25, .42):
        r = []
        for art in ('Ku', 'Ko'):
            a = lauf('ASF', art, 3, (0, d, d), 42, .046, .005, 120, lambda v: 55e-6, 1., 0.); r.append((a['E'], ausnutzung('ASF', 25, a)[0]))
        lo, hi = np.min(r, 0), np.max(r, 0)
        print('  Q1 bis Q3, %.2f V: E %.2f bis %.2f J, SOA 25 degC %.2f bis %.2f, bei 90 degC (linear gemindert) %.2f bis %.2f' % (d, lo[0], hi[0], lo[1], hi[1], lo[1]/.567, hi[1]/.567))
