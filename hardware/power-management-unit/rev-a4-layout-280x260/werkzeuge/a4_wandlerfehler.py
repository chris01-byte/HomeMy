#!/usr/bin/env python3
"""Fehlerfall: Der Schalter im PC- oder Lift-Wandler legiert durch, eine Schutzdiode sitzt am Ausgang.

Aufruf:  python3 werkzeuge/a4_wandlerfehler.py      (braucht ngspice; wenige Sekunden)

Gerechnet wird die Spannung an Rechner und Liftmotoren, der Strom durch die Diode und der Strom aus dem Akku.
Kennwerte der Dioden: Vishay 5KP13A (Dokument 88308), Littelfuse 15KPA24A. Drossel und Kondensatoren der Wandler
sind Annahmen, weil es keine Datenblätter gibt; deshalb laufen alle Kombinationen durch.
Kriterium: Diode innerhalb ihrer Datenblattwerte (Stoßstrom und Klemmspannung), am Rechner höchstens 1 ms über 17 V.
Was Rechner und Liftmotoren wirklich aushalten, ist nicht bekannt; die Spannungen stehen deshalb im Bericht.
"""
import itertools
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AUS = Path(__file__).resolve().parent.parent / 'reports' / '2026-12-24-a4-wandlerfehler.json'
# Durchbruch kalt/kleinste Toleranz und bei 60 °C/größte Toleranz, dynamischer Widerstand aus Klemmspannung und Stoßstrom
PC13 = {'name': '5KP13A', 'vbr': (14.4, 16.4), 'rd': (21.5 - 15.9) / 233, 'ipp': 233, 'vc': 21.5}
LIFT24 = {'name': '15KPA24A', 'vbr': (26.8, 30.4), 'rd': (40.7 - 29.35) / 371, 'ipp': 371, 'vc': 40.7}

KOPF = '''Sfet i s1 trg 0 sw
.model sw sw(vt=0.5 vh=0.01 ron=11m roff=10meg)
Vtrg trg 0 pulse(0 1 100u 0.1u 0.1u 1 2)
Dfrei 0 s1 dm
.model dm d(is=1e-9 rs=5m)
Vd o od 0
Btvs od 0 I=V(od)>{vbr} ? (V(od)-{vbr})/{rd} : 0
'''


def pc(cin, spule, cout, vbr, last):
    """42 V über U3 (begrenzt auf 3,6 A) und 0,6 m Kabel am Eingang des PC-Wandlers."""
    return f'''PC
Vb b 0 42
Bu3 b a I=max(0,min(3.6,(V(b)-V(a))/0.05))
Lk a a1 0.5u
Rk a1 i 40m
Cin i ic {cin} ic=42
Resr ic 0 30m
Lw s1 s2 {spule} ic=5
Rw s2 o 12m
Cout o oc {cout} ic=12
Reo oc 0 15m
Iload o 0 {last}
''' + KOPF.format(vbr=vbr, rd=PC13['rd']) + '''.tran 1u 20m 0 2u uic
.control
run
meas tran vmax max v(o)
meas tran ipk max i(Vd)
meas tran dauer trig v(o) val=17 rise=1 targ v(o) val=17 fall=last
.endc
.end
'''


def lift(vakku, rakku, spule, vbr):
    """Akku und Motion-Schalter (zu), 3,9 mF am Motion-Bus, 0,6 m Kabel 1,0 mm², gemessene 410 µF im Wandler."""
    return f'''Lift
Vb b 0 {vakku}
Lb b b1 1.5u
Rb b1 m {rakku}
Cbus m mc 3.9m ic={vakku}
Rbus mc 0 12m
Lk m k1 0.45u
Rk k1 i 30m
Cin i ic 410u ic={vakku}
Resr ic 0 40m
Lw s1 s2 {spule} ic=4
Rw s2 o 8m
Cout o oc 1000u ic=24
Reo oc 0 15m
Iload o 0 2
''' + KOPF.format(vbr=vbr, rd=LIFT24['rd']) + '''.tran 1u 40m 0 2u uic
.control
run
let ib = (v(b1)-v(m))/%g
meas tran vmax max v(o)
meas tran ipk max i(Vd)
meas tran idauer find i(Vd) at=35m
meas tran iakku find ib at=35m
meas tran vdauer find v(o) at=35m
.endc
.end
''' % rakku


def spice(text):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / 'x.cir'
        f.write_text(text)
        r = subprocess.run(['ngspice', '-b', str(f)], capture_output=True, text=True, timeout=60)
    w = {k: float(v) for k, v in re.findall(r'^(vmax|ipk|dauer|idauer|iakku|vdauer)\s*=\s*([-\d.eE+]+)', r.stdout, re.M)}
    if 'vmax' not in w or 'ipk' not in w:
        raise SystemExit('ngspice ohne Ergebnis:\n' + r.stdout[-800:] + r.stderr[-400:])
    return w


def main():
    jobs = [('pc', dict(cin=a, spule=b, cout=c, vbr=v, last=i)) for a, b, c, v, i in itertools.product(
        ('220u', '470u', '1000u'), ('10u', '22u', '47u'), ('470u', '2200u'), PC13['vbr'], (0, 4))]
    jobs += [('lift', dict(vakku=u, rakku=r, spule=s, vbr=v)) for u, r, s, v in itertools.product(
        (42, 34), (0.08, 0.16), ('10u', '33u'), LIFT24['vbr'])]
    with ThreadPoolExecutor(4) as ex:
        erg = list(ex.map(lambda j: spice(globals()[j[0]](**j[1])), jobs))
    p = [w for (art, _), w in zip(jobs, erg) if art == 'pc']
    li = [w for (art, _), w in zip(jobs, erg) if art == 'lift']
    b = lambda werte: [round(min(werte), 1), round(max(werte), 1)]                    # noqa: E731
    aus = {
        'pc': {'diode': PC13['name'], 'faelle': len(p), 'spannung_am_rechner_max_v': b([w['vmax'] for w in p]),
               'dauer_ueber_17_v_max_ms': round(max(w.get('dauer', 0) for w in p) * 1e3, 2),
               'diodenstrom_spitze_a': b([w['ipk'] for w in p]), 'zulaessig': {'strom_a': PC13['ipp'], 'spannung_v': PC13['vc']},
               'danach_bis_u3_trennt': {'spannung_v': b([v + 3.6 * PC13['rd'] for v in PC13['vbr']]), 'strom_a': 3.6,
                                        'zeit_s': 0.24, 'energie_j': round(3.6 * (PC13['vbr'][1] + 3.6 * PC13['rd']) * 0.24, 1)}},
        'lift': {'diode': LIFT24['name'], 'faelle': len(li), 'spannung_an_den_motoren_max_v': b([w['vmax'] for w in li]),
                 'diodenstrom_spitze_a': b([w['ipk'] for w in li]), 'zulaessig': {'strom_a': LIFT24['ipp'], 'spannung_v': LIFT24['vc']},
                 'danach': {'spannung_v': b([w['vdauer'] for w in li]), 'diodenstrom_a': b([w['idauer'] for w in li]),
                            'strom_aus_dem_akku_a': b([w['iakku'] for w in li])}}}
    im_datenblatt = all(w['ipk'] < d['ipp'] and w['vmax'] < d['vc'] for d, werte in ((PC13, p), (LIFT24, li)) for w in werte)
    aus['bestanden'] = im_datenblatt and aus['pc']['dauer_ueber_17_v_max_ms'] <= 1.0
    AUS.write_text(json.dumps(aus, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(aus, ensure_ascii=False, indent=1))
    return 0 if aus['bestanden'] else 1


if __name__ == '__main__':
    sys.exit(main())
