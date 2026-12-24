#!/usr/bin/env python3
"""U07: Reihenfolge der Schutzstufen aus den Ziehungen von U07_schwellen.py (unabhängige Baugruppen; je 100 000 Paare)."""
import os, json
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
Z = np.load(os.path.join(H, "U07_ziehungen.npz"))
ROH = {(x["kennung"], x["temperatur"]): x for x in json.load(open(os.path.join(H, "U07_schwellen_roh.json"), encoding="utf-8"))["zeilen"]}
F = ["25 °C", "0–60 °C", "85 °C"]
y = lambda k, f, a: Z[f"{k}|{f}|{a}"].astype(float)
rng = np.random.default_rng(7)
out = []
def paar(text, a, b, da=0.0, db=0.0, fa=1.0, fb=1.0):
    """Anteil der Ziehungen mit a·fa+da > b·fb+db (falsche Reihenfolge), Eckwertabstand min(b)-max(a)."""
    s = []
    for f in F:
        w = []
        for art in "NG":
            A = y(a, f, art) * fa + da; B = rng.permutation(y(b, f, art)) * fb + db
            w.append(100 * np.mean(A > B))
        ra, rb = ROH[(a, f)], ROH[(b, f)]
        d = (rb["min"] * fb + db) - (ra["max"] * fa + da)
        s.append(f"{f}: {w[0]:.2f}/{w[1]:.2f} % (Eckabstand {d:+.2f})")
    out.append(f"{text}\n    " + "; ".join(s))
def titel(t): out.append("\n== " + t)
titel("Spannung unten (falsch = erste Größe liegt höher als die zweite)")
paar("U5-Latch (B10) über Software-Einbruch (I07)", "B10", "I07")
paar("Haupt-UV (A01) über U5-Latch (B10), langsame Entladung", "A01", "B10")
paar("Haupt-UV (A01 + 0,165 V Masseversatz) über U5-Latch (B10 + 0,035 V Abfall im Hauptpfad), langsame Entladung bei 50 A", "A01", "B10", da=0.165, db=0.035)
paar("U2-Unterspannung ohne Speicher (B06) über U5-Latch (B10)", "B06", "B10")
paar("Haupt-UV (A01) über Software-Einbruch (I07)", "A01", "I07")
paar("Haupt-UV (A01) über uv_shutdown 31,5 V bei 0 A (I05)", "A01", "I05")
paar("Haupt-UV steigend (A02) über uv_warn 33,5 V (I01): Akku startet nicht mehr", "A02", "I01")
paar("Haupt-UV steigend (A02) über uv_dock 33,0 V (I03)", "A02", "I03")
out.append("uv_warn/uv_dock/uv_shutdown unter Last nach dip_stop\n    gleicher Messwert, gerechnete Schwelle 33,5/33,0/31,5 V − I·80 mOhm gegen 31,0 V: dip_stop kommt in allen Exemplaren zuerst ab "
           + "/".join(f"{(u - 31.0) / 0.08:.2f}".replace(".", ",") for u in (33.5, 33.0, 31.5)) + " A, unabhängig vom wirklichen Akkuwiderstand")
titel("Spannung unten, Zeit bei Sprung (falsch = Hauptschalter schneller als U5)")
paar("Sprung 36→25 V: U5 (B14) später als Hauptschalter (A05)", "B14", "A05")
paar("Sprung 33→27,5 V: U5 (B15) später als Hauptschalter (A06)", "B15", "A06")
paar("Sprung 36→10 V: U5 (B16) später als Hauptschalter (A07)", "B16", "A07")
paar("Sprung 36→10 V: U5 (B16) später als U2 ohne Speicher (B30)", "B16", "B30")
def fw_einbruch(n=100_000):                                     # I30: 10 ms + 0…10 ms Raster + 0…13 ms Messung, 2 % mit einem Schritt mehr
    return 10 + rng.uniform(0, 10, n) + rng.uniform(0, 13, n) + 10.0 * (rng.random(n) < 0.02)
for kn, t_ in (("B14", "36→25 V"), ("B15", "33→27,5 V"), ("B16", "36→10 V")):
    out.append(f"dip_stop der Firmware (I30) später als U5 ({kn}), Sprung {t_}\n    " + "; ".join(
        f"{f}: " + "/".join(f"{100*np.mean(fw_einbruch() > y(kn, f, a)):.2f}" for a in "NG") + f" % (Eckabstand {ROH[(kn, f)]['min'] - 43.0:+.0f} ms)" for f in F))
titel("Spannung oben, Motion-Bus und Systembus")
paar("Akku voll 42,0 V über Chopper AUS (D02)", "D02", "D02", fa=0.0, da=42.0)
paar("Ladegerät 42,42 V über Chopper AUS (D02)", "D02", "D02", fa=0.0, da=42.42)
paar("Ladegerät 42,42 V über Haupt-OV (A09)", "A09", "A09", fa=0.0, da=42.42)
paar("Motion-Abschaltung (D04) über Durchbruch D60 (J03)", "D04", "J03")
paar("Chopper EIN (D01) über ov_stop ohne Abgleich (I11)", "D01", "I11")
paar("Chopper EIN (D01) über ov_stop mit Abgleich (I12)", "D01", "I12")
paar("Chopper EIN (D01) über ov_warn/ov_no_chopper ohne Abgleich (I09)", "D01", "I09")
paar("Chopper EIN (D01) über ov_warn/ov_no_chopper mit Abgleich (I10)", "D01", "I10")
paar("ov_stop ohne Abgleich (I11) über Abschaltung U32B (D04)", "I11", "D04")
paar("ov_stop mit Abgleich (I12) über Abschaltung U32B (D04)", "I12", "D04")
paar("Chopper EIN (D01) über Haupt-OV (A09, Akkuseite)", "D01", "A09")
paar("Haupt-OV (A09) unter Motion-Abschaltung U32B (D04): Anteil A09 < D04", "A09", "D04", fa=-1, fb=-1)
paar("Motion-Abschaltung (D04) über eFuse-OVP (C11)", "D04", "C11")
for f in F:
    for art in "NG":
        v = y("I09", f, art); w = y("I11", f, art)
        out.append(f"    ov_warn/ov_no_chopper ohne Abgleich löst schon unter 42,0 V aus ({f}, {art}): {100*np.mean(v < 42.0):.2f} %; ov_stop unter 43,17 V (Chopperbereich): {100*np.mean(w < 43.17):.2f} %")
titel("Strom")
paar("i_stop 50 A (I14) über Motion-Überstrom (B01)", "I14", "B01")
paar("Motion-Überstrom (B01) + 3 A übrige Last über Haupt-Überstrom (A13)", "B01", "A13", da=3.0)
paar("Motion-Überstrom (B01) + 3 A über Haupt-Überstrom nach TI-Rechenweg (A12)", "B01", "A12", da=3.0)
paar("Motion-Überstrom (B01) + 3 A über Rückfallschwelle des Haupt-Überstroms (A34)", "B01", "A34", da=3.0)
paar("Motion-Überstrom (B01) + 5,3 A (beide eFuses an der Grenze) über Rückfallschwelle (A34)", "B01", "A34", da=5.3)
paar("Motion-Überstrom (B01) + 5,3 A über Haupt-Überstrom (A13)", "B01", "A13", da=5.3)
paar("Motion-Kurzschluss (B04) + 3 A über Haupt-Kurzschluss (A16)", "B04", "A16", da=3.0)
paar("Haupt-Überstrom (A13) über Motion-Kurzschluss (B04)", "A13", "B04")
paar("Ruhestromgrenze 12 A ohne Abgleich (I15) über 13 A Leitungsgrenze", "I15", "I15", fb=0.0, db=13.0)
paar("Ruhestromgrenze 12 A mit Abgleich (I16) über 13 A Leitungsgrenze", "I16", "I16", fb=0.0, db=13.0)
titel("Zeit")
paar("Motion-Überstromzeit (B02) über Haupt-Überstromzeit (A14)", "B02", "A14")
paar("Motion-Kurzschluss-Laufzeit (B05) über Haupt-Kurzschluss-Laufzeit (A17)", "B05", "A17")
paar("Startkette (F08) über Startfenster (F06)", "F08", "F06")
paar("Langer Druck (F03) unter arms_park 10 s: Anteil F03 < 10 s", "F03", "F03", fa=-1, fb=0.0, db=-10.0)
paar("Tastendruck sofort beim Anstecken bei 36 V: Einschalten (0,20 s U17 typ. + F01) vor Bereitschaft U1 (A30), falsch = U1 schon bereit", "A30", "F01", fb=1e-3, db=0.20)
titel("Versorgung der Wecklogik")
paar("LTC2954 arbeitet erst ab (E17) über AON_3V3 (E01)", "E17", "E01")
titel("Temperatur")
paar("Bank: Firmware-Warnung 100 °C (I20) über analoger Abschaltung ohne Leckstrom (D12)", "I20", "D12")
paar("Bank: Firmware-Warnung 100 °C (I20) über analoger Abschaltung mit Leckstrom D416 (D13)", "I20", "D13")
for f in F:
    out.append(f"    analoge Bankabschaltung löst nie aus ({f}): " + ", ".join(f"{100*np.mean(y('D13', f, a) > 900):.1f} % ({a})" for a in "NG") +
               f"; t_shutdown 80 °C bei wahren > 85 °C am Fühler: " + ", ".join(f"{100*np.mean(y('I19', f, a) > 85):.2f} % ({a})" for a in "NG"))
titel("Laden")
for f in F:
    out.append(f"    „Laden“ ohne Ladestrom (I22 < 0) ({f}): " + ", ".join(f"{100*np.mean(y('I22', f, a) < 0):.1f} % ({a})" for a in "NG"))
open(os.path.join(H, "U07_staffelung.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out))
