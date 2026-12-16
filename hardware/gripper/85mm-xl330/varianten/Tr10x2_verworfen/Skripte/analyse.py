"""Kinematik-, Kraft- und Zeitauslegung des 85-mm-Greifers mit XL330-M077-T (Diagramm + Kennwerte)."""
import json
import math
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import greifer_modell as g

OUT = sys.argv[1] if len(sys.argv) > 1 else "."

# --- Spindel Tr10x2 (DIN 103), Sechskantmutter, gefettet
P_H = 2.0                     # Steigung [mm]
D2 = 9.0                      # Flankendurchmesser [mm]
LAM = math.atan(P_H / (math.pi * D2))


def eta(mu):
    rho = math.atan(mu / math.cos(math.radians(15)))   # 30 deg Trapez -> Flankenwinkel 15 deg
    return math.tan(LAM) / math.tan(LAM + rho), math.degrees(rho)


MU_LO, MU_HI = 0.10, 0.15
ETA_LO, RHO_LO = eta(MU_HI)   # konservativ
ETA_HI, RHO_HI = eta(MU_LO)
ETA_LINK = 0.90               # Reibung in 4 Gelenken + Fuehrung (Schaetzung)

# --- Servo DYNAMIXEL XL330-M077-T bei 5,0 V (ROBOTIS e-Manual)
T_STALL, I_STALL, KT, W0 = 0.215, 1.47, 0.146, 383.0
I_LIM = 1.0                   # empfohlene Strombegrenzung beim Greifen [A]
T_MOVE = 6.5                  # Fahrzeit auf -> zu fuer die Kurve "Fahrt" [s]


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
z_tip = np.array([p["Bi"][1] for p in P]) - g.FINGER_LEN

stroke = Cz[0] - Cz[-1]
revs = stroke / P_H
w_move = revs / T_MOVE * 60 * 1.1                         # Spitzendrehzahl (Trapezprofil)
M_move = T_STALL * (1 - w_move / W0)
M_lim = I_LIM * KT
Fax = {"fahrt": f_axial(M_move, ETA_LO), "stillstand_1.0A": f_axial(M_lim, ETA_HI),
       "stillstand_1.47A": f_axial(T_STALL, ETA_HI)}
FG = {k: v * MA / 2 * ETA_LINK for k, v in Fax.items()}

res = {
    "oeffnung_max_mm": 2 * g.TRAVEL,
    "hub_mutter_mm": round(float(stroke), 2),
    "umdrehungen_servo": round(float(revs), 2),
    "drehzahl_U_min": {f"{t}s": round(float(revs / t * 60), 1) for t in (5, 6.5, 8)},
    "servo_moment_verfuegbar_Nm": {f"{t}s": round(float(T_STALL * (1 - revs / t * 60 * 1.1 / W0)), 3)
                                   for t in (5, 6.5, 8)},
    "encoder_pulse_gesamt": int(round(revs * 4096)),
    "uebersetzung_mutterweg_je_fingerweg": [round(float(MA.min()), 3), round(float(MA.max()), 3)],
    "uebertragungswinkel_min_grad": round(float(mu_t.min()), 1),
    "koppelwinkel_max_grad": round(float(delta.max()), 1),
    "lenkerwinkel_grad": [round(float(th[0]), 1), round(float(th[-1]), 1)],
    "fingerspitze_hubaenderung_mm": round(float(z_tip.max() - z_tip.min()), 1),
    "steigungswinkel_grad": round(math.degrees(LAM), 2),
    "reibwinkel_grad": [round(RHO_HI, 2), round(RHO_LO, 2)],
    "selbsthemmend": bool(math.degrees(LAM) < RHO_HI),
    "wirkungsgrad_spindel": [round(ETA_LO, 3), round(ETA_HI, 3)],
    "axialkraft_N": {k: round(v, 0) for k, v in Fax.items()},
    "greifkraft_je_finger_N": {k: [round(float(v.min()), 1), round(float(v.max()), 1)] for k, v in FG.items()},
    "spindellaenge_mm": round(g.Z_ST - g.Z_SE, 1),
    "gesamthoehe_zu_mm": round(g.Z_TOP - (g.pose(0)["Bi"][1] - g.FINGER_LEN), 1),
    "gesamthoehe_auf_mm": round(g.Z_TOP - (g.pose(g.TRAVEL)["Bi"][1] - g.FINGER_LEN), 1),
    "weg_bis_anschlag_auf_umdrehungen": round((g.pose(g.TRAVEL)["C"][1] - g.pose(g.S_STOP)["C"][1]) / P_H, 2),
}
# Lenkerkraefte (Grifflage Padmitte und Fingerspitze), Gelenk-Flaechenpressung
bo = (g.AO[0] - g.AI[0], g.AO[1] - g.AI[1])
d_perp = min(abs(bo[0] * math.cos(math.radians(t)) + bo[1] * math.sin(math.radians(t))) for t in th)
for key in ("stillstand_1.0A", "stillstand_1.47A"):
    for tag, h in (("padmitte", -0.5 * (g.PAD_Z0 + g.PAD_Z1)), ("fingerspitze", g.FINGER_LEN)):
        Fo = float(FG[key].max()) * h / d_perp
        res[f"lenkerkraft_{tag}_{key}_N"] = round(Fo, 0)
        res[f"lochleibung_{tag}_{key}_MPa"] = round(Fo / (3.0 * 2 * g.YL), 2)
json.dump(res, open(f"{OUT}/auslegung.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))

# --- Diagramm
fig, ax = plt.subplots(2, 2, figsize=(11, 7.5), constrained_layout=True)
o = 2 * s
a0 = ax[0, 0]
a0.plot(o, Cz - Cz[-1], color="#3a6fd8")
a0.set(title="Mutterhub (Servoweg) über Öffnung", xlabel="Öffnung zwischen Pads [mm]",
       ylabel="Mutter über Endlage auf [mm]")
sec = a0.secondary_yaxis("right", functions=(lambda v: v / P_H, lambda v: v * P_H))
sec.set_ylabel("Servo-Umdrehungen ab Endlage auf")
a1 = ax[0, 1]
a1.plot(o, FG["fahrt"], label=f"Fahrt in {T_MOVE:g} s ({M_move:.2f} Nm, η={ETA_LO:.2f})", color="#d8603a")
a1.plot(o, FG["stillstand_1.0A"], label=f"Zugreifen, Strom {I_LIM:g} A ({M_lim:.3f} Nm, η={ETA_HI:.2f})",
        color="#8a3ad8")
a1.plot(o, FG["stillstand_1.47A"], label=f"Zugreifen, voller Strom ({T_STALL} Nm)", color="#999999", ls="--")
a1.set(title="Greifkraft je Finger", xlabel="Öffnung zwischen Pads [mm]", ylabel="Kraft [N]", ylim=(0, None))
a1.legend(fontsize=8, loc="lower right")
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
fig.suptitle("Greifer 85 mm mit DYNAMIXEL XL330-M077-T und Tr10x2", fontsize=12)
fig.savefig(f"{OUT}/auslegung_diagramme.png", dpi=130)
print("Diagramm gespeichert")
