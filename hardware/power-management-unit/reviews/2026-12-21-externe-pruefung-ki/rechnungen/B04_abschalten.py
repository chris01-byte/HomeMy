#!/usr/bin/env python3
"""B04.2: Kurzschlussabschaltung des Hauptschalters mit ngspice (Kabelinduktivität, Klemmung, Spannungen an U1 und Q1-Q3).

Zwei Durchläufe je Fall: 1) ohne Abschaltung, daraus der Zeitpunkt, zu dem V(ISCP)-V(CS-) die Schwelle erreicht;
2) mit Abschaltung nach tSCP_DLY, HGATE wird mit der Senke von U1 nach OUT entladen.

Quellen: LM74930-Q1 SNOSDF6 S. 5 (Grenzwerte VS/CS+/CS-/ISCP -1...70 V, C -1...70 V, CS+ gegen CS- ±0,3 V, CAP gegen A/OUT 85 V),
  S. 7 V(HV_SCP) 17,4/20/22 mV, ISCP 9,5/11/12 uA, S. 8 HGATE-Senke 128 min/180 typ mA, tSCP_DLY 3,5 typ/5,5 max us;
  PTVS1-043C-H (Bourns REV. 06/25 S. 2): VBR 48...53 V bei 10 mA und 25 °C, +0,1 %/K, Vc typ 56 V bei 1 kA 8/20 us;
  STPS3H100 (DS6597 Rev 3 S. 2): VF = 0,6 V + 27 mOhm (125 °C); CSS4J-4026R (Bourns REV. 01/26 S. 1): L < 3 nH;
  FET: B04_psmn1r0.lib. Netzliste und Platine: C1 100 nF an VS über rund 9 mm Bahn, VS an BATT_SENSED_P über rund 18 mm Bahn (0,2 mm).
Annahmen: Quelle 42,0 V; Schleifeninduktivität Akku + 2 x 0,6 m Kabel 0,5/1,5/3 uH; Widerstand 20/60/100 mOhm;
  Streuinduktivität zwischen Klemmspannung von D1 und BATT_SENSED_P (D1-Zweig 4,5 nH, RSH1 2,5 nH, Kupfer und Vias 1 nH) = 8 nH, Bereich 5...12 nH;
  C408-C410 zusammen 6,3 uF bei 42 V; Fehler am Systembus mit 2 mOhm und 10 nH.
"""
import os
import subprocess
import sys

import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
ARB = os.path.join(HIER, 'B04_ngspice')
os.makedirs(ARB, exist_ok=True)

VORLAGE = """* B04 Abschalten im Kurzschluss: {titel}
.include {lib}
Vbat bat 0 {vbat}
Rq bat n1 {rq}
Lq n1 bf {lq} IC={i0}
* D1 mit Zuleitung
Ld1 bf t1 {ld1}
Rld1 bf t1 20
Bd1 t1 0 I = V(t1)>{vtvs} ? (V(t1)-{vtvs})/{rtvs} : (V(t1)<-{vtvs} ? (V(t1)+{vtvs})/{rtvs} : 0)
Cd1 t1 0 1n
* RSH1 (Messabgriff an bf/kn), ESL im Messpfad = lshm
Rsh bf s1 0.5m
Lshm s1 kn {lshm} IC={i0}
Lsh2 kn bsp {lsh2} IC={i0}
Rlsh kn bsp 20
* VS-Anbindung und C1
Lvs bsp vs 9n
Rlvs bsp vsx 30m
Rvsd bsp vs 30
Lc1 vs c1a 6n
Rc1 c1a c1b 20m
Cc1 c1b 0 {c1}
* ISCP-Filter
Rscp bf iscp 3650
Cscp iscp kn 1n
Iscp iscp kn {iscp}
* CS+-Filter
Rset bf csp 49.9
Cset csp kn 1n
* Q1-Q3
Ldr1 bsp d1 0.6n IC={i03}
Ldr2 bsp d2 0.4n IC={i03}
Ldr3 bsp d3 0.8n IC={i03}
Rdr1 bsp d1 10
Rdr2 bsp d2 10
Rdr3 bsp d3 10
M1 d1 g1 so1 {m1}
M2 d2 g2 so2 {m2}
M3 d3 g3 so3 {m3}
Lso1 so1 com 0.8n IC={i03}
Lso2 so2 com 0.5n IC={i03}
Lso3 so3 com 0.8n IC={i03}
Rso1 so1 com 10
Rso2 so2 com 10
Rso3 so3 com 10
Rg1 hg g1 10
Rg2 hg g2 10
Rg3 hg g3 10
* HGATE: Quelle 55 uA bis 11,1 V, danach Senke
Bhg com hg I = time<{toff} ? (V(hg,com)<11.1 ? 55u : 0) : -{isnk}*tanh(V(hg,com)/0.7)
* Q4-Q6 eingeschaltet (DGATE 11,5 V)
Vdg dg com 11.5
M4 sb dg com PSMN1R0
M5 sb dg com PSMN1R0
M6 sb dg com PSMN1R0
* Systembus
Lcb sb cb1 1.5n
Rcb cb1 cb2 2m
Cb cb2 0 {cbus}
Bd4 0 sbd I = V(0,sbd)>0.5 ? (V(0,sbd)-0.5)/0.025 : 0
Ld4 sbd sb 3n
Rld4 sbd sb 20
Cd4 sbd 0 200p
Bd2 sb 0 I = V(sb)>{vtvs} ? (V(sb)-{vtvs})/{rtvs} : (V(sb)<-{vtvs} ? (V(sb)+{vtvs})/{rtvs} : 0)
Rlast sb 0 {rlast}
* Fehler
Sf sb f1 st 0 SWF
Vst st 0 PWL(0 0 2u 0 2.05u 1)
.model SWF SW(VT=0.5 VH=0.1 RON={rf} ROFF=1e6)
Lf f1 0 {lf}
.ic V(bat)={vbat} V(n1)={v0} V(bf)={v0} V(t1)={v0} V(s1)={v0} V(kn)={v0} V(bsp)={v0} V(vs)={v0} V(c1a)={v0} V(c1b)={v0} V(vsx)={v0}
+ V(d1)={v0} V(d2)={v0} V(d3)={v0} V(so1)={v0} V(so2)={v0} V(so3)={v0} V(com)={v0} V(sb)={v0} V(cb1)={v0} V(cb2)={v0}
+ V(hg)={vg0} V(g1)={vg0} V(g2)={vg0} V(g3)={vg0} V(iscp)={v0} V(csp)={v0} V(dg)={vd0} V(sbd)={v0}
.options method=gear reltol=2e-3 abstol=1e-5 vntol=1e-4 chgtol=1e-13 itl4=100
.tran {step} {tend} 0 {step} uic
.control
run
let vsens = V(iscp)-V(kn)
let vcs = V(csp)-V(kn)
let itvs = I(vamm)
wrdata {aus} V(bf) V(bsp) V(vs) V(com) V(sb) V(hg) i(Lq) vsens vcs i(Ld1) i(Ldr1) i(Ldr2) i(Ldr3) V(t1) i(Lf)
.endc
.end
"""


def lauf(name, vbat=42.0, rq=60e-3, lq=1.5e-6, i0=20.0, ld1=4.5e-9, lshm=1.2e-9, lsh2=2.3e-9, vtvs=50.5, rtvs=5.5e-3, c1=60e-9, isnk=0.18, tdly=3.5e-6,
         vth=20e-3, iscp=11e-6, cbus=6.3e-6, rf=2e-3, lf=10e-9, m=('PSMN1R0',) * 3, tend=None, step=2e-9, behalten=False, poraus=None):
    i0r = i0
    rlast = (vbat - i0r * (rq + 1.3e-3)) / i0r
    v0 = vbat - i0r * rq
    par = dict(titel=name, lib=os.path.join(HIER, 'B04_psmn1r0.lib'), vbat=vbat, rq=rq, lq=lq, i0=i0r, i03=i0r / 3, ld1=ld1, lshm=lshm, lsh2=lsh2, vtvs=vtvs, rtvs=rtvs,
               c1=c1, isnk=isnk, iscp=iscp, cbus=cbus, rf=rf, lf=lf, m1=m[0], m2=m[1], m3=m[2], rlast=rlast, v0=v0, vg0=v0 + 11.1, vd0=v0 + 11.5, step=step)
    basis = os.path.join(ARB, name)

    def los(toff, te, aus):
        par.update(toff=toff, tend=te, aus=aus)
        t = VORLAGE.format(**par).replace('let itvs = I(vamm)\n', '')
        open(basis + '.cir', 'w').write(t)
        r = subprocess.run(['ngspice', '-b', basis + '.cir'], capture_output=True, text=True, timeout=300)
        d = np.loadtxt(aus)
        return d[:, 0], d[:, 1::2], r

    aus = basis + '.txt'
    t, y, _ = los(1.0, 60e-6, aus)
    vs = y[:, 7]
    k = np.where((t > 2e-6) & (vs > vth))[0]
    if len(k) == 0:
        os.remove(aus)
        return dict(name=name, trip=None, imax_ohne=y[:, 6].max())
    tx = t[k[0]]
    toff = tx + tdly
    te = tend or max(60e-6, toff + 12e-6 + lq * 900 / 9.0)
    t, y, _ = los(toff, te, aus)
    bf, bsp, vsp, com, sb, hg, iq, vsens, vcs, itv, i1, i2, i3, vt1, ilf = y.T
    dt = np.diff(t)
    p = [(np.maximum(a, 0) * (bsp - com)) for a in (i1, i2, i3)]
    e = [float((0.5 * (q[1:] + q[:-1]) * dt).sum()) for q in p]
    n = t > toff
    ptv = np.maximum(itv, 0) * vt1
    etv = float((0.5 * (ptv[1:] + ptv[:-1]) * dt).sum())
    vds = bsp - com
    k120 = np.where(iq * 0.5e-3 > 60e-3)[0]
    # Zeit, in der die FET-Ströme von 90 % auf 10 % fallen
    isum = i1 + i2 + i3
    ip = isum[n].max()
    a = np.where(n & (isum < 0.9 * ip) & (t > t[n][np.argmax(isum[n])]))[0]
    b = np.where(n & (isum < 0.1 * ip) & (t > t[n][np.argmax(isum[n])]))[0]
    r = dict(name=name, trip=(tx - 2e-6) * 1e6, i_trip=float(np.interp(tx, t, iq)), i_max=float(iq.max()), t_aus=float((t[a[0]] - 2e-6) * 1e6) if len(a) else None,
             didt=float(0.8 * ip / (t[b[0]] - t[a[0]]) / 1e6) if len(a) and len(b) else None, v_bf=float(bf.max()), v_bsp=float(bsp.max()), v_vs=float(vsp.max()),
             ueber70=float((np.diff(t, append=t[-1])[vsp > 70]).sum() * 1e9), vds=float(vds.max()), e_fet=max(e), i_fet=float(max(i1.max(), i2.max(), i3.max())),
             i_tvs=float(itv.max()), e_tvs=etv, v_sb_min=float(sb.min()), v_bsp_min=float(bsp.min()), neg_us=float(np.diff(t, append=t[-1])[bsp < -1.0].sum() * 1e6), neg_c_us=float(np.diff(t, append=t[-1])[sb < -1.0].sum() * 1e6),
             por_us=float(np.diff(t, append=t[-1])[(vsp < 2.1) & (t > 2e-6)].sum() * 1e6), por_vor=float((t[np.where((t > 2e-6) & (vsp < 2.1))[0][0]] - tx) * 1e6) if ((t > 2e-6) & (vsp < 2.1)).any() else None,
             v_vs_min=float(vsp[(t > 2e-6) & (t < toff)].min()), vcs_max=float(vcs.max()), vcs_min=float(vcs.min()))
    if not behalten:
        os.remove(aus)
        os.remove(basis + '.cir')
    else:
        g = np.unique(np.concatenate([np.arange(1.8e-6, 4e-6, 40e-9), np.arange(4e-6, toff - 0.5e-6, 250e-9), np.arange(toff - 0.5e-6, toff + 4e-6, 20e-9), np.arange(toff + 4e-6, t[-1], 500e-9)]))
        kopf = 't_us BATT_FUSED BATT_SENSED VS MAIN_COMMON SYS_BUS HGATE I_Quelle I_D1 I_Q1 I_Q2 I_Q3'
        sp = [0, 1, 2, 3, 4, 5, 6, 9, 10, 11, 12]
        np.savetxt(basis + '_verlauf.txt', np.column_stack([g * 1e6] + [np.interp(g, t, y[:, j]) for j in sp]), fmt='%.3f', header=kopf)
        os.remove(aus)
    return r


def z(r):
    if r['trip'] is None:
        return '%-52s keine Auslösung, Imax %.0f A' % (r['name'], r['imax_ohne'])
    return ('%-52s HV_SCP nach %5.2f us bei %4.0f A | Imax %4.0f A | FET aus %5.2f us, di/dt %5.0f A/us | BATT_FUSED %5.1f V | BATT_SENSED %5.1f V | VS %5.1f V, >70 V %4.0f ns | '
            'VDS %5.1f V | E_FET %5.1f mJ | D1 %4.0f A %5.2f J | CS+-CS- %5.2f...%4.2f V') % (
        r['name'], r['trip'], r['i_trip'], r['i_max'], r['t_aus'], r['didt'], r['v_bf'], r['v_bsp'], r['v_vs'], r['ueber70'], r['vds'], r['e_fet'] * 1e3,
        r['i_tvs'], r['e_tvs'], r['vcs_min'], r['vcs_max'])


def z2(r):
    return ('%-52s SYS_BUS_P min %6.1f V (< -1 V für %5.2f us) | BATT_SENSED_P min %6.1f V (< -1 V für %5.2f us) | VS < 2,1 V für %5.1f us, Beginn %s us gegen HV_SCP-Schwelle') % (
        r['name'], r['v_sb_min'], r['neg_c_us'], r['v_bsp_min'], r['neg_us'], r['por_us'], '%+.2f' % r['por_vor'] if r['por_vor'] is not None else '-')


if __name__ == '__main__':
    F = ('PSMN1R0F',) * 3
    S = ('PSMN1R0S',) * 3
    print('A) Kurzschluss am Systembus (2 mOhm, 10 nH) aus 20 A Betrieb, U1 schaltet über HV_SCP ab')
    print('   1. typische Werte über Quelleninduktivität und -widerstand')
    typ = None
    for lq in (0.5e-6, 1.5e-6, 3e-6):
        for rq in (20e-3, 60e-3, 100e-3):
            r = lauf('B04_typ_L%.1fuH_R%.0fmOhm' % (lq * 1e6, rq * 1e3), lq=lq, rq=rq, behalten=(lq == 1.5e-6 and rq == 60e-3))
            print('  ', z(r))
    print('   2. Toleranzen bei 1,5 uH / 60 mOhm und bei 0,5 uH / 20 mOhm')
    for lq, rq in ((1.5e-6, 60e-3), (0.5e-6, 20e-3)):
        k = 'L%.1fuH_R%.0fmOhm' % (lq * 1e6, rq * 1e3)
        for n, kw in (('langsam: 128 mA, Ciss max, 5,5 us, SCP max', dict(isnk=0.128, m=S, tdly=5.5e-6, vth=22e-3, iscp=12e-6)),
                      ('schnell: 180 mA, Ciss min, SCP min', dict(isnk=0.18, m=F, vth=17.4e-3, iscp=9.5e-6)),
                      ('schnell + D1 warm/max (56,5 V)', dict(isnk=0.18, m=F, vtvs=56.5)),
                      ('schnell + D1 max + Streuung x1,5 (12 nH)', dict(isnk=0.18, m=F, vtvs=56.5, ld1=6.8e-9, lshm=1.8e-9, lsh2=3.4e-9)),
                      ('typ FET + D1 max + Streuung x1,5 (12 nH)', dict(vtvs=56.5, ld1=6.8e-9, lshm=1.8e-9, lsh2=3.4e-9)),
                      ('typ FET + D1 max + Streuung x0,6 (5 nH)', dict(vtvs=56.5, ld1=2.7e-9, lshm=0.7e-9, lsh2=1.4e-9)),
                      ('schnell + D1 max + 12 nH + 5,5 us', dict(isnk=0.18, m=F, vtvs=56.5, ld1=6.8e-9, lshm=1.8e-9, lsh2=3.4e-9, tdly=5.5e-6))):
            r = lauf(('B04_tol_%s_%s' % (k, n)).replace(' ', '_').replace(':', '').replace('/', '-').replace('+', 'u').replace(',', 'p').replace('(', '').replace(')', ''), lq=lq, rq=rq, **kw)
            r['name'] = k + ' ' + n
            print('  ', z(r))
    print('   3. Überlast knapp über der Schwelle (Lastkreis 0,25 Ohm, 1 uH statt Kurzschluss): Abschalten bei rund 135 A')
    for lq in (0.5e-6, 1.5e-6, 3e-6):
        r = lauf('B04_ueberlast_L%.1fuH' % (lq * 1e6), lq=lq, rf=0.18, lf=1e-6, vtvs=56.5, ld1=6.8e-9, lshm=1.8e-9, lsh2=3.4e-9)
        r['name'] = 'Überlast 0,18 Ohm/1 uH, Quelle %.1f uH/60 mOhm, D1 max, 12 nH' % (lq * 1e6)
        print('  ', z(r))
    print('B) Unterschwinger beim Eintritt des Kurzschlusses: C408-C410 (6,3 uF) und Fehlerinduktivität, D404 0,5 V + 25 mOhm; Q1-Q6 leiten, U1-Pins VS, CS+, CS-, ISCP, C folgen')
    for lf, rf in ((10e-9, 2e-3), (10e-9, 10e-3), (50e-9, 5e-3), (100e-9, 5e-3), (100e-9, 15e-3), (300e-9, 10e-3), (1e-6, 15e-3)):
        r = lauf('B04_fehler_L%.0fnH_R%.0fmOhm' % (lf * 1e9, rf * 1e3), lf=lf, rf=rf)
        print('  ', z2(r))
    print('   ohne C408-C410 (nur 200 nF) zum Vergleich')
    for lf, rf in ((100e-9, 5e-3),):
        r = lauf('B04_ohneC_L%.0fnH_R%.0fmOhm' % (lf * 1e9, rf * 1e3), lf=lf, rf=rf, cbus=0.2e-6)
        print('  ', z2(r))
