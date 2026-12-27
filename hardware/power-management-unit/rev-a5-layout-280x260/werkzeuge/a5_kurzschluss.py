#!/usr/bin/python3.12
"""Kurzschluss hinter dem Schalter für Räder und Lift mit den Stromschleifen der gezeichneten Platine (ngspice).

Aufruf:  /usr/bin/python3.12 a5_kurzschluss.py <kicad-ordner> <schleife.json> <ausgabe.json>      (ngspice, numpy; rund 20 Sekunden)

Die Schleifen stammen aus a5_schleife.py und müssen zu dieser Platine gehören, die Werte von R605, R610 und C613 aus dem Schaltplan.
  1. Schluss am Stecker J7 über alle Streuungen: Strom, Spannung am Transistor, Spannung am SRC-Anschluss des Treibers
  2. Schluss am Ende eines Kabels: Wie lange sieht der Motion-Schalter U2 mehr als seine Schwelle von 88 A?
  3. Lastabwurf der Arme: Löst der neue Schalter zu Unrecht aus?
Grenzen: PSMN1R4-100ASE 100 V und 1300 A; TPS4811-Q1 SRC gegen Masse -30 V (Datenblatt Seite 7). Kein Ersatz für eine Messung.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, '..', '..', 'rev-a4-layout-280x260', 'werkzeuge'))
from a4_netzvergleich import netzliste  # noqa: E402

SCHLEIFE = {}


def kurzschluss(v=46.0, td=1.6e-6, rg=10.0, rpd=1.34, rgi=1.01, vsc=7.24e-3, iscp=15.6e-6, c613=1e-9, r610=2740.0, lsh=3e-9, lsense=2e-9, esl=1e-9, lext=20e-9, rext=3e-3,
         schleife=1.0, ld601=2.5e-9, rd601=15e-3, vto=3.1, kp=48.0, ciss=18.5e-9, lfet=0.7e-9, lcs=0.2e-9, bv=112.0, dauer='12u', i0=6.0, ausgabe='', extra='', mg=1.0, lg=35e-9, lms=4e-9, c0=4.7e-6, cgdmax=5e-9, cgdmin=0.12e-9, stecker='J7'):
    """Kurzschluss nach 1 us; Schleifen aus a5_schleife.py, Kopplung der Leistungsschleife in die Gate-Schleife mg (1 = gerechnet), Keramik nichtlinear"""
    n, L, R = SCHLEIFE['tore'], np.array(SCHLEIFE['L_nH']) * schleife, np.array(SCHLEIFE['R_mOhm'])
    ks = ['Q601', 'J7', 'J8', 'C312', 'C313', 'ArmL', 'SYS', 'SRC']; ix = [n.index(k) for k in ks]
    s = [f'Kurzschluss {stecker}']
    # Stromkreise: Lb_k von Baumknoten nach Element
    baum = dict(Q601='a', J7='k', J8='k', C312='a', C313='a', ArmL='a', SYS='a', SRC='k')
    ic = dict(Q601=i0, J7=i0/2, J8=i0/2, C312=0, C313=0, ArmL=0, SYS=-i0, SRC=0)
    for k, i in zip(ks, ix):
        s.append(f'Lb{k} {baum[k]} x{k} {L[i, i]*1e-9:.5g} IC={ic[k]}'); s.append(f'Rb{k} x{k} p{k} {max(R[i, i]*0.5, 0.1)*1e-3:.4g}')
    for a in range(len(ks)):
        for b in range(a):
            i, j = ix[a], ix[b]; c = L[i, j]/np.sqrt(L[i, i]*L[j, j])
            if abs(c) > 0.004: s.append(f'K{a}_{b} Lb{ks[a]} Lb{ks[b]} {c:.4f}')
    q0 = 4*c0*41*np.log(1 + v/41)*1e6      # uC
    cc = (f'Vcs a a1 0\nBcap a1 c60 V = 41*(exp(V(q)/{4*c0*41*1e6:.6g})-1)\nBq 0 q I = I(Vcs)*1e6\nCq q 0 1 IC={q0:.6g}\nRq q 0 1e12')
    cs = (f'Vcs2 sys sa1 0\nBcap2 sa1 0 V = 41*(exp(V(q2)/{3*c0*41*1e6:.6g})-1)\nBq2 0 q2 I = I(Vcs2)*1e6\nCq2 q2 0 1 IC={q0*.75:.6g}\nRq2 q2 0 1e12')
    if mg:
        for k, m in (('Q601', 3.01), ('C312', 2.40), ('C313', 2.40), ('ArmL', 3.07)):
            i = n.index(k); s.append(f'Kg{k} Lgg Lb{k} {mg*m*1e-9/np.sqrt(lg*L[i, i]*1e-9):.4f}')
    s.append(f'''{cc}
Rc60 c60 c61 {3e-3/4}
Lc60 c61 0 {esl/4+0.25e-9}
* Messwiderstand und Transistor
Rsh pQ601 s1 2m
Lsh s1 dd {lsh}
Ldd dd ddi {lfet} IC={i0}
M1 ddi gi si FET
Dav si ddi DAV
Lcs si src {lcs} IC={i0}
Vq src k 0
Rgi gi g {rgi}
Rgx g gg {rg}
Lgg gd gg {lg}
Rgs g src 1meg
* Treiber
Vbst bst src 12
Bpu bst gd I = (1-V(lt))*(V(bst)-V(gd))/100k
C1 gd c11 47n IC={v+12}
R1 c11 0 4.7k
Dz src gd DZ
Spd gd pdx lat 0 SWPD
Rpd pdx src {rpd}
* Freilauf
D601 0 kx DTVS
L601 kx k {ld601}
C605 k 0 0.1u IC={v}
* Quellen und Lasten
C312 pC312 c3a 376u IC={v}
R312 c3a 0 42m
C313 pC313 c3b 376u IC={v}
R313 c3b 0 42m
LarmL pArmL aL 0.8u
CarmL aL aLa 1288u IC={v}
RarmL aLa 0 36m
LarmR a aR 0.82u
CarmR aR aRa 1288u IC={v}
RarmR aRa 0 36m
Lms pSYS ms {lms} IC={-i0}
Rms ms sys 3.4m
{cs}
D2sys 0 sysd DPT
Ld2 sysd sys 2n
Cda sda 0 220u IC={v}
Rda sys sda 0.17
Lbat sys bt 1.2u IC={-i0}
Rbat bt bt2 60m
Vbat bt2 0 {v + i0*63e-3}
Rsrc pSRC 0 1meg
Lk pJ7 k1 0.78u IC={i0/2}
Rk k1 k2 35m
Cm k2 k3 405u IC={v}
Rem k3 0 80m
Iml k2 0 {i0/2}
Ll pJ8 l1 0.9u IC={i0/2}
Rl l1 l2 44m
Cl l2 l3 470u IC={v}
Rel l3 0 50m
Ill l2 0 {i0/2}
Vk kt 0 PULSE(0 1 1u 20n 20n 1 2)
Lf p{stecker} f1 {lext}
Rf f1 f2 {rext}
Skurz f2 0 kt 0 SWK
* Strommessung wie im Schaltplan
Vkm km 0 0
Bkp kpx 0 V = V(a) + 0*V(km)
Bkn knx 0 V = V(a) - 2m*I(Vq) - {lsense}*V(didt)
Ldi xdi 0 1
Bdi 0 xdi I = I(Vq)
Bdd didt 0 V = V(xdi)
R608 kpx cspf 4.7
C611 cspf 0 100n IC={v}
R607 knx csnf 4.7
C610 csnf 0 100n IC={v}
R610 cspf iscp {r610}
C613 iscp csnf {c613}
Biscp iscp 0 I = {iscp}
Bcsn csnf 0 I = 183u
Bcsp cspf 0 I = (V(cspf)-V(csnf))/100
Bcmp cmp 0 V = 0.5*(1+tanh((V(iscp)-V(csnf)-{vsc})/0.4m))
Blt lt 0 V = 0.5*(1+tanh((V(lat)-1)/10m))
Bmx mx 0 V = V(cmp)+V(lt)-V(cmp)*V(lt)
Blat 0 lat I = V(mx)*0.5*(1-tanh((V(lat)-2)/50m)) - (1-V(mx))*2*V(lat)
Clat lat 0 {td} IC=0
{extra}''')
    s.append(f'''.model FET VDMOS(Vto={vto} Kp={kp} mtriode=4 Rs=0.15m Rd=0.25m Cgs={ciss} Cgdmax={cgdmax} Cgdmin={cgdmin} A=0.25 Cjo=9n)
.model DAV D(Is=1e-9 N=1.1 Rs=0.4m BV={bv} IBV=1m)
.model DTVS D(Is=1e-9 N=1.2 Rs={rd601} BV=50 IBV=1m)
.model DPT D(Is=1e-9 N=1.2 Rs=15m BV=50 IBV=1m)
.model DZ D(Is=1e-12 BV=15 IBV=1m Rs=2)
.model SWPD SW(Vt=1 Vh=0.01 Ron=1m Roff=1e9)
.model SWK SW(Vt=0.5 Vh=0.1 Ron=0.1m Roff=1e7)
.ic V(gd)={v+12} V(g)={v+12} V(gi)={v+12} V(gg)={v+12} V(src)={v} V(si)={v} V(k)={v} V(a)={v} V(dd)={v} V(ddi)={v} V(lat)=0 V(iscp)={v-iscp*r610} V(cspf)={v} V(csnf)={v-i0*2e-3} V(xdi)=0 V(sys)={v} V(q)={q0:.6g} V(q2)={q0*.75:.6g}
.options reltol=1e-3 abstol=1e-6 vntol=1e-4 method=gear itl4=200 rshunt=1e9 cshunt=1e-12
.tran 2n {dauer} 0 2n UIC
.control
run
let uds = v(ddi)-v(si)
let pf = uds*i(Vq)
let pav = (uds > {bv-3}) * i(Vq)
let vs = v(pSRC)
meas tran spitze MAX i(Vq) from=0.99u to={dauer}
meas tran vds MAX uds from=0.99u to={dauer}
meas tran energie INTEG pf from=0.99u to={dauer}
meas tran iav MAX pav from=0.99u to={dauer}
meas tran srcmin MIN vs from=0.99u to={dauer}
meas tran kmin MIN v(k) from=0.99u to={dauer}
meas tran amax MAX v(a) from=0.99u to={dauer}
meas tran amin MIN v(a) from=0.99u to={dauer}
meas tran tcmp WHEN v(cmp)=0.5 RISE=1
meas tran tlat WHEN v(lt)=0.5 RISE=1
meas tran thalb WHEN i(Vq)=50 FALL=LAST
{ausgabe}
quit
.endc
.end''')
    return '\n'.join(s)


def lastabwurf(quelle, v=42.0, ir=8.0, il=6.0, cl=470e-6, rl=50e-3, cr=405e-6, dauer='1.5m', i_arm0=0.0, rbat=60e-3, lbat=1.2e-6, carm=2576e-6, rzweig=6e-3, cb=752e-6):
    """Die Arme werfen ihre Last ab, der Bus steigt, die Kondensatoren hinter dem neuen Schalter laden nach"""
    i = ir + il + i_arm0; vb = v - i*rbat*1.0; vz = vb - (ir+il)*rzweig
    return f"""Lastsprung
Vbat bat 0 {v}
Lbat bat b1 {lbat} IC={i}
Rbat b1 sys {rbat-3e-3}
Csys sys 0 7u IC={vb}
Cda sda 0 220u IC={vb}
Rda sys sda 0.17
Lm sys m0 12n IC={i}
Rm m0 bus 3m
Larm bus a1 0.42u IC={i_arm0}
Rarm a1 a2 5m
Carm a2 a3 {carm} IC={vb}
Resa a3 0 13m
{quelle}
Lc bus c1 98n
Cbulk c1 c3 {cb} IC={vb}
Rcb c3 0 40m
Cml bus 0 9u IC={vb}
Vsh bus s1 0
Rsh s1 s2 2m
Lsh s2 s3 3n IC={ir+il}
Rq s3 src {rzweig-2e-3}
Lk src k1 0.82u IC={ir}
Rk k1 k2 35m
Cm k2 k3 {cr} IC={vz}
Rem k3 0 80m
Brad k2 0 I = {ir}
Ll src l1 0.95u IC={il}
Rl l1 l2 44m
Cl l2 l3 {cl} IC={vz}
Rel l3 0 {rl}
Blift l2 0 I = {il}
* Messung: Filter 4,7 Ohm/100 nF und 2,74 k/1 nF
Bs se 0 V = V(s1)-V(s3)
Rse se sf 4.7
Cse sf 0 50n IC={(ir+il)*2e-3}
Rsg sf sg 2.74k
Csg sg 0 1n IC={(ir+il)*2e-3}
.options reltol=1e-3 method=gear itl4=200 rshunt=1e9
.tran 50n {dauer} 0 50n UIC
.control
run
meas tran izmax MAX i(Vsh) from=5u to={dauer}
meas tran izmin MIN i(Vsh) from=5u to={dauer}
meas tran umax MAX v(sg) from=5u to={dauer}
meas tran busmax MAX v(bus) from=5u to={dauer}
meas tran busmin MIN v(bus) from=5u to={dauer}
quit
.endc
.end
"""


def rechne(netz):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'n.cir')
        open(p, 'w', encoding='ascii').write(netz)
        r = subprocess.run(['ngspice', '-b', p], capture_output=True, text=True, timeout=60)
    w = {m[1]: float(m[2]) for m in re.finditer(r'^(\w+)\s+=\s+(-?[\d.]+e[+-]\d+)', r.stdout + r.stderr, re.M)}
    if not ({'spitze', 'vds', 'srcmin'} <= w.keys() or 'umax' in w):
        raise RuntimeError('ngspice ohne Ergebnis: ' + (r.stdout + r.stderr)[-600:])
    return w


U2 = dict(dauer='30u', extra="""Bu2 u2a 0 V = 0.5m*(-I(LbSYS)) + 1.5n*V(dsys)
Bsy 0 xsy I = -I(LbSYS)
Lsy xsy 0 1
Bds dsys 0 V = V(xsy)
Ru2 u2a u2b 4.7
Cu2 u2b 0 50n
Ru3 u2b u2c 2.74k
Cu3 u2c 0 1n
""", ausgabe="""meas tran imax MIN i(LbSYS) from=0.99u to=30u
meas tran u2max MAX v(u2c) from=0.99u to=30u
meas tran t1 WHEN v(u2c)=43.9m RISE=1
meas tran t2 WHEN v(u2c)=43.9m FALL=1""")
FET = [dict(rpd=.69, rgi=.5), dict(rpd=1.34, rgi=2.0), dict(rpd=.69, rgi=.5, ciss=11.1e-9, vto=2.4), dict(rpd=1.34, rgi=2.0, ciss=26e-9, vto=3.9)]


def main():
    ordner, quelle, ziel = sys.argv[1:4]
    SCHLEIFE.update(json.load(open(quelle, encoding='utf-8')))
    sha = hashlib.sha256(open(os.path.join(ordner, 'HomeMy_PMU_RevA.kicad_pcb'), 'rb').read()).hexdigest()
    if SCHLEIFE['pcb_sha256'] != sha:
        sys.exit('Die Schleifen gehören nicht zu dieser Platine: zuerst a5_schleife.py')
    teile, _ = netzliste(os.path.join(ordner, 'HomeMy_PMU_RevA.kicad_sch'))
    ohm = lambda r: float(re.match(r'([\d.]+)R?', teile[r]['wert'].replace('2K74', '2740'))[1])
    werte = dict(rg=ohm('R605'), r610=ohm('R610'), c613=1e-9)
    if not teile['C613']['wert'].startswith('1nF') or not teile['R610']['wert'].startswith('2K74'):
        sys.exit('C613 oder R610 hat einen anderen Wert als diese Rechnung')
    fehler, aus = [], {'schema': 'homemy.pmu.a5-kurzschluss.v1', 'pcb_sha256': sha, 'R605_ohm': werte['rg']}
    lauf = lambda faelle: list(ThreadPoolExecutor(os.cpu_count() or 2).map(rechne, faelle))
    ecken = [dict(v=v, td=td, schleife=s, mg=m, **f) for v in (42., 46.) for td in (1.16e-6, 1.6e-6) for s in (.8, 1., 1.2) for m in (.66, 1.33) for f in FET]
    for name, z in (('am_stecker', werte), ('gegenprobe_R605_10_ohm', {**werte, 'rg': 10.0})):
        w = lauf([kurzschluss(**{**z, **e}) for e in ecken])
        aus[name] = {'faelle': len(w), 'strom_max_a': round(max(x['spitze'] for x in w)), 'uds_max_v': round(max(x['vds'] for x in w), 1), 'src_min_v': round(min(x['srcmin'] for x in w), 1),
                     'energie_max_mj': round(max(x['energie'] for x in w) * 1e3, 1), 'aus_nach_max_us': round(max(x['thalb'] for x in w) * 1e6 - 1, 2)}
    s = aus['am_stecker']
    fehler += [t for ok, t in ((s['strom_max_a'] < 1300, 'Strom'), (s['uds_max_v'] < 90, 'Spannung am Transistor'), (s['src_min_v'] > -27, 'SRC-Anschluss des Treibers')) if not ok]
    if aus['gegenprobe_R605_10_ohm']['src_min_v'] > -30:
        fehler.append('Gegenprobe: 10 Ohm müsste durchfallen')
    kabel = {'0': (20e-9, 3e-3), '20 cm': (140e-9, 9e-3), '50 cm': (350e-9, 18e-3), '1 m': (700e-9, 36e-3)}
    aus['motion_schalter_ueber_88_a'] = {}
    for ort, (le, re_) in kabel.items():
        w = lauf([kurzschluss(lext=le, rext=re_, td=td, **werte, **U2) for td in (1.16e-6, 1.6e-6)])
        aus['motion_schalter_ueber_88_a'][ort] = {'dauer_us': round(max((x['t2'] - x['t1']) * 1e6 if 't1' in x and 't2' in x else 0 for x in w), 2), 'signal_vielfaches': round(max(x['u2max'] for x in w) / 43.9e-3, 1)}
    aus['lastabwurf_a'] = {}
    for i0 in (30., 60.):
        for cl, rl in ((470e-6, 50e-3), (1000e-6, 40e-3), (4700e-6, 20e-3)):
            w = rechne(lastabwurf(f'Ia a2 0 PULSE({i0} 0 10u 20u 20u 5 9)', i_arm0=i0, cl=cl, rl=rl))
            aus['lastabwurf_a'][f'Arme {i0:.0f} A, Lift-Wandler {cl * 1e6:.0f} uF'] = round(w['umax'] / 2e-3, 1)
            if i0 == 30. and w['umax'] / 2e-3 > 22.3:
                fehler.append(f'Lastabwurf 30 A mit {cl * 1e6:.0f} uF löst aus')
    aus['schwelle_min_a'], aus['fehler'] = 22.3, fehler
    json.dump(aus, open(ziel, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(ziel, 'a').write('\n')
    print(json.dumps(aus, ensure_ascii=False, indent=1))
    return 1 if fehler else 0


if __name__ == '__main__':
    sys.exit(main())
