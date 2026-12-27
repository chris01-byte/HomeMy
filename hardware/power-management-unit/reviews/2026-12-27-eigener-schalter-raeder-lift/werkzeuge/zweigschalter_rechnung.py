#!/usr/bin/env python3
"""Rechnung zum eigenen Schalter für Räder und Lift (Entwurf A5, 2026-12-27). Kein Ersatz für eine Messung.

Prüft den Entwurf gegen die Grenzen der Datenblätter:
  1. Kurzschluss im Kabel: Strom, Spannung am Transistor, ob der Motion-Schalter U2 mit auslöst (ngspice)
  2. Lastsprünge der Arme und des Bremswiderstands: löst der neue Schalter zu Unrecht aus? (ngspice)
  3. Einschalten auf den geladenen Bus, auch auf einen Kurzschluss: Ausnutzung der SOA bei 125 °C
  4. Nachlauf der Räder, Schwellen mit Toleranzen

Quellen: TPS4811-Q1 (TI SLUSEE5E, April 2026), PSMN1R4-100ASE (Nexperia, 2025-10-20), CSS4J-4026 (Bourns);
Kapazitäten der Antriebe gemessen am 2026-12-06. Angenommen sind Leitungen (0,7 uH/m), Leiterbahnen (Faktor 0,5 bis 2)
und die Eingangskapazität des Lift-Wandlers (100 bis 4700 uF).
Aufruf: python3 zweigschalter_rechnung.py   (braucht ngspice, etwa 25 s; Rückgabe 1, wenn eine Grenze verletzt ist)
"""
import math
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

RSNS, C_RAEDER, FEHLER = 2e-3, 405e-6, []


def pruefe(ok, text):
    print(("  ok      " if ok else "  FEHLER  ") + text)
    if not ok:
        FEHLER.append(text)


def netz(td=1.6e-6, rg=10, ml=4, ort="J7", v=46.0, cb=752e-6, rpd=1.34, vsc=44e-3, lp=1.0, extra="", dauer="40u"):
    """Akku, Motion-Schalter, Bus mit Armen, neuer Schalter, Räder und Lift; Kurzschluss nach 2 us (außer bei extra)."""
    kabel = {"J7": (7e-3, 80e-9 * lp), "20 cm": (15e-3, 80e-9 * lp + .14e-6), "1 m": (41e-3, 80e-9 * lp + .7e-6)}[ort]
    i = 6
    messen = {"spitze": "MAX i(Vsh)", "vds": "MAX uds", "bus": "MIN v(bus)", "abgang": "MIN v(src)", "gate": "MAX v(lat)",
              "energie": "INTEG pf"}
    mess = "\n".join(f"meas tran {k} {a} from=1.9u to={dauer}" for k, a in messen.items())
    return f"""Zweigschalter
Vbat bat 0 {v}
Lbat bat b1 1.2u IC={i}
Rbat b1 sys 60m
Csys sys 0 7u IC={v}
Cda sda 0 220u IC={v}
Rda sys sda 0.2
Lm sys m0 {60e-9 * lp} IC={i}
Vm m0 m1 0
Rm m1 bus 2.9m
Bs2 sm 0 V = 0.5m*i(Vm)
Rs2 sm sm2 4.7
Cs2 sm2 0 100n
Larm bus a1 0.4u IC=0
Rarm a1 a2 5m
Carm a2 a3 2576u IC={v}
Resa a3 0 13m
Lc bus c1 {60e-9 * lp}
Rc c1 c2 2m
Cbulk c2 c3 {cb} IC={v}
Resb c3 c4 21m
Lcr c4 0 {50e-9 * lp}
Ldr bus d1 {20e-9 * lp} IC={i}
Rdr d1 dr 0.5m
Cml dr nml {ml * 2.2e-6} IC={v}
Rml nml nml2 {3e-3 / ml}
Lml nml2 0 {2e-9 / ml + 1e-9}
Vsh dr s1 0
Rsh s1 s2 {RSNS}
Lsh s2 dd 3n IC={i}
M1 dd gi src FET
Dav src dd DAV
Rgi gi g 1.0
Rgx g gd {rg}
Rgs g src 1meg
Vbst bst src 12
Bpu bst gd I = (1-V(lt))*(V(bst)-V(gd))/100k
C1 gd c11 47n IC={v + 12}
R1 c11 0 4.7k
Dz src gd DZ
Spd gd pdx lat 0 SWPD
Rpd pdx src {rpd}
Dtvs 0 src DTVS
Lk src k1 0.78u IC={i / 2}
Rk k1 k2 35m
Cm k2 k3 {C_RAEDER} IC={v}
Rem k3 0 80m
Iml k2 0 {i / 2}
Ll src l1 0.9u IC={i / 2}
Rl l1 l2 44m
Cl l2 l3 470u IC={v}
Rel l3 0 50m
Ill l2 0 {i / 2}
Vk kt 0 {"0" if extra else "PULSE(0 1 2u 20n 20n 1 2)"}
Lf src f1 {kabel[1]}
Rf f1 f2 {kabel[0]}
Skurz f2 0 kt 0 SWK
{extra}
Bse se 0 V = V(dr)-V(dd)
Rse se sf 4.7
Cse sf 0 100n
Bcmp cmp 0 V = 0.5*(1+tanh((V(sf)-{vsc})/0.4m))
Blt lt 0 V = 0.5*(1+tanh((V(lat)-1)/10m))
Bmx mx 0 V = V(cmp)+V(lt)-V(cmp)*V(lt)
Blat 0 lat I = V(mx)*0.5*(1-tanh((V(lat)-2)/50m)) - (1-V(mx))*2*V(lat)
Clat lat 0 {td} IC=0
.model FET VDMOS(Vto=2.9 Kp=70 Rs=0.25m Rd=0.45m Cgs=18.4n Cgdmax=7n Cgdmin=0.1n A=0.25 Cjo=9n)
.model DAV D(Is=1e-9 N=1.1 Rs=0.4m BV=110 IBV=1m)
.model DTVS D(Is=1e-9 N=1.2 Rs=8m BV=50 IBV=1m)
.model DZ D(Is=1e-12 BV=15 IBV=1m Rs=2)
.model SWPD SW(Vt=1 Vh=0.01 Ron=1m Roff=1e9)
.model SWK SW(Vt=0.5 Vh=0.1 Ron=0.1m Roff=1e7)
.ic V(gd)={v + 12} V(g)={v + 12} V(gi)={v + 12} V(src)={v} V(bus)={v} V(dr)={v} V(dd)={v} V(sys)={v} V(lat)=0
.options reltol=1e-3 abstol=1e-6 vntol=1e-4 method=gear itl4=200 rshunt=1e9 cshunt=1e-12
.tran {"5n" if dauer == "40u" else "20n"} {dauer} 0 {"5n" if dauer == "40u" else "20n"} UIC
.control
run
let uds = v(dd)-v(src)
let pf = uds*i(Vsh)
{mess}
meas tran rueck MIN i(Vsh) from=1.9u to={dauer}
meas tran ta WHEN v(sm2)=44m RISE=1
meas tran tb WHEN v(sm2)=44m FALL=LAST
quit
.endc
.end
"""


def ngspice(fall):
    with tempfile.TemporaryDirectory() as d:
        datei = os.path.join(d, "n.cir")
        with open(datei, "w", encoding="ascii") as f:
            f.write(netz(**fall))
        aus = subprocess.run(["ngspice", "-b", datei], capture_output=True, text=True, timeout=60, check=False).stdout
    werte = {m[1]: float(m[2]) for m in re.finditer(r"^(\w+)\s+=\s+(-?[\d.]+e[+-]\d+)", aus, re.M)}
    if not {"spitze", "vds", "bus", "energie"} <= werte.keys():
        raise RuntimeError(f"ngspice ohne Ergebnis: {fall}\n{aus[-400:]}")
    werte["u2_us"] = (werte["tb"] - werte["ta"]) * 1e6 if "ta" in werte and "tb" in werte else 0.0
    return werte


def kurzschluss():
    print("1. Kurzschluss im Kabel, je Ort 96 Fälle (34 und 46 V, Streuung von Treiber, Bus und Leiterbahnen)")
    for ort in ("J7", "20 cm", "1 m"):
        faelle = [dict(ort=ort, td=t, v=v, cb=c, rpd=r, vsc=s, lp=lp) for t in (1.2e-6, 1.6e-6) for v in (34.0, 46.0)
                  for c in (600e-6, 1128e-6) for r in (.69, 1.34) for s in (44e-3, 59e-3) for lp in (.5, 1.0, 2.0)]
        with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
            w = list(ex.map(ngspice, faelle))
        spitze, vds, u2, e = (max(x[k] for x in w) for k in ("spitze", "vds", "u2_us", "energie"))
        print(f"  {ort}: höchstens {spitze:.0f} A, {vds:.0f} V am Transistor, {e * 1000:.1f} mJ; U2 sieht über 88 A für höchstens {u2:.1f} us")
        pruefe(spitze < 1300, f"{ort}: Strom unter 1300 A (IDM für 10 us bei 125 °C)")
        pruefe(vds < 90, f"{ort}: Spannung am Transistor unter 90 V (Grenze 100 V)")
        if ort != "J7":
            pruefe(u2 < 2.7, f"{ort}: der Motion-Schalter löst nicht mit aus (braucht mindestens 2,7 us)")
    langsam = ngspice(dict(td=5e-6))
    pruefe(langsam["vds"] > 90, f"Gegenprobe: Mit dem langsameren TPS48110 (5 us) fällt der Entwurf durch, {langsam['spitze']:.0f} A und {langsam['vds']:.0f} V")


def lastspruenge():
    print("2. Normale Lastsprünge (kleinste Schwelle 22 A)")
    for name, extra in (("Arme von 0 auf 80 A in 5 us", "Ia bus 0 PULSE(0 80 2u 5u 5u 150u 1)"),
                        ("Arme speisen 20 A zurück", "Ia 0 bus PULSE(0 20 2u 5u 5u 150u 1)"),
                        ("Bremswiderstand taktet mit 11 A", "Ich c2 0 PULSE(0 11 2u 50n 50n 60u 120u)")):
        w = ngspice(dict(td=1.2e-6, extra=extra, dauer="400u"))
        pruefe(w["gate"] < 1 and w["spitze"] < 18, f"{name}: höchstens {w['spitze']:.0f} A im Zweig, bleibt an")
    w = ngspice(dict(td=1.2e-6, dauer="200u",
                     extra="Sa1 bus x1 kx 0 SWK\nLa1 x1 x2 60n\nRa1 x2 0 5m\nVkx kx 0 PULSE(0 1 2u 20n 20n 1 2)"))
    pruefe(w["rueck"] > -1300, f"Kurzschluss am Arm: {-w['rueck']:.0f} A fließen kurz rückwärts aus den Rädern, unter 1300 A")


SOA_125 = [(1e-5, 125, 1.0), (1e-4, 45, 1.0), (1e-3, 17, 1.0), (1e-2, 7.7, 1.04), (1e-1, 3.1, 1.32), (1, 1.3, 1.4)]


def soa(v, t):
    """Erlaubter Strom bei Spannung v für die Dauer t; Fig. 3, gestrichelt (125 °C), Werte bei 100 V und Steigung."""
    p, t = [(a, b * (100 / max(v, 1)) ** k) for a, b, k in SOA_125], max(t, 1e-5)
    for (t0, i0), (t1, i1) in zip(p, p[1:]):
        if t <= t1:
            return i0 * (i1 / i0) ** (math.log(t / t0) / math.log(t1 / t0))
    return p[-1][1]


def rampe(c, last=0.0, rf=None, steil=35.0, v=46.0, rpu=100e3, c1=47e-9, abschalten=29.5):
    vg = vo = t = e = pmax = ipk = 0.0
    dt, cgs = 5e-7, 18.4e-9
    while t < 0.2:
        vds = max(v - vo, 0.0)
        i = min(steil * max(0.0, vg - 2.9) ** 2, vds / 1.8e-3)
        il = (last if vo > 28 else 0.0) + (vo / rf if rf else 0.0)
        dvo = 0.0 if vo <= 0 and i < il else (i - il) / c
        cg = 5e-9 * (1.0 if vds < 4 else (4 / vds) ** 1.5) + 20e-12
        vg += ((12 - vg) / rpu - vg / 1e6 - (c1 + cg) * (dvo if vds > 0.05 else 0)) / (cgs + cg + c1) * dt
        vo, t = min(v, max(0.0, vo + dvo * dt)), t + dt
        p = i * vds
        pmax, e, ipk = max(pmax, p), e + p * dt, max(ipk, i)
        if i >= abschalten or v - vo < 0.05:
            break
    return t, ipk, pmax / (soa(v, e / pmax) * v)


def einschalten():
    print("3. Einschalten auf den geladenen Bus, 46 V, Transistor schon 125 °C heiß (SOA-Ausnutzung unter 1)")
    faelle = [(f"Räder und Lift-Wandler mit {c * 1e6:.0f} uF, 5 A Last", dict(c=C_RAEDER + c, last=5)) for c in (100e-6, 470e-6, 4700e-6)]
    faelle += [(f"harter Kurzschluss, Steilheit {k}", dict(c=1, steil=k)) for k in (15, 35, 80)]
    faelle += [(f"Teilkurzschluss {r} Ohm", dict(c=C_RAEDER + 470e-6, rf=r)) for r in (1.0, 1.6, 3.0)]
    for name, k in faelle:
        t, i, u = rampe(**k)
        pruefe(u < 0.8, f"{name}: {t * 1000:.0f} ms, höchstens {i:.0f} A, Ausnutzung {u:.2f}")


def schwellen():
    print("4. Schwellen und Nachlauf")
    kurz = [i * 1e-6 * (2740 + 464) / RSNS for i in (13.7, 15.6, 17.6)]
    ueber = [u * 1e-3 / RSNS for u in (29.2, 30.6, 31.5)]
    zeit = [100e3 * c * -math.log(1 - u / (100e3 * i)) * 1e3 for u, i, c in ((1.112, 91e-6, .8e-6), (1.2, 82e-6, 1e-6), (1.3, 73e-6, 1.15e-6))]
    print(f"  Kurzschluss {kurz[0]:.0f} bis {kurz[2]:.0f} A, Überstrom {ueber[0]:.1f} bis {ueber[2]:.1f} A nach {zeit[0]:.0f} bis {zeit[2]:.0f} ms")
    pruefe(ueber[0] > 14, "Überstrom erst über 14 A (Räder 8 A und Lift 6 A zugleich)")
    pruefe(ueber[2] < 17, "Überstrom unter 17 A (Leitung der Räder, 1,5 mm2)")
    verlust = 14 ** 2 * (2.2e-3 + RSNS)
    pruefe(verlust < 1, f"Verlust bei 14 A: {verlust:.2f} W in Transistor und Messwiderstand")
    for name, c in (("heute, ganzer Bus", 940e-6 + 2576e-6 + C_RAEDER + 470e-6), ("neu, nur der Zweig", C_RAEDER + 470e-6)):
        t = [.5 * c * (46 ** 2 - 20 ** 2) / p for p in (40, 10)]
        print(f"  Nachlauf {name}: {t[0]:.2f} bis {t[1]:.2f} s, bei 0,1 m/s {10 * t[0]:.1f} bis {10 * t[1]:.1f} cm")


if __name__ == "__main__":
    kurzschluss()
    lastspruenge()
    einschalten()
    schwellen()
    print("ALLES IN DEN GRENZEN" if not FEHLER else f"{len(FEHLER)} GRENZEN VERLETZT")
    sys.exit(1 if FEHLER else 0)
