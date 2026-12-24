#!/usr/bin/env python3.12
"""B14X (Gegenprüfung): Platinentemperatur bei 50 A und mehr, eigenes Modell. Aufruf: B14X_waerme.py [zelle_mm]"""
import sys, time
import numpy as np
import B14X_kern as K
import B14X_waermekern as W

z = float(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1][0].isdigit() else 0.5
t0 = time.time()
D = [str(i) for i in range(7, 14)]; S = [str(i) for i in range(2, 7)]


def modell(z=0.5, kz=0.3, kxy=0.8, dicke=None):
    w = W.Waerme(z, kz=kz, kxy=kxy, dicke=dicke)
    for r in ('RSH1', 'RSH2'):
        w.pad(r + '.1', r, ['1']); w.pad(r + '.4', r, ['4'])
    for i in range(1, 11):
        w.pad('Q%dD' % i, 'Q%d' % i, D); w.pad('Q%dS' % i, 'Q%d' % i, S)
    w.fertig()
    return w


def karten():
    p = np.load(K.DAT + 'verlust_plus_025.npz'); r = np.load(K.DAT + 'verlust_rueck_025.npz')
    return {l: p[l] + r[l] for l in K.LAGEN}


def rds(typ, i):
    """RDS(on) über Tj aus den Datenblattpunkten 25/100/175 °C: typisch und höchstens."""
    pts = {('ASF', 'max'): (0.99, 1.6, 2.3), ('ASF', 'typ'): (0.78, 1.2, 1.7), ('ASE', 'max'): (1.36, 2.2, 3.1), ('ASE', 'typ'): (1.07, 1.8, 2.6)}
    return lambda T: np.interp(T, [25, 100, 175], pts[(typ, i)]) * 1e-3 + max(0, T - 175) * 0.012e-3


def lasten(I, art='max', teil16=1 / 3, teil710=0.5, imot=None, rsh=0.5e-3):
    imot = I if imot is None else imot
    b = {}
    for r, ii in (('RSH1', I), ('RSH2', imot)):
        for t in ('.1', '.4'):
            b[r + t] = 0.5 * ii ** 2 * rsh
    for i in range(1, 11):
        typ = 'ASF' if i <= 6 else 'ASE'
        ii = I * teil16 if i <= 6 else imot * teil710
        f = rds(typ, art)
        b['Q%dD' % i] = lambda T, f=f, ii=ii: 0.9 * ii ** 2 * f(T + 0.5)
        b['Q%dS' % i] = lambda T, f=f, ii=ii: 0.1 * ii ** 2 * f(T + 0.5)
    return b


ORTE = dict(TH20=(73, 55), TH21=(169, 70), Q11=(175, 76), J1=(20, 50), J2=(20, 112), J3=(222, 18), J4=(263, 50), J5=(252, 18), J6=(263, 82))


def bericht(w, titel):
    s = '%-46s' % titel
    p = w.q.sum()
    m = w.T[:w.N0]
    i = int(m.argmax()); l = K.LAGEN[i // w.n1]; j = i % w.n1
    s += ' P=%5.1f W  max %5.1f °C (%.1f|%.1f %s) ' % (p, m.max(), (j % w.nx + .5) * w.z, (j // w.nx + .5) * w.z, l)
    for r in ('RSH1', 'RSH2'):
        s += ' %s %.0f/%.0f' % (r, w.T[w.bauteil[r + '.1']], w.T[w.bauteil[r + '.4']])
    s += ' Q1-6 %.0f..%.0f' % (min(w.T[w.bauteil['Q%dD' % i]] for i in range(1, 7)), max(w.T[w.bauteil['Q%dD' % i]] for i in range(1, 7)))
    s += ' Q7-10 ' + '/'.join('%.0f' % w.T[w.bauteil['Q%dD' % i]] for i in range(7, 11))
    for n, (x, y) in ORTE.items():
        s += ' %s %.0f' % (n, max(w.bei(l_, x, y) for l_ in ('F',)) if not n.startswith('J') else w.maxpad(n))
    s += ' Mittel %.1f' % np.mean([w.lage('F').mean(), w.lage('B').mean()])
    print(s, flush=True)


if __name__ == '__main__':
    w = modell(z)
    print('Modell %.2f mm: %d Unbekannte, %d Hülsen, %.1f s' % (z, w.N, w.nhuelsen, time.time() - t0))
    kn = karten()
    q50 = w.feld(kn, 0.25)
    print('Kupfer bei 20 °C, 50 A: %.3f W' % q50.sum())
    w.rand(5, 5)
    w.stationaer(q50, lasten(50, 'max'), 40.0)
    bericht(w, '50 A, h=5/5, 40 °C, RDS max')
    print('Bilanz: ab %.3f W, zu %.3f W, %.1f s' % ((w.gr * (w.T - 40)).sum(), w.q.sum(), time.time() - t0))
    w.stationaer(q50, lasten(50, 'typ'), 40.0)
    bericht(w, '50 A, h=5/5, 40 °C, RDS typ')
    for I in (57, 60, 64.4):
        w.stationaer(q50 * (I / 50) ** 2, lasten(I, 'max'), 40.0, iters=12)
        bericht(w, '%.1f A, h=5/5, 40 °C, RDS max' % I)
    w.rand(10, 10)
    for I, tu in ((50, 25), (50, 40), (64.4, 40)):
        w.stationaer(q50 * (I / 50) ** 2, lasten(I, 'max'), tu, iters=8)
        bericht(w, '%.1f A, h=10/10, %d °C, RDS max' % (I, tu))
    print('%.1f s' % (time.time() - t0))
