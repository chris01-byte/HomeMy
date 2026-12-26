#!/usr/bin/env python3
"""U07: Staffelungsbilder als SVG (Spannung unten/oben, Strom, Temperatur, Zeit) aus U07_schwellen_roh.json.
Heller Balken = Eckwerte, dunkler Balken = 0,1-%- bis 99,9-%-Wert der Streuungsrechnung (Annahme N), Strich = typisch; Fall 0 bis 60 °C."""
import json, math, os
from xml.sax.saxutils import escape
H = os.path.dirname(os.path.abspath(__file__)); ZIEL = os.path.join(H, "U07_bilder"); os.makedirs(ZIEL, exist_ok=True)
R = {(z["kennung"], z["temperatur"]): z for z in json.load(open(os.path.join(H, "U07_schwellen_roh.json"), encoding="utf-8"))["zeilen"]}
T1, T2, NETZ = "#191919", "#666666", "#e3e3e3"
FARBE = {"H": ("#cce3fd", "#257de0"), "F": ("#fbd5c0", "#f47230"), "G": ("#e6e6e6", "#8a8a8a")}   # Hardware, Firmware, Bauteil
FONT = "font-family='Liberation Sans, Arial, Helvetica, sans-serif'"
XL, XP, BP, XN, W = 16, 420, 560, 1000, 1180

def de(x, st): return f"{x:.{st}f}".replace(".", ",").replace("-", "−")
def breite(s, g): return len(s) * g * 0.53

def bild(name, titel, unter, zeilen, x0, x1, ticks, einheit, grenzen=(), log=False, fmt=None, fuss=()):
    f = (lambda v: XP + BP * (math.log10(v) - math.log10(x0)) / (math.log10(x1) - math.log10(x0))) if log else (lambda v: XP + BP * (v - x0) / (x1 - x0))
    k = lambda v: min(max(f(max(v, x0)), XP), XP + BP)
    # Beschriftung der Grenzen in Reihen ohne Überlappung
    # Text rechts neben der Linie (am rechten Rand links davon); jede weitere Linie beginnt in ihrer eigenen Reihe und kreuzt so keinen Text
    reihen = []; pos = []
    for g_x, g_t in sorted(grenzen, key=lambda t: t[0]):
        b = breite(g_t, 11.5); x = f(g_x); links = x + 6 + b > XN + 165
        a_, e_ = (x - 6 - b, x) if links else (x, x + 6 + b)
        for i, r in enumerate(reihen):
            if a_ > r + 14 and all(x > q + 4 for q in reihen[i + 1:]): break
        else: reihen.append(-1e9); i = len(reihen) - 1
        reihen[i] = e_; pos.append((g_x, g_t, x - 6 if links else x + 6, i, "end" if links else "start"))
    kopf = 82 + 17 * len(reihen); rh = 23; hoehe = kopf + rh * len(zeilen) + 44 + 17 * len(fuss)
    s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {hoehe}' width='{W}' height='{hoehe}' role='img' aria-label='{escape(titel)}'>",
         f"<title>{escape(titel)}</title><desc>{escape(unter)}</desc><rect width='{W}' height='{hoehe}' fill='#ffffff'/>"]
    def t(x, y, txt, g=12.5, c=T1, a="start", w="normal"): s.append(f"<text x='{x:.1f}' y='{y:.1f}' font-size='{g}' fill='{c}' text-anchor='{a}' font-weight='{w}' {FONT}>{escape(txt)}</text>")
    t(XL, 26, titel, 17, T1, w="bold"); t(XL, 46, unter, 12.5, T2)
    # Legende
    x = XL; y = 64
    for art, txt in (("H", "Hardware"), ("F", "Firmware"), ("G", "Bauteil oder Gerät")):
        if any(z[2] == art for z in zeilen):
            s.append(f"<rect x='{x}' y='{y - 9}' width='34' height='10' rx='2' fill='{FARBE[art][0]}'/><rect x='{x + 8}' y='{y - 9}' width='18' height='10' fill='{FARBE[art][1]}'/>")
            t(x + 40, y, txt, 12.5, T1); x += 54 + breite(txt, 12.5) + 14
    t(x + 6, y, "hell: Eckwerte · dunkel: 0,1 % bis 99,9 % · Strich: typisch · Punkt: Bereich schmaler als der Punkt", 12.5, T2)
    t(XN + 165, y, f"min / typ / max in {einheit}", 12.5, T2, "end")
    yo, yu = kopf - 4, kopf + rh * len(zeilen) + 4
    for v in ticks:
        s.append(f"<line x1='{f(v):.1f}' y1='{yo}' x2='{f(v):.1f}' y2='{yu}' stroke='{NETZ}' stroke-width='1'/>")
        t(f(v), yu + 16, fmt(v) if fmt else de(v, 0), 11.5, T2, "middle")
    t(XP + BP + 12, yu + 16, einheit if not log else "", 11.5, T2)
    for i, (kn, txt, art, *wert) in enumerate(zeilen):
        y = kopf + rh * i + rh / 2
        t(XP - 14, y + 4.5, txt, 12.5, T1, "end")
        if kn:
            z = R[(kn, "0–60 °C")]; mn, ty, mx, a, b, st = z["min"], z["typ"], z["max"], z["mc_01"], z["mc_999"], z["stellen"]
            fak = wert[0] if wert else 1.0; st = wert[1] if len(wert) > 1 else st
            mn, ty, mx, a, b = (None if v is None else v * fak for v in (mn, ty, mx, a, b))
        else: mn, ty, mx, st = wert; a, b = mn, mx
        hell, dunkel = FARBE[art]
        if mn is not None and mx is not None:
            x1_, x2_ = k(mn), k(mx); br = max(x2_ - x1_, 2)
            if br < 10:                                            # Bereich schmaler als der typische Strich: Punkt in Reihenfarbe
                s.append(f"<circle cx='{k(ty):.1f}' cy='{y}' r='7' fill='#ffffff'/><circle cx='{k(ty):.1f}' cy='{y}' r='5' fill='{dunkel}'/>")
                t(XN + 165, y + 4.5, " / ".join("–" if v is None else de(v, st) for v in (mn, ty, mx)), 12, T1, "end")
                continue
            s.append(f"<rect x='{x1_:.1f}' y='{y - 6}' width='{br:.1f}' height='12' rx='{min(3, br / 2):.1f}' fill='{hell}'/>")
            if a is not None and kn: s.append(f"<rect x='{k(a):.1f}' y='{y - 6}' width='{max(k(b) - k(a), 2):.1f}' height='12' fill='{dunkel}'/>")
        if ty is not None: s.append(f"<rect x='{k(ty) - 2.5:.1f}' y='{y - 9}' width='5' height='18' fill='#ffffff'/><rect x='{k(ty) - 1:.1f}' y='{y - 9}' width='2' height='18' fill='{T1}'/>")
        t(XN + 165, y + 4.5, " / ".join("–" if v is None else de(v, st) for v in (mn, ty, mx)), 12, T1, "end")
    for g_x, g_t, xm, i, anker in pos:
        yl = 82 + 17 * i + 8
        s.append(f"<line x1='{f(g_x):.1f}' y1='{yl - 9}' x2='{f(g_x):.1f}' y2='{yu}' stroke='{T2}' stroke-width='1.5' stroke-dasharray='6 4'/>")
        t(xm, yl, g_t, 11.5, T1, anker)
    for i, z in enumerate(fuss): t(XL, yu + 36 + 17 * i, z, 12, T2)
    s.append("</svg>")
    open(os.path.join(ZIEL, name + ".svg"), "w", encoding="utf-8").write("\n".join(s)); print(name, hoehe)

bild("U07_spannung_unten", "Staffelung Unterspannung", "0 bis 60 °C, neue Teile. Reihenfolge von oben nach unten, wie sie bei fallendem Akku gewollt ist.", [
    ("I01", "uv_warn (Ruhespannung, 10 s)", "F"), ("A02", "Hauptschalter EIN erst ab (U1)", "H", 1.0, 2), ("I03", "uv_dock „zur Station“ (Ruhespannung, 5 s)", "F"),
    ("I05", "uv_shutdown (Ruhespannung, 5 s)", "F"), ("I07", "dip_stop (gemessene Spannung, 20 ms)", "F"), ("B10", "Motion-Latch U5 (0,04 bis 0,36 s)", "H"),
    ("A01", "Hauptschalter AUS (U1, 0,07 bis 1,4 s)", "H", 1.0, 2), ("B07", "Motion-Gate U2 frei (selbsttätig)", "H"), ("B06", "Motion-Gate U2 AUS (ohne Speicher)", "H"),
    ("C09", "eFuses U3/U4 EIN", "H"), ("C10", "eFuses U3/U4 AUS (9 bis 16 µs)", "H"), ("E06", "5-V-Wandler AUS/EIN", "G")],
    16, 35, [16, 18, 20, 22, 24, 26, 28, 30, 32, 34], "V", [(27.5, "BMS trennt 27,5 V (Angabe, Toleranz unbekannt)")],
    fuss=["Bei Last: Die drei uv-Stufen rechnen 80 mOhm · I hinzu, dip_stop nicht; ab 6,25 / 25 / 31,25 A kommt dip_stop deshalb vor uv_shutdown / uv_dock / uv_warn (B06-02).",
          "Masseversatz hebt den Hauptschalter bei 50 A um 0,17 V (A32); Leckstrom von C6 hebt ihn um höchstens 1,07 V (A03, Schranke)."])
bild("U07_spannung_oben", "Staffelung Überspannung", "0 bis 60 °C, neue Teile. Der Hauptschalter misst die Akkuseite, alle anderen Stufen den Systembus oder den Motion-Bus.", [
    ("D02", "Chopper AUS", "H", 1.0, 2), ("D01", "Chopper EIN", "H", 1.0, 2), ("I10", "ov_warn / ov_no_chopper mit Abgleich", "F"), ("I09", "ov_warn / ov_no_chopper ohne Abgleich", "F"),
    ("I12", "ov_stop mit Abgleich (0 bis 25 ms)", "F"), ("I11", "ov_stop ohne Abgleich (0 bis 25 ms)", "F"), ("A09", "Hauptschalter AUS (Akkuseite, 0,1 bis 1,3 ms)", "H", 1.0, 2),
    ("D04", "Motion aus über U32B (2,5 bis 35 µs)", "H", 1.0, 2), ("C12", "eFuses U3/U4 wieder EIN", "H"), ("C11", "eFuses U3/U4 AUS (8,5 bis 14 µs)", "H"),
    ("J02", "Durchbruch D1/D2 (10 mA)", "G"), ("J03", "Durchbruch D60/D61 (1 mA)", "G")],
    40, 62, [40, 42, 44, 46, 48, 50, 52, 54, 56, 58, 60, 62], "V",
    [(42.0, "Akku voll 42,0 V"), (42.42, "Ladegerät 42,42 V"), (50.0, "Fahrantrieb ESS23 höchstens 50 V"), (60.0, "U3/U4 Betrieb bis 60 V (Grenzwert 67 V)")],
    fuss=["Ohne Abgleich liegt die 43,5-V-Schwelle der Firmware bei 32 bis 53 % der Exemplare unter „Chopper EIN“; mit Abgleich bleiben Eckfälle (I10: 42,0 bis 45,0 V).",
          "U1 verträgt 70 V, die MOSFETs und U2 100 V; Klemmspannung von D60 unter Strom bis 69,4 V (21,7 A)."])
bild("U07_strom", "Staffelung Strom", "0 bis 60 °C, neue Teile. Zeiten in Klammern sind die wirksamen Zeiten bis zur Abschaltung.", [
    ("C02", "eFuse 5 V U4 (129 bis 202 ms)", "H"), ("C01", "eFuse PC U3 (129 bis 202 ms)", "H"), ("D16", "Bankstrom bei 43 V", "G"),
    ("I16", "Ruhestrom 12 A mit Nullpunktabgleich (2 s)", "F"), ("I15", "Ruhestrom 12 A ohne Abgleich (2 s)", "F"), ("I13", "i_warn 45 A (1 s)", "F"), ("I14", "i_stop 50 A (2 s)", "F"),
    ("B01", "Motion-Überstrom (0,11 bis 0,19 s)", "H"), ("A12", "Haupt-Überstrom, Rechenweg TI", "H"), ("A34", "Haupt-Überstrom, Rückfallschwelle des Zeitglieds", "H"), ("A13", "Haupt-Überstrom, volle Toleranz (0,33 bis 0,76 s)", "H"),
    ("B04", "Motion-Kurzschluss (3 bis 8 µs)", "H"), ("A16", "Haupt-Kurzschluss (3,5 bis 9,3 µs)", "H")],
    0, 160, [0, 20, 40, 60, 80, 100, 120, 140, 160], "A", [(13.0, "Leitung Lift 13 A"), (50.0, "Akku dauernd 50 A"), (150.0, "BMS 150 A, 1 bis 3 s")],
    fuss=["Zwischen 50,8 und 57,4 A schützt nur die Firmware (2 s); zwischen 57 und 64 A entscheidet das Exemplar, ob Motion-Gate oder Firmware zuerst abschaltet.",
          "Der Hauptschalter misst Motion-Strom plus 1 bis 5,3 A für PC und 5 V. Akkusicherung 60 A: Typ offen (B06-05)."])
bild("U07_temperatur", "Staffelung Temperatur", "Messelektronik bei 0 bis 60 °C. Angegeben ist die wahre Temperatur am jeweiligen Fühler beim Auslösen.", [
    ("I17", "t_warn 60 °C (TH20/TH21)", "F"), ("I18", "t_stop 70 °C (TH20/TH21)", "F"), ("I19", "t_shutdown 80 °C (TH20/TH21)", "F"),
    ("D12", "Bank: analoge Abschaltung J14 ohne Leckstrom", "H"), ("D13", "Bank: analoge Abschaltung J14 mit D416", "H"), ("I20", "Bank: Firmware-Warnung 100 °C (J15)", "F"),
    ("C18", "eFuses U3/U4: Regelung (Sperrschicht)", "H"), ("B22", "Motion-Gate: Übertemperatur an Q11", "H")],
    40, 180, [40, 60, 80, 100, 120, 140, 160, 180], "°C", [(85.0, "ESP32-Modul, U16, U26, U32: Umgebung bis 85 °C"), (130.0, "Laminat Tg 130 °C"), (175.0, "Sperrschicht Q1–Q10 175 °C")],
    fuss=["Die wärmste Stelle liegt laut Entwurf bis 24 K über TH20/TH21. Alle drei Stufen haben denselben Messfehler und vertauschen sich deshalb nicht.",
          "Warnung und analoge Abschaltung der Bank liegen übereinander; bei 85 °C Platinentemperatur schaltet J14 erst ab rund 160 °C oder nie ab (D13, B10-02)."])
def zt(v):
    return {1e-6: "1 µs", 1e-5: "10 µs", 1e-4: "0,1 ms", 1e-3: "1 ms", 1e-2: "10 ms", 1e-1: "0,1 s", 1: "1 s", 10: "10 s", 100: "100 s"}[v]
bild("U07_zeit", "Staffelung Zeit", "0 bis 60 °C, neue Teile, logarithmische Achse. Werte rechts in ms.", [
    ("B05", "Motion-Kurzschluss", "H", 1e-3, 4), ("A17", "Haupt-Kurzschluss", "H", 1e-3, 4), ("D05", "Motion aus bei 46 V", "H", 1e-3, 3), ("C23", "eFuse Unterspannung", "H", 1e-3, 3),
    ("G07", "Not-Halt J22 bis Gate aus", "H", 1e-3, 3), ("A11", "Haupt-Überspannung (Sprung 42 auf 50 V)", "H"), ("I31", "ov_stop (Firmware)", "F"), ("I30", "dip_stop (Firmware)", "F"),
    ("B16", "Motion-Latch U5, Sprung 36 auf 10 V", "H"), ("B15", "Motion-Latch U5, Sprung 33 auf 27,5 V", "H"), ("A07", "Haupt-Unterspannung, Sprung 36 auf 10 V", "H"),
    ("A06", "Haupt-Unterspannung, Sprung 33 auf 27,5 V", "H"), ("B02", "Motion-Überstrom (über FLT_I)", "H"), ("A14", "Haupt-Überstrom (über FLT_N)", "H"),
    ("I40", "Lebenszeichen fehlt (Firmware)", "F"), ("E12", "Watchdog U51", "H"), ("I34", "i_stop (Firmware)", "F"), ("F03", "langer Tastendruck", "H", 1e3, 0), ("F06", "Startfenster U21", "H", 1e3, 0)],
    1e-3, 2e4, [1e-3, 1e-2, 1e-1, 1, 10, 100, 1000, 10000], "ms", [(10.0, "Regelschritt 10 ms"), (500.0, "Flash-Sektor löschen, höchstens 500 ms")], log=True, fmt=lambda v: zt(v / 1e3),
    fuss=["Alle Firmware-Zeiten verlängern sich um 0,8 ms (höchstens 5 ms) je Protokolleintrag und bei jedem 128. Eintrag um 70 ms, höchstens 500 ms (I59, I60).",
          "Unterspannung: U5 ist bei gleichem Sprung in mindestens 99,9 % der Ziehungen schneller als der Hauptschalter; nur die Eckwerte überlappen."])
