#!/usr/bin/python3.12
"""B18X (Gegenprüfung B18): Kirchhoff-Platte 280 x 260 mm, freie Ränder, Punktauflager H1-H10.
Verfahren: Ritz mit Legendre-Polynomen (Grad N je Richtung), Punktauflager als Lagrange-Bedingungen.
Bewusst anderes Verfahren als Entwurf (ACM-Rechteckelemente) und erster Prüfer (Bogner-Fox-Schmit).
Eingaben: Platinenmaß und Löcher aus mechanik/lochbild.csv (gegen Platinendatei geprüft), Steckerlagen aus der Platinendatei."""
import sys
import numpy as np
from numpy.polynomial import legendre as L
sys.dont_write_bytecode = True
LX, LY = 0.280, 0.260
LOCH = {'H1': (9, 9), 'H2': (271, 9), 'H3': (202, 251), 'H4': (64, 251), 'H5': (22, 81), 'H6': (140, 12), 'H7': (252, 66), 'H8': (140, 100.8), 'H9': (217.8, 186), 'H10': (21, 178)}

class Platte:
    def __init__(s, D, nu=0.15, N=26, loecher=None, extra=None, lx=LX, ly=LY, rand_wn=False):
        s.D, s.nu, s.N, s.lx, s.ly = D, nu, N, lx, ly
        n = N + 1
        xg, wg = L.leggauss(N + 6)
        # Ableitungen der Legendre-Polynome an den Gausspunkten
        P0 = np.array([L.legval(xg, np.eye(n)[i]) for i in range(n)])
        P1 = np.array([L.legval(xg, L.legder(np.eye(n)[i])) if i else 0 * xg for i in range(n)])
        P2 = np.array([L.legval(xg, L.legder(np.eye(n)[i], 2)) if i > 1 else 0 * xg for i in range(n)])
        sk = np.sqrt((2 * np.arange(n) + 1) / 2)[:, None]
        P0, P1, P2 = P0 * sk, P1 * sk, P2 * sk
        s.sk = sk[:, 0]
        I = lambda a, b: (a * wg) @ b.T
        ax, ay = 2 / lx, 2 / ly
        jx, jy = lx / 2, ly / 2
        M00x, M11x, M22x, M02x = I(P0, P0) * jx, I(P1, P1) * ax**2 * jx, I(P2, P2) * ax**4 * jx, I(P0, P2) * ax**2 * jx
        M00y, M11y, M22y, M02y = I(P0, P0) * jy, I(P1, P1) * ay**2 * jy, I(P2, P2) * ay**4 * jy, I(P0, P2) * ay**2 * jy
        K = np.kron(M22x, M00y) + np.kron(M00x, M22y) + nu * (np.kron(M02x.T, M02y) + np.kron(M02x, M02y.T)) + 2 * (1 - nu) * np.kron(M11x, M11y)
        s.K = D * K
        s.M = np.kron(M00x, M00y)
        s.sup = [] if loecher is None else [(x / 1000, y / 1000) for x, y in loecher]
        if extra:
            s.sup += [(x / 1000, y / 1000) for x, y in extra]
        s.C = np.array([s.phi(x, y) for x, y in s.sup]) if s.sup else np.zeros((0, n * n))

    def phi(s, x, y, dx=0, dy=0):
        n = s.N + 1
        a, b = 2 * x / s.lx - 1, 2 * y / s.ly - 1
        def f(t, k, sc):
            return np.array([L.legval(t, L.legder(np.eye(n)[i], k)) if (k == 0 or i >= k) else 0.0 for i in range(n)]) * s.sk * sc**k
        return np.kron(f(a, dx, 2 / s.lx), f(b, dy, 2 / s.ly))

    def loesen(s, lasten):
        """lasten: Liste (x_mm, y_mm, F_N) und/oder Momente (x, y, 'mx'/'my', M)"""
        f = np.zeros(s.K.shape[0])
        for l in lasten:
            if len(l) == 3:
                f += l[2] * s.phi(l[0] / 1000, l[1] / 1000)
            elif l[2] == 'dx':
                f += l[3] * s.phi(l[0] / 1000, l[1] / 1000, 1, 0)
            else:
                f += l[3] * s.phi(l[0] / 1000, l[1] / 1000, 0, 1)
        m = s.C.shape[0]
        A = np.block([[s.K, s.C.T], [s.C, np.zeros((m, m))]])
        r = np.concatenate([f, np.zeros(m)])
        # Skalierung
        d = np.concatenate([1 / np.sqrt(np.abs(np.diag(s.K)) + s.D * 1e3), np.ones(m)])
        A2 = A * d[:, None] * d[None, :]
        z = np.linalg.lstsq(A2, r * d, rcond=1e-14)[0] * d
        s.z, s.react = z[:s.K.shape[0]], z[s.K.shape[0]:]
        return s

    def w(s, x, y):
        return float(s.phi(x / 1000, y / 1000) @ s.z) * 1000

    def kruemmung(s, x, y):
        X, Y = x / 1000, y / 1000
        return float(s.phi(X, Y, 2, 0) @ s.z), float(s.phi(X, Y, 0, 2) @ s.z), float(s.phi(X, Y, 1, 1) @ s.z)

if __name__ == '__main__':
    # Selbsttest 1: quadratische Platte, vier Eckauflager, Gleichlast, nu=0,3: Mittendurchbiegung 0,0255 q a^4/D (Timoshenko/Lee-Ballesteros 0,0249..0,0257)
    for N in (12, 18):
        p = Platte(1.0, 0.3, N, [(0, 0), (1000, 0), (0, 1000), (1000, 1000)], lx=1.0, ly=1.0)
        n = N + 1
        f = np.zeros(n * n); f[0] = 1.0 / (p.sk[0]**2) * p.sk[0]**2 * 0
        # Gleichlast: Integral phi = nur (0,0)-Term
        q = np.zeros(n * n); q[0] = p.sk[0]**2 * 1.0
        m = 4
        A = np.block([[p.K, p.C.T], [p.C, np.zeros((m, m))]])
        z = np.linalg.lstsq(A, np.concatenate([q, np.zeros(m)]), rcond=1e-14)[0]
        p.z = z[:n * n]
        print('Selbsttest Eckauflager N=%d: w_Mitte = %.5f q a^4/D (Literatur 0,0249-0,0257)' % (N, p.w(500, 500) / 1000))
    # Selbsttest 2: Punktlast Mitte, allseits gelenkig (viele Randauflager): 0,01160 P a^2/D
    k = 24
    rand = [(i * 1000 / k, 0) for i in range(k + 1)] + [(i * 1000 / k, 1000) for i in range(k + 1)] + [(0, i * 1000 / k) for i in range(1, k)] + [(1000, i * 1000 / k) for i in range(1, k)]
    p = Platte(1.0, 0.3, 24, rand, lx=1.0, ly=1.0).loesen([(500, 500, 1.0)])
    print('Selbsttest gelenkig: w_Mitte = %.5f P a^2/D (Navier 0,01160)' % (p.w(500, 500) / 1000))
    H = list(LOCH.values())
    PKT = {'J1': (20, 50), 'J2': (20, 112), 'J3': (222, 18), 'J5': (252, 18), 'J4': (263, 50), 'J6': (263, 82), 'Mitte': (140, 130), 'C312': (255, 178), 'C313': (255, 195), 'C3': (48, 151), 'C10': (138, 151),
           'J24': (269.9, 231.7), 'J14': (269, 211), 'J15': (269, 237), 'J13': (269, 185), 'U10': (244, 232), 'D63': (230, 205), 'J22': (213, 230.5), 'J21': (183, 255), 'J16': (30, 255), 'J23': (195, 235), 'Ecke ur': (280, 260), 'Ecke ul': (0, 260), 'J18': (100, 250)}
    print()
    print('10 N am jeweiligen Punkt, Durchsenkung dort in mm')
    print('%-9s %8s %8s %8s %8s' % ('Punkt', 'N=20', 'N=28', 'N=34', 'D=7,7'))
    P20, P28, P34, P77 = Platte(14.0, .15, 20, H), Platte(14.0, .15, 28, H), Platte(14.0, .15, 34, H), Platte(7.7, .15, 34, H)
    for k_, (x, y) in PKT.items():
        print('%-9s %8.3f %8.3f %8.3f %8.3f' % (k_, *[q.loesen([(x, y, 10.0)]).w(x, y) for q in (P20, P28, P34, P77)]))
