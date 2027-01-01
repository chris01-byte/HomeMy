"""Was macht der Akku in der Station? Laden und Warten über viele Stunden, nur gerechnet, nichts gemessen.

Verglichen werden zwei Arten, HomeMY beim Laden eingeschaltet zu lassen:
  akku   Der Rechner läuft vom Akku, das Ladegerät muss ihn mit versorgen (erstes Konzept).
  netz   Rechner, L2, PMU-Logik und Lichtstreifen laufen vom Netzteil der Station, der Akku wird nur geladen.

    python3 laden.py

Annahmen: typische Spannungskurve einer 18650-Zelle mit 2,5 Ah (kein Datenblatt dieses Akkus), 0,10 Ohm Innenwiderstand,
0,10 Ohm Leitung und Kontakte, 0,10 V an den beiden elektronischen Sperren. Die Station hört bei 95 % auf und lädt ab 85 % nach.
"""
import numpy as np

AH, VON, BIS, NACH = 17.5, 0.20, 0.95, 0.85
LADUNG = np.array([0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1.0])
ZELLE = np.array([3.00, 3.33, 3.42, 3.51, 3.58, 3.63, 3.68, 3.77, 3.86, 3.95, 4.06, 4.11, 4.18])
R_AKKU, R_LEITUNG, U_SPERRE, U_ENDE = 0.10, 0.10, 0.10, 42.0
REST_W = 0.5                # was die PMU selbst noch aus dem Akku braucht, von der PMU-Sitzung gerechnet (0,3 bis 0,6 W)
ZYKLEN = 500                # Vollzyklen bis rund 80 % Kapazität, üblich für solche Zellen, für diesen Akku nicht belegt


def ruhe(soc):
    return 10 * np.interp(soc, LADUNG, ZELLE)


def strom(soc, last_w, lader_a):
    """Ladestrom am Ladeanschluss und Strom, der wirklich in die Zellen geht (negativ: Akku wird leerer)."""
    last = last_w / ruhe(soc)
    grenze = (U_ENDE - U_SPERRE - ruhe(soc) + last * R_AKKU) / (R_AKKU + R_LEITUNG)      # ab hier hält das Ladegerät die Spannung
    i = max(0.0, min(lader_a, grenze))
    return i, i - last


def ladezeit(last_w, lader_a, dt=10.0):
    soc, t = VON, 0.0
    while soc < BIS:
        netto = strom(soc, last_w, lader_a)[1]
        if netto <= 0.02:
            return None, soc
        soc, t = soc + netto * dt / 3600 / AH, t + dt
    return t / 3600, soc


def warten(last_w, lader_a, stunden=240, dt=20.0):
    """Vollzyklen je Tag, wenn er tagelang in der Station steht: entladene Menge geteilt durch die Kapazität."""
    soc, laedt, ent = BIS, False, 0.0
    for _ in range(int(stunden * 3600 / dt)):
        netto = strom(soc, last_w, lader_a)[1] if laedt else -last_w / ruhe(soc)
        soc += netto * dt / 3600 / AH
        ent += max(0.0, -netto) * dt / 3600
        if soc >= BIS: laedt = False
        if soc <= NACH: laedt = True
        if soc < 0.05: return None
    return ent / AH / (stunden / 24)


if __name__ == '__main__':
    print(f'{"Roboter braucht":>16s} | {"laden 20 auf 95 %":^30s} | {"Warten: Vollzyklen am Tag":^30s}')
    print(f'{"":>16s} | {"akku 2 A":>9s} {"akku 5 A":>9s} {"netz 2 A":>9s}  | {"akku 2 A":>9s} {"akku 5 A":>9s} {"netz 2 A":>9s}')
    h = lambda w: 'wird leer' if w is None else f'{w:.1f} h'
    z = lambda w: 'wird leer' if w is None else f'{w:.2f}'
    for p in (25, 50, 75, 95):
        a = [ladezeit(p, 2)[0], ladezeit(p, 5)[0], ladezeit(REST_W, 2)[0]]
        b = [warten(p, 2), warten(p, 5), warten(REST_W, 2)]
        print(f'{p:>14d} W | {h(a[0]):>9s} {h(a[1]):>9s} {h(a[2]):>9s}  | {z(b[0]):>9s} {z(b[1]):>9s} {z(b[2]):>9s}')
    for p, i, n in ((50, 5, 'akku 5 A, 50 W'), (REST_W, 2, 'netz 2 A')):
        print(f'{n}: {ZYKLEN} Vollzyklen nur durch Warten nach {ZYKLEN / warten(p, i) / 365:.1f} Jahren')
    print(f'Ausgeschaltet laden mit 2 A: {ladezeit(0.1, 2)[0]:.1f} h;  mit Netzteil und 5-A-Gerät: {ladezeit(REST_W, 5)[0]:.1f} h')
    i, _ = strom(BIS, REST_W, 2)
    print(f'Bei 95 % und 2 A: Ladestrom {i:.2f} A, Akku {ruhe(BIS) + i * R_AKKU:.2f} V, Station misst {ruhe(BIS) + i * (R_AKKU + R_LEITUNG) + U_SPERRE:.2f} V')
    for p in (25, 50):
        kwh = p / (0.93 * 0.88) * 8.76          # Netzteil und getrennter Wandler nach Datenblatt
        print(f'{p} W rund um die Uhr aus der Steckdose: {kwh:.0f} kWh im Jahr, bei 35 ct rund {kwh * 0.35:.0f} Euro')
