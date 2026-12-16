"""Kinematik-, Kraft- und Zeitauslegung des Greifers (Diagramm + Kennwerte)."""
import json
import math
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import greifer_modell as g

OUT = sys.argv[1] if len(sys.argv) > 1 else "."

# --- Spindel Tr8x2 (DIN 103), Messingmutter, gefettet
P_H = 2.0                     # Steigung [mm]
D2 = 7.0                      # Flankendurchmesser [mm]
LAM = math.atan(P_H / (math.pi * D2))


def eta(mu):
    rho = math.atan(mu / math.cos(math.radians(15)))   # 30 deg Trapez -> Flankenwinkel 15 deg
    return math.tan(LAM) / math.tan(LAM + rho), math.degrees(rho)


MU_LO, MU_HI = 0.10, 0.15
ETA_LO, RHO_LO = eta(MU_HI)   # konservativ
ETA_HI, RHO_HI = eta(MU_LO)
ETA_LINK = 0.90               # Reibung in 4 Gelenken + Fuehrung (Schaetzung)

# --- Motor: NEMA17 Pancake 20 mm (z.B. 17HS08-1004S): Haltemoment ~0,13-0,16 Nm
M_RUN = 0.10                  # nutzbar bei ~80 U/min, 24 V, TMC2209 [Nm]
M_HOLD = 0.14                 # beim Festhalten (Stillstand) [Nm]


def f_axial(M, et):
    return 2 * math.pi * et * M / (P_H * 1e-3)


s = np.linspace(0, g.TRAVEL, 231)
P = [g.pose(x) for x in s]
Cz = np.array([p["C"][1] for p in P])
th = np.degrees([p["th"] for p in P])
MA = -np.gradient(Cz, s)                                 # Mutterweg je mm Fingerweg
rod = np.array([[g.P_LUG - p["E"][0], p["C"][1] - p["E"][1]] for p in P]) / g.R_ROD
lev = np.array([[math.cos(p["psi"]), math.sin(p["psi"])] for p in P])
mu_t = np.degrees(np.arccos(np.clip(np.abs((rod * lev).sum(1)), 0, 1)))   # Uebertragungswinkel
delta = np.degrees(np.arctan2(np.abs(rod[:, 0]), rod[:, 1]))              # Koppel gg. Senkrechte
z_tip = np.array([p["Bi"][1] for p in P]) - 65.0

stroke = Cz[0] - Cz[-1]
revs = stroke / P_H
Fax_run = f_axial(M_RUN, ETA_LO)
Fax_hold = f_axial(M_HOLD, ETA_HI)
FG_run = Fax_run * MA / 2 * ETA_LINK
FG_hold = Fax_hold * MA / 2 * ETA_LINK

res = {
    "oeffnung_max_mm": 2 * g.TRAVEL,
    "hub_mutter_mm": round(float(stroke), 2),
    "umdrehungen": round(float(revs), 2),
    "drehzahl_U_min": {f"{t}s": round(float(revs / t * 60), 1) for t in (5, 6.5, 8)},
    "vollschritte_s": {f"{t}s": round(float(revs / t * 200), 0) for t in (5, 6.5, 8)},
    "uebersetzung_mutterweg_je_fingerweg": [round(float(MA.min()), 3), round(float(MA.max()), 3)],
    "uebertragungswinkel_min_grad": round(float(mu_t.min()), 1),
    "koppelwinkel_max_grad": round(float(delta.max()), 1),
    "lenkerwinkel_grad": [round(float(th[0]), 1), round(float(th[-1]), 1)],
    "fingerspitze_hubaenderung_mm": round(float(z_tip.min() - z_tip.max()) * -1, 1),
    "steigungswinkel_grad": round(math.degrees(LAM), 2),
    "reibwinkel_grad": [round(RHO_HI, 2), round(RHO_LO, 2)],
    "selbsthemmend": bool(math.degrees(LAM) < RHO_HI),
    "wirkungsgrad_spindel": [round(ETA_LO, 3), round(ETA_HI, 3)],
    "axialkraft_N": {"fahrt_0.10Nm": round(Fax_run, 0), "halten_0.14Nm": round(Fax_hold, 0)},
    "greifkraft_je_finger_N": {"fahrt": [round(float(FG_run.min()), 1), round(float(FG_run.max()), 1)],
                               "halten": [round(float(FG_hold.min()), 1), round(float(FG_hold.max()), 1)]},
    "spindellaenge_mm": round(g.Z_ST - g.Z_SE, 1),
    "gesamthoehe_zu_mm": round(g.Z_TOP - (g.pose(0)["Bi"][1] - 65.0), 1),
}
# Lenkerkraefte (Grifflage Padmitte und Fingerspitze), Gelenk-Flaechenpressung
FG = float(FG_hold.max())
d_perp = min(abs(17 * math.cos(math.radians(t)) + 5 * math.sin(math.radians(t))) for t in th)
for tag, h in (("padmitte", 38.0), ("fingerspitze", 65.0)):
    Fo = FG * h / d_perp
    res[f"lenkerkraft_{tag}_N"] = round(Fo, 0)
    res[f"lochleibung_lenker_{tag}_MPa"] = round(Fo / (4 * 12), 2)
json.dump(res, open(f"{OUT}/auslegung.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))

# --- Diagramm
fig, ax = plt.subplots(2, 2, figsize=(11, 7.5), constrained_layout=True)
o = 2 * s
ax[0, 0].plot(o, Cz - Cz[-1], color="#3a6fd8")
ax[0, 0].set(title="Mutterhub über Öffnung", xlabel="Öffnung zwischen Pads [mm]", ylabel="Mutter über Endlage auf [mm]")
ax[0, 1].plot(o, FG_run, label=f"Fahrt ({M_RUN} Nm, η={ETA_LO:.2f})", color="#d8603a")
ax[0, 1].plot(o, FG_hold, label=f"Halten ({M_HOLD} Nm, η={ETA_HI:.2f})", color="#8a3ad8")
ax[0, 1].set(title="Greifkraft je Finger", xlabel="Öffnung zwischen Pads [mm]", ylabel="Kraft [N]", ylim=(0, None))
ax[0, 1].legend(fontsize=8)
ax[1, 0].plot(o, mu_t, label="Übertragungswinkel Koppel–Hebel", color="#2a9d4a")
ax[1, 0].plot(o, delta, label="Koppel gegen Senkrechte", color="#999999")
ax[1, 0].axhline(45, ls=":", color="#2a9d4a", lw=0.8)
ax[1, 0].set(title="Getriebewinkel", xlabel="Öffnung zwischen Pads [mm]", ylabel="Winkel [°]", ylim=(0, 95))
ax[1, 0].legend(fontsize=8)
ax[1, 1].plot(o, z_tip - z_tip.min(), color="#555555")
ax[1, 1].set(title="Höhenlage Fingerspitze (Parallelogramm-Bogen)", xlabel="Öffnung zwischen Pads [mm]",
             ylabel="über tiefster Lage [mm]")
for a in ax.flat:
    a.grid(alpha=0.3)
fig.savefig(f"{OUT}/auslegung_diagramme.png", dpi=130)
print("Diagramm gespeichert")
