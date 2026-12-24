#!/usr/bin/env python3
"""U07: alle Schwellen, Zeiten und Messfehler der PMU Rev A3 aus Netzliste, Stückliste und Datenblatt.

Aufruf:  python3 U07_schwellen.py           -> U07_schwellen.csv, U07_schwellen_roh.json, U07_schwellen.txt
Bauteilwerte: Netzliste (modell/bauteile.json). Datenblattwerte: Q-Kürzel in Klammern, Verzeichnis QUELLEN.
"""
import csv, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from U07_kern import IC, R, C, Fest, Frei, rechne, N, RNG

HIER = os.path.dirname(os.path.abspath(__file__))
QUELLEN = {
 "Q1": "TI LM74930-Q1, SNOSDF6, Okt. 2023, S. 5–9 (Kennwerte), S. 11/12 (Bild 6-8 bis 6-18), S. 17–22, 26",
 "Q2": "TI TPS4811-Q1, SLUSEE5E, Apr. 2026, S. 8–10, 11/12, 20–27",
 "Q3": "TI TPS2663, SLVSE94G, Juni 2024, S. 5–9 (UVLO/OVP S. 6, Strom und SHDN S. 7, Zeiten S. 8/9), 17–28",
 "Q4": "TI TLV3011B, SBOS300C, Apr. 2023, S. 8–10",
 "Q5": "TI REF5025 (REF50), SBOS410O, Okt. 2025, S. 7/8 (High Grade)",
 "Q6": "TI LM339B, SLCS006Z, Mai 2025, S. 7, 12",
 "Q7": "TI TPS3808, SBVS050N, Aug. 2026, S. 3, 6/7",
 "Q8": "TI TPS7A4001, SBVS162B, Juli 2015, S. 5",
 "Q9": "TI UCC27511, SLUSAW9F, Nov. 2014, S. 9",
 "Q10": "ADI LT3014B, Rev. B, S. 4",
 "Q11": "ADI LTC2954, Rev. B (2954fb), S. 3 (Kennwerte), 5 (Kennlinien), 9 (Formel)",
 "Q12": "ADI LTC6993-1, Rev. F, S. 3, 12/13",
 "Q13": "TI TPS3839, SBVS193D, Juli 2015, S. 7/8",
 "Q14": "TI TPS3431, SNVSB66A, Okt. 2021, S. 5/6",
 "Q15": "TI TLV1117LV, SBVS160C, Jan. 2023, S. 5/6",
 "Q16": "TI INA228, SLYS021A, Mai 2022, S. 5/6",
 "Q17": "Espressif ESP32-S3, Datenblatt, Tab. 5-5/5-6 (S. 66)",
 "Q18": "Murata NCP18XH103F03RB, R/T-Tabelle (10 kOhm ±1 %, B25/50 3380 K ±1 %)",
 "Q19": "Vishay NTCLE100E3, 29049, 07.05.2025, S. 2 und Koeffizienten Mat A (3977 K ±0,75 %)",
 "Q20": "Bourns CSS4J-4026R-L500F: ±1 %, ±100 ppm/K",
 "Q21": "Yageo RT0805BRD07 (0,1 %, 25 ppm/K), RC0805FR-07 (1 %, 100 ppm/K); Vishay TNPW0805…BEEA (0,1 %, 25 ppm/K)",
 "Q22": "TDK B32524R0336K000 (33 µF ±10 %), B32522C0106J000 (10 µF ±5 %); TDK Film General Technical Information Okt. 2025, S. 3, 10, 13 (PET +600 ppm/K, Drift 3 %)",
 "Q23": "TDK C2012X5R0J476M125AC und C2012X5R1E156M125AC: ±20 %, X5R ±15 %, DC-Bias-Kurven der Produktseite",
 "Q24": "Murata GRM21BR71C105KA01L (1 µF ±10 %, X7R), GRM21BR71C104KA01L (100 nF ±10 %, X7R), GRM21B5C1H223JA01L (22 nF ±5 %, C0G)",
 "Q25": "Nexperia BAT54S, 01.07.2022, S. 3 (Tab. 7, Bild 2)",
 "Q26": "TI SN74LVC1G17, SCES351Y, S. 6; SN74LVC1G14, SCES218AA, S. 7 (zwischen 3 V und 4,5 V linear)",
 "Q27": "Nexperia PSMN1R0-100ASF (20.10.2025) S. 6–8, PSMN1R4-100ASE",
 "Q28": "Mean Well DDR-30-SPEC 2026-03-31 (DDR-30L-5) und Prüfbericht DDR-30L-5 (Schutzfunktionen)",
 "Q29": "Firmware firmware/pmu-esp32 (board.c, monitor.c, measure.c, motion.c, app.c), contracts/hardware/pmu-parameters.yaml",
 "Q30": "Allegro ACS71240KEXBLT-010B3 (Pololu 5240)",
 "Q31": "TI TPS22943, SLVS832D, S. 4; TI TCAN1042HGV-Q1, SLLSES9D, S. 9–12",
 "Q32": "Vishay VOS618A; Bourns PTVS1-043C-H; Littelfuse/Vishay SMCJ43A",
 "Q33": "KEMET C1206C105K3RACTU, C1206C475K3RACTU, C1206C473J1GACTU, C0805C223J5GACTU",
 "Q34": "Murata GRM21BR60J226ME39: Isolationswiderstand ≥ 50 Ohm·F bei Nennspannung; GCM21BR72A104KA37: 500 Ohm·F bei 25 °C, 10 Ohm·F bei 125 °C (Faktor 50 auf 100 K)",
 "Q35": "Espressif ESP32-S3-WROOM-1, Moduldatenblatt, Tab. 6-8 (Flash: Seite 0,8 ms typ., 5 ms max.; Sektor 4 KB 70 ms typ., 500 ms max.); gleich ESP32-S3 v2.2, Tab. 5-11 (S. 68)",
 "Q36": "Layoutmodell B13 (ergebnisse/B13.json, rechnungen/B13_masseversatz.txt), bestätigt in gegenpruefung/B13.json; hier übernommen, nicht selbst gerechnet",
 "Q37": "Stromaufteilung B04 (rechnungen/B04_stromaufteilung.txt): V(A)–V(C) 0,303 mOhm bei 25 °C, davon 0,26 mOhm Q4–Q6; Kupferanteil übernommen",
 "Q38": "Verbindliche Randbedingungen W02 (stand/randbedingungen.md, Fassung 1): Widerstand der Akkuseite an J1/J2 für Sekunden (R_QUELLE_S) und für Millisekunden (R_QUELLE_MS), neuer Akku",
 "A": "benannte Annahme (kein Datenblattwert)",
}

# ---- Bauteile -------------------------------------------------------------------------------------------------
def RT(x): return R(x, 0.001, 25e-6)              # Yageo RT 0,1 % 25 ppm/K
def TN(x): return R(x, 0.001, 25e-6)              # Vishay TNPW 0,1 % 25 ppm/K
def RC(x): return R(x, 0.01, 100e-6)              # Yageo RC 1 % 100 ppm/K
SH = lambda: R(0.5e-3, 0.01, 100e-6)              # Bourns CSS4J (ohne Eigenerwärmung)
def PET(x, tol): return C(x, tol, tk=(400e-6, 600e-6, 800e-6))
def C0G(x, tol=0.05): return C(x, tol, tk=(-30e-6, 0.0, 30e-6))
def X7R(x, tol=0.10, bias=(1.0, 1.0, 1.0)): return C(x, tol, klasse=0.15, bias=bias)
def X5R(x, bias): return C(x, 0.20, klasse=0.15, bias=bias)
def ln(x): return np.log(np.maximum(x, 1e-300))

ZEILEN, ZIEH = [], {}


def G(kn, gruppe, groesse, ort, einheit, f, params, quelle, bem="", stellen=3, grenze="", ecke=None):
    """Eine Größe rechnen und als drei Zeilen (je Temperatur) ablegen."""
    for d in rechne(f, params, ecke=ecke):
        assert d["pruef"], f"{kn} {d['fall']}: Ziehungen außerhalb der Eckwerte {d['min']} {d['max']}"
        ZIEH[(kn, d["fall"])] = (d.pop("yN"), d.pop("yG"))
        ZEILEN.append(dict(kennung=kn, gruppe=gruppe, groesse=groesse, messort=ort, einheit=einheit,
                           temperatur=d["fall"], min=d["min"], typ=d["typ"], max=d["max"], mc_01=d["N0.1"],
                           mc_50=d["N50"], mc_999=d["N99.9"], gl_01=d["G0.1"], gl_999=d["G99.9"], art="gerechnet",
                           quelle=quelle, bemerkung=bem, stellen=stellen, grenze=grenze))


def D(kn, gruppe, groesse, ort, einheit, lo, typ, hi, quelle, bem="", stellen=3, voll=None, grenze=""):
    """Reiner Datenblattwert (eine Einflussgröße): Eckwerte = Datenblatt; Streuung nur aus der Verteilungsannahme.
    None = im Datenblatt nicht genannt (nicht möglich)."""
    if None in (lo, typ, hi):
        namen = [n for n, x in zip(("Kleinstwert", "typischer Wert", "Höchstwert"), (lo, typ, hi)) if x is None]
        if len(namen) < 3:
            bem = (bem + "; " if bem else "") + "nicht möglich: " + ", ".join(namen) + " im Datenblatt nicht genannt, deshalb auch keine Streuungsrechnung"
        for fall in ("25 °C", "0–60 °C", "85 °C"):
            ZEILEN.append(dict(kennung=kn, gruppe=gruppe, groesse=groesse, messort=ort, einheit=einheit, temperatur=fall,
                               min=lo, typ=typ, max=hi, mc_01=None, mc_50=None, mc_999=None, gl_01=None, gl_999=None,
                               art="Datenblatt, unvollständig", quelle=quelle, bemerkung=bem, stellen=stellen, grenze=grenze))
        return
    G(kn, gruppe, groesse, ort, einheit, lambda x: x, {"x": IC(lo, typ, hi, voll=voll)}, quelle, bem, stellen, grenze)


# =================================================================================================================
# A  Hauptschalter U1 LM74930-Q1
# =================================================================================================================
g = "A Hauptschalter"
UVF, UVR = IC(0.533, 0.55, 0.573), IC(0.585, 0.60, 0.63)
ILK = IC(0.0, 50e-9, 200e-9)
f_teiler = lambda v, ra, rb, i: v * (1 + ra / rb) + i * ra
pu = dict(ra=RT(523e3), rb=RT(10.1e3), i=ILK)
G("A01", g, "Unterspannung AUS (fallend)", "BATT_SENSED_P", "V", f_teiler, dict(v=UVF, **pu), "Q1 Q21",
  "ohne Leckstrom von C6 (siehe A03)")
G("A02", g, "Unterspannung EIN (steigend)", "BATT_SENSED_P", "V", f_teiler, dict(v=UVR, **pu), "Q1 Q21",
  "Einschalten nur über Taster; ohne Leckstrom von C6")
# Leckstrom C6: Riso >= 50 Ohm·F / 47 uF = 1,06 MOhm bei Nennspannung und 25 °C, linear auf 0,55 V gerechnet
IR = lambda T: 50.0 ** ((np.asarray(T, float) - 25) / 100.0)      # Q34: Faktor 50 auf 100 K
G("A03", g, "Zuschlag auf A01/A02 durch Leckstrom von C6 (obere Schranke)", "BATT_SENSED_P", "V",
  lambda g6, ra: 0.55 * g6 * ra, dict(g6=Frei(lambda T: (0 * IR(T), 47e-6 / 1000 * IR(T), 47e-6 / 50 * IR(T))), ra=RT(523e3)),
  "Q34 A", "typisch 1000 Ohm·F angenommen; TDK nennt den Isolationswiderstand nur auf der gesperrten Produktseite; bei 9 % der "
  "Nennspannung ist der Leckstrom kleiner als linear gerechnet")
B6 = (0.86, 0.90, 0.93)                                            # DC-Bias bei 0,55..0,80 V (Kurve: 1 V 39 µF)
par = lambda a, b: a * b / (a + b)
f_tau = lambda ra, rb, c: par(ra, rb) * c * 1e3
G("A04", g, "Zeitkonstante Unterspannungsfilter (R25||R26)·C6", "MAIN_UVLO", "ms", f_tau,
  dict(ra=RT(523e3), rb=RT(10.1e3), c=X5R(47e-6, B6)), "Q23 Q21", "Kleinsignalkapazität laut TDK-Kurve bis 28 % kleiner: Zeiten "
  "können um diesen Anteil kürzer sein", 0)
def f_verz(v0, ve):
    def f(v, ra, rb, i, c):
        vth = v * (1 + ra / rb) + i * ra
        return par(ra, rb) * c * 1e3 * ln((v0 - ve) / np.maximum(vth - ve, 1e-9))
    return f
pv = dict(v=UVF, c=X5R(47e-6, B6), **pu)
G("A05", g, "Verzögerung Unterspannung bei Sprung 36 → 25 V", "BATT_SENSED_P", "ms", f_verz(36, 25), pv, "Q1 Q23", "", 0)
G("A06", g, "Verzögerung Unterspannung bei Sprung 33 → 27,5 V", "BATT_SENSED_P", "ms", f_verz(33, 27.5), pv, "Q1 Q23", "", 0)
G("A07", g, "Verzögerung Unterspannung bei Sprung 36 → 10 V", "BATT_SENSED_P", "ms", f_verz(36, 10), pv, "Q1 Q23",
  "Zusammenbruch der Akkuspannung (Kurzschluss, schwacher Akku)", 0)
D("A08", g, "Entprellung UVLO bis HGATE", "U1", "µs", None, 5, 7, "Q1", "Minimum nicht genannt", 1)
po = dict(ra=RT(732e3), rb=RT(10e3), i=ILK)
G("A09", g, "Überspannung AUS (steigend)", "BATT_SENSED_P", "V", f_teiler, dict(v=IC(0.585, 0.60, 0.63), **po), "Q1 Q21",
  "Messort ist die Akkuseite vor dem Hauptschalter, nicht der Systembus", grenze="42,0 V Akku voll")
G("A10", g, "Überspannung wieder frei (fallend)", "BATT_SENSED_P", "V", f_teiler, dict(v=IC(0.533, 0.55, 0.573), **po), "Q1 Q21",
  "wirkt nur, wenn U1 ohne EN-Wechsel weiterläuft; Fehlerspeicher U23 schaltet ab, Wiedereinschalten über Taster (A09 gilt)")
G("A11", g, "Verzögerung Überspannung bei Sprung 42 → 50 V", "BATT_SENSED_P", "ms",
  lambda v, ra, rb, i, c, td: par(ra, rb) * c * 1e3 * ln(8.0 / np.maximum(50 - (v * (1 + ra / rb) + i * ra), 1e-9)) + td,
  dict(v=IC(0.585, 0.60, 0.63), c=X7R(100e-9), td=IC(0.0, 0.004, 0.007), **po), "Q1 Q24", "", 2)
# Überstrom: I = (V_TH·R21/(k·(R22+R64)) - V_OS)/RSH1;  k_nom = 0,1 aus Gl. 3 (12·RSET = 1,2 V/0,1)
VTH = IC(1.08, 1.22, 1.32)
ps = dict(v=VTH, rs=RT(49.9), r1=RT(14.7e3), r2=RT(301.0), sh=SH())
G("A12", g, "Überstrom, Rechenweg des Herstellers (nur Schwellenspannung)", "Akkustrom RSH1", "A",
  lambda v, rs, r1, r2, sh: v * rs / (0.1 * (r1 + r2)) / sh, ps, "Q1 Q20 Q21",
  "TI-Rechner nennt 0,88…1,10 des typischen Werts; Gl. 3 ergibt 79,8 A, mit 1,22 V typisch 81,2 A", 1, "BMS 50 A dauernd, 150 A 1–3 s")
G("A13", g, "Überstrom, mit Spiegel- und Offsetfehler", "Akkustrom RSH1", "A",
  lambda v, rs, r1, r2, sh, k, vo: (v * rs / (0.1 * k * (r1 + r2)) - vo) / sh,
  dict(k=IC(82 / 90, 1.0, 97 / 90), vo=IC(-2.1e-3, 0.0, 2.1e-3), **ps), "Q1 Q20 Q21 A",
  "Annahme: Spiegel zum ILIM-Pin so ungenau wie zum IMON-Pin (82/90/97), Offset ±2,1 mV wie dort; für ILIM nicht einzeln genannt", 1,
  "BMS 50 A dauernd, 150 A 1–3 s")
f_tmr = lambda r, c, i, v: -r * c * 1e3 * ln(1 - v / (i * r))
pt = dict(r=RT(100e3), c=PET(33e-6, 0.10), i=IC(65e-6, 85e-6, 97e-6))
G("A14", g, "Überstromzeit bis FLT_N (setzt Fehlerspeicher, schaltet EN ab)", "MAIN_TMR", "ms", f_tmr,
  dict(v=IC(1.04, 1.1, 1.2), **pt), "Q1 Q22", "maßgebende Zeit: FLT_N löst über U53/U58/U24/U23 die Abschaltung aus, bevor U1 selbst "
  "bei V(TMR_OC) abschaltet; ohne Drift (3 %) und Feuchte", 0)
G("A15", g, "Überstromzeit bis HGATE aus durch U1 selbst", "MAIN_TMR", "ms", f_tmr, dict(v=IC(1.1, 1.2, 1.4), **pt), "Q1 Q22",
  "nur ohne wirksamen Fehlerspeicher", 0)
G("A16", g, "Kurzschluss", "Akkustrom RSH1", "A", lambda v, i, r, sh: (v + i * r) / sh,
  dict(v=IC(17.4e-3, 20e-3, 22e-3), i=IC(9.5e-6, 11e-6, 12e-6), r=RT(3.65e3), sh=SH()), "Q1 Q20 Q21", "", 1, "BMS 150 A")
G("A17", g, "Kurzschluss: Filter R23·C5 plus Laufzeit U1", "U1", "µs", lambda r, c, t: r * c * 1e6 + t,
  dict(r=RT(3.65e3), c=C0G(1e-9), t=IC(0.0, 3.5, 5.5)), "Q1 Q33", "Minimum der Laufzeit nicht genannt (0 angesetzt); Filter "
  "verzögert eine Stromrampe um R·C", 1)
RDS = lambda T: 1 + np.where(np.asarray(T, float) > 25, (np.asarray(T, float) - 25) * 0.0085, (np.asarray(T, float) - 25) * 0.0048)
RCU = lambda: IC(0.030e-3, 0.043e-3, 0.055e-3, abh=lambda T: 1 + 0.0039 * (np.asarray(T, float) - 25))   # Kupfer zwischen A und C (Q37)
G("A18", g, "Rückstrom, schneller Komparator", "Q4–Q6", "A", lambda v, r, cu: v / (r / 3 + cu),
  dict(v=IC(5e-3, 10.5e-3, 16e-3), r=IC(0.60e-3, 0.78e-3, 0.99e-3, abh=RDS), cu=RCU()), "Q1 Q27 Q37 A",
  "RDS(on) min 0,60 mOhm angenommen; Kupferanteil 0,043 mOhm nach dem Abgleich mit B04 ergänzt (vorher ohne Kupfer 15/40/80 A bei 25 °C)", 0,
  "Rückspeisung in den Akku nicht erlaubt (BAT-003)")
D("A19", g, "Rückstrom: Laufzeit DGATE aus", "U1", "µs", None, 0.5, 0.95, "Q1", "Minimum nicht genannt", 2)
G("A20", g, "Durchlassregelung: unterhalb dieses Stroms regelt U1 auf 10,4 mV", "Q4–Q6", "A", lambda v, r, cu: v / (r / 3 + cu),
  dict(v=IC(3.6e-3, 10.4e-3, 13.7e-3), r=IC(0.60e-3, 0.78e-3, 0.99e-3, abh=RDS), cu=RCU()), "Q1 Q27 Q37 A", "Kupferanteil wie A18 ergänzt", 0)
G("A21", g, "Rückstrom unter A18: Zeit, bis der Regler die Gates Q4–Q6 entladen hat", "MAIN_DGATE", "ms",
  lambda q, i: 3 * q / i * 1e3, dict(q=Frei(lambda T: (150e-9 + 0 * T, 250e-9 + 0 * T, 400e-9 + 0 * T)), i=IC(5e-6, 13.5e-6, 25e-6)), "Q1 Q27 A",
  "Schätzung: je FET 150/250/400 nC von rund 11 V bis zur Schwelle; Senkenstrom 5 µA min, 13,5 µA typ, oberes Ende angenommen; "
  "so lange fließt Bremsstrom in den Akku", 0, "BAT-003")
D("A22", g, "Durchlass wieder ein V(AC_FWD)", "A–C", "mV", 150, 177, 200, "Q1", "", 0)
f_en = lambda va, a, b, i: va * b / (a + b) - i * par(a, b)
def _aon(T):                                          # Eckwerte von E01 je Temperaturfall
    T = np.asarray(T, float); k = np.abs(T - 25) < 0.5; h = T > 60.5
    return np.where(k, 3.2467, np.where(h, 3.1685, 3.1785)), 3.3435 + 0 * T, np.where(k, 3.4429, np.where(h, 3.5255, 3.5142))
VAON = Frei(_aon)
G("A23", g, "Pegel MAIN_EN bei AON_WAKE_EN = high", "MAIN_EN", "V", f_en,
  dict(va=VAON, a=RC(100e3), b=RC(100e3), i=IC(0, 155e-9, 360e-9)), "Q1 Q10", "EN und MODE hängen zusammen; Schwelle siehe A24", 2,
  "V(ENR) ≤ 1,05 V")
D("A24", g, "EN-Schwelle steigend (fallend ≥ 0,41 V, typ. 0,7 V)", "MAIN_EN", "V", None, 0.8, 1.05, "Q1", "Minimum nicht genannt", 2)
G("A25", g, "Einschaltverzug bis Gatetreiber bereit (175 µs + C2·V(CAP_UVLOR)/I(CAP))", "U1", "ms",
  lambda c, v, i, t0: t0 + c * v / i * 1e3,
  dict(c=X7R(1e-6, bias=(0.96, 0.99, 1.0)), v=IC(5.4, 6.6, 7.9), i=IC(1.3e-3, 2.7e-3, 4.5e-3), t0=IC(0.10, 0.175, 0.27)), "Q1 Q33 A",
  "I(CAP) max aus Bild 6-4 abgelesen", 2)
G("A26", g, "Anstieg SYS_BUS: Gateladung Q1–Q3 bis Vollspannung 36 V", "MAIN_HGATE", "ms",
  lambda q1, q2, i: 3 * (q1 + q2 * 36 / 50) / i * 1e3,
  dict(q1=Frei(lambda T: (41e-9 + 0 * T, 69.5e-9 + 0 * T, 97e-9 + 0 * T)), q2=Frei(lambda T: (21e-9 + 0 * T, 69.5e-9 + 0 * T, 160e-9 + 0 * T)), i=IC(39e-6, 55e-6, 75e-6)),
  "Q1 Q27 A", "QGS(th) min/max aus QGS-Streuung geschätzt", 1)
D("A27", g, "Ladungspumpe: Unterspannung CAP–VS steigend", "U1", "V", 5.4, 6.6, 7.9, "Q1", "fallend 4,4/5,5/6,6 V", 1)
D("A28", g, "VS-Einschaltschwelle steigend", "U1", "V", 2.4, 2.6, 2.9, "Q1", "fallend 2,2/2,1/2,7 V (Druckfehler im Datenblatt beim typischen Wert)", 1)

NT = "Nachgetragen nach dem Abgleich: "
def f_laden(vb):                                                   # C6 lädt sich nach dem Anstecken über R25 auf
    def f(v, ra, rb, i, c):
        ve = vb * rb / (ra + rb) - i * par(ra, rb)
        return -par(ra, rb) * c * ln(1 - np.minimum(v / ve, 1 - 1e-9))
    return f
B60 = (0.88, 0.93, 0.97)                                           # DC-Bias gemittelt über 0…0,6 V
for kn, vb in (("A29", 42.0), ("A30", 36.0), ("A31", 34.0)):
    G(kn, g, f"Wartezeit nach dem Anstecken des Akkus, bis U1 einschalten kann ({vb:.0f} V)", "MAIN_UVLO", "s", f_laden(vb),
      dict(v=UVR, c=X5R(47e-6, B60), **pu), "Q1 Q21 Q23", NT + "Tastendruck davor wird als Unterspannungsfehler verriegelt (bekannt: B07-03)", 2,
      "frühestes EN 0,25 s nach dem Anstecken (E03 + F01)")
D("A32", g, "Verschiebung von A01/A02 durch Masseversatz bei 50 A (150 A: +0,48…+0,54 V)", "BATT_SENSED_P", "V", 0.15, 0.165, 0.21, "Q36",
  NT + "hebt die Unterspannungsschwelle unter Last; Höchstwert bei warmem Kupfer (×1,26)", 2)
D("A33", g, "Verschiebung von A09/A10 durch Masseversatz bei 50 A (150 A: +0,66 V)", "BATT_SENSED_P", "V", 0.21, 0.22, 0.28, "Q36",
  NT + "nur bei Entladestrom; beim Bremsen und Laden rund 0", 2)

G("A34", g, "Überstrom, Rückfallschwelle: Zeitglied läuft weiter, bis der Strom darunter fällt", "Akkustrom RSH1", "A",
  lambda v, rs, r1, r2, sh, k, vo: (v * rs / (0.1 * k * (r1 + r2)) - vo) / sh,
  dict(ps, v=IC(1.02, 1.15, 1.25), k=IC(82 / 90, 1.0, 97 / 90), vo=IC(-2.1e-3, 0.0, 2.1e-3)), "Q1 Q20 Q21 A",
  NT + "Fehleranteile wie A13; der Vergleicher hat rund 6 % Hysterese", 1, "Motion-Überstrom (B01) plus Strom für PC und 5 V")
D("A35", g, "Fehlermeldung FLT_N nach Unter- oder Überspannung", "U1", "µs", None, 3.0, None, "Q1", NT + "Rückkehr typisch 4 µs", 1, grenze="Startmaske F07; Abtastung der Firmware 10 ms (B07X-02)")
D("A36", g, "Kurzschluss beim Einschalten: Abschaltverzug", "U1", "µs", None, 4.0, 4.6, "Q1", NT + "bei V(VS) = 12 V, V(CS–) = 0 V; dazu Filter R23·C5 3,65 µs", 1, grenze="Kurzschlussfestigkeit Q1–Q3")
D("A37", g, "Betriebsspannung U1 am Pin A: Einschalten (Ausschalten 2,0/2,25/2,45 V)", "MAIN_COMMON", "V", 2.2, 2.45, 2.7, "Q1", NT.rstrip(" :"), 2, grenze="Einbruch bei hartem Kurzschluss (B06-04)")

# =================================================================================================================
# B  Motion-Gate U2 TPS48110-Q1 und Latch U5
# =================================================================================================================
g = "B Motion-Gate"
G("B01", g, "Überstrom", "Motion-Strom RSH2", "A", lambda v, rs, rw, sh: v * (rs / 100) * (39.7e3 / rw) / sh,
  dict(v=IC(29.2e-3, 30.6e-3, 31.5e-3), rs=RT(100.0), rw=RT(39.7e3), sh=SH()), "Q2 Q20 Q21",
  "Datenblatt nennt die Schwelle genau für 100 Ohm / 39,7 kOhm; Gl. 6 ergibt 60,0 A", 1, "Dauerstrom Akku 50 A")
pm = dict(r=RT(100e3), c=PET(10e-6, 0.05), i=IC(73e-6, 82e-6, 91e-6))
G("B02", g, "Überstromzeit bis FLT_I (löscht Freigabe-Latch U27, schaltet INP ab)", "MOTION_TMR", "ms", f_tmr,
  dict(v=IC(1.03, 1.1, 1.2), **pm), "Q2 Q22", "maßgebende Zeit; ohne Drift (3 %) und Feuchte", 0)
G("B03", g, "Überstromzeit bis PD low durch U2 selbst", "MOTION_TMR", "ms", f_tmr, dict(v=IC(1.112, 1.2, 1.3), **pm), "Q2 Q22", "", 0)
# Kurzschluss: V = I_ISCP·(R32 + 464 Ohm), Grenzen bei 2,1 kOhm: 35/40/45 mV
G("B04", g, "Kurzschluss", "Motion-Strom RSH2", "A", lambda v, r, sh: v * (r + 464.0) / 2564.0 / sh,
  dict(v=IC(35e-3, 40e-3, 45e-3), r=RT(2.74e3), sh=SH()), "Q2 Q20 Q21",
  "Grenzen ±12,5 % aus dem Datenblattpunkt 2,1 kOhm auf 2,74 kOhm übertragen (Gl. 11)", 1, "BMS 150 A")
G("B05", g, "Kurzschluss: Filter R32·C12 plus Laufzeit U2", "U2", "µs", lambda r, c, t: r * c * 1e6 + t,
  dict(r=RT(2.74e3), c=C0G(1e-9), t=IC(0.0, 4.0, 5.0)), "Q2 Q33", "Minimum der Laufzeit nicht genannt (0 angesetzt)", 1)
pe = dict(ra=RT(226e3), rb=RT(10e3), i=IC(0, 61e-9, 320e-9))
G("B06", g, "Unterspannung U2 AUS (fallend)", "SYS_BUS_P", "V", f_teiler, dict(v=IC(1.10, 1.11, 1.13), **pe), "Q2 Q21",
  "ohne Leckstrom C406; schaltet selbsttätig wieder ein, wenn INP noch high ist", 2)
G("B07", g, "Unterspannung U2 EIN (steigend)", "SYS_BUS_P", "V", f_teiler, dict(v=IC(1.16, 1.18, 1.20), **pe), "Q2 Q21", "", 2)
G("B08", g, "Zeitkonstante Unterspannungsfilter U2 (R35||R36)·C406", "MOTION_UVLO", "ms", f_tau,
  dict(ra=RT(226e3), rb=RT(10e3), c=X5R(47e-6, (0.68, 0.74, 0.80))), "Q23 Q21", "DC-Bias bei 1,1…1,8 V aus der Kurve (1 V 39 µF, 2 V 31 µF)", 0)
def f_uvlo_auf(vb):
    def f(v, ra, rb, i, c):
        ve = vb * rb / (ra + rb) - i * par(ra, rb)
        return -par(ra, rb) * c * 1e3 * ln(1 - np.minimum(v / ve, 0.999999))
    return f
G("B09", g, "Einschaltverzug U2 nach SYS_BUS-Anstieg auf 36 V (MOTION_UVLO bis 1,18 V)", "MOTION_UVLO", "ms", f_uvlo_auf(36.0),
  dict(v=IC(1.16, 1.18, 1.20), c=X5R(47e-6, (0.68, 0.78, 0.90)), **pe), "Q2 Q23", "davor kein Motion möglich", 0)
UOS, UVREF, UHY = IC(-6e-3, 0.0, 6e-3, voll=(-9e-3, 0.0, 9e-3)), IC(1.223, 1.242, 1.260, drift=100e-6), IC(2e-3, 6e-3, 8e-3)
p5 = dict(vr=UVREF, vo=UOS, vh=UHY, ra=RT(226e3), rb=RT(10e3))
G("B10", g, "Unterspannungs-Latch U5 AUS (fallend)", "SYS_BUS_P", "V", lambda vr, vo, vh, ra, rb: (vr + vo - vh / 2) * (1 + ra / rb),
  p5, "Q4 Q21", "Drift der Referenz 100 ppm/K; löscht das Freigabe-Latch, Motion bleibt aus", 2)
G("B11", g, "Unterspannungs-Latch U5 frei (steigend)", "SYS_BUS_P", "V", lambda vr, vo, vh, ra, rb: (vr + vo + vh / 2) * (1 + ra / rb),
  p5, "Q4 Q21", "", 2)
G("B12", g, "Zuschlag auf B10/B11 durch Leckstrom von C401 (obere Schranke)", "SYS_BUS_P", "V", lambda g6, ra: 1.24 * g6 * ra,
  dict(g6=Frei(lambda T: (0 * IR(T), 15e-6 / 1000 * IR(T), 15e-6 / 50 * IR(T))), ra=RT(226e3)), "Q34 A",
  "wie A03, C401 15 µF/25 V; wirkliche Werte kleiner", 2)
B4 = (0.92, 0.95, 0.98)
G("B13", g, "Zeitkonstante Filter U5 (R62||R63)·C401", "MOTION_LATCH_UV_SENSE", "ms", f_tau,
  dict(ra=RT(226e3), rb=RT(10e3), c=X5R(15e-6, B4)), "Q23 Q21", "DC-Bias bei 1,24…1,8 V aus der Kurve", 0)
def f_verz5(v0, ve):
    def f(vr, vo, vh, ra, rb, c):
        vth = (vr + vo - vh / 2) * (1 + ra / rb)
        return par(ra, rb) * c * 1e3 * ln((v0 - ve) / np.maximum(vth - ve, 1e-9))
    return f
p5c = dict(c=X5R(15e-6, B4), **p5)
G("B14", g, "Verzögerung U5 bei Sprung 36 → 25 V", "SYS_BUS_P", "ms", f_verz5(36, 25), p5c, "Q4 Q23", "", 0)
G("B15", g, "Verzögerung U5 bei Sprung 33 → 27,5 V", "SYS_BUS_P", "ms", f_verz5(33, 27.5), p5c, "Q4 Q23", "", 0)
G("B16", g, "Verzögerung U5 bei Sprung 36 → 10 V", "SYS_BUS_P", "ms", f_verz5(36, 10), p5c, "Q4 Q23", "", 0)
def f_auf5(vb):
    def f(vr, vo, vh, ra, rb, c):
        return -par(ra, rb) * c * 1e3 * ln(1 - np.minimum((vr + vo + vh / 2) * (1 + ra / rb) / vb, 0.999999))
    return f
G("B17", g, "Dauer der Unterspannungsmeldung von U5 nach dem Einschalten (36 V)", "MOTION_FLT_N", "ms", f_auf5(36.0), p5c, "Q4 Q23",
  "hält das Freigabe-Latch gelöscht", 0, "motion_start_delay 500 ms")
G("B18", g, "Dauer der Unterspannungsmeldung von U5 nach dem Einschalten (32 V)", "MOTION_FLT_N", "ms", f_auf5(32.0), p5c, "Q4 Q23",
  "leerer Akku", 0, "motion_start_delay 500 ms")
def f_ramp(vb, vg, r, c, crss, rg):
    i = (vb - vg) / r - vg / rg
    return 36.0 / (i / (c + 2 * crss)) * 1e3
CR = Frei(lambda T: (0.2e-9 + 0 * T, 0.7e-9 + 0 * T, 1.7e-9 + 0 * T))
pr = dict(vb=IC(11.0, 12.0, 13.0), vg=Frei(lambda T: (2.3 + 0 * T, 3.1 + 0 * T, 4.2 + 0 * T)), r=RC(180e3), c=C0G(47e-9), crss=CR, rg=Fest(2.5e6))
G("B19", g, "Rampe MOTION_BUS 0 → 36 V", "MOTION_BUS_P", "ms", f_ramp, pr, "Q2 Q27 Q33 A",
  "Vgs im Linearbetrieb 2,3/3,1/4,2 V aus VGS(th) und Steilheit geschätzt", 1, "ramp_timeout_ms 500")
G("B20", g, "Ladestrom je 1 mF Buskapazität während der Rampe", "MOTION_BUS_P", "A", lambda **k: 36.0 / (f_ramp(**k) / 1e3) * 1e-3, pr,
  "Q2 Q27 Q33 A", "bekannt sind C312/C313 0,94 mF und Lift-Wandler 0,41 mF; Antriebe unbekannt", 2, "Überstrom 58 A")
G("B21", g, "Laden der Bootstrap-Kondensatoren C9 + C29 bis V(BST_UVLOR)", "MOTION_BST", "ms", lambda c, c2, v, i: (c + c2) * v / i * 1e3,
  dict(c=X7R(4.7e-6, bias=(0.90, 0.95, 0.98)), c2=X7R(4.7e-6, bias=(0.90, 0.95, 0.98)), v=IC(7.0, 7.6, 8.1), i=IC(80e-6, 110e-6, 126e-6)), "Q2 Q33 A",
  "beginnt, wenn EN/UVLO über V(ENF)+Hysterese liegt; davor kein Einschalten des Gates", 0)
D("B22", g, "Übertemperatur an Q11 AUS", "Q11 (x 175, y 76)", "°C", 140, 150, 160, "Q2", "gilt für MMBT3904 als Fühler; Wiedereinschalten von U2 "
  "bei rund 130 °C nach 512 ms, das Freigabe-Latch bleibt aber gelöscht", 0, grenze="Basismaterial Tg 130 °C")
D("B23", g, "Abschaltlaufzeit INP ↓ → PD ↓", "U2", "µs", None, None, 1.0, "Q2", "nur Maximum genannt; Gate-Entladung über 10 Ohm rund 1 µs dazu", 1)
G("B24", g, "Abschaltlaufzeit UVLO ↓ → PD ↓", "U2", "µs", lambda x: x, dict(x=IC(0.0, 3.5, 6.0)), "Q2", "Minimum nicht genannt (0 angesetzt)", 1)
# IMON
def f_imon(sh, g0, rs, r59, r60, r61, r258, ron):
    ru = par(r61, r258 + ron); re = par(r59, r60 + ru)
    return 0.9 * g0 * re / rs * sh * ru / (r60 + ru) * (r258 / (r258 + ron)) * 1e6
pim = dict(sh=SH(), g0=IC(1 - 0.0127, 1.0, 1 + 0.0127), rs=RT(100.0), r59=RT(10e3), r60=RT(20e3), r61=RT(10e3), r258=RC(100e3), ron=IC(0, 2, 4.5))
G("B25", g, "Strommessung: Empfindlichkeit am ADC", "MOTION_IMON_ADC", "µV/A", f_imon, pim, "Q2 Q20 Q21", "Firmware rechnet mit 10 465 µV/A", 0)

def f_bereit(vb):
    def f(v, ven, ra, rb, i, c, cb, cb2, vbst, ib):
        ve = vb * rb / (ra + rb) - i * par(ra, rb); tau = par(ra, rb) * c
        t1 = -tau * ln(1 - np.minimum(v / ve, 1 - 1e-9)); t2 = -tau * ln(1 - np.minimum(ven / ve, 1 - 1e-9)) + (cb + cb2) * vbst / ib
        return np.maximum(t1, t2)
    return f
for kn, vb in (("B26", 36.0), ("B27", 30.0)):
    G(kn, g, f"Motion-Gate bereit nach dem Einschalten des Systembusses ({vb:.0f} V): EN/UVLO und Bootstrap", "U2", "s", f_bereit(vb),
      dict(v=IC(1.16, 1.18, 1.20), ven=IC(0.34, 0.743, 0.96), c=X5R(47e-6, (0.68, 0.78, 0.90)),
           cb=X7R(4.7e-6, bias=(0.90, 0.95, 0.98)), cb2=X7R(4.7e-6, bias=(0.90, 0.95, 0.98)), vbst=IC(7.0, 7.6, 8.1), ib=IC(80e-6, 110e-6, 126e-6), **pe),
      "Q2 Q23 Q33", NT + "Zusammenfassung aus B09 und B21; davor läuft jede Freigabe in ramp_timeout_ms (bekannt: S06-02)", 2,
      "motion_start_delay_ms 500 ab Firmwarestart; ramp_timeout_ms 500")
G("B29", g, "Zuschlag auf B06/B07 durch Leckstrom von C406 (obere Schranke)", "SYS_BUS_P", "V", lambda g6, ra: 1.11 * g6 * ra,
  dict(g6=Frei(lambda T: (0 * IR(T), 47e-6 / 1000 * IR(T), 47e-6 / 50 * IR(T))), ra=RT(226e3)), "Q34 A",
  NT + "wie A03; wirkliche Werte kleiner. B06 schaltet ohne Speicherung ab; U5 (B10) muss deshalb höher liegen", 2, "U5-Latch B10")
def f_uv2(v0, ve):
    return lambda v, ra, rb, i, c: par(ra, rb) * c * 1e3 * ln((v0 - ve) / np.maximum(v * (1 + ra / rb) + i * ra - ve, 1e-9))
G("B30", g, "Verzögerung Unterspannung U2 bei Sprung 36 → 10 V", "SYS_BUS_P", "ms", f_uv2(36, 10),
  dict(v=IC(1.10, 1.11, 1.13), c=X5R(47e-6, (0.68, 0.74, 0.80)), **pe), "Q2 Q23", NT + "immer nach U5 (B16)", 0)
prb = dict(pr); prb["vb"] = IC(7.0, 7.9, 8.6)
G("B28", g, "Rampe MOTION_BUS 0 → 36 V mit gerade freigegebener Bootstrapspannung", "MOTION_BUS_P", "ms", f_ramp, prb, "Q2 Q27 Q33 A",
  NT + "V(BST–SRC) 7,0/7,9/8,6 V statt 11…13 V (Pumpe lädt während der Rampe weiter)", 0, "ramp_timeout_ms 500 (kleinster erlaubter Wert 100)")

D("B31", g, "Dauer der Meldung FLT_I nach dem Abschalten (INP low)", "MOTION_FLT_N", "µs", None, 260.0, None, "Q2", NT.rstrip(" :"), 0, grenze="Abtastung der Firmware 10 ms (B05-02)")
D("B32", g, "Selbsttätiger Neuversuch von U2 nach Übertemperatur", "U2", "ms", None, 512.0, None, "Q2", NT + "wirkungslos, solange das Freigabe-Latch U27 gelöscht ist (F02-03)", 0, grenze="Freigabe-Latch U27")

# =================================================================================================================
# C  eFuses U3/U4 TPS26631
# =================================================================================================================
g = "C eFuses"
f_ol = lambda k, r: 18e3 * k / r
G("C01", g, "PC-Abgang: Strombegrenzung I(OL) (R40)", "J9", "A", f_ol, dict(k=IC(0.93, 1.0, 1.07), r=RT(6.04e3)), "Q3 Q21",
  "Grenzen ±7 % aus dem Datenblattpunkt 4,02 kOhm", 2, "PC-003: 3 A bei schwachem Akku; J9 12 A")
G("C02", g, "5-V-Abgang: Strombegrenzung I(OL) (R50)", "J10", "A", f_ol, dict(k=IC(0.92, 1.0, 1.08), r=RT(9.09e3)), "Q3 Q21",
  "Grenzen ±8 % aus dem Datenblattpunkt 9 kOhm", 2)
G("C03", g, "PC-Abgang: Pulsgrenze 2·I(OL) (erst nach PGOOD)", "J9", "A", lambda k, r: 2 * f_ol(k, r), dict(k=IC(0.93, 1.0, 1.07), r=RT(6.04e3)), "Q3",
  "Faktor 2 nur typisch genannt", 2)
G("C04", g, "5-V-Abgang: Pulsgrenze 2·I(OL)", "J10", "A", lambda k, r: 2 * f_ol(k, r), dict(k=IC(0.92, 1.0, 1.08), r=RT(9.09e3)), "Q3", "Faktor 2 nur typisch genannt", 2)
D("C05", g, "Schnellabschaltung I(FASTRIP) = 3·I(OL); I(SCP) 45 A", "U3/U4", "A", None, 8.94, None, "Q3", "nur typisch; U4 5,94 A", 2)
D("C06", g, "Dauer der Pulsgrenze t(CB)", "U3/U4", "ms", 20, 25.5, 31, "Q3", "", 1)
D("C07", g, "Dauer der Strombegrenzung bis Abschalten t(CL)", "U3/U4", "ms", 129, 162, 202, "Q3", "danach verriegelt (MODE offen); Rücksetzen nur "
  "durch UVLO, SHDN oder Spannungsunterbrechung, also Hauptschalter aus/ein", 0)
D("C08", g, "FLT-Verzögerung in der Strombegrenzung", "U3/U4", "ms", 1.09, 1.3, 1.6, "Q3", "", 2)
IUV = IC(-150e-9, 8e-9, 150e-9)
pf = dict(ra=RT(191e3), rb=RT(10e3), i=IUV)
G("C09", g, "Unterspannung EIN (steigend)", "SYS_BUS_P", "V", f_teiler, dict(v=IC(1.176, 1.2, 1.224), **pf), "Q3 Q21", "", 2)
G("C10", g, "Unterspannung AUS (fallend)", "SYS_BUS_P", "V", f_teiler, dict(v=IC(1.09, 1.122, 1.15), **pf), "Q3 Q21", "", 2, "BMS 27,5 V")
pg = dict(ra=RT(402e3), rb=RT(10e3), i=IC(-150e-9, 0.0, 150e-9))
G("C11", g, "Überspannung AUS (steigend)", "SYS_BUS_P", "V", f_teiler, dict(v=IC(1.176, 1.2, 1.224), **pg), "Q3 Q21", "", 2, "TPS2663 60 V Betrieb, 67 V Grenzwert")
G("C12", g, "Überspannung wieder EIN (fallend, selbsttätig)", "SYS_BUS_P", "V", f_teiler, dict(v=IC(1.09, 1.122, 1.15), **pg), "Q3 Q21",
  "PC und Logik kommen danach von selbst wieder", 2)
D("C13", g, "Überspannung: Laufzeit bis FLT", "U3/U4", "µs", 8.5, 11, 14, "Q3", "", 1)
def f_shdn(v, ra, rb, i): return (v / rb - i) * ra + v
G("C14", g, "Freigabe SHDN: Busspannung, ab der V(SHDN) die Schwelle erreicht", "SYS_BUS_P", "V", f_shdn,
  dict(v=IC(0.8, 1.4, 2.0), ra=RC(1e6), rb=RC(82e3), i=IC(0.0, 5e-6, 10e-6)), "Q3 Q21 A",
  "Schwelle nur mit ≥ 0,8 V (fallend) und ≤ 2,0 V (steigend) genannt; der Pin liefert bis 10 µA (hilft beim Einschalten); "
  "typische Werte angenommen", 1)
G("C15", g, "Pegel V(SHDN) bei 50 V am Bus", "PC_SHDN/LOGIC_SHDN", "V", lambda ra, rb, i: (50 / ra + i) * par(ra, rb),
  dict(ra=RC(1e6), rb=RC(82e3), i=Fest(0.0)), "Q3 Q21", "ohne Pinstrom", 2, "Grenzwert 5,5 V, Betrieb 5 V")
G("C16", g, "Rampe am Ausgang 0 → 36 V (C20/C25 22 nF)", "PC_BUCK_IN_P/LOGIC_BUCK_IN_P", "ms", lambda c, i, k: 36.0 * c / (i * k) * 1e3,
  dict(c=C0G(22e-9), i=IC(1.775e-6, 2e-6, 2.225e-6), k=IC(23.5, 25, 26)), "Q3 Q33", "", 1)
D("C17", g, "Einschaltverzug 742 µs + 49,5·C(dVdT)", "U3/U4", "ms", None, 1.83, None, "Q3", "nur Nennwert genannt", 2)
D("C18", g, "Thermische Regelung (Anlauf)", "U3/U4 Sperrschicht", "°C", 136, 145, 154, "Q3", "", 0)
D("C19", g, "Thermische Abschaltung", "U3/U4 Sperrschicht", "°C", None, 165, None, "Q3", "nur typisch; Hysterese 11 K", 0)
D("C20", g, "Rückstrommeldung V(IN)–V(OUT)", "U3/U4", "mV", -20, -15, -9, "Q3", "ohne Sperr-FET nur Meldung an FLT nach 617 µs", 0)

G("C21", g, "Ausgang gut PGTH (steigend)", "PC_BUCK_IN_P/LOGIC_BUCK_IN_P", "V", f_teiler, dict(v=IC(1.176, 1.2, 1.224), **pf), "Q3 Q21", NT + "gleicher Teiler wie UVLO", 2)
G("C22", g, "Ausgang gut PGTH (fallend)", "PC_BUCK_IN_P/LOGIC_BUCK_IN_P", "V", f_teiler, dict(v=IC(1.09, 1.123, 1.15), **pf), "Q3 Q21",
  NT + "entscheidet zwischen schnellem Wiedereinschalten (C24, C25) und neuer Rampe (C26)", 2)
D("C23", g, "Unterspannung: Laufzeit bis FLT und Abschalten", "U3/U4", "µs", 9, 11, 16, "Q3", NT + "kein Filter am UVLO-Teiler", 0, grenze="Hauptschalter überbrückt A05–A07")
D("C24", g, "Wiedereinschalten nach Unterspannung, Ausgang noch über PGTH", "U3/U4", "µs", 70, 150, 251, "Q3", NT.rstrip(" :"), 0)
D("C25", g, "Wiedereinschalten nach Überspannung, Ausgang noch über PGTH", "U3/U4", "µs", 58, 129, 225, "Q3", NT.rstrip(" :"), 0)
G("C26", g, "Wiedereinschalten nach Unterspannung mit neuer Rampe bis 36 V (Ausgang unter PGTH)", "PC_BUCK_IN_P/LOGIC_BUCK_IN_P", "ms",
  lambda c, i, k, t0: t0 + 36.0 * c / (i * k) * 1e3, dict(c=C0G(22e-9), i=IC(1.775e-6, 2e-6, 2.225e-6), k=IC(23.5, 25, 26), t0=IC(1.3, 1.83, 2.4)),
  "Q3 Q33 A", NT + "Verzug 742 µs + 49,5·C nur als Nennwert genannt, ±30 % angenommen", 1)
D("C27", g, "Selbsttätiges Wiedereinschalten nach Überstrom oder Übertemperatur", "U3/U4", "ms", None, None, None, "Q3",
  NT + "nicht möglich: MODE offen = verriegelt; Rücksetzen nur über Hauptschalter aus/ein (UVLO oder SHDN)", 0)

D("C28", g, "Rückkehr der Meldung FLT nach Unterspannung", "U3/U4", "µs", 500, 617, 700, "Q3", NT.rstrip(" :"), 0, grenze="Abtastung der Firmware 10 ms")
D("C29", g, "Rückstrom bis Meldung an FLT", "U3/U4", "µs", 500, 617, 800, "Q3", NT + "Fehlmeldung „PC-Sicherung“ bei kurzen Businbrüchen (S06-01)", 0, grenze="Abtastung der Firmware 10 ms")
D("C30", g, "Laufzeit der Schnellabschaltung zwischen I(FASTRIP) und I(SCP) (darüber typisch 1 µs)", "U3/U4", "µs", 2.2, 3.2, 4.5, "Q3", NT.rstrip(" :"), 1, grenze="Motion-Kurzschluss B05")

# =================================================================================================================
# D  Chopper
# =================================================================================================================
g = "D Bremschopper"
VREF = Frei(lambda T: (2.5 * (1 - 0.0005 - 3e-6 * np.abs(T - 25) - 92e-6), 2.5 + 0 * T, 2.5 * (1 + 0.0005 + 3e-6 * np.abs(T - 25) + 92e-6)))
VIO = IC(-3.5e-3, 0.0, 3.5e-3, voll=(-5.5e-3, 0.0, 5.5e-3))
IB = IC(0.0, 3.5e-9, 25e-9, voll=(0.0, 3.5e-9, 50e-9))
V10 = lambda: IC(9.97 * 0.99, 9.97, 9.97 * 1.01, voll=(9.97 * 0.975, 9.97, 9.97 * 1.025))
pc = dict(vr=VREF, vo=VIO, ib=IB, r1=TN(160e3), r2=TN(1.40e3), r3=TN(10e3), h1=TN(1e6), h2=TN(1e6), h3=TN(690e3))
def f_ein(vr, vo, ib, r1, r2, r3, h1, h2, h3):
    ra, rh, v = r1 + r2, h1 + h2 + h3, vr + vo
    return v * (1 + ra / r3 + ra / rh) - ib * ra
def f_aus(vr, vo, ib, r1, r2, r3, h1, h2, h3, vg):
    ra, rh = r1 + r2, h1 + h2 + h3
    return f_ein(vr, vo, ib, r1, r2, r3, h1, h2, h3) - vg * ra / rh
G("D01", g, "Chopper EIN", "MOTION_BUS_P", "V", f_ein, pc, "Q5 Q6 Q21", "Referenz einschließlich 92 ppm Hysterese und Drift", 3, "42,0 V Akku voll")
G("D02", g, "Chopper AUS", "MOTION_BUS_P", "V", f_aus, dict(vg=V10(), **pc), "Q5 Q6 Q8 Q21", "", 3, "42,0 V Akku voll")
G("D03", g, "Chopper Hysterese", "MOTION_BUS_P", "V", lambda vg, r1, r2, h1, h2, h3: vg * (r1 + r2) / (h1 + h2 + h3),
  dict(vg=V10(), r1=TN(160e3), r2=TN(1.4e3), h1=TN(1e6), h2=TN(1e6), h3=TN(690e3)), "Q8 Q21", "", 3)
G("D04", g, "Überspannung Motion-Bus: Abschaltung über U32B, U34, Latch U27", "MOTION_BUS_P", "V",
  lambda vr, vo, ib, r8, r9: (vr + vo) * (1 + r8 / r9) - ib * r8, dict(vr=VREF, vo=VIO, ib=IB, r8=TN(174e3), r9=TN(10e3)), "Q5 Q6 Q21",
  "keine Hysterese; der Auftrag nennt U35, in der Netzliste ist es U34", 3, "TVS D60 ab 47,8 V")
G("D05", g, "Laufzeit Überspannung bis PD aus", "U32–U2", "µs", lambda a, b, c, d: a + b + c + d,
  dict(a=Frei(lambda T: (0.0 + 0 * T, 0.95 + 0 * T, 1.1 + 0 * T)), b=Frei(lambda T: (0.3 + 0 * T, 1.0 + 0 * T, 2.0 + 0 * T)), c=Frei(lambda T: (2.0 + 0 * T, 8.0 + 0 * T, 30.0 + 0 * T)),
       d=Frei(lambda T: (0.2 + 0 * T, 1.0 + 0 * T, 2.0 + 0 * T))), "Q6 Q32 A", "Filter 0,95 µs, LM339B, Optokoppler U34 (Einschaltzeit angenommen), Logik und INP", 1)
G("D06", g, "Laufzeit Chopper EIN/AUS", "U32–Q40", "µs", lambda a, b, c: a + b + c,
  dict(a=Frei(lambda T: (0.0 + 0 * T, 0.94 + 0 * T, 1.1 + 0 * T)), b=Frei(lambda T: (0.3 + 0 * T, 1.0 + 0 * T, 2.0 + 0 * T)), c=Frei(lambda T: (0.1 + 0 * T, 0.4 + 0 * T, 1.0 + 0 * T))), "Q6 Q9 A", "", 1)
VIT = IC(0.405 * 0.98, 0.405, 0.405 * 1.02)
pq = dict(v=VIT, a=TN(117e3), b=TN(24.9e3), i=IC(-25e-9, 0.0, 25e-9))
G("D07", g, "Referenzfreigabe U36: Abfall (fallend)", "CHOP_REF2V5", "V", lambda v, a, b, i: v * (1 + a / b) + i * a, pq, "Q7 Q21", "", 3, "Referenz 2,5 V")
G("D08", g, "Referenzfreigabe U36: Freigabe (steigend)", "CHOP_REF2V5", "V", lambda v, a, b, i, h: v * (1 + h) * (1 + a / b) + i * a,
  dict(h=IC(0.0, 0.015, 0.03), **pq), "Q7 Q21", "", 3, "Referenz 2,5 V")
D("D20", g, "Referenzfreigabe U36: Versorgung, ab der der Ausgang zugesichert gilt", "CHOP_REF2V5", "V", None, None, 0.8, "Q7",
  NT + "darunter ist der Ausgang nicht definiert; beim Hochlauf der Referenz ist ein Fehlimpuls auf CHOP_FAULT_N möglich (bekannt: U03-01)", 1, grenze="Q44 leitet ab 0,51…0,62 V an der Referenz (U03-01)")
D("D09", g, "Freigabeverzug U36 (CT offen)", "CHOP_QUALIFY_N", "ms", 12, 20, 28, "Q7", "in dieser Zeit ist der Chopper gesperrt", 0, grenze="chop_ready_wait_ms 300")
G("D10", g, "Hilfsspannung CHOP_10V", "CHOP_10V", "V", lambda v, a, b, i: v * (1 + a / b) - i * a,
  dict(v=IC(1.161, 1.173, 1.185, voll=(1.173 * 0.975, 1.173, 1.173 * 1.025)), a=TN(75e3), b=TN(10e3), i=IC(-0.1e-6, 0.01e-6, 0.1e-6)), "Q8 Q21", "", 2)
# Bankfühler J14 mit Klemmdiode D416
VIS = (3.354016e-3, 2.569850e-4, 2.620131e-6, 6.383091e-8)            # Q19, 1/T = A + B ln x + C ln² x + D ln³ x, x = R/R25
def t_vis(x): l = ln(x); return 1 / (VIS[0] + VIS[1] * l + VIS[2] * l ** 2 + VIS[3] * l ** 3) - 273.15
def leck(T, f):                                                    # Summenstrom D416 in CHOP_NTC_CMP hinein (µA -> A)
    T = np.asarray(T, float); oben = 0.7e-6 * 50 ** ((T - 25) / 60); unten = 0.17e-6 * 82 ** ((T - 25) / 60)
    return f * (oben - unten)
def r_ntc_schwelle(vr, vo, a, b, ib, il, r11, r21):
    """Fühlerwiderstand, bei dem V(CHOP_NTC_CMP) die Schwelle V = vr·b/(a+b) + vo erreicht (NaN: nie)."""
    vt = vr * b / (a + b) + vo; i = il + 2 * ib            # zwei Komparatoreingänge
    # Quelle vr über r11, Fühler R nach Masse, i über r21 in den Knoten: vt = i·r21 + (vr/r11 + i)·r11·R/(r11+R)
    z = vt - i * r21; q = (vr / r11 + i) * r11
    R0 = np.where(z > 0, z * r11 / np.maximum(q - z, 1e-12), np.nan)
    return R0
IL = Frei(lambda T: (leck(T, 0.5), leck(T, 1.0), leck(T, 1.25)))
pn = dict(vr=VREF, vo=VIO, a=TN(90.9e3), b=TN(10e3), ib=IB, il=IL, r11=TN(10e3), r21=RC(10e3))
G("D11", g, "Bankfühler J14: Widerstand am Abschaltpunkt", "CHOP_NTC", "Ohm", lambda **k: np.where(np.isnan(r_ntc_schwelle(**k)), 0.0, r_ntc_schwelle(**k)),
  pn, "Q5 Q6 Q25 A", "Temperatur = Platinentemperatur an D416; 0 Ohm heißt: selbst ein kurzgeschlossener Fühler löst nicht aus. "
  "Leckstrom typisch nach Bild 2 (10 V: 0,7 µA bei 25 °C, 35 µA bei 85 °C), abzüglich untere Diode; ×0,5…1,25 angenommen", 0)
G("D12", g, "Bankfühler J14: Abschalttemperatur ohne Leckstrom D416", "Widerstandsbank", "°C",
  lambda vr, vo, a, b, ib, r11, r21, r25, db: t_vis(np.maximum(r_ntc_schwelle(vr, vo, a, b, ib, 0.0, r11, r21) / r25, 1e-6) ** (1 / db)),
  dict(vr=VREF, vo=VIO, a=TN(90.9e3), b=TN(10e3), ib=IB, r11=TN(10e3), r21=RC(10e3), r25=IC(9800, 10000, 10200), db=IC(0.9925, 1.0, 1.0075)),
  "Q5 Q6 Q19", "Fühler NTCLE100E3103GB0 (2 %, B ±0,75 %)", 1, "Drähte und Stecker; RH100 selbst bis 250 °C")
G("D13", g, "Bankfühler J14: Abschalttemperatur mit Leckstrom D416", "Widerstandsbank", "°C",
  lambda vr, vo, a, b, ib, il, r11, r21, r25, db: np.where(np.isnan(r_ntc_schwelle(vr, vo, a, b, ib, il, r11, r21)), 999.0,
      np.minimum(t_vis(np.maximum(np.nan_to_num(r_ntc_schwelle(vr, vo, a, b, ib, il, r11, r21), nan=1.0) / r25, 1e-4) ** (1 / db)), 998.0)),
  dict(r25=IC(9800, 10000, 10200), db=IC(0.9925, 1.0, 1.0075), **pn), "Q5 Q6 Q19 Q25 A", "999 = löst nie aus", 1)
G("D14", g, "Bankfühler J14: Erkennung offener Fühler, Widerstand", "CHOP_NTC", "kOhm",
  lambda vr, vo, a, b, r11: (lambda vt: vt * r11 / np.maximum(vr - vt, 1e-9) / 1e3)(vr * b / (a + b) + vo),
  dict(vr=VREF, vo=VIO, a=TN(1e3), b=TN(100e3), r11=TN(10e3)), "Q5 Q6", "Abstand zur Referenz nur 24,8 mV; ohne Fühler zieht R311 auf 2,5 V", 0)
G("D15", g, "Abstand der Offen-Erkennung: V(CHOP_NTC offen) – Schwelle", "CHOP_NTC_CMP", "mV",
  lambda vr, vo, a, b, ib, il, r11, r21: (vr + (2 * ib + il) * (r11 + r21) - vr * b / (a + b) - vo) * 1e3,
  dict(vr=VREF, vo=VIO, a=TN(1e3), b=TN(100e3), ib=IB, il=Frei(lambda T: (0.0 * T, leck(T, 0.5), leck(T, 1.25))), r11=TN(10e3), r21=RC(10e3)), "Q5 Q6", "muss > 0 sein", 1)
G("D16", g, "Strom in der Bank bei 43 V (4,1 Ohm)", "J12", "A", lambda v, r: v / r, dict(v=Fest(43.0), r=Frei(lambda T: (4.1 * 0.95 + 0 * T, 4.1 + 0 * T, 4.1 * 1.05 + 0 * T))), "A",
  "Toleranz der noch nicht gewählten Widerstände ±5 % angenommen", 1, "Bremsfall höchstens 8,6 A; J12 12 A")
D("D17", g, "Treiber U33: Einschaltschwelle VDD", "CHOP_10V", "V", 3.91, 4.20, 4.5, "Q9", "Ausschaltschwelle 3,45/3,9/4,35 V", 2, voll=(3.70, 4.20, 4.65))
G("D18", g, "Zeit vom Öffnen des Motion-Gates bis Chopper bereit", "CHOP_READY_N", "ms", lambda a, b, c: a + b + c,
  dict(a=Frei(lambda T: (5.0 + 0 * T, 12.0 + 0 * T, 30.0 + 0 * T)), b=IC(12, 20, 28), c=Frei(lambda T: (0.2 + 0 * T, 1.0 + 0 * T, 3.0 + 0 * T))), "Q5 Q7 Q8 A",
  "Rampe bis rund 12 V, Referenz 0,2 ms je µF an 2,2 µF, U36", 0, "chop_ready_wait_ms 300")

D("D19", g, "Spannung an den Armklemmen über dem Messpunkt des Choppers bei 11,2 A Bankstrom", "MOTION_BUS_P", "mV", 136, 136, 171, "Q36",
  NT + "wirksame Hysterese an den Klemmen rund 0,46 V statt 0,60 V; Höchstwert bei warmem Kupfer (×1,26)", 0)

# =================================================================================================================
# E  Versorgungen, Reset, Watchdog
# =================================================================================================================
g = "E Versorgung, Reset, Watchdog"
G("E01", g, "Always-on 3,3 V", "AON_3V3", "V", lambda v, a, b, i: v * (1 + a / b) + i * a,
  dict(v=IC(1.200, 1.220, 1.240, voll=(1.180, 1.220, 1.260)), a=RC(174e3), b=RC(100e3), i=IC(0.0, 4e-9, 10e-9)), "Q10 Q21", "Lastregelung < 10 mV bei µA-Last", 3)
D("E02", g, "Always-on-Reset U17 fallend (Hysterese 29 mV typ.)", "AON_3V3", "V", 2.857, 2.93, 2.974, "Q13", "Grenzen −40…85 °C", 3)
D("E03", g, "Always-on-Reset U17: Verzögerung", "AON_RESET_N", "ms", 120, 200, 350, "Q13", "", 0)
G("E04", g, "5-V-Versorgung (DDR-30L-5)", "V5V", "V", lambda t, d: 5.0 * t * d,
  dict(t=IC(0.98, 1.0, 1.02), d=Frei(lambda T: (1 - 3e-4 * np.abs(T - 25), 1 + 0 * T, 1 + 3e-4 * np.abs(T - 25)))), "Q28", "±2 % einschließlich Einstellung und Last, ±0,03 %/K; "
  "ohne Spannungsfall auf dem Rückkabel", 3, "TLV1117LV Betrieb 5,5 V, Grenzwert 6,0 V")
D("E05", g, "5-V-Wandler: eigene Überspannungsabschaltung", "V5V", "V", 5.75, 6.76, 7.0, "Q28", "typischer Wert = Messwert im Prüfbericht des Herstellers", 2, grenze="Bauteile an V5V: 6,0 V (U12), 7 V (U13, U14)")
D("E06", g, "5-V-Wandler: Unterspannung am Eingang", "LOGIC_BUCK_IN_P", "V", 17.0, 17.5, 18.0, "Q28", "aus ≤ 17 V, ein ≥ 18 V", 1)
D("E23", g, "5-V-Wandler: Konstantstrom am Ausgang (110 bis 150 % von 6 A)", "V5V", "A", 6.6, 7.65, 9.0, "Q28", NT + "typischer Wert = Messwert im Prüfbericht des Herstellers (127,5 %)", 2,
  grenze="J11/J18 und Leitungen am 5-V-Netz; keine eigene Sicherung (B12X-02)")
G("E07", g, "3,3-V-Versorgung", "V3V3", "V", lambda t, l, d: 3.3 * t * d - l,
  dict(t=IC(0.985, 1.0, 1.015), l=Frei(lambda T: (0.0 * T, 0.002 + 0 * T, 0.040 + 0 * T)), d=Frei(lambda T: (1 - 0.5e-4 * np.abs(T - 25), 1 + 0 * T, 1 + 0.5e-4 * np.abs(T - 25)))), "Q15 A",
  "±1,5 % gilt bei 25 °C; Drift ±0,3 % bei 85 °C aus Bild 6-6 angenommen; Last- und Leitungsregelung bis 40 mV", 3)
D("E08", g, "3,3-V-Überwachung U26 fallend (Hysterese 31 mV typ.)", "V3V3", "V", 3.003, 3.08, 3.126, "Q13", "löst Reset aus und setzt nach dem Start den Haupt-Fehlerspeicher", 3)
G("E09", g, "Reserve V3V3 über der Freigabeschwelle U26", "V3V3", "mV", lambda t, l, d, v, h: (3.3 * t * d - l - v - h) * 1e3,
  dict(t=IC(0.985, 1.0, 1.015), l=Frei(lambda T: (0.0 * T, 0.002 + 0 * T, 0.040 + 0 * T)), d=Frei(lambda T: (1 - 0.5e-4 * np.abs(T - 25), 1 + 0 * T, 1 + 0.5e-4 * np.abs(T - 25))),
       v=IC(3.003, 3.08, 3.126), h=Frei(lambda T: (0.0 * T, 0.031 + 0 * T, 0.050 + 0 * T))), "Q13 Q15 A", "Hysterese max 50 mV angenommen (nur typisch 31 mV genannt)", 0)
D("E10", g, "3,3-V-Überwachung U26: Verzögerung", "SW_RESET_N", "ms", 120, 200, 350, "Q13", "", 0)
D("E11", g, "Laufzeit U17/U26 bei Spannungsabfall", "SW_RESET_N", "µs", None, 20, None, "Q13", "nur typisch", 0)
D("E12", g, "Watchdog U51: Zeit ohne WDI-Flanke", "ESP_WDO_N", "ms", 1360, 1600, 1840, "Q14", "CWD offen, SET1 = 1", 0)
D("E13", g, "Watchdog U51: Dauer WDO low", "ESP_WDO_N", "ms", 170, 200, 230, "Q14", "löscht das Freigabe-Latch U27", 0)
D("E14", g, "Strombegrenzung Hall-Versorgung U401", "HALL_SUPPLY", "mA", 40, 65, 80, "Q31", "", 0)
D("E15", g, "CAN: Zeitgrenze dominanter Pegel", "U13", "ms", 1.2, 2.5, 3.8, "Q31", "typischer Wert = Mitte (nicht genannt)", 1)
D("E16", g, "CAN: Unterspannung VIO", "V3V3", "V", 1.3, 2.0, 2.75, "Q31", "typischer Wert = Mitte (nicht genannt)", 2)

G("E17", g, "Taster-Baustein U16: Versorgung, ab der er arbeitet (steigend)", "AON_3V3", "V", lambda v, h: v + h,
  dict(v=IC(2.2, 2.3, 2.5), h=IC(0.05, 0.4, 0.7)), "Q11", NT + "beide Höchstwerte zusammen 3,2 V, E01 liegt im ungünstigsten Fall darunter (bekannt: S04-02, S01-03)", 2,
  "AON_3V3 mindestens 3,17…3,25 V (E01)")
D("E18", g, "ESP32-S3: eigene Unterspannungserkennung (Brownout)", "V3V3", "V", None, 2.44, None, "A",
  NT + "Voreinstellung von ESP-IDF, übernommen aus T03; Grenzen nennt das Datenblatt nicht; U26 löst vorher aus (E08)", 2)

D("E21", g, "Rücksetzbausteine U17 und U26: Versorgung, ab der der Ausgang zugesichert gilt", "AON_3V3/V3V3", "V", None, None, 0.6, "Q13",
  NT + "bei 1 µA am Ausgang", 1, grenze="LVC-Bausteine arbeiten ab 1,65 V")
D("E22", g, "Watchdog U51: Versorgung, ab der der Ausgang zugesichert gilt", "V3V3", "V", None, None, 0.8, "Q14", NT + "bis zur Mindestversorgung bleibt WDO low", 1, grenze="LVC-Bausteine arbeiten ab 1,65 V")

V33 = lambda: dict(t=IC(0.985, 1.0, 1.015), l=Frei(lambda T: (0.0 * T, 0.002 + 0 * T, 0.040 + 0 * T)), d=Frei(lambda T: (1 - 0.5e-4 * np.abs(T - 25), 1 + 0 * T, 1 + 0.5e-4 * np.abs(T - 25))))
G("E19", g, "ESP32-Eingänge: sicher high ab 0,75·V3V3", "IO35–IO42, IO47", "V", lambda t, l, d: 0.75 * (3.3 * t * d - l), V33(), "Q15 Q17",
  NT + "sicher low unter 0,25·V3V3 (0,80…0,84 V)", 2, "kleinster Pegel an IO35 (E20)")
G("E20", g, "Pegel der Hauptfehlerleitung an IO35 ohne Fehler (R215, R259, R410)", "MAIN_FAULT_ESP_N", "V",
  lambda va, a, b, c, i53, i1, ie: va * b / (a + b) - (i53 + i1) * a * b / (a + b) - ie * (c + a * b / (a + b)),
  dict(va=VAON, a=RC(47e3), b=RC(330e3), c=RC(330e3), i53=IC(0.0, 0.1e-6, 5e-6), i1=IC(-0.1e-6, 0.0, 0.4e-6), ie=IC(0.0, 5e-9, 50e-9)), "Q1 Q10 Q17 Q26 A",
  NT + "typische Leckströme angenommen; kleinste Reserve gegen E19 mit Temperaturgang der Teiler rund 0 mV, ohne den Höchstwert von U53 0,2 V (bekannt: B12-09, U03)", 2, "ESP32-Eingang sicher high ab E19")

# =================================================================================================================
# F  Taster, Startfenster, Masken
# =================================================================================================================
g = "F Taster und Start"
# Zeit je Kapazität in ms/nF: typisch Formel S. 9 (156 pF/ms, 1 ms Sockel), Grenzen aus der Tabelle S. 3 (9…13,5 ms bei 1,5 nF, abzüglich 1 ms)
KONT = IC((9 - 1) / 1.5, 1 / 0.156, (13.5 - 1) / 1.5)
f_ont = lambda t0, c, k: t0 + 1.0 + c * 1e9 * k
G("F01", g, "Entprellung Einschalten (tDB,ON + tONT mit C203 22 nF)", "J20", "ms", f_ont, dict(t0=IC(26, 32, 41), c=C0G(22e-9), k=KONT), "Q11 Q24",
  "Korrigiert nach dem Abgleich mit T09 und S05 (Höchstwert vorher 216 ms): garantierter Punkt 13,5 ms bei 1,5 nF liegt 27 % über der Formel", 0)
D("F02", g, "Kurzer Druck: Meldung INT an die Firmware", "BUTTON_INT_N", "ms", 26, 32, 41, "Q11", "", 0)
G("F03", g, "Langer Druck: Abschalten ohne Firmware (tPD,MIN + tPDT mit C204 1 µF)", "J20", "s", lambda t0, c, k: f_ont(t0, c, k) / 1e3,
  dict(t0=IC(52, 64, 82), c=X7R(1e-6, bias=(0.97, 1.0, 1.0)), k=KONT), "Q11 Q24",
  "Korrigiert wie F01 (vorher 4,43…8,36 s bei 25 °C); +15 % der X7R-Klasse bei Temperatur ist die äußerste Grenze; ein Druck, der vor Ablauf von F04 beginnt, zählt nicht (bekannt: T09-01)", 2, "arms_park_max_ms 10 s")
D("F04", g, "KILL-Ausblendung nach dem Einschalten", "WAKE_KILL", "ms", 400, 512, 650, "Q11", "", 0)
D("F05", g, "Sperrzeit bis zum nächsten Einschalten", "U16", "ms", 200, 256, 325, "Q11", "", 0)
G("F06", g, "Startfenster U21 (2^21 · R208/50 kOhm · 1 µs)", "STARTUP_GRANT", "s", lambda r, a: 2097152 * r / 50e3 * 1e-6 * a,
  dict(r=RC(120e3), a=IC(0.977, 1.0, 1.023, voll=(0.970, 1.0, 1.030))), "Q12 Q21", "DIV 0,470·V+ = Code 7 (Fenster 0,454…0,484)", 3)
VTP33, VTM33 = IC(1.62, 1.85, 2.08), IC(1.01, 1.18, 1.35)            # SN74LVC1G17 bei 3,3 V, zwischen 3 V und 4,5 V linear
G("F07", g, "Startmaske des Haupt-Fehlerspeichers (R262·C254)", "MAIN_CAPTURE_DELAYED", "ms",
  lambda r, c, v, va: -r * c * 1e3 * ln(1 - (v * va / 3.3) / va), dict(r=RC(4.7e3), c=X7R(1e-6), v=VTP33, va=VAON), "Q24 Q26",
  "Schwelle folgt der Versorgung; typische Schwelle = Mitte", 2)
G("F08", g, "Startkette: Freigabe (WAKE_RAW_EN) bis ESP_MAIN_HOLD", "ESP_MAIN_HOLD", "s", lambda a, b, c, d, e: (a + b + c + d + e) / 1e3,
  dict(a=Frei(lambda T: (4.0 + 0 * T, 9.5 + 0 * T, 25.0 + 0 * T)), b=Frei(lambda T: (13.0 + 0 * T, 18.0 + 0 * T, 24.0 + 0 * T)),
       c=Frei(lambda T: (60.0 + 0 * T, 205.0 + 0 * T, 500.0 + 0 * T)), d=IC(120, 200, 350), e=Frei(lambda T: (250.0 + 0 * T, 500.0 + 0 * T, 1500.0 + 0 * T))), "Q1 Q3 Q13 Q28 A",
  "U1 (A25+A26), eFuse (C16+C17), Wandler 120 + 85 ms (Grenzen angenommen), U26, Start des ESP32 0,25/0,5/1,5 s angenommen", 2, "Startfenster 4,80 s")
D("F09", g, "Schaltschwelle Taster U20 (steigend) bei 3,3 V", "PB_RAW_N", "V", 1.63, 1.84, 2.04, "Q26", "typischer Wert = Mitte; fallend 0,95…1,27 V", 2)

D("F10", g, "KILL-Schwelle von U16 (fallend, Hysterese 10/30/50 mV)", "WAKE_KILL", "V", 0.57, 0.60, 0.63, "Q11", NT + "Pegel mit HOLD oder Startfenster 2,9…3,2 V, sonst 0 V", 2, grenze="Pegel WAKE_KILL 2,9…3,2 V")

# =================================================================================================================
# H  Not-Halt-Kette
# =================================================================================================================
g = "G Not-Halt-Kette"
VDD33 = IC(3.21, 3.3, 3.35)
pj = dict(v=VDD33, a=RC(220.0), b=RC(220.0), d=RC(1500.0))
G("G01", g, "Pegel MOTION_PERMIT_RAW bei geschlossener Schleife", "MOTION_PERMIT_RAW", "V", lambda v, a, b, d: v * d / (a + b + d), pj, "Q21 Q15", "", 2, "VT+ ≤ 2,08 V bei 3,3 V")
D("G02", g, "Schaltschwelle U61 steigend bei 3,3 V", "MOTION_PERMIT_RAW", "V", 1.62, 1.85, 2.08, "Q26", "typischer Wert = Mitte", 2)
D("G03", g, "Schaltschwelle U61 fallend bei 3,3 V", "MOTION_PERMIT_RAW", "V", 1.01, 1.18, 1.35, "Q26", "typischer Wert = Mitte", 2)
G("G04", g, "Größter Schleifenwiderstand, bei dem U61 noch einschaltet", "J22", "Ohm", lambda a, b, d, vt: d * (3.3 / vt - 1) - a - b,
  dict(a=RC(220.0), b=RC(220.0), d=RC(1500.0), vt=VTP33), "Q21 Q26", "Schwelle und Pegel folgen beide V3V3", 0)
G("G05", g, "Schleifenstrom", "J22", "mA", lambda v, a, b, d: v / (a + b + d) * 1e3, pj, "Q21", "Kontaktstrom des Not-Halt-Tasters", 2)
G("G06", g, "Öffnen der Schleife bis U61 abfällt (R238·C243)", "MOTION_PERMIT", "µs",
  lambda v, a, b, d, c, vt: d * c * 1e6 * ln((v * d / (a + b + d)) / (vt * v / 3.3)), dict(c=X7R(100e-9), vt=VTM33, **pj), "Q21 Q24 Q26", "", 0)
G("G07", g, "Öffnen der Schleife bis Gate aus (gesamt)", "MOTION_GATE_DRIVE", "µs",
  lambda v, a, b, d, c, vt, t: d * c * 1e6 * ln((v * d / (a + b + d)) / (vt * v / 3.3)) + t,
  dict(c=X7R(100e-9), vt=VTM33, t=Frei(lambda T: (0.3 + 0 * T, 1.5 + 0 * T, 3.0 + 0 * T)), **pj), "Q2 Q21 Q24 Q26 A", "Logik wenige ns, INP → PD ≤ 1 µs, Gate-Entladung", 0)


# =================================================================================================================
# J  Klemmspannungen und Grenzen kleiner Regler (für die Staffelung)
# =================================================================================================================
g = "J Klemmen und Grenzen"
TKZ = lambda T: 1 + 1e-3 * (np.asarray(T, float) - 25)               # +0,1 %/K
D("J01", g, "D1 (Akkuseite), D2 (Systembus) PTVS1-043C-H: Durchbruch bei 10 mA", "BATT_FUSED_P/SYS_BUS_P", "V", 48.0, 50.5, 53.0, "Q32",
  "Werte 25 °C; +0,1 %/K (85 °C: +6 %); Klemmspannung typisch 56 V bei Nennstoßstrom; typischer Wert = Mitte", 1, grenze="U1 70 V, U3/U4 67 V (60 V Betrieb)")
G("J02", g, "D1/D2 Durchbruch mit Temperaturgang", "BATT_FUSED_P/SYS_BUS_P", "V", lambda x: x, dict(x=IC(48.0, 50.5, 53.0, abh=TKZ)), "Q32", "", 1, "U1 70 V, U3/U4 67 V (60 V Betrieb)")
G("J03", g, "D60 (Motion-Bus), D61 (Drain Q40) SMCJ43A: Durchbruch bei 1 mA", "MOTION_BUS_P/CHOP_DRAIN", "V", lambda x: x, dict(x=IC(47.8, 50.3, 52.8, abh=TKZ)), "Q32",
  "Klemmspannung höchstens 69,4 V bei 21,7 A", 1, "Bauteile am Motion-Bus 100 V")
G("J04", g, "D415 Gate-Klemmung Motion", "MOTION_GATE_DRIVE–MOTION_COMMON", "V", lambda x: x, dict(x=IC(13.8, 14.7, 15.6, abh=lambda T: 1 + 8e-4 * (np.asarray(T, float) - 25))), "Q32 A",
  "V(BST–SRC) höchstens 13,0 V, also knapp darunter; Temperaturgang +0,08 %/K angenommen", 1, "Q7–Q10 ±20 V, U2 16 V")
D("J05", g, "Strombegrenzung Always-on-Regler U15", "AON_3V3", "mA", 25, 70, None, "Q10", "Maximum nicht genannt", 0)
D("J06", g, "Strombegrenzung Chopper-Regler U30", "CHOP_10V", "mA", 51, 128, 200, "Q8", "", 0)
D("J07", g, "Strombegrenzung 3,3-V-Regler U12", "V3V3", "A", 1.1, None, None, "Q15", "nur Minimum genannt; thermische Abschaltung typisch 165 °C", 1)
D("J08", g, "Schaltschwelle INP an U2 (steigend ≤ 2,0 V, fallend ≥ 0,8 V)", "MOTION_GATE_EN", "V", 0.8, 1.4, 2.0, "Q2", "Pegel aus U54: 0 V / 3,2…3,35 V", 1)

if __name__ == "__main__":
    import U07_mess                                                 # Gruppen H (Messung) und I (Firmware); benutzt G, D, ZEILEN
    U07_mess.lauf(sys.modules[__name__])
    # ---- Ausgabe -------------------------------------------------------------------------------------------------
    sp = ["kennung", "gruppe", "groesse", "messort", "einheit", "temperatur", "min", "typ", "max", "mc_01", "mc_50", "mc_999",
          "gl_01", "gl_999", "art", "grenze", "quelle", "bemerkung", "rechenweg"]
    from U07_formeln import W as WEG, GR
    LEER = dict(bemerkung="ohne Besonderheit")
    for z in ZEILEN: z["rechenweg"] = WEG[z["kennung"]]; z["grenze"] = z["grenze"] or GR[z["kennung"]]
    def fmt(x, st):
        if x is None: return "nicht möglich"
        if isinstance(x, str): return x
        t = f"{x:.{st}f}"
        return t[1:] if t[0] == "-" and float(t) == 0 else t
    with open(os.path.join(HIER, "U07_schwellen.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";"); w.writerow(sp)
        for z in ZEILEN:
            w.writerow([fmt(z[s], z["stellen"]) if s in ("min", "typ", "max", "mc_01", "mc_50", "mc_999", "gl_01", "gl_999") else (z.get(s) or LEER[s]) for s in sp])
    json.dump(dict(quellen=QUELLEN, zeilen=ZEILEN), open(os.path.join(HIER, "U07_schwellen_roh.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # nur die Größen, die U07_staffelung.py paarweise vergleicht (alle zusammen wären über 300 MB)
    paare = set("A01 A02 A05 A06 A07 A09 A12 A13 A14 A16 A17 A30 A34 B01 B02 B04 B05 B06 B10 B14 B15 B16 B30 C11 D01 D02 D04 D12 D13 E01 E17 F01 F03 F06 F08 "
                "I01 I03 I05 I07 I08 I09 I10 I11 I12 I14 I15 I16 I19 I20 I22 J03".split())
    np.savez_compressed(os.path.join(HIER, "U07_ziehungen.npz"), **{f"{k[0]}|{k[1]}|{a}": v[i].astype(np.float32) for k, v in ZIEH.items() if k[0] in paare for i, a in enumerate("NG")})
    with open(os.path.join(HIER, "U07_schwellen.txt"), "w", encoding="utf-8") as fh:
        for z in ZEILEN:
            s = z["stellen"]
            fh.write(f"{z['kennung']:4} {z['temperatur']:8} {fmt(z['min'], s):>13} {fmt(z['typ'], s):>13} {fmt(z['max'], s):>13} | "
                     f"{fmt(z['mc_01'], s):>13} {fmt(z['mc_999'], s):>13} | {fmt(z['gl_01'], s):>13} {fmt(z['gl_999'], s):>13} {z['einheit']:6} {z['groesse']}\n")
    print(len(ZEILEN), "Zeilen,", len({z['kennung'] for z in ZEILEN}), "Größen")
