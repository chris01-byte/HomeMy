"""Schaubilder für den Bericht."""
import json, math, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker
from matplotlib.patches import Rectangle, Polygon
import trimesh
import welt, strahlen, sicht, abtastung as ab
from faelle import MOUNTS, robot_parts

OUT = sys.argv[1]
INK, MUTED, GRID = '#1f2933', '#6b7785', '#e3e7ec'
C_L2, C_STL, C_OAK = '#2f6fd6', '#d9822b', '#7a8a99'
plt.rcParams.update({'font.size': 11, 'axes.edgecolor': MUTED, 'axes.labelcolor': INK, 'xtick.color': MUTED,
                     'ytick.color': MUTED, 'axes.spines.top': False, 'axes.spines.right': False})

robot = robot_parts()
sz = strahlen.Szene(robot)
mesh = trimesh.util.concatenate([m for _, m in robot])


def silhouette(ax):
    s = mesh.section(plane_origin=[0, 0, 0], plane_normal=[0, 1, 0])
    if s is not None:
        p2, _ = s.to_2D(to_2D=np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]]))
        for poly in p2.polygons_full:
            ax.add_patch(Polygon(np.array(poly.exterior.coords), closed=True, fc='#c9ced6', ec='#8e98a3', lw=0.6, zorder=3))


def obstacles(ax):
    ax.add_patch(Rectangle((0.60, 0.72), 0.80, 0.03, fc='none', ec=INK, lw=1.2, zorder=4))
    for x in (0.70, 1.26):
        ax.add_patch(Rectangle((x, 0.0), 0.04, 0.72, fc='none', ec=INK, lw=0.8, zorder=4))
    ax.text(1.0, 0.78, 'Tisch 0,75 m', ha='center', color=INK, fontsize=10)
    ax.add_patch(Rectangle((1.70, 1.18), 0.30, 0.02, fc='none', ec=INK, lw=1.2, zorder=4))
    ax.add_patch(Rectangle((2.00, 0.0), 0.02, 1.8, fc='none', ec=INK, lw=0.8, zorder=4))
    ax.text(1.85, 1.24, 'Wandregal 1,20 m', ha='center', color=INK, fontsize=10)


xs = np.arange(-0.6, 2.3, 0.01); zs = np.arange(0.0, 1.81, 0.01)
X, Z = np.meshgrid(xs, zs)
P = np.column_stack([X.ravel(), np.zeros(X.size), Z.ravel()])
pos, tilt = MOUNTS['A Stirn 0,96 m']
vis_l2 = sicht.visible(sz, np.array(pos), sicht.axis_of(-tilt), P).reshape(X.shape)
# OAK: angenommen 20 Grad geneigt, 55 Grad senkrechtes Sichtfeld, Tiefe ab 0,35 m
cam = np.array([0.02, 0, 1.24]); d = P - cam; dist = np.linalg.norm(d, axis=1)
elev = np.degrees(np.arctan2(d[:, 2], d[:, 0]))
inside = (d[:, 0] > 0) & (elev <= -20 + 27.5) & (elev >= -20 - 27.5) & (dist >= 0.35) & (dist <= 4)
t, _ = sz.cast(cam, d / dist[:, None])
vis_oak = (inside & (t >= dist - 0.01)).reshape(X.shape)

fig, axs = plt.subplots(1, 2, figsize=(13, 6.2), sharey=True)
for ax, title, vis, col in ((axs[0], 'Heute: STL-27L (Ebene 15 cm) und OAK', None, None),
                             (axs[1], 'Mit L2 an A (Stirn 0,96 m, Achse 20° nach unten)', vis_l2, C_L2)):
    if vis is None:
        ax.contourf(X, Z, vis_oak.astype(float), levels=[0.5, 1.5], colors=[C_OAK], alpha=0.35)
        ax.plot([0.2, 2.3], [0.15, 0.15], color=C_STL, lw=3, solid_capstyle='butt')
        ax.plot([-0.6, -0.2], [0.15, 0.15], color=C_STL, lw=3, solid_capstyle='butt')
        ax.text(1.55, 0.06, 'STL-27L', color=C_STL, fontsize=10)
        ax.text(1.20, 1.55, 'OAK (geschätzt)', color=MUTED, fontsize=10)
    else:
        ax.contourf(X, Z, vis.astype(float), levels=[0.5, 1.5], colors=[col], alpha=0.30)
        ax.plot([-0.6, -0.2], [0.15, 0.15], color=C_STL, lw=3, solid_capstyle='butt')
        ax.text(-0.58, 0.06, 'STL-27L hinten', color=C_STL, fontsize=10)
        ax.text(1.20, 1.55, 'L2 sieht', color=C_L2, fontsize=10)
    silhouette(ax); obstacles(ax)
    ax.set_title(title, loc='left', color=INK, fontsize=12)
    ax.set_xlim(-0.6, 2.3); ax.set_ylim(0, 1.8); ax.set_aspect('equal')
    ax.set_xlabel('vor der Robotermitte (m)'); ax.grid(color=GRID, lw=0.6)
axs[0].set_ylabel('Höhe über dem Boden (m)')
plt.tight_layout(); plt.savefig(f'{OUT}/abdeckung.png', dpi=110); plt.close()

# Punktwolke: 0,1 s L2 an A vor einem Tisch, Kante 0,45 m vor der Mitte
rng = np.random.default_rng(4)
parts = ab.szene('tisch', 0.25)
two = strahlen.Zwei(strahlen.Szene(robot), [(n, m) for n, m, _ in parts])
axis = sicht.axis_of(-tilt)
pts, g, _ = ab.measure(two, ab.L2, np.array(pos), axis, 0.1, rng)
env = g >= len(robot)
names = np.array(two.names)[g]
fig, axs = plt.subplots(1, 2, figsize=(13, 5.0))
colors = {'platte_kante': '#c2410c', 'platte': '#2f6fd6', 'bein': '#0f766e', 'zarge': '#0f766e', 'boden': '#b8c0ca'}
for ax, (i, j), lab in ((axs[0], (0, 2), 'Höhe (m)'), (axs[1], (0, 1), 'quer (m)')):
    for n, c in colors.items():
        m = env & (names == n)
        ax.scatter(pts[m, i], pts[m, j], s=1.2, color=c, label={'platte_kante': 'vordere 5 cm der Platte', 'platte': 'Tischplatte',
                   'bein': 'Beine, Zarge', 'zarge': None, 'boden': 'Boden'}[n] if n != 'zarge' else None, rasterized=True)
    ax.set_xlabel('vor der Robotermitte (m)'); ax.set_ylabel(lab); ax.grid(color=GRID, lw=0.6)
    ax.set_xlim(0, 1.8)
axs[0].set_ylim(0, 1.2); axs[1].set_ylim(-1.0, 1.0)
axs[0].set_title(f'Seitenansicht: {env.sum()} Punkte in 0,1 s', loc='left', color=INK, fontsize=12)
axs[1].set_title('Draufsicht', loc='left', color=INK, fontsize=12)
axs[0].legend(loc='upper right', markerscale=6, frameon=False, fontsize=9)
plt.tight_layout(); plt.savefig(f'{OUT}/punktwolke.png', dpi=110); plt.close()

# Genauigkeit der Kante
k = json.load(open(Path(__file__).resolve().parent / 'results' / 'kante.json'))
fig, ax = plt.subplots(figsize=(8.2, 4.4))
styles = {'L2 A Stirn 0,96 m 0.1s': (C_L2, '-', 'L2, 0,1 s'), 'L2 A Stirn 0,96 m 0.5s': (C_L2, '--', 'L2, 0,5 s'),
          'L1 PM A Stirn 0,96 m 0.1s': (C_STL, '-', 'L1 PM, 0,1 s'), 'L1 PM A Stirn 0,96 m 0.5s': (C_STL, '--', 'L1 PM, 0,5 s')}
for key, (c, ls, lab) in styles.items():
    rows = k[key]
    e = [r['kante'] for r in rows]; v = [np.percentile(r['abstand_mm'], 95) if r['abstand_mm'] else np.nan for r in rows]
    ax.plot(e, v, color=c, ls=ls, marker='o', ms=4, label=lab)
ax.axhline(20, color=MUTED, lw=1, ls=':'); ax.text(1.52, 21, 'gebraucht: 20 mm', color=MUTED, fontsize=9, ha='right')
ax.set_yscale('log'); ax.set_yticks([2, 5, 10, 20, 50]); ax.get_yaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter()); ax.minorticks_off(); ax.set_xlabel('Tischkante vor der Robotermitte (m)'); ax.set_ylabel('Abstandsfehler, 95 % (mm)')
ax.set_title('Tischkante beim Heranfahren, Einbauort A', loc='left', color=INK, fontsize=12)
ax.grid(color=GRID, lw=0.6, which='both'); ax.legend(frameon=False, fontsize=9)
plt.tight_layout(); plt.savefig(f'{OUT}/kante.png', dpi=110); plt.close()
print('fertig')
