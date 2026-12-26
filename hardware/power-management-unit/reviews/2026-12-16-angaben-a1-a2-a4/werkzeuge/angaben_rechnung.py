#!/usr/bin/env python3
"""Angaben A1, A2 und A4 des Projektinhabers (2026-12-16) gegen die Auslegung rechnen.

Nur Grundrechnungen; keine Simulation. Aufruf: python3 angaben_rechnung.py
"""
import math

MU0 = 4e-7 * math.pi
RHO_CU = 0.0178          # Ohm mm2/m bei 20 Grad C

print("== A4 Akkuleitung: 0,6 m je Ader, 6 mm2 ==")
laenge = 0.6             # m je Ader
a = math.sqrt(6.0 / math.pi) * 1e-3          # Leiterradius in m
r_schleife = RHO_CU * 2 * laenge / 6.0
print(f"Leiterradius {a*1e3:.2f} mm, Widerstand hin und zurueck {r_schleife*1e3:.1f} mOhm (20 Grad C)")
for i in (45, 60, 80):
    print(f"  {i} A: Spannungsabfall {i*r_schleife:.2f} V, Verlust {i*i*r_schleife:.1f} W")
print("Induktivitaet der Doppelleitung L = mu0*l/pi * (ln(d/a) + 1/4):")
ind = {}
for name, d in (("eng nebeneinander, 5,5 mm", 5.5e-3), ("50 mm Abstand", 0.05),
                ("100 mm Abstand", 0.10), ("300 mm Abstand", 0.30)):
    L = MU0 * laenge / math.pi * (math.log(d / a) + 0.25)
    ind[name] = L
    print(f"  {name:28s} {L*1e6:.2f} uH")
print("Gespeicherte Energie 1/2 L I^2 (ohne Akku-Innenleben):")
for name in ("eng nebeneinander, 5,5 mm", "300 mm Abstand"):
    for i in (80, 150):
        print(f"  {name:28s} {i:3d} A: {0.5*ind[name]*i*i*1e3:.1f} mJ")
print("Zum Vergleich die Annahme der bisherigen Rechnungen: 2 uH,",
      f"150 A: {0.5*2e-6*150*150*1e3:.1f} mJ")

print("\n== A1 Lift-Wandler: 404-416 uF, 24 V / 20 A, Eingang bis 90 V ==")
c_bus = 3921e-6          # gemessen 2026-12-06, ohne Lift-Wandler
c_lift = 416e-6
steilheit = 3.9 / c_bus  # 3,9 A bei 3921 uF (E3 / GP-04)
print(f"Motion-Bus {c_bus*1e6:.0f} + {c_lift*1e6:.0f} = {(c_bus+c_lift)*1e6:.0f} uF; "
      f"Ladestrom der Rampe {steilheit*(c_bus+c_lift):.2f} A (vorher 3,90 A); "
      f"gerechnet war bis {(c_bus+4700e-6)*1e6:.0f} uF")
eta = 0.90
print(f"Eingangsstrom des Wandlers bei Wirkungsgrad {eta:.2f} (Annahme):")
for i_aus in (5, 10, 20):
    zeile = ", ".join(f"{u:.1f} V: {24*i_aus/eta/u:4.1f} A" for u in (27.5, 36.0, 42.0))
    print(f"  {i_aus:2d} A Ausgang ({24*i_aus} W): {zeile}")
print("Grenzen des Abgangs: J8 Phoenix 1776508 12 A, Leitung 1,0 mm2 rund 13 A")
for u in (27.5, 36.0, 42.0):
    print(f"  12 A am Eingang bei {u} V entsprechen {12*u*eta/24:.1f} A am Ausgang")

print("\n== A2 PC-Wandler: 12 V, 200 W, Eingang bis 60 V ==")
for name, ilim in (("untere Grenze", 2.76), ("nominal", 2.98)):
    for u in (27.5, 30.5, 36.0):
        print(f"  eFuse U3 {name} {ilim} A bei {u} V: {ilim*u:.0f} W am Eingang, "
              f"rund {ilim*u*eta:.0f} W am Ausgang")
print(f"  200 W am Ausgang braeuchten bei 27,5 V {200/eta/27.5:.1f} A")

print("\n== A2 5-V-Wandler Mean Well DDR-30L-5 ==")
p_ein = 30 / 0.86
t_halt = 18e-3           # Datenblatt: hold up 18 ms bei 48 V
c = 2 * p_ein * t_halt / (48**2 - 17**2)
print(f"Eingangskapazitaet aus der Haltezeit (18 ms bei 48 V, Abschaltung 17 V): rund {c*1e6:.0f} uF")
print(f"Eingangsstrom bei Volllast: {p_ein/27.5:.2f} A bei 27,5 V (eFuse U4 nominal 1,98 A)")
