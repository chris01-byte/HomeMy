"""Kinematic parameter search for the bell-crank parallel gripper.

Frame: X = opening direction (right finger x>0), Z up, origin at inner base pivot level.
Right side only (mirror symmetric).
"""
import itertools, math
import numpy as np

XB_C = 10.0          # B_i.x when closed (pad face at x=0, pad offset 10)
TRAVEL = 57.5        # finger travel per side (115 mm total opening)
SX, SZ = 17.0, 5.0   # outer base pivot relative to inner base pivot
LINK_W = 12.0        # in-plane link width (hub dia)
SCREW_R = 4.0        # Tr8 major radius
LUG_R = 6.0          # carrier lug / lever end radius


def evaluate(L, xa, rl, psi_m_deg, p, R, n=121):
    s_c = (XB_C - xa) / L
    s_o = (XB_C + TRAVEL - xa) / L
    if abs(s_c) >= 1 or abs(s_o) >= 1:
        return None
    th_c, th_o = math.asin(s_c), math.asin(s_o)
    th_m = 0.5 * (th_c + th_o)
    psi_m = math.radians(psi_m_deg)
    gamma = psi_m - (th_m - math.pi / 2)   # lever angle relative to main arm angle
    th = np.linspace(th_c, th_o, n)
    psi = th - math.pi / 2 + gamma
    Ex = xa + rl * np.cos(psi)
    Ez = rl * np.sin(psi)
    dx = p - Ex
    if np.any(np.abs(dx) >= R):
        return None
    Cz = Ez + np.sqrt(R ** 2 - dx ** 2)
    xpad = xa + L * np.sin(th) - XB_C
    # monotonic carrier motion required
    dCz = np.gradient(Cz, xpad)
    if not (np.all(dCz < 0) or np.all(dCz > 0)):
        return None
    MA = np.abs(dCz)                      # nut travel per finger travel
    stroke = abs(Cz[0] - Cz[-1])
    # transmission angle rod vs lever
    rod = np.stack([p - Ex, Cz - Ez], 1) / R
    lev = np.stack([np.cos(psi), np.sin(psi)], 1)
    mu = np.degrees(np.arccos(np.clip(np.abs((rod * lev).sum(1)), 0, 1)))
    delta = np.degrees(np.arctan2(np.abs(rod[:, 0]), rod[:, 1]))   # rod vs vertical
    rise = L * (np.cos(th).max() - np.cos(th).min())
    lever_inner = (Ex - LUG_R).min()
    half_width = xa + SX + 8
    perp = np.abs(SX * np.cos(th) + SZ * np.sin(th)).min()
    return dict(L=L, xa=xa, rl=rl, psi=psi_m_deg, p=p, R=R,
                th_c=math.degrees(th_c), th_o=math.degrees(th_o),
                MA_min=MA.min(), MA_max=MA.max(), stroke=stroke,
                mu_min=mu.min(), delta_max=delta.max(), rise=rise,
                lever_inner=lever_inner, half_width=half_width, perp=perp,
                Cz_lo=Cz.min(), Cz_hi=Cz.max(), Ez_lo=Ez.min(), Ez_hi=Ez.max())


res = []
for L, xa, rl, psi, p, R in itertools.product(
        [52, 55, 58, 60, 62, 65],
        np.arange(24, 33.1, 1.0),
        np.arange(12, 21.1, 1.0),
        np.arange(150, 211, 5),
        [11.5, 12.0, 12.5, 13.0],
        [14, 15, 16, 18, 20]):
    r = evaluate(L, xa, rl, psi, p, R)
    if r is None:
        continue
    ok = (r['mu_min'] >= 55 and r['delta_max'] <= 25 and r['lever_inner'] >= 5.5
          and r['half_width'] <= 54 and r['perp'] >= LINK_W + 3 and r['rise'] <= 16)
    if ok:
        res.append(r)

print(len(res), 'feasible')
res.sort(key=lambda r: (-round(r['MA_min'], 3), r['half_width']))
keys = ['L', 'xa', 'rl', 'psi', 'p', 'R', 'th_c', 'th_o', 'MA_min', 'MA_max', 'stroke',
        'mu_min', 'delta_max', 'rise', 'lever_inner', 'half_width', 'perp', 'Ez_lo', 'Ez_hi', 'Cz_lo', 'Cz_hi']
print(' '.join(f'{k:>8}' for k in keys))
for r in res[:25]:
    print(' '.join(f'{r[k]:8.2f}' for k in keys))
# best per half width bucket
print('\nbest MA per half-width:')
for hw in range(44, 55):
    cand = [r for r in res if r['half_width'] <= hw]
    if cand:
        b = max(cand, key=lambda r: r['MA_min'])
        print(hw, ' '.join(f'{b[k]:7.2f}' for k in keys))
