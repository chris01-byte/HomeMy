#!/usr/bin/env python3
"""Grobe Bauteilkosten je bestückter PMU aus der Stückliste.

Preise sind SCHÄTZWERTE in US-Dollar für Kleinmengen (etwa 10–50 Stück) bei Katalogdistributoren,
Stand Dezember 2026. Mit Quelle „Suche" markierte Preise stammen aus Suchergebnissen vom 2026-12-06,
alle anderen aus Erfahrungswerten. Genauigkeit etwa ±30 %. Kein Angebot.
Aufruf: python3 bauteilkosten.py  (schreibt ../daten/bauteilkosten_schaetzung.csv)
"""
import csv, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
BOM = os.path.join(HERE, "..", "..", "..", "rev-a2-layout-280x260", "manufacturing", "REV_A_BOM.csv")
OUT = os.path.join(HERE, "..", "daten", "bauteilkosten_schaetzung.csv")

# (Preis in $, Gruppe, Quelle) je Teilenummer
EINZEL = {
    "PSMN1R0-100ASFJ": (8.5, "Leistungshalbleiter", "Suche"),
    "IPT015N10N5ATMA1": (5.5, "Leistungshalbleiter", "Erfahrung"),
    "PTVS1-043C-H": (4.5, "Schutz", "Suche"),
    "SMCJ43A": (0.5, "Schutz", "Erfahrung"),
    "7461103": (6.0, "Klemmen und Stecker", "Suche"),
    "1776508": (1.5, "Klemmen und Stecker", "Erfahrung"),
    "1776511": (2.0, "Klemmen und Stecker", "Erfahrung"),
    "BM04B-GHS-TBT(LF)(SN)": (0.7, "Klemmen und Stecker", "Erfahrung"),
    "MKS4C053306D00KSSD": (9.0, "Kondensatoren groß", "Suche"),
    "EKYC101ELL471MK35S": (2.0, "Kondensatoren groß", "Erfahrung"),
    "EEU-FR1A102": (0.7, "Kondensatoren groß", "Erfahrung"),
    "CSS4J-4026R-L500F": (1.5, "Shunts", "Suche"),
    "ESP32-S3-WROOM-1-N8": (3.5, "ICs", "Erfahrung"),
    "LM74930QRGERQ1": (4.0, "ICs", "Erfahrung"),
    "TPS48110AQDGXRQ1": (3.5, "ICs", "Erfahrung"),
    "TPS26631RGER": (4.0, "ICs", "Erfahrung"),
    "INA228AIDGSR": (6.0, "ICs", "Erfahrung"),
    "LT3014BIS5#TRPBF": (4.5, "ICs", "Erfahrung"),
    "LTC2954ITS8-1#TRPBF": (5.5, "ICs", "Erfahrung"),
    "LTC6993IS6-1#TRPBF": (4.0, "ICs", "Erfahrung"),
    "REF5025IDR": (4.5, "ICs", "Erfahrung"),
    "TPS7A4001DGNR": (3.5, "ICs", "Erfahrung"),
    "TCAN1042HGVDRQ1": (2.2, "ICs", "Erfahrung"),
    "TMUX1511PWR": (1.2, "ICs", "Erfahrung"),
    "TPS3431SDRBR": (2.2, "ICs", "Erfahrung"),
    "TPS3808G01DBVR": (1.6, "ICs", "Erfahrung"),
    "TPS3839G33DBZR": (0.8, "ICs", "Erfahrung"),
    "LM339BIPWR": (0.4, "ICs", "Erfahrung"),
    "UCC27511DBVR": (1.1, "ICs", "Erfahrung"),
    "VOS618A-3T": (0.7, "ICs", "Erfahrung"),
    "TLV3011BIDBVR": (1.3, "ICs", "Erfahrung"),
    "TLV1117LV33DCYR": (0.5, "ICs", "Erfahrung"),
    "ESD2CAN24DBZRQ1": (0.6, "Schutz", "Erfahrung"),
    "SN74AHCT1G125DBVR": (0.3, "ICs", "Erfahrung"),
    "MBR10100-M3/4W": (0.8, "Schutz", "Erfahrung"),
    "RC2010FK-074K99L": (0.2, "Widerstände 1 %", "Erfahrung"),
    "NCP18XH103F03RB": (0.2, "Kleinteile", "Erfahrung"),
}
REGELN = [  # (Muster auf Teilenummer, Preis, Gruppe)
    (r"^SN74LVC", 0.3, "ICs"),
    (r"^TSW-", 0.6, "Klemmen und Stecker"),
    (r"^RT0805BRD", 0.45, "Widerstände 0,1 %"),
    (r"^TNPW", 0.7, "Widerstände 0,1 %"),
    (r"^RC\d{4}", 0.02, "Widerstände 1 %"),
    (r"^(C1210|C1206|C3216|GRM31|GRM32)", 0.4, "Keramikkondensatoren"),
    (r"^(C0805|GRM)", 0.05, "Keramikkondensatoren"),
    (r"^(1N4148|2N7002|BSS|BZT|MMBT)", 0.15, "Kleinteile"),
]
# Vorschlag GP-04: Q7–Q10 als ASE-Variante (Suche: etwa gleich teuer)
rows = [r for r in csv.DictReader(open(BOM, encoding="utf-8-sig")) if int(r["quantity_required"]) > 0]
out, summe, gruppen = [], 0.0, {}
for r in rows:
    mpn, q = r["mpn"], int(r["quantity_required"])
    if mpn in EINZEL:
        p, g, src = EINZEL[mpn]
    else:
        for pat, p, g in REGELN:
            if re.search(pat, mpn):
                src = "Erfahrung (Regel)"
                break
        else:
            raise SystemExit(f"kein Preis für {mpn}")
    out.append([mpn, r["manufacturer"], q, p, round(q * p, 2), g, src])
    summe += q * p
    gruppen[g] = gruppen.get(g, 0) + q * p
out.sort(key=lambda x: -x[4])
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["teilenummer", "hersteller", "stueck_je_platine", "preis_usd_geschaetzt", "summe_usd", "gruppe", "quelle"])
    w.writerows(out)
    w.writerow(["SUMME je Platine", "", sum(x[2] for x in out), "", round(summe, 2), "", "Schätzung ±30 %"])
for g, v in sorted(gruppen.items(), key=lambda x: -x[1]):
    print(f"{g:24} {v:7.2f} $")
print(f"{'Summe je Platine':24} {summe:7.2f} $  ({sum(x[2] for x in out)} Teile, {len(out)} Positionen)")
